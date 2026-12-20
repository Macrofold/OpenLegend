//! Eligibility is read from actual selected hosts, current bodies and the
//! installed closed social/inventory owners. The formatting batch only names
//! these already selected rows; it can introduce no choice or command.
use super::*;
use crate::text::JsText;
use crate::worlds::{
    InstalledActivityChoiceKind as ActivityChoiceKind,
    InstalledActivityChoiceLabel as ActivityLabel,
};

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct NpcActivityChoice {
    pub id: String,
    pub label: JsText,
    pub kind: &'static str,
    pub roles: Vec<String>,
    pub request_ids: Vec<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub distance: Option<f64>,
    pub accessible: bool,
}
#[derive(Serialize)]
struct Available {
    choices: Vec<NpcActivityChoice>,
    warnings: Vec<JsText>,
}
#[derive(Serialize)]
pub(super) struct NpcActivityRead {
    available: Available,
    #[serde(skip)]
    pub labels: Vec<ActivityLabel>,
    #[serde(skip)]
    possessions: Vec<Possession>,
    #[serde(skip)]
    portion: Option<usize>,
    #[serde(skip)]
    values: Vec<crate::worlds::base_request_forms::fields::FormValue>,
    #[serde(skip)]
    storage: ByteReservation,
}

/// An exact, accessible lot from the decision actor's own custody snapshot.
pub struct Possession {
    pub id: String,
    pub name: crate::state::Named,
    pub lot: LotStamp,
}
#[derive(Clone, Copy, PartialEq, Serialize, serde::Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LotStamp {
    pub revision: u64,
    pub placement_revision: u64,
    pub quantity: u64,
    pub available: u64,
    pub equipped: bool,
}
impl LotStamp {
    fn of(item: &crate::install::OwnedItem<'_>) -> Self {
        Self {
            revision: item.revision,
            placement_revision: item.placement_revision,
            quantity: item.quantity,
            available: item.available_quantity,
            equipped: item.equipped,
        }
    }
    pub(crate) fn current(
        &self,
        state: &crate::simulation::SimulationState,
        actor: &str,
        id: &str,
    ) -> Result<bool, ExecutionError> {
        Ok(
            crate::install::owned_by(&state.physical, &state.installed.retained, actor, id)?
                .is_some_and(|item| *self == Self::of(&item)),
        )
    }
}
impl HeapBytes for LotStamp {
    fn heap_bytes(&self) -> Option<usize> {
        Some(0)
    }
}

pub struct NpcActivityFacts<'a> {
    pub choices: &'a [NpcActivityChoice],
    pub possessions: &'a [Possession],
    pub values: &'a [crate::worlds::base_request_forms::fields::FormValue],
    pub warnings: &'a [JsText],
    pub admitted_bytes: usize,
}

impl NpcActivityRead {
    pub(super) fn facts(&self) -> NpcActivityFacts<'_> {
        NpcActivityFacts {
            choices: &self.available.choices,
            possessions: &self.possessions,
            values: &self.values,
            warnings: &self.available.warnings,
            admitted_bytes: self.storage.bytes(),
        }
    }
}

impl NpcCandidateCursor {
    pub(super) fn offer_portion(
        &mut self,
        core: &CoreMutation<'_>,
        activity: &NpcActivityRead,
    ) -> Result<(), ExecutionError> {
        let Some(possession) = activity.portion else {
            return Ok(());
        };
        let food = &activity.possessions[possession];
        let installed = &core.state.installed;
        let label = &installed
            .body_policy
            .as_ref()
            .and_then(|body| body.value().consumption.as_ref())
            .ok_or(ExecutionError::Invariant)?
            .label;
        let preparation_id = &installed.actor_response_limits.choice_preparation_id;
        let mut input = CommandInput::new(&self.actor, preparation_id, "eat");
        input.item_id = Some(&food.id);
        let (command, mut storage) = self.command(&input)?;
        let (id, id_storage) = self.id(&["eat-", &food.id])?;
        storage.merge(id_storage)?;
        let mut caption_storage = self.budget.reserve(label.len())?;
        let mut description = JsText::from(label.as_str());
        caption_storage.resize(super::casting::text_bound([&description, &food.name.name])?)?;
        description.push_str(" ");
        description.push_text(&food.name.name);
        description.push_str(".");
        caption_storage.resize(description.storage_bytes())?;
        storage.merge(caption_storage)?;
        self.append(PreparedNpcOffer {
            description: Some(description),
            id,
            meaning: NpcOfferMeaning::Eat { possession },
            command: PreparedNpcInstruction::Command(command),
            transition: WorkTransitionMode::Continue,
            temporary: None,
            next_at: None,
            _storage: storage,
        })
    }
}

impl NpcActivityRead {
    pub(super) fn prepare(
        core: &CoreMutation<'_>,
        actor: &str,
        targets: &[Target],
        budget: &ByteBudget,
    ) -> Result<NpcActivityRead, ExecutionError> {
        let rules = &core
            .state
            .installed
            .occurrence_rules
            .value()
            .response
            .offers
            .activity_choices;
        if rules
            .iter()
            .any(|host| !core.state.installed.manifest.activity_hosts.contains(&host.pin))
        {
            return Err(ExecutionError::InvalidCheckpoint);
        }
        let maximum = rules.len();
        let visibility_count = targets.iter().filter(|target| target.visible).count();
        let mut storage = budget.reserve(
            maximum
                .checked_mul(size_of::<NpcActivityChoice>() + size_of::<ActivityLabel>())
                .and_then(|n| n.checked_add(rules.len() * size_of::<JsText>()))
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut read = NpcActivityRead {
            available: Available {
                choices: Vec::with_capacity(maximum),
                warnings: Vec::with_capacity(rules.len()),
            },
            labels: Vec::with_capacity(maximum),
            possessions: Vec::new(),
            portion: None,
            values: Vec::new(),
            storage: budget.reserve(0)?,
        };
        let state = &core.state;
        let actor_body = state
            .physical
            .entities
            .get(actor)
            .ok_or(ExecutionError::MissingActor)?;
        let eater = crate::consumption::Eater::suggested(&state.installed, &state.physical, actor_body)?;
        state.inventory.visit_owned_until(
            &state.physical.entities,
            actor,
            actor,
            &mut |entity, accessible| {
                let item = crate::install::project_owned(
                    &state.installed.retained,
                    actor,
                    entity,
                    accessible,
                    state.physical.holds.quantity(&entity.id),
                )?;
                // Use the first eligible portion in the existing bounded custody read.
                if read.portion.is_none()
                    && let Some(eater) = &eater
                {
                    let definition = state
                        .installed
                        .retained
                        .items
                        .get(item.definition_id)
                        .ok_or(ExecutionError::Invariant)?;
                    if eater
                        .offer(definition, None, item.available_quantity)
                        .is_some_and(|offer| offer.reason.is_none())
                    {
                        read.portion = Some(read.possessions.len());
                    }
                }
                let bytes = item
                    .named
                    .heap_bytes()
                    .and_then(|n| n.checked_add(item.id.len() + 2 * size_of::<Possession>()))
                    .ok_or(ExecutionError::Capacity)?;
                storage.resize(
                    storage
                        .bytes()
                        .checked_add(bytes)
                        .ok_or(ExecutionError::Capacity)?,
                )?;
                read.possessions.push(Possession {
                    id: item.id.into(),
                    name: item.named.clone(),
                    lot: LotStamp::of(&item),
                });
                Ok(read.possessions.len() >= crate::install::inventory_display_limit())
            },
        )?;
        let names = crate::worlds::InstalledPersonalNameReader::prepare(
            &core.state.physical,
            &core.state.reception,
            &core.state.installed,
            &core.state.experience,
            actor,
        )?;
        let policy = &core.state.installed.npc_activity_choices;
        for host in rules {
            match host.kind {
                ActivityChoiceKind::Camp => {
                    if let Some(request) = &host.own_supply_request {
                        read.append(
                            actor,
                            "sourceId",
                            request,
                            Some(0.),
                            policy.own_supply_label(),
                            &mut storage,
                        )?;
                    }
                }
                ActivityChoiceKind::Work => {
                    if let Some(hands) = &host.hands {
                        storage.resize(
                            storage
                                .bytes()
                                .checked_add(
                                    hands.label.heap_bytes().ok_or(ExecutionError::Capacity)?,
                                )
                                .ok_or(ExecutionError::Capacity)?,
                        )?;
                        read.append(
                            actor,
                            "instrumentId",
                            &hands.request_id,
                            None,
                            policy.manual_instrument_label(&hands.label),
                            &mut storage,
                        )?;
                    }
                }
                ActivityChoiceKind::Installed | ActivityChoiceKind::Reservoir => {}
            }
            if visibility_count > host.maximum_visible {
                if let Some(warning) = &host.visible_warning {
                    storage.resize(
                        storage
                            .bytes()
                            .checked_add(warning.heap_bytes().ok_or(ExecutionError::Capacity)?)
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    read.available.warnings.push(warning.clone());
                }
            }
        }
        let forms = &state
            .installed
            .occurrence_rules
            .value()
            .response
            .offers
            .installed_requests;
        let ordinary_build = matches!(
            core.journal.material_gather.scope(),
            Ok(crate::construction_gather::ConstructionScope::Ordinary)
        );
        let forms = || forms.iter().filter(|form| {
            ordinary_build || !form.commands.iter().any(|command| matches!(command.as_str(), "place-hearth" | "assemble"))
        });
        // Traverse only the current actor's bounded selected bodies and custody
        // page. Each emitted role keeps its own request ID and projected label.
        let possessions = std::mem::take(&mut read.possessions);
        for (id, owned) in std::iter::once((actor, false))
            .chain(
                targets
                    .iter()
                    .filter(|t| t.visible)
                    .map(|t| (t.id.as_str(), false)),
            )
            .chain(possessions.iter().map(|i| (i.id.as_str(), true)))
        {
            let entity = state
                .physical
                .entities
                .get(id)
                .ok_or(ExecutionError::MissingEntity)?;
            let mut label = None;
            let mut prior = indexmap::IndexMap::<&str, usize>::new();
            for form in forms() {
                for (field, meaning) in &form.fields {
                    if meaning.kind != crate::worlds::base_decision_offers::FieldKind::Entity
                        || !crate::worlds::base_request_forms::entity_role(
                            state, actor, form, field, entity, owned,
                        )
                    {
                        continue;
                    }
                    if let Some(&ordinal) = prior.get(field.as_str()) {
                        storage.resize(
                            storage
                                .bytes()
                                .checked_add(2 * size_of::<String>() + form.id.len())
                                .ok_or(ExecutionError::Capacity)?,
                        )?;
                        read.available.choices[ordinal]
                            .request_ids
                            .push(form.id.clone());
                        continue;
                    }
                    storage.resize(
                        storage
                            .bytes()
                            .checked_add(4 * size_of::<(&str, usize)>())
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    prior.insert(field.as_str(), read.available.choices.len());
                    let name = if let Some(name) = label.as_ref() {
                        name
                    } else {
                        label = Some(if owned {
                            crate::install::owned_by(
                                &state.physical,
                                &state.installed.retained,
                                actor,
                                id,
                            )?
                            .ok_or(ExecutionError::Invariant)?
                            .named
                            .clone()
                        } else {
                            names.capture_observer_name(id, budget)?.name().clone()
                        });
                        label.as_ref().ok_or(ExecutionError::Invariant)?
                    };
                    storage.resize(
                        storage
                            .bytes()
                            .checked_add(
                                name.heap_bytes().ok_or(ExecutionError::Capacity)?
                                    + 2 * (size_of::<NpcActivityChoice>()
                                        + size_of::<ActivityLabel>()),
                            )
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    read.append(
                        id,
                        field,
                        &form.id,
                        None,
                        policy.person_label(name),
                        &mut storage,
                    )?;
                }
            }
        }
        let empty = indexmap::IndexMap::new();
        for form in forms() {
            for (field, rule) in &form.fields {
                use crate::worlds::base_request_forms::{fields, is_remembered_place};
                if !fields::sourced(form, field) {
                    continue;
                }
                let kind = if is_remembered_place(field, rule) {
                    "place"
                } else if rule.kind == crate::worlds::base_decision_offers::FieldKind::Definition {
                    "definition"
                } else {
                    "choice"
                };
                let mut record = |value: &str, label: &JsText, parent: Option<(&str, &str)>| {
                        // A selected recipient must already be in this actor's body
                        // projection before any dependent private term is offered.
                        if parent.is_some_and(|(name, id)| {
                            form.fields.get(name).is_some_and(|r| {
                                r.kind == crate::worlds::base_decision_offers::FieldKind::Entity
                            }) && id != actor
                                && !targets.iter().any(|t| t.visible && t.id == id)
                                && !possessions.iter().any(|lot| lot.id == id)
                        }) {
                            return Ok(());
                        }
                        let bytes = 2 * size_of::<fields::FormValue>()
                            + form.id.len()
                            + field.len()
                            + value.len()
                            + label.storage_bytes()
                            + parent.map_or(0, |(k, v)| k.len() + v.len())
                            + kind.len();
                        storage.resize(
                            storage
                                .bytes()
                                .checked_add(bytes)
                                .ok_or(ExecutionError::Capacity)?,
                        )?;
                        read.values.push(fields::FormValue {
                            request: form.id.clone(),
                            field: field.clone(),
                            value: value.into(),
                            label: label.clone(),
                            kind: kind.into(),
                            parent: parent.map(|(k, v)| (k.into(), v.into())),
                        });
                        Ok(())
                };
                use crate::worlds::base_request_forms::boundary;
                if let Some(request) = boundary::Request::from_form(form)
                    && request.field() == field
                {
                    // Interactive construction is only worthwhile when the NPC
                    // has the selected family's kind of material in its own kit.
                    if !possessions.iter().any(|item| state.physical.entities.get(&item.id)
                        .is_some_and(|entity| crate::worlds::base_request_forms::entity_role(
                            state, actor, form, "itemId", entity, true,
                        )))
                    { continue; }
                    for target in targets.iter().filter(|target| target.visible) {
                        boundary::choices(request, state, actor, &target.id, budget, &mut record)?;
                    }
                } else {
                    fields::visit(state, actor, form, field, &empty, budget, record)?;
                }
            }
        }
        read.possessions = possessions;
        read.storage = storage;
        Ok(read)
    }
}
impl NpcActivityRead {
    fn append(
        &mut self,
        id: &str,
        role: &str,
        request: &str,
        distance: Option<f64>,
        label: ActivityLabel,
        storage: &mut ByteReservation,
    ) -> Result<(), ExecutionError> {
        storage.resize(
            storage
                .bytes()
                .checked_add(id.len() + request.len() + role.len() + 2 * size_of::<String>())
                .ok_or(ExecutionError::Capacity)?,
        )?;
        self.available.choices.push(NpcActivityChoice {
            id: id.into(),
            label: JsText::default(),
            kind: "entity",
            roles: vec![role.into()],
            request_ids: vec![request.into()],
            distance,
            accessible: true,
        });
        self.labels.push(label);
        Ok(())
    }
    pub(super) fn finish_labels(&mut self, labels: Vec<JsText>) -> Result<(), ExecutionError> {
        if labels.len() != self.available.choices.len() {
            return Err(ExecutionError::InvalidCheckpoint);
        }
        self.storage.resize(
            self.storage
                .bytes()
                .checked_add(
                    labels
                        .iter()
                        .try_fold(0usize, |n, label| n.checked_add(label.heap_bytes()?))
                        .ok_or(ExecutionError::Capacity)?,
                )
                .ok_or(ExecutionError::Capacity)?,
        )?;
        for (choice, label) in self.available.choices.iter_mut().zip(labels) {
            choice.label = label;
        }
        self.labels = Vec::new();
        Ok(())
    }
}
