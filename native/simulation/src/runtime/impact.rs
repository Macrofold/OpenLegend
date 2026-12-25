//! Deliberately opening a visible boundary's menu admits a bounded face
//! query and one usable carried representative for each authored tool profile.
use super::*;
use crate::{
    assembly::{Assembly, family::FamilyRules, impact::{self, ImpactIntent, Target}},
    construction_gather::{ConstructionGather, MaterialGrantFence, MaterialGrants},
    geometry::{GeometryAnswers, GeometryBinding, GeometryQueries, SightRay},
    host::retained_size::HeapBytes,
    state::Entity,
    worlds::base_observed::BoundaryPart,
};

pub struct RuntimeImpactOffer<'a> {
    pub intent: ImpactIntent,
    pub grant: MaterialGrantFence,
    pub label: &'a str,
    pub part: &'a crate::text::JsText,
    pub tool: &'a crate::text::JsText,
    pub condition: Option<&'a str>,
    pub exposure: Option<&'a str>,
}

impl NativeWorldSession {
    pub fn has_impact_choices(&self, family: &str) -> Result<bool, RuntimeError> {
        let state = &self.session.accepted().map_err(failure)?.state;
        Ok(state.installed.retained.structures.get(family).is_some_and(|entry|
            matches!(&entry.rules, FamilyRules::Boundary(rules) if rules.damage.is_some())))
    }

    pub fn with_impact_offers(
        &self, account: &str, actor: &str, root: &str, observed_revision: u64, observed_parts: &[BoundaryPart],
        materials: Arc<MaterialGrants>,
        compute: impl FnOnce(&GeometryQueries) -> Result<(GeometryAnswers, ByteReservation), RuntimeError>,
        mut receive: impl FnMut(RuntimeImpactOffer<'_>) -> Result<(), RuntimeError>,
    ) -> Result<(), RuntimeError> {
        self.require_active()?;
        let simulation = self.session.accepted().map_err(failure)?;
        simulation.require_player_read(account, actor).map_err(failure)?;
        self.visit_impact_offers(
            &simulation.state, actor, root, observed_revision, observed_parts, materials, compute, |offer| {
                receive(offer)?;
                Ok(true)
            },
        )
    }

    pub(crate) fn visit_impact_offers(
        &self, state: &crate::simulation::SimulationState, actor: &str, root: &str,
        observed_revision: u64, observed_parts: &[BoundaryPart], materials: Arc<MaterialGrants>,
        compute: impl FnOnce(&GeometryQueries) -> Result<(GeometryAnswers, ByteReservation), RuntimeError>,
        mut receive: impl FnMut(RuntimeImpactOffer<'_>) -> Result<bool, RuntimeError>,
    ) -> Result<(), RuntimeError> {
        let Some(person) = state.physical.entities.get(actor).filter(|entity| entity.actively_participates())
        else { return Ok(()); };
        let Some(Assembly::Boundary { family, revision, retired: None, .. }) =
            state.physical.entities.get(root).and_then(|root| root.assembly.as_deref())
        else { return Ok(()); };
        if *revision != observed_revision || !materials.structural_exposure().is_some_and(|policy| policy.family == *family)
            || !state.installed.retained.item_handling_read.can_handle(&person.spatial.body.id)
        {
            return Ok(());
        }
        let Some(FamilyRules::Boundary(rules)) =
            state.installed.retained.structures.get(&family.id).map(|entry| &entry.rules)
        else { return Ok(()); };
        let Some(law) = &rules.damage else { return Ok(()); };
        let _tool_storage = self.budget.reserve(law.tools.len() * size_of::<Option<&Entity>>())?;
        let mut tools = vec![None; law.tools.len()];
        let mut missing = tools.len();
        state.inventory.visit_owned_until(&state.physical.entities, actor, actor, &mut |entity, _| {
            if let Some(lot) = &entity.item {
                let tool = law.tools.iter().position(|profile| profile.definition == lot.definition_pin);
                if let Some(index) = tool.filter(|index| tools[*index].is_none())
                    && lot.quantity > state.physical.holds.quantity_after_replacement(&entity.id, person, &self.budget)?
                {
                    tools[index] = Some(entity);
                    missing -= 1;
                }
            }
            Ok(missing == 0)
        }).map_err(failure)?;
        if missing == tools.len() { return Ok(()); }

        let authority = ConstructionGather::for_command(Some(materials));
        let binding = GeometryBinding::new(
            CandidateKey { id: 0, base_cut: state.accepted_cut, generation: self.session.operational_generation() },
            state.geometry_revision(), 0,
        );
        let mut query = GeometryQueries::new(binding);
        let mut selected = Vec::<(Target<'_>, &crate::assembly::gate::AssetGrant, usize, usize)>::new();
        let mut custody = self.budget.reserve(0)?;
        for part in observed_parts {
            let Some(target) = Target::read(state, root, &part.id) else { continue; };
            let _point = self.budget.reserve(target.surface.id.len() + 128)?;
            let Some(grant) = impact::current_grant(state, &authority, &target, None).map_err(failure)?
            else { continue; };
            let start = query.sight.len();
            for work in target.work_points(person, state.installed.spatial.epsilon) {
                let Some(ray) = crate::reception::point_sight_ray(
                    &state.installed, person, work.point, state.physical.header.sim_time,
                )
                    .map_err(|_| failure("Invalid structural contact."))? else { continue; };
                custody.resize(custody.bytes().checked_add(2 * size_of::<SightRay>()).ok_or(CapacityError)?)?;
                query.sight.try_reserve(1).map_err(|_| CapacityError)?;
                query.sight.push(ray);
            }
            let end = query.sight.len();
            if start < end {
                custody.resize(custody.bytes().checked_add(2 * size_of::<(Target<'_>, usize, usize)>())
                    .and_then(|bytes| bytes.checked_add(2 * size_of::<&crate::assembly::gate::AssetGrant>()))
                    .ok_or(CapacityError)?)?;
                selected.try_reserve(1).map_err(|_| CapacityError)?;
                selected.push((target, grant, start, end));
            }
        }
        if selected.is_empty() { return Ok(()); }
        let (answer, _answer_custody) = compute(&query)?;
        query.validate_answers(&answer).map_err(failure)?;
        for (target, grant, start, end) in selected {
            if !answer.sight[start..end].contains(&true) { continue; }
            for tool in tools.iter().flatten() {
                let _intent = self.budget.reserve(root.len() + target.item.id.len()
                    + tool.id.len() + grant.id.len() + family.heap_bytes().ok_or(CapacityError)?)?;
                if !receive(RuntimeImpactOffer {
                    intent: ImpactIntent {
                        assembly_id: root.into(), item_id: target.item.id.clone(), tool_id: tool.id.clone(),
                        family_id: family.id.clone(), family_version: family.version, family_digest: family.digest.clone(),
                    },
                    grant: MaterialGrantFence { id: grant.id.clone(), revision: grant.revision },
                    label: law.label.as_str(), part: &target.item.name, tool: &tool.name,
                    condition: target.condition(), exposure: law.exposure_text.as_deref(),
                })? {
                    return Ok(());
                }
            }
        }
        Ok(())
    }
}
