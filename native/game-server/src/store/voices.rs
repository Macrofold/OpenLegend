//! Account grants, audition reviews and speech spending outlive a gameplay
//! rewind. This store never receives dialogue, per-listener IDs or samples.

use super::{CommitError, Store, StoreError, StoreResult, ordinal, sql_ordinal};
use crate::authority::{RequestScope, assert_saved_grant, now_ms};
use openlegend_simulation::encoding::json_record;
use serde::Serialize;
use tokio_postgres::{Client, Transaction};

mod funding;
mod operator;
pub(crate) use funding::{VoiceBudget, VoicePurchase};
pub(crate) use operator::VoiceOperation;

#[derive(Clone, Copy, Debug, Default, Serialize)]
pub(crate) struct VoiceConsent {
    pub(crate) revision: u64,
    pub(crate) send: bool,
    pub(crate) listen: bool,
}

/// A possible handoff counts as dispatched. Only attributable, final evidence
/// sets both amounts. Outcome is a host classification, never provider text.
#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct VoiceReceipt {
    pub(crate) dispatched: bool,
    pub(crate) final_charge: Option<u64>,
    pub(crate) final_units: Option<u64>,
    pub(crate) provider_id: Option<String>,
    pub(crate) outcome: &'static str,
}

/// Accept the same opaque request IDs from the provider and the operator.
pub(crate) fn valid_provider_id(id: &str) -> bool {
    (1..=128).contains(&id.len())
        && id
            .bytes()
            .all(|c| c.is_ascii_alphanumeric() || b"_-".contains(&c))
}

impl Store {
    /// At local startup only, bind the owner's choice to the sole local
    /// identity and these exact terms. Never replace a saved preference.
    pub(crate) async fn enable_local_npc_voices(
        &self,
        account: &str,
        terms: &str,
    ) -> Result<bool, CommitError> {
        use crate::authority::{LOCAL_ISSUER, LOCAL_SUBJECT};
        let account = account.to_owned();
        let terms = terms.to_owned();
        self.operational(move |tx| {
            Box::pin(async move {
                let owner = tx
                    .query_opt(
                        "SELECT 1 FROM auth_accounts WHERE id=$1 AND issuer=$2 AND subject=$3
                 AND NOT EXISTS (SELECT 1 FROM auth_accounts WHERE id<>$1)",
                        &[&account, &LOCAL_ISSUER, &LOCAL_SUBJECT],
                    )
                    .await?;
                if owner.is_none() {
                    return Ok(false);
                }
                tx.execute(
                    "INSERT INTO voice_consents(account_id,revision,terms,allow_send,allow_listen)
                 VALUES ($1,1,$2,false,true) ON CONFLICT (account_id) DO NOTHING",
                    &[&account, &terms],
                )
                .await?;
                Ok(true)
            })
        })
        .await
    }

    /// Read just this account. A terms change requires both choices again
    /// but retains the revision so a stale form cannot silently replace them.
    pub(crate) async fn voice_consent(
        &self,
        account: &str,
        terms: &str,
    ) -> StoreResult<VoiceConsent> {
        let _custody = self
            .budget
            .reserve(2048 + 4 * (account.len() + terms.len()))
            .map_err(|_| StoreError::Capacity)?;
        let account = account.to_owned();
        let terms = terms.to_owned();
        self.read_operational(move |tx| {
            Box::pin(async move {
                let Some(row) = tx
                    .query_opt(
                        "SELECT revision,terms=$2 AND allow_send,terms=$2 AND allow_listen
                 FROM voice_consents WHERE account_id=$1",
                        &[&account, &terms],
                    )
                    .await?
                else {
                    return Ok(VoiceConsent::default());
                };
                Ok(VoiceConsent {
                    revision: ordinal(row.try_get(0)?)?,
                    send: row.try_get(1)?,
                    listen: row.try_get(2)?,
                })
            })
        })
        .await
    }

    pub(crate) async fn set_voice_consent(
        &self,
        scope: &RequestScope,
        terms: &str,
        choice: VoiceConsent,
    ) -> Result<Option<VoiceConsent>, CommitError> {
        let _custody = self
            .budget
            .reserve(4096 + 4 * (scope.account_id.len() + scope.session_id.len() + terms.len()))
            .map_err(|_| CommitError::RolledBack(StoreError::Capacity))?;
        let account = scope.account_id.clone();
        let session = scope.session_id.clone();
        let revision = sql_ordinal(scope.session_revision).map_err(CommitError::RolledBack)?;
        let terms = terms.to_owned();
        self.operational(move |tx| Box::pin(async move {
            let expected = sql_ordinal(choice.revision)?;
            let saved = tx.query_opt(
                "INSERT INTO voice_consents(account_id,revision,terms,allow_send,allow_listen)
                 SELECT $1,$2::bigint+1,$3,$4,$5
                 FROM auth_sessions WHERE id=$6 AND account_id=$1 AND revision=$7 AND expires_at>$8
                 AND ($2=0 OR EXISTS (SELECT 1 FROM voice_consents WHERE account_id=$1 AND revision=$2))
                 ON CONFLICT(account_id) DO UPDATE SET revision=excluded.revision,
                   terms=excluded.terms,allow_send=excluded.allow_send,allow_listen=excluded.allow_listen
                 WHERE voice_consents.revision=$2 RETURNING revision",
                &[&account, &expected, &terms, &choice.send, &choice.listen, &session, &revision, &now_ms()],
            ).await?;
            saved.map(|row| Ok(VoiceConsent {
                revision: ordinal(row.try_get(0)?)?,
                ..choice
            })).transpose()
        })).await
    }

    /// Recheck the take after waiting for the writer and saved grant.
    /// Once admitted, report the commit even if the preview then closes.
    pub(crate) async fn record_voice_review(
        &self,
        scope: RequestScope,
        id: String,
        approved: bool,
        notes: String,
        current: impl FnOnce() -> bool + Send + 'static,
    ) -> Result<bool, CommitError> {
        let _custody = self
            .budget
            .reserve(8192 + 4 * (scope.account_id.len() + scope.session_id.len() + notes.len()))
            .map_err(|_| CommitError::RolledBack(StoreError::Capacity))?;
        self.operational(move |tx| Box::pin(async move {
            assert_saved_grant(tx, &scope, "create").await?;
            if !current() {
                return Ok(false);
            }
            Ok(tx.execute(
                "INSERT INTO voice_reviews(account_id,attempt_id,approved,notes,reviewed_at)
                 SELECT $1,attempt_id,$3,$4,$5 FROM speech_attempt_links WHERE attempt_id=$2 AND audition
                 ON CONFLICT(account_id,attempt_id) DO UPDATE SET approved=excluded.approved,
                   notes=excluded.notes,reviewed_at=excluded.reviewed_at",
                &[&scope.account_id, &id, &approved, &notes, &now_ms()],
            ).await? == 1)
        })).await
    }

    /// Only the caller that durably changes this flag may hand off audio work.
    pub(crate) async fn voice_dispatch_intent(
        &self,
        purchase_id: &str,
    ) -> Result<bool, CommitError> {
        let id = purchase_id.to_owned();
        self.operational(move |tx| Box::pin(async move {
            Ok(tx.execute(
                "UPDATE speech_attempt_links l SET dispatch_intent=true FROM attempts a
                 WHERE a.id=l.attempt_id AND a.id=$1 AND a.status='reserved' AND NOT l.dispatch_intent
                   AND NOT EXISTS (SELECT 1 FROM speech_attempt_links bad
                     WHERE bad.allocation=l.allocation AND bad.rate=l.rate AND bad.overrun)",
                &[&id],
            ).await? == 1)
        })).await
    }

    /// Keep this owner even after cancellation. A later authoritative charge
    /// replaces a hold on the same attempt without authorizing another send.
    pub(crate) async fn settle_voice(
        &self,
        purchase_id: &str,
        receipt: VoiceReceipt,
    ) -> Result<(), CommitError> {
        let id = purchase_id.to_owned();
        self.operational(move |tx| Box::pin(async move { settle(tx, &id, receipt).await }))
            .await
    }
}

async fn settle(tx: &Transaction<'_>, id: &str, mut receipt: VoiceReceipt) -> StoreResult<()> {
    let row = tx
        .query_opt(
            "SELECT a.status,a.reserved,a.spent,l.reserved_units,l.spent_units,l.dispatch_intent,
           a.receipt::json->>'providerId'
         FROM attempts a JOIN speech_attempt_links l ON l.attempt_id=a.id
         WHERE a.id=$1 AND a.provider='elevenlabs' FOR UPDATE",
            &[&id],
        )
        .await?
        .ok_or(StoreError::InvalidRecord)?;
    let status: &str = row.try_get(0)?;
    let provider: Option<String> = row.try_get(6)?;
    if provider.is_some() && receipt.provider_id != provider {
        return Err(StoreError::InvalidRecord);
    }
    if status == "settled" {
        return Ok(());
    }
    if receipt.dispatched && !row.try_get::<_, bool>(5)? {
        return Err(StoreError::InvalidRecord);
    }
    if !receipt.dispatched {
        if status != "reserved"
            || receipt.provider_id.is_some()
            || receipt.final_charge.unwrap_or_default() != 0
            || receipt.final_units.unwrap_or_default() != 0
        {
            return Err(StoreError::InvalidRecord);
        }
        receipt.final_charge = Some(0);
        receipt.final_units = Some(0);
    }
    let complete = receipt.final_charge.is_some() && receipt.final_units.is_some();
    let obligation = |value: Option<u64>, reserve, prior| -> StoreResult<(i64, bool)> {
        let amount = sql_ordinal(value.unwrap_or_default())?;
        let upper: i64 = row.try_get(reserve)?;
        let held: i64 = row.try_get(prior)?;
        Ok((
            if complete {
                amount
            } else {
                upper.max(held).max(amount)
            },
            amount > upper,
        ))
    };
    let (money, excess_cost) = obligation(receipt.final_charge, 1usize, 2usize)?;
    let (units, excess_units) = obligation(receipt.final_units, 3usize, 4usize)?;
    let body = json_record(&receipt).map_err(|_| StoreError::InvalidRecord)?;
    let next = if complete { "settled" } else { "uncertain" };
    // Reconciliation establishes the bill without rewriting what happened
    // during synthesis (e.g. an interrupted or refused connection).
    tx.execute(
        "WITH charged AS (
           UPDATE attempts SET status=$2,spent=$3,
             receipt=CASE WHEN status='uncertain' THEN
               (receipt::jsonb || ($4::text::jsonb - 'outcome'))::text ELSE $4 END
           WHERE id=$1 RETURNING id
         )
         UPDATE speech_attempt_links l SET spent_units=$5,overrun=overrun OR $6
         FROM charged WHERE charged.id=l.attempt_id",
        &[
            &id,
            &next,
            &money,
            &body,
            &units,
            &(excess_cost || excess_units),
        ],
    )
    .await?;
    Ok(())
}

// Only an empty-target operational installation can import old external
// state. Do not revive previously withdrawn grants or assume funds remain.
pub(super) async fn after_restore(tx: &Transaction<'_>) -> StoreResult<()> {
    if tx.query_opt(
        "SELECT 1 FROM attempts a WHERE a.provider='elevenlabs'
           AND NOT EXISTS (SELECT 1 FROM speech_attempt_links l WHERE l.attempt_id=a.id)
         UNION ALL
         SELECT 1 FROM speech_attempt_links l JOIN attempts a ON a.id=l.attempt_id
         WHERE a.provider<>'elevenlabs' OR a.status NOT IN ('reserved','settled','uncertain')
            OR (a.status='reserved') IS DISTINCT FROM (a.receipt IS NULL)
            OR (a.status='uncertain' AND (NOT l.dispatch_intent OR a.spent<a.reserved OR l.spent_units<l.reserved_units))
            OR (NOT l.overrun AND (a.spent>a.reserved OR l.spent_units>l.reserved_units))
         LIMIT 1", &[],
    ).await?.is_some() {
        return Err(StoreError::InvalidRecord);
    }
    tx.execute(
        "UPDATE voice_consents SET allow_send=false,allow_listen=false,revision=revision+1
         WHERE allow_send OR allow_listen",
        &[],
    )
    .await?;
    require_balance_check(tx).await
}

async fn require_balance_check(tx: &Transaction<'_>) -> StoreResult<()> {
    tx.execute(
        "INSERT INTO meta(key,value) VALUES('voice:reconcile',$1)
         ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        &[&now_ms().to_string()],
    )
    .await?;
    Ok(())
}

/// Before opening admission, the sole database writer resolves orphaned
/// reservations in indexed batches. No synthesis is resumed after startup.
pub(super) async fn recover(client: &mut Client) -> StoreResult<()> {
    loop {
        let tx = client.transaction().await?;
        let pending = tx
            .query(
                "SELECT a.id,l.dispatch_intent FROM attempts a
             LEFT JOIN speech_attempt_links l ON l.attempt_id=a.id
             WHERE a.provider='elevenlabs' AND a.status='reserved' ORDER BY a.id LIMIT 64",
                &[],
            )
            .await?;
        let mut ambiguous = false;
        for row in &pending {
            let dispatched: bool = row.try_get(1)?;
            ambiguous |= dispatched;
            settle(
                &tx,
                row.try_get(0)?,
                VoiceReceipt {
                    dispatched,
                    final_charge: None,
                    final_units: None,
                    provider_id: None,
                    outcome: if dispatched { "interrupted" } else { "unsent" },
                },
            )
            .await?;
        }
        if ambiguous {
            require_balance_check(&tx).await?;
        }
        tx.commit().await?;
        if pending.len() < 64 {
            return Ok(());
        }
    }
}
