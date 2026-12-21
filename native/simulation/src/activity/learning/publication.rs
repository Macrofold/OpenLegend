//! A genuine held batch may record dispatch and later publish judgments. Fresh
//! scoped sources are checked at each publication; model JSON supplies no proof.
use super::cursor::{
    LearningPreparationAnswer, LearningPreparationCursor, LearningPreparationStep,
    LearningReadContext, PreparedActivityLearning,
};
use super::discovery::GroupingRead;
use super::format::{LearningFormatAnswer, LearningFormatRequest};
use super::history::{LearningHistoryAnswer, LearningHistoryCursor, LearningHistoryRequest};
use super::normalize::{NormalizationRead, current_preparation_for_learning};
use crate::commands::Outcome;
use crate::execution::{CoreMutation, ExecutionError};
use crate::host::retained_size::{HeapBytes, map_storage};
use crate::host::{ByteBudget, ByteReservation, CandidateKey};
use crate::language::{CanonicalJsonAnswer, CanonicalJsonRequest};
use crate::records::SqlCell;
use serde::Deserialize;
use std::{mem::size_of, sync::Arc};

#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum LearningJudgment {
    Retain,
    Decline,
    Uncertain,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct LearningPublicationRequest {
    pub judgments: Vec<LearningJudgment>,
    pub dispatched: bool,
    #[serde(skip)]
    pub protected: bool,
}
impl LearningPublicationRequest {
    fn requires_proof(&self, index: usize) -> bool {
        self.dispatched || matches!(self.judgments.get(index), Some(LearningJudgment::Retain))
    }
}
pub(crate) enum LearningPublicationAnswer {
    History(LearningHistoryAnswer),
    Format(LearningFormatAnswer),
    Canonical(CanonicalJsonAnswer),
}
pub(crate) enum LearningPublicationStep<'a> {
    History(&'a LearningHistoryRequest),
    Format(&'a Arc<LearningFormatRequest>),
    Canonical(&'a CanonicalJsonRequest),
    Complete(CompletedActivityLearning),
}
pub(crate) struct CompletedActivityLearning {
    pub outcome: Outcome,
    pub protected: bool,
    _storage: ByteReservation,
}
pub(crate) struct LearningPublicationCursor {
    batch: Arc<PreparedActivityLearning>,
    admission: Option<(
        Arc<crate::capture::maintenance::MaintenanceCapture>,
        crate::capture::maintenance::MaintenanceAdmission,
    )>,
    request: LearningPublicationRequest,
    history: Option<LearningHistoryCursor>,
    context: Option<LearningPreparationCursor>,
    key: CandidateKey,
    budget: ByteBudget,
    eligible: bool,
    done: bool,
    storage: ByteReservation,
}
impl LearningPublicationCursor {
    pub(crate) fn new(
        core: &mut CoreMutation<'_>,
        batch: Arc<PreparedActivityLearning>,
        request: LearningPublicationRequest,
        admission: Option<(
            Arc<crate::capture::maintenance::MaintenanceCapture>,
            crate::capture::maintenance::MaintenanceAdmission,
        )>,
        key: CandidateKey,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        if let Some((read, expected)) = &admission {
            if !read.current(core.state, expected)? {
                return Err(ExecutionError::InvalidCheckpoint);
            }
        }
        let bytes = size_of::<Self>()
            .checked_add(
                request
                    .judgments
                    .capacity()
                    .checked_mul(size_of::<LearningJudgment>())
                    .ok_or(ExecutionError::Capacity)?,
            )
            .and_then(|n| n.checked_add(batch.history.rows.len() * size_of::<String>()))
            .and_then(|n| {
                n.checked_add(
                    batch
                        .history
                        .rows
                        .iter()
                        .map(|r| r.entry.id.len())
                        .sum::<usize>(),
                )
            })
            .ok_or(ExecutionError::Capacity)?;
        let storage = budget.reserve(bytes)?;
        let eligible = !batch.capacity_blocked
            && !core.state.physical.header.paused
            && core.state.generation == batch.history.generation
            && core.state.physical.header.id == batch.history.world
            && core
                .state
                .physical
                .entities
                .get(&batch.history.actor)
                .and_then(|e| e.actor.as_ref())
                .is_some_and(|a| a.alive && a.physical_life.unwrap_or(0) == batch.history.life);
        let history = if eligible {
            Some(LearningHistoryCursor::selected(
                core,
                &batch.history.actor,
                batch.history.rows.iter().map(|r| r.entry.id.clone()),
                key,
                budget,
            )?)
        } else {
            None
        };
        Ok(Self {
            batch,
            admission,
            request,
            history,
            context: None,
            key,
            budget: budget.clone(),
            eligible,
            done: false,
            storage,
        })
    }
    pub(crate) fn step<'a>(
        &'a mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<LearningPublicationAnswer>,
    ) -> Result<LearningPublicationStep<'a>, ExecutionError> {
        if self.done {
            return Err(ExecutionError::InvalidCheckpoint);
        }
        let mut child_answer = None;
        if let Some(answer) = answer {
            if let Some(history) = self.history.as_mut() {
                let LearningPublicationAnswer::History(answer) = answer else {
                    return Err(ExecutionError::InvalidCheckpoint);
                };
                history.answer(core.state, answer, &self.budget)?;
            } else {
                child_answer = Some(match answer {
                    LearningPublicationAnswer::History(a) => LearningPreparationAnswer::History(a),
                    LearningPublicationAnswer::Format(a) => LearningPreparationAnswer::Format(a),
                    LearningPublicationAnswer::Canonical(a) => {
                        LearningPreparationAnswer::Canonical(a)
                    }
                });
            }
        }
        if !self.eligible {
            return self.complete(false);
        }
        if let Some(history) = self.history.as_mut() {
            if history.request(core, &self.budget)?.is_some() {
                return Ok(LearningPublicationStep::History(
                    self.history
                        .as_mut()
                        .ok_or(ExecutionError::Invariant)?
                        .request(core, &self.budget)?
                        .ok_or(ExecutionError::Invariant)?,
                ));
            }
            let history = self
                .history
                .take()
                .ok_or(ExecutionError::Invariant)?
                .finish()?;
            self.context = Some(LearningPreparationCursor::from_history(
                core,
                history,
                (0..self.batch.candidates.len()).any(|at| self.request.requires_proof(at)),
                self.key,
                &self.budget,
            )?);
        }
        match self
            .context
            .as_mut()
            .ok_or(ExecutionError::Invariant)?
            .step(core, child_answer)?
        {
            LearningPreparationStep::History(q) => Ok(LearningPublicationStep::History(q)),
            LearningPreparationStep::Format(q) => Ok(LearningPublicationStep::Format(q)),
            LearningPreparationStep::Canonical(q) => Ok(LearningPublicationStep::Canonical(q)),
            LearningPreparationStep::Complete(_) => Err(ExecutionError::Invariant),
            LearningPreparationStep::Context(context) => {
                if let Some((read, expected)) = &self.admission {
                    if !read.current(core.state, expected)? {
                        return Err(ExecutionError::InvalidCheckpoint);
                    }
                }
                let published =
                    Self::publish(&self.batch, &self.request, &self.budget, core, context)?;
                self.done = true;
                Ok(LearningPublicationStep::Complete(Self::completion(
                    published,
                    self.request.protected,
                    &self.budget,
                )?))
            }
        }
    }
    fn complete(&mut self, ok: bool) -> Result<LearningPublicationStep<'_>, ExecutionError> {
        self.done = true;
        Ok(LearningPublicationStep::Complete(Self::completion(
            ok,
            self.request.protected,
            &self.budget,
        )?))
    }
    fn completion(
        ok: bool,
        protected: bool,
        budget: &ByteBudget,
    ) -> Result<CompletedActivityLearning, ExecutionError> {
        let storage =
            budget.reserve(size_of::<CompletedActivityLearning>() + "activity-learning".len())?;
        Ok(CompletedActivityLearning {
            outcome: Outcome {
                ok,
                code: "activity-learning".to_owned(),
                message: "".into(),
                spent: None,
                outputs: None,
                recipe_id: None,
                item_id: None,
                entity_id: None,
                goal_id: None,
                plan_id: None,
                action_id: None,
            },
            protected,
            _storage: storage,
        })
    }
    fn publish(
        batch: &PreparedActivityLearning,
        request: &LearningPublicationRequest,
        budget: &ByteBudget,
        core: &mut CoreMutation<'_>,
        context: LearningReadContext,
    ) -> Result<bool, ExecutionError> {
        let actor = batch.history.actor.as_str();
        for candidate in &batch.candidates {
            for id in candidate
                .occurrence_ids
                .iter()
                .chain(&candidate.other_evidence)
            {
                let Some(row) = context.history.entry(id) else {
                    return Ok(false);
                };
                if row.entry.actor_id != actor
                    || row.entry.revoked == Some(true)
                    || row.denied
                    || !core
                        .state
                        .activity
                        .language
                        .permits_replay(row.entry.command.kind())
                    || !current_preparation_for_learning(
                        &core.state.installed.retained.preparations,
                        &row.entry.command,
                    )
                {
                    return Ok(false);
                }
            }
        }
        let person = core
            .state
            .physical
            .entities
            .get(actor)
            .and_then(|e| e.actor.as_ref())
            .ok_or(ExecutionError::MissingActor)?;
        if request.dispatched
            && (person.action.is_some()
                || person
                    .agency
                    .plan
                    .as_ref()
                    .is_some_and(|p| p.status == crate::plans::PlanStatus::Active))
        {
            return Ok(false);
        }
        let cursor = core.state.activity.learning.get(actor);
        if request.dispatched
            && cursor.is_some_and(|c| {
                batch
                    .candidates
                    .iter()
                    .all(|candidate| c.assessed.iter().any(|s| s == candidate.signature()))
                    && if batch.more {
                        batch
                            .examined
                            .iter()
                            .all(|id| c.examined.as_ref().is_some_and(|set| set.contains(id)))
                    } else {
                        c.position == Some(batch.history.through)
                            && c.examined.as_ref().is_none_or(Vec::is_empty)
                            && c.pending
                                .iter()
                                .all(|id| !batch.history.consumes_pending(id))
                    }
            })
        {
            return Ok(true);
        }
        // Reprove each offered grouping from the same current, bounded source
        // read. Neither a matching signature nor an already-known acquisition
        // can substitute for the actual ordered span or dependency links.
        let mut grouping = GroupingRead::new(&context.history, &core.state.activity, budget)?;
        for (at, candidate) in batch.candidates.iter().enumerate() {
            if !request.requires_proof(at) {
                continue;
            }
            let read = NormalizationRead {
                history: &context.history,
                language: &core.state.activity.language,
                preparations: &core.state.installed.retained.preparations,
                installed: &core.state.installed,
                limits: &core.state.activity.limits,
                names: &context.names.texts,
                manifest: &context
                    .manifest
                    .as_ref()
                    .ok_or(ExecutionError::Invariant)?
                    .body,
            };
            let Some(seed) = grouping.remap(&batch.history, candidate.seed) else {
                return Ok(false);
            };
            let Some(slice) = grouping.prove(&context.history, seed) else {
                return Ok(false);
            };
            if slice.incomplete
                || slice.indices.len() != candidate.occurrence_ids.len()
                || slice
                    .indices
                    .iter()
                    .zip(&candidate.occurrence_ids)
                    .any(|(&index, id)| &context.history.rows[index].entry.id != id)
            {
                return Ok(false);
            }
            let Some(normalized) = read.normalize(&slice.indices, false, budget)? else {
                return Ok(false);
            };
            let _compare = budget.reserve(
                crate::experience::encoded_body_bound(candidate.signature())
                    .map_err(|_| ExecutionError::Capacity)?,
            )?;
            let expected: SqlCell = serde_json::from_str(candidate.signature())
                .map_err(|_| ExecutionError::Invariant)?;
            if expected != normalized.shape
                || candidate.bindings != normalized.bindings
                || candidate.occurrence_ids != normalized.occurrence_ids
                || !candidate.executable()
            {
                return Ok(false);
            }
        }
        let _cursor = budget.reserve(
            cursor
                .map_or(Some(0), HeapBytes::heap_bytes)
                .and_then(|n| {
                    n.checked_add(map_storage::<String, ()>(
                        batch.examined.len() + batch.candidates.len(),
                    )?)
                })
                .and_then(|n| n.checked_add(batch.examined.heap_bytes()?))
                .and_then(|n| {
                    n.checked_add(
                        batch
                            .candidates
                            .iter()
                            .map(|c| c.signature().len() + size_of::<String>())
                            .sum::<usize>(),
                    )
                })
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let next = cursor.cloned();
        let mut changed = false;
        if let Some(mut next) = next {
            for (at, candidate) in batch.candidates.iter().enumerate() {
                if request.dispatched {
                    if !next.assessed.iter().any(|s| s == candidate.signature()) {
                        next.assessed.push(candidate.signature().to_owned());
                        if next.assessed.len() as u64 > core.state.activity.limits.assessed
                            || crate::encoding::json_record_len(&next.assessed)
                                .map_err(|_| ExecutionError::Invariant)?
                                as u64
                                > core.state.activity.limits.assessment_bytes
                        {
                            return Err(ExecutionError::Capacity);
                        }
                    }
                } else if matches!(request.judgments.get(at), Some(LearningJudgment::Retain)) {
                    match super::retention::retain(core, &context.history, candidate, budget)? {
                        super::retention::Retention::Stored => changed = true,
                        super::retention::Retention::Skipped => (),
                        super::retention::Retention::AtCapacity => {
                            return Err(ExecutionError::Capacity);
                        }
                    }
                }
            }
            let examined = next.examined.get_or_insert_with(Vec::new);
            for id in &batch.examined {
                if !examined.contains(id) {
                    examined.push(id.clone());
                }
            }
            if !batch.more {
                next.position = Some(batch.history.through);
                *examined = Vec::new();
                next.pending
                    .retain(|id| !batch.history.consumes_pending(id));
            }
            changed |= core.state.activity.learning.get(actor) != Some(&next);
            core.journal
                .activity
                .replace_learning_cursor(&mut core.state.activity, actor, next)
                .map_err(ExecutionError::Activity)?;
        }
        let _transfer = budget.reserve(
            context.history.rows.len()
                * (size_of::<crate::records::InstalledRow>() + size_of::<ByteReservation>()),
        )?;
        let (rows, _row_custody): (Vec<_>, Vec<_>) = context
            .history
            .rows
            .into_iter()
            .map(|row| row.into_sql())
            .unzip();
        core.journal
            .activity
            .load_selected_occurrences(&mut core.state.activity, rows, budget)
            .map_err(ExecutionError::Activity)?;
        if changed {
            core.state.physical.header.native_interval = None;
        }

        let _ = &context.storage;
        Ok(true)
    }
}
