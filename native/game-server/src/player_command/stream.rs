//! Live command identity. An issued stream and an unseen sequence prove a
//! command does not need a historical receipt lookup. See
//! docs/projects/gameplay-io-isolation-tech-design.md#fresh-commands-and-explicit-recovery.

use crate::authority::{AccessError, RequestScope};
use indexmap::IndexMap;
use openlegend_simulation::{
    host::{ByteBudget, ByteReservation, map_storage},
    identity::MAX_SAFE_INTEGER,
};
use std::{
    collections::HashMap,
    sync::{Arc, Mutex},
};
use uuid::Uuid;

const WINDOW: usize = 256;

pub(super) fn parse(id: &str) -> Option<(&str, u64)> {
    let (token, sequence) = id.split_once('.')?;
    if token.len() != 32
        || !token
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
        || sequence.is_empty()
        || sequence.starts_with('0')
        || !sequence.bytes().all(|b| b.is_ascii_digit())
    {
        return None;
    }
    let sequence: u64 = sequence.parse().ok()?;
    (sequence <= MAX_SAFE_INTEGER).then_some((token, sequence))
}

pub(super) struct Streams {
    entries: Mutex<IndexMap<String, Arc<Stream>>>,
    capacity: usize,
}

struct Stream {
    token: String,
    epoch: String,
    scope: RequestScope,
    life: Option<u64>,
    issued_at: u64,
    window: Mutex<Window>,
    _custody: ByteReservation,
}

struct Window {
    floor: u64,
    seen: [u64; WINDOW],
    executing: HashMap<u64, String>,
    custody: ByteReservation,
}

pub(super) enum Admission {
    Fresh(Arc<Claim>),
    Pending,
    Conflict,
    Seen,
    Expired,
}

pub(super) struct Claim {
    stream: Arc<Stream>,
    sequence: u64,
    _custody: ByteReservation,
}

impl Claim {
    pub(super) fn life(&self) -> Option<u64> {
        self.stream.life
    }
}

impl Drop for Claim {
    fn drop(&mut self) {
        if let Ok(mut window) = self.stream.window.lock() {
            window.executing.remove(&self.sequence);
        }
    }
}

impl Streams {
    pub(super) fn new(capacity: usize) -> Self {
        Self {
            entries: Mutex::new(IndexMap::new()),
            capacity,
        }
    }

    pub(super) fn issue(
        &self,
        scope: &RequestScope,
        epoch: &str,
        life: Option<u64>,
        revision: u64,
        budget: &ByteBudget,
    ) -> Result<Option<String>, AccessError> {
        let mut entries = self.entries.lock().map_err(|_| AccessError::Availability)?;
        if let Some(current) = entries.get(&scope.actor_id) {
            if current.scope == *scope && current.epoch == epoch && current.life == life {
                return Ok(Some(current.token.clone()));
            }
            if current.issued_at > revision {
                return Ok(None);
            }
        }
        if !entries.contains_key(&scope.actor_id) && entries.len() >= self.capacity {
            let idle = entries
                .values()
                .position(|stream| Arc::strong_count(stream) == 1)
                .ok_or(AccessError::Busy)?;
            entries.swap_remove_index(idle);
        }
        let bytes = std::mem::size_of::<Stream>()
            + epoch.len()
            + 512
            + scope.account_id.len()
            + scope.actor_id.len() * 2
            + scope.session_id.len()
            + scope.world_id.len()
            + scope.timeline_id.len()
            + scope.connection_id.len();
        let custody = budget.reserve(bytes).map_err(|_| AccessError::Busy)?;
        let live = budget.reserve(0).map_err(|_| AccessError::Busy)?;
        let token = Uuid::new_v4().simple().to_string();
        entries.insert(
            scope.actor_id.clone(),
            Arc::new(Stream {
                token: token.clone(),
                epoch: epoch.to_owned(),
                scope: scope.clone(),
                life,
                issued_at: revision,
                window: Mutex::new(Window {
                    floor: 1,
                    seen: [0; WINDOW],
                    executing: HashMap::new(),
                    custody: live,
                }),
                _custody: custody,
            }),
        );
        Ok(Some(token))
    }

    pub(super) fn claim(
        &self,
        scope: &RequestScope,
        epoch: &str,
        id: &str,
        fingerprint: &str,
        budget: &ByteBudget,
    ) -> Result<Admission, AccessError> {
        let (token, sequence) = parse(id).ok_or(AccessError::Forbidden)?;
        let entries = self.entries.lock().map_err(|_| AccessError::Availability)?;
        let Some(stream) = entries.get(&scope.actor_id) else {
            return Ok(Admission::Expired);
        };
        if stream.scope != *scope || stream.epoch != epoch || stream.token != token {
            return Ok(Admission::Expired);
        }
        let mut window = stream
            .window
            .lock()
            .map_err(|_| AccessError::Availability)?;
        if let Some(original) = window.executing.get(&sequence) {
            return Ok(if original == fingerprint {
                Admission::Pending
            } else {
                Admission::Conflict
            });
        }
        if sequence < window.floor {
            return Ok(Admission::Seen);
        }
        let slot = sequence as usize % WINDOW;
        if window.seen[slot] == sequence {
            return Ok(Admission::Seen);
        }
        let custody = budget.reserve(256).map_err(|_| AccessError::Busy)?;
        if window.executing.len() == window.executing.capacity() {
            let capacity = window
                .executing
                .len()
                .checked_mul(2)
                .and_then(|value| value.checked_add(4))
                .ok_or(AccessError::Busy)?;
            let bytes = map_storage::<u64, String>(capacity).ok_or(AccessError::Busy)?;
            let growing = budget.reserve(bytes).map_err(|_| AccessError::Busy)?;
            window
                .executing
                .try_reserve(1)
                .map_err(|_| AccessError::Busy)?;
            window.custody = growing;
        }
        window.executing.insert(sequence, fingerprint.to_owned());
        window.seen[slot] = sequence;
        window.floor = window.floor.max(sequence.saturating_sub(WINDOW as u64 - 1));
        Ok(Admission::Fresh(Arc::new(Claim {
            stream: stream.clone(),
            sequence,
            _custody: custody,
        })))
    }
}
