//! Immutable physical shapes for the accepted structure revision. Readers and
//! in-flight questions can pin the old shapes while an edit prepares its successor.
use super::{Assembly, family::FamilyRules};
use crate::{
    geometry::{
        SpatialBlocker, SpatialLayout,
        passages::{Passage, PassageIndex},
        rain::Cover,
        travel::TravelGrid,
    },
    hearth::wall::Walls,
    host::{
        ByteBudget, ResidentReservation,
        retained_size::{HeapBytes, map_storage},
    },
    install::{InstallError, RetainedDefinitions},
    scenery::{SceneryBarriers, SceneryChange, SceneryRules},
    scheduled::ScheduledRows,
    state::{Bounds, Entity, EntityStore},
};
use indexmap::IndexMap;
use std::{mem::size_of, sync::Arc};

pub struct StructureScene {
    revision: u64,
    pub(crate) passages: PassageIndex,
    roots: IndexMap<String, Arc<RootShapes>>,
    /// Low walls block sight and shots, and slow walkers. They have no assembly.
    walls: Option<Arc<Walls>>,
    /// Solid workable scenery (such as a clearable rockfall) blocks movement, sight and sound.
    barriers: Option<Arc<SceneryBarriers>>,
    _storage: ResidentReservation,
}
struct RootShapes {
    blockers: Vec<SpatialBlocker>,
    // Broad-phase bounds are shared by all scene revisions that retain
    // this assembly, including loaded and in-flight observation cuts.
    footprint: Option<[f64; 4]>,
    covers: Vec<Cover>,
    passages: Vec<Passage>,
    _storage: ResidentReservation,
}
impl StructureScene {
    fn index_passages(
        roots: &IndexMap<String, Arc<RootShapes>>,
        budget: &ByteBudget,
    ) -> Result<PassageIndex, InstallError> {
        let passages = roots.values().flat_map(|root| root.passages.iter());
        let (count, keys) = passages
            .clone()
            .try_fold((0usize, 0usize), |(count, keys), p| {
                Some((
                    count.checked_add(1)?,
                    keys.checked_add(p.key.heap_bytes()?)?,
                ))
            })
            .ok_or(InstallError::Capacity)?;
        PassageIndex::build(passages.cloned(), count, keys, budget)
    }
    pub fn revision(&self) -> u64 {
        self.revision
    }
    /// Everything that sight, shots and bodies meet.
    pub fn blockers(&self) -> impl Iterator<Item = &SpatialBlocker> {
        self.roots.values().flat_map(|r| r.blockers.iter())
            .chain(self.walls.iter().flat_map(|walls| walls.blockers()))
            .chain(self.barriers.iter().flat_map(|barriers| barriers.blockers()))
    }
    pub fn walls(&self) -> Option<&Arc<Walls>> {
        self.walls.as_ref()
    }
    pub fn barriers(&self) -> Option<&Arc<SceneryBarriers>> {
        self.barriers.as_ref()
    }
    /// The pieces of assemblies near an area. Low walls answer as ordinary bodies.
    pub(crate) fn intersecting(
        &self,
        [x, z, right, far]: [f64; 4],
    ) -> impl Iterator<Item = &SpatialBlocker> {
        self.roots
            .values()
            .filter(move |root| {
                root.footprint
                    .is_some_and(|[left, near, r, f]| left < right && near < far && r > x && f > z)
            })
            .flat_map(|root| root.blockers.iter())
            .filter(move |shape| {
                let b = &shape.bounds;
                b.min.x < right && b.min.z < far && b.max.x > x && b.max.z > z
            })
    }
    pub(crate) fn root(&self, id: &str) -> &[SpatialBlocker] {
        self.roots.get(id).map_or(&[], |r| r.blockers.as_slice())
    }
    pub(crate) fn covers(&self) -> impl Iterator<Item = &Cover> {
        self.roots.values().flat_map(|root| root.covers.iter())
    }
    pub(crate) fn cover(&self, root: &str, part: &str) -> Option<&Cover> {
        self.roots
            .get(root)?
            .covers
            .iter()
            .find(|cover| cover.id == part)
    }
    /// Reuse every unaffected group's shapes. Older candidate/read references
    /// keep their immutable pieces and their component's allocation alive.
    pub(crate) fn first_edit(
        base: u64, root: &Entity, entities: &EntityStore,
        definitions: &RetainedDefinitions, budget: &ByteBudget,
    ) -> Result<Arc<Self>, InstallError> {
        let revision = base.checked_add(1)
            .filter(|revision| *revision <= crate::identity::MAX_SAFE_INTEGER)
            .ok_or(InstallError::CurrentFormat)?;
        let assembly = root.assembly.as_deref().ok_or(InstallError::CurrentFormat)?;
        let shape = RootShapes::prepare(root, assembly, entities, definitions, budget)?
            .ok_or(InstallError::CurrentFormat)?;
        let bound = map_storage::<String, Arc<RootShapes>>(2)
            .and_then(|storage| storage.checked_add(root.id.len() + size_of::<Self>() + 2 * size_of::<usize>()))
            .ok_or(InstallError::Capacity)?;
        let funding = budget.reserve(bound).map_err(|_| InstallError::Capacity)?;
        Self::validate_covers(&shape.covers, std::iter::empty())?;
        let mut roots = IndexMap::with_capacity(1);
        roots.insert(root.id.clone(), shape);
        Ok(Arc::new(Self {
            revision,
            passages: Self::index_passages(&roots, budget)?,
            roots,
            walls: None,
            barriers: None,
            _storage: budget
                .adopt_record(funding)
                .map_err(|_| InstallError::Capacity)?,
        }))
    }

    pub(crate) fn after_edit(
        &self,
        root: &Entity,
        entities: &EntityStore,
        definitions: &RetainedDefinitions,
        budget: &ByteBudget,
    ) -> Result<Arc<Self>, InstallError> {
        let revision = self
            .revision
            .checked_add(1)
            .filter(|r| *r <= crate::identity::MAX_SAFE_INTEGER)
            .ok_or(InstallError::CurrentFormat)?;
        let assembly = root
            .assembly
            .as_deref()
            .ok_or(InstallError::CurrentFormat)?;
        let updated = RootShapes::prepare(root, assembly, entities, definitions, budget)?;
        if let Some(updated) = &updated {
            Self::validate_covers(
                &updated.covers,
                self.roots
                    .iter()
                    .filter(|(id, _)| *id != &root.id)
                    .flat_map(|(_, shape)| &shape.covers),
            )?;
        }
        let capacity = self
            .roots
            .len()
            .checked_add(usize::from(
                updated.is_some() && !self.roots.contains_key(&root.id),
            ))
            .ok_or(InstallError::Capacity)?;
        let admitted = map_storage::<String, Arc<RootShapes>>(capacity)
            .and_then(|bytes| {
                self.roots
                    .keys()
                    .try_fold(bytes, |bytes, id| bytes.checked_add(id.len()))
            })
            .and_then(|bytes| {
                bytes.checked_add(root.id.len() + size_of::<Self>() + 3 * size_of::<usize>())
            })
            .ok_or(InstallError::Capacity)?;
        let storage = budget
            .reserve(admitted)
            .map_err(|_| InstallError::Capacity)?;
        let mut roots = IndexMap::with_capacity(capacity);
        roots.extend(
            self.roots
                .iter()
                .map(|(id, shape)| (id.clone(), shape.clone())),
        );
        if let Some(updated) = updated {
            roots.insert(root.id.clone(), updated);
        } else {
            roots.shift_remove(&root.id);
        }
        Ok(Arc::new(Self {
            revision,
            passages: Self::index_passages(&roots, budget)?,
            roots,
            walls: self.walls.clone(),
            barriers: self.barriers.clone(),
            _storage: budget
                .adopt_record(storage)
                .map_err(|_| InstallError::Capacity)?,
        }))
    }

    /// The next cut after a wall section appears or goes. Every assembly and scenery barrier stays as it is.
    pub(crate) fn with_walls(
        base: u64, before: Option<&Self>, walls: Option<Arc<Walls>>, budget: &ByteBudget,
    ) -> Result<Arc<Self>, InstallError> {
        let revision = before.map_or(base, Self::revision).checked_add(1)
            .filter(|revision| *revision <= crate::identity::MAX_SAFE_INTEGER)
            .ok_or(InstallError::CurrentFormat)?;
        let roots = before.map(|scene| scene.roots.clone()).unwrap_or_default();
        let barriers = before.and_then(|scene| scene.barriers.clone());
        let bytes = map_storage::<String, Arc<RootShapes>>(roots.capacity())
            .and_then(|bytes| roots.keys().try_fold(bytes, |bytes, id| bytes.checked_add(id.capacity())))
            .and_then(|bytes| bytes.checked_add(size_of::<Self>() + 2 * size_of::<usize>()))
            .ok_or(InstallError::Capacity)?;
        Ok(Arc::new(Self {
            revision,
            passages: Self::index_passages(&roots, budget)?,
            roots,
            walls,
            barriers,
            _storage: budget.reserve_record(bytes).map_err(|_| InstallError::Capacity)?,
        }))
    }

    /// The next cut after a solid scenery object changes kind. Assemblies and low walls stay as they are.
    pub(crate) fn with_barriers(
        base: u64, before: Option<&Self>, barriers: Option<Arc<SceneryBarriers>>, budget: &ByteBudget,
    ) -> Result<Arc<Self>, InstallError> {
        let revision = before.map_or(base, Self::revision).checked_add(1)
            .filter(|revision| *revision <= crate::identity::MAX_SAFE_INTEGER)
            .ok_or(InstallError::CurrentFormat)?;
        let roots = before.map(|scene| scene.roots.clone()).unwrap_or_default();
        let walls = before.and_then(|scene| scene.walls.clone());
        let bytes = map_storage::<String, Arc<RootShapes>>(roots.capacity())
            .and_then(|bytes| roots.keys().try_fold(bytes, |bytes, id| bytes.checked_add(id.capacity())))
            .and_then(|bytes| bytes.checked_add(size_of::<Self>() + 2 * size_of::<usize>()))
            .ok_or(InstallError::Capacity)?;
        Ok(Arc::new(Self {
            revision,
            passages: Self::index_passages(&roots, budget)?,
            roots,
            walls,
            barriers,
            _storage: budget.reserve_record(bytes).map_err(|_| InstallError::Capacity)?,
        }))
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) fn install(
        base: u64,
        delta: u64,
        entities: &EntityStore,
        definitions: &RetainedDefinitions,
        spatial: &SpatialLayout,
        ground: &TravelGrid,
        scenery_rules: Option<&SceneryRules>,
        scenery_changes: &ScheduledRows<SceneryChange>,
        epsilon: f64,
        budget: &ByteBudget,
    ) -> Result<Option<Arc<Self>>, InstallError> {
        let walls = Walls::prepare(entities, definitions, ground, &[], budget)?;
        let barriers = SceneryBarriers::prepare(spatial, scenery_rules, scenery_changes, epsilon, budget)?;
        if delta == 0 {
            if walls.is_some() || entities
                .ordered_ids()
                .any(|id| entities.get(id).is_some_and(|e| e.assembly.is_some()))
            {
                return Err(InstallError::CurrentFormat);
            }
            let Some(barriers) = barriers else {
                return Ok(None);
            };
            let roots = IndexMap::new();
            let bytes = size_of::<Self>() + 2 * size_of::<usize>();
            return Ok(Some(Arc::new(Self {
                revision: base,
                passages: Self::index_passages(&roots, budget)?,
                roots,
                walls: None,
                barriers: Some(barriers),
                _storage: budget.reserve_record(bytes).map_err(|_| InstallError::Capacity)?,
            })));
        }
        let revision = base
            .checked_add(delta)
            .filter(|&r| r <= crate::identity::MAX_SAFE_INTEGER)
            .ok_or(InstallError::CurrentFormat)?;
        let roots = || {
            entities
                .ordered_ids()
                .filter_map(|id| entities.get(id))
                .filter(|e| e.assembly.is_some())
        };
        let count = roots().count();
        let root_bytes = map_storage::<String, Arc<RootShapes>>(count)
            .and_then(|sum| roots().try_fold(sum, |n, e| n.checked_add(e.id.len())))
            .and_then(|n| n.checked_add(size_of::<Self>() + 3 * size_of::<usize>()))
            .ok_or(InstallError::Capacity)?;
        let mut owned = budget
            .reserve(root_bytes)
            .map_err(|_| InstallError::Capacity)?;
        let mut table = IndexMap::with_capacity(count);
        for root in roots() {
            let assembly = root
                .assembly
                .as_deref()
                .ok_or(InstallError::CurrentFormat)?;
            if let Some(shapes) =
                RootShapes::prepare(root, assembly, entities, definitions, budget)?
            {
                Self::validate_covers(
                    &shapes.covers,
                    table
                        .values()
                        .flat_map(|entry: &Arc<RootShapes>| &entry.covers),
                )?;
                table.insert(root.id.clone(), shapes);
            }
        }
        let actual = map_storage::<String, Arc<RootShapes>>(table.capacity())
            .and_then(|sum| {
                table
                    .keys()
                    .try_fold(sum, |n, id| n.checked_add(id.capacity()))
            })
            .and_then(|n| n.checked_add(size_of::<Self>() + 3 * size_of::<usize>()))
            .ok_or(InstallError::Capacity)?;
        if actual > owned.bytes() {
            return Err(InstallError::Capacity);
        }
        owned.resize(actual).map_err(|_| InstallError::Capacity)?;
        Ok(Some(Arc::new(Self {
            revision,
            passages: Self::index_passages(&table, budget)?,
            roots: table,
            walls,
            barriers,
            _storage: budget
                .adopt_record(owned)
                .map_err(|_| InstallError::Capacity)?,
        })))
    }

    fn validate_covers<'a>(
        covers: &[Cover],
        previous: impl Clone + Iterator<Item = &'a Cover>,
    ) -> Result<(), InstallError> {
        for (index, cover) in covers.iter().enumerate() {
            if covers[..index].iter().any(|other| !cover.compatible(other))
                || previous.clone().any(|other| !cover.compatible(other))
            {
                return Err(InstallError::CurrentFormat);
            }
        }
        Ok(())
    }
}
impl RootShapes {
    fn prepare(
        root: &Entity,
        assembly: &Assembly,
        entities: &EntityStore,
        definitions: &RetainedDefinitions,
        budget: &ByteBudget,
    ) -> Result<Option<Arc<Self>>, InstallError> {
        if assembly.retirement().is_some() {
            return Ok(None);
        }
        let family = definitions
            .structures
            .get(&assembly.family().id)
            .ok_or(InstallError::DefinitionPin)?;
        let label_bytes = match &family.rules {
            FamilyRules::Boundary(b) => {
                [&b.materials.post, &b.materials.panel, &b.materials.binding]
                    .into_iter()
                    .map(String::len)
                    .max()
                    .unwrap_or(0)
            }
            FamilyRules::Shelter(s) => s.materials.post.len().max(s.materials.cover.len()),
        };
        // At most one shape per physical part and four boxes per shape (the aperture).
        let (count, id_bytes) = match assembly {
            Assembly::Shelter { parts, .. } => (
                parts.len(),
                parts
                    .keys()
                    .try_fold(0usize, |n, id| n.checked_add(id.len())),
            ),
            Assembly::Boundary { parts, .. } => (
                parts.len(),
                parts
                    .keys()
                    .try_fold(0usize, |n, id| n.checked_add(id.len())),
            ),
        };
        if count == 0 {
            return Ok(None);
        }
        let cover_count = match assembly {
            Assembly::Shelter { parts, .. } => parts
                .values()
                .filter(|part| part.role == super::ShelterRole::Cover)
                .count(),
            Assembly::Boundary { .. } => 0,
        };
        let (gates, passage_bytes) = match assembly {
            Assembly::Boundary { sections, .. } => sections
                .values()
                .filter_map(|section| match section {
                    super::Section::Gate(gate) => Some(gate),
                    _ => None,
                })
                .try_fold((0usize, 0usize), |(count, bytes), gate| {
                    Some((
                        count.checked_add(1)?,
                        bytes
                            .checked_add(size_of::<Passage>())?
                            .checked_add(gate.id.len())?
                            .checked_add(root.id.len())?,
                    ))
                })
                .ok_or(InstallError::Capacity)?,
            _ => (0, 0),
        };
        let cover_bytes = (size_of::<Cover>() + Cover::HEAP_BOUND)
            .checked_mul(cover_count)
            .ok_or(InstallError::Capacity)?;
        let bound = (size_of::<SpatialBlocker>() + 4 * size_of::<Bounds>())
            .checked_add(label_bytes)
            .and_then(|per| per.checked_mul(count))
            .and_then(|n| n.checked_add(id_bytes?))
            .and_then(|n| n.checked_add(passage_bytes))
            .and_then(|n| n.checked_add(cover_bytes + if cover_count > 0 { id_bytes? } else { 0 }))
            .and_then(|n| n.checked_add(size_of::<Self>() + 3 * size_of::<usize>()))
            .ok_or(InstallError::Capacity)?;
        let mut admit = budget.reserve(bound).map_err(|_| InstallError::Capacity)?;
        let mut blockers = Vec::with_capacity(count);
        let mut covers = Vec::with_capacity(cover_count);
        let mut passages = Vec::with_capacity(gates);
        assembly.append_solids(
            root,
            entities,
            definitions,
            &mut blockers,
            &mut covers,
            &mut passages,
        )?;
        let bytes = blockers
            .heap_bytes()
            .and_then(|n| n.checked_add(covers.heap_bytes()?))
            .and_then(|n| n.checked_add(passages.heap_bytes()?))
            .and_then(|n| n.checked_add(size_of::<Self>() + 3 * size_of::<usize>()))
            .ok_or(InstallError::Capacity)?;
        if bytes > admit.bytes() {
            return Err(InstallError::Capacity);
        }
        admit.resize(bytes).map_err(|_| InstallError::Capacity)?;
        let footprint = blockers
            .iter()
            .map(|s| {
                [
                    s.bounds.min.x,
                    s.bounds.min.z,
                    s.bounds.max.x,
                    s.bounds.max.z,
                ]
            })
            .reduce(|[x, z, r, f], [a, b, c, d]| [x.min(a), z.min(b), r.max(c), f.max(d)]);
        Ok(Some(Arc::new(Self {
            footprint,
            blockers,
            covers,
            passages,
            _storage: budget
                .adopt_record(admit)
                .map_err(|_| InstallError::Capacity)?,
        })))
    }
}
