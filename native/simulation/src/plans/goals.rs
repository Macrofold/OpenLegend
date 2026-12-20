//! One actor's private intentions. Declaring completion changes that intention;
//! it does not manufacture a physical achievement, memory or world occurrence.
use super::*;
use crate::execution::{CoreMutation, ExecutionError, PhysicalMutation};
use crate::host::{ByteBudget, ByteReservation};
use crate::state::{FundedGoal, FundedGoals, Goal, GoalSupport};
use crate::text::JsText;
use crate::values::{is_safe_record_id, is_safe_record_text};
use std::mem::size_of;

#[derive(Clone, Copy, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum GoalOperation {
    Create,
    Revise,
    Pause,
    Resume,
    Complete,
    Abandon,
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GoalChange {
    pub operation: GoalOperation,
    #[serde(deserialize_with = "deserialize_nullable")]
    pub goal_id: Option<JsText>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable_safe_integer")]
    pub expected_revision: Option<u64>,
    #[serde(deserialize_with = "deserialize_nullable")]
    pub objective: Option<JsText>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub details: Option<Option<GoalDetailsEdit>>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub parent_id: Option<Option<JsText>>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub review_after_seconds: Option<Option<f64>>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub review_every_seconds: Option<Option<f64>>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) observed_cue: Option<Option<super::goal_cues::ObservedGoalCueInput>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub basis: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) timing: Option<super::review_timing::TimingInput>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) skip_review: Option<bool>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) from_thought: Option<String>,
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GoalDetailsEdit {
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    importance: Option<Option<f64>>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    reason: Option<Option<JsText>>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    conditions: Option<Option<JsText>>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    progress: Option<Option<JsText>>,
}

crate::host::retained_size::heap_record!(GoalDetailsEdit {
    reason,
    conditions,
    progress
});
crate::host::retained_size::heap_record!(crate::state::GoalDetails {
    reason,
    conditions,
    progress
});

impl GoalDetailsEdit {
    fn apply(&self, prior: Option<&crate::state::GoalDetails>) -> crate::state::GoalDetails {
        let text = |next: &Option<Option<JsText>>, prior: Option<&JsText>| {
            next.as_ref().map_or_else(
                || prior.cloned(),
                |change| change.as_ref().map(JsText::trimmed),
            )
        };
        crate::state::GoalDetails {
            importance: self
                .importance
                .unwrap_or_else(|| prior.and_then(|details| details.importance)),
            reason: text(
                &self.reason,
                prior.and_then(|details| details.reason.as_ref()),
            ),
            conditions: text(
                &self.conditions,
                prior.and_then(|details| details.conditions.as_ref()),
            ),
            progress: text(
                &self.progress,
                prior.and_then(|details| details.progress.as_ref()),
            ),
        }
    }
}

const OBJECTIVE: u8 = 1;
const REASON: u8 = 1 << 1;
const CONDITIONS: u8 = 1 << 2;
const PROGRESS: u8 = 1 << 3;
const REVIEW_TIME: u8 = 1 << 4;
const OBSERVED_CUE: u8 = 1 << 5;
const OCCASION: u8 = 1 << 6;
const DEFERRED_REVIEW: u8 = 1 << 7;

fn present_parts(goal: &Goal) -> u8 {
    let details = goal.details.as_ref();
    OBJECTIVE
        | if details.is_some_and(|value| value.reason.is_some()) {
            REASON
        } else {
            0
        }
        | if details.is_some_and(|value| value.conditions.is_some()) {
            CONDITIONS
        } else {
            0
        }
        | if details.is_some_and(|value| value.progress.is_some()) {
            PROGRESS
        } else {
            0
        }
        | if goal.review_at.is_some() {
            REVIEW_TIME
        } else {
            0
        }
        | if goal.observed_cue.is_some() {
            OBSERVED_CUE
        } else {
            0
        }
        | if goal.timing.is_some() { OCCASION } else { 0 }
        | if goal.deferred_review.is_some_and(|cue| cue.at.is_some()) { DEFERRED_REVIEW } else { 0 }
}

pub(super) fn valid_goal_support(goal: &Goal) -> bool {
    let present = present_parts(goal);
    goal.support
        .iter()
        .enumerate()
        .all(|(position, dependency)| {
            dependency.parts != 0
                && dependency.parts & !present == 0
                && dependency.source.validate()
                && !goal.support[..position]
                    .iter()
                    .any(|prior| prior.source == dependency.source)
        })
}

fn patched_parts(change: &GoalChange) -> u8 {
    let details = change.details.as_ref().and_then(Option::as_ref);
    (if change.objective.is_some() {
        OBJECTIVE
    } else {
        0
    }) | if details.is_some_and(|value| value.reason.is_some()) {
        REASON
    } else {
        0
    } | if details.is_some_and(|value| value.conditions.is_some()) {
        CONDITIONS
    } else {
        0
    } | if details.is_some_and(|value| value.progress.is_some()) {
        PROGRESS
    } else {
        0
    } | if change.review_after_seconds.is_some() {
        REVIEW_TIME
    } else {
        0
    } | if change.observed_cue.is_some() {
        OBSERVED_CUE
    } else {
        0
    }
}

fn record_support(
    goal: &mut Goal,
    patched: u8,
    supported: Option<&[crate::experience::PersonalSourceRef]>,
) -> Result<(), ExecutionError> {
    let present = present_parts(goal);
    for prior in &mut goal.support {
        prior.parts &= present;
    }
    goal.support.retain(|prior| prior.parts != 0);
    let parts = patched & present;
    if parts == 0 {
        return Ok(());
    }
    if let Some(supported) = supported {
        goal.support
            .try_reserve_exact(supported.len())
            .map_err(|_| ExecutionError::Capacity)?;
        for source in supported {
            if let Some(prior) = goal
                .support
                .iter_mut()
                .find(|prior| prior.source == *source)
            {
                prior.parts |= parts;
            } else {
                goal.support.push(GoalSupport {
                    source: source.clone(),
                    parts,
                });
            }
        }
    }
    Ok(())
}

fn remove_unsupported_parts(goal: &mut Goal, parts: u8, now: f64) {
    if let Some(details) = &mut goal.details {
        if parts & REASON != 0 {
            details.reason = None;
        }
        if parts & CONDITIONS != 0 {
            details.conditions = None;
        }
        if parts & PROGRESS != 0 {
            details.progress = None;
        }
        if *details == crate::state::GoalDetails::default() {
            goal.details = None;
        }
    }
    if parts & REVIEW_TIME != 0 {
        goal.review_at = None;
        goal.review_every_seconds = None;
        goal.review_while_paused = false;
    }
    if parts & OBSERVED_CUE != 0 {
        goal.observed_cue = None;
    }
    if parts & OCCASION != 0 {
        goal.timing = None;
        if goal.review_at.is_none() {
            goal.review_every_seconds = None;
        }
    }
    if goal.review_every_seconds.is_none() {
        goal.deferred_review = None;
    } else if parts & DEFERRED_REVIEW != 0 && let Some(mut deferred) = goal.deferred_review {
        if let Some(at) = deferred.at.filter(|at| *at <= now)
            && let Some(previous) = goal.latest_series_occurrence(at)
        {
            deferred.replaces_at = previous;
        }
        deferred.at = None;
        goal.deferred_review = Some(deferred);
    }
    let present = present_parts(goal);
    for prior in &mut goal.support {
        prior.parts &= !parts & present;
    }
    goal.support.retain(|prior| prior.parts != 0);
}

fn terminal(goal: &Goal) -> bool {
    matches!(goal.status.as_str(), "completed" | "abandoned")
}

/// Retire the alternatives for one explicitly chosen step. Keep chosen
/// recurrence and all goal wording. Ordinary physical work remains the
/// plan's responsibility, including interruptions and results.
pub(crate) fn settle_goal_review(
    core: &mut CoreMutation<'_>, actor: &str, id: &str, revision: u64, budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let Some(goals) = core.state.physical.entities.goal_reader(actor) else { return Ok(()); };
    let Some(at) = goals.position(id) else { return Ok(()); };
    let Some(goal) = goals.get(id).filter(|goal| goal.revision == revision && goal.status == "active")
    else { return Ok(()); };
    let remove_fallback = goal.fallback_review().is_some();
    let remove_one_time = goal.review_every_seconds.is_none() && goal.review_at.is_some();
    let remove_observed = goal.observed_cue.as_ref().is_some_and(|cue| !cue.repeats());
    if !(remove_fallback || remove_one_time || remove_observed) {
        return Ok(());
    }
    if goal.revision == crate::identity::MAX_SAFE_INTEGER
        || core.state.physical.entities.get(actor).and_then(|entity| entity.actor.as_ref())
            .is_none_or(|person| person.agency.revision == crate::identity::MAX_SAFE_INTEGER)
    {
        return Ok(());
    }
    let storage = budget.reserve(goal.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
    let mut after = goal.clone();
    if remove_fallback && let Some(timing) = after.timing.as_mut() { timing.default_at = None; }
    if remove_one_time { after.review_at = None; }
    if remove_observed { after.observed_cue = None; }
    let present = present_parts(&after);
    for support in &mut after.support { support.parts &= present; }
    after.support.retain(|support| support.parts != 0);
    after.revision += 1;
    let funded = FundedGoal::new(after, storage, budget)?;
    let mut mutation = core.physical();
    mutation.change_funded_goal(actor, at, funded, budget)?;
    mutation.advance_agency_revision(actor)?;
    Ok(())
}
fn outcome(ok: bool, message: &'static str) -> Outcome {
    Outcome {
        spent: None,
        outputs: None,
        ok,
        code: if ok { "goal-updated" } else { "invalid-goal" }.into(),
        message: message.into(),
        recipe_id: None,
        item_id: None,
        entity_id: None,
        goal_id: None,
        plan_id: None,
        action_id: None,
    }
}
pub(crate) struct ChangedGoal {
    pub outcome: Outcome,
    _reservation: ByteReservation,
}
impl ChangedGoal {
    pub(crate) fn into_parts(self) -> (Outcome, ByteReservation) {
        (self.outcome, self._reservation)
    }
}
fn result(
    ok: bool,
    message: &'static str,
    goal_id: Option<&str>,
    budget: &ByteBudget,
) -> Result<ChangedGoal, ExecutionError> {
    let mut reservation = budget.reserve(
        message
            .len()
            .checked_add(32)
            .and_then(|n| n.checked_add(goal_id.map_or(0, str::len)))
            .ok_or(ExecutionError::Capacity)?,
    )?;
    let mut value = outcome(ok, message);
    value.goal_id = goal_id.map(str::to_owned);
    reservation.resize(value.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
    Ok(ChangedGoal {
        outcome: value,
        _reservation: reservation,
    })
}
fn plan_uses_removed_goal(plan: &ActorPlan, removed: &impl Fn(&str) -> bool) -> bool {
    let matches = |reasons: &StepReasons| reasons.goal_ids.iter().any(|goal| removed(goal));
    plan.activity
        .as_ref()
        .and_then(|activity| activity.reasons.as_ref())
        .is_some_and(matches)
        || plan
            .steps
            .iter()
            .any(|step| step.reasons.as_ref().is_some_and(matches))
}

fn drop_plan_reasons(
    plan: &mut ActorPlan,
    removed: &impl Fn(&str) -> bool,
    cancelled: &crate::worlds::InstalledActionMessage,
) {
    plan.intact_selection = false;
    for step in &mut plan.steps {
        let retired = super::goal_impact::retires_step(step, removed);
        if let Some(reasons) = &mut step.reasons {
            reasons.goal_ids.retain(|goal| !removed(goal));
            if retired {
                step.status = StepStatus::Cancelled;
                step.watch = None;
                if step.outcome.is_none() {
                    step.outcome = Some(cancelled.outcome(false));
                }
            }
        }
    }
    if let Some(reasons) = plan
        .activity
        .as_mut()
        .and_then(|activity| activity.reasons.as_mut())
    {
        reasons.goal_ids.retain(|goal| !removed(goal));
    }
    if retire_reasonless_invocation(plan) {
        plan.status = PlanStatus::Cancelled;
        plan.revision += 1;
        return;
    }
    if !matches!(plan.status, PlanStatus::Completed | PlanStatus::Cancelled)
        && plan.activity.is_none()
        && plan
            .steps
            .iter()
            .all(|step| matches!(step.status, StepStatus::Completed | StepStatus::Cancelled))
    {
        plan.status = PlanStatus::Cancelled;
    } else if plan.status == PlanStatus::Blocked
        && !plan
            .steps
            .iter()
            .any(|step| step.status == StepStatus::Blocked)
    {
        plan.status = PlanStatus::Active;
    }
    plan.revision += 1;
}

/// Finish a running leaf through its ordinary result owner. Once its last
/// reason ends, no subsequent leaf can regenerate from the invocation.
pub(crate) fn retire_reasonless_invocation(plan: &mut ActorPlan) -> bool {
    let Some(execution) = &mut plan.activity else {
        return false;
    };
    if !execution.lost_all_reasons()
        || plan
            .steps
            .iter()
            .any(|step| step.activity_key.is_some() && step.status == StepStatus::Running)
    {
        return false;
    }
    // Retain the invocation and any issued leaves for restoration and result
    // history. Only its unissued suffix ends. Separately appended work keeps
    // its own reasons and dispatches through the ordinary queue.
    execution.pending.clear();
    plan.intact_selection = false;
    plan.steps
        .iter()
        .all(|step| matches!(step.status, StepStatus::Completed | StepStatus::Cancelled))
}

fn retirement_bytes(
    actor: &crate::state::ActorState,
    active: bool,
    suspended: bool,
    cancelled: &crate::worlds::InstalledActionMessage,
) -> Result<usize, ExecutionError> {
    let count = actor
        .agency
        .plan
        .as_ref()
        .filter(|_| active)
        .map_or(0, |plan| plan.steps.len())
        + actor
            .agency
            .suspended_plan()
            .filter(|_| suspended)
            .map_or(0, |plan| plan.steps.len());
    let per_step = cancelled
        .code
        .len()
        .checked_add(cancelled.message.len().saturating_mul(8))
        .ok_or(ExecutionError::Capacity)?;
    count.checked_mul(per_step).ok_or(ExecutionError::Capacity)
}

fn retire_plan_reasons(
    writer: &mut PhysicalMutation<'_>,
    actor: &str,
    active: bool,
    suspended: bool,
    removed: &impl Fn(&str) -> bool,
    cancelled: &crate::worlds::InstalledActionMessage,
    bytes: usize,
) -> Result<(), ExecutionError> {
    if !active && !suspended {
        return Ok(());
    }
    writer.reserve_plan_growth(bytes)?;
    if active {
        let plan = writer
            .plan_mut(actor)?
            .as_mut()
            .ok_or(ExecutionError::Invariant)?;
        drop_plan_reasons(plan, removed, cancelled);
    }
    if suspended {
        let slot = writer
            .suspended_plan_mut(actor)?
            .as_mut()
            .ok_or(ExecutionError::Invariant)?;
        let plan = slot.as_mut().ok_or(ExecutionError::Invariant)?;
        drop_plan_reasons(plan, removed, cancelled);
        if plan.status == PlanStatus::Cancelled {
            *slot = None;
        }
    }
    writer.advance_plan_generation(actor)
}

pub(crate) fn change_goal(
    core: &mut CoreMutation<'_>,
    actor_id: &str,
    change: &GoalChange,
    id: &str,
    author: &str,
    budget: &ByteBudget,
) -> Result<ChangedGoal, ExecutionError> {
    change_with_support(
        core,
        actor_id,
        change,
        id,
        author,
        GoalGrounding::default(),
        budget,
    )
}

/// Autonomous delays use the time shown to the actor. Player and creator
/// edits take effect relative to their accepted native time.
#[derive(Default)]
pub(crate) struct GoalGrounding<'a> {
    pub sources: Option<&'a [crate::experience::PersonalSourceRef]>,
    pub considered_at: Option<f64>,
    pub reviewed_at: Option<f64>,
    pub cue_unavailable: bool,
    pub condition_origin: Option<&'a super::ConditionCueOrigin>,
    pub timing_offer: Option<((f64, f64), &'a [crate::experience::PersonalSourceRef])>,
    pub walking_lead: Option<super::review_timing::WalkLead>,
    pub promotion: Option<(&'a str, Option<f64>, bool)>,
}

pub(crate) fn change_with_support(
    core: &mut CoreMutation<'_>,
    actor_id: &str,
    change: &GoalChange,
    id: &str,
    author: &str,
    grounding: GoalGrounding<'_>,
    budget: &ByteBudget,
) -> Result<ChangedGoal, ExecutionError> {
    let supported = grounding.sources;
    let reject = |message| result(false, message, None, budget);
    if change.basis.is_some() && supported.is_none() {
        return reject("The original evidence for this intention is unavailable.");
    }
    if supported.is_some()
        && !matches!(
            change.operation,
            GoalOperation::Create | GoalOperation::Revise
        )
    {
        return reject("Choose supporting evidence when setting the goal's purpose.");
    }
    let actor = core
        .state
        .physical
        .entities
        .get(actor_id)
        .and_then(|entity| entity.actor.as_ref())
        .ok_or(ExecutionError::MissingActor)?;
    let goals = core
        .state
        .physical
        .entities
        .goal_reader(actor_id)
        .ok_or(ExecutionError::MissingActor)?;
    let create = matches!(change.operation, GoalOperation::Create);
    let promotion = if let Some(id) = change.from_thought.as_deref() {
        let Some((revision, considered_timer, considered_observation)) = grounding.promotion
        else { return reject("The private thought selected for this intention is unavailable."); };
        let Some(cue) = create.then(|| super::thought_reviews::by_memory_id(&actor.thought_reviews, id)).flatten()
            .filter(|cue| cue.source_revision == revision
                && super::thought_reviews::eligible(core.state, actor_id, cue))
        else { return reject("The private thought selected for this intention is unavailable."); };
        Some((cue, considered_timer, considered_observation))
    } else {
        None
    };
    let parent_ref = change.parent_id.as_ref().and_then(Option::as_ref);
    if !is_safe_record_id(id)
        || change
            .goal_id
            .as_ref()
            .is_some_and(|id| !is_safe_record_text(id))
        || parent_ref.is_some_and(|id| !is_safe_record_text(id))
    {
        return reject("Invalid goal mutation identity or reference.");
    }
    let bound_id = change.goal_id.as_ref().and_then(JsText::as_unicode);
    let goal = bound_id.and_then(|id| goals.get(id));
    // A new goal gets a fresh ID. Only changes to an existing goal compare its revision.
    if if create {
        change.goal_id.is_some()
    } else {
        goal.is_none_or(|goal| Some(goal.revision) != change.expected_revision)
    } {
        return reject("Goal identity or revision changed. Refresh this actor’s intentions.");
    }
    let may_set_review = matches!(
        change.operation,
        GoalOperation::Create | GoalOperation::Revise | GoalOperation::Resume
    );
    let pausing = matches!(change.operation, GoalOperation::Pause);
    let may_set_time = may_set_review || pausing;
    let autonomous = grounding.considered_at.is_some();
    let skip_review = autonomous && change.skip_review == Some(true) && may_set_review;
    let review_input = if skip_review { Some(None) } else { change
        .review_after_seconds
        .filter(|input| (!autonomous && may_set_review) || input.is_some()) };
    let cadence = change.review_every_seconds.filter(|input| !skip_review && (
        input.is_some()
            || !autonomous && (may_set_time && review_input.is_some()
            || may_set_review && goal.is_some_and(|goal| goal.review_every_seconds.is_some()))
    ));
    let observed_input = if skip_review { Some(&None) } else { change
        .observed_cue
        .as_ref()
        .filter(|input| (!autonomous && may_set_review) || input.is_some()) };
    let timing_input = change.timing.as_ref().filter(|_| may_set_review && autonomous);
    let proposed_timing = timing_input.and_then(|input| {
        super::review_timing::AdoptedTiming::resolve(
            core.state, actor_id, grounding.considered_at?, input,
            grounding.timing_offer.map(|(at, _)| at), grounding.walking_lead,
        )
    });
    let missed_timing = timing_input.is_some() && proposed_timing.is_none();
    let mut timing = proposed_timing.or_else(|| promotion.and_then(|(cue, considered, _)| {
        let mut timing = cue.supported_timing(core.state, actor_id)?;
        if let Some(considered_at) = considered {
            if cue.first_at.is_none() && cue.every_seconds.is_some() {
                timing.default_at = cue.occurrence(core.state, actor_id, considered_at).1;
            } else if timing.default_at == Some(considered_at) {
                timing.default_at = None;
            }
        }
        Some(timing)
    }));
    let deferring = !create && timing_input.is_none() && review_input.is_some_and(|input| input.is_some());
    if skip_review || deferring {
        if let Some(timing) = timing.as_mut() {
            timing.default_at = None;
        }
    }
    let requested_review = match review_input {
        Some(Some(seconds)) if seconds.is_finite() && seconds > 0.0 => {
            let now = core.state.physical.header.sim_time;
            let anchor = grounding.considered_at.unwrap_or(now);
            let at = anchor + seconds;
            if !(0.0..=now).contains(&anchor) || !at.is_finite() || at <= anchor {
                return reject("A review needs an estimable time in the future.");
            }
            Some(Some(at))
        }
        Some(Some(_)) => return reject("A review needs a positive delay in game time."),
        Some(None) => Some(None),
        None => promotion.and_then(|(cue, considered, _)| {
            let first = cue.first_at?;
            if let (Some(every), Some(considered_at)) = (cue.every_seconds, considered) {
                crate::time::review_occurrence(first, Some(every), considered_at).1
                    .map(Some)
            } else {
                (Some(first) != considered).then_some(Some(first))
            }
        }),
    };
    let deferred = if autonomous && matches!(change.operation, GoalOperation::Revise)
        && deferring && cadence.is_none()
        && goal.is_some_and(|goal| goal.status == "active" && goal.review_every_seconds.is_some())
    {
        let Some(deferred) = goal.zip(grounding.reviewed_at)
            .zip(requested_review.flatten())
            .and_then(|((goal, reviewed_at), at)| goal.defer_occurrence(reviewed_at, at))
        else { return reject("Choose a new recurrence to change its schedule."); };
        Some(deferred)
    } else {
        None
    };
    let review_at = if deferred.is_some() { None } else { requested_review };
    // Creating, moving or clearing a cadence requires choosing its first
    // review again. A derived cadence follows its adopted occasion.
    if cadence.is_some() && review_at.is_none() && timing.is_none() {
        return reject("Set the first review when changing its repetition.");
    }
    let every = cadence
        .or_else(|| goal.map(|goal| goal.review_every_seconds))
        .or_else(|| promotion.map(|(cue, _, _)| cue.every_seconds))
        .flatten();
    let first = review_at.unwrap_or_else(|| goal.and_then(|goal| goal.review_at)).or_else(|| {
        if let Some(timing) = timing {
            timing.default_at
        } else if review_at.is_none() || pausing {
            goal.and_then(Goal::adopted_review_at)
        } else {
            None
        }
    });
    if let (Some(every), Some(first)) = (every, first) {
        if !every.is_finite()
            || every <= 0.0
            || !(first + every).is_finite()
            || first + every <= first
        {
            return reject("Repeated reviews need a positive game-time interval.");
        }
    } else if cadence.is_some_and(|every| every.is_some()) {
        return reject("Set a time before repeating a review.");
    }
    if change.details.as_ref().is_some_and(Option::is_some)
        && !matches!(
            change.operation,
            GoalOperation::Create | GoalOperation::Revise
        )
    {
        return reject("Change the details when adopting or revising an intention.");
    }

    if let Some(observed) = observed_input {
        if !may_set_review || observed.as_ref().is_some_and(|cue| !cue.valid()) {
            return reject("Choose a recognized encounter or condition when editing an intention.");
        }
    }
    if let Some(goal) = goal {
        let status = goal.status.as_str();
        let eligible = match change.operation {
            GoalOperation::Revise => !terminal(goal),
            GoalOperation::Pause => status == "active" || status == "paused",
            GoalOperation::Resume => true,
            GoalOperation::Complete => status != "abandoned",
            GoalOperation::Abandon => status != "completed",
            GoalOperation::Create => false,
        };
        if !eligible {
            return reject("Reopen an ended intention before changing it.");
        }
        if (matches!(change.operation, GoalOperation::Pause) && status == "paused"
            || matches!(change.operation, GoalOperation::Resume) && status == "active"
            || matches!(change.operation, GoalOperation::Complete) && status == "completed"
            || matches!(change.operation, GoalOperation::Abandon) && status == "abandoned")
            && change.objective.is_none()
            && parent_ref.is_none()
            && review_at.is_none()
            && observed_input.is_none()
        {
            return result(
                true,
                "The intention already has that status.",
                Some(&goal.id),
                budget,
            );
        }
    }
    if !may_set_time && review_at.is_some() {
        return reject("Set a review while adopting, revising, pausing or resuming an intention.");
    }
    if matches!(
        change.operation,
        GoalOperation::Create | GoalOperation::Revise
    ) {
        if (create && change.objective.is_none())
            || change
                .objective
                .as_ref()
                .is_some_and(|text| text.trim_is_empty() || text.units_len() > 500)
        {
            return reject("An objective needs 1–500 characters.");
        }
        if let Some(parent_id) = parent_ref {
            let Some(parent) = parent_id
                .as_unicode()
                .and_then(|id| goals.get(id))
                .filter(|goal| !terminal(goal))
            else {
                return reject("Parent must be a current goal of this actor.");
            };
            let self_id = if create {
                id
            } else {
                goal.ok_or(ExecutionError::Invariant)?.id.as_str()
            };
            // The restored/current graph is acyclic. Only a path back to the
            // edited goal can introduce a new cycle.
            let mut next = Some(parent);
            while let Some(ancestor) = next {
                if ancestor.id == self_id {
                    return reject("Goals cannot contain parent cycles.");
                }
                next = ancestor.parent_id.as_deref().and_then(|id| goals.get(id));
            }
        }
    } else if change.objective.is_some() || parent_ref.is_some() {
        return reject("Status changes do not rewrite the objective or parent.");
    }
    let ending = matches!(
        change.operation,
        GoalOperation::Complete | GoalOperation::Abandon
    );
    if ending
        && goal.is_some_and(|goal| {
            goals
                .children(&goal.id)
                .any(|(_, child)| child.revision == crate::identity::MAX_SAFE_INTEGER)
        })
    {
        return reject(
            "A child intention cannot be revised. The previous intentions were retained.",
        );
    }
    let ended = goal.filter(|_| ending).map(|goal| goal.id.as_str());
    let removes = |id: &str| ended == Some(id);
    let active_affected = actor
        .agency
        .plan
        .as_ref()
        .is_some_and(|plan| plan_uses_removed_goal(plan, &removes));
    let paused_affected = actor
        .agency
        .suspended_plan()
        .is_some_and(|plan| plan_uses_removed_goal(plan, &removes));
    let installed = core.state.installed.clone();
    let cancelled = &installed.ordinary_actions.value().plan.cancelled_step;
    let plan_bytes = retirement_bytes(actor, active_affected, paused_affected, cancelled)?;
    if active_affected
        && actor
            .agency
            .plan
            .as_ref()
            .is_some_and(|plan| plan.revision == crate::identity::MAX_SAFE_INTEGER)
        || paused_affected
            && actor
                .agency
                .suspended_plan()
                .is_some_and(|plan| plan.revision == crate::identity::MAX_SAFE_INTEGER)
    {
        return reject("The affected work cannot be revised.");
    }
    if actor.agency.revision >= crate::identity::MAX_SAFE_INTEGER
        || goal.is_some_and(|goal| goal.revision >= crate::identity::MAX_SAFE_INTEGER)
    {
        return reject("Goal revisions are exhausted; the previous intentions were retained.");
    }
    if create && goals.get(id).is_some() {
        return reject("Goal identity already exists.");
    }
    let index = if create {
        actor.agency.goals.len()
    } else {
        bound_id
            .and_then(|id| goals.position(id))
            .ok_or(ExecutionError::Invariant)?
    };
    let old_heap = goal
        .map_or(Some(0), HeapBytes::heap_bytes)
        .ok_or(ExecutionError::Capacity)?;
    let timing_support = if proposed_timing.is_some() {
        grounding.timing_offer.map(|(_, sources)| sources)
    } else {
        promotion.map(|(cue, _, _)| cue.timing_sources.as_slice())
    };
    let support_bytes = supported
        .unwrap_or_default()
        .iter()
        .chain(timing_support.unwrap_or_default())
        .try_fold(0usize, |bytes, source| {
            bytes
                .checked_add(size_of::<GoalSupport>())?
                .checked_add(source.heap_bytes()?)
        })
        .ok_or(ExecutionError::Capacity)?;
    let extra = heap_sum([
        id.len().checked_mul(3).ok_or(ExecutionError::Capacity)?,
        author.len(),
        change
            .details
            .heap_bytes()
            .ok_or(ExecutionError::Capacity)?
            .checked_mul(4)
            .ok_or(ExecutionError::Capacity)?,
        change
            .objective
            .heap_bytes()
            .ok_or(ExecutionError::Capacity)?
            .checked_mul(4)
            .ok_or(ExecutionError::Capacity)?,
        change
            .parent_id
            .heap_bytes()
            .ok_or(ExecutionError::Capacity)?,
        128,
    ])
    .ok_or(ExecutionError::Capacity)?;
    let mut storage = budget.reserve(
        old_heap
            .checked_add(extra)
            .and_then(|size| size.checked_add(support_bytes))
            .ok_or(ExecutionError::Capacity)?,
    )?;
    if let Some((cue, _, _)) = promotion {
        let observed_bytes = cue.observed.heap_bytes().ok_or(ExecutionError::Capacity)?;
        storage.resize(storage.bytes().checked_add(observed_bytes).ok_or(ExecutionError::Capacity)?)?;
    }
    let observed = match observed_input {
        Some(Some(definition)) if !grounding.cue_unavailable => {
            super::goal_cues::arm_goal_cue(core.state, actor_id, definition, grounding.condition_origin, &mut storage)?
                .map(Some)
        }
        Some(None) => Some(None),
        Some(Some(_)) => None,
        None => promotion.and_then(|(cue, _, considered)| {
            cue.observed.as_ref().and_then(|cue| cue.transferred_after(considered)).map(Some)
        }),
    };
    let missed_cue = observed_input.is_some_and(Option::is_some) && observed.is_none();
    if missed_cue
        && matches!(change.operation, GoalOperation::Revise)
        && change.objective.is_none()
        && change.details.is_none()
        && change.parent_id.is_none()
        && review_at.is_none()
    {
        return reject("The chosen encounter, place or condition is unavailable.");
    }
    let result = result(
        true,
        if missed_timing {
            "Private intention updated. The intended time was unavailable."
        } else if missed_cue {
            "Private intention updated. The proposed encounter, place or condition could not be used."
        } else {
            "Private intention updated; no physical achievement is implied."
        },
        Some(if create {
            id
        } else {
            goal.ok_or(ExecutionError::Invariant)?.id.as_str()
        }),
        budget,
    )?;

    let details = change.details.as_ref().map(|change| {
        change
            .as_ref()
            .map(|details| details.apply(goal.and_then(|goal| goal.details.as_ref())))
    });
    if details
        .as_ref()
        .and_then(Option::as_ref)
        .is_some_and(|details| !details.valid())
    {
        return reject("Goal details need concise text and an importance between 0 and 10.");
    }
    let details = details
        .map(|details| details.filter(|details| *details != crate::state::GoalDetails::default()));

    let mut after = if create {
        Goal {
            id: id.into(),
            revision: 0,
            objective: change
                .objective
                .as_ref()
                .ok_or(ExecutionError::Invariant)?
                .trimmed(),
            details: details.flatten(),
            status: "active".into(),
            // A supplied reference can contain isolated UTF16 units. Only a
            // reference that matched an actual retained parent reaches a write.
            parent_id: parent_ref.and_then(JsText::as_unicode).map(str::to_owned),
            author: author.into(),
            source_id: id.into(),
            completion: None,
            review_at: review_at.flatten(),
            review_every_seconds: first.and(every),
            review_while_paused: false,
            timing,
            deferred_review: None,
            observed_cue: observed.flatten(),
            support: Vec::new(),
        }
    } else {
        let mut goal = goal.ok_or(ExecutionError::Invariant)?.clone();
        match change.operation {
            GoalOperation::Revise => {
                if let Some(objective) = change.objective.as_ref() {
                    goal.objective = objective.trimmed();
                }
                if let Some(details) = details {
                    goal.details = details;
                }
                if change.parent_id.is_some() {
                    goal.parent_id = parent_ref.and_then(JsText::as_unicode).map(str::to_owned);
                }
            }
            GoalOperation::Pause => {
                goal.status = "paused".into();
                goal.completion = None;
            }
            GoalOperation::Resume => {
                goal.status = "active".into();
                goal.completion = None;
            }
            GoalOperation::Complete => {
                goal.status = "completed".into();
                goal.completion = Some("actor-declared".into());
            }
            GoalOperation::Abandon => {
                goal.status = "abandoned".into();
                goal.completion = None;
            }
            GoalOperation::Create => return Err(ExecutionError::Invariant),
        }

        if let Some(observed) = observed {
            goal.observed_cue = observed;
        } else if deferring && goal.observed_cue.as_ref().is_some_and(|cue| !cue.repeats()) {
            goal.observed_cue = None;
        }
        if terminal(&goal) {
            goal.observed_cue = None;
            goal.review_at = None;
            goal.review_every_seconds = None;
            goal.review_while_paused = false;
            goal.parent_id = None;
            goal.timing = None;
        } else if let Some(review_at) = review_at {
            goal.review_at = review_at;
            goal.review_every_seconds = review_at.and(every);
            goal.review_while_paused = review_at.is_some() && goal.status == "paused";
        } else if matches!(change.operation, GoalOperation::Resume) && goal.review_while_paused {
            goal.review_at = None;
            goal.review_every_seconds = None;
            goal.review_while_paused = false;
        }
        if !terminal(&goal) {
            if let Some(timing) = timing {
                goal.timing = Some(timing);
            } else if skip_review || review_at.is_some() && !pausing
                || deferred.is_some() && goal.fallback_review().is_some()
            {
                if let Some(timing) = goal.timing.as_mut() {
                    timing.default_at = None;
                }
            }
            if cadence.is_some() { goal.review_every_seconds = every; }
            if goal.first_review_at().is_none() {
                goal.review_every_seconds = None;
            }
        }
        if let Some(deferred) = deferred {
            goal.deferred_review = Some(deferred);
        } else if goal.review_every_seconds.is_none() || review_at.is_some() || timing.is_some() {
            goal.deferred_review = None;
        }
        goal.revision = goal
            .revision
            .checked_add(1)
            .filter(|n| *n <= crate::identity::MAX_SAFE_INTEGER)
            .ok_or(ExecutionError::Invariant)?;
        goal.author = author.into();
        goal.source_id = id.into();
        goal
    };
    // A model's wording edit does not declare its copies independent.
    // Source links can disappear when the dependent field is actually cleared.
    let patched = patched_parts(change)
        & if missed_cue || observed_input.is_none() { !OBSERVED_CUE } else { u8::MAX }
        & if review_at.is_none() { !REVIEW_TIME } else { u8::MAX };
    let patched = patched | if deferred.is_some() { DEFERRED_REVIEW } else { 0 };
    record_support(&mut after, patched, supported)?;
    if timing.is_some() {
        for prior in &mut after.support {
            prior.parts &= !OCCASION;
        }
        record_support(&mut after, OCCASION, timing_support)?;
    }
    let funded = FundedGoal::new(after, storage, budget)?;
    let remaining_thoughts = if let Some((cue, _, _)) = promotion {
        let custody = budget.reserve(actor.thought_reviews.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        let reviews = actor.thought_reviews.iter().filter(|other| other.memory_id != cue.memory_id)
            .cloned().collect();
        Some((reviews, custody))
    } else {
        None
    };
    let mut mutation = PhysicalMutation {
        state: &mut core.state.physical,
        journal: &mut core.journal.physical,
    };
    retire_plan_reasons(
        &mut mutation,
        actor_id,
        active_affected,
        paused_affected,
        &|id| ending && result.outcome.goal_id.as_deref() == Some(id),
        cancelled,
        plan_bytes,
    )?;
    mutation.change_funded_goal(actor_id, index, funded, budget)?;
    if let Some((reviews, _custody)) = remaining_thoughts {
        mutation.set_thought_reviews(actor_id, reviews)?;
    }
    if ending {
        let id = result
            .outcome
            .goal_id
            .as_deref()
            .ok_or(ExecutionError::Invariant)?;
        loop {
            let Some((at, child)) = mutation
                .state
                .entities
                .goal_reader(actor_id)
                .ok_or(ExecutionError::MissingActor)?
                .children(id)
                .next()
            else {
                break;
            };
            let held = budget.reserve(child.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
            let mut detached = child.clone();
            detached.parent_id = None;
            detached.revision += 1;
            let funded = FundedGoal::new(detached, held, budget)?;
            mutation.change_funded_goal(actor_id, at, funded, budget)?;
        }
    }
    mutation.advance_agency_revision(actor_id)?;
    Ok(result)
}

/// Withdraw objectives that explicitly depended on revoked evidence. A
/// declaration or receipt stores no substitute text for erased content.
pub(crate) fn withdraw_goal_support(
    core: &mut CoreMutation<'_>,
    actor: &str,
    affected: &indexmap::IndexSet<String>,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let Some(person) = core
        .state
        .physical
        .entities
        .get(actor)
        .and_then(|entity| entity.actor.as_ref())
    else {
        return Ok(());
    };
    let lost = |goal: &Goal| {
        let observed = goal.observed_cue.as_ref().is_some_and(|cue| {
            cue.depends_on_condition_source(|id| affected.contains(id))
        });
        goal.support.iter().filter(|edge| affected.contains(&edge.source.id))
            .fold(if observed { OBSERVED_CUE } else { 0 }, |parts, edge| parts | edge.parts)
    };
    if !person.agency.goals.iter().any(|goal| lost(goal) != 0) {
        return Ok(());
    }
    let previous = &person.agency.goals;
    let held = budget.reserve(previous.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
    let retired: Vec<String> = previous
        .iter()
        .filter(|goal| lost(goal) & OBJECTIVE != 0)
        .map(|goal| goal.id.clone())
        .collect();
    let mut remaining = Vec::with_capacity(previous.len() - retired.len());
    for mut goal in previous
        .iter()
        .filter(|goal| lost(goal) & OBJECTIVE == 0)
        .cloned()
    {
        let parts = lost(&goal);
        let detached = goal
            .parent_id
            .as_ref()
            .is_some_and(|id| retired.contains(id));
        if detached {
            goal.parent_id = None;
        }
        if parts != 0 {
            remove_unsupported_parts(&mut goal, parts, core.state.physical.header.sim_time);
        }
        if detached || parts != 0 {
            goal.revision = goal
                .revision
                .checked_add(1)
                .filter(|revision| *revision <= crate::identity::MAX_SAFE_INTEGER)
                .ok_or(ExecutionError::Invariant)?;
        }
        remaining.push(goal);
    }
    let removes = |id: &str| retired.iter().any(|retired| retired == id);
    let active = person
        .agency
        .plan
        .as_ref()
        .is_some_and(|plan| plan_uses_removed_goal(plan, &removes));
    let suspended = person
        .agency
        .suspended_plan()
        .is_some_and(|plan| plan_uses_removed_goal(plan, &removes));
    if active
        && person
            .agency
            .plan
            .as_ref()
            .is_some_and(|plan| plan.revision == crate::identity::MAX_SAFE_INTEGER)
        || suspended
            && person
                .agency
                .suspended_plan()
                .is_some_and(|plan| plan.revision == crate::identity::MAX_SAFE_INTEGER)
    {
        return Err(ExecutionError::Invariant);
    }
    let installed = core.state.installed.clone();
    let cancelled = &installed.ordinary_actions.value().plan.cancelled_step;
    let plan_bytes = retirement_bytes(person, active, suspended, cancelled)?;
    let funded = FundedGoals::new(remaining, held, budget)?;
    let mut writer = core.physical();
    retire_plan_reasons(
        &mut writer,
        actor,
        active,
        suspended,
        &removes,
        cancelled,
        plan_bytes,
    )?;
    writer.replace_goals(actor, funded)?;
    writer.advance_agency_revision(actor)?;
    Ok(())
}
