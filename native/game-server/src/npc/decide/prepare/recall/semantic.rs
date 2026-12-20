//! Optional large-history retrieval. The funded query is private to the
//! decision's actor, and ranking returns exact candidate versions only.

use super::{
    super::{PersonalSource, personal_time, prompt_text},
    *,
};
use crate::{
    authority::{Authority, AuthorizedScope, Capability},
    decision_dispatch::{PreparedCall, ProviderDisclosure, decode_embeddings},
    store::{
        AttemptRequest, CommitError, InferenceClass, StoreError,
        recall::semantic::{SemanticQuery, SemanticScope},
    },
    world::{NpcDisclosure, NpcDisclosureTurn, WorldError},
};
use openlegend_simulation::{
    encoding::{json_record, sha256_hex},
    experience::PersonalSourceRef,
    narration::native_text,
    runtime::{RuntimeNpcConsumer, RuntimeNpcDecisionOrigin, RuntimeNpcSelfPrompt},
};
use serde::Serialize;
use tokio::sync::watch;

const QUERY_BYTES: usize = 8_000;

#[derive(Clone)]
struct QueryDisclosure {
    read: Arc<RuntimeNpcRead>,
    consumer: RuntimeNpcConsumer,
    player: Option<(Arc<Authority>, Arc<AuthorizedScope>)>,
    discovery: Option<Arc<crate::npc::discovery::DiscoveryDispatch>>,
}

impl QueryDisclosure {
    async fn recheck(&self, game: &CurrentServer, work: &Work) -> Result<(), CallFailure> {
        let turn = game
            .world
            .npc_disclosure_turn()
            .await
            .map_err(CallFailure::World)?;
        self.start(turn, &work.cancellation, &mut || ())
    }
}

impl ProviderDisclosure for QueryDisclosure {
    fn network_wait_until(&self, deadline: tokio::time::Instant) -> Option<tokio::time::Instant> {
        Some(deadline)
    }

    fn signed_source(&self) -> Option<&crate::authority::AuthorizedScope> {
        self.player.as_ref().map(|(_, scope)| scope.as_ref())
    }

    fn discovery(&self) -> Option<&crate::npc::discovery::DiscoveryDispatch> {
        self.discovery.as_deref()
    }

    fn start(
        &self,
        turn: NpcDisclosureTurn<'_>,
        stop: &watch::Receiver<bool>,
        start: &mut dyn FnMut(),
    ) -> Result<(), CallFailure> {
        if *stop.borrow() {
            return Err(CallFailure::Cancelled);
        }
        let send = || match turn
            .disclose_memory_query(&self.read, self.consumer, start)
            .map_err(CallFailure::World)?
        {
            Ok(()) => Ok(()),
            Err(NpcDisclosure::Busy) => Err(CallFailure::Stale("memory-query-publication-busy")),
            Err(NpcDisclosure::Refused(reason)) => Err(CallFailure::Stale(reason)),
        };
        match &self.player {
            Some((authority, scope)) => authority
                .current(scope, Capability::Play, true, |_, _| send())
                .map_err(CallFailure::Authority)?,
            None => send(),
        }
    }
}

/// One optional query per decision. A failed or unavailable attempt cannot
/// be repeated when the other source family later encounters overflow.
#[derive(Default)]
pub(super) struct DecisionQuery {
    attempted: bool,
    vector: Option<Arc<SemanticQuery>>,
}

fn scope(
    game: &CurrentServer,
    model: &EmbeddingModel,
    origin: &RuntimeNpcDecisionOrigin<'_>,
) -> Result<Arc<SemanticScope>, CallFailure> {
    let budget = game.host.budget();
    let scope = Arc::new(SemanticScope {
        _custody: budget
            .reserve(
                size_of::<SemanticScope>()
                    + 96
                    + origin.world_id.len()
                    + origin.generation.len()
                    + origin.actor_id.len()
                    + model.model.len(),
            )
            .map_err(capacity)?,
        world: origin.world_id.to_owned(),
        generation: origin.generation.to_owned(),
        actor: origin.actor_id.to_owned(),
        model: model.model.clone(),
        dimensions: model.dimensions as i64,
        hard_bytes: 0,
    });
    Ok(scope)
}

pub(super) async fn rank(
    game: &Arc<CurrentServer>,
    dispatch: &Arc<DecisionDispatch>,
    model: &EmbeddingModel,
    work: &Work,
    origin: &RuntimeNpcDecisionOrigin<'_>,
    shared: &mut DecisionQuery,
) -> Result<Option<(Vec<PersonalSourceRef>, ByteReservation)>, CallFailure> {
    let scope = scope(game, model, origin)?;
    if !game
        .store
        .semantic_query_needed(scope.clone(), origin.at, origin.identity_through)
        .await
        .map_err(store_failure)?
    {
        return Ok(None);
    }
    let Some(query) = shared
        .get(game, dispatch, model, scope.clone(), work)
        .await?
    else {
        return Ok(None);
    };
    ensure_running(work)?;
    let ranked = game
        .store
        .semantic_recall(scope, origin.at, origin.identity_through, query)
        .await
        .map_err(store_failure)?;
    Ok(Some(ranked))
}

impl DecisionQuery {
    async fn get(
        &mut self,
        game: &Arc<CurrentServer>,
        dispatch: &Arc<DecisionDispatch>,
        model: &EmbeddingModel,
        scope: Arc<SemanticScope>,
        work: &Work,
    ) -> Result<Option<Arc<SemanticQuery>>, CallFailure> {
        if self.attempted {
            return Ok(self.vector.clone());
        }
        self.attempted = true;
        let query = match query_vector(game, dispatch, model, scope, work).await {
            Ok(Some(query)) => query,
            Ok(None) => return Ok(None),
            Err(error)
                if matches!(
                    error.cause().1,
                    CallFailure::Admission
                        | CallFailure::Existing
                        | CallFailure::Refused(_)
                        | CallFailure::Invalid
                        | CallFailure::Transport(_)
                        | CallFailure::DecodeBusy
                        | CallFailure::Stale("memory-query-publication-busy")
                ) =>
            {
                return Ok(None);
            }
            Err(error) => return Err(error),
        };
        self.vector = Some(query.clone());
        Ok(Some(query))
    }
}

/// Look up only the eligible, individually fitting acquisition revisions.
/// Reuse the memory query when available and avoid buying an embedding for
/// an empty or pending index. Order equal distances by supplied neutral key.
pub(super) async fn rank_methods(
    game: &Arc<CurrentServer>,
    dispatch: &Arc<DecisionDispatch>,
    model: &EmbeddingModel,
    work: &Work,
    origin: &RuntimeNpcDecisionOrigin<'_>,
    shared: &mut DecisionQuery,
    methods: Vec<(String, String)>,
) -> Result<Vec<usize>, CallFailure> {
    if methods.is_empty() || (shared.attempted && shared.vector.is_none()) {
        return Ok(Vec::new());
    }
    let scope = scope(game, model, origin)?;
    let keys = Arc::new(methods);
    if !shared.attempted
        && game
            .store
            .method_vector_order(scope.clone(), keys.clone(), None)
            .await
            .map_err(store_failure)?
            .is_empty()
    {
        return Ok(Vec::new());
    }
    let Some(query) = shared
        .get(game, dispatch, model, scope.clone(), work)
        .await?
    else {
        return Ok(Vec::new());
    };
    ensure_running(work)?;
    game.store
        .method_vector_order(scope, keys, Some(query))
        .await
        .map_err(store_failure)
}

async fn query_vector(
    game: &Arc<CurrentServer>,
    dispatch: &Arc<DecisionDispatch>,
    model: &EmbeddingModel,
    scope: Arc<SemanticScope>,
    work: &Work,
) -> Result<Option<Arc<SemanticQuery>>, CallFailure> {
    ensure_running(work)?;
    let budget = game.host.budget();
    let consumer = consumer(work);
    let mut read = game
        .world
        .capture_npc_recall(
            game.clone(),
            &work.actor,
            consumer.as_str(),
            false,
            // The embedding hint uses reviewed goals. It never reads thought bodies.
            &work.reviewing_personal_sources(false),
        )
        .await
        .map_err(CallFailure::World)?;
    let origin = read.decision_origin();
    if origin.generation != scope.generation
        || origin.world_id != scope.world
        || origin.actor_id != scope.actor
    {
        return Err(CallFailure::Stale("memory-query-scope"));
    }
    if !work.source.is_empty() {
        let size = work
            .source
            .iter()
            .try_fold(0usize, |bytes, source| {
                bytes
                    .checked_add(size_of::<NpcPersonalSelection>())?
                    .checked_add(source.id.len())?
                    .checked_add(source.revision.len())
            })
            .ok_or_else(|| capacity(CapacityError))?;
        let custody = budget.reserve(size).map_err(capacity)?;
        let select = NpcSourceSelection {
            personal: work
                .source
                .iter()
                .cloned()
                .map(|reference| NpcPersonalSelection {
                    reference,
                    through: None,
                })
                .collect(),
            receipts: Vec::new(),
            consolidation_job: None,
        };
        read = game
            .world
            .select_npc_sources(game.clone(), read, select, custody)
            .await
            .map_err(CallFailure::World)?;
    }
    let data = if work.source.is_empty() {
        None
    } else {
        Some(read.personal_sources(budget).map_err(packet_failure)?)
    };
    if data
        .as_ref()
        .is_some_and(|data| !data.unavailable_personal.is_empty())
    {
        return Err(CallFailure::Stale("memory-query-source-changed"));
    }
    let own = read
        .current_self()
        .map_err(packet_failure)?
        .prompt()
        .ok_or(CallFailure::Invalid)?;
    let size = own
        .projection_bytes()
        .and_then(|n| {
            n.checked_add(2 * QUERY_BYTES)?.checked_add(
                data.as_ref()
                    .map_or(0, PersonalSources::admitted_bytes)
                    .checked_mul(8)?,
            )
        })
        .ok_or_else(|| capacity(CapacityError))?;
    let _render = budget.reserve(size).map_err(capacity)?;
    let Some(query) = query_text(work, &read, own, data.as_ref())? else {
        return Ok(None);
    };
    #[derive(Serialize)]
    struct CacheIdentity<'a> {
        query: &'a str,
        generation: &'a str,
    }
    let digest = sha256_hex(
        json_record(&CacheIdentity {
            query: &query,
            generation: &scope.generation,
        })
        .map_err(invalid)?
        .as_bytes(),
    );
    drop(data);
    let evidence_cut = read.accepted_cut();
    let permit = QueryDisclosure {
        read: Arc::new(read),
        consumer,
        player: work.permit.clone(),
        discovery: work.discovery(),
    };
    if let Some(cached) = game
        .store
        .cached_semantic_query(scope.clone(), digest.clone())
        .await
        .map_err(store_failure)?
    {
        permit.recheck(game, work).await?;
        return Ok(Some(cached));
    }
    // Autonomous recall can reuse a cached vector even when the remaining
    // funds are protected for the player's next exchange.
    let background = work.permit.is_none();
    let ceiling = if background {
        model.background_ceiling
    } else {
        model.ceiling
    };
    if model.amount > ceiling {
        return Ok(None);
    }
    let id = format!("{}:memory-query", work.job.job.id);
    let (request, context_digest) = model.request(&[query.as_str()], &id, budget)?;
    let dimensions = model.dimensions;
    let price = model.input_usd_per_million;
    let priced_model = model.model.clone();
    let aliases = model.reported_aliases.clone();
    let decode_budget = budget.clone();
    let vector = dispatch
        .submit(
            PreparedCall {
                request,
                allowance: AttemptRequest {
                    id,
                    actor: work.actor.clone(),
                    job: work.job.job.id.clone(),
                    provider: InferenceClass::OpenAi,
                    category: "preparation",
                    stage: "memory-query",
                    level: None,
                    background,
                    amount: model.amount,
                    ceiling,
                },
                requested_model: model.model.clone(),
                context_digest,
                macrofold_billing_mode: None,
                deadline: work.deadline(),
                evidence_cut,
                preview: None,
            },
            permit.clone(),
            work.cancellation.clone(),
            move |body, http| {
                decode_embeddings(
                    body,
                    http,
                    1,
                    dimensions,
                    price.map(|price| (priced_model.as_str(), &aliases[..], price)),
                    &decode_budget,
                )
            },
        )
        .await?;
    ensure_running(work)?;
    permit.recheck(game, work).await?;
    let vector = SemanticQuery::prepare(vector, scope.dimensions, budget).map_err(store_failure)?;
    let world = game.world.clone();
    let stop = work.cancellation.clone();
    let player = work.permit.clone();
    let read = permit.read.clone();
    let saved = game
        .store
        .save_semantic_query(scope, digest, vector.clone(), move || {
            if *stop.borrow() {
                return false;
            }
            let current = || world.memory_query_current(&read, consumer);
            match &player {
                Some((authority, scope)) => authority
                    .current(scope, Capability::Play, true, |_, _| current())
                    .unwrap_or(false),
                None => current(),
            }
        })
        .await;
    match saved {
        Ok(()) => (),
        // The optional writer cannot wait for a native turn while holding SQL.
        // A busy or changed cut rolls the cache back. Reauthorize outside SQL
        // before using the independently funded answer for this conversation.
        Err(CommitError::RolledBack(StoreError::StaleCut)) => permit.recheck(game, work).await?,
        Err(cause) => return Err(CallFailure::Commit(cause)),
    }
    Ok(Some(vector))
}

/// Render the admitted causes and goal cues once. The speech producer's
/// perspective sentence includes the speaker, recipient and intact transcript
/// (with any unheard gaps); `personal_description` alone prefers bare words.
/// Keep the initiating occurrence distinct from co-occurring events, and
/// leave the full character profile to attention and reasoning.
fn query_text(
    work: &Work,
    read: &RuntimeNpcRead,
    own: &RuntimeNpcSelfPrompt,
    data: Option<&PersonalSources>,
) -> Result<Option<String>, CallFailure> {
    let trigger = work.stimulus_event().or_else(|| {
        work.automatic
            .as_ref()
            .and_then(|automatic| automatic.evidence.as_deref())
    });
    let rows = data.map_or(&[][..], PersonalSources::personal);
    let lead = trigger
        .map(|trigger| {
            rows.iter()
                .position(|row| {
                    row.value.event_id.as_deref() == Some(trigger) || row.reference.id == trigger
                })
                .ok_or(CallFailure::Stale("memory-query-source-changed"))
        })
        .transpose()?;
    let mut cues = Vec::new();
    if let Some(lead) = lead {
        cues.push(format!(
            "Current trigger: {}",
            query_cause(read, &rows[lead])?
        ));
    } else if work.automatic.is_some() {
        // The scheduler owns this non-event intent sentence. Signed requests
        // must instead use the actor's selected received evidence.
        cues.push(prompt_text(&work.job.job.request.text).into_owned());
    } else {
        return Ok(None);
    }

    let mut other: Vec<_> = rows
        .iter()
        .enumerate()
        .filter_map(|(index, row)| (Some(index) != lead).then_some(row))
        .collect();
    other.sort_by(|a, b| {
        personal_time(a)
            .total_cmp(&personal_time(b))
            .then_with(|| a.value.sequence.cmp(&b.value.sequence))
    });
    for row in other {
        cues.push(format!(
            "Other current experience: {}",
            query_cause(read, row)?
        ));
    }
    let mut goals = super::super::selected_reviews(work, &own.goals).peekable();
    if goals.peek().is_some() {
        for goal in goals {
            cues.push(format!("Current goal: {}", prompt_text(&goal.objective)));
        }
    } else if let Some(goal) = own.goals.iter().find(|goal| goal.status == "active") {
        cues.push(format!("Current goal: {}", prompt_text(&goal.objective)));
    }
    Ok(fit_query(cues))
}

fn query_cause(read: &RuntimeNpcRead, row: &PersonalSource) -> Result<String, CallFailure> {
    if row.is_speech(read) {
        let text = row.value.text.as_ref().ok_or(CallFailure::Invalid)?;
        Ok(prompt_text(&native_text(text)).into_owned())
    } else {
        Ok(personal_description(row)?.0)
    }
}

/// The embedding provider accepts up to 8,000 UTF-8 bytes. Keep the lead
/// whole, then fit other whole cues, allowing a later shorter cue to fit.
/// Record partial coverage in the query instead of slicing received words.
fn fit_query(cues: Vec<String>) -> Option<String> {
    const OMITTED: &str = "\n[Additional current context omitted due to size.]";
    let bytes = cues
        .iter()
        .try_fold(cues.len().saturating_sub(1), |bytes, cue| {
            bytes.checked_add(cue.len())
        })?;
    if bytes <= QUERY_BYTES {
        return Some(cues.join("\n"));
    }
    let mut cues = cues.into_iter();
    let mut query = cues.next()?;
    let limit = QUERY_BYTES - OMITTED.len();
    if query.len() > limit {
        return None;
    }
    for cue in cues {
        if query.len() + 1 + cue.len() <= limit {
            query.push('\n');
            query.push_str(&cue);
        }
    }
    query.push_str(OMITTED);
    Some(query)
}

fn store_failure(error: StoreError) -> CallFailure {
    CallFailure::World(WorldError::Storage(error))
}
