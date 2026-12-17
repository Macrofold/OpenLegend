//! Commit actual impact only after current authority, geometry and tool proof.
use super::*;
use crate::{
    assembly::impact,
    geometry::{SightRay, StandingQuery},
    host::retained_size::HeapBytes,
    reception::EventScalar,
    work::WorkUnit,
};

impl MoveAdvanceCursor {
    pub(super) fn check_structural_impact(
        &mut self, core: &mut CoreMutation<'_>,
    ) -> Result<Progress, ExecutionError> {
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (actor, action) = bound_state(core.state, &self.actor_id, id, self.physical_life)?;
        let installed = core.state.installed.clone();
        let copy = installed.ordinary_actions.value();
        let work = action.boundary_impact.as_deref().ok_or(ExecutionError::Invariant)?;
        let contact = work.point.ok_or(ExecutionError::Invariant)?;
        let stance = action.destination.as_ref().ok_or(ExecutionError::Invariant)?.physical();
        let Some(ready) = impact::ready(core.state, &self.actor_id, &work.intent, Some((id, work)), &self.budget)?
        else { self.fail(&copy.not_applicable.message)?; return self.drive(core, None); };
        let _contact = self.budget.reserve(ready.target.surface.id.len() + 128)?;
        if impact::current_grant(core.state, &core.journal.material_gather, &ready.target, Some(&work.grant))?.is_none() {
            self.fail(&copy.not_applicable.message)?;
            return self.drive(core, None);
        }
        let Some(from) = actor.supported_position() else {
            return self.lost_stance(core, &copy.out_of_reach.message);
        };
        if from.surface_id != stance.surface_id
            || crate::spatial::distance(from.point(), stance.point()) > installed.movement_settings.arrival_tolerance
            || !ready.target.work_points(actor, installed.spatial.epsilon)
                .any(|point| point.point == contact && point.stance == *stance)
        {
            return self.lost_stance(core, &copy.out_of_reach.message);
        }
        let Some(ray) = crate::commands::gate_handle_ray(actor, from.point(), contact, ready.profile.reach)
        else {
            return self.lost_stance(core, &copy.out_of_reach.message);
        };
        if action.stage == "working" && ready.target.value <= ready.profile.impact {
            let crate::assembly::Assembly::Boundary { parts, sections, gates, .. } = ready.target.component
            else { return Err(ExecutionError::Invariant); };
            core.journal.meters.charge(&[(WorkUnit::Candidates,
                (parts.len() + sections.len() + gates.len()) as u64)])?;
            let Some(failure) = impact::failure(core.state, &core.journal.material_gather, &ready.target, &self.budget)?
            else { self.fail(&copy.not_applicable.message)?; return self.drive(core, None); };
            self.impact_failure = Some(failure);
        }
        // Movement can turn the actor towards their route. At actual work
        // the chosen face is rechecked from the eyes and hand, with the same
        // obstruction geometry as ordinary contact.
        let body = actor.body_profile();
        let eye = Point { y: from.y + body.eye_height, ..from.point() };
        let mut storage = self.budget.reserve(
            size_of::<GeometryQueries>() + 2 * size_of::<SightRay>() + size_of::<StandingQuery>()
                + from.surface_id.len() + body.id.len()
                + self.impact_failure.as_ref().map_or(0, |failure| failure._funding.bytes()),
        )?;
        let mut geometry = GeometryQueries::new(self.binding);
        geometry.standing.push(StandingQuery { point: from, body: body.into_owned() });
        geometry.sight.push(SightRay { from: eye, to: contact });
        geometry.movement_rays.push(ray);
        if let Some(failure) = &self.impact_failure {
            geometry.solid_spaces.push(failure.solid.clone());
        }
        storage.resize(geometry.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        self.binding.serial = core.journal.next_provider_serial()?;
        self.binding.geometry_revision = core.state.geometry_revision();
        geometry.binding = self.binding;
        self.queries = Some((geometry, storage));
        self.phase = Phase::ImpactWork;
        Ok(Progress::Geometry)
    }

    pub(super) fn finish_impact_geometry(
        &mut self, core: &mut CoreMutation<'_>, answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        let installed = core.state.installed.clone();
        if answer.standing != [true] || answer.sight != [true]
            || answer.movement_rays.len() != 1 || answer.movement_rays[0].is_some()
            || answer.solid_spaces.contains(&false)
        {
            self.impact_failure = None;
            if !answer.solid_spaces.contains(&false) {
                return self.lost_stance(core, &installed.ordinary_actions.value().out_of_reach.message);
            }
            self.fail(&installed.ordinary_actions.value().out_of_reach.message)?;
            return self.drive(core, None);
        }
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (_, action) = bound(core, &self.actor_id, id, self.physical_life)?;
        if action.stage == "approaching" {
            self.impact_failure = None;
            return self.start_contact_work(core);
        }
        if !core.physical().advance_timed_work(&self.actor_id, id, self.seconds, installed.time_epsilon)? {
            return Err(ExecutionError::Invariant);
        }
        let result = core.finish_structural_impact(&self.actor_id, id, self.impact_failure.take(), &self.budget)?;
        self.binding.geometry_revision = core.state.geometry_revision();
        let event = core.stage_event(EventEmissionIntent {
            event_type: "structure-struck".into(),
            text: impact_narration(&self.actor_id, &result.clause),
            audience: AudienceSelection::Physical,
            source_id: Some(self.actor_id.clone()),
            target_id: Some(result.root.clone()),
            data: None,
            scope: EventScope::External,
            origin: Some(result.location),
            exposure: None,
        })?;
        self.impact_completion = Some(result);
        self.reserve(event.id.len())?;
        self.event = Some(event.id.clone());
        self.after_event = Phase::ImpactDetail;
        Ok(Progress::Occurrence(event))
    }

    pub(super) fn emit_impact_detail(&mut self, core: &mut CoreMutation<'_>) -> Result<Progress, ExecutionError> {
        let result = self.impact_completion.take().ok_or(ExecutionError::Invariant)?;
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let _event = self.budget.reserve(1024 + 4 * (id.len() + result.part.len()
            + result.definition.len() + result.clause.len() + self.actor_id.len()))?;
        let event = core.stage_event(EventEmissionIntent {
            event_type: "structure-impact-detail".into(),
            text: impact_narration(&self.actor_id, &result.clause),
            audience: AudienceSelection::Explicit(vec![self.actor_id.clone()]),
            source_id: Some(self.actor_id.clone()),
            // The assembly is the observed world subject. Keep the exact
            // attached material in the acting person's private receipt.
            target_id: Some(result.root),
            data: Some(indexmap::IndexMap::from([
                ("actionId".into(), EventScalar::Text(id.into())),
                ("itemId".into(), EventScalar::Text(result.part.as_str().into())),
                ("integrityDefinition".into(), EventScalar::Text(result.definition.into())),
                ("integrityBefore".into(), EventScalar::Number(result.before)),
                ("integrityAfter".into(), EventScalar::Number(result.after)),
                ("actualLoss".into(), EventScalar::Number(result.before - result.after)),
            ])),
            scope: EventScope::Private,
            origin: Some(result.location),
            exposure: None,
        })?;
        let mut outcome = core.state.installed.ordinary_actions.value().movement_completed.outcome(true);
        outcome.code = "structural-impact".into();
        outcome.message = result.label.into();
        outcome.item_id = Some(result.part);
        if !result.outputs.is_empty() {
            outcome.outputs = Some(result.outputs);
        }
        self._reservation.merge(result._funding)?;
        self.production_result = Some(outcome);
        self.reserve(event.id.len())?;
        self.event = Some(event.id.clone());
        self.after_event = Phase::Finish;
        Ok(Progress::Occurrence(event))
    }
}

fn impact_narration(actor: &str, clause: &str) -> EmissionText {
    EmissionText::Narration(Narration {
        parts: vec![
            NarrationPart::Participant { entity_id: actor.into(), role: PersonRole::Subject, article: None },
            NarrationPart::Literal(format!(" {clause}.").into()),
        ],
    })
}
