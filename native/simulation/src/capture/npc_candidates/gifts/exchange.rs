//! Received trade sources extend prepared gift and revision choices. They
//! reuse the reach and owned-stock preview without inspecting anyone else's pack.
use super::*;
use crate::{
    handover::{GiftSelection, NpcTradeLot, TradeEvidence, trade_lot_current},
    reception::CurrentBodyReadScope,
    simulation::{AcceptedActorRead, SimulationState},
};

impl PreparedNpcCandidates {
    /// An empty requested side asks for compact suggestions. A provisional
    /// counter only needs exact sources for its already reviewed requests.
    pub(crate) fn trade_prospects(&self) -> impl Iterator<Item = (&str, &[GiftSelection])> {
        self.offers
            .iter()
            .filter_map(|offer| match offer.command.handover() {
                Some(NpcHandover::Offer { recipient, .. }) => Some((recipient.as_str(), &[][..])),
                _ => None,
            })
            .chain(self.pending_trade_counters.iter().filter_map(|(_, offer)| {
                let terms = offer.command.handover()?.unproven_counter()?;
                Some((terms.counterpart.as_str(), terms.requested.as_slice()))
            }))
    }

    /// Add back a revision only when every requested line still has an
    /// eligible original disclosure. Variants for the same prior terms
    /// share one funded proof. Restore their original catalogue positions.
    pub(crate) fn join_counter_proofs(
        &mut self,
        state: &SimulationState,
        actor: &str,
        exact: &[Arc<TradeEvidence>],
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let pending = std::mem::take(&mut self.pending_trade_counters);
        if pending.is_empty() || exact.is_empty() {
            return Ok(());
        }
        type CounterProof = (Arc<CounterTerms>, Option<Arc<TradeEvidence>>);
        let bytes = pending
            .len()
            .checked_mul(size_of::<CounterProof>())
            .ok_or(ExecutionError::Capacity)?;
        let _workspace = budget.reserve(bytes)?;
        let mut proofs = Vec::<CounterProof>::with_capacity(pending.len());
        let mut inserted = 0;
        for (position, mut offer) in pending {
            let PreparedNpcInstruction::Handover(NpcHandover::Counter {
                terms, evidence, ..
            }) = &mut offer.command
            else {
                return Err(ExecutionError::Invariant);
            };
            let proof = if let Some((_, proof)) =
                proofs.iter().find(|(prior, _)| Arc::ptr_eq(prior, terms))
            {
                proof.clone()
            } else {
                let proof = counter_proof(state, actor, terms, exact, budget)?;
                proofs.push((Arc::clone(terms), proof.clone()));
                proof
            };
            if proof.is_some() {
                *evidence = proof;
                self.append_detail_offer(offer)?;
                self.offers[position + inserted..].rotate_right(1);
                inserted += 1;
            }
        }
        Ok(())
    }

    /// Insert only exact admitted trades at the existing give choice's place
    /// in the bounded authored shortlist. The old gift still works when the
    /// independent history read has no usable result.
    pub(crate) fn add_disclosed_trades(
        &mut self,
        state: &SimulationState,
        read: &AcceptedActorRead,
        terms: &[NpcTradeLot],
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        if terms.is_empty() {
            return Ok(());
        }
        let actor = &read.perception.actor_id;
        let Some(_) = state.installed.retained.social_offer_read.as_ref() else {
            return Ok(());
        };
        let Some(scope) = CurrentBodyReadScope::prepare(
            &state.reception,
            &state.physical.entities,
            &state.installed,
            &state.experience,
            &crate::worlds::InstalledEvidenceMeaning,
            actor,
        )?
        else {
            return Ok(());
        };
        self.trade = super::basket::NpcTradeCatalogue::capture(state, read, &self.offers, terms, budget)?;
        let maximum = GIFT_COPY.resident_proposals;
        let mut count = 0;
        let mut index = 0;
        let actor_body = state
            .physical
            .entities
            .get(actor)
            .ok_or(ExecutionError::MissingActor)?;
        while index < self.offers.len() {
            let base = &self.offers[index];
            let Some(NpcHandover::Offer { recipient, lot }) = base.command.handover() else {
                if matches!(base.command.handover(),
                    Some(NpcHandover::Counter { .. } | NpcHandover::Show { .. })) {
                    if count == maximum {
                        self.offers.remove(index);
                        continue;
                    }
                    count += 1;
                }
                index += 1;
                continue;
            };
            if count == maximum {
                self.offers.remove(index);
                continue;
            }
            let NpcOfferMeaning::Handover { body: Some(body) } = base.meaning else {
                return Err(ExecutionError::Invariant);
            };
            let subject = read
                .perception
                .bodies
                .get(body)
                .ok_or(ExecutionError::Invariant)?;
            let target = state.physical.entities.get(recipient);
            if !terms
                .iter()
                .any(|entry| entry.evidence.counterpart() == recipient)
                || subject.source_id != *recipient
                || !scope
                    .native_body(recipient)?
                    .is_some_and(|current| current.field.id == subject.lease_id)
                || !trade_lot_current(state, actor, lot, true)
                || !target
                    .map(|body| gift_participant(state, body))
                    .transpose()?
                    .unwrap_or(false)
            {
                index += 1;
                count += 1;
                continue;
            }
            let target = target.ok_or(ExecutionError::Invariant)?;
            let reach = state.installed.retained.item_handling_read.reach;
            if crate::geometry::interaction_reach(actor_body, target, reach, budget)?.is_none() {
                index += 1;
                count += 1;
                continue;
            }

            // From here only the exact old gift row's index changes. Each
            // detached term is checked against its own accepted receipt.
            for disclosed in terms
                .iter()
                .filter(|entry| entry.evidence.counterpart() == target.id)
            {
                if count == maximum {
                    break;
                }
                let Some(NpcHandover::Offer { lot, .. }) = self.offers[index].command.handover()
                else {
                    return Err(ExecutionError::Invariant);
                };
                if !disclosed.evidence.current(state, actor, &target.id)
                {
                    continue;
                }
                let offered = make_trade(state, body, lot, disclosed, budget)?;
                if self.offers.len() == self.offers.capacity() {
                    let step = self.offers.capacity().max(4);
                    let extra = step
                        .checked_mul(size_of::<PreparedNpcOffer>())
                        .ok_or(ExecutionError::Capacity)?;
                    self._storage.resize(
                        self._storage
                            .bytes()
                            .checked_add(extra)
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    self.offers
                        .try_reserve_exact(step)
                        .map_err(|_| ExecutionError::Capacity)?;
                }
                self.offers.insert(index, offered);
                index += 1;
                count += 1;
            }
            if count == maximum {
                self.offers.remove(index);
            } else {
                index += 1;
                count += 1;
            }
        }
        Ok(())
    }
}

fn counter_proof(
    state: &SimulationState,
    actor: &str,
    terms: &CounterTerms,
    exact: &[Arc<TradeEvidence>],
    budget: &ByteBudget,
) -> Result<Option<Arc<TradeEvidence>>, ExecutionError> {
    if !terms.source.source_current(state, actor) {
        return Ok(None);
    }
    let _selection = budget.reserve(terms.requested.len() * size_of::<&TradeEvidence>())?;
    let mut lines = Vec::with_capacity(terms.requested.len());
    for selected in &terms.requested {
        let Some(line) = exact.iter().find(|line| {
            line.counterpart() == terms.counterpart
                && line
                    .only_lot()
                    .is_some_and(|lot| selected.matches_disclosure(lot))
                && line.current(state, actor, &terms.counterpart)
        }) else {
            return Ok(None);
        };
        lines.push(line.as_ref());
    }
    Ok(Some(TradeEvidence::basket(&lines, budget)?))
}

fn make_trade(
    state: &SimulationState,
    body: usize,
    lot: &GiftLot,
    disclosed: &NpcTradeLot,
    budget: &ByteBudget,
) -> Result<PreparedNpcOffer, ExecutionError> {
    let copy = &*GIFT_COPY;
    let wanted = disclosed
        .evidence
        .only_lot()
        .ok_or(ExecutionError::Invariant)?;
    let peer = disclosed.evidence.counterpart();
    let definition = state
        .installed
        .retained
        .items
        .get(&lot.definition_pin.id)
        .ok_or(ExecutionError::Invariant)?;
    let _numbers = budget.reserve(64)?;
    let give = lot.quantity.to_string();
    let receive = wanted.quantity.to_string();
    let bytes = heap_sum([
        lot.heap_bytes().ok_or(ExecutionError::Capacity)?,
        16,
        lot.item_id.len(),
        give.len(),
        wanted.item_id.len(),
        peer.len(),
        casting::text_bound([
            &definition.named.name,
            &disclosed.name,
            &disclosed.description,
        ])?
        .checked_mul(2)
        .ok_or(ExecutionError::Capacity)?,
        (copy.exchange_description.len() + copy.decision.len() + 64)
            .checked_mul(12)
            .ok_or(ExecutionError::Capacity)?,
    ])
    .ok_or(ExecutionError::Capacity)?;
    let mut storage = budget.reserve(bytes)?;
    let id = format!("trade:{}:{}:{}:{}", lot.item_id, give, wanted.item_id, peer);
    let mut description = fill_terms(copy.exchange_description, |part, text| {
        let (quantity, name) = match part {
            "give" => (&give, &definition.named.name),
            "receive" => (&receive, &disclosed.name),
            _ => return Err(ExecutionError::Invariant),
        };
        text.push_str(quantity);
        text.push_str(" ");
        text.push_text(name);
        Ok(())
    })?;
    description.push_str(" ");
    description.push_text(&disclosed.description);
    description.push_str(" ");
    description.push_str(copy.decision);
    storage.resize(
        heap_sum([
            lot.heap_bytes().ok_or(ExecutionError::Capacity)?,
            description.storage_bytes(),
            id.capacity(),
        ])
        .ok_or(ExecutionError::Capacity)?,
    )?;
    Ok(PreparedNpcOffer {
        description: Some(description),
        id,
        meaning: NpcOfferMeaning::Handover { body: Some(body) },
        command: PreparedNpcInstruction::Handover(NpcHandover::Exchange {
            evidence: Arc::clone(&disclosed.evidence),
            lot: lot.clone(),
        }),
        transition: WorkTransitionMode::Continue,
        temporary: None,
        next_at: None,
        _storage: storage,
    })
}
