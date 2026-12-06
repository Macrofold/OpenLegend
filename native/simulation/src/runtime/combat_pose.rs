//! Present fitted animation, prepare optional sight proof and validate stamped aim.

use super::{NativeWorldSession, RuntimeError, failure};
use crate::capture::PlayerPerception;
use crate::combat_pose::{BodyFitScratch, JointTransform, active_fit};
use crate::contact::material::fitted_worn_appearance;
use crate::geometry::{ConvexViewQuery, GeometryAnswers, GeometryBinding, GeometryQueries};
use crate::host::{ByteBudget, ByteReservation};
use crate::reception::{SensoryFacet, body_vision_range, horizontal_cone, vision_parameters};
use crate::simulation::SimulationState;
use crate::state::{Entity, Point};
use std::{
    f64::consts::{PI, TAU},
    mem::size_of,
};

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

// This optional trial shares the visit allowance of ordinary witnessed-motion
// hulls. Two bodies bound the work even in a crowd. Neither bound affects
// ordinary sight or Rust's fitted contact.
const STATIONARY_BODIES: usize = 2;
const BOX_FACES: usize = 6;
const FACE_VERTICES: usize = 4;
const VISITS_PER_FACE: u64 = 128;

pub struct StationaryCombatPose {
    pub contact_index: usize,
    pub fit_sha256: String,
    pub clip: String,
    pub knot: CombatPoseKnot,
    pub body_height: f64,
    pub shapes: Vec<StationaryCombatSphere>,
    pub worn_appearance: Option<String>,
}

#[derive(Clone, Copy, Debug, PartialEq, serde::Serialize)]
pub struct StationaryCombatSphere {
    /// Heading has already been applied. The client adds the observed root.
    pub center: Point,
    pub radius: f64,
}

pub(super) struct StationaryCombatRead {
    queries: Option<GeometryQueries>,
    poses: Vec<StationaryCombatPose>,
    custody: ByteReservation,
}

impl StationaryCombatRead {
    /// Sample at most two fitted idle bodies from this exact player read.
    /// Each complete box is tested off the world turn. The read owns all of
    /// the queries and sampled shape storage until publication or discard.
    pub(super) fn prepare(
        state: &SimulationState,
        perception: &PlayerPerception<'_>,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Option<Self> {
        let observer = state.physical.entities.get(perception.actor_id)?;
        let installed = &state.installed;
        if !observer.actively_participates()
            || installed
                .capabilities
                .capability_blocked(Some(observer), "perception")
                .ok()?
        {
            return None;
        }
        let feet = observer.world_position()?;
        let eye = Point {
            y: feet.y + observer.body_profile().eye_height,
            ..feet
        };
        let vision = vision_parameters(installed, observer);
        // The convex hull of points in a cone wider than a half circle can
        // cross the blind wedge. Corners suffice for a half-circle or less.
        if vision.radius <= 0.0 || (vision.field_of_view > PI && vision.field_of_view < TAU) {
            return None;
        }
        let heading = observer.spatial.heading;
        let at = state.physical.header.sim_time;
        let mut read: Option<Self> = None;
        let mut scratch = BodyFitScratch::default();
        let mut attempts = 0;

        for (index, row) in perception.bodies().enumerate() {
            if attempts == STATIONARY_BODIES {
                break;
            }
            let Some(row) = row else { continue };
            if !row.actor || row.source_id == perception.actor_id {
                continue;
            }
            let Some(body) = state.physical.entities.get(row.source_id) else {
                continue;
            };
            let Some(fit) = active_fit(&installed.manifest, body) else {
                continue;
            };
            let Some(facet) = row.body_facet() else {
                continue;
            };
            let SensoryFacet::Body { body: observed } = &facet.value else {
                continue;
            };
            // The ordered body row already comes from native_body, which
            // admits only the receiving life's current direct sight grant.
            let Some((origin, support)) = body.world_support() else {
                continue;
            };
            let actor_idle = body
                .actor
                .as_ref()
                .is_some_and(|actor| actor.alive && !actor.incapacitated && actor.action.is_none());
            if !actor_idle
                || !body.actively_participates()
                || body.physical_life() != row.physical_life
                || observed.position != origin
                || observed.support_surface_id.as_deref() != Some(support)
                || body.spatial.heading != observed.heading
                || body.appearance.as_ref() != Some(&observed.appearance)
                || body.spatial.flight.is_some()
                || body.spatial.local_pose.is_some()
                // The projection prefers witnessed motion, even a held endpoint.
                || row.has_witnessed_motion()
                || row
                    .facets()
                    .any(|facet| matches!(facet.value, SensoryFacet::ObservedMotion { .. }))
                || !body_vision_range(feet, origin, vision.radius)
            {
                continue;
            }
            let Some(clock) = fit.clock_for(body, at) else {
                continue;
            };
            let Some(clip) = fit.clip_key(clock.clip) else {
                continue;
            };
            let profile = body.ordinary_body_profile();
            let Some(digest) = installed.manifest.fit_digest(&profile.id) else {
                continue;
            };
            let shape_count = fit
                .shapes()
                .iter()
                .enumerate()
                .filter(|(index, shape)| !shape.guard && !fit.is_worn_surface(*index))
                .count();
            if shape_count == 0 {
                continue;
            }
            let worn_appearance = installed
                .manifest
                .has_fitted_worn_items()
                .then(|| fitted_worn_appearance(state, body))
                .flatten();

            attempts += 1;
            if read.is_none() {
                read = Self::funded(binding, budget);
            }
            let Some(read) = read.as_mut() else {
                break;
            };
            let before = read.custody.bytes();
            let Some(bytes) = shape_count
                .checked_mul(size_of::<StationaryCombatSphere>())
                .and_then(|bytes| bytes.checked_add(clip.len()))
                .and_then(|bytes| bytes.checked_add(digest.len()))
                .and_then(|bytes| bytes.checked_add(worn_appearance.map_or(0, str::len)))
                .and_then(|bytes| bytes.checked_add(before))
            else {
                break;
            };
            if read.custody.resize(bytes).is_err() {
                break;
            }

            let root =
                JointTransform::heading(JointTransform::IDENTITY.translation, observed.heading);
            let Some((shapes, corners)) = sample_body(
                &mut scratch,
                fit,
                profile.height,
                root,
                clock,
                origin,
                shape_count,
                budget,
            )
            .filter(|(_, corners)| {
                corners.iter().all(|&corner| {
                    body_vision_range(feet, corner, vision.radius)
                        && body_vision_range(eye, corner, vision.radius)
                        && horizontal_cone(feet, heading, vision.field_of_view, corner)
                })
            }) else {
                let _ = read.custody.resize(before);
                continue;
            };

            let queries = read.queries.as_mut()?;
            // Every eye-to-box ray reaches a boundary face, so certifying
            // the six hulls covers the entire box and all its fitted spheres.
            for face in [
                [0, 1, 3, 2],
                [4, 5, 7, 6],
                [0, 1, 5, 4],
                [2, 3, 7, 6],
                [0, 2, 6, 4],
                [1, 3, 7, 5],
            ] {
                let mut target = Vec::new();
                target.try_reserve_exact(FACE_VERTICES).ok()?;
                target.extend(face.map(|index| corners[index]));
                queries.convex_views.push(ConvexViewQuery {
                    from: eye,
                    from_end: None,
                    target,
                    allowance: VISITS_PER_FACE,
                });
            }
            read.poses.push(StationaryCombatPose {
                contact_index: index,
                fit_sha256: digest.to_owned(),
                clip: clip.to_owned(),
                knot: CombatPoseKnot {
                    at,
                    origin,
                    phase: clock.phase,
                    heading: observed.heading,
                },
                body_height: profile.height,
                shapes,
                worn_appearance: worn_appearance.map(str::to_owned),
            });
        }
        read.filter(|read| !read.poses.is_empty())
    }

    fn funded(binding: GeometryBinding, budget: &ByteBudget) -> Option<Self> {
        let custody = budget
            .reserve(
                STATIONARY_BODIES * size_of::<StationaryCombatPose>()
                    + STATIONARY_BODIES
                        * BOX_FACES
                        * (size_of::<ConvexViewQuery>() + FACE_VERTICES * size_of::<Point>()),
            )
            .ok()?;
        let mut queries = GeometryQueries::new(binding);
        let mut poses = Vec::new();
        poses.try_reserve_exact(STATIONARY_BODIES).ok()?;
        queries
            .convex_views
            .try_reserve_exact(STATIONARY_BODIES * BOX_FACES)
            .ok()?;
        Some(Self {
            queries: Some(queries),
            poses,
            custody,
        })
    }

    pub(super) fn queries(&self) -> Option<&GeometryQueries> {
        self.queries.as_ref()
    }

    pub(super) fn finish(&mut self, answers: GeometryAnswers) -> Result<(), RuntimeError> {
        let queries = self
            .queries
            .take()
            .ok_or_else(|| failure("fitted sight has already finished"))?;
        queries.validate_answers(&answers).map_err(failure)?;
        let mut faces = queries.convex_views.iter().zip(&answers.convex_views);
        self.poses.retain(|_| {
            let mut clear = true;
            for (query, result) in faces.by_ref().take(BOX_FACES) {
                clear &= result.complete
                    && result.clear
                    && result.blocking_vertices.is_none()
                    && result.visited <= query.allowance;
            }
            clear
        });
        Ok(())
    }

    pub(super) fn admitted(&self) -> &[StationaryCombatPose] {
        if self.queries.is_none() {
            &self.poses
        } else {
            &[]
        }
    }
}

fn sample_body(
    scratch: &mut BodyFitScratch,
    fit: &crate::combat_pose::ValidatedFit,
    height: f64,
    root: JointTransform,
    clock: crate::combat_pose::CombatPoseClock,
    origin: Point,
    count: usize,
    budget: &ByteBudget,
) -> Option<(Vec<StationaryCombatSphere>, [Point; 8])> {
    let (prepared, at) = scratch
        .sample(fit, height, root, Some(clock), budget)
        .ok()?;
    let mut shapes = Vec::new();
    shapes.try_reserve_exact(count).ok()?;
    let mut min = [f64::INFINITY; 3];
    let mut max = [f64::NEG_INFINITY; 3];
    for (index, shape) in fit.shapes().iter().enumerate() {
        if shape.guard {
            continue;
        }
        let frame = prepared.shape(index)?.frame(at);
        let center = frame.center;
        let radius = frame.radius;
        for (axis, value) in [
            center.x + origin.x,
            center.y + origin.y,
            center.z + origin.z,
        ]
        .into_iter()
        .enumerate()
        {
            min[axis] = min[axis].min((value.next_down() - radius).next_down());
            max[axis] = max[axis].max((value.next_up() + radius).next_up());
        }
        // Keep authored wear in the visibility box even when unequipped.
        // Equipping an unseen item must not change access to the body pose.
        if !fit.is_worn_surface(index) {
            shapes.push(StationaryCombatSphere { center, radius });
        }
    }
    let corners = std::array::from_fn(|index| Point {
        x: if index & 1 == 0 { min[0] } else { max[0] },
        y: if index & 2 == 0 { min[1] } else { max[1] },
        z: if index & 4 == 0 { min[2] } else { max[2] },
    });
    Some((shapes, corners))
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
            if (shape.guard && !intent.guard) || fit.is_worn_surface(index) {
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
