//! Shared pose and geometry for one authored active melee stroke.

use crate::combat_pose::{
    BodyFitScratch, FitSphere, FittedContact, JointTransform, PoseEndpoint, PoseLayer, ValidatedFit,
    active_fit, sweep_sphere,
};
use crate::execution::ExecutionError;
use crate::geometry::SolidSphereSweep;
use crate::host::ByteBudget;
use crate::simulation::{InstalledWorld, PhysicalState};
use crate::state::{Action, Entity, EntityHandle, EntityStore, Point};
use crate::work::{WorkMeters, WorkUnit};

use super::{ContactRead, StrikeFit, StrikePhase};

/// The current motion segment, shortened only by a selected mechanical boundary.
#[derive(Clone, Copy)]
pub(crate) struct StrikeSpan {
    pub source: EntityHandle,
    pub sweep: SolidSphereSweep,
    pub seconds: f64,
}

#[derive(Clone, Copy)]
pub(crate) struct StruckBody {
    pub handle: EntityHandle,
    pub life: u64,
    pub root: Point,
    pub direction: Point,
    pub fitted: Option<FittedStrikeContact>,
}

#[derive(Clone, Copy)]
pub(crate) struct FittedStrikeContact {
    pub predicted: FittedContact,
    pub fit: usize,
    pub center: Point,
    pub radius: f64,
    pub moving: bool,
}

impl FittedStrikeContact {
    /// Recheck only the selected surface after earlier work at the same
    /// timestamp could move it or withdraw the fitted equipment. Refresh the
    /// contact frame before applying effects without rerunning candidate search.
    pub(crate) fn recheck<'a>(
        self,
        installed: &'a InstalledWorld,
        physical: &PhysicalState,
        target: &Entity,
        budget: &ByteBudget,
        meters: &mut WorkMeters,
    ) -> Result<Option<(&'a FitSphere, FittedContact)>, ExecutionError> {
        let Some(fit) = active_fit(&installed.manifest, target)
            .filter(|fit| (*fit as *const _ as usize) == self.fit)
        else { return Ok(None); };
        let Some(surface) = fit.shapes().get(self.predicted.surface) else { return Ok(None); };
        if surface.guard && !fit.held_guard(physical, installed, target) {
            return Ok(None);
        }
        let height = target.ordinary_body_profile().height;
        let foot = target.world_position().ok_or(ExecutionError::InvalidPosition)?;
        let clock = fit.clock_for_motion(target, physical.header.sim_time, self.moving);
        let mut scratch = BodyFitScratch::default();
        let (prepared, at) = scratch.sample(
            fit, height, JointTransform::heading(foot, target.spatial.heading), clock, budget,
        )?;
        let frame = prepared.shape(self.predicted.surface).ok_or(ExecutionError::Invariant)?.frame(at);
        let epsilon = installed.spatial.epsilon;
        meters.charge(&[(WorkUnit::Tests, 1)])?;
        let Some(actual) = sweep_sphere(
            self.center, self.center, self.radius + epsilon,
            frame.center, frame.center, frame.radius, 0.0..=0.0,
        ) else { return Ok(None); };
        Ok(Some((surface, FittedContact {
            geometry: crate::combat_pose::SphereContact {
                point: actual.point, normal: actual.normal, ..self.predicted.geometry
            },
            frame,
            local_point: frame.local_point(actual.point, height / fit.reference_height()),
            ..self.predicted
        })))
    }
}

#[derive(Clone, Copy)]
pub(crate) enum StrikeInterception {
    Solid,
    Body(StruckBody),
}

#[derive(Clone, Copy)]
pub(crate) struct StrikeBoundary {
    pub source: EntityHandle,
    pub seconds: f64,
    pub interception: StrikeInterception,
}

pub(crate) fn installed<'a>(
    installed: &'a InstalledWorld,
    entity: &Entity,
    action: &Action,
) -> Option<(&'a ValidatedFit, usize, &'a StrikeFit)> {
    let fit = installed.manifest.fit_for_body(entity)?;
    let (clip, fit_strike) = fit.strike(action.definition_id.as_deref()?)?;
    Some((fit, clip, fit_strike))
}

/// Match the motion fit to the actual still-equipped item lot and the
/// action's admitted definition pins. A replaced or unequipped lot cannot
/// supply a previously prepared stroke.
pub(crate) fn authorized<'a>(
    world: &'a InstalledWorld,
    entities: &EntityStore,
    entity: &Entity,
    action: &Action,
) -> Option<(&'a ValidatedFit, usize, &'a StrikeFit)> {
    let installed = installed(world, entity, action)?;
    let contact = ContactRead::action(world, entities, entity, action)?;
    installed.2.matches(contact.kind).then_some(installed)
}

/// Both prediction and settlement use the same still-supported standing
/// stroke. A displaced or incapacitated source cannot hold a boundary open.
pub(crate) fn active_stance(world: &InstalledWorld, source: &Entity) -> Result<bool, ExecutionError> {
    Ok(source.actively_participates()
        && source.actor.as_ref().is_some_and(|actor| actor.alive && !actor.incapacitated)
        && source.spatial.flight.is_none()
        && source.spatial.fall_velocity.is_none()
        && source.spatial.local_pose.is_none()
        && super::motion::support_parts(source).is_some()
        && !world.capabilities.capability_blocked(Some(source), "actions")?)
}

/// Pose the striking sphere at the original authored phase knots. The source
/// holds its stance during the active window. Deliberate strikes keep their
/// accepted yaw if the opponent has moved since the start of preparation.
/// Starting a shorter provider query clips the original line.
pub(crate) fn span(
    world: &InstalledWorld,
    entities: &EntityStore,
    source: EntityHandle,
    entity: &Entity,
    action: &Action,
    now: f64,
    horizon: f64,
    scratch: &mut BodyFitScratch,
    budget: &ByteBudget,
) -> Result<Option<StrikeSpan>, ExecutionError> {
    if action.strike_phase != Some(StrikePhase::Active)
        || action.remaining_seconds <= 0.0
        || !active_stance(world, entity)?
    {
        return Ok(None);
    }
    let Some((fit, clip, strike)) = authorized(world, entities, entity, action) else {
        return Ok(None);
    };
    let elapsed = (strike.seconds - action.remaining_seconds).max(0.0);
    let progress = strike.phase(elapsed);
    let rate = (strike.end_phase - strike.begin_phase) / strike.seconds;
    let clock_step = now.next_up() - now;
    // Decrementing remaining time and converting it back to a clip phase
    // can put an exact knot just below its authored value. Cross only the
    // roundoff that the current world clock cannot represent as another step.
    let phase_resolution = (clock_step * rate).max(8.0 * f64::EPSILON);
    let phase = fit.clip_next_knot(clip, progress)
        .filter(|knot| *knot < strike.end_phase && *knot - progress <= phase_resolution)
        .unwrap_or(progress);
    let previous = fit.clip_previous_knot(clip, phase).unwrap_or(strike.begin_phase)
        .max(strike.begin_phase);
    let next = fit.clip_next_knot(clip, phase).unwrap_or(strike.end_phase)
        .min(strike.end_phase);
    if next <= phase || next <= previous || action.remaining_seconds < clock_step {
        return Ok(None);
    }
    let root = JointTransform::heading(
        entity.world_position().ok_or(ExecutionError::InvalidPosition)?,
        action.strike_heading.unwrap_or(entity.spatial.heading),
    );
    let layers = |phase| [PoseLayer { clip, phase, weight: 1.0, mask: None }];
    let from = layers(previous);
    let to = layers(next);
    let prepared = scratch.prepare(
        fit,
        entity.ordinary_body_profile().height,
        PoseEndpoint { root, layers: &from, transition: None },
        PoseEndpoint { root, layers: &to, transition: None },
        budget,
    )?;
    let motion = prepared.striking_shape(strike).ok_or(ExecutionError::Invariant)?;
    let segment_end = if next == strike.end_phase { action.remaining_seconds } else { (next - phase) / rate };
    let seconds = segment_end.min(action.remaining_seconds).min(horizon);
    let end_phase = (phase + (next - phase) * (seconds / segment_end)).min(next);
    let frame = |point| motion.frame((point - previous) / (next - previous));
    Ok(Some(StrikeSpan {
        source,
        sweep: SolidSphereSweep {
            from: frame(phase).center,
            to: frame(end_phase).center,
            radius: motion.from.radius,
        },
        seconds,
    }))
}
