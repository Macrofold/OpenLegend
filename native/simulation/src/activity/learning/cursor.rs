//! One read-only preparation owns bounded history, Source text questions and
//! actual native discovery. Its capacity trial is always rolled back.
use super::candidate::{LearningCandidate, LearningMatch};
use super::discovery::{CandidateSlices, LearningSlice};
use super::format::{
    DescriptionEntry, DescriptionRead, LearningFormatAnswer, LearningFormatRequest, LearningTexts,
};
use super::history::{
    LearningHistory, LearningHistoryAnswer, LearningHistoryCursor, LearningHistoryRequest,
};
use super::normalize::{NormalizationRead, NormalizedActivity, current_preparation_for_learning};
use super::*;
use crate::execution::{CoreMutation, ExecutionError};
use crate::geometry::GeometryBinding;
use crate::host::retained_size::{HeapBytes, map_storage};
use crate::host::{ByteBudget, ByteReservation, CandidateKey};
use crate::language::{CanonicalJsonAnswer, CanonicalJsonRequest, PreparedCanonicalJson};
use crate::records::SqlCell;
use crate::text::JsText;
use indexmap::IndexSet;
use std::{mem::size_of, sync::Arc};

pub(crate) enum LearningPreparationAnswer {
    History(LearningHistoryAnswer),
    Format(LearningFormatAnswer),
    Canonical(CanonicalJsonAnswer),
}
pub(crate) enum LearningPreparationStep<'a> {
    History(&'a LearningHistoryRequest),
    Format(&'a Arc<LearningFormatRequest>),
    Canonical(&'a CanonicalJsonRequest),
    Complete(Arc<PreparedActivityLearning>),
    Context(LearningReadContext),
}
enum Purpose {
    Discover,
    Publish { verify_candidates: bool },
}
enum Phase {
    History,
    Names,
    Keys,
    Discover,
    Signature,
    Matches,
    MatchSignature,
    Descriptions,
    Complete,
    Context,
}
pub(crate) struct LearningReadContext {
    pub(super) history: LearningHistory,
    pub(super) names: LearningTexts,
    pub(super) manifest: Option<PreparedCanonicalJson>,
    pub(super) storage: ByteReservation,
}
pub(crate) struct PreparedActivityLearning {
    _held: Option<(LearningTexts,PreparedCanonicalJson)>,
    pub(super) history: LearningHistory,
    pub(super) candidates: Vec<LearningCandidate>,
    pub(super) visited: usize,
    pub(super) incomplete: bool,
    pub(super) examined: Vec<String>,
    pub(super) more: bool,
    pub(super) match_work: usize,
    pub(super) capacity_blocked: bool,
    _storage: ByteReservation,
}
impl PreparedActivityLearning {
    pub(crate) fn actor_id(&self) -> &str {
        &self.history.actor
    }
    pub(crate) fn accepted_cut(&self) -> u64 {
        self.history.accepted_cut
    }
    pub(crate) fn capacity_blocked(&self) -> bool {
        self.capacity_blocked
    }
    pub(crate) fn offered(&self) -> impl ExactSizeIterator<Item = (&str, &JsText)> {
        self.candidates
            .iter()
            .map(|candidate| (candidate.signature(), &candidate.description))
    }

    /// Rust admits only fresh object roles and explicit prior outputs.
    /// The signature fixes every constant and the dependency structure.
    pub(crate) fn known(
        &self,
        state: &crate::simulation::SimulationState,
        budget: &ByteBudget,
    ) -> Result<(Vec<bool>, ByteReservation), ExecutionError> {
        let storage = budget.reserve(self.candidates.len() * size_of::<bool>())?;
        let mut known = vec![false; self.candidates.len()];
        if known.is_empty() {
            return Ok((known, storage));
        }
        super::read::visit_current(state, self.actor_id(), budget, |method, _| {
            for (candidate, known) in self.candidates.iter().zip(&mut known) {
                if candidate.signature() == method.signature() {
                    *known = true;
                }
            }
            Ok(())
        })?;
        Ok((known, storage))
    }

    /// A result can age out before first send without a privacy edit.
    pub(crate) fn source_results_current(
        &self,
        state: &crate::simulation::SimulationState,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        for &index in self
            .candidates
            .iter()
            .flat_map(|candidate| &candidate.indices)
        {
            let row = self
                .history
                .rows
                .get(index)
                .ok_or(ExecutionError::Invariant)?;
            if !state
                .activity
                .language
                .permits_replay(row.entry.command.kind())
                || !current_preparation_for_learning(
                    &state.installed.retained.preparations,
                    &row.entry.command,
                )
            {
                return Ok(false);
            }
            if let Some(evidence) = &row.entry.result_evidence
                && !evidence.recent_eligible(state, &self.history.actor, budget)?
            {
                return Ok(false);
            }
        }
        Ok(true)
    }
}
impl Serialize for PreparedActivityLearning {
    fn serialize<S: serde::Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        use serde::ser::SerializeStruct;
        let mut o = s.serialize_struct("LearningBatch", 12)?;
        o.serialize_field("candidates", &self.candidates)?;
        o.serialize_field("visited", &self.visited)?;
        o.serialize_field("incomplete", &self.incomplete)?;
        o.serialize_field("examined", &self.examined)?;
        o.serialize_field("more", &self.more)?;
        o.serialize_field("matchWork", &self.match_work)?;
        o.serialize_field("rows", &self.history.rows)?;
        o.serialize_field("through", &self.history.through)?;
        o.serialize_field("generation", &self.history.generation)?;
        o.serialize_field("actorId", &self.history.actor)?;
        o.serialize_field("capacityBlocked", &self.capacity_blocked)?;
        o.serialize_field("physicalLife", &self.history.life)?;
        o.end()
    }
}
pub(crate) struct LearningPreparationCursor {
    phase: Phase,
    purpose: Purpose,
    history_cursor: Option<LearningHistoryCursor>,
    history: Option<LearningHistory>,
    format: Option<Arc<LearningFormatRequest>>,
    canonical: Option<CanonicalJsonRequest>,
    names: Option<LearningTexts>,
    manifest: Option<PreparedCanonicalJson>,
    slices: Option<CandidateSlices>,
    pending_slice: Option<LearningSlice>,
    normalized: Option<NormalizedActivity>,
    candidates: Vec<LearningCandidate>,
    lengths: Vec<usize>,
    match_candidate: usize,
    match_length: usize,
    match_start: usize,
    match_work: usize,
    key: CandidateKey,
    budget: ByteBudget,
    storage: Option<ByteReservation>,
}
impl LearningPreparationCursor {
    pub(crate) fn new(
        core: &mut CoreMutation<'_>,
        actor: &str,
        key: CandidateKey,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let storage = budget.reserve(
            size_of::<Self>()
                .checked_add(
                    usize::try_from(core.state.activity.limits.candidates)
                        .map_err(|_| ExecutionError::Capacity)?
                        .checked_mul(size_of::<LearningCandidate>())
                        .ok_or(ExecutionError::Capacity)?,
                )
                .ok_or(ExecutionError::Capacity)?,
        )?;
        Ok(Self {
            phase: Phase::History,
            purpose: Purpose::Discover,
            history_cursor: Some(LearningHistoryCursor::new(core, actor, key, budget)?),
            history: None,
            format: None,
            canonical: None,
            names: None,
            manifest: None,
            slices: None,
            pending_slice: None,
            normalized: None,
            candidates: Vec::new(),
            lengths: Vec::new(),
            match_candidate: 0,
            match_length: 0,
            match_start: 0,
            match_work: 0,
            key,
            budget: budget.clone(),
            storage: Some(storage),
        })
    }
    pub(super) fn from_history(
        core: &mut CoreMutation<'_>,
        history: LearningHistory,
        verify_candidates: bool,
        key: CandidateKey,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let mut value = Self::new(core, &history.actor, key, budget)?;
        value.history_cursor = None;
        value.history = Some(history);
        value.purpose = Purpose::Publish { verify_candidates };
        value.phase = Phase::Names;
        Ok(value)
    }
    fn binding(&self, core: &mut CoreMutation<'_>) -> Result<GeometryBinding, ExecutionError> {
        Ok(GeometryBinding::new(
            self.key,
            core.state.geometry_revision(),
            core.journal.next_provider_serial()?,
        ))
    }
    fn history(&self) -> Result<&LearningHistory, ExecutionError> {
        self.history.as_ref().ok_or(ExecutionError::Invariant)
    }
    fn begin_grouping(&mut self, state: &ActivityState) -> Result<(), ExecutionError> {
        self.phase = match self.purpose {
            Purpose::Publish { .. } => Phase::Context,
            Purpose::Discover => {
                self.slices = Some(CandidateSlices::new(self.history()?, state, &self.budget)?);
                Phase::Discover
            }
        };
        Ok(())
    }
    fn normalized(
        &self,
        state: &crate::simulation::SimulationState,
        indices: &[usize],
        incomplete: bool,
    ) -> Result<Option<NormalizedActivity>, ExecutionError> {
        let Some(manifest) = &self.manifest else {
            return Ok(None);
        };
        NormalizationRead {
            history: self.history()?,
            language: &state.activity.language,
            preparations: &state.installed.retained.preparations,
            installed: &state.installed,
            limits: &state.activity.limits,
            names: &self.names.as_ref().ok_or(ExecutionError::Invariant)?.texts,
            manifest: &manifest.body,
        }
        .normalize(indices, incomplete, &self.budget)
    }
    fn reserve(&mut self, bytes: usize) -> Result<(), ExecutionError> {
        let held = self.storage.as_mut().ok_or(ExecutionError::Invariant)?;
        held.resize(
            held.bytes()
                .checked_add(bytes)
                .ok_or(ExecutionError::Capacity)?,
        )
        .map_err(Into::into)
    }
    pub(crate) fn step<'a>(
        &'a mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<LearningPreparationAnswer>,
    ) -> Result<LearningPreparationStep<'a>, ExecutionError> {
        if let Some(answer) = answer {
            match (answer, &self.phase) {
                (LearningPreparationAnswer::History(answer), Phase::History) => self
                    .history_cursor
                    .as_mut()
                    .ok_or(ExecutionError::Invariant)?
                    .answer(core.state, answer, &self.budget)?,
                (LearningPreparationAnswer::Format(answer), Phase::Names | Phase::Descriptions) => {
                    let q = self.format.as_ref().ok_or(ExecutionError::Invariant)?;
                    q.validate(&answer)?;
                    let output = self
                        .format
                        .take()
                        .ok_or(ExecutionError::Invariant)?
                        .finish(answer)?;
                    if matches!(self.phase, Phase::Names) {
                        let needs_signature = match self.purpose {
                            Purpose::Discover => {
                                let version=crate::runtime::ae_get(0);
                                let now=std::time::Instant::now();
                                let eligible=matches!(version,1|2)||super::discovery::may_need_signature(self.history()?, &output);
                                crate::runtime::ae_add(3,now.elapsed().as_nanos() as u64);
                                eligible
                            }
                            Purpose::Publish { verify_candidates } => verify_candidates,
                        };
                        self.names = Some(output);
                        if needs_signature {
                            // Project the definitions before allocating the grouping index.
                            self.phase = Phase::Keys;
                        } else {
                            self.begin_grouping(&core.state.activity)?;
                        }
                    } else {
                        for (candidate, text) in self.candidates.iter_mut().zip(output.texts) {
                            candidate.description = text.ok_or(ExecutionError::Invariant)?;
                        }
                        self.storage
                            .as_mut()
                            .ok_or(ExecutionError::Invariant)?
                            .merge(output.storage)?;
                        self.phase = Phase::Complete;
                    }
                }
                (
                    LearningPreparationAnswer::Canonical(answer),
                    Phase::Keys | Phase::Signature | Phase::MatchSignature,
                ) => {
                    self.canonical
                        .as_mut()
                        .ok_or(ExecutionError::Invariant)?
                        .validate(&answer)?;
                    let prepared = self
                        .canonical
                        .take()
                        .ok_or(ExecutionError::Invariant)?
                        .finish(answer)?;
                    match self.phase {
                        Phase::Keys => {
                            self.manifest = Some(prepared);
                            self.begin_grouping(&core.state.activity)?;
                        }
                        Phase::Signature => {
                            let (body, storage) = prepared.into_parts();
                            let normalized =
                                self.normalized.take().ok_or(ExecutionError::Invariant)?;
                            let slice =
                                self.pending_slice.take().ok_or(ExecutionError::Invariant)?;
                            if let Some(mut candidate) = LearningCandidate::new(
                                normalized,
                                body,
                                storage,
                                slice.indices,
                                slice.seed,
                                slice.incomplete,
                                &core.state.activity,
                                &self.budget,
                            )? {
                                if !candidate
                                    .already_known(&core.state.activity, &self.history()?.actor)
                                    && !self
                                        .candidates
                                        .iter()
                                        .any(|c| c.signature() == candidate.signature())
                                {
                                    self.failures(&mut candidate, core.state)?;
                                    self.candidates.push(candidate);
                                }
                            }
                            self.phase = Phase::Discover;
                        }
                        Phase::MatchSignature => {
                            let (body, _storage) = prepared.into_parts();
                            let normalized =
                                self.normalized.take().ok_or(ExecutionError::Invariant)?;
                            if let Some((method, _)) = core
                                .state
                                .activity
                                .library
                                .personal_match(&self.history()?.actor, &body)
                                .filter(|(_, acquired)| super::read::has_support(acquired))
                            {
                                let candidate = self
                                    .candidates
                                    .get_mut(self.match_candidate)
                                    .ok_or(ExecutionError::Invariant)?;
                                candidate.reserve(
                                    method
                                        .id()
                                        .len()
                                        .checked_add(
                                            normalized
                                                .occurrence_ids
                                                .heap_bytes()
                                                .ok_or(ExecutionError::Capacity)?,
                                        )
                                        .and_then(|n| {
                                            n.checked_add(
                                                size_of::<LearningMatch>()
                                                    * (candidate.matches.capacity() + 2),
                                            )
                                        })
                                        .ok_or(ExecutionError::Capacity)?,
                                )?;
                                candidate.matches.push(LearningMatch {
                                    method_id: method.id().to_owned(),
                                    occurrence_ids: normalized.occurrence_ids,
                                });
                            }
                            self.match_start += 1;
                            self.phase = Phase::Matches;
                        }
                        _ => return Err(ExecutionError::Invariant),
                    }
                }
                _ => return Err(ExecutionError::InvalidCheckpoint),
            }
        }
        loop {
            match self.phase {
                Phase::History => {
                    let ready = self
                        .history_cursor
                        .as_mut()
                        .ok_or(ExecutionError::Invariant)?
                        .request(core, &self.budget)?
                        .is_none();
                    if !ready {
                        return Ok(LearningPreparationStep::History(
                            self.history_cursor
                                .as_mut()
                                .ok_or(ExecutionError::Invariant)?
                                .request(core, &self.budget)?
                                .ok_or(ExecutionError::Invariant)?,
                        ));
                    }
                    self.history = Some(
                        self.history_cursor
                            .take()
                            .ok_or(ExecutionError::Invariant)?
                            .finish()?,
                    );
                    self.phase = Phase::Names;
                }
                Phase::Names => {
                    if self.format.is_none() {
                        let binding = self.binding(core)?;
                        let history = self.history()?;
                        let _slots = self.budget.reserve(
                            history
                                .rows
                                .len()
                                .checked_mul(size_of::<Option<super::format::NameRead<'_>>>())
                                .ok_or(ExecutionError::Capacity)?,
                        )?;
                        let entries = history
                            .rows
                            .iter()
                            .map(|r| {
                                if r.denied
                                    || r.entry.actor_id != history.actor
                                    || r.entry.revoked == Some(true)
                                    || !r.result_eligible
                                    || r.entry.no_learning_control == Some(true)
                                    || r.entry.status != ActivityStatus::Completed
                                    || r.entry.incomplete == Some(true)
                                    || !core
                                        .state
                                        .activity
                                        .language
                                        .permits_replay(r.entry.command.kind())
                                {
                                    None
                                } else {
                                    super::format::name_read(&r.entry, core.state)
                                }
                            })
                            .collect();
                        self.format = Some(LearningFormatRequest::names(
                            binding,
                            core.state,
                            entries,
                            &self.budget,
                        )?);
                    }
                    return Ok(LearningPreparationStep::Format(
                        self.format.as_ref().ok_or(ExecutionError::Invariant)?,
                    ));
                }
                Phase::Keys => {
                    crate::runtime::ae_add(4,1);
                    let (manifest, _manifest) =
                        super::format::manifest_shape(core.state, &self.budget)?;
                    let binding = self.binding(core)?;
                    self.canonical = Some(CanonicalJsonRequest::prepare(
                        binding,
                        &manifest,
                        &self.budget,
                    )?);
                    return Ok(LearningPreparationStep::Canonical(
                        self.canonical.as_ref().ok_or(ExecutionError::Invariant)?,
                    ));
                }
                Phase::Discover => {
                    let slice = self.slices.as_mut().ok_or(ExecutionError::Invariant)?.next(
                        self.history.as_ref().ok_or(ExecutionError::Invariant)?,
                        self.candidates.len(),
                    );
                    let Some(slice) = slice else {
                        self.prepare_lengths(core.state)?;
                        self.phase = Phase::Matches;
                        continue;
                    };
                    if self.candidates.iter().any(|prior| prior.indices == slice.indices) {
                        crate::runtime::ae_add(5,1);
                        if crate::runtime::ae_get(0)==4 { continue; }
                    }
                    let Some(normalized) =
                        self.normalized(core.state, &slice.indices, slice.incomplete)?
                    else {
                        continue;
                    };
                    let binding = self.binding(core)?;
                    self.canonical = Some(CanonicalJsonRequest::prepare(
                        binding,
                        &normalized.shape,
                        &self.budget,
                    )?);
                    self.normalized = Some(normalized);
                    crate::runtime::ae_add(6,1);
                    self.pending_slice = Some(slice);
                    self.phase = Phase::Signature;
                }
                Phase::Signature | Phase::MatchSignature => {
                    crate::runtime::ae_add(7,1);
                    return Ok(LearningPreparationStep::Canonical(
                        self.canonical.as_ref().ok_or(ExecutionError::Invariant)?,
                    ));
                }
                Phase::Matches => {
                    if self.match_candidate >= self.candidates.len() {
                        self.phase = Phase::Descriptions;
                        continue;
                    }
                    let Some(&length) = self.lengths.get(self.match_length) else {
                        self.match_candidate += 1;
                        self.match_length = 0;
                        self.match_start = 0;
                        continue;
                    };
                    if self.match_start + length
                        > self.candidates[self.match_candidate].occurrence_ids.len()
                    {
                        self.match_length += 1;
                        self.match_start = 0;
                        continue;
                    }
                    if self
                        .match_work
                        .checked_add(length)
                        .ok_or(ExecutionError::Capacity)? as u64
                        > core.state.activity.limits.visits
                    {
                        self.candidates[self.match_candidate].matching_deferred = true;
                        self.match_length += 1;
                        self.match_start = 0;
                        continue;
                    }
                    self.match_work += length;
                    let ids = &self.candidates[self.match_candidate].occurrence_ids
                        [self.match_start..self.match_start + length];
                    let _slots = self.budget.reserve(
                        ids.len()
                            .checked_mul(size_of::<usize>())
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    let indices = ids
                        .iter()
                        .map(|id| self.history()?.index(id).ok_or(ExecutionError::Invariant))
                        .collect::<Result<Vec<_>, _>>()?;
                    let Some(normalized) = self.normalized(core.state, &indices, false)? else {
                        self.match_start += 1;
                        continue;
                    };
                    let binding = self.binding(core)?;
                    self.canonical = Some(CanonicalJsonRequest::prepare(
                        binding,
                        &normalized.shape,
                        &self.budget,
                    )?);
                    self.normalized = Some(normalized);
                    self.phase = Phase::MatchSignature;
                }
                Phase::Descriptions => {
                    if self.format.is_none() {
                        let _slots = self.budget.reserve(
                            self.candidates
                                .iter()
                                .map(|c| {
                                    c.indices.len() * size_of::<DescriptionEntry<'_>>()
                                        + c.other_evidence.len() * size_of::<&ActivityView>()
                                        + size_of::<DescriptionRead<'_>>()
                                })
                                .sum(),
                        )?;
                        let history = self.history()?;
                        let entries = self
                            .candidates
                            .iter()
                            .map(|c| DescriptionRead {
                                name: c
                                    .method
                                    .get("name")
                                    .and_then(SqlCell::as_text)
                                    .expect("constructed method name"),
                                entries: c
                                    .indices
                                    .iter()
                                    .map(|&at| {
                                        let e = &history.rows[at].entry;
                                        DescriptionEntry {
                                            parent_id: e.parent_id.as_deref(),
                                            parent_name: e.parent_name.as_ref(),
                                            view: &e.view,
                                        }
                                    })
                                    .collect(),
                                incomplete: c.incomplete,
                                failures: c
                                    .other_evidence
                                    .iter()
                                    .filter_map(|id| history.entry(id).map(|r| &r.entry.view))
                                    .collect(),
                            })
                            .collect::<Vec<_>>();
                        let binding = GeometryBinding::new(
                            self.key,
                            core.state.geometry_revision(),
                            core.journal.next_provider_serial()?,
                        );
                        self.format = Some(LearningFormatRequest::descriptions(
                            binding,
                            core.state,
                            entries,
                            &self.budget,
                        )?);
                    }
                    return Ok(LearningPreparationStep::Format(
                        self.format.as_ref().ok_or(ExecutionError::Invariant)?,
                    ));
                }
                Phase::Context => {
                    return Ok(LearningPreparationStep::Context(LearningReadContext {
                        history: self.history.take().ok_or(ExecutionError::Invariant)?,
                        names: self.names.take().ok_or(ExecutionError::Invariant)?,
                        manifest: self.manifest.take(),
                        storage: self.storage.take().ok_or(ExecutionError::Invariant)?,
                    }));
                }
                Phase::Complete => {
                    let checkpoint = core.journal.checkpoint(core.state)?;
                    let retained = (|| {
                        let mut blocked = false;
                        for candidate in &self.candidates {
                            if matches!(
                                super::retention::retain(
                                    core,
                                    self.history()?,
                                    candidate,
                                    &self.budget,
                                )?,
                                super::retention::Retention::AtCapacity
                            ) {
                                blocked = true;
                            }
                        }
                        Ok::<_, ExecutionError>(blocked)
                    })();
                    core.journal.rollback_to(core.state, checkpoint)?;
                    let blocked = retained?;
                    let history = self.history.take().ok_or(ExecutionError::Invariant)?;
                    let slices = self.slices.take().ok_or(ExecutionError::Invariant)?;
                    let _set = self.budget.reserve(
                        map_storage::<&str, ()>(
                            core.state
                                .activity
                                .learning
                                .get(&history.actor)
                                .map_or(0, |c| c.assessed.len())
                                + self.candidates.len(),
                        )
                        .ok_or(ExecutionError::Capacity)?,
                    )?;
                    let mut assessed: IndexSet<&str> = core
                        .state
                        .activity
                        .learning
                        .get(&history.actor)
                        .into_iter()
                        .flat_map(|c| c.assessed.iter().map(String::as_str))
                        .collect();
                    for candidate in &self.candidates {
                        assessed.insert(candidate.signature());
                    }
                    let capacity_blocked = blocked
                        || assessed.len() as u64 > core.state.activity.limits.assessed
                        || crate::encoding::json_record_len(&assessed)
                            .map_err(|_| ExecutionError::Invariant)?
                            as u64
                            > core.state.activity.limits.assessment_bytes;
                    drop(assessed);
                    let mut storage = self.storage.take().ok_or(ExecutionError::Invariant)?;
                    let visited = slices.visited();
                    storage.merge(slices.storage)?;
                    storage.resize(
                        storage
                            .bytes()
                            .checked_add(
                                size_of::<PreparedActivityLearning>() + 2 * size_of::<usize>(),
                            )
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    return Ok(LearningPreparationStep::Complete(Arc::new(
                        PreparedActivityLearning {
                            _held: if crate::runtime::ae_get(0)==1 {self.names.take().zip(self.manifest.take())}else{None},
                            history,
                            candidates: std::mem::take(&mut self.candidates),
                            visited,
                            incomplete: slices.incomplete,
                            examined: slices.examined,
                            more: slices.more,
                            match_work: self.match_work,
                            capacity_blocked,
                            _storage: storage,
                        },
                    )));
                }
            }
        }
    }
    fn failures(
        &self,
        candidate: &mut LearningCandidate,
        state: &crate::simulation::SimulationState,
    ) -> Result<(), ExecutionError> {
        fn target(command: &crate::commands::NativeCommand) -> Option<&str> {
            use crate::commands::NativeCommand::*;
            match command {
                Gather { target_id, .. } | TendFire { target_id, .. } => Some(target_id),
                Cook { heat_id, .. } => Some(heat_id),
                _ => None,
            }
        }
        let history = self.history()?;
        let start = history.rows.len().saturating_sub(
            usize::try_from(state.activity.limits.visits).map_err(|_| ExecutionError::Capacity)?,
        );
        let mut failures = Vec::new();
        let _slots = self
            .budget
            .reserve(history.rows.len() * size_of::<usize>())?;
        for (at, row) in history.rows.iter().enumerate().skip(start) {
            if row.denied
                || row.entry.revoked == Some(true)
                || candidate.indices.contains(&at)
                || row.entry.actor_id != history.actor
                || !state
                    .activity
                    .language
                    .permits_replay(row.entry.command.kind())
            {
                continue;
            }
            if row
                .entry
                .outcome
                .as_ref()
                .is_some_and(|o| !o.ok || state.activity.language.failure_codes.contains(&o.code))
                && target(&row.entry.command).is_some_and(|id| {
                    candidate
                        .indices
                        .iter()
                        .any(|&at| target(&history.rows[at].entry.command) == Some(id))
                })
            {
                failures.push(at);
            }
        }
        let failures = &failures[failures.len().saturating_sub(8)..];
        candidate.reserve(
            failures
                .iter()
                .map(|&at| history.rows[at].entry.id.len() + size_of::<String>())
                .sum(),
        )?;
        candidate.other_evidence = failures
            .iter()
            .map(|&at| history.rows[at].entry.id.clone())
            .collect();
        Ok(())
    }
    fn prepare_lengths(
        &mut self,
        state: &crate::simulation::SimulationState,
    ) -> Result<(), ExecutionError> {
        let actor = self.history()?.actor.as_str();
        let Some(owner) = state.activity.library.acquisitions.get(actor) else {
            return Ok(());
        };
        self.reserve(owner.len() * size_of::<usize>())?;
        for (id, acquisition) in owner {
            if !super::read::has_support(acquisition) {
                continue;
            }
            let Some(method) = state.activity.library.methods.get(id) else {
                return Err(ExecutionError::Invariant);
            };
            if let Some(children) = method
                .body()
                .get("root")
                .filter(|r| r.get("kind").and_then(SqlCell::as_str) == Some("sequence"))
                .and_then(|r| r.get("children"))
                .and_then(SqlCell::as_array)
            {
                if children.len() >= 2
                    && children
                        .iter()
                        .all(|c| c.get("kind").and_then(SqlCell::as_str) == Some("invoke"))
                    && !self.lengths.contains(&children.len())
                {
                    self.lengths.push(children.len());
                }
            }
        }
        Ok(())
    }
}
