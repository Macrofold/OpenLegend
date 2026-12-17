//! The checkpoint panel consumes only file summaries and operational policy.
//! No gameplay rows or checkpoint contents go to an HTTP response.

use super::{CheckpointSchedule, Uuid};
use crate::store::{
    CommitError, Store, StoreError, StoreResult,
    checkpoint::{CaptureError, CheckpointCursor, MetadataKind, catalog},
};
use crate::world::WorldError;
use openlegend_simulation::host::ByteReservation;
use serde::{Deserialize, Serialize};
use std::sync::Arc;
use tokio_postgres::GenericClient;

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct CheckpointListing {
    ok: bool,
    saves: Vec<catalog::CheckpointSummary>,
    status: CheckpointStatus,
    #[serde(skip_serializing_if = "Option::is_none")]
    next: Option<CheckpointCursor>,
    #[serde(skip)]
    _custody: ByteReservation,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct CheckpointStatus {
    saving: bool,
    pending_manual: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    failure: Option<Failure>,
    unavailable_saves: usize,
    storage_bytes: u64,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Failure {
    id: Uuid,
    at: String,
    kind: MetadataKind,
    message: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    acknowledged_at: Option<String>,
}

const DAMAGED_FAILURE: Uuid = Uuid::from_u128(0x00000000_0000_4000_8000_00000000dead);

#[derive(Clone, Copy, Serialize)]
#[serde(rename_all = "kebab-case")]
pub(crate) enum CreationReceipt {
    Pending,
    Resolved,
    Unknown,
}

impl Failure {
    pub(super) fn new(kind: MetadataKind, message: String) -> Self {
        Self {
            id: Uuid::new_v4(),
            at: now(),
            kind,
            message: message.chars().take(500).collect(),
            acknowledged_at: None,
        }
    }

    fn valid(&self) -> bool {
        !self.message.is_empty()
            && self.message.encode_utf16().count() <= 500
            && chrono::DateTime::parse_from_rfc3339(&self.at).is_ok()
            && self
                .acknowledged_at
                .as_ref()
                .is_none_or(|at| chrono::DateTime::parse_from_rfc3339(at).is_ok())
    }

    pub(super) fn undurable(mut self) -> Self {
        self.message = format!(
            "{} (This failure could not be saved and will disappear on restart.)",
            self.message
        )
        .chars()
        .take(500)
        .collect();
        self
    }

    fn damaged() -> Self {
        Self {
            id: DAMAGED_FAILURE,
            at: "1970-01-01T00:00:00.000Z".to_owned(),
            kind: MetadataKind::Manual,
            message: "The stored checkpoint failure record is unreadable. Acknowledge to clear it."
                .to_owned(),
            acknowledged_at: None,
        }
    }
}

impl CheckpointSchedule {
    /// Inspect a retained creation without starting another capture. A
    /// resolved file has the requested identity and its original digest.
    pub(crate) async fn creation_receipt(
        self: &Arc<Self>,
        id: Uuid,
        label: String,
        kind: MetadataKind,
    ) -> Result<(CreationReceipt, Option<catalog::CheckpointSummary>), CaptureError> {
        {
            let queue = self.manual.lock().map_err(|_| CaptureError::Format)?;
            if let Some(prior) = queue
                .running
                .as_ref()
                .into_iter()
                .chain(&queue.waiting)
                .find(|request| request.id == id)
            {
                return if prior.label == label && prior.kind == kind {
                    Ok((CreationReceipt::Pending, None))
                } else {
                    Err(CaptureError::Conflict)
                };
            }
        }
        let work = self.admit()?;
        // A disconnected read can leave a blocking hash running. The task
        // owns the lease until that hash and any promotion have both settled.
        tokio::spawn(async move {
            let owner = &work.owner;
            let _lease = owner.slot.try_lock().map_err(|_| CaptureError::Busy)?;
            Ok(match owner.existing(id, label, kind).await {
                Ok(Some(point)) => (CreationReceipt::Resolved, Some(point)),
                Ok(None) | Err(CaptureError::Damaged) => (CreationReceipt::Unknown, None),
                Err(error) => return Err(error),
            })
        }).await.map_err(|_| CaptureError::Format)?
    }

    pub(crate) async fn authorized_source(
        self: &Arc<Self>,
        scope: &crate::authority::AuthorizedScope,
        slot: &str,
    ) -> Result<crate::authority::AuthorizedScope, crate::authority::AccessError> {
        use crate::authority::AccessError;
        let Some(host) = scope.lab_permit() else { return Ok(scope.clone()) };
        let id = if slot == super::super::pre_load::ID {
            self.store.pre_load_file(&self.world).await?.ok_or(AccessError::Changed)?
        } else {
            Uuid::parse_str(slot).map_err(|_| AccessError::Changed)?.to_string()
        };
        let dir = self.directory.join(&id);
        let work = self.admit().map_err(|_| AccessError::Busy)?;
        let source = tokio::task::spawn_blocking(move || {
            work.owner.store.scenario_origin(&dir, &work.owner.world, &id)
        })
        .await
        .map_err(|_| AccessError::Availability)??;
        Ok(scope.for_lab_source(host.for_source(source.as_ref()).await?))
    }

    /// Scan metadata for one authorized page. Keep its byte custody through encoding.
    pub(crate) async fn catalog(
        self: &Arc<Self>,
        before: Option<CheckpointCursor>,
        source: Option<crate::lab::Proof>,
    ) -> Result<CheckpointListing, CaptureError> {
        let (protected, damaged_pointer) = match self.store.pre_load_file(&self.world).await {
            Ok(pointer) => (pointer, false),
            Err(StoreError::InvalidRecord) => (None, true),
            Err(error) => return Err(error.into()),
        };
        let work = self.admit()?;
        let (catalog, custody) = tokio::task::spawn_blocking(move || {
            let schedule = &work.owner;
            let store = &schedule.store;
            let custody = store
                .budget
                .reserve(catalog::LIST_WORKSPACE)
                .map_err(|_| StoreError::Capacity)?;
            Ok::<_, CaptureError>((
                catalog::list(
                    &schedule.directory,
                    &schedule.world,
                    before.as_ref(),
                    &store.schema.checkpoint,
                    protected.as_deref(),
                    store.scenario_namespace(),
                    source.as_ref(),
                )?,
                custody,
            ))
        })
        .await
        .map_err(|_| CaptureError::Format)??;
        let pending_manual = self
            .manual
            .lock()
            .map_err(|_| CaptureError::Format)?
            .waiting
            .is_some();
        let undurable = self
            .undurable_failure
            .lock()
            .map_err(|_| CaptureError::Format)?
            .clone();
        let failure = match undurable {
            Some(failure) => Some(failure),
            None => self.store.checkpoint_failure(&self.world).await?,
        };
        let status = CheckpointStatus {
            saving: self.slot.try_lock().is_err(),
            pending_manual,
            failure: failure.filter(|failure| failure.acknowledged_at.is_none()),
            unavailable_saves: catalog.unavailable + usize::from(damaged_pointer),
            storage_bytes: catalog.bytes,
        };
        Ok(CheckpointListing {
            ok: true,
            saves: catalog.saves,
            status,
            next: catalog.next,
            _custody: custody,
        })
    }

    pub(crate) async fn delete_pre_load(
        self: &Arc<Self>,
        authorize: impl Fn() -> Result<(), WorldError> + Send + Sync + 'static,
    ) -> Result<(), CaptureError> {
        let schedule = self.clone();
        let work = self.admit()?;
        tokio::spawn(async move {
            let _work = work;
            let _slot = schedule.slot.lock().await;
            let scope = &schedule.world;
            let id = schedule.store.pre_load_file(scope).await?;
            let writer = schedule.store.writer.lock().await;
            schedule.store.assert_write_admission()?;
            authorize()?;
            writer.client.execute(
                "DELETE FROM game_saves WHERE world_id=$1 AND id=$2",
                &[&scope, &super::super::pre_load::ID],
            ).await?;
            drop(writer);
            if let Some(id) = id {
                schedule.store.remove_pre_load_file(&schedule.directory, scope, &id).await?;
            }
            Ok(())
        }).await.map_err(|_| CaptureError::Format)?
    }

    /// A delete joins an already running publication and competes for the
    /// same slot. A waiting create keeps its place and refuses this deletion.
    pub(crate) async fn delete(
        self: &Arc<Self>,
        id: Uuid,
        authorize: impl Fn() -> Result<(), WorldError> + Send + Sync + 'static,
    ) -> Result<(), CaptureError> {
        authorize()?;
        self.refuse_waiting_delete(id)?;
        let schedule = Arc::clone(self);
        let work = self.admit()?;
        tokio::spawn(async move {
            let _work = work;
            let _slot = schedule.slot.lock().await;
            schedule.refuse_waiting_delete(id)?;
            let id = id.to_string();
            let world = schedule.world.clone();
            // The pointer protects the predecessor even if its manifest is damaged.
            if schedule.store.pre_load_file(&world).await?.as_deref() == Some(id.as_str()) {
                return Err(CaptureError::Conflict);
            }
            let namespace = schedule.store.scenario_namespace();
            if namespace.is_some() {
                // A manual restore pins its active source in the same transaction as
                // the new timeline. A retained run takes over that pin before the
                // timeline can change.
                let candidate = id.clone();
                let pinned = schedule.store.read_operational(move |tx| Box::pin(async move {
                    Ok(tx.query_one(
                        "SELECT EXISTS (SELECT 1 FROM meta p JOIN meta r ON r.key=(p.value::jsonb->>0)
                             WHERE p.key='integration:current-load-request' AND r.value::jsonb->>'saveId'=$1)
                         OR EXISTS (SELECT 1 FROM cognition_lab.retained_runs
                             WHERE source_checksum IS NOT NULL AND summary::jsonb->>'originId'=$1)",
                        &[&candidate],
                    ).await?.try_get::<_,bool>(0)?)
                })).await?;
                if pinned { return Err(CaptureError::Referenced); }
            }
            let root = schedule.directory.clone();
            let remove = id.clone();
            let authorize = Arc::new(authorize);
            let check = authorize.clone();
            tokio::task::spawn_blocking(move || {
                catalog::delete(&root, &world, &remove, namespace, || check())
            })
            .await
            .map_err(|_| CaptureError::Format)??;
            let result = schedule
                .store
                .release_checkpoint_assets(&schedule.world, &id, false)
                .await;
            drop(authorize);
            result.map_err(Into::into)
        })
        .await
        .map_err(|_| CaptureError::Format)?
    }

    fn refuse_waiting_delete(&self, id: Uuid) -> Result<(), CaptureError> {
        let queue = self.manual.lock().map_err(|_| CaptureError::Format)?;
        if queue
            .waiting
            .as_ref()
            .is_some_and(|request| request.id == id)
        {
            return Err(CaptureError::Busy);
        }
        Ok(())
    }

    /// Return the outstanding notice from the same transaction, including a
    /// replacement or a stored notice uncovered by clearing a memory-only one.
    pub(crate) async fn acknowledge(
        self: &Arc<Self>,
        id: Uuid,
        authorize: impl Fn() -> Result<(), WorldError> + Send + Sync + 'static,
    ) -> Result<(bool, Option<Failure>), CaptureError> {
        authorize()?;
        let schedule = self.clone();
        let work = self.admit()?;
        tokio::spawn(async move {
            let _work = work;
            let key = format!("checkpoint:failure:{}", schedule.world);
            let authorize = Arc::new(authorize);
            let check = authorize.clone();
            let (acknowledged, stored) = schedule
                .store
                .operational(move |tx| {
                    Box::pin(async move {
                        let current = read_failure(tx, &key).await?
                            .filter(|failure| failure.acknowledged_at.is_none());
                        let Some(mut failure) = current else {
                            return Ok((false, None));
                        };
                        if failure.id != id {
                            return Ok((false, Some(failure)));
                        }
                        check().map_err(|_| StoreError::StaleCut)?;
                        if id == DAMAGED_FAILURE {
                            tx.execute("DELETE FROM meta WHERE key=$1", &[&key]).await?;
                        } else {
                            failure.acknowledged_at = Some(now());
                            let payload = serde_json::to_string(&failure)
                                .map_err(|_| StoreError::InvalidRecord)?;
                            put(tx, &key, &payload).await?;
                        }
                        Ok((true, None))
                    })
                })
                .await
                .map_err(write_refusal)?;
            authorize()?;
            let mut memory = schedule
                .undurable_failure
                .lock()
                .map_err(|_| CaptureError::Format)?;
            if memory.as_ref().is_some_and(|failure| failure.id == id) {
                *memory = None;
                return Ok((true, stored));
            }
            Ok((acknowledged, memory.clone().or(stored)))
        })
        .await
        .map_err(|_| CaptureError::Format)?
    }
}

impl Store {
    async fn checkpoint_failure(&self, world: &str) -> StoreResult<Option<Failure>> {
        let reader = self.reader.lock().await;
        read_failure(&reader.client, &format!("checkpoint:failure:{world}")).await
    }

    pub(super) async fn record_checkpoint_failure(
        &self,
        world: &str,
        failure: &Failure,
    ) -> StoreResult<()> {
        let key = format!("checkpoint:failure:{world}");
        let value = serde_json::to_string(failure).map_err(|_| StoreError::InvalidRecord)?;
        let writer = self.writer.lock().await;
        self.assert_write_admission()?;
        put(&writer.client, &key, &value).await
    }
}

async fn read_failure(db: &impl GenericClient, key: &str) -> StoreResult<Option<Failure>> {
    let row = db.query_opt(
        "SELECT CASE WHEN octet_length(value)<=4096 THEN value ELSE '' END FROM meta WHERE key=$1",
        &[&key],
    ).await?;
    row.map(|row| {
        let value: &str = row.try_get(0)?;
        Ok(serde_json::from_str::<Failure>(value)
            .ok()
            .filter(Failure::valid)
            .unwrap_or_else(Failure::damaged))
    })
    .transpose()
}

async fn put(db: &impl GenericClient, key: &str, value: &str) -> StoreResult<()> {
    db.execute(
        "INSERT INTO meta VALUES ($1,$2) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        &[&key, &value],
    )
    .await?;
    Ok(())
}

fn write_refusal(error: CommitError) -> CaptureError {
    match error {
        CommitError::RolledBack(StoreError::StaleCut) => CaptureError::Conflict,
        other => CaptureError::World(WorldError::Commit(other)),
    }
}

fn now() -> String {
    chrono::Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Millis, true)
}
