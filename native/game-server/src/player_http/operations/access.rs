//! Access administration uses the existing browser operations endpoints and
//! never discloses invitation secrets in the roster.

use super::super::{
    PlayerRoutes, access_failure, busy, failed, json, json_response, request_error, scope, wire,
};
use crate::{
    access_http::refusal,
    authority::{
        AccessError, AccessUpdateError, AuthorizedScope, Capability, UpdateGrant,
        invites::{AccessRoster, GrantView, InviteError, InviteView, NewInvite},
        now_ms,
    },
    live_save::ProtectedGameplaySave,
    store::{CommitError, StoreError},
    world::{ProtectedCommit, WorldError},
};
use axum::{
    extract::{Request, State},
    http::StatusCode,
    response::{IntoResponse, Response},
};
use openlegend_simulation::{
    host::{ByteReservation, CandidateKey},
    runtime::{
        InvitationActor, NativeWorldSession, RuntimeDirectOutput, RuntimeError, RuntimeSave,
    },
    values::is_safe_record_id,
};
use serde::{Deserialize, Serialize};
use std::mem::size_of;
use uuid::Uuid;

mod binding;
pub(in crate::player_http) use binding::change;

#[derive(Serialize)]
pub(super) struct AccessSection<'a> {
    grants: Vec<GrantView<'a>>,
    invites: Vec<InviteView<'a>>,
    candidates: &'a [InvitationActor],
}

impl<'a> AccessSection<'a> {
    pub(super) fn new(roster: &'a AccessRoster, own: &'a str) -> Self {
        Self {
            grants: roster.grants(own).collect(),
            invites: roster.invitations(now_ms()).collect(),
            candidates: &roster.candidates.actors,
        }
    }
}

pub(super) fn failure(error: InviteError) -> Response {
    match error {
        InviteError::Access(error) => access_failure(error),
        InviteError::Conflict => conflict(),
        InviteError::Refused(message) => refusal(StatusCode::CONFLICT, "invite", message),
    }
}

fn conflict() -> Response {
    refusal(
        StatusCode::CONFLICT,
        "conflict",
        "Access changed. Refresh and try again.",
    )
}

fn updated(message: &'static str) -> Response {
    axum::Json(serde_json::json!({ "ok":true, "message":message })).into_response()
}

#[derive(Serialize)]
struct Created<'a> {
    ok: bool,
    message: &'static str,
    link: String,
    invite: InviteView<'a>,
}

pub(in crate::player_http) async fn create(
    State(state): State<PlayerRoutes>,
    request: Request,
) -> Response {
    let Ok(_permit) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let authorized = match scope(&state.authority, &parts.headers, None).await {
        Ok(scope) => scope,
        Err(error) => return access_failure(error),
    };
    let budget = state.game.host.budget();
    let (mut request, _custody): (NewInvite, _) = match json(&parts.headers, body, budget).await {
        Ok(value) => value,
        Err(error) => return error,
    };
    if !request.valid() {
        return request_error();
    }
    if let Err(error) =
        state
            .authority
            .current(&authorized, Capability::ManageAccess, false, |_, _| ())
    {
        return access_failure(error);
    }
    if !state.authority.invite_mode() {
        return failure(InviteError::Refused(
            "Invites need OIDC sign-in; local mode has a single player.",
        ));
    }
    let _barrier = if let Some(actor) = request.actor_id.clone() {
        let barrier = match state.saves.enter_protected().await {
            Ok(barrier) => barrier,
            Err(error) => return failed(error),
        };
        match state
            .game
            .world
            .capture(move |world| world.may_invite_actor(&actor))
            .await
        {
            Ok(true) => (),
            Ok(false) => {
                return failure(InviteError::Refused(
                    "That character cannot be offered to a new player.",
                ));
            }
            Err(error) => return failed(error),
        }
        Some(barrier)
    } else {
        None
    };
    let Some(origin) = parts
        .headers
        .get("origin")
        .and_then(|value| value.to_str().ok())
    else {
        return request_error();
    };
    // The outer middleware requires this exact configured browser origin
    // before admitting any POST. Use it only to build the one-time link.
    let result = match state.authority.issue_invite(&authorized, request).await {
        Ok(invite) => invite,
        Err(error) => return failure(error),
    };
    match state
        .authority
        .current(&authorized, Capability::ManageAccess, false, |_, _| {
            let body = Created {
                ok: true,
                message: "Invite created. Copy the link now; it is shown only once.",
                link: format!("{origin}/auth/invite?token={}", result.token),
                invite: result.view(),
            };
            wire::encode(&body, b"", b"", budget)
        }) {
        Ok(Ok(bytes)) => json_response(StatusCode::OK, bytes),
        Ok(Err(_)) => busy(),
        Err(error) => access_failure(error),
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Revoke {
    id: Uuid,
}

pub(in crate::player_http) async fn revoke(
    State(state): State<PlayerRoutes>,
    request: Request,
) -> Response {
    let Ok(_permit) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let authorized = match scope(&state.authority, &parts.headers, None).await {
        Ok(scope) => scope,
        Err(error) => return access_failure(error),
    };
    let (request, _custody): (Revoke, _) =
        match json(&parts.headers, body, state.game.host.budget()).await {
            Ok(value) => value,
            Err(error) => return error,
        };
    match state.authority.revoke_invite(&authorized, request.id).await {
        Ok(message) => updated(message),
        Err(error) => failure(error),
    }
}

pub(in crate::player_http) async fn update_grant(
    State(state): State<PlayerRoutes>,
    request: Request,
) -> Response {
    let Ok(permit) = state.capacity.clone().try_acquire_owned() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let authorized = match scope(&state.authority, &parts.headers, None).await {
        Ok(scope) => scope,
        Err(error) => return access_failure(error),
    };
    let (request, custody): (UpdateGrant, _) =
        match json(&parts.headers, body, state.game.host.budget()).await {
            Ok(value) => value,
            Err(error) => return error,
        };
    if request.capabilities.len() > 5
        || !is_safe_record_id(&request.account_id)
        || request.account_id.encode_utf16().count() > 100
        || request.expected_revision > openlegend_simulation::identity::MAX_SAFE_INTEGER
    {
        return request_error();
    }
    // Once admitted, the transaction and its disclosure fence must settle
    // together even if the connection stops waiting for its response.
    match tokio::spawn(async move {
        let _permit = permit;
        let _custody = custody;
        commit_capability_change(&state, &authorized, request).await
    })
    .await
    {
        Ok(Ok(())) => updated("Access updated."),
        Ok(Err(CapabilityFailure::Access(AccessUpdateError::Conflict))) => conflict(),
        Ok(Err(CapabilityFailure::Access(AccessUpdateError::Access(error)))) => {
            access_failure(error)
        }
        Ok(Err(CapabilityFailure::World(error))) => failed(error),
        Err(_) => access_failure(crate::authority::AccessError::Availability),
    }
}

enum CapabilityFailure {
    Access(AccessUpdateError),
    World(WorldError),
}

async fn commit_capability_change(
    state: &PlayerRoutes,
    authorized: &AuthorizedScope,
    request: UpdateGrant,
) -> Result<(), CapabilityFailure> {
    let Some((plan, mut fence)) = state
        .authority
        .prepare_capability_change(authorized, request, || state.saves.signal_view())
        .await
        .map_err(CapabilityFailure::Access)?
    else {
        return Ok(());
    };
    let _barrier = state
        .saves
        .enter_protected()
        .await
        .map_err(CapabilityFailure::World)?;
    let _change = fence.lock_changes().await;
    let (account, actor, can_play) = plan
        .native_input()
        .map_err(WorldError::from)
        .map_err(CapabilityFailure::World)?;
    let writer = state.game.store.clone();
    let language = state.game.language().cloned();
    let result = commit_access_save(
        state,
        move |world| world.begin_journal_access_change(account, actor, can_play),
        move |save, prefix| -> ProtectedCommit<'_> {
            Box::pin(async move {
                let projection = plan.project(save.projection(&writer, language.as_deref()));
                let acknowledgement = writer.commit_save(prefix, &[], &projection).await?;
                save.record_commit(&projection.ordinary);
                Ok(acknowledgement)
            })
        },
    )
    .await;
    match result {
        Ok(true) => Ok(()),
        Ok(false) => Err(CapabilityFailure::Access(AccessUpdateError::Conflict)),
        Err(WorldError::Commit(CommitError::RolledBack(StoreError::StaleCut))) => {
            Err(CapabilityFailure::Access(AccessError::Changed.into()))
        }
        Err(error) => {
            if matches!(error, WorldError::RecoveryRequired) {
                fence.uncertain();
            }
            Err(CapabilityFailure::World(error))
        }
    }
}

struct PreparedAccessSave {
    save: Option<ProtectedGameplaySave>,
    _custody: ByteReservation,
}

/// Hold the native candidate through its ordinary projections and the paired
/// authority transaction. Notify dependent readers only after the native ACK.
async fn commit_access_save(
    state: &PlayerRoutes,
    begin: impl FnOnce(&mut NativeWorldSession) -> Result<CandidateKey, RuntimeError> + Send + 'static,
    commit: impl for<'a> FnOnce(&'a ProtectedGameplaySave, &'a RuntimeSave) -> ProtectedCommit<'a>
    + Send
    + 'static,
) -> Result<bool, WorldError> {
    let game = state.game.clone();
    let writer = game.store.clone();
    let result = state
        .game
        .world
        .execute_protected(
            begin,
            move |question| {
                let game = game.clone();
                async move { game.answer_operation(question).await }
            },
            move |output, budget| {
                let RuntimeDirectOutput::Prepared(prepared) = output else {
                    return Err(RuntimeError::application_refused(StoreError::InvalidRecord));
                };
                let save = if prepared.outcome().ok {
                    if prepared.protected_save().is_none() {
                        return Err(RuntimeError::application_refused(
                            StoreError::DerivedProjectionRequired,
                        ));
                    }
                    Some(ProtectedGameplaySave::prepare(&prepared, &writer, budget)?)
                } else {
                    None
                };
                Ok(PreparedAccessSave {
                    save,
                    _custody: budget.reserve(size_of::<PreparedAccessSave>())?,
                })
            },
            || Ok(()),
            move |prepared, prefix| -> ProtectedCommit<'_> {
                match &prepared.save {
                    Some(save) => commit(save, prefix),
                    None => Box::pin(async {
                        Err(CommitError::RolledBack(
                            StoreError::DerivedProjectionRequired,
                        ))
                    }),
                }
            },
        )
        .await?;
    let Some(save) = result.and_then(|prepared| prepared.save) else {
        return Ok(false);
    };
    save.acknowledged(&state.saves);
    Ok(true)
}
