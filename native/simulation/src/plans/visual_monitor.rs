//! A finite, voluntary observation activity. Its ordinary action owns elapsed
//! time. Only the actor's newly acquired visual episode can satisfy it.
use crate::commands::{NativeCommand, Outcome, monitor_category};
use crate::execution::{
    ActionFinish, ActionWrite, CoreMutation, ExecutionError, PlanGenerationWrite,
};
use crate::host::ByteBudget;
use crate::reception::{EvidenceFamily, ObservationFactKey};
use crate::simulation::{InstalledWorld, SimulationState};
use crate::state::{Action, Entity};
use crate::values::{DefinitionPin, deserialize_safe_integer};
use crate::worlds::base_observation::VisualMonitorCategory;
use serde::{Deserialize, Serialize};
use std::sync::Arc;

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct MonitorWork {
    pub observation: DefinitionPin,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub observer_life: u64,
    pub started_at: f64,
    pub deadline: f64,
}

crate::host::retained_size::heap_record!(MonitorWork { observation });

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct MonitorSighting {
    pub source: ObservationFactKey,
    pub acquired_at: f64,
}

crate::host::retained_size::heap_record!(MonitorSighting { source });

impl MonitorSighting {
    pub(crate) fn valid_for(&self, actor: &str, started_at: f64, ended_at: Option<f64>) -> bool {
        self.source.source.family == EvidenceFamily::NativeExposure
            && self.source.source.observer.actor_id == actor
            && self.source.source.validate().is_ok()
            && self.acquired_at.is_finite()
            && started_at < self.acquired_at
            && ended_at.is_none_or(|end| self.acquired_at <= end)
    }
}

pub(crate) fn can_start(state: &SimulationState, entity: &Entity) -> Result<bool, ExecutionError> {
    Ok(state.installed.observation_rules.value().monitor.is_some()
        && state
            .installed
            .ordinary_actions
            .value()
            .plan
            .watch
            .is_some()
        && entity
            .actor
            .as_ref()
            .is_some_and(|actor| actor.alive && !actor.incapacitated)
        && entity.has_memory()
        && entity.actively_participates()
        && entity.world_support().is_some()
        && crate::reception::vision_parameters(&state.installed, entity).radius > 0.0
        && !state
            .installed
            .capabilities
            .capability_blocked(Some(entity), "actions")?
        && !state
            .installed
            .capabilities
            .capability_blocked(Some(entity), "perception")?)
}

/// A prepared leaf may be previewed on its own, but live execution must own
/// the exact leaf that was bound from the actor's chosen activity.
pub(crate) fn owns_step(state: &SimulationState, command: &NativeCommand) -> bool {
    state
        .physical
        .entities
        .get(&command.envelope().actor_id)
        .and_then(|entity| entity.actor.as_ref())
        .and_then(|actor| actor.agency.plan.as_ref())
        .is_some_and(|plan| {
            plan.status == super::PlanStatus::Active
                && plan.activity.is_some()
                && plan.steps.iter().any(|step| {
                    step.status == super::StepStatus::Queued
                        && step.activity_key.is_some()
                        && &step.command == command
                })
        })
}

pub(crate) fn prepare(
    state: &SimulationState,
    actor: &str,
    category: &str,
    budget: &ByteBudget,
) -> Result<Option<(Action, crate::host::ByteReservation)>, ExecutionError> {
    use crate::host::retained_size::HeapBytes;

    let entity = state
        .physical
        .entities
        .get(actor)
        .ok_or(ExecutionError::MissingActor)?;
    if !can_start(state, entity)? || monitor_category(&state.installed, category).is_none() {
        return Ok(None);
    }
    let rule = state
        .installed
        .ordinary_actions
        .value()
        .plan
        .watch
        .as_ref()
        .ok_or(ExecutionError::Invariant)?;
    let pin = state.installed.observation_rules.pin();
    let started_at = state.physical.header.sim_time;
    let mut storage = budget.reserve(
        pin.heap_bytes()
            .and_then(|n| n.checked_add(std::mem::size_of::<MonitorWork>() + 16))
            .ok_or(ExecutionError::Capacity)?,
    )?;
    let action = Action::visual_monitor(
        MonitorWork {
            observation: pin.clone(),
            observer_life: entity.physical_life().ok_or(ExecutionError::MissingActor)?,
            started_at,
            deadline: started_at + rule.default_seconds,
        },
        rule.default_seconds,
    );
    storage.resize(action.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
    Ok(Some((action, storage)))
}

fn current_action<'a>(
    state: &'a SimulationState,
    observer: &str,
) -> Option<(&'a Entity, &'a Action, &'a MonitorWork)> {
    let entity = state.physical.entities.get(observer)?;
    let action = entity.actor.as_ref()?.action.as_ref()?;
    let terms = action.monitor.as_deref()?;
    Some((entity, action, terms))
}

/// Reads only the actor's live work and its indexed activity record. The
/// visual receiver calls this before allocating any match-specific storage.
pub(crate) fn active<'a>(
    state: &'a SimulationState,
    observer: &str,
) -> Result<Option<(&'a VisualMonitorCategory, f64, f64)>, ExecutionError> {
    let Some((entity, action, terms)) = current_action(state, observer) else {
        return Ok(None);
    };
    let now = state.physical.header.sim_time;
    if now <= terms.started_at
        || now >= terms.deadline
        || entity.physical_life() != Some(terms.observer_life)
        || &terms.observation != state.installed.observation_rules.pin()
        || !can_start(state, entity)?
    {
        return Ok(None);
    }
    let entry = state
        .activity
        .occurrence_for(observer, &action.id)
        .map_err(ExecutionError::Activity)?
        .ok_or(ExecutionError::Invariant)?;
    let NativeCommand::Monitor { category, .. } = &entry.command else {
        return Err(ExecutionError::Invariant);
    };
    let predicate =
        monitor_category(&state.installed, category).ok_or(ExecutionError::Invariant)?;
    Ok(Some((predicate, terms.started_at, terms.deadline)))
}

fn valid_saved(installed: &InstalledWorld, entity: &Entity, action: &Action, now: f64) -> bool {
    let Some(terms) = action.monitor.as_deref() else {
        return false;
    };
    let Some(rule) = installed.ordinary_actions.value().plan.watch.as_ref() else {
        return false;
    };
    action.is_visual_monitor()
        && installed.observation_rules.value().monitor.is_some()
        && &terms.observation == installed.observation_rules.pin()
        && entity.physical_life() == Some(terms.observer_life)
        && action.stage == "working"
        && action.target_id.is_none()
        && action.path.is_empty()
        && action.navigation.is_none()
        && action.destination.is_none()
        && terms.started_at.is_finite()
        && terms.started_at >= 0.0
        && terms.started_at <= now
        && terms.deadline.is_finite()
        && terms.deadline == terms.started_at + rule.default_seconds
        && terms.deadline + installed.time_epsilon >= now
        && action.total_seconds == rule.default_seconds
        && action.remaining_seconds.is_finite()
        && action.remaining_seconds >= 0.0
        && (action.remaining_seconds - (terms.deadline - now).max(0.0)).abs()
            <= installed.time_epsilon
}

pub(crate) fn validate_installed(
    state: &SimulationState,
    entity: &Entity,
    action: &Action,
) -> Result<(), crate::install::InstallError> {
    use crate::activity::ActivityStatus;
    use crate::install::InstallError;

    if !valid_saved(
        &state.installed,
        entity,
        action,
        state.physical.header.sim_time,
    ) {
        return Err(InstallError::CurrentFormat);
    }
    let entry = state
        .activity
        .occurrence_for(&entity.id, &action.id)
        .map_err(|_| InstallError::CurrentFormat)?
        .ok_or(InstallError::CurrentFormat)?;
    let NativeCommand::Monitor { category, .. } = &entry.command else {
        return Err(InstallError::CurrentFormat);
    };
    let plan = entity
        .actor
        .as_ref()
        .and_then(|actor| actor.agency.plan.as_ref())
        .filter(|plan| plan.status == super::PlanStatus::Active && plan.activity.is_some())
        .ok_or(InstallError::CurrentFormat)?;
    if entry.status != ActivityStatus::Running
        || entry.at != action.monitor.as_ref().ok_or(InstallError::CurrentFormat)?.started_at
        || entry.monitor_sighting.is_some()
        || entry.parent_id.as_ref() != Some(&plan.id)
        || monitor_category(&state.installed, category).is_none()
        || !plan.steps.iter().any(|step| {
            step.status == super::StepStatus::Running
                && step.action_id.as_ref() == Some(&action.id)
                && step.activity_key.is_some()
                && step.id == entry.command_id
                && matches!(&step.command, NativeCommand::Monitor { category: key, .. } if key == category)
        })
    {
        return Err(InstallError::CurrentFormat);
    }
    Ok(())
}

pub(crate) fn timed_outcome(
    state: &SimulationState,
    entity: &Entity,
    terms: &MonitorWork,
) -> Result<Option<Outcome>, ExecutionError> {
    let rules = state
        .installed
        .observation_rules
        .value()
        .monitor
        .as_ref()
        .ok_or(ExecutionError::Invariant)?;
    if !can_start(state, entity)?
        || entity.physical_life() != Some(terms.observer_life)
        || &terms.observation != state.installed.observation_rules.pin()
    {
        return Ok(Some(rules.unavailable.outcome(false)));
    }
    Ok((state.physical.header.sim_time >= terms.deadline).then(|| rules.expired.outcome(true)))
}

/// Receive only a selected, personally acquired fact from the visual owner.
/// The ordinary activity result and retained personal account commit together.
pub(crate) fn matched(
    core: &mut CoreMutation<'_>,
    observer: &str,
    source: ObservationFactKey,
    acquired_at: f64,
) -> Result<(), ExecutionError> {
    let state = &core.state;
    let Some((_, action, terms)) = current_action(state, observer) else {
        return Ok(());
    };
    let sighting = MonitorSighting {
        source,
        acquired_at,
    };
    if acquired_at >= terms.deadline
        || sighting.source.source.observer.physical_life != terms.observer_life
        || !sighting.valid_for(
            observer,
            terms.started_at,
            Some(state.physical.header.sim_time),
        )
    {
        return Err(ExecutionError::Invariant);
    }
    let budget = core.journal.byte_budget().clone();
    let installed = Arc::clone(&state.installed);
    let rules = installed
        .observation_rules
        .value()
        .monitor
        .as_ref()
        .ok_or(ExecutionError::Invariant)?;
    let _storage = budget
        .reserve(action.id.len() + rules.matched.code.len() + rules.matched.message.len() * 4)?;
    let action_id = action.id.clone();
    core.journal
        .activity
        .record_monitor_sighting(&mut core.state.activity, observer, &action_id, sighting)
        .map_err(ExecutionError::Activity)?;
    if let ActionFinish::Personal(pending) =
        core.begin_finish_action(observer, &action_id, rules.matched.outcome(true))?
    {
        let prepared =
            crate::experience::prepare_activity_result(core, pending.personal(), &budget)?;
        let acquired =
            crate::experience::acquire_activity_result(core, prepared, &installed.schema)?;
        core.complete_finish_action(pending, &acquired)?;
    }
    core.physical().replace_action(
        observer,
        None,
        ActionWrite {
            generation: PlanGenerationWrite::Preserve,
            behavior: None,
        },
    )?;
    Ok(())
}
