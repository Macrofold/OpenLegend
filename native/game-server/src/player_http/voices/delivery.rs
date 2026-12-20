//! One generation, independent paced readers. The final permission check and
//! the handoff both happen inside the same synchronous poll.
use super::*;
use tokio::sync::{oneshot, watch};

/// Wire markers shared by live and preview playback. Only service failure
/// permits a device reading. Loss of the underlying words stops both routes.
#[repr(u8)]
pub(super) enum Unavailable {
    Service = 3,
    Revoked = 4,
}
use Unavailable::{Revoked, Service};

pub(super) enum Access {
    Live {
        listener: Arc<Listener>,
        key: (String, String),
        reading: Arc<Reading>,
        part: usize,
    },
    Preview {
        scope: Arc<AuthorizedScope>,
        quote: String,
    },
}
type Slots = (OwnedSemaphorePermit, OwnedSemaphorePermit);

impl Access {
    // Also checked when joining a shared take. A reader can outlive its
    // stream or consent while the transport is draining.
    fn current_reading(&self, book: &Book) -> Result<(), Unavailable> {
        let Self::Live {
            listener,
            key,
            reading,
            ..
        } = self
        else {
            return Err(Revoked);
        };
        let claim = book.claims.get(key).ok_or(Revoked)?;
        if !claim.matches(reading) || !book.streams.contains_key(&listener.id) {
            return Err(Revoked);
        }
        let account = &listener.scope.scope.account_id;
        if claim.deadline <= Instant::now()
            || book.grants.get(account).and_then(|g| g.listen) != Some(reading.listener_revision)
            || reading
                .origin
                .source
                .author
                .as_ref()
                .is_some_and(|(id, revision)| {
                    book.grants.get(id).and_then(|g| g.send) != Some(*revision)
                })
        {
            return Err(Service);
        }
        Ok(())
    }

    pub fn slots(&self, host: &Host) -> Option<Slots> {
        let limit = match self {
            Self::Live { listener, .. } => listener.outputs.clone(),
            Self::Preview { quote, .. } => {
                host.book.lock().ok()?.previews.get(quote)?.outputs.clone()
            }
        };
        Some((
            host.deliveries.clone().try_acquire_owned().ok()?,
            limit.try_acquire_owned().ok()?,
        ))
    }

    pub fn with<T>(
        &self,
        state: &PlayerRoutes,
        f: impl FnOnce(&mut Book) -> T,
    ) -> Result<T, Unavailable> {
        let host = &state.saves.voices;
        let config = host.config.get().ok_or(Service)?;
        match self {
            Self::Live {
                listener, reading, ..
            } => {
                state
                    .authority
                    .current(&listener.scope, Capability::Play, true, |scope, _| {
                        let world = &state.game.world;
                        let epoch = reading.origin.source.epoch;
                        world
                            .disclose_speech(epoch, || {
                                let mut book = host.book.lock().map_err(|_| Revoked)?;
                                // Service withdrawal invalidates the performance only.
                                if !config.live(&scope.account_id) {
                                    return Err(Service);
                                }
                                self.current_reading(&book)?;
                                Ok(f(&mut book))
                            })
                            .unwrap_or_else(|| {
                                // Competing disclosure or memory maintenance
                                // blocks synthesis, not the published words.
                                Err(if epoch == world.speech_epoch() {
                                    Service
                                } else {
                                    Revoked
                                })
                            })
                    })
                    .unwrap_or(Err(Revoked))
            }
            Self::Preview { scope, quote } => state
                .authority
                .current(scope, Capability::Create, false, |fields, _| {
                    let mut book = host.book.lock().map_err(|_| Revoked)?;
                    if !config.creator(&fields.account_id)
                        || !book
                            .previews
                            .get(quote)
                            .is_some_and(|p| p.scope.scope == *fields && p.until > Instant::now())
                    {
                        return Err(Revoked);
                    }
                    Ok(f(&mut book))
                })
                .unwrap_or(Err(Revoked)),
        }
    }

    // A long line can outlast the original freshness window of the next
    // turn. Only actual sample delivery earns time, never a pending request.
    fn renew_next(&self, book: &mut Book, now: Instant) {
        let Self::Live { listener, .. } = self else {
            return;
        };
        let next = book
            .claims_for(&listener.id)
            .filter(|claim| claim.next == Some(0) && claim.deadline > now)
            .min_by_key(|claim| {
                (
                    !claim.reading.as_ref().is_some_and(|r| r.foreground),
                    claim.queued,
                )
            });
        if let Some(claim) = next {
            claim.deadline = claim.deadline.max(now + REGISTER);
        }
    }

    fn success(&self, book: &mut Book) {
        if let Self::Live {
            key, part, reading, ..
        } = self
            && let Some(claim) = book.claims.get_mut(key)
        {
            if *part + 1 < reading.words.len() {
                claim.next = Some(*part + 1);
            }
            claim.deadline = Instant::now() + PROGRESS;
        }
    }
}

#[derive(Default)]
struct Samples {
    blocks: Vec<Bytes>,
    bytes: usize,
    end: Option<bool>,
    memory: Option<OwnedSemaphorePermit>,
}
pub(super) struct Take {
    readers: Mutex<Vec<Weak<Access>>>,
    samples: Mutex<Samples>,
    changed: watch::Sender<()>,
    since: Instant,
}

impl Take {
    pub fn new(access: &Arc<Access>) -> Arc<Self> {
        Arc::new(Self {
            readers: Mutex::new(vec![Arc::downgrade(access)]),
            samples: Mutex::default(),
            changed: watch::channel(()).0,
            since: Instant::now(),
        })
    }
    /// The generator can outlive its last reader. A new reader may join a
    /// purchase in progress only while an earlier permitted use remains.
    pub fn attach(&self, access: &Arc<Access>, book: &Book) -> Option<()> {
        let mut readers = self.readers.lock().ok()?;
        readers.retain(|reader| {
            reader
                .upgrade()
                .is_some_and(|reader| reader.current_reading(book).is_ok())
        });
        if readers.is_empty() {
            return None;
        }
        readers.push(Arc::downgrade(access));
        Some(())
    }
    fn detach(&self, access: &Arc<Access>) {
        // An approved preview, unlike a live reading, owns its take for replay.
        if matches!(&**access, Access::Preview { .. }) {
            return;
        }
        let mut readers = self.readers.lock().unwrap();
        readers.retain(|r| r.as_ptr() != Arc::as_ptr(access) && r.strong_count() > 0);
        if readers.is_empty() {
            *self.samples.lock().unwrap() = Samples {
                end: Some(false),
                ..Samples::default()
            };
        }
    }
    /// Poll a vendor operation only with at least one current authorized use.
    pub fn permitted<T>(&self, state: &PlayerRoutes, action: impl FnOnce() -> T) -> Option<T> {
        let readers = self.readers.lock().ok()?.clone();
        let mut action = Some(action);
        for reader in readers.into_iter().filter_map(|weak| weak.upgrade()) {
            if let Ok(result) = reader.with(state, |_| action.take().unwrap()()) {
                return Some(result);
            }
        }
        None
    }
    pub fn append(&self, host: &Host, block: Vec<u8>) -> Option<()> {
        if block.is_empty() || !block.len().is_multiple_of(2) {
            return None;
        }
        let mut samples = self.samples.lock().ok()?;
        if samples.end.is_some() || samples.bytes + block.len() > 16 << 20 {
            return None;
        }
        let memory = host
            .pcm
            .clone()
            .try_acquire_many_owned((block.capacity() + 64).try_into().ok()?)
            .ok()?;
        match &mut samples.memory {
            Some(previous) => previous.merge(memory),
            None => samples.memory = Some(memory),
        }
        samples.bytes += block.len();
        samples.blocks.push(Bytes::from(block));
        self.changed.send_replace(());
        Some(())
    }
    pub(super) fn finish(&self, ok: bool) {
        self.samples.lock().unwrap().end = Some(ok);
        self.changed.send_replace(());
    }
    pub fn ready(&self) -> bool {
        self.samples.lock().unwrap().end == Some(true)
    }
}

// VO-L10 experiment. Take the readers already ready when this task starts,
// without a timer or a backlog waiting for service slots. Rank once per take.
// Reserve in priority order, then let the connections run independently.
pub(super) async fn admit(state: PlayerRoutes) {
    let host = &state.saves.voices;
    let config = host.config.get().unwrap();
    let mut ready = std::mem::take(&mut host.book.lock().unwrap().ready);
    if ready.len() > 1 {
        ready.sort_by_cached_key(|(origin, _, take)| {
            let mut foreground = false;
            let mut count = 0usize;
            for access in take
                .readers
                .lock()
                .unwrap()
                .iter()
                .filter_map(Weak::upgrade)
            {
                if let Access::Live { reading, .. } = &*access {
                    foreground |= reading.foreground;
                    count += 1;
                }
            }
            (
                !foreground,
                origin.at,
                origin.index,
                std::cmp::Reverse(count),
                take.since,
            )
        });
    }
    for (_, plan, take) in ready {
        let Ok(socket) = config.sockets.clone().try_acquire_owned() else {
            take.finish(false);
            config.unavailable("provider connections occupied");
            continue;
        };
        generate(state.clone(), vec![(plan, take)], socket, None).await;
    }
}

// Called only by detached admission tasks. Unsent lines release their
// reservations even when an earlier part of a purchased scene fails.
pub(super) async fn generate(
    state: PlayerRoutes,
    parts: Vec<(Plan, Arc<Take>)>,
    socket: OwnedSemaphorePermit,
    result: Option<oneshot::Sender<bool>>,
) {
    let first = &parts[0].1;
    let config = state.saves.voices.config.get().unwrap();
    let reserved = (parts[0].0.purchase.audition || Instant::now() < first.since + PROGRESS)
        && first.permitted(&state, || ()).is_some()
        && matches!(
            state
                .game
                .store
                .reserve_voices(
                    &config.budget,
                    parts.iter().map(|(p, _)| p.purchase.clone()).collect()
                )
                .await,
            Ok(true)
        );
    tokio::spawn(async move {
        let config = state.saves.voices.config.get().unwrap();
        let store = &state.game.store;
        let mut complete = reserved;
        for (plan, take) in parts {
            let id = &plan.purchase.id;
            let mut receipt = VoiceReceipt {
                dispatched: false,
                final_charge: None,
                final_units: None,
                provider_id: None,
                outcome: "cancelled",
            };
            let due = if plan.purchase.audition {
                Instant::now()
            } else {
                take.since
            };
            let ok = complete
                && take.permitted(&state, || ()).is_some()
                && matches!(store.voice_dispatch_intent(id).await, Ok(true))
                && Instant::now() < due + PROGRESS
                && eleven::synthesize(&state, &plan, &take, due, &mut receipt).await;
            take.finish(ok);
            if !ok && !plan.purchase.audition {
                config.unavailable(if reserved {
                    receipt.outcome
                } else {
                    "no live reservation"
                });
            }
            complete &= ok;
            if reserved && store.settle_voice(id, receipt).await.is_err() {
                // Never authorize further spending against uncertain state.
                config.active.store(false, Ordering::Release);
                complete = false;
            }
        }
        drop(socket);
        if let Some(result) = result {
            let _ = result.send(complete);
        }
    });
}

struct Reader {
    state: Arc<PlayerRoutes>,
    take: Arc<Take>,
    access: Arc<Access>,
    _slots: Slots,
    block: usize,
    offset: usize,
    through: Instant,
    drain: Option<Instant>,
    finished: bool,
    changed: watch::Receiver<()>,
    sent: usize,
    last: Instant,
}

fn frame(kind: u8, data: &[u8]) -> Bytes {
    let mut out = Vec::with_capacity(5 + data.len());
    out.push(kind);
    out.extend_from_slice(&(data.len() as u32).to_be_bytes());
    out.extend_from_slice(data);
    Bytes::from(out)
}

enum Step {
    Send(Bytes),
    Wait(Instant),
}
impl Drop for Reader {
    fn drop(&mut self) {
        if self.drain.is_none()
            && let Access::Live { key, reading, .. } = &*self.access
            && let Ok(mut book) = self.state.saves.voices.book.lock()
            && book
                .claims
                .get(key)
                .is_some_and(|claim| claim.matches(reading))
        {
            book.claims.remove(key);
        }
        self.take.detach(&self.access);
    }
}

impl Reader {
    fn poll(&mut self, book: &mut Book) -> Result<Step, Unavailable> {
        let now = Instant::now();
        if now >= self.take.since + RETENTION {
            return Err(Service);
        }
        let check = now + Duration::from_millis(100);
        if let Some(end) = self.drain {
            return Ok(Step::Wait(check.min(end)));
        }
        if now > self.last + PROGRESS {
            return Err(Service);
        }
        self.changed.borrow_and_update();
        let samples = self.take.samples.lock().map_err(|_| Service)?;
        if samples.end == Some(false) {
            return Err(Service);
        }
        if let Some(block) = samples.blocks.get(self.block) {
            let n = (block.len() - self.offset).min(8192);
            let duration = Duration::from_secs_f64(n as f64 / 48000.);
            let ready = self.through + duration - Duration::from_millis(500);
            if ready > now {
                return Ok(Step::Wait(ready.min(check)));
            }
            self.through = now.max(self.through) + duration;
            self.sent += n + 5;
            if self.sent + 10 > 20 << 20 {
                return Err(Service);
            }
            let bytes = frame(1, &block[self.offset..self.offset + n]);
            self.offset += n;
            if self.offset == block.len() {
                self.block += 1;
                self.offset = 0;
            }
            self.access.renew_next(book, now);
            self.last = now;
            Ok(Step::Send(bytes))
        } else if samples.end == Some(true) {
            self.drain = Some(now + PROGRESS);
            self.access.success(book);
            Ok(Step::Send(frame(2, &[])))
        } else {
            Ok(Step::Wait(check))
        }
    }

    async fn next(mut self) -> Option<(Result<Bytes, std::convert::Infallible>, Self)> {
        loop {
            // End a completed drain before testing the next part's deadline.
            // Expiry of that opportunity is not withdrawal of the words.
            if self.finished || self.drain.is_some_and(|until| Instant::now() >= until) {
                return None;
            }
            let state = self.state.clone();
            let access = self.access.clone();
            match access.with(&state, |book| self.poll(book)).and_then(|v| v) {
                Ok(Step::Send(bytes)) => return Some((Ok(bytes), self)),
                Err(kind) => {
                    self.finished = true;
                    return Some((Ok(frame(kind as u8, &[])), self));
                }
                Ok(Step::Wait(until)) => tokio::select! {
                    _=tokio::time::sleep_until(until)=>{},
                    _=self.changed.changed()=>{},
                },
            }
        }
    }
}

pub(super) fn response(
    state: PlayerRoutes,
    take: Arc<Take>,
    access: Arc<Access>,
    slots: Slots,
) -> Response {
    let reader = Reader {
        state: Arc::new(state),
        changed: take.changed.subscribe(),
        take,
        access,
        _slots: slots,
        block: 0,
        offset: 0,
        through: Instant::now(),
        drain: None,
        finished: false,
        sent: 0,
        last: Instant::now(),
    };
    (
        [
            (header::CONTENT_TYPE, "application/octet-stream"),
            (
                axum::http::HeaderName::from_static("x-accel-buffering"),
                "no",
            ),
        ],
        Body::from_stream(futures_util::stream::unfold(reader, Reader::next)),
    )
        .into_response()
}
