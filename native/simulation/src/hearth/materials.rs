//! Choose exact accessible origins under one current grant. The caller uses
//! the same admissible lot predicate as consumption and never combines rights.
use super::{Definition, Stone};
use crate::construction_gather::{
    ConstructionGather, ConstructionScope, MaterialGrant, MaterialGrantFence,
};
use crate::execution::{CoreMutation, ExecutionError};
use crate::host::retained_size::{HeapBytes, heap_sum};
use crate::host::{ByteBudget, ByteReservation};
use crate::simulation::SimulationState;
use crate::state::{Entity, SurfacePoint};
use crate::work::WorkUnit;
use crate::stock_transfer::limits;
use std::mem::size_of;

pub(crate) enum MaterialSelection {
    Ready {
        grant: Option<MaterialGrantFence>,
        stones: Vec<Stone>,
        custody: ByteReservation,
    },
    Incomplete,
    /// The first material that is short, and how much was found.
    Insufficient { input: usize, found: u64 },
}

pub(crate) fn select_materials(
    core: &mut CoreMutation<'_>,
    actor_id: &str,
    definition: &Definition,
    site: &SurfacePoint,
    budget: &ByteBudget,
) -> Result<MaterialSelection, ExecutionError> {
    let mut custody = budget.reserve(
        site.surface_id.len() + size_of::<crate::construction_gather::ConstructionSite>(),
    )?;
    let world = &*core.state;
    let actor = world
        .physical
        .entities
        .get(actor_id)
        .ok_or(ExecutionError::MissingActor)?;
    let authority = &core.journal.material_gather;
    let scope = authority.scope()?;
    let bounds = (scope == ConstructionScope::Restricted)
        .then(|| super::site::grant_bounds(site, definition));
    let mut incomplete = false;
    let transfer = limits();
    let mut has_claims = false;
    let mut short = (0, 0);
    for allow_claims in [false, true] {
        if allow_claims && !has_claims { break; }
        let choices = (scope == ConstructionScope::Ordinary).then_some(None).into_iter()
            .chain(authority.hearth_grants().map(Some));
    for grant in choices {
        core.journal.meters.charge(&[(WorkUnit::Candidates, 1)])?;
        if let Some(grant) = grant
            && !bounds.as_ref().is_some_and(|bounds| {
                grant.permits_hearth(&actor.id, world.physical.header.sim_time, bounds)
            })
        {
            continue;
        }
        custody.resize(
            size_of::<crate::construction_gather::ConstructionSite>()
                + site.surface_id.len()
                + transfer.moved_lots * size_of::<Stone>(),
        )?;
        let mut stones = Vec::with_capacity(transfer.moved_lots);
        let mut open: Vec<u64> = definition.inputs.iter().map(|input| input.quantity).collect();
        let mut examined = 0;
        world.inventory.visit_owned_until(
            &world.physical.entities,
            &actor.id,
            &actor.id,
            &mut |entity, _| {
                core.journal.meters.charge(&[(WorkUnit::Candidates, 1)])?;
                examined += 1;
                if examined > transfer.examined {
                    incomplete = true;
                    return Ok(true);
                }
                let Some(lot) = entity
                    .item
                    .as_ref()
                    // Something worn or held is in use, not a supply.
                    .filter(|_| !entity.is_worn())
                else {
                    return Ok(false);
                };
                let Some(input) = definition.inputs.iter().zip(&open).position(|(input, open)| {
                    *open != 0 && input.definition == lot.definition_pin
                }) else {
                    return Ok(false);
                };
                let origins = lot.material_origin_ids.as_deref().unwrap_or_default();
                if grant.is_some_and(|grant| {
                    origins.is_empty() || !grant.permits_origins(
                        origins,
                        lot.material_contribution_ids.as_deref().unwrap_or_default(),
                    )
                }) {
                    return Ok(false);
                }
                let previous = actor.actor.as_ref().and_then(|actor| actor.action.as_ref());
                let released = previous
                    .and_then(|action| action.hearth_work.as_ref())
                    .and_then(|work| work.stones.iter().find(|stone| stone.item_id == entity.id))
                    .map_or(0, |stone| stone.quantity);
                let still_held = world
                    .physical
                    .holds
                    .quantity(&entity.id)
                    .saturating_sub(released);
                let quantity = open[input].min(lot.quantity.saturating_sub(still_held));
                if quantity == 0 {
                    return Ok(false);
                }
                if !crate::execution::can_debit_lot_after_hold(world, entity, quantity, still_held)
                {
                    return Ok(false);
                }
                let claim_revision = crate::property::disclosed_claim(entity, &actor.id, true);
                if claim_revision.is_some() && !allow_claims {
                    has_claims = true;
                    return Ok(false);
                }
                let bytes = heap_sum([
                    origins.iter().try_fold(0usize, |bytes, id| bytes.checked_add(id.len()))
                        .ok_or(ExecutionError::Capacity)?,
                    origins.len() * size_of::<String>(),
                    entity.id.len(),
                ])
                .ok_or(ExecutionError::Capacity)?;
                core.journal.meters.charge(&[
                    (WorkUnit::Candidates, origins.len() as u64),
                    (WorkUnit::OutputBytes, bytes as u64),
                ])?;
                custody.resize(
                    custody
                        .bytes()
                        .checked_add(bytes)
                        .ok_or(ExecutionError::Capacity)?,
                )?;
                stones.push(Stone {
                    input,
                    item_id: entity.id.clone(),
                    quantity,
                    origin_ids: origins.to_vec(),
                    claim_revision,
                });
                open[input] -= quantity;
                let done = open.iter().all(|open| *open == 0);
                let at_limit = !done && stones.len() == transfer.moved_lots;
                incomplete |= at_limit;
                Ok(done || at_limit)
            },
        )?;
        if let Some(input) = open.iter().position(|open| *open != 0) {
            short = (input, definition.inputs[input].quantity - open[input]);
        } else {
            custody.resize(
                custody
                    .bytes()
                    .checked_add(grant.map_or(0, |grant| grant.id.len()))
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            return Ok(MaterialSelection::Ready {
                grant: grant.map(|grant| authority.hearth_fence(grant)).transpose()?,
                stones,
                custody,
            });
        }
    }
    }
    Ok(if incomplete {
        MaterialSelection::Incomplete
    } else {
        MaterialSelection::Insufficient { input: short.0, found: short.1 }
    })
}

/// Checks exact grant, actor life and own claim identities without a stock
/// scan. The one selected physical candidate may then prepare its debit.
pub(crate) fn current_problem(
    world: &SimulationState,
    authority: &ConstructionGather,
    actor: &Entity,
    action: &crate::state::Action,
    definition: &Definition,
    at: f64,
    budget: &ByteBudget,
) -> Result<Option<&'static crate::worlds::InstalledActionMessage>, ExecutionError> {
    let Some(work) = &action.hearth_work else {
        return Err(ExecutionError::Invariant);
    };
    if actor.physical_life().unwrap_or_default() != work.physical_life {
        return Ok(Some(&super::messages().changed));
    }
    let grant = match (authority.scope()?, action.construction_grant.as_deref()) {
        (ConstructionScope::Ordinary, None) => None,
        (ConstructionScope::Restricted, Some(fence)) => {
            let _bounds = budget.reserve(
                work.site.surface_id.len() + size_of::<crate::construction_gather::ConstructionSite>(),
            )?;
            let bounds = super::site::grant_bounds(&work.site, definition);
            let Some(grant) = authority.current_hearth_grant(fence, &actor.id, at, &bounds)? else {
                return Ok(Some(&super::messages().changed));
            };
            Some(grant)
        }
        _ => return Ok(Some(&super::messages().changed)),
    };
    for (index, stone) in work.stones.iter().enumerate() {
        if !stone_current(world, actor, action, definition, grant, index, stone)? {
            return Ok(Some(&super::messages().changed_material));
        }
    }
    Ok(None)
}

fn stone_current(
    world: &SimulationState,
    actor: &Entity,
    action: &crate::state::Action,
    definition: &Definition,
    grant: Option<&MaterialGrant>,
    index: usize,
    stone: &Stone,
) -> Result<bool, ExecutionError> {
    let Some(entity) = world.physical.entities.get(&stone.item_id) else {
        return Ok(false);
    };
    let Some(lot) = entity.item.as_ref() else {
        return Ok(false);
    };
    let own = crate::install::owned_by(
        &world.physical,
        &world.installed.retained,
        &actor.id,
        &entity.id,
    )?;
    let held = world.physical.holds.quantity(&entity.id);
    let Some(material) = definition.material_of(stone) else {
        return Ok(false);
    };
    Ok(own.is_some()
        && lot.definition_pin == *material
        && crate::property::disclosed_claim(entity, &actor.id, true)
            .is_none_or(|revision| Some(revision) == stone.claim_revision)
        && lot.material_origin_ids.as_deref().unwrap_or_default() == stone.origin_ids.as_slice()
        && grant.is_none_or(|grant| grant.permits_origins(
            &stone.origin_ids,
            lot.material_contribution_ids.as_deref().unwrap_or_default(),
        ))
        && world.physical.holds.matches(
            &actor.id,
            &action.id,
            index,
            stone,
            material,
        )
        && crate::execution::can_debit_lot_after_hold(
            world,
            entity,
            stone.quantity,
            held.saturating_sub(stone.quantity),
        ))
}

/// One digest binds this actor, site and the exact surviving materials. The
/// public review names only the actor's known claimed lots and their sources.
pub(crate) fn prepare_review(
    world: &SimulationState, actor: &str, definition: &crate::values::DefinitionPin,
    site: &SurfacePoint, stones: &[Stone], budget: &ByteBudget,
) -> Result<(super::MaterialReview, ByteReservation), ExecutionError> {
    let entities = &world.physical.entities;
    let person = entities.get(actor).ok_or(ExecutionError::MissingActor)?;
    let mut custody = budget.reserve(
        stones.iter().try_fold(1024 + 6 * (
            actor.len() + world.generation.len() + site.surface_id.len()
                + definition.id.len() + definition.digest.len()
        ), |sum, stone| {
            let entity = entities.get(&stone.item_id)?;
            let parent = entities.get(crate::install::inventory_parent(entity)?)?;
            sum.checked_add(stone.heap_bytes()?.checked_mul(8)?)?
                .checked_add(entity.name.storage_bytes())?
                .checked_add(parent.name.storage_bytes())?
                .checked_add(size_of::<super::MaterialReviewLine>())
        }).ok_or(ExecutionError::Capacity)?
    )?;
    let encoded = crate::encoding::json_record(&(
        "hearth-materials", actor, person.physical_life(), &world.generation, definition, site, stones,
    )).map_err(|_| ExecutionError::Invariant)?;
    let digest = crate::encoding::sha256_hex(encoded.as_bytes());
    let mut materials = Vec::new();
    for stone in stones.iter().filter(|stone| stone.claim_revision.is_some()) {
        let entity = entities.get(&stone.item_id).ok_or(ExecutionError::Invariant)?;
        let parent = crate::install::inventory_parent(entity).and_then(|id| entities.get(id))
            .ok_or(ExecutionError::Invariant)?;
        materials.push(super::MaterialReviewLine { name: entity.name.clone(), source: parent.name.clone(),
            quantity: stone.quantity, concern: crate::property::known_claim() });
    }
    let review = super::MaterialReview { digest, materials };
    drop(encoded);
    custody.resize(review.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
    Ok((review, custody))
}
