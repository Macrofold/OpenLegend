//! Moments that scenery and supplies wait for: a tree lands or grows, a picked bush
//! gains a berry, a trunk rots away.
//!
//! Runs last at a boundary, so everyone's own work and care of that moment comes first.
//! Rows due at the same moment run in ID order, scenery before supplies.
use crate::{
    body::{BodyAnswer, BodyStep, HealthChangeCursor},
    events::{AudienceSelection, EmissionText, EventEmissionIntent, EventScope},
    execution::{CoreMutation, ExecutionError, StagedOccurrence},
    host::{ByteBudget, ByteReservation},
    scenery::{self, SceneryFalling, SceneryObject, Strip},
    state::Entity,
};
use std::mem::size_of;

pub(super) enum SceneryStep {
    Occurrence(StagedOccurrence),
    Personal,
    Complete,
}

struct Landing {
    id: String,
    /// Everyone in the strip at the moment it lands, with their share of the harm.
    hits: std::vec::IntoIter<(String, f64)>,
    cause: String,
    label: String,
    _custody: ByteReservation,
}

#[derive(Default)]
pub(super) struct DueScenery {
    landing: Option<Landing>,
    harm: Option<HealthChangeCursor>,
    event: Option<(String, ByteReservation)>,
}

impl DueScenery {
    pub(super) fn personal(
        &self,
    ) -> Result<&crate::activity::PendingActivityResult, ExecutionError> {
        self.harm.as_ref().ok_or(ExecutionError::Invariant)?.personal()
    }

    pub(super) fn step(
        &mut self,
        core: &mut CoreMutation<'_>,
        mut answer: Option<BodyAnswer>,
        budget: &ByteBudget,
    ) -> Result<SceneryStep, ExecutionError> {
        loop {
            if let Some(harm) = &mut self.harm {
                match harm.step(core, answer.take())? {
                    BodyStep::Occurrence(event) => return Ok(SceneryStep::Occurrence(event)),
                    BodyStep::Personal(_) => return Ok(SceneryStep::Personal),
                    BodyStep::Complete => self.harm = None,
                }
                continue;
            }
            match (self.event.take(), answer.take()) {
                (None, None) => (),
                (Some((id, _)), Some(BodyAnswer::Occurrence(done))) if done.event_id() == id => (),
                _ => return Err(ExecutionError::UnfinishedOccurrence),
            }
            if let Some(landing) = &mut self.landing {
                if let Some((actor, harm)) = landing.hits.next() {
                    let harm = crate::contact::armor::after_armor(
                        core.state, &actor, None, true, harm,
                    ).harm;
                    self.harm = Some(HealthChangeCursor::new(
                        core, &actor, -harm, &landing.cause, Some(&landing.label), None, budget,
                    )?.with_trauma());
                    continue;
                }
                core.settle_scenery(&landing.id)?;
                self.landing = None;
                continue;
            }
            let physical = &core.state.physical;
            let now = physical.header.sim_time;
            if let Some(change) = physical.scenery.next_due(now) {
                let _id = budget.reserve(change.id.len())?;
                let id = change.id.clone();
                if change.fall.is_some() {
                    let event = self.land(core, &id, budget)?;
                    return Ok(SceneryStep::Occurrence(event));
                }
                grow(core, &id)?;
            } else if let Some(clock) = physical.supply_clocks.next_due(now) {
                let _id = budget.reserve(clock.id.len())?;
                let id = clock.id.clone();
                core.advance_supply(&id)?;
            } else {
                return Ok(SceneryStep::Complete);
            }
        }
    }

    fn land(
        &mut self,
        core: &mut CoreMutation<'_>,
        id: &str,
        budget: &ByteBudget,
    ) -> Result<StagedOccurrence, ExecutionError> {
        let installed = core.state.installed.clone();
        let rules = scenery::rules(&installed).ok_or(ExecutionError::Invariant)?;
        let object @ SceneryObject { original, kind, change, .. } =
            scenery::object(&installed, &core.state.physical, id).ok_or(ExecutionError::Invariant)?;
        let falls = kind.work.as_ref().and_then(|work| work.falls.as_ref())
            .ok_or(ExecutionError::Invariant)?;
        let fall = change.and_then(|change| change.fall.as_ref()).ok_or(ExecutionError::Invariant)?;
        let hits = hits(core, falls, &object.strip(falls, fall.from))?;
        let custody = budget.reserve(
            hits.iter().map(|(id, _)| id.len() + size_of::<(String, f64)>()).sum::<usize>()
                + id.len() + falls.harm.len() + falls.lands.len() + 2 * rules.events.landed.len(),
        )?;
        self.landing = Some(Landing {
            id: id.into(),
            hits: hits.into_iter(),
            cause: rules.events.landed.clone(),
            label: falls.harm.clone(),
            _custody: custody,
        });
        let event = core.stage_event(EventEmissionIntent {
            event_type: rules.events.landed.clone(),
            text: EmissionText::Literal(falls.lands.as_str().into()),
            audience: AudienceSelection::Physical,
            source_id: None,
            target_id: None,
            data: None,
            scope: EventScope::External,
            origin: Some(original.position),
            exposure: None,
        })?;
        self.event = Some((event.id.clone(), budget.reserve(event.id.len())?));
        Ok(event)
    }
}

/// Each body takes the worst part that reaches it, once. A tree never takes a person's
/// last health, and someone already down takes none. Wildlife can die.
fn hits(
    core: &CoreMutation<'_>,
    falls: &SceneryFalling,
    strip: &Strip,
) -> Result<Vec<(String, f64)>, ExecutionError> {
    let state = &core.state;
    Ok(strip.bodies(&state.installed, &state.physical)?
        .filter_map(|(entity, touch)| {
            let trunk = if touch.trunk { falls.trunk_harm } else { 0.0 };
            let crown = if touch.crown { falls.crown_harm } else { 0.0 };
            let harm = trunk.max(crown).min(harm_limit(entity)?);
            (harm > 0.0).then(|| (entity.id.clone(), harm))
        })
        .collect())
}
fn harm_limit(entity: &Entity) -> Option<f64> {
    let actor = entity.actor.as_ref()
        .filter(|actor| actor.alive && !actor.incapacitated && entity.actively_participates())?;
    Some(if entity.animal.is_some() { actor.health } else { actor.health - 1.0 })
}

fn grow(core: &mut CoreMutation<'_>, id: &str) -> Result<(), ExecutionError> {
    let installed = core.state.installed.clone();
    let rules = scenery::rules(&installed).ok_or(ExecutionError::Invariant)?;
    let physical = &core.state.physical;
    let SceneryObject { original, kind, change, .. } =
        scenery::object(&installed, physical, id).ok_or(ExecutionError::Invariant)?;
    let growth = kind.grows.as_ref().ok_or(ExecutionError::Invariant)?;
    if scenery::crowded(&installed, physical, rules, original.position) {
        let mut waiting = change.cloned().ok_or(ExecutionError::Invariant)?;
        waiting.next_at = Some(physical.header.sim_time + rules.wait_seconds);
        return core.set_scenery(waiting);
    }
    core.turn_scenery(id, &growth.into)
}
