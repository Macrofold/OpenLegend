//! Public body projection. Every personal alias, pose and detail is drawn
//! from the selected observer's retained current facets.

use super::PublicArt;
use super::SceneError;
use crate::player_references::{CombatPoseStamp, PlayerReferences};
use indexmap::IndexMap;
use openlegend_simulation::{
    capture::{PlayerObservedBody, PlayerPerception, WitnessedContactMotion},
    host::{ByteBudget, ByteReservation},
    reception::{AttributeView, CarriedItem, FacetRole, ObservedPileItem, SensoryFacet},
    state::{Named, Point},
    text::JsText,
    values::AttributeValue,
    worlds::base_observed::{
        BodyPlan, ObservedActionAnimation, ObservedAssembly, RemainsPhase, StatusEffectProjection,
    },
};
use serde::{Deserialize, Serialize};
use std::{mem::size_of, sync::Arc};

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ObservedPolicy {
    /// The installed world's public kinds for each supported physical kind.
    body_kinds: IndexMap<String, Arc<str>>,
    fallback_body_kind: Arc<str>,
    #[serde(default)]
    portraits: IndexMap<String, PublicArt>,
    #[serde(default)]
    pub(super) item_art: IndexMap<String, PublicArt>,
    talk_unavailable: Arc<str>,
    trade_title: Arc<str>,
}

pub struct PreparedContacts {
    pub entities: Vec<ObservedEntity>,
    pub current_place_label: Option<JsText>,
    pub sight_confirmed_through: Option<f64>,
    motion: Vec<PreparedMotion>,
    first_combat_pose: Option<usize>,
    custody: ByteReservation,
}

struct PreparedMotion {
    contact: usize,
    motion: Arc<WitnessedContactMotion>,
    support: Option<String>,
}

impl PreparedContacts {
    /// Detailed picking is optional until the ordinary view and its motion
    /// paths are funded. A tight view budget keeps the ordinary contact.
    pub(crate) fn prepare_combat_poses(
        &mut self,
        read: &PlayerPerception<'_>,
        references: &PlayerReferences<'_>,
    ) {
        let Some(first) = self.first_combat_pose.take() else { return };
        let mut motion = self.motion.iter().peekable();
        for (index, row) in read.bodies().enumerate().skip(first) {
            let Some(row) = row else { continue };
            let Some(sample) = row.combat_pose else { continue };
            while motion.peek().is_some_and(|prepared| prepared.contact < index) { motion.next(); }
            let has_motion = motion.peek().is_some_and(|prepared| prepared.contact == index);
            if sample.requires_witnessed_motion && !has_motion {
                continue;
            }
            let mut has_span = sample.from.at < sample.until.at && has_motion;
            let interior_bytes = if has_span {
                sample.intermediate.len() * (size_of::<CombatShapeKnot>() + size_of::<Point>() * sample.shapes.len())
            } else { 0 };
            let bytes = crate::player_references::PRIVATE_CURSOR_BYTES + sample.fit_id.len()
                + sample.clip.len() + sample.strike_attachment.as_ref().map_or(0, String::len)
                + size_of::<CombatSphereView>() * sample.shapes.len();
            let size = self.custody.bytes();
            let fixed = size.saturating_add(bytes);
            if self.custody.resize(fixed.saturating_add(interior_bytes)).is_err() {
                if !has_span || self.custody.resize(fixed).is_err() { break; }
                has_span = false;
            }
            let from = if has_span { sample.from } else { sample.until };
            let contact = &mut self.entities[index];
            let Some(reference) = references.seal_combat_pose(&CombatPoseStamp {
                contact: contact.id.as_str(),
                fit: &sample.fit_id,
                clip: &sample.clip,
                from,
                until: sample.until,
                body_height: sample.body_height,
                guard: sample.guard,
            }) else {
                let _ = self.custody.resize(size);
                continue;
            };
            contact.combat_pose = Some(CombatPoseView {
                reference,
                from: from.at,
                until: sample.until.at,
                from_root: from.origin,
                until_root: sample.until.origin,
                fit_sha256: sample.fit_id.clone(),
                body_height: sample.body_height,
                guard: sample.guard,
                strike_attachment: sample.strike_attachment.clone(),
                requires_witnessed_motion: sample.requires_witnessed_motion,
                animation: CombatAnimationView {
                    clip: sample.clip.clone(),
                    from_phase: from.phase,
                    until_phase: sample.until.phase,
                    from_heading: from.heading,
                    until_heading: sample.until.heading,
                },
                shapes: sample.shapes.iter().enumerate().map(|(index, shape)| CombatSphereView {
                    center: if has_span { shape.center } else { sample.end_centers.get(index).copied().unwrap_or(shape.center) },
                    end_center: if has_span { sample.end_centers.get(index).copied() } else { None },
                    radius: shape.radius,
                }).collect(),
                shape_knots: if has_span {
                    sample.intermediate.iter().map(|knot| CombatShapeKnot {
                        at: knot.at, centers: knot.centers.clone(),
                    }).collect()
                } else { Vec::new() },
            });
        }
    }

    /// Fund only the optional overlays once the ordinary view has its budget.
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
            let contact = &mut self.entities[prepared.contact];
            if withdrawn.peek() == Some(&prepared.contact) {
                if contact.combat_pose.as_ref().is_some_and(|pose| {
                    pose.requires_witnessed_motion || pose.from < pose.until
                }) {
                    contact.combat_pose = None;
                }
                continue;
            }
            if contact.combat_pose.as_ref().is_some_and(|pose| {
                pose.from == pose.until && (pose.until != prepared.motion.end_time()
                    || pose.until_root != prepared.motion.end_position())
            }) {
                contact.combat_pose = None;
            }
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
struct CombatSphereView {
    center: Point,
    #[serde(skip_serializing_if = "Option::is_none")]
    end_center: Option<Point>,
    radius: f64,
}

#[derive(PartialEq, Serialize)]
struct CombatShapeKnot {
    at: f64,
    centers: Vec<Point>,
}

#[derive(PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct CombatAnimationView {
    clip: String,
    from_phase: f64,
    until_phase: f64,
    from_heading: f64,
    until_heading: f64,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct CombatPoseView {
    reference: String,
    from: f64,
    until: f64,
    from_root: Point,
    until_root: Point,
    fit_sha256: String,
    body_height: f64,
    guard: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    strike_attachment: Option<String>,
    #[serde(skip)]
    requires_witnessed_motion: bool,
    animation: CombatAnimationView,
    shapes: Vec<CombatSphereView>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    shape_knots: Vec<CombatShapeKnot>,
}

impl PartialEq for CombatPoseView {
    fn eq(&self, other: &Self) -> bool {
        // An equivalent sample can be sealed with a new nonce. Its earlier
        // reference remains usable for that same sample on this contact.
        self.from == other.from
            && self.until == other.until
            && self.from_root == other.from_root
            && self.until_root == other.until_root
            && self.fit_sha256 == other.fit_sha256
            && self.body_height == other.body_height
            && self.guard == other.guard
            && self.strike_attachment == other.strike_attachment
            && self.animation == other.animation
            && self.shapes == other.shapes
            && self.shape_knots == other.shape_knots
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
    combat_pose: Option<CombatPoseView>,
    position: Point,
    #[serde(skip_serializing_if = "Option::is_none")]
    position_measured_at: Option<f64>,
    support_surface_id: Option<String>,
    heading: f64,
    #[serde(skip_serializing_if = "Option::is_none")]
    assembly: Option<ObservedAssembly>,
    appearance: JsText,
    radius: f64,
    body_size: BodySize,
    action_animation: Option<ObservedActionAnimation>,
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
    budget: &ByteBudget,
) -> Result<(PreparedContacts, Option<usize>), SceneError> {
    if read.trade_terms != "none"
        || !references.matches_reader(read.world_id, read.actor_id)
    {
        return Err(SceneError::Capture);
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
    let mut first_combat_pose = None;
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
        if first_combat_pose.is_none() && row.combat_pose.is_some() {
            first_combat_pose = Some(index);
        }
        entities.push(project_contact(
            row,
            read.sight_confirmed_through,
            policy,
            references,
            player_can_speak,
            trade_reader_revision,
            inspected_storage,
        )?);
    }
    Ok((
        PreparedContacts {
            entities,
            current_place_label: read.current_place_label.cloned(),
            sight_confirmed_through: read.sight_confirmed_through,
            motion: Vec::new(),
            first_combat_pose,
            custody,
        },
        first_motion,
    ))
}

fn project_contact(
    row: PlayerObservedBody<'_>,
    sight: Option<f64>,
    policy: &ObservedPolicy,
    references: &PlayerReferences<'_>,
    player_can_speak: bool,
    trade_reader_revision: &str,
    inspected_storage: Option<(&str, u64)>,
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
    let trade = if row.actor && row.trade_eligible {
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
        radius: body.radius,
        body_size: BodySize {
            width: body.radius * 2.0,
            height: body.height,
        },
        action_animation,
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
          "contents"=>contents,"observedCarried"=>observed_carried,"canTalk"=>can_talk,
          "talkRequiresAi"=>talk_requires_ai,"talkUnavailableReason"=>talk_unavailable_reason,
          "communicationReference"=>communication_reference,"trade"=>trade,
        });
        map.end()
    }
}
