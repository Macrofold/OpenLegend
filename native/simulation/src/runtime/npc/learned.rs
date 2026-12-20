//! The decision holds personal learned meaning independently of its possible
//! physical starts. A recalled method acquires no permission to execute.
use super::*;
use crate::activity::{LearnedMethodCandidate, LearnedSequenceChoice};
use crate::execution::ExecutionError;

/// Ranked attention results for a new decision, or exact choices held from
/// an earlier settled refusal. The reservation funds their vector backing.
pub enum RuntimeNpcLearnedStarts {
    Ranked(Vec<Arc<LearnedMethodCandidate>>, ByteReservation),
    Held(Vec<Arc<LearnedSequenceChoice>>, ByteReservation),
}

impl RuntimeNpcLearnedStarts {
    pub(crate) fn check_custody(&self, budget: &ByteBudget) -> Result<(), ExecutionError> {
        let (bytes, custody) = match self {
            Self::Ranked(methods, custody) => (methods.capacity().checked_mul(
                size_of::<Arc<LearnedMethodCandidate>>()), custody),
            Self::Held(choices, custody) => (choices.capacity().checked_mul(
                size_of::<Arc<LearnedSequenceChoice>>()), custody),
        };
        if !budget.owns(custody) || bytes.is_none_or(|bytes| bytes > custody.bytes()) {
            return Err(ExecutionError::Capacity);
        }
        Ok(())
    }
}

impl NativeWorldSession {
    /// Capture the eligible actor-owned library once for this decision. This
    /// does no physical binding or history retrieval. The original read owns
    /// the captured candidates until attention fitting retains its disclosures.
    pub fn capture_npc_learned_methods(
        &self,
        read: &mut RuntimeNpcRead,
    ) -> Result<(), RuntimeError> {
        self.require_active()?;
        let state = &self.session.accepted().map_err(failure)?.state;
        if !self.npc_host_current(read) || !read.historical_scope.still_permitted(state) {
            return Err(stale("native-response-original-history"));
        }
        if read.learned_methods.is_some() || read.disclosed_methods.is_some() {
            return Err(failure("NPC learned methods were already captured"));
        }
        let actor_id = &read.historical_scope.actor_id;
        let entity = state.physical.entities.get(actor_id)
            .ok_or_else(|| failure("NPC actor disappeared"))?;
        let actor = entity.actor.as_ref()
            .ok_or_else(|| failure("NPC actor disappeared"))?;
        if !actor.alive
            || actor.incapacitated
            || actor.action.is_some()
            || actor.agency.plan.as_ref()
                .is_some_and(|plan| plan.status == crate::plans::PlanStatus::Active)
            || state.installed.capabilities.capability_blocked(Some(entity), "actions")
                .map_err(failure)?
        {
            return Ok(());
        }
        match crate::activity::capture_learned_methods(state, actor_id, None, &self.budget) {
            Ok(collection) => {
                read.learned_methods_incomplete = collection.incomplete || collection.display_omitted > 0;
                read.learned_methods = Some(collection);
            }
            Err(ExecutionError::Capacity) => read.learned_methods_incomplete = true,
            Err(error) => return Err(failure(error)),
        }
        Ok(())
    }
}

impl RuntimeNpcRead {
    /// The original response read survives recall and refusal reconsideration,
    /// but the old current work display does not. Move its exact source proofs
    /// before releasing that display so the next response still checks its
    /// disclosed method information, even after the actor finishes the work.
    pub(super) fn retain_learned_work(&mut self, previous: &mut Self) -> Result<(), RuntimeError> {
        let direct = previous.preparation.as_mut()
            .map(PreparedNpcRead::take_learned_work_sources).unwrap_or_default();
        let catalogue = previous.action_catalogue.as_mut()
            .map(|read| read.candidates.take_learned_work_sources()).unwrap_or_default();
        let additional = direct.iter().chain(&catalogue).flatten().count()
            .checked_add(previous.retained_work_sources.len()).ok_or(CapacityError)?;
        if additional == 0 {
            return Ok(());
        }
        let length = self.retained_work_sources.len().checked_add(additional).ok_or(CapacityError)?;
        if length > self.retained_work_sources.capacity() {
            let bytes = length.checked_mul(size_of::<crate::activity::LearnedSequenceSource>())
                .ok_or(CapacityError)?;
            self.retained_work_storage.resize(bytes)?;
            self.retained_work_sources.try_reserve_exact(additional)
                .map_err(|_| CapacityError)?;
        }
        self.retained_work_sources.extend(direct.into_iter().chain(catalogue).flatten());
        self.retained_work_sources.append(&mut previous.retained_work_sources);
        Ok(())
    }

    pub fn learned_methods(&self) -> &[Arc<LearnedMethodCandidate>] {
        self.learned_methods.as_ref().map_or(&[], |capture| capture.candidates.as_slice())
    }

    pub fn learned_methods_incomplete(&self) -> bool {
        self.learned_methods_incomplete
    }

    /// Move fitted proofs into the historical origin before binding the
    /// attention ticket and release every undisclosed candidate. Results of
    /// attention, including abstention, cannot revoke a disclosure dependency.
    pub fn retain_disclosed_methods(
        &mut self,
        methods: Vec<Arc<LearnedMethodCandidate>>,
        custody: ByteReservation,
    ) -> Result<(), RuntimeError> {
        let bytes = methods.capacity().checked_mul(size_of::<Arc<LearnedMethodCandidate>>())
            .ok_or(CapacityError)?;
        if custody.bytes() < bytes {
            return Err(CapacityError.into());
        }
        if self.disclosed_methods.is_some()
            || methods.iter().any(|method| {
                !self.learned_methods().iter().any(|captured| Arc::ptr_eq(method, captured))
            })
        {
            return Err(failure("NPC method disclosure does not match its capture"));
        }
        self.learned_methods = None;
        if !methods.is_empty() {
            self.disclosed_methods = Some((methods, custody));
        }
        Ok(())
    }

    /// Release optional capture when attention made no disclosure. The caller
    /// must keep disclosed proofs across missing answers and failed replies.
    pub fn clear_learned_methods(&mut self) {
        self.learned_methods = None;
        self.disclosed_methods = None;
    }

    pub fn learned_offer_coverage_complete(&self) -> bool {
        self.candidates().is_none_or(|candidates| candidates.learned_coverage_complete)
    }

    /// Before issuing selection aliases, an ordinary projection may drop
    /// optional learned starts if the combined catalogue cannot fit. The
    /// original attention read still retains every disclosed method proof.
    pub fn discard_unissued_learned_offers(&mut self) -> Result<bool, RuntimeError> {
        let Some(PreparedNpcRead::Offers(candidates)) = self.preparation.as_mut() else {
            return Ok(false);
        };
        candidates.discard_unissued_learned_offers().map_err(failure)
    }
}
