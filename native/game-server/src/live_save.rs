//! Ordinary persistence keeps the exact detached native prefix and its
//! independently funded history and receipts through a confirmed SQL result.

use crate::{
    language::LanguageProvider,
    npc::schedule::{ScheduleInbox, ScheduleWake},
    store::{
        AdmittedJob, AdmittedReceipt, CommitError, GameplayReceipt, OrdinaryProjection,
        PreparedMemoryWrites, PreparedRecall, Store, StoreError,
        recall::consolidation::{ConsolidationCursorWrite, PendingConsolidation},
    },
    world::{HostedWorld, WorldError},
};
use indexmap::IndexMap;
use openlegend_simulation::{
    host::{ByteBudget, ByteReservation, CapacityError, map_storage},
    runtime::{
        NativeWorldSession, RuntimeError, RuntimeHistory, RuntimeHistoryCuts,
        RuntimePreparedProducts, RuntimeSave, RuntimeSaveAcknowledgement, RuntimeSaveRecall,
    },
};
use openlegend_world_host::pool::HostError;
use std::{
    collections::VecDeque,
    sync::{Arc, Mutex, atomic::{AtomicBool, Ordering}},
    time::Duration,
};
use tokio::{
    sync::{Mutex as AsyncMutex, Notify, OwnedRwLockReadGuard, RwLock, RwLockReadGuard, RwLockWriteGuard, watch},
    time::Instant,
};
#[cfg(feature = "profile-campaign")]
use crate::profile::reaction;

pub const SAVE_INTERVAL: Duration = Duration::from_secs(1);
const MAX_SAVE_AGE: Duration = Duration::from_secs(5);

pub struct AcceptedSaveInput {
    reply: Option<(String, String, String)>,
    speech: Option<crate::player_http::voices::Source>,
    through: u64,
    history: RuntimeHistory,
    receipt: Option<Arc<AdmittedReceipt>>,
    job: Option<Arc<AdmittedJob>>,
    memory_writes: Option<Arc<PreparedMemoryWrites>>,
    consolidation: Option<Arc<PendingConsolidation>>,
    wake: Option<ScheduleWake>,
    _custody: ByteReservation,
}

impl AcceptedSaveInput {
    pub(crate) fn through_cut(&self) -> u64 {
        self.through
    }

    pub(crate) fn aged_actor(&self) -> Option<&str> {
        self.history.aged_accounts().map(|aged| aged.actor.as_str())
    }
}

#[derive(Clone, Copy)]
struct IndexChanges {
    population: bool,
    methods: bool,
}

impl IndexChanges {
    fn from_rows(changes: &openlegend_simulation::records::ChangedRows) -> Self {
        Self {
            // Ordinary edits update existing minds. Only creation introduces
            // a new potential index owner within the same generation.
            population: changes.writes.get("mind_state")
                .is_some_and(|rows| rows.iter().any(|row| row.create)),
            methods: ["activity_acquisitions", "world_manifest", "definition_items", "definition_recipes"]
                .into_iter()
                .any(|table| changes.writes.contains_key(table) || changes.deletes.contains_key(table)),
        }
    }

    fn acknowledged(self, saves: &LiveSaves, recall: bool) {
        if self.population {
            saves.population_changed.store(true, Ordering::Release);
        }
        if recall {
            saves.signal_recall_change();
        } else if self.methods || self.population {
            saves.resume_semantic_index();
        }
    }
}

/// History and recall belonging to a protected gameplay candidate. Use
/// the ordinary writer and notify its workers only after the native ACK.
pub(crate) struct ProtectedGameplaySave {
    history: RuntimeHistory,
    eligibility: Option<RuntimeHistoryCuts>,
    recall: Option<PreparedRecall>,
    memory_writes: Option<Arc<PreparedMemoryWrites>>,
    recall_hard_bytes: i64,
    story_enqueued: AtomicBool,
    index_changes: IndexChanges,
}

impl ProtectedGameplaySave {
    pub(crate) fn prepare(
        product: &RuntimePreparedProducts<'_>,
        store: &Store,
        budget: &ByteBudget,
    ) -> Result<Self, RuntimeError> {
        product
            .prepare_protected_gameplay_save(budget, |history, eligibility, recall| {
                let memory_writes = OrdinaryProjection::validate_candidate(
                    store, product, product.changes(), &history, &[],
                )?;
                let recall_hard_bytes =
                    i64::try_from(recall.hard_bytes).map_err(|_| StoreError::Capacity)?;
                let recall = store.prepare_recall(recall)?;
                Ok::<_, StoreError>(Self {
                    history,
                    eligibility,
                    recall,
                    memory_writes,
                    recall_hard_bytes,
                    story_enqueued: AtomicBool::new(false),
                    index_changes: IndexChanges::from_rows(product.changes()),
                })
            })?
            .map_err(RuntimeError::application_refused)
    }

    pub(crate) fn projection<'a>(
        &'a self,
        store: &'a Store,
        language: Option<&'a LanguageProvider>,
    ) -> OrdinaryProjection<'a> {
        OrdinaryProjection::new(store, std::slice::from_ref(&self.history))
            .with_projections(self.eligibility.as_ref(), self.recall.as_ref(), language)
            .with_memory_writes(self.memory_writes.as_slice(), self.recall_hard_bytes)
    }

    pub(crate) fn record_commit(&self, projection: &OrdinaryProjection<'_>) {
        self.story_enqueued
            .store(projection.story_enqueued(), Ordering::Relaxed);
    }

    pub(crate) fn acknowledged(&self, saves: &LiveSaves) {
        self.index_changes.acknowledged(saves, self.recall.is_some() || self.memory_writes.is_some());
        if self.story_enqueued.load(Ordering::Relaxed) {
            saves.story_waker().notify_one();
        }
        saves.signal_view();
    }
}

struct Pending {
    requested_cut: Option<u64>,
    acknowledged_cut: u64,
    queue: VecDeque<(Instant, Arc<AcceptedSaveInput>)>,
    queue_custody: ByteReservation,
    receipt_reads: IndexMap<String, ReceiptReaders>,
    reader_custody: ByteReservation,
    fault: bool,
}

struct ReceiptReaders {
    readers: usize,
    accepted: Option<Arc<AcceptedSaveInput>>,
    _custody: ByteReservation,
}

pub struct ReceiptRead<'a> {
    owner: &'a LiveSaves,
    id: &'a str,
}

struct Detached {
    native: RuntimeSave,
    prepared: PreparedPrefix,
    committed: Option<RuntimeSaveAcknowledgement>,
    story_enqueued: bool,
}

struct PreparedPrefix {
    through: u64,
    histories: Vec<RuntimeHistory>,
    receipts: Vec<Arc<AdmittedReceipt>>,
    jobs: Vec<Arc<AdmittedJob>>,
    eligibility: Option<RuntimeHistoryCuts>,
    recall: Option<PreparedRecall>,
    recall_input: Option<Arc<RuntimeSaveRecall>>,
    memory_writes: Vec<Arc<PreparedMemoryWrites>>,
    consolidations: Vec<Arc<PendingConsolidation>>,
    recall_hard_bytes: i64,
    _custody: ByteReservation,
}

pub struct LiveSaves {
    pub(crate) voices: Arc<crate::player_http::voices::Host>,
    world: Arc<HostedWorld>,
    store: Arc<Store>,
    language: Option<Arc<LanguageProvider>>,
    budget: ByteBudget,
    pending: Mutex<Pending>,
    detached: AsyncMutex<Option<Detached>>,
    intake: Arc<RwLock<()>>,
    wake: Notify,
    lexical_wake: Arc<Notify>,
    semantic_wake: Notify,
    population_changed: AtomicBool,
    story_wake: Arc<Notify>,
    publications: watch::Sender<u64>,
    schedule: Option<Arc<ScheduleInbox>>,
}

pub(crate) struct CheckpointTicket {
    pub(crate) generation: String,
    through: u64,
}

impl LiveSaves {
    pub fn new(
        world: Arc<HostedWorld>,
        store: Arc<Store>,
        budget: ByteBudget,
        language: Option<Arc<LanguageProvider>>,
    ) -> Result<Self, CapacityError> {
        let queue_custody = budget.reserve(0)?;
        let reader_custody = budget.reserve(0)?;
        let (publications, _) = watch::channel(0);
        Ok(Self {
            voices: Arc::default(),
            world,
            store,
            language,
            budget,
            pending: Mutex::new(Pending {
                requested_cut: None,
                acknowledged_cut: 0,
                queue: VecDeque::new(),
                queue_custody,
                receipt_reads: IndexMap::new(),
                reader_custody,
                fault: false,
            }),
            detached: AsyncMutex::new(None),
            intake: Arc::new(RwLock::new(())),
            wake: Notify::new(),
            lexical_wake: Arc::new(Notify::new()),
            semantic_wake: Notify::new(),
            population_changed: AtomicBool::new(false),
            story_wake: Arc::new(Notify::new()),
            publications,
            schedule: None,
        })
    }

    pub(crate) fn with_schedule(mut self, schedule: Arc<ScheduleInbox>) -> Self {
        self.schedule = Some(schedule);
        self
    }

    pub(crate) fn npc_schedule(&self) -> Option<&ScheduleInbox> {
        self.schedule.as_deref()
    }

    pub(crate) fn lexical_waker(&self) -> Arc<Notify> {
        self.lexical_wake.clone()
    }

    pub(crate) async fn semantic_change(&self) {
        self.semantic_wake.notified().await;
    }

    pub(crate) fn take_population_change(&self) -> bool {
        self.population_changed.swap(false, Ordering::AcqRel)
    }

    /// The two indexes recover independently from the same durable source change.
    pub(crate) fn signal_recall_change(&self) {
        self.lexical_wake.notify_one();
        self.semantic_wake.notify_one();
    }

    pub(crate) fn resume_semantic_index(&self) {
        self.semantic_wake.notify_one();
    }

    pub(crate) fn story_waker(&self) -> Arc<Notify> {
        self.story_wake.clone()
    }

    /// An ordinary applicant may hold this promise only through its mutation.
    /// It does not borrow the world or prevent the independent save worker
    /// from detaching and acknowledging ordinary prefixes.
    pub(crate) async fn enter_ordinary(&self) -> RwLockReadGuard<'_, ()> {
        self.intake.read().await
    }

    /// Commands that release an application turn before a detached route can
    /// transfer and drop the admission guard with that turn.
    pub(crate) async fn enter_ordinary_owned(&self) -> OwnedRwLockReadGuard<()> {
        self.intake.clone().read_owned().await
    }

    /// Serialize only the in-memory epoch handoff with ordinary acceptance
    /// and operator transitions. The caller must finish durable rotation
    /// before entering and perform no SQL or save drain while holding this.
    pub(crate) async fn enter_epoch_install(&self) -> RwLockWriteGuard<'_, ()> {
        self.intake.write().await
    }

    pub(crate) fn optional_writer_ready(&self) -> bool {
        self.pending.lock().is_ok_and(|pending| {
            !pending.fault
                && pending.requested_cut.is_none()
                && pending.queue.front().is_none_or(|(at, _)| at.elapsed() < SAVE_INTERVAL)
        })
    }

    /// Close ordinary admission before draining. The holder retains priority
    /// over new candidates until its protected result settles.
    pub(crate) async fn enter_protected(
        self: &Arc<Self>,
    ) -> Result<RwLockWriteGuard<'_, ()>, WorldError> {
        self.drain_protected(self.intake.write().await).await
    }

    /// Hold only the native read turn to select a fixed manual-save target.
    pub(crate) async fn checkpoint_ticket(&self) -> Result<CheckpointTicket, WorldError> {
        self.world.capture(|session| {
            let progress = session.accepted_progress()?;
            Ok(CheckpointTicket {
                generation: progress.generation.to_owned(),
                through: progress.through_cut,
            })
        }).await
    }

    /// Await this request's accepted prefix via the ordinary writer. The
    /// checkpoint may use a later covering cut of the same generation.
    pub(crate) async fn cover_checkpoint(
        &self,
        ticket: &CheckpointTicket,
        until: Instant,
    ) -> Result<(), WorldError> {
        self.cover_evidence(ticket.through, until).await?;
        if self.has_failed() {
            return Err(StoreError::WriterUnavailable.into());
        }
        Ok(())
    }

    async fn drain_protected<'a>(
        self: &Arc<Self>,
        held: RwLockWriteGuard<'a, ()>,
    ) -> Result<RwLockWriteGuard<'a, ()>, WorldError> {
        while self.flush().await? {}
        Ok(held)
    }

    pub fn check_admission(&self, now: Instant) -> Result<(), WorldError> {
        self.store.assert_write_admission()?;
        let pending = self
            .pending
            .lock()
            .map_err(|_| StoreError::WriterUnavailable)?;
        if pending.fault
            || pending.queue.front().is_some_and(|(accepted, _)| {
                now.saturating_duration_since(*accepted) >= MAX_SAVE_AGE
            })
        {
            return Err(StoreError::WriterUnavailable.into());
        }
        Ok(())
    }

    pub(crate) fn has_failed(&self) -> bool {
        self.fault_latched() || self.store.assert_write_admission().is_err()
    }

    fn fault_latched(&self) -> bool {
        self.pending.lock().map_or(true, |pending| pending.fault)
    }

    pub(crate) fn latch_fault(&self, error: WorldError) -> WorldError {
        if let Ok(mut pending) = self.pending.lock()
            && !pending.fault
        {
            pending.fault = true;
            drop(pending);
            self.world.writer_failed();
            eprintln!("Ordinary world save failed: {error}");
            self.signal_view();
            self.wake.notify_one();
        }
        error
    }

    /// Ask the ordinary writer to commit a prefix already accepted by this generation.
    /// Concurrent consumers share that write. A later world change never extends a covered request.
    pub(crate) fn request_evidence_cut(&self, cut: u64) -> Result<(), WorldError> {
        let mut pending = self.pending.lock().map_err(|_| StoreError::WriterUnavailable)?;
        if pending.fault {
            return Err(StoreError::WriterUnavailable.into());
        }
        if pending.queue.front().is_some_and(|(_, first)| first.through <= cut)
            && pending.queue.back().is_some_and(|(_, last)| last.through >= cut)
            && pending.requested_cut.is_none_or(|current| current < cut)
        {
            pending.requested_cut = Some(cut);
            #[cfg(feature = "profile-campaign")]
            reaction::mark("save_demand", || [
                ("cut", cut),
                ("generation", pending.queue.back().map_or(0, |(_, tail)| {
                    reaction::opaque(tail.history.generation())
                })),
            ]);
            self.wake.notify_one();
        }
        Ok(())
    }

    /// Request the accepted prefix from the shared writer and await its
    /// acknowledgement outside intake. A fresh decision read can be newer
    /// than the job that started it. A passive wait then costs a save interval.
    pub(crate) async fn cover_evidence(&self, cut: u64, until: Instant) -> Result<(), WorldError> {
        self.request_evidence_cut(cut)?;
        self.world.when_durable(cut, until).await
    }

    /// Call once outside intake for a cut already accepted in this generation.
    /// A timeout reports uncertain durability, never a refusal of the effect.
    pub(crate) async fn settle_maintenance_cut(&self, cut: u64) -> Result<(), WorldError> {
        self.cover_evidence(cut, Instant::now() + MAX_SAVE_AGE).await
    }

    pub(crate) fn publication_revision(&self) -> u64 {
        *self.publications.borrow()
    }

    pub(crate) fn subscribe(&self) -> watch::Receiver<u64> {
        self.publications.subscribe()
    }

    pub(crate) fn signal_view(&self) {
        self.publications.send_modify(|revision| {
            *revision = revision
                .checked_add(1)
                .expect("publication revision exhausted");
        });
    }

    /// Fund the accepted queue and this exact application product before
    /// Ready. The capture already owns the original occurrence/evidence bodies.
    /// The optional receipt belongs to the same command outcome and cut.
    pub fn stage(
        &self,
        products: &RuntimePreparedProducts<'_>,
        receipt: Option<GameplayReceipt>,
    ) -> Result<Arc<AcceptedSaveInput>, RuntimeError> {
        self.stage_with_job(products, receipt, None)
    }

    pub(crate) fn stage_with_job(
        &self,
        products: &RuntimePreparedProducts<'_>,
        receipt: Option<GameplayReceipt>,
        job: Option<Arc<AdmittedJob>>,
    ) -> Result<Arc<AcceptedSaveInput>, RuntimeError> {
        self.stage_input(products, receipt, job, None, None)
    }

    /// Stage only the optional provenance. Drop it with any losing candidate.
    pub(crate) fn stage_speech(
        &self,
        products: &RuntimePreparedProducts<'_>,
        receipt: Option<GameplayReceipt>,
        job: Option<Arc<AdmittedJob>>,
        speaker: crate::player_http::voices::Speaker<'_>,
    ) -> Result<Arc<AcceptedSaveInput>, RuntimeError> {
        // A line staged while sources are changing cannot become eligible
        // merely because the edit finishes before a listener asks for it.
        let epoch = self.world.speech_epoch();
        let source = self.voices.source(products, speaker, epoch)
            .filter(|_| self.world.disclose_speech(epoch, || ()).is_some());
        self.stage_input(products, receipt, job, None, source)
    }

    pub(crate) fn stage_consolidation(
        &self,
        products: &RuntimePreparedProducts<'_>,
        cursor: Option<Arc<ConsolidationCursorWrite>>,
    ) -> Result<Arc<AcceptedSaveInput>, RuntimeError> {
        let consolidation = self.store.prepare_consolidation(products)
            .map_err(RuntimeError::application_refused)?
            .map(|prepared| Arc::new(PendingConsolidation { prepared, cursor }));
        if products.outcome().ok && products.outcome().code != "duplicate" && consolidation.is_none() {
            return Err(RuntimeError::application_refused(StoreError::DerivedProjectionRequired));
        }
        self.stage_input(products, None, None, consolidation, None)
    }

    fn stage_input(
        &self,
        products: &RuntimePreparedProducts<'_>,
        receipt: Option<GameplayReceipt>,
        job: Option<Arc<AdmittedJob>>,
        consolidation: Option<Arc<PendingConsolidation>>,
        speech: Option<crate::player_http::voices::Source>,
    ) -> Result<Arc<AcceptedSaveInput>, RuntimeError> {
        let receipt = receipt
            .map(|receipt| AdmittedReceipt::share_live(receipt, &self.budget))
            .transpose()?;
        let total = std::mem::size_of::<AcceptedSaveInput>() + 2 * std::mem::size_of::<usize>();
        let custody = self.budget.reserve(total)?;
        // These products depend only on this candidate. Keep receipt readers
        // independent while preparing them, then stage the queue before Ready.
        let history = products.retain_history();
        let memory_writes = OrdinaryProjection::validate_candidate(
            &self.store,
            products,
            products.changes(),
            &history,
            consolidation.as_slice(),
        )
        .map_err(RuntimeError::application_refused)?;
        let wake = self.stage_schedule(products)?;
        {
            let mut pending = self.pending.lock().map_err(|_| CapacityError)?;
            if pending.fault {
                return Err(RuntimeError::application_busy(
                    StoreError::WriterUnavailable,
                ));
            }
            let old = pending.queue.capacity();
            if pending.queue.len() == old {
                let next = old.checked_mul(2).ok_or(CapacityError)?.max(8);
                let slot = std::mem::size_of::<(Instant, Arc<AcceptedSaveInput>)>();
                let growing = self
                    .budget
                    .reserve(next.checked_mul(slot).ok_or(CapacityError)?)?;
                pending
                    .queue
                    .try_reserve_exact(next - old)
                    .map_err(|_| CapacityError)?;
                pending.queue_custody = growing;
            }
        }
        let reply = job.as_ref().and_then(|job| {
            let question = job.job.player_speech_event_id.as_ref()?;
            let actor = &job.job.authority.as_ref()?.actor_id;
            let answer = products.events().find(|event| {
                event.id != *question && event.actor_id.as_ref() == Some(&job.job.request.npc_id)
                    && event.data.as_ref().is_some_and(|data| data.contains_key("utteranceId"))
            })?;
            Some((answer.id.clone(), actor.clone(), question.clone()))
        });
        Ok(Arc::new(AcceptedSaveInput {
            reply,
            speech,
            through: products.progress().through_cut,
            history,
            receipt,
            job,
            memory_writes,
            consolidation,
            wake,
            _custody: custody,
        }))
    }

    /// Run under the same world turn and before any newer request can recover
    /// a receipt. All allocation and product ownership was staged before Ready.
    pub fn accept(&self, input: &Arc<AcceptedSaveInput>) {
        let mut pending = self.pending.lock().expect("ordinary save owner poisoned");
        assert!(
            pending.queue.len() < pending.queue.capacity(),
            "ordinary save queue not staged"
        );
        assert!(
            pending
                .queue
                .back()
                .is_none_or(|(_, prior)| prior.through < input.through),
            "ordinary save receipt is out of order"
        );
        let was_empty = pending.queue.is_empty();
        if let Some(receipt) = input.receipt()
            && let Some(readers) = pending.receipt_reads.get_mut(&receipt.id)
        {
            readers.accepted = Some(input.clone());
        }
        pending.queue.push_back((Instant::now(), input.clone()));
        #[cfg(feature = "profile-campaign")]
        reaction::mark("save_cut_accepted", || [
            ("generation", reaction::opaque(input.history.generation())),
            ("cut", input.through),
            ("pending", pending.queue.len() as u64),
            ("operation", input.receipt().map_or(0, |receipt| reaction::opaque(receipt.id.as_str()))),
        ]);
        if let Some((id, actor, question)) = &input.reply {
            self.voices.answer(id.clone(), actor.clone(), question.clone());
        }
        if let Some(source) = &input.speech {
            self.voices.committed(source);
        }
        self.accept_schedule(input.wake.as_ref());
        if was_empty {
            self.wake.notify_one();
        }
        self.signal_view();
    }

    pub(crate) fn stage_schedule(
        &self,
        products: &RuntimePreparedProducts<'_>,
    ) -> Result<Option<ScheduleWake>, RuntimeError> {
        self.schedule
            .as_ref()
            .map(|schedule| schedule.stage(products.changes()))
            .transpose()
    }

    pub(crate) fn accept_schedule(&self, wake: Option<&ScheduleWake>) {
        if let Some((schedule, wake)) = self.schedule.as_ref().zip(wake) {
            schedule.accept(wake);
        }
    }

    /// Readers keep the actual accepted body independent of save ACK. A live
    /// miss is not a durable miss. The caller must check its original scope
    /// again after looking up the durable receipt.
    pub fn read_receipt<'a>(&'a self, id: &'a str) -> Result<ReceiptRead<'a>, StoreError> {
        let mut pending = self
            .pending
            .lock()
            .map_err(|_| StoreError::WriterUnavailable)?;
        if let Some(readers) = pending.receipt_reads.get_mut(id) {
            readers.readers = readers.readers.checked_add(1).ok_or(StoreError::Capacity)?;
        } else {
            let key = self
                .budget
                .reserve(id.len())
                .map_err(|_| StoreError::Capacity)?;
            if pending.receipt_reads.len() == pending.receipt_reads.capacity() {
                let length = pending.receipt_reads.len();
                let next = length
                    .checked_mul(2)
                    .and_then(|n| n.checked_add(4))
                    .ok_or(StoreError::Capacity)?;
                let bytes = map_storage::<String, ReceiptReaders>(next)
                    .ok_or(StoreError::Capacity)?
                    .max(pending.reader_custody.bytes());
                let new = self
                    .budget
                    .reserve(bytes)
                    .map_err(|_| StoreError::Capacity)?;
                pending
                    .receipt_reads
                    .try_reserve(1)
                    .map_err(|_| StoreError::Capacity)?;
                pending.reader_custody = new;
            }
            let accepted = pending.queue.iter().rev().find_map(|(_, input)| {
                input
                    .receipt()
                    .is_some_and(|receipt| receipt.id == id)
                    .then(|| input.clone())
            });
            pending.receipt_reads.insert(
                id.to_owned(),
                ReceiptReaders {
                    readers: 1,
                    accepted,
                    _custody: key,
                },
            );
        }
        Ok(ReceiptRead { owner: self, id })
    }

    pub(crate) fn watched_receipt(
        &self,
        id: &str,
    ) -> Result<Option<Arc<AcceptedSaveInput>>, StoreError> {
        let pending = self
            .pending
            .lock()
            .map_err(|_| StoreError::WriterUnavailable)?;
        Ok(pending
            .receipt_reads
            .get(id)
            .and_then(|readers| readers.accepted.clone()))
    }

    /// A pending job is visible at the accepted boundary before PostgreSQL
    /// confirms the same occurrence. The returned owner survives that ACK.
    pub(crate) fn pending_job(&self, id: &str) -> Result<Option<Arc<AdmittedJob>>, StoreError> {
        let pending = self
            .pending
            .lock()
            .map_err(|_| StoreError::WriterUnavailable)?;
        Ok(pending
            .queue
            .iter()
            .rev()
            .find_map(|(_, input)| input.job.as_ref().filter(|job| job.job.id == id).cloned()))
    }

    /// The existing one-second timer and manual barriers use this writer.
    /// PostgreSQL never owns the mutation turn while writing ordinary work.
    /// A refused capture or ACK turn can wait for the next save opportunity.
    pub async fn flush(self: &Arc<Self>) -> Result<bool, WorldError> {
        self.flush_ready(false).await
    }

    async fn flush_ready(self: &Arc<Self>, scheduled: bool) -> Result<bool, WorldError> {
        // The caller can lose its connection while this save owns the exact
        // cut. Until the actual SQL result, the writer keeps both products.
        let owner = self.clone();
        #[cfg(feature = "profile-campaign")]
        let trace_operation = reaction::operation_id();
        #[cfg(feature = "profile-campaign")]
        reaction::mark("save_writer_queued", || [
            ("flush", trace_operation),
            ("scheduled", scheduled as u64),
        ]);
        tokio::spawn(async move {
            let result = owner.flush_owned(
                scheduled,
                #[cfg(feature = "profile-campaign")]
                trace_operation,
            ).await;
            #[cfg(feature = "profile-campaign")]
            reaction::mark("save_writer_exit", || [
                ("flush", trace_operation),
                ("outcome", match &result {
                    Ok(true) => 1,
                    Ok(false) => 2,
                    Err(_) => 3,
                }),
            ]);
            result
        })
            .await
            .map_err(|_| HostError::WorkerFailed)?
    }

    async fn flush_owned(
        self: &Arc<Self>,
        scheduled: bool,
        #[cfg(feature = "profile-campaign")] trace_operation: u64,
    ) -> Result<bool, WorldError> {
        openlegend_simulation::profile_body!(
            SAVE_FLUSH,
            {
                #[cfg(feature = "profile-campaign")]
                reaction::mark("save_writer_wait", || [("flush", trace_operation)]);
                let mut detached = self.detached.lock().await;
                #[cfg(feature = "profile-campaign")]
                reaction::mark("save_writer_enter", || [("flush", trace_operation)]);
                if self.fault_latched() {
                    return Err(StoreError::WriterUnavailable.into());
                }
                if detached.is_none() {
                    let ready = {
                        let pending = self.pending.lock().map_err(|_| StoreError::WriterUnavailable)?;
                        pending.queue.front().is_some_and(|(at, _)| {
                            !scheduled || pending.requested_cut.is_some() || at.elapsed() >= SAVE_INTERVAL
                        })
                    };
                    // A protected drain can settle the prefix that started the timer or requested this wake.
                    if !ready {
                        #[cfg(feature = "profile-campaign")]
                        reaction::mark("save_writer_empty", || [("flush", trace_operation)]);
                        return Ok(false);
                    }
                    let owner = self.clone();
                    #[cfg(feature = "profile-campaign")]
                    reaction::mark("save_capture_requested", || [("flush", trace_operation)]);
                    let capture = self
                        .world
                        .capture_save_with(move |session| owner.prepare_prefix(session))
                        .await;
                    #[cfg(feature = "profile-campaign")]
                    reaction::mark("save_capture_return", || [
                        ("flush", trace_operation),
                        ("ok", capture.is_ok() as u64),
                    ]);
                    let (native, prepared) = match capture {
                        Ok(prefix) => prefix,
                        Err(error) if capture_can_wait(&error) => return Err(error),
                        Err(error) => return Err(self.latch_fault(error)),
                    };
                    if native.rows().through_cut != prepared.through {
                        return Err(self.latch_fault(StoreError::StaleCut.into()));
                    }
                    *detached = Some(Detached {
                        native,
                        prepared,
                        committed: None,
                        story_enqueued: false,
                    });
                }
                let flight = detached.as_mut().expect("detached save");
                #[cfg(feature = "profile-campaign")]
                let trace_prefix = || [
                    ("flush", trace_operation),
                    ("generation", reaction::opaque(flight.native.rows().generation.as_str())),
                    ("prefix", flight.native.rows().prefix),
                    ("cut", flight.prepared.through),
                ];
                #[cfg(feature = "profile-campaign")]
                reaction::mark("save_prefix", trace_prefix);
                if let Some(input) = &flight.prepared.recall_input {
                    let input = Arc::clone(input);
                    let native = flight.native.clone();
                    let store = Arc::clone(&self.store);
                    let prepared = self.world.prepare_save(move || {
                        let read = input.read(&native)?;
                        store.prepare_recall(read).map_err(WorldError::from)
                    }).await;
                    flight.prepared.recall = match prepared {
                        Ok(Ok(recall)) => recall,
                        Ok(Err(error)) | Err(error) if capture_can_wait(&error) => return Err(error),
                        Ok(Err(error)) | Err(error) => return Err(self.latch_fault(error)),
                    };
                    flight.prepared.recall_input = None;
                }
                if flight.committed.is_none() {
                    let projection =
                        OrdinaryProjection::new(&self.store, &flight.prepared.histories)
                            .with_projections(
                                flight.prepared.eligibility.as_ref(),
                                flight.prepared.recall.as_ref(),
                                self.language.as_deref(),
                            )
                            .with_conversation_jobs(&flight.prepared.jobs)
                            .with_consolidations(&flight.prepared.consolidations)
                            .with_memory_writes(
                                &flight.prepared.memory_writes,
                                flight.prepared.recall_hard_bytes,
                            );
                    #[cfg(feature = "profile-campaign")]
                    reaction::mark("save_commit_requested", trace_prefix);
                    let result = self
                        .store
                        .commit_save(&flight.native, &flight.prepared.receipts, &projection)
                        .await;
                    #[cfg(feature = "profile-campaign")]
                    reaction::mark("save_commit_return", || [
                        ("flush", trace_operation),
                        ("outcome", match &result {
                            Ok(_) => 1,
                            Err(CommitError::RolledBack(_)) => 2,
                            Err(CommitError::Unknown(_)) => 3,
                        }),
                    ]);
                    let ack = match result {
                        Ok(ack) => Ok(ack),
                        Err(CommitError::Unknown(cause)) => {
                            // Only read the exact durable outcome on the original
                            // writer. A proven rollback still latches the write fault.
                            match self
                                .store
                                .reconcile_prefix(flight.native.rows(), &flight.prepared.receipts)
                                .await
                            {
                                Ok(Some(ack)) => Ok(ack),
                                Ok(None) => Err(CommitError::RolledBack(cause)),
                                Err(_) => Err(CommitError::Unknown(cause)),
                            }
                        }
                        Err(error) => Err(error),
                    };
                    #[cfg(feature = "profile-campaign")]
                    reaction::mark("save_commit_settled", || [
                        ("flush", trace_operation),
                        ("ok", ack.is_ok() as u64),
                    ]);
                    flight.committed =
                        Some(ack.map_err(|error| self.latch_fault(WorldError::Commit(error)))?);
                    flight.story_enqueued = projection.story_enqueued();
                }
                let ack = flight
                    .committed
                    .as_ref()
                    .expect("confirmed ordinary save")
                    .clone();
                let through = ack.through_cut;
                #[cfg(feature = "profile-campaign")]
                reaction::mark("save_ack_requested", trace_prefix);
                let acknowledged = openlegend_simulation::profile_result!(ACK, self.world.acknowledge(ack)).await;
                #[cfg(feature = "profile-campaign")]
                reaction::mark("save_ack_return", || [
                    ("flush", trace_operation),
                    ("ok", acknowledged.is_ok() as u64),
                ]);
                match acknowledged {
                    Ok(()) => (),
                    // The database already committed. A refused turn leaves the ACK
                    // in this detached owner, so the next attempt never resends SQL.
                    Err(error) if error.is_admission_refusal() => return Err(error),
                    Err(error) => return Err(self.latch_fault(error)),
                }
                let mut pending = self
                    .pending
                    .lock()
                    .map_err(|_| StoreError::WriterUnavailable)?;
                pending.acknowledged_cut = through;
                if pending.requested_cut.is_some_and(|wanted| wanted <= through) {
                    pending.requested_cut = None;
                }
                while pending
                    .queue
                    .front()
                    .is_some_and(|(_, input)| input.through <= through)
                {
                    pending.queue.pop_front();
                }
                drop(pending);
                let recall_changed = flight.prepared.recall.is_some()
                    || !flight.prepared.memory_writes.is_empty()
                    || !flight.prepared.consolidations.is_empty()
                    || flight
                        .prepared
                        .histories
                        .iter()
                        .any(|history| history.aged_accounts().is_some());
                IndexChanges::from_rows(&flight.native.rows().changes).acknowledged(self, recall_changed);
                if flight.story_enqueued {
                    self.story_wake.notify_one();
                }
                for job in &flight.prepared.jobs {
                    self.store.signal_job_presentation(&job.job);
                }
                // Keep the successfully acknowledged prefix if its caller has another
                // independent read. This writer no longer needs its reference.
                *detached = None;
                Ok(true)
            },
            WorldError::profile_outcome
        )
    }

    /// Schedule one background write per ordinary save opportunity. The
    /// listener stops intake before requesting the final drain. The caller
    /// owns any confirmed/refused result and joins this task during shutdown.
    pub async fn run(self: &Arc<Self>, mut stop: watch::Receiver<bool>) -> Result<(), WorldError> {
        let mut retry_at = None;
        let fault = loop {
            if *stop.borrow() {
                break None;
            }
            let oldest = {
                let pending = self
                    .pending
                    .lock()
                    .map_err(|_| StoreError::WriterUnavailable)?;
                if pending.fault {
                    break Some(StoreError::WriterUnavailable.into());
                }
                pending.queue.front().map(|(at, _)| (*at, pending.requested_cut.is_some()))
            };
            match oldest {
                Some((at, requested)) => {
                    // A newer tail can already be due when the older prefix
                    // finishes. A refused capture or ACK turn gets a new
                    // opportunity without resetting the oldest acceptance.
                    let due = (if requested { at } else { at + SAVE_INTERVAL }).max(retry_at.unwrap_or(at));
                    tokio::select! {
                        _ = stop.changed() => break None,
                        _ = tokio::time::sleep_until(due) => {},
                        _ = self.wake.notified(), if !requested => continue,
                    }
                    retry_at = match self.flush_ready(true).await {
                        Ok(_) => None,
                        Err(error) if self.fault_latched() => break Some(error),
                        Err(error) if capture_can_wait(&error) => {
                            Some(Instant::now() + SAVE_INTERVAL)
                        }
                        Err(error) => return Err(error),
                    };
                }
                None => {
                    tokio::select! {
                        _ = stop.changed() => break None,
                        _ = self.wake.notified() => {},
                    }
                }
            }
        };
        if let Some(error) = fault {
            // Keep the accepted cut and its visible error until an operator
            // stops the listener. A failed write does not replay on shutdown.
            // docs/save-and-load.md#background-and-synchronous-world-saves
            while !*stop.borrow() && stop.changed().await.is_ok() {}
            return Err(error);
        }
        while self.flush().await? {}
        Ok(())
    }

    fn prepare_prefix(&self, session: &NativeWorldSession) -> Result<PreparedPrefix, WorldError> {
        let through = session.accepted_progress()?.through_cut;
        let pending = self
            .pending
            .lock()
            .map_err(|_| StoreError::WriterUnavailable)?;
        let selected = || {
            pending
                .queue
                .iter()
                .map(|(_, input)| input)
                .take_while(|input| input.through <= through)
        };
        if selected()
            .last()
            .is_none_or(|input| input.through != through)
        {
            return Err(StoreError::StaleCut.into());
        }
        let mut bytes = std::mem::size_of::<PreparedPrefix>();
        let mut histories_count = 0usize;
        let mut receipts_count = 0usize;
        let mut jobs_count = 0usize;
        let mut memory_count = 0usize;
        let mut consolidation_count = 0usize;
        for input in selected() {
            histories_count += 1;
            bytes = bytes
                .checked_add(std::mem::size_of::<RuntimeHistory>())
                .ok_or(StoreError::Capacity)?;
            if input.receipt.is_some() {
                receipts_count += 1;
                // The detached prefix only owns another reference to the
                // exact receipt, independently funded before acceptance.
                bytes = bytes
                    .checked_add(std::mem::size_of::<Arc<AdmittedReceipt>>())
                    .ok_or(StoreError::Capacity)?;
            }
            if input.job.is_some() {
                jobs_count += 1;
                bytes = bytes
                    .checked_add(std::mem::size_of::<Arc<AdmittedJob>>())
                    .ok_or(StoreError::Capacity)?;
            }
            if input.memory_writes.is_some() {
                memory_count += 1;
                bytes = bytes
                    .checked_add(std::mem::size_of::<Arc<PreparedMemoryWrites>>())
                    .ok_or(StoreError::Capacity)?;
            }
            if input.consolidation.is_some() {
                consolidation_count += 1;
                bytes = bytes.checked_add(std::mem::size_of::<Arc<PendingConsolidation>>())
                    .ok_or(StoreError::Capacity)?;
            }
        }
        let custody = self
            .budget
            .reserve(bytes)
            .map_err(|_| StoreError::Capacity)?;
        let mut histories = Vec::new();
        histories
            .try_reserve_exact(histories_count)
            .map_err(|_| StoreError::Capacity)?;
        let mut receipts = Vec::new();
        receipts
            .try_reserve_exact(receipts_count)
            .map_err(|_| StoreError::Capacity)?;
        let mut jobs = Vec::new();
        jobs.try_reserve_exact(jobs_count)
            .map_err(|_| StoreError::Capacity)?;
        let mut memory_writes = Vec::new();
        memory_writes
            .try_reserve_exact(memory_count)
            .map_err(|_| StoreError::Capacity)?;
        let mut consolidations = Vec::new();
        consolidations.try_reserve_exact(consolidation_count).map_err(|_| StoreError::Capacity)?;
        for input in selected() {
            histories.push(input.history.clone());
            if let Some(receipt) = &input.receipt {
                receipts.push(receipt.clone());
            }
            if let Some(job) = &input.job {
                jobs.push(job.clone());
            }
            if let Some(memories) = &input.memory_writes {
                memory_writes.push(memories.clone());
            }
            if let Some(consolidation) = &input.consolidation {
                consolidations.push(consolidation.clone());
            }
        }
        // Receipt recovery can inspect the pending queue independently while
        // this turn captures history eligibility and the immutable recall law.
        drop(pending);
        let eligibility = session.capture_save_history_cuts(through, &histories)?;
        let (recall_hard_bytes, recall_input) = session.capture_save_recall(through)?;
        let recall_hard_bytes = i64::try_from(recall_hard_bytes).map_err(|_| StoreError::Capacity)?;
        Ok(PreparedPrefix {
            through,
            histories,
            receipts,
            jobs,
            eligibility,
            recall: None,
            recall_input,
            memory_writes,
            consolidations,
            recall_hard_bytes,
            _custody: custody,
        })
    }
}

fn capture_can_wait(error: &WorldError) -> bool {
    error.is_admission_refusal() || matches!(error, WorldError::Storage(StoreError::Capacity))
}

impl AcceptedSaveInput {
    pub fn receipt(&self) -> Option<&GameplayReceipt> {
        self.receipt.as_deref().map(AdmittedReceipt::receipt)
    }
}

impl ReceiptRead<'_> {
    /// A fixed SQL snapshot can miss a receipt accepted while it was reading.
    /// Follow the live acceptance even if ordinary save ACK has removed it
    /// from the active prefix. The caller rechecks this at its final turn.
    pub fn accepted(&self) -> Result<Option<Arc<AcceptedSaveInput>>, StoreError> {
        self.owner.watched_receipt(self.id)
    }

    /// A reader may pin a live result after its save has completed. Read the
    /// matching result and the committed prefix under the same lock.
    pub(crate) fn accepted_status(&self) -> Result<Option<(Arc<AcceptedSaveInput>, bool)>, StoreError> {
        let pending = self.owner.pending.lock().map_err(|_| StoreError::WriterUnavailable)?;
        Ok(pending.receipt_reads.get(self.id)
            .and_then(|readers| readers.accepted.as_ref())
            .map(|value| (value.clone(), value.through <= pending.acknowledged_cut)))
    }
}

impl Drop for ReceiptRead<'_> {
    fn drop(&mut self) {
        if let Ok(mut pending) = self.owner.pending.lock()
            && let Some(value) = pending.receipt_reads.get_mut(self.id)
        {
            value.readers -= 1;
            if value.readers == 0 {
                pending.receipt_reads.swap_remove(self.id);
            }
        }
    }
}
