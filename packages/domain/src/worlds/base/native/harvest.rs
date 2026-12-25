//! The bundled world's food preparation uses the same physical possessions,
//! tool property, remains and work duration exposed by the authored action.
use crate::{
    execution::{CoreMutation, ExecutionError},
    simulation::SimulationState,
    state::Entity,
    text::{JsText, TextRef, substitute_fields},
    work::WorkUnit,
};

pub(crate) const LABEL: &str = "Harvest animal remains";
pub(crate) const DESCRIPTION: &str = "Use a cutting point to collect the remaining materials.";
pub(crate) const UNAVAILABLE: &str = "There are no unharvested remains there.";
pub(crate) const MISSING_TOOL: &str = "A cutting point is needed to prepare the remains.";
pub(crate) const STARTED: &str = "began harvesting the remains.";
pub(crate) const COMPLETED: &str = "harvested meat and bone from the remains.";
pub(crate) const FAILED: &str =
    "The remains were already harvested or the cutting tool is missing.";

const CHOICE: &str =
    "Harvest {yields} from {remains}, using a cutting tool you carry. It takes {time}.";

/// A resident's harvesting choice. It names what these remains give, so meat
/// can be weighed as a step toward food without claiming it is edible raw.
/// docs/worlds/base/survival.md#choosing-a-complete-meal
pub(crate) fn choice<'a>(
    yields: impl IntoIterator<Item = (u64, &'a JsText)>,
    remains: &JsText,
    work_seconds: f64,
) -> JsText {
    let mut items = JsText::from("");
    for (quantity, name) in yields {
        if !items.is_empty() {
            items.push_str(", ");
        }
        items.push_str(&format!("{quantity} × "));
        items.push_text(name);
    }
    let time = crate::worlds::base_gathering::work_time(work_seconds);
    substitute_fields(
        CHOICE,
        &[
            ("yields", TextRef::Text(&items)),
            ("remains", TextRef::Text(remains)),
            ("time", TextRef::Unicode(&time)),
        ],
    )
}

/// Keep the action discoverable on remains that had a yield, including after
/// the stock spoils. The current harvest gate owns whether they still yield.
pub(crate) fn applies(target: &Entity) -> bool {
    target.remains.as_ref().is_some_and(|remains| {
        !remains.yields.is_empty()
            || target
                .actor
                .as_ref()
                .and_then(|actor| actor.body.as_ref())
                .is_some_and(|body| !body.harvest_yield.is_empty())
    })
}

pub(crate) fn fresh(target: &Entity) -> bool {
    target
        .remains
        .as_ref()
        .is_some_and(|r| r.phase == "fresh" && !r.harvested && !r.yields.is_empty())
}
pub(crate) fn can_cut(core: &mut CoreMutation<'_>, actor: &str) -> Result<bool, ExecutionError> {
    has_cutting_point(&core.state, actor, || {
        core.journal.meters.charge(&[(WorkUnit::Candidates, 1)])?;
        Ok(())
    })
}

/// Stop at the first suitable possession. Execution charges each visited lot
/// to its work allowance; a read can reuse the answer for all remains shown.
pub(crate) fn has_cutting_point(
    state: &SimulationState,
    actor: &str,
    mut visit_lot: impl FnMut() -> Result<(), ExecutionError>,
) -> Result<bool, ExecutionError> {
    state
        .inventory
        .visit_owned_until(&state.physical.entities, actor, actor, &mut |entity, _| {
            visit_lot()?;
            Ok(entity
                .item
                .as_ref()
                .and_then(|lot| state.installed.retained.items.get(&lot.definition_pin.id))
                .is_some_and(|definition| {
                    definition
                        .properties
                        .iter()
                        .any(|property| property == "point")
                }))
        })
}
