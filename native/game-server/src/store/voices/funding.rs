//! One ceiling per verified service allocation and billing period. A local
//! launch also draws on the existing model ledger. Neither resets on a rewind.

use super::super::{CommitError, Store, StoreError, StoreResult, ordinal, sql_ordinal};
use crate::authority::now_ms;
use std::collections::HashSet;
use tokio_postgres::Transaction;

#[derive(Clone, Debug)]
pub(crate) struct VoiceBudget {
    pub(crate) allocation: String,
    pub(crate) period: String,
    pub(crate) rate: String,
    pub(crate) ceiling: u64,
    pub(crate) units: u64,
    pub(crate) rows: u32,
    pub(crate) launch_ceiling: u64,
    pub(crate) reply_margin: u64,
    pub(crate) verified_at_ms: i64,
}

#[derive(Clone, Debug)]
pub(crate) struct VoicePurchase {
    pub(crate) id: String,
    pub(crate) model: String,
    pub(crate) binding: String,
    pub(crate) audition: bool,
    pub(crate) maximum: u64,
    pub(crate) units: u64,
}

// Cap indexed candidates *before* joining attempts. One sentinel catches a
// stale row allowance. No path is allowed to spend against a partial sum.
async fn available(
    tx: &Transaction<'_>,
    budget: &VoiceBudget,
    session: Option<&str>,
    count: u32,
) -> StoreResult<(u64, u64)> {
    if count > budget.rows || budget.verified_at_ms <= 0 || budget.verified_at_ms > now_ms() {
        return Ok((0, 0));
    }
    let limit = i64::from(budget.rows) + 1;
    let totals = tx.query_one(
        "WITH period_rows AS MATERIALIZED (
           SELECT attempt_id,spent_units,reserved_units FROM speech_attempt_links
           WHERE allocation=$1 AND period=$2 ORDER BY attempt_id LIMIT $3
         ), session_rows AS MATERIALIZED (
           SELECT attempt_id FROM attempt_budgets WHERE budget_id=$4 ORDER BY attempt_id LIMIT $3
         )
         SELECT count(*),
           coalesce(sum(CASE WHEN a.status='reserved' THEN a.reserved ELSE a.spent END),0)::bigint,
           coalesce(sum(CASE WHEN a.status='reserved' THEN l.reserved_units ELSE l.spent_units END),0)::bigint,
           (SELECT count(*) FROM session_rows),
           (SELECT coalesce(sum(a.spent + CASE WHEN a.status='reserved' THEN a.reserved ELSE 0 END),0)::bigint
            FROM session_rows r JOIN attempts a ON a.id=r.attempt_id),
           EXISTS (SELECT 1 FROM speech_attempt_links WHERE allocation=$1 AND rate=$5 AND overrun),
           coalesce((SELECT value FROM meta WHERE key='voice:reconcile')::bigint,0) >= $6
         FROM period_rows l JOIN attempts a ON a.id=l.attempt_id",
        &[&budget.allocation, &budget.period, &limit, &session, &budget.rate, &budget.verified_at_ms],
    ).await?;
    let headroom = i64::from(budget.rows - count);
    if totals.try_get::<_, i64>(0)? > headroom
        || totals.try_get::<_, i64>(3)? > headroom
        || totals.try_get::<_, bool>(5)?
        || totals.try_get::<_, bool>(6)?
    {
        return Ok((0, 0));
    }
    let mut money = budget.ceiling.saturating_sub(ordinal(totals.try_get(1)?)?);
    let units = budget.units.saturating_sub(ordinal(totals.try_get(2)?)?);
    if session.is_some() {
        let local = budget
            .launch_ceiling
            .saturating_sub(ordinal(totals.try_get(4)?)?)
            .saturating_sub(budget.reply_margin);
        money = money.min(local);
    }
    Ok((money, units))
}

impl Store {
    /// Quotes only. Recompute both ceilings under the writer on confirmation.
    pub(crate) async fn remaining_voice_budget(
        &self,
        budget: &VoiceBudget,
        count: u32,
    ) -> StoreResult<(u64, u64)> {
        let budget = budget.clone();
        let session = self.local_allowance.get().cloned();
        self.read_operational(move |tx| {
            Box::pin(async move { available(tx, &budget, session.as_deref(), count).await })
        })
        .await
    }

    /// Reserve a complete scene or live part once, off the game turn. A busy
    /// writer, exhausted budget or repeated part returns false for local speech.
    pub(crate) async fn reserve_voices(
        &self,
        budget: &VoiceBudget,
        parts: Vec<VoicePurchase>,
    ) -> Result<bool, CommitError> {
        let Ok(mut writer) = self.writer.try_lock() else {
            return Ok(false);
        };
        let session = self.local_allowance.get().cloned();
        let budget = budget.clone();
        self.operational_locked(&mut writer, move |tx| Box::pin(async move {
            let count = u32::try_from(parts.len()).map_err(|_| StoreError::Capacity)?;
            let mut ids = HashSet::with_capacity(parts.len());
            let mut money = 0u64;
            let mut units = 0u64;
            for part in &parts {
                if part.maximum == 0 || part.units == 0 || !ids.insert(part.id.as_str()) {
                    return Ok(false);
                }
                money = money.checked_add(part.maximum).ok_or(StoreError::Capacity)?;
                units = units.checked_add(part.units).ok_or(StoreError::Capacity)?;
            }
            if parts.is_empty() {
                return Ok(false);
            }
            sql_ordinal(money)?;
            sql_ordinal(units)?;
            let (left, remaining_units) = available(tx, &budget, session.as_deref(), count).await?;
            if money > left || units > remaining_units {
                return Ok(false);
            }

            // All columns follow the same part order. The parent attempt IDs
            // also key the approved purchases. A collision rejects the scene.
            let ids: Vec<_> = parts.iter().map(|p| p.id.as_str()).collect();
            let prices: Vec<_> = parts.iter().map(|p| p.maximum as i64).collect();
            let upper: Vec<_> = parts.iter().map(|p| p.units as i64).collect();
            let models: Vec<_> = parts.iter().map(|p| p.model.as_str()).collect();
            let bindings: Vec<_> = parts.iter().map(|p| p.binding.as_str()).collect();
            let previews: Vec<_> = parts.iter().map(|p| p.audition).collect();
            let written = tx.execute(
                "WITH parts AS (
                   SELECT * FROM unnest($1::text[],$2::bigint[],$3::bigint[],$4::text[],$5::text[],$6::bool[])
                     AS p(id,price,units,model,binding,audition)
                 ), reserved AS (
                   INSERT INTO attempts(id,provider,status,reserved,created_at)
                   SELECT id,'elevenlabs','reserved',price,$7 FROM parts
                   WHERE NOT EXISTS (SELECT 1 FROM attempts WHERE id=ANY($1))
                   RETURNING id
                 ), local_run AS (
                   INSERT INTO attempt_budgets(attempt_id,budget_id)
                   SELECT id,$8 FROM reserved WHERE $8::text IS NOT NULL
                 )
                 INSERT INTO speech_attempt_links(attempt_id,allocation,period,rate,audition,binding,model,reserved_units)
                 SELECT id,$9,$10,$11,audition,binding,model,units FROM parts JOIN reserved USING(id)",
                &[&ids,&prices,&upper,&models,&bindings,&previews,&now_ms(),&session.as_deref(),
                    &budget.allocation,&budget.period,&budget.rate],
            ).await?;
            if written != 0 && written != u64::from(count) {
                return Err(StoreError::InvalidRecord);
            }
            Ok(written != 0)
        })).await
    }
}
