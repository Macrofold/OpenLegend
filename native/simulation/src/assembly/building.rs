//! A drawn building. It saves the plan someone drew and the real items fitted
//! so far. `layout` derives every place, size, support and step from the plan,
//! so collision, rain, saved checks and the picture on screen cannot disagree.
//! docs/projects/construction-tech-design.md#the-idea-in-one-paragraph
use super::*;
use crate::state::Point;

mod layout;
mod plan;
pub(crate) mod prepare;
mod rules;
mod solids;
pub(crate) use layout::{Contact, PlanProblem, Readiness, Slot, StepKind, layout};
pub use plan::{DrawnPlan, Opening, OpeningKind, Ridge, Roof, Wall};
pub use layout::{Along, BuildingRole, PartFrame};
pub(crate) use rules::{BuildingRules, Sizes};
pub(crate) use solids::{pieces, roof_panel, solid};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct BuildingPart {
    pub item_id: String,
    pub role: BuildingRole,
    pub slot: String,
}
heap_record!(BuildingPart { item_id, slot });

/// The slots that already hold a real item.
pub(crate) fn fitted(parts: &IndexMap<String, BuildingPart>) -> std::collections::BTreeSet<&str> {
    parts.values().map(|part| part.slot.as_str()).collect()
}

/// Every fitted part must stand in a slot of the saved plan. Installed items
/// keep their own position, which must match the one the plan gives.
pub(super) fn valid_parts(
    plan: &DrawnPlan,
    parts: &IndexMap<String, BuildingPart>,
    rules: &BuildingRules,
    installed: impl Fn(&str) -> Option<Point>,
) -> bool {
    let Ok(layout) = layout(plan, rules) else {
        return false;
    };
    parts.len() == fitted(parts).len()
        && parts.iter().all(|(id, part)| {
            *id == part.item_id
                && layout.slots.get(&part.slot).is_some_and(|slot| {
                    slot.role == part.role && installed(id) == Some(slot.frame.at)
                })
        })
}
