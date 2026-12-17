use super::*;
use crate::geometry::ApproachOptions;

impl CommandCursor {
    /// Reuse the decision's permitted structures, or read the actor's current
    /// observations once for the command. Pass this scope across planning phases.
    pub(super) fn planning_scope(
        &self,
        core: &CoreMutation<'_>,
    ) -> Result<crate::geometry::RoutingScope, ExecutionError> {
        match &self.preview_routing {
            Some(scope) => Ok(scope.clone()),
            None => GeometryQueries::character_routing(core.state, self.actor_id(), &self.budget),
        }
    }

    pub(super) fn begin_approach_move(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<(), ExecutionError> {
        let NativeCommand::Move {
            envelope,
            goal: MoveGoal::Approach(goal),
            ..
        } = &self.command
        else {
            return Err(ExecutionError::Invariant);
        };
        let actor = core
            .state
            .physical
            .entities
            .get(&envelope.actor_id)
            .ok_or(ExecutionError::MissingActor)?;
        let rules = core.state.installed.ordinary_actions.value();
        if !goal.valid() || actor.world_support().is_none() {
            self.refuse(&rules.blocked);
            return Ok(());
        }
        self.action_storage = Some(self.budget.reserve(
            envelope.id.len()
                + "moveapproaching".len()
                + goal.heap_bytes().ok_or(ExecutionError::Capacity)?,
        )?);
        self.action = Some(Action::approach_move(envelope.id.clone(), goal.clone()));
        if let Some(ray) = goal.ray(core.state, actor, &self.budget)? {
            self.reserve(size_of::<crate::geometry::SightRay>())?;
            self.question(core, Phase::ApproachReach)?.sight.push(ray);
        } else {
            self.approach_answer(core, false)?;
        }
        Ok(())
    }

    pub(super) fn approach_answer(
        &mut self,
        core: &mut CoreMutation<'_>,
        here: bool,
    ) -> Result<(), ExecutionError> {
        self.queries = None;
        let actor = core
            .state
            .physical
            .entities
            .get(self.actor_id())
            .ok_or(ExecutionError::MissingActor)?;
        if here {
            let (_, surface) = actor
                .world_support()
                .ok_or(ExecutionError::InvalidPosition)?;
            self.grow_action_storage(surface.len())?;
            self.action
                .as_mut()
                .ok_or(ExecutionError::Invariant)?
                .destination = actor.supported_position().map(Into::into);
            self.already_near = true;
            self.phase = Phase::Prepared;
            return Ok(());
        }
        let goal = self
            .action
            .as_ref()
            .and_then(|action| action.approach.as_ref())
            .ok_or(ExecutionError::Invariant)?;
        let route = goal.route(
            core.state,
            actor,
            self.preparation_mode.is_some(),
            &self.budget,
        )?;
        self.ask_approach(core, route)
    }

    pub(super) fn approach_options(&self, core: &CoreMutation<'_>) -> ApproachOptions {
        ApproachOptions::for_walk(core.state, self.preparation_mode.is_some())
    }

    pub(super) fn ask_approach(
        &mut self,
        core: &mut CoreMutation<'_>,
        (route, storage): (RouteQuery, ByteReservation),
    ) -> Result<(), ExecutionError> {
        let actor = core
            .state
            .physical
            .entities
            .get(self.actor_id())
            .ok_or(ExecutionError::MissingActor)?;
        let installed = &core.state.installed;
        if installed
            .capabilities
            .capability_blocked(Some(actor), "locomotion")?
        {
            self.refuse(&installed.ordinary_actions.value().actions_restricted);
            return Ok(());
        }
        if crate::reception::vision_parameters(installed, actor).radius == 0.0 {
            self.refuse(&installed.ordinary_actions.value().unsupported_navigation);
            return Ok(());
        }
        if let Some(selection) = self.options.trip.take() {
            self.action
                .as_mut()
                .ok_or(ExecutionError::Invariant)?
                .avoid_exposure = selection.avoid;
            let rules = installed.clone();
            return self.accept_ground_route(core, selection.plan, rules.ordinary_actions.value());
        }
        self._reservation.merge(storage)?;
        let routing = self.planning_scope(core)?;
        let query = self.question(core, Phase::Route)?;
        query.routing = routing;
        query.routes.push(route);
        Ok(())
    }
}
