//! Presentation-only paths scoped to an ordinary live sight contact.
//! Physical motion and acquired facts keep their existing owners.
use super::movement::ExecutedMotion;
use crate::execution::CoreMutation;
use crate::geometry::{ConvexViewQuery, GeometryAnswers, GeometryBinding, GeometryQueries};
use crate::host::{ByteBudget, ByteReservation, map_storage};
use crate::movement::MotionForecast;
use crate::reception::{
    BODY_CENTER_SIGHT_FRACTION, BODY_UPPER_SIGHT_FRACTION, CurrentBodyReadScope, ObservedBodyPose,
    body_vision_range, horizontal_cone, vision_parameters,
};
use crate::simulation::SimulationState;
use crate::state::{Entity, EntityHandle, Placement, Point};
use indexmap::{IndexMap, IndexSet};
use serde::Serialize;
use std::{
    borrow::Cow,
    f64::consts::{PI, TAU},
    mem::size_of,
    sync::Arc,
};

const MAX_PAIRS: usize = 32;
const MAX_RECENT: usize = MAX_PAIRS * 4;
pub(super) const MAX_POINTS: usize = 16;
// Optional work stays bounded by the same knot and hull limits even when
// the simulation settles a longer slice while repaying clock debt.
const MAX_SLICE_SECONDS: f64 = 0.75;
// A catch-up publication can advance across several legs at once. Retain
// their already-proved positions without enlarging any new sight proof.
const PROVED_HISTORY_SECONDS: f64 = 2.0;
// Two 125 ms playback buffers at normal speed cover ordinary handoff without
// resampling animation through the full retained root history.
const COMBAT_POSE_HISTORY_SECONDS: f64 = 0.25;
// A view can reach the client after a later simulation cut. Keep its
// latest proved endpoint eligible through that bounded publication window.
const REPLAY_AGE_SECONDS: f64 = 0.75;
const VISITS_PER_QUERY: u64 = 128;
const QUERIES_PER_SLICE: usize = MAX_PAIRS;
const KNOTS_PER_HULL: usize = 4;

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub struct WitnessedMotionPoint {
    pub at: f64,
    #[serde(flatten)]
    pub point: Point,
    #[serde(skip)]
    protected: bool,
}

#[derive(Serialize)]
pub struct WitnessedContactMotion {
    points: Vec<WitnessedMotionPoint>,
    #[serde(skip)]
    support: Option<String>,
    #[serde(skip)]
    scope: Arc<Scope>,
    #[serde(skip)]
    combat_pose: Option<Box<crate::runtime::CombatPoseAnchors>>,
    #[serde(skip)]
    _reservation: ByteReservation,
}

impl PartialEq for WitnessedContactMotion {
    fn eq(&self, other: &Self) -> bool {
        self.points == other.points && self.support == other.support
    }
}

impl WitnessedContactMotion {
    pub fn end_position(&self) -> Point {
        self.end().point
    }
    pub fn end_time(&self) -> f64 {
        self.end().at
    }
    pub fn support_surface_id(&self) -> Option<&str> {
        self.support.as_deref()
    }
    pub fn is_playable(&self) -> bool {
        self.points.len() > 1
    }
    pub(crate) fn combat_pose(&self) -> Option<crate::runtime::CombatPoseAnchors> {
        self.combat_pose.as_deref().copied()
    }
    /// A fitted pose span reuses a linear subrange of this observed root.
    /// Intermediate witness knots must agree with the same time and line.
    pub(crate) fn covers_linear_span(&self, times: [f64; 2], roots: [Point; 2], epsilon: f64) -> bool {
        covers_linear_span(&self.points, times, roots, epsilon)
    }
    fn end(&self) -> WitnessedMotionPoint {
        *self.points.last().expect("proved path has an endpoint")
    }
    fn reserve(
        points: &[WitnessedMotionPoint],
        support: Option<&str>,
        scope: Arc<Scope>,
        combat_pose: Option<crate::runtime::CombatPoseAnchors>,
        budget: &ByteBudget,
    ) -> Option<Arc<Self>> {
        let bytes = size_of::<Self>()
            + 2 * size_of::<usize>()
            + std::mem::size_of_val(points)
            + support.map_or(0, str::len);
        let mut reservation = budget.reserve(bytes).ok()?;
        let combat_pose = combat_pose.filter(|pose| {
            reservation.resize(bytes + std::mem::size_of_val(pose)).is_ok()
        });
        Some(Arc::new(Self {
            _reservation: reservation,
            support: support.map(str::to_owned),
            points: points.to_vec(),
            scope,
            combat_pose: combat_pose.map(Box::new),
        }))
    }
}

fn position_at(points: &[WitnessedMotionPoint], at: f64) -> Option<Point> {
    let pair = points.windows(2).find(|pair| pair[0].at <= at && at <= pair[1].at)?;
    Some(if at == pair[1].at { pair[1].point } else { pair[0].position_at(pair[1], at) })
}

fn covers_linear_span(
    points: &[WitnessedMotionPoint],
    [from, until]: [f64; 2],
    roots: [Point; 2],
    epsilon: f64,
) -> bool {
    if from >= until { return false; }
    let matches_root = |at, root| position_at(points, at)
        .is_some_and(|position| crate::spatial::distance(position, root) <= epsilon);
    matches_root(from, roots[0]) && matches_root(until, roots[1])
        && points.iter().filter(|knot| from < knot.at && knot.at < until).all(|knot| {
            let expected = crate::spatial::interpolate(roots[0], roots[1],
                (knot.at - from) / (until - from));
            crate::spatial::distance(knot.point, expected) <= epsilon
        })
}

#[derive(Clone, Copy, Eq, Hash, PartialEq)]
struct Pair {
    observer: EntityHandle,
    target: EntityHandle,
}

#[derive(Clone, Copy, PartialEq)]
struct ScopeStamp {
    observer_life: u64,
    target_life: u64,
    observer_continuity: Option<u64>,
    target_continuity: Option<u64>,
    privacy: u64,
    geometry: u64,
}

struct Scope {
    stamp: ScopeStamp,
    lease: String,
    _reservation: ByteReservation,
}

#[derive(Clone, Copy)]
struct ObserverPose {
    foot: Point,
    heading: f64,
    placement_revision: u64,
    eye_height: f64,
    radius: f64,
    cone: f64,
}

struct Watch {
    pair: Pair,
    scope: Arc<Scope>,
    eye: ObserverPose,
    target: Point,
    target_height: f64,
    start_pose: Option<(Box<crate::runtime::CombatPoseAnchor>, ByteReservation)>,
}

struct Published {
    motion: Arc<WitnessedContactMotion>,
    hold: Arc<WitnessedContactMotion>,
    _reservation: ByteReservation,
}

struct RetainedPaths {
    rows: IndexMap<Pair, Arc<Published>>,
    _reservation: ByteReservation,
}

#[derive(Clone, Default)]
pub(crate) struct WitnessProgress {
    retained: Option<Arc<RetainedPaths>>,
    next_observer: usize,
    next_contact: usize,
}

pub(super) struct WitnessSlice {
    started_at: f64,
    watches: Vec<Watch>,
    tracked: IndexSet<EntityHandle>,
    tracks: IndexMap<EntityHandle, WitnessTrack>,
    _reservation: ByteReservation,
}

enum WitnessTrack {
    Ground(Arc<ExecutedMotion>),
    Flight(Arc<ExecutedMotion>),
}

impl WitnessTrack {
    fn forecast(&self) -> &MotionForecast {
        match self {
            Self::Ground(motion) | Self::Flight(motion) => &motion.forecast,
        }
    }

    fn fits(&self, from: Point, to: Point) -> bool {
        let forecast = self.forecast();
        match self {
            Self::Ground(_) => valid_ground_track(forecast, from, to),
            // Only the writer of a committed positive-time flight leg creates
            // this variant. The same chord from the fall writer is ineligible.
            Self::Flight(_) => forecast.track.pose.as_slice() == [from, to],
        }
    }
}

pub(super) struct WitnessCheck {
    pub query: GeometryQueries,
    proposals: Vec<(Pair, Arc<Published>, std::ops::Range<usize>)>,
    retired: Vec<Pair>,
    _reservation: ByteReservation,
}

fn normal_rate(state: &SimulationState) -> f64 {
    state
        .installed
        .content
        .time_policy
        .normal_game_seconds_per_second
}

/// The same rendering path covers native animals and non-player characters.
/// Actual movement and current visibility are checked separately for each slice.
pub(crate) fn ground_playback_target(entity: &Entity) -> bool {
    entity.is_native_animal()
        || entity
            .actor
            .as_ref()
            .is_some_and(|actor| actor.controller == "npc")
}

fn stable_body(entity: &Entity) -> bool {
    entity.actively_participates()
        && entity.actor.as_ref().is_some_and(|actor| actor.alive)
        && entity.spatial.fall_velocity.is_none()
        && entity.spatial.local_pose.is_none()
}

fn eligible_target(entity: &Entity) -> bool {
    stable_body(entity)
        && ground_playback_target(entity)
        && if entity.spatial.flight.is_some() {
            entity.is_native_animal()
        } else {
            entity.world_support().is_some()
        }
}

fn placement(entity: &Entity) -> Option<(Point, u64, Option<u64>)> {
    let Placement::World {
        position,
        revision,
        motion_continuity_revision,
        ..
    } = entity.placement.as_ref()?
    else {
        return None;
    };
    Some((*position, *revision, *motion_continuity_revision))
}

fn read_scope<'a>(state: &'a SimulationState, id: &str) -> Option<CurrentBodyReadScope<'a>> {
    CurrentBodyReadScope::prepare(
        &state.reception,
        &state.physical.entities,
        &state.installed,
        &state.experience,
        &crate::worlds::InstalledEvidenceMeaning,
        id,
    )
    .ok()
    .flatten()
}

impl ScopeStamp {
    fn read(state: &SimulationState, observer: &Entity, target: &Entity) -> Option<Self> {
        if !stable_body(observer) || observer.spatial.flight.is_some() || !eligible_target(target) {
            return None;
        }
        Some(Self {
            observer_life: observer.physical_life()?,
            target_life: target.physical_life()?,
            observer_continuity: placement(observer)?.2,
            target_continuity: placement(target)?.2,
            privacy: state
                .experience
                .actor(&observer.id)
                .map_or(0, |actor| actor.privacy.revision()),
            geometry: state.geometry_revision(),
        })
    }
}

impl ObserverPose {
    fn read(state: &SimulationState, observer: &Entity) -> Option<Self> {
        let vision = vision_parameters(&state.installed, observer);
        let (foot, placement_revision, _) = placement(observer)?;
        (vision.radius > 0.0).then(|| Self {
            foot,
            heading: observer.spatial.heading,
            placement_revision,
            eye_height: observer.body_profile().eye_height,
            radius: vision.radius,
            cone: vision.field_of_view,
        })
    }
    fn eye(&self, foot: Point) -> Point {
        Point {
            y: foot.y + self.eye_height,
            ..foot
        }
    }
}

impl WitnessedContactMotion {
    fn measured<'a>(
        &self,
        state: &'a SimulationState,
        observer: &Entity,
        target: &Entity,
    ) -> Option<(&'a ObservedBodyPose, f64)> {
        if ScopeStamp::read(state, observer, target) != Some(self.scope.stamp) {
            return None;
        }
        let (lease, pose, at) = read_scope(state, &observer.id)?
            .witnessed_location(&target.id)
            .ok()
            .flatten()?;
        (lease == self.scope.lease).then_some((pose, at))
    }

    fn matches_endpoint(&self, pose: &ObservedBodyPose) -> bool {
        pose.position == self.end_position()
            && pose.support_surface_id.as_deref() == self.support_surface_id()
    }

    fn replayable_at(&self, state: &SimulationState) -> bool {
        let age = state.physical.header.sim_time - self.end_time();
        age <= REPLAY_AGE_SECONDS
            * state
                .installed
                .content
                .time_policy
                .normal_game_seconds_per_second
    }
}

impl Published {
    fn needed_for_position(&self, state: &SimulationState, pair: Pair) -> bool {
        let entities = &state.physical.entities;
        entities
            .resolve(pair.observer)
            .zip(entities.resolve(pair.target))
            .and_then(|(observer, target)| self.motion.measured(state, observer, target))
            .is_some_and(|(pose, at)| {
                at < self.motion.end_time() && !self.motion.matches_endpoint(pose)
            })
    }
}

impl WitnessProgress {
    pub(crate) fn current(
        &self,
        state: &SimulationState,
        observer_id: &str,
        target_id: &str,
    ) -> Option<Arc<WitnessedContactMotion>> {
        let retained = self.retained.as_ref()?;
        let entities = &state.physical.entities;
        let key = Pair {
            observer: entities.handle(observer_id)?,
            target: entities.handle(target_id)?,
        };
        let path = retained.rows.get(&key)?;
        let (pose, measured_at) = path.motion.measured(
            state,
            entities.resolve(key.observer)?,
            entities.resolve(key.target)?,
        )?;
        let fresh = path.motion.replayable_at(state);
        if measured_at >= path.motion.end_time() && !(fresh && path.motion.matches_endpoint(pose)) {
            return None;
        }
        Some(Arc::clone(if fresh { &path.motion } else { &path.hold }))
    }

    pub(crate) fn still_current(
        &self,
        state: &SimulationState,
        observer: &str,
        target: &str,
        captured: &WitnessedContactMotion,
    ) -> bool {
        let entities = &state.physical.entities;
        entities
            .get(observer)
            .zip(entities.get(target))
            .and_then(|(observer, target)| captured.measured(state, observer, target))
            .is_some_and(|(_, at)| {
                if captured.is_playable() {
                    // The prepared cut already selected the endpoint against
                    // ordinary sight. A later measurement under the same
                    // lease cannot revoke that earlier witnessed movement.
                    captured.replayable_at(state)
                } else {
                    at < captured.end_time()
                }
            })
    }

    pub(super) fn begin_slice(
        &mut self,
        state: &SimulationState,
        players: &[EntityHandle],
        budget: &ByteBudget,
    ) -> Option<WitnessSlice> {
        if players.is_empty() {
            return None;
        }
        let bytes = MAX_PAIRS * size_of::<Watch>()
            + map_storage::<EntityHandle, WitnessTrack>(MAX_PAIRS * 2)?
            + map_storage::<EntityHandle, ()>(MAX_PAIRS * 2)?;
        let reservation = budget.reserve(bytes).ok()?;
        let mut slice = WitnessSlice {
            started_at: state.physical.header.sim_time,
            watches: Vec::new(),
            tracked: IndexSet::new(),
            tracks: IndexMap::new(),
            _reservation: reservation,
        };
        self.next_observer %= players.len();
        let entities = &state.physical.entities;
        for offset in 0..players.len() {
            let index = (self.next_observer + offset) % players.len();
            let handle = players[index];
            let Some(observer) = entities.resolve(handle) else {
                continue;
            };
            let Some(scope) = read_scope(state, &observer.id) else {
                continue;
            };
            let Some(eye) = ObserverPose::read(state, observer) else {
                continue;
            };
            let contacts = &scope.state().current;
            let len = contacts.len();
            if len == 0 {
                continue;
            }
            let skip = if offset == 0 {
                self.next_contact % len
            } else {
                0
            };
            for contact_offset in 0..len {
                let cursor = (skip + contact_offset) % len;
                let Some((id, _)) = contacts.get_index(cursor) else {
                    continue;
                };
                let Some(target_handle) = entities.handle(id) else {
                    continue;
                };
                let Some(target) = entities.resolve(target_handle) else {
                    continue;
                };
                let walking = target
                    .actor
                    .as_ref()
                    .and_then(|actor| actor.action.as_ref())
                    .is_some_and(super::actions::advances_ground);
                let flying = target.is_native_animal()
                    && super::flight::moving_airborne(&state.installed, target).unwrap_or(false);
                if !walking && !flying {
                    continue;
                }
                let Some(stamp) = ScopeStamp::read(state, observer, target) else {
                    continue;
                };
                let Some((lease, _, _)) = scope.witnessed_location(id).ok().flatten() else {
                    continue;
                };
                let Some(foot) = target.world_position() else {
                    continue;
                };
                let Some(reservation) = budget
                    .reserve(size_of::<Scope>() + 2 * size_of::<usize>() + lease.len())
                    .ok()
                else {
                    break;
                };
                let start_pose = (walking && !flying && state.installed.manifest.has_combat_fits())
                    .then(|| crate::runtime::observe_combat_pose(state, target))
                    .flatten()
                    .and_then(|pose| {
                        let storage = budget.reserve(std::mem::size_of_val(&pose)).ok()?;
                        Some((Box::new(pose), storage))
                    });
                slice.tracked.extend([handle, target_handle]);
                slice.watches.push(Watch {
                    pair: Pair {
                        observer: handle,
                        target: target_handle,
                    },
                    scope: Arc::new(Scope {
                        stamp,
                        lease: lease.to_owned(),
                        _reservation: reservation,
                    }),
                    eye,
                    target: foot,
                    target_height: target.body_profile().height,
                    start_pose,
                });
                if slice.watches.len() == MAX_PAIRS {
                    self.next_observer = index;
                    self.next_contact = (cursor + 1) % len;
                    if self.next_contact == 0 {
                        self.next_observer += 1;
                    }
                    return Some(slice);
                }
            }
        }
        self.next_observer += 1;
        self.next_contact = 0;
        (!slice.watches.is_empty()).then_some(slice)
    }

    fn issue(
        &mut self,
        state: &SimulationState,
        budget: &ByteBudget,
        retired: Vec<Pair>,
        proofs: impl IntoIterator<Item = (Pair, Arc<Published>)>,
    ) {
        let mut proofs = proofs.into_iter().peekable();
        if retired.is_empty() && proofs.peek().is_none() {
            return;
        }
        if self
            .retained
            .as_ref()
            .is_none_or(|paths| Arc::strong_count(paths) > 1)
        {
            let Some(bytes) = map_storage::<Pair, Arc<Published>>(MAX_RECENT) else {
                return;
            };
            let Ok(reservation) =
                budget.reserve(bytes + size_of::<RetainedPaths>() + 2 * size_of::<usize>())
            else {
                return;
            };
            let rows = self.retained.as_ref().map_or_else(
                || IndexMap::with_capacity(MAX_RECENT),
                |paths| {
                    let mut rows = IndexMap::with_capacity(MAX_RECENT);
                    rows.extend(
                        paths
                            .rows
                            .iter()
                            .map(|(pair, proof)| (*pair, Arc::clone(proof))),
                    );
                    rows
                },
            );
            self.retained = Some(Arc::new(RetainedPaths {
                rows,
                _reservation: reservation,
            }));
        }
        let rows = &mut Arc::get_mut(self.retained.as_mut().expect("allocated proof map"))
            .expect("private proof map")
            .rows;
        for pair in retired {
            rows.swap_remove(&pair);
        }
        let mut checked_oldest = false;
        for (pair, proof) in proofs {
            if let Some(current) = rows.get_mut(&pair) {
                *current = proof;
                continue;
            }
            if rows.len() == MAX_RECENT {
                if checked_oldest {
                    continue;
                }
                checked_oldest = true;
                // A pose cannot be forgotten while it is newer than routine
                // sight for a still-eligible contact. At saturation admit at
                // most one new record after checking the oldest one.
                let oldest = rows.iter().enumerate().min_by(|(_, (_, a)), (_, (_, b))| {
                    a.motion.end_time().total_cmp(&b.motion.end_time())
                });
                let Some((oldest, (&pair, record))) = oldest else {
                    continue;
                };
                if record.needed_for_position(state, pair) {
                    continue;
                }
                rows.swap_remove_index(oldest);
            }
            rows.insert(pair, proof);
        }
    }
}

impl WitnessSlice {
    pub(super) fn recording(&self, handle: EntityHandle) -> bool {
        self.tracked.contains(&handle)
    }
    pub(super) fn record(&mut self, handle: EntityHandle, track: Arc<ExecutedMotion>) {
        if self.recording(handle) {
            self.tracks.insert(handle, WitnessTrack::Ground(track));
        }
    }

    /// Attach an already committed straight flight leg from the flight writer.
    pub(super) fn record_flight(&mut self, handle: EntityHandle, track: Arc<ExecutedMotion>) {
        if self.recording(handle) {
            self.tracks.insert(handle, WitnessTrack::Flight(track));
        }
    }

    pub(super) fn check(
        self,
        progress: &WitnessProgress,
        core: &CoreMutation<'_>,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Option<WitnessCheck> {
        let state: &SimulationState = core.state;
        let ended_at = state.physical.header.sim_time;
        if !core.journal.meters.is_idle()
            || self.tracks.is_empty()
            || ended_at - self.started_at > MAX_SLICE_SECONDS * normal_rate(state)
        {
            return None;
        }
        let bytes = QUERIES_PER_SLICE
            * (size_of::<ConvexViewQuery>() + KNOTS_PER_HULL * size_of::<Point>())
            + MAX_PAIRS
                * (size_of::<(Pair, Arc<Published>, std::ops::Range<usize>)>() + size_of::<Pair>())
            + 3 * MAX_POINTS * size_of::<WitnessedMotionPoint>()
            + 2 * (MAX_POINTS + 1) * size_of::<Point>();
        let reservation = budget.reserve(bytes).ok()?;
        let mut result = WitnessCheck {
            query: GeometryQueries::new(binding),
            proposals: Vec::new(),
            retired: Vec::new(),
            _reservation: reservation,
        };
        let entities = &state.physical.entities;
        for watch in &self.watches {
            let Some(track) = self.tracks.get(&watch.pair.target) else {
                continue;
            };
            let Some(observer) = entities.resolve(watch.pair.observer) else {
                continue;
            };
            let Some(target) = entities.resolve(watch.pair.target) else {
                continue;
            };
            let Some(scope) = read_scope(state, &observer.id) else {
                continue;
            };
            if ScopeStamp::read(state, observer, target) != Some(watch.scope.stamp)
                || !scope
                    .witnessed_location(&target.id)
                    .ok()
                    .flatten()
                    .is_some_and(|(lease, _, _)| lease == watch.scope.lease)
            {
                result.retired.push(watch.pair);
                continue;
            }
            let Some(end_eye) = ObserverPose::read(state, observer) else {
                continue;
            };
            let Some(end) = target.world_position() else {
                continue;
            };
            let support = target.world_support().map(|(_, surface)| surface);
            if watch.target == end {
                continue;
            }
            let eye_track = match self.tracks.get(&watch.pair.observer) {
                Some(WitnessTrack::Ground(track)) => Some(track.as_ref()),
                _ => None,
            };
            let Some(eye_feet) = eye_path(&watch.eye, end_eye, eye_track) else {
                continue;
            };
            if target.body_profile().height != watch.target_height || !track.fits(watch.target, end)
            {
                continue;
            }
            let forecast = track.forecast();
            let preserve_knots = match track {
                WitnessTrack::Ground(_) => forecast.support_changed,
                WitnessTrack::Flight(_) => support.is_some(),
            };
            let sight_fraction = match track {
                // A receiver below a ledge can see the upper body throughout
                // a descent even when the ledge occludes its midpoint.
                WitnessTrack::Flight(_) if watch.target.y > end.y => BODY_UPPER_SIGHT_FRACTION,
                _ => BODY_CENTER_SIGHT_FRACTION,
            };
            let Some(proof_knots) = sight_knots(forecast) else {
                continue;
            };
            let eye_legs = eye_feet.len().saturating_sub(1).max(1);
            let target_legs = (proof_knots.len() - 1).div_ceil(KNOTS_PER_HULL - 1);
            let remaining = QUERIES_PER_SLICE - result.query.convex_views.len();
            if remaining == 0 {
                break;
            }
            if eye_legs * target_legs > remaining {
                continue;
            }
            if (watch.eye.cone > PI && watch.eye.cone < TAU)
                || !proof_knots.iter().all(|point| {
                    eye_feet.iter().copied().all(|foot| {
                        body_vision_range(foot, *point, watch.eye.radius)
                            && horizontal_cone(foot, watch.eye.heading, watch.eye.cone, *point)
                    })
                })
            {
                continue;
            }
            let Some(new) = actual_points(
                forecast,
                self.started_at,
                ended_at,
                state.installed.spatial.epsilon,
                preserve_knots,
            ) else {
                continue;
            };

            let previous = progress
                .retained
                .as_ref()
                .and_then(|paths| paths.rows.get(&watch.pair))
                .map(|previous| &previous.motion)
                .filter(|previous| {
                    previous.scope.stamp == watch.scope.stamp
                        && previous.scope.lease == watch.scope.lease
                        && previous.end().same_pose(new[0])
                });
            let cutoff = ended_at - PROVED_HISTORY_SECONDS * normal_rate(state);
            let mut points = Vec::with_capacity(MAX_POINTS * 2);
            if let Some(previous) = previous {
                let points_before = &previous.points;
                let first_kept = points_before.partition_point(|point| point.at < cutoff);
                if first_kept > 0
                    && first_kept < points_before.len()
                    && points_before[first_kept].at > cutoff
                {
                    let from = points_before[first_kept - 1];
                    let to = points_before[first_kept];
                    points.push(WitnessedMotionPoint {
                        at: cutoff,
                        protected: true,
                        point: from.position_at(to, cutoff),
                    });
                }
                points.extend(
                    points_before[first_kept.min(points_before.len() - 1)..points_before.len() - 1]
                        .iter()
                        .copied(),
                );
            }
            // Compact only real straight travel with the same rate. Support
            // transitions and stops keep their timing and terrain knots.
            for mut point in new.iter().copied() {
                if points.len() >= 2
                    && let [.., from, middle] = points.as_slice()
                    && !middle.protected
                    && middle.redundant_between(*from, point)
                {
                    points.pop();
                }
                if point.at == new[0].at
                    && previous.is_some_and(|previous| previous.end().protected)
                {
                    point.protected = true;
                }
                points.push(point);
            }
            let points = &points[points.len().saturating_sub(MAX_POINTS)..];
            let combat_pose = watch.start_pose.as_ref().and_then(|(start, _)| {
                prepare_combat_pose(state, target, **start, previous, points)
            });
            let Some(hold) = WitnessedContactMotion::reserve(
                &points[points.len() - 1..],
                support,
                Arc::clone(&watch.scope),
                None,
                budget,
            ) else {
                continue;
            };
            let Some(motion) = WitnessedContactMotion::reserve(
                points, support, Arc::clone(&watch.scope), combat_pose, budget,
            ) else {
                continue;
            };
            let Ok(reservation) = budget.reserve(size_of::<Published>() + 2 * size_of::<usize>())
            else {
                continue;
            };
            let start = result.query.convex_views.len();
            // Each hull covers every ray between this actual eye leg and
            // this target chunk, including when both travel through a turn.
            for (index, &foot) in eye_feet.iter().take(eye_legs).enumerate() {
                let from = watch.eye.eye(foot);
                let from_end = eye_feet.get(index + 1).map(|&foot| watch.eye.eye(foot));
                for offset in (0..proof_knots.len() - 1).step_by(KNOTS_PER_HULL - 1) {
                    let end = (offset + KNOTS_PER_HULL).min(proof_knots.len());
                    result.query.convex_views.push(ConvexViewQuery {
                        from,
                        from_end,
                        target: proof_knots[offset..end]
                            .iter()
                            .copied()
                            .map(|point| Point {
                                y: point.y + watch.target_height * sight_fraction,
                                ..point
                            })
                            .collect(),
                        allowance: VISITS_PER_QUERY,
                    });
                }
            }
            let range = start..result.query.convex_views.len();
            result.proposals.push((
                watch.pair,
                Arc::new(Published {
                    motion,
                    hold,
                    _reservation: reservation,
                }),
                range,
            ));
        }
        Some(result)
    }
}

/// Pair actual fitted clocks with the root span that this witness proposal
/// proves. The proposal holds the result privately until all hulls pass.
fn prepare_combat_pose(
    state: &SimulationState,
    target: &Entity,
    start: crate::runtime::CombatPoseAnchor,
    retained: Option<&Arc<WitnessedContactMotion>>,
    points: &[WitnessedMotionPoint],
) -> Option<crate::runtime::CombatPoseAnchors> {
    let current = crate::runtime::observe_combat_pose(state, target)?;
    let fit = state.installed.manifest.fit_for_body(target)?;
    let epsilon = state.installed.spatial.epsilon;
    current.align_witnessed_start(start, fit, epsilon)?;
    let minimum = (current.at - COMBAT_POSE_HISTORY_SECONDS * normal_rate(state))
        .max(points.first()?.at);
    let on_path = |mut from: crate::runtime::CombatPoseAnchor| {
        current.align_witnessed_start(from, fit, epsilon)?;
        if from.at < minimum {
            from = current.trim_witnessed_start(from, minimum, position_at(points, minimum)?);
        }
        covers_linear_span(points, [from.at, current.at], [from.origin, current.origin], epsilon)
            .then_some(from)
    };
    let earlier = retained
        .and_then(|motion| motion.combat_pose())
        .filter(|prior| prior.current == start)
        .and_then(|prior| prior.previous)
        .and_then(on_path)
        .or_else(|| on_path(start))?;
    Some(crate::runtime::CombatPoseAnchors { current, previous: Some(earlier) })
}

impl WitnessedMotionPoint {
    fn same_pose(self, other: Self) -> bool {
        self.at == other.at && self.point == other.point
    }

    fn position_at(self, to: Self, at: f64) -> Point {
        let fraction = (at - self.at) / (to.at - self.at);
        crate::spatial::interpolate(self.point, to.point, fraction)
    }

    fn redundant_between(self, from: Self, to: Self) -> bool {
        let position = from.position_at(to, self.at);
        // Absolute game-time subtraction can introduce a small roundoff.
        // Never simplify by more than the rounding bound for this exact leg.
        let rounding =
            (8.0 * f64::EPSILON * to.at.abs() * crate::spatial::distance(from.point, to.point)
                / (to.at - from.at))
                .min(1e-9);
        let same = |a: f64, b: f64| {
            (a - b).abs() <= rounding + 16.0 * f64::EPSILON * a.abs().max(b.abs()).max(1.0)
        };
        same(self.point.x, position.x)
            && same(self.point.y, position.y)
            && same(self.point.z, position.z)
    }
}

fn actual_points(
    execution: &MotionForecast,
    started_at: f64,
    ended_at: f64,
    spatial_epsilon: f64,
    preserve_knots: bool,
) -> Option<Vec<WitnessedMotionPoint>> {
    let track = &execution.track;
    let mut points: Vec<WitnessedMotionPoint> = Vec::with_capacity(track.at.len());
    for (index, (&relative, &point)) in track.at.iter().zip(&track.pose).enumerate() {
        let at = if index + 1 == track.at.len() {
            ended_at
        } else {
            (started_at + relative).min(ended_at)
        };
        if let Some(last) = points.last_mut()
            && at <= last.at
        {
            // Absolute time can round a trailing hold or a final precision
            // step together. Each actual point stays in the separate sight hull.
            if at == last.at && crate::spatial::distance(last.point, point) <= spatial_epsilon {
                last.protected |= last.point != point;
                last.point = point;
                continue;
            }
            return None;
        }
        points.push(WitnessedMotionPoint {
            at,
            point,
            protected: preserve_knots,
        });
    }
    (points.len() >= 2).then_some(points)
}

fn valid_ground_track(track: &MotionForecast, from: Point, to: Point) -> bool {
    track.exact_ground_track
        && (track.track.pose.first() == Some(&from) || track.rounded_waypoint == Some((0, from)))
        && track.track.pose.last() == Some(&to)
        && track.track.at.first() == Some(&0.0)
}

// Keep the original vertex of a rounded waypoint in the sight proof even
// when the timed display track cannot represent it separately.
fn sight_knots(forecast: &MotionForecast) -> Option<Vec<Point>> {
    let actual = &forecast.track.pose;
    if actual.len() > MAX_POINTS {
        return None;
    }
    let mut knots = Vec::with_capacity(actual.len() + 1);
    for (index, &point) in actual.iter().enumerate() {
        if let Some((_, prior)) = forecast
            .rounded_waypoint
            .filter(|(fixed, _)| *fixed == index)
        {
            knots.push(prior);
        }
        knots.push(point);
    }
    knots.dedup();
    Some(knots)
}

fn eye_path<'a>(
    before: &'a ObserverPose,
    after: ObserverPose,
    track: Option<&ExecutedMotion>,
) -> Option<Cow<'a, [Point]>> {
    if before.cone != after.cone
        || before.radius != after.radius
        || before.eye_height != after.eye_height
    {
        return None;
    }
    if before.foot == after.foot
        && before.placement_revision == after.placement_revision
        && (before.heading == after.heading || before.cone >= TAU)
    {
        return Some(Cow::Borrowed(std::slice::from_ref(&before.foot)));
    }
    // Moving eyes need a committed ground track. A changing directional
    // field of view remains ineligible because its intermediate headings
    // do not belong to that position track.
    let track = &track?.forecast;
    if before.cone < TAU || !valid_ground_track(track, before.foot, after.foot) {
        return None;
    }
    sight_knots(track).map(Cow::Owned)
}

impl WitnessCheck {
    pub(super) fn settle(
        self,
        state: &SimulationState,
        progress: &mut WitnessProgress,
        answer: Option<GeometryAnswers>,
        budget: &ByteBudget,
    ) {
        let proofs = answer
            .as_ref()
            .filter(|answer| self.query.validate_answers(answer).is_ok());
        crate::profile_count!(WITNESSED_QUERIES, self.query.convex_views.len() as u64);
        crate::profile_count!(
            WITNESSED_VISITS,
            proofs.map_or(0, |answer| {
                answer
                    .convex_views
                    .iter()
                    .map(|result| result.visited)
                    .sum()
            })
        );
        let proved = self
            .proposals
            .into_iter()
            .filter_map(|(pair, path, range)| {
                let answer = proofs?;
                let clear = range.into_iter().all(|index| {
                    let result = &answer.convex_views[index];
                    result.visited <= self.query.convex_views[index].allowance
                        && result.complete
                        && result.clear
                        && result.blocking_vertices.is_none()
                });
                if clear {
                    crate::profile_count!(WITNESSED_PROVED, 1);
                }
                clear.then_some((pair, path))
            });
        progress.issue(state, budget, self.retired, proved);
    }
}
