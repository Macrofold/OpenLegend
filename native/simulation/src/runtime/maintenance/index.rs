//! Independent exact personal sources for embedding an NPC's own recollections.

use super::{witness::ConsolidationWatch, *};
use crate::{
    capture::{NpcHistoricalScope, NpcSourceSelection},
    encoding::{json_record, json_record_len},
    experience::{PersonalSourceKind, consolidation::consolidation_reading},
    text::JsText,
};

pub struct RuntimeMemoryIndex {
    scope: Arc<NpcHistoricalScope>,
    selected: Option<NpcSourceSelection>,
    candidate: Option<CandidateKey>,
    summary_prefix: String,
    maximum_text: usize,
    maximum_request: usize,
    texts: Vec<String>,
    ordinals: Vec<usize>,
    witness: Option<ConsolidationWatch>,
    _selection: ByteReservation,
    custody: ByteReservation,
}

impl RuntimeMemoryIndex {
    pub fn texts(&self) -> &[String] {
        &self.texts
    }

    pub fn ordinals(&self) -> &[usize] {
        &self.ordinals
    }

    pub fn actor_id(&self) -> &str {
        &self.scope.actor_id
    }

    pub fn accepted_cut(&self) -> u64 {
        self.scope.accepted_cut
    }

    /// Fast exact-source observation during a store write. The operation's
    /// world/actor scope and disclosure lease are checked separately.
    pub fn sources_current(&self) -> bool {
        self.witness
            .as_ref()
            .is_some_and(ConsolidationWatch::current)
    }
}

impl NativeWorldSession {
    pub fn prepare_memory_index(
        &mut self,
        world: &str,
        generation: &str,
        actor: &str,
        selected: NpcSourceSelection,
        selection: ByteReservation,
        summary_prefix: String,
        [maximum_text, maximum_request]: [usize; 2],
    ) -> Result<RuntimeMemoryIndex, RuntimeError> {
        let state = &self.session.accepted().map_err(failure)?.state;
        if state.physical.header.id != world
            || state.generation != generation
            || self.clock()?.paused
            || !self.npc_schedule_enrolled(actor)?
            || !self.budget.owns(&selection)
            || selected.personal.is_empty()
            || !selected.receipts.is_empty()
            || selected.consolidation_job.is_some()
            || selected
                .personal
                .iter()
                .any(|source| source.through.is_some())
        {
            return Err(failure("memory indexing authority changed"));
        }
        let serial = self
            .next_read_serial
            .checked_add(1)
            .filter(|serial| *serial <= crate::identity::MAX_SAFE_INTEGER)
            .ok_or_else(|| failure("read identity exhausted"))?;
        let custody = self
            .budget
            .reserve(std::mem::size_of::<RuntimeMemoryIndex>() + summary_prefix.capacity())?;
        let scope = NpcHistoricalScope::capture_personal(state, actor, serial, &self.budget)
            .map_err(failure)?;
        self.next_read_serial = serial;
        Ok(RuntimeMemoryIndex {
            scope: Arc::new(scope),
            selected: Some(selected),
            candidate: None,
            summary_prefix,
            maximum_text,
            maximum_request,
            texts: Vec::new(),
            ordinals: Vec::new(),
            witness: None,
            _selection: selection,
            custody,
        })
    }

    pub fn begin_memory_index(
        &mut self,
        read: &mut RuntimeMemoryIndex,
    ) -> Result<CandidateKey, RuntimeError> {
        let selected = read
            .selected
            .take()
            .ok_or_else(|| failure("memory indexing is active"))?;
        let key = self
            .session
            .begin_npc_sources(read.scope.clone(), selected)
            .map_err(failure)?;
        read.candidate = Some(key);
        Ok(key)
    }

    pub fn step_memory_index(
        &mut self,
        read: &mut RuntimeMemoryIndex,
        key: CandidateKey,
        answer: Option<(&RuntimeProvider, RuntimeProviderInput)>,
    ) -> Result<RuntimeNpcPreparationStep, RuntimeError> {
        if read.candidate != Some(key) || !self.session.is_npc_sources(key) {
            return Err(failure("memory indexing source read is stale"));
        }
        let answer = provider_response(answer, &self.budget)?;
        let step = self
            .session
            .step(
                key,
                answer,
                crate::experience::HistorySettings {
                    policy_id: &self.history_policy_id,
                    policy_revision: self.history_policy_revision,
                },
            )
            .map_err(failure)?;
        Ok(match step {
            SessionStep::Continue => RuntimeNpcPreparationStep::Continue,
            SessionStep::Question(question) => {
                RuntimeNpcPreparationStep::Provider(self.prepare_provider(key, question)?)
            }
            SessionStep::NpcSources(sources) => {
                read.candidate = None;
                if !sources.unavailable_personal.is_empty()
                    || sources.personal.is_empty()
                    || sources.personal.iter().enumerate().any(|(index, source)| {
                        source.selection != index || source.current_record().is_none()
                    })
                {
                    return Err(failure("memory indexing source changed"));
                }
                if self.consolidation_watches.is_none() {
                    self.consolidation_watches =
                        Some(witness::ConsolidationWatches::new(&self.budget)?);
                }
                let state = &self.session.accepted().map_err(failure)?.state;
                let records = sources.personal.iter().map(|source| {
                    source
                        .current_record()
                        .expect("checked current source")
                        .as_ref()
                });
                read.custody.resize(
                    read.custody
                        .bytes()
                        .checked_add(
                            records
                                .len()
                                .checked_mul(
                                    std::mem::size_of::<String>() + std::mem::size_of::<usize>(),
                                )
                                .ok_or_else(|| failure("capacity"))?,
                        )
                        .ok_or_else(|| failure("capacity"))?,
                )?;
                read.texts = Vec::with_capacity(records.len());
                read.ordinals = Vec::with_capacity(records.len());
                let mut wire_bytes = 2_usize;
                for (ordinal, record) in records.enumerate() {
                    let header = record.header();
                    let (mut text, mut text_custody) =
                        consolidation_reading(record, &self.budget).map_err(failure)?;
                    let _decode = self.budget.reserve(
                        crate::experience::encoded_body_bound(record.payload()).map_err(failure)?,
                    )?;
                    let source = match header.reference.kind {
                        PersonalSourceKind::Awareness => {
                            #[derive(Deserialize)]
                            struct Body<'a> {
                                modality: &'a str,
                            }
                            let body: Body<'_> =
                                serde_json::from_str(record.payload()).map_err(failure)?;
                            Some(body.modality)
                        }
                        PersonalSourceKind::Memory => header.source.as_deref(),
                        PersonalSourceKind::Summary => Some("inferred"),
                    };
                    #[derive(serde::Serialize)]
                    #[serde(rename_all = "camelCase")]
                    struct Embedding<'a> {
                        kind: &'a str,
                        #[serde(skip_serializing_if = "Option::is_none")]
                        source: Option<&'a str>,
                        #[serde(skip_serializing_if = "Option::is_none")]
                        event_type: Option<&'a str>,
                        text: &'a JsText,
                    }
                    let kind = match header.reference.kind {
                        PersonalSourceKind::Awareness => "episode",
                        PersonalSourceKind::Summary => {
                            let bytes = text
                                .storage_bytes()
                                .checked_add(read.summary_prefix.len())
                                .and_then(|n| n.checked_mul(4))
                                .ok_or_else(|| failure("capacity"))?;
                            text_custody.resize(bytes)?;
                            let mut prefixed = JsText::from(read.summary_prefix.as_str());
                            prefixed.push_text(&text);
                            text = prefixed;
                            "reflection"
                        }
                        PersonalSourceKind::Memory => header
                            .record_kind
                            .as_deref()
                            .ok_or_else(|| failure("memory kind unavailable"))?,
                    };
                    let public = Embedding {
                        kind,
                        source,
                        event_type: header.event_type.as_deref(),
                        text: &text,
                    };
                    let length = json_record_len(&public).map_err(failure)?;
                    if length > read.maximum_text {
                        continue;
                    }
                    let previous = read.custody.bytes();
                    read.custody.resize(
                        previous
                            .checked_add(length.checked_mul(2).ok_or_else(|| failure("capacity"))?)
                            .ok_or_else(|| failure("capacity"))?,
                    )?;
                    let encoded = json_record(&public).map_err(failure)?;
                    wire_bytes = wire_bytes
                        .checked_add(json_record_len(&encoded).map_err(failure)?)
                        .and_then(|bytes| bytes.checked_add(usize::from(!read.texts.is_empty())))
                        .ok_or_else(|| failure("capacity"))?;
                    if wire_bytes > read.maximum_request {
                        read.custody.resize(previous)?;
                        break;
                    }
                    read.custody.resize(
                        previous
                            .checked_add(encoded.capacity())
                            .ok_or_else(|| failure("capacity"))?,
                    )?;
                    read.texts.push(encoded);
                    read.ordinals.push(ordinal);
                }
                if !read.ordinals.is_empty() {
                    let offered = read.ordinals.iter().map(|&ordinal| {
                        sources.personal[ordinal]
                            .current_record()
                            .expect("checked current source")
                            .as_ref()
                    });
                    read.witness = Some(
                        self.consolidation_watches
                            .as_ref()
                            .expect("created source registry")
                            .watch(offered, &state.installed.schema, &self.budget)?,
                    );
                }
                RuntimeNpcPreparationStep::Complete
            }
            _ => return Err(failure("memory index read produced effects")),
        })
    }

    pub fn memory_index_publication(
        &self,
        read: &RuntimeMemoryIndex,
    ) -> Result<Option<RuntimeMaintenancePublication>, RuntimeError> {
        let state = &self.session.publication_read().map_err(failure)?.state;
        if self.clock()?.paused
            || !read.scope.still_permitted(state)
            || !self.npc_schedule_enrolled(read.actor_id())?
            || !read
                .witness
                .as_ref()
                .is_some_and(ConsolidationWatch::current)
        {
            return Ok(None);
        }
        let storage = self
            .budget
            .reserve(std::mem::size_of::<RuntimeMaintenancePublication>())?;
        let fence = self.session.fence();
        let lease = fence.begin_publication().map_err(failure)?;
        Ok(Some(RuntimeMaintenancePublication {
            _lease: lease,
            fence,
            _storage: storage,
        }))
    }
}

// Method indexing shares the provider and queue with memories, but its
// permission proof is an acquired method rather than a personal-source row.
pub struct RuntimeMethodIndex {
    scope: NpcHistoricalScope,
    candidates: Vec<Arc<crate::activity::LearnedMethodCandidate>>,
    texts: Vec<String>,
    acquisition_rows: Vec<String>,
    limits: [usize; 2],
    validity: std::sync::atomic::AtomicU8,
    _custody: ByteReservation,
}

#[repr(u8)]
enum MethodIndexValidity {
    Current,
    NeedsRevalidation,
    Closed,
}

impl RuntimeMethodIndex {
    pub fn actor_id(&self) -> &str {
        &self.scope.actor_id
    }

    pub fn accepted_cut(&self) -> u64 {
        self.scope.accepted_cut
    }

    pub fn candidates(&self) -> &[Arc<crate::activity::LearnedMethodCandidate>] {
        &self.candidates
    }

    pub fn texts(&self) -> &[String] {
        &self.texts
    }

    pub fn sources_current(&self) -> bool {
        self.validity.load(Ordering::Acquire) == MethodIndexValidity::Current as u8
    }

    pub(in crate::runtime) fn can_refresh(&self) -> bool {
        self.validity.load(Ordering::Acquire) != MethodIndexValidity::Closed as u8
    }

    /// Inspect only accepted changes while this exact batch is awaiting the
    /// provider or SQL publication. Ordinary motion and memory writes cannot
    /// invalidate a method proof. A relevant source or definition change
    /// rechecks the held proofs against the new accepted state.
    pub(in crate::runtime) fn observe(
        &self,
        changes: &crate::records::ChangedRows,
        state: &crate::simulation::SimulationState,
        budget: &ByteBudget,
    ) {
        if !self.can_refresh() {
            return;
        }
        let actor = self.actor_id();
        let enrolled = state.physical.entities.get(actor).is_some_and(|entity| {
            entity.has_memory()
                && entity.actor.as_ref().is_some_and(|actor| actor.alive && actor.controller == "npc")
        }) && state.minds.minds.as_ref().is_some_and(|minds| minds.contains_key(actor));
        if state.physical.header.paused || self.scope.continuity_refusal(state).is_some() || !enrolled {
            self.validity
                .store(MethodIndexValidity::Closed as u8, Ordering::Release);
            return;
        }
        if !self.sources_current() {
            return;
        }
        if !self.scope.privacy_current(state) {
            self.validity.store(
                MethodIndexValidity::NeedsRevalidation as u8,
                Ordering::Release,
            );
            return;
        }
        let definition_changed = ["world_manifest", "definition_items", "definition_recipes"]
            .into_iter()
            .any(|table| changes.writes.contains_key(table) || changes.deletes.contains_key(table));
        let acquisition_changed = changes.writes.get("activity_acquisitions")
            .into_iter().flatten().any(|row| self.acquisition_rows.contains(&row.id))
            || changes.deletes.get("activity_acquisitions")
                .into_iter().flatten().any(|id| self.acquisition_rows.contains(id));
        // Immutable method definitions ordinarily have no replacements. A
        // definition write may still change the meaning bound by this proof.
        let method_changed = changes.writes.contains_key("activity_methods")
            || changes.deletes.contains_key("activity_methods");
        if (definition_changed || acquisition_changed || method_changed)
            && !crate::activity::learned_sources_current(
                state,
                actor,
                self.candidates.iter().map(|candidate| &candidate.source),
                budget,
            ).unwrap_or(false)
        {
            self.validity.store(
                MethodIndexValidity::NeedsRevalidation as u8,
                Ordering::Release,
            );
        }
    }
}

impl NativeWorldSession {
    /// Capture one current bounded personal method library. For a queue
    /// reconciliation retain just the eligible identities/proofs; for a batch
    /// also encode the requested meanings and fit the whole actual wire input.
    pub fn capture_method_index(
        &self,
        world: &str,
        generation: &str,
        actor: &str,
        selected: Option<&[crate::activity::LearnedMethodRef]>,
        [maximum_text, maximum_request]: [usize; 2],
    ) -> Result<Option<Arc<RuntimeMethodIndex>>, RuntimeError> {
        let state = &self.session.accepted().map_err(failure)?.state;
        if state.physical.header.id != world || state.generation != generation {
            return Err(failure("method indexing scope changed"));
        }
        if self.clock()?.paused {
            return Err(failure("method indexing paused"));
        }
        if !self.npc_schedule_enrolled(actor)? {
            return Ok(None);
        }
        let scope = NpcHistoricalScope::capture_recent(state, actor, 0, &self.budget).map_err(failure)?;
        let collection = crate::activity::capture_learned_methods(state, actor, selected, &self.budget)
            .map_err(failure)?;
        if collection.incomplete {
            return Err(failure("method indexing library exceeds native read capacity"));
        }
        let mut custody = self.budget.reserve(
            std::mem::size_of::<RuntimeMethodIndex>() + 2 * std::mem::size_of::<usize>()
                + collection.candidates.len()
                    * (std::mem::size_of::<Arc<crate::activity::LearnedMethodCandidate>>()
                        + std::mem::size_of::<String>()),
        )?;
        let mut candidates = Vec::with_capacity(collection.candidates.len());
        let mut texts = Vec::with_capacity(collection.candidates.len());
        let mut wire = 2_usize;
        for candidate in &collection.candidates {
            let length = json_record_len(&candidate.description).map_err(failure)?;
            if length > maximum_text {
                continue;
            }
            if selected.is_some() {
                let previous = custody.bytes();
                custody.resize(previous.checked_add(length.checked_mul(2).ok_or_else(|| failure("capacity"))?)
                    .ok_or_else(|| failure("capacity"))?)?;
                let text = json_record(&candidate.description).map_err(failure)?;
                let through = wire.checked_add(json_record_len(&text).map_err(failure)?)
                    .and_then(|n| n.checked_add(usize::from(!texts.is_empty())))
                    .ok_or_else(|| failure("capacity"))?;
                if through > maximum_request {
                    custody.resize(previous)?;
                    continue;
                }
                wire = through;
                custody.resize(previous.checked_add(text.capacity()).ok_or_else(|| failure("capacity"))?)?;
                texts.push(text);
            }
            candidates.push(candidate.clone());
        }
        // Only a dispatch batch owns the watcher. Queue reconciliation is an
        // ordinary read and cannot replace an in-flight publication proof.
        let mut acquisition_rows = Vec::new();
        if selected.is_some() && !candidates.is_empty() {
            let bytes = candidates.iter().try_fold(
                candidates.len() * std::mem::size_of::<String>(),
                |bytes, candidate| {
                    let path = ["world", "actionExperience", "acquisitions", actor, candidate.reference.method.as_str()];
                    json_record_len(&path).ok()
                        .and_then(|length| bytes.checked_add(length.checked_mul(2)?))
                },
            ).ok_or_else(|| failure("capacity"))?;
            custody.resize(custody.bytes().checked_add(bytes).ok_or_else(|| failure("capacity"))?)?;
            acquisition_rows = Vec::with_capacity(candidates.len());
            for candidate in &candidates {
                acquisition_rows.push(json_record(&[
                    "world", "actionExperience", "acquisitions", actor, candidate.reference.method.as_str(),
                ]).map_err(failure)?);
            }
        }
        let read = Arc::new(RuntimeMethodIndex {
            scope,
            candidates,
            texts,
            acquisition_rows,
            limits: [maximum_text, maximum_request],
            validity: std::sync::atomic::AtomicU8::new(MethodIndexValidity::Current as u8),
            _custody: custody,
        });
        if selected.is_some() && !read.candidates.is_empty() {
            let slot = self.method_index_watch.get_or_init(|| std::sync::Mutex::new(Weak::new()));
            *slot.lock().unwrap_or_else(|error| error.into_inner()) = Arc::downgrade(&read);
        }
        Ok(Some(read))
    }

    /// A settled embedding batch can keep its surviving exact meanings after
    /// a privacy or source edit. An invalidated read remains invalid; capture
    /// only the original purchased references under a fresh historical scope
    /// and watcher. Crossing a pause or observer continuity boundary refuses
    /// even fresh capture of this batch.
    pub fn refresh_method_index(
        &self,
        read: &Arc<RuntimeMethodIndex>,
    ) -> Result<Option<Arc<RuntimeMethodIndex>>, RuntimeError> {
        let state = &self.session.accepted().map_err(failure)?.state;
        if read.texts.is_empty()
            || !read.can_refresh()
            || self.clock()?.paused
            || read.scope.continuity_refusal(state).is_some()
            || !self.npc_schedule_enrolled(read.actor_id())?
        {
            return Ok(None);
        }
        if read.sources_current() && read.scope.privacy_current(state) {
            return Ok(Some(read.clone()));
        }
        let bytes = read.candidates.iter().try_fold(
            read.candidates.len() * std::mem::size_of::<crate::activity::LearnedMethodRef>(),
            |bytes, candidate| {
                bytes.checked_add(candidate.reference.method.len())?
                    .checked_add(candidate.reference.revision.len())
            },
        ).ok_or(CapacityError)?;
        let _selection = self.budget.reserve(bytes)?;
        let references = read.candidates.iter()
            .map(|candidate| candidate.reference.clone())
            .collect::<Vec<_>>();
        let refreshed = self.capture_method_index(
            &read.scope.world_id,
            &read.scope.generation,
            read.actor_id(),
            Some(&references),
            read.limits,
        )?;
        Ok(refreshed.filter(|fresh| !fresh.candidates.is_empty()))
    }

    /// Check all disclosed meanings and their individual acquisition evidence
    /// again against a current publication cut, including the actor's life and
    /// privacy revision. Physical feasibility has no place in indexing.
    pub fn method_index_publication(
        &self,
        read: &RuntimeMethodIndex,
    ) -> Result<Option<RuntimeMaintenancePublication>, RuntimeError> {
        let state = &self.session.publication_read().map_err(failure)?.state;
        if self.clock()?.paused
            || !read.sources_current()
            || !read.scope.still_permitted(state)
            || !self.npc_schedule_enrolled(read.actor_id())?
        {
            return Ok(None);
        }
        if !crate::activity::learned_sources_current(
            state,
            read.actor_id(),
            read.candidates.iter().map(|candidate| &candidate.source),
            &self.budget,
        ).map_err(failure)? {
            return Ok(None);
        }
        let storage = self.budget.reserve(std::mem::size_of::<RuntimeMaintenancePublication>())?;
        Ok(Some(RuntimeMaintenancePublication::admit(self.session.fence(), storage)?))
    }
}
