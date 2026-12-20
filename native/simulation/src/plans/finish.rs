//! Complete only a genuinely running frontier step after the common activity
//! result and resource-release boundary. No account is recreated from a pointer.
use super::*;
use crate::execution::{CoreMutation, ExecutionError};
use crate::host::retained_size::HeapBytes;
use crate::text::TextRef;

pub(crate) fn finish_plan_action(
    core: &mut CoreMutation<'_>,
    actor: &str,
    action: &str,
    result: Outcome,
    mut evidence: Option<ResultEvidence>,
) -> Result<(), ExecutionError> {
    let Some(plan) = core
        .state
        .physical
        .entities
        .get(actor)
        .and_then(|e| e.actor.as_ref())
        .and_then(|a| a.agency.plan.as_ref())
    else {
        return Ok(());
    };
    let Some(index) = plan.steps.iter().position(|step| {
        step.status == StepStatus::Running && step.action_id.as_deref() == Some(action)
    }) else {
        return Ok(());
    };
    let technical = result.code == crate::commands::NAVIGATION_TECHNICAL;
    let activity_step = plan.steps[index].activity_key.is_some();
    let activity = plan.activity.is_some();
    // A realized selection child must have its own just-completed occurrence.
    // The current child is resident; older children remain represented by the
    // plan's original IDs and can be hydrated during discovery.
    let intact_child = plan.intact_selection && result.ok && core
        .state
        .activity
        .collections
        .get(actor)
        .and_then(|owner| owner.records.get(&plan.steps[index].id))
        .is_some_and(|record| {
            let entry = &record.occurrence;
            entry.parent_id.as_deref() == Some(plan.id.as_str())
                && entry.status == crate::activity::ActivityStatus::Completed
                && entry.outcome.as_ref().is_some_and(|outcome| outcome.ok)
        });
    super::activity::require_supported_activity(plan)?;
    if technical {
        // Keep the typed step outcome for recovery without writing an action
        // report, a primitive failure or the actor's last gameplay evidence.
        evidence = None;
    } else if evidence.is_none()
        && core
            .state
            .activity
            .occurrence_for(actor, action)
            .map_err(ExecutionError::Activity)?
            .is_none()
    {
        let installed = core.state.installed.clone();
        let rules = &installed.ordinary_actions.value().plan;
        let command = &core
            .state
            .physical
            .entities
            .get(actor)
            .and_then(|e| e.actor.as_ref())
            .and_then(|a| a.agency.plan.as_ref())
            .ok_or(ExecutionError::Invariant)?
            .steps[index]
            .command;
        let purpose = command
            .envelope()
            .purpose
            .as_ref()
            .map(TextRef::Text)
            .unwrap_or(TextRef::Unicode(command.kind()));
        let fields = [
            ("purpose", purpose),
            (
                "status",
                TextRef::Unicode(if result.ok {
                    &rules.completed_result
                } else {
                    &rules.refused_result
                }),
            ),
            ("message", TextRef::Text(&result.message)),
            ("code", TextRef::Unicode(&result.code)),
        ];
        let budget = core.journal.byte_budget().clone();
        let _guard = budget.reserve(
            rules
                .text_bound(&rules.fallback_result_summary, &fields)
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let summary = rules.text(&rules.fallback_result_summary, &fields);
        evidence = super::memory::append_report(core, actor, summary, rules.result_importance)?;
    }
    let growth = evidence
        .heap_bytes()
        .and_then(|bytes| bytes.checked_mul(2))
        .and_then(|bytes| bytes.checked_add(result.heap_bytes()?))
        .and_then(|bytes| {
            bytes.checked_add(if !technical && activity && !activity_step && !result.ok {
                result.message.heap_bytes()?
            } else {
                0
            })
        })
        .ok_or(ExecutionError::Capacity)?;
    core.physical().reserve_plan_growth(growth)?;
    if !technical && activity_step {
        super::activity::record_single_result(core, actor, index, &result)?;
    }
    {
        let mut physical = core.physical();
        let plan = physical
            .plan_mut(actor)?
            .as_mut()
            .ok_or(ExecutionError::Invariant)?;
        let ok = result.ok;
        plan.intact_selection = intact_child;
        let step = plan.steps.get_mut(index).ok_or(ExecutionError::Invariant)?;
        let retired_step = step.reasons.as_ref().is_some_and(|reasons| !reasons.has_basis());
        step.result_evidence = evidence.clone();
        // An ordinary queued prefix may fail after an activity was attached.
        // It blocks that activity without creating a primitive output entry.
        if !technical
            && !ok
            && !activity_step
            && let Some(execution) = &mut plan.activity
        {
            execution.reason = Some(result.message.clone());
        }
        step.outcome = Some(result);
        step.status = if ok {
            StepStatus::Completed
        } else if retired_step {
            // The actual failure remains in outcome. Losing the last reason
            // retires another attempt and leaves independent work available.
            StepStatus::Cancelled
        } else {
            StepStatus::Blocked
        };
        plan.status = if super::goals::retire_reasonless_invocation(plan) {
            PlanStatus::Cancelled
        } else if !ok && !retired_step {
            PlanStatus::Blocked
        } else if plan
            .activity
            .as_ref()
            .is_none_or(|execution| execution.pending.is_empty())
            && plan
                .steps
                .iter()
                .all(|step| matches!(step.status, StepStatus::Completed | StepStatus::Cancelled))
        {
            PlanStatus::Completed
        } else {
            PlanStatus::Active
        };
        plan.revision = plan
            .revision
            .checked_add(1)
            .filter(|n| *n <= crate::identity::MAX_SAFE_INTEGER)
            .ok_or(ExecutionError::Invariant)?;
    }
    super::selection::record_closed_selection(core, actor)?;
    if !technical {
        core.physical().set_result_evidence(actor, evidence)?;
    }
    core.physical().advance_agency_revision(actor)
}
