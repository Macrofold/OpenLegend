//! People walk out of the space a builder is about to fill.
//!
//! A step looks at who is standing there when its work starts, and again each
//! time it has waited a little for the space to clear. Nobody is moved: each
//! person found here gets an ordinary walk of their own to the nearest free
//! spot, which their player or their next activity can replace. Anyone busy,
//! asleep, steered or with nowhere to go stays, and the step waits for them.
//! Wild animals look after themselves (native_controller/wariness.rs).
//! docs/features/construction/building-work.md#people-and-things-in-the-way
use super::BoundaryWork;
use super::prepare::prepare;
use crate::assembly::family::MakingRoom;
use crate::execution::{CoreMutation, ExecutionError};
use crate::geometry::{GeometryAnswers, GeometryBinding, GeometryQueries, SurfaceLineQuery};
use crate::host::retained_size::HeapBytes;
use crate::host::{ByteBudget, ByteReservation};
use crate::movement::{OccupiedShape, bodies_inside};
use crate::simulation::SimulationState;
use crate::state::{Bounds, Entity, EntityHandle, SurfacePoint};
use std::mem::size_of;

/// Ways to step, evenly around the person. Straight away from a wall is
/// always one of them, because walls run along the grid.
const HEADINGS: u32 = 8;

pub(crate) struct StepAside {
    pub person: EntityHandle,
    pub to: SurfacePoint,
}

pub(crate) struct MakingRoomCursor {
    /// One straight walk for each person and spot, nearest spot first.
    walks: GeometryQueries,
    people: Vec<(EntityHandle, usize)>,
    _storage: ByteReservation,
}

pub(crate) fn rule(state: &SimulationState, work: &BoundaryWork) -> Option<MakingRoom> {
    let (family, _, _) = work.plan.family();
    state.installed.retained.structures.get(family)?.rules.making_room()
}

impl MakingRoomCursor {
    pub(crate) fn question(&self) -> &GeometryQueries {
        &self.walks
    }

    pub(crate) fn prepare(
        core: &mut CoreMutation<'_>,
        builder: EntityHandle,
        steered: impl Fn(&str) -> bool,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Option<Self>, ExecutionError> {
        let state = &*core.state;
        let Some(entity) = state.physical.entities.resolve(builder) else { return Ok(None) };
        let Some(action) = entity.actor.as_ref().and_then(|actor| actor.action.as_ref())
            .filter(|action| action.is_constructing() && action.stage == "working")
        else { return Ok(None) };
        let work = action.assembly_phase.as_deref().ok_or(ExecutionError::Invariant)?;
        let room = rule(state, work).ok_or(ExecutionError::Invariant)?;
        // True only until time passes, so each look asks once.
        let looking = match work.waiting_until {
            None => action.total_seconds,
            Some(_) => room.look_seconds().min(action.total_seconds),
        };
        let Some(at) = work.point.filter(|_| action.remaining_seconds == looking) else { return Ok(None) };
        let Ok(step) = prepare(state, &entity.id, &work.plan, Some((&action.id, work)), budget)? else {
            return Ok(None);
        };
        let pieces = step.solid.pieces.get(..step.fitted_pieces).ok_or(ExecutionError::Invariant)?.to_vec();
        drop(step);
        if pieces.is_empty() {
            return Ok(None);
        }
        let inside = bodies_inside(core, at, &pieces, budget)?;
        let mut storage = budget.reserve(
            size_of::<Self>() + pieces.len() * size_of::<Bounds>()
                + inside.len() * size_of::<(EntityHandle, usize)>(),
        )?;
        let mut walks = GeometryQueries::new(binding);
        let mut people = Vec::with_capacity(inside.len());
        for person in inside {
            let entity = core.state.physical.entities.resolve(person).ok_or(ExecutionError::Invariant)?;
            if person == builder || steered(&entity.id) || !free_to_leave(core.state, entity)? {
                continue;
            }
            let before = walks.surface_lines.len();
            add_walks(core.state, person, entity, &pieces, room, &mut walks.surface_lines)?;
            let spots = walks.surface_lines.len() - before;
            if spots > 0 {
                people.push((person, spots));
            }
        }
        if people.is_empty() {
            return Ok(None);
        }
        storage.resize(storage.bytes() + walks.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        Ok(Some(Self { walks, people, _storage: storage }))
    }

    /// Take each person's nearest spot that they can walk straight to and that
    /// nobody else has just taken.
    pub(crate) fn choose(
        self, core: &CoreMutation<'_>, answer: GeometryAnswers,
    ) -> Result<Vec<StepAside>, ExecutionError> {
        self.walks.validate_answers(&answer).map_err(|_| ExecutionError::Invariant)?;
        let mut lines = answer.surface_lines.into_iter();
        let mut leaving = Vec::with_capacity(self.people.len());
        let mut taken: Vec<Bounds> = Vec::with_capacity(self.people.len());
        for (person, spots) in self.people {
            let entity = core.state.physical.entities.resolve(person).ok_or(ExecutionError::Invariant)?;
            let shape = shape(core.state, entity)?;
            let mut spot = None;
            for to in lines.by_ref().take(spots).filter_map(|line| line?.path.pop()) {
                let space = shape.at(to.point(), entity.spatial.heading);
                if spot.is_none() && !taken.iter().any(|other| overlaps(&space, other, 0.)) {
                    taken.push(space);
                    spot = Some(to);
                }
            }
            leaving.extend(spot.map(|to| StepAside { person, to }));
        }
        Ok(leaving)
    }
}

/// Someone standing with nothing to do. Everyone else keeps what they're doing.
fn free_to_leave(state: &SimulationState, person: &Entity) -> Result<bool, ExecutionError> {
    Ok(person.animal.is_none()
        && person.actor.as_ref().is_some_and(|actor| actor.action.is_none())
        && crate::time::can_steer(state, person)?
        && !state.installed.capabilities.capability_blocked(Some(person), "actions")?
        && !crate::combat_encounters::has_personal_context(state, person))
}

fn shape(state: &SimulationState, person: &Entity) -> Result<OccupiedShape, ExecutionError> {
    OccupiedShape::of(person, &state.installed.status_policy).map_err(|_| ExecutionError::UnsupportedFamily)
}

fn overlaps(a: &Bounds, b: &Bounds, gap: f64) -> bool {
    a.min.x < b.max.x + gap && a.max.x > b.min.x - gap
        && a.min.y < b.max.y && a.max.y > b.min.y
        && a.min.z < b.max.z + gap && a.max.z > b.min.z - gap
}

/// The least this body must move along one heading to be out of every piece.
fn way_out(body: &Bounds, (x, z): (f64, f64), pieces: &[Bounds], gap: f64, epsilon: f64) -> f64 {
    let along = |speed: f64, ahead: f64, behind: f64| match speed {
        speed if speed > epsilon => ahead / speed,
        speed if speed < -epsilon => behind / -speed,
        _ => f64::INFINITY,
    };
    let mut metres = 0.;
    // Leaving one piece can enter the next. Every turn passes at least one.
    for _ in 0..=pieces.len() {
        let mut moved = body.clone();
        for point in [&mut moved.min, &mut moved.max] {
            point.x += x * metres;
            point.z += z * metres;
        }
        let Some(piece) = pieces.iter().find(|piece| overlaps(&moved, piece, gap)) else { return metres };
        metres = epsilon + f64::min(
            along(x, piece.max.x + gap - body.min.x, body.max.x - piece.min.x + gap),
            along(z, piece.max.z + gap - body.min.z, body.max.z - piece.min.z + gap),
        );
    }
    f64::INFINITY
}

fn add_walks(
    state: &SimulationState, handle: EntityHandle, person: &Entity, pieces: &[Bounds], room: MakingRoom,
    walks: &mut Vec<SurfaceLineQuery>,
) -> Result<(), ExecutionError> {
    let Some(from) = person.supported_position() else { return Ok(()) };
    let settings = &state.installed.movement_settings;
    let shape = shape(state, person)?;
    let heading = person.spatial.heading;
    let body = shape.at(from.point(), heading);
    // A walk may stop this far short of where it was going.
    let gap = settings.arrival_tolerance + settings.skin;
    let mut spots = (0..HEADINGS)
        .map(|turn| f64::from(turn) * std::f64::consts::TAU / f64::from(HEADINGS))
        .map(|angle| (angle.cos(), angle.sin()))
        .map(|way| (way_out(&body, way, pieces, gap, state.installed.spatial.epsilon), way))
        .filter(|(metres, _)| *metres <= room.distance)
        .collect::<Vec<_>>();
    spots.sort_by(|(a, _), (b, _)| a.total_cmp(b));
    for (metres, (x, z)) in spots {
        let mut to = from.point();
        to.x += x * metres;
        to.z += z * metres;
        let space = shape.at(to, heading);
        let reach = person.actual_extent().radius + state.physical.bodies.maximum_extent();
        let occupied = state.physical.bodies.any_body(to, reach, |other| {
            other != handle && state.physical.entities.resolve(other).is_some_and(|other| {
                other.assembly.is_none()
                    && crate::movement::body_space(other, &state.installed.status_policy)
                        .is_ok_and(|other| overlaps(&space, &other, settings.skin))
            })
        });
        if !occupied {
            walks.push(SurfaceLineQuery {
                from: from.clone(), x: to.x, z: to.z, body: Some(person.travel_body_profile().into_owned()),
            });
        }
    }
    Ok(())
}
