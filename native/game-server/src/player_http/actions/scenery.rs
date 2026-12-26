//! The choices for one selected tree, stump or rock.
use super::*;
use openlegend_simulation::{SceneryManner, runtime::RuntimeSceneryOffer};
use resources::{Batch, Choice, Intent};

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Command {
    #[serde(rename = "type")]
    kind: &'static str,
    target_id: String,
    manner: SceneryManner,
}

pub(super) fn render(
    target: &str,
    offer: &RuntimeSceneryOffer<'_>,
    controlling: bool,
    budget: &ByteBudget,
) -> Result<Bytes, RuntimeError> {
    let blocked = (!controlling).then_some(TAKE_CONTROL);
    let ordinary = (offer.label, offer.description, blocked.or(offer.reason), SceneryManner::Steady);
    let anyway = offer.anyway.map(|(label, description)| (label, description, blocked, SceneryManner::Anyway));
    let text = [Some(ordinary), anyway].into_iter().flatten().map(|(label, description, reason, _)| {
        256 + 3 * target.len() + offer.category.len()
            + 2 * (label.len() + description.len() + reason.map_or(0, str::len))
    }).sum();
    let mut batch = Batch::prepare(offer.category, 2, text, budget)?;
    for (label, description, reason, manner) in [Some(ordinary), anyway].into_iter().flatten() {
        batch.choices.push(Choice {
            id: format!("work-scenery-{}{target}", if manner == SceneryManner::Anyway { "anyway-" } else { "" }),
            label: label.into(),
            category: offer.category.to_owned(),
            description: description.into(),
            keywords: [label.into(), JsText::default()],
            target_id: target.to_owned(),
            item_id: None,
            pickup_limit: None,
            enabled: reason.is_none(),
            reason: reason.map(JsText::from),
            facts: offer.seconds
                .map(|seconds| [openlegend_simulation::worlds::activity_display::time_fact(seconds)]),
            intent: Intent::Scenery {
                command: Command { kind: "work-scenery", target_id: target.to_owned(), manner },
            },
        });
    }
    batch.render(offer.sequence, budget)
}
