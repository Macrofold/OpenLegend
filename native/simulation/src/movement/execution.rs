//! A real supported-path operation over the existing geometry providers. Only
//! its successful prefix reaches the sole placement/path writer on completion.
use super::*;
use crate::execution::{CoreMutation, ExecutionError};
use crate::geometry::{
    BodySweepGroup, BodySweepMode, GeometryAnswers, GeometryBinding, GeometryQueries,
    SurfaceLineQuery, WalkingSegment,
};
use crate::host::retained_size::{HeapBytes, heap_sum};
use crate::host::{ByteBudget, ByteReservation};
use crate::work::WorkUnit;
use std::mem::size_of;

pub(crate) enum MotionStep<'a> {
    Geometry(&'a GeometryQueries),
    Complete(bool),
}
struct SweepProgress {
    kind: MotionQuestion,
    from: SurfacePoint,
    to: SurfacePoint,
    next: usize,
    first: Option<f64>,
}
pub(crate) struct MotionOperation {
    pub(super) cursor: Option<MotionCursor>,
    sweep: Option<OccupiedSweep>,
    progress: Option<SweepProgress>,
    query: Option<(GeometryQueries, ByteReservation)>,
    binding: GeometryBinding,
    budget: ByteBudget,
    complete: Option<bool>,
    pub(super) stalled_on_static: bool,
    pub(super) forecast: Option<MotionForecast>,
    _reservation: ByteReservation,
    pub(super) deferred: bool,
    pub(super) excluded: Option<std::sync::Arc<indexmap::IndexSet<EntityHandle>>>,
    pub(super) contact_seconds: Option<f64>,
    prepared_start: Option<(u64, SurfacePoint)>,
}
pub(crate) fn error(error: MovementError) -> ExecutionError {
    match error {
        MovementError::Work(error) => ExecutionError::Work(error),
        MovementError::Capacity => ExecutionError::Capacity,
        MovementError::UnsupportedFamily => ExecutionError::UnsupportedFamily,
        MovementError::MissingEntity => ExecutionError::MissingEntity,
        MovementError::MissingAction => ExecutionError::MissingActor,
        _ => ExecutionError::Invariant,
    }
}
impl MotionOperation {
    pub(crate) fn start(
        core: &CoreMutation<'_>,
        actor_id: &str,
        distance_budget: f64,
        occupied: bool,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let entity = core
            .state
            .physical
            .entities
            .get(actor_id)
            .ok_or(ExecutionError::MissingEntity)?;
        let action = entity
            .actor
            .as_ref()
            .and_then(|actor| actor.action.as_ref())
            .ok_or(ExecutionError::MissingActor)?;
        Self::with_path(
            core,
            actor_id,
            &action.path,
            Some(&action.id),
            distance_budget,
            occupied,
            binding,
            budget,
            None,
        )
    }
    /// A transient steering route uses the same physical prefix writer without
    /// allocating an Action or changing the character's physical work slot.
    pub(crate) fn start_steering(
        core: &CoreMutation<'_>,
        actor_id: &str,
        path: &[SurfacePoint],
        distance_budget: f64,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        Self::with_steering(core, actor_id, path, distance_budget, None, binding, budget)
    }

    fn with_steering(
        core: &CoreMutation<'_>,
        actor_id: &str,
        path: &[SurfacePoint],
        distance_budget: f64,
        seconds: Option<f64>,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let mut motion = Self::with_path(
            core, actor_id, path, None, distance_budget, true, binding, budget, seconds,
        )?;
        motion.cursor.as_mut().ok_or(ExecutionError::Invariant)?.enable_wall_slide();
        Ok(motion)
    }

    /// Prepare the same checked path and occupied prefix for elapsed contact
    /// prediction. The resulting track owns its reservation and has no effect.
    pub(crate) fn forecast(
        core: &CoreMutation<'_>,
        entity: &Entity,
        path: &[SurfacePoint],
        action_id: Option<&str>,
        distance_budget: f64,
        occupied: bool,
        seconds: f64,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        Self::with_path(
            core, &entity.id, path, action_id, distance_budget, occupied, binding, budget,
            Some(seconds),
        )
    }

    pub(crate) fn into_forecast(self) -> Result<MotionForecast, ExecutionError> {
        self.forecast.ok_or(ExecutionError::Invariant)
    }

    pub(crate) fn record_execution(
        &mut self,
        seconds: f64,
        distance_budget: f64,
    ) -> Result<(), ExecutionError> {
        self.cursor.as_mut().ok_or(ExecutionError::Invariant)?
            .record_execution(seconds, distance_budget, None, &self.budget).map_err(error)
    }

    /// Optional presentation retains only a short written motion prefix.
    /// A longer or unfunded recording is absent without refusing the move.
    pub(crate) fn try_record_execution(
        &mut self, seconds: f64, distance_budget: f64, knot_limit: usize,
    ) {
        if let Some(cursor) = self.cursor.as_mut() {
            let _ = cursor.record_execution(seconds, distance_budget, Some(knot_limit), &self.budget);
        }
    }

    pub(crate) fn take_executed_track(&mut self) -> Option<MotionForecast> {
        self.forecast.take()
    }

    fn with_path(
        core: &CoreMutation<'_>,
        actor_id: &str,
        path: &[SurfacePoint],
        action_id: Option<&str>,
        distance_budget: f64,
        occupied: bool,
        binding: GeometryBinding,
        budget: &ByteBudget,
        forecast_seconds: Option<f64>,
    ) -> Result<Self, ExecutionError> {
        if !distance_budget.is_finite()
            || distance_budget < 0.0
            || binding.geometry_revision != core.state.geometry_revision()
        {
            return Err(ExecutionError::Invariant);
        }
        let entity = core
            .state
            .physical
            .entities
            .get(actor_id)
            .ok_or(ExecutionError::MissingEntity)?;
        let pack_range = crate::native_controller::foraging::remaining_pack_travel(
            &core.state.installed,
            entity,
            action_id,
        )?;
        let handle = core
            .state
            .physical
            .entities
            .handle(actor_id)
            .ok_or(ExecutionError::MissingEntity)?;
        let support = match &entity.placement {
            Some(crate::state::Placement::World {
                support_surface_id: Some(support),
                ..
            }) => support,
            _ => return Err(ExecutionError::InvalidPosition),
        };
        let maximum = path
            .iter()
            .map(|point| point.surface_id.len())
            .chain(std::iter::once(support.len()))
            .max()
            .unwrap_or(0);
        let bytes = heap_sum([
            size_of::<Self>(),
            size_of::<MotionCursor>(),
            path.len()
                .checked_mul(size_of::<SurfacePoint>())
                .ok_or(ExecutionError::Capacity)?,
            path.iter()
                .try_fold(0usize, |bytes, point| {
                    bytes.checked_add(point.surface_id.len())
                })
                .ok_or(ExecutionError::Capacity)?,
            maximum.checked_mul(12).ok_or(ExecutionError::Capacity)?,
            action_id.map_or(0, str::len),
            entity.ordinary_body_profile().id.len(),
        ])
        .ok_or(ExecutionError::Capacity)?;
        let mut reservation = budget.reserve(bytes)?;
        let epsilon = core.state.installed.spatial.epsilon;
        let mut cursor = if let Some(seconds) = forecast_seconds {
            let cursor = MotionCursor::start_forecast(
                handle, entity, path.to_vec(), distance_budget, seconds, occupied, epsilon, budget,
            ).map_err(error)?;
            reservation.resize(size_of::<Self>())?;
            cursor
        } else {
            MotionCursor::start(
                handle, entity, path.to_vec(), action_id, distance_budget, occupied, epsilon,
            ).map_err(error)?
        };
        if let Some(range) = pack_range {
            cursor.range_left = cursor.range_left.min(range);
        }
        // Explicit manoeuvres have a fixed trajectory and deadline. The only
        // standalone forecast is the proposed evasion, before it has an action.
        cursor.fixed_rate = forecast_seconds.is_some()
            || entity
                .actor
                .as_ref()
                .and_then(|a| a.action.as_ref())
                .is_some_and(|a| a.evasion.is_some() || a.strike_motion.is_some());
        cursor.grid = Some(core.state.installed.geometry.travel.clone());
        Ok(Self {
            cursor: Some(cursor),
            deferred: false,
            excluded: None,
            contact_seconds: None,
            prepared_start: None,
            sweep: None,
            progress: None,
            query: None,
            binding,
            budget: budget.clone(),
            complete: None,
            stalled_on_static: false,
            forecast: None,
            _reservation: reservation,
        })
    }
    /// A bound passage query already proved a fixed obstruction at this foot.
    /// Let the action owner's usual blocked-route handling decide its next step.
    pub(crate) fn stop_at_proved_static_obstruction(&mut self) -> Result<(), ExecutionError> {
        self.cursor.as_mut().ok_or(ExecutionError::Invariant)?.phase = Phase::Done(false);
        Ok(())
    }

    pub(crate) fn set_elapsed_rate(&mut self, seconds: f64, distance: f64) {
        if let Some(cursor) = &mut self.cursor {
            cursor.set_clock(seconds, distance);
        }
    }
    pub(crate) fn body_contact_seconds(&self) -> Option<f64> {
        self.contact_seconds
    }
    /// Reuse the prepared cursor and its funded path. Only the ordinary step
    /// completion below can commit it through the physical placement writer.
    pub(crate) fn from_prepared(mut motion: PreparedGroundMotion) -> Self {
        motion.operation.deferred = false;
        motion.operation.complete = None;
        motion.operation.excluded = None;
        motion.operation
    }
    pub(crate) fn prepare_ground(
        core: &CoreMutation<'_>,
        entity: &Entity,
        path: &[SurfacePoint],
        action_id: Option<&str>,
        distance: f64,
        seconds: f64,
        speed: f64,
        courtesy: bool,
        dynamic: bool,
        excluded: std::sync::Arc<indexmap::IndexSet<EntityHandle>>,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let mut motion = Self::with_path(
            core, &entity.id, path, action_id, distance, true, binding, budget, None,
        )?;
        let cursor = motion.cursor.as_mut().ok_or(ExecutionError::Invariant)?;
        motion.prepared_start = Some((
            entity.physical_life().ok_or(ExecutionError::Invariant)?,
            cursor.position.clone(),
        ));
        cursor.courtesy_leg = courtesy;
        if action_id.is_none() {
            cursor.enable_wall_slide();
        }
        motion.deferred = true;
        cursor.set_clock(seconds, speed * seconds);
        if dynamic {
            cursor.ground_trace = Some(super::traffic::GroundTrace::new(cursor, budget)?);
        }
        cursor
            .record_execution(seconds, speed * seconds, None, budget)
            .map_err(error)?;
        motion.excluded = Some(excluded);
        Ok(motion)
    }
    pub(crate) fn queries(&self) -> Option<&GeometryQueries> {
        self.query.as_ref().map(|(query, _)| query)
    }
    pub(crate) fn binding(&self) -> GeometryBinding {
        self.binding
    }
    pub(crate) fn step<'a>(
        &'a mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<GeometryAnswers>,
    ) -> Result<MotionStep<'a>, ExecutionError> {
        if let Some(mut answer) = answer {
            let (query, _reservation) = self
                .query
                .take()
                .ok_or(ExecutionError::UnfinishedOccurrence)?;
            query
                .validate_answers(&answer)
                .map_err(|_| ExecutionError::Invariant)?;
            let progress = self.progress.as_mut().ok_or(ExecutionError::Invariant)?;
            let cursor = self.cursor.as_mut().ok_or(ExecutionError::Invariant)?;
            match progress.kind {
                MotionQuestion::Walk => {
                    cursor
                        .answer_clear(answer.walking.pop().ok_or(ExecutionError::Invariant)?)
                        .map_err(error)?;
                    self.progress = None;
                }
                MotionQuestion::SteeringWall => {
                    cursor
                        .answer_wall(answer.steering_walls.pop().ok_or(ExecutionError::Invariant)?)
                        .map_err(error)?;
                    self.progress = None;
                }
                MotionQuestion::SlideLine => {
                    let path = answer.surface_lines.pop().ok_or(ExecutionError::Invariant)?
                        .map_or_else(Vec::new, |leg| leg.path);
                    self._reservation.resize(
                        self._reservation
                            .bytes()
                            .checked_add(path.heap_bytes().ok_or(ExecutionError::Capacity)?)
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    cursor.answer_slide_line(path).map_err(error)?;
                    self.progress = None;
                }
                MotionQuestion::OccupiedClear | MotionQuestion::OccupiedFirstContact => {
                    let answer = answer.body_sweeps.pop().ok_or(ExecutionError::Invariant)?;
                    // This whole requested prefix fit every actual meter before
                    // dispatch. No callback advances this private candidate
                    // while it waits, so charge its actual tested prefix once.
                    core.journal
                        .meters
                        .charge(&[(WorkUnit::Tests, answer.tested)])?;
                    progress.next = progress
                        .next
                        .checked_add(
                            usize::try_from(answer.tested)
                                .map_err(|_| ExecutionError::Invariant)?,
                        )
                        .ok_or(ExecutionError::Capacity)?;
                    if let Some(fraction) = answer.fraction {
                        progress.first =
                            Some(progress.first.map_or(fraction, |prior| prior.min(fraction)));
                    }
                    let finished = progress.next
                        == self
                            .sweep
                            .as_ref()
                            .ok_or(ExecutionError::Invariant)?
                            .bounds
                            .len();
                    if matches!(progress.kind, MotionQuestion::OccupiedClear)
                        && answer.fraction.is_some()
                    {
                        cursor.answer_clear(false).map_err(error)?;
                        self.progress = None;
                    } else if finished {
                        match progress.kind {
                            MotionQuestion::OccupiedClear => {
                                cursor.answer_clear(true).map_err(error)?
                            }
                            MotionQuestion::OccupiedFirstContact => {
                                cursor.answer_contact(progress.first).map_err(error)?
                            }
                            _ => return Err(ExecutionError::Invariant),
                        };
                        self.progress = None;
                    }
                }
            }
        } else if self.query.is_some() {
            return Err(ExecutionError::UnfinishedOccurrence);
        }
        loop {
            if let Some(complete) = self.complete {
                return Ok(MotionStep::Complete(complete));
            }
            if self.progress.is_none() {
                let cursor = self.cursor.as_mut().ok_or(ExecutionError::Invariant)?;
                let Some((kind, from, to)) = cursor.question() else {
                    if cursor.body_blocked && self.contact_seconds.is_none() {
                        self.contact_seconds = Some(cursor.elapsed);
                    }
                    if self.deferred {
                        self.complete = cursor.result();
                        continue;
                    }
                    if let Some((life, start)) = self.prepared_start.take() {
                        let actor = core
                            .state
                            .physical
                            .entities
                            .resolve(cursor.actor)
                            .ok_or(ExecutionError::MissingEntity)?;
                        if actor.physical_life() != Some(life)
                            || actor.supported_position().as_ref() != Some(&start)
                            || self.binding.geometry_revision != core.state.geometry_revision()
                        {
                            return Err(ExecutionError::Invariant);
                        }
                    }
                    let mut cursor = self.cursor.take().ok_or(ExecutionError::Invariant)?;
                    let read_only = cursor.is_forecast();
                    if let Some(recorded) = cursor.take_motion_track().map_err(error)? {
                        self.forecast = Some(recorded);
                    }
                    self.stalled_on_static = cursor.result() == Some(false)
                        && !cursor.body_blocked && !cursor.courtesy_leg && !cursor.progressed_from_wait();
                    let complete = if read_only {
                        self.forecast.as_ref().ok_or(ExecutionError::Invariant)?.complete
                    } else {
                        let (actor, wetness) = (cursor.actor, cursor.ground_wetness());
                        let complete = core.physical().finish_motion(cursor)?;
                        core.apply_ground_wetness(actor, wetness)?;
                        complete
                    };
                    self.complete = Some(complete);
                    continue;
                };
                if matches!(kind, MotionQuestion::OccupiedClear | MotionQuestion::OccupiedFirstContact) {
                    let furthest = cursor.next.point();
                    if self.sweep.as_ref().is_none_or(|sweep| {
                        sweep.from != from.point() || sweep.furthest != furthest
                    }) {
                        self.sweep = None;
                        let entity = core
                            .state
                            .physical
                            .entities
                            .resolve(cursor.actor)
                            .ok_or(ExecutionError::MissingEntity)?;
                        self.sweep = Some(
                            OccupiedSweep::prepare_filtered(
                                &core.state.physical.bodies,
                                &core.state.physical.entities,
                                &core.state.installed.status_policy,
                                entity,
                                &entity.travel_body_profile(),
                                from.point(),
                                furthest,
                                &self.budget,
                                &mut core.journal.meters,
                                |other| self.excluded.as_ref().is_some_and(|moving| moving.contains(&other)),
                            )
                            .map_err(error)?,
                        );
                    }
                }
                self.progress = Some(SweepProgress {
                    kind,
                    from,
                    to,
                    next: 0,
                    first: None,
                });
            }
            let progress = self.progress.as_ref().ok_or(ExecutionError::Invariant)?;
            let cursor = self.cursor.as_ref().ok_or(ExecutionError::Invariant)?;
            self.binding.serial = core.journal.next_provider_serial()?;
            if core.state.geometry_revision() != self.binding.geometry_revision {
                return Err(ExecutionError::Invariant);
            }
            let mut query;
            let reservation;
            if matches!(progress.kind, MotionQuestion::SlideLine) {
                reservation = self.budget.reserve(
                    size_of::<GeometryQueries>() + size_of::<SurfaceLineQuery>() + progress.from.surface_id.len(),
                )?;
                query = GeometryQueries::new(self.binding);
                query.surface_lines = vec![SurfaceLineQuery {
                    from: progress.from.clone(),
                    x: progress.to.x,
                    z: progress.to.z,
                    body: None,
                }];
            } else if matches!(progress.kind, MotionQuestion::Walk | MotionQuestion::SteeringWall) {
                reservation = self.budget.reserve(
                    size_of::<GeometryQueries>()
                        + size_of::<WalkingSegment>()
                        + progress.from.surface_id.len()
                        + progress.to.surface_id.len()
                        + cursor.body().id.len(),
                )?;
                query = GeometryQueries::new(self.binding);
                let leg = WalkingSegment {
                    from: progress.from.clone(),
                    to: progress.to.clone(),
                    body: cursor.body().clone(),
                };
                if matches!(progress.kind, MotionQuestion::SteeringWall) {
                    query.steering_walls = vec![leg];
                } else {
                    query.walking = vec![leg];
                }
            } else {
                let sweep = self.sweep.as_ref().ok_or(ExecutionError::Invariant)?;
                let remaining = sweep
                    .bounds
                    .len()
                    .checked_sub(progress.next)
                    .ok_or(ExecutionError::Invariant)?;
                if remaining == 0 {
                    let cursor = self.cursor.as_mut().ok_or(ExecutionError::Invariant)?;
                    match progress.kind {
                        MotionQuestion::OccupiedClear => {
                            cursor.answer_clear(true).map_err(error)?
                        }
                        MotionQuestion::OccupiedFirstContact => {
                            cursor.answer_contact(progress.first).map_err(error)?
                        }
                        _ => return Err(ExecutionError::Invariant),
                    };
                    self.progress = None;
                    continue;
                }
                let count = remaining.min(
                    usize::try_from(core.journal.meters.remaining(WorkUnit::Tests)?)
                        .unwrap_or(usize::MAX),
                );
                if count == 0 {
                    core.journal.meters.charge(&[(WorkUnit::Tests, 1)])?;
                    return Err(ExecutionError::Invariant);
                }
                reservation = self.budget.reserve(
                    size_of::<GeometryQueries>()
                        + size_of::<BodySweepGroup>()
                        + count
                            .checked_mul(size_of::<Bounds>())
                            .ok_or(ExecutionError::Capacity)?
                        + sweep.body.id.len(),
                )?;
                query = GeometryQueries::new(self.binding);
                query.body_sweeps = Vec::with_capacity(1);
                query.body_sweeps.push(BodySweepGroup {
                    bounds: sweep.bounds[progress.next..progress.next + count].to_vec(),
                    from: progress.from.point(),
                    to: progress.to.point(),
                    body: sweep.body.clone(),
                    mode: if matches!(progress.kind, MotionQuestion::OccupiedClear) {
                        BodySweepMode::FirstHit
                    } else {
                        BodySweepMode::NearestHit
                    },
                });
            }
            self.query = Some((query, reservation));
            return Ok(MotionStep::Geometry(
                &self.query.as_ref().ok_or(ExecutionError::Invariant)?.0,
            ));
        }
    }
}
