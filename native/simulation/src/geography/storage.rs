//! One sparse record per plot account or layout. The reverse index is
//! reconstructed on restore, so a lost dependency cannot be silently filled
//! from the live map.
use super::*;
use std::sync::Arc;

/// A route worker holds the exact immutable layout it was authorized to see.
/// Its last reader releases the shared transient charge, even after forgetting.
pub(crate) struct CapturedLayout {
    row: Arc<Stored>,
    _pin: Arc<crate::host::SharedMemoryPin>,
}

impl CapturedLayout {
    pub(crate) fn shapes(&self) -> &[SpatialBlocker] {
        let Entry::Layout { shapes, .. } = &self.row.value else {
            unreachable!()
        };
        shapes
    }
}

impl PartialEq for CapturedLayout {
    fn eq(&self, other: &Self) -> bool {
        Arc::ptr_eq(&self.row, &other.row) || self.shapes() == other.shapes()
    }
}

#[derive(Default)]
pub(crate) struct Atlas {
    pub(super) opening: String,
    rows: Option<IndexMap<String, Arc<Stored>>>,
    by_actor: BTreeMap<(String, u64), BTreeMap<PlotKey, String>>,
    references: BTreeMap<String, usize>,
    revisions: BTreeMap<(String, u64), u64>,
    // Positive simulation seconds sort by their IEEE bits. Keep the record id
    // as a stable tie-breaker across save, restore and rollback.
    pending: BTreeSet<(u64, String)>,
    quiet_seconds: f64,
    maximum_seconds: f64,
    obstructions: BTreeMap<(String, u64), BTreeSet<PlotKey>>,
}

impl Atlas {
    pub(crate) fn present(&self) -> bool {
        self.rows.is_some()
    }
    pub(crate) fn install(
        rows: Option<IndexMap<String, Entry>>,
        now: f64,
        budget: &ByteBudget,
        map: &GeometryMap,
        actor_life: impl Fn(&str) -> Option<u64>,
    ) -> Result<Self, InstallError> {
        let mut atlas = Self::default();
        if let Some(policy) = &map.spatial.map_navigation {
            atlas.opening = json_record_digest(map).map_err(|_| InstallError::CurrentFormat)?;
            atlas.quiet_seconds = policy.quiet_seconds;
            atlas.maximum_seconds = policy.maximum_seconds;
        }
        let Some(rows) = rows else { return Ok(atlas) };
        atlas.rows = Some(IndexMap::with_capacity(rows.len()));
        for (id, value) in rows {
            let key = match &value {
                Entry::Account(a) => &a.key,
                Entry::Dirty { key, .. }
                | Entry::Current { key, .. }
                | Entry::Layout { key, .. } => key,
            };
            let policy = map
                .spatial
                .map_navigation
                .as_ref()
                .ok_or(InstallError::CurrentFormat)?;
            let [x, z, right, far] = policy.extent(map, key);
            if x >= right || z >= far || !map.spatial.levels.iter().any(|l| l.id == key.level) {
                return Err(InstallError::CurrentFormat);
            }
            let valid = match &value {
                Entry::Account(a) => {
                    // The opening life is zero. Earlier lives can still have
                    // evidence to withdraw, but no future life can own a map.
                    actor_life(&a.actor).is_some_and(|life| a.life <= life)
                        && !a.source.is_empty()
                        && a.observed.is_none_or(|at| at <= a.learned)
                        && a.learned <= now
                        && !a.origin.is_empty()
                        && a.independent.iter().all(|p| {
                            !p.source.is_empty()
                                && p.origin != a.origin
                                && p.observed.is_none_or(|at| at <= p.learned)
                                && p.learned <= now
                        })
                }
                Entry::Dirty { first, last, .. } => *first >= 0. && first <= last && *last <= now,
                Entry::Current { .. } => true,
                Entry::Layout {
                    shapes, opening, ..
                } => {
                    *opening == atlas.opening
                        && shapes.iter().all(|s| {
                            let b = &s.bounds;
                            b.min.x >= x
                                && b.min.z >= z
                                && b.max.x <= right
                                && b.max.z <= far
                                && b.min.x < b.max.x
                                && b.min.y < b.max.y
                                && b.min.z < b.max.z
                                && s.movement
                                && s.panel
                                    .as_ref()
                                    .is_none_or(|p| p.thickness > 0. && p.prism().is_some())
                                && s.boxes.as_ref().is_none_or(|boxes| {
                                    !boxes.is_empty()
                                        && boxes.iter().all(|s| {
                                            s.min.x >= b.min.x
                                                && s.max.x <= b.max.x
                                                && s.min.x < s.max.x
                                                && s.min.y >= b.min.y
                                                && s.max.y <= b.max.y
                                                && s.min.y < s.max.y
                                                && s.min.z >= b.min.z
                                                && s.max.z <= b.max.z
                                                && s.min.z < s.max.z
                                        })
                                })
                        })
                }
            };
            if !valid || identity(&value).ok().as_ref() != Some(&id) {
                return Err(InstallError::CurrentFormat);
            }
            let row = Stored::new(value, budget).map_err(|_| InstallError::Capacity)?;
            atlas.replace(id, Some(row));
        }
        for (record_id, row) in atlas.rows.iter().flat_map(|r| r.iter()) {
            if matches!(&row.value, Entry::Layout { .. })
                && !atlas.references.contains_key(record_id)
            {
                return Err(InstallError::CurrentFormat);
            }
            let (key, id) = match &row.value {
                Entry::Account(a) => (&a.key, &a.layout),
                Entry::Current { key, layout } => (key, layout),
                _ => continue,
            };
            if !matches!(atlas.get(id),Some(Entry::Layout {key:k,..}) if k==key) {
                return Err(InstallError::CurrentFormat);
            }
            // Unordered rows can restore a reference before its target.
            if let Entry::Account(a) = &row.value
                && !atlas.shapes(id).is_empty()
            {
                atlas
                    .obstructions
                    .entry((a.actor.clone(), a.life))
                    .or_default()
                    .insert(a.key.clone());
            }
        }
        Ok(atlas)
    }
    pub(super) fn get(&self, id: &str) -> Option<&Entry> {
        self.rows.as_ref()?.get(id).map(|r| &r.value)
    }
    pub(crate) fn account(&self, actor: &str, life: u64, key: &PlotKey) -> Option<&Account> {
        let id = self.by_actor.get(&(actor.into(), life))?.get(key)?;
        match self.get(id)? {
            Entry::Account(a) => Some(a),
            _ => None,
        }
    }
    pub(crate) fn revision(&self, actor: &str, life: u64) -> u64 {
        self.revisions
            .get(&(actor.to_owned(), life))
            .copied()
            .unwrap_or_default()
    }
    /// Corrections apply to the source even after its observer changes body.
    pub(super) fn accounts(&self, actor: &str) -> impl Iterator<Item = (&str, &Account, usize)> {
        self.by_actor
            .range((actor.to_owned(), 0)..=(actor.to_owned(), u64::MAX))
            .flat_map(|(_, rows)| rows.values())
            .filter_map(|id| {
                let row = self.rows.as_ref()?.get(id)?;
                match &row.value {
                    Entry::Account(a) => Some((id.as_str(), a, row._resident.bytes())),
                    _ => None,
                }
            })
    }
    /// Visit only the traveler's nonempty plots, in plot order. The caller
    /// funds the exact handle count before acquiring any shared records.
    pub(crate) fn layouts<'a>(
        &'a self,
        actor: &str,
        life: u64,
        budget: &'a ByteBudget,
    ) -> Option<impl ExactSizeIterator<Item = Result<CapturedLayout, ExecutionError>> + 'a> {
        let owner = (actor.into(), life);
        let keys = self.obstructions.get(&owner)?;
        let accounts = self.by_actor.get(&owner);
        Some(keys.iter().map(move |key| {
            let id = accounts
                .and_then(|m| m.get(key))
                .ok_or(ExecutionError::Invariant)?;
            let Some(Entry::Account(a)) = self.get(id) else {
                return Err(ExecutionError::Invariant);
            };
            let row = self
                .rows
                .as_ref()
                .and_then(|r| r.get(&a.layout))
                .ok_or(ExecutionError::Invariant)?;
            Ok(CapturedLayout {
                row: row.clone(),
                _pin: row._resident.capture_pin(budget)?,
            })
        }))
    }
    pub(crate) fn shapes(&self, id: &str) -> &[SpatialBlocker] {
        match self.get(id) {
            Some(Entry::Layout { shapes, .. }) => shapes,
            _ => &[],
        }
    }
    pub(super) fn next_capture(&self) -> Option<(f64, &PlotKey)> {
        let (at, id) = self.pending.first()?;
        match self.get(id)? {
            Entry::Dirty { key, .. } => Some((f64::from_bits(*at), key)),
            _ => None,
        }
    }
    /// Plots whose built shapes changed at this instant and nobody has read yet.
    pub(super) fn changed_at(&self, now: f64) -> impl Iterator<Item = &PlotKey> {
        self.pending.iter().filter_map(move |(_, id)| match self.get(id)? {
            Entry::Dirty { key, last, .. } if *last == now => Some(key),
            _ => None,
        })
    }
    fn index(&mut self, id: &str, value: &Entry, add: bool) {
        let layout = match value {
            Entry::Account(a) => {
                let owner = (a.actor.clone(), a.life);
                // Commutative so installation, sparse replacement and undo
                // yield the same hint without revisiting sibling plots.
                use std::hash::{DefaultHasher, Hash, Hasher};
                let mut hash = DefaultHasher::new();
                (&a.key, &a.layout, &a.origin, a.direct).hash(&mut hash);
                *self.revisions.entry(owner.clone()).or_default() ^= hash.finish();
                if add {
                    if !self.shapes(&a.layout).is_empty() {
                        self.obstructions
                            .entry(owner.clone())
                            .or_default()
                            .insert(a.key.clone());
                    }
                    self.by_actor
                        .entry(owner)
                        .or_default()
                        .insert(a.key.clone(), id.into());
                } else if let Some(keys) = self.by_actor.get_mut(&owner) {
                    keys.remove(&a.key);
                    if let Some(shapes) = self.obstructions.get_mut(&owner) {
                        shapes.remove(&a.key);
                        if shapes.is_empty() {
                            self.obstructions.remove(&owner);
                        }
                    }
                    if keys.is_empty() {
                        self.by_actor.remove(&owner);
                        self.revisions.remove(&owner);
                    }
                }
                &a.layout
            }
            Entry::Current { layout, .. } => layout,
            Entry::Dirty { first, last, .. } => {
                let at = (first + self.maximum_seconds).min(last + self.quiet_seconds);
                let due = (at.to_bits(), id.to_owned());
                if add {
                    self.pending.insert(due);
                } else {
                    self.pending.remove(&due);
                }
                return;
            }
            _ => return,
        };
        if add {
            *self.references.entry(layout.clone()).or_default() += 1;
        } else if let Some(n) = self.references.get_mut(layout) {
            *n -= 1;
            if *n == 0 {
                self.references.remove(layout);
            }
        }
    }
    fn replace(&mut self, id: String, next: Option<Arc<Stored>>) -> Option<Arc<Stored>> {
        let prior = self.rows.as_mut().and_then(|rows| rows.swap_remove(&id));
        if let Some(row) = &prior {
            self.index(&id, &row.value, false);
        }
        if let Some(row) = next {
            self.index(&id, &row.value, true);
            self.rows.get_or_insert_with(IndexMap::new).insert(id, row);
        }
        prior
    }
}

impl Stored {
    fn new(value: Entry, budget: &ByteBudget) -> Result<Arc<Self>, ExecutionError> {
        // Includes the key, reverse index entry and collection node overhead.
        let heap = match &value {
            Entry::Account(a) => {
                a.actor.len() * 2
                    + a.key.level.len() * 2
                    + a.source.len()
                    + a.layout.len() * 2
                    + a.origin.len()
                    + a.independent.capacity() * size_of::<Proof>()
                    + a.independent
                        .iter()
                        .map(|p| p.source.capacity() + p.origin.capacity())
                        .sum::<usize>()
            }
            Entry::Current { key, layout } => key.level.len() + layout.len() * 2,
            Entry::Dirty { key, .. } => key.level.len(),
            Entry::Layout {
                key,
                shapes,
                opening,
            } => {
                key.level.len()
                    + opening.capacity()
                    + shapes.heap_bytes().ok_or(ExecutionError::Capacity)?
            }
        };
        let charge = budget.reserve(heap + size_of::<Self>() * 2 + 1024)?;
        Ok(Arc::new(Self {
            value,
            _resident: budget.adopt_record(charge)?,
        }))
    }
}
struct Change {
    id: String,
    prior: Option<Arc<Stored>>,
    present: bool,
    _cost: ByteReservation,
}
#[derive(Default)]
pub(crate) struct MapUndo(Vec<Change>);
impl MapUndo {
    pub(crate) fn checkpoint(&self) -> usize {
        self.0.len()
    }
    pub(crate) fn rollback(&mut self, atlas: &mut Atlas, before: usize) {
        while self.0.len() > before {
            let undo = self.0.pop().expect("map inverse");
            atlas.replace(undo.id, undo.prior);
            if !undo.present {
                atlas.rows = None;
            }
        }
    }
    pub(super) fn write(
        &mut self,
        atlas: &mut Atlas,
        id: String,
        next: Option<Entry>,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let present = atlas.present();
        let cost = budget.reserve(2 * size_of::<Change>() + id.len())?;
        self.0
            .try_reserve(1)
            .map_err(|_| ExecutionError::Capacity)?;
        if let Some(row) = atlas.rows.as_ref().and_then(|r| r.get(&id)) {
            budget.retain_record(&row._resident)?;
        }
        let prior = atlas.replace(
            id.clone(),
            next.map(|v| Stored::new(v, budget)).transpose()?,
        );
        self.0.push(Change {
            id,
            prior,
            present,
            _cost: cost,
        });
        Ok(())
    }
    pub(super) fn put(
        &mut self,
        atlas: &mut Atlas,
        value: Entry,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        self.write(atlas, identity(&value)?, Some(value), budget)
    }
    pub(super) fn release(
        &mut self,
        atlas: &mut Atlas,
        id: String,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        if !atlas.references.contains_key(&id) {
            self.write(atlas, id, None, budget)?;
        }
        Ok(())
    }
    pub(crate) fn encode(
        &self,
        atlas: &Atlas,
        schema: &RecordSchema,
        ledger: &RecordLedger,
        output: &mut RowEncoder<'_>,
        budget: &ByteBudget,
    ) -> Result<(), RecordEncodingError> {
        if self.0.is_empty() {
            return Ok(());
        }
        let error = || RecordEncodingError("Map selection exceeds capacity.");
        let _storage = budget.reserve(self.0.len() * 256).map_err(|_| error())?;
        let mut prior = IndexMap::new();
        for change in &self.0 {
            prior
                .entry(change.id.as_str())
                .or_insert(change.prior.as_ref());
        }
        prior.retain(|key, old| old.is_some() || atlas.get(key).is_some());
        if prior.is_empty() {
            return Ok(());
        }
        encode_sparse_map_changes(
            schema,
            ledger,
            TABLE,
            &["world"],
            Some(FIELD),
            &prior,
            atlas.rows.as_ref(),
            true,
            |_| Ok((Vec::new(), budget.reserve(0).map_err(|_| error())?)),
            output,
            budget,
        )
    }
}
