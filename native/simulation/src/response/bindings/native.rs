//! Originating source custody survives the model wait. Rechecking uses the same
//! typed SQL witness admission as recall, at the current SQL/pending cut; it
//! never advances the original situation's temporal receipt prefix.
use super::*;
use crate::capture::{
    NpcHistoricalScope, NpcSourceSelection, NpcSourcesCursor, PreparedNpcSources,
};
use crate::execution::CoreMutation;
use crate::host::CandidateKey;
use std::sync::Arc;

#[derive(Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum ResponseConsumer {
    Inspection,
    Chat,
    Thought,
    Reflection,
}
impl ResponseConsumer {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Inspection => "inspection",
            Self::Chat => "chat",
            Self::Thought => "thought",
            Self::Reflection => "reflection",
        }
    }
}

/// Chosen by the admitted director route at issuance, never by model output.
#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub(crate) enum ResponseValidityRoute {
    Decision,
    PreparedResponse,
    Source,
}

pub(crate) struct ResponseGoalTarget {
    pub(crate) id: String,
    pub(crate) revision: u64,
    /// The selected timer actually brought to mind in the originating decision.
    pub(crate) reviewed_at: Option<f64>,
}

pub(crate) struct ResponseNativeGuard {
    pub(crate) consumer: ResponseConsumer,
    pub(crate) route: ResponseValidityRoute,
    /// Game time shown in the immediate decision. Earlier history has its own cut.
    pub(crate) decision_at: f64,
    pub(crate) scope: Arc<NpcHistoricalScope>,
    pub(crate) sources: Arc<Vec<PreparedNpcSources>>,
    pub(crate) event_links: Option<Arc<crate::capture::NpcEventLinks>>,
    /// Optional recall bodies are not proofs of the emitted request. Only its
    /// actual evidence/appraisal/trigger selections participate in this guard.
    pub(crate) selected_personal: Vec<(usize, usize)>,
    pub(crate) goal_targets: Vec<ResponseGoalTarget>,
    pub(crate) single_review_goal: Option<(String, u64)>,
    pub(crate) thought_targets: Vec<(String, String, Option<f64>, bool)>,
    pub(crate) condition_targets: Vec<String>,
    pub(crate) remembered_conditions: Vec<Arc<crate::conditions::RememberedCondition>>,
    pub(crate) own_action: Option<String>,
    pub(crate) route_decision: Option<(u64, crate::state::RouteAdvice)>,
    pub(crate) visit_targets: Vec<(String, u64)>,
    pub(crate) thought_references:
        Arc<IndexMap<String, crate::capture::npc_thoughts::ThoughtOffer>>,
    pub(crate) perspectives: Vec<crate::capture::NpcPerspectiveOrdinal>,
    pub(crate) perspective_snapshots: Arc<Vec<crate::capture::NpcPerspectiveSnapshot>>,
    pub(crate) appraisals: Option<Arc<PreparedResponseAppraisals>>,
    pub(crate) attempt_candidates: Arc<Vec<ResponseAttemptCandidate>>,
    pub(crate) remembered_places: Option<Arc<crate::runtime::RememberedPlaces>>,
    pub(crate) _original_custody: Arc<ByteReservation>,
    pub(crate) _current_custody: Arc<ByteReservation>,
    pub(crate) _ticket_custody: Arc<ByteReservation>,
    pub(crate) _custody: ByteReservation,
}
impl ResponseBindings {
    pub(crate) fn condition_origin(&self, id: &str) -> Option<&crate::plans::ConditionCueOrigin> {
        self.native_guard()?.remembered_conditions.iter().find(|felt| felt.cue.id == id)
            .map(|felt| &felt.origin)
    }

    pub(crate) fn condition_was_offered(&self, id: &str) -> bool {
        self.native_guard().is_some_and(|guard| guard.condition_targets.iter().any(|target| target == id))
            || self.condition_origin(id).is_some()
    }

    pub(crate) fn uncited_goal_evidence(
        &self,
        edit: &crate::plans::GoalChange,
        budget: &ByteBudget,
    ) -> Result<Option<(Vec<crate::experience::PersonalSourceRef>, ByteReservation)>, ExecutionError>
    {
        let Some(guard) = self.native_guard().filter(|_| {
            edit.basis.is_none()
                && matches!(
                    edit.operation,
                    crate::plans::GoalOperation::Create | crate::plans::GoalOperation::Revise
                )
        }) else {
            return Ok(None);
        };
        let (evidence, storage) = guard.goal_evidence(budget)?;
        Ok((!evidence.is_empty()).then_some((evidence, storage)))
    }
}

impl ResponseNativeGuard {
    /// The current-cut evidence checked for this response also limits what an
    /// uncited goal edit may retain. Optional, undisclosed records stay out.
    fn goal_evidence(
        &self,
        budget: &ByteBudget,
    ) -> Result<(Vec<crate::experience::PersonalSourceRef>, ByteReservation), ExecutionError> {
        let references = || {
            self.selected_personal
                .iter()
                .flat_map(|&(inventory, ordinal)| {
                    let selected = &self.sources[inventory].personal[ordinal];
                    std::iter::once(&selected.record.header().reference).chain(
                        selected
                            .through
                            .as_ref()
                            .map(|record| &record.header().reference),
                    )
                })
        };
        let bytes = references()
            .try_fold(0usize, |size, reference| {
                size.checked_add(size_of::<crate::experience::PersonalSourceRef>())?
                    .checked_add(reference.heap_bytes()?)
            })
            .ok_or(ExecutionError::Capacity)?;
        let storage = budget.reserve(bytes)?;
        let mut evidence = Vec::new();
        evidence
            .try_reserve_exact(references().count())
            .map_err(|_| ExecutionError::Capacity)?;
        for reference in references() {
            if !evidence.contains(reference) {
                evidence.push(reference.clone());
            }
        }
        Ok((evidence, storage))
    }

    pub(crate) fn current(
        &self,
        state: &SimulationState,
        original: &AcceptedActorRead,
        read: &AcceptedActorRead,
        actor: &str,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        Ok(original
            .native_validity
            .as_ref()
            .ok_or(ExecutionError::InvalidCheckpoint)?
            .required_outcomes_current(state, actor, budget)?
            && crate::capture::npc_perspectives_current(
                state,
                actor,
                &self.perspective_snapshots,
                &self.perspectives,
                budget,
            )?
            && self.remembered_conditions.iter().all(|felt| felt.still_installed(state, actor))
            && self.scope.still_permitted(state)
            && self
                .sources
                .iter()
                .all(|source| source.scope.still_permitted(state))
            && self
                .appraisals
                .as_ref()
                .map(|appraisals| appraisals.current(state, read, actor, budget))
                .transpose()?
                .unwrap_or(true))
    }
    pub(crate) fn source_cursor(
        &self,
        core: &mut CoreMutation<'_>,
        candidate: CandidateKey,
        budget: &ByteBudget,
    ) -> Result<Option<NpcSourcesCursor>, ExecutionError> {
        let count = self.selected_personal.len();
        if count == 0 {
            return Ok(None);
        }
        let bytes =
            self.selected_personal
                .iter()
                .map(|&(inventory, ordinal)| &self.sources[inventory].personal[ordinal])
                .try_fold(0usize, |n, source| {
                    n.checked_add(size_of::<crate::capture::NpcPersonalSelection>())?
                        .checked_add(source.record.header().reference.heap_bytes()?)
                        .and_then(|n| {
                            n.checked_add(
                                source.through.as_ref().map_or(Some(0), |parent| {
                                    parent.header().reference.heap_bytes()
                                })?,
                            )
                        })
                })
                .and_then(|n| {
                    n.checked_add(map_storage::<
                        (crate::experience::PersonalSourceKind, &str, &str),
                        (),
                    >(count)?)
                })
                .ok_or(ExecutionError::Capacity)?;
        if bytes == 0 {
            return Ok(None);
        }
        let _copy = budget.reserve(bytes)?;
        let mut selected = indexmap::IndexSet::with_capacity(count);
        let personal = self
            .selected_personal
            .iter()
            .map(|&(inventory, ordinal)| &self.sources[inventory].personal[ordinal])
            .filter(|source| {
                let source = &source.record.header().reference;
                selected.insert((source.kind, source.id.as_str(), source.revision.as_str()))
            })
            .map(|source| crate::capture::NpcPersonalSelection {
                reference: source.record.header().reference.clone(),
                through: source
                    .through
                    .as_ref()
                    .map(|parent| parent.header().reference.clone()),
            })
            .collect();
        Ok(Some(NpcSourcesCursor::new(
            core,
            Arc::clone(&self.scope),
            NpcSourceSelection {
                consolidation_job: None,
                personal,
                receipts: Vec::new(),
            },
            candidate,
            budget,
        )?))
    }
}
