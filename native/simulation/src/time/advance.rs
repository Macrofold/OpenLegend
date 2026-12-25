//! One ordered elapsed transition over the selected installed family closure.
//! Provider work and child commands return sealed completions. Time, effects,
//! receiving and publication remain in this one rollback-owned candidate.
use super::flight::{FlightCursor, FlightStep};
use super::input::{AdmittedWorldInput, PreparedSteering, SteeringPreparation, input_boundary};
use super::navigation::{NavigationGate, NavigationGateStep};
use super::projectiles::{PredictionStep, ProjectilePrediction, ProjectileSettle, ProjectileSettleStep};
use super::reconcile::{ReconcileAnswer, ReconcileCursor, ReconcileStep};
use super::sensing::sensory_bound;
use super::witness_motion::{WitnessCheck, WitnessProgress, WitnessSlice};
use super::{
    EndpointAnswer, EndpointCursor, EndpointStep, MechanicalForecast, MotionSliceCursor,
    NativeParticipants, ParticipantPreparation, SliceActions, next_animal_review,
    private_motion_seconds,
};
use crate::commands::{
    CommandOperation, CommandOperationError, CompletedCommandOperation, Outcome,
    begin_native_contact, begin_native_feed, begin_native_foraging_move, begin_native_movement,
    begin_native_stop, begin_territorial_move,
};
use crate::events::{
    CompletedEvent, EventAccountPlacement, EventCursor, WorldEvent, begin_staged_occurrence,
};
use crate::execution::{
    CandidateCheckpoint, CoreMutation, ExecutionError, PhysicalChangeCursor, StagedOccurrence,
    StatusReconcileCursor,
};
use crate::experience::{
    MemoryAcquisitionError, ResultAcquisitionError, acquire_activity_result,
    expire_sensory_awareness, prepare_activity_result,
};
use crate::geometry::{GeometryAnswers, GeometryBinding, GeometryQueries};
use crate::host::retained_size::HeapBytes;
use crate::host::{AcceptedCandidate, ByteBudget, ByteReservation, CandidateKey};
use crate::identity::MAX_SAFE_INTEGER;
use crate::language::{CollationAnswer, CollationRequest};
use crate::movement::{MoveAdvanceAnswer, MoveAdvanceCursor, MoveAdvanceStep};
use crate::native_controller::foraging::{ForageChoice, ForageIntention, ForageProgress, HuntRouteChoice};
use crate::native_controller::territorial::{
    Intention as TerritorialIntention, Notice as TerritorialNotice, Review as TerritorialReview,
};
use crate::native_controller::{
    GroundResponseCursor, GroundResponseDecision, GroundResponseStep, WanderCursor, WanderStep,
    advance_wander_clock, expire_acoustic_patterns, reconcile_wander,
};
use crate::native_refuge::{PendingRefugeNavigation, PreparedRefugeNavigation};
use crate::native_response::{LocomotionMode, NavigationWait};
use crate::plans::{CompletedPlanRun, PlanRunCursor};
use crate::reception::{
    CompletedPerception, ObserverReceptionError, PerceptionCursor, RoutinePolicyCache,
    next_perception_work_at, physical_sampling_due,
};
use crate::state::{EntityHandle, NativeInterval};
use std::mem::size_of;
use std::sync::Arc;

#[derive(Debug)]
pub(crate) enum AdvanceError {
    Execution(ExecutionError),
    Command(CommandOperationError),
    Result(ResultAcquisitionError),
    Memory(MemoryAcquisitionError),
    Reception(ObserverReceptionError),
}
impl From<ExecutionError> for AdvanceError {
    fn from(e: ExecutionError) -> Self {
        Self::Execution(e)
    }
}
impl From<CommandOperationError> for AdvanceError {
    fn from(e: CommandOperationError) -> Self {
        Self::Command(e)
    }
}
impl From<ResultAcquisitionError> for AdvanceError {
    fn from(e: ResultAcquisitionError) -> Self {
        Self::Result(e)
    }
}
impl From<MemoryAcquisitionError> for AdvanceError {
    fn from(e: MemoryAcquisitionError) -> Self {
        Self::Memory(e)
    }
}
impl From<ObserverReceptionError> for AdvanceError {
    fn from(e: ObserverReceptionError) -> Self {
        Self::Reception(e)
    }
}
impl From<crate::received::ReceivedError> for AdvanceError {
    fn from(e: crate::received::ReceivedError) -> Self {
        ExecutionError::from(e).into()
    }
}
impl From<crate::host::CapacityError> for AdvanceError {
    fn from(_: crate::host::CapacityError) -> Self {
        ExecutionError::Capacity.into()
    }
}
impl From<crate::values::ValueError> for AdvanceError {
    fn from(e: crate::values::ValueError) -> Self {
        ExecutionError::from(e).into()
    }
}

pub(crate) enum AdvanceAnswer {
    Participation(crate::participation::CompletedParticipation),
    Geometry(GeometryAnswers),
    Collation(CollationAnswer),
    Event(CompletedEvent),
    Plan(CompletedPlanRun),
    Command(CompletedCommandOperation),
    Perception(CompletedPerception),
}
pub(crate) enum AdvanceStep<'a> {
    Participation(&'a mut crate::participation::ParticipationCursor),
    Continue,
    Geometry(&'a GeometryQueries),
    Collation(&'a CollationRequest),
    Event(&'a mut EventCursor),
    Plan(&'a mut PlanRunCursor),
    Command(&'a mut CommandOperation),
    Perception(&'a mut PerceptionCursor),
    Complete(CompletedAdvance),
}
enum EventBatch {
    Participation(crate::participation::CompletedParticipation),
    Event {
        event: WorldEvent,
        _reservation: ByteReservation,
    },
    Command(CompletedCommandOperation),
    Perception {
        events: Vec<CompletedEvent>,
        _reservation: ByteReservation,
    },
}
impl EventBatch {
    fn events(&self) -> impl Iterator<Item = &WorldEvent> + Clone {
        let (ordinary, perception) = match self {
            Self::Event { event, .. } => (std::slice::from_ref(event), &[][..]),
            Self::Command(value) => (value.events.as_slice(), &[][..]),
            Self::Participation(value) => (value.events.as_slice(), &[][..]),
            Self::Perception { events, .. } => (&[][..], events.as_slice()),
        };
        ordinary
            .iter()
            .chain(perception.iter().map(|value| &value.event))
    }
}
pub(crate) struct CompletedAdvance {
    pub(crate) inputs: Vec<AdmittedWorldInput>,
    pub outcome: Outcome,
    read_only_navigation_wait: bool,
    pub navigation: Vec<(EntityHandle, PendingRefugeNavigation)>,
    pub entity_routes_pending: bool,
    pub continuation: Option<AdvanceContinuation>,
    pub(crate) witness_progress: Option<WitnessProgress>,
    release_reviews: super::endpoint::TimedReleaseReviews,
    events: Vec<EventBatch>,
    _reservation: ByteReservation,
}
/// Derived calculation for the exact completed private cut. The public host
/// must bind any accepted continuation to its actual acceptance receipt; a
/// caller cannot attach an old forecast to a different candidate or mutation.
#[derive(Clone)]
pub(crate) struct AdvanceContinuation(Arc<AdvanceSnapshot>);
/// An exact forecast may outlive private undo only after the real fence accepts
/// its cut. Other accepted operations change that cut and invalidate this proof.
pub(crate) struct AcceptedAdvanceContinuation {
    snapshot: AdvanceContinuation,
    accepted: AcceptedCandidate,
}
struct LocalForecastChanges {
    handles: Vec<EntityHandle>,
    roster: NativeParticipants,
    _reservation: ByteReservation,
}
impl LocalForecastChanges {
    fn copy(&self, budget: &ByteBudget) -> Result<Self, ExecutionError> {
        let reservation = budget.reserve(
            self.handles
                .len()
                .checked_mul(size_of::<EntityHandle>())
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut handles = Vec::new();
        handles
            .try_reserve_exact(self.handles.len())
            .map_err(|_| ExecutionError::Capacity)?;
        handles.extend_from_slice(&self.handles);
        Ok(Self {
            handles,
            roster: self.roster.clone(),
            _reservation: reservation,
        })
    }
    fn same_roster(&self, next: &NativeParticipants) -> bool {
        let previous = &self.roster;
        previous.actors() == next.actors()
            && previous.ambient() == next.ambient()
            && previous.ambient_movers() == next.ambient_movers()
            && previous.animals() == next.animals()
            && previous.heat_sources() == next.heat_sources()
            && previous.remains() == next.remains()
            && previous.planned_actors() == next.planned_actors()
            && previous.territorial() == next.territorial()
            && previous.statuses() == next.statuses()
            && previous.projectile_bodies() == next.projectile_bodies()
            && previous.permission_actions() == next.permission_actions()
            && previous.players() == next.players()
    }
}
struct LocalCommandPreparation {
    physical: PhysicalChangeCursor,
    events: usize,
    isolated: bool,
}
struct AdvanceSnapshot {
    candidate: CandidateKey,
    installed: Arc<crate::simulation::InstalledWorld>,
    sequence: u64,
    at: f64,
    physical: PhysicalChangeCursor,
    mechanics: MechanicalForecast,
    roster: NativeParticipants,
    local_changes: Option<Arc<LocalForecastChanges>>,
    _reservation: ByteReservation,
}
impl AdvanceContinuation {
    pub(crate) fn accepted(
        self,
        core: &CoreMutation<'_>,
        accepted: AcceptedCandidate,
    ) -> Result<AcceptedAdvanceContinuation, ExecutionError> {
        if !self.current(core, accepted.key())
            || accepted.key().base_cut.checked_add(1) != Some(core.state.accepted_cut)
        {
            return Err(ExecutionError::InvalidCheckpoint);
        }
        Ok(AcceptedAdvanceContinuation {
            snapshot: self,
            accepted,
        })
    }
    fn current(&self, core: &CoreMutation<'_>, candidate: CandidateKey) -> bool {
        self.0.candidate == candidate
            && Arc::ptr_eq(&self.0.installed, &core.state.installed)
            && self.0.sequence == core.state.physical.header.sequence
            && self.0.at == core.state.physical.header.sim_time
            && core
                .journal
                .physical
                .changes_since(self.0.physical)
                .is_ok_and(|changes| changes.is_empty())
    }
}
impl AcceptedAdvanceContinuation {
    /// Rebase the derived cursor onto a fresh journal, never carry the old
    /// journal's numeric offset into a different operation. Rejection leaves
    /// this accepted preparation available for another genuine candidate.
    pub(crate) fn prepare(
        &self,
        core: &CoreMutation<'_>,
        candidate: CandidateKey,
        budget: &ByteBudget,
    ) -> Result<Option<AdvanceContinuation>, ExecutionError> {
        let prior = self.accepted.key();
        let snapshot = &self.snapshot.0;
        if prior.base_cut.checked_add(1) != Some(core.state.accepted_cut)
            || candidate.base_cut != core.state.accepted_cut
            || candidate.generation != prior.generation
            || candidate.id <= prior.id
            || !Arc::ptr_eq(&snapshot.installed, &core.state.installed)
            || snapshot.sequence != core.state.physical.header.sequence
            || snapshot.at != core.state.physical.header.sim_time
            || !core.journal.physical.changes().is_empty()
        {
            return Ok(None);
        }
        let reservation = budget.reserve(size_of::<AdvanceSnapshot>() + 2 * size_of::<usize>())?;
        Ok(Some(AdvanceContinuation(Arc::new(AdvanceSnapshot {
            candidate,
            installed: snapshot.installed.clone(),
            sequence: snapshot.sequence,
            at: snapshot.at,
            physical: core.journal.physical.change_cursor(),
            mechanics: snapshot.mechanics.clone(),
            roster: snapshot.roster.clone(),
            local_changes: snapshot.local_changes.clone(),
            _reservation: reservation,
        }))))
    }
}
impl CompletedAdvance {
    pub(crate) fn is_read_only_navigation_wait(&self) -> bool {
        self.read_only_navigation_wait
    }

    pub(crate) fn into_navigation(
        mut self,
    ) -> (
        Vec<(EntityHandle, PendingRefugeNavigation)>,
        ByteReservation,
    ) {
        // retain_navigation admitted every inline slot before allocation. This
        // is a shrink of existing custody, so acceptance needs no new capacity.
        self._reservation
            .resize(
                self.navigation.capacity() * size_of::<(EntityHandle, PendingRefugeNavigation)>(),
            )
            .expect("completed navigation slots were admitted");
        (self.navigation, self._reservation)
    }
    pub(crate) fn events(&self) -> impl Iterator<Item = &WorldEvent> + Clone {
        self.events.iter().flat_map(EventBatch::events)
    }
    pub(crate) fn timed_release_reviews(&self) -> &[crate::contact::review::TimedReleaseReview] {
        self.release_reviews.entries()
    }
}
#[derive(Clone, Copy, PartialEq, Eq)]
enum Phase {
    Begin,
    ExitsStart,
    RemainsStart,
    AppraisalsStart,
    StatusStart,
    ActorCondition,
    ActorTerritorial,
    ActorPlan,
    ActorAction,
    AnimalClocks,
    WanderEndClocks,
    AnimalChoices,
    FlightStart,
    PoseReturnStart,
    SenseStart,
    Predict,
    Steering,
    Ground,
    ProjectileBoundary,
    Move,
    FlightMove,
    AimMotion,
    ProjectileSettle,
    Wander,
    Endpoint,
    StatusEnd,
    Arrival,
    AppraisalsEnd,
    RemainsEnd,
    PoseReturnEnd,
    Weather,
    SenseEnd,
    Continue,
    Flush,
    NativeCommand,
    Publish,
    Done,
}
struct ExpectedEvent {
    id: String,
    order: u64,
    sequence: u64,
    _reservation: ByteReservation,
}
enum NavigationAfter {
    Start,
    Slice,
    Publication,
}
enum EventDestination {
    Recovery,
    Reconcile,
    Motion,
    Flight,
    Projectile,
    Endpoint,
    Appraisal,
    Territorial,
    Weather,
}
enum NativeIntention {
    Route(
        crate::native_refuge::RefugeRoute,
        LocomotionMode,
        ByteReservation,
    ),
    Stop,
    Forage(ForageIntention),
    Territorial(TerritorialIntention),
}
struct PendingTerritorialNotice {
    handle: EntityHandle,
    notice: TerritorialNotice,
    follow: Option<TerritorialIntention>,
}
pub(crate) struct AdvanceCursor {
    exits: Option<crate::participation::DueExits>,
    participation: Option<crate::participation::ParticipationCursor>,
    participation_endpoint: bool,
    candidate: CandidateKey,
    child: Option<CandidateCheckpoint>,
    start_at: f64,
    end_at: f64,
    zero_duration: bool,
    max_intervals: usize,
    publication_requested: bool,
    intervals: usize,
    motion_slices: usize,
    slices_since_boundary: usize,
    phase: Phase,
    next: usize,
    roster: Option<NativeParticipants>,
    roster_cursor: PhysicalChangeCursor,
    perceivers: Vec<EntityHandle>,
    perceivers_captured: bool,
    preparation: Option<ParticipantPreparation>,
    policies: Option<RoutinePolicyCache>,
    mechanics: Option<MechanicalForecast>,
    local_changes: Option<LocalForecastChanges>,
    pending_seconds: f64,
    pending_rates: Option<(
        Vec<std::sync::Arc<crate::status::StatusRateInterval>>,
        ByteReservation,
    )>,
    seconds: f64,
    input_seconds: f64,
    inputs: Vec<AdmittedWorldInput>,
    steering_preparation: Option<SteeringPreparation>,
    projectile_steering: Option<PreparedSteering>,
    ground: Option<super::movement::GroundPlan>,
    ground_endpoint: Option<(f64, Option<f64>, bool)>,
    projectile_prediction: Option<ProjectilePrediction>,
    projectile_settlement: Option<ProjectileSettle>,
    projectile_event: Option<crate::events::CompletedOccurrence>,
    pose_return: Option<super::projectiles::local_pose::ReturnProbe>,
    /// The clock before this slice moved it: weather moments after it belong to the slice.
    slice_from: f64,
    lightning: Option<drive::lightning::Lightning>,
    weather_event: Option<crate::events::CompletedOccurrence>,
    projectile_before_move: bool,
    slice_cursor: PhysicalChangeCursor,
    slice_events: usize,
    event_count: usize,
    rates_deferred: bool,
    working: Option<SliceActions>,
    material: Option<crate::material_exposure::MaterialSlice>,
    motion: Option<MotionSliceCursor>,
    witness_progress: Option<WitnessProgress>,
    slice_witness: Option<WitnessSlice>,
    witness_check: Option<WitnessCheck>,
    flight: Option<FlightCursor>,
    endpoint: Option<EndpointCursor>,
    endpoint_answer: Option<EndpointAnswer>,
    release_reviews: super::endpoint::TimedReleaseReviews,
    motion_answer: Option<MoveAdvanceAnswer>,
    reconcile: Option<ReconcileCursor>,
    reconcile_answer: Option<ReconcileAnswer>,
    plan: Option<PlanRunCursor>,
    command: Option<CommandOperation>,
    command_actor: Option<EntityHandle>,
    command_mode: Option<LocomotionMode>,
    command_foraging: bool,
    command_territorial: bool,
    command_before: Option<LocalCommandPreparation>,
    queued_movement: Option<(EntityHandle, NativeIntention, Phase)>,
    slice_invalidated: bool,
    boundary_recorded: bool,
    perception_before: Option<(PhysicalChangeCursor, usize)>,
    response: Option<GroundResponseCursor>,
    forage: Option<ForageChoice>,
    hunt_route: Option<Box<HuntRouteChoice>>,
    territorial: Option<TerritorialReview>,
    territorial_notice: Option<PendingTerritorialNotice>,
    wander: Option<WanderCursor>,
    choices: Vec<EntityHandle>,
    perception: Option<PerceptionCursor>,
    event: Option<EventCursor>,
    expected: Option<ExpectedEvent>,
    event_destination: Option<EventDestination>,
    events: Vec<EventBatch>,
    navigation: Vec<(EntityHandle, PendingRefugeNavigation)>,
    prepared: Vec<(String, PreparedRefugeNavigation)>,
    action_routes_resolved: bool,
    flush: Option<Phase>,
    saved_interval: Option<NativeInterval>,
    navigation_blocked: bool,
    entity_routes_pending: bool,
    navigation_gate: Option<NavigationGate>,
    navigation_after: Option<NavigationAfter>,
    read_only_navigation_wait: bool,
    outcome: Option<Outcome>,
    continuation: Option<AdvanceContinuation>,
    reservation: Option<ByteReservation>,
}
fn invalid() -> ExecutionError {
    ExecutionError::UnfinishedOccurrence
}
fn outcome(ok: bool, code: &str, message: impl Into<crate::text::JsText>) -> Outcome {
    Outcome {
        ok,
        code: code.into(),
        message: message.into(),
        spent: None,
        outputs: None,
        recipe_id: None,
        item_id: None,
        entity_id: None,
        goal_id: None,
        plan_id: None,
        action_id: None,
    }
}
impl AdvanceCursor {
    fn events(&self) -> impl Iterator<Item = &WorldEvent> + Clone {
        self.events.iter().flat_map(EventBatch::events)
    }
    fn geometry_request(&self) -> Option<&GeometryQueries> {
        self.navigation_gate
            .as_ref()
            .and_then(NavigationGate::question)
            .or_else(|| {
                self.steering_preparation
                    .as_ref()
                    .and_then(SteeringPreparation::question)
            })
            .or_else(|| self.ground.as_ref().and_then(super::movement::GroundPlan::question))
            .or_else(|| self.projectile_prediction.as_ref().and_then(ProjectilePrediction::question))
            .or_else(|| self.projectile_settlement.as_ref().and_then(ProjectileSettle::question))
            .or_else(|| self.pose_return.as_ref().and_then(super::projectiles::local_pose::ReturnProbe::question))
            .or_else(|| self.lightning.as_ref().and_then(drive::lightning::Lightning::question))
            .or_else(|| self.forage.as_ref().and_then(ForageChoice::sight_request))
            .or_else(|| self.hunt_route.as_deref().map(HuntRouteChoice::queries))
            .or_else(|| {
                self.territorial
                    .as_ref()
                    .and_then(TerritorialReview::queries)
            })
            .or_else(|| {
                self.response
                    .as_ref()
                    .and_then(GroundResponseCursor::geometry_request)
            })
            .or_else(|| {
                self.wander
                    .as_ref()
                    .and_then(WanderCursor::geometry_request)
            })
            .or_else(|| {
                self.reconcile
                    .as_ref()
                    .and_then(ReconcileCursor::geometry_request)
            })
            .or_else(|| {
                self.motion
                    .as_ref()
                    .and_then(MotionSliceCursor::geometry_request)
            })
            .or_else(|| self.flight.as_ref().and_then(FlightCursor::questions))
            .or_else(|| self.working.as_ref()?.aims.as_deref()?.question())
            .or_else(|| self.witness_check.as_ref().map(|check| &check.query))
            .or_else(|| {
                self.endpoint
                    .as_ref()
                    .and_then(EndpointCursor::geometry_request)
            })
    }
    pub(crate) fn new(
        core: &mut CoreMutation<'_>,
        seconds: f64,
        max_intervals: usize,
        candidate: CandidateKey,
        prepared: Vec<(String, PreparedRefugeNavigation)>,
        action_routes: &[(&str, &crate::time::PreparedActionNavigation)],
        inputs: Vec<AdmittedWorldInput>,
        continuation: Option<&AdvanceContinuation>,
        budget: &ByteBudget,
    ) -> Result<Self, AdvanceError> {
        // The finite operation result owns only bounded control text.
        let mut reservation = budget.reserve(size_of::<Self>() + 512)?;
        if inputs.iter().any(|input| !input.valid()) {
            return Err(ExecutionError::Invariant.into());
        }
        reservation.resize(
            reservation
                .bytes()
                .checked_add(inputs.heap_bytes().ok_or(ExecutionError::Capacity)?)
                .ok_or(ExecutionError::Capacity)?,
        )?;
        reservation.resize(
            reservation
                .bytes()
                .checked_add(
                    prepared
                        .capacity()
                        .checked_mul(size_of::<(String, PreparedRefugeNavigation)>())
                        .and_then(|n| {
                            prepared
                                .iter()
                                .try_fold(n, |n, (id, _)| n.checked_add(id.capacity()))
                        })
                        .ok_or(ExecutionError::Capacity)?,
                )
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let now = core.state.physical.header.sim_time;
        let continuation = continuation.filter(|value| value.current(core, candidate));
        let local_changes = continuation
            .and_then(|value| value.0.local_changes.as_ref())
            .map(|changes| changes.copy(budget))
            .transpose()?;
        let mut result = Self {
            exits: None,
            participation: None,
            participation_endpoint: false,
            candidate,
            child: None,
            start_at: now,
            end_at: now + seconds,
            zero_duration: seconds == 0.0,
            max_intervals,
            publication_requested: false,
            intervals: 0,
            motion_slices: 0,
            slices_since_boundary: 0,
            phase: Phase::Begin,
            next: 0,
            roster: continuation.map(|value| value.0.roster.clone()),
            roster_cursor: core.journal.physical.change_cursor(),
            perceivers: Vec::new(),
            perceivers_captured: false,
            preparation: None,
            policies: None,
            mechanics: continuation.map(|value| value.0.mechanics.clone()),
            local_changes,
            pending_seconds: 0.0,
            pending_rates: None,
            seconds: 0.0,
            input_seconds: 0.0,
            inputs,
            steering_preparation: None,
            projectile_steering: None,
            ground: None,
            ground_endpoint: None,
            projectile_prediction: None,
            projectile_settlement: None,
            projectile_event: None,
            pose_return: None,
            slice_from: now,
            lightning: None,
            weather_event: None,
            projectile_before_move: false,
            slice_cursor: core.journal.physical.change_cursor(),
            slice_events: 0,
            event_count: 0,
            rates_deferred: false,
            working: None,
            material: None,
            motion: None,
            witness_progress: core.state.witness_motion.clone(),
            slice_witness: None,
            witness_check: None,
            flight: None,
            endpoint: None,
            endpoint_answer: None,
            release_reviews: Default::default(),
            motion_answer: None,
            reconcile: None,
            reconcile_answer: None,
            plan: None,
            command: None,
            command_actor: None,
            command_mode: None,
            command_foraging: false,
            command_territorial: false,
            command_before: None,
            queued_movement: None,
            slice_invalidated: false,
            boundary_recorded: false,
            perception_before: None,
            response: None,
            forage: None,
            hunt_route: None,
            territorial: None,
            territorial_notice: None,
            wander: None,
            choices: Vec::new(),
            perception: None,
            event: None,
            expected: None,
            event_destination: None,
            events: Vec::new(),
            navigation: Vec::new(),
            prepared,
            action_routes_resolved: false,
            flush: None,
            saved_interval: None,
            navigation_blocked: false,
            entity_routes_pending: false,
            navigation_gate: None,
            navigation_after: None,
            read_only_navigation_wait: false,
            outcome: None,
            continuation: continuation.cloned(),
            reservation: Some(reservation),
        };
        if !seconds.is_finite()
            || seconds < 0.0
            || seconds > core.state.installed.time_rules.maximum_advance_seconds()
            || !(1..=4096).contains(&max_intervals)
        {
            let message = core.state.installed.time_rules.invalid_duration_message();
            result.reserve(message.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
            result.outcome = Some(outcome(false, "invalid-duration", message.clone()));
            result.phase = Phase::Done;
        } else if core.state.physical.header.paused {
            result.outcome = Some(outcome(true, "paused", "No game time advanced."));
            result.phase = Phase::Done;
        } else {
            result.child = Some(core.journal.checkpoint(core.state)?);
            let initialized = (|| {
                if !result.zero_duration {
                    for &(actor, route) in action_routes {
                        result.action_routes_resolved |=
                            route.apply(core, actor, candidate.generation, budget)?;
                    }
                }
                if result.action_routes_resolved {
                    // A new path changes the forecast at this same game second.
                    // The exact stored action and accrued elapsed debt survive.
                    result.mechanics = None;
                    result.local_changes = None;
                    core.state.physical.header.native_interval = None;
                }
                result.begin_navigation_gate(core, NavigationAfter::Start, budget)
            })();
            if let Err(error) = initialized {
                result.abort(core)?;
                return Err(error);
            }
        }
        Ok(result)
    }
    fn reserve(&mut self, bytes: usize) -> Result<(), AdvanceError> {
        let reservation = self.reservation.as_mut().ok_or_else(invalid)?;
        reservation.resize(
            reservation
                .bytes()
                .checked_add(bytes)
                .ok_or(ExecutionError::Capacity)?,
        )?;
        Ok(())
    }
    fn retain(&mut self, batch: EventBatch) -> Result<(), AdvanceError> {
        if batch.events().next().is_none() {
            return Ok(());
        }
        if self.events.len() == self.events.capacity() {
            self.reserve(size_of::<EventBatch>())?;
            self.events
                .try_reserve_exact(1)
                .map_err(|_| ExecutionError::Capacity)?;
        }
        self.event_count = self
            .event_count
            .checked_add(match &batch {
                EventBatch::Perception { events, .. } => events.len(),
                batch => batch.events().count(),
            })
            .ok_or(ExecutionError::Capacity)?;
        self.events.push(batch);
        Ok(())
    }
    fn event_count(&self) -> usize {
        self.event_count
    }
    fn binding(&self, core: &mut CoreMutation<'_>) -> Result<GeometryBinding, ExecutionError> {
        Ok(GeometryBinding::new(
            self.candidate,
            core.state.geometry_revision(),
            core.journal.next_provider_serial()?,
        ))
    }
    fn actor<'a>(
        &self,
        core: &'a CoreMutation<'_>,
        handle: EntityHandle,
    ) -> Result<&'a str, ExecutionError> {
        Ok(&core
            .state
            .physical
            .entities
            .resolve(handle)
            .ok_or(ExecutionError::MissingActor)?
            .id)
    }
    fn begin_navigation_gate(
        &mut self,
        core: &CoreMutation<'_>,
        after: NavigationAfter,
        budget: &ByteBudget,
    ) -> Result<(), AdvanceError> {
        if self.navigation_gate.is_some() || self.navigation_after.is_some() {
            return Err(invalid().into());
        }
        self.navigation_gate = Some(NavigationGate::prepare(core, self.candidate, budget)?);
        self.navigation_after = Some(after);
        Ok(())
    }
    fn begin_scope(
        &mut self,
        core: &mut CoreMutation<'_>,
        budget: &ByteBudget,
    ) -> Result<(), AdvanceError> {
        core.begin_received_value_scope()?;
        core.journal.current.begin_attention_preparation()?;
        self.policies = Some(RoutinePolicyCache::new(
            core.state.installed.clone(),
            budget,
        )?);
        self.saved_interval = core.state.physical.header.native_interval.take();
        if self.mechanics.is_some() {
            self.saved_interval = None;
        }
        Ok(())
    }
    fn stage_event(
        &mut self,
        core: &mut CoreMutation<'_>,
        staged: StagedOccurrence,
        destination: EventDestination,
        budget: &ByteBudget,
    ) -> Result<(), AdvanceError> {
        let reservation = budget.reserve(size_of::<ExpectedEvent>() + staged.id.len())?;
        self.expected = Some(ExpectedEvent {
            id: staged.id.clone(),
            order: staged.order,
            sequence: staged.sequence,
            _reservation: reservation,
        });
        let begun =
            begin_staged_occurrence(core, staged, budget).map_err(CommandOperationError::from)?;
        let binding = self.binding(core)?;
        self.event = Some(
            EventCursor::prepare(
                core,
                begun,
                binding,
                EventAccountPlacement::Immediate,
                budget,
            )
            .map_err(CommandOperationError::from)?,
        );
        self.event_destination = Some(destination);
        Ok(())
    }
    pub(crate) fn request_publication(&mut self) {
        self.publication_requested = true;
        // Continue parks here only after the complete motion/receiving endpoint.
        // Initial admission still has to complete its first coherent slice.
        if self.phase == Phase::Begin && self.motion_slices > 0 {
            self.phase = Phase::Publish;
        }
    }
    pub(crate) fn abort(&mut self, core: &mut CoreMutation<'_>) -> Result<(), ExecutionError> {
        if let Some(command) = &mut self.command {
            command.abort(core)?;
        }
        if let Some(plan) = &mut self.plan {
            plan.abort(core)?;
        }
        if let Some(child) = self.child.take() {
            core.journal.rollback_to(core.state, child)?;
        }
        self.phase = Phase::Done;
        Ok(())
    }
    pub(crate) fn step<'a>(
        &'a mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<AdvanceAnswer>,
        budget: &ByteBudget,
    ) -> Result<AdvanceStep<'a>, AdvanceError> {
        let progress = match self.drive(core, answer, budget) {
            Ok(progress) => progress,
            Err(error) => {
                self.abort(core)?;
                return Err(error);
            }
        };
        Ok(match progress {
            Progress::Continue => AdvanceStep::Continue,
            Progress::Geometry => {
                AdvanceStep::Geometry(self.geometry_request().ok_or_else(invalid)?)
            }
            Progress::Collation => AdvanceStep::Collation(
                self.preparation
                    .as_ref()
                    .map(ParticipantPreparation::request)
                    .or_else(|| {
                        self.forage
                            .as_ref()
                            .and_then(ForageChoice::collation_request)
                    })
                    .or_else(|| {
                        self.territorial
                            .as_ref()
                            .and_then(TerritorialReview::collation)
                    })
                    .ok_or_else(invalid)?,
            ),
            Progress::Event => AdvanceStep::Event(self.event.as_mut().ok_or_else(invalid)?),
            Progress::Participation => {
                AdvanceStep::Participation(self.participation.as_mut().ok_or_else(invalid)?)
            }
            Progress::Plan => AdvanceStep::Plan(self.plan.as_mut().ok_or_else(invalid)?),
            Progress::Command => AdvanceStep::Command(self.command.as_mut().ok_or_else(invalid)?),
            Progress::Perception => {
                AdvanceStep::Perception(self.perception.as_mut().ok_or_else(invalid)?)
            }
            Progress::Complete(value) => AdvanceStep::Complete(value),
        })
    }
}
enum Progress {
    Participation,
    Continue,
    Geometry,
    Collation,
    Event,
    Plan,
    Command,
    Perception,
    Complete(CompletedAdvance),
}
mod drive;
