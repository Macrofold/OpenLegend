//! Physical passage claims exist only for this candidate. The routed action
//! owns its place in line and any in-progress courtesy step across intervals.
use super::PreparedSteering;
use crate::geometry::ground_sweep::SKIN;
use crate::host::retained_size::{heap_record, heap_sum, map_storage};
use crate::{
    execution::{CoreMutation, ExecutionError},
    geometry::{
        GeometryAnswers, GeometryBinding, GeometryQueries,
        passages::{self, MouthSide, Passage, PassageKey},
    },
    host::{ByteBudget, ByteReservation, retained_size::HeapBytes},
    simulation::SimulationState,
    spatial::{distance, interpolate},
    state::{
        Action, Courtesy, CourtesyPhase, Entity, EntityHandle, GroundConflict, GroundWait, Point,
        RoutedWalker, SurfacePoint,
    },
    work::{WorkMeters, WorkUnit},
};
use indexmap::{IndexMap, IndexSet};
use std::{cmp::Ordering, mem::size_of};
mod courtesy;
mod egress;
mod entrances;
mod probes;
pub(super) use entrances::prepare;
pub(super) struct BypassChoice {
    pub(super) holding: SurfacePoint,
    pub(super) rejoin: SurfacePoint,
    pub(super) outward: Probe,
    pub(super) pass: Probe,
}
heap_record!(BypassChoice {
    holding,
    rejoin,
    outward,
    pass
});
enum Pending {
    Pair {
        holder: EntityHandle,
        winner: EntityHandle,
        probes: Vec<Probe>,
        exit: Option<SurfacePoint>,
    },
    Outward {
        actor: EntityHandle,
        winner: EntityHandle,
        exit: Option<SurfacePoint>,
        wait: GroundWait,
        choices: Vec<(SurfacePoint, Probe)>,
    },
    Bypass {
        actor: EntityHandle,
        departure: SurfacePoint,
        wait: GroundWait,
        choices: Vec<BypassChoice>,
    },
    Return {
        actor: EntityHandle,
        wait: GroundWait,
        choices: Vec<(SurfacePoint, Probe)>,
    },
}

use egress::Approach;
use probes::{Checks, Probe};

#[derive(Default)]
pub(super) struct PassageDecision {
    pub(super) static_obstruction: bool,
    pub(super) hold: bool,
    pub(super) max_distance: Option<f64>,
    pub(super) path: Option<Vec<SurfacePoint>>,
    pub(super) wait: Option<GroundWait>,
}
struct Change {
    action_id: Option<String>,
    changed: bool,
    value: PassageDecision,
}
pub(super) struct PassageDecisions {
    changes: IndexMap<EntityHandle, Change>,
    checks: Checks,
    pending: Vec<Pending>,
    entrances: Vec<Vec<Entrant>>,
    approaches: Vec<Approach>,
    // Carried across the second, unmarked-conflict pass.
    binding: GeometryBinding,
    busy: IndexSet<EntityHandle>,
    priority: IndexSet<EntityHandle>,
    grants: IndexMap<PassageKey, Vec<(EntityHandle, [f64; 2])>>,
    _reservation: ByteReservation,
}
struct Entrant {
    actor: EntityHandle,
    manual: bool,
    side: MouthSide,
    incumbent: bool,
    lane: [f64; 2],
    times: [f64; 2],
    stop: Stop,
    through: Vec<Probe>,
    after_yield: Vec<Probe>,
    offer: Option<Box<Pending>>,
}
impl Entrant {
    fn conflicts(&self, other: &Self) -> bool {
        self.side != other.side
            && self.lane[0] < other.lane[1]
            && other.lane[0] < self.lane[1]
            && self.times[0] < other.times[1]
            && other.times[0] < self.times[1]
    }
}
#[derive(Clone)]
struct Stop {
    conflict: GroundConflict,
    since: f64,
    distance: f64,
}
heap_record!(PassageDecision { path, wait });
heap_record!(Change { action_id, value });
heap_record!(Entrant {
    stop,
    through,
    after_yield,
    offer
});
heap_record!(Stop { conflict });
impl HeapBytes for Pending {
    fn heap_bytes(&self) -> Option<usize> {
        match self {
            Self::Pair { probes, exit, .. } => heap_sum([probes.heap_bytes()?, exit.heap_bytes()?]),
            Self::Outward {
                wait,
                choices,
                exit,
                ..
            } => heap_sum([
                wait.heap_bytes()?,
                choices.heap_bytes()?,
                exit.heap_bytes()?,
            ]),
            Self::Bypass {
                departure,
                wait,
                choices,
                ..
            } => heap_sum([
                departure.heap_bytes()?,
                wait.heap_bytes()?,
                choices.heap_bytes()?,
            ]),
            Self::Return { wait, choices, .. } => {
                heap_sum([wait.heap_bytes()?, choices.heap_bytes()?])
            }
        }
    }
}
fn action(e: &Entity) -> Option<&Action> {
    e.actor.as_ref()?.action.as_ref()
}
fn entity(state: &SimulationState, h: EntityHandle) -> Result<&Entity, ExecutionError> {
    state
        .physical
        .entities
        .resolve(h)
        .ok_or(ExecutionError::MissingEntity)
}
fn foot(p: Point, surface: &str) -> SurfacePoint {
    SurfacePoint {
        x: p.x,
        y: p.y,
        z: p.z,
        surface_id: surface.to_owned(),
    }
}
fn route_age(action: Option<&Action>, conflict: &GroundConflict, new_age: f64) -> f64 {
    action
        .and_then(|a| a.ground_wait.as_ref())
        .filter(|w| &w.conflict == conflict)
        .map_or(new_age, |w| w.since)
}
fn perceived(
    state: &SimulationState,
    observer: &Entity,
    other: &Entity,
) -> Result<Option<(Point, f64, f64)>, ExecutionError> {
    let Some(scope) = crate::reception::CurrentBodyReadScope::prepare(
        &state.reception,
        &state.physical.entities,
        &state.installed,
        &state.experience,
        &crate::worlds::InstalledEvidenceMeaning,
        &observer.id,
    )?
    else {
        return Ok(None);
    };
    Ok(scope
        .observed_actor_parts(&other.id)?
        .map(|(body, pose)| (pose.position, pose.heading, body.radius)))
}
fn copy_foot(point: &SurfacePoint, p: Point) -> SurfacePoint {
    foot(p, &point.surface_id)
}
fn same_support(state: &SimulationState, from: &SurfacePoint, p: Point) -> Option<SurfacePoint> {
    let s = state
        .installed
        .geometry
        .spatial
        .surfaces
        .iter()
        .find(|s| s.id == from.surface_id)?;
    if !s.contains_xz(p.x, p.z, 0.) {
        return None;
    }
    Some(copy_foot(
        from,
        Point {
            y: s.height_at(p.x, p.z),
            ..p
        },
    ))
}
fn charge(reservation: &mut ByteReservation, additional: usize) -> Result<(), ExecutionError> {
    reservation.resize(
        reservation
            .bytes()
            .checked_add(additional)
            .ok_or(ExecutionError::Capacity)?,
    )?;
    Ok(())
}
impl PassageDecisions {
    pub(super) fn decision(&self, h: EntityHandle) -> Option<&PassageDecision> {
        self.changes.get(&h).map(|e| &e.value)
    }
    pub(super) fn priority(&self, h: EntityHandle) -> bool {
        self.priority.contains(&h)
    }
    pub(super) fn queries(&self) -> Option<&GeometryQueries> {
        (!self.checks.question.is_empty()).then_some(&self.checks.question)
    }
    pub(super) fn take_updates(
        &mut self,
    ) -> impl Iterator<Item = (EntityHandle, String, Option<GroundWait>)> + '_ {
        self.changes.iter_mut().filter_map(|(h, c)| {
            if c.changed {
                c.action_id.take().map(|id| (*h, id, c.value.wait.take()))
            } else {
                None
            }
        })
    }
    fn write(
        &mut self,
        state: &SimulationState,
        h: EntityHandle,
        mut v: PassageDecision,
    ) -> Result<(), ExecutionError> {
        let e = entity(state, h)?;
        let routable = action(e).filter(|a| a.can_wait_for_body(e));
        let old = routable.and_then(|a| a.ground_wait.as_deref());
        if let Some(new) = v.wait.as_mut()
            && let Some(old) = old
            && old.conflict == new.conflict
            && old.courtesy == new.courtesy
        {
            new.leg_blocked = old.leg_blocked;
        }
        let changed = old != v.wait.as_ref();
        self.changes.insert(
            h,
            Change {
                action_id: routable.map(|a| a.id.clone()),
                changed,
                value: v,
            },
        );
        Ok(())
    }
    fn stop(
        &mut self,
        state: &SimulationState,
        h: EntityHandle,
        stop: Stop,
    ) -> Result<(), ExecutionError> {
        if self.decision(h).is_some_and(|d| {
            d.path.is_some() || d.hold || d.max_distance.is_some_and(|s| s <= stop.distance)
        }) {
            return Ok(());
        }
        let wait = GroundWait {
            since: stop.since,
            conflict: stop.conflict,
            courtesy: None,
            leg_blocked: false,
        };
        self.write(
            state,
            h,
            PassageDecision {
                static_obstruction: false,
                hold: stop.distance <= 0.,
                max_distance: Some(stop.distance),
                path: None,
                wait: Some(wait),
            },
        )
    }
    fn hold_winner(
        &mut self,
        state: &SimulationState,
        h: EntityHandle,
        yielding: &GroundWait,
    ) -> Result<(), ExecutionError> {
        let e = entity(state, h)?;
        let Some(a) = action(e).filter(|a| a.can_wait_for_body(e)) else {
            return Ok(());
        };
        let conflict = match &yielding.conflict {
            GroundConflict::Passage { key, side } => GroundConflict::Passage {
                key: key.clone(),
                side: side.opposite(),
            },
            GroundConflict::Leg { .. } => GroundConflict::Leg {
                endpoint: a.path[0].clone(),
            },
        };
        let since = route_age(Some(a), &conflict, state.physical.header.sim_time);
        self.stop(
            state,
            h,
            Stop {
                conflict,
                since,
                distance: 0.,
            },
        )
    }
    fn courtesy(
        &mut self,
        state: &SimulationState,
        h: EntityHandle,
        wait: GroundWait,
    ) -> Result<(), ExecutionError> {
        let c = wait.courtesy.as_ref().ok_or(ExecutionError::Invariant)?;
        let target = match &c.phase {
            CourtesyPhase::Outward => Some(&c.holding),
            CourtesyPhase::Holding => None,
            CourtesyPhase::Returning { target } => Some(target),
        };
        self.write(
            state,
            h,
            PassageDecision {
                static_obstruction: false,
                hold: target.is_none(),
                path: Some(target.cloned().into_iter().collect()),
                wait: Some(wait),
                max_distance: None,
            },
        )
    }
    fn account(&mut self) -> Result<(), ExecutionError> {
        // Each geometry probe owns its argument/neighbor allocation until the
        // provider replies. Only the decision and arbitration records live here.
        let bytes = heap_sum([
            size_of::<Self>(),
            map_storage::<EntityHandle, Change>(self.changes.capacity())
                .ok_or(ExecutionError::Capacity)?,
            self.changes
                .values()
                .try_fold(0usize, |n, c| n.checked_add(c.heap_bytes()?))
                .ok_or(ExecutionError::Capacity)?,
            self.entrances
                .heap_bytes()
                .ok_or(ExecutionError::Capacity)?,
            self.pending.heap_bytes().ok_or(ExecutionError::Capacity)?,
            self.approaches.heap_bytes().ok_or(ExecutionError::Capacity)?,
            map_storage::<EntityHandle, ()>(self.busy.capacity())
                .ok_or(ExecutionError::Capacity)?,
            map_storage::<EntityHandle, ()>(self.priority.capacity())
                .ok_or(ExecutionError::Capacity)?,
            map_storage::<PassageKey, Vec<(EntityHandle, [f64; 2])>>(self.grants.capacity())
                .ok_or(ExecutionError::Capacity)?,
            self.grants
                .iter()
                .try_fold(0usize, |n, (k, v)| {
                    heap_sum([
                        n,
                        k.heap_bytes()?,
                        v.capacity()
                            .checked_mul(size_of::<(EntityHandle, [f64; 2])>())?,
                    ])
                })
                .ok_or(ExecutionError::Capacity)?,
        ])
        .ok_or(ExecutionError::Capacity)?;
        self._reservation.resize(bytes)?;
        Ok(())
    }
    pub(super) fn add_unmarked(
        &mut self,
        core: &mut CoreMutation<'_>,
        first: EntityHandle,
        second: EntityHandle,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        if [first, second].iter().any(|h| {
            self.changes.get(h).is_some_and(|c| c.value.wait.is_some()) || self.busy.contains(h)
        }) {
            return Ok(false);
        }
        let state = &*core.state;
        let a = entity(state, first)?;
        let b = entity(state, second)?;
        let current = |e: &Entity| {
            action(e).filter(|a| a.can_wait_for_body(e)).and_then(|a| {
                let from = e.world_position()?;
                let head = a.path.first()?;
                Some((head.x - from.x, head.z - from.z))
            })
        };
        let (Some((ax, az)), Some((bx, bz))) = (current(a), current(b)) else {
            return Ok(false);
        };
        if ax * bx + az * bz >= 0. {
            return Ok(false);
        }
        let now = state.physical.header.sim_time;
        let age = |e: &Entity| action(e).and_then(|a| a.ground_wait_since()).unwrap_or(now);
        let (winner, loser, e) =
            if age(a).total_cmp(&age(b)).then_with(|| a.id.cmp(&b.id)) != Ordering::Greater {
                (first, second, b)
            } else {
                (second, first, a)
            };
        let conflict = GroundConflict::Leg {
            endpoint: action(e).unwrap().path[0].clone(),
        };
        let stop = Stop {
            since: route_age(action(e), &conflict, now),
            conflict,
            distance: 0.,
        };
        let pending = self.offer(
            state,
            &mut core.journal.meters,
            loser,
            winner,
            stop,
            None,
            budget,
        )?;
        if let Some(pending) = pending {
            // Grow by this proposal only. Scanning every earlier pair here
            // would turn a group of independent encounters into quadratic work.
            let old_busy = map_storage::<EntityHandle, ()>(self.busy.capacity())
                .ok_or(ExecutionError::Capacity)?;
            let old_pending = self.pending.capacity();
            let payload = pending.heap_bytes().ok_or(ExecutionError::Capacity)?;
            self.busy.extend([loser, winner]);
            self.pending.push(pending);
            charge(
                &mut self._reservation,
                heap_sum([
                    payload,
                    (self.pending.capacity() - old_pending) * size_of::<Pending>(),
                    map_storage::<EntityHandle, ()>(self.busy.capacity())
                        .ok_or(ExecutionError::Capacity)?
                        - old_busy,
                ])
                .ok_or(ExecutionError::Capacity)?,
            )?;
            return Ok(true);
        }
        Ok(false)
    }
    pub(super) fn finish_geometry(
        &mut self,
        state: &SimulationState,
        answers: GeometryAnswers,
    ) -> Result<(), ExecutionError> {
        self.checks
            .question
            .validate_answers(&answers)
            .map_err(|_| ExecutionError::InvalidCheckpoint)?;
        // A returning walker is a fresh entrant to every opening it crosses.
        // Active through claims veto an early rejoin into the occupied lane.
        self.admit_entrances(state, Some(&answers))?;
        let pending = std::mem::take(&mut self.pending);
        for item in pending {
            match item {
                Pending::Pair {
                    holder,
                    winner,
                    probes,
                    ..
                } => {
                    if probes.into_iter().any(|p| !p.clear(&answers)) {
                        let mut wait = self
                            .decision(holder)
                            .and_then(|d| d.wait.clone())
                            .ok_or(ExecutionError::Invariant)?;
                        let c = wait.courtesy.as_mut().ok_or(ExecutionError::Invariant)?;
                        c.counterpart = None;
                        c.phase = CourtesyPhase::Holding;
                        self.priority.shift_remove(&winner);
                        self.courtesy(state, holder, wait)?;
                    }
                }
                Pending::Outward {
                    actor,
                    winner,
                    wait,
                    choices,
                    ..
                } => {
                    self.accept_outward(state, actor, winner, wait, choices, &answers)?;
                }
                Pending::Bypass {
                    actor,
                    departure,
                    mut wait,
                    choices,
                } => {
                    for choice in choices {
                        if !choice.outward.static_clear(&answers)
                            || !choice.pass.static_clear(&answers)
                            || choice.outward.observed_blocked(&answers)
                            || choice.pass.observed_blocked(&answers)
                        {
                            continue;
                        }
                        if !choice.outward.clear(&answers) || !choice.pass.clear(&answers) {
                            // An unseen physical body may veto the preferred side,
                            // but must never steer the walker onto the opposite side.
                            break;
                        }
                        if self.return_contested(state, actor, &choice.holding)?
                            || self.return_contested(state, actor, &choice.rejoin)?
                        {
                            continue;
                        }
                        wait.courtesy = Some(Courtesy {
                            departure,
                            holding: choice.holding,
                            phase: CourtesyPhase::Outward,
                            counterpart: None,
                            bypass_target: Some(choice.rejoin),
                        });
                        wait.leg_blocked = false;
                        self.courtesy(state, actor, wait)?;
                        self.busy.insert(actor);
                        break;
                    }
                }
                Pending::Return {
                    actor,
                    mut wait,
                    choices,
                } => {
                    for (target, p) in choices {
                        if !p.clear(&answers) {
                            continue;
                        }
                        if self.return_contested(state, actor, &target)? {
                            continue;
                        }
                        wait.courtesy
                            .as_mut()
                            .ok_or(ExecutionError::Invariant)?
                            .phase = CourtesyPhase::Returning { target };
                        self.courtesy(state, actor, wait)?;
                        break;
                    }
                }
            }
        }
        self.protect_exits(state, &answers)?;
        self.checks = Checks::new(self.binding);
        self.account()
    }
}

impl PassageDecisions {
    fn return_contested(
        &self,
        state: &SimulationState,
        h: EntityHandle,
        target: &SurfacePoint,
    ) -> Result<bool, ExecutionError> {
        let e = entity(state, h)?;
        let from = e.world_position().ok_or(ExecutionError::InvalidPosition)?;
        let b = e.travel_body_profile();
        let mut blocked = false;
        passages::visit_crossings(
            state,
            from,
            target.point(),
            b.radius + SKIN,
            b.height,
            |p, c| {
                blocked |= self.grants.get(&p.key).is_some_and(|claims| {
                    claims.iter().any(|(other, lane)| {
                        h != *other && c.lane[0] < lane[1] && lane[0] < c.lane[1]
                    })
                });
            },
        );
        Ok(blocked)
    }
}
