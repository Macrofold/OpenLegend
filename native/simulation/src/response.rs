//! Supplied decisions use the same semantic command, knowledge and memory
//! owners as ordinary gameplay. Only a completed cursor can append a receipt;
//! replay storage is not an alternate command or writable-world interface.

use crate::commands::Outcome;
use crate::execution::ExecutionError;
use crate::host::retained_size::{HeapBytes, heap_sum, map_storage};
use crate::host::{ByteBudget, ByteReservation};
use crate::values::{deserialize_safe_integer, is_safe_record_id};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use std::mem::size_of;

mod state;
pub(crate) use state::{ResponseCheckpoint, ResponseJournal, ResponseState};
mod envelope;
mod save;
pub(crate) use envelope::{ActorResponse, ResponseEnvelopeError, ResponseKind, ResponseOperation};
mod bindings;
pub use bindings::{AppraisalSelection, AppraisalSourceAlias, PersonalOrdinal, ResponseConsumer};
pub(crate) use bindings::{
    AppraisalCreatesAnswer, AppraisalCreatesRequest,
    PreparedResponseAppraisals, ResponseActionChoice, ResponseAttention, ResponseAttemptBinding,
    ResponseAttemptCandidate, ResponseBindingInput, ResponseBindings, ResponseGoalTarget, ResponseNativeGuard,
    ResponseObservation, ResponseReads, ResponseSemanticCause, ResponseSituation,
    ResponseValidityRoute, ResponseWorkIdentity, capture_attempt_candidates,
};
mod aliases;
pub(crate) use aliases::ResponseAliases;
mod actions;
pub(crate) mod expression;
mod run;
mod slots;
mod sources;
pub(crate) use sources::receipt_sources_current;
pub use envelope::{well_formed_goal_cue, within_physical_choice_limit};
pub(crate) use expression::{
    CompletedExpression, ExpressionAnswer, ExpressionCursor, ExpressionStep,
};
pub(crate) use run::{
    CompletedResponse, ResponseAnswer, ResponseCursor, ResponseStep,
};
mod think;
pub(crate) use think::{CompletedThought, Thought, remember_thought};

pub(super) struct ComponentResult {
    outcome: Outcome,
    storage: ByteReservation,
}
impl ComponentResult {
    fn from_parts(parts: (Outcome, ByteReservation)) -> Self {
        Self {
            outcome: parts.0,
            storage: parts.1,
        }
    }
    fn prepare(
        ok: bool,
        code: &str,
        message: crate::text::TextRef<'_>,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let storage = budget.reserve(
            code.len()
                .checked_add(message.storage_bytes())
                .ok_or(ExecutionError::Capacity)?,
        )?;
        Ok(Self {
            outcome: Outcome {
                ok,
                code: code.into(),
                message: message.to_owned(),
                spent: None,
                outputs: None,
                recipe_id: None,
                item_id: None,
                entity_id: None,
                goal_id: None,
                plan_id: None,
                action_id: None,
            },
            storage,
        })
    }
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ResponseLimits {
    pub invocation: crate::commands::InvocationLimits,
    pub resolution: ResolutionLimits,
    pub choice_preparation_id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub operations: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub bytes: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub receipts: u64,
}
#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ResolutionLimits {
    pub depends: usize,
    pub reason: usize,
}
impl ResponseLimits {
    pub(crate) fn valid(&self) -> bool {
        self.operations > 0
            && is_safe_record_id(&self.choice_preparation_id)
            && self.bytes > 0
            && self.receipts > 0
            && self.invocation.offset.is_finite()
            && self.invocation.offset > 0.0
    }
}
impl HeapBytes for ResponseLimits {
    fn heap_bytes(&self) -> Option<usize> {
        self.choice_preparation_id.heap_bytes()
    }
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ResponseReceipt {
    pub digest: String,
    #[serde(serialize_with = "crate::encoding::serialize_js_map")]
    pub components: IndexMap<String, Outcome>,
    pub outcome: Outcome,
}
impl HeapBytes for ResponseReceipt {
    fn heap_bytes(&self) -> Option<usize> {
        heap_sum([
            self.digest.heap_bytes()?,
            self.components.heap_bytes()?,
            self.outcome.heap_bytes()?,
        ])
    }
}
