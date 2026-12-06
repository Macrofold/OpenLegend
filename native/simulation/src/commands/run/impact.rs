//! An impact starts from a perceived solid face and one exact kept tool.
use super::*;
use crate::{
    assembly::impact::{self, ImpactWork},
    construction_gather::MaterialGrantFence,
    geometry::{PlacementStance, SightRay},
};

impl CommandCursor {
    pub(super) fn prepare_impact(&mut self, core: &mut CoreMutation<'_>) -> Result<bool, ExecutionError> {
        let NativeCommand::ImpactBoundary { envelope, intent, grant: expected_grant } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let installed = core.state.installed.clone();
        let copy = installed.ordinary_actions.value();
        // Reuse ordinary refusal text for an unmatched ID, missing held tool
        // or hidden/unregistered part. This path cannot inspect hidden stock.
        let Some(ready) = impact::ready(core.state, &envelope.actor_id, intent, None, &self.budget)?
        else { self.refuse(&copy.not_applicable); return Ok(false); };
        let Some(from) = ready.actor.supported_position() else {
            self.refuse(&copy.out_of_reach);
            return Ok(false);
        };
        let _footprint = self.budget.reserve(ready.target.surface.id.len())?;
        if impact::current_grant(core.state, &core.journal.material_gather, &ready.target, expected_grant.as_ref())?.is_none() {
            self.refuse(&copy.not_applicable);
            return Ok(false);
        }

        if ready.target.value <= ready.profile.impact {
            let crate::assembly::Assembly::Boundary { parts, sections, gates, .. } = ready.target.component
            else { return Err(ExecutionError::Invariant); };
            core.journal.meters.charge(&[(WorkUnit::Candidates,
                (parts.len() + sections.len() + gates.len()) as u64)])?;
            if impact::failure(core.state, &core.journal.material_gather, &ready.target, &self.budget)?.is_none() {
                self.refuse(&copy.not_applicable);
                return Ok(false);
            }
        }
        let bodies = ready.actor.body_profile();
        let count = ready.target.solid.boxes.as_ref().map_or(1, Vec::len)
            .checked_mul(4).ok_or(ExecutionError::Capacity)?;
        let storage = self.budget.reserve(count.checked_mul(
            size_of::<PlacementStance>() + size_of::<StandingQuery>() + 2 * size_of::<SightRay>()
                + size_of::<RouteQuery>() + 3 * ready.target.surface.id.len() + 3 * from.surface_id.len()
                + 2 * bodies.id.len(),
        ).ok_or(ExecutionError::Capacity)?)?;
        let mut candidates = Vec::with_capacity(count);
        let mut query = GeometryQueries::new(self.binding);
        for candidate in ready.target.work_points(ready.actor, installed.spatial.epsilon) {
            let Some(vision) = crate::reception::point_sight_ray(&installed, ready.actor, candidate.point)
                .map_err(|_| ExecutionError::Invariant)? else { continue; };
            let Some(reach) = super::gate::handle_ray(ready.actor, candidate.stance.point(), candidate.point, ready.profile.reach)
            else { continue; };
            query.sight.push(vision);
            query.movement_rays.push(reach);
            query.standing.push(StandingQuery { point: candidate.stance.clone(), body: bodies.as_ref().clone() });
            candidates.push(candidate);
        }
        if candidates.is_empty() {
            self.refuse(&copy.out_of_reach);
            return Ok(false);
        }
        query.binding.serial = core.journal.next_provider_serial()?;
        self.binding = query.binding;
        self.queries = Some(query);
        self.impact_routes = Some((candidates, storage));
        self.phase = Phase::ImpactSight;
        Ok(true)
    }

    pub(super) fn impact_sight(
        &mut self, core: &mut CoreMutation<'_>, answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        self.queries = None;
        let (candidates, storage) = self.impact_routes.take().ok_or(ExecutionError::Invariant)?;
        let NativeCommand::ImpactBoundary { envelope, .. } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let actor = core.state.physical.entities.get(&envelope.actor_id).ok_or(ExecutionError::MissingActor)?;
        let from = actor.supported_position().ok_or(ExecutionError::Invariant)?;
        let body = actor.body_profile();
        let mut seen = Vec::with_capacity(candidates.len());
        let mut query = GeometryQueries::new(self.binding);
        for (((candidate, visible), movement), standing) in candidates.into_iter().zip(answer.sight)
            .zip(answer.movement_rays).zip(answer.standing)
        {
            if !visible || movement.is_some() || !standing { continue; }
            query.routes.push(RouteQuery::Surface {
                from: from.clone(), to: candidate.stance.clone(), body: body.as_ref().clone(),
            });
            seen.push(candidate);
        }
        if seen.is_empty() {
            let installed = core.state.installed.clone();
            self.refuse(&installed.ordinary_actions.value().out_of_reach);
            return self.drive(core, None);
        }
        query.binding.serial = core.journal.next_provider_serial()?;
        self.binding = query.binding;
        self.queries = Some(query);
        self.impact_routes = Some((seen, storage));
        self.phase = Phase::ImpactRoute;
        Ok(Progress::Geometry)
    }

    pub(super) fn impact_route(
        &mut self, core: &mut CoreMutation<'_>, answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        self.queries = None;
        let (candidates, _storage) = self.impact_routes.take().ok_or(ExecutionError::Invariant)?;
        let NativeCommand::ImpactBoundary { envelope, intent, grant: expected_grant } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let installed = core.state.installed.clone();
        let (mut reached, mut pending) = (None, None);
        for (candidate, route) in candidates.into_iter().zip(answer.routes) {
            match route {
                RoutePlan::Reached { path, length, .. } if reached.as_ref().is_none_or(|(_, best, _)| length < *best) =>
                    reached = Some((candidate, length, path)),
                RoutePlan::Pending { request, .. } if pending.is_none() => pending = Some((candidate, request)),
                _ => {}
            }
        }
        let (candidate, path, navigation) = match (reached, pending) {
            (Some((candidate, _, path)), _) => (candidate, path, None),
            (None, Some((candidate, request))) => (candidate, Vec::new(), Some(NavigationPending { request, failure: None })),
            _ => {
                self.refuse(&installed.ordinary_actions.value().out_of_reach);
                return self.drive(core, None);
            }
        };
        let ready = impact::ready(core.state, &envelope.actor_id, intent, None, &self.budget)?
            .ok_or(ExecutionError::Invariant)?;
        let _footprint = self.budget.reserve(ready.target.surface.id.len())?;
        let grant = impact::current_grant(core.state, &core.journal.material_gather, &ready.target, expected_grant.as_ref())?
            .ok_or(ExecutionError::Invariant)?;
        let action_bytes = crate::host::retained_size::heap_sum([
            size_of::<ImpactWork>(), envelope.id.len(), grant.id.len(), candidate.stance.surface_id.len(),
            intent.heap_bytes().ok_or(ExecutionError::Capacity)?,
            ready.profile.definition.heap_bytes().ok_or(ExecutionError::Capacity)?,
            ready.target.item.item.as_ref().ok_or(ExecutionError::Invariant)?.definition_pin.heap_bytes()
                .ok_or(ExecutionError::Capacity)?,
            path.heap_bytes().ok_or(ExecutionError::Capacity)?,
            navigation.heap_bytes().ok_or(ExecutionError::Capacity)?,
            intent.assembly_id.len() + intent.tool_id.len() + 256,
        ]).ok_or(ExecutionError::Capacity)?;
        self.action_storage = Some(self.budget.reserve(action_bytes)?);
        let PlacementStance { point, stance } = candidate;
        let from = ready.actor.supported_position().ok_or(ExecutionError::Invariant)?;
        let at_stance = from.surface_id == stance.surface_id
            && crate::spatial::distance(from.point(), stance.point()) <= installed.movement_settings.arrival_tolerance;
        let work = ImpactWork {
            intent: intent.clone(), tool: ready.profile.definition.clone(),
            target: ready.target.item.item.as_ref().ok_or(ExecutionError::Invariant)?.definition_pin.clone(),
            point, grant: MaterialGrantFence { id: grant.id.clone(), revision: grant.revision },
        };
        let mut action = Action::impact_boundary(envelope.id.clone(), stance, work, ready.profile.seconds);
        if !at_stance || navigation.is_some() {
            action.stage = "approaching".into();
            action.path = path;
            action.navigation = navigation;
        }
        self.action = Some(action);
        self.phase = Phase::Prepared;
        self.drive(core, None)
    }

    pub(super) fn impact_display(&mut self, core: &CoreMutation<'_>) -> Result<(), ExecutionError> {
        let NativeCommand::ImpactBoundary { intent, .. } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let target = impact::Target::read(core.state, &intent.assembly_id, &intent.item_id)
            .ok_or(ExecutionError::Invariant)?;
        self.view_reservation = Some(self.budget.reserve(target.law.label.len())?);
        self.view = Some(ActivityView {
            name: target.law.label.clone().into(), actor: None, tool: None, target: None,
            facts: Vec::new(), children: None, result: None,
        });
        Ok(())
    }
}
