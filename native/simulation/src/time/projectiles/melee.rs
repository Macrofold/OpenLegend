//! Active melee shares the projectile interval so a swing cannot skip over a
//! moving target or installed obstruction between two elapsed calls.
use super::{Candidate, first_motion, fitted_motion_pose};
use crate::combat_pose::{BodyFitScratch, BodySweep, FittedEquipment, active_fit};
use crate::contact::StrikePhase;
use crate::contact::sweep::{self, FittedStrikeContact, StrikeBoundary, StrikeInterception, StrikeSpan, StruckBody};
use crate::execution::{CoreMutation, ExecutionError};
use crate::geometry::{GeometryQueries, SolidSphereHit, SolidSphereSweep};
use crate::host::{ByteBudget, ByteReservation};
use crate::spatial::{Extent, distance, interpolate, moving_point_contact};
use crate::state::{EntityHandle, Point};
use crate::work::WorkUnit;
use std::mem::size_of;

pub(super) struct MeleePrediction {
    swings: Vec<PredictedStrike>,
    clock_step: f64,
    _memory: ByteReservation,
}

struct PredictedStrike {
    span: StrikeSpan,
    hit: Option<StrikeBoundary>,
}

pub(in crate::time) struct StrikeBoundaries {
    hits: Vec<StrikeBoundary>,
    _memory: ByteReservation,
}

impl StrikeBoundaries {
    pub(in crate::time) fn entities(&self) -> impl Iterator<Item = EntityHandle> + '_ {
        self.hits.iter().map(|hit| hit.source)
    }

    pub(in crate::time) fn hit(&self, source: EntityHandle) -> Option<StrikeInterception> {
        self.hits.iter().find(|hit| hit.source == source).map(|hit| hit.interception)
    }
}

pub(in crate::time) fn has_active(core: &CoreMutation<'_>, roster: &super::NativeParticipants) -> bool {
    core.state.installed.manifest.has_strikes() && roster.actors().iter().any(|handle| {
        core.state.physical.entities.resolve(*handle).is_some_and(|entity| {
            entity.actor.as_ref().and_then(|actor| actor.action.as_ref())
                .is_some_and(|action| action.strike_phase == Some(StrikePhase::Active))
        })
    })
}

impl MeleePrediction {
    pub(super) fn prepare(
        core: &CoreMutation<'_>,
        roster: &super::NativeParticipants,
        horizon: f64,
        queries: &mut GeometryQueries,
        bound: &mut f64,
        budget: &ByteBudget,
    ) -> Result<Option<Self>, ExecutionError> {
        if !core.state.installed.manifest.has_strikes() { return Ok(None); }
        let physical = &core.state.physical;
        let now = physical.header.sim_time;
        let active = roster.actors().iter().filter_map(|handle| {
            let entity = physical.entities.resolve(*handle)?;
            let action = entity.actor.as_ref()?.action.as_ref()?;
            (action.strike_phase == Some(StrikePhase::Active)).then_some((*handle, entity, action))
        });
        let count = active.clone().count();
        if count == 0 { return Ok(None); }
        let memory = budget.reserve(count.checked_mul(size_of::<PredictedStrike>() + size_of::<SolidSphereSweep>())
            .ok_or(ExecutionError::Capacity)?)?;
        let mut scratch = BodyFitScratch::default();
        let mut swings = Vec::with_capacity(count);
        queries.solid_sphere_sweeps.try_reserve_exact(count).map_err(|_| ExecutionError::Capacity)?;
        for (handle, entity, action) in active {
            if let Some(span) = sweep::span(&core.state.installed, &physical.entities, handle, entity, action,
                now, horizon, &mut scratch, budget)? {
                *bound = bound.min(span.seconds);
                queries.solid_sphere_sweeps.push(span.sweep);
                swings.push(PredictedStrike { span, hit: None });
            }
        }
        Ok(Some(Self { swings, clock_step: now.next_up() - now, _memory: memory }))
    }

    pub(super) fn may_contact(&self, handle: EntityHandle, point: Point, reach: f64) -> bool {
        self.swings.iter().any(|entry| entry.span.source != handle && nearby(entry.span.sweep, point, reach))
    }

    pub(super) fn consider_solids(&mut self, answers: Vec<Option<SolidSphereHit>>, bound: &mut f64) {
        for (strike, hit) in self.swings.iter_mut().zip(answers) {
            if let Some(hit) = hit {
                let seconds = at_clock_step(strike.span.seconds * hit.fraction, self.clock_step);
                *bound = bound.min(seconds);
                strike.hit = Some(StrikeBoundary { source: strike.span.source, seconds, interception: StrikeInterception::Solid });
            }
        }
    }

    pub(super) fn consider_bodies(
        &mut self,
        core: &mut CoreMutation<'_>,
        candidates: &[Candidate],
        bound: &mut f64,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let mut scratch = BodyFitScratch::default();
        let physical = &core.state.physical;
        let installed = &core.state.installed;
        for strike in &mut self.swings {
            let span = strike.span;
            for candidate in candidates.iter().filter(|candidate| candidate.handle != span.source) {
                let body = physical.entities.resolve(candidate.handle).ok_or(ExecutionError::Invariant)?;
                let motion = first_motion(candidate);
                let seconds = motion.map_or(span.seconds, |(at, _)| at.min(span.seconds));
                if seconds <= 0.0 { continue; }
                let sweep = [span.sweep.from, interpolate(span.sweep.from, span.sweep.to, seconds / span.seconds)];
                let mut contact = |stays: bool| -> Result<Option<(f64, StrikeInterception)>, ExecutionError> {
                    let root_from = candidate.point;
                    let root_to = motion.filter(|(duration, _)| !stays && *duration > 0.0)
                        .map_or(root_from, |(duration, pose)| interpolate(root_from, pose, seconds / duration));
                    let until = bound.min(seconds);
                    let relative_reach = distance(root_from, root_to);
                    core.journal.meters.charge(&[(WorkUnit::Candidates, 1)])?;
                    let fit = active_fit(&installed.manifest, body);
                    let height = body.ordinary_body_profile().height;
                    let envelope = fit.map_or(candidate.extent.height + candidate.extent.radius, |fit| {
                        fit.reach() * (height / fit.reference_height())
                    });
                    if !nearby(span.sweep, root_from, envelope + relative_reach) { return Ok(None); }
                    let (at, fitted) = if let Some(fit) = fit {
                        let (heading, moving, turn_after) =
                            fitted_motion_pose(body, root_from, root_to, seconds, until / seconds);
                        let now = physical.header.sim_time;
                        let current_clock = fit.clock_for(body, now);
                        let clock = if until > 0.0 {
                            fit.clock_for_motion(body, now, moving)
                        } else {
                            current_clock
                        };
                        let starts = if heading != body.spatial.heading || clock != current_clock {
                            turn_after.max(self.clock_step)
                        } else {
                            0.0
                        };
                        let Some((at, contact)) = (BodySweep {
                            roots: [root_from, root_to], flight: sweep,
                            heading, height, clock,
                            equipment: FittedEquipment { guard: fit.held_guard(physical, installed, body), worn: false },
                            seconds, starts, until,
                        }).striking_contact(fit, &mut scratch, budget, &mut core.journal.meters, span.sweep.radius)?
                        else { return Ok(None); };
                        (at, Some(FittedStrikeContact {
                            predicted: contact,
                            fit: fit as *const _ as usize,
                            center: interpolate(sweep[0], sweep[1], at / seconds),
                            radius: span.sweep.radius,
                            moving,
                        }))
                    } else {
                        core.journal.meters.charge(&[(WorkUnit::Tests, 1)])?;
                        let Some(fraction) = coarse_contact(sweep, [root_from, root_to], candidate.extent,
                            span.sweep.radius, until / seconds) else { return Ok(None); };
                        (fraction * seconds, None)
                    };
                    let root = interpolate(root_from, root_to, at / seconds);
                    let direction = Point {
                        x: sweep[1].x - sweep[0].x - (root_to.x - root_from.x),
                        y: sweep[1].y - sweep[0].y - (root_to.y - root_from.y),
                        z: sweep[1].z - sweep[0].z - (root_to.z - root_from.z),
                    };
                    let interception = body.physical_life().map_or(StrikeInterception::Solid, |life| {
                        StrikeInterception::Body(StruckBody { handle: candidate.handle, life, root, direction, fitted })
                    });
                    Ok(Some((at, interception)))
                };
                let mut hit = contact(false)?;
                if candidate.air.as_ref().is_some_and(|air| air.can_stay)
                    && let Some(resting) = contact(true)?
                    && hit.is_none_or(|moving| resting.0 < moving.0)
                {
                    hit = Some(resting);
                }
                if let Some((at, interception)) = hit.map(|(at, hit)| (at_clock_step(at, self.clock_step), hit))
                    && strike.hit.is_none_or(|prior| at < prior.seconds)
                {
                    strike.hit = Some(StrikeBoundary { source: span.source, seconds: at, interception });
                    *bound = bound.min(at);
                }
                if seconds >= self.clock_step { *bound = bound.min(seconds); }
            }
        }
        Ok(())
    }

    pub(super) fn boundaries(&self, at: f64, budget: &ByteBudget) -> Result<Option<StrikeBoundaries>, ExecutionError> {
        let hits = self.swings.iter().filter_map(|entry| entry.hit).filter(|hit| hit.seconds == at);
        let count = hits.clone().count();
        if count == 0 { return Ok(None); }
        let memory = budget.reserve(count.checked_mul(size_of::<StrikeBoundary>()).ok_or(ExecutionError::Capacity)?)?;
        Ok(Some(StrikeBoundaries { hits: hits.collect(), _memory: memory }))
    }
}

fn at_clock_step(at: f64, clock_step: f64) -> f64 {
    if at < clock_step { 0.0 } else { at }
}

fn nearby(sweep: SolidSphereSweep, point: Point, envelope: f64) -> bool {
    let middle = interpolate(sweep.from, sweep.to, 0.5);
    distance(point, middle) <= distance(sweep.from, middle) + envelope + sweep.radius
}

// Exact sphere against an existing coarse capsule. A short cylindrical body
// uses its squared separation function below, to avoid striking outside the
// rounded edge of a swept cylinder.
fn coarse_contact(
    stroke: [Point; 2], roots: [Point; 2], extent: Extent, radius: f64, until: f64,
) -> Option<f64> {
    let relative = |at: f64| {
        let center = interpolate(stroke[0], stroke[1], at);
        let root = interpolate(roots[0], roots[1], at);
        Point { x: center.x - root.x, y: center.y - root.y, z: center.z - root.z }
    };
    let from = relative(0.0);
    let to = relative(1.0);
    let travel = Point { x: to.x - from.x, y: to.y - from.y, z: to.z - from.z };
    let capsule = extent.height >= 2.0 * extent.radius;
    let nearest = |at: f64| {
        let p = relative(at);
        let surface = if capsule {
            Point { x: 0.0, y: p.y.clamp(extent.radius, extent.height - extent.radius), z: 0.0 }
        } else {
            let scale = (extent.radius / p.x.hypot(p.z)).min(1.0);
            Point { x: p.x * scale, y: p.y.clamp(0.0, extent.height), z: p.z * scale }
        };
        let normal = Point { x: p.x - surface.x, y: p.y - surface.y, z: p.z - surface.z };
        normal
    };
    let approaching = |normal: Point| normal.x * travel.x + normal.y * travel.y + normal.z * travel.z;
    let fraction = if capsule {
        let under = roots.map(|root| Point { y: root.y - radius, ..root });
        let expanded = Extent { radius: extent.radius + radius, height: extent.height + 2.0 * radius };
        let contact = moving_point_contact(stroke[0], stroke[1], under[0], under[1], expanded)?;
        (contact.enter <= until && approaching(nearest(contact.enter)) < 0.0).then_some(contact.enter)?
    } else {
        let inside = |at| { let n = nearest(at); n.x*n.x + n.y*n.y + n.z*n.z <= radius*radius };
        if approaching(nearest(0.0)) >= 0.0 { return None; }
        if inside(0.0) { 0.0 } else {
            // Distance squared to this convex body is convex along the line.
            let minimum = first_true(until, |at| approaching(nearest(at)) >= 0.0);
            if !inside(minimum) { return None; }
            first_true(minimum, inside)
        }
    };
    (approaching(nearest(fraction)) < 0.0).then_some(fraction)
}

fn first_true(mut upper: f64, condition: impl Fn(f64) -> bool) -> f64 {
    let mut lower = 0.0;
    for _ in 0..40 {
        let middle = (lower + upper) * 0.5;
        if condition(middle) { upper = middle; } else { lower = middle; }
    }
    upper
}
