//! One selected movement action's Source advance, inside its caller's candidate.
//! Positive motion returns at its actual slice boundary; arrival is finalized by
//! the later zero-time advance, after the caller has completed intervening work.
use super::{MotionOperation, MotionStep};
use crate::activity::{ActivityStatus, PendingActivityResult};
use crate::attention::ActivityRecordingContext;
use crate::commands::Outcome;
use crate::contact::{ContactAnswer, ContactStep, ImpactCursor};
use crate::events::{
    AudienceSelection, CompletedOccurrence, EmissionText, EventEmissionIntent, EventScope,
};
use crate::execution::{
    ActionFinish, ActionRouteWrite, ActionWrite, CoreMutation, ExecutionError, PendingActionFinish,
    PlanGenerationWrite, StagedOccurrence,
};
use crate::experience::AcquiredActivityResult;
use crate::geometry::{
    GeometryAnswers, GeometryBinding, GeometryQueries, RoutePlan, RouteQuery, WalkingSegment,
};
use crate::host::retained_size::heap_sum;
use crate::host::{ByteBudget, ByteReservation};
use crate::narration::{Narration, NarrationPart, PersonRole};
use crate::native_response::{NavigationWait, profile_key};
use crate::state::{Action, Entity, NavigationPending, Placement, Point, SurfacePoint};
use std::mem::size_of;
mod approach;
mod casting;
mod preparing_food;
mod fire;
mod scar_treatment;
mod injury_treatment;
mod practice;
mod coaching;
mod ranged;
mod follow;
mod hearth;
mod scenery;
mod assembly;
mod gate;
mod impact;
mod construction;
pub(crate) use gate::clear_people;
mod manufacture;
mod feeding;
mod pickup;
mod gathering;
mod harvest;

pub(crate) enum MoveAdvanceAnswer {
    Geometry(GeometryAnswers),
    Occurrence(CompletedOccurrence),
    Personal(AcquiredActivityResult),
}
pub(crate) enum MoveAdvanceStep<'a> {
    Geometry(&'a GeometryQueries),
    Occurrence(StagedOccurrence),
    Personal(&'a PendingActivityResult),
    Complete,
}
enum Progress {
    Geometry,
    Occurrence(StagedOccurrence),
    Personal,
    Complete,
}
#[derive(Clone, Copy, PartialEq, Eq)]
enum Phase {
    Start,
    PendingRangedRelease,
    Follow,
    ContactMotionStart,
    ContactMotion,
    EvadeMotion,
    EvadeArrival,
    ZeroMotion,
    Check,
    ApproachReach,
    Route,
    Probe,
    PositiveMotion,
    Arrival,
    FeedReach,
    FeedSight,
    PickupRetire,
    PieceRetire,
    CastLine,
    CookReach,
    HearthWork,
    SceneryWork,
    AssemblyWork,
    GateWork,
    ImpactWork,
    ImpactDetail,
    BoundaryWork,
    ScarReach,
    PracticeLine,
    RangedLine,
    RangedPointReview,
    Finish,
    Clear,
    Stopped,
    Done,
}
#[derive(Clone, Copy)]
enum MotionRecording {
    Required,
    Optional(usize),
}
pub(crate) struct MoveAdvanceCursor {
    actor_id: String,
    action_id: Option<String>,
    physical_life: u64,
    practice_release: Option<practice::PendingPracticeRelease>,
    completing_lesson:Option<String>,
    requested_ranged_release: Option<Box<ranged::ReleaseRequest>>,
    refreshing: bool,
    failed_foot: Option<Box<SurfacePoint>>,
    refresh_release_review: bool,
    ranged_point_review: Option<Box<ranged::PointWork>>,
    seconds: f64,
    work_rate: f64,
    phase: Phase,
    motion: Option<MotionOperation>,
    prepared_ground: Option<crate::movement::PreparedGroundMotion>,
    ground_admitted: bool,
    record_motion: Option<MotionRecording>,
    observed_track: Option<super::MotionForecast>,
    contact: Option<Box<ImpactCursor>>,
    strike_interception: Option<crate::contact::sweep::StrikeInterception>,
    timed_contact_review: Option<Box<(crate::contact::StrikePermission, ByteReservation)>>,
    follow: Option<Box<super::follow::FollowCursor>>,
    meal_sight: Option<crate::reception::SightBatch>,
    queries: Option<(GeometryQueries, ByteReservation)>,
    binding: GeometryBinding,
    failure: Option<crate::text::JsText>,
    hunt_lost_sight: bool,
    pending: Option<PendingActionFinish>,
    gathered_item: Option<crate::commands::ActivityOutput>,
    cast_result: Option<Outcome>,
    production_result: Option<Outcome>,
    impact_failure: Option<crate::assembly::impact::Failure>,
    impact_completion: Option<crate::execution::ImpactCompletion>,
    event: Option<String>,
    after_event: Phase,
    budget: ByteBudget,
    _reservation: ByteReservation,
}
fn bound<'a>(
    core: &'a CoreMutation<'_>,
    actor: &str,
    action: &str,
    life: u64,
) -> Result<(&'a Entity, &'a Action), ExecutionError> {
    let pair = bound_state(core.state, actor, action, life)?;
    if !pair.1.owns_ground_route() && !pair.1.is_manufacturing() {
        return Err(ExecutionError::Invariant);
    }
    Ok(pair)
}

fn bound_state<'a>(
    state: &'a crate::simulation::SimulationState,
    actor: &str,
    action: &str,
    life: u64,
) -> Result<(&'a Entity, &'a Action), ExecutionError> {
    let entity = state.physical.entities
        .get(actor)
        .filter(|entity| entity.physical_life() == Some(life))
        .ok_or(ExecutionError::Invariant)?;
    let action = entity
        .actor
        .as_ref()
        .and_then(|actor| actor.action.as_ref())
        .filter(|value| value.id == action)
        .ok_or(ExecutionError::Invariant)?;
    Ok((entity, action))
}
fn supported(entity: &Entity) -> Option<(Point, &str)> {
    match &entity.placement {
        Some(Placement::World {
            position,
            support_surface_id: Some(surface),
            ..
        }) => Some((*position, surface)),
        _ => None,
    }
}
impl Action {
    pub(crate) fn at_destination(&self, entity: &Entity, tolerance: f64) -> bool {
        let Some(destination) = &self.destination else {
            return false;
        };
        supported(entity).is_some_and(|(point, surface)| {
            surface == destination.surface_id
                && crate::spatial::distance(point, destination.point()) <= tolerance
        })
    }
}

fn in_reach(entity: &Entity, action: &Action, tolerance: f64) -> bool {
    action.path.is_empty() && action.at_destination(entity, tolerance)
}
impl MoveAdvanceCursor {
    pub(crate) fn action_id(&self) -> Option<&str> {
        self.action_id.as_deref()
    }
    pub(crate) fn new(
        actor_id: &str,
        seconds: f64,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        if !seconds.is_finite() || seconds < 0.0 {
            return Err(ExecutionError::Invariant);
        }
        let reservation = budget.reserve(
            size_of::<Self>()
                .checked_add(actor_id.len())
                .ok_or(ExecutionError::Capacity)?,
        )?;
        Ok(Self {
            actor_id: actor_id.into(),
            action_id: None,
            physical_life: 0,
            practice_release: None,
            completing_lesson:None,
            requested_ranged_release: None,
            refreshing: false,
            failed_foot: None,
            refresh_release_review: false,
            ranged_point_review: None,
            seconds,
            work_rate: 1.0,
            phase: Phase::Start,
            motion: None,
            prepared_ground: None,
            ground_admitted: true,
            record_motion: None,
            observed_track: None,
            contact: None,
            strike_interception: None,
            timed_contact_review: None,
            follow: None,
            meal_sight: None,
            queries: None,
            binding,
            failure: None,
            hunt_lost_sight: false,
            pending: None,
            gathered_item: None,
            cast_result: None,
            production_result: None,
            impact_failure: None,
            impact_completion: None,
            event: None,
            after_event: Phase::Done,
            budget: budget.clone(),
            _reservation: reservation,
        })
    }
    /// Keep the rate captured before endpoint body changes.
    pub(crate) fn with_work_rate(mut self, rate: f64) -> Self {
        self.work_rate = rate;
        self
    }
    /// Borrow the still-current native preparation after ordinary endpoint
    /// work. The caller has already checked this action's live input window.
    pub(crate) fn pending_timed_release(
        source: &str,
        action: &Action,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Option<Self>, ExecutionError> {
        let Some(pending) = action.attack_execution.as_deref()
            .filter(|execution| execution.ready)
            .and_then(|execution| execution.pending_release.as_deref())
        else { return Ok(None); };
        if action.ranged.is_some() {
            let mut cursor = Self::release_request(
                source, action, binding, pending.lethal_permission.as_ref(),
                pending.selection(), pending.input, false, budget,
            )?;
            cursor.phase = Phase::PendingRangedRelease;
            cursor.refresh_release_review = true;
            return Ok(Some(cursor));
        }
        let mut cursor = Self::new(source, 0.0, binding, budget)?;
        cursor.reserve(action.id.len().checked_add(size_of::<ImpactCursor>())
            .ok_or(ExecutionError::Capacity)?)?;
        cursor.action_id = Some(action.id.clone());
        let mut impact = ImpactCursor::request_release(
            source, action, pending.input, false, pending.lethal_permission.as_ref(), binding, budget,
        )?;
        impact.refresh_release_review()?;
        cursor.contact = Some(Box::new(impact));
        Ok(Some(cursor))
    }

    /// The native release owner prepares the review from the reached cut.
    /// Moving it out leaves its independently funded target and wording intact.
    pub(crate) fn take_timed_release_review(
        &mut self,
        core: &CoreMutation<'_>,
    ) -> Result<Option<crate::contact::review::TimedReleaseReview>, ExecutionError> {
        let review = self.take_ranged_release_review().or_else(|| self.timed_contact_review.take());
        let Some(review) = review else { return Ok(None); };
        let (permission, storage) = *review;
        crate::contact::review::TimedReleaseReview::prepare(
            &*core.state,
            self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
            permission,
            storage,
            &self.budget,
        ).map(Some)
    }
    pub(crate) fn moving_contact(
        actor_id: &str,
        seconds: f64,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let mut cursor = Self::new(actor_id, seconds, binding, budget)?;
        cursor.phase = Phase::ContactMotionStart;
        Ok(cursor)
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
    fn fail(&mut self, reason: &str) -> Result<(), ExecutionError> {
        self.reserve(reason.len())?;
        self.failure = Some(reason.into());
        self.phase = Phase::Finish;
        Ok(())
    }
    fn fail_with(&mut self, reason: crate::text::JsText) -> Result<(), ExecutionError> {
        self.reserve(reason.storage_bytes())?;
        self.failure = Some(reason);
        self.phase = Phase::Finish;
        Ok(())
    }
    pub(crate) fn with_strike_interception(mut self, hit: Option<crate::contact::sweep::StrikeInterception>) -> Self {
        self.strike_interception = hit;
        self
    }

    pub(crate) fn restrict_ground(&mut self, admitted: bool) {
        self.ground_admitted = admitted;
    }

    pub(crate) fn use_ground_motion(&mut self, motion: crate::movement::PreparedGroundMotion) {
        self.prepared_ground = Some(motion);
    }

    fn start_motion(
        &mut self,
        core: &CoreMutation<'_>,
        distance: f64,
        phase: Phase,
    ) -> Result<(), ExecutionError> {
        if self.seconds > 0.0 {
            if !self.ground_admitted {
                self.phase = Phase::Done;
                return Ok(());
            }
            if let Some(prepared) = self.prepared_ground.take() {
                self.motion = Some(MotionOperation::from_prepared(prepared));
                self.phase = phase;
                return Ok(());
            }
        } else if matches!(phase, Phase::ZeroMotion | Phase::PositiveMotion) {
            let (entity, action) = bound(
                core,
                &self.actor_id,
                self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                self.physical_life,
            )?;
            if entity.spatial.flight.is_none()
                && let Some((foot, _)) = supported(entity)
                && action.path.first().is_none_or(|point| {
                    crate::spatial::distance(foot, point.point()) > core.state.installed.spatial.epsilon
                })
            {
                // Without elapsed time the motion cursor can only consume an already reached
                // waypoint. Skip copying the route and keep the usual arrival/target checks.
                self.phase = if phase == Phase::ZeroMotion { Phase::Check } else { Phase::Done };
                return Ok(());
            }
        }
        let mut motion = MotionOperation::start(
            core,
            &self.actor_id,
            distance,
            self.seconds > 0.0,
            self.binding,
            &self.budget,
        )?;
        if self.seconds > 0.0 && distance > 0.0 {
            motion.set_elapsed_rate(self.seconds, distance);
            match self.record_motion {
                Some(MotionRecording::Required) => motion.record_execution(self.seconds, distance)?,
                Some(MotionRecording::Optional(limit)) => motion.try_record_execution(self.seconds, distance, limit),
                None => (),
            }
        }
        self.motion = Some(motion);
        self.phase = phase;
        Ok(())
    }
    pub(crate) fn record_movement(&mut self) {
        self.record_motion = Some(MotionRecording::Required);
    }

    pub(crate) fn try_record_movement(&mut self, knot_limit: usize) {
        self.record_motion = Some(MotionRecording::Optional(knot_limit));
    }

    pub(crate) fn take_executed_track(&mut self) -> Option<super::MotionForecast> {
        self.observed_track.take()
    }

    pub(crate) fn step<'a>(
        &'a mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<MoveAdvanceAnswer>,
    ) -> Result<MoveAdvanceStep<'a>, ExecutionError> {
        let progress = self.drive(core, answer)?;
        Ok(match progress {
            Progress::Geometry => MoveAdvanceStep::Geometry(self.queries()?),
            Progress::Occurrence(event) => MoveAdvanceStep::Occurrence(event),
            Progress::Personal => MoveAdvanceStep::Personal(self.personal()?),
            Progress::Complete => MoveAdvanceStep::Complete,
        })
    }
    pub(crate) fn queries(&self) -> Result<&GeometryQueries, ExecutionError> {
        if let Some(contact) = &self.contact {
            contact.queries()
        } else if let Some(follow) = &self.follow {
            follow.queries().ok_or(ExecutionError::Invariant)
        } else if let Some(motion) = &self.motion {
            motion.queries().ok_or(ExecutionError::Invariant)
        } else if let Some(sight) = &self.meal_sight {
            Ok(sight.queries())
        } else if let Some(review) = &self.ranged_point_review {
            Ok(review.queries())
        } else {
            Ok(&self.queries.as_ref().ok_or(ExecutionError::Invariant)?.0)
        }
    }
    pub(crate) fn personal(&self) -> Result<&PendingActivityResult, ExecutionError> {
        if let Some(contact) = &self.contact {
            return contact.personal();
        }
        Ok(self
            .pending
            .as_ref()
            .ok_or(ExecutionError::Invariant)?
            .personal())
    }
    fn drive(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<MoveAdvanceAnswer>,
    ) -> Result<Progress, ExecutionError> {
        let installed = core.state.installed.clone();
        let rules = installed.ordinary_actions.value();
        if core.state.geometry_revision() != self.binding.geometry_revision {
            return Err(ExecutionError::Invariant);
        }
        if let Some(work) = &mut self.contact {
            let answer = answer.map(|answer| match answer {
                MoveAdvanceAnswer::Geometry(answer) => ContactAnswer::Geometry(answer),
                MoveAdvanceAnswer::Occurrence(answer) => ContactAnswer::Occurrence(answer),
                MoveAdvanceAnswer::Personal(answer) => ContactAnswer::Personal(answer),
            });
            let finished = match work.step(core, answer)? {
                ContactStep::Geometry => return Ok(Progress::Geometry),
                ContactStep::Occurrence(event) => return Ok(Progress::Occurrence(event)),
                ContactStep::Personal => return Ok(Progress::Personal),
                finished => finished,
            };
            self.timed_contact_review = work.requested_result().2;
            self.contact = None;
            match finished {
                ContactStep::AdvanceComplete => self.phase = Phase::Done,
                ContactStep::ActionComplete => self.phase = Phase::Finish,
                ContactStep::SightLost => {
                    self.hunt_lost_sight = crate::native_controller::foraging::lost_sight(
                        core,
                        &self.actor_id,
                        self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                    )?;
                    self.fail(&rules.natural_contact.unavailable)?;
                }
                ContactStep::Technical => {
                    let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
                    core.end_technical_attempt(&self.actor_id, id)?;
                    self.phase = Phase::Done;
                }
                ContactStep::Invalidated => self.fail(&rules.natural_contact.unavailable)?,
                _ => unreachable!("a terminal contact step was already selected"),
            }
            return self.drive(core, None);
        }
        let mut geometry = None;
        if let Some(answer) = answer {
            match answer {
                MoveAdvanceAnswer::Occurrence(completed) => {
                    if self.event.as_deref() != Some(completed.event_id()) {
                        return Err(ExecutionError::UnfinishedOccurrence);
                    }
                    self.event = None;
                    self.phase = self.after_event;
                    if let Some(id)=self.completing_lesson.take() && let Some(event)=self.finish_coaching_event(core,&id,&completed)? {
                        return Ok(Progress::Occurrence(event));
                    }
                    if let Some(event) = self.complete_practice_release(core, &completed)? {
                        return Ok(Progress::Occurrence(event));
                    }
                }
                MoveAdvanceAnswer::Personal(acquired) => {
                    let pending = self
                        .pending
                        .take()
                        .ok_or(ExecutionError::UnfinishedOccurrence)?;
                    let done = core.complete_finish_action(pending, &acquired)?;
                    if done.actor_id() != self.actor_id
                        || Some(done.action_id()) != self.action_id.as_deref()
                    {
                        return Err(ExecutionError::Invariant);
                    }
                    self.phase = Phase::Clear;
                }
                MoveAdvanceAnswer::Geometry(answer) => geometry = Some(answer),
            }
        } else if self.event.is_some() || self.pending.is_some() {
            return Err(ExecutionError::UnfinishedOccurrence);
        }
        if self.follow.is_some() {
            if self.follow_step(core, geometry.take())? {
                return Ok(Progress::Geometry);
            }
        }
        if self.motion.is_none() {
            if let Some(mut answer) = geometry.take() {
                if self.phase == Phase::FeedSight {
                    return self.feed_sight_answer(core, answer);
                }
                if self.phase == Phase::RangedLine {
                    return self.finish_ranged_line(core, answer);
                }
                if self.phase == Phase::RangedPointReview {
                    return self.finish_point_review(core, answer);
                }
                let (query, _guard) = self
                    .queries
                    .take()
                    .ok_or(ExecutionError::UnfinishedOccurrence)?;
                query
                    .validate_answers(&answer)
                    .map_err(|_| ExecutionError::Invariant)?;
                let action_id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
                let (_, action) = bound(core, &self.actor_id, action_id, self.physical_life)?;
                if self.phase == Phase::ApproachReach {
                    if answer.sight.pop() != Some(true) { return self.continue_approach(core, None); }
                    self.phase = Phase::Arrival;
                    return self.drive(core, None);
                }
                if self.phase == Phase::FeedReach {
                    return self.feed_reach_answer(core, answer.sight.pop() == Some(true));
                }
                if self.phase == Phase::CookReach {
                    return self.cook_reach_answer(core, answer.sight.pop() == Some(true));
                }
                if self.phase == Phase::GateWork { return self.finish_gate_geometry(core, answer); }
                if self.phase == Phase::ImpactWork { return self.finish_impact_geometry(core, answer); }
                if self.phase == Phase::HearthWork { return self.finish_hearth_geometry(core, answer); }
                if self.phase == Phase::SceneryWork { return self.finish_scenery_geometry(core, answer); }
                if self.phase == Phase::BoundaryWork { return self.finish_boundary_geometry(core, answer); }
                if self.phase == Phase::AssemblyWork { return self.finish_assembly_geometry(core, answer); }
                if self.phase == Phase::ScarReach {
                    return self.finish_scar_treatment(core, answer.sight.pop() == Some(true));
                }
                if self.phase == Phase::PracticeLine {
                    return self.finish_practice_line(core, answer.sight.pop() == Some(true));
                }
                if self.phase == Phase::CastLine {
                    return self.finish_cast_line(core, answer);
                }
                let replans = action.replans;
                let route = match self.phase {
                    Phase::Route => answer.routes.pop().ok_or(ExecutionError::Invariant)?,
                    Phase::Probe => {
                        let leg = query.walking.first().ok_or(ExecutionError::Invariant)?;
                        if answer.walking.pop() != Some(true)
                            || (action.avoid_exposure || action.route_concern.is_some())
                                && !installed.geometry.travel.dry_leg(&leg.from, &leg.to)
                        {
                            self.fail(&rules.unreachable.message)?;
                            return self.drive(core, None);
                        }
                        let destination = action
                            .destination
                            .as_ref()
                            .ok_or(ExecutionError::Invariant)?;
                        self._reservation.resize(
                            self._reservation
                                .bytes()
                                .checked_add(
                                    size_of::<SurfacePoint>() + destination.surface_id.len(),
                                )
                                .ok_or(ExecutionError::Capacity)?,
                        )?;
                        let mut path = Vec::with_capacity(1);
                        path.push(destination.physical().clone());
                        let travel = core.state.travel().path(&leg.from, &path);
                        RoutePlan::Reached {
                            path,
                            travel,
                            length: travel.metres,
                            expanded: 0,
                        }
                    }
                    _ => return Err(ExecutionError::Invariant),
                };
                let crate::geometry::GuardedRoutePlan(route, storage) =
                    crate::geometry::route_plan(route, &self.budget)?;
                if !core
                    .physical()
                    .admit_territorial_detour(&self.actor_id, &route)?
                {
                    self.fail(&rules.no_route.message)?;
                    return self.drive(core, None);
                }
                match route {
                    RoutePlan::Reached { path, travel, .. } => {
                        let (entity, action) =
                            bound(core, &self.actor_id, action_id, self.physical_life)?;
                        if action.needs_comparison(travel) {
                            let pace = installed
                                .movement_speed_at(entity, core.state.physical.header.sim_time)?;
                            let choice = crate::state::RouteChoice::new(travel.at_pace(pace));
                            core.request_route_choice(
                                &self.actor_id,
                                action_id,
                                choice,
                                &path,
                                &self.budget,
                            )?;
                            self.phase = Phase::Done;
                            return Ok(Progress::Complete);
                        }
                        core.physical().replace_action_route(
                            &self.actor_id,
                            action_id,
                            crate::state::FundedActionRoute::from_storage(
                                ActionRouteWrite {
                                    path,
                                    navigation: None,
                                    stage: "approaching".into(),
                                    replans,
                                },
                                storage,
                                &self.budget,
                            )?,
                        )?;
                        // The route was decided at this boundary. Giving it the preceding interval
                        // would move through positions already granted to other walkers.
                        self.phase = Phase::Done;
                    }
                    RoutePlan::Pending { mut request, .. } => {
                        let (entity, _) =
                            bound(core, &self.actor_id, action_id, self.physical_life)?;
                        if entity
                            .actor
                            .as_ref()
                            .is_some_and(|actor| actor.controller == "native")
                        {
                            if let Some(animal) = &entity.animal {
                                let pin = animal
                                    .episode
                                    .as_ref()
                                    .map_or(&animal.profile, |episode| &episode.profile_pin);
                                self._reservation.resize(
                                    self._reservation
                                        .bytes()
                                        .checked_add(pin.id.len() + pin.digest.len() + 64)
                                        .ok_or(ExecutionError::Capacity)?,
                                )?;
                                let key =
                                    profile_key(pin).map_err(|_| ExecutionError::Invariant)?;
                                let profile = installed
                                    .response_profiles
                                    .get(&key)
                                    .filter(|profile| profile.pin() == pin)
                                    .ok_or(ExecutionError::Invariant)?
                                    .value();
                                self._reservation.resize(
                                    self._reservation
                                        .bytes()
                                        .checked_add(6)
                                        .ok_or(ExecutionError::Capacity)?,
                                )?;
                                request.wait = Some(
                                    match profile.candidates.navigation_wait {
                                        NavigationWait::World => "world",
                                        NavigationWait::Entity => "entity",
                                    }
                                    .into(),
                                );
                            }
                        }
                        core.physical().replace_action_route(
                            &self.actor_id,
                            action_id,
                            crate::state::FundedActionRoute::from_storage(
                                ActionRouteWrite {
                                    path: Vec::new(),
                                    navigation: Some(NavigationPending {
                                        request,
                                        failure: None,
                                    }),
                                    stage: "approaching".into(),
                                    replans,
                                },
                                storage,
                                &self.budget,
                            )?,
                        )?;
                        self.phase = Phase::Done;
                    }
                    RoutePlan::InvalidEndpoint { .. } | RoutePlan::NoRoute { .. } => self.fail(&rules.no_route.message)?,
                    RoutePlan::BudgetExceeded { .. } => {
                        core.end_technical_attempt(&self.actor_id, action_id)?;
                        self.phase = Phase::Done;
                    }
                }
            } else if self.queries.is_some() {
                return Err(ExecutionError::UnfinishedOccurrence);
            }
        }
        loop {
            if let Some(motion) = &mut self.motion {
                let complete = match motion.step(core, geometry.take())? {
                    MotionStep::Geometry(_) => return Ok(Progress::Geometry),
                    MotionStep::Complete(complete) => complete,
                };
                self.binding = motion.binding();
                let body_contact = motion.body_contact_seconds();
                let stalled = motion.stalled_on_static;
                if let Some(track) = motion.take_executed_track() {
                    self.observed_track = Some(track);
                }
                self.motion = None;
                let action_id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
                if self.phase == Phase::EvadeMotion {
                    let rule = installed.occurrence_rules.value().evasion.as_ref().ok_or(ExecutionError::Invariant)?;
                    if !complete {
                        self.fail(&rule.obstructed)?;
                    } else if core.physical().advance_timed_work(
                        &self.actor_id, action_id, self.seconds, installed.time_epsilon,
                    )? {
                        self.phase = Phase::EvadeArrival;
                    } else {
                        self.phase = Phase::Done;
                    }
                    continue;
                }
                if self.phase == Phase::PositiveMotion {
                    let (entity, action) =
                        bound(core, &self.actor_id, action_id, self.physical_life)?;
                    if let Some(wait) = action.ground_wait.as_deref()
                        && let Some(leg) = &wait.courtesy
                        && !matches!(leg.phase, crate::state::CourtesyPhase::Holding)
                        && wait.leg_blocked != body_contact.is_some()
                    {
                        let mut changed = wait.clone();
                        changed.leg_blocked = body_contact.is_some();
                        let handle = core
                            .state
                            .physical
                            .entities
                            .handle(&entity.id)
                            .ok_or(ExecutionError::MissingEntity)?;
                        core.physical()
                            .set_ground_wait(handle, action_id, Some(changed))?;
                    }
                }
                if self.phase == Phase::PositiveMotion
                    && let Some(offset) = body_contact
                {
                    let (entity, action) =
                        bound(core, &self.actor_id, action_id, self.physical_life)?;
                    if action.can_wait_for_body(entity) {
                        use crate::state::{GroundConflict, GroundWait};
                        let endpoint = action.path.first().ok_or(ExecutionError::Invariant)?;
                        // Passage priority and courtesy phases belong to their arbiter.
                        // A stationary retry on the same leg needs no allocation or journal entry.
                        let existing = action.ground_wait.as_deref();
                        let keep = existing.is_some_and(|wait| match &wait.conflict {
                            GroundConflict::Passage {..} => true,
                            GroundConflict::Leg {endpoint: prior} =>
                                wait.courtesy.is_some() || prior == endpoint,
                        });
                        if !keep {
                            let wait = GroundWait {
                                since: (core.state.physical.header.sim_time - self.seconds
                                    + offset)
                                    .clamp(0.0, core.state.physical.header.sim_time),
                                conflict: GroundConflict::Leg {
                                    endpoint: endpoint.clone(),
                                },
                                courtesy: None,
                                leg_blocked: false,
                            };
                            let handle = core
                                .state
                                .physical
                                .entities
                                .handle(&self.actor_id)
                                .ok_or(ExecutionError::MissingEntity)?;
                            core.physical()
                                .set_ground_wait(handle, action_id, Some(wait))?;
                        }
                        self.phase = Phase::Done;
                        continue;
                    }
                }
                if !complete {
                    let (_, action) = bound(core, &self.actor_id, action_id, self.physical_life)?;
                    if let Some(choice) = action.route_choice {
                        // Static contact invalidates both continuations. Use the same
                        // repair allowance as ordinary walks, never default to crossing.
                        if action.replans.unwrap_or(0) >= installed.movement_settings.max_replans {
                            self.fail(&rules.movement_blocked_route)?;
                        } else {
                            core.physical()
                                .increment_action_replans(&self.actor_id, action_id)?;
                            core.request_route_choice(
                                &self.actor_id,
                                action_id,
                                choice,
                                &[],
                                &self.budget,
                            )?;
                            self.phase = Phase::Done;
                        }
                        continue;
                    }
                }
                if stalled && self.phase == Phase::PositiveMotion {
                    let (entity, action) = bound(core, &self.actor_id, action_id, self.physical_life)?;
                    // A first repair may find a detour to the same foot. If that
                    // still makes no progress, try another foot for this fixed
                    // observation only. Never infer the shape of a hidden wall.
                    if (action.approach.is_some() || action.approach_site.is_some())
                        && !entity.is_native_animal()
                        && action.replans.unwrap_or(0) > 0
                        && action.replans.unwrap_or(0) < installed.movement_settings.max_replans
                        && let Some(foot) = action.path.last()
                    {
                        self._reservation.resize(self._reservation.bytes()
                            + size_of::<SurfacePoint>() + foot.surface_id.len())?;
                        self.failed_foot = Some(Box::new(foot.clone()));
                    }
                }
                if !complete {
                    core.physical()
                        .clear_movement_path(&self.actor_id, action_id)?;
                }
                self.phase = if !complete
                    && bound(core, &self.actor_id, action_id, self.physical_life)?.1.follow.is_some()
                {
                    self.fail(&installed.occurrence_rules.value().response.offers.follow_outcomes.blocked)?;
                    Phase::Finish
                } else if self.phase == Phase::ContactMotion {
                    Phase::Done
                } else if self.phase == Phase::ZeroMotion || self.failed_foot.is_some() {
                    Phase::Check
                } else if !complete
                    && bound(core, &self.actor_id, action_id, self.physical_life)?
                        .1
                        .replans
                        .unwrap_or(0)
                        >= installed.movement_settings.max_replans
                {
                    self.fail(&rules.movement_blocked_route)?;
                    Phase::Finish
                } else {
                    Phase::Done
                };
                continue;
            }
            match self.phase {
                Phase::ContactMotionStart => {
                    let entity = core
                        .state
                        .physical
                        .entities
                        .get(&self.actor_id)
                        .ok_or(ExecutionError::MissingEntity)?;
                    let action = entity
                        .actor
                        .as_ref()
                        .and_then(|actor| actor.action.as_ref())
                        .ok_or(ExecutionError::MissingActor)?;
                    let motion = action.strike_motion.as_ref();
                    if motion.is_none() && !action.has_contact_approach() {
                        return Err(ExecutionError::Invariant);
                    }
                    if action.path.is_empty()
                        || action.navigation.is_some()
                        || installed
                            .capabilities
                            .capability_blocked(Some(entity), "locomotion")?
                    {
                        self.phase = Phase::Done;
                        continue;
                    }
                    self.reserve(action.id.len())?;
                    self.action_id = Some(action.id.clone());
                    self.physical_life =
                        entity.physical_life().ok_or(ExecutionError::MissingActor)?;
                    // The slice has already installed its closing time. The
                    // windup can move during the interval ending at release.
                    let opened_at = core.state.physical.header.sim_time - self.seconds;
                    let elapsed = motion.map_or(self.seconds, |motion| {
                        self.seconds.min((motion.release_at - opened_at).max(0.0))
                    });
                    self.start_motion(
                        core,
                        installed.movement_speed_at(entity, core.state.physical.header.sim_time - self.seconds)? * elapsed,
                        Phase::ContactMotion,
                    )?;
                }
                Phase::PendingRangedRelease => return self.check_ranged(core),
                Phase::Start => {
                    let entity = core
                        .state
                        .physical
                        .entities
                        .get(&self.actor_id)
                        .ok_or(ExecutionError::MissingEntity)?;
                    let Some(action) = entity
                        .actor
                        .as_ref()
                        .and_then(|actor| actor.action.as_ref())
                    else {
                        self.phase = Phase::Done;
                        continue;
                    };
                    // The status-effect's real condition/rate owner determines
                    // its completion; this action clock never counts it down.
                    if action.kind == "status-effect" {
                        self.phase = Phase::Done;
                        continue;
                    }
                    if !action.supported_native_action() {
                        return Err(ExecutionError::UnsupportedFamily);
                    }
                    self.reserve(action.id.len())?;
                    self.action_id = Some(action.id.clone());
                    self.physical_life =
                        entity.physical_life().ok_or(ExecutionError::MissingActor)?;
                    if let Some(monitor) = &action.monitor {
                        let result =
                            crate::plans::visual_monitor::timed_outcome(core.state, entity, monitor)?;
                        if let Some(result) = result {
                            self.reserve(crate::host::retained_size::HeapBytes::heap_bytes(&result)
                                .ok_or(ExecutionError::Capacity)?)?;
                            self.production_result = Some(result);
                            self.phase = Phase::Finish;
                        } else {
                            core.physical().advance_timed_work(
                                &self.actor_id,
                                self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                                self.seconds,
                                installed.time_epsilon,
                            )?;
                            self.phase = Phase::Done;
                        }
                        continue;
                    }
                    if let Some(evasion) = &action.evasion {
                        let rule = installed.occurrence_rules.value().evasion.as_ref().ok_or(ExecutionError::Invariant)?;
                        let now = core.state.physical.header.sim_time;
                        if evasion.source_life != self.physical_life
                            || !entity.actively_participates()
                            || installed.capabilities.capability_blocked(Some(entity), "locomotion")?
                            || installed.capabilities.capability_blocked(Some(entity), "actions")?
                        {
                            self.fail(&rule.interrupted)?;
                        } else if self.seconds > 0.0 {
                            let elapsed = self.seconds.min((evasion.ends_at - (now - self.seconds)).max(0.0));
                            self.start_motion(core, evasion.speed * elapsed, Phase::EvadeMotion)?;
                        } else {
                            self.phase = Phase::Done;
                        }
                        continue;
                    }
                    // Other tracks were admitted against this actual motion. Do not retest
                    // an endpoint target's reach using a partially updated group.
                    if self.seconds > 0.0 && self.prepared_ground.is_some() {
                        self.start_motion(core, 0.0, Phase::PositiveMotion)?;
                        continue;
                    }
                    if action.route_review_due() {
                        // New evidence consumes no physical repair attempt.
                        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
                        if let Some(mut choice) = action.route_choice {
                            choice.selected = None;
                            core.request_route_choice(
                                &self.actor_id,
                                id,
                                choice,
                                &[],
                                &self.budget,
                            )?;
                            self.phase = Phase::Done;
                        } else if action.review_route == Some(crate::state::RouteReview::Shortcut) {
                            core.queue_point_route(&self.actor_id, id, None, &self.budget)?;
                            self.phase = Phase::Done;
                        } else if action.uses_work_stance() {
                            return self.lost_stance(core, &rules.movement_changing_route);
                        } else {
                            core.physical()
                                .review_ground_route(&self.actor_id, id, None)?;
                            core.physical().clear_movement_path(&self.actor_id, id)?;
                            self.refreshing = true;
                            self.phase = Phase::Check;
                        }
                        continue;
                    }
                    // Only the common prefix is authorized. Reaching its end
                    // cannot start work, count as arrival, or trigger a repair.
                    if let Some(mut choice) = action.route_choice {
                        if let Some(pending) = &action.navigation {
                            // Detached readers intentionally skip stale origins.
                            // Restart the pair at the new foot or travel profile.
                            if !self.navigation_current(core, entity, action, pending)? {
                                choice.selected = None;
                                let id =
                                    self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
                                core.request_route_choice(
                                    &self.actor_id,
                                    id,
                                    choice,
                                    &[],
                                    &self.budget,
                                )?;
                            }
                            self.phase = Phase::Done;
                        } else if self.seconds > 0.
                            && !action.path.is_empty()
                            && action.stage == "approaching"
                            && !installed
                                .capabilities
                                .capability_blocked(Some(entity), "locomotion")?
                        {
                            let pace = installed.movement_speed_at(
                                entity,
                                core.state.physical.header.sim_time - self.seconds,
                            )?;
                            self.start_motion(core, pace * self.seconds, Phase::PositiveMotion)?;
                        } else {
                            self.phase = Phase::Done;
                        }
                        continue;
                    }
                    if action.follow.is_some() {
                        if self.seconds > 0.0 {
                            if action.stage == "approaching" && action.navigation.is_none() && !action.path.is_empty() {
                                self.start_motion(core, installed.movement_speed_at(entity, core.state.physical.header.sim_time - self.seconds)? * self.seconds, Phase::PositiveMotion)?;
                            } else {
                                self.phase = Phase::Done;
                            }
                        } else if self.prepare_follow(core)? {
                            return Ok(Progress::Geometry);
                        }
                        continue;
                    }
                    if action.is_natural_contact() {
                        self.contact = Some(Box::new(ImpactCursor::new(
                            &self.actor_id,
                            action,
                            self.seconds,
                            self.binding,
                            &self.budget,
                        )?.with_interception(self.strike_interception.take())));
                        return self.drive(core, None);
                    }
                    if action.is_picking_up() && !installed.retained.item_handling_read
                        .can_handle(&entity.spatial.body.id)
                    {
                        self.fail(&rules.not_applicable.message)?;
                        continue;
                    }
                    if action.is_operating_gate() && action.stage == "working" {
                        if action.remaining_seconds > self.seconds + installed.time_epsilon {
                            core.physical().advance_timed_work(&self.actor_id,
                                self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                                self.seconds, installed.time_epsilon)?;
                            self.phase = Phase::Done;
                            continue;
                        }
                        return self.check_gate(core);
                    }
                    if action.is_structural_impact() && action.stage == "working" {
                        if action.remaining_seconds > self.seconds + installed.time_epsilon {
                            core.physical().advance_timed_work(&self.actor_id,
                                self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                                self.seconds, installed.time_epsilon)?;
                            self.phase = Phase::Done;
                            continue;
                        }
                        return self.check_structural_impact(core);
                    }
                    if action.is_constructing() && action.stage == "working" {
                        if action.remaining_seconds > self.seconds + installed.time_epsilon {
                            core.physical().advance_timed_work(&self.actor_id,
                                self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                                self.seconds, installed.time_epsilon)?;
                            self.phase = Phase::Done;
                            continue;
                        }
                        return self.check_boundary(core);
                    }
                    if action.is_placing_hearth() && action.stage == "working" {
                        if action.remaining_seconds > self.seconds + installed.time_epsilon {
                            core.physical().advance_timed_work(&self.actor_id,
                                self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                                self.seconds, installed.time_epsilon)?;
                            self.phase = Phase::Done;
                            continue;
                        }
                        return self.check_hearth(core);
                    }
                    if action.is_working_scenery() && action.stage == "working" {
                        return self.advance_scenery(core);
                    }
                    if action.is_placing_assembly() {
                        if action.remaining_seconds > self.seconds + installed.time_epsilon {
                            core.physical().advance_timed_work(&self.actor_id,
                                self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                                self.seconds, installed.time_epsilon)?;
                            self.phase = Phase::Done;
                            continue;
                        }
                        return self.check_assembly(core);
                    }
                    if action.is_coaching(){if let Some(event)=self.coaching_progress(core)?{return Ok(Progress::Occurrence(event));}continue;}
                    if action.is_guard() {
                        match crate::contact::guard::advance(core, &self.actor_id)? {
                            Some(true) => self.phase = Phase::Finish,
                            Some(false) => self.phase = Phase::Done,
                            None => self.fail(&rules.not_applicable.message)?,
                        }
                        continue;
                    }
                    if action.is_ranged_attack() && action.stage == "working" {
                        if action.holds_ready_aim() {
                            return self.check_ranged(core);
                        }
                        if action.remaining_seconds > self.seconds + installed.time_epsilon {
                            core.physical().advance_timed_work(&self.actor_id,
                                self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                                self.seconds, installed.time_epsilon)?;
                            self.phase = Phase::Done;
                            continue;
                        }
                        return self.check_ranged(core);
                    }
                    if action.is_practice_shot() && action.stage == "working" {
                        if action.remaining_seconds > self.seconds + installed.time_epsilon {
                            core.physical().advance_timed_work(&self.actor_id,
                                self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                                self.seconds, installed.time_epsilon)?;
                            self.phase = Phase::Done;
                            continue;
                        }
                        return self.check_practice(core);
                    }
                    if action.is_treating_scar() {
                        if action.remaining_seconds > self.seconds + installed.time_epsilon {
                            core.physical().advance_timed_work(
                                &self.actor_id,
                                self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                                self.seconds,
                                installed.time_epsilon,
                            )?;
                            self.phase = Phase::Done;
                            continue;
                        }
                        return self.check_scar_treatment(core);
                    }
                    if action.is_treating_injury() {
                        if entity.world_support().is_none() || installed.capabilities.capability_blocked(Some(entity), "actions")? {
                            self.fail(&rules.not_applicable.message)?;
                        } else if action.remaining_seconds > self.seconds + installed.time_epsilon {
                            core.physical().advance_timed_work(&self.actor_id,
                                self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                                self.seconds, installed.time_epsilon)?;
                            self.phase = Phase::Done;
                        } else {
                            self.finish_injury_treatment(core)?;
                        }
                        continue;
                    }
                    if (action.is_picking_up() || action.is_tending_fire()) && action.stage == "working" {
                        if action.remaining_seconds > self.seconds + installed.time_epsilon {
                            core.physical().advance_timed_work(
                                &self.actor_id,
                                self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                                self.seconds,
                                installed.time_epsilon,
                            )?;
                            self.phase = Phase::Done;
                            continue;
                        }
                        return self.begin_feed_check(core);
                    }
                    if (action.feeding.is_some() || action.is_gathering() || action.is_harvesting()) && action.stage == "working" {
                        return self.begin_feed_check(core);
                    }
                    if action.is_manufacturing() {
                        return self.advance_craft(core);
                    }
                    if action.is_cooking() && action.stage == "working" {
                        return self.check_cook(core);
                    }
                    if action.is_casting() && action.stage == "working" {
                        return self.advance_cast(core);
                    }
                    if action.stage == "working" {
                        if core.physical().advance_timed_work(
                            &self.actor_id,
                            self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                            self.seconds,
                            installed.time_epsilon,
                        )? {
                            self.phase = Phase::Arrival
                        } else {
                            self.phase = Phase::Done
                        }
                        continue;
                    }
                    if action.stage != "approaching" {
                        return Err(ExecutionError::UnsupportedFamily);
                    }
                    if let Some(navigation) = &action.navigation {
                        if self.navigation_current(core, entity, action, navigation)? {
                            if let Some(failure) = &navigation.failure {
                                self.fail(failure)?;
                            } else {
                                self.phase = Phase::Done;
                            }
                            continue;
                        }
                        let action_id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
                        if action.work_approach.is_some() {
                            if core.refresh_work_approach(&self.actor_id, action_id)? {
                                self.phase = Phase::Done;
                            } else {
                                self.fail(&rules.unreachable.message)?;
                            }
                            continue;
                        }
                        if action.review_route.is_some() {
                            core.physical().review_ground_route(&self.actor_id, action_id, None)?;
                            core.physical().clear_movement_path(&self.actor_id, action_id)?;
                        }
                        self.refreshing = true;
                        core.physical().clear_action_navigation(&self.actor_id, action_id)?;
                    }
                    let (_, action) = bound(
                        core,
                        &self.actor_id,
                        self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                        self.physical_life,
                    )?;
                    if !action.uses_target_approach_path() && action.approach.is_none() && action.destination.is_none() {
                        self.fail(&rules.movement_missing_destination)?;
                        continue;
                    }
                    if self.seconds == 0.0
                        && action
                            .ground_wait
                            .as_ref()
                            .is_some_and(|wait| wait.courtesy.is_some())
                    {
                        // The original waypoints remain untouched throughout a courtesy leg.
                        self.phase = Phase::Done;
                    } else if self.seconds == 0.0 {
                        self.start_motion(core, 0.0, Phase::ZeroMotion)?
                    } else {
                        self.phase = Phase::Check
                    }
                }
                Phase::Check => {
                    let action_id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
                    let (entity, action) =
                        bound(core, &self.actor_id, action_id, self.physical_life)?;
                    if action.approach.is_some() {
                        return self.check_approach_move(core);
                    }
                    if action.feeding.is_some() || action.is_gathering() || action.is_harvesting() || action.is_picking_up() || action.is_tending_fire() {
                        return self.begin_feed_check(core);
                    }
                    if action.is_cooking() {
                        return self.check_cook(core);
                    }
                    if action.is_projectile_action() {
                        return self.advance_shot_approach(core);
                    }
                    let tolerance = if action.is_casting() {
                        let Some(source) = action.target_id.as_deref().and_then(|id| crate::casts::source(core.state, id)) else {
                            self.fail(crate::casts::messages().missing_source)?;
                            continue;
                        };
                        source.rules.definition.stance_tolerance
                    } else {
                        installed.movement_settings.arrival_tolerance
                    };
                    if in_reach(
                        entity,
                        action,
                        tolerance,
                    ) {
                        self.phase = Phase::Arrival;
                        continue;
                    }
                    let destination = action
                        .destination
                        .as_ref()
                        .ok_or(ExecutionError::Invariant)?;
                    let useful = action.path.last().is_some_and(|point| {
                        point.surface_id == destination.surface_id
                            && crate::spatial::distance(point.point(), destination.point())
                                <= installed.movement_settings.arrival_tolerance
                    });
                    if useful {
                        self.start_motion(
                            core,
                            installed.movement_speed_at(entity, core.state.physical.header.sim_time - self.seconds)? * self.seconds,
                            Phase::PositiveMotion,
                        )?;
                        continue;
                    }
                    if action.uses_work_stance() {
                        return self.lost_stance(core, &rules.movement_changing_route);
                    }
                    if !self.refreshing && action.replans.unwrap_or(0) >= installed.movement_settings.max_replans {
                        self.fail(&rules.movement_changing_route)?;
                        continue;
                    }
                    if !self.refreshing {
                        core.physical().increment_action_replans(&self.actor_id, action_id)?;
                    }
                    let (entity, action) =
                        bound(core, &self.actor_id, action_id, self.physical_life)?;
                    let Some((position, surface)) = supported(entity) else {
                        self.fail(&rules.unreachable.message)?;
                        continue;
                    };
                    let to = action
                        .destination
                        .as_ref()
                        .ok_or(ExecutionError::Invariant)?;
                    let blind =
                        crate::reception::vision_parameters(&installed, entity).radius == 0.0;
                    if blind
                        && crate::spatial::distance(position, to.point())
                            > installed.movement.direct_probe_max_distance()
                    {
                        self.fail(&rules.unreachable.message)?;
                        continue;
                    }
                    let guard = self.budget.reserve(
                        heap_sum([
                            size_of::<GeometryQueries>(),
                            size_of::<RouteQuery>().max(size_of::<WalkingSegment>()),
                            surface.len(),
                            to.surface_id.len(),
                            entity.ordinary_body_profile().id.len(),
                        ])
                        .ok_or(ExecutionError::Capacity)?,
                    )?;
                    let from = SurfacePoint {
                        x: position.x,
                        y: position.y,
                        z: position.z,
                        surface_id: surface.into(),
                    };
                    let body = entity.travel_body_profile().into_owned();
                    let to = to.physical().clone();
                    let avoid_exposure = action.avoid_exposure;
                    self.binding.serial = core.journal.next_provider_serial()?;
                    let mut queries = GeometryQueries::new(self.binding);
                    if blind {
                        queries.walking = Vec::with_capacity(1);
                        queries.walking.push(WalkingSegment { from, to, body });
                        self.phase = Phase::Probe
                    } else {
                        queries.plan_for(core.state, &self.actor_id, &self.budget)?;
                        queries.avoid_exposure = avoid_exposure;
                        queries.routes = Vec::with_capacity(1);
                        queries.routes.push(RouteQuery::Surface { from, to, body });
                        self.phase = Phase::Route
                    }
                    self.queries = Some((queries, guard));
                    return Ok(Progress::Geometry);
                }
                Phase::EvadeArrival => {
                    let action_id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
                    let (entity, action) = bound(core, &self.actor_id, action_id, self.physical_life)?;
                    let rule = installed.occurrence_rules.value().evasion.as_ref().ok_or(ExecutionError::Invariant)?;
                    // Evasion keeps its sole committed waypoint through the deadline.
                    if !action.at_destination(entity, crate::movement::evasion::COORDINATE_EPSILON) {
                        self.fail(&rule.obstructed)?;
                        continue;
                    }
                    self.reserve(
                        rule.finished.storage_bytes() + 3 * size_of::<NarrationPart>()
                            + self.actor_id.len() * 3 + rule.ended_event.len() + 128,
                    )?;
                    return Ok(Progress::Occurrence(self.emit(
                        core, rule.finished.clone(), &rule.ended_event, Phase::Finish,
                    )?));
                }
                Phase::Arrival => {
                    let action_id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
                    let (entity, action) =
                        bound(core, &self.actor_id, action_id, self.physical_life)?;
                    if action.is_operating_gate() { return self.check_gate(core); }
                    if action.is_structural_impact() { return self.check_structural_impact(core); }
                    if action.is_constructing() { return self.check_boundary(core); }
                    if action.is_placing_hearth() { return self.check_hearth(core); }
                    if action.is_working_scenery() { return self.check_scenery(core); }
                    if action.is_practice_shot() { return self.check_practice(core); }
                    if action.is_ranged_attack() { return self.check_ranged(core); }
                    if action.is_casting() {
                        return self.advance_cast(core);
                    }
                    if action.approach.is_none() && !in_reach(
                        entity,
                        action,
                        installed.movement_settings.arrival_tolerance,
                    ) {
                        self.fail(&rules.movement_destination_not_reached)?;
                        continue;
                    }
                    let native = action.native_locomotion.is_some();
                    let routine = if let Some(record) = core
                        .state
                        .activity
                        .active(action_id)
                        .map_err(ExecutionError::Activity)?
                    {
                        let mut context = ActivityRecordingContext::from_occurrence(record);
                        context.status = ActivityStatus::Completed;
                        context.outcome = Some((true, "completed"));
                        installed
                            .account_law()
                            .routine_movement(
                                core.state,
                                &self.actor_id,
                                context,
                                crate::worlds::MovementRecordingPhase::Arrival,
                                Some(false),
                            )
                            .map_err(ExecutionError::Received)?
                    } else {
                        false
                    };
                    self.phase = Phase::Finish;
                    if !native && !routine {
                        let point = entity
                            .world_position()
                            .ok_or(ExecutionError::InvalidPosition)?;
                        let bytes = rules
                            .arrival_heap_bound(point)
                            .ok_or(ExecutionError::Capacity)?;
                        self.reserve(
                            bytes
                                + 3 * size_of::<NarrationPart>()
                                + self.actor_id.len() * 3
                                + rules.movement_arrival_event.len()
                                + 128,
                        )?;
                        let text = rules
                            .arrival(point)
                            .map_err(|_| ExecutionError::Invariant)?;
                        return Ok(Progress::Occurrence(self.emit(
                            core,
                            text.into(),
                            &rules.movement_arrival_event,
                            Phase::Finish,
                        )?));
                    }
                }
                Phase::PickupRetire => self.retire_pickup_source(core)?,
                Phase::PieceRetire => self.retire_taken_down_piece(core)?,
                Phase::ImpactDetail => return self.emit_impact_detail(core),
                Phase::Finish => {
                    self.reserve(
                        rules
                            .maximum_message_bytes()
                            .ok_or(ExecutionError::Capacity)?
                            + self.failure.as_ref().map_or(0, crate::text::JsText::storage_bytes),
                    )?;
                    let result = if let Some(reason) = &self.failure {
                        Outcome {
                            spent: None,
                            outputs: None,
                            ok: false,
                            code: "action-failed".into(),
                            message: reason.clone(),
                            recipe_id: None,
                            item_id: None,
                            entity_id: None,
                            goal_id: None,
                            plan_id: None,
                            action_id: None,
                        }
                    } else if let Some(rule) = core.state.physical.entities.get(&self.actor_id)
                        .and_then(|entity| entity.actor.as_ref()).and_then(|actor| actor.action.as_ref())
                        .filter(|action| action.is_evading())
                        .and_then(|_| installed.occurrence_rules.value().evasion.as_ref())
                    {
                        self.reserve(rule.completed.storage_bytes())?;
                        let mut completed = rules.movement_completed.outcome(true);
                        completed.message = rule.completed.clone();
                        completed
                    } else if let Some(result) = self.production_result.take() {
                        result
                    } else if let Some(result) = self.cast_result.take() {
                        result
                    } else if let Some(output) = self.gathered_item.take() {
                        let mut completed = rules.movement_completed.outcome(true);
                        completed.message = crate::worlds::base_gathering::copy().completed.as_str().into();
                        self.reserve(output.item_id.len() + size_of::<crate::commands::ActivityOutput>())?;
                        completed.item_id = Some(output.item_id.clone());
                        completed.outputs = Some(vec![output]);
                        completed
                    } else if core
                        .state
                        .physical
                        .entities
                        .get(&self.actor_id)
                        .and_then(|entity| entity.actor.as_ref())
                        .and_then(|actor| actor.action.as_ref())
                        .is_some_and(|action| action.feeding.is_some())
                    {
                        let mut completed = rules.movement_completed.outcome(true);
                        completed.message = crate::worlds::base_foraging::feeding_terms()
                            .completed
                            .as_str()
                            .into();
                        completed
                    } else {
                        rules.movement_completed.outcome(true)
                    };
                    match core.begin_finish_action(
                        &self.actor_id,
                        self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                        result,
                    )? {
                        ActionFinish::Complete(done) => {
                            if done.actor_id() != self.actor_id
                                || Some(done.action_id()) != self.action_id.as_deref()
                            {
                                return Err(ExecutionError::Invariant);
                            }
                            self.phase = Phase::Clear;
                        }
                        ActionFinish::Personal(pending) => {
                            self.pending = Some(pending);
                            return Ok(Progress::Personal);
                        }
                    }
                }
                Phase::Clear => {
                    if let Some(action)=self.action_id.as_ref(){core.physical().finish_coaching_member(&self.actor_id,action)?;}
                    if self.failure.is_some() && !self.hunt_lost_sight {
                        crate::native_controller::foraging::work_failed(
                            core,
                            &self.actor_id,
                            self.action_id.as_deref().ok_or(ExecutionError::Invariant)?,
                        )?;
                    }
                    core.physical().replace_action(
                        &self.actor_id,
                        None,
                        ActionWrite {
                            generation: PlanGenerationWrite::Preserve,
                            behavior: None,
                        },
                    )?;
                    self.phase = if self.failure.is_some() {
                        Phase::Stopped
                    } else {
                        Phase::Done
                    };
                }
                Phase::Stopped => {
                    let reason_bytes = self.failure.as_ref().ok_or(ExecutionError::Invariant)?.storage_bytes();
                    self.reserve(
                        rules.action_stopped_prefix.len()
                            + reason_bytes
                            + 3 * size_of::<NarrationPart>()
                            + self.actor_id.len() * 3
                            + rules.action_stopped_event.len()
                            + 128,
                    )?;
                    let reason = self.failure.as_ref().ok_or(ExecutionError::Invariant)?;
                    let text = crate::text::JsText::concat(&[&rules.action_stopped_prefix.as_str().into(), reason]);
                    return Ok(Progress::Occurrence(self.emit(
                        core,
                        text,
                        &rules.action_stopped_event,
                        Phase::Done,
                    )?));
                }
                Phase::Done => return Ok(Progress::Complete),
                Phase::Follow
                | Phase::ApproachReach
                | Phase::Route
                | Phase::Probe
                | Phase::ZeroMotion
                | Phase::PositiveMotion
                | Phase::ContactMotion
                | Phase::EvadeMotion
                | Phase::FeedReach
                | Phase::FeedSight
                | Phase::HearthWork
                | Phase::SceneryWork
                | Phase::AssemblyWork
                | Phase::GateWork
                | Phase::ImpactWork
                | Phase::BoundaryWork
                | Phase::ScarReach
                | Phase::PracticeLine | Phase::RangedLine | Phase::RangedPointReview
                | Phase::CastLine
                | Phase::CookReach => {
                    return Err(ExecutionError::Invariant);
                }
            }
        }
    }
    fn emit(
        &mut self,
        core: &mut CoreMutation<'_>,
        text: crate::text::JsText,
        event_type: &str,
        next: Phase,
    ) -> Result<StagedOccurrence, ExecutionError> {
        let mut parts = Vec::with_capacity(3);
        parts.push(NarrationPart::Participant {
            entity_id: self.actor_id.clone(),
            role: PersonRole::Subject,
            article: None,
        });
        parts.push(NarrationPart::Literal(" ".into()));
        parts.push(NarrationPart::Literal(text));
        let activity = (self.phase == Phase::EvadeArrival).then(|| {
            self.action_id.as_deref().ok_or(ExecutionError::Invariant)
        }).transpose()?;
        if let Some(action) = activity {
            self.reserve(crate::host::retained_size::map_storage::<String, crate::reception::EventScalar>(2)
                .ok_or(ExecutionError::Capacity)? + action.len() * 2 + "actionIdsemanticTrigger".len())?;
        }
        let data = if self.phase == Phase::EvadeArrival {
            let action = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
            Some(indexmap::IndexMap::from([
                ("actionId".into(), crate::reception::EventScalar::Text(action.into())),
                ("semanticTrigger".into(), crate::reception::EventScalar::Boolean(true)),
            ]))
        } else {
            None
        };
        let event = core.stage_event(EventEmissionIntent {
            event_type: event_type.into(),
            text: EmissionText::Narration(Narration { parts }),
            audience: AudienceSelection::Physical,
            source_id: Some(self.actor_id.clone()),
            target_id: None,
            data,
            scope: EventScope::External,
            origin: None,
            exposure: None,
        })?;
        self.event = Some(event.id.clone());
        self.after_event = next;
        Ok(event)
    }
}
