//! Ground travel is priced in game seconds at one metre/second. Divide once by
//! the actor's effective pace. The same spans drive quotes, steering and playback.
use super::GeometryMap;
use crate::{
    spatial::distance,
    state::{Point, SurfacePoint},
};
use serde::{Deserialize, Serialize};
use std::{cmp::Ordering, mem::size_of};

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Footing {
    pub factor: f64,
    pub exposed: bool,
    #[serde(default, skip_serializing_if = "no_wetting")]
    pub wetness_per_second: f64,
}

fn no_wetting(rate: &f64) -> bool {
    *rate == 0.
}

impl Default for Footing {
    fn default() -> Self {
        Self {
            factor: 1.,
            exposed: false,
            wetness_per_second: 0.,
        }
    }
}

impl Footing {
    pub fn valid(self) -> bool {
        self.factor.is_finite()
            && self.factor > 0.
            && self.factor.recip().is_finite()
            && self.wetness_per_second.is_finite()
            && self.wetness_per_second >= 0.
            && (self.exposed || self.wetness_per_second == 0.)
    }
}

#[derive(Clone, Copy, Default, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct TravelCost {
    pub metres: f64,
    pub seconds: f64,
    pub exposure_metres: f64,
    pub exposure_seconds: f64,
    pub entries: u32,
}

impl TravelCost {
    /// A coincident support transition can cost zero. Each counted exposure
    /// still has to describe actual positive travel within this route.
    pub(crate) fn valid(self) -> bool {
        [
            self.metres,
            self.seconds,
            self.exposure_metres,
            self.exposure_seconds,
        ]
        .into_iter()
        .all(|value| value.is_finite() && value >= 0.)
            && (self.metres > 0.) == (self.seconds > 0.)
            && self.exposure_metres <= self.metres
            && self.exposure_seconds <= self.seconds
            && (self.entries > 0) == (self.exposure_metres > 0.)
            && (self.entries > 0) == (self.exposure_seconds > 0.)
    }

    pub(super) fn valid_for(self, length: f64) -> bool {
        // A leg can be summed once for length and in multiple spans for pricing.
        self.valid()
            && length.is_finite()
            && length >= 0.
            && (length - self.metres).abs() <= 1e-8 * length
    }

    /// Ignore only roundoff when a split leg is priced from the fork.
    pub(crate) fn same_quote(self, prior: Self) -> bool {
        let same = |a: f64, b: f64| (a - b).abs() <= 1e-9 * a.max(b).max(1.);
        self.entries == prior.entries
            && same(self.seconds, prior.seconds)
            && same(self.metres, prior.metres)
            && same(self.exposure_seconds, prior.exposure_seconds)
            && same(self.exposure_metres, prior.exposure_metres)
    }

    pub(crate) fn after_dry_prefix(mut self, first: Self) -> Self {
        self.metres = (self.metres - first.metres).max(self.exposure_metres);
        self.seconds = (self.seconds - first.seconds).max(self.exposure_seconds);
        self
    }

    pub fn cmp_time(&self, other: &Self) -> Ordering {
        self.seconds
            .total_cmp(&other.seconds)
            .then_with(|| self.exposure_seconds.total_cmp(&other.exposure_seconds))
            .then_with(|| self.metres.total_cmp(&other.metres))
    }

    pub fn at_pace(mut self, pace: f64) -> Self {
        self.seconds /= pace;
        self.exposure_seconds /= pace;
        self
    }

    fn add(&mut self, metres: f64, ground: Footing, exposed: &mut bool) {
        if metres <= 0. {
            return;
        }
        let seconds = metres / ground.factor;
        self.metres += metres;
        self.seconds += seconds;
        if ground.exposed {
            self.exposure_metres += metres;
            self.exposure_seconds += seconds;
            self.entries += u32::from(!*exposed);
        }
        *exposed = ground.exposed;
    }
}

/// Traverse integer-centred cells in segment order. The clearance owner
/// also needs zero-width contacts at the start, end and both sides of a
/// diagonal. The travel clock charges only positive intervals.
pub fn visit_cells(
    from: Point,
    to: Point,
    mut cell: impl FnMut(i64, i64, f64, f64) -> bool,
) -> bool {
    let (dx, dz) = (to.x - from.x, to.z - from.z);
    let (mut x, mut z) = (from.x.round() as i64, from.z.round() as i64);
    let (sx, sz) = (dx.signum() as i64, dz.signum() as i64);
    let crossing = |i: i64, s: i64, origin: f64, delta: f64| {
        if delta == 0. {
            f64::INFINITY
        } else {
            (i as f64 + 0.5 * s as f64 - origin) / delta
        }
    };
    let scale = 1.0_f64
        .max(from.x.abs())
        .max(from.z.abs())
        .max(to.x.abs())
        .max(to.z.abs());
    let tolerance = 8. * f64::EPSILON * scale / dx.abs().max(dz.abs());
    let mut lo = 0.;
    loop {
        let tx = crossing(x, sx, from.x, dx);
        let tz = crossing(z, sz, from.z, dz);
        let hi = tx.min(tz);
        if !cell(x, z, lo, hi.min(1.)) {
            return false;
        }
        let tied = (tx - tz).abs() <= tolerance;
        if tied && hi <= 1. && (!cell(x + sx, z, hi, hi) || !cell(x, z + sz, hi, hi)) {
            return false;
        }
        if hi >= 1. {
            let end = (to.x.round() as i64, to.z.round() as i64);
            return end == (x, z) || cell(end.0, end.1, 1., 1.);
        }
        if tx <= tz || tied {
            x += sx;
        }
        if tz <= tx || tied {
            z += sz;
        }
        lo = hi.max(lo);
    }
}

// Immutable rows, shared by the installed map and its readers. Store a maximum
// per block to rule out faster detours without scanning the entire landscape.
const BLOCK: usize = 8;
type Support = (String, Option<Footing>);
#[derive(Clone, Debug)]
pub struct TravelGrid {
    width: usize,
    cells: Vec<Footing>,
    /// Ground that something built on it slows, in order. Empty on the opening map.
    slowed: Vec<[i64; 2]>,
    supports: Vec<Support>,
    maxima: Vec<f64>,
    other_max: f64,
    max: f64,
}

impl TravelGrid {
    pub fn storage_bytes(map: &GeometryMap) -> Option<usize> {
        let n = map
            .tiles
            .iter()
            .try_fold(0usize, |n, row| n.checked_add(row.len()))?;
        let mut bytes = size_of::<Self>() + 2 * size_of::<usize>();
        bytes = bytes.checked_add(n.checked_mul(size_of::<Footing>())?)?;
        let blocks = (map.width as usize)
            .div_ceil(BLOCK)
            .checked_mul(map.tiles.len().div_ceil(BLOCK))?;
        bytes = bytes.checked_add(blocks.checked_mul(size_of::<f64>())?)?;
        map.spatial.surfaces.iter().try_fold(bytes, |sum, s| {
            sum.checked_add(size_of::<Support>() + s.id.len())
        })
    }

    /// One pass over admitted cells and supports per installed map. Reuse this
    /// index for every traveler. Its allocation belongs to the enclosing map.
    pub fn new(map: &GeometryMap) -> Self {
        let width = map.width as usize;
        let mut supports: Vec<Support> = map
            .spatial
            .surfaces
            .iter()
            .map(|s| {
                (
                    s.id.clone(),
                    (s.terrain != Some(true)).then(|| s.footing.unwrap_or_default()),
                )
            })
            .collect();
        supports.sort_unstable_by(|a, b| a.0.cmp(&b.0));
        let other_max = supports
            .iter()
            .filter_map(|(_, f)| *f)
            .fold(1_f64, |m, f| m.max(f.factor));
        let cols = width.div_ceil(BLOCK);
        let mut maxima = vec![0_f64; cols * map.tiles.len().div_ceil(BLOCK)];
        let mut cells = Vec::with_capacity(map.tiles.iter().map(Vec::len).sum());
        let mut max = other_max;
        for (z, row) in map.tiles.iter().enumerate() {
            for (x, id) in row.iter().enumerate() {
                let ground = map
                    .terrain
                    .get(id)
                    .and_then(|t| t.footing)
                    .unwrap_or_default();
                let block = (z / BLOCK) * cols + x / BLOCK;
                if let Some(value) = maxima.get_mut(block) {
                    *value = value.max(ground.factor);
                }
                max = max.max(ground.factor);
                cells.push(ground);
            }
        }
        Self {
            width,
            cells,
            slowed: Vec::new(),
            supports,
            maxima,
            other_max,
            max,
        }
    }

    /// A copy where walking over these cells takes longer. The block maxima
    /// still bound it from above, because nothing here gets faster.
    pub(crate) fn slow(&self, mut cells: Vec<([i64; 2], f64)>) -> Self {
        let mut grid = self.clone();
        cells.retain(|&([x, z], _)| x >= 0 && (x as usize) < self.width && z >= 0
            && (z as usize * self.width + x as usize) < self.cells.len());
        cells.sort_unstable_by_key(|(cell, _)| *cell);
        cells.dedup_by_key(|(cell, _)| *cell);
        for &([x, z], factor) in &cells {
            grid.cells[z as usize * self.width + x as usize].factor *= factor.min(1.0);
        }
        grid.slowed = cells.into_iter().map(|(cell, _)| cell).collect();
        grid
    }

    pub(crate) fn heap_bytes(&self) -> usize {
        self.cells.capacity() * size_of::<Footing>()
            + self.slowed.capacity() * size_of::<[i64; 2]>()
            + self.maxima.capacity() * size_of::<f64>()
            + self.supports.iter().map(|(id, _)| size_of::<Support>() + id.capacity()).sum::<usize>()
    }

    /// The slowed cells that touch an area, for a reader that keeps its own copy of
    /// part of the ground and has to know when it is out of date.
    pub fn slowed_within(&self, [x, z, right, far]: [f64; 4]) -> Vec<[i64; 2]> {
        self.slowed.iter().copied().filter(|&[column, row]| {
            let (at, from) = (column as f64, row as f64);
            at + 0.5 >= x && at - 0.5 <= right && from + 0.5 >= z && from - 0.5 <= far
        }).collect()
    }

    // Generated solid tops are independent of the cell underneath.
    fn fixed(&self, surface: &str) -> Option<Footing> {
        self.supports
            .binary_search_by(|(id, _)| id.as_str().cmp(surface))
            .map(|i| self.supports[i].1)
            .unwrap_or(Some(Footing::default()))
    }

    pub fn terrain(&self, surface: &str) -> bool {
        self.fixed(surface).is_none()
    }
    pub fn max_factor(&self) -> f64 {
        self.max
    }

    fn cell(&self, x: i64, z: i64) -> Footing {
        if x < 0 || x as usize >= self.width || z < 0 {
            return Footing::default();
        }
        self.cells
            .get(z as usize * self.width + x as usize)
            .copied()
            .unwrap_or_default()
    }

    pub fn at(&self, surface: &str, point: Point) -> Footing {
        self.fixed(surface)
            .unwrap_or_else(|| self.cell(point.x.round() as i64, point.z.round() as i64))
    }

    /// Visit nonempty intervals of constant footing in order, including slopes.
    /// Times are fractions of this segment. A false return stops traversal.
    /// Clearance of adjacent cells at a diagonal remains the collision owner's job.
    pub fn visit(
        &self,
        surface: &str,
        from: Point,
        to: Point,
        mut visit: impl FnMut(f64, f64, Footing) -> bool,
    ) -> bool {
        if let Some(f) = self.fixed(surface) {
            return visit(0., 1., f);
        }
        let mut start = 0.;
        let mut current = None;
        if !visit_cells(from, to, |x, z, lo, hi| {
            if hi <= lo {
                return true;
            }
            let next = self.cell(x, z);
            if let Some(last) = current
                && last != next
            {
                if !visit(start, lo, last) {
                    return false;
                }
                start = lo;
            }
            current = Some(next);
            true
        }) {
            return false;
        }
        current.is_none_or(|last| visit(start, 1., last))
    }

    fn accumulate(
        &self,
        surface: &str,
        from: Point,
        to: Point,
        total: &mut TravelCost,
        exposed: &mut bool,
    ) {
        let metres = distance(from, to);
        if metres > 0. {
            self.visit(surface, from, to, |lo, hi, f| {
                total.add((hi - lo) * metres, f, exposed);
                true
            });
        }
    }

    /// An optional step aside or a direct probe cannot cross the avoided
    /// footing or stop exactly on its edge, even with zero exposure time.
    pub fn dry_leg(&self, from: &SurfacePoint, to: &SurfacePoint) -> bool {
        !self.at(&to.surface_id, to.point()).exposed
            && (from.point() == to.point()
                || self.visit(&from.surface_id, from.point(), to.point(), |_, _, f| {
                    !f.exposed
                }))
    }

    pub fn segment(&self, surface: &str, from: Point, to: Point) -> TravelCost {
        let mut total = TravelCost::default();
        self.accumulate(surface, from, to, &mut total, &mut false);
        total
    }

    /// Price supported legs once on route selection. Keep entry count across
    /// turns in the same crossing, including zero-length support transitions.
    pub fn path<'a>(&self, mut from: &'a SurfacePoint, path: &'a [SurfacePoint]) -> TravelCost {
        let mut total = TravelCost::default();
        let mut exposed = false;
        for to in path {
            self.accumulate(
                &from.surface_id,
                from.point(),
                to.point(),
                &mut total,
                &mut exposed,
            );
            from = to;
        }
        total
    }

    /// Conservative horizontal bound. False means every possible competitive
    /// detour stays on footing no faster than the candidate's uniform pace.
    pub fn any_faster(&self, from: Point, to: Point, seconds: f64, factor: f64) -> bool {
        if self.max <= factor {
            return false;
        }
        if self.other_max > factor || self.width == 0 || self.maxima.is_empty() {
            return true;
        }
        let limit = seconds * self.max + 1e-8;
        let cols = self.width.div_ceil(BLOCK);
        let lower = |v: f64| ((v - limit + 0.5).max(0.) as usize) / BLOCK;
        let upper = |v: f64| ((v + limit + 0.5).max(0.) as usize) / BLOCK;
        let competitive = |x: usize, z: usize, size: usize| {
            let (x, z) = (x as f64 - 0.5, z as f64 - 0.5);
            let bound = |p: Point| {
                let dx = p.x - p.x.clamp(x, x + size as f64);
                let dz = p.z - p.z.clamp(z, z + size as f64);
                (dx * dx + dz * dz).sqrt()
            };
            bound(from) + bound(to) <= limit
        };
        for bz in lower(from.z)..=upper(from.z).min(self.maxima.len() / cols - 1) {
            for bx in lower(from.x)..=upper(from.x).min(cols - 1) {
                let (left, near) = (bx * BLOCK, bz * BLOCK);
                if self.maxima[bz * cols + bx] <= factor || !competitive(left, near, BLOCK) {
                    continue;
                }
                // A remote road in the same block as a short step need
                // not defer that step. Refine only surviving mixed blocks.
                for z in near..(near + BLOCK).min(self.cells.len() / self.width) {
                    for x in left..(left + BLOCK).min(self.width) {
                        if self.cells[z * self.width + x].factor > factor && competitive(x, z, 1) {
                            return true;
                        }
                    }
                }
            }
        }
        false
    }
}

/// Test the supported leg itself. A distance-sum test admits lateral errors on
/// long legs and would let a returning route jump to an earlier segment.
pub(crate) fn on_leg(start: &SurfacePoint, via: &SurfacePoint, end: &SurfacePoint) -> bool {
    if via == end || via == start {
        return true;
    }
    if start.surface_id != via.surface_id {
        return false;
    }
    let length = distance(start.point(), end.point());
    let along = distance(start.point(), via.point());
    length > 0.
        && along < length
        && distance(
            crate::spatial::interpolate(start.point(), end.point(), along / length),
            via.point(),
        ) <= 1e-9
}

/// Walk both paths in order, tolerating different subdivisions of the same
/// supported leg. A later intersection cannot extend the common prefix.
pub(crate) fn shared_metres<'a>(
    mut foot: &'a SurfacePoint,
    mut one: &'a [SurfacePoint],
    mut two: &'a [SurfacePoint],
) -> f64 {
    let mut metres = 0.;
    while let (Some(a), Some(b)) = (one.first(), two.first()) {
        let next = if a == b {
            one = &one[1..];
            two = &two[1..];
            a
        } else if on_leg(foot, a, b) {
            one = &one[1..];
            a
        } else if on_leg(foot, b, a) {
            two = &two[1..];
            b
        } else {
            break;
        };
        metres += distance(foot.point(), next.point());
        foot = next;
    }
    metres
}

impl TravelGrid {
    /// Limit a funded copy of the primary path at the earlier of the fork
    /// and the first exposure. A missing detour is meaningful only after a
    /// complete search. With incomplete evidence the caller grants no steps.
    pub(crate) fn before_choice(
        &self,
        origin: &SurfacePoint,
        path: &mut Vec<SurfacePoint>,
        other: Option<&[SurfacePoint]>,
    ) {
        let mut left = other.map_or(f64::INFINITY, |p| shared_metres(origin, path, p));
        let mut from = origin;
        let mut keep = 0;
        for to in path.iter_mut() {
            if left <= 0. {
                break;
            }
            let length = distance(from.point(), to.point());
            if length > 0. {
                let mut stop = (left / length).min(1.);
                self.visit(&from.surface_id, from.point(), to.point(), |lo, _, f| {
                    if lo >= stop {
                        return false;
                    }
                    if f.exposed {
                        stop = lo;
                        return false;
                    }
                    true
                });
                if stop <= 0. {
                    break;
                }
                // Cell boundaries belong to one side. Leave a dry standing
                // foot even when the first wet interval starts at the endpoint.
                let end = crate::spatial::interpolate(from.point(), to.point(), stop);
                if self
                    .at(
                        if stop == 1. {
                            &to.surface_id
                        } else {
                            &from.surface_id
                        },
                        end,
                    )
                    .exposed
                {
                    stop -= 1e-7 / length;
                    if stop <= 0. {
                        break;
                    }
                }
                if stop < 1. {
                    let p = crate::spatial::interpolate(from.point(), to.point(), stop);
                    if self.at(&from.surface_id, p).exposed {
                        break;
                    }
                    *to = SurfacePoint {
                        x: p.x,
                        y: p.y,
                        z: p.z,
                        surface_id: from.surface_id.clone(),
                    };
                    keep += 1;
                    break;
                }
                left -= length;
            } else if self.at(&to.surface_id, to.point()).exposed {
                break;
            }
            keep += 1;
            from = to;
        }
        path.truncate(keep);
    }
}
