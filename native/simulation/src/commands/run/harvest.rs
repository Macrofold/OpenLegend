//! Harvest works on a thing for what it holds: fresh remains, or a placed piece
//! that someone takes down.
use super::*;
use crate::{hearth::take_down, reception::SightBatch, worlds::base_harvest as harvest};

impl CommandCursor {
    pub(super) fn prepare_harvest_view(&mut self, core: &CoreMutation<'_>) -> Result<(), ExecutionError> {
        let NativeCommand::Harvest { target_id, .. } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let label = core.state.physical.entities.get(target_id)
            .filter(|target| take_down::piece(core.state, target).is_some())
            .map_or(harvest::LABEL, |target| take_down::choice(self.actor_id(), target).0);
        let mut store = self.budget.reserve(280)?;
        let view = ActivityView {
            name: label.into(),
            actor: None,
            tool: None,
            target: None,
            facts: vec![],
            children: None,
            result: None,
        };
        store.resize(view.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        self.view = Some(view);
        self.view_reservation = Some(store);
        Ok(())
    }
    pub(super) fn prepare_harvest(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<bool, ExecutionError> {
        let NativeCommand::Harvest {
            envelope,
            target_id,
        } = &self.command
        else {
            return Err(ExecutionError::Invariant);
        };
        let target = core.state.physical.entities.get(target_id);
        let piece = target.and_then(|target| {
            let (definition, seconds) = take_down::piece(core.state, target)?;
            Some((take_down::problem(core.state, &envelope.actor_id, target, definition), seconds))
        });
        if let Some((Some(problem), _)) = piece {
            self.outcome = Some(outcome(false, "not-harvestable", problem));
            self.phase = Phase::Done;
            return Ok(false);
        }
        if piece.is_none() && !target.is_some_and(harvest::fresh) {
            self.outcome = Some(outcome(false, "not-harvestable", harvest::UNAVAILABLE));
            self.phase = Phase::Done;
            return Ok(false);
        }
        if piece.is_none() && !harvest::can_cut(core, &envelope.actor_id)? {
            self.outcome = Some(outcome(false, "missing-tool", harvest::MISSING_TOOL));
            self.phase = Phase::Done;
            return Ok(false);
        }
        let seconds = piece.map_or(
            core.state.installed.ordinary_actions.value().harvest_seconds,
            |(_, seconds)| seconds,
        );
        self.action_storage = Some(
            self.budget
                .reserve(envelope.id.len() + target_id.len() + 32)?,
        );
        self.action = Some(Action::harvest(
            envelope.id.clone(),
            target_id.clone(),
            seconds,
        ));
        self.binding.serial = core.journal.next_provider_serial()?;
        self.sight = Some(
            SightBatch::prepare(
                &core.state.physical,
                &core.state.installed,
                &envelope.actor_id,
                &[target_id],
                self.binding,
                &self.budget,
            )
            .map_err(|_| ExecutionError::Invariant)?,
        );
        self.phase = Phase::GatherSight;
        Ok(true)
    }
}
