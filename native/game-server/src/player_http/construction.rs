//! The boundary workspace reviews an exact ordinary construction command.
//! Scoped contacts select observed structures and parts. Runtime placement,
//! custody and mutation remain with the native command owner.

use super::*;
use crate::authority::RequestScope;
use crate::player_references::ReferenceIssuer;
use crate::world::ApplicationStart;
use openlegend_simulation::{
    assembly::construction::BoundaryPlan,
    reception::SensoryFacet,
    runtime::{
        NativeWorldSession, RuntimeBoundaryPreview, RuntimeBoundaryShape, RuntimeDirectOutput,
        RuntimeError, RuntimePlayerCommand,
    },
    worlds::base_observed::ObservedAssembly,
};

pub(super) async fn catalogue(State(state): State<PlayerRoutes>, headers: HeaderMap) -> Response {
    let Ok(_slot) = state.capacity.try_acquire() else {
        return busy();
    };
    let scope = match read_scope(&state.authority, &headers).await {
        Ok(scope) => Arc::new(scope),
        Err(error) => return access_failure(error),
    };
    let grants = match state
        .game
        .construction_materials(&scope.scope.actor_id)
        .await
    {
        Ok(grants) => grants,
        Err(error) => return failed(error.into()),
    };
    let authority = state.authority.clone();
    let game = state.game.clone();
    let issuer = state.references.clone();
    let captured = state
        .game
        .world
        .capture(move |session| {
            authority
                .current(&scope, Capability::Play, false, |scope, _| {
                    let budget = game.host.budget();
                    let references = issuer
                        .scoped(scope)
                        .map_err(RuntimeError::application_refused)?;
                    let scene = session.structure_scene()?;
                    session.with_boundary_catalogue(
                        &scope.account_id,
                        &scope.actor_id,
                        &grants,
                        |ray| {
                            let geometry = game
                                .spatial
                                .current(scene.as_ref(), budget)
                                .map_err(RuntimeError::application_refused)?;
                            Ok(geometry.clear_interaction_line(ray))
                        },
                        |body| {
                            let life = body.physical_life.unwrap_or(0);
                            Ok((
                                references
                                    .contact(body.source_id, life, body.lease_id)
                                    .map_err(RuntimeError::application_refused)?,
                                references
                                    .body(body.source_id, life)
                                    .map_err(RuntimeError::application_refused)?,
                            ))
                        },
                        |body, part| {
                            references
                                .personal_source(&("assembly-part", body, part))
                                .map_err(RuntimeError::application_refused)
                        },
                        |value| {
                            wire::encode(&value, b"", b"", budget)
                                .map_err(RuntimeError::application_refused)
                        },
                    )
                })
                .map_err(RuntimeError::application_refused)?
        })
        .await;
    match captured {
        Ok(bytes) => json_response(StatusCode::OK, bytes),
        Err(error) => failed(error),
    }
}

/// Resolve only the submitted exact observed revision. The regular writer
/// and preview share this boundary before either can prepare placement.
pub(crate) fn resolve_plan(
    session: &NativeWorldSession,
    scope: &RequestScope,
    issuer: &ReferenceIssuer,
    mut plan: BoundaryPlan,
) -> Result<Option<BoundaryPlan>, RuntimeError> {
    let Some(contact) = plan.root() else {
        return Ok(Some(plan));
    };
    let references = issuer
        .scoped(scope)
        .map_err(RuntimeError::application_refused)?;
    let mut resolved = None;
    session.with_player_contacts(&scope.account_id, &scope.actor_id, |body| {
        let life = body.physical_life.unwrap_or(0);
        match references.contact(body.source_id, life, body.lease_id) {
            Ok(value) if value != contact => return false,
            Ok(_) => (),
            Err(error) => {
                resolved = Some(Err(RuntimeError::application_refused(error)));
                return true;
            }
        }
        resolved = Some((|| {
            let Some(SensoryFacet::Body { body: observed }) =
                body.body_facet().map(|facet| &facet.value)
            else {
                return Ok(None);
            };
            let (revision, family_id, parts) = match &observed.assembly {
                Some(ObservedAssembly::GroundedBoundary { revision, family_id, parts, .. }) =>
                    (revision, family_id, parts.as_slice()),
                Some(ObservedAssembly::Building { revision, family_id, .. }) =>
                    (revision, family_id, &[][..]),
                _ => return Ok(None),
            };
            if Some(*revision) != plan.expected_revision() || family_id != plan.family().0 {
                return Ok(None);
            }
            let part = if let Some(selected) = plan.edit_item() {
                let body_ref = references
                    .body(body.source_id, life)
                    .map_err(RuntimeError::application_refused)?;
                let mut part_id = None;
                if plan.is_reclaim_lowered() {
                    let mut failure = None;
                    session.visit_inspected_boundary_lowered(
                        &scope.account_id, &scope.actor_id, body.source_id, |id| {
                            match references.personal_source(&("assembly-part", &body_ref, id)) {
                                Ok(reference) if reference == selected => {
                                    part_id = Some(id.to_owned());
                                    true
                                }
                                Ok(_) => false,
                                Err(error) => {
                                    failure = Some(RuntimeError::application_refused(error));
                                    true
                                }
                            }
                        },
                    )?;
                    if let Some(error) = failure { return Err(error); }
                } else {
                    for part in parts {
                        let reference = references
                            .personal_source(&("assembly-part", &body_ref, &part.id))
                            .map_err(RuntimeError::application_refused)?;
                        if reference == selected {
                            part_id = Some(part.id.clone());
                            break;
                        }
                    }
                }
                let Some(part_id) = part_id else {
                    return Ok(None);
                };
                Some(part_id)
            } else {
                None
            };
            Ok(Some((body.source_id.to_owned(), part)))
        })());
        true
    })?;
    let Some((root, part)) = resolved.transpose()?.flatten() else {
        return Ok(None);
    };
    plan.set_root(root);
    if let Some(part) = part {
        plan.set_edit_item(part);
    }
    Ok(Some(plan))
}

#[derive(Serialize)]
struct Preview<'a> {
    #[serde(flatten)]
    result: &'a openlegend_simulation::commands::Outcome,
    shapes: &'a [RuntimeBoundaryShape],
    #[serde(skip_serializing_if = "Option::is_none")]
    building: Option<&'a serde_json::value::RawValue>,
}

pub(super) async fn preview(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let Ok(_slot) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let scope = match scope(&state.authority, &parts.headers, None).await {
        Ok(scope) => Arc::new(scope),
        Err(error) => return access_failure(error),
    };
    let (plan, _custody): (BoundaryPlan, _) =
        match json(&parts.headers, body, state.game.host.budget()).await {
            Ok(value) => value,
            Err(response) => return response,
        };
    if !plan.valid() {
        return request_error();
    }
    let grants = match state
        .game
        .construction_materials(&scope.scope.actor_id)
        .await
    {
        Ok(grants) => grants,
        Err(error) => return failed(error.into()),
    };
    if !grants.ordinary() {
        return access_failure(AccessError::Forbidden);
    }
    let shapes = Arc::new(std::sync::Mutex::new(None::<RuntimeBoundaryPreview>));
    let building = Arc::new(std::sync::Mutex::new(None::<Box<serde_json::value::RawValue>>));
    let drawing = building.clone();
    let preparing = shapes.clone();
    let authority = state.authority.clone();
    let issuer = state.references.clone();
    let start_scope = scope.clone();
    let game = state.game.clone();
    let publisher = state.authority.clone();
    let result = state
        .game
        .world
        .execute_and_publish(
            #[cfg(feature = "profile-campaign")]
            openlegend_simulation::profile::sites::TURN_COMMAND,
            move |session| {
                authority.current(&start_scope, Capability::Play, true, |_, _| ())?;
                let scope = &start_scope.scope;
                let Some(plan) = resolve_plan(session, scope, &issuer, plan)? else {
                    return Err(WorldError::ProjectionChanged);
                };
                if matches!(plan, BoundaryPlan::Building { .. }) {
                    let view = session.with_building_view(
                        &scope.account_id, &scope.actor_id, &plan,
                        |view| serde_json::value::to_raw_value(view).map_err(RuntimeError::application_refused),
                    )?;
                    *drawing.lock().map_err(RuntimeError::application_refused)? = view;
                } else {
                    session.with_boundary_preview_shapes(
                        &scope.account_id,
                        &scope.actor_id,
                        &plan,
                        |value| {
                            *preparing
                                .lock()
                                .map_err(RuntimeError::application_refused)? = Some(value);
                            Ok(())
                        },
                    )?;
                }
                Ok(ApplicationStart::Candidate(
                    session.begin_player_command_with_materials(
                        "boundary-construction-preview",
                        &scope.actor_id,
                        RuntimePlayerCommand::Construction(&plan),
                        true,
                        Some(grants),
                    )?,
                ))
            },
            move |question| {
                let game = game.clone();
                async move { game.answer_operation(question).await }
            },
            move |output, budget| {
                let RuntimeDirectOutput::Preview(result, _) = output else {
                    return Err(RuntimeError::application_refused(
                        "Boundary preview did not roll back",
                    ));
                };
                publisher
                    .current(&scope, Capability::Play, true, |_, _| {
                        let shapes = shapes.lock().map_err(RuntimeError::application_refused)?;
                        let shapes = shapes
                            .as_ref()
                            .map_or(&[][..], |preview| preview.shapes.as_slice());
                        let building = building.lock().map_err(RuntimeError::application_refused)?;
                        wire::encode(&Preview { result, shapes, building: building.as_deref() }, b"", b"", budget)
                            .map_err(RuntimeError::application_refused)
                    })
                    .map_err(RuntimeError::application_refused)?
            },
            |fence, key, _| Ok(fence.settle(key, false)?),
            |_| {},
        )
        .await;
    match result {
        Ok(Some(bytes)) => json_response(StatusCode::OK, bytes),
        Ok(None) | Err(WorldError::ProjectionChanged) => refusal(
            StatusCode::CONFLICT,
            "placement-changed",
            "The selected construction site changed. Review it again.",
        ),
        Err(error) => failed(error),
    }
}
