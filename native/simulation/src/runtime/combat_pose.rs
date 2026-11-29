//! Evaluate the server's installed fit for a current authorized body sample.
//! Scope materialization stays with the observer publication owner.

use super::{NativeWorldSession, RuntimeError, failure};
use crate::combat_pose::{BodyFitScratch, JointTransform, active_fit};
use crate::host::{ByteBudget, ByteReservation};
use crate::simulation::SimulationState;
use crate::state::Point;
use std::mem::size_of;

pub struct CombatPoseScope<'a> {
    pub body_id: &'a str,
    pub physical_life: u64,
    pub appearance: &'a str,
    pub origin: Point,
    pub heading: f64,
    pub at: f64,
}

#[derive(Clone, Copy)]
pub struct CombatPoseSphere {
    /// Offset from the admitted origin in game axes. Heading is already applied.
    pub center: Point,
    pub radius: f64,
}

pub struct CombatPoseSample {
    pub fit_id: String,
    pub clip: String,
    pub phase: f64,
    /// Ordinary body height drives rig scale even while a fitted duck lowers
    /// the inherited coarse movement envelope.
    pub body_height: f64,
    pub shapes: Vec<CombatPoseSphere>,
    _storage: ByteReservation,
}

pub struct StampedCombatPoint<'a> {
    pub body_id: &'a str,
    pub physical_life: u64,
    pub fit_id: &'a str,
    pub clip: &'a str,
    pub phase: f64,
    pub origin: Point,
    pub heading: f64,
    pub point: Point,
}

impl NativeWorldSession {
    /// Sample only after the caller admits the observer's direct current body
    /// scope. It accepts neither historical pose extrapolation nor a claimed
    /// pose from the client. Returned shapes own their allocation reservation.
    pub fn sample_combat_pose(
        &self,
        scope: CombatPoseScope<'_>,
    ) -> Result<Option<CombatPoseSample>, RuntimeError> {
        self.require_active()?;
        let simulation = self.session.accepted().map_err(failure)?;
        sample_combat_pose(&simulation.state, scope, &self.budget)
    }

    /// Verify geometry from a previously issued observation. The caller must
    /// check the stamp and sight grant first. Native admission separately
    /// checks direct visibility, permission and current cover for the point.
    pub fn matches_stamped_combat_point(
        &self,
        intent: StampedCombatPoint<'_>,
    ) -> Result<bool, RuntimeError> {
        self.require_active()?;
        let simulation = self.session.accepted().map_err(failure)?;
        let state = &simulation.state;
        let Some(body) = state.physical.entities.get(intent.body_id).filter(|body| {
            body.physical_life() == Some(intent.physical_life)
                && body.actively_participates()
                && body.actor.as_ref().is_some_and(|actor| actor.alive)
        }) else {
            return Ok(false);
        };
        let installed = &state.installed;
        let Some(fit) = installed.manifest.fit_for_body(body).filter(|_| {
            installed
                .manifest
                .fit_digest(&body.ordinary_body_profile().id)
                == Some(intent.fit_id)
        }) else {
            return Ok(false);
        };
        let Some(clock) = fit.authorized_clock(intent.clip, intent.phase) else {
            return Ok(false);
        };
        let mut scratch = BodyFitScratch::default();
        let (prepared, at) = scratch
            .sample(
                fit,
                body.ordinary_body_profile().height,
                JointTransform::heading(intent.origin, intent.heading),
                Some(clock),
                &self.budget,
            )
            .map_err(failure)?;
        let guard = fit.held_guard(&state.physical, installed, body);
        for (index, shape) in fit.shapes().iter().enumerate() {
            if shape.guard && !guard {
                continue;
            }
            let frame = prepared
                .shape(index)
                .ok_or_else(|| failure("fitted surface is missing"))?
                .frame(at);
            let distance = crate::spatial::distance(frame.center, intent.point);
            if distance <= frame.radius + installed.spatial.epsilon {
                return Ok(true);
            }
        }
        Ok(false)
    }
}

pub(crate) fn sample_combat_pose(
    state: &SimulationState,
    scope: CombatPoseScope<'_>,
    budget: &ByteBudget,
) -> Result<Option<CombatPoseSample>, RuntimeError> {
    if scope.at != state.physical.header.sim_time {
        return Ok(None);
    }
    let Some(body) = state.physical.entities.get(scope.body_id).filter(|body| {
        body.physical_life() == Some(scope.physical_life)
            && body.actively_participates()
            && body.actor.as_ref().is_some_and(|actor| actor.alive)
            && body.world_position() == Some(scope.origin)
            && body.spatial.heading == scope.heading
            && body
                .appearance
                .as_ref()
                .and_then(crate::text::JsText::as_unicode)
                == Some(scope.appearance)
    }) else {
        return Ok(None);
    };
    let Some(fit) = active_fit(&state.installed.manifest, body) else {
        return Ok(None);
    };
    let Some(clock) = fit.clock_for(body, scope.at) else {
        return Ok(None);
    };
    let fit_id = state
        .installed
        .manifest
        .fit_digest(&body.ordinary_body_profile().id)
        .ok_or_else(|| failure("fitted combat definition is missing"))?;
    let clip = fit
        .clip_key(clock.clip)
        .ok_or_else(|| failure("fitted clip is missing"))?;
    let bytes = fit
        .shapes()
        .len()
        .checked_mul(size_of::<CombatPoseSphere>())
        .and_then(|bytes| bytes.checked_add(size_of::<CombatPoseSample>()))
        .and_then(|bytes| bytes.checked_add(fit_id.len()))
        .and_then(|bytes| bytes.checked_add(clip.len()))
        .ok_or_else(|| failure("capacity"))?;
    let storage = budget.reserve(bytes).map_err(failure)?;
    let root = JointTransform::heading(
        Point {
            x: 0.0,
            y: 0.0,
            z: 0.0,
        },
        scope.heading,
    );
    let mut scratch = BodyFitScratch::default();
    let body_height = body.ordinary_body_profile().height;
    let (prepared, phase) = scratch
        .sample(fit, body_height, root, Some(clock), budget)
        .map_err(failure)?;
    let guard = fit.held_guard(&state.physical, &state.installed, body);
    let mut shapes = Vec::new();
    shapes
        .try_reserve_exact(fit.shapes().len())
        .map_err(failure)?;
    for (index, shape) in fit.shapes().iter().enumerate() {
        if shape.guard && !guard {
            continue;
        }
        let frame = prepared
            .shape(index)
            .ok_or_else(|| failure("fitted surface is missing"))?
            .frame(phase);
        shapes.push(CombatPoseSphere {
            center: frame.center,
            radius: frame.radius,
        });
    }
    Ok(Some(CombatPoseSample {
        fit_id: fit_id.to_owned(),
        clip: clip.to_owned(),
        phase: clock.phase,
        body_height,
        shapes,
        _storage: storage,
    }))
}
