//! Map-bound support and collision data shared by all physical queries.

use super::{Bounds, EPS, Point, SKIN, SpatialError, coordinates, dot, extent, point, scale, sub};
use super::{
    collision::Solid,
    index::{Entry, Node},
};
use openlegend_simulation::{
    geometry::{FinitePanel, GeometryMap, WalkableSurface},
    state::BodyProfile,
};

pub(super) use openlegend_simulation::geometry::PanelPlane as Plane;

fn axis_plane(x: f64, y: f64, z: f64, bound: f64) -> Plane {
    Plane {
        normal: Point { x, y, z },
        bound,
    }
}

pub(super) struct Shape {
    pub id: String,
    pub bounds: Bounds,
    pub planes: [Plane; 6],
    pub vertices: [Point; 8],
    pub edges: Vec<Point>,
    pub surface: Option<usize>,
    pub panel: bool,
    pub sight: bool,
    pub transmission: f64,
    pub solid: Option<Solid>,
}

pub(super) struct StandardSupport {
    pub id: String,
    pub level_id: String,
    pub min_x: f64,
    pub max_x: f64,
    pub min_z: f64,
    pub max_z: f64,
    pub y: f64,
    pub slope_x: f64,
    pub slope_z: f64,
    pub terrain: bool,
}

impl From<&WalkableSurface> for StandardSupport {
    fn from(value: &WalkableSurface) -> Self {
        Self {
            id: value.id.clone(),
            level_id: value.level_id.clone(),
            min_x: value.min_x,
            max_x: value.max_x,
            min_z: value.min_z,
            max_z: value.max_z,
            y: value.y,
            slope_x: value.slope_x,
            slope_z: value.slope_z,
            terrain: value.terrain == Some(true),
        }
    }
}

impl StandardSupport {
    pub(super) fn y_at(&self, x: f64, z: f64) -> f64 {
        self.y + (x - self.min_x) * self.slope_x + (z - self.min_z) * self.slope_z
    }

    pub(super) fn contains(&self, p: Point) -> bool {
        self.min_x - EPS <= p.x
            && p.x <= self.max_x + EPS
            && self.min_z - EPS <= p.z
            && p.z <= self.max_z + EPS
    }

    pub(super) fn point(&self, x: f64, z: f64) -> super::SurfacePoint {
        super::SurfacePoint {
            x,
            y: self.y_at(x, z),
            z,
            surface_id: self.id.clone(),
        }
    }

    fn corners(&self) -> [Point; 4] {
        [
            (self.min_x, self.min_z),
            (self.min_x, self.max_z),
            (self.max_x, self.min_z),
            (self.max_x, self.max_z),
        ]
        .map(|(x, z)| Point {
            x,
            y: self.y_at(x, z),
            z,
        })
    }
}

pub(super) struct Scene {
    opening: std::sync::Arc<SceneData>,
    additions: Option<(Vec<Shape>, Node)>,
    // Only these constructed shapes supplement the release's opening triangles.
    constructed: std::ops::Range<usize>,
}

impl std::ops::Deref for Scene {
    type Target = SceneData;
    fn deref(&self) -> &Self::Target {
        &self.opening
    }
}

pub(super) struct SceneData {
    pub supports: Vec<StandardSupport>,
    pub shapes: Vec<Shape>,
    pub shape_index: Option<Node>,
    supports_index: Option<Node>,
    support_by_id: std::collections::HashMap<String, usize>,
}

const AXES: [Point; 3] = [
    Point {
        x: 1.0,
        y: 0.0,
        z: 0.0,
    },
    Point {
        x: 0.0,
        y: 1.0,
        z: 0.0,
    },
    Point {
        x: 0.0,
        y: 0.0,
        z: 1.0,
    },
];

impl Scene {
    pub(super) fn new<'a>(
        map: &GeometryMap,
        extras: impl Iterator<Item = &'a openlegend_simulation::geometry::SpatialBlocker>,
    ) -> Result<Self, SpatialError> {
        let mut supports: Vec<StandardSupport> =
            map.spatial.surfaces.iter().map(Into::into).collect();
        let mut shapes =
            Vec::with_capacity(map.spatial.surfaces.len() + map.spatial.blockers.len());
        for (index, (surface, s)) in map.spatial.surfaces.iter().zip(&supports).enumerate() {
            let tops = s.corners();
            let vertices = std::array::from_fn(|i| {
                let mut p = tops[i / 2];
                if i % 2 != 0 {
                    p.y = surface.solid_base.unwrap_or(p.y - surface.thickness);
                }
                p
            });
            let bounds = extent(vertices);
            let intercept = s.y - s.min_x * s.slope_x - s.min_z * s.slope_z;
            let solid = Solid::new(
                &bounds,
                (s.slope_x != 0.0 || s.slope_z != 0.0).then_some(vertices.as_slice()),
            )?;
            shapes.push(Shape {
                id: s.id.clone(),
                bounds,
                vertices,
                surface: Some(index),
                panel: false,
                sight: true,
                transmission: surface.acoustic_transmission,
                solid: Some(solid),
                planes: [
                    axis_plane(1.0, 0.0, 0.0, s.max_x),
                    axis_plane(-1.0, 0.0, 0.0, -s.min_x),
                    axis_plane(0.0, 0.0, 1.0, s.max_z),
                    axis_plane(0.0, 0.0, -1.0, -s.min_z),
                    axis_plane(-s.slope_x, 1.0, -s.slope_z, intercept),
                    match surface.solid_base {
                        Some(y) => axis_plane(0.0, -1.0, 0.0, -y),
                        None => {
                            axis_plane(s.slope_x, -1.0, s.slope_z, surface.thickness - intercept)
                        }
                    },
                ],
                edges: vec![
                    Point {
                        y: s.slope_x,
                        ..AXES[0]
                    },
                    Point {
                        y: s.slope_z,
                        ..AXES[2]
                    },
                    AXES[1],
                    AXES[0],
                    AXES[2],
                ],
            });
        }
        Self::append_blockers(&mut shapes, map.spatial.blockers.iter())?;
        let first = shapes.len();
        Self::append_blockers(&mut shapes, extras)?;
        let constructed = first..shapes.len();
        let authored_supports = supports.len();
        for (z, row) in map.tiles.iter().enumerate() {
            for (x, tile) in row.iter().enumerate() {
                let Some(solid) = map
                    .terrain
                    .get(tile)
                    .and_then(|terrain| terrain.solid.as_ref())
                else {
                    continue;
                };
                let (x, z) = (x as f64, z as f64);
                let id = format!("terrain-solid:{x}:{z}");
                let bounds = map.terrain_solid_bounds(x, z, solid.height, EPS);
                if solid.movement {
                    let level_id = supports[..authored_supports]
                        .iter()
                        .find(|s| {
                            s.terrain
                                && s.contains(Point {
                                    x,
                                    y: bounds.min.y,
                                    z,
                                })
                        })
                        .map(|s| s.level_id.clone())
                        .unwrap_or_default();
                    supports.push(StandardSupport {
                        id: id.clone(),
                        level_id,
                        min_x: bounds.min.x,
                        max_x: bounds.max.x,
                        min_z: bounds.min.z,
                        max_z: bounds.max.z,
                        y: bounds.max.y,
                        slope_x: 0.0,
                        slope_z: 0.0,
                        terrain: false,
                    });
                }
                shapes.push(Shape::blocker(
                    id,
                    bounds,
                    None,
                    solid.movement,
                    solid.sight,
                    solid.acoustic_transmission,
                )?);
            }
        }
        if shapes.len() > authored_supports + 256 {
            return Err(SpatialError::InvalidMap);
        }
        let shape_index = Self::index(&shapes);
        let supports_index = Node::build(
            supports
                .iter()
                .enumerate()
                .map(|(id, s)| Entry {
                    id,
                    bounds: extent(s.corners()),
                })
                .collect(),
        );
        let support_by_id = supports
            .iter()
            .enumerate()
            .map(|(id, s)| (s.id.clone(), id))
            .collect();
        Ok(Self {
            opening: std::sync::Arc::new(SceneData {
                supports,
                shapes,
                shape_index,
                supports_index,
                support_by_id,
            }),
            additions: None,
            constructed,
        })
    }

    fn append_blockers<'a>(
        shapes: &mut Vec<Shape>,
        blockers: impl Iterator<Item = &'a openlegend_simulation::geometry::SpatialBlocker>,
    ) -> Result<(), SpatialError> {
        for blocker in blockers {
            let boxes = blocker
                .boxes
                .as_deref()
                .unwrap_or(std::slice::from_ref(&blocker.bounds));
            for bounds in boxes {
                shapes.push(Shape::blocker(
                    blocker.id.clone(),
                    bounds.clone(),
                    blocker.panel.as_ref(),
                    blocker.movement,
                    blocker.sight,
                    blocker.acoustic_transmission,
                )?);
            }
        }
        Ok(())
    }

    fn index(shapes: &[Shape]) -> Option<Node> {
        Node::build(
            shapes
                .iter()
                .enumerate()
                .map(|(id, shape)| Entry {
                    id,
                    bounds: shape.bounds.clone(),
                })
                .collect(),
        )
    }

    /// Share admitted surfaces and solids. Only the remembered wall pieces
    /// need a second index. Empty observations remove previous additions.
    pub(super) fn observed<'a>(
        &self,
        blockers: impl Iterator<Item = &'a openlegend_simulation::geometry::SpatialBlocker>,
    ) -> Result<Self, SpatialError> {
        let mut shapes = Vec::new();
        Self::append_blockers(&mut shapes, blockers)?;
        let constructed = 0..shapes.len();
        let additions = Self::index(&shapes).map(|index| (shapes, index));
        Ok(Self {
            opening: self.opening.clone(),
            additions,
            constructed,
        })
    }

    /// Reuse the collision index for column builds. Physical scenes combine
    /// opening and constructed shapes, observed scenes index additions alone.
    pub(super) fn construction(&self) -> Option<(&Node, &[Shape], std::ops::Range<usize>)> {
        if self.constructed.is_empty() {
            return None;
        }
        let (index, shapes) = match &self.additions {
            Some((shapes, index)) => (index, shapes),
            None => (self.shape_index.as_ref()?, &self.shapes),
        };
        Some((index, shapes, self.constructed.clone()))
    }

    pub(super) fn shape_count(&self) -> usize {
        self.shapes.len()
            + self
                .additions
                .as_ref()
                .map_or(0, |(shapes, _)| shapes.len())
    }

    fn visit_shapes<'a>(
        &'a self,
        intersects: &impl Fn(&Bounds) -> bool,
        mut hit: impl FnMut(&'a Shape) -> bool,
    ) -> bool {
        self.shape_index
            .as_ref()
            .is_some_and(|idx| idx.visit(intersects, &mut |id| hit(&self.shapes[id])))
            || self
                .additions
                .as_ref()
                .is_some_and(|(shapes, idx)| idx.visit(intersects, &mut |id| hit(&shapes[id])))
    }

    pub(super) fn named(&self, id: &str) -> Option<&StandardSupport> {
        self.support_by_id.get(id).map(|i| &self.supports[*i])
    }

    pub(super) fn shape_contains_point(&self, point: Point, id: &str) -> bool {
        let bounds = Bounds {
            min: point,
            max: point,
        };
        self.shape_index.as_ref().is_some_and(|index| {
            index.visit(&|b| super::overlaps(b, &bounds, EPS), &mut |candidate| {
                let shape = &self.shapes[candidate];
                // A clicked exterior face belongs to the shape.
                shape.id == id
                    && shape.sight
                    && shape
                        .planes
                        .iter()
                        .all(|plane| dot(plane.normal, point) <= plane.bound + EPS)
            })
        })
    }

    pub(super) fn supports_in(&self, bounds: &Bounds) -> Vec<&StandardSupport> {
        let mut indices = Vec::new();
        self.visit_supports(bounds, |id, _| indices.push(id));
        indices.sort_unstable();
        indices.into_iter().map(|i| &self.supports[i]).collect()
    }

    /// Visit nearby support tops in index order without allocating candidates.
    /// Callers selecting a single surface use its original index to break ties.
    pub(super) fn visit_supports<'a>(
        &'a self,
        bounds: &Bounds,
        mut visit: impl FnMut(usize, &'a StandardSupport),
    ) {
        self.any_support(bounds, |id, support| {
            visit(id, support);
            false
        });
    }

    pub(super) fn any_support<'a>(
        &'a self,
        bounds: &Bounds,
        mut visit: impl FnMut(usize, &'a StandardSupport) -> bool,
    ) -> bool {
        self.supports_index.as_ref().is_some_and(|index| {
            index.visit(&|b| super::overlaps(b, bounds, EPS), &mut |id| {
                visit(id, &self.supports[id])
            })
        })
    }

    pub(super) fn visit_segment<'a>(
        &'a self,
        from: Point,
        to: Point,
        body: Option<&BodyProfile>,
        hit: &mut impl FnMut(&'a Shape, (f64, f64)) -> bool,
    ) -> bool {
        let from_xyz = coordinates(from);
        let delta = coordinates(sub(to, from));
        let radius = body.map_or(0.0, |b| b.radius);
        let height = body.map_or(0.0, |b| b.height);
        let skin = if body.is_some() { SKIN } else { 0.0 };
        let intersects = |bounds: &Bounds| {
            let low = coordinates(bounds.min);
            let high = coordinates(bounds.max);
            let mut enter: f64 = 0.0;
            let mut exit: f64 = 1.0;
            for i in 0..3 {
                let min = low[i] - if i == 1 { height } else { radius } - skin - EPS;
                let max = high[i] + if i == 1 { 0.0 } else { radius } + skin + EPS;
                if delta[i].abs() < EPS {
                    if from_xyz[i] < min || from_xyz[i] > max {
                        return false;
                    }
                } else {
                    let a = (min - from_xyz[i]) / delta[i];
                    let b = (max - from_xyz[i]) / delta[i];
                    enter = enter.max(a.min(b));
                    exit = exit.min(a.max(b));
                    if enter > exit {
                        return false;
                    }
                }
            }
            true
        };
        self.visit_shapes(&intersects, |shape| {
            clip(from, to, &shape.planes, body).is_some_and(|range| hit(shape, range))
        })
    }

    pub(super) fn visit_swept_sphere<'a>(
        &'a self,
        from: Point,
        to: Point,
        radius: f64,
        mut visit: impl FnMut(&'a Shape),
    ) {
        let bounds = Bounds {
            min: Point {
                x: from.x.min(to.x) - radius,
                y: from.y.min(to.y) - radius,
                z: from.z.min(to.z) - radius,
            },
            max: Point {
                x: from.x.max(to.x) + radius,
                y: from.y.max(to.y) + radius,
                z: from.z.max(to.z) + radius,
            },
        };
        self.visit_shapes(
            &|candidate| super::overlaps(candidate, &bounds, EPS),
            |shape| {
                visit(shape);
                false
            },
        );
    }
}

impl Shape {
    fn blocker(
        id: String,
        bounds: Bounds,
        panel: Option<&FinitePanel>,
        movement: bool,
        sight: bool,
        transmission: f64,
    ) -> Result<Self, SpatialError> {
        let (vertices, planes, edges) = if let Some(panel) = panel {
            let prism = panel.prism().ok_or(SpatialError::InvalidMap)?;
            (prism.vertices, prism.planes, Vec::from(prism.edges))
        } else {
            let low = coordinates(bounds.min);
            let high = coordinates(bounds.max);
            let vertices = std::array::from_fn(|i| {
                point(std::array::from_fn(|axis| {
                    if i & (1 << axis) == 0 {
                        low[axis]
                    } else {
                        high[axis]
                    }
                }))
            });
            let planes = std::array::from_fn(|i| {
                if i % 2 == 0 {
                    Plane::at(AXES[i / 2], bounds.max)
                } else {
                    Plane::at(scale(AXES[i / 2], -1.0), bounds.min)
                }
            });
            (vertices, planes, AXES.to_vec())
        };
        let solid = if movement {
            Some(Solid::new(
                &bounds,
                panel.is_some().then_some(vertices.as_slice()),
            )?)
        } else {
            None
        };
        Ok(Self {
            id,
            bounds,
            planes,
            edges,
            vertices,
            surface: None,
            panel: panel.is_some(),
            sight,
            transmission,
            solid,
        })
    }
}

pub(super) fn clip(
    from: Point,
    to: Point,
    planes: &[Plane],
    body: Option<&BodyProfile>,
) -> Option<(f64, f64)> {
    let (mut enter, mut exit): (f64, f64) = (0.0, 1.0);
    let delta = sub(to, from);
    for plane in planes {
        let n = plane.normal;
        let expansion = body.map_or(0.0, |b| {
            (b.radius + SKIN) * (n.x.abs() + n.z.abs())
                + (-n.y * b.height).max(0.0)
                + n.y.abs() * SKIN
        });
        let origin = dot(n, from);
        let slope = dot(n, delta);
        let limit = plane.bound + expansion - EPS;
        if slope.abs() < EPS {
            if origin > limit {
                return None;
            }
        } else {
            let t = (limit - origin) / slope;
            if slope < 0.0 {
                enter = enter.max(t);
            } else {
                exit = exit.min(t);
            }
            if enter > exit {
                return None;
            }
        }
    }
    (enter <= 1.0 && exit >= 0.0).then_some((enter.max(0.0), exit.min(1.0)))
}
