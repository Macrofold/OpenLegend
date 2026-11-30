//! Present the player's own fitted animation and validate stamped aim.

use super::{NativeWorldSession, RuntimeError, failure};
use crate::combat_pose::{BodyFitScratch, JointTransform, active_fit};
use crate::simulation::SimulationState;
use crate::state::{Entity, Point};

#[derive(Clone, Copy, serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct CombatPoseKnot {
    pub at: f64,
    pub phase: f64,
    pub origin: Point,
    pub heading: f64,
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
