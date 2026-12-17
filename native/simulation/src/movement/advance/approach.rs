//! Only a physical check at the committed foot can start or complete work.
use super::*;

impl MoveAdvanceCursor {
    /// Only unstarted, spatially blocked work can change its contact.
    pub(super) fn lost_stance(
        &mut self,
        core: &mut CoreMutation<'_>,
        reason: &str,
    ) -> Result<Progress, ExecutionError> {
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        if core.refresh_work_approach(&self.actor_id, id)? {
            self.phase = Phase::Done;
            return Ok(Progress::Complete);
        }
        self.fail(reason)?;
        self.drive(core, None)
    }

    pub(super) fn navigation_current(
        &self,
        core: &CoreMutation<'_>,
        entity: &Entity,
        action: &Action,
        nav: &NavigationPending,
    ) -> Result<bool, ExecutionError> {
        if nav.failure.is_some() {
            return action.recheck_route(core.state, entity, &nav.request, &self.budget);
        }
        // The detached reader owns freshness for unresolved pages.
        Ok(!nav.request.refresh
            && crate::time::action_route_origin_current(entity, &nav.request, &self.budget)?)
    }

    pub(super) fn check_approach_move(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<Progress, ExecutionError> {
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (actor, action) = bound(core, &self.actor_id, id, self.physical_life)?;
        let goal = action.approach.as_ref().ok_or(ExecutionError::Invariant)?;
        if let Some(ray) = goal.ray(core.state, actor, &self.budget)? {
            let storage = self
                .budget
                .reserve(size_of::<GeometryQueries>() + size_of_val(&ray))?;
            self.binding.serial = core.journal.next_provider_serial()?;
            let mut query = GeometryQueries::new(self.binding);
            query.sight.push(ray);
            self.queries = Some((query, storage));
            self.phase = Phase::ApproachReach;
            return Ok(Progress::Geometry);
        }
        self.continue_approach(core, None)
    }

    /// A blocked physical leg consumes one repair. A stale page or a changed
    /// travel posture asks the family to sample again without spending one.
    pub(super) fn continue_approach(
        &mut self,
        core: &mut CoreMutation<'_>,
        reach: Option<f64>,
    ) -> Result<Progress, ExecutionError> {
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (actor, action) = bound(core, &self.actor_id, id, self.physical_life)?;
        let installed = core.state.installed.clone();
        if !action.path.is_empty() {
            if self.seconds == 0.0 {
                self.phase = Phase::Done;
                return Ok(Progress::Complete);
            }
            let speed = installed
                .movement_speed_at(actor, core.state.physical.header.sim_time - self.seconds)?;
            self.start_motion(core, speed * self.seconds, Phase::PositiveMotion)?;
            return self.drive(core, None);
        }
        if !self.refreshing
            && action.replans.unwrap_or(0) >= installed.movement_settings.max_replans
        {
            self.fail(&installed.ordinary_actions.value().movement_changing_route)?;
            return self.drive(core, None);
        }
        if crate::reception::vision_parameters(&installed, actor).radius == 0.0
            || installed
                .capabilities
                .capability_blocked(Some(actor), "locomotion")?
        {
            self.fail(&installed.ordinary_actions.value().unreachable.message)?;
            return self.drive(core, None);
        }
        let route = if let Some(goal) = &action.approach {
            goal.route(core.state, actor, false, &self.budget)?
        } else {
            let target = action
                .approach_target(core.state)
                .filter(|target| action.site_matches(target))
                .ok_or(ExecutionError::Invariant)?;
            crate::geometry::approach::interaction(
                actor,
                target,
                reach.ok_or(ExecutionError::Invariant)?,
                crate::geometry::ApproachOptions::for_walk(core.state, false),
                &self.budget,
            )?
        };
        self.ask_repair(core, route)
    }

    pub(super) fn ask_repair(
        &mut self,
        core: &mut CoreMutation<'_>,
        (mut route, mut storage): (RouteQuery, ByteReservation),
    ) -> Result<Progress, ExecutionError> {
        if let RouteQuery::Approach { options, .. } = &mut route {
            options.excluded = self.failed_foot.take().map(|foot| *foot);
        }
        storage.merge(self.budget.reserve(size_of::<GeometryQueries>())?)?;
        if !self.refreshing {
            let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
            core.physical()
                .increment_action_replans(&self.actor_id, id)?;
        }
        self.binding.serial = core.journal.next_provider_serial()?;
        let mut query = GeometryQueries::new(self.binding);
        query.plan_for(core.state, &self.actor_id, &self.budget)?;
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        query.avoid_exposure = bound(core, &self.actor_id, id, self.physical_life)?
            .1
            .avoid_exposure;
        query.routes = vec![route];
        self.queries = Some((query, storage));
        self.phase = Phase::Route;
        Ok(Progress::Geometry)
    }
}
