//! One command's actual continuation inside its caller's candidate checkpoint.
//! Geometry is finite provider data; occurrences and personal results are
//! resumed only with proofs from their real native semantic owners.

use super::*;
use crate::activity::{ActivityView, PendingActivityResult};
use crate::events::{
    AudienceSelection, CompletedOccurrence, EmissionText, EventEmissionIntent, EventScope,
};
use crate::execution::{
    ActionWrite, CoreMutation, ExecutionError, PendingStatusEnd, PlanGenerationWrite,
    StagedOccurrence, StatusActivationAnswer, StatusActivationCursor, StatusActivationProgress,
    StatusEnd,
};
use crate::experience::AcquiredActivityResult;
use crate::geometry::{
    GeometryAnswers, GeometryBinding, GeometryQueries, RoutePlan, RouteQuery, StandingQuery,
    SupportQuery, WalkingSegment,
};
use crate::host::retained_size::HeapBytes;
use crate::host::{ByteBudget, ByteReservation};
use crate::narration::{Narration, NarrationPart, PersonRole};
use crate::state::{Action, NavigationPending, SurfacePoint};
use crate::work::{MeterToken, WorkUnit};
mod approach;
mod discovery;
mod casting;
mod preparing_food;
mod fire;
mod scar_treatment;
mod injury_treatment;
mod practice;
mod ranged;
mod attack_timing;
mod guard;
mod evasion;
mod teaching;
mod coaching;
mod respawn;
mod follow;
mod hearth;
mod scenery;
mod construction;
mod assembly;
mod gate;
mod impact;
pub(crate) use gate::handle_ray as gate_handle_ray;
mod typed_plan;
mod manufacture;
mod equipment;
pub(crate) use equipment::{equipment_label, equipment_preview};
mod transfer_item;
mod eating;
mod drop;
mod pickup;
mod descriptive_act;
mod encounter_control;
mod inspect_item;
mod inspect_storage;
mod learn_record;
mod feeding;
mod gathering;
mod harvest;
mod natural_contact;
mod handover;

pub(crate) struct NativeMovementInput {
    pub binding: crate::native_response::NativeLocomotion,
    pub route: Option<crate::native_refuge::RefugeRoute>,
    pub prepared: Option<crate::geometry::GuardedRoutePlan>,
}
pub(crate) struct CommandOptions {
    pub trip: Option<crate::runtime::trip::TripSelection>,
    pub preview: bool,
    pub native_controller: bool,
    pub native_movement: Option<NativeMovementInput>,
    pub trade_evidence: Option<std::sync::Arc<crate::handover::TradeEvidence>>,
    pub durable_receipt: bool,
}
pub(crate) enum CommandAnswer {
    Geometry(GeometryAnswers),
    Occurrence(CompletedOccurrence),
    Personal(AcquiredActivityResult),
    EvidenceEnded(crate::reception::EndedCurrentEvidence),
    Display(super::CompletedActivityDisplay),
}
pub(crate) enum CommandStep<'a> {
    Geometry(&'a GeometryQueries),
    Occurrence(StagedOccurrence),
    Personal(&'a PendingActivityResult),
    EndEvidence {
        observer_id: &'a str,
        physical_life: u64,
        at: f64,
    },
    Display(&'a mut super::ActivityDisplayCursor),
    Complete(super::PendingCommandCompletion),
}
pub(super) enum Progress {
    Geometry,
    Occurrence(StagedOccurrence),
    Personal,
    EndEvidence,
    Display,
    Complete(super::PendingCommandCompletion),
    Choice(super::PreparedCommandChoice),
}
#[derive(Clone, Copy)]
enum Phase {
    Start,
    Support,
    Standing,
    ApproachReach,
    Route,
    Follow,
    Expression,
    FeedReach,
    ScarReach,
    PracticeReach,
    GuardSight,
    EvadePath,
    RangedSight,
    RangedPointReview,
    RangedRelease,
    MeleeRelease,
    RespawnSupport,
    RespawnStanding,
    RespawnConditions,
    RespawnArrival,
    DownedExit,
    GatherSight,
    CastSight,
    CastLine,
    CookSight,
    FireSight,
    HearthGeometry,
    BoundaryGeometry,
    AssemblyGeometry,
    GateSight,
    GateRoute,
    ImpactSight,
    ImpactRoute,
    SceneryStances,
    SceneryRoute,
    DropStanding,
    CoachingSight,
    CoachingBackSight,
    CoachingReach,
    CoachingClose,
    TypedPlan,
    HearthRoutes,
    HearthNavigation,
    CookReach,
    GiftSight,
    GiftSightBack,
    GiftReach,
    GiftHearing,
    GiftHearingBack,
    TeachHearing,
    GiftApply,
    GiftPrivate,
    ContactReach,
    StorageSight,
    StorageReach,
    LearnRecordSight,
    LearnRecordReach,
    StoragePage,
    ContactRoute,
    FeedApproach,
    Probe,
    Prepared,
    Choice,
    RecordPrepared,
    RecordStatus,
    RecordSpeech,
    Interrupt,
    Replace,
    Install,
    ContactAfterEquip,
    AfterDeparture,
    CancelEnd,
    CancelClear,
    EncounterControlClear,
    Deactivate,
    StatusSight,
    StatusReach,
    StatusApply,
    StatusFacts,
    Speech,
    EatNarration,
    ImmediateResult,
    Tail,
    Conditions,
    DiscoverySight,
    DiscoveryReach,
    DiscoveryRoute,
    Done,
}
enum PersonalTask {
    Replaced(PendingActivityResult),
    Status(PendingStatusEnd),
    Immediate(PendingActivityResult),
    EncounterStop(crate::execution::PendingActionFinish),
    CoachingStop(crate::execution::PendingActionFinish),
}
impl PersonalTask {
    fn result(&self) -> &PendingActivityResult {
        match self {
            Self::Replaced(p) | Self::Immediate(p) => p,
            Self::Status(p) => p.personal(),
            Self::EncounterStop(p) | Self::CoachingStop(p) => p.personal(),
        }
    }
}
pub(crate) struct CommandCursor {
    pub(crate) already_near: bool,
    pub(crate) preview_routing: Option<crate::geometry::RoutingScope>,
    command: NativeCommand,
    canonical: Option<String>,
    view: Option<ActivityView>,
    view_reservation: Option<ByteReservation>,
    display: Option<super::ActivityDisplayCursor>,
    prepared_emission: Option<EventEmissionIntent>,
    directions_admitted: bool,
    map_choices:Vec<crate::geography::Clarification>,
    expression:Option<Box<crate::response::expression::ExpressionCursor>>,
    storage_inspection: Option<inspect_storage::PreparedStorage>,
    respawn: Option<Box<respawn::Search>>,
    before_action_id: Option<String>,
    chosen_work_done: bool,
    source_scope_started: bool,
    conditions: Option<crate::conditions::ConditionReconcileCursor>,
    exposure: Option<super::exposure::CommandExposure>,
    options: CommandOptions,
    preparation_mode: Option<super::WorkTransitionMode>,
    reused_learned_approach: Option<bool>,
    discovery_approaching: bool,
    discovery_starts_work: bool,
    chosen_contact: Option<crate::contact::review::ChosenContact>,
    selected_equipment_revision: Option<u64>,
    attack_execution: Option<crate::attack_execution::PlayerAttackInput>,
    strike_confirmation: Option<Box<(crate::contact::StrikePermission, ByteReservation)>>,
    strike_review: Option<Box<crate::contact::StrikeReviewOffer>>,
    phase: Phase,
    queries: Option<GeometryQueries>,
    contact_route: Option<crate::contact::StrikeRoute>,
    ranged_release: Option<Box<crate::movement::MoveAdvanceCursor>>,
    melee_release: Option<Box<crate::contact::ImpactCursor>>,
    ranged_point_review: Option<Box<(crate::projectile::point_review::PointReview, ByteReservation)>>,
    follow: Option<crate::movement::follow::FollowCursor>,
    evasion_path: Option<Box<crate::movement::MotionOperation>>,
    hearth: Option<hearth::PreparedHearth>,
    closing_feedback: Option<String>,
    assembly: Option<assembly::PreparedAssembly>,
    gate_storage: Option<ByteReservation>,
    /// Places to stand for a blow at a barrier or for work on scenery.
    work_stances: Option<(Vec<crate::geometry::PlacementStance>, ByteReservation)>,
    boundary: Option<construction::PendingBoundary>,
    hearth_review: Option<crate::hearth::MaterialReview>,
    typed_plan_mode: Option<crate::plans::TypedPlan>,
    typed_plan: Option<Box<typed_plan::PreparedWalk>>,
    binding: GeometryBinding,
    resolved: Option<SurfacePoint>,
    action: Option<Action>,
    action_storage: Option<ByteReservation>,
    craft_stock: Option<crate::manufacturing::Stock>,
    production_debits: Option<crate::execution::OwnedDebits>,
    activity_id: Option<String>,
    interrupt_at: usize,
    personal: Option<PersonalTask>,
    event: Option<String>,
    after_event: Phase,
    gift_notice: Option<handover::GiftNotice>,
    refusal_evidence: bool,
    selected_sound: Option<crate::reception::SoundBatch>,
    gift_counterpart_notice: bool,
    pending_release: Option<String>,
    sight: Option<crate::reception::SightBatch>,
    status_was_active: bool,
    activation: Option<StatusActivationCursor>,
    downed_exit: Option<Box<crate::body::BodyReconcileCursor>>,
    budget: ByteBudget,
    outcome: Option<Outcome>,
    meter: Option<MeterToken>,
    duplicate: bool,
    finalize: bool,
    materialized: bool,
    _reservation: ByteReservation,
}
pub(crate) fn outcome(ok: bool, code: &str, message: &str) -> Outcome {
    Outcome {
        spent: None,
        outputs: None,
        ok,
        code: code.to_owned(),
        message: message.into(),
        recipe_id: None,
        item_id: None,
        entity_id: None,
        goal_id: None,
        plan_id: None,
        action_id: None,
    }
}

/// Start with either separately supplied bytes to check or the sealed pair
/// prepared by the stand-alone player binding owner.
pub(crate) enum CommandStart {
    Separate(NativeCommand, String),
    Player(super::player::BoundPlayerCommand),
}

impl CommandStart {
    pub(crate) fn command(&self) -> &NativeCommand {
        match self {
            Self::Separate(command, _) => command,
            Self::Player(bound) => bound.command(),
        }
    }
}

impl CommandCursor {
    pub(crate) fn from_start(
        input: CommandStart,
        options: CommandOptions,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        match input {
            CommandStart::Separate(command, canonical) => {
                Self::new(command, canonical, options, binding, budget)
            }
            CommandStart::Player(mut bound) => {
                let choices = std::mem::take(&mut bound.map_choices);
                let (command, canonical) = bound.into_parts();
                let mut cursor = Self::admit(command, Some(canonical), options, binding, budget)?;
                cursor.directions_admitted = true;
                if !choices.is_empty() {
                    cursor._reservation.resize(
                        cursor._reservation.bytes()
                            + choices.heap_bytes().ok_or(ExecutionError::Capacity)?,
                    )?;
                    cursor.map_choices = choices;
                }
                Ok(cursor)
            }
        }
    }

    /// A direct Talk component can pass on an already validated personal
    /// source. Raw world commands and plans do not receive this admission.
    pub(crate) fn with_admitted_directions(mut self, admitted: bool) -> Self {
        self.directions_admitted = admitted;
        self
    }

    pub(crate) fn needs_known_places(&self) -> bool {
        !self.options.preview && matches!(self.command, NativeCommand::Say { .. })
    }

    pub(crate) fn watch_place_actor(&self) -> Option<&str> {
        self.typed_plan_mode.as_ref()?.watch.as_ref()?;
        Some(self.actor_id())
    }

    fn canonical(&self) -> &str {
        self.canonical
            .as_deref()
            .unwrap_or_else(|| self.command.source_encoding())
    }

    /// The controller's sealed operation already owns the exact Source bytes
    /// used for the input-work charge. It has no idempotency receipt.
    pub(super) fn from_native_movement(
        input: super::native_movement::BoundNativeMovement,
        native_movement: Option<NativeMovementInput>,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        Self::admit(
            input.into_command(),
            None,
            CommandOptions {
                trip: None,
                preview: false,
                native_controller: true,
                native_movement,
                trade_evidence: None,
                durable_receipt: false,
            },
            binding,
            budget,
        )
    }

    /// Admit the command with the exact bytes used for its receipt digest.
    /// A separately supplied canonical form must describe the same command.
    pub(crate) fn new(
        command: NativeCommand,
        canonical: String,
        options: CommandOptions,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        // Speech binds its text and recipient together with the source encoding.
        // Matching bytes already establish the canonical form for this command.
        let same_speech_encoding =
            matches!(command, NativeCommand::Say { .. }) && command.source_encoding() == canonical;
        // The authenticated binder constructs these typed operations directly.
        // Raw command decoding does not grant their private authority.
        if !same_speech_encoding
            && !matches!(
                command,
                NativeCommand::Cancel {
                    dismiss_review: true,
                    ..
                } | NativeCommand::DescriptiveAct { .. }
                    | NativeCommand::TransferItem { .. }
                    | NativeCommand::Drop { group: Some(_), .. }
            )
        {
            let decoded: NativeCommand =
                serde_json::from_str(&canonical).map_err(|_| ExecutionError::Invariant)?;
            if decoded != command {
                return Err(ExecutionError::Invariant);
            }
        }
        Self::admit(command, Some(canonical), options, binding, budget)
    }

    fn admit(
        command: NativeCommand,
        canonical: Option<String>,
        options: CommandOptions,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let bytes = std::mem::size_of::<Self>()
            + canonical.as_ref().map_or(0, String::capacity)
            + command.heap_bytes().ok_or(ExecutionError::Capacity)?
            + options
                .native_movement
                .heap_bytes()
                .ok_or(ExecutionError::Capacity)?;
        let reservation = budget.reserve(bytes)?;
        Ok(Self {
            command,
            already_near: false, preview_routing: None,
            canonical,
            view: None,
            view_reservation: None,
            display: None,
            prepared_emission: None,
            directions_admitted: false,
            map_choices:Vec::new(),
            expression:None,
            storage_inspection: None,
            respawn: None,
            before_action_id: None,
            chosen_work_done: false,
            source_scope_started: false,
            conditions: None,
            exposure: None,
            options,
            preparation_mode: None,
            reused_learned_approach: None,
            discovery_approaching: false,
            discovery_starts_work: false,
            chosen_contact: None,
            selected_equipment_revision: None,
            attack_execution: None,
            strike_confirmation: None,
            strike_review: None,
            phase: Phase::Start,
            queries: None,
            contact_route: None,
            ranged_release: None,
            melee_release: None,
            ranged_point_review: None,
            follow: None,
            evasion_path: None,
            hearth: None,
            closing_feedback: None,
            assembly: None,
            gate_storage: None,
            work_stances: None,
            boundary: None,
            hearth_review: None,
            typed_plan_mode: None,
            typed_plan: None,
            binding,
            resolved: None,
            action: None,
            action_storage: None,
            craft_stock: None,
            production_debits: None,
            activity_id: None,
            interrupt_at: 0,
            personal: None,
            event: None,
            after_event: Phase::Tail,
            gift_notice: None,
            refusal_evidence: false,
            selected_sound: None,
            gift_counterpart_notice: false,
            pending_release: None,
            sight: None,
            status_was_active: false,
            activation: None,
            downed_exit: None,
            budget: budget.clone(),
            outcome: None,
            meter: None,
            duplicate: false,
            finalize: false,
            materialized: false,
            _reservation: reservation,
        })
    }
    pub(crate) fn with_typed_plan(mut self, mode: Option<crate::plans::TypedPlan>) -> Self {
        self.typed_plan_mode = mode;
        self
    }

    pub(super) fn display_cursor(&mut self) -> Option<&mut super::ActivityDisplayCursor> {
        if matches!(self.phase, Phase::TypedPlan) { return self.typed_plan.as_mut()?.display(); }
        self.display.as_mut()
    }
    pub(super) fn geometry_request(&self) -> Option<&GeometryQueries> {
        if let Some(expression)=&self.expression {return expression.geometry_request();}
        if matches!(self.phase, Phase::TypedPlan) { return self.typed_plan.as_ref()?.geometry(); }
        if let Some(release) = &self.ranged_release {
            return release.queries().ok();
        }
        if let Some(release) = &self.melee_release {
            return release.queries().ok();
        }
        self.sight
            .as_ref()
            .map(|sight| sight.queries())
            .or_else(|| self.ranged_point_review.as_ref().map(|owner| owner.0.queries()))
            .or_else(|| self.selected_sound.as_ref().map(|sound| sound.queries()))
            .or_else(|| self.contact_route.as_ref().map(|route| route.queries()))
            .or_else(|| self.follow.as_ref().and_then(|cursor| cursor.queries()))
            .or_else(|| self.evasion_path.as_ref().and_then(|cursor| cursor.queries()))
            .or(self.queries.as_ref())
    }
    pub(crate) fn actor_id(&self) -> &str {
        &self.command.envelope().actor_id
    }
    /// The coordinator calls this on an operational error before rolling back
    /// its command checkpoint. Operational work already spent is never refunded.
    pub(crate) fn abort(&mut self, core: &mut CoreMutation<'_>) -> Result<(), ExecutionError> {
        if let Some(mut child) = self.typed_plan.take() { child.close(core)?; }
        if let Some(meter) = self.meter.take() {
            core.journal.meters.finish(meter)?;
        }
        self.display = None;
        self.view = None;
        self.view_reservation = None;
        self.prepared_emission = None;
        self.storage_inspection = None;
        self.conditions = None;
        self.exposure = None;
        self.follow = None;
        Ok(())
    }
    /// The broad Stop applies to current work. An exact single-action
    /// cancellation and an unrelated suspended plan keep their own scope.
    fn stop_current_dispatch(&mut self, core: &mut CoreMutation<'_>) -> Result<(), ExecutionError> {
        use crate::plans::{PlanControlCursor, PlanControlKind, PlanControlStep};
        let NativeCommand::Cancel { expected_action_id: None, dismiss_review: false, .. } = &self.command
        else { return Ok(()) };
        if self.duplicate || !self.outcome.as_ref().is_some_and(|outcome| outcome.ok) {
            return Ok(());
        }
        let actor = &self.command.envelope().actor_id;
        let agency = &core.state.physical.entities.get(actor)
            .and_then(|entity| entity.actor.as_ref()).ok_or(ExecutionError::MissingActor)?.agency;
        let kind = if agency.plan.as_ref().is_some_and(|plan| {
            matches!(plan.status, crate::plans::PlanStatus::Active | crate::plans::PlanStatus::Blocked)
        }) {
            PlanControlKind::Cancel { summarize: true }
        } else if self.before_action_id.is_none() && agency.suspended_plan().is_some() {
            PlanControlKind::DiscardSuspended
        } else {
            return Ok(());
        };
        let mut cursor = PlanControlCursor::new(actor, kind, &self.budget)?;
        let mut answer = None;
        while let PlanControlStep::Personal(pending) = cursor.step(core, answer.take())? {
            let prepared = crate::experience::prepare_activity_result(core, pending, &self.budget)?;
            let schema = core.state.installed.schema.clone();
            answer = Some(crate::experience::acquire_activity_result(core, prepared, &schema)?);
        }
        Ok(())
    }



    fn begin_chosen_work(&mut self, core: &mut CoreMutation<'_>) -> Result<(), ExecutionError> {
        if self.chosen_work_done {
            return Ok(());
        }
        self.chosen_work_done = true;
        if self.options.native_controller || self.outcome.as_ref().is_none_or(|outcome| !outcome.ok)
        {
            return Ok(());
        }
        let actor_id = &self.command.envelope().actor_id;
        let action = core
            .state
            .physical
            .entities
            .get(actor_id)
            .and_then(|entity| entity.actor.as_ref())
            .and_then(|actor| actor.action.as_ref());
        let Some(action) =
            action.filter(|action| self.before_action_id.as_deref() != Some(action.id.as_str()))
        else {
            return Ok(());
        };
        let _name = self.budget.reserve(action.id.len())?;
        let action_id = action.id.clone();
        core.physical().begin_semantic_work(actor_id, &action_id)
    }
    fn begin_source_scope(&mut self, core: &mut CoreMutation<'_>) -> Result<(), ExecutionError> {
        if !self.source_scope_started {
            core.begin_received_value_scope()?;
            self.source_scope_started = true;
        }
        Ok(())
    }
    fn needs_display(&mut self, core: &mut CoreMutation<'_>) -> Result<bool, ExecutionError> {
        if self.options.native_controller || self.view.is_some() {
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::ReleaseStrike { .. }) {
            self.prepare_melee_release_view(core)?;
            return Ok(false);
        }
        if matches!(self.command,NativeCommand::Harvest{..}) {self.prepare_harvest_view()?; return Ok(false);}
        if matches!(self.command, NativeCommand::Gather { .. }) {
            self.prepare_gathering_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::Pickup { .. }) {
            self.prepare_pickup_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::Fish { .. }) {
            self.prepare_cast_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::Craft { .. }) {
            self.prepare_craft_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::OperateGate { .. }) {
            self.gate_display(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::ImpactBoundary { .. }) {
            self.impact_display(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::PlaceHearth { .. }) {
            self.prepare_hearth_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::WorkScenery { .. }) {
            self.prepare_scenery_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::Construction { .. }) {
            self.prepare_boundary_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::PlaceAssembly { .. }) {
            self.prepare_assembly_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::TendFire { .. }) {
            self.prepare_fire_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::TreatScar { .. }) {
            self.prepare_scar_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::TreatInjury { .. }) {
            self.prepare_injury_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::Evade { .. }) {
            self.prepare_evasion_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::Guard { .. }) {
            self.prepare_guard_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::Ranged { .. }) {
            self.prepare_ranged_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::PracticeShot { .. }) {
            self.prepare_practice_view(core)?;
            return Ok(false);
        }
        if matches!(self.command, NativeCommand::Cook { .. }) {
            self.prepare_cook_view(core)?;
            return Ok(false);
        }
        if self.display.is_none() {
            let candidate = crate::host::CandidateKey {
                id: self.binding.candidate_id,
                base_cut: self.binding.base_cut,
                generation: self.binding.generation,
            };
            self.display = Some(super::ActivityDisplayCursor::prepare(
                core,
                &self.command,
                candidate,
                &self.budget,
            )?);
        }
        Ok(true)
    }
    pub(super) fn budget(&self) -> &ByteBudget {
        &self.budget
    }
    /// Only an accepted plan can activate a chosen contact. Caller-provided
    /// command fields cannot turn discovery into execution.
    pub(crate) fn for_planned_contact(mut self) -> Self {
        self.chosen_contact = (matches!(self.command, NativeCommand::Strike { .. })
            || self.is_npc_ranged_choice())
            .then_some(crate::contact::review::ChosenContact::Npc);
        self
    }

    /// This argument comes from the signed-in application command owner, never
    /// from the submitted command text or an NPC operation.
    pub(crate) fn for_player_contact(
        mut self,
        strike: crate::contact::review::PlayerStrike<'_>,
    ) -> Result<Self, ExecutionError> {
        let permission = strike.permission;
        self.selected_equipment_revision = strike.equipment_revision;
        self.attack_execution = strike.execution;
        self.reserve(
            permission
                .map_or(Some(0), |value| {
                    value
                        .heap_bytes()?
                        .checked_add(std::mem::size_of_val(value))
                })
                .ok_or(ExecutionError::Capacity)?,
        )?;
        self.chosen_contact = Some(crate::contact::review::ChosenContact::Player(
            permission.map(|permit| Box::new(permit.clone())),
        ));
        Ok(self)
    }

    pub(super) fn for_preparation(mut self, mode: super::WorkTransitionMode) -> Self {
        if self.is_npc_ranged_choice() {
            self.chosen_contact = Some(crate::contact::review::ChosenContact::Npc);
        }
        self.preparation_mode = Some(mode);
        self
    }
    pub(super) fn prepared_approaching(&self) -> bool {
        self.discovery_approaching
            || self.action.as_ref().is_some_and(|action| {
                action.stage == "approaching" && !action.is_evading()
            })
    }

    pub(super) fn reuse_learned_first(
        &mut self, prior: &NativeCommand, approaching: bool,
    ) -> Result<(), ExecutionError> {
        let same_arguments = match (&self.command, prior) {
            (NativeCommand::Cook { definition, heat_id, inputs, .. },
                NativeCommand::Cook { definition: recipe, heat_id: heat, inputs: ingredients, .. }) =>
                definition == recipe && heat_id == heat && inputs == ingredients,
            (NativeCommand::Gather { target_id, tool, .. },
                NativeCommand::Gather { target_id: target, tool: previous, .. }) =>
                target_id == target && tool == previous,
            (NativeCommand::TendFire { target_id, operation, item_id, .. },
                NativeCommand::TendFire { target_id: target, operation: previous, item_id: item, .. }) =>
                target_id == target && operation == previous && item_id == item,
            _ => false,
        };
        if !matches!(self.phase, Phase::Start)
            || self.preparation_mode != Some(super::WorkTransitionMode::Enqueue)
            || self.command.envelope().actor_id != prior.envelope().actor_id
            || !same_arguments
        {
            return Err(ExecutionError::Invariant);
        }
        self.reused_learned_approach = Some(approaching);
        Ok(())
    }

    fn prepare_view(
        &mut self,
        view: &mut ActivityView,
        ordinary: &crate::worlds::InstalledOrdinaryActionRules,
    ) -> Result<(), ExecutionError> {
        if self.prepared_approaching() {
            self.reserve(
                crate::activity::approach_view_bytes(
                    view,
                    &ordinary.approach_name,
                    &ordinary.approach_facts,
                )
                .ok_or(ExecutionError::Capacity)?,
            )?;
            crate::activity::prepare_approach_view(
                view,
                &ordinary.approach_name,
                &ordinary.approach_facts,
            );
        }
        Ok(())
    }
    fn take_prepared_view(
        &mut self,
        ordinary: &crate::worlds::InstalledOrdinaryActionRules,
    ) -> Result<(ActivityView, ByteReservation), ExecutionError> {
        let mut view = self.view.take().ok_or(ExecutionError::Invariant)?;
        let mut storage = self
            .view_reservation
            .take()
            .ok_or(ExecutionError::Invariant)?;
        self.prepare_view(&mut view, ordinary)?;
        let actual = view.heap_bytes().ok_or(ExecutionError::Capacity)?;
        if actual > storage.bytes() {
            // prepare_view already funded the added approach facts. Move that
            // same custody with the enriched view into its canonical owner.
            storage.merge(self._reservation.split_off(actual - storage.bytes())?)?;
        }
        storage.resize(actual)?;
        Ok((view, storage))
    }
    fn reserve(&mut self, bytes: usize) -> Result<(), ExecutionError> {
        self._reservation.resize(
            self._reservation
                .bytes()
                .checked_add(bytes)
                .ok_or(ExecutionError::Capacity)?,
        )?;
        Ok(())
    }
    fn grow_action_storage(&mut self, extra: usize) -> Result<(), ExecutionError> {
        let storage = self
            .action_storage
            .as_mut()
            .ok_or(ExecutionError::Invariant)?;
        storage.resize(
            storage
                .bytes()
                .checked_add(extra)
                .ok_or(ExecutionError::Capacity)?,
        )?;
        Ok(())
    }
    // Accept the same finite provider plan whether this command asked for it
    // or the native controller already evaluated it within this candidate.
    fn accept_ground_route(
        &mut self,
        core: &mut CoreMutation<'_>,
        plan: crate::geometry::GuardedRoutePlan,
        ordinary: &crate::worlds::InstalledOrdinaryActionRules,
    ) -> Result<(), ExecutionError> {
        let crate::geometry::GuardedRoutePlan(route, storage) = plan;
        if self.options.native_controller
            && !core.physical().admit_territorial_detour(
                &self.command.envelope().actor_id,
                &route,
            )?
        {
            self.refuse(&ordinary.no_route);
            self.queries = None;
            return Ok(());
        }
        self.action_storage
            .as_mut()
            .ok_or(ExecutionError::Invariant)?
            .merge(storage)?;
        let action =
            self.action.as_mut().ok_or(ExecutionError::Invariant)?;
        match route {
            RoutePlan::Reached { path, travel, .. } => {
                if action.needs_comparison(travel) && !self.options.preview {
                    let actor = &self.command.envelope().actor_id;
                    let entity = core
                        .state
                        .physical
                        .entities
                        .get(actor)
                        .ok_or(ExecutionError::MissingActor)?;
                    let pace = core
                        .state
                        .installed
                        .movement_speed_at(entity, core.state.physical.header.sim_time)?;
                    let (request, guard) =
                        action.choice_request(core.state, actor, true, &self.budget)?;
                    self.action_storage
                        .as_mut()
                        .ok_or(ExecutionError::Invariant)?
                        .merge(guard)?;
                    action.navigation = Some(request);
                    action.path = path;
                    action.avoid_exposure = true;
                    action.route_revision = Some(1);
                    action.route_choice =
                        Some(crate::state::RouteChoice::new(travel.at_pace(pace)));
                    action.stage = "approaching".into();
                    self.size_action_storage()?;
                    self.phase = Phase::Prepared;
                    self.queries = None;
                    return Ok(());
                }
                if action.approach.is_some() {
                    let last = path.last().ok_or(ExecutionError::Invariant)?;
                    let guard = self.action_storage.as_mut().ok_or(ExecutionError::Invariant)?;
                    guard.resize(guard.bytes() + last.surface_id.len())?;
                    action.destination = Some(last.clone().into());
                }
                action.path = path;
                action.stage = "approaching".to_owned();
            }
            RoutePlan::Pending { mut request, .. } => {
                if self.options.native_controller {
                    let animal = core
                        .state
                        .physical
                        .entities
                        .get(&self.command.envelope().actor_id)
                        .and_then(|entity| entity.animal.as_ref())
                        .ok_or(ExecutionError::Invariant)?;
                    let profile =
                        crate::native_controller::selected_profile(
                            &core.state.installed,
                            animal,
                        )?;
                    request.wait = Some(match profile.candidates.navigation_wait {
                        crate::native_response::NavigationWait::Entity => "entity",
                        crate::native_response::NavigationWait::World => "world",
                    }.into());
                    self.grow_action_storage(6)?;
                }
                let action = self
                    .action
                    .as_mut()
                    .ok_or(ExecutionError::Invariant)?;
                action.stage = "approaching".to_owned();
                action.navigation = Some(NavigationPending {
                    request,
                    failure: None,
                });
            }
            RoutePlan::InvalidEndpoint { .. } => {
                self.outcome = Some(outcome(
                    false,
                    "invalid-endpoint",
                    &ordinary.no_route.message,
                ));
                self.phase = Phase::Done;
            }
            RoutePlan::NoRoute { .. } => self.refuse(&ordinary.no_route),
            RoutePlan::BudgetExceeded { .. } => {
                self.refuse_outcome(crate::state::WorkRoute::unavailable(core.state))
            }
        }
        if !matches!(self.phase, Phase::Done) {
            self.size_action_storage()?;
            self.phase = Phase::Prepared;
        }
        self.queries = None;
        Ok(())
    }

    fn size_action_storage(&mut self) -> Result<(), ExecutionError> {
        let bytes = self
            .action
            .as_ref()
            .ok_or(ExecutionError::Invariant)?
            .heap_bytes()
            .ok_or(ExecutionError::Capacity)?;
        self.action_storage
            .as_mut()
            .ok_or(ExecutionError::Invariant)?
            .resize(bytes)?;
        Ok(())
    }
    fn refuse(&mut self, message: &crate::worlds::InstalledActionMessage) {
        self.refuse_outcome(message.outcome(false));
    }
    fn refuse_outcome(&mut self, outcome: Outcome) {
        self.outcome = Some(outcome);
        self.phase = Phase::Done;
    }
    fn question(
        &mut self,
        core: &mut CoreMutation<'_>,
        phase: Phase,
    ) -> Result<&mut GeometryQueries, ExecutionError> {
        self.binding.serial = core.journal.next_provider_serial()?;
        self.queries = Some(GeometryQueries::new(self.binding));
        self.phase = phase;
        self.queries.as_mut().ok_or(ExecutionError::Invariant)
    }
    fn complete_status(
        &mut self,
        status: StatusEnd,
        next: Phase,
    ) -> Result<Option<StagedOccurrence>, ExecutionError> {
        match status {
            StatusEnd::Unchanged | StatusEnd::Complete => {
                self.phase = next;
                Ok(None)
            }
            StatusEnd::Occurrence(event) => {
                self.reserve(event.id.len())?;
                self.event = Some(event.id.clone());
                self.after_event = next;
                Ok(Some(event))
            }
            StatusEnd::Personal(pending) => {
                self.personal = Some(PersonalTask::Status(pending));
                self.after_event = next;
                Ok(None)
            }
        }
    }
    fn advance_expression(&mut self,core:&mut CoreMutation<'_>,answer:Option<CommandAnswer>)->Result<Progress,ExecutionError>{
        use crate::response::expression::{ExpressionAnswer,ExpressionStep};
        let answer=match answer {
            None=>None,Some(CommandAnswer::Geometry(g))=>Some(ExpressionAnswer::Geometry(g)),
            Some(CommandAnswer::Occurrence(e))=>Some(ExpressionAnswer::Occurrence(e)),
            _=>return Err(ExecutionError::InvalidCheckpoint),
        };
        match self.expression.as_mut().ok_or(ExecutionError::Invariant)?.step(core,answer)?{
            ExpressionStep::Geometry(_)=>Ok(Progress::Geometry),
            ExpressionStep::Occurrence(event)=>Ok(Progress::Occurrence(event)),
            ExpressionStep::Complete(done)=>{
                let (outcome,allowance)=done.into_parts();
                self.reserve(allowance.bytes())?;
                self.outcome=Some(outcome);
                self.expression=None;
                self.phase=if self.options.preview {Phase::Done}else{Phase::Tail};
                self.drive(core,None)
            }
        }
    }
    pub(crate) fn step<'a>(
        &'a mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<CommandAnswer>,
    ) -> Result<CommandStep<'a>, ExecutionError> {
        let progress = self.drive(core, answer)?;
        Ok(match progress {
            Progress::Geometry => {
                CommandStep::Geometry(self.geometry_request().ok_or(ExecutionError::Invariant)?)
            }
            Progress::Personal => CommandStep::Personal(if let Some(pending) = &self.personal {
                pending.result()
            } else if matches!(self.phase, Phase::TypedPlan) {
                self.typed_plan.as_ref().ok_or(ExecutionError::Invariant)?.personal()?
            } else if let Some(body) = &self.downed_exit {
                body.personal()?
            } else {
                self.activation
                    .as_ref()
                    .and_then(StatusActivationCursor::personal)
                    .ok_or(ExecutionError::Invariant)?
            }),
            Progress::EndEvidence => {
                let (observer_id, physical_life, at) = self
                    .activation
                    .as_ref()
                    .and_then(StatusActivationCursor::evidence_end)
                    .ok_or(ExecutionError::Invariant)?;
                CommandStep::EndEvidence {
                    observer_id,
                    physical_life,
                    at,
                }
            }
            Progress::Occurrence(event) => CommandStep::Occurrence(event),
            Progress::Display => {
                CommandStep::Display(self.display_cursor().ok_or(ExecutionError::Invariant)?)
            }
            Progress::Complete(result) => CommandStep::Complete(result),
            Progress::Choice(_) => return Err(ExecutionError::InvalidCheckpoint),
        })
    }
    pub(super) fn drive(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<CommandAnswer>,
    ) -> Result<Progress, ExecutionError> {
        if matches!(self.phase, Phase::TypedPlan) { return self.typed_walk_step(core, answer); }
        if matches!(self.phase, Phase::RangedRelease) { return self.drive_ranged_release(core, answer); }
        if matches!(self.phase, Phase::MeleeRelease) { return self.drive_melee_release(core, answer); }
        if matches!(self.phase, Phase::DownedExit) { return self.drive_downed_exit(core, answer); }
        let installed = core.state.installed.clone();
        let ordinary = installed.ordinary_actions.value();
        if matches!(self.phase,Phase::Expression){return self.advance_expression(core,answer);}
        let mut answer = answer;
        if self.activation.is_none() && self.conditions.is_none() {
            if let Some(answer) = answer.take() {
                match answer {
                    CommandAnswer::Display(completed) => {
                        if self.display.is_none() || self.view.is_some() {
                            return Err(ExecutionError::Invariant);
                        }
                        let (view, reservation) = completed.into_view(&self.command)?;
                        self.view = Some(view);
                        self.view_reservation = Some(reservation);
                        self.display = None;
                    }
                    CommandAnswer::Occurrence(completed) => {
                        if self.event.as_deref() != Some(completed.event_id()) {
                            return Err(ExecutionError::UnfinishedOccurrence);
                        }
                        self.event = None;
                        self.phase = self.after_event;
                    }
                    CommandAnswer::EvidenceEnded(_) => {
                        return Err(ExecutionError::UnfinishedOccurrence);
                    }
                    CommandAnswer::Personal(acquired) => {
                        let task = self
                            .personal
                            .take()
                            .ok_or(ExecutionError::UnfinishedOccurrence)?;
                        match task {
                            PersonalTask::Replaced(pending) => {
                                core.complete_activity_result(pending, &acquired)?;
                                if let Some(old) = self.pending_release.take() {
                                    core.physical().release_work(&old)?;
                                }
                                self.phase = if matches!(self.command, NativeCommand::Cancel { .. })
                                {
                                    Phase::CancelClear
                                } else {
                                    Phase::Install
                                };
                            }
                            PersonalTask::Immediate(pending) => {
                                core.complete_activity_result(pending, &acquired)?;
                                self.phase = Phase::Tail;
                            }
                            PersonalTask::CoachingStop(pending) => {
                                let done=core.complete_finish_action(pending,&acquired)?;
                                self.finish_cancelled_member(core,done)?;
                                self.phase=Phase::CoachingClose;
                            }
                            PersonalTask::EncounterStop(pending) => {
                                core.complete_finish_action(pending, &acquired)?;
                                self.phase = Phase::EncounterControlClear;
                            }
                            PersonalTask::Status(pending) => {
                                let status = pending.resume(core, &acquired)?;
                                if let Some(event) =
                                    self.complete_status(status, self.after_event)?
                                {
                                    return Ok(Progress::Occurrence(event));
                                }
                            }
                        }
                    }
                    CommandAnswer::Geometry(mut answer) => {
                        if matches!(self.phase, Phase::EvadePath) {
                            if self.check_evasion_path(core, Some(answer))? {
                                return Ok(Progress::Geometry);
                            }
                            return self.drive(core, None);
                        }
                        if matches!(self.phase, Phase::Follow) {
                            if self.follow_step(core, Some(answer))? {
                                return Ok(Progress::Geometry);
                            }
                            return self.drive(core, None);
                        }
                        if matches!(self.phase, Phase::CoachingSight | Phase::CoachingBackSight) {return self.coaching_sight(core,answer);}
                        if matches!(self.phase, Phase::ContactRoute) {
                            if self.finish_contact_route(core, answer)? {
                                return Ok(Progress::Geometry);
                            }
                            return self.drive(core, None);
                        }
                        if matches!(
                            self.phase,
                            Phase::DiscoverySight | Phase::DiscoveryReach | Phase::DiscoveryRoute
                        ) {
                            self.finish_discovery_geometry(core, answer)?;
                            return self.drive(core, None);
                        }
                        if matches!(self.phase, Phase::GuardSight) {
                            self.finish_guard_sight(core, answer)?;
                            return self.drive(core, None);
                        }
                        if matches!(self.phase, Phase::RangedPointReview) {
                            return self.finish_ranged_point_review(core, answer);
                        }
                        if matches!(self.phase, Phase::RangedSight) {
                            self.finish_ranged_sight(core, answer)?;
                            if matches!(self.phase, Phase::RangedPointReview) {
                                return Ok(Progress::Geometry);
                            }
                            return self.drive(core, None);
                        }
                        if matches!(self.phase, Phase::LearnRecordSight | Phase::LearnRecordReach) {
                            return self.record_learning_geometry(core, answer);
                        }
                        if matches!(self.phase, Phase::StorageSight) {
                            let actor = self.command.envelope().actor_id.clone();
                            return self.storage_sight(core, &actor, answer);
                        }
                        if matches!(self.phase, Phase::StorageReach) {
                            let actor = self.command.envelope().actor_id.clone();
                            return self.storage_reach(core, &actor, answer);
                        }
                        if matches!(self.phase, Phase::GatherSight) {
                            let sight = self.sight.take().ok_or(ExecutionError::Invariant)?
                                .finish(answer).map_err(|_| ExecutionError::Invariant)?;
                            let target_id=match &self.command {NativeCommand::Gather{target_id,..}|NativeCommand::Harvest{target_id,..}=>target_id,_=>return Err(ExecutionError::Invariant)};
                            if sight.seen(target_id) != Some(true) {
                                self.refuse(&ordinary.out_of_reach);
                            } else if (matches!(self.command,NativeCommand::Harvest{..}) || self.bind_gathering_permission(core)?) && self.prepare_gathering_reach(core)? {
                                return Ok(Progress::Geometry);
                            }
                            return self.drive(core, None);
                        }
                        if matches!(self.phase, Phase::GiftSight | Phase::GiftSightBack) {
                            return self.accept_gift_sight(core, answer);
                        }
                        if matches!(self.phase, Phase::GiftHearing | Phase::GiftHearingBack) {
                            return self.accept_gift_hearing(core, answer);
                        }
                        if matches!(self.phase, Phase::TeachHearing) {
                            return self.finish_teaching(core, answer);
                        }
                        if matches!(self.phase, Phase::FireSight) {
                            return self.fire_sight(core, answer);
                        }
                        if matches!(self.phase, Phase::GateSight) {
                            return self.gate_sight(core, answer);
                        }
                        if matches!(self.phase, Phase::CookSight) {
                            return self.cook_sight(core, answer);
                        }
                        if matches!(self.phase, Phase::CastSight) {
                            return self.cast_sight(core, answer);
                        }
                        if matches!(self.phase, Phase::StatusSight) {
                            let sight = self
                                .sight
                                .take()
                                .ok_or(ExecutionError::Invariant)?
                                .finish(answer)
                                .map_err(|_| ExecutionError::Invariant)?;
                            let NativeCommand::StatusEffect { target_id, .. } = &self.command
                            else {
                                return Err(ExecutionError::Invariant);
                            };
                            if sight.seen(target_id) != Some(true) {
                                self.refuse(&ordinary.out_of_reach);
                            } else {
                                self.phase = Phase::StatusReach;
                            }
                            return self.drive(core, None);
                        }
                        self.queries
                            .as_ref()
                            .ok_or(ExecutionError::Invariant)?
                            .validate_answers(&answer)
                            .map_err(|_| ExecutionError::Invariant)?;
                        match self.phase {
                            Phase::Support => {
                                let Some(point) =
                                    answer.support.pop().ok_or(ExecutionError::Invariant)?
                                else {
                                    self.refuse(&ordinary.blocked);
                                    return self.drive(core, None);
                                };
                                self.reserve(point.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
                                self.resolved = Some(point);
                                self.phase = Phase::Standing;
                            }
                            Phase::Standing => {
                                if !answer.standing.pop().ok_or(ExecutionError::Invariant)? {
                                    self.queries = None;
                                    self.refuse(&ordinary.blocked);
                                } else {
                                    self.phase = Phase::Route;
                                }
                            }
                            Phase::ApproachReach => {
                                self.approach_answer(core, answer.sight.pop().ok_or(ExecutionError::Invariant)?)?;
                                if self.queries.is_some() { return Ok(Progress::Geometry); }
                            }
                            Phase::Route => {
                                let route = answer.routes.pop().ok_or(ExecutionError::Invariant)?;
                                let route = crate::geometry::route_plan(route, &self.budget)?;
                                self.accept_ground_route(core, route, ordinary)?;
                            }
                            Phase::FeedReach => {
                                self.queries = None;
                                self.phase =
                                    if answer.sight.pop().ok_or(ExecutionError::Invariant)? {
                                        Phase::Prepared
                                    } else {
                                        Phase::FeedApproach
                                    };
                            }
                            Phase::PracticeReach => {
                                let visible = answer.sight.pop().ok_or(ExecutionError::Invariant)?;
                                self.queries = None;
                                self.practice_reach(core, visible)?;
                            }
                            Phase::ScarReach => {
                                self.queries = None;
                                if answer.sight.pop().ok_or(ExecutionError::Invariant)? {
                                    self.phase = Phase::Prepared;
                                } else {
                                    self.refuse(&ordinary.out_of_reach);
                                }
                            }
                            Phase::RespawnSupport => return self.respawn_supported(core, answer.support),
                            Phase::RespawnStanding => return self.respawn_standing(core, answer.standing),
                            Phase::CoachingReach => return self.coaching_reach(core,answer.sight.pop().ok_or(ExecutionError::Invariant)?),
                            Phase::HearthGeometry => return self.hearth_geometry(core, answer),
                            Phase::BoundaryGeometry => return self.boundary_geometry(core, answer),
                            Phase::AssemblyGeometry => return self.assembly_geometry(core, answer),
                            Phase::GateRoute => return self.gate_route(core, answer),
                            Phase::ImpactSight => return self.impact_sight(core, answer),
                            Phase::ImpactRoute => return self.impact_route(core, answer),
                            Phase::SceneryStances => return self.scenery_stances(core, answer),
                            Phase::SceneryRoute => return self.scenery_route(core, answer),
                            Phase::DropStanding => return self.finish_drop(core,
                                answer.standing.pop().ok_or(ExecutionError::Invariant)?,
                            ),
                            Phase::HearthRoutes => return self.hearth_routes(core, answer),
                            Phase::HearthNavigation => return self.hearth_navigation(core, answer),
                            Phase::GiftReach => return self.accept_gift_reach(
                                core, answer.sight.pop().ok_or(ExecutionError::Invariant)?,
                            ),
                            Phase::CastLine => return self.cast_line(core, answer),
                            Phase::CookReach => return self.cook_reach(
                                core, answer.sight.pop().ok_or(ExecutionError::Invariant)?,
                            ),
                            Phase::ContactReach => {
                                self.queries = None;
                                if answer.sight.pop().ok_or(ExecutionError::Invariant)? {
                                    if self.prepare_contact_route(core)? {
                                        return Ok(Progress::Geometry);
                                    }
                                    self.phase = Phase::Prepared;
                                } else {
                                    self.refuse(&ordinary.out_of_reach);
                                }
                            }
                            Phase::StatusReach => {
                                if !answer.sight.pop().ok_or(ExecutionError::Invariant)? {
                                    self.refuse(&ordinary.out_of_reach);
                                } else {
                                    self.phase = Phase::StatusApply;
                                }
                                self.queries = None;
                            }
                            Phase::Probe => {
                                if !answer.walking.pop().ok_or(ExecutionError::Invariant)? {
                                    self.refuse(&ordinary.unreachable);
                                } else {
                                    let point_bytes = self
                                        .resolved
                                        .as_ref()
                                        .ok_or(ExecutionError::Invariant)?
                                        .heap_bytes()
                                        .ok_or(ExecutionError::Capacity)?;
                                    self.grow_action_storage(
                                        std::mem::size_of::<SurfacePoint>()
                                            .checked_add(point_bytes)
                                            .and_then(|n| n.checked_add("approaching".len()))
                                            .ok_or(ExecutionError::Capacity)?,
                                    )?;
                                    let action =
                                        self.action.as_mut().ok_or(ExecutionError::Invariant)?;
                                    action.stage = "approaching".to_owned();
                                    action.path = vec![
                                        self.resolved
                                            .as_ref()
                                            .ok_or(ExecutionError::Invariant)?
                                            .clone(),
                                    ];
                                    self.size_action_storage()?;
                                    self.phase = Phase::Prepared;
                                }
                                self.queries = None;
                            }
                            _ => return Err(ExecutionError::Invariant),
                        }
                    }
                }
            } else if self.event.is_some() {
                return Err(ExecutionError::UnfinishedOccurrence);
            }
        }
        loop {
            if let Some(conditions) = self.conditions.as_mut() {
                let completed = match answer.take() {
                    Some(CommandAnswer::Occurrence(completed)) => Some(completed),
                    None => None,
                    Some(_) => return Err(ExecutionError::UnfinishedOccurrence),
                };
                match conditions.step(core, completed)? {
                    crate::conditions::ConditionReconcileStep::Occurrence(event) => {
                        return Ok(Progress::Occurrence(event));
                    }
                    crate::conditions::ConditionReconcileStep::Complete => {
                        self.conditions = None;
                        self.phase = if matches!(self.phase, Phase::RespawnConditions) {
                            Phase::RespawnArrival
                        } else {
                            Phase::Done
                        };
                        continue;
                    }
                }
            }
            if let Some(activation) = self.activation.as_mut() {
                let supplied = answer
                    .take()
                    .map(|answer| match answer {
                        CommandAnswer::Personal(value) => {
                            Ok(StatusActivationAnswer::Personal(value))
                        }
                        CommandAnswer::Occurrence(value) => {
                            Ok(StatusActivationAnswer::Occurrence(value))
                        }
                        CommandAnswer::EvidenceEnded(value) => {
                            Ok(StatusActivationAnswer::EvidenceEnded(value))
                        }
                        CommandAnswer::Geometry(_) | CommandAnswer::Display(_) => {
                            Err(ExecutionError::UnfinishedOccurrence)
                        }
                    })
                    .transpose()?;
                match activation.drive(core, supplied)? {
                    StatusActivationProgress::Personal => return Ok(Progress::Personal),
                    StatusActivationProgress::Occurrence(event) => {
                        return Ok(Progress::Occurrence(event));
                    }
                    StatusActivationProgress::EndEvidence => return Ok(Progress::EndEvidence),
                    StatusActivationProgress::Complete(accepted) => {
                        self.activation = None;
                        if accepted {
                            self.phase = Phase::StatusFacts;
                        } else {
                            self.refuse(&ordinary.not_applicable);
                        }
                        continue;
                    }
                }
            }
            if self.personal.is_some() {
                return Ok(Progress::Personal);
            }
            let actor_id = self.command.envelope().actor_id.clone();
            match self.phase {
                Phase::Follow | Phase::EvadePath => return Ok(Progress::Geometry),
                Phase::Start => {
                    let prior = core
                        .state
                        .physical
                        .entities
                        .get(self.actor_id())
                        .and_then(|entity| entity.actor.as_ref())
                        .and_then(|actor| actor.action.as_ref());
                    self._reservation.resize(
                        self._reservation
                            .bytes()
                            .checked_add(prior.map_or(0, |action| action.id.len()))
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    self.before_action_id = prior.map(|action| action.id.clone());

                    // At most the current result and its immediate personal
                    // completion copy coexist here. Other owners fund their
                    // own history/receipt before-images before cloning them.
                    self.reserve(
                        ordinary
                            .maximum_message_bytes()
                            .and_then(|n| n.checked_mul(2))
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    let meter = core
                        .journal
                        .meters
                        .begin(core.state.installed.work_policy.policy().group)?;
                    self.meter = Some(meter);
                    let input_bytes = u64::try_from(self.canonical().encode_utf16().count())
                        .ok()
                        .and_then(|n| n.checked_mul(3))
                        .ok_or(ExecutionError::Capacity)?;
                    core.journal
                        .meters
                        .charge(&[(WorkUnit::InputBytes, input_bytes)])?;
                    if !self.options.native_controller && self.preparation_mode.is_none() {
                        if let Some(record) = core.state.commands.get(&self.command.envelope().id) {
                            if record.receipt.digest.as_str() == self.canonical() {
                                self.reserve(
                                    record
                                        .receipt
                                        .outcome
                                        .heap_bytes()
                                        .ok_or(ExecutionError::Capacity)?,
                                )?;
                                let mut result = record.receipt.outcome.clone();
                                result.code = "duplicate".to_owned();
                                self.outcome = Some(result);
                                self.duplicate = true;
                                self.phase = Phase::Done;
                                continue;
                            }
                            self.refuse(&ordinary.idempotency_conflict);
                            continue;
                        }
                    }
                    // Immediate social choices preview with existing work left
                    // alone. Handover still cannot become a queued plan step.
                    if let Some(mode) = self.preparation_mode
                        && (matches!(
                            self.command,
                            NativeCommand::Respawn { .. } | NativeCommand::Cancel { expected_action_id: None, .. } | NativeCommand::WithdrawAttempt { .. }
                                | NativeCommand::ConfirmFinalBlow { .. }
                                | NativeCommand::Equipment { .. }
                                | NativeCommand::Drop { .. } | NativeCommand::TransferItem { .. } | NativeCommand::TransferStock {..}
                                | NativeCommand::PracticeShot { .. }
                        ) || matches!(self.command, NativeCommand::Handover { .. })
                            && mode != super::WorkTransitionMode::Continue)
                    {
                        self.reserve(128)?;
                        self.outcome = Some(outcome(
                            false,
                            "invalid-plan",
                            "Only supported native physical work can be queued.",
                        ));
                        self.phase = Phase::Done;
                        continue;
                    }
                    if matches!(self.command, NativeCommand::DescriptiveAct { .. }) {
                        return self.stage_descriptive_act(core).map(Progress::Occurrence);
                    }
                    if let Some(problem) =
                        actor_problem(core, &self.command, self.options.native_controller)?
                    {
                        self.outcome = Some(problem);
                        self.phase = Phase::Done;
                        continue;
                    }
                    if self
                        .options
                        .trip
                        .as_ref()
                        .is_some_and(|t| t.active.is_some())
                    {
                        let selection =
                            self.options.trip.take().ok_or(ExecutionError::Invariant)?;
                        let action_id = selection.active.ok_or(ExecutionError::Invariant)?;
                        let crate::geometry::GuardedRoutePlan(
                            RoutePlan::Reached { path, .. },
                            mut guard,
                        ) = selection.plan
                        else {
                            return Err(ExecutionError::Invariant);
                        };
                        let action = core
                            .state
                            .physical
                            .entities
                            .get(&actor_id)
                            .and_then(|e| e.actor.as_ref())
                            .and_then(|a| a.action.as_ref())
                            .filter(|a| a.id == action_id && a.can_compare_routes())
                            .ok_or(ExecutionError::Invariant)?;
                        if let Some(index) = selection.work_candidate {
                            core.physical().select_work_approach(&actor_id, &action_id, index, &path)?;
                        } else {
                            guard.resize(guard.bytes() + action.stage.len())?;
                            let update = crate::state::FundedActionRoute::from_storage(
                                crate::execution::ActionRouteWrite {
                                    path,
                                    navigation: None,
                                    stage: action.stage.clone(),
                                    replans: action.replans,
                                },
                                guard,
                                &self.budget,
                            )?;
                            core.physical().replace_action_route(&actor_id, &action_id, update)?;
                        }
                        core.physical().set_route_decision(
                            &actor_id,
                            &action_id,
                            selection.avoid,
                            None,
                        )?;
                        let mut result = ordinary.accepted.outcome(true);
                        result.action_id = Some(action_id);
                        self.outcome = Some(result);
                        self.phase = Phase::Done;
                        continue;
                    }
                    if let NativeCommand::Express{verb,target,envelope}=&self.command{
                        let candidate=crate::host::CandidateKey{id:self.binding.candidate_id,base_cut:self.binding.base_cut,generation:self.binding.generation};
                        self.expression=Some(Box::new(crate::response::expression::ExpressionCursor::new(core,&envelope.actor_id,None,verb,target.as_deref(),true,self.options.preview,candidate,&self.budget)?));
                        self.phase=Phase::Expression;
                        return self.advance_expression(core,None);
                    }
                    if matches!(self.command, NativeCommand::Respawn { .. }) {
                        return self.start_respawn(core);
                    }
                    if self.typed_plan_mode.is_some() {
                        return self.prepare_typed_walk(core);
                    }
                    if self.chosen_contact.is_some() && matches!(self.command, NativeCommand::Strike { .. }) {
                        if self.start_discovery(core)? {
                            return Ok(Progress::Geometry);
                        }
                        continue;
                    }
                    if self.command.discovery_only()
                        && !(self.options.native_controller
                            && self.preparation_mode.is_none()
                            && matches!(self.command, NativeCommand::Strike { .. }))
                    {
                        if self.preparation_mode.is_none() {
                            return Err(ExecutionError::UnsupportedFamily);
                        }
                        if self.start_discovery(core)? {
                            return Ok(Progress::Geometry);
                        }
                        continue;
                    }
                    match &self.command {
                        NativeCommand::Handover { .. } => {
                            if self.start_gift(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::LearnRecord { .. } => {
                            if let Some(progress) = self.start_record_learning(core, &actor_id)? {
                                return Ok(progress);
                            }
                        }
                        NativeCommand::Coaching {..} => return self.begin_coaching(core),
                        NativeCommand::Teach { .. } => {
                            if self.start_teaching(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::InspectInventory { world:Some(selected), .. } if crate::install::owned_by(&core.state.physical,&core.state.installed.retained,&actor_id,&selected.root)?.is_some() => {
                            if selected.after.is_some(){self.refuse_inspection()?;}else{let container=selected.root.clone();self.inspect_possessions(core,&actor_id,&container)?;}
                        }
                        NativeCommand::InspectInventory { world: Some(_), .. } => {
                            if self.start_storage_access(core, &actor_id)? { return Ok(Progress::Geometry); }
                        }
                        NativeCommand::InspectInventory { selected: Some(_), .. } => {
                            if let Some(event) = self.inspect_item(core, &actor_id)? {
                                return Ok(Progress::Occurrence(event));
                            }
                        }
                        NativeCommand::WithdrawAttempt { attempt_id, .. } => {
                            let result = crate::plans::withdraw_attempt(
                                core,
                                &actor_id,
                                attempt_id,
                                &self.budget,
                            )?;
                            let (outcome, storage) = result.into_parts();
                            self._reservation.merge(storage)?;
                            self.phase = if outcome.ok { Phase::Tail } else { Phase::Done };
                            self.outcome = Some(outcome);
                        }
                        NativeCommand::Evade { .. } => {
                            if self.prepare_evasion(core)? && self.check_evasion_path(core, None)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::Move { goal: MoveGoal::Approach(_), .. } => {
                            self.begin_approach_move(core)?;
                            if self.queries.is_some() { return Ok(Progress::Geometry); }
                        }
                        NativeCommand::Move { goal: MoveGoal::Point(destination), .. } => {
                            if ![destination.x, destination.y, destination.z]
                                .iter()
                                .all(|n| n.is_finite())
                            {
                                self.refuse(&ordinary.blocked);
                                continue;
                            }
                            let actor = core
                                .state
                                .physical
                                .entities
                                .get(&actor_id)
                                .ok_or(ExecutionError::MissingActor)?;
                            if crate::reception::vision_parameters(&core.state.installed, actor)
                                .radius
                                == 0.0
                                && crate::spatial::distance(
                                    actor
                                        .world_position()
                                        .ok_or(ExecutionError::InvalidPosition)?,
                                    destination.point(),
                                ) > 1.0
                            {
                                self.refuse(&ordinary.unsupported_navigation);
                                continue;
                            }
                            let point = destination.point();
                            let surface_id = destination.surface_id.clone();
                            let scope = self.planning_scope(core)?;
                            let query = self.question(core, Phase::Support)?;
                            query.routing = scope;
                            query.planning_support = true;
                            query.support.push(SupportQuery {
                                    point,
                                    surface_id: Some(surface_id),
                                    relative: None,
                                });
                            return Ok(Progress::Geometry);
                        }
                        NativeCommand::Monitor { category, envelope } => {
                            let rule = installed.observation_rules.value().monitor.as_ref();
                            let choice = super::monitor_category(&installed, category);
                            let owned = crate::plans::visual_monitor::owns_step(core.state, &self.command);
                            let Some((rule, choice, name)) =
                                rule.zip(choice).zip(envelope.purpose.as_ref()).map(|((rule, choice), name)| (rule, choice, name))
                                    .filter(|_| owned || self.preparation_mode.is_some())
                            else {
                                self.refuse(rule.map_or(&ordinary.not_applicable, |rule| &rule.unavailable));
                                continue;
                            };
                            let Some((action, storage)) = crate::plans::visual_monitor::prepare(
                                core.state, &actor_id, category, &self.budget,
                            )? else {
                                self.refuse(&rule.unavailable);
                                continue;
                            };
                            let view_storage = self.budget.reserve(
                                name.storage_bytes() + choice.label.storage_bytes()
                                    + rule.category_detail.len() * 2
                                    + std::mem::size_of::<crate::activity::ActivityFact>(),
                            )?;
                            self.view = Some(ActivityView {
                                name: name.clone(),
                                facts: vec![crate::activity::ActivityFact {
                                    name: rule.category_detail.clone().into(),
                                    value: crate::activity::ActivityDetail::Scalar(
                                        crate::activity::ActivityScalar::String(choice.label.clone()),
                                    ),
                                    critical: true,
                                    sentence: None,
                                }],
                                actor: None,
                                target: None,
                                tool: None,
                                children: None,
                                result: None,
                            });
                            self.view_reservation = Some(view_storage);
                            self.action = Some(action);
                            self.action_storage = Some(storage);
                            self.phase = Phase::Prepared;
                        }
                        NativeCommand::Cancel {
                            expected_action_id,
                            dismiss_review,
                            ..
                        } => {
                            if *dismiss_review {
                                // The application owns the pending review. Record
                                // its accepted dismissal without stopping physical work.
                                self.reserve(128)?;
                                self.outcome = Some(outcome(
                                    true,
                                    "cancelled",
                                    "Attack preparation cancelled.",
                                ));
                                self.phase = Phase::Done;
                                continue;
                            }
                            let current = core
                                .state
                                .physical
                                .entities
                                .get(&actor_id)
                                .and_then(|e| e.actor.as_ref())
                                .and_then(|a| a.action.as_ref());
                            if expected_action_id
                                .as_ref()
                                .is_some_and(|expected| current.is_none_or(|a| &a.id != expected))
                            {
                                self.refuse(&ordinary.stale_action);
                                continue;
                            }
                            if self.preparation_mode.is_some() {
                                let agency = core.state.physical.entities.get(&actor_id)
                                    .and_then(|entity| entity.actor.as_ref()).map(|actor| &actor.agency);
                                let can_stop_plan = expected_action_id.is_none() && current.is_none()
                                    && agency.is_some_and(|agency| {
                                        agency.suspended_plan().is_some() || agency.plan.as_ref().is_some_and(|plan| {
                                            matches!(plan.status, crate::plans::PlanStatus::Active | crate::plans::PlanStatus::Blocked)
                                        })
                                    });
                                if current.is_some_and(|action| action.kind != "status-effect") || can_stop_plan {
                                    self.outcome = Some(ordinary.stopped.outcome(true));
                                    self.phase = Phase::Done;
                                } else {
                                    self.refuse(&ordinary.cannot_cancel);
                                }
                                continue;
                            }
                            if let Some(episode) = current.and_then(|action| action.coaching_episode_id.as_deref()) {
                                self.reserve(episode.len())?;
                                let episode = episode.to_owned();
                                core.physical().end_coaching(&episode)?;
                                self.closing_feedback = Some(episode);
                                self.outcome = Some(ordinary.stopped.outcome(true));
                                self.phase = Phase::CoachingClose;
                            } else {
                                self.phase = Phase::Interrupt;
                            }
                        }
                        NativeCommand::EncounterPreference { .. } => {
                            self.prepare_encounter_control(core)?;
                        }
                        NativeCommand::ConfirmFinalBlow { permission, .. } => {
                            use crate::contact::review;
                            let state = &*core.state;
                            let Some(rule) = state.installed.body_policy.as_ref()
                                .and_then(|body| body.value().lethal_attack_review.as_ref())
                            else {
                                self.refuse(&ordinary.not_applicable);
                                continue;
                            };
                            let target_id = permission.target_id();
                            let source = state.physical.entities.get(&actor_id);
                            let target = state.physical.entities.get(target_id);
                            let exact_lives = source.zip(target).is_some_and(|(source, target)| {
                                source.id != target.id && permission.valid_for_source(source)
                                    && permission.names_target(target)
                                    && review::downed_target(&state.installed, target)
                            });
                            let current_sight = crate::reception::CurrentBodyReadScope::prepare(
                                &state.reception, &state.physical.entities, &state.installed,
                                &state.experience, &crate::worlds::InstalledEvidenceMeaning, &actor_id,
                            ).ok().flatten().and_then(|scope| scope.witnessed_location(target_id).ok().flatten())
                                .is_some();
                            if exact_lives && current_sight {
                                let target_id = target_id.to_owned();
                                let source_life = source.and_then(crate::state::Entity::physical_life)
                                    .ok_or(ExecutionError::MissingActor)?;
                                self.discovery_result(true, "final-blow-confirmed", &rule.confirmed_text)?;
                                core.physical().approve_final_blow(&target_id, &actor_id, source_life)?;
                            } else {
                                self.refuse(&ordinary.not_applicable);
                            }
                        }
                        NativeCommand::Feed { .. } => {
                            if self.prepare_feeding(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::Harvest{..}=>{if self.prepare_harvest(core)?{return Ok(Progress::Geometry);}}
                        NativeCommand::Gather { .. } => {
                            if let Some(approaching) = self.reused_learned_approach.take() {
                                self.discovery_approaching = approaching;
                                self.discovery_starts_work = true;
                                self.phase = Phase::Choice;
                            } else if self.prepare_gathering(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::Pickup { .. } => {
                            if self.prepare_pickup(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::Fish { .. } => {
                            if self.prepare_cast(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::OperateGate { .. } => {
                            if self.prepare_gate_sight(core)? { return Ok(Progress::Geometry); }
                        }
                        NativeCommand::ImpactBoundary { .. } => {
                            if self.prepare_impact(core)? { return Ok(Progress::Geometry); }
                        }
                        NativeCommand::Construction { .. } => {
                            if self.prepare_boundary(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::PlaceHearth { .. } => {
                            if self.prepare_hearth(core)? { return Ok(Progress::Geometry); }
                        }
                        NativeCommand::WorkScenery { .. } => {
                            if self.prepare_scenery(core)? { return Ok(Progress::Geometry); }
                        }
                        NativeCommand::PlaceAssembly { .. } => {
                            if self.prepare_assembly(core)? { return Ok(Progress::Geometry); }
                        }
                        NativeCommand::Respawn { .. } => return Err(ExecutionError::Invariant),
                        NativeCommand::TreatScar { .. } => {
                            if self.prepare_scar_treatment(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::TreatInjury { .. } => self.prepare_injury_treatment(core)?,
                        NativeCommand::TendFire { .. } => {
                            if let Some(approaching) = self.reused_learned_approach.take() {
                                self.discovery_approaching = approaching;
                                self.discovery_starts_work = true;
                                self.phase = Phase::Choice;
                            } else if self.prepare_fire(core)? { return Ok(Progress::Geometry); }
                        }
                        NativeCommand::Craft { .. } => self.prepare_craft(core)?,
                        NativeCommand::Cook { .. } => {
                            if let Some(approaching) = self.reused_learned_approach.take() {
                                // All physical facts match the successful ordinary
                                // preview in the same private candidate.
                                self.discovery_approaching = approaching;
                                self.discovery_starts_work = true;
                                self.phase = Phase::Choice;
                            } else if self.prepare_cook(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::Eat { .. } => {
                            if let Some(event) = self.eat(core, &actor_id)? {
                                return Ok(Progress::Occurrence(event));
                            }
                        }
                        NativeCommand::Drop { .. } => {
                            if self.prepare_drop(core, &actor_id)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::TransferStock {request,..} => {
                            match request.endpoint(core.state, &actor_id) {
                                Err(error)=>self.refuse_arrangement(error)?,
                                Ok(Some(_))=>{if self.start_storage_access(core,&actor_id)? {return Ok(Progress::Geometry);}}
                                Ok(None)=>{if let Some(event)=self.transfer_item(core,&actor_id)?{return Ok(Progress::Occurrence(event));}}
                            }
                        }
                        NativeCommand::TransferItem { selection, .. } if selection.world_storage.is_some() => {
                            if self.start_storage_access(core, &actor_id)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::TransferItem { .. } => {
                            if let Some(event) = self.transfer_item(core, &actor_id)? {
                                return Ok(Progress::Occurrence(event));
                            }
                        }
                        NativeCommand::Equipment { .. } => {
                            if let Some(event) = self.apply_equipment(core, &actor_id)? {
                                return Ok(Progress::Occurrence(event));
                            }
                        }
                        NativeCommand::Strike { .. } => {
                            if self.prepare_natural_contact(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::Follow { .. } => {
                            if self.prepare_follow(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::Guard { .. } => {
                            if self.prepare_guard(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::Ranged { intent: super::RangedIntent::Start { .. }, .. } => {
                            if self.prepare_ranged_start(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::Ranged { .. } => return self.begin_ranged_release(core),
                        NativeCommand::ReleaseStrike { .. } => return self.begin_melee_release(core),
                        NativeCommand::PracticeShot { .. } => {
                            if self.prepare_practice_shot(core)? {
                                return Ok(Progress::Geometry);
                            }
                        }
                        NativeCommand::InspectInventory { selected: None, .. } => {
                            self.inspect_possessions(core,&actor_id,&actor_id)?;
                        }
                        NativeCommand::StatusEffect { .. } => self.phase = Phase::Deactivate,
                        NativeCommand::Express { .. } | NativeCommand::DescriptiveAct { .. } => return Err(ExecutionError::Invariant),
                        NativeCommand::Say { .. } => self.phase = Phase::Speech,
                    }
                }
                Phase::StoragePage => return self.storage_occurrence(core, &actor_id),
                Phase::RespawnSupport | Phase::RespawnStanding
                | Phase::StorageSight | Phase::StorageReach | Phase::LearnRecordSight | Phase::LearnRecordReach | Phase::ScarReach | Phase::PracticeReach | Phase::GuardSight | Phase::RangedSight | Phase::RangedPointReview | Phase::RangedRelease | Phase::MeleeRelease => {
                    return Err(ExecutionError::Invariant);
                }
                Phase::Standing => {
                    let body = core
                        .state
                        .physical
                        .entities
                        .get(&actor_id)
                        .ok_or(ExecutionError::MissingActor)?
                        .travel_body_profile()
                        .into_owned();
                    let point = self
                        .resolved
                        .as_ref()
                        .ok_or(ExecutionError::Invariant)?
                        .clone();
                    let scope = self.queries.take().ok_or(ExecutionError::Invariant)?.routing;
                    let query = self.question(core, Phase::Standing)?;
                    query.routing = scope;
                    query.standing
                        .push(StandingQuery { point, body });
                    return Ok(Progress::Geometry);
                }
                Phase::FeedApproach => {
                    self.prepare_interaction_route(core)?;
                    if matches!(self.phase, Phase::Done) {
                        continue;
                    }
                    return Ok(Progress::Geometry);
                }
                Phase::Route => {
                    // The successful standing check belongs to this same
                    // command candidate. No observation changed in between.
                    let standing_scope = self.queries.take().map(|queries| queries.routing);
                    let NativeCommand::Move { goal: MoveGoal::Point(destination), .. } = &self.command else {
                        return Err(ExecutionError::Invariant);
                    };
                    let actor = core
                        .state
                        .physical
                        .entities
                        .get(&actor_id)
                        .ok_or(ExecutionError::MissingActor)?;
                    let from = actor
                        .supported_position()
                        .ok_or(ExecutionError::InvalidPosition)?;
                    let in_reach = from.surface_id == destination.surface_id
                        && crate::spatial::distance(from.point(), destination.point())
                            <= core.state.installed.movement_settings.arrival_tolerance;
                    // This storage follows the actual pending action into its
                    // entity slot; a cursor's own guard cannot fund accepted buffers.
                    let base_bytes = self
                        .command
                        .envelope()
                        .id
                        .len()
                        .checked_add(destination.heap_bytes().ok_or(ExecutionError::Capacity)?)
                        .and_then(|n| n.checked_add("move".len() + "approaching".len()))
                        .ok_or(ExecutionError::Capacity)?;
                    self.action_storage = Some(self.budget.reserve(base_bytes)?);
                    let mut action = Action::movement(
                        self.command.envelope().id.clone(),
                        destination.clone(),
                        Vec::new(),
                        !in_reach,
                        None,
                        None,
                    );
                    if let NativeCommand::Move { preference, envelope, .. } = &self.command {
                        use crate::state::RouteConcern;
                        action.avoid_exposure = matches!(preference, Some(RoutePreference::Avoid));
                        action.route_concern = match preference {
                            Some(RoutePreference::Compare) => Some(RouteConcern::Requested),
                            None if !in_reach
                                && envelope.human_initiated != Some(true)
                                && self.options.native_movement.is_none()
                                && self.options.trip.is_none()
                                && crate::plans::review_timing::appointment(
                                    core.state, actor, destination.physical(),
                                ).is_some() => Some(RouteConcern::Appointment),
                            _ => None,
                        };
                    }
                    self.action = Some(action);
                    if let Some(selection) = self.options.trip.take() {
                        self.action
                            .as_mut()
                            .ok_or(ExecutionError::Invariant)?
                            .avoid_exposure = selection.avoid;
                        self.accept_ground_route(core, selection.plan, ordinary)?;
                        continue;
                    }
                    if let Some(route) = self.options.native_movement.as_mut()
                        .and_then(|movement| movement.prepared.take())
                    {
                        self.accept_ground_route(core, route, ordinary)?;
                        continue;
                    }
                    if in_reach {
                        self.phase = Phase::Prepared;
                        continue;
                    }
                    if let Some(route) = self
                        .options
                        .native_movement
                        .as_ref()
                        .and_then(|native| native.route.as_ref())
                    {
                        let path_bytes = route.path.heap_bytes().ok_or(ExecutionError::Capacity)?;
                        self.grow_action_storage(path_bytes)?;
                        let route = self
                            .options
                            .native_movement
                            .as_ref()
                            .and_then(|native| native.route.as_ref())
                            .ok_or(ExecutionError::Invariant)?;
                        self.action.as_mut().ok_or(ExecutionError::Invariant)?.path =
                            route.path.clone();
                        self.phase = Phase::Prepared;
                        continue;
                    }
                    let body = actor.travel_body_profile().into_owned();
                    let to = self
                        .resolved
                        .as_ref()
                        .ok_or(ExecutionError::Invariant)?
                        .clone();
                    if crate::reception::vision_parameters(&core.state.installed, actor).radius
                        == 0.0
                    {
                        if crate::spatial::distance(from.point(), to.point())
                            > installed.movement.direct_probe_max_distance()
                            || self
                                .action
                                .as_ref()
                                .is_some_and(|a| a.avoid_exposure || a.route_concern.is_some())
                                && !installed.geometry.travel.dry_leg(&from, &to)
                        {
                            self.refuse(&ordinary.unreachable);
                            continue;
                        }
                        self.question(core, Phase::Probe)?
                            .walking
                            .push(WalkingSegment { from, to, body });
                    } else {
                        let scope = match standing_scope {
                            Some(scope) => scope,
                            None => self.planning_scope(core)?,
                        };
                        let avoid = self.action.as_ref().is_some_and(|a| a.avoid_exposure);
                        let query = self.question(core, Phase::Route)?;
                        query.avoid_exposure = avoid;
                        query.routing = scope;
                        query.routes
                            .push(RouteQuery::Surface { from, to, body });
                    }
                    return Ok(Progress::Geometry);
                }
                Phase::TypedPlan => return self.typed_walk_step(core, None),
                Phase::Prepared => {
                    if let (Some(action), Some(storage)) = (&mut self.action, &mut self.action_storage) {
                        action.bind_site(core.state, storage)?;
                    }
                    if core
                        .state
                        .physical
                        .entities
                        .get(&actor_id)
                        .and_then(|e| e.actor.as_ref())
                        .and_then(|a| a.action.as_ref())
                        .is_some_and(|a| {
                            a.kind == "status-effect"
                                && !core
                                    .state
                                    .installed
                                    .status_policy
                                    .definitions
                                    .iter()
                                    .any(|d| {
                                        Some(d.id.as_str()) == a.definition_id.as_deref()
                                            && d.interrupt_on.iter().any(|r| r == "new-action")
                                    })
                        })
                    {
                        self.refuse(&ordinary.cannot_interrupt);
                        continue;
                    }
                    // A placement preview reaches the same geometry, grant, and
                    // replacement checks without publishing a made-up action ID.
                    if self.options.preview && matches!(self.command, NativeCommand::Construction { .. }) {
                        self.outcome = Some(crate::assembly::construction::copy().available.outcome(true));
                        self.phase = Phase::Done;
                        continue;
                    }
                    if self.options.preview && matches!(self.command, NativeCommand::PlaceHearth { .. }) {
                        self.outcome.get_or_insert_with(|| crate::hearth::messages().available.outcome(true));
                        self.phase = Phase::Done;
                        continue;
                    }
                    if self.options.preview && matches!(self.command, NativeCommand::PlaceAssembly { .. }) {
                        self.outcome = Some(self.assembly_ready(core)?);
                        self.phase = Phase::Done;
                        continue;
                    }
                    if let Some(native) = &self.options.native_movement {
                        let actor = core
                            .state
                            .physical
                            .entities
                            .get(&actor_id)
                            .ok_or(ExecutionError::MissingActor)?;
                        let animal = actor
                            .animal
                            .as_ref()
                            .ok_or(ExecutionError::UnsupportedFamily)?;
                        let episode = animal.episode.as_ref();
                        let (pin, locomotion) = match native.binding.mode {
                            crate::native_response::LocomotionMode::Travel => {
                                (&animal.profile, crate::native_controller::foraging::travel_locomotion(
                                    &core.state.installed, actor, core.state.physical.header.sim_time,
                                ).unwrap_or(animal.locomotion.as_str()))
                            }
                            crate::native_response::LocomotionMode::Escape => {
                                let e = episode.ok_or(ExecutionError::Invariant)?;
                                (&e.profile_pin, e.locomotion.as_str())
                            }
                        };
                        if !self.options.native_controller
                            || native.binding.profile != *pin
                            || native.binding.locomotion != locomotion
                            || matches!(
                                native.binding.mode,
                                crate::native_response::LocomotionMode::Escape
                            ) && episode.is_none_or(|e| {
                                native.binding.episode_id.as_deref() != Some(e.id.as_str())
                                    || native.binding.generation != Some(e.proposal_generation)
                            })
                        {
                            self.refuse(&ordinary.stale_native_movement);
                            continue;
                        }
                        let extra = native
                            .binding
                            .heap_bytes()
                            .ok_or(ExecutionError::Capacity)?;
                        let storage = self
                            .action_storage
                            .as_mut()
                            .ok_or(ExecutionError::Invariant)?;
                        storage.resize(
                            storage
                                .bytes()
                                .checked_add(extra)
                                .ok_or(ExecutionError::Capacity)?,
                        )?;
                        self.action
                            .as_mut()
                            .ok_or(ExecutionError::Invariant)?
                            .native_locomotion = Some(native.binding.clone());
                    }
                    self.size_action_storage()?;
                    if self.preparation_mode.is_some() {
                        self.phase = Phase::Choice;
                        continue;
                    }
                    core.physical().settle_entity(&actor_id)?;
                    self.materialized = true;
                    self.phase = Phase::RecordPrepared;
                }
                Phase::Choice => {
                    if self.preparation_mode == Some(super::WorkTransitionMode::Continue)
                        && (self.action.is_some() || self.discovery_starts_work)
                    {
                        let message = "Starting this activity requires choosing how to replace or pause the current work.";
                        self.reserve(message.len() + "work-transition".len())?;
                        self.outcome = Some(outcome(false, "work-transition", message));
                        self.phase = Phase::Done;
                        continue;
                    }
                    if self.needs_display(core)? {
                        return Ok(Progress::Display);
                    }
                    let (view, storage) = self.take_prepared_view(ordinary)?;
                    if let Some(confirmation) = self.strike_confirmation.take() {
                        use crate::contact::review::ReviewControl;
                        let (permission, custody) = *confirmation;
                        let ranged = matches!(self.command, NativeCommand::Ranged { .. });
                        let control = if self.timed_begin() {
                            ReviewControl::Prepare { ranged }
                        } else if matches!(
                            self.command,
                            NativeCommand::Ranged { intent: RangedIntent::Release { .. }, .. }
                        ) {
                            ReviewControl::ReleaseShot
                        } else {
                            ReviewControl::Attack { ranged }
                        };
                        let offered = crate::contact::StrikeReviewOffer::new(
                            permission, custody, view, storage, &core.state.installed, control,
                        )?;
                        self.reserve(offered.description.len() + "lethal-review-required".len())?;
                        self.outcome = Some(outcome(
                            false, "lethal-review-required", &offered.description,
                        ));
                        self.strike_review = Some(Box::new(offered));
                        self.phase = Phase::Done;
                        continue;
                    }
                    let problem = crate::activity::check_activity_start(
                        &core.state.activity,
                        &core.state.physical.entities,
                        &self.command,
                        view,
                        storage,
                        core.state.physical.header.sim_time,
                    )
                    .map_err(ExecutionError::Activity)?;
                    let (ok, code, message) = match &problem {
                        Some(problem) => (false, "experience-capacity", problem.message()),
                        None => (
                            true,
                            "available",
                            "Current prerequisites are available; execution rechecks them.",
                        ),
                    };
                    self.reserve(code.len() + message.len())?;
                    self.outcome = Some(outcome(ok, code, message));
                    self.phase = Phase::Done;
                }
                Phase::RecordPrepared => {
                    if !self.source_scope_started {
                        self.exposure = super::exposure::CommandExposure::prepare(
                            core,
                            &self.command,
                            &self.budget,
                        )?;
                    }
                    self.begin_source_scope(core)?;
                    if self.needs_display(core)? {
                        return Ok(Progress::Display);
                    }
                    if !self.options.native_controller {
                        let (view, view_guard) = self.take_prepared_view(ordinary)?;
                        let id = core
                            .journal
                            .activity
                            .begin(
                                &mut core.state.activity,
                                &core.state.physical.entities,
                                &self.command,
                                &self.command.envelope().id,
                                view,
                                view_guard,
                                core.state.physical.header.sim_time,
                                activity_parent(&core.state.physical.entities, &self.command),
                            )
                            .map_err(ExecutionError::Activity)?;
                        self.activity_id = Some(id);
                    }
                    // Saved IDs are bounded by MAX_SAFE_INTEGER (16 decimal
                    // digits). Admission precedes allocation and the retained copy.
                    self.grow_action_storage("action-".len() + 16)?;
                    let action_id = core.physical().allocate("action")?.id;
                    if self.action.as_ref().is_some_and(Action::is_projectile_action) {
                        self.grow_action_storage(action_id.len() + ":projectile".len())?;
                        let action = self.action.as_mut().ok_or(ExecutionError::Invariant)?;
                        action.ranged.as_mut().ok_or(ExecutionError::Invariant)?.reservation_id =
                            crate::projectile::hold_id(&action_id);
                    }
                    self.action.as_mut().ok_or(ExecutionError::Invariant)?.id = action_id.clone();
                    self.size_action_storage()?;
                    if let Some(lesson)=self.action.as_ref().and_then(|a|a.coaching_episode_id.as_ref()){
                        let mut episode=core.state.physical.coaching.records.get(lesson).cloned().ok_or(ExecutionError::Invariant)?;
                        episode.actions.insert(actor_id.clone(),action_id.clone());
                        if episode.actions.len()==2 {episode.started_at=Some(core.state.physical.header.sim_time);}
                        core.physical().put_coaching(lesson,Some(episode))?;
                    }
                    if let Some(id) = &self.activity_id {
                        core.journal
                            .activity
                            .bind_action(&mut core.state.activity, &actor_id, id, &action_id)
                            .map_err(ExecutionError::Activity)?;
                    }
                    self.phase = Phase::Interrupt;
                }
                Phase::Interrupt => {
                    if !self.materialized {
                        core.physical().settle_entity(&actor_id)?;
                        self.materialized = true;
                    }
                    let reason = if matches!(self.command, NativeCommand::Cancel { .. }) {
                        "voluntary"
                    } else {
                        "new-action"
                    };
                    let installed = std::sync::Arc::clone(&core.state.installed);
                    if let Some(definition) =
                        installed.status_policy.definitions.get(self.interrupt_at)
                    {
                        self.interrupt_at += 1;
                        if definition.interrupt_on.iter().any(|r| r == reason) {
                            let status =
                                core.deactivate_status(&actor_id, &definition.id, reason)?;
                            if let Some(event) = self.complete_status(status, Phase::Interrupt)? {
                                return Ok(Progress::Occurrence(event));
                            }
                        }
                        continue;
                    }
                    if core
                        .state
                        .physical
                        .entities
                        .get(&actor_id)
                        .and_then(|e| e.actor.as_ref())
                        .and_then(|a| a.action.as_ref())
                        .is_some_and(|a| a.kind == "status-effect")
                    {
                        self.refuse(if reason == "voluntary" {
                            &ordinary.cannot_cancel
                        } else {
                            &ordinary.cannot_interrupt
                        });
                        continue;
                    }
                    self.phase = if matches!(self.command, NativeCommand::Cancel { .. }) {
                        Phase::CancelEnd
                    } else {
                        Phase::Replace
                    };
                }
                Phase::Replace | Phase::CancelEnd => {
                    if !self.source_scope_started {
                        self.exposure = super::exposure::CommandExposure::prepare(
                            core,
                            &self.command,
                            &self.budget,
                        )?;
                    }
                    self.begin_source_scope(core)?;
                    let cancelling = matches!(self.phase, Phase::CancelEnd);
                    let old = core
                        .state
                        .physical
                        .entities
                        .get(&actor_id)
                        .and_then(|e| e.actor.as_ref())
                        .and_then(|a| a.action.as_ref())
                        .map(|a| a.id.clone());
                    if let Some(old) = old {
                        core.end_active_contact(&actor_id, &old)?;
                        crate::combat_encounters::end_owned(core, &actor_id, &old)?;
                        if !cancelling {
                            core.physical().release_work(&old)?;
                        }
                        let result = if cancelling {
                            &ordinary.cancelled_by_choice
                        } else {
                            &ordinary.cancelled_replaced
                        }
                        .outcome(false);
                        if let Some(pending) = core
                            .journal
                            .activity
                            .prepare_end(
                                &mut core.state.activity,
                                &actor_id,
                                &old,
                                result,
                                core.state.physical.header.sim_time,
                                &ordinary.before_attempt_facts,
                                &installed.retained.items,
                            )
                            .map_err(ExecutionError::Activity)?
                        {
                            self.personal = Some(PersonalTask::Replaced(pending));
                            if cancelling {
                                self.pending_release = Some(old);
                            }
                            continue;
                        }
                        if cancelling {
                            core.physical().release_work(&old)?;
                        }
                    }
                    self.phase = if cancelling {
                        Phase::CancelClear
                    } else {
                        Phase::Install
                    };
                }
                Phase::Install => {
                    let action = self.action.take().ok_or(ExecutionError::Invariant)?;
                    let action_id = action.id.clone();
                    let construction = action.is_placing_hearth() || action.is_placing_assembly();
                    let operate_gate = action.is_operating_gate();
                    let structural_impact = action.is_structural_impact();
                    let building_boundary = action.is_constructing();
                    let projectile = action.is_projectile_action();
                    let manufacturing = action.is_manufacturing();
                    let treating = action.is_treating_injury();
                    let guard_heading = action.guard.as_ref().map(|guard| guard.facing);
                    let evasion_repeat = action.evasion.as_ref().map(|evasion| evasion.repeat_at);
                    let monitor = action.is_visual_monitor();
                    if action.is_cooking() && !self.admit_cook_record(core, &actor_id, &action)? {
                        continue;
                    }
                    core.physical().replace_action(
                        &actor_id,
                        Some(crate::state::FundedAction::from_storage(
                            action,
                            self.action_storage
                                .take()
                                .ok_or(ExecutionError::Invariant)?,
                            &self.budget,
                        )?),
                        ActionWrite {
                            generation: PlanGenerationWrite::Advance,
                            behavior: Some(false),
                        },
                    )?;
                    if manufacturing && !self.admit_craft_record(core, &actor_id, &action_id)? {
                        continue;
                    }
                    if guard_heading.is_some() && !self.equip_guard(core)? {
                        continue;
                    }
                    if construction { core.reserve_construction_holds(&actor_id)?; }
                    if building_boundary { core.reserve_boundary_holds(&actor_id)?; }
                    if structural_impact { core.reserve_impact_tool(&actor_id)?; }
                    if operate_gate || building_boundary || structural_impact {
                        core.physical().claim_structure_edit(&actor_id)?;
                    }
                    if treating { core.reserve_treatment_stock(&actor_id)?; }
                    if projectile {
                        self.equip_ranged(core)?;
                        core.reserve_projectile(&actor_id)?;
                    }
                    if let Some(repeat) = evasion_repeat {
                        core.physical().retain_evasion_recovery(&actor_id, repeat)?;
        crate::combat_encounters::recovery::arm(core,&actor_id,true)?;
                    }
                    if let Some(heading) = guard_heading {
                        core.physical().set_heading(&actor_id, heading)?;
                    }
                    let mut result = if monitor {
                        installed.observation_rules.value().monitor.as_ref()
                            .ok_or(ExecutionError::Invariant)?.started.outcome(true)
                    } else {
                        ordinary.accepted.outcome(true)
                    };
                    result.action_id = Some(action_id);
                    self.outcome = Some(result);
                    if let Some(id) = &self.activity_id {
                        if core
                            .state
                            .physical
                            .entities
                            .get(&actor_id)
                            .and_then(|entity| entity.actor.as_ref())
                            .and_then(|actor| actor.action.as_ref())
                            .is_some_and(|action| action.stage == "approaching" && !action.is_evading())
                        {
                            core.journal
                                .activity
                                .begin_approach(
                                    &mut core.state.activity,
                                    &actor_id,
                                    id,
                                    &ordinary.approach_name,
                                    &ordinary.approach_facts,
                                )
                                .map_err(ExecutionError::Activity)?;
                        }
                    }
                    let native = core
                        .state
                        .physical
                        .entities
                        .get(&actor_id)
                        .and_then(|e| e.actor.as_ref())
                        .and_then(|a| a.action.as_ref())
                        .is_some_and(|a| a.native_locomotion.is_some());
                    let routine = if let Some(id) = &self.activity_id {
                        let record = core
                            .state
                            .activity
                            .collections
                            .get(&actor_id)
                            .ok_or(ExecutionError::Invariant)?
                            .get(id)
                            .map_err(ExecutionError::Activity)?
                            .ok_or(ExecutionError::Invariant)?;
                        core.state
                            .installed
                            .account_law()
                            .routine_movement(
                                core.state,
                                &actor_id,
                                crate::attention::ActivityRecordingContext::from_occurrence(
                                    &record.occurrence,
                                ),
                                crate::worlds::MovementRecordingPhase::Departure,
                                None,
                            )
                            .map_err(ExecutionError::Received)?
                    } else {
                        false
                    };
                    if !native && !routine && !self.already_near {
                        if matches!(self.command, NativeCommand::Follow { .. }) {
                            return self.follow_started(core, &actor_id);
                        }
                        if matches!(self.command, NativeCommand::Feed { .. }) {
                            return self.feeding_started(core, &actor_id);
                        }
                        if matches!(self.command, NativeCommand::Gather { .. } | NativeCommand::Harvest{..}) {
                            return self.gathering_started(core, &actor_id);
                        }
                        if matches!(self.command, NativeCommand::Pickup { .. }) {
                            return self.pickup_started(core, &actor_id);
                        }
                        if matches!(self.command, NativeCommand::Fish { .. }) {
                            return self.cast_started(core, &actor_id);
                        }
                        if matches!(self.command, NativeCommand::Cook { .. }) {
                            return self.cook_started(core, &actor_id);
                        }
                        if matches!(self.command, NativeCommand::PlaceHearth { .. }) {
                            return self.hearth_started(core, &actor_id);
                        }
                        if let NativeCommand::WorkScenery { manner, .. } = &self.command {
                            if *manner == crate::scenery::Manner::Swing {
                                // A stroke is too short to announce.
                                self.phase = Phase::AfterDeparture;
                                continue;
                            }
                            return self.scenery_started(core, &actor_id);
                        }
                        if matches!(self.command, NativeCommand::TendFire { .. }) {
                            return self.fire_started(core, &actor_id);
                        }
                        if matches!(self.command, NativeCommand::TreatScar { .. }) {
                            return self.scar_treatment_started(core, &actor_id);
                        }
                        if matches!(self.command, NativeCommand::TreatInjury { .. }) {
                            self.phase = Phase::AfterDeparture;
                            continue;
                        }
                        if matches!(self.command, NativeCommand::PracticeShot { .. }) {
                            return self.practice_started(core, &actor_id);
                        }
                        if matches!(self.command, NativeCommand::Guard { .. } | NativeCommand::OperateGate { .. }
                            | NativeCommand::PlaceAssembly { .. } | NativeCommand::Construction { .. } | NativeCommand::ImpactBoundary { .. }
                            | NativeCommand::Coaching { .. } | NativeCommand::Monitor { .. })
                        {
                            // These actions disclose actual effects through their own owners.
                            self.phase = Phase::AfterDeparture;
                            continue;
                        }
                        if matches!(self.command, NativeCommand::Ranged { .. }) {
                            return self.ranged_started(core, &actor_id);
                        }
                        if matches!(self.command, NativeCommand::Craft { .. }) {
                            return self.craft_started(core, &actor_id);
                        }
                        if matches!(self.command, NativeCommand::Strike { .. }) {
                            if let Some(event) = self.equip_strike(core, &actor_id)? {
                                return Ok(Progress::Occurrence(event));
                            }
                            return self.natural_contact_started(core, &actor_id);
                        }
                        let message = match &self.command {
                            NativeCommand::Move { goal: MoveGoal::Approach(_), .. } => {
                                self.reserve(ordinary.approach_departure.len())?;
                                ordinary.approach_departure.clone().into()
                            }
                            NativeCommand::Move { goal: MoveGoal::Point(destination), .. } => {
                                let point = destination.point();
                                self.reserve(ordinary.departure_heap_bound(point).ok_or(ExecutionError::Capacity)?)?;
                                ordinary.departure(point).map_err(|_| ExecutionError::Invariant)?.into()
                            }
                            NativeCommand::Evade { .. } => {
                                let copy = installed.occurrence_rules.value().evasion.as_ref()
                                    .ok_or(ExecutionError::Invariant)?;
                                self.reserve(copy.started.storage_bytes() + 3 * std::mem::size_of::<NarrationPart>()
                                    + actor_id.len() * 3 + ordinary.action_started_event.len() + 192)?;
                                copy.started.clone()
                            }
                            _ => return Err(ExecutionError::Invariant),
                        };
                        let text = Narration {
                            parts: vec![
                                NarrationPart::Participant {
                                    entity_id: actor_id.clone(),
                                    role: PersonRole::Subject,
                                    article: None,
                                },
                                NarrationPart::Literal(" ".into()),
                                NarrationPart::Literal(message),
                            ],
                        };
                        let mut data = IndexMap::new();
                        data.insert(
                            "actionType".to_owned(),
                            crate::reception::EventScalar::Text(self.command.kind().into()),
                        );
                        let event = core.stage_event(EventEmissionIntent {
                            event_type: ordinary.action_started_event.clone(),
                            text: EmissionText::Narration(text),
                            audience: AudienceSelection::Physical,
                            source_id: Some(actor_id),
                            target_id: None,
                            data: Some(data),
                            scope: EventScope::External,
                            origin: None,
                            exposure: None,
                        })?;
                        self.event = Some(event.id.clone());
                        self.after_event = Phase::AfterDeparture;
                        return Ok(Progress::Occurrence(event));
                    }
                    self.phase = Phase::AfterDeparture;
                }
                Phase::ContactAfterEquip => {
                    return self.natural_contact_started(core, &actor_id);
                }
                Phase::AfterDeparture => {
                    if !self.options.native_controller {
                        let id = self
                            .outcome
                            .as_ref()
                            .and_then(|o| o.action_id.as_deref())
                            .ok_or(ExecutionError::Invariant)?;
                        core.physical().begin_semantic_work(&actor_id, id)?;
                    }
                    self.phase = Phase::Tail;
                }
                Phase::CancelClear => {
                    core.physical().replace_action(
                        &actor_id,
                        None,
                        ActionWrite {
                            generation: PlanGenerationWrite::Advance,
                            behavior: Some(false),
                        },
                    )?;
                    self.outcome = Some(ordinary.stopped.outcome(true));
                    self.phase = Phase::Tail;
                }
                Phase::CoachingClose => {
                    if let Some(progress)=self.cancel_feedback(core)? { return Ok(progress); }
                }
                Phase::EncounterControlClear => {
                    self.finish_encounter_control(core, true)?;
                }
                Phase::Deactivate => {
                    let NativeCommand::StatusEffect {
                        target_id,
                        definition_id,
                        facing_heading,
                        resting_place_id,
                        resting_bay,
                        operation,
                        ..
                    } = &self.command
                    else {
                        return Err(ExecutionError::Invariant);
                    };
                    let installed = std::sync::Arc::clone(&core.state.installed);
                    let Some(definition) = installed
                        .status_policy
                        .definitions
                        .iter()
                        .find(|d| &d.id == definition_id)
                    else {
                        self.refuse(&ordinary.invalid_effect);
                        continue;
                    };
                    let Some(target) = core.state.physical.entities.get(target_id) else {
                        self.refuse(&ordinary.invalid_effect);
                        continue;
                    };
                    let Some(actions) = &definition.actions else {
                        self.refuse(&ordinary.invalid_effect);
                        continue;
                    };
                    if facing_heading.is_some_and(|heading| {
                        !heading.is_finite()
                            || *operation != StatusOperation::Activate
                            || definition
                                .presentation
                                .as_ref()
                                .and_then(|presentation| presentation.pose.as_deref())
                                != Some("horizontal")
                    }) {
                        self.refuse(&ordinary.invalid_facing);
                        continue;
                    }
                    if resting_place_id.is_some() || resting_bay.is_some() {
                        self.refuse(&ordinary.invalid_resting_place);
                        continue;
                    }
                    if &actor_id != target_id {
                        if !actions.allow_other
                            || *operation == StatusOperation::Activate && !actions.activate_other
                        {
                            self.refuse(&ordinary.out_of_reach);
                            continue;
                        }
                        self.binding.serial = core.journal.next_provider_serial()?;
                        let sight = crate::reception::SightBatch::prepare(
                            &core.state.physical,
                            &installed,
                            &actor_id,
                            &[target_id.as_str()],
                            self.binding,
                            &self.budget,
                        )
                        .map_err(|_| ExecutionError::Invariant)?;
                        self.sight = Some(sight);
                        self.phase = Phase::StatusSight;
                        return Ok(Progress::Geometry);
                    }
                    let _ = target;
                    self.phase = Phase::StatusApply;
                }
                Phase::StatusReach => {
                    let NativeCommand::StatusEffect { target_id, .. } = &self.command else {
                        return Err(ExecutionError::Invariant);
                    };
                    let observer = core
                        .state
                        .physical
                        .entities
                        .get(&actor_id)
                        .ok_or(ExecutionError::MissingActor)?;
                    let target = core
                        .state
                        .physical
                        .entities
                        .get(target_id)
                        .ok_or(ExecutionError::MissingEntity)?;
                    let mut from = observer
                        .world_position()
                        .ok_or(ExecutionError::InvalidPosition)?;
                    from.y += observer.body_profile().interaction_height;
                    let mut to = target
                        .world_position()
                        .ok_or(ExecutionError::InvalidPosition)?;
                    to.y += target.body_profile().interaction_height;
                    if crate::spatial::distance(from, to)
                        > core.state.installed.movement.interaction_radius()
                    {
                        self.refuse(&ordinary.out_of_reach);
                        continue;
                    }
                    self.question(core, Phase::StatusReach)?
                        .sight
                        .push(crate::geometry::SightRay { from, to });
                    return Ok(Progress::Geometry);
                }
                Phase::StatusApply => {
                    let NativeCommand::StatusEffect {
                        target_id,
                        definition_id,
                        operation,
                        ..
                    } = &self.command
                    else {
                        return Err(ExecutionError::Invariant);
                    };
                    let active = core
                        .state
                        .physical
                        .entities
                        .get(target_id)
                        .and_then(|e| e.status_effects.as_ref())
                        .and_then(|states| states.get(definition_id))
                        .is_some_and(|state| state.active);
                    if *operation == StatusOperation::Deactivate && !active {
                        self.refuse(&ordinary.not_active);
                        continue;
                    }
                    if *operation == StatusOperation::Activate {
                        let definition = installed
                            .status_policy
                            .definitions
                            .iter()
                            .find(|definition| &definition.id == definition_id)
                            .ok_or(ExecutionError::Invariant)?;
                        let bindings = crate::status::EffectBindings {
                            subject: target_id,
                            source: &actor_id,
                            action_target: target_id,
                        };
                        let scratch = crate::status::status_condition_scratch(
                            &core.state.physical.entities,
                            bindings,
                            &definition.requires,
                        )
                        .max(
                            definition
                                .activation_condition
                                .as_ref()
                                .map_or(0, |condition| {
                                    crate::status::status_condition_scratch(
                                        &core.state.physical.entities,
                                        bindings,
                                        condition,
                                    )
                                }),
                        );
                        core.physical().reserve_status_growth(scratch)?;
                        if !installed
                            .status_read(&core.state.physical)
                            .can_activate_metered(bindings, definition, &mut core.journal.meters)?
                        {
                            self.refuse(&ordinary.not_applicable);
                            continue;
                        }
                    }
                    self.status_was_active = active;
                    if self.preparation_mode.is_some() {
                        self.phase = Phase::Choice;
                        continue;
                    }
                    core.physical().settle_entity(&actor_id)?;
                    self.materialized = true;
                    self.phase = Phase::RecordStatus;
                }
                Phase::RecordStatus => {
                    if !self.source_scope_started {
                        self.exposure = super::exposure::CommandExposure::prepare(
                            core,
                            &self.command,
                            &self.budget,
                        )?;
                    }
                    self.begin_source_scope(core)?;
                    if self.needs_display(core)? {
                        return Ok(Progress::Display);
                    }
                    let NativeCommand::StatusEffect {
                        target_id,
                        definition_id,
                        operation,
                        ..
                    } = &self.command
                    else {
                        return Err(ExecutionError::Invariant);
                    };
                    if !self.options.native_controller {
                        let view = self.view.take().ok_or(ExecutionError::Invariant)?;
                        let view_guard = self
                            .view_reservation
                            .take()
                            .ok_or(ExecutionError::Invariant)?;
                        self.activity_id = Some(
                            core.journal
                                .activity
                                .begin(
                                    &mut core.state.activity,
                                    &core.state.physical.entities,
                                    &self.command,
                                    &self.command.envelope().id,
                                    view,
                                    view_guard,
                                    core.state.physical.header.sim_time,
                                    activity_parent(&core.state.physical.entities, &self.command),
                                )
                                .map_err(ExecutionError::Activity)?,
                        );
                    }
                    let activate = *operation == StatusOperation::Activate;
                    let target_id = target_id.clone();
                    let definition_id = definition_id.clone();
                    if activate {
                        self.activation = Some(StatusActivationCursor::new(
                            &target_id,
                            &definition_id,
                            &actor_id,
                            &target_id,
                            "voluntary",
                            &self.budget,
                        )?);
                        continue;
                    }
                    let status = core.deactivate_status(&target_id, &definition_id, "voluntary")?;
                    if let Some(event) = self.complete_status(status, Phase::StatusFacts)? {
                        return Ok(Progress::Occurrence(event));
                    }
                }
                Phase::StatusFacts => {
                    let NativeCommand::StatusEffect {
                        target_id,
                        definition_id,
                        operation,
                        facing_heading,
                        ..
                    } = &self.command
                    else {
                        return Err(ExecutionError::Invariant);
                    };
                    if let Some(heading) = facing_heading {
                        core.physical().set_heading(target_id, *heading)?;
                    }
                    let installed = std::sync::Arc::clone(&core.state.installed);
                    let definition = installed
                        .status_policy
                        .definitions
                        .iter()
                        .find(|d| &d.id == definition_id)
                        .ok_or(ExecutionError::Invariant)?;
                    if self.activity_id.is_some() {
                        let reader = crate::worlds::InstalledPersonalNameReader::prepare(
                            &core.state.physical,
                            &core.state.reception,
                            &installed,
                            &core.state.experience,
                            &actor_id,
                        )
                        .map_err(ExecutionError::Received)?;
                        let name = reader
                            .observer_name(target_id)
                            .map_err(ExecutionError::Received)?;
                        let bytes = name.name.storage_bytes() * 3
                            + target_id.len()
                            + 2 * std::mem::size_of::<NarrationPart>()
                            + 32;
                        self._reservation.resize(
                            self._reservation
                                .bytes()
                                .checked_add(bytes)
                                .ok_or(ExecutionError::Capacity)?,
                        )?;
                        let names = reader
                            .capture_names(&[target_id], &self.budget)
                            .map_err(ExecutionError::Received)?;
                        let label = names
                            .render_narration(
                                &Narration {
                                    parts: vec![NarrationPart::Participant {
                                        entity_id: target_id.clone(),
                                        role: PersonRole::Object,
                                        article: None,
                                    }],
                                },
                                crate::narration::GrammaticalPerson::First,
                            )
                            .map_err(ExecutionError::Received)?;
                        let after = core
                            .state
                            .physical
                            .entities
                            .get(target_id)
                            .and_then(|e| e.status_effects.as_ref())
                            .and_then(|states| states.get(definition_id))
                            .is_some_and(|state| state.active);
                        core.journal
                            .activity
                            .record_effect(
                                &mut core.state.activity,
                                &self.command.envelope().id,
                                target_id,
                                &definition.label,
                                None,
                                crate::activity::ActivityScalar::Boolean(self.status_was_active),
                                crate::activity::ActivityScalar::Boolean(after),
                                &label,
                            )
                            .map_err(ExecutionError::Activity)?;
                    }
                    let bytes = definition
                        .label
                        .len()
                        .checked_add(ordinary.deactivated.len().max(ordinary.activated.len()))
                        .and_then(|n| n.checked_add(ordinary.status_outcome_code.len()))
                        .and_then(|n| n.checked_add(4))
                        .ok_or(ExecutionError::Capacity)?;
                    self._reservation.resize(
                        self._reservation
                            .bytes()
                            .checked_add(bytes.checked_mul(2).ok_or(ExecutionError::Capacity)?)
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    self.outcome = Some(outcome(
                        true,
                        &ordinary.status_outcome_code,
                        &ordinary.status_message(
                            &definition.label,
                            *operation == StatusOperation::Activate,
                        ),
                    ));
                    self.phase = Phase::ImmediateResult;
                }
                Phase::Speech => {
                    // The selected family borrows only immutable law/command
                    // data. Its complete allocation is admitted before making
                    // the actual activity and original event in source order.
                    let installed = core.state.installed.clone();
                    let speech = installed.speech_action.value();
                    let plan = match speech.prepare(
                        &self.command,
                        &core.state.physical.entities,
                        installed.acoustics.value(),
                        self.directions_admitted,
                    ) {
                        Ok(plan) => plan,
                        Err(problem) => {
                            let bytes = problem
                                .code
                                .len()
                                .checked_add(problem.message.len())
                                .ok_or(ExecutionError::Capacity)?;
                            self._reservation.resize(
                                self._reservation
                                    .bytes()
                                    .checked_add(bytes)
                                    .ok_or(ExecutionError::Capacity)?,
                            )?;
                            self.outcome = Some(outcome(false, &problem.code, &problem.message));
                            self.phase = Phase::Done;
                            continue;
                        }
                    };
                    if self.preparation_mode.is_some() {
                        self.phase = Phase::Choice;
                        continue;
                    }
                    let bytes = plan
                        .heap_bound()
                        .and_then(|n| n.checked_add(speech.success.code.len()))
                        .and_then(|n| n.checked_add(speech.success.message.len()))
                        .and_then(|n| n.checked_add(128))
                        .ok_or(ExecutionError::Capacity)?;
                    self._reservation.resize(
                        self._reservation
                            .bytes()
                            .checked_add(bytes)
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    self.prepared_emission = Some(plan.emission()?);
                    self.outcome =
                        Some(outcome(true, &speech.success.code, &speech.success.message));
                    core.physical().settle_entity(&actor_id)?;
                    self.materialized = true;
                    self.phase = Phase::RecordSpeech;
                }
                Phase::RecordSpeech => {
                    self.begin_source_scope(core)?;
                    if self.needs_display(core)? {
                        return Ok(Progress::Display);
                    }
                    if !self.options.native_controller {
                        let view = self.view.take().ok_or(ExecutionError::Invariant)?;
                        let view_guard = self
                            .view_reservation
                            .take()
                            .ok_or(ExecutionError::Invariant)?;
                        let id = core
                            .journal
                            .activity
                            .begin(
                                &mut core.state.activity,
                                &core.state.physical.entities,
                                &self.command,
                                &self.command.envelope().id,
                                view,
                                view_guard,
                                core.state.physical.header.sim_time,
                                activity_parent(&core.state.physical.entities, &self.command),
                            )
                            .map_err(ExecutionError::Activity)?;
                        self.activity_id = Some(id);
                    }
                    let event = core.stage_event(
                        self.prepared_emission
                            .take()
                            .ok_or(ExecutionError::Invariant)?,
                    )?;
                    if !self.map_choices.is_empty() {
                        core.journal.map_choices =
                            Some((event.id.clone(), std::mem::take(&mut self.map_choices)));
                    }
                    self.event = Some(event.id.clone());
                    self.after_event = Phase::ImmediateResult;
                    return Ok(Progress::Occurrence(event));
                }
                Phase::EatNarration => return self.finish_eating(core).map(Progress::Occurrence),
                Phase::ImmediateResult => {
                    self.begin_chosen_work(core)?;
                    if self.activity_id.is_some() {
                        let result = self
                            .outcome
                            .as_ref()
                            .ok_or(ExecutionError::Invariant)?
                            .clone();
                        if let Some(pending) = core
                            .journal
                            .activity
                            .prepare_end(
                                &mut core.state.activity,
                                &actor_id,
                                &self.command.envelope().id,
                                result,
                                core.state.physical.header.sim_time,
                                &ordinary.before_attempt_facts,
                                &installed.retained.items,
                            )
                            .map_err(ExecutionError::Activity)?
                        {
                            self.personal = Some(PersonalTask::Immediate(pending));
                            continue;
                        }
                    }
                    self.phase = Phase::Tail;
                }
                Phase::Tail => {
                    if self.options.preview {
                        // Source's disposable Cancel reaches the real stop
                        // admission, then returns before receipt/condition and
                        // common consequence finalization. The outer preview
                        // owner rolls every private effect back together.
                        self.phase = Phase::Done;
                        continue;
                    }
                    self.stop_current_dispatch(core)?;
                    self.begin_chosen_work(core)?;
                    let result = self.outcome.as_ref().ok_or(ExecutionError::Invariant)?;
                    if result.ok
                        && !self.duplicate
                        && matches!(
                            self.command,
                            NativeCommand::Strike { .. }
                                | NativeCommand::ReleaseStrike { .. }
                                | NativeCommand::Ranged { .. }
                        )
                    {
                        core.physical().note_attack_mode(
                            &actor_id,
                            &self.command.envelope().id,
                            crate::state::AttackModeNoticeKind::OwnOffensiveActionAdmitted,
                        )?;
                        if let Some(invocation) = result.action_id.as_deref()
                            && matches!(&self.command, NativeCommand::Strike { .. }
                                | NativeCommand::Ranged { intent: crate::commands::ranged_input::RangedIntent::Start { .. }, .. })
                        {
                            crate::combat_encounters::select_owned(core, &actor_id, &self.command.envelope().id, invocation, &self.budget)?;
                        }
                    }
                    // Public commands stage their exact retry receipt with the
                    // SQL prefix. Keep one owner, as in Source's command writer.
                    if result.ok
                        && !self.duplicate
                        && !self.options.native_controller
                        && !self.options.durable_receipt
                    {
                        core.journal.commands.append(
                            &mut core.state.commands,
                            &self.command.envelope().id,
                            self.canonical(),
                            result,
                        )?;
                    }
                    // Source records the command receipt before reconciling its
                    // actor's real condition episodes and private notices.
                    self.conditions = Some(crate::conditions::ConditionReconcileCursor::new(
                        &actor_id,
                        &self.budget,
                    )?);
                    self.phase = Phase::Conditions;
                }
                Phase::GiftApply => {
                    if let Some(event) = self.apply_gift(core)? { return Ok(Progress::Occurrence(event)); }
                }
                Phase::GiftPrivate => {
                    if let Some(event) = self.gift_private_event(core)? { return Ok(Progress::Occurrence(event)); }
                }
                Phase::RespawnArrival => return self.respawn_arrival(core),
                Phase::Conditions | Phase::RespawnConditions | Phase::DownedExit => return Err(ExecutionError::UnfinishedOccurrence),
                Phase::Done => {
                    let result = self.outcome.take().ok_or(ExecutionError::Invariant)?;
                    if self.preparation_mode.is_some() {
                        let storage = self
                            ._reservation
                            .split_off(result.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
                        self.abort(core)?;
                        return Ok(Progress::Choice(super::PreparedCommandChoice::new(
                            result, storage,
                        )));
                    }
                    let exposure = self.exposure.take();
                    self.finalize = result.ok
                        && !self.duplicate
                        && !self.options.preview
                        && !matches!(
                            self.command,
                            NativeCommand::Cancel {
                                dismiss_review: true,
                                ..
                            } | NativeCommand::DescriptiveAct { .. }
                        );
                    let hearth_review = self.hearth_review.take().filter(|_| result.ok && self.options.preview);
                    self.abort(core)?;
                    return Ok(Progress::Complete(super::PendingCommandCompletion::new(
                        core,
                        &self.command.envelope().actor_id,
                        &self.command.envelope().id,
                        result,
                        self.finalize,
                        self.refusal_evidence,
                        exposure,
                        self.options.native_movement.take(),
                        self.strike_review.take(),
                        hearth_review,
                        &self.budget,
                    )?));
                }
                Phase::Support
                | Phase::ApproachReach
                | Phase::Probe
                | Phase::FeedReach
                | Phase::GiftSight
                | Phase::GiftSightBack
                | Phase::GiftReach
                | Phase::GiftHearing
                | Phase::GiftHearingBack
                | Phase::TeachHearing
                | Phase::Expression
                | Phase::GatherSight
                | Phase::CastSight
                | Phase::CastLine
                | Phase::FireSight
                | Phase::CoachingSight | Phase::CoachingBackSight | Phase::CoachingReach
                | Phase::GateSight
                | Phase::GateRoute
                | Phase::ImpactSight
                | Phase::ImpactRoute
                | Phase::SceneryStances
                | Phase::SceneryRoute
                | Phase::HearthGeometry
                | Phase::BoundaryGeometry
                | Phase::AssemblyGeometry
                | Phase::DropStanding
                | Phase::HearthRoutes
                | Phase::HearthNavigation
                | Phase::CookSight
                | Phase::CookReach
                | Phase::ContactReach
                | Phase::ContactRoute
                | Phase::StatusSight
                | Phase::DiscoverySight
                | Phase::DiscoveryReach
                | Phase::DiscoveryRoute => {
                    return Ok(Progress::Geometry);
                }
            }
        }
    }
}

fn actor_problem(
    core: &CoreMutation<'_>,
    command: &NativeCommand,
    native: bool,
) -> Result<Option<Outcome>, ExecutionError> {
    let ordinary = core.state.installed.ordinary_actions.value();
    let Some(entity) = core
        .state
        .physical
        .entities
        .get(&command.envelope().actor_id)
    else {
        return Ok(Some(ordinary.unknown_actor.outcome(false)));
    };
    let Some(actor) = &entity.actor else {
        return Ok(Some(ordinary.unknown_actor.outcome(false)));
    };
    if matches!(command, NativeCommand::Feed { .. }) && !native {
        return Ok(Some(ordinary.unsupported_controller.outcome(false)));
    }
    if matches!(command, NativeCommand::Harvest{..} | NativeCommand::Feed { .. } | NativeCommand::Gather { .. }
            | NativeCommand::Fish { .. } | NativeCommand::TendFire { .. }
            | NativeCommand::TreatScar { .. } | NativeCommand::PlaceHearth { .. } | NativeCommand::WorkScenery { .. } | NativeCommand::Construction { .. } | NativeCommand::PlaceAssembly { .. } | NativeCommand::OperateGate { .. } | NativeCommand::ImpactBoundary { .. } | NativeCommand::Cook { .. }
            | NativeCommand::Craft { .. } | NativeCommand::Equipment { .. } | NativeCommand::Strike { .. }
            | NativeCommand::Guard { .. } | NativeCommand::Ranged { .. } | NativeCommand::PracticeShot { .. })
        && let Some(reason) = crate::projectile::held_posture_refusal(&core.state.installed, entity)?
    {
        return Ok(Some(outcome(false, "posture-held", reason)));
    }
    for plan in [actor.agency.plan.as_ref(), actor.agency.suspended_plan()]
        .into_iter()
        .flatten()
    {
        crate::plans::require_supported_activity(plan)?;
    }
    if matches!(command, NativeCommand::Respawn { .. }) {
        if native {
            return Ok(Some(ordinary.unsupported_controller.outcome(false)));
        }
        if core.state.physical.header.paused {
            return Ok(Some(ordinary.paused.outcome(false)));
        }
        // A pending death removes the body from participation for every
        // physical action. Continue instead checks whether the player returned.
        if entity.retirement.is_some() || actor.participation.as_ref().is_some_and(|p| p.phase != "active") {
            return Ok(Some(ordinary.inactive.outcome(false)));
        }
        return Ok(None);
    }
    if !entity.actively_participates() {
        return Ok(Some(ordinary.inactive.outcome(false)));
    }
    let release_self = matches!(command,NativeCommand::StatusEffect{target_id,operation:StatusOperation::Deactivate,..}if target_id==&entity.id);
    let ends_trade = matches!(command, NativeCommand::Handover { gift, .. } if gift.handover_operation.ends());
    let ends_consent = ends_trade || matches!(command,NativeCommand::Coaching {selection,..} if selection.operation.ends());
    if core
        .state
        .installed
        .capabilities
        .capability_blocked(Some(entity), "actions")?
        && !release_self && !ends_consent
        && !matches!(command, NativeCommand::Cancel { .. })
    {
        return Ok(Some(ordinary.actions_restricted.outcome(false)));
    }
    if matches!(command, NativeCommand::Say { .. } | NativeCommand::Teach { .. })
        && core
            .state
            .installed
            .capabilities
            .capability_blocked(Some(entity), "speech")?
    {
        return Ok(Some(ordinary.speech_restricted.outcome(false)));
    }
    if matches!(command, NativeCommand::Move { .. } | NativeCommand::Evade { .. })
        && core
            .state
            .installed
            .capabilities
            .capability_blocked(Some(entity), "locomotion")?
    {
        return Ok(Some(ordinary.movement_restricted.outcome(false)));
    }
    if core.state.physical.header.paused
        && !ends_consent
        && !matches!(command, NativeCommand::Cancel { .. } | NativeCommand::EncounterPreference { .. })
    {
        return Ok(Some(ordinary.paused.outcome(false)));
    }
    if !actor.alive || actor.incapacitated {
        return Ok(Some(ordinary.not_alive.outcome(false)));
    }
    if entity.supported_position().is_none()
        && !ends_trade
        && !matches!(
            command,
            NativeCommand::Say { .. } | NativeCommand::Teach { .. } | NativeCommand::Cancel { .. }
        )
    {
        return Ok(Some(ordinary.unsupported_airborne.outcome(false)));
    }
    if native && (actor.controller != "native" || entity.animal.is_none()) {
        return Ok(Some(ordinary.unsupported_controller.outcome(false)));
    }
    if !matches!(
        command,
        NativeCommand::Cancel { .. }
            | NativeCommand::EncounterPreference { .. }
            | NativeCommand::WithdrawAttempt { .. }
            | NativeCommand::InspectInventory { .. }
    ) && entity.has_memory()
        && core.state.activity.header.admitted >= core.state.activity.limits.retained_records
    {
        return Ok(Some(ordinary.experience_capacity.outcome(false)));
    }
    Ok(None)
}

fn activity_parent<'a>(
    entities: &'a crate::state::EntityStore,
    command: &NativeCommand,
) -> Option<&'a str> {
    entities
        .get(&command.envelope().actor_id)
        .and_then(|entity| entity.actor.as_ref())
        .and_then(|actor| actor.agency.plan.as_ref())
        .filter(|plan| {
            plan.steps
                .iter()
                .any(|step| step.id == command.envelope().id)
        })
        .map(|plan| plan.id.as_str())
}
