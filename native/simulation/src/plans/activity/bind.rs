//! The one selected invocation binds through the existing command codec.
//! This constructs transport, not a second physical or permission executor.
use super::ActivityExecution;
use super::frontier::SingleArgument;
use crate::activity::LearnedLeaf;
use crate::commands::{NativeCommand, PurposeBinding};
use crate::execution::ExecutionError;
use crate::host::{ByteBudget, ByteReservation};
use crate::simulation::SimulationState;
use crate::text::JsText;
use serde::Serialize;

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct BoundInvoke<'a> {
    id: &'a str,
    actor_id: &'a str,
    #[serde(rename = "type")]
    family: &'a str,
    purpose: &'a JsText,
    #[serde(skip_serializing_if = "Option::is_none")]
    chosen_purpose: Option<&'a PurposeBinding>,
    #[serde(skip_serializing_if = "Option::is_none")]
    human_initiated: Option<bool>,
    #[serde(flatten)]
    argument: SingleArgument<'a>,
}

pub(crate) fn bind_pending_invoke(
    execution: &ActivityExecution,
    actor: &str,
    id: &str,
    state: &SimulationState,
    budget: &ByteBudget,
) -> Result<(NativeCommand, ByteReservation), ExecutionError> {
    if execution.selected_sequence() {
        return crate::worlds::base_request_forms::work::bind(execution,state,actor,id,budget)?.ok_or(ExecutionError::UnsupportedFamily);
    }
    let world=&state.installed;
    if execution.method_id.is_some() {
        let leaf = execution
            .pending_learned(world)?
            .ok_or(ExecutionError::UnsupportedFamily)?;
        return match leaf {
            LearnedLeaf::Speech(speech) => NativeCommand::learned_speech(id, actor, speech, budget),
            LearnedLeaf::Prepare(step) => step.bind(id, actor, &execution.bindings, budget),
            LearnedLeaf::Consume(step) => NativeCommand::learned_consumption(
                id, actor, step.purpose,
                step.product(&execution.outputs).ok_or(ExecutionError::InvalidCheckpoint)?,
                budget,
            ),
        };
    }
    let invocation = execution.single_invoke()?;
    let argument = invocation.argument(world)?;
    let command = BoundInvoke {
        id,
        actor_id: actor,
        family: invocation.family,
        purpose: invocation.name,
        chosen_purpose: execution
            .request
            .as_ref()
            .and_then(|r| r.chosen_purpose.as_ref()),
        human_initiated: execution.human_initiated,
        argument,
    };
    // Source bindActivityCommand creates these exact fields in this order.
    // Decode only the new finite command, never the saved activity AST again.
    let bytes =
        crate::encoding::json_record_len(&command).map_err(|_| ExecutionError::Invariant)?;
    let mut storage = budget.reserve(bytes.checked_mul(2).ok_or(ExecutionError::Capacity)?)?;
    let encoded = crate::encoding::json_record(&command).map_err(|_| ExecutionError::Invariant)?;
    let parsing = crate::experience::encoded_body_bound(&encoded)
        .map_err(|_| ExecutionError::Capacity)?
        .checked_add(
            encoded
                .len()
                .checked_mul(8)
                .ok_or(ExecutionError::Capacity)?,
        )
        .ok_or(ExecutionError::Capacity)?;
    storage.resize(
        storage
            .bytes()
            .checked_add(parsing)
            .ok_or(ExecutionError::Capacity)?,
    )?;
    let command: NativeCommand =
        serde_json::from_str(&encoded).map_err(|_| ExecutionError::UnsupportedFamily)?;
    if !argument.matches(&command) {
        return Err(ExecutionError::UnsupportedFamily);
    }
    drop(encoded);
    storage.resize(
        crate::host::retained_size::HeapBytes::heap_bytes(&command)
            .ok_or(ExecutionError::Capacity)?,
    )?;
    Ok((command, storage))
}
