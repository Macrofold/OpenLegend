use super::*;
use crate::{
    assembly::gate::{GateRead, GateWork, Side},
    construction_gather::{ConstructionScope, MaterialGrantFence},
    geometry::SightRay,
    state::{Entity, WorkCandidate, WorkContact, WorkRoute, choose_work_route},
    worlds::base_gate_use::copy,
};

impl CommandCursor {
    pub(super) fn prepare_gate_sight(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<bool, ExecutionError> {
        let NativeCommand::OperateGate { envelope, intent } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let Some(gate) = intent.read(core.state) else {
            self.refuse(&copy().unavailable);
            return Ok(false);
        };
        let actor = core
            .state
            .physical
            .entities
            .get(&envelope.actor_id)
            .ok_or(ExecutionError::MissingActor)?;
        if !core
            .state
            .installed
            .retained
            .item_handling_read
            .can_handle(&actor.spatial.body.id)
        {
            self.refuse(&copy().unavailable);
            return Ok(false);
        }
        if gate
            .edit
            .is_some_and(|edit| edit.actor_id != envelope.actor_id)
        {
            self.refuse(&copy().competing);
            return Ok(false);
        }
        self.binding.serial = core.journal.next_provider_serial()?;
        self.sight = Some(
            crate::reception::SightBatch::prepare(
                &core.state.physical,
                &core.state.installed,
                &envelope.actor_id,
                &[&intent.assembly_id],
                self.binding,
                &self.budget,
            )
            .map_err(|problem| match problem {
                crate::reception::SensorError::Capacity => ExecutionError::Capacity,
                _ => ExecutionError::Invariant,
            })?,
        );
        self.phase = Phase::GateSight;
        Ok(true)
    }

    pub(super) fn gate_sight(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        let NativeCommand::OperateGate { envelope, intent } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let sight = self
            .sight
            .take()
            .ok_or(ExecutionError::Invariant)?
            .finish(answer)
            .map_err(|_| ExecutionError::Invariant)?;
        self.queries = None;
        if sight.seen(&intent.assembly_id) != Some(true) {
            self.refuse(&copy().not_visible);
            return self.drive(core, None);
        }
        let gate = intent.read(core.state).ok_or(ExecutionError::Invariant)?;
        if !crate::assembly::observed_gate_geometry(core.state, &envelope.actor_id, &gate, intent)? {
            self.refuse(&copy().not_visible);
            return self.drive(core, None);
        }
        if core.journal.material_gather.scope()? == ConstructionScope::Restricted
            && core.journal.material_gather.gate_grant(core.state, &gate, intent, None)?.is_none()
        {
            self.refuse(&copy().permission);
            return self.drive(core, None);
        }
        if !intent.operation.moves_leaf()
            && gate.gate.position == crate::assembly::GatePosition::Open
        {
            self.refuse(&copy().open);
            return self.drive(core, None);
        }
        let actor = core
            .state
            .physical
            .entities
            .get(&envelope.actor_id)
            .ok_or(ExecutionError::MissingActor)?;
        let from = actor
            .supported_position()
            .ok_or(ExecutionError::InvalidPosition)?;
        let body = actor.travel_body_profile();
        let mut storage = self.budget.reserve(
            4 * (size_of::<RouteQuery>()
                + size_of::<StandingQuery>()
                + size_of::<SightRay>()
                + from.surface_id.len()
                + gate.support.len()
                + body.id.len()),
        )?;
        let mut selected = GeometryQueries::new(self.binding);
        selected.routing = self.planning_scope(core)?;
        let reach = core.state.installed.movement.interaction_radius();
        for side in intent.sides() {
            let (target, stance) = gate.stance(side, body.radius);
            let ray = handle_ray(actor, stance.point(), target, reach);
            selected.movement_rays.push(ray.unwrap_or_else(|| SightRay {
                from: target,
                to: target,
            }));
            selected.standing.push(StandingQuery {
                point: stance.clone(),
                body: body.as_ref().clone(),
            });
            selected.routes.push(RouteQuery::Surface {
                from: from.clone(),
                to: stance,
                body: body.as_ref().clone(),
            });
        }
        storage.resize(selected.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        selected.binding.serial = core.journal.next_provider_serial()?;
        self.binding = selected.binding;
        self.queries = Some(selected);
        self.gate_storage = Some(storage);
        self.phase = Phase::GateRoute;
        Ok(Progress::Geometry)
    }

    pub(super) fn gate_route(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        self.queries = None;
        self.gate_storage = None;
        let NativeCommand::OperateGate { envelope, intent } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let gate = intent.read(core.state).ok_or(ExecutionError::Invariant)?;
        let scope = core.journal.material_gather.scope()?;
        let grant = match scope {
            ConstructionScope::Ordinary => None,
            ConstructionScope::Restricted => {
                let Some(grant) = core.journal.material_gather.gate_grant(core.state, &gate, intent, None)? else {
                    self.refuse(&copy().permission);
                    return self.drive(core, None);
                };
                Some(grant)
            }
        };
        let actor = core
            .state
            .physical
            .entities
            .get(&envelope.actor_id)
            .ok_or(ExecutionError::MissingActor)?;
        let reach = core.state.installed.movement.interaction_radius();
        let radius = actor.travel_body_profile().radius;
        let eligible = intent.sides().zip(answer.routes)
            .zip(answer.standing.into_iter().zip(answer.movement_rays))
            .filter_map(|((side, route), (standing, obstruction))| {
                let (handle, stance) = gate.stance(side, radius);
                (standing && obstruction.is_none() && handle_ray(actor, stance.point(), handle, reach).is_some())
                    .then_some((WorkCandidate { stance, contact: WorkContact::Gate(side) }, route))
            });
        let (side, stance, path, choosing) = match choose_work_route(
            eligible, &self.budget,
        )? {
            WorkRoute::Reached(WorkCandidate { stance, contact: WorkContact::Gate(side) }, path) =>
                (Some(side), Some(stance), path, None),
            WorkRoute::Choosing { approach, request, _funding } =>
                (None, None, Vec::new(), Some((approach, request, _funding))),
            WorkRoute::NoRoute => {
                self.refuse(&copy().access);
                return self.drive(core, None);
            }
            WorkRoute::Unavailable => {
                self.refuse_outcome(WorkRoute::unavailable(core.state));
                return self.drive(core, None);
            }
            WorkRoute::Reached(..) => return Err(ExecutionError::Invariant),
        };
        let seconds = gate
            .family
            .seconds
            .get(intent.operation.key())
            .copied()
            .filter(|seconds| seconds.is_finite() && *seconds >= 0.0)
            .ok_or(ExecutionError::Invariant)?;
        let bytes = crate::host::retained_size::heap_sum([
            size_of::<GateWork>(),
            envelope.id.len(),
            64,
            stance.as_ref().map_or(0, |stance| stance.surface_id.len()),
            grant.map_or(0, |grant| grant.id.len()),
            intent.heap_bytes().ok_or(ExecutionError::Capacity)?,
            path.heap_bytes().ok_or(ExecutionError::Capacity)?,
        ])
        .ok_or(ExecutionError::Capacity)?;
        self.action_storage = Some(self.budget.reserve(bytes)?);
        let work = GateWork {
            intent: intent.clone(),
            position: gate.gate.position,
            barred: gate.gate.barred,
            side,
            scope,
            grant: grant.map(|grant| MaterialGrantFence { id: grant.id.clone(), revision: grant.revision }),
        };
        let mut action = Action::operate_gate(envelope.id.clone(), stance, work, seconds);
        if let Some((mut approach, request, funding)) = choosing {
            approach.grip_height = Some(actor.body_profile().interaction_height);
            action.choose_work_approach(approach, request);
            self.action_storage.as_mut().ok_or(ExecutionError::Invariant)?.merge(funding)?;
        } else {
            action.path = path;
        }
        self.action = Some(action);
        self.phase = Phase::Prepared;
        self.drive(core, None)
    }

    pub(super) fn gate_display(&mut self, core: &CoreMutation<'_>) -> Result<(), ExecutionError> {
        let NativeCommand::OperateGate { intent, .. } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let gate = intent.read(core.state).ok_or(ExecutionError::Invariant)?;
        let label = gate
            .family
            .labels
            .get(intent.operation.key())
            .ok_or(ExecutionError::Invariant)?;
        let reservation = self.budget.reserve(label.len())?;
        self.view = Some(ActivityView {
            name: label.clone().into(),
            actor: None,
            tool: None,
            target: None,
            facts: Vec::new(),
            children: None,
            result: None,
        });
        self.view_reservation = Some(reservation);
        Ok(())
    }
}

/// Reach is measured at the actual interaction height, through the same solids
/// that stopped the approach. Callers must also check support and occupancy.
pub(crate) fn handle_ray(
    actor: &Entity,
    from: crate::state::Point,
    handle: crate::state::Point,
    reach: f64,
) -> Option<SightRay> {
    let grip = crate::state::Point {
        y: from.y + actor.body_profile().interaction_height,
        ..from
    };
    (crate::spatial::distance(grip, handle) <= reach).then_some(SightRay {
        from: grip,
        to: handle,
    })
}
