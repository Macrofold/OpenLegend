//! A cue references an actual retained private thought. Its data and
//! resume state belong to the actor, separate from physical work and goals.
use crate::execution::{CoreMutation, ExecutionError};
use crate::experience::{PersonalSourceKind, PersonalSourceRecord};
use crate::host::retained_size::{HeapBytes, heap_record};
use crate::host::ByteBudget;
use crate::simulation::SimulationState;
use crate::state::Entity;
use crate::text::JsText;
use super::goal_cues::{CueReception, ObservedGoalCue};
use super::review_timing::AdoptedTiming;
use serde::{Deserialize, Serialize};
use std::mem::size_of;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ThoughtReview {
    pub memory_id: String,
    pub(crate) source_revision: String,
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    pub(crate) source_sequence: u64,
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    life: u64,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    source_dependencies: Vec<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub first_at: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub every_seconds: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub observed: Option<ObservedGoalCue>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) timing: Option<AdoptedTiming>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub(crate) timing_sources: Vec<crate::experience::PersonalSourceRef>,
}
heap_record!(ThoughtReview { memory_id, source_revision, source_dependencies, observed, timing_sources });

impl ThoughtReview {
    pub(crate) fn valid(&self, now: f64) -> bool {
        crate::values::is_safe_record_id(&self.memory_id)
            && self.source_revision.len() == 64
            && self.source_revision.bytes().all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
            && self.source_dependencies.iter().all(|id| crate::values::is_safe_record_id(id))
            && (self.first_at.is_some() || self.observed.is_some() || self.timing.is_some())
            && self.first_at.is_none_or(|first| first.is_finite() && first >= 0.)
            && self.timing.is_none_or(|timing| timing.valid())
            && (self.timing.is_some() || self.timing_sources.is_empty())
            && self.timing_sources.iter().all(|source| source.validate())
            && self.every_seconds.is_none_or(|seconds| seconds.is_finite() && seconds > 0.
                && self.first_at.or(self.timing.and_then(|timing| timing.default_at))
                    .is_some_and(|first| (first + seconds).is_finite() && first + seconds > first))
            && self.observed.as_ref().is_none_or(|cue| cue.valid_saved(now, crate::identity::MAX_SAFE_INTEGER))
    }
    pub(crate) fn supported_timing(&self, state: &SimulationState, actor: &str) -> Option<AdoptedTiming> {
        self.timing.filter(|_| {
            state.experience.actor(actor).is_some_and(|history| {
                !self.timing_sources.iter().any(|source| history.privacy.revoked(&source.id))
            })
        })
    }
    pub(crate) fn review_times(&self, state: &SimulationState, actor: &str) -> (Option<f64>, Option<f64>) {
        let fallback = self.supported_timing(state, actor).and_then(|timing| timing.default_at);
        if self.every_seconds.is_some() && self.first_at.is_none() {
            (fallback, None)
        } else {
            (self.first_at, fallback)
        }
    }
    pub(crate) fn occurrence(&self, state: &SimulationState, actor: &str, at: f64) -> (Option<f64>, Option<f64>) {
        let (first, fallback) = self.review_times(state, actor);
        super::review_timing::occurrences(first, self.every_seconds, fallback, at)
    }
}

/// Find one cue in the actor's memory-ID order. Arming and current-format
/// loading maintain that order, so callers can borrow the row directly.
pub(crate) fn by_memory_id<'a>(reviews: &'a [ThoughtReview], id: &str) -> Option<&'a ThoughtReview> {
    let index = reviews
        .binary_search_by(|review| review.memory_id.as_str().cmp(id))
        .ok()?;
    Some(&reviews[index])
}

/// Walk only this witness's armed thoughts. Copy their cue list only when a
/// supported match changes it, and publish the updated occurrence once.
pub(super) fn receive(
    core: &mut CoreMutation<'_>, actor: &str, life: u64, received: CueReception<'_>, budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let Some(person) = core.state.physical.entities.get(actor).and_then(|entity| entity.actor.as_ref())
        .filter(|person| person.alive && person.controller == "npc") else { return Ok(()); };
    let recorded = &person.thought_reviews;
    let mut updated: Option<(_, crate::host::ByteReservation)> = None;
    for (index, review) in recorded.iter().enumerate() {
        let Some(cue) = review.observed.as_ref().filter(|cue| cue.armed()) else { continue; };
        let Some(seen) = received.matching(core.state, actor, life, cue)? else { continue; };
        if !eligible(core.state, actor, review) { continue; }
        if updated.is_none() {
            let hold = budget.reserve(recorded.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
            updated = Some((recorded.clone(), hold));
        }
        let (reviews, hold) = updated.as_mut().ok_or(ExecutionError::Invariant)?;
        hold.resize(hold.bytes().checked_add(seen.bytes().ok_or(ExecutionError::Capacity)?)
            .ok_or(ExecutionError::Capacity)?)?;
        reviews[index].observed.as_mut().ok_or(ExecutionError::Invariant)?.record(seen);
    }
    if let Some((reviews, _hold)) = updated {
        core.physical().set_thought_reviews(actor, reviews)?;
    }
    Ok(())
}

pub(crate) fn supported<'a>(
    state: &'a SimulationState, actor: &str, cue: &ThoughtReview,
) -> Option<&'a PersonalSourceRecord> {
    let history = state.experience.actor(actor)?;
    let source = history.collection(PersonalSourceKind::Memory).ok()?.resident_record(&cue.memory_id)?;
    (source.header().reference.revision == cue.source_revision && eligible(state, actor, cue))
        .then_some(source)
}

/// Wake metadata survives a body leaving resident memory. Cold details are
/// fetched only for a selected decision through the scoped source owner.
pub(crate) fn eligible(state: &SimulationState, actor: &str, cue: &ThoughtReview) -> bool {
    let Some(person) = state.physical.entities.get(actor).and_then(|entity| entity.actor.as_ref())
    else { return false; };
    let Some(history) = state.experience.actor(actor) else { return false; };
    let Ok(collection) = history.collection(PersonalSourceKind::Memory) else { return false; };
    person.alive && person.controller == "npc" && person.physical_life.unwrap_or(0) == cue.life
        && !history.privacy.revoked(&cue.memory_id)
        && !cue.source_dependencies.iter().any(|source| history.privacy.revoked(source))
        && match collection.get(&cue.memory_id) {
            Ok(record) => record.is_some_and(|record| record.header().reference.revision == cue.source_revision),
            Err(crate::experience::ExperienceError::Unavailable) => true,
            Err(_) => false,
        }
}

pub(crate) fn next_after(state: &SimulationState, actor: &Entity, at: f64) -> Option<f64> {
    actor.actor.as_ref()?.thought_reviews.iter()
        .filter_map(|review| review.occurrence(state, &actor.id, at).1.filter(|_| eligible(state, &actor.id, review)))
        .min_by(f64::total_cmp)
}

/// Withdraw only the observed alternative when a retained thought also has a
/// separate time to reconsider. Dropping its last cue leaves the thought itself.
pub(crate) fn withdraw_condition_support(
    core: &mut CoreMutation<'_>, actor: &str, affected: &indexmap::IndexSet<String>, budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let Some(person) = core.state.physical.entities.get(actor).and_then(|entity| entity.actor.as_ref())
    else { return Ok(()); };
    let lost = |review: &ThoughtReview| review.observed.as_ref().is_some_and(|cue| {
        cue.depends_on_condition_source(|id| affected.contains(id))
    });
    if !person.thought_reviews.iter().any(lost) {
        return Ok(());
    }
    let _held = budget.reserve(person.thought_reviews.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
    let mut reviews = person.thought_reviews.clone();
    reviews.retain_mut(|review| {
        if !lost(review) { return true; }
        review.observed = None;
        review.first_at.is_some() || review.timing.is_some()
    });
    core.physical().set_thought_reviews(actor, reviews)
}

/// Follow only canonical maintenance replacements of the deliberately retained
/// thought. Ordinary expiry may retire it. Neither path changes its occurrences.
#[derive(Default)]
pub(crate) struct RetainedThoughtChanges {
    pending: Option<(Vec<Option<ThoughtReview>>, crate::host::ByteReservation)>,
}

impl RetainedThoughtChanges {
    pub(crate) fn record(
        &mut self,
        state: &SimulationState,
        actor: &str,
        prior: &crate::experience::PersonalSourceRef,
        next: Option<&crate::experience::PersonalSourceHeader>,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        if prior.kind != PersonalSourceKind::Memory {
            return Ok(());
        }
        let Some(person) = state.physical.entities.get(actor).and_then(|entity| entity.actor.as_ref())
        else {
            return Ok(());
        };
        let Ok(index) = person.thought_reviews.binary_search_by(|cue| cue.memory_id.cmp(&prior.id))
        else {
            return Ok(());
        };
        let cue = &person.thought_reviews[index];
        if cue.life != person.physical_life.unwrap_or(0) || cue.source_revision != prior.revision {
            return Ok(());
        }
        // Only these two maintenance writers can attest that the unweakened
        // interpretation still contains the original words and literal references.
        let retained = next.filter(|header| header.reference.id == prior.id
            && header.impression.as_ref().is_some_and(|impression| !impression.weakened));
        if retained.is_some_and(|header| header.reference.revision == prior.revision) {
            return Ok(());
        }

        if self.pending.is_none() {
            // Fund one actor-local copy plus its compact output buffer. No
            // memory-body read or review-list clone for unrelated records.
            let output_bytes = person.thought_reviews.len().checked_mul(size_of::<Option<ThoughtReview>>())
                .ok_or(ExecutionError::Capacity)?;
            let bytes = person.thought_reviews.heap_bytes().and_then(|n| n.checked_add(output_bytes))
                .ok_or(ExecutionError::Capacity)?;
            let custody = budget.reserve(bytes)?;
            self.pending = Some((person.thought_reviews.iter().cloned().map(Some).collect(), custody));
        }
        let (rows, _) = self.pending.as_mut().ok_or(ExecutionError::Invariant)?;
        let row = &mut rows[index];
        if let Some(header) = retained {
            if let Some(cue) = row {
                cue.source_revision.clone_from(&header.reference.revision);
            }
        } else {
            *row = None;
        }
        Ok(())
    }

    pub(crate) fn commit(self, core: &mut CoreMutation<'_>, actor: &str) -> Result<(), ExecutionError> {
        if let Some((rows, _custody)) = self.pending {
            let mut retained = Vec::with_capacity(rows.len());
            retained.extend(rows.into_iter().flatten());
            core.physical().set_thought_reviews(actor, retained)?;
        }
        Ok(())
    }
}

impl CoreMutation<'_> {
    pub(crate) fn arm_thought_review(
        &mut self, actor: &str, memory_id: String, first_at: Option<f64>, every_seconds: Option<f64>,
        observed: Option<ObservedGoalCue>, timing: Option<AdoptedTiming>,
        timing_sources: &[crate::experience::PersonalSourceRef], budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        let Some(person) = self.state.physical.entities.get(actor).and_then(|entity| entity.actor.as_ref())
        else { return Err(ExecutionError::MissingActor); };
        if person.controller != "npc" { return Ok(false); }
        let Some(header) = self.state.experience.actor(actor)
            .and_then(|history| history.collection(PersonalSourceKind::Memory).ok())
            .and_then(|collection| collection.resident_record(&memory_id))
            .map(|record| record.header())
        else { return Ok(false); };
        let rule = &self.state.installed.occurrence_rules.value().response.thought;
        if header.source.as_deref() != Some(rule.source.as_str()) { return Ok(false); }
        let dependencies = &header.privacy_dependencies;
        let source_bytes = timing_sources.iter().try_fold(0usize, |size, source| {
            size.checked_add(size_of::<crate::experience::PersonalSourceRef>())?
                .checked_add(source.heap_bytes()?)
        }).ok_or(ExecutionError::Capacity)?;
        let source_bytes = source_bytes.checked_add(dependencies.heap_bytes().ok_or(ExecutionError::Capacity)?)
            .and_then(|bytes| bytes.checked_add(header.reference.revision.len())).ok_or(ExecutionError::Capacity)?;
        let _timing_custody = budget.reserve(source_bytes)?;
        let cue = ThoughtReview { memory_id, first_at, every_seconds, observed, timing,
            source_revision: header.reference.revision.clone(), source_sequence: header.sequence.unwrap_or(0),
            life: person.physical_life.unwrap_or(0), source_dependencies: dependencies.clone(),
            timing_sources: timing_sources.to_vec() };
        if !cue.valid(self.state.physical.header.sim_time) || supported(self.state, actor, &cue).is_none() {
            return Ok(false);
        }
        let recorded = &person.thought_reviews;

        let _build = budget.reserve(2 * (recorded.heap_bytes().ok_or(ExecutionError::Capacity)?
            + cue.heap_bytes().ok_or(ExecutionError::Capacity)? + size_of::<ThoughtReview>()))?;
        let mut reviews = recorded.iter().filter(|other| {
            other.memory_id != cue.memory_id && eligible(self.state, actor, other)
        }).cloned().collect::<Vec<_>>();
        reviews.push(cue);
        reviews.sort_unstable_by(|left, right| left.memory_id.cmp(&right.memory_id));
        self.physical().set_thought_reviews(actor, reviews)?;
        Ok(true)
    }
}

/// Decode only the already scoped retained receipt, in the private prompt
/// preparation. The caller admits the returned copy in its prompt custody.
pub(crate) fn personal_text(
    source: &PersonalSourceRecord, budget: &ByteBudget,
) -> Result<(JsText, crate::host::ByteReservation), ExecutionError> {
    #[derive(Deserialize)]
    struct Display { summary: JsText }
    let text = source.payload();
    let mut custody = budget.reserve(text.len().checked_mul(2).ok_or(ExecutionError::Capacity)?)?;
    let display: Display = serde_json::from_str(text).map_err(|_| ExecutionError::Invariant)?;
    custody.resize(display.summary.storage_bytes())?;
    Ok((display.summary, custody))
}
