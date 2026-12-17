//! Player map references authorize exactly one remembered plot on one life.
//! Preview is a transient, private read. It creates neither speech nor memory.
use super::*;
use crate::{
    authority::RequestScope,
    player_command::{PlaceReference, SelectedKnownPlace},
    player_references::PlotClaim,
};
use openlegend_simulation::{
    geography::{Clarification, LocationOptions, PlotKey, PlotMention},
    runtime::{MapPlot, MapWindow, NativeWorldSession, RuntimeError},
    speech::SpokenDirections,
    text::JsText,
    worlds::base_observed::SpeechVolume,
};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Viewport {
    level: Option<String>,
    focus: Option<PlotKey>,
    bounds: [f64; 4],
    cursor: Option<String>,
}
#[derive(Serialize, Deserialize)]
struct PageCursor {
    scope: String,
    window: MapWindow,
    after: PlotKey,
    revision: String,
}
#[derive(Serialize)]
struct Area<'a> {
    #[serde(flatten)]
    plot: &'a MapPlot,
    reference: String,
}

/// Keep source corrections serialized with the complete private response.
/// A selected place came from an earlier database read and needs its own
/// evidence checked again at this accepted cut.
async fn disclose(
    state: &PlayerRoutes,
    audience: Arc<AuthorizedScope>,
    selected: Option<SelectedKnownPlace>,
    publish: impl FnOnce(
        &CurrentServer,
        &NativeWorldSession,
        &RequestScope,
        Option<&SelectedKnownPlace>,
    ) -> Result<Option<Bytes>, RuntimeError>
    + Send
    + 'static,
) -> Response {
    let authority = state.authority.clone();
    let game = state.game.clone();
    let result = state
        .game
        .world
        .capture(move |session| {
            authority
                .current(&audience, Capability::Play, false, |scope, _| {
                    let emit = || Ok(publish(&game, session, scope, selected.as_ref()));
                    match &selected {
                        Some(place) => {
                            game.world
                                .with_current_player_history(session, &place.evidence, |_| emit())
                        }
                        None => game.world.with_unedited_history(&scope.actor_id, emit),
                    }
                    .map_err(RuntimeError::application_refused)?
                    .unwrap_or(Ok(None))
                })
                .map_err(RuntimeError::application_refused)?
        })
        .await;
    match result {
        Ok(Some(bytes)) => json_response(StatusCode::OK, bytes),
        Ok(None) => known_places::changed(),
        Err(e) => failed(e),
    }
}

pub(super) async fn plots(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let Ok(_slot) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let audience = match scope(&state.authority, &parts.headers, None).await {
        Ok(a) => Arc::new(a),
        Err(e) => return access_failure(e),
    };
    let budget = state.game.host.budget();
    let (query, _cost): (Viewport, _) = match json(&parts.headers, body, budget).await {
        Ok(v) => v,
        Err(e) => return e,
    };
    let [x, z, right, far] = query.bounds;
    if !(x <= right && z <= far) {
        return request_error();
    }
    let window = MapWindow {
        level: query.level,
        focus: query.focus,
        bounds: query.bounds,
    };
    let Ok(owner) = audience.scope.key() else {
        return busy();
    };
    let issuer = state.references.clone();
    let cursor = match query.cursor {
        Some(value) => match issuer.open_map_cursor::<PageCursor>(&value) {
            Some(c)
                if c.scope == owner
                    && c.window.level == window.level
                    && c.window.focus == window.focus
                    && c.window.bounds == window.bounds =>
            {
                Some(c)
            }
            _ => return known_places::changed(),
        },
        None => None,
    };
    disclose(&state, audience, None, move |game, session, scope, _| {
        session.with_map_plots(
            &scope.account_id,
            &scope.actor_id,
            &window,
            cursor.as_ref().map(|c| &c.after),
            |plots, next, now, revision| {
                if cursor.as_ref().is_some_and(|v| v.revision != revision) {
                    return Ok(None);
                }
                let _funding = game.host.budget().reserve(4096 * plots.len() + 4096)?;
                let rows = plots
                    .iter()
                    .map(|plot| {
                        let reference = issuer
                            .seal_plot(&PlotClaim {
                                scope: owner.clone(),
                                key: plot.key.clone(),
                                stamp: plot.stamp.clone(),
                            })
                            .ok_or_else(|| RuntimeError::application_refused("plot reference"))?;
                        Ok(Area { plot, reference })
                    })
                    .collect::<Result<Vec<_>, RuntimeError>>()?;
                let cursor = next
                    .map(|after| {
                        issuer
                            .seal_map_cursor(&PageCursor {
                                scope: owner,
                                window: window.clone(),
                                after: after.clone(),
                                revision: revision.into(),
                            })
                            .ok_or_else(|| RuntimeError::application_refused("map cursor"))
                    })
                    .transpose()?;
                #[derive(Serialize)]
                struct Page<'a> {
                    ok: bool,
                    plots: Vec<Area<'a>>,
                    cursor: Option<String>,
                    now: f64,
                    revision: &'a str,
                }
                wire::encode(
                    &Page {
                        ok: true,
                        plots: rows,
                        cursor,
                        now,
                        revision,
                    },
                    b"",
                    b"",
                    game.host.budget(),
                )
                .map(Some)
                .map_err(RuntimeError::application_refused)
            },
        )
    })
    .await
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Draft {
    text: JsText,
    target_id: Option<String>,
    volume: SpeechVolume,
    reply: bool,
    known_place: Option<PlaceReference>,
    directions_span: Option<[usize; 2]>,
    #[serde(default)]
    map_choices: Vec<Clarification>,
}

pub(crate) struct SpeechDraft<'a> {
    pub(crate) text: &'a JsText,
    pub(crate) target: Option<&'a str>,
    pub(crate) volume: Option<SpeechVolume>,
    pub(crate) reply: bool,
    pub(crate) precise: Option<&'a SpokenDirections>,
    pub(crate) choices: &'a [Clarification],
}

impl SpeechDraft<'_> {
    fn read<T>(
        &self,
        session: &NativeWorldSession,
        scope: &RequestScope,
        issuer: &ReferenceIssuer,
        game: &CurrentServer,
        emit: impl FnOnce(&[PlotMention], &[LocationOptions], String) -> Result<T, RuntimeError>,
    ) -> Result<T, RuntimeError> {
        let text = self.text.trimmed();
        let prepared = game
            .language()
            .ok_or_else(|| RuntimeError::application_refused("speech language"))?
            .utterance(&text, game.host.budget())
            .map_err(RuntimeError::application_refused)?;
        session.with_map_preview(
            &scope.account_id,
            &scope.actor_id,
            &text,
            prepared.spans(),
            self.precise,
            self.choices,
            |mentions, options, stamp| {
                let proof = issuer
                    .map_proof(&(scope, self.target, self.volume, self.reply, stamp))
                    .ok_or_else(|| RuntimeError::application_refused("map proof"))?;
                emit(mentions, options, proof)
            },
        )
    }

    pub(crate) fn matches(
        &self,
        session: &NativeWorldSession,
        scope: &RequestScope,
        issuer: &ReferenceIssuer,
        game: &CurrentServer,
        proof: Option<&str>,
    ) -> Result<bool, RuntimeError> {
        self.read(session, scope, issuer, game, |_, _, actual| {
            Ok(Some(actual.as_str()) == proof)
        })
    }
}

pub(super) async fn preview(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let Ok(_slot) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let audience = match scope(&state.authority, &parts.headers, None).await {
        Ok(a) => Arc::new(a),
        Err(e) => return access_failure(e),
    };
    let (draft, _cost): (Draft, _) =
        match speech_json(&parts.headers, body, state.game.host.budget()).await {
            Ok(v) => v,
            Err(e) => return e,
        };
    let limit = if draft.reply { 1000 } else { 1500 };
    if !(1..=limit).contains(&draft.text.units_len()) || draft.text.trim_is_empty() {
        return request_error();
    }
    let selected = match (&draft.known_place, draft.directions_span) {
        (Some(r), Some([start, end]))
            if r.valid()
                && !draft.reply
                && start < end
                && end <= draft.text.trimmed().units_len() =>
        {
            match SelectedKnownPlace::read(&state.game, &state.authority, &audience, r, None).await
            {
                Ok(Some(p)) => Some(p),
                Ok(None) => return known_places::changed(),
                Err(e) => return failed(e),
            }
        }
        (None, None) => None,
        _ => return request_error(),
    };
    let issuer = state.references.clone();
    disclose(
        &state,
        audience,
        selected,
        move |game, session, scope, place| {
            let direction = if let (Some(p), Some([start, end])) = (place, draft.directions_span) {
                let Some(point) = p.destination().map_err(RuntimeError::application_refused)?
                else {
                    return Ok(None);
                };
                Some(SpokenDirections {
                    point: point.clone(),
                    observed_at: p.page.places[0].capsule.observed_at,
                    start,
                    end,
                })
            } else {
                None
            };
            SpeechDraft {
                text: &draft.text,
                target: draft.target_id.as_deref(),
                volume: Some(draft.volume),
                reply: draft.reply,
                precise: direction.as_ref(),
                choices: &draft.map_choices,
            }
            .read(session, scope, &issuer, game, |mentions, options, proof| {
                #[derive(Serialize)]
                struct Preview<'a> {
                    ok: bool,
                    mentions: &'a [PlotMention],
                    options: &'a [LocationOptions],
                    proof: String,
                }
                wire::encode(
                    &Preview {
                        ok: true,
                        mentions,
                        options,
                        proof,
                    },
                    b"",
                    b"",
                    game.host.budget(),
                )
                .map(Some)
                .map_err(RuntimeError::application_refused)
            })
        },
    )
    .await
}
