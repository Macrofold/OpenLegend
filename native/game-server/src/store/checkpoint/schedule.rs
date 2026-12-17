//! Explicit file operations share one writer and a bounded Create queue.

use super::{CheckpointSummary, MetadataKind, capture::{CaptureCut, CaptureError}};
use crate::live_save::{CheckpointTicket, LiveSaves};
use crate::store::{Store, StoreError};
use crate::world::WorldError;
use std::path::PathBuf;
use std::sync::{
    Arc, Mutex as ManualLock,
    atomic::{AtomicBool, Ordering},
};
use tokio::sync::{Mutex, watch};
use tokio_util::task::{TaskTracker, task_tracker::TaskTrackerToken};
use uuid::Uuid;

mod operator;
pub(crate) use operator::CreationReceipt;

pub(crate) struct CheckpointSchedule {
    store: Arc<Store>,
    saves: Arc<LiveSaves>,
    world: String,
    directory: PathBuf,
    pub(crate) file_limit: usize,
    tasks: TaskTracker,
    failed: AtomicBool,
    slot: Mutex<()>,
    manual: ManualLock<ManualQueue>,
    undurable_failure: ManualLock<Option<operator::Failure>>,
}

type ManualOutcome = Result<CheckpointSummary, Arc<CaptureError>>;

struct ManualRequest {
    kind: MetadataKind,
    id: Uuid,
    label: String,
    outcome: watch::Receiver<Option<ManualOutcome>>,
}

#[derive(Default)]
struct ManualQueue {
    running: Option<ManualRequest>,
    waiting: Option<ManualRequest>,
}

pub(crate) struct FileWork {
    owner: Arc<CheckpointSchedule>,
    _token: TaskTrackerToken,
}

impl Drop for FileWork {
    fn drop(&mut self) {
        if std::thread::panicking() {
            self.owner.failed.store(true, Ordering::Release);
        }
    }
}

impl CheckpointSchedule {
    /// Register before spawning. A disconnected HTTP subscriber must not let
    /// replacement overtake a private file operation or its final SQL write.
    pub(crate) fn admit(self: &Arc<Self>) -> Result<FileWork, CaptureError> {
        let token = self.tasks.token();
        // Count the token before checking the limit. Even if the HTTP slot
        // is released on disconnect, the job counts until its last file or
        // SQL operation finishes. Excess contenders never join the queue.
        if self.tasks.is_closed() || self.tasks.len() > self.file_limit {
            return Err(CaptureError::Busy);
        }
        Ok(FileWork { owner: self.clone(), _token: token })
    }

    pub(crate) async fn drain(&self) -> Result<(), &'static str> {
        self.tasks.close();
        self.tasks.wait().await;
        if self.failed.load(Ordering::Acquire) {
            return Err("A checkpoint task failed during publication");
        }
        Ok(())
    }

    /// Keep a named file stable through an explicit private transfer. No world
    /// turn is held while the checksum or filesystem copy is in progress.
    pub(crate) async fn hold_files(&self) -> (tokio::sync::MutexGuard<'_, ()>, &std::path::Path) {
        (self.slot.lock().await, &self.directory)
    }

    pub(crate) fn new(
        store: Arc<Store>,
        saves: Arc<LiveSaves>,
        world: String,
        directory: PathBuf,
        file_limit: usize,
    ) -> Self {
        Self {
            store,
            saves,
            world,
            directory,
            file_limit,
            tasks: TaskTracker::new(),
            failed: AtomicBool::new(false),
            slot: Mutex::new(()),
            manual: ManualLock::new(ManualQueue::default()),
            undurable_failure: ManualLock::new(None),
        }
    }

    /// At most one Create can wait behind the file writer. Recheck the
    /// caller when the durable snapshot is pinned and before publication.
    pub(crate) async fn manual_checkpoint(
        self: &Arc<Self>,
        id: Uuid,
        label: String,
        kind: MetadataKind,
        validate: impl Fn() -> Result<(), WorldError> + Send + Sync + 'static,
    ) -> ManualOutcome {
        if label.is_empty() || label.encode_utf16().count() > 80 {
            return Err(Arc::new(StoreError::InvalidRecord.into()));
        }
        validate().map_err(|error| Arc::new(error.into()))?;
        let (mut result, start) = {
            let mut manual = self
                .manual
                .lock()
                .map_err(|_| Arc::new(CaptureError::Format))?;
            if let Some(prior) = manual
                .running
                .as_ref()
                .into_iter()
                .chain(&manual.waiting)
                .find(|request| request.id == id)
            {
                if prior.label != label || prior.kind != kind {
                    return Err(Arc::new(CaptureError::Conflict));
                }
                (prior.outcome.clone(), None)
            } else {
                if manual.waiting.is_some() {
                    return Err(Arc::new(CaptureError::Busy));
                }
                let work = self.admit().map_err(Arc::new)?;
                let (done, outcome) = watch::channel(None);
                manual.waiting = Some(ManualRequest {
                    kind,
                    id,
                    label: label.clone(),
                    outcome: outcome.clone(),
                });
                (outcome, Some((done, work)))
            }
        };
        if let Some((done, work)) = start {
            let schedule = self.clone();
            // The admitted operation outlives its HTTP subscribers. The same
            // ID receives the original outcome while it is waiting or running.
            tokio::spawn(async move {
                let _work = work;
                let ticket = schedule.saves.checkpoint_ticket().await;
                let slot = schedule.slot.lock().await;
                if let Ok(mut manual) = schedule.manual.lock() {
                    manual.running = manual.waiting.take();
                } else {
                    done.send_replace(Some(Err(Arc::new(CaptureError::Format))));
                    return;
                }
                let result = schedule.capture_manual(id, label, kind, ticket, &validate).await;
                if let Err(error) = &result
                    && !matches!(error, CaptureError::Busy | CaptureError::Conflict)
                    && !matches!(error, CaptureError::World(reason)
                        if matches!(reason, WorldError::Access(_)) || reason.is_admission_refusal())
                {
                    schedule
                        .record_failure(MetadataKind::Manual, "Manual checkpoint failed", error)
                        .await;
                }
                done.send_replace(Some(result.map_err(Arc::new)));
                if let Ok(mut manual) = schedule.manual.lock() {
                    manual.running = None;
                }
                drop(slot);
            });
        }
        let completed = result
            .wait_for(Option::is_some)
            .await
            .map_err(|_| Arc::new(CaptureError::Format))?;
        completed
            .as_ref()
            .expect("completed manual checkpoint")
            .clone()
    }

    async fn capture_manual(
        &self,
        id: Uuid,
        label: String,
        kind: MetadataKind,
        ticket: Result<CheckpointTicket, WorldError>,
        validate: impl Fn() -> Result<(), WorldError> + Sync,
    ) -> Result<CheckpointSummary, CaptureError> {
        validate()?;
        if let Some(point) = self.existing(id, label.clone(), kind).await? {
            return Ok(point);
        }
        self.store.capture_local_checkpoint(
            CaptureCut::Requested(&self.saves, ticket?),
            self.directory.clone(),
            None,
            &self.world,
            id.to_string(),
            kind,
            label,
            validate,
        ).await.map(CheckpointSummary::from)
    }

    /// Caller owns the file lease. Verify one immutable publication off
    /// the async executor and recover its original holds without a scan.
    async fn existing(
        &self,
        id: Uuid,
        label: String,
        kind: MetadataKind,
    ) -> Result<Option<CheckpointSummary>, CaptureError> {
        let root = self.directory.clone();
        let world = self.world.clone();
        let store = self.store.clone();
        let point = tokio::task::spawn_blocking(move || {
            let _custody = store.budget.reserve(super::FILE_BUFFER + super::METADATA)
                .map_err(|_| StoreError::Capacity)?;
            super::catalog::verify_repeated_manual(
                &root, &world, &id.to_string(), &label, kind, &store,
            )
        }).await.map_err(|_| CaptureError::Format)??;
        let Some(point) = point else { return Ok(None) };
        let revision = point.revision.ok_or(StoreError::InvalidRecord)?;
        if point.lab_namespace != self.store.scenario_namespace()
            || self.store.pre_load_file(&self.world).await?.as_ref() == Some(&point.id)
        {
            return Err(CaptureError::Conflict);
        }
        self.store.reconcile_checkpoint_assets(&self.world, &point.id, revision).await?;
        Ok(Some(point.into()))
    }

    async fn record_failure(
        &self,
        kind: MetadataKind,
        stage: &str,
        error: &impl std::fmt::Display,
    ) {
        let message = format!("{stage}. {error}.");
        let failure = operator::Failure::new(kind, message.clone());
        let saved = self
            .store
            .record_checkpoint_failure(&self.world, &failure)
            .await
            .is_ok();
        if let Ok(mut undurable) = self.undurable_failure.lock() {
            *undurable = (!saved).then(|| failure.undurable());
        }
        if !saved {
            eprintln!("{message}");
        }
    }
}
