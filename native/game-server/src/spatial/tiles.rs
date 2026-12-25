//! Lift raster polygons onto exact walkable sheets and split at footing
//! boundaries. Crossings are generated from both products, never a neighbor's
//! latest physical geometry. See ground-navigation-routing.md §2.
use super::{
    Bounds, EPS, Point, SpatialError, SpatialProvider, distance, extent, lerp, overlaps,
    scene::StandardSupport, walking::SUPPORT,
};
use openlegend_simulation::{geometry::travel::Footing, host::ByteBudget};

pub(super) struct Patch {
    pub support: usize,
    pub bounds: Bounds,
    polygon: Vec<Point>,
    pub footing: Footing,
}

impl Patch {
    pub(super) fn storage(&self) -> usize {
        self.polygon.capacity() * size_of::<Point>()
    }

    fn edges(&self) -> impl Iterator<Item = (Point, Point)> + '_ {
        self.polygon
            .iter()
            .copied()
            .zip(self.polygon.iter().copied().cycle().skip(1))
    }

    pub(super) fn contains(&self, p: Point) -> bool {
        let mut positive = false;
        let mut negative = false;
        for (a, b) in self.edges() {
            let cross = side(a, b, p);
            positive |= cross > EPS;
            negative |= cross < -EPS;
        }
        !(positive && negative)
    }

    /// Offer a positive-width common interval, including a ramp end that
    /// lands inside an unsplit floor. Exact standing and crossing checks
    /// decide whether either side really supports these samples.
    pub(super) fn portals(
        &self,
        other: &Self,
        escape_from: Option<Point>,
        mut offer: impl FnMut(Point),
    ) {
        if !overlaps(&self.bounds, &other.bounds, SUPPORT) {
            return;
        }
        let mut segment = |a: Point, b: Point| {
            let span = distance(a, b);
            if span <= f64::EPSILON {
                return;
            }
            offer(lerp(a, b, 0.5));
            if span > 2. * EPS {
                offer(lerp(a, b, EPS / span));
                offer(lerp(a, b, 1. - EPS / span));
                // Let a traveler already standing in water step straight
                // out, even if the closest bank lies between samples.
                if let Some(origin) = escape_from {
                    let t = super::dot(super::sub(origin, a), super::sub(b, a)) / (span * span);
                    if t > EPS / span && t < 1. - EPS / span && t != 0.5 {
                        offer(lerp(a, b, t));
                    }
                }
            }
        };
        if self.support != other.support {
            for (source, target) in [(self, other), (other, self)] {
                for (a, b) in source.edges() {
                    if let Some((lo, hi)) = target.interval(a, b) {
                        segment(lo, hi);
                    }
                }
            }
            return;
        }
        for (a, b) in self.edges() {
            for (c, d) in other.edges() {
                let (dx, dz) = (b.x - a.x, b.z - a.z);
                let len2 = dx * dx + dz * dz;
                // Only floating-point lift noise, never a gap between walls.
                if len2 == 0. || side(a, b, c).abs() > 1e-10 || side(a, b, d).abs() > 1e-10 {
                    continue;
                }
                let at = |p: Point| ((p.x - a.x) * dx + (p.z - a.z) * dz) / len2;
                let (l, h) = (at(c), at(d));
                let (lo, hi) = (l.min(h).max(0.), l.max(h).min(1.));
                if hi > lo {
                    segment(lerp(a, b, lo), lerp(a, b, hi));
                }
            }
        }
    }

    fn interval(&self, a: Point, b: Point) -> Option<(Point, Point)> {
        let (mut lo, mut hi) = (0.0_f64, 1.0_f64);
        let orientation = signed_area(&self.polygon).signum();
        for (c, d) in self.edges() {
            let (u, v) = (side(c, d, a) * orientation, side(c, d, b) * orientation);
            if u < 0. && v < 0. {
                return None;
            }
            if u < 0. {
                lo = lo.max(u / (u - v));
            }
            if v < 0. {
                hi = hi.min(u / (u - v));
            }
        }
        (hi > lo).then(|| (lerp(a, b, lo), lerp(a, b, hi)))
    }

    pub(super) fn interior(&self, p: Point) -> Point {
        let n = self.polygon.len() as f64;
        let center = Point {
            x: self.polygon.iter().map(|p| p.x).sum::<f64>() / n,
            z: self.polygon.iter().map(|p| p.z).sum::<f64>() / n,
            ..p
        };
        lerp(p, center, (EPS / distance(center, p)).min(1.))
    }
}

fn side(a: Point, b: Point, p: Point) -> f64 {
    (b.x - a.x) * (p.z - a.z) - (b.z - a.z) * (p.x - a.x)
}
fn signed_area(points: &[Point]) -> f64 {
    points.windows(2).map(|p| side(points[0], p[0], p[1])).sum()
}

fn clipped(poly: &[Point], rect: [f64; 4]) -> Vec<Point> {
    let mut polygon = poly.to_vec();
    for (axis, bound) in rect.into_iter().enumerate() {
        let coord = |p: Point| if axis < 2 { p.x } else { p.z };
        let inside = |p: Point| {
            if axis % 2 == 0 {
                coord(p) >= bound
            } else {
                coord(p) <= bound
            }
        };
        let Some(mut a) = polygon.last().copied() else {
            break;
        };
        let mut next = Vec::with_capacity(polygon.len() + 1);
        for b in polygon {
            if inside(a) != inside(b) {
                let mut cut = lerp(a, b, (bound - coord(a)) / (coord(b) - coord(a)));
                if axis < 2 {
                    cut.x = bound;
                } else {
                    cut.z = bound;
                }
                next.push(cut);
            }
            if inside(b) {
                next.push(b);
            }
            a = b;
        }
        next.dedup();
        if next.first() == next.last() {
            next.pop();
        }
        polygon = next;
    }
    polygon
}

struct Run {
    x: i32,
    end: i32,
    z: i32,
    rows: i32,
    footing: Footing,
}

/// Collapse adjacent identical rows before polygon clipping. A uniform
/// column creates a single rectangle regardless of its terrain resolution.
fn runs(provider: &SpatialProvider, sheet: &StandardSupport, bounds: &Bounds) -> Vec<Run> {
    let mut result: Vec<Run> = Vec::new();
    let round = |v: f64| v.round() as i32;
    for z in round(bounds.min.z)..=round(bounds.max.z) {
        let mut x = round(bounds.min.x);
        let sample = |x: i32| {
            provider.terrain_at(x as i64, z as i64).then(|| {
                provider.travel.at(
                    &sheet.id,
                    Point {
                        x: x as f64,
                        z: z as f64,
                        y: 0.,
                    },
                )
            })
        };
        while x <= round(bounds.max.x) {
            let Some(footing) = sample(x) else {
                x += 1;
                continue;
            };
            let mut end = x + 1;
            while end <= round(bounds.max.x) && sample(end) == Some(footing) {
                end += 1;
            }
            if let Some(run) = result
                .iter_mut()
                .rev()
                .find(|r| r.z + r.rows == z && r.x == x && r.end == end && r.footing == footing)
            {
                run.rows += 1;
            } else {
                result.push(Run {
                    x,
                    end,
                    z,
                    rows: 1,
                    footing,
                });
            }
            x = end;
        }
    }
    result
}

pub(super) fn subdivide(
    provider: &SpatialProvider,
    polygons: Vec<Vec<Point>>,
    tolerance: f64,
    budget: &ByteBudget,
    available: usize,
) -> Result<Vec<Patch>, SpatialError> {
    let mut patches: Vec<Patch> = Vec::new();
    let mut storage = budget.reserve(0)?;
    for polygon in polygons {
        let mut bounds = extent(polygon.iter().copied());
        bounds.min.y -= tolerance;
        bounds.max.y += tolerance;
        let mut supports = Vec::new();
        provider
            .scene
            .visit_supports(&bounds, |i, _| supports.push(i));
        supports.sort_unstable();
        for support in supports {
            let sheet = &provider.scene.supports[support];
            let mut top = clipped(
                &polygon,
                [sheet.min_x, sheet.max_x, sheet.min_z, sheet.max_z],
            );
            if let Some(plane) = sheet.diagonal() {
                top = super::scene::clip_diagonal(&top, plane);
            }
            if signed_area(&top).abs() <= f64::EPSILON {
                continue;
            }
            if top
                .iter()
                .any(|p| (sheet.y_at(p.x, p.z) - p.y).abs() > tolerance)
            {
                continue;
            }
            for p in &mut top {
                p.y = sheet.y_at(p.x, p.z);
            }
            let mut append = |polygon: Vec<Point>, footing| -> Result<(), SpatialError> {
                if signed_area(&polygon).abs() <= f64::EPSILON {
                    return Ok(());
                }
                let bytes = storage.bytes()
                    + 2 * size_of::<Patch>()
                    + polygon.capacity() * size_of::<Point>();
                if bytes > available {
                    return Err(SpatialError::NavigationUnavailable);
                }
                storage.resize(bytes)?;
                patches.push(Patch {
                    bounds: extent(polygon.iter().copied()),
                    polygon,
                    support,
                    footing,
                });
                Ok(())
            };
            if sheet.terrain {
                for run in runs(provider, sheet, &extent(top.iter().copied())) {
                    let rect = [run.x, run.end, run.z, run.z + run.rows].map(|v| v as f64 - 0.5);
                    append(clipped(&top, rect), run.footing)?;
                }
            } else {
                let footing = provider.travel.at(&sheet.id, top[0]);
                append(top, footing)?;
            }
        }
    }
    Ok(patches)
}
