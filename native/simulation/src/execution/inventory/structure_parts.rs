//! Structural attachment is a custody edit with one physical owner. The
//! assembly graph uses the returned actual identity, including a split lot.
use super::*;
use super::pickup::DirectRelocation;

impl CoreMutation<'_> {
    pub(crate) fn install_boundary_part(
        &mut self, actor: &str, root: &str, source: &str, slot: &str, local: Point,
        family: &crate::values::DefinitionPin,
    ) -> Result<String, ExecutionError> {
        let placed = self.relocate_stock(DirectRelocation {
            source: actor, destination: root, actor, source_owner: Some(actor),
            destination_owner: None, item: source, quantity: 1, cause: "construction",
            merge_receiving_lot: false, publish_contents: true,
        })?.ok_or(ExecutionError::Invariant)?;
        self.set_structure_attachment(root, &placed, Some((slot, local, family)))?;
        Ok(placed)
    }

    pub(crate) fn reclaim_boundary_part(
        &mut self, actor: &str, root: &str, item: &str, destination: &str,
    ) -> Result<(), ExecutionError> {
        self.set_structure_attachment(root, item, None)?;
        self.relocate_stock(DirectRelocation {
            source: root, destination, actor, source_owner: None,
            destination_owner: (destination == actor).then_some(actor), item,
            quantity: 1, cause: "construction-reclaim", merge_receiving_lot: false,
            publish_contents: true,
        })?.ok_or(ExecutionError::Invariant)?;
        Ok(())
    }

    pub(crate) fn lower_boundary_part(
        &mut self, root: &str, item: &str, pile: &str,
    ) -> Result<(), ExecutionError> {
        let claim = self.state.physical.entities.get(item).and_then(|item| item.item.as_ref())
            .and_then(|lot| lot.assembly_claim.as_ref())
            .filter(|claim| claim.root_id == root).ok_or(ExecutionError::Invariant)?;
        let _funding = self.journal.budget.reserve(claim.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        let claim = claim.clone();
        self.set_structure_attachment(root, item, None)?;
        self.relocate_contained_lot(root, pile, item, true)?;
        self.update_lowered_claim(pile, item, Some(claim))
    }

    /// Clear the exact physical use claim. The topology owner removes its own
    /// membership and publishes both changes in the same transaction.
    pub(crate) fn reclaim_lowered_part(
        &mut self, actor: &str, root: &str, item: &str, destination: &str,
    ) -> Result<(), ExecutionError> {
        let entry = self.state.physical.entities.get(item).ok_or(ExecutionError::MissingEntity)?;
        let Placement::Contained { parent_entity_id, .. } = entry.placement.as_ref()
            .ok_or(ExecutionError::Invariant)? else { return Err(ExecutionError::Invariant); };
        let lot = entry.item.as_ref().filter(|lot| lot.quantity == 1).ok_or(ExecutionError::Invariant)?;
        if lot.assembly_claim.as_ref().is_none_or(|claim| claim.root_id != root)
            || self.state.physical.holds.quantity(item) != 0
            || destination != actor && !self.state.physical.entities.get(destination)
                .is_some_and(|entity| crate::ground_items::is_item_pile(
                    &self.state.installed.observation_rules.value().pile_kind, entity))
        {
            return Err(ExecutionError::Invariant);
        }
        let _parent = self.journal.budget.reserve(parent_entity_id.len())?;
        let pile = parent_entity_id.clone();
        self.update_lowered_claim(&pile, item, None)?;
        if pile != destination {
            self.relocate_contained_lot(&pile, destination, item, true)?;
            self.retire_empty_pickup_pile(&pile)?;
        }
        Ok(())
    }

    fn update_lowered_claim(
        &mut self, pile: &str, item: &str, next: Option<Box<crate::assembly::MaterialClaim>>,
    ) -> Result<(), ExecutionError> {
        let entities = &mut self.state.physical.entities;
        let parent = entities.handle(pile).ok_or(ExecutionError::MissingEntity)?;
        let child = entities.handle(item).ok_or(ExecutionError::MissingEntity)?;
        let contents = entities.resolve(parent).ok_or(ExecutionError::Invariant)?.inventory_revision;
        let body = entities.resolve(child).ok_or(ExecutionError::Invariant)?;
        let lot = body.item.as_ref().ok_or(ExecutionError::Invariant)?;
        let placement = body.placement.as_ref().ok_or(ExecutionError::Invariant)?;
        if lot.quantity != 1 || next.is_some() == lot.assembly_claim.is_some()
            || !matches!(placement, Placement::Contained { parent_entity_id, .. } if parent_entity_id == pile)
        {
            return Err(ExecutionError::Invariant);
        }
        self.journal.physical.reserve(2 * size_of::<Undo>() + size_of::<InventoryUndo>()
            + placement.heap_bytes().ok_or(ExecutionError::Capacity)?
            + next.heap_bytes().ok_or(ExecutionError::Capacity)?
            + lot.assembly_claim.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        let placement = placement.clone();
        let current = (lot.revision, lot.individuality);
        let revision = next_revision(lot.revision)?;
        let next_contents = next_revision(contents.unwrap_or_default())?;
        let before_membership = self.state.administration.object_membership.revision;
        let membership = next_revision(before_membership)?;
        let item = entities.resolve_mut(child).and_then(|body| body.item.as_mut()).ok_or(ExecutionError::Invariant)?;
        let claim = std::mem::replace(&mut item.assembly_claim, next);
        item.revision = revision;
        entities.resolve_mut(parent).ok_or(ExecutionError::Invariant)?.inventory_revision = Some(next_contents);
        self.state.administration.object_membership.revision = membership;
        self.journal.physical.undo.push(Undo::Inventory(Box::new(InventoryUndo {
            parent, child, previous_contents: contents, previous_membership: before_membership,
            edit: ItemEdit::StructureAttachment { placement, claim, item: current },
            lineage: None, prior_lineage_presence: false, extra_contents: Vec::new(),
        })));
        self.journal.physical.change(PhysicalChange::ObservationParameters {
            entity_id: pile.into(), request_detail: true,
        })?;
        entities.settle_operational_memory(child, &mut self.journal.physical.reservation, false)
    }

    /// Retire exactly one exhausted installed item. Outputs keep its material
    /// origins, contributions, and use claim through ordinary stock creation.
    pub(crate) fn destroy_boundary_part(
        &mut self, root: &str, item: &str, pile: &str,
        outputs: &[crate::assembly::family::SalvageOutput],
    ) -> Result<Vec<crate::commands::ActivityOutput>, ExecutionError> {
        let body = self.state.physical.entities.get(item).ok_or(ExecutionError::MissingEntity)?;
        let lot = body.item.as_ref().filter(|lot| lot.quantity == 1).ok_or(ExecutionError::Invariant)?;
        let claim = lot.assembly_claim.as_ref().filter(|claim| claim.root_id == root)
            .ok_or(ExecutionError::Invariant)?;
        let origins = lot.material_origin_ids.as_ref().filter(|origins| !origins.is_empty())
            .ok_or(ExecutionError::Invariant)?;
        let count = outputs.iter().try_fold(0usize, |total, output| {
            usize::try_from(output.quantity).ok()
                .and_then(|amount| total.checked_add(amount))
        }).ok_or(ExecutionError::Capacity)?;
        let installed = self.state.installed.clone();
        let _workspace = self.journal.budget.reserve(
            crate::host::retained_size::heap_sum([
                lot.heap_bytes().ok_or(ExecutionError::Capacity)?,
                count.checked_mul(2 * size_of::<crate::commands::ActivityOutput>() + 128)
                    .ok_or(ExecutionError::Capacity)?,
            ]).ok_or(ExecutionError::Capacity)?,
        )?;
        let mut created = Vec::with_capacity(count);
        let (claim, origins, contributions) = (claim.as_ref().clone(), origins.clone(), lot.material_contribution_ids.clone());
        for output in outputs {
            let definition = installed.retained.items.get(&output.definition.id)
                .filter(|definition| definition.pin == output.definition && definition.tracks_material_origins
                    && !definition.is_container())
                .ok_or(ExecutionError::Invariant)?;
            for _ in 0..output.quantity {
                let id = self.create_direct_stock(pile, definition, 1, DirectStockSource::Salvage {
                    claim: &claim, origins: &origins, contributions: contributions.as_deref(),
                })?;
                created.push(crate::commands::ActivityOutput {
                    port: output.port.clone(), item_id: id, definition_id: definition.pin.id.clone(), quantity: 1,
                });
            }
        }
        self.set_structure_attachment(root, item, None)?;
        self.debit_inventory_lot(root, item, 1, LotDebit::consume("assembly-destroyed", None))?;
        Ok(created)
    }

    fn set_structure_attachment(
        &mut self, root_id: &str, item_id: &str,
        attachment: Option<(&str, Point, &crate::values::DefinitionPin)>,
    ) -> Result<(), ExecutionError> {
        let state = &mut self.state;
        let entities = &mut state.physical.entities;
        let root = entities.handle(root_id).ok_or(ExecutionError::MissingEntity)?;
        let child = entities.handle(item_id).ok_or(ExecutionError::MissingEntity)?;
        let contents = entities.resolve(root).ok_or(ExecutionError::Invariant)?.inventory_revision;
        let item = entities.resolve(child).ok_or(ExecutionError::Invariant)?;
        let placement = item.placement.as_ref().ok_or(ExecutionError::Invariant)?;
        let lot = item.item.as_ref().filter(|lot| lot.quantity == 1).ok_or(ExecutionError::Invariant)?;
        let revision = match (placement, attachment.is_some()) {
            (Placement::Contained { parent_entity_id, revision }, true)
                if parent_entity_id == root_id && lot.assembly_claim.is_none() => *revision,
            (Placement::Attached { parent_entity_id, port_id, revision, .. }, false)
                if parent_entity_id == root_id && port_id == "assembly"
                    && lot.assembly_claim.as_ref().is_some_and(|claim| claim.root_id == root_id) => *revision,
            _ => return Err(ExecutionError::Invariant),
        };
        let next = next_revision(revision)?;
        let next_item = next_revision(lot.revision)?;
        let previous = (lot.revision, lot.individuality);
        let before_membership = state.administration.object_membership.revision;
        let membership = next_revision(before_membership)?;
        self.journal.physical.reserve(size_of::<InventoryUndo>() + size_of::<Undo>()
            + 2 * root_id.len() + placement.heap_bytes().ok_or(ExecutionError::Capacity)?
            + lot.assembly_claim.heap_bytes().ok_or(ExecutionError::Capacity)?
            + attachment.map_or(0, |(slot, _, pin)| slot.len() + pin.id.len() + pin.digest.len())
            + 64)?;
        let entity = entities.resolve_mut(child).ok_or(ExecutionError::Invariant)?;
        let (new_placement, new_claim) = match attachment {
            Some((slot, local, family)) => (
                Placement::Attached { parent_entity_id: root_id.into(), port_id: "assembly".into(),
                    revision: next, slot: Some(slot.into()), local: Some(local) },
                Some(Box::new(crate::assembly::MaterialClaim { root_id: root_id.into(), family: family.clone() })),
            ),
            None => (Placement::Contained { parent_entity_id: root_id.into(), revision: next }, None),
        };
        let previous_placement = entity.placement.replace(new_placement).ok_or(ExecutionError::Invariant)?;
        let lot = entity.item.as_mut().ok_or(ExecutionError::Invariant)?;
        let claim = std::mem::replace(&mut lot.assembly_claim, new_claim);
        lot.revision = next_item;
        lot.individuality = crate::state::Individuality::Individual;
        self.journal.physical.undo.push(Undo::Inventory(Box::new(InventoryUndo {
            parent: root, child, previous_contents: contents, previous_membership: before_membership,
            edit: ItemEdit::StructureAttachment { placement: previous_placement, claim, item: previous },
            lineage: None, prior_lineage_presence: false, extra_contents: Vec::new(),
        })));
        state.administration.object_membership.revision = membership;
        entities.settle_operational_memory(child, &mut self.journal.physical.reservation, false)
    }
}
