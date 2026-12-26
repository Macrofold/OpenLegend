//! Low walls: one section fills one square metre of ground.
//!
//! - A section never stops a walker. It makes its square slow to cross, so every route,
//!   quote and step prices it through the same ground grid (`TravelGrid::slow`). Anyone
//!   who stops on it can act as usual: an attacker who had to climb off first could
//!   stand there for ever.
//! - It stops sight and shots up to its own height. Its shape reaches toward the
//!   sections beside it, so a line has no holes and no section stores a direction.
//!   The player's view draws the same shape from the same rule.
//! - All sections form one immutable cut inside `StructureScene`. A finished or removed
//!   section makes the next cut, and an older reader keeps its own.
use super::Definition;
use crate::geometry::{SpatialBlocker, travel::TravelGrid};
use crate::host::{ByteBudget, ResidentReservation, retained_size::HeapBytes};
use crate::install::{InstallError, RetainedDefinitions};
use crate::scenery::SceneryProduct;
use crate::state::{Bounds, EntityStore, Point, SurfacePoint};
use serde::Deserialize;
use std::{collections::HashMap, mem::size_of, sync::Arc};

/// Everyone nearby keeps noticing each section, like any other thing in view, and laying
/// one rebuilds the shapes of them all (NRD-L21).
const MOST_SECTIONS: usize = 200;
/// Sections this far above or below each other don't join up.
const JOIN_METRES: f64 = 0.6;
/// The shape reaches into the ground, because the ground may slope under it.
const FOOT_METRES: f64 = 0.3;
/// The top of the shape stays below the top of the body, so that a section can be seen
/// from above and along its line.
const CREST_METRES: f64 = 0.05;

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Rules {
    /// Pace on the section's square, as a share of the pace on the ground below it.
    pub crossing_pace: f64,
    pub thickness_metres: f64,
    /// Loose material that is left when a tree breaks the section.
    pub broken: SceneryProduct,
}

impl Rules {
    pub(super) fn valid(&self, definition: &Definition) -> bool {
        let [material] = definition.inputs.as_slice() else {
            return false;
        };
        0.0 < self.crossing_pace && self.crossing_pace <= 1.0
            && 0.0 < self.thickness_metres && self.thickness_metres < 2.0 * definition.radius_metres
            && definition.height_metres > CREST_METRES
            && self.broken.item == material.definition.id
            && self.broken.quantity <= material.quantity
            && self.broken.valid()
    }
}

/// The square of ground that a site names, when it names exactly one.
pub(crate) fn cell(site: Point) -> Option<[i64; 2]> {
    (site.x == site.x.round() && site.z == site.z.round())
        .then_some([site.x as i64, site.z as i64])
}

/// Whether this place can hold a section at all. The player's view marks whole squares,
/// so anything else is a mistaken request.
pub(crate) fn valid_site(definition: &Definition, site: &SurfacePoint) -> bool {
    definition.wall.is_none() || cell(site.point()).is_some()
}

pub struct Walls {
    blockers: Vec<SpatialBlocker>,
    travel: Arc<TravelGrid>,
    _storage: ResidentReservation,
}

struct Section<'a> {
    id: &'a str,
    at: Point,
    height: f64,
    rules: &'a Rules,
    material: &'a str,
}

impl Walls {
    /// `leaving` names sections that are about to leave the world.
    pub(crate) fn prepare(
        entities: &EntityStore,
        definitions: &RetainedDefinitions,
        ground: &TravelGrid,
        leaving: &[String],
        budget: &ByteBudget,
    ) -> Result<Option<Arc<Self>>, InstallError> {
        if !definitions.hearths.values().any(|row| row.definition.wall.is_some()) {
            return Ok(None);
        }
        let mut sections = HashMap::new();
        for id in entities.ordered_ids().filter(|id| !leaving.iter().any(|gone| gone == id)) {
            let Some((entity, placed)) = entities.get(id)
                .and_then(|entity| Some((entity, entity.hearth.as_ref()?)))
            else {
                continue;
            };
            let definition = &definitions.hearths.get(&placed.definition.id)
                .ok_or(InstallError::DefinitionPin)?.definition;
            let Some(rules) = &definition.wall else {
                continue;
            };
            let at = entity.world_position().ok_or(InstallError::CurrentFormat)?;
            let section = Section {
                id: &entity.id,
                at,
                height: definition.height_metres,
                rules,
                material: &definition.inputs[0].definition.id,
            };
            if sections.insert(cell(at).ok_or(InstallError::CurrentFormat)?, section).is_some() {
                return Err(InstallError::CurrentFormat);
            }
        }
        if sections.is_empty() {
            return Ok(None);
        }
        let mut cells: Vec<_> = sections.keys().copied().collect();
        cells.sort_unstable();
        let blockers: Vec<_> = cells.iter().map(|cell| blocker(&sections, *cell)).collect();
        let travel = ground.slow(cells.iter()
            .map(|cell| (*cell, sections[cell].rules.crossing_pace)).collect());
        let bytes = size_of::<Self>() + 4 * size_of::<usize>() + size_of::<TravelGrid>()
            + blockers.heap_bytes().ok_or(InstallError::Capacity)?
            + travel.heap_bytes();
        Ok(Some(Arc::new(Self {
            blockers,
            travel: Arc::new(travel),
            _storage: budget.reserve_record(bytes).map_err(|_| InstallError::Capacity)?,
        })))
    }

    /// Whether the world already holds as much wall as it can.
    pub(crate) fn full(&self) -> bool {
        self.blockers.len() >= MOST_SECTIONS
    }

    pub fn blockers(&self) -> &[SpatialBlocker] {
        &self.blockers
    }

    pub fn travel(&self) -> &Arc<TravelGrid> {
        &self.travel
    }
}

/// A middle piece with an arm toward every section beside it. The end of a line reaches
/// straight on, and a section that stands alone runs east and west.
fn blocker(sections: &HashMap<[i64; 2], Section<'_>>, cell: [i64; 2]) -> SpatialBlocker {
    let section = &sections[&cell];
    let [x, z] = cell;
    let joined = |dx: i64, dz: i64| {
        sections.get(&[x + dx, z + dz])
            .is_some_and(|other| (other.at.y - section.at.y).abs() <= JOIN_METRES)
    };
    // East, west, south, north.
    let mut arms = [joined(1, 0), joined(-1, 0), joined(0, 1), joined(0, -1)];
    match arms.iter().filter(|arm| **arm).count() {
        0 => arms[..2].fill(true),
        1 if arms[0] || arms[1] => arms[..2].fill(true),
        1 => arms[2..].fill(true),
        _ => {}
    }
    let half = section.rules.thickness_metres / 2.0;
    let (low, high) = (section.at.y - FOOT_METRES, section.at.y + section.height - CREST_METRES);
    let piece = |left: f64, right: f64, near: f64, far: f64| Bounds {
        min: Point { x: section.at.x + left, y: low, z: section.at.z + near },
        max: Point { x: section.at.x + right, y: high, z: section.at.z + far },
    };
    let [east, west, south, north] = arms;
    let along = (if west { -0.5 } else { -half }, if east { 0.5 } else { half });
    let across = (if north { -0.5 } else { -half }, if south { 0.5 } else { half });
    let mut boxes = vec![piece(along.0, along.1, -half, half)];
    if north || south {
        boxes.push(piece(-half, half, across.0, across.1));
    }
    SpatialBlocker {
        id: section.id.to_owned(),
        bounds: piece(along.0, along.1, across.0, across.1),
        boxes: Some(boxes),
        panel: None,
        non_walkable: None,
        movement: false,
        sight: true,
        acoustic_transmission: 1.0,
        material: section.material.to_owned(),
    }
}
