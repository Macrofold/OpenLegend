//! A queued body must leave room for the selected walker's trailing extent to
//! clear the far mouth. Protect that foot only while its actual courtesy pair
//! is live. The ordinary timed solver still checks every committed step.
use super::*;
use crate::geometry::ground_sweep;
use crate::movement::{OccupiedShape, execution_error, travel_heading};

pub(super) struct Approach {
    holder: EntityHandle,
    winner: EntityHandle,
    actor: EntityHandle,
    conflict: GroundConflict,
    previous_age: Option<f64>,
    distance: f64,
    budget: f64,
    from: SurfacePoint,
    end: Point,
    speed: f64,
    sweep: usize,
}
heap_record!(Approach { conflict, from });
struct Exit {
    holder: EntityHandle,
    winner: EntityHandle,
    conflict: GroundConflict,
    foot: SurfacePoint,
}
impl PassageDecisions {
    pub(super) fn prepare_exits(
        &mut self,
        state: &SimulationState,
        meters: &mut WorkMeters,
        max_step: f64,
        steering: &PreparedSteering,
        source: impl Fn(EntityHandle) -> Option<(f64, f64, bool)>,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let mut storage = budget.reserve(0)?;
        let mut exits = Vec::new();
        for offer in self.pending.iter().chain(
            self.entrances
                .iter()
                .flatten()
                .filter_map(|e| e.offer.as_deref()),
        ) {
            let (holder, winner, conflict, foot) = match offer {
                Pending::Outward {
                    actor,
                    winner,
                    wait,
                    exit: Some(foot),
                    ..
                } => (*actor, *winner, &wait.conflict, foot),
                Pending::Pair {
                    holder,
                    winner,
                    exit: Some(foot),
                    ..
                } => {
                    let Some(wait) = self.decision(*holder).and_then(|d| d.wait.as_ref()) else {
                        continue;
                    };
                    (*holder, *winner, &wait.conflict, foot)
                }
                _ => continue,
            };
            charge(
                &mut storage,
                2 * size_of::<Exit>()
                    + conflict.heap_bytes().ok_or(ExecutionError::Capacity)?
                    + foot.surface_id.len(),
            )?;
            exits.push(Exit {
                holder,
                winner,
                conflict: conflict.clone(),
                foot: foot.clone(),
            });
        }
        for exit in exits {
            let other = entity(state, exit.winner)?;
            let origin = other
                .world_position()
                .ok_or(ExecutionError::InvalidPosition)?;
            let foot = exit.foot.point();
            let heading = travel_heading(origin, foot, other.spatial.heading);
            let mut bounds = OccupiedShape::of(other, &state.installed.status_policy)
                .map_err(execution_error)?
                .at(foot, heading);
            // Give a waiting body the same separation margin as a held body
            // off to one side, so a tangent does not block the winner's arrival.
            let margin =
                2. * ground_sweep::rounding(foot.x.abs().max(foot.z.abs()).max(foot.y.abs()));
            bounds.min.x -= margin;
            bounds.min.z -= margin;
            bounds.max.x += margin;
            bounds.max.z += margin;
            let r = max_step
                + state.physical.bodies.maximum_extent()
                + (foot.x - bounds.min.x).hypot(foot.z - bounds.min.z)
                + SKIN;
            state.physical.bodies.visit_ground_neighbours(
                foot,
                r,
                meters,
                |actor| -> Result<(), ExecutionError> {
                    if actor == exit.winner || actor == exit.holder {
                        return Ok(());
                    }
                    let Some((speed, budget_distance, manual)) = source(actor) else {
                        return Ok(());
                    };
                    let e = entity(state, actor)?;
                    if speed <= 0.
                        || (!manual && !action(e).is_some_and(|a| a.can_wait_for_body(e)))
                    {
                        return Ok(());
                    }
                    let (start, path) = entrances::route(state, actor, steering, manual)?;
                    let age = if manual {
                        steering
                            .routes
                            .get(&actor)
                            .and_then(|r| r.wait.as_ref())
                            .and_then(|w| w.since_for(&exit.conflict))
                    } else {
                        action(e)
                            .and_then(|a| a.ground_wait.as_deref())
                            .filter(|w| w.conflict == exit.conflict)
                            .map(|w| w.since)
                    };
                    let body = e.travel_body_profile();
                    let grid = &state.installed.geometry.travel;
                    let mut last = &start;
                    let mut travelled = 0.;
                    for waypoint in path {
                        if travelled >= budget_distance {
                            break;
                        }
                        let from = last.point();
                        let to = waypoint.point();
                        let segment = distance(from, to);
                        if segment == 0. {
                            last = waypoint;
                            continue;
                        }
                        let length = segment.min((budget_distance - travelled) * grid.max_factor());
                        let end = interpolate(from, to, length / segment);
                        let approaches = (foot.x - from.x) * (end.x - from.x)
                            + (foot.z - from.z) * (end.z - from.z)
                            > 0.;
                        if approaches && !ground_sweep::disjoint_box(&bounds, from, end, &body) {
                            let sweep =
                                self.checks
                                    .box_sweep(budget, from, end, &body, bounds.clone())?;
                            charge(
                                &mut storage,
                                2 * size_of::<Approach>()
                                    + exit.conflict.heap_bytes().ok_or(ExecutionError::Capacity)?
                                    + last.surface_id.len(),
                            )?;
                            self.approaches.push(Approach {
                                holder: exit.holder,
                                winner: exit.winner,
                                actor,
                                conflict: exit.conflict.clone(),
                                previous_age: age,
                                distance: travelled,
                                budget: budget_distance,
                                from: last.clone(),
                                end,
                                speed,
                                sweep,
                            });
                        }
                        if length < segment {
                            break;
                        }
                        travelled += grid.segment(&last.surface_id, from, to).seconds;
                        last = waypoint;
                    }
                    Ok(())
                },
            )?;
        }
        Ok(())
    }
    pub(super) fn protect_exits(
        &mut self,
        state: &SimulationState,
        answers: &GeometryAnswers,
    ) -> Result<(), ExecutionError> {
        for approach in std::mem::take(&mut self.approaches) {
            let live = self
                .decision(approach.holder)
                .and_then(|d| d.wait.as_ref())
                .and_then(|w| w.courtesy.as_ref())
                .and_then(|c| c.counterpart.as_ref())
                .is_some_and(|bound| {
                    state
                        .physical
                        .entities
                        .resolve(approach.winner)
                        .is_some_and(|e| e.id == bound.entity_id)
                });
            if !live {
                continue;
            }
            if let Some(hit) = answers.body_sweeps[approach.sweep].fraction {
                let from = approach.from.point();
                let distance = approach.distance
                    + state
                        .installed
                        .geometry
                        .travel
                        .segment(
                            &approach.from.surface_id,
                            from,
                            interpolate(from, approach.end, hit),
                        )
                        .seconds;
                // A broad-phase sweep on fast ground may extend past the time
                // this slower body actually owns.
                if distance > approach.budget {
                    continue;
                }
                self.stop(
                    state,
                    approach.actor,
                    Stop {
                        conflict: approach.conflict,
                        since: approach
                            .previous_age
                            .unwrap_or(state.physical.header.sim_time + distance / approach.speed),
                        distance,
                    },
                )?;
            }
        }
        Ok(())
    }
}
