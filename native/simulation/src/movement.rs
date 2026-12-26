//! Native supported-path execution and its derived occupied-body candidates.
//! Rapier remains the physical intersection owner; these records select ordered
//! bodies and preserve the existing movement/stop-search continuation.

use crate::host::{ByteBudget, ByteReservation, CapacityError};
use crate::state::{BodyProfile, Bounds, Entity, EntityHandle, EntityStore, Point, SurfacePoint};
use crate::status::StatusEffectPolicy;
use std::collections::{BTreeMap, BTreeSet};
use std::mem::size_of;
mod advance;
pub(crate) use advance::clear_people as clear_construction_space;
mod residency;
pub(crate) use advance::{MoveAdvanceAnswer, MoveAdvanceCursor, MoveAdvanceStep};
mod execution;
mod steering;
mod traffic;
pub(crate) use traffic::PreparedGroundMotion;
pub(crate) mod work_rate;
pub(crate) mod evasion;
pub(crate) mod follow;
pub(crate) use execution::{MotionOperation, MotionStep};
pub(crate) use execution::error as execution_error;
mod clearance;
pub(crate) use clearance::{CompletedPathClearance, PathClearanceCursor, PathClearanceStep};

const BODY_CELL_SIZE: f64 = 8.0;
pub(crate) const FACING_TRAVEL_THRESHOLD: f64 = 1e-8;

/// Facing follows a horizontal travel leg. Vertical-only movement and
/// rounding-sized steps retain the previous facing.
pub(crate) fn travel_heading(from: Point, to: Point, previous: f64) -> f64 {
    let dx = to.x - from.x;
    let dz = to.z - from.z;
    if dx.hypot(dz) > FACING_TRAVEL_THRESHOLD {
        crate::spatial::atan2(dx, dz)
    } else {
        previous
    }
}

#[derive(Debug)]
pub(crate) enum MovementError {
    Work(crate::work::WorkError),
    Capacity,
    UnsupportedFamily,
    MissingEntity,
    MissingAction,
    InvalidAnswer,
    InvalidPath,
    Stale,
}

impl From<crate::work::WorkError> for MovementError {
    fn from(error: crate::work::WorkError) -> Self {
        Self::Work(error)
    }
}

struct BodyPoint {
    handle: EntityHandle,
    position: Point,
    extent: f64,
    order: String,
}

/// Disposable foot bins derived from canonical membership/placement/body. The
/// physical writer refreshes only changed IDs, including after private rollback.
pub(crate) struct BodyIndex {
    // Physical root membership also includes inactive participants. It is a
    // separate count from collidable/observable bodies for host work admission.
    roots: BTreeSet<String>,
    points: BTreeMap<String, BodyPoint>,
    cells: BTreeMap<(i64, i64, i64), BTreeSet<String>>,
    extents: BTreeMap<u64, usize>,
    local_poses: BTreeMap<String, bool>,
    strings: usize,
    storage: crate::host::ResidentReservation,
    budget: crate::host::ByteBudget,
}
fn cell(point: Point) -> (i64, i64, i64) {
    (
        (point.x / BODY_CELL_SIZE).floor() as i64,
        (point.y / BODY_CELL_SIZE).floor() as i64,
        (point.z / BODY_CELL_SIZE).floor() as i64,
    )
}

struct CellBounds {
    low: (i64, i64, i64),
    high: (i64, i64, i64),
}
impl CellBounds {
    fn around(origin: Point, radius: f64) -> Self {
        Self {
            low: cell(Point {
                x: origin.x - radius,
                y: origin.y - radius,
                z: origin.z - radius,
            }),
            high: cell(Point {
                x: origin.x + radius,
                y: origin.y + radius,
                z: origin.z + radius,
            }),
        }
    }
    fn contains(&self, key: (i64, i64, i64)) -> bool {
        let Self { low, high } = self;
        key.0 >= low.0
            && key.0 <= high.0
            && key.1 >= low.1
            && key.1 <= high.1
            && key.2 >= low.2
            && key.2 <= high.2
    }
    fn volume(&self) -> f64 {
        let Self { low, high } = self;
        (high.0 as f64 - low.0 as f64 + 1.0)
            * (high.1 as f64 - low.1 as f64 + 1.0)
            * (high.2 as f64 - low.2 as f64 + 1.0)
    }
    fn visit<'a, E>(
        &self,
        cells: &'a BTreeMap<(i64, i64, i64), BTreeSet<String>>,
        mut visit: impl FnMut(&'a BTreeSet<String>) -> Result<(), E>,
    ) -> Result<(), E> {
        if self.volume() > cells.len() as f64 {
            for (key, ids) in cells {
                if self.contains(*key) {
                    visit(ids)?;
                }
            }
        } else {
            for x in self.low.0..=self.high.0 {
                for y in self.low.1..=self.high.1 {
                    for z in self.low.2..=self.high.2 {
                        if let Some(ids) = cells.get(&(x, y, z)) {
                            visit(ids)?;
                        }
                    }
                }
            }
        }
        Ok(())
    }
}

impl BodyIndex {
    pub(crate) fn root_count(&self) -> u64 {
        self.roots.len() as u64
    }
    pub(crate) fn maximum_extent(&self) -> f64 {
        self.extents
            .last_key_value()
            .map_or(0.0, |(bits, _)| f64::from_bits(*bits))
    }
    fn visit_candidates<'a>(
        &'a self,
        origin: Point,
        radius: f64,
        visit: impl FnMut(&'a str, &'a BodyPoint),
    ) {
        Self::visit_cells(&self.cells, &self.points, origin, radius, visit);
    }
    fn visit_cells<'a>(
        cells: &'a BTreeMap<(i64, i64, i64), BTreeSet<String>>,
        points: &'a BTreeMap<String, BodyPoint>,
        origin: Point,
        radius: f64,
        mut visit: impl FnMut(&'a str, &'a BodyPoint),
    ) {
        let Ok(()) = CellBounds::around(origin, radius).visit(cells, |ids| {
            for id in ids {
                if let Some((id, point)) = points.get_key_value(id) {
                    visit(id, point);
                }
            }
            Ok::<_, std::convert::Infallible>(())
        });
    }

    /// Visit intersecting resident cells once. Charge each bucket before its
    /// bodies are examined, including the cost of probes that found no bucket.
    fn visit_metered<'a, E: From<crate::work::WorkError>>(
        &'a self,
        origin: Point,
        radius: f64,
        meters: &mut crate::work::WorkMeters,
        mut visit: impl FnMut(&'a str, &'a BodyPoint) -> Result<(), E>,
    ) -> Result<(), E> {
        use crate::work::WorkUnit;
        let bounds = CellBounds::around(origin, radius);
        let probes = bounds.volume().min(self.cells.len() as f64) as u64;
        meters.charge(&[(WorkUnit::Tests, probes)])?;
        bounds.visit(&self.cells, |ids| {
            meters.charge(&[(WorkUnit::Candidates, ids.len() as u64)])?;
            for id in ids {
                if let Some((id, body)) = self.points.get_key_value(id) {
                    visit(id, body)?;
                }
            }
            Ok(())
        })
    }

    /// Visit resident feet in intersecting grid cells without allocating or
    /// sorting a neighbour list. Charge probes even when a cell is empty.
    pub(crate) fn visit_ground_neighbours<E: From<crate::work::WorkError>>(
        &self,
        origin: Point,
        radius: f64,
        meters: &mut crate::work::WorkMeters,
        mut visit: impl FnMut(EntityHandle) -> Result<(), E>,
    ) -> Result<(), E> {
        self.visit_metered(origin, radius, meters, |_, body| visit(body.handle))
    }
    pub(crate) fn local_pose_ids(&self) -> impl Iterator<Item = (&str, bool)> {
        self.local_poses.iter().map(|(id, dirty)| (id.as_str(), *dirty))
    }
    pub(crate) fn has_local_poses(&self) -> bool {
        !self.local_poses.is_empty()
    }
    pub(crate) fn clean_local_pose(&mut self, id: &str) {
        if let Some(dirty) = self.local_poses.get_mut(id) {
            *dirty = false;
        }
    }
    /// A displaced blocker can enable expansion from its old neighborhood as
    /// well as change clearance in its new one. Keep the standing envelope
    /// for indexing so a contracted body never shrinks this wakeup bound.
    fn wake_local_poses(&mut self, center: Point, extent: f64, excluded: Option<&str>) {
        let radius = extent + self.maximum_extent();
        let poses = &mut self.local_poses;
        Self::visit_cells(&self.cells, &self.points, center, radius, |id, _| {
            if Some(id) != excluded && let Some(dirty) = poses.get_mut(id) {
                *dirty = true;
            }
        });
    }
    /// Exact selected envelope size and bytes needed to copy its IDs, without
    /// allocating a candidate vector or visiting unrelated bodies.
    pub(crate) fn candidate_capacity(&self, origin: Point, radius: f64) -> (usize, usize) {
        let mut count = 0;
        let mut bytes = 0;
        self.visit_candidates(origin, radius, |id, _| {
            count += 1;
            bytes += id.len();
        });
        (count, bytes)
    }
    pub(crate) fn candidates(&self, origin: Point, radius: f64) -> Vec<(&str, EntityHandle)> {
        let mut found = Vec::new();
        self.visit_candidates(origin, radius, |id, point| found.push((id, point)));
        Self::ordered_candidates(found)
    }
    fn ordered_candidates<'a>(
        mut found: Vec<(&'a str, &BodyPoint)>,
    ) -> Vec<(&'a str, EntityHandle)> {
        found.sort_unstable_by(|(_, a), (_, b)| a.order.cmp(&b.order));
        found
            .into_iter()
            .map(|(id, point)| (id, point.handle))
            .collect()
    }
    /// Test the resident broad phase without sorting or cloning a candidate
    /// list. The caller checks the exact physical overlap of each candidate.
    pub(crate) fn any_body(
        &self,
        origin: Point,
        radius: f64,
        mut test: impl FnMut(EntityHandle) -> bool,
    ) -> bool {
        let mut found = false;
        self.visit_candidates(origin, radius, |_, entry| {
            if !found {
                found = test(entry.handle);
            }
        });
        found
    }
    /// Look up a unique set of requested IDs twice: first to fund the exact
    /// admitted subset, then to order that subset without walking other bodies
    /// in the envelope. The caller holds the returned charge while it uses the
    /// borrowed IDs to prepare the actual detector request.
    pub(crate) fn requested_candidates<'a, 'ids>(
        &'a self,
        origin: Point,
        radius: f64,
        ids: impl Iterator<Item = &'ids str> + Clone,
        budget: &ByteBudget,
    ) -> Result<(ByteReservation, Vec<&'a str>), CapacityError> {
        let bounds = CellBounds::around(origin, radius);
        let selected = ids.filter_map(|id| {
            let (id, point) = self.points.get_key_value(id)?;
            // Refresh stores the point and its cell entry together, including
            // on rollback. This is the broad query's cell test, not a new range rule.
            bounds
                .contains(cell(point.position))
                .then_some((id.as_str(), point.order.as_str()))
        });
        let count = selected.clone().count();
        let reservation = budget.reserve(
            count
                .checked_mul(size_of::<(&str, &str)>() + size_of::<&str>())
                .ok_or(CapacityError)?,
        )?;
        let mut ordered = Vec::new();
        ordered
            .try_reserve_exact(count)
            .map_err(|_| CapacityError)?;
        ordered.extend(selected);
        // The entity store rejects duplicate ordering labels on installation.
        // Ordered insertion and relabeling preserve their uniqueness.
        ordered.sort_unstable_by_key(|&(_, order)| order);
        let mut targets = Vec::new();
        targets
            .try_reserve_exact(count)
            .map_err(|_| CapacityError)?;
        targets.extend(ordered.into_iter().map(|(id, _)| id));
        Ok((reservation, targets))
    }
    pub(crate) fn candidates_metered(
        &self,
        origin: Point,
        radius: f64,
        meters: &mut crate::work::WorkMeters,
    ) -> Result<Vec<(&str, EntityHandle)>, crate::work::WorkError> {
        let mut found = Vec::new();
        self.visit_metered(origin, radius, meters, |id, point| {
            found.push((id, point));
            Ok::<_, crate::work::WorkError>(())
        })?;
        Ok(Self::ordered_candidates(found))
    }
}

/// For a target whose current pose has just been seen. A remembered
/// observation must supply its own recorded dimensions and heading instead.
pub(crate) fn observed_occupancy(
    target: &Entity,
    policy: &StatusEffectPolicy,
) -> Result<Option<Bounds>, MovementError> {
    let Some(shape) = observed_shape(target, policy)? else {
        return Ok(None);
    };
    let foot = target.world_position().ok_or(MovementError::MissingEntity)?;
    Ok(Some(shape.at(foot, target.spatial.heading)))
}

/// A current sighting lets Follow compare pose at a common foot, separately
/// from how far the subject has moved since the route was requested.
pub(crate) fn observed_shape(
    target: &Entity,
    policy: &StatusEffectPolicy,
) -> Result<Option<OccupiedShape>, MovementError> {
    (target.actor.is_some() && target.actively_participates())
        .then(|| OccupiedShape::of(target, policy))
        .transpose()
}

/// The occupied box uses the current shape, including an admitted local pose.
pub(crate) fn body_space(
    entity: &Entity,
    policy: &StatusEffectPolicy,
) -> Result<Bounds, MovementError> {
    let point = entity
        .world_position()
        .ok_or(MovementError::MissingEntity)?;
    Ok(OccupiedShape::of(entity, policy)?.at(point, entity.spatial.heading))
}

/// Keep the occupied shape for a motion interval whose pose cannot change.
/// Its axis-aligned box may still change when a horizontal body turns.
#[derive(Clone, Copy)]
pub(crate) struct OccupiedShape {
    radius: f64,
    height: f64,
    pub(crate) horizontal: bool,
}

impl OccupiedShape {
    pub(crate) fn from_dimensions(radius: f64, height: f64, horizontal: bool) -> Self {
        Self {
            radius,
            height,
            horizontal,
        }
    }

    pub(crate) fn of(entity: &Entity, policy: &StatusEffectPolicy) -> Result<Self, MovementError> {
        let profile = entity.actual_extent();
        let states = entity.status_effects.as_ref();
        if states.is_some_and(|s| s.values().any(|state| state.contribution.is_some())) {
            return Err(MovementError::UnsupportedFamily);
        }
        let horizontal = states.is_some_and(|states| policy.definitions.iter().any(|definition| {
            definition.presentation.as_ref().is_some_and(|p| p.pose.as_deref() == Some("horizontal"))
                && states.get(&definition.id).is_some_and(|s| s.active)
        }));
        Ok(Self::from_dimensions(profile.radius, profile.height, horizontal))
    }

    pub(crate) fn at(self, foot: Point, heading: f64) -> Bounds {
        let (x, z, height) = if self.horizontal {
            let (s, c) = heading.sin_cos();
            let length = self.height * 0.5;
            (
                c.abs() * self.radius + s.abs() * length,
                s.abs() * self.radius + c.abs() * length,
                2. * self.radius,
            )
        } else {
            (self.radius, self.radius, self.height)
        };
        Bounds {
            min: Point {
                x: foot.x - x,
                y: foot.y,
                z: foot.z - z,
            },
            max: Point {
                x: foot.x + x,
                y: foot.y + height,
                z: foot.z + z,
            },
        }
    }
}

pub(crate) struct OccupiedSweep {
    pub from: Point,
    pub furthest: Point,
    pub body: BodyProfile,
    pub bounds: Vec<Bounds>,
    _reservation: crate::host::ByteReservation,
}
impl OccupiedSweep {
    pub(crate) fn into_shape(self) -> (BodyProfile, Vec<Bounds>, ByteReservation) {
        (self.body, self.bounds, self._reservation)
    }
    pub(crate) fn prepare(
        index: &BodyIndex,
        entities: &EntityStore,
        policy: &StatusEffectPolicy,
        actor: &Entity,
        from: Point,
        furthest: Point,
        budget: &crate::host::ByteBudget,
        meters: &mut crate::work::WorkMeters,
    ) -> Result<Self, MovementError> {
        let _profile = actor.spatial.soft_footprint.is_some()
            .then(|| budget.reserve(actor.ordinary_body_profile().id.len()))
            .transpose()
            .map_err(|_| MovementError::Capacity)?;
        let body = actor.travel_body_profile();
        Self::prepare_profile(index, entities, policy, actor, &body, from, furthest, budget, meters)
    }

    /// Body candidates use their actual shapes. The proposed moving or
    /// stationary envelope belongs to the caller's admitted transition.
    pub(crate) fn prepare_profile(
        index: &BodyIndex,
        entities: &EntityStore,
        policy: &StatusEffectPolicy,
        actor: &Entity,
        profile: &BodyProfile,
        from: Point,
        furthest: Point,
        budget: &crate::host::ByteBudget,
        meters: &mut crate::work::WorkMeters,
    ) -> Result<Self, MovementError> {
        Self::prepare_filtered(
            index,
            entities,
            policy,
            actor,
            profile,
            from,
            furthest,
            budget,
            meters,
            |_| false,
        )
    }

    /// Visit resident cells once along a supported leg, charging candidates
    /// and retaining only ordered bounds that can meet the travel shape.
    /// Exclude only bodies covered by another check for this cut. The returned
    /// guard owns the retained bounds until the sweep is released.
    pub(crate) fn prepare_filtered(
        index: &BodyIndex,
        entities: &EntityStore,
        policy: &StatusEffectPolicy,
        actor: &Entity,
        profile: &BodyProfile,
        from: Point,
        furthest: Point,
        budget: &ByteBudget,
        meters: &mut crate::work::WorkMeters,
        exclude: impl Fn(EntityHandle) -> bool,
    ) -> Result<Self, MovementError> {
        let mut reservation = budget
            .reserve(std::mem::size_of::<Self>() + profile.id.len())
            .map_err(|_| MovementError::Capacity)?;
        let body = profile.clone();
        let radius =
            distance(from, furthest) + body.radius.max(body.height) + index.maximum_extent();
        let mut candidates: Vec<(&str, Bounds)> = Vec::new();
        let base_bytes = reservation.bytes();
        index.visit_metered(from, radius, meters, |id, point| {
            if id == actor.id || exclude(point.handle) {
                return Ok(());
            }
            let other = entities.resolve(point.handle).ok_or(MovementError::Stale)?;
            if other.actor.is_some() && other.actively_participates() {
                let occupied = body_space(other, policy)?;
                if !crate::geometry::ground_sweep::disjoint_box(&occupied, from, furthest, &body) {
                    if candidates.len() == candidates.capacity() {
                        let extra = candidates.capacity().max(1);
                        let bytes = extra
                            .checked_add(candidates.len())
                            .and_then(|n| n.checked_mul(size_of::<(&str, Bounds)>()))
                            .and_then(|n| n.checked_add(base_bytes))
                            .ok_or(MovementError::Capacity)?;
                        reservation
                            .resize(bytes)
                            .map_err(|_| MovementError::Capacity)?;
                        candidates
                            .try_reserve_exact(extra)
                            .map_err(|_| MovementError::Capacity)?;
                    }
                    candidates.push((point.order.as_str(), occupied));
                }
            }
            Ok::<_, MovementError>(())
        })?;
        // First-hit consumers charge the tested prefix. Keep the original
        // unique entity ordering while sorting only possible contacts.
        candidates.sort_unstable_by(|a, b| a.0.cmp(b.0));
        let mut bounds = Vec::new();
        if !candidates.is_empty() {
            let bytes = candidates
                .len()
                .checked_mul(size_of::<Bounds>())
                .ok_or(MovementError::Capacity)?;
            reservation
                .resize(
                    reservation
                        .bytes()
                        .checked_add(bytes)
                        .ok_or(MovementError::Capacity)?,
                )
                .map_err(|_| MovementError::Capacity)?;
            bounds
                .try_reserve_exact(candidates.len())
                .map_err(|_| MovementError::Capacity)?;
            bounds.extend(candidates.into_iter().map(|(_, bounds)| bounds));
            reservation
                .resize(base_bytes + bytes)
                .map_err(|_| MovementError::Capacity)?;
        }
        Ok(Self {
            from,
            furthest,
            body,
            bounds,
            _reservation: reservation,
        })
    }
}

use crate::spatial::{distance, interpolate};

#[derive(Clone, Copy, Debug)]
pub(crate) enum MotionQuestion {
    Walk,
    SteeringWall,
    SlideLine,
    OccupiedClear,
    OccupiedFirstContact,
}
#[derive(Clone, Copy, Debug)]
enum Probe {
    Full,
    BracketLow { candidate: i64, attempt: u8 },
    BracketHigh { candidate: i64, attempt: u8 },
    Binary { remaining: u8, fraction: f64 },
}
#[derive(Clone, Copy, Debug)]
enum Phase {
    Next,
    Walk(Probe),
    Bodies(Probe),
    Contact,
    SlideLine,
    Done(bool),
}

/// A private path operation may wait on the physical provider, but its consumed
/// prefix is applied only once through the canonical placement/action owners.
/// The cursor owns just this route, never a shadow actor or writable world.
pub(crate) struct MotionCursor {
    pub actor: EntityHandle,
    pub action_id: Option<String>,
    pub(crate) courtesy_leg: bool,
    pub path: Vec<SurfacePoint>,
    pub position: SurfacePoint,
    pub heading: f64,
    pub steps: u64,
    pub consumed_points: usize,
    pub travelled: f64,
    body: BodyProfile,
    // One unit is one metre of level, neutral travel at the interval's base
    // pace. A hunt's remaining range is a separate physical distance.
    remaining: f64,
    range_left: f64,
    grid: Option<std::sync::Arc<crate::geometry::travel::TravelGrid>>,
    rate: f64,
    ends_interval: bool,
    seconds_per_unit: f64,
    elapsed: f64,
    interval: f64,
    fixed_rate: bool,
    wetness_rate: f64,
    wetness: f64,
    occupied: bool,
    territory: Option<(Point, f64)>,
    epsilon: f64,
    phase: Phase,
    start: SurfacePoint,
    next: SurfacePoint,
    full_waypoint: bool,
    delta: f64,
    low: f64,
    high: f64,
    pending_to: SurfacePoint,
    preview: Option<MotionPreview>,
    steering: Option<steering::SteeringTravel>,
    ground_trace: Option<traffic::GroundTrace>,
    body_blocked: bool,
}
#[derive(Debug, serde::Serialize)]
pub(crate) struct MotionTrack {
    pub at: Vec<f64>,
    pub pose: Vec<Point>,
}
struct MotionPreview {
    forecast: bool,
    seconds: f64,
    track: MotionTrack,
    exact: bool,
    support_changed: bool,
    knot_limit: Option<usize>,
    rounded_waypoint: Option<(usize, Point)>,
    reservation: crate::host::ByteReservation,
}
impl MotionPreview {
    fn push(&mut self, at: f64, point: Point) -> Result<(), MovementError> {
        let len = self.track.at.len();
        if self.knot_limit == Some(len) {
            self.exact = false;
            return Ok(());
        }
        // Terrain boundaries and wall contacts can introduce extra timed
        // knots after the waypoint list is funded. Grow both arrays together.
        if len == self.track.at.capacity() {
            let extra = self.knot_limit.map_or(len, |limit| len.min(limit - len));
            let bytes = extra
                .checked_mul(size_of::<Point>() + size_of::<f64>())
                .and_then(|n| n.checked_add(self.reservation.bytes()))
                .ok_or(MovementError::Capacity)?;
            if self.reservation.resize(bytes).is_err() {
                if self.knot_limit.is_none() {
                    return Err(MovementError::Capacity);
                }
                self.knot_limit = Some(len);
                self.exact = false;
                return Ok(());
            }
            self.track.at.reserve_exact(extra);
            self.track.pose.reserve_exact(extra);
        }
        self.track.at.push(at);
        self.track.pose.push(point);
        Ok(())
    }
}
pub(crate) struct MotionForecast {
    pub track: MotionTrack,
    pub complete: bool,
    pub exact_ground_track: bool,
    pub support_changed: bool,
    pub rounded_waypoint: Option<(usize, Point)>,
    pub reservation: crate::host::ByteReservation,
}

impl MotionCursor {
    pub(crate) fn start(
        actor: EntityHandle,
        entity: &Entity,
        path: Vec<SurfacePoint>,
        action_id: Option<&str>,
        distance_budget: f64,
        occupied: bool,
        epsilon: f64,
    ) -> Result<Self, MovementError> {
        if entity.spatial.flight.is_some() {
            return Err(MovementError::UnsupportedFamily);
        }
        let position = entity
            .supported_position()
            .ok_or(MovementError::InvalidPath)?;
        if action_id.is_some_and(|id| {
            entity
                .actor
                .as_ref()
                .and_then(|actor| actor.action.as_ref())
                .map(|action| action.id.as_str())
                != Some(id)
        }) {
            return Err(MovementError::MissingAction);
        }
        Ok(Self {
            actor,
            action_id: action_id.map(str::to_owned),
            courtesy_leg: false,
            path,
            position: position.clone(),
            heading: entity.spatial.heading,
            steps: 0,
            consumed_points: 0,
            travelled: 0.0,
            body: entity.travel_body_profile().into_owned(),
            remaining: distance_budget,
            grid: None,
            rate: 1.,
            seconds_per_unit: 0.,
            elapsed: 0.,
            interval: 0.,
            fixed_rate: false,
            wetness_rate: 0.,
            wetness: 0.,
            ends_interval: false,
            range_left: entity
                .threat
                .as_ref()
                .and_then(|threat| threat.remaining_pursuit_distance())
                .unwrap_or(f64::INFINITY),
            occupied,
            territory: entity
                .threat
                .as_ref()
                .filter(|threat| threat.progress.mode.chases())
                .map(|threat| (threat.policy.home.point(), threat.policy.territory_radius)),
            epsilon,
            phase: Phase::Next,
            start: position.clone(),
            next: position.clone(),
            full_waypoint: false,
            delta: 0.0,
            low: 0.0,
            high: 1.0,
            pending_to: position,
            preview: None,
            steering: None,
            ground_trace: None,
            body_blocked: false,
        })
    }
    /// Same path reader, with source event-time samples and no canonical write.
    /// Capacity remains attached to the forecast while another mover uses it.
    pub(crate) fn start_forecast(
        actor: EntityHandle,
        entity: &Entity,
        path: Vec<SurfacePoint>,
        distance_budget: f64,
        seconds: f64,
        occupied: bool,
        epsilon: f64,
        budget: &crate::host::ByteBudget,
    ) -> Result<Self, MovementError> {
        if !seconds.is_finite() || seconds < 0.0 {
            return Err(MovementError::InvalidPath);
        }
        let point = entity
            .supported_position()
            .ok_or(MovementError::InvalidPath)?;
        let count = path
            .len()
            .checked_add(2)
            .ok_or(MovementError::InvalidPath)?;
        let bytes = count
            .checked_mul(std::mem::size_of::<Point>() + std::mem::size_of::<f64>())
            .and_then(|n| n.checked_add(path.capacity() * std::mem::size_of::<SurfacePoint>()))
            .and_then(|n| {
                n.checked_add(path.iter().map(|p| p.surface_id.capacity()).sum::<usize>())
            })
            .and_then(|n| {
                n.checked_add(
                    std::mem::size_of::<Self>()
                        + point.surface_id.len() * 5
                        + entity.spatial.body.id.len()
                        + entity
                            .actor
                            .as_ref()
                            .and_then(|a| a.action.as_ref())
                            .map_or(0, |a| a.id.len()),
                )
            })
            .ok_or(MovementError::InvalidPath)?;
        let reservation = budget.reserve(bytes).map_err(|_| MovementError::Capacity)?;
        let mut cursor = Self::start(
            actor,
            entity,
            path,
            None,
            distance_budget,
            occupied,
            epsilon,
        )?;
        let mut at = Vec::with_capacity(count);
        let mut pose = Vec::with_capacity(count);
        at.push(0.0);
        pose.push(point.point());
        cursor.set_clock(seconds, distance_budget);
        cursor.preview = Some(MotionPreview {
            forecast: true,
            exact: true,
            support_changed: false,
            knot_limit: None,
            rounded_waypoint: None,
            seconds,
            track: MotionTrack { at, pose },
            reservation,
        });
        Ok(cursor)
    }
    /// Track the genuinely committed ground path for a currently aimed
    /// subject. The existing path writer still owns every position change.
    pub(crate) fn record_execution(
        &mut self,
        seconds: f64,
        distance_budget: f64,
        knot_limit: Option<usize>,
        budget: &crate::host::ByteBudget,
    ) -> Result<(), MovementError> {
        if !seconds.is_finite() || seconds <= 0.0 || !distance_budget.is_finite()
            || distance_budget < 0.0 || self.preview.is_some() || self.steps != 0
            || knot_limit.is_some_and(|limit| limit < 2)
        {
            return Err(MovementError::InvalidPath);
        }
        let count = self.path.len().checked_add(2).ok_or(MovementError::Capacity)?;
        let count = knot_limit.map_or(count, |limit| count.min(limit));
        let bytes = count
            .checked_mul(std::mem::size_of::<Point>() + std::mem::size_of::<f64>())
            .and_then(|bytes| bytes.checked_add(std::mem::size_of::<MotionPreview>()))
            .ok_or(MovementError::Capacity)?;
        let reservation = budget.reserve(bytes).map_err(|_| MovementError::Capacity)?;
        let mut at = Vec::with_capacity(count);
        let mut pose = Vec::with_capacity(count);
        at.push(0.0);
        pose.push(self.position.point());
        self.preview = Some(MotionPreview {
            forecast: false,
            seconds,
            exact: true,
            support_changed: false,
            knot_limit,
            rounded_waypoint: None,
            track: MotionTrack { at, pose }, reservation,
        });
        Ok(())
    }

    /// A sub-skin correction at continued body contact is still the same wait.
    /// A clear step, even a short key tap, always counts as forward progress.
    pub(crate) fn progressed_from_wait(&self) -> bool {
        self.consumed_points > 0
            || (self.travelled > 0.0
                && (!self.body_blocked
                    || self.travelled > crate::geometry::ground_sweep::SKIN / 2.0))
    }

    pub(crate) fn is_forecast(&self) -> bool {
        self.preview.as_ref().is_some_and(|track| track.forecast)
    }

    pub(crate) fn take_motion_track(&mut self) -> Result<Option<MotionForecast>, MovementError> {
        let Some(mut preview) = self.preview.take() else {
            return Ok(None);
        };
        let complete = self.result().ok_or(MovementError::InvalidAnswer)?;
        if preview
            .track
            .at
            .last()
            .is_some_and(|at| *at < preview.seconds)
            || preview.track.at.len() == 1
        {
            let last = *preview.track.pose.last().ok_or(MovementError::InvalidAnswer)?;
            preview.push(preview.seconds, last)?;
        }
        Ok(Some(MotionForecast {
            track: preview.track,
            complete,
            exact_ground_track: preview.exact,
            support_changed: preview.support_changed,
            rounded_waypoint: preview.rounded_waypoint,
            reservation: preview.reservation,
        }))
    }
    pub(crate) fn body(&self) -> &BodyProfile {
        &self.body
    }
    fn set_clock(&mut self, seconds: f64, budget: f64) {
        self.interval = seconds;
        self.seconds_per_unit = if budget > 0. { seconds / budget } else { 0. };
    }

    fn max_rate(&self) -> f64 {
        self.grid.as_ref().map_or(1., |g| g.max_factor())
    }

    /// Bound the lookup by the time still available, then stop at the first
    /// actual rate change. Contacts can shorten that span before it is charged.
    fn next_span(&mut self) -> Option<()> {
        let point = self.path.get(self.consumed_points)?;
        self.start = self.position.clone();
        let from = self.start.point();
        let to = point.point();
        let length = distance(from, to);
        let tangent = self.steering.map_or(1., |s| s.speed_scale());
        let reach = length
            .min(self.range_left)
            .min(self.remaining * tangent * self.max_rate());
        if length > 0. && reach <= 0. {
            return None;
        }
        let mut end = reach;
        self.rate = tangent;
        if let Some(grid) = &self.grid
            && length > 0.
        {
            let limit = if reach < length {
                interpolate(from, to, reach / length)
            } else {
                to
            };
            grid.visit(&self.start.surface_id, from, limit, |_, hi, footing| {
                self.rate = tangent * if self.fixed_rate { 1. } else { footing.factor };
                self.wetness_rate = footing.wetness_per_second;
                end = reach * hi;
                false
            });
        }
        let funded = self.remaining * self.rate;
        self.delta = end.min(funded);
        self.ends_interval = self.delta >= funded || self.delta >= self.range_left;
        self.full_waypoint = self.delta >= length;
        self.next = if self.full_waypoint {
            point.clone()
        } else {
            let p = interpolate(from, to, self.delta / length);
            if p == from {
                return None;
            }
            if p == to {
                self.full_waypoint = true;
                point.clone()
            } else {
                SurfacePoint {
                    x: p.x,
                    y: p.y,
                    z: p.z,
                    surface_id: self.start.surface_id.clone(),
                }
            }
        };
        Some(())
    }

    pub(crate) fn question(&mut self) -> Option<(MotionQuestion, SurfacePoint, SurfacePoint)> {
        loop {
            match self.phase {
                Phase::Next => {
                    if self.next_span().is_none() {
                        self.phase = Phase::Done(true);
                        continue;
                    }
                    self.pending_to = self.next.clone();
                    self.phase = Phase::Walk(Probe::Full);
                }
                Phase::Walk(_) => {
                    if self.territory.is_some_and(|(home, radius)| {
                        (home.x - self.pending_to.x).hypot(home.z - self.pending_to.z) > radius
                    }) {
                        if self.answer_clear(false).is_err() {
                            self.phase = Phase::Done(false);
                        }
                        continue;
                    }
                    let kind = if matches!(self.phase, Phase::Walk(Probe::Full))
                        && self.checks_steering_wall()
                    {
                        MotionQuestion::SteeringWall
                    } else {
                        MotionQuestion::Walk
                    };
                    return Some((kind, self.start.clone(), self.pending_to.clone()));
                }
                Phase::Bodies(_) => {
                    return Some((
                        MotionQuestion::OccupiedClear,
                        self.start.clone(),
                        self.pending_to.clone(),
                    ));
                }
                Phase::Contact => {
                    return Some((
                        MotionQuestion::OccupiedFirstContact,
                        self.start.clone(),
                        self.next.clone(),
                    ));
                }
                Phase::SlideLine => return Some((
                    MotionQuestion::SlideLine,
                    self.position.clone(),
                    self.pending_to.clone(),
                )),
                Phase::Done(_) => return None,
            }
        }
    }
    pub(crate) fn answer_clear(&mut self, clear: bool) -> Result<(), MovementError> {
        if !clear {
            match self.phase {
                Phase::Walk(_) => self.body_blocked = false,
                Phase::Bodies(_) => self.body_blocked = true,
                _ => (),
            }
        }
        match self.phase {
            Phase::Walk(probe) if clear && self.occupied && self.delta > self.epsilon => {
                self.phase = Phase::Bodies(probe);
                Ok(())
            }
            // Source's `canWalkSegment && bodies.clear` never prepares body
            // contact when the static query already rejected the full segment.
            Phase::Walk(Probe::Full) if !clear && self.occupied && self.delta > self.epsilon => {
                self.low = 0.0;
                self.high = 1.0;
                self.binary(16)
            }
            Phase::Walk(probe) | Phase::Bodies(probe) => self.probe_answer(probe, clear),
            _ => Err(MovementError::InvalidAnswer),
        }
    }
    pub(crate) fn answer_contact(&mut self, contact: Option<f64>) -> Result<(), MovementError> {
        if !matches!(self.phase, Phase::Contact)
            || contact.is_some_and(|f| !f.is_finite() || !(0.0..=1.0).contains(&f))
        {
            return Err(MovementError::InvalidAnswer);
        }
        if let Some(contact) = contact.filter(|_| self.start.surface_id == self.next.surface_id) {
            let candidate = (contact * 65536.0).floor().min(65535.0) as i64;
            self.bracket(candidate, 0)
        } else {
            self.binary(16)
        }
    }
    fn set_probe(&mut self, fraction: f64, probe: Probe) {
        let point = interpolate(self.start.point(), self.next.point(), fraction);
        self.pending_to = SurfacePoint {
            x: point.x,
            y: point.y,
            z: point.z,
            surface_id: self.start.surface_id.clone(),
        };
        self.phase = Phase::Walk(probe);
    }
    fn bracket(&mut self, candidate: i64, attempt: u8) -> Result<(), MovementError> {
        if candidate < 0 || attempt >= 2 {
            return self.binary(16);
        }
        if candidate == 0 {
            self.set_probe(1.0 / 65536.0, Probe::BracketHigh { candidate, attempt });
        } else {
            self.set_probe(
                candidate as f64 / 65536.0,
                Probe::BracketLow { candidate, attempt },
            );
        }
        Ok(())
    }
    fn binary(&mut self, remaining: u8) -> Result<(), MovementError> {
        if remaining == 0 {
            if self.low > 0.0 {
                let point = interpolate(self.start.point(), self.next.point(), self.low);
                let support = self.start.surface_id.clone();
                self.move_to(point, support)?;
            }
            self.phase = Phase::Done(false);
        } else {
            let fraction = (self.low + self.high) / 2.0;
            self.set_probe(
                fraction,
                Probe::Binary {
                    remaining,
                    fraction,
                },
            );
        }
        Ok(())
    }
    fn probe_answer(&mut self, probe: Probe, clear: bool) -> Result<(), MovementError> {
        match probe {
            Probe::Full if clear => {
                let point = self.next.point();
                let support = self.next.surface_id.clone();
                self.move_to(point, support)?;
                if self.finish_wall_contact() {
                    return Ok(());
                }
                if self.full_waypoint {
                    self.consumed_points += 1;
                }
                if self.ends_interval {
                    self.remaining = 0.;
                }
                self.phase = Phase::Next;
                Ok(())
            }
            Probe::Full if self.delta <= self.epsilon => {
                self.phase = Phase::Done(false);
                Ok(())
            }
            Probe::Full if self.occupied => {
                self.low = 0.0;
                self.high = 1.0;
                self.phase = Phase::Contact;
                Ok(())
            }
            Probe::Full => {
                self.phase = Phase::Done(false);
                Ok(())
            }
            Probe::BracketLow { candidate, attempt } if clear => {
                let upper = (candidate + 1) as f64 / 65536.0;
                if upper == 1.0 {
                    self.low = candidate as f64 / 65536.0;
                    self.binary(0)
                } else {
                    self.set_probe(upper, Probe::BracketHigh { candidate, attempt });
                    Ok(())
                }
            }
            Probe::BracketHigh { candidate, .. } if !clear => {
                self.low = candidate as f64 / 65536.0;
                self.binary(0)
            }
            Probe::BracketLow { candidate, attempt }
            | Probe::BracketHigh { candidate, attempt } => self.bracket(candidate - 1, attempt + 1),
            Probe::Binary {
                remaining,
                fraction,
            } => {
                if clear {
                    self.low = fraction
                } else {
                    self.high = fraction
                }
                self.binary(remaining - 1)
            }
        }
    }
    fn move_to(&mut self, point: Point, support: String) -> Result<(), MovementError> {
        let from = self.position.point();
        let support_changed = support != self.position.surface_id;
        self.heading = travel_heading(from, point, self.heading);
        if point != from || support != self.position.surface_id {
            let metres = distance(from, point);
            let cost = (metres / self.rate).min(self.remaining);
            self.remaining -= cost;
            self.range_left = (self.range_left - metres).max(0.);
            let dt = cost * self.seconds_per_unit;
            self.elapsed += dt;
            self.wetness += dt * self.wetness_rate;
            self.travelled += metres;
            self.steps += 1;
        }
        self.position = SurfacePoint {
            x: point.x,
            y: point.y,
            z: point.z,
            surface_id: support,
        };
        if let Some(trace) = &mut self.ground_trace {
            let reached =
                self.full_waypoint && self.path.get(self.consumed_points) == Some(&self.position);
            trace.push(
                &self.position,
                self.heading,
                self.steps,
                self.consumed_points + usize::from(reached),
                self.travelled,
                self.elapsed,
                self.wetness,
            )?;
        }
        if let Some(preview) = &mut self.preview {
            preview.support_changed |= support_changed;
            if self.seconds_per_unit > 0. {
                let at = self.elapsed.min(preview.seconds);
                if at > *preview.track.at.last().expect("initial motion sample") {
                    preview.push(at, self.position.point())?;
                } else {
                    let index = preview.track.pose.len() - 1;
                    let last = &mut preview.track.pose[index];
                    let point = self.position.point();
                    if *last != point {
                        // Exhausted travel may finish a canonical waypoint
                        // within the existing physical precision. Preserve its
                        // earlier foot for sight even if the times coincide.
                        if self.full_waypoint && self.delta <= self.epsilon
                            && distance(*last, point) <= self.epsilon
                            && preview.rounded_waypoint.is_none()
                        {
                            preview.rounded_waypoint = Some((index, *last));
                        } else {
                            preview.exact = false;
                        }
                    }
                    *last = point;
                }
            }
        }
        Ok(())
    }
    /// Include any time standing at the actual end of the checked prefix.
    pub(crate) fn ground_wetness(&self) -> f64 {
        let rest = (self.interval - self.elapsed).max(0.);
        self.wetness
            + if rest > 0. {
                self.grid.as_ref().map_or(0., |grid| {
                    grid.at(&self.position.surface_id, self.position.point())
                        .wetness_per_second
                        * rest
                })
            } else {
                0.
            }
    }
    pub(crate) fn result(&self) -> Option<bool> {
        if let Phase::Done(result) = self.phase {
            Some(result)
        } else {
            None
        }
    }
}
