//! Player-facing spending and job status are operational reads. They neither
//! capture a live world nor expose another resident's private work.

use super::{Store, StoreError, StoreResult, attempts::funded_attempts, read::admitted_query};
use crate::{
    authority::RequestScope,
    player_events::SpeechReplyStatus,
    player_view::{
        AccountAmount, AiBudget, AiJob, AiMode, AiReadState, AiUsage, AiUsageReport, AiView, ViewTelemetry,
    },
};
use indexmap::IndexMap;
use openlegend_simulation::{encoding::json_record, text::JsText};
use std::sync::Arc;

#[derive(Clone, Copy)]
pub(crate) struct AiDisplay {
    pub jev_configured: bool,
    pub llm_configured: bool,
    pub limit_usd: f64,
}

impl AiDisplay {
    pub(crate) fn without_jobs(
        self,
        state: AiReadState,
        budget: &openlegend_simulation::host::ByteBudget,
    ) -> StoreResult<Arc<ViewTelemetry>> {
        Ok(Arc::new(ViewTelemetry {
            ai: AiView {
                mode: if self.jev_configured { AiMode::Unknown } else { AiMode::Unconfigured },
                read_state: state,
                jev_configured: self.jev_configured,
                llm_configured: self.llm_configured,
                message: None,
                jobs: None,
                allowance_limit_usd: self.limit_usd,
            },
            custody: budget.reserve(std::mem::size_of::<ViewTelemetry>() + 32)
                .map_err(|_| StoreError::Capacity)?,
        }))
    }
}

const STREAM_JOBS: i64 = 12;
const PAGE_JOBS: i64 = 24;

#[derive(serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct JobCursor {
    pub created_at: i64,
    pub id: String,
}

#[derive(serde::Serialize)]
pub(crate) struct PlayerJobPage {
    pub scope: String,
    pub jobs: Vec<AiJob>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub next: Option<JobCursor>,
    #[serde(skip)]
    custody: openlegend_simulation::host::ByteReservation,
}

impl Store {
    /// Read only status and message fields for this current audience. The
    /// disjoint owner queries each select their own cursor page before the
    /// final merge. Own speech needs the exact personal perspective. Old
    /// terminal jobs can remain available to accounting across timelines.
    async fn select_player_jobs(
        &self,
        tx: &tokio_postgres::Transaction<'_>,
        scope: &RequestScope,
        active: bool,
        before: Option<&JobCursor>,
        limit: i64,
    ) -> StoreResult<PlayerJobPage> {
        let invalid = |_| StoreError::InvalidRecord;
        let account = json_record(&scope.account_id).map_err(invalid)?;
        let actor = json_record(&scope.actor_id).map_err(invalid)?;
        let world = json_record(&scope.world_id).map_err(invalid)?;
        let timeline = json_record(&scope.timeline_id).map_err(invalid)?;
        let bound_at = before.map(|cursor| cursor.created_at);
        let bound_id = before.map(|cursor| cursor.id.as_str());
        let (mut custody, rows) = admitted_query(
            tx,
            "WITH visible AS (
               (SELECT id, created_at, selection FROM jobs
               WHERE selection#>>'{authority,worldId}'=$4
                 AND selection#>>'{authority,timelineId}'=$5
                 AND selection#>>'{authority,accountId}'=$2
                 AND selection#>>'{authority,actorId}'=$3
                 AND (NOT $7::boolean OR selection#>>'{status}' IN ('queued','judging','generating'))
                 AND ($8::bigint IS NULL OR (created_at,id)<($8,$9::text))
               ORDER BY created_at DESC,id DESC LIMIT $10)
               UNION ALL
               (SELECT id, created_at, selection FROM jobs
               WHERE selection->'authority'='null'::jsonb
                 AND selection#>>'{kind}'='invention'
                 AND selection#>>'{request,invention,worldId}'=$4
                 AND selection#>>'{request,invention,actorId}'=$3
                 AND selection#>>'{request,invention,timelineId}'=$5
                 AND (NOT $7::boolean OR selection#>>'{status}' IN ('queued','judging','generating'))
                 AND ($8::bigint IS NULL OR (created_at,id)<($8,$9::text))
               ORDER BY created_at DESC,id DESC LIMIT $10)
               UNION ALL
               (SELECT j.id, j.created_at, j.selection FROM jobs j
               WHERE j.selection->'authority'='null'::jsonb
                 AND j.selection#>>'{kind}'='chat'
                 AND (NOT $7::boolean OR j.selection#>>'{status}' IN ('queued','judging','generating'))
                 AND ($8::bigint IS NULL OR (j.created_at,j.id)<($8,$9::text))
                 AND EXISTS (
                   SELECT 1 FROM history_perspectives p
                   WHERE p.world_id=$1 AND p.actor_id=$6 AND p.source_id=$6
                     AND p.event_id=((j.selection->>'playerSpeechEventId')::json #>> '{}')
                 )
               ORDER BY j.created_at DESC,j.id DESC LIMIT $10)
             )
             SELECT j.id, j.created_at, j.selection->>'kind',
                    (j.selection->'status')::text,
                    j.selection->>'displayMessage',
                    (j.selection->>'queueLatencyMs')::float8,
                    (j.selection->>'totalLatencyMs')::float8
             FROM visible j
             ORDER BY j.created_at DESC,j.id DESC LIMIT $10",
            &[&scope.world_id, &account, &actor, &world, &timeline,
              &scope.actor_id, &active, &bound_at, &bound_id, &(limit + 1)],
            &self.budget,
        ).await?;
        let mut jobs = Vec::with_capacity(rows.len().min(limit as usize));
        for row in rows.iter().take(limit as usize) {
            let kind: String = row.try_get(2)?;
            let encoded_status: &str = row.try_get(3)?;
            let status = serde_json::from_str(encoded_status).map_err(invalid)?;
            let message = if kind == "thought" {
                format!("Resident reconsideration: {}.", encoded_status.trim_matches('"')).into()
            } else {
                serde_json::from_str(row.try_get(4)?).map_err(invalid)?
            };
            jobs.push(AiJob {
                id: row.try_get(0)?, kind, status, message,
                queue_latency_ms: row.try_get(5)?, total_latency_ms: row.try_get(6)?,
            });
        }
        let next = if rows.len() > limit as usize {
            let row = &rows[limit as usize - 1];
            Some(JobCursor { created_at: row.try_get(1)?, id: row.try_get(0)? })
        } else {
            None
        };
        custody.merge(self.budget.reserve(4096).map_err(|_| StoreError::Capacity)?)
            .map_err(|_| StoreError::Capacity)?;
        drop(rows);
        let retained = jobs.iter().try_fold(
            4096 + std::mem::size_of::<AiJob>() * jobs.capacity(),
            |size, job| size.checked_add(job.id.capacity())?
                .checked_add(job.kind.capacity())?
                .checked_add(job.message.storage_bytes()),
        ).ok_or(StoreError::Capacity)?;
        custody.resize(retained).map_err(|_| StoreError::Capacity)?;
        Ok(PlayerJobPage { scope: scope.key().map_err(invalid)?, jobs, next, custody })
    }

    pub(crate) async fn player_job_page(
        self: &Arc<Self>,
        scope: RequestScope,
        active: bool,
        before: Option<JobCursor>,
    ) -> StoreResult<PlayerJobPage> {
        let store = Arc::clone(self);
        self.read_isolated(move |tx| Box::pin(async move {
            store.select_player_jobs(tx, &scope, active, before.as_ref(), PAGE_JOBS).await
        })).await
    }

    /// Optional status and narrator preparation shares one isolated snapshot.
    /// It cannot hold the stream's ordinary view lane.
    pub(crate) async fn player_view_input(
        self: &Arc<Self>,
        scope: RequestScope,
        display: AiDisplay,
    ) -> StoreResult<(ViewTelemetry, Option<super::NarrationBanner>)> {
        let store = Arc::clone(self);
        self.read_isolated(move |tx| Box::pin(async move {
            let PlayerJobPage { jobs, mut custody, .. } = store
                .select_player_jobs(tx, &scope, false, None, STREAM_JOBS).await?;
            let problem = jobs.iter()
                .find(|job| matches!(job.status, SpeechReplyStatus::Failed | SpeechReplyStatus::Completed))
                .filter(|job| job.status == SpeechReplyStatus::Failed);
            let (mode, message): (AiMode, JsText) = if !display.jev_configured {
                (AiMode::Unconfigured, "Configure backend AI credentials and a spending cap. Macrofold native execution also needs an owner-selected MACROFOLD_WORKER_ID; direct inference does not.".into())
            } else if let Some(problem) = problem {
                (AiMode::Degraded, problem.message.clone())
            } else {
                (AiMode::Live, "AI helps NPCs make decisions and answer conversations.".into())
            };
            custody.merge(store.budget.reserve(message.storage_bytes()).map_err(|_| StoreError::Capacity)?)
                .map_err(|_| StoreError::Capacity)?;
            let narrator = store.latest_banner(tx, &scope.world_id, &scope.account_id, &scope.actor_id).await?;
            let ai = AiView {
                mode,
                read_state: AiReadState::Ready,
                jev_configured: display.jev_configured,
                llm_configured: display.llm_configured,
                message: Some(message),
                jobs: Some(jobs),
                allowance_limit_usd: display.limit_usd,
            };
            Ok((ViewTelemetry { ai, custody }, narrator))
        })).await
    }
}

impl Store {
    /// Read the admitting allowance and the player's own usage in one
    /// snapshot. A shared local allowance discloses only aggregate spending.
    pub(crate) async fn player_usage(
        &self,
        scope: &RequestScope,
        limit_usd: f64,
    ) -> StoreResult<AiUsageReport> {
        let custody = self
            .budget
            .reserve(8192 + 4 * scope.actor_id.len())
            .map_err(|_| StoreError::Capacity)?;
        let actor = scope.actor_id.clone();
        let session = self.local_allowance.get().cloned();
        self.read_operational(move |tx| Box::pin(async move {
                let usage_row = tx.query_one(
                    concat!("WITH reports AS (SELECT a.provider,a.status,a.spent,a.reserved,a.created_at,a.id, \
                       CASE WHEN s.actor_id=$1 THEN a.receipt::json END AS receipt ", funded_attempts!(), "), \
                     own AS (SELECT id,created_at,provider,receipt->'usage' AS usage, \
                       (receipt->>'dispatched')::bool AS dispatched,(receipt->>'latencyMs')::float8 AS latency \
                       FROM reports WHERE receipt IS NOT NULL) \
                     SELECT (SELECT coalesce(sum(spent),0)::bigint FROM reports), \
                         (SELECT coalesce(sum(reserved),0)::bigint FROM reports WHERE status='reserved'), \
                         count(*) FILTER(WHERE provider='jev' AND dispatched), \
                         count(*) FILTER(WHERE provider='openai' AND dispatched), \
                         coalesce(sum((usage->>'inputTokens')::bigint),0)::bigint, \
                         coalesce(sum((usage->>'outputTokens')::bigint),0)::bigint, \
                         coalesce((SELECT latency FROM own WHERE latency IS NOT NULL ORDER BY created_at DESC,id DESC LIMIT 1),0) \
                     FROM own"),
                    &[&actor, &session.as_deref()],
                ).await?;
                let integer = |index| super::ordinal(usage_row.try_get::<_, i64>(index)?);
                let spent = integer(0)? as f64 / 1_000_000.0;
                let reserved = integer(1)? as f64 / 1_000_000.0;
                let per_agent = session.is_none();
                let period = if per_agent { chrono::Utc::now().format("%Y-%m").to_string() } else { "This game session".to_owned() };
                let usage = AiUsage { jev_calls: integer(2)?, llm_calls: integer(3)?, input_tokens: integer(4)?,
                    output_tokens: integer(5)?, last_latency_ms: usage_row.try_get(6)? };
                drop(usage_row);
                let mut accounts = IndexMap::new();
                if per_agent && (spent > 0.0 || reserved > 0.0) {
                    accounts.insert(actor, AccountAmount { spent_usd: spent, reserved_usd: reserved });
                }
                Ok(AiUsageReport {
                    budget: AiBudget { limit_usd, spent_usd: spent, reserved_usd: reserved,
                        estimated: true, per_agent, period, accounts },
                    usage,
                    _custody: custody,
                })
        })).await
    }
}
