//! Requested single-leaf control feeds the existing plan/command executor.
//! Source: activity-execution.ts activityFrontier/cancelActivityCommands and
//! agency.ts finishAction. Other AST/control families stay explicitly closed.
use super::ActivityExecution;
use crate::commands::{NativeCommand, Outcome};
use crate::execution::{CoreMutation, ExecutionError};
use crate::host::retained_size::{HeapBytes, map_storage};
use crate::host::{ByteBudget, ByteReservation};
use crate::plans::{ActorPlan, PlanStatus, PlanStep, StepStatus};
use crate::records::SqlCell;
use crate::text::JsText;
use indexmap::IndexMap;
use std::fmt::Write as _;
use std::mem::size_of;

/// Borrowed syntax only: the installed command owner binds and admits the
/// actual leaf. This descriptor grants neither physical nor private authority.
pub(crate) struct SingleInvoke<'a> {
    pub execution: &'a ActivityExecution,
    pub key: &'a JsText,
    pub name: &'a JsText,
    pub family: &'a str,
    pub args: &'a IndexMap<String, SqlCell>,
}

/// Families with a native single-step binding. Their exact installed
/// arguments and activity ownership are checked by the frontier.
pub(crate) fn supports_single_invoke_command(command: &NativeCommand) -> bool {
    matches!(command, NativeCommand::Move { goal: crate::commands::MoveGoal::Point(_), .. } | NativeCommand::Monitor { .. })
}

/// Only these single-argument leaves have both a command owner and a saved-frontier matcher.
#[derive(Clone, Copy, serde::Serialize)]
#[serde(untagged)]
pub(super) enum SingleArgument<'a> {
    Movement { destination: &'a SqlCell },
    Monitor { category: &'a str },
}

impl SingleArgument<'_> {
    pub(super) fn matches(self, command: &NativeCommand) -> bool {
        match (self, command) {
            (Self::Movement { destination }, NativeCommand::Move { goal: crate::commands::MoveGoal::Point(actual), .. }) => {
                actual.matches_cell(destination)
            }
            (Self::Monitor { category }, NativeCommand::Monitor { category: actual, .. }) => {
                actual == category
            }
            _ => false,
        }
    }
}

impl<'a> SingleInvoke<'a> {
    /// Resolve the one authored argument against the installed world. Initial
    /// requests, command binding and cold validation share this read.
    pub(super) fn argument(
        &self,
        world: &crate::simulation::InstalledWorld,
    ) -> Result<SingleArgument<'a>, ExecutionError> {
        if self.args.len() != 1 || self.execution.bindings.object_len() != Some(1) {
            return Err(unsupported());
        }
        let argument = if self.family == "monitor" {
            "category"
        } else if world
            .ordinary_actions
            .value()
            .plan
            .supports_requested_movement(self.family)
        {
            "destination"
        } else {
            return Err(unsupported());
        };
        let role = self
            .args
            .get(argument)
            .filter(|argument| argument.object_len() == Some(1))
            .and_then(|argument| argument.get("role"))
            .and_then(SqlCell::as_text)
            .filter(|role| crate::values::is_safe_record_text(role))
            .ok_or_else(unsupported)?;
        let value = self
            .execution
            .bindings
            .get_text(role)
            .ok_or_else(unsupported)?;
        if self.family == "monitor" {
            let category = value.as_str().ok_or_else(unsupported)?;
            if role.as_unicode() != Some("category")
                || crate::commands::monitor_category(world, category).is_none()
            {
                return Err(unsupported());
            }
            return Ok(SingleArgument::Monitor { category });
        }
        super::point(value, true).map_err(|_| unsupported())?;
        Ok(SingleArgument::Movement { destination: value })
    }

    fn supports(&self, command: &NativeCommand) -> bool {
        self.family == command.kind() && supports_single_invoke_command(command)
    }
}

/// An executable saved frontier uses the same finite binding as a new step.
/// Reject a mutated actor, destination or step instead of regenerating it.
pub(crate) fn validate_installed_activity(
    plan: &ActorPlan,
    actor: &str,
    state: &crate::simulation::SimulationState,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    require_supported_activity(plan)?;
    let Some(execution) = &plan.activity else {
        return Ok(());
    };
    if execution.selected_sequence() {
        if !crate::worlds::base_request_forms::work::installed(execution,&state.installed) {return Err(unsupported());}
        return execution.validate_selected(plan,actor);
    }
    if execution.method_id.is_some() {
        return validate_saved_learned_plan(state, plan, execution, actor, budget);
    }
    let invocation = execution.single_invoke()?;
    let argument = invocation.argument(&state.installed)?;
    if plan
        .steps
        .iter()
        .filter(|step| step.activity_key.is_some())
        .any(|step| {
            !command_matches(&invocation, argument, plan, actor, &step.command, execution.serial)
        })
    {
        return Err(unsupported());
    }
    Ok(())
}

fn unsupported() -> ExecutionError {
    ExecutionError::UnsupportedFamily
}
fn plan<'a>(core: &'a CoreMutation<'_>, actor: &str) -> Result<&'a ActorPlan, ExecutionError> {
    core.state
        .physical
        .entities
        .get(actor)
        .and_then(|entity| entity.actor.as_ref())
        .and_then(|actor| actor.agency.plan.as_ref())
        .ok_or(ExecutionError::Invariant)
}

/// The same finite capability boundary is used before readiness, editing,
/// cancellation and resumption; copying an inverse does not open execution.
pub(crate) fn require_supported_activity(plan: &ActorPlan) -> Result<(), ExecutionError> {
    if let Some(execution) = &plan.activity {
        if execution.selected_sequence() {
            return Ok(());
        }
        if execution.method_id.is_some() {
            return execution.require_learned_sequence();
        }
        let invocation = execution.single_invoke()?;
        if plan.steps.iter().any(|step| {
            step.activity_key.as_ref().is_some_and(|key| {
                key != invocation.key || !invocation.supports(&step.command)
            })
        }) {
            return Err(unsupported());
        }
    } else if plan.steps.iter().any(|step| step.activity_key.is_some()) {
        return Err(unsupported());
    }
    Ok(())
}

impl ActivityExecution {
    pub(crate) fn selected_sequence(&self) ->bool {crate::worlds::base_request_forms::work::family(self).is_some()}

    fn validate_selected(&self,plan:&ActorPlan,actor:&str)->Result<(),ExecutionError>{
        let nodes=self.request.as_ref().and_then(|r|r.root.get("children")).and_then(SqlCell::as_array).ok_or_else(unsupported)?;
        let used=usize::try_from(self.serial).map_err(|_|unsupported())?;
        if used>nodes.len() || self.processed!=self.serial+1 ||
            (!matches!(plan.status,PlanStatus::Completed|PlanStatus::Cancelled)
             && !(self.lost_all_reasons() && self.pending.is_empty()) &&
             (nodes.len()-used!=self.pending.len() || self.pending.iter().rev().zip(&nodes[used..]).any(|(frame,node)| &frame.node!=node || frame.iteration!=0 || frame.started_at.is_some()))) {return Err(unsupported());}
        for step in plan.steps.iter().filter(|s|s.activity_key.is_some()){
            let serial=Self::step_serial(&plan.id, &step.command.envelope().id).filter(|s|*s>0 && *s<=self.serial).ok_or_else(unsupported)?;
            let node=&nodes[serial as usize-1];
            if step.command.envelope().actor_id!=actor || step.activity_key.as_ref()!=node.get("key").and_then(SqlCell::as_text)
                || !crate::worlds::base_request_forms::work::matches(self,node,&step.command){return Err(unsupported());}
        }
        Ok(())
    }

    /// Cold installation and the live frontier own exact step checks. Pause,
    /// undo and replay just need the supported learned execution envelope.
    fn require_learned_sequence(&self) -> Result<(), ExecutionError> {
        if self.method_id.is_none()
            || self.request.is_some()
            || self.control.is_some()
            || self.human_initiated.is_some()
            || self.completed_units.is_some()
            || self.attempts.is_some()
            || self.last_attempt_id.is_some()
            || self.spent.is_some()
            || self.interrupted.is_some()
            || self.terminal.is_some()
            || self.target_episodes.object_len() != Some(0)
            || self.outputs.as_object().is_none()
        {
            return Err(unsupported());
        }
        Ok(())
    }

    pub(crate) fn pending_learned<'a>(
        &'a self,
        world: &'a crate::simulation::InstalledWorld,
    ) -> Result<Option<crate::activity::LearnedLeaf<'a>>, ExecutionError> {
        self.require_learned_sequence()?;
        self.pending
            .last()
            .map(|frame| {
                if frame.iteration != 0 || frame.started_at.is_some() {
                    return Err(unsupported());
                }
                crate::activity::LearnedLeaf::from_step(&frame.node, &self.bindings, world)
                    .ok_or_else(unsupported)
            })
            .transpose()
    }

    pub(crate) fn learned_source_current(
        &self,
        state: &crate::simulation::SimulationState,
        actor: &str,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        let Some(method) = self.method_id.as_deref() else {
            return Ok(true);
        };
        let Some(current) = crate::activity::current_learned_sequence(state, actor, method, budget)? else {
            return Ok(false);
        };
        if !current.permits_bindings(&self.bindings) {
            return Ok(false);
        }
        // When a bound command is already queued, validate that selected leaf
        // again before work starts. A spent prior ingredient is immaterial.
        let position = state.physical.entities.get(actor).and_then(|entity| entity.actor.as_ref())
            .and_then(|actor| actor.agency.plan.as_ref())
            .filter(|plan| plan.activity.as_ref().is_some_and(|execution| std::ptr::eq(execution, self)))
            .and_then(|plan| plan.steps.iter().find(|step| step.status == StepStatus::Queued))
            .and_then(|step| step.activity_key.as_ref())
            .and_then(|key| current.children().iter().position(|node| node.get("key").and_then(SqlCell::as_text) == Some(key)))
            .unwrap_or(self.serial as usize);
        Ok(current.children().get(position).is_none_or(|node| current.leaf_pins_current(node, &self.bindings, state)))
    }

    pub(crate) fn required_pending_key(&self) -> Result<&JsText, ExecutionError> {
        if self.selected_sequence() {return self.pending.last().and_then(|frame|frame.node.get("key")).and_then(SqlCell::as_text).ok_or_else(unsupported);}
        if self.method_id.is_some() {
            self.require_learned_sequence()?;
            return self
                .pending.last()
                .and_then(|frame| frame.node.get("key"))
                .and_then(SqlCell::as_text)
                .ok_or_else(unsupported);
        }
        self.pending_single_invoke()?
            .map(|leaf| leaf.key)
            .ok_or_else(unsupported)
    }

    fn matches_pending(
        &self,
        plan: &ActorPlan,
        actor: &str,
        command: &NativeCommand,
        serial: u64,
        world: &crate::simulation::InstalledWorld,
    ) -> Result<bool, ExecutionError> {
        if self.selected_sequence(){
            return Ok(Self::step_serial(&plan.id, &command.envelope().id)==Some(serial) && command.envelope().actor_id==actor &&
                self.pending.last().is_some_and(|frame|crate::worlds::base_request_forms::work::matches(self,&frame.node,command)));
        }
        if self.method_id.is_some() {
            let leaf = self.pending_learned(world)?.ok_or_else(unsupported)?;
            return Ok(self.matches_learned(plan, actor, command, serial, &leaf));
        }
        let invocation = self.single_invoke()?;
        Ok(command_matches(
            &invocation,
            invocation.argument(world)?,
            plan,
            actor,
            command,
            serial,
        ))
    }

    fn matches_learned(
        &self,
        plan: &ActorPlan,
        actor: &str,
        command: &NativeCommand,
        serial: u64,
        leaf: &crate::activity::LearnedLeaf<'_>,
    ) -> bool {
        command.envelope().actor_id == actor
            && Self::step_serial(&plan.id, &command.envelope().id) == Some(serial)
            && leaf.matches(&self.bindings, &self.outputs, command)
    }

    /// This first executable shape has no counted/finite control, learned
    /// support, quantity or compound nodes. Their complete saved envelopes are
    /// still copied by the inverse owner, never treated as this smaller shape.
    /// Canonical structure and installed leaf admission remain their existing
    /// owners; this is the narrower executor capability check, not a validator.
    pub(crate) fn single_invoke(&self) -> Result<SingleInvoke<'_>, ExecutionError> {
        let request = self.request.as_ref().ok_or_else(unsupported)?;
        let node = &request.root;
        if self.method_id.is_some()
            || self.control.is_some()
            || request.quantity.is_some()
            || self.completed_units.is_some()
            || self.attempts.is_some()
            || self.spent.is_some()
            || self.last_attempt_id.is_some()
            || self.interrupted.is_some()
            || self.terminal.is_some()
            || node.get("kind").and_then(SqlCell::as_str) != Some("invoke")
            || node
                .get("requirements")
                .is_some_and(|v| v.as_array().is_none_or(|v| !v.is_empty()))
            || node
                .get("outputs")
                .is_some_and(|v| v.as_array().is_none_or(|v| !v.is_empty()))
            || self.target_episodes.object_len() != Some(0)
        {
            return Err(unsupported());
        }
        let key = node
            .get("key")
            .and_then(SqlCell::as_text)
            .ok_or_else(unsupported)?;
        let name = node
            .get("name")
            .and_then(SqlCell::as_text)
            .ok_or_else(unsupported)?;
        let family = node
            .get("command")
            .and_then(SqlCell::as_str)
            .ok_or_else(unsupported)?;
        let args = node
            .get("args")
            .and_then(SqlCell::as_object)
            .ok_or_else(unsupported)?;
        let output_count = self.outputs.object_len().ok_or_else(unsupported)?;
        if output_count > 1
            || output_count == 1
                && self
                    .outputs
                    .get_text(key)
                    .and_then(SqlCell::as_array)
                    .is_none_or(|outputs| !outputs.is_empty())
            || self.pending.len() > 1
            || self.pending.iter().any(|frame| {
                frame.node != request.root || frame.iteration != 0 || frame.started_at.is_some()
            })
        {
            return Err(unsupported());
        }
        Ok(SingleInvoke {
            execution: self,
            key,
            name,
            family,
            args,
        })
    }

    pub(crate) fn pending_single_invoke(&self) -> Result<Option<SingleInvoke<'_>>, ExecutionError> {
        let invocation = self.single_invoke()?;
        Ok((!self.pending.is_empty()).then_some(invocation))
    }

    /// The command binder keeps this allocation alive until its independently
    /// funded command is handed to append_single_invoke. No ID is issued here.
    pub(crate) fn next_step_id(
        &self,
        plan_id: &str,
        budget: &ByteBudget,
    ) -> Result<(String, ByteReservation), ExecutionError> {
        self.required_pending_key()?;
        let serial = self
            .serial
            .checked_add(1)
            .filter(|n| *n <= crate::identity::MAX_SAFE_INTEGER)
            .ok_or(ExecutionError::Invariant)?;
        Self::step_id(plan_id, serial, budget)
    }

    fn step_id(
        plan_id: &str,
        serial: u64,
        budget: &ByteBudget,
    ) -> Result<(String, ByteReservation), ExecutionError> {
        let bytes = plan_id
            .len()
            .checked_add(6 + 20)
            .ok_or(ExecutionError::Capacity)?;
        let storage = budget.reserve(bytes)?;
        let mut id = String::with_capacity(bytes);
        id.push_str(plan_id);
        id.push_str(":step:");
        write!(id, "{serial}").map_err(|_| ExecutionError::Invariant)?;
        Ok((id, storage))
    }

    /// Resolve an exact, original invocation identity for this plan.
    pub(crate) fn step_serial(plan_id: &str, command_id: &str) -> Option<u64> {
        let suffix = command_id.strip_prefix(plan_id)?.strip_prefix(":step:")?;
        if suffix.starts_with('0') || !suffix.bytes().all(|byte| byte.is_ascii_digit()) {
            return None;
        }
        suffix.parse().ok()
    }
}

fn command_matches(
    invocation: &SingleInvoke<'_>,
    argument: SingleArgument<'_>,
    plan: &ActorPlan,
    actor: &str,
    command: &NativeCommand,
    serial: u64,
) -> bool {
    let envelope = command.envelope();
    argument.matches(command)
        && invocation.family == command.kind()
        && ActivityExecution::step_serial(&plan.id, &envelope.id) == Some(serial)
        && envelope.actor_id == actor
        && envelope.purpose.as_ref() == Some(invocation.name)
        && envelope.chosen_purpose
            == invocation
                .execution
                .request
                .as_ref()
                .unwrap()
                .chosen_purpose
        && envelope.human_initiated == invocation.execution.human_initiated
}

/// Reconnect saved leaf IDs to the original immutable definition after the
/// library exists. A revoked owner can still reopen; the live ready path stops
/// any unfinished work, while already performed steps retain their receipts.
fn validate_saved_learned_plan(
    state: &crate::simulation::SimulationState,
    plan: &ActorPlan,
    execution: &ActivityExecution,
    actor: &str,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let method = crate::activity::stored_learned_sequence(
        state,
        execution.method_id.as_deref().ok_or_else(unsupported)?,
        &execution.bindings,
    )
    .ok_or_else(unsupported)?;
    let serial = usize::try_from(execution.serial).map_err(|_| unsupported())?;
    let children = method.children();
    let pending = children.get(serial..).ok_or_else(unsupported)?;
    let archived =
        usize::try_from(execution.archived_steps.unwrap_or(0)).map_err(|_| unsupported())?;
    let retained = || plan.steps.iter().filter(|step| step.activity_key.is_some());
    let retired = execution.pending.is_empty()
        && (execution.lost_all_reasons() || plan.status == PlanStatus::Cancelled);
    if !retired && (pending.len() != execution.pending.len()
            || pending
                .iter()
                .rev()
                .zip(&execution.pending)
                .any(|(node, frame)| {
                    *node != frame.node || frame.iteration != 0 || frame.started_at.is_some()
                }))
        || execution.processed != execution.serial + 1
        || archived.checked_add(retained().count()) != Some(serial)
        || (plan.status == PlanStatus::Completed && !pending.is_empty() && !retired)
        || retained().enumerate().any(|(index, step)| {
            let position = archived + index;
            let Some(leaf) = method.leaf(&children[position], &execution.bindings, &state.installed) else {
                return true;
            };
            step.activity_key.as_ref() != Some(leaf.key())
                || !execution.matches_learned(plan, actor, &step.command, (position + 1) as u64, &leaf)
                || (leaf.produces_items()
                    && step.status == StepStatus::Completed
                    && execution.outputs.get_text(leaf.key()).and_then(SqlCell::as_array)
                        .is_none_or(|products| products.is_empty()))
        })
    {
        return Err(unsupported());
    }
    let history = state
        .physical
        .entities
        .get(actor)
        .and_then(|actor| actor.actor.as_ref())
        .map(|actor| actor.agency.history.as_slice())
        .unwrap_or_default();
    for (key, value) in execution.outputs.as_object().ok_or_else(unsupported)? {
        let position = children[..serial]
            .iter()
            .position(|node| node.get("key").and_then(SqlCell::as_str) == Some(key.as_str()))
            .ok_or_else(unsupported)?;
        let outputs = value.as_array().ok_or_else(unsupported)?;
        if outputs.is_empty() {
            continue;
        }
        let leaf = method
            .leaf(&children[position], &execution.bindings, &state.installed)
            .filter(crate::activity::LearnedLeaf::produces_items)
            .ok_or_else(unsupported)?;
        let invocation_serial = (position + 1) as u64;
        let matches = |command: &NativeCommand| {
            execution.matches_learned(plan, actor, command, invocation_serial, &leaf)
        };
        let step = if position < archived {
            history.iter().find(|step| matches(&step.command))
        } else {
            retained().nth(position - archived)
        };
        let receipt = if let Some(step) = step {
            step.outcome
                .as_ref()
                .filter(|_| step.status == StepStatus::Completed)
        } else if position < archived {
            // The bounded agency history can evict an earlier completed
            // producer while its result still feeds this plan. Reopen reads
            // the canonical occurrence by its exact invocation identity.
            let (id, _storage) = ActivityExecution::step_id(&plan.id, invocation_serial, budget)?;
            state
                .activity
                .occurrence_by_id(actor, &id)
                .map_err(ExecutionError::Activity)?
                .filter(|entry| {
                    entry.parent_id.as_deref() == Some(plan.id.as_str())
                        && entry.method_id == execution.method_id
                        && entry.status == crate::activity::ActivityStatus::Completed
                        && matches(&entry.command)
                })
                .and_then(|entry| entry.outcome.as_ref())
        } else {
            None
        };
        let actual = receipt
            .filter(|outcome| outcome.ok)
            .and_then(|outcome| outcome.outputs.as_ref())
            .ok_or_else(unsupported)?;
        if actual.len() != outputs.len()
            || !actual.iter().zip(outputs).all(|(actual, saved)| {
                saved.object_len() == Some(4)
                    && saved.get("port").and_then(SqlCell::as_str) == Some(actual.port.as_str())
                    && saved.get("itemId").and_then(SqlCell::as_str) == Some(actual.item_id.as_str())
                    && saved.get("definitionId").and_then(SqlCell::as_str)
                        == Some(actual.definition_id.as_str())
                    && saved.get("quantity").and_then(SqlCell::as_u64) == Some(actual.quantity)
            })
        {
            return Err(unsupported());
        }
    }
    Ok(())
}

/// Append the real bound leaf, without dispatch, result/evidence creation or a
/// revision increment. Source increments the dispatch revision in its common
/// plan owner, not when activityFrontier appends this queued step.
pub(crate) fn append_invoke(
    core: &mut CoreMutation<'_>,
    actor: &str,
    command: NativeCommand,
) -> Result<usize, ExecutionError> {
    let maximum = usize::try_from(core.state.installed.agency_limits.steps)
        .map_err(|_| ExecutionError::Capacity)?;
    let history_maximum = usize::try_from(core.state.installed.agency_limits.history)
        .map_err(|_| ExecutionError::Capacity)?;
    let current = plan(core, actor)?;
    let execution = current.activity.as_ref().ok_or_else(unsupported)?;
    let key = execution.required_pending_key()?;
    let serial = execution
        .serial
        .checked_add(1)
        .filter(|n| *n <= core.state.activity.limits.expanded_work)
        .ok_or(ExecutionError::UnsupportedFamily)?;
    let processed = execution
        .processed
        .checked_add(1)
        .filter(|n| *n <= core.state.activity.limits.expanded_work)
        .ok_or(ExecutionError::UnsupportedFamily)?;
    if current.status != PlanStatus::Active
        || execution.reasons.as_ref().is_some_and(|reason|
            !core.state.physical.entities.goal_reader(actor).is_some_and(|goals| reason.permits(goals, false)))
        || maximum == 0
        || current.steps.len() > maximum
        || current
            .steps
            .iter()
            .any(|step| matches!(step.status, StepStatus::Queued | StepStatus::Running))
        || execution
            .cancelled_keys
            .as_ref()
            .is_some_and(|keys| keys.contains(key))
        || !execution.matches_pending(current, actor, &command, serial, &core.state.installed)?
    {
        return Err(unsupported());
    }
    let archive = current.steps.len() == maximum;
    let archived_steps = if archive && current.steps[0].activity_key.is_some() {
        Some(
            execution
                .archived_steps
                .unwrap_or(0)
                .checked_add(1)
                .filter(|n| *n <= crate::identity::MAX_SAFE_INTEGER)
                .ok_or(ExecutionError::Invariant)?,
        )
    } else {
        execution.archived_steps
    };
    let history = &core
        .state
        .physical
        .entities
        .get(actor)
        .unwrap()
        .actor
        .as_ref()
        .unwrap()
        .agency
        .history;
    let history_heap = if archive {
        history
            .heap_bytes()
            .and_then(|n| n.checked_add(current.steps[0].heap_bytes()?))
    } else {
        Some(0)
    }
    .ok_or(ExecutionError::Capacity)?;
    let growth = command
        .heap_bytes()
        .and_then(|n| n.checked_add(command.envelope().id.len()))
        .and_then(|n| n.checked_add(key.heap_bytes()?.checked_mul(2)?))
        .and_then(|n| n.checked_add(execution.reasons.heap_bytes()?))
        .and_then(|n| {
            n.checked_add(if archive {
                0
            } else {
                (current.steps.len() + 1).checked_mul(2 * size_of::<PlanStep>())?
            })
        })
        .and_then(|n| n.checked_add(history_heap))
        .and_then(|n| {
            n.checked_add(if archive {
                (history.len() + 1).checked_mul(size_of::<PlanStep>())?
            } else {
                0
            })
        })
        .ok_or(ExecutionError::Capacity)?;
    core.physical().reserve_plan_growth(growth)?;
    let (key, reasons, next_history) = {
        let current = plan(core, actor)?;
        let execution = current.activity.as_ref().ok_or_else(unsupported)?;
        let key = execution.required_pending_key()?;
        let next_history = if archive {
            let history = &core
                .state
                .physical
                .entities
                .get(actor)
                .unwrap()
                .actor
                .as_ref()
                .unwrap()
                .agency
                .history;
            let skip = (history.len() + 1).saturating_sub(history_maximum);
            Some(
                history
                    .iter()
                    .chain(std::iter::once(&current.steps[0]))
                    .skip(skip)
                    .cloned()
                    .collect(),
            )
        } else {
            None
        };
        (key.clone(), execution.reasons.clone(), next_history)
    };
    if let Some(history) = next_history {
        core.physical().replace_plan_history(actor, history)?;
    }
    let mut physical = core.physical();
    let current = physical
        .plan_mut(actor)?
        .as_mut()
        .ok_or(ExecutionError::Invariant)?;
    current
        .steps
        .try_reserve_exact(if archive { 0 } else { 1 })
        .map_err(|_| ExecutionError::Capacity)?;
    if archive {
        current.steps.remove(0);
    }
    let id = command.envelope().id.clone();
    current.steps.push(PlanStep {
        reasons,
        watch: None,
        activity_key: Some(key.clone()),
        id,
        command,
        item_from_step: None,
        target_episodes: Some(IndexMap::new()),
        status: StepStatus::Queued,
        action_id: None,
        outcome: None,
        result_evidence: None,
    });
    let execution = current.activity.as_mut().ok_or(ExecutionError::Invariant)?;
    execution.pending.pop().ok_or(ExecutionError::Invariant)?;
    execution.serial = serial;
    execution.processed = processed;
    execution.active_key = Some(key);
    execution.archived_steps = archived_steps;
    execution.reason = None;
    Ok(current.steps.len() - 1)
}

/// The common action finisher owns the actual result/evidence/step/revision.
/// Call only for an actual activityKey: this adds its output and failure reason.
/// A failed ordinary prefix has no key and must not call this helper; the common
/// finisher records its activity reason without inventing a primitive output.
pub(crate) fn record_single_result(
    core: &mut CoreMutation<'_>,
    actor: &str,
    index: usize,
    result: &Outcome,
) -> Result<(), ExecutionError> {
    let current = plan(core, actor)?;
    let step = current.steps.get(index).ok_or(ExecutionError::Invariant)?;
    let execution = current.activity.as_ref().ok_or_else(unsupported)?;
    if execution.selected_sequence() || execution.method_id.is_some() {
        return record_sequence_result(core, actor, index, result);
    }
    let invocation = execution.single_invoke()?;
    if step.status != StepStatus::Running
        || step.activity_key.as_ref() != Some(invocation.key)
        || !invocation.supports(&step.command)
        || result
            .outputs
            .as_ref()
            .is_some_and(|outputs| !outputs.is_empty())
    {
        return Err(unsupported());
    }
    let encoded = crate::encoding::json_record_len(invocation.key)
        .map_err(|_| ExecutionError::Invariant)?
        .checked_add(5)
        .ok_or(ExecutionError::Capacity)?;
    // A single leaf replaces only its own actual empty output entry.
    // Cover the member vector, chosen backing, exact-key derived encoding and
    // temporary scalar quote before constructing the replacement.
    let growth = map_storage::<String, SqlCell>(1)
        .and_then(|n| n.checked_add(2 * size_of::<(JsText, SqlCell)>()))
        .and_then(|n| n.checked_add(invocation.key.heap_bytes()?))
        .and_then(|n| n.checked_add(encoded.checked_mul(4)?))
        .and_then(|n| n.checked_add(4 * size_of::<usize>()))
        .and_then(|n| {
            n.checked_add(if result.ok {
                0
            } else {
                result.message.heap_bytes()?
            })
        })
        .ok_or(ExecutionError::Capacity)?;
    core.physical().reserve_plan_growth(growth)?;
    let key = plan(core, actor)?
        .activity
        .as_ref()
        .unwrap()
        .single_invoke()?
        .key
        .clone();
    let outputs = SqlCell::from_text_members(vec![(key, SqlCell::Array(Vec::new()))])
        .map_err(|_| ExecutionError::Invariant)?;
    let mut physical = core.physical();
    let execution = physical
        .plan_mut(actor)?
        .as_mut()
        .and_then(|p| p.activity.as_mut())
        .ok_or(ExecutionError::Invariant)?;
    // Present empty marks a finished leaf, distinct from an absent entry.
    execution.outputs = outputs;
    if !result.ok {
        execution.reason = Some(result.message.clone());
    }
    Ok(())
}

fn record_sequence_result(
    core: &mut CoreMutation<'_>,
    actor: &str,
    index: usize,
    result: &Outcome,
) -> Result<(), ExecutionError> {
    let current = plan(core, actor)?;
    let step = current.steps.get(index).ok_or(ExecutionError::Invariant)?;
    let key = step
        .activity_key
        .as_ref()
        .and_then(JsText::as_unicode)
        .ok_or_else(unsupported)?;
    let produced = result.outputs.as_deref().unwrap_or_default();
    let selected=current.activity.as_ref().is_some_and(ActivityExecution::selected_sequence);
    let learned_output = result.ok && matches!(step.command, NativeCommand::Cook { .. } | NativeCommand::Gather { .. });
    if step.status != StepStatus::Running || (!selected && (!step.command.is_learned_leaf() || !produced.is_empty() && !learned_output)) {
        return Err(unsupported());
    }
    let current_size = current
        .activity
        .as_ref()
        .and_then(|value| value.outputs.object_len())
        .ok_or_else(unsupported)?;
    let growth = map_storage::<String, SqlCell>(current_size + 1)
        .and_then(|n| n.checked_add(key.len()))
        .and_then(|n| produced.iter().try_fold(n, |n, output| {
            n.checked_add(size_of::<SqlCell>())?
                .checked_add(map_storage::<String, SqlCell>(4)?)?
                .checked_add(32)?
                .checked_add(output.port.len())?
                .checked_add(output.item_id.len())?
                .checked_add(output.definition_id.len())
        }))
        .and_then(|n| {
            n.checked_add(if result.ok {
                0
            } else {
                result.message.heap_bytes()?
            })
        })
        .ok_or(ExecutionError::Capacity)?;
    core.physical().reserve_plan_growth(growth)?;
    let key = plan(core, actor)?.steps[index]
        .activity_key
        .as_ref()
        .and_then(JsText::as_unicode)
        .ok_or(ExecutionError::Invariant)?
        .to_owned();
    let mut physical = core.physical();
    let execution = physical
        .plan_mut(actor)?
        .as_mut()
        .and_then(|plan| plan.activity.as_mut())
        .ok_or(ExecutionError::Invariant)?;
    let SqlCell::Object(outputs) = &mut execution.outputs else {
        return Err(ExecutionError::Invariant);
    };
    outputs
        .try_reserve(1)
        .map_err(|_| ExecutionError::Capacity)?;
    let products = SqlCell::Array(produced.iter().map(crate::activity::activity_product_cell).collect());
    if result.ok && let Some(count)=execution.completed_units.as_mut() {
        *count=count.checked_add(1).ok_or(ExecutionError::Invariant)?;
    }
    if outputs.insert(key, products).is_some() {
        return Err(ExecutionError::Invariant);
    }
    if !result.ok {
        execution.reason = Some(result.message.clone());
    }
    Ok(())
}

/// Selected cancellation never regenerates the one primitive on resumption.
/// The ordinary control owner still stops actions and publishes its real result.
pub(crate) fn cancel_single_invoke(
    core: &mut CoreMutation<'_>,
    actor: &str,
) -> Result<(), ExecutionError> {
    let execution = plan(core, actor)?
        .activity
        .as_ref()
        .ok_or_else(unsupported)?;
    let invocation = execution.single_invoke()?;
    if execution
        .cancelled_keys
        .as_ref()
        .is_some_and(|keys| keys.iter().any(|key| key == invocation.key))
    {
        return Ok(());
    }
    let growth = invocation
        .key
        .heap_bytes()
        .and_then(|n| n.checked_mul(2))
        .and_then(|n| n.checked_add(2 * size_of::<JsText>()))
        .ok_or(ExecutionError::Capacity)?;
    core.physical().reserve_plan_growth(growth)?;
    let key = plan(core, actor)?
        .activity
        .as_ref()
        .unwrap()
        .single_invoke()?
        .key
        .clone();
    let mut physical = core.physical();
    let execution = physical
        .plan_mut(actor)?
        .as_mut()
        .and_then(|p| p.activity.as_mut())
        .ok_or(ExecutionError::Invariant)?;
    let keys = execution.cancelled_keys.get_or_insert_with(Vec::new);
    keys.try_reserve_exact(1)
        .map_err(|_| ExecutionError::Capacity)?;
    keys.push(key.clone());
    keys.sort();
    execution.pending.clear();
    if execution.active_key.as_ref() == Some(&key) {
        execution.active_key = None;
    }
    Ok(())
}
