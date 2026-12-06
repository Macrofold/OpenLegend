//! One physical installation owns item attachments and the new scene. The
//! protected construction receipt is staged before candidate publication.
use super::*;
use crate::assembly::build::Blueprint;
use crate::construction_gather::CompletedAssemblyGate;
use crate::item_holds::{ActionHoldKey, ClaimState};
use crate::state::{Entity, EntitySpatial};

impl CoreMutation<'_> {
    pub(crate) fn place_bound_assembly(
        &mut self,
        actor_id: &str,
        action_id: &str,
        blueprint: &Blueprint,
    ) -> Result<String, ExecutionError> {
        let installed = self.state.installed.clone();
        let definitions = &installed.retained;
        let budget = self.journal.physical.budget.clone();
        let (_, work) = assembly_work(self.state, actor_id, action_id)?;
        let _prepared = budget.reserve(
            blueprint.preparation_bytes()?
                + work.heap_bytes().ok_or(ExecutionError::Capacity)?
                + blueprint.name.storage_bytes()
                + blueprint.description.storage_bytes(),
        )?;
        let mut remaining = work.lots.clone();
        let count = remaining.len();
        let plan = work.plan.clone();
        let family = definitions
            .structures
            .get(&plan.definition.id)
            .ok_or(ExecutionError::Invariant)?;
        let draft = blueprint.preview(definitions).map_err(geometry_problem)?;
        for index in 0..count {
            self.physical().end_item_hold(
                &ActionHoldKey::AssemblyInput(index).id(action_id),
                ClaimState::Consumed,
            )?;
        }
        let mut ids = Vec::with_capacity(draft.parts.len());
        for part in draft.parts {
            self.journal
                .meters
                .charge(&[(crate::work::WorkUnit::Effects, 1)])?;
            let source = remaining
                .iter_mut()
                .find(|lot| lot.quantity > 0 && lot.definition == part.pin)
                .ok_or(ExecutionError::Invariant)?;
            let definition = definitions
                .items
                .get(&part.pin.id)
                .filter(|item| item.pin == part.pin)
                .ok_or(ExecutionError::Invariant)?;
            let id = self.assembly_unit(actor_id, &source.item_id, definition)?;
            ids.push(id);
            source.quantity -= 1;
        }
        if remaining.iter().any(|lot| lot.quantity != 0) {
            return Err(ExecutionError::Invariant);
        }
        let mut ids = ids.into_iter();
        let layout = blueprint
            .layout(family, action_id, |_| {
                ids.next()
                    .ok_or(crate::install::InstallError::CurrentFormat)
            })
            .map_err(geometry_problem)?;
        let physical = &mut self.state.physical;
        let id = physical
            .identity
            .allocate_entity("assembly", |id| physical.entities.get(id).is_some())?
            .id;
        let position = plan.site.point();
        let parts = layout
            .parts
            .iter()
            .map(|part| {
                let slot = layout
                    .body
                    .slot(&part.id)
                    .ok_or(ExecutionError::Invariant)?
                    .to_owned();
                Ok((part.id.clone(), slot, part.local))
            })
            .collect::<Result<Vec<_>, ExecutionError>>()?;
        self.physical().insert_entity(
            Entity {
                id: id.clone(),
                name: blueprint.name.clone(),
                description: Some(blueprint.description.clone()),
                kind: "assembly".into(),
                name_form: None,
                indefinite_article: None,
                spatial: EntitySpatial {
                    body: definitions.item_handling_read.object_body.clone(),
                    heading: plan.heading(),
                    inactive_body: None,
                    soft_footprint: None,
                    local_pose: None,
                    local_avoidance_ready_at: None,
                    flight: None,
                    fall_velocity: None,
                },
                placement: Some(Placement::World {
                    position,
                    support_surface_id: Some(plan.site.surface_id.clone()),
                    revision: 0,
                    motion_continuity_revision: None,
                }),
                item: None,
                heat: None,
                hearth: None,
                actor: None,
                animal: None,
                remains: None,
                resource: None,
                replenisher: None,
                attributes: None,
                container: None,
                inventory_revision: None,
                declared_owner: None,
                retirement: None,
                sensory_progress: None,
                icon: None,
                status_effects: None,
                mechanism_fields: None,
                appearance: None,
                threat: None,
                assembly: Some(Box::new(layout.body)),
                practice_target: None,
            },
            true,
        )?;
        for (part, slot, local) in parts {
            self.attach_assembly_unit(actor_id, &id, &part, &slot, local, &plan.definition)?;
        }

        let physical = &self.state.physical;
        let root = physical
            .entities
            .get(&id)
            .ok_or(ExecutionError::Invariant)?;
        let assembly = root.assembly.as_deref().ok_or(ExecutionError::Invariant)?;
        assembly
            .validate_root(root, &physical.entities, family, physical.header.sim_time)
            .map_err(geometry_problem)?;
        let mut gate_parts = Vec::new();
        if let Assembly::Boundary { gates, .. } = assembly {
            for (leaf, _) in gates {
                let lot = physical
                    .entities
                    .get(leaf)
                    .and_then(|body| body.item.as_ref())
                    .ok_or(ExecutionError::Invariant)?;
                gate_parts.push(CompletedAssemblyGate {
                    item_id: leaf.clone(),
                    definition: lot.definition_pin.clone(),
                    origin_ids: lot
                        .material_origin_ids
                        .clone()
                        .ok_or(ExecutionError::Invariant)?,
                });
            }
        }
        let boundary = matches!(assembly, Assembly::Boundary { .. });
        let handle = physical.entities.handle(&id).ok_or(ExecutionError::Invariant)?;
        let (action, _) = assembly_work(self.state, actor_id, action_id)?;
        self.journal.material_gather.record_assembly(
            actor_id,
            physical.header.sim_time,
            action,
            &id,
            blueprint.operations(),
            gate_parts,
            &budget,
        )?;
        self.journal.physical.reserve(size_of::<Undo>())?;
        let before = self.state.physical.structures.clone();
        self.journal.physical.undo.push(Undo::StructureScene(before.clone()));
        self.publish_structure_geometry(handle, before)?;
        if boundary {
            let scene = self.state.physical.structures.as_ref().ok_or(ExecutionError::Invariant)?;
            for shape in scene.root(&id) {
                let bounds = &shape.bounds;
                let footprint = crate::construction_gather::ConstructionSite {
                    surface_id: plan.site.surface_id.clone(),
                    min_x: bounds.min.x, max_x: bounds.max.x,
                    min_z: bounds.min.z, max_z: bounds.max.z,
                };
                self.journal.material_gather.record_structural_exposure(
                    self.state, actor_id, &id, &shape.id, &footprint, &budget,
                )?;
            }
        }
        Ok(id)
    }
}

fn assembly_work<'a>(
    state: &'a crate::simulation::SimulationState,
    actor: &str,
    action_id: &str,
) -> Result<(&'a crate::state::Action, &'a crate::assembly::build::Work), ExecutionError> {
    let action = state
        .physical
        .entities
        .get(actor)
        .and_then(|body| body.actor.as_ref())
        .and_then(|actor| actor.action.as_ref())
        .filter(|action| action.id == action_id)
        .ok_or(ExecutionError::Invariant)?;
    Ok((
        action,
        action
            .assembly_work
            .as_deref()
            .ok_or(ExecutionError::Invariant)?,
    ))
}

fn geometry_problem(problem: crate::install::InstallError) -> ExecutionError {
    match problem {
        crate::install::InstallError::Capacity => ExecutionError::Capacity,
        _ => ExecutionError::Invariant,
    }
}
