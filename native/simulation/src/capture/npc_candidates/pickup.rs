//! Exact actions for portable stock the character has already seen in detail.
use super::*;
use crate::ground_items::{inspection::PAGE_ITEMS, pickup_lot, pickup_pile};
use crate::reception::CapturedCurrentFacet;
use crate::simulation::SimulationState;
use crate::state::Entity;
use crate::text::JsText;
use std::sync::Arc;

pub(super) struct PickupChoice {
    item_id: String,
    name: JsText,
    quantity: u64,
    claim_revision: Option<u64>,
}

impl PickupChoice {
    /// Borrow one selected body's acquired detail, examine at most one existing
    /// storage page of observed entries and retain only exact current matches.
    /// The caller holds the returned candidates' backing until preparation ends.
    pub(super) fn capture(
        state: &SimulationState,
        actor: &Entity,
        target: &Entity,
        facets: &[Arc<CapturedCurrentFacet>],
        storage: &mut ByteReservation,
    ) -> Result<Vec<Self>, ExecutionError> {
        let observed = facets.iter().find_map(|facet| match &facet.value {
            SensoryFacet::PileContents { items } if facet.availability.is_none() => Some(items),
            _ => None,
        });
        let Some(items) = observed.filter(|items| !items.is_empty()) else {
            return Ok(Vec::new());
        };
        let Some(pile) = pickup_pile(state, actor, &target.id) else {
            return Ok(Vec::new());
        };
        let count = items.len().min(PAGE_ITEMS);
        reserve(storage, count * size_of::<Self>())?;
        let mut choices = Vec::new();
        choices
            .try_reserve_exact(count)
            .map_err(|_| ExecutionError::Capacity)?;
        for fact in items.iter().take(count).filter(|fact| fact.portable) {
            let Some(lot) = pickup_lot(state, pile, &fact.id) else {
                continue;
            };
            if !lot.matches_observation(fact) {
                continue;
            }
            let bytes = heap_sum([fact.id.len(), fact.name.storage_bytes()])
                .ok_or(ExecutionError::Capacity)?;
            reserve(storage, bytes)?;
            choices.push(Self {
                item_id: fact.id.clone(),
                name: fact.name.clone(),
                quantity: lot.lot.quantity,
                claim_revision: crate::property::disclosed_claim(lot.entity, &actor.id, false),
            });
        }
        Ok(choices)
    }
}

fn reserve(storage: &mut ByteReservation, bytes: usize) -> Result<(), ExecutionError> {
    storage
        .resize(
            storage
                .bytes()
                .checked_add(bytes)
                .ok_or(ExecutionError::Capacity)?,
        )
        .map_err(Into::into)
}

impl NpcCandidateCursor {
    pub(super) fn offer_pickups(
        &mut self,
        core: &CoreMutation<'_>,
        index: usize,
        preparation_id: &str,
    ) -> Result<(), ExecutionError> {
        let target = &mut self.targets[index];
        if !target.visible {
            return Ok(());
        }
        let pickups = std::mem::take(&mut target.pickups);
        let label = &core
            .state
            .installed
            .retained
            .item_handling_read
            .pickup_label;
        for pickup in pickups {
            let target = &self.targets[index];
            // A pickup without a named item takes from the whole pile.
            let taking = work::underway(core.state, &self.actor).any(|command| {
                matches!(command, NativeCommand::Pickup { target_id, item_id, .. }
                    if *target_id == target.id
                        && item_id.as_ref().is_none_or(|id| *id == pickup.item_id))
            });
            if taking {
                continue;
            }
            let body = target.body;
            let mut input = CommandInput::new(&self.actor, preparation_id, "pickup");
            input.target_id = Some(&target.id);
            input.item_id = Some(&pickup.item_id);
            input.quantity = Some(pickup.quantity);
            input.expected_claim_revision = pickup.claim_revision;
            let (command, mut storage) = self.command(&input)?;
            let (id, id_storage) = self.id(&["pickup:", &pickup.item_id])?;
            storage.merge(id_storage)?;
            let claim = pickup
                .claim_revision
                .map(|_| crate::property::known_claim())
                .unwrap_or_default();
            // Include the exact offered quantity and disclose only the public
            // claim. Ordinary pickup will still check reach, lots and claim at
            // admission and completion without consulting the claimant.
            let bytes = heap_sum([label.len(), pickup.name.storage_bytes(), claim.len(), 32])
                .and_then(|bytes| bytes.checked_mul(4))
                .ok_or(ExecutionError::Capacity)?;
            let mut caption = self.budget.reserve(bytes)?;
            let mut description = JsText::from(format!("{label} • {} × ", pickup.quantity));
            description.push_text(&pickup.name);
            if !claim.is_empty() {
                description.push_str(". ");
                description.push_str(claim);
            }
            caption.resize(description.storage_bytes())?;
            storage.merge(caption)?;
            self.append(PreparedNpcOffer {
                description: Some(description),
                id,
                meaning: NpcOfferMeaning::Pickup { body },
                command: PreparedNpcInstruction::Command(command),
                transition: WorkTransitionMode::Enqueue,
                temporary: None,
                next_at: None,
                _storage: storage,
            })?;
        }
        Ok(())
    }
}
