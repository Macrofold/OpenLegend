//! Shared pose and geometry for one authored active melee stroke.

use crate::combat_pose::{BodyFitScratch, FittedContact, JointTransform, PoseEndpoint, PoseLayer, ValidatedFit};
use crate::execution::ExecutionError;
use crate::geometry::SolidSphereSweep;
use crate::host::ByteBudget;
use crate::simulation::InstalledWorld;
use crate::state::{Action, Entity, EntityHandle, Point};

use super::{StrikeFit, StrikePhase};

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
    pub fitted: Option<FittedContact>,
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

/// Pose the striking sphere at the original authored phase knots. The source
/// faces the selected opponent and holds its stance during the active window.
/// Starting a shorter provider query clips the original line.
pub(crate) fn span(
    world: &InstalledWorld,
    source: EntityHandle,
    entity: &Entity,
    action: &Action,
    now: f64,
    horizon: f64,
    scratch: &mut BodyFitScratch,
    budget: &ByteBudget,
) -> Result<Option<StrikeSpan>, ExecutionError> {
    if action.strike_phase != Some(StrikePhase::Active) || action.remaining_seconds <= 0.0 {
        return Ok(None);
    }
    let (fit, clip, strike) = installed(world, entity, action).ok_or(ExecutionError::Invariant)?;
    let index = fit.shapes().iter().position(|shape| shape.key == strike.surface)
        .ok_or(ExecutionError::Invariant)?;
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
        entity.spatial.heading,
    );
    let layers = |phase| [PoseLayer { clip, phase, weight: 1.0, mask: None }];
    let from = layers(previous);
    let to = layers(next);
    let prepared = scratch.prepare(
        fit,
        entity.actual_height(),
        PoseEndpoint { root, layers: &from, transition: None },
        PoseEndpoint { root, layers: &to, transition: None },
        budget,
    )?;
    let motion = prepared.shape(index).ok_or(ExecutionError::Invariant)?;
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
