//! Spend an admitted projectile's penetrating effect through the first
//! continuous stretch of the same fitted body.
use super::regional::RegionalPolicy;
use crate::combat_pose::{FittedContact, PreparedBodyFit, sweep_sphere};
use crate::execution::ExecutionError;
use crate::host::ByteBudget;
use crate::state::Point;
use crate::work::{WorkMeters, WorkUnit};
use std::mem::size_of;

struct TissueSpan {
    enter: f64,
    exit: f64,
    surface: usize,
}

/// After one physical contact wins, inspect only that body's frozen pose.
/// Reserve temporary spans for its actual anatomical shapes and release them
/// at return. A gap in this particular line ends the injury. Overlaps consume
/// effect once in stable entry order, with the winning surface first on a tie.
pub(crate) fn penetration_depth(
    pose: &PreparedBodyFit<'_>,
    frame: f64,
    hit: FittedContact,
    direction: Point,
    length: f64,
    mut effect: f64,
    rules: &RegionalPolicy,
    budget: &ByteBudget,
    meters: &mut WorkMeters,
) -> Result<f64, ExecutionError> {
    let shapes = pose.shapes();
    let Some(entry_rule) = shapes.get(hit.surface).and_then(|shape| rules.get(&shape.region)) else {
        return Ok(0.0);
    };
    if effect <= 0.0 || length <= 0.0 {
        return Ok(0.0);
    }
    let bytes = shapes.len().checked_mul(size_of::<TissueSpan>()).ok_or(ExecutionError::Capacity)?;
    let _storage = budget.reserve(bytes)?;
    let mut spans = Vec::new();
    spans.try_reserve_exact(shapes.len()).map_err(|_| ExecutionError::Capacity)?;
    meters.charge(&[(WorkUnit::Tests, shapes.len() as u64)])?;
    let start = hit.geometry.point;
    let end = Point {
        x: start.x + direction.x * length,
        y: start.y + direction.y * length,
        z: start.z + direction.z * length,
    };
    for (surface, shape) in shapes.iter().enumerate() {
        if shape.guard {
            continue;
        }
        if surface == hit.surface {
            spans.push(TissueSpan {
                enter: 0.0,
                exit: hit.frame.interior_length(start, direction).min(length),
                surface,
            });
            continue;
        }
        let geometry = pose.shape(surface).ok_or(ExecutionError::Invariant)?.frame(frame);
        if let Some(contact) = sweep_sphere(start, end, 0.0, geometry.center, geometry.center, geometry.radius, 0.0..=1.0) {
            spans.push(TissueSpan { enter: contact.enter * length, exit: contact.exit.min(1.0) * length, surface });
        }
    }
    spans.sort_unstable_by(|left, right| {
        left.enter.total_cmp(&right.enter)
            .then_with(|| (left.surface != hit.surface).cmp(&(right.surface != hit.surface)))
            .then_with(|| left.surface.cmp(&right.surface))
    });
    let mut reached = 0.0;
    for span in spans {
        if span.enter > reached {
            break;
        }
        if span.exit <= reached {
            continue;
        }
        let resistance = rules.get(&shapes[span.surface].region).unwrap_or(entry_rule).depth_resistance;
        let span_length = span.exit - reached;
        let cost = span_length * resistance;
        if effect <= cost {
            return Ok(reached + effect / resistance);
        }
        effect -= cost;
        reached = span.exit;
    }
    Ok(reached)
}
