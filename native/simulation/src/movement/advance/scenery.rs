//! Work on a tree, a stump or a rock, one short step at a time.
//!
//! - Progress lives on the object. Each step reads what is left, so helpers speed each
//!   other up and nobody finishes it twice.
//! - The last cut is checked before it is credited. A held cut therefore leaves the
//!   object short of done, and the next order can finish it.
//! - Only arrival and the last cut ask geometry. Steps in between only count time.
//! docs/projects/destructible-environment-tech-design.md#the-work
use super::*;
use crate::{
    events::{AudienceSelection, EmissionText, EventEmissionIntent, EventScope},
    geometry::StandingQuery,
    host::retained_size::HeapBytes,
    narration::Narration,
    reception::EventScalar,
    scenery::{self, Manner},
};
use indexmap::IndexMap;

impl MoveAdvanceCursor {
    pub(super) fn advance_scenery(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<Progress, ExecutionError> {
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (_, action) = bound(core, &self.actor_id, id, self.physical_life)?;
        let binding = action.scenery_work.as_deref().ok_or(ExecutionError::Invariant)?;
        let installed = core.state.installed.clone();
        let rules = scenery::rules(&installed).ok_or(ExecutionError::Invariant)?;
        let work = rules.kind(&binding.kind).and_then(|(_, kind)| kind.work.as_ref())
            .ok_or(ExecutionError::Invariant)?;
        let object = scenery::object(&installed, &core.state.physical, &binding.target)
            .ok_or(ExecutionError::Invariant)?;
        if object.kind_id != binding.kind || object.falling() {
            self.fail(&work.finished)?;
            return self.drive(core, None);
        }
        let Some(speed) = scenery::speed(core.state, &self.actor_id, work, binding.manner)? else {
            self.fail(&work.needs)?;
            return self.drive(core, None);
        };
        let earned = self.seconds * self.work_rate;
        let left = object.seconds_left(work, speed) - earned;
        if left <= installed.time_epsilon {
            return self.check_scenery(core);
        }
        // Steady work ends with the object. A swing ends with its own stroke.
        let left = match binding.manner {
            Manner::Swing => (action.remaining_seconds - earned).max(0.0),
            Manner::Steady | Manner::Anyway => left,
        };
        core.credit_scenery(&object.original.id, earned * speed)?;
        core.physical().set_timed_work(&self.actor_id, id, left)?;
        if left <= installed.time_epsilon {
            self.production_result = Some(rules.swung.outcome(true));
            self.phase = Phase::Finish;
            return self.drive(core, None);
        }
        self.phase = Phase::Done;
        Ok(Progress::Complete)
    }

    /// Arrival asks whether this is still a good place to stand. The last cut also asks
    /// who is where the object will land.
    pub(super) fn check_scenery(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<Progress, ExecutionError> {
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (actor, action) = bound(core, &self.actor_id, id, self.physical_life)?;
        let binding = action.scenery_work.as_deref().ok_or(ExecutionError::Invariant)?;
        let installed = core.state.installed.clone();
        let rules = scenery::rules(&installed).ok_or(ExecutionError::Invariant)?;
        let work = rules.kind(&binding.kind).and_then(|(_, kind)| kind.work.as_ref())
            .ok_or(ExecutionError::Invariant)?;
        let object = scenery::object(&installed, &core.state.physical, &binding.target)
            .ok_or(ExecutionError::Invariant)?;
        if object.kind_id != binding.kind || object.falling() {
            self.fail(&work.finished)?;
            return self.drive(core, None);
        }
        let stance = action.destination.as_ref().ok_or(ExecutionError::Invariant)?.physical();
        let contact = binding.point.ok_or(ExecutionError::Invariant)?;
        let unreachable = &rules.refusals.unreachable.message;
        let Some(from) = actor.supported_position().filter(|from| {
            from.surface_id == stance.surface_id
                && crate::spatial::distance(from.point(), stance.point())
                    <= installed.movement_settings.arrival_tolerance
        }) else {
            return self.lost_stance(core, unreachable);
        };
        let Some(ray) = crate::commands::gate_handle_ray(
            actor, from.point(), contact, installed.movement.interaction_radius(),
        ) else {
            return self.lost_stance(core, unreachable);
        };
        let mut query = GeometryQueries::new(self.binding);
        query.movement_rays.push(ray);
        if action.stage == "working"
            && let Some(falls) = &work.falls
        {
            // The place chosen for the work decides the fall, not a step beside it.
            let strip = object.strip(falls, stance.point());
            if binding.manner == Manner::Steady
                && strip.hits_building(&installed, &core.state.physical)?
            {
                self.fail(&rules.refusals.building.message)?;
                return self.drive(core, None);
            }
            if binding.manner != Manner::Swing {
                query.sight =
                    strip.people(&installed, &core.state.physical, actor, from.point())?;
            }
        }
        query.standing.push(StandingQuery { point: from, body: actor.body_profile().into_owned() });
        let storage = self.budget.reserve(query.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        self.binding.serial = core.journal.next_provider_serial()?;
        self.binding.geometry_revision = core.state.geometry_revision();
        query.binding = self.binding;
        self.queries = Some((query, storage));
        self.phase = Phase::SceneryWork;
        Ok(Progress::Geometry)
    }

    pub(super) fn finish_scenery_geometry(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (_, action) = bound(core, &self.actor_id, id, self.physical_life)?;
        let binding = action.scenery_work.as_deref().ok_or(ExecutionError::Invariant)?;
        let installed = core.state.installed.clone();
        let rules = scenery::rules(&installed).ok_or(ExecutionError::Invariant)?;
        if answer.standing != [true] || answer.movement_rays.len() != 1
            || answer.movement_rays[0].is_some()
        {
            return self.lost_stance(core, &rules.refusals.unreachable.message);
        }
        if answer.sight.contains(&true) {
            self.fail(&rules.refusals.person.message)?;
            return self.drive(core, None);
        }
        if action.stage == "approaching" {
            return self.start_contact_work(core);
        }
        let (_, kind) = rules
            .kind(&binding.kind)
            .ok_or(ExecutionError::Invariant)?;
        let work = kind.work.as_ref().ok_or(ExecutionError::Invariant)?;
        let destination = action
            .destination
            .as_ref()
            .ok_or(ExecutionError::Invariant)?
            .physical()
            .clone();
        let from = destination.point();
        let (event_type, text) = match &work.falls {
            Some(falls) => (&rules.events.cracked, format!(" {} {}", work.done, falls.cracks)),
            None => (&rules.events.worked, format!(" {}", work.done)),
        };
        let label: crate::text::JsText = kind.name.as_str().into();
        let label = label.slice(0..label.units_len().min(120));
        let _temporary = self.budget.reserve(
            2 * (binding.target.len() + event_type.len() + id.len() + self.actor_id.len() + text.len())
                + destination.surface_id.len()
                + label.storage_bytes()
                + 120 * 16
                + 512,
        )?;
        let (target, id) = (binding.target.clone(), id.to_owned());
        core.physical().set_timed_work(&self.actor_id, &id, 0.0)?;
        if work.falls.is_some() {
            core.start_scenery_fall(&target, &self.actor_id, from)?;
        } else {
            if !work.products.is_empty() {
                core.physical().remember_scenery_sighting(
                    &self.actor_id,
                    &target,
                    destination,
                    label,
                    installed.agency_limits.places,
                )?;
            }
            core.settle_scenery(&target)?;
            // Clearing or adding a solid scenery barrier replaces the scene cut used by this continuation.
            self.binding.geometry_revision = core.state.geometry_revision();
        }
        let event = core.stage_event(EventEmissionIntent {
            event_type: event_type.clone(),
            text: EmissionText::Narration(Narration {
                parts: vec![
                    NarrationPart::Participant {
                        entity_id: self.actor_id.clone(),
                        role: PersonRole::Subject,
                        article: None,
                    },
                    NarrationPart::Literal(text.as_str().into()),
                ],
            }),
            audience: AudienceSelection::Physical,
            source_id: Some(self.actor_id.clone()),
            target_id: None,
            data: Some(IndexMap::from([
                ("actionId".into(), EventScalar::Text(id.as_str().into())),
                ("sceneryId".into(), EventScalar::Text(target.as_str().into())),
            ])),
            scope: EventScope::External,
            origin: None,
            exposure: None,
        })?;
        let mut result = installed.ordinary_actions.value().movement_completed.outcome(true);
        result.code = event_type.clone();
        result.message = work.done.as_str().into();
        self.production_result = Some(result);
        self.reserve(event.id.len())?;
        self.event = Some(event.id.clone());
        self.after_event = Phase::Finish;
        Ok(Progress::Occurrence(event))
    }
}
