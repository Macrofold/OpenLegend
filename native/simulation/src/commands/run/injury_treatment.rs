//! Self-treatment binds the exact current wound and, when needed, one lot.
use super::*;
use crate::contact::regional::{self, InjuryStage, Treatment};

impl CommandCursor {
    pub(super) fn prepare_injury_treatment(&mut self, core: &mut CoreMutation<'_>) -> Result<(), ExecutionError> {
        let NativeCommand::TreatInjury { envelope, method, injury_id, injury_revision } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let installed = core.state.installed.clone();
        let refusal = &installed.ordinary_actions.value().not_applicable;
        let Some(policy) = installed.body_policy.as_ref() else { self.refuse(refusal); return Ok(()) };
        let Some(rules) = regional::care(Some(policy.value())) else { self.refuse(refusal); return Ok(()) };
        let Some((method, dressing)) = rules.method(method) else { self.refuse(refusal); return Ok(()) };
        let actor = core.state.physical.entities.get(&envelope.actor_id).ok_or(ExecutionError::MissingActor)?;
        if let Some(action) = actor.actor.as_ref().and_then(|actor| actor.action.as_ref())
            && let Some(binding) = action.injury_treatment.as_ref()
            && &binding.injury == injury_id && binding.method == method.id
            && regional::treatment_wound(actor, binding).is_some_and(|wound|
                binding.revision == *injury_revision || wound.revision == *injury_revision)
        {
            self.reserve(action.id.len())?;
            let mut result = installed.ordinary_actions.value().accepted.outcome(true);
            result.action_id = Some(action.id.clone());
            self.outcome = Some(result);
            self.phase = Phase::Done;
            return Ok(());
        }
        let now = core.state.physical.header.sim_time;
        let Some(wound) = regional::active(actor, now).find(|wound| &wound.id == injury_id && wound.revision == *injury_revision)
            .filter(|wound| actor.world_support().is_some() && actor.spatial.local_pose.is_none()
                && wound.can_treat(rules, dressing, now, method.seconds)) else { self.refuse(refusal); return Ok(()) };
        let stock = if dressing {
            let Some(stock) = regional::select_stock(core.state, &actor.id, rules)? else {
                self.reserve(rules.missing_material.len() * 3)?;
                self.outcome = Some(outcome(false, "missing-material", &rules.missing_material));
                self.phase = Phase::Done;
                return Ok(());
            };
            Some(stock)
        } else { None };
        let binding = Treatment { method: method.id.clone(), injury: wound.id.clone(), revision: wound.revision,
            from_fresh: wound.stage == InjuryStage::Fresh, policy: policy.pin().clone(), stock };
        let action = Action::treat_injury(envelope.id.clone(), binding, method.seconds);
        self.action_storage = Some(self.budget.reserve(size_of::<Action>() + action.heap_bytes().ok_or(ExecutionError::Capacity)?)?);
        self.action = Some(action);
        self.phase = Phase::Prepared;
        Ok(())
    }

    pub(super) fn prepare_injury_view(&mut self, core: &CoreMutation<'_>) -> Result<(), ExecutionError> {
        let treatment = self.action.as_ref().and_then(|action| action.injury_treatment.as_ref())
            .ok_or(ExecutionError::Invariant)?;
        let (method, _) = regional::care(core.state.installed.body_policy.as_ref().map(|policy| policy.value()))
            .and_then(|rules| rules.method(&treatment.method)).ok_or(ExecutionError::Invariant)?;
        let storage = self.budget.reserve(size_of::<ActivityView>() + method.label.len() * 4)?;
        self.view = Some(ActivityView { name: method.label.as_str().into(), actor: None, tool: None,
            target: None, facts: Vec::new(), children: None, result: None });
        self.view_reservation = Some(storage);
        Ok(())
    }
}
