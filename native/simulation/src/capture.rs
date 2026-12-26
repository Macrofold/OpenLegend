//! Finite actor-owned read products. The application supplies its current
//! authorized scope and rechecks that scope before publishing the result. No
//! producer here exports physical authority or supplies a missing observation.

use crate::commands::SpeechTargetRole;
use crate::execution::ExecutionError;
use crate::experience::{CapturedEvidenceCut, capture_evidence_cut};
use crate::host::retained_size::HeapBytes;
use crate::host::{ByteBudget, ByteReservation};
use crate::reception::{CurrentBodyReadScope, ObserverSubject, OwnedCurrentFacet};
use crate::simulation::SimulationState;
use crate::worlds::{InstalledPersonalNameReader, OwnedPersonalName};
use serde::{Serialize, Serializer};
use std::mem::size_of;
use std::sync::Arc;
pub use crate::time::witness_motion::WitnessedContactMotion;
mod controls;
mod definitions;
mod direct_player;
pub(crate) use definitions::write_installed_definitions;
pub use direct_player::{
    PlayerActionFacts, PlayerCommunicationSubject, PlayerIdentityFacts, PlayerMapMarker,
    PlayerMeleeSource, PlayerObservedBody, PlayerPerception, PlayerRangedSource, PlayerSelfAttribution,
    PlayerSelfFacts, PlayerWalkFacts,
};
mod inventory;
pub use inventory::CraftStock;
pub(crate) mod maintenance;
mod metadata;
mod validity;
pub(crate) use validity::DecisionValidityWitness;
mod navigation;
mod npc_bindings;
mod npc_perspectives;
pub(crate) use npc_perspectives::{NpcPerspectiveEntity, NpcPerspectiveSnapshot};
mod npc_current;
pub(crate) mod npc_intake;
mod npc_references;
pub(crate) mod npc_self;
mod npc_subject;
pub(crate) mod npc_thoughts;
pub use npc_thoughts::{NpcThoughtAlias, NpcThoughtOrdinal};
pub use npc_bindings::{
    NpcActionOrdinal, NpcAliasOrdinal, NpcBindingPurpose, NpcCatalogueSource, NpcEntityAlias,
    NpcEntityOrdinal, NpcPersonalEvidence, NpcSubjectAlias, NpcSubjectOrdinal,
};
pub(crate) use npc_bindings::{
    NpcBindingMaps, NpcBindingRead, NpcBindingSelection, NpcObservationAlias,
    NpcObservationOrdinal, NpcPerspectiveOrdinal, NpcReceiptAlias, npc_perspectives_current,
    prepare_ordinary_actions,
};
pub(crate) use npc_references::NpcReferenceFacts;
mod npc_history;
pub(crate) use npc_history::{NpcHistoricalScope, NpcHistoryPrefix};
mod npc_sources;
pub use npc_sources::RuntimeKnownPlaceWitness;
pub use npc_sources::{
    NpcArchivedSourceRow, NpcPersonalSelection, NpcPersonalSourceRow, NpcReceiptSelection,
    NpcSourceRows, NpcSourceSelection,
};
pub(crate) use npc_sources::{
    CapturedNpcReceipt, NpcEventLinks, NpcEventSourceSelection, NpcPersonalScope, NpcSourcesAnswer,
    NpcSourcesCursor, NpcSourcesRequest,
    PreparedKnownPlaceSources, PreparedNpcSources,
};
mod npc_selection;
pub(crate) use npc_selection::NpcObservationSelection;
pub(crate) mod npc_candidates;
pub use npc_candidates::{
    NpcActivityChoice, NpcActivityFacts, NpcDescriptionOffer, NpcDescriptionSubject,
    NpcDescriptionsRequest, NpcGuardTool, NpcOfferMeaning,
};
pub use crate::worlds::base_decision_offers::ActivityChoiceLabel as NpcActivityLabel;
pub(crate) use npc_candidates::{
    NpcCandidateAnswer, NpcCandidateCursor, NpcCandidateStep, NpcDescriptionsAnswer,
    NpcOfferCoverage, PreparedNpcCandidates, PreparedNpcRead,
};
mod outcomes;
mod player;
mod practice;
pub use controls::PlayerControlFacts;
pub(crate) use controls::{CapturedPlayerControls, PlayerControlPreparation};
use player::{CapturedPlayerBody, CapturedPlayerPerception, OwnPlayerView, PlayerReadScope};
pub use player::{ContextActionWitness, EncounterPreference};

// The Source currentObservedFacetValues default is a finite presentation
// selection, not every field of every channel in a stored contact. In
// particular field_order holds encoded addresses, not sensory kind names.
const BODY_VALUE_KINDS: [&str; 9] = [
    "detected",
    "location",
    "body",
    "description",
    "carried",
    "pile-contents",
    "public-attributes",
    "contact",
    "association",
];

#[derive(Clone, Copy)]
pub(crate) enum ActorReadPurpose {
    PlayerView,
    NpcDecision { bridge: bool, query_origin: bool },
}

/// Unported agreement consumers must not replace personally received terms
/// with an empty menu/context. This checks known selected records only; cold
/// historical completeness remains with each caller's coverage contract.
pub(crate) fn require_supported_known_agreement_read(
    state: &SimulationState,
    actor_id: &str,
) -> Result<(), ExecutionError> {
    let Some(collection) = state
        .experience
        .optional_collection(actor_id, crate::experience::PersonalSourceKind::Awareness)?
    else {
        return Ok(());
    };
    if !collection.has_known_agreement_body() {
        return Ok(());
    }
    let privacy = &state
        .experience
        .actor(actor_id)
        .ok_or(ExecutionError::Invariant)?
        .privacy;
    let law = state.installed.account_law();
    if collection.records().any(|record| {
        let header = record.header();
        let event_type = header.event_type.as_deref();
        header.agreement_body
            && (header.personal_agreement
                && !event_type.is_some_and(crate::handover::item_agreement_event)
                || !header.personal_agreement && header
                    .event_type
                    .as_deref()
                    .is_some_and(|event| law.agreement_event(event)))
            && header
                .event_id
                .as_ref()
                .is_some_and(|id| !privacy.revoked(id))
    }) {
        return Err(ExecutionError::UnsupportedFamily);
    }
    Ok(())
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct PreferredName {
    #[serde(skip_serializing_if = "Option::is_none")]
    known_name: Option<crate::text::JsText>,
    #[serde(skip_serializing_if = "Option::is_none")]
    nickname: Option<crate::text::JsText>,
    revision: u64,
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct CapturedBodyBinding {
    // Routing stays server-side. Public/model text receives the shared opaque
    // reference formatter's tokens, never this private canonical ID.
    pub source_id: String,
    pub physical_life: Option<u64>,
    pub lease_id: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub episode: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub subject: Option<ObserverSubject>,
    pub name: OwnedPersonalName,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub identity: Option<PreferredName>,
    pub actor: bool,
    pub talk_requires_ai: bool,
    #[serde(skip)]
    ground_playback_target: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    player: Option<CapturedPlayerBody>,
    #[serde(skip)]
    _player_reservation: Option<ByteReservation>,
    #[serde(skip)]
    pub(crate) witnessed_motion: Option<Arc<WitnessedContactMotion>>,
    pub first: usize,
    pub count: usize,
}
pub(crate) struct CapturedActorPerception {
    pub world_id: String,
    pub actor_id: String,
    pub at: f64,
    pub sight_confirmed_through: Option<f64>,
    pub bodies: Vec<CapturedBodyBinding>,
    pub evidence: CapturedEvidenceCut,
    pub geometry: Option<CapturedGeometryRange>,
    pub query_bodies: Vec<Option<CapturedQueryBody>>,
    pub query_regions: Option<crate::attention::SceneRegionLimits>,
    player: Option<CapturedPlayerPerception>,
    npc_current: Option<npc_current::NpcCurrentCapture>,
    _reservation: ByteReservation,
}
pub(crate) struct CapturedQueryBody {
    pub measure: crate::reception::received_separation::Body,
    /// Exact positions of body, location and optional motion in the held
    /// evidence cut. Keeping ordinals avoids copying their owned payloads.
    pub facets: [Option<usize>; 3],
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct CapturedGeometryRange {
    first: usize,
    count: usize,
    complete: bool,
    visited: u64,
    supported_through: f64,
    #[serde(skip)]
    epsilon: f64,
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct PerceptionProduct<'a> {
    world_id: &'a str,
    actor_id: &'a str,
    at: f64,
    sight_confirmed_through: Option<f64>,
    bodies: &'a [CapturedBodyBinding],
    cut: &'a crate::experience::EvidenceCut,
    #[serde(skip_serializing_if = "Option::is_none")]
    geometry: Option<&'a CapturedGeometryRange>,
    #[serde(skip_serializing_if = "Option::is_none")]
    player: Option<&'a CapturedPlayerPerception>,
    #[serde(skip_serializing_if = "Option::is_none")]
    npc_current: Option<&'a npc_current::NpcCurrentCapture>,
}
impl CapturedActorPerception {
    /// Borrow the original geometry row range and the exact measurement rule
    /// from this read. Other acquired observations are outside that range.
    pub(crate) fn query_geometry(
        &self,
    ) -> Option<(
        usize,
        &[std::sync::Arc<crate::reception::ObservationContribution>],
        bool,
        f64,
        f64,
    )> {
        let layout = self.geometry.as_ref()?;
        let rows = self
            .evidence
            .cut()
            .acquired
            .get(layout.first..layout.first.checked_add(layout.count)?)?;
        Some((
            layout.first,
            rows,
            layout.complete,
            layout.supported_through,
            layout.epsilon,
        ))
    }

    pub(crate) fn item_offers(&self) -> Option<&Arc<crate::handover::CapturedTradeOffers>> {
        self.player.as_ref()?.item_offers.as_ref()
    }

    pub(crate) fn attention_presentations(&self) -> &[crate::attention::AttentionPresentation] {
        self.npc_current
            .as_ref()
            .map_or(&[], |current| current.attention.entries.as_slice())
    }

    pub(crate) fn attention_body_sources(&self) -> &[(usize, String, String)] {
        self.npc_current
            .as_ref()
            .map_or(&[], |current| current.attention.body_sources.as_slice())
    }
    pub(crate) fn write_json(
        &self,
        budget: &ByteBudget,
    ) -> Result<(String, ByteReservation), ExecutionError> {
        let product = PerceptionProduct {
            world_id: &self.world_id,
            actor_id: &self.actor_id,
            at: self.at,
            sight_confirmed_through: self.sight_confirmed_through,
            bodies: &self.bodies,
            cut: self.evidence.cut(),
            geometry: self.geometry.as_ref(),
            player: self.player.as_ref(),
            npc_current: self
                .npc_current
                .as_ref()
                .filter(|capture| capture.has_bridge_packet()),
        };
        let length =
            crate::encoding::json_record_len(&product).map_err(|_| ExecutionError::Invariant)?;
        // The JSON writer grows its byte vector before converting it to the
        // single owned string. Its capacity remains with the detached output.
        let mut reservation = budget.reserve(
            length
                .checked_mul(2)
                .map(|n| n.max(8))
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let encoded =
            crate::encoding::json_record(&product).map_err(|_| ExecutionError::Invariant)?;
        reservation.resize(encoded.capacity())?;
        Ok((encoded, reservation))
    }
}

/// Synchronous internal read, called only under the simulation's accepted-read
/// gate. Names and fields come from one borrowed receiving life; that reader is
/// released before the output can cross an application await.
pub(crate) fn capture_actor_perception(
    state: &SimulationState,
    actor_id: &str,
    purpose: ActorReadPurpose,
    include_item_offers: bool,
    budget: &ByteBudget,
) -> Result<CapturedActorPerception, ExecutionError> {
    let selection = if include_item_offers { TradeSelection::Summaries } else { TradeSelection::NoRows };
    Ok(capture_perception(state, actor_id, purpose, selection, budget)?.0)
}

enum TradeSelection {
    NoRows,
    Summaries,
    Terms,
}

/// The Trade workspace borrows the same accepted read that established the
/// contact. It takes the funded terms rather than preparing awareness twice.
pub(crate) fn capture_trade_perception(
    state: &SimulationState,
    actor_id: &str,
    budget: &ByteBudget,
) -> Result<(CapturedActorPerception, crate::handover::ReceivedGifts), ExecutionError> {
    let (perception, gifts) = capture_perception(
        state, actor_id, ActorReadPurpose::PlayerView, TradeSelection::Terms, budget,
    )?;
    Ok((perception, gifts.ok_or(ExecutionError::Invariant)?))
}

fn capture_perception(
    state: &SimulationState,
    actor_id: &str,
    purpose: ActorReadPurpose,
    trade_selection: TradeSelection,
    budget: &ByteBudget,
) -> Result<(CapturedActorPerception, Option<crate::handover::ReceivedGifts>), ExecutionError> {
    let observer = state
        .physical
        .entities
        .get(actor_id)
        .and_then(|entity| entity.actor.as_ref())
        .ok_or(ExecutionError::MissingActor)?;
    let scope = CurrentBodyReadScope::prepare(
        &state.reception,
        &state.physical.entities,
        &state.installed,
        &state.experience,
        &crate::worlds::InstalledEvidenceMeaning,
        actor_id,
    )?;
    #[cfg(feature = "benchmark-visibility")]
    let scope = scope.filter(|_| {
        !matches!(purpose, ActorReadPurpose::PlayerView)
            || !crate::runtime::benchmark_visibility::suppressed()
    });
    let names = InstalledPersonalNameReader::prepare(
        &state.physical,
        &state.reception,
        &state.installed,
        &state.experience,
        actor_id,
    )?;
    let player = matches!(purpose, ActorReadPurpose::PlayerView)
        .then(|| PlayerReadScope::prepare(state, actor_id, budget))
        .transpose()?;
    let witness = player.as_ref().and(state.witness_motion.as_ref());
    let mut bytes = size_of::<CapturedActorPerception>()
        .checked_add(state.physical.header.id.len())
        .and_then(|n| n.checked_add(actor_id.len()))
        .ok_or(ExecutionError::Capacity)?;
    let mut maximum_fields = 0usize;
    let count = scope
        .as_ref()
        .map_or(0, |scope| scope.state().current.len());
    let query_policy = matches!(
        purpose,
        ActorReadPurpose::NpcDecision {
            query_origin: true,
            ..
        }
    )
    .then(|| &state.installed.attention.value().scene)
    .filter(|policy| policy.maximum_queries != 0);
    let query_bodies = query_policy.is_some();
    if let Some(scope) = &scope {
        for id in scope.state().current.keys() {
            let body = scope.native_body(id)?;
            if let Some(body) = body {
                maximum_fields = maximum_fields
                    .checked_add(BODY_VALUE_KINDS.len() + 1)
                    .ok_or(ExecutionError::Capacity)?;
                let individual = names.current_body_identity(id)?;
                let copied = body
                    .field
                    .local_subject
                    .heap_bytes()
                    .and_then(|n| n.checked_add(body.field.id.len()))
                    .and_then(|n| n.checked_add(id.len()))
                    .and_then(|n| {
                        n.checked_add(
                            state
                                .reception
                                .perception_episodes
                                .as_ref()
                                .and_then(|owners| owners.get(actor_id))
                                .and_then(|episodes| episodes.get(id))
                                .map_or(0, String::len),
                        )
                    })
                    .and_then(|n| {
                        n.checked_add(
                            individual
                                .and_then(|identity| identity.individual_id.as_ref())
                                .map_or(0, String::len),
                        )
                    })
                    .and_then(|n| {
                        n.checked_add(individual.map_or(0, |identity| {
                            identity.given_name.storage_bytes()
                                + identity
                                    .nickname
                                    .as_ref()
                                    .map_or(0, crate::text::JsText::storage_bytes)
                        }))
                    })
                    .ok_or(ExecutionError::Capacity)?;
                // current_body_subject's exact note key quotes the subject once;
                // both possible local/association keys and their transient JSON
                // writer growth are funded before that semantic lookup.
                bytes = bytes
                    .checked_add(
                        copied
                            .checked_mul(6)
                            .and_then(|n| n.checked_add(2 * 64))
                            .ok_or(ExecutionError::Capacity)?,
                    )
                    .ok_or(ExecutionError::Capacity)?;
            }
        }
    }
    bytes = bytes
        .checked_add(
            count
                .checked_mul(size_of::<CapturedBodyBinding>())
                .ok_or(ExecutionError::Capacity)?,
        )
        .and_then(|n| n.checked_add(maximum_fields.checked_mul(size_of::<OwnedCurrentFacet>())?))
        .and_then(|n| {
            n.checked_add(if query_bodies {
                count.checked_mul(size_of::<Option<CapturedQueryBody>>())?
            } else {
                0
            })
        })
        .ok_or(ExecutionError::Capacity)?;
    let mut reservation = budget.reserve(bytes)?;
    let mut bodies = Vec::new();
    bodies
        .try_reserve_exact(count)
        .map_err(|_| ExecutionError::Capacity)?;
    let mut query_geometry = Vec::new();
    if query_bodies {
        query_geometry
            .try_reserve_exact(count)
            .map_err(|_| ExecutionError::Capacity)?;
    }
    let mut current = Vec::new();
    current
        .try_reserve_exact(maximum_fields)
        .map_err(|_| ExecutionError::Capacity)?;
    if let Some(scope) = &scope {
        let ordered = scope.ordered_subjects(budget)?;
        for id in ordered.ids() {
            if id == actor_id {
                continue;
            }
            let Some(body) = scope.native_body(id)? else {
                continue;
            };
            let first = current.len();
            for kind in BODY_VALUE_KINDS {
                if let Some(field) = scope.capture(id, kind, budget)? {
                    current.push(field);
                }
            }
            let now = state.physical.header.sim_time;
            let motion = scope.capture_motion(id, now, budget)?;
            let measured = if query_bodies {
                scope.scene_query_body(body, now, motion.as_ref().map(OwnedCurrentFacet::facet))?
            } else {
                None
            };
            let motion_index = motion.as_ref().map(|_| current.len());
            if let Some(motion) = motion {
                current.push(motion);
            }
            if query_bodies {
                query_geometry.push(measured.and_then(|measured| {
                    let field_index = |id: &str| {
                        current[first..]
                            .iter()
                            .position(|field| field.facet().confirmation.id == id)
                            .map(|index| first + index)
                    };
                    let body_index = field_index(&body.field.id)?;
                    let location_index = field_index(measured.location_id)?;
                    Some(CapturedQueryBody {
                        measure: measured.geometry,
                        facets: [Some(body_index), Some(location_index), motion_index],
                    })
                }));
            }
            // A verified current body must have its actual permitted body
            // field among these captures. No neutral/canonical substitute.
            if !current[first..].iter().any(|field| {
                matches!(
                    &field.facet().value,
                    crate::reception::SensoryFacet::Body { .. }
                )
            }) {
                return Err(ExecutionError::Invariant);
            }
            // This proof covers the observed root path. Fitted surfaces and
            // held gear require their own sight evidence before publication.
            let witnessed_motion = witness.and_then(|paths| paths.current(state, actor_id, id));
            let subject = names.current_body_subject(id)?;
            let identity = subject
                .as_ref()
                .and_then(|subject| names.observer_individual(subject))
                .filter(|identity| identity.seed_only != Some(true))
                .map(|identity| PreferredName {
                    known_name: (!identity.given_name.is_empty())
                        .then(|| identity.given_name.clone()),
                    nickname: identity
                        .nickname
                        .as_ref()
                        .filter(|nickname| !nickname.is_empty())
                        .cloned(),
                    revision: identity.revision,
                });
            let entity = state.physical.entities.get(id);
            let actor = entity.and_then(|entity| entity.actor.as_ref());
            let (player_body, player_reservation) = player
                .as_ref()
                .map(|player| player.capture(id, &names, budget))
                .transpose()?
                .map_or((None, None), |(body, reservation)| {
                    (Some(body), Some(reservation))
                });
            bodies.push(CapturedBodyBinding {
                source_id: id.to_owned(),
                physical_life: body.grant.subject_physical_life,
                lease_id: body.field.id.clone(),
                episode: state
                    .reception
                    .perception_episodes
                    .as_ref()
                    .and_then(|owners| owners.get(actor_id))
                    .and_then(|episodes| episodes.get(id))
                    .cloned(),
                subject,
                name: names.capture_intended_name(id, SpeechTargetRole::Body, budget)?,
                identity,
                actor: actor.is_some(),
                talk_requires_ai: actor.is_some_and(|actor| actor.controller == "npc"),
                ground_playback_target: player.is_some()
                    && entity.is_some_and(crate::time::witness_motion::ground_playback_target),
                player: player_body,
                _player_reservation: player_reservation,
                witnessed_motion,
                first,
                count: current.len() - first,
            });
        }
    }
    // This reports the last completed sample for the same physical life. A
    // currently blocked detector removes body grants, not its measured clock.
    let sight_confirmed_through = state
        .reception
        .perception_evidence
        .as_ref()
        .and_then(|owners| owners.get(actor_id))
        .filter(|owner| owner.life == observer.physical_life.unwrap_or(0))
        .and_then(|owner| owner.visual_confirmation.as_ref())
        .map(|confirmation| confirmation.through);
    let (npc_current, current, _current_backing) =
        if let ActorReadPurpose::NpcDecision { bridge, .. } = purpose {
            let prepared = npc_current::prepare(
                state,
                actor_id,
                scope.as_ref(),
                &names,
                current.len(),
                bridge,
                budget,
            )?;
            let count = current
                .len()
                .checked_add(prepared.current.len())
                .ok_or(ExecutionError::Capacity)?;
            let backing = budget.reserve(
                count
                    .checked_mul(size_of::<OwnedCurrentFacet>())
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            let mut combined = Vec::new();
            combined
                .try_reserve_exact(count)
                .map_err(|_| ExecutionError::Capacity)?;
            combined.extend(current);
            combined.extend(prepared.current);
            (
                Some(prepared.capture),
                combined,
                Some((backing, prepared.backing)),
            )
        } else {
            (None, current, None)
        };
    drop(names);
    drop(scope);
    let (acquired, geometry) = if matches!(purpose, ActorReadPurpose::NpcDecision { .. }) {
        let read = crate::reception::current_received_geometry(state, actor_id, budget)?;
        let count = read.observations().count();
        let mut acquired = Vec::new();
        let bytes = count
            .checked_mul(size_of::<crate::reception::OwnedObservation>())
            .ok_or(ExecutionError::Capacity)?;
        // The final cut takes over each payload guard. This temporary vector's
        // own backing remains funded through the consuming cut constructor.
        let skeleton = budget.reserve(bytes)?;
        acquired
            .try_reserve_exact(count)
            .map_err(|_| ExecutionError::Capacity)?;
        for observation in read.observations() {
            acquired.push(crate::reception::capture_stored_observation(
                observation,
                budget,
            )?);
        }
        (
            Some((acquired, skeleton)),
            Some(CapturedGeometryRange {
                first: 0,
                count,
                complete: read.complete(),
                visited: read.visited(),
                supported_through: read.supported_through(),
                epsilon: state.installed.spatial.epsilon,
            }),
        )
    } else {
        (None, None)
    };
    let (acquired, _acquired_backing) = acquired
        .map_or((Vec::new(), None), |(values, reservation)| {
            (values, Some(reservation))
        });
    let evidence = capture_evidence_cut(
        &state.experience,
        &state.physical.entities,
        &state.occurrences,
        actor_id,
        state.physical.header.sim_time,
        acquired,
        current,
        budget,
    )?;
    let player_projection = player
        .as_ref()
        .map(|player| {
            // A heading describes this permitted physical cut. Remembered
            // places cannot supply an unseen current location.
            let nearest = player.actor.world_position().and_then(|position| {
                state
                    .installed
                    .retained
                    .places_read
                    .eligible(
                        &state.physical,
                        player.actor,
                        bodies.iter().map(|body| body.source_id.as_str()),
                    )
                    .min_by(|a, b| {
                        let distance = |place: &crate::reception::places::InstalledPlace| {
                            (position.x - place.point.x).powi(2)
                                + (position.y - place.point.y).powi(2)
                                + (position.z - place.point.z).powi(2)
                        };
                        distance(a)
                            .total_cmp(&distance(b))
                            .then_with(|| a.id.encode_utf16().cmp(b.id.encode_utf16()))
                    })
            });
            reservation.resize(
                reservation
                    .bytes()
                    .checked_add(nearest.map_or(0, |place| place.label.storage_bytes()))
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            Ok::<_, ExecutionError>(CapturedPlayerPerception {
                trade_terms: "none",
                item_offers: if matches!(trade_selection, TradeSelection::Summaries) {
                    player.gifts.capture_player_offers(state, actor_id, budget)?
                } else {
                    None
                },
                current_place_label: nearest.map(|place| place.label.clone()),
                weather: player.actor.world_position().and_then(|point| state.local_weather(point)),
            })
        })
        .transpose()?;
    let trade = if matches!(trade_selection, TradeSelection::Terms) {
        player.map(|read| read.gifts)
    } else {
        None
    };
    Ok((CapturedActorPerception {
        world_id: state.physical.header.id.clone(),
        actor_id: actor_id.to_owned(),
        at: state.physical.header.sim_time,
        sight_confirmed_through,
        bodies,
        evidence,
        geometry,
        query_bodies: query_geometry,
        query_regions: query_policy.map(|policy| crate::attention::SceneRegionLimits {
            max_rows: policy
                .max_rows
                .saturating_sub(policy.static_rows)
                .saturating_sub(policy.discovery_rows),
            node_visits: policy.node_visits,
            max_bytes: policy.max_bytes,
        }),
        npc_current,
        player: player_projection,
        _reservation: reservation,
    }, trade))
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct OwnObserverName<'a> {
    name: crate::text::TextRef<'a>,
    #[serde(skip_serializing_if = "Option::is_none")]
    name_form: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    indefinite_article: Option<&'a str>,
}
#[derive(Serialize)]
#[serde(untagged)]
enum OwnReferenceAttribution<'a> {
    Received(&'a str),
    Sequence(u64),
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct OwnNpcObservation<'a> {
    contacts: &'a Option<indexmap::IndexMap<String, crate::reception::ContactEpisode>>,
    expressions: bool,
    inventory_count: usize,
    known_recipes_count: usize,
    #[serde(skip_serializing_if = "Option::is_none")]
    corrections: Option<&'a indexmap::IndexMap<String, String>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    forgotten: Option<&'a [String]>,
    #[serde(skip_serializing_if = "Option::is_none")]
    map_marker_labels: Option<OwnNpcMapLabels<'a>>,
}
struct OwnNpcMapLabels<'a>(
    &'a indexmap::IndexMap<String, crate::knowledge::cartography::MarkerEntry>,
);
impl Serialize for OwnNpcMapLabels<'_> {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        use serde::ser::SerializeMap;
        let mut out = serializer.serialize_map(Some(self.0.len()))?;
        for (id, marker) in self.0 {
            out.serialize_entry(id, &marker.label)?;
        }
        out.end()
    }
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct OwnActorProduct<'a> {
    world_id: &'a str,
    actor_id: &'a str,
    generation: &'a str,
    accepted_cut: u64,
    at: f64,
    sequence: u64,
    identity: PlayerIdentityFacts<'a>,
    observer_name: OwnObserverName<'a>,
    reference_attribution: OwnReferenceAttribution<'a>,
    #[serde(skip_serializing_if = "Option::is_none")]
    physical_life: Option<u64>,
    alive: bool,
    incapacitated: bool,
    position: crate::state::Point,
    heading: f64,
    support_surface_id: Option<&'a str>,
    body_profile: &'a crate::state::BodyProfile,
    attributes: &'a [crate::reception::AttributeView],
    status_effects: &'a [crate::worlds::base_observed::StatusEffectProjection],
    action_status_labels: &'a [&'a str],
    action: Option<PlayerActionFacts<'a>>,
    exposure_label: Option<&'a str>,
    speech: bool,
    speech_blocked: bool,
    actions_blocked: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    agency: Option<&'a crate::state::ActorAgency>,
    #[serde(skip_serializing_if = "Option::is_none")]
    recent_result_eligibility: Option<&'a [outcomes::RequiredResult<'a>]>,
    #[serde(skip_serializing_if = "Option::is_none")]
    mind: Option<&'a crate::cognition::ActorMind>,
    #[serde(skip_serializing_if = "Option::is_none")]
    knowledge: Option<&'a indexmap::IndexMap<String, crate::knowledge::KnowledgeEntry>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    inner_world: Option<&'a crate::cognition::InnerWorld>,
    #[serde(skip_serializing_if = "Option::is_none")]
    npc: Option<OwnNpcObservation<'a>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    player: Option<OwnPlayerView<'a>>,
    #[serde(skip)]
    route_quote: Option<&'a std::sync::OnceLock<(f64, f64)>>,
    #[serde(skip)]
    movement: (&'a crate::simulation::InstalledWorld, &'a crate::state::Entity),
    #[serde(skip)]
    travel: &'a crate::geometry::travel::TravelGrid,
    #[serde(skip)]
    goals: Option<crate::state::GoalRead<'a>>,
    #[serde(skip)]
    visible_place_ids: Option<&'a indexmap::IndexMap<String, u64>>,
}

/// Prepare the first-person section once for either bridge output or direct
/// projection inputs. The callback cannot retain this accepted world borrow.
pub(crate) fn with_actor_self<T>(
    state: &SimulationState,
    actor_id: &str,
    purpose: ActorReadPurpose,
    budget: &ByteBudget,
    consume: impl FnOnce(&OwnActorProduct<'_>, &ByteBudget) -> Result<T, ExecutionError>,
) -> Result<T, ExecutionError> {
    use crate::status::{
        AttributeAudience, effective_body_profile, project_own_attributes, project_status_effects,
    };
    let entity = state
        .physical
        .entities
        .get(actor_id)
        .ok_or(ExecutionError::MissingEntity)?;
    let actor = entity.actor.as_ref().ok_or(ExecutionError::MissingActor)?;
    let private = matches!(purpose, ActorReadPurpose::NpcDecision { .. });
    if private && (!entity.has_memory() || actor.controller != "npc") {
        return Err(ExecutionError::UnsupportedFamily);
    }
    let attributes = project_own_attributes(
        entity,
        &state,
        budget,
    )?;
    let statuses = project_status_effects(
        entity,
        &state.installed.status_policy,
        AttributeAudience::Owner,
        budget,
    )?;
    let profile = effective_body_profile(entity, budget)?;
    let count = state
        .installed
        .status_policy
        .definitions
        .iter()
        .filter(|definition| {
            definition.actions.is_some()
                && entity
                    .status_effects
                    .as_ref()
                    .and_then(|states| states.get(&definition.id))
                    .is_some_and(|state| state.active)
        })
        .count();
    let _labels = budget.reserve(
        count
            .checked_mul(size_of::<&str>())
            .ok_or(ExecutionError::Capacity)?,
    )?;
    let mut labels = Vec::new();
    labels
        .try_reserve_exact(count)
        .map_err(|_| ExecutionError::Capacity)?;
    for definition in &state.installed.status_policy.definitions {
        if definition.actions.is_some()
            && entity
                .status_effects
                .as_ref()
                .and_then(|states| states.get(&definition.id))
                .is_some_and(|state| state.active)
        {
            labels.push(definition.label.as_str());
        }
    }
    let mind = if private {
        Some(
            state
                .minds
                .minds
                .as_ref()
                .and_then(|minds| minds.get(actor_id))
                .ok_or(ExecutionError::UnsupportedFamily)?,
        )
    } else {
        None
    };
    let names = InstalledPersonalNameReader::prepare(
        &state.physical,
        &state.reception,
        &state.installed,
        &state.experience,
        actor_id,
    )?;
    let observer_name = names.observer_name(actor_id)?;
    let body_scope = CurrentBodyReadScope::prepare(
        &state.reception,
        &state.physical.entities,
        &state.installed,
        &state.experience,
        &crate::worlds::InstalledEvidenceMeaning,
        actor_id,
    )?;
    let own_body = body_scope
        .as_ref()
        .map(|scope| scope.native_body(actor_id))
        .transpose()?
        .flatten();
    let reference_attribution = if let Some(body) = own_body {
        OwnReferenceAttribution::Received(&body.field.id)
    } else if names.recognizes_subject(actor_id)? {
        OwnReferenceAttribution::Received("known")
    } else {
        OwnReferenceAttribution::Sequence(state.physical.header.sequence)
    };
    let inventory = inventory::capture(state, entity, private, budget)?;
    let (practice_records, _practice_guard) = if private {
        (Vec::new(), budget.reserve(0)?)
    } else {
        practice::practice_records(state, entity, budget)?
    };
    let required_results = if private {
        Some(outcomes::capture(state, actor_id, &actor.agency, budget)?)
    } else {
        None
    };
    let work_rate = if let Some(action) = actor.action.as_ref().filter(|action| action.stage == "working") {
        crate::movement::work_rate::work_rate(state, entity, &action.kind)?
    } else {
        1.0
    };
    let player_metadata = if private {
        None
    } else {
        Some(metadata::PlayerMetadata::prepare(
            state, entity, &names, budget,
        )?)
    };
    let (action_animation, _animation_storage) = if private {
        (None, None)
    } else {
        state.installed.observation_rules.value()
            .observed_action_animation(entity, state, budget)?.unzip()
    };
    let (work, _work_storage) = if private {
        (None, None)
    } else {
        state.installed.observation_rules.value().observed_work(entity, state, budget)?.unzip()
    };
    let product = OwnActorProduct {
        world_id: &state.physical.header.id,
        actor_id,
        generation: &state.generation,
        accepted_cut: state.accepted_cut,
        at: state.physical.header.sim_time,
        sequence: state.physical.header.sequence,
        identity: PlayerIdentityFacts {
            id: actor_id,
            name: &entity.name,
            name_form: entity.name_form.as_deref(),
            indefinite_article: entity.indefinite_article.as_deref(),
            appearance: entity.appearance.as_ref(),
            species: actor.species.as_deref(),
            traits: actor.traits.as_deref(),
        },
        observer_name: OwnObserverName {
            name: observer_name.name,
            name_form: observer_name.name_form,
            indefinite_article: observer_name.indefinite_article,
        },
        reference_attribution,
        physical_life: actor.physical_life,
        alive: actor.alive,
        incapacitated: actor.incapacitated,
        position: entity
            .world_position()
            .ok_or(ExecutionError::InvalidPosition)?,
        heading: entity.spatial.heading,
        support_surface_id: match entity.placement.as_ref() {
            Some(crate::state::Placement::World {
                support_surface_id, ..
            }) => support_surface_id.as_deref(),
            _ => None,
        },
        body_profile: &profile,
        attributes: attributes.rows(),
        status_effects: statuses.rows(),
        action_status_labels: &labels,
        exposure_label: state
            .installed
            .geometry
            .spatial
            .map_navigation
            .as_ref()
            .and_then(|m| m.exposure_label.as_deref()),
        action: actor.action.as_ref().map(|action| PlayerActionFacts {
            id: &action.id,
            kind: &action.kind,
            stage: &action.stage,
            target_id: action.target_id.as_deref(),
            definition_id: action.definition_id.as_deref(),
            attribute_id: action.attribute_id.as_deref(),
            total_seconds: action.total_seconds / work_rate,
            remaining_seconds: action.remaining_seconds / work_rate,
            preparing_navigation: action.navigation.is_some(),
            route_decision: action.due_route_choice(state.physical.header.sim_time)
                .map(|(revision, choice)| (revision, action.route_advice(state, entity, choice))),
            waiting_for_feedback: state.physical.coaching.action_waits_for_feedback(action),
            guard_label: action.guard.as_ref().and_then(|guard| {
                crate::contact::guard::current_profile(&state.physical, &state.installed, entity, action)
                    .map(|profile| profile.phase_label(guard.phase))
            }),
            fall_strip: action.scenery_work.as_deref()
                .filter(|_| action.stage != "approaching")
                .zip(entity.world_position())
                .and_then(|(work, from)| {
                    let object = crate::scenery::object(&state.installed, &state.physical, &work.target)?;
                    Some(object.strip(object.open_work()?.falls.as_ref()?, from).view())
                }),
            execution: action.attack_execution.as_deref().map(|execution| execution.player_view()),
            spread: action.ranged.as_ref().filter(|aim| aim.manual).and_then(|aim| {
                let mut spread = crate::projectile::spread::for_weapon(state, entity, &aim.tool)?;
                spread.ready_at = aim.ready_at;
                spread.origin = crate::projectile::launch_origin(entity);
                Some(spread)
            }),
            ranged_ready: action.ranged.as_ref()
                .filter(|aim| action.is_ranged_attack() && aim.manual)
                .map(|aim| aim.ready),
        }),
        speech: actor
            .capabilities
            .as_ref()
            .map_or(actor.controller != "native", |capabilities| {
                capabilities.speech
            }),
        speech_blocked: state
            .installed
            .capabilities
            .capability_blocked(Some(entity), "speech")?,
        actions_blocked: state
            .installed
            .capabilities
            .capability_blocked(Some(entity), "actions")?,
        agency: private.then_some(&actor.agency),
        recent_result_eligibility: required_results
            .as_ref()
            .map(outcomes::RequiredResults::values),
        mind,
        knowledge: private
            .then(|| {
                state
                    .reception
                    .actor_knowledge
                    .as_ref()
                    .and_then(|root| root.get(actor_id))
                    .map(|docs| &**docs)
            })
            .flatten(),
        inner_world: private
            .then(|| {
                state
                    .minds
                    .inner_worlds
                    .as_ref()
                    .and_then(|worlds| worlds.get(actor_id))
            })
            .flatten(),
        npc: private.then(|| OwnNpcObservation {
            contacts: &actor.contacts,
            expressions: actor.body.as_ref().is_some_and(|body| {
                state
                    .installed
                    .occurrence_rules
                    .value()
                    .response
                    .offers
                    .manual_work_body_plans
                    .iter()
                    .any(|plan| *plan == body.plan)
            }),
            inventory_count: inventory.count,
            known_recipes_count: state.learned_capabilities.known_recipes(actor_id).len(),
            forgotten: state
                .experience
                .actor(actor_id)
                .map(|history| history.privacy.forgotten_ids()),
            corrections: state
                .experience
                .actor(actor_id)
                .map(|actor| actor.privacy.corrections()),
            map_marker_labels: state
                .reception
                .map_markers
                .as_ref()
                .and_then(|owners| owners.get(actor_id))
                .map(OwnNpcMapLabels),
        }),
        route_quote: state.physical.entities.route_quote(actor_id),
        movement: (&state.installed, entity),
        travel: state.travel(),
        goals: private.then(|| state.physical.entities.goal_reader(actor_id)).flatten(),
        visible_place_ids: private.then(|| state.reception.visible_places.as_ref()?.get(actor_id)).flatten(),
        player: if private {
            None
        } else {
            Some(OwnPlayerView {
                can_steer: crate::time::can_steer(state, entity)?,
                seed: state.physical.header.seed,
                module_revision: state.installed.manifest.revision,
                spatial_revision: state.geometry_revision(),
                body: actor.body.as_ref(),
                inventory_revision: entity.inventory_revision.unwrap_or_default(),
                inventory: &inventory.items,
                held_stock: &inventory.held,
                craft_stock: &inventory.craft_stock,
                stations: &inventory.stations,
                treatment_stock: inventory.treatment_stock,
                equipped: &inventory.equipped,
                ranged_source: inventory.ranged_source,
                melee_source: inventory.melee_source,
                equipped_target: inventory.equipped_target.map(|(_, item)| item),
                knowledge_revision: state
                    .reception
                    .knowledge_revisions
                    .as_ref()
                    .and_then(|revisions| revisions.get(actor_id))
                    .copied()
                    .unwrap_or(0),
                agency: &actor.agency,
                goals_stamp: state.physical.entities.goal_reader(actor_id).map_or(0, |goals| goals.stamp()),
                practice: actor.practice.as_ref(),
                practice_records: &practice_records,
                participation: actor.participation.as_ref(),
                scars: actor.scars.as_ref(),
                pending_death: actor.pending_death.as_ref(),
                remains_phase: entity
                    .remains
                    .as_ref()
                    .map(|remains| remains.phase.as_str()),
                evasion_ready_at: actor.evasion_ready_at,
                combat_ready_at: actor.combat_ready_at,
                attack_mode_notice: actor.attack_mode_notice.as_ref(),
                natural_strike_ids: actor.natural_strike_ids.as_deref(),
                action_animation,
                work,
                combat_animation: crate::runtime::own_combat_animation(state, entity),
                worn_appearance: (actor.alive && state.installed.manifest.has_fitted_worn_items())
                    .then(|| crate::contact::material::fitted_worn_appearance(state, entity))
                    .flatten(),
                senses: &player_metadata
                    .as_ref()
                    .ok_or(ExecutionError::Invariant)?
                    .senses,
                map_markers: &player_metadata
                    .as_ref()
                    .ok_or(ExecutionError::Invariant)?
                    .markers,
                communication_subjects: &player_metadata
                    .as_ref()
                    .ok_or(ExecutionError::Invariant)?
                    .communications
                    .subjects,
                known_recipes: state.learned_capabilities.known_recipes(actor_id),
            })
        },
    };
    consume(&product, budget)
}

pub(crate) fn encode_actor_self(
    product: &OwnActorProduct<'_>,
    budget: &ByteBudget,
) -> Result<(String, ByteReservation), ExecutionError> {
    let length =
        crate::encoding::json_record_len(&product).map_err(|_| ExecutionError::Invariant)?;
    let mut reservation = budget.reserve(
        length
            .checked_mul(2)
            .map(|bytes| bytes.max(8))
            .ok_or(ExecutionError::Capacity)?,
    )?;
    let encoded = crate::encoding::json_record(&product).map_err(|_| ExecutionError::Invariant)?;
    reservation.resize(encoded.capacity())?;
    Ok((encoded, reservation))
}

pub(crate) use npc_candidates::LotStamp;

pub use crate::worlds::base_request_forms::fields::FormValue;
