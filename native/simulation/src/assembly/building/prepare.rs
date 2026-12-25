//! Resolve one step of building work from the saved plan, the actor's own
//! materials and the world as it is now. Preview, elapsed work and the final
//! fitting all call this, so none of them can disagree about what a step does.
//!
//! A new building is checked as a whole before its first part, so nobody
//! discovers halfway through that the back wall runs into a rock.
use super::*;
use crate::assembly::construction::{BoundaryPlan, BoundaryWork, copy, prepare as shared};
use crate::assembly::construction::prepare::{MaterialUse, PreparedBoundary, PreparedEdit};
use crate::execution::ExecutionError;
use crate::geometry::{PlacementStance, SolidSpace, StandingQuery, rain::Cover};
use crate::host::ByteBudget;
use crate::simulation::SimulationState;
use crate::state::{Bounds, Entity, SurfacePoint};
use crate::text::JsText;
use crate::worlds::InstalledActionMessage;

pub(crate) const REFUSALS: [&str; 8] = [
    "changed", "busy", "finished", "needs-support", "too-far", "in-the-way", "not-level", "out-of-reach",
];

pub(crate) struct Fit {
    pub source: String,
    pub role: BuildingRole,
    pub slot: String,
    pub at: Point,
}

pub(crate) struct Fitting<'a> {
    pub rules: &'a BuildingRules,
    pub plan: &'a DrawnPlan,
    pub step: String,
    pub parts: Vec<Fit>,
}

type Refused<'a, T> = Result<T, &'a InstalledActionMessage>;

struct Current<'a> {
    family: &'a DefinitionPin,
    rules: &'a BuildingRules,
    plan: &'a DrawnPlan,
    parts: Option<&'a IndexMap<String, BuildingPart>>,
    site: &'a SurfacePoint,
    person: &'a Entity,
}

fn message<'a>(rules: &'a BuildingRules, code: &str) -> &'a InstalledActionMessage {
    // Installation proved that every code has a message.
    rules.message(code).unwrap_or(&copy().unavailable)
}

/// Why the real place refused this work. A camp fence has one shared message.
pub(crate) fn place_refusal<'a>(state: &'a SimulationState, plan: &BoundaryPlan, code: &str) -> &'a InstalledActionMessage {
    match state.installed.retained.structures.get(plan.family().0).map(|family| &family.rules) {
        Some(family::FamilyRules::Building(rules)) => message(rules, code),
        _ => &copy().obstructed,
    }
}

fn current<'a>(
    state: &'a SimulationState, actor: &str, request: &'a BoundaryPlan, action: Option<&str>,
) -> Refused<'a, Current<'a>> {
    let refused = &copy().unavailable;
    let BoundaryPlan::Building { family_id, family_version, family_digest, root_id, expected_revision, site, plan, .. } = request
    else { return Err(refused); };
    let person = state.physical.entities.get(actor).ok_or(refused)?;
    let installed = state.installed.retained.structures.get(family_id)
        .filter(|value| value.pin.version == *family_version && value.pin.digest == *family_digest).ok_or(refused)?;
    let family::FamilyRules::Building(rules) = &installed.rules else { return Err(refused); };
    if !state.installed.retained.item_handling_read.can_handle(&person.body_profile().id)
        || person.actor.as_ref().is_none_or(|body| !body.alive || body.incapacitated)
        || !person.actively_participates() || person.supported_position().is_none()
    {
        return Err(refused);
    }
    let changed = message(rules, "changed");
    let (plan, parts) = match root_id {
        None => (plan.as_ref().ok_or(refused)?, None),
        Some(id) => {
            let root = state.physical.entities.get(id)
                .filter(|root| root.supported_position().as_ref() == Some(site)).ok_or(changed)?;
            let Some(Assembly::Building { family, revision, plan, parts, active_edit, retired: None, .. }) = root.assembly.as_deref()
            else { return Err(changed); };
            if family != &installed.pin || Some(*revision) != *expected_revision {
                return Err(changed);
            }
            if match action {
                Some(action) => active_edit.as_ref().is_none_or(|edit| edit.actor_id != actor || edit.invocation_id != action),
                None => active_edit.as_ref().is_some_and(|edit| edit.actor_id != actor),
            } {
                return Err(message(rules, "busy"));
            }
            (plan, Some(parts))
        }
    };
    Ok(Current { family: &installed.pin, rules, plan, parts, site, person })
}

/// Take whole units from the actor's own carried stock, in inventory order.
/// Work already admitted keeps exactly the items it chose at the start.
fn choose<'a>(
    state: &'a SimulationState, now: &Current<'a>, needed: &[(&String, &Slot)],
    admitted: Option<&BoundaryWork>, budget: &ByteBudget,
) -> Result<Refused<'a, (Vec<MaterialUse>, Vec<Fit>)>, ExecutionError> {
    let person = now.person;
    let entities = &state.physical.entities;
    let mut lots = Vec::<(&Entity, u64)>::new();
    let mut admit = |entity: &'a Entity, most: u64| -> Result<(), ExecutionError> {
        if let Some(lot) = entity.item.as_ref().filter(|lot| now.rules.uses(&lot.definition_pin)) {
            let held = state.physical.holds.quantity_after_replacement(&entity.id, person, budget)?;
            lots.push((entity, lot.quantity.saturating_sub(held).min(most)));
        }
        Ok(())
    };
    match admitted {
        Some(work) => for input in &work.materials {
            if let Some(entity) = shared::stock(state, &person.id, &input.item_id) {
                admit(entity, input.quantity)?;
            }
        },
        None => for entity in state.inventory.children(entities, &person.id, false) {
            if shared::stock(state, &person.id, &entity.id).is_some() {
                admit(entity, u64::MAX)?;
            }
        },
    }
    let mut uses = Vec::<MaterialUse>::new();
    let mut fits = Vec::with_capacity(needed.len());
    for (id, slot) in needed {
        let pin = &now.rules.roles[&slot.role];
        let Some((entity, free)) = lots.iter_mut().find(|(entity, free)| {
            *free > 0 && entity.item.as_ref().is_some_and(|lot| lot.definition_pin == *pin)
        }) else {
            return Ok(Err(&now.rules.missing[&slot.role]));
        };
        *free -= 1;
        match uses.iter_mut().find(|used| used.item_id == entity.id) {
            Some(used) => used.quantity += 1,
            None => uses.push(MaterialUse {
                item_id: entity.id.clone(), definition: pin.clone(), quantity: 1,
                claim_revision: crate::property::disclosed_claim(entity, &person.id, true),
            }),
        }
        fits.push(Fit { source: entity.id.clone(), role: slot.role, slot: (*id).clone(), at: slot.frame.at });
    }
    Ok(Ok((uses, fits)))
}

fn footing(post: &PartFrame, site: &SurfacePoint, family: &DefinitionPin) -> StandingQuery {
    StandingQuery {
        point: SurfacePoint { x: post.at.x, y: post.at.y, z: post.at.z, surface_id: site.surface_id.clone() },
        body: crate::state::BodyProfile {
            id: family.id.clone(), radius: post.length.hypot(post.depth) / 2., height: post.height,
            eye_height: 0., ear_height: 0., interaction_height: 0., max_slope: 0.,
        },
    }
}

/// Stand on either side of the wall line and work on its near face.
fn work_points(contact: &Contact, site: &SurfacePoint, radius: f64, rules: &BuildingRules, epsilon: f64) -> [PlacementStance; 2] {
    [-1., 1.].map(|side| {
        let out = |distance: f64| {
            let across = side * (contact.half_depth + distance);
            let [x, z] = contact.at;
            let (x, z) = match contact.along { Along::X => (x, z + across), Along::Z => (x + across, z) };
            (site.x + x, site.z + z)
        };
        let (px, pz) = out(epsilon * 2.);
        let (sx, sz) = out(radius + rules.work.clearance);
        PlacementStance {
            stance: SurfacePoint { x: sx, y: site.y, z: sz, surface_id: site.surface_id.clone() },
            point: Point { x: px, y: site.y + rules.work.height, z: pz },
        }
    })
}

pub(crate) fn prepare<'a>(
    state: &'a SimulationState, actor: &str, request: &'a BoundaryPlan,
    admitted: Option<(&str, &BoundaryWork)>, budget: &ByteBudget,
) -> Result<Refused<'a, PreparedBoundary<'a>>, ExecutionError> {
    let now = match current(state, actor, request, admitted.map(|(id, _)| id)) {
        Ok(now) => now,
        Err(refused) => return Ok(Err(refused)),
    };
    let rules = now.rules;
    let BoundaryPlan::Building { step: wanted, .. } = request else { return Err(ExecutionError::Invariant); };
    let funding = budget.reserve(rules.limits.parts.checked_mul(1024).ok_or(ExecutionError::Capacity)?)?;
    let plan = match layout(now.plan, rules) {
        Ok(plan) => plan,
        Err(problem) => return Ok(Err(message(rules, problem.code))),
    };
    let standing = now.parts.map(fitted).unwrap_or_default();
    let person = now.person.world_position().ok_or(ExecutionError::InvalidPosition)?;
    let site = now.site;
    let origin = site.point();
    if now.parts.is_none() && crate::spatial::distance(person, origin) > rules.work.view {
        return Ok(Err(message(rules, "too-far")));
    }
    let chosen = match wanted {
        Some(id) => plan.step(id).filter(|step| plan.readiness(step, &standing) == Readiness::Ready),
        None => plan.next_step(&standing, [person.x - site.x, person.z - site.z]),
    };
    let Some(step) = chosen else {
        let done = plan.steps.iter().all(|step| plan.readiness(step, &standing) == Readiness::Done);
        return Ok(Err(message(rules, if done { "finished" } else { "needs-support" })));
    };
    let needed = step.slots.iter().filter_map(|index| plan.slots.get_index(*index))
        .filter(|(id, _)| !standing.contains(id.as_str())).collect::<Vec<_>>();
    let work = admitted.map(|(_, work)| work);
    let (materials, parts, lacking) = match choose(state, &now, &needed, work, budget)? {
        Ok((materials, parts)) => (materials, parts, None),
        Err(refused) if work.is_none() => (Vec::new(), Vec::new(), Some(refused)),
        Err(refused) => return Ok(Err(refused)),
    };
    if work.is_some_and(|work| work.physical_life != now.person.physical_life().unwrap_or(0) || work.materials != materials) {
        return Ok(Err(message(rules, "changed")));
    }

    let checked = || needed.iter().map(|(_, slot)| *slot).chain(
        plan.slots.iter().filter(|(id, _)| now.parts.is_none() && !needed.iter().any(|(other, _)| other == id))
            .map(|(_, slot)| slot),
    );
    let mut pieces = Vec::<Bounds>::new();
    let mut supports = Vec::new();
    let mut fitted_pieces = 0;
    for (index, slot) in checked().enumerate() {
        let frame = slot.frame.moved(origin);
        pieces.extend(super::pieces(slot.role, &frame));
        if index < needed.len() {
            fitted_pieces = pieces.len();
        }
        if slot.role == BuildingRole::Post {
            supports.push(footing(&frame, site, now.family));
        }
        // Rain cover cannot describe two roofs that slope different ways over
        // the same ground, and refuses to load a world holding such a pair.
        if slot.role == BuildingRole::RoofSection {
            let (bounds, panel) = roof_panel(&frame);
            let cover = Cover::prepare(String::new(), &bounds, &panel, rules.sizes.roof.transmission).ok_or(ExecutionError::Invariant)?;
            if state.physical.structures.as_ref().is_some_and(|scene| scene.covers().any(|other| !cover.compatible(other))) {
                return Ok(Err(message(rules, "roofs-overlap")));
            }
        }
    }
    let radius = now.person.travel_body_profile().radius;
    let work_points = step.contacts.iter()
        .flat_map(|contact| work_points(contact, site, radius, rules, state.installed.spatial.epsilon)).collect();
    // A building's own parts meet and overlap at every joint.
    let moving = now.parts.into_iter().flat_map(IndexMap::keys).cloned().collect();
    Ok(Ok(PreparedBoundary {
        family: now.family, work_points, supports,
        solid: SolidSpace { pieces, moving, support: site.surface_id.clone() },
        fitted_pieces, materials, lacking, lowered_source: None,
        seconds: rules.seconds[&step.kind], label: rules.labels[&step.kind].as_str(),
        edit: PreparedEdit::Building(Fitting { rules, plan: now.plan, step: step.id.clone(), parts }),
        _funding: funding,
    }))
}

/// What the author sees while drawing or continuing: every part not fitted
/// yet, the materials they need and what the actor carries.
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct BuildingView<'a> {
    pub parts: Vec<PlannedPart>,
    pub materials: Vec<PlannedMaterial<'a>>,
    pub steps: usize,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub next: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub problem: Option<PlannedProblem<'a>>,
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PlannedPart {
    pub slot: String,
    pub step: String,
    pub role: BuildingRole,
    state: Readiness,
    #[serde(flatten)]
    pub frame: PartFrame,
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PlannedMaterial<'a> {
    pub name: &'a JsText,
    pub needed: u64,
    pub carried: u64,
}
#[derive(Serialize)]
pub struct PlannedProblem<'a> {
    #[serde(flatten)]
    problem: PlanProblem,
    pub message: &'a str,
}

pub(crate) fn view<'a>(
    state: &'a SimulationState, actor: &str, request: &'a BoundaryPlan, budget: &ByteBudget,
) -> Result<Option<BuildingView<'a>>, ExecutionError> {
    let Ok(now) = current(state, actor, request, None) else { return Ok(None); };
    let rules = now.rules;
    let (plan, problem) = match layout(now.plan, rules) {
        Ok(plan) => (plan, None),
        Err(problem) => {
            // A roof that cannot be built still leaves walls worth showing.
            let bare = DrawnPlan { roofs: Vec::new(), ..now.plan.clone() };
            (layout(&bare, rules).unwrap_or_default(), Some(PlannedProblem { problem, message: &message(rules, problem.code).message }))
        }
    };
    let standing = now.parts.map(fitted).unwrap_or_default();
    let from = now.person.world_position().ok_or(ExecutionError::InvalidPosition)?;
    let origin = now.site.point();
    let mut view = BuildingView {
        parts: Vec::new(), materials: Vec::new(), steps: 0, problem,
        next: plan.next_step(&standing, [from.x - origin.x, from.z - origin.z]).map(|step| step.id.clone()),
    };
    let mut shown = standing.clone();
    let mut wanted = IndexMap::<&str, u64>::new();
    for step in &plan.steps {
        let state = plan.readiness(step, &standing);
        view.steps += usize::from(state != Readiness::Done);
        for (id, slot) in step.slots.iter().filter_map(|index| plan.slots.get_index(*index)) {
            if !shown.insert(id) { continue; }
            *wanted.entry(rules.roles[&slot.role].id.as_str()).or_default() += 1;
            view.parts.push(PlannedPart {
                slot: id.clone(), step: step.id.clone(), role: slot.role, state, frame: slot.frame.moved(origin),
            });
        }
    }
    for (definition, needed) in wanted {
        let mut carried = 0;
        for entity in state.inventory.children(&state.physical.entities, actor, false) {
            if let Some(lot) = entity.item.as_ref().filter(|lot| lot.definition_pin.id == definition) {
                carried += lot.quantity.saturating_sub(
                    state.physical.holds.quantity_after_replacement(&entity.id, now.person, budget)?);
            }
        }
        let name = &state.installed.retained.items.get(definition).ok_or(ExecutionError::Invariant)?.named.name;
        view.materials.push(PlannedMaterial { name, needed, carried });
    }
    Ok(Some(view))
}
