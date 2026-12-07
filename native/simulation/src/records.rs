//! Encoded canonical row transport for the existing PostgreSQL writer.
//!
//! Table/schema/column meaning remains owned by the current server record schema.
//! Semantic native owners construct these products; this module exposes no live
//! record setter and does not infer a new row from an unloaded predecessor.

use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

mod cells;
mod layout;
pub use cells::SqlCell;
pub use layout::{ChildShape, RecordChild, RecordCodec, RecordLayout};
mod encode;
mod merge;
mod pending;
pub use pending::{ChangedRowsRead, ChangeValues};
pub(crate) use merge::{merge_changes, merge_workspace_bound};
mod output;
pub(crate) use encode::{EncodedRows, RowEffects, RowEncoder};
mod list_changes;
pub(crate) use list_changes::encode_list_changes;
mod sparse_map_changes;
pub(crate) use sparse_map_changes::{encode_marked_owners, encode_sparse_map_changes};
mod map_changes;
pub(crate) use map_changes::{
    MapPositions, encode_map_changes, encode_map_changes_with_plain_equality,
};
mod selection;
pub(crate) use selection::{OrderedMapRows, SelectedPlacement};
mod ledger;
pub(crate) use ledger::{PreparedHydrationLedger, PreparedRecordLedger, RecordLedger};
pub(crate) mod save;
pub use output::{RecordEncodingError, RecordPlacement, RecordSchema};

/// A complete SQL row at an imported fixed cut. `payload` is already encoded by
/// its owning codec and must not be decoded/re-encoded by the Node writer.
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct InstalledRow {
    pub id: String,
    pub parent: String,
    pub slot: String,
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    pub position: u64,
    pub payload: String,
    pub extra: Vec<SqlCell>,
}
crate::host::retained_size::heap_record!(InstalledRow {
    id,
    parent,
    slot,
    payload,
    extra
});

impl InstalledRow {
    /// The owned bodies and indexed cells, excluding this row's inline slot.
    /// A direct reader can release its decode workspace after transferring
    /// this measured backing to the row's installation owner.
    pub fn retained_bytes(&self) -> Option<usize> {
        use crate::host::retained_size::HeapBytes;
        self.heap_bytes()
    }
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ChangedRow {
    pub id: String,
    pub parent: String,
    pub slot: String,
    pub position: u64,
    pub payload: String,
    pub extra: Vec<SqlCell>,
    pub create: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub received_uses_changed: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub write_columns: Option<Vec<String>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub logical_removal: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub received_value_additions: Option<Vec<String>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub received_value_removals: Option<Vec<String>>,
}

impl ChangedRow {
    /// This immutable row can be held by a new read after its save owner
    /// releases the accepted prefix. Fund the typed clone before copying it.
    pub fn installed_bytes(&self) -> Option<usize> {
        use crate::host::retained_size::HeapBytes;
        self.id
            .heap_bytes()?
            .checked_add(self.parent.heap_bytes()?)?
            .checked_add(self.slot.heap_bytes()?)?
            .checked_add(self.payload.heap_bytes()?)?
            .checked_add(self.extra.heap_bytes()?)
    }
}

/// Each row carries its semantic position. Independent upserts can be selected
/// in a different transport order; the PostgreSQL schema owner supplies actual
/// uniqueness/dependency ordering. Map iteration never chooses gameplay effects.
#[derive(Debug, Deserialize, Serialize, Default)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ChangedRows {
    pub writes: BTreeMap<String, Vec<ChangedRow>>,
    pub deletes: BTreeMap<String, Vec<String>>,
    pub rows: usize,
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub expired: BTreeMap<String, Vec<String>>,
}

/// Installation identifies unloaded owners explicitly. An omitted collection is
/// not an empty collection, and hydration carries its original native ordinals.
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct OwnerCoverage {
    pub table: String,
    /// Exact canonical collection record ID (the child row's SQL parent), not
    /// an actor ID that could relabel an otherwise valid personal source.
    pub owner: String,
    pub complete: bool,
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    pub next_ordinal: u64,
    pub parent_present: bool,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CurrentRecords {
    pub world_id: String,
    pub database_schema: String,
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    pub durable_revision: u64,
    pub generation: String,
    pub entity_ordering: EntityOrdering,
    pub normalized_intents: Vec<NormalizedIntent>,
    pub activity_method_signatures: Vec<ActivityMethodSignature>,
    pub tables: BTreeMap<String, Vec<InstalledRow>>,
    pub coverage: Vec<OwnerCoverage>,
}

/// One finite language result, bound to a current canonical SQL row.
/// The row importer consumes this preparation; it is not saved world authority.
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct NormalizedIntent {
    pub row_id: String,
    pub description: crate::text::JsText,
    pub normalized: crate::text::JsText,
}
crate::host::retained_size::heap_record!(NormalizedIntent {
    row_id,
    description,
    normalized
});

/// Canonical formatting is prepared from one exact SQL row by the same Source
/// owner. The consuming method validator still owns all template semantics.
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ActivityMethodSignature {
    pub row_id: String,
    pub payload_sha256: String,
    pub signature: String,
}

crate::host::retained_size::heap_record!(ActivityMethodSignature {
    row_id,
    payload_sha256,
    signature
});

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct EntityOrdering {
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    pub next_insertion: u64,
    pub entries: Vec<EntityOrderingEntry>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct EntityOrderingEntry {
    pub id: String,
    pub key: String,
}

/// The native acknowledgement releases exactly this immutable save prefix;
/// newer changes are owned independently while these bytes are in flight.
#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SaveRows {
    pub world_id: String,
    pub generation: String,
    pub prefix: u64,
    pub base_revision: u64,
    pub through_cut: u64,
    /// Exclusive issued-identity high-water copied from IdentityState.next_id at
    /// this exact cut. This is not an independently incremented save allocator.
    pub identity_through: u64,
    pub changes: ChangedRows,
}
