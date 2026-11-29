//! Evaluate the server's installed fit using a directly acquired pose.
//! Current sight owns the compact anchor and its lease.

use super::{NativeWorldSession, RuntimeError, failure};
use crate::combat_pose::{
    BodyFitScratch, CombatPoseClock, JointTransform, SphereFrame, ValidatedFit, active_fit,
};
use crate::host::retained_size::heap_record;
use crate::host::{ByteBudget, ByteReservation};
use crate::simulation::SimulationState;
use crate::state::{Entity, Placement, Point};
use crate::time::witness_motion::WitnessedContactMotion;
use std::mem::size_of;

#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct CombatPoseAnchor {
    fit: usize,
    life: u64,
    clock: CombatPoseClock,
    pub(crate) origin: Point,
    pub(crate) heading: f64,
    pub(crate) at: f64,
    body_height: f64,
    guard: bool,
    weapon_strike: bool,
    ground_motion: Option<u64>,
    local_avoidance_ready_at: Option<f64>,
}

heap_record!(CombatPoseAnchor {});

/// Exact endpoints retained within one direct sight lease.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct CombatPoseAnchors {
    pub(crate) current: CombatPoseAnchor,
    pub(crate) previous: Option<CombatPoseAnchor>,
}

heap_record!(CombatPoseAnchors {});

#[derive(Clone, Copy, serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct CombatPoseKnot {
    pub at: f64,
    pub phase: f64,
    pub origin: Point,
    pub heading: f64,
}

impl CombatPoseAnchor {
    fn knot(self) -> CombatPoseKnot {
        CombatPoseKnot {
            at: self.at,
            phase: self.clock.phase,
            origin: self.origin,
            heading: self.heading,
        }
    }

    pub(crate) fn follows_motion(self, earlier: Self) -> bool {
        earlier.at < self.at
            && earlier.life == self.life
            && earlier.fit == self.fit
            && earlier.ground_motion.is_some()
            && earlier.ground_motion == self.ground_motion
            && earlier.local_avoidance_ready_at == self.local_avoidance_ready_at
            && earlier.origin != self.origin
            && earlier.heading == self.heading
            && earlier.body_height == self.body_height
            && earlier.guard == self.guard
            && earlier.weapon_strike == self.weapon_strike
    }

    /// Keep one heading only when the maximum modeled surface displacement
    /// from the old heading fits the installed spatial error allowance.
    pub(crate) fn align_witnessed_start(
        self,
        mut earlier: Self,
        fit: &ValidatedFit,
        epsilon: f64,
    ) -> Option<Self> {
        let reach = fit.reach() * (self.body_height / fit.reference_height());
        let angular_chord = 2.0 * ((self.heading - earlier.heading) * 0.5).sin().abs();
        if angular_chord * reach > epsilon {
            return None;
        }
        earlier.heading = self.heading;
        (self.follows_motion(earlier) && fit.continuous_move_span(earlier.clock, self.clock))
            .then_some(earlier)
    }

    /// Trim the clock and root of an already proved straight ground leg.
    pub(crate) fn trim_witnessed_start(self, mut earlier: Self, at: f64, origin: Point) -> Self {
        let fraction = (at - earlier.at) / (self.at - earlier.at);
        earlier.clock.phase += (self.clock.phase - earlier.clock.phase) * fraction;
        earlier.at = at;
        earlier.origin = origin;
        earlier
    }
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
    pub from: CombatPoseKnot,
    pub until: CombatPoseKnot,
    pub guard: bool,
    pub strike_attachment: Option<String>,
    /// Ordinary body height drives rig scale even while a fitted duck lowers
    /// the inherited coarse movement envelope.
    pub body_height: f64,
    /// One center per shape at each interior fitted clip boundary.
    pub intermediate: Vec<CombatPoseCenters>,
    pub shapes: Vec<CombatPoseSphere>,
    pub end_centers: Vec<Point>,
    /// The endpoint itself requires the separately admitted motion proof.
    pub requires_witnessed_motion: bool,
    _storage: ByteReservation,
}

pub struct CombatPoseCenters {
    pub at: f64,
    pub centers: Vec<Point>,
}

pub struct StampedCombatPoint<'a> {
    pub body_id: &'a str,
    pub physical_life: u64,
    pub fit_id: &'a str,
    pub clip: &'a str,
    pub from: CombatPoseKnot,
    pub until: CombatPoseKnot,
    pub displayed_at: f64,
    pub guard: bool,
    pub body_height: f64,
    pub point: Point,
}

/// A player's own published pose. It authorizes presentation within the
/// current pose interval, and carries no hit shapes or public aiming stamp.
#[derive(Clone, Copy, PartialEq, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct CombatAnimationCue<Text> {
    pub fit_sha256: Text,
    pub clip: Text,
    pub phase: f64,
    pub at: f64,
    pub rate: f64,
    pub until: f64,
    pub body_height: f64,
    pub guard: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub strike_attachment: Option<Text>,
}

impl CombatAnimationCue<&str> {
    /// Copy borrowed presentation labels. The projection owner reserves them first.
    pub fn into_owned(self) -> CombatAnimationCue<String> {
        CombatAnimationCue {
            fit_sha256: self.fit_sha256.into(),
            clip: self.clip.into(),
            phase: self.phase,
            at: self.at,
            rate: self.rate,
            until: self.until,
            body_height: self.body_height,
            guard: self.guard,
            strike_attachment: self.strike_attachment.map(str::to_owned),
        }
    }
}

pub(crate) fn own_combat_animation<'a>(
    state: &'a SimulationState,
    body: &Entity,
) -> Option<CombatAnimationCue<&'a str>> {
    let actor = body.actor.as_ref().filter(|actor| actor.alive && !actor.incapacitated)?;
    let duck = body.spatial.local_pose.as_ref();
    let action = actor.action.as_ref();
    let active_strike = action.filter(|action| action.strike_phase == Some(crate::contact::StrikePhase::Active));
    if active_strike.is_none() && !action.is_some_and(|action| action.guard.is_some()) && duck.is_none() {
        return None;
    }
    let manifest = &state.installed.manifest;
    let fit = active_fit(manifest, body)?;
    let strike = active_strike.and_then(|action| {
        crate::contact::sweep::authorized(&state.installed, &state.physical.entities, body, action)
    });
    if active_strike.is_some() && strike.is_none() {
        return None;
    }
    let guard = fit.held_guard(&state.physical, &state.installed, body);
    if strike.is_none() && !guard && duck.is_none() {
        return None;
    }
    let at = state.physical.header.sim_time;
    let clock = fit.clock_for(body, at)?;
    let strike = strike.filter(|(_, clip, _)| *clip == clock.clip);
    let end = strike.map_or(1.0, |(_, _, strike)| strike.end_phase);
    let rate = if clock.phase < end { clock.rate() } else { 0.0 };
    let until = if rate > 0.0 { at + (end - clock.phase) / rate } else { at };
    let until = duck.map_or(until, |pose| until.min(pose.restore_at.max(at)));
    let rate = if until > at { rate } else { 0.0 };
    let profile = body.ordinary_body_profile();
    Some(CombatAnimationCue {
        fit_sha256: manifest.fit_digest(&profile.id)?,
        clip: fit.clip_key(clock.clip)?,
        phase: clock.phase,
        at,
        rate,
        until,
        body_height: profile.height,
        guard,
        strike_attachment: strike.and_then(|(_, _, strike)| {
            strike.equipment.as_ref().map(|gear| gear.item_id.as_str())
        }),
    })
}

impl NativeWorldSession {
    /// Verify geometry from a previously issued observation. The caller must
    /// check the stamp and sight grant first. Native admission separately
    /// checks direct visibility, permission and current cover for the point.
    pub fn matches_stamped_combat_point(
        &self,
        intent: StampedCombatPoint<'_>,
    ) -> Result<bool, RuntimeError> {
        if !(intent.from.at..=intent.until.at).contains(&intent.displayed_at) {
            return Ok(false);
        }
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
        let span = intent.until.at - intent.from.at;
        let fraction = if span == 0.0 {
            0.0
        } else {
            (intent.displayed_at - intent.from.at) / span
        };
        let phase = intent.from.phase + (intent.until.phase - intent.from.phase) * fraction;
        let origin = crate::spatial::interpolate(intent.from.origin, intent.until.origin, fraction);
        let Some(clock) = fit.authorized_clock(intent.clip, phase) else {
            return Ok(false);
        };
        let mut scratch = BodyFitScratch::default();
        let (prepared, at) = scratch
            .sample(
                fit,
                intent.body_height,
                JointTransform::heading(origin, intent.from.heading),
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

/// Snapshot the fitted clock at a visual evidence boundary. Publish it only
/// through a positive direct sight acquisition or an approved motion proof.
/// No per-observer joints are stored.
pub(crate) fn observe_combat_pose(
    state: &SimulationState,
    body: &Entity,
) -> Option<CombatPoseAnchor> {
    if !body.actively_participates() || !body.actor.as_ref().is_some_and(|actor| actor.alive) {
        return None;
    }
    let fit = active_fit(&state.installed.manifest, body)?;
    let at = state.physical.header.sim_time;
    let clock = fit.clock_for(body, at)?;
    let active = body.actor.as_ref()
        .and_then(|actor| actor.action.as_ref())
        .filter(|action| action.strike_phase == Some(crate::contact::StrikePhase::Active));
    let weapon_strike = if let Some(action) = active {
        let (_, clip, strike) = crate::contact::sweep::authorized(
            &state.installed, &state.physical.entities, body, action,
        )?;
        clip == clock.clip && strike.equipment.is_some()
    } else {
        false
    };
    let ground_motion = body.actor.as_ref().and_then(|actor| actor.action.as_ref()).and_then(|action| {
        let Placement::World { motion_continuity_revision, .. } = body.placement.as_ref()? else {
            return None;
        };
        (body.spatial.flight.is_none()
            && body.spatial.local_pose.is_none()
            && action.stage == "approaching"
            && action.has_ground_motion()
            && action.guard.is_none()
            && action.strike_motion.is_none())
            .then_some(motion_continuity_revision.unwrap_or(0))
    });
    Some(CombatPoseAnchor {
        fit: fit as *const _ as usize,
        life: body.physical_life()?,
        clock,
        origin: body.world_position()?,
        heading: body.spatial.heading,
        at,
        body_height: body.ordinary_body_profile().height,
        guard: fit.held_guard(&state.physical, &state.installed, body),
        weapon_strike,
        ground_motion,
        local_avoidance_ready_at: body.spatial.local_avoidance_ready_at,
    })
}

/// Sample body-relative spheres at an exact sight anchor or across the
/// admitted linear root's bounded clip cells. The view owns this storage
/// until it releases the captured body. The caller verifies the sight lease.
pub(crate) fn sample_combat_pose(
    state: &SimulationState,
    body_id: &str,
    appearance: &str,
    direct: Option<CombatPoseAnchors>,
    witness: Option<&WitnessedContactMotion>,
    budget: &ByteBudget,
) -> Result<Option<CombatPoseSample>, RuntimeError> {
    let witnessed = witness.and_then(WitnessedContactMotion::combat_pose);
    let Some(anchors) = witnessed.or(direct) else {
        return Ok(None);
    };
    let anchor = anchors.current;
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
    let fit_id = state
        .installed
        .manifest
        .fit_digest(&body.ordinary_body_profile().id)
        .ok_or_else(|| failure("fitted combat definition is missing"))?;
    let clip = fit
        .clip_key(anchor.clock.clip)
        .ok_or_else(|| failure("fitted clip is missing"))?;
    let strike_attachment = if anchor.weapon_strike {
        let item = fit.strike(clip).and_then(|(_, strike)| strike.equipment.as_ref())
            .ok_or_else(|| failure("fitted striking attachment is missing"))?;
        Some(item.item_id.as_str())
    } else {
        None
    };
    let epsilon = state.installed.spatial.epsilon;
    let earlier = anchors.previous.and_then(|earlier| {
        if witnessed.is_some() {
            return anchor.align_witnessed_start(earlier, fit, epsilon);
        }
        if !anchor.follows_motion(earlier) || !fit.continuous_move_span(earlier.clock, anchor.clock) {
            return None;
        }
        witness?
            .covers_linear_span([earlier.at, anchor.at], [earlier.origin, anchor.origin], epsilon)
            .then_some(earlier)
    });
    // The pilot's 16-cell, 44-game-second human run needs up to 22 keys across
    // a 60-game-second sight interval. Longer spans can still publish an endpoint.
    const MAX_INTERIOR_KEYS: usize = 24;
    let mut keys = [0.0; MAX_INTERIOR_KEYS];
    let mut key_count = 0;
    let mut earlier = earlier.filter(|earlier| {
        let mut phase = earlier.clock.phase;
        loop {
            let after = phase.next_up();
            let cycle = after.floor();
            let next = cycle + fit.clip_next_knot(anchor.clock.clip, after - cycle).unwrap_or(1.0);
            if next >= anchor.clock.phase {
                return true;
            }
            if next <= phase || key_count == keys.len() {
                return false;
            }
            keys[key_count] = next;
            key_count += 1;
            phase = next;
        }
    });
    let active_shapes = fit
        .shapes()
        .iter()
        .filter(|shape| !shape.guard || anchor.guard)
        .count();
    let bytes = active_shapes
        .checked_mul(size_of::<CombatPoseSphere>())
        .and_then(|bytes| bytes.checked_add(size_of::<CombatPoseSample>()))
        .and_then(|bytes| bytes.checked_add(fit_id.len()))
        .and_then(|bytes| bytes.checked_add(clip.len()))
        .and_then(|bytes| bytes.checked_add(strike_attachment.map_or(0, str::len)))
        .ok_or_else(|| failure("capacity"))?;
    let mut storage = budget.reserve(bytes).map_err(failure)?;
    if earlier.is_some() {
        let extra = (key_count + 1) * active_shapes * size_of::<Point>()
            + key_count * size_of::<CombatPoseCenters>();
        if storage.resize(bytes.saturating_add(extra)).is_err() {
            earlier = None;
        }
    }
    if earlier.is_none() {
        key_count = 0;
    }
    let from = earlier.unwrap_or(anchor);
    let mut scratch = BodyFitScratch::default();
    let shapes = sample_relative_shapes(&mut scratch, fit, from, from.clock, active_shapes, budget, |frame| {
        CombatPoseSphere { center: frame.center, radius: frame.radius }
    })?;
    let mut intermediate = Vec::new();
    intermediate.try_reserve_exact(key_count).map_err(failure)?;
    for phase in &keys[..key_count] {
        let fraction = (*phase - from.clock.phase) / (anchor.clock.phase - from.clock.phase);
        let at = from.at + (anchor.at - from.at) * fraction;
        let clock = fit.authorized_clock(clip, *phase).ok_or_else(|| failure("fitted clip is missing"))?;
        let centers = sample_relative_shapes(&mut scratch, fit, anchor, clock, active_shapes, budget, |frame| frame.center)?;
        intermediate.push(CombatPoseCenters { at, centers });
    }
    let end_centers = if earlier.is_some() {
        sample_relative_shapes(&mut scratch, fit, anchor, anchor.clock, active_shapes, budget, |frame| frame.center)?
    } else {
        Vec::new()
    };
    Ok(Some(CombatPoseSample {
        fit_id: fit_id.to_owned(),
        clip: clip.to_owned(),
        from: from.knot(),
        until: anchor.knot(),
        body_height: anchor.body_height,
        guard: anchor.guard,
        strike_attachment: strike_attachment.map(str::to_owned),
        shapes,
        intermediate,
        end_centers,
        requires_witnessed_motion: witnessed.is_some(),
        _storage: storage,
    }))
}

fn sample_relative_shapes<T>(
    scratch: &mut BodyFitScratch,
    fit: &ValidatedFit,
    anchor: CombatPoseAnchor,
    clock: CombatPoseClock,
    active_shapes: usize,
    budget: &ByteBudget,
    project: impl Fn(SphereFrame) -> T,
) -> Result<Vec<T>, RuntimeError> {
    let root = JointTransform::heading(Point { x: 0.0, y: 0.0, z: 0.0 }, anchor.heading);
    let (prepared, phase) = scratch
        .sample(fit, anchor.body_height, root, Some(clock), budget)
        .map_err(failure)?;
    let mut result = Vec::new();
    result.try_reserve_exact(active_shapes).map_err(failure)?;
    for (index, shape) in fit.shapes().iter().enumerate() {
        if shape.guard && !anchor.guard {
            continue;
        }
        let frame = prepared.shape(index).ok_or_else(|| failure("fitted surface is missing"))?.frame(phase);
        result.push(project(frame));
    }
    Ok(result)
}
