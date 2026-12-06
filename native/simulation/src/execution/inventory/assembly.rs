//! Install the actual carried lot as one exact material attachment.
//! Preparation and protected grant publication stay with construction work.
use super::*;
use crate::assembly::MaterialClaim;
use crate::state::{Individuality, Point};
use crate::values::DefinitionPin;

impl CoreMutation<'_> {
    /// Keep the identity of a single item. A stack gets the existing
    /// split/lineage transition, including the original material provenance.
    pub(in crate::execution) fn assembly_unit(
        &mut self,
        actor: &str,
        id: &str,
        definition: &crate::install::ItemDefinitionRead,
    ) -> Result<String, ExecutionError> {
        let lot = self
            .state
            .physical
            .entities
            .get(id)
            .and_then(|body| body.item.as_ref())
            .ok_or(ExecutionError::Invariant)?;
        if lot.quantity > 1 {
            self.split_direct_lot(
                actor,
                Some(actor),
                id,
                lot.quantity,
                1,
                definition,
                "place-assembly",
            )
        } else if lot.quantity == 1 {
            Ok(id.into())
        } else {
            Err(ExecutionError::Invariant)
        }
    }

    pub(in crate::execution) fn attach_assembly_unit(
        &mut self,
        actor: &str,
        root: &str,
        id: &str,
        slot: &str,
        local: Point,
        family: &DefinitionPin,
    ) -> Result<(), ExecutionError> {
        let entities = &self.state.physical.entities;
        let parent = entities.handle(actor).ok_or(ExecutionError::Invariant)?;
        let child = entities.handle(id).ok_or(ExecutionError::Invariant)?;
        let entity = entities.resolve(child).ok_or(ExecutionError::Invariant)?;
        let Some(Placement::Contained {
            parent_entity_id,
            revision: placement_revision,
        }) = entity.placement.as_ref()
        else {
            return Err(ExecutionError::Invariant);
        };
        if parent_entity_id != actor {
            return Err(ExecutionError::Invariant);
        }
        let Some(item) = entity
            .item
            .as_ref()
            .filter(|item| item.quantity == 1 && item.assembly_claim.is_none())
        else {
            return Err(ExecutionError::Invariant);
        };
        let revision = item.revision;
        let individuality = item.individuality;
        let next_item = next_revision(revision)?;
        let next_placement = next_revision(*placement_revision)?;
        let previous_contents = entities
            .resolve(parent)
            .ok_or(ExecutionError::Invariant)?
            .inventory_revision;
        let previous_membership = self.state.administration.object_membership.revision;
        let after_membership = next_revision(previous_membership)?;
        let after_contents = next_revision(previous_contents.unwrap_or_default())?;
        self.journal.physical.reserve(
            size_of::<Undo>()
                + size_of::<InventoryUndo>()
                + root.len() * 2
                + slot.len()
                + 32
                + family.heap_bytes().ok_or(ExecutionError::Capacity)?,
        )?;
        // A placed structural part keeps its actual material exposure but
        // leaves ordinary custody entirely, as it does on cold installation.
        let detached = self.state.inventory.detach_loose_membership(actor, child)?;
        let entity = self
            .state
            .physical
            .entities
            .resolve_mut(child)
            .ok_or(ExecutionError::Invariant)?;
        let before = entity
            .placement
            .replace(Placement::Attached {
                parent_entity_id: root.into(),
                port_id: "assembly".into(),
                slot: Some(slot.into()),
                local: Some(local),
                revision: next_placement,
            })
            .ok_or(ExecutionError::Invariant)?;
        self.journal
            .physical
            .undo
            .push(Undo::Inventory(Box::new(InventoryUndo {
                parent,
                previous_contents,
                previous_membership,
                child,
                edit: ItemEdit::AssemblyAttached {
                    placement: before,
                    revision,
                    individuality,
                    detached,
                },
                lineage: None,
                prior_lineage_presence: false,
                extra_contents: Vec::new(),
            })));
        let item = entity.item.as_mut().ok_or(ExecutionError::Invariant)?;
        item.revision = next_item;
        item.individuality = Individuality::Individual;
        item.assembly_claim = Some(Box::new(MaterialClaim {
            root_id: root.into(),
            family: family.clone(),
        }));
        self.state.administration.object_membership.revision = after_membership;
        self.state
            .physical
            .entities
            .resolve_mut(parent)
            .ok_or(ExecutionError::Invariant)?
            .inventory_revision = Some(after_contents);
        self.state.physical.entities.settle_operational_memory(
            child,
            &mut self.journal.physical.reservation,
            false,
        )
    }
}
