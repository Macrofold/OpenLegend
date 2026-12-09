//! Controlled decisions over operator-authored evidence. This module never
//! obtains a world snapshot, advances an interval, or admits a game action.
use crate::store::lab_authored as storage;

use super::{DecisionControl, LabOperator, LabRuntime};
use crate::{
    access_http::{access_failure, refusal},
    authority::{AccessError, Capability},
    decision_dispatch::{
        AuthoredCapture, CallEvidence, CallFailure, PreparedCall, ProviderDisclosure,
    },
    decision_render::AuthoredContext,
    npc::{AuthoredDecisionConfig, AuthoredRoute, AuthoredStage, AuthoredStageOutput},
    store::{AttemptAdmission, AttemptRequest, CommitError, Store, StoreError},
    world::NpcDisclosureTurn,
};
use axum::{
    Extension, Json, Router,
    extract::{Path, Query, State},
    http::StatusCode,
    response::{IntoResponse, Response},
    routing::{get, post},
};
use openlegend_simulation::encoding::json_record_digest;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{borrow::Cow, sync::Arc};
use tokio::{sync::watch, time::Instant};

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(in crate::lab) struct Registration {
    kind: AuthoredKind,
    run_id: String,
    case_id: String,
    case_revision: String,
    packet_revision: String,
    action_revision: String,
    condition: Condition,
    profile: Option<String>,
    repeat: u32,
    declaration_digest: String,
    configuration: AuthoredDecisionConfig,
    limits: Limits,
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
enum AuthoredKind {
    AuthoredDecision,
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
enum Condition {
    Coarse,
    Sophisticated,
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Limits {
    max_calls: u32,
    wall_seconds: u32,
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Turn {
    turn_id: String,
    participant_id: String,
    predecessor: Option<String>,
    preceding_evidence: Option<PrecedingEvidence>,
    context: AuthoredContext,
    #[serde(default)]
    prepare_only: bool,
    intervention: Option<Value>,
}

#[derive(Clone, Copy, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
enum PrecedingEvidence {
    OwnResponse,
    HeardSpeech,
}

#[derive(Clone, PartialEq, Eq, Hash)]
pub(super) struct ActiveTurn {
    run: storage::RunKey,
    digest: String,
    turn: String,
}

struct ActiveRegistration {
    control: Arc<DecisionControl>,
    key: ActiveTurn,
}

impl ActiveRegistration {
    // Register before awaiting the durable claim so Finish can always signal
    // active work. A predecessor's cleanup owns only its exact turn.
    fn start(
        control: Arc<DecisionControl>,
        key: ActiveTurn,
    ) -> Option<(Self, watch::Receiver<bool>)> {
        use std::collections::hash_map::Entry;
        let mut active = control
            .authored_active
            .lock()
            .unwrap_or_else(|e| e.into_inner());
        let Entry::Vacant(entry) = active.entry(key.clone()) else {
            return None;
        };
        let (cancel, stop) = watch::channel(false);
        entry.insert(cancel);
        drop(active);
        Some((Self { control, key }, stop))
    }
}

impl Drop for ActiveRegistration {
    fn drop(&mut self) {
        self.control
            .authored_active
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .remove(&self.key);
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct TurnRequest {
    declaration_digest: String,
    turn: Turn,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct RunProof {
    declaration_digest: String,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct TurnStatusQuery {
    turn_id: Option<String>,
}

pub(super) fn router() -> Router<Arc<LabRuntime>> {
    Router::new()
        .route("/runs/{id}/turns", post(submit))
        .route("/runs/{id}/finish", post(finish))
        .route("/runs/{id}/export", post(export))
        .route("/runs/{id}/authored", get(status).delete(remove))
}

pub(in crate::lab) async fn initialize(store: &Store) -> Result<(), CommitError> {
    storage::initialize(store).await
}

fn valid_token(value: &str) -> bool {
    let bytes = value.as_bytes();
    (1..=96).contains(&bytes.len())
        && bytes[0].is_ascii_alphanumeric()
        && bytes
            .iter()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_'))
}

fn valid_revision(value: &str) -> bool {
    !value.is_empty() && value.len() <= 160 && !value.chars().any(char::is_control)
}

fn invalid() -> Response {
    refusal(
        StatusCode::BAD_REQUEST,
        "authored-input-invalid",
        "The authored decision input is invalid.",
    )
}
fn missing() -> Response {
    refusal(
        StatusCode::NOT_FOUND,
        "authored-run-unavailable",
        "The authored run is not available to this Lab operator.",
    )
}
fn storage_failure(error: CommitError) -> Response {
    match error {
        CommitError::RolledBack(StoreError::Capacity) => refusal(
            StatusCode::INSUFFICIENT_STORAGE,
            "authored-capture-capacity",
            "The authorized Lab evidence allowance is full.",
        ),
        CommitError::RolledBack(StoreError::InvalidRecord | StoreError::StaleCut) => refusal(
            StatusCode::CONFLICT,
            "authored-run-conflict",
            "The run, turn, or predecessor differs from its frozen declaration.",
        ),
        _ => access_failure(AccessError::Availability),
    }
}

fn key(op: &LabOperator, id: String) -> Result<storage::RunKey, Response> {
    if !valid_token(&id) {
        return Err(invalid());
    }
    let owner = crate::lab::library::scoped_owner(op)
        .map_err(|_| access_failure(AccessError::Availability))?;
    Ok(storage::RunKey { owner, id })
}
fn valid_digest(value: &str) -> bool {
    value.len() == 64 && value.bytes().all(|byte| byte.is_ascii_hexdigit())
}

fn busy() -> Response {
    refusal(
        StatusCode::CONFLICT,
        "authored-busy",
        "The Lab has no free authored decision slot for this turn.",
    )
}

pub(in crate::lab) async fn register(
    lab: Arc<LabRuntime>,
    op: LabOperator,
    input: Registration,
) -> Response {
    if let Err(e) = op.current(Capability::Save, || ()) {
        return access_failure(e);
    }
    if !valid_token(&input.case_id)
        || ![
            &input.case_revision,
            &input.packet_revision,
            &input.action_revision,
        ]
        .into_iter()
        .all(|v| valid_revision(v))
        || input.profile.as_deref().is_some_and(|p| !valid_revision(p))
        || input.repeat == 0
        || input.limits.max_calls == 0
        || input.limits.wall_seconds == 0
        || input.limits.max_calls > i32::MAX as u32
        || !valid_digest(&input.declaration_digest)
    {
        return invalid();
    }
    if lab.game.cognition
        .authored_instructions(input.configuration.prompt.instructions_variant.as_deref())
        .is_none()
    {
        return refusal(
            StatusCode::BAD_REQUEST,
            "authored-instructions-unavailable",
            "The requested decision instructions are not installed for this Lab.",
        );
    }
    let key = match key(&op, input.run_id.clone()) {
        Ok(key) => key,
        Err(response) => return response,
    };
    let Ok(definition) = serde_json::to_value(&input) else {
        return invalid();
    };
    match storage::register(&lab.game.store, key, definition).await {
        Ok(created) => Json(json!({"runId":input.run_id,"created":created})).into_response(),
        Err(error) => storage_failure(error),
    }
}

async fn submit(
    State(lab): State<Arc<LabRuntime>>,
    Extension(op): Extension<LabOperator>,
    Path(id): Path<String>,
    Json(TurnRequest {
        declaration_digest,
        turn,
    }): Json<TurnRequest>,
) -> Response {
    if let Err(e) = op.current(Capability::Create, || ()) {
        return access_failure(e);
    }
    if !valid_digest(&declaration_digest)
        || !valid_token(&turn.turn_id)
        || !valid_token(&turn.participant_id)
        || turn
            .predecessor
            .as_deref()
            .is_some_and(|id| !valid_token(id))
        || (turn.preceding_evidence.is_some() && turn.predecessor.is_none())
    {
        return invalid();
    }
    let key = match key(&op, id) {
        Ok(key) => key,
        Err(response) => return response,
    };
    let Some(control) = lab.decisions.lab_controls_shared() else {
        return access_failure(AccessError::Availability);
    };
    let Ok(slot) = control.authored_slot() else {
        return busy();
    };
    let Ok(packet) = serde_json::to_value(&turn) else {
        return invalid();
    };
    let active = ActiveTurn {
        run: key.clone(),
        digest: declaration_digest.clone(),
        turn: turn.turn_id.clone(),
    };
    let Some((active, stop)) = ActiveRegistration::start(control, active) else {
        return busy();
    };
    let (send, receive) = tokio::sync::oneshot::channel();
    let owner = lab.clone();
    // The tracked task owns the claim through settlement, even if the HTTP
    // response carrying its identity disappears.
    if lab
        .decisions
        .start_job(async move {
            let _slot = slot;
            let _active = active;
            match storage::claim_turn(
                &owner.game.store,
                key.clone(),
                declaration_digest,
                turn.turn_id.clone(),
                turn.predecessor.clone(),
                packet,
            )
            .await
            {
                Ok(storage::Claim::Existing(state)) => {
                    let _ = send
                        .send(Json(json!({"turnId":turn.turn_id,"state":state})).into_response());
                }
                Err(error) => {
                    let _ = send.send(storage_failure(error));
                }
                Ok(storage::Claim::Missing) => {
                    let _ = send.send(missing());
                }
                Ok(storage::Claim::Started {
                    remaining,
                    definition,
                }) => {
                    let _ = send.send(
                        (
                            StatusCode::ACCEPTED,
                            Json(json!({
                                "turnId":turn.turn_id,"state":"active"
                            })),
                        )
                            .into_response(),
                    );
                    let result = match serde_json::from_value::<Registration>(definition) {
                        Ok(registration) => {
                            run(
                                &owner,
                                &op,
                                &key,
                                &turn,
                                &registration,
                                Instant::now() + remaining,
                                stop,
                            )
                            .await
                        }
                        Err(_) => Err(CallFailure::Invalid),
                    };
                    let (state, summary) = match result {
                        Ok(outcome) => (outcome.state, outcome.summary),
                        Err(error) => (
                            "failed",
                            json!({"status":"failed","failure":failure_kind(&error),
                        "stage":error.cause().0,"gameplay":"not_applicable"}),
                        ),
                    };
                    let _ = storage::complete_turn(
                        &owner.game.store,
                        key,
                        turn.turn_id,
                        state,
                        summary,
                    )
                    .await;
                }
            }
        })
        .is_err()
    {
        return access_failure(AccessError::Availability);
    }
    receive
        .await
        .unwrap_or_else(|_| access_failure(AccessError::Availability))
}

struct Disclosure {
    op: LabOperator,
    key: storage::RunKey,
    turn: String,
}
impl ProviderDisclosure for Disclosure {
    fn start(
        &self,
        _turn: NpcDisclosureTurn<'_>,
        _stop: &watch::Receiver<bool>,
        _start: &mut dyn FnMut(),
    ) -> Result<(), CallFailure> {
        Err(CallFailure::Admission)
    }
    fn start_authored(
        &self,
        stop: &watch::Receiver<bool>,
        start: &mut dyn FnMut(),
    ) -> Result<(), CallFailure> {
        if *stop.borrow() {
            return Err(CallFailure::Cancelled);
        }
        // DecisionDispatch takes the live Lab operator grant at the actual
        // transport callback. Do not enter that lock twice.
        start();
        Ok(())
    }
    async fn reserve(
        &self,
        store: &Store,
        request: AttemptRequest,
    ) -> Result<AttemptAdmission, CommitError> {
        store
            .reserve_authored_model(
                request,
                self.key.owner.clone(),
                self.key.id.clone(),
                self.turn.clone(),
                self.op.scope.scope.clone(),
            )
            .await
    }
}

fn failure_kind(error: &CallFailure) -> &'static str {
    match error.cause().1 {
        CallFailure::Admission => "admission",
        CallFailure::Existing => "existing",
        CallFailure::Cancelled => "cancelled",
        CallFailure::Stale(_) => "stale",
        CallFailure::Authority(_) => "authority",
        CallFailure::World(_) => "unavailable",
        CallFailure::DecisionCapacity => "capture-capacity",
        CallFailure::DecodeBusy => "decode-busy",
        CallFailure::ContextLimit => "context-limit",
        CallFailure::ProviderInputLimit => "provider-input-limit",
        CallFailure::ProviderOutputLimit => "provider-output-limit",
        CallFailure::Transport(_) => "transport",
        CallFailure::Refused(_) => "refused",
        CallFailure::Deployment(_) => "deployment",
        CallFailure::CompletionUnconfirmed => "completion-uncertain",
        CallFailure::Invalid => "invalid",
        CallFailure::Commit(_) => "persistence",
        CallFailure::At { .. } => "unavailable",
    }
}

struct TurnOutcome {
    state: &'static str,
    summary: Value,
}

async fn run(
    lab: &Arc<LabRuntime>,
    op: &LabOperator,
    key: &storage::RunKey,
    turn: &Turn,
    registration: &Registration,
    deadline: Instant,
    stop: watch::Receiver<bool>,
) -> Result<TurnOutcome, CallFailure> {
    if *stop.borrow() {
        return Err(CallFailure::Cancelled);
    }
    let mut context = Cow::Borrowed(&turn.context);
    if turn.preceding_evidence.is_some() {
        add_preceding(&lab.game.store, key, turn, context.to_mut()).await?;
    }
    lab.decisions.validate_authored_context(&context)?;
    let configured = registration.configuration.route;
    let stages = StageRun {
        lab,
        op,
        key,
        turn,
        registration,
        deadline,
        stop,
        context: &context,
    };
    let chosen = if configured == AuthoredRoute::Auto {
        let result = stages.execute(AuthoredStage::Route).await?;
        match result {
            None => {
                return Ok(TurnOutcome {
                    state: "prepared",
                    summary: json!({"status":"prepared","routeSource":"automatic","nextStage":"depends_on_route"}),
                });
            }
            Some(AuthoredStageOutput::Route { route }) => route,
            Some(_) => return Err(CallFailure::Invalid),
        }
    } else {
        configured
    };
    let final_stage = match chosen {
        AuthoredRoute::Native => None,
        AuthoredRoute::Level1 => Some(AuthoredStage::Selection),
        AuthoredRoute::Level2 => Some(AuthoredStage::Level2),
        AuthoredRoute::Level3 => Some(AuthoredStage::Level3),
        AuthoredRoute::Level4 => Some(AuthoredStage::Level4),
        AuthoredRoute::Auto => return Err(CallFailure::Invalid),
    };
    if let Some(stage) = final_stage {
        stages.execute(stage).await?;
    }
    let state = if turn.prepare_only {
        "prepared"
    } else {
        "completed"
    };
    Ok(TurnOutcome {
        state,
        summary: json!({
            "status":state,"route":chosen,"routeSource": if configured==AuthoredRoute::Auto {"automatic"} else {"fixed"},
            "terminalStageSkipped":final_stage.is_none(),"gameplay":"not_applicable",
        }),
    })
}

struct StageRun<'a> {
    lab: &'a Arc<LabRuntime>,
    op: &'a LabOperator,
    key: &'a storage::RunKey,
    turn: &'a Turn,
    registration: &'a Registration,
    deadline: Instant,
    stop: watch::Receiver<bool>,
    context: &'a AuthoredContext,
}

impl StageRun<'_> {
    async fn execute(
        &self,
        stage: AuthoredStage,
    ) -> Result<Option<AuthoredStageOutput>, CallFailure> {
        let Self {
            lab,
            op,
            key,
            turn,
            registration,
            deadline,
            stop,
            context,
        } = self;
        let id = json_record_digest(&(
            &key.owner,
            &key.id,
            &registration.declaration_digest,
            &turn.turn_id,
        ))
        .map_err(|_| CallFailure::Invalid)?;
        let attempt = format!("authored-{id}-{}", stage.as_str());
        let prepared = lab
            .decisions
            .prepare_authored_stage(
                context,
                &registration.configuration,
                stage,
                &attempt,
                *deadline,
                stop,
            )
            .await?;
        let reply_bytes = if turn.prepare_only {
            0
        } else {
            prepared.request.route().reply_bytes()
        };
        let body = String::from_utf8(
            prepared
                .request
                .buffered_body()
                .ok_or(CallFailure::Invalid)?
                .to_vec(),
        )
        .map_err(|_| CallFailure::Invalid)?;
        let capture = (!turn.prepare_only)
            .then(|| AuthoredCapture::new(reply_bytes, lab.game.host.budget()).map(Arc::new))
            .transpose()?;
        storage::stage(
            &lab.game.store,
            (*key).clone(),
            turn.turn_id.clone(),
            attempt.clone(),
            json!({"stage":prepared.stage,"level":prepared.level,"configuration":prepared.settings,
                "offeredActionIds":context.offers.iter().map(|a|&a.id).collect::<Vec<_>>(),
                "preparedAt":chrono::Utc::now().to_rfc3339()}),
            body,
            reply_bytes,
        )
        .await
        .map_err(CallFailure::Commit)?;
        let Some(capture) = capture else {
            storage::complete_stage(
                &lab.game.store,(*key).clone(),attempt,None,
                json!({"status":"prepared","transportStarted":false,"outputAvailability":"not_sent"}),
            ).await.map_err(CallFailure::Commit)?;
            return Ok(None);
        };
        let decoder = prepared.decoder.into_callback();
        let call = PreparedCall {
            request: prepared.request,
            allowance: AttemptRequest {
                id: attempt.clone(),
                actor: op.scope.scope.actor_id.clone(),
                job: format!("authored-{id}"),
                provider: prepared.provider,
                category: "authored-decision",
                stage: prepared.stage,
                level: prepared.level,
                background: false,
                amount: prepared.amount,
                ceiling: prepared.ceiling,
            },
            requested_model: prepared.requested_model,
            context_digest: prepared.context_digest,
            macrofold_billing_mode: prepared.macrofold_billing_mode,
            deadline: *deadline,
            evidence: CallEvidence::Authored(capture.clone()),
            preview: None,
        };
        let result = lab
            .decisions
            .provider_dispatch()
            .compare(
                call,
                Disclosure {
                    op: (*op).clone(),
                    key: (*key).clone(),
                    turn: turn.turn_id.clone(),
                },
                (*op).clone(),
                stop.clone(),
                decoder,
            )
            .await;
        let observation = capture.take();
        let output_available = match (observation.transport_started, observation.bytes.is_some()) {
            (false, _) => "not_sent",
            (true, true) => "returned",
            (true, false) => "missing",
        };
        let proposal = match &result {
            Ok(output) => {
                let mut output = serde_json::to_value(output).map_err(|_| CallFailure::Invalid)?;
                output
                    .as_object_mut()
                    .ok_or(CallFailure::Invalid)?
                    .insert("status".into(), Value::from("proposal_valid"));
                output
            }
            Err(error) => {
                json!({"status":"failed","failure":failure_kind(error),"stage":error.cause().0})
            }
        };
        storage::complete_stage(
            &lab.game.store, (*key).clone(), attempt, observation.bytes,
            json!({"transportStarted":observation.transport_started,"outputAvailability":output_available,
                "receipt":observation.receipt,"proposal":proposal}),
        ).await.map_err(CallFailure::Commit)?;
        result.map(Some)
    }
}

async fn add_preceding(
    store: &Store,
    key: &storage::RunKey,
    turn: &Turn,
    context: &mut AuthoredContext,
) -> Result<(), CallFailure> {
    let Some(kind) = turn.preceding_evidence else {
        return Ok(());
    };
    let previous_id = turn.predecessor.clone().ok_or(CallFailure::Invalid)?;
    let (previous, output) = storage::preceding_output(store, key.clone(), previous_id)
        .await
        .map_err(|error| CallFailure::Commit(CommitError::RolledBack(error)))?
        .ok_or(CallFailure::Stale("preceding-response-unavailable"))?;
    let previous: Turn = serde_json::from_value(previous).map_err(|_| CallFailure::Invalid)?;
    let same = previous.participant_id == turn.participant_id;
    if same != matches!(kind, PrecedingEvidence::OwnResponse) {
        return Err(CallFailure::Invalid);
    }
    if output.get("kind").and_then(Value::as_str) == Some("selection") {
        if same && let Some(id) = output.get("actionId").and_then(Value::as_str) {
            remember_request(&previous, context, id);
        }
        return Ok(());
    }
    if output.get("kind").and_then(Value::as_str) == Some("none") {
        return Ok(());
    }
    let ops = output
        .pointer("/response/operations")
        .and_then(Value::as_array)
        .ok_or(CallFailure::Invalid)?;
    for op in ops {
        if let Some(text) = op.pointer("/talk/text").and_then(Value::as_str) {
            if same {
                let recipient = op
                    .pointer("/talk/addresseeEntityId")
                    .and_then(Value::as_str)
                    .and_then(|id| previous.context.addressees.iter().find(|entry| entry.id == id));
                context.memories.push(match recipient {
                    Some(entry) => format!(
                        "My earlier proposed speech to {} (authored study): {text:?}",
                        entry.description
                    ),
                    None => format!("My earlier proposed speech (authored study): {text:?}"),
                });
            } else {
                // The declared delivery governs who heard these words. The
                // speaker's local addressee alias can also name someone else.
                context.reports.push(format!(
                    "Lab-supplied report received from {}: {text:?}",
                    previous.context.identity
                ));
            }
        }
        if same {
            if let Some(thought) = op.pointer("/think/text").and_then(Value::as_str) {
                context
                    .memories
                    .push(format!("My earlier thought: {thought:?}"));
            }
            if let Some(operation) = op.pointer("/goal/operation").and_then(Value::as_str) {
                let goal = op.pointer("/goal/goalId").and_then(Value::as_str);
                let subject = goal.map(|id| {
                    previous
                        .context
                        .goals
                        .iter()
                        .find(|reference| reference.id == id)
                        .map_or(id, |reference| reference.description.as_str())
                });
                let objective = op.pointer("/goal/objective").and_then(Value::as_str);
                let mut record = format!("My earlier proposed intention change: {operation}");
                if let Some(subject) = subject {
                    record.push_str(&format!(" {subject:?}"));
                }
                if let Some(objective) = objective {
                    record.push_str(&format!(" with objective {objective:?}"));
                }
                record.push_str(". This was a proposal.");
                context.memories.push(record);
            }
            if let Some(id) = op.pointer("/act/actionId").and_then(Value::as_str) {
                remember_request(&previous, context, id);
            }
        }
    }
    Ok(())
}

fn remember_request(previous: &Turn, context: &mut AuthoredContext, id: &str) {
    if let Some(offer) = previous.context.offers.iter().find(|offer| offer.id == id) {
        context.memories.push(format!(
            "I previously requested this action: {:?}. That request does not establish whether it happened.",
            offer.description
        ));
    }
}

async fn remove(
    State(lab): State<Arc<LabRuntime>>,
    Extension(op): Extension<LabOperator>,
    Path(id): Path<String>,
) -> Response {
    if let Err(e) = op.current(Capability::Save, || ()) {
        return access_failure(e);
    }
    let key = match key(&op, id) {
        Ok(key) => key,
        Err(response) => return response,
    };
    match storage::remove(&lab.game.store, key).await {
        Ok(true) => StatusCode::NO_CONTENT.into_response(),
        Ok(false) => missing(),
        Err(error) => storage_failure(error),
    }
}

async fn finish(
    State(lab): State<Arc<LabRuntime>>,
    Extension(op): Extension<LabOperator>,
    Path(id): Path<String>,
    Json(proof): Json<RunProof>,
) -> Response {
    if let Err(e) = op.current(Capability::Save, || ()) {
        return access_failure(e);
    }
    if !valid_digest(&proof.declaration_digest) {
        return invalid();
    }
    let key = match key(&op, id) {
        Ok(key) => key,
        Err(response) => return response,
    };
    match storage::finish(
        &lab.game.store,
        key.clone(),
        proof.declaration_digest.clone(),
    )
    .await
    {
        Ok(state) => {
            if let Some(control) = lab.decisions.lab_controls() {
                let active = control
                    .authored_active
                    .lock()
                    .unwrap_or_else(|e| e.into_inner());
                for (turn, stop) in active.iter() {
                    if turn.run == key && turn.digest == proof.declaration_digest {
                        let _ = stop.send(true);
                    }
                }
            }
            Json(json!({"state":state})).into_response()
        }
        Err(error) => storage_failure(error),
    }
}

async fn status(
    State(lab): State<Arc<LabRuntime>>,
    Extension(op): Extension<LabOperator>,
    Path(id): Path<String>,
    Query(query): Query<TurnStatusQuery>,
) -> Response {
    if let Err(e) = op.current(Capability::Inspect, || ()) {
        return access_failure(e);
    }
    if query.turn_id.as_deref().is_some_and(|id| !valid_token(id)) {
        return invalid();
    }
    let key = match key(&op, id) {
        Ok(key) => key,
        Err(response) => return response,
    };
    match storage::status(&lab.game.store, key, query.turn_id).await {
        Ok(Some(value)) => encode_snapshot(&lab, &op, &value),
        Ok(None) => missing(),
        Err(_) => access_failure(AccessError::Availability),
    }
}

async fn export(
    State(lab): State<Arc<LabRuntime>>,
    Extension(op): Extension<LabOperator>,
    Path(id): Path<String>,
) -> Response {
    if let Err(e) = op.current(Capability::Inspect, || ()) {
        return access_failure(e);
    }
    let key = match key(&op, id) {
        Ok(key) => key,
        Err(response) => return response,
    };
    match storage::export(&lab.game.store, key).await {
        Ok(Some((value, _custody))) => encode_snapshot(&lab, &op, &value),
        Ok(None) => missing(),
        Err(_) => access_failure(AccessError::Availability),
    }
}

fn encode_snapshot(lab: &LabRuntime, op: &LabOperator, value: &Value) -> Response {
    op.current(Capability::Inspect, || {
        match crate::wire::encode(value, b"", b"", lab.game.host.budget()) {
            Ok(bytes) => crate::player_http::json_response(StatusCode::OK, bytes),
            Err(_) => access_failure(AccessError::Availability),
        }
    })
    .unwrap_or_else(access_failure)
}
