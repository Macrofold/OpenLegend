//! Structural impact reads one installed part and its selected world's law.
use super::{Assembly, BoundaryRole, family::{BoundaryDamage, BoundaryImpactTool, BoundaryRules, FamilyRules}};
use crate::{
    construction_gather::{ConstructionSite, MaterialGrantFence},
    execution::ExecutionError,
    geometry::{PlacementStance, SolidSpace, SpatialBlocker, WalkableSurface},
    host::{ByteBudget, ByteReservation, retained_size::{heap_record, map_storage}},
    simulation::{InstalledWorld, PhysicalState, SimulationState},
    state::{Action, Bounds, Entity, Point, SurfacePoint},
    values::{AttributeValue, DefinitionPin, deserialize_safe_integer, is_safe_record_id},
};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use std::mem::size_of;

#[derive(Clone, Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ImpactIntent {
    pub assembly_id: String,
    pub item_id: String,
    pub tool_id: String,
    pub family_id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub family_version: u64,
    pub family_digest: String,
}
heap_record!(ImpactIntent { assembly_id, item_id, tool_id, family_id, family_digest });

impl ImpactIntent {
    pub(crate) fn valid(&self) -> bool {
        [&self.assembly_id, &self.item_id, &self.tool_id, &self.family_id, &self.family_digest]
            .into_iter().all(|id| is_safe_record_id(id))
            && self.family_version > 0
            && self.family_version <= crate::identity::MAX_SAFE_INTEGER
            && self.assembly_id != self.item_id
            && self.tool_id != self.item_id
    }

    fn selects(&self, pin: &DefinitionPin) -> bool {
        pin.id == self.family_id && pin.version == self.family_version && pin.digest == self.family_digest
    }
}

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ImpactWork {
    pub intent: ImpactIntent,
    pub tool: DefinitionPin,
    pub target: DefinitionPin,
    #[serde(default, deserialize_with = "crate::values::deserialize_present_option", skip_serializing_if = "Option::is_none")]
    pub point: Option<Point>,
    /// Only faces the actor actually saw on admission may be selected again.
    pub observed: Vec<Point>,
    pub grant: MaterialGrantFence,
}
heap_record!(ImpactWork { intent, tool, target, observed, grant });

pub(crate) struct Target<'a> {
    pub root: &'a Entity,
    pub rules: &'a BoundaryRules,
    pub law: &'a BoundaryDamage,
    pub component: &'a Assembly,
    pub item: &'a Entity,
    pub role: BoundaryRole,
    pub value: f64,
    pub solid: &'a SpatialBlocker,
    pub surface: &'a WalkableSurface,
    pub integrity: &'a crate::status::AttributeDefinition,
}

impl<'a> Target<'a> {
    pub(crate) fn read(state: &'a SimulationState, root: &str, item: &str) -> Option<Self> {
        Self::read_in(&state.physical, &state.installed, root, item)
    }

    fn read_in(
        physical: &'a PhysicalState, installed: &'a InstalledWorld, root: &str, item: &str,
    ) -> Option<Self> {
        let root = physical.entities.get(root)?;
        let component = root.assembly.as_deref()?;
        let Assembly::Boundary { family, parts, retired: None, .. } = component else { return None };
        let (_, surface_id) = root.world_support()?;
        let surface = installed.geometry.spatial.surfaces.iter().find(|surface| surface.id == surface_id)?;
        let role = parts.get(item)?.role;
        let (item, _) = component.installed_part(&physical.entities, &root.id, item)?;
        let entry = installed.retained.structures.get(&family.id).filter(|entry| entry.pin == *family)?;
        let FamilyRules::Boundary(rules) = &entry.rules else { return None };
        let law = rules.damage.as_ref()?;
        let pin = rules.integrity_for(role)?;
        let definition = installed.attributes.get(&pin.id).filter(|entry| entry.pin() == pin)?;
        let value = item.attributes.as_ref()?.get(&pin.id)?;
        let AttributeValue::Number(value) = value.value else { return None };
        let solid = physical.structures.as_ref()?.root(&root.id).iter().find(|shape| shape.id == item.id)?;
        (value.is_finite() && value > 0.0).then_some(Self {
            root, rules, law, component, item, role, value, solid, surface, integrity: definition.value(),
        })
    }

    pub(crate) fn observed(&self, state: &SimulationState, actor: &str) -> Result<bool, ExecutionError> {
        let Assembly::Boundary { revision, .. } = self.component else { return Ok(false); };
        use crate::worlds::base_observed::ObservedAssembly;
        Ok(matches!(crate::assembly::observed_boundary(state, actor, &self.root.id, *revision)?,
            Some(ObservedAssembly::GroundedBoundary { shapes, .. })
                if shapes.iter().any(|shape| shape.id == self.item.id)))
    }

    pub(crate) fn footprint(&self) -> ConstructionSite {
        let bounds = &self.solid.bounds;
        ConstructionSite {
            surface_id: self.surface.id.clone(),
            min_x: bounds.min.x, max_x: bounds.max.x, min_z: bounds.min.z, max_z: bounds.max.z,
        }
    }

    pub(crate) fn condition(&self) -> Option<&'a str> {
        let presentation = self.rules.presentation.condition.as_ref()?;
        let (_, maximum) = crate::status::attribute_range(Some(self.item), self.integrity)?;
        Some(if self.value >= maximum {
            &presentation.intact
        } else if self.value <= maximum * presentation.nearly_broken_fraction {
            &presentation.nearly_broken
        } else {
            &presentation.damaged
        })
    }

    pub(crate) fn profile(&self, pin: &DefinitionPin) -> Option<&'a BoundaryImpactTool> {
        self.law.tools.iter().find(|profile| profile.definition == *pin)
    }

    pub(crate) fn work_points(
        &self, actor: &Entity, epsilon: f64,
    ) -> impl Iterator<Item = PlacementStance> + '_ {
        self.work_points_for_radius(actor.travel_body_profile().radius, epsilon)
    }

    fn work_points_for_radius(&self, radius: f64, epsilon: f64) -> impl Iterator<Item = PlacementStance> + '_ {
        let clearance = radius + self.rules.work_points.clearance;
        self.solid.boxes.as_deref().unwrap_or(std::slice::from_ref(&self.solid.bounds)).iter()
            .flat_map(move |bounds| {
                let centre = Point {
                    x: (bounds.min.x + bounds.max.x) / 2.0,
                    y: (bounds.min.y + bounds.max.y) / 2.0,
                    z: (bounds.min.z + bounds.max.z) / 2.0,
                };
                [
                    (Point { x: bounds.min.x - 2.0 * epsilon, ..centre }, bounds.min.x - clearance, centre.z),
                    (Point { x: bounds.max.x + 2.0 * epsilon, ..centre }, bounds.max.x + clearance, centre.z),
                    (Point { z: bounds.min.z - 2.0 * epsilon, ..centre }, centre.x, bounds.min.z - clearance),
                    (Point { z: bounds.max.z + 2.0 * epsilon, ..centre }, centre.x, bounds.max.z + clearance),
                ].into_iter().map(move |(point, x, z)| PlacementStance {
                    point, stance: self.support_point(x, z),
                })
            })
    }

    fn support_point(&self, x: f64, z: f64) -> SurfacePoint {
        SurfacePoint {
            x, z,
            y: self.surface.y + (x - self.surface.min_x) * self.surface.slope_x
                + (z - self.surface.min_z) * self.surface.slope_z,
            surface_id: self.surface.id.clone(),
        }
    }

    /// Only the failed part and its real dependent components need rehome
    /// capacity. Existing geometry bounds choose a site on the same support.
    pub(crate) fn salvage_site(&self) -> Option<SurfacePoint> {
        let footprint = &self.rules.salvage.footprint;
        let (half_x, half_z) = (footprint.width / 2.0, footprint.length / 2.0);
        let (min_x, max_x) = (self.surface.min_x + half_x, self.surface.max_x - half_x);
        let (min_z, max_z) = (self.surface.min_z + half_z, self.surface.max_z - half_z);
        if min_x > max_x || min_z > max_z {
            return None;
        }
        let bounds = &self.solid.bounds;
        let x = ((bounds.min.x + bounds.max.x) / 2.0).clamp(min_x, max_x);
        let z = ((bounds.min.z + bounds.max.z) / 2.0).clamp(min_z, max_z);
        Some(self.support_point(x, z))
    }
}

pub(crate) struct Ready<'a> {
    pub target: Target<'a>,
    pub actor: &'a Entity,
    pub profile: &'a BoundaryImpactTool,
}

pub(crate) fn ready<'a>(
    state: &'a SimulationState, actor: &str, intent: &ImpactIntent, ongoing: Option<(&str, &ImpactWork)>,
    budget: &ByteBudget,
) -> Result<Option<Ready<'a>>, ExecutionError> {
    let Some(target) = Target::read(state, &intent.assembly_id, &intent.item_id) else { return Ok(None); };
    if !intent.selects(target.component.family()) {
        return Ok(None);
    }
    let Some(actor) = state.physical.entities.get(actor).filter(|entity| entity.actively_participates())
    else { return Ok(None); };
    if !state.installed.retained.item_handling_read.can_handle(&actor.spatial.body.id)
        || state.installed.capabilities.capability_blocked(Some(actor), "actions")?
        || matches!(target.component, Assembly::Boundary { active_edit: Some(edit), .. } if
            edit.actor_id != actor.id || ongoing.is_some_and(|(action, _)| edit.invocation_id != action))
        || ongoing.is_some() && matches!(target.component, Assembly::Boundary { active_edit: None, .. })
    {
        return Ok(None);
    }
    let Some(tool) = crate::install::owned_item_ancestry(&state.physical, &actor.id, &intent.tool_id, |_| {})?
        .and_then(|item| item.item.as_ref()) else { return Ok(None); };
    let Some(profile) = target.profile(&tool.definition_pin) else { return Ok(None); };
    let target_pin = &target.item.item.as_ref().ok_or(ExecutionError::Invariant)?.definition_pin;
    if let Some((action, work)) = ongoing {
        let _hold = budget.reserve(action.len() + 48)?;
        if work.tool != tool.definition_pin || work.target != *target_pin
            || !state.physical.holds.matches_item(&actor.id, action,
                &crate::item_holds::ActionHoldKey::StructuralTool(0).id(action), &intent.tool_id, 1, &work.tool)
        {
            return Ok(None);
        }
    } else if actor.actor.as_ref().and_then(|actor| actor.combat_ready_at)
        .is_some_and(|at| at > state.physical.header.sim_time)
        || tool.quantity <= state.physical.holds.quantity_after_replacement(&intent.tool_id, actor, budget)?
    {
        return Ok(None);
    }
    Ok(Some(Ready { target, actor, profile }))
}

pub(crate) fn valid_saved(
    state: &PhysicalState, installed: &InstalledWorld, actor: &Entity, action: &Action,
) -> bool {
    let Some(work) = action.boundary_impact.as_deref() else { return false };
    let Some(root) = state.entities.get(&work.intent.assembly_id) else { return false };
    let structure = root.assembly.as_deref();
    let same_law = matches!(structure, Some(Assembly::Boundary { family, active_edit: Some(edit), retired: None, .. })
        if work.intent.selects(family) && edit.invocation_id == action.id && edit.actor_id == actor.id)
        && installed.retained.structures.get(&work.intent.family_id)
            .is_some_and(|entry| work.intent.selects(&entry.pin)
                && matches!(&entry.rules, FamilyRules::Boundary(rules) if rules.damage.as_ref().is_some_and(|damage|
                    damage.tools.iter().any(|profile| profile.definition == work.tool && profile.seconds == action.total_seconds))));
    let known_choices = match (&action.work_approach, &action.navigation) {
        (Some(approach), Some(navigation)) => Target::read_in(state, installed, &root.id, &work.intent.item_id)
            .is_some_and(|target| approach.choices.iter().all(|choice| {
                let crate::state::WorkContact::Point(point) = choice.contact else { return false; };
                work.observed.contains(&point) && target.work_points_for_radius(navigation.request.body.radius, installed.spatial.epsilon)
                    .any(|actual| actual.stance == choice.stance && actual.point == point)
            })),
        (Some(_), None) => false,
        (None, _) => true,
    };
    !work.observed.is_empty() && work.observed.len() <= crate::state::NavigationRequest::MAX_CHOICES
        && work.observed.iter().all(|p| p.x.is_finite() && p.y.is_finite() && p.z.is_finite())
        && work.point.is_none_or(|point| work.observed.contains(&point))
        && work.intent.valid() && same_law && known_choices && work.target.is_valid() && work.tool.is_valid()
        && matches!(action.stage.as_str(), "approaching" | "working")
        && action.target_id.as_deref() == Some(work.intent.assembly_id.as_str())
        && action.item_id.as_deref() == Some(work.intent.tool_id.as_str())
        && root.world_support().is_some_and(|(_, surface)| action.valid_work_point(work.point, surface))
        && is_safe_record_id(&work.grant.id)
        && work.grant.revision > 0 && work.grant.revision <= crate::identity::MAX_SAFE_INTEGER
        && state.entities.get(&work.intent.item_id).is_some_and(|item|
            item.item.as_ref().is_some_and(|lot| lot.definition_pin == work.target)
                || item.retirement.as_ref().is_some_and(|retired| retired.definition_pin == work.target))
        && state.holds.matches_item(&actor.id, &action.id,
            &crate::item_holds::ActionHoldKey::StructuralTool(0).id(&action.id), &work.intent.tool_id, 1, &work.tool)
}

/// One failing structural item can lower its bounded set of actual dependent
/// pieces. These saved IDs are used for the geometry admission and commit.
pub(crate) struct Failure {
    pub lowered: IndexMap<String, Option<MaterialGrantFence>>,
    pub site: SurfacePoint,
    pub solid: SolidSpace,
    pub _funding: ByteReservation,
}

pub(crate) fn current_grant<'a>(
    state: &SimulationState, authority: &'a crate::construction_gather::ConstructionGather,
    target: &Target<'_>, prior: Option<&MaterialGrantFence>,
) -> Result<Option<&'a super::gate::AssetGrant>, ExecutionError> {
    Ok(authority.structural_grant(state, &target.root.id, &target.item.id, &target.footprint())?
        .filter(|grant| prior.is_none_or(|prior| prior.id == grant.id && prior.revision == grant.revision)))
}

pub(crate) fn failure(
    state: &SimulationState, authority: &crate::construction_gather::ConstructionGather,
    target: &Target<'_>, budget: &ByteBudget,
) -> Result<Option<Failure>, ExecutionError> {
    use super::Section;
    let Assembly::Boundary { parts, lowered_ids, sections, gates, .. } = target.component
    else { return Err(ExecutionError::Invariant); };
    let key = BoundaryRules::structural_role(target.role).ok_or(ExecutionError::Invariant)?;
    let outputs = target.rules.salvage.outputs.get(key).ok_or(ExecutionError::Invariant)?;
    let output_count = outputs.iter().try_fold(0usize, |total, output|
        usize::try_from(output.quantity).ok().and_then(|amount| total.checked_add(amount)))
        .ok_or(ExecutionError::Capacity)?;
    if parts.len().saturating_sub(1).saturating_add(lowered_ids.len()).saturating_add(output_count)
        > target.rules.limits.parts
    {
        return Ok(None);
    }
    let Some(site) = target.salvage_site() else { return Ok(None); };
    let map = map_storage::<&str, ()>(parts.len()).ok_or(ExecutionError::Capacity)?;
    let mut funding = budget.reserve(map)?;
    let failed = target.item.id.as_str();
    let mut removed = indexmap::IndexSet::<&str>::with_capacity(parts.len());
    removed.insert(failed);
    for section in sections.values() {
        let (Section::Panel(panel) | Section::AccessPanel(panel)) = section else { continue; };
        if removed.contains(panel.panel_id.as_str())
            || removed.contains(panel.from_post_id.as_str()) || removed.contains(panel.to_post_id.as_str())
        {
            removed.insert(&panel.panel_id);
            removed.extend(panel.binding_ids.iter().map(String::as_str));
        }
    }
    for (id, gate) in gates {
        let parking = sections.get(&gate.parking_section_id);
        let keep_parking = matches!(parking, Some(Section::AccessPanel(panel)) if !removed.contains(panel.panel_id.as_str()));
        if !keep_parking || removed.contains(id.as_str())
            || gate.post_ids.iter().chain(&gate.rail_ids).any(|id| removed.contains(id.as_str()))
        {
            removed.insert(id);
            removed.extend(gate.rail_ids.iter().chain(&gate.binding_ids).map(String::as_str));
        }
    }
    let copied = map_storage::<String, Option<MaterialGrantFence>>(removed.len()).ok_or(ExecutionError::Capacity)?;
    funding.resize(funding.bytes().checked_add(copied).and_then(|bytes|
        bytes.checked_add(removed.iter().try_fold(128usize + site.surface_id.len() * 3, |bytes, id|
            bytes.checked_add(4 * id.len() + 3 * size_of::<String>() + 64))?))
        .ok_or(ExecutionError::Capacity)?)?;
    let mut lowered = IndexMap::with_capacity(removed.len().saturating_sub(1));
    for id in removed.iter().copied().filter(|id| *id != failed) {
        if state.physical.holds.quantity(id) != 0 { return Ok(None); }
        let part = parts.get(id).ok_or(ExecutionError::Invariant)?;
        let fence = if part.role == BoundaryRole::Binding {
            None
        } else {
            let Some(actual) = Target::read(state, &target.root.id, id) else { return Ok(None); };
            // A panel protected outside this opening or individually revoked
            // cannot be detached indirectly through a failing neighboring post.
            let Some(grant) = current_grant(state, authority, &actual, None)? else { return Ok(None); };
            Some(MaterialGrantFence { id: grant.id.clone(), revision: grant.revision })
        };
        lowered.insert(id.to_owned(), fence);
    }
    let footprint = &target.rules.salvage.footprint;
    let piece = Bounds {
        min: Point { x: site.x - footprint.width / 2.0, y: site.y, z: site.z - footprint.length / 2.0 },
        max: Point { x: site.x + footprint.width / 2.0, y: site.y + footprint.height, z: site.z + footprint.length / 2.0 },
    };
    let solid = SolidSpace {
        pieces: vec![piece],
        moving: removed.into_iter().map(str::to_owned).collect(),
        support: site.surface_id.clone(),
    };
    Ok(Some(Failure { lowered, site, solid, _funding: funding }))
}
