//! Optional, actor-scoped travel comparisons. Only the two winning paths
//! survive this read. Selecting a new walk goes through ordered input.
use super::*;
use crate::{
    player_command::{PlaceReference, SelectedKnownPlace},
    player_references::PlotSelection,
    spatial::NavigationBuild,
    world_input::{StorageSelection, trip::Offer},
};
use openlegend_simulation::{
    geometry::{NavigationResult, RoutePlan, travel::TravelCost},
    runtime::{RuntimeError, RuntimeTrip, TripOption},
    state::SurfacePoint,
};

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Target {
    position: Option<SurfacePoint>,
    known_place: Option<PlaceReference>,
    known_plot: Option<PlotSelection>,
    storage_approach: Option<StorageSelection>,
    action_id: Option<String>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Row<'a> {
    choice: String,
    avoid: bool,
    exit_only: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    exit_target: Option<&'a SurfacePoint>,
    #[serde(flatten)]
    travel: TravelCost,
    crossings: &'a [(f64, f64)],
    exposure_label: Option<&'a str>,
}
#[derive(Serialize)]
struct Comparison<'a> {
    ok: bool,
    options: Vec<Row<'a>>,
    incomplete: bool,
}

pub(super) async fn compare(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let Ok(_slot) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let audience = match scope(&state.authority, &parts.headers, None).await {
        Ok(a) => Arc::new(a),
        Err(e) => return access_failure(e),
    };
    let budget = state.game.host.budget();
    let (target, _cost): (Target, _) = match json(&parts.headers, body, budget).await {
        Ok(v) => v,
        Err(e) => return e,
    };
    if [
        target.position.is_some(),
        target.known_place.is_some(),
        target.known_plot.is_some(),
        target.storage_approach.is_some(),
        target.action_id.is_some(),
    ]
    .into_iter()
    .filter(|v| *v)
    .count()
        != 1
        || target.known_place.as_ref().is_some_and(|p| !p.valid())
        || target
            .storage_approach
            .as_ref()
            .is_some_and(|s| !s.valid() || s.root_id != s.container_id)
        || target
            .position
            .as_ref()
            .is_some_and(|p| !crate::world_input::valid_input_id(&p.surface_id))
    {
        return request_error();
    }
    let until = tokio::time::Instant::now() + REQUEST_TIMEOUT;
    match tokio::time::timeout_at(until, read(&state, audience, target, until)).await {
        Ok(Ok(Some(bytes))) => json_response(StatusCode::OK, bytes),
        Ok(Ok(None)) => changed(),
        Ok(Err(e)) => failed(e),
        Err(_) => busy(),
    }
}

fn changed() -> Response {
    refusal(
        StatusCode::CONFLICT,
        "route-changed",
        "The route has changed. Compare the routes again.",
    )
}

async fn read(
    state: &PlayerRoutes,
    audience: Arc<AuthorizedScope>,
    target: Target,
    until: tokio::time::Instant,
) -> Result<Option<Bytes>, WorldError> {
    let cancel = tokio_util::sync::CancellationToken::new();
    let (mark, nonce) = state.inputs.trip_mark(&audience, cancel.clone().drop_guard())?;
    let _end = cancel.clone().drop_guard();
    let selected = if let Some(reference) = &target.known_place {
        let Some(place) = SelectedKnownPlace::read(
            &state.game,
            &state.authority,
            &audience,
            reference,
            Some(until),
        )
        .await?
        else {
            return Ok(None);
        };
        Some(place)
    } else {
        None
    };
    let reader = audience.clone();
    let game = state.game.clone();
    let issuer = state.references.clone();
    let trip = state
        .game
        .world
        .capture(move |world| {
            let scope = &reader.scope;
            let mut location = target.position;
            if let Some(plot) = target.known_plot {
                location = plot.resolve(world, scope, &issuer)?;
            }
            if let Some(p) = selected {
                location = game
                    .world
                    .with_current_player_history(world, &p.evidence, |_| p.destination())
                    .map_err(RuntimeError::application_refused)?
                    .flatten()
                    .cloned();
            }
            let mut storage = None;
            if let Some(s) = target.storage_approach {
                issuer.resolve_contact_matching(
                    world,
                    scope,
                    &s.root_id,
                    None,
                    |contact| {
                        storage = world.storage_approach(
                            &scope.account_id,
                            &scope.actor_id,
                            contact,
                            s.placement_revision,
                            s.geometry_revision,
                        )?;
                        Ok(storage.is_some())
                    },
                    game.host.budget(),
                )?;
            }
            world.trip(
                &scope.account_id,
                &scope.actor_id,
                location.as_ref(),
                storage.as_ref().map(|v| &v.0),
                target.action_id.as_deref(),
            )
        })
        .await?;
    let Some(mut trip) = trip else {
        return Ok(None);
    };
    let spatial = state.game.spatial.clone();
    let budget = state.game.host.budget().clone();
    if cancel.is_cancelled() {
        return Ok(None);
    }
    let search_cancel = cancel.clone();
    let result = state
        .game
        .host
        .compute(move || {
            let mut options = Vec::with_capacity(2);
            let mut incomplete = false;
            for avoid in [false, true] {
                if !avoid && trip.queries.avoid_exposure {
                    continue;
                }
                let (chosen, limited) = search(&trip, avoid, &spatial, &budget, || {
                    search_cancel.is_cancelled() || tokio::time::Instant::now() >= until
                })?;
                incomplete |= limited;
                let Some(chosen) = chosen else { break };
                let compare = !avoid && chosen.travel.entries != 0 && trip.exposure_label.is_some();
                options.push(chosen);
                if !compare {
                    break;
                }
            }
            trip.structures = None;
            Ok::<_, WorldError>(Arc::new(Offer {
                trip,
                options,
                mark,
                nonce,
                incomplete,
            }))
        })
        .await;
    // Supersession can interrupt the spatial provider with an error.
    // Report the changed route before interpreting the worker result.
    if cancel.is_cancelled() {
        return Ok(None);
    }
    let offer = result??;
    let rows = offer
        .options
        .iter()
        .enumerate()
        .map(|(index, option)| {
            Ok::<_, WorldError>(Row {
                choice: offer
                    .token(&state.references, &audience.scope, index)
                    .ok_or(StoreError::Capacity)?,
                avoid: option.avoid,
                exit_only: option.exit_target.is_some(),
                exit_target: option.exit_target.as_ref(),
                travel: option.travel,
                crossings: &option.crossings,
                exposure_label: offer.trip.exposure_label.as_deref(),
            })
        })
        .collect::<Result<Vec<_>, _>>()?;
    let bytes = wire::encode(
        &Comparison {
            ok: true,
            options: rows,
            incomplete: offer.incomplete,
        },
        b"",
        b"",
        state.game.host.budget(),
    )
    .map_err(|_| StoreError::Capacity)?;
    // A search can take longer than a recall edit or a change of control.
    // Do all pricing and encoding off the writer. Only check the reader and
    // release the funded result here, in input -> authority -> history order.
    let inputs = state.inputs.clone();
    let history = state.game.world.clone();
    state
        .game
        .world
        .capture(move |world| {
            let scope = &audience.scope;
            if !offer
                .trip
                .may_disclose(world, &scope.account_id, &scope.actor_id)?
            {
                return Ok(Ok(None));
            }
            Ok(inputs
                .publish_trip(&audience, offer, || {
                    history
                        .with_unedited_history(&scope.actor_id, || Ok(()))
                        .map(|lease| lease.is_some())
                        .map_err(|_| crate::authority::AccessError::Availability)
                })
                .map(|_| Some(bytes))
                .map_err(WorldError::from))
        })
        .await?
}

fn search(
    trip: &RuntimeTrip,
    avoid: bool,
    spatial: &crate::spatial::InstalledSpatial,
    budget: &ByteBudget,
    mut cancel: impl FnMut() -> bool,
) -> Result<(Option<TripOption>, bool), WorldError> {
    let (mut query, _query) = trip.search_input(avoid, budget)?;
    let _pending_storage;
    if query.navigation.is_empty() {
        let (mut direct, funding) = spatial
            .compute(
                trip.structures.as_ref(),
                &query,
                &query.routing,
                budget,
                NavigationBuild::OnDemand,
                &mut cancel,
            )?
            .into_parts();
        let pending = match direct.routes.pop() {
            Some(RoutePlan::Reached { path, travel, .. }) => {
                return Ok((
                    Some(trip.option(path, Some(travel), None, avoid, budget)?),
                    false,
                ));
            }
            Some(RoutePlan::Pending { request, .. }) => request,
            Some(RoutePlan::NoRoute { .. } | RoutePlan::InvalidEndpoint { .. }) => {
                return Ok((None, false));
            }
            _ => return Ok((None, true)),
        };
        query.routes.clear();
        _pending_storage = funding;
        query.navigation.push(pending);
    }
    let (mut answers, _funding) = spatial
        .compute(
            trip.structures.as_ref(),
            &query,
            &query.routing,
            budget,
            NavigationBuild::OnDemand,
            cancel,
        )?
        .into_parts();
    let Some(answer) = answers.navigation.pop() else {
        return Ok((None, true));
    };
    match answer.result {
        NavigationResult::Reached { path, travel, .. } => Ok((
            Some(trip.option(path, Some(travel), answer.candidate, avoid, budget)?),
            answer.comparison_incomplete,
        )),
        NavigationResult::NoRoute { .. } if !answer.comparison_incomplete => {
            if let Some(path) = answer.exit.filter(|p| avoid && !p.is_empty()) {
                let end = path.last().cloned();
                let mut option = trip.option(path, None, None, true, budget)?;
                option.exit_target = end;
                Ok((Some(option), false))
            } else {
                Ok((None, false))
            }
        }
        NavigationResult::InvalidEndpoint { .. } => Ok((None, false)),
        _ => Ok((None, true)),
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Select {
    choice: String,
}

pub(super) async fn select(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let Ok(_slot) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let audience = match scope(&state.authority, &parts.headers, None).await {
        Ok(a) => Arc::new(a),
        Err(e) => return access_failure(e),
    };
    let budget = state.game.host.budget();
    let (target, _cost): (Select, _) = match json(&parts.headers, body, budget).await {
        Ok(v) => v,
        Err(e) => return e,
    };
    match state
        .commands
        .select_trip(audience.clone(), &target.choice)
        .await
    {
        Ok(true) => json_response(StatusCode::OK, Bytes::from_static(br#"{"ok":true}"#)),
        Ok(false) | Err(WorldError::ProjectionChanged) => changed(),
        Err(e) => failed(e),
    }
}
