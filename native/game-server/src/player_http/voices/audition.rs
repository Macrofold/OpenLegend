//! Quotes contain no audio authority outside this authenticated creator
//! session. A single move of the plans consumes the entire purchase.
use super::*;
use axum::extract::Path;
use tokio::sync::oneshot;

pub(super) struct Preview {
    pub scope: Arc<AuthorizedScope>,
    pub until: Instant,
    pub outputs: Arc<Semaphore>,
    plans: Mutex<Option<Vec<Plan>>>,
    takes: Vec<(String, Arc<Take>)>,
    pub(super) access: Arc<Access>,
    _parts: OwnedSemaphorePermit,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Selection {
    model: String,
    lines: Vec<Line>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Line {
    voice: String,
    language: String,
    text: String,
    direction: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RequestTake {
    quote: String,
    part: Option<usize>,
    approved: Option<bool>,
    notes: Option<String>,
}

fn current(state: &PlayerRoutes, scope: &AuthorizedScope) -> bool {
    state
        .authority
        .current(scope, Capability::Create, false, |_, _| ())
        .is_ok()
}

pub(super) async fn catalogue(State(state): State<PlayerRoutes>, headers: HeaderMap) -> Response {
    let Ok(_slot) = state.capacity.try_acquire() else {
        return busy();
    };
    let Ok(scope) = read_scope(&state.authority, &headers).await else {
        return denied();
    };
    let catalogue = state
        .saves
        .voices
        .config
        .get()
        .filter(|c| c.creator(&scope.scope.account_id))
        .map(Config::catalogue)
        .unwrap_or_else(|| {
            json!({"voices":[],
           "notice":"Rehearse on this device. Online auditions are unavailable."})
        });
    if !current(&state, &scope) {
        return denied();
    }
    axum::Json(catalogue).into_response()
}

async fn quote(
    state: &PlayerRoutes,
    scope: Arc<AuthorizedScope>,
    config: &Config,
    selection: Selection,
) -> Option<Response> {
    let host = &state.saves.voices;
    if selection.lines.is_empty() || selection.lines.len() > 16 {
        return None;
    }
    let parts = host
        .parts
        .clone()
        .try_acquire_many_owned(selection.lines.len() as u32)
        .ok()?;
    let mut plans = Vec::new();
    let mut maximum = 0u64;
    let mut units = 0u64;
    for line in selection.lines {
        let plan = config.audition(
            host,
            &selection.model,
            &line.voice,
            &line.language,
            &line.text,
            &line.direction,
        )?;
        units = units.checked_add(plan.purchase.units)?;
        maximum = maximum.checked_add(plan.purchase.maximum)?;
        plans.push(plan);
    }
    let (remaining, available) = state
        .game
        .store
        .remaining_voice_budget(&config.budget, plans.len() as u32)
        .await
        .ok()?;
    if maximum > remaining || units > available || !config.creator(&scope.scope.account_id) {
        return None;
    }
    let id = nonce();
    let access = Arc::new(Access::Preview {
        scope: scope.clone(),
        quote: id.clone(),
    });
    let takes = plans
        .iter()
        .map(|plan| (plan.purchase.id.clone(), Take::new(&access)))
        .collect();
    let preview = Arc::new(Preview {
        scope: scope.clone(),
        access,
        plans: Mutex::new(Some(plans)),
        takes,
        outputs: Arc::new(Semaphore::new(3)),
        until: Instant::now() + RETENTION,
        _parts: parts,
    });
    state
        .authority
        .current(&scope, Capability::Create, false, |fields, _| {
            let mut book = host.book.lock().unwrap();
            book.previews
                .retain(|_, prior| prior.scope.scope != *fields);
            book.previews.insert(id.clone(), preview);
            axum::Json(json!({
                "quote": id, "maximumMicroUsd": maximum, "remainingMicroUsd": remaining, "units": units
            })).into_response()
        })
        .ok()
}

struct Cancel<'a> {
    host: &'a Host,
    quote: &'a str,
    done: bool,
}
impl Drop for Cancel<'_> {
    fn drop(&mut self) {
        if !self.done {
            self.host.book.lock().unwrap().previews.remove(self.quote);
        }
    }
}

pub(super) async fn handle(
    State(state): State<PlayerRoutes>,
    Path(action): Path<String>,
    request: Request,
) -> Response {
    let Ok(_slot) = state.capacity.clone().try_acquire_owned() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let Ok(scope) = scope(&state.authority, &parts.headers, None).await else {
        return denied();
    };
    if !current(&state, &scope) {
        return denied();
    }
    let host = &state.saves.voices;
    let Some(config) = host
        .config
        .get()
        .filter(|c| c.creator(&scope.scope.account_id))
    else {
        return local();
    };
    if action == "quote" {
        let (input, _custody) =
            match json::<Selection>(&parts.headers, body, state.game.host.budget()).await {
                Ok(v) => v,
                Err(error) => return error,
            };
        return quote(&state, Arc::new(scope), config, input)
            .await
            .unwrap_or_else(local);
    }
    let (input, _custody) =
        match json::<RequestTake>(&parts.headers, body, state.game.host.budget()).await {
            Ok(v) => v,
            Err(error) => return error,
        };
    let preview = host
        .book
        .lock()
        .unwrap()
        .previews
        .get(&input.quote)
        .cloned();
    let Some(preview) =
        preview.filter(|p| p.scope.scope == scope.scope && p.until > Instant::now())
    else {
        return local();
    };
    let mut cancel = Cancel {
        host,
        quote: &input.quote,
        done: action != "close",
    };
    let ok = || axum::Json(json!({"ok":true})).into_response();
    match action.as_str() {
        "purchase" => {
            let Some(plans) = preview.plans.lock().unwrap().take() else {
                return local();
            };
            cancel.done = false;
            let Ok(socket) = config.sockets.clone().try_acquire_owned() else {
                return local();
            };
            let (tx, rx) = oneshot::channel();
            let jobs = plans
                .into_iter()
                .zip(preview.takes.iter().map(|(_, t)| t.clone()))
                .collect();
            tokio::spawn(delivery::generate(state.clone(), jobs, socket, Some(tx)));
            drop(_slot);
            if rx.await == Ok(true) && preview.access.with(&state, |_| ()).is_ok() {
                cancel.done = true;
                ok()
            } else {
                local()
            }
        }
        "play" | "review" => {
            let Some((id, take)) = input.part.and_then(|n| preview.takes.get(n)) else {
                return local();
            };
            if !take.ready() {
                return local();
            }
            if action == "play" {
                let Some(slots) = preview.access.slots(host) else {
                    return local();
                };
                return delivery::response(
                    state.clone(),
                    take.clone(),
                    preview.access.clone(),
                    slots,
                );
            }
            let (Some(approved), Some(notes)) = (input.approved, input.notes) else {
                return local();
            };
            // Closing the tab must not drop a pending database COMMIT.
            // Keep the HTTP slot and input charged until the writer settles.
            let state = state.clone();
            let access = preview.access.clone();
            let id = id.clone();
            let result = tokio::spawn(async move {
                let _held = (_slot, _custody);
                let game = state.game.clone();
                game.store
                    .record_voice_review(scope.scope, id, approved, notes, move || {
                        access.with(&state, |_| ()).is_ok()
                    })
                    .await
            })
            .await;
            if matches!(result, Ok(Ok(true))) {
                ok()
            } else {
                local()
            }
        }
        _ => local(),
    }
}
