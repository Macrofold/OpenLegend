//! Source offer order and selected-world prerequisites, before real command preparation.
use super::*;

impl NpcCandidateCursor {
    fn offer_public_appeals(
        &mut self,
        state: &crate::simulation::SimulationState,
        speaker: &crate::state::Entity,
        preparation_id: &str,
    ) -> Result<(), ExecutionError> {
        let speech = state.installed.speech_action.value();
        if speech.public_appeals.is_empty()
            || !speaker.actively_participates()
            || !speaker
                .actor
                .as_ref()
                .is_some_and(|actor| actor.alive && !actor.incapacitated)
            || !crate::worlds::InstalledSpeechAction::allows_speaker(speaker)
            || state
                .installed
                .capabilities
                .capability_blocked(Some(speaker), "speech")?
        {
            return Ok(());
        }
        #[derive(Serialize)]
        #[serde(rename_all = "camelCase")]
        struct SpeechInput<'a> {
            id: &'a str,
            actor_id: &'a str,
            #[serde(rename = "type")]
            kind: &'static str,
            text: &'a crate::text::JsText,
            public_appeal: &'a str,
        }
        for appeal in &speech.public_appeals {
            let bytes = appeal.word_bytes();
            let _words = self.budget.reserve(bytes)?;
            let text = crate::text::JsText::from(appeal.words());
            let (command, mut guard) = self.bind_offer(
                preparation_id,
                None,
                &SpeechInput {
                    id: preparation_id,
                    actor_id: &self.actor,
                    kind: "say",
                    text: &text,
                    public_appeal: &appeal.id,
                },
                5,
                0,
                |envelope| {
                    Ok(NativeCommand::Say {
                        envelope,
                        text: text.clone(),
                        target_id: None,
                        target_role: None,
                        self_introduction: None,
                        directions: None,
                        public_appeal: Some(appeal.id.clone()),
                        volume: None,
                    })
                },
            )?;
            let (id, id_custody) = self.id(&["public-appeal", &appeal.id])?;
            guard.merge(id_custody)?;
            let description_bytes = bytes
                .checked_add(appeal.label.len() + 8)
                .ok_or(ExecutionError::Capacity)?;
            guard.resize(
                guard
                    .bytes()
                    .checked_add(description_bytes)
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            let mut description = String::with_capacity(description_bytes);
            description.push_str(&appeal.label);
            description.push_str(": “");
            description.push_str(text.as_unicode().ok_or(ExecutionError::Invariant)?);
            description.push('”');
            self.append(PreparedNpcOffer {
                description: Some(description.into()),
                id,
                meaning: NpcOfferMeaning::PublicAppeal,
                command: PreparedNpcInstruction::Command(command),
                transition: WorkTransitionMode::Continue,
                temporary: None,
                next_at: None,
                _storage: guard,
            })?;
        }
        Ok(())
    }

    pub(super) fn enumerate(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<bool, ExecutionError> {
        let installed = core.state.installed.clone();
        let rules = &installed.occurrence_rules.value().response.offers;
        let actor_entity = core
            .state
            .physical
            .entities
            .get(&self.actor)
            .ok_or(ExecutionError::MissingActor)?;
        let actor = actor_entity
            .actor
            .as_ref()
            .ok_or(ExecutionError::MissingActor)?;
        let preparation_id = &installed.actor_response_limits.choice_preparation_id;
        match self.stage {
            Enumerate::Visibility => {
                self.stage = Enumerate::Inventory;
                let _backing = self.budget.reserve(
                    self.targets
                        .len()
                        .checked_mul(size_of::<&str>())
                        .ok_or(ExecutionError::Capacity)?,
                )?;
                let ids: Vec<_> = self
                    .targets
                    .iter()
                    .map(|target| target.id.as_str())
                    .collect();
                let binding = GeometryBinding::new(
                    self.candidate,
                    core.state.geometry_revision(),
                    core.journal.next_provider_serial()?,
                );
                self.sight = Some(
                    crate::reception::SightBatch::prepare(
                        &core.state.physical,
                        &installed,
                        &self.actor,
                        &ids,
                        binding,
                        &self.budget,
                    )
                    .map_err(sensor_error)?,
                );
            }
            Enumerate::Inventory => {
                self.stage = Enumerate::Continue;
                if core.state.inventory.has_children(&self.actor) {
                    return Ok(true);
                }
                let input =
                    CommandInput::new(&self.actor, preparation_id, &rules.inspection_command);
                let (command, guard) = self.command(&input)?;
                let id = self.id(&["inspect-inventory"])?;
                self.start(
                    core,
                    id,
                    NpcOfferMeaning::Inspection,
                    command,
                    guard,
                    WorkTransitionMode::Continue,
                )?;
            }
            Enumerate::Continue => {
                self.stage = Enumerate::Stop;
                self.offer_public_appeals(core.state, actor_entity, preparation_id)?;
                let received = self.offer_gift_replies(core, actor_entity)?;
                let plan_pending = actor.agency.plan.as_ref().is_some_and(|plan| {
                    plan.status == crate::plans::PlanStatus::Active
                        && (plan.activity.is_some()
                            || plan.steps.iter().any(|step| {
                                matches!(
                                    step.status,
                                    crate::plans::StepStatus::Queued
                                        | crate::plans::StepStatus::Running
                                )
                            }))
                });
                let bytes = actor.action.as_ref().map_or(0, |action| action.kind.len());
                let mut guard = self.budget.reserve(bytes)?;
                let action_type = actor.action.as_ref().map(|action| action.kind.clone());
                let (id, id_guard) = self.id(&["continue"])?;
                guard.merge(id_guard)?;
                self.append(PreparedNpcOffer {
                    description: None,
                    id,
                    meaning: NpcOfferMeaning::Continuation {
                        action_type,
                        plan_pending,
                    },
                    command: PreparedNpcInstruction::Continue,
                    transition: WorkTransitionMode::Continue,
                    temporary: None,
                    next_at: None,
                    _storage: guard,
                })?;
                if let Some(received) = received {
                    self.begin_gift_reach(core, received)?;
                }
            }
            Enumerate::Stop => {
                self.stage = Enumerate::Pickup(0);
                if let Some(action) = actor.action.as_ref().filter(|action| action.kind != "status-effect") {
                    let mut input = CommandInput::new(&self.actor, preparation_id, "cancel");
                    input.expected_action_id = Some(&action.id);
                    let (command, guard) = self.command(&input)?;
                    let id = self.id(&["stop"])?;
                    self.start(core, id, NpcOfferMeaning::Stop, command, guard, WorkTransitionMode::Continue)?;
                }
            }
            Enumerate::GiftProposal(target, lot, counter) => {
                self.offer_gift(core, target, lot, counter, preparation_id)?;
            }
            Enumerate::Pickup(index) => {
                if index == self.targets.len() {
                    self.stage = Enumerate::Follow(0, 0);
                } else {
                    self.stage = Enumerate::Pickup(index + 1);
                    self.offer_pickups(core, index, preparation_id)?;
                }
            }
            Enumerate::Follow(index, count) => {
                if index == self.targets.len()
                    || matches!(self.coverage, Some(NpcOfferCoverage::Suggestions))
                        && count as u64 >= rules.follow_suggestions
                {
                    self.stage = Enumerate::Status(0, 0);
                    return Ok(true);
                }
                self.stage =
                    Enumerate::Follow(index + 1, count + usize::from(self.targets[index].alive));
                if self.targets[index].alive {
                    let target = &self.targets[index];
                    let body = target.body;
                    let mut input =
                        CommandInput::new(&self.actor, preparation_id, &rules.follow_command);
                    input.target_id = Some(&target.id);
                    let (command, guard) = self.command(&input)?;
                    let id = self.id(&["follow:", &target.id])?;
                    self.start(
                        core,
                        id,
                        NpcOfferMeaning::Follow { body },
                        command,
                        guard,
                        WorkTransitionMode::Replace,
                    )?;
                }
            }
            Enumerate::Status(target_index, definition_index) => {
                if target_index > self.targets.len() {
                    self.stage = Enumerate::Evade(0);
                    return Ok(true);
                }
                if definition_index == installed.status_policy.definitions.len() {
                    self.stage = Enumerate::Status(target_index + 1, 0);
                    return Ok(true);
                }
                self.stage = Enumerate::Status(target_index, definition_index + 1);
                let definition = &installed.status_policy.definitions[definition_index];
                let Some(actions) = &definition.actions else {
                    return Ok(true);
                };
                let (target, body) = if target_index == 0 {
                    (self.actor.as_str(), None)
                } else {
                    let target = &self.targets[target_index - 1];
                    if target.collecting_only {
                        return Ok(true);
                    }
                    (target.id.as_str(), Some(target.body))
                };
                if target_index > 0 && !actions.allow_other {
                    return Ok(true);
                }
                if definition.contribution.is_some() {
                    return Err(ExecutionError::UnsupportedFamily);
                }
                let target_entity = core
                    .state
                    .physical
                    .entities
                    .get(target)
                    .ok_or(ExecutionError::MissingEntity)?;
                let active = target_entity
                    .status_effects
                    .as_ref()
                    .and_then(|states| states.get(&definition.id))
                    .is_some_and(|status| status.active);
                if !active {
                    if target_index > 0 && !actions.activate_other {
                        return Ok(true);
                    }
                    if !installed.status_read(&core.state.physical).can_activate(
                        crate::status::EffectBindings {
                            subject: target,
                            source: &self.actor,
                            action_target: target,
                        },
                        definition,
                    )? {
                        return Ok(true);
                    }
                }
                let operation = if active { "deactivate" } else { "activate" };
                let mut input = CommandInput::new(&self.actor, preparation_id, "status-effect");
                input.target_id = Some(target);
                input.definition_id = Some(&definition.id);
                input.operation = Some(if active {
                    StatusOperation::Deactivate
                } else {
                    StatusOperation::Activate
                });
                let (command, guard) = self.command(&input)?;
                let id = self.id(&[&definition.id, ":", target, ":", operation])?;
                self.start(
                    core,
                    id,
                    NpcOfferMeaning::Status {
                        body,
                        definition: definition_index,
                        active,
                    },
                    command,
                    guard,
                    WorkTransitionMode::Replace,
                )?;
            }
            Enumerate::Evade(index) => {
                if !self.offer_evasion(core, index, preparation_id)? {
                    let entity = core
                        .state
                        .physical
                        .entities
                        .get(&self.actor)
                        .ok_or(ExecutionError::MissingActor)?;
                    self.stage = if crate::reception::vision_parameters(&installed, entity).radius == 0.0 {
                        Enumerate::Probe(0)
                    } else {
                        Enumerate::Approach(0)
                    };
                }
            }
            Enumerate::Probe(index) => {
                if index == rules.probes.len() {
                    self.stage = Enumerate::CurrentWork(0);
                    return Ok(true);
                }
                self.stage = Enumerate::Probe(index + 1);
                let Some(crate::state::Placement::World {
                    position,
                    support_surface_id: Some(id),
                    ..
                }) = &actor_entity.placement
                else {
                    return Ok(true);
                };
                let Some(surface) = installed
                    .geometry
                    .spatial
                    .surfaces
                    .iter()
                    .find(|surface| &surface.id == id)
                else {
                    return Ok(true);
                };
                let probe = &rules.probes[index];
                let x = position.x + probe.dx;
                let z = position.z + probe.dz;
                let eps = installed.spatial.epsilon;
                if !surface.contains_xz(x, z, eps) {
                    return Ok(true);
                }
                // Exact sameSurfacePoint projection: retain this support and
                // its slope; do not resolve a lower floor or infer walkability.
                let point_guard = self.budget.reserve(surface.id.len())?;
                let point = SurfacePoint {
                    x,
                    y: surface.height_at(x, z),
                    z,
                    surface_id: surface.id.clone(),
                };
                let mut input = CommandInput::new(&self.actor, preparation_id, "move");
                input.destination = Some(&point);
                let (command, guard) = self.command(&input)?;
                drop(point_guard);
                let id = self.id(&["probe-", &probe.direction])?;
                self.start(
                    core,
                    id,
                    NpcOfferMeaning::Probe { probe: index },
                    command,
                    guard,
                    WorkTransitionMode::Replace,
                )?;
            }
            Enumerate::Approach(index) => {
                if index == self.targets.len() {
                    self.stage = Enumerate::Collect(0);
                    return Ok(true);
                }
                self.stage = Enumerate::Approach(index + 1);
                // Collecting already includes the walk to its own source.
                if !self.targets[index].collecting_only {
                    self.begin_approach(core, index)?;
                }
            }
            Enumerate::Collect(index) => {
                self.stage = Enumerate::Collect(index + 1);
                if !actor
                    .body
                    .as_ref()
                    .is_some_and(|body| rules.manual_work_body_plans.contains(&body.plan))
                    || !self.offer_collecting(core, index, preparation_id)?
                {
                    self.finish_collecting();
                    self.stage = Enumerate::Fell(0);
                }
            }
            Enumerate::Fell(step) => {
                self.stage = Enumerate::Fell(step + 1);
                if !actor
                    .body
                    .as_ref()
                    .is_some_and(|body| rules.manual_work_body_plans.contains(&body.plan))
                    || !self.offer_felling(core, step, preparation_id)?
                {
                    self.felling = None;
                    self.stage = Enumerate::Fish(0, 0);
                }
            }
            Enumerate::Fish(index, tool) => {
                if index == self.targets.len()
                    || !actor
                        .body
                        .as_ref()
                        .is_some_and(|body| rules.manual_work_body_plans.contains(&body.plan))
                {
                    self.cast_tools = None;
                    self.stage = Enumerate::Fire(0, 0);
                } else {
                    self.offer_cast(core, index, tool, preparation_id)?;
                }
            }
            Enumerate::Fire(index, choice) => {
                if index == self.targets.len()
                    || installed.fire_care.is_none()
                    || !actor
                        .body
                        .as_ref()
                        .is_some_and(|body| rules.manual_work_body_plans.contains(&body.plan))
                {
                    self.fuels = None;
                    self.stage = Enumerate::Cook(0, 0);
                } else {
                    self.offer_fire(core, index, choice, preparation_id)?;
                }
            }
            Enumerate::Cook(index, recipe) => {
                if index == self.targets.len()
                    || installed.retained.preparations.is_empty()
                    || !core.state.inventory.has_children(&self.actor)
                    || !actor
                        .body
                        .as_ref()
                        .is_some_and(|body| rules.manual_work_body_plans.contains(&body.plan))
                {
                    self.cooking = None;
                    self.stage = Enumerate::Strike(0, 0);
                } else {
                    self.offer_cooking(core, index, recipe, preparation_id)?;
                }
            }
            Enumerate::Strike(target_index, definition_index) => {
                if target_index == self.targets.len() {
                    self.stage = Enumerate::EquippedStrike(0, 0);
                    return Ok(true);
                }
                if definition_index == installed.retained.native_strike_read.len() {
                    self.stage = Enumerate::Strike(target_index + 1, 0);
                    return Ok(true);
                }
                self.stage = Enumerate::Strike(target_index, definition_index + 1);
                if !self.targets[target_index].alive {
                    return Ok(true);
                }
                let (definition_id, definition) = installed
                    .retained
                    .native_strike_read
                    .get_index(definition_index)
                    .ok_or(ExecutionError::Invariant)?;
                let body = actor.body.as_ref().map(|body| body.plan.as_str());
                if body.is_none()
                    || definition
                        .required_body_plan
                        .as_deref()
                        .is_some_and(|required| Some(required) != body)
                    || !(rules
                        .natural_strike_body_plans
                        .iter()
                        .any(|plan| Some(plan.as_str()) == body)
                        || actor
                            .natural_strike_ids
                            .as_ref()
                            .is_some_and(|ids| ids.contains(definition_id)))
                {
                    return Ok(true);
                }
                let target = &self.targets[target_index];
                let body_ordinal = target.body;
                let manual = rules
                    .manual_work_body_plans
                    .iter()
                    .any(|plan| Some(plan.as_str()) == body);
                let hunting = manual
                    && rules.hunting.methods.unarmed
                    && core
                        .state
                        .physical
                        .entities
                        .get(&target.id)
                        .and_then(|entity| entity.actor.as_ref())
                        .is_some_and(|actor| {
                            actor
                                .species
                                .as_ref()
                                .is_some_and(|species| rules.hunting.known_prey.contains(species))
                        });
                let mut input =
                    CommandInput::new(&self.actor, preparation_id, &rules.strike_command);
                input.target_id = Some(&target.id);
                input.definition_id = Some(definition_id);
                if hunting {
                    input.purpose = Some(&rules.hunting_purpose)
                }
                let (command, guard) = self.command(&input)?;
                let id = self.id(&[definition_id, ":unarmed:", &target.id])?;
                self.start(
                    core,
                    id,
                    NpcOfferMeaning::Strike {
                        body: body_ordinal,
                        definition: definition_index,
                        hunting,
                    },
                    command,
                    guard,
                    WorkTransitionMode::Replace,
                )?;
            }
            Enumerate::EquippedStrike(target, weapon) => {
                self.offer_equipped_strike(core, target, weapon, preparation_id)?;
            }
            Enumerate::Ranged(target, tool, stock) => {
                self.offer_ranged(core, target, tool, stock, preparation_id)?;
            }
            Enumerate::Guard(target, shield) => {
                self.offer_guard(core, target, shield, preparation_id)?;
            }
            Enumerate::CurrentWork(index) => {
                self.stage = if self.begin_work_view(core, false, index)? {
                    Enumerate::CurrentWork(index + 1)
                } else {
                    Enumerate::PausedWork(0)
                };
            }
            Enumerate::PausedWork(index) => {
                self.stage = if self.begin_work_view(core, true, index)? {
                    Enumerate::PausedWork(index + 1)
                } else {
                    Enumerate::Done
                };
            }
            Enumerate::Learned(index, count) => {
                if !actor.alive || actor.incapacitated || core.state.physical.header.paused
                    || !crate::plans::learned_start_idle(actor) || count == learned::LEARNED_START_LIMIT
                {
                    self.finish_learned_offers(core)?;
                } else {
                    self.stage = Enumerate::Learned(index + 1, count);
                    match self.begin_learned(core, index, preparation_id) {
                        Ok(true) => (),
                        Ok(false) => self.finish_learned_offers(core)?,
                        Err(error) if learned::limited(&error) => {
                            self.learned_coverage_complete = false;
                            self.finish_learned_offers(core)?;
                        }
                        Err(error) => return Err(error),
                    }
                }
            }
            Enumerate::Done => return Ok(false),
        }
        Ok(true)
    }
}
