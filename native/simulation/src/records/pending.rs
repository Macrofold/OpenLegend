//! Ordered, keyed ownership of the accepted unsaved suffix. Only incoming keys
//! are folded; removed slots are reclaimed when the next prefix is detached.

use super::{ChangedRow, ChangedRows, RecordSchema};
use super::merge::fold_row;
use super::save::{SaveError, row_heap};
use crate::host::{ByteReservation, retained_size::{map_storage, tree_node_bound}};
use hashbrown::HashMap;
use std::{collections::BTreeMap, hash::RandomState, mem::size_of, slice};

/// Borrow an encoded prefix or the ordered pending owner without materializing
/// either. A caller retains only the rows its scoped read actually consumes.
#[derive(Clone, Copy)]
pub struct ChangedRowsRead<'a>(Read<'a>);

#[derive(Clone, Copy)]
enum Read<'a> {
    Encoded(&'a ChangedRows),
    Pending(&'a PendingChanges),
}

impl<'a> From<&'a ChangedRows> for ChangedRowsRead<'a> {
    fn from(rows: &'a ChangedRows) -> Self { Self(Read::Encoded(rows)) }
}

impl<'a> ChangedRowsRead<'a> {
    /// Reuse the pending owner's row index for exact lookups. Encoded cuts
    /// have ordered vectors and can look up an occasional row without an index.
    pub(crate) fn write(self, table: &str, id: &str) -> Option<&'a ChangedRow> {
        match self.0 {
            Read::Encoded(rows) => rows.writes.get(table)?.iter().find(|row| row.id == id),
            Read::Pending(rows) => rows.get(table, id),
        }
    }
    pub fn writes(self, table: &str) -> ChangeValues<'a, ChangedRow> {
        match self.0 {
            Read::Encoded(rows) => ChangeValues::encoded(rows.writes.get(table).map_or(&[], Vec::as_slice)),
            Read::Pending(rows) => rows.writes.get(table).map_or_else(ChangeValues::empty, OrderedValues::iter),
        }
    }
    pub fn deletes(self, table: &str) -> ChangeValues<'a, String> {
        match self.0 {
            Read::Encoded(rows) => ChangeValues::encoded(rows.deletes.get(table).map_or(&[], Vec::as_slice)),
            Read::Pending(rows) => rows.deletes.get(table).map_or_else(ChangeValues::empty, OrderedValues::iter),
        }
    }
    pub fn expired(self, table: &str) -> ChangeValues<'a, String> {
        match self.0 {
            Read::Encoded(rows) => ChangeValues::encoded(rows.expired.get(table).map_or(&[], Vec::as_slice)),
            Read::Pending(rows) => rows.expired.get(table).map_or_else(ChangeValues::empty, OrderedValues::iter),
        }
    }
    pub fn has_writes(self, table: &str) -> bool { self.writes(table).len() != 0 }
    pub fn has_deletes(self, table: &str) -> bool { self.deletes(table).len() != 0 }
}

/// Original insertion order, excluding removed slots, with an exact live count.
pub struct ChangeValues<'a, T> {
    encoded: Option<slice::Iter<'a, T>>,
    pending: Option<slice::Iter<'a, Option<Stored<T>>>>,
    remaining: usize,
}
impl<T> Clone for ChangeValues<'_, T> {
    fn clone(&self) -> Self {
        Self { encoded: self.encoded.clone(), pending: self.pending.clone(), remaining: self.remaining }
    }
}
impl<'a, T> ChangeValues<'a, T> {
    fn empty() -> Self { Self::encoded(&[]) }
    fn encoded(rows: &'a [T]) -> Self {
        Self { encoded: Some(rows.iter()), pending: None, remaining: rows.len() }
    }
}
impl<'a, T> Iterator for ChangeValues<'a, T> {
    type Item = &'a T;
    fn next(&mut self) -> Option<Self::Item> {
        let value = if let Some(rows) = &mut self.encoded {
            rows.next()
        } else {
            self.pending.as_mut()?.find_map(|row| row.as_ref().map(|row| &row.value))
        };
        if value.is_some() { self.remaining -= 1; }
        value
    }
    fn size_hint(&self) -> (usize, Option<usize>) { (self.remaining, Some(self.remaining)) }
}
impl<T> ExactSizeIterator for ChangeValues<'_, T> {}

// Ordering lives in the row slots. The index provides ID lookups and reports
// its allocated bytes even after deletions leave occupied hash buckets behind.
type RowIndex = HashMap<String, usize, RandomState>;

struct Stored<T> { value: T, bytes: usize }
struct OrderedValues<T> {
    slots: Vec<Option<Stored<T>>>,
    index: RowIndex,
    body_bytes: usize,
    key_bytes: usize,
}
impl<T> Default for OrderedValues<T> {
    fn default() -> Self {
        Self { slots: Vec::new(), index: RowIndex::default(), body_bytes: 0, key_bytes: 0 }
    }
}
impl<T> OrderedValues<T> {
    fn len(&self) -> usize { self.index.len() }
    fn iter(&self) -> ChangeValues<'_, T> {
        ChangeValues { encoded: None, pending: Some(self.slots.iter()), remaining: self.len() }
    }
    fn get(&self, id: &str) -> Option<&T> {
        self.index.get(id).and_then(|&at| self.slots[at].as_ref().map(|row| &row.value))
    }
    fn remove(&mut self, id: &str) -> Option<T> {
        let (key, at) = self.index.remove_entry(id)?;
        self.key_bytes -= key.capacity();
        let row = self.slots[at].take().expect("pending index owns its live slot");
        self.body_bytes -= row.bytes;
        Some(row.value)
    }
    fn put(&mut self, id: String, value: T, bytes: usize) {
        if let Some(&at) = self.index.get(&id) {
            let previous = self.slots[at].replace(Stored { value, bytes })
                .expect("pending index owns its live slot");
            self.body_bytes = self.body_bytes - previous.bytes + bytes;
        } else {
            self.body_bytes += bytes;
            self.key_bytes += id.capacity();
            self.index.insert(id, self.slots.len());
            self.slots.push(Some(Stored { value, bytes }));
        }
    }
    fn storage_bytes(&self) -> Option<usize> {
        self.slots.capacity().checked_mul(size_of::<Option<Stored<T>>>())?
            .checked_add(self.index.allocation_size())?
            .checked_add(self.body_bytes)?.checked_add(self.key_bytes)
    }
    fn growth_bound(&self, incoming: usize) -> Option<usize> {
        // Fund both replacement buffers before allocator work. The existing
        // reservation still covers the current buffers until they are freed.
        let slots = self.slots.len().checked_add(incoming)?;
        let keys = self.index.len().checked_add(incoming)?;
        let slots = if slots > self.slots.capacity() {
            slots.max(self.slots.capacity().checked_mul(2)?).max(4)
                .checked_mul(size_of::<Option<Stored<T>>>())?
        } else { 0 };
        let keys = if keys > self.index.capacity() {
            // Hashbrown can resize to double its current buckets to clear deleted
            // entries, including when a small request fits the physical table.
            self.index.allocation_size().checked_mul(2)?
                .max(map_storage::<String, usize>(keys)?)
        } else { 0 };
        slots.checked_add(keys)
    }
    fn reserve(&mut self, incoming: usize) -> Result<(), SaveError> {
        self.slots.try_reserve(incoming).map_err(|_| SaveError::Capacity)?;
        self.index.try_reserve(incoming).map_err(|_| SaveError::Capacity)
    }
    fn into_values(self) -> Vec<T> {
        let mut rows = Vec::with_capacity(self.index.len());
        rows.extend(self.slots.into_iter().flatten().map(|row| row.value));
        rows
    }
}

#[derive(Default)]
pub(crate) struct PendingChanges {
    writes: BTreeMap<String, OrderedValues<ChangedRow>>,
    deletes: BTreeMap<String, OrderedValues<String>>,
    expired: BTreeMap<String, OrderedValues<String>>,
    bytes: usize,
    rows: usize,
    removals: usize,
    expirations: usize,
}

/// Presence is needed immediately by the next accepted suffix. Ordinary
/// capture transfers these existing indexes instead of cloning every row ID.
/// Slot numbers are ignored after transfer; only key membership is queried.
#[derive(Default)]
pub(crate) struct PrefixPresence {
    writes: BTreeMap<String, RowIndex>,
    deletes: BTreeMap<String, RowIndex>,
    bytes: usize,
}
impl PrefixPresence {
    pub(crate) fn get(&self, table: &str, id: &str) -> Option<bool> {
        if self.deletes.get(table).is_some_and(|ids| ids.contains_key(id)) {
            Some(false)
        } else if self.writes.get(table).is_some_and(|ids| ids.contains_key(id)) {
            Some(true)
        } else {
            None
        }
    }
    pub(crate) fn bytes(&self) -> usize { self.bytes }

    pub(super) fn index_node_bound() -> Option<usize> {
        tree_node_bound::<String, RowIndex>()
    }

    /// Fund fresh indexes for the protected delta, including cloned row IDs.
    pub(super) fn from_changes_bound(changes: &ChangedRows) -> Option<usize> {
        fn keys_bound<'a>(table: &str, ids: impl ExactSizeIterator<Item = &'a str>) -> Option<usize> {
            let backing = map_storage::<String, usize>(ids.len())?;
            let fixed = PrefixPresence::index_node_bound()?.checked_add(table.len())?.checked_add(backing)?;
            ids.map(str::len).try_fold(fixed, usize::checked_add)
        }

        let writes = changes.writes.iter().try_fold(0usize, |bytes, (table, rows)| {
            bytes.checked_add(keys_bound(table, rows.iter().map(|row| row.id.as_str()))?)
        })?;
        changes.deletes.iter().try_fold(writes, |bytes, (table, ids)| {
            bytes.checked_add(keys_bound(table, ids.iter().map(String::as_str))?)
        })
    }

    /// Protected preparation starts with an encoded private delta, so it
    /// builds the same membership owner before Ready under its admitted bound.
    pub(crate) fn from_changes(changes: &ChangedRows) -> Self {
        fn keys<'a>(name: &str, ids: impl ExactSizeIterator<Item = &'a str>) -> (RowIndex, usize) {
            let mut keys = RowIndex::with_capacity_and_hasher(ids.len(), RandomState::new());
            let mut bytes = 0usize;
            for id in ids {
                bytes += id.len();
                keys.insert(id.to_owned(), 0);
            }
            bytes += PrefixPresence::index_node_bound().expect("funded presence table")
                + name.len() + keys.allocation_size();
            (keys, bytes)
        }
        let mut presence = Self::default();
        for (table, rows) in &changes.writes {
            let (ids, bytes) = keys(table, rows.iter().map(|row| row.id.as_str()));
            presence.writes.insert(table.clone(), ids);
            presence.bytes += bytes;
        }
        for (table, rows) in &changes.deletes {
            let (ids, bytes) = keys(table, rows.iter().map(String::as_str));
            presence.deletes.insert(table.clone(), ids);
            presence.bytes += bytes;
        }
        presence
    }
}

impl PendingChanges {
    pub(crate) fn read(&self) -> ChangedRowsRead<'_> { ChangedRowsRead(Read::Pending(self)) }
    pub(crate) fn bytes(&self) -> usize { self.bytes }
    pub(crate) fn is_empty(&self) -> bool { self.rows == 0 && self.removals == 0 && self.expirations == 0 }
    pub(crate) fn get(&self, table: &str, id: &str) -> Option<&ChangedRow> {
        self.writes.get(table)?.get(id)
    }

    pub(crate) fn incoming_keys_bound(next: &ChangedRows) -> Option<usize> {
        next.writes.values().flatten().map(|row| row.id.len())
            .chain(next.deletes.values().flatten().map(String::len))
            .chain(next.expired.values().flatten().map(String::len))
            .try_fold(0usize, usize::checked_add)
    }

    /// Reserve only affected table capacity. A refused candidate leaves no
    /// logical changes; any successfully grown buffers remain charged to this
    /// owner until capture when it already contains accepted rows.
    pub(crate) fn prepare_capacity(
        &mut self,
        next: &ChangedRows,
        storage: &mut ByteReservation,
    ) -> Result<(), SaveError> {
        let result = self.reserve_incoming(next, storage);
        if result.is_err() {
            self.release_empty_capacity(storage);
        }
        result
    }

    /// An idle suffix has no ordinary capture to release capacity from
    /// a refused candidate. Return those buffers to the save budget now.
    pub(crate) fn release_empty_capacity(&mut self, storage: &mut ByteReservation) {
        if self.is_empty() && self.bytes != 0 {
            *self = Self::default();
            storage.resize(0).expect("shrinking admitted empty suffix");
        }
    }

    fn reserve_incoming(
        &mut self,
        next: &ChangedRows,
        storage: &mut ByteReservation,
    ) -> Result<(), SaveError> {
        for (table, rows) in &next.writes {
            reserve_table(&mut self.writes, table, rows.len(), &mut self.bytes, storage)?;
        }
        for (table, ids) in &next.deletes {
            reserve_table(&mut self.deletes, table, ids.len(), &mut self.bytes, storage)?;
        }
        for (table, ids) in &next.expired {
            reserve_table(&mut self.expired, table, ids.len(), &mut self.bytes, storage)?;
        }
        Ok(())
    }

    /// Only overlapping changed rows need the temporary reference/mask fold.
    pub(crate) fn workspace_bound(&self, next: &ChangedRows) -> Option<usize> {
        let mut bytes = 0usize;
        for (table, rows) in &next.writes {
            for row in rows {
                if let Some(previous) = self.get(table, &row.id) {
                    for (old, new) in [
                        (&previous.write_columns, &row.write_columns),
                        (&previous.received_value_additions, &row.received_value_additions),
                        (&previous.received_value_removals, &row.received_value_removals),
                    ] {
                        let count = old.as_ref().map_or(0, Vec::len).checked_add(new.as_ref().map_or(0, Vec::len))?;
                        bytes = bytes.checked_add(map_storage::<String, ()>(count.checked_mul(2)?.checked_add(4)?)?)?
                            .checked_add(count.checked_mul(4 * size_of::<String>())?)?;
                    }
                    bytes = bytes.checked_add(previous.extra.len().checked_mul(2 * size_of::<super::SqlCell>())?)?;
                }
            }
        }
        Some(bytes)
    }

    pub(crate) fn append(&mut self, next: ChangedRows, schema: &RecordSchema) {
        for (table, ids) in next.deletes {
            let writes = self.writes.get_mut(&table);
            let removed = self.deletes.get_mut(&table).expect("prepared delete table");
            let mut writes = writes;
            let before = table_bytes(writes.as_deref()) + removed.storage_bytes().expect("funded delete table");
            for id in ids {
                if let Some(writes) = &mut writes {
                    if writes.remove(&id).is_some() { self.rows -= 1; }
                }
                if removed.get(&id).is_none() {
                    self.removals += 1;
                    let bytes = id.capacity();
                    removed.put(id.clone(), id, bytes);
                }
            }
            self.bytes = self.bytes - before + table_bytes(writes.as_deref()) + removed.storage_bytes().expect("funded delete table");
        }
        for (table, rows) in next.writes {
            let layout = schema.layout(&table).expect("validated incoming table");
            let target = self.writes.get_mut(&table).expect("prepared write table");
            let mut removed = self.deletes.get_mut(&table);
            let before = target.storage_bytes().expect("funded write table") + table_bytes(removed.as_deref());
            for mut row in rows {
                if removed.as_mut().is_some_and(|ids| ids.remove(&row.id).is_some()) {
                    self.removals -= 1;
                    row.create = false;
                    row.write_columns = None;
                    if layout.columns.iter().any(|name| name == "value_refs") {
                        if row.received_uses_changed == Some(false) { row.received_uses_changed = Some(true); }
                        row.received_value_additions = None;
                        row.received_value_removals = None;
                    }
                    if table == "mind_temporal_pages" { row.logical_removal = Some(true); }
                }
                if let Some(&at) = target.index.get(&row.id) {
                    let previous = target.slots[at].as_mut().expect("live pending row");
                    let old = previous.bytes;
                    fold_row(&mut previous.value, row, &layout.columns);
                    previous.bytes = row_heap(&previous.value).expect("funded folded row");
                    target.body_bytes = target.body_bytes - old + previous.bytes;
                } else {
                    self.rows += 1;
                    let bytes = row_heap(&row).expect("funded incoming row");
                    target.put(row.id.clone(), row, bytes);
                }
            }
            self.bytes = self.bytes - before + target.storage_bytes().expect("funded write table") + table_bytes(removed.as_deref());
        }
        for (table, ids) in next.expired {
            let target = self.expired.get_mut(&table).expect("prepared expiry table");
            let before = target.storage_bytes().expect("funded expiry table");
            for id in ids {
                if target.get(&id).is_none() {
                    self.expirations += 1;
                    let bytes = id.capacity();
                    target.put(id.clone(), id, bytes);
                }
            }
            self.bytes = self.bytes - before + target.storage_bytes().expect("funded expiry table");
        }
    }

    /// Materialize each live row once at capture; row bodies move, never clone.
    /// The caller funds the temporary vectors before relinquishing this owner.
    pub(crate) fn materialization_bound(&self) -> Option<usize> {
        self.rows.checked_mul(size_of::<ChangedRow>())?
            .checked_add(self.removals.checked_add(self.expirations)?.checked_mul(size_of::<String>())?)?
            .checked_add(self.writes.len().checked_mul(tree_node_bound::<String, Vec<ChangedRow>>()?)?)?
            .checked_add(self.deletes.len().checked_add(self.expired.len())?.checked_mul(tree_node_bound::<String, Vec<String>>()?)?)?
            .checked_add(self.writes.keys().chain(self.deletes.keys()).try_fold(0usize, |bytes, name| {
                bytes.checked_add(PrefixPresence::index_node_bound()?)?.checked_add(name.len())
            })?)
    }
    pub(crate) fn into_parts(self) -> (ChangedRows, PrefixPresence, usize) {
        fn values<T>(
            tables: BTreeMap<String, OrderedValues<T>>,
            presence: &mut BTreeMap<String, RowIndex>,
            bytes: &mut usize,
            encoded_bytes: &mut usize,
        ) -> BTreeMap<String, Vec<T>> {
            let mut encoded = BTreeMap::new();
            for (table, rows) in tables {
                if rows.len() == 0 { continue; }
                *bytes += PrefixPresence::index_node_bound().expect("funded presence table")
                    + table.len() + rows.index.allocation_size()
                    + rows.key_bytes;
                let OrderedValues { slots, index, body_bytes, .. } = rows;
                let mut output = Vec::with_capacity(index.len());
                output.extend(slots.into_iter().flatten().map(|row| row.value));
                *encoded_bytes += tree_node_bound::<String, Vec<T>>().expect("funded encoded table")
                    + table.capacity() + output.capacity() * size_of::<T>() + body_bytes;
                presence.insert(table.clone(), index);
                encoded.insert(table, output);
            }
            encoded
        }
        let mut presence = PrefixPresence::default();
        let mut encoded_bytes = 0usize;
        let writes = values(self.writes, &mut presence.writes, &mut presence.bytes, &mut encoded_bytes);
        let deletes = values(self.deletes, &mut presence.deletes, &mut presence.bytes, &mut encoded_bytes);
        let expired = self.expired.into_iter().filter(|(_, rows)| rows.len() != 0)
            .map(|(table, rows)| {
                let body_bytes = rows.body_bytes;
                let output = rows.into_values();
                encoded_bytes += tree_node_bound::<String, Vec<String>>().expect("funded expiry table")
                    + table.capacity() + output.capacity() * size_of::<String>() + body_bytes;
                (table, output)
            }).collect();
        (ChangedRows { writes, deletes, expired, rows: self.rows }, presence, encoded_bytes)
    }
}

fn table_bytes<T>(table: Option<&OrderedValues<T>>) -> usize {
    table.map_or(0, |table| table.storage_bytes().expect("funded pending table"))
}
fn reserve_table<T>(tables: &mut BTreeMap<String, OrderedValues<T>>, name: &str, incoming: usize, bytes: &mut usize, storage: &mut ByteReservation) -> Result<(), SaveError> {
    let old = tables.get(name);
    let before = table_bytes(old);
    let outer = if old.is_none() {
        tree_node_bound::<String, OrderedValues<T>>().and_then(|n| n.checked_add(name.len())).ok_or(SaveError::Capacity)?
    } else { 0 };
    let empty = OrderedValues::<T>::default();
    let growth = old.unwrap_or(&empty).growth_bound(incoming).ok_or(SaveError::Capacity)?;
    let bound = bytes.checked_add(outer).and_then(|n| n.checked_add(growth)).ok_or(SaveError::Capacity)?;
    storage.resize(bound).map_err(|_| SaveError::Capacity)?;
    if !tables.contains_key(name) {
        tables.insert(name.to_owned(), OrderedValues::default());
    }
    let table = tables.get_mut(name).expect("prepared pending table");
    let result = table.reserve(incoming);
    *bytes = bytes.checked_sub(before).and_then(|n| n.checked_add(outer))
        .and_then(|n| n.checked_add(table.storage_bytes()?)).expect("reserved table growth is bounded");
    assert!(*bytes <= bound, "pending table allocation exceeded its admitted bound");
    storage.resize(*bytes).expect("shrinking admitted table growth");
    result
}
