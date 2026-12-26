//! Harvest ends by giving the worker what the target held. Remains stay, now
//! empty. A workshop piece leaves the world after everyone has seen it go.
use super::*;
use crate::host::retained_size::HeapBytes;
use crate::{commands::ActivityOutput, hearth::take_down, worlds::base_harvest as harvest};

impl MoveAdvanceCursor {
    pub(super) fn advance_harvest(
        &mut self,
        core: &mut CoreMutation<'_>,
        visible: bool,
    ) -> Result<Progress, ExecutionError> {
        let action_id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (_, action) = bound(core, &self.actor_id, action_id, self.physical_life)?;
        let target = action
            .target_id
            .as_deref()
            .ok_or(ExecutionError::Invariant)?;
        let target = core.state.physical.entities.get(target);
        let placed = target.and_then(|target| Some((target, take_down::piece(core.state, target)?.0)));
        if target.is_none() || placed.is_some() && !visible {
            return self.advance_take_down(core, Some(take_down::lost()));
        }
        if let Some((target, piece)) = placed {
            let problem = take_down::problem(core.state, &self.actor_id, target, piece);
            return self.advance_take_down(core, problem);
        }
        let target = target.filter(|target| visible && harvest::fresh(target));
        let Some(remains) = target.and_then(|target| target.remains.as_ref()) else {
            self.fail(harvest::FAILED)?;
            return self.drive(core, None);
        };
        if action.stage == "approaching" {
            self.start_target_work(core, action.replans)?;
            self.phase = Phase::Done;
            return Ok(Progress::Complete);
        }
        let epsilon = core.state.installed.time_epsilon;
        let earned = self.seconds * self.work_rate;
        if action.remaining_seconds > earned + epsilon {
            core.physical()
                .advance_timed_work(&self.actor_id, action_id, earned, epsilon)?;
            self.phase = Phase::Done;
            return Ok(Progress::Complete);
        }
        let target = action.target_id.as_ref().ok_or(ExecutionError::Invariant)?;
        let bytes = remains.heap_bytes().ok_or(ExecutionError::Capacity)?;
        let _workspace = self.budget.reserve(
            bytes
                .checked_mul(4)
                .and_then(|b| b.checked_add(target.len() + action_id.len() + 512))
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let target = target.clone();
        let mut after = remains.clone();
        if !harvest::can_cut(core, &self.actor_id)? {
            self.fail(harvest::FAILED)?;
            return self.drive(core, None);
        }
        let mut outputs = Vec::with_capacity(after.yields.len());
        for yield_item in &after.yields {
            let item_id = core.produce_carried_stock(
                &self.actor_id,
                &yield_item.definition_id,
                yield_item.quantity,
            )?;
            outputs.push(ActivityOutput {
                port: yield_item.definition_id.clone(),
                definition_id: yield_item.definition_id.clone(),
                item_id,
                quantity: yield_item.quantity,
            });
        }
        after.harvested = true;
        core.physical().set_remains(&target, Some(after))?;
        core.physical()
            .advance_timed_work(&self.actor_id, action_id, earned, epsilon)?;
        let mut completed = core
            .state
            .installed
            .ordinary_actions
            .value()
            .movement_completed
            .outcome(true);
        completed.outputs = Some(outputs);
        self.reserve(completed.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        self.production_result = Some(completed);
        let event = crate::native_controller::feeding::stage(
            core,
            &self.actor_id,
            &target,
            "harvested",
            harvest::COMPLETED.into(),
            indexmap::IndexMap::new(),
        )?;
        self.reserve(event.id.len())?;
        self.event = Some(event.id.clone());
        self.after_event = Phase::Finish;
        Ok(Progress::Occurrence(event))
    }

    /// The same walk and timer as a harvest, with the piece's own materials.
    fn advance_take_down(
        &mut self,
        core: &mut CoreMutation<'_>,
        problem: Option<&'static str>,
    ) -> Result<Progress, ExecutionError> {
        if let Some(problem) = problem {
            self.fail(problem)?;
            return self.drive(core, None);
        }
        let action_id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (_, action) = bound(core, &self.actor_id, action_id, self.physical_life)?;
        if action.stage == "approaching" {
            return self.start_contact_work(core);
        }
        let installed = core.state.installed.clone();
        let epsilon = installed.time_epsilon;
        let earned = self.seconds * self.work_rate;
        let finished = action.remaining_seconds <= earned + epsilon;
        let target = action.target_id.clone().ok_or(ExecutionError::Invariant)?;
        core.physical().advance_timed_work(&self.actor_id, action_id, earned, epsilon)?;
        if !finished {
            self.phase = Phase::Done;
            return Ok(Progress::Complete);
        }
        let piece = core.state.physical.entities.get(&target)
            .and_then(|target| target.hearth.as_ref())
            .and_then(|placed| installed.retained.hearths.get(&placed.definition.id))
            .map(|row| &row.definition)
            .ok_or(ExecutionError::Invariant)?;
        let mut outputs = Vec::with_capacity(piece.inputs.len());
        for input in &piece.inputs {
            let item_id = core.produce_carried_stock(&self.actor_id, &input.definition.id, input.quantity)?;
            outputs.push(ActivityOutput {
                port: input.definition.id.clone(),
                definition_id: input.definition.id.clone(),
                item_id,
                quantity: input.quantity,
            });
        }
        let mut completed = installed.ordinary_actions.value().movement_completed.outcome(true);
        completed.outputs = Some(outputs);
        self.reserve(completed.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        self.production_result = Some(completed);
        let event = crate::native_controller::feeding::stage(
            core,
            &self.actor_id,
            &target,
            "piece-taken-down",
            take_down::completed(piece),
            indexmap::IndexMap::new(),
        )?;
        self.reserve(event.id.len())?;
        self.event = Some(event.id.clone());
        self.after_event = Phase::PieceRetire;
        Ok(Progress::Occurrence(event))
    }

    pub(super) fn retire_taken_down_piece(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<(), ExecutionError> {
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (_, action) = bound(core, &self.actor_id, id, self.physical_life)?;
        let piece = action.target_id.clone().ok_or(ExecutionError::Invariant)?;
        core.remove_taken_down_piece(&piece)?;
        self.binding.geometry_revision = core.state.geometry_revision();
        self.phase = Phase::Finish;
        Ok(())
    }
}
