//! Spend an admitted projectile's penetrating effect through the first
//! continuous stretch of the same fitted body.
use super::regional::RegionalPolicy;
use crate::combat_pose::{FittedContact, PreparedBodyFit, sweep_sphere};
use crate::execution::ExecutionError;
use crate::host::retained_size::heap_record;
use crate::host::ByteBudget;
use crate::simulation::SimulationState;
use crate::state::{Entity, Point};
use crate::values::DefinitionPin;
use crate::work::{WorkMeters, WorkUnit};
use serde::Deserialize;
use std::mem::size_of;

#[derive(Debug)]
pub(crate) struct FittedWear {
    pub item: DefinitionPin,
    pub material: WearMaterial,
}

heap_record!(FittedWear { item });

#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct WearMaterial {
    resistance_per_metre: f64,
    glance_below_cosine: f64,
}

impl WearMaterial {
    pub(crate) fn valid(self) -> bool {
        self.resistance_per_metre.is_finite() && self.resistance_per_metre > 0.0
            && (0.0..=1.0).contains(&self.glance_below_cosine)
    }
}

/// The fit identifies one exact installed wearable. Inspect only the existing
/// direct-equipped index, never carried items or bag contents. The result is
/// valid for the same candidate and must be read again at actual settlement.
pub(crate) fn active_wear<'a>(state: &'a SimulationState, body: &Entity) -> Option<&'a FittedWear> {
    let binding = state.installed.manifest.fitted_worn_for_body(body)?;
    state.inventory.children(&state.physical.entities, &body.id, true).any(|item| {
        item.retirement.is_none() && item.item.as_ref().is_some_and(|lot| lot.definition_pin == binding.item)
    }).then_some(binding)
}

/// Read the appearance key for a presentation caller that already admits
/// this body and may disclose the worn surface. Grants stay with the caller.
pub(crate) fn fitted_worn_appearance<'a>(state: &'a SimulationState, body: &Entity) -> Option<&'a str> {
    active_wear(state, body).map(|wear| wear.item.id.as_str())
}

pub(crate) enum WearContact {
    Stopped { glanced: bool },
    Tissue { entry: FittedContact, travelled: f64, effect: f64 },
}

/// Resolve the selected exterior surface before paying for tissue. Use the
/// forward chord of this one surface, clipped where anatomy begins. A shape
/// overlapping tissue does not charge its material again inside the body.
/// The pose contains no active attachments for the downstream tissue search.
pub(crate) fn worn_contact(
    material: WearMaterial,
    pose: &PreparedBodyFit<'_>,
    frame: f64,
    hit: FittedContact,
    direction: Point,
    length: f64,
    effect: f64,
    meters: &mut WorkMeters,
) -> Result<WearContact, ExecutionError> {
    let normal = hit.geometry.normal;
    let cosine = -(direction.x * normal.x + direction.y * normal.y + direction.z * normal.z);
    if cosine < material.glance_below_cosine {
        return Ok(WearContact::Stopped { glanced: true });
    }
    if effect <= 0.0 || length <= 0.0 {
        return Ok(WearContact::Stopped { glanced: false });
    }
    let start = hit.geometry.point;
    // This first wearable trial is close fitted. A shot that crosses its
    // far side before reaching anatomy ends at the garment with no wound.
    let chord = hit.frame.interior_length(start, direction).min(length);
    let end = Point {
        x: start.x + direction.x * chord,
        y: start.y + direction.y * chord,
        z: start.z + direction.z * chord,
    };
    let Some(entry) = pose.first_contact_at(frame, [start, end], 0.0..=1.0, meters)? else {
        return Ok(WearContact::Stopped { glanced: false });
    };
    let travelled = entry.geometry.enter * chord;
    let residual = effect - material.resistance_per_metre * travelled;
    if residual <= 0.0 {
        Ok(WearContact::Stopped { glanced: false })
    } else {
        Ok(WearContact::Tissue { entry, travelled, effect: residual })
    }
}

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
        if shape.guard || pose.is_worn_surface(surface) {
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
