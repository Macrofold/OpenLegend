//! An intact completed queue supplies exact membership for selected-span
//! learning. The bounded history reader still has to obtain and admit every
//! member; an unavailable or excluded member cannot shrink the selection.
use super::*;
use crate::execution::{CoreMutation, ExecutionError};
use std::mem::size_of;

pub(super) fn not_intact(value: &bool) -> bool {
    !*value
}

pub(super) fn record_closed_selection(
    core: &mut CoreMutation<'_>,
    actor: &str,
) -> Result<(), ExecutionError> {
    let Some(plan) = core
        .state
        .physical
        .entities
        .get(actor)
        .and_then(|entity| entity.actor.as_ref())
        .and_then(|actor| actor.agency.plan.as_ref())
        .filter(|plan| plan.intact_selection && plan.status == PlanStatus::Completed)
    else {
        return Ok(());
    };
    let budget = core.journal.byte_budget().clone();
    record_selection(
        &mut core.state.activity,
        &mut core.journal.activity,
        &budget,
        actor,
        plan,
    )?;
    core.physical()
        .plan_mut(actor)?
        .as_mut()
        .ok_or(ExecutionError::Invariant)?
        .intact_selection = false;
    Ok(())
}

fn record_selection(
    state: &mut crate::activity::ActivityState,
    journal: &mut crate::activity::ActivityJournal,
    budget: &crate::host::ByteBudget,
    actor: &str,
    plan: &ActorPlan,
) -> Result<(), ExecutionError> {
    if plan
        .steps
        .iter()
        .any(|step| step.status != StepStatus::Completed)
    {
        return Ok(());
    }
    let count = plan
        .activity
        .as_ref()
        .map_or(plan.steps.len() as u64, |execution| execution.serial);
    if count < 2 || count >= state.limits.nodes {
        // The realized sequence plus its root cannot fit the existing method
        // node allowance. Its ordinary action history remains available.
        return Ok(());
    }
    let count = usize::try_from(count).map_err(|_| ExecutionError::Capacity)?;
    let id_bytes = if let Some(execution) = &plan.activity {
        if !execution.pending.is_empty()
            || execution.lost_all_reasons()
            || execution.control.is_some()
            || execution
                .cancelled_keys
                .as_ref()
                .is_some_and(|keys| !keys.is_empty())
            || execution.reason.is_some()
            || plan.steps.iter().any(|step| step.activity_key.is_none())
        {
            return Ok(());
        }
        // Invocation serials survive frontiers that archive older steps. Each
        // issued child has the same canonical ID used by the occurrence owner.
        count.checked_mul(2 * (plan.id.len() + ":step:".len() + 20))
    } else {
        plan.steps
            .iter()
            .try_fold(0usize, |bytes, step| bytes.checked_add(step.id.len()))
    }
    .ok_or(ExecutionError::Capacity)?;
    let storage = budget.reserve(
        id_bytes
            .checked_add(count * size_of::<String>())
            .ok_or(ExecutionError::Capacity)?,
    )?;
    let mut ids = Vec::with_capacity(count);
    if plan.activity.is_some() {
        for serial in 1..=count {
            ids.push(format!("{}:step:{serial}", plan.id));
        }
    } else {
        ids.extend(plan.steps.iter().map(|step| step.id.clone()));
    }
    journal
        .record_selected_span(state, actor, &plan.id, ids, storage)
        .map_err(ExecutionError::Activity)
}
