//! Fit every part of one building step, or none. The first step of a new site
//! also saves its plan. Collision, paths, rain cover and remembered ground
//! then change once, in the same turn.
use super::*;
use crate::assembly::building::{BuildingPart, DrawnPlan, prepare::{Fit, Fitting}};
use crate::state::SurfacePoint;
use crate::values::DefinitionPin;

/// Everything the commit needs, copied out of the borrowed preparation.
pub(super) struct BuildingPhase {
    family: DefinitionPin,
    site: SurfacePoint,
    root: Option<String>,
    parts: Vec<Fit>,
    holds: usize,
    opening: Option<(String, String, DrawnPlan)>,
}
impl BuildingPhase {
    pub(super) fn take(
        fitting: Fitting<'_>, family: DefinitionPin, site: SurfacePoint, root: Option<String>, holds: usize,
    ) -> Self {
        let opening = root.is_none().then(|| {
            (fitting.rules.name.clone(), fitting.rules.description.clone(), fitting.plan.clone())
        });
        Self { family, site, root, parts: fitting.parts, holds, opening }
    }
}

impl CoreMutation<'_> {
    pub(super) fn finish_building_step(
        &mut self, actor_id: &str, action_id: &str, phase: BuildingPhase,
    ) -> Result<String, ExecutionError> {
        let actor = self.state.physical.entities.handle(actor_id).ok_or(ExecutionError::Invariant)?;
        let geometry = self.state.physical.structures.clone();
        self.physical().release_action_holds(actor, phase.holds, crate::item_holds::ActionHoldKey::BoundaryInput)?;
        let root = match (phase.root, phase.opening) {
            (Some(id), _) => id,
            (None, Some((name, description, plan))) => {
                let empty = Assembly::Building { family: phase.family.clone(), request_id: action_id.into(),
                    revision: 0, plan, parts: IndexMap::new(), active_edit: None, retired: None };
                self.create_assembly_root(&phase.site, 0., name, description, empty)?
            }
            (None, None) => return Err(ExecutionError::Invariant),
        };
        let mut fitted = Vec::with_capacity(phase.parts.len());
        for Fit { source, role, slot, at } in phase.parts {
            let item_id = self.install_boundary_part(actor_id, &root, &source, &slot, at, &phase.family)?;
            fitted.push(BuildingPart { item_id, role, slot });
        }
        let handle = self.state.physical.entities.handle(&root).ok_or(ExecutionError::Invariant)?;
        self.capture_boundary_topology(handle, geometry.clone())?;
        let Some(Assembly::Building { revision, parts, .. }) = self.state.physical.entities
            .resolve_mut(handle).and_then(|entity| entity.assembly.as_deref_mut())
        else { return Err(ExecutionError::Invariant); };
        for part in fitted {
            if parts.insert(part.item_id.clone(), part).is_some() {
                return Err(ExecutionError::Invariant);
            }
        }
        *revision = successor(*revision)?;
        self.publish_structure_geometry(handle, geometry)?;
        Ok(root)
    }
}
