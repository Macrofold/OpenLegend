//! Project Detour's corridor onto exact supports and sweep every physical leg.
//! A polygon or a partial search cannot authorize a movement endpoint.

use super::{
    Bounds, EPS, Point, SpatialError, SpatialProvider, SurfacePoint, coordinates, distance, id_cmp,
    lerp, valid_bounds,
};
use super::{
    recast::{Location, MAX_PATH, Mesh, Recast, Search},
    walking::outside,
};
use openlegend_simulation::{
    geometry::{NavigationAnswer, NavigationResult},
    state::{BodyProfile, NavigationRequest},
};
use std::collections::HashSet;

const PROJECTION: f64 = 0.2;

impl SpatialProvider {
    /// Physical enclosure proofs have no personal route candidates.
    pub(super) fn outside_navigation(
        &self,
        request: &NavigationRequest,
        query: impl FnOnce() -> Result<NavigationResult, SpatialError>,
    ) -> Result<NavigationAnswer, SpatialError> {
        if !request.destinations.is_empty()
            || !request.remaining.is_empty()
            || request.outside_bounds.is_none()
        {
            return Err(SpatialError::InvalidQuery);
        }
        Ok(self.checked_answer(request, query()?, None))
    }

    /// Keep the candidate selected by the ordered search, including coincident
    /// stances with different reach checks. Unindexed callers infer it from
    /// the exact supported endpoint.
    pub(super) fn checked_answer(
        &self,
        request: &NavigationRequest,
        mut result: NavigationResult,
        selected: Option<usize>,
    ) -> NavigationAnswer {
        let mut candidate = None;
        if let NavigationResult::Reached { path, .. } = &result {
            let last = path.last().unwrap_or(&request.from);
            let reaches_goal = if let Some(bounds) = &request.outside_bounds {
                outside(last.point(), bounds)
            } else {
                candidate = match selected {
                    Some(index) => (request.goal(index) == Some(last)).then_some(index),
                    None => request.goals().position(|choice| choice == last),
                };
                candidate.is_some()
            };
            if !reaches_goal || !self.route_is_clear(request, path) {
                result = if reaches_goal && path.is_empty() {
                    invalid_endpoint()
                } else {
                    unsafe_route()
                };
                candidate = None;
            }
        }
        let problem = match &result {
            NavigationResult::Reached { .. } => None,
            NavigationResult::NoRoute { .. } => {
                Some("no supported route reaches that destination.")
            }
            NavigationResult::Unavailable { .. } => {
                Some("navigation preparation is unavailable; retry the action later.")
            }
            NavigationResult::BudgetExceeded { .. } => {
                Some("the route exceeds the current navigation budget.")
            }
            NavigationResult::InvalidEndpoint { .. } | NavigationResult::UnsafeRoute { .. } => {
                Some("the proposed route does not fit this body or its supporting surfaces.")
            }
        }
        .map(str::to_owned);
        NavigationAnswer {
            comparison_incomplete: request.incomplete,
            exit: None,
            result,
            problem,
            candidate,
        }
    }

    pub(super) fn navigate_outside(
        &self,
        host: &mut Recast,
        request: &NavigationRequest,
        workspace: usize,
    ) -> Result<NavigationResult, SpatialError> {
        host.set_workspace_limit(workspace);
        let here = &request.from;
        let body = &request.body;
        let bounds = request
            .outside_bounds
            .as_ref()
            .ok_or(SpatialError::InvalidQuery)?;
        if !valid_bounds(bounds) || !self.can_stand(here, body) {
            return Ok(invalid_endpoint());
        }
        if outside(here.point(), bounds) {
            return Ok(NavigationResult::Reached {
                path: vec![],
                length: 0.0,
                travel: Default::default(),
            });
        }
        let Some(mesh) = host.mesh(body)? else {
            // A missing body profile refuses this route without invalidating
            // the installed navigation engine or the other ground actors.
            return Ok(unavailable());
        };
        let Some(start) = host.nearest(mesh, here.point())? else {
            return Ok(unsafe_route());
        };
        if !self.attaches_to_corridor(here, start, body) {
            return Ok(unsafe_route());
        }
        let external = match self.exits(host, mesh, start, body, bounds)? {
            ExitSearch::Complete(exits) => exits,
            ExitSearch::Failed(result) => return Ok(result),
        };
        let mut last = no_route();
        for to in &external.destinations {
            if !self.can_stand(to, body) {
                continue;
            }
            let Some(end) = host.nearest(mesh, to.point())? else {
                last = preserve_failure(last, unsafe_route());
                continue;
            };
            let raw = match host.path(mesh, start, end)? {
                Search::Found(points) => points,
                Search::Budget => {
                    last = preserve_failure(last, budget_exceeded());
                    continue;
                }
                Search::Disconnected => {
                    // Detour proves its projected polygons disconnected. A
                    // projection onto another floor or behind an obstacle
                    // supplies no evidence about either requested stance.
                    if !self.attaches_to_corridor(here, start, body)
                        || !self.attaches_to_corridor(to, end, body)
                    {
                        last = preserve_failure(last, unsafe_route());
                    }
                    continue;
                }
                Search::Unavailable => {
                    last = preserve_failure(last, unavailable());
                    continue;
                }
            };
            let points = std::iter::once(here.point())
                .chain(raw)
                .chain(std::iter::once(to.point()))
                .collect::<Vec<_>>();
            let path = self
                .project_corridor(&points, here, to, body)
                .or_else(|| self.repair_corner_clearance(&points, here, to, body));
            let Some(path) = path else {
                last = preserve_failure(last, unsafe_route());
                continue;
            };
            let length = std::iter::once(here)
                .chain(path.iter())
                .zip(path.iter())
                .map(|(a, b)| distance(a.point(), b.point()))
                .sum();
            return Ok(NavigationResult::Reached {
                travel: self.travel.path(here, &path),
                path,
                length,
            });
        }
        if external.overflow {
            return Ok(budget_exceeded());
        }
        if external.exterior_polygon && matches!(last, NavigationResult::NoRoute { .. }) {
            return Ok(unsafe_route());
        }
        Ok(last)
    }
    fn attaches_to_corridor(
        &self,
        foot: &SurfacePoint,
        location: Location,
        body: &BodyProfile,
    ) -> bool {
        self.scene
            .named(&foot.surface_id)
            .and_then(|support| project_onto_support(support, location.point))
            .is_some_and(|projected| self.can_walk(foot, &projected, body))
    }

    fn exits(
        &self,
        host: &mut Recast,
        mesh: Mesh,
        start: Location,
        body: &BodyProfile,
        bounds: &Bounds,
    ) -> Result<ExitSearch, SpatialError> {
        let radius = (bounds.min.x - start.point.x)
            .abs()
            .max((bounds.max.x - start.point.x).abs())
            .hypot(
                (bounds.min.z - start.point.z)
                    .abs()
                    .max((bounds.max.z - start.point.z).abs()),
            )
            + 0.16;
        let refs = match host.around(mesh, start, radius)? {
            Search::Found(refs) => refs,
            Search::Budget => return Ok(ExitSearch::Failed(budget_exceeded())),
            Search::Disconnected | Search::Unavailable => {
                return Ok(ExitSearch::Failed(unavailable()));
            }
        };
        let mut found = Exits {
            destinations: vec![],
            overflow: false,
            exterior_polygon: false,
        };
        let mut seen = HashSet::new();
        for reference in refs {
            let points = host.vertices(mesh, reference)?;
            for axis in 0..3 {
                for greater in [false, true] {
                    let edge = if greater {
                        coordinates(bounds.max)[axis] + EPS
                    } else {
                        coordinates(bounds.min)[axis] - EPS
                    };
                    let region = clip_exterior(&points, axis, edge, greater);
                    if region.is_empty() {
                        continue;
                    }
                    found.exterior_polygon = true;
                    let centre = Point {
                        x: region.iter().map(|p| p.x / region.len() as f64).sum(),
                        y: region.iter().map(|p| p.y / region.len() as f64).sum(),
                        z: region.iter().map(|p| p.z / region.len() as f64).sum(),
                    };
                    for p in std::iter::once(centre).chain(region) {
                        let area = Bounds {
                            min: Point {
                                y: p.y - PROJECTION,
                                ..p
                            },
                            max: Point {
                                y: p.y + PROJECTION,
                                ..p
                            },
                        };
                        for s in self.scene.supports_in(&area) {
                            if !s.contains(p) {
                                continue;
                            }
                            let q = s.point(p.x, p.z);
                            if (q.y - p.y).abs() > PROJECTION
                                || !outside(q.point(), bounds)
                                || !self.can_stand(&q, body)
                            {
                                continue;
                            }
                            let key = (
                                s.id.as_str(),
                                coordinates(q.point())
                                    .map(|x| if x == 0.0 { 0 } else { x.to_bits() }),
                            );
                            if !seen.insert(key) {
                                continue;
                            }
                            if found.destinations.len() == NavigationRequest::MAX_DESTINATIONS {
                                found.overflow = true;
                                return Ok(ExitSearch::Complete(found));
                            }
                            found.destinations.push(q);
                        }
                    }
                }
            }
        }
        Ok(ExitSearch::Complete(found))
    }
    fn project_corridor(
        &self,
        points: &[Point],
        from: &SurfacePoint,
        to: &SurfacePoint,
        body: &BodyProfile,
    ) -> Option<Vec<SurfacePoint>> {
        let mut path = Vec::new();
        for piece in points.windows(2) {
            let [a, b] = [piece[0], piece[1]];
            if (b.x - a.x).hypot(b.z - a.z) < 1e-7 {
                continue;
            }
            let padding = PROJECTION + EPS;
            let bounds = Bounds {
                min: Point {
                    x: a.x.min(b.x) - padding,
                    y: a.y.min(b.y) - padding,
                    z: a.z.min(b.z) - padding,
                },
                max: Point {
                    x: a.x.max(b.x) + padding,
                    y: a.y.max(b.y) + padding,
                    z: a.z.max(b.z) + padding,
                },
            };
            let candidates = self.scene.supports_in(&bounds);
            let mut times = vec![0.0, 1.0];
            for s in &candidates {
                if let Some(plane) = s.diagonal() {
                    let start = super::dot(plane.normal, a) - plane.bound;
                    let end = super::dot(plane.normal, b) - plane.bound;
                    if (start - end).abs() >= 1e-9 {
                        let t = start / (start - end);
                        if t > 1e-7 && t < 1.0 - 1e-7 && s.contains(lerp(a, b, t)) {
                            times.push(t);
                        }
                    }
                }
                for (a, b, lo, hi) in [(a.x, b.x, s.min_x, s.max_x), (a.z, b.z, s.min_z, s.max_z)] {
                    let d = b - a;
                    if d.abs() < 1e-9 {
                        continue;
                    }
                    times.extend(
                        [lo, hi]
                            .into_iter()
                            .map(|edge| (edge - a) / d)
                            .filter(|&t| t > 1e-7 && t < 1.0 - 1e-7),
                    );
                }
            }
            times.sort_by(f64::total_cmp);
            times.dedup();
            for t in times.windows(2) {
                if t[1] - t[0] < 1e-7 {
                    continue;
                }
                let first = lerp(a, b, t[0]);
                let last = lerp(a, b, t[1]);
                let mid = lerp(first, last, 0.5);
                let current = path.last().unwrap_or(from);
                let elevation =
                    |s: &super::scene::StandardSupport| (s.y_at(mid.x, mid.z) - mid.y).abs();
                let mut options = candidates
                    .iter()
                    .copied()
                    .filter(|s| s.contains(mid) && elevation(s) <= PROJECTION)
                    .collect::<Vec<_>>();
                options.sort_by(|s, t| {
                    (t.id == current.surface_id)
                        .cmp(&(s.id == current.surface_id))
                        .then_with(|| elevation(s).total_cmp(&elevation(t)))
                        .then_with(|| id_cmp(&s.id, &t.id))
                });
                let pair = options.into_iter().find_map(|s| {
                    let entry = s.point(first.x, first.z);
                    let exit = s.point(last.x, last.z);
                    (self.can_walk(current, &entry, body) && self.can_walk(&entry, &exit, body))
                        .then_some([entry, exit])
                })?;
                for p in pair {
                    Self::append_certified(&mut path, from, p)?;
                }
            }
        }
        if !self.can_walk(path.last().unwrap_or(from), to, body) {
            return None;
        }
        Self::append_certified(&mut path, from, to.clone())?;
        let mut path = self.simplify(from, path, body);
        let last = path.last().unwrap_or(from);
        if last != to {
            if path.len() == MAX_PATH || !self.can_walk(last, to, body) {
                return None;
            }
            path.push(to.clone());
        }
        Some(path)
    }
    /// The rasterized outline can shave a few millimetres off clearance where
    /// two wall faces meet. Repair only a rejected run on one named support.
    /// Preserve both endpoints and certify the replacement with full sweeps.
    fn repair_corner_clearance(
        &self,
        points: &[Point],
        from: &SurfacePoint,
        to: &SurfacePoint,
        body: &BodyProfile,
    ) -> Option<Vec<SurfacePoint>> {
        const DIAGONAL: f64 = std::f64::consts::FRAC_1_SQRT_2;
        const DIRECTIONS: [(f64, f64); 8] = [
            (1.0, 0.0),
            (-1.0, 0.0),
            (0.0, 1.0),
            (0.0, -1.0),
            (DIAGONAL, DIAGONAL),
            (-DIAGONAL, DIAGONAL),
            (-DIAGONAL, -DIAGONAL),
            (DIAGONAL, -DIAGONAL),
        ];
        // At most half a horizontal raster cell. A differently connected
        // hallway or support cannot be discovered by this repair.
        const OFFSETS: [f64; 2] = [0.02, 0.04];
        const MAX_REPAIRS: usize = 8;
        if from.surface_id != to.surface_id || points.len() < 3 || points.len() > MAX_PATH {
            return None;
        }
        let support = self.scene.named(&from.surface_id)?;
        let position = |p| project_onto_support(support, p);
        let mut path = Vec::with_capacity(points.len());
        path.push(from.clone());
        for &p in &points[1..points.len() - 1] {
            let p = position(p)?;
            if p != *path.last()? && p != *to {
                path.push(p);
            }
        }
        path.push(to.clone());
        let mut i = 1;
        let mut repairs = 0;
        while i < path.len() {
            if self.can_walk(&path[i - 1], &path[i], body) {
                i += 1;
                continue;
            }
            repairs += 1;
            if repairs > MAX_REPAIRS {
                return None;
            }
            let mut end = i;
            while end + 1 < path.len() && !self.can_walk(&path[end], &path[end + 1], body) {
                end += 1;
            }
            let move_from = (i - 1).max(1);
            let move_to = end.min(path.len() - 2);
            if move_from > move_to {
                return None;
            }
            let shifted = |point: &SurfacePoint, (x, z): (f64, f64), offset: f64| {
                position(Point {
                    x: point.x + x * offset,
                    z: point.z + z * offset,
                    ..point.point()
                })
            };
            let (direction, offset) = OFFSETS.into_iter().find_map(|offset| {
                DIRECTIONS.into_iter().find_map(|direction| {
                    let mut last = path[move_from - 1].clone();
                    for point in &path[move_from..=move_to] {
                        let next = shifted(point, direction, offset)?;
                        if !self.can_walk(&last, &next, body) {
                            return None;
                        }
                        last = next;
                    }
                    self.can_walk(&last, &path[move_to + 1], body)
                        .then_some((direction, offset))
                })
            })?;
            for point in &mut path[move_from..=move_to] {
                *point = shifted(point, direction, offset)?;
            }
            i = move_to + 2;
        }
        path.remove(0);
        // Retain the certified exact endpoint even when its last leg is tiny.
        Some(path)
    }

    /// Append a leg already swept while selecting its support. Skip only
    /// identical feet so the following leg starts at the same certified point.
    fn append_certified(
        path: &mut Vec<SurfacePoint>,
        from: &SurfacePoint,
        point: SurfacePoint,
    ) -> Option<()> {
        if path.last().unwrap_or(from) != &point {
            if path.len() >= MAX_PATH {
                return None;
            }
            path.push(point);
        }
        Some(())
    }
    fn simplify(
        &self,
        from: &SurfacePoint,
        path: Vec<SurfacePoint>,
        body: &BodyProfile,
    ) -> Vec<SurfacePoint> {
        let mut output = Vec::with_capacity(path.len());
        let mut start = from;
        let mut i = 0;
        while i < path.len() {
            let mut furthest = i;
            for j in i + 1..(i + 24).min(path.len()) {
                if path[j].surface_id != start.surface_id
                    || path[j - 1].surface_id != start.surface_id
                {
                    break;
                }
                if self.can_walk(start, &path[j], body) {
                    furthest = j;
                }
            }
            let next = &path[furthest];
            if distance(start.point(), next.point()) > 1e-7 || start.surface_id != next.surface_id {
                output.push(next.clone());
            }
            start = next;
            i = furthest + 1;
        }
        output
    }
    pub(super) fn route_is_clear(
        &self,
        request: &NavigationRequest,
        path: &[SurfacePoint],
    ) -> bool {
        if path.is_empty() {
            return self.can_stand(&request.from, &request.body);
        }
        path.len() <= MAX_PATH
            && std::iter::once(&request.from)
                .chain(path)
                .zip(path)
                .all(|(from, to)| self.can_walk(from, to, &request.body))
    }
}

fn project_onto_support(support: &super::scene::StandardSupport, p: Point) -> Option<SurfacePoint> {
    (support.contains(p) && (support.y_at(p.x, p.z) - p.y).abs() <= PROJECTION)
        .then(|| support.point(p.x, p.z))
}

fn clip_exterior(vertices: &[Point], axis: usize, edge: f64, greater: bool) -> Vec<Point> {
    let mut result = Vec::new();
    for (i, &a) in vertices.iter().enumerate() {
        let b = vertices[(i + 1) % vertices.len()];
        let (av, bv) = (coordinates(a)[axis], coordinates(b)[axis]);
        let test = |v| if greater { v >= edge } else { v <= edge };
        let (a_in, b_in) = (test(av), test(bv));
        if a_in {
            result.push(a);
        }
        if a_in != b_in {
            result.push(lerp(a, b, (edge - av) / (bv - av)));
        }
    }
    result
}
struct Exits {
    destinations: Vec<SurfacePoint>,
    overflow: bool,
    exterior_polygon: bool,
}
enum ExitSearch {
    Complete(Exits),
    Failed(NavigationResult),
}
/// An earlier incomplete candidate remains a technical result unless some
/// candidate actually succeeds.
pub(super) fn preserve_failure(old: NavigationResult, new: NavigationResult) -> NavigationResult {
    let rank = |result: &NavigationResult| match result {
        NavigationResult::Unavailable { .. } => 4,
        NavigationResult::BudgetExceeded { .. } => 3,
        NavigationResult::UnsafeRoute { .. } => 2,
        NavigationResult::InvalidEndpoint { .. } => 1,
        _ => 0,
    };
    if rank(&new) > rank(&old) { new } else { old }
}

pub(super) fn no_route() -> NavigationResult {
    NavigationResult::NoRoute {
        path: [],
        reason: None,
    }
}
pub(super) fn unavailable() -> NavigationResult {
    NavigationResult::Unavailable {
        path: [],
        reason: None,
    }
}
pub(super) fn invalid_endpoint() -> NavigationResult {
    NavigationResult::InvalidEndpoint {
        path: [],
        reason: None,
    }
}
pub(super) fn unsafe_route() -> NavigationResult {
    NavigationResult::UnsafeRoute {
        path: [],
        reason: None,
    }
}
pub(super) fn budget_exceeded() -> NavigationResult {
    NavigationResult::BudgetExceeded {
        path: [],
        reason: None,
    }
}
