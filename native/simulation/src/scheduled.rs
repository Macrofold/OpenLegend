//! Saved world rows that may each wait for one future moment. Changed scenery and
//! supply clocks are two instances of this one store.
//!
//! - Time reads only the earliest deadline. Nothing walks the rows on a tick.
//! - Rows due at the same time run in ID order, so a replay is exact.
//! - A change returns its inverse. The mutation journal owns when it is undone, and
//!   the save step writes exactly the IDs that the journal names.
//! docs/projects/destructible-environment-tech-design.md#saved-state
use crate::{
    execution::ExecutionError,
    host::{
        ByteBudget, ResidentReservation,
        retained_size::{HeapBytes, tree_node_bound},
    },
    install::{ImportedCollection, InstallError},
};
use serde::de::DeserializeOwned;
use std::{
    collections::{BTreeMap, BTreeSet},
    mem::size_of,
    sync::Arc,
};

/// Admitted times are finite and never negative, so their bits sort like time.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub(crate) struct Deadline(u64);
impl Deadline {
    pub(crate) fn new(at: f64) -> Self {
        Self((at + 0.0).to_bits())
    }
    pub(crate) fn at(self) -> f64 {
        f64::from_bits(self.0)
    }
}

pub(crate) trait Scheduled: HeapBytes {
    fn id(&self) -> &str;
    fn next_at(&self) -> Option<f64>;
}

struct Retained<T> {
    value: T,
    _custody: ResidentReservation,
}

pub(crate) struct ScheduledRows<T> {
    rows: BTreeMap<String, Arc<Retained<T>>>,
    due: BTreeSet<(Deadline, String)>,
}

pub(crate) struct ScheduledUndo<T> {
    id: String,
    before: Option<Arc<Retained<T>>>,
}
impl<T> ScheduledUndo<T> {
    /// The row this change touched, and whether it existed before.
    pub(crate) fn saved_change(&self) -> (&str, bool) {
        (&self.id, self.before.is_some())
    }
}

impl<T: Scheduled> ScheduledRows<T> {
    pub(crate) fn new() -> Self {
        Self { rows: BTreeMap::new(), due: BTreeSet::new() }
    }

    /// Checks the rows themselves. Their meaning is checked once the world's rules are in.
    pub(crate) fn install(
        saved: ImportedCollection,
        present: bool,
        field: &str,
        budget: &ByteBudget,
    ) -> Result<Self, InstallError>
    where
        T: DeserializeOwned,
    {
        if !saved.coverage.complete
            || saved.coverage.parent_present != present
            || (!present && !saved.rows.is_empty())
        {
            return Err(InstallError::ParentPresence);
        }
        let mut state = Self::new();
        for row in saved.rows {
            crate::install::rows::validate_map_row(
                &row, "[\"world\"]", field, &row.slot, saved.coverage.next_ordinal,
            )?;
            let _decode = crate::install::reserve_typed_parse::<T>(
                &row.payload, size_of::<T>(), None, budget,
            )?;
            let value: T =
                serde_json::from_str(&row.payload).map_err(|_| InstallError::CurrentFormat)?;
            if value.id() != row.slot
                || !crate::values::is_safe_record_id(value.id())
                || value.next_at().is_some_and(|at| !at.is_finite() || at < 0.0)
                || state.rows.contains_key(value.id())
            {
                return Err(InstallError::CurrentFormat);
            }
            state.set(value, budget).map_err(|_| InstallError::Capacity)?;
        }
        Ok(state)
    }

    pub(crate) fn get(&self, id: &str) -> Option<&T> {
        self.rows.get(id).map(|row| &row.value)
    }
    pub(crate) fn iter(&self) -> impl Iterator<Item = &T> {
        self.rows.values().map(|row| &row.value)
    }
    pub(crate) fn is_empty(&self) -> bool {
        self.rows.is_empty()
    }
    pub(crate) fn next_deadline(&self) -> Option<f64> {
        self.due.first().map(|(at, _)| at.at())
    }
    /// The earliest row whose moment has come.
    pub(crate) fn next_due(&self, at: f64) -> Option<&T> {
        let (due, id) = self.due.first()?;
        (*due <= Deadline::new(at)).then(|| self.get(id))?
    }

    pub(crate) fn set(
        &mut self,
        value: T,
        budget: &ByteBudget,
    ) -> Result<ScheduledUndo<T>, ExecutionError> {
        // The row, its map key, its deadline key and the inverse's own copy.
        let bytes = value
            .heap_bytes()
            .and_then(|bytes| bytes.checked_add(size_of::<Retained<T>>() + 2 * size_of::<usize>()))
            .and_then(|bytes| bytes.checked_add(value.id().len().checked_mul(3)?))
            .and_then(|bytes| bytes.checked_add(tree_node_bound::<String, usize>()?))
            .and_then(|bytes| bytes.checked_add(tree_node_bound::<(Deadline, String), ()>()?))
            .ok_or(ExecutionError::Capacity)?;
        let _custody = budget.reserve_record(bytes)?;
        let id = value.id().to_owned();
        let before = self.replace(&id, Some(Arc::new(Retained { value, _custody })));
        Ok(ScheduledUndo { id, before })
    }
    /// Nothing to undo when the row did not exist.
    pub(crate) fn remove(&mut self, id: &str) -> Option<ScheduledUndo<T>> {
        let before = self.replace(id, None)?;
        Some(ScheduledUndo { id: id.to_owned(), before: Some(before) })
    }
    pub(crate) fn revert(&mut self, undo: ScheduledUndo<T>) {
        self.replace(&undo.id, undo.before);
    }

    fn replace(
        &mut self,
        id: &str,
        next: Option<Arc<Retained<T>>>,
    ) -> Option<Arc<Retained<T>>> {
        let before = self.rows.remove(id);
        if let Some(at) = before.as_ref().and_then(|row| row.value.next_at()) {
            self.due.remove(&(Deadline::new(at), id.to_owned()));
        }
        if let Some(row) = next {
            if let Some(at) = row.value.next_at() {
                self.due.insert((Deadline::new(at), id.to_owned()));
            }
            self.rows.insert(id.to_owned(), row);
        }
        before
    }
}
