//! Speech is optional downstream work. Never wait for audio during a game
//! turn. A missed admission leaves device speech available.
use super::*;
use crate::{
    authority::{RequestScope, now_ms},
    player_events::PublicEvent,
    store::voices::{VoiceBudget, VoiceConsent, VoicePurchase, VoiceReceipt},
};
use axum::{http::HeaderValue, routing::get};
use openlegend_simulation::{
    encoding::js_trim,
    reception::{EventScalar, Intelligibility, SpeechSegment},
    runtime::RuntimePreparedProducts,
};
use serde_json::json;
use std::{
    collections::{BTreeMap, HashMap},
    sync::{
        Mutex, OnceLock, Weak,
        atomic::{AtomicBool, Ordering},
    },
};
use tokio::{sync::OwnedSemaphorePermit, time::Instant};
use tokio_util::task::AbortOnDropHandle;

mod audition;
mod config;
mod delivery;
mod eleven;
mod permissions;
use config::{Config, Plan, Purpose};
use delivery::{Access, Take, Unavailable};

const REGISTER: Duration = Duration::from_secs(10);
const PROGRESS: Duration = Duration::from_secs(2);
const RETENTION: Duration = Duration::from_secs(600);
fn nonce() -> String {
    uuid::Uuid::new_v4().to_string()
}
fn local() -> Response {
    StatusCode::NO_CONTENT.into_response()
}
fn denied() -> Response {
    StatusCode::FORBIDDEN.into_response()
}

pub(super) fn router() -> Router<PlayerRoutes> {
    Router::new()
        .route(
            "/api/profile/voice-permissions",
            get(permissions::get).post(permissions::set),
        )
        .route("/api/voice/play", post(play))
        .route("/api/voice/audition", get(audition::catalogue))
        .route("/api/voice/audition/{action}", post(audition::handle))
        .layer(axum::middleware::map_response(
            |mut response: Response| async move {
                response.headers_mut().insert(
                    header::CACHE_CONTROL,
                    HeaderValue::from_static("private, no-store"),
                );
                response
            },
        ))
}

pub(crate) struct Host {
    config: OnceLock<Config>,
    book: Mutex<Book>,
    planning: Arc<Semaphore>,
    pcm: Arc<Semaphore>,
    deliveries: Arc<Semaphore>,
    parts: Arc<Semaphore>,
    replies: Mutex<indexmap::IndexMap<String, (String, String)>>,
    preferences: tokio::sync::Mutex<()>,
}
impl Default for Host {
    fn default() -> Self {
        Self {
            config: OnceLock::new(),
            book: Mutex::default(),
            planning: Arc::new(Semaphore::new(8 << 20)),
            pcm: Arc::new(Semaphore::new(64 << 20)),
            deliveries: Arc::new(Semaphore::new(32)),
            parts: Arc::new(Semaphore::new(256)),
            replies: Mutex::default(),
            preferences: tokio::sync::Mutex::new(()),
        }
    }
}

#[derive(Default)]
struct Book {
    grants: HashMap<String, permissions::Grants>,
    streams: HashMap<String, Weak<Listener>>,
    events: HashMap<String, Arc<Origin>>,
    claims: BTreeMap<(String, String), Claim>,
    // A dead weak pointer is a spent marker, never a fresh admission.
    parts: HashMap<(String, [u8; 32], usize), (Weak<Take>, OwnedSemaphorePermit)>,
    ready: Vec<(Arc<Origin>, Plan, Arc<Take>)>,
    previews: HashMap<String, Arc<audition::Preview>>,
}

impl Book {
    fn claims_for(&mut self, id: &str) -> impl Iterator<Item = &mut Claim> {
        self.claims
            .range_mut((id.to_owned(), String::new())..)
            .take_while(move |((stream, _), _)| stream == id)
            .map(|(_, claim)| claim)
    }
}

struct Listener {
    id: String,
    scope: Arc<AuthorizedScope>,
    opened: Instant,
    outputs: Arc<Semaphore>,
}
pub(crate) struct Connection {
    // An abandoned stream cannot leave a preferences read queued.
    _grants: Option<AbortOnDropHandle<()>>,
    host: Arc<Host>,
    listener: Arc<Listener>,
}
impl Connection {
    pub(crate) fn nonce(&self) -> HeaderValue {
        HeaderValue::from_str(&self.listener.id).expect("UUID")
    }
    pub(crate) fn reset(&self) {
        let mut book = self.host.book.lock().unwrap();
        // A request can race the reset on another connection. Drop the
        // words immediately but refuse stale claims for the start window.
        // An absent claim would tell the client to speak the line locally.
        let until = Instant::now() + REGISTER;
        for claim in book.claims_for(&self.listener.id) {
            claim.reading = None;
            claim.next = None;
            claim.deadline = claim.deadline.min(until);
        }
    }
    pub(crate) fn published<'a>(&self, events: impl Iterator<Item = &'a PublicEvent>) {
        // A fresh line is offered only once. Skip ordinary view updates
        // before synchronizing with the listener's playback and settings.
        let mut readings = events
            .filter_map(|event| event.reading().map(|reading| (event, reading)))
            .peekable();
        if readings.peek().is_none() {
            return;
        }
        let Ok(mut book) = self.host.book.lock() else {
            return;
        };
        let Some(listener_revision) = book
            .grants
            .get(&self.listener.scope.scope.account_id)
            .and_then(|g| g.listen)
        else {
            return;
        };
        let Some(config) = self.host.config.get() else {
            return;
        };
        let Book {
            events: origins,
            claims,
            ..
        } = &mut *book;
        let now = Instant::now();
        for (event, (speech, role)) in readings {
            let Some(origin) = origins.get(event.id()) else {
                continue;
            };
            // A scheduled step can belong to the player's own body.
            // Never give self speech the automatic NPC permission.
            if origin.source.purpose != Purpose::Player
                && speech.perception != openlegend_simulation::reception::SpeechPerception::Heard
            {
                continue;
            }
            if now >= origin.at + REGISTER
                || self.listener.opened > origin.at
                || claims.len() >= 1024
            {
                continue;
            }
            let Some(binding) = config.live_binding(role) else {
                continue;
            };
            let std::collections::btree_map::Entry::Vacant(slot) =
                claims.entry((self.listener.id.clone(), event.id().into()))
            else {
                continue;
            };
            let size = speech
                .segments
                .iter()
                .try_fold(512 + event.id().len(), |sum, run| {
                    let bytes = match run {
                        SpeechSegment::Heard { text } => text.units_len().checked_mul(3)?,
                        _ => 0,
                    };
                    sum.checked_add(64)?.checked_add(bytes)
                });
            let Some(bytes) = size.and_then(|n| self.host.fund(n)) else {
                continue;
            };
            let mut words = Vec::new();
            let mut valid = true;
            for (segment, run) in speech.segments.iter().enumerate() {
                if let SpeechSegment::Heard { text } = run {
                    if text.trim_is_empty() {
                        continue;
                    }
                    let Some(s) = text.as_unicode() else {
                        valid = false;
                        break;
                    };
                    words.push((segment, s.to_owned()));
                }
            }
            if !valid || words.is_empty() {
                continue;
            }
            // A mask can remove the very phrase a cue describes. Only the
            // complete acquired words can use this whole-line performance.
            let use_script = role != 0
                && speech.intelligibility == Intelligibility::Clear
                && speech.segments.len() == 1
                && origin
                    .script
                    .as_ref()
                    .is_some_and(|p| p.words == words[0].1);
            let reading = Arc::new(Reading {
                origin: origin.clone(),
                use_script,
                foreground: event.foreground_speech(),
                binding,
                direction: speech.delivery.map_or("normal", |d| d.id()),
                segments: speech.segments.len(),
                words,
                performance: OnceLock::new(),
                listener_revision,
                _bytes: bytes,
            });
            // Device playback cannot renew a server claim. While a solo
            // reply waits behind its question, Unreal owns start freshness.
            // No audio is purchased until that listener actually asks.
            let wait =
                if origin.source.purpose == Purpose::Reply && config.automatic_owner().is_some() {
                    RETENTION
                } else {
                    REGISTER
                };
            slot.insert(Claim {
                reading: Some(reading),
                queued: Instant::now(),
                next: Some(0),
                deadline: now + wait,
            });
        }
    }
}

impl Drop for Connection {
    fn drop(&mut self) {
        let mut book = self.host.book.lock().unwrap();
        book.streams.remove(&self.listener.id);
        book.claims.retain(|(id, _), _| id != &self.listener.id);
    }
}

pub(super) fn connect(state: &PlayerRoutes, scope: Arc<AuthorizedScope>) -> Option<Connection> {
    let host = state.saves.voices.clone();
    if !host.config.get()?.live(&scope.scope.account_id) {
        return None;
    }
    let listener = Arc::new(Listener {
        id: nonce(),
        scope: scope.clone(),
        opened: Instant::now(),
        outputs: Arc::new(Semaphore::new(3)),
    });
    let known = {
        let mut book = host.book.lock().ok()?;
        book.streams
            .insert(listener.id.clone(), Arc::downgrade(&listener));
        book.grants.contains_key(&scope.scope.account_id)
    };
    let grants = (!known).then(|| {
        let routes = state.clone();
        AbortOnDropHandle::new(tokio::spawn(async move {
            permissions::preload(&routes, &scope).await;
        }))
    });
    Some(Connection {
        _grants: grants,
        host,
        listener,
    })
}

/// Transient model output for a matching, authorized full reading only.
pub(crate) struct Performance {
    utterance: String,
    words: String,
    script: String,
    _bytes: OwnedSemaphorePermit,
}

pub(crate) enum Speaker<'a> {
    Player(&'a RequestScope),
    Activity,
    Npc {
        question: Option<&'a str>,
        performances: &'a [Arc<Performance>],
    },
}

pub(crate) struct Source {
    lines: Vec<(String, Option<Arc<Performance>>)>,
    rights: Arc<Rights>,
}
struct Rights {
    epoch: u64,
    author: Option<(String, u64)>,
    purpose: Purpose,
    _bytes: OwnedSemaphorePermit,
}
struct Origin {
    at: Instant,
    index: usize,
    source: Arc<Rights>,
    script: Option<Arc<Performance>>,
}
struct Reading {
    origin: Arc<Origin>,
    use_script: bool,
    foreground: bool,
    segments: usize,
    words: Vec<(usize, String)>,
    performance: OnceLock<[u8; 32]>,
    binding: usize,
    direction: &'static str,
    listener_revision: u64,
    _bytes: OwnedSemaphorePermit,
}
impl Reading {
    // Hash the permitted runs once on first demand, outside publication.
    // Count all segments to distinguish missing words before, between or
    // after a run. Use the immutable approved binding, not a role alias.
    fn performance(&self) -> [u8; 32] {
        use sha2::{Digest, Sha256};
        *self.performance.get_or_init(|| {
            let mut hash = Sha256::new();
            hash.update(self.binding.to_be_bytes());
            // One immutable script per occurrence. Separate an identical
            // neutral reading from an eligible tagged performance.
            hash.update([u8::from(self.use_script)]);
            hash.update(self.direction.len().to_be_bytes());
            hash.update(self.direction);
            hash.update(self.segments.to_be_bytes());
            for (segment, word) in &self.words {
                hash.update(segment.to_be_bytes());
                hash.update(word.len().to_be_bytes());
                hash.update(word);
            }
            hash.finalize().into()
        })
    }
}
struct Claim {
    queued: Instant,
    reading: Option<Arc<Reading>>,
    next: Option<usize>,
    deadline: Instant,
}

impl Claim {
    fn matches(&self, reading: &Arc<Reading>) -> bool {
        self.reading
            .as_ref()
            .is_some_and(|r| Arc::ptr_eq(r, reading))
    }
}

impl Host {
    fn fallback(&self, reason: &'static str) -> Response {
        if let Some(config) = self.config.get() {
            config.unavailable(reason);
        }
        local()
    }

    fn fund(&self, n: usize) -> Option<OwnedSemaphorePermit> {
        self.planning
            .clone()
            .try_acquire_many_owned(n.try_into().ok()?)
            .ok()
    }

    pub(crate) async fn configure(
        self: &Arc<Self>,
        allowance: Option<(u64, u64)>,
        authority: &Arc<Authority>,
        store: &crate::store::Store,
    ) {
        let single_player = authority.single_player();
        let Some(config) = allowance.and_then(|funds| Config::load(funds, single_player)) else {
            return;
        };
        // Resolve the owner's choice once at startup, before any live
        // occurrence can race the first settings request on the stream.
        if let Some(account) = config.automatic_owner() {
            if !matches!(
                store.enable_local_npc_voices(account, &config.terms).await,
                Ok(true)
            ) {
                return;
            }
            let Ok(saved) = store.voice_consent(account, &config.terms).await else {
                return;
            };
            self.book
                .lock()
                .unwrap()
                .grants
                .entry(account.to_owned())
                .or_default()
                .install(saved);
        }
        let authority = Arc::downgrade(authority);
        if self.config.set(config).is_err() {
            return;
        }
        let weak = Arc::downgrade(self);
        tokio::spawn(async move {
            while let Some(host) = weak.upgrade() {
                let config = host.config.get().unwrap();
                if !config.unchanged().await {
                    config.active.store(false, Ordering::Release);
                    *host.book.lock().unwrap() = Book::default();
                    break;
                }
                let Some(current) = authority.upgrade() else {
                    break;
                };
                host.expire(&current);
                drop(current);
                drop(host);
                tokio::time::sleep(Duration::from_secs(1)).await;
            }
        });
    }

    fn expire(&self, authority: &Authority) {
        // Quotes retain approved takes without a connected reader. Recheck
        // session and Create access outside the book to preserve lock order.
        let previews = self
            .book
            .lock()
            .unwrap()
            .previews
            .values()
            .map(|p| p.access.clone())
            .collect::<Vec<_>>();
        for access in previews {
            if let Access::Preview { scope, quote } = &*access
                && authority
                    .current(scope, Capability::Create, false, |_, _| ())
                    .is_err()
            {
                self.book.lock().unwrap().previews.remove(quote);
            }
        }
        let mut book = self.book.lock().unwrap();
        let now = Instant::now();
        book.previews.retain(|_, p| p.until > now);
        book.claims.retain(|_, claim| claim.deadline > now);
        let Book { events, parts, .. } = &mut *book;
        // A single action can emit several lines sharing the same rights.
        // Retain only the individual occurrences with outstanding readings.
        events.retain(|_, o| {
            now < o.at + RETENTION && (now < o.at + REGISTER || Arc::strong_count(o) > 1)
        });
        parts.retain(|(id, ..), _| events.contains_key(id));
    }

    /// Reserve optional planning bytes before retaining both forms. The
    /// last live reader (or a discarded proposal) releases the reservation.
    pub(crate) fn performance(
        &self,
        job: &str,
        local: &str,
        script: &str,
        words: &str,
    ) -> Option<Arc<Performance>> {
        let words = js_trim(words);
        let config = self.config.get()?;
        if words.is_empty() || !config.valid() || self.book.try_lock().ok()?.streams.is_empty() {
            return None;
        }
        // Open-ended emotions are not a second text channel. If a model
        // includes prose or markup, keep the plain reading online instead.
        if config.automatic_owner().is_some() {
            let mut remaining = 48;
            for tagged in script.split('[').skip(1) {
                let (cue, _) = tagged.split_once(']')?;
                if !cue
                    .chars()
                    .all(|c| c.is_alphabetic() || matches!(c, ' ' | '-' | '\''))
                {
                    return None;
                }
                remaining = usize::checked_sub(remaining, cue.chars().count())?;
            }
        }
        let bytes = self.fund(256 + job.len() + local.len() + script.len() + words.len())?;
        Some(Arc::new(Performance {
            utterance: format!("{job}:{local}"),
            words: words.to_owned(),
            script: js_trim(script).to_owned(),
            _bytes: bytes,
        }))
    }

    pub(crate) fn source(
        &self,
        product: &RuntimePreparedProducts<'_>,
        speaker: Speaker<'_>,
        epoch: u64,
    ) -> Option<Source> {
        let config = self.config.get()?;
        if !config.valid() || !product.outcome().ok {
            return None;
        }
        // Most advances have no speech. Do not touch listener state on
        // those turns or admit activity text for a shared host.
        let speech = product.events().filter(|event| {
            event.actor_id.is_some()
                && event
                    .data
                    .as_ref()
                    .is_some_and(|data| data.contains_key("utteranceId"))
        });
        if matches!(speaker, Speaker::Activity)
            && (config.automatic_owner().is_none() || speech.clone().next().is_none())
        {
            return None;
        }
        let book = self.book.try_lock().ok()?;
        if book.streams.is_empty() || book.events.len() >= 256 {
            return None;
        }
        let (author, purpose, performances) = match speaker {
            Speaker::Activity => (None, Purpose::Independent, &[][..]),
            Speaker::Player(scope) => {
                let revision = book.grants.get(&scope.account_id)?.send?;
                (
                    Some((scope.account_id.clone(), revision)),
                    Purpose::Player,
                    &[][..],
                )
            }
            Speaker::Npc {
                question: Some(id),
                performances,
            } => {
                // A solo owner opts into the NPC's answer independently of
                // voicing the question. A slow reply can outlive the turn.
                let author = if config.automatic_owner().is_some() {
                    None
                } else {
                    let prior = book.events.get(id)?;
                    if prior.source.epoch != epoch {
                        return None;
                    }
                    prior.source.author.clone()
                };
                (author, Purpose::Reply, performances)
            }
            Speaker::Npc {
                question: None,
                performances,
            } => (None, Purpose::Independent, performances),
        };

        let mut size = 512;
        let mut count = 0;
        for event in speech.clone() {
            count += 1;
            if book.events.len() + count > 256 {
                return None;
            }
            size += 128 + 2 * event.id.len();
        }
        if count == 0 {
            return None;
        }
        let bytes = self.fund(size)?;
        Some(Source {
            lines: speech
                .map(|event| {
                    let script = event.data.as_ref().and_then(|data| {
                        let EventScalar::Text(id) = data.get("utteranceId")? else {
                            return None;
                        };
                        performances.iter().find(|p| id == &p.utterance).cloned()
                    });
                    (event.id.clone(), script)
                })
                .collect(),
            rights: Arc::new(Rights {
                author,
                purpose,
                epoch,
                _bytes: bytes,
            }),
        })
    }
    /// A job's causal link is private to its submitting scope. The view
    /// additionally requires both readings in the same authorized window.
    pub(crate) fn predecessor(&self, id: &str, scope: &RequestScope) -> Option<String> {
        let replies = self.replies.try_lock().ok()?;
        let (actor, question) = replies.get(id)?;
        (actor == &scope.actor_id).then(|| question.clone())
    }

    pub(crate) fn answer(&self, id: String, actor: String, question: String) {
        let Ok(mut replies) = self.replies.try_lock() else {
            return;
        };
        if replies.len() >= 256 {
            replies.shift_remove_index(0);
        }
        replies.insert(id, (actor, question));
    }

    pub(crate) fn committed(&self, source: &Source) {
        let Ok(mut book) = self.book.try_lock() else {
            return;
        };
        let at = Instant::now();
        for (index, (id, script)) in source.lines.iter().enumerate() {
            if book.events.len() >= 256 {
                break;
            }
            book.events.entry(id.clone()).or_insert_with(|| {
                Arc::new(Origin {
                    at,
                    index,
                    source: source.rights.clone(),
                    script: script.clone(),
                })
            });
        }
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct RequestPart {
    stream: String,
    event_id: String,
    revision: u64,
    part: usize,
}

async fn play(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let Ok(_slot) = state.capacity.try_acquire() else {
        return local();
    };
    let (headers, body) = request.into_parts();
    let (input, _custody) =
        match json::<RequestPart>(&headers.headers, body, state.game.host.budget()).await {
            Ok(value) => value,
            Err(error) => return error,
        };
    let Ok(scope) = scope(&state.authority, &headers.headers, None).await else {
        return denied();
    };
    let host = &state.saves.voices;
    let key = (input.stream, input.event_id);
    // Only a live, controlling connection can vouch for the local words.
    // An absent online offer on that connection still permits device speech.
    let claim = state
        .authority
        .current(&scope, Capability::Play, true, |current, _| {
            if !host
                .config
                .get()
                .is_some_and(|c| c.live(&current.account_id))
            {
                return Ok(None);
            }
            let mut book = host.book.lock().map_err(|_| ())?;
            let listener = book.streams.get(&key.0).and_then(Weak::upgrade).ok_or(())?;
            if listener.scope.scope != *current {
                return Err(());
            }
            let Some(claim) = book.claims.get_mut(&key) else {
                return Ok(None);
            };
            let reading = claim.reading.as_ref().ok_or(())?;
            if reading.origin.source.epoch != state.game.world.speech_epoch() {
                return Err(());
            }
            if input.revision != 0
                || claim.next != Some(input.part)
                || Instant::now() >= claim.deadline
            {
                return Ok(None);
            }
            claim.next = None;
            Ok(Some((listener, reading.clone())))
        });
    let (listener, reading) = match claim {
        Ok(Ok(Some(pair))) => pair,
        Ok(Ok(None)) => return host.fallback("no current offer for this stream and part"),
        _ => return denied(),
    };
    let access = Arc::new(Access::Live {
        listener,
        key: key.clone(),
        reading: reading.clone(),
        part: input.part,
    });
    let Some(slots) = access.slots(host) else {
        return host.fallback("playback slots occupied");
    };
    let part_key = (key.1.clone(), reading.performance(), input.part);
    let admitted = access.with(&state, |book| {
        if let Some((prior, _)) = book.parts.get(&part_key) {
            let take = prior.upgrade()?;
            take.attach(&access, book)?;
            book.claims.get_mut(&key)?.deadline = Instant::now() + RETENTION;
            return Some((take, false));
        }
        let part = host.parts.clone().try_acquire_owned().ok()?;
        let take = Take::new(&access);
        book.claims.get_mut(&key)?.deadline = Instant::now() + RETENTION;
        book.parts
            .insert(part_key.clone(), (Arc::downgrade(&take), part));
        Some((take, true))
    });
    let (take, owner) = match admitted {
        Ok(Some(pair)) => pair,
        Err(Unavailable::Revoked) => return denied(),
        _ => return host.fallback("take unavailable or expired"),
    };
    // The reader releases its claim on every early return. Only the first
    // listener prepares a purchase, outside the disclosure and book locks.
    let response = delivery::response(state.clone(), take.clone(), access, slots);
    if owner {
        let Some(plan) = reading.words.get(input.part).and_then(|(_, words)| {
            host.config.get()?.live_plan(
                host,
                reading.binding,
                reading.origin.source.purpose,
                words,
                reading.direction,
                reading
                    .origin
                    .script
                    .as_deref()
                    .filter(|_| reading.use_script),
            )
        }) else {
            // No purchase was possible. Release the slot and notify anyone
            // who joined during preparation without leaving a spent marker.
            host.book.lock().unwrap().parts.remove(&part_key);
            take.finish(false);
            return host.fallback("no eligible rendering");
        };
        let first = {
            let mut book = host.book.lock().unwrap();
            let first = book.ready.is_empty();
            book.ready.push((reading.origin.clone(), plan, take));
            first
        };
        if first {
            tokio::spawn(delivery::admit(state.clone()));
        }
    }
    response
}
