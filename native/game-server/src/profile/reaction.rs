//! Private reaction transitions on one monotonic clock. Producers pass only
//! finite stage labels and counters or opaque IDs. The export worker owns I/O.

use serde::Serialize;
use std::{
    fs::File,
    hash::{BuildHasher, Hash, RandomState},
    io::{self, BufWriter, Write},
    path::Path,
    sync::{
        RwLock, OnceLock,
        atomic::{AtomicBool, AtomicU64, Ordering},
        mpsc::{self, Receiver, RecvTimeoutError, SyncSender},
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};

// The queue bounds memory if storage stalls. The output limit bounds disk
// use and keeps the beginning of the investigation intact on overrun.
const QUEUE_CAPACITY: usize = 1024;
// The four-observer steady case produced 43,010 marks before shutdown.
// Leave room for contested turns and held replies without growing the queue.
const MAX_SAMPLES: u64 = 131_072;
const MAX_FIELDS: usize = 16;
const MAX_EXACT: u64 = super::MAX_EXACT;
type Field = (&'static str, u64);

struct Sample {
    ns: u64,
    phase: &'static str,
    fields: [Field; MAX_FIELDS],
    count: usize,
}

struct Trace {
    origin: Instant,
    ids: RandomState,
    operations: AtomicU64,
    enabled: AtomicBool,
    dropped: AtomicU64,
    sender: RwLock<Option<SyncSender<Sample>>>,
}

static TRACE: OnceLock<Trace> = OnceLock::new();

fn active() -> Option<&'static Trace> {
    TRACE.get().filter(|trace| trace.enabled.load(Ordering::Relaxed))
}

pub(crate) fn enabled() -> bool {
    active().is_some()
}

pub(crate) fn operation_id() -> u64 {
    active().map_or(0, |trace| trace.operations.fetch_add(1, Ordering::Relaxed))
}

/// A process-local join key. Call only while recording so disabled traces do
/// no diagnostic hashing. The seed and input identifier are never exported.
pub(crate) fn opaque(value: impl Hash) -> u64 {
    TRACE.get().map_or(0, |trace| 1 + (trace.ids.hash_one(value) % MAX_EXACT))
}

/// Records one point with a nonblocking send. The closure runs only when
/// tracing is active and must use identifiers and counters already in hand.
pub(crate) fn mark<const N: usize>(phase: &'static str, fields: impl FnOnce() -> [Field; N]) {
    const { assert!(N <= MAX_FIELDS); }
    let Some(trace) = active() else { return };
    let ns = trace.origin.elapsed().as_nanos().min(u128::from(MAX_EXACT)) as u64;
    let mut sample = Sample { ns, phase, fields: [("", 0); MAX_FIELDS], count: N };
    sample.fields[..N].copy_from_slice(&fields());
    let sent = trace.sender.try_read().is_ok_and(|sender| {
        sender.as_ref().is_some_and(|sender| sender.try_send(sample).is_ok())
    });
    if !sent {
        trace.dropped.fetch_add(1, Ordering::Relaxed);
    }
}

pub(crate) struct Export {
    worker: Option<JoinHandle<()>>,
}

impl Drop for Export {
    fn drop(&mut self) {
        if let Some(trace) = TRACE.get() {
            trace.enabled.store(false, Ordering::Relaxed);
            trace.sender.write().unwrap_or_else(|error| error.into_inner()).take();
        }
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}

pub(super) fn start_from_operator() -> Option<Export> {
    let path = std::env::var_os("OPEN_LEGEND_REACTION_TRACE_OUTPUT")?;
    match start(Path::new(&path)) {
        Ok(worker) => Some(Export { worker: Some(worker) }),
        Err(error) => {
            eprintln!("OpenLegend reaction trace: {error}");
            None
        }
    }
}

fn start(path: &Path) -> Result<JoinHandle<()>, &'static str> {
    let output = super::private_output(path)?;
    let (sender, receiver) = mpsc::sync_channel(QUEUE_CAPACITY);
    let trace = TRACE.get_or_init(|| Trace {
        origin: Instant::now(),
        ids: RandomState::new(),
        operations: AtomicU64::new(1),
        enabled: AtomicBool::new(false),
        dropped: AtomicU64::new(0),
        sender: RwLock::new(None),
    });
    let mut slot = trace.sender.write().map_err(|_| "capture queue failed")?;
    if slot.is_some() {
        return Err("a reaction capture is already connected");
    }
    let worker = thread::Builder::new()
        .name("openlegend-reaction-export".into())
        .spawn(move || {
            if write_capture(trace, receiver, output).is_err() {
                eprintln!("OpenLegend reaction trace: capture export failed");
                trace.enabled.store(false, Ordering::Relaxed);
            }
        })
        .map_err(|_| "could not start the reaction export thread")?;
    *slot = Some(sender);
    trace.enabled.store(true, Ordering::Relaxed);
    Ok(worker)
}

fn write_capture(trace: &Trace, samples: Receiver<Sample>, output: File) -> io::Result<()> {
    let mut output = BufWriter::new(output);
    let mut written = 0;
    let mut capped_at = None;
    writeln!(output, "{{\"reactionTrace\":1}}")?;
    loop {
        match samples.recv_timeout(Duration::from_millis(250)) {
            Ok(sample) if written < MAX_SAMPLES => {
                let row = (sample.ns, sample.phase, &sample.fields[..sample.count]);
                serde_json::to_writer(&mut output, &row)?;
                output.write_all(b"\n")?;
                written += 1;
                if written == MAX_SAMPLES {
                    trace.enabled.store(false, Ordering::Relaxed);
                    capped_at = Some(trace.origin.elapsed());
                }
            }
            Ok(_) => {
                // Producers can still have marks queued when the limit is reached.
                trace.dropped.fetch_add(1, Ordering::Relaxed);
            }
            Err(RecvTimeoutError::Timeout) => output.flush()?,
            Err(RecvTimeoutError::Disconnected) => break,
        }
    }
    #[derive(Serialize)]
    struct End {
        written: u64,
        dropped: u64,
        capped: bool,
        end_ns: u64,
    }
    serde_json::to_writer(&mut output, &End {
        written,
        dropped: trace.dropped.load(Ordering::Relaxed),
        capped: capped_at.is_some(),
        end_ns: capped_at
            .unwrap_or_else(|| trace.origin.elapsed())
            .as_nanos()
            .min(u128::from(MAX_EXACT)) as u64,
    })?;
    output.write_all(b"\n")?;
    output.flush()
}
