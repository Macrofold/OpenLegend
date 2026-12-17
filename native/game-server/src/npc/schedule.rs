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
    wake: WakeTimes,
    first_cut: u64,
    dirty_since: Option<Instant>,
    order: u64,
    reported_capacity_at: Option<u64>,
    waiting_for_save: Option<u64>,
    waiting_for_cut: Option<u64>,
    _entry_custody: ByteReservation,
}

#[derive(Clone, Copy)]
struct WakeTimes {
    inspect_at: f64,
    personal_review_at: Option<f64>,
    discovery_at: f64,
}

struct Inspected {
    wake: WakeTimes,
    pending: bool,
    advance: bool,
    capacity_at: Option<u64>,
    waiting_for_save: Option<u64>,
    waiting_for_cut: Option<u64>,
}

#[derive(Default)]
struct Queue {
    world: String,
    generation: String,
    next_order: u64,
    work: HashMap<String, ResidentWork>,
    dirty: IndexMap<String, ByteReservation>,
}

impl Queue {
    fn refresh(
        &mut self,
        observed: NpcQueueInputs,
        policy: &SchedulingPolicy,
        budget: &ByteBudget,
    ) -> Result<(), RuntimeError> {
        let actor = &observed.actor_id;
        if !observed.enrolled
            || observed.generation != self.generation
            || observed.world_id != self.world
        {
            self.work.remove(actor);
            return Ok(());
        }
        if let Some(previous) = self.work.get_mut(actor) {
            if previous.observed.physical_life != observed.physical_life
                || previous.observed.values != observed.values
                || previous.observed.dependency_token != observed.dependency_token
            {
                if previous.dirty_since.is_none() {
                    previous.dirty_since = Some(Instant::now());
                    previous.first_cut = observed.accepted_cut;
                }
                let urgency = previous.observed.urgency.max(observed.urgency);
                previous.observed = observed;
                previous.observed.urgency = urgency;
                previous.waiting_for_save = None;
                previous.waiting_for_cut = None;
                previous.wake.personal_review_at = None;
            } else if observed.awareness_through > previous.observed.awareness_through {
                previous.observed.awareness_through = observed.awareness_through;
                previous.observed.accepted_cut = observed.accepted_cut;
            }
        } else {
            let storage = budget.reserve(actor.len().checked_add(512).ok_or(CapacityError)?)?;
            self.work.try_reserve(1).map_err(|_| CapacityError)?;
            self.next_order += 1;
            self.work.insert(
                actor.clone(),
                ResidentWork {
                    first_cut: observed.accepted_cut,
                    wake: WakeTimes {
                        inspect_at: f64::INFINITY,
                        personal_review_at: None,
                        discovery_at: policy.next_discovery_check(observed.at),
                    },
                    observed,
                    dirty_since: Some(Instant::now()),
                    order: self.next_order,
                    reported_capacity_at: None,
                    waiting_for_save: None,
                    waiting_for_cut: None,
                    _entry_custody: storage,
                },
            );
        }
        Ok(())
    }

    fn acknowledge(&mut self, actor: &str, result: Inspected) {
        if let Some(work) = self.work.get_mut(actor) {
            work.waiting_for_cut = result.waiting_for_cut;
            if result.waiting_for_cut.is_some() {
                // Keep the actor's priority until the shared writer confirms this exact prefix.
                return;
            }
            work.dirty_since = if result.pending {
                if result.advance {
                    Some(Instant::now())
                } else {
                    work.dirty_since.or_else(|| Some(Instant::now()))
                }
            } else {
                None
            };
            if let Some(sequence) = result.capacity_at
                && work.reported_capacity_at != Some(sequence)
            {
                eprintln!(
                    "NPC scheduling: a required evidence group exceeds capacity at sequence {sequence}"
                );
            }
            work.reported_capacity_at = result.capacity_at;
            work.waiting_for_save = result.waiting_for_save;
            work.observed.urgency = 0.;
            work.wake = result.wake;
        }
    }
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
        let mut queue = Queue::default();
        loop {
            if *stop.borrow() {
                return;
            }
            // A pass can be committing the next opportunity and its durable
            // job together. Stop between passes so COMMIT keeps its owner.
            let durable_cut = saved.borrow_and_update().through;
            let result = self.scheduling_pass(&inbox, &mut queue, durable_cut).await;
            match result {
                Ok(true) => {
                    tokio::task::yield_now().await;
                    continue;
                }
                Ok(false)
                | Err(WorldError::Host(
                    openlegend_world_host::pool::HostError::Busy
                    | openlegend_world_host::pool::HostError::Capacity,
                ))
                | Err(WorldError::Fence(openlegend_simulation::host::FenceError::Busy))
                | Err(WorldError::Storage(StoreError::Capacity | StoreError::StaleCut))
                | Err(WorldError::Commit(CommitError::RolledBack(
                    StoreError::Capacity | StoreError::StaleCut,
                ))) => {
                    // A refused attempt leaves the wake unacknowledged. Only
                    // a confirmed rollback is eligible for a later pass.
                }
                Err(WorldError::Simulation(error)) if error.is_busy() || error.is_capacity() => {}
                Err(error) => {
                    eprintln!("NPC scheduling stopped: {error}");
                    return;
                }
            }
            tokio::select! {
                _ = stop.changed() => return,
                changed = publications.changed() => if changed.is_err() { return; },
                changed = saved.changed() => if changed.is_err() { return; },
                changed = slots.changed() => if changed.is_err() { return; },
            }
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
        let (generation, clock, saved_sequence) = self
            .game
            .world
            .capture(|session| {
                Ok((
                    session.accepted_progress()?.generation.to_owned(),
                    session.clock()?,
                    session.npc_schedule_durable_identity()?,
                ))
            })
            .await?;
        let wake = inbox.take();
        let complete = wake.all;
        queue.dirty.extend(
            wake.actors
                .into_iter()
                .map(|(actor, wake)| (actor, wake.custody)),
        );
        if queue.generation != generation || complete || queue.world.is_empty() {
            let population = self
                .game
                .world
                .capture(|session| session.npc_schedule_population())
                .await?;
            if queue.generation != population.generation {
                *queue = Queue {
                    world: population.world.clone(),
                    generation: population.generation.clone(),
                    ..Queue::default()
                };
            }
            for actor in &population.actors {
                if !queue.dirty.contains_key(actor) {
                    queue.dirty.insert(
                        actor.clone(),
                        inbox
                            .budget
                            .reserve(512 + actor.len())
                            .map_err(RuntimeError::from)?,
                    );
                }
            }
        }
        if clock.paused {
            return Ok(false);
        }

        for _ in 0..policy.reads_per_pass {
            let Some((actor, _wake)) = queue.dirty.get_index(0) else {
                break;
            };
            let baseline = queue
                .work
                .get(actor)
                .map(|work| work.observed.awareness_through);
            let selection = policy.selection;
            let actor_id = actor.clone();
            let read = self
                .game
                .world
                .capture(move |session| {
                    if session.npc_schedule_enrolled(&actor_id)? {
                        session
                            .read_npc_queue_inputs_direct(actor_id, baseline, selection)
                            .map(Some)
                    } else {
                        Ok(None)
                    }
                })
                .await?;
            let Some(inputs) = read else {
                queue.work.remove(actor);
                queue.dirty.shift_remove_index(0);
                continue;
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
            queue.refresh(inputs, policy, &inbox.budget)?;
            queue.dirty.shift_remove_index(0);
        }

        let now = Instant::now();
        let work = self.slots.with_background_availability(|available| {
            let mut best = None;
            for work in queue.work.values_mut() {
                let actor = &work.observed.actor_id;
                if !work.observed.eligible
                    || (autonomy == Autonomy::Focal && focal.as_deref() != Some(actor.as_str()))
                    || participants.as_ref().is_some_and(|selected| !selected.allows(actor))
                    || work.waiting_for_cut.is_some_and(|cut| cut > durable_cut)
                    || work.waiting_for_save.is_some_and(|sequence| sequence > saved_sequence)
                    || (work.dirty_since.is_none() && work.wake.inspect_at > clock.at)
                {
                    continue;
                }
                // Game time makes a timer eligible. Monotonic readiness and
                // the enrollment order still break ties within each rank.
                let since = *work.dirty_since.get_or_insert(now);
                let urgent = work.observed.urgency >= policy.urgent;
                let aged = now.saturating_duration_since(since).as_millis() >= policy.aging_ms as u128;
                let tier = if urgent || aged {
                    2
                } else if work.wake.personal_review_at.is_some_and(|at| at <= clock.at) {
                    1
                } else {
                    0
                };
                let rank = (Reverse(tier), since, work.order);
                if best.as_ref().is_none_or(|(other, _)| rank < *other) && available(actor, urgent) {
                    best = Some((rank, &*work));
                }
            }
            best.map(|(_, work)| work)
        })?;
        if let Some(work) = work {
            let actor = work.observed.actor_id.clone();
            let had_review_hint = work.wake.personal_review_at.is_some();
            if let Some(result) = self.inspect_work(work, policy, inbox, durable_cut).await? {
                let next = result.waiting_for_cut.is_some() || result.pending && result.advance;
                queue.acknowledge(&actor, result);
                return Ok(next);
            }
            // A refused inspection must not retain preference from an old read.
            if had_review_hint && let Some(work) = queue.work.get_mut(&actor) {
                work.wake.personal_review_at = None;
            }
        }
        Ok(false)
    }

    async fn inspect_work(
        self: &Arc<Self>,
        work: &ResidentWork,
        policy: &SchedulingPolicy,
        inbox: &ScheduleInbox,
        durable_cut: u64,
    ) -> Result<Option<Inspected>, WorldError> {
        let observed = &work.observed;
        let store = &self.game.store;
        let prior = store
            .thought_read(
                observed.world_id.clone(),
                observed.generation.clone(),
                observed.actor_id.clone(),
                observed.physical_life,
            )
            .await?;
        let actor = observed.actor_id.clone();
        let after = prior.cursor.watermark.unwrap_or(0);
        let weighed = Some(observed.awareness_through);
        let selection = policy.selection;
        let (trigger, facts, prior) = self
            .game
            .world
            .capture(move |session| {
                let reviewed = &prior.cursor.reviewed_goals;
                let (trigger, facts) = session.read_npc_schedule(
                    actor, after, weighed, selection, &reviewed.timed, &reviewed.observed,
                    &reviewed.unsubmitted,
                )?;
                Ok((trigger, facts, prior))
            })
            .await?;
        if !trigger.matches_queue(observed) {
            return Ok(None);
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
        let proposal = plan
            .propose(
                policy,
                &prior,
                trigger.schedule_causes(),
                work.wake.discovery_at,
            )
            .map_err(RuntimeError::application_refused)?;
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
            return Ok(None);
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
        if work.first_cut > durable_cut {
            return Ok(Some(Inspected {
                wake: work.wake,
                pending: true,
                advance: false,
                capacity_at: None,
                waiting_for_save: None,
                waiting_for_cut: Some(work.first_cut),
            }));
        }

        let read = trigger.clone();
        let actor = observed.actor_id.clone();
        let wanted = proposal.references.clone();
        let Some(mut sources) = self
            .game
            .world
            .capture(move |session| session.npc_schedule_sources(&read, &actor, &wanted))
            .await?
        else {
            return Ok(None);
        };

        let mut wake = WakeTimes {
            inspect_at: proposal.next_at,
            personal_review_at: proposal.personal_review_at,
            discovery_at: work.wake.discovery_at,
        };
        let mut cursor = prior.cursor.clone();
        cursor.fingerprint = Some(proposal.fingerprint.clone());
        cursor.semantic_revision = Some(proposal.semantic_revision.clone());
        cursor.at = now_ms();
        cursor.reviewed_goals.timed.retain(|id, _| proposal.retained_goal_reviews.timed.binary_search(id).is_ok());
        cursor.reviewed_goals.observed.retain(|id, _| proposal.retained_goal_reviews.observed.binary_search(id).is_ok());
        cursor.reviewed_goals.unsubmitted.timed.retain(|id, _| proposal.retained_unsubmitted_reviews.timed.binary_search(id).is_ok());
        cursor.reviewed_goals.unsubmitted.observed.retain(|id, _| proposal.retained_unsubmitted_reviews.observed.binary_search(id).is_ok());
        let goal_reviews_changed = prior.reconciled_reviews
            || cursor.reviewed_goals != prior.cursor.reviewed_goals;
        let world = observed.world_id.clone();
        let generation = observed.generation.clone();
        let actor = observed.actor_id.clone();
        let prefix_advanced = proposal.handled_through > prior.cursor.watermark.unwrap_or(0);
        if !proposal.attempt {
            // An already owned address or expired trigger can clear the way
            // for a later page. Quiet incidental witnesses need no cursor write.
            let advance = proposal.more && prefix_advanced && proposal.references.is_empty();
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
            return Ok(Some(Inspected {
                waiting_for_cut: None,
                wake,
                pending: (advance || proposal.waiting_for_save.is_some()) && !proposal.skipped,
                advance: advance && proposal.waiting_for_save.is_none(),
                capacity_at: proposal.capacity_at,
                waiting_for_save: proposal.waiting_for_save.filter(|_| !proposal.skipped),
            }));
        }
        let id = format!("thought-{}", uuid::Uuid::new_v4());
        let priority = if observed.urgency >= policy.urgent {
            SlotPriority::Foreground
        } else {
            SlotPriority::Ordinary
        };
        let Admission::Accepted(slot) =
            self.slots
                .select(&actor, &id, None, &generation, priority)?
        else {
            return Ok(None);
        };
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
        let durably_known = self
            .game
            .world
            .capture(|session| session.npc_schedule_durable_identity())
            .await?;
        cursor.watermark = Some(
            prior
                .cursor
                .watermark
                .unwrap_or(0)
                .max(proposal.handled_through)
                .min(durably_known),
        );
        let cue = proposal
            .reflection_cue
            .filter(|_| {
                self.models
                    .as_ref()
                    .is_some_and(|models| models.routes.fast.is_some())
            })
            .map(|index| sources.references[index].clone());
        let mut reflection_wake = Wake::default();
        if cue.is_some() && self.reflection_model.is_some() {
            reflection_wake = inbox.reflection_wake(&actor)?;
        }
        let discovery = if let Some(interval) = proposal.discovery {
            let ticket = DiscoveryDispatch::new(
                self.game.clone(), self.saves.clone(), &actor, &generation, &id, interval, trigger.clone(),
            )?;
            if !ticket.reserve().await? {
                return Ok(None);
            }
            Some(Arc::new(ticket))
        } else {
            None
        };
        store
            .accept_thought(world, generation, actor, prior, cursor, Some(job.clone()), cue)
            .await
            .map_err(WorldError::Commit)?;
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
        self.start_job(async move {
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
        Ok(Some(Inspected {
            waiting_for_cut: None,
            wake,
            // The slot keeps this actor out of active selection until the job
            // ends. Its release needs one pass to reconcile any review claim.
            pending: claims_reviews || proposal.more,
            advance: proposal.more && proposal.waiting_for_save.is_none(),
            capacity_at: proposal.capacity_at,
            waiting_for_save: proposal.waiting_for_save,
        }))
    }
}
