//! Funded personal-memory indexing through the ordinary provider dispatcher.

use crate::{
    boot::CurrentServer,
    decision_dispatch::{
        CallFailure, DecisionDispatch, PreparedCall, ProviderDisclosure, decode_embeddings,
    },
    provider_transport::ProviderDestination,
    store::{
        AttemptAdmission, AttemptRequest, CommitError, InferenceClass, Store, StoreError,
        recall::semantic::{Embeddings, SemanticClaim, SemanticScope, SemanticSource, method_source_id},
    },
    world::{DelayedDecisionClock, NpcDisclosure, NpcDisclosureTurn, WorldError},
};
use openlegend_simulation::{
    capture::{NpcPersonalSelection, NpcSourceSelection},
    encoding::{json_record, sha256_hex},
    host::ByteBudget,
    runtime::{NativeWorldSession, RuntimeError, RuntimeMemoryIndex, RuntimeMethodIndex},
};
use serde::Serialize;
use std::{mem::size_of, sync::Arc, time::Duration};
use tokio::{
    sync::watch,
    time::Instant,
};

pub(crate) struct EmbeddingModel {
    pub(super) destination: ProviderDestination,
    pub(super) model: String,
    pub(super) dimensions: usize,
    pub(super) input_usd_per_million: Option<f64>,
    pub(super) reported_aliases: Arc<[String]>,
    pub(super) amount: u64,
    pub(super) ceiling: u64,
    pub(super) background_ceiling: u64,
    pub(super) timeout: Duration,
}

enum IndexRead {
    Memories(RuntimeMemoryIndex),
    Methods(Arc<RuntimeMethodIndex>),
}

impl IndexRead {
    fn texts(&self) -> &[String] {
        match self {
            Self::Memories(read) => read.texts(),
            Self::Methods(read) => read.texts(),
        }
    }

    fn accepted_cut(&self) -> u64 {
        match self {
            Self::Memories(read) => read.accepted_cut(),
            Self::Methods(read) => read.accepted_cut(),
        }
    }

    fn disclose(
        &self,
        turn: NpcDisclosureTurn<'_>,
        start: impl FnOnce(),
    ) -> Result<Result<(), NpcDisclosure>, WorldError> {
        match self {
            Self::Memories(read) => turn.disclose_memory_index(read, start),
            Self::Methods(read) => turn.disclose_method_index(read, start),
        }
    }

    fn current(&self, game: &CurrentServer) -> bool {
        match self {
            Self::Memories(read) => read.sources_current(),
            Self::Methods(read) => game.world.method_index_current(read),
        }
    }
}

struct IndexDisclosure {
    read: Arc<IndexRead>,
    claim: Arc<SemanticClaim>,
}

impl ProviderDisclosure for IndexDisclosure {
    fn reserve<'a>(
        &'a self,
        store: &'a Store,
        request: AttemptRequest,
    ) -> impl std::future::Future<Output = Result<AttemptAdmission, CommitError>> + Send + 'a {
        store.reserve_claimed_model(request, Some(self.claim.clone()))
    }

    fn start(
        &self,
        turn: NpcDisclosureTurn<'_>,
        stopped: &watch::Receiver<bool>,
        start: &mut dyn FnMut(),
    ) -> Result<(), CallFailure> {
        if *stopped.borrow() || self.claim.clock.interrupted() {
            return Err(CallFailure::Cancelled);
        }
        match self.read
            .disclose(turn, start)
            .map_err(CallFailure::World)?
        {
            Ok(()) => Ok(()),
            Err(NpcDisclosure::Busy) => Err(CallFailure::Stale("memory-index-publication-busy")),
            Err(NpcDisclosure::Refused(reason)) => Err(CallFailure::Stale(reason)),
        }
    }
}

/// A durable source-change wake owns one round over the installed NPC roster.
/// One actor consumes at most one paid batch per round. Empty queues sleep.
pub(crate) async fn run(
    director: Arc<super::Director>,
    mut stop: watch::Receiver<bool>,
) {
    let game = &director.game;
    let Some(model) = director.embedding.as_ref().filter(|model| model.background_ceiling >= model.amount) else {
        return;
    };
    let mut releases = director.slots.changes();
    let mut roster = Vec::<Arc<SemanticScope>>::new();
    let mut _roster_custody = None;
    let mut refresh_population = true;
    let mut round = true;
    let mut methods_through = -1_i64;
    let mut pending_methods = Vec::<usize>::new();
    let mut method_scan_attempted = None;
    let mut prefer_methods = true;
    let mut retry_other_family = false;
    while !*stop.borrow() {
        if !round {
            tokio::select! { _ = stop.changed() => return, _ = director.saves.semantic_change() => {} }
            prefer_methods = true;
            retry_other_family = false;
            method_scan_attempted = None;
        }
        round = false;
        // A pause ends this round even if the game resumes before a
        // blocked actor or transport slot opens. Resume sends a fresh wake.
        let clock = game.world.delayed_decision_clock();
        let result = async {
            if clock.interrupted() {
                return Ok((false, false));
            }
            let Some(head) = game.store.protected_edit_head().await? else {
                return Ok((false, false));
            };
            // A change arriving during the scan remains pending. Keep the
            // flag locally until registration has succeeded for every actor.
            refresh_population |= director.saves.take_population_change();
            let new_generation = roster.first().is_none_or(|scope| scope.generation != head.generation);
            if new_generation || refresh_population {
                let population = game
                    .world
                    .capture(NativeWorldSession::npc_schedule_population)
                    .await?;
                let hard = game
                    .world
                    .capture(NativeWorldSession::recall_hard_bytes)
                    .await?;
                let storage = game
                    .host
                    .budget()
                    // One index per deferred actor plus one per newly changed actor.
                    .reserve(population.actors.len() * (size_of::<Arc<SemanticScope>>() + 2 * size_of::<usize>()))
                    .map_err(RuntimeError::from)?;
                let mut registered = Vec::with_capacity(population.actors.len());
                for actor in &population.actors {
                    if *stop.borrow() || clock.interrupted() {
                        return Ok((false, false));
                    }
                    if !new_generation
                        && let Ok(index) = roster.binary_search_by(|scope| scope.actor.cmp(actor))
                    {
                        registered.push(roster[index].clone());
                        continue;
                    }
                    let charge = size_of::<SemanticScope>()
                        + 96
                        + actor.len()
                        + population.world.len()
                        + population.generation.len()
                        + model.model.len();
                    let scope = Arc::new(SemanticScope {
                        _custody: game
                            .host
                            .budget()
                            .reserve(charge)
                            .map_err(RuntimeError::from)?,
                        world: population.world.clone(),
                        generation: population.generation.clone(),
                        actor: actor.clone(),
                        model: model.model.clone(),
                        dimensions: model.dimensions as i64,
                        hard_bytes: hard,
                    });
                    game.store
                        .register_semantic(scope.clone())
                        .await
                        .map_err(WorldError::Commit)?;
                    registered.push(scope);
                }
                registered.sort_unstable_by(|left, right| left.actor.cmp(&right.actor));
                let mut deferred = Vec::with_capacity(2 * registered.len());
                if new_generation {
                    methods_through = -1;
                } else {
                    // A durable head may include the new actor's first
                    // acquisitions before the worker sees the creation wake.
                    // Remap failed actors and cover each new one once.
                    for (i, scope) in registered.iter().enumerate() {
                        match roster.binary_search_by(|old| old.actor.cmp(&scope.actor)) {
                            Ok(old) if pending_methods.binary_search(&old).is_err() => (),
                            _ => deferred.push(i),
                        }
                    }
                }
                pending_methods = deferred;
                roster = registered;
                refresh_population = false;
                method_scan_attempted = None;
                _roster_custody = Some(storage);
            }
            let Some(anchor) = roster.first() else {
                return Ok((false, false));
            };
            let through = i64::try_from(head.revision).map_err(|_| StoreError::Capacity)?;
            let retry_deferred = method_scan_attempted.is_none();
            let scan = methods_through < through && method_scan_attempted != Some(through);
            if scan {
                method_scan_attempted = Some(through);
                let retained = pending_methods.len();
                match changed_methods(game, &roster, anchor, methods_through, through, &stop, &clock, &mut pending_methods).await {
                    Ok(()) if *stop.borrow() || clock.interrupted() => {
                        pending_methods.truncate(retained);
                        return Ok((false, false));
                    }
                    Ok(()) => methods_through = through,
                    Err(error) => {
                        pending_methods.truncate(retained);
                        eprintln!("Method index scan deferred: {error}");
                    }
                }
            }
            // Retry only deferred actors on the next durable wake. A single
            // oversized history must not force retries for every other NPC.
            if !pending_methods.is_empty() && (retry_deferred || scan) {
                method_scan_attempted = Some(through);
                pending_methods.sort_unstable();
                pending_methods.dedup();
                let mut failed = 0;
                for i in 0..pending_methods.len() {
                    if *stop.borrow() || clock.interrupted() {
                        // Preserve failed and unvisited actors in sorted order.
                        pending_methods.drain(failed..i);
                        return Ok((false, false));
                    }
                    let index = pending_methods[i];
                    if let Err(error) = sync_methods(game, roster[index].clone(), through).await {
                        pending_methods[failed] = index;
                        failed += 1;
                        eprintln!("Method index reconciliation deferred: {error}");
                    }
                }
                pending_methods.truncate(failed);
            }
            let mut progress = false;
            let mut had_due = false;
            let mut after = None::<(String, openlegend_simulation::host::ByteReservation)>;
            while !*stop.borrow() && !clock.interrupted() {
                let (cursor, _cursor) = after
                    .take()
                    .map_or((None, None), |(text, storage)| (Some(text), Some(storage)));
                let (mut due, mut custody) =
                    game.store.semantic_due(anchor.clone(), cursor).await?;
                if due.is_empty() {
                    break;
                }
                had_due = true;
                for actor in &due {
                    let Ok(index) = roster.binary_search_by(|scope| scope.actor.cmp(actor)) else {
                        continue;
                    };
                    // Drop the prepared page on transport contention. Only a
                    // pre-claim refusal can return Busy. Wait without a world
                    // read or transaction, then recheck actor capacity and data.
                    loop {
                        if *stop.borrow() || clock.interrupted() {
                            return Ok((false, false));
                        }
                        releases.borrow_and_update();
                        if !director.slots.has_spare_capacity()? {
                            tokio::select! {
                                _ = clock.interruption() => return Ok((false, false)),
                                _ = stop.changed() => return Ok((false, false)),
                                changed = releases.changed() => {
                                    if changed.is_err() { return Ok((false, false)); }
                                }
                            }
                            continue;
                        }
                        let result = batch(game, &director.dispatch, model, roster[index].clone(),
                            prefer_methods, stop.clone(), &clock).await;
                        match result {
                            Ok(ran) => progress |= ran,
                            Err(error) => match error.cause().1 {
                                CallFailure::Transport(crate::network::NetworkError::Busy) => {
                                    tokio::select! {
                                        _ = clock.interruption() => return Ok((false, false)),
                                        _ = stop.changed() => return Ok((false, false)),
                                        _ = director.dispatch.network().wait_for_capacity() => (),
                                    }
                                    continue;
                                }
                                CallFailure::Admission | CallFailure::Existing
                                | CallFailure::Cancelled | CallFailure::Stale(_) => (),
                                _ => eprintln!("Memory embedding attempt stopped: {error}"),
                            },
                        }
                        break;
                    }
                }
                if due.len() < 64 {
                    break;
                }
                let cursor = due.pop().expect("a full due page has a continuation");
                drop(due);
                custody
                    .resize(size_of::<String>() + cursor.capacity())
                    .map_err(RuntimeError::from)?;
                after = Some((cursor, custody));
            }
            Ok::<_, WorldError>((progress, had_due))
        }
        .await;
        match result {
            Ok((progress, had_due)) => {
                // Alternate when both source families are due. If an oversized
                // memory page or a refused batch made no progress, try the
                // other family once before sleeping on the next durable wake.
                prefer_methods = !prefer_methods;
                if progress {
                    retry_other_family = false;
                    round = true;
                } else if had_due && !retry_other_family {
                    retry_other_family = true;
                    round = true;
                }
            }
            Err(error) => eprintln!("Memory embedding work deferred: {error}"),
        }
    }
}

async fn changed_methods(
    game: &Arc<CurrentServer>,
    roster: &[Arc<SemanticScope>],
    anchor: &Arc<SemanticScope>,
    from: i64,
    through: i64,
    stop: &watch::Receiver<bool>,
    clock: &DelayedDecisionClock,
    pending: &mut Vec<usize>,
) -> Result<(), WorldError> {
    let mut after = None::<(String, openlegend_simulation::host::ByteReservation)>;
    loop {
        let (cursor, _cursor_custody) = after.take()
            .map_or((None, None), |(cursor, custody)| (Some(cursor), Some(custody)));
        let (mut actors, mut custody) = game.store.changed_method_actors(
            anchor.clone(), from, through, cursor).await?;
        if *stop.borrow() || clock.interrupted() { return Ok(()); }
        for actor in &actors {
            if let Ok(index) = roster.binary_search_by(|scope| scope.actor.cmp(actor)) {
                pending.push(index);
            }
        }
        if actors.len() < 64 { return Ok(()); }
        let cursor = actors.pop().expect("full changed actor page");
        drop(actors);
        custody.resize(size_of::<String>() + cursor.capacity()).map_err(RuntimeError::from)?;
        // The next read retains this page's final key until it returns.
        after = Some((cursor, custody));
    }
}

async fn sync_methods(game: &Arc<CurrentServer>, scope: Arc<SemanticScope>, before_read: i64) -> Result<(), WorldError> {
    let target = scope.clone();
    let read = game.world.capture(move |world| world.capture_method_index(
        &target.world, &target.generation, &target.actor, None, [8_000, 64_000],
    )).await?;
    #[derive(Serialize)]
    struct Pin<'a> {
        id: String,
        revision: &'a str,
    }
    let Some(read) = read else {
        return Ok(());
    };
    let candidates = read.candidates();
    let size = candidates.iter().try_fold(512usize, |n, candidate| {
        n.checked_add(512 + 8 * (scope.generation.len() + candidate.reference.method.len()
            + candidate.reference.revision.len()))
    }).ok_or(StoreError::Capacity)?;
    let mut custody = game.host.budget().reserve(size).map_err(RuntimeError::from)?;
    let prepared = candidates.iter().map(|candidate| Pin {
        id: method_source_id(&scope.generation, &candidate.reference.method),
        revision: &candidate.reference.revision,
    }).collect::<Vec<_>>();
    let pins = json_record(&prepared).map_err(|_| StoreError::InvalidRecord)?;
    drop(prepared);
    custody.resize(pins.capacity()).map_err(RuntimeError::from)?;
    game.store.sync_methods(scope, before_read, pins, custody).await.map_err(WorldError::Commit)
}

async fn batch(
    game: &Arc<CurrentServer>,
    dispatch: &Arc<DecisionDispatch>,
    model: &EmbeddingModel,
    scope: Arc<SemanticScope>,
    prefer_methods: bool,
    stop: watch::Receiver<bool>,
    clock: &DelayedDecisionClock,
) -> Result<bool, CallFailure> {
    let store_failure = |error| CallFailure::World(WorldError::Storage(error));
    let pending = game
        .store
        .pending_semantic(scope.clone(), prefer_methods)
        .await
        .map_err(store_failure)?;
    if pending.sources.is_empty() {
        return Ok(false);
    }
    let budget = game.host.budget();
    // The method page is size-admitted before queueing, so a large memory
    // page cannot starve it. Both source families share one paid worker.
    let methods = pending.sources[0].is_method();
    let read = if methods {
        let selection = budget
            .reserve(pending.custody.bytes())
            .map_err(|_| store_failure(StoreError::Capacity))?;
        let references = pending.sources.iter().filter_map(|source| match source {
            SemanticSource::Method { reference, .. } => Some(reference.clone()),
            _ => None,
        }).collect::<Vec<_>>();
        let target = scope.clone();
        let read = game.world.capture(move |world| {
            let _selection = selection;
            world.capture_method_index(&target.world, &target.generation, &target.actor,
                Some(&references), [8_000, 64_000])
        }).await.map_err(CallFailure::World)?;
        let Some(read) = read else {
            return Ok(false);
        };
        // A method may have changed after the durable queue scan. Refresh the
        // actor's queued meanings and let any surviving current work proceed
        // in the next round.
        if read.candidates().is_empty() {
            let head = game.store.protected_edit_head().await.map_err(store_failure)?
                .ok_or_else(|| store_failure(StoreError::StaleCut))?;
            let before_read = i64::try_from(head.revision)
                .map_err(|_| store_failure(StoreError::Capacity))?;
            sync_methods(game, scope.clone(), before_read).await.map_err(CallFailure::World)?;
            return Ok(true);
        }
        IndexRead::Methods(read)
    } else {
        let size = pending.custody.bytes()
            .checked_add(pending.sources.len() * size_of::<NpcPersonalSelection>())
            .ok_or_else(|| store_failure(StoreError::Capacity))?;
        let selection = budget.reserve(size).map_err(|_| store_failure(StoreError::Capacity))?;
        let references = NpcSourceSelection {
            personal: pending.sources.iter().filter_map(|source| match source {
                SemanticSource::Personal(reference) => Some(NpcPersonalSelection {
                    reference: reference.clone(),
                    through: None,
                }),
                _ => None,
            }).collect(),
            receipts: Vec::new(),
            consolidation_job: None,
        };
        let prefix = game.store.summary_memory_prefix();
        let prefix_custody = budget.reserve(prefix.len()).map_err(|_| store_failure(StoreError::Capacity))?;
        let prefix = prefix.to_owned();
        let target = scope.clone();
        let read = game.world.prepare_actor_read(
            game.clone(),
            move |world| {
                let _prefix = prefix_custody;
                world.prepare_memory_index(&target.world, &target.generation, &target.actor,
                    references, selection, prefix, [8_000, 64_000])
            },
            NativeWorldSession::begin_memory_index,
            NativeWorldSession::step_memory_index,
        ).await.map_err(CallFailure::World)?;
        IndexRead::Memories(read)
    };
    let read = Arc::new(read);
    if read.texts().is_empty() {
        return Ok(false);
    }
    let mut claim_storage = pending.custody;
    claim_storage.resize(
        claim_storage.bytes() + 512 + read.texts().len()
            * (size_of::<usize>() + size_of::<&str>() + size_of::<SemanticSource>()),
    ).map_err(|_| store_failure(StoreError::Capacity))?;
    let mut claimed = Vec::with_capacity(read.texts().len());
    match read.as_ref() {
        IndexRead::Memories(read) => {
            claimed.extend(pending.sources.into_iter().enumerate().filter_map(|(ordinal, source)| {
                read.ordinals().binary_search(&ordinal).is_ok().then_some(source)
            }));
        }
        IndexRead::Methods(read) => {
            // Text order is the captured library order. Claim the same exact
            // references, so embedding rows cannot be assigned by a list offset.
            let mut remaining = pending.sources;
            for candidate in read.candidates() {
                let index = remaining.iter().position(|source| matches!(source,
                    SemanticSource::Method { reference, .. } if reference == &candidate.reference))
                    .ok_or_else(|| store_failure(StoreError::InvalidRecord))?;
                claimed.push(remaining.swap_remove(index));
            }
        }
    }
    let texts = read.texts().iter().map(String::as_str).collect::<Vec<_>>();
    let claim = SemanticClaim::new(scope, clock.clone(), claimed, claim_storage)
        .map_err(store_failure)?;
    let request_id = format!("memory-index:{}", uuid::Uuid::new_v4());
    let deadline = Instant::now() + model.timeout;
    let (request, context_digest) = model.request(&texts, &request_id, budget)?;
    let count = texts.len();
    let dimensions = model.dimensions;
    let price = model.input_usd_per_million;
    let priced_model = model.model.clone();
    let aliases = model.reported_aliases.clone();
    let decode_budget = budget.clone();
    let vectors = dispatch
        .submit(
            PreparedCall {
                request,
                allowance: AttemptRequest {
                    id: request_id.clone(),
                    actor: claim.scope.actor.clone(),
                    job: request_id.clone(),
                    provider: InferenceClass::OpenAi,
                    category: "preparation",
                    stage: "memory-index",
                    level: None,
                    background: true,
                    amount: model.amount,
                    ceiling: model.background_ceiling,
                },
                requested_model: model.model.clone(),
                context_digest,
                macrofold_billing_mode: None,
                deadline,
                evidence_cut: read.accepted_cut(),
                preview: None,
            },
            IndexDisclosure {
                read: read.clone(),
                claim: claim.clone(),
            },
            stop.clone(),
            move |body, http| {
                decode_embeddings(
                    body,
                    http,
                    count,
                    dimensions,
                    price.map(|price| (priced_model.as_str(), &aliases[..], price)),
                    &decode_budget,
                )
            },
        )
        .await?;
    publish(game, read, claim, request_id, vectors, stop, deadline).await?;
    Ok(true)
}

/// Keep one paid result while an overlapping edit settles. Recheck only
/// the purchased meanings and never retry an uncertain database commit.
async fn publish(
    game: &Arc<CurrentServer>,
    mut read: Arc<IndexRead>,
    mut claim: Arc<SemanticClaim>,
    request_id: String,
    vectors: Embeddings,
    mut stop: watch::Receiver<bool>,
    deadline: Instant,
) -> Result<(), CallFailure> {
    let mut vectors = Arc::new(vectors);
    let mut refreshed = false;
    loop {
        if *stop.borrow() || claim.clock.interrupted() {
            return Err(CallFailure::Cancelled);
        }
        let turn = game.world.npc_disclosure_turn().await.map_err(CallFailure::World)?;
        let result = match read.disclose(turn, || ()).map_err(CallFailure::World)? {
            Ok(()) => {
                let current_game = game.clone();
                let current = read.clone();
                let stopped = stop.clone();
                game.store.publish_semantic(
                    claim.clone(), request_id.clone(), vectors.clone(),
                    move || !*stopped.borrow() && current.current(&current_game),
                ).await.map_err(CallFailure::Commit)
            }
            Err(NpcDisclosure::Busy) => Err(CallFailure::Stale("memory-index-publication-busy")),
            Err(NpcDisclosure::Refused(reason)) => Err(CallFailure::Stale(reason)),
        };
        // The edit may start during the world-turn wait or even inside
        // the SQL transaction. Only one local recheck, after no write or
        // a confirmed rollback. Any further churn fails closed.
        let IndexRead::Methods(old) = read.as_ref() else { return result };
        if refreshed || !matches!(result,
            Err(CallFailure::Stale("source-edit-pending" | "method-index-source-changed"))
            | Err(CallFailure::Commit(CommitError::RolledBack(StoreError::StaleCut)))
        ) {
            return result;
        }
        refreshed = true;
        tokio::select! {
            biased;
            _ = stop.changed() => return Err(CallFailure::Cancelled),
            _ = claim.clock.interruption() => return Err(CallFailure::Cancelled),
            _ = tokio::time::sleep_until(deadline) => return result,
            ready = game.world.wait_for_source_edit(old.actor_id()) => ready.map_err(CallFailure::World)?,
        }
        let prior = old.clone();
        let fresh = game.world.capture(move |world| world.refresh_method_index(&prior))
            .await.map_err(CallFailure::World)?
            .ok_or(CallFailure::Stale("method-index-source-changed"))?;
        if fresh.candidates().len() != old.candidates().len() {
            claim = claim.retain_methods(
                Arc::get_mut(&mut vectors).ok_or(CallFailure::Invalid)?,
                |reference| fresh.candidates().iter().any(|item| &item.reference == reference),
            ).map_err(|error| CallFailure::World(WorldError::Storage(error)))?;
        }
        read = Arc::new(IndexRead::Methods(fresh));
    }
}

impl EmbeddingModel {
    pub(super) fn request(
        &self,
        texts: &impl Serialize,
        id: &str,
        budget: &ByteBudget,
    ) -> Result<(crate::provider_transport::PreparedProviderRequest, String), CallFailure> {
        #[derive(Serialize)]
        struct Input<'a, T> {
            model: &'a str,
            input: &'a T,
            dimensions: usize,
            encoding_format: &'static str,
        }
        let _digest = budget
            .reserve(
                128 + 3 * openlegend_simulation::encoding::json_record_len(texts)
                    .map_err(|_| CallFailure::Invalid)?,
            )
            .map_err(|_| CallFailure::Invalid)?;
        let digest = sha256_hex(
            json_record(texts)
                .map_err(|_| CallFailure::Invalid)?
                .as_bytes(),
        );
        let body = Input {
            model: &self.model,
            input: texts,
            dimensions: self.dimensions,
            encoding_format: "float",
        };
        Ok((self.destination.inference(&body, Some(id), budget)?, digest))
    }
}
