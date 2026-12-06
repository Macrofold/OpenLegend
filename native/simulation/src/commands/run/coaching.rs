//! Each person selects actual work from their own evidence. Only a matching
//! pair of live actions starts elapsed feedback.
use super::*;
use crate::execution::ActionFinish;
use crate::commands::CoachingOperation as Choice;
use crate::install::CoachingEpisode;
use crate::values::WorkVector;
use crate::work::WorkRequest;

impl CommandCursor {
    fn coaching_selection(&self) -> Result<&crate::commands::LessonSelection, ExecutionError> {
        match &self.command {
            NativeCommand::Coaching { selection, .. } => Ok(selection),
            _ => Err(ExecutionError::Invariant),
        }
    }
    fn coaching_refuse(&mut self, code: &str, text: &str) -> Result<(), ExecutionError> {
        self.reserve(code.len() + text.len())?;
        self.outcome = Some(outcome(false, code, text));
        self.phase = Phase::Done;
        Ok(())
    }
    pub(super) fn begin_coaching(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<Progress, ExecutionError> {
        let installed = core.state.installed.clone();
        let pick = self.coaching_selection()?;
        let Some(def) = installed
            .attributes
            .get(&pick.attribute_id)
            .filter(|d| d.value().coaching().is_some())
        else {
            self.coaching_refuse(
                "coaching-unavailable",
                "This selected activity is unavailable.",
            )?;
            return self.drive(core, None);
        };
        let profile = def
            .value()
            .practice
            .as_ref()
            .ok_or(ExecutionError::Invariant)?;
        let coaching = profile.coaching.as_ref().ok_or(ExecutionError::Invariant)?;
        let actor = core
            .state
            .physical
            .entities
            .get(self.actor_id())
            .ok_or(ExecutionError::MissingActor)?;
        let other = core.state.physical.entities.get(&pick.target_id);
        let own = actor.actor.as_ref().ok_or(ExecutionError::MissingActor)?;
        let lesson = own
            .coaching_episode_id
            .as_deref()
            .and_then(|id| core.state.physical.coaching.records.get(id));
        if pick.operation.ends() {
            if !lesson.is_some_and(|active| {
                active.settlement.is_none() && Some(&active.id) == pick.episode_id.as_ref()
                    && active.pin == *def.pin() && active.partner(&actor.id) == Some(&pick.target_id)
            }) {
                self.coaching_refuse("coaching-unavailable", &coaching.presentation.unavailable)?;
                return self.drive(core, None);
            }
            return self.apply_coaching(core);
        }
        let available = if let Some(other) = other {
            other.physical_life() == Some(pick.target_life)
                && core.state.coaching_choice_available(actor, other, coaching)?
                && own.practice.as_ref().and_then(|practice| practice.get(&pick.attribute_id))
                    .is_some_and(|progress| pick.operation == Choice::Receive || progress.rank(profile) == 1)
        } else { false };
        if !available {
            self.coaching_refuse("coaching-unavailable", &coaching.presentation.unavailable)?;
            return self.drive(core, None);
        }
        self.ask_coaching_sight(core, false)
    }
    fn ask_coaching_sight(
        &mut self,
        core: &mut CoreMutation<'_>,
        back: bool,
    ) -> Result<Progress, ExecutionError> {
        let mut binding = self.binding;
        binding.serial = core.journal.next_provider_serial()?;
        let pick = self.coaching_selection()?;
        let (actor, target) = (self.actor_id(), pick.target_id.as_str());
        let (from, to) = if back {
            (target, actor)
        } else {
            (actor, target)
        };
        self.sight = Some(
            crate::reception::SightBatch::prepare(
                &core.state.physical,
                &core.state.installed,
                from,
                &[to],
                binding,
                &self.budget,
            )
            .map_err(|e| match e {
                crate::reception::SensorError::Capacity => ExecutionError::Capacity,
                _ => ExecutionError::Invariant,
            })?,
        );
        self.binding = binding;
        self.phase = if back {
            Phase::CoachingBackSight
        } else {
            Phase::CoachingSight
        };
        Ok(Progress::Geometry)
    }
    pub(super) fn coaching_sight(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        let seen = self
            .sight
            .take()
            .ok_or(ExecutionError::Invariant)?
            .finish(answer)
            .map_err(|_| ExecutionError::Invariant)?;
        let back = matches!(self.phase, Phase::CoachingBackSight);
        let installed = core.state.installed.clone();
        let pick = self.coaching_selection()?;
        let coaching = installed
            .attributes
            .get(&pick.attribute_id)
            .and_then(|d| d.value().coaching())
            .ok_or(ExecutionError::Invariant)?;
        if seen.seen(if back {
            self.actor_id()
        } else {
            &pick.target_id
        }) != Some(true)
        {
            self.coaching_refuse("coaching-unavailable", &coaching.presentation.unavailable)?;
            return self.drive(core, None);
        }
        if !back {
            return self.ask_coaching_sight(core, true);
        }
        let entities = &core.state.physical.entities;
        let actor = entities
            .get(self.actor_id())
            .ok_or(ExecutionError::MissingActor)?;
        let other = entities
            .get(&pick.target_id)
            .ok_or(ExecutionError::MissingActor)?;
        let Some(ray) = crate::geometry::interaction_reach(
            actor,
            other,
            coaching.communication_range,
            &self.budget,
        )?
        else {
            self.coaching_refuse("coaching-unavailable", &coaching.presentation.unavailable)?;
            return self.drive(core, None);
        };
        self.reserve(size_of::<crate::geometry::SightRay>())?;
        self.question(core, Phase::CoachingReach)?.sight.push(ray);
        Ok(Progress::Geometry)
    }
    pub(super) fn coaching_reach(
        &mut self,
        core: &mut CoreMutation<'_>,
        allowed: bool,
    ) -> Result<Progress, ExecutionError> {
        self.queries = None;
        if !allowed {
            let i = core.state.installed.clone();
            let d = i
                .attributes
                .get(&self.coaching_selection()?.attribute_id)
                .and_then(|d| d.value().coaching())
                .ok_or(ExecutionError::Invariant)?;
            self.coaching_refuse("coaching-unavailable", &d.presentation.unavailable)?;
            return self.drive(core, None);
        }
        self.apply_coaching(core)
    }
    pub(super) fn finish_cancelled_member(
        &mut self,
        core: &mut CoreMutation<'_>,
        done: crate::execution::CompletedAction,
    ) -> Result<(), ExecutionError> {
        let actor = done.actor_id();
        let Some(action) = core
            .state
            .physical
            .entities
            .get(actor)
            .and_then(|e| e.actor.as_ref()?.action.as_ref())
            .filter(|a| a.id == done.action_id() && a.is_coaching())
        else {
            return Err(ExecutionError::Invariant);
        };
        let id = action.id.clone();
        core.physical().finish_coaching_member(actor, &id)?;
        core.physical().replace_action(
            actor,
            None,
            ActionWrite {
                generation: PlanGenerationWrite::Preserve,
                behavior: None,
            },
        )
    }
    pub(super) fn cancel_feedback(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<Option<Progress>, ExecutionError> {
        let lesson = self.closing_feedback
            .as_ref()
            .and_then(|id| core.state.physical.coaching.records.get(id));
        let Some(lesson) = lesson else {
            self.phase = Phase::Tail;
            return Ok(None);
        };
        if lesson.settlement != Some(crate::install::CoachingSettlement::Interrupted) {
            return Err(ExecutionError::Invariant);
        }
        let (actor, action) = lesson.actions.first().ok_or(ExecutionError::Invariant)?;
        let _workspace = self.budget.reserve(actor.len() + action.len())?;
        let (actor, action) = (actor.clone(), action.clone());
        let p = core
            .state
            .installed
            .attributes
            .get(&lesson.pin.id)
            .and_then(|a| a.value().coaching())
            .ok_or(ExecutionError::Invariant)?;
        let result = outcome(false, "cancelled", &p.presentation.cancel_result);
        match core.begin_finish_action(&actor, &action, result)? {
            ActionFinish::Complete(completed) => {
                self.finish_cancelled_member(core, completed)?;
                Ok(None)
            }
            ActionFinish::Personal(pending) => {
                self.personal = Some(PersonalTask::CoachingStop(pending));
                Ok(Some(Progress::Personal))
            }
        }
    }
    fn apply_coaching(&mut self, core: &mut CoreMutation<'_>) -> Result<Progress, ExecutionError> {
        let installed = core.state.installed.clone();
        let selection = self.coaching_selection()?;
        let def = installed.attributes.get(&selection.attribute_id).ok_or(ExecutionError::Invariant)?;
        let coaching = def.value().coaching().ok_or(ExecutionError::Invariant)?;
        let p = &coaching.presentation;
        let own = self.actor_id().to_owned();
        if selection.operation.ends() {
            if self.options.preview {
                self.outcome = Some(outcome(true, "available", &p.end_result));
                self.phase = Phase::Done;
                return self.drive(core, None);
            }
            let id = selection.episode_id.clone().ok_or(ExecutionError::Invariant)?;
            self.reserve(id.len())?;
            core.physical().end_coaching(&id)?;
            self.closing_feedback = Some(id);
            self.phase = Phase::CoachingClose;
            self.outcome = Some(outcome(true, "coaching-ended", &p.end_result));
            return self.drive(core, None);
        }
        let other = selection.target_id.clone();
        let selected = selection.practice_attempt_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (learner_id, coach_id) = match selection.operation {
            Choice::Give => (&other, &own),
            Choice::Receive => (&own, &other),
            Choice::Withdraw => return Err(ExecutionError::Invariant),
        };
        let state = &*core.state;
        let learner = state.physical.entities.get(learner_id).ok_or(ExecutionError::MissingActor)?;
        let coach = state.physical.entities.get(coach_id).ok_or(ExecutionError::MissingActor)?;
        let learner_life = learner.physical_life().ok_or(ExecutionError::Invariant)?;
        let coach_life = coach.physical_life().ok_or(ExecutionError::Invariant)?;
        let witnessed = (selection.operation == Choice::Give)
            .then(|| crate::execution::observed_practice(state, coach_id, learner, &def.pin().id, Some(selected)))
            .flatten();
        let release = if selection.operation == Choice::Receive {
            crate::execution::own_practice(state, learner, &def.pin().id, Some(selected))
                .map(|support| (support.occurrence_id.as_str(), None))
        } else {
            witnessed.map(|proof| (proof.occurrence_id, Some(proof.result_id)))
        };
        let Some((occurrence, result)) = release else {
            self.coaching_refuse("observation-required", &p.observation_required)?;
            return self.drive(core, None);
        };
        let waiting = state.physical.entities.get(&other)
            .and_then(|body| body.actor.as_ref()?.coaching_episode_id.as_deref())
            .and_then(|id| state.physical.coaching.records.get(id))
            .filter(|episode| {
                episode.settlement.is_none() && episode.started_at.is_none()
                    && episode.initiator_id == other && episode.learner_id == *learner_id
                    && episode.coach_id == *coach_id && episode.learner_life == learner_life
                    && episode.coach_life == coach_life && episode.pin == *def.pin()
                    && episode.observed.event_id == selected && episode.observed.occurrence_id == occurrence
            });
        let matching = match waiting {
            Some(episode) if core.coaching_is_current(episode)? => Some(episode),
            _ => None,
        };
        if self.options.preview {
            self.outcome = Some(outcome(true, "available", &p.feedback_description));
            self.phase = Phase::Done;
            return self.drive(core, None);
        }
        let _prepared = self.budget.reserve(4 * (own.len() + other.len() + selected.len()
            + occurrence.len() + result.map_or(0, str::len)) + 512)?;
        let support = crate::state::ReleaseSupport {
            event_id: selected.into(),
            occurrence_id: occurrence.into(),
        };
        let observation = result.map(str::to_owned);
        let episode = if let Some(waiting) = matching {
            let mut paired = waiting.clone();
            if let Some(observation) = observation {
                paired.observation_event_id = Some(observation);
            }
            paired
        } else {
            let id = core.physical().allocate("coaching")?.id;
            core.physical().admit_work(WorkRequest {
                id: id.clone(),
                parent_id: None,
                actor_id: own.clone(),
                module_id: def.pin().id.clone(),
                definition_pin: def.pin().clone(),
                limit: WorkVector { tests: 32, effects: 8, ..Default::default() },
                allocation: WorkVector { live: 1, retained_bytes: 2048, subscriptions: 2, ..Default::default() },
                recurrence: None,
            })?;
            CoachingEpisode {
                id,
                learner_id: learner_id.clone(),
                coach_id: coach_id.clone(),
                initiator_id: own.clone(),
                learner_life,
                coach_life,
                pin: def.pin().clone(),
                observed: support,
                observation_event_id: observation,
                actions: IndexMap::new(),
                settlement: None,
                started_at: None,
            }
        };
        let id = episode.id.clone();
        let action = Action::coaching(
            String::new(), other, id.clone(), episode.pin.clone(), coaching.feedback_seconds,
        );
        self.action_storage = Some(self.budget.reserve(action.heap_bytes().ok_or(ExecutionError::Capacity)?)?);
        let label = &p.coaching_activity_label;
        self.view_reservation = Some(self.budget.reserve(label.len())?);
        self.view = Some(ActivityView {
            name: label.as_str().into(),
            actor: None,
            tool: None,
            target: None,
            facts: Vec::new(),
            children: None,
            result: None,
        });
        core.physical().coaching_participant(&own, Some(&id))?;
        core.physical().put_coaching(&id, Some(episode))?;
        self.action = Some(action);
        self.phase = Phase::Prepared;
        self.drive(core, None)
    }
}
