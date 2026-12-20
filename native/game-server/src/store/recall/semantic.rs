//! Scoped access to the existing personal-memory index and its durable claims.

use crate::store::{
    CommitError, Store, StoreError, StoreResult, durable_head, read::admitted_query, sql_ordinal,
};
use crate::world::DelayedDecisionClock;
use openlegend_simulation::{
    encoding::{json_record, json_record_len},
    experience::{PersonalSourceKind, PersonalSourceRef},
    activity::LearnedMethodRef,
    host::{ByteBudget, ByteReservation},
};
use serde::{Deserialize, Serialize};
use serde_json::value::RawValue;
use std::{mem::size_of, sync::Arc};
use tokio_postgres::Transaction;

const PAGE: i64 = 32;

pub(crate) struct SemanticScope {
    pub world: String,
    pub generation: String,
    pub actor: String,
    pub model: String,
    pub dimensions: i64,
    pub hard_bytes: u64,
    pub _custody: ByteReservation,
}

const METHOD_PREFIX: &str = "method:";

// Method IDs include the timeline as part of the key. They have no personal
// memory record, and restore cannot attach a vector learned in its former future.
pub(crate) fn method_source_id(generation: &str, method: &str) -> String {
    format!("{METHOD_PREFIX}{}", json_record(&[generation, method]).expect("string tuple"))
}

#[derive(Clone)]
pub(crate) enum SemanticSource {
    Personal(PersonalSourceRef),
    Method { id: String, reference: LearnedMethodRef },
}

impl SemanticSource {
    pub(crate) fn id(&self) -> &str {
        match self {
            Self::Personal(source) => &source.id,
            Self::Method { id, .. } => id,
        }
    }

    pub(crate) fn revision(&self) -> &str {
        match self {
            Self::Personal(source) => &source.revision,
            Self::Method { reference, .. } => &reference.revision,
        }
    }

    fn family(&self) -> &'static str {
        if self.is_method() { "method" } else { "personal" }
    }

    fn kind(&self) -> &'static str {
        match self {
            Self::Personal(source) => match source.kind {
                PersonalSourceKind::Awareness => "awareness",
                PersonalSourceKind::Memory => "memory",
                PersonalSourceKind::Summary => "summary",
            },
            Self::Method { .. } => "method",
        }
    }

    pub(crate) fn is_method(&self) -> bool {
        matches!(self, Self::Method { .. })
    }
}

pub(crate) struct SemanticPending {
    pub sources: Vec<SemanticSource>,
    pub custody: ByteReservation,
}

pub(crate) struct Embeddings {
    pub values: Vec<Vec<f64>>,
    pub _custody: ByteReservation,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct QueryVector {
    key: String,
    model: String,
    dimensions: i64,
    query: Vec<f64>,
}

pub(crate) struct SemanticQuery {
    pub encoded: String,
    _custody: ByteReservation,
}

impl SemanticQuery {
    pub(crate) fn prepare(
        mut vector: Embeddings,
        dimensions: i64,
        budget: &ByteBudget,
    ) -> StoreResult<Arc<Self>> {
        let query = vector.values.pop().ok_or(StoreError::InvalidRecord)?;
        if !vector.values.is_empty() || query.len() != dimensions as usize {
            return Err(StoreError::InvalidRecord);
        }
        let bytes = json_record_len(&query).map_err(|_| StoreError::InvalidRecord)?;
        let mut custody = budget
            .reserve(size_of::<Self>() + 96 + 2 * bytes)
            .map_err(|_| StoreError::Capacity)?;
        let encoded = json_record(&query).map_err(|_| StoreError::InvalidRecord)?;
        custody
            .resize(size_of::<Self>() + 96 + encoded.capacity())
            .map_err(|_| StoreError::Capacity)?;
        Ok(Arc::new(Self {
            encoded,
            _custody: custody,
        }))
    }
}

#[derive(Serialize)]
struct Pin<'a> {
    id: &'a str,
    kind: &'a str,
    family: &'a str,
    revision: &'a str,
    method_row: Option<String>,
}

pub(crate) struct SemanticClaim {
    // Keep the round's original clock version through the spending transaction,
    // transport start and publication. A fast resume cannot revive a stale batch.
    pub clock: DelayedDecisionClock,
    pub scope: Arc<SemanticScope>,
    pub sources: Vec<SemanticSource>,
    pub pins: String,
    pub _custody: ByteReservation,
}

impl SemanticClaim {
    pub(crate) fn new(
        scope: Arc<SemanticScope>,
        clock: DelayedDecisionClock,
        sources: Vec<SemanticSource>,
        mut custody: ByteReservation,
    ) -> StoreResult<Arc<Self>> {
        if sources.is_empty() || sources.len() > PAGE as usize {
            return Err(StoreError::InvalidRecord);
        }
        let bytes = sources
            .iter()
            .try_fold(512usize, |n, source| {
                n.checked_add(
                    source
                        .id()
                        .len()
                        .checked_add(source.revision().len())?
                        .checked_add(scope.actor.len())?
                        .checked_mul(12)?,
                )?
                .checked_add(size_of::<Pin<'_>>() + 256)
            })
            .ok_or(StoreError::Capacity)?;
        custody
            .resize(
                custody
                    .bytes()
                    .checked_add(bytes)
                    .ok_or(StoreError::Capacity)?,
            )
            .map_err(|_| StoreError::Capacity)?;
        let pins = Self::encode_pins(&scope, &sources)?;
        Ok(Arc::new(Self {
            scope,
            clock,
            sources,
            pins,
            _custody: custody,
        }))
    }

    fn encode_pins(scope: &SemanticScope, sources: &[SemanticSource]) -> StoreResult<String> {
        let pins = sources
            .iter()
            .map(|source| Pin {
                id: source.id(),
                kind: source.kind(),
                family: source.family(),
                revision: source.revision(),
                method_row: match source {
                    SemanticSource::Method { reference, .. } => Some(
                        json_record(&["world", "actionExperience", "acquisitions",
                            scope.actor.as_str(), reference.method.as_str()]).expect("string tuple")
                    ),
                    SemanticSource::Personal(_) => None,
                },
            })
            .collect::<Vec<_>>();
        json_record(&pins).map_err(|_| StoreError::InvalidRecord)
    }

    /// Narrow a settled page to freshly authorized exact method revisions.
    /// Keep each response at the same ordinal as its source and rebuild only
    /// the SQL publication pins. The original paid attempt stays intact.
    pub(crate) fn retain_methods(
        self: Arc<Self>,
        vectors: &mut Embeddings,
        permitted: impl Fn(&LearnedMethodRef) -> bool,
    ) -> StoreResult<Arc<Self>> {
        let Self { scope, clock, mut sources, pins, _custody } =
            Arc::try_unwrap(self).map_err(|_| StoreError::StaleCut)?;
        if vectors.values.len() != sources.len() {
            return Err(StoreError::InvalidRecord);
        }
        for i in (0..sources.len()).rev() {
            let SemanticSource::Method { reference, .. } = &sources[i] else {
                return Err(StoreError::InvalidRecord);
            };
            if !permitted(reference) {
                sources.swap_remove(i);
                vectors.values.swap_remove(i);
            }
        }
        if sources.is_empty() {
            return Err(StoreError::StaleCut);
        }
        // The original reservation covers encoding this smaller subset.
        drop(pins);
        let pins = Self::encode_pins(&scope, &sources)?;
        Ok(Arc::new(Self { scope, clock, sources, pins, _custody }))
    }

    pub(crate) async fn current(&self, tx: &Transaction<'_>) -> StoreResult<bool> {
        let scope = &self.scope;
        if self.clock.interrupted() || !scope.current(tx).await? {
            return Ok(false);
        }
        let count: i64 = tx.query_one(
            "SELECT count(*) FROM jsonb_to_recordset($3::text::jsonb) AS s(id text,kind text,revision text,method_row text) \
             WHERE (s.kind<>'method' AND EXISTS (SELECT 1 FROM recall_sources r \
               WHERE r.world_id=$1 AND r.actor_id=$2 AND r.id=s.id AND r.source_kind=s.kind \
               AND r.revision=s.revision AND r.eligible=1)) \
             OR (s.kind='method' AND EXISTS (SELECT 1 FROM activity_acquisitions a \
               WHERE a.world_id=$1 AND a.id=s.method_row))",
            &[&scope.world, &scope.actor, &self.pins],
        ).await?.try_get(0)?;
        Ok(count == self.sources.len() as i64)
    }

    /// Call inside the same transaction that admits spending. A failed
    /// payment cannot consume the source and an uncertain claim cannot retry.
    pub(crate) async fn take(&self, tx: &Transaction<'_>, request: &str) -> StoreResult<bool> {
        if !self.current(tx).await? || self.scope.available(tx).await? == 0 {
            return Ok(false);
        }
        let scope = &self.scope;
        let claimed = tx
            .execute(
                "INSERT INTO memory_index_attempts \
             SELECT $1,$2,$3,s.id,s.revision,$4,$5,$7,'dispatched',s.family \
             FROM jsonb_to_recordset($6::text::jsonb) AS s(id text,revision text,family text) ON CONFLICT DO NOTHING",
                &[
                    &scope.world,
                    &scope.actor,
                    &scope.generation,
                    &scope.model,
                    &scope.dimensions,
                    &self.pins,
                    &request,
                ],
            )
            .await?;
        if claimed != self.sources.len() as u64 {
            return Err(StoreError::StaleCut);
        }
        tx.execute(
            "DELETE FROM memory_index_queue q USING jsonb_to_recordset($5::text::jsonb) AS s(id text,revision text,family text) \
             WHERE q.world_id=$1 AND q.actor_id=$2 AND q.model=$3 AND q.dimensions=$4 \
             AND q.source_id=s.id AND q.source_revision=s.revision AND q.source_family=s.family",
            &[&scope.world, &scope.actor, &scope.model, &scope.dimensions, &self.pins],
        ).await?;
        Ok(true)
    }
}

const QUERY_SCOPE: [&str; 2] = ["personal-vectors", "memory-query"];

pub(crate) fn query_key(world: &str, actor: &str) -> StoreResult<String> {
    Ok(format!(
        "integration:{}",
        json_record(&[QUERY_SCOPE[0], QUERY_SCOPE[1], world, actor])
            .map_err(|_| StoreError::InvalidRecord)?
    ))
}

pub(crate) fn query_world_prefix(world: &str) -> StoreResult<String> {
    let mut key = format!(
        "integration:{}",
        json_record(&[QUERY_SCOPE[0], QUERY_SCOPE[1], world])
            .map_err(|_| StoreError::InvalidRecord)?
    );
    key.pop();
    key.push(',');
    Ok(key)
}

impl SemanticScope {
    async fn current(&self, tx: &Transaction<'_>) -> StoreResult<bool> {
        Ok(durable_head(tx)
            .await?
            .is_some_and(|head| head.world_id == self.world && head.generation == self.generation))
    }

    async fn available(&self, tx: &Transaction<'_>) -> StoreResult<u64> {
        let bytes = tx
            .query_opt(
                "SELECT bytes FROM memory_derived_usage WHERE world_id=$1 AND actor_id=$2",
                &[&self.world, &self.actor],
            )
            .await?
            .map_or(Ok(0_i64), |row| row.try_get(0))?;
        Ok(self
            .hard_bytes
            .saturating_sub(super::super::ordinal(bytes)?))
    }
}

impl Store {
    pub(crate) fn summary_memory_prefix(&self) -> &str {
        &self.schema.checkpoint.summary_memory_prefix
    }

    pub(crate) async fn cached_semantic_query(
        &self,
        scope: Arc<SemanticScope>,
        digest: String,
    ) -> StoreResult<Option<Arc<SemanticQuery>>> {
        let budget = self.budget.clone();
        self.read_operational(move |tx| {
            Box::pin(async move {
                if !scope.current(tx).await? {
                    return Err(StoreError::StaleCut);
                }
                let _key = budget
                    .reserve(1024 + 8 * (scope.world.len() + scope.actor.len()))
                    .map_err(|_| StoreError::Capacity)?;
                let (_wire, rows) = admitted_query(
                    tx,
                    "SELECT value FROM meta WHERE key=$1 AND octet_length(value)<=$2",
                    &[&query_key(&scope.world, &scope.actor)?, &128_000_i32],
                    &budget,
                )
                .await?;
                let Some(row) = rows.first() else {
                    return Ok(None);
                };
                let raw: &str = row.try_get(0)?;
                let bound = openlegend_simulation::encoding::json_tree_allocation_bound(raw)
                    .ok_or(StoreError::InvalidRecord)?;
                let mut custody = budget.reserve(bound).map_err(|_| StoreError::Capacity)?;
                let Ok(cache) = serde_json::from_str::<QueryVector>(raw) else {
                    return Ok(None);
                };
                if cache.key != digest
                    || cache.model != scope.model
                    || cache.dimensions != scope.dimensions
                    || cache.query.len() != scope.dimensions as usize
                    || !cache.query.iter().all(|value| (*value as f32).is_finite())
                    || !cache.query.iter().any(|value| *value as f32 != 0.)
                {
                    return Ok(None);
                }
                let encoded = json_record(&cache.query).map_err(|_| StoreError::InvalidRecord)?;
                drop(cache);
                custody
                    .resize(size_of::<SemanticQuery>() + 96 + encoded.capacity())
                    .map_err(|_| StoreError::Capacity)?;
                Ok(Some(Arc::new(SemanticQuery {
                    encoded,
                    _custody: custody,
                })))
            })
        })
        .await
    }

    pub(crate) async fn save_semantic_query(
        &self,
        scope: Arc<SemanticScope>,
        digest: String,
        vector: Arc<SemanticQuery>,
        live: impl Fn() -> bool + Send + Sync + 'static,
    ) -> Result<(), CommitError> {
        let budget = self.budget.clone();
        self.operational(move |tx| Box::pin(async move {
            if !live() || !scope.current(tx).await? { return Err(StoreError::StaleCut); }
            #[derive(Serialize)]
            struct Cache<'a> {
                key: &'a str,
                model: &'a str,
                dimensions: i64,
                query: &'a RawValue,
            }
            let bound = 1024 + 8 * (scope.world.len() + scope.actor.len() + scope.model.len()) + 4 * vector.encoded.len();
            let _custody = budget.reserve(bound).map_err(|_| StoreError::Capacity)?;
            let cache = Cache {
                key: &digest, model: &scope.model, dimensions: scope.dimensions,
                query: serde_json::from_str(&vector.encoded).map_err(|_| StoreError::InvalidRecord)?,
            };
            let json = json_record(&cache).map_err(|_| StoreError::InvalidRecord)?;
            tx.execute("INSERT INTO meta(key,value) VALUES($1,$2) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                &[&query_key(&scope.world, &scope.actor)?,&json]).await?;
            if !live() { return Err(StoreError::StaleCut); }
            Ok(())
        })).await
    }

    pub(crate) async fn semantic_due(
        &self,
        scope: Arc<SemanticScope>,
        after: Option<String>,
    ) -> StoreResult<(Vec<String>, ByteReservation)> {
        let budget = self.budget.clone();
        self.read_operational(move |tx| Box::pin(async move {
            if !scope.current(tx).await? { return Err(StoreError::StaleCut); }
            let (_wire, rows) = admitted_query(tx,
                "SELECT DISTINCT actor_id COLLATE \"C\" FROM memory_index_queue WHERE world_id=$1 AND model=$2 \
                 AND dimensions=$3 AND ($4::text IS NULL OR actor_id COLLATE \"C\">$4) ORDER BY 1 LIMIT 64",
                &[&scope.world, &scope.model, &scope.dimensions, &after], &budget,
            ).await?;
            let bytes = rows.iter().try_fold(0usize, |n, row| {
                n.checked_add(2 * size_of::<String>() + row.try_get::<_, &str>(0)?.len() * 2)
                    .ok_or(StoreError::Capacity)
            })?;
            let custody = budget.reserve(bytes).map_err(|_| StoreError::Capacity)?;
            let actors = rows.iter().map(|row| row.try_get(0)).collect::<Result<Vec<_>, _>>()?;
            Ok((actors, custody))
        })).await
    }

    /// Write only current vectors and their cache records using the existing
    /// derived-account budget. Invalid or withdrawn batches retain their claim.
    pub(crate) async fn publish_semantic(
        &self,
        claim: Arc<SemanticClaim>,
        request: String,
        embeddings: Arc<Embeddings>,
        live: impl Fn() -> bool + Send + Sync + 'static,
    ) -> Result<(), CommitError> {
        let budget = self.budget.clone();
        if embeddings.values.len() != claim.sources.len() {
            return Err(CommitError::RolledBack(StoreError::InvalidRecord));
        }
        self.operational(move |tx| Box::pin(async move {
            if !live() || !claim.current(tx).await? { return Err(StoreError::StaleCut); }
            let scope = &claim.scope;
            let mut available = usize::try_from(scope.available(tx).await?).map_err(|_| StoreError::Capacity)?;
            let mut admission = budget.reserve(512 + claim.sources.len() * 160).map_err(|_| StoreError::Capacity)?;
            #[derive(Serialize)]
            struct Row<'a> { id: &'a str, revision: &'a str, embedding: String, method: bool }
            let mut rows = Vec::new();
            for (source, vector) in claim.sources.iter().zip(&embeddings.values) {
                let bytes = json_record_len(vector).map_err(|_| StoreError::InvalidRecord)?;
                let common = scope.world.len() + scope.actor.len() + source.id().len() + scope.model.len() + source.family().len() + 256;
                let required = if source.is_method() {
                    common + source.revision().len() + scope.generation.len() + 4 * vector.len() + 16
                } else {
                    2 * common + 2 * source.revision().len() + scope.generation.len() + bytes + 4 * vector.len() + 16
                };
                if required > available { continue; }
                available -= required;
                admission.resize(admission.bytes().checked_add(bytes.checked_mul(8).ok_or(StoreError::Capacity)?).ok_or(StoreError::Capacity)?)
                    .map_err(|_| StoreError::Capacity)?;
                rows.push(Row { id: source.id(), revision: source.revision(), embedding: json_record(vector).map_err(|_| StoreError::InvalidRecord)?, method: source.is_method() });
            }
            if !live() { return Err(StoreError::StaleCut); }
            if !rows.is_empty() {
                let wire = json_record(&rows).map_err(|_| StoreError::InvalidRecord)?;
                tx.execute(
                    "INSERT INTO memory_vector_cache \
                     SELECT $1,$2,s.id,s.revision,$4,$5,s.embedding \
                     FROM jsonb_to_recordset($6::text::jsonb) AS s(id text,revision text,embedding text,method boolean) \
                     WHERE $3::text=(SELECT generation FROM world_head WHERE id=1) AND NOT s.method ON CONFLICT DO NOTHING",
                    &[&scope.world,&scope.actor,&scope.generation,&scope.model,&scope.dimensions,&wire],
                ).await?;
                tx.execute(
                    "INSERT INTO memory_vectors \
                     SELECT $1,$2,$3,s.id,s.revision,$4,$5,s.embedding::public.vector,CASE WHEN s.method THEN 'method' ELSE 'personal' END \
                     FROM jsonb_to_recordset($6::text::jsonb) AS s(id text,revision text,embedding text,method boolean) \
                     ON CONFLICT(world_id,actor_id,source_id,model,dimensions,source_family) DO UPDATE \
                     SET generation=excluded.generation,source_revision=excluded.source_revision,embedding=excluded.embedding",
                    &[&scope.world,&scope.actor,&scope.generation,&scope.model,&scope.dimensions,&wire],
                ).await?;
            }
            tx.execute(
                "UPDATE memory_index_attempts SET state='completed' WHERE world_id=$1 AND actor_id=$2 AND generation=$3 \
                 AND model=$4 AND dimensions=$5 AND request_id=$6",
                 &[&scope.world,&scope.actor,&scope.generation,&scope.model,&scope.dimensions,&request],
            ).await?;
            if !live() { return Err(StoreError::StaleCut); }
            Ok(())
        })).await
    }

    /// Register the authored actor/model scope only when that roster changes.
    /// Further source acceptance updates the same existing pending index.
    pub(crate) async fn register_semantic(
        &self,
        scope: Arc<SemanticScope>,
    ) -> Result<(), CommitError> {
        self.operational(move |tx| Box::pin(async move {
            if !scope.current(tx).await? { return Err(StoreError::StaleCut); }
            let args: &[&(dyn tokio_postgres::types::ToSql + Sync)] = &[
                &scope.world, &scope.actor, &scope.model, &scope.dimensions,
            ];
            tx.execute("DELETE FROM memory_index_queue WHERE world_id=$1 AND actor_id=$2 AND (model<>$3 OR dimensions<>$4)",args).await?;
            tx.execute("DELETE FROM memory_index_models WHERE world_id=$1 AND actor_id=$2 AND (model<>$3 OR dimensions<>$4)",args).await?;
            let registered = tx.execute("INSERT INTO memory_index_models VALUES ($1,$2,$3,$4) ON CONFLICT DO NOTHING", args).await?;
            if registered == 0 || scope.hard_bytes == 0 { return Ok(()); }
            let available = sql_ordinal(scope.available(tx).await?)?;
            tx.execute(
                "WITH pending AS MATERIALIZED (\
                   SELECT r.world_id,r.actor_id,r.id,r.revision,r.importance,r.at,\
                   sum(octet_length(r.world_id)+octet_length(r.actor_id)+octet_length(r.id)+octet_length(r.revision)+octet_length($3)+octet_length('personal')+256) \
                     OVER (ORDER BY r.importance DESC,r.at DESC,r.id) AS through_bytes \
                   FROM recall_sources r WHERE r.world_id=$1 AND r.actor_id=$2 AND r.eligible=1 \
                   AND NOT EXISTS(SELECT 1 FROM memory_vectors v WHERE (v.world_id,v.actor_id,v.source_id,v.source_revision,v.model,v.dimensions)=\
                     (r.world_id,r.actor_id,r.id,r.revision,$3,$4) AND v.source_family='personal') \
                   AND NOT EXISTS(SELECT 1 FROM memory_index_attempts a WHERE (a.world_id,a.actor_id,a.source_id,a.source_revision,a.model,a.dimensions)=\
                     (r.world_id,r.actor_id,r.id,r.revision,$3,$4) AND a.source_family='personal')) \
                 INSERT INTO memory_index_queue SELECT world_id,actor_id,id,revision,$3,$4,importance,at,'personal' FROM pending \
                 WHERE through_bytes<=$5 ON CONFLICT DO NOTHING",
                &[&scope.world,&scope.actor,&scope.model,&scope.dimensions,&available],
            ).await?;
            Ok(())
        })).await
    }

    pub(crate) async fn pending_semantic(
        &self,
        scope: Arc<SemanticScope>,
        prefer_methods: bool,
    ) -> StoreResult<SemanticPending> {
        let budget = self.budget.clone();
        self.read_operational(move |tx| Box::pin(async move {
            if !scope.current(tx).await? { return Err(StoreError::StaleCut); }
            let (_wire, rows) = admitted_query(tx,
                "WITH method_page AS MATERIALIZED (\
                   SELECT q.source_id AS id,'method' AS source_kind,q.source_revision AS revision,q.importance,q.at \
                   FROM memory_index_queue q \
                   WHERE q.world_id=$1 AND q.actor_id=$2 AND q.model=$3 AND q.dimensions=$4 AND q.source_family='method' \
                   ORDER BY q.importance DESC,q.at DESC,q.source_id LIMIT $5), \
                 memory_page AS MATERIALIZED (\
                   SELECT r.id,r.source_kind,r.revision,q.importance,q.at FROM memory_index_queue q JOIN recall_sources r \
                   ON r.world_id=q.world_id AND r.actor_id=q.actor_id AND r.id=q.source_id AND r.revision=q.source_revision \
                   WHERE q.world_id=$1 AND q.actor_id=$2 AND q.model=$3 AND q.dimensions=$4 AND r.eligible=1 AND q.source_family='personal' \
                   ORDER BY q.importance DESC,q.at DESC,q.source_id LIMIT $5) \
                 SELECT id,source_kind,revision FROM (\
                   SELECT * FROM method_page WHERE $6 OR NOT EXISTS(SELECT 1 FROM memory_page) UNION ALL \
                   SELECT * FROM memory_page WHERE NOT $6 OR NOT EXISTS(SELECT 1 FROM method_page)) pages \
                 ORDER BY importance DESC,at DESC,id",
                &[&scope.world,&scope.actor,&scope.model,&scope.dimensions,&PAGE,&prefer_methods],&budget).await?;
            let bytes = rows.iter().try_fold(512usize, |n, row| {
                let id: &str = row.try_get(0)?;
                let revision: &str = row.try_get(2)?;
                n.checked_add(size_of::<SemanticSource>() + 4 * id.len() + revision.len()).ok_or(StoreError::Capacity)
            })?;
            let custody = budget.reserve(bytes).map_err(|_| StoreError::Capacity)?;
            let mut sources = Vec::with_capacity(rows.len());
            for row in rows {
                let kind: &str = row.try_get(1)?;
                let id: String = row.try_get(0)?;
                let revision: String = row.try_get(2)?;
                let source = if kind == "method" {
                    let tuple: [String; 2] = serde_json::from_str(id.strip_prefix(METHOD_PREFIX).ok_or(StoreError::InvalidRecord)?)
                        .map_err(|_| StoreError::InvalidRecord)?;
                    let [generation, method] = tuple;
                    if generation != scope.generation { return Err(StoreError::StaleCut); }
                    SemanticSource::Method { id, reference: LearnedMethodRef { method, revision } }
                } else {
                    let source = PersonalSourceRef {
                        id,
                        kind: match kind {
                            "awareness" => PersonalSourceKind::Awareness,
                            "memory" => PersonalSourceKind::Memory,
                            "summary" => PersonalSourceKind::Summary,
                            _ => return Err(StoreError::InvalidRecord),
                        },
                        revision,
                    };
                    if !source.validate() { return Err(StoreError::InvalidRecord); }
                    SemanticSource::Personal(source)
                };
                // Use the same ordered queue, claims and spending for both
                // source families.
                sources.push(source);
            }
            Ok(SemanticPending { sources, custody })
        })).await
    }

    fn acquisition_owner(&self, actor: &str) -> StoreResult<(String, ByteReservation)> {
        let path = ["world", "actionExperience", "acquisitions", actor];
        let bytes = json_record_len(&path).map_err(|_| StoreError::InvalidRecord)?;
        let custody = self.budget.reserve(64 + 2 * bytes).map_err(|_| StoreError::Capacity)?;
        Ok((json_record(&path).map_err(|_| StoreError::InvalidRecord)?, custody))
    }

    // On startup or definition changes, page the existing (world_id, id)
    // primary key directly. A normal wake reads only changed acquisitions.
    // Both branches must advance by the same encoded owner key, not its slot.
    pub(crate) async fn changed_method_actors(
        &self,
        scope: Arc<SemanticScope>,
        from: i64,
        through: i64,
        after: Option<String>,
    ) -> StoreResult<(Vec<String>, ByteReservation)> {
        let budget = self.budget.clone();
        let (after, _cursor) = match after {
            Some(actor) => {
                let (id, custody) = self.acquisition_owner(&actor)?;
                (id, Some(custody))
            }
            None => (String::new(), None),
        };
        self.read_operational(move |tx| Box::pin(async move {
            if !scope.current(tx).await? { return Err(StoreError::StaleCut); }
            let (_wire, rows) = admitted_query(tx,
                "WITH changed_definitions AS MATERIALIZED (SELECT $2::bigint < 0 OR \
                   EXISTS(SELECT 1 FROM world_manifest WHERE world_id=$1 AND revision>$2 AND revision<=$3) OR \
                   EXISTS(SELECT 1 FROM definition_items WHERE world_id=$1 AND revision>$2 AND revision<=$3) OR \
                   EXISTS(SELECT 1 FROM definition_recipes WHERE world_id=$1 AND revision>$2 AND revision<=$3) AS changed), \
                 page AS (\
                   (SELECT id, slot FROM activity_acquisitions_owners \
                    WHERE world_id=$1 AND id>$4 AND (SELECT changed FROM changed_definitions) ORDER BY id LIMIT 64) \
                   UNION ALL \
                   (SELECT o.id, o.slot FROM (SELECT DISTINCT parent_id FROM activity_acquisitions \
                      WHERE world_id=$1 AND revision>$2 AND revision<=$3 AND parent_id>$4 \
                      AND NOT (SELECT changed FROM changed_definitions) ORDER BY parent_id LIMIT 64) c \
                    JOIN activity_acquisitions_owners o ON o.world_id=$1 AND o.id=c.parent_id)) \
                 SELECT slot FROM page ORDER BY id",
                &[&scope.world, &from, &through, &after], &budget).await?;
            let bytes = rows.iter().try_fold(0usize, |n, row| {
                n.checked_add(2 * size_of::<String>() + row.try_get::<_, &str>(0)?.len() * 2)
                    .ok_or(StoreError::Capacity)
            })?;
            let custody = budget.reserve(bytes).map_err(|_| StoreError::Capacity)?;
            let actors = rows.iter().map(|row| row.try_get(0)).collect::<Result<Vec<_>, _>>()?;
            Ok((actors, custody))
        })).await
    }

    /// Reconcile one actor's native, permitted, size-admitted meanings with
    /// the existing shared queue. No descriptions are stored in SQL.
    pub(crate) async fn sync_methods(
        &self,
        scope: Arc<SemanticScope>,
        before_read: i64,
        pins: String,
        _custody: ByteReservation,
    ) -> Result<(), CommitError> {
        let (owner, _owner) = self.acquisition_owner(&scope.actor).map_err(CommitError::RolledBack)?;
        self.operational(move |tx| Box::pin(async move {
            if !scope.current(tx).await? { return Err(StoreError::StaleCut); }
            // The native capture may have been overtaken by a protected edit.
            // Fence the affected acquisition rows, not unrelated world saves,
            // so an old queue reconciliation cannot undo atomic revocation.
            if tx.query_one(
                "SELECT EXISTS(SELECT 1 FROM activity_acquisitions \
                 WHERE world_id=$1 AND parent_id=$2 AND revision>$3)",
                &[&scope.world, &owner, &before_read],
            ).await?.try_get::<_, bool>(0)? {
                return Err(StoreError::StaleCut);
            }
            let args: &[&(dyn tokio_postgres::types::ToSql + Sync)] = &[&scope.world,&scope.actor,&pins];
            for table in ["memory_index_queue", "memory_vectors"] {
                tx.execute(&format!(
                    "DELETE FROM {table} t WHERE t.world_id=$1 AND t.actor_id=$2 AND t.source_family='method' \
                     AND NOT EXISTS(SELECT 1 FROM jsonb_to_recordset($3::text::jsonb) AS s(id text,revision text) \
                      WHERE s.id=t.source_id AND s.revision=t.source_revision)"
                ), args).await?;
            }
            let available = sql_ordinal(scope.available(tx).await?)?;
            tx.execute(
                "WITH wanted AS MATERIALIZED (\
                   SELECT s.id,s.revision,sum(octet_length(s.id)+octet_length(s.revision)+octet_length($1)+octet_length($2)+octet_length($3)+octet_length('method')+256) \
                   OVER (ORDER BY s.id) AS through_bytes \
                   FROM jsonb_to_recordset($5::text::jsonb) AS s(id text,revision text) \
                   WHERE NOT EXISTS(SELECT 1 FROM memory_vectors v WHERE v.world_id=$1 AND v.actor_id=$2 \
                      AND v.source_id=s.id AND v.source_revision=s.revision AND v.model=$3 AND v.dimensions=$4 AND v.source_family='method') \
                   AND NOT EXISTS(SELECT 1 FROM memory_index_attempts a WHERE a.world_id=$1 AND a.actor_id=$2 \
                      AND a.source_id=s.id AND a.source_revision=s.revision AND a.model=$3 AND a.dimensions=$4 AND a.source_family='method') \
                   AND NOT EXISTS(SELECT 1 FROM memory_index_queue q WHERE q.world_id=$1 AND q.actor_id=$2 \
                      AND q.source_id=s.id AND q.source_revision=s.revision AND q.model=$3 AND q.dimensions=$4 AND q.source_family='method')) \
                 INSERT INTO memory_index_queue SELECT $1,$2,id,revision,$3,$4,0,0,'method' FROM wanted \
                 WHERE through_bytes<=$6 ON CONFLICT DO NOTHING",
                &[&scope.world,&scope.actor,&scope.model,&scope.dimensions,&pins,&available],
            ).await?;
            Ok(())
        })).await
    }
}
