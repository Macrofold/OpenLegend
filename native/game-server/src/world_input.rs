//! Leases describe a tab's current intention. Native still decides whether
//! and how a character moves. Only the real clock credits a lease with time.

use crate::authority::{AccessError, Authority, AuthorizedScope, Capability, RequestScope};
use crate::player_command::{AttackReviews, ReleaseReviewRequest, StagedLateReview, prepare_late_review};
use crate::world::WorldError;
use indexmap::IndexMap;
use openlegend_simulation::runtime::{RuntimeError, TimedReleaseReview};
use openlegend_simulation::{
    host::{ByteBudget, ByteReservation, map_storage},
    identity::MAX_SAFE_INTEGER,
    runtime::{
        AdmittedWorldInput, Direction, NativeWorldSession, ReleaseInput as RuntimeReleaseInput,
        RuntimeClock, RuntimePlayerInputState, SteeringInput,
    },
};
use serde::{Deserialize, Serialize};
use std::{
    collections::VecDeque,
    sync::{Arc, Mutex},
    time::Duration,
};
use tokio::time::Instant;
use uuid::Uuid;

mod attack;
pub(crate) use attack::{AttackControl, AttackOperation, AttackTurn, ReleaseRenewal, ReviewedAttack};
use attack::{AttackState, ReleaseProof, frontier};

const EXPIRES: Duration = Duration::from_millis(250);
const RENEWS: Duration = Duration::from_millis(100);
const MAX_CLOSED_STEERING: usize = 32;

#[derive(Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct InputScope {
    revision: u64,
    input_epoch: Uuid,
    movement_input_token: Uuid,
    attack_input_token: Uuid,
    renewal_interval_ms: u64,
    expiry_ms: u64,
}

#[derive(Clone, Copy, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct SteeringProfile {
    pub(crate) metres_per_game_second: f64,
    pub(crate) max_slope: f64,
    pub(crate) effective_at: f64,
}

#[derive(Clone, Copy, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct SteeringProgress {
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

pub(crate) struct InputView {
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
    Steer {
        input_epoch: Uuid,
        movement_input_token: Uuid,
        movement_sequence: u64,
        direction: Direction,
    },
    Renew {
        input_epoch: Uuid,
        renewal_sequence: u64,
        movement: Option<MovementRenewal>,
        pending_release: Option<ReleaseRenewal>,
    },
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct MovementRenewal {
    movement_input_token: Uuid,
    movement_sequence: u64,
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct MovementIntent {
    input_epoch: Uuid,
    movement_input_token: Uuid,
    sequence: u64,
}

impl MovementIntent {
    pub(crate) fn valid(self) -> bool {
        (1..=MAX_SAFE_INTEGER).contains(&self.sequence)
    }

    fn matches(self, input: &Input, audience: &AuthorizedScope) -> bool {
        same_controller(&input.audience.scope, &audience.scope)
            && input.scope.input_epoch == self.input_epoch
            && input.scope.movement_input_token == self.movement_input_token
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct InputOutcome {
    ok: bool,
    code: &'static str,
    message: &'static str,
    input_scope: InputScope,
    movement_accepted: Option<bool>,
    release_accepted: Option<bool>,
}

struct Window {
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

struct Input {
    audience: Arc<AuthorizedScope>,
    life: Option<u64>,
    paused: bool,
    scope: InputScope,
    sequence: u64,
    destination_sequence: u64,
    steering_intent_sequence: u64,
    total_game_seconds: f64,
    steering: Option<Window>,
    closed_steering: VecDeque<ClosedWindow>,
    attack: AttackState,
    profile: Option<SteeringProfile>,
    published_progress: Option<(u64, SteeringProgress)>,
    held_for_advance: Option<u64>,
    _custody: ByteReservation,
}

struct State {
    actors: IndexMap<String, Input>,
    revision: u64,
    advance_serial: u64,
    active_advance: Option<u64>,
    custody: ByteReservation,
    clock: Option<ClockAccount>,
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
    permits: Vec<Arc<AuthorizedScope>>,
    windows: Vec<InputProof>,
    holder: Option<(Arc<WorldInputs>, u64)>,
    _custody: ByteReservation,
}

pub(crate) struct TimedReviewUpdates {
    entries: Vec<(StagedLateReview, Arc<AuthorizedScope>)>,
    _custody: ByteReservation,
}

struct InputProof {
    steering: Option<OfferedWindow>,
    release: Option<ReleaseProof>,
}

struct OfferedWindow {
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
        let custody = budget.reserve(0).map_err(|_| AccessError::Busy)?;
        Ok(Self {
            authority,
            budget,
            maximum,
            reviews: Arc::new(AttackReviews::new(review_capacity)),
            state: Mutex::new(State {
                actors: IndexMap::new(),
                revision: 0,
                advance_serial: 0,
                active_advance: None,
                custody,
                clock: None,
            }),
        })
    }

    pub(crate) fn reviews(&self) -> &Arc<AttackReviews> {
        &self.reviews
    }

    // Record destination changes and Stop before either can wait for path work.
    // Keyboard steering shares this order while retaining its own lease and progress.
    pub(crate) fn supersede_destination(
        &self,
        audience: &AuthorizedScope,
        intent: MovementIntent,
    ) -> Result<bool, AccessError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        self.authority.current(audience, Capability::Play, true, |scope, _| {
            let Some(input) = state.actors.get_mut(&scope.actor_id) else {
                return false;
            };
            if !intent.matches(input, audience)
                || intent.sequence <= input.destination_sequence.max(input.steering_intent_sequence)
            {
                return false;
            }
            input.destination_sequence = intent.sequence;
            true
        })
    }

    pub(crate) fn with_current_destination<T>(
        &self,
        audience: &AuthorizedScope,
        intent: MovementIntent,
        accept: impl FnOnce(bool, Option<u64>) -> T,
    ) -> Result<T, AccessError> {
        let state = self.state.lock().map_err(|_| AccessError::Availability)?;
        let current = state.actors.get(&audience.scope.actor_id).filter(|input| {
            intent.matches(input, audience)
                && intent.sequence == input.destination_sequence
                && intent.sequence > input.steering_intent_sequence
        });
        Ok(accept(current.is_some(), current.and_then(|input| input.life)))
    }

    // A route can be preparing while the authoritative world is busy. Retire
    // older destinations when the key arrives, before waiting for steering.
    pub(crate) fn note_steering_intent(
        &self,
        audience: &AuthorizedScope,
        update: &InputUpdate,
    ) -> Result<(), AccessError> {
        let InputUpdate::Steer { input_epoch, movement_input_token, movement_sequence, direction } = update else {
            return Ok(());
        };
        if !(1..=MAX_SAFE_INTEGER).contains(movement_sequence) || !valid_direction(direction) {
            return Ok(());
        }
        let intent = MovementIntent {
            input_epoch: *input_epoch,
            movement_input_token: *movement_input_token,
            sequence: *movement_sequence,
        };
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        let Some(input) = state.actors.get_mut(&audience.scope.actor_id) else {
            return Ok(());
        };
        if intent.matches(input, audience) && intent.sequence > input.destination_sequence {
            self.authority.current(audience, Capability::Play, true, |_, _| {
                input.steering_intent_sequence = input.steering_intent_sequence.max(intent.sequence);
            })?;
        }
        Ok(())
    }

    pub(crate) fn stage_timed_reviews(
        &self,
        snapshot: &InputSnapshot,
        offers: &[TimedReleaseReview],
        budget: &ByteBudget,
    ) -> Result<TimedReviewUpdates, RuntimeError> {
        let bytes = offers.len().checked_mul(std::mem::size_of::<(StagedLateReview, Arc<AuthorizedScope>)>())
            .ok_or(openlegend_simulation::host::CapacityError)?;
        let custody = budget.reserve(bytes)?;
        let mut prepared = Vec::with_capacity(offers.len());
        for offer in offers {
            let (scope, request) = snapshot.permits.iter().zip(&snapshot.windows)
                .filter_map(|(scope, proof)| Some((scope, &proof.release.as_ref()?.review_request)))
                .find(|(scope, request)| scope.scope.actor_id == offer.actor_id()
                    && request.action() == Some(offer.action_id()))
                .ok_or_else(|| RuntimeError::application_refused("Native release review has no input proof."))?;
            let staged = prepare_late_review(scope, request.clone(), offer, budget)?;
            prepared.push((staged, scope.clone()));
        }
        self.reviews
            .reserve_slots(offers.iter().map(TimedReleaseReview::actor_id))
            .map_err(WorldError::candidate_refusal)?;
        Ok(TimedReviewUpdates { entries: prepared, _custody: custody })
    }

    pub(crate) fn publish_timed_reviews(&self, reviews: &TimedReviewUpdates) {
        if reviews.entries.is_empty() { return; }
        let mut state = self.state.lock().expect("accepted input owner is intact");
        for (review, scope) in &reviews.entries {
            let actor = &scope.scope.actor_id;
            let current = state.actors.get(actor).is_some_and(|input| {
                same_controller(&input.audience.scope, &scope.scope)
                    && input.attack.matches_review_request(&review.request)
            });
            if !current { continue; }
            let Ok(revision) = revision(&mut state) else { continue; };
            let input = &mut state.actors[actor];
            input.replace_movement_token(revision, Uuid::new_v4());
            input.attack.end_pending_review();
            self.reviews.publish_late(review.pending.clone());
        }
    }

    /// Freeze steering with the pose being prepared under the accepted world
    /// turn. Ordinary stream reads reuse the same progress within a publication
    /// revision. An explicit state read can recover input-only changes sooner.
    pub(crate) fn for_view(
        &self,
        audience: Arc<AuthorizedScope>,
        facts: RuntimePlayerInputState,
        paused: bool,
        profile: Option<SteeringProfile>,
        revision: u64,
        fresh_state: bool,
    ) -> Result<InputView, AccessError> {
        self.use_input(audience, facts, paused, |input, _| {
            if !matches!((input.profile, profile), (Some(previous), Some(next))
                if previous.metres_per_game_second == next.metres_per_game_second
                    && previous.max_slope == next.max_slope)
            {
                input.profile = profile;
            }
            let progress = match input.published_progress {
                Some((published, progress)) if !fresh_state && published == revision => progress,
                _ => {
                    let progress = input.progress();
                    if !fresh_state {
                        input.published_progress = Some((revision, progress));
                    }
                    progress
                }
            };
            InputView {
                scope: input.scope.clone(),
                profile: input.profile,
                progress,
            }
        })
    }

    pub(crate) fn update(
        &self,
        audience: Arc<AuthorizedScope>,
        facts: RuntimePlayerInputState,
        clock: RuntimeClock,
        update: InputUpdate,
        live_pending_release: Option<&str>,
    ) -> Result<InputOutcome, AccessError> {
        let now = Instant::now();
        self.use_input(audience, facts, clock.paused, |input, account| {
            let frontier = (!clock.paused && facts.alive && facts.can_steer)
                .then(|| frontier(account, clock.at, now));
            input.apply(&update, now, frontier, live_pending_release)
        })
    }

    /// During a private elapsed turn, renew only input lanes already checked
    /// against the accepted actor. A stale claim in one lane cannot block a
    /// current claim in the other. Settlement ends the serial before publication.
    pub(crate) fn update_during_advance(
        &self,
        audience: &AuthorizedScope,
        update: &InputUpdate,
    ) -> Result<Option<InputOutcome>, AccessError> {
        match update {
            InputUpdate::Renew { movement, pending_release, .. }
                if movement.is_some() || pending_release.is_some() => {}
            InputUpdate::Steer { direction, .. } if direction.x == 0.0 && direction.z == 0.0 => {}
            _ => return Ok(None),
        }
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        let Some(advance) = state.active_advance else {
            return Ok(None);
        };
        let actor = &audience.scope.actor_id;
        if !state.actors.get(actor).is_some_and(|input| {
            same_controller(&input.audience.scope, &audience.scope)
        }) {
            return Ok(None);
        }
        self.authority
            .current(audience, Capability::Play, true, |_, _| {
                let now = Instant::now();
                expire_inputs(&mut state, actor, now)?;
                let account = state.clock;
                let input = &mut state.actors[actor];
                let (release, cutoff) = match update {
                    InputUpdate::Renew { movement, pending_release, renewal_sequence, .. } => {
                        let movement_current = movement.as_ref().is_some_and(|request| {
                            input.matches_movement_renewal(request, *renewal_sequence)
                        });
                        if movement_current && input.held_for_advance != Some(advance) {
                            return Ok(None);
                        }
                        let release = pending_release.as_ref().filter(|request| {
                            input.attack.matches_renewal(
                                request, input.scope.attack_input_token, *renewal_sequence, now,
                            )
                        });
                        if (!movement_current && release.is_none())
                            || (release.is_some() && !input.attack.checked_for_advance(advance))
                        {
                            return Ok(None);
                        }
                        (release.map(ReleaseRenewal::action_id), None)
                    }
                    InputUpdate::Steer { .. } => {
                        if input.steering.is_none() || input.held_for_advance != Some(advance) {
                            return Ok(None);
                        }
                        (None, account.map(|clock| frontier(account, clock.frontier, now)))
                    }
                };
                Ok(Some(input.apply(update, now, cutoff, release)))
            })?
    }

    fn use_input<T>(
        &self,
        audience: Arc<AuthorizedScope>,
        facts: RuntimePlayerInputState,
        paused: bool,
        use_input: impl FnOnce(&mut Input, Option<ClockAccount>) -> T,
    ) -> Result<T, AccessError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        self.authority
            .current(&audience, Capability::Play, true, |scope, _| {
                let now = Instant::now();
                let replace = state.actors.get(&scope.actor_id).is_none_or(|input| {
                    !same_controller(scope, &input.audience.scope)
                        || input.life != facts.physical_life
                        || input.paused != paused
                });
                if replace {
                    if !state.actors.contains_key(&scope.actor_id)
                        && state.actors.len() >= self.maximum
                    {
                        let idle = state
                            .actors
                            .values()
                            .position(|input| {
                                !input.attack.held(now) && input
                                    .steering
                                    .as_ref()
                                    .is_none_or(|window| window.expires <= now)
                                    && input.closed_steering.is_empty()
                            })
                            .ok_or(AccessError::Busy)?;
                        state.actors.swap_remove_index(idle);
                    }
                    if state.actors.len() == state.actors.capacity() {
                        let capacity = state
                            .actors
                            .len()
                            .checked_mul(2)
                            .and_then(|v| v.checked_add(4))
                            .ok_or(AccessError::Busy)?;
                        let bytes = map_storage::<String, Input>(capacity)
                            .ok_or(AccessError::Busy)?
                            .max(state.custody.bytes());
                        let growing = self.budget.reserve(bytes).map_err(|_| AccessError::Busy)?;
                        state.actors.try_reserve(1).map_err(|_| AccessError::Busy)?;
                        state.custody = growing;
                    }
                    let custody = self.budget.reserve(8192).map_err(|_| AccessError::Busy)?;
                    let revision = revision(&mut state)?;
                    state.actors.insert(
                        scope.actor_id.clone(),
                        Input {
                            audience: audience.clone(),
                            life: facts.physical_life,
                            paused,
                            sequence: 0,
                            total_game_seconds: 0.0,
                            steering: None,
                            closed_steering: VecDeque::new(),
                            attack: AttackState::default(),
                            profile: None,
                            published_progress: None,
                            held_for_advance: None,
                            scope: InputScope {
                                revision,
                                input_epoch: Uuid::new_v4(),
                                movement_input_token: Uuid::new_v4(),
                                attack_input_token: Uuid::new_v4(),
                                renewal_interval_ms: RENEWS.as_millis() as u64,
                                expiry_ms: EXPIRES.as_millis() as u64,
                            },
                            destination_sequence: 0,
                            steering_intent_sequence: 0,
                            _custody: custody,
                        },
                    );
                }
                let account = state.clock;
                expire_inputs(&mut state, &scope.actor_id, now)?;
                Ok(use_input(&mut state.actors[&scope.actor_id], account))
            })?
    }

    pub(crate) fn exclude(&self) -> Result<(), AccessError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        self.reviews.clear().map_err(|_| AccessError::Availability)?;
        state.clock = None;
        state.actors.clear();
        Ok(())
    }

    pub(crate) fn clear_actor(&self, actor: &str) -> Result<(), AccessError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        self.reviews.clear_actor(actor).map_err(|_| AccessError::Availability)?;
        state.actors.swap_remove(actor);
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
        for (permit, proof) in snapshot.permits.iter().zip(&snapshot.windows) {
            let current = state.actors.get(&permit.scope.actor_id).ok_or(AccessError::Changed)?;
            let steering = proof.steering.as_ref().is_none_or(|offered| {
                current.scope.movement_input_token == offered.token
                    && current.window(offered.sequence).is_some_and(|window| {
                        // A closed interval was accepted before its live lease
                        // expired. The original times still bind this draft
                        // even if the clock could only apply it later.
                        (offered.sequence != current.sequence || window.expires > now)
                            && window.starts == offered.starts && window.ends >= offered.ends
                    })
            });
            let release = proof.release.as_ref().is_none_or(|release| {
                current.attack.accepts(release, current.scope.attack_input_token, now)
            });
            if !steering || !release {
                return Err(AccessError::Changed);
            }
        }
        self.authority.current_inputs(&snapshot.permits, accept)
    }

    /// Publish only settled time using the window this candidate actually saw.
    /// The clock calls this inside the same turn as its accepted publication.
    pub(crate) fn record_accepted(
        &self,
        snapshot: &InputSnapshot,
        previous_at: f64,
        accepted_at: f64,
    ) -> Result<(), AccessError> {
        if snapshot.windows.is_empty() || accepted_at <= previous_at {
            return Ok(());
        }
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        for (permit, proof) in snapshot.permits.iter().zip(&snapshot.windows) {
            let Some(offered) = &proof.steering else {
                continue;
            };
            let seconds = accepted_at.min(offered.ends) - previous_at.max(offered.starts);
            if seconds <= 0.0 {
                continue;
            }
            if let Some(input) = state.actors.get_mut(&permit.scope.actor_id)
                && input.scope.movement_input_token == offered.token
                && let Some(window) = input.window_mut(offered.sequence)
            {
                window.game_seconds += seconds;
                input.total_game_seconds += seconds;
                // Multiple closed windows can settle in this cut. Later
                // entries still need their own exact credit before retirement.
                if input.closed_steering.front().is_some_and(|closed| {
                    closed.sequence == offered.sequence && closed.window.ends <= accepted_at
                }) {
                    input.closed_steering.pop_front();
                }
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
        for input in state.actors.values_mut() {
            if let Some(window) = &mut input.steering
                && window.expires > from
            {
                let seconds = to
                    .min(window.expires)
                    .saturating_duration_since(from)
                    .as_secs_f64();
                window.ends = window.ends.max(frontier + seconds * ratio);
            }
            input.attack.credit(from, to, frontier, ratio);
        }
        Ok(())
    }

    pub(crate) fn snapshot(
        self: &Arc<Self>,
        world: &NativeWorldSession,
        accepted_at: f64,
    ) -> Result<InputSnapshot, AccessError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        let now = Instant::now();
        let count = state
            .actors
            .values_mut()
            .map(|input| {
                input.closed_steering.retain(|closed| closed.window.ends > accepted_at);
                let live = input
                    .steering
                    .as_ref()
                    .is_some_and(|window| window.expires > now && window.ends > window.starts)
                    || input.attack.live(now);
                input.closed_steering.len() + usize::from(live)
            })
            .sum::<usize>();
        // Bound the independently owned native input carrier and scope refs.
        let bytes = count.checked_mul(1024).ok_or(AccessError::Busy)?;
        let custody = self.budget.reserve(bytes).map_err(|_| AccessError::Busy)?;
        let mut result = InputSnapshot {
            values: Vec::with_capacity(count),
            permits: Vec::with_capacity(count),
            windows: Vec::with_capacity(count),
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
            let steering = input.steering.as_ref().filter(|window| window.expires > now);
            let release = input.attack.live(now);
            if steering.is_none() && !release && input.closed_steering.is_empty() {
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
                continue;
            }
            let token = input.scope.movement_input_token;
            if facts.can_steer {
                for closed in &input.closed_steering {
                    result.push(audience, token, Some((closed.sequence, &closed.window)), None);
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
            let steering = steering.filter(|window| window.ends > window.starts);
            let release = if release {
                world.with_player_attack(&scope.account_id, &scope.actor_id, |current| {
                    input.attack.snapshot(now, input.scope.attack_input_token, serial, |action| {
                        current == Some((action, true))
                    })
                }).map_err(|_| AccessError::Changed)?
            } else {
                None
            };
            if steering.is_none() && release.is_none() {
                continue;
            }
            checked_input = true;
            result.push(audience, token, steering.map(|window| (input.sequence, window)), release);
        }
        if checked_input {
            state.active_advance = Some(serial);
            result.holder = Some((self.clone(), serial));
        }
        Ok(result)
    }
}

impl InputSnapshot {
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
            steering: steering.map(|(_, window)| SteeringInput {
                direction: Direction { x: window.direction.x, z: window.direction.z },
                starts_at: window.starts,
                ends_at: window.ends,
            }),
        });
        self.permits.push(audience.clone());
        self.windows.push(InputProof {
            steering: steering.map(|(sequence, window)| OfferedWindow {
                sequence,
                token,
                starts: window.starts,
                ends: window.ends,
            }),
            release: release_proof,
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
    fn replace_movement_token(&mut self, revision: u64, movement_token: Uuid) {
        self.scope.revision = revision;
        self.scope.movement_input_token = movement_token;
        self.steering = None;
        self.closed_steering.clear();
        self.sequence = 0;
        self.destination_sequence = 0;
        self.steering_intent_sequence = 0;
        self.total_game_seconds = 0.0;
        self.published_progress = None;
        self.held_for_advance = None;
    }

    fn window(&self, sequence: u64) -> Option<&Window> {
        if sequence == self.sequence {
            return self.steering.as_ref();
        }
        self.closed_steering.iter().find(|closed| closed.sequence == sequence).map(|closed| &closed.window)
    }

    fn window_mut(&mut self, sequence: u64) -> Option<&mut Window> {
        if sequence == self.sequence {
            return self.steering.as_mut();
        }
        self.closed_steering.iter_mut().find(|closed| closed.sequence == sequence).map(|closed| &mut closed.window)
    }

    fn matches_movement_renewal(&self, movement: &MovementRenewal, sequence: u64) -> bool {
        self.steering.as_ref().is_some_and(|window| {
            movement.movement_input_token == self.scope.movement_input_token
                && movement.movement_sequence == self.sequence
                && (window.renewal + 1..=MAX_SAFE_INTEGER).contains(&sequence)
        })
    }

    fn progress(&self) -> SteeringProgress {
        // Clients replay directions in order. Retire an earlier direction
        // only after its last accepted pose is ready for the same view.
        let oldest = self.closed_steering.front().map(|closed| (closed.sequence, &closed.window))
            .or_else(|| self.steering.as_ref().map(|window| (self.sequence, window)));
        let active = oldest.map(|(sequence, window)| ActiveSteeringProgress {
            sequence,
            game_seconds: window.game_seconds,
        });
        SteeringProgress {
            retired_through: active.map_or(self.sequence, |progress| progress.sequence - 1),
            total_game_seconds: self.total_game_seconds,
            active,
        }
    }

    fn apply(
        &mut self,
        update: &InputUpdate,
        now: Instant,
        input_frontier: Option<f64>,
        live_pending_release: Option<&str>,
    ) -> InputOutcome {
        let mut result = InputOutcome {
            ok: false,
            code: "input-stale",
            message: "These controls expired. Use a fresh deliberate input.",
            input_scope: self.scope.clone(),
            movement_accepted: None,
            release_accepted: None,
        };
        match update {
            InputUpdate::Steer {
                input_epoch,
                movement_input_token,
                movement_sequence,
                direction,
            } if *input_epoch == self.scope.input_epoch
                && *movement_input_token == self.scope.movement_input_token
                && (self.sequence.max(self.destination_sequence) + 1..=MAX_SAFE_INTEGER)
                    .contains(movement_sequence)
                && valid_direction(direction) =>
            {
                let moving = direction.x != 0.0 || direction.z != 0.0;
                let next = if moving {
                    let Some(frontier) = input_frontier else {
                        result.code = "steering-unavailable";
                        result.message = "You cannot steer right now.";
                        return result;
                    };
                    Some(Window {
                        starts: frontier,
                        ends: frontier,
                        expires: now + EXPIRES,
                        direction: Direction {
                            x: direction.x,
                            z: direction.z,
                        },
                        renewal: 0,
                        game_seconds: 0.0,
                    })
                } else {
                    None
                };
                // Stop or change direction at the host's sampled frontier.
                // Admission already checked the live lease. Only the time
                // before this cutoff remains eligible, even if the clock
                // makes its next offer after the old renewal deadline.
                if let (Some(mut window), Some(cutoff)) = (self.steering.take(), input_frontier)
                    && cutoff > window.starts + window.game_seconds
                {
                    window.ends = cutoff;
                    if self.closed_steering.len() == MAX_CLOSED_STEERING {
                        // Bound retained input even if a sender floods turns
                        // during a stalled world. Never refuse the new stop.
                        self.closed_steering.pop_front();
                    }
                    self.closed_steering.push_back(ClosedWindow { sequence: self.sequence, window });
                }
                self.steering = next;
                self.sequence = *movement_sequence;
                self.steering_intent_sequence = self.steering_intent_sequence.max(*movement_sequence);
                result.ok = true;
                result.code = "input-accepted";
                result.message = if moving {
                    "Movement requested."
                } else {
                    "Movement stopped."
                };
                result.movement_accepted = Some(true);
            }
            InputUpdate::Renew {
                input_epoch,
                renewal_sequence,
                movement,
                pending_release,
            } if *input_epoch == self.scope.input_epoch => {
                let renewed = movement.as_ref().is_some_and(|request| {
                    self.matches_movement_renewal(request, *renewal_sequence)
                });
                if let Some(window) = self.steering.as_mut().filter(|_| renewed) {
                    window.renewal = *renewal_sequence;
                    window.expires = now + EXPIRES;
                }
                let renewed_release = pending_release.as_ref().is_some_and(|pending| {
                    self.attack.renew(
                        pending, self.scope.attack_input_token, *renewal_sequence, now,
                        live_pending_release,
                    )
                });
                if renewed || renewed_release {
                    result.ok = true;
                    result.code = "input-renewed";
                    result.message = "Active controls renewed.";
                }
                result.movement_accepted = Some(renewed);
                result.release_accepted = Some(renewed_release);
            }
            _ => {}
        }
        result
    }
}

fn valid_direction(direction: &Direction) -> bool {
    let magnitude = direction.x.hypot(direction.z);
    magnitude == 0.0 || (magnitude - 1.0).abs() <= 16.0 * f64::EPSILON
}

fn expire_inputs(state: &mut State, actor: &str, now: Instant) -> Result<(), AccessError> {
    if state.actors[actor]
        .steering
        .as_ref()
        .is_some_and(|window| window.expires <= now)
    {
        let revision = revision(state)?;
        state.actors[actor].replace_movement_token(revision, Uuid::new_v4());
    }
    expire_attack(state, actor, now)?;
    Ok(())
}

fn expire_attack(state: &mut State, actor: &str, now: Instant) -> Result<bool, AccessError> {
    if !state.actors.get(actor).is_some_and(|input| input.attack.expired(now)) {
        return Ok(false);
    }
    let revision = revision(state)?;
    let input = &mut state.actors[actor];
    input.scope.revision = revision;
    input.scope.attack_input_token = Uuid::new_v4();
    input.attack = AttackState::default();
    Ok(true)
}

fn revision(state: &mut State) -> Result<u64, AccessError> {
    if state.revision == MAX_SAFE_INTEGER {
        return Err(AccessError::Availability);
    }
    state.revision += 1;
    Ok(state.revision)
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
