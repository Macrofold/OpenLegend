//! The interval prediction admits a clock boundary. Resolve its actual
//! contact after motion, with current physical participation and sight.
use super::*;
use super::local_pose::{Avoidance, AvoidanceStep};
use super::crossing::{ClearedCrossing, CloseStep};
use crate::execution::CrossingChange;
use super::passage::{PassageHit, PassageHits};
use crate::body::{
    BodyAnswer, BodyStep, HealthChangeCursor, ProjectileContact, ScarEffect, scar_factor,
};
use crate::combat_pose::{CombatPoseClock, FittedContact, ValidatedFit};
use crate::events::{
    AudienceSelection, CompletedOccurrence, EmissionText, EventEmissionIntent, EventScope,
};
use crate::execution::StagedOccurrence;
use crate::geometry::MovementRayHit;
use crate::host::retained_size::HeapBytes;
use crate::narration::{Narration, NarrationPart, PersonRole};
use crate::reception::{EventScalar, SightBatch};
use crate::text::JsText;
use indexmap::IndexMap;

pub(in super::super) enum ProjectileSettleStep {
    Geometry,
    Event(StagedOccurrence),
    Done,
}

pub(in super::super) struct ProjectileSettle {
    horizon: f64,
    seconds: f64,
    ray_started_at: Option<f64>,
    solids: Vec<Option<MovementRayHit>>,
    preexisting: usize,
    launched_solids: Option<GeometryQueries>,
    order: Option<Vec<(String, usize)>>,
    next: usize,
    started: bool,
    tracks: Option<PassageTracks>,
    fitted_motion_starts: Vec<FittedMotionStart>,
    scan: Option<PassageScan>,
    passages: Option<PassageHits>,
    next_passage: usize,
    approaches: Option<PassageHits>,
    next_approach: usize,
    early: Option<EarlyReaction>,
    expected_passage: Option<String>,
    exit: Option<ClearedCrossing>,
    terminal: Option<Terminal>,
    _reservation: ByteReservation,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Phase {
    Avoidance,
    DuckSettled,
    Sight,
    KnownSource,
    CoachSight,
    CoachNotified,
    Injury,
    Physical,
    System,
    Personal,
    Retire,
}

struct Terminal {
    shot: String,
    body: Option<String>,
    solid: Option<String>,
    body_life: Option<u64>,
    fitted: Option<FittedTerminal>,
    hit: bool,
    glanced: bool,
    seen: bool,
    saw_selected: bool,
    next_practice_witness: usize,
    practice_witnesses: Vec<String>,
    saw_point: bool,
    known_source: bool,
    phase: Phase,
    avoidance: Option<Avoidance>,
    sight: Option<SightBatch>,
    injury: Option<HealthChangeCursor>,
    before: Option<f64>,
    after: f64,
    loss: f64,
    raw_injury: f64,
    prevented_injury: f64,
    penetration_depth: Option<f64>,
    wear_entry: Option<(usize, Point, Point)>,
    expected: Option<String>,
    _storage: ByteReservation,
}

struct FittedTerminal {
    profile: String,
    hit: FittedContact,
    root: JointTransform,
    height: f64,
    clock: Option<CombatPoseClock>,
}

struct EarlyReaction {
    witness: PassageHit,
    avoidance: Avoidance,
}

/// The pre-slice root for a nearby fitted candidate. Settlement checks the
/// committed position and continuity, never the forecast's destination.
pub(super) struct FittedMotionStart {
    pub(super) handle: crate::state::EntityHandle,
    pub(super) point: Point,
    pub(super) revision: u64,
}

fn fit_clock(
    starts: &[FittedMotionStart],
    handle: crate::state::EntityHandle,
    fit: &ValidatedFit,
    body: &Entity,
    at: f64,
) -> Option<CombatPoseClock> {
    let index = starts
        .binary_search_by_key(&(handle.slot, handle.generation), |row| {
            (row.handle.slot, row.handle.generation)
        })
        .ok();
    if let Some(start) = index.and_then(|index| starts.get(index))
        && let Some(crate::state::Placement::World {
            position,
            motion_continuity_revision,
            ..
        }) = &body.placement
        && motion_continuity_revision.unwrap_or(0) == start.revision
    {
        return fit.clock_for_motion(body, at, *position != start.point);
    }
    fit.clock_for(body, at)
}

impl ProjectileSettle {
    pub(super) fn new(
        horizon: f64,
        seconds: f64,
        solids: Vec<Option<MovementRayHit>>,
        tracks: Option<PassageTracks>,
        fitted_motion_starts: Vec<FittedMotionStart>,
        approaches: Option<PassageHits>,
        reservation: ByteReservation,
    ) -> Self {
        let preexisting = solids.len();
        Self {
            horizon,
            seconds,
            ray_started_at: None,
            solids,
            preexisting,
            launched_solids: None,
            order: None,
            next: 0,
            started: false,
            tracks,
            fitted_motion_starts,
            scan: None,
            passages: None,
            next_passage: 0,
            approaches,
            next_approach: 0,
            early: None,
            expected_passage: None,
            exit: None,
            terminal: None,
            _reservation: reservation,
        }
    }

    pub(in crate::time) fn with_ray_start(mut self, at: f64) -> Self {
        self.ray_started_at = Some(at);
        self
    }

    pub(in crate::time) fn current(budget: &ByteBudget) -> Result<Self, ExecutionError> {
        Ok(Self::new(
            0.0,
            0.0,
            Vec::new(),
            None,
            Vec::new(),
            None,
            budget.reserve(size_of::<Self>())?,
        ))
    }

    pub(in super::super) fn question(&self) -> Option<&GeometryQueries> {
        self.launched_solids.as_ref().or_else(|| self.scan.as_ref().and_then(PassageScan::request))
            .or_else(|| self.exit.as_ref().and_then(ClearedCrossing::question))
            .or_else(|| self.early.as_ref().and_then(|reaction| reaction.avoidance.question()))
            .or_else(|| {
            let terminal = self.terminal.as_ref()?;
            terminal.avoidance.as_ref().and_then(Avoidance::question)
                .or_else(|| terminal.sight.as_ref().map(SightBatch::queries))
        })
    }

    pub(in super::super) fn take_passage_tracks(&mut self) -> Option<PassageTracks> {
        self.tracks.take()
    }

    pub(in super::super) fn passage_tracks_mut(&mut self) -> Option<&mut PassageTracks> {
        self.tracks.as_mut()
    }

    pub(in super::super) fn receive_passage_tracks(&mut self, tracks: PassageTracks) -> Result<(), ExecutionError> {
        if self.tracks.replace(tracks).is_some() || self.order.is_some() {
            return Err(ExecutionError::Invariant);
        }
        Ok(())
    }

    pub(in super::super) fn step(
        &mut self,
        core: &mut CoreMutation<'_>,
        mut binding: GeometryBinding,
        mut geometry: Option<GeometryAnswers>,
        mut event: Option<CompletedOccurrence>,
        budget: &ByteBudget,
    ) -> Result<ProjectileSettleStep, ExecutionError> {
        // Work at the endpoint may commit a new shot. It receives an actual
        // solid check at launch and no part of the preceding elapsed interval.
        if self.order.is_none() {
            let flights = &core.state.physical.projectiles.flights;
            if let Some(query) = self.launched_solids.take() {
                let answer = geometry.take().ok_or(ExecutionError::UnfinishedOccurrence)?;
                query.validate_answers(&answer).map_err(|_| ExecutionError::InvalidCheckpoint)?;
                let bytes = answer.movement_rays.heap_bytes().ok_or(ExecutionError::Capacity)?;
                self._reservation.resize(self._reservation.bytes().checked_add(bytes)
                    .ok_or(ExecutionError::Capacity)?)?;
                self.solids.try_reserve_exact(answer.movement_rays.len()).map_err(|_| ExecutionError::Capacity)?;
                self.solids.extend(answer.movement_rays);
            } else if flights.len() > self.solids.len() {
                let count = flights.len() - self.solids.len();
                self._reservation.resize(self._reservation.bytes().checked_add(
                    count.checked_mul(size_of::<crate::geometry::SightRay>())
                        .ok_or(ExecutionError::Capacity)?,
                ).ok_or(ExecutionError::Capacity)?)?;
                binding.serial = core.journal.next_provider_serial()?;
                let mut query = GeometryQueries::new(binding);
                query.movement_rays.try_reserve_exact(count).map_err(|_| ExecutionError::Capacity)?;
                for row in flights.values().skip(self.solids.len()) {
                    let position = row.flight.position;
                    query.movement_rays.push(crate::geometry::SightRay { from: position, to: position });
                }
                self.launched_solids = Some(query);
                return Ok(ProjectileSettleStep::Geometry);
            }
        }
        if let Some(tracks) = self.tracks.take() {
            self.scan = Some(tracks.prepare_actual(core, self.seconds, binding, budget)?);
        }
        if let Some(scan) = &mut self.scan {
            if scan.step(geometry.take(), binding, core.state.installed.time_epsilon,
                budget, &mut core.journal.meters)? {
                return Ok(ProjectileSettleStep::Geometry);
            }
            self.passages = self.scan.take().and_then(PassageScan::into_hits);
        }
        if self.order.is_none() {
            let flights = &core.state.physical.projectiles.flights;
            if flights.len() != self.solids.len() {
                return Err(ExecutionError::Invariant);
            }
            let bytes = flights.keys().try_fold(
                flights
                    .len()
                    .checked_mul(size_of::<(String, usize)>())
                    .ok_or(ExecutionError::Capacity)?,
                |bytes, id| bytes.checked_add(id.len()).ok_or(ExecutionError::Capacity),
            )?;
            self._reservation.resize(
                self._reservation
                    .bytes()
                    .checked_add(bytes)
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            let mut order: Vec<_> = flights
                .keys()
                .enumerate()
                .map(|(i, id)| (id.clone(), i))
                .collect();
            order.sort_unstable_by(|left, right| left.0.cmp(&right.0));
            self.order = Some(order);
        }
        if let Some(expected) = self.expected_passage.take() {
            if event.take().is_none_or(|receipt| receipt.event_id() != expected) {
                return Err(ExecutionError::UnfinishedOccurrence);
            }
        }
        loop {
            let Some((id, ordinal)) = self.order.as_ref().and_then(|order| order.get(self.next))
            else {
                if self.exit.is_none() {
                    self.exit = ClearedCrossing::next(core, budget)?;
                }
                if let Some(exit) = &mut self.exit {
                    match exit.step(core, binding, geometry.take(), budget)? {
                        CloseStep::Geometry => return Ok(ProjectileSettleStep::Geometry),
                        CloseStep::Event(staged) => {
                            self.exit = None;
                            self._reservation.resize(self._reservation.bytes().checked_add(staged.id.len())
                                .ok_or(ExecutionError::Capacity)?)?;
                            self.expected_passage = Some(staged.id.clone());
                            return Ok(ProjectileSettleStep::Event(staged));
                        }
                    }
                }
                if geometry.is_some() || event.is_some() {
                    return Err(ExecutionError::UnfinishedOccurrence);
                }
                return Ok(ProjectileSettleStep::Done);
            };
            if !self.started {
                let solid = self.solids.get(*ordinal).and_then(Option::as_ref);
                let (elapsed, horizon) = if *ordinal < self.preexisting {
                    (self.seconds, self.horizon)
                } else {
                    (0.0, 0.0)
                };
                self.terminal = self.advance_flight(core, id, solid, elapsed, horizon, budget)?;
                self.started = true;
                self.next_passage = 0;
                self.next_approach = 0;
            }
            if let Some(hits) = &self.passages {
                let hits = hits.for_flight(*ordinal);
                while let Some(&witness) = hits.get(self.next_passage) {
                    self.next_passage += 1;
                    if let Some(staged) = stage_passage(core, id, witness, budget)? {
                        self._reservation.resize(
                            self._reservation.bytes().checked_add(staged.id.len())
                                .ok_or(ExecutionError::Capacity)?,
                        )?;
                        self.expected_passage = Some(staged.id.clone());
                        return Ok(ProjectileSettleStep::Event(staged));
                    }
                }
            }
            if self.terminal.is_none() {
                if let Some(reaction) = &mut self.early {
                    let entity = core.state.physical.entities.resolve(reaction.witness.key.animal)
                        .ok_or(ExecutionError::Invariant)?;
                    let _name = budget.reserve(entity.id.len())?;
                    let target = entity.id.clone();
                    let answer = geometry.take().ok_or(ExecutionError::UnfinishedOccurrence)?;
                    let result = reaction.avoidance.step(core, &target, id, binding, answer, budget)?;
                    if matches!(result, AvoidanceStep::Geometry) {
                        return Ok(ProjectileSettleStep::Geometry);
                    }
                    let reaction = self.early.take().ok_or(ExecutionError::Invariant)?;
                    let _pose = budget.reserve(match &result {
                        AvoidanceStep::Duck(staged) => staged.id.len(),
                        _ => 0,
                    })?;
                    let pose = match &result {
                        AvoidanceStep::Duck(staged) => Some(staged.id.clone()),
                        _ => None,
                    };
                    if !matches!(result, AvoidanceStep::Contact) {
                        let now = core.state.physical.header.sim_time;
                        let until = reaction.witness.duck.ok_or(ExecutionError::Invariant)?.until;
                        core.physical().projectile_crossing(id, CrossingChange::Open(
                            crate::projectile::ProjectileCrossing {
                                body_id: target,
                                body_life: reaction.witness.key.life,
                                entered_at: now,
                                pose_occurrence_id: pose,
                                approach_until: Some(until),
                            },
                        ))?;
                    }
                    if let AvoidanceStep::Duck(staged) = result {
                        self._reservation.resize(self._reservation.bytes().checked_add(staged.id.len())
                            .ok_or(ExecutionError::Capacity)?)?;
                        self.expected_passage = Some(staged.id.clone());
                        return Ok(ProjectileSettleStep::Event(staged));
                    }
                }
                if let Some(hits) = &self.approaches {
                    let hits = hits.for_flight(*ordinal);
                    while let Some(&witness) = hits.get(self.next_approach) {
                        self.next_approach += 1;
                        let Some(duck) = witness.duck.filter(|_| witness.at <= self.seconds) else {
                            continue;
                        };
                        let physical = &core.state.physical;
                        let flight = &physical.projectiles.flights.get(id).ok_or(ExecutionError::Invariant)?.flight;
                        let now = physical.header.sim_time;
                        let epsilon = core.state.installed.spatial.epsilon;
                        let Some(body) = physical.entities.resolve(witness.key.animal).filter(|body| {
                            body.physical_life() == Some(witness.key.life)
                                && !early_duck::already_observed(flight, body)
                                && body.world_position().is_some_and(|foot| distance(foot, duck.foot) <= epsilon)
                        }) else {
                            continue;
                        };
                        if duck.until < now || distance(flight.position, witness.origin) > epsilon {
                            continue;
                        }
                        let _name = budget.reserve(body.id.len())?;
                        let target = body.id.clone();
                        let point = flight.position;
                        let Some(avoidance) = Avoidance::prepare(core, &target, point, true, binding, budget)? else {
                            continue;
                        };
                        self.early = Some(EarlyReaction { witness, avoidance });
                        return Ok(ProjectileSettleStep::Geometry);
                    }
                }
            }
            if let Some(terminal) = &mut self.terminal {
                if let Some(next) =
                    terminal.step(core, binding, geometry.take(), event.take(), budget)?
                {
                    return Ok(next);
                }
                if terminal.phase == Phase::DuckSettled {
                    let prior = self.terminal.take().ok_or(ExecutionError::Invariant)?;
                    // The projectile has already travelled to this boundary. Reuse
                    // its reached solid candidate and test the actual new bodies.
                    let starts = if *ordinal < self.preexisting {
                        self.fitted_motion_starts.as_slice()
                    } else {
                        &[]
                    };
                    self.terminal = Terminal::prepare_at(core, id, prior.solid.as_deref(), starts, budget)?;
                    continue;
                }
                self.terminal = None;
            }
            if geometry.is_some() || event.is_some() {
                return Err(ExecutionError::UnfinishedOccurrence);
            }
            self.started = false;
            self.next += 1;
        }
    }

    fn advance_flight(
        &self,
        core: &mut CoreMutation<'_>,
        id: &str,
        solid: Option<&MovementRayHit>,
        elapsed: f64,
        horizon: f64,
        budget: &ByteBudget,
    ) -> Result<Option<Terminal>, ExecutionError> {
        let state = &core.state.physical;
        let flight = &state
            .projectiles
            .flights
            .get(id)
            .ok_or(ExecutionError::Invariant)?
            .flight;
        let at = state.header.sim_time;
        let space_epsilon = core.state.installed.spatial.epsilon;
        let (point, travel) = flight.travel(elapsed);
        let (starts, ray_start) = if elapsed > 0.0 {
            (
                self.fitted_motion_starts.as_slice(),
                self.ray_started_at.ok_or(ExecutionError::Invariant)?,
            )
        } else {
            (&[][..], at)
        };
        let solid = solid.and_then(|hit| {
            // Compare on the world clock from the original ray, even if a
            // body or another event shortened the committed interval.
            let hit_at =
                ray_start + horizon.min(flight.remaining_range / flight.speed) * hit.fraction;
            (hit_at <= at)
                .then(|| hit.collider_ids.iter().min())
                .flatten()
        });
        let _solid_storage = budget.reserve(solid.map_or(0, String::len))?;
        let solid = solid.cloned();
        let after = flight.remaining_range - travel;
        let mut source_exited = true;
        if let Some((source, origin)) = state.entities.get(&flight.source_id)
            .filter(|source| initial_source(flight, source))
            .and_then(|source| Some((source, source.world_position()?)))
        {
            let extent = source.actual_extent();
            source_exited = moving_point_contact(point, point, origin, origin, extent).is_none();
            if source_exited {
                let installed = &core.state.installed;
                let manifest = &installed.manifest;
                let height = source.ordinary_body_profile().height;
                if let Some(fit) = active_fit(manifest, source).filter(|fit|
                    distance(origin, point) <= fit.reach() * (height / fit.reference_height()) + space_epsilon
                ) {
                    let root = JointTransform::heading(origin, source.spatial.heading);
                    let mut scratch = BodyFitScratch::default();
                    let handle = state.entities.handle(&source.id).ok_or(ExecutionError::Invariant)?;
                    let (prepared, frame) = scratch.sample(
                        fit, height, root, fit_clock(starts, handle, fit, source, at), budget,
                    )?;
                    source_exited = prepared.with_equipment(fit.fitted_equipment(core.state, source))
                        .first_contact_at(frame, [point, point], 0.0..=0.0, &mut core.journal.meters)?
                        .is_none();
                }
            }
        }
        core.physical().set_projectile_progress(
            id,
            crate::projectile::FlightPosition {
                position: point,
                advanced_at: at,
                remaining_range: after,
                source_exited,
            },
        )?;
        Terminal::prepare_at(core, id, solid.as_deref(), starts, budget)
    }
}

impl Terminal {
    fn prepare_at(
        core: &mut CoreMutation<'_>,
        id: &str,
        solid: Option<&str>,
        starts: &[FittedMotionStart],
        budget: &ByteBudget,
    ) -> Result<Option<Self>, ExecutionError> {
        let state = &core.state.physical;
        let flight = &state.projectiles.flights.get(id).ok_or(ExecutionError::Invariant)?.flight;
        let point = flight.position;
        let space_epsilon = core.state.installed.spatial.epsilon;
        let installed = &core.state.installed;
        let manifest = &installed.manifest;
        let mut body = None;
        let mut fitted = None;
        let mut scratch = BodyFitScratch::default();
        let mut failure = None;
        let mut tested = 0;
        state
            .bodies
            .any_body(point, manifest.maximum_fit_reach(state.bodies.maximum_extent()) + space_epsilon, |handle| {
                let Some(candidate) = state.entities.resolve(handle).filter(|entry| {
                    entry.actively_participates()
                        && (entry.actor.is_some() || entry.practice_target.is_some())
                }) else {
                    return false;
                };
                let Some(origin) = candidate.world_position() else {
                    return false;
                };
                let extent = candidate.actual_extent();
                let fit = active_fit(manifest, candidate);
                if launch_overlap(flight, candidate, origin, extent)
                    || fit.is_some() && initial_source(flight, candidate)
                {
                    return false;
                }
                if solid.is_some_and(|other| candidate.id.as_str() >= other)
                    || body.is_some_and(|prior: &Entity| candidate.id >= prior.id)
                {
                    return false;
                }
                if let Some(fit) = fit {
                    let height = candidate.ordinary_body_profile().height;
                    if distance(origin, point) > fit.reach() * (height / fit.reference_height()) + space_epsilon {
                        return false;
                    }
                    let root = JointTransform::heading(origin, candidate.spatial.heading);
                    let clock = fit_clock(starts, handle, fit, candidate, state.header.sim_time);
                    let hit = scratch.sample(fit, height, root, clock, budget)
                        .and_then(|(prepared, frame)| {
                            prepared.with_equipment(fit.fitted_equipment(core.state, candidate))
                                .first_contact_at(frame, [point, point], 0.0..=0.0, &mut core.journal.meters)
                        });
                    return match hit {
                        Ok(Some(hit)) => {
                            body = Some(candidate);
                            fitted = Some((&candidate.ordinary_body_profile().id, hit, root, height, clock));
                            false
                        }
                        Ok(None) => false,
                        Err(error) => {
                            failure = Some(error);
                            true
                        }
                    };
                }
                let low = Point {
                    y: origin.y - space_epsilon,
                    ..origin
                };
                let expanded = Extent {
                    radius: extent.radius + space_epsilon,
                    height: extent.height + space_epsilon * 2.0,
                };
                tested += 1;
                if moving_point_contact(point, point, low, low, expanded).is_some() {
                    body = Some(candidate);
                    fitted = None;
                }
                // Stable ties require the whole admitted local candidate set.
                false
            });
        if let Some(error) = failure {
            return Err(error);
        }
        core.journal.meters.charge(&[(WorkUnit::Tests, tested)])?;
        let terminal = if body.is_some() || solid.is_some() || flight.remaining_range <= space_epsilon {
            let _storage = budget.reserve(
                size_of::<Terminal>()
                    + 2 * id.len()
                    + body.map_or(0, |entry| entry.id.len())
                    + fitted.map_or(0, |(profile, ..)| profile.len())
                    + solid.map_or(0, |entry| entry.len()),
            )?;
            Some(Self {
                shot: id.into(),
                body: body.map(|entry| entry.id.clone()),
                solid: solid.map(str::to_owned),
                body_life: body.and_then(Entity::physical_life),
                fitted: fitted.map(|(profile, hit, root, height, clock)| FittedTerminal {
                    profile: profile.clone(), hit, root, height, clock,
                }),
                hit: false,
                glanced: false,
                seen: false,
                saw_selected: false,
                next_practice_witness: 0,
                practice_witnesses: Vec::new(),
                saw_point: false,
                known_source: false,
                phase: Phase::Avoidance,
                avoidance: None,
                sight: None,
                injury: None,
                before: None,
                after: 0.0,
                loss: 0.0,
                raw_injury: 0.0,
                prevented_injury: 0.0,
                penetration_depth: None,
                wear_entry: None,
                expected: None,
                _storage,
            })
        } else {
            None
        };
        Ok(terminal)
    }

    fn step(
        &mut self,
        core: &mut CoreMutation<'_>,
        mut binding: GeometryBinding,
        mut geometry: Option<GeometryAnswers>,
        mut event: Option<CompletedOccurrence>,
        budget: &ByteBudget,
    ) -> Result<Option<ProjectileSettleStep>, ExecutionError> {
        if let Some(expected) = self.expected.take() {
            if event
                .take()
                .is_none_or(|receipt| receipt.event_id() != expected)
            {
                return Err(ExecutionError::UnfinishedOccurrence);
            }
            if self.phase==Phase::CoachNotified{return Ok(None)}
            if self.phase == Phase::DuckSettled {
                let body = self.body.as_deref().ok_or(ExecutionError::Invariant)?;
                let _entry = budget.reserve(body.len() + expected.len())?;
                let entered_at = core.state.physical.header.sim_time;
                core.physical().projectile_crossing(&self.shot, CrossingChange::Open(
                    crate::projectile::ProjectileCrossing {
                        body_id: body.into(),
                        body_life: self.body_life.ok_or(ExecutionError::Invariant)?,
                        pose_occurrence_id: Some(expected),
                        approach_until: None,
                        entered_at,
                    },
                ))?;
            }
        }
        if self.phase == Phase::DuckSettled {
            return Ok(None);
        }
        if self.phase == Phase::Avoidance {
            if let Some(body) = &self.body {
                if let Some(avoidance) = &mut self.avoidance {
                    let answer = geometry.take().ok_or(ExecutionError::UnfinishedOccurrence)?;
                    match avoidance.step(core, body, &self.shot, binding, answer, budget)? {
                        AvoidanceStep::Geometry => return Ok(Some(ProjectileSettleStep::Geometry)),
                        AvoidanceStep::Contact => {}
                        AvoidanceStep::SeenWithoutDuck => return Err(ExecutionError::Invariant),
                        AvoidanceStep::Duck(staged) => {
                            self.avoidance = None;
                            self.phase = Phase::DuckSettled;
                            self._storage.resize(self._storage.bytes().checked_add(staged.id.len())
                                .ok_or(ExecutionError::Capacity)?)?;
                            self.expected = Some(staged.id.clone());
                            return Ok(Some(ProjectileSettleStep::Event(staged)));
                        }
                    }
                } else {
                    let point = core.state.physical.projectiles.flights.get(&self.shot)
                        .ok_or(ExecutionError::Invariant)?.flight.position;
                    self.avoidance = Avoidance::prepare(core, body, point, false, binding, budget)?;
                    if self.avoidance.is_some() {
                        return Ok(Some(ProjectileSettleStep::Geometry));
                    }
                }
            }
            self.avoidance = None;
            self.phase = Phase::Sight;
        }
        loop {
            let physical = &core.state.physical;
            let flight = &physical
                .projectiles
                .flights
                .get(&self.shot)
                .ok_or(ExecutionError::Invariant)?
                .flight;
            let source = physical.entities.get(&flight.source_id).filter(|entity| {
                entity.actively_participates()
                    && entity.physical_life() == Some(flight.source_life)
                    && entity.actor.as_ref().is_some_and(|actor| actor.alive)
            });
            let target = self
                .body
                .as_deref()
                .and_then(|id| physical.entities.get(id));
            let selected = flight
                .target_id
                .as_deref()
                .and_then(|id| physical.entities.get(id))
                .filter(|entity| {
                    entity.physical_life().unwrap_or(0) == flight.target_life.unwrap_or(0)
                })
                .map(|entity| entity.id.as_str());
            if self.phase == Phase::CoachSight {
                let aim = selected;
                let witness = flight.practice_watch.as_ref()
                    .and_then(|watch| watch.witnesses.get(self.next_practice_witness));
                let Some((witness, aim)) = witness.zip(aim) else {
                    self.phase = Phase::Injury;
                    continue;
                };
                if let Some(question) = self.sight.take() {
                    let view = question.finish(geometry.take().ok_or(ExecutionError::UnfinishedOccurrence)?)
                        .map_err(crate::native_controller::sensor_error)?;
                    if view.seen(aim) == Some(true) && view.point_seen() == Some(true) {
                        self._storage.resize(
                            self._storage.bytes() + witness.actor_id.len() + size_of::<String>(),
                        )?;
                        self.practice_witnesses.try_reserve_exact(1).map_err(|_| ExecutionError::Capacity)?;
                        self.practice_witnesses.push(witness.actor_id.clone());
                    }
                    self.next_practice_witness += 1;
                    continue;
                }
                core.journal.meters.charge(&[(crate::work::WorkUnit::Tests, 1)])?;
                let watch = flight.practice_watch.as_ref().ok_or(ExecutionError::Invariant)?;
                if source.is_none() || !physical.entities.get(&witness.actor_id).is_some_and(|body| {
                    body.actively_participates() && body.physical_life() == Some(witness.life)
                }) || core.state.experience.actor(&witness.actor_id).is_none_or(|history| {
                    history.privacy.revoked(&watch.release.event_id)
                }) {
                    self.next_practice_witness += 1;
                    continue;
                }
                binding.serial = core.journal.next_provider_serial()?;
                self.sight = Some(SightBatch::prepare_with_point(
                    physical, &core.state.installed, &witness.actor_id, &[aim], Some(flight.position), binding, budget,
                ).map_err(crate::native_controller::sensor_error)?);
                return Ok(Some(ProjectileSettleStep::Geometry));
            }
            if matches!(self.phase, Phase::Sight | Phase::KnownSource) {
                let reverse = self.phase == Phase::KnownSource;
                if let Some(sight) = self.sight.take() {
                    let geometry = geometry
                        .take()
                        .ok_or(ExecutionError::UnfinishedOccurrence)?;
                    let observed = sight
                        .finish(geometry)
                        .map_err(crate::native_controller::sensor_error)?;
                    if reverse {
                        self.known_source = observed.seen(&flight.source_id) == Some(true);
                    } else {
                        self.seen = self
                            .body
                            .as_deref()
                            .is_some_and(|id| observed.seen(id) == Some(true));
                        self.saw_selected =
                            selected.is_some_and(|id| observed.seen(id) == Some(true));
                        self.saw_point = observed.point_seen() == Some(true);
                    }
                } else if let Some(source) = source {
                    let mut ids = [""; 2];
                    let (observer, count, point) = if reverse {
                        if let Some(target) =
                            target.filter(|target| target.actor.is_some() && target.id != source.id)
                        {
                            ids[0] = &source.id;
                            (Some(target), 1, None)
                        } else {
                            (None, 0, None)
                        }
                    } else {
                        let mut count = 0;
                        if let Some(body) = self.body.as_deref() {
                            ids[count] = body;
                            count += 1;
                        }
                        if let Some(selected) =
                            selected.filter(|id| self.body.as_deref() != Some(*id))
                        {
                            ids[count] = selected;
                            count += 1;
                        }
                        (Some(source), count, Some(flight.position))
                    };
                    if let Some(observer) = observer {
                        binding.serial = core.journal.next_provider_serial()?;
                        self.sight = Some(
                            SightBatch::prepare_with_point(
                                physical,
                                &core.state.installed,
                                &observer.id,
                                &ids[..count],
                                point,
                                binding,
                                budget,
                            )
                            .map_err(crate::native_controller::sensor_error)?,
                        );
                        return Ok(Some(ProjectileSettleStep::Geometry));
                    }
                }
                self.phase = if reverse {
                    Phase::CoachSight
                } else {
                    Phase::KnownSource
                };
                continue;
            }
            if geometry.is_some() {
                return Err(ExecutionError::UnfinishedOccurrence);
            }
            if self.phase == Phase::Injury {
                if let Some(injury) = &mut self.injury {
                    let mut answer = event.take().map(BodyAnswer::Occurrence);
                    loop {
                        match injury.step(core, answer.take())? {
                            BodyStep::Occurrence(staged) => {
                                return Ok(Some(ProjectileSettleStep::Event(staged)));
                            }
                            BodyStep::Personal(pending) => {
                                let prepared = crate::experience::prepare_activity_result(
                                    core, pending, budget,
                                )
                                .map_err(|_| ExecutionError::UnfinishedOccurrence)?;
                                let schema = core.state.installed.schema.clone();
                                let acquired = crate::experience::acquire_activity_result(
                                    core, prepared, &schema,
                                )
                                .map_err(|_| ExecutionError::UnfinishedOccurrence)?;
                                answer = Some(BodyAnswer::Personal(acquired));
                            }
                            BodyStep::Complete => break,
                        }
                    }
                    let current = self
                        .body
                        .as_deref()
                        .and_then(|id| core.state.physical.entities.get(id))
                        .and_then(|entry| entry.actor.as_ref())
                        .map_or(0.0, |actor| actor.health);
                    self.loss = (self.before.ok_or(ExecutionError::Invariant)? - current).max(0.0);
                    self.after = current;
                    self.injury = None;
                    self.phase = Phase::Physical;
                    continue;
                }
                if event.is_some() {
                    return Err(ExecutionError::UnfinishedOccurrence);
                }
                let body = target
                    .and_then(|entry| entry.actor.as_ref().zip(Some(entry)))
                    .filter(|(actor, _)| actor.alive);
                if let Some((body, entry)) = body.filter(|_| {
                    flight.contact_policy.response == ProjectileContact::InjureVulnerableBody
                }) {
                    let before = body.health;
                    let resistance = body
                        .body
                        .as_ref()
                        .ok_or(ExecutionError::MissingBody)?
                        .susceptibility
                        .injury;
                    let policy = core
                        .state
                        .installed
                        .body_policy
                        .as_ref()
                        .map(|body| body.value());
                    let impact_effect = flight.injury * flight.injury_factor();
                    let injury = impact_effect * resistance
                        * scar_factor(policy, entry, ScarEffect::IncomingInjury);
                    let final_blow = flight.can_finish(entry);
                    if crate::contact::review::protects_downed_from_harm(
                        &core.state.installed, entry, final_blow,
                    ) {
                        self.raw_injury = injury;
                        self.prevented_injury = injury;
                        self.before = Some(before);
                        self.after = before;
                        self.phase = Phase::Physical;
                        continue;
                    }
                    let storage = budget.reserve(entry.id.len() + self.shot.len())?;
                    let id = entry.id.clone();
                    let travel = flight.direction;
                    let direction = Point { x: -travel.x, y: -travel.y, z: -travel.z };
                    let installed = core.state.installed.clone();
                    let mut incoming = injury;
                    let anatomy = if let Some(fitted) = &self.fitted {
                        let fit = installed.manifest.fit_for(&fitted.profile)
                            .ok_or(ExecutionError::Invariant)?;
                        let outer = fit.shapes().get(fitted.hit.surface)
                            .ok_or(ExecutionError::Invariant)?;
                        if outer.guard {
                            let stopped = crate::contact::guard::apply_fitted_contact(
                                core, &id, direction, fitted.hit.geometry.normal, injury,
                            )?;
                            self.raw_injury = injury;
                            if let Some(defense) = stopped {
                                self.prevented_injury = defense.prevented;
                                self.glanced = defense.glanced;
                            }
                            self.before = Some(before);
                            self.after = before;
                            self.phase = Phase::Physical;
                            drop(storage);
                            continue;
                        }
                        let worn_hit = fit.is_worn_surface(fitted.hit.surface);
                        let ammunition = installed.retained.items.get(&flight.ammunition.id)
                            .filter(|definition| definition.pin == flight.ammunition)
                            .and_then(|definition| definition.ammunition.as_ref())
                            .ok_or(ExecutionError::Invariant)?;
                        let rules = crate::contact::regional::policy(
                            installed.body_policy.as_ref().map(|rule| rule.value()),
                        );
                        let mut tissue = fitted.hit;
                        let mut penetration = None;
                        if worn_hit || ammunition.penetration_per_harm.zip(rules).is_some() {
                            let length = flight.remaining_range.min(2.0 * fit.reach() *
                                (fitted.height / fit.reference_height()));
                            let mut scratch = BodyFitScratch::default();
                            let (pose, frame) = scratch.sample(fit, fitted.height, fitted.root, fitted.clock, budget)?;
                            let effect = ammunition.penetration_per_harm.map_or(0.0, |factor| impact_effect * factor);
                            let mut traversed_wear = 0.0;
                            let residual = if worn_hit {
                                use crate::contact::material::{self, WearContact};
                                let selected = material::active_wear(core.state, entry)
                                    .ok_or(ExecutionError::Invariant)?;
                                match material::worn_contact(
                                    selected.material, &pose, frame, fitted.hit, travel,
                                    length, effect, &mut core.journal.meters,
                                )? {
                                    WearContact::Stopped { glanced } => {
                                        self.raw_injury = injury;
                                        self.prevented_injury = injury;
                                        self.glanced = glanced;
                                        self.before = Some(before);
                                        self.after = before;
                                        self.phase = Phase::Physical;
                                        drop(storage);
                                        continue;
                                    }
                                    WearContact::Tissue { entry, travelled, effect: remaining } => {
                                        tissue = entry;
                                        self.wear_entry = Some((tissue.surface, tissue.geometry.point, tissue.local_point));
                                        traversed_wear = travelled;
                                        incoming *= remaining / effect;
                                        remaining
                                    }
                                }
                            } else {
                                effect
                            };
                            if let Some(rules) = rules.filter(|_| ammunition.penetration_per_harm.is_some()) {
                                let depth = crate::contact::material::penetration_depth(
                                    &pose, frame, tissue, travel,
                                    length - traversed_wear,
                                    residual, rules, budget, &mut core.journal.meters,
                                )?;
                                self.penetration_depth = Some(depth);
                                penetration = Some(crate::contact::regional::Penetration {
                                    depth, entry_diameter: 2.0 * tissue.frame.radius,
                                });
                            }
                        }
                        let tissue_surface = fit.shapes().get(tissue.surface)
                            .ok_or(ExecutionError::Invariant)?;
                        Some((&tissue_surface.region, tissue.local_point, penetration))
                    } else {
                        None
                    };
                    let defense = if anatomy.is_none() {
                        crate::contact::guard::apply_contact(core, &id, direction, incoming)?
                    } else {
                        crate::contact::guard::Defense { prevented: 0.0, injury: incoming }
                    };
                    let delivered = if let Some((region, point, penetration)) = anatomy {
                        crate::contact::regional::resolve(
                            core, &id, &self.shot,
                            crate::contact::regional::RegionalImpact {
                                region,
                                point,
                                harm: defense.injury,
                                form: if penetration.is_some() {
                                    crate::contact::regional::ImpactForm::Penetrating
                                } else {
                                    crate::contact::regional::ImpactForm::Blunt
                                },
                                penetration,
                            },
                            budget,
                        )?
                    } else {
                        defense.injury
                    };
                    self.raw_injury = injury;
                    self.prevented_injury = (injury - delivered).max(0.0);
                    self.before = Some(before);
                    self.after = before;
                    self.hit = delivered > 0.0;
                    if self.hit {
                        self.injury = Some(HealthChangeCursor::combat(
                            core, &id, delivered, &self.shot, final_blow, budget,
                        )?);
                    } else {
                        self.phase = Phase::Physical;
                    }
                    drop(storage);
                    continue;
                }
                self.hit = flight.practice
                    && target.is_some_and(|entry| {
                        entry.practice_target.is_some()
                            && flight.target_id.as_deref() == Some(entry.id.as_str())
                    });
                self.phase = Phase::Physical;
                continue;
            }
            if event.is_some() {
                return Err(ExecutionError::UnfinishedOccurrence);
            }
            let installed = core.state.installed.clone();
            let occurrence = installed.occurrence_rules.value();
            let words = occurrence
                .ranged
                .as_ref()
                .ok_or(ExecutionError::Invariant)?;
            let pos = flight.position;
            let direction = flight.direction;
            let result = if self.hit {
                "hit"
            } else if self.glanced {
                "glanced"
            } else if self.body.is_some() || self.solid.is_some() {
                "stopped"
            } else {
                "missed"
            };
            let fitted = if let (Phase::System, Some(fitted)) = (self.phase, &self.fitted) {
                let fit = installed.manifest.fit_for(&fitted.profile)
                    .ok_or(ExecutionError::Invariant)?;
                let surface = fit.shapes().get(fitted.hit.surface)
                    .ok_or(ExecutionError::Invariant)?;
                let digest = installed.manifest.fit_digest(&fitted.profile)
                    .ok_or(ExecutionError::Invariant)?;
                Some((fit, surface, digest, fitted.hit))
            } else {
                None
            };
            let _work = budget.reserve(
                4096 + 6
                    * (self.shot.len()
                        + flight.action_id.len()
                        + flight.source_id.len()
                        + self.body.as_ref().map_or(0, String::len)
                        + self.solid.as_ref().map_or(0, String::len)
                        + fitted.map_or(0, |(_, surface, digest, _)| surface.key.len() + surface.region.len() + digest.len())),
            )?;
            let data = |fields: &[(&str, EventScalar)]| -> IndexMap<String, EventScalar> {
                fields
                    .iter()
                    .map(|(key, value)| ((*key).into(), value.clone()))
                    .collect()
            };
            let number = EventScalar::Number;
            let string = |value: &str| EventScalar::Text(value.into());
            let mut fields = data(&[("projectileId", string(&self.shot))]);
            let staged = match self.phase {
                Phase::Physical => {
                    self.phase = Phase::System;
                    let Some(body) = self.body.as_deref() else {
                        continue;
                    };
                    fields.extend(data(&[
                        (
                            "contactLife",
                            number(self.body_life.map_or(-1.0, |n| n as f64)),
                        ),
                        ("incomingX", number(-direction.x)),
                        ("incomingY", number(-direction.y)),
                        ("incomingZ", number(-direction.z)),
                        ("contactInjury", EventScalar::Boolean(true)),
                        ("damage", number(self.loss)),
                        ("semanticTrigger", EventScalar::Boolean(true)),
                    ]));
                    if let Some(before) = self.before {
                        // The occurrence owner filters these exact values to the
                        // struck actor. An observed strike need not expose health.
                        fields.extend(
                            [
                                ("rawInjury", self.raw_injury),
                                ("preventedInjury", self.prevented_injury),
                                ("healthBefore", before),
                                ("healthAfter", self.after),
                            ]
                            .into_iter()
                            .map(|(key, value)| (key.into(), number(value))),
                        );
                        if let Some(combat) = installed
                            .body_policy
                            .as_ref()
                            .and_then(|body| body.value().combat.as_ref())
                        {
                            fields.insert(
                                "importance".into(),
                                number(combat.impact_attention.importance),
                            );
                            fields
                                .insert("urgency".into(), number(combat.impact_attention.urgency));
                        }
                    }
                    let clause = if self.hit {
                        &words.contact_hit
                    } else if self.glanced {
                        &words.contact_glanced
                    } else {
                        &words.contact_stopped
                    };
                    let mut narration = subject(body, clause);
                    if self.known_source {
                        fields.insert("contactSourceId".into(), string(&flight.source_id));
                        fields.insert(
                            "contactSourceLife".into(),
                            number(flight.source_life as f64),
                        );
                        narration
                            .parts
                            .push(NarrationPart::Literal(words.contact_source.clone()));
                        narration.parts.push(NarrationPart::Participant {
                            entity_id: flight.source_id.clone(),
                            role: PersonRole::Object,
                            article: None,
                        });
                        narration.parts.push(NarrationPart::Literal(".".into()));
                    }
                    EventEmissionIntent {
                        event_type: occurrence.projectile_contact_event.clone(),
                        text: EmissionText::Narration(narration),
                        audience: AudienceSelection::Physical,
                        source_id: Some(body.into()),
                        target_id: Some(body.into()),
                        data: Some(fields),
                        scope: EventScope::External,
                        origin: Some(pos),
                        exposure: None,
                    }
                }
                Phase::System => {
                    self.phase = Phase::Personal;
                    fields.extend(data(&[
                        ("actionId", string(&flight.action_id)),
                        ("sourceLife", number(flight.source_life as f64)),
                        ("sourceId", string(&flight.source_id)),
                        ("sourceController", string(flight.source_controller.as_str())),
                        ("result", string(result)),
                        ("damage", number(self.loss)),
                        ("rawInjury", number(self.raw_injury)),
                        ("preventedInjury", number(self.prevented_injury)),
                        ("incomingX", number(-direction.x)),
                        ("incomingY", number(-direction.y)),
                        ("incomingZ", number(-direction.z)),
                        ("positionX", number(pos.x)),
                        ("positionY", number(pos.y)),
                        ("positionZ", number(pos.z)),
                        (
                            "targetLife",
                            number(flight.target_life.map_or(-1.0, |n| n as f64)),
                        ),
                        ("importance", number(8.0)),
                    ]));
                    if let Some(id) = flight.target_id.as_deref() {
                        fields.insert("intendedTargetId".into(), string(id));
                    }
                    if let Some(id) = self.body.as_deref().or(self.solid.as_deref()) {
                        fields.insert("interceptionId".into(), string(id));
                    }
                    if let Some(life) = self.body_life {
                        fields.insert("contactLife".into(), number(life as f64));
                    }
                    if let Some((fit, surface, digest, hit)) = fitted {
                        let local = hit.local_point;
                        let contact = hit.geometry;
                        fields.extend(data(&[
                            ("combatFit", string(digest)),
                            ("contactSurface", string(&surface.key)),
                            ("contactRegion", string(&surface.region)),
                            ("contactX", number(contact.point.x)),
                            ("contactY", number(contact.point.y)),
                            ("contactZ", number(contact.point.z)),
                            ("contactLocalX", number(local.x)),
                            ("contactLocalY", number(local.y)),
                            ("contactLocalZ", number(local.z)),
                            ("contactNormalX", number(contact.normal.x)),
                            ("contactNormalY", number(contact.normal.y)),
                            ("contactNormalZ", number(contact.normal.z)),
                        ]));
                        if let Some(depth) = self.penetration_depth {
                            fields.insert("penetrationDepth".into(), number(depth));
                        }
                        if fit.is_worn_surface(hit.surface) {
                            fields.insert("wearableContact".into(), EventScalar::Boolean(true));
                            if let Some((region_index, point, local)) = self.wear_entry {
                                let body_surface = fit.shapes().get(region_index).ok_or(ExecutionError::Invariant)?;
                                fields.extend(data(&[
                                    ("bodyEntrySurface", string(&body_surface.key)),
                                    ("bodyEntryRegion", string(&body_surface.region)),
                                    ("bodyEntryX", number(point.x)),
                                    ("bodyEntryY", number(point.y)),
                                    ("bodyEntryZ", number(point.z)),
                                    ("bodyEntryLocalX", number(local.x)),
                                    ("bodyEntryLocalY", number(local.y)),
                                    ("bodyEntryLocalZ", number(local.z)),
                                ]));
                            }
                        }
                    }
                    if let Some(before) = self.before {
                        fields.insert("healthBefore".into(), number(before));
                        fields.insert("healthAfter".into(), number(self.after));
                    }
                    EventEmissionIntent {
                        event_type: words.projectile_ended.clone(),
                        text: EmissionText::Literal(words.terminated.clone()),
                        audience: AudienceSelection::Explicit(Vec::new()),
                        source_id: source.map(|source| source.id.clone()),
                        target_id: flight.target_id.clone(),
                        data: Some(fields),
                        scope: EventScope::System,
                        origin: Some(pos),
                        exposure: None,
                    }
                }
                Phase::Personal => {
                    self.phase = Phase::Retire;
                    let Some(source) = source else {
                        continue;
                    };
                    let mut narration;
                    let target_id = self
                        .body
                        .as_deref()
                        .filter(|_| self.seen)
                        .or(selected.filter(|_| self.saw_selected && self.saw_point));
                    fields.insert("actionId".into(), string(&flight.action_id));
                    fields.insert("semanticTrigger".into(), EventScalar::Boolean(true));
                    fields.insert(
                        "result".into(),
                        string(if self.seen {
                            result
                        } else if self.saw_point {
                            if self.body.is_some() || self.solid.is_some() {
                                "stopped"
                            } else {
                                "missed"
                            }
                        } else {
                            "unobserved"
                        }),
                    );
                    if let Some(body) = target_id {
                        let clause = if self.hit && self.seen {
                            &words.observed_hit
                        } else {
                            &words.observed_no_injury
                        };
                        narration = subject(&source.id, clause);
                        narration.parts.push(NarrationPart::Participant {
                            entity_id: body.into(),
                            role: PersonRole::Object,
                            article: None,
                        });
                        narration.parts.push(NarrationPart::Literal(".".into()));
                        if self.seen {
                            fields.insert("damage".into(), number(self.loss));
                            fields.insert("targetReference".into(), EventScalar::Boolean(true));
                        }
                    } else {
                        let clause = if self.saw_point {
                            if self.body.is_some() || self.solid.is_some() {
                                &words.observed_cover
                            } else {
                                &words.observed_range_end
                            }
                        } else {
                            &words.stopped
                        };
                        narration = subject(&source.id, clause);
                    }
                    EventEmissionIntent {
                        event_type: words.shot_ended.clone(),
                        text: EmissionText::Narration(narration),
                        audience: AudienceSelection::Explicit(vec![source.id.clone()]),
                        source_id: Some(source.id.clone()),
                        target_id: target_id.map(str::to_owned),
                        data: Some(fields),
                        scope: EventScope::Private,
                        origin: Some(pos),
                        exposure: None,
                    }
                }
                Phase::Retire => {
                    if selected.is_some()
                        && (self.seen || self.saw_point && self.saw_selected)
                        && source.is_some()
                    {
                        let hit = self.seen
                            && self.hit
                            && self.body == flight.target_id
                            && self.body_life.unwrap_or(0) == flight.target_life.unwrap_or(0);
                        core.journal
                            .activity
                            .observe_practice_contact(
                                &mut core.state.activity,
                                &flight.source_id,
                                &flight.action_id,
                                hit,
                                || {
                                    (hit
                                        && !flight.practice
                                        && target.is_some_and(|body| {
                                            crate::status::shows_body_health(
                                                body,
                                                &installed.attributes,
                                            )
                                        }))
                                    .then_some(self.loss)
                                },
                            )
                            .map_err(ExecutionError::Activity)?;
                    }
                    let observation = if let Some(watch) = flight.practice_watch.as_ref()
                        && !self.practice_witnesses.is_empty()
                    {
                        let profile = installed.attributes.get(&watch.attribute.id)
                            .filter(|entry| entry.pin() == &watch.attribute)
                            .and_then(|entry| entry.value().coaching())
                            .ok_or(ExecutionError::Invariant)?;
                        Some(EventEmissionIntent {
                            event_type: "coaching-observed".into(),
                            text: EmissionText::Literal(profile.presentation.observed_event.as_str().into()),
                            audience: AudienceSelection::Explicit(std::mem::take(&mut self.practice_witnesses)),
                            source_id: Some(flight.source_id.clone()),
                            target_id: None,
                            scope: EventScope::Private,
                            origin: Some(pos),
                            exposure: None,
                            data: Some(data(&[
                                ("observedShotEventId", string(&watch.release.event_id)),
                                ("observedShotOccurrenceId", string(&watch.release.occurrence_id)),
                                ("practiceAttributeId", string(&watch.attribute.id)),
                                ("practiceLearnerId", string(&flight.source_id)),
                                ("practiceLearnerLife", number(flight.source_life as f64)),
                                ("practiceResult", string(result)),
                            ])),
                        })
                    } else { None };
                    core.physical().retire_projectile(&self.shot)?;
                    if let Some(observation) = observation {
                        self.phase = Phase::CoachNotified;
                        observation
                    } else {
                        return Ok(None);
                    }
                }
                _ => return Err(ExecutionError::Invariant),
            };
            let staged = core.stage_event(staged)?;
            self._storage.resize(
                self._storage
                    .bytes()
                    .checked_add(staged.id.len())
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            self.expected = Some(staged.id.clone());
            return Ok(Some(ProjectileSettleStep::Event(staged)));
        }
    }
}

fn stage_passage(
    core: &mut CoreMutation<'_>,
    id: &str,
    witness: PassageHit,
    budget: &ByteBudget,
) -> Result<Option<StagedOccurrence>, ExecutionError> {
    let Some(animal) = core.state.physical.entities.resolve(witness.key.animal).filter(|animal| {
        animal.actively_participates()
            && animal.physical_life() == Some(witness.key.life)
            && animal.actor.as_ref().is_some_and(|actor| actor.alive && actor.controller == "native")
    }) else {
        return Ok(None);
    };
    if core.state.installed.capabilities.capability_blocked(Some(animal), "perception")? {
        return Ok(None);
    }
    let life = animal.physical_life().ok_or(ExecutionError::Invariant)?;
    let native = animal.animal.as_ref().ok_or(ExecutionError::Invariant)?;
    let row = core.state.physical.projectiles.flights.get(id).ok_or(ExecutionError::Invariant)?;
    let direction = row.flight.direction;
    let installed = &core.state.installed;
    let words = &crate::native_controller::selected_profile(installed, native)?.presentation.projectile_passage;
    let event_type = &installed.occurrence_rules.value().projectile_passage_event;
    let bytes = animal.id.len().checked_mul(5).and_then(|bytes| {
        words.len().checked_mul(4)?.checked_add(bytes)?.checked_add(id.len())
                ?.checked_add(event_type.len())?.checked_add(1024)
    }).ok_or(ExecutionError::Capacity)?;
    let _stage = budget.reserve(bytes)?;
    let receiver = animal.id.clone();
    let narration = subject(&receiver, &JsText::from(words.as_str()));
    let event_type = event_type.clone();
    if !core.physical().record_projectile_passage(id, &receiver, life)? {
        return Ok(None);
    }
    // Only this exact animal saw the projectile. The shot's source is
    // deliberately absent from the event and the resulting danger region.
    core.stage_event(EventEmissionIntent {
        event_type,
        text: EmissionText::Narration(narration),
        audience: AudienceSelection::Explicit(vec![receiver.clone()]),
        source_id: Some(receiver.clone()),
        target_id: Some(receiver),
        data: Some([
            ("projectileId".into(), EventScalar::Text(id.into())),
            ("incomingX".into(), EventScalar::Number(-direction.x)),
            ("incomingY".into(), EventScalar::Number(-direction.y)),
            ("incomingZ".into(), EventScalar::Number(-direction.z)),
        ].into_iter().collect()),
        scope: EventScope::External,
        origin: Some(witness.origin),
        exposure: None,
    }).map(Some)
}

pub(super) fn subject(id: &str, clause: &JsText) -> Narration {
    Narration {
        parts: vec![
            NarrationPart::Participant {
                entity_id: id.into(),
                role: PersonRole::Subject,
                article: None,
            },
            NarrationPart::Literal(JsText::concat(&[&" ".into(), clause])),
        ],
    }
}
