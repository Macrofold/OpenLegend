//! Freeze the observed place. Command preparation owns reach and routing.
use super::*;

impl NpcCandidateCursor {
    pub(super) fn binding(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<GeometryBinding, ExecutionError> {
        Ok(GeometryBinding::new(
            self.candidate,
            core.state.geometry_revision(),
            core.journal.next_provider_serial()?,
        ))
    }
    pub(super) fn begin_approach(
        &mut self,
        core: &mut CoreMutation<'_>,
        target: usize,
    ) -> Result<(), ExecutionError> {
        let target = &self.targets[target];
        if !target.visible || !target.current_pose {
            return Ok(());
        }
        let subject = core.state.physical.entities.get(&target.id)
            .ok_or(ExecutionError::MissingEntity)?;
        let (command, guard) = crate::commands::invocation::movement_approach(
            core,
            &self.actor,
            &core.state.installed.actor_response_limits.choice_preparation_id,
            subject,
            target.interaction_height,
            &self.budget,
        )?;
        let origin = core
            .state
            .physical
            .entities
            .get(&self.actor)
            .and_then(|entity| entity.world_position())
            .ok_or(ExecutionError::InvalidPosition)?;
        let body = target.body;
        let distance = crate::spatial::distance(origin, target.observed);
        let reach = core.state.installed.movement.interaction_radius();
        let warms = target.heat_lit == Some(true)
            && self.weather.as_ref().is_some_and(|weather| weather.cold);
        let id = self.id(&["approach:", &target.id])?;
        self.start(
            core,
            id,
            NpcOfferMeaning::Approach {
                body,
                distance,
                reach,
                warms,
            },
            command,
            guard,
            WorkTransitionMode::Replace,
        )
    }
}
