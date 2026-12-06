//! Scoped pages and exact lot references from the existing item-offer evidence.
//! This owner never looks up the other party's live possessions.

use super::MemoryBrowseCut;
use crate::store::{Store, StoreError, StoreResult, durable_head, ordinal, read::admitted_query, sql_ordinal};
use openlegend_simulation::{
    experience::{PersonalSourceKind, PersonalSourceRef},
    handover::{GiftLot, NpcTradeLot, ReceivedTradeTerm, TradeAwarenessCut, TradeEvidence},
    host::{ByteBudget, ByteReservation},
    text::JsText,
    values::is_safe_record_id,
};
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::{collections::BTreeSet, mem::size_of, sync::Arc};
use tokio_postgres::{Row, Transaction, types::ToSql};

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct TradeDisclosureStatements {
    first: String,
    earlier: String,
    exact: String,
    npc: String,
    pub page_rows: usize,
    scan_rows: usize,
    maximum_references: usize,
}

impl TradeDisclosureStatements {
    pub(crate) fn retained_bytes(&self) -> Option<usize> {
        self.first
            .capacity()
            .checked_add(self.earlier.capacity())?
            .checked_add(self.exact.capacity())?
            .checked_add(self.npc.capacity())
    }

    pub(crate) fn valid(&self) -> bool {
        !self.first.is_empty()
            && !self.earlier.is_empty()
            && !self.exact.is_empty()
            && !self.npc.is_empty()
            && self.page_rows > 0
            && self.page_rows <= self.scan_rows
            && i64::try_from(self.scan_rows.checked_add(1).unwrap_or(0)).is_ok_and(|n| n > 0)
            && self.maximum_references > 0
    }
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct TradeDisclosurePosition {
    pub position: u64,
    pub ordinal: u32,
}

pub(crate) struct RememberedTradeLot {
    pub source: PersonalSourceRef,
    pub lot: GiftLot,
    pub name: JsText,
    pub description: JsText,
    pub unit_value: Option<openlegend_simulation::handover::TradeUnitValue>,
}

pub(crate) struct TradeDisclosureEntry {
    pub position: TradeDisclosurePosition,
    /// Older disclosures still advance the scan cursor without offering old terms.
    pub lot: Option<RememberedTradeLot>,
}

pub(crate) struct TradeDisclosurePage {
    pub entries: Vec<TradeDisclosureEntry>,
    pub more: bool,
    _custody: ByteReservation,
}

pub(crate) struct TradeDisclosureReferences {
    pub awareness: TradeAwarenessCut,
    pub terms: Vec<ReceivedTradeTerm>,
    pub custody: ByteReservation,
}

pub(crate) struct NpcTradeProspect {
    pub person: String,
    pub compact: bool,
    pub exact_items: Vec<String>,
}

#[derive(Default)]
pub(crate) struct NpcTradeDisclosures {
    pub suggestions: Vec<NpcTradeLot>,
    pub exact: Vec<Arc<TradeEvidence>>,
}

fn trade_selectors(
    budget: &ByteBudget,
    actor: &str,
    person: &str,
    items: &[String],
) -> StoreResult<(serde_json::Value, ByteReservation)> {
    let input_bytes = items
        .iter()
        .try_fold(0usize, |bytes, id| {
            (id.len() + person.len() + actor.len())
                .checked_mul(12)
                .and_then(|size| size.checked_add(4096))
                .and_then(|size| bytes.checked_add(size))
        })
        .ok_or(StoreError::Capacity)?;
    let input = budget
        .reserve(input_bytes)
        .map_err(|_| StoreError::Capacity)?;
    let requests: serde_json::Value = items
        .iter()
        .map(|item| {
            json!({
                "item_id":item,
                "keys":[actor,person,item],
                "source":{"offererId":person,"recipientId":actor,"offered":[{"itemId":item}]}
            })
        })
        .collect::<Vec<_>>()
        .into();
    Ok((requests, input))
}

async fn require_cut(tx: &Transaction<'_>, cut: &MemoryBrowseCut) -> StoreResult<()> {
    let head = durable_head(tx).await?.ok_or(StoreError::StaleCut)?;
    if head.world_id != cut.world
        || head.generation != cut.generation
        || head.revision != cut.revision
    {
        return Err(StoreError::StaleCut);
    }
    Ok(())
}

/// Confirm the same durable world cut and capture the actor's awareness tail
/// in one read. Settlement only needs accounts appended beyond this ordinal.
async fn require_trade_terms_cut(
    tx: &Transaction<'_>,
    cut: &MemoryBrowseCut,
    scan_limit: usize,
) -> StoreResult<TradeAwarenessCut> {
    let revision = sql_ordinal(cut.revision)?;
    let row = tx
        .query_opt(
            "SELECT COALESCE((SELECT a.position + 1 FROM mind_awareness a
                 WHERE a.world_id = w.world_id AND a.actor_id = $4
                 ORDER BY a.position DESC LIMIT 1), 0)
             FROM world_head w
             WHERE w.id = 1 AND w.world_id = $1 AND w.generation = $2 AND w.revision = $3",
            &[&cut.world, &cut.generation, &revision, &cut.actor],
        )
        .await?
        .ok_or(StoreError::StaleCut)?;
    Ok(TradeAwarenessCut {
        next_ordinal: ordinal(row.try_get(0)?)?,
        scan_limit,
    })
}

fn decode_term(
    row: &Row,
    display_bytes: usize,
    custody: &mut ByteReservation,
) -> StoreResult<ReceivedTradeTerm> {
    let id: &str = row.try_get("source_id")?;
    let revision: &str = row.try_get("account_revision")?;
    let item_id: &str = row.try_get("item_id")?;
    let lot: &str = row.try_get("lot")?;
    if !is_safe_record_id(id) || !is_safe_record_id(item_id) {
        return Err(StoreError::InvalidRecord);
    }
    let text_bytes = custody
        .bytes()
        .checked_add(display_bytes)
        .and_then(|bytes| bytes.checked_add(id.len()))
        .and_then(|bytes| bytes.checked_add(revision.len()))
        .ok_or(StoreError::Capacity)?;
    // A current lot pin contains three owned strings and scalar fields. Fund
    // its data and escaped-string decode workspace before reading its body.
    let requested = lot
        .len()
        .checked_mul(4)
        .and_then(|bytes| bytes.checked_add(text_bytes))
        .ok_or(StoreError::Capacity)?;
    custody
        .resize(requested)
        .map_err(|_| StoreError::Capacity)?;
    let lot: GiftLot = serde_json::from_str(lot).map_err(|_| StoreError::InvalidRecord)?;
    let source = PersonalSourceRef {
        kind: PersonalSourceKind::Awareness,
        id: id.to_owned(),
        revision: revision.to_owned(),
    };
    if !source.validate() || lot.item_id != item_id || !lot.valid_shape() {
        return Err(StoreError::InvalidRecord);
    }
    let retained = text_bytes
        .checked_add(lot.item_id.capacity())
        .and_then(|bytes| bytes.checked_add(lot.definition_pin.id.capacity()))
        .and_then(|bytes| bytes.checked_add(lot.definition_pin.digest.capacity()))
        .ok_or(StoreError::Capacity)?;
    if retained > requested {
        return Err(StoreError::Capacity);
    }
    custody.resize(retained).map_err(|_| StoreError::Capacity)?;
    Ok(ReceivedTradeTerm { source, lot })
}

fn decode_lot(row: &Row, custody: &mut ByteReservation) -> StoreResult<RememberedTradeLot> {
    let name: &str = row.try_get("name")?;
    let description: &str = row.try_get("description")?;
    let value: Option<&str> = row.try_get("unit_value")?;
    if !row.try_get::<_, f64>("disclosed_at")?.is_finite() {
        return Err(StoreError::InvalidRecord);
    }
    let display_bytes = name
        .len()
        .checked_add(description.len())
        .and_then(|bytes| bytes.checked_add(value.map_or(0, str::len)))
        .ok_or(StoreError::Capacity)?;
    let ReceivedTradeTerm { source, lot } = decode_term(row, display_bytes, custody)?;
    Ok(RememberedTradeLot {
        source,
        lot,
        name: name.into(),
        description: description.into(),
        unit_value: value.map(|encoded| {
            let parsed: openlegend_simulation::handover::TradeUnitValue =
                serde_json::from_str(encoded).map_err(|_| StoreError::InvalidRecord)?;
            parsed.valid().then_some(parsed).ok_or(StoreError::InvalidRecord)
        }).transpose()?,
    })
}

fn reserve_rows<T>(budget: &ByteBudget, rows: usize) -> StoreResult<ByteReservation> {
    budget
        .reserve(
            rows.checked_mul(size_of::<T>())
                .ok_or(StoreError::Capacity)?,
        )
        .map_err(|_| StoreError::Capacity)
}

impl Store {
    /// Use the current cut only. Query preparation and independently funded
    /// result bodies never hold the world turn or the ordinary receipt reader.
    pub(crate) async fn browse_trade_disclosures(
        self: &Arc<Self>,
        cut: Arc<MemoryBrowseCut>,
        person: String,
        before: Option<TradeDisclosurePosition>,
    ) -> StoreResult<TradeDisclosurePage> {
        if !is_safe_record_id(&person) || person == cut.actor {
            return Err(StoreError::InvalidRecord);
        }
        let owner = Arc::clone(self);
        self.read_isolated(move |tx| {
            Box::pin(async move {
                require_cut(tx, &cut).await?;
                let sql = &owner.schema.recall.trade_disclosures;
                let _input = owner
                    .budget
                    .reserve(8192)
                    .map_err(|_| StoreError::Capacity)?;
                let parties =
                    json!({"offererId":person,"recipientId":cut.actor});
                let keys = json!([cut.actor, person]);
                let limit = i64::try_from(sql.scan_rows + 1).map_err(|_| StoreError::Capacity)?;
                let mut args: Vec<&(dyn ToSql + Sync)> = Vec::with_capacity(12);
                args.extend([
                    &parties as &(dyn ToSql + Sync),
                    &keys,
                    &cut.world,
                    &cut.actor,
                    &cut.generation,
                ]);
                let position;
                let ordinal_before;
                let query = if let Some(before) = before {
                    position = crate::store::sql_ordinal(before.position)?;
                    // WITH ORDINALITY is bigint in PostgreSQL. The output is cast to int.
                    ordinal_before = i64::from(before.ordinal);
                    if ordinal_before == 0 {
                        return Err(StoreError::InvalidRecord);
                    }
                    args.push(&position);
                    args.push(&ordinal_before);
                    &sql.earlier
                } else {
                    &sql.first
                };
                args.extend([
                    &limit as &(dyn ToSql + Sync),
                    &cut.world,
                    &cut.actor,
                    &cut.generation,
                ]);
                let (_transfer, rows) = admitted_query(tx, query, &args, &owner.budget).await?;
                let count = rows.len().min(sql.scan_rows);
                let mut custody = reserve_rows::<TradeDisclosureEntry>(&owner.budget, count)?;
                let mut entries = Vec::with_capacity(count);
                let more = rows.len() > count;
                for row in rows.iter().take(count) {
                    let lot_ordinal = u32::try_from(row.try_get::<_, i32>("ordinal")?)
                        .map_err(|_| StoreError::InvalidRecord)?;
                    if lot_ordinal == 0 {
                        return Err(StoreError::InvalidRecord);
                    }
                    let position = TradeDisclosurePosition {
                        position: ordinal(row.try_get("position")?)?,
                        ordinal: lot_ordinal,
                    };
                    let lot = if row.try_get("latest")? {
                        Some(decode_lot(row, &mut custody)?)
                    } else {
                        None
                    };
                    entries.push(TradeDisclosureEntry { position, lot });
                }
                Ok(TradeDisclosurePage {
                    entries,
                    more,
                    _custody: custody,
                })
            })
        })
        .await
    }

    /// Read compact suggestions and exact sources for pending revisions in
    /// one query per selected peer. Exact-only prospects skip the page scan.
    pub(crate) async fn npc_trade_disclosures(
        self: &Arc<Self>,
        cut: Arc<MemoryBrowseCut>,
        people: Vec<NpcTradeProspect>,
        compact_limit: usize,
        proposal_limit: usize,
    ) -> StoreResult<NpcTradeDisclosures> {
        let owner = Arc::clone(self);
        self.read_isolated(move |tx| {
            Box::pin(async move {
                let sql = &owner.schema.recall.trade_disclosures;
                let awareness = require_trade_terms_cut(tx, &cut, sql.scan_rows).await?;
                let limit = i64::try_from(sql.scan_rows).map_err(|_| StoreError::Capacity)?;
                let maximum_exact = sql
                    .maximum_references
                    .checked_mul(proposal_limit)
                    .ok_or(StoreError::Capacity)?;
                let mut result = NpcTradeDisclosures::default();
                for NpcTradeProspect {
                    person,
                    compact,
                    exact_items,
                } in people
                {
                    if !is_safe_record_id(&person)
                        || person == cut.actor
                        || exact_items.len() > maximum_exact
                        || exact_items.iter().any(|id| !is_safe_record_id(id))
                    {
                        return Err(StoreError::InvalidRecord);
                    }
                    let _input = owner.budget.reserve(8192).map_err(|_| StoreError::Capacity)?;
                    let parties = json!({"offererId":person,"recipientId":cut.actor});
                    let keys = json!([cut.actor, person]);
                    let (requests, _exact_input) =
                        trade_selectors(&owner.budget, &cut.actor, &person, &exact_items)?;
                    let suggestion_count = if compact { compact_limit } else { 0 };
                    let selected =
                        i64::try_from(suggestion_count).map_err(|_| StoreError::Capacity)?;
                    let params: [&(dyn ToSql + Sync); 14] = [
                        &parties,
                        &keys,
                        &cut.world,
                        &cut.actor,
                        &cut.generation,
                        &limit,
                        &cut.world,
                        &cut.actor,
                        &cut.generation,
                        &selected,
                        &requests,
                        &cut.world,
                        &cut.actor,
                        &cut.generation,
                    ];
                    let (_transfer, rows) =
                        admitted_query(tx, &sql.npc, &params, &owner.budget).await?;
                    if rows.len() > suggestion_count + exact_items.len() {
                        return Err(StoreError::InvalidRecord);
                    }
                    let mut suggestions = 0;
                    for row in &rows {
                        let mut proof_storage = reserve_rows::<ReceivedTradeTerm>(&owner.budget, 1)?;
                        let term = decode_term(row, 0, &mut proof_storage)?;
                        let requested = exact_items.contains(&term.lot.item_id);
                        let suggested: bool = row.try_get("suggested")?;
                        if !requested && !suggested {
                            return Err(StoreError::InvalidRecord);
                        }
                        let evidence = Arc::new(
                            TradeEvidence::admit(
                                &cut.world,
                                &cut.actor,
                                &person,
                                &cut.generation,
                                cut.privacy_revision,
                                awareness,
                                vec![term],
                                proof_storage,
                            )
                            .map_err(|_| StoreError::Capacity)?,
                        );
                        if requested {
                            result
                                .exact
                                .try_reserve_exact(1)
                                .map_err(|_| StoreError::Capacity)?;
                            result.exact.push(Arc::clone(&evidence));
                        }
                        if !suggested {
                            continue;
                        }
                        suggestions += 1;
                        if suggestions > suggestion_count {
                            return Err(StoreError::InvalidRecord);
                        }
                        let name: &str = row.try_get("name")?;
                        let description: &str = row.try_get("description")?;
                        if !row.try_get::<_, f64>("disclosed_at")?.is_finite() {
                            return Err(StoreError::InvalidRecord);
                        }
                        let bytes = (name.len() + description.len()).checked_mul(2)
                            .and_then(|bytes| bytes.checked_add(size_of::<NpcTradeLot>()))
                            .ok_or(StoreError::Capacity)?;
                        let custody = owner
                            .budget
                            .reserve(bytes)
                            .map_err(|_| StoreError::Capacity)?;
                        result
                            .suggestions
                            .try_reserve_exact(1)
                            .map_err(|_| StoreError::Capacity)?;
                        result.suggestions.push(NpcTradeLot {
                            evidence, name: name.into(), description: description.into(), custody,
                        });
                    }
                }
                Ok(result)
            })
        }).await
    }

    /// Look up the submitted lots exactly. A rendered page is not a proof of
    /// whether a particular lot has a currently eligible received source.
    pub(crate) async fn exact_trade_disclosures(
        self: &Arc<Self>,
        cut: Arc<MemoryBrowseCut>,
        person: String,
        items: Vec<String>,
    ) -> StoreResult<TradeDisclosureReferences> {
        let sql = &self.schema.recall.trade_disclosures;
        let maximum = sql.maximum_references;
        let scan_limit = sql.scan_rows;
        if items.len() > maximum
            || !is_safe_record_id(&person)
            || person == cut.actor
            || items.iter().any(|id| !is_safe_record_id(id))
        {
            return Err(StoreError::InvalidRecord);
        }
        if items.is_empty() {
            return Ok(TradeDisclosureReferences {
                awareness: TradeAwarenessCut { next_ordinal: 0, scan_limit },
                terms: Vec::new(),
                custody: reserve_rows::<ReceivedTradeTerm>(&self.budget, 0)?,
            });
        }
        let owner = Arc::clone(self);
        self.read_isolated(move |tx| {
            Box::pin(async move {
                let awareness = require_trade_terms_cut(tx, &cut, scan_limit).await?;
                // Each candidate carries both parties and its exact offered lot.
                let unique = items.iter().collect::<BTreeSet<_>>();
                if unique.len() != items.len() {
                    return Err(StoreError::InvalidRecord);
                }
                let (requests, _input) =
                    trade_selectors(&owner.budget, &cut.actor, &person, &items)?;
                let (_transfer, rows) = admitted_query(
                    tx,
                    &owner.schema.recall.trade_disclosures.exact,
                    &[&requests, &cut.world, &cut.actor, &cut.generation],
                    &owner.budget,
                )
                .await?;
                if rows.len() > items.len() {
                    return Err(StoreError::InvalidRecord);
                }
                let mut custody = reserve_rows::<ReceivedTradeTerm>(&owner.budget, rows.len())?;
                let mut terms: Vec<ReceivedTradeTerm> = Vec::with_capacity(rows.len());
                for row in &rows {
                    let term = decode_term(row, 0, &mut custody)?;
                    if !unique.contains(&term.lot.item_id)
                        || terms.iter().any(|prior| prior.lot.item_id == term.lot.item_id)
                    {
                        return Err(StoreError::InvalidRecord);
                    }
                    terms.push(term);
                }
                Ok(TradeDisclosureReferences { awareness, terms, custody })
            })
        }).await
    }
}
