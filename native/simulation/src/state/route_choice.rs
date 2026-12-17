//! Route comparisons are local to a single walk. Wait for the optional
//! alternative on the action lane. Neither a search nor a decision can
//! complete the walk or become authority for a later destination.
use super::{Action, FundedActionRoute, NavigationPending, NavigationRequest, RouteChoice};
use crate::{
    execution::{ActionRouteWrite, CoreMutation, ExecutionError},
    geometry::{GeometryQueries, travel::TravelCost},
    host::{ByteBudget, ByteReservation, retained_size::HeapBytes},
    simulation::SimulationState,
};

/// Decision-only evidence. The estimated deadline outcome is recomputed
/// from private, still-supported occasions when the traveler reaches the fork.
#[derive(Clone, Copy)]
pub struct RouteAdvice {
    pub choice: RouteChoice,
    pub arrival: Option<(&'static str, Option<&'static str>)>,
    pub(crate) next_change: Option<f64>,
}

impl Action {
    pub(crate) fn route_advice(
        &self,
        state: &SimulationState,
        entity: &super::Entity,
        choice: RouteChoice,
    ) -> RouteAdvice {
        let window = self.destination.as_ref().and_then(|goal| {
            crate::plans::review_timing::appointment(state, entity, goal.physical())
        });
        let mut next_change = None;
        let arrival = window.map(|window| {
            let (fast, change) = window.arrival(choice.quickest.seconds);
            let dry = choice.alternative.map(|c| window.arrival(c.seconds));
            next_change = change
                .into_iter()
                .chain(dry.and_then(|(_, at)| at))
                .filter(|at| *at > state.physical.header.sim_time)
                .min_by(f64::total_cmp);
            (fast, dry.map(|(outcome, _)| outcome))
        });
        RouteAdvice {
            choice,
            arrival,
            next_change,
        }
    }

    /// Keep the same intent when learning a new layout or choosing a detour.
    /// Follow, evasion and native controllers own their own destinations.
    pub(crate) fn has_planned_trip(&self) -> bool {
        self.stage == "approaching"
            && self.navigation.is_none()
            && self.native_locomotion.is_none()
            && (self.kind == "move" || self.uses_work_stance() || self.uses_target_approach_path())
    }

    pub(crate) fn can_keep_walk(&self) -> bool {
        self.kind == "move"
            && self.approach.is_none()
            && self.route_choice.is_none()
            && self.route_concern.is_none()
            && self.ground_wait.is_none()
            && self.target_id.is_none()
            && self.path.last().is_some_and(|p| {
                self.destination
                    .as_ref()
                    .is_some_and(|goal| goal.physical() == p)
            })
    }

    /// One gate for the active-trip affordance and selection. A held fork
    /// still has a destination even though its authorized prefix is exhausted.
    pub(crate) fn can_compare_routes(&self) -> bool {
        let choosing_stance = self.work_approach.is_some()
            && self
                .navigation
                .as_ref()
                .is_some_and(|n| n.failure.is_none() && !n.request.refresh);
        self.review_route.is_none()
            && self.ground_wait.is_none()
            && (choosing_stance
                || self.has_planned_trip()
                    && (!self.path.is_empty()
                        || (self.route_choice.is_some() && self.destination.is_some())))
    }

    /// A saved comparison belongs to one ordinary point walk. Validate the
    /// static support only. A wall learned about later can invalidate a trip
    /// without invalidating the save.
    pub(crate) fn valid_saved_trip(
        &self,
        entity: &super::Entity,
        installed: &crate::simulation::InstalledWorld,
    ) -> bool {
        if self
            .navigation
            .as_ref()
            .is_some_and(|n| n.request.avoid_exposure != self.avoid_exposure)
            || self.review_route.is_some_and(|review| {
                if review == super::RouteReview::Shortcut {
                    !self.can_keep_walk()
                        || self
                            .navigation
                            .as_ref()
                            .is_some_and(|n| n.failure.is_some())
                } else {
                    self.navigation.is_some()
                }
            })
            || self.review_route.is_some()
                && (self.stage != "approaching"
                    || !self.has_ground_motion()
                    || self.is_evading()
                    || self.native_locomotion.is_some())
            || self.route_revision == Some(0)
            || ((self.route_revision.is_some() || self.avoid_exposure) && !self.owns_ground_route())
        {
            return false;
        }
        if self.route_concern.is_none()
            && self.route_choice.is_none()
            && self.review_route != Some(super::RouteReview::Shortcut)
            && !(self.kind == "move"
                && self.approach.is_none()
                && (self.avoid_exposure || self.route_revision.is_some()))
        {
            return true;
        }
        let Some(goal) = self.destination.as_deref() else {
            return false;
        };
        if self.kind != "move"
            || self.approach.is_some()
            || self.work_approach.is_some()
            || self.target_id.is_some()
            || !installed
                .geometry
                .supports_saved_foot(goal, &installed.spatial)
            || self.navigation.as_ref().is_some_and(|n| {
                let r = &n.request;
                r.approach.is_some()
                    || r.outside_bounds.is_some()
                    || r.destinations.as_slice() != std::slice::from_ref(goal)
            })
        {
            return false;
        }
        let Some(choice) = self.route_choice else {
            return true;
        };
        if self.route_concern.is_none()
            || self.route_revision.is_none()
            || self.stage != "approaching"
            || self.path.len() as u64 > installed.spatial.max_path_points
            || self.path.iter().any(|p| {
                !installed
                    .geometry
                    .supports_saved_foot(p, &installed.spatial)
            })
            || !choice.quickest.valid()
            || choice.alternative.is_some_and(|cost| !cost.valid())
            || choice
                .review_at
                .is_some_and(|at| !at.is_finite() || at < 0.)
        {
            return false;
        }
        match &self.navigation {
            // Waiting for the alternative, or confirming a previously offered
            // selection. The latter may have to repeat after restoration.
            Some(nav) => {
                nav.failure.is_none()
                    && nav.request.wait.as_deref() == Some("entity")
                    && self.ground_wait.is_none()
                    && nav.request.max_metres.is_none()
                    && installed
                        .geometry
                        .supports_saved_foot(&nav.request.from, &installed.spatial)
                    && self.avoid_exposure == choice.selected.unwrap_or(!self.path.is_empty())
                    && (choice.selected != Some(true) || choice.alternative.is_some())
            }
            None => {
                if choice.selected.is_some() || self.avoid_exposure {
                    return false;
                }
                let Some(foot) = entity.supported_position() else {
                    return false;
                };
                // A courtesy leg suspends the common prefix at departure.
                // Neither that leg nor the remaining prefix may enter exposure.
                let travel = &installed.geometry.travel;
                let origin = match self
                    .ground_wait
                    .as_deref()
                    .and_then(|w| w.courtesy.as_ref())
                {
                    Some(leg) => {
                        if !travel.dry_leg(&leg.departure, &leg.holding)
                            || self
                                .ground_motion_path()
                                .first()
                                .is_some_and(|to| !travel.dry_leg(&foot, to))
                        {
                            return false;
                        }
                        &leg.departure
                    }
                    None => &foot,
                };
                std::iter::once(origin)
                    .chain(&self.path)
                    .zip(&self.path)
                    .all(|(from, to)| travel.dry_leg(from, to))
            }
        }
    }

    pub(crate) fn due_route_choice(&self, now: f64) -> Option<(u64, RouteChoice)> {
        let choice = self.route_choice?;
        (self.review_route.is_none()
            && self.navigation.is_none()
            && self.path.is_empty()
            && self.ground_wait.is_none()
            && choice.review_at.is_none_or(|at| at <= now))
        .then_some((self.route_revision?, choice))
    }

    pub(crate) fn choice_request(
        &self,
        state: &SimulationState,
        actor: &str,
        avoid: bool,
        budget: &ByteBudget,
    ) -> Result<(NavigationPending, ByteReservation), ExecutionError> {
        let entity = state
            .physical
            .entities
            .get(actor)
            .ok_or(ExecutionError::MissingActor)?;
        let destination = self
            .destination
            .as_ref()
            .ok_or(ExecutionError::InvalidPosition)?
            .physical();
        let surface = entity
            .world_support()
            .ok_or(ExecutionError::InvalidPosition)?
            .1;
        let guard = budget.reserve(
            size_of::<NavigationPending>()
                + size_of::<super::SurfacePoint>()
                + surface.len()
                + destination.surface_id.len()
                + entity.ordinary_body_profile().id.len()
                + 6,
        )?;
        let request = NavigationRequest {
            wait: Some("entity".into()),
            avoid_exposure: avoid,
            from: entity
                .supported_position()
                .ok_or(ExecutionError::InvalidPosition)?,
            destinations: vec![destination.clone()],
            remaining: Vec::new(),
            incomplete: false,
            routing: Some(GeometryQueries::character_routing(state, actor, budget)?),
            max_metres: None,
            refresh: false,
            approach: None,
            outside_bounds: None,
            body: entity.travel_body_profile().into_owned(),
            geometry_revision: state.geometry_revision(),
        };
        Ok((
            NavigationPending {
                request,
                failure: None,
            },
            guard,
        ))
    }

    /// Called on admission or a replacement route, never on progress.
    /// A prior decision covers the approved crossing only. A detour can
    /// introduce a different ford, even after a dry route resolved a hold.
    pub(crate) fn needs_comparison(&self, cost: TravelCost) -> bool {
        self.route_concern.is_some() && !self.avoid_exposure && cost.entries > 0
    }
}

impl RouteChoice {
    pub(crate) fn new(quickest: TravelCost) -> Self {
        Self {
            quickest,
            alternative: None,
            review_at: None,
            selected: None,
            incomplete: false,
        }
    }
}

impl CoreMutation<'_> {
    /// The revision, the pending request and its authorized leg share the
    /// command checkpoint. Rollback cannot leave a decision on another path.
    pub(crate) fn request_route_choice(
        &mut self,
        actor: &str,
        id: &str,
        choice: RouteChoice,
        primary: &[super::SurfacePoint],
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        self.queue_point_route(actor, id, Some((choice, primary)), budget)
    }

    /// Withhold either a comparison's first candidate or the valid existing
    /// path while pricing a possible shortcut. Both share one action gate.
    pub(crate) fn queue_point_route(
        &mut self,
        actor: &str,
        id: &str,
        comparison: Option<(RouteChoice, &[super::SurfacePoint])>,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let action = self
            .state
            .physical
            .entities
            .get(actor)
            .and_then(|e| e.actor.as_ref())
            .and_then(|a| a.action.as_ref())
            .filter(|a| a.id == id)
            .ok_or(ExecutionError::Invariant)?;
        // The navigation gate withholds the first route until both routes
        // are known. An empty primary restarts a stale comparison.
        let (avoid, primary) = match comparison {
            Some((choice, path)) => (choice.selected.unwrap_or(!path.is_empty()), path),
            None => (action.avoid_exposure, action.path.as_slice()),
        };
        let (pending, mut guard) = action.choice_request(self.state, actor, avoid, budget)?;
        let bytes = primary
            .iter()
            .try_fold(guard.bytes() + action.stage.len(), |n, p| {
                n.checked_add(size_of::<super::SurfacePoint>() + p.surface_id.len())
            })
            .ok_or(ExecutionError::Capacity)?;
        guard.resize(bytes)?;
        let write = ActionRouteWrite {
            path: primary.to_vec(),
            navigation: Some(pending),
            stage: action.stage.clone(),
            replans: action.replans,
        };
        guard.resize(write.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        let route = FundedActionRoute::from_storage(write, guard, budget)?;
        self.physical().replace_action_route(actor, id, route)?;
        if let Some((choice, _)) = comparison {
            self.physical()
                .set_route_decision(actor, id, avoid, Some(choice))?;
        }
        Ok(())
    }
}
