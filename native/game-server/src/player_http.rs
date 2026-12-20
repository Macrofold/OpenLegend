//! The real routes admit an authenticated tab and fund their bounded request
//! parser before the application or native writer sees any intention.

use crate::{
    access_http::{access_failure, read_cookie, refusal},
    authority::{AccessError, Authority, AuthorizedScope, Capability, ControlRequest},
    boot::CurrentServer,
    command_epoch::RequestIdentity,
    embodiment::{self, EmbodimentChange},
    game_clock::GameClock,
    live_save::LiveSaves,
    npc::Director,
    player_command::{CommandRequest, PlayerCommands},
    player_references::ReferenceIssuer,
    presence::Presence,
    store::{CommitError, StoreError, checkpoint::CheckpointSchedule},
    wire,
    world::WorldError,
    world_input::{InputUpdate, WorldInputs},
};
use axum::{
    Router,
    body::{Body, Bytes, to_bytes},
    extract::{Query, Request, State},
    http::{HeaderMap, StatusCode, header},
    middleware::{self, Next},
    response::{IntoResponse, Response},
    routing::post,
};
use openlegend_simulation::host::{ByteBudget, ByteReservation};
use serde::{Deserialize, Serialize, de::DeserializeOwned};
use std::{sync::Arc, time::Duration};
use tokio::sync::Semaphore;
pub(crate) mod actions;
mod activity_history;
pub(crate) mod assets;
mod checkpoint;
mod camp;
pub(crate) mod diagnostics;
mod dialogue;
mod event_history;
mod evidence;
mod expression;
mod history;
pub(crate) mod hearth;
pub(crate) mod construction;
mod inventory;
mod offer_recipients;
mod object_history;
mod inventions;
mod notes;
mod known_places;
mod trip;
pub(crate) mod geography;
mod journal;
mod operations;
mod person_editor;
mod person_creation;
mod person_inventory;
mod preview;
mod recall;
mod save_access;
mod trade;
mod typed_actions;
mod view;
pub(crate) mod voices;
mod world_inspection;

const REQUEST_LIMIT: usize = 4096;
// Speech and its private preview can contain six JSON bytes per UTF-16 unit.
const COMMAND_LIMIT: usize = 16_384;
pub(crate) const REQUEST_TIMEOUT: Duration = Duration::from_secs(5);

#[derive(Clone)]
struct PlayerRoutes {
    authority: Arc<Authority>,
    game: Arc<CurrentServer>,
    saves: Arc<LiveSaves>,
    commands: Arc<PlayerCommands>,
    presence: Arc<Presence>,
    inputs: Arc<WorldInputs>,
    clock: Arc<GameClock>,
    decisions: Arc<Director>,
    references: Arc<ReferenceIssuer>,
    expected_world: String,
    god_mode: bool,
    capacity: Arc<Semaphore>,
    recovery_reads: Arc<Semaphore>,
    optional_reads: Arc<Semaphore>,
    grace: Duration,
    checkpoints: Arc<CheckpointSchedule>,
    loads: Arc<crate::launch::checkpoint_load::LoadInbox>,
    definitions: Arc<crate::mcp_http::DefinitionReads>,
    // Declared last so the clone releases its world owners before this signal.
    _request_owner: tokio::sync::watch::Sender<()>,
}

pub(crate) fn router(
    authority: Arc<Authority>,
    identity: Arc<tokio::sync::Mutex<RequestIdentity>>,
    game: Arc<CurrentServer>,
    saves: Arc<LiveSaves>,
    presence: Arc<Presence>,
    inputs: Arc<WorldInputs>,
    clock: Arc<GameClock>,
    decisions: Arc<Director>,
    expected_world: String,
    capacity: usize,
    grace: Duration,
    streams: usize,
    ai_display: crate::store::AiDisplay,
    god_mode: bool,
    stop: tokio::sync::watch::Receiver<bool>,
    request_owner: tokio::sync::watch::Sender<()>,
    checkpoints: Arc<CheckpointSchedule>,
    loads: Arc<crate::launch::checkpoint_load::LoadInbox>,
    definitions: Arc<crate::mcp_http::DefinitionReads>,
    references: Arc<ReferenceIssuer>,
) -> Router {
    let commands = Arc::new(PlayerCommands::new(
        game.clone(),
        saves.clone(),
        authority.clone(),
        references.clone(),
        identity,
        clock.maintenance().clone(),
        inputs.clone(),
    ));
    // Nonwaiting subsets of the four slots per configured player (SV24).
    // File and panel requests share one, receipts and duplicates share
    // another. Overlapping HTTP state retries must leave room for input.
    let players = capacity / 4;
    let state = PlayerRoutes {
        authority,
        game,
        saves,
        commands,
        presence,
        inputs,
        clock,
        decisions,
        references,
        expected_world,
        god_mode,
        capacity: Arc::new(Semaphore::new(capacity)),
        recovery_reads: Arc::new(Semaphore::new(players)),
        optional_reads: Arc::new(Semaphore::new(players)),
        grace,
        checkpoints,
        loads,
        definitions,
        _request_owner: request_owner,
    };
    let streams = Arc::new(Semaphore::new(streams));
    let reads = view::router(
        state.clone(),
        players,
        streams.clone(),
        ai_display,
        god_mode,
        stop.clone(),
    )
    .merge(preview::router(state.clone(), streams, stop.clone()));
    let recovery = Router::new()
        .route("/api/command/receipt", post(command))
        .route("/api/action-attempt/receipt", post(typed_actions::access))
        .route("/api/chat/receipt", post(dialogue::receipt))
        .route("/api/inventions/receipt", post(inventions::receipt))
        .route_layer(middleware::from_fn_with_state(
            (state.recovery_reads.clone(), false),
            admit_background,
        ));
    let file_changes = Router::new()
        .route("/api/saves/create", post(checkpoint::create))
        .route("/api/saves/load", post(checkpoint::load))
        .route("/api/saves/delete", post(checkpoint::delete))
        .route("/api/saves/acknowledge", post(checkpoint::ack))
        .route("/api/assets/install", post(assets::selection::install))
        .route_layer(middleware::from_fn_with_state(
            (state.optional_reads.clone(), true),
            admit_background,
        ));
    let optional = Router::new()
        .route(
            "/api/assets/selection-result",
            post(assets::selection::receipt),
        )
        .route("/api/navigation/compare", post(trip::compare))
        .route("/api/operations", axum::routing::get(operations::state))
        .route("/api/inventions/list", post(inventions::list))
        .route("/api/world-agent/inspect", post(world_inspection::read))
        .route(
            "/api/construction/boundaries",
            axum::routing::get(construction::catalogue),
        )
        .route(
            "/api/construction/boundary-preview",
            post(construction::preview),
        )
        .route(
            "/api/construction/hearths",
            axum::routing::get(hearth::catalogue),
        )
        .route("/api/construction/hearth-preview", post(hearth::preview))
        .route(
            "/api/construction/assemblies",
            axum::routing::get(camp::catalogue),
        )
        .route("/api/construction/assembly-preview", post(camp::preview))
        .route("/api/saves/receipt", post(checkpoint::receipt))
        .route("/api/saves/list", post(checkpoint::list))
        .route("/api/known-places", post(known_places::list))
        .route("/api/navigation/plots", post(geography::plots))
        .route("/api/navigation/speech-preview", post(geography::preview))
        .route("/api/journal", post(journal::read))
        .route("/api/inventory/bindings", post(inventory::bindings))
        .route("/api/inventory", post(inventory::page))
        .route("/api/inventory/destinations", post(offer_recipients::read))
        .route("/api/inventory/history", post(object_history::read))
        .route("/api/inventory/access", post(inventory::access))
        .route("/api/trade", post(trade::read))
        .route("/api/trade/disclosures", post(trade::disclosures::list))
        .route("/api/known-places/inspect", post(known_places::inspect))
        .route("/api/history", axum::routing::get(history::journal))
        .route("/api/memories", post(recall::recollections))
        .route("/api/mind", post(notes::get))
        .route("/api/mind/subjects", post(notes::subjects::read))
        .route("/api/activity-history", post(activity_history::read))
        .route(
            "/api/world-events",
            axum::routing::get(event_history::events),
        )
        .route("/api/world-events/sources", post(event_history::sources))
        .route("/api/actions", post(actions::menu))
        .route(
            "/api/player-interaction/availability",
            axum::routing::get(dialogue::availability),
        )
        .route_layer(middleware::from_fn_with_state(
            (state.optional_reads.clone(), false),
            admit_background,
        ));
    let operations = Router::new()
        .route("/api/command", post(command))
        .route("/api/expression", post(expression::submit))
        .route("/api/action-attempt", post(typed_actions::access))
        .route("/api/embodiment", post(control))
        .route("/api/presence", post(presence_report))
        .route("/api/control", post(manual_clock))
        .route("/api/input", post(update_input))
        .route("/api/navigation/select", post(trip::select))
        .route(
            "/api/performance",
            axum::routing::get(operations::performance::status),
        )
        .route(
            "/api/maintenance/schedule",
            post(operations::maintenance::edit),
        )
        .route(
            "/api/maintenance/update",
            post(operations::maintenance::edit),
        )
        .route(
            "/api/maintenance/start",
            post(operations::maintenance::edit),
        )
        .route(
            "/api/maintenance/cancel",
            post(operations::maintenance::edit),
        )
        .route(
            "/api/maintenance/ready",
            post(operations::maintenance::edit),
        )
        .route("/api/invites/create", post(operations::access::create))
        .route("/api/invites/revoke", post(operations::access::revoke))
        .route("/api/access", post(operations::access::update_grant))
        .route("/api/access/binding", post(operations::access::change))
        .route("/api/attention", post(notes::attention::edit))
        .route("/api/knowledge", post(notes::edit))
        .route("/api/map/marker", post(notes::marker::edit))
        .route("/api/nickname", post(notes::nickname::edit))
        .route("/api/narration/regenerate", post(history::regenerate))
        .route("/api/chat", post(dialogue::chat))
        .route("/api/chat/retry", post(dialogue::chat))
        // Preserve existing invention reads and reuse. New World Agent and invention
        // work is deferred in docs/projects/completed/2026/rust-server-completion-feature-spec.md#rust-cutover-scope.
        .route("/api/world-agent/messages", post(inventions::reuse::submit))
        .route("/api/ai/cancel", post(dialogue::cancel));
    let operations = if god_mode {
        operations
            .merge(diagnostics::router(stop))
            .route("/api/god/memories", post(recall::recollections))
            .route("/api/god/mind", post(notes::get))
            .route("/api/god/knowledge", post(notes::edit))
            .route("/api/god/editor/person", post(person_editor::read))
            .route(
                "/api/god/editor/person/inventory",
                post(person_inventory::read),
            )
            .route("/api/god/editor/person/memory", post(person_editor::read))
            .route("/api/god/editor/person/save", post(person_editor::save))
            .route("/api/god/person", post(person_creation::create))
            .route("/api/god/editor/person/author", post(person_editor::author))
            .route("/api/god/activity-history", post(activity_history::read))
            .route("/api/god/mind/subjects", post(notes::subjects::read))
            .route("/api/god/forget-memory", post(edit_recall))
            .route("/api/god/correct-memory", post(edit_recall))
    } else {
        operations
    };
    operations
        .merge(recovery)
        .merge(optional)
        .merge(file_changes)
        .merge(voices::router())
        .with_state(state)
        .merge(reads)
}

async fn admit_background(
    State((capacity, mutation)): State<(Arc<Semaphore>, bool)>,
    request: Request,
    next: Next,
) -> Response {
    let Ok(_slot) = capacity.try_acquire() else {
        if mutation {
            return save_access::deferred("The request could not start. Try again shortly.");
        }
        // The observing client already coalesces exact reads and knows when
        // to retry. Don't keep a server queue for disconnected observers.
        return busy();
    };
    next.run(request).await
}

async fn edit_recall(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let Ok(_slot) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let authorized = match scope(&state.authority, &parts.headers, None).await {
        Ok(scope) => Arc::new(scope),
        Err(error) => return access_failure(error),
    };
    let (input, _custody): (crate::privacy_edit::RecallEditRequest, _) =
        match json(&parts.headers, body, state.game.host.budget()).await {
            Ok(input) => input,
            Err(error) => return error,
        };
    if input.correction_event_id.is_some() != (parts.uri.path() == "/api/god/correct-memory") {
        return failed(StoreError::InvalidRecord.into());
    }
    let needs_inspect = input.actor_id != authorized.scope.actor_id;
    let result = match crate::privacy_edit::edit(
        &state.game,
        &state.saves,
        state.authority.clone(),
        authorized.clone(),
        &state.references,
        input,
    )
    .await
    {
        Ok(outcome) => outcome,
        Err(error) => return failed(error),
    };
    match state
        .authority
        .current_recall_operator(&authorized, needs_inspect, |_| {
            wire::encode(&result, b"", b"", state.game.host.budget())
        }) {
        Ok(Ok(bytes)) => json_response(StatusCode::OK, bytes),
        Ok(Err(_)) => busy(),
        Err(error) => access_failure(error),
    }
}

async fn command(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let recovery = request.uri().path() == "/api/command/receipt";
    let admission = |response| {
        if recovery {
            response
        } else {
            before_dispatch(response)
        }
    };
    let Ok(_request) = state.capacity.try_acquire() else {
        return admission(busy());
    };
    let (mut parts, body) = request.into_parts();
    let scope = match scope(&state.authority, &parts.headers, None).await {
        Ok(scope) => scope,
        Err(error) => return admission(access_failure(error)),
    };
    let (input, custody): (CommandRequest, _) =
        match speech_json(&parts.headers, body, state.game.host.budget()).await {
            Ok(input) => input,
            Err(error) => return admission(error),
        };
    let lab = if !recovery && input.is_speech() {
        parts.extensions.remove::<crate::lab::LabSpeech>()
    } else {
        None
    };
    let submit = async {
        match state
            .commands
            .command(
                Arc::new(scope),
                input,
                recovery,
                custody,
                &state.decisions,
                &state.recovery_reads,
            )
            .await
        {
            Ok(bytes) => json_response(StatusCode::OK, bytes),
            Err(error) => failed(error),
        }
    };
    match lab {
        Some(intent) => intent.submit(parts.headers.get("x-ol-scope"), submit).await,
        None => submit.await,
    }
}

async fn control(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let Ok(_request) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let (input, _custody): (ControlRequest, _) =
        match json(&parts.headers, body, state.game.host.budget()).await {
            Ok(input) => input,
            Err(error) => return error,
        };
    let authorized = match scope(
        &state.authority,
        &parts.headers,
        Some(input.expected_generation),
    )
    .await
    {
        Ok(scope) => scope,
        Err(error) => return access_failure(error),
    };
    let result = embodiment::change(
        &state.game,
        &state.saves,
        &state.authority,
        &authorized,
        input,
        &state.presence,
        state.grace,
    )
    .await;
    match result {
        Ok(EmbodimentChange::Replayed) => control_response(
            &state,
            true,
            "replayed",
            "Control request already committed.",
        ),
        Ok(EmbodimentChange::Returned) => {
            control_response(&state, true, "participation", "Resumed here.")
        }
        Ok(EmbodimentChange::Released) => control_response(
            &state,
            true,
            "participation",
            if state.authority.is_lab() { "Lab control released." } else { "Your tab is paused; your character is leaving the world." },
        ),
        Ok(EmbodimentChange::Refused { message, _custody }) => {
            // The finished control fence evicted its cached authority. Read
            // the same submitted scope before encoding the refusal.
            let current = match read_scope(&state.authority, &parts.headers).await {
                Ok(current) => current,
                Err(error) => return access_failure(error),
            };
            match state.authority.current(&current, Capability::Play, false, |_, _| {
                control_response(&state, false, "participation", &message)
            }) {
                Ok(response) => response,
                Err(error) => access_failure(error),
            }
        }
        Err(error) => failed(error),
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct PresenceReport {
    client_id: String,
    visible: bool,
    sequence: u64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PresenceBeacon {
    client: String,
    scope: String,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct ManualClock {
    paused: Option<bool>,
    speed: Option<f64>,
}

async fn manual_clock(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let Ok(_request) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let authorized = match scope(&state.authority, &parts.headers, None).await {
        Ok(access) => Arc::new(access),
        Err(error) => return access_failure(error),
    };
    let (input, _custody): (ManualClock, _) =
        match json(&parts.headers, body, state.game.host.budget()).await {
            Ok(input) => input,
            Err(error) => return error,
        };
    if let Some(speed) = input.speed {
        if !state.god_mode {
            return refusal(
                StatusCode::OK,
                "forbidden",
                "Game speed is available in God mode only.",
            );
        }
        if let Err(error) = state
            .authority
            .current(&authorized, Capability::Create, true, |_, _| ())
        {
            return access_failure(error);
        }
        match crate::control_format::speeds() {
            Ok(choices) if choices.contains(&speed) => {}
            Ok(_) => {
                return refusal(
                    StatusCode::OK,
                    "speed",
                    "Choose one of the available game speeds.",
                );
            }
            Err(error) => return failed(error),
        }
    }
    match state
        .clock
        .manual_control(state.authority.clone(), authorized, input.paused, input.speed)
        .await
    {
        Ok(()) => control_response(&state, true, "control", "World controls updated."),
        Err(WorldError::OperatorMaintenance) => refusal(
            StatusCode::CONFLICT,
            "maintenance",
            crate::operator_maintenance::HOLD_MESSAGE,
        ),
        Err(WorldError::RecoveryRequired) => refusal(
            StatusCode::SERVICE_UNAVAILABLE,
            "recovery-required",
            "The clock change is unconfirmed. Reopen the world before changing its clock again.",
        ),
        Err(error) => failed(error),
    }
}

async fn presence_report(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let Ok(_request) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let beacon = if parts.headers.contains_key("x-ol-client") {
        None
    } else {
        match Query::<PresenceBeacon>::try_from_uri(&parts.uri) {
            Ok(Query(beacon)) => Some(beacon),
            Err(_) => return access_failure(AccessError::Changed),
        }
    };
    let authorized = match scope_from(&state.authority, &parts.headers, None, beacon.as_ref()).await
    {
        Ok(scope) => scope,
        Err(error) => return access_failure(error),
    };
    let (input, _custody): (PresenceReport, _) =
        match read_json(&parts.headers, body, state.game.host.budget(), true, REQUEST_LIMIT).await {
            Ok(input) => input,
            Err(error) => return error,
        };
    if input.client_id != authorized.scope.connection_id
        || (beacon.is_some() && input.visible)
        || input.sequence > openlegend_simulation::identity::MAX_SAFE_INTEGER
    {
        return access_failure(AccessError::Changed);
    }
    match state.presence.report(
        Arc::new(authorized),
        input.visible,
        input.sequence,
        &state.inputs,
    ) {
        Ok(changed) => {
            if changed && let Err(error) = state.clock.presence_changed().await {
                return failed(error);
            }
            control_response(
                &state,
                true,
                "presence",
                if input.visible { "Present." } else { "Away." },
            )
        }
        Err(error) => access_failure(error),
    }
}

async fn update_input(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let received = tokio::time::Instant::now();
    let Ok(_request) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let authorized = match scope(&state.authority, &parts.headers, None).await {
        Ok(scope) => Arc::new(scope),
        Err(error) => return access_failure(error),
    };
    let (input, custody): (InputUpdate, _) =
        // A full steering suffix carries 32 timestamped two-axis samples.
        match read_json(&parts.headers, body, state.game.host.budget(), false, 8192).await {
            Ok(input) => input,
            Err(error) => return error,
        };
    if !matches!(&input, InputUpdate::Renew { .. }) {
        return match state.commands.locomotion(authorized.clone(), input, custody, received).await {
            Ok(result) => match state.authority.current(&authorized, Capability::Play, true, |_, _| {
                wire::encode(&result, b"", b"", state.game.host.budget())
            }) {
                Ok(Ok(bytes)) => json_response(StatusCode::OK, bytes),
                Ok(Err(_)) => busy(),
                Err(error) => access_failure(error),
            },
            Err(error) => failed(error),
        };
    }
    let inputs = state.inputs.clone();
    let accepted_scope = authorized.clone();
    let report = match inputs.update_during_advance(&authorized, &input, received) {
        Ok(Some(result)) => Ok(Ok(result)),
        Err(error) => Ok(Err(error)),
        Ok(None) => {
            // A checked renewal can finish alongside the current simulation turn.
            // Only wake that turn early when the request really needs the world.
            state.game.world.request_advance_publication();
            state
                .game
                .world
                .capture(move |world| {
                    let _custody = custody;
                    let scope = &accepted_scope.scope;
                    let facts = world.player_input_direct(&scope.account_id, &scope.actor_id)?;
                    let clock = world.clock()?;
                    // A completed or refused release no longer has an accepted
                    // native intention. Tell the client to stop renewing it.
                    if matches!(&input, InputUpdate::Renew { pending_release: Some(_), .. }) {
                        return Ok(world.with_player_attack(&scope.account_id, &scope.actor_id, |attack| {
                            let pending = attack.and_then(|(action, pending)| pending.then_some(action));
                            inputs.update(accepted_scope.clone(), facts, clock, received, &input, pending)
                        })?);
                    }
                    Ok(inputs.update(accepted_scope, facts, clock, received, &input, None))
                })
                .await
        }
    };
    match report {
        Ok(Ok(result)) => {
            match state
                .authority
                .current(&authorized, Capability::Play, true, |_, _| {
                    wire::encode(&result, b"", b"", state.game.host.budget())
                }) {
                Ok(Ok(bytes)) => json_response(StatusCode::OK, bytes),
                Ok(Err(_)) => busy(),
                Err(error) => access_failure(error),
            }
        }
        Ok(Err(error)) => access_failure(error),
        Err(error) => failed(error),
    }
}

async fn scope(
    authority: &Authority,
    headers: &HeaderMap,
    expected: Option<u64>,
) -> Result<AuthorizedScope, AccessError> {
    scope_from(authority, headers, expected, None).await
}

async fn scope_from(
    authority: &Authority,
    headers: &HeaderMap,
    expected: Option<u64>,
    beacon: Option<&PresenceBeacon>,
) -> Result<AuthorizedScope, AccessError> {
    let authorized = session_scope(authority, headers, beacon).await?;
    let submitted = match headers.get("x-ol-scope") {
        Some(value) => value.to_str().map_err(|_| AccessError::Changed)?,
        None => beacon
            .map(|beacon| beacon.scope.as_str())
            .ok_or(AccessError::Changed)?,
    };
    let selected = &authorized.scope;
    if selected.key().map_err(|_| AccessError::Availability)? != submitted {
        let Some(expected) = expected else {
            return Err(AccessError::Changed);
        };
        let mut prior = selected.clone();
        prior.control_generation = expected;
        if prior.key().map_err(|_| AccessError::Availability)? != submitted {
            return Err(AccessError::Changed);
        }
    }
    Ok(authorized)
}

async fn read_scope(
    authority: &Authority,
    headers: &HeaderMap,
) -> Result<AuthorizedScope, AccessError> {
    let authorized = session_scope(authority, headers, None).await?;
    if let Some(submitted) = headers.get("x-ol-scope") {
        let submitted = submitted.to_str().map_err(|_| AccessError::Changed)?;
        if authorized
            .scope
            .key()
            .map_err(|_| AccessError::Availability)?
            != submitted
        {
            return Err(AccessError::Changed);
        }
    }
    Ok(authorized)
}

async fn session_scope(
    authority: &Authority,
    headers: &HeaderMap,
    beacon: Option<&PresenceBeacon>,
) -> Result<AuthorizedScope, AccessError> {
    let token = read_cookie(headers, "ol_session").ok_or(AccessError::Session)?;
    let tab = headers
        .get("x-ol-client")
        .and_then(|header| header.to_str().ok())
        .or_else(|| beacon.map(|beacon| beacon.client.as_str()))
        .filter(|text| valid_tab(text))
        .ok_or(AccessError::Changed)?;
    authority.scope(token, tab.to_owned()).await
}

pub(crate) fn valid_tab(tab: &str) -> bool {
    !tab.is_empty()
        && tab.len() <= 100
        && tab
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-'))
}

async fn json<T: DeserializeOwned>(
    headers: &HeaderMap,
    body: Body,
    budget: &ByteBudget,
) -> Result<(T, ByteReservation), Response> {
    read_json(headers, body, budget, false, REQUEST_LIMIT).await
}

/// Read a command, speech request or private preview and keep its body
/// charged to the caller until the returned reservation drops.
async fn speech_json<T: DeserializeOwned>(
    headers: &HeaderMap,
    body: Body,
    budget: &ByteBudget,
) -> Result<(T, ByteReservation), Response> {
    use http_body::Body as _;

    // An allowed utterance may use six JSON bytes per UTF-16 unit. Keep
    // the ordinary admission for short bodies with a known transport length.
    let limit = body
        .size_hint()
        .exact()
        .and_then(|bytes| usize::try_from(bytes).ok())
        .map_or(COMMAND_LIMIT, |bytes| {
            bytes.clamp(REQUEST_LIMIT, COMMAND_LIMIT)
        });
    read_json(headers, body, budget, false, limit).await
}

async fn read_json<T: DeserializeOwned>(
    headers: &HeaderMap,
    body: Body,
    budget: &ByteBudget,
    presence: bool,
    limit: usize,
) -> Result<(T, ByteReservation), Response> {
    if !headers
        .get(header::CONTENT_TYPE)
        .and_then(|value| value.to_str().ok())
        .is_some_and(|value| {
            value.starts_with("application/json") || (presence && value.starts_with("text/plain"))
        })
    {
        return Err(refusal(
            StatusCode::UNSUPPORTED_MEDIA_TYPE,
            "content-type",
            "Send a JSON request.",
        ));
    }
    let mut custody = budget.reserve(8 * limit).map_err(|_| busy())?;
    let body = tokio::time::timeout(REQUEST_TIMEOUT, to_bytes(body, limit))
        .await
        .map_err(|_| busy())?
        .map_err(|_| {
            refusal(
                StatusCode::PAYLOAD_TOO_LARGE,
                "body",
                "This request is too large.",
            )
        })?;
    let request = serde_json::from_slice(&body).map_err(|_| request_error())?;
    let retained = 8 * body.len();
    drop(body);
    custody.resize(retained).map_err(|_| busy())?;
    Ok((request, custody))
}

fn request_error() -> Response {
    refusal(StatusCode::BAD_REQUEST, "request", "This request could not be read.")
}

fn control_response(
    state: &PlayerRoutes,
    ok: bool,
    code: &'static str,
    message: impl Serialize,
) -> Response {
    #[derive(Serialize)]
    struct ControlResponse<T> {
        ok: bool,
        code: &'static str,
        message: T,
    }
    match wire::encode(
        &ControlResponse { ok, code, message },
        b"",
        b"",
        state.game.host.budget(),
    ) {
        Ok(bytes) => json_response(
            if ok {
                StatusCode::OK
            } else {
                StatusCode::CONFLICT
            },
            bytes,
        ),
        Err(_) => busy(),
    }
}

/// Transfer one admitted JSON allocation to the response body while the caller
/// still owns any required disclosure lease.
fn reply(state: &PlayerRoutes, code: StatusCode, value: &impl Serialize) -> Response {
    match wire::encode(value, b"", b"", state.game.host.budget()) {
        Ok(bytes) => json_response(code, bytes),
        Err(_) => busy(),
    }
}

pub(crate) fn json_response(status: StatusCode, bytes: Bytes) -> Response {
    (
        status,
        [(header::CONTENT_TYPE, "application/json; charset=utf-8")],
        bytes,
    )
        .into_response()
}

/// Only the original submission can be refused definitively here. A failed
/// receipt lookup or response encoding says nothing about the earlier effect.
fn before_dispatch(response: Response) -> Response {
    if response.status() == StatusCode::SERVICE_UNAVAILABLE {
        save_access::deferred("The request could not start. Try again shortly.")
    } else {
        response
    }
}

fn busy() -> Response {
    refusal(
        StatusCode::SERVICE_UNAVAILABLE,
        "busy",
        "This request is temporarily unavailable. Try again.",
    )
}

fn failed(error: WorldError) -> Response {
    match error {
        WorldError::OperatorMaintenance => refusal(
            StatusCode::CONFLICT,
            "maintenance",
            crate::operator_maintenance::ACTION_MESSAGE,
        ),
        WorldError::Access(error) => access_failure(error),
        WorldError::Commit(CommitError::RolledBack(StoreError::StaleCut))
        | WorldError::Storage(StoreError::StaleCut) => access_failure(AccessError::Changed),
        _ => busy(),
    }
}
