//! Scope an NPC's selected phase to the boundary it actually sees.
use super::*;
use crate::assembly::{
    Assembly, BoundaryRole,
    construction::{BoundaryPlan, BoundaryStep, visit_build_locations},
    family::FamilyRules,
};
use crate::execution::ExecutionError;
use crate::host::ByteBudget;
use crate::reception::{CurrentBodyReadScope, SensoryFacet};
use crate::state::Entity;
use crate::text::JsText;
use crate::worlds::{InstalledEvidenceMeaning, base_observed::ObservedAssembly};
use indexmap::IndexMap;

#[derive(Clone, Copy)]
pub(crate) enum Request {
    Post,
    Panel,
}

impl Request {
    pub(crate) fn from_form(form: &InstalledRequest) -> Option<Self> {
        match form.id.as_str() {
            "base:extend-boundary-post" => Some(Self::Post),
            "base:attach-boundary-panel" => Some(Self::Panel),
            _ => None,
        }
    }

    pub(crate) fn field(self) -> &'static str {
        match self {
            Self::Post => "slot",
            Self::Panel => "span",
        }
    }
}

pub(super) fn role(
    request: Request,
    state: &SimulationState, actor: &str, field: &str, entity: &Entity, carried: bool,
) -> bool {
    if field == "targetId" {
        return matches!(entity.assembly.as_deref(), Some(Assembly::Boundary { retired: None, .. }));
    }
    if let (Request::Post, "toolId") = (request, field) {
        return carried && entity.item.as_ref().is_some_and(|lot| {
            state.installed.retained.structures.values().any(|family| match &family.rules {
                FamilyRules::Boundary(rules) => rules.post_tools.contains(&lot.definition_pin),
                _ => false,
            })
        });
    }
    let roles: &[_] = match (request, field) {
        (Request::Post, "itemId") => &[BoundaryRole::Post, BoundaryRole::GatePost],
        (Request::Panel, "itemId") => &[BoundaryRole::Panel, BoundaryRole::AccessPanel],
        (Request::Panel, "firstBindingId" | "secondBindingId") => &[BoundaryRole::Binding],
        _ => return false,
    };
    carried && entity.container.is_none()
        && matches!(entity.placement.as_ref(), Some(crate::state::Placement::Contained { parent_entity_id, .. }) if parent_entity_id == actor)
        && entity.item.as_ref().is_some_and(|lot| lot.assembly_claim.is_none()
            && state.installed.retained.structures.values().any(|family| match &family.rules {
                FamilyRules::Boundary(rules) => roles.iter().any(|role| rules.roles.for_role(*role) == &lot.definition_pin),
                _ => false,
            }))
}

pub(crate) fn choices(
    request: Request,
    state: &SimulationState, actor: &str, target: &str, budget: &ByteBudget,
    mut emit: impl FnMut(&str, &JsText, Option<(&str, &str)>) -> Result<(), ExecutionError>,
) -> Result<(), ExecutionError> {
    let Some(root) = state.physical.entities.get(target) else { return Ok(()); };
    let Some(Assembly::Boundary { family, revision, parts, retired: None, .. })
        = root.assembly.as_deref()
    else { return Ok(()); };
    let Some(FamilyRules::Boundary(rules)) = state.installed.retained.structures.get(&family.id)
        .filter(|entry| &entry.pin == family).map(|entry| &entry.rules)
    else { return Ok(()); };
    let Some(scope) = CurrentBodyReadScope::prepare(
        &state.reception, &state.physical.entities, &state.installed, &state.experience,
        &InstalledEvidenceMeaning, actor,
    )? else { return Ok(()); };
    let Some(observation) = scope.capture(target, "body", budget)? else { return Ok(()); };
    let SensoryFacet::Body { body } = &observation.facet().value else { return Ok(()); };
    let Some(ObservedAssembly::GroundedBoundary { parts: visible, revision: observed, .. }) = &body.assembly
    else { return Ok(()); };
    if observed != revision || !parts.keys().all(|id| visible.iter().any(|part| &part.id == id)) {
        return Ok(());
    }
    visit_build_locations(state, actor, root, rules, budget, matches!(request, Request::Panel), |from, to| {
        let _work = budget.reserve(160 + (target.len() + from.len() + to.map_or(0, str::len)) * 8)?;
        let (value, label) = if let Some(to) = to {
            (crate::encoding::json_record(&(target, *revision, from, to)), format!("{from} → {to}"))
        } else {
            (crate::encoding::json_record(&(target, *revision, from)), from.to_owned())
        };
        emit(&value.map_err(|_| ExecutionError::Invariant)?, &label.into(), Some(("targetId", target)))
    })
}

pub(super) fn command(
    request: Request,
    state: &SimulationState, actor: &str, id: &str, args: &IndexMap<String, SqlCell>,
    budget: &ByteBudget,
) -> Option<NativeCommand> {
    let selected = |name: &str| args.get(name)?.as_str();
    let target = selected("targetId")?;
    let value = selected(request.field())?;
    let mut available = false;
    choices(request, state, actor, target, budget, |offered, _, _| {
        available |= offered == value;
        Ok(())
    }).ok()?;
    if !available { return None; }
    let item_id = selected("itemId")?.to_owned();
    let (revision, step) = match request {
        Request::Post => {
            let (_, revision, slot): (String, u64, String) = serde_json::from_str(value).ok()?;
            (revision, BoundaryStep::Post { slot, item_id, tool_id: selected("toolId")?.into() })
        }
        Request::Panel => {
            let (_, revision, from_slot, to_slot): (String, u64, String, String) = serde_json::from_str(value).ok()?;
            (revision, BoundaryStep::BoundaryPanel { from_slot, to_slot, item_id,
                binding_ids: vec![selected("firstBindingId")?.into(), selected("secondBindingId")?.into()],
            })
        }
    };
    let root = state.physical.entities.get(target)?;
    let pin = root.assembly.as_deref()?.family();
    let orientation = (root.spatial.heading / std::f64::consts::FRAC_PI_2).round().rem_euclid(4.) as u8;
    let construction = BoundaryPlan::Grounded {
        family_id: pin.id.clone(), family_version: pin.version, family_digest: pin.digest.clone(),
        root_id: Some(target.into()), expected_revision: Some(revision), site: root.supported_position()?,
        orientation, steps: vec![step],
    };
    let input = json!({"type":"construction","actorId":actor,"id":id,"constructionPlan":construction});
    serde_json::from_str(&crate::encoding::json_value(&input).ok()?).ok()
}
