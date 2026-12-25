//! Unsaved simulation-time permissions, already admitted by the host. Real-time
//! expiry, account/control ownership and accept-time revocation remain host work.
mod priority;
pub use priority::SteeringWait;
pub(super) use priority::settle_steering_wait;

use super::MechanicalForecast;
use crate::execution::{CoreMutation, ExecutionError, PhysicalChangeCursor};
use crate::geometry::{GeometryAnswers, GeometryBinding, GeometryQueries, SurfaceLineQuery};
use crate::host::retained_size::{HeapBytes, heap_record, heap_sum, map_storage};
use crate::host::{ByteBudget, ByteReservation};
use crate::state::{Entity, EntityHandle, Placement, SurfacePoint};
use indexmap::IndexMap;
use serde::Deserialize;
use std::mem::size_of;

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AdmittedWorldInput {
    pub actor_id: String,
    pub steering: Option<SteeringInput>,
    pub release: Option<ReleaseInput>,
}
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SteeringInput {
    pub direction: Direction,
    pub starts_at: f64,
    pub ends_at: f64,
    // This claim can come only from this world's in-process controller window.
    #[serde(skip)]
    pub wait: Option<SteeringWait>,
    #[serde(skip)]
    pub(crate) wait_changed: bool,
}

impl SteeringInput {
    fn covers(&self, at: f64) -> bool {
        self.starts_at <= at && self.ends_at > at
    }

    pub fn admitted(
        direction: Direction,
        starts_at: f64,
        ends_at: f64,
        wait: Option<SteeringWait>,
    ) -> Self {
        Self {
            direction,
            starts_at,
            ends_at,
            wait,
            wait_changed: false,
        }
    }
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Direction {
    pub x: f64,
    pub z: f64,
}
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ReleaseInput {
    pub action_id: String,
    pub starts_at: f64,
    pub ends_at: f64,
}
impl ReleaseInput {
    pub(super) fn covers(&self, at: f64) -> bool {
        self.has_elapsed() && self.starts_at <= at && at <= self.ends_at
    }

    fn has_elapsed(&self) -> bool {
        self.ends_at > self.starts_at
    }
}
// SteeringWait owns its allocation across host snapshots; vector funding
// already includes the inline key and its shared pointer.
heap_record!(AdmittedWorldInput { actor_id, release });
heap_record!(ReleaseInput { action_id });
impl AdmittedWorldInput {
    /// This body is under its player's direct control right now.
    pub(super) fn steers_at(&self, at: f64) -> bool {
        self.steering.as_ref().is_some_and(|steering| steering.covers(at))
    }

    pub(super) fn valid(&self) -> bool {
        let window = |start: f64, end: f64| start.is_finite() && end.is_finite() && end >= start;
        !self.actor_id.is_empty()
            && self.steering.as_ref().is_none_or(|steering| {
                steering.direction.x.is_finite()
                    && steering.direction.z.is_finite()
                    && window(steering.starts_at, steering.ends_at)
            })
            && self.release.as_ref().is_none_or(|release| {
                !release.action_id.is_empty() && window(release.starts_at, release.ends_at)
            })
    }
}
pub(crate) fn can_steer(
    state: &crate::simulation::SimulationState,
    entity: &Entity,
) -> Result<bool, ExecutionError> {
    Ok(steering_eligibility(state, entity)? == SteeringEligibility::Available)
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum SteeringEligibility {
    Available,
    BlockedByAction,
    Unavailable,
}

pub(crate) fn steering_eligibility(
    state: &crate::simulation::SimulationState,
    entity: &Entity,
) -> Result<SteeringEligibility, ExecutionError> {
    Ok(if !body_allows_steering(state, entity)? {
        SteeringEligibility::Unavailable
    } else if state.installed.movement.steering_action_allowed(entity) {
        SteeringEligibility::Available
    } else {
        SteeringEligibility::BlockedByAction
    })
}

/// Whether this body could steer after releasing its current action.
fn body_allows_steering(
    state: &crate::simulation::SimulationState,
    entity: &Entity,
) -> Result<bool, ExecutionError> {
    Ok(entity.actor.as_ref().is_some_and(|actor| {
        actor.alive
            && !actor.incapacitated
            && actor.action.as_ref().is_none_or(|action| {
                action.strike_phase != Some(crate::contact::StrikePhase::Active)
            })
    }) && entity.actively_participates()
        && !state
            .installed
            .capabilities
            .capability_blocked(Some(entity), "locomotion")?
        && entity.spatial.flight.is_none()
        && entity.spatial.fall_velocity.is_none())
}
pub(super) fn input_boundary(
    core: &CoreMutation<'_>,
    inputs: &[AdmittedWorldInput],
    mechanics: &MechanicalForecast,
    seconds: f64,
) -> Result<f64, ExecutionError> {
    let now = core.state.physical.header.sim_time;
    let mut bound = seconds;
    for input in inputs {
        for (start, end) in input
            .steering
            .iter()
            .map(|s| (s.starts_at, s.ends_at))
            .chain(
                input.release.iter().filter(|release| release.has_elapsed())
                    .map(|release| (release.starts_at, release.ends_at)),
            )
        {
            if start > now {
                bound = bound.min(start - now);
            } else if end > now {
                bound = bound.min(end - now);
            }
        }
        if input.steers_at(now) {
            if let Some(entity) = core.state.physical.entities.get(&input.actor_id) {
                if can_steer(core.state, entity)? {
                    let handle = core
                        .state
                        .physical
                        .entities
                        .handle(&input.actor_id)
                        .ok_or(ExecutionError::Invariant)?;
                    bound = bound.min(
                        mechanics.travel_for(handle)
                            / core.state.installed.movement_speed_at(entity, now)?
                            / core.state.installed.geometry.travel.max_factor(),
                    );
                }
            }
        }
    }
    Ok(bound)
}

pub(super) struct SteeringRoute {
    pub input_index: usize,
    pub wait: Option<SteeringWait>,
    pub path: Vec<SurfacePoint>,
    pub distance: f64,
}
pub(super) struct PreparedSteering {
    pub routes: IndexMap<EntityHandle, SteeringRoute>,
    _reservation: ByteReservation,
}
struct Target {
    input_index: usize,
    wait: Option<SteeringWait>,
    actor: EntityHandle,
    distance: f64,
}
pub(super) struct SteeringPreparation {
    at: f64,
    physical: PhysicalChangeCursor,
    targets: Vec<Target>,
    question: GeometryQueries,
    _reservation: ByteReservation,
}
impl SteeringPreparation {
    pub(super) fn prepare(
        core: &CoreMutation<'_>,
        inputs: &[AdmittedWorldInput],
        seconds: f64,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        // Fund the finite host input envelope before copying support references.
        let mut reservation = budget.reserve(
            heap_sum([
                size_of::<Self>(),
                inputs
                    .len()
                    .checked_mul(size_of::<Target>() + size_of::<SurfaceLineQuery>())
                    .ok_or(ExecutionError::Capacity)?,
            ])
            .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut result = Self {
            at: core.state.physical.header.sim_time,
            physical: core.journal.physical.change_cursor(),
            targets: Vec::with_capacity(inputs.len()),
            question: GeometryQueries::new(binding),
            _reservation: budget.reserve(0)?,
        };
        result.question.surface_lines.reserve_exact(inputs.len());
        for (input_index, input) in inputs.iter().enumerate() {
            let Some(steering) = input
                .steering
                .as_ref()
                .filter(|steering| steering.covers(result.at))
            else {
                continue;
            };
            let Some(entity) = core.state.physical.entities.get(&input.actor_id) else {
                continue;
            };
            if !can_steer(core.state, entity)? {
                continue;
            }
            let Some(Placement::World {
                support_surface_id: Some(support),
                ..
            }) = &entity.placement
            else {
                continue;
            };
            reservation.resize(
                reservation
                    .bytes()
                    .checked_add(support.len())
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            let from = entity
                .supported_position()
                .ok_or(ExecutionError::Invariant)?;
            let distance = core.state.installed.movement_speed_at(entity, result.at)?
                * seconds.min(steering.ends_at - result.at);
            result.targets.push(Target {
                input_index,
                wait: steering.wait.clone(),
                actor: core
                    .state
                    .physical
                    .entities
                    .handle(&input.actor_id)
                    .ok_or(ExecutionError::Invariant)?,
                distance,
            });
            let reach = distance * core.state.installed.geometry.travel.max_factor();
            result.question.surface_lines.push(SurfaceLineQuery {
                x: from.x + steering.direction.x * reach,
                z: from.z + steering.direction.z * reach,
                from,
                body: None,
            });
        }
        result._reservation = reservation;
        Ok(result)
    }
    pub(super) fn question(&self) -> Option<&GeometryQueries> {
        (!self.targets.is_empty()).then_some(&self.question)
    }
    pub(super) fn finish(
        self,
        core: &CoreMutation<'_>,
        answer: Option<GeometryAnswers>,
        budget: &ByteBudget,
    ) -> Result<PreparedSteering, ExecutionError> {
        if core.state.physical.header.sim_time != self.at
            || !core
                .journal
                .physical
                .changes_since(self.physical)?
                .is_empty()
        {
            return Err(ExecutionError::Invariant);
        }
        let answers = match answer {
            Some(answer) => {
                self.question
                    .validate_answers(&answer)
                    .map_err(|_| ExecutionError::Invariant)?;
                answer.surface_lines
            }
            None if self.targets.is_empty() => Vec::new(),
            None => return Err(ExecutionError::UnfinishedOccurrence),
        };
        let storage = size_of::<PreparedSteering>()
            .checked_add(
                map_storage::<EntityHandle, SteeringRoute>(self.targets.len())
                    .ok_or(ExecutionError::Capacity)?,
            )
            .ok_or(ExecutionError::Capacity)?;
        let bytes = answers
            .iter()
            .flatten()
            .try_fold(storage, |bytes, line| {
                bytes.checked_add(line.path.heap_bytes()?)
            })
            .ok_or(ExecutionError::Capacity)?;
        let reservation = budget.reserve(bytes)?;
        let mut routes = IndexMap::with_capacity(self.targets.len());
        for (target, line) in self.targets.into_iter().zip(answers) {
            if let Some(line) = line.filter(|line| !line.path.is_empty()) {
                // Like the source Map, a repeated actor replaces its route while
                // retaining its first successful insertion's movement order.
                routes.insert(
                    target.actor,
                    SteeringRoute {
                        input_index: target.input_index,
                        wait: target.wait,
                        path: line.path,
                        distance: target.distance,
                    },
                );
            }
        }
        Ok(PreparedSteering {
            routes,
            _reservation: reservation,
        })
    }
}
