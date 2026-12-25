//! Select the earliest real deadline, move before endpoint effects, and keep
//! elapsed rates separate from the action identities captured at slice start.
use super::*;
use crate::native_controller::wander_remaining;
use crate::native_response::WanderClock;

impl AdvanceCursor {
    pub(super) fn prepare_slice(
        &mut self,
        core: &mut CoreMutation<'_>,
        budget: &ByteBudget,
    ) -> Result<(), AdvanceError> {
        if self.navigation_blocked {
            self.phase = Phase::Publish;
            return Ok(());
        }
        let installed = core.state.installed.clone();
        crate::geography::capture_due(core, budget)?;
        let participants = self.roster.as_ref().ok_or_else(invalid)?;
        let mut sample_preparation = None;
        if let Some(changes) = self.local_changes.take() {
            self.mechanics = if changes.same_roster(participants) {
                match self.mechanics.as_ref() {
                    Some(forecast) => {
                        forecast.refine(core, participants, &changes.handles, budget)?
                    }
                    None => None,
                }
            } else {
                None
            };
            if self.mechanics.is_some() {
                sample_preparation = Some(true)
            }
        }
        if self.mechanics.is_none() {
            let mut mechanics = MechanicalForecast::prepare(core, participants, budget)?;
            let saved = self.saved_interval.take();
            if let Some(saved) = &saved {
                if saved.remaining_seconds < mechanics.seconds {
                    mechanics.seconds = saved.remaining_seconds;
                    mechanics.ends_at = saved.ends_at;
                }
            }
            sample_preparation = Some(saved.is_some());
            self.mechanics = Some(mechanics);
        }
        if let Some(retain_sample) = sample_preparation {
            let mechanics = self.mechanics.as_ref().ok_or_else(invalid)?;
            for handle in &mechanics.private_walkers {
                let entity = core
                    .state
                    .physical
                    .entities
                    .resolve(*handle)
                    .ok_or(ExecutionError::Invariant)?;
                let action = entity
                    .actor
                    .as_ref()
                    .and_then(|actor| actor.action.as_ref())
                    .ok_or(ExecutionError::Invariant)?;
                let limit = mechanics.travel_for(*handle);
                let remaining = if retain_sample {
                    action
                        .motion_sample_remaining_metres
                        .unwrap_or(limit)
                        .min(limit)
                } else {
                    limit
                };
                let _name = budget.reserve(action.id.len())?;
                let id = action.id.clone();
                core.physical()
                    .set_motion_sample_remaining(*handle, &id, remaining)?;
            }
        }
        let now = core.state.physical.header.sim_time;
        let mechanics = self.mechanics.as_ref().ok_or_else(invalid)?;
        let review = next_animal_review(&core.state.physical, &core.state.installed, participants)?;
        let pose_return = super::super::super::projectiles::local_pose::next_return_at(&core.state.physical);
        let input = private_motion_seconds(
            &core.state.physical,
            &installed,
            participants,
            mechanics,
            (self.end_at - now)
                .min(mechanics.seconds)
                .min(review - now)
                .min(pose_return - now)
                .min(crate::geography::deadline(core.state) - now)
                .min(core.state.weather_deadline(now) - now),
        )?;
        self.input_seconds = input_boundary(core, &self.inputs, mechanics, input)?;
        let binding = self.binding(core)?;
        self.steering_preparation = Some(SteeringPreparation::prepare(
            core,
            &self.inputs,
            self.input_seconds,
            binding,
            budget,
        )?);
        self.phase = Phase::Steering;
        Ok(())
    }
    pub(super) fn steer_slice(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<AdvanceAnswer>,
        budget: &ByteBudget,
    ) -> Result<Progress, AdvanceError> {
        let preparation = self.steering_preparation.as_ref().ok_or_else(invalid)?;
        if answer.is_none() && preparation.question().is_some() {
            return Ok(Progress::Geometry);
        }
        let answer = match answer {
            None => None,
            Some(AdvanceAnswer::Geometry(value)) => Some(value),
            _ => return Err(invalid().into()),
        };
        let steering = self
            .steering_preparation
            .take()
            .ok_or_else(invalid)?
            .finish(core, answer, budget)?;
        let horizon = self.ground_horizon(core, &steering, budget)?;
        let roster = self.roster.as_ref().ok_or_else(invalid)?;
        self.working = Some(SliceActions::capture(core, roster, &steering, budget)?);
        self.ground_endpoint = Some(horizon);
        self.projectile_steering = Some(steering);
        self.start_ground(core, horizon.0, budget)?;
        self.ground_slice(core, None, budget)
    }
    fn start_ground(
        &mut self,
        core: &mut CoreMutation<'_>,
        seconds: f64,
        budget: &ByteBudget,
    ) -> Result<(), AdvanceError> {
        let binding = self.binding(core)?;
        let roster = self.roster.as_ref().ok_or_else(invalid)?;
        let mut ground = crate::time::movement::GroundPlan::new(
            core,
            &self.working.as_ref().ok_or_else(invalid)?.approaching,
            self.projectile_steering.as_ref().ok_or_else(invalid)?,
            seconds,
            self.input_seconds,
            binding,
            budget,
        )?;
        if !core.state.physical.projectiles.flights.is_empty()
            || crate::time::projectiles::melee::has_active(core, roster)
        {
            self.projectile_prediction = Some(ProjectilePrediction::prepare(
                core,
                roster,
                &mut ground,
                seconds,
                binding,
                budget,
            )?);
        }
        self.ground = Some(ground);
        self.phase = Phase::Ground;
        Ok(())
    }
    pub(super) fn ground_slice(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<AdvanceAnswer>,
        budget: &ByteBudget,
    ) -> Result<Progress, AdvanceError> {
        let geometry = match answer {
            None => None,
            Some(AdvanceAnswer::Geometry(value)) => Some(value),
            _ => return Err(invalid().into()),
        };
        let steering = self.projectile_steering.as_ref().ok_or_else(invalid)?;
        if !self
            .ground
            .as_mut()
            .ok_or_else(invalid)?
            .step(core, steering, geometry, budget)?
        {
            return Ok(Progress::Geometry);
        }
        let ground = self.ground.as_mut().ok_or_else(invalid)?;
        if let Some(prediction) = self.projectile_prediction.as_mut() {
            prediction.use_ground(ground, core.journal.next_provider_serial()?)?;
            self.phase = Phase::ProjectileBoundary;
            return self.projectile_boundary(core, None, budget);
        }
        let seconds = ground.seconds();
        let steering = self.projectile_steering.take().ok_or_else(invalid)?;
        self.finish_slice(core, steering, Some(seconds), budget)?;
        Ok(Progress::Continue)
    }
    pub(super) fn projectile_boundary(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<AdvanceAnswer>,
        budget: &ByteBudget,
    ) -> Result<Progress, AdvanceError> {
        let answer = match answer {
            Some(AdvanceAnswer::Geometry(value)) => Some(value),
            None => None,
            _ => return Err(invalid().into()),
        };
        let binding = self.binding(core)?;
        let prediction = self.projectile_prediction.as_mut().ok_or_else(invalid)?;
        match prediction.step(core, answer, binding, budget)? {
            PredictionStep::Geometry => Ok(Progress::Geometry),
            PredictionStep::Done(seconds) if seconds == 0.0 => {
                let prediction = self.projectile_prediction.take().ok_or_else(invalid)?;
                self.projectile_steering = None;
                self.ground = None;
                self.ground_endpoint = None;
                self.working = None;
                if let Some(strikes) = prediction.strike_boundaries(0.0, budget)? {
                    // The same endpoint order as a positive interval. Exact
                    // overlap at time zero still settles melee before flight.
                    let work = SliceActions::at_strike_boundary(core, strikes, budget)?;
                    self.endpoint = Some(EndpointCursor::new(
                        core, self.roster.as_ref().ok_or_else(invalid)?, &[], 0.0, Some((work, 0.0)), binding, budget,
                    )?);
                    self.flush = Some(Phase::ProjectileSettle);
                }
                self.projectile_settlement = Some(prediction.into_settlement(0.0, budget)?);
                self.projectile_before_move = true;
                self.phase = Phase::ProjectileSettle;
                Ok(Progress::Continue)
            }
            PredictionStep::Done(seconds)
                if seconds < self.ground.as_ref().ok_or_else(invalid)?.seconds() =>
            {
                // A shorter interval can choose a different winner, so rebuild
                // both movement and projectile witnesses before committing it.
                // Release their funded scratch before allocating the new trial.
                self.projectile_prediction = None;
                self.ground = None;
                self.start_ground(core, seconds, budget)?;
                Ok(Progress::Continue)
            }
            PredictionStep::Done(seconds) => {
                let steering = self.projectile_steering.take().ok_or_else(invalid)?;
                self.finish_slice(core, steering, Some(seconds), budget)?;
                Ok(Progress::Continue)
            }
        }
    }

    pub(super) fn settle_projectiles(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<AdvanceAnswer>,
        budget: &ByteBudget,
    ) -> Result<Progress, AdvanceError> {
        let geometry = match answer {
            Some(AdvanceAnswer::Geometry(value)) => Some(value),
            None => None,
            _ => return Err(invalid().into()),
        };
        let binding = self.binding(core)?;
        let step = self.projectile_settlement.as_mut().ok_or_else(invalid)?.step(
            core, binding, geometry, self.projectile_event.take(), budget,
        )?;
        match step {
            ProjectileSettleStep::Geometry => return Ok(Progress::Geometry),
            ProjectileSettleStep::Event(event) => {
                self.stage_event(core, event, EventDestination::Projectile, budget)?;
                return Ok(Progress::Event);
            }
            ProjectileSettleStep::Done => self.projectile_settlement = None,
        }
        if std::mem::take(&mut self.projectile_before_move) {
            self.discard_mechanics()?;
            self.phase = Phase::Predict;
        } else {
            self.phase = Phase::SenseEnd;
        }
        Ok(Progress::Continue)
    }

    fn ground_horizon(
        &mut self,
        core: &mut CoreMutation<'_>,
        steering: &PreparedSteering,
        budget: &ByteBudget,
    ) -> Result<(f64, Option<f64>, bool), AdvanceError> {
        let participants = self.roster.as_ref().ok_or_else(invalid)?;
        let mechanics = self.mechanics.as_ref().ok_or_else(invalid)?;
        let now = core.state.physical.header.sim_time;
        let review = next_animal_review(&core.state.physical, &core.state.installed, participants)?;
        let sensed = sensory_bound(
            core,
            participants,
            self.policies.as_mut().ok_or_else(invalid)?,
            self.input_seconds,
            !steering.routes.is_empty(),
            budget,
        )?;
        let weather = core.state.weather_at(now);
        let mut seconds = sensed.seconds.min(weather.seconds_to_edge);
        // Only a stored absolute deadline owns an exact landing. A relative
        // duration keeps Source's subtraction residue; zeroing it early changes
        // shared-boundary work and later sampling chronology.
        let landing = mechanics.ends_at.is_some() && seconds >= mechanics.seconds;
        let mut endpoint = if landing && mechanics.ends_at.is_some() {
            mechanics.ends_at
        } else if seconds >= review - now {
            Some(review)
        } else {
            sensed.ends_at.filter(|at| seconds == *at - now)
        };
        if seconds >= weather.deadline - now && endpoint.is_none_or(|at| at >= weather.deadline) {
            endpoint = Some(weather.deadline);
        }
        if seconds >= self.end_at - now && endpoint.is_none_or(|at| at >= self.end_at) {
            endpoint = Some(self.end_at);
        }
        if let Some(at) = endpoint {
            seconds = at - now;
        }
        Ok((seconds, endpoint, landing))
    }
    fn finish_slice(
        &mut self,
        core: &mut CoreMutation<'_>,
        steering: PreparedSteering,
        projectile_seconds: Option<f64>,
        budget: &ByteBudget,
    ) -> Result<(), AdvanceError> {
        let installed = core.state.installed.clone();
        let participants = self.roster.as_ref().ok_or_else(invalid)?;
        let now = core.state.physical.header.sim_time;
        let weather = core.state.weather_at(now);
        let (mut seconds, mut endpoint, mut landing) =
            self.ground_endpoint.take().ok_or_else(invalid)?;
        if let Some(limit) = projectile_seconds.filter(|limit| *limit < seconds) {
            seconds = limit;
            endpoint = None;
            landing = false;
        }
        let mut strikes = None;
        if let Some(mut prediction) = self.projectile_prediction.take() {
            strikes = prediction.strike_boundaries(seconds, budget)?;
            prediction.return_ground(self.ground.as_mut().ok_or_else(invalid)?)?;
            self.projectile_settlement =
                Some(prediction.into_settlement(seconds, budget)?.with_ray_start(now));
        }
        if !(seconds > 0.0) || !seconds.is_finite() {
            return Err(ExecutionError::Invariant.into());
        }
        steering.clear_unprepared_waits(&mut self.inputs, &core.state.physical.entities, now);
        let end_at = endpoint.unwrap_or(now + seconds);
        let end_incident = if end_at >= (now + weather.seconds_to_edge).min(weather.deadline) {
            core.state.weather_at(end_at).incident
        } else {
            weather.incident
        };
        self.material = crate::material_exposure::MaterialSlice::capture(
            core, weather.incident, end_incident, budget,
        )?;
        self.working.as_mut().ok_or_else(invalid)?.strikes = strikes;
        // Eligibility is reconciled after any command/status work and before
        // the saved countdown receives time. No new decision receives a draw.
        for handle in participants.animals() {
            let entity = core
                .state
                .physical
                .entities
                .resolve(*handle)
                .ok_or(ExecutionError::Invariant)?;
            let _name = budget.reserve(entity.id.len())?;
            let id = entity.id.clone();
            reconcile_wander(
                &mut core.physical(),
                &installed,
                &id,
                installed.time_epsilon,
            )?;
            advance_wander_clock(&mut core.physical(), &id, seconds)?;
        }
        let witness = self.witness_progress.as_mut()
            .and_then(|progress| progress.begin_slice(core.state, participants.players(), budget));
        core.state.physical.header.sim_time = end_at;
        crate::geography::capture_due(core, budget)?;
        expire_sensory_awareness(core)?;
        for handle in participants.animals() {
            let entity = core
                .state
                .physical
                .entities
                .resolve(*handle)
                .ok_or(ExecutionError::Invariant)?;
            if entity.animal.as_ref().is_some_and(|animal| {
                animal
                    .acoustic_patterns
                    .values()
                    .any(|pattern| pattern.idle_expires_at <= core.state.physical.header.sim_time)
            }) {
                let _name = budget.reserve(entity.id.len())?;
                let id = entity.id.clone();
                expire_acoustic_patterns(&mut core.physical(), &id)?;
            }
        }
        let mechanics = self.mechanics.as_mut().ok_or_else(invalid)?;
        mechanics.seconds = if landing {
            0.0
        } else {
            (mechanics.seconds - seconds).max(0.0)
        };
        self.seconds = seconds;
        self.motion_slices += 1;
        self.slices_since_boundary += 1;
        self.slice_cursor = core.journal.physical.change_cursor();
        self.slice_events = self.event_count();
        self.slice_invalidated = false;
        self.boundary_recorded = false;
        let passages = self
            .projectile_settlement
            .as_mut()
            .and_then(ProjectileSettle::take_passage_tracks);
        let mut ground = self.ground.take().ok_or_else(invalid)?;
        ground.apply_passages(core)?;
        self.motion = Some(MotionSliceCursor::new(
            self.working.take().ok_or_else(invalid)?,
            ground,
            steering,
            passages,
            witness,
            self.input_seconds,
            seconds,
            self.binding(core)?,
            budget,
        )?);
        self.phase = Phase::Move;
        Ok(())
    }
    pub(super) fn move_slice(
        &mut self,
        core: &mut CoreMutation<'_>,
        mut answer: Option<AdvanceAnswer>,
        budget: &ByteBudget,
    ) -> Result<Progress, AdvanceError> {
        loop {
            let input = match answer.take() {
                None => self.motion_answer.take(),
                Some(AdvanceAnswer::Geometry(value)) => Some(MoveAdvanceAnswer::Geometry(value)),
                _ => return Err(invalid().into()),
            };
            match self.motion.as_mut().ok_or_else(invalid)?.step(
                core,
                self.mechanics.as_ref().ok_or_else(invalid)?,
                &mut self.inputs,
                input,
            )? {
                MoveAdvanceStep::Geometry(_) => return Ok(Progress::Geometry),
                MoveAdvanceStep::Occurrence(value) => {
                    self.stage_event(core, value, EventDestination::Motion, budget)?;
                    return Ok(Progress::Event);
                }
                MoveAdvanceStep::Personal(pending) => {
                    let prepared = prepare_activity_result(core, pending, budget)?;
                    self.motion_answer =
                        Some(MoveAdvanceAnswer::Personal(acquire_activity_result(
                            core,
                            prepared,
                            &core.state.installed.schema.clone(),
                        )?));
                }
                MoveAdvanceStep::Complete => {
                    let mut motion = self.motion.take().ok_or_else(invalid)?;
                    self.slice_witness = motion.take_witness();
                    let (working, passages) = motion.into_actions()?;
                    self.working = Some(working);
                    if let Some(passages) = passages {
                        self.projectile_settlement.as_mut().ok_or_else(invalid)?.receive_passage_tracks(passages)?;
                    }
                    self.phase = Phase::FlightMove;
                    return Ok(Progress::Continue);
                }
            }
        }
    }
    pub(super) fn select_wanderers(&mut self, core: &CoreMutation<'_>) -> Result<(), AdvanceError> {
        self.choices.clear();
        let count = self.roster.as_ref().ok_or_else(invalid)?.animals().len();
        let needed = count.saturating_sub(self.choices.capacity());
        self.reserve(
            needed
                .checked_mul(size_of::<EntityHandle>())
                .ok_or(ExecutionError::Capacity)?,
        )?;
        self.choices
            .try_reserve_exact(count)
            .map_err(|_| ExecutionError::Capacity)?;
        for handle in self.roster.as_ref().ok_or_else(invalid)?.animals() {
            let entity = core
                .state
                .physical
                .entities
                .resolve(*handle)
                .ok_or(ExecutionError::Invariant)?;
            let animal = entity.animal.as_ref().ok_or(ExecutionError::Invariant)?;
            if animal.episode.is_none()
                && wander_remaining(&animal.wander, core.state.physical.header.sim_time)
                    <= core.state.installed.time_epsilon
            {
                self.choices.push(*handle);
            }
        }
        // The cohort already has the actual ICU identity order. Stable sort
        // preserves it for equal deadlines at Source's epsilon resolution.
        self.choices.sort_by(|a, b| {
            let due = |handle| {
                let animal = core
                    .state
                    .physical
                    .entities
                    .resolve(handle)
                    .and_then(|entity| entity.animal.as_ref())
                    .expect("selected wander actor");
                let at = match animal.wander {
                    WanderClock::Due { due_at } => due_at,
                    _ => {
                        core.state.physical.header.sim_time
                            + wander_remaining(&animal.wander, core.state.physical.header.sim_time)
                    }
                };
                (at / core.state.installed.time_epsilon).round()
            };
            due(*a).total_cmp(&due(*b))
        });
        self.next = 0;
        Ok(())
    }
    pub(super) fn wander_slice(
        &mut self,
        core: &mut CoreMutation<'_>,
        mut answer: Option<AdvanceAnswer>,
        budget: &ByteBudget,
    ) -> Result<Progress, AdvanceError> {
        let Some(handle) = self.choices.get(self.next).copied() else {
            if let Some(material) = self.material.take() {
                // The admitted openings have no installed assembly panels.
                // Static landscape blockers carry no rain transmission law.
                material.settle(core, self.seconds, budget)?;
            }
            core.weather_people(self.roster.as_ref().ok_or_else(invalid)?, budget)?;
            self.phase = Phase::Endpoint;
            return Ok(Progress::Continue);
        };
        if self.wander.is_none() {
            let actor = self.actor(core, handle)?;
            let _name = budget.reserve(actor.len())?;
            let actor = actor.to_owned();
            self.wander = Some(WanderCursor::prepare(core, &actor, self.candidate, budget)?);
        }
        let input = match answer.take() {
            None => None,
            Some(AdvanceAnswer::Geometry(value)) => Some(value),
            _ => return Err(invalid().into()),
        };
        let done = match self
            .wander
            .as_mut()
            .ok_or_else(invalid)?
            .step(core, input, budget)?
        {
            WanderStep::Geometry(_) => return Ok(Progress::Geometry),
            WanderStep::Complete(value) => value,
        };
        self.wander = None;
        self.next += 1;
        if let Some((route, reservation)) = done.into_route() {
            self.queued_movement = Some((
                handle,
                NativeIntention::Route(route, LocomotionMode::Travel, reservation),
                Phase::Wander,
            ));
            self.phase = Phase::NativeCommand;
        }
        Ok(Progress::Continue)
    }
    pub(super) fn begin_endpoint(
        &mut self,
        core: &mut CoreMutation<'_>,
        budget: &ByteBudget,
    ) -> Result<(), AdvanceError> {
        let epsilon = core.state.installed.time_epsilon;
        let work_ends = self
            .working
            .as_ref()
            .ok_or_else(invalid)?
            .working
            .iter()
            .any(|(handle, work)| {
                core.state
                    .physical
                    .entities
                    .resolve(*handle)
                    .and_then(|entity| entity.actor.as_ref())
                    .and_then(|actor| actor.action.as_ref())
                    .is_some_and(|action| {
                        action.id == work.id
                            && action.kind != "status-effect"
                            && action.remaining_seconds <= self.seconds * work.rate + epsilon
                    })
            });
        let mechanics = self.mechanics.as_ref().ok_or_else(invalid)?;
        let deferred = !mechanics.requires_immediate_integration
            && self.projectile_settlement.is_none()
            && !core.state.physical.bodies.has_local_poses()
            && mechanics.seconds > epsilon
            && !work_ends
            && self.event_count() == self.slice_events
            && !self.mechanical_change(core, true)?;
        if !deferred && self.pending_flush(core, Phase::Endpoint, budget)? {
            return Ok(());
        }
        self.rates_deferred = deferred;
        if deferred {
            if self.pending_rates.is_none() {
                let rates = &self.mechanics.as_ref().ok_or_else(invalid)?.rates;
                let reservation = budget.reserve(
                    rates
                        .len()
                        .checked_mul(size_of::<std::sync::Arc<crate::status::StatusRateInterval>>())
                        .ok_or(ExecutionError::Capacity)?,
                )?;
                self.pending_rates = Some((rates.clone(), reservation));
            }
            self.pending_seconds += self.seconds;
        }
        let binding = self.binding(core)?;
        self.endpoint = Some(EndpointCursor::new(
            core,
            self.roster.as_ref().ok_or_else(invalid)?,
            &self.mechanics.as_ref().ok_or_else(invalid)?.rates,
            if deferred { 0.0 } else { self.seconds },
            Some((self.working.take().ok_or_else(invalid)?, self.seconds)),
            binding,
            budget,
        )?);
        Ok(())
    }
    pub(super) fn prepare_publication(
        &mut self,
        core: &mut CoreMutation<'_>,
        budget: &ByteBudget,
    ) -> Result<(), AdvanceError> {
        let publication = core.journal.physical.change_cursor();
        let events = self.event_count();
        core.state.physical.header.native_interval = self
            .mechanics
            .as_ref()
            .filter(|mechanics| mechanics.seconds > core.state.installed.time_epsilon)
            .map(|mechanics| NativeInterval {
                remaining_seconds: mechanics.seconds,
                ends_at: mechanics.ends_at,
            });
        core.reconcile_coaching()?;
        core.sync_sensory_changes()?;
        if events != self.event_count()
            || core
                .journal
                .physical
                .changes_since(publication)?
                .iter()
                .any(|change| {
                    matches!(
                        change,
                        crate::execution::PhysicalChange::Body { .. }
                            | crate::execution::PhysicalChange::GroundDeadline { .. }
                            | crate::execution::PhysicalChange::Participation { .. }
                            | crate::execution::PhysicalChange::Behavior { .. }
                            | crate::execution::PhysicalChange::Contribution { .. }
                            | crate::execution::PhysicalChange::Attribute { .. }
                            | crate::execution::PhysicalChange::Membership { .. }
                    )
                })
        {
            self.discard_mechanics()?;
            core.state.physical.header.native_interval = None;
        }
        core.state.physical.header.sequence = core
            .state
            .physical
            .header
            .sequence
            .checked_add(1)
            .filter(|sequence| *sequence <= MAX_SAFE_INTEGER)
            .ok_or(ExecutionError::Identity)?;
        core.journal.current.end_attention_preparation()?;
        Ok(())
    }
    pub(super) fn complete_publication(
        &mut self,
        core: &mut CoreMutation<'_>,
        budget: &ByteBudget,
    ) -> Result<(), AdvanceError> {
        for batch in &self.events {
            if let EventBatch::Participation(exit) = batch {
                core.physical()
                    .reconcile_semantic_interval(exit.actor_id())?;
            }
        }
        let code = if self.navigation_blocked {
            "navigation-pending"
        } else if core.state.physical.header.sim_time < self.end_at {
            "advance-budget"
        } else {
            "advanced"
        };
        let mut number = ryu_js::Buffer::new();
        let elapsed = number.format(core.state.physical.header.sim_time - self.start_at);
        let result = outcome(
            true,
            code,
            format!(
                "Advanced {elapsed} simulation seconds in {} intervals ({} motion slices).",
                self.intervals + usize::from(self.slices_since_boundary > 0),
                self.motion_slices
            ),
        );
        self.continuation = if let (Some(mechanics), Some(roster)) = (&self.mechanics, &self.roster)
        {
            // A navigation wait can publish after an isolated command but before
            // prediction. Keep that finite refinement proof with this exact cut.
            let local_changes = self
                .local_changes
                .take()
                .map(|mut changes| {
                    changes._reservation.resize(
                        changes
                            ._reservation
                            .bytes()
                            .checked_add(size_of::<LocalForecastChanges>() + 2 * size_of::<usize>())
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    Ok::<_, ExecutionError>(Arc::new(changes))
                })
                .transpose()?;
            Some(AdvanceContinuation(Arc::new(AdvanceSnapshot {
                candidate: self.candidate,
                installed: core.state.installed.clone(),
                sequence: core.state.physical.header.sequence,
                at: core.state.physical.header.sim_time,
                physical: core.journal.physical.change_cursor(),
                mechanics: mechanics.clone(),
                roster: roster.clone(),
                local_changes,
                _reservation: budget
                    .reserve(size_of::<AdvanceSnapshot>() + 2 * size_of::<usize>())?,
            })))
        } else {
            None
        };
        let child = self.child.take().ok_or(ExecutionError::InvalidCheckpoint)?;
        core.journal.keep(core.state, child)?;
        self.outcome = Some(result);
        self.phase = Phase::Done;
        Ok(())
    }
}
