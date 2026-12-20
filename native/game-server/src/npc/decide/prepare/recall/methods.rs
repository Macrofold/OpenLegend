//! A method question has a private, versioned acquisition behind it. It
//! competes for space with memories but never becomes a memory or action ID.
use super::*;
use crate::{decision_render::RecallBatch, store::recall::semantic::method_source_id};
use openlegend_simulation::{
    activity::LearnedMethodCandidate,
    encoding::{json_record, sha256_hex},
};
use serde_json::{Map, Value};

type Key = (String, String);

fn identity(reference: &impl serde::Serialize) -> Result<Key, CallFailure> {
    let canonical = json_record(reference).map_err(invalid)?;
    Ok((sha256_hex(canonical.as_bytes()), canonical))
}

struct Candidate {
    ordinal: usize,
    method: Arc<LearnedMethodCandidate>,
    key: Key,
    score: Option<f64>,
}

pub(super) struct MethodReview {
    entries: Vec<Candidate>,
    storage: ByteReservation,
}

impl MethodReview {
    /// Capture only references to the funded native descriptions. Admission
    /// includes identity keys, fit/order scratch and the copy in the request.
    pub(super) fn prepare(
        read: &RuntimeNpcRead,
        offset: usize,
        budget: &ByteBudget,
    ) -> Result<Option<Self>, CallFailure> {
        let methods = read.learned_methods();
        if methods.is_empty() {
            return Ok(None);
        }
        let bytes = methods
            .iter()
            .try_fold(0usize, |sum, method| {
                sum.checked_add(1024 + size_of::<Candidate>())?
                    .checked_add(method.description.storage_bytes().checked_mul(4)?)?
                    .checked_add(
                        (method.reference.method.len() + method.reference.revision.len())
                            .checked_mul(24)?,
                    )
            })
            .ok_or_else(|| capacity(CapacityError))?;
        let Ok(storage) = budget.reserve(bytes) else {
            eprintln!("NPC learned method attention skipped at capacity");
            return Ok(None);
        };
        let mut entries = Vec::with_capacity(methods.len());
        for (index, method) in methods.iter().enumerate() {
            entries.push(Candidate {
                ordinal: offset + index,
                method: method.clone(),
                key: identity(&method.reference)?,
                score: None,
            });
        }
        Ok(Some(Self { entries, storage }))
    }

    pub(super) fn len(&self) -> usize {
        self.entries.len()
    }

    pub(super) fn describe(&self, candidates: &mut Vec<Value>) {
        candidates.extend(self.entries.iter().map(|entry| json!({
            "kind": "learned-method", "text": super::super::prompt_text(&entry.method.description)
        })));
    }

    /// Only reached under actual fit pressure. Query current eligible vector
    /// IDs once and merge the three ordered lists by their neutral head keys.
    pub(super) async fn order(
        &self,
        game: &Arc<CurrentServer>,
        dispatch: &Arc<DecisionDispatch>,
        model: Option<&EmbeddingModel>,
        work: &Work,
        original: &RuntimeNpcRead,
        query: &mut semantic::DecisionQuery,
        batch: &RecallBatch,
        sources: Option<&PersonalSources>,
        optional: &[usize],
    ) -> Result<Vec<usize>, CallFailure> {
        let mut methods = self
            .entries
            .iter()
            .filter(|c| batch.eligible(c.ordinal))
            .collect::<Vec<_>>();
        if methods.is_empty() {
            return Ok(Vec::new());
        }
        methods.sort_unstable_by_key(|c| &c.key);
        let mut indexed = Vec::new();
        if let Some(model) = model {
            let origin = original.decision_origin();
            let keys = methods
                .iter()
                .map(|c| {
                    let reference = &c.method.reference;
                    (
                        method_source_id(origin.generation, &reference.method),
                        reference.revision.clone(),
                    )
                })
                .collect();
            match semantic::rank_methods(game, dispatch, model, work, &origin, query, keys).await {
                Ok(order) => indexed = order,
                Err(error)
                    if matches!(error.cause().1, CallFailure::World(blocked)
                    if blocked.is_admission_refusal()
                        || matches!(blocked, WorldError::Storage(StoreError::Capacity))) => {}
                Err(error) => return Err(error),
            }
        }
        if indexed.len() < methods.len() {
            eprintln!(
                "NPC learned method search coverage {}/{}",
                indexed.len(),
                methods.len()
            );
        }
        let mut ranked = Vec::with_capacity(indexed.len());
        let mut used = vec![false; methods.len()];
        for i in indexed {
            used[i] = true;
            ranked.push(methods[i]);
        }
        let mut ranked = ranked.into_iter().peekable();
        let mut direct = methods
            .into_iter()
            .zip(used)
            .filter_map(|(entry, used)| (!used).then_some(entry))
            .peekable();
        let mut order = Vec::with_capacity(optional.len() + self.entries.len());
        // Only the current head of the memory list needs a key. Its own
        // retrieval order is authoritative within that source.
        for (i, &row) in optional.iter().enumerate() {
            if !batch.eligible(i) {
                continue;
            }
            if ranked.peek().is_some() || direct.peek().is_some() {
                let source = sources
                    .and_then(|s| s.personal().get(row))
                    .ok_or(CallFailure::Invalid)?;
                let key = identity(&source.reference)?;
                while let Some(c) = take_before(&mut ranked, &mut direct, Some(&key)) {
                    order.push(c.ordinal);
                }
            }
            order.push(i);
        }
        while let Some(c) = take_before(&mut ranked, &mut direct, None) {
            order.push(c.ordinal);
        }
        Ok(order)
    }

    pub(super) fn bind(
        &mut self,
        original: &mut RuntimeNpcRead,
        questions: &Map<String, Value>,
    ) -> Result<(), CallFailure> {
        let total = self.entries.len();
        self.entries
            .retain(|entry| questions.contains_key(&format!("c{}", entry.ordinal)));
        if self.entries.len() < total {
            eprintln!(
                "NPC learned methods fitting attention {}/{total}",
                self.entries.len()
            );
        }
        let storage = self
            .storage
            .split_off(self.entries.len() * size_of::<Arc<LearnedMethodCandidate>>())
            .map_err(capacity)?;
        let methods = self.entries.iter().map(|e| e.method.clone()).collect();
        original
            .retain_disclosed_methods(methods, storage)
            .map_err(packet_failure)
    }

    pub(super) fn approved(
        mut self,
        mut score: impl FnMut(usize) -> Option<f64>,
    ) -> Result<Option<RuntimeNpcLearnedStarts>, CallFailure> {
        self.entries.retain_mut(|entry| {
            entry.score = score(entry.ordinal);
            entry.score.is_some()
        });
        if self.entries.is_empty() {
            return Ok(None);
        }
        self.entries.sort_unstable_by(|a, b| {
            b.score
                .partial_cmp(&a.score)
                .unwrap_or(std::cmp::Ordering::Equal)
                .then_with(|| a.key.cmp(&b.key))
        });
        let starts: Vec<_> = self.entries.into_iter().map(|entry| entry.method).collect();
        self.storage
            .resize(starts.capacity() * size_of::<Arc<LearnedMethodCandidate>>())
            .map_err(capacity)?;
        Ok(Some(RuntimeNpcLearnedStarts::Ranked(starts, self.storage)))
    }
}

fn take_before<'a>(
    ranked: &mut std::iter::Peekable<impl Iterator<Item = &'a Candidate>>,
    direct: &mut std::iter::Peekable<impl Iterator<Item = &'a Candidate>>,
    memory: Option<&Key>,
) -> Option<&'a Candidate> {
    let first = match (ranked.peek(), direct.peek()) {
        (None, None) => return None,
        (Some(_), None) => true,
        (None, Some(_)) => false,
        (Some(a), Some(b)) => a.key < b.key,
    };
    let head = if first {
        ranked.peek()?
    } else {
        direct.peek()?
    };
    if memory.is_some_and(|key| *key < head.key) {
        return None;
    }
    if first { ranked.next() } else { direct.next() }
}
