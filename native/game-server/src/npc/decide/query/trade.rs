//! Read a trade request from the announced references. A full reviewed basket
//! receives an ordinary action alias, or the entire request is unavailable.
use super::*;
use openlegend_simulation::runtime::{NpcTradeSelection, RuntimeNpcTradeDraft};

pub(super) struct TradeBasket {
    pub(super) draft: Option<RuntimeNpcTradeDraft>,
}

impl Serialize for TradeBasket {
    fn serialize<S: serde::Serializer>(&self, out: S) -> Result<S::Ok, S::Error> {
        use serde::ser::SerializeStruct;
        let mut object = out.serialize_struct("TradeBasket", if self.draft.is_some() { 3 } else { 1 })?;
        if let Some(draft) = &self.draft {
            object.serialize_field("status", "ready")?;
            object.serialize_field("actionId", draft.action_id())?;
            object.serialize_field("terms", &draft.terms())?;
        } else {
            object.serialize_field("status", "unavailable")?;
        }
        object.end()
    }
}

pub(super) fn answer(
    query: &SqlCell,
    index: usize,
    binding: &RuntimeNpcBindingRequest,
    original: &RuntimeNpcRead,
    current: &RuntimeNpcRead,
    visits: &mut u64,
    budget: &ByteBudget,
) -> Result<TradeBasket, CallFailure> {
    let give = query.get("give").and_then(SqlCell::as_array).ok_or(CallFailure::Invalid)?;
    let receive = query.get("receive").and_then(SqlCell::as_array).ok_or(CallFailure::Invalid)?;
    let partner = query.get("partner").and_then(SqlCell::as_str).ok_or(CallFailure::Invalid)?;
    let count = give.len().checked_add(receive.len()).ok_or(CallFailure::Invalid)?;
    if count > openlegend_simulation::handover::trade_lot_limit() || count as u64 > *visits {
        return Ok(TradeBasket { draft: None });
    }
    *visits -= count as u64;
    let _workspace = budget.reserve(count * size_of::<NpcTradeSelection>() + 32)
        .map_err(super::super::response_capacity)?;
    let select = |lines: &[SqlCell]| lines.iter().map(|line| {
        let index = line.get("line").and_then(SqlCell::as_u64).ok_or(CallFailure::Invalid)?;
        Ok(NpcTradeSelection {
            line: usize::try_from(index).map_err(|_| CallFailure::Invalid)?,
            quantity: line.get("quantity").and_then(SqlCell::as_u64).ok_or(CallFailure::Invalid)?,
        })
    }).collect::<Result<Vec<_>, CallFailure>>();
    let alias = format!("trade-review-{index}");
    let draft = binding.draft_trade_basket(original, current, partner, &alias, &select(give)?, &select(receive)?, budget)
        .map_err(super::super::prepare::packet_failure)?;
    Ok(TradeBasket { draft })
}
