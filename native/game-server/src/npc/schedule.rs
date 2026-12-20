//! Select optional model work from the native received record. Queue entries
//! are coalesced wakeups; only the original Rust trigger and source references
//! can authorize preparation or pay for a provider attempt.
use super::{
    Director,
    decide::AutomaticTrigger,
    discovery::{self, DiscoveryDispatch, Operation},
    slots::{Admission, SlotPriority},
};
use crate::{
    authority::now_ms,
    decision_render::SchedulingPolicy,
    player_events::SpeechReplyStatus,
    store::{AdmittedJob, CommitError, ConversationJob, JobRequest, StoreError},
    world::WorldError,
};
use indexmap::IndexMap;
use openlegend_simulation::{
    host::{ByteBudget, ByteReservation, CapacityError},
    records::ChangedRows,
    runtime::{NpcQueueInputs, RuntimeError},
};
use std::{
    borrow::Cow,
    cmp::Reverse,
    collections::HashMap,
    sync::{Arc, Mutex},
};
use tokio::{
    sync::{Notify, watch},
    time::Instant,
};

#[cfg(feature = "profile-campaign")]
use crate::profile::reaction::{self, opaque};

macro_rules! trace {
    ($stage:literal $(, $key:literal => $value:expr)* $(,)?) => {
        #[cfg(feature = "profile-campaign")]
        reaction::mark($stage, || [$(($key, $value)),*]);
    };
}

// The closure runs on the world owner. Split waiting for that owner from
// reading the accepted state, including refused reads.
async fn capture<T: Send + 'static>(
    world: &Arc<crate::world::HostedWorld>,
    _stage: &'static str,
    read: impl FnOnce(&openlegend_simulation::runtime::NativeWorldSession) -> Result<T, RuntimeError>
        + Send + 'static,
) -> Result<T, WorldError> {
    #[cfg(feature = "profile-campaign")]
    reaction::mark(_stage, || []);
    let result = world.capture(move |session| {
        trace!("capture.begin");
        let result = read(session);
        trace!("capture.end", "ok" => result.is_ok() as u64);
        result
    }).await;
    trace!("capture.return", "ok" => result.is_ok() as u64);
    result
}

pub(super) mod select;

pub(crate) struct ScheduleInbox {
    policy: Arc<crate::decision_render::DecisionPolicy>,
    budget: ByteBudget,
    queued: Mutex<Wake>,
    ordinary: bool,
    maintenance: Mutex<Wake>,
    maintenance_ready: Notify,
}

pub(crate) struct ScheduleWake(Mutex<Option<(Wake, Wake)>>);

#[derive(Default)]
pub(super) struct Wake {
    pub(super) all: bool,
    pub(super) actors: IndexMap<String, ActorWake>,
}

pub(super) struct ActorWake {
    pub(super) custody: ByteReservation,
    pub(super) reflection: bool,
}

impl ScheduleInbox {
    pub(crate) fn new(
        policy: Arc<crate::decision_render::DecisionPolicy>,
        budget: ByteBudget,
        ordinary: bool,
    ) -> Self {
        Self {
            policy,
            budget,
            queued: Mutex::new(Wake::default()),
            ordinary,
            maintenance: Mutex::new(Wake::default()),
            maintenance_ready: Notify::new(),
        }
    }

    /// Stage ownership from canonical changes at the existing pre-Ready
    /// application boundary. Only row identities are read; row bodies stay
    /// with their actual persistence and private evidence owners.
    pub(crate) fn stage(&self, changes: &ChangedRows) -> Result<ScheduleWake, RuntimeError> {
        let mut wake = Wake::default();
        let mut maintenance = Wake::default();
        let policy = &self.policy.scheduling;
        for (table, rows) in &changes.writes {
            if table.starts_with("config_") && !policy.actor_paths.contains_key(table) {
                wake.all = self.ordinary;
                maintenance.all = true;
            }
            for row in rows {
                self.actor(&mut wake, &mut maintenance, table, &row.id)?;
            }
        }
        for (table, ids) in &changes.deletes {
            for id in ids {
                self.actor(&mut wake, &mut maintenance, table, id)?;
            }
        }
        Ok(ScheduleWake(Mutex::new(Some((wake, maintenance)))))
    }

    fn actor(
        &self,
        wake: &mut Wake,
        maintenance: &mut Wake,
        table: &str,
        id: &str,
    ) -> Result<(), RuntimeError> {
        let changes_review = matches!(
            table,
            "sim_actors"
                | "sim_entities"
                | "sim_actor_conditions"
                | "sim_processes"
                | "sim_status_effects"
                | "mind_state"
                | "mind_awareness"
                | "mind_memories"
                | "mind_summaries"
                | "mind_privacy_revisions"
                | "activity_learning"
        );
        if !self.ordinary && !changes_review {
            return Ok(());
        }
        // Source's fallback applies specifically to identities of physical
        // entities. Other shared owners cannot wake a fabricated actor.
        let field = self.policy.scheduling.actor_paths.get(table).copied();
        let _parsing = self
            .budget
            .reserve(128 + id.len().checked_mul(8).ok_or(CapacityError)?)?;
        let path: Vec<Cow<'_, str>> =
            serde_json::from_str(id).map_err(RuntimeError::application_refused)?;
        let index = field.or_else(|| {
            path.get(1)
                .is_some_and(|value| value == "entities")
                .then_some(2)
        });
        if let Some(actor) = index.and_then(|index| path.get(index)).map(Cow::as_ref) {
            if self.ordinary {
                wake.insert(actor, &self.budget)?;
            }
            if changes_review {
                maintenance.insert(actor, &self.budget)?;
            }
        }
        Ok(())
    }

    /// Consume at accepted publication, before another cut can be accepted.
    /// Newer wakes for the same resident reuse the pending ownership.
    pub(crate) fn accept(&self, wake: &ScheduleWake) {
        let Some((wake, maintenance)) = wake.0.lock().expect("NPC wake ownership").take() else {
            return;
        };
        if self.ordinary {
            self.queued.lock().expect("NPC wake queue").merge(wake);
        }
        self.notify_maintenance(maintenance);
    }

    pub(super) fn notify_maintenance(&self, maintenance: Wake) {
        if maintenance.all || !maintenance.actors.is_empty() {
            self.maintenance
                .lock()
                .expect("maintenance wake queue")
                .merge(maintenance);
            self.maintenance_ready.notify_one();
        }
    }

    fn take(&self) -> Wake {
        std::mem::take(&mut *self.queued.lock().expect("NPC wake queue"))
    }

    pub(super) fn take_maintenance(&self) -> Wake {
        std::mem::take(&mut *self.maintenance.lock().expect("maintenance wake queue"))
    }

    pub(super) async fn maintenance_ready(&self) {
        self.maintenance_ready.notified().await;
    }

    pub(super) fn reflection_wake(&self, actor: &str) -> Result<Wake, RuntimeError> {
        let mut wake = Wake::default();
        wake.insert(actor, &self.budget)?;
        wake.actors
            .get_mut(actor)
            .expect("inserted actor wake")
            .reflection = true;
        Ok(wake)
    }
}

impl Wake {
    fn insert(&mut self, actor: &str, budget: &ByteBudget) -> Result<(), RuntimeError> {
        if !self.actors.contains_key(actor) {
            let held = budget.reserve(512 + actor.len())?;
            self.actors.try_reserve(1).map_err(|_| CapacityError)?;
            self.actors.insert(
                actor.to_owned(),
                ActorWake {
                    custody: held,
                    reflection: false,
                },
            );
        }
        Ok(())
    }

    fn merge(&mut self, next: Self) {
        self.all |= next.all;
        for (actor, wake) in next.actors {
            self.actors
                .entry(actor)
                .and_modify(|held| held.reflection |= wake.reflection)
                .or_insert(wake);
        }
    }
}

struct ResidentWork {
    observed: NpcQueueInputs,
    population_revision: u64,
    wake: WakeTimes,
    first_cut: u64,
    dirty_since: Option<Instant>,
    order: u64,
    reported_capacity_at: Option<u64>,
    stale_cut: Option<u64>,
    waiting_for_save: Option<u64>,
    waiting_for_cut: Option<u64>,
    entry_custody: ByteReservation,
}

#[derive(Clone, Copy)]
struct WakeTimes {
    inspect_at: f64,
    personal_review_at: Option<f64>,
    discovery_at: f64,
}

enum Outcome {
    Done(Inspected),
    Stale,
    Blocked,
    NoSlot,
}

struct Inspected {
    advanced_through: Option<u64>,
    wake: WakeTimes,
    pending: bool,
    resume_page: bool,
    capacity_at: Option<u64>,
    waiting_for_save: Option<u64>,
    waiting_for_cut: Option<u64>,
}

#[derive(Default)]
struct Queue {
    world: String,
    generation: String,
    next_order: u64,
    yield_once: Option<u64>,
    work: HashMap<String, ResidentWork>,
    // A retry for a resident already owns its entry reservation. Newly
    // published wakes keep their own reservation until the read succeeds.
    dirty: IndexMap<String, Option<ByteReservation>>,
    deferred: IndexMap<String, Option<ByteReservation>>,
    population_pending: bool,
    population_revision: u64,
    population: Option<openlegend_simulation::runtime::NpcSchedulePopulation>,
    waiting_for_turn: bool,
}

impl Queue {
    fn refresh(
        &mut self,
        pending_actor: &mut String,
        observed: NpcQueueInputs,
        policy: &SchedulingPolicy,
        budget: &ByteBudget,
        custody: &mut Option<ByteReservation>,
    ) -> Result<(), RuntimeError> {
        let actor = &observed.actor_id;
        if !observed.enrolled
            || observed.generation != self.generation
            || observed.world_id != self.world
        {
            self.work.remove(actor);
            return Ok(());
        }
        if self.work.get(actor).is_some_and(|old| old.observed.physical_life != observed.physical_life)
            && let Some(old) = self.work.remove(actor)
        {
            if custody.is_none() {
                // The same queue key can fund the replacement life.
                *custody = Some(old.entry_custody);
            }
        }
        if let Some(previous) = self.work.get_mut(actor) {
            previous.population_revision = self.population_revision;
            if previous.observed.values != observed.values
                || previous.observed.eligible != observed.eligible
                || observed.last_urgent.is_some()
                || previous.observed.dependency_token != observed.dependency_token
            {
                if previous.dirty_since.is_none() {
                    previous.dirty_since = Some(Instant::now());
                    previous.first_cut = observed.accepted_cut;
                }
                let urgent = previous.observed.last_urgent.max(observed.last_urgent);
                previous.observed = observed;
                previous.observed.last_urgent = urgent;
                previous.reported_capacity_at = None;
                previous.waiting_for_save = None;
                previous.waiting_for_cut = None;
                previous.wake.personal_review_at = None;
            } else if observed.awareness_through > previous.observed.awareness_through {
                previous.observed.awareness_through = observed.awareness_through;
                previous.observed.accepted_cut = observed.accepted_cut;
            }
        } else {
            if custody.is_none() {
                *custody = Some(budget.reserve(actor.len().checked_add(512).ok_or(CapacityError)?)?);
            }
            self.work.try_reserve(1).map_err(|_| CapacityError)?;
            self.next_order += 1;
            self.work.insert(
                std::mem::take(pending_actor),
                ResidentWork {
                    first_cut: observed.accepted_cut,
                    wake: WakeTimes {
                        inspect_at: f64::INFINITY,
                        personal_review_at: None,
                        discovery_at: policy.next_discovery_check(observed.at),
                    },
                    observed,
                    population_revision: self.population_revision,
                    dirty_since: Some(Instant::now()),
                    order: self.next_order,
                    reported_capacity_at: None,
                    stale_cut: None,
                    waiting_for_save: None,
                    waiting_for_cut: None,
                    entry_custody: custody.take().expect("funded resident entry"),
                },
            );
        }
        Ok(())
    }

    fn acknowledge(&mut self, actor: &str, result: Inspected) {
        if let Some(work) = self.work.get_mut(actor) {
            work.stale_cut = None;
            work.waiting_for_cut = result.waiting_for_cut;
            if result.waiting_for_cut.is_some() {
                // Keep the actor's priority until the shared writer confirms this exact prefix.
                return;
            }
            // A new page keeps its own urgency, never the wait of a page
            // already served. Merely waiting for a save advances nothing.
            if !result.pending {
                work.observed.last_urgent = None;
                work.dirty_since = None;
            } else if let Some(end) = result.advanced_through {
                work.observed.last_urgent = work.observed.last_urgent.filter(|&sequence| sequence > end);
                work.dirty_since = Some(Instant::now());
            }
            if let Some(sequence) = result.capacity_at
                && work.reported_capacity_at != Some(sequence)
            {
                eprintln!(
                    "NPC scheduling: a required evidence group exceeds capacity at sequence {sequence}"
                );
            }
            work.reported_capacity_at = result.capacity_at;
            work.waiting_for_save = result.waiting_for_save;
            work.wake = result.wake;
        }
    }
}

// An uncertain commit must stop scheduling. Only an admission refusal or a
// *known* rollback can be reconsidered on a later wake.
fn retryable(error: &WorldError) -> bool {
    error.is_admission_refusal() || matches!(error,
        WorldError::Storage(StoreError::Capacity | StoreError::StaleCut)
        | WorldError::Commit(CommitError::RolledBack(StoreError::Capacity | StoreError::StaleCut)))
}

impl Director {
    pub(crate) async fn run_schedule(
        self: Arc<Self>,
        inbox: Arc<ScheduleInbox>,
        mut stop: watch::Receiver<bool>,
    ) {
        let Some(models) = self.models.as_ref() else {
            return;
        };
        if models.routes.ceiling_micro_usd == 0 {
            return;
        }
        let mut publications = self.saves.subscribe();
        let mut saved = self.game.world.durability_changes();
        let mut slots = self.slots.changes();
        let mut releases = *slots.borrow();
        let mut queue = Queue::default();
        let mut reconsider = false;
        loop {
            if *stop.borrow() {
                return;
            }
            // A pass can be committing the next opportunity and its durable
            // job together. Stop between passes so COMMIT keeps its owner.
            publications.borrow_and_update();
            // A save or release can race a publication or the previous
            // continuation. Observe it even if select! took a different arm.
            let next_releases = *slots.borrow_and_update();
            let durable_cut = {
                let snapshot = saved.borrow_and_update();
                reconsider |= snapshot.has_changed();
                snapshot.through
            };
            reconsider |= releases != next_releases;
            releases = next_releases;
            if reconsider {
                queue.dirty.extend(queue.deferred.drain(..));
                queue.waiting_for_turn = false;
            }
            reconsider = false;
            trace!("pass", "through" => durable_cut, "dirty" => queue.dirty.len() as u64,
                "actors" => queue.work.len() as u64, "pass" => reaction::operation_id());
            let result = self.scheduling_pass(&inbox, &mut queue, durable_cut).await;
            trace!("pass.end", "continue" => matches!(result, Ok(true)) as u64,
                "error" => result.is_err() as u64);
            match result {
                Ok(true) => {
                    tokio::task::yield_now().await;
                    continue;
                }
                Ok(false) => {}
                Err(error) if retryable(&error) => {
                    queue.waiting_for_turn |= matches!(error, WorldError::Host(openlegend_world_host::pool::HostError::Busy));
                }
                Err(error) => {
                    eprintln!("NPC scheduling stopped: {error}");
                    return;
                }
            }
            // A refused registration drops its provisional slot. That release
            // can help a peer but must not reissue the same failed registration.
            reconsider = tokio::select! {
                _ = stop.changed() => return,
                changed = publications.changed() => { if changed.is_err() { return; } trace!("wake.publication"); false },
                _ = self.game.world.schedule_turn_ready(), if queue.waiting_for_turn => true,
                changed = saved.changed() => { if changed.is_err() { return; } trace!("wake.durable"); true },
                changed = slots.changed() => { if changed.is_err() { return; } trace!("wake.release"); false },
            };
        }
    }

    async fn scheduling_pass(
        self: &Arc<Self>,
        inbox: &ScheduleInbox,
        queue: &mut Queue,
        durable_cut: u64,
    ) -> Result<bool, WorldError> {
        use crate::lab::decisions::runs::Autonomy;
        let (autonomy, focal, participants) = self.lab_controls().map_or((Autonomy::All,None,None),|lab|lab.autonomous_scope());
        if autonomy==Autonomy::Off {return Ok(false)}
        let policy = &self.game.cognition.scheduling;
        let (generation, clock, saved_sequence) = capture(&self.game.world, "clock", |session| {
                Ok((
                    session.accepted_progress()?.generation.to_owned(),
                    session.clock()?,
                    session.npc_schedule_durable_identity()?,
                ))
            })
            .await?;
        let wake = inbox.take();
        trace!("drain", "generation" => opaque(&generation), "sequence" => saved_sequence,
            "all" => wake.all as u64, "actors" => wake.actors.len() as u64, "paused" => clock.paused as u64);
        queue.population_pending |= wake.all;
        for (actor, wake) in wake.actors {
            queue.deferred.swap_remove(&actor);
            queue.dirty.insert(actor, Some(wake.custody));
        }
        if queue.generation != generation || queue.population_pending || queue.world.is_empty() {
            queue.population = None;
            let mut population = capture(&self.game.world, "population", |session| session.npc_schedule_population())
                .await?;
            if queue.generation != population.generation {
                *queue = Queue {
                    world: population.world.clone(),
                    generation: population.generation.clone(),
                    ..Queue::default()
                };
            }
            queue.population_pending = false;
            queue.population_revision += 1;
            queue.dirty.extend(queue.deferred.drain(..));
            // The snapshot owns its unread suffix. A resident can rank only
            // after a successful read for this population revision.
            population.actors.reverse();
            queue.population = Some(population);
        }
        if clock.paused {
            return Ok(false);
        }

        // Keep published wakes in order. Reserve a read for the population
        // so a steady stream of named wakes cannot strand the unread suffix.
        let mut dirty = std::mem::take(&mut queue.dirty);
        let queued = policy.reads_per_pass.saturating_sub(usize::from(queue.population.is_some()));
        let count = dirty.len().min(queued);
        for (actor, custody) in dirty.drain(..count) {
            self.refresh_pending(actor, custody, queue, policy, inbox).await?;
        }
        let mut remaining = policy.reads_per_pass - count;
        while remaining > 0 {
            let Some(population) = queue.population.as_mut() else {
                break;
            };
            let Some(actor) = population.actors.last() else {
                break;
            };
            let resident = queue.work.get(actor);
            if dirty.contains_key(actor)
                || queue.deferred.contains_key(actor)
                || resident.is_some_and(|work| work.population_revision == queue.population_revision)
            {
                population.actors.pop();
            } else {
                let custody = if resident.is_some() {
                    None
                } else if let Ok(storage) = inbox.budget.reserve(512 + actor.len()) {
                    Some(storage)
                } else {
                    trace!("population.capacity");
                    break;
                };
                let actor = population.actors.pop().expect("next population member");
                self.refresh_pending(actor, custody, queue, policy, inbox).await?;
            }
            remaining -= 1;
        }
        // Give the unused part of the prefix back to named wakes if the
        // population finished or could not reserve its next entry.
        let rest = dirty.len().min(remaining);
        for (actor, custody) in dirty.drain(..rest) {
            self.refresh_pending(actor, custody, queue, policy, inbox).await?;
        }
        queue.dirty = dirty;
        let progressed = remaining < policy.reads_per_pass || rest > 0;
        if queue.population.as_ref().is_some_and(|population| population.actors.is_empty()) {
            queue.population = None;
            let Queue { work, population_revision, dirty, deferred, .. } = queue;
            work.retain(|actor, work| {
                work.population_revision == *population_revision
                    || dirty.contains_key(actor)
                    || deferred.contains_key(actor)
            });
        }

        let now = Instant::now();
        let yielding = queue.yield_once.take();
        trace!("rank", "entries" => queue.work.len() as u64, "remaining" => queue.dirty.len() as u64);
        let (work, peer) = self.slots.with_background_availability(|available| {
            let mut best = None;
            let mut peer = false;
            for work in queue.work.values_mut() {
                let actor = &work.observed.actor_id;
                #[cfg(feature = "profile-campaign")]
                if reaction::enabled() && (work.dirty_since.is_some() || work.wake.inspect_at <= clock.at) {
                    trace!("contender", "actor" => opaque(actor), "life" => work.observed.physical_life.unwrap_or(0),
                        "first" => work.first_cut, "cut" => work.waiting_for_cut.unwrap_or(0),
                        "save" => work.waiting_for_save.unwrap_or(0),
                        "urgent" => (work.observed.last_urgent.is_some()) as u64, "slot" => available(actor, work.observed.last_urgent.is_some()) as u64,
                        "eligible" => work.observed.eligible as u64);
                }
                if work.population_revision != queue.population_revision
                    || !work.observed.eligible
                    || work.reported_capacity_at.is_some()
                    || (autonomy == Autonomy::Focal && focal.as_deref() != Some(actor.as_str()))
                    || participants.as_ref().is_some_and(|selected| !selected.allows(actor))
                    || work.waiting_for_cut.is_some_and(|cut| cut > durable_cut)
                    || work.waiting_for_save.is_some_and(|sequence| sequence > saved_sequence)
                    || (work.dirty_since.is_none() && work.wake.inspect_at > clock.at)
                    || queue.dirty.contains_key(actor)
                    || queue.deferred.contains_key(actor)
                {
                    continue;
                }
                // Pair with the slot snapshot above. A contender can still be
                // dirty or behind a save until it reaches this point.
                trace!("rank.ready", "actor" => opaque(actor));
                // Game time makes a timer eligible. Monotonic readiness and
                // the enrollment order still break ties within each rank.
                let since = *work.dirty_since.get_or_insert(now);
                let urgent = work.observed.last_urgent.is_some();
                let aged = now.saturating_duration_since(since).as_millis() >= policy.aging_ms as u128;
                let tier = if urgent || aged {
                    2
                } else if work.wake.personal_review_at.is_some_and(|at| at <= clock.at) {
                    1
                } else {
                    0
                };
                // A constantly changing actor can lose the race between
                // capture and admission on every pass. Give a ready peer
                // one turn first. Retry immediately if no peer can run.
                let rank = (yielding == Some(work.order), Reverse(tier), since, work.order);
                let better = best.as_ref().is_none_or(|(other, _)| rank < *other);
                if (better || !peer) && available(actor, urgent) {
                    peer |= best.is_some();
                    if better {
                        best = Some((rank, &*work));
                    }
                }
            }
            (best.map(|(_, work)| work), peer)
        })?;
        trace!("selected", "actor" => work.map_or(0, |w| opaque(&w.observed.actor_id)));
        let mut more = peer || !queue.dirty.is_empty() || (progressed && queue.population.is_some());
        if let Some(work) = work {
            let actor = work.observed.actor_id.clone();
            let outcome = match self.inspect_work(work, policy, inbox, durable_cut).await {
                Err(error) if retryable(&error) => {
                    queue.waiting_for_turn |= matches!(error, WorldError::Host(openlegend_world_host::pool::HostError::Busy));
                    Outcome::Blocked
                }
                result => result?,
            };
            match outcome {
                Outcome::Done(result) => {
                    more |= result.resume_page;
                    queue.acknowledge(&actor, result);
                }
                Outcome::Stale => {
                    // The captured trigger no longer describes this resident.
                    // Rebuild the compact read even if no new wake names them.
                    trace!("stale", "actor" => opaque(&actor));
                    let work = queue.work.get_mut(&actor).expect("selected resident");
                    if peer {
                        queue.yield_once = Some(work.order);
                        if work.stale_cut.is_some() {
                            // Two repeatedly stale actors must not take turns
                            // ahead of everyone else in their priority tier.
                            work.dirty_since = Some(Instant::now());
                        }
                    }
                    if work.stale_cut == Some(work.observed.accepted_cut) {
                        queue.deferred.insert(actor, None);
                    } else {
                        work.stale_cut = Some(work.observed.accepted_cut);
                        queue.dirty.insert(actor, None);
                        more = true;
                    }
                }
                Outcome::Blocked => {
                    trace!("blocked", "actor" => opaque(&actor));
                    queue.deferred.insert(actor, None);
                }
                Outcome::NoSlot => {} // Release is watched before selection.
            }
        }
        Ok(more)
    }

    async fn refresh_pending(
        &self,
        mut actor: String,
        mut custody: Option<ByteReservation>,
        queue: &mut Queue,
        policy: &SchedulingPolicy,
        inbox: &ScheduleInbox,
    ) -> Result<(), WorldError> {
        if let Err(error) = self.refresh_actor(&mut actor, queue, policy, inbox, &mut custody).await {
            if !retryable(&error) {
                return Err(error);
            }
            queue.waiting_for_turn |= matches!(error, WorldError::Host(openlegend_world_host::pool::HostError::Busy));
            trace!("refresh.refused", "actor" => opaque(&actor));
            queue.deferred.insert(actor, custody);
        }
        Ok(())
    }

    async fn refresh_actor(
        &self,
        actor: &mut String,
        queue: &mut Queue,
        policy: &SchedulingPolicy,
        inbox: &ScheduleInbox,
        custody: &mut Option<ByteReservation>,
    ) -> Result<(), WorldError> {
        let baseline = queue
            .work
            .get(actor.as_str())
            .map(|work| work.observed.awareness_through);
        let selection = policy.selection;
        let actor_id = actor.clone();
        let urgent = policy.urgent;
        trace!("dirty", "actor" => opaque(&actor_id), "after" => baseline.unwrap_or(0));
        let read = capture(&self.game.world, "refresh", move |session| {
                if session.npc_schedule_enrolled(&actor_id)? {
                    session
                        .read_npc_queue_inputs_direct(actor_id, baseline, selection, urgent)
                        .map(Some)
                } else {
                    Ok(None)
                }
            })
            .await?;
        let Some(inputs) = read else {
            queue.work.remove(actor.as_str());
            return Ok(());
        };
        if let Some(reservation) = inputs.discovery_reservation.as_ref()
            && self.slots.available(&inputs.actor_id)?
        {
            let dispatched = self.game.store.discovery_spent(reservation.clone()).await?;
            discovery::change(
                &self.game, &self.saves, &inputs.actor_id, &inputs.generation, reservation,
                Operation::Settle { dispatched },
            ).await?;
        }
        trace!("inputs", "actor" => opaque(&inputs.actor_id), "life" => inputs.physical_life.unwrap_or(0),
            "cut" => inputs.accepted_cut, "sequence" => inputs.awareness_through,
            "eligible" => inputs.eligible as u64, "urgent" => inputs.last_urgent.is_some() as u64);
        queue.refresh(actor, inputs, policy, &inbox.budget, custody)?;
        Ok(())
    }

    async fn inspect_work(
        self: &Arc<Self>,
        work: &ResidentWork,
        policy: &SchedulingPolicy,
        inbox: &ScheduleInbox,
        durable_cut: u64,
    ) -> Result<Outcome, WorldError> {
        let observed = &work.observed;
        let store = &self.game.store;
        trace!("cursor.read", "actor" => opaque(&observed.actor_id), "cut" => work.first_cut);
        let prior = store
            .thought_read(
                observed.world_id.clone(),
                observed.generation.clone(),
                observed.actor_id.clone(),
                observed.physical_life,
            )
            .await?;
        trace!("cursor.return", "watermark" => prior.cursor.watermark.unwrap_or(0));
        let actor = observed.actor_id.clone();
        let after = prior.cursor.watermark.unwrap_or(0);
        let weighed = Some(observed.awareness_through);
        let selection = policy.selection;
        let Some((trigger, facts, prior)) = capture(&self.game.world, "schedule", move |session| {
                if !session.npc_schedule_enrolled(&actor)? {
                    return Ok(None);
                }
                let reviewed = &prior.cursor.reviewed_goals;
                let (trigger, facts) = session.read_npc_schedule(
                    actor, after, weighed, selection, &reviewed.timed, &reviewed.observed,
                    &reviewed.unsubmitted,
                )?;
                Ok(Some((trigger, facts, prior)))
            }).await? else {
                return Ok(Outcome::Stale);
            };
        if !trigger.matches_queue(observed) {
            return Ok(Outcome::Stale);
        }
        let _selection = facts
            .reserve_selection(self.game.host.budget())
            .map_err(RuntimeError::from)?;
        let trigger = Arc::new(trigger);
        let plan = select::Inspection::new(facts);
        let speech_ids = plan.speech_ids();
        let prior = if speech_ids.is_empty() {
            prior
        } else {
            trace!("speech.read");
            store
                .thought_speech(
                    observed.world_id.clone(),
                    observed.generation.clone(),
                    observed.actor_id.clone(),
                    prior,
                    speech_ids,
                )
                .await?
        };
        trace!("propose");
        let proposal = plan
            .propose(
                policy,
                &prior,
                trigger.schedule_causes(),
                work.wake.discovery_at,
            )
            .map_err(RuntimeError::application_refused)?;
        trace!("proposal", "opportunity" => opaque(&proposal.opportunity),
            "actor" => opaque(&observed.actor_id), "attempt" => proposal.attempt as u64,
            "handled" => proposal.handled_through, "needs" => proposal.waiting_for_save.unwrap_or(0));
        // Only idle actors reach inspection. A still-pending decision whose
        // job was already admitted (including across restore) cannot be retried.
        if let Some((action, life, revision)) = proposal.route_choice.as_ref()
            && proposal.route_choice == prior.cursor.attempted_route
        {
            discovery::change(
                &self.game,
                &self.saves,
                &observed.actor_id,
                &observed.generation,
                action,
                Operation::EndRouteDecision {
                    life: *life,
                    revision: *revision,
                },
            )
            .await?;
            return Ok(Outcome::Blocked);
        }
        let (at, accepted_cut) = (plan.at(), plan.through());
        drop(plan);
        // The evidence reader's sequence and the writer's cut are different counters.
        // Request this captured cut only for an eligible opportunity or an unserved source.
        // The writer publishes ACK; the simulation clock and model never wait on one another.
        if let Some(sequence) = proposal.evidence_to_save {
            let source_cut = if sequence <= observed.awareness_through {
                observed.accepted_cut
            } else {
                accepted_cut
            };
            self.saves.request_evidence_cut(source_cut)?;
        } else if proposal.attempt {
            self.saves.request_evidence_cut(work.first_cut)?;
        }
        trace!("barrier", "cut" => work.first_cut, "through" => durable_cut);
        if work.first_cut > durable_cut {
            return Ok(Outcome::Done(Inspected {
                advanced_through: None,
                wake: work.wake,
                pending: true,
                resume_page: false,
                capacity_at: None,
                waiting_for_save: None,
                waiting_for_cut: Some(work.first_cut),
            }));
        }

        let read = trigger.clone();
        let actor = observed.actor_id.clone();
        let wanted = proposal.references;
        // Validate the same causal read and obtain its durable watermark
        // together. Never yield for a second world read after taking a slot.
        let Some((mut sources, durably_known)) = capture(&self.game.world, "sources", move |session| {
            if session.clock()?.paused {
                return Ok(None);
            }
            let sources = session.npc_schedule_sources(&read, &actor, &wanted)?;
            let through = session.npc_schedule_durable_identity()?;
            Ok(sources.map(|sources| (sources, through)))
        }).await? else {
            return Ok(Outcome::Stale);
        };
        if let Some(lab) = self.lab_controls() {
            use crate::lab::decisions::runs::Autonomy;
            let (mode, focal, selected) = lab.autonomous_scope();
            if mode == Autonomy::Off
                || (mode == Autonomy::Focal && focal.as_deref() != Some(observed.actor_id.as_str()))
                || selected.is_some_and(|scope| !scope.allows(&observed.actor_id))
            {
                return Ok(Outcome::NoSlot);
            }
        }
        // The source read revalidated this trigger. A newer wake stays in
        // the inbox for the next pass. Treating every publication as stale
        // here could indefinitely postpone work for a moving character.

        let mut wake = WakeTimes {
            inspect_at: proposal.next_at,
            personal_review_at: proposal.personal_review_at,
            discovery_at: work.wake.discovery_at,
        };
        let mut cursor = prior.cursor.clone();
        cursor.fingerprint = Some(proposal.fingerprint.clone());
        cursor.semantic_revision = Some(proposal.semantic_revision.clone());
        cursor.at = now_ms();
        trace!("cursor.timestamp", "at" => cursor.at as u64);
        cursor.reviewed_goals.timed.retain(|id, _| proposal.retained_goal_reviews.timed.binary_search(id).is_ok());
        cursor.reviewed_goals.observed.retain(|id, _| proposal.retained_goal_reviews.observed.binary_search(id).is_ok());
        cursor.reviewed_goals.unsubmitted.timed.retain(|id, _| proposal.retained_unsubmitted_reviews.timed.binary_search(id).is_ok());
        cursor.reviewed_goals.unsubmitted.observed.retain(|id, _| proposal.retained_unsubmitted_reviews.observed.binary_search(id).is_ok());
        let goal_reviews_changed = prior.reconciled_reviews
            || cursor.reviewed_goals != prior.cursor.reviewed_goals;
        let world = observed.world_id.clone();
        let generation = observed.generation.clone();
        let actor = observed.actor_id.clone();
        let prefix_advanced = proposal.handled_through > after;
        if !proposal.attempt {
            // An already owned address or expired trigger can clear the way
            // for a later page. Quiet incidental witnesses need no cursor write.
            let advance = proposal.more && prefix_advanced && sources.references.is_empty();
            if advance
                || cursor.semantic_revision != prior.cursor.semantic_revision
                || proposal.skipped
                || goal_reviews_changed
            {
                if proposal.skipped {
                    cursor.skipped_opportunity = Some(proposal.opportunity);
                }
                if advance {
                    cursor.watermark = Some(proposal.handled_through);
                }
                store
                    .accept_thought(world, generation, actor, prior, cursor, None, None)
                    .await
                    .map_err(WorldError::Commit)?;
            }
            return Ok(Outcome::Done(Inspected {
                advanced_through: advance.then_some(proposal.handled_through),
                waiting_for_cut: None,
                wake,
                pending: (advance || proposal.waiting_for_save.is_some()) && !proposal.skipped,
                resume_page: advance && !proposal.skipped && proposal.waiting_for_save.is_none(),
                capacity_at: proposal.capacity_at,
                waiting_for_save: proposal.waiting_for_save.filter(|_| !proposal.skipped),
            }));
        }
        let id = format!("thought-{}", uuid::Uuid::new_v4());
        trace!("slot.request", "actor" => opaque(&actor), "job" => opaque(&id),
            "opportunity" => opaque(&proposal.opportunity));
        let priority = if observed.last_urgent.is_some() {
            SlotPriority::Foreground
        } else {
            SlotPriority::Ordinary
        };
        let Admission::Accepted(slot) =
            self.slots
                .select(&actor, &id, None, &generation, priority)?
        else {
            return Ok(Outcome::NoSlot);
        };
        trace!("slot.acquired", "job" => opaque(&id));
        let job = AdmittedJob::new(
            ConversationJob {
                id: id.clone(),
                fingerprint: proposal.fingerprint,
                kind: "thought".to_owned(),
                status: SpeechReplyStatus::Queued,
                message: "Considering a semantic event.".into(),
                authority: None,
                player_speech_event_id: None,
                retry_of: None,
                request: JobRequest { composer:None,
                    text: proposal.text,
                    npc_id: actor.clone(),
                    volume: None,
                },
                created_at: cursor.at,
                completed_at: None,
                outcome: None,
            },
            self.game.host.budget(),
        )?;
        cursor.attempted_opportunity = Some(proposal.opportunity);
        cursor.attempted_job_id = Some(id.clone());
        cursor.attempted_route = proposal.route_choice.clone();
        cursor.review_key = proposal.review_key;
        let claims_reviews = proposal.review_context.is_some();
        if let Some(context) = proposal.review_context {
            cursor.reviewed_goals.pending = Some(crate::store::PendingReviews {
                job_id: id.clone(),
                occurrences: proposal.goal_reviews.clone(),
                context,
            });
        }
        let through = after.max(proposal.handled_through).min(durably_known);
        cursor.watermark = Some(through);
        let cue = proposal
            .reflection_cue
            .filter(|_| self.reflection_model.is_some())
            .map(|index| sources.references[index].clone());
        let mut reflection_wake = Wake::default();
        if cue.is_some() {
            reflection_wake = inbox.reflection_wake(&actor)?;
        }
        let discovery = if let Some(interval) = proposal.discovery {
            let ticket = DiscoveryDispatch::new(
                self.game.clone(), self.saves.clone(), &actor, &generation, &id, interval, trigger.clone(),
            )?;
            if !ticket.reserve().await? {
                return Ok(Outcome::Blocked);
            }
            Some(Arc::new(ticket))
        } else {
            None
        };
        store
            .accept_thought(world, generation, actor, prior, cursor, Some(job.clone()), cue)
            .await
            .map_err(WorldError::Commit)?;
        slot.admitted();
        inbox.notify_maintenance(reflection_wake);
        if proposal.discovery.is_some() {
            wake.discovery_at = policy.next_discovery_check(at);
        }
        let controller = self.clone();
        let automatic = AutomaticTrigger {
            route_choice: proposal.route_choice.is_some(),
            read: trigger,
            evidence: proposal.evidence,
            causes: proposal.causes,
            goal_reviews: proposal.goal_reviews,
            discovery: discovery.clone(),
        };
        let route = proposal.route_choice.map(|key| {
            (
                key,
                observed.actor_id.clone(),
                observed.generation.clone(),
                self.game.clone(),
                self.saves.clone(),
            )
        });
        trace!("start", "job" => opaque(&id));
        self.start_job(async move {
            trace!("running", "job" => opaque(&id));
            controller
                .run(
                    slot,
                    job,
                    std::mem::take(&mut sources.references),
                    accepted_cut,
                    None,
                    Some(automatic),
                )
                .await;
            drop(sources);
            if let Some(((action, life, revision), actor, generation, game, saves)) = route {
                // The same journal checks the exact key again. A selection,
                // wait, replacement or expiry already consuming it wins.
                let _ = discovery::change(
                    &game,
                    &saves,
                    &actor,
                    &generation,
                    &action,
                    Operation::EndRouteDecision { life, revision },
                )
                .await;
            }
            if let Some(ticket) = discovery {
                // If the in-flight publication rolled back, the existing
                // scheduler also reconciles the exact reservation on cold open.
                ticket.finish().await;
            }
        })?;
        Ok(Outcome::Done(Inspected {
            advanced_through: (through > after).then_some(through),
            waiting_for_cut: None,
            wake,
            // The slot keeps this actor out of active selection until the job
            // ends. Its release needs one pass to reconcile any review claim.
            pending: claims_reviews || proposal.more || proposal.waiting_for_save.is_some(),
            resume_page: false,
            capacity_at: proposal.capacity_at,
            waiting_for_save: proposal.waiting_for_save,
        }))
    }
}
