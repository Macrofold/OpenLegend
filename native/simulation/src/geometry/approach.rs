//! Fund the hypothetical walk separately from physical reach here.
use super::{ApproachOptions, RouteQuery};
use crate::execution::ExecutionError;
use crate::host::{ByteBudget, ByteReservation, retained_size::heap_sum};
use crate::state::{ApproachGoal, Entity, Point, SurfacePoint};

impl ApproachOptions {
    pub(crate) fn for_walk(state: &crate::simulation::SimulationState, preview: bool) -> Self {
        Self {
            arrival_tolerance: state.installed.movement_settings.arrival_tolerance,
            preview,
            ..Self::default()
        }
    }

    /// The actual foot has already failed reach. A route blocked on the
    /// way to a different contact can also exclude that foot for this repair.
    pub fn excludes(&self, from: &SurfacePoint, support: &str, point: Point) -> bool {
        let same = |p: &SurfacePoint| p.surface_id == support && p.point() == point;
        self.exclude_origin && same(from) || self.excluded.as_ref().is_some_and(same)
    }

    /// Only call after an authorized sighting. A remembered point must
    /// never acquire the dimensions or heading of a body seen later.
    pub(crate) fn with_observation(
        mut self,
        state: &crate::simulation::SimulationState,
        target: &Entity,
    ) -> Result<Self, ExecutionError> {
        self.occupied = crate::movement::observed_occupancy(target, &state.installed.status_policy)
            .map_err(|_| ExecutionError::UnsupportedFamily)?;
        Ok(self)
    }
}

/// Reserve the query and both owned supports before copying. The caller
/// keeps the returned reservation alive until the provider consumes the query.
pub(crate) fn walk(
    actor: &Entity,
    target_position: Point,
    support: Option<&str>,
    goal: Point,
    reach: f64,
    mut options: ApproachOptions,
    budget: &ByteBudget,
) -> Result<(RouteQuery, ByteReservation), ExecutionError> {
    let (_, surface) = actor
        .world_support()
        .ok_or(ExecutionError::InvalidPosition)?;
    let reservation = budget.reserve(
        heap_sum([
            size_of::<RouteQuery>(),
            surface.len(),
            options.excluded.as_ref().map_or(0, |p| p.surface_id.len()),
            actor.ordinary_body_profile().id.len(),
            support.map_or(0, str::len),
        ])
        .ok_or(ExecutionError::Capacity)?,
    )?;
    let from = actor
        .supported_position()
        .ok_or(ExecutionError::InvalidPosition)?;
    // Callers have already checked the actual contact at this foot.
    options.exclude_origin = true;
    Ok((
        RouteQuery::Approach {
            from,
            body: actor.travel_body_profile().into_owned(),
            source_interaction_height: crate::status::effective_body_profile(actor, budget)?
                .interaction_height,
            target_position,
            target_support: support.map(|id| SurfacePoint {
                x: target_position.x,
                y: target_position.y,
                z: target_position.z,
                surface_id: id.into(),
            }),
            goal,
            reach,
            options,
        },
        reservation,
    ))
}

impl ApproachGoal {
    pub(crate) fn route(
        &self,
        state: &crate::simulation::SimulationState,
        actor: &Entity,
        preview: bool,
        budget: &ByteBudget,
    ) -> Result<(RouteQuery, ByteReservation), ExecutionError> {
        walk(
            actor,
            self.position,
            self.support_surface_id.as_deref(),
            self.goal,
            self.reach(state),
            ApproachOptions {
                occupied: self.occupied.clone(),
                ..ApproachOptions::for_walk(state, preview)
            },
            budget,
        )
    }
}

pub(crate) fn approach_to(
    actor: &Entity,
    target: &Entity,
    reach: f64,
    goal: Point,
    options: ApproachOptions,
    budget: &ByteBudget,
) -> Result<(RouteQuery, ByteReservation), ExecutionError> {
    let pos = target
        .world_position()
        .ok_or(ExecutionError::InvalidPosition)?;
    walk(
        actor,
        pos,
        target.world_support().map(|(_, id)| id),
        goal,
        reach,
        options,
        budget,
    )
}

pub(crate) fn interaction(
    actor: &Entity,
    target: &Entity,
    reach: f64,
    options: ApproachOptions,
    budget: &ByteBudget,
) -> Result<(RouteQuery, ByteReservation), ExecutionError> {
    let mut goal = target
        .world_position()
        .ok_or(ExecutionError::InvalidPosition)?;
    goal.y += crate::status::effective_body_profile(target, budget)?.interaction_height;
    approach_to(actor, target, reach, goal, options, budget)
}
