//! Ordinary harvest choice for the selected observed remains.
use super::*;
use openlegend_simulation::runtime::RuntimeHarvestOffer;
use resources::{Batch, Choice, Command, Intent};

pub(super) fn render(
    target: &str,
    offer: RuntimeHarvestOffer<'_>,
    controlling: bool,
    budget: &ByteBudget,
) -> Result<Bytes, RuntimeError> {
    choices(target, &offer, controlling, budget)?.render(offer.sequence, budget)
}

pub(super) fn choices(
    target: &str,
    offer: &RuntimeHarvestOffer<'_>,
    controlling: bool,
    budget: &ByteBudget,
) -> Result<Batch, RuntimeError> {
    let mut batch = Batch::prepare(offer.label, 1, bytes(target, offer, controlling)?, budget)?;
    batch.choices.push(row(target, offer, controlling));
    Ok(batch)
}

pub(super) fn bytes(
    target: &str,
    offer: &RuntimeHarvestOffer<'_>,
    controlling: bool,
) -> Result<usize, CapacityError> {
    target
        .len()
        .checked_mul(3)
        .and_then(|n| n.checked_add(offer.label.len().checked_mul(7)?))
        .and_then(|n| n.checked_add(offer.description.len().checked_mul(2)?))
        .and_then(|n| {
            n.checked_add(
                reason(offer, controlling)
                    .map_or(0, str::len)
                    .checked_mul(2)?,
            )
        })
        .and_then(|n| n.checked_add("harvest-".len()))
        .ok_or(CapacityError)
}

fn reason<'a>(offer: &RuntimeHarvestOffer<'a>, controlling: bool) -> Option<&'a str> {
    if controlling {
        offer.reason
    } else {
        Some(TAKE_CONTROL)
    }
}

pub(super) fn row(target: &str, offer: &RuntimeHarvestOffer<'_>, controlling: bool) -> Choice {
    let reason = reason(offer, controlling);
    Choice {
        id: format!("harvest-{target}"),
        label: offer.label.into(),
        category: offer.label.to_owned(),
        description: offer.description.into(),
        keywords: [offer.label.into(), JsText::default()],
        target_id: target.to_owned(),
        item_id: None,
        pickup_limit: None,
        enabled: reason.is_none(),
        reason: reason.map(JsText::from),
        facts: None,
        intent: Intent::Command {
            command: Command {
                kind: "harvest",
                target_id: target.to_owned(),
                item_id: None,
                ammunition_id: None,
            },
        },
    }
}
