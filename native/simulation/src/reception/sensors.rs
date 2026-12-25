//! Physical detector preparation for one unchanged native phase. Geometry is
//! requested once as finite data; answers never grant identity or private facts.
//!
//! Sight distance has two readings. `vision_parameters` is what these eyes could do in
//! clear air: enough to ask whether someone can see at all, or to gather candidates that a
//! `SightBatch` then judges. `current_vision` includes the weather and is the only distance
//! that may decide what is seen. Weather shortens sight and never lengthens it, so clear-air
//! candidates always include everyone who can see.

use super::{AcousticDirection, Elevation, ObserverLife, SenseDefinition};
use crate::geometry::{GeometryAnswers, GeometryBinding, GeometryQueries, SightRay};
use crate::host::{ByteBudget, ByteReservation};
use crate::simulation::{InstalledWorld, PhysicalState};
use crate::state::{Entity, Point};
use std::mem::size_of;

#[derive(Debug)]
pub(crate) enum SensorError {
    Capacity,
    MissingObserver,
    PhysicalPosition,
    UnsupportedFamily,
    Capability,
    Geometry,
}

#[derive(Clone, Copy)]
pub(crate) struct VisionParameters {
    pub radius: f64,
    pub field_of_view: f64,
}

impl VisionParameters {
    /// Eyes that see only this `sight_share` of their distance in clear air.
    pub(crate) fn shortened(self, share: f64) -> Self {
        Self {
            radius: self.radius * share,
            ..self
        }
    }
}

pub(crate) const BODY_UPPER_SIGHT_FRACTION: f64 = 0.85;
pub(crate) const BODY_CENTER_SIGHT_FRACTION: f64 = 0.5;

pub(crate) fn body_vision_range(from: Point, position: Point, radius: f64) -> bool {
    let squared = (from.x - position.x).powi(2)
        + (from.y - position.y).powi(2)
        + (from.z - position.z).powi(2);
    squared <= radius.powi(2)
}

/// Manifest order decides the first detector of each family. Actor bindings
/// filter that order; the order of IDs in an actor's list is not a priority.
pub(crate) fn selected_senses<'a>(
    installed: &'a InstalledWorld,
    observer: &'a Entity,
) -> impl Iterator<Item = &'a SenseDefinition> + 'a {
    let bindings = observer
        .actor
        .as_ref()
        .and_then(|actor| actor.senses.as_deref())
        .unwrap_or(&installed.default_senses);
    installed
        .senses
        .values()
        .filter(move |definition| bindings.iter().any(|id| id == definition.value().id()))
        .map(|definition| definition.value())
}

/// These eyes in clear air. Compare a distance with `current_vision` instead.
pub(crate) fn vision_parameters(installed: &InstalledWorld, observer: &Entity) -> VisionParameters {
    selected_senses(installed, observer)
        .find_map(|sense| match sense {
            SenseDefinition::VisionGeometry {
                radius,
                field_of_view_radians,
                ..
            } => Some(VisionParameters {
                radius: *radius,
                field_of_view: field_of_view_radians.unwrap_or(2.0 * std::f64::consts::PI),
            }),
            _ => None,
        })
        .unwrap_or(VisionParameters {
            radius: 0.0,
            field_of_view: 2.0 * std::f64::consts::PI,
        })
}

/// Share of clear-air sight distance left at this game time, the same for every body in the
/// world. It changes only on the climate's own step, so one time slice has one value. Each
/// call reads the sky again: call it once per batch, never once per candidate.
pub(crate) fn sight_share(installed: &InstalledWorld, at: f64) -> f64 {
    installed
        .retained
        .climate
        .as_ref()
        .map_or(1.0, |climate| climate.sight_share(at))
}

/// What these eyes can make out at this game time. Pass the time of the scene being judged,
/// which is the state's own `sim_time` everywhere a live body looks.
pub(crate) fn current_vision(
    installed: &InstalledWorld,
    observer: &Entity,
    at: f64,
) -> VisionParameters {
    vision_parameters(installed, observer).shortened(sight_share(installed, at))
}

/// Add the range and cone boundaries for a point and a receiver moving along
/// one linear segment. The caller supplies any occlusion cuts separately.
pub(crate) fn moving_point_sight_cuts(
    feet: [Point; 2],
    heading: f64,
    ray: &crate::geometry::SightSweepQuery,
    vision: VisionParameters,
    cuts: &mut Vec<f64>,
) {
    let relative = |point: Point, receiver: Point| Point {
        x: point.x - receiver.x,
        y: point.y - receiver.y,
        z: point.z - receiver.z,
    };
    let from = relative(ray.point_from, feet[0]);
    let to = relative(ray.point_to, feet[1]);
    let delta = relative(to, from);
    let dot = |a: Point, b: Point| a.x * b.x + a.y * b.y + a.z * b.z;
    let inside = |fraction: &f64| *fraction > 0.0 && *fraction < 1.0;
    cuts.extend(
        crate::spatial::quadratic_roots(
            dot(delta, delta),
            2.0 * dot(from, delta),
            dot(from, from) - vision.radius * vision.radius,
        )
        .into_iter()
        .flatten()
        .filter(inside),
    );
    if vision.field_of_view < std::f64::consts::TAU {
        let zero = Point {
            x: 0.0,
            y: 0.0,
            z: 0.0,
        };
        crate::spatial::cone_roots(zero, from, to, heading, vision.field_of_view, cuts);
        let (x, z) = heading.sin_cos();
        let crossing = -(x * from.x + z * from.z) / (x * delta.x + z * delta.z);
        if inside(&crossing) {
            cuts.push(crossing);
        }
    }
    cuts.extend([0.0, 1.0]);
}

pub(crate) fn hearing_floor(installed: &InstalledWorld, observer: &Entity) -> Option<f64> {
    selected_senses(installed, observer).find_map(|sense| match sense {
        SenseDefinition::HearingDb {
            hearing_floor_db_spl,
            ..
        } => Some(*hearing_floor_db_spl),
        _ => None,
    })
}

#[derive(Debug)]
pub(crate) struct RoutineSightPolicy {
    pub key: String,
    pub mode: super::SightTiming,
    pub seconds: Option<f64>,
    pub detail_seconds: Option<f64>,
}
pub(crate) struct RoutineContactPolicy {
    pub key: String,
    pub mode: super::ContactTiming,
    pub seconds: Option<f64>,
}

fn routine_family_key(installed: &InstalledWorld, observer: &Entity, family: &str) -> String {
    let bindings = observer
        .actor
        .as_ref()
        .and_then(|actor| actor.senses.as_deref())
        .unwrap_or(&installed.default_senses);
    let mut canonical = String::from("[");
    let mut first = true;
    for definition in installed.senses.values().filter(|definition| {
        bindings.iter().any(|id| id == definition.value().id())
            && definition.value().implementation() == family
    }) {
        if !first {
            canonical.push(',');
        }
        first = false;
        canonical.push_str(definition.canonical());
    }
    canonical.push(']');
    crate::encoding::content_label(&canonical)
}

pub(crate) fn routine_sight_policy(
    installed: &InstalledWorld,
    observer: &Entity,
) -> Option<RoutineSightPolicy> {
    let bindings = observer
        .actor
        .as_ref()
        .and_then(|actor| actor.senses.as_deref())
        .unwrap_or(&installed.default_senses);
    let mut selected = installed
        .senses
        .values()
        .filter(|definition| bindings.iter().any(|id| id == definition.value().id()))
        .filter(|definition| matches!(definition.value(), SenseDefinition::VisionGeometry { .. }));
    let first = selected.next()?;
    let SenseDefinition::VisionGeometry {
        routine_timing,
        sample_seconds,
        detail_sample_seconds,
        ..
    } = first.value()
    else {
        unreachable!("Selected vision family")
    };
    // Each immutable definition already retains its exact source canonicalJson
    // body. Array composition preserves manifest order without another object
    // collation implementation or a body/signature approximation.
    Some(RoutineSightPolicy {
        key: routine_family_key(installed, observer, "vision-geometry-v1"),
        mode: *routine_timing,
        seconds: *sample_seconds,
        detail_seconds: *detail_sample_seconds,
    })
}
pub(crate) fn routine_contact_policy(
    installed: &InstalledWorld,
    observer: &Entity,
) -> Option<RoutineContactPolicy> {
    let SenseDefinition::BodyContact {
        awareness_timing,
        sample_seconds,
        ..
    } = selected_senses(installed, observer)
        .find(|sense| matches!(sense, SenseDefinition::BodyContact { .. }))?
    else {
        unreachable!("Selected contact family")
    };
    Some(RoutineContactPolicy {
        key: routine_family_key(installed, observer, "body-contact-v1"),
        mode: *awareness_timing,
        seconds: *sample_seconds,
    })
}

pub fn horizontal_cone(origin: Point, heading: f64, radians: f64, point: Point) -> bool {
    if radians >= 2.0 * std::f64::consts::PI {
        return true;
    }
    let x = heading.sin();
    let z = heading.cos();
    let edge = (radians / 2.0).cos();
    let dx = point.x - origin.x;
    let dz = point.z - origin.z;
    let length = dx.hypot(dz);
    let rounding = 8.0 * f64::EPSILON * (dx.abs() + dz.abs() + length);
    dx * x + dz * z + rounding >= edge * length
}

fn extent_samples(bounds: &crate::state::Bounds, eye: Point) -> [Point; 7] {
    let min = bounds.min;
    let max = bounds.max;
    let middle = Point {
        x: (min.x + max.x) * 0.5,
        y: (min.y + max.y) * 0.5,
        z: (min.z + max.z) * 0.5,
    };
    [
        Point {
            x: eye.x.clamp(min.x, max.x),
            y: eye.y.clamp(min.y, max.y),
            z: eye.z.clamp(min.z, max.z),
        },
        Point { x: min.x, ..middle },
        Point { x: max.x, ..middle },
        Point { y: min.y, ..middle },
        Point { y: max.y, ..middle },
        Point { z: min.z, ..middle },
        Point { z: max.z, ..middle },
    ]
}

fn in_view(from: Point, heading: f64, vision: VisionParameters, point: Point) -> bool {
    (from.x - point.x).powi(2) + (from.y - point.y).powi(2) + (from.z - point.z).powi(2)
        <= vision.radius.powi(2)
        && horizontal_cone(from, heading, vision.field_of_view, point)
}

/// Admission for a silhouette point uses the actor's ordinary vision cone and
/// sense capability. The geometry owner still answers its occlusion query.
pub(crate) fn point_sight_ray(
    installed: &InstalledWorld, observer: &Entity, point: Point, at: f64,
) -> Result<Option<SightRay>, SensorError> {
    let enabled = observer.actively_participates()
        && !installed.capabilities.capability_blocked(Some(observer), "perception")
            .map_err(|_| SensorError::Capability)?;
    let Some(from) = observer.world_position().filter(|_| enabled) else { return Ok(None); };
    let view = current_vision(installed, observer, at);
    Ok((view.radius > 0.0 && in_view(from, observer.spatial.heading, view, point)).then(|| SightRay {
        from: Point { y: from.y + observer.body_profile().eye_height, ..from },
        to: point,
    }))
}

#[derive(Debug)]
enum SightDecision {
    Known(bool),
    Rays { first: usize, count: usize },
}

#[derive(Debug)]
struct SightCheck {
    target_id: String,
    decision: SightDecision,
}

/// The reservation follows the physical request and its selected ID results.
/// It is not released while a returned product still owns the Vec allocation.
pub(crate) struct SightBatch {
    observer: ObserverLife,
    queries: GeometryQueries,
    checks: Vec<SightCheck>,
    point: Option<SightDecision>,
    reservation: ByteReservation,
}

pub(crate) struct SightResults {
    observer: ObserverLife,
    binding: GeometryBinding,
    checks: Vec<SightCheck>,
    point_seen: Option<bool>,
    _reservation: ByteReservation,
}

impl SightBatch {
    pub(crate) fn prepare(
        physical: &PhysicalState,
        installed: &InstalledWorld,
        observer_id: &str,
        targets: &[&str],
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, SensorError> {
        Self::prepare_with_point(
            physical,
            installed,
            observer_id,
            targets,
            None,
            binding,
            budget,
        )
    }

    /// The same current vision cut may contain bodies and one exact point.
    /// The point adds a single occlusion test and never grants a body contact.
    pub(crate) fn prepare_with_point(
        physical: &PhysicalState,
        installed: &InstalledWorld,
        observer_id: &str,
        targets: &[&str],
        point: Option<Point>,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, SensorError> {
        let observer = physical
            .entities
            .get(observer_id)
            .ok_or(SensorError::MissingObserver)?;
        let enabled = observer.actively_participates()
            && !installed
                .capabilities
                .capability_blocked(Some(observer), "perception")
                .map_err(|_| SensorError::Capability)?;
        let vision = current_vision(installed, observer, physical.header.sim_time);
        let from = observer.world_position();
        let boundary_shapes = |id: &str| {
            physical.structures.as_ref().and_then(|scene| {
                let root = physical.entities.get(id)?.assembly.as_deref()?;
                matches!(root, crate::assembly::Assembly::Boundary { .. }).then(|| scene.root(id))
            })
        };
        // A boundary's pivot may be outside the cone while its near end is in sight.
        // Admit at most the nearest point and six face centres per actual solid piece.
        let point_count = usize::from(point.is_some());
        let ray_capacity = if physical.structures.is_none() {
            targets
                .len()
                .checked_mul(3)
                .and_then(|n| n.checked_add(point_count))
        } else {
            targets
                .iter()
                .try_fold(point_count, |n, id| match boundary_shapes(id) {
                    None => n.checked_add(3),
                    Some(solids) => solids.iter().try_fold(n, |n, solid| {
                        n.checked_add(7usize.checked_mul(solid.boxes.as_ref().map_or(1, Vec::len))?)
                    }),
                })
        }
        .ok_or(SensorError::Capacity)?;
        let id_bytes = targets
            .iter()
            .try_fold(0_usize, |total, id| total.checked_add(id.len()))
            .ok_or(SensorError::Capacity)?;
        let bytes = size_of::<SightBatch>()
            .checked_add(observer_id.len())
            .ok_or(SensorError::Capacity)?
            .checked_add(
                targets
                    .len()
                    .checked_mul(size_of::<SightCheck>())
                    .ok_or(SensorError::Capacity)?,
            )
            .and_then(|bytes| bytes.checked_add(ray_capacity.checked_mul(size_of::<SightRay>())?))
            .and_then(|bytes| bytes.checked_add(id_bytes))
            .ok_or(SensorError::Capacity)?;
        let mut reservation = budget.reserve(bytes).map_err(|_| SensorError::Capacity)?;
        let mut queries = GeometryQueries::new(binding);
        queries
            .sight
            .try_reserve_exact(ray_capacity)
            .map_err(|_| SensorError::Capacity)?;
        let mut checks = Vec::new();
        checks
            .try_reserve_exact(targets.len())
            .map_err(|_| SensorError::Capacity)?;
        for target_id in targets {
            let decision = match physical.entities.get(target_id) {
                None => SightDecision::Known(false),
                Some(target)
                    if !enabled || !target.actively_participates() || vision.radius <= 0.0 =>
                {
                    SightDecision::Known(false)
                }
                Some(target) => {
                    let from = from.ok_or(SensorError::PhysicalPosition)?;
                    let eye = Point {
                        y: from.y + observer.body_profile().eye_height,
                        ..from
                    };
                    if let Some(solids) = boundary_shapes(target_id) {
                        let first = queries.sight.len();
                        for solid in solids {
                            for bounds in solid
                                .boxes
                                .as_deref()
                                .unwrap_or(std::slice::from_ref(&solid.bounds))
                            {
                                for sample in extent_samples(bounds, eye) {
                                    if in_view(from, observer.spatial.heading, vision, sample) {
                                        queries.sight.push(SightRay {
                                            from: eye,
                                            to: sample,
                                        });
                                    }
                                }
                            }
                        }
                        checks.push(SightCheck {
                            target_id: (*target_id).to_owned(),
                            decision: SightDecision::Rays {
                                first,
                                count: queries.sight.len() - first,
                            },
                        });
                        continue;
                    }
                    let position = target
                        .world_position()
                        .ok_or(SensorError::PhysicalPosition)?;
                    if !body_vision_range(from, position, vision.radius) {
                        SightDecision::Known(false)
                    } else if target.id == observer.id {
                        SightDecision::Known(true)
                    } else if !horizontal_cone(
                        from,
                        observer.spatial.heading,
                        vision.field_of_view,
                        position,
                    ) {
                        SightDecision::Known(false)
                    } else {
                        let first = queries.sight.len();
                        let height = target.body_profile().height;
                        for fraction in [BODY_UPPER_SIGHT_FRACTION, BODY_CENTER_SIGHT_FRACTION, 0.15] {
                            queries.sight.push(SightRay {
                                from: eye,
                                to: Point {
                                    y: position.y + height * fraction,
                                    ..position
                                },
                            });
                        }
                        SightDecision::Rays { first, count: 3 }
                    }
                }
            };
            checks.push(SightCheck {
                target_id: (*target_id).to_owned(),
                decision,
            });
        }
        let point = if let Some(position) = point {
            if !enabled || vision.radius <= 0.0 {
                Some(SightDecision::Known(false))
            } else {
                let from = from.ok_or(SensorError::PhysicalPosition)?;
                if !in_view(from, observer.spatial.heading, vision, position) {
                    Some(SightDecision::Known(false))
                } else {
                    let first = queries.sight.len();
                    let eye = Point {
                        y: from.y + observer.body_profile().eye_height,
                        ..from
                    };
                    queries.sight.push(SightRay {
                        from: eye,
                        to: position,
                    });
                    Some(SightDecision::Rays { first, count: 1 })
                }
            }
        } else {
            None
        };
        let observer = ObserverLife {
            actor_id: observer.id.clone(),
            physical_life: observer.physical_life().unwrap_or(0),
        };
        let actual = size_of::<SightBatch>()
            + observer.actor_id.capacity()
            + checks.capacity() * size_of::<SightCheck>()
            + checks
                .iter()
                .map(|check| check.target_id.capacity())
                .sum::<usize>()
            + queries.sight.capacity() * size_of::<SightRay>();
        reservation
            .resize(actual)
            .map_err(|_| SensorError::Capacity)?;
        Ok(Self {
            observer,
            queries,
            checks,
            point,
            reservation,
        })
    }

    pub(crate) fn queries(&self) -> &GeometryQueries {
        &self.queries
    }

    pub(crate) fn finish(self, answers: GeometryAnswers) -> Result<SightResults, SensorError> {
        self.queries
            .validate_answers(&answers)
            .map_err(|_| SensorError::Geometry)?;
        self.finish_sight(answers.binding, &answers.sight)
    }
    /// A combined phase validates its complete provider product first, then
    /// gives this prepared owner its exact bound slice without another copy.
    pub(crate) fn finish_sight(
        mut self,
        binding: GeometryBinding,
        sight: &[bool],
    ) -> Result<SightResults, SensorError> {
        if binding != self.queries.binding || sight.len() != self.queries.sight.len() {
            return Err(SensorError::Geometry);
        }
        for check in &mut self.checks {
            if let SightDecision::Rays { first, count } = check.decision {
                check.decision =
                    SightDecision::Known(sight[first..first + count].iter().any(|clear| *clear));
            }
        }
        let point_seen = self.point.map(|decision| match decision {
            SightDecision::Known(value) => value,
            SightDecision::Rays { first, count } => {
                sight[first..first + count].iter().any(|clear| *clear)
            }
        });
        let binding = self.queries.binding;
        drop(self.queries);
        self.reservation
            .resize(
                size_of::<SightResults>()
                    + self.observer.actor_id.capacity()
                    + self.checks.capacity() * size_of::<SightCheck>()
                    + self
                        .checks
                        .iter()
                        .map(|check| check.target_id.capacity())
                        .sum::<usize>(),
            )
            .map_err(|_| SensorError::Capacity)?;
        Ok(SightResults {
            observer: self.observer,
            binding,
            checks: self.checks,
            point_seen,
            _reservation: self.reservation,
        })
    }
}

impl SightResults {
    pub(crate) fn point_seen(&self) -> Option<bool> {
        self.point_seen
    }

    pub(crate) fn observer(&self) -> &ObserverLife {
        &self.observer
    }
    pub(crate) fn binding(&self) -> GeometryBinding {
        self.binding
    }
    pub(crate) fn seen(&self, target_id: &str) -> Option<bool> {
        self.checks
            .iter()
            .find(|check| check.target_id == target_id)
            .map(|check| match check.decision {
                SightDecision::Known(seen) => seen,
                SightDecision::Rays { .. } => unreachable!("Sight results resolve every bound ray"),
            })
    }
    pub(crate) fn iter(&self) -> impl Iterator<Item = (&str, bool)> + Clone {
        self.checks.iter().map(|check| {
            (
                check.target_id.as_str(),
                match check.decision {
                    SightDecision::Known(seen) => seen,
                    SightDecision::Rays { .. } => {
                        unreachable!("Sight results resolve every bound ray")
                    }
                },
            )
        })
    }
}

pub fn bodies_touch(first: &Entity, second: &Entity) -> bool {
    if first.id == second.id || !first.actively_participates() || !second.actively_participates() {
        return false;
    }
    let a = first.body_profile();
    let b = second.body_profile();
    let from = first
        .world_position()
        .expect("Active physical entity has world placement");
    let to = second
        .world_position()
        .expect("Active physical entity has world placement");
    let tolerance = 1e-5;
    let reach = a.radius + b.radius + tolerance;
    (from.x - to.x).powi(2) + (from.z - to.z).powi(2) <= reach.powi(2)
        && from.y <= to.y + b.height + tolerance
        && to.y <= from.y + a.height + tolerance
}

pub fn acoustic_direction(source: Point, listener: Point) -> Option<AcousticDirection> {
    let dx = source.x - listener.x;
    let dz = source.z - listener.z;
    let dy = source.y - listener.y;
    if dx.hypot(dz) < 0.25_f64.max(dy.abs()) {
        return None;
    }
    // Math.round ties toward +infinity; Rust round ties away from zero.
    let sector =
        ((crate::spatial::atan2(dz, dx) / (std::f64::consts::PI / 4.0) + 0.5).floor() + 8.0) % 8.0;
    Some(AcousticDirection {
        sector: sector as u64,
        elevation: if dy > 2.0 {
            Elevation::Above
        } else if dy < -2.0 {
            Elevation::Below
        } else {
            Elevation::Level
        },
    })
}
