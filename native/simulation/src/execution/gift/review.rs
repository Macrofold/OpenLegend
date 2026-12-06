//! Pending consent follows the exact stock and participant indexes.
//! The current candidate journal identifies mutations and restores its cutoff
//! together with any review hints on rollback.

use super::*;
use std::collections::BTreeSet;

impl PhysicalJournal {
    pub(crate) fn queue_gift_reviews(
        &mut self,
        world: &mut SimulationState,
    ) -> Result<(), ExecutionError> {
        let state = &world.physical;
        let inventory = &world.inventory;
        let through = self.undo.len();
        if through == self.gift_review_through || state.gifts.is_empty() {
            self.gift_review_through = through;
            return Ok(());
        }
        let mut requested = BTreeSet::<String>::new();
        let mut scratch = None::<ByteReservation>;
        let mut select = |id: &str| -> Result<(), ExecutionError> {
            if requested.contains(id) || state.gifts.get(id).is_none_or(|offer| offer.lapsed) {
                return Ok(());
            }
            let bound = crate::host::retained_size::tree_node_bound::<String, ()>()
                .and_then(|size| size.checked_add(id.len()))
                .ok_or(ExecutionError::Capacity)?;
            if let Some(storage) = &mut scratch {
                storage.resize(
                    storage
                        .bytes()
                        .checked_add(bound)
                        .ok_or(ExecutionError::Capacity)?,
                )?;
            } else {
                scratch = Some(self.budget.reserve(bound)?);
            }
            requested.insert(id.to_owned());
            Ok(())
        };
        for undo in self
            .undo
            .get(self.gift_review_through..through)
            .ok_or(ExecutionError::Invariant)?
        {
            match undo {
                Undo::Inventory(edit) => {
                    if (edit.edited_item() || edit.changed_placement())
                        && let Some(item) = state.entities.resolve(edit.child)
                    {
                        select_changed_stock(
                            state,
                            inventory,
                            item,
                            edit.changed_placement(),
                            &mut select,
                        )?;
                    }
                    // Owned debits record their enclosing bags here, including
                    // the ancestors of a consumed lot inside another bag.
                    for (handle, _) in edit.changed_contents() {
                        select_changed_contents(state, handle, &mut select)?;
                    }
                }
                Undo::InventoryAvailability(summary) => {
                    select_changed_contents(state, summary.handle, &mut select)?;
                }
                Undo::Placement { entity, .. } => {
                    if let Some(item) = state
                        .entities
                        .resolve(*entity)
                        .filter(|entity| entity.item.is_some())
                    {
                        select_changed_stock(state, inventory, item, true, &mut select)?;
                    }
                }
                _ => {}
            }
            let participant = match undo {
                Undo::Participation { entity, .. }
                | Undo::RestoreActor { entity, .. }
                | Undo::BodyRevision { entity, .. }
                | Undo::BodyLifecycle { entity, .. } => Some(*entity),
                // Temporary holds and activity state are checked at settlement.
                // Neither can revoke a standing offer's custody or participant life.
                _ => None,
            };
            if let Some(actor) = participant.and_then(|handle| state.entities.resolve(handle)) {
                for offer in state.gifts.for_actor(&actor.id) {
                    select(&offer.id)?;
                }
            }
        }
        for id in requested {
            let Some(offer) = world.physical.gifts.get(&id) else {
                continue;
            };
            if crate::handover::trade_offer_still_held(world, offer) {
                continue;
            }
            self.reserve(2 * (size_of::<Undo>() + id.len()))?;
            let _copy = self.budget.reserve(crate::handover::GiftState::record_bytes(offer).ok_or(ExecutionError::Capacity)?)?;
            let mut lapsed = offer.clone();
            lapsed.lapsed = true;
            let gifts = &mut world.physical.gifts;
            self.undo.push(Undo::Gift(gifts.replace(lapsed, &self.budget)?));
            self.undo.push(Undo::Gift(gifts.queue_review(id)?));
        }
        self.gift_review_through = self.undo.len();
        Ok(())
    }
}

fn select_changed_contents(
    state: &PhysicalState,
    handle: crate::state::EntityHandle,
    select: &mut impl FnMut(&str) -> Result<(), ExecutionError>,
) -> Result<(), ExecutionError> {
    if let Some(bag) = state.entities.resolve(handle).filter(|entity| entity.container.is_some()) {
        for id in state.gifts.for_item(&bag.id) {
            select(id)?;
        }
    }
    Ok(())
}

fn select_changed_stock(
    state: &PhysicalState,
    inventory: &crate::install::Inventory,
    item: &crate::state::Entity,
    moved: bool,
    select: &mut impl FnMut(&str) -> Result<(), ExecutionError>,
) -> Result<(), ExecutionError> {
    for id in state.gifts.for_item(&item.id) {
        select(id)?;
    }
    if moved && item.container.is_some() {
        // A child's own placement row can stay the same while its enclosing
        // bag moves to a different custodian.
        for child in inventory.children(&state.entities, &item.id, false) {
            select_changed_stock(state, inventory, child, true, select)?;
        }
    }
    Ok(())
}

impl CoreMutation<'_> {
    pub(crate) fn queue_gift_reviews(&mut self) -> Result<(), ExecutionError> {
        self.journal
            .physical
            .queue_gift_reviews(self.state)
    }

    pub(crate) fn take_gift_review(&mut self, id: &str) -> Result<bool, ExecutionError> {
        if !self.state.physical.gifts.review_pending(id) {
            return Ok(false);
        }
        self.journal
            .physical
            .reserve(size_of::<Undo>() + id.len())?;
        let undo = self
            .state
            .physical
            .gifts
            .take_review(id)
            .ok_or(ExecutionError::Invariant)?;
        self.journal.physical.undo.push(Undo::Gift(undo));
        Ok(true)
    }
}
