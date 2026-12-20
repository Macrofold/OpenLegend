//! Permitted non-speech occurrence projection. Unknown routing IDs receive no
//! names or facts; recording/attention eligibility is checked before rendering.
use super::*;
use crate::activity::EventActivity;
use crate::attention::{AccountRecordingInput, RecordingInput, RecordingReason, RecordingSource};
use crate::execution::{CoreMutation, ExecutionError};
use crate::experience::{
    Awareness, AwarenessRetentionClass, ExperienceRetention, OutwardChange, RetentionReason,
};
use crate::host::retained_size::{HeapBytes, heap_sum, map_storage};
use crate::host::{ByteBudget, ByteReservation};
use crate::narration::NativeText;
use crate::native_controller::{ProjectileReception, projectile_reception};
use crate::projectile::{ProjectileFlight, ReleaseWatch, ReleaseWitness};
use crate::reception::{
    CurrentBodyReadScope, EventScalar, ExperienceModality, ObservationOrigin, ParticipantDetection,
    ProjectileAttacker, ReferenceRole, SensoryFacet, SightResults, TriggerKind,
    attended_event_participants, prepare_event_observation,
};
use crate::worlds::InstalledPersonalNameReader;
use indexmap::{IndexMap, IndexSet};
use std::mem::size_of;
pub(super) struct Receiver {
    pub actor_id: String,
    pub modality: ExperienceModality,
    pub native_contact: bool,
    pub require_target_sight: bool,
}
pub(super) struct PreparedEventAwareness {
    pub awareness: Awareness,
    pub reservation: ByteReservation,
    pub recording: RecordingReason,
}
fn truth(data: Option<&IndexMap<String, EventScalar>>, key: &str) -> bool {
    matches!(
        data.and_then(|data| data.get(key)),
        Some(EventScalar::Boolean(true))
    )
}

fn shooter_detection(
    core: &CoreMutation<'_>,
    observer: &str,
    flight: &ProjectileFlight,
) -> Result<Option<ParticipantDetection>, ExecutionError> {
    let state = &core.state;
    let Some(scope) = CurrentBodyReadScope::prepare(
        &state.reception,
        &state.physical.entities,
        &state.installed,
        &state.experience,
        &crate::worlds::InstalledEvidenceMeaning,
        observer,
    )
    .map_err(ExecutionError::Received)?
    else {
        return Ok(None);
    };
    let Some(body) = scope.native_body(&flight.source_id).map_err(ExecutionError::Received)?
    else {
        return Ok(None);
    };
    Ok(scope
        .participant_detection(body)
        .map_err(ExecutionError::Received)?
        .filter(|detection| detection.physical_life == flight.source_life))
}

/// Release support names one observer life and one continuous shooter track
/// on this exact flight. A known shooter or a visible impact alone grants no
/// sight question about that shooter and no attributed contact.
pub(super) fn contact_shooter<'a>(
    core: &CoreMutation<'_>,
    flight: &'a ProjectileFlight,
    observer: &str,
) -> Result<Option<&'a str>, ExecutionError> {
    let Some(watch) = &flight.release_watch else {
        return Ok(None);
    };
    let Some(witness) = watch.witnesses.get(observer) else {
        return Ok(None);
    };
    let state = &core.state;
    if state.physical.entities.get(observer).and_then(|body| body.physical_life())
        != Some(witness.life)
        || state.experience.actor(observer).is_none_or(|history| {
            history.privacy.revoked(&watch.event_id)
                || history.privacy.revoked(&witness.observation_id)
        })
        || !state.physical.entities.get(&flight.source_id).is_some_and(|body| {
            body.physical_life() == Some(flight.source_life)
                && body.actively_participates()
                && body.actor.as_ref().is_some_and(|actor| actor.alive)
        })
        || shooter_detection(core, observer, flight)? != Some(witness.shooter_detection)
    {
        return Ok(None);
    }
    Ok(Some(&flight.source_id))
}

/// Retain positive launch-point sight only alongside the receiver's acquired
/// release and its own shooter track. The bindings expire with the flight.
pub(super) fn retain_projectile_release(
    core: &mut CoreMutation<'_>,
    event: &WorldEvent,
    visibility: &[SightResults],
    acquired: &[Awareness],
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let Some(ProjectileReception::Release(flight)) = projectile_reception(core, event)
    else {
        return Ok(());
    };
    let mut custody = budget.reserve(size_of::<ReleaseWatch>() + event.id.len() + flight.id.len())?;
    let mut witnesses = IndexMap::new();
    // Acquired entries preserve receiver order and may omit receivers.
    let mut visibility = visibility.iter();
    for awareness in acquired {
        let sight = visibility
            .find(|sight| sight.observer().actor_id == awareness.actor_id)
            .ok_or(ExecutionError::Invariant)?;
        if sight.point_seen() != Some(true) {
            continue;
        }
        let observer = sight.observer();
        let Some(observation) = awareness.observation.as_ref().filter(|observation| {
            &observation.observer == observer
                && matches!(&observation.origin, ObservationOrigin::Occurrence { event_id, .. }
                    if event_id == &event.id)
        }) else {
            continue;
        };
        let Some(shooter_detection) = observation.facets.iter().find_map(|facet| {
            let SensoryFacet::Event {
                event_type,
                modality: ExperienceModality::Observed,
                references,
                participants,
                ..
            } = &facet.value
            else {
                return None;
            };
            if event_type != &event.event_type {
                return None;
            }
            let ordinal = references.iter().position(|reference| {
                reference.role == ReferenceRole::Actor && reference.id == flight.source_id
            })?;
            participants
                .as_ref()?
                .iter()
                .find(|participant| usize::try_from(participant.reference_ordinal) == Ok(ordinal))?
                .live_detection
                .filter(|detection| detection.physical_life == flight.source_life)
        }) else {
            continue;
        };
        custody.resize(
            heap_sum([
                custody.bytes(),
                observer.actor_id.len(),
                observation.id.len(),
                map_storage::<String, ReleaseWitness>(1).ok_or(ExecutionError::Capacity)?,
            ])
            .ok_or(ExecutionError::Capacity)?,
        )?;
        witnesses.try_reserve_exact(1).map_err(|_| ExecutionError::Capacity)?;
        witnesses.insert(
            observer.actor_id.clone(),
            ReleaseWitness {
                life: observer.physical_life,
                observation_id: observation.id.clone(),
                shooter_detection,
            },
        );
    }
    if !witnesses.is_empty() {
        let id = flight.id.clone();
        core.physical().set_projectile_release_watch(
            &id,
            ReleaseWatch {
                event_id: event.id.clone(),
                witnesses,
            },
            custody,
        )?;
    }
    Ok(())
}

pub(super) fn prepare_receiver_awareness(
    core: &mut CoreMutation<'_>,
    event: &WorldEvent,
    receiver: &Receiver,
    sight: Option<&SightResults>,
    activity: Option<&EventActivity>,
    budget: &ByteBudget,
) -> Result<Option<PreparedEventAwareness>, ExecutionError> {
    let installed = std::sync::Arc::clone(&core.state.installed);
    let law = installed.account_law();
    let projectile = projectile_reception(core, event);
    let own_projectile_contact = core.shooter_witnessed_contact(event)
        && matches!(projectile, Some(ProjectileReception::Contact(flight))
            if flight.source_id == receiver.actor_id
                && sight.is_some_and(|sight| sight.observer().physical_life == flight.source_life));
    let own = event.actor_id.as_deref() == Some(&receiver.actor_id) || own_projectile_contact;
    let trigger = if truth(event.data.as_ref(), "acquisition") {
        TriggerKind::ObservedEvent
    } else if own {
        TriggerKind::SelfEvent
    } else if event.target_id.as_deref() == Some(&receiver.actor_id) {
        TriggerKind::DirectedAction
    } else {
        TriggerKind::ObservedEvent
    };
    let exposure_kind = event.exposure.as_ref().map(|exposure| match exposure {
        crate::reception::EncounterExposure::Place { .. } => "place",
        crate::reception::EncounterExposure::InventoryItem { .. } => "inventory-item",
    });
    if truth(event.data.as_ref(), "acquisition")
        && event.scope == Some(EventScope::Private)
        && own
        && law.recording_reason(RecordingInput {
            source: RecordingSource::Awareness,
            event_type: Some(&event.event_type),
            modality: Some(receiver.modality.as_str()),
            trigger_kind: Some(trigger.as_str()),
            own: true,
            has_exposure: event.exposure.is_some(),
            exposure_kind,
            consequence: false,
        }) == RecordingReason::None
    {
        return Ok(None);
    }
    let references = event
        .narration
        .as_ref()
        .map_or(0, |narration| narration.parts.len())
        .checked_add(event.data.as_ref().map_or(0, IndexMap::len))
        .and_then(|n| {
            let with_attacker = own_projectile_contact
                || sight.is_some_and(|sight| sight.point_seen() == Some(true));
            n.checked_add(2 + usize::from(with_attacker))
        })
        .ok_or(ExecutionError::Capacity)?;
    let _preparation = budget.reserve(
        heap_sum([
            event
                .heap_bytes()
                .ok_or(ExecutionError::Capacity)?
                .checked_mul(3)
                .ok_or(ExecutionError::Capacity)?,
            references
                .checked_mul(
                    size_of::<(&str, crate::reception::ReferenceRole)>() + size_of::<&str>(),
                )
                .ok_or(ExecutionError::Capacity)?,
            map_storage::<&str, bool>(references.checked_mul(2).ok_or(ExecutionError::Capacity)?)
                .ok_or(ExecutionError::Capacity)?,
        ])
        .ok_or(ExecutionError::Capacity)?,
    )?;
    // A shooter who saw this impact knows their own role without a sight
    // query about themselves. Everyone else needs their own release proof,
    // continuous shooter track and fresh sight of both shooter and impact.
    let (shooter, _shooter_storage) = if let Some(ProjectileReception::Contact(flight)) = projectile
        && (own_projectile_contact
            || sight.is_some_and(|sight| {
                sight.point_seen() == Some(true) && sight.seen(&flight.source_id) == Some(true)
            }) && contact_shooter(core, flight, &receiver.actor_id)?.is_some())
    {
        // The received ID must outlive this physical read. Native encounter
        // intake can mutate receiver state before we render the observation.
        let id = &flight.source_id;
        let storage = budget.reserve(id.len())?;
        (Some((id.to_owned(), flight.source_life)), Some(storage))
    } else {
        (None, None)
    };
    let projectile_attacker = shooter.as_ref()
        .zip(installed.occurrence_rules.value().ranged.as_ref())
        .map(|((id, life), words)| ProjectileAttacker {
            id,
            life: *life,
            clause: &words.contact_source,
        });
    let selection = prepare_event_observation(
        &core.state.physical.entities,
        event,
        &receiver.actor_id,
        installed.event_disclosure.value(),
        receiver.native_contact,
        receiver.require_target_sight,
        sight,
        projectile_attacker,
    )
    .map_err(|_| ExecutionError::Invariant)?;
    let target = receiver.actor_id.as_str();
    let rules = installed.occurrence_rules.value();
    if selection.target_id() == Some(target) {
        use crate::combat_encounters::{HostileKind, receive};
        let struck = crate::native_controller::contact_result_action(core, event);
        let contact = event.event_type == rules.projectile_contact_event
            || struck.is_some()
                && installed.event_disclosure.value().felt_target(event) == Some(target);
        let directed = selection.source_id() != Some(target)
            && (struck.is_some() && selection.event_type() == event.event_type
                || rules
                    .ranged
                    .as_ref()
                    .is_some_and(|ranged| selection.event_type() == ranged.shot_released));
        if (contact || directed)
            && installed
                .body_policy
                .as_ref()
                .and_then(|body| body.value().combat.as_ref())
                .is_some_and(|combat| combat.encounters.is_some())
            && core.state.physical.entities.get(target).is_some_and(|entity| {
                entity.actively_participates()
                    && entity.actor.as_ref().is_some_and(|actor| actor.alive)
            })
        {
            // Receiving is authoritative even when retention later omits the
            // account. The notice borrows no identifying source from the event.
            core.physical().note_attack_mode(
                target,
                &event.id,
                crate::state::AttackModeNoticeKind::PersonallyExperiencedAssault,
            )?;
        }
        let cue = selection.event_type() == crate::reception::combat_observation::ATTACK_CUE_EVENT;
        let kind = if contact {
            Some(HostileKind::Contact)
        } else if cue {
            Some(HostileKind::Preparation)
        } else if directed && struck.is_some() {
            Some(HostileKind::Attempt)
        } else if directed {
            Some(HostileKind::Release)
        } else {
            None
        };
        if let Some(kind) = kind {
            let source = if event.event_type == rules.projectile_contact_event {
                selection.attacker_id()
            } else {
                selection.source_id()
            }.filter(|id| cue || sight.and_then(|answer| answer.seen(id)) == Some(true));
            receive(core, target, event, kind, source, struck, budget)?;
        }
    }
    // The exact, private attack cue was already checked against its active
    // observation receipt by the occurrence owner. Preserve a real choice's
    // account independently of the event's authored importance.
    let witness_help = trigger == TriggerKind::ObservedEvent
        && event.scope == Some(EventScope::Private)
        && selection.event_type() == crate::reception::combat_observation::ATTACK_CUE_EVENT
        && matches!(event.audience.as_slice(), [observer] if observer == target)
        && matches!(
            event.data.as_ref().and_then(|data| data.get("witnessHelp")),
            Some(EventScalar::Text(value)) if value.as_unicode() == Some("warn-observed-target")
        );
    let reason = if witness_help {
        RecordingReason::Required
    } else {
        law.recording_reason(RecordingInput {
            source: RecordingSource::Awareness,
            event_type: Some(selection.event_type()),
            modality: Some(receiver.modality.as_str()),
            trigger_kind: Some(trigger.as_str()),
            own: selection.source_id() == Some(&receiver.actor_id)
                || trigger == TriggerKind::SelfEvent,
            has_exposure: event.exposure.is_some(),
            exposure_kind,
            consequence: matches!(
                trigger,
                TriggerKind::SelfEvent | TriggerKind::DirectedAction
            ),
        })
    };
    let ids = selection
        .references()
        .iter()
        .map(|(id, _)| *id)
        .collect::<Vec<_>>();
    if reason == RecordingReason::None
        && !crate::native_controller::event_reception_needed(core, event, &receiver.actor_id)?
        && !attended_event_participants(core, &receiver.actor_id, &ids, event.at, budget)?
    {
        return Ok(None);
    }
    let reader = InstalledPersonalNameReader::prepare(
        &core.state.physical,
        &core.state.reception,
        installed.as_ref(),
        &core.state.experience,
        &receiver.actor_id,
    )?;
    let acquired = match event.exposure.as_ref() {
        Some(crate::reception::EncounterExposure::InventoryItem { id, label, .. })
            if own && event.scope == Some(EventScope::Private)
                && truth(event.data.as_ref(), "acquisition")
                && selection.target_id() == Some(id.as_str()) =>
        {
            Some((id.as_str(), crate::worlds::base_knowledge::PersonalName {
                name: label.into(), name_form: None, indefinite_article: None,
            }))
        }
        _ if own && truth(event.data.as_ref(), "descriptive")
            && event.event_type == installed.occurrence_rules.value().response.expression.event_type =>
        {
            // The sender can name their currently accessible item even when
            // it is in a bag. Other witnesses use normal external reception.
            selection.target_id().map(|id| {
                crate::install::owned_by(
                    &core.state.physical, &installed.retained, &receiver.actor_id, id,
                ).map(|item| item.map(|item| (id, item.named.into())))
            }).transpose()?.flatten()
        }
        _ => None,
    };
    let names = reader.capture_names_with_acquisition(&ids, acquired, budget)?;
    let projected = selection
        .materialization_bound(&names)
        .map_err(|_| ExecutionError::Capacity)?;
    let mut bytes = heap_sum([
        size_of::<PreparedEventAwareness>() + size_of::<Awareness>(),
        projected.checked_mul(3).ok_or(ExecutionError::Capacity)?,
        event
            .exposure
            .heap_bytes()
            .ok_or(ExecutionError::Capacity)?,
        event.id.len(),
        receiver.actor_id.len(),
        map_storage::<String, String>(ids.len().checked_mul(2).ok_or(ExecutionError::Capacity)?)
            .ok_or(ExecutionError::Capacity)?,
        ids.len()
            .checked_mul(size_of::<String>())
            .ok_or(ExecutionError::Capacity)?,
    ])
    .ok_or(ExecutionError::Capacity)?;
    for id in &ids {
        bytes = heap_sum([
            bytes,
            id.len().checked_mul(2).ok_or(ExecutionError::Capacity)?,
            core.state
                .reception
                .perception_episodes
                .as_ref()
                .and_then(|owners| owners.get(&receiver.actor_id))
                .and_then(|episodes| episodes.get(*id))
                .map_or(0, String::len),
        ])
        .ok_or(ExecutionError::Capacity)?;
    }
    let reservation = budget.reserve(bytes)?;
    let recognized = selection.event_type() != installed.occurrence_rules.value().contact_event
        && selection
            .source_id()
            .map(|id| reader.recognizes_subject(id))
            .transpose()?
            .unwrap_or(false);
    let perceived = selection
        .materialize(&names)
        .map_err(|_| ExecutionError::Invariant)?;
    let mut entity_ids = IndexSet::new();
    entity_ids
        .try_reserve(perceived.references.len())
        .map_err(|_| ExecutionError::Capacity)?;
    for reference in &perceived.references {
        entity_ids.insert(reference.id.clone());
    }
    let entity_ids = entity_ids.into_iter().collect::<Vec<_>>();
    let mut entity_episodes = IndexMap::new();
    entity_episodes
        .try_reserve(entity_ids.len())
        .map_err(|_| ExecutionError::Capacity)?;
    for id in &entity_ids {
        if let Some(episode) = core
            .state
            .reception
            .perception_episodes
            .as_ref()
            .and_then(|owners| owners.get(&receiver.actor_id))
            .and_then(|episodes| episodes.get(id))
        {
            entity_episodes.insert(id.clone(), episode.clone());
        }
    }
    let own = perceived.source_id.as_deref() == Some(receiver.actor_id.as_str())
        || trigger == TriggerKind::SelfEvent;
    let retention = (reason != RecordingReason::None).then(|| ExperienceRetention {
        reason: if event.exposure.is_some() {
            RetentionReason::Deliberate
        } else {
            RetentionReason::Consequence
        },
        after_release: law.account_after_release(AccountRecordingInput {
            source: RecordingSource::Awareness,
            own,
            event_type: Some(&perceived.event_type),
            activity: activity
                .filter(|activity| activity.actor_id() == receiver.actor_id)
                .map(EventActivity::context),
        }),
        required: (reason == RecordingReason::Required).then_some(true),
        receipt: None,
    });
    let content = match perceived.event_data.get("text") {
        Some(EventScalar::Text(text)) => NativeText::Literal(text.clone()),
        _ => perceived.text.clone(),
    };
    let change = if truth(event.data.as_ref(), "acquisition") {
        match event.data.as_ref().and_then(|data| data.get("change")) {
            Some(EventScalar::Text(value)) => match value.as_unicode() {
                Some("onset") => Some(OutwardChange::Onset),
                Some("detail") => Some(OutwardChange::Detail),
                Some("end") => Some(OutwardChange::End),
                _ => None,
            },
            _ => None,
        }
    } else {
        None
    };
    Ok(Some(PreparedEventAwareness {
        recording: reason,
        awareness: Awareness {
            retention_class: AwarenessRetentionClass::Memory,
            exposure: event.exposure.clone(),
            event_id: event.id.clone(),
            actor_id: receiver.actor_id.clone(),
            text: perceived.text,
            at: event.at,
            sequence: event.order.unwrap_or(event.sequence),
            modality: receiver.modality,
            entity_episodes: Some(entity_episodes),
            recognized,
            intelligible: true,
            entity_ids,
            importance: event
                .importance
                .unwrap_or(installed.occurrence_rules.value().ordinary_importance),
            urgency: event.urgency,
            event_type: Some(perceived.event_type),
            event_data: Some(perceived.event_data),
            references: Some(perceived.references),
            source_id: perceived.source_id,
            target_id: perceived.target_id,
            trigger_kind: Some(trigger),
            retention,
            content: Some(content),
            change,
            observation: None,
            observations: None,
            source_subject: None,
            source_body: None,
            recognition: None,
            received_features: None,
            speech: None,
            sound: None,
            expires_at: None,
            source_receipt: None,
        },
        reservation,
    }))
}
