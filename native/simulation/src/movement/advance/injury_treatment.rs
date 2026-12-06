//! Complete the exact bounded treatment and material claim atomically.
use super::*;
use crate::contact::regional;
use crate::host::retained_size::HeapBytes;
use crate::item_holds::{ActionHoldKey, ClaimState};

impl MoveAdvanceCursor {
    pub(super) fn finish_injury_treatment(&mut self, core: &mut CoreMutation<'_>) -> Result<(), ExecutionError> {
        let installed = core.state.installed.clone();
        let refusal = &installed.ordinary_actions.value().not_applicable.message;
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (actor, action) = bound_state(core.state, &self.actor_id, id, self.physical_life)?;
        if !action.is_treating_injury() {
            return Err(ExecutionError::Invariant);
        }
        let binding = action.injury_treatment.as_ref().ok_or(ExecutionError::Invariant)?;
        let Some(policy) = installed.body_policy.as_ref().filter(|policy| policy.pin() == &binding.policy) else {
            self.fail(refusal)?;
            return Ok(());
        };
        let rules = regional::care(Some(policy.value())).ok_or(ExecutionError::Invariant)?;
        let (method, dressing) = rules.method(&binding.method).ok_or(ExecutionError::Invariant)?;
        let now = core.state.physical.header.sim_time;
        if actor.world_support().is_none() || !regional::treatment_wound(actor, binding)
            .is_some_and(|wound| wound.can_treat(rules, dressing, now, 0.0)) {
            self.fail(refusal)?;
            return Ok(());
        }
        let _scratch = self.budget.reserve(binding.heap_bytes().ok_or(ExecutionError::Capacity)? + id.len() + 256)?;
        let binding = binding.as_ref().clone();
        let debit = if let Some(stock) = &binding.stock {
            let hold = ActionHoldKey::Treatment(0).id(id);
            if !core.state.physical.holds.matches_item(&self.actor_id, id, &hold, &stock.item, 1, &stock.definition) {
                self.fail(refusal)?;
                return Ok(());
            }
            let amounts = indexmap::IndexMap::from([(stock.item.clone(), 1)]);
            let Some(debit) = core.plan_owned_debits_with_hold(&self.actor_id, &amounts, Some((&stock.item, 1)))? else {
                self.fail(refusal)?;
                return Ok(());
            };
            Some((hold, debit))
        } else { None };
        if !core.physical().advance_timed_work(&self.actor_id, id, self.seconds, installed.time_epsilon)? {
            return Err(ExecutionError::Invariant);
        }
        if let Some((hold, debit)) = debit {
            core.physical().end_item_hold(&hold, ClaimState::Consumed)?;
            core.record_owned_debit_sources(&self.actor_id, id, &debit)?;
            core.use_owned_lots(&self.actor_id, "wound-treatment", debit)?;
        }
        regional::apply_treatment(core, &self.actor_id, &binding)?;
        self.reserve(method.complete.len() * 3)?;
        let mut result = installed.ordinary_actions.value().movement_completed.outcome(true);
        result.message = method.complete.as_str().into();
        if dressing { result.spent = Some(1); }
        self.production_result = Some(result);
        self.phase = Phase::Finish;
        Ok(())
    }
}
