//! Only the NPC's own facts consumed by the stand-alone formatter. The
//! accepted read owns these values independently of the live world.
use super::{OwnActorProduct, npc_intake::ScheduleGoalReview};
use crate::execution::ExecutionError;
use crate::host::retained_size::{HeapBytes, heap_sum};
use crate::host::{ByteBudget, ByteReservation};
use crate::plans::{PendingIntent, PlanMode, thought_reviews};
use crate::reception::{
    AttributeDisplay, AttributeKnowledge, AttributeView, ConditionCue, KnowledgeDocument,
};
use crate::records::SqlCell;
use crate::simulation::SimulationState;
use crate::state::{CharacterTrait, Goal, Named, Point};
use crate::text::JsText;
use crate::values::AttributeValue;
use std::{mem::size_of, sync::Arc};

#[derive(Clone, Copy)]
pub enum RuntimeNpcSelfSelection<'a> {
    Frame,
    Prompt(&'a [String]),
}

pub struct RuntimeNpcSelf {
    pub(crate) frame: Arc<RuntimeNpcDecisionFrame>,
    prompt: Option<RuntimeNpcSelfPrompt>,
}
impl std::ops::Deref for RuntimeNpcSelf {
    type Target = RuntimeNpcDecisionFrame;
    fn deref(&self) -> &Self::Target {
        &self.frame
    }
}
#[derive(serde::Serialize)]
pub struct RuntimeNpcDecisionFrame {
    pub x: f64,
    pub y: f64,
    pub z: f64,
    pub heading: f64,
    pub support: Option<String>,
    #[serde(skip)]
    _storage: ByteReservation,
}
impl RuntimeNpcDecisionFrame {
    pub fn position(&self) -> Point {
        Point {
            x: self.x,
            y: self.y,
            z: self.z,
        }
    }
    pub(crate) fn matches(&self, actor: &crate::state::Entity) -> bool {
        match actor.placement.as_ref() {
            Some(crate::state::Placement::World {
                position,
                support_surface_id,
                ..
            }) => {
                self.position() == *position
                    && self.heading == actor.spatial.heading
                    && self.support.as_deref() == support_surface_id.as_deref()
            }
            _ => false,
        }
    }
}

pub struct RuntimeNpcSelfPrompt {
    pub observer_name: Named,
    pub species: Option<String>,
    pub traits: Vec<CharacterTrait>,
    pub attributes: Vec<RuntimeNpcOwnAttribute>,
    pub action_status_labels: Vec<String>,
    pub action: Option<String>,
    pub own_action: Option<String>,
    pub route_decision: Option<(u64, crate::state::RouteAdvice)>,
    pub exposure_label: Option<String>,
    pub weather: Option<super::npc_weather::RuntimeNpcWeather>,
    pub speech: bool,
    pub expressions: bool,
    pub goals: Vec<Goal>,
    reviewed_goals: Vec<PresentedGoalReview>,
    require_reviewed_goals: bool,
    pub thought_reviews: Vec<RuntimeNpcThoughtReview>,
    pub(crate) cold_due_thoughts: Vec<crate::experience::PersonalSourceRef>,
    pub visit_cues: Vec<RuntimeNpcVisitCue>,
    pub plan_revision: u64,
    /// Present only when enqueue is blocked. Replacing a lone unfinished step
    /// can be offered explicitly without implicitly discarding the actor's other work.
    pub blocked_plan_has_other_work: Option<bool>,
    pub documents: Vec<RuntimeNpcOwnDocument>,
    pub notepad: Option<KnowledgeDocument>,
    intentions: Vec<PendingIntent>,
    storage: ByteReservation,
}

struct PresentedGoalReview {
    goal_index: usize,
    timed_at: Option<f64>,
}

pub struct RuntimeNpcThoughtReview {
    pub id: String,
    source_revision: String,
    captured_at: f64,
    first_at: Option<f64>,
    fallback_at: Option<f64>,
    every_seconds: Option<f64>,
    observed: Option<(String, f64)>,
    presented_timer: Option<f64>,
    presented_observation: bool,
    pub recorded_at: f64,
    pub intended_time: Option<(f64, Option<f64>)>,
    pub summary: JsText,
}
impl RuntimeNpcThoughtReview {
    pub(crate) fn promotion(&self) -> Option<(&str, &str, Option<f64>, bool)> {
        (self.presented_timer.is_some() || self.presented_observation)
            .then_some((self.id.as_str(), self.source_revision.as_str(), self.presented_timer, self.presented_observation))
    }

    pub fn matches_review(&self, review: &ScheduleGoalReview) -> bool {
        if !review.thought || self.id != review.id {
            return false;
        }
        match review.key.as_deref() {
            Some(key) => self.observed.as_ref().is_some_and(|(id, time)| id == key && *time == review.at),
            None => review.at <= self.captured_at
                && crate::plans::review_timing::occurrences(
                    self.first_at, self.every_seconds, self.fallback_at, review.at,
                ).0 == Some(review.at),
        }
    }
}

pub struct RuntimeNpcVisitCue {
    pub id: String,
    pub revision: u64,
    pub label: JsText,
}

pub struct RuntimeNpcOwnAttribute {
    pub name: String,
    pub condition_cue: Option<ConditionCue>,
    pub status: AttributeKnowledge,
    pub display: AttributeDisplay,
    pub value: Option<AttributeValue>,
    pub unit: Option<String>,
    pub min: Option<f64>,
    pub max: Option<f64>,
    pub concern: Option<JsText>,
    pub meaning: Option<String>,
}

pub struct RuntimeNpcOwnDocument {
    pub id: String,
    pub text: JsText,
}

pub struct RuntimeNpcIntention<'a> {
    pub id: &'a str,
    pub description: &'a JsText,
    pub normalized: &'a JsText,
    pub target_entity_id: Option<&'a str>,
    pub slots: Option<&'a SqlCell>,
    pub mode: PlanMode,
    pub manifest_revision: u64,
    pub status: &'a str,
    pub resolution: Option<&'a SqlCell>,
}

impl RuntimeNpcSelf {
    pub(crate) fn attach_cold_thought_reviews(
        &mut self, state: &SimulationState, actor: &str, sources: &crate::capture::PreparedNpcSources,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let Some(prompt) = self.prompt.as_mut().filter(|prompt| !prompt.cold_due_thoughts.is_empty())
        else { return Ok(()); };
        let Some(person) = state.physical.entities.get(actor).and_then(|entity| entity.actor.as_ref())
        else { return Ok(()); };
        for source in &sources.personal {
            let Some(record) = source.current_record() else { continue; };
            let reference = &record.header().reference;
            if !prompt.cold_due_thoughts.contains(reference) { continue; }
            let Some(cue) = thought_reviews::by_memory_id(&person.thought_reviews, &reference.id)
                .filter(|cue| cue.source_revision == reference.revision && thought_reviews::eligible(state, actor, cue))
            else { continue; };
            prompt.capture_thought_review(state, actor, cue, record, budget)?;
        }
        prompt.cold_due_thoughts.clear();
        prompt.thought_reviews.sort_unstable_by(|left, right| left.id.cmp(&right.id));
        Ok(())
    }

    pub fn prompt(&self) -> Option<&RuntimeNpcSelfPrompt> {
        self.prompt.as_ref()
    }

    /// Bind exact displayed goal reviews to the captured rows. A turn prompted
    /// only by these goals requires them for every effect. A mixed turn can
    /// require them just for a remembered walk from its optional review menu.
    pub(crate) fn bind_goal_reviews(
        &mut self,
        reviews: &[ScheduleGoalReview],
        only_reason: bool,
    ) -> Result<(), ExecutionError> {
        let Some(prompt) = &mut self.prompt else {
            return Ok(());
        };
        for thought in &mut prompt.thought_reviews {
            for review in reviews.iter().filter(|review| review.thought) {
                if thought.matches_review(review) {
                    if review.key.is_some() {
                        thought.presented_observation = true;
                    } else {
                        thought.presented_timer = Some(review.at);
                    }
                }
            }
        }
        prompt.require_reviewed_goals = only_reason && !prompt.thought_reviews.iter().any(|thought| {
            reviews.iter().any(|review| thought.matches_review(review))
        });
        let maximum = reviews.iter().filter(|review| !review.thought).count();
        let bytes = maximum
            .checked_mul(size_of::<PresentedGoalReview>())
            .and_then(|bytes| prompt.storage.bytes().checked_add(bytes))
            .ok_or(ExecutionError::Capacity)?;
        prompt.storage.resize(bytes)?;
        prompt.reviewed_goals.try_reserve_exact(maximum)
            .map_err(|_| ExecutionError::Capacity)?;
        prompt.reviewed_goals.extend(
            prompt.goals.iter().enumerate().filter_map(|(goal_index, goal)| {
                let mut matching = reviews.iter().filter(|review| review.matches_goal(goal));
                let first = matching.next()?;
                let timed_at = std::iter::once(first).chain(matching)
                    .filter(|review| review.key.is_none())
                    .map(|review| review.at)
                    .reduce(f64::max);
                Some(PresentedGoalReview { goal_index, timed_at })
            }),
        );
        Ok(())
    }

    /// Capture just the already selected, currently retained private thoughts.
    /// The prompt owns their admitted text and the exact occurrence is rechecked.
    pub(crate) fn capture_thought_reviews(
        &mut self, state: &SimulationState, actor: &str, reviewing: &[String], budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let Some(prompt) = &mut self.prompt else { return Ok(()); };
        let Some(body) = state.physical.entities.get(actor).and_then(|entity| entity.actor.as_ref())
        else { return Ok(()); };
        for (index, id) in reviewing.iter().enumerate() {
            if reviewing[..index].contains(id) {
                continue;
            }
            let Some(cue) = thought_reviews::by_memory_id(&body.thought_reviews, id) else {
                continue;
            };
            if !thought_reviews::eligible(state, actor, cue) { continue; }
            if let Some(record) = thought_reviews::supported(state, actor, cue) {
                prompt.capture_thought_review(state, actor, cue, record, budget)?;
            } else {
                let needed = 2 * size_of::<crate::experience::PersonalSourceRef>()
                    + cue.memory_id.len() + cue.source_revision.len();
                prompt.storage.resize(prompt.storage.bytes().checked_add(needed)
                    .ok_or(ExecutionError::Capacity)?)?;
                prompt.cold_due_thoughts.push(crate::experience::PersonalSourceRef {
                    kind: crate::experience::PersonalSourceKind::Memory,
                    id: cue.memory_id.clone(), revision: cue.source_revision.clone(),
                });
            }
        }
        prompt.thought_reviews.sort_unstable_by(|left, right| left.id.cmp(&right.id));
        Ok(())
    }

    /// Share the original funded pose with the formatter and response ticket.
    pub(crate) fn into_frame(self) -> Arc<RuntimeNpcDecisionFrame> {
        self.frame
    }
}

impl RuntimeNpcSelfPrompt {
    fn capture_thought_review(
        &mut self, state: &SimulationState, actor: &str, cue: &thought_reviews::ThoughtReview,
        record: &crate::experience::PersonalSourceRecord, budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let now = state.physical.header.sim_time;
        let observed = cue.observed.as_ref()
            .map(|observed| crate::plans::observed_review(state, actor, observed))
            .transpose()?.flatten();
        if cue.occurrence(state, actor, now).0.is_none() && observed.is_none() { return Ok(()); }
        let (summary, storage) = thought_reviews::personal_text(record, budget)?;
        self.storage.resize(self.storage.bytes().checked_add(
            2 * size_of::<RuntimeNpcThoughtReview>() + cue.memory_id.len()
                + record.header().reference.revision.len()
                + observed.map_or(0, |(key, _, _)| key.len()),
        ).ok_or(ExecutionError::Capacity)?)?;
        self.storage.merge(storage)?;
        let (first_at, fallback_at) = cue.review_times(state, actor);
        self.thought_reviews.push(RuntimeNpcThoughtReview {
            id: cue.memory_id.clone(), source_revision: record.header().reference.revision.clone(),
            captured_at: now, first_at, fallback_at,
            every_seconds: cue.every_seconds,
            observed: observed.map(|(key, at, _)| (key.to_owned(), at)),
            presented_timer: None,
            presented_observation: false,
            recorded_at: record.header().at,
            intended_time: cue.supported_timing(state, actor)
                .map(|timing| (timing.target_at, timing.target_through)),
            summary,
        });
        Ok(())
    }


    pub(crate) fn single_review_goal(&self) -> Option<&Goal> {
        let [review] = self.reviewed_goals.as_slice() else { return None; };
        self.thought_reviews.is_empty().then(|| &self.goals[review.goal_index])
    }

    pub(crate) fn presented_goal_time(&self, goal_index: usize) -> Option<f64> {
        self.reviewed_goals.iter().find(|review| review.goal_index == goal_index)?.timed_at
    }

    pub(crate) fn goals_current(&self, state: &SimulationState, actor: &str) -> bool {
        captured_goals_current(state, actor, self.goals.iter())
    }

    pub(crate) fn reviewed_goals_current(
        &self,
        state: &SimulationState,
        actor: &str,
        chosen_from_review: bool,
    ) -> bool {
        self.reviewed_goals.is_empty()
            || !(self.require_reviewed_goals || chosen_from_review)
            || captured_goals_current(state, actor, self.reviewed_goals.iter().map(|review| &self.goals[review.goal_index]))
    }

    pub(crate) fn thought_reviews_current(&self, state: &SimulationState, actor: &str) -> bool {
        self.thought_reviews.is_empty() || state.physical.entities.get(actor).and_then(|entity| entity.actor.as_ref())
            .is_some_and(|body| self.thought_reviews.iter().all(|captured| {
                thought_reviews::by_memory_id(&body.thought_reviews, &captured.id).is_some_and(|cue| {
                    cue.review_times(state, actor) == (captured.first_at, captured.fallback_at)
                        && cue.supported_timing(state, actor).map(|timing| (timing.target_at, timing.target_through))
                            == captured.intended_time
                        && cue.every_seconds == captured.every_seconds
                        && captured.observed.as_ref().is_none_or(|(key, at)| cue.observed.as_ref()
                            .and_then(|cue| crate::plans::observed_review(state, actor, cue).ok().flatten())
                            .is_some_and(|(current, time, _)| current == key && time == *at))
                        && cue.source_revision == captured.source_revision
                        && thought_reviews::eligible(state, actor, cue)
                })
            }))
    }

    /// Recheck only the selected goals and private documents used for recall.
    pub(crate) fn memory_query_current(&self, state: &SimulationState, actor_id: &str) -> bool {
        let Some(mind) = state
            .minds
            .minds
            .as_ref()
            .and_then(|minds| minds.get(actor_id))
        else {
            return false;
        };
        self.goals_current(state, actor_id)
            && self.thought_reviews_current(state, actor_id)
            && mind.documents.len() == self.documents.len()
            && mind
                .documents
                .iter()
                .zip(&self.documents)
                .all(|(current, captured)| {
                    current.id == captured.id && current.text == captured.text
                })
    }

    /// Part of the independent provider prompt budget. Allow for displayed
    /// UTF-16 escapes, text copies and provider JSON field carriers rather
    /// than lending the captured fact's backing to the rendered request.
    pub fn projection_bytes(&self) -> Option<usize> {
        self.storage.bytes().checked_mul(6)
    }

    pub fn intentions(&self) -> impl Iterator<Item = RuntimeNpcIntention<'_>> {
        self.intentions.iter().map(|intent| RuntimeNpcIntention {
            id: &intent.id,
            description: &intent.description,
            normalized: &intent.normalized,
            target_entity_id: intent.target_entity_id.as_deref(),
            slots: intent.slots.as_ref().map(|slots| slots.value()),
            mode: intent.mode,
            manifest_revision: intent.manifest_revision,
            status: &intent.status,
            resolution: intent
                .resolution
                .as_ref()
                .map(|resolution| resolution.value()),
        })
    }
}

fn captured_goals_current<'a>(
    state: &SimulationState, actor: &str, mut captured: impl Iterator<Item = &'a Goal>,
) -> bool {
    state.physical.entities.goal_reader(actor).is_some_and(|goals| {
        captured.all(|goal| goals.get(&goal.id) == Some(goal))
    })
}

fn optional_text(value: Option<&str>) -> usize {
    value.map_or(0, str::len)
}

fn slice_bytes<T>(source: &[T], measure: impl Fn(&T) -> Option<usize>) -> Option<usize> {
    source
        .iter()
        .try_fold(source.len().checked_mul(size_of::<T>())?, |bytes, item| {
            bytes.checked_add(measure(item)?)
        })
}

fn attribute_concern(attribute: &AttributeView) -> Option<JsText> {
    match (&attribute.condition, &attribute.concern) {
        (Some(condition), Some(concern)) => Some(JsText::concat(&[condition, &" ".into(), concern])),
        (condition, concern) => condition.as_ref().or(concern.as_ref()).cloned(),
    }
}

fn prompt_facts(
    own: &OwnActorProduct<'_>,
    reviewing: &[String],
    budget: &ByteBudget,
) -> Result<RuntimeNpcSelfPrompt, ExecutionError> {
    let agency = own.agency.ok_or(ExecutionError::Invariant)?;
    let mind = own.mind.ok_or(ExecutionError::Invariant)?;
    let npc = own.npc.as_ref().ok_or(ExecutionError::Invariant)?;
    let notepad = own.knowledge.and_then(|entries| entries.get("general"));
    let traits = own.identity.traits.unwrap_or_default();
    let action = own.action.as_ref().map(|action| action.kind);
    let own_action = own.action.as_ref().map(|action| action.id);
    let name = &own.observer_name;
    // Include the decision's due reasons first. Optional context stays
    // small even when a character has a long record of former intentions.
    const OPTIONAL_GOALS: usize = 6;
    let _selected = budget.reserve((reviewing.len() + OPTIONAL_GOALS) * size_of::<&Goal>())?;
    let mut selected = Vec::with_capacity(reviewing.len() + OPTIONAL_GOALS);
let goals = own.goals.ok_or(ExecutionError::Invariant)?;
    selected.extend(reviewing.iter().filter_map(|id| goals.get(id)).filter(|goal| goal.review_armed()));
    selected.extend(goals.active().filter(|goal| !reviewing.contains(&goal.id)).take(4));
    selected.extend(goals.paused().filter(|goal| !reviewing.contains(&goal.id)).take(1));
    selected.extend(goals.ended().take(1));
    let places = || own.visible_place_ids.into_iter().flatten().filter_map(|(id, revision)| {
        let place = own.movement.0.retained.places_read.get(id)?;
        (place.revision == *revision).then_some(place)
    }).take(6);

    let bytes = (|| {
        heap_sum([
            optional_text(own.identity.species),
            name.name.storage_bytes(),
            optional_text(name.name_form),
            optional_text(name.indefinite_article),
            slice_bytes(traits, |trait_| {
                heap_sum([
                    trait_.id.len(),
                    trait_.name.heap_bytes()?,
                    trait_.description.heap_bytes()?,
                ])
            })?,
            own.attributes.iter().try_fold(
                own.attributes
                    .len()
                    .checked_mul(size_of::<RuntimeNpcOwnAttribute>())?,
                |bytes, attr| {
                    heap_sum([
                        bytes,
                        attr.name.len(),
                        attr.condition_cue()
                            .map_or(Some(0), |(id, name)| id.len().checked_add(name.len()))?,
                        attr.value.heap_bytes()?,
                        attr.unit.heap_bytes()?,
                        attr.condition.heap_bytes()?,
                        attr.concern.heap_bytes()?,
                        2,
                        attr.meaning.heap_bytes()?,
                    ])
                },
            )?,
            own.action_status_labels
                .iter()
                .try_fold(0usize, |bytes, label| {
                    heap_sum([bytes, size_of::<String>(), label.len()])
                })?,
            optional_text(action),
        optional_text(own_action),
            places().try_fold(0usize, |bytes, place| {
                heap_sum([bytes, size_of::<RuntimeNpcVisitCue>(), place.id.len(), place.label.heap_bytes()?])
            })?,
            slice_bytes(&selected, |goal| goal.heap_bytes().and_then(|bytes| bytes.checked_add(size_of::<Goal>())))?,
            slice_bytes(&agency.attempts, HeapBytes::heap_bytes)?,
            mind.documents.iter().try_fold(
                mind.documents
                    .len()
                    .checked_mul(size_of::<RuntimeNpcOwnDocument>())?,
                |bytes, doc| heap_sum([bytes, doc.id.len(), doc.text.heap_bytes()?]),
            )?,
            notepad.map_or(Some(0), |entry| entry.heap_bytes())?,
        ])
    })()
    .ok_or(ExecutionError::Capacity)?;
    let storage = budget.reserve(bytes + own.exposure_label.map_or(0, str::len))?;
    Ok(RuntimeNpcSelfPrompt {
        observer_name: Named {
            name: name.name.to_owned(),
            name_form: name.name_form.map(str::to_owned),
            indefinite_article: name.indefinite_article.map(str::to_owned),
        },
        species: own.identity.species.map(str::to_owned),
        traits: traits.to_vec(),
        attributes: own
            .attributes
            .iter()
            .map(|attr| RuntimeNpcOwnAttribute {
                name: attr.name.clone(),
                condition_cue: attr.condition_cue().map(|(id, name)| ConditionCue {
                    id: id.to_owned(),
                    name: name.to_owned(),
                }),
                status: attr.status,
                display: attr.display,
                value: attr.value.clone(),
                unit: attr.unit.clone(),
                min: attr.min,
                max: attr.max,
                concern: attribute_concern(attr),
                meaning: attr.meaning.clone(),
            })
            .collect(),
        action_status_labels: own
            .action_status_labels
            .iter()
            .map(|label| (*label).to_owned())
            .collect(),
        action: action.map(str::to_owned),
        own_action: own_action.map(str::to_owned),
        route_decision: own.action.and_then(|a|a.route_decision),
        exposure_label: own.exposure_label.map(str::to_owned),
        weather: own.weather.clone(),
        speech: own.speech,
        expressions: npc.expressions,
        goals: selected.into_iter().cloned().collect(),
        reviewed_goals: Vec::new(),
        require_reviewed_goals: false,
        thought_reviews: Vec::new(),
        cold_due_thoughts: Vec::new(),
        visit_cues: places().map(|place| RuntimeNpcVisitCue {
            id: place.id.clone(), revision: place.revision, label: place.label.clone(),
        }).collect(),
        plan_revision: agency.plan.as_ref().map_or(0, |plan| plan.revision),
        blocked_plan_has_other_work: agency
            .plan
            .as_ref()
            .filter(|plan| plan.has_gameplay_blockage())
            .map(|plan| {
                use crate::plans::StepStatus;
                let mut unfinished = plan.steps.iter().filter(|step| {
                    !matches!(step.status, StepStatus::Completed | StepStatus::Cancelled)
                });
                own.action.is_some()
                    || agency.suspended_plan().is_some()
                    || plan.activity.is_some()
                    || !matches!(unfinished.next(), Some(step) if step.status == StepStatus::Blocked)
                    || unfinished.next().is_some()
            }),
        documents: mind
            .documents
            .iter()
            .map(|doc| RuntimeNpcOwnDocument {
                id: doc.id.clone(),
                text: doc.text.clone(),
            })
            .collect(),
        notepad: notepad.map(|entry| (**entry).clone()),
        intentions: agency.attempts.clone(),
        storage,
    })
}

pub(crate) fn capture_npc_self(
    own: &OwnActorProduct<'_>,
    selection: RuntimeNpcSelfSelection<'_>,
    budget: &ByteBudget,
) -> Result<RuntimeNpcSelf, ExecutionError> {
    let storage = budget.reserve(
        optional_text(own.support_surface_id)
            + size_of::<RuntimeNpcDecisionFrame>()
            + 2 * size_of::<usize>(),
    )?;
    let prompt = match selection {
        RuntimeNpcSelfSelection::Frame => None,
        RuntimeNpcSelfSelection::Prompt(reviewing) => Some(prompt_facts(own, reviewing, budget)?),
    };
    Ok(RuntimeNpcSelf {
        frame: Arc::new(RuntimeNpcDecisionFrame {
            x: own.position.x,
            y: own.position.y,
            z: own.position.z,
            heading: own.heading,
            support: own.support_surface_id.map(str::to_owned),
            _storage: storage,
        }),
        prompt,
    })
}
