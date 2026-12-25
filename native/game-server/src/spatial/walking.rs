//! Recognize actual supports, then check clearance and continuous support along a leg.

use super::{
    Bounds, EPS, Point, SKIN, SpatialProvider, SurfacePoint, distance, dot, finite, lerp, scale,
    sub,
};
use super::{
    collision::{SweepHit, clears_ground_face},
    recast::MAX_PATH,
    scene::{Shape, StandardSupport},
};
use openlegend_simulation::{
    geometry::{FlightSegment, RoutePlan, RouteQuery, SteeringWallAnswer, WalkingSegment},
    state::{BodyProfile, NavigationRequest},
};

pub(super) const SUPPORT: f64 = 0.015;

// An interior point on a vertical face makes the plane a separating axis
// up to first contact. Calculate that hit exactly rather than depending on
// a rounded shape-cast normal at shallow contact on every held step.
fn vertical_face_hit(
    shape: &Shape,
    from: Point,
    to: Point,
    body: &BodyProfile,
) -> Option<SweepHit> {
    let delta = sub(to, from);
    let horizontal = delta.x.hypot(delta.z);
    let centre = Point {
        y: from.y + body.height / 2.0,
        ..from
    };
    let radius = body.radius + SKIN;
    shape.planes.iter().enumerate().find_map(|(face, plane)| {
        let length = plane.normal.x.hypot(plane.normal.z);
        if length <= EPS || plane.normal.y.abs() > f64::EPSILON * length {
            return None;
        }
        let normal = scale(
            Point {
                y: 0.0,
                ..plane.normal
            },
            length.recip(),
        );
        let inward = -dot(normal, delta);
        if inward <= EPS * horizontal {
            return None;
        }
        let bound = plane.bound / length;
        let gap = dot(normal, centre) - bound - radius;
        if gap <= -SKIN / 2.0 || gap > inward {
            return None;
        }
        let fraction = gap.max(0.0) / inward;
        let at = lerp(
            centre,
            Point {
                y: to.y + body.height / 2.0,
                ..to
            },
            fraction,
        );
        let witness = sub(at, scale(normal, dot(normal, at) - bound));
        // Any point along the capsule's vertical axis can contact the face.
        // Clip that interval to the other planes, including a low wall's top.
        let axis = (body.height / 2.0 - body.radius).max(0.0);
        let (mut low, mut high) = (-axis, axis);
        for (index, other) in shape.planes.iter().enumerate() {
            if index == face {
                continue;
            }
            let gap = other.bound - dot(other.normal, witness) - EPS;
            if other.normal.y > EPS {
                high = high.min(gap / other.normal.y);
            } else if other.normal.y < -EPS {
                low = low.max(gap / other.normal.y);
            } else if gap < 0.0 {
                return None;
            }
        }
        (low <= high).then_some(SweepHit { fraction, normal })
    })
}

// Snap a noisy swept normal to the actual face. A true edge or sloped
// obstruction does not choose a wall tangent for a held direction.
fn wall_normal(shape: &Shape, separating: Point, delta: Point, horizontal: f64) -> Option<Point> {
    let separating_length = separating.x.hypot(separating.y).hypot(separating.z);
    if !separating_length.is_finite() || separating_length <= EPS {
        return None;
    }
    shape.planes.iter().find_map(|plane| {
        let normal = plane.normal;
        let along = normal.x.hypot(normal.z);
        if along <= EPS
            || normal.y.abs() > EPS * along
            || dot(normal, separating) < 0.9999 * along * separating_length
        {
            return None;
        }
        let normal = scale(Point { y: 0.0, ..normal }, along.recip());
        (dot(normal, delta) < -EPS * horizontal).then_some(normal)
    })
}

/// Clamping a sloped patch at its edges makes its height piecewise linear.
/// Test both ends and every crossed edge of the actual contact interval.
fn above_support(
    surface: &StandardSupport,
    from: Point,
    to: Point,
    (enter, exit): (f64, f64),
    allowance: f64,
) -> bool {
    let diagonal = surface.diagonal();
    let above = |t| {
        let mut point = lerp(from, to, t);
        if let Some(plane) = &diagonal {
            // Beyond the hypotenuse, project to its line first. The X/Z
            // clamp then selects the nearest endpoint if outside the edge.
            let gap = dot(plane.normal, point) - plane.bound;
            if gap > 0. {
                point = sub(point, scale(plane.normal, gap));
            }
        }
        point.y + allowance + SUPPORT
            >= surface.y_at(
                point.x.clamp(surface.min_x, surface.max_x),
                point.z.clamp(surface.min_z, surface.max_z),
            )
    };
    let at_edges = |a: f64, b: f64, edges: &[f64]| {
        let delta = b - a;
        delta.abs() < EPS
            || edges.iter().all(|edge| {
                let t = (edge - a) / delta;
                t <= enter || t >= exit || above(t)
            })
    };
    above(enter)
        && above(exit)
        && at_edges(from.x, to.x, &[surface.min_x, surface.max_x])
        && at_edges(from.z, to.z, &[surface.min_z, surface.max_z])
        && diagonal.as_ref().is_none_or(|plane| {
            // Projection changes at the diagonal and at perpendiculars
            // through either endpoint. Between those cuts it stays linear.
            let n = plane.normal;
            let along = |p: Point| (p.x - surface.min_x) * n.z - (p.z - surface.max_z) * n.x;
            let span =
                (surface.max_x - surface.min_x) * n.z + (surface.max_z - surface.min_z) * n.x;
            at_edges(dot(n, from), dot(n, to), &[plane.bound])
                && at_edges(along(from), along(to), &[0., span])
        })
}

impl SpatialProvider {
    fn is_on_support(&self, point: Point, surface: &StandardSupport) -> bool {
        surface.contains(point)
            && (surface.y_at(point.x, point.z) - point.y).abs() <= SUPPORT
            && (!surface.terrain || self.terrain_walkable(point))
    }

    pub(super) fn matches_named_support(&self, point: Point, id: &str) -> bool {
        self.scene
            .named(id)
            .is_some_and(|surface| self.is_on_support(point, surface))
    }

    pub(super) fn support(&self, point: Point, surface: Option<&str>) -> Option<SurfacePoint> {
        if !finite(point) {
            return None;
        }
        if let Some(surface) = surface {
            let s = self.scene.named(surface)?;
            return self
                .is_on_support(point, s)
                .then(|| s.point(point.x, point.z));
        }
        let bounds = Bounds {
            min: Point {
                y: point.y - SUPPORT,
                ..point
            },
            max: Point {
                y: point.y + SUPPORT,
                ..point
            },
        };
        let mut best = None;
        self.scene.visit_supports(&bounds, |index, support| {
            if best.is_none_or(|prior| index < prior) && self.is_on_support(point, support) {
                best = Some(index);
            }
        });
        best.map(|index| self.scene.supports[index].point(point.x, point.z))
    }

    pub(super) fn relative(
        &self,
        from: Point,
        surface: &str,
        heading: f64,
        x: f64,
        z: f64,
    ) -> Option<SurfacePoint> {
        let s = self.scene.named(surface)?;
        let dx = from.x + -heading.cos() * x + heading.sin() * z;
        let dz = from.z + heading.sin() * x + heading.cos() * z;
        let point = Point {
            x: dx,
            y: from.y,
            z: dz,
        };
        s.contains(point).then(|| s.point(dx, dz))
    }

    pub(super) fn standing_column(
        &self,
        x: f64,
        z: f64,
        y: f64,
        body: &BodyProfile,
    ) -> Option<SurfacePoint> {
        let bounds = Bounds {
            min: Point {
                x,
                y: f64::NEG_INFINITY,
                z,
            },
            max: Point {
                x,
                y: f64::INFINITY,
                z,
            },
        };
        let mut best: Option<(f64, &StandardSupport)> = None;
        self.scene.visit_supports(&bounds, |_, support| {
            let point = Point {
                x,
                y: support.y_at(x, z),
                z,
            };
            let height = (point.y - y).abs();
            if best.is_none_or(|(prior, s)| {
                height
                    .total_cmp(&prior)
                    .then_with(|| super::id_cmp(&support.id, &s.id))
                    .is_lt()
            }) && self.can_stand_on(point, support, body)
            {
                best = Some((height, support));
            }
        });
        best.map(|(_, s)| s.point(x, z))
    }

    pub(crate) fn can_stand(&self, point: &SurfacePoint, body: &BodyProfile) -> bool {
        let Some(s) = self.scene.named(&point.surface_id) else {
            return false;
        };
        self.can_stand_on(point.point(), s, body)
    }

    pub(super) fn can_stand_on(&self, p: Point, s: &StandardSupport, body: &BodyProfile) -> bool {
        if !finite(p) || !self.is_on_support(p, s) || s.slope_x.hypot(s.slope_z) > body.max_slope {
            return false;
        }
        !self.visit_walk_hits([p, p], s, &s.id, body, false, |_, _| true)
    }

    // Use the same indexed solids, supporting-face exclusion and skin rules for
    // all walking. Route checks stop at any hit. Steering needs the nearest.
    fn visit_walk_hits(
        &self,
        [a, b]: [Point; 2],
        support: &StandardSupport,
        end_id: &str,
        body: &BodyProfile,
        wall_contact: bool,
        mut hit: impl FnMut(&Shape, SweepHit) -> bool,
    ) -> bool {
        self.scene
            .visit_segment(a, b, Some(body), &mut |shape, (enter, exit)| {
                let Some(solid) = &shape.solid else {
                    return false;
                };
                if shape.id == support.id || shape.id == end_id {
                    return false;
                }
                // A cell solid keeps its blocker faces and has a separately indexed walkable top.
                if let Some(s) = shape
                    .surface
                    .map(|i| &self.scene.supports[i])
                    .or_else(|| self.scene.named(&shape.id))
                {
                    if shape.bounds.max.y <= a.y.min(b.y) + SUPPORT {
                        return false;
                    }
                    let allowance = body.radius * support.slope_x.hypot(support.slope_z);
                    if above_support(s, a, b, (enter, exit), allowance) {
                        return false;
                    }
                }
                let face = wall_contact
                    .then(|| vertical_face_hit(shape, a, b, body))
                    .flatten();
                face.or_else(|| solid.sweep(a, b, body, true))
                    .is_some_and(|contact| {
                        !clears_ground_face(&shape.planes, a, b, body) && hit(shape, contact)
                    })
            })
    }

    /// Report the first fixed obstruction on a steering leg and its safe
    /// prefix. The movement owner still checks live bodies along both legs.
    pub(super) fn steering_wall(&self, query: &WalkingSegment) -> SteeringWallAnswer {
        let WalkingSegment { from, to, body } = query;
        let a = from.point();
        let b = to.point();
        let delta = sub(b, a);
        let horizontal = delta.x.hypot(delta.z);
        if from.surface_id != to.surface_id || horizontal <= EPS {
            return if self.can_walk(from, to, body) {
                SteeringWallAnswer::Clear
            } else {
                SteeringWallAnswer::Blocked
            };
        }
        let Some(support) = self.scene.named(&from.surface_id) else {
            return SteeringWallAnswer::Blocked;
        };
        if !self.can_stand(from, body)
            || !finite(b)
            || !support.contains(b)
            || (support.y_at(b.x, b.z) - b.y).abs() > SUPPORT
        {
            return SteeringWallAnswer::Blocked;
        }

        let mut first: Option<(f64, Option<Point>)> = None;
        self.visit_walk_hits(
            [a, b],
            support,
            &to.surface_id,
            body,
            true,
            |shape, contact| {
                if first.is_none_or(|(fraction, _)| contact.fraction < fraction) {
                    first = Some((
                        contact.fraction,
                        wall_normal(shape, contact.normal, delta, horizontal),
                    ));
                }
                false
            },
        );
        match first {
            Some((hit, Some(normal))) => {
                let fraction = (hit - EPS / distance(a, b)).max(0.0);
                if support.terrain && !self.terrain_segment(a, lerp(a, b, fraction)) {
                    return SteeringWallAnswer::Blocked;
                }
                SteeringWallAnswer::Wall { fraction, normal }
            }
            None if (!support.terrain || self.terrain_segment(a, b))
                && self.can_stand(to, body) =>
            {
                SteeringWallAnswer::Clear
            }
            _ => SteeringWallAnswer::Blocked,
        }
    }

    pub(super) fn can_fly(&self, leg: &FlightSegment) -> bool {
        let departure = self.support(leg.from, None);
        let mut blocks = |shape: &super::scene::Shape, contact| {
            let Some(solid) = &shape.solid else {
                return false;
            };
            if let Some(surface) = shape.surface
                && (leg.supports.contains(&shape.id)
                    || departure
                        .as_ref()
                        .is_some_and(|support| support.surface_id == shape.id))
                && above_support(
                    &self.scene.supports[surface],
                    leg.from,
                    leg.to,
                    contact,
                    0.0,
                )
            {
                return false;
            }
            solid.sweep(leg.from, leg.to, &leg.body, false).is_some()
        };
        !self
            .scene
            .visit_segment(leg.from, leg.to, Some(&leg.body), &mut blocks)
    }

    pub(super) fn can_walk(&self, a: &SurfacePoint, b: &SurfacePoint, body: &BodyProfile) -> bool {
        if a.surface_id != b.surface_id
            && ((b.x - a.x).hypot(b.z - a.z) > EPS || (b.y - a.y).abs() > SUPPORT)
        {
            return false;
        }
        if !self.can_stand(a, body) || !self.can_stand(b, body) {
            return false;
        }
        self.walk_between_stances(a, b, body)
    }

    /// Sweep a leg whose two feet are already certified on this immutable
    /// scene for this body. Callers must use one support or a checked seam.
    pub(super) fn walk_between_stances(
        &self,
        a: &SurfacePoint,
        b: &SurfacePoint,
        body: &BodyProfile,
    ) -> bool {
        let support = self
            .scene
            .named(&a.surface_id)
            .expect("checked stance support");
        !self.visit_walk_hits(
            [a.point(), b.point()],
            support,
            &b.surface_id,
            body,
            false,
            |_, _| true,
        ) && (!support.terrain || self.terrain_segment(a.point(), b.point()))
    }

    pub(super) fn terrain_at(&self, x: i64, z: i64) -> bool {
        (x as usize) < self.width
            && (z as usize) < self.height
            && self.walkable[(z as usize) * self.width + (x as usize)]
    }

    fn terrain_walkable(&self, p: Point) -> bool {
        p.x >= 0.0
            && p.z >= 0.0
            && p.x <= (self.width - 1) as f64
            && p.z <= (self.height - 1) as f64
            && self.terrain_at(p.x.round() as i64, p.z.round() as i64)
    }

    fn terrain_segment(&self, a: Point, b: Point) -> bool {
        openlegend_simulation::geometry::travel::visit_cells(a, b, |x, z, _, _| {
            self.terrain_at(x, z)
        }) && self.terrain_walkable(b)
    }

    pub(super) fn surface_line(
        &self,
        from: &SurfacePoint,
        x: f64,
        z: f64,
        body: Option<&BodyProfile>,
    ) -> Option<Vec<SurfacePoint>> {
        let mut s = self.scene.named(&from.surface_id)?;
        let (dx, dz) = (x - from.x, z - from.z);
        let exit_at = |s: &StandardSupport| {
            let x = if dx > 0.0 {
                (s.max_x - from.x) / dx
            } else if dx < 0.0 {
                (s.min_x - from.x) / dx
            } else {
                f64::INFINITY
            };
            let z = if dz > 0.0 {
                (s.max_z - from.z) / dz
            } else if dz < 0.0 {
                (s.min_z - from.z) / dz
            } else {
                f64::INFINITY
            };
            let mut exit = 1.0_f64.min(x).min(z);
            if let Some((_, (nx, nz))) = s.terrain_half {
                let outward = nx * dx + nz * dz;
                // Ignore numerical noise on a line parallel to the seam.
                if outward > 1e-12 {
                    let inward = (s.min_x - from.x) * nx + (s.max_z - from.z) * nz;
                    exit = exit.min(inward / outward);
                }
            }
            exit
        };
        let mut path = Vec::new();
        let mut fraction: f64 = 0.0;
        // A rising interior patch can hand movement back to the original support.
        while path.len() < MAX_PATH {
            let exit = fraction.max(exit_at(s));
            let current_point = |t| {
                let (x, z) = (from.x + dx * t, from.z + dz * t);
                Point {
                    x,
                    y: s.y_at(x, z),
                    z,
                }
            };
            let start = current_point(fraction);
            let end = current_point(exit);
            let bounds = Bounds {
                min: Point {
                    x: start.x.min(end.x),
                    y: start.y.min(end.y) - SUPPORT,
                    z: start.z.min(end.z),
                },
                max: Point {
                    x: start.x.max(end.x),
                    y: start.y.max(end.y) + SUPPORT,
                    z: start.z.max(end.z),
                },
            };
            let mut next = None;
            self.scene.visit_supports(&bounds, |index, candidate| {
                if candidate.id == s.id {
                    return;
                }
                // An ascending support can meet our plane before its footprint
                // ends. At an outer edge either direction can change support.
                let rise =
                    (candidate.slope_x - s.slope_x) * dx + (candidate.slope_z - s.slope_z) * dz;
                let candidate_exit = exit_at(candidate);
                let seam = (rise > 0.0)
                    .then(|| {
                        let offset = candidate.y_at(start.x, start.z) - start.y;
                        if offset.abs() <= EPS {
                            fraction
                        } else {
                            fraction - offset / rise
                        }
                    })
                    .filter(|crossing| {
                        (fraction..exit.min(candidate_exit)).contains(crossing)
                            && candidate.contains(current_point(*crossing))
                    })
                    .unwrap_or(exit);
                if seam >= 1.0
                    || candidate_exit <= seam
                    || next.as_ref().is_some_and(|(earlier, order, _, _, _)| {
                        seam > *earlier || (seam == *earlier && index >= *order)
                    })
                {
                    return;
                }
                let cut = current_point(seam);
                if !candidate.contains(cut) {
                    return;
                }
                let mut end = s.point(cut.x, cut.z);
                let entry = candidate.point(end.x, end.z);
                // A previous step may have stopped partway through this vertical seam.
                if path.is_empty()
                    && seam == 0.0
                    && (end.y.min(entry.y)..=end.y.max(entry.y)).contains(&from.y)
                    && (entry.y - end.y).abs() <= SUPPORT
                {
                    end.y = from.y;
                }
                if body.map_or_else(
                    || (entry.y - end.y).abs() <= SUPPORT,
                    |body| self.can_walk(&end, &entry, body),
                ) {
                    next = Some((seam, index, candidate, end, entry));
                }
            });
            let (end, next) = match next {
                Some((seam, _, candidate, end, entry)) => (end, Some((seam, candidate, entry))),
                None => (s.point(end.x, end.z), None),
            };
            if body.is_some_and(|body| !self.can_walk(path.last().unwrap_or(from), &end, body)) {
                return None;
            }
            path.push(end);
            let Some((seam, candidate, entry)) = next else {
                return (exit == 1.0 || body.is_none()).then_some(path);
            };
            path.push(entry);
            fraction = seam;
            s = candidate;
        }
        None
    }

    pub(super) fn route<'a>(
        &'a self,
        query: &RouteQuery,
        samples: &mut Vec<super::approach::Sample<'a>>,
        avoid_exposure: bool,
    ) -> RoutePlan {
        match query {
            RouteQuery::Surface { from, to, body } => {
                self.surface_route(from, to, body, avoid_exposure)
            }
            RouteQuery::Outside { from, bounds, body } => self.outside_route(from, bounds, body),
            RouteQuery::Approach { .. } => self.approach_route(query, samples, avoid_exposure),
        }
    }

    pub(super) fn pending_route(
        &self,
        from: &SurfacePoint,
        destinations: Vec<SurfacePoint>,
        body: &BodyProfile,
        outside_bounds: Option<Bounds>,
    ) -> RoutePlan {
        RoutePlan::Pending {
            path: [],
            expanded: 0,
            request: NavigationRequest {
                avoid_exposure: false,
                wait: None,
                from: from.clone(),
                destinations,
                remaining: Vec::new(),
                incomplete: false,
                max_metres: None,
                refresh: false,
                routing: None,
                approach: None,
                outside_bounds,
                body: body.clone(),
                geometry_revision: self.revision,
            },
        }
    }

    fn surface_route(
        &self,
        from: &SurfacePoint,
        to: &SurfacePoint,
        body: &BodyProfile,
        avoid_exposure: bool,
    ) -> RoutePlan {
        if !self.can_stand(from, body) || !self.can_stand(to, body) {
            return RoutePlan::InvalidEndpoint {
                path: [],
                expanded: 0,
            };
        }
        self.direct_route(from, to, body)
            .filter(|route| self.direct_is_optimal(from, to, route, avoid_exposure))
            .unwrap_or_else(|| self.pending_route(from, vec![to.clone()], body, None))
    }

    /// A clear segment alone says nothing about the speed of a detour.
    pub(super) fn direct_is_optimal(
        &self,
        from: &SurfacePoint,
        to: &SurfacePoint,
        route: &RoutePlan,
        avoid_exposure: bool,
    ) -> bool {
        let RoutePlan::Reached { travel, path, .. } = route else {
            return false;
        };
        let stops = if path.is_empty() {
            std::slice::from_ref(to)
        } else {
            path.as_slice()
        };
        if travel.exposure_metres > 0.0
            || (avoid_exposure
                && stops
                    .iter()
                    .any(|p| self.travel.at(&p.surface_id, p.point()).exposed))
        {
            return false;
        }
        let lower = distance(from.point(), to.point());
        lower == travel.metres
            && (lower == 0.0
                || !self.travel.any_faster(
                    from.point(),
                    to.point(),
                    travel.seconds,
                    lower / travel.seconds,
                ))
    }

    /// Probe checked endpoints without constructing a pending request for
    /// every failed stance. Keep any distinct terminal foot, however close.
    pub(super) fn direct_route(
        &self,
        from: &SurfacePoint,
        to: &SurfacePoint,
        body: &BodyProfile,
    ) -> Option<RoutePlan> {
        if from.surface_id == to.surface_id {
            if self.walk_between_stances(from, to, body) {
                let length = distance(from.point(), to.point());
                return Some(RoutePlan::Reached {
                    travel: self
                        .travel
                        .segment(&from.surface_id, from.point(), to.point()),
                    path: if from == to { vec![] } else { vec![to.clone()] },
                    length,
                    expanded: 0,
                });
            }
        } else {
            for seam in [
                SurfacePoint {
                    surface_id: to.surface_id.clone(),
                    ..from.clone()
                },
                SurfacePoint {
                    surface_id: from.surface_id.clone(),
                    ..to.clone()
                },
            ] {
                if self.can_walk(from, &seam, body) && self.can_walk(&seam, to, body) {
                    let length =
                        distance(from.point(), seam.point()) + distance(seam.point(), to.point());
                    let path = vec![seam, to.clone()];
                    return Some(RoutePlan::Reached {
                        travel: self.travel.path(from, &path),
                        path,
                        length,
                        expanded: 0,
                    });
                }
            }
            if let Some(mut path) = self.surface_line(from, to.x, to.z, Some(body)) {
                if path.last().is_some_and(|p| p.surface_id == to.surface_id) {
                    path.pop();
                }
                let end = path.last().unwrap_or(from);
                if path.len() < MAX_PATH && self.can_walk(end, to, body) {
                    path.push(to.clone());
                    let length = std::iter::once(from)
                        .chain(path.iter())
                        .zip(path.iter())
                        .map(|(a, b)| distance(a.point(), b.point()))
                        .sum();
                    return Some(RoutePlan::Reached {
                        travel: self.travel.path(from, &path),
                        path,
                        length,
                        expanded: 0,
                    });
                }
            }
        }
        None
    }

    fn outside_route(&self, from: &SurfacePoint, bounds: &Bounds, body: &BodyProfile) -> RoutePlan {
        if !super::valid_bounds(bounds) || !self.can_stand(from, body) {
            return RoutePlan::InvalidEndpoint {
                path: [],
                expanded: 0,
            };
        }
        if outside(from.point(), bounds) {
            return RoutePlan::Reached {
                path: vec![],
                length: 0.0,
                travel: Default::default(),
                expanded: 0,
            };
        }
        if let Some(s) = self.scene.named(&from.surface_id) {
            for (x, z) in [
                (bounds.min.x - EPS, from.z),
                (bounds.max.x + EPS, from.z),
                (from.x, bounds.min.z - EPS),
                (from.x, bounds.max.z + EPS),
            ] {
                let to = s.point(x, z);
                if outside(to.point(), bounds)
                    && self.can_stand(&to, body)
                    && let Some(direct) = self.direct_route(from, &to, body)
                {
                    return direct;
                }
            }
        }
        self.pending_route(from, vec![], body, Some(bounds.clone()))
    }
}

pub(super) fn outside(p: Point, b: &Bounds) -> bool {
    p.x < b.min.x
        || p.x > b.max.x
        || p.y < b.min.y
        || p.y > b.max.y
        || p.z < b.min.z
        || p.z > b.max.z
}
