//! The physical root, installed parts and spatial cut advance in the same turn.
use super::*;
use crate::assembly::{BoundaryJoint, BoundaryPart, Gate, GateSection, JointKind, Panel, Section};
use crate::assembly::construction::{BoundaryPlan, prepare::{CampEdit, PreparedEdit, Topology}};
use crate::construction_gather::ConstructionSite;
use crate::state::{Entity, EntitySpatial, SurfacePoint};

impl CoreMutation<'_> {
    /// All work, exact holds, competing edits and geometry have been admitted.
    /// The prepared operation is reconstructed once from the same current cut.
    pub(crate) fn finish_boundary_phase(
        &mut self, actor_id: &str, action_id: &str, budget: &ByteBudget,
    ) -> Result<String, ExecutionError> {
        let state = &*self.state;
        let actor = state.physical.entities.get(actor_id).ok_or(ExecutionError::MissingActor)?;
        let action = actor.actor.as_ref().and_then(|body| body.action.as_ref())
            .filter(|action| action.id == action_id).ok_or(ExecutionError::Invariant)?;
        let work = action.assembly_phase.as_deref().ok_or(ExecutionError::Invariant)?;
        let preparation = crate::assembly::construction::prepare::prepare(
            state, actor_id, &work.plan, Some((action_id, work)), budget,
        )?.map_err(|_| ExecutionError::Invariant)?;
        let site = work.plan.site();
        let _execution = budget.reserve(
            preparation._funding.bytes().checked_mul(2).ok_or(ExecutionError::Capacity)?
                + action_id.len() * 4 + actor_id.len() * 4,
        )?;
        let family = preparation.family.clone();
        let site = site.clone();
        let root = work.plan.root().map(str::to_owned);
        let CampEdit { rules, parts, topology, .. } = match preparation.edit {
            PreparedEdit::Camp(edit) => edit,
            PreparedEdit::Building(fitting) => {
                let phase = building::BuildingPhase::take(fitting, family, site, root, work.materials.len());
                return self.finish_building_step(actor_id, action_id, phase);
            }
        };
        let BoundaryPlan::Grounded { orientation, .. } = &work.plan else { return Err(ExecutionError::Invariant); };
        let heading = crate::assembly::construction::heading(*orientation);
        let name = rules.name.clone();
        let description = rules.description.clone();
        let host_shape = parts.iter().map(|part| {
            (part.prior_item.to_owned(), part.role, part.slot.clone(), part.local)
        }).collect::<Vec<_>>();
        let topology = match topology {
            Topology::Post => InstalledPhase::Post,
            Topology::Panel { section, from, to, role } => InstalledPhase::Panel {
                section, from: from.to_owned(), to: to.to_owned(), role,
            },
            Topology::Gate { section, from, to, third, parking } => InstalledPhase::Gate {
                section, posts: [from.to_owned(), to.to_owned(), third.to_owned()], parking: parking.to_owned(),
            },
            Topology::Repair { item, condition, value, tool } => {
                let selected = item.to_owned();
                let condition = condition.clone();
                let amounts = work.materials.iter().filter(|input| input.item_id != tool)
                    .map(|input| (input.item_id.clone(), input.quantity)).collect();
                let root = root.ok_or(ExecutionError::Invariant)?;
                let count = work.materials.len();
                let handle = state.physical.entities.handle(actor_id).ok_or(ExecutionError::Invariant)?;
                return self.repair_boundary(actor_id, action_id, &root, &selected, &condition, value, amounts, handle, count);
            }
            Topology::Lowered { item, pile, destination } => {
                let root = root.ok_or(ExecutionError::Invariant)?;
                let item = item.to_owned();
                let destination = destination.unwrap_or(pile).to_owned();
                return self.reclaim_lowered_boundary(actor_id, &root, &item, &destination);
            }
            Topology::Reclaim { selected, items, section, destination } => {
                let removed = items.into_iter().map(str::to_owned).collect::<Vec<_>>();
                let selected = selected.to_owned();
                let section = section.map(str::to_owned);
                let destination = destination.map(str::to_owned);
                let root = root.ok_or(ExecutionError::Invariant)?;
                let stance = action.destination.as_ref().ok_or(ExecutionError::Invariant)?.physical().clone();
                return self.reclaim_boundary(actor_id, &root, &selected, removed, section.as_deref(), destination, &stance, budget);
            }
        };
        let hold_count = work.materials.len();
        let actor_handle = state.physical.entities.handle(actor_id).ok_or(ExecutionError::Invariant)?;
        let begin_geometry = state.physical.structures.clone();
        self.physical().release_action_holds(actor_handle, hold_count, crate::item_holds::ActionHoldKey::BoundaryInput)?;
        let root = match root {
            Some(id) => id,
            None => {
                let empty = Assembly::Boundary { family: family.clone(), request_id: action_id.into(),
                    revision: 0, next_section: 0, parts: IndexMap::new(), joints: IndexMap::new(),
                    sections: IndexMap::new(), gates: IndexMap::new(), lowered_ids: indexmap::IndexSet::new(),
                    active_edit: None, retired: None };
                self.create_assembly_root(&site, heading, name, description, empty)?
            }
        };
        let mut installed_parts = Vec::with_capacity(host_shape.len());
        for (source, role, slot, local) in host_shape {
            let item = self.install_boundary_part(actor_id, &root, &source, &slot, local, &family)?;
            installed_parts.push(BoundaryPart { item_id: item, role, slot });
        }
        let handle = self.state.physical.entities.handle(&root).ok_or(ExecutionError::Invariant)?;
        self.capture_boundary_topology(handle, begin_geometry.clone())?;
        let frozen = self.state.physical.entities.resolve_mut(handle).ok_or(ExecutionError::Invariant)?;
        let Some(Assembly::Boundary { revision, next_section, parts, joints, sections, gates, .. }) = frozen.assembly.as_deref_mut()
        else { return Err(ExecutionError::Invariant); };
        match topology {
        InstalledPhase::Post => {},
        InstalledPhase::Panel { section, from, to, role } => {
            let (panel, ties) = installed_parts.split_first().ok_or(ExecutionError::Invariant)?;
            let rules = &self.state.installed.retained.structures.get(&family.id).ok_or(ExecutionError::Invariant)?.rules;
            let crate::assembly::family::FamilyRules::Boundary(rules) = rules else { return Err(ExecutionError::Invariant); };
            let panel_id = panel.item_id.clone();
            let binding_ids = ties.iter().map(|tie| tie.item_id.clone()).collect();
            for (index, tie) in ties.iter().enumerate() {
                let support = match rules.joints.panel_ties[index].end {
                    0 => from.clone(), 1 => to.clone(), _ => return Err(ExecutionError::Invariant),
                };
                joints.insert(tie.slot.clone(), BoundaryJoint {
                    id: tie.slot.clone(), kind: JointKind::PanelEnd, part_id: panel_id.clone(),
                    support_id: support, binding_id: tie.item_id.clone(), index: index as u8,
                });
            }
            let value = Panel { id: section.clone(), from_post_id: from, to_post_id: to, panel_id, binding_ids };
            sections.insert(section, if role == crate::assembly::BoundaryRole::AccessPanel {
                Section::AccessPanel(value)
            } else { Section::Panel(value) });
            *next_section = successor(*next_section)?;
        }
        InstalledPhase::Gate { section, posts, parking } => {
            let [leaf, first, second, ties @ ..] = installed_parts.as_slice() else {
                return Err(ExecutionError::Invariant);
            };
            let leaf = leaf.item_id.clone();
            let rails = [first.item_id.clone(), second.item_id.clone()];
            let bindings: [String; 6] = ties.iter().map(|tie| tie.item_id.clone()).collect::<Vec<_>>()
                .try_into().map_err(|_| ExecutionError::Invariant)?;
            for (index, tie) in ties.iter().enumerate() {
                let (kind, part, support) = if index < 4 {
                    (JointKind::RunnerPost, rails[index / 2].clone(), posts[[0, 1, 1, 2][index]].clone())
                } else { (JointKind::LeafHanger, leaf.clone(), rails[0].clone()) };
                joints.insert(tie.slot.clone(), BoundaryJoint {
                    id: tie.slot.clone(), kind, part_id: part, support_id: support,
                    binding_id: tie.item_id.clone(), index: index as u8,
                });
            }
            let gate_section = GateSection { id: section.clone(), from_post_id: posts[0].clone(),
                to_post_id: posts[1].clone(), gate_id: leaf.clone() };
            gates.insert(leaf, Gate { section_id: section.clone(), post_ids: posts, rail_ids: rails,
                parking_section_id: parking, binding_ids: bindings, position: GatePosition::Closed,
                barred: false, slide: family.clone() });
            sections.insert(section, Section::Gate(gate_section));
            *next_section = successor(*next_section)?;
        }
        }
        let registration = installed_parts.iter()
            .filter(|part| part.role != crate::assembly::BoundaryRole::Binding)
            .map(|part| part.item_id.clone()).collect::<Vec<_>>();
        for part in installed_parts {
            if parts.insert(part.item_id.clone(), part).is_some() {
                return Err(ExecutionError::Invariant);
            }
        }
        *revision = successor(*revision)?;
        self.publish_structure_geometry(handle, begin_geometry)?;
        let scene = self.state.physical.structures.as_ref().ok_or(ExecutionError::Invariant)?;
        for item in registration {
            let bounds = &scene.root(&root).iter()
                .find(|shape| shape.id == item).ok_or(ExecutionError::Invariant)?.bounds;
            let site = ConstructionSite {
                surface_id: site.surface_id.clone(), min_x: bounds.min.x, max_x: bounds.max.x,
                min_z: bounds.min.z, max_z: bounds.max.z,
            };
            self.journal.material_gather.record_structural_exposure(
                self.state, actor_id, &root, &item, &site, budget,
            )?;
        }
        Ok(root)
    }

    fn repair_boundary(
        &mut self, actor: &str, action: &str, root: &str, item: &str,
        condition: &crate::values::DefinitionPin, value: f64, amounts: IndexMap<String, u64>,
        actor_handle: EntityHandle, count: usize,
    ) -> Result<String, ExecutionError> {
        let definitions = self.state.installed.clone();
        let definition = definitions.attributes.get(&condition.id).filter(|entry| entry.pin() == condition)
            .ok_or(ExecutionError::Invariant)?;
        self.physical().release_action_holds(actor_handle, count, crate::item_holds::ActionHoldKey::BoundaryInput)?;
        let debit = self.plan_owned_debits(actor, &amounts)?.ok_or(ExecutionError::Invariant)?;
        self.record_owned_debit_sources(actor, action, &debit)?;
        self.use_owned_lots(actor, "construction-repair", debit)?;
        self.physical().apply_ordinary_rate(item, definition.value(), value, false)?;
        let handle = self.state.physical.entities.handle(root).ok_or(ExecutionError::Invariant)?;
        self.capture_boundary_topology(handle, self.state.physical.structures.clone())?;
        let stored = self.state.physical.entities.resolve_mut(handle).and_then(|root| root.assembly.as_deref_mut())
            .ok_or(ExecutionError::Invariant)?;
        let Assembly::Boundary { revision, .. } = stored else { return Err(ExecutionError::Invariant); };
        *revision = successor(*revision)?;
        // Physical geometry is unchanged. The parent's detail revision still
        // invalidates its scoped repair and material projections.
        self.refresh_boundary_detail(handle)?;
        Ok(root.into())
    }

    fn reclaim_boundary(
        &mut self, actor: &str, root: &str, selected: &str, removed: Vec<String>, section: Option<&str>,
        destination: Option<String>, stance: &SurfacePoint, budget: &ByteBudget,
    ) -> Result<String, ExecutionError> {
        let destination = match destination {
            Some(id) if id == actor => id,
            Some(_) => return Err(ExecutionError::Invariant),
            None => self.prepare_drop_pile(stance)?,
        };
        let handle = self.state.physical.entities.handle(root).ok_or(ExecutionError::Invariant)?;
        let geometry = self.state.physical.structures.clone();
        self.capture_boundary_topology(handle, geometry.clone())?;
        for item in &removed {
            self.journal.material_gather.record_current_structural_retirement(self.state, actor, root, item, budget)?;
            self.reclaim_boundary_part(actor, root, item, &destination)?;
        }
        let stored = self.state.physical.entities.resolve_mut(handle).and_then(|root| root.assembly.as_deref_mut())
            .ok_or(ExecutionError::Invariant)?;
        let Assembly::Boundary { revision, parts, joints, sections, gates, .. } = stored
        else { return Err(ExecutionError::Invariant); };
        if let Some(section) = section { sections.shift_remove(section).ok_or(ExecutionError::Invariant)?; }
        gates.shift_remove(selected);
        joints.retain(|_, joint| !removed.contains(&joint.binding_id));
        for item in &removed { parts.shift_remove(item).ok_or(ExecutionError::Invariant)?; }
        *revision = successor(*revision)?;
        self.publish_structure_geometry(handle, geometry)?;
        Ok(root.into())
    }

    fn reclaim_lowered_boundary(
        &mut self, actor: &str, root: &str, item: &str, destination: &str,
    ) -> Result<String, ExecutionError> {
        let handle = self.state.physical.entities.handle(root).ok_or(ExecutionError::Invariant)?;
        self.capture_boundary_topology(handle, self.state.physical.structures.clone())?;
        self.reclaim_lowered_part(actor, root, item, destination)?;
        let entity = self.state.physical.entities.resolve_mut(handle).ok_or(ExecutionError::Invariant)?;
        let Some(Assembly::Boundary { revision, lowered_ids, .. }) = entity.assembly.as_deref_mut()
        else { return Err(ExecutionError::Invariant); };
        if !lowered_ids.shift_remove(item) { return Err(ExecutionError::Invariant); }
        *revision = successor(*revision)?;
        self.refresh_boundary_detail(handle)?;
        Ok(root.into())
    }

    fn refresh_boundary_detail(&mut self, handle: EntityHandle) -> Result<(), ExecutionError> {
        let root = self.state.physical.entities.resolve(handle).ok_or(ExecutionError::Invariant)?;
        let at = root.world_position().ok_or(ExecutionError::Invariant)?;
        self.journal.physical.change(PhysicalChange::Spatial {
            entity_id: root.id.clone(), before: at, after: at, support_unchanged: true, discontinuity: false,
        })?;
        self.state.physical.entities.settle_authored_memory(
            handle, &mut self.journal.physical.reservation, false,
        )
    }

    pub(crate) fn capture_boundary_topology(
        &mut self, handle: EntityHandle, geometry: Option<Arc<StructureScene>>,
    ) -> Result<(), ExecutionError> {
        let previous = self.state.physical.entities.resolve(handle).and_then(|root| root.assembly.as_ref())
            .ok_or(ExecutionError::Invariant)?;
        self.journal.physical.reserve(
            size_of::<Undo>() + size_of::<TopologyUndo>() + size_of::<Assembly>()
                + previous.heap_bytes().ok_or(ExecutionError::Capacity)?
        )?;
        self.journal.physical.undo.push(Undo::StructureTopology(TopologyUndo {
            root: handle, prior: previous.clone(), geometry,
        }));
        Ok(())
    }

    pub(crate) fn publish_structure_geometry(
        &mut self, handle: EntityHandle, geometry: Option<Arc<StructureScene>>,
    ) -> Result<(), ExecutionError> {
        let state = &mut self.state.physical;
        let root = state.entities.resolve(handle).ok_or(ExecutionError::Invariant)?;
        let at = root.world_position().ok_or(ExecutionError::Invariant)?;
        let family = &self.state.installed.retained;
        let budget = &self.journal.budget;
        let structure = match geometry {
            Some(scene) => scene.after_edit(root, &state.entities, family, budget),
            None => StructureScene::first_edit(self.state.installed.geometry.spatial.revision,
                root, &state.entities, family, budget),
        }.map_err(|problem| match problem {
            crate::install::InstallError::Capacity => ExecutionError::Capacity,
            _ => ExecutionError::Invariant,
        })?;
        crate::geography::edit(
            &self.state.installed.geometry,
            state.structures.as_deref(),
            &structure,
            &root.id,
            state.header.sim_time,
            &mut self.state.reception.geography,
            &mut self.journal.geography,
            budget,
        )?;
        state.structures = Some(structure);
        self.journal.physical.change(PhysicalChange::Spatial {
            entity_id: root.id.clone(), before: at, after: at, support_unchanged: true, discontinuity: false,
        })?;
        state.entities.settle_authored_memory(handle, &mut self.journal.physical.reservation, false)
    }

    pub(super) fn create_assembly_root(
        &mut self, site: &SurfacePoint, heading: f64, name: String, description: String, assembly: Assembly,
    ) -> Result<String, ExecutionError> {
        let state = &mut self.state.physical;
        let id = state.identity.allocate_entity("assembly", |id| state.entities.get(id).is_some())?.id;
        let body = &self.state.installed.retained.item_handling_read.object_body;
        let _allocation = self.journal.budget.reserve(1024 + body.id.len() + id.len() * 3
            + name.len() + description.len() + site.surface_id.len()
            + assembly.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        let entity = Entity {
            id: id.clone(), name: name.into(), description: Some(description.into()), kind: "assembly".into(),
            name_form: None, indefinite_article: None,
            spatial: EntitySpatial { body: body.clone(), heading, inactive_body: None,
                soft_footprint: None, local_pose: None, local_avoidance_ready_at: None,
                flight: None, fall_velocity: None },
            placement: Some(Placement::World { position: site.point(), support_surface_id: Some(site.surface_id.clone()),
                revision: 0, motion_continuity_revision: None }),
            assembly: Some(Box::new(assembly)),
            heat: None, hearth: None, item: None, actor: None, animal: None, remains: None, resource: None,
            replenisher: None, attributes: None, container: None, inventory_revision: None, declared_owner: None,
            retirement: None, sensory_progress: None, icon: None, status_effects: None, mechanism_fields: None,
            appearance: None, threat: None, practice_target: None,
        };
        self.physical().insert_entity(entity, true)?;
        Ok(id)
    }
}

enum InstalledPhase {
    Post,
    Panel { section: String, from: String, to: String, role: crate::assembly::BoundaryRole },
    Gate { section: String, posts: [String; 3], parking: String },
}
