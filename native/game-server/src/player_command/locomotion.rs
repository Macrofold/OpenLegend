//! Ground input bypasses distinct-command receipts. Its live owner is the
//! controller's movement intent. Actual native effects still use the saver.

use super::{KNOWN_PLACE_UNAVAILABLE, PlayerCommands, SelectedKnownPlace};
use crate::{
    authority::{AccessError, AuthorizedScope},
    live_save::AcceptedSaveInput,
    store::StoreError,
    world::{ApplicationStart, WorldError},
    world_input::{InputOutcome, InputUpdate, MovementMode},
};
use openlegend_simulation::{
    host::ByteReservation,
    runtime::{RuntimeDirectOutput, RuntimePlayerCommand},
    text::JsText,
};
use serde::Serialize;
use std::sync::{Arc, OnceLock};

#[derive(Serialize)]
#[serde(untagged)]
pub(crate) enum MovementReply {
    Input(InputOutcome),
    Effect(InputOutcome<JsText, String>),
}

struct MovementRequest {
    input: InputUpdate,
    _custody: ByteReservation,
}

enum ResultOwner {
    Direct(InputOutcome),
    SteeringUnavailable,
    Effect {
        saved: Arc<AcceptedSaveInput>,
        ok: bool,
        code: String,
        message: JsText,
        action: Option<String>,
        _custody: ByteReservation,
    },
}

impl PlayerCommands {
    pub(crate) async fn locomotion(
        &self,
        audience: Arc<AuthorizedScope>,
        request: InputUpdate,
        custody: ByteReservation,
        received: tokio::time::Instant,
    ) -> Result<MovementReply, WorldError> {
        let stale = || {
            self.inputs
                .movement_outcome(&audience, |scope| {
                    // Rejecting this packet proves nothing about an earlier
                    // delivery of the same intent. The ordered scope can
                    // still show its accepted route.
                    MovementReply::Input(InputOutcome::from_scope(
                        scope,
                        None,
                        "input-stale",
                        "The input is no longer eligible.",
                    ))
                })
                .map_err(WorldError::from)
        };
        let selected_route = match &request {
            InputUpdate::Destination {
                choice: Some(token),
                ..
            } => {
                match self
                    .inputs
                    .resolve_trip(&audience, &self.references, token, true)
                {
                    Ok(found) => Some(found),
                    Err(_) => return stale(),
                }
            }
            _ => None,
        };
        let offer = selected_route.as_ref().map(|(offer, _)| offer.as_ref());
        let Some(claim) = self
            .inputs
            .claim_movement(&audience, &request, offer, received)?
        else {
            return stale();
        };
        let steering = claim.mode() == MovementMode::Steer;
        let destination = claim.mode() == MovementMode::Destination;
        if matches!(claim.mode(), MovementMode::Release | MovementMode::Refused) {
            let accepted = claim.mode() == MovementMode::Release;
            return Ok(self.inputs.movement_outcome(&audience, |scope| {
                let (code, message) = if accepted {
                    ("input-accepted", "Input accepted.")
                } else {
                    ("steering-unavailable", "You cannot steer right now.")
                };
                MovementReply::Input(InputOutcome::from_scope(
                    scope,
                    Some(accepted),
                    code,
                    message,
                ))
            })?);
        }
        if destination
            || matches!(
                request,
                InputUpdate::Stop {
                    target_walk: None,
                    ..
                }
            )
        {
            self.hearth_routes.cancel(&audience.scope.actor_id);
        }
        // Ordinary steering and an input-only stop need no save capacity,
        // command stream or recovery read. A new choice invalidates this claim
        // before it could acquire an unrelated walk.
        if !destination && !claim.has_walk() {
            self.game.world.request_advance_publication();
            let scope = audience.clone();
            let inputs = self.inputs.clone();
            let current = claim.for_turn();
            let apply = self.game.world.capture(move |world| {
                let _custody = custody;
                let owner = &scope.scope;
                let facts = world.player_input_direct(&owner.account_id, &owner.actor_id)?;
                let at = world.clock()?;
                if steering {
                    return Ok(inputs.steer_movement(&scope, &current, facts, at, &request));
                }
                Ok(inputs
                    .current_movement(&scope, &current, facts.physical_life, None)
                    .and_then(|_| inputs.finish_movement(&scope, &current, true))
                    .map(|scope| {
                        InputOutcome::from_scope(
                            &scope,
                            Some(true),
                            "input-accepted",
                            "Movement stopped.",
                        )
                    }))
            });
            return tokio::select! {
                biased;
                _ = claim.cancelled.cancelled() => stale(),
                result = apply => Ok(MovementReply::Input(result??)),
            };
        }

        let until = received + super::REQUEST_TIMEOUT;
        // Allow the real clock to finish pre-click key intervals first. The
        // subscription observes accepted in-memory cuts, never SQL durability.
        if destination && self.inputs.movement_waiting(&audience, &claim)? {
            let mut cuts = self.saves.subscribe();
            self.game.world.request_advance_publication();
            while self.inputs.movement_waiting(&audience, &claim)? {
                tokio::select! {
                    biased;
                    _ = claim.cancelled.cancelled() => return stale(),
                    _ = tokio::time::sleep_until(until) => {
                        let scope = self.inputs.finish_movement(&audience, &claim, false)?;
                        return Ok(MovementReply::Input(InputOutcome::from_scope(
                            &scope, Some(false), "movement-delayed", "The walk could not start in time.",
                        )));
                    }
                    result = cuts.changed() => result.map_err(|_| StoreError::WriterUnavailable)?,
                }
            }
        }
        let selected = if let InputUpdate::Destination {
            known_place: Some(reference),
            ..
        } = &request
        {
            let read = SelectedKnownPlace::read(
                &self.game,
                &self.authority,
                &audience,
                reference,
                Some(until),
            );
            tokio::select! {
                biased;
                _ = claim.cancelled.cancelled() => return stale(),
                result = read => match result {
                    Err(WorldError::Storage(StoreError::StaleCut | StoreError::KnownPlacesPendingSave)) => None,
                    value => value?,
                }
            }
        } else {
            None
        };
        let ordinary = tokio::select! {
            biased;
            _ = claim.cancelled.cancelled() => return stale(),
            ordinary = self.saves.enter_ordinary_owned() => ordinary,
        };
        if claim.cancelled.is_cancelled() {
            return stale();
        }
        self.maintenance
            .allow_ordinary(&self.authority, &audience)?;
        self.saves.check_admission(tokio::time::Instant::now())?;
        self.game.world.request_advance_publication();
        let request = Arc::new(MovementRequest {
            input: request,
            _custody: custody,
        });
        let begin_request = request.clone();
        let begin_claim = claim.for_turn();
        let begin_scope = audience.clone();
        let begin_inputs = self.inputs.clone();
        let begin_world = self.game.world.clone();
        let settle_scope = audience.clone();
        let settle_inputs = self.inputs.clone();
        let settle_claim = claim.for_turn();
        let provider = self.game.clone();
        let stage_saves = self.saves.clone();
        let publish_saves = self.saves.clone();
        let actor = audience.scope.actor_id.clone();
        let history_sensitive = selected_route.is_some()
            || selected.is_some()
            || matches!(
                &request.input,
                InputUpdate::Destination {
                    known_plot: Some(_),
                    ..
                }
            );
        let history_world = self.game.world.clone();
        let clock = Arc::new(OnceLock::new());
        let begin_clock = clock.clone();
        let references = self.references.clone();
        let begin_budget = self.game.host.budget().clone();
        let cancel = claim.cancelled.clone();
        let execution = self.game.world.execute_and_publish(
            #[cfg(feature = "profile-campaign")]
            openlegend_simulation::profile::sites::TURN_COMMAND,
            move |world| {
                let scope = &begin_scope.scope;
                let (facts, action) =
                    world.player_input_for_takeover(&scope.account_id, &scope.actor_id)?;
                let owned = begin_inputs.current_movement(
                    &begin_scope,
                    &begin_claim,
                    facts.physical_life,
                    action,
                )?;
                let at = world.clock()?;
                let response = |ok, code: &'static str, message: &'static str| {
                    let input = begin_inputs.finish_movement(&begin_scope, &begin_claim, ok)?;
                    Ok::<_, WorldError>(ApplicationStart::Existing(ResultOwner::Direct(
                        InputOutcome::from_scope(&input, Some(ok), code, message),
                    )))
                };
                if at.paused && !(at.manually_paused && begin_claim.mode() == MovementMode::Stop) {
                    return response(false, "paused", "Resume the world to act.");
                }
                let approach;
                let remembered_plot;
                let command = match &begin_request.input {
                    InputUpdate::Destination {
                        storage_approach: Some(selection),
                        ..
                    } => {
                        let mut goal = None;
                        let matched = references.resolve_contact_matching(
                            world,
                            scope,
                            &selection.root_id,
                            None,
                            |contact| {
                                goal = world.storage_approach(
                                    &scope.account_id,
                                    &scope.actor_id,
                                    contact,
                                    selection.placement_revision,
                                    selection.geometry_revision,
                                )?;
                                Ok(goal.is_some())
                            },
                            &begin_budget,
                        )?;
                        let (Some(_), Some(bound)) = (matched, goal) else {
                            return response(
                                false,
                                "storage-changed",
                                "This container is unavailable.",
                            );
                        };
                        approach = bound;
                        RuntimePlayerCommand::StorageApproach(&approach.0)
                    }
                    InputUpdate::Destination {
                        position,
                        known_place,
                        known_plot,
                        ..
                    } => {
                        let position = if let Some(plot) = known_plot {
                            remembered_plot = plot.resolve(world, scope, &references)?;
                            remembered_plot.as_ref()
                        } else if known_place.is_some() {
                            match selected.as_ref() {
                                Some(place) => begin_world
                                    .with_current_player_history(world, &place.evidence, |_| {
                                        place.destination()
                                    })?
                                    .flatten(),
                                None => None,
                            }
                        } else {
                            position.as_ref()
                        };
                        let Some(point) = position else {
                            return response(false, "stale-place", KNOWN_PLACE_UNAVAILABLE);
                        };
                        RuntimePlayerCommand::Move(point)
                    }
                    _ => {
                        let Some(action) = owned.as_deref() else {
                            if steering {
                                let value = begin_inputs.steer_movement(
                                    &begin_scope,
                                    &begin_claim,
                                    facts,
                                    at,
                                    &begin_request.input,
                                )?;
                                return Ok(ApplicationStart::Existing(ResultOwner::Direct(value)));
                            }
                            return response(true, "input-accepted", "Movement stopped.");
                        };
                        RuntimePlayerCommand::Cancel(Some(action))
                    }
                };
                begin_clock
                    .set((at, owned.clone()))
                    .map_err(|_| StoreError::InvalidRecord)?;
                let id = uuid::Uuid::new_v4().to_string();
                if let Some((offer, index)) = &selected_route {
                    let Some(key) = offer.trip.begin(
                        world,
                        &id,
                        &scope.account_id,
                        &scope.actor_id,
                        Some(command),
                        &offer.options[*index],
                    )?
                    else {
                        return response(
                            false,
                            "route-changed",
                            "The route has changed. Compare the routes again.",
                        );
                    };
                    return Ok(ApplicationStart::Candidate(key));
                }
                Ok(ApplicationStart::Candidate(world.begin_player_command(
                    &id,
                    &scope.actor_id,
                    command,
                    false,
                )?))
            },
            move |question| {
                let provider = provider.clone();
                let cancel = cancel.clone();
                async move {
                    provider
                        .answer_operation_cancellable(question, Some(cancel))
                        .await
                }
            },
            move |output, budget| {
                let RuntimeDirectOutput::Prepared(product) = output else {
                    unreachable!("locomotion executes without a preview");
                };
                let outcome = product.outcome();
                if steering && (!outcome.ok || !product.permits_steering(&actor)?) {
                    return Ok(ResultOwner::SteeringUnavailable);
                }
                let action = outcome
                    .action_id
                    .as_ref()
                    .filter(|_| destination && outcome.ok);
                let scratch = outcome.code.len()
                    + 4 * outcome.message.units_len()
                    + action.map_or(0, String::len);
                let custody = budget.reserve(scratch)?;
                Ok(ResultOwner::Effect {
                    saved: stage_saves.stage(&product, None)?,
                    ok: outcome.ok,
                    code: outcome.code.clone(),
                    message: outcome.message.clone(),
                    action: action.cloned(),
                    _custody: custody,
                })
            },
            move |fence, key, staged| {
                if matches!(staged, ResultOwner::SteeringUnavailable) {
                    // Close this gesture before the world releases the turn.
                    // A queued copy can run before the HTTP response resumes.
                    settle_inputs.finish_movement(&settle_scope, &settle_claim, false)?;
                    return Err(WorldError::SteeringUnavailable);
                }
                let ResultOwner::Effect { ok, action, .. } = staged else {
                    return Err(StoreError::InvalidRecord.into());
                };
                let settle = || {
                    if history_sensitive {
                        return history_world
                            .with_unedited_history(&settle_scope.scope.actor_id, || {
                                Ok(fence.settle(key, true)?)
                            })?
                            .ok_or(WorldError::ProjectionChanged);
                    }
                    Ok(fence.settle(key, true)?)
                };
                let (at, cancelled) = clock.get().ok_or(StoreError::InvalidRecord)?;
                settle_inputs.settle_movement(
                    &settle_scope,
                    &settle_claim,
                    &request.input,
                    *at,
                    *ok,
                    action.as_deref(),
                    cancelled.as_deref(),
                    settle,
                )
            },
            move |result| {
                let _ordinary = ordinary;
                if let ResultOwner::Effect { saved, .. } = result {
                    publish_saves.accept(saved);
                }
            },
        );
        // Dropping the superseded caller frees its HTTP slot. The existing
        // candidate owner rolls back any preparation it had already started.
        let result = tokio::select! {
            biased;
            _ = claim.cancelled.cancelled() => return stale(),
            result = execution => result,
        };
        if claim.cancelled.is_cancelled() && result.is_err() {
            return stale();
        }
        let result = match result {
            Err(WorldError::SteeringUnavailable) => {
                let scope = self.inputs.finish_movement(&audience, &claim, false)?;
                return Ok(MovementReply::Input(InputOutcome::from_scope(
                    &scope,
                    Some(false),
                    "steering-unavailable",
                    "You cannot steer right now.",
                )));
            }
            Err(WorldError::ProjectionChanged) if history_sensitive => {
                let scope = self.inputs.finish_movement(&audience, &claim, false)?;
                return Ok(MovementReply::Input(InputOutcome::from_scope(
                    &scope,
                    Some(false),
                    "stale-place",
                    KNOWN_PLACE_UNAVAILABLE,
                )));
            }
            value => value?,
        };
        match result.ok_or(AccessError::Changed)? {
            ResultOwner::Direct(value) => Ok(MovementReply::Input(value)),
            ResultOwner::Effect {
                ok, code, message, ..
            } => Ok(self.inputs.movement_outcome(&audience, |scope| {
                MovementReply::Effect(InputOutcome::from_scope(scope, Some(ok), code, message))
            })?),
            ResultOwner::SteeringUnavailable => {
                unreachable!("the world rolls back a refused takeover")
            }
        }
    }
}

// A route change is scoped to the installed action. It never claims a new
// destination, so storage arrival and the original WalkRef stay intact.
impl PlayerCommands {
    pub(crate) async fn select_trip(
        &self,
        audience: Arc<AuthorizedScope>,
        token: &str,
    ) -> Result<bool, WorldError> {
        let (offer, index) = self
            .inputs
            .resolve_trip(&audience, &self.references, token, false)?;
        let ordinary = self.saves.enter_ordinary_owned().await;
        self.maintenance
            .allow_ordinary(&self.authority, &audience)?;
        self.saves.check_admission(tokio::time::Instant::now())?;
        let start = offer.clone();
        let owner = audience.clone();
        let inputs = self.inputs.clone();
        let history = self.game.world.clone();
        let provider = self.game.clone();
        let stage = self.saves.clone();
        let publish = self.saves.clone();
        let value = self
            .game
            .world
            .execute_and_publish(
                #[cfg(feature = "profile-campaign")]
                openlegend_simulation::profile::sites::TURN_COMMAND,
                move |world| {
                    if world.clock()?.paused {
                        return Ok(ApplicationStart::Existing(None));
                    }
                    let scope = &owner.scope;
                    let Some(key) = start.trip.begin(
                        world,
                        &uuid::Uuid::new_v4().to_string(),
                        &scope.account_id,
                        &scope.actor_id,
                        None,
                        &start.options[index],
                    )?
                    else {
                        return Ok(ApplicationStart::Existing(None));
                    };
                    Ok(ApplicationStart::Candidate(key))
                },
                move |question| {
                    let game = provider.clone();
                    async move { game.answer_operation(question).await }
                },
                move |output, _| {
                    let RuntimeDirectOutput::Prepared(product) = output else {
                        unreachable!("route change is a write")
                    };
                    Ok(Some((product.outcome().ok, stage.stage(&product, None)?)))
                },
                move |fence, key, _| {
                    inputs.commit_trip(&audience, &offer, || {
                        history
                            .with_unedited_history(&audience.scope.actor_id, || {
                                Ok(fence.settle(key, true)?)
                            })?
                            .ok_or(WorldError::ProjectionChanged)
                    })?
                },
                move |result| {
                    let _ordinary = ordinary;
                    if let Some((_, saved)) = result {
                        publish.accept(saved);
                    }
                },
            )
            .await?;
        Ok(value.flatten().is_some_and(|(ok, _)| ok))
    }
}
