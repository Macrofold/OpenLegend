//! Public body projection. Every personal alias, pose and detail is drawn
//! from the selected observer's retained current facets.

use super::PublicArt;
use super::SceneError;
use crate::player_references::{CombatPoseStamp, PlayerReferences, PRIVATE_CURSOR_BYTES};
use indexmap::IndexMap;
use openlegend_simulation::{
    capture::{PlayerObservedBody, PlayerPerception, WitnessedContactMotion},
    host::{ByteBudget, ByteReservation},
    reception::{AttributeView, CarriedItem, FacetRole, ObservedPileItem, SensoryFacet},
    runtime::{StationaryCombatPose, StationaryCombatSphere},
    state::{Named, Point},
    text::JsText,
    values::AttributeValue,
    worlds::base_observed::{
        BodyPlan, ObservedActionAnimation, ObservedAssembly, ObservedWork, RemainsPhase,
        StatusEffectProjection,
    },
};
use serde::{Deserialize, Serialize};
use std::{mem::size_of, sync::Arc};

#[cfg(feature = "benchmark-visibility")]
mod benchmark;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ObservedPolicy {
    /// The installed world's public kinds for each supported physical kind.
    body_kinds: IndexMap<String, Arc<str>>,
    fallback_body_kind: Arc<str>,
    downed_outward: Arc<str>,
    #[serde(default)]
    portraits: IndexMap<String, PublicArt>,
    #[serde(default)]
    pub(super) item_art: IndexMap<String, PublicArt>,
    /// Pieces that people walk over slowly, by appearance.
    #[serde(default)]
    crossing_paces: IndexMap<String, f64>,
    talk_unavailable: Arc<str>,
    trade_title: Arc<str>,
}

pub struct PreparedContacts {
    pub entities: Vec<ObservedEntity>,
    pub current_place_label: Option<JsText>,
    pub sight_confirmed_through: Option<f64>,
    motion: Vec<PreparedMotion>,
    custody: ByteReservation,
}

struct PreparedMotion {
    contact: usize,
    motion: Arc<WitnessedContactMotion>,
    support: Option<String>,
}

impl PreparedContacts {
    /// Project only the bounded probes that passed all sight checks in the
    /// captured world. The caller retains that cut until the final permit.
    pub(crate) fn prepare_stationary_poses(
        &mut self,
        samples: &[StationaryCombatPose],
        references: &PlayerReferences<'_>,
    ) {
        for sample in samples {
            let Some(contact) = self.entities.get_mut(sample.contact_index) else {
                continue;
            };
            let knot = sample.knot;
            if contact.position != knot.origin
                || contact.heading != knot.heading
                || contact.observed_moving
                || self
                    .motion
                    .binary_search_by_key(&sample.contact_index, |prepared| prepared.contact)
                    .is_ok()
            {
                continue;
            }
            let before = self.custody.bytes();
            let Some(bytes) = sample
                .shapes
                .len()
                .checked_mul(size_of::<StationaryCombatSphere>())
                .and_then(|bytes| bytes.checked_add(PRIVATE_CURSOR_BYTES))
                .and_then(|bytes| bytes.checked_add(sample.fit_sha256.len()))
                .and_then(|bytes| bytes.checked_add(sample.clip.len()))
                .and_then(|bytes| {
                    bytes.checked_add(sample.worn_appearance.as_ref().map_or(0, String::len))
                })
                .and_then(|bytes| bytes.checked_add(before))
            else {
                continue;
            };
            if self.custody.resize(bytes).is_err() {
                continue;
            }
            let Some(reference) = references.seal_combat_pose(&CombatPoseStamp {
                contact: &contact.id,
                fit: &sample.fit_sha256,
                clip: &sample.clip,
                from: knot,
                until: knot,
                body_height: sample.body_height,
                guard: false,
            }) else {
                let _ = self.custody.resize(before);
                continue;
            };
            let mut shapes = Vec::new();
            if shapes.try_reserve_exact(sample.shapes.len()).is_err() {
                let _ = self.custody.resize(before);
                continue;
            }
            shapes.extend_from_slice(&sample.shapes);
            contact.combat_pose = Some(StationaryPoseView {
                reference,
                from: knot.at,
                until: knot.at,
                from_root: knot.origin,
                until_root: knot.origin,
                fit_sha256: sample.fit_sha256.clone(),
                body_height: sample.body_height,
                guard: false,
                animation: StationaryPoseAnimation {
                    clip: sample.clip.clone(),
                    from_phase: knot.phase,
                    until_phase: knot.phase,
                    from_heading: knot.heading,
                    until_heading: knot.heading,
                },
                shapes,
            });
            contact.worn_appearance = sample.worn_appearance.clone();
        }
    }

    pub(crate) fn clear_stationary_poses(&mut self, samples: &[StationaryCombatPose]) {
        for sample in samples {
            if let Some(contact) = self.entities.get_mut(sample.contact_index) {
                contact.combat_pose = None;
                contact.worn_appearance = None;
            }
        }
    }

    /// Fund witnessed motion after the ordinary view has its budget.
    pub(crate) fn prepare_witnessed_motion(
        &mut self,
        read: &PlayerPerception<'_>,
        first_body: usize,
    ) {
        for (contact, row) in read.bodies().enumerate().skip(first_body) {
            let Some(witness) = row.and_then(|row| row.witnessed_motion()) else {
                continue;
            };
            let support = witness.support_surface_id();
            let growth = if self.motion.len() == self.motion.capacity() {
                self.motion.capacity().max(4)
            } else {
                0
            };
            let previous = self.custody.bytes();
            let bytes = growth
                .checked_mul(size_of::<PreparedMotion>())
                .and_then(|bytes| bytes.checked_add(support.map_or(0, str::len)))
                .and_then(|bytes| bytes.checked_add(previous));
            if !bytes.is_some_and(|bytes| self.custody.resize(bytes).is_ok()) {
                continue;
            }
            if self.motion.try_reserve_exact(growth).is_err() {
                let _ = self.custody.resize(previous);
                continue;
            }
            let support = support.map(str::to_owned);
            self.motion.push(PreparedMotion {
                contact,
                motion: witness,
                support,
            });
        }
    }

    /// Adopt only motion that passed final disclosure in captured body order.
    /// The ordinary contact remains usable when its optional proof expired.
    pub(crate) fn admit_witnessed_motion(&mut self, withdrawn: impl Iterator<Item = usize>) {
        let mut withdrawn = withdrawn.peekable();
        for prepared in std::mem::take(&mut self.motion) {
            while withdrawn.peek().is_some_and(|index| *index < prepared.contact) {
                withdrawn.next();
            }
            if withdrawn.peek() == Some(&prepared.contact) {
                continue;
            }
            let contact = &mut self.entities[prepared.contact];
            contact.position = prepared.motion.end_position();
            contact.position_measured_at = Some(prepared.motion.end_time());
            contact.support_surface_id = prepared.support;
            contact.witnessed_motion = prepared.motion.is_playable().then_some(prepared.motion);
        }
    }
}

#[derive(PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct BodyIdentity {
    #[serde(skip_serializing_if = "Option::is_none")]
    known_name: Option<JsText>,
    #[serde(skip_serializing_if = "Option::is_none")]
    nickname: Option<JsText>,
    revision: u64,
}

#[derive(PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct ObservedAt {
    kind: &'static str,
    modality: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    measurement_at: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    acquired_at: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    confirmed_through: Option<f64>,
}

#[derive(PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct ObservationItems {
    items: Vec<CarriedItem>,
    #[serde(skip_serializing_if = "Option::is_none")]
    measurement_at: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    confirmed_through: Option<f64>,
}

#[derive(PartialEq, Serialize)]
pub struct BodySize {
    pub width: f64,
    pub height: f64,
}

#[derive(PartialEq, Serialize)]
struct Heat {
    lit: bool,
}

#[derive(PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct TradeSummary {
    scope: String,
    person_id: String,
    person_name: JsText,
    labels: TradeLabels,
    offers: Vec<openlegend_simulation::handover::GiftHead>,
    revision: String,
}

#[derive(PartialEq, Serialize)]
struct TradeLabels {
    title: Arc<str>,
}

#[derive(PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct StorageHint {
    container_id: String,
    placement_revision: u64,
    #[serde(skip_serializing_if = "Option::is_none")]
    revision: Option<u64>,
}

#[derive(PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct StationaryPoseAnimation {
    clip: String,
    from_phase: f64,
    until_phase: f64,
    from_heading: f64,
    until_heading: f64,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct StationaryPoseView {
    reference: String,
    from: f64,
    until: f64,
    from_root: Point,
    until_root: Point,
    fit_sha256: String,
    body_height: f64,
    guard: bool,
    animation: StationaryPoseAnimation,
    shapes: Vec<StationaryCombatSphere>,
}

impl PartialEq for StationaryPoseView {
    fn eq(&self, other: &Self) -> bool {
        // An equivalent snapshot may carry a newly sealed nonce.
        self.from == other.from
            && self.from_root == other.from_root
            && self.fit_sha256 == other.fit_sha256
            && self.body_height == other.body_height
            && self.animation == other.animation
            && self.shapes == other.shapes
    }
}

/// The exact ordinary `EntityView` fields backed by permitted capture families.
#[derive(PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ObservedEntity {
    id: String,
    body_reference: String,
    context_action_revision: String,
    #[serde(flatten)]
    display: Named,
    #[serde(skip_serializing_if = "Option::is_none")]
    identity: Option<BodyIdentity>,
    #[serde(skip_serializing_if = "Option::is_none")]
    attention_preference: Option<bool>,
    observation: ObservedAt,
    kind: Arc<str>,
    subtype: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    body_plan: Option<BodyPlan>,
    #[serde(skip_serializing_if = "Option::is_none")]
    icon: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    art: Option<PublicArt>,
    #[serde(skip_serializing_if = "Option::is_none")]
    storage: Option<StorageHint>,
    #[serde(skip_serializing_if = "Option::is_none")]
    portrait: Option<PublicArt>,
    status_effects: Vec<StatusEffectProjection>,
    #[serde(skip_serializing_if = "Option::is_none")]
    attributes: Option<Vec<AttributeView>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    health: Option<f64>,
    observed_moving: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    witnessed_motion: Option<Arc<WitnessedContactMotion>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    combat_pose: Option<StationaryPoseView>,
    position: Point,
    #[serde(skip_serializing_if = "Option::is_none")]
    position_measured_at: Option<f64>,
    support_surface_id: Option<String>,
    heading: f64,
    #[serde(skip_serializing_if = "Option::is_none")]
    assembly: Option<ObservedAssembly>,
    appearance: JsText,
    #[serde(skip_serializing_if = "Option::is_none")]
    worn_appearance: Option<String>,
    radius: f64,
    body_size: BodySize,
    action_animation: Option<ObservedActionAnimation>,
    #[serde(skip_serializing_if = "Option::is_none")]
    work_animation: Option<ObservedWork>,
    #[serde(skip_serializing_if = "Option::is_none")]
    crossing_pace: Option<f64>,
    status: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    description: Option<JsText>,
    #[serde(skip_serializing_if = "Option::is_none")]
    quantity: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    heat: Option<Heat>,
    #[serde(skip_serializing_if = "Option::is_none")]
    body_state: Option<&'static str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    contents: Option<Vec<ObservedPileItem>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    observed_carried: Option<ObservationItems>,
    #[serde(skip_serializing_if = "Option::is_none")]
    can_talk: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    talk_requires_ai: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    talk_unavailable_reason: Option<Arc<str>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    communication_reference: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    trade: Option<TradeSummary>,
}

/// Reserve detached application entities before cloning their selected values.
/// The owning read remains necessary through final disclosure. Independent
/// outgoing bytes keep their own reservation. The first optional motion
/// index lets the caller defer funding any overlays until the rest is built.
pub fn prepare_contacts(
    read: &PlayerPerception<'_>,
    policy: &ObservedPolicy,
    references: &PlayerReferences<'_>,
    player_can_speak: bool,
    trade_reader_revision: &str,
    inspected_storage: Option<(&str, u64)>,
    #[cfg(feature = "benchmark-visibility")]
    benchmark: Option<&openlegend_simulation::runtime::benchmark_visibility::Frame>,
    budget: &ByteBudget,
) -> Result<(PreparedContacts, Option<usize>), SceneError> {
    if read.trade_terms != "none"
        || !references.matches_reader(read.world_id, read.actor_id)
    {
        return Err(SceneError::Capture);
    }
    #[cfg(feature = "benchmark-visibility")]
    if let Some(frame) = benchmark {
        return Ok((benchmark::contacts(frame, read.at, policy, budget)?, None));
    }
    let count = read.bodies().len();
    let bytes = count
        .checked_mul(size_of::<ObservedEntity>())
        .ok_or(SceneError::Capacity)?;
    let mut custody = budget
        .reserve(bytes.saturating_add(read.current_place_label.map_or(0, JsText::storage_bytes)))?;
    let mut entities = Vec::new();
    entities
        .try_reserve_exact(count)
        .map_err(|_| SceneError::Capacity)?;
    let mut first_motion = None;
    let contact = |id: &str| visible_contact(read, references, id);
    for (index, row) in read.bodies().enumerate() {
        let row = row.ok_or(SceneError::Capture)?;
        let bound = row.projection_bytes().ok_or(SceneError::Capacity)?;
        custody.resize(
            custody
                .bytes()
                .checked_add(bound)
                .ok_or(SceneError::Capacity)?,
        )?;
        if first_motion.is_none() && row.witnessed_motion().is_some() {
            first_motion = Some(index);
        }
        entities.push(project_contact(
            row,
            read.sight_confirmed_through,
            policy,
            references,
            player_can_speak,
            trade_reader_revision,
            inspected_storage,
            &contact,
        )?);
    }
    Ok((
        PreparedContacts {
            entities,
            current_place_label: read.current_place_label.cloned(),
            sight_confirmed_through: read.sight_confirmed_through,
            motion: Vec::new(),
            custody,
        },
        first_motion,
    ))
}

/// The name that this viewer's own list gives a body, if the body is on that list.
pub(super) fn visible_contact(
    read: &PlayerPerception<'_>,
    references: &PlayerReferences<'_>,
    id: &str,
) -> Result<Option<String>, SceneError> {
    let row = read.bodies().flatten().find(|row| row.source_id == id);
    Ok(row.map(|row| references.contact(row.source_id, row.physical_life.unwrap_or(0), row.lease_id))
        .transpose()?)
}

fn project_contact(
    row: PlayerObservedBody<'_>,
    sight: Option<f64>,
    policy: &ObservedPolicy,
    references: &PlayerReferences<'_>,
    player_can_speak: bool,
    trade_reader_revision: &str,
    inspected_storage: Option<(&str, u64)>,
    contact: &dyn Fn(&str) -> Result<Option<String>, SceneError>,
) -> Result<ObservedEntity, SceneError> {
    let received = row.body_facet().ok_or(SceneError::Capture)?;
    let SensoryFacet::Body { body } = &received.value else {
        return Err(SceneError::Capture);
    };
    let time = |at| (Some(at) != sight).then_some(at);
    let (measured, acquired, confirmed) = received.description_support.as_ref().map_or(
        (
            received.value_measured_through,
            received.value_acquired_at,
            received.confirmed_through,
        ),
        |detail| {
            (
                detail.description_measured_through,
                detail.description_acquired_at,
                detail.confirmed_through,
            )
        },
    );
    let id = references.contact(row.source_id, row.physical_life.unwrap_or(0), row.lease_id)?;
    let body_reference = references.body(row.source_id, row.physical_life.unwrap_or(0))?;
    let mut description = body.description.as_ref();
    let mut description_selected = false;
    let mut attributes = None;
    let mut health = None;
    let mut observed_moving = false;
    let mut contents = None;
    let mut observed_carried = None;
    for facet in row.facets() {
        match &facet.value {
            SensoryFacet::Description { text } if !description_selected => {
                description_selected = true;
                if facet.role == FacetRole::Direct {
                    description = Some(text);
                }
            }
            SensoryFacet::ObservedMotion { .. } => observed_moving = true,
            SensoryFacet::PublicAttributes { attributes: values } if attributes.is_none() => {
                health = values
                    .iter()
                    .find(|value| value.body_health.unwrap_or(false))
                    .and_then(|attribute| match attribute.value.as_ref()? {
                        AttributeValue::Number(number) => Some(*number),
                        _ => None,
                    });
                attributes = Some(values.clone());
            }
            SensoryFacet::PileContents { items } if contents.is_none() => {
                contents = Some(items.clone())
            }
            SensoryFacet::Carried { items } if observed_carried.is_none() => {
                observed_carried = Some(ObservationItems {
                    items: items.clone(),
                    measurement_at: time(facet.value_measured_through),
                    confirmed_through: time(facet.confirmed_through),
                })
            }
            _ => {}
        }
    }
    let action_animation = body
        .animation
        .as_ref()
        .and_then(Option::as_ref)
        .map(|animation| {
            let mut selected = animation.clone();
            selected.id =
                references.personal_source(&("outward-action", &received.id, &animation.id))?;
            Ok::<_, serde_json::Error>(selected)
        })
        .transpose()?;
    let work_animation = body.work.as_ref().map(|work| {
        Ok::<_, SceneError>(ObservedWork {
            id: references.personal_source(&("outward-action", &received.id, &work.id))?,
            contact: work.contact.as_deref().map(contact).transpose()?.flatten(),
            ..work.clone()
        })
    }).transpose()?;
    let portrait = row
        .actor
        .then(|| {
            body.appearance
                .as_unicode()
                .and_then(|key| policy.portraits.get(key))
                .cloned()
        })
        .flatten();
    let kind = policy
        .body_kinds
        .get(&body.kind)
        .unwrap_or(&policy.fallback_body_kind)
        .clone();
    let trade = if row.trade_contact {
        Some(trade_summary(
            &row,
            &id,
            policy,
            references,
            trade_reader_revision,
        )?)
    } else {
        None
    };
    let storage = body.storage.as_ref().map(|storage| StorageHint {
        container_id: id.clone(),
        placement_revision: storage.placement_revision,
        revision: inspected_storage.filter(|(id, _)| *id == row.source_id).map(|(_, revision)| revision),
    });
    let assembly = body.assembly.as_ref().map(|assembly| {
        // A rendered part identifies one actual observation within this structure.
        // Views cannot use these references as internal material or authority IDs.
        let mut outward = assembly.clone();
        let part_ref = |id: &str| references.personal_source(&("assembly-part", &body_reference, id));
        let shapes = match &mut outward {
            ObservedAssembly::GroundedBoundary { parts, shapes, .. } => {
                for part in parts {
                    part.id = part_ref(&part.id)?;
                }
                shapes
            }
            ObservedAssembly::FlexibleBays { parts, shapes, .. } => {
                for part in parts {
                    part.id = part_ref(&part.id)?;
                }
                shapes
            }
        };
        for shape in shapes {
            shape.id = part_ref(&shape.id)?;
        }
        Ok::<_, serde_json::Error>(outward)
    }).transpose()?;
    Ok(ObservedEntity {
        id,
        body_reference,
        context_action_revision: references.context_action(row.context)?,
        display: row.name.clone(),
        identity: row.name_revision.map(|revision| BodyIdentity {
            known_name: row.known_name.cloned(),
            nickname: row.nickname.cloned(),
            revision,
        }),
        attention_preference: row.attention_preference,
        observation: ObservedAt {
            kind: "current",
            modality: "sight",
            measurement_at: time(measured),
            acquired_at: time(acquired),
            confirmed_through: time(confirmed),
        },
        kind: kind.clone(),
        subtype: body.subtype.clone().unwrap_or_else(|| body.kind.clone()),
        body_plan: body.body_plan,
        icon: body.icon.clone(),
        art: if &*kind == "resource" {
            body.subtype
                .as_ref()
                .and_then(|value| policy.item_art.get(value))
                .cloned()
        } else {
            None
        },
        portrait,
        storage,
        status_effects: body.effects.clone().unwrap_or_default(),
        attributes,
        health,
        observed_moving,
        witnessed_motion: None,
        combat_pose: None,
        position: body.position,
        position_measured_at: (row.ground_playback_target || kind.as_ref() == "animal")
            .then(|| received.pose_support.as_ref().map(|support| support.pose_measured_through))
            .flatten(),
        support_surface_id: body.support_surface_id.clone(),
        heading: body.heading,
        assembly,
        appearance: body.appearance.clone(),
        worn_appearance: None,
        radius: body.radius,
        body_size: BodySize {
            width: body.radius * 2.0,
            height: body.height,
        },
        action_animation,
        work_animation,
        crossing_pace: body.appearance.as_unicode()
            .and_then(|key| policy.crossing_paces.get(key)).copied(),
        status: body
            .outward
            .iter()
            .filter(|entry| !entry.is_empty())
            .map(String::as_str)
            .collect::<Vec<_>>()
            .join(", "),
        description: description.filter(|name| !name.is_empty()).cloned(),
        quantity: body.quantity,
        heat: body.heat_lit.map(|lit| Heat { lit }),
        body_state: match body.remains_phase {
            Some(RemainsPhase::Fresh) => Some("dead"),
            Some(RemainsPhase::Rotting) => Some("rotting"),
            _ if body.outward[0].as_str() == policy.downed_outward.as_ref() => Some("incapacitated"),
            _ => None,
        },
        contents,
        observed_carried,
        can_talk: row
            .context.target_understands_speech
            .then_some(body.outward[0] == "alive" && player_can_speak),
        talk_requires_ai: row.context.target_understands_speech.then_some(row.talk_requires_ai),
        talk_unavailable_reason: (row.context.target_understands_speech && !player_can_speak)
            .then(|| policy.talk_unavailable.clone()),
        communication_reference: row
            .context.target_understands_speech
            .then_some(row.communication_id)
            .flatten()
            .map(|id| references.person(id))
            .transpose()?,
        trade,
    })
}

fn trade_summary(
    row: &PlayerObservedBody<'_>,
    contact: &str,
    policy: &ObservedPolicy,
    references: &PlayerReferences<'_>,
    reader: &str,
) -> Result<TradeSummary, SceneError> {
    let disclose = references.personal_source(&("trade-disclosures", row.source_id, row.gift_heads))?;
    let revision = references.personal_source(&(
        "trade-reader",
        row.source_id,
        row.gift_heads,
        [(); 0],
        reader,
        disclose,
    ))?;
    Ok(TradeSummary {
        scope: references.trade_draft(row.subject, contact, row.physical_life.unwrap_or(0))?,
        person_id: contact.to_owned(),
        person_name: row.name.name.clone(),
        labels: TradeLabels {
            title: policy.trade_title.clone(),
        },
        offers: row.gift_heads.to_vec(),
        revision,
    })
}

impl ObservedEntity {
    pub(crate) fn id(&self) -> &str {
        &self.id
    }
    pub(crate) fn delta<'a>(&'a self, before: &'a Self) -> EntityFields<'a> {
        EntityFields {
            before,
            after: self,
        }
    }
}

pub(crate) struct EntityFields<'a> {
    before: &'a ObservedEntity,
    after: &'a ObservedEntity,
}

impl EntityFields<'_> {
    pub(crate) fn removed(&self) -> Vec<&'static str> {
        use super::delta::removed;
        let Self { before, after } = self;
        removed!(before,after;
            "nameForm"=>display.name_form,"indefiniteArticle"=>display.indefinite_article,
            "identity"=>identity,"attentionPreference"=>attention_preference,"bodyPlan"=>body_plan,
            "icon"=>icon,"art"=>art,"storage"=>storage,"portrait"=>portrait,"attributes"=>attributes,"health"=>health,
            "description"=>description,"quantity"=>quantity,"heat"=>heat,"bodyState"=>body_state,
            "witnessedMotion"=>witnessed_motion,"combatPose"=>combat_pose,"positionMeasuredAt"=>position_measured_at,
            "wornAppearance"=>worn_appearance,"assembly"=>assembly,"workAnimation"=>work_animation,
            "crossingPace"=>crossing_pace,
            "contents"=>contents,"observedCarried"=>observed_carried,"canTalk"=>can_talk,
            "talkRequiresAi"=>talk_requires_ai,"talkUnavailableReason"=>talk_unavailable_reason,
            "communicationReference"=>communication_reference,"trade"=>trade,
        )
    }
}
impl Serialize for EntityFields<'_> {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        use super::delta::fields;
        use serde::ser::SerializeMap;
        let Self { before, after } = self;
        let mut map = serializer.serialize_map(None)?;
        fields!(map,before,after;required {
          "bodyReference"=>body_reference,"contextActionRevision"=>context_action_revision,
          "name"=>display.name,"observation"=>observation,"kind"=>kind,"subtype"=>subtype,
          "statusEffects"=>status_effects,"observedMoving"=>observed_moving,"position"=>position,
          "supportSurfaceId"=>support_surface_id,"heading"=>heading,"appearance"=>appearance,
          "radius"=>radius,"bodySize"=>body_size,"actionAnimation"=>action_animation,"status"=>status,
        } optional {
          "nameForm"=>display.name_form,"indefiniteArticle"=>display.indefinite_article,
          "identity"=>identity,"attentionPreference"=>attention_preference,"bodyPlan"=>body_plan,
          "icon"=>icon,"art"=>art,"storage"=>storage,"portrait"=>portrait,"attributes"=>attributes,"health"=>health,
          "description"=>description,"quantity"=>quantity,"heat"=>heat,"bodyState"=>body_state,
          "witnessedMotion"=>witnessed_motion,"combatPose"=>combat_pose,"positionMeasuredAt"=>position_measured_at,
          "wornAppearance"=>worn_appearance,"assembly"=>assembly,"workAnimation"=>work_animation,
          "crossingPace"=>crossing_pace,
          "contents"=>contents,"observedCarried"=>observed_carried,"canTalk"=>can_talk,
          "talkRequiresAi"=>talk_requires_ai,"talkUnavailableReason"=>talk_unavailable_reason,
          "communicationReference"=>communication_reference,"trade"=>trade,
        });
        map.end()
    }
}
