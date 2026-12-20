//! Actor-local native frontiers. A plan retains commands and evidence references,
//! not a second action executor or a second copy of their personal accounts.

use crate::activity::ResultEvidence;
use crate::commands::{NativeCommand, Outcome};
use crate::host::retained_size::{HeapBytes, heap_sum};
use crate::values::{deserialize_nullable, deserialize_present_option, deserialize_safe_integer};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
/// A short scope-local reference to the exact displayed work. A stop must
/// not cancel a replacement action or a changed suspended plan.
pub(crate) fn stop_reference(
    actor: &str,
    life: Option<u64>,
    action: Option<&str>,
    agency: &crate::state::ActorAgency,
) -> Result<String, serde_json::Error> {
    crate::encoding::json_record_digest(&(
        actor, life, action,
        agency.plan.as_ref().map(|value| (&value.id, value.revision)),
        agency.suspended_plan().map(|value| (&value.id, value.revision)),
    ))
}

mod activity;
mod control;
mod encoding;
mod requested;
mod watch;
pub(crate) mod visual_monitor;
pub use watch::WatchRequest;
pub(crate) use watch::{AdmittedWatch, TypedPlan, WatchControl, receive_watch_sighting, watch_place_id};
pub(crate) use activity::{
    ActivityExecution, RequestedActivityInitialError, require_supported_activity,
};
pub(crate) use requested::{
    RequestedActivityAnswer, RequestedActivityCursor, RequestedActivityInput,
    RequestedActivityStart, RequestedActivityStep, learned_start_idle, prepare_learned_first_choice,
};
mod suspension;
pub(crate) use suspension::{action_pause_refusal, prepare_suspension};
mod edit;
mod finish;
pub(crate) use finish::finish_plan_action;
mod memory;
pub(crate) mod previous_item;

mod ready;
mod run;
mod selection;
pub(crate) use run::{
    CompletedPlanRun, PlanCommandRequest, PlanRunAnswer, PlanRunCursor, PlanRunStep,
};
mod resume;
pub(crate) use ready::{PlanReadyAnswer, PlanReadyCursor, PlanReadyStep, ReadyPlanStep};
mod attempts;
pub(crate) use attempts::resolution_signature;
mod goal_cues;
pub(crate) mod thought_reviews;
pub(crate) mod review_timing;
mod goals;
mod goal_impact;
mod validation;
pub use attempts::{ActionResolution, IntentSlots, PendingIntent};
pub(crate) use attempts::{
    CompletedIntentEdit, DeferredIntent, defer_attempt, resolve_attempt, withdraw_attempt,
};
pub(crate) use control::{
    PlanControlCursor, PlanControlKind, PlanControlProgress, PlanControlStep,
};
pub(crate) use edit::{PlanEditCursor, PlanEditInput, PlanEditStep};
pub use goals::GoalChange;
pub(crate) use goal_cues::{
    ConditionCueOrigin, EncounterRecognition, GoalCueBinding, ObservedGoalCue, ObservedGoalCueInput, arm_goal_cue, encounter_match,
    GoalSignal, activity_result_family, observed_goal_review, observed_review,
    receive_activity_result, receive_goal_signal, receive_goal_encounters,
};
pub use goal_impact::GoalImpact;
pub(crate) use goal_impact::goal_impact;
pub(crate) use goals::{GoalGrounding, GoalOperation, change_goal, change_with_support, withdraw_goal_support};
pub(crate) use goals::settle_goal_review;
pub(crate) use resume::{PlanResumeCursor, PlanResumeStep, ResumeMode};
pub(crate) use validation::valid_choice_command;
pub(crate) use validation::validate_installation;

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct AgencyLimits {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub attempts: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub attempt_characters: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub steps: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub history: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub places: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub(crate) enum StepStatus {
    Queued,
    Running,
    Completed,
    Blocked,
    Cancelled,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub(crate) enum PlanStatus {
    Active,
    Blocked,
    Completed,
    Cancelled,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum PlanMode {
    Enqueue,
    Replace,
    Interrupt,
}

/// Sufficient reasons for dispatching this exact chosen step. An absent
/// binding means ordinary independent work (or its owning invocation).
#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct StepReasons {
    pub goal_ids: Vec<String>,
    pub independent: bool,
}
impl StepReasons {
    pub(crate) fn has_basis(&self) -> bool {
        self.independent || !self.goal_ids.is_empty()
    }
    pub(crate) fn permits(&self, goals: crate::state::GoalRead<'_>, allow_paused: bool) -> bool {
        self.independent || self.goal_ids.iter().any(|id| {
            goals.get(id).is_some_and(|goal|
                goal.status == "active" || allow_paused && goal.status == "paused")
        })
    }
    pub(crate) fn valid(&self, goals: crate::state::GoalRead<'_>) -> bool {
        self.goal_ids.iter().enumerate().all(|(index, id)| {
            !self.goal_ids[..index].contains(id) && goals.get(id).is_some()
        })
    }
}
impl HeapBytes for StepReasons {
    fn heap_bytes(&self) -> Option<usize> { self.goal_ids.heap_bytes() }
}

#[derive(Debug, PartialEq, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct PlanStep {
    #[serde(default, deserialize_with = "deserialize_present_option")]
    pub watch: Option<Box<WatchControl>>,
    #[serde(default, deserialize_with = "deserialize_present_option")]
    pub activity_key: Option<crate::text::JsText>,
    pub id: String,
    pub command: NativeCommand,
    /// An exact earlier step supplying the one item for this command.
    /// While this field is set, the command's item field is a plan step
    /// reference. Only dispatch may bind it to a real item.
    #[serde(default, deserialize_with = "deserialize_present_option")]
    pub item_from_step: Option<String>,
    // Source's ordinary plan constructors write these bindings after command.
    // The decision signature consumes the ordered plan without reformatting it.
    #[serde(default, deserialize_with = "deserialize_present_option")]
    pub target_episodes: Option<IndexMap<String, Option<String>>>,
    pub status: StepStatus,
    #[serde(default, deserialize_with = "deserialize_present_option")]
    pub reasons: Option<StepReasons>,
    #[serde(default, deserialize_with = "deserialize_present_option")]
    pub action_id: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option")]
    pub outcome: Option<Outcome>,
    #[serde(default, deserialize_with = "deserialize_present_option")]
    pub result_evidence: Option<ResultEvidence>,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ActorPlan {
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub result_evidence: Option<ResultEvidence>,
    // The selected proof converts ordinary frontiers. An actual activity graph
    // remains an installation refusal, never an ignored optional child.
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub activity: Option<ActivityExecution>,
    pub id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub revision: u64,
    pub status: PlanStatus,
    /// Set only when a fresh composition is selected; any queue amendment
    /// or unsuccessful child permanently invalidates selected-span evidence.
    #[serde(default, skip_serializing_if = "selection::not_intact")]
    pub intact_selection: bool,
    pub steps: Vec<PlanStep>,
}

impl Clone for PlanStep {
    fn clone(&self) -> Self {
        // The physical journal admits the source heap before making an inverse.
        // Match the existing SqlCell bounded-copy rule for ordered map backing.
        let target_episodes = self.target_episodes.as_ref().map(|targets| {
            let mut copied = IndexMap::with_capacity(targets.capacity());
            copied.extend(
                targets
                    .iter()
                    .map(|(key, value)| (key.clone(), value.clone())),
            );
            copied
        });
        Self {
            watch: self.watch.clone(),
            activity_key: self.activity_key.clone(),
            id: self.id.clone(),
            command: self.command.clone(),
            item_from_step: self.item_from_step.clone(),
            target_episodes,
            status: self.status,
            reasons: self.reasons.clone(),
            action_id: self.action_id.clone(),
            outcome: self.outcome.clone(),
            result_evidence: self.result_evidence.clone(),
        }
    }
}

impl PlanStep {
    fn has_technical_outcome(&self) -> bool {
        self.outcome
            .as_ref()
            .is_some_and(|outcome| outcome.code == crate::commands::NAVIGATION_TECHNICAL)
    }

    pub(crate) fn is_gameplay_blocked(&self) -> bool {
        self.status == StepStatus::Blocked && !self.has_technical_outcome()
    }
}

impl ActorPlan {
    pub(crate) fn has_gameplay_blockage(&self) -> bool {
        if self.status != PlanStatus::Blocked {
            return false;
        }
        // An activity can block before issuing a leaf. Only a blocked
        // frontier with exclusively technical failures is hidden.
        if self.activity.as_ref().is_some_and(|activity| activity.reason.is_some()) {
            return true;
        }
        let mut blocked = self.steps.iter().filter(|step| step.status == StepStatus::Blocked);
        !blocked.next().is_some_and(PlanStep::has_technical_outcome)
            || !blocked.all(PlanStep::has_technical_outcome)
    }

    /// The physical journal admits the complete body before copying it. Keeping
    /// the execution envelope here also preserves a suspended activity exactly;
    /// executable-family admission belongs to the plan and command owners.
    pub(crate) fn clone_for_undo(&self) -> Self {
        Self {
            intact_selection: self.intact_selection,
            result_evidence: self.result_evidence.clone(),
            activity: self
                .activity
                .as_ref()
                .map(ActivityExecution::clone_for_undo),
            id: self.id.clone(),
            revision: self.revision,
            status: self.status,
            steps: self.steps.clone(),
        }
    }
}

impl HeapBytes for PlanStep {
    fn heap_bytes(&self) -> Option<usize> {
        heap_sum([
            self.watch.heap_bytes()?,
            self.reasons.heap_bytes()?,
            self.item_from_step.heap_bytes()?,
            self.target_episodes.heap_bytes()?,
            self.activity_key.heap_bytes()?,
            self.id.heap_bytes()?,
            self.command.heap_bytes()?,
            self.action_id.heap_bytes()?,
            self.outcome.heap_bytes()?,
            self.result_evidence.heap_bytes()?,
        ])
    }
}
impl HeapBytes for ActorPlan {
    fn heap_bytes(&self) -> Option<usize> {
        heap_sum([
            self.activity.heap_bytes()?,
            self.result_evidence.heap_bytes()?,
            self.id.heap_bytes()?,
            self.steps.heap_bytes()?,
        ])
    }
}

/// The selected commands have one finite entity-target slot. Missing objects
/// remain normal command-admission work; actual actor references retain the
/// existing creator-authored/perception-episode boundary.
fn command_episode_subject(command: &NativeCommand) -> Option<&str> {
    match command {
        NativeCommand::Say { target_id, .. } => target_id.as_deref(),
        NativeCommand::StatusEffect { target_id, .. } => Some(target_id.as_str()),
        NativeCommand::Guard { facing, .. } => facing.subject_id(),
        NativeCommand::Ranged { intent, .. } => intent.npc_subject(),
        NativeCommand::Strike { target_id, target_life: Some(_), .. }
        | NativeCommand::Follow { target_id, .. } => Some(target_id),
        _ => None,
    }
}

fn targets_current(
    core: &crate::execution::CoreMutation<'_>,
    actor: &str,
    step: &PlanStep,
) -> bool {
    command_episode_subject(&step.command)
        .filter(|target| *target != actor)
        .is_none_or(|target| {
            !core
                .state
                .physical
                .entities
                .get(target)
                .is_some_and(|e| e.actor.is_some())
                || crate::worlds::base_knowledge::subject_reference_current(
                    &core.state.reception,
                    actor,
                    target,
                    step.target_episodes.as_ref().and_then(|m| m.get(target)),
                )
        })
}
