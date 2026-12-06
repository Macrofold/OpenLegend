//! Browse a small neighborhood around one admitted remembered speech source.
//! Perspective order and peer identity only select references. Native source
//! admission still owns current privacy, corrections, and actual words.

use super::{MemoryBrowseCut, MemoryPage, source_kind};
use crate::store::{
    Store, StoreError, StoreResult, durable_head, read::admitted_query, sql_ordinal,
};
use openlegend_simulation::experience::{PersonalSourceKind, PersonalSourceRef};
use std::sync::Arc;

const NEARBY_SPEECH: &str = "
  WITH anchor AS MATERIALIZED (
    SELECT p.position,p.event_id,p.event_type,p.speech_peer_id,r.at
    FROM recall_sources r
    JOIN history_perspectives p ON p.world_id=r.world_id AND p.actor_id=r.actor_id AND p.event_id=r.event_id
    JOIN history_events e ON e.world_id=p.world_id AND e.id=p.event_id
    WHERE r.world_id=$1 AND r.actor_id=$2 AND r.source_kind=$3 AND r.id=$4 AND r.revision=$5
      AND r.eligible=1 AND r.at<=$6 AND r.linguistic=1 AND p.speech_peer_id IS NOT NULL
      AND (r.at<$6 OR r.sequence<=$7)
      AND (e.payload::jsonb->>'scope')='external'
      AND NOT EXISTS (SELECT 1 FROM mind_corrections c WHERE c.world_id=$1 AND c.actor_id=$2
        AND c.source_id IN (p.event_id, 'memory-' || p.event_id))
  ), nearby AS MATERIALIZED (
    SELECT p.event_id,p.position,p.speech_peer_id,p.payload,0 AS side FROM anchor a
    CROSS JOIN LATERAL (
      SELECT p.event_id,p.position,p.speech_peer_id,p.payload FROM history_perspectives p
      WHERE p.world_id=$1 AND p.actor_id=$2 AND p.event_type=a.event_type
        AND (p.position,p.event_id)<(a.position,a.event_id)
      ORDER BY p.position DESC,p.event_id DESC LIMIT 48
    ) p
    UNION ALL
    SELECT p.event_id,p.position,p.speech_peer_id,p.payload,1 AS side FROM anchor a
    CROSS JOIN LATERAL (
      SELECT p.event_id,p.position,p.speech_peer_id,p.payload FROM history_perspectives p
      WHERE p.world_id=$1 AND p.actor_id=$2 AND p.event_type=a.event_type
        AND (p.position,p.event_id)>(a.position,a.event_id)
      ORDER BY p.position,p.event_id LIMIT 48
    ) p
  ), ranked AS (
    SELECT r.id,r.revision,n.position,n.side, row_number() OVER (
      PARTITION BY n.side ORDER BY CASE WHEN n.side=0 THEN -n.position ELSE n.position END,n.event_id
    ) AS rank
    FROM nearby n CROSS JOIN anchor a
    JOIN recall_sources r ON r.world_id=$1 AND r.actor_id=$2 AND r.source_kind='awareness'
      AND r.id=n.event_id AND r.event_id=n.event_id AND r.eligible=1 AND r.linguistic=1
    JOIN mind_awareness m ON m.world_id=r.world_id AND m.actor_id=r.actor_id AND m.id=r.record_id
      AND m.account_revision=n.payload::jsonb#>>'{account,revision}'
    JOIN history_events e ON e.world_id=$1 AND e.id=n.event_id
    WHERE n.speech_peer_id=a.speech_peer_id AND (e.payload::jsonb->>'scope')='external'
      AND r.at<=$6 AND (r.at<$6 OR r.sequence<=$7) AND abs(r.at-a.at)<=600
      AND NOT EXISTS (SELECT 1 FROM mind_corrections c WHERE c.world_id=$1 AND c.actor_id=$2
        AND c.source_id IN (n.event_id, 'memory-' || n.event_id))
  ) SELECT id,revision,side FROM ranked WHERE rank<=3 ORDER BY position,id";

impl Store {
    /// Select the anchor and up to three nearby entitled words on either side
    /// in the same durable snapshot. Missing context leaves the anchor alone.
    pub(crate) async fn browse_remembered_turns(
        &self,
        cut: Arc<MemoryBrowseCut>,
        source: PersonalSourceRef,
    ) -> StoreResult<MemoryPage> {
        let budget = self.budget.clone();
        self.read_operational(move |tx| {
            Box::pin(async move {
                let head = durable_head(tx).await?.ok_or(StoreError::StaleCut)?;
                if head.world_id != cut.world
                    || head.generation != cut.generation
                    || head.revision != cut.revision
                {
                    return Err(StoreError::StaleCut);
                }
                let through = sql_ordinal(cut.identity_through)?;
                let kind = source_kind(source.kind);
                let mut custody = budget
                    .reserve(2048 + source.id.len() + source.revision.len())
                    .map_err(|_| StoreError::Capacity)?;
                let (_rows, rows) = admitted_query(
                    tx,
                    NEARBY_SPEECH,
                    &[
                        &cut.world,
                        &cut.actor,
                        &kind,
                        &source.id,
                        &source.revision,
                        &cut.at,
                        &through,
                    ],
                    &budget,
                )
                .await?;
                let mut before = Vec::with_capacity(7);
                let mut after = Vec::with_capacity(3);
                for row in rows {
                    let id = row.try_get::<_, &str>(0)?;
                    let revision = row.try_get::<_, &str>(1)?;
                    custody
                        .resize(custody.bytes() + id.len() + revision.len())
                        .map_err(|_| StoreError::Capacity)?;
                    let reference = PersonalSourceRef {
                        kind: PersonalSourceKind::Awareness,
                        id: id.to_owned(),
                        revision: revision.to_owned(),
                    };
                    if !reference.validate() {
                        return Err(StoreError::InvalidRecord);
                    }
                    let side: i32 = row.try_get(2)?;
                    if side == 0 {
                        before.push(reference);
                    } else {
                        after.push(reference);
                    }
                }
                before.push(source);
                before.append(&mut after);
                Ok(MemoryPage {
                    references: before,
                    next: None,
                    scan_limited: false,
                    custody,
                })
            })
        })
        .await
    }
}
