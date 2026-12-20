//! Owned prompt facts from exact current or archived personal records.
use super::{ByteBudget, ByteReservation, RuntimeError, RuntimeNpcRead, failure};
use crate::{
    capture::NpcHistoricalScope,
    commands::guard_input::{GuardFacing, RecentGuard},
    experience::{
        AwarenessSourceBody, PersonalSourceKind, PersonalSourceRef, acquired_speech,
        encoded_body_bound,
    },
    host::CapacityError,
    narration::NativeText,
    reception::{
        EncounterExposure, EventScalar, ExperienceModality, SpeechAddressing, SpeechParticipant,
        SpeechSegment, TriggerKind, combat_observation::ATTACK_CUE_EVENT,
    },
    simulation::SimulationState,
    text::JsText,
};
use serde::Deserialize;
use std::{mem::size_of, sync::Arc};

pub struct RuntimeNpcPersonalSources {
    ordinal: usize,
    personal: Vec<RuntimeNpcPersonalSource>,
    captures: Arc<Vec<crate::capture::PreparedNpcSources>>,
    pub unavailable_personal: Vec<usize>,
    scope: Arc<NpcHistoricalScope>,
    custody: ByteReservation,
}

pub struct RuntimeNpcPersonalSource {
    pub selection: usize,
    pub reference: PersonalSourceRef,
    pub value: RuntimeNpcPersonalFacts,
    activity_result: bool,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct RuntimeNpcPersonalFacts {
    pub event_id: Option<String>,
    pub event_type: Option<String>,
    pub modality: Option<String>,
    pub trigger_kind: Option<String>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer"
    )]
    pub sequence: Option<u64>,
    pub at: Option<f64>,
    pub to: Option<f64>,
    pub source_body: Option<AwarenessSourceBody>,
    pub speech: Option<RuntimeNpcPersonalSpeech>,
    pub text: Option<NativeText>,
    pub content: Option<NativeText>,
    pub summary: Option<JsText>,
    pub literal_references: Option<crate::experience::LiteralReferences>,
    event_data: Option<PersonalEventFacts>,
    exposure: Option<EncounterExposure>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct PersonalEventFacts {
    target_life: Option<EventScalar>,
    attribute_id: Option<EventScalar>,
    definition_version: Option<EventScalar>,
    spoken_clock_reading: Option<EventScalar>,
    spoken_clock_through: Option<EventScalar>,
}

impl RuntimeNpcPersonalFacts {
    pub fn spoken_clock_reading(&self) -> Option<f64> {
        match self.event_data.as_ref()?.spoken_clock_reading.as_ref()? {
            EventScalar::Number(at) => Some(*at),
            _ => None,
        }
    }
    pub fn spoken_clock_range(&self) -> Option<(f64, f64)> {
        let from = self.spoken_clock_reading()?;
        let through = match self.event_data.as_ref()?.spoken_clock_through {
            Some(EventScalar::Number(at)) => at,
            _ => from,
        };
        Some((from, through))
    }
}

/// A recently observed preparation directed at this NPC in their current
/// life. Only the original permitted personal rows can create this fact.
pub struct RuntimeNpcGuardThreat {
    scope: Arc<NpcHistoricalScope>,
    threat: RecentGuard,
    _custody: ByteReservation,
}

impl RuntimeNpcGuardThreat {
    pub(crate) fn for_receiver(
        &self,
        state: &SimulationState,
        actor: &str,
        life: Option<u64>,
    ) -> bool {
        self.scope.actor_id == actor
            && self.scope.still_permitted(state)
            && self.threat.current(state, actor, life)
    }

    pub(crate) fn facing(&self) -> GuardFacing<&str> {
        GuardFacing::Recent(RecentGuard {
            life: self.threat.life,
            observed_at: self.threat.observed_at,
            source: &self.threat.source,
        })
    }
}

#[derive(Deserialize)]
pub struct RuntimeNpcPersonalSpeech {
    #[serde(default, rename = "mapReports")]
    pub map_reports: Vec<crate::geography::MapReport>,
    pub speaker: Option<SpeechParticipant>,
    pub addressee: Option<SpeechParticipant>,
    pub addressing: Option<SpeechAddressing>,
    segments: Vec<SpeechSegment>,
}

impl RuntimeNpcPersonalSource {
    pub fn is_activity_result(&self) -> bool {
        self.activity_result
    }

    pub fn is_addressed_speech(&self) -> bool {
        self.reference.kind == PersonalSourceKind::Awareness
            && self.value.trigger_kind.as_deref() == Some(TriggerKind::AddressedSpeech.as_str())
    }

    pub fn is_heard_speech(&self) -> bool {
        self.value.speech.is_some()
            && self.value.modality.as_deref() == Some(ExperienceModality::Heard.as_str())
    }

    /// An acquired speech event can establish that someone spoke without
    /// supplying their words or identity.
    pub fn is_speech(&self, read: &RuntimeNpcRead) -> bool {
        self.reference.kind == PersonalSourceKind::Awareness
            && acquired_speech(
                self.value.event_type.as_deref(),
                self.value.speech.is_some(),
                &read.installed.occurrence_rules.value().speech_event,
            )
    }

    pub fn thought_place(&self) -> Option<&JsText> {
        if self.reference.kind != crate::experience::PersonalSourceKind::Awareness {
            return None;
        }
        crate::capture::npc_thoughts::place(self.value.exposure.as_ref()).map(|(_, label)| label)
    }

    /// Only intact, received speech segments can be quoted. Do not rebuild a
    /// quote from the display text, which may include a mask or a narrator.
    pub fn thought_quotations(&self) -> impl Iterator<Item = (usize, &JsText)> {
        let speech = (self.reference.kind == crate::experience::PersonalSourceKind::Awareness)
            .then_some(&self.value.speech)
            .and_then(Option::as_ref);
        speech
            .into_iter()
            .flat_map(|speech| speech.segments.iter().enumerate())
            .filter_map(|(ordinal, segment)| {
                crate::speech::heard_segment(segment).map(|text| (ordinal, text))
            })
    }
}

impl RuntimeNpcPersonalSources {
    pub fn ordinal(&self) -> usize { self.ordinal }
    /// The displayed rows retain their exact order and identity in this inventory.
    pub fn personal(&self) -> &[RuntimeNpcPersonalSource] { &self.personal }


    /// Reuse the already decoded, actually displayed original. Reflection and
    /// ordinary recall fitting share the seal on its owning source capture.
    pub fn remembered_condition<'a>(
        &'a self, row: usize, read: &RuntimeNpcRead, already_shown: &[&crate::reception::ConditionCue],
        budget: &ByteBudget,
    ) -> Result<Option<&'a crate::reception::ConditionCue>, RuntimeError> {
        let entry = self.personal.get(row).ok_or_else(|| failure("invalid condition evidence"))?;
        let value = &entry.value;
        let rules = &read.installed.observation_rules.value().conditions;
        if entry.reference.kind != crate::experience::PersonalSourceKind::Awareness
            || value.event_type.as_deref() != Some(rules.event_type.as_str())
            || value.modality.as_deref() != Some(ExperienceModality::Internal.as_str())
            || value.trigger_kind.as_deref() != Some(TriggerKind::SelfEvent.as_str())
        { return Ok(None); }
        let Some(fields) = &value.event_data else { return Ok(None); };
        let (Some(EventScalar::Text(id)), Some(EventScalar::Number(version))) =
            (&fields.attribute_id, &fields.definition_version) else { return Ok(None); };
        let Some(id) = id.as_unicode() else { return Ok(None); };
        if already_shown.iter().any(|cue| cue.id == id) { return Ok(None); }
        let record = &self.captures[self.ordinal].personal[row];
        let header = record.record.header();
        if header.evidence_source_id.as_deref() != Some(self.scope.actor_id.as_str())
            || !header.source_receipt.as_ref().is_some_and(|receipt|
                receipt.actor_id == self.scope.actor_id && receipt.physical_life == self.scope.physical_life)
            || read.historical_scope.actor_id != self.scope.actor_id
            || read.historical_scope.physical_life != self.scope.physical_life
        { return Ok(None); }
        if record.condition.get().is_none() {
            let felt = crate::conditions::remembered_condition(
                &read.installed, read.nourishment_profile, id, *version, header,
                record.through.as_ref().map(|parent| &parent.header().reference), budget,
            );
            match felt {
                Ok(Some(felt)) => { let _ = record.condition.set(felt); }
                Ok(None) | Err(crate::execution::ExecutionError::Capacity) => return Ok(None),
                Err(error) => return Err(failure(error)),
            }
        }
        Ok(record.condition.get().map(|felt| &felt.cue))
    }

    pub fn admitted_bytes(&self) -> usize {
        self.custody.bytes()
    }

    /// Find the newest selected attack preparation the actor observed as its
    /// target. Return its row so an offered guard can keep that proof visible.
    pub fn guard_threat(
        &self,
        required: &[usize],
        budget: &ByteBudget,
    ) -> Result<Option<(usize, RuntimeNpcGuardThreat)>, CapacityError> {
        let life = self.scope.physical_life;
        let Some((row, observed_at, source)) = required
            .iter()
            .filter_map(|&row| self.personal.get(row).map(|source| (row, source)))
            .filter(|(_, source)| {
                source.reference.kind == crate::experience::PersonalSourceKind::Awareness
            })
            .filter(|(_, source)| {
                let value = &source.value;
                value.event_type.as_deref() == Some(ATTACK_CUE_EVENT)
                    && value.modality.as_deref() == Some(ExperienceModality::Observed.as_str())
                    && value.trigger_kind.as_deref() == Some(TriggerKind::DirectedAction.as_str())
                    && matches!(
                        value.event_data.as_ref().and_then(|data| data.target_life.as_ref()),
                        Some(EventScalar::Number(target_life)) if *target_life == life as f64
                    )
            })
            .filter_map(|(row, source)| Some((row, source.value.at?, source.reference.id.as_str())))
            .filter(|(_, at, _)| *at <= self.scope.at)
            .max_by(|(_, a, _), (_, b, _)| a.total_cmp(b))
        else {
            return Ok(None);
        };
        let custody = budget.reserve(source.len())?;
        Ok(Some((
            row,
            RuntimeNpcGuardThreat {
                scope: Arc::clone(&self.scope),
                threat: RecentGuard {
                    life,
                    observed_at,
                    source: source.to_owned(),
                },
                _custody: custody,
            },
        )))
    }
}

impl RuntimeNpcRead {
    /// A selected prior inspection can describe the item even after it leaves
    /// view. A matching installed definition supplies the category name.
    pub fn thought_inspection<'a>(
        &'a self,
        entry: &'a RuntimeNpcPersonalSource,
    ) -> Option<(&'a JsText, Option<&'a crate::state::Named>)> {
        use crate::capture::npc_thoughts::{inspected_category, inspection};

        if entry.reference.kind != crate::experience::PersonalSourceKind::Awareness {
            return None;
        }
        let (_, definition, label) = inspection(entry.value.exposure.as_ref())?;
        let category = inspected_category(&self.installed, definition).map(|item| &item.named);
        Some((label, category))
    }

    /// Reuse an original personal read after its private source candidate
    /// has been cancelled. Its accepted cut, body and access witnesses are
    /// unchanged. The host calls this only after cleaning up this exact key.
    pub fn release_abandoned_source_candidate(
        &mut self,
        key: crate::host::CandidateKey,
    ) -> Result<(), RuntimeError> {
        if self.candidate_key.is_some_and(|active| active != key) {
            return Err(failure("NPC source preparation has a different owner"));
        }
        self.candidate_key = None;
        Ok(())
    }

    /// Drop the unissued personal inventory that could not be decoded. It
    /// grants no receipt lease, and a shared inventory stays with its reader.
    pub fn discard_unissued_personal_sources(&mut self) -> Result<(), RuntimeError> {
        if self.candidate_key.is_some() {
            return Err(failure("NPC source preparation is active"));
        }
        let sources = Arc::get_mut(&mut self.sources)
            .ok_or_else(|| failure("NPC sources are already issued"))?;
        if sources
            .last()
            .is_none_or(|source| !source.receipts.is_empty())
        {
            return Err(failure("NPC personal-only sources are unavailable"));
        }
        sources.pop();
        Ok(())
    }

    /// Decode only the selected personal bodies at their stored JSON boundary.
    /// The result independently owns its prompt text while a binding consumes
    /// the read. Source validity, selected ordinals and leases stay with that read.
    pub fn personal_sources(
        &self,
        budget: &ByteBudget,
    ) -> Result<RuntimeNpcPersonalSources, RuntimeError> {
        let ordinal = self
            .sources
            .len()
            .checked_sub(1)
            .ok_or_else(|| failure("NPC sources are unavailable"))?;
        let sources = &self.sources[ordinal];
        let bytes = sources
            .personal
            .len()
            .checked_mul(size_of::<RuntimeNpcPersonalSource>())
            .and_then(|rows| {
                rows.checked_add(
                    sources
                        .unavailable_personal
                        .len()
                        .checked_mul(size_of::<usize>())?,
                )
            })
            .ok_or(CapacityError)?;
        let bytes = sources.personal.iter().try_fold(bytes, |bytes, source| {
            let reference = &source.record.header().reference;
            let decoded = encoded_body_bound(source.record.payload()).map_err(|_| CapacityError)?;
            bytes
                .checked_add(decoded)
                .and_then(|bytes| bytes.checked_add(reference.id.len()))
                .and_then(|bytes| bytes.checked_add(reference.revision.len()))
                .ok_or(CapacityError)
        })?;
        let custody = budget.reserve(bytes)?;
        let mut personal = Vec::new();
        personal
            .try_reserve_exact(sources.personal.len())
            .map_err(|_| CapacityError)?;
        for source in &sources.personal {
            let header = source.record.header();
            personal.push(RuntimeNpcPersonalSource {
                selection: source.selection,
                reference: header.reference.clone(),
                value: serde_json::from_str(source.record.payload()).map_err(failure)?,
                activity_result: header.is_activity_result(),
            });
        }
        Ok(RuntimeNpcPersonalSources {
            ordinal,
            captures: Arc::clone(&self.sources),
            personal,
            unavailable_personal: sources.unavailable_personal.clone(),
            scope: Arc::clone(&sources.scope),
            custody,
        })
    }
}
