//! Evaluate the server's installed fit using a directly acquired pose.
//! Current sight owns the compact anchor and its lease.

use super::{NativeWorldSession, RuntimeError, failure};
use crate::combat_pose::{BodyFitScratch, CombatPoseClock, JointTransform, active_fit};
use crate::host::retained_size::heap_record;
use crate::host::{ByteBudget, ByteReservation};
use crate::simulation::SimulationState;
use crate::state::{Entity, Point};
use std::mem::size_of;

#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct CombatPoseAnchor {
    fit: usize,
    life: u64,
    clock: CombatPoseClock,
    pub(crate) origin: Point,
    pub(crate) heading: f64,
    at: f64,
    body_height: f64,
    guard: bool,
}

heap_record!(CombatPoseAnchor {});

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
    pub at: f64,
    pub guard: bool,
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
    pub guard: bool,
    pub body_height: f64,
    pub origin: Point,
    pub heading: f64,
    pub point: Point,
}

impl NativeWorldSession {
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
                intent.body_height,
                JointTransform::heading(intent.origin, intent.heading),
                Some(clock),
                &self.budget,
            )
            .map_err(failure)?;
        for (index, shape) in fit.shapes().iter().enumerate() {
            if shape.guard && !intent.guard {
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

/// Call only from a positive direct sight acquisition. Keep phase and guard
/// with the same immutable fit, root and time. No per-observer joints are stored.
pub(crate) fn observe_combat_pose(
    state: &SimulationState,
    body: &Entity,
) -> Option<CombatPoseAnchor> {
    if !body.actively_participates() || !body.actor.as_ref().is_some_and(|actor| actor.alive) {
        return None;
    }
    let fit = active_fit(&state.installed.manifest, body)?;
    let at = state.physical.header.sim_time;
    Some(CombatPoseAnchor {
        fit: fit as *const _ as usize,
        life: body.physical_life()?,
        clock: fit.clock_for(body, at)?,
        origin: body.world_position()?,
        heading: body.spatial.heading,
        at,
        body_height: body.ordinary_body_profile().height,
        guard: fit.held_guard(&state.physical, &state.installed, body),
    })
}

/// Convert a still-admitted sight anchor into body-relative spheres for
/// presentation. The caller checks the exact current sight lease and root.
pub(crate) fn sample_combat_pose(
    state: &SimulationState,
    body_id: &str,
    appearance: &str,
    anchor: CombatPoseAnchor,
    budget: &ByteBudget,
) -> Result<Option<CombatPoseSample>, RuntimeError> {
    let Some(body) = state.physical.entities.get(body_id).filter(|body| {
        body.physical_life() == Some(anchor.life)
            && body.actively_participates()
            && body.actor.as_ref().is_some_and(|actor| actor.alive)
            && body
                .appearance
                .as_ref()
                .and_then(crate::text::JsText::as_unicode)
                == Some(appearance)
    }) else {
        return Ok(None);
    };
    let Some(fit) = state
        .installed
        .manifest
        .fit_for_body(body)
        .filter(|fit| (*fit as *const _ as usize) == anchor.fit)
    else {
        return Ok(None);
    };
    let clock = anchor.clock;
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
        anchor.heading,
    );
    let mut scratch = BodyFitScratch::default();
    let (prepared, phase) = scratch
        .sample(fit, anchor.body_height, root, Some(clock), budget)
        .map_err(failure)?;
    let mut shapes = Vec::new();
    shapes
        .try_reserve_exact(fit.shapes().len())
        .map_err(failure)?;
    for (index, shape) in fit.shapes().iter().enumerate() {
        if shape.guard && !anchor.guard {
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
        at: anchor.at,
        body_height: anchor.body_height,
        guard: anchor.guard,
        shapes,
        _storage: storage,
    }))
}
