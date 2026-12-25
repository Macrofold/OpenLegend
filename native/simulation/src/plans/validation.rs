//! Current-format ordinary frontiers use the same finite bounds and reference
//! rules as Source validateAgency. Activity graphs remain a separate family.
use super::*;
use crate::install::InstallError;
use crate::values::is_safe_record_id;

/// Discovery also describes current syntax with no selected physical executor.
/// A prepared option is not an executable frontier or a permission to queue it.
pub(crate) fn valid_choice_command(
    command: &NativeCommand,
    world: &crate::simulation::InstalledWorld,
) -> bool {
    match command {
        NativeCommand::Strike {
            target_id,
            definition_id,
            weapon_item_id,
            ..
        } => {
            is_safe_record_id(target_id)
                && is_safe_record_id(definition_id)
                && weapon_item_id.as_deref().is_none_or(is_safe_record_id)
        }
        NativeCommand::InspectInventory { .. } => true,
        _ => valid_command(command, world),
    }
}

pub(crate) fn valid_command(
    command: &NativeCommand,
    world: &crate::simulation::InstalledWorld,
) -> bool {
    match command {
        NativeCommand::Monitor { category, .. } => {
            crate::commands::monitor_category(world, category).is_some()
        }
        NativeCommand::Construction { plan, .. } => {
            let (id, version, digest) = plan.family();
            plan.valid() && world.retained.structures.get(id).is_some_and(|entry| {
                entry.pin.version == version && entry.pin.digest == digest
                    && matches!((plan.as_ref(), &entry.rules),
                        (crate::assembly::construction::BoundaryPlan::Grounded { .. }, crate::assembly::family::FamilyRules::Boundary(_))
                        | (crate::assembly::construction::BoundaryPlan::Building { .. }, crate::assembly::family::FamilyRules::Building(_)))
            })
        }
        NativeCommand::PlaceHearth { definition, site, review_digest, .. } => {
            review_digest.is_none() && crate::hearth::valid_plan(definition, site)
                && world.retained.hearths.get(&definition.id).is_some_and(|meaning| &meaning.pin == definition)
        }
        NativeCommand::Move { goal: crate::commands::MoveGoal::Approach(goal), .. } => {
            !goal.storage && goal.valid()
        }
        NativeCommand::Move { goal: crate::commands::MoveGoal::Point(destination), .. }
        | NativeCommand::Evade { destination, .. } => {
            [destination.x, destination.y, destination.z]
                .iter()
                .all(|n| n.is_finite())
                && is_safe_record_id(&destination.surface_id)
        }
        NativeCommand::Follow {
            target_id,
            target_life,
            distance,
            parameters,
            envelope,
        } => {
            is_safe_record_id(target_id)
                && target_life.is_none_or(|life| life <= crate::identity::MAX_SAFE_INTEGER)
                && parameters
                    .distance(
                        &world.occurrence_rules.value().response.offers,
                        *distance,
                        0.0,
                        *target_id == envelope.actor_id,
                    )
                    .is_ok()
        }
        NativeCommand::Strike {
            target_id,
            target_life,
            definition_id,
            weapon_item_id,
            auto_equip,
            aim_point,
            envelope,
        } => {
            is_safe_record_id(target_id)
                && envelope.human_initiated != Some(true)
                && aim_point.is_none()
                && match (weapon_item_id, target_life, auto_equip) {
                    (None, None, None) => world
                        .retained
                        .native_strike_read
                        .contains_key(definition_id),
                    (Some(item), Some(life), Some(true)) => {
                        is_safe_record_id(item)
                            && *life <= crate::identity::MAX_SAFE_INTEGER
                            && world
                                .retained
                                .items
                                .get(definition_id)
                                .is_some_and(|definition| definition.melee_profile().is_some())
                    }
                    _ => false,
                }
        }
        NativeCommand::Ranged { intent, envelope } => {
            world.manifest.ranged_policy.is_some()
                && envelope.human_initiated.is_none()
                && intent
                    .npc_subject()
                    .is_some_and(|target| target != envelope.actor_id)
        }
        NativeCommand::Guard {
            envelope,
            facing: crate::commands::guard_input::GuardFacing::Subject { id, life },
            item_id,
            ..
        } => {
            envelope.human_initiated.is_none()
                && is_safe_record_id(id)
                && *life <= crate::identity::MAX_SAFE_INTEGER
                && is_safe_record_id(item_id)
        }
        NativeCommand::Guard {
            envelope,
            facing: crate::commands::guard_input::GuardFacing::Recent(threat),
            item_id,
            auto_equip,
        } => {
            envelope.human_initiated.is_none()
                && *auto_equip
                && is_safe_record_id(item_id)
                && threat.valid(world)
        }
        NativeCommand::StatusEffect {
            target_id,
            definition_id,
            ..
        } => is_safe_record_id(target_id) && is_safe_record_id(definition_id),
        NativeCommand::Fish {
            target_id, item_id, ..
        } => is_safe_record_id(target_id) && is_safe_record_id(item_id),
        NativeCommand::Pickup {
            target_id,
            item_id,
            quantity,
            ..
        } => {
            is_safe_record_id(target_id)
                && item_id.as_deref().is_none_or(is_safe_record_id)
                && quantity.is_none_or(|quantity| quantity > 0 && item_id.is_some())
        }
        NativeCommand::Craft { recipe_id, .. } => is_safe_record_id(recipe_id),
        NativeCommand::Cook {
            heat_id,
            definition,
            inputs,
            ..
        } => {
            is_safe_record_id(heat_id)
                && definition.is_valid()
                && crate::food_preparation::valid_inputs(inputs)
        }
        NativeCommand::TendFire {
            target_id,
            operation,
            item_id,
            ..
        } => {
            world.fire_care.is_some()
                && is_safe_record_id(target_id)
                && operation.admits_item(item_id.as_deref())
        }
        NativeCommand::Say {
            text,
            target_id,
            volume,
            public_appeal,
            directions,
            ..
        } => {
            !text.trim_is_empty()
                && public_appeal.is_none()
                && directions.is_none()
                && (text.units_len() as u64) <= world.speech_action.value().maximum_characters
                && target_id.as_ref().is_none_or(|id| is_safe_record_id(id))
                && volume
                    .as_ref()
                    .is_none_or(|v| world.acoustics.value().volume(v).is_some())
        }
        NativeCommand::ImpactBoundary { intent, grant, .. } => intent.valid() && grant.is_some(),
        NativeCommand::Eat { item_id, .. } => is_safe_record_id(item_id),
        NativeCommand::Gather {target_id,tool,..}=>is_safe_record_id(target_id) && tool.item_id.as_deref().is_none_or(is_safe_record_id),
        NativeCommand::TransferStock{request,..}=>request.definition.is_valid() && request.source!=request.destination &&
            is_safe_record_id(&request.source) && is_safe_record_id(&request.destination) && request.quantity>0,
        NativeCommand::EncounterPreference { .. }
        | NativeCommand::Handover { .. }
        | NativeCommand::Feed { .. }
        | NativeCommand::Drop { .. }
        | NativeCommand::Harvest {..}
            | NativeCommand::Express { .. }
                | NativeCommand::TransferItem { .. }
        | NativeCommand::Equipment { .. }
        | NativeCommand::Guard { .. }
        | NativeCommand::Coaching {..}
        | NativeCommand::PracticeShot { .. }
        | NativeCommand::ReleaseStrike { .. }
        | NativeCommand::Cancel { .. }
        | NativeCommand::WithdrawAttempt { .. }
        | NativeCommand::InspectInventory { .. }
        | NativeCommand::LearnRecord { .. }
        | NativeCommand::DescriptiveAct { .. }
        | NativeCommand::OperateGate { .. }
        | NativeCommand::TreatScar { .. } | NativeCommand::TreatInjury { .. } | NativeCommand::PlaceAssembly { .. }
        | NativeCommand::Teach { .. }
        | NativeCommand::Respawn { .. }
        | NativeCommand::ConfirmFinalBlow { .. } => false,
    }
}
fn valid_evidence(value: Option<&ResultEvidence>, actor: &str) -> bool {
    value.is_none_or(|value| value.validate(actor).is_ok())
}
fn step(
    step: &PlanStep,
    actor: &str,
    world: &crate::simulation::InstalledWorld,
) -> Result<(), InstallError> {
    if step.activity_key.as_ref().is_some_and(|key| {
        !crate::values::is_safe_record_text(key)
            || !(crate::worlds::base_request_forms::work::step_supported(&step.command)
                || super::activity::supports_single_invoke_command(&step.command)
                || step.command.is_learned_leaf())
    }) {
        return Err(InstallError::UnsupportedFamily("activity graph plan step"));
    }
    if !is_safe_record_id(&step.id)
        || step.command.envelope().id != step.id
        || step.command.envelope().actor_id != actor
        || match step.item_from_step.as_deref() {
            Some(from) => !super::previous_item::template(&step.command, from)
                || step.activity_key.is_some() || step.watch.is_some(),
            None => !valid_command(&step.command, world),
        }
        || !valid_evidence(step.result_evidence.as_ref(), actor)
        || (step.status == StepStatus::Running
            && !step
                .action_id
                .as_ref()
                .is_some_and(|id| is_safe_record_id(id)))
        || (matches!(
            step.status,
            StepStatus::Completed | StepStatus::Blocked | StepStatus::Cancelled
        ) && step.outcome.is_none())
        || step.target_episodes.as_ref().is_some_and(|episodes| {
            episodes.len() > 16
                || episodes.iter().any(|(id, episode)| {
                    !is_safe_record_id(id)
                        || episode.as_ref().is_some_and(|e| !is_safe_record_id(e))
                })
        })
    {
        return Err(InstallError::CurrentFormat);
    }
    if matches!(&step.command,NativeCommand::StatusEffect{resting_place_id,resting_bay,..}if resting_place_id.is_some()||resting_bay.is_some())
    {
        return Err(InstallError::UnsupportedFamily("rest-place plan binding"));
    }
    Ok(())
}
// Every path stops at a resolved node. The second pass marks its own path
// without recursion or an independent stack proportional to chain depth.
fn validate_goal_parents(
    rows: &[crate::state::Goal],
    goals: crate::state::GoalRead<'_>,
    budget: &crate::host::ByteBudget,
) -> Result<(), InstallError> {
    let _workspace = budget.reserve(rows.len()).map_err(|_| InstallError::Capacity)?;
    let mut mark = vec![0u8; rows.len()];
    let parent = |index: usize| -> Result<Option<usize>, InstallError> {
        rows[index].parent_id.as_deref().map(|id| {
            let position = goals.position(id).ok_or(InstallError::CurrentFormat)?;
            if !matches!(rows[position].status.as_str(), "active" | "paused") {
                return Err(InstallError::CurrentFormat);
            }
            Ok(position)
        }).transpose()
    };
    for start in 0..mark.len() {
        let mut current = Some(start);
        while let Some(index) = current {
            match mark[index] {
                0 => { mark[index] = 1; current = parent(index)?; }
                1 => return Err(InstallError::CurrentFormat),
                _ => break,
            }
        }
        let mut current = Some(start);
        while let Some(index) = current.filter(|&index| mark[index] == 1) {
            mark[index] = 2;
            current = parent(index)?;
        }
    }
    Ok(())
}

pub(crate) fn validate_installation(
    state: &crate::simulation::SimulationState,
    budget: &crate::host::ByteBudget,
) -> Result<(), InstallError> {
    let physical = &state.physical;
    let world = &state.installed;
    let activity_limits = &state.activity.limits;
    for id in physical.entities.ordered_ids() {
        let entity = physical
            .entities
            .get(id)
            .ok_or(InstallError::CurrentFormat)?;
        let Some(actor) = entity.actor.as_ref() else {
            continue;
        };
        let agency = &actor.agency;
        let limits = &world.agency_limits;
        if let Some(action) = actor.action.as_ref().filter(|action| action.is_visual_monitor()) {
            super::visual_monitor::validate_installed(state, entity, action)?;
        }
        attempts::validate_installed(&agency.attempts, limits)?;
        if !valid_evidence(agency.last_result_evidence.as_ref(), id)
            || agency.history.len() as u64 > limits.history
        {
            return Err(InstallError::CurrentFormat);
        }
        let goals = physical.entities.goal_reader(id).ok_or(InstallError::CurrentFormat)?;
        for goal in &agency.goals {
            if !is_safe_record_id(&goal.id)
                || !super::goals::valid_goal_support(goal)
                || goal.review_while_paused && (goal.status != "paused" || goal.review_at.is_none())
                || goal.review_at.is_some_and(|at| !at.is_finite() || at < 0.0)
                || goal.timing.is_some_and(|timing| !timing.valid())
                || goal.review_every_seconds.is_some_and(|every| {
                    !every.is_finite() || every <= 0.0 || goal.first_review_at().is_none_or(|at|
                        !(at + every).is_finite() || at + every <= at)
                })
                || goal.deferred_review.is_some_and(|cue| {
                    goal.first_review_at().zip(goal.review_every_seconds).is_none_or(|(first, every)| {
                        !cue.valid(first, every, physical.header.sim_time)
                    })
                })
                || goal.observed_cue.as_ref().is_some_and(|cue|
                    !cue.valid_saved(physical.header.sim_time, physical.header.sequence))
                || matches!(goal.status.as_str(), "completed" | "abandoned")
                    && (goal.review_at.is_some() || goal.parent_id.is_some() || goal.observed_cue.is_some() || goal.timing.is_some())
                || goal.details.as_ref().is_some_and(|details| !details.valid())
                || goal.objective.trim_is_empty()
                || goal.objective.units_len() > 500
                || !matches!(
                    goal.status.as_str(),
                    "active" | "paused" | "completed" | "abandoned"
                )
                || !matches!(goal.author.as_str(), "creator" | "actor" | "player" | "god")
                || !is_safe_record_id(&goal.source_id)
                || goal
                    .parent_id
                    .as_ref()
                    .is_some_and(|id| !is_safe_record_id(id))
                || goal
                    .completion
                    .as_ref()
                    .is_some_and(|c| c != "actor-declared")
            {
                return Err(InstallError::CurrentFormat);
            }
        }
        validate_goal_parents(&agency.goals, goals, budget)?;
        if let Some(places) = &agency.places {
            if places.len() as u64 > limits.places {
                return Err(InstallError::CurrentFormat);
            }
            for (index, place) in places.iter().enumerate() {
                if !is_safe_record_id(&place.subject_id)
                    || places[..index]
                        .iter()
                        .any(|p| p.subject_id == place.subject_id)
                    || place.label.trim_is_empty()
                    || place.label.units_len() > 120
                    || place
                        .episode
                        .as_ref()
                        .is_some_and(|id| !is_safe_record_id(id))
                    || ![place.point.x, place.point.y, place.point.z, place.at]
                        .iter()
                        .all(|n| n.is_finite())
                    || !is_safe_record_id(&place.point.surface_id)
                {
                    return Err(InstallError::CurrentFormat);
                }
            }
        }
        if agency.suspended_plan().is_some_and(|p| {
            p.status != PlanStatus::Active
                || p.intact_selection
                || p.steps.iter().any(|s| s.status == StepStatus::Running)
        }) {
            return Err(InstallError::CurrentFormat);
        }
        for plan in [agency.plan.as_ref(), agency.suspended_plan()]
            .into_iter()
            .flatten()
        {
            if let Some(activity) = &plan.activity {
                if activity.reasons.as_ref().is_some_and(|reasons| !reasons.valid(goals)) {
                    return Err(InstallError::CurrentFormat);
                }
                activity.validate_structure(
                    activity_limits,
                    physical.header.sim_time,
                    world,
                    budget,
                )?;
            }
            super::activity::validate_installed_activity(plan, id, state, budget)
                .map_err(|error| match error {
                    crate::execution::ExecutionError::Capacity => InstallError::Capacity,
                    _ => InstallError::UnsupportedFamily("chosen activity graph"),
                })?;
            if !is_safe_record_id(&plan.id)
                || plan.revision == 0
                || plan.intact_selection && (
                    plan.status != PlanStatus::Active
                    || plan.steps.iter().any(|step| matches!(step.status, StepStatus::Blocked | StepStatus::Cancelled))
                    || plan.activity.as_ref().is_some_and(|activity| {
                        activity.reason.is_some()
                        || activity.cancelled_keys.as_ref().is_some_and(|keys| !keys.is_empty())
                        || plan.steps.iter().any(|step| step.activity_key.is_none())
                    })
                )
                || !valid_evidence(plan.result_evidence.as_ref(), id)
                || (plan.steps.is_empty() && plan.activity.is_none())
                || plan.steps.len() as u64 > limits.steps
                || plan
                    .steps
                    .iter()
                    .filter(|s| s.status == StepStatus::Running)
                    .count()
                    > 1
            {
                return Err(InstallError::CurrentFormat);
            }
            for (index, entry) in plan.steps.iter().enumerate() {
                if plan.steps[..index].iter().any(|s| s.id == entry.id) {
                    return Err(InstallError::CurrentFormat);
                }
                if matches!(entry.status, StepStatus::Queued | StepStatus::Running | StepStatus::Blocked)
                    && entry.item_from_step.as_ref().is_some_and(|from| {
                        !plan.steps[..index].iter().any(|prior| {
                            prior.id == *from && super::previous_item::can_supply(&prior.command)
                        })
                    })
                {
                    return Err(InstallError::CurrentFormat);
                }
                if entry.reasons.as_ref().is_some_and(|reason| {
                    !reason.valid(goals)
                        || matches!(entry.status, StepStatus::Queued | StepStatus::Blocked) && !reason.has_basis()
                }) {
                    return Err(InstallError::CurrentFormat);
                }
                if entry
                    .watch
                    .as_ref()
                    .is_some_and(|watch| !watch.valid_saved(entry, id, state))
                {
                    return Err(InstallError::CurrentFormat);
                }
                step(entry, id, world)?;
            }
        }
        for entry in &agency.history {
            if entry.watch.is_some() {
                return Err(InstallError::CurrentFormat);
            }
            step(entry, id, world)?;
        }
    }
    Ok(())
}
