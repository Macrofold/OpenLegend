//! Target confirmation and attack commitment share exact physical life IDs.
//! The host owns the expiring offer, while the world retains the approval.
use super::{ContactInjury, ContactKind, ContactRead};
use crate::execution::ExecutionError;
use crate::host::retained_size::{heap_record, heap_sum};
use crate::host::{ByteBudget, ByteReservation};
use crate::simulation::InstalledWorld;
use crate::state::Entity;
use crate::text::{JsText, TextRef};
use crate::values::{deserialize_safe_integer, is_safe_record_id};
use crate::worlds::base_decision_offers::NativeStrikeRead;
use serde::{Deserialize, Serialize};
use std::mem::size_of;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StrikePermission {
    actor_id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    source_life: u64,
    target_id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    target_life: u64,
    attack_digest: String,
}

heap_record!(StrikePermission {
    actor_id,
    source_life,
    target_id,
    target_life,
    attack_digest
});

pub(crate) enum Review {
    Allowed,
    Required,
    Changed,
}

/// The installed world picks which lives can be finished after collapse.
pub(crate) fn protected_target(installed: &InstalledWorld, target: &Entity) -> bool {
    installed.body_policy.as_ref().zip(target.actor.as_ref()).is_some_and(|(body, actor)| {
        let body = body.value();
        body.zero_health.outcome(&actor.controller) == Some(crate::body::ZeroHealthOutcome::Die)
            && body.lethal_attack_review.as_ref().is_some_and(|rule| {
                rule.includes_target(
                    &target.id,
                    &actor.controller,
                    actor.capabilities.as_ref().is_some_and(|value| value.cognition),
                )
            })
    })
}

pub(crate) fn downed_target(installed: &InstalledWorld, target: &Entity) -> bool {
    collapsed(target) && protected_target(installed, target) && can_finish_on_support(target)
}

fn collapsed(target: &Entity) -> bool {
    target.actor.as_ref().is_some_and(|actor| {
        actor.alive && actor.incapacitated && actor.health == 0.0
    })
}

fn can_finish_on_support(target: &Entity) -> bool {
    target.actively_participates()
        && target.world_support().is_some()
        && target.spatial.fall_velocity.is_none()
        && target.spatial.flight.is_none()
}

/// A physical contact with a protected downed body still stops the attack.
/// Effects such as wounds require a bound final blow and current support.
pub(crate) fn protects_downed_from_harm(
    installed: &InstalledWorld,
    target: &Entity,
    final_blow: bool,
) -> bool {
    collapsed(target) && protected_target(installed, target)
        && !(final_blow && can_finish_on_support(target))
}

pub(crate) fn approved_target(source: &Entity, target: &Entity) -> bool {
    source.physical_life().is_some_and(|life| {
        target.actor.as_ref().and_then(|actor| actor.final_blow_approvals.as_ref())
            .and_then(|entries| entries.get(&source.id)) == Some(&life)
    })
}

/// The attack acquired this binding when its selected body was already down.
/// Renewing aim or colliding with another body cannot transfer it.
pub(crate) fn attack_names_approved_target(
    action: &crate::state::Action,
    source: &Entity,
    target: &Entity,
) -> bool {
    action.lethal_permission.as_ref().is_some_and(|permission| {
        permission.names_target(target)
            && permission.valid_for_source(source)
            && approved_target(source, target)
    })
}

impl StrikePermission {
    /// Heap retained by an independently owned review copy.
    pub fn retained_bytes(&self) -> Option<usize> {
        use crate::host::retained_size::HeapBytes;
        self.heap_bytes()
    }

    pub fn target_id(&self) -> &str {
        &self.target_id
    }

    pub fn target_life(&self) -> u64 {
        self.target_life
    }

    /// The one-shot binding can finish only the body that was approved and
    /// selected for that action. Eligibility is checked again at contact.
    pub(crate) fn names_target(&self, target: &Entity) -> bool {
        self.target_id == target.id && target.physical_life() == Some(self.target_life)
    }

    pub(crate) fn valid_for_source(&self, actor: &Entity) -> bool {
        actor
            .physical_life()
            .is_some_and(|life| self.valid_for_flight(&actor.id, life, &self.attack_digest))
    }

    pub(crate) fn valid_for_flight(&self, source: &str, life: u64, digest: &str) -> bool {
        self.actor_id == source
            && self.source_life == life
            && is_safe_record_id(&self.target_id)
            && self.target_life <= crate::identity::MAX_SAFE_INTEGER
            && self.attack_digest == digest
            && digest.len() == 64
            && digest.bytes().all(|byte| byte.is_ascii_hexdigit())
    }

    pub(crate) fn valid_for_action(&self, actor: &Entity, target: &str, life: u64) -> bool {
        self.actor_id == actor.id
            && actor.physical_life() == Some(self.source_life)
            && self.target_id == target
            && self.target_life == life
            && is_safe_record_id(target)
            && self.attack_digest.len() == 64
            && self
                .attack_digest
                .bytes()
                .all(|byte| byte.is_ascii_hexdigit())
    }
}

pub(crate) fn strike_digest(
    definition: ContactRead<'_>,
    injury: ContactInjury,
    budget: &ByteBudget,
) -> Result<(String, ByteReservation), ExecutionError> {
    // Use the existing exact text codec. This work only runs when issuing or
    // checking a confirmation. Nonlethal ordinary strikes use the scalars.
    #[derive(Serialize)]
    #[serde(untagged)]
    enum Selected<'a> {
        Natural(&'a NativeStrikeRead),
        Equipped(&'a str, &'a crate::values::DefinitionPin),
    }
    let attack = match definition.kind {
        ContactKind::Natural(strike) => Selected::Natural(strike),
        ContactKind::Equipped { item_id, definition } => Selected::Equipped(item_id, &definition.pin),
    };
    let selected = (
        attack,
        injury.outgoing,
        injury.susceptibility,
        injury.incoming,
    );
    let bytes =
        crate::encoding::json_record_len(&selected).map_err(|_| ExecutionError::Invariant)?;
    let custody = budget.reserve(bytes.checked_add(128).ok_or(ExecutionError::Capacity)?)?;
    let canonical =
        crate::encoding::json_record(&selected).map_err(|_| ExecutionError::Invariant)?;
    Ok((crate::encoding::sha256_hex(canonical.as_bytes()), custody))
}

pub(crate) fn prepare(
    source: &Entity,
    target: &Entity,
    definition: ContactRead<'_>,
    injury: ContactInjury,
    budget: &ByteBudget,
) -> Result<(StrikePermission, ByteReservation), ExecutionError> {
    let (attack_digest, _temporary) = strike_digest(definition, injury, budget)?;
    prepare_digest(source, target, &attack_digest, budget)
}

pub(crate) fn prepare_digest(
    source: &Entity,
    target: &Entity,
    attack_digest: &str,
    budget: &ByteBudget,
) -> Result<(StrikePermission, ByteReservation), ExecutionError> {
    let storage = budget.reserve(
        heap_sum([
            size_of::<StrikePermission>(),
            source.id.len(),
            target.id.len(),
            attack_digest.len(),
        ])
        .ok_or(ExecutionError::Capacity)?,
    )?;
    Ok((
        StrikePermission {
            actor_id: source.id.clone(),
            source_life: source.physical_life().ok_or(ExecutionError::MissingActor)?,
            target_id: target.id.clone(),
            target_life: target.physical_life().ok_or(ExecutionError::MissingActor)?,
            attack_digest: attack_digest.into(),
        },
        storage,
    ))
}

pub(crate) fn check_damage(
    installed: &InstalledWorld,
    source: &Entity,
    target: &Entity,
    maximum: f64,
    permission: Option<&StrikePermission>,
    current_digest: impl FnOnce() -> Result<(String, ByteReservation), ExecutionError>,
) -> Result<Review, ExecutionError> {
    if let Some(permission) = permission {
        if !permission.valid_for_source(source) || !permission.names_target(target)
            || !downed_target(installed, target) || !approved_target(source, target)
        {
            return Ok(Review::Changed);
        }
        let (current, _custody) = current_digest()?;
        return Ok(if current == permission.attack_digest {
            Review::Allowed
        } else {
            Review::Changed
        });
    }
    if maximum == 0.0 || !downed_target(installed, target) || approved_target(source, target) {
        return Ok(Review::Allowed);
    }
    require_public_target_condition(installed)?;
    Ok(Review::Required)
}

pub(crate) fn require_public_target_condition(installed: &InstalledWorld) -> Result<(), ExecutionError> {
    // A conditional dialog would disclose private target health. The current
    // player danger contract selects this control only for public body health.
    if !installed.attributes.values().any(|definition| {
        let definition = definition.value();
        definition.implementation == "native-health-v1" && definition.disclosure == "public"
    }) {
        return Err(ExecutionError::UnsupportedFamily);
    }
    Ok(())
}

/// A qualified, scoped player-facing offer. It remains owned by the completed
/// command until the host publishes it with its original receipt.
pub struct StrikeReviewOffer {
    pub permission: StrikePermission,
    pub title: String,
    pub description: String,
    pub confirm_label: JsText,
    pub cancel_label: String,
    pub view: crate::activity::ActivityView,
    _custody: ByteReservation,
}

pub(crate) enum ReviewControl {
    Attack { ranged: bool },
    Prepare { ranged: bool },
    ReleaseShot,
}

/// Result of a covered timed release that requires current approval. The
/// clock has disarmed the old intention. Only its owner may offer a new review.
pub struct TimedReleaseReview {
    action: String,
    offer: StrikeReviewOffer,
    _custody: ByteReservation,
}

impl TimedReleaseReview {
    pub fn actor_id(&self) -> &str {
        &self.offer.permission.actor_id
    }

    pub fn action_id(&self) -> &str {
        &self.action
    }

    pub fn offer(&self) -> &StrikeReviewOffer {
        &self.offer
    }

    pub(crate) fn prepare(
        state: &crate::simulation::SimulationState,
        action_id: &str,
        permission: StrikePermission,
        custody: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        use crate::host::retained_size::HeapBytes;
        let actor = &permission.actor_id;
        let action = state.physical.entities.get(actor)
            .and_then(|entity| entity.actor.as_ref())
            .and_then(|actor| actor.action.as_ref())
            .filter(|action| action.id == action_id)
            .ok_or(ExecutionError::Invariant)?;
        let (view, storage, control) = if action.ranged.is_some() {
            let (view, storage) =
                ranged_activity_view(state, actor, action, Some(permission.target_id()), budget)?;
            (view, storage, ReviewControl::ReleaseShot)
        } else {
            let active = state.activity.active(action_id)
                .map_err(ExecutionError::Activity)?
                .ok_or(ExecutionError::Invariant)?;
            let storage = budget.reserve(active.view.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
            (active.view.clone(), storage, ReviewControl::Attack { ranged: false })
        };
        let name_storage = budget.reserve(action_id.len())?;
        Ok(Self {
            action: action_id.into(),
            offer: StrikeReviewOffer::new(
                permission, custody, view, storage, &state.installed, control,
            )?,
            _custody: name_storage,
        })
    }
}

impl StrikeReviewOffer {
    pub(crate) fn new(
        permission: StrikePermission,
        mut custody: ByteReservation,
        view: crate::activity::ActivityView,
        view_custody: ByteReservation,
        installed: &InstalledWorld,
        control: ReviewControl,
    ) -> Result<Self, ExecutionError> {
        let policy = installed
            .body_policy
            .as_ref()
            .and_then(|policy| policy.value().lethal_attack_review.as_ref())
            .ok_or(ExecutionError::Invariant)?;
        let ranged = match control {
            ReviewControl::Attack { ranged } | ReviewControl::Prepare { ranged } => ranged,
            ReviewControl::ReleaseShot => true,
        };
        let confirm_label = TextRef::from(policy.confirm_label.as_str());
        let description = if ranged {
            &policy.ranged_description
        } else {
            &policy.description
        };
        custody.resize(
            heap_sum([
                custody.bytes(),
                size_of::<Self>() - size_of::<StrikePermission>(),
                policy.title.len(),
                description.len(),
                confirm_label.storage_bytes(),
                policy.cancel_label.len(),
            ])
            .ok_or(ExecutionError::Capacity)?,
        )?;
        custody.merge(view_custody)?;
        Ok(Self {
            permission,
            title: policy.title.clone(),
            description: description.to_owned(),
            confirm_label: confirm_label.to_owned(),
            cancel_label: policy.cancel_label.clone(),
            view,
            _custody: custody,
        })
    }
}

/// Prepare the range control's private activity label from the current permitted
/// target chosen by launch review, and fund the copy independently of the action.
pub(crate) fn ranged_activity_view(
    state: &crate::simulation::SimulationState,
    actor: &str,
    action: &crate::state::Action,
    reviewed_target: Option<&str>,
    budget: &ByteBudget,
) -> Result<(crate::activity::ActivityView, ByteReservation), ExecutionError> {
    use crate::activity::ActivityView;
    use crate::host::retained_size::HeapBytes;
    let aim = action.ranged.as_ref().ok_or(ExecutionError::Invariant)?;
    let policy = state
        .installed
        .manifest
        .ranged_policy
        .as_ref()
        .ok_or(ExecutionError::Invariant)?;
    let tool = state
        .installed
        .retained
        .items
        .get(&aim.tool.id)
        .ok_or(ExecutionError::Invariant)?;
    let names = crate::worlds::InstalledPersonalNameReader::prepare(
        &state.physical,
        &state.reception,
        &state.installed,
        &state.experience,
        actor,
    )?;
    let target = reviewed_target
        .or_else(|| aim.aim_target.as_ref().map(|subject| subject.id.as_str()))
        .map(|id| names.capture_observer_name(id, budget))
        .transpose()?;
    let view_bytes = heap_sum([
        policy.action_label.len() * 2,
        tool.named.name.storage_bytes(),
        target
            .as_ref()
            .map_or(0, |label| label.name().name.storage_bytes()),
    ])
    .ok_or(ExecutionError::Capacity)?;
    let mut storage = budget.reserve(view_bytes)?;
    let view = ActivityView {
        name: policy.action_label.as_str().into(),
        actor: None,
        tool: Some(tool.named.name.clone()),
        target: target.as_ref().map(|label| label.name().name.clone()),
        facts: Vec::new(),
        children: None,
        result: None,
    };
    storage.resize(view.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
    Ok((view, storage))
}

pub(crate) enum ChosenContact {
    Npc,
    Player(Option<Box<StrikePermission>>),
}

/// Issued only by the typed browser command entry.
pub(crate) struct PlayerStrike<'a> {
    pub permission: Option<&'a StrikePermission>,
    pub equipment_revision: Option<u64>,
    pub execution: Option<crate::attack_execution::PlayerAttackInput>,
}
