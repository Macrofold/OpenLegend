//! Elapsed work owns one existing phase. Footing, actual inputs, current
//! concerns and occupied space are checked again at the effect boundary.
use super::*;
use crate::assembly::building::prepare::place_refusal;
use crate::assembly::construction::{copy, prepare};
use crate::geometry::StandingQuery;
use crate::host::retained_size::HeapBytes;

impl MoveAdvanceCursor {
    fn place_reason(&self, core: &CoreMutation<'_>, code: &str) -> Result<String, ExecutionError> {
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (_, action) = bound(core, &self.actor_id, id, self.physical_life)?;
        let work = action.assembly_phase.as_deref().ok_or(ExecutionError::Invariant)?;
        Ok(place_refusal(core.state, &work.plan, code).message.to_string())
    }

    pub(super) fn check_boundary(
        &mut self, core: &mut CoreMutation<'_>,
    ) -> Result<Progress, ExecutionError> {
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (actor, action) = bound(core, &self.actor_id, id, self.physical_life)?;
        let work = action.assembly_phase.as_deref().ok_or(ExecutionError::Invariant)?;
        let point = work.point.ok_or(ExecutionError::Invariant)?;
        let stance = action.destination.as_ref().ok_or(ExecutionError::Invariant)?.physical();
        let Some(position) = actor.supported_position() else {
            self.fail(&copy().changed.message)?;
            return self.drive(core, None);
        };
        if core.journal.material_gather.scope()? != crate::construction_gather::ConstructionScope::Ordinary
            || position.surface_id != stance.surface_id
            || crate::spatial::distance(position.point(), stance.point()) > core.state.installed.movement_settings.arrival_tolerance
            || !work.materials.iter().enumerate().all(|(index, use_)| core.state.physical.holds.matches_item(
                &self.actor_id, id, &crate::item_holds::ActionHoldKey::BoundaryInput(index).id(id),
                &use_.item_id, use_.quantity, &use_.definition,
            ))
        {
            self.fail(&copy().changed.message)?;
            return self.drive(core, None);
        }
        let prepared = match prepare::prepare(core.state, &self.actor_id, &work.plan, Some((id, work)), &self.budget)? {
            Ok(prepared) => prepared,
            Err(_) => { self.fail(&copy().changed.message)?; return self.drive(core, None); }
        };
        let raised = prepared.fitted_pieces;
        if !prepared.work_points.iter().any(|candidate| candidate.stance == *stance && candidate.point == point) {
            return self.lost_stance(core, &copy().changed.message);
        }
        let Some(ray) = crate::commands::gate_handle_ray(
            actor, position.point(), point, core.state.installed.movement.interaction_radius(),
        ) else {
            let reason = self.place_reason(core, "out-of-reach")?;
            return self.lost_stance(core, &reason);
        };
        let mut geometry = GeometryQueries::new(self.binding);
        geometry.standing.extend(prepared.supports);
        geometry.standing.push(StandingQuery { point: position, body: actor.body_profile().into_owned() });
        geometry.movement_rays.push(ray);
        geometry.solid_spaces.push(prepared.solid);
        let mut storage = prepared._funding;
        if raised > 0 && !crate::movement::clear_construction_space(
            core, point, &geometry.solid_spaces[0].pieces[..raised], &self.budget,
        )? {
            let reason = self.place_reason(core, "in-the-way")?;
            self.fail(&reason)?;
            return self.drive(core, None);
        }
        storage.resize(geometry.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        self.binding.serial = core.journal.next_provider_serial()?;
        self.binding.geometry_revision = core.state.geometry_revision();
        geometry.binding = self.binding;
        self.queries = Some((geometry, storage));
        self.phase = Phase::BoundaryWork;
        Ok(Progress::Geometry)
    }

    pub(super) fn finish_boundary_geometry(
        &mut self, core: &mut CoreMutation<'_>, answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        if answer.movement_rays.len() != 1 || answer.movement_rays[0].is_some()
            || answer.standing.last() == Some(&false)
        {
            let reason = self.place_reason(core, "out-of-reach")?;
            return self.lost_stance(core, &reason);
        }
        if answer.standing.contains(&false) || answer.solid_spaces != [true] {
            let reason = self.place_reason(core, "in-the-way")?;
            self.fail(&reason)?;
            return self.drive(core, None);
        }
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (_, action) = bound(core, &self.actor_id, id, self.physical_life)?;
        if action.stage == "approaching" {
            return self.start_contact_work(core);
        }
        let at = action.assembly_phase.as_deref().and_then(|work| work.point).ok_or(ExecutionError::Invariant)?;
        let epsilon = core.state.installed.time_epsilon;
        if !core.physical().advance_timed_work(&self.actor_id, id, self.seconds, epsilon)? {
            return Err(ExecutionError::Invariant);
        }
        let root = core.finish_boundary_phase(&self.actor_id, id, &self.budget)?;
        crate::geography::learn_from_work(core, &self.actor_id, id, &self.budget)?;
        // This phase consumed its geometry answer and owns the physical edit.
        // The occurrence resume now belongs to the resulting scene.
        self.binding.geometry_revision = core.state.geometry_revision();
        let _copy = self.budget.reserve(1024 + 4 * self.actor_id.len() + 4 * root.len()
            + 2 * id.len() + 4 * copy().completed_clause.len())?;
        let mut result = copy().completed.outcome(true);
        result.entity_id = Some(root.clone());
        let event = core.stage_event(EventEmissionIntent {
            event_type: result.code.clone(),
            text: EmissionText::Narration(Narration {
                parts: vec![
                    NarrationPart::Participant { entity_id: self.actor_id.clone(), role: PersonRole::Subject, article: None },
                    NarrationPart::Literal(copy().completed_clause.as_str().into()),
                ],
            }),
            audience: AudienceSelection::Physical,
            source_id: Some(self.actor_id.clone()),
            target_id: Some(root),
            data: Some(indexmap::IndexMap::from([("actionId".into(), crate::reception::EventScalar::Text(id.into()))])),
            scope: EventScope::External,
            origin: Some(at),
            exposure: None,
        })?;
        self.production_result = Some(result);
        self.reserve(event.id.len())?;
        self.event = Some(event.id.clone());
        self.after_event = Phase::Finish;
        Ok(Progress::Occurrence(event))
    }
}
