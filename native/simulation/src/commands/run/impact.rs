//! An impact starts from a perceived solid face and one exact kept tool.
use super::*;
use crate::state::{WorkCandidate, WorkContact, WorkRoute, choose_work_route};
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
        if !ready.target.observed(core.state, &envelope.actor_id)? {
            self.refuse(&copy.not_applicable);
            return Ok(false);
        }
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
        let bodies = ready.actor.travel_body_profile();
        let count = ready.target.solid.boxes.as_ref().map_or(1, Vec::len)
            .checked_mul(4).ok_or(ExecutionError::Capacity)?;
        let storage = self.budget.reserve(count.checked_mul(
            size_of::<PlacementStance>() + size_of::<StandingQuery>() + 2 * size_of::<SightRay>()
                + size_of::<RouteQuery>() + 3 * ready.target.surface.id.len() + 3 * from.surface_id.len()
                + 2 * bodies.id.len(),
        ).ok_or(ExecutionError::Capacity)?)?;
        let mut candidates = Vec::with_capacity(count);
        let mut query = GeometryQueries::new(self.binding);
        query.routing = self.planning_scope(core)?;
        for candidate in ready.target.work_points(ready.actor, installed.spatial.epsilon) {
            let Some(vision) = crate::reception::point_sight_ray(
                &installed, ready.actor, candidate.point, core.state.physical.header.sim_time,
            )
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
        let routing = self.queries.take().ok_or(ExecutionError::Invariant)?.routing;
        let (candidates, storage) = self.impact_routes.take().ok_or(ExecutionError::Invariant)?;
        let NativeCommand::ImpactBoundary { envelope, .. } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let actor = core.state.physical.entities.get(&envelope.actor_id).ok_or(ExecutionError::MissingActor)?;
        let from = actor.supported_position().ok_or(ExecutionError::Invariant)?;
        let body = actor.travel_body_profile();
        let mut seen = Vec::with_capacity(candidates.len());
        let mut query = GeometryQueries::new(self.binding);
        query.routing = routing;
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
        let observed_storage = self.budget.reserve(candidates.len() * size_of::<crate::state::Point>())?;
        let observed = candidates.iter().map(|candidate| candidate.point).collect();
        let eligible = candidates.into_iter().zip(answer.routes).map(|(candidate, route)| (
            WorkCandidate { stance: candidate.stance, contact: WorkContact::Point(candidate.point) }, route,
        ));
        let (stance, point, path, choosing) = match choose_work_route(
            eligible, &self.budget,
        )? {
            WorkRoute::Reached(WorkCandidate { stance, contact: WorkContact::Point(point) }, path) =>
                (Some(stance), Some(point), path, None),
            WorkRoute::Choosing { approach, request, _funding } =>
                (None, None, Vec::new(), Some((approach, request, _funding))),
            WorkRoute::NoRoute => {
                self.refuse(&installed.ordinary_actions.value().out_of_reach);
                return self.drive(core, None);
            }
            WorkRoute::Unavailable => {
                self.refuse_outcome(WorkRoute::unavailable(core.state));
                return self.drive(core, None);
            }
            WorkRoute::Reached(..) => return Err(ExecutionError::Invariant),
        };
        let ready = impact::ready(core.state, &envelope.actor_id, intent, None, &self.budget)?
            .ok_or(ExecutionError::Invariant)?;
        let _footprint = self.budget.reserve(ready.target.surface.id.len())?;
        let grant = impact::current_grant(core.state, &core.journal.material_gather, &ready.target, expected_grant.as_ref())?
            .ok_or(ExecutionError::Invariant)?;
        let action_bytes = crate::host::retained_size::heap_sum([
            size_of::<ImpactWork>(), envelope.id.len(), grant.id.len(), stance.as_ref().map_or(0, |stance| stance.surface_id.len()),
            intent.heap_bytes().ok_or(ExecutionError::Capacity)?,
            ready.profile.definition.heap_bytes().ok_or(ExecutionError::Capacity)?,
            ready.target.item.item.as_ref().ok_or(ExecutionError::Invariant)?.definition_pin.heap_bytes()
                .ok_or(ExecutionError::Capacity)?,
            path.heap_bytes().ok_or(ExecutionError::Capacity)?,
            intent.assembly_id.len() + intent.tool_id.len() + 256,
        ]).ok_or(ExecutionError::Capacity)?;
        self.action_storage = Some(self.budget.reserve(action_bytes)?);
        self.action_storage.as_mut().ok_or(ExecutionError::Invariant)?.merge(observed_storage)?;
        let work = ImpactWork {
            observed,
            intent: intent.clone(), tool: ready.profile.definition.clone(),
            target: ready.target.item.item.as_ref().ok_or(ExecutionError::Invariant)?.definition_pin.clone(),
            point, grant: MaterialGrantFence { id: grant.id.clone(), revision: grant.revision },
        };
        let mut action = Action::impact_boundary(envelope.id.clone(), stance, work, ready.profile.seconds);
        if let Some((mut approach, request, funding)) = choosing {
            approach.grip_height = Some(ready.actor.body_profile().interaction_height);
            action.choose_work_approach(approach, request);
            self.action_storage.as_mut().ok_or(ExecutionError::Invariant)?.merge(funding)?;
        } else {
            action.path = path;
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
