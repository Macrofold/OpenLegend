//! A prospective crossing can shorten the interval. Only the actual arrow
//! point at that boundary can start an eligible body's lowering motion.
use super::passage::{PassageKey, PassageSegment, PassageSight};
use super::*;
use crate::combat_pose::FittedEquipment;
use crate::projectile::ProjectileCrossing;
use crate::simulation::SimulationState;

pub(super) fn crossing<'a>(
    flight: &'a ProjectileFlight,
    body: &Entity,
) -> Option<&'a ProjectileCrossing> {
    let life = body.physical_life()?;
    flight
        .encounters
        .as_ref()?
        .values()
        .find(|crossing| crossing.body_id == body.id && crossing.body_life == life)
}

pub(super) fn already_observed(flight: &ProjectileFlight, body: &Entity) -> bool {
    initial_source(flight, body) || crossing(flight, body).is_some()
}

pub(super) struct Approach {
    pub duration: f64,
    pub ray_seconds: f64,
    pub solid_at: Option<f64>,
    pub bound: f64,
    pub horizon: f64,
    pub flight: usize,
}

impl Approach {
    /// Prove the current courses could carry the flight into the ordinary
    /// body before cover or the next known movement change. Only expose the
    /// within-slice subset of that approach to the trusted sight provider.
    pub fn add_sight(
        self,
        sight: &mut PassageSight,
        candidate: &Candidate,
        body: &Entity,
        state: &SimulationState,
        flight: &ProjectileFlight,
        scratch: &mut BodyFitScratch,
        budget: &ByteBudget,
        meters: &mut crate::work::WorkMeters,
    ) -> Result<(), ExecutionError> {
        let Some(life) = body.physical_life() else {
            return Ok(());
        };
        let mut through =
            (self.bound + self.duration).min(self.solid_at.unwrap_or(self.ray_seconds));
        let travel = first_motion(candidate);
        if let Some((seconds, _)) = travel.filter(|(seconds, _)| *seconds < self.horizon) {
            through = through.min(seconds);
        }
        if through <= 0.0 {
            return Ok(());
        }
        let from = candidate.point;
        let feet = |at: f64| {
            travel
                .filter(|(seconds, _)| *seconds > 0.0)
                .map_or(from, |(seconds, to)| interpolate(from, to, at / seconds))
        };
        let ray = [flight.position, flight.travel(through).0];
        let roots = [from, feet(through)];
        let now = state.physical.header.sim_time;
        let Some(fit) = active_fit(&state.installed.manifest, body) else {
            return Ok(());
        };
        let ordinary = body.ordinary_body_profile();
        meters.charge(&[(WorkUnit::Tests, 1)])?;
        if !fit.may_contact(
            ordinary.height,
            roots,
            ray,
            0.0..=1.0,
            state.installed.spatial.epsilon,
        ) {
            return Ok(());
        }
        let (heading, moving, turn_after) =
            fitted_motion_pose(body, roots[0], roots[1], through, 1.0);
        let sweep = BodySweep {
            roots,
            flight: ray,
            heading,
            height: ordinary.height,
            clock: fit.clock_for_motion(body, now, moving),
            // A ray that only clips worn gear does not threaten anatomy.
            equipment: FittedEquipment {
                guard: fit.held_guard(&state.physical, &state.installed, body),
                worn: false,
            },
            seconds: through,
            starts: turn_after,
            until: through,
        };
        let Some(hit) = sweep.first_contact(fit, scratch, budget, meters)? else {
            return Ok(());
        };
        // An obstruction at or before the crossing terminates the approach.
        if self.solid_at.is_some_and(|solid| hit >= solid)
            || hit <= 0.0
            || hit - self.duration >= self.bound
        {
            return Ok(());
        }
        let extent = ordinary.into();
        meters.charge(&[(WorkUnit::Tests, 1)])?;
        let exit = moving_point_contact(ray[0], ray[1], roots[0], roots[1], extent)
            .map_or(hit, |ordinary| (through * ordinary.exit).max(hit));
        let seconds = self.bound.min(hit);
        let to = feet(seconds);
        let segment = PassageSegment {
            key: PassageKey {
                flight: self.flight,
                animal: candidate.handle,
                life,
            },
            feet: [from, to],
            shot: [flight.position, flight.travel(seconds).0],
            extent,
            separation: 0.0,
            observer_heading: crate::movement::travel_heading(from, to, body.spatial.heading),
            eye_height: ordinary.eye_height,
            vision: crate::reception::current_vision(&state.installed, body, now),
            starts: 0.0,
            seconds,
        };
        sight.add_approach(segment, hit - self.duration, now + exit)
    }
}
