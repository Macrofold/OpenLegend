//! Free literal grounding selects only commands from the actual native menu.
//! Rendered words cannot introduce a command or renew a physical body grant.
use super::*;
use crate::records::SqlCell;
use std::sync::Arc;

/// Private proof of who the offered place belonged to. It expires at
/// selection, so neither execution nor later replans can track the subject.
pub(crate) struct ApproachSubject {
    ordinal: usize,
    pub id: String,
    pub lease: String,
    pub episode: Option<String>,
    pub life: Option<u64>,
    // Aliases already carry the current work in ResponseActionChoice.
    pub literal_work: Option<ResponseWorkIdentity>,
    _storage: ByteReservation,
}
impl ApproachSubject {
    pub(crate) fn capture(
        meaning: &crate::capture::NpcOfferMeaning,
        read: &AcceptedActorRead,
        literal_work: Option<&ResponseWorkIdentity>,
        budget: &ByteBudget,
    ) -> Result<Option<Arc<Self>>, ExecutionError> {
        let crate::capture::NpcOfferMeaning::Approach { body, .. } = meaning else {
            return Ok(None);
        };
        let observed = read.perception.bodies.get(*body).ok_or(ExecutionError::InvalidCheckpoint)?;
        let bytes = heap_sum([
            size_of::<Self>() + 2 * size_of::<usize>(),
            observed.source_id.len(),
            observed.lease_id.len(),
            observed.episode.as_ref().map_or(0, String::len),
            literal_work.map_or(Some(0), HeapBytes::heap_bytes).ok_or(ExecutionError::Capacity)?,
        ]).ok_or(ExecutionError::Capacity)?;
        let storage = budget.reserve(bytes)?;
        Ok(Some(Arc::new(Self {
            ordinal: *body,
            id: observed.source_id.clone(),
            lease: observed.lease_id.clone(),
            episode: observed.episode.clone(),
            life: observed.physical_life,
            literal_work: literal_work.cloned(),
            _storage: storage,
        })))
    }
}

pub(crate) struct ResponseAttemptCandidate {
    pub(crate) approach: Option<Arc<ApproachSubject>>,
    pub(crate) description: JsText,
    pub(crate) command: SqlCell,
}
pub(crate) fn capture_attempt_candidates(
    candidates: &crate::capture::PreparedNpcCandidates,
    read: &AcceptedActorRead,
    work: &ResponseWorkIdentity,
    actor: &str,
    decision: &str,
    budget: &ByteBudget,
) -> Result<(Vec<ResponseAttemptCandidate>, ByteReservation), ExecutionError> {
    let count = candidates
        .offers()
        .iter()
        .filter(|offer| offer.command.command().is_some())
        .count();
    let mut storage = budget.reserve(
        count
            .checked_mul(size_of::<ResponseAttemptCandidate>())
            .ok_or(ExecutionError::Capacity)?,
    )?;
    let mut index_storage =
        budget.reserve(map_storage::<String, ()>(count).ok_or(ExecutionError::Capacity)?)?;
    let mut seen = indexmap::IndexSet::with_capacity(count);
    let mut result = Vec::with_capacity(count);
    for offer in candidates.offers() {
        let Some(command) = offer.command.command() else {
            continue;
        };
        let description = offer
            .description
            .as_ref()
            .ok_or(ExecutionError::InvalidCheckpoint)?;
        let source = command.source_encoding();
        let _decode = budget.reserve(
            crate::experience::encoded_body_bound(source)?
                .checked_add(
                    (actor.len() + decision.len())
                        .checked_mul(12)
                        .ok_or(ExecutionError::Capacity)?,
                )
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut command: SqlCell =
            serde_json::from_str(source).map_err(|_| ExecutionError::Invariant)?;
        let SqlCell::Object(object) = &mut command else {
            return Err(ExecutionError::Invariant);
        };
        object.insert("actorId".into(), actor.into());
        object.insert("id".into(), decision.into());
        let approach = ApproachSubject::capture(&offer.meaning, read, Some(work), budget)?;
        let identity = (description, &command, approach.as_ref().map(|subject| subject.ordinal));
        let length = crate::encoding::json_record_len(&identity)
            .map_err(|_| ExecutionError::Invariant)?;
        let mut key_storage =
            budget.reserve(length.checked_mul(2).ok_or(ExecutionError::Capacity)?)?;
        let key = crate::encoding::json_record(&identity)
            .map_err(|_| ExecutionError::Invariant)?;
        if !seen.contains(&key) {
            let growth = command
                .heap_bytes()
                .and_then(|n| n.checked_add(description.heap_bytes()?))
                .ok_or(ExecutionError::Capacity)?;
            storage.resize(
                storage
                    .bytes()
                    .checked_add(growth)
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            result.push(ResponseAttemptCandidate {
                approach,
                description: description.clone(),
                command,
            });
            key_storage.resize(key.capacity())?;
            index_storage.merge(key_storage)?;
            seen.insert(key);
        }
    }
    Ok((result, storage))
}
