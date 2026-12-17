//! Continuous relative sweeps over two supported tracks and their stop tails.
use super::*;

impl GroundPlan {
    pub(super) fn check_pair(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<GeometryAnswers>,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        if matches!(self.search, Search::Preferred)
            && !self
                .pair
                .as_ref()
                .ok_or(ExecutionError::Invariant)?
                .crossing_checked
        {
            self.pair.as_mut().unwrap().crossing_checked = true;
            if self.prepare_crossing(core, budget)? {
                return Ok(false);
            }
        }
        let pair = self.pair.as_mut().ok_or(ExecutionError::Invariant)?;
        if let Some((q, _)) = self.query.take() {
            let reply = answer.ok_or(ExecutionError::Invariant)?;
            q.validate_answers(&reply)
                .map_err(|_| ExecutionError::Invariant)?;
            if let Some((loser, cut)) = pair.crossing_hold.take() {
                if reply.body_sweeps.iter().any(|r| r.fraction.is_some()) {
                    self.bodies[loser].cut = self.bodies[loser].cut.min(cut);
                    self.bodies[pair.i].conflict = true;
                    self.bodies[pair.j].conflict = true;
                }
            } else {
                let mut first = None;
                let end_start = reply.body_sweeps.len() - pair.end_probes;
                for (index, r) in reply.body_sweeps.into_iter().enumerate() {
                    if let Some(f) = r.fraction {
                        let fraction = if index >= end_start { 1. } else { f };
                        first = Some(first.map_or(fraction, |old: f64| old.min(fraction)))
                    }
                }
                if let Some(f) = first {
                    // Keep a representable clearance before the provider's contact.
                    // A tail check then covers the entire rest of the interval.
                    let t = pair.at + (pair.end - pair.at) * (f - 1. / 65536.).max(0.);
                    pair.result = Some(t);
                    return Ok(true);
                }
                pair.at = pair.end;
            }
        } else if answer.is_some() {
            return Err(ExecutionError::Invariant);
        }
        let a = &self.bodies[pair.i];
        let b = &self.bodies[pair.j];
        let entities = &core.state.physical.entities;
        let ae = entities
            .resolve(a.handle)
            .ok_or(ExecutionError::MissingEntity)?;
        let be = entities
            .resolve(b.handle)
            .ok_or(ExecutionError::MissingEntity)?;
        let am = a.motion.as_ref().ok_or(ExecutionError::Invariant)?;
        let bm = b.motion.as_ref().ok_or(ExecutionError::Invariant)?;
        while pair.at < self.seconds {
            let next = |motion: &PreparedGroundMotion, cut: f64| {
                if pair.at >= cut {
                    self.seconds
                } else {
                    motion.next_knot(pair.at, cut)
                }
            };
            let end = next(am, pair.a_until).min(next(bm, pair.b_until));
            if end <= pair.at {
                return Err(ExecutionError::Invariant);
            }
            pair.end = end;
            let a0 = am.position(pair.at.min(pair.a_until));
            let a1 = am.position(end.min(pair.a_until));
            let b0 = bm.position(pair.at.min(pair.b_until));
            let b1 = bm.position(end.min(pair.b_until));
            if a0 == a1 && b0 == b1 {
                pair.at = end;
                continue;
            }
            // The travel shape stays upright. Its counterpart can turn a
            // horizontal occupied box at a corner, including at the endpoint.
            // Check a changed orientation in place so the subsequent motion's
            // outward-escape exception cannot manufacture a new overlap.
            let probes = |actor: &Entity,
                          from: Point,
                          to: Point,
                          of: Point,
                          ot: Point,
                          occupied: movement::OccupiedShape,
                          track: &PreparedGroundMotion,
                          until: f64| {
                let shape = actor.travel_body_profile();
                let probe = |from, to, bounds| {
                    (!crate::geometry::ground_sweep::disjoint_box(&bounds, from, to, &shape))
                        .then_some((from, to, bounds))
                };
                let heading = if occupied.horizontal {
                    track.heading_on_span(pair.at, until)
                } else {
                    0.
                };
                let bounds = occupied.at(of, heading);
                let relative = Point {
                    x: to.x - (ot.x - of.x),
                    y: to.y - (ot.y - of.y),
                    z: to.z - (ot.z - of.z),
                };
                let corner =
                    |at: f64, foot, other_foot, current: &crate::state::Bounds, use_new: bool| {
                        if !occupied.horizontal {
                            return None;
                        }
                        let exact = occupied.at(other_foot, track.heading_at(at.min(until)));
                        let (prior, new) = if use_new {
                            (current, &exact)
                        } else {
                            (&exact, current)
                        };
                        let grows = new.min.x < prior.min.x
                            || new.max.x > prior.max.x
                            || new.min.z < prior.min.z
                            || new.max.z > prior.max.z;
                        if grows {
                            probe(foot, foot, new.clone())
                        } else {
                            None
                        }
                    };
                let at_start = corner(pair.at, from, of, &bounds, false);
                let at_end = if occupied.horizontal {
                    corner(end, to, ot, &occupied.at(ot, heading), true)
                } else {
                    None
                };
                (probe(from, relative, bounds), at_start, at_end)
            };
            let (af, a_start, a_end) = probes(
                ae,
                a0,
                a1,
                b0,
                b1,
                b.occupied.ok_or(ExecutionError::Invariant)?,
                bm,
                pair.b_until,
            );
            let (bf, b_start, b_end) = probes(
                be,
                b0,
                b1,
                a0,
                a1,
                a.occupied.ok_or(ExecutionError::Invariant)?,
                am,
                pair.a_until,
            );
            pair.end_probes = usize::from(a_end.is_some()) + usize::from(b_end.is_some());
            let legs = [
                (af, ae),
                (bf, be),
                (a_start, ae),
                (b_start, be),
                (a_end, ae),
                (b_end, be),
            ];
            let count = legs.iter().filter(|(p, _)| p.is_some()).count();
            if count == 0 {
                pair.at = end;
                continue;
            }
            self.query = Some(funded_query(
                legs,
                count,
                core.journal,
                &mut self.binding,
                budget,
            )?);
            return Ok(false);
        }
        Ok(true)
    }
}

/// Reserve and meter each one-box cast before dispatch to the Parry worker.
pub(super) fn funded_query<const N: usize>(
    legs: [(Option<(Point, Point, crate::state::Bounds)>, &Entity); N],
    count: usize,
    core: &mut crate::execution::CandidateJournal,
    binding: &mut GeometryBinding,
    budget: &ByteBudget,
) -> Result<(GeometryQueries, ByteReservation), ExecutionError> {
    core.meters.charge(&[(WorkUnit::Tests, count as u64)])?;
    binding.serial = core.next_provider_serial()?;
    let mut q = GeometryQueries::new(*binding);
    let storage = budget.reserve(
        size_of::<GeometryQueries>()
            + count * (size_of::<BodySweepGroup>() + size_of::<crate::state::Bounds>())
            + legs
                .iter()
                .filter(|(probe, _)| probe.is_some())
                .map(|(_, e)| e.ordinary_body_profile().id.len())
                .sum::<usize>(),
    )?;
    q.body_sweeps = Vec::with_capacity(count);
    for (leg, entity) in legs {
        if let Some((from, to, bounds)) = leg {
            q.body_sweeps.push(BodySweepGroup {
                from,
                to,
                bounds: vec![bounds],
                body: entity.travel_body_profile().into_owned(),
                mode: BodySweepMode::NearestHit,
            });
        }
    }
    Ok((q, storage))
}
