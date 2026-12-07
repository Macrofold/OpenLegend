//! Scoped consolidation removes current search placements while leaving
//! archived originals and independent observer accounts intact.

use super::checkpoint_accounts::{AccountImage, Placement, compile_placement};
use super::{Store, StoreError, StoreResult, sql_ordinal};
use openlegend_simulation::{
    encoding::json_record,
    experience::PersonalSourceKind,
    host::ByteReservation,
    records::{SaveRows, SqlCell},
    runtime::RuntimePreparedProducts,
};
use std::mem::size_of;
use tokio_postgres::Transaction;

const SUMMARY: &str = "mind_summaries";
const RETIRED_KINDS: [PersonalSourceKind; 3] = [
    PersonalSourceKind::Awareness,
    PersonalSourceKind::Memory,
    PersonalSourceKind::Summary,
];

pub(crate) struct PreparedConsolidation {
    world: String,
    generation: String,
    through: u64,
    actor: String,
    hard_bytes: i64,
    summaries: Vec<(String, String, Placement)>,
    summary_revision_column: usize,
    removed: [Vec<String>; 3],
    retired: Vec<String>,
    _custody: ByteReservation,
}

pub(crate) struct ConsolidationCursorWrite {
    pub key: String,
    pub previous: Option<String>,
    pub next: String,
    pub _custody: ByteReservation,
}

impl ConsolidationCursorWrite {
    pub(crate) fn share(mut self) -> StoreResult<std::sync::Arc<Self>> {
        let funded = self._custody.bytes().checked_add(2 * size_of::<usize>())
            .ok_or(StoreError::Capacity)?;
        self._custody.resize(funded).map_err(|_| StoreError::Capacity)?;
        Ok(std::sync::Arc::new(self))
    }

    pub(crate) async fn commit(&self, tx: &Transaction<'_>) -> StoreResult<()> {
        let saved = tx
            .execute(
                "INSERT INTO meta(key,value) SELECT $1,$2 WHERE $3::text IS NULL \
             OR EXISTS(SELECT 1 FROM meta WHERE key=$1) \
             ON CONFLICT(key) DO UPDATE SET value=excluded.value WHERE meta.value=$3",
                &[&self.key, &self.next, &self.previous],
            )
            .await?;
        if saved != 1 {
            return Err(StoreError::StaleCut);
        }
        Ok(())
    }
}

impl Store {
    /// Compile candidate summaries into private search placements before the
    /// world can accept. The saved prefix keeps the canonical bodies and archives.
    pub(crate) fn prepare_consolidation(
        &self,
        product: &RuntimePreparedProducts<'_>,
    ) -> StoreResult<Option<PreparedConsolidation>> {
        let Some((actor, retired, decoder)) = product.consolidation_recall() else {
            return Ok(None);
        };
        let progress = product.progress();
        let changes = product.changes();
        if RETIRED_KINDS[..2]
            .iter()
            .any(|kind| changes.writes.contains_key(kind.table()))
        {
            return Err(StoreError::DerivedProjectionRequired);
        }
        let columns = self
            .schema
            .tables
            .iter()
            .find(|table| table.name == SUMMARY)
            .ok_or(StoreError::Schema)?;
        let column = |name: &str| {
            columns
                .columns
                .iter()
                .position(|c| c.name == name)
                .ok_or(StoreError::Schema)
        };
        let actor_column = column("actor_id")?;
        let id_column = column("source_id")?;
        let revision_column = column("account_revision")?;
        let rows = changes.writes.get(SUMMARY).map_or(&[][..], Vec::as_slice);
        let removed_ids = |kind: PersonalSourceKind| {
            changes.deletes.get(kind.table()).into_iter().flatten().map(String::as_str)
                .chain(rows.iter().filter(move |row| {
                    kind == PersonalSourceKind::Summary && !row.create
                }).map(|row| row.id.as_str()))
        };
        let removed_bytes = RETIRED_KINDS.into_iter().flat_map(removed_ids)
            .try_fold(0usize, |used, id| {
                used.checked_add(2 * size_of::<String>())?.checked_add(id.len())
            }).ok_or(StoreError::Capacity)?;
        let owned = retired
            .iter()
            .try_fold(
                size_of::<PendingConsolidation>() + 2 * size_of::<usize>() + removed_bytes
                    + progress.world_id.len()
                    + progress.generation.len()
                    + actor.len(),
                |n, id| n.checked_add(id.len())?.checked_add(size_of::<String>()),
            )
            .and_then(|n| n.checked_add(rows.len().checked_mul(size_of::<(String, String, Placement)>())?))
            .ok_or(StoreError::Capacity)?;
        let mut custody = self
            .budget
            .reserve(owned)
            .map_err(|_| StoreError::Capacity)?;
        let removed = RETIRED_KINDS.map(|kind| {
            let mut ids: Vec<_> = removed_ids(kind).map(str::to_owned).collect();
            ids.sort_unstable();
            ids.dedup();
            ids
        });
        let mut summaries = Vec::with_capacity(rows.len());
        for row in rows {
            let field = |at: usize| {
                row.extra
                    .get(at)
                    .and_then(SqlCell::as_str)
                    .ok_or(StoreError::InvalidRecord)
            };
            if field(actor_column)? != actor {
                return Err(StoreError::InvalidRecord);
            }
            let decode =
                SqlCell::json_decode_bound(&row.payload).ok_or(StoreError::InvalidRecord)?;
            // Dependency placement also materializes SQL projections of the
            // validated body. Replace its workspace charge with retained custody.
            let mut row_custody = self
                .budget
                .reserve(decode.checked_mul(8).ok_or(StoreError::Capacity)?)
                .map_err(|_| StoreError::Capacity)?;
            let summary = compile_placement(
                progress.world_id,
                PersonalSourceKind::Summary,
                AccountImage {
                    record: &row.id,
                    id: field(id_column)?,
                    actor,
                    revision: field(revision_column)?,
                    payload: &row.payload,
                },
                decoder,
            )?;
            let retained = summary.retained_bytes()
                .and_then(|bytes| bytes.checked_add(row.id.len())?.checked_add(field(revision_column).ok()?.len()))
                .ok_or(StoreError::Capacity)?;
            row_custody
                .resize(retained)
                .map_err(|_| StoreError::Capacity)?;
            custody
                .merge(row_custody)
                .map_err(|_| StoreError::Capacity)?;
            summaries.push((row.id.clone(), field(revision_column)?.to_owned(), summary));
        }
        Ok(Some(PreparedConsolidation {
            world: progress.world_id.into(),
            generation: progress.generation.into(),
            through: progress.through_cut,
            actor: actor.into(),
            hard_bytes: sql_ordinal(decoder.hard_bytes)?,
            summaries,
            summary_revision_column: revision_column,
            removed,
            retired: retired.to_vec(),
            _custody: custody,
        }))
    }
}

/// One accepted consolidation owns its exact projection and cursor until the
/// same ordered prefix commits. Later changes can replace a prepared summary.
pub(crate) struct PendingConsolidation {
    pub prepared: PreparedConsolidation,
    pub cursor: Option<std::sync::Arc<ConsolidationCursorWrite>>,
}

impl PendingConsolidation {
    pub(crate) fn through_cut(&self) -> u64 {
        self.prepared.through
    }

    pub(crate) fn removes(&self, kind: PersonalSourceKind, id: &str) -> bool {
        RETIRED_KINDS.iter().position(|entry| *entry == kind)
            .is_some_and(|index| self.prepared.removed[index]
                .binary_search_by(|value| value.as_str().cmp(id)).is_ok())
    }

    pub(crate) fn writes_summary(&self, row: &openlegend_simulation::records::ChangedRow) -> bool {
        self.prepared.summaries.iter().any(|(id, revision, _)| {
            row.id == *id && row.extra.get(self.prepared.summary_revision_column)
                .and_then(SqlCell::as_str) == Some(revision.as_str())
        })
    }

    pub(crate) async fn before_records(
        &self,
        store: &Store,
        transaction: &Transaction<'_>,
        save: &SaveRows,
    ) -> StoreResult<()> {
        let prepared = &self.prepared;
        if prepared.world != save.world_id || prepared.generation != save.generation
            || prepared.through > save.through_cut
        {
            return Err(StoreError::StaleCut);
        }
        for (kind, ids) in RETIRED_KINDS.into_iter().zip(&prepared.removed) {
            if ids.is_empty() {
                continue;
            }
            let wire = ids.iter().try_fold(0usize, |n, id| n.checked_add(id.len())?.checked_add(64))
                .and_then(|n| n.checked_mul(3)).ok_or(StoreError::Capacity)?;
            let _wire = store.budget.reserve(wire).map_err(|_| StoreError::Capacity)?;
            let ids: Vec<_> = ids.iter().map(String::as_str).collect();
            store.remove_account_projections(
                transaction, &prepared.world, Some(&prepared.actor), kind, &ids,
            ).await?;
        }
        if !prepared.removed[0].is_empty() {
            let actor_key = json_record(&[prepared.world.as_str(), prepared.actor.as_str()])
                .map_err(|_| StoreError::InvalidRecord)?;
            let key = format!("integration:conversation-compaction:{actor_key}");
            transaction.execute("DELETE FROM meta WHERE key=$1", &[&key]).await?;
        }
        Ok(())
    }

    pub(crate) async fn after_records(
        &self,
        store: &Store,
        transaction: &Transaction<'_>,
        save: &SaveRows,
    ) -> StoreResult<()> {
        let prepared = &self.prepared;
        let rows = save.changes.writes.get(SUMMARY).map_or(&[][..], Vec::as_slice);
        let selected = prepared.summaries.iter().filter_map(|(id, revision, placement)| {
            rows.iter().any(|row| row.id == *id && row.extra.get(prepared.summary_revision_column)
                .and_then(SqlCell::as_str) == Some(revision.as_str())).then_some(placement)
        });
        if selected.clone().next().is_some() {
            store.insert_retained_accounts(
                transaction, &prepared.world, "summary", prepared.hard_bytes, selected,
            ).await?;
        }
        if !prepared.retired.is_empty() {
            let bytes = prepared
                .retired
                .iter()
                .try_fold(1024usize, |n, id| {
                    n.checked_add(id.len())?
                        .checked_add(prepared.actor.len())?
                        .checked_add(64)
                })
                .and_then(|n| n.checked_mul(3))
                .ok_or(StoreError::Capacity)?;
            let _wire = store
                .budget
                .reserve(bytes)
                .map_err(|_| StoreError::Capacity)?;
            let actors = vec![prepared.actor.as_str(); prepared.retired.len()];
            transaction
                .execute(
                    &store.schema.recall.reconcile,
                    &[
                        &prepared.world,
                        &actors,
                        &prepared.retired,
                        &Option::<&str>::None,
                    ],
                )
                .await?;
        }
        if let Some(cursor) = &self.cursor {
            cursor.commit(transaction).await?;
        }
        Ok(())
    }
}
