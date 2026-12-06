//! One description of which prepared work depends on a personal goal.
use super::{GoalChange, GoalOperation, PlanStep, StepReasons, StepStatus};
use crate::execution::ExecutionError;
use crate::host::{ByteBudget, ByteReservation};
use crate::state::{ActorState, GoalRead};
use serde::Serialize;

impl GoalChange {
    pub fn requires_impact(&self) -> bool {
        matches!(
            self.operation,
            GoalOperation::Pause | GoalOperation::Complete | GoalOperation::Abandon
        )
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct GoalImpact<'a> {
    pub reference: String,
    steps: Vec<GoalImpactStep<'a>>,
    #[serde(skip)]
    _storage: ByteReservation,
}

#[derive(Serialize)]
struct GoalImpactStep<'a> {
    id: &'a str,
    position: usize,
    suspended: bool,
    family: &'static str,
    state: &'static str,
}

/// True when removing these purposes leaves an otherwise runnable step
/// with no remaining purpose. The preview and the writer use this rule.
pub(super) fn retires_step(step: &PlanStep, removes: &impl Fn(&str) -> bool) -> bool {
    matches!(step.status, StepStatus::Queued | StepStatus::Blocked)
        && step
            .reasons
            .as_ref()
            .is_some_and(|reasons| retires_reasons(reasons, removes))
}

fn retires_reasons(reasons: &StepReasons, removes: &impl Fn(&str) -> bool) -> bool {
    !reasons.independent
        && !reasons.goal_ids.is_empty()
        && reasons.goal_ids.iter().all(|id| removes(id))
}

pub(crate) fn goal_impact<'a>(
    actor_id: &str,
    timeline: &str,
    actor: &'a ActorState,
    goals: GoalRead<'_>,
    change: &GoalChange,
    budget: &ByteBudget,
) -> Result<Option<GoalImpact<'a>>, ExecutionError> {
    let Some(goal) = change
        .goal_id
        .as_ref()
        .and_then(crate::text::JsText::as_unicode)
        .and_then(|id| goals.get(id))
        .filter(|goal| Some(goal.revision) == change.expected_revision)
    else {
        return Ok(None);
    };
    if !change.requires_impact() {
        return Ok(None);
    }
    let removes = |id: &str| id == goal.id;
    let ending = !matches!(change.operation, GoalOperation::Pause);
    let remaining = |reasons: &StepReasons| {
        reasons.independent
            || reasons.goal_ids.iter().any(|id| {
                !removes(id) && goals.get(id).is_some_and(|value| value.status == "active")
            })
    };
    let mut storage = budget.reserve(512)?;
    let mut steps = Vec::new();
    let mut affected_plans = [None, None];
    for (suspended, plan) in [
        (false, actor.agency.plan.as_ref()),
        (true, actor.agency.suspended_plan()),
    ] {
        let Some(plan) = plan else { continue };
        for (index, step) in plan.steps.iter().enumerate() {
            let Some(reasons) = step
                .reasons
                .as_ref()
                .filter(|reasons| reasons.goal_ids.iter().any(|id| removes(id)))
            else {
                continue;
            };
            let state = match step.status {
                StepStatus::Running => "already-running",
                StepStatus::Queued | StepStatus::Blocked
                    if ending && retires_step(step, &removes) =>
                {
                    "will-stop"
                }
                StepStatus::Queued | StepStatus::Blocked if remaining(reasons) => "will-continue",
                StepStatus::Queued | StepStatus::Blocked => "will-wait",
                StepStatus::Completed | StepStatus::Cancelled => continue,
            };
            affected_plans[usize::from(suspended)] = Some(plan.id.as_str());
            storage.resize(
                storage
                    .bytes()
                    .checked_add(2 * std::mem::size_of::<GoalImpactStep>())
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            steps.push(GoalImpactStep {
                id: &step.id,
                position: index + 1,
                suspended,
                family: step.command.kind(),
                state,
            });
        }
        if let Some(reasons) = plan
            .activity
            .as_ref()
            .filter(|activity| !activity.pending.is_empty())
            .and_then(|activity| activity.reasons.as_ref())
            .filter(|reasons| reasons.goal_ids.iter().any(|id| removes(id)))
        {
            let state = if ending && retires_reasons(reasons, &removes) {
                "will-stop"
            } else if remaining(reasons) {
                "will-continue"
            } else {
                "will-wait"
            };
            affected_plans[usize::from(suspended)] = Some(plan.id.as_str());
            storage.resize(
                storage
                    .bytes()
                    .checked_add(2 * std::mem::size_of::<GoalImpactStep>())
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            steps.push(GoalImpactStep {
                id: &plan.id,
                position: plan.steps.len() + 1,
                suspended,
                family: "activity",
                state,
            });
        }
    }
    let reference = crate::encoding::json_record_digest(&(
        timeline,
        actor_id,
        actor.physical_life,
        &goal.id,
        goal.revision,
        change.operation,
        affected_plans,
        &steps,
    ))
    .map_err(|_| ExecutionError::Invariant)?;
    Ok(Some(GoalImpact {
        reference,
        steps,
        _storage: storage,
    }))
}
