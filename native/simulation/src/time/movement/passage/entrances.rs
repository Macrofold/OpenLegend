//! Rank only reachable mouths and prove through clearance before awarding a turn.
use super::*;
struct Claim<'a> {
    passage: &'a Passage,
    actor: EntityHandle,
    side: MouthSide,
    distance: f64,
    age: f64,
    arrival: f64,
    departure: f64,
    manual: bool,
    incumbent: bool,
    lane: [f64; 2],
    // The portion from this candidate's foot through the trailing extent.
    exit: Option<(usize, SurfacePoint)>,
}
struct ClaimGroup<'a> {
    first_arrival: f64,
    walkers: IndexMap<EntityHandle, Claim<'a>>,
}
impl Claim<'_> {
    fn stop(&self) -> Stop {
        Stop {
            conflict: GroundConflict::Passage {
                key: self.passage.key.clone(),
                side: self.side,
            },
            since: self.age,
            distance: self.distance,
        }
    }
    fn overlaps(&self, other: &Self) -> bool {
        self.lane[0] < other.lane[1]
            && other.lane[0] < self.lane[1]
            && self.arrival < other.departure
            && other.arrival < self.departure
    }
}
pub(super) fn route<'a>(
    state: &'a SimulationState,
    h: EntityHandle,
    steering: &'a PreparedSteering,
    manual: bool,
) -> Result<(SurfacePoint, &'a [SurfacePoint]), ExecutionError> {
    let e = entity(state, h)?;
    let from = e
        .supported_position()
        .ok_or(ExecutionError::InvalidPosition)?;
    let path = if manual {
        steering.routes.get(&h).map(|s| s.path.as_slice())
    } else {
        action(e).map(Action::ground_motion_path)
    };
    Ok((from, path.ok_or(ExecutionError::Invariant)?))
}
fn add_claims<'a>(
    state: &'a SimulationState,
    h: EntityHandle,
    steering: &PreparedSteering,
    speed: f64,
    budget: f64,
    manual: bool,
    groups: &mut IndexMap<&'a PassageKey, ClaimGroup<'a>>,
    funding: &mut ByteReservation,
    meters: &mut WorkMeters,
) -> Result<(), ExecutionError> {
    if speed <= 0. || budget <= 0. {
        return Ok(());
    }
    let (start, path) = route(state, h, steering, manual)?;
    let e = entity(state, h)?;
    let body = e.travel_body_profile();
    let radius = body.radius + SKIN;
    // Stop distances are in the cursor's neutral pace units. Use the
    // largest physical reach for indexing and price only eligible claims.
    let grid = state.travel();
    let fixed =
        !manual && action(e).is_some_and(|a| a.evasion.is_some() || a.strike_motion.is_some());
    let cost = |i: usize, from: Point, to: Point| {
        let support = if i == 0 {
            &start.surface_id
        } else {
            &path[i - 1].surface_id
        };
        if fixed {
            distance(from, to)
        } else {
            grid.segment(support, from, to).seconds
        }
    };
    let mut previous = start.point();
    let mut travelled = 0.;
    let now = state.physical.header.sim_time;
    for (i, waypoint) in path.iter().enumerate() {
        if travelled > budget {
            break;
        }
        let next = waypoint.point();
        let len = distance(previous, next);
        if len == 0. {
            continue;
        }
        let mut err = None;
        let reachable = interpolate(
            previous,
            next,
            ((budget - travelled) * grid.max_factor() / len).clamp(0., 1.),
        );
        let visits =
            passages::visit_crossings(state, previous, reachable, radius, body.height, |p, _| {
                let Some(c) = p.crossing(previous, next, radius, body.height) else {
                    return;
                };
                if err.is_some() {
                    return;
                }
                let entry = travelled + cost(i, previous, interpolate(previous, next, c.enter));
                if entry > budget
                    || groups
                        .get(&p.key)
                        .is_some_and(|g| g.walkers.contains_key(&h))
                {
                    return;
                }
                let mut exit = None;
                let mut departure = f64::INFINITY;
                let mut lane = c.lane;
                // Scan only to the first trailing clearance. Subsequent corners or
                // another crossing belong to a future admission decision.
                let mut segment_start = previous;
                let mut path_distance = travelled;
                for (k, pt) in path.iter().enumerate().skip(i) {
                    if let Err(e) = meters.charge(&[(WorkUnit::Tests, 1)]) {
                        err = Some(ExecutionError::Work(e));
                        return;
                    }
                    let end = pt.point();
                    let Some(hit) = p.crossing(segment_start, end, radius, body.height) else {
                        break;
                    };
                    lane = [lane[0].min(hit.lane[0]), lane[1].max(hit.lane[1])];
                    if !hit.ends_inside {
                        if p.has_cleared(end, c.side, radius) {
                            let here = interpolate(segment_start, end, hit.leave);
                            let source = if k == 0 { &start } else { &path[k - 1] };
                            // The endpoint of a support transition carries its own
                            // identity; an interior point still lies on the outgoing leg.
                            let dest = if hit.leave >= 1. {
                                pt.clone()
                            } else {
                                copy_foot(source, here)
                            };
                            exit = Some((k, dest));
                            departure =
                                now + (path_distance + cost(k, segment_start, here)) / speed;
                        }
                        break;
                    }
                    path_distance += cost(k, segment_start, end);
                    segment_start = end;
                }
                let arrival = now + entry / speed;
                let conflict = GroundConflict::Passage {
                    key: p.key.clone(),
                    side: c.side,
                };
                let age = if let Some(route) = steering.routes.get(&h) {
                    route
                        .wait
                        .as_ref()
                        .and_then(|w| w.since_for(&conflict))
                        .unwrap_or(arrival)
                } else {
                    route_age(action(e), &conflict, arrival)
                };
                let add = (size_of::<Claim>() + size_of::<usize>() * 10) * 2
                    + exit.as_ref().map_or(0, |(_, p)| p.surface_id.len());
                if let Err(e) = charge(funding, add) {
                    err = Some(e);
                    return;
                }
                let group = groups.entry(&p.key).or_insert_with(|| ClaimGroup {
                    first_arrival: arrival,
                    walkers: IndexMap::new(),
                });
                group.first_arrival = group.first_arrival.min(arrival);
                group.walkers.insert(
                    h,
                    Claim {
                        passage: p,
                        actor: h,
                        side: c.side,
                        distance: entry,
                        age,
                        arrival,
                        departure,
                        manual,
                        incumbent: i == 0 && c.starts_inside,
                        lane,
                        exit,
                    },
                );
            });
        meters.charge(&[(WorkUnit::Tests, visits as u64)])?;
        if let Some(e) = err {
            return Err(e);
        }
        if len > (budget - travelled) * grid.max_factor() {
            break;
        }
        travelled += cost(i, previous, next);
        previous = next;
    }
    Ok(())
}
pub(in crate::time::movement) fn prepare(
    core: &mut CoreMutation<'_>,
    actors: impl Iterator<Item = (EntityHandle, f64, f64, bool)>,
    steering: &PreparedSteering,
    source: impl Fn(EntityHandle) -> Option<(f64, f64, bool)>,
    budget: &ByteBudget,
    binding: GeometryBinding,
) -> Result<PassageDecisions, ExecutionError> {
    let state = &*core.state;
    let meters = &mut core.journal.meters;
    let mut out = PassageDecisions {
        changes: IndexMap::new(),
        checks: Checks::new(binding),
        pending: Vec::new(),
        entrances: Vec::new(),
        approaches: Vec::new(),
        binding,
        busy: IndexSet::new(),
        priority: IndexSet::new(),
        grants: IndexMap::new(),
        _reservation: budget.reserve(size_of::<PassageDecisions>())?,
    };
    let mut scratch = budget.reserve(0)?;
    let indexed = !state.installed.geometry.passage_index.is_empty()
        || state
            .physical
            .structures
            .as_ref()
            .is_some_and(|s| !s.passages.is_empty());
    let mut groups = IndexMap::new();
    // Keys supersede any displaced route. One source participates for each life.
    let mut max_step = 0.0f64;
    let mut stationary_waiters = Vec::new();
    for (h, speed, distance, manual) in actors {
        max_step = max_step.max(distance * state.installed.geometry.travel.max_factor());
        let e = entity(state, h)?;
        if let Some(wait) = action(e).and_then(|a| a.ground_wait.as_deref()) {
            if wait.courtesy.is_some() && !manual {
                out.continue_courtesy(state, meters, h, wait, budget)?;
            } else if out.decision(h).is_none()
                && matches!(wait.conflict, GroundConflict::Passage { .. })
            {
                out.write(state, h, PassageDecision::default())?;
            } else if !manual
                && wait.courtesy.is_none()
                && matches!(wait.conflict, GroundConflict::Leg { .. })
            {
                stationary_waiters.push((h, wait.clone()));
            }
        }
        if indexed {
            add_claims(
                state,
                h,
                steering,
                speed,
                distance,
                manual,
                &mut groups,
                &mut scratch,
                meters,
            )?;
        }
    }
    for (h, wait) in stationary_waiters {
        if out.busy.contains(&h) || groups.values().any(|g| g.walkers.contains_key(&h)) {
            continue;
        }
        if let Some(pending) =
            out.offer_stationary_bypass(state, meters, |other| source(other).is_some(), h, wait, budget)?
        {
            out.pending.push(pending);
        }
    }
    // A stop at an earlier mouth cannot reserve a second opening further along
    // that route. Process reachable entrances in simulated approach order.
    groups.sort_by(|ak, a, bk, b| {
        a.first_arrival
            .total_cmp(&b.first_arrival)
            .then_with(|| ak.cmp(bk))
    });
    for claims in groups.values_mut().map(|group| &mut group.walkers) {
        claims.sort_unstable_by(|_, a, _, b| {
            let parked = |h| out.priority.contains(&h);
            b.incumbent
                .cmp(&a.incumbent)
                .then_with(|| parked(b.actor).cmp(&parked(a.actor)))
                .then_with(|| a.age.total_cmp(&b.age))
                .then_with(|| {
                    let ids = &state.physical.entities;
                    ids.resolve(a.actor)
                        .map(|e| &e.id)
                        .cmp(&ids.resolve(b.actor).map(|e| &e.id))
                })
        });
        let mut group = Vec::with_capacity(claims.len());
        for (rank, claim) in claims.values().enumerate() {
            let mut through = Vec::new();
            let mut after_yield = Vec::new();
            let mut offer = None;
            if let Some((last, end)) = &claim.exit {
                let (start, path) = route(state, claim.actor, steering, claim.manual)?;
                // A same-direction walker continuing through this exit may
                // advance in convoy. The timed solver still checks actual tracks.
                if !claim.manual {
                    // Only the lower-ranked route may step aside. If private
                    // occupancy vetoes it, do not invert the pair and thereby
                    // reveal a different maneuver to the other controller.
                    for rival in claims
                        .values()
                        .skip(rank + 1)
                        .filter(|r| !r.manual && claim.overlaps(r) && r.side != claim.side)
                    {
                        if let Some(maneuver) = out.offer(
                            state,
                            meters,
                            rival.actor,
                            claim.actor,
                            rival.stop(),
                            Some((rival.passage, rival.side)),
                            budget,
                        )? {
                            offer = Some(Box::new(maneuver));
                            break;
                        }
                    }
                }
                let companion = |actor| {
                    claims.get(&actor).is_some_and(|c| {
                        actor != claim.actor
                            && c.side == claim.side
                            && c.exit.is_some()
                            && !c.manual
                            && c.distance <= claim.distance
                            && !out.changes.get(&actor).is_some_and(|c| c.value.hold)
                    })
                };
                let mut from = &start;
                for to in path[..*last].iter().chain(std::iter::once(end)) {
                    let proof = out.checks.filtered_leg(
                        state,
                        meters,
                        claim.actor,
                        from,
                        to,
                        budget,
                        false,
                        companion,
                    )?;
                    through.push(proof);
                    if let Some(Pending::Outward { actor: holder, .. }) = offer.as_deref() {
                        after_yield.push(out.checks.without_holder(
                            state,
                            meters,
                            claim.actor,
                            from,
                            to,
                            budget,
                            companion,
                            *holder,
                            proof,
                        )?);
                    }
                    from = to;
                }
            }
            group.push(Entrant {
                actor: claim.actor,
                manual: claim.manual,
                side: claim.side,
                incumbent: claim.incumbent,
                lane: claim.lane,
                times: [claim.arrival, claim.departure],
                stop: claim.stop(),
                through,
                after_yield,
                offer,
            });
        }
        out.entrances.push(group);
    }
    out.prepare_exits(state, meters, max_step, steering, source, budget)?;
    if out.queries().is_none() {
        out.admit_entrances(state, None)?;
    }
    out.account()?;
    Ok(out)
}

impl PassageDecisions {
    pub(super) fn admit_entrances(
        &mut self,
        state: &SimulationState,
        answers: Option<&GeometryAnswers>,
    ) -> Result<(), ExecutionError> {
        for group in std::mem::take(&mut self.entrances) {
            let mut admitted: Vec<Entrant> = Vec::new();
            for mut current in group {
                if !current.incumbent
                    && (admitted.iter().any(|a| a.conflicts(&current))
                        || self.decision(current.actor).is_some_and(|d| {
                            d.hold
                                || d.path.is_some()
                                || d.max_distance
                                    .is_some_and(|limit| limit < current.stop.distance)
                        }))
                {
                    self.stop(state, current.actor, current.stop.clone())?;
                    continue;
                }
                // Test eligibility before awarding a turn. For example, an
                // oversized walker cannot starve a smaller one that actually fits.
                let clear = current
                    .through
                    .iter()
                    .all(|p| answers.is_some_and(|a| p.clear(a)));
                let mut can_grant = clear || current.incumbent;
                if !clear
                    && current
                        .after_yield
                        .iter()
                        .all(|p| answers.is_some_and(|a| p.clear(a)))
                    && let (Some(offer), Some(a)) = (current.offer.take(), answers)
                    && let Pending::Outward {
                        actor,
                        winner,
                        wait,
                        choices,
                        ..
                    } = *offer
                    && !self.busy.contains(&actor)
                    && !self.busy.contains(&winner)
                {
                    can_grant |= self.accept_outward(state, actor, winner, wait, choices, a)?;
                }
                if can_grant {
                    let GroundConflict::Passage { key, .. } = &current.stop.conflict else {
                        return Err(ExecutionError::Invariant);
                    };
                    self.grants
                        .entry(key.clone())
                        .or_default()
                        .push((current.actor, current.lane));
                    admitted.push(current);
                } else if !current.manual
                    && current.stop.distance <= state.installed.spatial.epsilon
                    && current
                        .through
                        .iter()
                        .any(|probe| answers.is_some_and(|a| !probe.static_clear(a)))
                {
                    // A closed or unsupported route belongs to normal route
                    // repair. Body waits retry in place and never spend a replan.
                    self.write(
                        state,
                        current.actor,
                        PassageDecision {
                            static_obstruction: true,
                            hold: true,
                            ..Default::default()
                        },
                    )?;
                } else {
                    self.stop(state, current.actor, current.stop)?;
                }
            }
        }
        Ok(())
    }
}
