//! Ordinary exact boundary work. Installed family and support mean the same
//! thing in planning, elapsed execution and the final topology mutation.
use super::*;
use crate::state::{Bounds, Point, SurfacePoint};
use crate::values::is_safe_record_id;

mod plan;
pub(crate) mod prepare;
pub use plan::{BoundaryPlan, BoundaryStep};
pub(crate) use prepare::{BoundaryWork, PreparedBoundary};
pub(crate) mod making_room;
mod choices;
pub(crate) use choices::{catalogue_candidates, preview_boxes, visit_build_locations};

/// Resolve an exact grounded lot's physical use claim through its indexed root
/// and actual inventory parent. Callers separately authorize knowledge of it.
fn lowered_pile<'a>(
    state: &'a crate::simulation::PhysicalState,
    installed: &crate::simulation::InstalledWorld,
    root: &crate::state::Entity,
    item_id: &str,
) -> Option<&'a crate::state::Entity> {
    let Assembly::Boundary { lowered_ids, family, .. } = root.assembly.as_deref()? else { return None; };
    if !lowered_ids.contains(item_id) || state.holds.quantity(item_id) != 0 { return None; }
    let item = state.entities.get(item_id)?;
    let lot = item.item.as_ref()?;
    let claim = lot.assembly_claim.as_ref()?;
    if lot.quantity != 1 || claim.root_id != root.id || &claim.family != family { return None; }
    let crate::state::Placement::Contained { parent_entity_id, .. } = item.placement.as_ref()? else { return None; };
    let pile = state.entities.get(parent_entity_id)?;
    crate::ground_items::is_item_pile(&installed.observation_rules.value().pile_kind, pile)
        .then_some(pile)
}

/// Visit the raised boundary's lowered lots disclosed by the actor's current
/// bounded inspection of one actual ground pile. No other inventory is read.
pub(crate) fn with_inspected_lowered(
    state: &crate::simulation::SimulationState,
    actor: &str,
    root: &crate::state::Entity,
    budget: &crate::host::ByteBudget,
    mut visit: impl FnMut(&str, &crate::state::Named) -> bool,
) -> Result<(), crate::execution::ExecutionError> {
    let Some(source) = crate::ground_items::inspection::WorldStorage::inspected_selection(state, actor) else { return Ok(()); };
    if source.container.id != source.root.id
        || !crate::ground_items::is_item_pile(&state.installed.observation_rules.value().pile_kind, source.root)
    { return Ok(()); }
    let Some(page) = source.inspection(budget)? else { return Ok(()); };
    for (id, name) in page.item_ids.iter().zip(&page.item_names) {
        if lowered_pile(&state.physical, &state.installed, root, id).is_some_and(|pile| pile.id == source.root.id)
            && visit(id, name)
        { break; }
    }
    Ok(())
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct ConstructionCopy {
    pub unavailable: crate::worlds::InstalledActionMessage,
    pub obstructed: crate::worlds::InstalledActionMessage,
    pub changed: crate::worlds::InstalledActionMessage,
    pub allocation: crate::worlds::InstalledActionMessage,
    pub available: crate::worlds::InstalledActionMessage,
    pub completed: crate::worlds::InstalledActionMessage,
    pub completed_clause: String,
}

pub(crate) fn copy() -> &'static ConstructionCopy {
    static COPY: std::sync::LazyLock<ConstructionCopy> = std::sync::LazyLock::new(|| {
        serde_json::from_str(include_str!("../../../../packages/domain/src/worlds/base/boundary-use-copy.json"))
            .expect("authored boundary construction language")
    });
    &COPY
}

pub(crate) fn heading(orientation: u8) -> f64 {
    f64::from(orientation) * std::f64::consts::FRAC_PI_2
}

pub(crate) fn grid(value: &str) -> Option<[i64; 2]> {
    let [x, z]: [i64; 2] = serde_json::from_str(value).ok()?;
    (value.len() <= 32 && value == format!("[{x},{z}]")
        && [x, z].into_iter().all(|n| n.unsigned_abs() <= crate::identity::MAX_SAFE_INTEGER))
        .then_some([x, z])
}

pub(crate) fn valid_saved(
    state: &crate::simulation::PhysicalState,
    installed: &crate::simulation::InstalledWorld,
    actor: &crate::state::Entity,
    action: &crate::state::Action,
) -> bool {
    let Some(work) = action.assembly_phase.as_deref().filter(|work| work.plan.valid()) else { return false; };
    let (family_id, family_version, family_digest) = work.plan.family();
    let Some(family) = installed.retained.structures.get(family_id)
        .filter(|family| family.pin.version == family_version && family.pin.digest == family_digest)
    else { return false; };
    let site = work.plan.site();
    let root_valid = work.plan.root().is_none_or(|id| {
        let Some(root) = state.entities.get(id) else { return false; };
        root.supported_position().as_ref() == Some(site)
            && !matches!(&work.plan, BoundaryPlan::Grounded { orientation, .. } if root.spatial.heading != heading(*orientation))
            && matches!(root.assembly.as_deref(), Some(Assembly::Boundary { family: pin, revision, active_edit: Some(edit), retired: None, .. }
                | Assembly::Building { family: pin, revision, active_edit: Some(edit), retired: None, .. })
                if pin == &family.pin && Some(*revision) == work.plan.expected_revision()
                    && edit.actor_id == actor.id && edit.invocation_id == action.id)
    });
    // The step's authored duration, and the item it takes back if there is one.
    let (seconds, step) = match (&work.plan, &family.rules) {
        (BoundaryPlan::Grounded { steps, .. }, family::FamilyRules::Boundary(rules)) => {
            let Some(step) = steps.first() else { return false; };
            (rules.seconds.get(step.operation()), Some(step))
        }
        (BoundaryPlan::Building { step: Some(step), .. }, family::FamilyRules::Building(rules)) =>
            (building::StepKind::of(step).and_then(|kind| rules.seconds.get(&kind)), None),
        _ => return false,
    };
    let destination_surface = match step {
        Some(BoundaryStep::ReclaimLowered { item_id, .. }) => {
            let Some(root) = work.plan.root().and_then(|id| state.entities.get(id)) else { return false; };
            let Some(pile) = lowered_pile(state, installed, root, item_id) else { return false; };
            if work.lowered_source.as_deref() != Some(pile.id.as_str()) { return false; }
            let Some((_, surface)) = pile.world_support() else { return false; };
            surface
        }
        _ if work.lowered_source.is_none() => &site.surface_id,
        _ => return false,
    };
    root_valid && actor.physical_life() == Some(work.physical_life)
        && work.waiting_until.is_none_or(|until| until.is_finite() && action.stage == "working")
        && action.valid_work_point(work.point, destination_surface)
        && seconds == Some(&action.total_seconds)
        && action.remaining_seconds >= 0. && action.remaining_seconds <= action.total_seconds
        && work.materials.iter().enumerate().all(|(index, use_)| {
            use_.quantity > 0 && work.materials[..index].iter().all(|other| other.item_id != use_.item_id)
                && state.holds.matches_item(&actor.id, &action.id,
                    &crate::item_holds::ActionHoldKey::BoundaryInput(index).id(&action.id),
                    &use_.item_id, use_.quantity, &use_.definition)
        })
}
