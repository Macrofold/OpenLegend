//! The detail choice is built from one actor-local page. None of its terms
//! require an inspection of the counterpart's current inventory.
use super::*;
use crate::{
    handover::{GiftSelection, NpcTradeLot, TradeEvidence, trade_lot_limit},
    simulation::{AcceptedActorRead, SimulationState},
};
use serde::{Deserialize, Serialize};

pub(crate) struct NpcTradeCatalogue {
    owned: Vec<OwnedLine>,
    peers: Vec<TradePeer>,
    _storage: ByteReservation,
}
struct OwnedLine {
    lot: GiftLot,
    ancestors: Vec<String>,
    description: crate::handover::GiftDescription,
}
struct RememberedLine {
    evidence: Arc<TradeEvidence>,
    name: JsText,
    description: JsText,
}
struct TradePeer {
    id: String,
    body: usize,
    received: Vec<RememberedLine>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct NpcTradeLine<'a> {
    pub name: &'a JsText,
    pub description: &'a JsText,
    pub max_quantity: u64,
    pub whole: bool,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NpcTradeSelection {
    pub line: usize,
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    pub quantity: u64,
}

impl NpcTradeCatalogue {
    pub(crate) fn capture(
        state: &SimulationState,
        read: &AcceptedActorRead,
        offers: &[PreparedNpcOffer],
        terms: &[NpcTradeLot],
        budget: &ByteBudget,
    ) -> Result<Option<Self>, ExecutionError> {
        let actor = &read.perception.actor_id;
        let limit = crate::handover::trade_suggestion_limit();
        let _selection = budget.reserve(limit.checked_mul(size_of::<&NpcTradeLot>()).ok_or(ExecutionError::Capacity)?)?;
        let mut storage = budget.reserve(0)?;
        let mut peers = Vec::<TradePeer>::new();
        for offer in offers {
            let Some(NpcHandover::Offer { recipient, lot }) = offer.command.handover() else { continue };
            let NpcOfferMeaning::Handover { body: Some(body) } = offer.meaning else { continue };
            if peers.iter().any(|peer| peer.id == *recipient)
                || !crate::handover::trade_lot_current(state, actor, lot, true)
            {
                continue;
            }
            let eligible: Vec<&NpcTradeLot> = terms.iter().filter(|term|
                term.evidence.counterpart() == recipient
                    && term.evidence.current(state, actor, recipient)
            ).take(limit).collect();
            if eligible.is_empty() {
                continue;
            }
            let bytes = eligible.iter().try_fold(
                recipient.len() + 2 * size_of::<TradePeer>(),
                |bytes, term| heap_sum([
                    bytes, size_of::<RememberedLine>(), term.name.storage_bytes(),
                    term.description.storage_bytes(),
                ]),
            ).ok_or(ExecutionError::Capacity)?;
            storage.resize(storage.bytes().checked_add(bytes).ok_or(ExecutionError::Capacity)?)?;
            peers.push(TradePeer {
                id: recipient.clone(),
                body,
                received: eligible.into_iter().map(|term| RememberedLine {
                    evidence: Arc::clone(&term.evidence),
                    name: term.name.clone(),
                    description: term.description.clone(),
                }).collect(),
            });
        }
        if peers.is_empty() {
            return Ok(None);
        }

        let mut owned = Vec::new();
        state.inventory.visit_owned_until(&state.physical.entities, actor, actor, &mut |entity, _| {
            let Some(item) = &entity.item else { return Ok(false) };
            let available = item.quantity.saturating_sub(state.physical.holds.quantity(&entity.id));
            if available == 0 {
                return Ok(false);
            }
            let selection_bytes = heap_sum([
                entity.id.len(), item.definition_pin.id.len(), item.definition_pin.digest.len(),
                crate::install::inventory_ancestor_limit() * size_of::<&str>(),
            ]).ok_or(ExecutionError::Capacity)?;
            let draft = budget.reserve(selection_bytes)?;
            let selection = GiftSelection {
                item_id: entity.id.clone(), quantity: available, expected_revision: None,
                placement_revision: None, expected_contents_revision: None,
            };
            let Ok(lot) = crate::handover::prepare_trade_lot(state, actor, &selection) else {
                return Ok(false);
            };
            let mut path = Vec::new();
            crate::install::owned_item_ancestry(&state.physical, actor, &entity.id, |bag| {
                path.push(bag.id.as_str());
            })?.ok_or(ExecutionError::Invariant)?;
            let bytes = path.iter().try_fold(
                2 * size_of::<OwnedLine>() + lot.heap_bytes().ok_or(ExecutionError::Capacity)?,
                |bytes, id| bytes.checked_add(size_of::<String>() + id.len()),
            ).ok_or(ExecutionError::Capacity)?;
            storage.resize(storage.bytes().checked_add(bytes).ok_or(ExecutionError::Capacity)?)?;
            let description = crate::execution::gift::describe_gift_lots(
                state, std::slice::from_ref(&lot), &mut storage,
            )?.pop().ok_or(ExecutionError::Invariant)?;
            let ancestors = path.into_iter().map(str::to_owned).collect();
            owned.push(OwnedLine { lot, ancestors, description });
            drop(draft);
            Ok(owned.len() >= limit)
        })?;
        if owned.is_empty() {
            return Ok(None);
        }
        Ok(Some(Self { owned, peers, _storage: storage }))
    }

    pub(crate) fn peers(&self) -> impl Iterator<Item = &str> {
        self.peers.iter().map(|peer| peer.id.as_str())
    }

    pub(crate) fn own_lines(&self) -> impl Iterator<Item = NpcTradeLine<'_>> {
        self.owned.iter().map(|line| NpcTradeLine {
            name: &line.description.name, description: &line.description.description,
            max_quantity: line.lot.quantity, whole: line.lot.whole,
        })
    }

    pub(crate) fn received_lines(&self, peer: &str) -> impl Iterator<Item = NpcTradeLine<'_>> {
        self.peers.iter().find(|row| row.id == peer).into_iter().flat_map(|row| &row.received)
            .filter_map(|line| {
                let lot = line.evidence.only_lot()?;
                Some(NpcTradeLine {
                    name: &line.name, description: &line.description,
                    max_quantity: lot.quantity, whole: lot.whole,
                })
            })
    }

    pub(crate) fn prepare(
        &self,
        partner: &str,
        alias: &str,
        give: &[NpcTradeSelection],
        receive: &[NpcTradeSelection],
        budget: &ByteBudget,
    ) -> Result<Option<PreparedNpcOffer>, ExecutionError> {
        fn eligible(lot: &GiftLot, quantity: u64) -> bool {
            quantity != 0 && quantity <= lot.quantity && (!lot.whole || quantity == lot.quantity)
        }
        if give.is_empty() || receive.is_empty() || give.len() + receive.len() > trade_lot_limit() {
            return Ok(None);
        }
        let Some(peer) = self.peers.iter().find(|peer| peer.id == partner) else { return Ok(None) };
        let _selection = budget.reserve((give.len() + receive.len()) * 4 * size_of::<usize>())?;
        let mut my = Vec::with_capacity(give.len());
        for selection in give {
            let Some(line) = self.owned.get(selection.line) else { return Ok(None) };
            if !eligible(&line.lot, selection.quantity) || my.iter().any(|(prior, _): &(&OwnedLine, _)| {
                prior.lot.item_id == line.lot.item_id || prior.ancestors.contains(&line.lot.item_id)
                    || line.ancestors.contains(&prior.lot.item_id)
            }) {
                return Ok(None);
            }
            my.push((line, selection.quantity));
        }
        let mut their = Vec::with_capacity(receive.len());
        for selection in receive {
            let Some(line) = peer.received.get(selection.line) else { return Ok(None) };
            let lot = line.evidence.only_lot().ok_or(ExecutionError::Invariant)?;
            if !eligible(lot, selection.quantity)
                || my.iter().any(|(selected, _)| selected.lot.item_id == lot.item_id)
                || their.iter().any(|(prior, _, _): &(&GiftLot, _, _)| prior.item_id == lot.item_id)
            {
                return Ok(None);
            }
            their.push((lot, line, selection.quantity));
        }

        let fixed = alias.len() + peer.id.len() + GIFT_COPY.decision.len() + 128;
        let backing = (my.len() + their.len()) * 2 * (size_of::<GiftLot>() + size_of::<GiftSelection>());
        let bytes = my.iter().try_fold(fixed + backing, |bytes, (line, _)| heap_sum([
            bytes, line.lot.heap_bytes()?, casting::text_bound([&line.description.name, &line.description.description]).ok()?
                .checked_mul(4)?, 64,
        ])).and_then(|bytes| their.iter().try_fold(bytes, |bytes, (lot, line, _)| heap_sum([
            bytes, lot.item_id.len(), casting::text_bound([&line.name, &line.description]).ok()?
                .checked_mul(4)?, 64,
        ]))).ok_or(ExecutionError::Capacity)?;
        let storage = budget.reserve(bytes)?;
        let mut offered = Vec::with_capacity(my.len());
        let mut requested = Vec::with_capacity(their.len());
        let mut supports = Vec::with_capacity(their.len());
        let mut description = JsText::from("Give ");
        for (index, (line, quantity)) in my.into_iter().enumerate() {
            let mut lot = line.lot.clone();
            lot.quantity = quantity;
            append_line(&mut description, index, quantity, &line.description.name, &line.description.description);
            offered.push(lot);
        }
        description.push_str(". Receive ");
        for (index, (lot, line, quantity)) in their.into_iter().enumerate() {
            let mut exact = lot.selection();
            exact.quantity = quantity;
            requested.push(exact);
            supports.push(line.evidence.as_ref());
            append_line(&mut description, index, quantity, &line.name, &line.description);
        }
        description.push_str(". ");
        description.push_str(GIFT_COPY.decision);
        let evidence = TradeEvidence::basket(&supports, budget)?;
        Ok(Some(PreparedNpcOffer {
            id: alias.to_owned(),
            description: Some(description),
            meaning: NpcOfferMeaning::Handover { body: Some(peer.body) },
            command: PreparedNpcInstruction::Handover(NpcHandover::Basket { evidence, offered, requested }),
            transition: WorkTransitionMode::Continue,
            temporary: None,
            next_at: None,
            _storage: storage,
        }))
    }
}

fn append_line(text: &mut JsText, index: usize, quantity: u64, name: &JsText, description: &JsText) {
    if index > 0 {
        text.push_str(", ");
    }
    text.push_str(&quantity.to_string());
    text.push_str(" ");
    text.push_text(name);
    if !description.is_empty() {
        text.push_str(" (");
        text.push_text(description);
        text.push_str(")");
    }
}
