//! One real listener's speech continuation. Recognition changes finish before
//! names are selected. No result here is an original, account or event receipt.

use super::*;
use crate::commands::SpeechTargetRole;
use crate::events::WorldEvent;
use crate::execution::{CoreMutation, ExecutionError};
use crate::experience::{
    Awareness, AwarenessReceivedFeatures, AwarenessRetentionClass, AwarenessSourceBody,
};
use crate::host::retained_size::{HeapBytes, heap_sum, map_storage};
use crate::language::{CollationAnswer, CollationRequest};
use crate::narration::{self, NativeText, SpeechDelivery, SpeechPresentationInput};
use crate::reception::{
    EventScalar, ExperienceModality, FeatureModality, Intelligibility, ObserverLife,
    PerceivedSpeech, SoundKind, SpeechAddressing, SpeechParticipant, SpeechPerception, TriggerKind,
};
use crate::state::Named;
use crate::worlds::base_observed::SpeechVolume;
use crate::worlds::base_recognition::{VoiceReception, VoiceReceptionPreparation};
use crate::worlds::{InstalledHearingDetail, InstalledPersonalNameReader};
use indexmap::IndexMap;

enum Phase {
    Voice(VoiceReceptionPreparation),
    Received(Option<VoiceReception>),
    Unreceived,
    Complete,
}
pub(crate) struct SpeechReceiverCursor {
    observer: ObserverLife,
    event_id: String,
    phase: Phase,
    reservation: ByteReservation,
}
pub(crate) enum SpeechReceiverStep<'a> {
    Language(&'a CollationRequest),
    Complete(Option<PreparedSpeechAwareness>),
}
fn capacity<T>(value: Result<T, SpeechError>) -> Result<T, ExecutionError> {
    value.map_err(|_| ExecutionError::Capacity)
}
fn data_text<'a>(event: &'a WorldEvent, field: &str) -> Option<&'a str> {
    match event.data.as_ref().and_then(|data| data.get(field)) {
        Some(EventScalar::Text(text)) => text.as_unicode(),
        _ => None,
    }
}

fn event_text<'a>(event: &'a WorldEvent, field: &str) -> Option<&'a crate::text::JsText> {
    match event.data.as_ref().and_then(|data| data.get(field)) {
        Some(EventScalar::Text(text)) => Some(text),
        _ => None,
    }
}

impl SpeechReceiverCursor {
    pub(crate) fn prepare(
        core: &CoreMutation<'_>,
        contacts: &SpeechContacts,
        observer_id: &str,
        event: &WorldEvent,
        language_binding: crate::geometry::GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        contacts
            .require_current(&core.state.physical)
            .map_err(|_| ExecutionError::Invariant)?;
        if event.actor_id.as_deref() != Some(contacts.source_id()) {
            return Err(ExecutionError::Invariant);
        }
        let observer = core
            .state
            .physical
            .entities
            .get(observer_id)
            .ok_or(ExecutionError::MissingActor)?;
        let sight = contacts
            .sight(observer_id)
            .ok_or(ExecutionError::Invariant)?;
        let own = observer_id == contacts.source_id();
        let exposure = contacts
            .exposure(observer_id)
            .ok_or(ExecutionError::Invariant)?;
        let visible = own || sight.seen(contacts.source_id()) == Some(true);
        let reservation = budget.reserve(size_of::<Self>() + observer_id.len() + event.id.len())?;
        let phase = if !own
            && (!observer.actor.as_ref().is_some_and(|actor| actor.alive)
                || (exposure.detail == InstalledHearingDetail::Undetected && !visible))
        {
            Phase::Unreceived
        } else if !own && exposure.detail != InstalledHearingDetail::Undetected {
            match exposure.clarity_margin_db {
                Some(clarity) => match VoiceReceptionPreparation::prepare(
                    &core.state.physical,
                    &core.state.reception,
                    &core.state.installed,
                    &core.state.experience,
                    observer_id,
                    contacts.source_id(),
                    event,
                    clarity,
                    Some(sight),
                    language_binding,
                    budget,
                )
                .map_err(ExecutionError::Received)?
                {
                    Some(preparation) => Phase::Voice(preparation),
                    None => Phase::Received(None),
                },
                None => Phase::Received(None),
            }
        } else {
            Phase::Received(None)
        };
        Ok(Self {
            observer: sight.observer().clone(),
            event_id: event.id.clone(),
            phase,
            reservation,
        })
    }

    pub(crate) fn language_request(&self) -> Option<&CollationRequest> {
        match &self.phase {
            Phase::Voice(preparation) => Some(preparation.comparisons()),
            _ => None,
        }
    }
    pub(crate) fn step<'a>(
        &'a mut self,
        core: &mut CoreMutation<'_>,
        contacts: &SpeechContacts,
        event: &WorldEvent,
        words: &SpeechWords,
        answer: Option<CollationAnswer>,
        budget: &ByteBudget,
    ) -> Result<SpeechReceiverStep<'a>, ExecutionError> {
        contacts
            .require_current(&core.state.physical)
            .map_err(|_| ExecutionError::Invariant)?;
        if self.event_id != event.id
            || event_text(event, "text") != Some(words.text())
            || core
                .state
                .physical
                .entities
                .get(&self.observer.actor_id)
                .and_then(|observer| observer.physical_life())
                != Some(self.observer.physical_life)
        {
            return Err(ExecutionError::Invariant);
        }
        if let Some(answer) = answer {
            let Phase::Voice(preparation) = std::mem::replace(&mut self.phase, Phase::Complete)
            else {
                return Err(ExecutionError::Invariant);
            };
            let voice = preparation.finish(core, &answer, budget)?;
            self.phase = Phase::Received(Some(voice));
        }
        if matches!(self.phase, Phase::Voice(_)) {
            let Phase::Voice(preparation) = &self.phase else {
                unreachable!()
            };
            return Ok(SpeechReceiverStep::Language(preparation.comparisons()));
        }
        match std::mem::replace(&mut self.phase, Phase::Complete) {
            Phase::Received(voice) => Ok(SpeechReceiverStep::Complete(assemble(
                core,
                contacts,
                &self.observer.actor_id,
                event,
                words,
                voice,
                budget,
            )?)),
            Phase::Unreceived => Ok(SpeechReceiverStep::Complete(None)),
            _ => Err(ExecutionError::Invariant),
        }
    }
}

fn from_personal(name: crate::worlds::base_knowledge::PersonalName<'_>) -> Named {
    Named {
        name: name.name.to_owned(),
        name_form: name.name_form.map(str::to_owned),
        indefinite_article: name.indefinite_article.map(str::to_owned),
    }
}
fn participant(name: &Named) -> SpeechParticipant {
    SpeechParticipant {
        name_at_time: name.name.clone(),
        name_form: name.name_form.clone(),
        indefinite_article: name.indefinite_article.clone(),
    }
}
fn named_identity(
    identity: &crate::worlds::InstalledObserverIdentity,
) -> Option<&crate::text::JsText> {
    identity
        .nickname
        .as_ref()
        .filter(|name| !name.is_empty())
        .or_else(|| (!identity.given_name.is_empty()).then_some(&identity.given_name))
}
const UNHEARD_TRANSCRIPT: &str = "[…]";

pub(crate) fn heard_segment(segment: &SpeechSegment) -> Option<&crate::text::JsText> {
    match segment {
        SpeechSegment::Heard { text } if !text.trim_is_empty() => Some(text),
        _ => None,
    }
}

/// An exact quote points inside a single intact heard segment, using offsets
/// in the listener's own transcript. No quote covers a substituted gap.
pub(crate) fn quoted_segments(
    segments: &[SpeechSegment],
) -> impl Iterator<Item = (usize, crate::experience::LiteralRange, &crate::text::JsText)> {
    let mut next = 0usize;
    segments
        .iter()
        .enumerate()
        .filter_map(move |(index, segment)| {
            let start = next;
            let units = match segment {
                SpeechSegment::Heard { text } => text.units_len(),
                SpeechSegment::Unintelligible => UNHEARD_TRANSCRIPT.encode_utf16().count(),
            };
            let end = start.checked_add(units)?;
            next = end.checked_add(1)?;
            heard_segment(segment)
                .map(|text| (index, crate::experience::LiteralRange { start, end }, text))
        })
}

fn transcript_size(segments: &[SpeechSegment]) -> Option<usize> {
    segments
        .iter()
        .try_fold(segments.len().saturating_sub(1), |bytes, segment| {
            bytes.checked_add(match segment {
                SpeechSegment::Heard { text } => text.storage_bytes(),
                SpeechSegment::Unintelligible => UNHEARD_TRANSCRIPT.len(),
            })
        })
}
fn transcript(segments: &[SpeechSegment], _bytes: usize) -> crate::text::JsText {
    let mut result = crate::text::JsText::default();
    for (index, segment) in segments.iter().enumerate() {
        if index > 0 {
            result.push_str(" ");
        }
        match segment {
            SpeechSegment::Heard { text } => result.push_text(text),
            SpeechSegment::Unintelligible => result.push_str(UNHEARD_TRANSCRIPT),
        }
    }
    result
}

fn prepare_personal_reference(
    words: &SpeechWords,
    speech: &PerceivedSpeech,
    name: &crate::text::JsText,
    budget: &ByteBudget,
    reservation: &mut ByteReservation,
) -> Option<usize> {
    use crate::speech::SpeechReferenceMatch;
    // The diagnostics count an unserved optional check independently of
    // a completed name-only or no-match result. No ordinary event fails.
    let checked = crate::profile_call!(
        SPEECH_REFERENCE,
        {
            match words
                .references()?
                .match_heard_reference(speech, name, budget)?
            {
                SpeechReferenceMatch::Passage(index) => {
                    if !matches!(
                        speech.segments.get(index),
                        Some(SpeechSegment::Heard { .. })
                    ) {
                        None
                    } else {
                        let bytes = map_storage::<String, EventScalar>(2)?.checked_add(
                            "speechChoiceoverheard-personal-referenceheardReferencePassage".len(),
                        )?;
                        reservation
                            .resize(reservation.bytes().checked_add(bytes)?)
                            .ok()?;
                        Some(Some(index))
                    }
                }
                SpeechReferenceMatch::NoMatch | SpeechReferenceMatch::NameOnly => Some(None),
            }
        },
        |checked: &Option<Option<usize>>| if checked.is_some() {
            crate::profile::Outcome::Completed
        } else {
            crate::profile::Outcome::Refused
        }
    );
    checked.flatten()
}

fn assemble(
    core: &mut CoreMutation<'_>,
    contacts: &SpeechContacts,
    observer_id: &str,
    event: &WorldEvent,
    words: &SpeechWords,
    voice: Option<VoiceReception>,
    budget: &ByteBudget,
) -> Result<Option<PreparedSpeechAwareness>, ExecutionError> {
    let own = observer_id == contacts.source_id();
    let sight = contacts
        .sight(observer_id)
        .ok_or(ExecutionError::Invariant)?;
    let exposure = contacts
        .exposure(observer_id)
        .ok_or(ExecutionError::Invariant)?;
    let detail = if own {
        InstalledHearingDetail::Clear
    } else {
        exposure.detail
    };
    let visible = own || sight.seen(contacts.source_id()) == Some(true);
    let perception = if own {
        SpeechPerception::SelfBody
    } else if detail == InstalledHearingDetail::Undetected {
        SpeechPerception::Seen
    } else {
        SpeechPerception::Heard
    };
    let observer = core
        .state
        .physical
        .entities
        .get(observer_id)
        .ok_or(ExecutionError::MissingActor)?;
    let understands = observer.understands_speech();
    let has_memory = observer.has_memory();
    if !understands {
        if perception == SpeechPerception::Seen {
            return Ok(None);
        }
        let Some(mut received) =
            prepare_sound_awareness(core, contacts, observer_id, event, budget)?
        else {
            return Ok(None);
        };
        let parts = voice.map(VoiceReception::into_parts);
        let source_subject = parts.as_ref().and_then(|parts| {
            parts
                .recognition
                .subject
                .as_ref()
                .or(parts.recognition.learned_subject.as_ref())
        });
        let reader = InstalledPersonalNameReader::prepare(
            &core.state.physical,
            &core.state.reception,
            &core.state.installed,
            &core.state.experience,
            observer_id,
        )
        .map_err(ExecutionError::Received)?;
        let source_id = if visible {
            Some(contacts.source_id())
        } else {
            parts
                .as_ref()
                .filter(|parts| parts.recognition.recognized)
                .and_then(|_| source_subject)
                .and_then(|subject| reader.observer_individual(subject))
                .and_then(|identity| identity.canonical_id.as_deref())
        };
        let growth = heap_sum([
            core.state
                .installed
                .occurrence_rules
                .value()
                .sound_event
                .len(),
            source_id.map_or(0, str::len),
            source_subject
                .map_or(Some(0), HeapBytes::heap_bytes)
                .ok_or(ExecutionError::Capacity)?,
        ])
        .ok_or(ExecutionError::Capacity)?;
        received.reservation.resize(
            received
                .reservation
                .bytes()
                .checked_add(growth)
                .ok_or(ExecutionError::Capacity)?,
        )?;
        received.awareness.event_type = Some(
            core.state
                .installed
                .occurrence_rules
                .value()
                .sound_event
                .clone(),
        );
        received
            .awareness
            .sound
            .as_mut()
            .ok_or(ExecutionError::Invariant)?
            .kind = Some(SoundKind::VoiceLike);
        received.awareness.recognized = parts
            .as_ref()
            .is_some_and(|parts| parts.recognition.recognized);
        if has_memory {
            if let Some(id) = source_id {
                received.awareness.source_id = Some(id.to_owned());
            }
            received.awareness.source_subject = source_subject.cloned();
        }
        received.awareness.entity_ids.clear();
        received.awareness.importance = event.importance.unwrap_or(
            core.state
                .installed
                .occurrence_rules
                .value()
                .sound_importance,
        );
        received.awareness.urgency = Some(
            event.urgency.unwrap_or(
                core.state
                    .installed
                    .occurrence_rules
                    .value()
                    .received_urgency,
            ),
        );
        received.awareness.trigger_kind = Some(TriggerKind::ObservedEvent);
        if let Some(parts) = parts {
            received.awareness.received_features = Some(AwarenessReceivedFeatures {
                modality: FeatureModality::Hearing,
                quality: parts.recognition.quality,
                family: parts.family,
                features: parts.features,
            });
            received.awareness.recognition = Some(parts.recognition);
            received.voice_reservation = Some(parts.reservation);
        }
        return Ok(Some(received));
    }

    let reader = InstalledPersonalNameReader::prepare(
        &core.state.physical,
        &core.state.reception,
        &core.state.installed,
        &core.state.experience,
        observer_id,
    )
    .map_err(ExecutionError::Received)?;
    let parts = voice.map(VoiceReception::into_parts);
    let learned_subject = parts.as_ref().and_then(|parts| {
        parts
            .recognition
            .subject
            .as_ref()
            .or(parts.recognition.learned_subject.as_ref())
    });
    let individual = learned_subject.and_then(|subject| reader.observer_individual(subject));
    let local_body = if visible {
        reader
            .current_body_local_subject(contacts.source_id())
            .map_err(ExecutionError::Received)?
    } else {
        None
    };
    let preferred_name = local_body
        .and_then(|subject| reader.observer_individual(subject))
        .and_then(named_identity);
    let individual_name = individual.and_then(named_identity);
    let speaker = if parts
        .as_ref()
        .is_some_and(|parts| parts.recognition.recognized)
        && individual.is_some()
    {
        let name = preferred_name.or(individual_name);
        Some(crate::worlds::base_knowledge::PersonalName {
            name: name
                .map(crate::text::TextRef::Text)
                .unwrap_or(crate::text::TextRef::Unicode(
                    &core.state.installed.name_rules.value().unidentified_voice,
                )),
            name_form: Some(if name.is_some() { "proper" } else { "count" }),
            indefinite_article: None,
        })
    } else if visible {
        Some(
            reader
                .observer_name(contacts.source_id())
                .map_err(ExecutionError::Received)?,
        )
    } else if individual.is_some() {
        Some(crate::worlds::base_knowledge::PersonalName {
            name: individual_name.map(crate::text::TextRef::Text).unwrap_or(
                crate::text::TextRef::Unicode(
                    &core.state.installed.name_rules.value().unidentified_voice,
                ),
            ),
            name_form: Some(if individual_name.is_some() {
                "proper"
            } else {
                "count"
            }),
            indefinite_article: None,
        })
    } else {
        None
    };
    let source_id = if visible {
        Some(contacts.source_id())
    } else {
        parts
            .as_ref()
            .filter(|parts| parts.recognition.recognized)
            .and(individual)
            .and_then(|identity| identity.canonical_id.as_deref())
    };
    let target = event.target_id.as_deref();
    let recipient = target.filter(|id| {
        perception != SpeechPerception::Seen
            && (own
                || *id == observer_id
                || (core.state.physical.entities.get(id).is_some() && sight.seen(id) == Some(true)))
    });
    let addressee = recipient
        .map(|id| {
            if own {
                reader.intended_addressee_name(
                    id,
                    if data_text(event, "targetRole") == Some("remembered") {
                        SpeechTargetRole::Remembered
                    } else {
                        SpeechTargetRole::Body
                    },
                )
            } else {
                reader.observer_name(id)
            }
        })
        .transpose()
        .map_err(ExecutionError::Received)?;
    let body_lease = if visible && !own {
        reader
            .current_body_grant(contacts.source_id())
            .map_err(ExecutionError::Received)?
    } else {
        None
    };
    let physical_life = core
        .state
        .physical
        .entities
        .get(contacts.source_id())
        .and_then(|source| source.physical_life())
        .unwrap_or(0);
    let listener = observer
        .world_position()
        .ok_or(ExecutionError::InvalidPosition)?;
    let direction = if !own && perception == SpeechPerception::Heard {
        crate::reception::acoustic_direction(
            core.state
                .physical
                .entities
                .get(contacts.source_id())
                .and_then(|source| source.world_position())
                .ok_or(ExecutionError::InvalidPosition)?,
            listener,
        )
    } else {
        None
    };
    let volume = match data_text(event, "volume").unwrap_or("normal") {
        "whisper" => SpeechVolume::Whisper,
        "normal" => SpeechVolume::Normal,
        "shout" => SpeechVolume::Shout,
        _ => return Err(ExecutionError::Invariant),
    };
    let appeal = (!own && perception == SpeechPerception::Heard)
        .then(|| data_text(event, "publicAppeal"))
        .flatten()
        .and_then(|id| core.state.installed.speech_action.value().public_appeal(id));
    let directions = (!own && perception == SpeechPerception::Heard).then(|| {
        data_text(event, "directions")
    }).flatten();
    let _directions = directions.map(|encoded| budget.reserve(
        std::mem::size_of::<crate::speech::SpokenDirections>() + encoded.len(),
    )).transpose()?;
    let directions = directions.and_then(|encoded| serde_json::from_str::<crate::speech::SpokenDirections>(encoded).ok())
        .filter(|place| place.valid(words.text().borrowed()) && place.observed_at <= event.at);
    let mut segments = match detail {
        InstalledHearingDetail::Clear => capacity(words.clear(budget))?,
        InstalledHearingDetail::Partial => {
            let key_bytes = 16 + 2 + event.id.len() + observer_id.len();
            let _key_guard = budget.reserve(key_bytes)?;
            capacity(words.partial(
                &format!(
                    "{}:{}:{}",
                    core.state.physical.header.seed, event.id, observer_id
                ),
                appeal.map(|appeal| appeal.required_terms()),
                directions.as_ref().map(|place| place.start..place.end),
                budget,
            ))?
        }
        _ => HeardSegments {
            ranges: Vec::new(),
            segments: Vec::new(),
            reservation: budget.reserve(size_of::<HeardSegments>())?,
            heard_terms: false,
            heard_directions: false,
        },
    };
    let volunteering =
        appeal.filter(|appeal| segments.heard_terms && appeal.can_supply(core.state, observer));
    let choice_bytes = volunteering
        .map_or(Some(0), |appeal| {
            map_storage::<String, EventScalar>(1)?
                .checked_add("speechChoice".len() + appeal.id.len())
        })
        .ok_or(ExecutionError::Capacity)?;
    let word_bytes = transcript_size(&segments.segments).ok_or(ExecutionError::Capacity)?;
    let name_bytes = |name: crate::worlds::base_knowledge::PersonalName<'_>| {
        name.name.storage_bytes()
            + name.name_form.map_or(0, str::len)
            + name.indefinite_article.map_or(0, str::len)
    };
    let names = speaker.map_or(0, name_bytes) + addressee.map_or(0, name_bytes);
    let text_bound = names
        .checked_mul(12)
        .and_then(|n| n.checked_add(word_bytes))
        .and_then(|n| n.checked_add(1024))
        .ok_or(ExecutionError::Capacity)?;
    let episodes = core
        .state
        .reception
        .perception_episodes
        .as_ref()
        .and_then(|root| root.get(observer_id));
    let episode_bytes = [source_id, recipient]
        .into_iter()
        .flatten()
        .try_fold(0usize, |bytes, id| {
            bytes.checked_add(
                episodes
                    .and_then(|episodes| episodes.get(id))
                    .map_or(0, String::len),
            )
        })
        .ok_or(ExecutionError::Capacity)?;
    let own_bytes = heap_sum([
        size_of::<PreparedSpeechAwareness>(),
        choice_bytes,
        text_bound.checked_mul(4).ok_or(ExecutionError::Capacity)?,
        event.id.len(),
        observer_id.len(),
        core.state
            .installed
            .occurrence_rules
            .value()
            .speech_event
            .len(),
        source_id
            .map_or(0, str::len)
            .checked_mul(5)
            .ok_or(ExecutionError::Capacity)?,
        recipient
            .map_or(0, str::len)
            .checked_mul(4)
            .ok_or(ExecutionError::Capacity)?,
        contacts.source_id().len(),
        body_lease.map_or(0, |(id, _)| id.len()),
        names.checked_mul(3).ok_or(ExecutionError::Capacity)?,
        learned_subject
            .map_or(Some(0), HeapBytes::heap_bytes)
            .ok_or(ExecutionError::Capacity)?,
        episode_bytes,
        2 * size_of::<String>(),
        map_storage::<String, String>(2).ok_or(ExecutionError::Capacity)?,
        event_text(event, "selfIntroduction").map_or(0, crate::text::JsText::storage_bytes),
    ])
    .ok_or(ExecutionError::Capacity)?;
    let report = directions.filter(|_| segments.heard_directions);
    let extra = report.as_ref().map_or(0, |report| {
        512 + event.id.len() * 3 + report.point.surface_id.len()
            + (words.text().storage_bytes() + word_bytes + names) * 4
    });
    let mut reservation = budget.reserve(own_bytes + extra)?;
    let reported_passage = report.as_ref().and_then(|report| {
        words.text().borrowed().slice(report.start..report.end)
    }).map(|passage| passage.trimmed().to_owned());
    let speaker = speaker.map(from_personal);
    let addressee = addressee.map(from_personal);
    let mut speech = PerceivedSpeech {
        map_reports: Vec::new(),
        self_voice: own.then(|| {
            observer.actor.as_ref().and_then(|body| body.voice_profile.as_ref())
                .map(|profile| profile.own_voice())
                .unwrap_or_else(|| crate::worlds::InstalledPlaybackVoice::unprofiled(observer_id))
                .role()
        }),
        perception,
        intelligibility: match detail {
            InstalledHearingDetail::Clear => Intelligibility::Clear,
            InstalledHearingDetail::Partial => Intelligibility::Partial,
            _ => Intelligibility::None,
        },
        segments: std::mem::take(&mut segments.segments),
        speaker: speaker.as_ref().map(participant),
        addressing: if perception == SpeechPerception::Seen {
            None
        } else {
            Some(if target.is_some() {
                SpeechAddressing::Directed
            } else {
                SpeechAddressing::Ambient
            })
        },
        addressee: addressee.as_ref().map(participant),
        delivery: (visible && perception != SpeechPerception::Seen).then_some(volume),
        direction,
        listener_position: listener,
        name_claim: None,
    };
    if let Some(introduction) = event_text(event, "selfIntroduction") {
        let name = introduction.trimmed();
        if speech
            .segments
            .iter()
            .any(|segment| matches!(segment,SpeechSegment::Heard{text} if text.contains(&name)))
        {
            speech.name_claim = Some(name);
        }
    }
    if !speech
        .segments
        .iter()
        .any(|segment| matches!(segment,SpeechSegment::Heard{text} if !text.trim_is_empty()))
    {
        speech.intelligibility = Intelligibility::None;
    }
    let target_id = if own {
        target
    } else {
        recipient.filter(|id| Some(*id) == target)
    };
    let addressed = !own && recipient == Some(observer_id);
    let personal_reference = if !own
        && !addressed
        && volunteering.is_none()
        && has_memory
        && observer
            .actor
            .as_ref()
            .is_some_and(|actor| actor.controller == "npc")
        && core
            .state
            .installed
            .speech_action
            .value()
            .overheard_reference_experiment
        && speech.perception == SpeechPerception::Heard
        && speech.intelligibility != Intelligibility::None
    {
        reader.self_proper_name().and_then(|name| {
            prepare_personal_reference(words, &speech, name, budget, &mut reservation)
        })
    } else {
        None
    };
    let mentions = &words.mentions;
    let words = transcript(&speech.segments, word_bytes);
    let presentation = narration::speech_presentation(SpeechPresentationInput {
        speaker: speaker.as_ref(),
        addressee: addressee.as_ref(),
        self_speaker: own,
        addressed,
        directed: speech.addressing == Some(SpeechAddressing::Directed),
        seen: perception == SpeechPerception::Seen,
        intelligibility: match speech.intelligibility {
            Intelligibility::None => narration::Intelligibility::None,
            Intelligibility::Partial => narration::Intelligibility::Partial,
            Intelligibility::Clear => narration::Intelligibility::Clear,
        },
        delivery: speech.delivery.map(|delivery| match delivery {
            SpeechVolume::Whisper => SpeechDelivery::Whisper,
            SpeechVolume::Normal => SpeechDelivery::Normal,
            SpeechVolume::Shout => SpeechDelivery::Shout,
        }),
        words: &words,
        second_person: false,
    });
    let received_directions = report.zip(reported_passage).map(|(report, label)| {
        let known_speaker = narration::heard_speaker_name(speaker.as_ref());
        // The received report has the speech occurrence's identity. The
        // speaker's remembered landmark and source keys are not transmitted.
        let id = event.id.clone();
        (crate::reception::EncounterExposure::Place {
            id: id.clone(),
            revision: 1,
            label: label.clone(),
            description: words.clone(),
            point: report.point,
            location_label: label,
            landmark_id: id,
            reported_by: Some(known_speaker),
            mechanism_fields: None,
        }, report.observed_at)
    });
    let mut entity_ids = Vec::with_capacity(2);
    for id in [source_id, recipient].into_iter().flatten() {
        if !entity_ids.iter().any(|existing| existing == id) {
            entity_ids.push(id.to_owned());
        }
    }
    let mut entity_episodes = IndexMap::with_capacity(2);
    for id in &entity_ids {
        if let Some(episode) = episodes.and_then(|episodes| episodes.get(id)) {
            entity_episodes.insert(id.clone(), episode.clone());
        }
    }
    let recognized = (visible
        && reader
            .recognizes_subject(contacts.source_id())
            .map_err(ExecutionError::Received)?)
        || parts
            .as_ref()
            .is_some_and(|parts| parts.recognition.recognized);
    let source_subject = learned_subject.cloned();
    let rules = core.state.installed.occurrence_rules.value();
    let importance = if perception == SpeechPerception::Seen
        || speech.intelligibility == Intelligibility::None
    {
        rules.unintelligible_speech_importance
    } else {
        event.importance.unwrap_or(rules.speech_importance)
    };
    let (exposure, direction_time) = received_directions
        .map_or((None, None), |(exposure, as_of)| (Some(exposure), Some(as_of)));
    let mut awareness = Awareness {
        retention_class: AwarenessRetentionClass::Memory,
        exposure,
        event_id: event.id.clone(),
        actor_id: observer_id.to_owned(),
        text: NativeText::Literal(presentation.description),
        content: Some(NativeText::Literal(words)),
        at: event.at,
        sequence: event.order.unwrap_or(event.sequence),
        event_type: Some(rules.speech_event.clone()),
        modality: if own {
            ExperienceModality::Internal
        } else if perception == SpeechPerception::Seen {
            ExperienceModality::Observed
        } else {
            ExperienceModality::Heard
        },
        recognized,
        intelligible: speech.intelligibility != Intelligibility::None,
        entity_ids,
        entity_episodes: Some(entity_episodes),
        importance,
        urgency: Some(event.urgency.unwrap_or(rules.received_urgency)),
        source_id: source_id.map(str::to_owned),
        target_id: target_id.map(str::to_owned),
        source_body: if own || body_lease.is_some() {
            Some(AwarenessSourceBody {
                entity_id: contacts.source_id().to_owned(),
                physical_life,
                lease_id: body_lease.map(|(id, _)| id.to_owned()),
            })
        } else {
            None
        },
        source_subject,
        speech: Some(speech),
        trigger_kind: Some(if own {
            TriggerKind::SelfEvent
        } else if perception == SpeechPerception::Seen {
            TriggerKind::ObservedEvent
        } else if addressed {
            TriggerKind::AddressedSpeech
        } else {
            TriggerKind::OverheardSpeech
        }),
        recognition: None,
        received_features: None,
        event_data: match (volunteering, personal_reference) {
            (Some(appeal), _) => Some(IndexMap::from([(
                "speechChoice".into(),
                EventScalar::Text(appeal.id.clone().into()),
            )])),
            (_, Some(passage)) => Some(IndexMap::from([
                (
                    "speechChoice".into(),
                    EventScalar::Text("overheard-personal-reference".into()),
                ),
                (
                    "heardReferencePassage".into(),
                    EventScalar::Number(passage as f64),
                ),
            ])),
            _ => None,
        },
        references: None,
        retention: None,
        change: None,
        observation: None,
        observations: None,
        sound: None,
        expires_at: None,
        source_receipt: None,
    };
    let installed = &core.state.installed;
    if let Some((at, relative)) = awareness.speech.as_ref().and_then(|speech| {
        installed.time_rules.spoken_clock_reading(
            speech, event.at, installed.status_policy.clock_offset_hours,
            &installed.status_policy.named_times,
        )
    }) {
        let offset = installed.status_policy.clock_offset_hours;
        let bounds = core.state.physical.entities.get(observer_id)
            .and_then(|receiver| installed.time_rules.personal_clock_seconds(receiver))
            .map(|width| {
                if relative {
                    let (from, through) = crate::worlds::InstalledTimeRules::personal_clock_bounds(event.at, width, offset);
                    let delay = at - event.at;
                    (from + delay, through + delay)
                } else {
                    (at, at)
                }
            });
        if let Some((from, through)) = bounds {
            let bytes = map_storage::<String, EventScalar>(
                awareness.event_data.as_ref().map_or(2, |data| 2 + data.len())
            ).and_then(|n| n.checked_add("spokenClockReading".len() + "spokenClockThrough".len()))
            .ok_or(ExecutionError::Capacity)?;
            reservation.resize(reservation.bytes().checked_add(bytes).ok_or(ExecutionError::Capacity)?)?;
            let extras = awareness.event_data.get_or_insert_with(Default::default);
            extras.insert("spokenClockReading".into(), EventScalar::Number(from));
            if through > from {
                extras.insert("spokenClockThrough".into(), EventScalar::Number(through));
            }
        }
    }

    if let Some(at) = direction_time {
        awareness.event_data.get_or_insert_with(Default::default)
            .insert("directionsObservedAt".into(), EventScalar::Number(at));
    }
    drop(speaker);
    drop(addressee);
    if has_memory && !mentions.items.is_empty() && !segments.ranges.is_empty() {
        reservation.resize(reservation.bytes() + mentions.items.len() * 1024)?;
        let reports = crate::geography::reports::receive(
            core,
            observer_id,
            &event.id,
            own,
            mentions,
            &segments.ranges,
            budget,
        )?;
        awareness
            .speech
            .as_mut()
            .ok_or(ExecutionError::Invariant)?
            .map_reports = reports;
    }
    let mut result = PreparedSpeechAwareness {
        awareness,
        reservation,
        voice_reservation: None,
        segments_reservation: Some(segments.reservation),
    };
    if let Some(parts) = parts {
        result.awareness.received_features = Some(AwarenessReceivedFeatures {
            modality: FeatureModality::Hearing,
            quality: parts.recognition.quality,
            family: parts.family,
            features: parts.features,
        });
        result.awareness.recognition = Some(parts.recognition);
        result.voice_reservation = Some(parts.reservation);
    }
    let actual = size_of::<PreparedSpeechAwareness>()
        .checked_add(
            result
                .awareness
                .heap_bytes()
                .ok_or(ExecutionError::Capacity)?,
        )
        .ok_or(ExecutionError::Capacity)?;
    let auxiliary = result
        .voice_reservation
        .as_ref()
        .map_or(0, ByteReservation::bytes)
        + result
            .segments_reservation
            .as_ref()
            .map_or(0, ByteReservation::bytes);
    if actual
        > result
            .reservation
            .bytes()
            .checked_add(auxiliary)
            .ok_or(ExecutionError::Capacity)?
    {
        return Err(ExecutionError::Capacity);
    }
    result.reservation.resize(
        actual
            .saturating_sub(auxiliary)
            .max(size_of::<PreparedSpeechAwareness>()),
    )?;
    Ok(Some(result))
}
