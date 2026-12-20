//! The current heat owner supplies a single establishing occurrence. Only an
//! exact earlier, personally retained completion can become a state link.
use super::*;
use crate::execution::{CoreMutation, ExecutionError};
use crate::fire_care::FireOperation;

impl CoreMutation<'_> {
    pub(crate) fn link_heat_requirement(
        &mut self,
        actor: &str,
        action: &str,
        hearth: &str,
        establishing: FireOperation,
    ) -> Result<(), ExecutionError> {
        let Some(reference) = self
            .state
            .physical
            .entities
            .get(hearth)
            .and_then(|entity| entity.heat.as_ref())
            .filter(|heat| heat.lit == (establishing == FireOperation::Light))
            .and_then(|heat| heat.established_by.as_deref())
            .filter(|reference| reference.actor_id == actor)
        else {
            return Ok(());
        };
        let activity = &self.state.activity;
        let Some(current) = activity
            .active(action)
            .map_err(ExecutionError::Activity)?
            .filter(|entry| entry.actor_id == actor)
        else {
            return Ok(());
        };
        // Exact resident lookup only. A missing or evicted antecedent is an
        // external requirement; physical execution never fetches history.
        let Some(owner) = activity.collections.get(actor) else {
            return Ok(());
        };
        let Some(source_record) = owner.records.get(&reference.occurrence_id) else {
            return Ok(());
        };
        let current_record = owner
            .records
            .get(&current.id)
            .ok_or(ExecutionError::Invariant)?;
        let source = &source_record.occurrence;
        if source_record.position >= current_record.position
            || source.status != ActivityStatus::Completed
            || source.revoked == Some(true)
            || source.ended_at.is_none_or(|at| at > current.at)
            || !matches!(&source.command, NativeCommand::TendFire { target_id, operation, .. }
                if target_id == hearth && *operation == establishing)
        {
            return Ok(());
        }
        let Some(result) = &source.result_evidence else {
            return Ok(());
        };
        let budget = self.journal.byte_budget().clone();
        let _workspace = budget.reserve(result.id_len().ok_or(ExecutionError::Capacity)?)?;
        let privacy = self
            .state
            .experience
            .actor(actor)
            .map(|owner| &owner.privacy);
        if privacy.is_some_and(|privacy| {
            privacy.revoked(&source.id)
                || source.evidence_ids.iter().any(|id| privacy.revoked(id))
                || privacy.revoked(&result.id())
        }) || !result.recent_eligible(self.state, actor, &budget)?
        {
            return Ok(());
        }
        self.journal
            .activity
            .link_heat_source(
                &mut self.state.activity,
                actor,
                action,
                &reference.occurrence_id,
            )
            .map_err(ExecutionError::Activity)
    }
}

impl ActivityJournal {
    /// Add a state relationship to the running occurrence with the same undo
    /// and persistence owner as actual material consumption links.
    fn link_heat_source(
        &mut self,
        state: &mut ActivityState,
        actor: &str,
        action: &str,
        source: &str,
    ) -> Result<(), ActivityError> {
        let Some(entry) = state.active(action)? else {
            return Ok(());
        };
        if entry.actor_id != actor || entry.id == source {
            return Err(ActivityError::InvalidStructure);
        }
        if entry.connections.len() as u64 >= state.limits.links
            || entry
                .connections
                .iter()
                .any(|link| link.from == source && link.relation == ConnectionKind::State)
        {
            return Ok(());
        }
        self.reserve(entry.id.len() + source.len() + size_of::<ActivityConnection>())?;
        let id = entry.id.clone();
        self.record_before(state, actor, &id)?;
        let entry = &mut state
            .collections
            .get_mut(actor)
            .and_then(|owner| owner.records.get_mut(&id))
            .ok_or(ActivityError::InvalidStructure)?
            .occurrence;
        entry
            .connections
            .try_reserve_exact(1)
            .map_err(|_| ActivityError::Capacity)?;
        entry.connections.push(ActivityConnection {
            from: source.to_owned(),
            relation: ConnectionKind::State,
            quantity: None,
            port: None,
        });
        entry.validate(actor, &state.limits, &state.display)?;
        self.settle_record(state, actor, &id)
    }
}
