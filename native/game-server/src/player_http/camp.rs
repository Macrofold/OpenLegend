//! Restricted camp layouts use the scoped material grant in both preview and commit.
//! The simulation owns the geometry and the consequence of starting each plan.
use super::*;
use crate::world::ApplicationStart;
use openlegend_simulation::runtime::{
    RuntimeAssemblyPlan, RuntimeAssemblyShape, RuntimeDirectOutput, RuntimeError, RuntimePlayerCommand,
};

pub(super) async fn catalogue(
    State(state): State<PlayerRoutes>,
    headers: HeaderMap,
) -> Response {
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
    let result = state
        .game
        .world
        .capture(move |session| {
            authority
                .current(&scope, Capability::Play, false, |scope, _| {
                    let sight = |ray: &openlegend_simulation::geometry::SightRay| {
                        let spatial = game
                            .spatial
                            .current(session.structure_scene()?.as_ref(), game.host.budget())
                            .map_err(RuntimeError::application_refused)?;
                        Ok(spatial.clear_interaction_line(ray))
                    };
                    session.with_assembly_catalogue(
                        &scope.account_id, &scope.actor_id, &grants, sight,
                        |value| encode_catalogue(&value, game.host.budget()),
                    )
                })
                .map_err(RuntimeError::application_refused)?
        })
        .await;
    match result {
        Ok(bytes) => json_response(StatusCode::OK, bytes),
        Err(error) => failed(error),
    }
}

fn encode_catalogue(value: &impl Serialize, budget: &ByteBudget) -> Result<Bytes, RuntimeError> {
    wire::encode(value, b"", b"", budget).map_err(RuntimeError::application_refused)
}

#[derive(Serialize)]
struct Preview<'a> {
    #[serde(flatten)]
    result: &'a openlegend_simulation::commands::Outcome,
    shapes: &'a [RuntimeAssemblyShape],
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
    let budget = state.game.host.budget();
    let (plan, _custody): (RuntimeAssemblyPlan, _) = match json(&parts.headers, body, budget).await {
        Ok(value) => value,
        Err(response) => return response,
    };
    if !plan.valid() {
        return access_failure(AccessError::Forbidden);
    }
    let grants = match state
        .game
        .construction_materials(&scope.scope.actor_id)
        .await
    {
        Ok(grants) => grants,
        Err(error) => return failed(error.into()),
    };
    if grants.ordinary() { return access_failure(AccessError::Forbidden); }
    let shapes = Arc::new(std::sync::Mutex::new(None));
    let preparing = shapes.clone();
    let authority = state.authority.clone();
    let start_scope = scope.clone();
    let publish_authority = state.authority.clone();
    let game = state.game.clone();
    let preview_budget = game.host.budget().clone();
    let result = state
        .game
        .world
        .execute_and_publish(
            #[cfg(feature = "profile-campaign")]
            openlegend_simulation::profile::sites::TURN_COMMAND,
            move |session| {
                authority.current(&start_scope, Capability::Play, true, |_, _| ())?;
                let account = &start_scope.scope.account_id;
                let actor = &start_scope.scope.actor_id;
                let (shapes, storage) = session.with_assembly_preview_shapes(
                    account,
                    actor,
                    &plan,
                    |values| {
                        let bytes = values
                            .iter()
                            .try_fold(0usize, |bytes, shape| {
                                bytes
                                    .checked_add(
                                        std::mem::size_of::<RuntimeAssemblyShape>(),
                                    )?
                                    .checked_add(shape.id.len())
                            })
                            .ok_or(openlegend_simulation::host::CapacityError)?;
                        let storage = preview_budget.reserve(bytes)?;
                        Ok((values.to_vec(), storage))
                    },
                )?;
                let command = RuntimePlayerCommand::PlaceAssembly(&plan);
                *preparing
                    .lock()
                    .map_err(RuntimeError::application_refused)? = Some((shapes, storage));
                Ok(ApplicationStart::Candidate(
                    session.begin_player_command_with_materials(
                        "construction-placement-preview",
                        actor,
                        command,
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
                        "Construction preview did not roll back",
                    ));
                };
                publish_authority
                    .current(&scope, Capability::Play, true, |_, _| {
                        let shapes = shapes.lock().map_err(RuntimeError::application_refused)?;
                        let (shapes, _storage) = shapes.as_ref().ok_or_else(|| {
                            RuntimeError::application_refused(
                                "Missing reviewed construction shapes",
                            )
                        })?;
                        encode_catalogue(&Preview { result, shapes }, budget)
                    })
                    .map_err(RuntimeError::application_refused)?
            },
            |fence, key, _| Ok(fence.settle(key, false)?),
            |_| {},
        )
        .await;
    match result {
        Ok(Some(bytes)) => json_response(StatusCode::OK, bytes),
        Ok(None) => failed(WorldError::ProjectionChanged),
        Err(error) => failed(error),
    }
}
