//! Wild animals keep away from people. An animal at peace looks around only
//! while somebody its profile is wary of is close, so a world with nobody near
//! pays one small body lookup. Seeing that body starts the ordinary alarm.
//! Which animals are wary, of whom and how far, belongs to the world's profile:
//! docs/worlds/base/animal-responses.md#people-coming-near
use super::*;
use crate::native_controller::territorial::Mode;
use crate::simulation::PhysicalState;
use crate::state::Entity;
use std::mem::size_of;

/// The rule that applies to this animal now. A hunt, a meal or a resting place
/// being defended, and an alarm already running, each keep their own owner.
fn rule<'a>(installed: &'a InstalledWorld, animal: &Entity) -> Option<&'a WarinessPolicy> {
    let actor = animal.actor.as_ref()?;
    let state = animal.animal.as_ref()?;
    let hunting = state
        .foraging
        .as_ref()
        .and_then(|foraging| foraging.work.as_ref())
        .is_some_and(|work| work.kind == ForagingWorkKind::Hunt);
    let defending = animal.threat.as_ref().is_some_and(|threat| {
        threat.progress.mode != Mode::Idle || threat.use_current_place(animal)
    });
    if !actor.alive
        || actor.incapacitated
        || actor.controller != "native"
        || state.episode.is_some()
        || hunting
        || defending
    {
        return None;
    }
    selected_profile(installed, state).ok()?.wariness.as_ref()
}

fn near(rule: &WarinessPolicy, animal: &Entity, source: &Entity) -> bool {
    let (Some(at), Some(from)) = (animal.world_position(), source.world_position()) else {
        return false;
    };
    let extent = |entity: &Entity| {
        let body = entity.body_profile();
        crate::spatial::Extent {
            radius: body.radius,
            height: body.height,
        }
    };
    source.id != animal.id
        && source.actively_participates()
        && source.actor.as_ref().is_some_and(|actor| {
            actor.alive
                && !actor.incapacitated
                && actor
                    .body
                    .as_ref()
                    .is_some_and(|body| rule.body_plans.contains(&body.plan))
        })
        && crate::spatial::body_surface_distance(at, extent(animal), from, extent(source))
            <= rule.distance
}

/// Covers every body whose surface can be within the rule's distance.
fn reach(physical: &PhysicalState, rule: &WarinessPolicy, animal: &Entity) -> f64 {
    rule.distance + animal.body_profile().radius + physical.bodies.maximum_extent()
}

pub(crate) fn someone_near(
    physical: &PhysicalState,
    installed: &InstalledWorld,
    animal: &Entity,
) -> bool {
    let (Some(rule), Some(at)) = (rule(installed, animal), animal.world_position()) else {
        return false;
    };
    physical
        .bodies
        .any_body(at, reach(physical, rule, animal), |handle| {
            physical
                .entities
                .resolve(handle)
                .is_some_and(|source| near(rule, animal, source))
        })
}

/// Everyone close enough to matter. Being near isn't being seen: the caller
/// still tests the animal's own sight of each one.
pub(crate) fn people_near<'a>(
    physical: &'a PhysicalState,
    installed: &InstalledWorld,
    animal: &Entity,
) -> Vec<&'a str> {
    let (Some(rule), Some(at)) = (rule(installed, animal), animal.world_position()) else {
        return Vec::new();
    };
    physical
        .bodies
        .candidates(at, reach(physical, rule, animal))
        .into_iter()
        .filter(|(id, _)| {
            physical
                .entities
                .get(id)
                .is_some_and(|source| near(rule, animal, source))
        })
        .map(|(id, _)| id)
        .collect()
}

/// Start the ordinary alarm from the people this animal has just seen.
pub(crate) fn alarm(
    mutation: &mut PhysicalMutation<'_>,
    actor: &str,
    seen: &[String],
) -> Result<(), ExecutionError> {
    let now = mutation.state.header.sim_time;
    let mut dangers = Vec::with_capacity(seen.len());
    for id in seen {
        let source = mutation
            .state
            .entities
            .get(id)
            .ok_or(ExecutionError::MissingEntity)?;
        let life = source.physical_life().unwrap_or(0);
        let extent = source.body_profile();
        dangers.push((
            body_danger_key(id, life).map_err(|_| ExecutionError::Invariant)?,
            NativeDanger::Body {
                source_id: id.clone(),
                physical_life: life,
                point: source
                    .world_position()
                    .ok_or(ExecutionError::InvalidPosition)?,
                extent: DangerExtent {
                    radius: extent.radius,
                    height: extent.height,
                },
                observed_at: now,
                visible: true,
                inside_avoidance: None,
                lost_at: None,
            },
        ));
    }
    mutation.reserve_response_growth(
        dangers
            .iter()
            .map(|(key, _)| size_of::<(String, NativeDanger)>() * 4 + 2 * key.len())
            .sum(),
    )?;
    let cause = mutation.allocate("approach")?.id;
    begin_alarm(mutation, actor, CauseKind::Approach, &cause, now)?;
    mutation
        .snapshot_episode(actor)?
        .as_mut()
        .ok_or(ExecutionError::Invariant)?
        .dangers
        .extend(dangers);
    mutation.behavior_changed(actor, false)
}
