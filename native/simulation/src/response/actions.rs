//! Supplied choices retain their own work and target fences. This module chooses
//! an existing command/plan owner; it never performs a physical action itself.
use super::*;
use crate::commands::{NativeCommand, WorkTransitionMode};
use crate::execution::CoreMutation;
use crate::language::NormalizedAttempt;
use crate::plans::{DeferredIntent, IntentSlots, PlanEditInput, PlanMode};
use crate::records::SqlCell;
use crate::text::JsText;

pub(super) enum ActionIntent {
    Complete(ComponentResult),
    Command(NativeCommand),
    Plan(PlanEditInput),
    RequestedActivity {
        input: crate::plans::RequestedActivityInput,
        _funding: crate::host::ByteReservation,
    },
    Invoke,
    Expression,
    CancelPlan,
}
fn result(
    ok: bool,
    code: &str,
    message: &str,
    budget: &ByteBudget,
) -> Result<ActionIntent, ExecutionError> {
    Ok(ActionIntent::Complete(ComponentResult::prepare(
        ok,
        code,
        message.into(),
        budget,
    )?))
}
pub(super) fn mode(data: &SqlCell) -> Result<PlanMode, ExecutionError> {
    match data.get("mode").and_then(SqlCell::as_str) {
        Some("enqueue") => Ok(PlanMode::Enqueue),
        Some("replace") => Ok(PlanMode::Replace),
        Some("interrupt") => Ok(PlanMode::Interrupt),
        _ => Err(ExecutionError::Invariant),
    }
}
pub(super) fn transition(mode: PlanMode) -> WorkTransitionMode {
    match mode {
        PlanMode::Enqueue => WorkTransitionMode::Enqueue,
        PlanMode::Replace => WorkTransitionMode::Replace,
        PlanMode::Interrupt => WorkTransitionMode::Interrupt,
    }
}

/// Reject an unsupported request even when the actor was idle. A mismatch
/// alone says nothing about whether the world changed during the decision.
pub(super) fn work_refusal(
    stale: bool,
    offered: WorkTransitionMode,
    requested: PlanMode,
) -> Option<(&'static str, &'static str)> {
    if stale {
        Some(("stale-plan", "The current task changed."))
    } else if offered == WorkTransitionMode::Continue || offered == transition(requested) {
        None
    } else {
        let message = match requested {
            PlanMode::Interrupt => "This action can’t interrupt a task.",
            PlanMode::Replace => "This action can’t replace a task.",
            PlanMode::Enqueue => "This action can’t be queued.",
        };
        Some(("work-transition", message))
    }
}
fn truthy(value: Option<&SqlCell>) -> bool {
    value.is_some_and(|v| !v.is_null() && v.as_text().is_none_or(|s| !s.is_empty()))
}
pub(super) fn decode<T: serde::de::DeserializeOwned>(value: &SqlCell) -> Result<T, ExecutionError> {
    let json = crate::encoding::json_record(value).map_err(|_| ExecutionError::Invariant)?;
    serde_json::from_str(&json).map_err(|_| ExecutionError::Invariant)
}
/// Spread preserves the binding's command property positions when replacing
/// actor/id. Exact pickup and immediate portion choices come from the catalogue.
fn command(
    raw: &SqlCell,
    actor: &str,
    id: &str,
    origin: CommandOrigin,
    budget: &ByteBudget,
) -> Result<Option<NativeCommand>, ExecutionError> {
    let family = raw.get("type").and_then(SqlCell::as_str);
    let catalogue_only = match family {
        // The offer already bound one observed source. A free-form proposal
        // names its target through a request form instead.
        Some("pickup" | "gather" | "harvest" | "work-scenery") => {
            matches!(origin, CommandOrigin::Catalogue | CommandOrigin::ImmediateCatalogue)
        }
        Some("eat") => matches!(origin, CommandOrigin::ImmediateCatalogue),
        _ => false,
    };
    if !matches!(
        family,
        Some(
            "move"
                | "evade"
                | "follow"
                | "say"
                | "status-effect"
                | "fish"
                | "cook"
                | "tend-fire"
                | "guard"
                | "impact-boundary"
                | "strike"
                | "shoot-once"
                | "hunt"
                | "cancel"
                | "withdraw-attempt"
                | "inspect-inventory"
        )
    ) && !catalogue_only {
        return Ok(None);
    }
    let bytes = raw
        .heap_bytes()
        .and_then(|n| n.checked_mul(8))
        .and_then(|n| n.checked_add((actor.len() + id.len()) * 8 + 256))
        .ok_or(ExecutionError::Capacity)?;
    let _scratch = budget.reserve(bytes)?;
    let mut value = raw.as_object().ok_or(ExecutionError::Invariant)?.clone();
    value.insert("actorId".into(), actor.into());
    value.insert("id".into(), id.into());
    let json = crate::encoding::json_record(&SqlCell::Object(value))
        .map_err(|_| ExecutionError::Invariant)?;
    Ok(serde_json::from_str(&json).ok())
}
fn target_current(
    core: &CoreMutation<'_>,
    actor: &str,
    target: &str,
    expected: Option<&Option<String>>,
) -> bool {
    target == actor
        || !core
            .state
            .physical
            .entities
            .get(target)
            .is_some_and(|e| e.actor.is_some())
        || crate::worlds::base_knowledge::subject_reference_current(
            &core.state.reception,
            actor,
            target,
            expected,
        )
}
fn raw_subjects(raw: &SqlCell) -> impl Iterator<Item = &str> {
    let ranged = raw
        .get("rangedTarget")
        .filter(|target| target.get("kind").and_then(SqlCell::as_str) == Some("subject"));
    [
        raw.get("targetId"),
        raw.get("heatId"),
        ranged.and_then(|target| target.get("id")),
    ]
    .into_iter()
    .flatten()
    .filter_map(SqlCell::as_str)
}
fn raw_targets<'a>(raw: &'a SqlCell, actor: &'a str) -> impl Iterator<Item = &'a str> {
    raw_subjects(raw).filter(move |id| !id.is_empty() && *id != actor)
}
fn targets_current(
    core: &CoreMutation<'_>,
    actor: &str,
    commands: &[SqlCell],
    expected: Option<&IndexMap<String, Option<String>>>,
) -> bool {
    commands.iter().all(|raw| {
        raw_targets(raw, actor)
            .all(|target| target_current(core, actor, target, expected.and_then(|m| m.get(target))))
    })
}
/// Scope checks precede kind checks so a hidden target cannot be probed through
/// different slot errors. No whole-world subject roster is constructed.
pub(super) fn target_gate(
    core: &CoreMutation<'_>,
    bindings: &ResponseBindings,
    op: &ResponseOperation<'_>,
    attempts: &[ResponseAttemptBinding],
    budget: &ByteBudget,
) -> Result<Option<ComponentResult>, ExecutionError> {
    let data = op.data;
    let actor = bindings.actor_id();
    let input = &bindings.input;
    let direct = if op.kind == ResponseKind::Talk {
        data.get("addresseeEntityId")
    } else if op.kind == ResponseKind::Act {
        data.get("invocation")
            .and_then(|i| i.get("targetEntityId"))
            .filter(|v| !v.is_null())
            .or_else(|| data.get("targetEntityId"))
    } else {
        None
    };
    let slots = if op.kind == ResponseKind::Act {
        data.get("slots").filter(|v| !v.is_null())
    } else {
        None
    };
    let permitted = |v: &SqlCell| {
        v.as_str()
            .is_some_and(|id| input.entity_ids.iter().any(|p| p == id))
    };
    if direct
        .filter(|v| truthy(Some(v)))
        .is_some_and(|v| !permitted(v))
        || slots.is_some_and(|s| {
            ["itemId", "instrumentId", "recipientId"]
                .iter()
                .filter_map(|k| s.get(k))
                .filter(|v| truthy(Some(v)))
                .any(|v| !permitted(v))
        })
    {
        return Ok(Some(ComponentResult::prepare(
            false,
            "unpermitted-target",
            "The requested target was not in this decision context.".into(),
            budget,
        )?));
    }
    let event_contact = |target: &str| {
        input.native.as_ref()
            .and_then(|native| native.event_links.as_ref().map(|links| (native, links)))
            .map(|(native, links)| links.current(
                core.state, &input.reads.current, &native.sources, Some(target),
            ))
            .transpose()
            .map(Option::flatten)
    };
    if op.kind == ResponseKind::Talk
        && data.get("addresseeRole").and_then(SqlCell::as_str) == Some("event-body")
        && let Some(target) = direct.and_then(SqlCell::as_str)
        && event_contact(target)? != Some(true)
    {
        return Ok(Some(ComponentResult::prepare(
            false, "stale-body", "The observed body is no longer the same current observation.".into(), budget,
        )?));
    }
    if let Some(slots) = slots {
        let invalid_tool = ["itemId", "instrumentId"].iter().any(|&role| {
            slots
                .get(role)
                .filter(|value| truthy(Some(value)))
                .is_some_and(|value| {
                    !value.as_str().is_some_and(|id| {
                        (role == "instrumentId" && id == actor)
                            || core
                                .state
                                .physical
                                .entities
                                .get(id)
                                .is_some_and(|entity| entity.item.is_some())
                    })
                })
        });
        if invalid_tool
            || slots
                .get("recipientId")
                .filter(|v| truthy(Some(v)))
                .is_some_and(|v| {
                    !v.as_str()
                        .and_then(|id| core.state.physical.entities.get(id))
                        .is_some_and(|e| e.actor.is_some())
                })
        {
            return Ok(Some(ComponentResult::prepare(false,"invalid-slot","An item or tool reference must name an item, and a recipient must name a living being.".into(),budget)?));
        }
        let slots: IntentSlots = decode(slots)?;
        if !slots.named_times_valid(&core.state.installed) {
            return Ok(Some(ComponentResult::prepare(
                false,
                "invalid-slot",
                "That stopping time is not one this world names.".into(),
                budget,
            )?));
        }
    }
    let kind = data.get("kind").and_then(SqlCell::as_str);
    let known = op.kind == ResponseKind::Act && kind == Some("known");
    let steps = if op.kind == ResponseKind::Plan {
        data.get("steps").and_then(SqlCell::as_array).ok_or(ExecutionError::Invariant)?
    } else {
        &[]
    };
    let watch_subject = (op.kind == ResponseKind::Plan)
        .then(|| data.get("watch").and_then(|watch| watch.get("subjectId")).and_then(SqlCell::as_str))
        .flatten();
    let choices = || steps.iter().chain(known.then_some(data)).filter_map(|step| {
        step.get("actionId").and_then(SqlCell::as_str).and_then(|id| input.actions.get(id))
    });
    let proposal = (op.kind == ResponseKind::Act && kind == Some("proposal"))
        .then(|| attempts.iter().find(|attempt| attempt.operation_id.as_deref() == Some(op.local_id)))
        .flatten();
    let literal = proposal.and_then(|attempt| attempt.approach.as_deref());
    let targets = || {
        choices()
            .filter_map(|choice| choice.invocation.as_ref())
            .flat_map(|command| raw_targets(command, actor))
            .chain(choices()
                .filter_map(|choice| choice.handover.as_ref())
                .filter(|choice| known && choice.requires_current_contact())
                .map(crate::handover::NpcHandover::target))
            .chain(if op.kind == ResponseKind::Act {
                direct.and_then(SqlCell::as_str)
            } else {
                None
            })
            .chain(
                slots
                    .and_then(|v| v.get("recipientId"))
                    .and_then(SqlCell::as_str),
            )
    };
    let invocation = op.data.get("invocation");
    let installed = &core
        .state
        .installed
        .occurrence_rules
        .value()
        .response
        .offers
        .installed_requests;
    let form = invocation
        .and_then(|i| i.get("family"))
        .and_then(SqlCell::as_str)
        .and_then(|id| installed.iter().find(|r| r.id == id));
    let parameters = invocation
        .and_then(|i| i.get("parameters"))
        .and_then(SqlCell::as_object);
    let personal_place = |field: &str, id: &str| {
        form.zip(parameters).is_some_and(|(form, fields)| {
            input
                .form_values
                .iter()
                .any(|v| v.kind == "place" && v.permits(&form.id, field, id, fields))
        })
    };
    if let Some((form, fields)) = form.zip(parameters) {
        for (key, value) in fields {
            if !crate::worlds::base_request_forms::fields::sourced(form, key) {
                continue;
            }
            if let Some(id) = value.as_str() {
                if form
                    .fields
                    .get(key)
                    .is_some_and(|f| crate::worlds::base_request_forms::is_remembered_place(key, f))
                    && input.entity_ids.iter().any(|entity| entity == id)
                {
                    continue;
                }
                let issued = input
                    .form_values
                    .iter()
                    .find(|v| v.permits(&form.id, key, id, fields));
                if !issued
                    .map(|v| v.current(core.state, actor, budget))
                    .transpose()?
                    .unwrap_or(false)
                {
                    return Ok(Some(ComponentResult::prepare(
                        false,
                        "stale-selection",
                        "This selection is no longer available.".into(),
                        budget,
                    )?));
                }
            }
        }
    }
    let roles = || {
        form.into_iter()
            .flat_map(|f| f.fields.iter())
            .filter(|(_, f)| f.kind == crate::worlds::base_decision_offers::FieldKind::Entity)
            .filter_map(|(key, _)| {
                invocation?
                    .get("parameters")?
                    .get(key)?
                    .as_str()
                    .filter(|id| !personal_place(key, id))
            })
    };
    let items = || {
        invocation
            .and_then(|i| i.get("itemId"))
            .and_then(SqlCell::as_str)
            .into_iter()
            .chain(
                ["itemId", "instrumentId"]
                    .into_iter()
                    .filter_map(|key| slots?.get(key)?.as_str()),
            )
    };
    for id in roles().chain(items()) {
        if !input.entity_ids.iter().any(|permitted| permitted == id)
            || input
                .lots
                .get(id)
                .map(|stamp| stamp.current(core.state, actor, id))
                .transpose()?
                .is_some_and(|current| !current)
        {
            return Ok(Some(ComponentResult::prepare(
                false,
                "stale-selection",
                "This selection is no longer available.".into(),
                budget,
            )?));
        }
    }
    let law = core.state.installed.account_law();
    let scope = crate::reception::CurrentBodyReadScope::prepare(
        &core.state.reception,
        &core.state.physical.entities,
        &core.state.installed,
        &core.state.experience,
        &law,
        actor,
    )?;
    for subject in choices().filter_map(|choice| choice.approach.as_deref()).chain(literal) {
        let id = subject.id.as_str();
        let current = scope.as_ref().map(|scope| scope.observed(id, "body")).transpose()?.flatten();
        if event_contact(id)? == Some(false)
            || current.is_none_or(|body| body.field.id != subject.lease)
            || input.entity_leases.get(id).is_some_and(|lease| *lease != subject.lease)
            || core.state.physical.entities.get(id).is_none_or(|entity| entity.physical_life() != subject.life)
            || !target_current(core, actor, id, Some(&subject.episode))
            || direct.and_then(SqlCell::as_str).is_some_and(|supplied| supplied != id)
        {
            return Ok(Some(ComponentResult::prepare(
                false, "stale-body", "The observed body is no longer the same current observation.".into(), budget,
            )?));
        }
        if subject.literal_work.as_ref().is_some_and(|work| !work.current(core.state, actor)) {
            return Ok(Some(ComponentResult::prepare(
                false, "stale-plan", "The current task changed.".into(), budget,
            )?));
        }
    }
    // A literal description can bind a target through its native command
    // even when the response did not supply a separate target field.
    for target in watch_subject.into_iter().chain(
        proposal.into_iter().flat_map(|attempt| &attempt.commands)
            .flat_map(|command| raw_targets(command, actor)),
    ) {
        if event_contact(target)? == Some(false) {
            return Ok(Some(ComponentResult::prepare(
                false, "stale-body", "The observed body is no longer the same current observation.".into(), budget,
            )?));
        }
    }
    for target in targets().chain(roles()) {
        if event_contact(target)? == Some(false) {
            return Ok(Some(ComponentResult::prepare(
                false, "stale-body", "The observed body is no longer the same current observation.".into(), budget,
            )?));
        }
        if let Some(lease) = input.entity_leases.get(target) {
            let current = scope
                .as_ref()
                .map(|s| s.observed(target, "body"))
                .transpose()?
                .flatten();
            if current.map(|v| v.field.id.as_str()) != Some(lease.as_str()) {
                return Ok(Some(ComponentResult::prepare(
                    false,
                    "stale-body",
                    "The observed body is no longer the same current observation.".into(),
                    budget,
                )?));
            }
        }
    }
    if let Some(expected) = &input.expected_encounters {
        for target in targets() {
            let value = expected.get(target).cloned();
            if !target_current(core, actor, target, Some(&value)) {
                return Ok(Some(ComponentResult::prepare(
                    false,
                    "stale-encounter",
                    "The referenced target encounter changed.".into(),
                    budget,
                )?));
            }
        }
    }
    Ok(None)
}
fn plan(
    core: &CoreMutation<'_>,
    actor: &str,
    id: &str,
    commands: Vec<NativeCommand>,
    mode: PlanMode,
    goal: Option<String>,
    revision: Option<u64>,
) -> Result<ActionIntent, ExecutionError> {
    let revision = revision.unwrap_or(
        core.state
            .physical
            .entities
            .get(actor)
            .and_then(|e| e.actor.as_ref())
            .ok_or(ExecutionError::MissingActor)?
            .agency
            .plan
            .as_ref()
            .map_or(0, |p| p.revision),
    );
    Ok(ActionIntent::Plan(PlanEditInput {
        id: id.into(),
        actor_id: actor.into(),
        commands,
        mode,
        expected_revision: revision,
        goal_id: goal,
        step_reasons: None,
        item_inputs: None,
        watch: None,
    }))
}
/// A single bound request either commits through its native immediate owner or
/// enters the shared work queue. Only the latter can change current work.
pub(super) fn selected(
    core: &CoreMutation<'_>,
    command: NativeCommand,
    mode: PlanMode,
    declared: Option<&str>,
    budget: &ByteBudget,
) -> Result<ActionIntent, ExecutionError> {
    let mode_name = match mode {
        PlanMode::Enqueue => "enqueue",
        PlanMode::Replace => "replace",
        PlanMode::Interrupt => "interrupt",
    };
    if declared.is_some_and(|v| v != mode_name) {
        return result(
            false,
            "activity-choices",
            "The requested activity and action must choose the same handling of current work.",
            budget,
        );
    }
    if matches!(
        command,
        NativeCommand::Teach { .. }
            | NativeCommand::Handover { .. }
            | NativeCommand::TransferItem { .. }
            | NativeCommand::Cancel { .. }
            | NativeCommand::WithdrawAttempt { .. }
            | NativeCommand::Ranged {
                intent: crate::commands::RangedIntent::Release { .. },
                ..
            }
    ) || matches!(mode, PlanMode::Enqueue)
        && matches!(
            command,
            NativeCommand::InspectInventory { .. }
                | NativeCommand::Drop { .. }
                | NativeCommand::Equipment { .. }
                | NativeCommand::Eat { .. }
                | NativeCommand::TransferStock { .. }
                | NativeCommand::Coaching { .. }
                | NativeCommand::LearnRecord { .. }
        )
    {
        return Ok(ActionIntent::Command(command));
    }
    let actor = command.envelope().actor_id.clone();
    let id = command.envelope().id.clone();
    plan(core, &actor, &id, vec![command], mode, None, None)
}

enum CommandOrigin {
    /// A native-issued action selected for a plan step by its opaque alias.
    Catalogue,
    ImmediateCatalogue,
    Proposal,
}

fn supported(
    raw: &SqlCell,
    actor: &str,
    id: &str,
    origin: CommandOrigin,
    budget: &ByteBudget,
) -> Result<Result<NativeCommand, ActionIntent>, ExecutionError> {
    Ok(match command(raw, actor, id, origin, budget)? {
        Some(command) => Ok(command),
        None => Err(result(
            false,
            "unsupported-action",
            "That action family is not available in this native execution scope.",
            budget,
        )?),
    })
}
fn fulfillment(value: &SqlCell, description: &JsText) -> bool {
    let text = |key: &str, max| {
        value
            .get(key)
            .and_then(SqlCell::as_text)
            .is_some_and(|v| !v.trim_is_empty() && v.units_len() <= max)
    };
    let Some(verdict) = value
        .get("verdict")
        .and_then(SqlCell::as_str)
        .filter(|v| ["exact", "partial", "confirm"].contains(v))
    else {
        return false;
    };
    let Some(supported) = value.get("supported").and_then(SqlCell::as_array) else {
        return false;
    };
    let Some(omitted) = value.get("omitted").and_then(SqlCell::as_array) else {
        return false;
    };
    value.get("requested").and_then(SqlCell::as_text) == Some(description)
        && text("requested", 500)
        && text("executableDescription", 1000)
        && text("reason", 1000)
        && supported.len() <= 8
        && supported.iter().all(|v| {
            v.as_text()
                .is_some_and(|v| !v.trim_is_empty() && v.units_len() <= 500)
        })
        && omitted.len() <= 8
        && omitted.iter().all(|v| {
            ["requirement", "reason"].iter().all(|k| {
                v.get(k)
                    .and_then(SqlCell::as_text)
                    .is_some_and(|t| !t.trim_is_empty() && t.units_len() <= 500)
            })
        })
        && (verdict != "exact" || omitted.is_empty())
        && (verdict != "partial" || !omitted.is_empty())
}
pub(super) fn prepare(
    core: &mut CoreMutation<'_>,
    bindings: &ResponseBindings,
    response_id: &str,
    op: &ResponseOperation<'_>,
    initial_generation: u64,
    language: Option<NormalizedAttempt<'_>>,
    attempt_bindings: &[ResponseAttemptBinding],
    budget: &ByteBudget,
) -> Result<ActionIntent, ExecutionError> {
    let actor = bindings.actor_id();
    let data = op.data;
    let input = &bindings.input;
    let id = format!("{response_id}:{}", op.local_id);
    if op.kind == ResponseKind::Act && data.get("kind").and_then(SqlCell::as_str) == Some("route") {
        let stale = || result(false, "route-changed", "The journey has changed.", budget);
        let Some((action_id, (revision, offered))) = bindings
            .native_guard()
            .and_then(|g| Some((g.own_action.as_deref()?, g.route_decision?)))
        else {
            return stale();
        };
        let now = core.state.physical.header.sim_time;
        let Some(entity) = core.state.physical.entities.get(actor) else {
            return stale();
        };
        let Some(action) = entity.actor.as_ref()
            .and_then(|a| a.action.as_ref())
            .filter(|a| a.id == action_id)
        else {
            return stale();
        };
        let Some((_, mut choice)) = action.due_route_choice(now).filter(|(r, _)| *r == revision)
        else {
            return stale();
        };
        let decision = data.get("decision").and_then(SqlCell::as_str);
        let current = action.route_advice(core.state, entity, choice);
        if current.arrival != offered.arrival && decision != Some("decline") {
            // The actor may still decline. An old approval or wait cannot
            // settle a different tradeoff. Retire only this opportunity.
            choice.review_at = None;
            core.physical()
                .set_route_decision(actor, action_id, false, Some(choice))?;
            return result(
                true,
                "route-review",
                "The timing changed. Reconsider the journey.",
                budget,
            );
        }
        match decision {
            Some("wait") => {
                let at = now
                    + data
                        .get("reviewAfterSeconds")
                        .and_then(SqlCell::as_f64)
                        .ok_or(ExecutionError::Invariant)?;
                if !at.is_finite() || at <= now {
                    return stale();
                }
                choice.review_at = Some(current.next_change.map_or(at, |change| change.min(at)));
                core.physical()
                    .set_route_decision(actor, action_id, false, Some(choice))?;
            }
            Some("decline") => {
                let raw = serde_json::json!({"type":"cancel","id":id,"actorId":actor,"expectedActionId":action_id});
                let cmd = serde_json::from_str(&raw.to_string())
                    .map_err(|_| ExecutionError::Invariant)?;
                return Ok(ActionIntent::Command(cmd));
            }
            Some(decision @ ("quickest" | "avoid")) => {
                let avoid = decision == "avoid";
                if avoid && choice.alternative.is_none() {
                    return stale();
                }
                choice.selected = Some(avoid);
                choice.review_at = None;
                core.request_route_choice(actor, action_id, choice, &[], budget)?;
            }
            _ => return stale(),
        }
        return result(true, "route-decision", "Travel decision recorded.", budget);
    }
    if op.kind == ResponseKind::Talk {
        let target = data.get("addresseeEntityId").filter(|v| truthy(Some(v)));
        let valid = target.is_none_or(|v| {
            v.as_str().is_some_and(|id| {
                input.entity_ids.iter().any(|p| p == id)
                    && core.state.physical.entities.get(id).is_some()
            })
        });
        let text = op.text("text").ok_or(ExecutionError::Invariant)?;
        if text.trim_is_empty()
            || text.units_len() > crate::speech::GENERATED_SPEECH_UTF16_LIMIT
            || !valid
        {
            return result(
                false,
                "invalid-speech",
                if valid {
                    "Speech must contain 1–1200 characters."
                } else {
                    "talk.addresseeEntityId must be null for ambient speech or a permitted existing entity ID."
                },
                budget,
            );
        }
        let mut raw = IndexMap::new();
        raw.insert("id".into(), id.as_str().into());
        raw.insert("actorId".into(), actor.into());
        raw.insert("type".into(), "say".into());
        raw.insert("text".into(), text.clone().into());
        if let Some(name) = op.text("selfIntroduction").filter(|name| !name.is_empty()) {
            raw.insert("selfIntroduction".into(), name.clone().into());
        }
        raw.insert(
            "volume".into(),
            data.get("volume").ok_or(ExecutionError::Invariant)?.clone(),
        );
        if let Some(target) = target {
            raw.insert("targetId".into(), target.clone());
            raw.insert(
                "targetRole".into(),
                if data.get("addresseeRole").and_then(SqlCell::as_str) == Some("remembered") {
                    "remembered".into()
                } else {
                    "body".into()
                },
            );
        }
        if let Some(report) = data.get("directions").filter(|value| !value.is_null()) {
            let remembered = report.get("rememberedPlaceId").and_then(SqlCell::as_str)
                .and_then(|key| bindings.remembered_direction_current(core.state, key));
            let passage = report.get("passage").and_then(SqlCell::as_text);
            if let Some((place, passage)) = remembered.zip(passage) {
                let words = text.borrowed().trimmed();
                let phrase = passage.borrowed().trimmed();
                let len = phrase.units_len();
                let at = (!phrase.is_empty() && len <= crate::reception::PLACE_LABEL_UTF16_LIMIT)
                    .then(|| words.find_from(phrase, 0)).flatten()
                    .filter(|at| words.find_from(phrase, *at + 1).is_none());
                if let Some(start) = at {
                    let position = &place.point;
                    raw.insert("directions".into(), SqlCell::Object(IndexMap::from([
                        ("start".into(), SqlCell::from(start as u64)),
                        ("end".into(), SqlCell::from((start + len) as u64)),
                        ("observedAt".into(), SqlCell::from(place.at)),
                        ("point".into(), SqlCell::Object(IndexMap::from([
                            ("x".into(), SqlCell::from(position.x)), ("y".into(), SqlCell::from(position.y)),
                            ("z".into(), SqlCell::from(position.z)),
                            ("surfaceId".into(), SqlCell::from(position.surface_id.as_str())),
                        ]))),
                    ])));
                }
            }
        }
        return Ok(ActionIntent::Command(decode(&SqlCell::Object(raw))?));
    }
    let kind = data
        .get("kind")
        .and_then(SqlCell::as_str)
        .ok_or(ExecutionError::Invariant)?;
    let invalid = (kind != "invoke" && truthy(data.get("invocation")))
        || (kind != "proposal" && truthy(data.get("slots")))
        || (truthy(data.get("rememberedPlaceId"))
            && (kind != "proposal"
                || truthy(data.get("targetEntityId"))
                || truthy(data.get("slots"))))
        || match kind {
            "invoke" => {
                !truthy(data.get("invocation"))
                    || ["actionId", "verb", "targetEntityId", "description"]
                        .iter()
                        .any(|k| truthy(data.get(k)))
            }
            "known" => {
                !truthy(data.get("actionId"))
                    || ["verb", "targetEntityId", "description"]
                        .iter()
                        .any(|k| truthy(data.get(k)))
            }
            "expression" => {
                !truthy(data.get("verb"))
                    || ["actionId", "description"]
                        .iter()
                        .any(|k| truthy(data.get(k)))
            }
            "proposal" => {
                !truthy(data.get("description"))
                    || op.text("description").is_some_and(|t| t.units_len() > 500)
                    || ["actionId", "verb"].iter().any(|k| truthy(data.get(k)))
            }
            _ => true,
        };
    if invalid {
        return result(
            false,
            "invalid-action-response",
            "The proposed action fields do not match its kind.",
            budget,
        );
    }
    let mode = mode(data)?;
    let stale = || !matches!(mode, PlanMode::Enqueue) && initial_generation != input.expected_plan;
    match kind {
        "expression" => Ok(ActionIntent::Expression),
        "invoke" => Ok(ActionIntent::Invoke),
        "known" => {
            let Some(choice) = op
                .text("actionId")
                .and_then(JsText::as_unicode)
                .and_then(|id| input.actions.get(id))
            else {
                return result(
                    false,
                    "unoffered-action",
                    "The proposed action was not offered.",
                    budget,
                );
            };
            if let Some(handover) = &choice.handover {
                // Show's exact command checks what can be displayed. Stock in
                // use may still be displayed without moving it.
                let showing = matches!(handover, crate::handover::NpcHandover::Show { .. });
                let current = handover
                    .source()
                    .is_none_or(|source| source.source_current(core.state, actor))
                    && (showing || handover.offered_lots().iter().all(|lot| {
                        crate::handover::trade_lot_current(core.state, actor, lot, true)
                    }))
                    && handover.trade_evidence().is_none_or(|evidence| {
                        evidence.current(core.state, actor, handover.target())
                    });
                if !current {
                    return result(
                        false,
                        "stale-gift-evidence",
                        crate::worlds::base_handover::GIFT_COPY.unavailable,
                        budget,
                    );
                }
                // Creating and answering an offer both leave existing work alone.
                // Consent execution still validates current sight, reach and stock.
                return Ok(ActionIntent::Command(NativeCommand::npc_handover(
                    actor, id, handover, budget,
                )?));
            }
            if let Some(raw) = choice.invocation.as_ref().filter(|raw| {
                raw.get("type").and_then(SqlCell::as_str) == Some("say")
                    && raw.get("publicAppeal").and_then(SqlCell::as_str).is_some()
            }) {
                // Public speech is an immediate utterance, independent of
                // another activity. It never edits or replaces chosen work.
                return Ok(match supported(raw, actor, &id, CommandOrigin::ImmediateCatalogue, budget)? {
                    Ok(command) => ActionIntent::Command(command),
                    Err(result) => result,
                });
            }
            if let Some((code, message)) = work_refusal(
                !choice.expected_work.current(core.state, actor) || stale(),
                choice.transition,
                mode,
            ) {
                return result(false, code, message, budget);
            }
            if let Some(choice) = &choice.learned {
                return learned_invocation(core, actor, id, choice, None, budget);
            }
            if let Some(raw) = &choice.invocation {
                let selected = match supported(raw, actor, &id, CommandOrigin::ImmediateCatalogue, budget)? {
                    Ok(command) => command,
                    Err(result) => return Ok(result),
                };
                if let NativeCommand::Eat { item_id, .. } = &selected {
                    if mode != PlanMode::Enqueue {
                        return result(false, "work-transition", "Choose this action on its own.", budget);
                    }
                    let current = choice.owned_portion
                        .map(|lot| lot.current(core.state, actor, item_id))
                        .transpose()?;
                    if current != Some(true) {
                        return result(false, "stale-selection", "This selection is no longer available.", budget);
                    }
                }
                self::selected(core, selected, mode, None, budget)
            } else {
                let mut message: JsText = if let Some(purpose) = &choice.purpose {
                    let mut text: JsText = "Selected purpose: ".into();
                    text.push_text(&purpose.description);
                    text.push_str(". Existing behavior continues.");
                    text
                } else {
                    "Existing behavior continues.".into()
                };
                let storage = budget.reserve(
                    message.heap_bytes().ok_or(ExecutionError::Capacity)? + "continued".len(),
                )?;
                Ok(ActionIntent::Complete(ComponentResult {
                    outcome: Outcome {
                        ok: true,
                        code: "continued".into(),
                        message: std::mem::take(&mut message),
                        spent: None,
                        outputs: None,
                        recipe_id: None,
                        item_id: None,
                        entity_id: None,
                        goal_id: None,
                        plan_id: None,
                        action_id: None,
                    },
                    storage,
                }))
            }
        }
        "proposal" => {
            let description = op.text("description").ok_or(ExecutionError::Invariant)?;
            let target = op
                .text("targetEntityId")
                .and_then(JsText::as_unicode)
                .filter(|id| !id.is_empty());
            let slots = data
                .get("slots")
                .filter(|v| !v.is_null())
                .map(decode::<IntentSlots>)
                .transpose()?;
            let matches = || {
                attempt_bindings.iter().filter(|b| {
                    b.operation_id.as_deref() == Some(op.local_id) && &b.description == description
                })
            };
            let binding = if matches().count() == 1 {
                matches().next()
            } else {
                None
            };
            if let Some(message) = binding.and_then(|binding| binding.navigation_technical.as_ref()) {
                return Ok(ActionIntent::Complete(ComponentResult::prepare(
                    false, crate::commands::NAVIGATION_TECHNICAL, message.into(), budget,
                )?));
            }
            if let Some(binding) = binding.filter(|b| b.resolution.is_some()) {
                let resolution = binding
                    .resolution
                    .as_ref()
                    .ok_or(ExecutionError::Invariant)?;
                let reason = resolution
                    .value()
                    .get("reason")
                    .and_then(SqlCell::as_text)
                    .ok_or(ExecutionError::Invariant)?;
                let held = if binding.keep == Some(true) {
                    Some(
                        crate::plans::defer_attempt(
                            core,
                            actor,
                            DeferredIntent {
                                id: &id,
                                language: language.ok_or(ExecutionError::Invariant)?,
                                target_entity_id: target,
                                mode,
                                slots: slots.as_ref(),
                                resolution: Some(resolution),
                            },
                            budget,
                        )?
                        .into_parts(),
                    )
                } else {
                    None
                };
                let mut message = reason.clone();
                if let Some((outcome, _)) = &held {
                    if !outcome.ok {
                        message.push_str(" ");
                        message.push_text(&outcome.message);
                    }
                }
                let code = resolution
                    .value()
                    .get("category")
                    .and_then(SqlCell::as_str)
                    .ok_or(ExecutionError::Invariant)?;
                return Ok(ActionIntent::Complete(ComponentResult::prepare(
                    false,
                    code,
                    (&message).into(),
                    budget,
                )?));
            }
            let Some(binding) = binding else {
                return Ok(ActionIntent::Complete(ComponentResult::from_parts(
                    crate::plans::defer_attempt(
                        core,
                        actor,
                        DeferredIntent {
                            id: &id,
                            language: language.ok_or(ExecutionError::Invariant)?,
                            target_entity_id: target,
                            mode,
                            slots: slots.as_ref(),
                            resolution: None,
                        },
                        budget,
                    )?
                    .into_parts(),
                )));
            };
            if let Some(place) = op.text("rememberedPlaceId").and_then(JsText::as_unicode)
                && bindings
                    .remembered_move_current(core.state, place, description)
                    .is_none()
            {
                return result(
                    false,
                    "stale-remembered-place",
                    super::run::remembered_unavailable(),
                    budget,
                );
            }
            if binding.manifest_revision != Some(core.state.installed.manifest.revision) {
                return result(
                    false,
                    "stale-mechanics",
                    "Mechanics changed after this action was interpreted.",
                    budget,
                );
            }
            if !targets_current(
                core,
                actor,
                &binding.commands,
                binding.target_episodes.as_ref(),
            ) {
                return result(
                    false,
                    "stale-encounter",
                    "The interpreted target encounter changed.",
                    budget,
                );
            }
            if target.is_some_and(|target| {
                binding
                    .commands
                    .iter()
                    .any(|raw| raw_subjects(raw).any(|id| id != target))
            }) {
                return result(
                    false,
                    "target-mismatch",
                    "The explicit target does not match the resolved native action.",
                    budget,
                );
            }
            let Some(fulfillment) = binding
                .fulfillment
                .as_ref()
                .filter(|f| fulfillment(f, description))
            else {
                return result(
                    false,
                    "invalid-fulfillment",
                    "The action fulfillment report is invalid.",
                    budget,
                );
            };
            if fulfillment.get("verdict").and_then(SqlCell::as_str) == Some("confirm") {
                return result(
                    false,
                    "unsupported-action",
                    "Held action revisions are not available in this native execution scope.",
                    budget,
                );
            }
            if stale() {
                return result(
                    false,
                    "stale-plan",
                    "The current native task changed.",
                    budget,
                );
            }
            let mut commands = Vec::with_capacity(binding.commands.len());
            for (index, raw) in binding.commands.iter().enumerate() {
                let command_id = if binding.commands.len() == 1
                    && raw.get("type").and_then(SqlCell::as_str) == Some("cancel")
                {
                    id.clone()
                } else {
                    format!("{id}:{index}")
                };
                match supported(raw, actor, &command_id, CommandOrigin::Proposal, budget)? {
                    Ok(command) => commands.push(command),
                    Err(result) => return Ok(result),
                }
            }
            if let Some(slots) = slots
                .as_ref()
                .filter(|_| fulfillment.get("verdict").and_then(SqlCell::as_str) == Some("exact"))
            {
                let unmet = super::slots::unmet_slots(
                    &core.state.installed,
                    &binding.commands,
                    Some(slots.value()),
                );
                if unmet.iter().any(Option::is_some) {
                    let mut message: JsText = "The resolved action does not keep ".into();
                    for (i, part) in unmet.iter().flatten().enumerate() {
                        if i != 0 {
                            message.push_str(", ");
                        }
                        part.append_to(&mut message)
                    }
                    message.push_str(".");
                    return Ok(ActionIntent::Complete(ComponentResult::prepare(
                        false,
                        "slot-mismatch",
                        (&message).into(),
                        budget,
                    )?));
                }
            }
            if let Some(pref) = data.get("routePreference").and_then(SqlCell::as_str) {
                let [
                    command @ NativeCommand::Move {
                        goal: crate::commands::MoveGoal::Point(_),
                        ..
                    },
                ] = commands.as_mut_slice()
                else {
                    return result(
                        false,
                        "invalid-route",
                        "Choose a walking destination first.",
                        budget,
                    );
                };
                // Store the preference on the selected command, including its
                // ordered saved representation, before handing it to the plan.
                let mut fields: indexmap::IndexMap<String, SqlCell> =
                    serde_json::from_str(command.source_encoding())
                        .map_err(|_| ExecutionError::Invariant)?;
                fields.insert("routePreference".into(), pref.into());
                *command = decode(&SqlCell::Object(fields))?;
            }
            if commands.len() == 1 {
                self::selected(core, commands.remove(0), mode, None, budget)
            } else {
                plan(core, actor, &id, commands, mode, None, None)
            }
        }
        _ => Err(ExecutionError::Invariant),
    }
}
fn learned_invocation(
    core: &CoreMutation<'_>,
    actor: &str,
    id: String,
    choice: &crate::activity::LearnedSequenceChoice,
    reasons: Option<crate::plans::StepReasons>,
    budget: &ByteBudget,
) -> Result<ActionIntent, ExecutionError> {
    let copy = &crate::activity::LEARNED_ACTIVITY_COPY.unknown;
    let Some(method) = choice.source.current(core.state, actor, budget)? else {
        return result(false, copy.code, copy.message, budget);
    };
    let bindings = choice.selected.as_ref().unwrap_or_else(|| method.bindings());
    let (mut execution, mut funding) =
        crate::plans::ActivityExecution::initial_learned_sequence(&method, bindings, budget)?;
    funding.resize(
        funding.bytes().checked_add(actor.len())
            .and_then(|bytes| bytes.checked_add(reasons.heap_bytes()?))
            .ok_or(ExecutionError::Capacity)?,
    )?;
    execution.reasons = reasons;
    Ok(ActionIntent::RequestedActivity {
        input: crate::plans::RequestedActivityInput {
            id, actor_id: actor.to_owned(), mode: PlanMode::Enqueue, execution,
        },
        _funding: funding,
    })
}

pub(super) fn goal_ref(
    value: &SqlCell,
    dependencies: &[SqlCell],
    components: &IndexMap<String, Outcome>,
    offered: impl Fn(&str) -> bool,
) -> Option<Option<JsText>> {
    if value.is_null() {
        return Some(None);
    }
    let reference = value.as_text()?;
    if reference.starts_with_str("$") {
        let alias = reference.as_unicode()?.strip_prefix('$')?;
        if !dependencies.iter().any(|v| v.as_str() == Some(alias)) {
            return None;
        }
        return components
            .get(alias)
            .filter(|outcome| outcome.ok)
            .and_then(|o| o.goal_id.clone())
            .map(|id| Some(id.into()));
    }
    reference.as_unicode().filter(|id| offered(id)).map(|_| Some(reference.clone()))
}
pub(super) fn prepare_plan(
    core: &CoreMutation<'_>,
    bindings: &ResponseBindings,
    response_id: &str,
    op: &ResponseOperation<'_>,
    components: &IndexMap<String, Outcome>,
    budget: &ByteBudget,
) -> Result<ActionIntent, ExecutionError> {
    let data = op.data;
    let input = &bindings.input;
    let actor = bindings.actor_id();
    if data
        .get("goalId")
        .and_then(SqlCell::as_text)
        .is_some_and(|text| text.as_unicode().is_none() && text.unit_at(0) != Some(b'$' as u16))
    {
        let rule = &core
            .state
            .installed
            .ordinary_actions
            .value()
            .plan
            .invalid_goal;
        return result(false, &rule.code, &rule.message, budget);
    }
    let offered = |id: &str| bindings.goal_target_current(core.state, id);
    let Some(goal) = goal_ref(
        data.get("goalId").ok_or(ExecutionError::Invariant)?,
        op.requires_accepted,
        components,
        offered,
    ) else {
        return result(
            false,
            "unoffered-action",
            "Plan references require supplied actions and accepted goals.",
            budget,
        );
    };
    let steps = data
        .get("steps")
        .and_then(SqlCell::as_array)
        .ok_or(ExecutionError::Invariant)?;
    if steps.iter().any(|s| {
        s.get("actionId").filter(|v| !v.is_null()).is_some_and(|v| {
            v.as_str()
                .and_then(|id| input.actions.get(id))
                .is_none_or(|choice| choice.invocation.is_none() && choice.learned.is_none())
        })
    }) {
        return result(
            false,
            "unoffered-action",
            "Plan references require supplied actions and accepted goals.",
            budget,
        );
    }
    if data.get("mode").and_then(SqlCell::as_str) == Some("cancel") {
        let current = core
            .state
            .physical
            .entities
            .get(actor)
            .and_then(|e| e.actor.as_ref())
            .and_then(|a| a.agency.plan.as_ref())
            .map_or(0, |p| p.revision);
        if !steps.is_empty()
            || data.get("watch").is_some_and(|value| !value.is_null())
            || !data.get("goalId").is_some_and(SqlCell::is_null)
            || data.get("expectedRevision").and_then(SqlCell::as_u64) != Some(current)
        {
            return result(
                false,
                "invalid-plan",
                "Cancellation requires the current plan revision and no new steps or goal.",
                budget,
            );
        }
        return Ok(ActionIntent::CancelPlan);
    }
    for step in steps {
        if let Some(choice) = step
            .get("actionId")
            .and_then(SqlCell::as_str)
            .and_then(|id| input.actions.get(id))
        {
            if !choice.expected_work.current(core.state, actor) {
                return result(
                    false,
                    "stale-plan",
                    "The work affected by this choice changed.",
                    budget,
                );
            }
        }
    }
    let mode = mode(data)?;
    if steps
        .first()
        .and_then(|s| s.get("actionId"))
        .and_then(SqlCell::as_str)
        .and_then(|id| input.actions.get(id))
        .is_some_and(|c| c.transition != transition(mode))
    {
        return result(
            false,
            "work-transition",
            "The plan must preserve the selected first action’s handling of current work.",
            budget,
        );
    }
    let id = format!("{response_id}:{}", op.local_id);
    let mut commands = Vec::with_capacity(steps.len());
    let mut item_inputs = Vec::with_capacity(steps.len());
    let mut item_storage = budget.reserve(0)?;
    let mut step_reasons = Vec::with_capacity(steps.len());
    let _reasons = budget.reserve(crate::records::SqlCell::heap_bytes(data).ok_or(ExecutionError::Capacity)?)?;
    for (index, step) in steps.iter().enumerate() {
        let reason = if let Some(reason) = step.get("reasons").filter(|value| !value.is_null()) {
            let goals = reason.get("goalIds").and_then(SqlCell::as_array).ok_or(ExecutionError::Invariant)?;
            let mut ids = Vec::with_capacity(goals.len());
            for reference in goals {
                let Some(id) = goal_ref(reference, op.requires_accepted, components, offered)
                    .flatten().and_then(|id| id.as_unicode().map(str::to_owned)) else {
                    return result(false, "invalid-goal-reference", "Use a shown or already accepted intention.", budget);
                };
                ids.push(id);
            }
            Some(crate::plans::StepReasons {
                goal_ids: ids,
                independent: reason.get("independent").and_then(SqlCell::as_bool)
                    .ok_or(ExecutionError::Invariant)?,
            })
        } else {
            None
        };
        let choice = step.get("actionId").and_then(SqlCell::as_str).and_then(|id| input.actions.get(id));
        if let Some(learned) = choice.and_then(|choice| choice.learned.as_deref()) {
            if steps.len() != 1 || mode != PlanMode::Enqueue
                || data.get("watch").is_some_and(|watch| !watch.is_null())
            {
                return result(false, "unsupported-action", "Choose this activity on its own.", budget);
            }
            let current = core.state.physical.entities.get(actor).and_then(|entity| entity.actor.as_ref())
                .ok_or(ExecutionError::MissingActor)?.agency.plan.as_ref().map_or(0, |plan| plan.revision);
            if data.get("expectedRevision").and_then(SqlCell::as_u64) != Some(current) {
                return result(false, "stale-plan", "The current task changed.", budget);
            }
            let reason = reason.or_else(|| goal.and_then(|id| id.as_unicode().map(str::to_owned))
                .map(|goal| crate::plans::StepReasons { goal_ids: vec![goal], independent: false }));
            return learned_invocation(core, actor, id, learned, reason, budget);
        }
        step_reasons.push(reason);
        if let Some(raw) = choice.and_then(|choice| choice.invocation.as_ref()) {
            match supported(raw, actor, &format!("{id}:{index}"), CommandOrigin::Catalogue, budget)? {
                Ok(command) => commands.push(command),
                Err(result) => return Ok(result),
            }
            item_inputs.push(None);
            continue;
        }
        let prior = step.get("itemFromStep").and_then(SqlCell::as_u64)
            .and_then(|index| usize::try_from(index).ok())
            .and_then(|index| commands.get(index))
            .filter(|command| crate::plans::previous_item::can_supply(command));
        let (Some(prior), Some(kind @ ("eat" | "equip"))) =
            (prior, step.get("useItemAs").and_then(SqlCell::as_str))
        else {
            return result(false, "unsupported-action",
                "Choose an earlier step that can supply one exact item.", budget);
        };
        let producer = &prior.envelope().id;
        let (command, storage) = crate::plans::previous_item::bind(kind, &format!("{id}:{index}"), actor, producer, budget)?;
        item_storage.merge(storage)?;
        item_storage.resize(item_storage.bytes().checked_add(producer.len()).ok_or(ExecutionError::Capacity)?)?;
        item_inputs.push(Some(producer.clone()));
        commands.push(command);
    }
    let prepared_watch = if let Some(watch) = data.get("watch").filter(|value| !value.is_null()) {
        let subject = watch
            .get("subjectId")
            .and_then(SqlCell::as_str)
            .ok_or(ExecutionError::Invariant)?;
        let place = watch
            .get("placeLabel")
            .and_then(SqlCell::as_text)
            .ok_or(ExecutionError::Invariant)?;
        let rules = &core.state.installed.ordinary_actions.value().plan;
        let refusal = rules
            .watch
            .as_ref()
            .map_or(&rules.unsupported_capability, |rules| &rules.unavailable);
        let Some(place_id) = crate::plans::watch_place_id(core.state, actor, place)
            .filter(|_| bindings.proposal_target_name(subject).is_some())
        else {
            return result(false, &refusal.code, &refusal.message, budget);
        };
        if !matches!(commands.as_slice(), [NativeCommand::Move { .. }]) {
            return result(
                false,
                &rules.invalid_command.code,
                &rules.invalid_command.message,
                budget,
            );
        }
        let _input = budget.reserve(subject.len() + place_id.len() + 256)?;
        let watch = crate::plans::WatchRequest {
            subject_id: subject.to_owned(),
            place_id: place_id.to_owned(),
            trigger: decode(watch.get("trigger").ok_or(ExecutionError::Invariant)?)?,
            until: watch.get("until").and_then(SqlCell::as_f64),
        };
        let Some(watch) = crate::plans::WatchControl::prepare(core.state, actor, &watch, budget)?
        else {
            return result(false, &refusal.code, &refusal.message, budget);
        };
        Some(watch)
    } else {
        None
    };
    let mut intent = plan(
        core,
        actor,
        &id,
        commands,
        mode,
        goal.and_then(|id| id.as_unicode().map(str::to_owned)),
        data.get("expectedRevision").and_then(SqlCell::as_u64),
    )?;
    if let ActionIntent::Plan(input) = &mut intent {
        input.watch = prepared_watch;
        if step_reasons.iter().any(Option::is_some) {
            input.step_reasons = Some(step_reasons);
        }
        if item_inputs.iter().any(Option::is_some) {
            input.item_inputs = Some(item_inputs);
        }
    }
    Ok(intent)
}
