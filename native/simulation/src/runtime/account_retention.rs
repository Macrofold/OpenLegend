//! A live account is prepared and applied through its original session.
use super::*;
use crate::experience::{AccountRetentionRead, next_due_actor};

impl NativeWorldSession {
    /// Pick one due account owner from scalar headers and prepare its complete
    /// resident sources while the accepted turn is still held. Partial
    /// installations cannot imply a negative result for omitted history.
    /// Advance the fair service cursor before preparation can refuse.
    pub fn begin_resident_account_retention(
        &mut self,
        next_actor: &mut usize,
        limits: RetentionPreparation,
        summary_prefix: &str,
    ) -> Result<Option<CandidateKey>, RuntimeError> {
        self.require_active()?;
        let state = &self.session.accepted().map_err(failure)?.state;
        if state.physical.header.paused {
            return Ok(None);
        }
        let Some((index, actor)) = next_due_actor(state, *next_actor) else {
            return Ok(None);
        };
        *next_actor = index + 1;
        let prepared = AccountRetentionRead::prepare_resident(
            state,
            actor,
            limits,
            summary_prefix,
            &self.budget,
        )
        .map_err(failure)?;
        self.session
            .begin_account_retention(prepared)
            .map(Some)
            .map_err(failure)
    }
}
