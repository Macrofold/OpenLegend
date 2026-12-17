//! Prepare one interval from an unchanged physical cut. Body sweeps against
//! potentially moving neighbours use relative displacement at matching times.
//! Accepted prefix and stationary tail are shared with prediction and commit.
use super::passage::{self, PassageDecisions};
use crate::execution::{CoreMutation, ExecutionError};
use crate::geometry::{
    BodySweepGroup, BodySweepMode, GeometryAnswers, GeometryBinding, GeometryQueries,
};
use crate::host::retained_size::map_storage;
use crate::host::{ByteBudget, ByteReservation};
use crate::movement::{self, MotionForecast, MotionOperation, MotionStep, PreparedGroundMotion};
use crate::spatial::distance;
use crate::state::{Entity, EntityHandle, Point};
use crate::time::input::{PreparedSteering, can_steer};
use crate::work::WorkUnit;
use indexmap::{IndexMap, IndexSet};
use std::{mem::size_of, sync::Arc};

struct Body {
    handle: EntityHandle,
    start: Point,
    reach: f64,
    speed: f64,
    distance: f64,
    manual: bool,
    life: u64,
    action_id: Option<String>,
    forecast_requested: bool,
    since: Option<f64>,
    neighbours: Vec<usize>,
    occupied: Option<movement::OccupiedShape>,
    motion: Option<Box<PreparedGroundMotion>>,
    cut: f64,
    conflict: bool,
    conflict_at: f64,
    settled: bool,
}

#[derive(Clone, Copy)]
enum Search {
    Preferred,
    Prefix,
    Tail,
    Done,
}

/// A pair test advances over the union of timed corners. The two queries on
/// each span use the actual travel shape against the other's occupied shape.
struct Pair {
    i: usize,
    j: usize,
    a_until: f64,
    b_until: f64,
    at: f64,
    end: f64,
    result: Option<f64>,
    end_probes: usize,
    crossing_checked: bool,
    crossing_hold: Option<(usize, f64)>,
}

pub(in crate::time) struct GroundPlan {
    bodies: IndexMap<EntityHandle, Body>,
    moving: Arc<IndexSet<EntityHandle>>,
    passage: PassageDecisions,
    next: usize,
    current: Option<MotionOperation>,
    pairs: Vec<(usize, usize)>,
    order: Vec<usize>,
    search: Search,
    unmarked_checked: bool,
    unmarked: Vec<(usize, usize)>,
    row: usize,
    neighbour: usize,
    pair: Option<Pair>,
    query: Option<(GeometryQueries, ByteReservation)>,
    seconds: f64,
    binding: GeometryBinding,
    _storage: ByteReservation,
}

mod contact;
mod intersection;
mod sources;

impl GroundPlan {
    pub(super) fn moving(&self, handle: EntityHandle) -> bool {
        self.moving.contains(&handle)
    }
    pub(in crate::time) fn request_forecast(&mut self, h: EntityHandle) {
        if let Some(b) = self.bodies.get_mut(&h) {
            b.forecast_requested = true
        }
    }
    pub(in crate::time) fn travel_budget(&self, h: EntityHandle) -> f64 {
        self.bodies.get(&h).map_or(0., |b| b.distance)
    }
    pub(in crate::time) fn seconds(&self) -> f64 {
        self.seconds
    }
    pub(in crate::time) fn question(&self) -> Option<&GeometryQueries> {
        self.passage
            .queries()
            .or_else(|| self.current.as_ref().and_then(MotionOperation::queries))
            .or_else(|| self.query.as_ref().map(|(q, _)| q))
    }
    pub(in crate::time) fn lend_forecast(
        &mut self,
        h: EntityHandle,
    ) -> Result<Option<MotionForecast>, ExecutionError> {
        match self.bodies.get_mut(&h).and_then(|b| b.motion.as_mut()) {
            Some(m) => m.take_forecast(),
            None => Ok(None),
        }
    }
    pub(in crate::time) fn return_forecast(
        &mut self,
        h: EntityHandle,
        forecast: MotionForecast,
    ) -> Result<(), ExecutionError> {
        self.bodies
            .get_mut(&h)
            .and_then(|b| b.motion.as_mut())
            .ok_or(ExecutionError::Invariant)?
            .return_forecast(forecast);
        Ok(())
    }
    pub(in crate::time) fn admits(&self, h: EntityHandle, entity: &Entity) -> bool {
        self.bodies.get(&h).is_some_and(|b| {
            entity.physical_life() == Some(b.life)
                && entity.world_position() == Some(b.start)
                && b.action_id.as_deref()
                    == entity
                        .actor
                        .as_ref()
                        .and_then(|a| a.action.as_ref())
                        .map(|a| a.id.as_str())
        })
    }
    pub(in crate::time) fn passage_wait(
        &self,
        h: EntityHandle,
    ) -> Option<&crate::state::GroundWait> {
        self.passage.decision(h)?.wait.as_ref()
    }
    pub(in crate::time) fn take(&mut self, h: EntityHandle) -> Option<PreparedGroundMotion> {
        self.bodies.get_mut(&h)?.motion.take().map(|m| *m)
    }
    pub(in crate::time) fn apply_passages(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<(), ExecutionError> {
        for (handle, id, wait) in self.passage.take_updates() {
            core.physical().set_ground_wait(handle, &id, wait)?;
        }
        Ok(())
    }

    pub(in crate::time) fn step(
        &mut self,
        core: &mut CoreMutation<'_>,
        steering: &PreparedSteering,
        mut answer: Option<GeometryAnswers>,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        let passage = &mut self.passage;
        if passage.queries().is_some() {
            let Some(reply) = answer.take() else {
                return Ok(false);
            };
            passage.finish_geometry(core.state, reply)?;
            if passage.queries().is_some() {
                return Ok(false);
            }
        }
        while self.next < self.bodies.len() {
            if self.current.is_none() {
                let body = &self.bodies[self.next];
                let entity = core
                    .state
                    .physical
                    .entities
                    .resolve(body.handle)
                    .ok_or(ExecutionError::MissingEntity)?;
                let decision = passage.decision(body.handle);
                if !body.forecast_requested
                    && body.neighbours.is_empty()
                    && decision.is_none()
                    && entity
                        .actor
                        .as_ref()
                        .and_then(|a| a.action.as_ref())
                        .is_none_or(|a| a.ground_wait.as_ref().is_none_or(|w| w.courtesy.is_none()))
                {
                    // No possible moving pair, route constraint or projectile
                    // consumer. The normal cursor checks resting bodies once.
                    self.next += 1;
                    continue;
                }
                let action = entity.actor.as_ref().and_then(|a| a.action.as_ref());
                let (path, id) = if body.manual {
                    (&steering.routes[&body.handle].path[..], None)
                } else {
                    let action = action.ok_or(ExecutionError::MissingActor)?;
                    (
                        decision.map_or_else(
                            || action.ground_motion_path(),
                            |d| d.path.as_deref().unwrap_or(&action.path),
                        ),
                        Some(action.id.as_str()),
                    )
                };
                let courtesy = !body.manual
                    && decision.map_or_else(
                        || {
                            action.is_some_and(|a| {
                                a.ground_wait.as_ref().is_some_and(|w| w.courtesy.is_some())
                            })
                        },
                        |d| d.path.is_some(),
                    );
                let distance = if decision.is_some_and(|d| d.hold) {
                    0.
                } else {
                    decision
                        .and_then(|d| d.max_distance)
                        .unwrap_or(body.distance)
                        .min(body.distance)
                };
                self.binding.serial = core.journal.next_provider_serial()?;
                let mut motion = MotionOperation::prepare_ground(
                    core,
                    entity,
                    path,
                    id,
                    distance,
                    self.seconds,
                    body.speed,
                    courtesy,
                    !body.neighbours.is_empty(),
                    self.moving.clone(),
                    self.binding,
                    budget,
                )?;
                if decision.is_some_and(|d| d.static_obstruction) {
                    motion.stop_at_proved_static_obstruction()?;
                }
                self.current = Some(motion);
            }
            let current = self.current.as_mut().ok_or(ExecutionError::Invariant)?;
            match current.step(core, answer.take())? {
                MotionStep::Geometry(_) => return Ok(false),
                MotionStep::Complete(_) => {}
            }
            self.bodies[self.next].motion = Some(Box::new(PreparedGroundMotion::new(
                self.current.take().ok_or(ExecutionError::Invariant)?,
            )));
            self.next += 1;
        }
        loop {
            if self.pair.is_some() {
                if !self.check_pair(core, answer.take(), budget)? {
                    return Ok(false);
                }
                let pair = self.pair.take().ok_or(ExecutionError::Invariant)?;
                if let Some(at) = pair.result {
                    match self.search {
                        Search::Preferred => {
                            // An unmarked sidestep departs from the walker's
                            // actual meeting foot. On a long interval, first
                            // admit the ordinary approach to a distant contact.
                            let speed = self.bodies[pair.i].speed.max(self.bodies[pair.j].speed)
                                * core.state.installed.geometry.travel.max_factor();
                            let clearance = crate::geometry::ground_sweep::SKIN
                                + core.state.installed.spatial.epsilon;
                            if !self.unmarked_checked && at * speed <= clearance {
                                self.unmarked.push((pair.i, pair.j));
                            }
                            for index in [pair.i, pair.j] {
                                let b = &mut self.bodies[index];
                                b.conflict = true;
                                b.conflict_at = b.conflict_at.min(at);
                            }
                        }
                        Search::Prefix => {
                            let body = &mut self.bodies[pair.i];
                            body.cut = body.cut.min(
                                body.motion
                                    .as_ref()
                                    .ok_or(ExecutionError::Invariant)?
                                    .safe_stop_time(at),
                            );
                        }
                        Search::Tail => {
                            self.bodies[pair.i].cut = 0.;
                        }
                        Search::Done => return Err(ExecutionError::Invariant),
                    }
                }
            }
            match self.search {
                Search::Preferred => {
                    if let Some(&(i, j)) = self.pairs.get(self.row) {
                        self.row += 1;
                        self.pair = Some(Pair {
                            i,
                            j,
                            a_until: self.seconds,
                            b_until: self.seconds,
                            at: 0.,
                            end: 0.,
                            result: None,
                            end_probes: 0,
                            crossing_checked: false,
                            crossing_hold: None,
                        });
                        continue;
                    }
                    let mut changed = false;
                    for (i, j) in self.unmarked.drain(..) {
                        changed |= self.passage.add_unmarked(
                            core,
                            self.bodies[i].handle,
                            self.bodies[j].handle,
                            budget,
                        )?;
                    }
                    if changed {
                        self.unmarked_checked = true;
                        self.next = 0;
                        self.row = 0;
                        for b in self.bodies.values_mut() {
                            b.motion = None;
                            b.conflict = false;
                            b.cut = self.seconds;
                            b.conflict_at = self.seconds;
                        }
                        if self.passage.queries().is_some() {
                            return Ok(false);
                        }
                        return self.step(core, steering, None, budget);
                    }
                    // If any preferred pair conflicts, protect the starts of all
                    // undecided members in its connected component. Bodies in
                    // other groups keep their already mutually clear tracks.
                    let mut stack: Vec<_> = (0..self.bodies.len())
                        .filter(|&i| self.bodies[i].conflict)
                        .collect();
                    while let Some(i) = stack.pop() {
                        for n in 0..self.bodies[i].neighbours.len() {
                            let j = self.bodies[i].neighbours[n];
                            if !self.bodies[j].conflict {
                                self.bodies[j].conflict = true;
                                stack.push(j);
                            }
                        }
                    }
                    self.order = (0..self.bodies.len())
                        .filter(|&i| self.bodies[i].conflict)
                        .collect();
                    self.order.sort_unstable_by(|&i, &j| {
                        let key = |idx: usize| {
                            let body = &self.bodies[idx];
                            let e = core
                                .state
                                .physical
                                .entities
                                .resolve(body.handle)
                                .expect("snapshot mover");
                            let at = body
                                .since
                                .unwrap_or(core.state.physical.header.sim_time + body.conflict_at);
                            let preferred = self.passage.priority(body.handle);
                            (!preferred, at, e.id.as_str())
                        };
                        let (pa, a, id) = key(i);
                        let (pb, b, other) = key(j);
                        pa.cmp(&pb)
                            .then_with(|| a.total_cmp(&b))
                            .then_with(|| id.cmp(other))
                    });
                    self.search = Search::Prefix;
                    self.row = 0;
                    self.neighbour = 0;
                }
                Search::Prefix | Search::Tail => {
                    let Some(&i) = self.order.get(self.row) else {
                        self.search = Search::Done;
                        continue;
                    };
                    if let Some(&j) = self.bodies[i].neighbours.get(self.neighbour) {
                        self.neighbour += 1;
                        let other = &self.bodies[j];
                        if matches!(self.search, Search::Tail)
                            && (!other.settled || self.bodies[i].cut == 0.)
                        {
                            continue;
                        }
                        let a_until = if matches!(self.search, Search::Prefix) {
                            self.seconds
                        } else {
                            self.bodies[i].cut
                        };
                        let b_until = if other.settled { other.cut } else { 0. };
                        self.pair = Some(Pair {
                            i,
                            j,
                            a_until,
                            b_until,
                            at: 0.,
                            end: 0.,
                            result: None,
                            end_probes: 0,
                            crossing_checked: false,
                            crossing_hold: None,
                        });
                    } else if matches!(self.search, Search::Prefix) {
                        self.search = Search::Tail;
                        self.neighbour = 0;
                    } else {
                        self.bodies[i].settled = true;
                        self.search = Search::Prefix;
                        self.neighbour = 0;
                        self.row += 1;
                    }
                }
                Search::Done => {
                    for body in self.bodies.values_mut() {
                        if body.cut < self.seconds {
                            body.motion
                                .as_mut()
                                .ok_or(ExecutionError::Invariant)?
                                .clip(body.cut)?;
                        }
                    }
                    return Ok(true);
                }
            }
        }
    }
}
