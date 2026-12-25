//! Catalogue choices come from already permitted exact topology. The host
//! removes roots/parts the selected observer has not currently acquired.
use super::*;
use crate::execution::ExecutionError;
use crate::host::{ByteBudget, ByteReservation};
use crate::simulation::SimulationState;
use crate::state::Entity;

pub(crate) struct BoundaryCandidates {
    pub post_slots: Vec<String>,
    pub panel_spans: Vec<PanelSpan>,
    pub gate_spans: Vec<GateSpan>,
    pub edit_parts: Vec<EditPart>,
    _custody: ByteReservation,
}
pub(crate) struct PanelSpan {
    pub from_slot: String,
    pub to_slot: String,
}
pub(crate) struct GateSpan {
    pub from_slot: String,
    pub to_slot: String,
    pub third_slot: String,
    pub parking_section_id: String,
}
pub(crate) struct EditPart {
    pub item_id: String,
    pub operation: &'static str,
    pub released: Vec<String>,
}

pub(crate) fn catalogue_candidates(
    state: &SimulationState, actor: &str, root: &Entity, rules: &family::BoundaryRules,
    budget: &ByteBudget,
) -> Result<Option<BoundaryCandidates>, ExecutionError> {
    let Some(assembly @ Assembly::Boundary { parts, sections, gates, lowered_ids, active_edit, retired: None, .. })
        = root.assembly.as_deref()
    else { return Ok(None); };
    if active_edit.as_ref().is_some_and(|edit| edit.actor_id != actor) {
        return Ok(None);
    }
    let bound = assembly.heap_bytes().ok_or(ExecutionError::Capacity)?
        .checked_mul(24).and_then(|bytes| bytes.checked_add(8_192)).ok_or(ExecutionError::Capacity)?;
    let custody = budget.reserve(bound)?;
    let mut posts = Vec::new();
    let mut result = BoundaryCandidates {
        post_slots: Vec::new(), panel_spans: Vec::new(), gate_spans: Vec::new(),
        edit_parts: Vec::new(), _custody: custody,
    };
    ready_posts(state, root, assembly, rules, &mut posts)?;
    let retained = parts.len() + lowered_ids.len();
    result.post_slots = open_post_slots(&posts, rules, parts, retained);
    if panel_room(rules, sections.len(), retained) {
        each_panel_span(&posts, sections, |from, to| {
            result.panel_spans.push(PanelSpan { from_slot: from.into(), to_slot: to.into() });
            Ok(())
        })?;
    }
    if sections.len() < rules.limits.sections && gates.len() < rules.limits.gates && retained + 9 <= rules.limits.parts {
        for section in sections.values() {
            let Section::AccessPanel(park) = section else { continue; };
            if gates.values().any(|gate| gate.parking_section_id == park.id) { continue; }
            for (to, third) in [(&park.from_post_id, &park.to_post_id), (&park.to_post_id, &park.from_post_id)] {
                let tall = |id: &str| posts.iter().find(|(post, _)| post.role == BoundaryRole::GatePost && post.item_id == id);
                let Some(((to, b), (third, c))) = tall(to).zip(tall(third)) else { continue; };
                let a = [b[0] * 2 - c[0], b[1] * 2 - c[1]];
                let Some((from, _)) = posts.iter().find(|(post, grid)| post.role == BoundaryRole::GatePost && *grid == a)
                else { continue; };
                if prepare::section_can_extend(sections, &from.item_id, &to.item_id) {
                    result.gate_spans.push(GateSpan {
                        from_slot: from.slot.clone(), to_slot: to.slot.clone(), third_slot: third.slot.clone(),
                        parking_section_id: park.id.clone(),
                    });
                }
            }
        }
    }
    for part in parts.values() {
        let id = &part.item_id;
        let operations = ["reclaim-post", "remove-boundary-panel", "remove-boundary-gate"];
        for operation in operations {
            if let Some((released, _)) = prepare::reclaim_items(operation, id, parts, sections, gates) {
                result.edit_parts.push(EditPart {
                    item_id: id.clone(), operation, released: released.into_iter().map(str::to_owned).collect(),
                });
            }
        }
        if let Some((key, pin)) = prepare::integrity_key(part.role).and_then(|key| rules.integrity.get(key).map(|pin| (key, pin)))
            && rules.repair.roles.iter().any(|role| role == key)
            && let Some((item, _)) = assembly.installed_part(&state.physical.entities, &root.id, id)
            && let Some(definition) = state.installed.attributes.get(&pin.id).filter(|def| def.pin() == pin)
            && let Some((_, max)) = crate::status::attribute_range(Some(item), definition.value())
            && item.attributes.as_ref().and_then(|values| values.get(&pin.id))
                .is_some_and(|condition| matches!(condition.value, crate::values::AttributeValue::Number(n) if n > 0. && n < max))
        {
            result.edit_parts.push(EditPart { item_id: id.clone(), operation: "repair-boundary", released: Vec::new() });
        }
    }
    Ok(Some(result))
}

fn ready_posts<'a>(
    state: &SimulationState, root: &Entity, assembly: &'a Assembly, rules: &family::BoundaryRules,
    posts: &mut Vec<(&'a BoundaryPart, [i64; 2])>,
) -> Result<(), ExecutionError> {
    let Assembly::Boundary { parts, .. } = assembly else { return Err(ExecutionError::Invariant); };
    for part in parts.values().filter(|part| matches!(part.role, BoundaryRole::Post | BoundaryRole::GatePost)) {
        let local = grid(&part.slot).ok_or(ExecutionError::Invariant)?;
        if assembly.installed_part(&state.physical.entities, &root.id, &part.item_id)
            .is_some_and(|(item, _)| prepare::intact(item, part.role, rules))
        {
            posts.push((part, local));
        }
    }
    Ok(())
}

fn open_post_slots(
    posts: &[(&BoundaryPart, [i64; 2])],
    rules: &family::BoundaryRules,
    parts: &IndexMap<String, BoundaryPart>,
    retained: usize,
) -> Vec<String> {
    let mut slots = Vec::new();
    if parts.is_empty() && retained < rules.limits.parts {
        slots.push("[0,0]".into());
    }
    if retained < rules.limits.parts {
        for (_, [x, z]) in posts {
            for [x, z] in [[x + 1, *z], [x - 1, *z], [*x, z + 1], [*x, z - 1]] {
                if x.unsigned_abs() > rules.limits.sections as u64 || z.unsigned_abs() > rules.limits.sections as u64 {
                    continue;
                }
                let slot = format!("[{x},{z}]");
                if parts.values().any(|part| part.slot == slot) || slots.contains(&slot) {
                    continue;
                }
                slots.push(slot);
            }
        }
    }
    slots
}

fn panel_room(rules: &family::BoundaryRules, sections: usize, retained: usize) -> bool {
    sections < rules.limits.sections && retained + rules.joints.panel_ties.len() < rules.limits.parts
}
fn each_panel_span(
    posts: &[(&BoundaryPart, [i64; 2])],
    sections: &IndexMap<String, Section>,
    mut emit: impl FnMut(&str, &str) -> Result<(), ExecutionError>,
) -> Result<(), ExecutionError> {
    for (index, (from, a)) in posts.iter().enumerate() {
        for (to, b) in &posts[index + 1..] {
            if a[0].abs_diff(b[0]) + a[1].abs_diff(b[1]) == 1
                && prepare::section_can_extend(sections, &from.item_id, &to.item_id)
            {
                emit(&from.slot, &to.slot)?;
            }
        }
    }
    Ok(())
}

/// Enumerate either post sockets or panel spans on one observed root without
/// preparing its unrelated operations. A panel emits two endpoints.
pub(crate) fn visit_build_locations(
    state: &SimulationState, actor: &str, root: &Entity, rules: &family::BoundaryRules,
    budget: &ByteBudget, panel: bool, mut emit: impl FnMut(&str, Option<&str>) -> Result<(), ExecutionError>,
) -> Result<(), ExecutionError> {
    let Some(assembly @ Assembly::Boundary { parts, lowered_ids, sections, active_edit, retired: None, .. })
        = root.assembly.as_deref()
    else { return Ok(()); };
    let retained = parts.len() + lowered_ids.len();
    if active_edit.as_ref().is_some_and(|edit| edit.actor_id != actor)
        || if panel { !panel_room(rules, sections.len(), retained) } else { retained >= rules.limits.parts }
    { return Ok(()); }
    let extra = if panel { 0 } else { (parts.len() + 1) * 8 * (std::mem::size_of::<String>() + 32) };
    let _scratch = budget.reserve(parts.len().checked_mul(std::mem::size_of::<(&BoundaryPart, [i64; 2])>())
        .and_then(|bytes| bytes.checked_add(extra)).ok_or(ExecutionError::Capacity)?)?;
    let mut posts = Vec::with_capacity(parts.len());
    ready_posts(state, root, assembly, rules, &mut posts)?;
    if panel {
        each_panel_span(&posts, sections, |from, to| emit(from, Some(to)))
    } else {
        for slot in open_post_slots(&posts, rules, parts, retained) {
            emit(&slot, None)?;
        }
        Ok(())
    }
}

pub(crate) fn preview_boxes(
    state: &SimulationState, actor: &str, plan: &BoundaryPlan, budget: &ByteBudget,
) -> Result<Vec<(String, BoundaryRole, Bounds)>, ExecutionError> {
    Ok(match prepare::prepare(state, actor, plan, None, budget)? {
        Ok(prepare::PreparedBoundary { edit: prepare::PreparedEdit::Camp(camp), .. }) => camp.visuals,
        _ => Vec::new(),
    })
}
