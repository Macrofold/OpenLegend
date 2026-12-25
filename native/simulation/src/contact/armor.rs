//! General armor. A worn piece takes a fixed amount off each blow to the body
//! parts it covers, and some of every blow gets through. It runs after a shield
//! guard and before the injury is worked out, for blows, arrows and falling
//! trees alike. Being worn is all that counts: armor has no state of its own.
use crate::host::retained_size::heap_record;
use crate::simulation::SimulationState;
use crate::text::JsText;
use serde::{Deserialize, Serialize};

/// How this world's armor treats every blow.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ArmorRules {
    /// The least part of a blow that reaches the body, so nobody is untouchable.
    least_through: f64,
    /// Part of its usual protection that armor keeps against a blunt blow.
    blunt_stopped: f64,
}
heap_record!(ArmorRules {});

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Armor {
    /// Body regions, by the names that a fitted body gives them.
    covers: Vec<String>,
    /// Taken off each blow that lands on one of them.
    stops: f64,
    /// Part of the whole body it covers, for a blow with no exact place.
    share: f64,
}
heap_record!(Armor { covers });

impl Armor {
    pub(crate) fn valid(&self) -> bool {
        !self.covers.is_empty()
            && self.covers.iter().all(|region| crate::values::is_safe_record_id(region))
            && self.stops.is_finite()
            && self.stops > 0.0
            && self.share > 0.0
            && self.share <= 1.0
    }
}

pub(crate) struct Softened {
    pub harm: f64,
    pub stopped: f64,
    /// For the person who was hit: "Your steel helm took 4.5 of 12."
    pub note: Option<JsText>,
}

/// What is left of a blow after the target's worn armor.
pub(crate) fn after_armor(
    state: &SimulationState,
    target: &str,
    region: Option<&str>,
    blunt: bool,
    harm: f64,
) -> Softened {
    let unprotected = Softened { harm, stopped: 0.0, note: None };
    let Some(rules) = state.installed.body_policy.as_ref()
        .and_then(|policy| policy.value().combat.as_ref()?.armor.as_ref())
    else {
        return unprotected;
    };
    let items = &state.installed.retained.items;
    let mut stops = 0.0;
    let mut piece = None;
    for worn in state.inventory.children(&state.physical.entities, target, true) {
        let Some((definition, armor)) = worn.item.as_ref()
            .and_then(|lot| items.get(&lot.definition_pin.id))
            .and_then(|definition| Some((definition, definition.armor.as_ref()?)))
        else {
            continue;
        };
        match region {
            Some(region) if armor.stops > stops && armor.covers.iter().any(|part| part == region) => {
                stops = armor.stops;
                piece = Some(&definition.named.name);
            }
            Some(_) => {}
            None => stops += armor.stops * armor.share,
        }
    }
    if blunt {
        stops *= rules.blunt_stopped;
    }
    let left = (harm - stops).max(harm * rules.least_through).min(harm);
    let stopped = harm - left;
    let note = (stopped > 0.0).then(|| {
        let shown = |amount: f64| (amount * 10.0).round() / 10.0;
        let mut text: JsText = "Your ".into();
        match piece {
            Some(name) => text.push_text(&name.first_case(false)),
            None => text.push_str("armor"),
        }
        text.push_str(&format!(" took {} of {}.", shown(stopped), shown(harm)));
        text
    });
    Softened { harm: left, stopped, note }
}
