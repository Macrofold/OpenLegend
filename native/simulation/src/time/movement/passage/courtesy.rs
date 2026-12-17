//! One voluntary move aside, a wait for the bound walk, and one checked rejoin.
use super::*;
impl PassageDecisions {
    pub(super) fn continue_courtesy(
        &mut self,
        state: &SimulationState,
        meters: &mut WorkMeters,
        h: EntityHandle,
        wait: &GroundWait,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let e = entity(state, h)?;
        let wait = wait.clone();
        let c = wait.courtesy.as_ref().ok_or(ExecutionError::Invariant)?;
        let other = c.counterpart.as_ref().and_then(|saved| {
            let other = state.physical.entities.get(&saved.entity_id)?;
            let current = action(other)?;
            (other.physical_life() == Some(saved.life)
                && current.id == saved.action_id
                && current.can_wait_for_body(other))
            .then_some(other)
        });
        if let Some(other) = other
            && !matches!(c.phase, CourtesyPhase::Returning { .. })
        {
            let cleared = if let Some(pos) = other.world_position() {
                match &wait.conflict {
                    GroundConflict::Passage { key, side } => passages::lookup(state, key)
                        .is_none_or(|p| {
                            p.has_cleared(
                                pos,
                                side.opposite(),
                                other.travel_body_profile().radius + SKIN,
                            )
                        }),
                    GroundConflict::Leg { endpoint } => {
                        let d = c.departure.point();
                        let dx = endpoint.x - d.x;
                        let dz = endpoint.z - d.z;
                        let clearance = e.travel_body_profile().radius
                            + other.travel_body_profile().radius
                            + SKIN;
                        (pos.x - d.x) * dx + (pos.z - d.z) * dz <= -clearance * dx.hypot(dz)
                    }
                }
            } else {
                true
            };
            if !cleared
                && perceived(state, e, other)?.is_some()
                && (!matches!(wait.conflict, GroundConflict::Leg { .. })
                    || perceived(state, other, e)?.is_some())
            {
                let winner = state
                    .physical
                    .entities
                    .handle(&other.id)
                    .ok_or(ExecutionError::MissingEntity)?;
                if let Some((probes, exit)) =
                    self.check_partner(state, meters, other, &wait, winner, h, budget)?
                {
                    // The holder is the only body expected to get out of the
                    // way. A newly closed gate or an unrelated occupied exit
                    // dissolves the pair even if its original action ID is live.
                    self.pending.push(Pending::Pair {
                        holder: h,
                        winner,
                        probes,
                        exit: matches!(wait.conflict, GroundConflict::Passage { .. })
                            .then_some(exit),
                    });
                } else {
                    return self.start_return(state, meters, h, wait, budget);
                }
                self.busy.extend([h, winner]);
                self.priority.insert(winner);
                if matches!(c.phase, CourtesyPhase::Outward) {
                    self.hold_winner(state, winner, &wait)?;
                }
                return self.courtesy(state, h, wait);
            }
        }
        self.start_return(state, meters, h, wait, budget)
    }
    /// Re-prove only the part of the bound walk that must pass this conflict.
    /// Do not ask an idle, hidden, rerouted, or newly boxed-in walker to make room.
    fn check_partner(
        &mut self,
        state: &SimulationState,
        meters: &mut WorkMeters,
        other: &Entity,
        wait: &GroundWait,
        winner: EntityHandle,
        holder: EntityHandle,
        budget: &ByteBudget,
    ) -> Result<Option<(Vec<Probe>, SurfacePoint)>, ExecutionError> {
        let c = wait.courtesy.as_ref().ok_or(ExecutionError::Invariant)?;
        let start = other
            .supported_position()
            .ok_or(ExecutionError::InvalidPosition)?;
        let path = &action(other).ok_or(ExecutionError::Invariant)?.path;
        let Some((index, last)) = Self::partner_exit(
            state,
            meters,
            other,
            holder,
            &wait.conflict,
            &c.departure,
            &start,
            path,
        )?
        else {
            return Ok(None);
        };
        let mut from = &start;
        let mut steps = Vec::with_capacity(index + 1);
        for to in path[..index].iter().chain(std::iter::once(&last)) {
            steps.push(self.checks.filtered_leg(
                state,
                meters,
                winner,
                from,
                to,
                budget,
                false,
                |h| h == holder,
            )?);
            from = to;
        }
        Ok(Some((steps, last)))
    }
    fn partner_exit(
        state: &SimulationState,
        meters: &mut WorkMeters,
        other: &Entity,
        holder: EntityHandle,
        conflict: &GroundConflict,
        departure: &SurfacePoint,
        start: &SurfacePoint,
        path: &[SurfacePoint],
    ) -> Result<Option<(usize, SurfacePoint)>, ExecutionError> {
        let body = other.travel_body_profile();
        let radius = body.radius + SKIN;
        let crossing = match conflict {
            GroundConflict::Passage { key, side } => match passages::lookup(state, key) {
                Some(p) => Some((p, side.opposite())),
                None => return Ok(None),
            },
            GroundConflict::Leg { .. } => None,
        };
        let mut from = start;
        for (index, to) in path.iter().enumerate() {
            meters.charge(&[(WorkUnit::Tests, 1)])?;
            let exit_fraction = if let Some((p, side)) = crossing {
                p.crossing(from.point(), to.point(), radius, body.height)
                    .filter(|hit| hit.side == side && p.has_cleared(to.point(), side, radius))
                    .map(|hit| hit.leave)
            } else if let GroundConflict::Leg { endpoint } = conflict {
                let x = endpoint.x - departure.x;
                let z = endpoint.z - departure.z;
                let clearance =
                    (radius + entity(state, holder)?.travel_body_profile().radius) * x.hypot(z);
                let offset = |foot: &SurfacePoint| {
                    (foot.x - departure.x) * x + (foot.z - departure.z) * z + clearance
                };
                let a = offset(from);
                let b = offset(to);
                (a > 0. && b <= 0.).then(|| a / (a - b))
            } else {
                None
            };
            if let Some(f) = exit_fraction {
                let dest = if f >= 1. {
                    to.clone()
                } else {
                    copy_foot(from, interpolate(from.point(), to.point(), f))
                };
                return Ok(Some((index, dest)));
            }
            from = to;
        }
        Ok(None)
    }
    fn start_return(
        &mut self,
        state: &SimulationState,
        meters: &mut WorkMeters,
        h: EntityHandle,
        mut wait: GroundWait,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let e = entity(state, h)?;
        let a = action(e).ok_or(ExecutionError::Invariant)?;
        let from = e
            .supported_position()
            .ok_or(ExecutionError::InvalidPosition)?;
        let c = wait.courtesy.as_mut().ok_or(ExecutionError::Invariant)?;
        c.counterpart = None;
        self.busy.insert(h);
        // Recheck permission every cut, including a gate closing mid-return.
        let mut choices = Vec::with_capacity(2);
        let mut add = |target: &SurfacePoint| -> Result<(), ExecutionError> {
            if (a.avoid_exposure || a.route_choice.is_some())
                && !state.installed.geometry.travel.dry_leg(&from, target)
            {
                return Ok(());
            }
            if !choices
                .iter()
                .any(|(p, _): &(SurfacePoint, Probe)| p == target)
            {
                let probe = self
                    .checks
                    .leg(state, meters, h, &from, target, budget, false)?;
                choices.push((target.clone(), probe));
            }
            Ok(())
        };
        if let CourtesyPhase::Returning { target } = &c.phase {
            add(target)?;
        } else {
            add(&c.departure)?;
            if let Some(first) = a.path.first() {
                let length = distance(c.departure.point(), first.point());
                if length > 0. {
                    let step = distance(c.departure.point(), c.holding.point()).min(length);
                    let target = same_support(
                        state,
                        &c.departure,
                        interpolate(c.departure.point(), first.point(), step / length),
                    );
                    if let Some(target) = target {
                        add(&target)?;
                    }
                }
            }
        }
        c.phase = CourtesyPhase::Holding;
        self.courtesy(state, h, wait.clone())?;
        self.pending.push(Pending::Return {
            actor: h,
            wait,
            choices,
        });
        Ok(())
    }
    pub(super) fn offer(
        &mut self,
        state: &SimulationState,
        meters: &mut WorkMeters,
        h: EntityHandle,
        winner: EntityHandle,
        stop: Stop,
        passage: Option<(&Passage, MouthSide)>,
        budget: &ByteBudget,
    ) -> Result<Option<Pending>, ExecutionError> {
        if self.busy.contains(&h) || self.busy.contains(&winner) {
            return Ok(None);
        }
        let e = entity(state, h)?;
        let other = entity(state, winner)?;
        let Some(a) = action(e).filter(|a| a.can_wait_for_body(e)) else {
            return Ok(None);
        };
        let Some(oa) = action(other).filter(|a| a.can_wait_for_body(other)) else {
            return Ok(None);
        };
        let Some(scope) = crate::reception::CurrentBodyReadScope::prepare(
            &state.reception,
            &state.physical.entities,
            &state.installed,
            &state.experience,
            &crate::worlds::InstalledEvidenceMeaning,
            &e.id,
        )?
        else {
            return Ok(None);
        };
        let Some((details, pose)) = scope.observed_actor_parts(&other.id)? else {
            return Ok(None);
        };
        let (observed, heading, peer) = (pose.position, pose.heading, details.radius);
        let depart = e
            .supported_position()
            .ok_or(ExecutionError::InvalidPosition)?;
        let first = a.path.first().ok_or(ExecutionError::Invariant)?;
        let from = depart.point();
        let own = e.travel_body_profile().radius;
        if passage.is_none() && perceived(state, other, e)?.is_none() {
            return Ok(None);
        }
        // A mathematical tangent is still a contact at the provider's f32
        // precision. Put the held footprint beyond that envelope.
        let scale = [
            from.x, from.y, from.z, observed.x, observed.y, observed.z, own, peer,
        ]
        .into_iter()
        .map(f64::abs)
        .fold(0., f64::max);
        let skin = SKIN + crate::geometry::ground_sweep::rounding(scale);
        let facing_us =
            (from.x - observed.x) * heading.sin() + (from.z - observed.z) * heading.cos() > 0.;
        let feet = if let Some((p, side)) = passage {
            if !p.plugs_mouth(side, from, own + peer + skin) {
                return Ok(None);
            }
            // A permit can veto the placement, but it cannot make another
            // actor's private route supply the reason or direction of this step.
            if !p.observed_across(side, from, observed)
                || !(facing_us || p.plugs_mouth(side.opposite(), observed, peer + skin))
            {
                return Ok(None);
            }
            p.holding_feet(side, from, first.point(), own, peer, skin)
        } else {
            let dx = first.x - from.x;
            let dz = first.z - from.z;
            let d = dx.hypot(dz);
            if d <= 0. {
                return Ok(None);
            }
            if (observed.x - from.x) * dx + (observed.z - from.z) * dz <= 0.
                || !(facing_us || distance(from, observed) <= own + peer + skin)
            {
                return Ok(None);
            }
            let offset = own + peer + skin;
            [1., -1.].map(|sign| Point {
                x: from.x + sign * dz / d * offset,
                z: from.z - sign * dx / d * offset,
                y: from.y,
            })
        };
        let peer_start = other
            .supported_position()
            .ok_or(ExecutionError::InvalidPosition)?;
        let Some((exit_index, exit)) = Self::partner_exit(
            state,
            meters,
            other,
            h,
            &stop.conflict,
            &depart,
            &peer_start,
            &oa.path,
        )?
        else {
            return Ok(None);
        };
        let footprint = crate::movement::OccupiedShape::of(e, &state.installed.status_policy)
            .map_err(crate::movement::execution_error)?;
        let mut choices = Vec::with_capacity(2);
        for p in feet {
            if let Some(target) = same_support(state, &depart, p) {
                if (a.avoid_exposure || a.route_choice.is_some())
                    && !state.installed.geometry.travel.dry_leg(&depart, &target)
                {
                    continue;
                }
                let mut probe = self
                    .checks
                    .leg(state, meters, h, &depart, &target, budget, true)?;
                let heading = crate::movement::travel_heading(
                    depart.point(),
                    target.point(),
                    e.spatial.heading,
                );
                let held = footprint.at(target.point(), heading);
                self.checks.check_parked(
                    &mut probe,
                    &held,
                    &other.travel_body_profile(),
                    &peer_start,
                    oa.path[..exit_index].iter().chain(std::iter::once(&exit)),
                    budget,
                )?;
                choices.push((target, probe));
            }
        }
        if choices.is_empty() {
            return Ok(None);
        }
        self.checks
            .check_observed(&scope, e, &depart, &mut choices, meters, budget)?;
        let holding = &choices[0].0;
        let wait = GroundWait {
            since: stop.since,
            conflict: stop.conflict,
            leg_blocked: false,
            courtesy: Some(Courtesy {
                departure: depart,
                holding: holding.clone(),
                phase: CourtesyPhase::Outward,
                counterpart: Some(RoutedWalker {
                    entity_id: other.id.clone(),
                    life: other.physical_life().ok_or(ExecutionError::Invariant)?,
                    action_id: oa.id.clone(),
                }),
            }),
        };
        Ok(Some(Pending::Outward {
            actor: h,
            winner,
            exit: passage.is_some().then_some(exit),
            wait,
            choices,
        }))
    }
    pub(super) fn accept_outward(
        &mut self,
        state: &SimulationState,
        actor: EntityHandle,
        winner: EntityHandle,
        mut wait: GroundWait,
        choices: Vec<(SurfacePoint, Probe)>,
        answers: &GeometryAnswers,
    ) -> Result<bool, ExecutionError> {
        for (holding, p) in choices {
            if !p.static_clear(answers) || p.observed_blocked(answers) {
                continue;
            }
            if !p.clear(answers) {
                // A hidden body or the winner's private route can veto the
                // walker's preferred side, but cannot choose another for it.
                break;
            }
            wait.courtesy
                .as_mut()
                .ok_or(ExecutionError::Invariant)?
                .holding = holding;
            self.hold_winner(state, winner, &wait)?;
            self.courtesy(state, actor, wait)?;
            self.busy.extend([actor, winner]);
            self.priority.insert(winner);
            return Ok(true);
        }
        Ok(false)
    }
}
