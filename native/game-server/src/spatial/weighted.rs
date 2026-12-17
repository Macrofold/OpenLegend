//! One knowledge-scoped A* for every eligible contact. Time is normalized
//! to a pace of 1 m/s. A uniform pace multiplier cannot change this order.
use super::{
    Bounds, NavigationBuild, Point, SpatialError, SpatialProvider, SurfacePoint, distance,
    navigation::{budget_exceeded, invalid_endpoint, no_route, unavailable, unsafe_route},
    recast::{Columns, MAX_PATH, Product, SEARCH_NODES},
    walking::SUPPORT,
};
use openlegend_simulation::{
    geometry::{NavigationAnswer, NavigationResult, RoutePlan, SightRay, travel::TravelCost},
    host::ByteBudget,
    state::NavigationRequest,
};
use std::{
    cmp::Ordering,
    collections::{BinaryHeap, HashMap},
    sync::Arc,
};

#[derive(Clone, Copy)]
struct Score {
    cost: TravelCost,
    // For firm avoidance only, positive wet travel is legal until the first exit.
    escaping: bool,
    exit_time: f64,
}
impl Score {
    fn cmp(&self, other: &Self) -> Ordering {
        self.exit_time
            .total_cmp(&other.exit_time)
            .then_with(|| self.cost.cmp_time(&other.cost))
    }
}

struct Offer {
    goal: usize,
    path: Vec<SurfacePoint>,
    score: Score,
}

struct Search<'a> {
    world: &'a SpatialProvider,
    request: &'a NavigationRequest,
    goals: Vec<(usize, &'a SurfacePoint)>,
    winner: Option<Offer>,
    exit: Option<Offer>,
    incomplete: bool,
}

impl Search<'_> {
    fn origin(&self) -> Score {
        let p = &self.request.from;
        Score {
            cost: TravelCost::default(),
            exit_time: 0.,
            escaping: self.request.avoid_exposure
                && self.world.travel.at(&p.surface_id, p.point()).exposed,
        }
    }

    /// Check the full open interval in addition to the exact stopping foot.
    /// Touching a wet corner for zero seconds does not constitute a crossing.
    fn extend(&self, mut score: Score, from: &SurfacePoint, to: &SurfacePoint) -> Option<Score> {
        let grid = &self.world.travel;
        let delta = grid.segment(&from.surface_id, from.point(), to.point());
        score.cost.metres += delta.metres;
        if self
            .request
            .max_metres
            .is_some_and(|max| score.cost.metres > max)
        {
            return None;
        }
        if self.request.avoid_exposure {
            if delta.exposure_metres > 0. {
                if !score.escaping || delta.entries > 1 {
                    return None;
                }
                let mut wet_start = false;
                grid.visit(
                    &from.surface_id,
                    from.point(),
                    to.point(),
                    |_, _, ground| {
                        wet_start = ground.exposed;
                        false
                    },
                );
                if !wet_start {
                    return None;
                }
                score.exit_time += delta.exposure_seconds;
            }
            // Movement can end a tick on any waypoint. A dry leg ending
            // exactly on the wet side of a boundary has zero wet distance.
            let wet_end = grid.at(&to.surface_id, to.point()).exposed;
            if wet_end && (!score.escaping || delta.exposure_metres < delta.metres) {
                return None;
            }
            score.escaping = wet_end;
        }
        score.cost.seconds += delta.seconds;
        score.cost.exposure_metres += delta.exposure_metres;
        score.cost.exposure_seconds += delta.exposure_seconds;
        Some(score)
    }

    fn price(&self, path: &[SurfacePoint]) -> Option<Score> {
        std::iter::once(&self.request.from)
            .chain(path)
            .zip(path)
            .try_fold(self.origin(), |s, (a, b)| self.extend(s, a, b))
    }

    fn offer(&mut self, goal: usize, path: Vec<SurfacePoint>, score: Score) {
        let last = path.last().unwrap_or(&self.request.from);
        if self.request.avoid_exposure
            && self.world.travel.at(&last.surface_id, last.point()).exposed
        {
            return;
        }
        if self.winner.as_ref().is_some_and(|best| {
            !score
                .cmp(&best.score)
                .then_with(|| goal.cmp(&best.goal))
                .is_lt()
        }) {
            return;
        }
        if path.len() > MAX_PATH {
            self.incomplete = true;
            return;
        }
        self.winner = Some(Offer { goal, path, score });
    }

    fn estimate(&self, point: Point) -> f64 {
        let mut nearest = f64::INFINITY;
        for (_, goal) in &self.goals {
            // Any single axis bounds the full distance. Keep the shared
            // compensated calculation for every possible improvement.
            if (point.x - goal.x).abs() < nearest
                && (point.z - goal.z).abs() < nearest
                && (point.y - goal.y).abs() < nearest
            {
                nearest = nearest.min(distance(point, goal.point()));
            }
        }
        nearest / self.world.travel.max_factor()
    }

    fn beaten(&self, exit: f64, time: f64) -> bool {
        self.winner.as_ref().is_some_and(|w| {
            exit > w.score.exit_time
                || (exit == w.score.exit_time && time > w.score.cost.seconds + 1e-10)
        })
    }

    fn run(
        &mut self,
        mut columns: Columns<'_>,
        cancelled: &mut impl FnMut() -> bool,
    ) -> Result<(), SpatialError> {
        let request = self.request;
        let mut frontier = Frontier::default();
        let exit_only = request.avoid_exposure
            && self
                .goals
                .iter()
                .all(|(_, p)| self.world.travel.at(&p.surface_id, p.point()).exposed);
        let origin = self.origin();
        let escaping = origin.escaping;
        if exit_only && !escaping {
            return Ok(());
        }
        let column = columns.address(request.from.point());
        let start = columns.get(self.world, column, cancelled)?;
        // An exact endpoint can stand inside the raster's eroded rim. Permit
        // a short connector only on its own sheet and certify every such leg.
        let attaches = |foot: &SurfacePoint, bounds: &Bounds| {
            let dx = foot.x - foot.x.clamp(bounds.min.x, bounds.max.x);
            let dz = foot.z - foot.z.clamp(bounds.min.z, bounds.max.z);
            dx.hypot(dz) <= request.body.radius + 0.2
        };
        let initial_time = self.estimate(request.from.point());
        for (piece, patch) in start.patches.iter().enumerate() {
            if self.world.scene.supports[patch.support].id == request.from.surface_id
                && (patch.contains(request.from.point()) || attaches(&request.from, &patch.bounds))
            {
                frontier.push(
                    self,
                    initial_time,
                    Label {
                        column,
                        piece,
                        point: request.from.point(),
                        previous: None,
                        join: None,
                        score: origin,
                        obsolete: false,
                    },
                );
            }
        }
        if frontier.labels.is_empty() {
            self.incomplete = true;
            return Ok(());
        }
        let mut pinned = HashMap::from([(column, start)]);
        while let Some(next) = frontier.queue.pop() {
            if cancelled() {
                return Err(SpatialError::NavigationUnavailable);
            }
            let id = next.id;
            let node = frontier.labels[id];
            if node.obsolete {
                continue;
            }
            if self.beaten(next.exit, next.time)
                || (exit_only
                    && self
                        .exit
                        .as_ref()
                        .is_some_and(|exit| exit.score.exit_time < next.exit))
            {
                break;
            }
            let product = pinned[&node.column].clone();
            let patch = &product.patches[node.piece];
            let sheet = &self.world.scene.supports[patch.support];
            let from = if node.previous.is_none() {
                request.from.clone()
            } else {
                sheet.point(node.point.x, node.point.z)
            };
            if escaping
                && !node.score.escaping
                && !self.world.travel.at(&from.surface_id, from.point()).exposed
                && self
                    .exit
                    .as_ref()
                    .is_none_or(|e| node.score.cmp(&e.score).is_lt())
            {
                if let Some(path) = frontier.path(self.world, &pinned, id, &request.from) {
                    self.exit = Some(Offer {
                        goal: 0,
                        path,
                        score: node.score,
                    });
                } else {
                    self.incomplete = true;
                }
            }
            if exit_only && !node.score.escaping {
                continue;
            }
            for i in 0..self.goals.len() {
                let (goal, to) = self.goals[i];
                if to.surface_id != sheet.id
                    || !(patch.contains(to.point()) || attaches(to, &patch.bounds))
                {
                    continue;
                }
                if let Some(score) = self.extend(node.score, &from, to)
                    && !self.beaten(score.exit_time, score.cost.seconds)
                    && self.world.walk_between_stances(&from, to, &request.body)
                {
                    let Some(mut path) = frontier.path(self.world, &pinned, id, &request.from)
                    else {
                        self.incomplete = true;
                        continue;
                    };
                    if path.last().unwrap_or(&request.from) != to {
                        path.push(to.clone());
                    }
                    self.offer(goal, path, score);
                }
            }
            if frontier.exhausted {
                self.incomplete = true;
                break;
            }
            for column in columns.neighbors(node.column, &patch.bounds) {
                if !pinned.contains_key(&column) {
                    // Before paying for a cold tile, rule it out only if even
                    // top speed through it loses to an already certified path.
                    // Keep ties, every eligible goal and forced exits.
                    if self.winner.is_some()
                        && !node.score.escaping
                        && self.goals.iter().all(|(_, goal)| {
                            let metres = columns.distance_via(column, from.point(), goal.point());
                            let time =
                                node.score.cost.seconds + metres / self.world.travel.max_factor();
                            self.beaten(node.score.exit_time, time)
                        })
                    {
                        continue;
                    }
                    let product = columns.get(self.world, column, cancelled)?;
                    pinned.insert(column, product);
                }
                for (piece, target) in pinned[&column].patches.iter().enumerate() {
                    if column == node.column && piece == node.piece {
                        continue;
                    }
                    let next_sheet = &self.world.scene.supports[target.support];
                    let exit = (node.score.escaping && !target.footing.exposed)
                        .then(|| request.from.point());
                    patch.portals(target, exit, |mut p| {
                        if frontier.exhausted {
                            return;
                        }
                        // A higher-index wet cell owns its half-metre boundary.
                        // Enter the intended side far enough to stand on it.
                        if patch.support == target.support
                            && patch.footing != target.footing
                            && self.world.travel.at(&sheet.id, p) != target.footing
                        {
                            p = target.interior(p);
                        }
                        let end = sheet.point(p.x, p.z);
                        let Some(mut score) = self.extend(node.score, &from, &end) else {
                            return;
                        };
                        let crossing =
                            (patch.support != target.support).then(|| next_sheet.point(p.x, p.z));
                        let entry = crossing.as_ref().unwrap_or(&end);
                        if crossing.is_some() {
                            if (end.y - entry.y).abs() > SUPPORT {
                                return;
                            }
                            let Some(cross) = self.extend(score, &end, entry) else {
                                return;
                            };
                            score = cross;
                        }
                        let label = Label {
                            column,
                            piece,
                            point: entry.point(),
                            previous: Some(id),
                            join: crossing.as_ref().map(|_| (patch.support, end.point())),
                            score,
                            obsolete: false,
                        };
                        if frontier.dominated(self, &label) {
                            return;
                        }
                        let time = score.cost.seconds + self.estimate(label.point);
                        if !self.beaten(score.exit_time, time)
                            && self.world.can_stand_on(end.point(), sheet, &request.body)
                            && self.world.walk_between_stances(&from, &end, &request.body)
                            && (crossing.is_none()
                                || self.world.can_walk(&end, entry, &request.body))
                        {
                            frontier.push(self, time, label);
                        }
                    });
                }
            }
        }
        Ok(())
    }

    /// Replace only turns whose whole supported span is clearer or equally
    /// good. The comparison preserves the exit objective and exposure.
    fn simplify(&self, offer: &mut Offer) {
        let mut path: Vec<SurfacePoint> = Vec::with_capacity(offer.path.len());
        for foot in offer.path.drain(..) {
            while let Some(via) = path.last() {
                let from = if path.len() > 1 {
                    &path[path.len() - 2]
                } else {
                    &self.request.from
                };
                if from.surface_id != foot.surface_id || via.surface_id != foot.surface_id {
                    break;
                }
                let grid = &self.world.travel;
                let straight = grid.segment(&from.surface_id, from.point(), foot.point());
                let left = grid.segment(&from.surface_id, from.point(), via.point());
                let right = grid.segment(&from.surface_id, via.point(), foot.point());
                if straight.seconds > left.seconds + right.seconds
                    || straight.exposure_metres > left.exposure_metres + right.exposure_metres
                    || straight.exposure_seconds > left.exposure_seconds + right.exposure_seconds
                    || (self.request.avoid_exposure && straight.exposure_metres > 0.)
                    || !self
                        .world
                        .walk_between_stances(from, &foot, &self.request.body)
                {
                    break;
                }
                path.pop();
            }
            if path.last().unwrap_or(&self.request.from) != &foot {
                path.push(foot);
            }
        }
        offer.path = path;
    }
}

#[derive(Clone, Copy)]
struct Label {
    column: [i32; 2],
    piece: usize,
    point: Point,
    join: Option<(usize, Point)>,
    previous: Option<usize>,
    score: Score,
    obsolete: bool,
}

#[derive(PartialEq, Eq, Hash)]
struct Key([i32; 2], usize, u64, u64, bool);
impl Label {
    fn key(&self) -> Key {
        Key(
            self.column,
            self.piece,
            self.point.x.to_bits(),
            self.point.z.to_bits(),
            self.score.escaping,
        )
    }
}

#[derive(PartialEq)]
struct Next {
    exit: f64,
    time: f64,
    id: usize,
}
impl Eq for Next {}
impl Ord for Next {
    fn cmp(&self, other: &Self) -> Ordering {
        other
            .exit
            .total_cmp(&self.exit)
            .then_with(|| other.time.total_cmp(&self.time))
            .then_with(|| other.id.cmp(&self.id))
    }
}
impl PartialOrd for Next {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

#[derive(Default)]
struct Frontier {
    labels: Vec<Label>,
    queue: BinaryHeap<Next>,
    by_point: HashMap<Key, Vec<usize>>,
    exhausted: bool,
}

impl Frontier {
    fn dominated(&self, search: &Search<'_>, label: &Label) -> bool {
        self.by_point.get(&label.key()).is_some_and(|prior| {
            prior.iter().any(|&i| {
                let earlier = self.labels[i].score;
                !earlier.cmp(&label.score).is_gt()
                    && (search.request.max_metres.is_none()
                        || earlier.cost.metres <= label.score.cost.metres)
            })
        })
    }

    fn push(&mut self, search: &Search<'_>, time: f64, label: Label) {
        let exit = label.score.exit_time;
        if self.labels.len() == SEARCH_NODES {
            self.exhausted = true;
            return;
        }
        let id = self.labels.len();
        let prior = self.by_point.entry(label.key()).or_default();
        prior.retain(|&i| {
            let earlier = &mut self.labels[i];
            if !label.score.cmp(&earlier.score).is_gt()
                && (search.request.max_metres.is_none()
                    || earlier.score.cost.metres >= label.score.cost.metres)
            {
                earlier.obsolete = true;
            }
            !earlier.obsolete
        });
        prior.push(id);
        self.labels.push(label);
        self.queue.push(Next { exit, time, id });
    }

    fn path(
        &self,
        world: &SpatialProvider,
        pinned: &HashMap<[i32; 2], Arc<Product>>,
        mut i: usize,
        origin: &SurfacePoint,
    ) -> Option<Vec<SurfacePoint>> {
        let mut steps = Vec::new();
        loop {
            let label = self.labels[i];
            let Some(parent) = label.previous else {
                break;
            };
            let support = pinned[&label.column].patches[label.piece].support;
            steps.push(world.scene.supports[support].point(label.point.x, label.point.z));
            if let Some((sheet, p)) = label.join {
                steps.push(world.scene.supports[sheet].point(p.x, p.z));
            }
            if steps.len() > MAX_PATH {
                return None;
            }
            i = parent;
        }
        steps.reverse();
        steps.dedup();
        if steps.first() == Some(origin) {
            steps.remove(0);
        }
        Some(steps)
    }
}

impl SpatialProvider {
    /// Resolve all interchangeable goals under the same exact scene. A
    /// direct incumbent remains available if the raster loses a narrow way.
    pub(super) fn weighted_navigation(
        &self,
        opening: &SpatialProvider,
        request: &NavigationRequest,
        reach: &[Option<SightRay>],
        budget: &ByteBudget,
        workspace: usize,
        build: NavigationBuild<'_>,
        cancelled: &mut impl FnMut() -> bool,
    ) -> Result<NavigationAnswer, SpatialError> {
        if request.outside_bounds.is_some()
            || request.destinations.is_empty()
            || request.destinations.len() > NavigationRequest::MAX_DESTINATIONS
            || request.remaining.len() > NavigationRequest::MAX_DESTINATIONS
            || (!reach.is_empty() && reach.len() != request.goals().count())
            || request
                .max_metres
                .is_some_and(|cap| !cap.is_finite() || cap < 0.)
        {
            return Err(SpatialError::InvalidQuery);
        }
        if !self.can_stand(&request.from, &request.body) {
            return Ok(self.checked_answer(request, invalid_endpoint(), None));
        }
        let mut search = Search {
            world: self,
            request,
            goals: Vec::new(),
            winner: None,
            exit: None,
            incomplete: request.incomplete,
        };
        for (i, to) in request.goals().enumerate() {
            if !self.can_stand(to, &request.body)
                || request
                    .approach
                    .as_ref()
                    .is_some_and(|a| !self.reaches_contact(to.point(), a, &request.body))
                || reach.get(i).is_some_and(|ray| {
                    !ray.as_ref()
                        .is_some_and(|r| self.interaction_line(r.from, r.to, true))
                })
                || search.goals.iter().any(|(_, point)| *point == to)
            {
                continue;
            }
            search.goals.push((i, to));
            if let Some(RoutePlan::Reached { path, .. }) =
                self.direct_route(&request.from, to, &request.body)
                && let Some(score) = search.price(&path)
            {
                search.offer(i, path, score);
            }
        }
        if search.goals.is_empty() {
            let failure = if request.incomplete {
                budget_exceeded()
            } else {
                invalid_endpoint()
            };
            return Ok(self.checked_answer(request, failure, None));
        }
        let mut failure = no_route();
        // Charge labels, per-sample history, heap and pinned-column handles
        // against the same deterministic search allowance as the corridor.
        let scratch = SEARCH_NODES
            * (size_of::<Label>()
                + size_of::<Next>()
                + 2 * size_of::<(Key, Vec<usize>)>()
                + 8 * size_of::<usize>());
        let route = (|| {
            let limit = workspace
                .checked_sub(scratch)
                .ok_or(SpatialError::NavigationUnavailable)?;
            let _funding = budget.reserve(scratch)?;
            let generator = opening
                .with_recast(|r| r.generator().ok_or(SpatialError::NavigationUnavailable))?;
            let columns = generator.columns(&request.body, budget, limit, build)?;
            search.run(columns, cancelled)
        })();
        match route {
            Err(SpatialError::NavigationUnavailable) => {
                search.incomplete = true;
                failure = unavailable();
            }
            Err(other) => return Err(other),
            Ok(()) if search.incomplete => failure = budget_exceeded(),
            Ok(()) => {}
        }
        if cancelled() {
            return Ok(self.checked_answer(request, unavailable(), None));
        }
        let mut answer = if let Some(mut offer) = search.winner.take() {
            search.simplify(&mut offer);
            let travel = self.travel.path(&request.from, &offer.path);
            if search.price(&offer.path).is_none() {
                self.checked_answer(request, unsafe_route(), None)
            } else {
                self.checked_answer(
                    request,
                    NavigationResult::Reached {
                        length: travel.metres,
                        travel,
                        path: offer.path,
                    },
                    Some(offer.goal),
                )
            }
        } else {
            let mut answer = self.checked_answer(request, failure, None);
            if !search.incomplete
                && let Some(exit) = search.exit
                && !exit.path.is_empty()
                && self.route_is_clear(request, &exit.path)
            {
                answer.exit = Some(exit.path);
            }
            answer
        };
        answer.comparison_incomplete = search.incomplete;
        Ok(answer)
    }
}
