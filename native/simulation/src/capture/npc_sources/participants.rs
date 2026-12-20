//! Bind one selected personal occurrence to its own acquired role and live
//! detection span. Private canonical IDs remain inside the native read.
use super::*;
use crate::reception::{
    CurrentBodyReadScope, ExperienceModality, ObservationContribution, ObservationOrigin,
    ReceivedEventParticipant, ReceivedReference, ReferenceRole, SensoryFacet,
};
use crate::worlds::InstalledEvidenceMeaning;
use crate::received::TemporalValueMeaning;

pub(crate) struct NpcEventSourceSelection<'a> {
    pub serial: u64,
    pub inventory: usize,
    pub sources: &'a [PreparedNpcSources],
    pub rows: &'a [usize],
}

#[derive(Clone, Copy)]
pub(crate) struct NpcEventLink {
    pub row: usize,
    pub role: &'static str,
    pub body: Option<usize>,
    observation: usize,
    facet: usize,
    reference: usize,
}

pub(crate) struct NpcEventLinks {
    pub source_serial: u64,
    pub inventory: usize,
    pub links: Vec<NpcEventLink>,
    _storage: ByteReservation,
}

pub(super) fn selected_occurrence<'a>(
    source: &'a CapturedNpcPersonalSource,
    observation: usize,
) -> Option<&'a ObservationContribution> {
    let header = source.record.header();
    if header.reference.kind != PersonalSourceKind::Awareness || source.through.is_some() {
        return None;
    }
    let original = source.originals.observations().get(observation)?;
    matches!(&original.origin, ObservationOrigin::Occurrence { event_id, .. }
        if Some(event_id.as_str()) == header.event_id.as_deref())
        .then_some(original)
}

fn references(value: &SensoryFacet) -> &[ReceivedReference] {
    match value {
        SensoryFacet::Event {
            modality: ExperienceModality::Observed | ExperienceModality::Felt,
            references, ..
        } => references,
        _ => &[],
    }
}

fn participant(value: &SensoryFacet, reference: usize) -> Option<&ReceivedEventParticipant> {
    let SensoryFacet::Event { participants, .. } = value else {
        return None;
    };
    participants.as_ref()?.iter().find(|entry| {
        usize::try_from(entry.reference_ordinal) == Ok(reference)
    })
}

pub(super) fn source_permitted(
    state: &SimulationState,
    observer: &crate::reception::ObserverLife,
    source: &CapturedNpcPersonalSource,
    original: &ObservationContribution,
    meaning: &dyn TemporalValueMeaning,
) -> bool {
    let header = source.record.header();
    let privacy = state.experience.actor(&observer.actor_id).map(|actor| &actor.privacy);
    &original.observer == observer
        && header.expires_at.is_none_or(|at| at > state.physical.header.sim_time)
        && !privacy.is_some_and(|privacy| {
            privacy.revoked(&header.reference.id)
                || header.privacy_dependencies.iter().any(|id| privacy.revoked(id))
        })
        && crate::experience::retained_observation_eligible(
            &state.experience, &observer.actor_id, original, meaning,
        )
}

fn combat_roles(
    state: &SimulationState,
    value: &SensoryFacet,
    observer: &str,
) -> Option<(ReferenceRole, &'static str)> {
    let SensoryFacet::Event { event_type, data, .. } = value else { return None; };
    let rules = state.installed.occurrence_rules.value();
    if state.installed.event_disclosure.value().is_combat_contact(event_type, data) {
        // The projectile event's routing actor is the struck body. Only the
        // independently acquired attacker reference may identify the shooter.
        let attacker = if event_type == &rules.projectile_contact_event {
            ReferenceRole::Attacker
        } else {
            ReferenceRole::Actor
        };
        return Some((attacker, "victim"));
    }
    if event_type != crate::reception::combat_observation::ATTACK_CUE_EVENT {
        if !rules.ranged.as_ref().is_some_and(|ranged| event_type == &ranged.shot_released) {
            return None;
        }
        // A release at a practice mark or a point is not an attack on a
        // person. Use only the target evidence acquired with the release.
        let (ordinal, target) = references(value).iter().enumerate()
            .find(|(_, reference)| reference.role == ReferenceRole::Target)?;
        if target.id != observer {
            participant(value, ordinal)?.live_detection?;
        }
    }
    Some((ReferenceRole::Actor, "intended-target"))
}

fn continuous(
    scope: &CurrentBodyReadScope<'_>,
    target: &str,
    proof: &ReceivedEventParticipant,
) -> Result<bool, ExecutionError> {
    let exposure = proof.participant.exposure();
    let Some(detection) = proof.live_detection else { return Ok(false); };
    let Some(body) = scope.native_body(target)? else { return Ok(false); };
    let grant = body.grant;
    Ok(scope.state().observer.as_ref() == Some(&exposure.observer)
        && grant.exposure == exposure.episode_id
        && scope.participant_detection(body)? == Some(detection)
        && crate::encoding::json_record_eq(
            &(&grant.exposure, &grant.channel.id, grant.channel.version, &grant.channel.digest),
            &exposure.track,
        ).map_err(|_| ExecutionError::Invariant)?)
}

impl NpcEventLinks {
    /// Visit only the selected personal occurrence originals and match their
    /// structured roles to actual body grants in this read. The caller adds
    /// these ordinals to the candidate sight batch before issuing any alias.
    pub(crate) fn prepare(
        state: &SimulationState,
        read: &AcceptedActorRead,
        selection: NpcEventSourceSelection<'_>,
        scope: &CurrentBodyReadScope<'_>,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let source_set = selection.sources.get(selection.inventory)
            .ok_or(ExecutionError::InvalidCheckpoint)?;
        let observer = &read.perception.evidence.cut().observer;
        let mut storage = budget.reserve(size_of::<Self>())?;
        let mut links = Vec::new();
        if !source_set.scope.still_permitted(state) {
            return Ok(Self {
                source_serial: selection.serial, inventory: selection.inventory, links, _storage: storage,
            });
        }
        let bodies = &read.perception.bodies;
        let mut body_index = None;
        let meaning = state.installed.account_law();
        for &row in selection.rows {
            let source = source_set.personal.get(row).ok_or(ExecutionError::InvalidCheckpoint)?;
            for observation in 0..source.originals.observations().len() {
                let Some(original) = selected_occurrence(source, observation) else { continue; };
                if !source_permitted(state, observer, source, original, &meaning) {
                    continue;
                }
                for (facet, entry) in original.facets.iter().enumerate() {
                    let Some((attacker, target)) = combat_roles(state, &entry.value, &observer.actor_id)
                        else { continue; };
                    for (reference, role) in references(&entry.value).iter().enumerate() {
                        let projected_role = match role.role {
                            ReferenceRole::Target => target,
                            source if source == attacker => "attacker",
                            _ => continue,
                        };
                        let body = if role.id == observer.actor_id {
                            None
                        } else {
                            let Some(proof) = participant(&entry.value, reference) else { continue; };
                            if !continuous(scope, &role.id, proof)? {
                                continue;
                            }
                            let (by_id, _) = match &mut body_index {
                                Some(index) => index,
                                empty => {
                                    let storage = budget.reserve(map_storage::<&str, usize>(bodies.len())
                                        .ok_or(ExecutionError::Capacity)?)?;
                                    let by_id: IndexMap<_, _> = bodies.iter().enumerate()
                                        .map(|(ordinal, body)| (body.source_id.as_str(), ordinal)).collect();
                                    empty.insert((by_id, storage))
                                }
                            };
                            let Some(&body) = by_id.get(role.id.as_str()) else { continue; };
                            Some(body)
                        };
                        if links.len() == links.capacity() {
                            let capacity = links.capacity().max(1)
                                .checked_mul(2).ok_or(ExecutionError::Capacity)?;
                            storage.resize(capacity.checked_mul(size_of::<NpcEventLink>())
                                .and_then(|bytes| bytes.checked_add(size_of::<Self>()))
                                .ok_or(ExecutionError::Capacity)?)?;
                            links.try_reserve_exact(capacity - links.len())
                                .map_err(|_| ExecutionError::Capacity)?;
                        }
                        links.push(NpcEventLink {
                            row, role: projected_role, body, observation, facet, reference,
                        });
                    }
                }
            }
        }
        Ok(Self {
            source_serial: selection.serial, inventory: selection.inventory, links, _storage: storage,
        })
    }

    fn proof<'a>(
        &self,
        sources: &'a [PreparedNpcSources],
        link: &NpcEventLink,
    ) -> Option<(&'a CapturedNpcPersonalSource, &'a ObservationContribution, &'a SensoryFacet)> {
        let source = sources.get(self.inventory)?.personal.get(link.row)?;
        let original = selected_occurrence(source, link.observation)?;
        Some((source, original, &original.facets.get(link.facet)?.value))
    }

    /// Recheck the acquired roles for one selected body, or for the entire
    /// disclosure. None means this decision issued no applicable role proof.
    pub(crate) fn current(
        &self,
        state: &SimulationState,
        read: &AcceptedActorRead,
        sources: &[PreparedNpcSources],
        target: Option<&str>,
    ) -> Result<Option<bool>, ExecutionError> {
        let applies = |link: &&NpcEventLink| {
            target.is_none_or(|id| link.body.is_some_and(|ordinal|
                read.perception.bodies[ordinal].source_id == id))
        };
        let mut links = self.links.iter().filter(applies).peekable();
        if links.peek().is_none() {
            return Ok(None);
        }
        let observer = &read.perception.evidence.cut().observer;
        let Some(scope) = CurrentBodyReadScope::prepare(
            &state.reception, &state.physical.entities, &state.installed, &state.experience,
            &InstalledEvidenceMeaning, &observer.actor_id,
        )? else { return Ok(Some(false)); };
        let meaning = state.installed.account_law();
        for link in links {
            let Some((source, original, value)) = self.proof(sources, link) else { return Ok(Some(false)); };
            let Some(reference) = references(value).get(link.reference) else { return Ok(Some(false)); };
            if scope.state().observer.as_ref() != Some(observer)
                || !source_permitted(state, observer, source, original, &meaning)
                || (link.body.is_some()
                    && !continuous(&scope, &reference.id,
                        participant(value, link.reference).ok_or(ExecutionError::Invariant)?)?)
            {
                return Ok(Some(false));
            }
        }
        Ok(Some(true))
    }
}
