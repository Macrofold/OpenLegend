//! Distinct live commands claim their issued stream before target
//! preparation. Exact historical reads separately pin the selected receipt.

use crate::{
    authority::{AccessError, Authority, AuthorizedScope, Capability, RequestScope, now_ms},
    boot::CurrentServer,
    command_epoch::{RETRY_MS, RequestIdentity},
    live_save::{AcceptedSaveInput, LiveSaves},
    npc::Director,
    player_http::{REQUEST_TIMEOUT, actions, voices::Speaker},
    player_references::{PrimaryActionSelection, ReferenceIssuer},
    spatial::AimGeometry,
    store::{AdmittedReceipt, GameplayReceipt, KnownPlaceViewPage, PlaceViewRequest, StoreError},
    wire,
    world_input::{AttackControl, AttackOperation, AttackTurn, InputScope, StorageSelection, WalkRef, WorldInputs},
    world::{ApplicationStart, PlayerHistoryRead, WorldError},
};
use axum::body::Bytes;
use openlegend_simulation::{
    attack_execution::{AttackExecutionView, PlayerAttackInput, TimedReleaseInput},
    commands::{OwnedArrangement, OwnedMove, OwnedStockSelection, SpeechTargetRole, StatusOperation},
    encoding::{json_record, sha256_hex},
    gathering::GatheringMode,
    host::{ByteBudget, ByteReservation},
    reception::EncounterExposure,
    runtime::{InteractionMode, NativeWorldSession, RuntimeDirectOutput, RuntimeError, RuntimePlayerCommand,
        StockGroupRefusal, StockGroupRequest, stock_group_limit_message},
    state::{Point, SurfacePoint},
    text::JsText,
    values::{deserialize_present_option, deserialize_present_safe_integer},
    worlds::base_observed::SpeechVolume,
    runtime::{FireOperation,
        RuntimeGuardFacing, RuntimeRangedMode, RuntimeRangedTarget,
    },
};
use serde::{Deserialize, Serialize};
use serde_json::value::RawValue;
use std::sync::Arc;
use tokio::sync::{Mutex, Semaphore};
use uuid::Uuid;
mod attack_result;
mod contact;
mod context_choice;
mod hearth_routes;
mod late_review;
mod locomotion;
mod stream;
mod typed;
pub(crate) use contact::Reviews as AttackReviews;
pub(crate) use late_review::{LateReviewInvite, ReleaseReviewRequest, StagedLateReview, prepare_late_review};
pub(crate) use typed::{ActionAttempt, AttemptRecovery};

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct CommandRequest {
    command_id: String,
    command_epoch: String,
    command: CommandInput,
}

// Deliberately select only the ordinary operations whose real semantic
// binders exist in this listener. Unknown fields cannot alter an executed
// operation. Player-written actions and typed plans are deferred. See
// docs/projects/completed/2026/rust-server-completion-feature-spec.md#rust-cutover-scope.
#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct CommandInput {
    #[serde(rename = "type")]
    kind: CommandKind,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    expected_storage: Option<StorageSelection>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    after_walk: Option<WalkRef>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    goal: Option<openlegend_simulation::runtime::GoalChange>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    journal: Option<openlegend_simulation::runtime::JournalEdit>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    journal_source: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    position: Option<SurfacePoint>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    expected_action_id: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    expected_work: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_safe_integer", skip_serializing_if = "Option::is_none")]
    expected_claim_revision: Option<u64>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    expected_goal_impact: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    execution: Option<AttackControl>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    known_place: Option<PlaceReference>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    directions_span: Option<DirectionsSpan>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    map_proof: Option<String>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    map_choices: Vec<openlegend_simulation::geography::Clarification>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    target_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    primary_action: Option<PrimaryActionSelection<String>>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    encounter_preference: Option<actions::EncounterRequest>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    scar_id: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    method: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    injury_id: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    injury_revision: Option<u64>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    distance: Option<f64>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    follow_until: Option<f64>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    complete_follow: Option<bool>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    item_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    ammunition_id: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    aim_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    aim_point: Option<Point>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    aim_basis: Option<AimBasis>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    body_reference: Option<String>,
    #[serde(default,deserialize_with="deserialize_present_option",skip_serializing_if="Option::is_none")]
    verb:Option<String>,
    #[serde(default,deserialize_with="deserialize_present_option",skip_serializing_if="Option::is_none")]
    coaching_operation:Option<openlegend_simulation::commands::CoachingOperation>,
    #[serde(default,deserialize_with="deserialize_present_option",skip_serializing_if="Option::is_none")]
    attribute_id:Option<String>,
    #[serde(default,deserialize_with="deserialize_present_option",skip_serializing_if="Option::is_none")]
    episode_id:Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    practice_attempt_id: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    auto_equip: Option<bool>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    container_id: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    after: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    expected_scope: Option<JsText>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    fire_operation: Option<FireOperation>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    hearth_plan: Option<crate::player_http::hearth::HearthPlan>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    assembly_plan: Option<openlegend_simulation::runtime::RuntimeAssemblyPlan>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    construction_plan: Option<openlegend_simulation::assembly::construction::BoundaryPlan>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    gate_choice: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    impact_choice: Option<String>,
    /// With `work-scenery`: steady work, work that ignores buildings, or one swing.
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    manner: Option<openlegend_simulation::SceneryManner>,
    #[serde(
        default,
        deserialize_with = "openlegend_simulation::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    quantity: Option<u64>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    inventory_group: Option<String>,
    #[serde(
        default,
        deserialize_with = "openlegend_simulation::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    expected_revision: Option<u64>,
    #[serde(
        default,
        deserialize_with = "openlegend_simulation::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    placement_revision: Option<u64>,
    #[serde(
        default,
        deserialize_with = "openlegend_simulation::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    expected_contents_revision: Option<u64>,
    #[serde(
        default,
        deserialize_with = "openlegend_simulation::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    target_revision: Option<u64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    gathering_mode: Option<GatheringMode>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    preparation_id: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    record_pin: Option<openlegend_simulation::values::DefinitionPin>,
    #[serde(
        default,
        deserialize_with = "openlegend_simulation::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    preparation_version: Option<u64>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    preparation_digest: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    inputs: Option<indexmap::IndexMap<String, String>>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    recipe_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    tools: Option<indexmap::IndexMap<String, String>>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    text: Option<JsText>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    volume: Option<SpeechVolume>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    public_appeal: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    definition_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    lethal_review_id: Option<Uuid>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    effect_operation: Option<StatusOperation>,
    #[serde(rename = "facing", default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    facing_heading: Option<f64>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    handover_operation: Option<openlegend_simulation::handover::GiftOperation>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    offered_items: Option<Vec<openlegend_simulation::handover::GiftSelection>>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    requested_items: Option<Vec<openlegend_simulation::handover::GiftSelection>>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    offer_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "openlegend_simulation::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    expected_offer_revision: Option<u64>,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct PlaceReference {
    pub(crate) id: String,
    pub(crate) source_id: String,
    pub(crate) revision: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct DirectionsSpan {
    start: usize,
    end: usize,
}

impl PlaceReference {
    pub(crate) fn valid(&self) -> bool {
        let id = |value: &str| !value.is_empty() && value.encode_utf16().count() <= 180;
        id(&self.id)
            && id(&self.source_id)
            && self.revision.len() == 64
            && self.revision.bytes().all(|byte| byte.is_ascii_hexdigit())
    }
}

pub(crate) const KNOWN_PLACE_UNAVAILABLE: &str = "This remembered destination cannot be used now.";

/// Own the single selected source and its independently admitted personal
/// evidence after the SQL transaction and save can release their own pins.
pub(crate) struct SelectedKnownPlace {
    pub(crate) evidence: PlayerHistoryRead,
    pub(crate) page: KnownPlaceViewPage,
}

impl SelectedKnownPlace {
    /// Use the exact SQL snapshot selected under the tab’s initial scope.
    /// A caller outside ordinary intake can await one needed save, then
    /// select the same supplied reference in a fresh permitted cut.
    pub(crate) async fn read(
        game: &CurrentServer,
        authority: &Arc<Authority>,
        scope: &Arc<AuthorizedScope>,
        reference: &PlaceReference,
        retry_until: Option<tokio::time::Instant>,
    ) -> Result<Option<Self>, WorldError> {
        let mut retry_until = retry_until;
        loop {
            let (selected, cut) = game
                .world
                .capture_known_place_view(authority.clone(), scope.clone(), 1)
                .await?;
            let through = cut.accepted_cut();
            let page = game.store.read_known_place_view(
                cut,
                PlaceViewRequest {
                    id: Some(reference.id.clone()),
                    after: None,
                    search: None,
                },
            ).await;
            let page = match (page, retry_until.take()) {
                (Ok(page), _) => page,
                (Err(StoreError::KnownPlacesPendingSave), Some(until)) => {
                    drop(selected);
                    game.world.when_durable(through, until).await?;
                    continue;
                }
                (Err(StoreError::StaleCut), Some(_)) => continue,
                (Err(error), _) => return Err(error.into()),
            };
            let exact = page
                .places
                .first()
                .zip(page.references.first())
                .is_some_and(|(place, source)| {
                    place.capsule.place_id == reference.id
                        && source.source_id == reference.source_id
                        && source.revision == reference.revision
                });
            if !exact {
                return Ok(None);
            }
            return match game.world.admit_known_place_view(selected, page).await {
                Ok((evidence, page)) => Ok(Some(Self { evidence, page })),
                Err(WorldError::ProjectionChanged) => Ok(None),
                Err(error) => Err(error),
            };
        }
    }

    /// Only the caller's fenced read of this remembered point is relevant.
    /// Ordinary movement validates the actual support and route. The current
    /// landmark could have moved outside this character's knowledge.
    pub(crate) fn destination(&self) -> Result<Option<&SurfacePoint>, WorldError> {
        let [place] = self.page.places.as_slice() else {
            return Err(StoreError::InvalidRecord.into());
        };
        let [source] = self.page.references.as_slice() else {
            return Err(StoreError::InvalidRecord.into());
        };
        let EncounterExposure::Place { point, .. } = &place.exposure else {
            return Err(StoreError::InvalidRecord.into());
        };
        Ok(source.correction.is_none().then_some(point))
    }
}

#[derive(Clone, Copy, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "lowercase")]
enum CommandKind {
    Goal,
    Journal,
    Evade,
    Strike,
    #[serde(rename = "release-strike")]
    ReleaseStrike,
    #[serde(rename = "practice-shot")]
    PracticeShot,
    Aim,
    #[serde(rename = "shoot-once")]
    ShootOnce,
    Hunt,
    #[serde(rename = "release-shot")]
    ReleaseShot,
    Guard,
    Follow,
    Respawn,
    Cancel,
    #[serde(rename = "encounter-preference")]
    EncounterPreference,
    Gather,
    Harvest,
    Fish,
    #[serde(rename = "tend-fire")]
    TendFire,
    #[serde(rename = "treat-scar")]
    TreatScar,
    #[serde(rename = "treat-injury")]
    TreatInjury,
    #[serde(rename = "work-scenery")]
    WorkScenery,
    #[serde(rename = "place-hearth")]
    PlaceHearth,
    Construction,
    #[serde(rename = "place-assembly")]
    PlaceAssembly,
    #[serde(rename = "operate-gate")]
    OperateGate,
    #[serde(rename = "impact-boundary")]
    ImpactBoundary,
    Pickup,
    Drop,
    #[serde(rename = "transfer-item")]
    TransferItem,
    #[serde(rename = "split-item")]
    SplitItem,
    #[serde(rename = "merge-item")]
    MergeItem,
    Cook,
    Craft,
    Eat,
    Say,
    #[serde(rename = "status-effect")]
    StatusEffect,
    Equip,
    Unequip,
    #[serde(rename = "inspect-inventory")]
    InspectItem,
    #[serde(rename = "learn-record")]
    LearnRecord,
    Express,
    Coaching,
    Teach,
    Handover,
}

impl CommandKind {
    fn ranged_start(self) -> Option<RuntimeRangedMode> {
        match self {
            Self::Aim => Some(RuntimeRangedMode::Aim),
            Self::ShootOnce => Some(RuntimeRangedMode::ShootOnce),
            Self::Hunt => Some(RuntimeRangedMode::Hunt),
            _ => None,
        }
    }

    fn may_offer_lethal_review(self) -> bool {
        matches!(self, Self::Strike | Self::Aim | Self::ShootOnce | Self::Hunt | Self::ReleaseShot | Self::ReleaseStrike)
    }

    fn binds_target_life(self) -> bool {
        self.ranged_start().is_some() || matches!(self, Self::ReleaseShot | Self::Guard | Self::Strike | Self::Teach | Self::Coaching)
    }

    fn arrangement(self) -> Option<OwnedArrangement> {
        match self {
            Self::TransferItem => Some(OwnedArrangement::Move),
            Self::SplitItem => Some(OwnedArrangement::Split),
            Self::MergeItem => Some(OwnedArrangement::Merge),
            _ => None,
        }
    }
}

struct PreparedRequest {
    actor_id: String,
    id: String,
    fingerprint: String,
    recovery_fingerprint: String,
    request: CommandRequest,
    gift: Option<openlegend_simulation::handover::GiftIntent>,
    record: Option<openlegend_simulation::commands::RecipeRecordSelection>,
    epoch: u64,
    _custody: ByteReservation,
}

pub(crate) struct PlayerCommands {
    game: Arc<CurrentServer>,
    saves: Arc<LiveSaves>,
    authority: Arc<Authority>,
    references: Arc<ReferenceIssuer>,
    identity: Arc<Mutex<RequestIdentity>>,
    maintenance: Arc<crate::operator_maintenance::OperatorMaintenance>,
    reviews: Arc<contact::Reviews>,
    inputs: Arc<WorldInputs>,
    streams: stream::Streams,
    hearth_routes: hearth_routes::PendingRoutes,
}

const STOPPED_BUILD: ResultOwner = ResultOwner::Refused(
    "build-superseded", "This build attempt was stopped.",
);
const STORAGE_CHANGED: ResultOwner = ResultOwner::Refused(
    "storage-changed", "This container or your walk changed. Open it again.",
);

enum ResultOwner {
    Accepted(Arc<AcceptedSaveInput>),
    Inspection { value: Arc<AcceptedSaveInput>, ok: bool },
    Acknowledged(Arc<AcceptedSaveInput>),
    WithReview(Arc<AcceptedSaveInput>, contact::Update),
    WithAttack {
        value: Arc<AcceptedSaveInput>,
        review: Option<contact::Update>,
        result: attack_result::AcceptedAttack,
        request: Option<Arc<ReleaseReviewRequest>>,
    },
    Durable(AdmittedReceipt),
    Refused(&'static str, &'static str),
}

impl ResultOwner {
    fn receipt(&self) -> Option<&GameplayReceipt> {
        match self {
            Self::Accepted(value) | Self::Inspection { value, .. } | Self::Acknowledged(value) | Self::WithReview(value, _)
            | Self::WithAttack { value, .. } => value.receipt(),
            Self::Durable(value) => Some(value.receipt()),
            Self::Refused(_, _) => None,
        }
    }
}

impl PlayerCommands {
    pub(crate) fn new(
        game: Arc<CurrentServer>,
        saves: Arc<LiveSaves>,
        authority: Arc<Authority>,
        references: Arc<ReferenceIssuer>,
        identity: Arc<Mutex<RequestIdentity>>,
        maintenance: Arc<crate::operator_maintenance::OperatorMaintenance>,
        inputs: Arc<WorldInputs>,
    ) -> Self {
        Self {
            game,
            saves,
            authority,
            references,
            identity,
            maintenance,
            reviews: inputs.reviews().clone(),
            streams: stream::Streams::new(inputs.capacity()),
            hearth_routes: Default::default(),
            inputs,
        }
    }

    pub(crate) fn pending_attack_review(&self, scope: &RequestScope) -> Result<Option<LateReviewInvite>, WorldError> {
        self.reviews.late_invite(scope, &self.references)
    }

    /// Bind the command token to the notice published with it. A view which
    /// captures its native clock on the other side of the transition retries.
    pub(crate) async fn view_epoch(
        &self,
    ) -> (String, u64, Option<Arc<crate::operator_maintenance::Window>>) {
        let identity = self.identity.lock().await;
        let current = self.maintenance.snapshot();
        (
            identity.epoch.token.clone(),
            current.revision,
            current.retained_notice(),
        )
    }

    pub(crate) async fn view_command_stream(
        &self,
        audience: &AuthorizedScope,
        epoch: &str,
        life: Option<u64>,
        revision: u64,
    ) -> Result<Option<String>, AccessError> {
        let identity = self.identity.lock().await;
        if identity.epoch.token != epoch {
            return Ok(None);
        }
        self.authority.current(audience, Capability::Play, true, |scope, _| {
            self.streams.issue(scope, epoch, life, revision, self.game.host.budget())
        })?
    }

    /// Paused work follows the ordinary checked Stop command through a
    /// rolled-back preview. The result stays bound to the displayed cut.
    pub(crate) async fn preview_paused_stop(
        &self,
        scope: Arc<AuthorizedScope>,
        cut: u64,
    ) -> Result<crate::player_view::PausedStop, WorldError> {
        let authority = self.authority.clone();
        let provider = self.game.clone();
        let preview = self
            .game
            .world
            .execute_and_publish(
                #[cfg(feature = "profile-campaign")]
                openlegend_simulation::profile::sites::TURN_COMMAND,
                move |world| {
                    authority.current(&scope, Capability::Play, true, |_, _| ())?;
                    if world.accepted_progress()?.through_cut != cut || !world.clock()?.paused {
                        return Err(WorldError::ProjectionChanged);
                    }
                    Ok(ApplicationStart::Candidate(world.begin_player_command(
                        &Uuid::new_v4().to_string(),
                        &scope.scope.actor_id,
                        RuntimePlayerCommand::Cancel(None),
                        true,
                    )?))
                },
                move |question| {
                    let game = provider.clone();
                    async move { game.answer_operation(question).await }
                },
                move |output, budget| {
                    let RuntimeDirectOutput::Preview(value, _) = output else {
                        return Err(RuntimeError::application_refused(
                            "Stop preview did not roll back",
                        ));
                    };
                    let custody = budget.reserve(value.message.storage_bytes() + 128)?;
                    Ok(crate::player_view::PausedStop {
                        ok: value.ok,
                        message: value.message.clone(),
                        cut,
                        _custody: custody,
                    })
                },
                |fence, key, _| Ok(fence.settle(key, false)?),
                |_| {},
            )
            .await?;
        preview.ok_or(WorldError::ProjectionChanged)
    }

    /// Existing receipt recovery precedes this actor-scoped SQL selection.
    /// The accepted command then rechecks the exact received source and lot.
    async fn read_trade_evidence(
        &self,
        scope: &Arc<AuthorizedScope>,
        contact: &str,
        items: &[openlegend_simulation::handover::GiftSelection],
    ) -> Result<Option<Arc<openlegend_simulation::handover::TradeEvidence>>, WorldError> {
        use openlegend_simulation::handover::TradeEvidence;
        use openlegend_world_host::pool::HostError;

        let references = self.references.clone();
        let budget = self.game.host.budget();
        let input_bytes = items
            .len()
            .checked_mul(std::mem::size_of::<String>())
            .and_then(|size| size.checked_add(contact.len()))
            .and_then(|size| {
                items.iter().try_fold(size, |bytes, item| bytes.checked_add(item.item_id.len()))
            })
            .ok_or(StoreError::Capacity)?;
        let _inputs = budget.reserve(input_bytes).map_err(HostError::from)?;
        let funding = budget.clone();
        let contact = contact.to_owned();
        let (_selected, cut, person) = self.game.world.capture_recollections_with(
            self.authority.clone(),
            scope.clone(),
            scope.scope.actor_id.clone(),
            move |world, permit| {
                Ok(references.resolve_contact(world, permit, &contact, &funding)?)
            },
        ).await?;
        let Some(person) = person else {
            return Ok(None);
        };
        let _person_input = budget.reserve(person.id.len()).map_err(HostError::from)?;
        let requested = items.iter().map(|item| item.item_id.clone()).collect();
        // A save may advance during this read. Leave that case to the scoped
        // refresh response, preserving a successful empty result as evidence.
        let body = self.game.store
            .exact_trade_disclosures(cut.clone(), person.id.clone(), requested)
            .await?;
        let proof = TradeEvidence::admit(
            &cut.world,
            &cut.actor,
            &person.id,
            &cut.generation,
            cut.privacy_revision,
            body.awareness,
            body.terms,
            body.custody,
        ).map_err(HostError::from)?;
        Ok(Some(Arc::new(proof)))
    }

    /// The read watch covers pending acceptance during the independent SQL
    /// read. A receipt remains pinned even if that cut is acknowledged meanwhile.
    async fn read_original_receipt(
        &self,
        world: &str,
        id: &str,
        watch: &crate::live_save::ReceiptRead<'_>,
    ) -> Result<Option<ResultOwner>, WorldError> {
        let durable = if watch.accepted()?.is_none() {
            self.game.store.command_receipt(world, id).await?
        } else {
            None
        };
        Ok(watch.accepted_status()?.map(|(value, saved)| {
            if saved { ResultOwner::Acknowledged(value) } else { ResultOwner::Accepted(value) }
        })
            .or_else(|| durable.map(ResultOwner::Durable)))
    }

    pub(crate) async fn command(
        &self,
        scope: Arc<AuthorizedScope>,
        input: CommandRequest,
        recovery: bool,
        body: ByteReservation,
        decisions: &Director,
        recovery_reads: &Semaphore,
    ) -> Result<Bytes, WorldError> {
        openlegend_simulation::profile_body!(
            COMMAND,
            {
                let permits = &self.authority;
                permits.current(&scope, Capability::Play, !recovery, |_, _| ())?;
                input.check()?;
                let world_id = &scope.scope.world_id;
                let epoch = {
                    let identity = self.identity.lock().await;
                    (
                        identity.epoch.generation,
                        identity.epoch.token == input.command_epoch,
                    )
                };
                let budget = self.game.host.budget();
                let facts = Arc::new(input.prepare(&scope.scope, epoch.0, body, budget)?);
                if recovery {
                    let watch = self.saves.read_receipt(&facts.id)?;
                    let prior = self.read_original_receipt(world_id, &facts.id, &watch).await?;
                    let fresh_epoch = if prior.is_none() {
                        self.identity.lock().await.epoch.token == facts.request.command_epoch
                    } else {
                        epoch.1
                    };
                    return permits.current(&scope, Capability::Play, false, |scope, _| {
                        report(prior.as_ref(), &facts, scope, fresh_epoch, true, budget)
                    })?;
                }
                let admission = if epoch.1 {
                    permits.current(&scope, Capability::Play, true, |scope, _| {
                        self.streams.claim(
                            scope, &facts.request.command_epoch, &facts.request.command_id,
                            &facts.fingerprint, budget,
                        )
                    })??
                } else {
                    stream::Admission::Expired
                };
                let claim = match admission {
                    stream::Admission::Fresh(claim) => claim,
                    other => {
                        let prior = match other {
                            stream::Admission::Seen => {
                                // A replay sent to the mutation endpoint uses
                                // the same read allowance as explicit recovery.
                                let _read = recovery_reads
                                    .try_acquire()
                                    .map_err(|_| StoreError::Capacity)?;
                                let watch = self.saves.read_receipt(&facts.id)?;
                                self.read_original_receipt(world_id, &facts.id, &watch).await?
                                    .or(Some(ResultOwner::Refused("unconfirmed", "The earlier result is unavailable.")))
                            }
                            stream::Admission::Pending => Some(ResultOwner::Refused(
                                "unconfirmed", "The earlier submission is still in progress.",
                            )),
                            stream::Admission::Conflict => Some(ResultOwner::Refused(
                                "idempotency-conflict", "That command ID was used for different input.",
                            )),
                            stream::Admission::Expired => None,
                            stream::Admission::Fresh(_) => unreachable!(),
                        };
                        return permits.current(&scope, Capability::Play, true, |scope, _| {
                            report(prior.as_ref(), &facts, scope, prior.is_some(), false, budget)
                        })?;
                    }
                };
                // The command stream already protects duplicates. This lease
                // cancels only unfinished route work on a newer build or Stop.
                let build_route = match facts.request.command.kind {
                    CommandKind::PlaceHearth => Some(self.hearth_routes.start(&scope.scope.actor_id, budget)?),
                    CommandKind::Cancel => {
                        self.hearth_routes.cancel(&scope.scope.actor_id);
                        None
                    }
                    _ => None,
                };
                let cancellation = match &facts.request.command.execution {
                    Some(control @ AttackControl::Cancel { .. }) => Some(control),
                    _ => None,
                };
                if cancellation.is_none() {
                    self.maintenance.allow_ordinary(permits, &scope)?;
                    self.saves.check_admission(tokio::time::Instant::now())?;
                }
                // A recovered receipt above grants no new speech. For a new
                // utterance, use the same allowance gate as the Speak control.
                let speech = if matches!(facts.request.command.kind, CommandKind::Say) {
                    Some(decisions
                        .availability(
                            scope.clone(),
                            self.references.clone(),
                            InteractionMode::Speak,
                            facts.request.command.target_id.clone(),
                            false,
                        )
                        .await?)
                } else {
                    None
                };
                let gate = if let Some(token) = &facts.request.command.gate_choice {
                    let selection: crate::player_http::actions::gate::Selection = self.references
                        .open_gate_choice(token).ok_or(StoreError::InvalidRecord)?;
                    if selection.scope != scope.scope.key().map_err(|_| StoreError::InvalidRecord)? {
                        return Err(AccessError::Changed.into());
                    }
                    Some(selection)
                } else { None };
                let impact = if let Some(token) = &facts.request.command.impact_choice {
                    let selection: crate::player_http::actions::gate::ImpactSelection = self.references
                        .open_impact_choice(token).ok_or(StoreError::InvalidRecord)?;
                    if selection.scope != scope.scope.key().map_err(|_| StoreError::InvalidRecord)? {
                        return Err(AccessError::Changed.into());
                    }
                    Some(selection)
                } else { None };
                let material_revision = (gate.is_some() || impact.is_some()
                    || matches!(facts.request.command.kind, CommandKind::Gather | CommandKind::PlaceHearth | CommandKind::Construction | CommandKind::PlaceAssembly))
                    .then(|| self.game.material_revision());
                let materials = if let Some(impact) = &impact {
                    Some(self.game.store.gate_authority(world_id, &impact.intent.assembly_id).await?)
                } else if let Some(gate) = &gate {
                    match self.game.ordinary_materials() {
                        Some(authority) => Some(authority),
                        None => Some(self.game.store.gate_authority(world_id, &gate.intent.assembly_id).await?),
                    }
                } else if matches!(facts.request.command.kind, CommandKind::Gather | CommandKind::PlaceHearth | CommandKind::Construction | CommandKind::PlaceAssembly) {
                    Some(self.game.construction_materials(&scope.scope.actor_id).await?)
                } else {
                    None
                };
                let reference = facts.request.command.known_place.as_ref();
                let remembered = reference.is_some();
                let requested_trade = facts.request.command.target_id.as_deref().zip(
                    facts
                        .gift
                        .as_ref()
                        .and_then(|gift| gift.requested_items.as_deref())
                        .filter(|items| !items.is_empty()),
                );
                let selected_place = match reference {
                    Some(reference) => {
                        let until = tokio::time::Instant::now() + REQUEST_TIMEOUT;
                        match SelectedKnownPlace::read(
                            &self.game,
                            permits,
                            &scope,
                            reference,
                            Some(until),
                        )
                        .await
                        {
                            Err(WorldError::Storage(
                                StoreError::StaleCut | StoreError::KnownPlacesPendingSave,
                            )) => None,
                            value => value?,
                        }
                    }
                    None => None,
                };
                let private_trade = facts.gift.as_ref().is_some_and(|gift| {
                    gift.requested_items.as_ref().is_some_and(|items| !items.is_empty())
                        || gift.handover_operation != openlegend_simulation::handover::GiftOperation::Offer
                });
                let trade_evidence = match requested_trade {
                    Some((contact, items)) => self.read_trade_evidence(&scope, contact, items).await?,
                    None => None,
                };
                // Preparation may touch storage, but no new simulation effect
                // can take ownership until all its live witnesses are checked.
                let intake = self.saves.enter_ordinary_owned().await;
                permits.current(&scope, Capability::Play, true, |_, _| ())?;
                if self.identity.lock().await.epoch.token != facts.request.command_epoch {
                    drop(intake);
                    return permits.current(&scope, Capability::Play, true, |scope, _| {
                        report(None, &facts, scope, false, false, budget)
                    })?;
                }
                if let Some(control) = cancellation {
                    self.inputs.cancel_gesture(
                        &scope, control, facts.request.command.expected_action_id.as_deref(),
                    )?;
                }
                self.maintenance.allow_ordinary(permits, &scope)?;
                self.saves.check_admission(tokio::time::Instant::now())?;
                if let Some(available) = speech.as_ref().filter(|speech| !speech.available) {
                    let refused = ResultOwner::Refused(
                        available.code,
                        available.reason.unwrap_or("Your character cannot speak now."),
                    );
                    return permits.current(&scope, Capability::Play, true, |scope, _| {
                        report(Some(&refused), &facts, scope, true, false, budget)
                    })?;
                }
                let speech_reply = speech.map(|available| available.reply);
                if material_revision.is_some_and(|revision| revision != self.game.material_revision()) {
                    return Err(AccessError::Changed.into());
                }
                let prepare = facts.clone();
                let preview_game = self.game.clone();
                let begin_facts = facts.clone();
                let begin_scope = scope.clone();
                let begin_authority = permits.clone();
                let begin_references = self.references.clone();
                let begin_budget = self.game.host.budget().clone();
                let begin_contact_game = (facts.request.command.encounter_preference.is_some()
                    || (facts.request.command.primary_action.is_some() && facts.request.command.kind != CommandKind::Gather))
                    .then(|| self.game.clone());
                let begin_spatial = facts
                    .request
                    .command
                    .aim_point
                    .is_some()
                    .then(|| self.game.spatial.clone());
                let accept = self.saves.clone();
                let stage = self.saves.clone();
                let game = self.game.clone();
                let finish_scope = scope.clone();
                let finish_authority = permits.clone();
                let place_world = self.game.world.clone();
                let finish_world = place_world.clone();
                let can_offer_review = facts.request.command.kind.may_offer_lethal_review();
                let supplied_review = facts.request.command.lethal_review_id.is_some();
                let begin_reviews = supplied_review.then(|| self.reviews.clone());
                let stage_reviews = (can_offer_review || supplied_review).then(|| self.reviews.clone());
                let publish_reviews = stage_reviews.clone();
                let speaker = matches!(facts.request.command.kind, CommandKind::Say)
                    .then(|| scope.clone());
                let stage_scope = can_offer_review.then(|| scope.clone());
                // A selected approval is carried forward only by this exact
                // admitted candidate. Ordinary commands allocate no carrier.
                let selected_review = supplied_review
                    .then(|| Arc::new(std::sync::OnceLock::<Arc<contact::Pending>>::new()));
                let stage_selected = selected_review.clone();
                let finish_selected = selected_review.clone();
                let begin_inputs = self.inputs.clone();
                let finish_inputs = self.inputs.clone();
                let claimed_life = claim.life();
                let finish_after_walk = facts.request.command.after_walk;
                let attack_turn = facts.request.command.execution.as_ref()
                    .map(|_| Arc::new(std::sync::OnceLock::<AttackTurn>::new()));
                let stage_attack = attack_turn.clone();
                let finish_attack = attack_turn.clone();
                let mut intake = Some(intake);
                let route_cancel = build_route.as_ref().map(hearth_routes::RouteLease::cancellation);
                let begin_route_cancel = route_cancel.clone();
                let pending_route = route_cancel.clone();
                let settle_route = route_cancel.clone();
                let route_restart: Option<crate::world::RouteRestart<ResultOwner>> =
                    route_cancel.as_ref().map(|cancel| {
                        let owned_intake = intake.take().expect("route owns intake");
                        let cancel = cancel.clone();
                        let facts = facts.clone();
                        let scope = scope.clone();
                        let authority = permits.clone();
                        let game = self.game.clone();
                        let materials = materials.clone();
                        let reenter_saves = self.saves.clone();
                        let maintenance = self.maintenance.clone();
                        let identity = self.identity.clone();
                        let reenter_facts = facts.clone();
                        crate::world::RouteRestart::new(owned_intake, move |world: &mut NativeWorldSession| {
                            if cancel.is_cancelled() {
                                return Ok(ApplicationStart::Existing(STOPPED_BUILD));
                            }
                            authority.current(&scope, Capability::Play, true, |_, _| ())?;
                            if world.player_plan_identity(&scope.scope.account_id, &scope.scope.actor_id)?.0 != claimed_life {
                                return Err(AccessError::Changed.into());
                            }
                            maintenance.allow_ordinary(&authority, &scope)?;
                            if material_revision != Some(game.material_revision()) {
                                return Err(AccessError::Changed.into());
                            }
                            if world.clock()?.paused {
                                return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                    "paused", "Resume the world to act.",
                                )));
                            }
                            let plan = facts.request.command.hearth_plan.as_ref()
                                .ok_or(StoreError::InvalidRecord)?;
                            Ok(ApplicationStart::Candidate(world.begin_player_command_with_materials(
                                &facts.id, &scope.scope.actor_id, RuntimePlayerCommand::PlaceHearth {
                                    definition: &plan.definition, site: &plan.site,
                                    review_digest: plan.review_digest.as_deref(),
                                }, false, materials,
                            )?))
                        }, move || async move {
                            let intake = reenter_saves.enter_ordinary_owned().await;
                            if identity.lock().await.epoch.token != reenter_facts.request.command_epoch {
                                return Err(AccessError::Changed.into());
                            }
                            reenter_saves.check_admission(tokio::time::Instant::now())?;
                            Ok(intake)
                        })
                    });
                self.game.world.request_advance_publication();
                let applied = self
                    .game
                    .world
                    .execute_and_publish_routing(
                        #[cfg(feature = "profile-campaign")]
                        openlegend_simulation::profile::sites::TURN_COMMAND,
                        move |world| {
                            begin_authority.current(
                                &begin_scope,
                                Capability::Play,
                                true,
                                |_, _| (),
                            )?;
                            let scope = &begin_scope.scope;
                            if begin_route_cancel.as_ref().is_some_and(|route| route.is_cancelled()) {
                                return Ok(ApplicationStart::Existing(STOPPED_BUILD));
                            }
                            let (life, generation) = world.player_plan_identity(&scope.account_id, &scope.actor_id)?;
                            if life != claimed_life {
                                return Err(AccessError::Changed.into());
                            }
                            let raw = &begin_facts.request.command;
                            if let Some(id) = raw.lethal_review_id {
                                let scope = &begin_scope.scope;
                                let key = scope.key().map_err(|_| StoreError::InvalidRecord)?;
                                let reviews = begin_reviews.as_ref().expect("selected review has an owner");
                                let Some(approval) = reviews.selected(&scope.actor_id, &key, id, raw)? else {
                                    let (code, message) = contact::STALE;
                                    return Ok(ApplicationStart::Existing(ResultOwner::Refused(code, message)));
                                };
                                let _ = selected_review.as_ref().expect("selected review owns a carrier").set(approval);
                            }
                            let clock = world.clock()?;
                            if clock.paused
                                && !(clock.manually_paused
                                    && begin_facts.request.command.permits_manual_pause())
                            {
                                return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                    "paused",
                                    "Resume the world to act.",
                                )));
                            }
                            if raw.after_walk.is_some() || raw.expected_storage.is_some() {
                                let stale = || ApplicationStart::Existing(STORAGE_CHANGED);
                                let scope = &begin_scope.scope;
                                let arrived = if let Some(id) = &raw.after_walk {
                                    let Some(walk) = begin_inputs.storage_walk(
                                        &begin_scope, id, raw.container_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                                    )? else { return Ok(stale()) };
                                    let facts = world.player_input_direct(&scope.account_id, &scope.actor_id)?;
                                    if walk.plan_generation != generation || !facts.can_steer || facts.physical_life != walk.life {
                                        return Ok(stale());
                                    }
                                    Some(walk.selection)
                                } else {
                                    None
                                };
                                let selection = raw.expected_storage.as_ref()
                                    .or(arrived.as_deref()).ok_or(StoreError::InvalidRecord)?;
                                let nested = (selection.container_id != selection.root_id).then_some(selection.container_id.as_str());
                                let target = begin_references.resolve_contact_matching(
                                    world, scope, &selection.root_id, None, |contact| {
                                        world.storage_open_matches(
                                            &scope.actor_id, contact, nested, arrived.is_some(),
                                            selection.placement_revision, selection.geometry_revision,
                                        )
                                    }, &begin_budget,
                                )?;
                                let Some(target) = target else { return Ok(stale()) };
                                let command = RuntimePlayerCommand::InspectStorage {
                                    root: nested.unwrap_or(&target.id), after: None, expected_scope: None, expected_revision: None,
                                };
                                return Ok(ApplicationStart::Candidate(world.begin_player_command_with_materials(
                                    &begin_facts.id, &scope.actor_id, command, false, materials,
                                )?));
                            }
                            if let Some(expected) = raw.expected_work.as_deref() {
                                let actual = world.player_stop_reference(
                                    &begin_scope.scope.account_id,
                                    &begin_scope.scope.actor_id,
                                )?;
                                if actual != expected {
                                    return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                        "stale-action", "The current work changed. Review it before stopping.",
                                    )));
                                }
                            }

                            let journal_source = if let Some(token) = raw.journal_source.as_deref() {
                                let scope = &begin_scope.scope;
                                let scope_key = scope.key().map_err(|_| StoreError::InvalidRecord)?;
                                let source = begin_references.open_journal_source(token)
                                    .filter(|source| source.scope == scope_key && source.source.validate());
                                let Some(source) = source else {
                                    return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                        "stale-memory", "Read the memory again before using it.",
                                    )));
                                };
                                if !world.recent_receipt_edit_current(
                                    &scope.world_id, &source.generation, &scope.actor_id,
                                    source.life, source.privacy_revision,
                                )? {
                                    return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                        "stale-memory", "Read the memory again before using it.",
                                    )));
                                }
                                Some(source.source)
                            } else {
                                None
                            };



                            if let Some(change) = raw.goal.as_ref() {
                                if let Some(expected) = raw.expected_goal_impact.as_deref() {
                                    let current = world.with_player_goal_impact(
                                        &begin_scope.scope.account_id,
                                        &begin_scope.scope.actor_id,
                                        change,
                                        |impact| impact.reference == expected,
                                    )?;
                                    if current != Some(true) {
                                        return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                            "stale-goal-impact", "The plan changed. Review it again before making this edit.",
                                        )));
                                    }
                                }


                                return Ok(ApplicationStart::Candidate(world.begin_player_goal(
                                    &begin_scope.scope.account_id,
                                    &begin_scope.scope.actor_id,
                                    &begin_facts.id,
                                    change,
                                    journal_source.as_ref(),
                                )?));
                            }
                            if let Some(edit) = raw.journal.as_ref() {
                                let encounter = if let Some(Some(selection)) = &edit.observe_encounter {
                                    let contact = begin_references.resolve_contact(
                                        world,
                                        &begin_scope.scope,
                                        &selection.subject_id,
                                        &begin_budget,
                                    )?;
                                    let Some(person) = contact.filter(|contact| contact.life.is_some()) else {
                                        return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                            "stale-contact", "Choose a person you can see now.",
                                        )));
                                    };
                                    Some(person)
                                } else {
                                    None
                                };
                                return Ok(ApplicationStart::Candidate(world.begin_player_journal_edit(
                                    &begin_scope.scope.account_id,
                                    &begin_scope.scope.actor_id,
                                    &begin_facts.id,
                                    edit,
                                    journal_source.as_ref(),
                                    encounter.as_ref().map(|person| person.id.as_str()),
                                )?));
                            }

                            let player = world.player_input_direct(
                                &begin_scope.scope.account_id,
                                &begin_scope.scope.actor_id,
                            )?;
                            if let Some(control) = &raw.execution {
                                let approved = selected_review.as_ref().and_then(|slot| slot.get());
                                let admitted = world.with_player_attack(
                                    &begin_scope.scope.account_id,
                                    &begin_scope.scope.actor_id,
                                    |current| begin_inputs.attack_turn(
                                        &begin_scope, player, clock, control,
                                        approved.and_then(|review| review.attack.as_ref()),
                                        &begin_facts.request.command_id,
                                        raw.aim_id.as_deref().or(raw.expected_action_id.as_deref()),
                                        current.map(|(id, _)| id),
                                    ),
                                )?;
                                let turn = match admitted {
                                    Ok(turn) => turn,
                                    Err(AccessError::Changed) => {
                                        return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                            "input-stale",
                                            "These attack controls expired. Use a fresh deliberate input.",
                                        )));
                                    }
                                    Err(error) => return Err(error.into()),
                                };
                                if attack_turn.as_ref().expect("attack has a current carrier").set(turn).is_err() {
                                    return Err(StoreError::InvalidRecord.into());
                                }
                            }
                            if let Some((point, basis)) = raw.aim_point.zip(raw.aim_basis.as_ref()) {
                                let spatial = begin_spatial.as_ref().expect("point request owns geometry");
                                let structures = world.structure_scene()?;
                                let current = spatial.current(structures.as_ref(), &begin_budget)?;
                                let admitted = current.admits_aim_point(current.revision(), point, basis.geometry());
                                if !admitted {
                                    return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                        "aim-point",
                                        "That displayed shape changed. Choose a new point.",
                                    )));
                                }
                            }
                            let position = if remembered {
                                let stale = || {
                                    ApplicationStart::Existing(ResultOwner::Refused(
                                        "stale-place",
                                        KNOWN_PLACE_UNAVAILABLE,
                                    ))
                                };
                                let Some(place) = selected_place.as_ref() else {
                                    return Ok(stale());
                                };
                                let Some(position) = place_world
                                    .with_current_player_history(world, &place.evidence, |_| {
                                        place.destination()
                                    })?
                                    .flatten()
                                else {
                                    return Ok(stale());
                                };
                                Some(position)
                            } else {
                                begin_facts.request.command.position.as_ref()
                            };
                            let directions = raw.directions_span.as_ref().zip(position).and_then(|(span, point)| {
                                let observed_at = selected_place.as_ref()?.page.places.first()?.capsule.observed_at;
                                Some(openlegend_simulation::speech::SpokenDirections {
                                    start: span.start,
                                    end: span.end,
                                    point: point.clone(),
                                    observed_at,
                                })
                            });
                            if matches!(raw.kind, CommandKind::Say) {
                                let draft=crate::player_http::geography::SpeechDraft {
                                    text:raw.text.as_ref().ok_or(StoreError::InvalidRecord)?,
                                    target:raw.target_id.as_deref(), volume:raw.volume,
                                    reply:false,precise:directions.as_ref(),choices:&raw.map_choices,
                                };
                                if !draft.matches(world,&begin_scope.scope,&begin_references,&preview_game,raw.map_proof.as_deref())? {
                                    return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                        "map-preview-changed", "The directions changed. Review the areas before speaking.",
                                    )));
                                }
                            }
                            let inspected_world = matches!(raw.kind, CommandKind::InspectItem) && raw.item_id.is_none();
                            let target_ref = if inspected_world { raw.container_id.as_deref() } else { raw.target_id.as_deref() };
                            let own_status = matches!(raw.kind, CommandKind::StatusEffect)
                                && target_ref == Some(begin_scope.scope.actor_id.as_str());
                            let speech_target = match (raw.kind, target_ref) {
                                (CommandKind::Say, Some(contact)) => {
                                    let Some(target) = begin_references.resolve_speech_target(
                                        world, &begin_scope.scope, contact, &begin_budget,
                                    )? else {
                                        return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                            "invalid-recipient",
                                            "Choose a known person or a person currently in sight.",
                                        )));
                                    };
                                    let current = world.with_player_interaction(
                                        &begin_scope.scope.account_id,
                                        &begin_scope.scope.actor_id,
                                        InteractionMode::Speak,
                                        Some((&target.id, target.role)),
                                        None,
                                        |facts| {
                                            facts.actor_available
                                                && facts.recipient_available
                                                && Some(facts.reply) == speech_reply
                                        },
                                    )?;
                                    if !current {
                                        return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                            "stale", "The selected interaction changed.",
                                        )));
                                    }
                                    Some(target)
                                }
                                _ => None,
                            };
                            // A group seals the carried source. Its destination still
                            // needs the same observed storage binding as a single lot.
                            let exact_move = matches!(raw.kind, CommandKind::TransferItem);
                            let nested = match target_ref {
                                Some(id) if !id.starts_with("contact-") && (exact_move || inspected_world)
                                   && world.disclosed_world_container(
                                        &begin_scope.scope.account_id, &begin_scope.scope.actor_id, id, exact_move,
                                   )? => Some(id),
                                _ => None,
                            };
                            let world_destination = exact_move
                                && (nested.is_some() || target_ref.is_some_and(|id| id.starts_with("contact-")));
                            let mut encounter = None;
                            let target = match (raw.primary_action.as_ref().filter(|_| raw.lethal_review_id.is_none()), target_ref.filter(|_| {
                                // Contained bags bind through the inspected page and its
                                // root. Bare world storage needs the exact body reference.
                                // Scenery is on the public map, so its ID is no private reference.
                                nested.is_none() && !own_status
                                    && !matches!(raw.kind, CommandKind::Say | CommandKind::WorkScenery)
                                    && (raw.kind.arrangement().is_none() || world_destination)
                                && !raw.handover_operation.is_some_and(|op| op.ends())
                            })) {
                                (Some(selection), _) if raw.kind == CommandKind::Gather => match actions::fresh_gather_selection(
                                    world, &begin_scope.scope, &begin_references, selection, &begin_budget,
                                )? {
                                    actions::GatherSelection::Current(target) => Some(target),
                                    actions::GatherSelection::Unavailable(message) => {
                                        return Ok(ApplicationStart::Existing(ResultOwner::Refused("unavailable", message)));
                                    }
                                    actions::GatherSelection::Stale => {
                                        return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                            "stale-primary-action", "The preferred action for this object changed. Choose it again.",
                                        )));
                                    }
                                },
                                (primary, explicit) if primary.is_some() || raw.encounter_preference.is_some() => {
                                    let selected = primary.map(|choice| choice.target_id.as_str()).or(explicit)
                                        .ok_or(StoreError::InvalidRecord)?;
                                    let accepted = raw.fresh_contact_choice(world, &begin_scope.scope, &begin_references, selected,
                                        begin_contact_game.as_ref().expect("contact authority was captured"))?;
                                    let Some(accepted) = accepted else {
                                        let (code, message) = if primary.is_some() {
                                            ("stale-primary-action", "The preferred action for this object changed. Choose it again.")
                                        } else {
                                            ("stale-encounter-preference", "This encounter changed. Review its current controls.")
                                        };
                                        return Ok(ApplicationStart::Existing(ResultOwner::Refused(code, message)));
                                    };
                                    encounter = accepted.control;
                                    Some(accepted.contact)
                                }
                                (Some(_), _) => return Err(StoreError::InvalidRecord.into()),
                                (None, None) => None,
                                (None, Some(contact)) => {
                                    let body = raw.aim_basis.as_ref()
                                        .and_then(|basis| basis.body_reference.as_deref())
                                        .or(raw.body_reference.as_deref());
                                    let selected = if matches!(raw.kind, CommandKind::Pickup) {
                                        begin_references.resolve_ground_pickup(
                                            world, &begin_scope.scope, contact, raw.item_id.as_deref(), &begin_budget,
                                        )?
                                    } else if let (CommandKind::Strike, Some(point), Some(body)) =
                                        (raw.kind, raw.aim_point, body)
                                        && raw.aim_basis.as_ref().is_some_and(|basis| basis.pose_reference.is_none())
                                    {
                                        begin_references.resolve_coarse_strike_point(
                                            world, &begin_scope.scope, contact, body, point, &begin_budget,
                                        )?
                                    } else {
                                        begin_references.resolve_contact_body(
                                            world, &begin_scope.scope, contact, body, &begin_budget,
                                        )?
                                    };
                                    let Some(target) = selected.filter(|contact| {
                                        contact.life.is_some() || !raw.kind.binds_target_life()
                                            || (raw.kind != CommandKind::Strike && raw.aim_point.is_some())
                                    }) else {
                                        return Ok(ApplicationStart::Existing(
                                            ResultOwner::Refused(
                                                "stale-contact",
                                                if raw.kind.binds_target_life() || matches!(raw.kind, CommandKind::StatusEffect | CommandKind::Follow | CommandKind::Strike | CommandKind::PracticeShot) {
                                                    "Choose a target you can see now."
                                                } else {
                                                    "Choose a resource you can see now."
                                                },
                                            ),
                                        ));
                                    };
                                    Some(target)
                                }
                            };
                            let _group_read = raw.inventory_group.as_ref().map(|token| {
                                begin_budget.reserve(token.len() * 3 + 256)
                                    .map_err(|_| StoreError::Capacity)
                            }).transpose()?;
                            let group = if let Some(token) = raw.inventory_group.as_deref() {
                                let scope = &begin_scope.scope;
                                let current = scope.key().map_err(|_| StoreError::InvalidRecord)?;
                                let claim = begin_references.open_inventory_group(token)
                                    .filter(|claim| claim.scope == current);
                                let refusal = || ApplicationStart::Existing(ResultOwner::Refused(
                                    "stale-inventory",
                                    "These belongings changed.",
                                ));
                                let Some(claim) = claim else {
                                    return Ok(refusal());
                                };
                                let group = match world.resolve_inventory_group(
                                    &scope.account_id, &scope.actor_id,
                                    StockGroupRequest {
                                        container: &claim.container,
                                        revision: claim.revision,
                                        key: claim.key,
                                        representative: raw.item_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                                        quantity: raw.quantity.ok_or(StoreError::InvalidRecord)?,
                                    },
                                )? {
                                    Ok(group) => group,
                                    Err(StockGroupRefusal::Changed) => return Ok(refusal()),
                                    Err(StockGroupRefusal::TooManyLots) => {
                                        return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                            "too-many-items", stock_group_limit_message(),
                                        )));
                                    }
                                };
                                Some(group)
                            } else {
                                None
                            };
                            let world_source = if exact_move && !world_destination && group.is_none() {
                                world.inspected_move_source(
                                    &begin_scope.scope.account_id,
                                    &begin_scope.scope.actor_id,
                                    raw.item_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                                )?
                            } else {
                                None
                            };
                            let remedy=if raw.kind==CommandKind::Coaching && raw.coaching_operation.is_some_and(|op|op.ends()) {
                                let current=world.coaching_remedy_target(&begin_scope.scope.account_id,&begin_scope.scope.actor_id,
                                    raw.episode_id.as_deref().ok_or(StoreError::InvalidRecord)?,raw.attribute_id.as_deref().ok_or(StoreError::InvalidRecord)?)?;
                                if current.is_none(){return Ok(ApplicationStart::Existing(ResultOwner::Refused("coaching-unavailable","That lesson is no longer active.")))}
                                current
                            }else{None};
                            let gift_end_target = if raw.handover_operation.is_some_and(|op| op.ends()) {
                                let selected = world.handover_end_target(
                                    &begin_scope.scope.account_id,
                                    &begin_scope.scope.actor_id,
                                    begin_facts.gift.as_ref().ok_or(StoreError::InvalidRecord)?,
                                )?;
                                if selected.is_none() {
                                    return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                        "no-offer", "These offer terms are no longer available.",
                                    )));
                                }
                                selected
                            } else {
                                None
                            };
                            let indicated_life = target
                                .as_ref()
                                .and_then(|contact| Some((contact.id.as_str(), contact.life?)))
                                .or_else(||remedy.as_ref().map(|(id,life,_)|(id.as_str(),*life)));
                            if let Some((point, basis)) = raw.aim_point.zip(raw.aim_basis.as_ref())
                                && let Some(reference) = basis.pose_reference.as_deref()
                            {
                                let _pose_storage = begin_budget.reserve(reference.len() * 3)
                                    .map_err(|_| StoreError::Capacity)?;
                                let pose = begin_references.open_combat_pose(reference);
                                let verified = if let Some((pose, (id, life))) = pose.zip(indicated_life)
                                    && Some(pose.contact.as_str()) == raw.target_id.as_deref()
                                    && let Some(displayed_at) = basis.displayed_at
                                    && pose.until.at <= world.accepted_progress()?.at
                                {
                                    world.matches_stamped_combat_point(openlegend_simulation::runtime::StampedCombatPoint {
                                        body_id: id,
                                        physical_life: life,
                                        fit_id: &pose.fit,
                                        clip: &pose.clip,
                                        from: pose.from,
                                        until: pose.until,
                                        displayed_at,
                                        body_height: pose.body_height,
                                        guard: pose.guard,
                                        point,
                                    })?
                                } else {
                                    false
                                };
                                if !verified {
                                    return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                        "aim-point", "That displayed shape changed. Choose a new point.",
                                    )));
                                }
                            }
                            let ranged_target = match (raw.aim_point, indicated_life) {
                                (Some(point), subject) => Some(RuntimeRangedTarget::Point {
                                    point,
                                    subject,
                                    open_space: raw.aim_basis.as_ref().is_some_and(|basis| basis.empty_space),
                                }),
                                (None, Some((id, life))) => Some(RuntimeRangedTarget::Subject { id, life }),
                                (None, None) => None,
                            };
                            if let Some(gate) = &gate {
                                let selected = begin_references.resolve_contact(
                                    world, &begin_scope.scope, &gate.contact, &begin_budget,
                                )?;
                                if !selected.is_some_and(|contact| contact.id == gate.intent.assembly_id) {
                                    return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                        "stale-contact", "Choose the gate from a current view of the structure.",
                                    )));
                                }
                                return Ok(ApplicationStart::Candidate(world.begin_player_command_with_materials(
                                    &begin_facts.id, &begin_scope.scope.actor_id,
                                    RuntimePlayerCommand::OperateGate(&gate.intent), false, materials,
                                )?));
                            }
                            if let Some(impact) = &impact {
                                if !crate::player_http::actions::gate::current_impact(
                                    world, &begin_scope.scope, &begin_references, impact,
                                )? {
                                    return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                        "stale-contact", "Choose the part from a current view of the structure.",
                                    )));
                                }
                                return Ok(ApplicationStart::Candidate(world.begin_player_command_with_materials(
                                    &begin_facts.id, &begin_scope.scope.actor_id,
                                    RuntimePlayerCommand::ImpactBoundary(&impact.intent), false, materials,
                                )?));
                            }
                            if let Some(plan) = &raw.construction_plan {
                                let Some(bound) = crate::player_http::construction::resolve_plan(
                                    world, &begin_scope.scope, &begin_references, plan.clone(),
                                )? else {
                                    return Ok(ApplicationStart::Existing(ResultOwner::Refused(
                                        "stale-contact", "Choose work from a current view of the structure.",
                                    )));
                                };
                                return Ok(ApplicationStart::Candidate(world.begin_player_command_with_materials(
                                    &begin_facts.id, &begin_scope.scope.actor_id,
                                    RuntimePlayerCommand::Construction(&bound), false, materials,
                                )?));
                            }
                            let approval = selected_review.as_ref().and_then(|slot| slot.get())
                                .filter(|_| raw.kind != CommandKind::Cancel);
                            let command = if let Some(approval) = approval {
                                RuntimePlayerCommand::ConfirmFinalBlow(&approval.permission)
                            } else if let Some((binding, _)) = &encounter {
                                let operation = raw.encounter_preference.as_ref().ok_or(StoreError::InvalidRecord)?.operation;
                                RuntimePlayerCommand::EncounterPreference(operation, binding)
                            } else { begin_facts.command(
                                position,
                                target.as_ref().map(|value| value.id.as_str())
                                    .or(gift_end_target.as_ref().map(|(id, _)| id.as_str()))
                                    .or(nested)
                                    .or(own_status.then_some(begin_scope.scope.actor_id.as_str())),
                                ranged_target,
                                speech_target.as_ref().map(|value| (value.id.as_str(), value.role)),
                                directions.as_ref(),
                                None,
                                trade_evidence.as_ref(),
                                group.as_ref().map(|group| &group.selection),
                                world_source.as_ref().map(|(root, _)| root.as_str()),
                                attack_turn.as_ref().and_then(|turn| turn.get()),
                            )? };
                            Ok(ApplicationStart::Candidate(world.begin_player_command_with_materials(
                                &begin_facts.id,
                                &begin_scope.scope.actor_id,
                                command,
                                false,
                                materials,
                            )?))
                        },
                        route_restart,
                        move |question| {
                            let game = game.clone();
                            let cancel = pending_route.clone();
                            async move { game.answer_operation_cancellable(question, cancel).await }
                        },
                        move |output, budget| {
                            let RuntimeDirectOutput::Prepared(product) = output else {
                                unreachable!("ordinary command cannot preview")
                            };
                            let timing = stage_attack.as_ref().and_then(|turn| turn.get());
                            let (value, _temporary, review) =
                                if let Some(offer) = product.strike_review() {
                                    let reviews = stage_reviews.as_ref()
                                        .ok_or_else(|| RuntimeError::application_refused("Attack review has no owner."))?;
                                    let scope = stage_scope.as_ref()
                                        .ok_or_else(|| RuntimeError::application_refused("Attack review has no scope."))?;
                                    let pending = reviews.prepare(
                                        &scope.scope, &prepare.request.command, timing, offer, budget,
                                    ).map_err(WorldError::candidate_refusal)?;
                                    let (value, custody) = pending.result(
                                        offer, product.outcome(), timing.map(|turn| &turn.scope), budget,
                                    )?;
                                    (value, Some(custody), Some(contact::Update::Offer(pending)))
                                } else {
                                    let review = stage_selected.as_ref().and_then(|slot| slot.get())
                                        .filter(|_| product.outcome().ok)
                                        .map(|entry| contact::Update::Consume(entry.clone()));
                                    let execution = timing.map(|turn| &turn.scope);
                                    let (value, custody) = attack_result::encode(
                                        &product, &prepare.actor_id, execution, budget,
                                    )?;
                                    (value, custody, review)
                                };
                            let receipt = GameplayReceipt {
                                id: prepare.id.clone(),
                                epoch: prepare.epoch,
                                fingerprint: prepare.fingerprint.clone(),
                                recovery_fingerprint: Some(prepare.recovery_fingerprint.clone()),
                                expires_at: now_ms().saturating_add(RETRY_MS) as u64,
                                result: RawValue::from_string(value)
                                    .map_err(RuntimeError::application_refused)?,
                            };
                            let accepted = match &speaker {
                                Some(speaker) => stage.stage_speech(
                                    &product, Some(receipt), None, Speaker::Player(&speaker.scope),
                                )?,
                                None => stage.stage(&product, Some(receipt))?,
                            };
                            Ok(if let Some(turn) = timing {
                                let result = attack_result::AcceptedAttack::prepare(product.outcome(), budget)?;
                                let request = result.pending().then(|| {
                                    ReleaseReviewRequest::prepare(prepare.clone(), turn, budget)
                                }).transpose()?;
                                ResultOwner::WithAttack { value: accepted, result, review, request }
                            } else if let Some(update) = review {
                                ResultOwner::WithReview(accepted, update)
                            } else if prepare.request.command.after_walk.is_some() {
                                ResultOwner::Inspection { value: accepted, ok: product.outcome().ok }
                            } else {
                                ResultOwner::Accepted(accepted)
                            })
                        },
                        move |fence, key, staged| {
                            let settle = || {
                                if settle_route.as_ref().is_some_and(|route| route.is_cancelled()) {
                                    return Ok(fence.settle(key, false)?);
                                }
                                let consumes_review = matches!(staged,
                                    ResultOwner::WithReview(_, contact::Update::Consume(_))
                                    | ResultOwner::WithAttack { review: Some(contact::Update::Consume(_)), .. }
                                );
                                if consumes_review
                                    && finish_selected.as_ref().and_then(|selected| selected.get())
                                        .is_none_or(|approval| !approval.current())
                                {
                                    return Err(AccessError::Changed.into());
                                }
                                finish_authority.current(
                                    &finish_scope, Capability::Play, true, |scope, _| {
                                        if remembered || private_trade {
                                            return finish_world.with_unedited_history(&scope.actor_id, || {
                                                Ok(fence.settle(key, true)?)
                                            })?.ok_or(WorldError::ProjectionChanged);
                                        }
                                        Ok(fence.settle(key, true)?)
                                    },
                                )?
                            };
                            if let Some(walk) = &finish_after_walk {
                                let ResultOwner::Inspection { ok, .. } = staged else {
                                    return Err(StoreError::InvalidRecord.into());
                                };
                                finish_inputs.settle_storage_inspection(&finish_scope, walk, *ok, |current| {
                                    if current { settle() } else { Ok(fence.settle(key, false)?) }
                                })
                            } else if let Some(turn) = finish_attack.as_ref().and_then(|turn| turn.get()) {
                                let ResultOwner::WithAttack { result, review, request, .. } = staged else {
                                    return Err(StoreError::InvalidRecord.into());
                                };
                                finish_inputs.accept_attack(
                                    &finish_scope, turn, result.action(), result.pending(), request.clone(),
                                    matches!(review, Some(contact::Update::Offer(_))), settle,
                                )
                            } else {
                                settle()
                            }
                        },
                        move |result| {
                            // Keep the exact claim through publication, even
                            // when the HTTP caller has dropped its interest.
                            let _claim = claim;
                            let _build_route = build_route;
                            let _intake = intake;
                            match result {
                                ResultOwner::Accepted(value) | ResultOwner::Inspection { value, .. } => accept.accept(value),
                                ResultOwner::WithReview(value, update) => {
                                    publish_reviews.as_ref().expect("accepted attack review owns its publisher").publish(update);
                                    accept.accept(value);
                                }
                                ResultOwner::WithAttack { value, review, .. } => {
                                    if let Some(update) = review {
                                        publish_reviews.as_ref().expect("accepted attack review owns its publisher").publish(update);
                                    }
                                    accept.accept(value);
                                }
                                _ => {}
                            }
                        },
                    )
                    .await;
                let prior = match applied {
                    Ok(None) | Err(WorldError::RouteChanged)
                        if route_cancel.as_ref().is_some_and(|route| route.is_cancelled()) => Some(STOPPED_BUILD),
                    // A newer key or click can retire the walk after admission.
                    // A rejected settlement is a known refusal, not lost access.
                    Ok(None) if facts.request.command.after_walk.is_some() => Some(STORAGE_CHANGED),
                    Err(WorldError::RouteChanged) => Some(ResultOwner::Refused(
                        "site-review-stale", "The route changed. Review the building site and try again.",
                    )),
                    other => other?,
                };
                permits.current(&scope, Capability::Play, true, |scope, _| {
                    report(prior.as_ref(), &facts, scope, epoch.1, false, budget)
                })?
            },
            WorldError::profile_outcome
        )
    }
}

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct AimBasis {
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    empty_space: bool,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    body_reference: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    pose_reference: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    displayed_at: Option<f64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    surface_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    shape_id: Option<String>,
}

impl AimBasis {
    fn geometry(&self) -> Option<AimGeometry<'_>> {
        if let Some(id) = self.surface_id.as_deref() {
            Some(AimGeometry::Surface(id))
        } else {
            self.shape_id.as_deref().map(AimGeometry::Shape)
        }
    }
}

fn valid_body_reference(reference: &str) -> bool {
    reference.len() == 64
        && reference
            .bytes()
            .all(|value| value.is_ascii_digit() || (b'a'..=b'f').contains(&value))
}

impl CommandInput {
    fn permits_manual_pause(&self) -> bool {
        matches!(self.kind, CommandKind::Goal | CommandKind::Journal | CommandKind::Cancel | CommandKind::EncounterPreference)
            || self.kind == CommandKind::Handover
                && self.handover_operation.is_some_and(|op| op.ends())
            || self.kind == CommandKind::Coaching && self.coaching_operation.is_some_and(|op|op.ends())
    }
}

impl CommandRequest {
    pub(crate) fn is_speech(&self) -> bool {
        self.command.kind == CommandKind::Say
    }

    fn check(&self) -> Result<(), WorldError> {
        use crate::world_input::valid_input_id as id;
        let command = &self.command;
        if command.after_walk.is_some() || command.expected_storage.is_some() {
            let valid = command.container_id.as_deref().is_some_and(|container| match (&command.after_walk, &command.expected_storage) {
                (Some(walk), None) => walk.valid() && container.starts_with("contact-"),
                (None, Some(selection)) => selection.valid() && container == selection.container_id
                    && (container == selection.root_id || !container.starts_with("contact-")),
                _ => false,
            });
            if !valid || command.kind != CommandKind::InspectItem ||
                !serde_json::to_value(command).is_ok_and(|value| value.as_object().is_some_and(|fields| fields.len() == 3))
            {
                return Err(AccessError::Forbidden.into());
            }
        }
        let point_binding_valid = match (command.aim_point, command.aim_basis.as_ref()) {
            (None, None) => true,
            (Some(_), Some(basis)) if command.body_reference.is_none()
                && (matches!(command.kind, CommandKind::Aim | CommandKind::ShootOnce | CommandKind::ReleaseShot)
                    || (command.kind == CommandKind::Strike && command.item_id.is_some()
                        && command.execution.is_none() && command.auto_equip != Some(true))) =>
            {
                let stamped = basis.pose_reference.is_some() || basis.displayed_at.is_some();
                match (&basis.body_reference, &basis.surface_id, &basis.shape_id, basis.empty_space) {
                    (Some(body), None, None, false) => valid_body_reference(body)
                        && command.target_id.as_deref().is_some_and(id)
                        && (!stamped || basis.pose_reference.as_ref().is_some_and(|token| {
                            !token.is_empty() && token.len() <= crate::player_references::PRIVATE_CURSOR_BYTES
                        }) && basis.displayed_at.is_some_and(|at| at.is_finite() && at >= 0.0)),
                    (None, Some(static_id), None, false) | (None, None, Some(static_id), false) => {
                        command.kind != CommandKind::Strike && !stamped && id(static_id) && command.target_id.is_none()
                    }
                    (None, None, None, true) => command.kind != CommandKind::Strike && !stamped && command.target_id.is_none(),
                    _ => false,
                }
            }
            _ => false,
        };
        let arrangement = command.kind.arrangement().is_some();
        if command.expected_work.as_deref().is_some_and(|value| {
            command.kind != CommandKind::Cancel || !valid_body_reference(value)
        }) {
            return Err(AccessError::Forbidden.into());
        }
        if (command.kind == CommandKind::Goal) != command.goal.is_some()
            || (command.kind == CommandKind::Journal) != command.journal.is_some()
            || command.goal.as_ref().is_some_and(|change| change.requires_impact())
                != command.expected_goal_impact.is_some()
            || command.expected_goal_impact.as_deref().is_some_and(|value| !valid_body_reference(value))
            || command.journal_source.as_deref().is_some_and(|token| {
                !matches!(command.kind, CommandKind::Goal | CommandKind::Journal)
                    || token.len() > crate::player_references::PRIVATE_CURSOR_BYTES
            })
        {
            return Err(AccessError::Forbidden.into());
        }
        let equip_strike =
            matches!(command.kind, CommandKind::Strike) && command.auto_equip == Some(true);
        if stream::parse(&self.command_id).is_none()
            || !point_binding_valid
            || command.primary_action.as_ref().is_some_and(|selection| {
                !matches!(command.kind, CommandKind::Gather | CommandKind::Strike | CommandKind::Aim
                    | CommandKind::ShootOnce | CommandKind::Hunt | CommandKind::ReleaseShot | CommandKind::EncounterPreference)
                    || !id(&selection.target_id)
                    || if command.kind == CommandKind::ReleaseShot { command.target_id.is_some() }
                        else { command.target_id.as_ref() != Some(&selection.target_id) }
                    || selection.action_id.is_empty()
                    || !valid_body_reference(&selection.reference)
                    || (command.kind == CommandKind::Gather && command.item_id.is_some())
                    || command.gathering_mode.is_some()
                    || command.aim_point.is_some() || command.body_reference.is_some()
                    || command.execution.is_some()
            })
            || (command.encounter_preference.is_some() != (command.kind == CommandKind::EncounterPreference))
            || command.encounter_preference.as_ref().is_some_and(|request| !valid_body_reference(&request.reference))
            || command.execution.as_ref().is_some_and(|execution| {
                !execution.valid(id) || !match execution {
                    AttackControl::Begin { .. } =>
                        matches!(command.kind, CommandKind::Aim | CommandKind::Strike)
                            && command.lethal_review_id.is_none() && command.auto_equip != Some(true),
                    AttackControl::Release { .. } =>
                        matches!(command.kind, CommandKind::ReleaseShot | CommandKind::ReleaseStrike)
                            && command.lethal_review_id.is_none(),
                    AttackControl::ConfirmReview { .. } =>
                        matches!(command.kind, CommandKind::Aim | CommandKind::Strike | CommandKind::ReleaseShot | CommandKind::ReleaseStrike)
                            && command.lethal_review_id.is_some(),
                    AttackControl::Cancel { .. } =>
                        command.kind == CommandKind::Cancel && command.lethal_review_id.is_none(),
                }
            })
            || Uuid::parse_str(&self.command_epoch).is_err()
            || (!arrangement && !equip_strike && !matches!(command.kind, CommandKind::Unequip | CommandKind::InspectItem | CommandKind::LearnRecord)
                && command.expected_revision.is_some())
            || (!arrangement && !matches!(command.kind, CommandKind::Unequip | CommandKind::LearnRecord)
                && command.placement_revision.is_some())
            || (!arrangement
                && (command.target_revision.is_some() || command.expected_contents_revision.is_some()))
            || (!matches!(command.kind, CommandKind::LearnRecord) && command.record_pin.is_some())
            || (!matches!(command.kind, CommandKind::InspectItem)
                && (command.container_id.is_some() || command.after.is_some() || command.expected_scope.is_some()))
            || command.inventory_group.as_ref().is_some_and(|token| {
                !matches!(command.kind, CommandKind::Drop | CommandKind::TransferItem)
                    || token.is_empty() || token.len() > 2048
                    || !token.bytes().all(|byte| byte.is_ascii_hexdigit())
            })
            || command.expected_claim_revision.is_some_and(|revision| {
                command.kind != CommandKind::Pickup || command.item_id.is_none() || revision == 0
            })
            || command.quantity.is_some_and(|quantity| {
                (!arrangement && !matches!(command.kind, CommandKind::Pickup | CommandKind::Drop))
                    || quantity == 0 || quantity > openlegend_simulation::identity::MAX_SAFE_INTEGER
            })
            || (command.kind!=CommandKind::Express && command.verb.is_some())
            || (command.kind!=CommandKind::Coaching && (command.coaching_operation.is_some() || command.attribute_id.is_some() || command.episode_id.is_some() || command.practice_attempt_id.is_some()))
            || (!matches!(command.kind, CommandKind::Craft | CommandKind::Teach) && command.recipe_id.is_some())
            || (command.kind != CommandKind::Craft && command.tools.is_some())
            || command.tools.as_ref().is_some_and(|tools| {
                tools.len() != 1 || tools.iter().any(|(role, item)| !id(role) || !id(item))
            })
            || (command.kind.ranged_start().is_none() && !matches!(command.kind, CommandKind::Guard | CommandKind::Strike)
                && command.auto_equip.is_some())
            || (command.kind.ranged_start().is_none() && !matches!(command.kind, CommandKind::PracticeShot)
                && command.ammunition_id.is_some())
            || (!matches!(command.kind, CommandKind::ReleaseShot) && command.aim_id.is_some())
            || command.body_reference.as_ref().is_some_and(|reference| {
                !command.kind.binds_target_life()
                    || command.target_id.is_none()
                    || !valid_body_reference(reference)
            })
            || (!matches!(command.kind, CommandKind::TendFire) && command.fire_operation.is_some())
            || (!matches!(command.kind, CommandKind::TreatScar) && command.scar_id.is_some())
            || (!matches!(command.kind, CommandKind::TreatInjury)
                && (command.method.is_some() || command.injury_id.is_some() || command.injury_revision.is_some()))
            || (matches!(command.kind, CommandKind::WorkScenery) != command.manner.is_some())
            || (matches!(command.kind, CommandKind::OperateGate) != command.gate_choice.is_some())
            || (matches!(command.kind, CommandKind::ImpactBoundary) != command.impact_choice.is_some())
            || (!matches!(command.kind, CommandKind::PlaceHearth) && command.hearth_plan.is_some())
            || (matches!(command.kind, CommandKind::Construction) != command.construction_plan.is_some())
            || (!matches!(command.kind, CommandKind::PlaceAssembly) && command.assembly_plan.is_some())
            || (!matches!(command.kind, CommandKind::Follow)
                && (command.distance.is_some() || command.follow_until.is_some() || command.complete_follow.is_some()))
            || (!matches!(command.kind, CommandKind::Say)
                && (command.text.is_some()
                    || command.volume.is_some()
                    || command.public_appeal.is_some()
                    || command.directions_span.is_some()
                    || command.map_proof.is_some()
                    || !command.map_choices.is_empty()))
            || (!matches!(
                command.kind,
                CommandKind::StatusEffect | CommandKind::Strike
            ) && command.definition_id.is_some())
            || (!matches!(command.kind, CommandKind::StatusEffect) && command.effect_operation.is_some())
            || (!matches!(command.kind, CommandKind::StatusEffect | CommandKind::Guard) && command.facing_heading.is_some())
            || (!command.kind.may_offer_lethal_review()
                && !matches!(command.kind, CommandKind::Cancel)
                && command.lethal_review_id.is_some())
            || (!matches!(command.kind, CommandKind::Cook)
                && (command.preparation_id.is_some()
                    || command.preparation_version.is_some()
                    || command.preparation_digest.is_some()
                    || command.inputs.is_some()))
        {
            return Err(AccessError::Forbidden.into());
        }
        if !matches!(command.kind, CommandKind::Handover)
            && (command.handover_operation.is_some() || command.offered_items.is_some()
                || command.requested_items.is_some() || command.offer_id.is_some()
                || command.expected_offer_revision.is_some())
        {
            return Err(AccessError::Forbidden.into());
        }
        match command.kind {
            CommandKind::Goal | CommandKind::Journal
                if command.position.is_none() && command.target_id.is_none()
                    && command.known_place.is_none() && command.item_id.is_none()
                    && command.gathering_mode.is_none() && command.expected_action_id.is_none() => Ok(()),
            CommandKind::EncounterPreference
                if command.position.is_none() && command.known_place.is_none()
                    && command.target_id.as_deref().is_some_and(id) && command.item_id.is_none()
                    && command.gathering_mode.is_none() && command.expected_action_id.is_none() => Ok(()),
            CommandKind::Handover
                if command.position.is_none() && command.known_place.is_none()
                    && command.gathering_mode.is_none() && command.expected_action_id.is_none()
                    && command.item_id.is_none()
                    && (command.target_id.as_deref().is_some_and(id)
                        || command.target_id.is_none()
                            && command.handover_operation.is_some_and(|op| op.ends()))
                    && command.gift().is_some_and(|gift| gift.valid()) => Ok(()),
            CommandKind::InspectItem
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.target_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.expected_action_id.is_none()
                    && command.container_id.as_deref().is_some_and(id)
                    && match command.item_id.as_deref() {
                        Some(item) => id(item) && command.expected_revision.is_some()
                            && command.after.is_none() && command.expected_scope.is_none(),
                        // The caller binds an opaque body contact or a bag
                        // disclosed by the current native inspection.
                        None => match (command.after.as_deref(), command.expected_scope.as_ref(), command.expected_revision) {
                            (None, None, None) => command.after_walk.is_some() || command.expected_storage.is_some(),
                            (Some(after), Some(scope), Some(_)) => id(after) && scope.units_len() == 64,
                            _ => false,
                        },
                    } => Ok(()),
            CommandKind::Follow
                if command.position.is_none()
                    && command.expected_action_id.is_none()
                    && command.known_place.is_none()
                    && command.target_id.as_deref().is_some_and(id)
                    && command.item_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.distance.is_none_or(|n| n.is_finite() && n > 0.0)
                    && command.follow_until.is_none_or(|n| n.is_finite() && n >= 0.0)
                    && command.complete_follow != Some(false) => Ok(()),
            CommandKind::Evade
                if command.expected_action_id.is_none()
                    && command.target_id.is_none()
                    && command.item_id.is_none()
                    && command.known_place.is_none()
                    && command.gathering_mode.is_none()
                    && command.position.as_ref().is_some_and(|point| {
                        id(&point.surface_id)
                            && [point.x, point.y, point.z].iter().all(|n| n.is_finite())
                    }) => Ok(()),
            CommandKind::Aim | CommandKind::ShootOnce | CommandKind::Hunt
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.expected_action_id.is_none()
                    && command.gathering_mode.is_none()
                    && (command.aim_point.is_some() || command.target_id.as_deref().is_some_and(id))
                    && command.item_id.as_deref().is_none_or(id)
                    && command.ammunition_id.as_deref().is_none_or(id) =>
            {
                Ok(())
            }
            CommandKind::Guard
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.expected_action_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.item_id.as_deref().is_some_and(id)
                    && match (command.target_id.as_deref(), command.facing_heading) {
                        (Some(target), None) => id(target),
                        (None, Some(heading)) => heading.is_finite(),
                        _ => false,
                    } => Ok(()),
            CommandKind::ReleaseStrike
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.gathering_mode.is_none()
                    && command.item_id.is_none()
                    && command.target_id.is_none()
                    && command.expected_action_id.as_deref().is_some_and(id) => Ok(()),
            CommandKind::ReleaseShot
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.expected_action_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.item_id.is_none()
                    && command.target_id.as_deref().is_none_or(id)
                    && command.aim_id.as_deref().is_some_and(id) =>
            {
                Ok(())
            }
            CommandKind::PracticeShot
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.expected_action_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.target_id.as_deref().is_some_and(id)
                    && command.item_id.as_deref().is_none_or(id)
                    && command.ammunition_id.as_deref().is_none_or(id) =>
            {
                Ok(())
            }
            CommandKind::Strike
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.item_id.as_deref().is_none_or(id)
                    && (!equip_strike || command.item_id.is_some())
                    && command.expected_revision.is_none_or(|revision| revision <= openlegend_simulation::identity::MAX_SAFE_INTEGER)
                    && command.expected_action_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.target_id.as_deref().is_some_and(id)
                    && command.definition_id.as_deref().is_some_and(id) =>
            {
                Ok(())
            }
            CommandKind::Respawn
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.target_id.is_none()
                    && command.item_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.expected_action_id.is_none() => Ok(()),
            CommandKind::Cancel
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.target_id.is_none()
                    && command.item_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.expected_action_id.as_deref().is_none_or(id)
                    && (command.expected_work.is_some() || command.expected_action_id.is_some()
                        || command.lethal_review_id.is_some() || command.execution.is_some()) =>
            {
                Ok(())
            }
            CommandKind::Gather
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.expected_action_id.is_none()
                    && command.target_id.as_deref().is_some_and(id)
                    && command.item_id.as_deref().is_none_or(id) =>
            {
                let wants_tool = match command.gathering_mode {
                    Some(GatheringMode::CarriedTool | GatheringMode::EquippedTool) => true,
                    Some(GatheringMode::AvailableTools | GatheringMode::BareHands) => false,
                    None => command.item_id.is_some(),
                };
                if wants_tool == command.item_id.is_some() {
                    Ok(())
                } else {
                    Err(AccessError::Forbidden.into())
                }
            }
            CommandKind::Harvest
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.expected_action_id.is_none()
                    && command.target_id.as_deref().is_some_and(id)
                    && command.item_id.is_none()
                    && command.gathering_mode.is_none() => Ok(()),
            CommandKind::Fish | CommandKind::Pickup
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.expected_action_id.is_none()
                    && command.target_id.as_deref().is_some_and(id)
                    && command.item_id.as_deref().is_none_or(id)
                    && (command.item_id.is_some()
                        || (matches!(command.kind, CommandKind::Pickup) && command.quantity.is_none()))
                    && command.gathering_mode.is_none() =>
            {
                Ok(())
            }
            CommandKind::Drop if command.position.is_none()
                && command.known_place.is_none()
                && command.expected_action_id.is_none()
                && command.target_id.is_none()
                && command.item_id.as_deref().is_some_and(id)
                && command.quantity.is_some()
                && command.gathering_mode.is_none() => Ok(()),
            CommandKind::Craft
                if command.position.is_none() && command.known_place.is_none()
                    && command.target_id.is_none() && command.item_id.is_none()
                    && command.expected_action_id.is_none() && command.gathering_mode.is_none()
                    && command.recipe_id.as_deref().is_some_and(openlegend_simulation::values::is_safe_record_id)
                => Ok(()),
            CommandKind::Express if command.position.is_none() && command.known_place.is_none() && command.item_id.is_none()
                && command.expected_action_id.is_none() && command.gathering_mode.is_none() && command.verb.as_deref().is_some_and(id)
                && command.target_id.as_deref().is_none_or(id) =>Ok(()),
            CommandKind::Coaching if command.position.is_none() && command.known_place.is_none() && command.item_id.is_none() && command.expected_action_id.is_none() && command.gathering_mode.is_none()
                && command.target_id.as_deref().is_none_or(id) && command.coaching_operation.is_some_and(|op|op.ends()==command.target_id.is_none()) && command.attribute_id.as_deref().is_some_and(id)
                && command.coaching_operation.is_some_and(|op| {
                    op.selection_valid(command.episode_id.as_deref(), command.practice_attempt_id.as_deref())
                }) => Ok(()),
            CommandKind::Teach
                if command.position.is_none() && command.known_place.is_none()
                    && command.item_id.is_none() && command.expected_action_id.is_none()
                    && command.gathering_mode.is_none() && command.target_id.as_deref().is_some_and(id)
                    && command.recipe_id.as_deref().is_some_and(openlegend_simulation::values::is_safe_record_id)
                => Ok(()),
            CommandKind::Say
                if command.position.is_none()
                    && command.directions_span.is_some() == command.known_place.is_some()
                    && command.known_place.as_ref().is_none_or(PlaceReference::valid)
                    && command.directions_span.as_ref().is_none_or(|span| {
                        command.public_appeal.is_none() && span.start < span.end
                            && command.text.as_ref().is_some_and(|text| {
                                text.borrowed().trimmed().slice(span.start..span.end)
                                    .is_some_and(|words| {
                                        let words = words.trimmed();
                                        !words.is_empty() && words.units_len()
                                            <= openlegend_simulation::reception::PLACE_LABEL_UTF16_LIMIT
                                    })
                            })
                    })
                    && command.expected_action_id.is_none()
                    && command.item_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.target_id.as_deref().is_none_or(id)
                    && command.public_appeal.as_deref().is_none_or(|appeal| {
                        command.target_id.is_none()
                            && openlegend_simulation::values::is_safe_record_id(appeal)
                    })
                    && command.text.is_some() => Ok(()),
            CommandKind::StatusEffect
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.expected_action_id.is_none()
                    && command.item_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.target_id.as_deref().is_some_and(id)
                    && command.definition_id.as_deref()
                        .is_some_and(openlegend_simulation::values::is_safe_record_id)
                    && command.effect_operation.is_some()
                    && command.facing_heading.is_none_or(f64::is_finite) => Ok(()),
            CommandKind::OperateGate
                if command.position.is_none() && command.known_place.is_none() && command.target_id.is_none()
                    && command.item_id.is_none() && command.expected_action_id.is_none()
                    && command.primary_action.is_none() && command.gate_choice.as_ref().is_some_and(|token|
                        token.len() <= crate::player_references::PRIVATE_CURSOR_BYTES
                            && token.bytes().all(|byte| byte.is_ascii_hexdigit())) =>
            {
                Ok(())
            }
            CommandKind::Construction
                if command.position.is_none() && command.known_place.is_none()
                    && command.expected_action_id.is_none() && command.gathering_mode.is_none()
                    && command.target_id.is_none() && command.item_id.is_none()
                    && command.construction_plan.as_ref().is_some_and(|plan| plan.valid()) => Ok(()),
            CommandKind::ImpactBoundary
                if command.position.is_none() && command.known_place.is_none() && command.target_id.is_none()
                    && command.item_id.is_none() && command.expected_action_id.is_none()
                    && command.primary_action.is_none() && command.impact_choice.as_ref().is_some_and(|token|
                        !token.is_empty() && token.len() <= crate::player_references::PRIVATE_CURSOR_BYTES
                            && token.bytes().all(|byte| byte.is_ascii_hexdigit())) => Ok(()),
            CommandKind::PlaceHearth
                if command.position.is_none() && command.known_place.is_none()
                    && command.expected_action_id.is_none() && command.gathering_mode.is_none()
                    && command.target_id.is_none() && command.item_id.is_none()
                    && command.hearth_plan.as_ref().is_some_and(|plan| plan.valid()) => Ok(()),
            CommandKind::PlaceAssembly
                if command.position.is_none() && command.known_place.is_none()
                    && command.expected_action_id.is_none() && command.gathering_mode.is_none()
                    && command.target_id.is_none() && command.item_id.is_none()
                    && command.assembly_plan.as_ref().is_some_and(|plan| plan.valid()) => Ok(()),
            CommandKind::TreatScar
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.expected_action_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.item_id.is_none()
                    && command.target_id.as_deref().is_some_and(id)
                    && command.scar_id.as_deref().is_some_and(openlegend_simulation::values::is_safe_record_id)
                => Ok(()),
            CommandKind::WorkScenery
                if command.position.is_none() && command.known_place.is_none() && command.expected_action_id.is_none()
                    && command.gathering_mode.is_none() && command.item_id.is_none()
                    && command.target_id.as_deref().is_some_and(openlegend_simulation::values::is_safe_record_id)
                => Ok(()),
            CommandKind::TreatInjury
                if command.position.is_none() && command.known_place.is_none() && command.expected_action_id.is_none()
                    && command.gathering_mode.is_none() && command.item_id.is_none() && command.target_id.is_none()
                    && command.method.as_deref().is_some_and(openlegend_simulation::values::is_safe_record_id)
                    && command.injury_id.as_deref().is_some_and(openlegend_simulation::values::is_safe_record_id)
                    && command.injury_revision.is_some_and(|revision|
                        (1..=openlegend_simulation::identity::MAX_SAFE_INTEGER).contains(&revision)) => Ok(()),
            CommandKind::TendFire
                if command.position.is_none() && command.known_place.is_none()
                    && command.expected_action_id.is_none() && command.gathering_mode.is_none()
                    && command.target_id.as_deref().is_some_and(id)
                    && command.fire_operation.is_some_and(|operation| command.item_id.as_deref()
                        .is_none_or(|item| operation == FireOperation::Fuel && id(item)))
                => Ok(()),
            CommandKind::Cook
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.expected_action_id.is_none()
                    && command.target_id.as_deref().is_some_and(id)
                    && command.item_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.preparation_id.as_deref().is_some_and(openlegend_simulation::values::is_safe_record_id)
                    && command.preparation_version.is_some_and(|version| version > 0)
                    && command.preparation_digest.as_deref().is_some_and(|digest| {
                        !digest.is_empty() && digest.encode_utf16().count() <= 128
                    })
                    && command.inputs.as_ref().is_some_and(openlegend_simulation::runtime::valid_preparation_inputs) =>
            {
                Ok(())
            }
            CommandKind::LearnRecord
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.expected_action_id.is_none()
                    && command.target_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.item_id.as_deref().is_some_and(id)
                    && command.expected_revision.is_some()
                    && command.placement_revision.is_some()
                    && command.record_pin.as_ref().is_some_and(|pin| pin.is_valid()) => Ok(()),
            CommandKind::TransferItem | CommandKind::SplitItem | CommandKind::MergeItem
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.expected_action_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.item_id.as_deref().is_some_and(id)
                    && command.target_id.as_deref().is_some_and(id)
                    && command.expected_revision.is_some()
                    && command.placement_revision.is_some()
                    && command.target_revision.is_some()
                    && command.quantity.is_some() => Ok(()),
            CommandKind::Eat | CommandKind::Equip | CommandKind::Unequip
                if command.position.is_none()
                    && command.known_place.is_none()
                    && command.expected_action_id.is_none()
                    && command.target_id.is_none()
                    && command.gathering_mode.is_none()
                    && command.item_id.as_deref().is_some_and(id)
                    && (matches!(command.kind, CommandKind::Eat | CommandKind::Equip)
                        || command.expected_revision.is_some() && command.placement_revision.is_some()) => Ok(()),
            _ => Err(AccessError::Forbidden.into()),
        }
    }

    fn prepare(
        self,
        scope: &RequestScope,
        epoch: u64,
        mut custody: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<PreparedRequest, WorldError> {
        let digest_bytes = self.command.text.as_ref().map_or(0, JsText::units_len)
            .checked_add(self.command.inventory_group.as_ref().map_or(0, String::len))
            .and_then(|bytes| bytes.checked_add(self.command.gate_choice.as_ref().map_or(0, String::len)))
            .and_then(|bytes| bytes.checked_add(self.command.impact_choice.as_ref().map_or(0, String::len)))
            .and_then(|bytes| bytes.checked_mul(6))
            .and_then(|bytes| bytes.checked_add(8192))
            .ok_or(StoreError::Capacity)?;
        let additional = budget.reserve(digest_bytes).map_err(|_| StoreError::Capacity)?;
        custody
            .merge(additional)
            .map_err(|_| StoreError::Capacity)?;
        let body = |value: Result<String, serde_json::Error>| {
            value.map_err(|_| WorldError::Storage(StoreError::InvalidRecord))
        };
        let id = sha256_hex(body(json_record(&self.command_id))?.as_bytes());
        let digest = sha256_hex(body(json_record(&self.command))?.as_bytes());
        let fingerprint = sha256_hex(
            body(json_record(&(&self.command_epoch, &digest, scope)))?.as_bytes(),
        );
        let recovery_fingerprint = sha256_hex(
            body(json_record(&(&self.command_epoch, &digest, scope.recovery_fields())))?.as_bytes(),
        );
        Ok(PreparedRequest {
            actor_id: scope.actor_id.clone(),
            id: format!("gameplay:{}:{}:{id}", scope.account_id, self.command_epoch),
            fingerprint,
            recovery_fingerprint,
            gift: self.command.gift(),
            record: if matches!(self.command.kind, CommandKind::LearnRecord) {
                Some(openlegend_simulation::commands::RecipeRecordSelection {
                    item_id: self.command.item_id.clone().ok_or(StoreError::InvalidRecord)?,
                    expected_revision: self.command.expected_revision.ok_or(StoreError::InvalidRecord)?,
                    placement_revision: self.command.placement_revision.ok_or(StoreError::InvalidRecord)?,
                    record_pin: self.command.record_pin.clone().ok_or(StoreError::InvalidRecord)?,
                })
            } else { None },
            request: self,
            epoch,
            _custody: custody,
        })
    }
}

impl CommandInput {
    fn owned_move(&self) -> Result<OwnedMove<&str>, StoreError> {
        Ok(OwnedMove {
            arrangement: self.kind.arrangement().ok_or(StoreError::InvalidRecord)?,
            item_id: self.item_id.as_deref().ok_or(StoreError::InvalidRecord)?,
            target_id: self.target_id.as_deref().ok_or(StoreError::InvalidRecord)?,
            quantity: self.quantity.ok_or(StoreError::InvalidRecord)?,
            expected_revision: self.expected_revision.ok_or(StoreError::InvalidRecord)?,
            placement_revision: self.placement_revision.ok_or(StoreError::InvalidRecord)?,
            expected_contents_revision: self.expected_contents_revision,
            target_revision: self.target_revision.ok_or(StoreError::InvalidRecord)?,
            world_storage: None,
        })
    }

    fn gift(&self) -> Option<openlegend_simulation::handover::GiftIntent> {
        Some(openlegend_simulation::handover::GiftIntent {
            handover_operation: self.handover_operation?,
            offered_items: self.offered_items.clone(),
            requested_items: self.requested_items.clone(),
            offer_id: self.offer_id.clone(),
            expected_offer_revision: self.expected_offer_revision,
        })
    }
}

impl PreparedRequest {
    fn command<'a>(
        &'a self,
        destination: Option<&'a SurfacePoint>,
        target: Option<&'a str>,
        ranged_target: Option<RuntimeRangedTarget<'a>>,
        speech_target: Option<(&'a str, SpeechTargetRole)>,
        directions: Option<&'a openlegend_simulation::speech::SpokenDirections>,
        strike_permission: Option<&'a openlegend_simulation::runtime::StrikePermission>,
        trade_evidence: Option<&'a Arc<openlegend_simulation::handover::TradeEvidence>>,
        group: Option<&'a OwnedStockSelection>,
        world_source: Option<&'a str>,
        attack: Option<&'a AttackTurn>,
    ) -> Result<RuntimePlayerCommand<'a>, WorldError> {
        let input = &self.request.command;
        let timing = attack.and_then(AttackTurn::native_input);
        let timed_begin = timing == Some(PlayerAttackInput::Begin);
        let (sample, may_wait) = match timing {
            Some(PlayerAttackInput::Release { input, may_wait }) => (input, may_wait),
            _ => (TimedReleaseInput::Ordinary, false),
        };
        match input.kind {
            CommandKind::Goal | CommandKind::Journal | CommandKind::EncounterPreference => Err(StoreError::InvalidRecord.into()),
            CommandKind::Handover => Ok(RuntimePlayerCommand::Handover {
                target: target.ok_or(StoreError::InvalidRecord)?,
                gift: self.gift.as_ref().ok_or(StoreError::InvalidRecord)?,
                evidence: trade_evidence,
            }),
            CommandKind::LearnRecord => Ok(RuntimePlayerCommand::LearnRecord(
                self.record.as_ref().ok_or(StoreError::InvalidRecord)?,
            )),
            CommandKind::Express=>Ok(RuntimePlayerCommand::Express{verb:input.verb.as_deref().ok_or(StoreError::InvalidRecord)?,
                target:if input.target_id.is_some(){Some(target.ok_or(StoreError::InvalidRecord)?)}else{None}}),
            CommandKind::Coaching=>{
                let Some(RuntimeRangedTarget::Subject {id,life})=ranged_target else{return Err(StoreError::InvalidRecord.into())};
                Ok(RuntimePlayerCommand::Coaching {
                    target: id, life, attribute: input.attribute_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                    op: input.coaching_operation.ok_or(StoreError::InvalidRecord)?,
                    episode: input.episode_id.as_deref(), attempt: input.practice_attempt_id.as_deref(),
                })
            }
            CommandKind::Teach => {
                let Some(RuntimeRangedTarget::Subject { id, life }) = ranged_target else {
                    return Err(StoreError::InvalidRecord.into());
                };
                Ok(RuntimePlayerCommand::Teach {
                    target: id,
                    life,
                    recipe: input.recipe_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                })
            }
            CommandKind::InspectItem if input.item_id.is_none() => Ok(RuntimePlayerCommand::InspectStorage {
                root: target.ok_or(StoreError::InvalidRecord)?,
                after: input.after.as_deref(),
                expected_scope: input.expected_scope.as_ref(),
                expected_revision: input.expected_revision,
            }),
            CommandKind::InspectItem => Ok(RuntimePlayerCommand::InspectItem {
                item: input.item_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                container: input.container_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                expected_revision: input.expected_revision.ok_or(StoreError::InvalidRecord)?,
            }),
            CommandKind::Follow => Ok(RuntimePlayerCommand::Follow {
                target: target.ok_or(StoreError::InvalidRecord)?,
                distance: input.distance,
                until: input.follow_until,
                complete: input.complete_follow,
            }),
            CommandKind::Strike => Ok(RuntimePlayerCommand::Strike {
                target: target.ok_or(StoreError::InvalidRecord)?,
                aim: input.aim_point,
                definition: input
                    .definition_id
                    .as_deref()
                    .ok_or(StoreError::InvalidRecord)?,
                weapon: input.item_id.as_deref(),
                auto_equip: input.auto_equip == Some(true),
                equipment_revision: input.expected_revision,
                permission: strike_permission,
                timed_begin,
            }),
            CommandKind::Aim | CommandKind::ShootOnce | CommandKind::Hunt => {
                Ok(RuntimePlayerCommand::RangedStart {
                    mode: input.kind.ranged_start().ok_or(StoreError::InvalidRecord)?,
                    target: ranged_target.ok_or(StoreError::InvalidRecord)?,
                    weapon: input.item_id.as_deref(),
                    ammunition: input.ammunition_id.as_deref(),
                    auto_equip: input.auto_equip.unwrap_or(false),
                    permission: strike_permission,
                    timed_begin,
                })
            }
            CommandKind::Guard => {
                let facing = match (ranged_target, input.facing_heading) {
                    (Some(RuntimeRangedTarget::Subject { id, life }), None) =>
                        RuntimeGuardFacing::Subject { id, life },
                    (None, Some(heading)) => RuntimeGuardFacing::Direction(heading),
                    _ => return Err(StoreError::InvalidRecord.into()),
                };
                Ok(RuntimePlayerCommand::Guard {
                    item: input.item_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                    facing,
                    auto_equip: input.auto_equip.unwrap_or(false),
                })
            }
            CommandKind::ReleaseStrike => Ok(RuntimePlayerCommand::ReleaseStrike {
                action: input.expected_action_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                permission: strike_permission,
                input: sample,
                may_wait,
            }),
            CommandKind::ReleaseShot => Ok(RuntimePlayerCommand::RangedRelease {
                action: input.aim_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                target: ranged_target,
                permission: strike_permission,
                input: if timing.is_none() && input.aim_point.is_some() {
                    TimedReleaseInput::Deliberate
                } else {
                    sample
                },
                may_wait,
            }),
            CommandKind::PracticeShot => Ok(RuntimePlayerCommand::PracticeShot {
                target: target.ok_or(StoreError::InvalidRecord)?,
                weapon: input.item_id.as_deref(),
                ammunition: input.ammunition_id.as_deref(),
            }),
            CommandKind::Evade => Ok(RuntimePlayerCommand::Evade(
                destination.ok_or(StoreError::InvalidRecord)?,
            )),
            CommandKind::Cancel if attack.is_some_and(|turn| turn.operation == AttackOperation::Cancel) => {
                Ok(attack.and_then(|turn| turn.action.as_deref())
                    .map_or(RuntimePlayerCommand::DismissStrikeReview, |id| RuntimePlayerCommand::Cancel(Some(id))))
            }
            CommandKind::Cancel if input.lethal_review_id.is_some() && input.expected_action_id.is_none() => {
                Ok(RuntimePlayerCommand::DismissStrikeReview)
            }
            CommandKind::Respawn => Ok(RuntimePlayerCommand::Respawn),
            CommandKind::Cancel => Ok(RuntimePlayerCommand::Cancel(
                input.expected_action_id.as_deref(),
            )),
            CommandKind::Gather => Ok(RuntimePlayerCommand::Gather {
                target: target.ok_or(StoreError::InvalidRecord)?,
                tool: input.item_id.as_deref(),
                mode: input.gathering_mode,
            }),
            CommandKind::Harvest => Ok(RuntimePlayerCommand::Harvest {
                target: target.ok_or(StoreError::InvalidRecord)?,
            }),
            CommandKind::Pickup => Ok(RuntimePlayerCommand::Pickup {
                target: target.ok_or(StoreError::InvalidRecord)?,
                item: input.item_id.as_deref(),
                quantity: input.quantity,
                expected_claim_revision: input.expected_claim_revision,
            }),
            CommandKind::Drop => {
                let item = input.item_id.as_deref().ok_or(StoreError::InvalidRecord)?;
                Ok(match group {
                    Some(group) => RuntimePlayerCommand::DropGroup { item, group },
                    None => RuntimePlayerCommand::Drop {
                        item,
                        quantity: input.quantity.ok_or(StoreError::InvalidRecord)?,
                    },
                })
            }
            CommandKind::Fish => Ok(RuntimePlayerCommand::Fish {
                target: target.ok_or(StoreError::InvalidRecord)?,
                tool: input.item_id.as_deref().ok_or(StoreError::InvalidRecord)?,
            }),
            CommandKind::Craft => Ok(RuntimePlayerCommand::Craft {
                recipe: input.recipe_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                tools: input.tools.as_ref(),
            }),
            CommandKind::Say => Ok(RuntimePlayerCommand::Say {
                map_choices: &input.map_choices,
                text: input.text.as_ref().ok_or(StoreError::InvalidRecord)?,
                target: speech_target,
                volume: input.volume,
                public_appeal: input.public_appeal.as_deref(),
                directions,
            }),
            CommandKind::StatusEffect => Ok(RuntimePlayerCommand::Status {
                target: target.ok_or(StoreError::InvalidRecord)?,
                definition: input.definition_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                operation: input.effect_operation.ok_or(StoreError::InvalidRecord)?,
                facing: input.facing_heading,
            }),
            CommandKind::OperateGate | CommandKind::ImpactBoundary | CommandKind::Construction => Err(StoreError::InvalidRecord.into()),
            CommandKind::PlaceHearth => {
                let plan = input.hearth_plan.as_ref().ok_or(StoreError::InvalidRecord)?;
                Ok(RuntimePlayerCommand::PlaceHearth {
                    definition: &plan.definition, site: &plan.site, review_digest: plan.review_digest.as_deref(),
                })
            }
            CommandKind::PlaceAssembly => Ok(RuntimePlayerCommand::PlaceAssembly(
                input.assembly_plan.as_ref().ok_or(StoreError::InvalidRecord)?,
            )),
            CommandKind::TreatScar => Ok(RuntimePlayerCommand::TreatScar {
                target: target.ok_or(StoreError::InvalidRecord)?,
                scar: input.scar_id.as_deref().ok_or(StoreError::InvalidRecord)?,
            }),
            CommandKind::WorkScenery => Ok(RuntimePlayerCommand::WorkScenery {
                target: input.target_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                manner: input.manner.ok_or(StoreError::InvalidRecord)?,
            }),
            CommandKind::TreatInjury => Ok(RuntimePlayerCommand::TreatInjury {
                method: input.method.as_deref().ok_or(StoreError::InvalidRecord)?,
                injury: input.injury_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                revision: input.injury_revision.ok_or(StoreError::InvalidRecord)?,
            }),
            CommandKind::TendFire => Ok(RuntimePlayerCommand::TendFire {
                target: target.ok_or(StoreError::InvalidRecord)?,
                operation: input.fire_operation.ok_or(StoreError::InvalidRecord)?,
                item: input.item_id.as_deref(),
            }),
            CommandKind::Cook => Ok(RuntimePlayerCommand::Cook {
                heat: target.ok_or(StoreError::InvalidRecord)?,
                preparation_id: input.preparation_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                preparation_version: input.preparation_version.ok_or(StoreError::InvalidRecord)?,
                preparation_digest: input.preparation_digest.as_deref().ok_or(StoreError::InvalidRecord)?,
                inputs: input.inputs.as_ref().ok_or(StoreError::InvalidRecord)?,
            }),
            CommandKind::TransferItem | CommandKind::SplitItem | CommandKind::MergeItem => {
                let mut selection = input.owned_move()?;
                if matches!(input.kind, CommandKind::TransferItem) {
                    selection.target_id = target.unwrap_or(selection.target_id);
                    selection.world_storage = target.or(world_source);
                }
                Ok(match group {
                    Some(group) => RuntimePlayerCommand::MoveGroup(selection, group),
                    None => RuntimePlayerCommand::TransferItem(selection),
                })
            }
            CommandKind::Eat => Ok(RuntimePlayerCommand::Eat(input.item_id.as_deref().ok_or(StoreError::InvalidRecord)?)),
            CommandKind::Equip => Ok(RuntimePlayerCommand::Equip(
                input.item_id.as_deref().ok_or(StoreError::InvalidRecord)?,
            )),
            CommandKind::Unequip => Ok(RuntimePlayerCommand::Unequip {
                item: input.item_id.as_deref().ok_or(StoreError::InvalidRecord)?,
                expected_revision: input.expected_revision.ok_or(StoreError::InvalidRecord)?,
                placement_revision: input.placement_revision.ok_or(StoreError::InvalidRecord)?,
            }),
        }
    }
}

fn report(
    owner: Option<&ResultOwner>,
    input: &PreparedRequest,
    scope: &RequestScope,
    fresh_epoch: bool,
    recovery: bool,
    budget: &ByteBudget,
) -> Result<Bytes, WorldError> {
    let receipt = owner.and_then(ResultOwner::receipt);
    let now = now_ms() as u64;
    if recovery {
        let scope_key = scope.key().map_err(|_| StoreError::InvalidRecord)?;
        let (status, message, result) = match receipt {
            None => (
                if fresh_epoch { "unknown" } else { "expired" },
                Some(
                    "The original result is not available. This does not confirm whether it happened.",
                ),
                None,
            ),
            Some(receipt)
                if receipt.recovery_fingerprint.as_deref() != Some(&input.recovery_fingerprint) =>
            {
                (
                    "unavailable",
                    Some("This result is unavailable for the current access and original request."),
                    None,
                )
            }
            Some(receipt) if now >= receipt.expires_at => (
                "expired",
                Some("The original result has expired. Its outcome remains unconfirmed."),
                None,
            ),
            Some(receipt) => ("resolved", None, Some(receipt.result.as_ref())),
        };
        #[derive(Serialize)]
        #[serde(rename_all = "camelCase")]
        struct Recovery<'a> {
            ok: bool,
            scope: &'a str,
            status: &'static str,
            #[serde(skip_serializing_if = "Option::is_none")]
            message: Option<&'static str>,
            #[serde(skip_serializing_if = "Option::is_none")]
            result: Option<&'a RawValue>,
            #[serde(skip_serializing_if = "Option::is_none")]
            save_status: Option<&'static str>,
        }
        return wire::encode(
            &Recovery {
                ok: result.is_some(),
                scope: &scope_key,
                status,
                message,
                result,
                save_status: result.map(|_| match owner {
                    Some(ResultOwner::Durable(_) | ResultOwner::Acknowledged(_)) => "saved",
                    _ => "accepted",
                }),
            },
            b"",
            b"",
            budget,
        )
        .map_err(WorldError::Wire);
    }
    let (code, message) = match receipt {
        Some(receipt) if now >= receipt.expires_at => {
            ("expired", "This command retry window has expired.")
        }
        Some(receipt) if receipt.fingerprint != input.fingerprint => (
            "idempotency-conflict",
            "That command ID was used for different input.",
        ),
        Some(receipt) => {
            return wire::encode(receipt.result.as_ref(), b"", b"", budget)
                .map_err(WorldError::Wire);
        }
        None if !fresh_epoch => (
            "expired",
            "The earlier controls are no longer current.",
        ),
        None => match owner {
            Some(ResultOwner::Refused(code, message)) => (*code, *message),
            _ => return Err(AccessError::Changed.into()),
        },
    };
    #[derive(Serialize)]
    struct Refused {
        ok: bool,
        code: &'static str,
        message: &'static str,
    }
    wire::encode(
        &Refused {
            ok: false,
            code,
            message,
        },
        b"",
        b"",
        budget,
    )
    .map_err(WorldError::Wire)
}
