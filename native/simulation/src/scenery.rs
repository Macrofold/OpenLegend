//! Objects of the public map that people can work on: trees, stumps, loose rock.
//!
//! - The map's own list never changes. A saved row says how one object differs from it,
//!   so an untouched forest costs nothing to save, send or simulate.
//! - The engine knows only authored kinds. A kind may take work, fall, leave supplies and
//!   turn into another kind. Its name means nothing here.
//! - Progress belongs to the object. Helpers add up and stopping loses nothing.
//! - A strip is the ground a falling object covers. It ignores height, so someone on a
//!   ledge above it counts as in it. That errs towards warning people.
//! docs/projects/destructible-environment-tech-design.md
use crate::{
    execution::ExecutionError,
    geometry::{PlacementStance, SceneryInstance, SightRay, SpatialBlocker, SpatialLayout},
    host::{
        ByteBudget, ResidentReservation,
        retained_size::{HeapBytes, heap_record},
    },
    install::{DefinitionIdentity, InstallError, RetainedDefinitions},
    scheduled::{Scheduled, ScheduledRows},
    simulation::{InstalledWorld, PhysicalState, SimulationState},
    state::{Bounds, Point, SurfacePoint},
    worlds::InstalledActionMessage,
};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use std::{mem::size_of, sync::Arc};

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SceneryLook {
    pub appearance: String,
    pub height: f64,
    pub width: f64,
}
#[derive(Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SceneryProduct {
    pub item: String,
    pub name: String,
    pub name_form: String,
    pub appearance: String,
    pub quantity: u64,
    pub work_seconds: f64,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub keep_seconds: Option<f64>,
}
impl SceneryProduct {
    /// Its item is the caller's to check. A supply keeps this name, and a world with a
    /// bad one never loads again.
    pub(crate) fn valid(&self) -> bool {
        let positive = |value: f64| value.is_finite() && value > 0.0;
        crate::narration::valid_name_parts(&self.name.as_str().into(), Some(&self.name_form), None)
            && self.quantity > 0
            && positive(self.work_seconds)
            && self.keep_seconds.is_none_or(positive)
    }
}
#[derive(Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SceneryFalling {
    pub warning_seconds: f64,
    pub fall_seconds: f64,
    pub trunk_width: f64,
    pub trunk_harm: f64,
    pub crown_harm: f64,
    /// Whether its trunk is heavy enough to scatter a low wall.
    pub breaks_walls: bool,
    pub cracks: String,
    /// Shown to a player who stands where it will land.
    pub warns: String,
    pub lands: String,
    /// What a hurt person's history calls it.
    pub harm: String,
    pub anyway_label: String,
    pub anyway_description: String,
}
#[derive(Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SceneryWork {
    pub label: String,
    pub title: String,
    pub description: String,
    pub starts: String,
    pub done: String,
    pub finished: String,
    pub seconds: f64,
    pub tools: IndexMap<String, f64>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub bare_hands: Option<f64>,
    pub needs: String,
    pub radius: f64,
    pub height: f64,
    pub products: Vec<SceneryProduct>,
    pub becomes: String,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub falls: Option<SceneryFalling>,
}
#[derive(Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SceneryGrowth {
    pub into: String,
    pub seconds: f64,
    /// Each place waits its own fixed share of this in addition.
    pub spread_seconds: f64,
}
#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ScenerySolid {
    /// Half-extents along world X and Z in metres; allows spanning a passage wall-to-wall
    /// while keeping the face behind `work.radius` so a worker's reach ray stays clear.
    pub half_x: f64,
    pub half_z: f64,
    pub height: f64,
    pub movement: bool,
    pub sight: bool,
    pub acoustic_transmission: f64,
    pub material: String,
}
#[derive(Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SceneryKind {
    pub name: String,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub look: Option<SceneryLook>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub work: Option<SceneryWork>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub grows: Option<SceneryGrowth>,
    #[serde(default, deserialize_with = "crate::values::deserialize_nullable")]
    pub solid: Option<ScenerySolid>,
}
#[derive(Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SceneryMatch {
    below: f64,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    kind: Option<String>,
}
#[derive(Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SceneryEvents {
    pub worked: String,
    pub cracked: String,
    pub landed: String,
}
#[derive(Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SceneryRefusals {
    /// Carries the kind's own sentence.
    pub needs_tool_code: String,
    pub unavailable: InstalledActionMessage,
    pub falling: InstalledActionMessage,
    pub unreachable: InstalledActionMessage,
    /// A swing needs them beside it already.
    pub far: InstalledActionMessage,
    pub building: InstalledActionMessage,
    pub person: InstalledActionMessage,
}
#[derive(Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SceneryRules {
    id: String,
    version: u64,
    /// The most work credited in one step, so helpers overshoot by at most this.
    pub slice_seconds: f64,
    /// One stroke of a player's own, and how much faster it works than steady cutting.
    pub swing_seconds: f64,
    pub swing_rate: f64,
    pub wait_seconds: f64,
    pub clear_of_structures: f64,
    pub clear_of_bodies: f64,
    matches: IndexMap<String, Vec<SceneryMatch>>,
    kinds: IndexMap<String, SceneryKind>,
    /// Item to the seconds in which one picked piece grows back.
    pub refills: IndexMap<String, f64>,
    pub events: SceneryEvents,
    /// What a player reads after a stroke that leaves work to do.
    pub swung: InstalledActionMessage,
    /// How an NPC reads the choice to cut something down.
    pub choice: String,
    pub category: String,
    pub refusals: SceneryRefusals,
}
heap_record!(SceneryLook { appearance });
heap_record!(SceneryProduct { item, name, name_form, appearance });
heap_record!(SceneryFalling { cracks, warns, lands, harm, anyway_label, anyway_description });
heap_record!(SceneryWork {
    label, title, description, starts, done, finished, tools, needs, products, becomes, falls
});
heap_record!(SceneryGrowth { into });
heap_record!(ScenerySolid { material });
heap_record!(SceneryKind { name, look, work, grows, solid });
heap_record!(SceneryMatch { kind });
heap_record!(SceneryEvents { worked, cracked, landed });
heap_record!(SceneryRefusals {
    needs_tool_code, unavailable, falling, unreachable, far, building, person
});
heap_record!(SceneryRules { id, matches, kinds, refills, events, swung, choice, category, refusals });
crate::install::definition_layout!(SceneryRules;
    arrays [SceneryProduct, SceneryMatch];
    maps [SceneryKind, Vec<SceneryMatch>, f64]);

impl DefinitionIdentity for SceneryRules {
    fn definition_id(&self) -> &str {
        &self.id
    }
    fn definition_version(&self) -> u64 {
        self.version
    }
}

impl SceneryRules {
    /// Refuse a rule that would strand an object or leave a supply nobody can use.
    pub(crate) fn valid(&self, definitions: &RetainedDefinitions) -> bool {
        let positive = |value: f64| value.is_finite() && value > 0.0;
        let not_negative = |value: f64| value.is_finite() && value >= 0.0;
        let item = |id: &str| definitions.items.contains_key(id);
        let kind = |id: &str| self.kinds.contains_key(id);
        positive(self.slice_seconds)
            && positive(self.swing_seconds)
            && positive(self.swing_rate)
            && positive(self.wait_seconds)
            && not_negative(self.clear_of_structures)
            && not_negative(self.clear_of_bodies)
            && self.refills.iter().all(|(id, seconds)| item(id) && positive(*seconds))
            && self.matches.values().flatten().all(|entry| {
                positive(entry.below) && entry.kind.as_deref().is_none_or(kind)
            })
            && [&self.events.worked, &self.events.cracked, &self.events.landed]
                .into_iter()
                .all(|id| crate::values::is_safe_record_id(id))
            && self.kinds.iter().all(|(id, value)| {
                crate::values::is_safe_record_id(id)
                    && value.look.as_ref().is_none_or(|look| positive(look.height) && positive(look.width))
                    && value.grows.as_ref().is_none_or(|growth| {
                        kind(&growth.into) && positive(growth.seconds) && not_negative(growth.spread_seconds)
                    })
                    && value.solid.as_ref().is_none_or(|solid| {
                        [solid.half_x, solid.half_z, solid.height].into_iter().all(positive)
                            && solid.acoustic_transmission.is_finite()
                            && (0.0..=1.0).contains(&solid.acoustic_transmission)
                            && crate::values::is_safe_record_id(&solid.material)
                    })
                    && value.work.as_ref().is_none_or(|work| {
                        kind(&work.becomes)
                            && [work.seconds, work.radius, work.height].into_iter().all(positive)
                            && work.bare_hands.is_none_or(positive)
                            && (work.bare_hands.is_some() || !work.tools.is_empty())
                            && work.tools.iter().all(|(id, speed)| item(id) && positive(*speed))
                            && work.products.iter().all(|product| {
                                item(&product.item) && product.valid()
                            })
                            && work.falls.as_ref().is_none_or(|fall| {
                                [fall.fall_seconds, fall.trunk_width].into_iter().all(positive)
                                    && [fall.warning_seconds, fall.trunk_harm, fall.crown_harm]
                                        .into_iter()
                                        .all(not_negative)
                            })
                    })
            })
    }

    /// Which kind an untouched object is. Most scenery, such as grass, is none.
    fn original(&self, object: &SceneryInstance) -> Option<(&str, &SceneryKind)> {
        let id = self.matches.get(&object.appearance)?
            .iter()
            .find(|entry| object.height < entry.below)?
            .kind
            .as_deref()?;
        self.kind(id)
    }
    pub(crate) fn kind(&self, id: &str) -> Option<(&str, &SceneryKind)> {
        self.kinds.get_key_value(id).map(|(id, kind)| (id.as_str(), kind))
    }
}

/// Immutable cut of every solid scenery barrier currently standing (e.g. a clearable fall).
/// Carried inside `StructureScene` beside low walls so movement, sight, hearing and routing
/// share one authoritative snapshot, and clearing the scenery opens the passage in one step.
pub struct SceneryBarriers {
    blockers: Vec<SpatialBlocker>,
    _storage: ResidentReservation,
}

/// Reaches slightly below the foot so sloped ground leaves no hairline gap beneath a barrier.
const BARRIER_FOOT_METRES: f64 = 0.1;

impl SceneryBarriers {
    pub(crate) fn prepare(
        spatial: &SpatialLayout,
        rules: Option<&SceneryRules>,
        changes: &ScheduledRows<SceneryChange>,
        epsilon: f64,
        budget: &ByteBudget,
    ) -> Result<Option<Arc<Self>>, InstallError> {
        let Some(rules) = rules.filter(|rules| rules.kinds.values().any(|kind| kind.solid.is_some()))
        else {
            return Ok(None);
        };
        let mut blockers = Vec::new();
        for original in spatial.scenery.iter().flatten() {
            let kind = match changes.get(&original.id) {
                Some(change) => rules.kind(&change.kind).ok_or(InstallError::CurrentFormat)?.1,
                None => {
                    let Some((_, kind)) = rules.original(original) else {
                        continue;
                    };
                    if !spatial.surfaces.iter().any(|surface| {
                        surface.contains_xz(original.position.x, original.position.z, epsilon)
                    }) {
                        continue;
                    }
                    kind
                }
            };
            let Some(solid) = &kind.solid else {
                continue;
            };
            let at = original.position;
            blockers.push(SpatialBlocker {
                id: format!("scenery-solid:{}", original.id),
                bounds: Bounds {
                    min: Point {
                        x: at.x - solid.half_x,
                        y: at.y - BARRIER_FOOT_METRES,
                        z: at.z - solid.half_z,
                    },
                    max: Point {
                        x: at.x + solid.half_x,
                        y: at.y + solid.height,
                        z: at.z + solid.half_z,
                    },
                },
                boxes: None,
                panel: None,
                non_walkable: None,
                movement: solid.movement,
                sight: solid.sight,
                acoustic_transmission: solid.acoustic_transmission,
                material: solid.material.clone(),
            });
        }
        if blockers.is_empty() {
            return Ok(None);
        }
        let bytes = size_of::<Self>()
            .checked_add(3 * size_of::<usize>())
            .and_then(|n| n.checked_add(blockers.heap_bytes()?))
            .ok_or(InstallError::Capacity)?;
        Ok(Some(Arc::new(Self {
            blockers,
            _storage: budget.reserve_record(bytes).map_err(|_| InstallError::Capacity)?,
        })))
    }

    pub fn blockers(&self) -> &[SpatialBlocker] {
        &self.blockers
    }
}

/// A fall is public from its crack, so the client can warn and turn the tree in time.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SceneryFall {
    pub by: String,
    /// Where the last cut was made. It falls directly away from here.
    pub from: Point,
    pub starts_at: f64,
    pub lands_at: f64,
}
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SceneryChange {
    pub id: String,
    pub kind: String,
    /// Still drawn exactly as the map made it.
    pub original: bool,
    pub work: f64,
    pub next_at: Option<f64>,
    pub fall: Option<SceneryFall>,
}
heap_record!(SceneryFall { by });
heap_record!(SceneryChange { id, kind, fall });

impl Scheduled for SceneryChange {
    fn id(&self) -> &str {
        &self.id
    }
    fn next_at(&self) -> Option<f64> {
        self.next_at
    }
}
impl SceneryChange {
    pub(crate) fn valid(&self, installed: &InstalledWorld) -> bool {
        let Some((_, kind)) = rules(installed).and_then(|rules| rules.kind(&self.kind)) else {
            return false;
        };
        original(installed, &self.id).is_some()
            && self.work.is_finite()
            && self.work >= 0.0
            && self.fall.as_ref().is_none_or(|fall| {
                kind.work.as_ref().is_some_and(|work| work.falls.is_some())
                    && self.next_at == Some(fall.lands_at)
                    && fall.starts_at <= fall.lands_at
                    && [fall.from.x, fall.from.y, fall.from.z, fall.starts_at]
                        .into_iter()
                        .all(f64::is_finite)
            })
    }
}

/// How someone goes about the work.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Manner {
    /// Work until it is done, and drop a tree clear of buildings.
    Steady,
    /// Work until it is done, whatever a tree would hit.
    Anyway,
    /// One stroke of a player's own, from where they stand. They work faster and
    /// nothing holds their last cut back.
    Swing,
}

/// What the working character does to one object. Saved with the action.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Binding {
    pub target: String,
    /// The kind when the work began. Another kind means that somebody finished first.
    pub kind: String,
    /// Where the tool meets it, once a side is chosen.
    pub point: Option<Point>,
    pub manner: Manner,
}
heap_record!(Binding { target, kind });

/// A saved step reads its object, the kind it began with and where to stand.
pub(crate) fn valid_saved(installed: &InstalledWorld, action: &crate::state::Action) -> bool {
    let Some(work) = action.scenery_work.as_deref() else {
        return false;
    };
    original(installed, &work.target).is_some()
        && rules(installed).and_then(|rules| rules.kind(&work.kind))
            .is_some_and(|(_, kind)| kind.work.is_some())
        && work.point.is_some() == action.destination.is_some()
        && work.point.is_none_or(|at| [at.x, at.y, at.z].into_iter().all(f64::is_finite))
        && action.destination.as_ref().is_none_or(|stance| {
            installed.geometry.spatial.surfaces.iter().any(|surface| surface.id == stance.surface_id)
        })
        && action.total_seconds.is_finite()
        && (0.0..=action.total_seconds).contains(&action.remaining_seconds)
}

/// Places around an object where this actor could stand and reach it. A tree falls away
/// from its feller, so steady work leaves out the sides that would drop it on a building.
pub(crate) fn work_points(
    state: &SimulationState,
    actor: &crate::state::Entity,
    binding: &Binding,
) -> Result<Vec<PlacementStance>, ExecutionError> {
    let (installed, physical) = (&state.installed, &state.physical);
    let Some((object, work)) = object(installed, physical, &binding.target)
        .filter(|object| object.kind_id == binding.kind)
        .and_then(|object| Some((object, object.open_work()?)))
    else {
        return Ok(Vec::new());
    };
    let centre = object.original.position;
    let body = actor.travel_body_profile().radius;
    let distance = work.radius + body + SWING_METRES;
    let mut points = places_around(state, actor, binding, object, work, distance)?;
    // Nobody walks round a person who stands still, so a helper needs a place of their own.
    // With one taken, also offer a ring one body farther out, which is still within reach.
    // It is just too close to be used straight behind someone.
    let behind = distance + 2.0 * body;
    let room = 2.0 * body + STANCE_GAP_METRES;
    let taken = taken_places(state, actor, &binding.target, centre, behind + room);
    let free = |place: &PlacementStance| taken.iter()
        .all(|at| (at.x - place.stance.x).hypot(at.z - place.stance.z) >= room);
    if !points.iter().all(free) {
        let mut open = places_around(state, actor, binding, object, work, behind)?;
        open.retain(free);
        open.extend(points.iter().filter(|place| free(place)).cloned());
        if !open.is_empty() {
            points = open;
        }
    }
    Ok(points)
}

/// Where others stand near an object, and where those who are on their way to work on it
/// will stand.
fn taken_places(
    state: &SimulationState,
    actor: &crate::state::Entity,
    target: &str,
    centre: Point,
    within: f64,
) -> Vec<Point> {
    let physical = &state.physical;
    let standing = physical.bodies.candidates(centre, within).into_iter()
        .filter_map(|(_, handle)| physical.entities.resolve(handle))
        .filter(|other| other.id != actor.id && (other.actor.is_some() || other.animal.is_some()))
        .filter_map(|other| other.world_position());
    let coming = state.temporal.actor_ids()
        .filter(|id| *id != actor.id.as_str())
        .filter_map(|id| physical.entities.get(id)?.actor.as_ref()?.action.as_ref())
        .filter(|action| action.scenery_work.as_deref().is_some_and(|work| work.target == target))
        .filter_map(|action| Some(action.destination.as_ref()?.point()));
    standing.chain(coming).collect()
}

/// The places at one distance from which the actor reaches the object.
fn places_around(
    state: &SimulationState,
    actor: &crate::state::Entity,
    binding: &Binding,
    object: SceneryObject<'_, '_>,
    work: &SceneryWork,
    distance: f64,
) -> Result<Vec<PlacementStance>, ExecutionError> {
    let (installed, physical) = (&state.installed, &state.physical);
    let centre = object.original.position;
    let mut points = Vec::with_capacity(STANCES);
    for index in 0..STANCES {
        let (z, x) = (std::f64::consts::TAU * index as f64 / STANCES as f64).sin_cos();
        let Some(stance) = ground_at(installed, Point {
            x: centre.x + x * distance,
            z: centre.z + z * distance,
            ..centre
        }) else {
            continue;
        };
        let point = Point {
            x: centre.x + x * work.radius,
            y: centre.y + work.height,
            z: centre.z + z * work.radius,
        };
        let reaches = crate::commands::gate_handle_ray(
            actor, stance.point(), point, installed.movement.interaction_radius(),
        ).is_some();
        let clear = match &work.falls {
            Some(falls) if binding.manner == Manner::Steady => {
                !object.strip(falls, stance.point()).hits_building(installed, physical)?
            }
            _ => true,
        };
        // A click in a fight must not walk someone off to a tree.
        let near = binding.manner != Manner::Swing
            || actor.world_position().is_some_and(|from| {
                crate::spatial::distance(from, stance.point()) <= installed.movement.interaction_radius()
            });
        if reaches && clear && near {
            points.push(PlacementStance { stance, point });
        }
    }
    Ok(points)
}
const STANCES: usize = 8;
const STANCE_GAP_METRES: f64 = 0.05;
/// Room between a worker's body and what they work on, for the arm, the tool and the spread
/// foot of a thick trunk.
const SWING_METRES: f64 = 0.5;

pub(crate) fn rules(installed: &InstalledWorld) -> Option<&SceneryRules> {
    installed.scenery.as_ref().map(|rules| rules.value())
}

/// Reads the map's whole public list, at most 4,096 rows. Callers do this for one
/// command, step or offer, never for each row of something else.
fn original<'a>(installed: &'a InstalledWorld, id: &str) -> Option<&'a SceneryInstance> {
    installed.geometry.spatial.scenery.as_ref()?.iter().find(|object| object.id == id)
}

/// `'w` is the installed world, which never changes. `'s` is the live state.
#[derive(Clone, Copy)]
pub(crate) struct SceneryObject<'w, 's> {
    pub original: &'w SceneryInstance,
    pub kind_id: &'w str,
    pub kind: &'w SceneryKind,
    pub change: Option<&'s SceneryChange>,
}
/// One object as it is now, or nothing when it takes no part in these rules.
pub(crate) fn object<'w, 's>(
    installed: &'w InstalledWorld,
    physical: &'s PhysicalState,
    id: &str,
) -> Option<SceneryObject<'w, 's>> {
    current(installed, physical, original(installed, id)?)
}
/// Objects within a distance as they are now, in the map's order. Reads its whole list,
/// so ask once for one place.
pub(crate) fn near<'w, 's>(
    installed: &'w InstalledWorld,
    physical: &'s PhysicalState,
    from: Point,
    within: f64,
) -> impl Iterator<Item = (f64, SceneryObject<'w, 's>)> {
    installed.geometry.spatial.scenery.iter().flatten().filter_map(move |original| {
        let distance = crate::spatial::distance(from, original.position);
        (distance <= within)
            .then(|| current(installed, physical, original))?
            .map(|object| (distance, object))
    })
}
fn current<'w, 's>(
    installed: &'w InstalledWorld,
    physical: &'s PhysicalState,
    original: &'w SceneryInstance,
) -> Option<SceneryObject<'w, 's>> {
    let rules = rules(installed)?;
    let change = physical.scenery.get(&original.id);
    let (kind_id, kind) = match change {
        Some(change) => rules.kind(&change.kind)?,
        None => {
            let kind = rules.original(original)?;
            // Nobody can reach what stands off the walkable ground, so it stays scenery.
            ground_at(installed, original.position)?;
            kind
        }
    };
    Some(SceneryObject { original, kind_id, kind, change })
}

impl<'w> SceneryObject<'w, '_> {
    /// Height and width as drawn now.
    pub(crate) fn size(&self) -> (f64, f64) {
        match (&self.kind.look, self.change) {
            (Some(look), Some(change)) if !change.original => (look.height, look.width),
            _ => (self.original.height, self.original.width),
        }
    }
    /// Its saved row, or the one that an untouched object starts with.
    pub(crate) fn row(&self) -> SceneryChange {
        self.change.cloned().unwrap_or_else(|| SceneryChange {
            id: self.original.id.clone(),
            kind: self.kind_id.into(),
            original: true,
            work: 0.0,
            next_at: None,
            fall: None,
        })
    }
    pub(crate) fn work_done(&self) -> f64 {
        self.change.map_or(0.0, |change| change.work)
    }
    /// The work it still takes. Nothing more can be done to one that is falling.
    pub(crate) fn open_work(&self) -> Option<&'w SceneryWork> {
        self.kind.work.as_ref().filter(|_| !self.falling())
    }
    /// The items its work leaves for people to gather.
    pub(crate) fn gives(&self) -> impl Iterator<Item = &'w str> + use<'w> {
        self.kind.work.iter().flat_map(|work| &work.products).map(|product| product.item.as_str())
    }
    pub(crate) fn falling(&self) -> bool {
        self.change.is_some_and(|change| change.fall.is_some())
    }
    /// Seconds of work left at this speed.
    pub(crate) fn seconds_left(&self, work: &SceneryWork, speed: f64) -> f64 {
        (work.seconds - self.work_done()).max(0.0) / speed
    }
    /// The ground under the foot. The map keeps scenery without its surface.
    pub(crate) fn foot(&self, installed: &InstalledWorld) -> Option<SurfacePoint> {
        ground_at(installed, self.original.position)
    }
    pub(crate) fn strip(&self, falls: &SceneryFalling, from: Point) -> Strip {
        let (height, width) = self.size();
        Strip::away(from, self.original.position, height, falls.trunk_width, width)
    }
    /// Where it is falling or has just landed. Work that doesn't bring it down has none.
    pub(crate) fn fallen(&self, work: &SceneryWork) -> Option<Strip> {
        let falls = work.falls.as_ref()?;
        Some(self.strip(falls, self.change?.fall.as_ref()?.from))
    }
    /// A place always waits the same time, without saved randomness.
    pub(crate) fn growth_seconds(&self, growth: &SceneryGrowth) -> f64 {
        let share = (self.original.seed.abs() * 0.618_033_988_749_895).fract();
        growth.seconds + share * growth.spread_seconds
    }
}

/// The wall sections that a landing trunk scatters.
pub(crate) fn walls_under(
    installed: &InstalledWorld,
    physical: &PhysicalState,
    id: &str,
) -> Result<Vec<String>, ExecutionError> {
    let object = object(installed, physical, id).ok_or(ExecutionError::Invariant)?;
    let heavy = object.kind.work.as_ref()
        .filter(|work| work.falls.as_ref().is_some_and(|falls| falls.breaks_walls));
    match heavy.and_then(|work| object.fallen(work)) {
        Some(strip) => strip.walls(installed, physical),
        None => Ok(Vec::new()),
    }
}

/// How one object of the public map differs from it. Everyone gets the same list.
#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SceneryChangeView {
    pub id: String,
    /// What people call it, while there is work to do on it.
    pub name: Option<String>,
    /// Still drawn exactly as the map made it. Otherwise `look` replaces it, and no look
    /// leaves nothing there.
    pub original: bool,
    pub look: Option<SceneryLook>,
    /// Quarters of its work done, so it changes four times for each job and not for each
    /// blow.
    pub cut: u8,
    pub fall: Option<SceneryFallView>,
}
#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SceneryFallView {
    pub strip: FallStripView,
    pub starts_at: f64,
    pub lands_at: f64,
    pub warns: String,
}
heap_record!(SceneryFallView { warns });
heap_record!(SceneryChangeView { id, name, look, fall });

/// What every player sees changed. Reads only changed rows, and leaves out a tree with
/// less than a quarter of its work done.
pub(crate) fn public_changes(
    installed: &InstalledWorld,
    physical: &PhysicalState,
) -> Vec<SceneryChangeView> {
    let Some(rules) = rules(installed) else {
        return Vec::new();
    };
    physical.scenery.iter().filter_map(|change| {
        let (_, kind) = rules.kind(&change.kind)?;
        let work = kind.work.as_ref();
        let cut = work.map_or(0, |work| (4.0 * change.work / work.seconds) as u8).min(3);
        let fall = match (&change.fall, work.and_then(|work| work.falls.as_ref())) {
            (Some(fall), Some(falls)) => Some(SceneryFallView {
                strip: object(installed, physical, &change.id)?.strip(falls, fall.from).view(),
                starts_at: fall.starts_at,
                lands_at: fall.lands_at,
                warns: falls.warns.clone(),
            }),
            _ => None,
        };
        (!change.original || cut > 0 || fall.is_some()).then(|| SceneryChangeView {
            id: change.id.clone(),
            name: (work.is_some() || kind.look.is_some())
                .then(|| kind.name.clone())
                .filter(|_| fall.is_none()),
            original: change.original,
            look: kind.look.clone().filter(|_| !change.original),
            cut,
            fall,
        })
    }).collect()
}

/// The walkable ground at a place, nearest to its height.
pub(crate) fn ground_at(installed: &InstalledWorld, at: Point) -> Option<SurfacePoint> {
    installed.geometry.spatial.surfaces.iter()
        .filter(|surface| surface.contains_xz(at.x, at.z, installed.spatial.epsilon))
        .map(|surface| (surface, surface.height_at(at.x, at.z)))
        .min_by(|(_, a), (_, b)| (a - at.y).abs().total_cmp(&(b - at.y).abs()))
        .map(|(surface, y)| SurfacePoint { x: at.x, y, z: at.z, surface_id: surface.id.clone() })
}

/// How much work the actor does in a second, with their hands or the fastest thing they
/// carry for it.
pub(crate) fn speed(
    state: &SimulationState,
    actor: &str,
    work: &SceneryWork,
    manner: Manner,
) -> Result<Option<f64>, ExecutionError> {
    let rate = match rules(&state.installed) {
        Some(rules) if manner == Manner::Swing => rules.swing_rate,
        _ => 1.0,
    };
    Ok(best_tool(state, actor, work)?.map(|(best, _)| best * rate))
}

/// The fastest way this actor has to do the work, and the item it takes unless that is
/// their hands.
pub(crate) fn best_tool<'a>(
    state: &SimulationState,
    actor: &str,
    work: &'a SceneryWork,
) -> Result<Option<(f64, Option<&'a str>)>, ExecutionError> {
    let mut best = work.bare_hands.map(|speed| (speed, None));
    if !work.tools.is_empty() {
        state.inventory.visit_owned(
            &state.physical, &state.installed.retained, actor, actor,
            &mut |lot| {
                if lot.available_quantity > 0
                    && let Some((id, speed)) = work.tools.get_key_value(lot.definition_id)
                    && best.is_none_or(|(best, _)| *speed > best)
                {
                    best = Some((*speed, Some(id.as_str())));
                }
                Ok(())
            },
        )?;
    }
    Ok(best)
}

/// The ground that a falling object covers.
#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub struct FallStripView {
    pub position: Point,
    pub heading: f64,
    pub length: f64,
    /// Full widths. The crown covers the far half.
    pub trunk: f64,
    pub crown: f64,
}
/// The ground that a falling object covers: a trunk for its whole length and a crown
/// over its far half.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Strip {
    foot: (f64, f64),
    ground: f64,
    along: (f64, f64),
    length: f64,
    trunk: f64,
    crown: f64,
}
#[derive(Clone, Copy)]
pub(crate) struct Touch {
    pub trunk: bool,
    pub crown: bool,
}
impl Strip {
    fn away(from: Point, foot: Point, length: f64, trunk_width: f64, crown_width: f64) -> Self {
        let (x, z) = (foot.x - from.x, foot.z - from.z);
        let distance = x.hypot(z);
        let along = if distance > 1e-6 { (x / distance, z / distance) } else { (0.0, 1.0) };
        Self {
            foot: (foot.x, foot.z),
            ground: foot.y,
            along,
            length,
            trunk: trunk_width / 2.0,
            crown: crown_width.max(trunk_width) / 2.0,
        }
    }
    pub(crate) fn view(&self) -> FallStripView {
        FallStripView {
            position: Point { x: self.foot.0, y: self.ground, z: self.foot.1 },
            heading: self.heading(),
            length: self.length,
            trunk: 2.0 * self.trunk,
            crown: 2.0 * self.crown,
        }
    }
    /// The same turn that people and supplies use: zero looks along +z.
    pub(crate) fn heading(&self) -> f64 {
        self.along.0.atan2(self.along.1)
    }
    /// A point `aside` metres to one side of the fall, from the foot (0) to the tip (1).
    pub(crate) fn beside(&self, share: f64, aside: f64) -> (f64, f64) {
        let (x, z) = self.at(self.length * share);
        (x - self.along.1 * aside, z + self.along.0 * aside)
    }
    fn at(&self, distance: f64) -> (f64, f64) {
        (self.foot.0 + self.along.0 * distance, self.foot.1 + self.along.1 * distance)
    }
    /// `[left, near, right, far]`, as the structure scene asks for it.
    pub(crate) fn bounds(&self) -> [f64; 4] {
        let tip = self.at(self.length);
        [
            self.foot.0.min(tip.0) - self.crown,
            self.foot.1.min(tip.1) - self.crown,
            self.foot.0.max(tip.0) + self.crown,
            self.foot.1.max(tip.1) + self.crown,
        ]
    }
    /// How far from the foot anything it touches can be.
    pub(crate) fn reach(&self) -> f64 {
        self.length.hypot(self.crown)
    }
    pub(crate) fn touches(&self, body: &Bounds) -> Option<Touch> {
        let half = self.length / 2.0;
        let touch = Touch {
            trunk: self.overlaps(body, half, half, self.trunk),
            crown: self.overlaps(body, half + half / 2.0, half / 2.0, self.crown),
        };
        (touch.trunk || touch.crown).then_some(touch)
    }
    /// Two flat boxes are apart exactly when one of their four side directions
    /// separates them.
    fn overlaps(&self, body: &Bounds, middle: f64, half_length: f64, half_width: f64) -> bool {
        let centre = self.at(middle);
        let (hx, hz) = ((body.max.x - body.min.x) / 2.0, (body.max.z - body.min.z) / 2.0);
        let gap = (
            (body.min.x + body.max.x) / 2.0 - centre.0,
            (body.min.z + body.max.z) / 2.0 - centre.1,
        );
        let (u, v) = (self.along, (self.along.1, -self.along.0));
        gap.0.abs() < hx + half_length * u.0.abs() + half_width * v.0.abs()
            && gap.1.abs() < hz + half_length * u.1.abs() + half_width * v.1.abs()
            && (gap.0 * u.0 + gap.1 * u.1).abs() < half_length + hx * u.0.abs() + hz * u.1.abs()
            && (gap.0 * v.0 + gap.1 * v.1).abs() < half_width + hx * v.0.abs() + hz * v.1.abs()
    }
    /// Whether anything built stands in it: the map's solid pieces, everything people
    /// built, and hearths. A low wall doesn't count, because its stones can be stacked again.
    pub(crate) fn hits_building(
        &self,
        installed: &InstalledWorld,
        physical: &PhysicalState,
    ) -> Result<bool, ExecutionError> {
        Ok(installed.geometry.spatial.blockers.iter()
            .chain(physical.structures.iter().flat_map(|scene| scene.intersecting(self.bounds())))
            .any(|piece| self.touches(&piece.bounds).is_some())
            || self.bodies(installed, physical)?.any(|(entity, _)| {
                entity.hearth.is_some() && entity.kind != crate::hearth::WALL
            }))
    }
    /// The wall sections that its trunk comes down on, in stable order.
    fn walls(
        &self,
        installed: &InstalledWorld,
        physical: &PhysicalState,
    ) -> Result<Vec<String>, ExecutionError> {
        Ok(self.bodies(installed, physical)?
            .filter(|(entity, touch)| touch.trunk && entity.kind == crate::hearth::WALL)
            .map(|(entity, _)| entity.id.clone())
            .collect())
    }
    /// What to ask of sight, once for each living person in the strip. A worker holds back
    /// only for those they can see, so an order never reveals someone hidden.
    pub(crate) fn people(
        &self,
        installed: &InstalledWorld,
        physical: &PhysicalState,
        worker: &crate::state::Entity,
        from: Point,
    ) -> Result<Vec<SightRay>, ExecutionError> {
        let eye = Point { y: from.y + worker.body_profile().eye_height, ..from };
        let range = crate::reception::vision_parameters(installed, worker).radius;
        Ok(self.bodies(installed, physical)?.filter_map(|(entity, _)| {
            let person = entity.id != worker.id
                && entity.animal.is_none()
                && entity.actor.as_ref().is_some_and(|other| other.alive);
            let at = entity.world_position()
                .filter(|at| person && crate::spatial::distance(from, *at) <= range)?;
            let to = Point { y: at.y + entity.body_profile().height / 2.0, ..at };
            Some(SightRay { from: eye, to })
        }).collect())
    }
    /// Bodies in the strip now, in stable order.
    pub(crate) fn bodies<'a>(
        &self,
        installed: &'a InstalledWorld,
        physical: &'a PhysicalState,
    ) -> Result<impl Iterator<Item = (&'a crate::state::Entity, Touch)> + use<'a>, ExecutionError> {
        let foot = Point { x: self.foot.0, y: self.ground, z: self.foot.1 };
        let mut found = Vec::new();
        for (_, handle) in physical.bodies.candidates(foot, self.reach()) {
            let entity = physical.entities.resolve(handle).ok_or(ExecutionError::Invariant)?;
            let space = crate::movement::body_space(entity, &installed.status_policy)
                .map_err(|_| ExecutionError::Invariant)?;
            if let Some(touch) = self.touches(&space) {
                found.push((entity, touch));
            }
        }
        Ok(found.into_iter())
    }
}

/// The space that standing trees take from anything that is built. Reads the map's whole
/// list, so ask once for one site.
pub(crate) fn standing<'a>(
    installed: &'a InstalledWorld,
    physical: &'a PhysicalState,
) -> impl Iterator<Item = Bounds> + use<'a> {
    installed.geometry.spatial.scenery.iter().flatten().filter_map(move |original| {
        let object = current(installed, physical, original)?;
        let work = object.kind.work.as_ref()?;
        let half = work.radius.max(work.falls.as_ref()?.trunk_width / 2.0);
        let at = original.position;
        Some(Bounds {
            // A little below its foot, because the ground may slope under a wide piece.
            min: Point { x: at.x - half, y: at.y - half, z: at.z - half },
            max: Point { x: at.x + half, y: at.y + object.size().0, z: at.z + half },
        })
    })
}

/// Whether something stands too close for the next kind to appear.
pub(crate) fn crowded(
    installed: &InstalledWorld,
    physical: &PhysicalState,
    rules: &SceneryRules,
    at: Point,
) -> bool {
    let within = |bounds: &Bounds, distance: f64| {
        let x = (bounds.min.x - at.x).max(at.x - bounds.max.x).max(0.0);
        let z = (bounds.min.z - at.z).max(at.z - bounds.max.z).max(0.0);
        x.hypot(z) < distance
    };
    let near = rules.clear_of_structures;
    let area = [at.x - near, at.z - near, at.x + near, at.z + near];
    installed.geometry.spatial.blockers.iter()
        .chain(physical.structures.iter().flat_map(|scene| scene.intersecting(area)))
        .any(|piece| within(&piece.bounds, near))
        || physical.bodies.candidates(at, near.max(rules.clear_of_bodies)).into_iter()
            .filter_map(|(_, handle)| physical.entities.resolve(handle))
            .any(|entity| {
                let distance = entity.world_position()
                    .map_or(f64::INFINITY, |point| (point.x - at.x).hypot(point.z - at.z));
                entity.hearth.is_some() && distance < near
                    || (entity.actor.is_some() || entity.animal.is_some())
                        && distance < rules.clear_of_bodies
            })
}
