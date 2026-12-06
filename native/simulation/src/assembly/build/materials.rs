//! Select exact material lots under one current site grant. Holds reserve
//! only those lots. Completion never searches for replacements.
use super::*;
use crate::construction_gather::{ConstructionGather, ConstructionSite, MaterialGrantFence};
use crate::execution::{CoreMutation, ExecutionError};
use crate::host::ByteReservation;
use crate::item_holds::ActionHoldKey;
use crate::simulation::SimulationState;
use crate::state::{Action, Entity, EntityStore, Placement};
use crate::work::WorkUnit;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Lot {
    pub(crate) item_id: String,
    pub(crate) definition: DefinitionPin,
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    pub(crate) quantity: u64,
    pub(crate) origin_ids: Vec<String>,
}
heap_record!(Lot {
    item_id,
    definition,
    origin_ids
});

pub(crate) enum Selected {
    Ready {
        lots: Vec<Lot>,
        tool: Option<String>,
        grant: MaterialGrantFence,
        custody: ByteReservation,
    },
    Grant,
    Materials,
}

pub(crate) fn select(
    core: &mut CoreMutation<'_>,
    actor: &str,
    blueprint: &Blueprint,
    bounds: &ConstructionSite,
    budget: &ByteBudget,
) -> Result<Selected, ExecutionError> {
    let world = &*core.state;
    let person = world
        .physical
        .entities
        .get(actor)
        .ok_or(ExecutionError::MissingActor)?;
    let at = world.physical.header.sim_time;
    let authority = &core.journal.material_gather;
    let previous = person
        .actor
        .as_ref()
        .and_then(|actor| actor.action.as_ref())
        .and_then(|action| action.assembly_work.as_ref());
    let mut permitted = false;
    for grant in authority.hearth_grants() {
        core.journal.meters.charge(&[(WorkUnit::Candidates, 1)])?;
        if !grant.permits_assembly(
            actor,
            at,
            bounds,
            blueprint.operations(),
            blueprint.gate_family(),
        ) {
            continue;
        }
        permitted = true;
        let total = blueprint
            .inputs
            .iter()
            .map(|(_, quantity)| *quantity as usize)
            .sum::<usize>();
        let mut custody =
            budget.reserve(total * size_of::<Lot>() + blueprint.inputs.len() * size_of::<u64>())?;
        let mut lots = Vec::with_capacity(total);
        let mut open = blueprint
            .inputs
            .iter()
            .map(|(_, quantity)| *quantity)
            .collect::<Vec<_>>();
        let mut needed = total as u64;
        let mut tool = None;
        let mut examined = 0;
        world.inventory.visit_owned_until(
            &world.physical.entities,
            actor,
            actor,
            &mut |item, _| {
                core.journal.meters.charge(&[(WorkUnit::Candidates, 1)])?;
                examined += 1;
                if examined > crate::stock_transfer::limits().examined {
                    return Ok(true);
                }
                let Some(lot) = item.item.as_ref() else {
                    return Ok(false);
                };
                if tool.is_none()
                    && blueprint.tools.contains(&lot.definition_pin)
                    && lot.quantity > 0
                {
                    custody.resize(
                        custody
                            .bytes()
                            .checked_add(item.id.len())
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    tool = Some(item.id.clone());
                }
                let entry = blueprint
                    .inputs
                    .iter()
                    .position(|(pin, _)| *pin == lot.definition_pin)
                    .filter(|index| open[*index] > 0);
                if let Some(index) = entry.filter(|_| usable_part(item, actor)) {
                    let old = previous
                        .and_then(|work| work.lots.iter().find(|part| part.item_id == item.id))
                        .map_or(0, |part| part.quantity);
                    let held = world.physical.holds.quantity(&item.id).saturating_sub(old);
                    let quantity = open[index].min(lot.quantity.saturating_sub(held));
                    if quantity > 0
                        && let Some(origins) = &lot.material_origin_ids
                    {
                        core.journal
                            .meters
                            .charge(&[(WorkUnit::Candidates, origins.len() as u64)])?;
                        if !grant.permits_origins(
                            origins,
                            lot.material_contribution_ids.as_deref().unwrap_or_default(),
                        ) {
                            return Ok(false);
                        }
                        let pin = lot
                            .definition_pin
                            .heap_bytes()
                            .ok_or(ExecutionError::Capacity)?;
                        let origins_bytes = origins.heap_bytes().ok_or(ExecutionError::Capacity)?;
                        custody.resize(
                            custody
                                .bytes()
                                .checked_add(item.id.len() + pin + origins_bytes)
                                .ok_or(ExecutionError::Capacity)?,
                        )?;
                        lots.push(Lot {
                            item_id: item.id.clone(),
                            quantity,
                            definition: lot.definition_pin.clone(),
                            origin_ids: origins.clone(),
                        });
                        open[index] -= quantity;
                        needed -= quantity;
                    }
                }
                Ok(needed == 0 && (blueprint.tools.is_empty() || tool.is_some()))
            },
        )?;
        if needed == 0 && (blueprint.tools.is_empty() || tool.is_some()) {
            custody.resize(
                custody
                    .bytes()
                    .checked_add(grant.id.len())
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            return Ok(Selected::Ready {
                lots,
                tool,
                grant: authority.hearth_fence(grant)?,
                custody,
            });
        }
    }
    Ok(if permitted {
        Selected::Materials
    } else {
        Selected::Grant
    })
}

pub(crate) fn usable_part(item: &Entity, actor: &str) -> bool {
    item.item
        .as_ref()
        .is_some_and(|lot| lot.assembly_claim.is_none())
        && matches!(item.placement.as_ref(), Some(Placement::Contained { parent_entity_id, .. }) if parent_entity_id == actor)
}

pub(crate) fn current_problem<'a>(
    world: &'a SimulationState,
    authority: &ConstructionGather,
    actor: &Entity,
    action: &Action,
) -> Result<Option<&'a InstalledActionMessage>, ExecutionError> {
    let Some(work) = &action.assembly_work else {
        return Err(ExecutionError::Invariant);
    };
    let camp = world
        .installed
        .retained
        .camp_blueprints
        .as_ref()
        .ok_or(ExecutionError::Invariant)?;
    let blueprint = camp
        .get(&work.plan.definition)
        .ok_or(ExecutionError::Invariant)?;
    let fence = action
        .construction_grant
        .as_deref()
        .ok_or(ExecutionError::Invariant)?;
    let now = world.physical.header.sim_time;
    let Some(grant) = authority.current_assembly_grant(
        fence,
        &actor.id,
        now,
        &work.bounds,
        blueprint.operations(),
        blueprint.gate_family(),
    )?
    else {
        return Ok(Some(&camp.messages.changed));
    };
    if actor.physical_life() != Some(work.physical_life)
        || (!blueprint.tools.is_empty()
            && !tool_current(world, &actor.id, blueprint, work.tool.as_deref())?)
    {
        return Ok(Some(&camp.messages.changed));
    }
    for (index, expected) in work.lots.iter().enumerate() {
        let held = world.physical.holds.matches_item(
            &actor.id,
            &action.id,
            &ActionHoldKey::AssemblyInput(index).id(&action.id),
            &expected.item_id,
            expected.quantity,
            &expected.definition,
        );
        let Some(item) = world
            .physical
            .entities
            .get(&expected.item_id)
            .filter(|item| usable_part(item, &actor.id))
        else {
            return Ok(Some(&camp.messages.changed));
        };
        let lot = item.item.as_ref().ok_or(ExecutionError::Invariant)?;
        if !held
            || lot.quantity < expected.quantity
            || lot.definition_pin != expected.definition
            || lot.material_origin_ids.as_ref() != Some(&expected.origin_ids)
            || !grant.permits_origins(
                &expected.origin_ids,
                lot.material_contribution_ids.as_deref().unwrap_or_default(),
            )
        {
            return Ok(Some(&camp.messages.changed));
        }
    }
    Ok(None)
}

fn tool_current(
    world: &SimulationState,
    actor: &str,
    blueprint: &Blueprint,
    tool: Option<&str>,
) -> Result<bool, ExecutionError> {
    let Some(id) = tool else {
        return Ok(false);
    };
    Ok(
        crate::install::owned_by(&world.physical, &world.installed.retained, actor, id)?
            .is_some_and(|_| {
                world
                    .physical
                    .entities
                    .get(id)
                    .and_then(|entity| entity.item.as_ref())
                    .is_some_and(|lot| {
                        lot.quantity > 0 && blueprint.tools.contains(&lot.definition_pin)
                    })
            }),
    )
}

pub(crate) fn valid_saved(
    world: &crate::simulation::PhysicalState,
    installed: &crate::simulation::InstalledWorld,
    actor: &Entity,
    action: &Action,
) -> bool {
    let Some(work) = &action.assembly_work else {
        return false;
    };
    let Some(blueprint) = installed
        .retained
        .camp_blueprints
        .as_ref()
        .and_then(|camp| camp.get(&work.plan.definition))
    else {
        return false;
    };
    let entities: &EntityStore = &world.entities;
    if action.stage != "working"
        || action.remaining_seconds < 0.
        || !action.remaining_seconds.is_finite()
        || action.total_seconds != blueprint.work_seconds
        || action.remaining_seconds > action.total_seconds
        || !work.plan.valid()
        || !work.bounds.valid()
        || work.bounds.surface_id != work.plan.site.surface_id
        || actor.physical_life() != Some(work.physical_life)
        || action.target_id.is_some()
        || action.destination.is_some()
        || !action.path.is_empty()
        || action.navigation.is_some()
        || work.tool.is_some() == blueprint.tools.is_empty()
        || action
            .construction_grant
            .as_ref()
            .is_none_or(|fence| fence.revision == 0 || !is_safe_record_id(&fence.id))
    {
        return false;
    }
    let mut amounts = vec![0u64; blueprint.inputs.len()];
    for (index, expected) in work.lots.iter().enumerate() {
        let Some(entry) = blueprint
            .inputs
            .iter()
            .position(|(pin, _)| *pin == expected.definition)
        else {
            return false;
        };
        let Some(item) = entities
            .get(&expected.item_id)
            .filter(|item| usable_part(item, &actor.id))
        else {
            return false;
        };
        if expected.quantity == 0
            || work.lots[..index]
                .iter()
                .any(|prior| prior.item_id == expected.item_id)
            || expected.origin_ids.is_empty()
            || item.item.as_ref().is_none_or(|lot| {
                lot.quantity < expected.quantity
                    || lot.definition_pin != expected.definition
                    || lot.material_origin_ids.as_ref() != Some(&expected.origin_ids)
            })
            || !world.holds.matches_item(
                &actor.id,
                &action.id,
                &ActionHoldKey::AssemblyInput(index).id(&action.id),
                &expected.item_id,
                expected.quantity,
                &expected.definition,
            )
        {
            return false;
        }
        let Some(amount) = amounts[entry].checked_add(expected.quantity) else {
            return false;
        };
        amounts[entry] = amount;
    }
    blueprint
        .inputs
        .iter()
        .zip(amounts)
        .all(|((_, quantity), amount)| *quantity == amount)
}
