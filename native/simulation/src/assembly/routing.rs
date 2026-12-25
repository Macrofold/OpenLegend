//! Authorize a route input from the same received values that describe a
//! structure to the walker. This read never acquires a new observation.

use super::gate::{GateIntent, GateRead};
use crate::{
    execution::ExecutionError,
    geography::CapturedLayout,
    geometry::SpatialBlocker,
    host::{ByteBudget, ByteReservation},
    reception::CurrentBodyReadScope,
    simulation::SimulationState,
    state::Point,
    worlds::{
        InstalledEvidenceMeaning,
        base_observed::{AssemblyRole, ObservedAssembly},
    },
};
use std::{fmt, mem::size_of, sync::Arc};

pub struct RoutingObservations {
    layouts: Vec<CapturedLayout>,
    _storage: ByteReservation,
}

impl RoutingObservations {
    pub fn blockers(&self) -> impl Iterator<Item = &SpatialBlocker> {
        self.layouts.iter().flat_map(CapturedLayout::shapes)
    }
}

impl fmt::Debug for RoutingObservations {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("RoutingObservations")
            .field("layout_count", &self.layouts.len())
            .finish_non_exhaustive()
    }
}

impl PartialEq for RoutingObservations {
    fn eq(&self, other: &Self) -> bool {
        self.layouts == other.layouts
    }
}

fn read_scope<'a>(
    state: &'a SimulationState,
    actor: &str,
) -> Result<Option<CurrentBodyReadScope<'a>>, ExecutionError> {
    CurrentBodyReadScope::prepare(
        &state.reception,
        &state.physical.entities,
        &state.installed,
        &state.experience,
        &InstalledEvidenceMeaning,
        actor,
    )
    .map_err(Into::into)
}

/// The target's current receipt permits use of this exact revision.
pub(crate) fn observed_boundary<'a>(
    state: &'a SimulationState,
    actor: &str,
    root: &str,
    expected_revision: u64,
) -> Result<Option<&'a ObservedAssembly>, ExecutionError> {
    let Some(scope) = read_scope(state, actor)? else {
        return Ok(None);
    };
    Ok(scope
        .observed_structure(root)?
        .map(|(value, _)| value)
        .filter(|value| {
            matches!(value, ObservedAssembly::GroundedBoundary { revision, .. }
                | ObservedAssembly::Building { revision, .. } if *revision == expected_revision)
        }))
}

/// Verify that every geometric dependency of the canonical gate stance
/// appears on the matched outward receipt. Time, permits and gate effects
/// are still read by the gate action from the current authoritative state.
pub(crate) fn observed_gate_geometry(
    state: &SimulationState,
    actor: &str,
    gate: &GateRead<'_>,
    intent: &GateIntent,
) -> Result<bool, ExecutionError> {
    let Some(ObservedAssembly::GroundedBoundary { shapes, site, .. }) =
        observed_boundary(state, actor, &intent.assembly_id, intent.expected_revision)?
    else {
        return Ok(false);
    };
    if site.surface_id != gate.support {
        return Ok(false);
    }
    let witnessed = |id: &str, role, expected: Point| {
        shapes.iter().any(|shape| {
            if shape.id != id
                || shape.role != role
                || shape.panel.is_some()
                || shape.geometry.is_some()
            {
                return false;
            }
            let center = Point {
                x: (shape.min.x + shape.max.x) / 2.0,
                y: shape.min.y,
                z: (shape.min.z + shape.max.z) / 2.0,
            };
            // Adding a half-width to a fractional origin and removing it can
            // round the last bit. This compares equivalent authored points.
            let epsilon = f64::EPSILON * 32.0;
            [
                (center.x, expected.x),
                (center.y, expected.y),
                (center.z, expected.z),
            ]
            .into_iter()
            .all(|(seen, expected)| (seen - expected).abs() <= epsilon * expected.abs().max(1.0))
        })
    };
    let geometry = gate.family.geometry;
    let leaf = geometry
        .layout(
            gate.frame,
            gate.gate.position,
            gate.family.presentation.binding_size,
        )
        .leaf;
    Ok(witnessed(
        &gate.gate.post_ids[0],
        AssemblyRole::GatePost,
        gate.frame.origin,
    ) && witnessed(
        &gate.gate.post_ids[1],
        AssemblyRole::GatePost,
        gate.frame.point(geometry.section.spacing, 0.0, 0.0),
    ) && witnessed(&intent.item_id, AssemblyRole::Gate, leaf))
}

/// Only a change in the travel geometry invalidates the prepared scene.
/// Re-observation, age and provenance cannot change a route by themselves.
pub(crate) fn routing_observations(
    state: &SimulationState,
    actor: &str,
    budget: &ByteBudget,
) -> Result<Option<Arc<RoutingObservations>>, ExecutionError> {
    let life = state
        .physical
        .entities
        .get(actor)
        .and_then(|body| {
            body.physical_life()
                .or_else(|| body.animal.as_ref().map(|animal| animal.physical_life))
        })
        .ok_or(ExecutionError::MissingActor)?;
    let Some(rows) = state.reception.geography.layouts(actor, life, budget) else {
        return Ok(None);
    };
    let bytes = rows
        .len()
        .checked_mul(size_of::<CapturedLayout>())
        .and_then(|n| n.checked_add(size_of::<RoutingObservations>() + 2 * size_of::<usize>()))
        .ok_or(ExecutionError::Capacity)?;
    let storage = budget.reserve(bytes)?;
    let mut layouts = Vec::new();
    layouts
        .try_reserve_exact(rows.len())
        .map_err(|_| ExecutionError::Capacity)?;
    for row in rows {
        layouts.push(row?);
    }
    Ok(Some(Arc::new(RoutingObservations {
        layouts,
        _storage: storage,
    })))
}
