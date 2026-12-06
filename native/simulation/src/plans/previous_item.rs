//! Bind an exact item from a real earlier plan result to an ordinary command.
//! While queued, the item field refers to a step and has no execution authority.

use super::{ActorPlan, PlanStep, StepStatus};
use crate::commands::{CommandEnvelope, NativeCommand};
use crate::execution::{EquipmentRequest, ExecutionError};
use crate::host::retained_size::HeapBytes;
use crate::host::{ByteBudget, ByteReservation};
use serde::Serialize;

pub(crate) fn can_supply(command: &NativeCommand) -> bool {
    matches!(
        command,
        NativeCommand::Craft { .. } | NativeCommand::Cook { .. } | NativeCommand::Gather { .. }
    )
}

pub(crate) fn template(command: &NativeCommand, from: &str) -> bool {
    match command {
        NativeCommand::Eat { item_id, .. }
        | NativeCommand::Equipment {
            item_id,
            request: EquipmentRequest::Equip,
            ..
        } => item_id == from && crate::values::is_safe_record_id(from),
        _ => false,
    }
}

pub(crate) fn bind(
    kind: &str,
    id: &str,
    actor: &str,
    item: &str,
    budget: &ByteBudget,
) -> Result<(NativeCommand, ByteReservation), ExecutionError> {
    #[derive(Serialize)]
    #[serde(rename_all = "camelCase")]
    struct Input<'a> {
        id: &'a str,
        actor_id: &'a str,
        #[serde(rename = "type")]
        kind: &'a str,
        item_id: &'a str,
    }
    let mut storage = budget.reserve(
        512 + 4 * (id.len() + actor.len() + item.len()) + std::mem::size_of::<NativeCommand>(),
    )?;
    let input = Input {
        id,
        actor_id: actor,
        kind,
        item_id: item,
    };
    let envelope = CommandEnvelope::offered(id, actor, None, &input, 4)
        .map_err(|_| ExecutionError::Invariant)?;
    let item_id = item.to_owned();
    let command = match kind {
        "eat" => NativeCommand::Eat { envelope, item_id },
        "equip" => NativeCommand::Equipment {
            envelope,
            item_id,
            request: EquipmentRequest::Equip,
        },
        _ => return Err(ExecutionError::Invariant),
    };
    storage.resize(command.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
    Ok((command, storage))
}

pub(super) fn select<'a>(
    plan: &'a ActorPlan,
    step: &PlanStep,
    from: &str,
) -> Option<&'a crate::commands::ActivityOutput> {
    let earlier = plan
        .steps
        .iter()
        .take_while(|prior| prior.id != step.id)
        .find(|prior| {
            prior.id == from && prior.status == StepStatus::Completed && can_supply(&prior.command)
        })?;
    let [item] = earlier
        .outcome
        .as_ref()
        .filter(|outcome| outcome.ok)?
        .outputs
        .as_deref()?
    else {
        return None;
    };
    (item.quantity > 0 && crate::values::is_safe_record_id(&item.item_id)).then_some(item)
}
