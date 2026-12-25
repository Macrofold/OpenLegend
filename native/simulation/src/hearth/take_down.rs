//! Taking a piece down is a harvest whose stock is what it was built from. Only its
//! builder may take a workshop piece, and never while someone works there. Anyone may
//! take a wall section, so that no wall can shut people in or out, and the choice says
//! when it is someone else's. A fire ring has no take-down time, so it stays.
use super::{Definition, STATION_LEVEL_METRES, messages};
use crate::narration::{NameArticle, name_phrase};
use crate::simulation::SimulationState;
use crate::state::{Entity, Named};
use crate::text::{JsText, substitute_fields};
use serde::Deserialize;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Copy {
    label: String,
    description: String,
    others_label: String,
    others_description: String,
    started: String,
    completed: String,
    not_builder: String,
    in_use: String,
    lost: String,
}

/// What the choice says to this person.
pub(crate) fn choice<'a>(actor: &str, target: &Entity) -> (&'a str, &'a str) {
    let copy = &messages().take_down;
    let others = target.kind == super::WALL
        && target.hearth.as_ref().is_some_and(|placed| placed.actor_id != actor);
    if others {
        (&copy.others_label, &copy.others_description)
    } else {
        (&copy.label, &copy.description)
    }
}

/// The definition of a placed piece that can be taken down, with its time.
pub(crate) fn piece<'a>(state: &'a SimulationState, target: &Entity) -> Option<(&'a Definition, f64)> {
    let placed = target.hearth.as_ref()?;
    let definition = &state.installed.retained.hearths.get(&placed.definition.id)?.definition;
    Some((definition, definition.take_down_seconds?))
}

/// Someone else took it, or the worker can't see it any more.
pub(crate) fn lost() -> &'static str {
    &messages().take_down.lost
}

/// Why this person can't take it down now, or nothing.
pub(crate) fn problem(
    state: &SimulationState,
    actor: &str,
    target: &Entity,
    definition: &Definition,
) -> Option<&'static str> {
    let copy = &messages().take_down;
    if definition.wall.is_some() {
        return None;
    }
    if target.hearth.as_ref().is_none_or(|placed| placed.actor_id != actor) {
        return Some(&copy.not_builder);
    }
    let (station, at) = (definition.station.as_ref()?, target.world_position()?);
    let reach = definition.radius_metres + station.reach_metres;
    let physical = &state.physical;
    physical.bodies.any_body(at, reach, |handle| {
        physical.entities.resolve(handle).is_some_and(|person| {
            person.id != actor && person.world_position().is_some_and(|feet| {
                (feet.x - at.x).hypot(feet.z - at.z) <= reach
                    && (feet.y - at.y).abs() <= STATION_LEVEL_METRES
            }) && person.actor.as_ref()
                .and_then(|actor| actor.action.as_ref())
                .and_then(|action| crate::manufacturing::current(&state.installed.retained, action))
                .is_some_and(|method| method.station.as_ref() == Some(&station.kind))
        })
    }).then_some(copy.in_use.as_str())
}

pub(crate) fn started(definition: &Definition) -> JsText {
    told(&messages().take_down.started, definition)
}

pub(crate) fn completed(definition: &Definition) -> JsText {
    told(&messages().take_down.completed, definition)
}

fn told(template: &str, definition: &Definition) -> JsText {
    let named = Named {
        name: definition.name.clone(),
        name_form: None,
        indefinite_article: None,
    };
    let piece = name_phrase(&named, NameArticle::Indefinite, false);
    substitute_fields(template, &[("piece", (&piece).into())])
}
