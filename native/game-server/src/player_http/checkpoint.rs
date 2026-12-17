//! The save capability protects the checkpoint panel and every operator
//! action. Payloads contain only the world’s catalog summaries and policy.

use super::save_access::{authorizer, deferred, operation, publish};
use super::{PlayerRoutes, access_failure, busy, refusal};
use crate::authority::{AccessError, AuthorizedScope};
use crate::launch::checkpoint_load::{LoadRequest, LoadState};
use crate::store::{
    CommitError, StoreError,
    checkpoint::{
        CaptureError, CheckpointCursor, CheckpointSummary, CreationReceipt, LoadReceipt, MetadataKind,
        valid_checkpoint_id,
    },
};
use crate::world::WorldError;
use axum::extract::{Request, State};
use axum::http::StatusCode;
use axum::response::Response;
use serde::{Deserialize, Serialize};
use std::sync::Arc;
use uuid::Uuid;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CreateCheckpoint {
    #[serde(default)]
    scenario: bool,
    id: Uuid,
    label: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CatalogRequest {
    before: Option<CheckpointCursor>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CheckpointId {
    id: Uuid,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct DeleteCheckpoint {
    id: String,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct LoadCheckpoint {
    #[serde(default)]
    keep_current_models: bool,
    id: String,
    request_id: Uuid,
}

#[derive(Deserialize)]
#[serde(
    tag = "operation",
    rename_all = "kebab-case",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
enum ReceiptRequest {
    Create {
        request_id: Uuid,
        label: String,
        scenario: bool,
        timeline: String,
    },
    Load {
        request_id: Uuid,
        save_id: String,
        keep_current_models: bool,
        timeline: String,
    },
}

#[derive(Serialize)]
struct ReceiptResponse {
    ok: bool,
    scope: String,
    status: CreationReceipt,
    message: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    result: Option<ResultMessage>,
}

#[derive(Serialize)]
struct ResultMessage {
    #[serde(skip_serializing_if = "Option::is_none")]
    save: Option<CheckpointSummary>,
    ok: bool,
    code: &'static str,
    message: &'static str,
}

#[derive(Serialize)]
struct Saved<T = ()> {
    ok: bool,
    id: String,
    message: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    failure: Option<T>,
}

pub(super) async fn list(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let call = match operation::<CatalogRequest>(&state, request).await {
        Ok(call) => call,
        Err(error) => return error,
    };
    if call
        .input
        .before
        .as_ref()
        .is_some_and(|cursor| !cursor.valid())
    {
        return invalid_request();
    }
    let mut scope = (*call.authorized).clone();
    let mut source = None;
    if let Some(host) = scope.lab_permit()
        && let Ok(approved) = host.for_catalog().await
    {
        source = approved.source_proof().cloned();
        scope = scope.for_lab_source(approved);
    }
    let listing = state.checkpoints.catalog(call.input.before, source).await;
    publish(&state, &scope, || listing.map_err(|error| failure(&error)))
}

fn create_kind(authorized: &AuthorizedScope, scenario: bool) -> Option<MetadataKind> {
    match (scenario, authorized.lab_permit()) {
        (false, _) => Some(MetadataKind::Manual),
        (true, Some(_)) => Some(MetadataKind::Scenario),
        _ => None,
    }
}

// A repeated UUID can name an older Lab origin. Bind disclosure to that
// origin as well as this operator's current grant, including after reconnect.
async fn point_access(
    authorized: &AuthorizedScope,
    point: Option<&CheckpointSummary>,
) -> Result<AuthorizedScope, AccessError> {
    if let (Some(host), Some(point)) = (authorized.lab_permit(), point) {
        return Ok(authorized.for_lab_source(host.for_source(point.origin.as_ref()).await?));
    }
    Ok(authorized.clone())
}

pub(super) async fn create(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let call = match operation::<CreateCheckpoint>(&state, request).await {
        Ok(call) => call,
        Err(error) => return error,
    };
    let label = call.input.label.trim();
    if label.is_empty() || label.encode_utf16().count() > 80 {
        return invalid_request();
    }
    let Some(kind) = create_kind(&call.authorized, call.input.scenario) else {
        return invalid_request();
    };
    let allowed = authorizer(&state, call.authorized.clone(), call.custody);
    let result = state
        .checkpoints
        .manual_checkpoint(call.input.id, label.to_owned(), kind, allowed)
        .await;
    let access = match point_access(&call.authorized, result.as_ref().ok()).await {
        Ok(access) => access,
        Err(error) => return access_failure(error),
    };
    publish(&state, &access, || {
        let save = result.map_err(|error| mutation_failure(&error))?;
        Ok(ResultMessage {
            ok: true,
            code: "saved",
            message: "Checkpoint created.",
            save: Some(save),
        })
    })
}

pub(super) async fn delete(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let call = match operation::<DeleteCheckpoint>(&state, request).await {
        Ok(call) => call,
        Err(error) => return error,
    };
    let predecessor = call.input.id == "before-load";
    if (predecessor && call.authorized.lab_permit().is_none())
        || !valid_checkpoint_id(&call.input.id)
    {
        return invalid_request();
    }
    let permit = match source_access(&state, &call.authorized, &call.input.id).await {
        Ok(access) => access,
        Err(response) => return response,
    };
    let allowed=authorizer(&state,permit.clone(),call.custody);
    let result = if predecessor {
        state.checkpoints.delete_pre_load(allowed).await
    } else if let Ok(id) = Uuid::parse_str(&call.input.id) {
        state.checkpoints.delete(id, allowed).await
    } else {
        return invalid_request();
    };
    publish(&state, &permit, || {
        result.map_err(|error| mutation_failure(&error))?;
        Ok(Saved::<()> {
            ok: true,
            id: call.input.id,
            message: "Save deleted.",
            failure: None,
        })
    })
}

pub(super) async fn receipt(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let call = match operation::<ReceiptRequest>(&state, request).await {
        Ok(call) => call,
        Err(error) => return error,
    };
    let (request_id, label, timeline, scenario) = match call.input {
        ReceiptRequest::Create {
            request_id,
            label,
            timeline,
            scenario,
        } => (request_id, label, timeline, scenario),
        ReceiptRequest::Load {
            request_id,
            save_id,
            keep_current_models,
            timeline,
        } => {
            return load_receipt(
                &state,
                &call.authorized,
                request_id,
                &save_id,
                keep_current_models,
                &timeline,
            )
            .await;
        }
    };
    let label = label.trim();
    let Some(kind) = create_kind(&call.authorized, scenario) else {
        return invalid_request();
    };
    if timeline != call.authorized.scope.timeline_id
        || label.is_empty()
        || label.encode_utf16().count() > 80
    {
        return invalid_request();
    }
    let observed = state
        .checkpoints
        .creation_receipt(request_id, label.to_owned(), kind)
        .await;
    let point = observed.as_ref().ok().and_then(|(_, point)| point.as_ref());
    let access = match point_access(&call.authorized, point).await {
        Ok(access) => access,
        Err(error) => return access_failure(error),
    };
    publish(&state, &access, || {
        let (status, save) = observed.map_err(|error| failure(&error))?;
        let scope = call.authorized.scope.key().map_err(|_| busy())?;
        let message = match status {
            CreationReceipt::Resolved => "The original checkpoint was created.",
            CreationReceipt::Pending => {
                "The original checkpoint is still being created. Nothing was resubmitted."
            }
            CreationReceipt::Unknown => {
                "The original checkpoint has no confirmed published result. Nothing was resubmitted."
            }
        };
        Ok(ReceiptResponse {
            ok: true,
            scope,
            status,
            message,
            result: save.map(|point| ResultMessage {
                save: Some(point),
                ok: true,
                code: "saved",
                message,
            }),
        })
    })
}

const LOADED: &str = "The checkpoint was loaded. The world opened paused.";
const RESTARTED: &str = "The scenario restarted from the beginning.";
const REFUSED_LOAD: &str = "The checkpoint could not be loaded. The previous world was kept.";
const LOAD_PENDING: &str = "The original load is still in progress. Nothing was resubmitted.";
const LOAD_CONFLICT: &str = "The saved checkpoint does not match the original load request.";

async fn source_access(
    state: &PlayerRoutes,
    authorized: &Arc<AuthorizedScope>,
    slot: &str,
) -> Result<Arc<AuthorizedScope>, Response> {
    if authorized.lab_permit().is_none() {
        return Ok(authorized.clone());
    }
    // No deletion or load has started. A deferred receipt read still says
    // nothing about the outcome of a previously submitted load.
    state
        .checkpoints
        .authorized_source(authorized, slot)
        .await
        .map(Arc::new)
        .map_err(|error| match error {
            AccessError::Read(_) | AccessError::Availability | AccessError::Busy => {
                deferred("The checkpoint is unavailable. Try again later.")
            }
            other => access_failure(other),
        })
}

/// Main can only restart a reviewed local opening. Only the isolated Lab
/// can select a slot. Apply this decision before probing a file or receipt.
async fn load_target(
    state: &PlayerRoutes,
    authorized: &Arc<AuthorizedScope>,
    slot: &str,
    keep_models: bool,
) -> Result<(Arc<AuthorizedScope>, Option<Arc<crate::creation::bundle::Bundle>>), Response> {
    if authorized.lab_permit().is_some() && valid_checkpoint_id(slot) {
        let access = source_access(state, authorized, slot).await?;
        return Ok((access, None));
    }
    if authorized.lab_permit().is_none()
        && slot == crate::launch::checkpoint_load::RESTART_SCENARIO
        && !keep_models
        && let Some(opening) = state.loads.restart_opening(&authorized.scope.world_id)
    {
        return Ok((authorized.clone(), Some(opening.clone())));
    }
    Err(invalid_request())
}

pub(super) async fn load(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let call = match operation::<LoadCheckpoint>(&state, request).await {
        Ok(call) => call,
        Err(response) => return response,
    };
    let (authorized, opening) = match load_target(
        &state, &call.authorized, &call.input.id, call.input.keep_current_models,
    ).await {
        Ok(target) => target,
        Err(error) => return error,
    };
    let restart = opening.is_some();
    let observed = state
        .game
        .store
        .load_receipt(
            &authorized.scope,
            call.input.request_id,
            &call.input.id,
            None,
            call.input.keep_current_models,
        )
        .await;
    let models = if call.input.keep_current_models && matches!(&observed, Ok(LoadReceipt::Missing)) {
        let Some(control) = state.decisions.lab_controls() else { return invalid_request(); };
        let selected = control.settings();
        if !selected.validate(&state.decisions.lab_model_choices()) { return invalid_request(); }
        Some(selected)
    } else { None };
    // Preserve the selected source grant through the final response frame,
    // including a replay while a different Lab scenario is running.
    publish(&state, &authorized, || {
        let prior = observed.map_err(|error| failure(&CaptureError::from(error)))?;
        let conflict = || refusal(StatusCode::CONFLICT, "idempotency-conflict", LOAD_CONFLICT);
        match prior {
            LoadReceipt::Completed => Ok(ResultMessage {
                save: None,
                ok: true,
                code: "loaded",
                message: if restart { RESTARTED } else { LOADED },
            }),
            LoadReceipt::Conflict => Err(conflict()),
            LoadReceipt::Missing => Err(match state.loads.submit(LoadRequest {
                id: call.input.request_id,
                slot: call.input.id,
                models,
                authorized: authorized.clone(),
                custody: call.custody,
                opening,
            }) {
                Ok(LoadState::Pending) => refusal(StatusCode::ACCEPTED, "pending", LOAD_PENDING),
                Ok(LoadState::Refused) => refusal(StatusCode::CONFLICT, "loading", REFUSED_LOAD),
                Ok(LoadState::Conflict) => conflict(),
                Ok(LoadState::Missing) => unreachable!("the load was admitted or refused"),
                Err(()) => refusal(
                    StatusCode::CONFLICT,
                    "deferred",
                    "Another checkpoint is loading. Try again after it finishes.",
                ),
            }),
        }
    })
}

async fn load_receipt(
    state: &PlayerRoutes,
    authorized: &Arc<AuthorizedScope>,
    request_id: Uuid,
    slot: &str,
    keep_models: bool,
    timeline: &str,
) -> Response {
    if timeline.is_empty() || timeline.len() > 200 {
        return invalid_request();
    }
    let (authorized, opening) = match load_target(state, authorized, slot, keep_models).await {
        Ok(target) => target,
        Err(error) => return error,
    };
    let restart = opening.is_some();
    let observed = state
        .game
        .store
        .load_receipt(&authorized.scope, request_id, slot, Some(timeline), keep_models)
        .await;
    publish(state, &authorized, || {
        let prior = observed.map_err(|error| failure(&CaptureError::from(error)))?;
        let loaded = if restart { RESTARTED } else { LOADED };
        let conflict = || refusal(StatusCode::CONFLICT, "idempotency-conflict", LOAD_CONFLICT);
        let (status, message, result) = match prior {
            LoadReceipt::Completed => (
                CreationReceipt::Resolved,
                loaded,
                Some(ResultMessage {
                    save: None,
                    ok: true,
                    code: "loaded",
                    message: loaded,
                }),
            ),
            LoadReceipt::Conflict => return Err(conflict()),
            LoadReceipt::Missing => match state
                .loads
                .status(&authorized.scope, request_id, slot, timeline, keep_models)
                .map_err(|_| busy())?
            {
                LoadState::Pending => (CreationReceipt::Pending, LOAD_PENDING, None),
                LoadState::Refused => (
                    CreationReceipt::Resolved,
                    REFUSED_LOAD,
                    Some(ResultMessage {
                        save: None,
                        ok: false,
                        code: "loading",
                        message: REFUSED_LOAD,
                    }),
                ),
                LoadState::Missing => (
                    CreationReceipt::Unknown,
                    "The original load has no confirmed installation record. Nothing was loaded again.",
                    None,
                ),
                LoadState::Conflict => return Err(conflict()),
            },
        };
        Ok(ReceiptResponse {
            ok: true,
            scope: authorized.scope.key().map_err(|_| busy())?,
            status,
            message,
            result,
        })
    })
}

pub(super) async fn ack(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let call = match operation::<CheckpointId>(&state, request).await {
        Ok(call) => call,
        Err(error) => return error,
    };
    let allowed = authorizer(&state, call.authorized.clone(), call.custody);
    let result = state.checkpoints.acknowledge(call.input.id, allowed).await;
    publish(&state, &call.authorized, || {
        let (acknowledged, failure) = result.map_err(|error| mutation_failure(&error))?;
        Ok(Saved {
            ok: true,
            id: call.input.id.to_string(),
            message: if acknowledged {
                "Checkpoint failure acknowledged."
            } else {
                "That failure was already acknowledged or replaced by a newer one."
            },
            failure,
        })
    })
}

fn invalid_request() -> Response {
    refusal(
        StatusCode::BAD_REQUEST,
        "request",
        "This request could not be read.",
    )
}

// Only a mutation's own queue refusal proves it never started.
fn mutation_failure(error: &CaptureError) -> Response {
    match error {
        CaptureError::Busy => deferred("Checkpoint files are busy. Try again shortly."),
        _ => failure(error),
    }
}

fn failure(error: &CaptureError) -> Response {
    match error {
        CaptureError::Referenced => refusal(
            StatusCode::CONFLICT,
            "checkpoint-referenced",
            "The current Lab session or a retained run still uses this checkpoint.",
        ),
        CaptureError::Conflict => refusal(
            StatusCode::CONFLICT,
            "idempotency-conflict",
            "Save identity conflicts.",
        ),
        CaptureError::World(
            WorldError::Storage(StoreError::StaleCut)
            | WorldError::Commit(CommitError::RolledBack(StoreError::StaleCut)),
        ) => access_failure(AccessError::Changed),
        _ => busy(),
    }
}
