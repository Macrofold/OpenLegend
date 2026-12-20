use super::*;
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Choice {
    revision: String,
    send: bool,
    listen: bool,
}

// The form has one optimistic write revision. Each independent permission
// keeps the revision at which it became active for this host. Media never
// survives a restart, so these two stamps need no additional saved state.
#[derive(Default)]
pub(super) struct Grants {
    revision: u64,
    pub send: Option<u64>,
    pub listen: Option<u64>,
}

impl Grants {
    fn withdraw(&mut self, choice: &Choice) {
        if !choice.send {
            self.send = None;
        }
        if !choice.listen {
            self.listen = None;
        }
    }

    pub(super) fn install(&mut self, saved: VoiceConsent) {
        self.revision = saved.revision;
        self.send = saved.send.then(|| self.send.unwrap_or(saved.revision));
        self.listen = saved.listen.then(|| self.listen.unwrap_or(saved.revision));
    }
}

fn terms(host: &Host) -> &str {
    host.config.get().map_or("offline", |config| &config.terms)
}

fn reply(host: &Host, account: &str, saved: VoiceConsent) -> Response {
    let config = host.config.get().filter(|c| c.live(account));
    let notice = config.map_or(
        "Online voices are unavailable. Your device can still read speech aloud.",
        Config::notice,
    );
    axum::Json(json!({
        "available":config.is_some(),"notice":notice,
        "revision":format!("{}-{}",terms(host),saved.revision),
        "send":saved.send,"listen":saved.listen,
    }))
    .into_response()
}

pub(super) async fn preload(state: &PlayerRoutes, scope: &AuthorizedScope) {
    let host = &state.saves.voices;
    let _edit = host.preferences.lock().await;
    // A concurrent stream, settings refresh or edit may have filled the cache.
    if !host
        .book
        .lock()
        .unwrap()
        .grants
        .contains_key(&scope.scope.account_id)
    {
        load(state, scope).await;
    }
}

/// Read the saved choices under the caller's preferences lock. An explicit
/// settings request always refreshes the cache, even on a known connection.
async fn load(state: &PlayerRoutes, scope: &AuthorizedScope) -> Option<VoiceConsent> {
    let host = &state.saves.voices;
    let account = &scope.scope.account_id;
    let consent = state
        .game
        .store
        .voice_consent(account, terms(host))
        .await
        .ok()?;
    if host.config.get().is_some_and(|c| c.live(account)) {
        host.book
            .lock()
            .ok()?
            .grants
            .entry(account.clone())
            .or_default()
            .install(consent);
    }
    Some(consent)
}

pub(super) async fn get(State(state): State<PlayerRoutes>, headers: HeaderMap) -> Response {
    let Ok(_slot) = state.capacity.try_acquire() else {
        return busy();
    };
    let Ok(scope) = read_scope(&state.authority, &headers).await else {
        return denied();
    };
    let _edit = state.saves.voices.preferences.lock().await;
    let Some(consent) = load(&state, &scope).await else {
        return busy();
    };
    drop(_edit);
    if read_scope(&state.authority, &headers)
        .await
        .is_ok_and(|s| s.scope == scope.scope)
    {
        reply(&state.saves.voices, &scope.scope.account_id, consent)
    } else {
        denied()
    }
}

pub(super) async fn set(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let Ok(_slot) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let (choice, _custody) =
        match json::<Choice>(&parts.headers, body, state.game.host.budget()).await {
            Ok(v) => v,
            Err(error) => return error,
        };
    let Ok(scope) = scope(&state.authority, &parts.headers, None).await else {
        return denied();
    };
    let account = &scope.scope.account_id;
    let host = &state.saves.voices;
    let terms = terms(host);
    let Some(revision) = choice
        .revision
        .strip_prefix(terms)
        .and_then(|s| s.strip_prefix('-'))
        .and_then(|s| s.parse().ok())
    else {
        return StatusCode::CONFLICT.into_response();
    };
    let _edit = host.preferences.lock().await;
    let eligible = host.config.get().is_some_and(|c| c.live(account));
    if !eligible && (choice.send || choice.listen) {
        // During an outage either permission can still be withdrawn without
        // forcing the other off. Never grant a new use without a live notice.
        let Ok(saved) = state.game.store.voice_consent(account, terms).await else {
            return busy();
        };
        if saved.revision != revision {
            return StatusCode::CONFLICT.into_response();
        }
        if (choice.send && !saved.send) || (choice.listen && !saved.listen) {
            return denied();
        }
    }
    // An obsolete form cannot interrupt current playback. Fence only the
    // withdrawn uses before crossing the writer. New grants wait for commit.
    if let Some(grants) = host.book.lock().unwrap().grants.get_mut(account) {
        if grants.revision != revision {
            return StatusCode::CONFLICT.into_response();
        }
        grants.withdraw(&choice);
    }
    let new = VoiceConsent {
        revision,
        send: choice.send,
        listen: choice.listen,
    };
    let saved = match state
        .game
        .store
        .set_voice_consent(&scope.scope, terms, new)
        .await
    {
        Ok(Some(saved)) => saved,
        Ok(None) => return StatusCode::CONFLICT.into_response(),
        Err(_) => return busy(),
    };
    if eligible {
        host.book
            .lock()
            .unwrap()
            .grants
            .entry(account.clone())
            .or_default()
            .install(saved);
    }
    if read_scope(&state.authority, &parts.headers)
        .await
        .is_ok_and(|s| s.scope == scope.scope)
    {
        reply(host, account, saved)
    } else {
        denied()
    }
}
