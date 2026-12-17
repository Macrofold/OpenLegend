//! Order choices before route preparation. The latest choice, the walk the
//! simulation actually installed and the oldest unpaid direction can differ.

use super::*;
use std::sync::Weak;
use steering::SteeringAdmission;
use tokio_util::sync::CancellationToken;

#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum MovementMode {
    Destination,
    Steer,
    Stop,
    // These two outcomes settled synchronously, without a world turn.
    Release,
    Refused,
}

pub(super) struct Movement {
    pub(super) mode: MovementMode,
    cancelled: CancellationToken,
    pending: Weak<Pending>,
}

impl Drop for Movement {
    fn drop(&mut self) {
        self.cancelled.cancel();
    }
}

/// All copies racing to admit the first press share this ownership. Dropping
/// the last waiter (including disconnect or timeout) must publish a terminal
/// answer even if no save or native turn ever ran.
struct Pending {
    owner: Weak<WorldInputs>,
    actor: String,
    reference: WalkRef,
}

impl Drop for Pending {
    fn drop(&mut self) {
        if let Some(owner) = self.owner.upgrade()
            && let Ok(mut state) = owner.state.lock()
        {
            if let Some(input) = state.actors.get_mut(&self.actor)
                && input.scope.movement_pending
                && input.reference() == self.reference
                && let Ok(next) = input.next_revision()
            {
                input.finish(false, next);
                // Detached preparation may still own the cancellation token.
                input.movement = None;
            }
        }
    }
}

pub(crate) struct MovementClaim {
    reference: WalkRef,
    received: Instant,
    mode: MovementMode,
    walk: Option<Arc<str>>,
    pub(crate) cancelled: CancellationToken,
    _pending: Option<Arc<Pending>>,
}

impl MovementClaim {
    /// World turns may outlive the HTTP future. Pass identity and cancellation
    /// into the turn without keeping the last controller waiter alive.
    pub(crate) fn for_turn(&self) -> Self {
        Self {
            reference: self.reference,
            received: self.received,
            mode: self.mode,
            walk: self.walk.clone(),
            cancelled: self.cancelled.clone(),
            _pending: None,
        }
    }

    pub(crate) fn mode(&self) -> MovementMode {
        self.mode
    }

    pub(crate) fn has_walk(&self) -> bool {
        self.walk.is_some()
    }
}

impl<M, C> InputOutcome<M, C> {
    pub(crate) fn from_scope(
        scope: &InputScope,
        accepted: Option<bool>,
        code: C,
        message: M,
    ) -> Self {
        Self {
            ok: accepted == Some(true),
            code,
            message,
            input_scope: scope.clone(),
            movement_accepted: accepted,
            release_accepted: None,
        }
    }
}

impl InputUpdate {
    pub(super) fn validate_renewal(&self) -> Result<(), AccessError> {
        if let Self::Renew {
            renewal_sequence,
            movement,
            pending_release,
            ..
        } = self
            && (1..=MAX_SAFE_INTEGER).contains(renewal_sequence)
            && (movement.is_some() || pending_release.is_some())
            && movement.as_ref().is_none_or(|key| {
                (1..=MAX_SAFE_INTEGER).contains(&key.movement_intent)
                    && (1..=MAX_SAFE_INTEGER).contains(&key.movement_sequence)
            })
            && pending_release.as_ref().is_none_or(ReleaseRenewal::valid)
        {
            return Ok(());
        }
        Err(AccessError::Forbidden)
    }

    fn validate_movement(&self) -> Result<WalkRef, AccessError> {
        let (input_epoch, movement_intent, valid) = match self {
            Self::Destination {
                input_epoch,
                movement_intent,
                position,
                known_place,
                storage_approach,
                known_plot,
                choice,
            } => {
                let valid = choice.as_ref().is_none_or(|token| !token.is_empty()) &&
                    match (position, known_place, storage_approach, known_plot) {
                    (Some(point), None, None, None) => {
                        valid_input_id(&point.surface_id)
                            && [point.x, point.y, point.z].into_iter().all(f64::is_finite)
                    }
                    (None, Some(place), None, None) => place.valid(),
                    (None, None, None, Some(plot)) => !plot.reference.is_empty() && plot.x.is_finite() && plot.z.is_finite(),
                    (None, None, Some(storage), None) => {
                        storage.valid() && storage.container_id == storage.root_id
                    }
                    _ => false,
                };
                (*input_epoch, *movement_intent, valid)
            }
            Self::Stop {
                input_epoch,
                movement_intent,
                target_walk,
            } => (
                *input_epoch,
                *movement_intent,
                target_walk.is_none_or(|target| {
                    target.valid()
                        && target.input_epoch == *input_epoch
                        && target.movement_intent < *movement_intent
                }),
            ),
            Self::Steer(key) => (key.input_epoch, key.movement_intent, key.valid()),
            Self::Renew { .. } => return Err(AccessError::Forbidden),
        };
        let reference = WalkRef {
            input_epoch,
            movement_intent,
        };
        (valid && reference.valid())
            .then_some(reference)
            .ok_or(AccessError::Forbidden)
    }
}

impl Input {
    fn reference(&self) -> WalkRef {
        WalkRef {
            input_epoch: self.scope.input_epoch,
            movement_intent: self.scope.movement_intent,
        }
    }

    fn finish(&mut self, accepted: bool, revision: u64) {
        if !accepted && self.scope.movement_pending {
            self.storage = None;
            if self
                .movement
                .as_ref()
                .is_some_and(|m| m.mode == MovementMode::Steer)
            {
                self.history.end();
            }
        }
        self.scope.movement_pending = false;
        self.publish(revision);
    }

    fn fence_steering(
        &mut self,
        key: &SteeringUpdate,
        received: Instant,
        clock: &SteeringClock,
        accepted_at: f64,
        revision: u64,
    ) {
        self.switch_steering(received, clock, accepted_at);
        self.sequence = key.movement_sequence;
        self.history.fenced = true;
        self.trip = None;
        self.scope.movement_intent = key.movement_intent;
        self.scope.movement_pending = false;
        self.movement = None;
        self.storage = None;
        self.publish_progress(revision);
    }
}

impl WorldInputs {
    /// Claim before any geometry, history, save admission or asynchronous turn.
    /// Only a validated first press can start a gesture. Key-up can be its last
    /// edge in that very same packet.
    pub(crate) fn claim_movement(
        self: &Arc<Self>,
        audience: &AuthorizedScope,
        update: &InputUpdate,
        offer: Option<&trip::Offer>,
        received: Instant,
    ) -> Result<Option<MovementClaim>, AccessError> {
        let reference = update.validate_movement()?;
        let intent = reference.movement_intent;
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        self.authority
            .current(audience, Capability::Play, true, |scope, _| {
                let actor = &scope.actor_id;
                let input = state.actors.get(actor).ok_or(AccessError::Changed)?;
                if !same_controller(scope, &input.audience.scope)
                    || input.scope.input_epoch != reference.input_epoch
                {
                    return Err(AccessError::Changed);
                }
                expire_inputs(&mut state, actor, received, Instant::now())?;
                let State {
                    actors,
                    steering_clock: clock,
                    accepted_at,
                    ..
                } = &mut *state;
                let input = &mut actors[actor];
                // A lost input may leave a gap in intent numbers. Use the same
                // newer-than check for all destinations after verifying the proof.
                if offer.is_some_and(|offer| !input.holds_offer(offer)) {
                    return Ok(None);
                }
                let prior = input.scope.movement_intent;
                let immediate = |mode| {
                    Some(MovementClaim {
                        reference,
                        mode,
                        received,
                        walk: None,
                        _pending: None,
                        cancelled: CancellationToken::new(),
                    })
                };
                let mut walk = input.scope.walk.as_ref().map(|walk| walk.action_id.clone());
                let mut storage = None;
                let mode = match update {
                    InputUpdate::Stop {
                        target_walk: Some(target),
                        ..
                    } => {
                        // An overtaking dismissal fences its unseen choice but
                        // cannot interrupt the previous walk or held direction.
                        if target.movement_intent < prior
                            || (target.movement_intent == prior
                                && !input
                                    .storage
                                    .as_ref()
                                    .is_some_and(|s| s.reference == *target))
                        {
                            return Ok(None);
                        }
                        if !input
                            .scope
                            .walk
                            .as_ref()
                            .is_some_and(|w| w.reference == *target)
                        {
                            walk = None;
                        }
                        if input.history.intent().is_none() {
                            input.history.end();
                        }
                        MovementMode::Stop
                    }
                    InputUpdate::Stop { .. } if intent > prior => {
                        input.switch_steering(received, clock, *accepted_at);
                        MovementMode::Stop
                    }
                    InputUpdate::Destination {
                        storage_approach, ..
                    } if intent > prior => {
                        input.switch_steering(received, clock, *accepted_at);
                        storage = storage_approach.as_ref().map(|selection| StorageApproach {
                            reference,
                            selection: Arc::new(selection.clone()),
                            arrival: None,
                        });
                        MovementMode::Destination
                    }
                    InputUpdate::Steer(key)
                        if key.movement_input_token == input.scope.movement_input_token =>
                    {
                        // The sole exception for an older gesture is ending a
                        // still-open key left alone by an overtaking dismissal.
                        let closing = intent < prior;
                        if closing
                            && (input.steering.is_none() || input.history.intent() != Some(intent))
                        {
                            return Ok(None);
                        }
                        if key.cancel() {
                            if !input.can_cancel(key) {
                                return Ok(None);
                            }
                            input.switch_steering(received, clock, *accepted_at);
                            input.sequence = key.movement_sequence;
                            if !closing {
                                input.trip = None;
                                input.scope.movement_intent = intent;
                                input.scope.movement_pending = false;
                                input.movement = None;
                                input.storage = None;
                            }
                            input.publish_progress(input.next_revision()?);
                            return Ok(immediate(MovementMode::Release));
                        }
                        let plan = match input.prepare_steering(key, received) {
                            Ok(plan) => plan,
                            Err(SteeringAdmission::Duplicate) if !closing => {
                                return Ok(immediate(MovementMode::Release));
                            }
                            Err(SteeringAdmission::Fence) if !closing => {
                                input.fence_steering(
                                    key,
                                    received,
                                    clock,
                                    *accepted_at,
                                    input.next_revision()?,
                                );
                                return Ok(immediate(MovementMode::Refused));
                            }
                            Err(_) => return Ok(None),
                        };
                        if closing {
                            if !plan.closing_release() {
                                return Ok(None);
                            }
                            input.install_steering(plan, received, clock, *accepted_at);
                            input.history.end();
                            input.publish_progress(input.next_revision()?);
                            return Ok(immediate(MovementMode::Release));
                        }
                        if intent == prior {
                            let Some(current) = &input.movement else {
                                return Ok(None);
                            };
                            if current.mode != MovementMode::Steer {
                                return Ok(None);
                            }
                            // Key-up only shortens an admitted window. Waiting
                            // for a world turn can outlast the lease even when
                            // no advance was running at receipt. The snapshot
                            // still checks eligibility and accept_inputs rejects
                            // any proposed motion past the new end.
                            if plan.closing_release()
                                && !input.scope.movement_pending
                                && input.steering.is_some()
                            {
                                let next = input.next_revision()?;
                                input.install_steering(plan, received, clock, *accepted_at);
                                input.publish_progress(next);
                                return Ok(immediate(MovementMode::Release));
                            }
                            let pending = current.pending.upgrade();
                            if input.scope.movement_pending && pending.is_none() {
                                return Ok(None);
                            }
                            return Ok(Some(MovementClaim {
                                reference,
                                received,
                                mode: current.mode,
                                walk,
                                cancelled: current.cancelled.clone(),
                                _pending: pending,
                            }));
                        }
                        input.start_steering(plan, received, clock, *accepted_at);
                        MovementMode::Steer
                    }
                    _ => return Ok(None),
                };

                let next = input.next_revision()?;
                let pending = Arc::new(Pending {
                    owner: Arc::downgrade(self),
                    actor: actor.clone(),
                    reference,
                });
                let cancelled = CancellationToken::new();
                input.trip = None;
                input.movement = Some(Movement {
                    mode,
                    cancelled: cancelled.clone(),
                    pending: Arc::downgrade(&pending),
                });
                input.scope.movement_intent = intent;
                input.scope.movement_pending = true;
                input.publish_progress(next);
                input.storage = storage;
                Ok(Some(MovementClaim {
                    reference,
                    mode,
                    received,
                    walk,
                    cancelled,
                    _pending: Some(pending),
                }))
            })?
    }

    pub(crate) fn movement_waiting(
        &self,
        audience: &AuthorizedScope,
        claim: &MovementClaim,
    ) -> Result<bool, AccessError> {
        self.with_movement(audience, claim, |input, _| {
            !input.closed_steering.is_empty()
        })
    }

    /// Native facts and the selected walk are compared during the same turn.
    /// An intervening action is never cancelled to discover eligibility.
    pub(crate) fn current_movement(
        &self,
        audience: &AuthorizedScope,
        claim: &MovementClaim,
        life: Option<u64>,
        action: Option<&str>,
    ) -> Result<Option<String>, AccessError> {
        self.with_movement(audience, claim, |input, _| {
            if life != input.life {
                return Err(AccessError::Changed);
            }
            if claim.has_walk()
                && input
                    .scope
                    .walk
                    .as_ref()
                    .is_some_and(|walk| Some(walk.action_id.as_ref()) != action)
            {
                input.retire_walk();
                input.publish(input.next_revision()?);
            }
            if claim.mode == MovementMode::Destination {
                return Ok(None);
            }
            Ok(action
                .filter(|id| {
                    Some(*id) == claim.walk.as_deref()
                        && input
                            .scope
                            .walk
                            .as_ref()
                            .is_some_and(|walk| walk.action_id.as_ref() == *id)
                })
                .map(str::to_owned))
        })?
    }

    pub(crate) fn movement_outcome<T>(
        &self,
        audience: &AuthorizedScope,
        outcome: impl FnOnce(&InputScope) -> T,
    ) -> Result<T, AccessError> {
        let state = self.state.lock().map_err(|_| AccessError::Availability)?;
        self.authority
            .current(audience, Capability::Play, true, |scope, _| {
                let input = state
                    .actors
                    .get(&scope.actor_id)
                    .filter(|input| same_controller(scope, &input.audience.scope))
                    .ok_or(AccessError::Changed)?;
                Ok(outcome(&input.scope))
            })?
    }

    pub(crate) fn finish_movement(
        &self,
        audience: &AuthorizedScope,
        claim: &MovementClaim,
        accepted: bool,
    ) -> Result<InputScope, AccessError> {
        self.with_movement(audience, claim, |input, _| {
            if input.scope.movement_pending {
                input.finish(accepted, input.next_revision()?);
            }
            Ok(input.scope.clone())
        })?
    }

    pub(crate) fn steer_movement(
        &self,
        audience: &AuthorizedScope,
        claim: &MovementClaim,
        facts: RuntimePlayerInputState,
        clock: RuntimeClock,
        update: &InputUpdate,
    ) -> Result<InputOutcome, AccessError> {
        let InputUpdate::Steer(key) = update else {
            return Err(AccessError::Forbidden);
        };
        self.with_movement(audience, claim, |input, timeline| {
            if input.life != facts.physical_life {
                return Err(AccessError::Changed);
            }
            let available = !clock.paused && facts.alive && facts.can_steer;
            match input.prepare_steering(key, claim.received) {
                Ok(plan) if available => {
                    input.install_steering(plan, claim.received, timeline, clock.at);
                    input.finish(true, input.next_revision()?);
                }
                Err(SteeringAdmission::Duplicate) => {}
                Err(SteeringAdmission::Stale) => return Ok(input.stale_outcome()),
                Err(SteeringAdmission::Fence) => {
                    input.fence_steering(
                        key,
                        claim.received,
                        timeline,
                        clock.at,
                        input.next_revision()?,
                    );
                    return Ok(input.stale_outcome());
                }
                Err(SteeringAdmission::Expired) => return Ok(input.stale_outcome()),
                Ok(_) => {
                    if input.scope.movement_pending {
                        input.finish(false, input.next_revision()?);
                    } else {
                        input.retire_unavailable_steering(facts)?;
                    }
                    return Ok(InputOutcome::from_scope(
                        &input.scope,
                        Some(false),
                        "steering-unavailable",
                        "You cannot steer right now.",
                    ));
                }
            }
            Ok(InputOutcome::from_scope(
                &input.scope,
                Some(true),
                "input-accepted",
                "Input accepted.",
            ))
        })?
    }

    /// Recompute the remaining suffix before committing the exact Cancel.
    /// The controller owns the already-reserved queues. Installation cannot
    /// fail after the native candidate wins settlement.
    pub(crate) fn settle_movement(
        &self,
        audience: &AuthorizedScope,
        claim: &MovementClaim,
        update: &InputUpdate,
        clock: RuntimeClock,
        accepted: bool,
        install: Option<&str>,
        cancelling: Option<&str>,
        settle: impl FnOnce() -> Result<Settlement, WorldError>,
    ) -> Result<Settlement, WorldError> {
        self.with_movement(audience, claim, |input, timeline| {
            if !input.scope.movement_pending
                || (claim.mode != MovementMode::Destination
                    && (cancelling.is_none()
                        || cancelling != claim.walk.as_deref()
                        || cancelling
                            != input
                                .scope
                                .walk
                                .as_ref()
                                .map(|walk| walk.action_id.as_ref())))
            {
                return Err(AccessError::Changed.into());
            }
            let plan = match update {
                InputUpdate::Steer(key) if accepted => {
                    let Some(plan) = input
                        .prepare_steering(key, claim.received)
                        .ok()
                        .filter(|plan| plan.last_press().is_some())
                    else {
                        input.finish(false, input.next_revision()?);
                        return Err(WorldError::SteeringUnavailable);
                    };
                    Some(plan)
                }
                _ => None,
            };
            let walk = install.map(|action| InstalledWalk {
                reference: claim.reference,
                action_id: Arc::from(action),
            });
            let next = input.next_revision()?;
            let decision = settle()?;
            if decision == Settlement::Accepted {
                if accepted {
                    if let Some(plan) = plan {
                        input.install_steering(plan, claim.received, timeline, clock.at);
                    }
                    input.scope.walk = walk;
                    if input.scope.walk.is_none() {
                        input.storage = None;
                    }
                }
                input.finish(accepted, next);
            }
            Ok(decision)
        })?
    }

    fn with_movement<T>(
        &self,
        audience: &AuthorizedScope,
        claim: &MovementClaim,
        use_input: impl FnOnce(&mut Input, &SteeringClock) -> T,
    ) -> Result<T, AccessError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        self.authority
            .current(audience, Capability::Play, true, |scope, _| {
                let State {
                    actors,
                    steering_clock,
                    ..
                } = &mut *state;
                let input = actors
                    .get_mut(&scope.actor_id)
                    .filter(|input| {
                        same_controller(scope, &input.audience.scope)
                            && input.reference() == claim.reference
                            && !claim.cancelled.is_cancelled()
                    })
                    .ok_or(AccessError::Changed)?;
                Ok(use_input(input, steering_clock))
            })?
    }
}
