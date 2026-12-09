//! Operational decision evidence. The world writer and checkpoint restore
//! never own an authored turn. Pending bytes reserve space for a funded reply.
use crate::store::{CommitError, Store, StoreError, StoreResult, admitted_query};
use openlegend_simulation::{
    encoding::{json_record_len, json_tree_allocation_bound},
    host::ByteReservation,
};
use serde_json::{Value, json};

const LAB_BYTES: i64 = 2 * 1024 * 1024 * 1024;
const RUN_BYTES: i64 = 64 * 1024 * 1024;
const TERMINAL_BYTES: i64 = 64 * 1024;
const SCHEMA: &str = "
CREATE TABLE IF NOT EXISTS cognition_lab.authored_bytes (
    singleton boolean PRIMARY KEY CHECK (singleton),
    bytes bigint NOT NULL CHECK (bytes >= 0)
);
INSERT INTO cognition_lab.authored_bytes VALUES (true,0) ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS cognition_lab.authored_runs (
    owner text NOT NULL, id text NOT NULL, definition jsonb NOT NULL,
    state text NOT NULL DEFAULT 'open', bytes bigint NOT NULL CHECK (bytes >= 0),
    opened_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(owner,id)
);
CREATE TABLE IF NOT EXISTS cognition_lab.authored_turns (
    owner text NOT NULL, run text NOT NULL, id text NOT NULL,
    sequence bigint GENERATED ALWAYS AS IDENTITY, packet jsonb NOT NULL,
    state text NOT NULL DEFAULT 'active', result jsonb,
    PRIMARY KEY(owner,run,id),
    FOREIGN KEY(owner,run) REFERENCES cognition_lab.authored_runs ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS authored_turns_order ON cognition_lab.authored_turns(owner,run,sequence);
CREATE UNIQUE INDEX IF NOT EXISTS authored_active_turn ON cognition_lab.authored_turns(owner,run)
    WHERE state='active';
CREATE TABLE IF NOT EXISTS cognition_lab.authored_stages (
    owner text NOT NULL, run text NOT NULL, turn text NOT NULL, attempt text PRIMARY KEY,
    sequence bigint GENERATED ALWAYS AS IDENTITY, details jsonb NOT NULL, prepared text NOT NULL,
    raw bytea, terminal jsonb, reserved bigint NOT NULL CHECK(reserved >= 0),
    FOREIGN KEY(owner,run,turn) REFERENCES cognition_lab.authored_turns ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS authored_stages_order ON cognition_lab.authored_stages(owner,run,turn,sequence);
";

pub(crate) async fn initialize(store: &Store) -> Result<(), CommitError> {
    store
        .operational(|tx| {
            Box::pin(async move {
                tx.batch_execute(SCHEMA).await?;
                // No other Lab process can write while this store is opening. Do not
                // replay interrupted attempts; their financial rows settle separately.
                tx.batch_execute(
                    "
            UPDATE cognition_lab.authored_turns SET state='interrupted',
                result='{\"status\":\"interrupted\",\"reason\":\"host-restarted\"}'
                WHERE state='active';
            UPDATE cognition_lab.authored_runs SET state='finalized' WHERE state='closing';
            UPDATE cognition_lab.authored_runs r SET bytes=r.bytes-pending.bytes
              FROM (SELECT owner,run,sum(reserved)::bigint AS bytes
                    FROM cognition_lab.authored_stages WHERE terminal IS NULL GROUP BY owner,run) pending
              WHERE (r.owner,r.id)=(pending.owner,pending.run);
            UPDATE cognition_lab.authored_bytes SET bytes=bytes-(
              SELECT coalesce(sum(reserved),0)::bigint FROM cognition_lab.authored_stages WHERE terminal IS NULL
            ) WHERE singleton;
            UPDATE cognition_lab.authored_stages SET reserved=0 WHERE terminal IS NULL;
        ",
                )
                .await?;
                Ok(())
            })
        })
        .await
}

#[derive(Clone, PartialEq, Eq, Hash)]
pub(crate) struct RunKey {
    pub owner: String,
    pub id: String,
}

fn logical_bytes(value: &Value) -> StoreResult<i64> {
    let size = json_record_len(value).map_err(|_| StoreError::InvalidRecord)?;
    i64::try_from(size).map_err(|_| StoreError::Capacity)
}

async fn charge(tx: &tokio_postgres::Transaction<'_>, bytes: i64) -> StoreResult<()> {
    if tx
        .execute(
            "UPDATE cognition_lab.authored_bytes SET bytes=bytes+$1
          WHERE singleton AND bytes+$1 BETWEEN 0 AND $2",
            &[&bytes, &LAB_BYTES],
        )
        .await?
        != 1
    {
        return Err(StoreError::Capacity);
    }
    Ok(())
}

async fn charge_run(
    tx: &tokio_postgres::Transaction<'_>,
    key: &RunKey,
    bytes: i64,
) -> StoreResult<()> {
    if tx
        .execute(
            "UPDATE cognition_lab.authored_runs SET bytes=bytes+$3
          WHERE owner=$1 AND id=$2 AND bytes+$3 BETWEEN 0 AND $4",
            &[&key.owner, &key.id, &bytes, &RUN_BYTES],
        )
        .await?
        != 1
    {
        return Err(StoreError::Capacity);
    }
    charge(tx, bytes).await
}

pub(crate) async fn register(
    store: &Store,
    key: RunKey,
    definition: Value,
) -> Result<bool, CommitError> {
    let bytes = logical_bytes(&definition).map_err(CommitError::RolledBack)? + TERMINAL_BYTES;
    store
        .operational(move |tx| {
            Box::pin(async move {
                let inserted = tx
                    .execute(
                        "INSERT INTO cognition_lab.authored_runs(owner,id,definition,bytes)
              VALUES($1,$2,$3,$4) ON CONFLICT DO NOTHING",
                        &[&key.owner, &key.id, &definition, &bytes],
                    )
                    .await?;
                if inserted == 1 {
                    charge(tx, bytes).await?;
                    return Ok(true);
                }
                let same=tx.query_one(
            "SELECT definition=$3 FROM cognition_lab.authored_runs WHERE owner=$1 AND id=$2",
            &[&key.owner,&key.id,&definition],
        ).await?.try_get::<_,bool>(0)?;
                if same {
                    Ok(false)
                } else {
                    Err(StoreError::InvalidRecord)
                }
            })
        })
        .await
}

pub(crate) enum Claim {
    Missing,
    Started {
        remaining: std::time::Duration,
        definition: Value,
    },
    Existing(String),
}

pub(crate) async fn claim_turn(
    store: &Store,
    key: RunKey,
    declaration_digest: String,
    turn: String,
    predecessor: Option<String>,
    packet: Value,
) -> Result<Claim, CommitError> {
    let bytes = logical_bytes(&packet).map_err(CommitError::RolledBack)? + TERMINAL_BYTES;
    store.operational(move |tx| Box::pin(async move {
        let Some(run) = tx.query_opt(
            "SELECT state, greatest(0, (definition#>>'{limits,wallSeconds}')::double precision
                 - extract(epoch FROM clock_timestamp()-opened_at)::double precision),
                 definition->>'declarationDigest', definition
             FROM cognition_lab.authored_runs WHERE owner=$1 AND id=$2 FOR UPDATE",
            &[&key.owner,&key.id],
        ).await? else { return Ok(Claim::Missing) };
        if run.try_get::<_, &str>(2)? != declaration_digest {
            return Err(StoreError::StaleCut);
        }
        if let Some(row)=tx.query_opt(
            "SELECT state,packet=$4 FROM cognition_lab.authored_turns WHERE owner=$1 AND run=$2 AND id=$3",
            &[&key.owner,&key.id,&turn,&packet],
        ).await? {
            if !row.try_get::<_,bool>(1)? { return Err(StoreError::InvalidRecord); }
            return Ok(Claim::Existing(row.try_get(0)?));
        }
        if run.try_get::<_,String>(0)?!="open" { return Err(StoreError::StaleCut); }
        let remaining=run.try_get::<_,f64>(1)?;
        if remaining<=0.0 {return Err(StoreError::StaleCut)}
        let remaining=std::time::Duration::from_secs_f64(remaining);
        let previous=tx.query_opt(
            "SELECT id,state FROM cognition_lab.authored_turns WHERE owner=$1 AND run=$2
             ORDER BY sequence DESC LIMIT 1",
            &[&key.owner,&key.id],
        ).await?;
        match (previous,predecessor) {
            (None,None)=>{}
            (Some(previous),Some(id))
                if previous.try_get::<_,String>(0)? == id
                    && previous.try_get::<_,String>(1)? == "completed" => {}
            _=>return Err(StoreError::StaleCut),
        }
        charge_run(tx,&key,bytes).await?;
        tx.execute(
            "INSERT INTO cognition_lab.authored_turns(owner,run,id,packet) VALUES($1,$2,$3,$4)",
            &[&key.owner,&key.id,&turn,&packet],
        ).await?;
        Ok(Claim::Started { remaining, definition: run.try_get(3)? })
    })).await
}

pub(crate) async fn stage(
    store: &Store,
    key: RunKey,
    turn: String,
    attempt: String,
    details: Value,
    prepared: String,
    reply_bytes: usize,
) -> Result<(), CommitError> {
    let reserve = i64::try_from(reply_bytes)
        .map_err(|_| CommitError::RolledBack(StoreError::Capacity))?
        + TERMINAL_BYTES;
    let bytes =
        logical_bytes(&details).map_err(CommitError::RolledBack)? + prepared.len() as i64 + reserve;
    store.operational(move |tx| Box::pin(async move{
        charge_run(tx,&key,bytes).await?;
        if tx.execute(
            "INSERT INTO cognition_lab.authored_stages(owner,run,turn,attempt,details,prepared,reserved)
             SELECT t.owner,t.run,t.id,$4,$5,$6,$7 FROM cognition_lab.authored_turns t
             JOIN cognition_lab.authored_runs r ON (r.owner,r.id)=(t.owner,t.run)
             WHERE t.owner=$1 AND t.run=$2 AND t.id=$3 AND t.state='active' AND r.state='open'
               AND NOT EXISTS (SELECT 1 FROM attempts a WHERE a.id=$4)",
            &[&key.owner,&key.id,&turn,&attempt,&details,&prepared,&reserve],
        ).await? != 1 {return Err(StoreError::StaleCut)}
        Ok(())
    })).await
}

pub(crate) async fn complete_stage(
    store: &Store,
    key: RunKey,
    attempt: String,
    raw: Option<Vec<u8>>,
    terminal: Value,
) -> Result<(), CommitError> {
    let used = logical_bytes(&terminal).map_err(CommitError::RolledBack)?
        + raw.as_ref().map_or(0, |x| x.len() as i64);
    store
        .operational(move |tx| {
            Box::pin(async move {
                let row = tx
                    .query_opt(
                        "SELECT reserved FROM cognition_lab.authored_stages
             WHERE owner=$1 AND run=$2 AND attempt=$3 AND terminal IS NULL FOR UPDATE",
                        &[&key.owner, &key.id, &attempt],
                    )
                    .await?
                    .ok_or(StoreError::StaleCut)?;
                let reserved = row.try_get::<_, i64>(0)?;
                if used > reserved {
                    return Err(StoreError::Capacity);
                }
                tx.execute(
                    "UPDATE cognition_lab.authored_stages SET raw=$4,terminal=$5,reserved=0
              WHERE owner=$1 AND run=$2 AND attempt=$3",
                    &[&key.owner, &key.id, &attempt, &raw, &terminal],
                )
                .await?;
                charge_run(tx, &key, used - reserved).await
            })
        })
        .await
}

pub(crate) async fn complete_turn(
    store: &Store,
    key: RunKey,
    turn: String,
    state: &'static str,
    result: Value,
) -> Result<(), CommitError> {
    if logical_bytes(&result).map_err(CommitError::RolledBack)? > TERMINAL_BYTES {
        return Err(CommitError::RolledBack(StoreError::Capacity));
    }
    store
        .operational(move |tx| {
            Box::pin(async move {
                tx.execute(
                    "UPDATE cognition_lab.authored_turns SET state=$4,result=$5
             WHERE owner=$1 AND run=$2 AND id=$3 AND state='active'",
                    &[&key.owner, &key.id, &turn, &state, &result],
                )
                .await?;
                tx.execute(
                    "UPDATE cognition_lab.authored_runs SET state='finalized'
             WHERE owner=$1 AND id=$2 AND state='closing'",
                    &[&key.owner, &key.id],
                )
                .await?;
                Ok(())
            })
        })
        .await
}

pub(crate) async fn finish(
    store: &Store,
    key: RunKey,
    declaration_digest: String,
) -> Result<String, CommitError> {
    store
        .operational(move |tx| {
            Box::pin(async move {
                let row = tx
                    .query_opt(
                        "UPDATE cognition_lab.authored_runs r SET state=CASE WHEN EXISTS(
                SELECT 1 FROM cognition_lab.authored_turns t
                WHERE t.owner=r.owner AND t.run=r.id AND t.state='active'
             ) THEN 'closing' ELSE 'finalized' END
             WHERE owner=$1 AND id=$2 AND definition->>'declarationDigest'=$3 RETURNING state",
                        &[&key.owner, &key.id, &declaration_digest],
                    )
                    .await?
                    .ok_or(StoreError::StaleCut)?;
                Ok(row.try_get(0)?)
            })
        })
        .await
}

pub(crate) async fn remove(store: &Store, key: RunKey) -> Result<bool, CommitError> {
    store
        .operational(move |tx| {
            Box::pin(async move {
                let row=tx.query_opt(
            "DELETE FROM cognition_lab.authored_runs WHERE owner=$1 AND id=$2 AND state='finalized'
             RETURNING bytes",
            &[&key.owner,&key.id],
        ).await?;
                let Some(row) = row else { return Ok(false) };
                charge(tx, -row.try_get::<_, i64>(0)?).await?;
                Ok(true)
            })
        })
        .await
}

pub(crate) async fn preceding_output(
    store: &Store,
    key: RunKey,
    turn: String,
) -> StoreResult<Option<(Value, Value)>> {
    store
        .read_operational(move |tx| {
            Box::pin(async move {
                tx.query_opt(
                    "SELECT t.packet,coalesce((
                SELECT s.terminal->'proposal' FROM cognition_lab.authored_stages s
                WHERE (s.owner,s.run,s.turn)=(t.owner,t.run,t.id)
                  AND s.terminal#>>'{proposal,kind}' IN ('generation','selection')
                ORDER BY s.sequence DESC LIMIT 1
             ),'{\"kind\":\"none\"}'::jsonb) FROM cognition_lab.authored_turns t
             WHERE t.owner=$1 AND t.run=$2 AND t.id=$3 AND t.state='completed'",
                    &[&key.owner, &key.id, &turn],
                )
                .await?
                .map(|row| Ok((row.try_get(0)?, row.try_get(1)?)))
                .transpose()
            })
        })
        .await
}

/// Add custody before retaining any decoded field. The same fixed snapshot
/// funds the SQL transfers through admitted_query; only the retained graph
/// stays charged after the rows have been dropped.
fn evidence_field(
    row: &tokio_postgres::Row,
    index: usize,
    custody: &mut ByteReservation,
) -> StoreResult<Option<Value>> {
    let Some(text) = row.try_get::<_, Option<&str>>(index)? else {
        return Ok(None);
    };
    let bytes = json_tree_allocation_bound(text).ok_or(StoreError::Capacity)?;
    grow_export(custody, bytes.checked_mul(2).ok_or(StoreError::Capacity)?)?;
    Ok(Some(
        serde_json::from_str(text).map_err(|_| StoreError::InvalidRecord)?,
    ))
}

fn grow_export(custody: &mut ByteReservation, bytes: usize) -> StoreResult<()> {
    let bound = custody
        .bytes()
        .checked_add(bytes)
        .ok_or(StoreError::Capacity)?;
    custody.resize(bound).map_err(|_| StoreError::Capacity)
}

/// A poll only needs the frozen run identity and the requested turn's state.
/// Keep settled history and evidence bodies exclusive to the full export.
pub(crate) async fn status(
    store: &Store,
    key: RunKey,
    turn: Option<String>,
) -> StoreResult<Option<Value>> {
    store
        .read_operational(move |tx| {
            Box::pin(async move {
                let Some(row) = tx
                    .query_opt(
                        "SELECT r.definition->>'declarationDigest',r.state,t.id,t.state
                         FROM cognition_lab.authored_runs r
                         LEFT JOIN cognition_lab.authored_turns t
                           ON (t.owner,t.run,t.id)=(r.owner,r.id,$3)
                         WHERE r.owner=$1 AND r.id=$2",
                        &[&key.owner, &key.id, &turn],
                    )
                    .await?
                else {
                    return Ok(None);
                };
                let turns = if let Some(id) = row.try_get::<_, Option<&str>>(2)? {
                    vec![json!({"turnId":id,"state":row.try_get::<_,&str>(3)?})]
                } else {
                    Vec::new()
                };
                Ok(Some(json!({
                    "runId":key.id,
                    "definition":{"declarationDigest":row.try_get::<_,&str>(0)?},
                    "state":row.try_get::<_,&str>(1)?,
                    "turns":turns,
                })))
            })
        })
        .await
}

pub(crate) async fn export(
    store: &Store,
    key: RunKey,
) -> StoreResult<Option<(Value, ByteReservation)>> {
    let budget = store.budget.clone();
    store.read_operational(move|tx| Box::pin(async move{
        let (_run_transfer, runs) = admitted_query(tx,
            "SELECT definition::text,state,bytes FROM cognition_lab.authored_runs WHERE owner=$1 AND id=$2",
            &[&key.owner,&key.id], &budget,
        ).await?;
        let Some(run) = runs.first() else { return Ok(None) };
        let mut custody = budget.reserve(4096).map_err(|_| StoreError::Capacity)?;
        let mut stages_by_turn = std::collections::HashMap::<String, Vec<Value>>::new();
        let mut missing=0usize;
        {
            let (_transfer, rows) = admitted_query(tx,
                "SELECT s.attempt,s.details::text,s.prepared,s.raw,s.terminal::text,
                  a.receipt,a.status,a.reserved,a.spent,s.turn
                 FROM cognition_lab.authored_stages s LEFT JOIN attempts a ON s.attempt=a.id
                 WHERE s.owner=$1 AND s.run=$2 ORDER BY s.sequence",
                &[&key.owner,&key.id], &budget,
            ).await?;
            for stage in rows {
                let prepared: &str = stage.try_get(2)?;
                let raw: Option<&[u8]> = stage.try_get(3)?;
                // Prepared input may be rendered twice; invalid UTF-8 is hex.
                let workspace = prepared.len().checked_add(raw.map_or(0, <[u8]>::len))
                    .and_then(|bytes| bytes.checked_mul(4))
                    .and_then(|bytes| bytes.checked_add(4096))
                    .ok_or(StoreError::Capacity)?;
                grow_export(&mut custody, workspace)?;
                let terminal = evidence_field(&stage, 4, &mut custody)?;
                let receipt = evidence_field(&stage, 5, &mut custody)?;
                let ledger = stage.try_get::<_, Option<&str>>(6)?.map(|status| {
                    Ok::<_, StoreError>(json!({"status":status,
                        "reservedMicroUsd":stage.try_get::<_,i64>(7)?,
                        "spentMicroUsd":stage.try_get::<_,i64>(8)?}))
                }).transpose()?;
                let sent = terminal.as_ref().into_iter().chain(receipt.as_ref())
                    .find_map(|value|value.get("transportStarted").and_then(Value::as_bool));
                let output = raw.map(|bytes| match std::str::from_utf8(bytes) {
                    Ok(text) => json!({"encoding":"utf8","data":text}),
                    Err(_) => json!({"encoding":"hex",
                        "data":openlegend_simulation::encoding::hex_bytes(bytes)}),
                });
                missing += usize::from(terminal.is_none());
                stages_by_turn.entry(stage.try_get(9)?).or_default().push(json!({
                    "attemptId":stage.try_get::<_,&str>(0)?,
                    "details":evidence_field(&stage, 1, &mut custody)?,
                    "preparedInput":prepared,"transportStarted":sent,
                    "actualInput":if sent==Some(true){Some(prepared)}else{None},
                    "rawOutput":output,"terminal":terminal,"ledgerReceipt":receipt,"ledger":ledger,
                }));
            }
        }
        let (_turn_transfer, rows) = admitted_query(tx,
            "SELECT id,state,packet::text,result::text
             FROM cognition_lab.authored_turns WHERE owner=$1 AND run=$2 ORDER BY sequence",
            &[&key.owner,&key.id], &budget,
        ).await?;
        let mut turns=Vec::with_capacity(rows.len());
        for row in rows {
            grow_export(&mut custody, 2048)?;
            let id=row.try_get::<_,&str>(0)?;
            turns.push(json!({"turnId":id,"state":row.try_get::<_,&str>(1)?,
                "packet":evidence_field(&row, 2, &mut custody)?,
                "result":evidence_field(&row, 3, &mut custody)?,
                "stages":stages_by_turn.remove(id).unwrap_or_default()}));
        }
        let value=json!({"runId":key.id,"definition":evidence_field(run, 0, &mut custody)?,
            "state":run.try_get::<_,&str>(1)?,"turns":turns,"retainedBytes":run.try_get::<_,i64>(2)?,
            "coverage":{"stagesWithMissingTerminal":missing,"includesPayloads":true}});
        Ok(Some((value,custody)))
    })).await
}
