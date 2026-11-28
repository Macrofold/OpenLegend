//! Bounded presentation trial for one receiving life and one ground mover.
//! See docs/projects/unreal-engine-5-migration-movement.md.

use crate::execution::{CoreMutation, ExecutionError};
use crate::geometry::{ConvexViewQuery, GeometryAnswers, GeometryBinding, GeometryQueries};
use crate::host::{ByteBudget, ByteReservation};
use crate::movement::MotionForecast;
use crate::reception::{
    BODY_CENTER_SIGHT_FRACTION, CurrentBodyReadScope, body_vision_range, horizontal_cone,
    vision_parameters,
};
use crate::simulation::SimulationState;
use crate::spatial::{distance, interpolate};
use crate::state::{Entity, EntityHandle, Placement, Point};
use std::f64::consts::{PI, TAU};
use std::mem::size_of;
use std::sync::Arc;

#[derive(Clone, Copy, Debug, PartialEq, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct WitnessedContactMotion {
    pub from: Point,
    pub to: Point,
    pub started_at: f64,
    pub ended_at: f64,
}

#[derive(Clone, Copy)]
pub(crate) struct WitnessPair {
    observer: EntityHandle,
    subject: EntityHandle,
}

pub(crate) struct WitnessTrial {
    pub pair: WitnessPair,
    pub progress: WitnessProgress,
}

#[derive(Clone, Default)]
pub(crate) struct WitnessProgress {
    pending: Option<Leg>,
    proved: Option<Leg>,
}

#[derive(Clone)]
struct Leg {
    scope: Arc<Scope>,
    motion: WitnessedContactMotion,
    knots: GroundKnots,
}

#[derive(Clone, Copy)]
struct GroundKnots {
    points: [Point; MAX_GROUND_KNOTS],
    used: usize,
}

struct Scope {
    stamp: Stamp,
    lease: String,
    support: String,
    _reservation: ByteReservation,
}

#[derive(Clone, Copy, PartialEq)]
struct Stamp {
    eye: Point,
    feet: Point,
    heading: f64,
    radius: f64,
    cone: f64,
    height: f64,
    geometry: u64,
    privacy: u64,
    observer_revision: u64,
    observer_life: u64,
    target_life: u64,
    target_continuity: Option<u64>,
}

pub(super) struct SliceWitness {
    scope: Arc<Scope>,
    from: Point,
    started_at: f64,
}

pub(super) struct WitnessCheck {
    leg: Leg,
    pub query: GeometryQueries,
    _reservation: ByteReservation,
}

// Upper bounds on extra work and replay age, confined to the local trial.
const MAX_SIGHT_VISITS: u64 = 128;
const MAX_REAL_SECONDS: f64 = 0.125;
// A single convex visibility query accepts up to four target positions.
const MAX_GROUND_KNOTS: usize = 4;

impl GroundKnots {
    fn new(from: Point) -> Self {
        Self {
            points: [from; MAX_GROUND_KNOTS],
            used: 1,
        }
    }

    fn push(&mut self, point: Point) -> Option<()> {
        if self.points[self.used - 1] != point {
            *self.points.get_mut(self.used)? = point;
            self.used += 1;
        }
        Some(())
    }

    fn points(&self) -> &[Point] {
        &self.points[..self.used]
    }
}

fn grounded(entity: &Entity) -> bool {
    entity.actively_participates()
        && entity.actor.as_ref().is_some_and(|actor| actor.alive)
        && entity.spatial.flight.is_none()
        && entity.spatial.fall_velocity.is_none()
        && entity.spatial.local_pose.is_none()
}

fn read_point<'a>(
    state: &'a SimulationState,
    observer: &str,
    subject: &str,
) -> Option<(&'a str, Point, f64)> {
    CurrentBodyReadScope::prepare(
        &state.reception,
        &state.physical.entities,
        &state.installed,
        &state.experience,
        &crate::worlds::InstalledEvidenceMeaning,
        observer,
    )
    .ok()??
    .witnessed_location(subject)
    .ok()
    .flatten()
}

fn maximum_age(state: &SimulationState) -> f64 {
    state
        .installed
        .content
        .time_policy
        .normal_game_seconds_per_second
        * MAX_REAL_SECONDS
}

impl WitnessTrial {
    pub(crate) fn new(
        state: &SimulationState,
        observer: &str,
        subject: &str,
    ) -> Result<Self, ExecutionError> {
        let entities = &state.physical.entities;
        let observer_handle = entities
            .handle(observer)
            .ok_or(ExecutionError::MissingActor)?;
        let subject_handle = entities
            .handle(subject)
            .ok_or(ExecutionError::MissingActor)?;
        if observer_handle == subject_handle
            || !entities
                .resolve(observer_handle)
                .and_then(|entity| entity.actor.as_ref())
                .is_some_and(|actor| actor.controller == "player")
            || !entities
                .resolve(subject_handle)
                .is_some_and(Entity::is_native_animal)
        {
            return Err(ExecutionError::UnsupportedFamily);
        }
        Ok(Self {
            pair: WitnessPair {
                observer: observer_handle,
                subject: subject_handle,
            },
            progress: WitnessProgress::default(),
        })
    }

    pub(crate) fn current<'a>(
        &self,
        state: &'a SimulationState,
        observer_id: &str,
        budget: &ByteBudget,
    ) -> Option<(&'a str, WitnessedContactMotion)> {
        let leg = self.progress.proved.as_ref()?;
        let (observer, subject) = self.pair.entities(state)?;
        if observer.id != observer_id
            || state.physical.header.sim_time - leg.motion.ended_at > maximum_age(state)
            || !leg.scope.matches(state, observer, subject, budget)
            || read_point(state, observer_id, &subject.id)?
                != (leg.scope.lease.as_str(), leg.motion.to, leg.motion.ended_at)
        {
            return None;
        }
        Some((&subject.id, leg.motion))
    }
}

impl WitnessPair {
    pub(super) fn subject(self) -> EntityHandle {
        self.subject
    }

    fn entities(self, state: &SimulationState) -> Option<(&Entity, &Entity)> {
        let entities = &state.physical.entities;
        Some((
            entities.resolve(self.observer)?,
            entities.resolve(self.subject)?,
        ))
    }

    pub(super) fn start(
        self,
        state: &SimulationState,
        progress: &mut WitnessProgress,
        budget: &ByteBudget,
    ) -> Option<SliceWitness> {
        let pending = progress.pending.take();
        let (observer, subject) = self.entities(state)?;
        let (from, support) = subject.world_support()?;
        let started_at = state.physical.header.sim_time;
        let (lease, observed, measured_at) = read_point(state, &observer.id, &subject.id)?;
        let stamp = Stamp::read(state, observer, subject, budget)?;
        let scope = if let Some(pending) = pending.filter(|pending| {
            pending.motion.to == from
                && pending.motion.ended_at == started_at
                && pending.scope.stamp == stamp
                && pending.scope.support == support
                && pending.scope.lease == lease
        }) {
            let scope = Arc::clone(&pending.scope);
            progress.pending = Some(pending);
            scope
        } else {
            if observed != from || measured_at != started_at {
                return None;
            }
            let bytes = (size_of::<Scope>() + 2 * size_of::<usize>())
                .checked_add(lease.len())?
                .checked_add(support.len())?;
            Arc::new(Scope {
                _reservation: budget.reserve(bytes).ok()?,
                stamp,
                lease: lease.to_owned(),
                support: support.to_owned(),
            })
        };
        Some(SliceWitness {
            scope,
            from,
            started_at,
        })
    }

    pub(super) fn executed(
        self,
        state: &SimulationState,
        progress: &mut WitnessProgress,
        seed: Option<SliceWitness>,
        execution: Option<MotionForecast>,
        budget: &ByteBudget,
    ) {
        let previous = progress.pending.take();
        progress.pending = (|| {
            let seed = seed?;
            let execution = execution?;
            let (observer, subject) = self.entities(state)?;
            if !execution.complete
                || !execution.exact_ground_track
                || !seed.scope.matches(state, observer, subject, budget)
            {
                return None;
            }
            let (to, _) = subject.world_support()?;
            let ended_at = state.physical.header.sim_time;
            let duration = *execution.track.at.last()?;
            let track = &execution.track;
            if seed.from == to
                || track.pose.first() != Some(&seed.from)
                || track.pose.last() != Some(&to)
                || track
                    .pose
                    .iter()
                    .zip(&track.at)
                    .any(|(point, at)| !straight_point(seed.from, to, *at / duration, *point, 0.0))
            {
                return None;
            }
            let (from, started_at, mut knots) = if let Some(previous) = previous {
                let earlier = previous.motion;
                // A join uses differences of absolute clock values. Allow the
                // cancellation error at that clock magnitude and local speed.
                let elapsed = ended_at - earlier.started_at;
                let rounding = (8.0 * f64::EPSILON * ended_at.abs() * distance(earlier.from, to)
                    / elapsed)
                    .min(1e-8);
                if !straight_point(
                    earlier.from,
                    to,
                    (seed.started_at - earlier.started_at) / elapsed,
                    seed.from,
                    rounding,
                ) {
                    return None;
                }
                (earlier.from, earlier.started_at, previous.knots)
            } else {
                (seed.from, seed.started_at, GroundKnots::new(seed.from))
            };
            for point in &track.pose {
                knots.push(*point)?;
            }
            let stamp = seed.scope.stamp;
            // Range is a ball. A partial horizontal cone is accepted only
            // when convex, so its endpoints suffice over the straight leg.
            if ended_at - started_at > maximum_age(state)
                || !(stamp.cone <= PI || stamp.cone >= TAU)
                || knots.points().iter().any(|point| {
                    !body_vision_range(stamp.feet, *point, stamp.radius)
                        || !horizontal_cone(stamp.feet, stamp.heading, stamp.cone, *point)
                })
            {
                return None;
            }
            Some(Leg {
                scope: seed.scope,
                motion: WitnessedContactMotion {
                    from,
                    to,
                    started_at,
                    ended_at,
                },
                knots,
            })
        })();
    }
}

// Account only for differences from the order of floating-point arithmetic.
fn straight_point(from: Point, to: Point, fraction: f64, measured: Point, rounding: f64) -> bool {
    let expected = interpolate(from, to, fraction);
    let equal = |a: f64, b: f64| {
        (a - b).abs() <= rounding + 16.0 * f64::EPSILON * a.abs().max(b.abs()).max(1.0)
    };
    equal(expected.x, measured.x) && equal(expected.y, measured.y) && equal(expected.z, measured.z)
}

impl Stamp {
    fn read(
        state: &SimulationState,
        observer: &Entity,
        subject: &Entity,
        budget: &ByteBudget,
    ) -> Option<Self> {
        if !grounded(observer) || !grounded(subject) {
            return None;
        }
        if matches!(
            subject.assembly.as_deref(),
            Some(crate::assembly::Assembly::Boundary { .. })
        ) || state
            .installed
            .capabilities
            .capability_blocked(Some(observer), "perception")
            .ok()?
        {
            return None;
        }
        let Some(Placement::World {
            position: feet,
            revision,
            ..
        }) = &observer.placement
        else {
            return None;
        };
        let Some(Placement::World {
            motion_continuity_revision,
            ..
        }) = &subject.placement
        else {
            return None;
        };
        // This helper funds the exact Entity::body_profile used by SightBatch.
        let eye_height = crate::status::effective_body_profile(observer, budget)
            .ok()?
            .eye_height;
        let height = crate::status::effective_body_profile(subject, budget)
            .ok()?
            .height;
        let vision = vision_parameters(&state.installed, observer);
        Some(Self {
            eye: Point {
                y: feet.y + eye_height,
                ..*feet
            },
            feet: *feet,
            heading: observer.spatial.heading,
            radius: vision.radius,
            cone: vision.field_of_view,
            height,
            geometry: state.geometry_revision(),
            privacy: state
                .experience
                .actor(&observer.id)
                .map_or(0, |actor| actor.privacy.revision()),
            observer_revision: *revision,
            observer_life: observer.physical_life()?,
            target_life: subject.physical_life()?,
            target_continuity: *motion_continuity_revision,
        })
    }
}

impl Scope {
    fn matches(
        &self,
        state: &SimulationState,
        observer: &Entity,
        subject: &Entity,
        budget: &ByteBudget,
    ) -> bool {
        subject
            .world_support()
            .is_some_and(|(_, surface)| surface == self.support)
            && Stamp::read(state, observer, subject, budget) == Some(self.stamp)
    }
}

impl WitnessProgress {
    pub(super) fn check(
        &mut self,
        pair: WitnessPair,
        core: &mut CoreMutation<'_>,
        budget: &ByteBudget,
        binding: impl FnOnce(&mut CoreMutation<'_>) -> Result<GeometryBinding, ExecutionError>,
    ) -> Option<WitnessCheck> {
        let (observer, subject) = pair.entities(core.state)?;
        let leg = self.pending.as_ref()?;
        let (lease, point, measured_at) = read_point(core.state, &observer.id, &subject.id)?;
        if lease != leg.scope.lease || measured_at > leg.motion.ended_at {
            self.pending = None;
            return None;
        }
        if point != leg.motion.to || measured_at != leg.motion.ended_at {
            return None;
        }
        let leg = self.pending.take()?;
        if !leg.scope.matches(core.state, observer, subject, budget) {
            return None;
        }
        // Optional observation work runs after gameplay settles. It owns a
        // small independent visit allowance and never spends a gameplay meter.
        if !core.journal.meters.is_idle() {
            return None;
        }
        let reservation = budget
            .reserve(
                size_of::<WitnessCheck>()
                    + size_of::<ConvexViewQuery>()
                    + leg.knots.used * size_of::<Point>(),
            )
            .ok()?;
        let mut query = GeometryQueries::new(binding(core).ok()?);
        let middle = |point: Point| Point {
            y: point.y + leg.scope.stamp.height * BODY_CENTER_SIGHT_FRACTION,
            ..point
        };
        // The hull contains every sight ray to the actual path knots,
        // including any accepted floating-point deviation from the chord.
        query.convex_views.push(ConvexViewQuery {
            from: leg.scope.stamp.eye,
            target: leg.knots.points().iter().copied().map(middle).collect(),
            allowance: MAX_SIGHT_VISITS,
        });
        Some(WitnessCheck {
            leg,
            query,
            _reservation: reservation,
        })
    }
}

impl WitnessCheck {
    pub(super) fn settle(self, progress: &mut WitnessProgress, answer: GeometryAnswers) {
        if self.query.validate_answers(&answer).is_err() {
            return;
        }
        let result = &answer.convex_views[0];
        if result.visited <= self.query.convex_views[0].allowance
            && result.complete
            && result.clear
            && result.blocking_vertices.is_none()
        {
            progress.proved = Some(self.leg);
        }
    }
}
