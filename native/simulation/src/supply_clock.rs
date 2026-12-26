//! When a supply gains a piece, and when a temporary one goes.
//!
//! A supply without a row is exactly as the world made it: full, or finite. The first
//! piece taken from a refilling supply writes its row, and the row goes when the supply
//! is full again. So a new world saves no clocks, and an untouched bush costs nothing.
//! The world's rules name the items that refill; see `scenery::SceneryRules::refills`.
use crate::{host::retained_size::heap_record, scheduled::Scheduled};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SupplyClock {
    pub id: String,
    pub next_at: Option<f64>,
    /// The amount a refilling supply returns to. A temporary supply has none and is
    /// removed at `next_at`.
    pub capacity: Option<u64>,
}
heap_record!(SupplyClock { id, next_at, capacity });

impl Scheduled for SupplyClock {
    fn id(&self) -> &str {
        &self.id
    }
    fn next_at(&self) -> Option<f64> {
        self.next_at
    }
}
impl SupplyClock {
    pub(crate) fn valid_for(&self, entity: Option<&crate::state::Entity>) -> bool {
        entity.and_then(|entity| entity.resource.as_ref()).is_some_and(|stock| {
            self.capacity.is_none_or(|capacity| {
                self.next_at.is_some() && stock.quantity < capacity
            })
        })
    }
}
