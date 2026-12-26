//! The physical preparation of a moving strike uses installed standoff, reach
//! and speed. It retains one observed position and the original release time.
use crate::execution::ExecutionError;
use crate::geometry::{
    GeometryAnswers, GeometryBinding, GeometryQueries, GuardedRoutePlan, RelativeSupport,
    RouteQuery, SightRay, SupportQuery, route_plan,
};
use crate::host::retained_size::{HeapBytes, heap_record, heap_sum};
use crate::host::{ByteBudget, ByteReservation};
use crate::install::VerifiedDefinition;
use crate::native_response::{LocomotionMode, NativeLocomotion, NativeResponseProfile};
use crate::simulation::InstalledWorld;
use crate::spatial::{Extent, body_surface_distance};
use crate::state::{Action, BodyProfile, Entity, Placement, Point, SurfacePoint};
use super::{ContactKind, ContactRead};
use crate::worlds::base_decision_offers::StrikePreparationRead;
use serde::{Deserialize, Serialize};
use std::mem::size_of;

/// An authored set of aim headings for one existing equipped strike clip.
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct FittedStrikeAim {
    pub definition_id: String,
    yaw_offsets_degrees: [f64; 3],
    min_height_metres: f64,
    max_height_metres: f64,
}

heap_record!(FittedStrikeAim { definition_id });

impl FittedStrikeAim {
    pub(crate) fn valid(&self) -> bool {
        let [left, center, right] = self.yaw_offsets_degrees;
        crate::values::is_safe_record_id(&self.definition_id)
            && (-90.0..0.0).contains(&left)
            && center == 0.0
            && right > 0.0 && right <= 90.0
            && self.min_height_metres >= 0.0
            && self.max_height_metres.is_finite()
            && self.max_height_metres > self.min_height_metres
    }

    /// Select a root yaw from the exact current source and opponent roots.
    /// A tie selects the first heading in the authored left-to-right order.
    pub(crate) fn heading(&self, source: Point, opponent: Point, point: Point, reach: f64) -> Option<f64> {
        let (x, z) = (point.x - source.x, point.z - source.z);
        let (center_x, center_z) = (opponent.x - source.x, opponent.z - source.z);
        if (x == 0.0 && z == 0.0) || (center_x == 0.0 && center_z == 0.0)
            || x.hypot(z) > reach
            || !(self.min_height_metres..=self.max_height_metres).contains(&(point.y - source.y))
        {
            return None;
        }
        use std::f64::consts::{PI, TAU};
        let norm = |angle: f64| (angle + PI).rem_euclid(TAU) - PI;
        let center = crate::spatial::atan2(center_x, center_z);
        let offset = norm(crate::spatial::atan2(x, z) - center);
        let [left, _, right] = self.yaw_offsets_degrees.map(f64::to_radians);
        if !(left..=right).contains(&offset) {
            return None;
        }
        let selected = if offset <= left * 0.5 { left } else if offset > right * 0.5 { right } else { 0.0 };
        Some(norm(center + selected))
    }
}

/// One damaging window from a clip keyed by the contact definition. A
/// natural strike can use a body sphere; equipment owns a separate sphere.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StrikeFit {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub surface: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub equipment: Option<StrikeEquipmentFit>,
    pub(crate) form: super::regional::ImpactForm,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub approach_range: Option<f64>,
    pub begin_phase: f64,
    pub end_phase: f64,
    pub seconds: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StrikeEquipmentFit {
    pub item_id: String,
    pub joint: usize,
    pub offset: Point,
    pub radius: f64,
}

heap_record!(StrikeEquipmentFit { item_id });
heap_record!(StrikeFit { surface, equipment });

impl StrikeFit {
    pub(crate) fn valid(&self) -> bool {
        (match (&self.surface, &self.equipment) {
            (Some(surface), None) => crate::values::is_safe_record_id(surface),
            (None, Some(gear)) => crate::values::is_safe_record_id(&gear.item_id)
                && [gear.offset.x, gear.offset.y, gear.offset.z].into_iter().all(f64::is_finite)
                && gear.radius.is_finite() && gear.radius > 0.0,
            _ => false,
        })
            && self.approach_range.is_none_or(|range| {
                self.equipment.is_some() && range.is_finite() && range > 0.0
            })
            && self.begin_phase >= 0.0
            && self.begin_phase < self.end_phase
            && self.end_phase <= 1.0
            && self.seconds.is_finite()
            && self.seconds > 0.0
    }

    pub(crate) fn matches(&self, contact: ContactKind<'_>) -> bool {
        match (contact, &self.equipment) {
            (ContactKind::Natural(_), None) => true,
            (ContactKind::Equipped { definition, .. }, Some(gear)) => definition.pin.id == gear.item_id,
            _ => false,
        }
    }

    pub(crate) fn phase(&self, elapsed: f64) -> f64 {
        self.begin_phase + (self.end_phase - self.begin_phase) *
            (elapsed / self.seconds).clamp(0.0, 1.0)
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct StrikeMotion {
    pub locomotion: NativeLocomotion,
    pub release_at: f64,
    pub observed: StrikeObservation,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct StrikeObservation {
    pub point: SurfacePoint,
    pub at: f64,
}

heap_record!(StrikeMotion {
    locomotion,
    observed
});
heap_record!(StrikeObservation { point });

pub(super) fn valid_route(installed: &InstalledWorld, action: &Action) -> bool {
    let valid_point = |point: &SurfacePoint| {
        [point.x, point.y, point.z].into_iter().all(f64::is_finite)
            && crate::values::is_safe_record_id(&point.surface_id)
    };
    (action.path.len() as u64) <= installed.spatial.max_path_points
        && action.path.iter().all(valid_point)
        && action.navigation.as_ref().is_none_or(|pending| {
            let request = &pending.request;
            action.path.is_empty()
                && request.wait.as_deref() == Some("entity")
                && valid_point(&request.from)
                && request.outside_bounds.is_none()
                && (if action.has_contact_approach() {
                    (1..=crate::state::NavigationRequest::MAX_DESTINATIONS)
                        .contains(&request.destinations.len())
                } else {
                    request.destinations.len() == 1
                })
                && request.goals().all(valid_point)
        })
}

/// Choose the ordered profile used by Source. Installation has already
/// validated that every profile defining this locomotion agrees on its speed.
fn selected_locomotion<'a>(
    installed: &'a InstalledWorld,
    motion: &StrikePreparationRead,
) -> Option<&'a VerifiedDefinition<NativeResponseProfile>> {
    installed.response_profiles.values().find(|profile| {
        profile
            .value()
            .locomotion
            .contains_key(&motion.locomotion_profile_id)
    })
}

impl StrikeMotion {
    pub(super) fn reobserve(
        &self,
        target: &Entity,
        now: f64,
        budget: &ByteBudget,
    ) -> Result<Option<(Box<Self>, ByteReservation)>, ExecutionError> {
        let (point, surface) = support_parts(target).ok_or(ExecutionError::InvalidPosition)?;
        if self.observed.at == now
            && self.observed.point.point() == point
            && self.observed.point.surface_id == surface
        {
            return Ok(None);
        }
        let bytes = heap_sum([
            size_of::<Self>(),
            self.locomotion
                .heap_bytes()
                .ok_or(ExecutionError::Capacity)?,
            surface.len(),
        ])
        .ok_or(ExecutionError::Capacity)?;
        let storage = budget.reserve(bytes)?;
        Ok(Some((
            Box::new(Self {
                locomotion: self.locomotion.clone(),
                release_at: self.release_at,
                observed: StrikeObservation {
                    point: SurfacePoint {
                        x: point.x,
                        y: point.y,
                        z: point.z,
                        surface_id: surface.into(),
                    },
                    at: now,
                },
            }),
            storage,
        )))
    }

    pub(crate) fn prepare(
        installed: &InstalledWorld,
        definition: ContactRead<'_>,
        target: &Entity,
        now: f64,
        budget: &ByteBudget,
    ) -> Result<(Box<Self>, ByteReservation), ExecutionError> {
        let profile = definition.preparation_motion.ok_or(ExecutionError::Invariant)?;
        let installed = selected_locomotion(installed, profile).ok_or(ExecutionError::Invariant)?;
        let Some(Placement::World {
            position,
            support_surface_id: Some(surface_id),
            ..
        }) = &target.placement
        else {
            return Err(ExecutionError::InvalidPosition);
        };
        let bytes = heap_sum([
            std::mem::size_of::<Self>(),
            installed
                .pin()
                .heap_bytes()
                .ok_or(ExecutionError::Capacity)?,
            profile.locomotion_profile_id.len(),
            surface_id.len(),
        ])
        .ok_or(ExecutionError::Capacity)?;
        let budget = budget.reserve(bytes)?;
        let motion = Box::new(Self {
            locomotion: NativeLocomotion {
                profile: installed.pin().clone(),
                locomotion: profile.locomotion_profile_id.clone(),
                mode: LocomotionMode::Travel,
                episode_id: None,
                generation: None,
            },
            release_at: now + definition.work_seconds,
            observed: StrikeObservation {
                point: SurfacePoint {
                    x: position.x,
                    y: position.y,
                    z: position.z,
                    surface_id: surface_id.clone(),
                },
                at: now,
            },
        });
        Ok((motion, budget))
    }

    pub(super) fn valid(
        &self,
        installed: &InstalledWorld,
        definition: ContactRead<'_>,
        now: f64,
        remaining: f64,
    ) -> bool {
        let Some(profile) = definition.preparation_motion else {
            return false;
        };
        let binding = &self.locomotion;
        self.release_at.is_finite()
            && self.release_at >= 0.0
            && self.release_at >= now - installed.time_epsilon
            && (remaining - (self.release_at - now).max(0.0)).abs() <= installed.time_epsilon
            && self.observed.at.is_finite()
            && self.observed.at >= 0.0
            && self.observed.at <= now
            && [
                self.observed.point.x,
                self.observed.point.y,
                self.observed.point.z,
            ]
            .into_iter()
            .all(f64::is_finite)
            && crate::values::is_safe_record_id(&self.observed.point.surface_id)
            && binding.locomotion == profile.locomotion_profile_id
            && binding.mode == LocomotionMode::Travel
            && binding.episode_id.is_none()
            && binding.generation.is_none()
            && selected_locomotion(installed, profile)
                .is_some_and(|definition| definition.pin() == &binding.profile)
    }
}

/// The caller checks this interaction-anchor ray after selecting range by
/// body surface for moving contact, or by the usual anchors for a fixed strike.
pub(crate) fn reach(
    installed: &InstalledWorld,
    definition: ContactRead<'_>,
    actor: &Entity,
    target: &Entity,
    range: f64,
    budget: &ByteBudget,
) -> Result<Option<SightRay>, ExecutionError> {
    if definition.preparation_motion.is_none() {
        return crate::geometry::interaction_reach(actor, target, range, budget);
    }
    let from = actor
        .world_position()
        .ok_or(ExecutionError::InvalidPosition)?;
    body_reach_from(installed, actor, target, from, range, budget)
}

pub(super) fn body_reach_from(
    installed: &InstalledWorld,
    actor: &Entity,
    target: &Entity,
    from: Point,
    range: f64,
    budget: &ByteBudget,
) -> Result<Option<SightRay>, ExecutionError> {
    StrikeStance::Moving(range).reach_from(installed, actor, target, from, budget)
}

#[derive(Clone, Copy)]
pub(crate) enum StrikeStance {
    Moving(f64),
    FittedEquipment(f64),
}

impl StrikeStance {
    fn gap(self) -> f64 {
        match self {
            Self::Moving(gap) | Self::FittedEquipment(gap) => gap,
        }
    }

    /// Check the supported range before asking the geometry provider for
    /// sight along the interaction anchors. Resolves both effective profiles.
    pub(crate) fn reach_from(
        self,
        installed: &InstalledWorld,
        actor: &Entity,
        target: &Entity,
        from: Point,
        budget: &ByteBudget,
    ) -> Result<Option<SightRay>, ExecutionError> {
        let to = target
            .world_position()
            .ok_or(ExecutionError::InvalidPosition)?;
        let a = crate::status::effective_body_profile(actor, budget)?;
        let b = crate::status::effective_body_profile(target, budget)?;
        Ok(self.ray(from, &a, to, &b, installed.spatial.epsilon))
    }

    fn ray(
        self,
        mut from: Point,
        a: &BodyProfile,
        mut to: Point,
        b: &BodyProfile,
        epsilon: f64,
    ) -> Option<SightRay> {
        // Surface distance itself saturates at zero for overlapping bodies.
        // A fitted standing weapon needs room between the two ground footprints.
        if matches!(self, Self::FittedEquipment(_))
            && (from.x - to.x).hypot(from.z - to.z) + epsilon < a.radius + b.radius
        {
            return None;
        }
        if body_surface_distance(
            from,
            Extent { radius: a.radius, height: a.height },
            to,
            Extent { radius: b.radius, height: b.height },
        ) > self.gap() + epsilon
        {
            return None;
        }
        from.y += a.interaction_height;
        to.y += b.interaction_height;
        Some(SightRay { from, to })
    }
}

pub(crate) enum StrikeRouteStep {
    Geometry,
    AtStance,
    KeepRoute,
    Route(GuardedRoutePlan),
    Unavailable,
}

#[derive(Clone, Copy)]
enum RouteStage {
    Reach { current: bool, last: bool },
    Support,
    Route,
}

pub(super) fn support_parts(entity: &Entity) -> Option<(Point, &str)> {
    match &entity.placement {
        Some(Placement::World {
            position,
            support_surface_id: Some(surface),
            ..
        }) => Some((*position, surface)),
        _ => None,
    }
}

/// Horizontal center-to-center distance that places two body capsules at
/// `body_surface_distance == gap` for a given vertical offset `dy = actor.y - target.y`.
/// Without subtracting the vertical capsule offset (e.g. a tall quadruped vs a small prey,
/// or a slope), `body_surface_distance` exceeds `gap` at `a.radius + b.radius + gap` and
/// `StrikeRoute` never recognizes its own stance as `AtStance`.
fn horizontal_stance_radius(a: Extent, b: Extent, gap: f64, dy: f64) -> f64 {
    let ca = if a.height >= 2.0 * a.radius { a.radius } else { 0.0 };
    let cb = if b.height >= 2.0 * b.radius { b.radius } else { 0.0 };
    let low = cb - (a.height - ca);
    let high = b.height - cb - ca;
    let vertical = if dy < low {
        dy - low
    } else if dy > high {
        dy - high
    } else {
        0.0
    };
    let cylinder = (if ca != 0.0 { 0.0 } else { a.radius })
        + (if cb != 0.0 { 0.0 } else { b.radius });
    let round = ca + cb;
    let total = gap + round;
    let minimum = a.radius + b.radius;
    if vertical.abs() >= total {
        return minimum;
    }
    (cylinder + (total * total - vertical * vertical).sqrt()).max(minimum)
}

/// Prepare a supported stance for an already witnessed target. Both admission
/// and active windup use the same geometry. No route answer moves either body.
pub(crate) struct StrikeRoute {
    from: Option<SurfacePoint>,
    body: Option<BodyProfile>,
    stance: Option<SupportQuery>,
    target: Point,
    target_surface: String,
    actor_extent: Extent,
    target_extent: Extent,
    gap: f64,
    epsilon: f64,
    heading: f64,
    radius: f64,
    adjusted_for_slope: bool,
    queries: GeometryQueries,
    stage: RouteStage,
    _custody: ByteReservation,
}

impl StrikeRoute {
    pub(crate) fn prepare(
        state: &crate::simulation::SimulationState,
        standoff: StrikeStance,
        actor: &Entity,
        target: &Entity,
        existing: &[SurfacePoint],
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let a = crate::status::effective_body_profile(actor, budget)?;
        let b = crate::status::effective_body_profile(target, budget)?;
        let body_id_bytes = actor.ordinary_body_profile().id.len();
        let (from, from_surface) = support_parts(actor).ok_or(ExecutionError::InvalidPosition)?;
        let (to, to_surface) = support_parts(target).ok_or(ExecutionError::InvalidPosition)?;
        let custody = budget.reserve(
            heap_sum([
                size_of::<Self>(),
                size_of::<SupportQuery>(),
                size_of::<RouteQuery>(),
                2 * size_of::<SightRay>(),
                from_surface.len(),
                to_surface.len().saturating_mul(2),
                body_id_bytes,
            ])
            .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut queries = GeometryQueries::new(binding);
        queries.plan_for(state, &actor.id, budget)?;
        let check = |point: Point| standoff.ray(point, &a, to, &b, state.installed.spatial.epsilon);
        let current = check(from);
        let last = existing.last().and_then(|point| check(point.point()));
        let (here, there) = (current.is_some(), last.is_some());
        let (dx, dz) = (from.x - to.x, from.z - to.z);
        let heading = if dx != 0.0 || dz != 0.0 {
            dx.atan2(dz)
        } else {
            actor.spatial.heading
        };
        let actor_extent = Extent { radius: a.radius, height: a.height };
        let target_extent = Extent { radius: b.radius, height: b.height };
        let gap = standoff.gap();
        let radius = horizontal_stance_radius(actor_extent, target_extent, gap, 0.0);
        // The target's support supplies the height at the offset, including
        // on ramps. The request may not snap to a different floor.
        let mut stance = Some(SupportQuery {
            point: to,
            surface_id: Some(to_surface.into()),
            relative: Some(RelativeSupport {
                x: 0.0,
                z: radius,
                heading,
            }),
        });
        let stage = if here || there {
            queries.sight = Vec::with_capacity(usize::from(here) + usize::from(there));
            queries.sight.extend(current.into_iter().chain(last));
            if there {
                queries.planning_sight_from = Some(usize::from(here));
            }
            RouteStage::Reach {
                current: here,
                last: there,
            }
        } else {
            queries.planning_support = true;
            queries.support = vec![stance.take().ok_or(ExecutionError::Invariant)?];
            RouteStage::Support
        };
        Ok(Self {
            from: Some(SurfacePoint {
                x: from.x,
                y: from.y,
                z: from.z,
                surface_id: from_surface.into(),
            }),
            body: Some(actor.travel_body_profile().into_owned()),
            stance,
            target: to,
            target_surface: to_surface.into(),
            actor_extent,
            target_extent,
            gap,
            epsilon: state.installed.spatial.epsilon,
            heading,
            radius,
            adjusted_for_slope: false,
            queries,
            stage,
            _custody: custody,
        })
    }

    pub(crate) fn queries(&self) -> &GeometryQueries {
        &self.queries
    }

    pub(crate) fn step(
        &mut self,
        mut answers: GeometryAnswers,
        next_serial: impl FnOnce() -> Result<u64, ExecutionError>,
        budget: &ByteBudget,
    ) -> Result<StrikeRouteStep, ExecutionError> {
        self.queries
            .validate_answers(&answers)
            .map_err(|_| ExecutionError::Invariant)?;
        let mut next = match self.stage {
            RouteStage::Reach { current, last } => {
                let mut clear = answers.sight.into_iter();
                if current && clear.next() == Some(true) {
                    return Ok(StrikeRouteStep::AtStance);
                }
                if last && clear.next() == Some(true) {
                    return Ok(StrikeRouteStep::KeepRoute);
                }
                let mut query = GeometryQueries::new(self.queries.binding);
                query.planning_support = true;
                query.support = vec![self.stance.take().ok_or(ExecutionError::Invariant)?];
                self.stage = RouteStage::Support;
                query
            }
            RouteStage::Support => {
                let Some(to) = answers.support.pop().ok_or(ExecutionError::Invariant)? else {
                    return Ok(StrikeRouteStep::Unavailable);
                };
                if !self.adjusted_for_slope
                    && body_surface_distance(
                        to.point(),
                        self.actor_extent,
                        self.target,
                        self.target_extent,
                    ) > self.gap + self.epsilon
                {
                    let tighter = horizontal_stance_radius(
                        self.actor_extent,
                        self.target_extent,
                        self.gap,
                        to.y - self.target.y,
                    );
                    if tighter + self.epsilon < self.radius {
                        self.adjusted_for_slope = true;
                        self.radius = tighter;
                        let mut query = GeometryQueries::new(self.queries.binding);
                        query.planning_support = true;
                        query.support = vec![SupportQuery {
                            point: self.target,
                            surface_id: Some(self.target_surface.clone()),
                            relative: Some(RelativeSupport {
                                x: 0.0,
                                z: tighter,
                                heading: self.heading,
                            }),
                        }];
                        self.stage = RouteStage::Support;
                        query.routing = std::mem::take(&mut self.queries.routing);
                        self.queries = query;
                        self.queries.binding.serial = next_serial()?;
                        return Ok(StrikeRouteStep::Geometry);
                    }
                }
                self._custody.resize(
                    self._custody
                        .bytes()
                        .checked_add(to.surface_id.capacity())
                        .ok_or(ExecutionError::Capacity)?,
                )?;
                let mut query = GeometryQueries::new(self.queries.binding);
                query.routes = vec![RouteQuery::Surface {
                    from: self.from.take().ok_or(ExecutionError::Invariant)?,
                    to,
                    body: self.body.take().ok_or(ExecutionError::Invariant)?,
                }];
                self.stage = RouteStage::Route;
                query
            }
            RouteStage::Route => {
                return Ok(StrikeRouteStep::Route(route_plan(
                    answers.routes.pop().ok_or(ExecutionError::Invariant)?,
                    budget,
                )?));
            }
        };
        next.routing = std::mem::take(&mut self.queries.routing);
        self.queries = next;
        self.queries.binding.serial = next_serial()?;
        Ok(StrikeRouteStep::Geometry)
    }
}
