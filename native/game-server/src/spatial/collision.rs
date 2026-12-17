//! Shape queries from the same Parry implementation used by Rapier JS 0.20.0.
//! Positions and velocities are computed in f64 then handed to the f32 solver
//! at the same boundary as the pinned JavaScript adapter.

use openlegend_simulation::geometry::ground_sweep::disjoint_box;
use parry3d::{
    math::{Pose, Vector},
    query::{self, ShapeCastOptions},
    shape::{Ball, Capsule, Cuboid, Cylinder, Shape, SharedShape},
};

use super::scene::Plane;
use super::{Bounds, EPS, Point, SKIN, SpatialError, add, distance, dot, scale, sub};
use openlegend_simulation::state::BodyProfile;

#[derive(PartialEq, Eq)]
enum InitialContact {
    Strict,
    GroundSkin,
    Occupant,
}

fn vector(p: Point) -> Vector {
    Vector::new(p.x as f32, p.y as f32, p.z as f32)
}

pub(super) struct SweepHit {
    pub fraction: f64,
    pub normal: Point,
}

pub(super) struct Solid {
    pose: Pose,
    shape: SharedShape,
}

impl Solid {
    pub(super) fn new(bounds: &Bounds, convex: Option<&[Point]>) -> Result<Self, SpatialError> {
        let centre = scale(add(bounds.min, bounds.max), 0.5);
        let shape = match convex {
            Some(points) => SharedShape::convex_hull(
                &points
                    .iter()
                    .map(|p| vector(sub(*p, centre)))
                    .collect::<Vec<_>>(),
            )
            .ok_or(SpatialError::InvalidMap)?,
            None => {
                let half = scale(sub(bounds.max, bounds.min), 0.5);
                SharedShape::cuboid(half.x as f32, half.y as f32, half.z as f32)
            }
        };
        Ok(Self {
            pose: Pose::from_translation(vector(centre)),
            shape,
        })
    }

    pub(super) fn intersects_upright(&self, foot: Point, radius: f64, height: f64) -> bool {
        upright_contact(&self.pose, self.shape.as_ref(), foot, radius, height)
    }

    pub(super) fn intersects_box(&self, bounds: &Bounds) -> bool {
        let centre = scale(add(bounds.min, bounds.max), 0.5);
        let shape = Cuboid::new(vector(scale(sub(bounds.max, bounds.min), 0.5)));
        query::contact(
            &Pose::from_translation(vector(centre)), &shape,
            &self.pose, self.shape.as_ref(), 0.0,
        ).expect("supported box contact").is_some_and(|contact| f64::from(contact.dist) < -EPS)
    }

    pub(super) fn sweep(
        &self, from: Point, to: Point, body: &BodyProfile, can_leave_skin: bool,
    ) -> Option<SweepHit> {
        let initial_contact = if can_leave_skin {
            InitialContact::GroundSkin
        } else {
            InitialContact::Strict
        };
        sweep(
            &self.pose,
            self.shape.as_ref(),
            from,
            to,
            body,
            initial_contact,
        )
    }

    pub(super) fn sweep_sphere(
        &self, from: Point, to: Point, radius: f64,
    ) -> Option<(f64, Point, Point)> {
        let sphere = Ball::new(radius as f32);
        let pose = Pose::from_translation(vector(from));
        let velocity = vector(sub(to, from));
        let world = |point: Vector| Point {
            x: f64::from(point.x),
            y: f64::from(point.y),
            z: f64::from(point.z),
        };
        if let Some(contact) = query::contact(&pose, &sphere, &self.pose, self.shape.as_ref(), 0.0)
            .expect("supported sphere and solid")
        {
            // A strike beginning inside cover is obstructed. Mere contact at
            // the start only blocks if its surface is moving inward.
            return (contact.dist < 0.0 || contact.normal1.dot(velocity) > 0.0)
                .then(|| (0.0, world(contact.point2), world(contact.normal2)));
        }
        let hit = query::cast_shapes(
            &pose,
            velocity,
            &sphere,
            &self.pose,
            Vector::ZERO,
            self.shape.as_ref(),
            ShapeCastOptions {
                max_time_of_impact: 1.0,
                target_distance: 0.0,
                stop_at_penetration: true,
                compute_impact_geometry_on_penetration: true,
            },
        )
        .expect("supported sphere and solid")?;
        Some((
            f64::from(hit.time_of_impact),
            world(self.pose.translation + self.pose.rotation * hit.witness2),
            world(self.pose.rotation * hit.normal2),
        ))
    }
}

/// A shallow ground contact can produce a noisy cast normal at a flat wall.
/// Prove the whole step stays on the clear side of one actual solid face.
pub(super) fn clears_ground_face(planes: &[Plane], from: Point, to: Point, body: &BodyProfile) -> bool {
    let span = sub(to, from);
    let tolerance = EPS * distance(from, to);
    let half_height = body.height / 2.0;
    planes.iter().any(|plane| {
        let normal = plane.normal;
        let horizontal = normal.x.hypot(normal.z);
        let vertical = normal.y.abs();
        let length = horizontal.hypot(vertical);
        let advance = dot(normal, span);
        if advance < -tolerance * length {
            return false;
        }
        let reach = if half_height >= body.radius {
            body.radius * length + (half_height - body.radius) * vertical
        } else {
            body.radius * horizontal + half_height * vertical
        };
        let closest = dot(normal, from) + normal.y * half_height + advance.min(0.0) - reach;
        closest - plane.bound > SKIN / 2.0 * length
    })
}

pub(super) fn box_intersects_upright(bounds: &Bounds, foot: Point, radius: f64, height: f64) -> bool {
    let centre = scale(add(bounds.min, bounds.max), 0.5);
    let shape = Cuboid::new(vector(scale(sub(bounds.max, bounds.min), 0.5)));
    upright_contact(&Pose::from_translation(vector(centre)), &shape, foot, radius, height)
}

fn upright_contact(other_pose: &Pose, other: &dyn Shape, foot: Point, radius: f64, height: f64) -> bool {
    let centre = Point { y: foot.y + height / 2.0, ..foot };
    let cylinder = Cylinder::new((height / 2.0) as f32, radius as f32);
    query::contact(&Pose::from_translation(vector(centre)), &cylinder, other_pose, other, 0.0)
        .expect("supported upright placement contact")
        .is_some_and(|contact| f64::from(contact.dist) < -1e-5)
}

/// Distance to an interval and its rate of change along this step. A negative
/// distance is inside. At an exact tie either separating face is available.
fn axis_gap(from: f64, step: f64, low: f64, high: f64) -> (f64, f64) {
    let left = low - from;
    let right = from - high;
    if left > right {
        (left, -step)
    } else if right > left {
        (right, step)
    } else {
        (right, step.abs())
    }
}

fn outer_gap(a: (f64, f64), b: (f64, f64)) -> (f64, f64) {
    if a.0 > b.0 {
        a
    } else if b.0 > a.0 {
        b
    } else {
        (a.0, a.1.max(b.1))
    }
}

/// Outside the box the closest feature can be a face, an edge or a corner.
/// Inside, its nearest exit face supplies the direction that reduces overlap.
fn rounded_gap<const N: usize>(axes: [(f64, f64); N], radius: f64) -> (f64, f64) {
    let distance = axes
        .iter()
        .map(|a| a.0.max(0.0).powi(2))
        .sum::<f64>()
        .sqrt();
    if distance > 0.0 {
        let rate = axes.iter().map(|a| a.0.max(0.0) / distance * a.1).sum();
        (distance - radius, rate)
    } else {
        let (gap, rate) = axes
            .into_iter()
            .reduce(outer_gap)
            .expect("at least two axes");
        (gap - radius, rate)
    }
}

/// At touching feet a single-precision cast can miss even a full inward step.
/// Classify the starting contact in the original world coordinates. Distance to
/// this convex occupied box cannot decrease later on a straight separating leg.
fn initial_occupant_hit(
    bounds: &Bounds,
    from: Point,
    to: Point,
    body: &BodyProfile,
) -> Option<bool> {
    let step = sub(to, from);
    let x = axis_gap(from.x, step.x, bounds.min.x, bounds.max.x);
    let z = axis_gap(from.z, step.z, bounds.min.z, bounds.max.z);
    let radius = body.radius + SKIN;
    let (gap, rate) = if body.height >= 2.0 * body.radius {
        let y = axis_gap(
            from.y,
            step.y,
            bounds.min.y - (body.height - body.radius),
            bounds.max.y - body.radius,
        );
        rounded_gap([x, y, z], radius)
    } else {
        let y = axis_gap(
            from.y,
            step.y,
            bounds.min.y - body.height - SKIN,
            bounds.max.y + SKIN,
        );
        outer_gap(rounded_gap([x, z], radius), y)
    };
    let rounding =
        f64::from(f32::EPSILON) * (1.0 + from.x.abs().max(from.y.abs()).max(from.z.abs())) * 4.0;
    if gap > rounding {
        return None;
    }
    let tangent = f64::EPSILON * (step.x.abs() + step.y.abs() + step.z.abs()) * 8.0;
    Some(if gap <= -SKIN / 2.0 {
        rate <= tangent
    } else {
        rate < -tangent
    })
}

pub(super) fn sweep_box(
    bounds: &Bounds,
    from: Point,
    to: Point,
    body: &BodyProfile,
) -> Option<f64> {
    if disjoint_box(bounds, from, to, body) {
        return None;
    }
    if let Some(blocked) = initial_occupant_hit(bounds, from, to, body) {
        return blocked.then_some(0.0);
    }
    let centre = scale(add(bounds.min, bounds.max), 0.5);
    let shape = Cuboid::new(vector(scale(sub(bounds.max, bounds.min), 0.5)));
    sweep(
        &Pose::from_translation(vector(centre)),
        &shape,
        from,
        to,
        body,
        InitialContact::Occupant,
    )
    .map(|hit| hit.fraction)
}

fn sweep(
    other_pos: &Pose,
    other: &dyn Shape,
    from: Point,
    to: Point,
    body: &BodyProfile,
    initial_contact: InitialContact,
) -> Option<SweepHit> {
    let centre = Point {
        y: from.y + body.height / 2.0,
        ..from
    };
    let pos = Pose::from_translation(vector(centre));
    let velocity = sub(to, from);
    let radius = (body.radius + SKIN) as f32;
    let capsule;
    let cylinder;
    let shape: &dyn Shape = if body.height >= 2.0 * body.radius {
        capsule = Capsule::new_y((body.height / 2.0 - body.radius) as f32, radius);
        &capsule
    } else {
        cylinder = Cylinder::new((body.height / 2.0 + SKIN) as f32, radius);
        &cylinder
    };
    // The finite shapes here implement both queries through Parry's support maps.
    if velocity.x.abs() + velocity.y.abs() + velocity.z.abs() < 1e-9 {
        let contact =
            query::contact(&pos, shape, other_pos, other, 0.0).expect("supported shape contact")?;
        // A valid resting point must retain the same clearance as a tangent
        // step. Otherwise the endpoint check can strand the next movement.
        let separation = f64::from(contact.dist);
        let blocked = if initial_contact != InitialContact::Strict {
            separation <= -SKIN / 2.0
        } else {
            separation < -EPS
        };
        blocked.then(|| sweep_hit(0.0, contact.normal2))
    } else {
        let velocity = vector(velocity);
        let hit = query::cast_shapes(
            &pos,
            velocity,
            shape,
            other_pos,
            Vector::ZERO,
            other,
            ShapeCastOptions {
                max_time_of_impact: 1.0,
                target_distance: 0.0,
                stop_at_penetration: true,
                compute_impact_geometry_on_penetration: true,
            },
        )
        .expect("supported shape cast")?;
        if initial_contact != InitialContact::Strict && hit.time_of_impact == 0.0 {
            let inward = hit.normal1.dot(velocity);
            let gap = (other_pos.translation - pos.translation + other_pos.rotation * hit.witness2
                - hit.witness1)
                .dot(hit.normal1);
            let tolerance = EPS as f32 * velocity.length();
            // A separating or tangent leg may leave half a skin of rounded contact.
            let leaves_skin = inward <= tolerance && gap - inward.max(0.0) > -(SKIN as f32) / 2.0;
            // A smaller mover can settle against another body's box corner and
            // leave that body's reverse sweep already intersecting its box. Let
            // the body separate only when the contact gap grows across the leg.
            // Static solids and inward or stationary moves keep their checks.
            let separates_occupant =
                initial_contact == InitialContact::Occupant && gap < 0.0 && inward < -tolerance;
            if leaves_skin || separates_occupant {
                return None;
            }
        }
        Some(sweep_hit(hit.time_of_impact, other_pos.rotation * hit.normal2))
    }
}

fn sweep_hit(fraction: f32, normal: Vector) -> SweepHit {
    SweepHit {
        fraction: f64::from(fraction),
        normal: Point { x: f64::from(normal.x), y: f64::from(normal.y), z: f64::from(normal.z) },
    }
}
