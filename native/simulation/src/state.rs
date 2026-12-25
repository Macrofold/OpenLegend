//! Canonical physical records for the scoped native conversion.
//!
//! Installation is separate from deserialization: named unconverted fields are
//! retained only while inspecting an input and must be explicitly refused when
//! the selected installed closure would require their owner. No accepted world
//! can silently replace such a field with an empty value.

mod action_storage;
mod approach;
pub use approach::{ApproachGoal, ApproachInput};
mod work_approach;
pub(crate) use work_approach::{
    WorkApproach, WorkCandidate, WorkContact, WorkRoute, choose_work_route,
};
mod ground_wait;
mod route_choice;
pub use route_choice::RouteAdvice;
pub(crate) use ground_wait::{GroundWait, GroundConflict, Courtesy, CourtesyPhase, RoutedWalker};
mod agency;
mod goal_storage;
mod intent_storage;
mod inventory;
pub(crate) use inventory::{
    ContainerState, DeclaredOwner, Individuality, ItemLot, ItemRetirement, LineageKind,
    ObjectLineage, OwnershipDisclosure,
};
mod recorded_surface_point;
pub use recorded_surface_point::RecordedSurfacePoint;
mod residency;
mod root_removal;
pub(crate) use root_removal::RemovedPhysicalRoot;
use crate::identity::MAX_SAFE_INTEGER;
use crate::values::{
    AttributeState, DefinitionPin, StatusInstance, WorkInvocation, deserialize_present_option,
    deserialize_safe_integer,
};
pub(crate) use action_storage::{
    FundedAction, FundedActionFollow, FundedActionNavigation, FundedActionPath, FundedActionRoute, FundedAttackExecution, FundedAttackObservers,
    FundedStrikeMotion,
};
pub(crate) use agency::AgencyOrder;
pub(crate) use goal_storage::{FundedGoal, FundedGoals, GoalRead};
use indexmap::IndexMap;
pub(crate) use intent_storage::FundedIntents;
pub(crate) use residency::FundedForaging;
pub(crate) use residency::FundedStatus;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::borrow::Cow;
use std::collections::BTreeMap;

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Point {
    pub x: f64,
    pub y: f64,
    pub z: f64,
}
/// Matches the current domain's Position = WorldPoint contract.
pub type Position = Point;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SurfacePoint {
    pub x: f64,
    pub y: f64,
    pub z: f64,
    pub surface_id: String,
}
impl SurfacePoint {
    pub fn point(&self) -> Point {
        Point {
            x: self.x,
            y: self.y,
            z: self.z,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct BodyProfile {
    pub id: String,
    pub radius: f64,
    pub height: f64,
    pub eye_height: f64,
    pub ear_height: f64,
    pub interaction_height: f64,
    pub max_slope: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Bounds {
    pub min: Point,
    pub max: Point,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Named {
    pub name: crate::text::JsText,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub name_form: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub indefinite_article: Option<String>,
}

/// The actor's most recent deliberate private inspection. A page is useful
/// only while its current contents and access match the captured scope.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct InventoryInspection {
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    pub revision: u64,
    pub scope: crate::text::JsText,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub container_id: Option<String>,
    pub container_name: Named,
    pub after: String,
    pub more: bool,
    pub item_ids: Vec<String>,
    pub item_names: Vec<Named>,
    pub evidence_ids: Vec<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "mode", rename_all = "lowercase", deny_unknown_fields)]
pub enum Placement {
    World {
        position: Point,
        #[serde(
            rename = "supportSurfaceId",
            deserialize_with = "crate::values::deserialize_nullable"
        )]
        support_surface_id: Option<String>,
        #[serde(deserialize_with = "deserialize_safe_integer")]
        revision: u64,
        #[serde(
            rename = "motionContinuityRevision",
            default,
            deserialize_with = "crate::values::deserialize_present_safe_integer",
            skip_serializing_if = "Option::is_none"
        )]
        motion_continuity_revision: Option<u64>,
    },
    Contained {
        #[serde(rename = "parentEntityId")]
        parent_entity_id: String,
        #[serde(deserialize_with = "deserialize_safe_integer")]
        revision: u64,
    },
    Attached {
        #[serde(rename = "parentEntityId")]
        parent_entity_id: String,
        #[serde(rename = "portId")]
        port_id: String,
        #[serde(deserialize_with = "deserialize_safe_integer")]
        revision: u64,
        #[serde(
            default,
            deserialize_with = "deserialize_present_option",
            skip_serializing_if = "Option::is_none"
        )]
        slot: Option<String>,
        #[serde(
            default,
            deserialize_with = "deserialize_present_option",
            skip_serializing_if = "Option::is_none"
        )]
        local: Option<Point>,
    },
}

/// Unconverted input has no live execution/formatting API. Its presence is an
/// installation obligation, not permission to keep opaque writable gameplay.
#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(transparent)]
pub struct UnconvertedField(pub(crate) Value);
impl UnconvertedField {
    pub fn is_null(&self) -> bool {
        self.0.is_null()
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct NativeInterval {
    pub remaining_seconds: f64,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub ends_at: Option<f64>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct WorldHeader {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub schema_version: u64,
    pub id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub seed: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub sequence: u64,
    pub sim_time: f64,
    pub paused: bool,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub native_interval: Option<NativeInterval>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SoftFootprint {
    pub width: f64,
    pub length: f64,
    pub height: f64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum LocalPoseKind {
    Duck,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum LocalPosePhase {
    Holding,
    RestoreBlocked,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LocalPose {
    pub kind: LocalPoseKind,
    pub profile: DefinitionPin,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub physical_life: u64,
    pub started_at: f64,
    pub restore_at: f64,
    pub phase: LocalPosePhase,
    /// Exact installed response meaning is resolved at commitment and install.
    /// This derived dimension is never a separate writable or saved body shape.
    #[serde(skip)]
    pub(crate) contracted_height: f64,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct EntitySpatial {
    pub body: BodyProfile,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub inactive_body: Option<BodyProfile>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub soft_footprint: Option<SoftFootprint>,
    pub heading: f64,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub local_pose: Option<LocalPose>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub local_avoidance_ready_at: Option<f64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) flight: Option<crate::flight::FlightProgress>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub fall_velocity: Option<f64>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct EquipmentPort {
    pub id: String,
    pub label: String,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub icon: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct BodyConditions {
    pub wetness: f64,
    pub burning: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Susceptibility {
    pub injury: f64,
    pub wetness: f64,
    pub burning: f64,
    pub healing: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Yield {
    pub definition_id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub quantity: u64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LivingBody {
    pub equipment_ports: Vec<EquipmentPort>,
    pub plan: String,
    pub max_health: f64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub revision: u64,
    pub conditions: BodyConditions,
    pub susceptibility: Susceptibility,
    pub harvest_yield: Vec<Yield>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Capabilities {
    pub cognition: bool,
    pub memory: bool,
    pub inner_world: bool,
    pub speech: bool,
    pub language: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CharacterTrait {
    pub id: String,
    pub name: crate::text::JsText,
    pub description: crate::text::JsText,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct IndividualRecognition {
    pub attribute_id: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConditionEpisode {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub version: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub severity: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub notified: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub revision: u64,
    pub pending: bool,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub next_review_at: Option<f64>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Participation {
    pub phase: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub revision: u64,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub exit_attempt_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub return_anchor: Option<SurfacePoint>,
}

/// A person's own interpretation and ordering of their aim.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GoalDetails {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub importance: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub reason: Option<crate::text::JsText>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub conditions: Option<crate::text::JsText>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub progress: Option<crate::text::JsText>,
}

impl GoalDetails {
    pub(crate) fn valid(&self) -> bool {
        self.importance.is_none_or(|importance| (0.0..=10.0).contains(&importance))
            && [&self.reason, &self.conditions, &self.progress].into_iter().flatten()
                .all(|text| !text.trim_is_empty() && text.units_len() <= 500)
    }
}



#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Goal {
    pub id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub revision: u64,
    pub objective: crate::text::JsText,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub details: Option<GoalDetails>,
    pub status: String,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub parent_id: Option<String>,
    pub author: String,
    pub source_id: String,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub completion: Option<String>,
    /// Absolute game time for a personally chosen reconsideration. The
    /// scheduler checks it without advancing or completing the goal.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub review_at: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub review_every_seconds: Option<f64>,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub review_while_paused: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) timing: Option<crate::plans::review_timing::AdoptedTiming>,
    #[serde(default, deserialize_with = "crate::values::deserialize_present_option", skip_serializing_if = "Option::is_none")]
    pub(crate) deferred_review: Option<crate::plans::review_timing::DeferredReview>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) observed_cue: Option<crate::plans::ObservedGoalCue>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub(crate) support: Vec<GoalSupport>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct GoalSupport {
    pub source: crate::experience::PersonalSourceRef,
    pub parts: u8,
}
crate::host::retained_size::heap_record!(GoalSupport { source });

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ResolvedSemanticCause {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub interval: u64,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub purpose: Option<String>,
    pub qualitative_revision: String,
    pub severity: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SemanticContinuation {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub interval: u64,
    pub discovery: String,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub reservation: Option<String>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub occupied_purpose: Option<String>,
    pub resolved: IndexMap<String, ResolvedSemanticCause>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RememberedPlace {
    pub subject_id: String,
    pub label: crate::text::JsText,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub episode: Option<String>,
    pub point: SurfacePoint,
    pub at: f64,
}

#[derive(Debug, PartialEq)]
pub struct ActorAgency {
    pub semantic: Option<SemanticContinuation>,
    pub last_result_evidence: Option<crate::activity::ResultEvidence>,
    pub revision: u64,
    pub goals: Vec<Goal>,
    pub(crate) plan: Option<crate::plans::ActorPlan>,
    pub(crate) suspended: Option<Option<crate::plans::ActorPlan>>,
    pub(crate) history: Vec<crate::plans::PlanStep>,
    pub attempts: Vec<crate::plans::PendingIntent>,
    pub places: Option<Vec<RememberedPlace>>,
    pub(crate) order: AgencyOrder,
}
impl ActorAgency {
    /// An explicit saved null clears paused work but retains its field presence.
    pub(crate) fn suspended_plan(&self) -> Option<&crate::plans::ActorPlan> {
        self.suspended.as_ref().and_then(Option::as_ref)
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct NavigationRequest {
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub avoid_exposure: bool,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub wait: Option<String>,
    pub from: SurfacePoint,
    pub destinations: Vec<SurfacePoint>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub remaining: Vec<SurfacePoint>,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub incomplete: bool,
    /// Permitted scene used to select these feet, including exact destinations.
    /// Observation storage is shared and funded by its owner. Rebuild after load.
    #[serde(skip)]
    pub routing: Option<crate::geometry::RoutingScope>,
    /// A sampled animal refuge can constrain detour length independently of time.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub max_metres: Option<f64>,
    /// A pre-gate refresh hands resampling back to the action at zero elapsed time.
    #[serde(skip)]
    pub refresh: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub approach: Option<Box<ApproachInput>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub outside_bounds: Option<Bounds>,
    pub body: BodyProfile,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub geometry_revision: u64,
}

impl NavigationRequest {
    /// A character route depends on the permitted scene separately from the
    /// physical revision stamped on the provider question.
    pub(crate) fn same_route(&self, other: &Self) -> bool {
        self.avoid_exposure == other.avoid_exposure && self.wait == other.wait && self.from == other.from && self.body == other.body
            && self.refresh == other.refresh && self.max_metres == other.max_metres
            && self.routing == other.routing && self.approach == other.approach && self.incomplete == other.incomplete
            && self.remaining == other.remaining && self.destinations == other.destinations && self.outside_bounds == other.outside_bounds
    }

    /// Search both bounded pages together, preserving source order and contact identity.
    pub fn goals(&self) -> impl Iterator<Item = &SurfacePoint> {
        self.destinations.iter().chain(&self.remaining)
    }

    pub fn goal(&self, index: usize) -> Option<&SurfacePoint> {
        if index < self.destinations.len() {
            self.destinations.get(index)
        } else {
            self.remaining.get(index - self.destinations.len())
        }
    }

    /// The geometry provider's bounded set of alternative route endpoints.
    pub const MAX_DESTINATIONS: usize = 12;
    pub const MAX_CHOICES: usize = 2 * Self::MAX_DESTINATIONS;
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct NavigationPending {
    pub request: NavigationRequest,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub failure: Option<String>,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Action {
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) monitor: Option<Box<crate::plans::visual_monitor::MonitorWork>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub feeding: Option<Box<crate::native_response::ResourceFeeding>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub gathering: Option<Box<crate::gathering::GatheringBinding>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) attack_observers: Option<crate::reception::combat_observation::AttackObservers>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) evasion: Option<crate::movement::evasion::Evasion>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub ranged: Option<crate::projectile::RangedAim>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) attack_execution: Option<Box<crate::attack_execution::AttackExecutionState>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub competence_pin: Option<DefinitionPin>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub ranged_policy_pin: Option<DefinitionPin>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub coaching_episode_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) assembly_phase: Option<Box<crate::assembly::construction::BoundaryWork>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub assembly_exit_pending: Option<UnconvertedField>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub gate_work: Option<Box<crate::assembly::gate::GateWork>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) work_approach: Option<Box<WorkApproach>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub boundary_impact: Option<Box<crate::assembly::impact::ImpactWork>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub hearth_work: Option<Box<crate::hearth::Binding>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) scenery_work: Option<Box<crate::scenery::Binding>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) assembly_work: Option<Box<crate::assembly::build::Work>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub assembly_corner: Option<UnconvertedField>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub construction_grant: Option<Box<crate::construction_gather::MaterialGrantFence>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub material_permission: Option<Box<crate::construction_gather::MaterialPermissionBinding>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) material_origin_ids: Option<Vec<String>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub material_contribution_ids: Option<UnconvertedField>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub requires_lethal_review: Option<bool>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub lethal_permission: Option<Box<crate::contact::StrikePermission>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub scar_id: Option<String>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    pub(crate) injury_treatment: Option<Box<crate::contact::regional::Treatment>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub recipe_pin: Option<DefinitionPin>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) manufacture_tools: Option<Vec<crate::manufacturing::ToolBinding>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub food_preparation: Option<Box<crate::food_preparation::Binding>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub fishing: Option<Box<crate::casts::Binding>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) strike_phase: Option<crate::contact::StrikePhase>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) strike_heading: Option<f64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) strike_motion: Option<Box<crate::contact::StrikeMotion>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) strike_outcome: Option<crate::contact::StrikeOutcome>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) guard: Option<Box<crate::contact::guard::Guard>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) follow: Option<crate::movement::follow::FollowState>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub transferred: Option<UnconvertedField>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub quantity: Option<u64>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub expected_claim_revision: Option<u64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub recipe_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub item_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub weapon_item_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) contact_weapon_digest: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub ammo_item_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub heat_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub fire_operation: Option<crate::fire_care::FireOperation>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub fire_guard: Option<UnconvertedField>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub native_locomotion: Option<crate::native_response::NativeLocomotion>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub target_life: Option<u64>,
    pub id: String,
    #[serde(rename = "type")]
    pub kind: String,
    pub stage: String,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub target_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub destination: Option<RecordedSurfacePoint>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) approach: Option<Box<ApproachGoal>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) approach_site: Option<Box<approach::ApproachSite>>,
    pub path: Vec<SurfacePoint>,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub avoid_exposure: bool,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub route_choice: Option<RouteChoice>,
    /// Coalesce relevant changes until the action has a settled foot.
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    pub(crate) review_route: Option<RouteReview>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    pub(crate) route_concern: Option<RouteConcern>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub route_revision: Option<u64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub motion_sample_remaining_metres: Option<f64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) ground_wait: Option<Box<GroundWait>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub navigation: Option<NavigationPending>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub replans: Option<u64>,
    pub remaining_seconds: f64,
    pub total_seconds: f64,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub attribute_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub definition_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub definition_version: Option<u64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub resource_definition: Option<DefinitionPin>,
    pub consumed: Vec<Yield>,
}

/// Elapsed fraction of an admitted action phase. An instantaneous phase is
/// complete for display even if its effects have yet to be applied.
pub fn action_phase_progress(total_seconds: f64, remaining_seconds: f64) -> f64 {
    if total_seconds == 0.0 {
        1.0
    } else {
        (1.0 - remaining_seconds / total_seconds).clamp(0.0, 1.0)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) enum RouteConcern {
    Requested,
    Appointment,
}

/// Only a change outside the corridor can leave the prior walk usable.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) enum RouteReview {
    Shortcut,
    Replan,
}

/// A pending travel decision holds at the end of the authorized prefix.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RouteChoice {
    pub quickest: crate::geometry::travel::TravelCost,
    pub alternative: Option<crate::geometry::travel::TravelCost>,
    pub selected: Option<bool>,
    pub incomplete: bool,
    pub review_at: Option<f64>,
}

impl Action {
    /// The finite native actions with a working clock and occurrence owner.
    /// Stationary phases never become ground movement just to pass this check.
    pub(crate) fn supported_native_action(&self) -> bool {
        self.has_ground_motion()
            || self.is_natural_contact()
            || self.is_manufacturing()
            || self.is_guard()
            || self.is_coaching()
            || self.is_visual_monitor()
            || self.is_treating_injury()
            || self.kind == "status-effect"
    }

    pub(crate) fn has_ground_motion(&self) -> bool {
        self.kind == "move"
            || self.is_evading()
            || (self.kind == "feed" && self.feeding.is_some())
            || self.is_gathering()
            || self.is_harvesting()
            || self.is_casting()
            || self.is_cooking()
            || self.is_picking_up()
            || self.is_tending_fire()
            || self.is_treating_scar()
            || self.is_projectile_action()
            || self.is_following()
            || self.is_placing_hearth()
            || self.is_placing_assembly()
            || self.uses_work_stance()
    }

    /// Only an ordinary approaching move may retain a private motion sample
    /// across a shared interval. Other approaches run on shared bounds.
    pub(crate) fn keeps_motion_sample(&self) -> bool {
        self.kind == "move" && self.stage == "approaching" && self.approach.is_none()
    }

    /// These approaches check a live target or an activity-specific endpoint
    /// instead of requiring a Move destination at the end of the route.
    pub(crate) fn uses_target_approach_path(&self) -> bool {
        self.feeding.is_some()
            || self.is_gathering()
            || self.is_harvesting()
            || self.is_picking_up()
            || self.is_tending_fire()
            || self.is_cooking()
            || self.is_projectile_action()
    }

    pub(crate) fn owns_ground_route(&self) -> bool {
        self.has_ground_motion() || self.strike_motion.is_some() || self.awaiting_moving_contact()
    }

    pub(crate) fn awaiting_moving_contact(&self) -> bool {
        self.is_natural_contact() && self.stage == "approaching"
    }

    /// Ordinary approach owns and may replan its admitted walking route
    /// before the windup starts. Automatic moving windups have their own motion.
    pub(crate) fn has_contact_approach(&self) -> bool {
        self.awaiting_moving_contact() && self.replans.is_some()
    }

    pub(crate) fn is_evading(&self) -> bool {
        self.kind == "evade" && self.stage == "approaching" && self.evasion.is_some()
    }

    pub(crate) fn evading(
        id: String,
        destination: RecordedSurfacePoint,
        evasion: crate::movement::evasion::Evasion,
        seconds: f64,
    ) -> Self {
        let mut action = Self::native_action(id, "evade", "approaching");
        action.path = vec![destination.physical().clone()];
        action.destination = Some(destination);
        action.evasion = Some(evasion);
        action.total_seconds = seconds;
        action.remaining_seconds = seconds;
        action
    }

    pub(crate) fn is_following(&self) -> bool {
        self.kind == "follow"
            && self.follow.is_some()
            && self.target_id.is_some()
            && self.target_life.is_some()
    }

    pub(crate) fn is_harvesting(&self)->bool {self.kind=="harvest" && self.target_id.is_some()}
    pub(crate) fn harvest(id:String,target:String,seconds:f64)->Self {
        let mut action=Self::native_action(id,"harvest","working");
        action.target_id=Some(target);action.total_seconds=seconds;action.remaining_seconds=seconds;action
    }
    pub(crate) fn is_gathering(&self) -> bool {
        self.kind == "gather" && self.gathering.is_some()
    }

    pub(crate) fn is_manufacturing(&self) -> bool {
        self.kind == "craft" && self.recipe_id.is_some() && self.recipe_pin.is_some()
    }

    pub(crate) fn is_cooking(&self) -> bool {
        self.kind == "cook" && self.food_preparation.is_some()
    }

    pub(crate) fn is_structural_impact(&self) -> bool {
        self.kind == "impact-boundary" && self.boundary_impact.is_some() && self.has_work_stance()
    }

    pub(crate) fn impact_boundary(
        id: String, stance: Option<SurfacePoint>, work: crate::assembly::impact::ImpactWork, seconds: f64,
    ) -> Self {
        let mut action = Self::native_action(id, "impact-boundary", "approaching");
        action.target_id = Some(work.intent.assembly_id.clone());
        action.item_id = Some(work.intent.tool_id.clone());
        action.destination = stance.map(Into::into);
        action.boundary_impact = Some(Box::new(work));
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action
    }

    pub(crate) fn is_operating_gate(&self) -> bool {
        self.kind == "operate-gate" && self.gate_work.is_some() && self.has_work_stance()
    }

    pub(crate) fn operate_gate(
        id: String, stance: Option<SurfacePoint>, work: crate::assembly::gate::GateWork, seconds: f64,
    ) -> Self {
        let mut action = Self::native_action(id, "operate-gate", "approaching");
        action.destination = stance.map(Into::into);
        action.gate_work = Some(Box::new(work));
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action
    }

    pub(crate) fn is_constructing(&self) -> bool {
        self.kind == "assemble" && self.assembly_phase.is_some() && self.has_work_stance()
    }

    pub(crate) fn construct(
        id: String, stance: Option<SurfacePoint>, work: crate::assembly::construction::BoundaryWork, seconds: f64,
    ) -> Self {
        let mut action = Self::native_action(id, "assemble", "approaching");
        action.target_id = work.plan.root().map(str::to_owned);
        action.destination = stance.map(Into::into);
        action.assembly_phase = Some(Box::new(work));
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action
    }

    pub(crate) fn is_placing_hearth(&self) -> bool {
        self.kind == "place-hearth" && self.hearth_work.is_some()
    }

    pub(crate) fn is_working_scenery(&self) -> bool {
        self.kind == "work-scenery" && self.scenery_work.is_some() && self.has_work_stance()
    }

    pub(crate) fn work_scenery(
        id: String, stance: Option<SurfacePoint>, binding: crate::scenery::Binding, seconds: f64,
    ) -> Self {
        let mut action = Self::native_action(id, "work-scenery", "approaching");
        action.destination = stance.map(Into::into);
        action.scenery_work = Some(Box::new(binding));
        action.total_seconds = seconds;
        action.remaining_seconds = seconds;
        action
    }

    pub(crate) fn is_placing_assembly(&self) -> bool {
        self.kind == "place-assembly" && self.assembly_work.is_some() && self.construction_grant.is_some()
    }

    pub(crate) fn place_assembly(
        id: String, work: crate::assembly::build::Work,
        grant: crate::construction_gather::MaterialGrantFence, seconds: f64,
    ) -> Self {
        let mut action = Self::native_action(id, "place-assembly", "working");
        action.assembly_work = Some(Box::new(work));
        action.construction_grant = Some(Box::new(grant));
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action
    }

    pub(crate) fn place_hearth(
        id: String, destination: SurfacePoint, binding: crate::hearth::Binding,
        grant: Option<crate::construction_gather::MaterialGrantFence>, seconds: f64,
    ) -> Self {
        let mut action = Self::native_action(id, "place-hearth", "approaching");
        action.destination = Some(destination.into());
        action.hearth_work = Some(Box::new(binding));
        action.construction_grant = grant.map(Box::new);
        action.total_seconds = seconds;
        action.remaining_seconds = seconds;
        action
    }

    pub(crate) fn is_tending_fire(&self) -> bool {
        self.kind == "tend-fire" && self.fire_operation.is_some() && self.target_id.is_some()
    }

    pub(crate) fn is_coaching(&self)->bool {
        self.kind=="coaching" && self.stage=="working" && self.target_id.is_some() && self.coaching_episode_id.is_some() && self.competence_pin.is_some()
    }
    pub(crate) fn coaching(id:String,target:String,episode:String,pin:DefinitionPin,seconds:f64)->Self{
        let mut action=Self::native_action(id,"coaching","working");
        action.target_id=Some(target);action.coaching_episode_id=Some(episode);action.competence_pin=Some(pin);
        action.remaining_seconds=seconds;action.total_seconds=seconds;action
    }
    pub(crate) fn is_practice_shot(&self) -> bool {
        self.kind == "practice-shot"
            && self.ranged.is_some()
            && self.competence_pin.is_some()
            && self.target_id.is_some()
            && self.weapon_item_id.is_some()
            && self.ammo_item_id.is_some()
    }

    pub(crate) fn is_ranged_attack(&self) -> bool {
        matches!(self.kind.as_str(), "aim" | "shoot-once" | "hunt")
            && self.ranged.is_some()
            && self.ranged_policy_pin.is_some()
            && self.weapon_item_id.is_some()
            && self.ammo_item_id.is_some()
    }

    pub(crate) fn holds_ready_aim(&self) -> bool {
        self.is_ranged_attack()
            && self.ranged.as_ref().is_some_and(|aim| aim.manual && aim.ready)
    }

    pub(crate) fn is_projectile_action(&self) -> bool {
        self.is_practice_shot() || self.is_ranged_attack()
    }

    pub(crate) fn ranged_attack(
        id: String, mode: crate::projectile::RuntimeRangedMode, aim: crate::projectile::RangedAim,
        weapon: String, ammunition: String, policy: DefinitionPin, seconds: f64,
    ) -> Self {
        let mut action = Self::native_action(id, mode.kind(), "working");
        action.target_id = aim.aim_target.as_ref().map(|body| body.id.clone());
        action.target_life = aim.aim_target.as_ref().map(|body| body.life);
        action.ranged = Some(aim);
        action.ranged_policy_pin = Some(policy);
        action.weapon_item_id = Some(weapon);
        action.ammo_item_id = Some(ammunition);
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action
    }

    pub(crate) fn guarding(id: String, item: String, guard: crate::contact::guard::Guard, seconds: f64) -> Self {
        let mut action = Self::native_action(id, "guard", "working");
        action.item_id = Some(item);
        action.guard = Some(Box::new(guard));
        action.total_seconds = seconds;
        action.remaining_seconds = seconds;
        action
    }

    pub(crate) fn is_guard(&self) -> bool {
        self.kind == "guard" && self.stage == "working" && self.guard.is_some() && self.item_id.is_some()
    }

    pub(crate) fn practice_shot(
        id: String,
        aim: crate::projectile::RangedAim,
        target: String,
        weapon: String,
        ammunition: String,
        competence: DefinitionPin,
        seconds: f64,
    ) -> Self {
        let mut action = Self::native_action(id, "practice-shot", "working");
        action.ranged = Some(aim);
        action.target_id = Some(target);
        action.weapon_item_id = Some(weapon);
        action.ammo_item_id = Some(ammunition);
        action.competence_pin = Some(competence);
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action
    }

    pub(crate) fn is_treating_scar(&self) -> bool {
        self.kind == "treat-scar"
            && self.stage == "working"
            && self.target_id.is_some()
            && self.scar_id.is_some()
    }

    pub(crate) fn treat_scar(id: String, rest: String, scar: String, seconds: f64) -> Self {
        let mut action = Self::native_action(id, "treat-scar", "working");
        action.target_id = Some(rest);
        action.scar_id = Some(scar);
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action
    }

    pub(crate) fn treat_injury(id: String, binding: crate::contact::regional::Treatment, seconds: f64) -> Self {
        let mut action = Self::native_action(id, "treat-injury", "working");
        action.injury_treatment = Some(Box::new(binding));
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action
    }

    pub(crate) fn is_treating_injury(&self) -> bool {
        self.kind == "treat-injury" && self.stage == "working" && self.injury_treatment.is_some()
    }

    pub(crate) fn is_picking_up(&self) -> bool {
        self.kind == "pickup"
            && self.target_id.is_some()
            && (self.item_id.is_some() || self.quantity.is_none())
    }

    pub(crate) fn is_casting(&self) -> bool {
        self.kind == "fish" && self.fishing.is_some()
    }

    pub(crate) fn is_natural_contact(&self) -> bool {
        self.kind == "strike" && self.strike_phase.is_some()
    }

    pub(crate) fn has_unconverted_fields(&self) -> bool {
        (self.feeding.is_some() != (self.kind == "feed"))
            || (!self.is_natural_contact()
                && (self.strike_phase.is_some() || self.strike_outcome.is_some()
                    || self.strike_heading.is_some()))
            || self.gathering.is_some() != (self.kind == "gather")
            // An observed aim uses the same original occurrence custody as
            // contact windup. Only a directed ranged action can have this cue.
            || (self.attack_observers.is_some()
                && !self.is_natural_contact()
                && !(self.is_ranged_attack()
                    && self.target_id.is_some()
                    && self.target_life.is_some()))
            || ((self.evasion.is_some() || self.kind == "evade") && !self.is_evading())
            || (matches!(self.kind.as_str(), "practice-shot" | "aim" | "shoot-once" | "hunt")
                || self.ranged.is_some() || self.competence_pin.is_some() && !self.is_coaching() || self.ranged_policy_pin.is_some()
                || self.ammo_item_id.is_some())
                && !self.is_projectile_action()
            || (self.weapon_item_id.is_some() && !self.is_projectile_action()
                && !self.is_natural_contact())
            || (self.contact_weapon_digest.is_some()
                != (self.weapon_item_id.is_some() && self.is_natural_contact()))
            || self.attack_execution.is_some() && !(self.kind == "aim" || self.is_natural_contact())
            || (self.coaching_episode_id.is_some() || self.kind=="coaching") && !self.is_coaching()
            || (self.assembly_phase.is_some() || self.kind == "assemble") && !self.is_constructing()
            || self.work_approach.is_some()
                && (!self.uses_work_stance()
                    || !self.valid_approach_shape())
            || self.assembly_exit_pending.is_some()
            || (self.gate_work.is_some() || self.kind == "operate-gate") && !self.is_operating_gate()
            || (self.boundary_impact.is_some() || self.kind == "impact-boundary") && !self.is_structural_impact()
            || self.hearth_work.is_some() != self.is_placing_hearth()
            || (self.scenery_work.is_some() || self.kind == "work-scenery") && !self.is_working_scenery()
            || (self.construction_grant.is_some() && !self.is_placing_hearth() && !self.is_placing_assembly())
            || ((self.kind == "place-hearth") != self.is_placing_hearth())
            || self.assembly_work.is_some() != self.is_placing_assembly()
            || ((self.kind == "place-assembly") != self.is_placing_assembly())
            || self.assembly_corner.is_some()
            || (self.material_permission.is_some() && !self.is_gathering())
            || self.expected_claim_revision.is_some_and(|revision| {
                revision == 0 || !self.is_picking_up() || self.item_id.is_none()
            })
            || self.material_origin_ids.is_some()
            || self.material_contribution_ids.is_some()
            || (!self.is_natural_contact() && !self.is_ranged_attack()
                && (self.requires_lethal_review.is_some() || self.lethal_permission.is_some()))
            || (self.kind == "treat-scar" || self.scar_id.is_some()) && !self.is_treating_scar()
            || (self.kind == "treat-injury" || self.injury_treatment.is_some()) && !self.is_treating_injury()
            || self.recipe_pin.is_some() != self.is_manufacturing()
            || self.manufacture_tools.is_some() != self.is_manufacturing()
            || self
                .manufacture_tools
                .as_ref()
                .is_some_and(|tools| tools.len() > 1)
            || self.food_preparation.is_some() != (self.kind == "cook")
            || self.fishing.is_some() != (self.kind == "fish")
            || ((self.kind == "guard" || self.guard.is_some()) && !self.is_guard())
            || self.follow.is_some() != (self.kind == "follow")
            || self.transferred.is_some()
            || self.quantity.is_some_and(|n| n == 0 || !self.is_picking_up())
            || self.recipe_id.is_some() != self.is_manufacturing()
            || (self.item_id.is_some()
                && !(self.is_gathering()
                    || self.is_casting()
                    || self.is_picking_up()
                    || self.is_tending_fire()
                    || self.is_guard()
                    || self.is_structural_impact()))
            || self.heat_id.is_some() != self.is_cooking()
            || self.fire_operation.is_some() != self.is_tending_fire()
            || self.fire_guard.is_some()
    }
    // Same minimal owned record as kernel.ts's temporary action. Installation
    // never calls this constructor to fill missing fields in an imported action.
    fn native_action(id: String, kind: &str, stage: &str) -> Self {
        Self {
            monitor: None,
            feeding: None,
            gathering: None,
            attack_observers: None,
            evasion: None,
            ranged: None,
            attack_execution: None,
            competence_pin: None,
            ranged_policy_pin: None,
            coaching_episode_id: None,
            assembly_phase: None,
            assembly_exit_pending: None,
            gate_work: None,
            work_approach: None,
            boundary_impact: None,
            hearth_work: None,
            scenery_work: None,
            assembly_work: None,
            assembly_corner: None,
            construction_grant: None,
            material_permission: None,
            material_origin_ids: None,
            material_contribution_ids: None,
            requires_lethal_review: None,
            lethal_permission: None,
            scar_id: None,
            injury_treatment: None,
            recipe_pin: None,
            manufacture_tools: None,
            food_preparation: None,
            fishing: None,
            strike_phase: None,
            strike_heading: None,
            strike_motion: None,
            strike_outcome: None,
            guard: None,
            follow: None,
            transferred: None,
            quantity: None,
            expected_claim_revision: None,
            recipe_id: None,
            item_id: None,
            weapon_item_id: None,
            contact_weapon_digest: None,
            ammo_item_id: None,
            heat_id: None,
            fire_operation: None,
            fire_guard: None,
            native_locomotion: None,
            target_life: None,
            id: id,
            kind: kind.to_owned(),
            stage: stage.to_owned(),
            target_id: None,
            destination: None,
            approach: None,
            approach_site: None,
            path: Vec::new(),
            avoid_exposure: false,
            route_choice: None,
            review_route: None,
            route_concern: None,
            route_revision: None,
            motion_sample_remaining_metres: None,
            ground_wait: None,
            navigation: None,
            replans: None,
            remaining_seconds: 0.0,
            total_seconds: 0.0,
            attribute_id: None,
            definition_id: None,
            definition_version: None,
            resource_definition: None,
            consumed: Vec::new(),
        }
    }
    pub(crate) fn is_visual_monitor(&self) -> bool {
        self.kind == "monitor" && self.monitor.is_some()
    }
    pub(crate) fn visual_monitor(
        terms: crate::plans::visual_monitor::MonitorWork,
        seconds: f64,
    ) -> Self {
        let mut action = Self::native_action(String::new(), "monitor", "working");
        action.monitor = Some(Box::new(terms));
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action
    }
    pub(crate) fn status_effect(episode: String, definition_id: String) -> Self {
        let mut action = Self::native_action(episode, "status-effect", "working");
        action.definition_id = Some(definition_id);
        action
    }
    pub(crate) fn contact(
        id: String,
        target_id: String,
        target_life: u64,
        definition: crate::contact::ContactRead<'_>,
    ) -> Self {
        let mut action = Self::native_action(id, "strike", "working");
        action.target_id = Some(target_id);
        action.target_life = Some(target_life);
        action.definition_id = Some(definition.id.into());
        action.definition_version = Some(definition.version);
        action.remaining_seconds = definition.work_seconds;
        action.total_seconds = definition.work_seconds;
        action.strike_phase = Some(crate::contact::StrikePhase::Windup);
        if let crate::contact::ContactKind::Equipped { item_id, definition } = definition.kind {
            action.weapon_item_id = Some(item_id.into());
            action.contact_weapon_digest = Some(definition.pin.digest.clone());
        }
        action
    }
    pub(crate) fn resource_feed(
        id: String,
        target_id: String,
        seconds: f64,
        feeding: crate::native_response::ResourceFeeding,
    ) -> Self {
        let mut action = Self::native_action(id, "feed", "working");
        action.target_id = Some(target_id);
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action.feeding = Some(Box::new(feeding));
        action
    }

    pub(crate) fn craft(
        id: String,
        recipe: DefinitionPin,
        seconds: f64,
        tool: Option<crate::manufacturing::ToolBinding>,
    ) -> Self {
        let mut action = Self::native_action(id, "craft", "working");
        action.recipe_id = Some(recipe.id.clone());
        action.recipe_pin = Some(recipe);
        action.manufacture_tools = Some(tool.into_iter().collect());
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action
    }

    pub(crate) fn tend_fire(id: String, fire: String, operation: crate::fire_care::FireOperation, item: Option<String>, seconds: f64) -> Self {
        let mut action = Self::native_action(id, "tend-fire", "working");
        action.target_id = Some(fire);
        action.fire_operation = Some(operation);
        action.item_id = item;
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action
    }

    pub(crate) fn pickup(
        id: String,
        pile: String,
        item: Option<String>,
        quantity: Option<u64>,
        expected_claim_revision: Option<u64>,
        seconds: f64,
    ) -> Self {
        let mut action = Self::native_action(id, "pickup", "working");
        action.target_id = Some(pile);
        action.item_id = item;
        action.quantity = quantity;
        action.expected_claim_revision = expected_claim_revision;
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action
    }

    pub(crate) fn cook(
        id: String,
        heat_id: String,
        seconds: f64,
        binding: crate::food_preparation::Binding,
    ) -> Self {
        let mut action = Self::native_action(id, "cook", "working");
        action.heat_id = Some(heat_id);
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action.food_preparation = Some(Box::new(binding));
        action
    }

    pub(crate) fn gather(
        id: String,
        target_id: String,
        item_id: Option<String>,
        seconds: f64,
        binding: crate::gathering::GatheringBinding,
    ) -> Self {
        let mut action = Self::native_action(id, "gather", "working");
        action.target_id = Some(target_id);
        action.item_id = item_id;
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action.gathering = Some(Box::new(binding));
        action
    }
    pub(crate) fn fish(
        id: String,
        target: String,
        tool: String,
        stance: SurfacePoint,
        seconds: f64,
        binding: crate::casts::Binding,
    ) -> Self {
        let mut action = Self::native_action(id, "fish", "working");
        action.target_id = Some(target);
        action.item_id = Some(tool);
        action.destination = Some(stance.into());
        action.remaining_seconds = seconds;
        action.total_seconds = seconds;
        action.fishing = Some(Box::new(binding));
        action
    }
    pub(crate) fn following(
        id: String,
        target: String,
        life: u64,
        follow: crate::movement::follow::FollowState,
    ) -> Self {
        let mut action = Self::native_action(id, "follow", "working");
        action.target_id = Some(target);
        action.target_life = Some(life);
        action.follow = Some(follow);
        action
    }

    pub(crate) fn movement(
        id: String,
        destination: RecordedSurfacePoint,
        path: Vec<SurfacePoint>,
        approaching: bool,
        navigation: Option<NavigationPending>,
        native_locomotion: Option<crate::native_response::NativeLocomotion>,
    ) -> Self {
        let mut action = Self::native_action(
            id,
            "move",
            if approaching {
                "approaching"
            } else {
                "working"
            },
        );
        action.destination = Some(destination);
        action.path = path;
        action.navigation = navigation;
        action.native_locomotion = native_locomotion;
        action
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ReleaseSupport {
    pub occurrence_id: String,
    pub event_id: String,
}
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CoachingSupport {
    pub event_id: String,
    pub observation_event_id: String,
    pub observed: ReleaseSupport,
    pub coach_id: String,
    pub coach_evidence_id: String,
    pub learner_evidence_id: String,
}
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PracticeProgress {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub starting: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub revision: u64,
    pub releases: Vec<ReleaseSupport>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub coaching: Option<CoachingSupport>,
}

/// One accepted offensive occurrence for this actor's own control view.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AttackModeNotice {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub notice_sequence: u64,
    pub occurrence_id: String,
    pub occurred_at: f64,
    pub kind: AttackModeNoticeKind,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum AttackModeNoticeKind {
    OwnOffensiveActionAdmitted,
    PersonallyExperiencedAssault,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ActorState {
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    pub(crate) nourishment: Option<crate::body::NourishmentState>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub(crate) thought_reviews: Vec<crate::plans::thought_reviews::ThoughtReview>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) final_blow_approvals: Option<IndexMap<String, u64>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub attack_mode_notice: Option<AttackModeNotice>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub encounters: Option<Box<crate::combat_encounters::PersonalEncounters>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub practice: Option<IndexMap<String, PracticeProgress>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub coaching_episode_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub natural_strike_ids: Option<Vec<String>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) pending_death: Option<crate::body::PendingDeath>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub inventory_inspection: Option<InventoryInspection>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub attention_capacity: Option<u64>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub physical_life: Option<u64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub scars: Option<IndexMap<String, f64>>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    pub(crate) injuries: Option<crate::contact::regional::Injuries>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub conditions: Option<IndexMap<String, ConditionEpisode>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub combat_ready_at: Option<f64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub evasion_ready_at: Option<f64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub participation: Option<Participation>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub senses: Option<Vec<String>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub contacts: Option<IndexMap<String, crate::reception::ContactEpisode>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub attributes: Option<IndexMap<String, AttributeState>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub traits: Option<Vec<CharacterTrait>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub voice_profile: Option<crate::reception::VoiceFeatures>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub individual_recognition: Option<IndividualRecognition>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub description: Option<crate::text::JsText>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub personality: Option<crate::text::JsText>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub backstory: Option<crate::text::JsText>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub initial_goals: Option<Vec<String>>,
    pub agency: ActorAgency,
    pub controller: String,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub species: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub body: Option<LivingBody>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub capabilities: Option<Capabilities>,
    pub health: f64,
    pub alive: bool,
    pub incapacitated: bool,
    pub born_at: f64,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub birth_time_known: Option<bool>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub action: Option<Action>,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub plan_generation: u64,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Resource {
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub cast: Option<Box<crate::casts::CastSource>>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub revision: Option<u64>,
    pub definition_id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub quantity: u64,
    pub work_seconds: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Remains {
    pub died_at: f64,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub rot_at: Option<f64>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub remove_at: Option<f64>,
    pub phase: String,
    pub source_id: String,
    pub yields: Vec<Yield>,
    pub harvested: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Heat {
    pub fuel_seconds: f64,
    pub lit: bool,
    // The one establishing occurrence for the current uninterrupted condition:
    // fuel added to an empty hearth, or ignition of a currently burning hearth.
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    pub(crate) established_by: Option<Box<crate::activity::ActivityReference>>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Replenisher {
    pub attribute_id: String,
    pub remaining: f64,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub revision: Option<u64>,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PracticeTarget {
    pub attribute_id: String,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Entity {
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub hearth: Option<crate::hearth::PlacedHearth>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub practice_target: Option<PracticeTarget>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) threat: Option<crate::native_controller::territorial::Threat>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub assembly: Option<Box<crate::assembly::Assembly>>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub inventory_revision: Option<u64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) item: Option<ItemLot>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) container: Option<ContainerState>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) declared_owner: Option<DeclaredOwner>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) retirement: Option<ItemRetirement>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub sensory_progress: Option<crate::reception::SensoryProgress>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub icon: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub description: Option<crate::text::JsText>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub status_effects: Option<IndexMap<String, StatusInstance>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub attributes: Option<IndexMap<String, AttributeState>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub mechanism_fields: Option<IndexMap<String, IndexMap<String, f64>>>,
    pub id: String,
    pub name: crate::text::JsText,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub name_form: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub indefinite_article: Option<String>,
    pub kind: String,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub placement: Option<Placement>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub appearance: Option<crate::text::JsText>,
    pub spatial: EntitySpatial,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub actor: Option<ActorState>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub animal: Option<crate::native_response::NativeResponseState>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub replenisher: Option<Replenisher>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub resource: Option<Resource>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub remains: Option<Remains>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub heat: Option<Heat>,
}

impl Entity {
    pub(crate) fn understands_speech(&self) -> bool {
        self.actor
            .as_ref()
            .and_then(|actor| actor.capabilities.as_ref())
            .is_some_and(|capabilities| capabilities.language)
    }

    pub fn has_memory(&self) -> bool {
        self.actor.as_ref().is_some_and(|actor| {
            actor
                .capabilities
                .as_ref()
                .map_or(actor.controller != "native", |capabilities| {
                    capabilities.memory
                })
        })
    }
    pub fn physical_root(&self) -> bool {
        self.retirement.is_none()
            && self
                .actor
                .as_ref()
                .is_none_or(|actor| actor.pending_death.is_none())
            && self
                .remains
                .as_ref()
                .is_none_or(|remains| remains.phase != "removed")
            && matches!(self.placement, Some(Placement::World { .. }))
    }
    /// Worn or held in a slot of its owner's body, not loose in a bag.
    pub(crate) fn is_worn(&self) -> bool {
        matches!(self.placement, Some(Placement::Attached { .. }))
    }
    pub fn world_position(&self) -> Option<Point> {
        match &self.placement {
            Some(Placement::World { position, .. }) => Some(*position),
            _ => None,
        }
    }
    /// Borrow the supporting surface with its accepted point. Read-only
    /// checks can reuse the position without allocating a surface identifier.
    pub(crate) fn world_support(&self) -> Option<(Point, &str)> {
        match &self.placement {
            Some(Placement::World { position, support_surface_id: Some(surface), .. }) => {
                Some((*position, surface))
            }
            _ => None,
        }
    }
    pub fn supported_position(&self) -> Option<SurfacePoint> {
        self.world_support().map(|(position, surface)| SurfacePoint {
            x: position.x,
            y: position.y,
            z: position.z,
            surface_id: surface.to_owned(),
        })
    }
    pub fn physical_life(&self) -> Option<u64> {
        self.actor
            .as_ref()
            .map(|actor| actor.physical_life.unwrap_or(0))
    }
    pub fn stored_attributes(&self) -> Option<&IndexMap<String, AttributeState>> {
        match &self.actor {
            Some(actor) => actor.attributes.as_ref(),
            None => self.attributes.as_ref(),
        }
    }
    pub fn stored_attributes_mut(&mut self) -> Option<&mut IndexMap<String, AttributeState>> {
        match &mut self.actor {
            Some(actor) => actor.attributes.as_mut(),
            None => self.attributes.as_mut(),
        }
    }
    pub(crate) fn ordinary_body_profile(&self) -> &BodyProfile {
        match &self.actor {
            Some(actor) if !actor.alive || actor.incapacitated => self
                .spatial
                .inactive_body
                .as_ref()
                .unwrap_or(&self.spatial.body),
            _ => &self.spatial.body,
        }
    }
    /// Clearance for travel remains the ordinary envelope throughout a duck.
    pub(crate) fn travel_body_profile(&self) -> Cow<'_, BodyProfile> {
        let ordinary = self.ordinary_body_profile();
        match &self.spatial.soft_footprint {
            Some(form) => Cow::Owned(BodyProfile {
                radius: form.width.max(form.length) / 2.0,
                height: form.height,
                eye_height: form.height,
                ear_height: form.height,
                interaction_height: form.height,
                ..ordinary.clone()
            }),
            None => Cow::Borrowed(ordinary),
        }
    }
    pub(crate) fn actual_height(&self) -> f64 {
        self.spatial.local_pose.as_ref().map_or_else(
            || self.spatial.soft_footprint.as_ref()
                .map_or_else(|| self.ordinary_body_profile().height, |shape| shape.height),
            |pose| pose.contracted_height,
        )
    }
    pub(crate) fn actual_extent(&self) -> crate::spatial::Extent {
        crate::spatial::Extent {
            height: self.actual_height(),
            radius: self.spatial.soft_footprint.as_ref().map_or_else(
                || self.ordinary_body_profile().radius,
                |shape| shape.width.max(shape.length) / 2.0,
            ),
        }
    }
    /// Actual occupancy and sensory anchors share the same live response.
    pub fn body_profile(&self) -> Cow<'_, BodyProfile> {
        let ordinary = self.travel_body_profile();
        let Some(pose) = &self.spatial.local_pose else {
            return ordinary;
        };
        let height = pose.contracted_height;
        let ratio = height / ordinary.height;
        Cow::Owned(BodyProfile {
            height,
            eye_height: ordinary.eye_height * ratio,
            ear_height: ordinary.ear_height * ratio,
            interaction_height: ordinary.interaction_height * ratio,
            ..ordinary.into_owned()
        })
    }
    pub(crate) fn is_native_animal(&self) -> bool {
        self.animal.is_some() && self.actor.as_ref().is_some_and(|actor| actor.controller == "native")
    }

    pub fn actively_participates(&self) -> bool {
        self.retirement.is_none()
            && self.actor.as_ref().is_none_or(|actor| {
                actor.pending_death.is_none()
                    && actor
                        .participation
                        .as_ref()
                        .is_none_or(|p| p.phase != "inactive")
            })
            && self
                .remains
                .as_ref()
                .is_none_or(|remains| remains.phase != "removed")
            && matches!(self.placement, Some(Placement::World { .. }))
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct EntityHandle {
    pub slot: usize,
    pub generation: u64,
}
struct EntitySlot {
    generation: u64,
    entity: Option<Entity>,
    order: String,
    action_storage: Option<action_storage::ActionStorage>,
    goal_storage: Option<goal_storage::GoalStorage>,
    intent_storage: Option<crate::host::ResidentReservation>,
    metadata_storage: Option<residency::EntityMetadata>,
}
/// Ordering labels are the source collection's actual labels. They are not
/// identities and never change merely because jobs move between workers.
pub struct EntityStore {
    slots: Vec<EntitySlot>,
    by_id: BTreeMap<String, EntityHandle>,
    by_order: BTreeMap<String, String>,
    pub next_insertion: u64,
    memory: Option<residency::EntityStoreMemory>,
}
/// A membership inverse owns only collection metadata. The newly constructed
/// entity itself is moved into the canonical store, never copied into an undo.
pub(crate) struct EntityInsertion {
    pub handle: EntityHandle,
    next_insertion: u64,
    renumbered: Option<(BTreeMap<String, String>, Vec<(usize, String)>)>,
    memory_before: (usize, usize),
}
impl EntityInsertion {
    pub(crate) fn renumbered(&self) -> bool {
        self.renumbered.is_some()
    }
}
impl EntityStore {
    pub(crate) fn insertion_bound(&self, id: &str) -> Option<usize> {
        use crate::host::retained_size::tree_node_bound;
        let mut bytes = std::mem::size_of::<EntitySlot>()
            .checked_mul(self.slots.capacity().checked_mul(2)?.max(4))?
            .checked_add(id.len().checked_mul(3)?)?
            .checked_add(18 * 2)?
            .checked_add(tree_node_bound::<String, EntityHandle>()?)?
            .checked_add(tree_node_bound::<String, String>()?)?;
        if self.next_insertion == MAX_SAFE_INTEGER {
            bytes = bytes.checked_add(self.len().checked_mul(
                std::mem::size_of::<(usize, String)>() + tree_node_bound::<String, String>()? + 36,
            )?)?;
            for id in self.ordered_ids() {
                bytes = bytes.checked_add(id.len())?;
            }
        }
        Some(bytes)
    }
    pub(crate) fn insert_new(
        &mut self,
        entity: Entity,
        budget: &crate::host::ByteBudget,
    ) -> Result<EntityInsertion, crate::execution::ExecutionError> {
        use crate::execution::ExecutionError;
        // Action owners validate the inserted shape. The store owns identity,
        // ordering and backing for every admitted entity.
        if entity
            .actor
            .as_ref()
            .is_some_and(|actor| actor.action.is_some())
        {
            return Err(ExecutionError::Invariant);
        }
        if self.by_id.contains_key(&entity.id) {
            return Err(ExecutionError::Invariant);
        }
        let memory_before = self
            .memory
            .as_ref()
            .ok_or(ExecutionError::Invariant)?
            .counts();
        let metadata_storage =
            Some(residency::EntityMetadata::new(&entity, budget).map_err(|_| ExecutionError::Capacity)?);
        let goal_storage = entity.actor.as_ref()
            .map(|actor| goal_storage::GoalStorage::new(&actor.agency.goals, budget))
            .transpose()?;
        self.slots.try_reserve(1).map_err(|_| ExecutionError::Capacity)?;
        let previous = self.next_insertion;
        let renumbered = if self.next_insertion == MAX_SAFE_INTEGER {
            // Source relabels current string keys at precision exhaustion. This
            // exceptional operation rebuilds ordering metadata, never entities.
            let mut labels = Vec::new();
            labels
                .try_reserve_exact(self.len())
                .map_err(|_| ExecutionError::Capacity)?;
            let mut next = 0u64;
            let mut order = BTreeMap::new();
            let mut order_bytes = 0usize;
            for id in self.by_order.values() {
                let handle = *self.by_id.get(id).ok_or(ExecutionError::Invariant)?;
                let old = &self.slots[handle.slot].order;
                let label = if old.starts_with("0/") {
                    old.clone()
                } else {
                    let label = format!("1/{next:016}");
                    next += 1;
                    label
                };
                order.insert(label.clone(), id.clone());
                order_bytes = order_bytes
                    .checked_add(
                        residency::EntityStoreMemory::order_member_bytes(
                            label.capacity(),
                            label.len(),
                            id.len(),
                        )
                        .ok_or(ExecutionError::Capacity)?,
                    )
                    .ok_or(ExecutionError::Capacity)?;
                labels.push((handle.slot, label));
            }
            let old_order = std::mem::replace(&mut self.by_order, order);
            for (slot, label) in &mut labels {
                std::mem::swap(&mut self.slots[*slot].order, label);
            }
            self.next_insertion = next;
            self.memory
                .as_mut()
                .ok_or(ExecutionError::Invariant)?
                .set_order_bytes(order_bytes);
            Some((old_order, labels))
        } else {
            None
        };
        let order = format!("1/{:016}", self.next_insertion);
        self.next_insertion += 1;
        let handle = EntityHandle {
            slot: self.slots.len(),
            generation: 0,
        };
        self.by_id.insert(entity.id.clone(), handle);
        self.by_order.insert(order.clone(), entity.id.clone());
        self.memory
            .as_mut()
            .ok_or(ExecutionError::Invariant)?
            .add_member(entity.id.len(), order.capacity(), order.len())
            .ok_or(ExecutionError::Capacity)?;
        self.slots.push(EntitySlot {
            generation: 0,
            entity: Some(entity),
            order,
            action_storage: None,
            goal_storage,
            intent_storage: None,
            metadata_storage,
        });
        Ok(EntityInsertion {
            handle,
            next_insertion: previous,
            renumbered,
            memory_before,
        })
    }
    pub(crate) fn undo_insertion(
        &mut self,
        before: EntityInsertion,
        funding: &mut crate::host::ByteReservation,
    ) -> Result<(String, bool), &'static str> {
        if before.handle.slot + 1 != self.slots.len() {
            return Err("Entity insertion order.");
        }
        let slot = self.slots.pop().ok_or("Entity membership.")?;
        let entity = slot.entity.ok_or("Entity membership.")?;
        self.by_id.remove(&entity.id);
        self.by_order.remove(&slot.order);
        let renumbered = before.renumbered.is_some();
        if let Some((order, labels)) = before.renumbered {
            self.by_order = order;
            for (slot, label) in labels {
                self.slots[slot].order = label;
            }
        }
        self.next_insertion = before.next_insertion;
        self.memory
            .as_mut()
            .ok_or("Entity metadata custody.")?
            .restore_counts(before.memory_before);
        self.settle_store_memory(funding, true)
            .map_err(|_| "Entity metadata custody.")?;
        Ok((entity.id, renumbered))
    }
    pub fn install(
        entries: Vec<(String, Entity)>,
        next_insertion: u64,
    ) -> Result<Self, &'static str> {
        if next_insertion > MAX_SAFE_INTEGER {
            return Err("Invalid entity insertion counter.");
        }
        let mut value = Self {
            slots: Vec::with_capacity(entries.len()),
            by_id: BTreeMap::new(),
            by_order: BTreeMap::new(),
            next_insertion,
            memory: None,
        };
        for (order, entity) in entries {
            if !crate::values::is_safe_record_id(&entity.id)
                || value.by_id.contains_key(&entity.id)
                || value.by_order.contains_key(&order)
            {
                return Err("Invalid entity membership or ordering.");
            }
            let handle = EntityHandle {
                slot: value.slots.len(),
                generation: 0,
            };
            value.by_id.insert(entity.id.clone(), handle);
            value.by_order.insert(order.clone(), entity.id.clone());
            value.slots.push(EntitySlot {
                generation: 0,
                entity: Some(entity),
                order,
                action_storage: None,
                goal_storage: None,
                intent_storage: None,
                metadata_storage: None,
            });
        }
        Ok(value)
    }
    pub fn get(&self, id: &str) -> Option<&Entity> {
        self.resolve(*self.by_id.get(id)?)
    }
    pub fn get_mut(&mut self, id: &str) -> Option<&mut Entity> {
        let handle = *self.by_id.get(id)?;
        self.resolve_mut(handle)
    }
    pub fn handle(&self, id: &str) -> Option<EntityHandle> {
        self.by_id.get(id).copied()
    }
    pub fn resolve(&self, handle: EntityHandle) -> Option<&Entity> {
        let slot = self.slots.get(handle.slot)?;
        if slot.generation != handle.generation {
            return None;
        };
        slot.entity.as_ref()
    }
    pub fn resolve_mut(&mut self, handle: EntityHandle) -> Option<&mut Entity> {
        let slot = self.slots.get_mut(handle.slot)?;
        if slot.generation != handle.generation {
            return None;
        };
        slot.entity.as_mut()
    }
    pub fn ordered_ids(&self) -> impl Iterator<Item = &str> {
        self.by_order.values().map(String::as_str)
    }
    pub fn ordering(&self, id: &str) -> Option<&str> {
        let handle = self.handle(id)?;
        Some(self.slots.get(handle.slot)?.order.as_str())
    }
    pub fn len(&self) -> usize {
        self.by_id.len()
    }
    pub fn is_empty(&self) -> bool {
        self.by_id.is_empty()
    }
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct WorkState {
    pub policy_version: String,
    pub invocations: IndexMap<String, WorkInvocation>,
}
