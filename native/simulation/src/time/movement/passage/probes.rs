//! Batch the same static walking and occupied sweeps used by the movement cursor.
//! A failed test with incomplete provider answers is never treated as clearance.
use super::*;
use crate::geometry::{BodySweepGroup, BodySweepMode, WalkingSegment};
use crate::movement::{OccupiedShape, OccupiedSweep, execution_error};
use crate::state::Bounds;

#[derive(Clone, Copy)]
pub(super) struct Probe {
    walking: usize,
    bodies: Option<usize>,
    perceived: Option<usize>,
    reverse: Option<usize>,
    parked: (usize, usize),
}
impl HeapBytes for Probe {
    fn heap_bytes(&self) -> Option<usize> {
        Some(0)
    }
}
impl Probe {
    pub(super) fn clear(self, a: &GeometryAnswers) -> bool {
        self.static_clear(a)
            && self.parked_clear(a)
            && self
                .bodies
                .is_none_or(|i| a.body_sweeps[i].fraction.is_none())
    }
    pub(super) fn static_clear(self, a: &GeometryAnswers) -> bool {
        a.walking[self.walking] && self.reverse.is_none_or(|i| a.walking[i])
    }
    fn parked_clear(self, a: &GeometryAnswers) -> bool {
        a.body_sweeps[self.parked.0..self.parked.1]
            .iter()
            .all(|q| q.fraction.is_none())
    }
    pub(super) fn observed_blocked(self, answers: &GeometryAnswers) -> bool {
        self.perceived
            .is_some_and(|i| answers.body_sweeps[i].fraction.is_some())
    }
}
pub(super) struct Checks {
    pub(super) question: GeometryQueries,
    // Bounds move from each OccupiedSweep into the question with their custody.
    funding: Vec<ByteReservation>,
}
impl Checks {
    pub(super) fn new(binding: GeometryBinding) -> Self {
        Self {
            question: GeometryQueries::new(binding),
            funding: Vec::new(),
        }
    }
    /// Account argument slots (including geometric vector growth), profile
    /// IDs and supported endpoints. OccupiedSweep funds body boxes separately.
    fn fund_probe(
        &mut self,
        budget: &ByteBudget,
        from: &SurfacePoint,
        to: &SurfacePoint,
        body_id: &str,
    ) -> Result<(), ExecutionError> {
        let bytes = heap_sum([
            2 * size_of::<WalkingSegment>()
                + 2 * size_of::<BodySweepGroup>()
                + 4 * size_of::<ByteReservation>(),
            from.surface_id.len(),
            to.surface_id.len(),
            body_id.len(),
        ])
        .and_then(|n| n.checked_mul(4))
        .ok_or(ExecutionError::Capacity)?;
        self.funding.push(budget.reserve(bytes)?);
        Ok(())
    }
    pub(super) fn box_sweep(
        &mut self,
        budget: &ByteBudget,
        from: Point,
        to: Point,
        body: &crate::state::BodyProfile,
        bounds: crate::state::Bounds,
    ) -> Result<usize, ExecutionError> {
        self.funding.push(budget.reserve(
            2 * (size_of::<Bounds>()
                + size_of::<BodySweepGroup>()
                + size_of::<ByteReservation>()
                + body.id.len()),
        )?);
        let index = self.question.body_sweeps.len();
        self.question.body_sweeps.push(BodySweepGroup {
            from,
            to,
            body: body.clone(),
            bounds: vec![bounds],
            mode: BodySweepMode::FirstHit,
        });
        Ok(index)
    }
    /// A potential holding foot must leave the winner's entire local exit
    /// clear. This private track may veto the offered foot, never select another.
    pub(super) fn check_parked<'a>(
        &mut self,
        probe: &mut Probe,
        held: &Bounds,
        body: &crate::state::BodyProfile,
        mut from: &'a SurfacePoint,
        route: impl Iterator<Item = &'a SurfacePoint>,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let start = self.question.body_sweeps.len();
        for to in route {
            if !crate::geometry::ground_sweep::disjoint_box(held, from.point(), to.point(), body) {
                self.box_sweep(budget, from.point(), to.point(), body, held.clone())?;
            }
            from = to;
        }
        probe.parked = (start, self.question.body_sweeps.len());
        Ok(())
    }
    /// Read the yielding walker's current sight once for both choices, including
    /// bodies still seen at a previous foot. Only nearby observed bounds enter
    /// these two short sweeps. Their storage lives with the provider question.
    pub(super) fn check_observed(
        &mut self,
        scope: &crate::reception::CurrentBodyReadScope<'_>,
        actor: &Entity,
        from: &SurfacePoint,
        choices: &mut [(SurfacePoint, Probe)],
        meters: &mut WorkMeters,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let body = actor.travel_body_profile();
        let mut nearby = [Vec::new(), Vec::new()];
        let mut custody = budget.reserve(0)?;
        for id in scope.state().current.keys() {
            meters.charge(&[(WorkUnit::Candidates, 1)])?;
            if id == &actor.id {
                continue;
            }
            let Some((details, pose)) = scope.observed_actor_parts(id)? else {
                continue;
            };
            let horizontal = details.effects.iter().flatten().any(|effect| {
                effect.pose == Some(crate::worlds::base_observed::ProjectedPose::Horizontal)
            });
            let bounds = OccupiedShape::from_dimensions(details.radius, details.height, horizontal)
                .at(pose.position, pose.heading);
            for (boxes, (target, _)) in nearby.iter_mut().zip(choices.iter()) {
                if crate::geometry::ground_sweep::disjoint_box(
                    &bounds,
                    from.point(),
                    target.point(),
                    &body,
                ) {
                    continue;
                }
                if boxes.len() == boxes.capacity() {
                    let extra = boxes.capacity().max(1);
                    charge(
                        &mut custody,
                        extra
                            .checked_mul(size_of::<Bounds>())
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    boxes.reserve_exact(extra);
                }
                boxes.push(bounds.clone());
            }
        }
        self.funding.push(custody);
        for (bounds, (target, probe)) in nearby.into_iter().zip(choices) {
            if !bounds.is_empty() {
                probe.perceived = Some(self.question.body_sweeps.len());
                self.question.body_sweeps.push(BodySweepGroup {
                    from: from.point(),
                    to: target.point(),
                    body: body.clone().into_owned(),
                    bounds,
                    mode: BodySweepMode::FirstHit,
                });
            }
        }
        Ok(())
    }

    /// Scan the walker's current sight once for both sides of a two-leg stationary bypass.
    /// Checks observed occupancy along both `depart -> holding` and `holding -> rejoin`.
    pub(super) fn check_observed_bypass(
        &mut self,
        scope: &crate::reception::CurrentBodyReadScope<'_>,
        actor: &Entity,
        from: &SurfacePoint,
        choices: &mut [BypassChoice],
        meters: &mut WorkMeters,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let body = actor.travel_body_profile();
        let mut nearby: Vec<[Vec<Bounds>; 2]> = choices
            .iter()
            .map(|_| [Vec::new(), Vec::new()])
            .collect();
        let mut custody = budget.reserve(0)?;
        for id in scope.state().current.keys() {
            meters.charge(&[(WorkUnit::Candidates, 1)])?;
            if id == &actor.id {
                continue;
            }
            let Some((details, pose)) = scope.observed_actor_parts(id)? else {
                continue;
            };
            let horizontal = details.effects.iter().flatten().any(|effect| {
                effect.pose == Some(crate::worlds::base_observed::ProjectedPose::Horizontal)
            });
            let bounds = OccupiedShape::from_dimensions(details.radius, details.height, horizontal)
                .at(pose.position, pose.heading);
            for (pair, choice) in nearby.iter_mut().zip(choices.iter()) {
                let segs = [
                    (from.point(), choice.holding.point()),
                    (choice.holding.point(), choice.rejoin.point()),
                ];
                for (boxes, (a, b)) in pair.iter_mut().zip(segs) {
                    if crate::geometry::ground_sweep::disjoint_box(&bounds, a, b, &body) {
                        continue;
                    }
                    if boxes.len() == boxes.capacity() {
                        let extra = boxes.capacity().max(1);
                        charge(
                            &mut custody,
                            extra
                                .checked_mul(size_of::<Bounds>())
                                .ok_or(ExecutionError::Capacity)?,
                        )?;
                        boxes.reserve_exact(extra);
                    }
                    boxes.push(bounds.clone());
                }
            }
        }
        self.funding.push(custody);
        for (pair, choice) in nearby.into_iter().zip(choices.iter_mut()) {
            let [out_boxes, pass_boxes] = pair;
            if !out_boxes.is_empty() {
                choice.outward.perceived = Some(self.question.body_sweeps.len());
                self.question.body_sweeps.push(BodySweepGroup {
                    from: from.point(),
                    to: choice.holding.point(),
                    body: body.clone().into_owned(),
                    bounds: out_boxes,
                    mode: BodySweepMode::FirstHit,
                });
            }
            if !pass_boxes.is_empty() {
                choice.pass.perceived = Some(self.question.body_sweeps.len());
                self.question.body_sweeps.push(BodySweepGroup {
                    from: choice.holding.point(),
                    to: choice.rejoin.point(),
                    body: body.clone().into_owned(),
                    bounds: pass_boxes,
                    mode: BodySweepMode::FirstHit,
                });
            }
        }
        Ok(())
    }

    /// The return/outward checkpoint may already own a static proof. Only the
    /// queued person's withdrawal is hypothetical; every other body stays solid.
    pub(super) fn without_holder(
        &mut self,
        state: &SimulationState,
        meters: &mut WorkMeters,
        actor: EntityHandle,
        from: &SurfacePoint,
        to: &SurfacePoint,
        budget: &ByteBudget,
        excluded: impl Fn(EntityHandle) -> bool,
        holder: EntityHandle,
        proof: Probe,
    ) -> Result<Probe, ExecutionError> {
        if proof.bodies.is_none() {
            return Ok(proof);
        }
        let e = entity(state, actor)?;
        self.fund_probe(budget, from, to, &e.travel_body_profile().id)?;
        let sweep = OccupiedSweep::prepare_filtered(
            &state.physical.bodies,
            &state.physical.entities,
            &state.installed.status_policy,
            e,
            &e.travel_body_profile(),
            from.point(),
            to.point(),
            budget,
            meters,
            |h| h == holder || excluded(h),
        )
        .map_err(execution_error)?;
        let (body, bounds, storage) = sweep.into_shape();
        self.funding.push(storage);
        let bodies = if bounds.is_empty() {
            None
        } else {
            let idx = self.question.body_sweeps.len();
            self.question.body_sweeps.push(BodySweepGroup {
                from: from.point(),
                to: to.point(),
                body,
                bounds,
                mode: BodySweepMode::FirstHit,
            });
            Some(idx)
        };
        Ok(Probe { bodies, ..proof })
    }
    pub(super) fn leg(
        &mut self,
        state: &SimulationState,
        meters: &mut WorkMeters,
        actor: EntityHandle,
        from: &SurfacePoint,
        to: &SurfacePoint,
        budget: &ByteBudget,
        check_reverse: bool,
    ) -> Result<Probe, ExecutionError> {
        self.filtered_leg(
            state,
            meters,
            actor,
            from,
            to,
            budget,
            check_reverse,
            |_| false,
        )
    }
    pub(super) fn filtered_leg(
        &mut self,
        state: &SimulationState,
        meters: &mut WorkMeters,
        actor: EntityHandle,
        from: &SurfacePoint,
        to: &SurfacePoint,
        budget: &ByteBudget,
        check_reverse: bool,
        excluded: impl Fn(EntityHandle) -> bool,
    ) -> Result<Probe, ExecutionError> {
        let entity = entity(state, actor)?;
        self.fund_probe(budget, from, to, &entity.travel_body_profile().id)?;
        let physical = &state.physical;
        let sweep = OccupiedSweep::prepare_filtered(
            &physical.bodies,
            &physical.entities,
            &state.installed.status_policy,
            entity,
            &entity.travel_body_profile(),
            from.point(),
            to.point(),
            budget,
            meters,
            excluded,
        )
        .map_err(execution_error)?;
        let (body, bounds, storage) = sweep.into_shape();
        self.funding.push(storage);
        let bodies = if bounds.is_empty() {
            None
        } else {
            let index = self.question.body_sweeps.len();
            self.question.body_sweeps.push(BodySweepGroup {
                from: from.point(),
                to: to.point(),
                body: body.clone(),
                bounds,
                mode: BodySweepMode::FirstHit,
            });
            Some(index)
        };
        // A voluntary step must have a supported way back even if the
        // original approach is one-way. Occupancy is checked again at rejoin.
        let reverse = check_reverse.then(|| {
            let i = self.question.walking.len();
            self.question.walking.push(WalkingSegment {
                from: to.clone(),
                to: from.clone(),
                body: body.clone(),
            });
            i
        });
        let walking = self.question.walking.len();
        self.question.walking.push(WalkingSegment {
            from: from.clone(),
            to: to.clone(),
            body,
        });
        Ok(Probe {
            walking,
            bodies,
            perceived: None,
            reverse,
            parked: (0, 0),
        })
    }
}
