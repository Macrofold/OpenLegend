//! Immutable provider geometry and finite preparation products. Rapier/Recast
//! remain the existing physical providers: an answer is preparation for one
//! unchanged native candidate, never permission to move or acquire evidence.

pub(crate) mod approach;
pub mod ground_sweep;
pub mod travel;
use crate::host::CandidateKey;
use crate::reception::BoundsQueryCursor;
use crate::state::{BodyProfile, Bounds, NavigationRequest, Point, SurfacePoint};
use crate::values::{deserialize_present_option, deserialize_safe_integer};
mod panel;
pub mod passages;
pub use panel::{PanelPlane, PanelPrism};
pub(crate) mod rain;
mod residency;
mod route;
pub use residency::OwnedGeometry;
pub(crate) use route::{GuardedRoutePlan, route_plan};

use indexmap::IndexMap;
use serde::{Deserialize, Serialize};

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GeometryMap {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub width: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub height: u64,
    pub tiles: Vec<Vec<String>>,
    #[serde(serialize_with = "crate::encoding::serialize_js_map")]
    pub terrain: IndexMap<String, TerrainDefinition>,
    pub spatial: SpatialLayout,
}

impl GeometryMap {
    /// The walkable top of a terrain solid follows the highest corner of
    /// its tile. Both the physics scene and restored destinations need these
    /// exact bounds. Scans authored terrain supports once per corner.
    pub fn terrain_solid_bounds(&self, x: f64, z: f64, height: f64, epsilon: f64) -> Bounds {
        let heights = [-0.5, 0.5]
            .into_iter()
            .flat_map(|dx| [-0.5, 0.5].map(move |dz| (dx, dz)))
            .map(|(dx, dz)| {
                let px = (x + dx).clamp(0.0, self.width.saturating_sub(1) as f64);
                let pz = (z + dz).clamp(0.0, self.height.saturating_sub(1) as f64);
                self.spatial
                    .surfaces
                    .iter()
                    .find(|s| s.terrain == Some(true) && s.contains_xz(px, pz, epsilon))
                    .map_or(0., |s| s.height_at(px, pz))
            });
        let (low, high) = heights.fold((f64::INFINITY, f64::NEG_INFINITY), |(lo, hi), y| {
            (lo.min(y), hi.max(y))
        });
        Bounds {
            min: Point {
                x: x - 0.5,
                y: low,
                z: z - 0.5,
            },
            max: Point {
                x: x + 0.5,
                y: high + height,
                z: z + 0.5,
            },
        }
    }

    /// For installation and restore, check one saved foot against its named
    /// surface, including the terrain cell underneath it. Scans surface IDs
    /// once and performs no provider work or allocation.
    pub(crate) fn supports_saved_foot(
        &self,
        foot: &crate::state::SurfacePoint,
        settings: &crate::install::SpatialSettings,
    ) -> bool {
        if ![foot.x, foot.y, foot.z]
            .into_iter()
            .all(|c| c.is_finite() && c.abs() <= settings.max_extent)
        {
            return false;
        }
        let Some(surface) = self
            .spatial
            .surfaces
            .iter()
            .find(|s| s.id == foot.surface_id)
        else {
            let tile = foot
                .surface_id
                .strip_prefix("terrain-solid:")
                .and_then(|s| s.split_once(':'))
                .and_then(|(x, z)| {
                    let index = |s: &str| {
                        (!s.starts_with('+') && (s == "0" || !s.starts_with('0')))
                            .then(|| s.parse::<usize>().ok())
                            .flatten()
                    };
                    Some((index(x)?, index(z)?))
                });
            let Some((x, z)) = tile else { return false };
            let Some(solid) = self
                .tiles
                .get(z)
                .and_then(|row| row.get(x))
                .and_then(|id| self.terrain.get(id))
                .and_then(|t| t.solid.as_ref())
                .filter(|s| s.movement)
            else {
                return false;
            };
            let bounds =
                self.terrain_solid_bounds(x as f64, z as f64, solid.height, settings.epsilon);
            return (foot.x - x as f64).abs() <= 0.5 + settings.epsilon
                && (foot.z - z as f64).abs() <= 0.5 + settings.epsilon
                && (foot.y - bounds.max.y).abs() <= settings.support_tolerance;
        };
        if !surface.contains_xz(foot.x, foot.z, settings.epsilon)
            || (surface.height_at(foot.x, foot.z) - foot.y).abs() > settings.support_tolerance
        {
            return false;
        }
        surface.terrain != Some(true)
            || (foot.x >= 0.
                && foot.z >= 0.
                && foot.x <= self.width.saturating_sub(1) as f64
                && foot.z <= self.height.saturating_sub(1) as f64
                && self
                    .tiles
                    .get(foot.z.round() as usize)
                    .and_then(|row| row.get(foot.x.round() as usize))
                    .and_then(|tile| self.terrain.get(tile))
                    .is_some_and(|terrain| terrain.walkable))
    }
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct TerrainDefinition {
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "deserialize_present_option"
    )]
    pub footing: Option<travel::Footing>,
    pub walkable: bool,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub solid: Option<TerrainSolid>,
    pub presentation: TerrainPresentation,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct TerrainSolid {
    pub height: f64,
    pub movement: bool,
    pub sight: bool,
    pub acoustic_transmission: f64,
    pub material: String,
    pub name: String,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct TerrainPresentation {
    pub style: TerrainStyle,
    pub color: String,
    pub overview_color: String,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub pattern_colors: Option<Vec<String>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub bank_colors: Option<[String; 2]>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub glint_colors: Option<[String; 2]>,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum TerrainStyle {
    Ground,
    Earth,
    Liquid,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SpatialLayout {
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "deserialize_present_option"
    )]
    pub map_navigation: Option<crate::geography::MapPolicy>,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub version: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub revision: u64,
    pub disclosure: SpatialDisclosure,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "deserialize_present_option"
    )]
    pub passages: Option<Vec<passages::MapPassage>>,
    pub surfaces: Vec<WalkableSurface>,
    pub blockers: Vec<SpatialBlocker>,
    pub levels: Vec<SpatialLevel>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub scenery: Option<Vec<SceneryInstance>>,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum SpatialDisclosure {
    Public,
}

/// Corner retained by the diagonal from (min_x, max_z) to (max_x, min_z).
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum TerrainHalf {
    Min,
    Max,
}

impl TerrainHalf {
    /// Unit normal in XZ so signed distances from the diagonal use metres.
    pub fn outward_normal(self, width: f64, depth: f64) -> (f64, f64) {
        let length = width.hypot(depth);
        let divisor = match self {
            Self::Min => length,
            Self::Max => -length,
        };
        (depth / divisor, width / divisor)
    }
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct WalkableSurface {
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "deserialize_present_option"
    )]
    pub footing: Option<travel::Footing>,
    pub id: String,
    pub name: String,
    pub level_id: String,
    pub min_x: f64,
    pub max_x: f64,
    pub min_z: f64,
    pub max_z: f64,
    pub y: f64,
    pub slope_x: f64,
    pub slope_z: f64,
    pub thickness: f64,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub solid_base: Option<f64>,
    pub acoustic_transmission: f64,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub terrain: Option<bool>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub terrain_half: Option<TerrainHalf>,
    pub material: String,
}

impl WalkableSurface {
    fn diagonal_gap(&self, half: TerrainHalf, x: f64, z: f64) -> f64 {
        let (nx, nz) = half.outward_normal(self.max_x - self.min_x, self.max_z - self.min_z);
        (x - self.min_x) * nx + (z - self.max_z) * nz
    }

    /// Geometric footprint only. Walkability of the underlying tile is separate.
    pub fn contains_xz(&self, x: f64, z: f64, epsilon: f64) -> bool {
        self.min_x - epsilon <= x
            && x <= self.max_x + epsilon
            && self.min_z - epsilon <= z
            && z <= self.max_z + epsilon
            && self.inside_diagonal(x, z, epsilon)
    }

    fn inside_diagonal(&self, x: f64, z: f64, epsilon: f64) -> bool {
        self.terrain_half
            .is_none_or(|half| self.diagonal_gap(half, x, z) <= epsilon)
    }

    /// Sample the positive-area intersection with an axis-aligned rectangle.
    /// The corner deepest inside a retained half proves the overlap.
    pub(crate) fn overlap_corner(&self, [x, z, right, far]: [f64; 4]) -> Option<(f64, f64)> {
        let (x, z) = (self.min_x.max(x), self.min_z.max(z));
        let (right, far) = (self.max_x.min(right), self.max_z.min(far));
        if right <= x || far <= z {
            return None;
        }
        let Some(half) = self.terrain_half else {
            return Some((x, z));
        };
        let corner = match half {
            TerrainHalf::Min => (x, z),
            TerrainHalf::Max => (right, far),
        };
        (self.diagonal_gap(half, corner.0, corner.1) < 0.).then_some(corner)
    }

    /// Keep an axis-aligned footprint on this support. If it crosses the
    /// diagonal, slide towards the retained corner until its far corner fits.
    pub(crate) fn clamp_footprint_center(
        &self,
        x: f64,
        z: f64,
        half_x: f64,
        half_z: f64,
    ) -> Option<(f64, f64)> {
        let (left, right) = (self.min_x + half_x, self.max_x - half_x);
        let (near, far) = (self.min_z + half_z, self.max_z - half_z);
        if left > right || near > far {
            return None;
        }
        let (x, z) = (x.clamp(left, right), z.clamp(near, far));
        let Some(half) = self.terrain_half else {
            return Some((x, z));
        };
        let (cx, cz, sign) = match half {
            TerrainHalf::Min => (left, near, 1.),
            TerrainHalf::Max => (right, far, -1.),
        };
        let gap = |x, z| self.diagonal_gap(half, x + sign * half_x, z + sign * half_z);
        let outside = gap(x, z);
        if outside <= 0. {
            return Some((x, z));
        }
        let inside = -gap(cx, cz);
        if inside < 0. {
            return None;
        }
        let t = outside / (outside + inside);
        Some((x + t * (cx - x), z + t * (cz - z)))
    }

    /// Evaluate the plane. Callers select the footprint first.
    pub fn height_at(&self, x: f64, z: f64) -> f64 {
        self.y + (x - self.min_x) * self.slope_x + (z - self.min_z) * self.slope_z
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SpatialBlocker {
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub non_walkable: Option<bool>,
    pub id: String,
    pub bounds: Bounds,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub panel: Option<FinitePanel>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub boxes: Option<Vec<Bounds>>,
    pub movement: bool,
    pub sight: bool,
    pub acoustic_transmission: f64,
    pub material: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct FinitePanel {
    pub corners: [Point; 4],
    pub thickness: f64,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SpatialLevel {
    pub id: String,
    pub name: String,
    pub focus_y: f64,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SceneryInstance {
    pub id: String,
    pub appearance: String,
    // The current geometry owner admits signed safe integer scenery seeds.
    pub seed: f64,
    pub position: Point,
    pub width: f64,
    pub height: f64,
    pub cast_shadows: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SightRay {
    pub from: Point,
    pub to: Point,
}

/// The nearest contact with movement-blocking installed geometry. Several
/// shapes can meet the same point; the simulation chooses the canonical ID.
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct MovementRayHit {
    pub fraction: f64,
    pub collider_ids: Vec<String>,
}

#[derive(Clone, Copy, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SolidSphereSweep {
    pub from: Point,
    pub to: Point,
    pub radius: f64,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SolidSphereHit {
    pub fraction: f64,
    pub collider_id: String,
    pub point: Point,
    pub normal: Point,
}

/// Return the interaction-anchor line to check once both bodies are within
/// reach. This prepares a ray only. The caller still owns permission and the
/// meaning of a clear or obstructed answer.
pub(crate) fn interaction_reach(
    actor: &crate::state::Entity,
    target: &crate::state::Entity,
    reach: f64,
    budget: &crate::host::ByteBudget,
) -> Result<Option<SightRay>, crate::execution::ExecutionError> {
    let from = actor
        .world_position()
        .ok_or(crate::execution::ExecutionError::InvalidPosition)?;
    interaction_reach_from(actor, target, from, reach, budget)
}

/// Prepare the same geometry from a route endpoint instead of the current body.
pub(crate) fn interaction_reach_from(
    actor: &crate::state::Entity,
    target: &crate::state::Entity,
    mut from: Point,
    reach: f64,
    budget: &crate::host::ByteBudget,
) -> Result<Option<SightRay>, crate::execution::ExecutionError> {
    use crate::execution::ExecutionError;
    from.y += crate::status::effective_body_profile(actor, budget)?.interaction_height;
    let mut to = target
        .world_position()
        .ok_or(ExecutionError::InvalidPosition)?;
    to.y += crate::status::effective_body_profile(target, budget)?.interaction_height;
    Ok((crate::spatial::distance(from, to) <= reach).then_some(SightRay { from, to }))
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct WalkingSegment {
    pub from: SurfacePoint,
    pub to: SurfacePoint,
    pub body: BodyProfile,
}

/// Static clearance and the first fixed vertical wall along a steering leg.
/// The cursor can redirect the straight leg at that wall and stop the tangent.
#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub enum SteeringWallAnswer {
    Clear,
    Blocked,
    Wall { fraction: f64, normal: Point },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SupportQuery {
    pub point: Point,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub surface_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub relative: Option<RelativeSupport>,
}
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RelativeSupport {
    pub x: f64,
    pub z: f64,
    pub heading: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct StandingQuery {
    pub point: SurfacePoint,
    pub body: BodyProfile,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SurfaceLineQuery {
    pub from: SurfacePoint,
    pub x: f64,
    pub z: f64,
    /// A body requests a walkable line; its absence requests support topology
    /// only. Steering traces topology before the movement owner checks bodies.
    pub body: Option<BodyProfile>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SightSweepQuery {
    pub eye_from: Point,
    pub eye_to: Point,
    pub point_from: Point,
    pub point_to: Point,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PhysicalFeature {
    pub movement: bool,
    pub id: String,
    pub source_id: String,
    pub kind: PhysicalFeatureKind,
    pub vertices: [Point; 4],
    /// Edges in vertex order. Internal triangulation seams and the collapsed
    /// edge of a triangle cannot establish an observed physical boundary.
    pub physical_edges: [bool; 4],
    pub normal: Point,
    pub bounds: Bounds,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum PhysicalFeatureKind {
    Support,
    SolidFace,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PhysicalFeatureQuery {
    pub bounds: Bounds,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub allowance: u64,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub cursor: Option<BoundsQueryCursor>,
    pub radial_origin: Point,
    pub radial_radius: f64,
    pub priority_anchors: Vec<Point>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PhysicalFeatureAnswer {
    pub values: Vec<PhysicalFeature>,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub visited: u64,
    pub status: PhysicalQueryStatus,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub cursor: Option<BoundsQueryCursor>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum PhysicalQueryStatus {
    Complete,
    Partial,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ConvexViewQuery {
    pub from: Point,
    /// Second endpoint of an observed eye's actual linear movement.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub from_end: Option<Point>,
    pub target: Vec<Point>,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub allowance: u64,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConvexViewAnswer {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub visited: u64,
    pub complete: bool,
    pub clear: bool,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub blocking_vertices: Option<Vec<Point>>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum BodySweepMode {
    FirstHit,
    NearestHit,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BodySweepGroup {
    pub bounds: Vec<Bounds>,
    pub from: Point,
    pub to: Point,
    pub body: BodyProfile,
    pub mode: BodySweepMode,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BodySweepAnswer {
    pub fraction: Option<f64>,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub tested: u64,
}

/// An actual swept air leg. The named departure/arrival supports allow top
/// contact only and never grant permission to pass through a surface.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct FlightSegment {
    pub from: Point,
    pub to: Point,
    pub body: BodyProfile,
    pub supports: Vec<String>,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct HorizontalDirection {
    pub x: f64,
    pub z: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StandingColumnsQuery {
    pub origin: Point,
    pub angle: f64,
    pub distances: Vec<f64>,
    pub body: BodyProfile,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct StandingSelection {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub index: u64,
    pub point: SurfacePoint,
    pub direction: HorizontalDirection,
}

/// Local planning inputs. The observed shape only filters candidate feet,
/// and preview callers only need evidence that one usable foot exists.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct ApproachOptions {
    pub arrival_tolerance: f64,
    pub occupied: Option<Bounds>,
    pub exclude_origin: bool,
    pub excluded: Option<SurfacePoint>,
    pub preview: bool,
    pub movement_line: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(
    tag = "kind",
    rename_all = "kebab-case",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum RouteQuery {
    Approach {
        from: SurfacePoint,
        body: BodyProfile,
        // Route clearance uses the travel body. Reach uses the actual pose.
        source_interaction_height: f64,
        target_position: Point,
        target_support: Option<SurfacePoint>,
        reach: f64,
        goal: Point,
        #[serde(skip)]
        options: ApproachOptions,
    },
    Surface {
        from: SurfacePoint,
        to: SurfacePoint,
        body: BodyProfile,
    },
    Outside {
        from: SurfacePoint,
        bounds: Bounds,
        body: BodyProfile,
    },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "status", rename_all = "kebab-case", deny_unknown_fields)]
pub enum RoutePlan {
    Reached {
        path: Vec<SurfacePoint>,
        length: f64,
        travel: travel::TravelCost,
        #[serde(deserialize_with = "deserialize_safe_integer")]
        expanded: u64,
    },
    Pending {
        path: [SurfacePoint; 0],
        request: NavigationRequest,
        #[serde(deserialize_with = "deserialize_safe_integer")]
        expanded: u64,
    },
    InvalidEndpoint {
        path: [SurfacePoint; 0],
        #[serde(deserialize_with = "deserialize_safe_integer")]
        expanded: u64,
    },
    NoRoute {
        path: [SurfacePoint; 0],
        #[serde(deserialize_with = "deserialize_safe_integer")]
        expanded: u64,
    },
    BudgetExceeded {
        path: [SurfacePoint; 0],
        #[serde(deserialize_with = "deserialize_safe_integer")]
        expanded: u64,
    },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GeometryBinding {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub candidate_id: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub base_cut: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub generation: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub geometry_revision: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub serial: u64,
}

impl GeometryBinding {
    pub fn new(candidate: CandidateKey, geometry_revision: u64, serial: u64) -> Self {
        Self {
            candidate_id: candidate.id,
            base_cut: candidate.base_cut,
            generation: candidate.generation,
            geometry_revision,
            serial,
        }
    }
}

/// One phase builds this product from stable borrowed physical inputs. Arrays
/// retain source order; provider arrival order never chooses occurrence order.
#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct GeometryQueries {
    #[serde(skip)]
    pub avoid_exposure: bool,
    #[serde(skip)]
    pub max_metres: Option<f64>,
    #[serde(skip)]
    pub routing: RoutingScope,
    #[serde(skip)]
    pub deferred_origin: Option<DeferredRouteOrigin>,
    #[serde(skip)]
    pub physical_standing_prefix: usize,
    #[serde(skip)]
    pub planning_sight_from: Option<usize>,
    // Only set for batches of hypothetical checks. Actual movement and
    // arrival must still use current physical geometry.
    #[serde(skip)]
    pub planning_support: bool,
    #[serde(skip)]
    pub planning_walking: bool,
    #[serde(skip)]
    pub planning_surface_lines: bool,
    #[serde(skip)]
    pub navigation_reach: Vec<Option<SightRay>>,
    pub binding: GeometryBinding,
    pub sight: Vec<SightRay>,
    pub walking: Vec<WalkingSegment>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub steering_walls: Vec<WalkingSegment>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub flight: Vec<FlightSegment>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub movement_rays: Vec<SightRay>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub solid_sphere_sweeps: Vec<SolidSphereSweep>,
    pub support: Vec<SupportQuery>,
    pub standing: Vec<StandingQuery>,
    pub surface_lines: Vec<SurfaceLineQuery>,
    pub sight_sweeps: Vec<SightSweepQuery>,
    pub sound: Vec<SightRay>,
    pub navigation: Vec<NavigationRequest>,
    pub routes: Vec<RouteQuery>,
    pub features: Vec<PhysicalFeatureQuery>,
    pub feature_ids: Vec<String>,
    pub convex_views: Vec<ConvexViewQuery>,
    pub body_sweeps: Vec<BodySweepGroup>,
    pub standing_columns: Vec<StandingColumnsQuery>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub placement_volumes: Vec<PlacementVolume>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub placement_stances: Vec<PlacementStances>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub solid_spaces: Vec<SolidSpace>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub assembly_sites: Vec<AssemblySite>,
}

/// The provider uses this source for route discovery and hypothetical stances.
/// Actual motion, sensing, and placement volume checks use the physical scene.
#[derive(Clone, Debug, Default, PartialEq)]
pub enum RoutingScope {
    #[default]
    Physical,
    Unavailable,
    Character(Option<std::sync::Arc<crate::assembly::RoutingObservations>>),
}

/// Bind detached pre-admission work to the actor and action it may replace.
#[derive(Clone, Debug)]
pub struct DeferredRouteOrigin {
    actor: String,
    life: u64,
    generation: u64,
    replacing: Option<String>,
    _storage: std::sync::Arc<crate::host::ByteReservation>,
}

/// A finite upright footprint and its independent dynamic body boxes. Static
/// solids and selected support come from the provider's same bound geometry.
#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PlacementVolume {
    pub site: SurfacePoint,
    pub radius: f64,
    pub clearance: f64,
    pub maximum_height_difference: f64,
    pub terrain_only: bool,
    pub bodies: Vec<crate::state::Bounds>,
}

/// Composite space that must stay empty for one physical mechanism to move.
#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SolidSpace {
    pub pieces: Vec<Bounds>,
    pub moving: Vec<String>,
    pub support: String,
    /// The simulation already found something in it that the provider doesn't know.
    pub occupied: bool,
}

/// One selected flat footprint and its exact installed solid pieces. The
/// provider checks static support and clearance before revealing a conflict
/// with live bodies already checked by the simulation.
#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AssemblySite {
    pub site: SurfacePoint,
    pub footprint: Bounds,
    pub pieces: Vec<Bounds>,
    pub occupied: bool,
}

/// A bounded choice of physically reachable work positions around a footprint.
/// An actual work recheck instead supplies one exact saved contact and origin.
#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PlacementStances {
    pub site: SurfacePoint,
    pub radius: f64,
    pub height: f64,
    pub from: SurfacePoint,
    pub body: BodyProfile,
    pub interaction_height: f64,
    pub reach: f64,
    pub bodies: Vec<Bounds>,
    pub exact: Option<PlacementStance>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PlacementStance {
    pub stance: SurfacePoint,
    pub point: Point,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum PlacementClearance { Clear, Unsupported, Blocked, Occupied }


#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GeometryAnswers {
    pub binding: GeometryBinding,
    pub sight: Vec<bool>,
    pub walking: Vec<bool>,
    #[serde(default)]
    pub steering_walls: Vec<SteeringWallAnswer>,
    #[serde(default)]
    pub flight: Vec<bool>,
    #[serde(default)]
    pub movement_rays: Vec<Option<MovementRayHit>>,
    #[serde(default)]
    pub solid_sphere_sweeps: Vec<Option<SolidSphereHit>>,
    pub support: Vec<Option<SurfacePoint>>,
    pub standing: Vec<bool>,
    pub surface_lines: Vec<Option<SurfaceLineAnswer>>,
    pub sight_sweeps: Vec<SightSweep>,
    pub sound: Vec<f64>,
    pub navigation: Vec<NavigationAnswer>,
    pub routes: Vec<RoutePlan>,
    pub features: Vec<PhysicalFeatureAnswer>,
    pub feature_ids: Vec<Option<PhysicalFeature>>,
    pub convex_views: Vec<ConvexViewAnswer>,
    pub body_sweeps: Vec<BodySweepAnswer>,
    pub standing_columns: Vec<Option<StandingSelection>>,
    #[serde(default)]
    pub placement_volumes: Vec<PlacementClearance>,
    #[serde(default)]
    pub placement_stances: Vec<Vec<PlacementStance>>,
    #[serde(default)]
    pub solid_spaces: Vec<bool>,
    #[serde(default)]
    pub assembly_sites: Vec<PlacementClearance>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SurfaceLineAnswer {
    pub path: Vec<SurfacePoint>,
}

/// Recast's answer is checked by the existing physical route validator against
/// this request and immutable map before native gameplay considers admission.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NavigationAnswer {
    /// A legal incumbent can survive exhaustion of the comparison budget.
    #[serde(skip)]
    pub comparison_incomplete: bool,
    /// A separately certified dry stop never counts as reaching the goal.
    #[serde(skip)]
    pub exit: Option<Vec<SurfacePoint>>,
    #[serde(default)]
    pub candidate: Option<usize>,
    pub result: NavigationResult,
    #[serde(default, deserialize_with = "deserialize_present_option")]
    pub problem: Option<String>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SightSweep {
    pub fractions: Vec<f64>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "status", rename_all = "kebab-case", deny_unknown_fields)]
pub enum NavigationResult {
    Reached {
        path: Vec<SurfacePoint>,
        length: f64,
        travel: travel::TravelCost,
    },
    #[serde(rename = "no-route")]
    NoRoute {
        path: [SurfacePoint; 0],
        #[serde(
            default,
            deserialize_with = "deserialize_present_option",
            skip_serializing_if = "Option::is_none"
        )]
        reason: Option<String>,
    },
    InvalidEndpoint {
        path: [SurfacePoint; 0],
        #[serde(
            default,
            deserialize_with = "deserialize_present_option",
            skip_serializing_if = "Option::is_none"
        )]
        reason: Option<String>,
    },
    BudgetExceeded {
        path: [SurfacePoint; 0],
        #[serde(
            default,
            deserialize_with = "deserialize_present_option",
            skip_serializing_if = "Option::is_none"
        )]
        reason: Option<String>,
    },
    UnsafeRoute {
        path: [SurfacePoint; 0],
        #[serde(
            default,
            deserialize_with = "deserialize_present_option",
            skip_serializing_if = "Option::is_none"
        )]
        reason: Option<String>,
    },
    Unavailable {
        path: [SurfacePoint; 0],
        #[serde(
            default,
            deserialize_with = "deserialize_present_option",
            skip_serializing_if = "Option::is_none"
        )]
        reason: Option<String>,
    },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GeometryAnswerError {
    Stale,
    Incomplete,
    Invalid,
}

mod query_custody {
    use super::*;
    use crate::host::retained_size::{HeapBytes, heap_record, heap_sum};

    heap_record!(SightRay {});
    heap_record!(MovementRayHit { collider_ids });
    heap_record!(SolidSphereSweep {});
    heap_record!(WalkingSegment { from, to, body });
    heap_record!(RelativeSupport {});
    heap_record!(SupportQuery {
        surface_id,
        relative
    });
    heap_record!(StandingQuery { point, body });
    heap_record!(SurfaceLineQuery { from, body });
    heap_record!(SightSweepQuery {});
    heap_record!(PhysicalFeatureQuery {
        cursor,
        priority_anchors
    });
    heap_record!(ConvexViewQuery { target });
    heap_record!(BodySweepGroup { bounds, body });
    heap_record!(FlightSegment { body, supports });
    heap_record!(StandingColumnsQuery { distances, body });
    impl HeapBytes for RouteQuery {
        fn heap_bytes(&self) -> Option<usize> {
            match self {
                Self::Approach {
                    from,
                    body,
                    target_support,
                    options,
                    ..
                } => heap_sum([
                    options.excluded.heap_bytes()?,
                    from.heap_bytes()?,
                    body.heap_bytes()?,
                    target_support.heap_bytes()?,
                ]),
                Self::Surface { from, to, body } => {
                    heap_sum([from.heap_bytes()?, to.heap_bytes()?, body.heap_bytes()?])
                }
                Self::Outside { from, body, .. } => {
                    heap_sum([from.heap_bytes()?, body.heap_bytes()?])
                }
            }
        }
    }
    heap_record!(GeometryQueries {
        navigation_reach,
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
        placement_volumes,
        placement_stances,
        solid_spaces,
        assembly_sites
    });
    heap_record!(SolidSpace { pieces, moving, support });
    heap_record!(AssemblySite { site, pieces });
    heap_record!(PlacementVolume { site, bodies });
    heap_record!(PlacementStances { site, from, body, bodies, exact });
    heap_record!(PlacementStance { stance });
}

impl DeferredRouteOrigin {
    pub(crate) fn is_current(&self, state: &crate::simulation::SimulationState) -> bool {
        state.physical.entities.get(&self.actor).is_some_and(|entity| {
            entity.physical_life() == Some(self.life)
                && entity.actor.as_ref().is_some_and(|actor| {
                    actor.plan_generation == self.generation
                        && actor.action.as_ref().map(|action| &action.id) == self.replacing.as_ref()
                })
        })
    }
}

impl PartialEq for DeferredRouteOrigin {
    fn eq(&self, other: &Self) -> bool {
        self.actor == other.actor && self.life == other.life
            && self.generation == other.generation && self.replacing == other.replacing
    }
}

impl GeometryQueries {
    pub(crate) fn bound_refuge(
        &mut self,
        state: &crate::simulation::SimulationState,
        entity: &crate::state::Entity,
    ) -> Result<(), crate::execution::ExecutionError> {
        let Some(animal) = entity.animal.as_ref() else {
            return Ok(());
        };
        if let Some(search) = animal
            .episode
            .as_ref()
            .and_then(|e| e.proposal.as_ref())
            .and_then(|p| p.search.as_ref())
        {
            let profile = crate::native_controller::selected_profile(&state.installed, animal)?;
            self.max_metres = Some(
                search.distance * profile.candidates.maximum_detour_factor
                    + state.installed.spatial.epsilon,
            );
        }
        Ok(())
    }

    pub(crate) fn plan_for(
        &mut self,
        state: &crate::simulation::SimulationState,
        actor: &str,
        budget: &crate::host::ByteBudget,
    ) -> Result<(), crate::execution::ExecutionError> {
        self.routing = Self::character_routing(state, actor, budget)?;
        Ok(())
    }

    pub(crate) fn bind_deferred_origin(
        &mut self,
        state: &crate::simulation::SimulationState,
        actor: &str,
        budget: &crate::host::ByteBudget,
    ) -> Result<(), crate::execution::ExecutionError> {
        use crate::execution::ExecutionError;
        let entity = state.physical.entities.get(actor).ok_or(ExecutionError::MissingActor)?;
        let life = entity.physical_life().ok_or(ExecutionError::MissingActor)?;
        let body = entity.actor.as_ref().ok_or(ExecutionError::MissingActor)?;
        let replacing = body.action.as_ref().map(|action| &action.id);
        let storage = budget.reserve(
            actor.len() + replacing.map_or(0, String::len)
                + std::mem::size_of::<crate::host::ByteReservation>()
                + 2 * std::mem::size_of::<usize>(),
        )?;
        self.deferred_origin = Some(DeferredRouteOrigin {
            actor: actor.to_owned(),
            life,
            generation: body.plan_generation,
            replacing: replacing.cloned(),
            _storage: std::sync::Arc::new(storage),
        });
        Ok(())
    }

    /// Reuse the actor's indexed structure observations within one unchanged
    /// decision. The first question funds the snapshot. Drop the last clone
    /// when the query or bound request ends. Re-read after detached work.
    pub(crate) fn decision_routing(
        state: &crate::simulation::SimulationState,
        actor: &str,
        budget: &crate::host::ByteBudget,
        prepared: &mut Option<RoutingScope>,
    ) -> Result<RoutingScope, crate::execution::ExecutionError> {
        if let Some(scope) = prepared {
            return Ok(scope.clone());
        }
        let scope = Self::character_routing(state, actor, budget)?;
        *prepared = Some(scope.clone());
        Ok(scope)
    }

    pub(crate) fn character_routing(
        state: &crate::simulation::SimulationState,
        actor: &str,
        budget: &crate::host::ByteBudget,
    ) -> Result<RoutingScope, crate::execution::ExecutionError> {
        match crate::assembly::routing_observations(state, actor, budget) {
            Ok(observations) => Ok(RoutingScope::Character(observations)),
            Err(crate::execution::ExecutionError::Received(_)) => Ok(RoutingScope::Unavailable),
            Err(error) => Err(error),
        }
    }

    pub fn is_empty(&self) -> bool {
        self.navigation.is_empty() && self.only_navigation_fields()
    }

    pub(crate) fn is_route_only(&self) -> bool {
        !self.navigation.is_empty() && self.only_navigation_fields()
    }

    fn only_navigation_fields(&self) -> bool {
        self.routes.is_empty() && self.only_route_queries()
    }

    /// Safe to skip the physical scene for an observer's route ticket.
    pub fn only_route_queries(&self) -> bool {
        self.sight.is_empty()
            && self.walking.is_empty()
            && self.steering_walls.is_empty()
            && self.flight.is_empty()
            && self.movement_rays.is_empty()
            && self.solid_sphere_sweeps.is_empty()
            && self.support.is_empty()
            && self.standing.is_empty()
            && self.surface_lines.is_empty()
            && self.sight_sweeps.is_empty()
            && self.sound.is_empty()
            && self.features.is_empty()
            && self.feature_ids.is_empty()
            && self.convex_views.is_empty()
            && self.body_sweeps.is_empty()
            && self.standing_columns.is_empty()
            && self.placement_volumes.is_empty()
            && self.placement_stances.is_empty()
            && self.solid_spaces.is_empty()
            && self.assembly_sites.is_empty()
    }
    pub fn new(binding: GeometryBinding) -> Self {
        Self {
            routing: RoutingScope::Physical,
            avoid_exposure: false,
            max_metres: None,
            deferred_origin: None,
            physical_standing_prefix: 0,
            planning_sight_from: None,
            planning_support: false,
            planning_walking: false,
            planning_surface_lines: false,
            navigation_reach: Vec::new(),
            binding,
            sight: Vec::new(),
            walking: Vec::new(),
            steering_walls: Vec::new(),
            flight: Vec::new(),
            movement_rays: Vec::new(),
            solid_sphere_sweeps: Vec::new(),
            support: Vec::new(),
            standing: Vec::new(),
            surface_lines: Vec::new(),
            sight_sweeps: Vec::new(),
            sound: Vec::new(),
            navigation: Vec::new(),
            routes: Vec::new(),
            features: Vec::new(),
            feature_ids: Vec::new(),
            convex_views: Vec::new(),
            body_sweeps: Vec::new(),
            standing_columns: Vec::new(),
            placement_volumes: Vec::new(),
            placement_stances: Vec::new(),
            solid_spaces: Vec::new(),
            assembly_sites: Vec::new(),
        }
    }

    /// Shape checks protect native indexing and NaN/range propagation at the
    /// asynchronous provider boundary. Semantic route/body admission remains
    /// with the actual movement owner after this exact answer has returned.
    pub fn validate_answers(&self, answer: &GeometryAnswers) -> Result<(), GeometryAnswerError> {
        if self.binding != answer.binding {
            return Err(GeometryAnswerError::Stale);
        }
        if self.sight.len() != answer.sight.len()
            || self.walking.len() != answer.walking.len()
            || self.steering_walls.len() != answer.steering_walls.len()
            || self.flight.len() != answer.flight.len()
            || self.movement_rays.len() != answer.movement_rays.len()
            || self.solid_sphere_sweeps.len() != answer.solid_sphere_sweeps.len()
            || self.support.len() != answer.support.len()
            || self.standing.len() != answer.standing.len()
            || self.surface_lines.len() != answer.surface_lines.len()
            || self.sight_sweeps.len() != answer.sight_sweeps.len()
            || self.sound.len() != answer.sound.len()
            || self.navigation.len() != answer.navigation.len()
            || self.routes.len() != answer.routes.len()
            || self.features.len() != answer.features.len()
            || self.feature_ids.len() != answer.feature_ids.len()
            || self.convex_views.len() != answer.convex_views.len()
            || self.body_sweeps.len() != answer.body_sweeps.len()
            || self.standing_columns.len() != answer.standing_columns.len()
            || self.placement_volumes.len() != answer.placement_volumes.len()
            || self.placement_stances.len() != answer.placement_stances.len()
            || self.solid_spaces.len() != answer.solid_spaces.len()
            || self.assembly_sites.len() != answer.assembly_sites.len()
        {
            return Err(GeometryAnswerError::Incomplete);
        }
        let point = |point: &SurfacePoint| {
            point.x.is_finite()
                && point.y.is_finite()
                && point.z.is_finite()
                && !point.surface_id.is_empty()
        };
        if answer.steering_walls.iter().any(|hit| match hit {
            SteeringWallAnswer::Wall { fraction, normal } => {
                !(0.0..=1.0).contains(fraction)
                    || normal.y != 0.0
                    || !(0.0..=1e-8).contains(&(normal.x.hypot(normal.z) - 1.0).abs())
            }
            _ => false,
        }) {
            return Err(GeometryAnswerError::Invalid);
        }
        if answer.solid_sphere_sweeps.iter().flatten().any(|hit| {
            !(0.0..=1.0).contains(&hit.fraction)
                || !crate::values::is_safe_record_id(&hit.collider_id)
                || [hit.point.x, hit.point.y, hit.point.z, hit.normal.x, hit.normal.y, hit.normal.z]
                    .into_iter().any(|value| !value.is_finite())
        }) {
            return Err(GeometryAnswerError::Invalid);
        }
        if answer.movement_rays.iter().flatten().any(|hit| {
            !(0.0..=1.0).contains(&hit.fraction)
                || hit.collider_ids.is_empty()
                || hit.collider_ids.iter().any(String::is_empty)
        }) || answer.placement_stances.iter().zip(&self.placement_stances).any(|(stances, query)| {
            stances.len() > if query.exact.is_some() { 1 } else { 8 }
                || stances.iter().any(|stance| {
                    !point(&stance.stance)
                        || stance.stance.surface_id != query.site.surface_id
                        || ![stance.point.x, stance.point.y, stance.point.z].into_iter().all(f64::is_finite)
                })
        }) || answer.support.iter().flatten().any(|value| !point(value))
            || answer
                .surface_lines
                .iter()
                .flatten()
                .flat_map(|line| &line.path)
                .any(|value| !point(value))
            || answer.sight_sweeps.iter().any(|sweep| {
                sweep
                    .fractions
                    .iter()
                    .any(|value| !value.is_finite() || *value < 0.0 || *value > 1.0)
            })
            || answer
                .sound
                .iter()
                .any(|value| !value.is_finite() || *value < 0.0 || *value > 1.0)
            || answer.navigation.iter().zip(&self.navigation).any(|(answer, request)| {
                match &answer.result {
                    NavigationResult::Reached { path, length, travel } => {
                        !request.accepts_terminal(path, answer.candidate)
                            || !travel.valid_for(*length)
                            || path.iter().any(|value| !point(value))
                    }
                    _ => answer.candidate.is_some(),
                }
            })
            || answer.routes.iter().zip(&self.routes).any(|(result, query)| match result {
                RoutePlan::Reached { path, length, travel, .. } => {
                    !query.accepts_terminal(path) || !travel.valid_for(*length)
                        || path.iter().any(|value| !point(value))
                }
                _ => false,
            })
            || self
                .body_sweeps
                .iter()
                .zip(&answer.body_sweeps)
                .any(|(query, result)| {
                    result.tested > query.bounds.len() as u64
                        || result.fraction.is_some_and(|fraction| {
                            !fraction.is_finite() || !(0.0..=1.0).contains(&fraction)
                        })
                        || match query.mode {
                            BodySweepMode::NearestHit => result.tested != query.bounds.len() as u64,
                            BodySweepMode::FirstHit => {
                                if result.fraction.is_some() {
                                    result.tested == 0
                                } else {
                                    result.tested != query.bounds.len() as u64
                                }
                            }
                        }
                })
            || self
                .standing_columns
                .iter()
                .zip(&answer.standing_columns)
                .any(|(query, result)| {
                    result.as_ref().is_some_and(|result| {
                        match usize::try_from(result.index)
                            .ok()
                            .and_then(|index| query.distances.get(index))
                        {
                            Some(distance) => {
                                // The current physical provider supplies Source's trig
                                // rounding. Reject a different ray and require its exact
                                // selected column, including after an external wait.
                                let direction = result.direction;
                                let rounding = 4.0 * f64::EPSILON;
                                !query.angle.is_finite()
                                    || !(-1.0..=1.0).contains(&direction.x)
                                    || !(-1.0..=1.0).contains(&direction.z)
                                    || (direction.x - query.angle.cos()).abs() > rounding
                                    || (direction.z - query.angle.sin()).abs() > rounding
                                    || result.point.x != query.origin.x + direction.x * distance
                                    || result.point.z != query.origin.z + direction.z * distance
                                    || !point(&result.point)
                            }
                            None => true,
                        }
                    })
                })
        {
            return Err(GeometryAnswerError::Invalid);
        }
        Ok(())
    }
}
