//! Exact private trade history extends already authorized give choices.
use super::*;
use crate::capture::npc_candidates::{
    PreparedNpcOffer, gifts::basket::NpcTradeCatalogue,
};
pub use crate::capture::npc_candidates::gifts::basket::{NpcTradeLine, NpcTradeSelection};

pub struct RuntimeNpcTradeDraft {
    pub(super) offer: PreparedNpcOffer,
}
impl RuntimeNpcTradeDraft {
    pub fn action_id(&self) -> &str {
        &self.offer.id
    }

    pub fn terms(&self) -> Option<&crate::text::JsText> {
        self.offer.description.as_ref()
    }
}
use crate::{
    capture::PreparedNpcRead,
    experience::PersonalSourceKind,
    handover::{GiftSelection, NpcTradeLot, TradeEvidence, gift_participant},
    runtime::private_history::RuntimePersonalBrowseCut,
};

impl RuntimeNpcRead {
    fn trade_catalogue(&self) -> Option<&NpcTradeCatalogue> {
        self.action_catalogue.as_ref().map(|source| &source.candidates)
            .or_else(|| self.candidates())
            .and_then(|candidates| candidates.trade.as_ref())
    }

    pub fn trade_basket_peers(&self) -> impl Iterator<Item = &str> {
        self.trade_catalogue().into_iter().flat_map(NpcTradeCatalogue::peers)
    }

    pub fn trade_basket_give(&self) -> impl Iterator<Item = NpcTradeLine<'_>> {
        self.trade_catalogue().into_iter().flat_map(NpcTradeCatalogue::own_lines)
    }

    pub fn trade_basket_receive(&self, peer: &str) -> impl Iterator<Item = NpcTradeLine<'_>> {
        self.trade_catalogue().into_iter().flat_map(move |catalogue| catalogue.received_lines(peer))
    }

    pub(super) fn draft_trade_basket(
        &self, partner: &str, alias: &str, give: &[NpcTradeSelection], receive: &[NpcTradeSelection],
        budget: &ByteBudget,
    ) -> Result<Option<RuntimeNpcTradeDraft>, RuntimeError> {
        let Some(catalogue) = self.trade_catalogue() else { return Ok(None) };
        Ok(catalogue.prepare(partner, alias, give, receive, budget)
            .map_err(failure)?.map(|offer| RuntimeNpcTradeDraft { offer }))
    }

    pub(super) fn append_detail_action(&mut self, offer: PreparedNpcOffer) -> Result<usize, RuntimeError> {
        let candidates = if let Some(catalogue) = &mut self.action_catalogue {
            &mut catalogue.candidates
        } else if let Some(PreparedNpcRead::Offers(candidates)) = &mut self.preparation {
            candidates
        } else {
            return Err(failure("NPC choices are unavailable"));
        };
        candidates.append_detail_offer(offer).map_err(failure)
    }

    /// A detached catalogue needs no further world turn when it contains no
    /// reachable proposal or revision that could use remembered terms.
    pub fn has_npc_trade_prospects(&self) -> bool {
        match self.preparation.as_ref() {
            Some(PreparedNpcRead::Offers(offers)) => offers.trade_prospects().next().is_some(),
            _ => false,
        }
    }
}

impl NativeWorldSession {
    /// Borrow the stored-history cut when a prepared proposal or revision
    /// has a usable give side and the actor could have trade history.
    /// The application copies this small selection, releases the world turn,
    /// and performs its indexed lookup on a separate PostgreSQL connection.
    pub fn with_npc_trade_prospects<T>(
        &self,
        read: &RuntimeNpcRead,
        prepare: impl FnOnce(
            RuntimePersonalBrowseCut<'_>,
            &mut dyn Iterator<Item = (&str, &[GiftSelection])>,
            usize,
            usize,
        ) -> T,
    ) -> Result<Option<T>, RuntimeError> {
        let state = &self.session.accepted().map_err(failure)?.state;
        let scope = &read.historical_scope;
        if !self.npc_host_current(read) || !scope.still_permitted(state) {
            return Ok(None);
        }
        let Some(PreparedNpcRead::Offers(offers)) = read.preparation.as_ref() else {
            return Ok(None);
        };
        let Some(policy) = state.installed.retained.social_offer_read.as_ref() else {
            return Ok(None);
        };
        let mut peers = offers.trade_prospects().peekable();
        if peers.peek().is_none()
            || !state
                .experience
                .optional_collection(&scope.actor_id, PersonalSourceKind::Awareness)
                .map_err(failure)?
                .is_some_and(|awareness| {
                    !awareness.coverage().complete || awareness.has_known_agreement_body()
                })
        {
            return Ok(None);
        }
        Ok(Some(prepare(
            RuntimePersonalBrowseCut {
                world: &scope.world_id,
                generation: &scope.generation,
                actor: &scope.actor_id,
                durable_revision: scope.durable_revision,
                privacy_revision: scope.privacy_revision,
                at: scope.at,
                identity_through: scope.identity_through,
            },
            &mut peers,
            policy.copy().candidate_lots,
            policy.copy().resident_proposals,
        )))
    }

    /// Join only still-permitted terms to the prepared proposal or revision.
    /// Presentation storage drops after this synchronous join.
    pub fn join_npc_trade_prospects(
        &self,
        read: &mut RuntimeNpcRead,
        terms: &[NpcTradeLot],
        exact: &[std::sync::Arc<TradeEvidence>],
    ) -> Result<(), RuntimeError> {
        let state = &self.session.accepted().map_err(failure)?.state;
        let scope = &read.historical_scope;
        if (terms.is_empty() && exact.is_empty())
            || !self.npc_host_current(read)
            || !scope.still_permitted(state)
            || state.physical.header.paused
        {
            return Ok(());
        }
        let Some(actor) = state.physical.entities.get(&scope.actor_id) else {
            return Ok(());
        };
        if !gift_participant(state, actor).map_err(failure)? {
            return Ok(());
        }
        if let Some(PreparedNpcRead::Offers(offers)) = read.preparation.as_mut() {
            offers
                .join_counter_proofs(state, &actor.id, exact, &self.budget)
                .map_err(failure)?;
            offers
                .add_disclosed_trades(state, &read.read, terms, &self.budget)
                .map_err(failure)?;
        }
        Ok(())
    }
}
