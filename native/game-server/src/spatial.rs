//! Process-owned physical preparation against one immutable installed map.
//! Results certify a query binding for the simulation's existing candidate owner.

use openlegend_simulation::{
    geometry::{
        BodySweepAnswer, BodySweepMode, GeometryAnswers, GeometryMap, GeometryQueries,
        HorizontalDirection, MovementRayHit, NavigationAnswer, RoutePlan, RouteQuery, SightRay, SpatialBlocker, StandingSelection,
        SteeringWallAnswer, SurfaceLineAnswer, travel::TravelGrid,
    },
    host::{ByteBudget, ByteReservation, CapacityError, ResidentReservation},
    state::{Bounds, NavigationRequest, Point, SurfacePoint},
};
use std::{
    fmt,
    mem::size_of,
    sync::{Arc, Mutex, TryLockError},
};

mod approach;
mod collision;
mod installed;
pub use installed::InstalledSpatial;
/// A cached read cannot open the cold builder. An on-demand search waits for
/// it. A background search leaves when it is taken and can give it back between
/// columns when a shared clock wait or a player's order needs a route.
#[derive(Clone, Copy)]
pub(crate) enum NavigationBuild<'a> {
    Cached,
    OnDemand,
    Background(&'a tokio_util::sync::CancellationToken),
}

mod features;
pub(crate) mod index;
mod navigation;
mod placement;
mod recast;
mod release;
mod scene;
mod sight;
mod tiles;
mod walking;
mod weighted;

// Provisional shared allowance for solid terrain, boxes and panels (LA138).
// Low walls stop nobody, so they aren't part of it. They have a limit of their own.
// Match SPATIAL_LIMITS.maxBlockers and the Unreal scene reader.
const MAX_BLOCKING_PIECES: usize = 400;

use features::Features;
use recast::{NavigationMesh, Recast};
pub use release::NavigationReleaseError;
use scene::Scene;

const EPS: f64 = 1e-5;
use openlegend_simulation::geometry::ground_sweep::SKIN;
const MAX_EXTENT: f64 = 512.0;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SpatialError {
    Capacity,
    StaleGeometry,
    InvalidMap,
    InvalidQuery,
    NavigationUnavailable,
    NavigationBusy,
}
impl fmt::Display for SpatialError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::Capacity => "physical preparation exceeded the host byte allowance",
            Self::StaleGeometry => "physical preparation names an obsolete map revision",
            Self::InvalidMap => "physical preparation requires a validated current map",
            Self::InvalidQuery => "physical preparation received an invalid bound request",
            Self::NavigationUnavailable => "the installed map has no usable navigation artifact",
            Self::NavigationBusy => {
                "the installed navigation provider is already answering another request"
            }
        })
    }
}
impl std::error::Error for SpatialError {}
impl From<CapacityError> for SpatialError {
    fn from(_: CapacityError) -> Self {
        Self::Capacity
    }
}

pub struct FundedAnswers {
    answers: GeometryAnswers,
    allocation: ByteReservation,
}
impl FundedAnswers {
    /// Keep the reservation through the operation that actually consumes answers.
    pub fn into_parts(self) -> (GeometryAnswers, ByteReservation) {
        (self.answers, self.allocation)
    }
}

pub struct SpatialProvider {
    revision: u64,
    width: usize,
    height: usize,
    walkable: Arc<[bool]>,
    travel: Arc<TravelGrid>,
    scene: Scene,
    features: Arc<Features>,
    navigation: Option<std::sync::Arc<Mutex<Recast>>>,
    surface_units: usize,
    _resident: ResidentReservation,
}

pub(crate) enum AimGeometry<'a> {
    Surface(&'a str),
    Shape(&'a str),
}

impl SpatialProvider {
    pub(crate) fn revision(&self) -> u64 { self.revision }

    /// Bind a browser point to this exact installed map. The simulation checks
    /// release range and sight separately, from the actor's current position.
    pub(crate) fn admits_aim_point(
        &self,
        revision: u64,
        point: Point,
        basis: Option<AimGeometry<'_>>,
    ) -> bool {
        if revision != self.revision || !finite(point) {
            return false;
        }
        match basis {
            Some(AimGeometry::Surface(id)) => self.matches_named_support(point, id),
            Some(AimGeometry::Shape(id)) => self.scene.shape_contains_point(point, id),
            // The caller binds the current permitted body in the same read.
            None => true,
        }
    }

    pub(crate) fn clear_interaction_line(
        &self,
        ray: &openlegend_simulation::geometry::SightRay,
    ) -> bool {
        self.clear_sight(ray.from, ray.to)
    }

    /// Prepare the selected installation's physical extents once. The caller's
    /// admitted immutable map remains shared. Derived shapes and indexes have
    /// separate resident ownership until this provider is dropped.
    pub fn new(map: &GeometryMap, budget: &ByteBudget) -> Result<Self, SpatialError> {
        Self::with_structures(map, None, None, budget)
    }
    /// `travel` is the ground that walls have slowed, or the opening ground if a
    /// caller already holds it.
    fn with_structures(
        map: &GeometryMap,
        structures: Option<&openlegend_simulation::assembly::scene::StructureScene>,
        travel: Option<Arc<TravelGrid>>,
        budget: &ByteBudget,
    ) -> Result<Self, SpatialError> {
        Self::with_blockers(
            map,
            structures.map_or(map.spatial.revision, |cut| cut.revision()),
            structures.is_some(),
            None,
            || structures.into_iter().flat_map(|cut| cut.blockers()),
            travel,
            budget,
        )
    }

    fn with_blockers<'a, I: Iterator<Item = &'a SpatialBlocker>>(
        map: &'a GeometryMap,
        revision: u64,
        overlay: bool,
        planning_base: Option<&Self>,
        extras: impl Fn() -> I,
        travel: Option<Arc<TravelGrid>>,
        budget: &ByteBudget,
    ) -> Result<Self, SpatialError> {
        let layout = &map.spatial;
        let opening = if planning_base.is_none() { layout.blockers.as_slice() } else { &[] };
        let blocks = || opening.iter().chain(extras());
        // Provisional grid and support budgets match spatial admission and the
        // player. Body, obstacle and navigation work have independent bounds.
        if planning_base.is_none() && (!(2..=256).contains(&map.width)
            || !(2..=256).contains(&map.height)
            || layout.version != 1
            || !(1..=282).contains(&layout.surfaces.len())
            || map.tiles.len() != map.height as usize
            || map.tiles.iter().any(|row| {
                row.len() != map.width as usize
                    || row.iter().any(|tile| !map.terrain.contains_key(tile))
            })
            || layout.surfaces.iter().any(|s| {
                ![
                    s.min_x,
                    s.max_x,
                    s.min_z,
                    s.max_z,
                    s.y,
                    s.slope_x,
                    s.slope_z,
                    s.thickness,
                ]
                .into_iter()
                .all(f64::is_finite)
                    || s.min_x >= s.max_x
                    || s.min_z >= s.max_z
                    || s.terrain_half.is_some() && s.terrain != Some(true)
                    || s.thickness <= 0.0
                    || !attenuation(s.acoustic_transmission)
            })
            ) || blocks().any(|b| {
                !volume(&b.bounds)
                    || !attenuation(b.acoustic_transmission)
                    || b.boxes.as_ref().is_some_and(|bs| {
                        bs.is_empty() || b.panel.is_some() || bs.iter().any(|b| !volume(b))
                    })
            })
        {
            return Err(SpatialError::InvalidMap);
        }
        let terrain_solids = if planning_base.is_some() { 0 } else { map
            .tiles
            .iter()
            .flatten()
            .filter(|tile| map.terrain[*tile].solid.is_some())
            .count() };
        let (mut pieces, mut solids) = (terrain_solids, terrain_solids);
        for block in blocks() {
            let count = block.boxes.as_ref().map_or(1, Vec::len);
            pieces = pieces.checked_add(count).ok_or(SpatialError::Capacity)?;
            if block.movement {
                solids += count;
            }
        }
        if !overlay && solids > MAX_BLOCKING_PIECES {
            return Err(SpatialError::InvalidMap);
        }
        let source_units = layout
            .surfaces
            .iter()
            .map(|s| s.id.len())
            .chain(blocks().map(|b| b.id.len()))
            .max()
            .unwrap_or(0)
            .max(24);
        let shape_count = pieces.checked_add(layout.surfaces.len()).ok_or(SpatialError::Capacity)?;
        // Each physical piece owns at most eight vertices, six planes, and fixed index data.
        let shape_bytes = source_units.checked_mul(4)
            .and_then(|n| n.checked_add(4096))
            .and_then(|per| per.checked_mul(shape_count))
            .and_then(|n| {
                let cells = if planning_base.is_some() { 0 } else { (map.width * map.height) as usize };
                n.checked_add(cells)?.checked_add(if planning_base.is_some() { 0 } else { TravelGrid::storage_bytes(map)? })
            })
            .ok_or(SpatialError::Capacity)?;
        let scratch = budget.reserve(shape_bytes.checked_mul(2).ok_or(SpatialError::Capacity)?)?;
        let scene = match planning_base {
            Some(base) => base.scene.observed(blocks())?,
            None => Scene::new(map, extras())?,
        };
        // Planning answers never publish feature faces. Reuse the immutable
        // opening catalogue and terrain mask while indexing the known blockers.
        let (features, walkable) = if let Some(base) = planning_base {
            (base.features.clone(), base.walkable.clone())
        } else {
            let features = Arc::new(Features::new(map, &scene, source_units, budget)?);
            let walkable = map
                .tiles
                .iter()
                .flatten()
                .map(|tile| map.terrain[tile].walkable)
                .collect();
            (features, walkable)
        };
        let surface_units = scene.supports.iter().map(|s| s.id.len()).max().unwrap_or(0);
        let resident = budget.resident().reserve(shape_bytes)?;
        drop(scratch);
        Ok(Self {
            revision,
            width: map.width as usize,
            height: map.height as usize,
            walkable,
            travel: travel
                .or_else(|| planning_base.map(|base| base.travel.clone()))
                .unwrap_or_else(|| Arc::new(TravelGrid::new(map))),
            scene,
            features,
            navigation: None,
            surface_units,
            _resident: resident,
        })
    }

    /// Answer the existing geometry product in input order. Work stays inside
    /// the host's admitted compute job. Output allocation accompanies each
    /// answer independently, including across a rejected candidate.
    pub fn compute(
        &self,
        q: &GeometryQueries,
        budget: &ByteBudget,
    ) -> Result<FundedAnswers, SpatialError> {
        self.compute_routed(q, self, self.revision, budget, |request, workspace| {
            if request.outside_bounds.is_some() {
                self.outside_navigation(request, || {
                    self.with_recast(|host| self.navigate_outside(host, request, workspace))
                })
            } else {
                self.weighted_navigation(
                    self,
                    request,
                    &q.navigation_reach,
                    budget,
                    workspace,
                    NavigationBuild::OnDemand,
                    &mut || false,
                )
            }
        })
    }

    fn with_recast<T>(
        &self,
        read: impl FnOnce(&mut Recast) -> Result<T, SpatialError>,
    ) -> Result<T, SpatialError> {
        let mut recast = self
            .navigation
            .as_ref()
            .ok_or(SpatialError::NavigationUnavailable)?
            .try_lock()
            .map_err(|err| match err {
                TryLockError::WouldBlock => SpatialError::NavigationBusy,
                TryLockError::Poisoned(_) => SpatialError::NavigationUnavailable,
            })?;
        read(&mut recast)
    }

    fn compute_routed(
        &self,
        q: &GeometryQueries,
        planning: &Self,
        current_revision: u64,
        budget: &ByteBudget,
        mut navigate: impl FnMut(&NavigationRequest, usize) -> Result<NavigationAnswer, SpatialError>,
    ) -> Result<FundedAnswers, SpatialError> {
        if q.binding.geometry_revision != current_revision {
            return Err(SpatialError::StaleGeometry);
        }
        if q.sight
            .iter()
            .chain(&q.sound)
            .chain(&q.movement_rays)
            .any(|r| !finite(r.from) || !finite(r.to))
        {
            return Err(SpatialError::InvalidQuery);
        }
        if q.solid_sphere_sweeps.iter().any(|sweep| {
            !finite(sweep.from) || !finite(sweep.to)
                || !sweep.radius.is_finite() || sweep.radius <= 0.0
        }) {
            return Err(SpatialError::InvalidQuery);
        }
        if q.flight.iter().any(|leg| {
            !finite(leg.from)
                || !finite(leg.to)
                || leg.supports.len() > 2
                || leg
                    .supports
                    .iter()
                    .any(|surface| self.scene.named(surface).is_none())
        }) {
            return Err(SpatialError::InvalidQuery);
        }
        let (mut allocation, scratch, max_samples) = self.reserve_answers(q, planning, budget)?;
        let sight = {
            // Support, movement and routes can arrive without any sight rays.
            #[cfg(feature = "profile-campaign")]
            let _profile = (!q.sight.is_empty()).then(|| {
                let scope = openlegend_simulation::profile_scope!(SIGHT);
                openlegend_simulation::profile_count!(SIGHT_QUERIES, q.sight.len() as u64);
                scope
            });
            q.sight
                .iter()
                .enumerate()
                .map(|(index, ray)| {
                    let view = if q.planning_sight_from.is_some_and(|first| index >= first) {
                        planning
                    } else {
                        self
                    };
                    view.clear_sight(ray.from, ray.to)
                })
                .collect()
        };
        let walking_view = if q.planning_walking { planning } else { self };
        let walking = q
            .walking
            .iter()
            .map(|r| walking_view.can_walk(&r.from, &r.to, &r.body))
            .collect();
        let steering_walls = q.steering_walls.iter().map(|r| self.steering_wall(r)).collect();
        let flight = q.flight.iter().map(|leg| self.can_fly(leg)).collect();
        let movement_rays = collect_funded_answers(&q.movement_rays, |ray| {
            planning.movement_ray(ray, &mut allocation)
        })?;
        let solid_sphere_sweeps = collect_funded_answers(&q.solid_sphere_sweeps, |sweep| {
            self.solid_sphere_sweep(sweep, &mut allocation)
        })?;
        let support_view = if q.planning_support { planning } else { self };
        let support = q
            .support
            .iter()
            .map(|q| match &q.relative {
                Some(r) => {
                    support_view.relative(q.point, q.surface_id.as_deref()?, r.heading, r.x, r.z)
                }
                None => support_view.support(q.point, q.surface_id.as_deref()),
            })
            .collect();
        let standing = q
            .standing
            .iter()
            .enumerate()
            .map(|(index, query)| {
                let view = if index < q.physical_standing_prefix { self } else { planning };
                view.can_stand(&query.point, &query.body)
            })
            .collect();
        let line_view = if q.planning_surface_lines {
            planning
        } else {
            self
        };
        let surface_lines = q
            .surface_lines
            .iter()
            .map(|q| {
                line_view
                    .surface_line(&q.from, q.x, q.z, q.body.as_ref())
                    .map(|path| SurfaceLineAnswer { path })
            })
            .collect();
        let sight_sweeps = collect_funded_answers(&q.sight_sweeps, |q| self.sight_sweep(q))?;
        let sound = q.sound.iter().map(|r| self.sound(r.from, r.to)).collect();
        let mut samples = Vec::new();
        samples
            .try_reserve_exact(max_samples.unwrap_or(0))
            .map_err(|_| SpatialError::Capacity)?;
        let routes = collect_funded_answers(&q.routes, |query| {
            if max_samples.is_none() {
                return Ok(RoutePlan::BudgetExceeded {
                    path: [],
                    expanded: 0,
                });
            }
            let mut result = planning.route(query, &mut samples, q.avoid_exposure);
            if let RoutePlan::Pending { request, .. } = &mut result {
                request.geometry_revision = current_revision;
                request.avoid_exposure = q.avoid_exposure;
                request.max_metres = q.max_metres;
                request.routing = Some(q.routing.clone());
            }
            Ok(result)
        })?;
        drop(samples);
        let features = collect_funded_answers(&q.features, |q| self.features.query(q))?;
        let feature_ids = q
            .feature_ids
            .iter()
            .map(|id| self.features.get(id).cloned())
            .collect();
        let convex_views = collect_funded_answers(&q.convex_views, |q| self.convex(q))?;
        let body_sweeps = q
            .body_sweeps
            .iter()
            .map(|q| {
                let mut tested = 0;
                let mut fraction: Option<f64> = None;
                for bounds in &q.bounds {
                    tested += 1;
                    if let Some(hit) = collision::sweep_box(bounds, q.from, q.to, &q.body) {
                        fraction = Some(fraction.map_or(hit, |f| f.min(hit)));
                        if q.mode == BodySweepMode::FirstHit {
                            break;
                        }
                    }
                }
                BodySweepAnswer { tested, fraction }
            })
            .collect();
        let standing_columns = q
            .standing_columns
            .iter()
            .map(|q| {
                let direction = HorizontalDirection {
                    x: q.angle.cos(),
                    z: q.angle.sin(),
                };
                q.distances.iter().enumerate().find_map(|(index, &d)| {
                    let point = planning.standing_column(
                        q.origin.x + direction.x * d,
                        q.origin.z + direction.z * d,
                        q.origin.y,
                        &q.body,
                    )?;
                    Some(StandingSelection {
                        index: index as u64,
                        point,
                        direction,
                    })
                })
            })
            .collect();
        let navigation = collect_funded_answers(&q.navigation, |request| {
            if request.geometry_revision != current_revision {
                return Err(SpatialError::StaleGeometry);
            }
            if max_samples.is_none() {
                return Ok(planning.checked_answer(request, navigation::unavailable(), None));
            }
            let build_limit = budget.limit() - allocation.bytes() - scratch.bytes();
            navigate(request, build_limit)
        })?;
        let answers = GeometryAnswers {
            binding: q.binding,
            sight,
            walking,
            steering_walls,
            flight,
            movement_rays,
            solid_sphere_sweeps,
            support,
            standing,
            surface_lines,
            sight_sweeps,
            sound,
            navigation,
            routes,
            features,
            feature_ids,
            convex_views,
            body_sweeps,
            standing_columns,
            solid_spaces: q.solid_spaces.iter().map(|space| self.solid_space(space)).collect(),
            placement_volumes: q.placement_volumes.iter().map(|volume| self.placement_clearance(volume)).collect(),
            placement_stances: q.placement_stances.iter().map(|query| {
                let view = if query.exact.is_some() { self } else { planning };
                view.placement_stances(query)
            }).collect(),
            assembly_sites: q.assembly_sites.iter().map(|query| self.assembly_site(query)).collect(),
        };
        Ok(FundedAnswers {
            answers,
            allocation,
        })
    }

    /// Keep only the nearest tied collider IDs. The index's visit order does
    /// not settle ties between physical geometry and living/target bodies.
    /// A low wall stops things in the air although nobody is stopped by it.
    fn movement_ray(
        &self,
        ray: &SightRay,
        allocation: &mut ByteReservation,
    ) -> Result<Option<MovementRayHit>, SpatialError> {
        let mut fraction = f64::INFINITY;
        let mut ids = Vec::new();
        let failed = self.scene.visit_segment(ray.from, ray.to, None, &mut |shape, (at, _)| {
            if shape.solid.is_none() && !shape.sight || at > fraction {
                return false;
            }
            if at < fraction {
                fraction = at;
                ids.clear();
            }
            let id = shape.id.as_str();
            if !ids.contains(&id) {
                // Borrowed tie keys fit the existing per-shape scratch. Only
                // the saved result extends the independent answer allowance.
                if ids.try_reserve(1).is_err() {
                    return true;
                }
                ids.push(id);
            }
            false
        });
        if failed {
            return Err(SpatialError::Capacity);
        }
        if ids.is_empty() {
            return Ok(None);
        }
        let bytes = ids.iter().try_fold(allocation.bytes(), |bytes, id| {
            bytes.checked_add(size_of::<String>() + id.len())
        }).ok_or(SpatialError::Capacity)?;
        allocation.resize(bytes)?;
        let mut collider_ids = Vec::new();
        collider_ids.try_reserve_exact(ids.len()).map_err(|_| SpatialError::Capacity)?;
        collider_ids.extend(ids.into_iter().map(str::to_owned));
        Ok(Some(MovementRayHit { fraction, collider_ids }))
    }

    fn solid_sphere_sweep(
        &self,
        sweep: &openlegend_simulation::geometry::SolidSphereSweep,
        allocation: &mut ByteReservation,
    ) -> Result<Option<openlegend_simulation::geometry::SolidSphereHit>, SpatialError> {
        use openlegend_simulation::geometry::SolidSphereHit;
        let mut closest: Option<(f64, &str, Point, Point)> = None;
        self.scene.visit_swept_sphere(sweep.from, sweep.to, sweep.radius, |shape| {
            if let Some((fraction, point, normal)) = shape.solid.as_ref()
                .and_then(|solid| solid.sweep_sphere(sweep.from, sweep.to, sweep.radius))
                && closest.is_none_or(|prior| (fraction, shape.id.as_str()) < (prior.0, prior.1))
            {
                closest = Some((fraction, &shape.id, point, normal));
            }
        });
        let Some((fraction, collider, point, normal)) = closest else {
            return Ok(None);
        };
        allocation.resize(allocation.bytes().checked_add(collider.len()).ok_or(SpatialError::Capacity)?)?;
        Ok(Some(SolidSphereHit { fraction, collider_id: collider.into(), point, normal }))
    }

    /// Count indexed support patches over the possible line endpoints. Each patch
    /// has one exit. Between exits an interior transition strictly increases slope,
    /// so each sloped patch and the flat direction can occur at most once.
    fn line_point_bound(&self, points: impl IntoIterator<Item = Point>) -> usize {
        let mut bounds = extent(points);
        bounds.min.y = f64::NEG_INFINITY;
        bounds.max.y = f64::INFINITY;
        let (mut supports, mut sloped) = (0, 0);
        self.scene.visit_supports(&bounds, |_, support| {
            supports += 1;
            sloped += usize::from(support.slope_x != 0.0 || support.slope_z != 0.0);
        });
        (2 * supports.max(1) * (sloped + 1)).min(recast::MAX_PATH)
    }

    /// Fund retained answers and the largest sequential workspace. None
    /// means only a technical route failure fits, even in an idle host.
    fn reserve_answers(
        &self,
        q: &GeometryQueries,
        planning: &Self,
        budget: &ByteBudget,
    ) -> Result<(ByteReservation, ByteReservation, Option<usize>), SpatialError> {
        let surface_units = self.surface_units.max(planning.surface_units);
        let point = size_of::<SurfacePoint>() + surface_units;
        let roots = 54 * self.scene.shapes.len();
        let features = &self.features;
        let mut bytes = size_of::<GeometryAnswers>()
            + q.sight.len()
            + q.walking.len()
            + size_of::<SteeringWallAnswer>() * q.steering_walls.len()
            + q.flight.len()
            + size_of::<Option<MovementRayHit>>() * q.movement_rays.len()
            + size_of::<Option<openlegend_simulation::geometry::SolidSphereHit>>()
                * q.solid_sphere_sweeps.len()
            + q.standing.len()
            + 8 * q.sound.len()
            + size_of::<BodySweepAnswer>() * q.body_sweeps.len()
            + (size_of::<StandingSelection>() + surface_units) * q.standing_columns.len()
            + q.solid_spaces.len()
            + (q.placement_volumes.len() + q.assembly_sites.len())
                * size_of::<openlegend_simulation::geometry::PlacementClearance>()
            + q.placement_stances.iter().map(|query| {
                use openlegend_simulation::geometry::PlacementStance;
                size_of::<Vec<PlacementStance>>() + 8 * (size_of::<PlacementStance>() + query.site.surface_id.len())
            }).sum::<usize>()
            + size_of::<Option<SurfacePoint>>() * q.support.len()
            + surface_units * q.support.len()
            + size_of::<Option<SurfaceLineAnswer>>() * q.surface_lines.len()
            + (size_of::<openlegend_simulation::geometry::SightSweep>()
                + 2 * roots * size_of::<f64>())
                * q.sight_sweeps.len()
            + (size_of::<openlegend_simulation::geometry::ConvexViewAnswer>()
                + 8 * size_of::<Point>())
                * q.convex_views.len()
            + features.element_bytes() * q.feature_ids.len();
        // Walking and local approach traversals visit the indexes directly.
        // Only consumers that materialize lists need whole-scene scratch.
        let shape_bytes = if q.sound.is_empty()
            && q.sight_sweeps.is_empty()
            && q.convex_views.is_empty()
            && q.movement_rays.is_empty()
            && q.solid_sphere_sweeps.is_empty()
        {
            0
        } else {
            self.scene.shape_count().max(planning.scene.shape_count()) * 64
        };
        let mut scratch = 4_096 + shape_bytes;
        let line_view = if q.planning_surface_lines {
            planning
        } else {
            self
        };
        for line in &q.surface_lines {
            let end = Point { x: line.x, y: line.from.y, z: line.z };
            bytes += 2 * line_view.line_point_bound([line.from.point(), end]) * point;
        }
        for query in &q.features {
            let visits = (query.allowance as usize).min(features.len() * 3);
            bytes += size_of::<openlegend_simulation::geometry::PhysicalFeatureAnswer>()
                + 2 * features.element_bytes() * visits
                + features.cursor_bytes();
            scratch = scratch.max(features.working_bytes(visits));
        }
        bytes += q.routes.len() * size_of::<RoutePlan>()
            + q.navigation.len() * (size_of::<NavigationAnswer>() + 128);
        let failure_bytes = bytes;
        let failure_scratch = scratch;
        let mut max_samples = 0;
        for query in &q.routes {
            let (body, line_points, choices) = match query {
                RouteQuery::Surface { from, to, body } if from.surface_id != to.surface_id => (
                    body,
                    planning.line_point_bound([from.point(), to.point()]),
                    1,
                ),
                RouteQuery::Surface { body, .. } | RouteQuery::Outside { body, .. } => (body, 0, 1),
                RouteQuery::Approach {
                    from,
                    target_support,
                    body,
                    options,
                    ..
                } => {
                    let (bounds, samples) = planning.approach_bound(query);
                    max_samples = max_samples.max(samples);
                    let points = [from.point(), bounds.min, bounds.max]
                        .into_iter()
                        .chain(target_support.iter().map(SurfacePoint::point));
                    let choices = if options.preview {
                        1
                    } else {
                        NavigationRequest::MAX_CHOICES
                    };
                    bytes += size_of::<openlegend_simulation::state::ApproachInput>()
                        + target_support.as_ref().map_or(0, |p| p.surface_id.len());
                    (body, planning.line_point_bound(points), choices)
                }
            };
            // The origin, queued alternatives and direct line can coexist
            // until a direct winner discards the pending options.
            bytes += (1 + choices + 2 * line_points) * point + body.id.len();
        }
        let route_scratch = max_samples
            .saturating_mul(size_of::<approach::Sample>())
            .saturating_add(6 * point);
        scratch = scratch.max(route_scratch);
        if !q.navigation.is_empty() {
            bytes += q.navigation.len() * 2 * recast::MAX_PATH * point;
            scratch = scratch.max(
                2 * recast::MAX_PATH * (point + 2 * size_of::<Point>())
                    + recast::SEARCH_NODES * size_of::<i32>()
                    + 256 * planning.scene.supports.len(),
            );
        }
        if bytes.saturating_add(scratch) > budget.limit()
            && (!q.routes.is_empty() || !q.navigation.is_empty())
        {
            if failure_bytes.saturating_add(failure_scratch) > budget.limit() {
                return Err(SpatialError::NavigationUnavailable);
            }
            return Ok((
                budget.reserve(failure_bytes)?,
                budget.reserve(failure_scratch)?,
                None,
            ));
        }
        Ok((
            budget.reserve(bytes)?,
            budget.reserve(scratch)?,
            Some(max_samples),
        ))
    }
}

/// Allocate the outer answer vector against the caller's existing per-query reservation.
/// Fallible iterator collection can grow past that allocation even when each query returns one answer.
fn collect_funded_answers<Q, A>(
    queries: &[Q],
    mut answer: impl FnMut(&Q) -> Result<A, SpatialError>,
) -> Result<Vec<A>, SpatialError> {
    let mut answers = Vec::new();
    answers
        .try_reserve_exact(queries.len())
        .map_err(|_| SpatialError::Capacity)?;
    for query in queries {
        answers.push(answer(query)?);
    }
    Ok(answers)
}

fn attenuation(value: f64) -> bool {
    (0.0..=1.0).contains(&value)
}
fn volume(b: &Bounds) -> bool {
    valid_bounds(b)
        && coordinates(b.min)
            .iter()
            .zip(coordinates(b.max))
            .all(|(a, b)| *a < b)
}
fn valid_bounds(b: &Bounds) -> bool {
    finite(b.min)
        && finite(b.max)
        && coordinates(b.min)
            .iter()
            .zip(coordinates(b.max))
            .all(|(a, b)| *a <= b)
}
fn finite(p: Point) -> bool {
    coordinates(p)
        .into_iter()
        .all(|v| (-MAX_EXTENT..=MAX_EXTENT).contains(&v))
}
fn coordinates(p: Point) -> [f64; 3] {
    [p.x, p.y, p.z]
}
fn point([x, y, z]: [f64; 3]) -> Point {
    Point { x, y, z }
}
fn add(a: Point, b: Point) -> Point {
    Point {
        x: a.x + b.x,
        y: a.y + b.y,
        z: a.z + b.z,
    }
}
fn sub(a: Point, b: Point) -> Point {
    Point {
        x: a.x - b.x,
        y: a.y - b.y,
        z: a.z - b.z,
    }
}
fn dot(a: Point, b: Point) -> f64 {
    a.x * b.x + a.y * b.y + a.z * b.z
}
fn scale(p: Point, s: f64) -> Point {
    Point {
        x: p.x * s,
        y: p.y * s,
        z: p.z * s,
    }
}
fn cross(a: Point, b: Point) -> Point {
    Point {
        x: a.y * b.z - a.z * b.y,
        y: a.z * b.x - a.x * b.z,
        z: a.x * b.y - a.y * b.x,
    }
}
fn lerp(a: Point, b: Point, t: f64) -> Point {
    openlegend_simulation::spatial::interpolate(a, b, t)
}
fn length(a: Point) -> f64 {
    distance(a, point([0.0; 3]))
}
fn distance(a: Point, b: Point) -> f64 {
    openlegend_simulation::spatial::distance(a, b)
}
fn extent(points: impl IntoIterator<Item = Point>) -> Bounds {
    let mut lo = [f64::INFINITY; 3];
    let mut hi = [f64::NEG_INFINITY; 3];
    for p in points {
        for (i, q) in coordinates(p).into_iter().enumerate() {
            lo[i] = lo[i].min(q);
            hi[i] = hi[i].max(q);
        }
    }
    Bounds {
        min: point(lo),
        max: point(hi),
    }
}
fn overlaps(a: &Bounds, b: &Bounds, padding: f64) -> bool {
    let [al, ah, bl, bh] = [a.min, a.max, b.min, b.max].map(coordinates);
    (0..3).all(|i| al[i] <= bh[i] + padding && ah[i] >= bl[i] - padding)
}

/// The validated map ID alphabet is ASCII alphanumeric plus `_`, `-` and `:`.
/// Its en-US ordering puts that punctuation first, compares letters without
/// case, then breaks a spelling tie lower-case first. This is the current
/// Source `localeCompare` order used for support/attenuation ties.
fn id_cmp(a: &str, b: &str) -> std::cmp::Ordering {
    let key = |b: u8| match b {
        b'_' => 0,
        b'-' => 1,
        b':' => 2,
        _ => b.to_ascii_lowercase(),
    };
    a.bytes().map(key).cmp(b.bytes().map(key)).then_with(|| {
        a.bytes()
            .map(|b| b.is_ascii_uppercase())
            .cmp(b.bytes().map(|b| b.is_ascii_uppercase()))
    })
}
