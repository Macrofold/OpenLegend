//! Release-time spread for weapons with an installed handling curve.
use crate::execution::CoreMutation;
use crate::state::Point;
use crate::status::PracticeSpread;
use serde::Serialize;

/// Private effective values for one eligible shooter and equipped weapon.
#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AimSpread {
    pub quick_radius: f64,
    pub settled_radius: f64,
    pub settle_seconds: f64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub ready_at: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub origin: Option<Point>,
}

impl AimSpread {
    pub(crate) fn for_rank(profile: &PracticeSpread, rank: u64) -> Self {
        let rank = usize::from(rank > 0);
        Self {
            quick_radius: profile.quick_radius_degrees[rank],
            settled_radius: profile.settled_radius_degrees[rank],
            settle_seconds: profile.settling_seconds,
            ready_at: None,
            origin: None,
        }
    }

    pub(crate) fn radius(self, profile: &PracticeSpread, held: f64, score: f64) -> f64 {
        let fraction = (held / self.settle_seconds).clamp(0.0, 1.0);
        let radius = self.quick_radius + (self.settled_radius - self.quick_radius) * fraction;
        radius * (1.0 + score.max(0.0) * (profile.excellent_factor - 1.0)
            - score.min(0.0) * (profile.poor_factor - 1.0))
    }
}

pub(crate) fn for_weapon(
    state: &crate::simulation::SimulationState,
    actor: &crate::state::Entity,
    tool: &crate::values::DefinitionPin,
) -> Option<AimSpread> {
    let (profile, rank) = super::practice::spread_for_tool(state, actor, tool)?;
    Some(AimSpread::for_rank(profile, rank))
}

/// Uses exactly two saved random draws. Call only in the journaled release,
/// after approval and stock checks. No caller needs to store the sampled offset.
pub(crate) fn apply(core: &mut CoreMutation<'_>, flight: &mut super::ProjectileFlight, degrees: f64) {
    let forward = flight.direction;
    let right = unit(if forward.y.abs() < 0.9 {
        Point { x: forward.z, y: 0.0, z: -forward.x }
    } else {
        Point { x: 0.0, y: -forward.z, z: forward.y }
    });
    let up = Point {
        x: forward.y * right.z - forward.z * right.y,
        y: forward.z * right.x - forward.x * right.z,
        z: forward.x * right.y - forward.y * right.x,
    };
    let mut physical = core.physical();
    let distance = physical.draw().sqrt() * degrees.to_radians().tan();
    let (sin, cos) = (physical.draw() * std::f64::consts::TAU).sin_cos();
    let x = cos * distance;
    let y = sin * distance;
    flight.direction = unit(Point {
        x: forward.x + x * right.x + y * up.x,
        y: forward.y + x * right.y + y * up.y,
        z: forward.z + x * right.z + y * up.z,
    });
    flight.spread_radius = Some(degrees);
}

fn unit(point: Point) -> Point {
    let length = (point.x * point.x + point.y * point.y + point.z * point.z).sqrt();
    Point { x: point.x / length, y: point.y / length, z: point.z / length }
}
