//! Concrete native owner composition. The constructor remains inside the
//! installer until every required family, current record and real consumer is
//! connected; constructing individual records is not admission of a world.

use crate::activity::ActivityState;
use crate::events::OccurrenceHistory;
use crate::experience::ExperienceState;
use crate::host::CandidateFence;
use crate::identity::IdentityState;
use crate::install::VerifiedDefinition;
use crate::movement::BodyIndex;
use crate::native_response::NativeResponseProfile;
use crate::received::TemporalState;
use crate::reception::{AcousticPolicy, ReceptionState, SenseDefinition};
use crate::state::{EntityStore, WorldHeader};
use crate::status::{
    AttributeDefinition, CompiledStatusWorkMap, InstalledStatusPolicy, StatusCapabilities,
};
use crate::values::NativeValueWindow;
use crate::work::{InstalledWorkPolicy, WorkBook};
use indexmap::IndexMap;
use std::sync::Arc;
mod read;
pub use read::PlayerInputState;
pub(crate) use read::{AcceptedActorRead, ActorReadError};
pub use read::{InteractionMode, PlayerInteractionFacts};
mod save;
pub(crate) use save::{encode_candidate_changes, encode_root_changes};
mod publication;
pub(crate) use publication::{PreparedPublication, PublicationError};
mod driver;
pub use driver::source_versions::SourceVersionsRequest;
pub(crate) use driver::source_versions::SourceVersionsAnswer;
pub(crate) use driver::KnownPlacesAnswer;
pub use driver::LocalFormat;
mod host_control;
mod milestones;
pub(crate) mod npc_intake;
pub(crate) mod restore;
pub(crate) mod session;
mod startup;
pub(crate) use driver::{
    CompletedOperation, DriveError, DriveStep, OperationDriver, ProviderKind, ProviderQuestion,
    ProviderResponse,
};
pub(crate) use session::{Session, SessionError, SessionStep};

/// Immutable selected definitions. Their exact source canonical bodies remain
/// with their typed meanings; a digest is never used as content equality.
/// Additional selected-law owners must join this composition before install.
pub(crate) struct InstalledWorld {
    pub person_creation: Option<Box<crate::runtime::PersonCreationTemplate>>,
    pub encounter_batch_entries: usize,
    pub manifest: crate::install::AuthoredManifest,
    pub retained: crate::install::RetainedDefinitions,
    pub schema: Arc<crate::records::RecordSchema>,
    pub content: crate::install::InstalledContent,
    pub attributes: IndexMap<String, VerifiedDefinition<AttributeDefinition>>,
    pub senses: IndexMap<String, VerifiedDefinition<SenseDefinition>>,
    pub default_senses: Vec<String>,
    pub acoustics: VerifiedDefinition<AcousticPolicy>,
    pub response_profiles: IndexMap<String, VerifiedDefinition<NativeResponseProfile>>,
    pub status_policy: InstalledStatusPolicy,
    pub calendar: crate::values::DefinitionPin,
    pub capabilities: StatusCapabilities,
    pub status_work: CompiledStatusWorkMap,
    pub population_work: crate::status::StatusInstallationWork,
    pub status_rosters: crate::status::StatusRosters,
    pub geometry: Arc<crate::geometry::OwnedGeometry>,
    pub work_policy: Arc<InstalledWorkPolicy>,
    pub event_disclosure: VerifiedDefinition<crate::worlds::InstalledEventDisclosure>,
    pub attention: VerifiedDefinition<crate::attention::AttentionPolicy>,
    pub cognition: Arc<crate::experience::InstalledCognitionPolicy>,
    pub prepared_responses: VerifiedDefinition<crate::experience::PreparedResponseProfile>,
    pub name_rules: VerifiedDefinition<crate::worlds::InstalledPersonalNameRules>,
    pub recognition: VerifiedDefinition<crate::worlds::InstalledRecognitionPolicy>,
    pub social: crate::install::SocialSettings,
    pub speech_action: VerifiedDefinition<crate::worlds::InstalledSpeechAction>,
    pub ordinary_actions: VerifiedDefinition<crate::worlds::InstalledOrdinaryActionRules>,
    pub fire_care: Option<VerifiedDefinition<crate::fire_care::FireCare>>,
    pub hearth_placement: Option<crate::hearth::InstalledPlacement>,
    pub scenery: Option<VerifiedDefinition<crate::scenery::SceneryRules>>,
    pub event_appraisal_rules: VerifiedDefinition<crate::worlds::InstalledEventAppraisalRules>,
    pub observation_rules: VerifiedDefinition<crate::worlds::InstalledObservationRules>,
    pub account_rules: VerifiedDefinition<crate::worlds::InstalledAccountRules>,
    pub occurrence_rules: VerifiedDefinition<crate::worlds::InstalledOccurrenceRules>,
    pub npc_activity_choices: crate::worlds::InstalledNpcActivityChoices,
    pub detection_support: VerifiedDefinition<crate::reception::DetectionSupportPolicy>,
    pub maximum_change_scopes: usize,
    pub movement: crate::worlds::InstalledMovementPolicy,
    pub time_rules: crate::worlds::InstalledTimeRules,
    pub body_policy: Option<VerifiedDefinition<crate::body::BodyPolicy>>,
    pub spatial: crate::install::SpatialSettings,
    pub movement_settings: crate::install::MovementSettings,
    pub time_epsilon: f64,
    pub response_settings: crate::install::ResponseSettings,
    pub personal_evidence_preparation: crate::install::PersonalEvidencePreparationSettings,
    pub experience_settings: crate::install::ExperienceSettings,
    pub mind_limits: crate::cognition::MindLimits,
    pub agency_limits: crate::plans::AgencyLimits,
    pub actor_response_limits: crate::response::ResponseLimits,
    pub(crate) _definition_storage: crate::host::ResidentReservation,
}
impl InstalledWorld {
    pub(crate) fn movement_speed(
        &self,
        entity: &crate::state::Entity,
    ) -> Result<f64, crate::execution::ExecutionError> {
        self.movement.speed(
            entity,
            &self.response_profiles,
            self.movement_scar_factor(entity),
        )
    }
    /// Read the ordinary installed pace without using the current action's
    /// evasion or other special locomotion.
    pub(crate) fn ordinary_walking_speed(&self, entity: &crate::state::Entity) -> Option<f64> {
        let speed = self.movement.ordinary_speed(entity, self.movement_scar_factor(entity));
        (speed.is_finite() && speed > 0.0).then_some(speed)
    }
    fn movement_scar_factor(&self, entity: &crate::state::Entity) -> f64 {
        crate::body::scar_factor(
            self.body_policy.as_ref().map(VerifiedDefinition::value),
            entity,
            crate::body::ScarEffect::Movement,
        )
    }

    /// Compute the speed admitted at the start of the actual interval. The
    /// reach estimates can keep using the conservative uninjured bound.
    pub(crate) fn movement_speed_at(
        &self, entity: &crate::state::Entity, at: f64,
    ) -> Result<f64, crate::execution::ExecutionError> {
        use crate::contact::regional;
        let factor = regional::factor(self, entity, at,
            |rules| rules.maximum_movement_penalty, |rule| rule.movement_factor);
        Ok(self.movement_speed(entity)? * factor)
    }
    pub(crate) fn account_law(&self) -> crate::worlds::InstalledAccountLaw<'_> {
        crate::worlds::InstalledAccountLaw::new(
            self.account_rules.value(), &self.cognition, self.event_disclosure.value(),
        )
    }
    pub(crate) fn status_read<'a>(
        &'a self,
        physical: &'a PhysicalState,
    ) -> crate::status::StatusRead<'a> {
        crate::status::StatusRead {
            entities: &physical.entities,
            attributes: &self.attributes,
            window: physical.pending_values.as_ref(),
            body_policy: self.body_policy.as_ref().map(VerifiedDefinition::value),
            holds: physical.value_holds.as_deref(),
            policy: &self.status_policy,
            sim_time: physical.header.sim_time,
        }
    }
}

/// All physical and arithmetic mutation targets, once. This owner does not
/// derive Clone and does not expose a bridge-visible writable-world getter.
pub(crate) struct PhysicalState {
    pub structures: Option<Arc<crate::assembly::scene::StructureScene>>,
    pub gifts: crate::handover::GiftState,
    pub scenery: crate::scheduled::ScheduledRows<crate::scenery::SceneryChange>,
    pub supply_clocks: crate::scheduled::ScheduledRows<crate::supply_clock::SupplyClock>,
    pub participation: crate::participation::ParticipationState,
    pub coaching: crate::install::CoachingState,
    pub projectiles: crate::projectile::ProjectileState,
    pub header: WorldHeader,
    pub identity: IdentityState,
    pub entities: EntityStore,
    pub bodies: BodyIndex,
    pub pending_values: Option<NativeValueWindow>,
    pub value_holds: Option<Arc<crate::runtime::NativeValueHolds>>,
    pub work: WorkBook,
    pub holds: crate::item_holds::ItemHolds,
}

impl PhysicalState {
    pub(crate) fn geometry_revision(&self, installed: &InstalledWorld) -> u64 {
        self.structures.as_ref().map_or(installed.geometry.spatial.revision, |cut| cut.revision())
    }

    /// The price of walking right now, with every wall that people have built. The
    /// installed grid alone still answers for water and for the fastest ground,
    /// because a wall changes neither.
    pub(crate) fn travel<'a>(
        &'a self,
        installed: &'a InstalledWorld,
    ) -> &'a Arc<crate::geometry::travel::TravelGrid> {
        self.structures.as_ref().and_then(|cut| cut.walls())
            .map_or(&installed.geometry.travel, |walls| walls.travel())
    }
}

/// Receiver and history owners retain their independent chronology/privacy
/// metadata. They are not reconstructed from a physical snapshot for reads.
pub(crate) struct SimulationState {
    pub(crate) witness_motion: Option<crate::time::witness_motion::WitnessProgress>,
    pub records: crate::records::RecordLedger,
    pub generation: String,
    pub accepted_cut: u64,
    pub durable_revision: u64,
    pub installed: Arc<InstalledWorld>,
    pub physical: PhysicalState,
    pub(crate) finite_rain: Option<crate::weather::FiniteRain>,
    pub reception: ReceptionState,
    pub experience: ExperienceState,
    pub temporal: TemporalState,
    pub occurrences: OccurrenceHistory,
    pub activity: ActivityState,
    pub commands: crate::commands::CommandState,
    pub responses: crate::response::ResponseState,
    pub minds: crate::cognition::MindState,
    pub administration: crate::administration::AdministrationState,
    pub inventory: crate::install::Inventory,
    pub learned_capabilities: crate::install::LearnedCapabilities,
    pub appraisals: crate::appraisals::AppraisalState,
}

impl SimulationState {
    pub(crate) fn geometry_revision(&self) -> u64 {
        self.physical.geometry_revision(&self.installed)
    }

    pub(crate) fn travel(&self) -> &Arc<crate::geometry::travel::TravelGrid> {
        self.physical.travel(&self.installed)
    }

    /// The same live and installed commitments admitted by HostWork, without
    /// rebuilding a world or visiting every unchanged actor at acceptance.
    pub(crate) fn work_allocation(
        &self,
    ) -> Result<crate::values::WorkVector, crate::work::WorkError> {
        crate::work::add_work(
            crate::work::add_work(
                self.physical.work.allocations(),
                self.physical.holds.work_allocation(),
            )?,
            self.installed
                .population_work
                .live_allocation(self.physical.bodies.root_count())?,
        )
    }
}

/// The application owns its serialized admission lane. The fence is separate
/// from the writer-owned state so settlement never waits for a world lock.
/// No accepted constructor is exported while live family closure is pending.
pub(crate) struct Simulation {
    pub fence: Arc<CandidateFence>,
    pub state: SimulationState,
}
