//! The immutable provider map keeps its actual allocation custody in the same
//! shared owner. Detached setup JSON owns a separately funded copy; a runtime
//! never lends a mutable geometry graph to Node or drops custody at acceptance.
use super::*;
use crate::host::retained_size::{HeapBytes, heap_record};
use crate::host::{ByteBudget, ByteReservation, CapacityError, ResidentReservation};
use std::{
    mem::{align_of, size_of},
    ops::Deref,
    sync::Arc,
};

heap_record!(GeometryMap {
    tiles,
    terrain,
    spatial
});
heap_record!(TerrainDefinition {
    solid,
    presentation
});
heap_record!(TerrainSolid { material, name });
heap_record!(TerrainPresentation {
    color,
    overview_color,
    pattern_colors,
    bank_colors,
    glint_colors
});
heap_record!(SpatialLayout {
    map_navigation,
    surfaces,
    blockers,
    levels,
    scenery,
    passages
});
heap_record!(WalkableSurface {
    id,
    name,
    level_id,
    material
});
heap_record!(SpatialBlocker {
    id,
    boxes,
    material
});
heap_record!(SpatialLevel { id, name });
heap_record!(SceneryInstance { id, appearance });
impl HeapBytes for Bounds {
    fn heap_bytes(&self) -> Option<usize> {
        Some(0)
    }
}

pub struct OwnedGeometry {
    value: GeometryMap,
    pub travel: Arc<travel::TravelGrid>,
    pub(crate) passage_index: passages::PassageIndex,
    _storage: ResidentReservation,
}
impl Deref for OwnedGeometry {
    type Target = GeometryMap;
    fn deref(&self) -> &Self::Target {
        &self.value
    }
}
impl Serialize for OwnedGeometry {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        self.value.serialize(serializer)
    }
}
impl OwnedGeometry {
    pub(crate) fn from_storage(
        value: GeometryMap,
        mut construction: ByteReservation,
        budget: &ByteBudget,
        passage_index: passages::PassageIndex,
    ) -> Result<Arc<Self>, CapacityError> {
        let bytes = value
            .heap_bytes()
            .and_then(|n| {
                n.checked_add(size_of::<Self>() + 2 * size_of::<usize>() + align_of::<Self>() - 1)
            })
            .ok_or(CapacityError)?;
        // The row owner funded both the split JSON assembly and its typed
        // conversion before decoding. Move that same admission into custody.
        if bytes > construction.bytes() {
            return Err(CapacityError);
        }
        construction.resize(bytes)?;
        let travel_bytes = travel::TravelGrid::storage_bytes(&value).ok_or(CapacityError)?;
        construction.merge(budget.reserve(travel_bytes)?)?;
        let travel = Arc::new(travel::TravelGrid::new(&value));
        let storage = budget.adopt_record(construction)?;
        Ok(Arc::new(Self {
            value,
            travel,
            passage_index,
            _storage: storage,
        }))
    }
}
