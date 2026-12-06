//! Coarse categories make a broad sighting useful before it earns detail.
//! These rows are observations and carry no target or query aliases.

use super::{CallFailure, PersonalClock, capacity, invalid, prompt_text};
use openlegend_simulation::{
    encoding::json_record_len,
    host::{ByteBudget, ByteReservation, CapacityError},
    runtime::{RuntimeNpcCoarseSighting, RuntimeNpcRead},
};
use serde_json::{Value, json};
use std::mem::size_of;

const FIELD: &str = "coarseSight";

pub(super) struct CoarseSight {
    rows: Value,
    wire_bytes: usize,
    scene_bytes: usize,
    _custody: ByteReservation,
}

impl CoarseSight {
    pub(super) fn prepare(
        read: &RuntimeNpcRead,
        clock: PersonalClock<'_>,
        budget: &ByteBudget,
    ) -> Result<Option<Self>, CallFailure> {
        let policy = read.scene_attention_policy();
        let row_limit = policy.discovery_rows.min(policy.node_visits) as usize;
        let scene_bytes = policy.max_bytes as usize;
        let allowance = (policy.discovery_bytes as usize).min(scene_bytes);
        if row_limit == 0 || allowance == 0 {
            return Ok(None);
        }
        let seen: usize = size_of::<RuntimeNpcCoarseSighting<'_>>();
        let custody = row_limit
            .checked_mul(seen + 2048)
            .and_then(|size| allowance.checked_mul(8)?.checked_add(size))
            .ok_or_else(|| capacity(CapacityError))?;
        let mut sightings = read.coarse_sight().peekable();
        if sightings.peek().is_none() {
            return Ok(None);
        }
        let Ok(mut storage) = budget.reserve(custody) else {
            // This optional sight summary must leave the funded decision usable.
            return Ok(None);
        };
        let mut candidates: Vec<RuntimeNpcCoarseSighting<'_>> = Vec::with_capacity(row_limit);
        // Recent acquisitions earn space before familiar scenery. Each row
        // is one body from a bounded visit, so omissions cannot imply absence.
        for sight in sightings {
            let index =
                candidates.partition_point(|earlier| earlier.acquired_at >= sight.acquired_at);
            if index >= row_limit {
                continue;
            }
            if candidates.len() == row_limit {
                candidates.pop();
            }
            candidates.insert(index, sight);
        }
        let mut rows = Vec::with_capacity(candidates.len());
        let mut wire_bytes = FIELD.len() + 6;
        for sight in candidates {
            let text_bytes = sight
                .outward
                .iter()
                .try_fold(sight.category.storage_bytes(), |n, word| {
                    n.checked_add(word.len())
                })
                .ok_or_else(|| capacity(CapacityError))?;
            if text_bytes > allowance {
                continue;
            }
            let outward: Vec<_> = sight
                .outward
                .iter()
                .filter(|word| !word.is_empty())
                .collect();
            let row = json!({
                "category": prompt_text(sight.category),
                "outward": outward,
                "confirmedThrough": clock.value(sight.confirmed_through),
            });
            let size = json_record_len(&row).map_err(invalid)? + usize::from(!rows.is_empty());
            if size <= allowance.saturating_sub(wire_bytes) {
                wire_bytes += size;
                rows.push(row);
            }
        }
        if rows.is_empty() {
            return Ok(None);
        }
        let rows = Value::Array(rows);
        if storage
            .resize(crate::decision_render::tree_bytes(&rows))
            .is_err()
        {
            return Ok(None);
        }
        Ok(Some(Self {
            rows,
            wire_bytes,
            scene_bytes,
            _custody: storage,
        }))
    }

    pub(super) fn fitting(&self, scene: &Value) -> Result<Option<&Value>, CallFailure> {
        let remaining = self
            .scene_bytes
            .saturating_sub(json_record_len(scene).map_err(invalid)?);
        Ok((self.wire_bytes <= remaining).then_some(&self.rows))
    }
}
