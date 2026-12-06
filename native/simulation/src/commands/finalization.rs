//! A command result becomes usable by plan dispatch only after its real child
//! transaction and Source finishInDraft consequence boundary have completed.
use super::Outcome;
use crate::events::WorldEvent;
use crate::execution::{CandidateCheckpoint, CoreMutation, ExecutionError};
use crate::experience::MemoryAcquisitionError;
use crate::host::retained_size::{HeapBytes, heap_sum};
use crate::host::{ByteBudget, ByteReservation};
use crate::identity::MAX_SAFE_INTEGER;
use std::mem::size_of;

pub(crate) struct PendingCommandCompletion {
    actor_id: String,
    command_id: String,
    outcome: Outcome,
    finalize: bool,
    refusal_evidence: bool,
    sequence: u64,
    at: f64,
    exposure: Option<super::exposure::CommandExposure>,
    native_movement: Option<super::NativeMovementInput>,
    strike_review: Option<Box<crate::contact::StrikeReviewOffer>>,
    hearth_review: Option<crate::hearth::MaterialReview>,
    _reservation: ByteReservation,
}
impl PendingCommandCompletion {
    pub(super) fn new(
        core: &CoreMutation<'_>,
        actor_id: &str,
        command_id: &str,
        outcome: Outcome,
        finalize: bool,
        refusal_evidence: bool,
        exposure: Option<super::exposure::CommandExposure>,
        native_movement: Option<super::NativeMovementInput>,
        strike_review: Option<Box<crate::contact::StrikeReviewOffer>>,
        hearth_review: Option<crate::hearth::MaterialReview>,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let reservation = budget.reserve(
            heap_sum([
                size_of::<Self>(),
                actor_id.len(),
                command_id.len(),
                outcome.heap_bytes().ok_or(ExecutionError::Capacity)?,
                hearth_review.heap_bytes().ok_or(ExecutionError::Capacity)?,
                native_movement
                    .heap_bytes()
                    .ok_or(ExecutionError::Capacity)?,
            ])
            .ok_or(ExecutionError::Capacity)?,
        )?;
        Ok(Self {
            actor_id: actor_id.into(),
            command_id: command_id.into(),
            outcome,
            finalize,
            refusal_evidence,
            sequence: core.state.physical.header.sequence,
            at: core.state.physical.header.sim_time,
            exposure,
            native_movement,
            strike_review,
            hearth_review,
            _reservation: reservation,
        })
    }
}
/// Only the common finalizer creates this proof. A raw command outcome cannot
/// advance a plan frontier before rollback or its consequence reconciliation.
pub(crate) struct CompletedCommand(PendingCommandCompletion);
impl CompletedCommand {
    pub(crate) fn outcome(&self) -> &Outcome {
        &self.0.outcome
    }
    pub(crate) fn hearth_review(&self) -> Option<&crate::hearth::MaterialReview> {
        self.0.hearth_review.as_ref()
    }
    pub(crate) fn kept(&self) -> bool {
        self.0.outcome.ok || self.0.refusal_evidence
    }
    pub(crate) fn strike_review(&self) -> Option<&crate::contact::StrikeReviewOffer> {
        self.0.strike_review.as_deref()
    }
    pub(crate) fn actor_id(&self) -> &str {
        &self.0.actor_id
    }
    pub(crate) fn command_id(&self) -> &str {
        &self.0.command_id
    }
}
pub(crate) fn complete_command_in_draft(
    core: &mut CoreMutation<'_>,
    child: CandidateCheckpoint,
    mut pending: PendingCommandCompletion,
    events: &[WorldEvent],
    budget: &ByteBudget,
) -> Result<CompletedCommand, MemoryAcquisitionError> {
    let reconcile = (|| -> Result<(), MemoryAcquisitionError> {
        if core.state.physical.header.sequence != pending.sequence
            || core.state.physical.header.sim_time != pending.at
        {
            return Err(ExecutionError::InvalidCheckpoint.into());
        }
        if pending.outcome.ok && pending.finalize {
            finish_boundary(
                core,
                &child,
                &pending.actor_id,
                events,
                pending.exposure.take(),
                budget,
            )?;
            if let Some(movement) = pending.native_movement.take() {
                crate::native_controller::complete_movement(
                    core,
                    &pending.actor_id,
                    pending
                        .outcome
                        .action_id
                        .as_deref()
                        .ok_or(ExecutionError::Invariant)?,
                    movement,
                )?;
                // Source nativeMovementTransition first completes its command,
                // then completes the controller consequence. Preserve both real
                // sequence/transition boundaries; no extra occurrence is emitted.
                finish_boundary(core, &child, &pending.actor_id, events, None, budget)?;
            }
        }
        Ok(())
    })();
    if let Err(error) = reconcile {
        core.journal.rollback_to(core.state, child)?;
        return Err(error);
    }
    // A deliberate attempt can teach that the exact terms are unavailable.
    // Preserve only that staged personal result while dependent actions still
    // see the failed outcome. This path has no transfer or physical effect.
    if pending.outcome.ok || pending.refusal_evidence {
        core.journal.keep(core.state, child)?;
    } else {
        core.journal.rollback_to(core.state, child)?;
    }
    pending.exposure = None;
    pending.native_movement = None;
    Ok(CompletedCommand(pending))
}
fn finish_boundary(
    core: &mut CoreMutation<'_>,
    child: &CandidateCheckpoint,
    actor: &str,
    events: &[WorldEvent],
    exposure: Option<super::exposure::CommandExposure>,
    budget: &ByteBudget,
) -> Result<(), MemoryAcquisitionError> {
    // An empty imported coaching owner still has the Source deletion duty.
    core.reconcile_coaching()?;
    // A genuine command completion changes the semantic world. Source's
    // transition finalizer discards an inherited sampling countdown here;
    // replay/no-op completions never enter this boundary. The physical clock
    // checkpoint restores it if the command or its outer candidate is rejected.
    // docs/simulation-time.md#native-interval-contract
    core.state.physical.header.native_interval = None;
    let next = core
        .state
        .physical
        .header
        .sequence
        .checked_add(1)
        .filter(|next| *next <= MAX_SAFE_INTEGER)
        .ok_or(ExecutionError::Identity)?;
    core.state.physical.header.sequence = next;
    core.reconcile_command_semantics(child, actor)?;
    core.sync_sensory_changes()?;
    if let Some(exposure) = exposure {
        exposure.reconcile(core, budget)?;
    }
    Ok(())
}
