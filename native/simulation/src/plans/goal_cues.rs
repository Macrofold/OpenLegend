//! An observed cue points to an actual personal acquisition. The observation
//! and condition owners report matches without interpreting or pursuing goals.
use super::*;
use crate::execution::{CoreMutation, ExecutionError};
use crate::experience::{PersonalSourceKind, PersonalSourceRef};
use crate::host::retained_size::heap_sum;
use crate::host::{ByteBudget, ByteReservation};
use crate::reception::CurrentBodyReadScope;
use crate::state::{FundedGoal, Goal};
use crate::values::{deserialize_present_option, deserialize_safe_integer, is_safe_record_id};

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(
    tag = "kind",
    rename_all = "kebab-case",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub(crate) enum ObservedGoalCueInput {
    NextEncounter { subject_id: String, repeat: bool },
    ConditionChange { condition_id: String, repeat: bool },
    NextVisit { place_id: String, repeat: bool },
    ActivityResult {
        #[serde(default)]
        attempt_id: Option<String>,
        #[serde(default)]
        activity_id: Option<String>,
        repeat: bool,
    },
    /// Produced only by the alias owner after validating the wire shape.
    Unavailable,
}

/// The original personal condition observation and any selected record through
/// which the actor recalled it. The response ticket verifies them at admission.
#[derive(Clone, Debug, PartialEq, Eq)]
pub(crate) struct ConditionCueOrigin {
    pub(crate) version: u64,
    pub(crate) source: PersonalSourceRef,
    pub(crate) through: Option<PersonalSourceRef>,
}

impl ConditionCueOrigin {
    fn sources(&self) -> impl Iterator<Item = &PersonalSourceRef> {
        std::iter::once(&self.source).chain(self.through.iter())
    }
}
crate::host::retained_size::heap_record!(ConditionCueOrigin { source, through });

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(
    tag = "kind",
    rename_all = "kebab-case",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub(crate) enum GoalCueBinding {
    Encounter {
        subject_id: String,
        individual: String,
        first_episode: String,
        binding_source: String,
    },
    Condition {
        condition_id: String,
        #[serde(deserialize_with = "deserialize_safe_integer")]
        version: u64,
        /// Empty when the actor used a currently felt condition. Remembered
        /// bindings keep the original and, when distinct, the recall source.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        sources: Vec<PersonalSourceRef>,
    },
    Activity {
        selector: ActivityCue,
        armed_at: f64,
    },
    Place {
        place_id: String,
        #[serde(deserialize_with = "deserialize_safe_integer")]
        revision: u64,
    },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "kebab-case", deny_unknown_fields)]
pub(crate) enum ActivityCue {
    Attempt { id: String },
    Family { id: String },
}

impl ActivityCue {
    pub(crate) fn id(&self) -> &str {
        match self { Self::Attempt { id } | Self::Family { id } => id }
    }
}

/// Ordinary offered controls and inspections have no successful work result
/// of their own. Keep them out of both the personal menu and admission.
pub(crate) fn activity_result_family(family: &str) -> Option<&str> {
    (!matches!(family, "cancel" | "inspect-activities" | "inspect-inventory" | "withdraw-attempt"))
        .then_some(family)
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ObservedGoalCue {
    pub(crate) binding: GoalCueBinding,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    life: u64,
    repeat: bool,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    latest: Option<ObservedGoalMatch>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct ObservedGoalMatch {
    key: String,
    source: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    sequence: u64,
    at: f64,
}

impl HeapBytes for ObservedGoalCue {
    fn heap_bytes(&self) -> Option<usize> {
        let binding = match &self.binding {
            GoalCueBinding::Encounter {
                subject_id,
                individual,
                first_episode,
                binding_source,
            } => heap_sum([
                subject_id.capacity(),
                individual.capacity(),
                first_episode.capacity(),
                binding_source.capacity(),
            ])?,
            GoalCueBinding::Condition { condition_id, sources, .. } => {
                condition_id.capacity().checked_add(sources.heap_bytes()?)?
            }
            GoalCueBinding::Place { place_id, .. } => place_id.capacity(),
            GoalCueBinding::Activity { selector, .. } => selector.id().len(),
        };
        let received = self.latest.as_ref().map_or(Some(0), |latest| {
            latest.key.capacity().checked_add(latest.source.capacity())
        })?;
        binding.checked_add(received)
    }
}

impl ObservedGoalCueInput {
    pub(crate) fn condition_id(&self) -> Option<&str> {
        match self { Self::ConditionChange { condition_id, .. } => Some(condition_id), _ => None }
    }
    pub(crate) fn valid(&self) -> bool {
        match self {
            Self::NextEncounter { subject_id, .. } => is_safe_record_id(subject_id),
            Self::ConditionChange { condition_id, .. } => is_safe_record_id(condition_id),
            Self::NextVisit { place_id, .. } => is_safe_record_id(place_id),
            Self::ActivityResult { attempt_id, activity_id, .. } =>
                match (attempt_id, activity_id) {
                    (Some(id), None) | (None, Some(id)) => is_safe_record_id(id),
                    _ => false,
                },
            Self::Unavailable => true,
        }
    }
}

impl ObservedGoalCue {
    pub(crate) fn valid_saved(&self, now: f64, through: u64) -> bool {
        let binding = match &self.binding {
            GoalCueBinding::Encounter {
                subject_id,
                individual,
                first_episode,
                binding_source,
            } => [subject_id, individual, first_episode, binding_source]
                .into_iter()
                .all(|id| is_safe_record_id(id)),
            GoalCueBinding::Condition { condition_id, sources, .. } => {
                is_safe_record_id(condition_id) && match sources.as_slice() {
                    [] => true,
                    [original, through @ ..] => original.kind == PersonalSourceKind::Awareness
                        && original.validate() && match through {
                            [] => true,
                            [via] => via.kind == PersonalSourceKind::Summary && via.validate(),
                            _ => false,
                        },
                }
            }
            GoalCueBinding::Place { place_id, .. } => is_safe_record_id(place_id),
            GoalCueBinding::Activity { selector, armed_at } =>
                is_safe_record_id(selector.id()) && (0.0..=now).contains(armed_at),
        };
        binding
            && self.latest.as_ref().is_none_or(|latest| {
                is_safe_record_id(&latest.key)
                    && is_safe_record_id(&latest.source)
                    && latest.at.is_finite()
                    && (0.0..=now).contains(&latest.at)
                    && latest.sequence <= through
                    && !self.depends_on_condition_source(|id| id == latest.key)
            })
    }
    pub(crate) fn armed(&self) -> bool {
        self.repeat || self.latest.is_none()
    }
    /// Tests only the stored original and recall-source IDs. Ordinary eviction
    /// of their text leaves the binding intact; withdrawal disarms it.
    pub(super) fn depends_on_condition_source(&self, mut affected: impl FnMut(&str) -> bool) -> bool {
        matches!(&self.binding, GoalCueBinding::Condition { sources, .. }
            if sources.iter().any(|source| affected(&source.id)))
    }
    pub(crate) fn has_match(&self) -> bool {
        self.latest.is_some()
    }
    pub(crate) fn repeats(&self) -> bool {
        self.repeat
    }
    pub(crate) fn transferred_after(&self, considered: bool) -> Option<Self> {
        if !considered {
            return Some(self.clone());
        }
        self.repeat.then(|| {
            let mut cue = self.clone();
            cue.latest = None;
            cue
        })
    }
    pub(crate) fn latest(&self) -> Option<(&str, f64)> {
        self.latest
            .as_ref()
            .map(|latest| (latest.key.as_str(), latest.at))
    }
    pub(crate) fn eligible_match(
        &self,
        life: u64,
        privacy: Option<&crate::experience::ActorPrivacy>,
    ) -> bool {
        let revoked = |id: &str| privacy.is_some_and(|policy| policy.revoked(id));
        self.life == life
            && self
                .latest
                .as_ref()
                .is_some_and(|latest| !revoked(&latest.source))
            && !self.depends_on_condition_source(revoked)
            && match &self.binding {
                GoalCueBinding::Encounter {
                    binding_source,
                    individual,
                    ..
                } => !revoked(binding_source) && !revoked(individual),
                GoalCueBinding::Condition { .. } | GoalCueBinding::Place { .. } | GoalCueBinding::Activity { .. } => true,
            }
    }
    pub(crate) fn record(&mut self, seen: ObservedMatch<'_>) {
        self.latest = Some(ObservedGoalMatch {
            key: seen.key.to_owned(),
            source: seen.source.to_owned(),
            sequence: seen.sequence,
            at: seen.at,
        });
    }
    pub(crate) fn matches(&self, key: &str) -> bool {
        self.latest.as_ref().is_some_and(|latest| latest.key == key)
    }
    fn awaiting(&self, life: u64, key: &str) -> bool {
        self.life == life
            && self
                .latest
                .as_ref()
                .is_none_or(|old| self.repeat && old.key != key)
    }
}

fn sight<'a>(
    state: &'a crate::simulation::SimulationState,
    actor: &str,
) -> Result<Option<CurrentBodyReadScope<'a>>, ExecutionError> {
    Ok(CurrentBodyReadScope::prepare(
        &state.reception,
        &state.physical.entities,
        &state.installed,
        &state.experience,
        &crate::worlds::InstalledEvidenceMeaning,
        actor,
    )?)
}

fn episode<'a>(
    state: &'a crate::simulation::SimulationState,
    actor: &str,
    subject: &str,
) -> Option<&'a str> {
    state
        .reception
        .perception_episodes
        .as_ref()?
        .get(actor)?
        .get(subject)
        .map(String::as_str)
}

pub(crate) fn arm_goal_cue(
    state: &crate::simulation::SimulationState,
    actor: &str,
    definition: &ObservedGoalCueInput,
    condition_origin: Option<&ConditionCueOrigin>,
    storage: &mut ByteReservation,
) -> Result<Option<ObservedGoalCue>, ExecutionError> {
    let Some(entity) = state.physical.entities.get(actor).filter(|person| person.has_memory()) else {
        return Ok(None);
    };
    let Some(person) = entity.actor.as_ref().filter(|person| person.alive) else {
        return Ok(None);
    };
    let life = person.physical_life.unwrap_or(0);
    let (binding, repeat) = match definition {
        ObservedGoalCueInput::Unavailable => return Ok(None),
        ObservedGoalCueInput::NextEncounter { subject_id, repeat } => {
            let Some(first_episode) = episode(state, actor, subject_id) else {
                return Ok(None);
            };
            let Some(seen) = sight(state, actor)?
                .map(|scope| scope.watch_sighting(subject_id, None))
                .transpose()?
                .flatten()
            else {
                return Ok(None);
            };
            let binding_source = encounter_source(seen.identity);
            let bytes = heap_sum([
                subject_id.len(),
                seen.subject.len(),
                first_episode.len(),
                binding_source.len(),
            ])
            .ok_or(ExecutionError::Capacity)?;
            storage.resize(
                storage
                    .bytes()
                    .checked_add(bytes)
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            (
                GoalCueBinding::Encounter {
                    subject_id: subject_id.clone(),
                    individual: seen.subject.to_owned(),
                    first_episode: first_episode.to_owned(),
                    binding_source: binding_source.to_owned(),
                },
                *repeat,
            )
        }
        ObservedGoalCueInput::ActivityResult { attempt_id, activity_id, repeat } => {
            let (id, attempt) = match (attempt_id, activity_id) {
                (Some(id), None) if person.action.as_ref().is_some_and(|action| action.id == *id) => (id, true),
                (None, Some(id)) => (id, false),
                _ => return Ok(None),
            };
            storage.resize(storage.bytes().checked_add(id.len()).ok_or(ExecutionError::Capacity)?)?;
            let selector = if attempt {
                ActivityCue::Attempt { id: id.clone() }
            } else {
                ActivityCue::Family { id: id.clone() }
            };
            (GoalCueBinding::Activity { selector, armed_at: state.physical.header.sim_time }, *repeat && !attempt)
        }
        ObservedGoalCueInput::ConditionChange {
            condition_id,
            repeat,
        } => {
            let Some(version) = crate::conditions::condition_rule_version(&state.installed, entity, condition_id)
            else { return Ok(None); };
            let mut source_bytes = 0usize;
            if let Some(origin) = condition_origin {
                if origin.version != version || state.experience.actor(actor).is_none_or(|history| {
                    origin.sources().any(|source| history.privacy.revoked(&source.id))
                }) {
                    return Ok(None);
                }
                source_bytes = origin.sources().try_fold(0usize, |sum, source| {
                    sum.checked_add(std::mem::size_of::<PersonalSourceRef>())?.checked_add(source.heap_bytes()?)
                }).ok_or(ExecutionError::Capacity)?;
            } else if !person.conditions.as_ref().and_then(|conditions| conditions.get(condition_id))
                .is_some_and(|condition| condition.version == version)
            {
                return Ok(None);
            }
            storage.resize(heap_sum([storage.bytes(), condition_id.len(), source_bytes])
                .ok_or(ExecutionError::Capacity)?)?;
            let sources = condition_origin.map_or_else(Vec::new, |origin| {
                let mut sources = Vec::with_capacity(origin.sources().count());
                sources.extend(origin.sources().cloned());
                sources
            });
            (GoalCueBinding::Condition { condition_id: condition_id.clone(), version, sources }, *repeat)
        }
        ObservedGoalCueInput::NextVisit { place_id, repeat } => {
            let Some(revision) = state
                .reception
                .visible_places
                .as_ref()
                .and_then(|owners| owners.get(actor))
                .and_then(|places| places.get(place_id))
                .copied()
            else {
                return Ok(None);
            };
            storage.resize(
                storage
                    .bytes()
                    .checked_add(place_id.len())
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            (
                GoalCueBinding::Place {
                    place_id: place_id.clone(),
                    revision,
                },
                *repeat,
            )
        }
    };
    Ok(Some(ObservedGoalCue {
        binding,
        life,
        repeat,
        latest: None,
    }))
}

pub(crate) fn observed_goal_review<'a>(
    state: &crate::simulation::SimulationState,
    actor: &str,
    goal: &'a Goal,
) -> Result<Option<(&'a str, f64, u64)>, ExecutionError> {
    let Some(cue) = &goal.observed_cue else {
        return Ok(None);
    };
    if goal.status != "active" {
        return Ok(None);
    }
    observed_review(state, actor, cue)
}

/// Read a personally received occasion shared by goals and retained thoughts.
pub(crate) fn observed_review<'a>(
    state: &crate::simulation::SimulationState,
    actor: &str,
    cue: &'a ObservedGoalCue,
) -> Result<Option<(&'a str, f64, u64)>, ExecutionError> {
    let Some(latest) = &cue.latest else {
        return Ok(None);
    };
    let Some(entity) = state.physical.entities.get(actor) else { return Ok(None) };
    let Some(person) = &entity.actor else { return Ok(None) };
    if person.physical_life.unwrap_or(0) != cue.life {
        return Ok(None);
    }
    let revoked = |source: &str| {
        state
            .experience
            .actor(actor)
            .is_some_and(|history| history.privacy.revoked(source))
    };
    if revoked(&latest.source) || cue.depends_on_condition_source(revoked) {
        return Ok(None);
    }
    match &cue.binding {
        GoalCueBinding::Encounter {
            binding_source,
            individual,
            ..
        } => {
            if revoked(binding_source) || revoked(individual) {
                return Ok(None);
            }
        }
        GoalCueBinding::Condition {
            condition_id,
            version,
            ..
        } => {
            if crate::conditions::condition_rule_version(&state.installed, entity, condition_id) != Some(*version) {
                return Ok(None);
            }
        }
        GoalCueBinding::Place { place_id, revision } => {
            if !state
                .installed
                .retained
                .places_read
                .get(place_id)
                .is_some_and(|place| place.revision == *revision)
            {
                return Ok(None);
            }
        }
        GoalCueBinding::Activity { .. } => {
            use crate::activity::{ActivityError, ResultEvidence};
            let occurrence = match state.activity.occurrence_by_id(actor, &latest.key) {
                Ok(occurrence) => occurrence,
                // Another cue or deadline can still be useful after this
                // execution row has left the resident history.
                Err(ActivityError::Unavailable) => None,
                Err(error) => return Err(ExecutionError::Activity(error)),
            };
            let available = !revoked(&latest.key) && occurrence
                .filter(|occurrence| occurrence.revoked != Some(true))
                .and_then(|occurrence| occurrence.result_evidence.as_ref())
                .is_some_and(|evidence| match evidence {
                    ResultEvidence::Account { id, .. } => !revoked(id),
                    ResultEvidence::Recent { receipt, .. } => {
                        ResultEvidence::retains_recent_receipt(state, actor, receipt)
                    }
                });
            return Ok(available.then_some((&latest.key, latest.at, latest.sequence)));
        }
    }
    if !matches!(&cue.binding, GoalCueBinding::Encounter { .. }) {
        let awareness = state
            .experience
            .optional_collection(actor, PersonalSourceKind::Awareness)?;
        if awareness
            .and_then(|records| records.resident_record(&latest.source))
            .is_none()
        {
            return Ok(None);
        }
    }
    Ok(Some((&latest.key, latest.at, latest.sequence)))
}

#[derive(Clone, Copy)]
pub(crate) struct ObservedMatch<'a> {
    key: &'a str,
    source: &'a str,
    sequence: u64,
    at: f64,
}
impl ObservedMatch<'_> {
    pub(crate) fn key(&self) -> &str {
        self.key
    }

    pub(crate) fn bytes(&self) -> Option<usize> {
        self.key.len().checked_add(self.source.len())
    }
}

fn matched(
    goal: &Goal,
    seen: ObservedMatch<'_>,
    budget: &ByteBudget,
) -> Result<FundedGoal, ExecutionError> {
    let held = budget.reserve(
        heap_sum([
            goal.heap_bytes().ok_or(ExecutionError::Capacity)?,
            seen.key.len(),
            seen.source.len(),
        ])
        .ok_or(ExecutionError::Capacity)?,
    )?;
    let mut after = goal.clone();
    after
        .observed_cue
        .as_mut()
        .ok_or(ExecutionError::Invariant)?
        .record(seen);
    FundedGoal::new(after, held, budget)
}

/// A committed personal observation from its actual perception owner.
#[derive(Clone, Copy)]
pub(crate) enum GoalSignal<'a> {
    Condition(&'a str),
    Place(&'a str),
    ActivityAttempt(&'a str),
    ActivityFamily(&'a str),
}

impl GoalSignal<'_> {
    pub(crate) fn matches(self, binding: &GoalCueBinding, version: u64, at: f64) -> bool {
        match (self, binding) {
            (Self::Condition(id), GoalCueBinding::Condition { condition_id, version: bound, .. }) =>
                id == condition_id && version == *bound,
            (Self::Place(id), GoalCueBinding::Place { place_id, revision }) =>
                id == place_id && version == *revision,
            (Self::ActivityAttempt(id), GoalCueBinding::Activity { selector: ActivityCue::Attempt { id: bound }, armed_at })
            | (Self::ActivityFamily(id), GoalCueBinding::Activity { selector: ActivityCue::Family { id: bound }, armed_at }) =>
                id == bound && at >= *armed_at,
            _ => false,
        }
    }
}

/// Verify the originating recall against explicit privacy revocations only.
/// An adopted binding survives ordinary eviction and never reads cold history.
fn signal_matches(
    state: &crate::simulation::SimulationState, actor: &str, life: u64,
    signal: GoalSignal<'_>, version: u64, seen: ObservedMatch<'_>, cue: &ObservedGoalCue,
) -> bool {
    cue.awaiting(life, seen.key) && signal.matches(&cue.binding, version, seen.at)
        && !cue.depends_on_condition_source(|id| {
            id == seen.key || state.experience.actor(actor).is_none_or(|history| history.privacy.revoked(id))
        })
}

pub(super) enum CueReception<'a> {
    Signal { signal: GoalSignal<'a>, version: u64, seen: ObservedMatch<'a> },
    Encounter(Option<EncounterRecognition<'a>>),
}

impl CueReception<'_> {
    pub(super) fn matching<'a>(
        &'a self, state: &'a crate::simulation::SimulationState, actor: &str, life: u64,
        cue: &'a ObservedGoalCue,
    ) -> Result<Option<ObservedMatch<'a>>, ExecutionError> {
        match self {
            Self::Signal { signal, version, seen } =>
                Ok(signal_matches(state, actor, life, *signal, *version, *seen, cue).then_some(*seen)),
            Self::Encounter(recognition) => encounter_match(state, actor, life, cue, *recognition),
        }
    }
}

/// Match only the affected actor and subject when a condition noticeably
/// changes or a place is actually seen on arrival.
pub(crate) fn receive_goal_signal(
    core: &mut CoreMutation<'_>,
    actor: &str,
    signal: GoalSignal<'_>,
    version: u64,
    event: &crate::execution::StagedOccurrence,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let seen = ObservedMatch { key: &event.id, source: &event.id, sequence: event.sequence, at: event.at };
    receive_signal(core, actor, signal, version, seen, budget)
}

/// Only the acquired personal result can satisfy these reminders.
pub(crate) fn receive_activity_result(
    core: &mut CoreMutation<'_>,
    result: &crate::experience::AcquiredActivityResult,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    use crate::activity::{ResultAccountSource, ResultEvidence};

    let Some(evidence) = result.evidence() else {
        return Ok(());
    };
    let actor = result.actor_id();
    let physical = &core.state.physical;
    let has_goals = physical.entities.goal_reader(actor).is_some_and(|reader| reader.has_activity_cues());
    let has_thoughts = physical.entities.get(actor).and_then(|entity| entity.actor.as_ref())
        .is_some_and(|person| person.thought_reviews.iter().any(|review| {
            review.observed.as_ref().is_some_and(|cue| cue.armed()
                && matches!(cue.binding, GoalCueBinding::Activity { .. }))
        }));
    if !has_goals && !has_thoughts {
        return Ok(());
    }
    let Some(record) = core.state.activity.occurrence_by_id(actor, result.occurrence_id()).map_err(ExecutionError::Activity)? else {
        return Ok(());
    };
    let history = core.state.experience.actor(actor);
    let revoked = |id: &str| history.is_some_and(|history| history.privacy.revoked(id));
    if record.revoked == Some(true) || revoked(result.occurrence_id())
        || !record.outcome.as_ref().is_some_and(|outcome| outcome.ok)
        || record.status != crate::activity::ActivityStatus::Completed
    {
        return Ok(());
    }
    // A completion may reference a prepared account the world did not retain.
    // Only its actual actor-owned account or recent receipt can trigger review.
    let available = match evidence {
        ResultEvidence::Account { source, id } => {
            let kind = match source {
                ResultAccountSource::Memory => PersonalSourceKind::Memory,
                ResultAccountSource::Awareness => PersonalSourceKind::Awareness,
            };
            history.and_then(|history| history.collection(kind).ok())
                .and_then(|accounts| accounts.resident_record(id)).is_some()
        }
        ResultEvidence::Recent { receipt, .. } => {
            ResultEvidence::retains_recent_receipt(core.state, actor, receipt)
        }
    };
    if !available {
        return Ok(());
    }
    let _owned = budget.reserve(record.action_id.len().checked_add(
        evidence.id_len().ok_or(ExecutionError::Capacity)?,
    ).ok_or(ExecutionError::Capacity)?)?;
    let source = evidence.id();
    if revoked(&source) {
        return Ok(());
    }
    let action_id = record.action_id.clone();
    let family = record.command.kind();
    let Some(at) = record.ended_at else { return Err(ExecutionError::Invariant) };
    let seen = ObservedMatch {
        key: result.occurrence_id(),
        source: &source,
        sequence: core.state.physical.header.sequence,
        at,
    };
    receive_signal(core, actor, GoalSignal::ActivityAttempt(&action_id), 0, seen, budget)?;
    receive_signal(core, actor, GoalSignal::ActivityFamily(family), 0, seen, budget)
}

fn receive_signal(
    core: &mut CoreMutation<'_>,
    actor: &str,
    signal: GoalSignal<'_>,
    version: u64,
    seen: ObservedMatch<'_>,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let Some(life) = core.state.physical.entities.get(actor).and_then(|entity| {
        entity
            .actor
            .as_ref()
            .map(|person| person.physical_life.unwrap_or(0))
    }) else {
        return Ok(());
    };

    let mut after = 0usize;
    loop {
        let Some((index, goal)) = core
            .state
            .physical
            .entities
            .goal_reader(actor)
            .and_then(|goals| goals.signal_cues(signal, after).next())
        else {
            break;
        };
        after = index + 1;
        let Some(cue) = &goal.observed_cue else {
            continue;
        };
        if !signal_matches(core.state, actor, life, signal, version, seen, cue) {
            continue;
        }
        let funded = matched(goal, seen, budget)?;
        core.physical()
            .change_funded_goal(actor, index, funded, budget)?;
    }
    super::thought_reviews::receive(core, actor, life, CueReception::Signal { signal, version, seen }, budget)
}

/// Called after current evidence settles in the candidate. A newly recognized
/// visible body can complete an encounter that started with anonymous sight.
#[derive(Clone, Copy)]
pub(crate) struct EncounterRecognition<'a> {
    pub(crate) subject_id: &'a str,
    pub(crate) at: f64,
    pub(crate) sequence: u64,
}

/// Only visit this person's armed encounter cues after the evidence settles.
pub(crate) fn receive_goal_encounters(
    core: &mut CoreMutation<'_>,
    actor: &str,
    recognition: Option<EncounterRecognition<'_>>,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let Some(life) = core.state.physical.entities.get(actor).and_then(|entity| {
        entity
            .actor
            .as_ref()
            .map(|person| person.physical_life.unwrap_or(0))
    }) else {
        return Ok(());
    };
    let mut after = 0usize;
    loop {
        let Some((index, goal)) = core
            .state
            .physical
            .entities
            .goal_reader(actor)
            .and_then(|goals| goals.encounter_cues(after).next())
        else {
            break;
        };
        after = index + 1;
        let Some(cue) = &goal.observed_cue else {
            continue;
        };
        let Some(seen) = encounter_match(core.state, actor, life, cue, recognition)? else {
            continue;
        };
        let funded = matched(goal, seen, budget)?;
        core.physical()
            .change_funded_goal(actor, index, funded, budget)?;
    }
    super::thought_reviews::receive(core, actor, life, CueReception::Encounter(recognition), budget)
}

// Grant originals are revisioned storage keys. Use the received event or
// observation ID that personal withdrawal actually revokes.
fn encounter_source(facet: crate::reception::CurrentNativeFacet<'_>) -> &str {
    match &facet.original_source.origin {
        crate::reception::ObservationOrigin::Occurrence { event_id, .. } => event_id,
        _ => &facet.original_source.id,
    }
}

/// Match a newly acquired recognized encounter for any personal cue owner.
pub(crate) fn encounter_match<'a>(
    state: &'a crate::simulation::SimulationState,
    actor: &str,
    life: u64,
    cue: &ObservedGoalCue,
    recognition: Option<EncounterRecognition<'_>>,
) -> Result<Option<ObservedMatch<'a>>, ExecutionError> {
    let GoalCueBinding::Encounter {
        subject_id,
        individual,
        first_episode,
        binding_source,
    } = &cue.binding
    else {
        return Ok(None);
    };
    if recognition.is_some_and(|received| received.subject_id != subject_id) {
        return Ok(None);
    }
    let Some(current) = episode(state, actor, subject_id) else {
        return Ok(None);
    };
    let revoked = |source: &str| state.experience.actor(actor)
        .is_some_and(|history| history.privacy.revoked(source));
    if current == first_episode.as_str()
        || !cue.awaiting(life, current)
        || revoked(binding_source)
        || revoked(individual)
    {
        return Ok(None);
    }
    let Some(seen) = sight(state, actor)?
        .map(|scope| scope.watch_sighting(subject_id, Some(individual)))
        .transpose()?
        .flatten()
        .filter(|seen| seen.subject == individual.as_str())
    else {
        return Ok(None);
    };
    let source = encounter_source(seen.identity);
    if revoked(source) {
        return Ok(None);
    }
    let (sequence, at) = if let Some(recognition) = recognition {
        (recognition.sequence, recognition.at)
    } else {
        current.split_once(':')
            .and_then(|(sequence, tail)| {
                let (at, _) = tail.split_once(':')?;
                Some((sequence.parse().ok()?, at.parse().ok()?))
            })
            .ok_or(ExecutionError::Invariant)?
    };
    Ok(Some(ObservedMatch {
        key: current,
        source,
        sequence,
        at,
    }))
}
