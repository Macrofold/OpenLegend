//! Prepare only the exact current roles needed for positively judged methods.
//! Later leaves retain these roles and use their ordinary admission when due.
use super::*;
use crate::activity::{ItemArgument, LearnedLeaf, LearnedSequence};
use crate::fire_care::FireOperation;
use crate::gathering::GatheringMode;
use crate::records::SqlCell;
use crate::values::DefinitionPin;
use crate::work::{WorkMeters, WorkUnit};
use indexmap::IndexMap;

struct StockLot {
    id: String,
    quantity: u64,
    equipped: bool,
}

pub(super) struct LearnedStock {
    lots: IndexMap<usize, Vec<StockLot>>,
    _storage: ByteReservation,
}

impl LearnedStock {
    /// One bounded accessible inventory read for all newly bound future roles.
    pub(super) fn prepare(
        state: &crate::simulation::SimulationState,
        meters: &mut crate::work::WorkMeters,
        actor: &str,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let mut lots: IndexMap<usize, Vec<StockLot>> = IndexMap::new();
        let mut storage = budget.reserve(0)?;
        let definitions = &state.installed.retained;
        state
            .inventory
            .visit_owned(&state.physical, definitions, actor, actor, &mut |lot| {
                meters.charge(&[(WorkUnit::Tests, 1)])?;
                if lot.available_quantity == 0 {
                    return Ok(());
                }
                let definition = definitions
                    .items
                    .get_index_of(lot.definition_id)
                    .ok_or(ExecutionError::Invariant)?;
                let index_bytes = if !lots.contains_key(&definition) {
                    crate::host::retained_size::map_storage::<usize, Vec<StockLot>>(2)
                        .ok_or(ExecutionError::Capacity)?
                } else {
                    0
                };
                storage.resize(
                    storage
                        .bytes()
                        .checked_add(index_bytes + 2 * size_of::<StockLot>() + lot.id.len())
                        .ok_or(ExecutionError::Capacity)?,
                )?;
                if !lots.contains_key(&definition) {
                    lots.try_reserve(1).map_err(|_| ExecutionError::Capacity)?;
                }
                let bucket = lots.entry(definition).or_default();
                bucket
                    .try_reserve(1)
                    .map_err(|_| ExecutionError::Capacity)?;
                bucket.push(StockLot {
                    id: lot.id.to_owned(),
                    quantity: lot.available_quantity,
                    equipped: lot.equipped,
                });
                Ok(())
            })?;
        Ok(Self {
            lots,
            _storage: storage,
        })
    }
    fn select<'a>(
        &'a self,
        state: &crate::simulation::SimulationState,
        spec: &SqlCell,
        meters: &mut WorkMeters,
        mut admits: impl FnMut(&StockLot, &crate::install::ItemDefinitionRead) -> bool,
    ) -> Result<Option<&'a StockLot>, ExecutionError> {
        let Some(id) = spec.get("definitionId").and_then(SqlCell::as_str) else {
            return Ok(None);
        };
        let Some((ordinal, _, definition)) = state.installed.retained.items.get_full(id) else {
            return Ok(None);
        };
        if !pin_matches(spec, &definition.pin) {
            return Ok(None);
        }
        let Some(lots) = self.lots.get(&ordinal) else {
            return Ok(None);
        };
        first_match(lots.iter(), meters, |lot| admits(lot, definition))
    }
}

fn first_match<T>(
    values: impl Iterator<Item = T>,
    meters: &mut WorkMeters,
    mut matches: impl FnMut(&T) -> bool,
) -> Result<Option<T>, ExecutionError> {
    for value in values {
        meters.charge(&[(WorkUnit::Tests, 1)])?;
        if matches(&value) {
            return Ok(Some(value));
        }
    }
    Ok(None)
}

fn pin_matches(role: &SqlCell, pin: &DefinitionPin) -> bool {
    role.get("definitionId").and_then(SqlCell::as_str) == Some(pin.id.as_str())
        && role.get("definitionVersion").and_then(SqlCell::as_u64) == Some(pin.version)
        && role.get("definitionDigest").and_then(SqlCell::as_str) == Some(pin.digest.as_str())
}

fn source_matches(role: &SqlCell, pin: &DefinitionPin) -> bool {
    role.get("gatheredDefinition").is_some_and(|value| {
        value.get("id").and_then(SqlCell::as_str) == Some(pin.id.as_str())
            && value.get("version").and_then(SqlCell::as_u64) == Some(pin.version)
            && value.get("digest").and_then(SqlCell::as_str) == Some(pin.digest.as_str())
    })
}

fn bind_role(roles: &mut IndexMap<String, SqlCell>, role: &str, id: &str) -> bool {
    if let Some(prior) = roles.get(role) {
        return prior.as_str() == Some(id);
    }
    roles.insert(role.to_owned(), SqlCell::Text(id.into()));
    true
}

fn remaining_stock(debits: &IndexMap<String, u64>, id: &str, available: u64) -> u64 {
    available.saturating_sub(debits.get(id).copied().unwrap_or(0))
}

fn record_debit(
    debits: &mut IndexMap<String, u64>,
    id: &str,
    quantity: u64,
) -> Result<(), ExecutionError> {
    if let Some(prior) = debits.get_mut(id) {
        *prior = prior
            .checked_add(quantity)
            .ok_or(ExecutionError::Capacity)?;
    } else {
        debits.insert(id.to_owned(), quantity);
    }
    Ok(())
}

pub(super) struct PracticalBindings {
    pub roles: (SqlCell, ByteReservation),
    pub heat_body: Option<usize>,
    pub prior_first: Option<(usize, bool)>,
    pub first_source: Option<usize>,
}

impl NpcCandidateCursor {
    pub(super) fn practical_bindings(
        &mut self,
        state: &crate::simulation::SimulationState,
        meters: &mut crate::work::WorkMeters,
        method: &LearnedSequence<'_>,
        source_from: usize,
    ) -> Result<Option<PracticalBindings>, ExecutionError> {
        let first = method
            .first(&state.installed)
            .ok_or(ExecutionError::Invariant)?;
        let role_specs = method.roles();
        let role = |key: &str| role_specs.get(key).ok_or(ExecutionError::Invariant);
        let mut custody = self.budget.reserve(
            method
                .bindings()
                .heap_bytes()
                .ok_or(ExecutionError::Capacity)?
                .checked_add(
                    role_specs
                        .len()
                        .checked_mul(crate::values::MAX_RECORD_ID_UNITS * 8)
                        .ok_or(ExecutionError::Capacity)?,
                )
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut roles = IndexMap::with_capacity(role_specs.len());
        let mut first_fire = None;
        let mut needs_light = false;
        let mut heat_role = None;
        for node in method.children() {
            match method.leaf(node, method.bindings(), &state.installed) {
                Some(LearnedLeaf::Fire(fire)) => {
                    first_fire.get_or_insert(fire.operation);
                    needs_light |= fire.operation == FireOperation::Light;
                    if heat_role.is_some_and(|role| role != fire.heat_role) {
                        return Ok(None);
                    }
                    heat_role = Some(fire.heat_role);
                }
                Some(LearnedLeaf::Prepare(cook)) => {
                    if heat_role.is_some_and(|role| role != cook.heat_role) {
                        return Ok(None);
                    }
                    heat_role = Some(cook.heat_role);
                }
                _ => (),
            }
        }
        let fire_rule = state.installed.fire_care.as_ref().map(|rule| rule.value());
        let suitable_heat = |target: &Target| {
            if !target.visible || target.heat_lit.is_none() {
                return false;
            }
            let Some(heat) = crate::fire_care::target(&state.physical, &target.id)
                .and_then(|entity| entity.heat.as_ref())
            else {
                return false;
            };
            match first_fire {
                Some(FireOperation::Light) => !heat.lit && heat.fuel_seconds > 0.0,
                Some(FireOperation::Fuel) => {
                    (!needs_light || !heat.lit)
                        && fire_rule.is_some_and(|rule| rule.can_add_fuel(heat))
                }
                _ => heat.lit,
            }
        };
        let mut prior_first = None;
        let heat_target = match &first {
            LearnedLeaf::Prepare(cook) => {
                let recipe = state
                    .installed
                    .retained
                    .preparations
                    .get_index_of(&cook.recipe.pin.id)
                    .ok_or(ExecutionError::Invariant)?;
                let Some(success) = self
                    .successful_cooks
                    .as_ref()
                    .and_then(|cooks| cooks.get(recipe))
                else {
                    return Ok(None);
                };
                let offer = &self.offers[success.offer];
                let Some(NativeCommand::Cook {
                    heat_id,
                    definition,
                    inputs,
                    ..
                }) = offer.command.command()
                else {
                    return Err(ExecutionError::Invariant);
                };
                if *definition != cook.recipe.pin {
                    return Err(ExecutionError::Invariant);
                }
                for (input, lot) in inputs {
                    let Some(ItemArgument::Role(key)) = cook.ingredient(input) else {
                        return Err(ExecutionError::Invariant);
                    };
                    if !bind_role(&mut roles, key, lot) {
                        self.learned_coverage_complete = false;
                        return Ok(None);
                    }
                }
                prior_first = Some((success.offer, success.approaching));
                let NpcOfferMeaning::Cook { body } = offer.meaning else {
                    return Err(ExecutionError::Invariant);
                };
                self.targets
                    .binary_search_by_key(&body, |target| target.body)
                    .ok()
                    .map(|ordinal| &self.targets[ordinal])
                    .filter(|target| &target.id == heat_id && target.visible)
            }
            LearnedLeaf::Fire(fire) => {
                let mut selected = None;
                for &(offer_index, approaching) in &self.successful_fire {
                    meters.charge(&[(WorkUnit::Tests, 1)])?;
                    let offer = &self.offers[offer_index];
                    let Some(NativeCommand::TendFire {
                        target_id,
                        operation,
                        item_id,
                        ..
                    }) = offer.command.command()
                    else {
                        continue;
                    };
                    if *operation != fire.operation {
                        continue;
                    }
                    let item_matches = match (fire.item, item_id) {
                        (None, None) => true,
                        (Some(ItemArgument::Role(key)), Some(id)) => state
                            .physical
                            .entities
                            .get(id)
                            .and_then(|entity| entity.item.as_ref())
                            .is_some_and(|item| {
                                role_specs
                                    .get(key)
                                    .is_some_and(|spec| pin_matches(spec, &item.definition_pin))
                            }),
                        _ => false,
                    };
                    if !item_matches {
                        continue;
                    }
                    let NpcOfferMeaning::FireCare { body } = offer.meaning else {
                        return Err(ExecutionError::Invariant);
                    };
                    let Ok(ordinal) = self
                        .targets
                        .binary_search_by_key(&body, |target| target.body)
                    else {
                        continue;
                    };
                    let target = &self.targets[ordinal];
                    if ordinal < source_from || &target.id != target_id || !suitable_heat(target) {
                        continue;
                    }
                    if let (Some(ItemArgument::Role(key)), Some(id)) = (fire.item, item_id) {
                        bind_role(&mut roles, key, id);
                    }
                    prior_first = Some((offer_index, approaching));
                    selected = Some(target);
                    break;
                }
                if selected.is_some() {
                    selected
                } else {
                    first_match(self.targets.iter().skip(source_from), meters, |target| {
                        suitable_heat(target)
                    })?
                }
            }
            _ if heat_role.is_some() => {
                first_match(self.targets.iter(), meters, |target| suitable_heat(target))?
            }
            _ => None,
        };
        let heat_body = if let Some(key) = heat_role {
            let Some(target) = heat_target else {
                return Ok(None);
            };
            bind_role(&mut roles, key, &target.id);
            Some(target.body)
        } else {
            None
        };
        let mut first_source = if matches!(first, LearnedLeaf::Fire(_)) {
            heat_target.and_then(|heat| {
                self.targets
                    .binary_search_by_key(&heat.body, |target| target.body)
                    .ok()
            })
        } else {
            None
        };
        // A later leaf can consume the same carried stack, including through
        // a different role. Fit only explicit carried debits against current
        // stock. Product bindings and future effects are checked when due.
        let debit_bytes = crate::host::retained_size::map_storage::<String, u64>(role_specs.len())
            .and_then(|bytes| {
                bytes.checked_add(role_specs.len() * 3 * crate::values::MAX_RECORD_ID_UNITS)
            })
            .ok_or(ExecutionError::Capacity)?;
        let _debit_storage = self.budget.reserve(debit_bytes)?;
        let mut debits = IndexMap::with_capacity(role_specs.len());
        // A role already bound by an earlier step must remain exactly that role.
        for (index, node) in method.children().iter().enumerate() {
            meters.charge(&[(WorkUnit::Tests, 1)])?;
            let leaf = method
                .leaf(node, method.bindings(), &state.installed)
                .ok_or(ExecutionError::Invariant)?;
            match leaf {
                LearnedLeaf::Gather(gather) => {
                    let spec = role(gather.source_role)?;
                    let mut selected = None;
                    for (ordinal, target) in self.targets.iter().enumerate().skip(if index == 0 {
                        source_from
                    } else {
                        0
                    }) {
                        meters.charge(&[(WorkUnit::Tests, 1)])?;
                        if !target.visible || target.gather_units == 0 {
                            continue;
                        }
                        let Some(source) = crate::gathering::source(state, &target.id) else {
                            continue;
                        };
                        if source_matches(spec, &source.definition.pin)
                            && roles
                                .get(gather.source_role)
                                .is_none_or(|current| current.as_str() == Some(target.id.as_str()))
                        {
                            selected = Some((ordinal, target, source));
                            break;
                        }
                    }
                    let Some((ordinal, target, source)) = selected else {
                        return Ok(None);
                    };
                    bind_role(&mut roles, gather.source_role, &target.id);
                    if index == 0 {
                        first_source = Some(ordinal);
                    }
                    if let Some(key) = gather.tool_role {
                        if roles.contains_key(key) {
                            continue;
                        }
                        let spec = role(key)?;
                        if self.learned_stock.is_none() {
                            self.learned_stock = Some(LearnedStock::prepare(
                                state,
                                meters,
                                &self.actor,
                                &self.budget,
                            )?);
                        }
                        let stock = self
                            .learned_stock
                            .as_ref()
                            .ok_or(ExecutionError::Invariant)?;
                        let Some(lot) = stock.select(state, spec, meters, |lot, definition| {
                            definition
                                .gathering_yield(&source.definition.pin.id)
                                .is_some()
                                && remaining_stock(&debits, &lot.id, lot.quantity) > 0
                                && (gather.mode != GatheringMode::EquippedTool
                                    || (lot.equipped && definition.equips_for_gathering()))
                        })?
                        else {
                            return Ok(None);
                        };
                        bind_role(&mut roles, key, &lot.id);
                    }
                }
                LearnedLeaf::Fire(fire) => {
                    let Some(heat) = heat_target else {
                        return Ok(None);
                    };
                    if !bind_role(&mut roles, fire.heat_role, &heat.id) {
                        return Ok(None);
                    }
                    if let Some(ItemArgument::Role(key)) = fire.item {
                        if let Some(id) = roles.get(key).and_then(SqlCell::as_str) {
                            if !(index == 0 && prior_first.is_some())
                                && !crate::install::owned_by(
                                    &state.physical,
                                    &state.installed.retained,
                                    &self.actor,
                                    id,
                                )?
                                .is_some_and(|lot| {
                                    remaining_stock(&debits, id, lot.available_quantity) >= 1
                                })
                            {
                                return Ok(None);
                            }
                            record_debit(&mut debits, id, 1)?;
                            continue;
                        }
                        let spec = role(key)?;
                        if self.learned_stock.is_none() {
                            self.learned_stock = Some(LearnedStock::prepare(
                                state,
                                meters,
                                &self.actor,
                                &self.budget,
                            )?);
                        }
                        let stock = self
                            .learned_stock
                            .as_ref()
                            .ok_or(ExecutionError::Invariant)?;
                        let Some(lot) = stock.select(state, spec, meters, |lot, definition| {
                            fire_rule.is_some_and(|rule| rule.accepts_fuel(definition))
                                && remaining_stock(&debits, &lot.id, lot.quantity) >= 1
                        })?
                        else {
                            return Ok(None);
                        };
                        bind_role(&mut roles, key, &lot.id);
                        record_debit(&mut debits, &lot.id, 1)?;
                    }
                }
                LearnedLeaf::Prepare(cook) => {
                    let Some(heat) = heat_target else {
                        return Ok(None);
                    };
                    if !bind_role(&mut roles, cook.heat_role, &heat.id) {
                        return Ok(None);
                    }
                    for input in &cook.recipe.definition.inputs {
                        let Some(ItemArgument::Role(key)) = cook.ingredient(&input.role) else {
                            continue;
                        };
                        if let Some(id) = roles.get(key).and_then(SqlCell::as_str) {
                            if !(index == 0 && prior_first.is_some())
                                && !crate::install::owned_by(
                                    &state.physical,
                                    &state.installed.retained,
                                    &self.actor,
                                    id,
                                )?
                                .is_some_and(|lot| {
                                    remaining_stock(&debits, id, lot.available_quantity)
                                        >= input.quantity
                                })
                            {
                                return Ok(None);
                            }
                            record_debit(&mut debits, id, input.quantity)?;
                            continue;
                        }
                        let spec = role(key)?;
                        if self.learned_stock.is_none() {
                            self.learned_stock = Some(LearnedStock::prepare(
                                state,
                                meters,
                                &self.actor,
                                &self.budget,
                            )?);
                        }
                        let stock = self
                            .learned_stock
                            .as_ref()
                            .ok_or(ExecutionError::Invariant)?;
                        let Some(lot) = stock.select(state, spec, meters, |lot, definition| {
                            input.definition_id == definition.pin.id
                                && remaining_stock(&debits, &lot.id, lot.quantity) >= input.quantity
                        })?
                        else {
                            return Ok(None);
                        };
                        bind_role(&mut roles, key, &lot.id);
                        record_debit(&mut debits, &lot.id, input.quantity)?;
                    }
                }
                LearnedLeaf::Consume(_) => (),
            }
        }
        let bindings = SqlCell::Object(roles);
        if !method.permits_bindings(&bindings) {
            return Ok(None);
        }
        custody.resize(bindings.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        Ok(Some(PracticalBindings {
            roles: (bindings, custody),
            heat_body,
            prior_first,
            first_source,
        }))
    }
}
