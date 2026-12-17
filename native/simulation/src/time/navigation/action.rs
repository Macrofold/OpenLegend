//! A saved movement request can use the detached physical worker without
//! holding the world writer. Only the current action may consume the result.
//! See docs/architecture.md#navigation-preparation.

use super::current_action_navigation;
use crate::execution::{
    ActionFinish, ActionRouteWrite, ActionWrite, CoreMutation, ExecutionError, PlanGenerationWrite,
};
use crate::geometry::{
    GeometryBinding, GeometryQueries, NavigationAnswer, NavigationResult, RoutingScope, SightRay,
};
use crate::host::retained_size::{HeapBytes, heap_sum};
use crate::host::{ByteBudget, ByteReservation};
use crate::simulation::PhysicalState;
use crate::state::{Action, FundedActionRoute, NavigationPending, NavigationRequest};
use std::mem::size_of;

struct ActionNavSource {
    world: String,
    action: String,
    stage: String,
    life: u64,
    route_revision: Option<u64>,
    binding: GeometryBinding,
}

impl ActionNavSource {
    fn current<'a>(
        &self,
        physical: &'a PhysicalState,
        actor: &str,
        binding_generation: u64,
        request: &NavigationRequest,
        budget: &ByteBudget,
    ) -> Result<Option<&'a Action>, ExecutionError> {
        if self.world != physical.header.id || self.binding.generation != binding_generation {
            return Ok(None);
        }
        let Some(entity) = physical.entities.get(actor) else {
            return Ok(None);
        };
        if entity.physical_life() != Some(self.life) {
            return Ok(None);
        }
        Ok(
            current_action_navigation(entity, physical.header.sim_time, budget)?
                .filter(|(action, current)| {
                    action.id == self.action
                        && action.stage == self.stage
                        && action.route_revision == self.route_revision
                        && current.same_route(request)
                })
                .map(|(action, _)| action),
        )
    }
}

pub(crate) struct PendingActionNavigation {
    source: ActionNavSource,
    pub(crate) queries: GeometryQueries,
    custody: ByteReservation,
}

impl PendingActionNavigation {
    pub(crate) fn capture(
        state: &crate::simulation::SimulationState,
        actor: &str,
        binding: GeometryBinding,
        wait: crate::native_response::NavigationWait,
        budget: &ByteBudget,
    ) -> Result<Option<Self>, ExecutionError> {
        let physical = &state.physical;
        let Some(entity) = physical.entities.get(actor) else {
            return Ok(None);
        };
        let Some((action, request)) =
            current_action_navigation(entity, physical.header.sim_time, budget)?
        else {
            return Ok(None);
        };
        if wait != request.wait_scope() {
            return Ok(None);
        }
        let life = entity.physical_life().ok_or(ExecutionError::MissingActor)?;
        let custody = budget.reserve(
            heap_sum([
                size_of::<Self>()
                    + size_of::<NavigationRequest>()
                    + if action.work_approach.is_some() {
                        NavigationRequest::MAX_CHOICES
                            * size_of::<Option<crate::geometry::SightRay>>()
                    } else {
                        0
                    },
                physical.header.id.len(),
                action.id.len(),
                action.stage.len(),
                request.heap_bytes().ok_or(ExecutionError::Capacity)?,
            ])
            .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut queries = GeometryQueries::new(binding);
        let mut request = request.clone();
        request.geometry_revision = binding.geometry_revision;
        queries.navigation = vec![request];
        if action.work_approach.is_some() {
            queries.navigation_reach = action.work_approach_reach(state, entity)?;
        }
        Ok(Some(Self {
            source: ActionNavSource {
                world: physical.header.id.clone(),
                action: action.id.clone(),
                stage: action.stage.clone(),
                life,
                route_revision: action.route_revision,
                binding,
            },
            queries,
            custody,
        }))
    }

    pub(crate) fn page_current(
        &self,
        state: &crate::simulation::SimulationState,
        actor: &str,
        routing: &RoutingScope,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        let entity = state
            .physical
            .entities
            .get(actor)
            .ok_or(ExecutionError::MissingActor)?;
        let action = entity
            .actor
            .as_ref()
            .and_then(|a| a.action.as_ref())
            .ok_or(ExecutionError::Invariant)?;
        let request = self
            .queries
            .navigation
            .first()
            .ok_or(ExecutionError::Invariant)?;
        action.page_current(state, entity, request, routing, budget)
    }

    pub(crate) fn is_current(
        &self,
        physical: &PhysicalState,
        actor: &str,
        generation: u64,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        let request = self
            .queries
            .navigation
            .first()
            .ok_or(ExecutionError::Invariant)?;
        Ok(self
            .source
            .current(physical, actor, generation, request, budget)?
            .is_some())
    }

    /// The caller still owns the provider's returned buffers. Admit the kept
    /// route or failure before moving it out of that answer.
    pub(crate) fn finish(
        mut self,
        answer: Option<NavigationAnswer>,
        routing: RoutingScope,
        budget: &ByteBudget,
    ) -> Result<PreparedActionNavigation, ExecutionError> {
        let comparison_incomplete = answer.as_ref().is_some_and(|a| a.comparison_incomplete);
        let result = if let Some(answer) = answer {
            match answer.result {
                NavigationResult::Reached { path, travel, .. } if answer.problem.is_none() => {
                    ActionNavResult::Ready {
                        path,
                        travel,
                        candidate: answer.candidate,
                    }
                }
                NavigationResult::NoRoute { .. } | NavigationResult::InvalidEndpoint { .. } => {
                    ActionNavResult::Blocked(answer.problem.ok_or(ExecutionError::Invariant)?)
                }
                NavigationResult::BudgetExceeded { .. } | NavigationResult::UnsafeRoute { .. } => {
                    ActionNavResult::Incomplete
                }
                _ => ActionNavResult::Technical,
            }
        } else {
            ActionNavResult::Refresh
        };
        let request = self
            .queries
            .navigation
            .pop()
            .ok_or(ExecutionError::Invariant)?;
        let reach = self.queries.navigation_reach;
        let body = match &result {
            ActionNavResult::Ready { path, .. } => path.heap_bytes(),
            ActionNavResult::Blocked(failure) => failure.heap_bytes(),
            ActionNavResult::Refresh | ActionNavResult::Incomplete | ActionNavResult::Technical => {
                Some(0)
            }
        }
        .ok_or(ExecutionError::Capacity)?;
        let _answer_custody = budget.reserve(body)?;
        self.custody.resize(
            heap_sum([
                size_of::<PreparedActionNavigation>(),
                self.source.world.capacity(),
                self.source.action.capacity(),
                self.source.stage.capacity(),
                request.heap_bytes().ok_or(ExecutionError::Capacity)?,
                reach
                    .capacity()
                    .checked_mul(size_of::<Option<SightRay>>())
                    .ok_or(ExecutionError::Capacity)?,
            ])
            .ok_or(ExecutionError::Capacity)?,
        )?;
        Ok(PreparedActionNavigation {
            comparison_incomplete,
            source: self.source,
            request,
            result,
            routing,
            reach,
            _request_custody: self.custody,
            _answer_custody,
        })
    }
}

enum ActionNavResult {
    Refresh,
    Ready {
        path: Vec<crate::state::SurfacePoint>,
        travel: crate::geometry::travel::TravelCost,
        candidate: Option<usize>,
    },
    Blocked(String),
    Incomplete,
    Technical,
}

pub(crate) struct PreparedActionNavigation {
    comparison_incomplete: bool,
    source: ActionNavSource,
    request: NavigationRequest,
    result: ActionNavResult,
    routing: RoutingScope,
    reach: Vec<Option<SightRay>>,
    _request_custody: ByteReservation,
    _answer_custody: ByteReservation,
}

impl PreparedActionNavigation {
    pub(crate) fn matches_input(
        &self,
        scope: &RoutingScope,
        reach: &[Option<SightRay>],
        current: bool,
    ) -> bool {
        self.routing == *scope
            && self.reach == reach
            && current != matches!(self.result, ActionNavResult::Refresh)
    }

    /// A completed, replaced or moved action no longer owns this detached result.
    pub(crate) fn still_pending(
        &self,
        physical: &PhysicalState,
        actor: &str,
        generation: u64,
    ) -> bool {
        self.source.world == physical.header.id
            && self.source.binding.generation == generation
            && physical.entities.get(actor).is_some_and(|entity| {
                entity.physical_life() == Some(self.source.life)
                    && entity
                        .actor
                        .as_ref()
                        .and_then(|actor| actor.action.as_ref())
                        .is_some_and(|action| {
                            action.id == self.source.action
                                && action.stage == self.source.stage
                                && action.route_revision == self.source.route_revision
                                && action.navigation.as_ref().is_some_and(|pending| {
                                    pending.failure.is_none()
                                        && pending.request.same_route(&self.request)
                                })
                        })
            })
    }

    /// The detached answer stays independently funded for exact retry if the
    /// temporal candidate later rolls back. Its canonical path owns a copy.
    pub(crate) fn apply(
        &self,
        core: &mut CoreMutation<'_>,
        actor: &str,
        generation: u64,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        let Some(action) = self.source.current(
            &core.state.physical,
            actor,
            generation,
            &self.request,
            budget,
        )?
        else {
            return Ok(false);
        };
        if self.routing != GeometryQueries::character_routing(core.state, actor, budget)? {
            return Ok(false);
        }
        if matches!(self.routing, RoutingScope::Unavailable) {
            return core.end_technical_attempt(actor, &self.source.action);
        }
        let body = core
            .state
            .physical
            .entities
            .get(actor)
            .ok_or(ExecutionError::MissingActor)?;
        let current =
            action.page_current(core.state, body, &self.request, &self.routing, budget)?;
        if action.review_route == Some(crate::state::RouteReview::Shortcut) {
            // The changed plot missed the old corridor. Keep that route on
            // a tie, incomplete search or failure. A later map or body change
            // invalidates this proof, so follow ordinary refresh instead.
            let replans = action.replans;
            let grid = &core.state.installed.geometry.travel;
            let faster = current
                && matches!(&self.result, ActionNavResult::Ready { travel, .. }
                if travel.seconds
                    < grid.path(&self.request.from, &action.path).seconds * (1. - 1e-9));
            core.physical()
                .review_ground_route(actor, &self.source.action, None)?;
            if !current {
                return self.publish_pending(core, actor, replans, budget);
            }
            if !faster {
                core.physical()
                    .clear_action_navigation(actor, &self.source.action)?;
                return Ok(true);
            }
            let ActionNavResult::Ready { path, .. } = &self.result else {
                return Err(ExecutionError::Invariant);
            };
            let route = self.fund_route(
                &self.source.stage,
                replans,
                path,
                None,
                core.state.geometry_revision(),
                budget,
            )?;
            core.physical()
                .replace_action_route(actor, &self.source.action, route)?;
            return Ok(true);
        }
        if !current && let Some(mut choice) = action.route_choice {
            // Restoration drops the prepared map, not the accepted decision.
            // Reprice the selection from the restored foot. The quote check
            // below reopens the choice if its consequences changed.
            if self.request.routing.is_some() {
                choice.selected = None;
            }
            core.request_route_choice(actor, &self.source.action, choice, &[], budget)?;
            return Ok(true);
        }
        if !current && action.work_approach.is_none() {
            // A stale or restored world wait cannot wait for movement to refresh
            // it. Release the gate now and let the family check here before it
            // proposes a new page. No elapsed time or retry has been spent.
            let replans = action.replans;
            return self.publish_pending(core, actor, replans, budget);
        }
        let choosing = if action.work_approach.is_some() {
            if !current {
                if core.refresh_work_approach(actor, &self.source.action)? {
                    return Ok(true);
                }
                let action = self
                    .source
                    .current(
                        &core.state.physical,
                        actor,
                        generation,
                        &self.request,
                        budget,
                    )?
                    .ok_or(ExecutionError::Invariant)?;
                let reason = &core
                    .state
                    .installed
                    .ordinary_actions
                    .value()
                    .unreachable
                    .message;
                let route = self.fund_route(
                    &action.stage,
                    action.replans,
                    &[],
                    Some(reason),
                    core.state.geometry_revision(),
                    budget,
                )?;
                core.physical()
                    .replace_action_route(actor, &self.source.action, route)?;
                return Ok(true);
            }
            let _reach = budget.reserve(self.reach.len() * size_of::<Option<SightRay>>())?;
            if action.work_approach_reach(core.state, body)? != self.reach {
                return Ok(false);
            }
            true
        } else {
            false
        };
        if action.route_concern.is_some() && !choosing && action.approach.is_none() {
            let pace = core
                .state
                .installed
                .movement_speed_at(body, core.state.physical.header.sim_time)?;
            let ready = match &self.result {
                ActionNavResult::Ready { path, travel, .. } => {
                    Some((path.as_slice(), travel.at_pace(pace)))
                }
                _ => None,
            };
            if let Some(mut choice) = action.route_choice {
                let replans = action.replans;
                if let Some(avoid) = choice.selected {
                    let quoted = if avoid {
                        choice.alternative
                    } else {
                        Some(choice.quickest)
                    };
                    if let (Some((path, cost)), Some(prior)) = (ready, quoted)
                        && cost.same_quote(prior)
                    {
                        return self
                            .install_choice(core, actor, replans, path, avoid, None, budget);
                    }
                    if matches!(
                        self.result,
                        ActionNavResult::Incomplete | ActionNavResult::Technical
                    ) {
                        return core.end_technical_attempt(actor, &self.source.action);
                    }
                    // An old decision cannot approve a changed crossing.
                    choice.selected = None;
                    core.request_route_choice(actor, &self.source.action, choice, &[], budget)?;
                    return Ok(true);
                }
                if action.avoid_exposure {
                    // Reprice the retained primary at the same pace as the alternative.
                    let grid = &core.state.installed.geometry.travel;
                    let quickest = grid.path(&self.request.from, &action.path).at_pace(pace);
                    let alternative = ready.map(|(_, cost)| cost);
                    let incomplete = choice.incomplete
                        || self.comparison_incomplete
                        || matches!(
                            self.result,
                            ActionNavResult::Incomplete | ActionNavResult::Technical
                        );
                    // A refreshed but equivalent offer must honor an explicit wait.
                    if !choice.quickest.same_quote(quickest)
                        || choice.incomplete != incomplete
                        || match (choice.alternative, alternative) {
                            (Some(a), Some(b)) => !a.same_quote(b),
                            (None, None) => false,
                            _ => true,
                        }
                    {
                        choice.review_at = None;
                    }
                    choice.quickest = quickest;
                    choice.alternative = alternative;
                    choice.incomplete = incomplete;
                    if action.route_concern == Some(crate::state::RouteConcern::Appointment)
                        && action
                            .route_advice(core.state, body, choice)
                            .arrival
                            .is_none_or(|(fast, dry)| {
                                !incomplete && fast == "onTime" && dry.is_none_or(|s| s == "onTime")
                            })
                    {
                        core.physical()
                            .clear_action_navigation(actor, &self.source.action)?;
                        core.physical().set_route_decision(
                            actor,
                            &self.source.action,
                            false,
                            None,
                        )?;
                        return Ok(true);
                    }
                    if incomplete {
                        return self.install_choice(
                            core,
                            actor,
                            replans,
                            &[],
                            false,
                            Some(choice),
                            budget,
                        );
                    }
                    let _scratch = budget
                        .reserve(action.path.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
                    let mut prefix = action.path.clone();
                    grid.before_choice(
                        &self.request.from,
                        &mut prefix,
                        ready.map(|(path, _)| path),
                    );
                    let first = grid.path(&self.request.from, &prefix).at_pace(pace);
                    choice.quickest = choice.quickest.after_dry_prefix(first);
                    choice.alternative = choice.alternative.map(|c| c.after_dry_prefix(first));
                    return self.install_choice(
                        core,
                        actor,
                        replans,
                        &prefix,
                        false,
                        Some(choice),
                        budget,
                    );
                }
                // A changed map requires a new primary first. A dry winner
                // resolves the concern without issuing a second request.
                let Some((primary, price)) = ready else {
                    return core.end_technical_attempt(actor, &self.source.action);
                };
                if price.entries == 0 {
                    return self.install_choice(core, actor, replans, primary, false, None, budget);
                }
                if !choice.quickest.same_quote(price)
                    || choice.incomplete != self.comparison_incomplete
                {
                    choice = crate::state::RouteChoice::new(price);
                    choice.incomplete = self.comparison_incomplete;
                }
                core.request_route_choice(actor, &self.source.action, choice, primary, budget)?;
                return Ok(true);
            }
            if let Some((primary, price)) = ready.filter(|(_, cost)| action.needs_comparison(*cost))
            {
                let mut choice = crate::state::RouteChoice::new(price);
                choice.incomplete = self.comparison_incomplete;
                core.request_route_choice(actor, &self.source.action, choice, primary, budget)?;
                return Ok(true);
            }
        }
        let (path, failure) = match &self.result {
            ActionNavResult::Refresh => return Ok(false),
            ActionNavResult::Ready {
                path, candidate, ..
            } => {
                if choosing || self.request.approach.is_some() {
                    let index = candidate.ok_or(ExecutionError::Invariant)?;
                    if self.request.goal(index) != Some(path.last().unwrap_or(&self.request.from)) {
                        return Err(ExecutionError::Invariant);
                    }
                    if choosing {
                        core.physical().select_work_approach(
                            actor,
                            &self.source.action,
                            index,
                            path,
                        )?;
                        return Ok(true);
                    }
                }
                (path.as_slice(), None)
            }
            ActionNavResult::Blocked(_) | ActionNavResult::Incomplete => {
                let had_miss = self.request.incomplete
                    || action
                        .work_approach
                        .as_ref()
                        .is_some_and(|work| work.incomplete);
                let ActionNavResult::Blocked(reason) = &self.result else {
                    return core.end_technical_attempt(actor, &self.source.action);
                };
                if had_miss {
                    return core.end_technical_attempt(actor, &self.source.action);
                }
                (&[][..], Some(reason))
            }
            ActionNavResult::Technical => {
                return core.end_technical_attempt(actor, &self.source.action);
            }
        };
        let route = self.fund_route(
            &action.stage,
            action.replans,
            path,
            failure,
            core.state.geometry_revision(),
            budget,
        )?;
        core.physical()
            .replace_action_route(actor, &self.source.action, route)?;
        Ok(true)
    }

    /// Publish only the approved path or the safe prefix. Replacing the
    /// navigation gate and its decision is one journaled transition.
    fn install_choice(
        &self,
        core: &mut CoreMutation<'_>,
        actor: &str,
        replans: Option<u64>,
        path: &[crate::state::SurfacePoint],
        avoid: bool,
        choice: Option<crate::state::RouteChoice>,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        let route = self.fund_route(
            &self.source.stage,
            replans,
            path,
            None,
            core.state.geometry_revision(),
            budget,
        )?;
        core.physical()
            .replace_action_route(actor, &self.source.action, route)?;
        core.physical()
            .set_route_decision(actor, &self.source.action, avoid, choice)?;
        Ok(true)
    }

    fn publish_pending(
        &self,
        core: &mut CoreMutation<'_>,
        actor: &str,
        replans: Option<u64>,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        // An already timed action may still have a disposable movement leg.
        // Refresh the leg without restarting its preparation or deadline.
        let storage = budget.reserve(
            self.source.stage.len() + self.request.heap_bytes().ok_or(ExecutionError::Capacity)?,
        )?;
        let mut request = self.request.clone();
        request.refresh = true;
        let route = FundedActionRoute::from_storage(
            ActionRouteWrite {
                path: Vec::new(),
                stage: self.source.stage.clone(),
                replans,
                navigation: Some(NavigationPending {
                    request,
                    failure: None,
                }),
            },
            storage,
            budget,
        )?;
        core.physical()
            .replace_action_route(actor, &self.source.action, route)?;
        Ok(true)
    }

    fn fund_route(
        &self,
        stage: &str,
        replans: Option<u64>,
        path: &[crate::state::SurfacePoint],
        failure: Option<&String>,
        revision: u64,
        budget: &ByteBudget,
    ) -> Result<FundedActionRoute, ExecutionError> {
        let custody = budget.reserve(
            heap_sum([
                stage.len(),
                path.iter()
                    .try_fold(
                        path.len() * size_of::<crate::state::SurfacePoint>(),
                        |size, p| size.checked_add(p.surface_id.len()),
                    )
                    .ok_or(ExecutionError::Capacity)?,
                match failure {
                    Some(failure) => heap_sum([
                        failure.len(),
                        self.request.heap_bytes().ok_or(ExecutionError::Capacity)?,
                    ])
                    .ok_or(ExecutionError::Capacity)?,
                    None => 0,
                },
            ])
            .ok_or(ExecutionError::Capacity)?,
        )?;
        FundedActionRoute::from_storage(
            ActionRouteWrite {
                path: path.to_vec(),
                navigation: failure.map(|failure| {
                    let mut request = self.request.clone();
                    request.geometry_revision = revision;
                    NavigationPending {
                        request,
                        failure: Some(failure.clone()),
                    }
                }),
                stage: stage.to_owned(),
                replans,
            },
            custody,
            budget,
        )
    }
}

impl CoreMutation<'_> {
    pub(crate) fn end_technical_attempt(
        &mut self,
        actor: &str,
        action_id: &str,
    ) -> Result<bool, ExecutionError> {
        let outcome = crate::state::WorkRoute::unavailable(self.state);
        let ActionFinish::Complete(_) = self.begin_finish_action(actor, action_id, outcome)? else {
            return Err(ExecutionError::Invariant);
        };
        crate::native_controller::foraging::technical_stop(self, actor, action_id)?;
        self.physical().finish_coaching_member(actor, action_id)?;
        self.physical().replace_action(
            actor,
            None,
            ActionWrite {
                generation: PlanGenerationWrite::Preserve,
                behavior: None,
            },
        )?;
        Ok(true)
    }
}
