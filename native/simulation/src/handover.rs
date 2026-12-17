//! Active consent is a single authoritative pending collection. Its indexes
//! contain only current participants, exact lots and the next deadline.
use crate::{
    execution::ExecutionError,
    host::{ByteBudget, ResidentReservation, retained_size::HeapBytes},
    identity::MAX_SAFE_INTEGER,
    state::EntityStore,
    values::{DefinitionPin, is_safe_record_id},
};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use std::{
    collections::{BTreeMap, BTreeSet},
    mem::size_of,
    sync::Arc,
};

/// One atomic transfer uses the shared stock-operation envelope.
pub fn trade_lot_limit() -> usize {
    crate::stock_transfer::limits().moved_lots
}

/// Compact remembered-item suggestions use the same bundled-world limit as
/// Source. The exact Handover command can bind any eligible received lot.
pub fn trade_suggestion_limit() -> usize {
    crate::worlds::base_handover::GIFT_COPY.candidate_lots
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GiftLot {
    pub item_id: String,
    pub definition_pin: DefinitionPin,
    pub quantity: u64,
    pub whole: bool,
    pub revision: u64,
    pub placement_revision: u64,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub capacity: Option<u64>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub contents_revision: Option<u64>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub subtree_revision: Option<u64>,
}
impl HeapBytes for GiftLot {
    fn heap_bytes(&self) -> Option<usize> {
        crate::host::retained_size::heap_sum([
            self.item_id.heap_bytes()?,
            self.definition_pin.id.heap_bytes()?,
            self.definition_pin.digest.heap_bytes()?,
        ])
    }
}

impl GiftLot {
    pub(crate) fn selection(&self) -> GiftSelection {
        GiftSelection {
            item_id: self.item_id.clone(),
            quantity: self.quantity,
            expected_revision: Some(self.revision),
            placement_revision: Some(self.placement_revision),
            expected_contents_revision: self.contents_revision,
        }
    }

    /// Check the actual persisted offer shape before using its received terms.
    /// This confers no stock access. The command rechecks current ownership.
    pub fn valid_shape(&self) -> bool {
        let container = self.contents_revision.is_some();
        is_safe_record_id(&self.item_id)
            && self.definition_pin.is_valid()
            && (1..=MAX_SAFE_INTEGER).contains(&self.quantity)
            && self.revision <= MAX_SAFE_INTEGER
            && self.placement_revision <= MAX_SAFE_INTEGER
            && container == self.capacity.is_some()
            && container == self.subtree_revision.is_some()
            && (!container || self.whole)
            && self
                .capacity
                .is_none_or(|value| (1..=MAX_SAFE_INTEGER).contains(&value))
            && self
                .contents_revision
                .is_none_or(|value| value <= MAX_SAFE_INTEGER)
            && self
                .subtree_revision
                .is_none_or(|value| value <= MAX_SAFE_INTEGER)
    }

}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GiftOffer {
    pub id: String,
    pub revision: u64,
    pub offerer_id: String,
    pub recipient_id: String,
    pub offered: Vec<GiftLot>,
    pub requested: Vec<GiftLot>,
    pub created_at: f64,
    pub expires_at: f64,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub(crate) lapsed: bool,
}
impl GiftOffer {
    pub fn lot(&self) -> &GiftLot {
        &self.offered[0]
    }
    pub fn party(&self, actor: &str) -> bool {
        self.offerer_id == actor || self.recipient_id == actor
    }

    pub(crate) fn lots(&self) -> impl Iterator<Item = &GiftLot> + Clone {
        self.offered.iter().chain(&self.requested)
    }

    fn valid_shape(&self, at: f64) -> bool {
        [&self.id, &self.offerer_id, &self.recipient_id]
            .into_iter()
            .all(|id| is_safe_record_id(id))
            && self.offerer_id != self.recipient_id
            && (1..=MAX_SAFE_INTEGER).contains(&self.revision)
            && !self.offered.is_empty()
            && self.offered.len().saturating_add(self.requested.len())
                <= crate::stock_transfer::limits().moved_lots
            && self.lots().enumerate().all(|(position, lot)| {
                lot.valid_shape()
                    && self
                        .lots()
                        .take(position)
                        .all(|prior| prior.item_id != lot.item_id)
            })
            && self.created_at.is_finite()
            && self.created_at >= 0.0
            && self.created_at <= at
            && self.expires_at.is_finite()
            && self.expires_at > self.created_at
    }
}

pub(crate) struct RetainedGift {
    pub(crate) offer: GiftOffer,
    _custody: ResidentReservation,
}

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
struct Deadline(u64);
impl Deadline {
    // Installation and command admission already require nonnegative finite
    // times. Their IEEE bits therefore have the same order as game time.
    fn new(at: f64) -> Self {
        Self((at + 0.0).to_bits())
    }
}

pub(crate) struct GiftState {
    rows: IndexMap<String, Arc<RetainedGift>>,
    parties: BTreeMap<String, BTreeSet<String>>,
    lots: BTreeMap<String, BTreeSet<String>>,
    deadlines: BTreeMap<Deadline, BTreeSet<String>>,
    review: BTreeSet<String>,
    issued: IndexMap<String, Arc<RetainedIssuance>>,
    issued_by: BTreeMap<String, BTreeSet<String>>,
    issued_deadlines: BTreeMap<Deadline, BTreeSet<String>>,
}

/// Holding the authorization reference does not retain its terms or attest to
/// the counterpart's decision. It exists only until the issuer learns an end
/// or reaches the original deadline.
#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct GiftIssuance {
    id: String,
    pub(crate) revision: u64,
    pub(crate) actor: String,
    pub(crate) target: String,
    expires_at: f64,
}
struct RetainedIssuance {
    issuance: GiftIssuance,
    _custody: ResidentReservation,
}

pub(crate) struct GiftUndo(GiftInverse);
enum GiftInverse {
    Row {
        id: String,
        prior: Option<(usize, Arc<RetainedGift>, bool)>,
        has_after: bool,
    },
    Review {
        id: String,
        was_requested: bool,
    },
    Issuance {
        id: String,
        prior: Option<(usize, Arc<RetainedIssuance>)>,
        has_after: bool,
    },
}
impl GiftUndo {
    pub(crate) fn saved_change(&self) -> Option<(&str, bool, bool)> {
        match &self.0 {
            GiftInverse::Row { id, prior, .. } => Some((id.as_str(), false, prior.is_some())),
            GiftInverse::Issuance { id, prior, .. } => Some((id.as_str(), true, prior.is_some())),
            GiftInverse::Review { .. } => None,
        }
    }

    pub(crate) fn revert(self, state: &mut GiftState) -> Result<(), ExecutionError> {
        match self.0 {
            GiftInverse::Row {
                id,
                prior,
                has_after,
            } => {
                if state.rows.contains_key(&id) != has_after {
                    return Err(ExecutionError::Invariant);
                }
                if has_after {
                    state.remove(&id);
                }
                if let Some((ordinal, prior, review)) = prior {
                    state.insert(ordinal, prior);
                    if review {
                        state.review.insert(id);
                    }
                }
            }
            GiftInverse::Issuance { id, prior, has_after } => {
                if state.issued.contains_key(&id) != has_after {
                    return Err(ExecutionError::Invariant);
                }
                if has_after {
                    state.remove_issuance(&id);
                }
                if let Some((ordinal, prior)) = prior {
                    state.insert_issuance(ordinal, prior);
                }
            }
            GiftInverse::Review { id, was_requested } => {
                if !state.rows.contains_key(&id) {
                    return Err(ExecutionError::Invariant);
                }
                if was_requested {
                    state.review.insert(id);
                } else {
                    state.review.remove(&id);
                }
            }
        }
        Ok(())
    }
}

/// Current received terms and their private result notices use one installed
/// item exchange family. Ordinary agreements never enter this channel.
pub(crate) fn item_agreement_event(event: &str) -> bool {
    matches!(event, "item-offered" | "item-shown" | "offer-accepted" | "offer-declined"
        | "offer-withdrawn" | "offer-expired" | "offer-lapsed" | "offer-own-ending" | "offer-unavailable")
}

impl GiftState {
    pub(crate) fn install(
        mut saved: crate::install::ImportedCollection,
        saved_present: bool,
        mut issuances: crate::install::ImportedCollection,
        issued_present: bool,
        entities: &EntityStore,
        at: f64,
        budget: &ByteBudget,
    ) -> Result<Self, crate::install::InstallError> {
        use crate::install::InstallError;
        let mut state = Self {
            rows: IndexMap::new(),
            parties: BTreeMap::new(),
            lots: BTreeMap::new(),
            deadlines: BTreeMap::new(),
            review: BTreeSet::new(),
            issued: IndexMap::new(),
            issued_by: BTreeMap::new(),
            issued_deadlines: BTreeMap::new(),
        };
        fn validate_current_rows(
            collection: &mut crate::install::ImportedCollection, field: &str, present: bool,
        ) -> Result<(), InstallError> {
            if !collection.coverage.complete || collection.coverage.parent_present != present
                || (!present && !collection.rows.is_empty())
            {
                return Err(InstallError::ParentPresence);
            }
            collection.rows.sort_unstable_by_key(|row| row.position);
            let mut previous = None;
            for row in &collection.rows {
                crate::install::rows::validate_map_row(
                    row, "[\"world\"]", field, &row.slot, collection.coverage.next_ordinal,
                )?;
                if previous.replace(row.position) == Some(row.position) {
                    return Err(InstallError::RowPlacement);
                }
            }
            Ok(())
        }
        validate_current_rows(&mut saved, "itemOffers", saved_present)?;
        validate_current_rows(&mut issuances, "issuedItemOffers", issued_present)?;
        for record in saved.rows {
            let id = record.slot;
            let _decode = crate::install::reserve_typed_parse::<GiftOffer>(
                &record.payload, size_of::<GiftOffer>(), None, budget,
            )?;
            let offer: GiftOffer = serde_json::from_str(&record.payload)
                .map_err(|_| InstallError::CurrentFormat)?;
            if state.rows.contains_key(&id)
                || id != offer.id
                || !offer.valid_shape(at)
                || offer.expires_at < at
                || !entities
                    .get(&offer.offerer_id)
                    .is_some_and(|entity| entity.actor.is_some())
                || !entities
                    .get(&offer.recipient_id)
                    .is_some_and(|entity| entity.actor.is_some())
            {
                return Err(InstallError::CurrentFormat);
            }
            let row = Self::fund(offer, budget).map_err(|_| InstallError::Capacity)?;
            // A save can fall between a stock change and the next clock step.
            state.review.insert(id);
            state.insert(state.rows.len(), row);
        }
        for record in issuances.rows {
            let id = record.slot;
            let _decode = crate::install::reserve_typed_parse::<GiftIssuance>(
                &record.payload, size_of::<GiftIssuance>(), None, budget,
            )?;
            let issuance: GiftIssuance = serde_json::from_str(&record.payload)
                .map_err(|_| InstallError::CurrentFormat)?;
            if state.issued.contains_key(&id)
                || id != issuance.id
                || ![&id, &issuance.actor, &issuance.target].into_iter().all(|id| is_safe_record_id(id))
                || issuance.actor == issuance.target
                || !(1..=MAX_SAFE_INTEGER).contains(&issuance.revision)
                || !issuance.expires_at.is_finite()
                || issuance.expires_at < at
                || state.get(&id).is_some_and(|offer| {
                    offer.revision != issuance.revision
                        || offer.offerer_id != issuance.actor
                        || offer.recipient_id != issuance.target
                        || offer.expires_at != issuance.expires_at
                })
            {
                return Err(InstallError::CurrentFormat);
            }
            let row = Self::fund_issuance(issuance, budget).map_err(|_| InstallError::Capacity)?;
            state.insert_issuance(state.issued.len(), row);
        }
        Ok(state)
    }
    pub(crate) fn validate_definitions(
        &self,
        definitions: &crate::install::RetainedDefinitions,
        budget: &ByteBudget,
    ) -> Result<(), crate::install::InstallError> {
        use crate::install::InstallError;
        if self.rows.is_empty() && self.issued.is_empty() {
            return Ok(());
        }
        let policy = definitions
            .social_offer_read
            .as_ref()
            .ok_or(InstallError::CurrentFormat)?;
        for retained in self.rows.values() {
            let offer = &retained.offer;
            if offer.expires_at > offer.created_at + policy.pending_seconds
                || offer.lots().any(|lot| {
                    !definitions
                        .items
                        .get(&lot.definition_pin.id)
                        .is_some_and(|definition| {
                            definition.pin == lot.definition_pin && definition.portable
                        })
                })
            {
                return Err(InstallError::CurrentFormat);
            }
        }
        let pair_keys = if policy.one_pending_per_pair {
            self.parties.values().map(BTreeSet::len).max().unwrap_or(0)
        } else {
            0
        };
        let pair_bytes = crate::host::retained_size::tree_node_bound::<&str, ()>()
            .and_then(|size| size.checked_mul(pair_keys))
            .ok_or(InstallError::Capacity)?;
        let _pairs = budget
            .reserve(pair_bytes)
            .map_err(|_| InstallError::Capacity)?;
        for (actor, ids) in &self.parties {
            let mut outgoing = 0;
            let mut incoming = 0;
            let mut counterparts = BTreeSet::<&str>::new();
            for id in ids {
                let offer = self.get(id).ok_or(InstallError::CurrentFormat)?;
                if offer.lapsed {
                    continue;
                }
                let other = if offer.offerer_id == *actor {
                    outgoing += 1;
                    &offer.recipient_id
                } else {
                    incoming += 1;
                    &offer.offerer_id
                };
                if policy.one_pending_per_pair && !counterparts.insert(other) {
                    return Err(InstallError::CurrentFormat);
                }
            }
            if incoming > policy.incoming || outgoing > policy.outgoing {
                return Err(InstallError::CurrentFormat);
            }
        }
        Ok(())
    }

    fn fund(offer: GiftOffer, budget: &ByteBudget) -> Result<Arc<RetainedGift>, ExecutionError> {
        // Fund the immutable offer and all of its exact index keys. An undo
        // entry may hold this body independently of current membership.
        let capacity = Self::record_bytes(&offer).ok_or(ExecutionError::Capacity)?;
        let custody = budget.reserve_record(capacity)?;
        Ok(Arc::new(RetainedGift {
            offer,
            _custody: custody,
        }))
    }
    pub(crate) fn record_bytes(offer: &GiftOffer) -> Option<usize> {
        let base = offer
            .id
            .capacity()
            .checked_add(offer.offerer_id.capacity())?
            .checked_add(offer.recipient_id.capacity())?
            .checked_mul(6)?
            .checked_add(2048)?
            .checked_add(offer.id.capacity())?
            .checked_add(crate::host::retained_size::tree_node_bound::<String, ()>()?)?;
        let slots = offer
            .offered
            .capacity()
            .checked_add(offer.requested.capacity())?;
        offer.lots().try_fold(
            base.checked_add(slots.checked_mul(std::mem::size_of::<GiftLot>())?)?,
            |size, lot| {
                let text = lot
                    .item_id
                    .capacity()
                    .checked_add(lot.definition_pin.id.capacity())?
                    .checked_add(lot.definition_pin.digest.capacity())?;
                size.checked_add(text.checked_mul(6)?)?
                    .checked_add(offer.id.capacity())?
                    .checked_add(crate::host::retained_size::tree_node_bound::<String, ()>()?)?
                    .checked_add(256)
            },
        )
    }

    fn insert(&mut self, ordinal: usize, retained: Arc<RetainedGift>) {
        let offer = &retained.offer;
        let id = offer.id.clone();
        for lot in offer.lots() {
            self.lots.entry(lot.item_id.clone()).or_default().insert(id.clone());
        }
        for actor in [&offer.offerer_id, &offer.recipient_id] {
            self.parties
                .entry(actor.clone())
                .or_default()
                .insert(id.clone());
        }
        self.deadlines
            .entry(Deadline::new(offer.expires_at))
            .or_default()
            .insert(id.clone());
        self.rows.shift_insert(ordinal, id, retained);
    }
    fn remove(&mut self, id: &str) -> Option<(usize, Arc<RetainedGift>, bool)> {
        let (ordinal, _, retained) = self.rows.shift_remove_full(id)?;
        let offer = &retained.offer;
        for lot in offer.lots() {
            remove_key(&mut self.lots, &lot.item_id, id);
        }
        for actor in [&offer.offerer_id, &offer.recipient_id] {
            remove_key(&mut self.parties, actor, id);
        }
        remove_key(&mut self.deadlines, &Deadline::new(offer.expires_at), id);
        Some((ordinal, retained, self.review.remove(id)))
    }
    pub(crate) fn add(
        &mut self,
        offer: GiftOffer,
        budget: &ByteBudget,
    ) -> Result<GiftUndo, ExecutionError> {
        if self.rows.contains_key(&offer.id) {
            return Err(ExecutionError::Invariant);
        }
        let id = offer.id.clone();
        let row = Self::fund(offer, budget)?;
        self.insert(self.rows.len(), row);
        Ok(GiftUndo(GiftInverse::Row {
            id,
            prior: None,
            has_after: true,
        }))
    }
    pub(crate) fn replace(
        &mut self,
        offer: GiftOffer,
        budget: &ByteBudget,
    ) -> Result<GiftUndo, ExecutionError> {
        let id = offer.id.clone();
        let prepared = Self::fund(offer, budget)?;
        let prior = self.remove(&id).ok_or(ExecutionError::Invariant)?;
        self.insert(prior.0, prepared);
        Ok(GiftUndo(GiftInverse::Row {
            id,
            prior: Some(prior),
            has_after: true,
        }))
    }

    pub(crate) fn finish(&mut self, id: &str) -> Result<GiftUndo, ExecutionError> {
        let prior = self.remove(id).ok_or(ExecutionError::Invariant)?;
        Ok(GiftUndo(GiftInverse::Row {
            id: id.into(),
            prior: Some(prior),
            has_after: false,
        }))
    }
    pub(crate) fn get(&self, id: &str) -> Option<&GiftOffer> {
        self.retained(id).map(|row| &row.offer)
    }

    /// Share the already funded body with an ending that removes its index row.
    pub(crate) fn retained(&self, id: &str) -> Option<&Arc<RetainedGift>> {
        self.rows.get(id)
    }
    pub(crate) fn for_actor(&self, actor: &str) -> impl Iterator<Item = &GiftOffer> {
        self.parties
            .get(actor)
            .into_iter()
            .flatten()
            .filter_map(|id| self.get(id))
    }
    /// Stable pending offer IDs referencing exactly this lot. The caller
    /// supplies affected ancestors or descendants when a container changes.
    pub(crate) fn for_item(&self, item: &str) -> impl Iterator<Item = &str> {
        self.lots.get(item).into_iter().flatten().map(String::as_str)
    }
    pub(crate) fn review_pending(&self, id: &str) -> bool {
        self.review.contains(id)
    }

    pub(crate) fn can_queue_review(&self, id: &str) -> bool {
        self.rows.contains_key(id) && !self.review_pending(id)
    }

    /// The row already funds one review key for its entire pending lifetime.
    pub(crate) fn queue_review(&mut self, id: String) -> Result<GiftUndo, ExecutionError> {
        if !self.can_queue_review(&id) {
            return Err(ExecutionError::Invariant);
        }
        let undo = GiftUndo(GiftInverse::Review {
            id: id.clone(),
            was_requested: false,
        });
        self.review.insert(id);
        Ok(undo)
    }

    pub(crate) fn take_review(&mut self, id: &str) -> Option<GiftUndo> {
        self.review.take(id).map(|id| {
            GiftUndo(GiftInverse::Review {
                id,
                was_requested: true,
            })
        })
    }

    pub(crate) fn review_ids(&self) -> impl Iterator<Item = (usize, &str)> {
        self.review
            .iter()
            .filter_map(|id| self.rows.get_index_of(id).map(|order| (order, id.as_str())))
    }

    pub(crate) fn next_deadline(&self) -> Option<f64> {
        self.deadlines.first_key_value().map(|(at, _)| at)
            .into_iter()
            .chain(self.issued_deadlines.first_key_value().map(|(at, _)| at))
            .min()
            .map(|at| f64::from_bits(at.0))
    }
    pub(crate) fn next_due(&self, at: f64) -> Option<&Arc<RetainedGift>> {
        let (_, ids) = self.deadlines.range(..=Deadline::new(at)).next()?;
        // Simultaneous deadlines keep the same ordinary offer order, which
        // the changed world row and rollback entries already preserve.
        ids.iter()
            .filter_map(|id| self.rows.get_full(id))
            .min_by_key(|(ordinal, _, _)| *ordinal)
            .map(|(_, _, retained)| retained)
    }
    pub(crate) fn is_empty(&self) -> bool {
        self.rows.is_empty()
    }
}

impl GiftState {
    fn issuance_bytes(issuance: &GiftIssuance) -> Option<usize> {
        issuance.id.len().checked_mul(5)?
            .checked_add(issuance.actor.len().checked_mul(2)?)?
            .checked_add(issuance.target.len())?
            .checked_add(1024)
    }
    fn fund_issuance(
        issuance: GiftIssuance,
        budget: &ByteBudget,
    ) -> Result<Arc<RetainedIssuance>, ExecutionError> {
        let custody = budget.reserve_record(Self::issuance_bytes(&issuance)
            .ok_or(ExecutionError::Capacity)?)?;
        Ok(Arc::new(RetainedIssuance { issuance, _custody: custody }))
    }
    fn insert_issuance(&mut self, ordinal: usize, row: Arc<RetainedIssuance>) {
        let issuance = &row.issuance;
        let id = issuance.id.clone();
        self.issued_by.entry(issuance.actor.clone()).or_default().insert(id.clone());
        self.issued_deadlines.entry(Deadline::new(issuance.expires_at)).or_default().insert(id.clone());
        self.issued.shift_insert(ordinal, id, row);
    }
    fn remove_issuance(&mut self, id: &str) -> Option<(usize, Arc<RetainedIssuance>)> {
        let (ordinal, _, row) = self.issued.shift_remove_full(id)?;
        remove_key(&mut self.issued_by, &row.issuance.actor, id);
        remove_key(&mut self.issued_deadlines, &Deadline::new(row.issuance.expires_at), id);
        Some((ordinal, row))
    }
    pub(crate) fn record_issuance(
        &mut self,
        offer: &GiftOffer,
        budget: &ByteBudget,
    ) -> Result<GiftUndo, ExecutionError> {
        let bytes = offer.id.len().checked_add(offer.offerer_id.len())
            .and_then(|n| n.checked_add(offer.recipient_id.len()))
            .ok_or(ExecutionError::Capacity)?;
        let _copy = budget.reserve(bytes)?;
        let row = Self::fund_issuance(GiftIssuance {
            id: offer.id.clone(), revision: offer.revision, actor: offer.offerer_id.clone(),
            target: offer.recipient_id.clone(), expires_at: offer.expires_at,
        }, budget)?;
        let prior = self.remove_issuance(&offer.id);
        self.insert_issuance(prior.as_ref().map_or(self.issued.len(), |(ordinal, _)| *ordinal), row);
        Ok(GiftUndo(GiftInverse::Issuance { id: offer.id.clone(), prior, has_after: true }))
    }
    pub(crate) fn forget_issuance(&mut self, id: &str) -> Option<GiftUndo> {
        Some(GiftUndo(GiftInverse::Issuance {
            id: id.into(), prior: Some(self.remove_issuance(id)?), has_after: false,
        }))
    }
    pub(crate) fn issued(
        &self, actor: &str, id: &str, revision: u64, at: f64,
    ) -> Option<&GiftIssuance> {
        let issuance = &self.issued.get(id)?.issuance;
        (issuance.actor == actor && issuance.revision == revision && at < issuance.expires_at)
            .then_some(issuance)
    }
    pub(crate) fn issued_to_actor(&self, actor: &str, at: f64) -> impl Iterator<Item = &GiftIssuance> {
        self.issued_by.get(actor).into_iter().flatten().filter_map(move |id| {
            let issuance = &self.issued.get(id)?.issuance;
            (at < issuance.expires_at).then_some(issuance)
        })
    }
    pub(crate) fn due_issuance(&self, at: f64) -> Option<&str> {
        let (_, due) = self.issued_deadlines.range(..=Deadline::new(at)).next()?;
        due.first().map(String::as_str)
    }
    pub(crate) fn has_issuances(&self) -> bool {
        !self.issued.is_empty()
    }
    pub(crate) fn issuance_record(&self, id: &str) -> Option<&GiftIssuance> {
        self.issued.get(id).map(|record| &record.issuance)
    }
}

fn remove_key<K: Ord>(index: &mut BTreeMap<K, BTreeSet<String>>, key: &K, id: &str) {
    if let Some(ids) = index.get_mut(key) {
        ids.remove(id);
        if ids.is_empty() {
            index.remove(key);
        }
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum GiftOperation {
    Show,
    Offer,
    Counter,
    Accept,
    Decline,
    Withdraw,
}

impl GiftOperation {
    pub fn proposes(self) -> bool {
        matches!(self, Self::Offer | Self::Counter)
    }

    pub fn ends(self) -> bool {
        matches!(self, Self::Decline | Self::Withdraw)
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GiftSelection {
    pub item_id: String,
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    pub quantity: u64,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub expected_revision: Option<u64>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub placement_revision: Option<u64>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub expected_contents_revision: Option<u64>,
}

impl GiftSelection {
    pub(crate) fn matches_disclosure(&self, lot: &GiftLot) -> bool {
        self.item_id == lot.item_id
            && self.quantity <= lot.quantity
            && (!lot.whole || self.quantity == lot.quantity)
            && self.matches_revisions(lot.revision, lot.placement_revision, lot.contents_revision)
    }

    pub(crate) fn matches_revisions(
        &self,
        revision: u64,
        placement_revision: u64,
        contents_revision: Option<u64>,
    ) -> bool {
        self.expected_revision == Some(revision)
            && self.placement_revision == Some(placement_revision)
            && self.expected_contents_revision == contents_revision
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GiftIntent {
    pub handover_operation: GiftOperation,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub offered_items: Option<Vec<GiftSelection>>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub requested_items: Option<Vec<GiftSelection>>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub offer_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub expected_offer_revision: Option<u64>,
}
impl GiftIntent {
    pub fn valid(&self) -> bool {
        let prior = self.offer_id.as_deref().is_some_and(is_safe_record_id)
            && self
                .expected_offer_revision
                .is_some_and(|revision| revision <= MAX_SAFE_INTEGER);
        if self.handover_operation.proposes() || self.handover_operation == GiftOperation::Show {
            let Some(offered) = self.offered_items.as_deref() else {
                return false;
            };
            let requested = match (self.handover_operation, self.requested_items.as_deref()) {
                (GiftOperation::Show, None) => &[],
                (GiftOperation::Offer | GiftOperation::Counter, Some(requested)) => requested,
                _ => return false,
            };
            let terms = offered.iter().chain(requested);
            !offered.is_empty()
                && offered.len().saturating_add(requested.len())
                    <= crate::stock_transfer::limits().moved_lots
                && terms.clone().enumerate().all(|(position, item)| {
                    is_safe_record_id(&item.item_id)
                        && (1..=MAX_SAFE_INTEGER).contains(&item.quantity)
                        && item.expected_revision.is_some()
                        && item.placement_revision.is_some()
                        && terms
                            .clone()
                            .take(position)
                            .all(|prior| prior.item_id != item.item_id)
                })
                && if self.handover_operation == GiftOperation::Counter {
                    prior
                } else {
                    self.offer_id.is_none() && self.expected_offer_revision.is_none()
                }
        } else {
            self.offered_items.is_none() && self.requested_items.is_none() && prior
        }
    }

    pub fn retained_text_bytes(&self) -> usize {
        let terms = [&self.offered_items, &self.requested_items]
            .into_iter()
            .flatten()
            .map(|items| {
                items.capacity() * std::mem::size_of::<GiftSelection>()
                    + items
                        .iter()
                        .map(|item| item.item_id.capacity())
                        .sum::<usize>()
            })
            .sum::<usize>();
        terms + self.offer_id.as_ref().map_or(0, String::capacity)
    }
}

/// An exact received barter lot from the original participant's retained
/// awareness. The command must still validate current source and custody.
pub struct ReceivedTradeTerm {
    pub source: crate::experience::PersonalSourceRef,
    pub lot: GiftLot,
}

/// The first ordinal outside the same durable awareness snapshot that
/// supplied the exact latest terms. The read owner also supplies its bound
/// for checking the accepted portion after that snapshot.
#[derive(Clone, Copy, PartialEq, Eq)]
pub struct TradeAwarenessCut {
    pub next_ordinal: u64,
    pub scan_limit: usize,
}

pub struct TradeEvidence {
    world: String,
    actor: String,
    counterpart: String,
    generation: String,
    privacy_revision: u64,
    awareness_cut: TradeAwarenessCut,
    terms: Vec<ReceivedTradeTerm>,
    _custody: crate::host::ByteReservation,
}

pub(crate) struct CurrentTradeEvidence<'a> {
    captured: &'a TradeEvidence,
    // A line remains unknown here until a newer disclosure mentions it.
    newer: Vec<Option<bool>>,
    _custody: Option<crate::host::ByteReservation>,
}

impl CurrentTradeEvidence<'_> {
    pub(crate) fn lot(&self, position: usize, item_id: &str) -> Option<&GiftLot> {
        if self.newer.get(position) == Some(&Some(false)) {
            return None;
        }
        self.captured.lot(item_id)
    }
}

/// A separately funded display for one previously disclosed lot. Preparing a
/// choice consumes its exact evidence, without retaining these display strings.
pub struct NpcTradeLot {
    pub evidence: Arc<TradeEvidence>,
    pub name: crate::text::JsText,
    pub description: crate::text::JsText,
    pub custody: crate::host::ByteReservation,
}

impl TradeEvidence {
    /// Move the admitted command terms and their reservation from the exact
    /// read. Reserve only the added scope and shared command owner here.
    pub fn admit(
        world: &str,
        actor: &str,
        counterpart: &str,
        generation: &str,
        privacy_revision: u64,
        awareness_cut: TradeAwarenessCut,
        terms: Vec<ReceivedTradeTerm>,
        mut custody: crate::host::ByteReservation,
    ) -> Result<Self, crate::host::CapacityError> {
        use crate::host::CapacityError;

        let fixed = [
            world.len(),
            actor.len(),
            counterpart.len(),
            generation.len(),
        ]
        .into_iter()
        .try_fold(256usize, usize::checked_add)
        .ok_or(CapacityError)?;
        custody.resize(custody.bytes().checked_add(fixed).ok_or(CapacityError)?)?;
        let world = world.to_owned();
        let actor = actor.to_owned();
        let counterpart = counterpart.to_owned();
        let generation = generation.to_owned();
        Ok(Self {
            world,
            actor,
            counterpart,
            generation,
            privacy_revision,
            awareness_cut,
            terms,
            _custody: custody,
        })
    }

    /// Join only individually disclosed lines from the same authorized read.
    /// The command still validates every exact selection against these maxima.
    pub(crate) fn basket(
        lines: &[&Self],
        budget: &crate::host::ByteBudget,
    ) -> Result<Arc<Self>, crate::host::CapacityError> {
        use crate::host::CapacityError;
        let first = *lines.first().ok_or(CapacityError)?;
        let bytes = lines.iter().try_fold(
            lines.len().checked_mul(size_of::<ReceivedTradeTerm>()).ok_or(CapacityError)?,
            |bytes, line| {
                if line.world != first.world || line.actor != first.actor
                    || line.counterpart != first.counterpart || line.generation != first.generation
                    || line.privacy_revision != first.privacy_revision
                    || line.awareness_cut != first.awareness_cut
                {
                    return None;
                }
                let [term] = line.terms.as_slice() else { return None };
                bytes.checked_add(term.source.id.len())?
                    .checked_add(term.source.revision.len())?
                    .checked_add(term.lot.heap_bytes()?)
            },
        ).ok_or(CapacityError)?;
        let storage = budget.reserve(bytes)?;
        let terms = lines.iter().map(|line| ReceivedTradeTerm {
            source: line.terms[0].source.clone(),
            lot: line.terms[0].lot.clone(),
        }).collect();
        Self::admit(
            &first.world, &first.actor, &first.counterpart, &first.generation,
            first.privacy_revision, first.awareness_cut, terms, storage,
        ).map(Arc::new)
    }

    pub(crate) fn counterpart(&self) -> &str {
        &self.counterpart
    }

    pub(crate) fn only_lot(&self) -> Option<&GiftLot> {
        match self.terms.as_slice() {
            [selected] => Some(&selected.lot),
            _ => None,
        }
    }

    pub(crate) fn current(
        &self,
        state: &crate::simulation::SimulationState,
        actor: &str,
        counterpart: &str,
    ) -> bool {
        self.actor == actor
            && self.counterpart == counterpart
            && self.world == state.physical.header.id
            && state.experience.personal_references_current(
                &self.generation,
                actor,
                self.privacy_revision,
                self.terms.iter().map(|term| &term.source),
            )
    }

    /// Recheck selected lots against the accepted awareness after their durable
    /// read. Use only after checking the proof's current scope. Scan the
    /// actor's bounded suffix once for all lines and decode only addressed
    /// disclosures from this counterpart. Unknown coverage cannot authorize
    /// old terms. A current incoming offer supplies its own proof.
    pub(crate) fn current_disclosures<'a>(
        &'a self,
        state: &crate::simulation::SimulationState,
        requested: &[GiftSelection],
        budget: &ByteBudget,
    ) -> Result<Option<CurrentTradeEvidence<'a>>, ExecutionError> {
        use crate::experience::PersonalSourceKind;

        let mut remaining = requested
            .iter()
            .filter(|line| self.lot(&line.item_id).is_some())
            .count();
        let mut current = CurrentTradeEvidence {
            captured: self,
            newer: Vec::new(),
            _custody: None,
        };
        if remaining == 0 {
            return Ok(Some(current));
        }
        let Some(owner) = state.experience.actor(&self.actor) else {
            return Ok(None);
        };
        let collection = owner.collection(PersonalSourceKind::Awareness)?;
        let cut = self.awareness_cut;
        let coverage = collection.coverage();
        if coverage.next_ordinal < cut.next_ordinal {
            return Ok(None);
        }
        if coverage.next_ordinal == cut.next_ordinal {
            return Ok(Some(current));
        }

        #[derive(Deserialize)]
        #[serde(rename_all = "camelCase")]
        struct Account {
            event_data: Agreement,
        }
        #[derive(Deserialize)]
        struct Agreement {
            agreement: crate::text::JsText,
        }
        // Both current disclosure shapes carry the same oriented offered terms.
        // Other fields (including the offer lifecycle) remain with their owner.
        #[derive(Deserialize)]
        #[serde(rename_all = "camelCase")]
        struct Disclosure {
            family: String,
            offerer_id: String,
            recipient_id: String,
            offered: Vec<GiftLot>,
        }

        let mut next = coverage.next_ordinal;
        for (visited, record) in collection.recent_from(cut.next_ordinal).enumerate() {
            if visited >= cut.scan_limit || (!coverage.complete && record.position() + 1 != next) {
                return Ok(None);
            }
            next = record.position();
            let header = record.header();
            let expected_family = match header.event_type.as_deref() {
                Some("item-shown") => "item-presentation",
                Some("item-offered") => "item-offer",
                _ => continue,
            };
            if !header.personal_agreement
                || header.evidence_source_id.as_deref().is_some_and(|id| id != self.counterpart)
                || header.evidence_target_id.as_deref().is_some_and(|id| id != self.actor)
                || owner.privacy.revoked(&header.reference.id)
            {
                continue;
            }
            let _account = parsed_agreement(record.payload(), budget)?;
            let account: Account = serde_json::from_str(record.payload())
                .map_err(|_| ExecutionError::Invariant)?;
            let raw = account.event_data.agreement.as_unicode().ok_or(ExecutionError::Invariant)?;
            let _body = parsed_agreement(raw, budget)?;
            let disclosure: Disclosure = serde_json::from_str(raw).map_err(|_| ExecutionError::Invariant)?;
            if disclosure.family != expected_family
                || disclosure.offerer_id != self.counterpart
                || disclosure.recipient_id != self.actor
            {
                continue;
            }
            for mut lot in disclosure.offered {
                let Some(position) = requested.iter().position(|line| line.item_id == lot.item_id)
                else {
                    continue;
                };
                let Some(captured) = self.lot(&lot.item_id) else {
                    continue;
                };
                if current.newer.get(position).is_some_and(Option::is_some) {
                    continue;
                }
                if !lot.valid_shape() {
                    return Err(ExecutionError::Invariant);
                }
                if current.newer.is_empty() {
                    let bytes = requested.len().checked_mul(size_of::<Option<bool>>())
                        .ok_or(ExecutionError::Capacity)?;
                    current._custody = Some(budget.reserve(bytes)?);
                    current.newer.try_reserve_exact(requested.len())
                        .map_err(|_| ExecutionError::Capacity)?;
                    current.newer.resize_with(requested.len(), || None);
                }
                // Check the requested amount against the newer maximum. Every
                // other part of the reviewed lot must still match exactly.
                let covered = requested[position].matches_disclosure(&lot);
                lot.quantity = captured.quantity;
                current.newer[position] = Some(covered && &lot == captured);
                remaining -= 1;
            }
            // Every captured line now has its newest source. Older gaps
            // cannot supersede terms that were just verified.
            if remaining == 0 {
                break;
            }
        }
        if !coverage.complete && remaining != 0 && next != cut.next_ordinal {
            return Ok(None);
        }
        Ok(Some(current))
    }

    pub(crate) fn lot(&self, id: &str) -> Option<&GiftLot> {
        self.terms
            .iter()
            .find(|term| term.lot.item_id == id)
            .map(|term| &term.lot)
    }
}

/// Read-only admission for a proposal. The source's pending offers are the
/// same for a whole recipient page. No recipient's stock is consulted.
pub(crate) struct ProposalWindow<'a> {
    pending: &'a GiftState,
    owner: &'a str,
    previous: Option<&'a str>,
    at: f64,
    outgoing_full: bool,
}

impl<'a> ProposalWindow<'a> {
    pub(crate) fn new(
        state: &'a crate::simulation::SimulationState,
        owner: &'a str,
        previous: Option<&'a GiftOffer>,
        policy: &crate::install::SocialOfferReadPolicy,
    ) -> Self {
        let pending = &state.physical.gifts;
        let previous = previous.map(|offer| offer.id.as_str());
        let at = state.physical.header.sim_time;
        let outgoing = pending.for_actor(owner).filter(|offer| {
            !offer.lapsed && offer.expires_at > at && Some(offer.id.as_str()) != previous && offer.offerer_id == owner
        }).count();
        Self { pending, owner, previous, at, outgoing_full: outgoing as u64 >= policy.outgoing }
    }

    pub(crate) fn recipient_problem<'b>(
        &self,
        recipient: &str,
        policy: &'b crate::install::SocialOfferReadPolicy,
    ) -> Option<(&'static str, &'b crate::text::JsText)> {
        let current = |offer: &&GiftOffer| {
            !offer.lapsed && offer.expires_at > self.at && Some(offer.id.as_str()) != self.previous
        };
        if self.outgoing_full {
            return Some(("too-many-outgoing", &policy.messages.outgoing));
        }
        let incoming = self.pending.for_actor(recipient).filter(current)
            .filter(|offer| offer.recipient_id == recipient).count();
        if incoming as u64 >= policy.incoming {
            return Some(("too-many-incoming", &policy.messages.incoming));
        }
        if policy.one_pending_per_pair
            && self.pending.for_actor(self.owner).filter(current).any(|offer| offer.party(recipient))
        {
            return Some(("offer-pending", &policy.messages.pair));
        }
        None
    }
}

fn stock_tree_has(
    state: &crate::simulation::SimulationState,
    item: &crate::state::Entity,
    test: &mut impl FnMut(&crate::state::Entity) -> bool,
) -> bool {
    test(item)
        || (item.container.is_some()
            && state
                .inventory
                .children(&state.physical.entities, &item.id, false)
                .any(|child| stock_tree_has(state, child, test)))
}

/// A trade can transfer the whole bag without exposing its children, or
/// select an accessible lot inside a bag. Use the ordinary custody and work checks.
pub(crate) fn usable_lot<'a>(
    state: &'a crate::simulation::SimulationState,
    actor: &str,
    id: &str,
    quantity: u64,
) -> Result<
    (
        &'a crate::state::Entity,
        &'a crate::install::ItemDefinitionRead,
    ),
    (&'static str, &'a str),
> {
    use crate::worlds::base_handover::GIFT_COPY as copy;
    let entity = crate::install::owned_item_ancestry(&state.physical, actor, id, |_| {})
        .ok()
        .flatten()
        .ok_or(("item-unavailable", copy.own_possessions))?;
    let definition = showable_definition(state, entity)?;
    check_transferable_lot(state, actor, entity, definition, quantity)?;
    Ok((entity, definition))
}

/// Read the exact display definition after the caller proves accessible custody.
pub(crate) fn showable_definition<'a>(
    state: &'a crate::simulation::SimulationState,
    entity: &'a crate::state::Entity,
) -> Result<&'a crate::install::ItemDefinitionRead, (&'static str, &'a str)> {
    use crate::worlds::base_handover::GIFT_COPY as copy;
    let lot = entity
        .item
        .as_ref()
        .ok_or(("item-unavailable", copy.own_possessions))?;
    state
        .installed
        .retained
        .items
        .get(&lot.definition_pin.id)
        .filter(|definition| definition.pin == lot.definition_pin)
        .ok_or(("item-unavailable", copy.own_possessions))
}

/// Check ordinary transfer after the caller established accessible custody
/// and its current definition. Container checks may visit their descendants.
pub(crate) fn check_transferable_lot<'a>(
    state: &'a crate::simulation::SimulationState,
    actor: &str,
    entity: &crate::state::Entity,
    definition: &crate::install::ItemDefinitionRead,
    quantity: u64,
) -> Result<(), (&'static str, &'a str)> {
    use crate::worlds::base_handover::GIFT_COPY as copy;
    let lot = entity.item.as_ref().ok_or(("item-unavailable", copy.own_possessions))?;
    if !definition.portable || lot.assembly_claim.is_some() {
        return Err(("not-portable", copy.not_portable));
    }
    if quantity != lot.quantity && !crate::execution::partitionable_stock(entity, definition) {
        return Err(("whole-object", copy.whole_object));
    }
    if quantity == 0
        || quantity
            > lot
                .quantity
                .saturating_sub(state.physical.holds.quantity(&entity.id))
    {
        return Err(("quantity", copy.quantity));
    }
    let action = state
        .physical
        .entities
        .get(actor)
        .and_then(|entity| entity.actor.as_ref())
        .and_then(|body| body.action.as_ref());
    if (action.is_some() || !state.physical.holds.is_empty())
        && crate::execution::inventory_work_bound(state, action, entity, None, &mut || Ok(()))
            .unwrap_or(true)
    {
        return Err((
            "in-use",
            &state.installed.retained.item_handling_read.drop.needed,
        ));
    }
    if entity.container.is_some()
        && stock_tree_has(state, entity, &mut |item| {
            item.container
                .as_ref()
                .is_some_and(|bag| bag.access.is_some())
        })
    {
        return Err(("access-granted", copy.access_granted));
    }
    Ok(())
}

pub(crate) fn prepare_trade_lot<'a>(
    state: &'a crate::simulation::SimulationState,
    owner: &str,
    selection: &GiftSelection,
) -> Result<GiftLot, (&'static str, &'a str)> {
    prepare_selected_lot(state, owner, selection, false)
}

/// Showing a lot needs accessible custody and an exact visible portion. It
/// neither moves the lot nor clears any temporary use or container grant.
pub(crate) fn prepare_shown_lot<'a>(
    state: &'a crate::simulation::SimulationState,
    owner: &str,
    selection: &GiftSelection,
) -> Result<GiftLot, (&'static str, &'a str)> {
    prepare_selected_lot(state, owner, selection, true)
}

fn prepare_selected_lot<'a>(
    state: &'a crate::simulation::SimulationState,
    owner: &str,
    selection: &GiftSelection,
    show: bool,
) -> Result<GiftLot, (&'static str, &'a str)> {
    use crate::worlds::base_handover::GIFT_COPY as copy;
    let (entity, definition) = if show {
        let entity = crate::install::owned_item_ancestry(
            &state.physical, owner, &selection.item_id, |_| {},
        )
        .ok()
        .flatten()
        .ok_or(("item-unavailable", copy.own_possessions))?;
        let lot = entity.item.as_ref().ok_or(("item-unavailable", copy.own_possessions))?;
        let definition = showable_definition(state, entity)?;
        if selection.quantity == 0 || selection.quantity > lot.quantity {
            return Err(("quantity", copy.quantity));
        }
        if selection.quantity != lot.quantity
            && !crate::execution::partitionable_stock(entity, definition)
        {
            return Err(("whole-object", copy.whole_object));
        }
        (entity, definition)
    } else {
        usable_lot(state, owner, &selection.item_id, selection.quantity)?
    };
    let item = entity
        .item
        .as_ref()
        .ok_or(("item-unavailable", copy.own_possessions))?;
    let revision = placement_revision(entity).ok_or(("item-unavailable", copy.own_possessions))?;
    let contents_revision = contents_revision(entity);
    // Internal stock discovery supplies no pins. A reviewed selection checks
    // the complete placement and container stamp, including absent contents.
    if (selection.expected_revision.is_some()
        || selection.placement_revision.is_some()
        || selection.expected_contents_revision.is_some())
        && !selection.matches_revisions(item.revision, revision, contents_revision)
    {
        return Err(("stale", copy.review_item));
    }
    Ok(GiftLot {
        item_id: selection.item_id.clone(),
        definition_pin: item.definition_pin.clone(),
        quantity: selection.quantity,
        whole: !crate::execution::partitionable_stock(entity, definition),
        revision: item.revision,
        placement_revision: revision,
        capacity: definition.container_capacity(),
        contents_revision,
        subtree_revision: entity.container.as_ref().map(|bag| bag.subtree_revision),
    })
}

pub(crate) fn placement_revision(entity: &crate::state::Entity) -> Option<u64> {
    match entity.placement {
        Some(
            crate::state::Placement::Contained { revision, .. }
            | crate::state::Placement::Attached { revision, .. },
        ) => Some(revision),
        _ => None,
    }
}

pub(crate) fn contents_revision(entity: &crate::state::Entity) -> Option<u64> {
    entity.container.as_ref().map(|_| entity.inventory_revision.unwrap_or_default())
}

pub(crate) fn trade_lot_current(
    state: &crate::simulation::SimulationState,
    owner: &str,
    lot: &GiftLot,
    exact: bool,
) -> bool {
    usable_lot(state, owner, &lot.item_id, lot.quantity).is_ok_and(|(entity, definition)| {
        trade_lot_matches(entity, definition, lot, exact)
    })
}

fn trade_lot_matches(
    entity: &crate::state::Entity,
    definition: &crate::install::ItemDefinitionRead,
    lot: &GiftLot,
    exact: bool,
) -> bool {
    definition.pin == lot.definition_pin
        && definition.portable
        && entity.item.as_ref().is_some_and(|item| {
            item.assembly_claim.is_none() && item.quantity >= lot.quantity
                && (!exact || item.revision == lot.revision)
        })
        && (!exact || placement_revision(entity) == Some(lot.placement_revision))
        && definition.container_capacity() == lot.capacity
        && contents_revision(entity) == lot.contents_revision
        && entity.container.as_ref().map(|bag| bag.subtree_revision) == lot.subtree_revision
}

/// True stock and work availability. An admission check uses this after a
/// participant chooses to accept the personally reviewed revision.
pub(crate) fn trade_offer_current(
    state: &crate::simulation::SimulationState,
    offer: &GiftOffer,
) -> bool {
    !offer.lapsed && test_offer_lots(offer, |actor, lot, exact| {
        trade_lot_current(state, actor, lot, exact)
    })
}

fn test_offer_lots(
    offer: &GiftOffer,
    mut check: impl FnMut(&str, &GiftLot, bool) -> bool,
) -> bool {
    offer.offered.iter()
        .all(|lot| check(&offer.offerer_id, lot, !offer.requested.is_empty()))
        && offer.requested.iter().all(|lot| check(&offer.recipient_id, lot, true))
}

/// Ordinary consent can remain pending while a recipient temporarily lacks
/// support for an exposed load. Only acceptance needs that destination.
pub(crate) fn trade_offer_receivable(
    state: &crate::simulation::SimulationState,
    offer: &GiftOffer,
) -> bool {
    [
        (&offer.recipient_id, &offer.offered),
        (&offer.offerer_id, &offer.requested),
    ]
    .into_iter()
    .all(|(recipient, lots)| {
        lots.iter().all(|lot| {
            lot.capacity.is_none()
                || crate::execution::can_receive_trade_container(state, recipient, &lot.item_id)
        })
    })
}

/// A living actor can be addressed for Show without being able to exchange.
/// The installed observation rules decide whether they receive the disclosure.
pub(crate) fn handover_contact(entity: &crate::state::Entity) -> bool {
    entity.actively_participates()
        && entity.actor.as_ref().is_some_and(|actor| actor.alive)
}

/// Ongoing consent uses actor life and stock custody. A temporary action
/// restriction such as sleep prevents a new command without ending an offer.
pub(crate) fn trade_offer_still_held(
    state: &crate::simulation::SimulationState,
    offer: &GiftOffer,
) -> bool {
    let able = |id: &str, holder: bool| {
        state.physical.entities.get(id).is_some_and(|entity| {
            entity.actor.as_ref().is_some_and(|body| body.alive)
                && (!holder
                    || state
                        .installed
                        .retained
                        .item_handling_read
                        .can_handle(&entity.spatial.body.id))
        })
    };
    able(&offer.offerer_id, true)
        && able(&offer.recipient_id, !offer.requested.is_empty())
        && !offer.lapsed
        && test_offer_lots(offer, |actor, lot, exact| {
            crate::install::owned_item_ancestry(&state.physical, actor, &lot.item_id, |_| {})
                .ok()
                .flatten()
                .and_then(|entity| {
                    let item = entity.item.as_ref()?;
                    let definition = state.installed.retained.items.get(&item.definition_pin.id)?;
                    Some(trade_lot_matches(entity, definition, lot, exact)
                        && (item.quantity == lot.quantity
                            || crate::execution::partitionable_stock(entity, definition)))
                })
                .unwrap_or(false)
        })
}

pub(crate) fn gift_participant(
    state: &crate::simulation::SimulationState,
    entity: &crate::state::Entity,
) -> Result<bool, ExecutionError> {
    Ok(handover_contact(entity)
        && entity.actor.as_ref().is_some_and(|actor| !actor.incapacitated)
        && state
            .installed
            .retained
            .item_handling_read
            .can_handle(&entity.spatial.body.id)
        && !state
            .installed
            .capabilities
            .capability_blocked(Some(entity), "actions")?)
}

/// An optional estimate authored with an item definition. It is presentation
/// data. The consent owner never consults it when preparing or moving stock.
#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct TradeUnitValue {
    pub unit: String,
    pub amount: f64,
}

impl TradeUnitValue {
    pub fn valid(&self) -> bool {
        is_safe_record_id(&self.unit) && self.amount.is_finite()
            && (0.0..=MAX_SAFE_INTEGER as f64).contains(&self.amount)
    }
}

crate::host::retained_size::heap_record!(TradeUnitValue { unit });

/// Display text supplied by the installed offer family for choosing a recipient.
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct TradeRecipientCopy {
    pub recipient_location: &'static str,
    pub recipient_unavailable: &'static str,
    pub recipient_source_changed: &'static str,
    pub recipient_page_changed: &'static str,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GiftDescription {
    pub name: crate::text::JsText,
    pub description: crate::text::JsText,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub unit_value: Option<TradeUnitValue>,
}
#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GiftDescriptions {
    pub offered: Vec<GiftDescription>,
    pub requested: Vec<GiftDescription>,
}
/// Completion keeps the original offer lines beside the resulting object
/// identities in that same order, including new IDs from splits or merges.
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct GiftSettlementRef<'a> {
    pub(crate) operation: &'a str,
    pub(crate) items: &'a [String],
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GiftSettlement {
    operation: String,
    items: Vec<String>,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GiftDisclosure {
    pub family: String,
    #[serde(flatten)]
    pub offer: GiftOffer,
    pub descriptions: GiftDescriptions,
    pub status: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cause: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    settlement: Option<GiftSettlement>,
}

/// The presentation shares the item-disclosure storage query with offers.
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct GiftPresentation {
    pub(crate) id: String,
    pub(crate) offerer_id: String,
    pub(crate) recipient_id: String,
    pub(crate) offered: Vec<GiftLot>,
    pub(crate) created_at: f64,
}



struct ReceivedGift {
    disclosure: GiftDisclosure,
    original: Arc<crate::experience::PersonalSourceRecord>,
}

impl ReceivedGift {
    fn body_bytes(&self) -> Option<usize> {
        self.disclosure.body_bytes()?
            .checked_add(size_of::<Arc<crate::experience::PersonalSourceRecord>>())
    }
}

/// Replies and counters bind the exact agreement the actor received.
/// The provider selects an alias without either private source ID.
#[derive(Clone)]
pub(crate) struct GiftSource {
    pub offerer: String,
    recipient: String,
    pub id: String,
    pub revision: u64,
    reference: crate::experience::PersonalSourceRef,
}

crate::host::retained_size::heap_record!(GiftSource {
    offerer,
    recipient,
    id,
    reference
});

/// Handover selected from a held NPC catalogue always runs as one immediate
/// command. The provider can select the alias without supplying new terms.
#[derive(Clone)]
pub(crate) enum NpcHandover {
    Reply {
        source: GiftSource,
        operation: GiftOperation,
    },
    Offer {
        recipient: String,
        lot: GiftLot,
    },
    Show {
        recipient: String,
        lot: GiftLot,
    },
    Counter {
        terms: Arc<CounterTerms>,
        lot: GiftLot,
        evidence: Option<Arc<TradeEvidence>>,
    },
    Exchange {
        evidence: Arc<TradeEvidence>,
        lot: GiftLot,
    },
    Basket {
        evidence: Arc<TradeEvidence>,
        offered: Vec<GiftLot>,
        requested: Vec<GiftSelection>,
    },
}

impl NpcHandover {
    pub(crate) fn target(&self) -> &str {
        match self {
            Self::Reply { source, operation: GiftOperation::Withdraw } => &source.recipient,
            Self::Reply { source, .. } => &source.offerer,
            Self::Offer { recipient, .. } | Self::Show { recipient, .. } => recipient,
            Self::Counter { terms, .. } => &terms.counterpart,
            Self::Exchange { evidence, .. } | Self::Basket { evidence, .. } => evidence.counterpart(),
        }
    }

    pub(crate) fn is_basket(&self) -> bool {
        matches!(self, Self::Basket { .. })
    }

    pub(crate) fn requires_current_contact(&self) -> bool {
        !matches!(self, Self::Reply { operation, .. } if operation.ends())
    }

    pub(crate) fn source(&self) -> Option<&GiftSource> {
        match self {
            Self::Reply { source, .. } => Some(source),
            Self::Offer { .. } | Self::Show { .. } | Self::Exchange { .. } | Self::Basket { .. } => None,
            Self::Counter { terms, .. } => Some(&terms.source),
        }
    }

    pub(crate) fn trade_evidence(&self) -> Option<&Arc<TradeEvidence>> {
        match self {
            Self::Exchange { evidence, .. } | Self::Basket { evidence, .. } => Some(evidence),
            Self::Counter { evidence, .. } => evidence.as_ref(),
            _ => None,
        }
    }

    /// An already sent proposal echoes someone else's goods. Continuing its
    /// terms needs the independent source, unlike countering a received offer.
    pub(crate) fn unproven_counter(&self) -> Option<&CounterTerms> {
        match self {
            Self::Counter {
                terms,
                evidence: None,
                ..
            } if terms.counterpart != terms.source.offerer && !terms.requested.is_empty() => {
                Some(terms)
            }
            _ => None,
        }
    }

    pub(crate) fn offered_lots(&self) -> &[GiftLot] {
        match self {
            Self::Reply { .. } => &[],
            Self::Offer { lot, .. } | Self::Show { lot, .. } |
            Self::Counter { lot, .. } | Self::Exchange { lot, .. } => std::slice::from_ref(lot),
            Self::Basket { offered, .. } => offered,
        }
    }
}

impl HeapBytes for NpcHandover {
    fn heap_bytes(&self) -> Option<usize> {
        match self {
            Self::Reply { source, .. } => source.heap_bytes(),
            Self::Offer { recipient, lot } | Self::Show { recipient, lot } => {
                recipient.heap_bytes()?.checked_add(lot.heap_bytes()?)
            }
            // The shared prior terms carry their own reservation.
            Self::Counter { lot, .. } | Self::Exchange { lot, .. } => lot.heap_bytes(),
            Self::Basket { offered, requested, .. } => offered.heap_bytes()?.checked_add(
                requested.iter().try_fold(requested.capacity().checked_mul(size_of::<GiftSelection>())?, |bytes, lot|
                    bytes.checked_add(lot.item_id.capacity()))?,
            ),
        }
    }
}

/// An NPC can replace an incoming offer or add one own lot to already
/// disclosed terms. Both choices use the same ordinary Counter writer.
pub(crate) struct NpcOfferRevision<'a> {
    pub(crate) gift: &'a GiftDisclosure,
    pub(crate) reference: &'a crate::experience::PersonalSourceRef,
    pub(crate) counterpart: &'a str,
    pub(crate) offered: (&'a [GiftLot], &'a [GiftDescription]),
    pub(crate) requested: (&'a [GiftLot], &'a [GiftDescription]),
}

pub(crate) struct CounterTerms {
    pub(crate) source: GiftSource,
    pub(crate) counterpart: String,
    pub(crate) offered: Vec<GiftSelection>,
    pub(crate) requested: Vec<GiftSelection>,
    _custody: crate::host::ByteReservation,
}

impl CounterTerms {
    /// Fund one exact prior revision once for all current additions.
    pub(crate) fn prepare(
        revision: &NpcOfferRevision<'_>,
        budget: &ByteBudget,
    ) -> Result<Arc<Self>, ExecutionError> {
        let bytes = revision
            .offered
            .0
            .iter()
            .chain(revision.requested.0)
            .try_fold(
                size_of::<Self>() + 2 * size_of::<usize>() + revision.counterpart.len(),
                |bytes, lot| bytes.checked_add(size_of::<GiftSelection>() + lot.item_id.len()),
            )
            .ok_or(ExecutionError::Capacity)?;
        let mut custody = budget.reserve(bytes)?;
        let (source, source_custody) =
            GiftSource::prepare(revision.gift, revision.reference, budget)?;
        custody.merge(source_custody)?;
        Ok(Arc::new(Self {
            source,
            counterpart: revision.counterpart.to_owned(),
            offered: revision.offered.0.iter().map(GiftLot::selection).collect(),
            requested: revision
                .requested
                .0
                .iter()
                .map(GiftLot::selection)
                .collect(),
            _custody: custody,
        }))
    }
}

impl GiftSource {
    fn matches(&self, received: &ReceivedGifts) -> bool {
        received.pending.get(&self.id).is_some_and(|record| {
            record.disclosure.offer.revision == self.revision
                && record.original.header().reference == self.reference
        })
    }

    /// Recheck all disclosed received terms against one current personal
    /// read. Objective consent state cannot reveal an unobserved ending.
    pub(crate) fn choices_current<'a>(
        state: &crate::simulation::SimulationState,
        actor: &str,
        mut choices: impl Iterator<Item = &'a Self>,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        let Some(first) = choices.next() else { return Ok(true); };
        let received = ReceivedGifts::from_player(state, actor, budget)?;
        Ok(first.matches(&received) && choices.all(|choice| choice.matches(&received)))
    }

    /// Reuse the exact personal source fence after the provider wait. The
    /// consent writer itself rechecks the latest received and actual terms.
    pub(crate) fn source_current(
        &self,
        state: &crate::simulation::SimulationState,
        actor: &str,
    ) -> bool {
        let Some(person) = state.experience.actor(actor) else {
            return false;
        };
        state.experience
            .optional_collection(actor, self.reference.kind)
            .ok()
            .flatten()
            .and_then(|collection| collection.resident_record(&self.reference.id))
            .is_some_and(|record| {
                let original = record.header();
                original.reference == self.reference
                    && original.event_id.as_deref().is_some_and(|event| !person.privacy.revoked(event))
            })
    }
}

/// Personally acquired terms from one accepted cut. The caller may borrow
/// their snapshots until this selection's separately admitted custody ends.
pub(crate) struct ReceivedGifts {
    pending: IndexMap<String, ReceivedGift>,
    _custody: crate::host::ByteReservation,
}

impl ReceivedGifts {
    pub(crate) fn from_player(
        state: &crate::simulation::SimulationState,
        actor: &str,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        Self::at_time(state, actor, state.physical.header.sim_time, budget)
    }

    pub(crate) fn at_time(
        state: &crate::simulation::SimulationState,
        actor: &str,
        now: f64,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        use crate::{experience::PersonalSourceKind, text::JsText};
        #[derive(Deserialize)]
        #[serde(rename_all = "camelCase")]
        struct Body {
            event_data: Agreement,
        }
        #[derive(Deserialize)]
        struct Agreement {
            agreement: JsText,
        }
        let mut pending = IndexMap::new();
        let mut custody = budget.reserve(0)?;
        if let Some(collection) = state
            .experience
            .optional_collection(actor, PersonalSourceKind::Awareness)?
            && collection.may_have_current_agreements()?
        {
            let privacy = &state
                .experience
                .actor(actor)
                .ok_or(ExecutionError::Invariant)?
                .privacy;
            for record in collection.records() {
                let header = record.header();
                if !header.personal_agreement
                    || header
                        .event_id
                        .as_ref()
                        .is_none_or(|id| privacy.revoked(id))
                {
                    continue;
                }
                // The account's original received record is the authority.
                // The hot world event and pending consent map grant no reads.
                if header.event_type.as_deref() == Some("item-shown") {
                    continue;
                }
                let payload = parsed_agreement(record.payload(), budget)?;
                let Ok(body) = serde_json::from_str::<Body>(record.payload()) else {
                    return Err(ExecutionError::Invariant);
                };
                let raw = body
                    .event_data
                    .agreement
                    .as_unicode()
                    .ok_or(ExecutionError::Invariant)?;
                let bound = crate::experience::encoded_body_bound(raw)?;
                let mut retained = budget.reserve(bound)?;
                let gift: GiftDisclosure =
                    serde_json::from_str(raw).map_err(|_| ExecutionError::UnsupportedFamily)?;
                if gift.family != "item-offer"
                    || !gift.offer.party(actor)
                    || !gift.offer.valid_shape(header.at)
                    || gift.descriptions.offered.len() != gift.offer.offered.len()
                    || gift.descriptions.requested.len() != gift.offer.requested.len()
                    || gift.descriptions.offered.iter().chain(&gift.descriptions.requested)
                        .any(|description| description.unit_value.as_ref().is_some_and(|value| !value.valid()))
                    || gift.settlement.as_ref().is_some_and(|settled| {
                        gift.cause.as_deref() != Some("offer-accepted")
                            || !is_safe_record_id(&settled.operation)
                            || settled.items.len() != gift.offer.lots().count()
                            || settled.items.iter().any(|id| !is_safe_record_id(id))
                    })
                {
                    return Err(ExecutionError::UnsupportedFamily);
                }
                let state_matches = match gift.status.as_str() {
                    "pending" => {
                        if gift.cause.is_some() {
                            return Err(ExecutionError::Invariant);
                        }
                        gift.offer.expires_at > now
                    }
                    "ended" => false,
                    _ => return Err(ExecutionError::Invariant),
                };
                if pending.get(&gift.offer.id).is_some_and(|known: &ReceivedGift| {
                    known.disclosure.offer.revision > gift.offer.revision
                }) {
                    continue;
                }
                if state_matches {
                    let gift = ReceivedGift { disclosure: gift, original: Arc::clone(record) };
                    retained.resize(gift.body_bytes().ok_or(ExecutionError::Capacity)?)?;
                    let id = gift.disclosure.offer.id.clone();
                    custody.merge(retained)?;
                    if let Some(removed) = pending.insert(id, gift) {
                        let released = removed.body_bytes().ok_or(ExecutionError::Capacity)?;
                        drop(removed);
                        custody.resize(
                            custody
                                .bytes()
                                .checked_sub(released)
                                .ok_or(ExecutionError::Invariant)?,
                        )?;
                    }
                } else {
                    if let Some(removed) = pending.shift_remove(&gift.offer.id) {
                        let released = removed.body_bytes().ok_or(ExecutionError::Capacity)?;
                        drop(removed);
                        custody.resize(
                            custody
                                .bytes()
                                .checked_sub(released)
                                .ok_or(ExecutionError::Invariant)?,
                        )?;
                    }
                }
                drop(payload);
            }
        }
        Ok(Self {
            pending,
            _custody: custody,
        })
    }

    pub(crate) fn find(&self, id: &str, revision: u64) -> Option<&GiftDisclosure> {
        self.pending
            .get(id)
            .map(|record| &record.disclosure)
            .filter(|value| value.offer.revision == revision)
    }

    pub(crate) fn contains_revision(&self, id: &str, revision: u64) -> bool {
        self.find(id, revision).is_some()
    }

    pub(crate) fn with_party<'a>(
        &'a self,
        other: &'a str,
    ) -> impl Iterator<Item = &'a GiftDisclosure> {
        self.pending
            .values()
            .map(|record| &record.disclosure)
            .filter(move |gift| gift.offer.party(other))
    }

    /// Offer revisions use only the NPC's own exact still-open terms. A
    /// received offer permits replacement and preserving its prior own terms.
    /// An already-sent offer permits only adding to its own existing terms.
    pub(crate) fn npc_revisions<'a>(
        &'a self,
        actor: &'a str,
    ) -> impl Iterator<Item = NpcOfferRevision<'a>> {
        self.pending.values().flat_map(move |record| {
            let gift = &record.disclosure;
            let row = &gift.offer;
            let received = row.recipient_id == actor;
            let reference = &record.original.header().reference;
            let own = (&row.offered[..], &gift.descriptions.offered[..]);
            let other = (&row.requested[..], &gift.descriptions.requested[..]);
            let (counterpart, offered, requested) = if received {
                (row.offerer_id.as_str(), other, own)
            } else {
                (row.recipient_id.as_str(), own, other)
            };
            let replace =
                (received && requested.0.len() < trade_lot_limit()).then(|| NpcOfferRevision {
                    gift,
                    reference,
                    counterpart,
                    offered: (&[], &[]),
                    requested,
                });
            let extend = (row.party(actor)
                && !offered.0.is_empty()
                && offered.0.len() + requested.0.len() < trade_lot_limit())
            .then(|| NpcOfferRevision {
                gift,
                reference,
                counterpart,
                offered,
                requested,
            });
            [replace, extend].into_iter().flatten()
        })
    }

    /// The ordinary NPC menu offers endings only for acquired terms.
    pub(crate) fn npc_known(
        &self,
    ) -> impl Iterator<Item = (&GiftDisclosure, &crate::experience::PersonalSourceRef)> {
        self.pending.values().map(|record| {
            (&record.disclosure, &record.original.header().reference)
        })
    }

}

#[derive(Serialize, PartialEq)]
#[serde(rename_all = "camelCase")]
pub struct PlayerTradeOffer {
    id: String,
    revision: u64,
    incoming: bool,
    expires_at: f64,
    give: Vec<crate::text::JsText>,
    receive: Vec<crate::text::JsText>,
    command: PlayerTradeEnding,
}

#[derive(Serialize, PartialEq)]
#[serde(rename_all = "camelCase")]
struct PlayerTradeEnding {
    #[serde(rename = "type")]
    kind: &'static str,
    handover_operation: GiftOperation,
    offer_id: String,
    expected_offer_revision: u64,
}

pub struct CapturedTradeOffers {
    pub offers: Vec<PlayerTradeOffer>,
    references: Vec<crate::experience::PersonalSourceRef>,
    privacy_revision: u64,
    _storage: crate::host::ByteReservation,
}

impl CapturedTradeOffers {
    pub(crate) fn permitted(
        &self,
        state: &crate::simulation::SimulationState,
        actor: &str,
        generation: &str,
    ) -> bool {
        self.offers.is_empty() || (self.offers.iter()
            .all(|offer| offer.expires_at > state.physical.header.sim_time)
            && state.experience.personal_references_current(
                generation, actor, self.privacy_revision, self.references.iter(),
            ))
    }
}

impl ReceivedGifts {
    pub(crate) fn capture_player_offers(
        &self,
        state: &crate::simulation::SimulationState,
        actor: &str,
        budget: &ByteBudget,
    ) -> Result<Option<Arc<CapturedTradeOffers>>, ExecutionError> {
        let anonymous = || state.physical.gifts.issued_to_actor(actor, state.physical.header.sim_time)
            .filter(|issued| !self.contains_revision(&issued.id, issued.revision));
        if self.pending.is_empty() && anonymous().next().is_none() {
            return Ok(None);
        }
        let privacy_revision = state.experience.actor(actor).map_or(0, |actor| actor.privacy.revision());
        let bytes = self.pending.values().try_fold(size_of::<CapturedTradeOffers>(), |bytes, record| {
            let gift = &record.disclosure;
            bytes.checked_add(size_of::<PlayerTradeOffer>())?
                .checked_add(size_of::<crate::experience::PersonalSourceRef>())?
                .checked_add(record.original.header().reference.heap_bytes()?)?
                .checked_add(gift.offer.id.len().checked_mul(2)?)?
                .checked_add(gift.descriptions.offered.iter().chain(&gift.descriptions.requested)
                    .try_fold(0usize, |bytes, term| {
                        bytes.checked_add(4 * 32 + size_of::<crate::text::JsText>())?
                            .checked_add(term.name.storage_bytes())
                    })?)
        }).ok_or(ExecutionError::Capacity)?;
        let (bytes, count) = anonymous().try_fold((bytes, self.pending.len()), |(bytes, count), row| {
            Some((bytes.checked_add(size_of::<PlayerTradeOffer>())?
                .checked_add(2 * row.id.len())?, count.checked_add(1)?))
        }).ok_or(ExecutionError::Capacity)?;
        let storage = budget.reserve(bytes)?;
        let mut offers = Vec::with_capacity(count);
        let mut references = Vec::with_capacity(self.pending.len());
        let lines = |lots: &[GiftLot], descriptions: &[GiftDescription]| {
            lots.iter().zip(descriptions).map(|(lot, description)| {
                let mut display = crate::text::JsText::from(lot.quantity.to_string());
                display.push_str(" ");
                display.push_text(&description.name);
                display
            }).collect()
        };
        for record in self.pending.values() {
            let gift = &record.disclosure;
            let offer = &gift.offer;
            let incoming = actor == offer.recipient_id;
            let offered = lines(&offer.offered, &gift.descriptions.offered);
            let requested = lines(&offer.requested, &gift.descriptions.requested);
            let (give, receive) = if incoming { (requested, offered) } else { (offered, requested) };
            offers.push(PlayerTradeOffer {
                id: offer.id.clone(),
                revision: offer.revision,
                incoming,
                expires_at: offer.expires_at,
                give,
                receive,
                command: PlayerTradeEnding {
                    kind: "handover",
                    handover_operation: if incoming { GiftOperation::Decline } else { GiftOperation::Withdraw },
                    offer_id: offer.id.clone(),
                    expected_offer_revision: offer.revision,
                },
            });
            references.push(record.original.header().reference.clone());
        }
        for issued in anonymous() {
            offers.push(PlayerTradeOffer {
                id: issued.id.clone(),
                revision: issued.revision,
                incoming: false,
                expires_at: issued.expires_at,
                give: Vec::new(),
                receive: Vec::new(),
                command: PlayerTradeEnding {
                    kind: "handover",
                    handover_operation: GiftOperation::Withdraw,
                    offer_id: issued.id.clone(),
                    expected_offer_revision: issued.revision,
                },
            });
        }
        Ok(Some(Arc::new(CapturedTradeOffers {
            offers, references, privacy_revision, _storage: storage,
        })))
    }
}

impl GiftSource {
    /// Hold the exact received source without copying descriptions or stock.
    pub(crate) fn prepare(
        gift: &GiftDisclosure,
        reference: &crate::experience::PersonalSourceRef,
        budget: &ByteBudget,
    ) -> Result<(Self, crate::host::ByteReservation), ExecutionError> {
        let bytes = reference
            .heap_bytes()
            .and_then(|n| n.checked_add(gift.offer.id.len()))
            .and_then(|n| n.checked_add(gift.offer.offerer_id.len()))
            .and_then(|n| n.checked_add(gift.offer.recipient_id.len()))
            .ok_or(ExecutionError::Capacity)?;
        let custody = budget.reserve(bytes)?;
        Ok((
            Self {
                offerer: gift.offer.offerer_id.clone(),
                recipient: gift.offer.recipient_id.clone(),
                id: gift.offer.id.clone(),
                revision: gift.offer.revision,
                reference: reference.clone(),
            },
            custody,
        ))
    }
}

fn parsed_agreement(
    payload: &str,
    budget: &ByteBudget,
) -> Result<crate::host::ByteReservation, ExecutionError> {
    Ok(budget.reserve(crate::experience::encoded_body_bound(payload)?)?)
}

impl GiftDisclosure {
    fn body_bytes(&self) -> Option<usize> {
        let gift = &self.offer;
        let rows = gift
            .offered
            .capacity()
            .checked_add(gift.requested.capacity())?;
        let descriptions = self
            .descriptions
            .offered
            .capacity()
            .checked_add(self.descriptions.requested.capacity())?;
        let base = std::mem::size_of::<Self>()
            .checked_add(self.family.capacity())?
            .checked_add(self.status.capacity())?
            .checked_add(self.cause.heap_bytes()?)?
            .checked_add(self.settlement.as_ref().map_or(Some(0), |settlement| {
                settlement.operation.heap_bytes()?.checked_add(settlement.items.heap_bytes()?)
            })?)?
            .checked_add(gift.id.capacity().checked_mul(2)?)?
            .checked_add(gift.offerer_id.capacity())?
            .checked_add(gift.recipient_id.capacity())?
            .checked_add(rows.checked_mul(std::mem::size_of::<GiftLot>())?)?
            .checked_add(descriptions.checked_mul(std::mem::size_of::<GiftDescription>())?)?;
        let lot_bytes = gift.lots().try_fold(base, |bytes, lot| {
            bytes
                .checked_add(lot.item_id.capacity())?
                .checked_add(lot.definition_pin.id.capacity())?
                .checked_add(lot.definition_pin.digest.capacity())
        })?;
        self.descriptions
            .offered
            .iter()
            .chain(&self.descriptions.requested)
            .try_fold(lot_bytes, |bytes, description| {
                bytes
                    .checked_add(description.name.heap_bytes()?)?
                    .checked_add(description.description.heap_bytes()?)?
                    .checked_add(description.unit_value.heap_bytes()?)
            })
    }
}

#[derive(Clone, PartialEq, Serialize)]
pub struct GiftHead {
    pub id: String,
    pub revision: u64,
}

/// A gift reader borrows only its own eligible stock and the other party's
/// explicitly received terms inside the same accepted publication lease.
pub struct GiftRead<'a> {
    pub counterpart: crate::capture::PlayerObservedBody<'a>,
    pub owned: &'a [GiftReadLot<'a>],
    pub reviewed_owned: &'a [GiftReadLot<'a>],
    pub offers: &'a [GiftReadOffer<'a>],
    pub labels: &'a serde_json::value::RawValue,
    pub(crate) copy: &'a crate::worlds::base_handover::GiftCopy,
}

impl GiftRead<'_> {
    pub fn reply_label(&self, operation: GiftOperation) -> Option<&str> {
        match operation {
            GiftOperation::Accept => Some(self.copy.accept),
            GiftOperation::Decline => Some(self.copy.decline),
            GiftOperation::Withdraw => Some(self.copy.withdraw),
            _ => None,
        }
    }
}

pub struct GiftReadOffer<'a> {
    pub disclosed: &'a GiftDisclosure,
    pub can_accept: bool,
}

#[derive(Clone, Copy)]
pub struct GiftReadLot<'a> {
    pub item: crate::install::OwnedItem<'a>,
    pub description: Option<&'a crate::text::JsText>,
    pub transfer_quantity: u64,
    pub whole: bool,
    pub contents_revision: Option<u64>,
}
