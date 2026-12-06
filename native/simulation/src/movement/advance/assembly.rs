//! The ordinary elapsed-work cursor owns completion. Both the exact held
//! lots and the current physical space must still support this structure.
use super::*;
use crate::assembly::build::{self, Check};
use crate::host::retained_size::HeapBytes;

impl MoveAdvanceCursor {
    pub(super) fn check_assembly(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<Progress, ExecutionError> {
        if !core.journal.material_gather.protected {
            return Err(ExecutionError::ConstructionGatherNeedsAuthority);
        }
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (actor, action) = bound(core, &self.actor_id, id, self.physical_life)?;
        let work = action
            .assembly_work
            .as_ref()
            .ok_or(ExecutionError::Invariant)?;
        let installed = core.state.installed.clone();
        let camp = installed
            .retained
            .camp_blueprints
            .as_ref()
            .ok_or(ExecutionError::Invariant)?;
        let blueprint = camp
            .get(&work.plan.definition)
            .ok_or(ExecutionError::Invariant)?;
        if let Some(problem) =
            build::current_problem(core.state, &core.journal.material_gather, actor, action)?
        {
            self.fail(&problem.message)?;
            return self.drive(core, None);
        }
        let mut custody = self.budget.reserve(
            work.plan.heap_bytes().ok_or(ExecutionError::Capacity)?
                + work.bounds.heap_bytes().ok_or(ExecutionError::Capacity)?,
        )?;
        let plan = work.plan.clone();
        let bounds = work.bounds.clone();
        let check =
            match Check::prepare(core, &self.actor_id, blueprint, &plan, false, &self.budget)? {
                Ok(check) => check,
                Err(problem) => {
                    self.fail(&camp.messages.site_refusal(problem).message)?;
                    return self.drive(core, None);
                }
            };
        if check.bounds() != bounds {
            self.fail(&camp.messages.changed.message)?;
            return self.drive(core, None);
        }
        self.binding.serial = core.journal.next_provider_serial()?;
        let mut query = GeometryQueries::new(self.binding);
        custody.merge(check.write(&mut query))?;
        self.queries = Some((query, custody));
        self.phase = Phase::AssemblyWork;
        Ok(Progress::Geometry)
    }

    pub(super) fn finish_assembly_geometry(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        let installed = core.state.installed.clone();
        let camp = installed
            .retained
            .camp_blueprints
            .as_ref()
            .ok_or(ExecutionError::Invariant)?;
        if let Some(problem) = Check::problem(&camp.messages, &answer)? {
            self.fail(&problem.message)?;
            return self.drive(core, None);
        }
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (_, action) = bound(core, &self.actor_id, id, self.physical_life)?;
        let work = action
            .assembly_work
            .as_ref()
            .ok_or(ExecutionError::Invariant)?;
        let blueprint = camp
            .get(&work.plan.definition)
            .ok_or(ExecutionError::Invariant)?;
        if !core.physical().advance_timed_work(
            &self.actor_id,
            id,
            self.seconds,
            installed.time_epsilon,
        )? {
            return Err(ExecutionError::Invariant);
        }
        let entity = core.place_bound_assembly(&self.actor_id, id, blueprint)?;
        // The completed work replaced the scene used by this continuation.
        self.binding.geometry_revision = core.state.geometry_revision();
        let mut result = camp.messages.finished.outcome(true);
        result.entity_id = Some(entity);
        self.production_result = Some(result);
        self.phase = Phase::Finish;
        self.drive(core, None)
    }
}
