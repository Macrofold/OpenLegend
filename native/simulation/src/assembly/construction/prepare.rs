//! Resolve one exact physical phase, shared by preview, elapsed work and
//! commit. Material availability belongs to the inventory and hold owners.
use super::*;
use crate::execution::ExecutionError;
use crate::geometry::{PlacementStance, SolidSpace, StandingQuery};
use crate::host::{ByteBudget, ByteReservation};
use crate::simulation::SimulationState;
use crate::state::Entity;
use crate::values::AttributeValue;
use family::BoundaryRules;
use geometry::Axes;
use solids::{Shape, boundary_solid};

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct MaterialUse {
    pub item_id: String,
    pub definition: DefinitionPin,
    pub quantity: u64,
    pub claim_revision: Option<u64>,
}
heap_record!(MaterialUse { item_id, definition });

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct BoundaryWork {
    pub plan: BoundaryPlan,
    pub physical_life: u64,
    #[serde(default, deserialize_with = "crate::values::deserialize_present_option", skip_serializing_if = "Option::is_none")]
    pub point: Option<Point>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub lowered_source: Option<String>,
    /// Set while the part is ready but something is in its space: when to give up.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub waiting_until: Option<f64>,
    pub materials: Vec<MaterialUse>,
}
heap_record!(BoundaryWork { plan, lowered_source, materials });

pub(crate) struct PartInstall<'a> {
    pub prior_item: &'a str,
    pub role: BoundaryRole,
    pub slot: String,
    pub local: Point,
}

pub(crate) enum Topology<'a> {
    Post,
    Panel { section: String, from: &'a str, to: &'a str, role: BoundaryRole },
    Gate { section: String, from: &'a str, to: &'a str, third: &'a str, parking: &'a str },
    Repair { item: &'a str, condition: &'a DefinitionPin, value: f64, tool: &'a str },
    Reclaim { selected: &'a str, items: Vec<&'a str>, section: Option<&'a str>, destination: Option<&'a str> },
    Lowered { item: &'a str, pile: &'a str, destination: Option<&'a str> },
}

/// One prepared step of work on any structure. The timed-work owner reads
/// everything here except `edit`, which only the final commit understands.
pub(crate) struct PreparedBoundary<'a> {
    pub family: &'a DefinitionPin,
    pub edit: PreparedEdit<'a>,
    pub work_points: Vec<PlacementStance>,
    pub supports: Vec<StandingQuery>,
    pub solid: SolidSpace,
    /// The first pieces of `solid` go up in this step, so nobody may be inside
    /// them. Any others only need to be free of solid things.
    pub fitted_pieces: usize,
    pub materials: Vec<MaterialUse>,
    /// New work can't start without this. The place is still worth checking
    /// first, or someone gathers everything for a spot that never fits.
    pub lacking: Option<&'a crate::worlds::InstalledActionMessage>,
    pub lowered_source: Option<&'a str>,
    pub seconds: f64,
    pub label: &'a str,
    pub _funding: ByteReservation,
}

pub(crate) enum PreparedEdit<'a> {
    Camp(CampEdit<'a>),
    Building(building::prepare::Fitting<'a>),
}

pub(crate) struct CampEdit<'a> {
    pub rules: &'a BoundaryRules,
    pub parts: Vec<PartInstall<'a>>,
    pub topology: Topology<'a>,
    pub visuals: Vec<(String, BoundaryRole, Bounds)>,
}

/// Read exact installed integrity without evaluating a role or damage label
/// as authority. Bindings have no independent authored integrity field.
pub(crate) fn intact(entity: &Entity, role: BoundaryRole, family: &BoundaryRules) -> bool {
    if role == BoundaryRole::Binding {
        return true;
    }
    family.integrity_for(role).and_then(|pin| entity.attributes.as_ref()?.get(&pin.id))
        .is_some_and(|entry| matches!(entry.value, AttributeValue::Number(value) if value > 0.))
}

pub(in crate::assembly) fn stock<'a>(state: &'a SimulationState, actor: &str, id: &str) -> Option<&'a Entity> {
    state.physical.entities.get(id).filter(|entity| {
        entity.retirement.is_none() && entity.container.is_none()
            && entity.item.as_ref().is_some_and(|lot| lot.assembly_claim.is_none())
            && matches!(&entity.placement, Some(crate::state::Placement::Contained { parent_entity_id, .. })
                if parent_entity_id == actor)
    })
}

fn ready_tool(
    state: &SimulationState, actor: &Entity, id: &str, allowed: &[DefinitionPin],
    budget: &ByteBudget,
) -> Result<bool, ExecutionError> {
    let Some(item) = crate::install::owned_item_ancestry(&state.physical, &actor.id, id, |_| {})? else {
        return Ok(false);
    };
    let Some(lot) = item.item.as_ref().filter(|lot| allowed.contains(&lot.definition_pin)) else {
        return Ok(false);
    };
    Ok(lot.quantity > state.physical.holds.quantity_after_replacement(id, actor, budget)?)
}

pub(super) fn section_can_extend(sections: &IndexMap<String, Section>, from: &str, to: &str) -> bool {
    if from == to { return false; }
    let mut starts = 0;
    let mut ends = 0;
    for section in sections.values() {
        let (_, a, b) = section.identity();
        if a == from && b == to || a == to && b == from { return false; }
        starts += usize::from(a == from || b == from);
        ends += usize::from(a == to || b == to);
    }
    if starts >= 2 || ends >= 2 {
        return false;
    }
    if starts == 0 || ends == 0 {
        // The first section establishes a run. Later sections may extend one
        // of its paths, including paths left disconnected by real damage.
        return sections.is_empty() || starts + ends != 0;
    }

    // Both ends already belong to an open path. Connecting different paths
    // is allowed. Closing the same path is allowed when it is the whole run.
    // Walk just this installed path without allocating an auxiliary graph.
    let mut previous = None;
    let mut current = from;
    for traversed in 1..=sections.len() {
        let next = sections.values().find_map(|section| {
            let (_, a, b) = section.identity();
            if a == current && Some(b) != previous {
                Some(b)
            } else if b == current && Some(a) != previous {
                Some(a)
            } else {
                None
            }
        });
        let Some(next) = next else { return true; };
        if next == to {
            return traversed == sections.len();
        }
        previous = Some(current);
        current = next;
    }
    false
}

pub(crate) fn prepare<'a>(
    state: &'a SimulationState,
    actor: &str,
    plan: &'a BoundaryPlan,
    admitted: Option<(&str, &BoundaryWork)>,
    budget: &ByteBudget,
) -> Result<Result<PreparedBoundary<'a>, &'a crate::worlds::InstalledActionMessage>, ExecutionError> {
    match plan {
        BoundaryPlan::Grounded { .. } => Ok(prepare_camp(state, actor, plan, admitted, budget)?.ok_or(&copy().unavailable)),
        BoundaryPlan::Building { .. } => building::prepare::prepare(state, actor, plan, admitted, budget),
    }
}

fn prepare_camp<'a>(
    state: &'a SimulationState,
    actor: &str,
    plan: &'a BoundaryPlan,
    admitted: Option<(&str, &BoundaryWork)>,
    budget: &ByteBudget,
) -> Result<Option<PreparedBoundary<'a>>, ExecutionError> {
    let BoundaryPlan::Grounded { family_id, family_version, family_digest, root_id, expected_revision,
        site, orientation, steps } = plan else { return Err(ExecutionError::Invariant); };
    let Some(person) = state.physical.entities.get(actor) else { return Ok(None); };
    let Some(installed) = state.installed.retained.structures.get(family_id)
        .filter(|value| value.pin.version == *family_version && value.pin.digest == *family_digest)
    else { return Ok(None); };
    let family::FamilyRules::Boundary(rules) = &installed.rules else { return Ok(None); };
    if !state.installed.retained.item_handling_read.can_handle(&person.body_profile().id)
        || person.actor.as_ref().is_none_or(|body| !body.alive || body.incapacitated)
        || !person.actively_participates()
        || person.supported_position().is_none()
    {
        return Ok(None);
    }
    let root = if let Some(id) = root_id {
        let Some(root) = state.physical.entities.get(id).filter(|root| {
            root.supported_position().as_ref() == Some(site) && root.spatial.heading == heading(*orientation)
        }) else { return Ok(None); };
        Some(root)
    } else { None };
    let current = if let Some(root) = root {
        let Some(Assembly::Boundary { family, revision, parts, sections, gates, next_section, active_edit, lowered_ids, retired: None, .. })
            = root.assembly.as_deref()
        else { return Ok(None); };
        if family != &installed.pin || Some(*revision) != *expected_revision
            || match admitted {
                Some((action_id, _)) => active_edit.as_ref().is_none_or(|lock| lock.actor_id != actor || lock.invocation_id != action_id),
                None => active_edit.as_ref().is_some_and(|lock| lock.actor_id != actor),
            }
        {
            return Ok(None);
        }
        Some((parts, sections, gates, *next_section, lowered_ids.len()))
    } else { None };
    let [step] = steps.as_slice() else { return Ok(None); };
    let room = Axes::room(site.point(), heading(*orientation)).ok_or(ExecutionError::Invariant)?;
    let spacing = rules.geometry.section.spacing;
    let admitted_work = admitted.map(|(_, work)| work);
    let max_parts = rules.limits.parts;
    let scratch = plan.heap_bytes().ok_or(ExecutionError::Capacity)?
        .checked_mul(12).and_then(|n| n.checked_add(10_240)).ok_or(ExecutionError::Capacity)?;
    let funding = budget.reserve(scratch)?;
    let mut physical = Vec::<(PartInstall<'a>, Axes, Shape)>::new();
    let mut ignore = Vec::new();
    let mut kept_tool = None;
    let next = |binding: &str, section: &str, index| -> Result<String, ExecutionError> {
        crate::encoding::json_record(&(binding, section, index)).map_err(|_| ExecutionError::Invariant)
    };
    let ready_post = |root: &'a Entity, parts: &'a IndexMap<String, BoundaryPart>, slot: &str, tall: bool| -> Option<(&'a str, Point)> {
        let (id, part) = parts.iter().find(|(_, part)| part.slot == slot)?;
        if !(part.role == BoundaryRole::GatePost || part.role == BoundaryRole::Post && !tall) {
            return None;
        }
        let (entity, local) = root.assembly.as_deref()?.installed_part(&state.physical.entities, &root.id, id)?;
        intact(entity, part.role, rules).then_some((id, local))
    };
    let mut swept = Vec::new();
    let mut edit_contact: Option<(BoundaryRole, Bounds)> = None;
    let mut consuming = Vec::new();
    let mut lowered_source = None;
    let mut work_site = site.clone();

    let topology = match step {
        BoundaryStep::Post { slot, item_id, tool_id } => {
            let Some([x, z]) = grid(slot) else { return Ok(None); };
            if x.unsigned_abs() > rules.limits.sections as u64 || z.unsigned_abs() > rules.limits.sections as u64
                || current.is_some_and(|(parts, _, _, _, lowered)| parts.len() + lowered >= max_parts
                    || parts.values().any(|part| &part.slot == slot))
                || !ready_tool(state, person, tool_id, &rules.post_tools, budget)?
            {
                return Ok(None);
            }
            let Some(lot) = stock(state, actor, item_id).and_then(|entity| entity.item.as_ref()) else { return Ok(None); };
            let role = if &lot.definition_pin == rules.roles.for_role(BoundaryRole::Post) {
                BoundaryRole::Post
            } else if &lot.definition_pin == rules.roles.for_role(BoundaryRole::GatePost) {
                BoundaryRole::GatePost
            } else { return Ok(None); };
            let l = Point { x: x as f64 * spacing, y: 0., z: z as f64 * spacing };
            physical.push((PartInstall { prior_item: item_id, role, slot: slot.clone(), local: l },
                room.at(room.point(l.x, l.z, l.y)), Shape::Post(role == BoundaryRole::GatePost)));
            kept_tool = Some(tool_id.as_str());
            Topology::Post
        }
        BoundaryStep::BoundaryPanel { from_slot, to_slot, item_id, binding_ids } => {
            let Some((parts, sections, _, next_section, lowered)) = current else { return Ok(None); };
            let root = root.ok_or(ExecutionError::Invariant)?;
            let Some(((from, a), (to, b))) = ready_post(root, parts, from_slot, false)
                .zip(ready_post(root, parts, to_slot, false)) else { return Ok(None); };
            if !section_can_extend(sections, from, to)
                || sections.len() >= rules.limits.sections
                || parts.len() + lowered + 1 + binding_ids.len() > max_parts
                || binding_ids.len() != rules.joints.panel_ties.len()
                || next_section >= crate::identity::MAX_SAFE_INTEGER
            { return Ok(None); }
            let Some(frame) = Axes::section(a, b, spacing) else { return Ok(None); };
            let w = Axes::section(room.point(a.x, a.z, a.y), room.point(b.x, b.z, b.y), spacing)
                .ok_or(ExecutionError::Invariant)?;
            let Some(lot) = stock(state, actor, item_id).and_then(|entity| entity.item.as_ref()) else { return Ok(None); };
            let role = if &lot.definition_pin == rules.roles.for_role(BoundaryRole::Panel) {
                BoundaryRole::Panel
            } else if &lot.definition_pin == rules.roles.for_role(BoundaryRole::AccessPanel) {
                BoundaryRole::AccessPanel
            } else { return Ok(None); };
            let section = format!("section-{next_section}");
            physical.push((PartInstall { prior_item: item_id, role, slot: format!("panel:{section}"),
                local: frame.point(spacing / 2., 0., 0.) },
                w.at(w.point(spacing / 2., 0., 0.)), Shape::Panel(role == BoundaryRole::AccessPanel)));
            for (index, (id, tie)) in binding_ids.iter().zip(&rules.joints.panel_ties).enumerate() {
                let l = frame.point(if tie.end == 0 { 0. } else { spacing }, 0., tie.height);
                physical.push((PartInstall { prior_item: id, role: BoundaryRole::Binding,
                    slot: next("panel-end", &section, index)?, local: l },
                    w.at(room.point(l.x, l.z, l.y)), Shape::Tie));
            }
            // The actual supports intentionally meet panel ties. Other parts
            // and support/collision geometry still control the installation.
            ignore.extend([from.to_owned(), to.to_owned()]);
            Topology::Panel { section, from, to, role }
        }
        BoundaryStep::BoundaryGate { from_slot, to_slot, third_slot, parking_section_id, item_id, rail_ids, binding_ids } => {
            let Some((parts, sections, gates, next_section, lowered)) = current else { return Ok(None); };
            let root = root.ok_or(ExecutionError::Invariant)?;
            let Some(((from, a), (to, b))) = ready_post(root, parts, from_slot, true)
                .zip(ready_post(root, parts, to_slot, true)) else { return Ok(None); };
            let Some((third, c)) = ready_post(root, parts, third_slot, true) else { return Ok(None); };
            let Some(Section::AccessPanel(park)) = sections.get(parking_section_id) else { return Ok(None); };
            if !(park.from_post_id == to && park.to_post_id == third || park.from_post_id == third && park.to_post_id == to)
                || gates.values().any(|gate| gate.parking_section_id == *parking_section_id)
                || !root.assembly.as_deref().and_then(|assembly| assembly.installed_part(
                    &state.physical.entities, &root.id, &park.panel_id,
                )).is_some_and(|(panel, _)| intact(panel, BoundaryRole::AccessPanel, rules))
                || !section_can_extend(sections, from, to) || gates.len() >= rules.limits.gates
                || sections.len() >= rules.limits.sections || parts.len() + lowered + 9 > max_parts
                || next_section >= crate::identity::MAX_SAFE_INTEGER
            { return Ok(None); }
            let Some(frame) = Axes::section(a, b, spacing) else { return Ok(None); };
            if c != frame.point(2. * spacing, 0., 0.) { return Ok(None); }
            let Some(w) = Axes::section(room.point(a.x, a.z, a.y), room.point(b.x, b.z, b.y), spacing)
            else { return Ok(None); };
            let layout = rules.geometry.layout(frame, GatePosition::Closed, rules.presentation.binding_size);
            let section = format!("section-{next_section}");
            let part = |prior_item, role, slot, local: Point, shape| (
                PartInstall { prior_item, role, slot, local },
                w.at(room.point(local.x, local.z, local.y)),
                shape,
            );
            physical.push(part(item_id, BoundaryRole::Gate, format!("gate:{section}"), layout.leaf, Shape::Leaf));
            for (index, id) in rail_ids.iter().enumerate() {
                let role = if index == 0 { BoundaryRole::FirstRail } else { BoundaryRole::SecondRail };
                physical.push(part(id, role, next("runner", &section, index)?, layout.rails[index], Shape::Rail(index == 0)));
            }
            for (index, id) in binding_ids.iter().enumerate() {
                let (key, local, shape) = if index < 4 {
                    ("runner-post", layout.ties[index], Shape::Tie)
                } else {
                    ("leaf-hanger", layout.hangers[index - 4], Shape::Hanger)
                };
                physical.push(part(id, BoundaryRole::Binding, next(key, &section, index)?, local, shape));
            }
            swept.extend(rules.geometry.sweep(w, GatePosition::Closed, GatePosition::Open));
            ignore.extend([from.into(), to.into(), third.into()]);
            Topology::Gate { section, from, to, third, parking: parking_section_id }
        }
        BoundaryStep::RepairBoundary { item_id, tool_id, input_ids } => {
            let Some((parts, _, _, _, _)) = current else { return Ok(None); };
            let root = root.ok_or(ExecutionError::Invariant)?;
            let Some(part) = parts.get(item_id) else { return Ok(None); };
            let Some((item, _)) = root.assembly.as_deref().and_then(|assembly| {
                assembly.installed_part(&state.physical.entities, &root.id, item_id)
            }) else { return Ok(None); };
            let Some((key, condition)) = integrity_key(part.role).and_then(|key| rules.integrity.get(key).map(|pin| (key, pin)))
            else { return Ok(None); };
            let Some(definition) = state.installed.attributes.get(&condition.id).filter(|meaning| meaning.pin() == condition)
            else { return Ok(None); };
            let Some((_, maximum)) = crate::status::attribute_range(Some(item), definition.value())
            else { return Ok(None); };
            let Some(value) = item.attributes.as_ref().and_then(|attributes| attributes.get(&condition.id))
                .and_then(|condition| match condition.value { AttributeValue::Number(value) => Some(value), _ => None })
            else { return Ok(None); };
            if value <= 0. || value >= maximum || !rules.repair.roles.iter().any(|role| role == key)
                || input_ids.len() as u64 != rules.repair.quantity || input_ids.contains(tool_id)
                || !ready_tool(state, person, tool_id, &rules.repair.tool_definitions, budget)?
            { return Ok(None); }
            let Some(bounds) = solid_contact(state, root, item_id) else { return Ok(None); };
            edit_contact = Some((part.role, bounds));
            consuming.extend(input_ids.iter().map(|id| (id.as_str(), &rules.repair.input)));
            kept_tool = Some(tool_id.as_str());
            Topology::Repair { item: item_id, condition, value: (value + rules.repair.amount).min(maximum), tool: tool_id }
        }
        BoundaryStep::RemoveBoundaryPanel { item_id, destination_id }
        | BoundaryStep::RemoveBoundaryGate { item_id, destination_id }
        | BoundaryStep::ReclaimPost { item_id, destination_id } => {
            let Some((parts, sections, gates, _, _)) = current else { return Ok(None); };
            let root = root.ok_or(ExecutionError::Invariant)?;
            let Some(part) = parts.get(item_id) else { return Ok(None); };
            if destination_id.as_deref().is_some_and(|destination| destination != actor) { return Ok(None); }
            let Some((removed, section)) = reclaim_items(step.operation(), item_id, parts, sections, gates)
            else { return Ok(None); };
            if removed.iter().any(|id| state.physical.holds.quantity(id) != 0) { return Ok(None); }
            let Some(bounds) = solid_contact(state, root, item_id) else { return Ok(None); };
            edit_contact = Some((part.role, bounds));
            Topology::Reclaim { selected: item_id, items: removed, section, destination: destination_id.as_deref() }
        }
        BoundaryStep::ReclaimLowered { item_id, destination_id } => {
            let Some(root) = root else { return Ok(None); };
            if destination_id.as_deref().is_some_and(|id| id != actor) { return Ok(None); }
            let Some(pile) = lowered_pile(&state.physical, &state.installed, root, item_id)
            else { return Ok(None); };
            let witnessed = if let Some(work) = admitted_work {
                work.lowered_source.as_deref() == Some(pile.id.as_str())
            } else {
                let mut found = false;
                with_inspected_lowered(state, actor, root, budget, |id, _| {
                    found = id == item_id;
                    found
                })?;
                found
            };
            if !witnessed { return Ok(None); }
            work_site = pile.supported_position().ok_or(ExecutionError::Invariant)?;
            lowered_source = Some(pile.id.as_str());
            Topology::Lowered { item: item_id, pile: &pile.id, destination: destination_id.as_deref() }
        }

    };
    let mut required = IndexMap::<&str, (&DefinitionPin, Option<BoundaryRole>, u64)>::new();
    for (part, _, _) in &physical {
        let definition = rules.roles.for_role(part.role);
        let item = required.entry(part.prior_item).or_insert((definition, Some(part.role), 0));
        if item.0 != definition { return Ok(None); }
        item.2 += 1;
    }
    for (id, definition) in consuming {
        let item = required.entry(id).or_insert((definition, None, 0));
        if item.0 != definition { return Ok(None); }
        item.2 += 1;
    }
    let mut materials = Vec::with_capacity(required.len() + usize::from(kept_tool.is_some()));
    for (id, (definition, role, quantity)) in required {
        let Some(item) = stock(state, actor, id) else { return Ok(None); };
        let lot = item.item.as_ref().ok_or(ExecutionError::Invariant)?;
        let foreign_holds = state.physical.holds.quantity_after_replacement(id, person, budget)?;
        let free = lot.quantity.saturating_sub(foreign_holds);
        if &lot.definition_pin != definition || free < quantity
            || if let Some(role) = role {
                !intact(item, role, rules) || lot.material_origin_ids.as_ref().is_none_or(|origin| origin.is_empty())
            } else {
                !crate::execution::can_debit_lot_after_hold(
                    state, item, quantity, foreign_holds,
                )
            }
        {
            return Ok(None);
        }
        materials.push(MaterialUse { item_id: id.into(), definition: definition.clone(), quantity,
            claim_revision: crate::property::disclosed_claim(item, actor, true) });
    }
    if let Some(id) = kept_tool {
        let item = state.physical.entities.get(id).ok_or(ExecutionError::Invariant)?;
        let lot = item.item.as_ref().ok_or(ExecutionError::Invariant)?;
        materials.push(MaterialUse { item_id: id.into(), definition: lot.definition_pin.clone(), quantity: 1,
            claim_revision: crate::property::disclosed_claim(item, actor, true) });
    }
    if admitted_work.is_some_and(|work| work.physical_life != person.physical_life().unwrap_or(0)
        || work.materials != materials)
    { return Ok(None); }

    let mut shapes = swept;
    let mut work_points = Vec::new();
    let is_edit = edit_contact.is_some();
    if lowered_source.is_some() {
        let clearance = person.travel_body_profile().radius + rules.work_points.clearance;
        let point = work_site.point();
        for (x, z) in [(-clearance, 0.), (clearance, 0.), (0., -clearance), (0., clearance)] {
            let stance = SurfacePoint { x: point.x + x, z: point.z + z, ..work_site.clone() };
            work_points.push(PlacementStance { stance, point });
        }
    } else {
    let (role, incoming) = if let Some(contact) = edit_contact {
        contact
    } else {
        let anchor = physical.first().ok_or(ExecutionError::Invariant)?;
        (anchor.0.role, boundary_solid(rules, anchor.2, anchor.1, anchor.0.prior_item).bounds)
    };
    let work_height = if is_edit {
        (incoming.min.y + incoming.max.y) / 2. - site.y
    } else {
        match role {
            BoundaryRole::Post | BoundaryRole::GatePost => rules.work_points.post_height,
            _ => rules.work_points.panel_height,
        }
    };
    let centre = Point { x: (incoming.min.x + incoming.max.x) / 2., y: site.y,
        z: (incoming.min.z + incoming.max.z) / 2. };
    let clearance = person.travel_body_profile().radius + rules.work_points.clearance;
    for (edge, axis, sign) in [
        (incoming.min.x, false, -1.), (incoming.max.x, false, 1.),
        (incoming.min.z, true, -1.), (incoming.max.z, true, 1.),
    ] {
        let mut point = Point { y: centre.y + work_height, ..centre };
        let mut stance = centre;
        let touch = edge + if is_edit { sign * state.installed.spatial.epsilon * 2. } else { 0. };
        if axis { point.z = touch; stance.z = edge + sign * clearance; }
        else { point.x = touch; stance.x = edge + sign * clearance; }
        work_points.push(PlacementStance {
            stance: SurfacePoint { x: stance.x, y: stance.y, z: stance.z, surface_id: site.surface_id.clone() },
            point,
        });
    }
    }
    let mut supports = Vec::new();
    let mut visuals = Vec::new();
    for (part, at, shape) in &physical {
        let solid = boundary_solid(rules, *shape, *at, part.prior_item);
        let boxes = solid.boxes.unwrap_or_else(|| vec![solid.bounds.clone()]);
        for (index, bounds) in boxes.iter().enumerate() {
            visuals.push((format!("{}-{index}", part.slot), part.role, bounds.clone()));
        }
        if part.role == BoundaryRole::Binding { continue; }
        if matches!(part.role, BoundaryRole::Post | BoundaryRole::GatePost) {
            // The support probe checks the actual footing in addition to
            // the unobstructed volume.
            let centre = Point { x: (solid.bounds.min.x + solid.bounds.max.x) / 2., y: site.y,
                z: (solid.bounds.min.z + solid.bounds.max.z) / 2. };
            let radius = (solid.bounds.max.x - solid.bounds.min.x).hypot(solid.bounds.max.z - solid.bounds.min.z) / 2.;
            let body = crate::state::BodyProfile { id: family_id.clone(), radius,
                height: solid.bounds.max.y - solid.bounds.min.y, eye_height: 0., ear_height: 0.,
                interaction_height: 0., max_slope: 0. };
            supports.push(StandingQuery { point: SurfacePoint {
                x: centre.x, y: centre.y, z: centre.z, surface_id: site.surface_id.clone(),
            }, body });
        }
        shapes.extend(boxes);
    }
    let mut actual_parts = Vec::with_capacity(physical.len());
    actual_parts.extend(physical.into_iter().map(|(part, _, _)| part));
    let seconds = rules.seconds.get(step.operation()).copied().filter(|n| n.is_finite() && *n >= 0.)
        .ok_or(ExecutionError::Invariant)?;
    let label = rules.labels.get(step.operation()).ok_or(ExecutionError::Invariant)?;
    let solid = SolidSpace { pieces: shapes, moving: ignore, support: work_site.surface_id };
    let edit = PreparedEdit::Camp(CampEdit { rules, parts: actual_parts, topology, visuals });
    Ok(Some(PreparedBoundary { family: &installed.pin, edit, work_points, supports,
        fitted_pieces: solid.pieces.len(), solid, materials, lacking: None, lowered_source, seconds, label, _funding: funding }))
}

pub(super) fn integrity_key(role: BoundaryRole) -> Option<&'static str> {
    match role {
        BoundaryRole::Post | BoundaryRole::GatePost => Some("post"),
        BoundaryRole::Panel | BoundaryRole::AccessPanel => Some("panel"),
        BoundaryRole::Gate => Some("gate"),
        BoundaryRole::FirstRail | BoundaryRole::SecondRail => Some("rail"),
        BoundaryRole::Binding => None,
    }
}

fn solid_contact(state: &SimulationState, root: &Entity, part: &str) -> Option<Bounds> {
    let shape = state.physical.structures.as_ref()?.root(&root.id).iter().find(|shape| shape.id == part)?;
    // Work against a real face. A hole in the access panel is not a work point.
    Some(shape.boxes.as_ref().and_then(|boxes| boxes.first()).unwrap_or(&shape.bounds).clone())
}

pub(super) fn reclaim_items<'a>(
    operation: &str, id: &'a str, parts: &'a IndexMap<String, BoundaryPart>,
    sections: &'a IndexMap<String, Section>, gates: &'a IndexMap<String, Gate>,
) -> Option<(Vec<&'a str>, Option<&'a str>)> {
    match operation {
        "reclaim-post" => {
            let part = parts.get(id)?;
            if matches!(part.role, BoundaryRole::Post | BoundaryRole::GatePost)
                && sections.values().all(|section| {
                    let (_, from, to) = section.identity();
                    from != id && to != id
                }) && gates.values().all(|gate| !gate.post_ids.iter().any(|post| post == id))
            { Some((vec![id], None)) } else { None }
        }
        "remove-boundary-panel" => {
            let panel = sections.values().find_map(|section| match section {
                Section::Panel(panel) | Section::AccessPanel(panel) if panel.panel_id == id => Some(panel),
                _ => None,
            })?;
            if gates.values().any(|gate| gate.parking_section_id == panel.id) { return None; }
            Some((std::iter::once(id).chain(panel.binding_ids.iter().map(String::as_str)).collect(), Some(&panel.id)))
        }
        "remove-boundary-gate" => {
            let gate = gates.get(id)?;
            Some((std::iter::once(id).chain(gate.rail_ids.iter().chain(&gate.binding_ids).map(String::as_str))
                .collect(), Some(&gate.section_id)))
        }
        _ => None,
    }
}
