//! Stopped-server operator requests. Account exports contain only the requested
//! choices and creator notes. Spending reports carry neither accounts nor text.

use super::{CommitError, Store, StoreError, VoiceReceipt, settle, valid_provider_id};
use crate::store::admitted_query;
use serde::Deserialize;
use serde_json::{Value, json};

#[derive(Deserialize)]
#[serde(
    tag = "action",
    rename_all = "camelCase",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub(crate) enum VoiceOperation {
    List {
        allocation: String,
        period: String,
        after: Option<String>,
    },
    Reconcile {
        purchase_id: String,
        provider_id: String,
        charge: u64,
        units: u64,
    },
    Export {
        account: String,
        after: Option<String>,
    },
    Erase {
        account: String,
    },
}

impl VoiceOperation {
    pub(crate) async fn run(self, store: &Store) -> Result<Value, CommitError> {
        match self {
            Self::Reconcile {
                purchase_id,
                provider_id,
                charge,
                units,
            } => {
                store.operational(move |tx| Box::pin(async move {
                    // Retain both holds if two provider responses claimed the
                    // same ID. Only the exclusive writer may assign evidence.
                    if !valid_provider_id(&provider_id) || tx.query_opt(
                        "SELECT 1 FROM attempts WHERE id=$1 AND status='uncertain' AND provider='elevenlabs'
                         AND NOT EXISTS (SELECT 1 FROM attempts WHERE provider='elevenlabs'
                           AND id<>$1 AND receipt::json->>'providerId'=$2)",
                        &[&purchase_id, &provider_id],
                    ).await?.is_none() {
                        return Err(StoreError::InvalidRecord);
                    }
                    settle(tx, &purchase_id, VoiceReceipt {
                        dispatched: true,
                        final_charge: Some(charge),
                        final_units: Some(units),
                        provider_id: Some(provider_id),
                        outcome: "reconciled",
                    }).await?;
                    Ok(json!({"settled": true}))
                })).await
            }
            Self::Erase { account } => {
                // Expenditure records deliberately carry no account identifier.
                store
                    .operational(move |tx| {
                        Box::pin(async move {
                            let grants = tx
                                .execute(
                                    "DELETE FROM voice_consents WHERE account_id=$1",
                                    &[&account],
                                )
                                .await?;
                            // Erasure must not look like first use and turn the
                            // owner's automatic listening back on at startup.
                            tx.execute(
                                "INSERT INTO voice_consents(account_id,revision,terms,allow_send,allow_listen)
                                 SELECT id,1,'',false,false FROM auth_accounts
                                 WHERE id=$1 AND issuer=$2 AND subject=$3",
                                &[&account, &crate::authority::LOCAL_ISSUER, &crate::authority::LOCAL_SUBJECT],
                            ).await?;
                            let notes = tx
                                .execute(
                                    "DELETE FROM voice_reviews WHERE account_id=$1",
                                    &[&account],
                                )
                                .await?;
                            Ok(json!({"consentsRemoved": grants, "reviewsRemoved": notes}))
                        })
                    })
                    .await
            }
            Self::List {
                allocation,
                period,
                after,
            } => {
                let budget = store.budget.clone();
                store.read_operational(move |tx| Box::pin(async move {
                    let (_wire, rows) = admitted_query(
                        tx,
                        "SELECT json_build_object(
                           'purchaseId',a.id,'model',l.model,'binding',l.binding,'audition',l.audition,
                           'rate',l.rate,'createdAt',a.created_at,'status',a.status,
                           'maximum',a.reserved,'upperUnits',l.reserved_units,
                           'spent',a.spent,'spentUnits',l.spent_units,'overrun',l.overrun,
                           'dispatchIntent',l.dispatch_intent,'receipt',a.receipt::json)
                         FROM speech_attempt_links l JOIN attempts a ON a.id=l.attempt_id
                         WHERE l.allocation=$1 AND l.period=$2 AND l.attempt_id>$3
                         ORDER BY l.attempt_id LIMIT 65",
                        &[&allocation, &period, &after.unwrap_or_default()], &budget,
                    ).await?;
                    let check = tx.query_opt("SELECT value::bigint FROM meta WHERE key='voice:reconcile'", &[])
                        .await?.map(|r| r.try_get::<_,i64>(0)).transpose()?;
                    let mut report = page(rows)?;
                    report["verifyBalanceAfterMs"] = json!(check);
                    Ok(report)
                })).await.map_err(CommitError::RolledBack)
            }
            Self::Export { account, after } => {
                let budget = store.budget.clone();
                store.read_operational(move |tx| Box::pin(async move {
                    let (_wire, rows) = admitted_query(
                        tx,
                        "SELECT json_build_object(
                           'purchaseId',r.attempt_id,'binding',l.binding,'model',l.model,
                           'approved',r.approved,'notes',r.notes,'reviewedAt',r.reviewed_at)
                         FROM voice_reviews r JOIN speech_attempt_links l USING(attempt_id)
                         WHERE r.account_id=$1 AND r.attempt_id>$2 ORDER BY r.attempt_id LIMIT 65",
                        &[&account, &after.unwrap_or_default()], &budget,
                    ).await?;
                    let mut export = page(rows)?;
                    let grants = tx.query_opt(
                        "SELECT json_build_object('revision',revision,'terms',terms,'send',allow_send,'listen',allow_listen)
                         FROM voice_consents WHERE account_id=$1",
                        &[&account],
                    ).await?;
                    export["consent"] = grants.map(|r| r.try_get(0)).transpose()?.unwrap_or(Value::Null);
                    Ok(export)
                })).await.map_err(CommitError::RolledBack)
            }
        }
    }
}

fn page(rows: Vec<tokio_postgres::Row>) -> Result<Value, StoreError> {
    let more = rows.len() > 64;
    let records = rows
        .into_iter()
        .take(64)
        .map(|r| r.try_get::<_, Value>(0))
        .collect::<Result<Vec<_>, _>>()?;
    let after = more.then(|| records[63]["purchaseId"].clone());
    Ok(json!({"records": records, "after": after}))
}
