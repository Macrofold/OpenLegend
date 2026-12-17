//! Funded facts for the stand-alone scheduler. The original trigger separately
//! owns its exact validity witness and can outlive this preparation.

use super::*;
use crate::host::{
    CapacityError,
    retained_size::{heap_record, heap_sum},
};
use crate::plans::thought_reviews;
use crate::reception::EventScalar;
use crate::text::JsText;
use std::collections::BTreeMap;

pub struct NpcScheduleFacts {
    pub actor_id: String,
    pub accepted_cut: u64,
    pub at: f64,
    pub durable_sequence: u64,
    pub first_unserved: Option<u64>,
    pub records: Vec<ScheduleEvidence>,
    pub interruptions: Vec<String>,
    pub goal: JsText,
    pub goals: Vec<ScheduleGoal>,
    pub goal_reviews: Vec<ScheduleGoalReview>,
    pub deferred_goal_reviews: Vec<ScheduleGoalReview>,
    pub retained_goal_reviews: RetainedGoalReviews,
    pub retained_unsubmitted_reviews: RetainedGoalReviews,
    pub pending_goal_evidence: Option<u64>,
    pub next_goal_review: f64,
    pub blocked_plan: Option<ScheduleBlockedPlan>,
    pub actions_blocked: bool,
    pub route_decision: Option<(String, Option<u64>, u64)>,
    pub route_review_at: Option<f64>,
    pub protection_labels: Vec<String>,
    pub body_inputs: Vec<ScheduleBodyInput>,
    pub concerns: Vec<(String, JsText)>,
    pub knowledge: Vec<String>,
    pub knowledge_revision: u64,
    pub mind_revision: Option<u64>,
    pub discovery_interval: Option<u64>,
    pub stimuli: Vec<ScheduleStimulus>,
    pub events: Vec<ScheduleEvent>,
    pub prepared_result: result::ScheduleResult,
    _storage: ByteReservation,
}

pub const MAX_SCHEDULE_GOAL_REVIEWS: usize = 8;

#[derive(Clone, PartialEq, serde::Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ScheduleGoalReview {
    pub id: String,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub thought: bool,
    pub at: f64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub key: Option<String>,
}

impl ScheduleGoalReview {
    /// Reviewing a goal at a later opportunity covers older elapsed timers
    /// for that goal. A retained thought still uses its exact occurrence.
    pub fn timed_handled(at: f64, thought: bool, handled: Option<f64>) -> bool {
        handled.is_some_and(|seen| if thought { seen == at } else { seen >= at })
    }

    pub fn matches_goal(&self, goal: &crate::state::Goal) -> bool {
        !self.thought
            && self.id == goal.id
            && match self.key.as_deref() {
                Some(key) => goal.matches_observed_review(key),
                None => goal.matches_timed_review(self.at),
            }
    }
}

/// At most the last marked occurrence for each cue and occasion type.
#[derive(Clone, Default, PartialEq, serde::Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ScheduleReviewMarks {
    pub timed: BTreeMap<String, f64>,
    pub observed: BTreeMap<String, String>,
}

#[derive(Clone, Default)]
pub struct RetainedGoalReviews {
    pub timed: Vec<String>,
    pub observed: Vec<String>,
}

impl NpcScheduleFacts {
    pub(crate) fn select_goal_reviews<'a>(
        &mut self,
        state: &'a crate::simulation::SimulationState,
        goals: crate::state::GoalRead<'a>,
        previous: &BTreeMap<String, f64>,
        previous_observed: &BTreeMap<String, String>,
        unsubmitted: &ScheduleReviewMarks,
    ) -> Result<(), ExecutionError> {
        const MAXIMUM: usize = MAX_SCHEDULE_GOAL_REVIEWS;
        type Occasion<'a> = (&'a str, f64, Option<&'a str>, bool);
        let now = self.at;
        let mut candidates: [Option<Occasion<'a>>; MAXIMUM] = [None; MAXIMUM];
        let mut deferred = [None; MAXIMUM];
        let mut count = 0usize;
        let mut deferred_count = 0usize;
        let mut consider = |id: &'a str, due: Option<f64>, next: Option<f64>, key: Option<&'a str>, thought: bool| {
            if let Some(next) = next {
                self.next_goal_review = self.next_goal_review.min(next);
            }
            let Some(at) = due else { return };
            let (considered, is_deferred) = if let Some(key) = key {
                (
                    previous_observed.get(id).is_some_and(|seen| seen == key),
                    unsubmitted.observed.get(id).is_some_and(|seen| seen == key),
                )
            } else {
                (
                    ScheduleGoalReview::timed_handled(at, thought, previous.get(id).copied()),
                    unsubmitted.timed.get(id) == Some(&at),
                )
            };
            if considered { return; }
            let (candidates, count) = if is_deferred {
                (&mut deferred, &mut deferred_count)
            } else {
                (&mut candidates, &mut count)
            };
            if candidates[..*count].contains(&Some((id, at, key, thought))) {
                return;
            }
            let position = candidates[..*count].partition_point(|entry| {
                entry.is_some_and(|(prior_id, prior, prior_key, _)| (prior, prior_id, prior_key) <= (at, id, key))
            });
            if position == MAXIMUM {
                if !is_deferred {
                    self.next_goal_review = self.next_goal_review.min(at);
                }
            } else {
                if !is_deferred && let Some((_, overflow, _, _)) = candidates[MAXIMUM - 1] {
                    self.next_goal_review = self.next_goal_review.min(overflow);
                }
                let end = (*count).min(MAXIMUM - 1);
                candidates.copy_within(position..end, position + 1);
                candidates[position] = Some((id, at, key, thought));
                *count = (*count + 1).min(MAXIMUM);
            }
        };
        for (first, goal) in goals.reviews() {
            if first > now {
                consider(&goal.id, None, Some(first), None, false);
                break;
            }
            let (due, _) = goal.review_occurrence(now);
            if due == Some(first) {
                consider(&goal.id, due, None, None, false);
            }
        }
        for goal in goals.repeating_reviews() {
            let (due, next) = goal.review_occurrence(now);
            consider(&goal.id, due, next, None, false);
        }
        for goal in goals.observed_reviews() {
            let Some((key, at, sequence)) = crate::plans::observed_goal_review(state, &self.actor_id, goal)?
            else { continue };
            if sequence > self.durable_sequence {
                self.pending_goal_evidence = Some(self.pending_goal_evidence.map_or(sequence, |old| old.min(sequence)));
            } else {
                consider(&goal.id, Some(at), None, Some(key), false);
            }
        }
        let thought_cues = state.physical.entities.get(&self.actor_id)
            .and_then(|entity| entity.actor.as_ref())
            .map_or(&[][..], |actor| actor.thought_reviews.as_slice());
        for cue in thought_cues {
            if !thought_reviews::eligible(state, &self.actor_id, cue) { continue; }
            let (due, next) = cue.occurrence(state, &self.actor_id, now);
            let observed = match &cue.observed {
                Some(observed) => crate::plans::observed_review(state, &self.actor_id, observed)?,
                None => None,
            };
            let source_sequence = cue.source_sequence;
            if let Some(sequence) = due.map(|_| source_sequence).filter(|sequence| *sequence > self.durable_sequence) {
                self.pending_goal_evidence = Some(self.pending_goal_evidence.map_or(sequence, |old| old.min(sequence)));
                consider(&cue.memory_id, None, next, None, true);
            } else {
                consider(&cue.memory_id, due, next, None, true);
            }
            if let Some((key, at, event_sequence)) = observed {
                let sequence = source_sequence.max(event_sequence);
                if sequence > self.durable_sequence {
                    self.pending_goal_evidence = Some(self.pending_goal_evidence.map_or(sequence, |old| old.min(sequence)));
                } else {
                    consider(&cue.memory_id, Some(at), None, Some(key), true);
                }
            }
        }
        // Keep timed and observed evidence for the same still-open step
        // together when both are due. Only fill gaps for the bounded winners
        // rather than building an occasion group for every armed goal.
        let mut grouped = [None; MAXIMUM];
        let mut grouped_count = 0;
        for row @ (id, at, key, thought) in candidates.into_iter().flatten() {
            if grouped[..grouped_count].contains(&Some(row)) { continue; }
            let pair = if thought {
                let cue = thought_reviews::by_memory_id(thought_cues, id).ok_or(ExecutionError::Invariant)?;
                if key.is_some() {
                    cue.occurrence(state, &self.actor_id, now).0.filter(|_| cue.source_sequence <= self.durable_sequence)
                        .map(|time| (id, time, None, true))
                } else {
                    cue.observed.as_ref().map(|observed| crate::plans::observed_review(state, &self.actor_id, observed))
                        .transpose()?.flatten()
                        .filter(|(_, _, sequence)| *sequence <= self.durable_sequence)
                        .map(|(key, time, _)| (id, time, Some(key), true))
                }
            } else {
                let goal = goals.get(id).ok_or(ExecutionError::Invariant)?;
                if key.is_some() {
                    goal.review_occurrence(now).0.filter(|_| goal.review_armed())
                        .map(|time| (id, time, None, false))
                } else {
                    crate::plans::observed_goal_review(state, &self.actor_id, goal)?
                        .filter(|(_, _, sequence)| *sequence <= self.durable_sequence)
                        .map(|(key, time, _)| (id, time, Some(key), false))
                }
            }.filter(|(_, time, key, thought)| {
                if let Some(key) = key { previous_observed.get(id).is_none_or(|earlier| earlier != key) }
                else { !ScheduleGoalReview::timed_handled(*time, *thought, previous.get(id).copied()) }
            });
            if grouped_count + 1 + usize::from(pair.is_some()) > MAXIMUM {
                self.next_goal_review = self.next_goal_review.min(at);
                continue;
            }
            grouped[grouped_count] = Some(row);
            grouped_count += 1;
            if let Some(pair) = pair {
                grouped[grouped_count] = Some(pair);
                grouped_count += 1;
            }
        }
        // A confirmed unsubmitted alternative may join new evidence now.
        // Its earlier receipt claim must not appear in both lanes.
        for prior in &mut deferred {
            if prior.is_some() && grouped[..grouped_count].contains(prior) { *prior = None; }
        }
        let mut admit = |id: &str, key: Option<&str>| -> Result<(), ExecutionError> {
            self._storage.resize(self._storage.bytes()
                .checked_add(2 * size_of::<ScheduleGoalReview>() + id.len() + key.map_or(0, str::len))
                .ok_or(ExecutionError::Capacity)?)?;
            Ok(())
        };
        for (source, target) in [(grouped, &mut self.goal_reviews), (deferred, &mut self.deferred_goal_reviews)] {
            for (id, at, key, thought) in source.into_iter().flatten() {
                admit(id, key)?;
                target.push(ScheduleGoalReview { id: id.to_owned(), thought, at, key: key.map(str::to_owned) });
            }
        }
        for (handled, timed, observed, retained) in [
            (true, previous, previous_observed, &mut self.retained_goal_reviews),
            (false, &unsubmitted.timed, &unsubmitted.observed, &mut self.retained_unsubmitted_reviews),
        ] {
            for (id, &at) in timed {
                let keeps_goal_time = goals.get(id).is_some_and(|goal| {
                    if !matches!(goal.status.as_str(), "active" | "paused") {
                        return false;
                    }
                    let due = goal.review_occurrence(at).0;
                    due == Some(at) || handled && (due.is_some()
                        // Pausing hides the fallback without removing its saved time.
                        || goal.status == "paused"
                            && goal.adopted_review_at().is_some_and(|saved| saved <= at))
                });
                if keeps_goal_time
                    || thought_reviews::by_memory_id(thought_cues, id).is_some_and(|cue| {
                        cue.occurrence(state, &self.actor_id, at).0 == Some(at)
                            && thought_reviews::eligible(state, &self.actor_id, cue)
                    })
                {
                    admit(id, None)?;
                    retained.timed.push(id.clone());
                }
            }
            for (id, key) in observed {
                if goals.get(id).is_some_and(|goal| goal.matches_observed_review(key))
                    || thought_reviews::by_memory_id(thought_cues, id).is_some_and(|cue| {
                        cue.observed.as_ref().is_some_and(|observed| observed.matches(key))
                            && thought_reviews::eligible(state, &self.actor_id, cue)
                    })
                {
                    admit(id, None)?;
                    retained.observed.push(id.clone());
                }
            }
        }
        Ok(())
    }

    /// Independently admit the caller's short-lived selection vectors,
    /// speech receipt IDs, and resulting proposal derived from this read.
    pub fn reserve_selection(&self, budget: &ByteBudget) -> Result<ByteReservation, CapacityError> {
        let bound = self
            ._storage
            .bytes()
            .checked_mul(2)
            .and_then(|bytes| bytes.checked_add(4096))
            .ok_or(CapacityError)?;
        budget.reserve(bound)
    }
}

pub struct ScheduleEvidence {
    pub kind: PersonalSourceKind,
    pub reflection_cue: bool,
    pub addressed: bool,
    value: EvidenceValue,
}

// Persisted personal records still have an exact encoded body. Read only the
// fields the scheduler uses, directly from the admitted individual record.
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct EvidenceValue {
    id: Option<String>,
    event_id: Option<String>,
    event_type: Option<String>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer"
    )]
    sequence: Option<u64>,
    #[serde(default, deserialize_with = "literal_text")]
    text: Option<JsText>,
    #[serde(default, deserialize_with = "literal_text")]
    summary: Option<JsText>,
}
heap_record!(EvidenceValue {
    id,
    event_id,
    event_type,
    text,
    summary
});
heap_record!(ScheduleEvidence { value });

impl ScheduleEvidence {
    pub fn id(&self) -> &str {
        if self.kind == PersonalSourceKind::Awareness {
            self.value.event_id.as_deref().unwrap_or_default()
        } else {
            self.value.id.as_deref().unwrap_or_default()
        }
    }
    pub fn event(&self) -> &str {
        self.value.event_id.as_deref().unwrap_or_else(|| self.id())
    }
    pub fn summary(&self) -> Option<&JsText> {
        if self.kind == PersonalSourceKind::Memory {
            self.value.summary.as_ref()
        } else {
            self.value.text.as_ref()
        }
    }
    pub fn sequence(&self) -> u64 {
        self.value.sequence.unwrap_or_default()
    }
}

fn literal_text<'de, D: serde::Deserializer<'de>>(de: D) -> Result<Option<JsText>, D::Error> {
    let raw = <&RawValue>::deserialize(de)?;
    if raw.get().starts_with('"') {
        return serde_json::from_str(raw.get())
            .map(Some)
            .map_err(serde::de::Error::custom);
    }
    Ok(None)
}

pub struct ScheduleGoal {
    pub id: String,
    pub revision: u64,
    pub status: String,

}
pub struct ScheduleBlockedPlan {
    pub id: String,
    pub steps: Vec<(String, Option<String>)>,
}
#[derive(Serialize)]
pub struct ScheduleBodyInput {
    key: String,
    value: bool,
}
pub struct ScheduleCondition {
    pub severity: u64,
    pub version: Option<u64>,
}
pub struct ScheduleStimulus {
    pub source_id: String,
    pub states: [String; 4],
    pub since: f64,
}
pub struct ScheduleEvent {
    pub id: String,
    pub kind: String,
    pub actor_id: Option<String>,
    pub condition: Option<ScheduleCondition>,
    pub severity: Option<f64>,
    pub definition_version: Option<f64>,
    pub prepared_appraisal: bool,
}

pub(super) struct Inputs<'a> {
    pub(super) actor_id: &'a str,
    pub(super) accepted_cut: u64,
    pub(super) durable_sequence: u64,
    pub(super) at: f64,
    pub(super) actor: &'a crate::state::ActorState,
    pub(super) goals: crate::state::GoalRead<'a>,
    pub(super) unseen: &'a crate::experience::intake::UnseenIntake<'a>,
    pub(super) events: &'a [EventMetadata<'a>],
    pub(super) reflection_events: Option<&'a [String]>,
    pub(super) stimuli: &'a [Stimulus<'a>],
    pub(super) actions_blocked: bool,
    pub(super) protection_labels: &'a [&'a str],
    pub(super) opportunity: Opportunity<'a>,
    pub(super) result: result::PreparedResult<'a>,
    pub(super) has_unpresented_description: bool,
}

/// Funds the selected detached read before copying it. A short parse of the
/// original personal rows reads the same literal text and exact sequence as
/// the old scheduler reader. It never encodes an intermediate intake packet.
pub(super) fn capture(
    input: Inputs<'_>,
    goal: JsText,
    goal_storage: ByteReservation,
    budget: &ByteBudget,
) -> Result<NpcScheduleFacts, ExecutionError> {
    let capacity = || ExecutionError::Capacity;
    let mut storage = budget.reserve(size_of::<NpcScheduleFacts>())?;
    storage.merge(goal_storage)?;
    let mut admit = |bytes: Option<usize>| -> Result<(), ExecutionError> {
        storage.resize(
            storage
                .bytes()
                .checked_add(bytes.ok_or_else(capacity)?)
                .ok_or_else(capacity)?,
        )?;
        Ok(())
    };
    let agency = &input.actor.agency;
let own_goals = input.goals.active().take(6)
        .chain(input.goals.paused().take(2))
        .filter(|goal| goal.author != "actor");
    let mut goals = Vec::new();
    for goal in own_goals {
        admit(heap_sum([
            2 * size_of::<ScheduleGoal>(),
            goal.id.len(),
            goal.status.len(),
        ]))?;
        goals.push(ScheduleGoal {
            id: goal.id.clone(),
            revision: goal.revision,
            status: goal.status.clone(),
        });
    }

    let blocked_plan = if let Some(plan) = agency
        .plan
        .as_ref()
        .filter(|plan| plan.has_gameplay_blockage())
    {
        let steps = plan
            .steps
            .iter()
            .filter(|step| step.is_gameplay_blocked());
        admit(steps.clone().try_fold(plan.id.len(), |n, step| {
            heap_sum([
                n,
                size_of::<(String, Option<String>)>(),
                step.id.len(),
                step.outcome
                    .as_ref()
                    .map_or(0, |outcome| outcome.code.len()),
            ])
        }))?;
        let mut blocked = Vec::with_capacity(steps.clone().count());
        blocked.extend(steps.map(|step| {
            (
                step.id.clone(),
                step.outcome.as_ref().map(|outcome| outcome.code.clone()),
            )
        }));
        Some(ScheduleBlockedPlan {
            id: plan.id.clone(),
            steps: blocked,
        })
    } else {
        None
    };
    let records = &input.unseen.records;
    let record_bytes = records
        .len()
        .checked_mul(size_of::<ScheduleEvidence>())
        .ok_or_else(capacity)?;
    admit(Some(record_bytes))?;
    let mut selected = Vec::with_capacity(records.len());
    for record in records {
        // The raw stored value may contain escaped UTF-16 and temporary
        // decoder storage. Hold its bound only through this one decode.
        let scratch = record
            .value
            .get()
            .len()
            .checked_mul(4)
            .ok_or_else(capacity)?;
        let scratch = budget.reserve(scratch)?;
        let value: EvidenceValue =
            serde_json::from_str(record.value.get()).map_err(|_| ExecutionError::Invariant)?;
        admit(value.heap_bytes())?;
        drop(scratch);
        let reflection_cue = input.reflection_events.is_some_and(|kinds| {
            let event_type = value.event_type.as_deref().or_else(|| {
                let event_id = value.event_id.as_deref().or(value.id.as_deref())?;
                input
                    .events
                    .iter()
                    .find(|event| event.id == event_id)
                    .map(|event| event.kind)
            });
            event_type.is_some_and(|event_type| kinds.iter().any(|kind| kind == event_type))
        });
        selected.push(ScheduleEvidence {
            kind: record.kind,
            reflection_cue,
            addressed: record.addressed,
            value,
        });
    }
    let interruptions = input
        .unseen
        .interruptions
        .iter()
        .filter_map(|row| row.event_id);
    admit(
        interruptions
            .clone()
            .try_fold(0usize, |n, id| heap_sum([n, size_of::<String>(), id.len()])),
    )?;
    let mut interrupt_ids = Vec::with_capacity(interruptions.clone().count());
    interrupt_ids.extend(interruptions.map(str::to_owned));
    let opportunity = input.opportunity;
    admit(heap_sum([
        input.actor_id.len(),
        input
            .protection_labels
            .iter()
            .try_fold(0usize, |n, &label| {
                heap_sum([n, size_of::<String>(), label.len()])
            })
            .ok_or_else(capacity)?,
        opportunity
            .body_inputs
            .iter()
            .try_fold(0usize, |n, fact| {
                heap_sum([n, size_of::<ScheduleBodyInput>(), fact.key.len()])
            })
            .ok_or_else(capacity)?,
        opportunity
            .concerns
            .iter()
            .try_fold(0usize, |n, (key, text)| {
                heap_sum([
                    n,
                    size_of::<(String, JsText)>(),
                    key.len(),
                    text.storage_bytes(),
                ])
            })
            .ok_or_else(capacity)?,
        opportunity
            .knowledge
            .iter()
            .try_fold(0usize, |n, fact| {
                heap_sum([n, size_of::<String>(), fact.len()])
            })
            .ok_or_else(capacity)?,
        input
            .stimuli
            .iter()
            .try_fold(0usize, |n, cue| {
                heap_sum([
                    n,
                    size_of::<ScheduleStimulus>(),
                    cue.source_id.len(),
                    cue.states.iter().map(|state| state.len()).sum(),
                ])
            })
            .ok_or_else(capacity)?,
        input
            .events
            .iter()
            .try_fold(0usize, |n, event| {
                heap_sum([
                    n,
                    size_of::<ScheduleEvent>(),
                    event.id.len(),
                    event.kind.len(),
                    event.actor_id.map_or(0, str::len),
                ])
            })
            .ok_or_else(capacity)?,
        input.result.schedule_bytes().ok_or_else(capacity)?,
    ]))?;
    let action = input.actor.action.as_ref();
    let route_decision = action.and_then(|a| {
        Some((
            a.id.as_str(),
            input.actor.physical_life,
            a.due_route_choice(input.at)?.0,
        ))
    });
    if let Some((id, _, _)) = route_decision {
        storage.resize(storage.bytes() + id.len())?;
    }
    Ok(NpcScheduleFacts {
        route_decision: route_decision.map(|(id, life, revision)| (id.to_owned(), life, revision)),
        route_review_at: action
            .and_then(|a| a.route_choice?.review_at)
            .filter(|t| *t > input.at),
        actor_id: input.actor_id.to_owned(),
        accepted_cut: input.accepted_cut,
        at: input.at,
        durable_sequence: input.durable_sequence,
        first_unserved: input.unseen.first_unserved,
        records: selected,
        interruptions: interrupt_ids,
        goal,
        goals,
        goal_reviews: Vec::new(),
        deferred_goal_reviews: Vec::new(),
        retained_goal_reviews: RetainedGoalReviews::default(),
        retained_unsubmitted_reviews: RetainedGoalReviews::default(),
        pending_goal_evidence: None,
        next_goal_review: f64::INFINITY,
        blocked_plan,
        actions_blocked: input.actions_blocked,
        protection_labels: input
            .protection_labels
            .iter()
            .map(|&label| label.to_owned())
            .collect(),
        body_inputs: opportunity
            .body_inputs
            .iter()
            .map(|fact| ScheduleBodyInput {
                key: fact.key.to_owned(),
                value: fact.value,
            })
            .collect(),
        concerns: opportunity
            .concerns
            .iter()
            .map(|(key, text)| (key.to_string(), (*text).clone()))
            .collect(),
        knowledge: opportunity.knowledge.to_vec(),
        knowledge_revision: opportunity.knowledge_revision,
        mind_revision: opportunity.mind_revision,
        discovery_interval: agency
            .semantic
            .as_ref()
            .filter(|semantic| {
                input.has_unpresented_description
                    && semantic.occupied_purpose.is_none()
                    && semantic.discovery == "available"
            })
            .map(|semantic| semantic.interval),
        stimuli: input
            .stimuli
            .iter()
            .map(|cue| ScheduleStimulus {
                source_id: cue.source_id.to_owned(),
                states: cue.states.map(str::to_owned),
                since: cue.since,
            })
            .collect(),
        events: input
            .events
            .iter()
            .map(|event| ScheduleEvent {
                id: event.id.to_owned(),
                kind: event.kind.to_owned(),
                actor_id: event.actor_id.map(str::to_owned),
                condition: event.data.text("attributeId").map(|key| {
                    let episode = input
                        .actor
                        .conditions
                        .as_ref()
                        .and_then(|episodes| episodes.get(key));
                    ScheduleCondition {
                        severity: episode.map_or(0, |episode| episode.severity),
                        version: episode.map(|episode| episode.version),
                    }
                }),
                severity: event.data.number("severity"),
                definition_version: event.data.number("definitionVersion"),
                prepared_appraisal: event.response_recorded
                    && event.data.text("appraisalPipeline") == Some("prepared-response")
                    && matches!(event.data.get("responseId"), Some(EventScalar::Text(_)))
                    && event.data.number("appraisalInputSequence").is_some()
                    && matches!(
                        event.data.get("appraisalCauseIds"),
                        Some(EventScalar::Text(_))
                    ),
            })
            .collect(),
        prepared_result: input.result.into_schedule(),
        _storage: storage,
    })
}
