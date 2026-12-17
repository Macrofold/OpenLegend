//! Optional comparisons use the traveler's permitted view. A choice can only
//! consume a still-valid suffix of one of the server's funded paths.
use super::*;
use crate::geometry::{
    GeometryQueries, GuardedRoutePlan, RoutePlan, RouteQuery,
    travel::{TravelCost, TravelGrid},
};
use crate::host::retained_size::HeapBytes;
use crate::state::{ApproachGoal, SurfacePoint};
use std::mem::size_of;

pub struct RuntimeTrip {
    pub queries: GeometryQueries,
    pub structures: Option<Arc<crate::assembly::scene::StructureScene>>,
    pub active: Option<String>,
    pub exposure_label: Option<String>,
    revision: Option<u64>,
    life: Option<u64>,
    privacy_revision: u64,
    origin: SurfacePoint,
    underway: Vec<SurfacePoint>,
    approach: Option<ApproachGoal>,
    pace: f64,
    grid: Arc<TravelGrid>,
    _custody: ByteReservation,
}

pub struct TripOption {
    pub travel: TravelCost,
    pub crossings: Vec<(f64, f64)>,
    pub avoid: bool,
    pub exit_target: Option<SurfacePoint>,
    work_candidate: Option<usize>,
    path: Vec<SurfacePoint>,
    _custody: ByteReservation,
}

pub(crate) struct TripSelection {
    pub active: Option<String>,
    pub avoid: bool,
    pub plan: GuardedRoutePlan,
    pub work_candidate: Option<usize>,
}

impl NativeWorldSession {
    /// Capture a character's permitted geography and one goal. Execute on
    /// the spatial worker and retain only the controller's latest offer.
    pub fn trip(
        &self,
        account: &str,
        actor: &str,
        point: Option<&SurfacePoint>,
        storage: Option<&StorageApproach>,
        active: Option<&str>,
    ) -> Result<Option<RuntimeTrip>, RuntimeError> {
        self.prepare_trip(account, actor, point, storage, active, true)
    }

    fn trip_reader(
        &self,
        account: &str,
        actor: &str,
    ) -> Result<Option<(&crate::simulation::SimulationState, &crate::state::Entity)>, RuntimeError>
    {
        self.require_active()?;
        let accepted = self.session.accepted().map_err(failure)?;
        accepted
            .require_player_read(account, actor)
            .map_err(failure)?;
        let state = &accepted.state;
        let Some(entity) = state.physical.entities.get(actor) else {
            return Ok(None);
        };
        // The current walk can itself block steering while still allowing
        // comparison. Check physical eligibility separately from takeover.
        if crate::reception::vision_parameters(&state.installed, entity).radius == 0.
            || matches!(
                crate::time::steering_eligibility(state, entity).map_err(failure)?,
                crate::time::SteeringEligibility::Unavailable
            )
            || state
                .installed
                .capabilities
                .capability_blocked(Some(entity), "actions")
                .map_err(failure)?
        {
            return Ok(None);
        }
        Ok(Some((state, entity)))
    }

    fn prepare_trip(
        &self,
        account: &str,
        actor: &str,
        point: Option<&SurfacePoint>,
        storage: Option<&StorageApproach>,
        active: Option<&str>,
        retain_prefix: bool,
    ) -> Result<Option<RuntimeTrip>, RuntimeError> {
        let Some((state, entity)) = self.trip_reader(account, actor)? else {
            return Ok(None);
        };
        let Some(origin) = entity.supported_position() else {
            return Ok(None);
        };
        let pace = state
            .installed
            .movement_speed_at(entity, state.physical.header.sim_time)
            .map_err(failure)?;
        if !pace.is_finite() || pace <= 0. {
            return Ok(None);
        }
        let action = entity.actor.as_ref().and_then(|a| a.action.as_ref());
        let (to, approach, revision) = match (active, point, storage) {
            (Some(id), None, None) => {
                let Some(a) = action.filter(|a| a.id == id && a.can_compare_routes()) else {
                    return Ok(None);
                };
                (
                    // The destination field can name a target beyond reach.
                    // Route to the admitted foot, or the goal beyond a held fork.
                    if a.route_choice.is_some() {
                        a.destination.as_ref().map(|p| p.physical())
                    } else {
                        a.path.last()
                    },
                    a.approach.as_deref(),
                    a.route_revision,
                )
            }
            (None, Some(to), None) => (Some(to), None, None),
            (None, None, Some(s)) => (None, Some(&s.0), None),
            _ => return Ok(None),
        };
        // Keep the path being followed when the panel opened. Normal movement
        // may advance along the shared prefix, never past a divergent turn.
        let underway = action
            .filter(|a| retain_prefix && a.navigation.is_none() && a.ground_wait.is_none())
            .map(|a| a.path.as_slice())
            .unwrap_or_default();
        let label = state
            .installed
            .geometry
            .spatial
            .map_navigation
            .as_ref()
            .and_then(|m| m.exposure_label.as_ref());
        let mut custody = self.budget.reserve(
            label.map_or(0, String::len)
                + size_of::<RuntimeTrip>()
                + size_of::<RouteQuery>()
                + active.map_or(0, str::len)
                + origin.surface_id.len() * 2
                + entity.ordinary_body_profile().id.len()
                + to.map_or(0, |p| p.surface_id.len())
                + approach
                    .and_then(|g| g.support_surface_id.as_ref())
                    .map_or(0, String::len),
        )?;
        custody.resize(
            custody.bytes()
                + underway
                    .iter()
                    .map(|p| size_of::<SurfacePoint>() + p.surface_id.len())
                    .sum::<usize>(),
        )?;
        let mut queries = GeometryQueries::new(self.navigation_binding(state)?);
        // Only a new trip can drop a firm restriction. Inspecting the
        // remaining trip must keep it, including during stance selection.
        queries.avoid_exposure = active.is_some() && action.is_some_and(|a| a.avoid_exposure);
        queries.routing =
            GeometryQueries::character_routing(state, actor, &self.budget).map_err(failure)?;
        if let Some(work) = action.filter(|a| active.is_some() && a.work_approach.is_some()) {
            // Use the same two pages and exact contact rays as ordinary work
            // admission. No unlocked, hidden or alternate-side contacts.
            let Some(nav) = &work.navigation else {
                return Ok(None);
            };
            let request = &nav.request;
            if request.from != origin
                || &request.body != entity.travel_body_profile().as_ref()
                || !work
                    .page_current(state, entity, request, &queries.routing, &self.budget)
                    .map_err(failure)?
            {
                return Ok(None);
            }
            custody.resize(
                custody.bytes()
                    + size_of::<crate::state::NavigationRequest>()
                    + request
                        .heap_bytes()
                        .ok_or_else(|| failure("route capacity"))?
                    + crate::state::NavigationRequest::MAX_CHOICES
                        * size_of::<Option<crate::geometry::SightRay>>(),
            )?;
            let mut request = request.clone();
            request.geometry_revision = state.geometry_revision();
            queries.navigation.push(request);
            queries.navigation_reach = work.work_approach_reach(state, entity).map_err(failure)?;
        } else if let Some(goal) = approach {
            let (q, guard) = goal
                .route(state, entity, false, &self.budget)
                .map_err(failure)?;
            custody.merge(guard)?;
            queries.routes.push(q);
        } else if let Some(to) = to {
            queries.routes.push(RouteQuery::Surface {
                from: origin.clone(),
                to: to.clone(),
                body: entity.travel_body_profile().into_owned(),
            });
        } else {
            return Ok(None);
        }
        Ok(Some(RuntimeTrip {
            queries,
            exposure_label: label.cloned(),
            structures: state.physical.structures.clone(),
            active: active.map(str::to_owned),
            revision,
            life: entity.physical_life(),
            privacy_revision: state
                .experience
                .actor(actor)
                .map_or(0, |h| h.privacy.revision()),
            origin,
            underway: underway.to_vec(),
            approach: approach.cloned(),
            pace,
            grid: state.installed.geometry.travel.clone(),
            _custody: custody,
        }))
    }
}

impl RuntimeTrip {
    /// A detached comparison may outlive its reader's life or a correction.
    /// Selection separately checks the exact goal, pace and remaining route.
    pub fn may_disclose(
        &self,
        world: &NativeWorldSession,
        account: &str,
        actor: &str,
    ) -> Result<bool, RuntimeError> {
        let Some((state, entity)) = world.trip_reader(account, actor)? else {
            return Ok(false);
        };
        let current = entity.actor.as_ref().and_then(|a| a.action.as_ref());
        Ok(entity.physical_life() == self.life
            && self.active.as_ref().is_none_or(|id| {
                current.is_some_and(|a| {
                    &a.id == id && a.route_revision == self.revision && a.can_compare_routes()
                })
            })
            && self.privacy_revision
                == state
                    .experience
                    .actor(actor)
                    .map_or(0, |h| h.privacy.revision()))
    }

    /// Fund a worker copy including both stance pages and their reach rays.
    /// The retained request stays unchanged for the selection check.
    pub fn search_input(
        &self,
        avoid: bool,
        budget: &ByteBudget,
    ) -> Result<(GeometryQueries, ByteReservation), RuntimeError> {
        let storage = budget.reserve(
            self.queries
                .heap_bytes()
                .ok_or_else(|| failure("route capacity"))?,
        )?;
        let mut query = self.queries.clone();
        query.avoid_exposure |= avoid;
        if let Some(r) = query.navigation.first_mut() {
            r.avoid_exposure = query.avoid_exposure;
        }
        Ok((query, storage))
    }

    /// Reconstruct runs on the finished path only. Intervals give entrance
    /// and exit times in game seconds from the quoted foot.
    pub fn option(
        &self,
        path: Vec<SurfacePoint>,
        priced: Option<TravelCost>,
        candidate: Option<usize>,
        avoid: bool,
        budget: &ByteBudget,
    ) -> Result<TripOption, RuntimeError> {
        // Only an exit without a complete route lacks the solver's price.
        let travel = priced
            .unwrap_or_else(|| self.grid.path(&self.origin, &path))
            .at_pace(self.pace);
        let custody = budget.reserve(
            size_of::<TripOption>()
                + path.heap_bytes().ok_or_else(|| failure("route capacity"))?
                + travel.entries as usize * size_of::<(f64, f64)>(),
        )?;
        let mut crossings = Vec::with_capacity(travel.entries as usize);
        if travel.entries != 0 {
            let mut from = &self.origin;
            let mut elapsed = 0.;
            let mut start = None;
            for to in &path {
                let length = crate::spatial::distance(from.point(), to.point());
                if length > 0. {
                    self.grid
                        .visit(&from.surface_id, from.point(), to.point(), |lo, hi, f| {
                            if f.exposed {
                                start.get_or_insert(elapsed);
                            } else if let Some(at) = start.take() {
                                crossings.push((at, elapsed));
                            }
                            elapsed += (hi - lo) * length / (f.factor * self.pace);
                            true
                        });
                }
                from = to;
            }
            if let Some(at) = start {
                crossings.push((at, elapsed));
            }
        }
        Ok(TripOption {
            travel,
            crossings,
            avoid,
            path,
            exit_target: None,
            work_candidate: candidate.filter(|_| !self.queries.navigation.is_empty()),
            _custody: custody,
        })
    }

    /// Check current permission, goal, body, knowledge and pace in the
    /// admission turn. Only normal progress on the selected path may trim it.
    pub fn begin(
        &self,
        world: &mut NativeWorldSession,
        id: &str,
        account: &str,
        actor: &str,
        request: Option<RuntimePlayerCommand<'_>>,
        option: &TripOption,
    ) -> Result<Option<CandidateKey>, RuntimeError> {
        let (point, storage) = match request {
            Some(RuntimePlayerCommand::Move(p)) => (Some(p), None),
            Some(RuntimePlayerCommand::StorageApproach(s)) => (None, Some(s)),
            None if self.active.is_some() => (None, None),
            _ => return Ok(None),
        };
        let exit = option.exit_target.is_some();
        if exit && option.exit_target.as_ref() != point {
            return Ok(None);
        }
        let active = if exit { None } else { self.active.as_deref() };
        // An exit is a separate move, but a choice opened on a live
        // action expires with that action, including a pending work stance.
        let target = if self.active.is_some() { None } else { point };
        let Some(fresh) = world.prepare_trip(
            account,
            actor,
            target,
            storage,
            self.active.as_deref(),
            false,
        )?
        else {
            return Ok(None);
        };
        if fresh.life != self.life
            || fresh.privacy_revision != self.privacy_revision
            || fresh.revision != self.revision
            || fresh.pace != self.pace
            || !Arc::ptr_eq(&self.grid, &fresh.grid)
            || fresh.queries.routing != self.queries.routing
            || fresh.queries.avoid_exposure != self.queries.avoid_exposure
            || (!exit && fresh.approach != self.approach)
        {
            return Ok(None);
        }
        if let Some(original) = self.queries.navigation.first() {
            if !fresh
                .queries
                .navigation
                .first()
                .is_some_and(|r| original.same_route(r))
                || self.queries.navigation_reach != fresh.queries.navigation_reach
                || !exit && option.work_candidate.is_none()
            {
                return Ok(None);
            }
        } else {
            let Some(mut query) = fresh.queries.routes.into_iter().next() else {
                return Ok(None);
            };
            match &mut query {
                RouteQuery::Surface { from, .. } | RouteQuery::Approach { from, .. } => {
                    *from = self.origin.clone()
                }
                _ => return Ok(None),
            }
            if exit && self.active.is_none() {
                let body = |q: &RouteQuery| match q {
                    RouteQuery::Surface { body, .. }
                    | RouteQuery::Approach { body, .. }
                    | RouteQuery::Outside { body, .. } => body.clone(),
                };
                if self.queries.routes.first().map(body) != Some(body(&query)) {
                    return Ok(None);
                }
            } else if self.queries.routes.first() != Some(&query) {
                return Ok(None);
            }
        }
        let Some(skip) = remaining(&self.origin, &fresh.origin, &option.path, &self.underway)
        else {
            return Ok(None);
        };
        let path = &option.path[skip..];
        // An eligible work stance may already be underfoot. Only a
        // matched contact can use that zero-distance result.
        let goal = match path.last() {
            Some(goal) => goal,
            None if option.work_candidate.is_some() => &fresh.origin,
            None => return Ok(None),
        };
        let guard = world.budget.reserve(
            size_of::<RoutePlan>()
                + option
                    .path
                    .heap_bytes()
                    .ok_or_else(|| failure("route capacity"))?,
        )?;
        let travel = self.grid.path(&fresh.origin, path);
        let selection = TripSelection {
            active: active.map(str::to_owned),
            work_candidate: option.work_candidate,
            avoid: option.avoid,
            plan: GuardedRoutePlan(
                RoutePlan::Reached {
                    path: path.to_vec(),
                    length: travel.metres,
                    travel,
                    expanded: 0,
                },
                guard,
            ),
        };
        world
            .begin_bound_player_command(
                id,
                actor,
                request.unwrap_or(RuntimePlayerCommand::Move(goal)),
                false,
                None,
                None,
                Some(selection),
            )
            .map(Some)
    }
}

fn remaining(
    origin: &SurfacePoint,
    foot: &SurfacePoint,
    path: &[SurfacePoint],
    underway: &[SurfacePoint],
) -> Option<usize> {
    if origin == foot {
        return Some(0);
    }
    let mut common = crate::geometry::travel::shared_metres(origin, path, underway);
    let mut from = origin;
    for (i, to) in path.iter().enumerate() {
        if crate::geometry::travel::on_leg(from, foot, to) {
            if crate::spatial::distance(from.point(), foot.point()) > common + 1e-9 {
                return None;
            }
            return Some(i + usize::from(foot == to));
        }
        common -= crate::spatial::distance(from.point(), to.point());
        if common <= 0. {
            break;
        }
        from = to;
    }
    None
}
