//! Leases describe a tab's current intention. Native still decides whether
//! and how a character moves. Only the real clock credits a lease with time.

use crate::authority::{AccessError, Authority, AuthorizedScope, Capability, RequestScope};
use crate::player_command::{
    AttackReviews, ReleaseReviewRequest, StagedLateReview, prepare_late_review,
};
use crate::world::WorldError;
use indexmap::IndexMap;
use openlegend_simulation::runtime::{RuntimeError, TimedReleaseReview};
use openlegend_simulation::values::deserialize_present_option;
use openlegend_simulation::{
    execution::StorageArrival,
    host::{ByteBudget, ByteReservation, Settlement, map_storage},
    identity::MAX_SAFE_INTEGER,
    runtime::{
        AdmittedWorldInput, Direction, NativeWorldSession, ReleaseInput as RuntimeReleaseInput,
        RuntimeClock, RuntimePlayerInputState, SteeringInput, SteeringWait,
    },
};
use serde::{Deserialize, Serialize};
use std::{
    collections::VecDeque,
    sync::{Arc, Mutex},
    time::Duration,
};
use tokio::sync::watch;
use tokio::time::Instant;
use uuid::Uuid;

mod attack;
mod movement;
mod steering;
pub(crate) mod trip;
pub(crate) use attack::{
    AttackControl, AttackOperation, AttackTurn, ReleaseRenewal, ReviewedAttack,
};
use attack::{AttackState, ReleaseProof};
use movement::Movement;
pub(crate) use movement::MovementMode;
use steering::{SteeringClock, SteeringHistory, SteeringTiming};

const EXPIRES: Duration = Duration::from_millis(250);
const RENEWS: Duration = Duration::from_millis(100);
const MAX_CLOSED_STEERING: usize = 32;

#[derive(Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct InputScope {
    pub(crate) revision: u64,
    input_epoch: Uuid,
    movement_intent: u64,
    movement_pending: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    walk: Option<InstalledWalk>,
    movement_input_token: Uuid,
    attack_input_token: Uuid,
    renewal_interval_ms: u64,
    expiry_ms: u64,
}

#[derive(Clone, Copy, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct SteeringProfile {
    pub(crate) base_metres_per_game_second: f64,
    pub(crate) max_metres_per_game_second: f64,
    pub(crate) can_steer: bool,
    pub(crate) max_slope: f64,
    pub(crate) effective_at: f64,
}

#[derive(Clone, Copy, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct SteeringProgress {
    #[serde(skip_serializing_if = "Option::is_none")]
    admitted_sequence: Option<u64>,
    retired_through: u64,
    // Includes accepted time from directions retired between publications.
    total_game_seconds: f64,
    active: Option<ActiveSteeringProgress>,
}

#[derive(Clone, Copy, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct ActiveSteeringProgress {
    sequence: u64,
    game_seconds: f64,
}

#[derive(Clone)]
pub(crate) struct InputView {
    pub(crate) walk: Option<WalkRef>,
    pub(crate) scope: InputScope,
    pub(crate) profile: Option<SteeringProfile>,
    pub(crate) progress: SteeringProgress,
}

#[derive(Deserialize)]
#[serde(
    tag = "kind",
    rename_all = "lowercase",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub(crate) enum InputUpdate {
    Destination {
        input_epoch: Uuid,
        movement_intent: u64,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        position: Option<openlegend_simulation::state::SurfacePoint>,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        known_place: Option<crate::player_command::PlaceReference>,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        storage_approach: Option<StorageSelection>,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        known_plot: Option<crate::player_references::PlotSelection>,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        choice: Option<String>,
    },
    Stop {
        input_epoch: Uuid,
        movement_intent: u64,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        target_walk: Option<WalkRef>,
    },
    Steer(SteeringUpdate),
    Renew {
        input_epoch: Uuid,
        renewal_sequence: u64,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        movement: Option<MovementRenewal>,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        pending_release: Option<ReleaseRenewal>,
    },
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SteeringUpdate {
    input_epoch: Uuid,
    movement_input_token: Uuid,
    movement_sequence: u64,
    movement_intent: u64,
    direction: Direction,
    timing: SteeringTiming,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct MovementRenewal {
    movement_intent: u64,
    movement_input_token: Uuid,
    movement_sequence: u64,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct WalkRef {
    pub(crate) input_epoch: Uuid,
    pub(crate) movement_intent: u64,
}

impl WalkRef {
    pub(crate) fn valid(&self) -> bool {
        (1..=MAX_SAFE_INTEGER).contains(&self.movement_intent)
    }
}

#[derive(Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
struct InstalledWalk {
    #[serde(flatten)]
    reference: WalkRef,
    action_id: Arc<str>,
}

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct InputOutcome<M = &'static str, C = &'static str> {
    ok: bool,
    code: C,
    message: M,
    input_scope: InputScope,
    #[serde(skip_serializing_if = "Option::is_none")]
    movement_accepted: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    release_accepted: Option<bool>,
}

struct Window {
    wait: Option<SteeringWait>,
    host_start: Instant,
    host_stop: Option<Instant>,
    starts: f64,
    ends: f64,
    expires: Instant,
    direction: Direction,
    renewal: u64,
    game_seconds: f64,
}

struct ClosedWindow {
    sequence: u64,
    window: Window,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct StorageSelection {
    pub(crate) container_id: String,
    pub(crate) root_id: String,
    pub(crate) placement_revision: u64,
    pub(crate) geometry_revision: u64,
}

pub(crate) fn valid_input_id(text: &str) -> bool {
    !text.is_empty()
        && text.len() <= 120
        && text
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-' | b'.' | b':'))
}

impl StorageSelection {
    pub(crate) fn valid(&self) -> bool {
        self.root_id.starts_with("contact-")
            && valid_input_id(&self.root_id)
            && valid_input_id(&self.container_id)
            && self.placement_revision <= MAX_SAFE_INTEGER
            && self.geometry_revision <= MAX_SAFE_INTEGER
    }
}

/// Only this controller can turn a successful approach into one inspection.
/// An active route is always identified by scope.walk, never by its selection.
struct StorageApproach {
    reference: WalkRef,
    selection: Arc<StorageSelection>,
    arrival: Option<u64>,
}

pub(crate) struct StorageWalk {
    pub(crate) selection: Arc<StorageSelection>,
    pub(crate) life: Option<u64>,
    pub(crate) plan_generation: u64,
}

struct Input {
    audience: Arc<AuthorizedScope>,
    life: Option<u64>,
    paused: bool,
    scope: InputScope,
    sequence: u64,
    trip: Option<trip::Comparison>,
    history: SteeringHistory,
    movement: Option<Movement>,
    storage: Option<StorageApproach>,
    notices: watch::Sender<u64>,
    total_game_seconds: f64,
    steering: Option<Window>,
    closed_steering: VecDeque<ClosedWindow>,
    attack: AttackState,
    profile: Option<SteeringProfile>,
    published: Option<(u64, InputView)>,
    held_for_advance: Option<u64>,
    _custody: ByteReservation,
}

pub(crate) enum ClockInputReset {
    Suspended,
    PauseChanged(bool),
    NewEpoch,
}

struct State {
    actors: IndexMap<String, Input>,
    advance_serial: u64,
    active_advance: Option<u64>,
    custody: ByteReservation,
    clock: Option<ClockAccount>,
    steering_clock: SteeringClock,
    accepted_at: f64,
}

#[derive(Clone, Copy)]
struct ClockAccount {
    through: Instant,
    frontier: f64,
    ratio: f64,
}

pub(crate) struct WorldInputs {
    state: Mutex<State>,
    authority: Arc<Authority>,
    budget: ByteBudget,
    maximum: usize,
    reviews: Arc<AttackReviews>,
}

pub(crate) struct InputSnapshot {
    values: Vec<AdmittedWorldInput>,
    proofs: Vec<InputProof>,
    storage_arrivals: Option<(Vec<StorageArrival>, ByteReservation)>,
    holder: Option<(Arc<WorldInputs>, u64)>,
    _custody: ByteReservation,
}

pub(crate) struct TimedReviewUpdates {
    entries: Vec<(StagedLateReview, Arc<AuthorizedScope>)>,
    _custody: ByteReservation,
}

struct InputProof {
    permit: Arc<AuthorizedScope>,
    steering: Option<OfferedWindow>,
    release: Option<ReleaseProof>,
}

struct OfferedWindow {
    // An outer Some stages a change. An inner None releases an old claim.
    // Only record_accepted may publish it to this token and direction edge.
    settled_wait: Option<Option<SteeringWait>>,
    sequence: u64,
    token: Uuid,
    starts: f64,
    ends: f64,
}

impl WorldInputs {
    pub(crate) fn new(
        authority: Arc<Authority>,
        budget: ByteBudget,
        maximum: usize,
        review_capacity: usize,
    ) -> Result<Self, AccessError> {
        let custody = budget
            .reserve(SteeringClock::STORAGE_BYTES)
            .map_err(|_| AccessError::Busy)?;
        Ok(Self {
            authority,
            budget,
            maximum,
            reviews: Arc::new(AttackReviews::new(review_capacity)),
            state: Mutex::new(State {
                actors: IndexMap::new(),
                advance_serial: 0,
                active_advance: None,
                custody,
                clock: None,
                steering_clock: SteeringClock::default(),
                accepted_at: 0.0,
            }),
        })
    }

    pub(crate) fn reviews(&self) -> &Arc<AttackReviews> {
        &self.reviews
    }

    pub(crate) fn capacity(&self) -> usize {
        self.maximum
    }

    /// Take the completed match before entering authority.current_view. Admission
    /// still checks current contact, life, eligibility and the plan generation.
    pub(crate) fn storage_walk(
        &self,
        audience: &AuthorizedScope,
        reference: &WalkRef,
        container_id: &str,
    ) -> Result<Option<StorageWalk>, AccessError> {
        let state = self.state.lock().map_err(|_| AccessError::Availability)?;
        Ok(state
            .actors
            .get(&audience.scope.actor_id)
            .filter(|input| {
                same_controller(&input.audience.scope, &audience.scope) && !input.paused
            })
            .and_then(|input| {
                let storage = input.storage.as_ref()?;
                if storage.reference != *reference || storage.selection.container_id != container_id
                {
                    return None;
                }
                Some(StorageWalk {
                    selection: storage.selection.clone(),
                    life: input.life,
                    plan_generation: storage.arrival?,
                })
            }))
    }

    pub(crate) fn settle_storage_inspection(
        &self,
        audience: &AuthorizedScope,
        reference: &WalkRef,
        inspected: bool,
        settle: impl FnOnce(bool) -> Result<Settlement, WorldError>,
    ) -> Result<Settlement, WorldError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        let Some(input) = state
            .actors
            .get_mut(&audience.scope.actor_id)
            .filter(|input| {
                same_controller(&input.audience.scope, &audience.scope) && !input.paused
            })
            .filter(|input| {
                input.storage.as_ref().is_some_and(|storage| {
                    storage.reference == *reference && storage.arrival.is_some()
                })
            })
        else {
            return settle(false);
        };
        let outcome = settle(true)?;
        if inspected && outcome == Settlement::Accepted {
            input.storage = None;
        }
        Ok(outcome)
    }

    /// Only the current controller can observe this channel. A stream keeps its
    /// receiver until the controller or physical life changes.
    pub(crate) fn subscribe(
        &self,
        audience: &AuthorizedScope,
    ) -> Result<Option<watch::Receiver<u64>>, AccessError> {
        let state = self.state.lock().map_err(|_| AccessError::Availability)?;
        self.authority
            .current(audience, Capability::Play, false, |scope, controls| {
                state
                    .actors
                    .get(&scope.actor_id)
                    .filter(|input| controls && same_controller(scope, &input.audience.scope))
                    .map(|input| input.notices.subscribe())
            })
    }

    pub(crate) fn stage_timed_reviews(
        &self,
        snapshot: &InputSnapshot,
        offers: &[TimedReleaseReview],
        budget: &ByteBudget,
    ) -> Result<TimedReviewUpdates, RuntimeError> {
        let bytes = offers
            .len()
            .checked_mul(std::mem::size_of::<(StagedLateReview, Arc<AuthorizedScope>)>())
            .ok_or(openlegend_simulation::host::CapacityError)?;
        let custody = budget.reserve(bytes)?;
        let mut prepared = Vec::with_capacity(offers.len());
        for offer in offers {
            let (scope, request) = snapshot
                .proofs
                .iter()
                .filter_map(|proof| Some((&proof.permit, &proof.release.as_ref()?.review_request)))
                .find(|(scope, request)| {
                    scope.scope.actor_id == offer.actor_id()
                        && request.action() == Some(offer.action_id())
                })
                .ok_or_else(|| {
                    RuntimeError::application_refused("Native release review has no input proof.")
                })?;
            let staged = prepare_late_review(scope, request.clone(), offer, budget)?;
            prepared.push((staged, scope.clone()));
        }
        self.reviews
            .reserve_slots(offers.iter().map(TimedReleaseReview::actor_id))
            .map_err(WorldError::candidate_refusal)?;
        Ok(TimedReviewUpdates {
            entries: prepared,
            _custody: custody,
        })
    }

    pub(crate) fn publish_timed_reviews(&self, reviews: &TimedReviewUpdates) {
        if reviews.entries.is_empty() {
            return;
        }
        let mut state = self.state.lock().expect("accepted input owner is intact");
        for (review, scope) in &reviews.entries {
            let actor = &scope.scope.actor_id;
            let current = state.actors.get(actor).is_some_and(|input| {
                same_controller(&input.audience.scope, &scope.scope)
                    && input.attack.matches_review_request(&review.request)
            });
            if !current {
                continue;
            }
            let input = &mut state.actors[actor];
            let Ok(revision) = input.next_revision() else {
                continue;
            };
            input.replace_movement_token(revision, Uuid::new_v4());
            input.attack.end_pending_review();
            self.reviews.publish_late(review.pending.clone());
        }
    }

    /// Freeze the route and steering with this pose under the accepted world
    /// turn. A private update may have advanced without a native publication.
    pub(crate) fn for_view(
        &self,
        audience: Arc<AuthorizedScope>,
        facts: RuntimePlayerInputState,
        paused: bool,
        profile: Option<SteeringProfile>,
        revision: u64,
        fresh_state: bool,
        active_walk_action: Option<&str>,
    ) -> Result<InputView, AccessError> {
        self.use_input(audience, facts, paused, None, |input, _| {
            if input
                .scope
                .walk
                .as_ref()
                .is_some_and(|walk| Some(walk.action_id.as_ref()) != active_walk_action)
            {
                input.retire_walk();
                input.publish(input.next_revision()?);
            }
            if !fresh_state
                && let Some((published, cached)) = &input.published
                && *published == revision
                && cached.scope.revision == input.scope.revision
            {
                return Ok(cached.clone());
            }
            if !matches!((input.profile, profile), (Some(previous), Some(next))
                if previous.base_metres_per_game_second == next.base_metres_per_game_second
                    && previous.max_metres_per_game_second == next.max_metres_per_game_second
                    && previous.can_steer == next.can_steer
                    && previous.max_slope == next.max_slope)
            {
                input.profile = profile;
            }
            let view = InputView {
                walk: input.scope.walk.as_ref().map(|walk| walk.reference),
                scope: input.scope.clone(),
                profile: input.profile,
                progress: input.progress(),
            };
            input.published = Some((revision, view.clone()));
            Ok(view)
        })?
    }

    pub(crate) fn update(
        &self,
        audience: Arc<AuthorizedScope>,
        facts: RuntimePlayerInputState,
        clock: RuntimeClock,
        received: Instant,
        update: &InputUpdate,
        live_pending_release: Option<&str>,
    ) -> Result<InputOutcome, AccessError> {
        self.use_input(audience, facts, clock.paused, Some(received), |input, _| {
            input.renew(update, received, live_pending_release)
        })
    }

    /// During a private elapsed turn, renew only input lanes already checked
    /// against the accepted actor. A stale claim in one lane cannot block a
    /// current claim in the other. New motion needs a world turn. The
    /// movement owner can close an eligible direction in time for
    /// the in-flight candidate's final input checks.
    pub(crate) fn update_during_advance(
        &self,
        audience: &AuthorizedScope,
        update: &InputUpdate,
        received: Instant,
    ) -> Result<Option<InputOutcome>, AccessError> {
        match update {
            InputUpdate::Renew { .. } => update.validate_renewal()?,
            _ => return Ok(None),
        }
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        let Some(advance) = state.active_advance else {
            return Ok(None);
        };
        let actor = &audience.scope.actor_id;
        if !state
            .actors
            .get(actor)
            .is_some_and(|input| same_controller(&input.audience.scope, &audience.scope))
        {
            return Ok(None);
        }
        self.authority
            .current(audience, Capability::Play, true, |_, _| {
                let now = Instant::now();
                expire_inputs(&mut state, actor, received, now)?;
                let input = &mut state.actors[actor];
                let release = match update {
                    InputUpdate::Renew {
                        movement,
                        pending_release,
                        renewal_sequence,
                        ..
                    } => {
                        let movement_current = movement.as_ref().is_some_and(|request| {
                            input.matches_movement_renewal(request, *renewal_sequence)
                        });
                        if movement_current && input.held_for_advance != Some(advance) {
                            return Ok(None);
                        }
                        let release = pending_release.as_ref().filter(|request| {
                            input.attack.matches_renewal(
                                request,
                                input.scope.attack_input_token,
                                *renewal_sequence,
                                now,
                            )
                        });
                        if (!movement_current && release.is_none())
                            || (release.is_some() && !input.attack.checked_for_advance(advance))
                        {
                            return Ok(None);
                        }
                        release.map(ReleaseRenewal::action_id)
                    }
                    _ => return Ok(None),
                };
                Ok(Some(input.renew(update, received, release)))
            })?
    }

    fn use_input<T>(
        &self,
        audience: Arc<AuthorizedScope>,
        facts: RuntimePlayerInputState,
        paused: bool,
        received: Option<Instant>,
        use_input: impl FnOnce(&mut Input, Option<ClockAccount>) -> T,
    ) -> Result<T, AccessError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        self.authority
            .current(&audience, Capability::Play, true, |scope, _| {
                let now = Instant::now();
                let same_body = state.actors.get(&scope.actor_id).filter(|input| {
                    same_controller(scope, &input.audience.scope)
                        && input.life == facts.physical_life
                });
                if let Some(prior) = same_body {
                    if prior.paused != paused {
                        let input = &mut state.actors[&scope.actor_id];
                        input.reset_controls(input.next_revision()?);
                        input.paused = paused;
                    }
                } else {
                    if !state.actors.contains_key(&scope.actor_id)
                        && state.actors.len() >= self.maximum
                    {
                        // Prefer a finished walk. A disconnected controller's last
                        // binding must never keep a new controller out.
                        let mut idle = None;
                        for (index, input) in state.actors.values().enumerate() {
                            if !input.scope.movement_pending
                                && !input.attack.held(now)
                                && input
                                    .steering
                                    .as_ref()
                                    .is_none_or(|window| window.expires <= now)
                                && input.closed_steering.is_empty()
                            {
                                if input.scope.walk.is_none() {
                                    idle = Some(index);
                                    break;
                                }
                                idle.get_or_insert(index);
                            }
                        }
                        state
                            .actors
                            .swap_remove_index(idle.ok_or(AccessError::Busy)?);
                    }
                    if state.actors.len() == state.actors.capacity() {
                        let capacity = state
                            .actors
                            .len()
                            .checked_mul(2)
                            .and_then(|v| v.checked_add(4))
                            .ok_or(AccessError::Busy)?;
                        let bytes = map_storage::<String, Input>(capacity)
                            .and_then(|bytes| bytes.checked_add(SteeringClock::STORAGE_BYTES))
                            .ok_or(AccessError::Busy)?
                            .max(state.custody.bytes());
                        let growing = self.budget.reserve(bytes).map_err(|_| AccessError::Busy)?;
                        state.actors.try_reserve(1).map_err(|_| AccessError::Busy)?;
                        state.custody = growing;
                    }
                    // Reserve the bounded edge history, all open/closed direction slots
                    // and the short IDs/handles retained for both input lanes.
                    let custody = self.budget.reserve(8192).map_err(|_| AccessError::Busy)?;
                    let revision = match state.actors.get(&scope.actor_id) {
                        Some(prior) if same_controller(scope, &prior.audience.scope) => {
                            prior.next_revision()?
                        }
                        _ => 1,
                    };
                    state.actors.insert(
                        scope.actor_id.clone(),
                        Input {
                            audience: audience.clone(),
                            life: facts.physical_life,
                            paused,
                            sequence: 0,
                            trip: None,
                            history: SteeringHistory::new(now),
                            total_game_seconds: 0.0,
                            steering: None,
                            closed_steering: VecDeque::with_capacity(MAX_CLOSED_STEERING),
                            attack: AttackState::default(),
                            profile: None,
                            published: None,
                            notices: watch::Sender::new(revision),
                            held_for_advance: None,
                            scope: InputScope {
                                revision,
                                input_epoch: Uuid::new_v4(),
                                movement_intent: 0,
                                movement_pending: false,
                                walk: None,
                                movement_input_token: Uuid::new_v4(),
                                attack_input_token: Uuid::new_v4(),
                                renewal_interval_ms: RENEWS.as_millis() as u64,
                                expiry_ms: EXPIRES.as_millis() as u64,
                            },
                            movement: None,
                            storage: None,
                            _custody: custody,
                        },
                    );
                }
                let account = state.clock;
                expire_inputs(&mut state, &scope.actor_id, received.unwrap_or(now), now)?;
                let input = &mut state.actors[&scope.actor_id];
                input.retire_unavailable_steering(facts)?;
                Ok(use_input(input, account))
            })?
    }

    pub(crate) fn exclude(&self, reason: ClockInputReset) -> Result<(), AccessError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        // The tick can observe a pause the operator already published. A
        // second reset would invalidate a newly issued, permitted paused Stop.
        if let ClockInputReset::PauseChanged(paused) = reason
            && state.clock.is_none()
            && state.actors.values().all(|input| input.paused == paused)
        {
            return Ok(());
        }
        self.reviews
            .clear()
            .map_err(|_| AccessError::Availability)?;
        state.clock = None;
        state.steering_clock = SteeringClock::default();
        state.accepted_at = 0.;
        match reason {
            ClockInputReset::NewEpoch => state.actors.clear(),
            ClockInputReset::Suspended | ClockInputReset::PauseChanged(_) => {
                for input in state.actors.values_mut() {
                    if let ClockInputReset::PauseChanged(paused) = reason {
                        input.paused = paused;
                    }
                    input.reset_controls(input.next_revision()?);
                }
            }
        }
        Ok(())
    }

    pub(crate) fn hide_actor(
        &self,
        scope: &RequestScope,
        connected: bool,
    ) -> Result<(), AccessError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        let actor = &scope.actor_id;
        self.reviews
            .clear_actor(actor)
            .map_err(|_| AccessError::Availability)?;
        // A live stream waits for a higher private revision even while paused.
        // Keep its channel and committed walk, never its held input or auto-open.
        if connected
            && let Some(input) = state.actors.get_mut(actor)
            && same_controller(scope, &input.audience.scope)
        {
            input.reset_controls(input.next_revision()?);
        } else {
            state.actors.swap_remove(actor);
        }
        Ok(())
    }

    pub(crate) fn accept_inputs<T>(
        &self,
        snapshot: &InputSnapshot,
        accept: impl FnOnce() -> T,
    ) -> Result<T, AccessError> {
        if snapshot.holder.is_none() {
            return Ok(accept());
        }
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        snapshot.end_advance(&mut state);
        let now = Instant::now();
        for proof in &snapshot.proofs {
            let current = state
                .actors
                .get(&proof.permit.scope.actor_id)
                .ok_or(AccessError::Changed)?;
            let steering = proof.steering.as_ref().is_none_or(|offered| {
                current.scope.movement_input_token == offered.token
                    && current.window(offered.sequence).is_some_and(|window| {
                        // A closed interval was accepted before its live lease
                        // expired. The original times still bind this draft
                        // even if the clock could only apply it later.
                        (window.host_stop.is_some() || window.expires > now)
                            && window.starts == offered.starts
                            && window.ends >= offered.ends
                    })
            });
            let release = proof.release.as_ref().is_none_or(|release| {
                current
                    .attack
                    .accepts(release, current.scope.attack_input_token, now)
            });
            if !steering || !release {
                return Err(AccessError::Changed);
            }
        }
        self.authority.current_inputs(
            snapshot.proofs.iter().map(|proof| proof.permit.as_ref()),
            accept,
        )
    }

    /// Publish only settled time using the window this candidate actually saw.
    /// The clock calls this inside the same turn as its accepted publication.
    pub(crate) fn record_accepted(
        &self,
        snapshot: &InputSnapshot,
        previous_at: f64,
        accepted_at: f64,
    ) -> Result<(), AccessError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        state.accepted_at = accepted_at;
        let State { actors, clock, .. } = &mut *state;
        if let Some((arrivals, _)) = &snapshot.storage_arrivals {
            for arrival in arrivals {
                if let Some(input) = actors.get_mut(&arrival.actor_id)
                    && input.life == arrival.physical_life
                    && let Some(walk) = &input.scope.walk
                    && walk.action_id.as_ref() == arrival.action_id
                    && let Some(storage) = &mut input.storage
                    && storage.reference == walk.reference
                {
                    storage.arrival = Some(arrival.plan_generation);
                    input.scope.walk = None;
                    input.publish(input.next_revision()?);
                }
            }
        }
        let credited = clock.map(|account| account.through);
        // Snapshot groups windows by controller. One accepted cut needs
        // only one lookup and one wake, even when several turns settled.
        for batch in snapshot
            .proofs
            .chunk_by(|a, b| Arc::ptr_eq(&a.permit, &b.permit))
        {
            let Some(input) = actors.get_mut(&batch[0].permit.scope.actor_id) else {
                continue;
            };
            let mut changed = false;
            for proof in batch {
                let Some(offered) = &proof.steering else {
                    continue;
                };
                let seconds = accepted_at.min(offered.ends) - previous_at.max(offered.starts);
                if seconds <= 0. || input.scope.movement_input_token != offered.token {
                    continue;
                }

                // A switch between the final gate and protected publication
                // can close the window, but cannot undo its committed prefix.
                if let Some(window) = input.window_mut(offered.sequence) {
                    if let Some(wait) = &offered.settled_wait {
                        window.wait.clone_from(wait);
                    }
                    window.game_seconds += seconds;
                }
                input.total_game_seconds += seconds;
                changed = true;
                if input.closed_steering.front().is_some_and(|closed| {
                    closed.sequence == offered.sequence
                        && closed.window.settled(credited, accepted_at)
                }) {
                    input.closed_steering.pop_front();
                }
            }
            if changed {
                input.publish_progress(input.next_revision()?);
            }
        }
        Ok(())
    }

    /// Only the host's real elapsed interval credits movement. The stored
    /// frontier lets an intention arriving between offers begin at its own time.
    /// A changed clock speed uses the old rate for this interval and admits
    /// new intentions at the next rate from the very same cut.
    pub(crate) fn credit(
        &self,
        from: Instant,
        to: Instant,
        frontier: f64,
        ratio: f64,
        next_ratio: Option<f64>,
    ) -> Result<(), AccessError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        let end = frontier + to.saturating_duration_since(from).as_secs_f64() * ratio;
        state.clock = Some(ClockAccount {
            through: to,
            frontier: end,
            ratio: next_ratio.unwrap_or(ratio),
        });
        state.steering_clock.record(from, to, frontier, ratio);
        for input in state.actors.values_mut() {
            for window in input
                .closed_steering
                .iter_mut()
                .map(|closed| &mut closed.window)
                .chain(input.steering.iter_mut())
            {
                window.credit(from, to, frontier, ratio);
            }
            input.attack.credit(from, to, frontier, ratio);
        }
        Ok(())
    }

    pub(crate) fn snapshot(
        self: &Arc<Self>,
        world: &NativeWorldSession,
        accepted_at: f64,
        offered_until: f64,
    ) -> Result<InputSnapshot, AccessError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        let now = Instant::now();
        let credited = state.clock.map(|account| account.through);
        state.accepted_at = accepted_at;
        let count = state
            .actors
            .values_mut()
            .map(|input| {
                let before = input.closed_steering.len();
                input
                    .closed_steering
                    .retain(|closed| !closed.window.settled(credited, accepted_at));
                if input.closed_steering.len() != before {
                    input.publish_progress(input.next_revision()?);
                }
                let live = input.steering.as_ref().is_some_and(|window| {
                    window.expires > now && window.overlaps(accepted_at, offered_until)
                }) || input.attack.live(now);
                Ok(input
                    .closed_steering
                    .iter()
                    .filter(|closed| closed.window.overlaps(accepted_at, offered_until))
                    .count()
                    + usize::from(live))
            })
            .sum::<Result<usize, AccessError>>()?;
        // Bound the independently owned native input carrier and scope refs.
        let bytes = count.checked_mul(1024).ok_or(AccessError::Busy)?;
        let custody = self.budget.reserve(bytes).map_err(|_| AccessError::Busy)?;
        let mut result = InputSnapshot {
            values: Vec::with_capacity(count),
            proofs: Vec::with_capacity(count),
            storage_arrivals: None,
            holder: None,
            _custody: custody,
        };
        let serial = state
            .advance_serial
            .checked_add(1)
            .ok_or(AccessError::Availability)?;
        // A later snapshot must never reuse marks written before a refusal.
        state.advance_serial = serial;
        let mut checked_input = false;
        for input in state.actors.values_mut() {
            let steering = input
                .steering
                .as_ref()
                .filter(|window| window.expires > now);
            let release = input.attack.live(now);
            let mut closed = input
                .closed_steering
                .iter()
                .filter(|closed| closed.window.overlaps(accepted_at, offered_until))
                .peekable();
            if steering.is_none() && !release && closed.peek().is_none() {
                continue;
            }
            let audience = &input.audience;
            if self
                .authority
                .current(audience, Capability::Play, true, |_, _| ())
                .is_err()
            {
                continue;
            }
            let scope = &audience.scope;
            let facts = world
                .player_input_direct(&scope.account_id, &scope.actor_id)
                .map_err(|_| AccessError::Changed)?;
            if facts.physical_life != input.life || !facts.alive {
                input.retire_unavailable_steering(facts)?;
                continue;
            }
            let token = input.scope.movement_input_token;
            if facts.can_steer {
                for closed in closed {
                    result.push(
                        audience,
                        token,
                        Some((closed.sequence, &closed.window)),
                        None,
                    );
                    checked_input = true;
                }
            }
            let steering = steering.filter(|_| facts.can_steer);
            if steering.is_some() {
                input.held_for_advance = Some(serial);
                checked_input = true;
            }
            // A new direction can start beyond this offer. Setting the
            // steering fast-path mark grants no motion before its window.
            let steering = steering.filter(|window| window.overlaps(accepted_at, offered_until));
            let release = if release {
                world
                    .with_player_attack(&scope.account_id, &scope.actor_id, |current| {
                        input.attack.snapshot(
                            now,
                            input.scope.attack_input_token,
                            serial,
                            |action| current == Some((action, true)),
                        )
                    })
                    .map_err(|_| AccessError::Changed)?
            } else {
                None
            };
            if steering.is_some() || release.is_some() {
                checked_input = true;
                result.push(
                    audience,
                    token,
                    steering.map(|window| (input.sequence, window)),
                    release,
                );
            }
            input.retire_unavailable_steering(facts)?;
        }
        if checked_input {
            state.active_advance = Some(serial);
            result.holder = Some((self.clone(), serial));
        }
        Ok(result)
    }
}

impl InputSnapshot {
    pub(crate) fn stage_storage_arrivals(
        &mut self,
        arrivals: &[StorageArrival],
        budget: &ByteBudget,
    ) -> Result<(), RuntimeError> {
        if !arrivals.is_empty() {
            let bytes = std::mem::size_of_val(arrivals)
                + arrivals
                    .iter()
                    .map(|arrival| arrival.actor_id.len() + arrival.action_id.len())
                    .sum::<usize>();
            let custody = budget.reserve(bytes)?;
            self.storage_arrivals = Some((arrivals.to_vec(), custody));
        }
        Ok(())
    }

    fn push(
        &mut self,
        audience: &Arc<AuthorizedScope>,
        token: Uuid,
        steering: Option<(u64, &Window)>,
        release: Option<(RuntimeReleaseInput, ReleaseProof)>,
    ) {
        let (release, release_proof) = release.map_or((None, None), |(release, proof)| {
            (Some(release), Some(proof))
        });
        self.values.push(AdmittedWorldInput {
            actor_id: audience.scope.actor_id.clone(),
            release,
            steering: steering.map(|(_, window)| {
                SteeringInput::admitted(
                    Direction {
                        x: window.direction.x,
                        z: window.direction.z,
                    },
                    window.starts,
                    window.ends,
                    window.wait.clone(),
                )
            }),
        });
        self.proofs.push(InputProof {
            permit: audience.clone(),
            steering: steering.map(|(sequence, window)| OfferedWindow {
                settled_wait: None,
                sequence,
                token,
                starts: window.starts,
                ends: window.ends,
            }),
            release: release_proof,
        });
    }

    pub(crate) fn stage_steering_wait(
        &mut self,
        original_slot: usize,
        wait: Option<&SteeringWait>,
    ) -> Result<(), RuntimeError> {
        let offered = self
            .proofs
            .get_mut(original_slot)
            .and_then(|proof| proof.steering.as_mut())
            .ok_or_else(|| {
                RuntimeError::application_refused(
                    "The held movement no longer matches its input snapshot.",
                )
            })?;
        offered.settled_wait = Some(wait.cloned());
        Ok(())
    }

    /// A candidate may finish before the end of its offer. Keep the exact
    /// movement it could have used. A release may act at an endpoint and
    /// retains its own proof even when the paired movement has not begun.
    pub(crate) fn trim_steering(&mut self, from: f64, through: f64) {
        self.proofs.retain_mut(|proof| {
            if let Some(window) = &mut proof.steering {
                window.ends = window.ends.min(through);
                if window.ends <= window.starts.max(from) {
                    proof.steering = None;
                }
            }
            proof.steering.is_some() || proof.release.is_some()
        });
    }

    pub(crate) fn take(&mut self) -> Vec<AdmittedWorldInput> {
        std::mem::take(&mut self.values)
    }

    fn end_advance(&self, state: &mut State) {
        if let Some((_, serial)) = self.holder.as_ref()
            && state.active_advance == Some(*serial)
        {
            state.active_advance = None;
        }
    }
}

impl Drop for InputSnapshot {
    fn drop(&mut self) {
        if let Some((owner, _)) = &self.holder
            && let Ok(mut state) = owner.state.lock()
        {
            self.end_advance(&mut state);
        }
    }
}

impl Input {
    // The same body may resume its committed walk after a pause or focus loss. All timed
    // inputs, their receipts, and authorization tokens belong to the old epoch.
    fn reset_controls(&mut self, revision: u64) {
        self.movement = None;
        self.trip = None;
        self.scope.movement_intent = 0;
        self.scope.movement_pending = false;
        self.scope.input_epoch = Uuid::new_v4();
        self.replace_movement_token(revision, Uuid::new_v4());
        self.scope.attack_input_token = Uuid::new_v4();
        self.attack = AttackState::default();
        self.profile = None;
    }

    /// A movement lease belongs to the eligible body that received it. Once an
    /// accepted read observes a loss of eligibility, a held key cannot revive it.
    fn retire_unavailable_steering(
        &mut self,
        facts: RuntimePlayerInputState,
    ) -> Result<(), AccessError> {
        if (facts.physical_life != self.life || !facts.can_steer)
            && (self.steering.is_some() || !self.closed_steering.is_empty())
        {
            self.replace_movement_token(self.next_revision()?, Uuid::new_v4());
        }
        Ok(())
    }

    /// A shared counter would reveal other controllers' input activity.
    fn next_revision(&self) -> Result<u64, AccessError> {
        (self.scope.revision < MAX_SAFE_INTEGER)
            .then_some(self.scope.revision + 1)
            .ok_or(AccessError::Availability)
    }

    fn publish(&mut self, revision: u64) {
        self.scope.revision = revision;
        self.notices.send_replace(revision);
    }

    fn publish_progress(&mut self, revision: u64) {
        if self.history.fenced && self.closed_steering.is_empty() {
            self.replace_movement_token(revision, Uuid::new_v4());
        } else {
            self.publish(revision);
        }
    }

    fn retire_walk(&mut self) {
        if let Some(walk) = self.scope.walk.take()
            && self
                .storage
                .as_ref()
                .is_some_and(|storage| storage.reference == walk.reference)
        {
            self.storage = None;
        }
    }

    fn replace_movement_token(&mut self, revision: u64, movement_token: Uuid) {
        self.scope.movement_input_token = movement_token;
        if self
            .movement
            .as_ref()
            .is_some_and(|m| m.mode == MovementMode::Steer)
            || (self.scope.movement_pending && !self.closed_steering.is_empty())
        {
            self.movement = None;
            self.scope.movement_pending = false;
        }
        self.sequence = 0;
        self.steering = None;
        self.closed_steering.clear();
        self.history.reset(Instant::now());
        self.storage = None;
        self.total_game_seconds = 0.0;
        self.held_for_advance = None;
        self.publish(revision);
    }

    fn window(&self, sequence: u64) -> Option<&Window> {
        if sequence == self.sequence && self.steering.is_some() {
            return self.steering.as_ref();
        }
        self.closed_steering
            .iter()
            .find(|closed| closed.sequence == sequence)
            .map(|closed| &closed.window)
    }

    fn window_mut(&mut self, sequence: u64) -> Option<&mut Window> {
        if sequence == self.sequence && self.steering.is_some() {
            return self.steering.as_mut();
        }
        self.closed_steering
            .iter_mut()
            .find(|closed| closed.sequence == sequence)
            .map(|closed| &mut closed.window)
    }

    fn matches_movement_renewal(&self, movement: &MovementRenewal, sequence: u64) -> bool {
        self.steering.as_ref().is_some_and(|window| {
            movement.movement_intent == self.scope.movement_intent
                && self.history.intent() == Some(movement.movement_intent)
                && movement.movement_input_token == self.scope.movement_input_token
                && movement.movement_sequence == self.sequence
                && (window.renewal + 1..=MAX_SAFE_INTEGER).contains(&sequence)
        })
    }

    fn progress(&self) -> SteeringProgress {
        // Clients replay directions in order. Retire an earlier direction
        // only after its last accepted pose is ready for the same view.
        let oldest = self
            .closed_steering
            .front()
            .map(|closed| (closed.sequence, &closed.window))
            .or_else(|| self.steering.as_ref().map(|window| (self.sequence, window)));
        let active = oldest.map(|(sequence, window)| ActiveSteeringProgress {
            sequence,
            game_seconds: window.game_seconds,
        });
        SteeringProgress {
            admitted_sequence: (self.history.intent() == Some(self.scope.movement_intent))
                .then_some(self.sequence),
            retired_through: active.map_or(self.sequence, |progress| progress.sequence - 1),
            total_game_seconds: self.total_game_seconds,
            active,
        }
    }

    fn stale_outcome(&self) -> InputOutcome {
        InputOutcome {
            ok: false,
            code: "input-stale",
            message: "These controls expired. Use a fresh deliberate input.",
            input_scope: self.scope.clone(),
            movement_accepted: None,
            release_accepted: None,
        }
    }

    fn renew(
        &mut self,
        update: &InputUpdate,
        received: Instant,
        live_pending_release: Option<&str>,
    ) -> InputOutcome {
        let mut result = self.stale_outcome();
        match update {
            InputUpdate::Renew {
                input_epoch,
                renewal_sequence,
                movement,
                pending_release,
            } if *input_epoch == self.scope.input_epoch => {
                // Both lanes share the packet's arrival time. Waiting for a
                // world turn cannot buy another lease for either control.
                let now = Instant::now();
                let expires = received + EXPIRES;
                let fresh = expires > now;
                let renewed = fresh
                    && movement.as_ref().is_some_and(|request| {
                        self.matches_movement_renewal(request, *renewal_sequence)
                    });
                if let Some(window) = self.steering.as_mut().filter(|_| renewed) {
                    window.renewal = *renewal_sequence;
                    window.expires = window.expires.max(expires);
                }
                let renewed_release = fresh
                    && pending_release.as_ref().is_some_and(|pending| {
                        self.attack.renew(
                            pending,
                            self.scope.attack_input_token,
                            *renewal_sequence,
                            now,
                            expires,
                            live_pending_release,
                        )
                    });
                if renewed || renewed_release {
                    result.ok = true;
                    result.code = "input-renewed";
                    result.message = "Active controls renewed.";
                }
                result.movement_accepted = movement.as_ref().map(|_| renewed);
                result.release_accepted = pending_release.as_ref().map(|_| renewed_release);
            }
            _ => {}
        }
        result
    }
}

fn expire_inputs(
    state: &mut State,
    actor: &str,
    movement_at: Instant,
    now: Instant,
) -> Result<(), AccessError> {
    if state.actors[actor]
        .steering
        .as_ref()
        .is_some_and(|window| window.expires <= movement_at)
    {
        let input = &mut state.actors[actor];
        input.replace_movement_token(input.next_revision()?, Uuid::new_v4());
    }
    expire_attack(state, actor, now)?;
    Ok(())
}

fn expire_attack(state: &mut State, actor: &str, now: Instant) -> Result<bool, AccessError> {
    if !state
        .actors
        .get(actor)
        .is_some_and(|input| input.attack.expired(now))
    {
        return Ok(false);
    }
    let input = &mut state.actors[actor];
    let revision = input.next_revision()?;
    input.scope.attack_input_token = Uuid::new_v4();
    input.attack = AttackState::default();
    input.publish(revision);
    Ok(true)
}

fn same_controller(first: &RequestScope, next: &RequestScope) -> bool {
    first.account_id == next.account_id
        && first.session_id == next.session_id
        && first.session_revision == next.session_revision
        && first.world_id == next.world_id
        && first.timeline_id == next.timeline_id
        && first.grant_revision == next.grant_revision
        && first.connection_id == next.connection_id
        && first.control_generation == next.control_generation
}
