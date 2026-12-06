//! Shared pose and continuous contact calculations for authored physical
//! combat. Callers own the clock, candidate selection, work and effect budgets.

use crate::contact::StrikeFit;
use crate::execution::ExecutionError;
use crate::host::retained_size::heap_record;
use crate::host::{ByteBudget, ByteReservation};
use crate::install::AuthoredManifest;
use crate::simulation::InstalledWorld;
use crate::simulation::{PhysicalState, SimulationState};
use crate::spatial::interpolate;
use crate::state::{Entity, Point};
use crate::work::{WorkMeters, WorkUnit};
use serde::{Deserialize, Serialize};
use std::mem::size_of;
use std::ops::RangeInclusive;

mod sweep;
pub(crate) use sweep::BodySweep;

const ZERO: Point = Point {
    x: 0.0,
    y: 0.0,
    z: 0.0,
};
const UP: Point = Point {
    x: 0.0,
    y: 1.0,
    z: 0.0,
};
const IDENTITY: [f64; 4] = [0.0, 0.0, 0.0, 1.0];
const NEAR_ROTATION: f64 = 0.9995;

/// Keep the admitted coarse duck envelope when this experiment has no fitted
/// duck clip. An admitted fit supplies its own armed guard and motion.
pub(crate) fn active_fit<'a>(
    manifest: &'a AuthoredManifest,
    body: &Entity,
) -> Option<&'a ValidatedFit> {
    let fit = manifest.fit_for_body(body)?;
    if body.spatial.local_pose.is_some() && fit.fit.motion.duck.is_none() {
        return None;
    }
    Some(fit)
}

fn add(a: Point, b: Point) -> Point {
    Point {
        x: a.x + b.x,
        y: a.y + b.y,
        z: a.z + b.z,
    }
}

fn subtract(a: Point, b: Point) -> Point {
    Point {
        x: a.x - b.x,
        y: a.y - b.y,
        z: a.z - b.z,
    }
}

fn scale(p: Point, factor: f64) -> Point {
    Point {
        x: p.x * factor,
        y: p.y * factor,
        z: p.z * factor,
    }
}

fn dot(a: Point, b: Point) -> f64 {
    a.x * b.x + a.y * b.y + a.z * b.z
}

fn cross(a: Point, b: Point) -> Point {
    Point {
        x: a.y * b.z - a.z * b.y,
        y: a.z * b.x - a.x * b.z,
        z: a.x * b.y - a.y * b.x,
    }
}

fn magnitude(p: Point) -> f64 {
    dot(p, p).sqrt()
}

fn finite(p: Point) -> bool {
    p.x.is_finite() && p.y.is_finite() && p.z.is_finite()
}

fn max_component(p: Point) -> f64 {
    p.x.abs().max(p.y.abs()).max(p.z.abs())
}

fn vector_part(rotation: [f64; 4]) -> Point {
    Point {
        x: rotation[0],
        y: rotation[1],
        z: rotation[2],
    }
}

fn quaternion_dot(a: [f64; 4], b: [f64; 4]) -> f64 {
    a.iter().zip(b).map(|(x, y)| x * y).sum()
}

fn normalize_rotation(rotation: [f64; 4]) -> [f64; 4] {
    let norm = quaternion_dot(rotation, rotation).sqrt();
    rotation.map(|component| component / norm)
}

fn compose_rotation(a: [f64; 4], b: [f64; 4]) -> [f64; 4] {
    let a_xyz = vector_part(a);
    let b_xyz = vector_part(b);
    let xyz = add(
        add(scale(b_xyz, a[3]), scale(a_xyz, b[3])),
        cross(a_xyz, b_xyz),
    );
    normalize_rotation([xyz.x, xyz.y, xyz.z, a[3] * b[3] - dot(a_xyz, b_xyz)])
}

fn rotate(rotation: [f64; 4], direction: Point) -> Point {
    let xyz = vector_part(rotation);
    let t = scale(cross(xyz, direction), 2.0);
    add(add(direction, scale(t, rotation[3])), cross(xyz, t))
}

fn blend_rotation(a: [f64; 4], mut b: [f64; 4], weight: f64) -> [f64; 4] {
    let mut cosine = quaternion_dot(a, b);
    if cosine < 0.0 {
        b = b.map(|component| -component);
        cosine = -cosine;
    }
    if cosine >= NEAR_ROTATION {
        return normalize_rotation(std::array::from_fn(|i| a[i] + weight * (b[i] - a[i])));
    }
    let angle = cosine.acos();
    let from = ((1.0 - weight) * angle).sin() / angle.sin();
    let to = (weight * angle).sin() / angle.sin();
    normalize_rotation(std::array::from_fn(|i| a[i] * from + b[i] * to))
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct JointTransform {
    pub translation: Point,
    /// Unit quaternion in x, y, z, w order.
    pub rotation: [f64; 4],
}

impl JointTransform {
    pub const IDENTITY: Self = Self {
        translation: ZERO,
        rotation: IDENTITY,
    };

    pub fn heading(translation: Point, radians: f64) -> Self {
        let (sin, cos) = (radians / 2.0).sin_cos();
        Self {
            translation,
            rotation: [0.0, sin, 0.0, cos],
        }
    }

    fn valid(self) -> bool {
        finite(self.translation)
            && (quaternion_dot(self.rotation, self.rotation) - 1.0).abs() <= 1e-8
    }

    fn blend(self, target: Self, weight: f64) -> Self {
        if weight == 0.0 || self == target {
            return self;
        }
        if weight == 1.0 {
            return target;
        }
        Self {
            translation: interpolate(self.translation, target.translation, weight),
            rotation: blend_rotation(self.rotation, target.rotation, weight),
        }
    }

    fn join(self, local: Self, body_scale: f64) -> Self {
        Self {
            translation: add(
                self.translation,
                rotate(self.rotation, scale(local.translation, body_scale)),
            ),
            rotation: compose_rotation(self.rotation, local.rotation),
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct FitJoint {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub parent: Option<usize>,
    pub rest: JointTransform,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct FitSphere {
    pub key: String,
    pub region: String,
    pub joint: usize,
    pub offset: Point,
    pub radius: f64,
    /// Smaller values are farther outside for coincident layers.
    pub layer: u32,
    /// A separately fitted guard is present only with an admitted held guard.
    #[serde(default)]
    pub guard: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct FitKey {
    pub phase: f64,
    pub transform: JointTransform,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct FitTrack {
    pub joint: usize,
    pub keys: Vec<FitKey>,
}

fn sample(keys: &[FitKey], phase: f64) -> JointTransform {
    let upper = keys.partition_point(|key| key.phase <= phase);
    match (upper.checked_sub(1), keys.get(upper)) {
        (None, Some(first)) => first.transform,
        (Some(lower), None) => keys[lower].transform,
        (Some(lower), Some(upper)) => {
            let first = keys[lower];
            let weight = (phase - first.phase) / (upper.phase - first.phase);
            first.transform.blend(upper.transform, weight)
        }
        (None, None) => unreachable!("fit validation requires at least one track key"),
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct FitClip {
    pub key: String,
    pub looping: bool,
    pub tracks: Vec<FitTrack>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub strike: Option<StrikeFit>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct FitMotionClip {
    clip: String,
    duration: f64,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct FitMotion {
    idle: Option<FitMotionClip>,
    moving: Option<FitMotionClip>,
    guard: Option<FitMotionClip>,
    duck: Option<FitMotionClip>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CombatFit {
    pub reference_height: f64,
    pub joints: Vec<FitJoint>,
    pub spheres: Vec<FitSphere>,
    pub clips: Vec<FitClip>,
    #[serde(default)]
    motion: FitMotion,
}

heap_record!(FitJoint {});
heap_record!(FitSphere { key, region });
heap_record!(FitKey {});
heap_record!(FitTrack { keys });
heap_record!(FitMotionClip { clip });
heap_record!(FitMotion {
    idle,
    moving,
    guard,
    duck
});
heap_record!(FitClip {
    key,
    tracks,
    strike
});
heap_record!(CombatFit {
    joints,
    spheres,
    clips,
    motion
});
crate::install::definition_layout!(
    CombatFit;
    arrays [FitJoint, FitSphere, FitClip, FitTrack, FitKey];
    maps []
);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum FitError {
    Capacity,
    NoSurfaces,
    ReferenceHeight,
    Joint(usize),
    Surface(usize),
    Clip(usize),
    Motion,
    Reach,
}

#[derive(Debug, PartialEq)]
pub struct ValidatedFit {
    fit: CombatFit,
    reach: f64,
    motion_clips: [Option<usize>; 4],
    has_guard: bool,
    worn_surface: Option<usize>,
}

heap_record!(ValidatedFit { fit });

/// Runtime-layer inputs are prepared once by the pose/clock owner. Phase is
/// expressed in normalized clip cycles, and may exceed one for looping clips.
#[derive(Clone, Copy, Debug)]
pub struct PoseLayer<'a> {
    pub clip: usize,
    pub phase: f64,
    pub weight: f64,
    pub mask: Option<&'a [f64]>,
}

/// An interrupted transition is another transition whose source is one
/// captured local pose. Earlier blends do not accumulate in the saved state.
pub struct PoseTransition<'a> {
    pub source: &'a [JointTransform],
    /// Weight obtained from the installed transition curve and native clock.
    pub weight: f64,
}

/// Phase in normalized cycles on the shared game clock. An admitted action
/// may hold its last nonlooping keyframe.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct CombatPoseClock {
    pub clip: usize,
    pub phase: f64,
    rate: f64,
}

impl CombatPoseClock {
    pub(crate) fn rate(self) -> f64 {
        self.rate
    }

    pub(crate) fn layer(self, seconds: f64) -> PoseLayer<'static> {
        PoseLayer {
            clip: self.clip,
            phase: self.phase + seconds * self.rate,
            weight: 1.0,
            mask: None,
        }
    }
}

/// One sampled end of the admitted motion segment. The caller supplies both
/// original endpoints when asking about a shorter prefix.
#[derive(Clone, Copy)]
pub(crate) struct PoseEndpoint<'a> {
    pub root: JointTransform,
    pub layers: &'a [PoseLayer<'a>],
    pub transition: Option<&'a PoseTransition<'a>>,
}

/// Reused by one contact query. No fitted joints are allocated through the
/// broad phase or for explicitly coarse bodies.
#[derive(Default)]
pub(crate) struct BodyFitScratch {
    joints: Vec<JointTransform>,
    storage: Option<ByteReservation>,
}

pub(crate) struct PreparedBodyFit<'a> {
    fit: &'a ValidatedFit,
    body_scale: f64,
    from: &'a [JointTransform],
    to: &'a [JointTransform],
    equipment: FittedEquipment,
}

#[derive(Clone, Copy, Default)]
pub(crate) struct FittedEquipment {
    pub guard: bool,
    pub worn: bool,
}

impl BodyFitScratch {
    /// Reserve scratch before allocating. A same-size or smaller fit reuses
    /// it until the owning collision query releases the scratch.
    pub(crate) fn prepare<'a>(
        &'a mut self,
        fit: &'a ValidatedFit,
        body_height: f64,
        from: PoseEndpoint<'_>,
        to: PoseEndpoint<'_>,
        budget: &ByteBudget,
    ) -> Result<PreparedBodyFit<'a>, ExecutionError> {
        let count = fit
            .joint_count()
            .checked_mul(2)
            .ok_or(ExecutionError::Capacity)?;
        if self.joints.capacity() < count {
            let bytes = count
                .checked_mul(size_of::<JointTransform>())
                .ok_or(ExecutionError::Capacity)?;
            if let Some(storage) = &mut self.storage {
                storage.resize(bytes)?;
            } else {
                self.storage = Some(budget.reserve(bytes)?);
            }
            self.joints
                .try_reserve_exact(count - self.joints.len())
                .map_err(|_| ExecutionError::Capacity)?;
        }
        self.joints.resize(count, JointTransform::IDENTITY);
        let (before, after) = self.joints.split_at_mut(fit.joint_count());
        let scale = body_height / fit.reference_height();
        if !fit.evaluate(from.root, scale, from.layers, from.transition, before)
            || !fit.evaluate(to.root, scale, to.layers, to.transition, after)
        {
            return Err(ExecutionError::Invariant);
        }
        Ok(PreparedBodyFit {
            fit,
            body_scale: scale,
            from: before,
            to: after,
            equipment: FittedEquipment::default(),
        })
    }
}

impl<'a> PreparedBodyFit<'a> {
    pub(crate) fn shapes(&self) -> &'a [FitSphere] {
        self.fit.shapes()
    }

    pub(crate) fn with_equipment(mut self, equipment: FittedEquipment) -> Self {
        self.equipment = equipment;
        self
    }

    pub(crate) fn is_worn_surface(&self, index: usize) -> bool {
        self.fit.is_worn_surface(index)
    }

    /// Return one admitted surface's modeled endpoints. Every attack family
    /// uses the same frames for sweeps, instant picks and surface-local marks.
    pub(crate) fn shape(&self, index: usize) -> Option<SphereMotion> {
        Some(SphereMotion {
            from: self.fit.fitted_sphere(index, self.from, self.body_scale)?,
            to: self.fit.fitted_sphere(index, self.to, self.body_scale)?,
            scale: self.body_scale,
        })
    }

    /// A held cutting or striking surface exists only in the authorized
    /// stroke. It never appears in the body hit or picking shape list.
    pub(crate) fn striking_shape(&self, strike: &StrikeFit) -> Option<SphereMotion> {
        if let Some(gear) = &strike.equipment {
            let frame = |pose: &[JointTransform]| {
                Some(sphere_at_joint(*pose.get(gear.joint)?, gear.offset, gear.radius, self.body_scale))
            };
            Some(SphereMotion { from: frame(self.from)?, to: frame(self.to)?, scale: self.body_scale })
        } else {
            let key = strike.surface.as_deref()?;
            self.shape(self.fit.shapes().iter().position(|shape| shape.key == key)?)
        }
    }
}

pub(crate) struct SphereMotion {
    pub from: SphereFrame,
    pub to: SphereFrame,
    pub scale: f64,
}

#[derive(Clone, Copy)]
pub(crate) struct FittedContact {
    pub surface: usize,
    pub geometry: SphereContact,
    pub frame: SphereFrame,
    pub local_point: Point,
}

impl PreparedBodyFit<'_> {
    /// Evaluate only the admitted shapes of this already posed body. This
    /// retains one winner and never allocates or sorts per attack.
    pub(crate) fn first_contact(
        &self,
        flight: [Point; 2],
        radius: f64,
        interval: RangeInclusive<f64>,
        meters: &mut WorkMeters,
    ) -> Result<Option<FittedContact>, ExecutionError> {
        self.contact(flight, radius, interval, None, false, meters)
    }

    pub(crate) fn first_striking_contact(
        &self,
        flight: [Point; 2],
        radius: f64,
        interval: RangeInclusive<f64>,
        meters: &mut WorkMeters,
    ) -> Result<Option<FittedContact>, ExecutionError> {
        self.contact(flight, radius, interval, None, true, meters)
    }

    /// Freeze the body at the modeled point within its pose cell.
    pub(crate) fn first_contact_at(
        &self,
        frame: f64,
        flight: [Point; 2],
        interval: RangeInclusive<f64>,
        meters: &mut WorkMeters,
    ) -> Result<Option<FittedContact>, ExecutionError> {
        self.contact(flight, 0.0, interval, Some(frame), false, meters)
    }

    fn contact(
        &self,
        flight: [Point; 2],
        radius: f64,
        interval: RangeInclusive<f64>,
        at: Option<f64>,
        require_inward: bool,
        meters: &mut WorkMeters,
    ) -> Result<Option<FittedContact>, ExecutionError> {
        meters.charge(&[(WorkUnit::Tests, self.shapes().len() as u64)])?;
        let mut first: Option<FittedContact> = None;
        for (surface, shape) in self.shapes().iter().enumerate() {
            if (shape.guard && !self.equipment.guard)
                || (self.is_worn_surface(surface) && !self.equipment.worn)
            {
                continue;
            }
            let motion = self.shape(surface).ok_or(ExecutionError::Invariant)?;
            let centers = if let Some(at) = at {
                [interpolate(motion.from.center, motion.to.center, at); 2]
            } else {
                [motion.from.center, motion.to.center]
            };
            let Some(geometry) = sweep_sphere(
                flight[0],
                flight[1],
                radius,
                centers[0],
                centers[1],
                motion.from.radius,
                interval.clone(),
            ) else {
                continue;
            };
            if require_inward && !geometry.inward {
                continue;
            }
            if first.is_none_or(|prior| {
                geometry.enter < prior.geometry.enter
                    || geometry.enter == prior.geometry.enter
                        // A fitted wearable is outside tissue even when an
                        // older anatomy export assigns both the same layer.
                        && (shape.layer, !self.is_worn_surface(surface), shape.key.as_str())
                            < (
                                self.shapes()[prior.surface].layer,
                                !self.is_worn_surface(prior.surface),
                                self.shapes()[prior.surface].key.as_str(),
                            )
            }) {
                let frame = motion.frame(at.unwrap_or(geometry.enter));
                let local_point = frame.local_point(geometry.point, motion.scale);
                first = Some(FittedContact {
                    surface,
                    geometry,
                    frame,
                    local_point,
                });
            }
        }
        Ok(first)
    }
}

impl SphereMotion {
    pub(crate) fn frame(&self, at: f64) -> SphereFrame {
        SphereFrame {
            center: interpolate(self.from.center, self.to.center, at),
            rotation: blend_rotation(self.from.rotation, self.to.rotation, at),
            radius: self.from.radius,
        }
    }
}

impl ValidatedFit {
    /// Installation uses one temporary array of per-joint lengths, one for
    /// track visitation, and one reused list of borrowed keys.
    pub fn validation_bytes(fit: &CombatFit) -> Option<usize> {
        let joint_bytes = fit
            .joints
            .len()
            .checked_mul(size_of::<f64>() + size_of::<usize>())?;
        let key_bytes = fit
            .spheres
            .len()
            .max(fit.clips.len())
            .checked_mul(size_of::<(&str, usize)>())?;
        joint_bytes.checked_add(key_bytes)
    }

    /// Validate the immutable export at installation and compute a
    /// conservative radius that covers all admitted rotations and blends.
    pub fn new(fit: CombatFit) -> Result<Self, FitError> {
        Self::with_worn_surface(fit, None)
    }

    pub(crate) fn with_worn_surface(mut fit: CombatFit, worn_surface: Option<usize>) -> Result<Self, FitError> {
        if !fit.spheres.iter().enumerate().any(|(index, shape)| !shape.guard && Some(index) != worn_surface) {
            return Err(FitError::NoSurfaces);
        }
        if !fit.reference_height.is_finite() || fit.reference_height <= 0.0 {
            return Err(FitError::ReferenceHeight);
        }
        let mut chain_reach = Vec::new();
        chain_reach
            .try_reserve_exact(fit.joints.len())
            .map_err(|_| FitError::Capacity)?;
        for (index, joint) in fit.joints.iter_mut().enumerate() {
            if joint.parent.is_some_and(|parent| parent >= index) || !joint.rest.valid() {
                return Err(FitError::Joint(index));
            }
            joint.rest.rotation = canonical_rotation(joint.rest.rotation);
            chain_reach.push(magnitude(joint.rest.translation));
        }
        let mut keys = Vec::new();
        keys.try_reserve_exact(fit.spheres.len().max(fit.clips.len()))
            .map_err(|_| FitError::Capacity)?;
        for (index, sphere) in fit.spheres.iter().enumerate() {
            if !crate::values::is_safe_record_id(&sphere.key)
                || !crate::values::is_safe_record_id(&sphere.region)
                || sphere.joint >= fit.joints.len()
                || !finite(sphere.offset)
                || !sphere.radius.is_finite()
                || sphere.radius <= 0.0
            {
                return Err(FitError::Surface(index));
            }
            keys.push((sphere.key.as_str(), index));
        }
        keys.sort_unstable();
        if let Some(pair) = keys.windows(2).find(|pair| pair[0].0 == pair[1].0) {
            return Err(FitError::Surface(pair[1].1));
        }
        keys.clear();
        let mut seen = Vec::new();
        seen.try_reserve_exact(fit.joints.len())
            .map_err(|_| FitError::Capacity)?;
        seen.resize(fit.joints.len(), usize::MAX);
        for (index, clip) in fit.clips.iter_mut().enumerate() {
            if clip.key.is_empty() {
                return Err(FitError::Clip(index));
            }
            if clip.strike.as_ref().is_some_and(|strike| {
                clip.looping
                    || !strike.valid()
                    || strike.surface.as_ref().is_some_and(|key| {
                        !fit.spheres.iter().enumerate().any(|(index, shape)| {
                            &shape.key == key && !shape.guard && Some(index) != worn_surface
                        })
                    })
                    || strike.equipment.as_ref().is_some_and(|gear| {
                        gear.item_id != clip.key || gear.joint >= fit.joints.len()
                    })
            }) {
                return Err(FitError::Clip(index));
            }
            keys.push((clip.key.as_str(), index));
            for track in &mut clip.tracks {
                let mut previous = -1.0;
                let visited = seen.get_mut(track.joint).ok_or(FitError::Clip(index))?;
                if *visited == index || track.keys.is_empty() {
                    return Err(FitError::Clip(index));
                }
                *visited = index;
                for key in &mut track.keys {
                    if !(0.0..=1.0).contains(&key.phase)
                        || key.phase <= previous
                        || !key.transform.valid()
                    {
                        return Err(FitError::Clip(index));
                    }
                    key.transform.rotation = canonical_rotation(key.transform.rotation);
                    chain_reach[track.joint] =
                        chain_reach[track.joint].max(magnitude(key.transform.translation));
                    previous = key.phase;
                }
                if clip.looping && track.keys.len() > 1 {
                    let first = &track.keys[0];
                    let last = &track.keys[track.keys.len() - 1];
                    if first.phase != 0.0 || last.phase != 1.0 || first.transform != last.transform
                    {
                        return Err(FitError::Clip(index));
                    }
                }
            }
        }
        keys.sort_unstable();
        if let Some(pair) = keys.windows(2).find(|pair| pair[0].0 == pair[1].0) {
            return Err(FitError::Clip(pair[1].1));
        }
        for (index, joint) in fit.joints.iter().enumerate() {
            if let Some(parent) = joint.parent {
                chain_reach[index] += chain_reach[parent];
            }
        }
        let reach = fit
            .spheres
            .iter()
            .map(|shape| chain_reach[shape.joint] + magnitude(shape.offset) + shape.radius)
            .fold(0.0_f64, f64::max);
        let invalid_strike_reach = fit.clips.iter().filter_map(|clip| {
            clip.strike.as_ref()?.equipment.as_ref()
        }).any(|gear| {
            !(chain_reach[gear.joint] + magnitude(gear.offset) + gear.radius).is_finite()
        });
        if !reach.is_finite() || invalid_strike_reach {
            return Err(FitError::Reach);
        }
        let mut motion_clips = [None; 4];
        for (index, binding) in [
            &fit.motion.idle,
            &fit.motion.moving,
            &fit.motion.guard,
            &fit.motion.duck,
        ]
        .into_iter()
        .enumerate()
        {
            if let Some(binding) = binding {
                let clip = fit
                    .clips
                    .iter()
                    .position(|clip| clip.key == binding.clip)
                    .ok_or(FitError::Motion)?;
                if !binding.duration.is_finite()
                    || binding.duration <= 0.0
                    || !binding.duration.recip().is_finite()
                    || fit.clips[clip].looping != (index < 2)
                {
                    return Err(FitError::Motion);
                }
                motion_clips[index] = Some(clip);
            }
        }
        if motion_clips[0].is_none() && motion_clips[1..].iter().any(Option::is_some) {
            return Err(FitError::Motion);
        }
        let has_guard = fit.spheres.iter().any(|shape| shape.guard);
        if has_guard && motion_clips[2].is_none() {
            return Err(FitError::Motion);
        }
        Ok(Self {
            fit,
            reach,
            motion_clips,
            has_guard,
            worn_surface,
        })
    }

    pub fn joint_count(&self) -> usize {
        self.fit.joints.len()
    }

    pub fn shapes(&self) -> &[FitSphere] {
        &self.fit.spheres
    }

    pub fn clip_index(&self, key: &str) -> Option<usize> {
        self.fit.clips.iter().position(|clip| clip.key == key)
    }

    pub(crate) fn strike(&self, key: &str) -> Option<(usize, &StrikeFit)> {
        let index = self.clip_index(key)?;
        Some((index, self.fit.clips[index].strike.as_ref()?))
    }

    pub(crate) fn equipped_strikes(&self) -> impl Iterator<Item = (&str, Option<f64>)> {
        self.fit.clips.iter().filter_map(|clip| {
            let strike = clip.strike.as_ref()?;
            Some((strike.equipment.as_ref()?.item_id.as_str(), strike.approach_range))
        })
    }

    pub(crate) fn clip_next_knot(&self, clip: usize, phase: f64) -> Option<f64> {
        self.fit
            .clips
            .get(clip)?
            .tracks
            .iter()
            .filter_map(|track| {
                track
                    .keys
                    .get(track.keys.partition_point(|key| key.phase <= phase))
                    .map(|key| key.phase)
            })
            .min_by(f64::total_cmp)
    }

    pub(crate) fn clip_previous_knot(&self, clip: usize, phase: f64) -> Option<f64> {
        self.fit
            .clips
            .get(clip)?
            .tracks
            .iter()
            .filter_map(|track| {
                let upper = track.keys.partition_point(|key| key.phase <= phase);
                track.keys.get(upper.checked_sub(1)?).map(|key| key.phase)
            })
            .max_by(f64::total_cmp)
    }

    pub(crate) fn authorized_clock(&self, key: &str, phase: f64) -> Option<CombatPoseClock> {
        let clip = self.clip_index(key)?;
        phase.is_finite().then_some(CombatPoseClock {
            clip,
            phase,
            rate: 1.0,
        })
    }

    pub(crate) fn clip_key(&self, clip: usize) -> Option<&str> {
        self.fit.clips.get(clip).map(|clip| clip.key.as_str())
    }

    /// Resolve installed clips from retained action deadlines and world time.
    /// This first fit samples walking in clock cycles. Stride synchronization
    /// still needs qualification against motion on the displayed route.
    pub(crate) fn has_strikes(&self) -> bool {
        self.fit.clips.iter().any(|clip| clip.strike.is_some())
    }

    pub(crate) fn clock_for(&self, body: &Entity, at: f64) -> Option<CombatPoseClock> {
        let moving = body.spatial.flight.is_some()
            || body
                .actor
                .as_ref()
                .and_then(|actor| actor.action.as_ref())
                .is_some_and(|action| action.stage == "approaching" && action.has_ground_motion());
        self.clock_for_motion(body, at, moving)
    }

    /// Use a selected travel leg when the motion owner has one. An action
    /// can request travel while blocked, and steering can move without one.
    /// Local posture, strike and guard take precedence over locomotion.
    pub(crate) fn clock_for_motion(
        &self,
        body: &Entity,
        at: f64,
        moving: bool,
    ) -> Option<CombatPoseClock> {
        if let (Some(local), Some(binding), Some(clip)) = (
            body.spatial.local_pose.as_ref(),
            self.fit.motion.duck.as_ref(),
            self.motion_clips[3],
        ) {
            return Some(CombatPoseClock {
                clip,
                phase: ((at - local.started_at) / binding.duration).clamp(0.0, 1.0),
                rate: 1.0 / binding.duration,
            });
        }
        let actor = body.actor.as_ref()?;
        let action = actor.action.as_ref();
        if let Some(action) =
            action.filter(|action| action.strike_phase == Some(crate::contact::StrikePhase::Active))
            && let Some((clip, strike)) = action
                .definition_id
                .as_deref()
                .and_then(|key| self.strike(key))
        {
            let elapsed = (strike.seconds - action.remaining_seconds).clamp(0.0, strike.seconds);
            return Some(CombatPoseClock {
                clip,
                phase: strike.begin_phase
                    + (strike.end_phase - strike.begin_phase) * elapsed / strike.seconds,
                rate: (strike.end_phase - strike.begin_phase) / strike.seconds,
            });
        }
        if let (Some(guard), Some(binding), Some(clip)) = (
            action.and_then(|action| action.guard.as_ref()),
            self.fit.motion.guard.as_ref(),
            self.motion_clips[2],
        ) {
            return Some(CombatPoseClock {
                clip,
                phase: (1.0 + (at - guard.ready_at) / binding.duration).clamp(0.0, 1.0),
                rate: 1.0 / binding.duration,
            });
        }
        if moving
            && actor.alive
            && !actor.incapacitated
            && let (Some(binding), Some(clip)) = (&self.fit.motion.moving, self.motion_clips[1])
        {
            return Some(CombatPoseClock {
                clip,
                phase: at / binding.duration,
                rate: 1.0 / binding.duration,
            });
        }
        let (binding, clip) = (self.fit.motion.idle.as_ref()?, self.motion_clips[0]?);
        Some(CombatPoseClock {
            clip,
            phase: at / binding.duration,
            rate: 1.0 / binding.duration,
        })
    }

    pub fn reach(&self) -> f64 {
        self.reach
    }

    pub fn reference_height(&self) -> f64 {
        self.fit.reference_height
    }

    pub(crate) fn duck_seconds(&self) -> Option<f64> {
        self.fit.motion.duck.as_ref().map(|motion| motion.duration)
    }

    /// Cheap root-envelope sweep used before sampling this fit's joints.
    /// Margin keeps broad rejection conservative and has no effect on hits.
    pub(crate) fn may_contact(
        &self,
        body_height: f64,
        body: [Point; 2],
        flight: [Point; 2],
        interval: RangeInclusive<f64>,
        margin: f64,
    ) -> bool {
        sweep_sphere(
            flight[0],
            flight[1],
            0.0,
            body[0],
            body[1],
            self.reach * (body_height / self.reference_height()) + margin,
            interval,
        )
        .is_some()
    }

    pub(crate) fn is_worn_surface(&self, index: usize) -> bool {
        self.worn_surface == Some(index)
    }

    /// Read current gear once for a body's prepared sweep. The wearable flag
    /// keeps the direct equipment lookup off fits with no protective surface.
    pub(crate) fn fitted_equipment(
        &self,
        state: &SimulationState,
        body: &Entity,
    ) -> FittedEquipment {
        FittedEquipment {
            guard: self.held_guard(&state.physical, &state.installed, body),
            worn: self.worn_surface.is_some() && crate::contact::material::active_wear(state, body).is_some(),
        }
    }

    pub(crate) fn held_guard(&self, physical: &PhysicalState, installed: &InstalledWorld, body: &Entity) -> bool {
        self.has_guard && crate::contact::guard::fitted_binding(physical, installed, body).is_some()
    }

    /// Evaluate installed layers in caller-funded scratch. A local result can
    /// be retained as the single frozen source when a new transition begins.
    pub fn local_pose(
        &self,
        layers: &[PoseLayer<'_>],
        transition: Option<&PoseTransition<'_>>,
        scratch: &mut [JointTransform],
    ) -> bool {
        if scratch.len() != self.joint_count() {
            return false;
        }
        for (joint, slot) in self.fit.joints.iter().zip(&mut *scratch) {
            *slot = joint.rest;
        }
        for layer in layers {
            let Some(clip) = self.fit.clips.get(layer.clip) else {
                return false;
            };
            if !layer.phase.is_finite()
                || !(0.0..=1.0).contains(&layer.weight)
                || layer
                    .mask
                    .is_some_and(|mask| mask.len() != self.joint_count())
            {
                return false;
            }
            let phase = if clip.looping {
                layer.phase.rem_euclid(1.0)
            } else {
                layer.phase.clamp(0.0, 1.0)
            };
            for track in &clip.tracks {
                let mask = layer.mask.map_or(1.0, |mask| mask[track.joint]);
                if !(0.0..=1.0).contains(&mask) {
                    return false;
                }
                let weight = mask * layer.weight;
                if weight > 0.0 {
                    let slot = &mut scratch[track.joint];
                    *slot = slot.blend(sample(&track.keys, phase), weight);
                }
            }
        }
        if let Some(transition) = transition {
            if transition.source.len() != self.joint_count()
                || !(0.0..=1.0).contains(&transition.weight)
            {
                return false;
            }
            for (slot, source) in scratch.iter_mut().zip(transition.source) {
                *slot = source.blend(*slot, transition.weight);
            }
        }
        true
    }

    /// Evaluate the fitted rig into world-space transforms. A caller can reuse
    /// the scratch for every body region and attachment at the same pose.
    pub fn evaluate(
        &self,
        root: JointTransform,
        body_scale: f64,
        layers: &[PoseLayer<'_>],
        transition: Option<&PoseTransition<'_>>,
        scratch: &mut [JointTransform],
    ) -> bool {
        if !root.valid()
            || !body_scale.is_finite()
            || body_scale <= 0.0
            || !self.local_pose(layers, transition, scratch)
        {
            return false;
        }
        for (index, joint) in self.fit.joints.iter().enumerate() {
            let parent = joint.parent.map_or(root, |parent| scratch[parent]);
            scratch[index] = parent.join(scratch[index], body_scale);
        }
        true
    }

    /// Transform one authored sphere using already evaluated world joints.
    pub fn fitted_sphere(
        &self,
        index: usize,
        pose: &[JointTransform],
        body_scale: f64,
    ) -> Option<SphereFrame> {
        let shape = self.fit.spheres.get(index)?;
        let joint = pose.get(shape.joint)?;
        Some(sphere_at_joint(*joint, shape.offset, shape.radius, body_scale))
    }
}

fn sphere_at_joint(joint: JointTransform, offset: Point, radius: f64, body_scale: f64) -> SphereFrame {
    SphereFrame {
        center: add(joint.translation, rotate(joint.rotation, scale(offset, body_scale))),
        rotation: joint.rotation,
        radius: radius * body_scale,
    }
}

fn canonical_rotation(rotation: [f64; 4]) -> [f64; 4] {
    let rotation = normalize_rotation(rotation);
    if rotation
        .iter()
        .find(|x| **x != 0.0)
        .is_some_and(|x| *x < 0.0)
    {
        return rotation.map(|x| -x);
    }
    rotation
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SphereFrame {
    pub center: Point,
    pub rotation: [f64; 4],
    pub radius: f64,
}

impl SphereFrame {
    /// Use a modeled center chord for the hit frame, rather than re-sampling a
    /// potentially curved joint path after deciding the outcome.
    pub fn local_point(self, world_point: Point, body_scale: f64) -> Point {
        let [x, y, z, w] = self.rotation;
        scale(
            rotate([-x, -y, -z, w], subtract(world_point, self.center)),
            1.0 / body_scale,
        )
    }

    pub fn world_point(self, local_point: Point, body_scale: f64) -> Point {
        add(
            self.center,
            rotate(self.rotation, scale(local_point, body_scale)),
        )
    }

    /// Length inside the frozen surface from this entry point. The direction
    /// is the committed normalized travel direction in the same world axes.
    pub(crate) fn interior_length(self, entry: Point, direction: Point) -> f64 {
        (-2.0 * dot(subtract(entry, self.center), direction)).clamp(0.0, 2.0 * self.radius)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ContactKind {
    Entry,
    Tangent,
    Overlap,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SphereContact {
    pub enter: f64,
    pub exit: f64,
    /// Contact point and outward normal on the target sphere.
    pub point: Point,
    pub normal: Point,
    pub kind: ContactKind,
    /// Positive inward travel at the first contact. Resting contact and
    /// movement away from a pre-existing overlap cannot deliver a strike.
    pub inward: bool,
}

/// First contact over a prefix of one canonical pair of linear segments. The
/// interval and result are fractions on the original segment, not fractions
/// of the prefix. A zero moving radius is a point. The only tolerance absorbs
/// roundoff in the separation calculation and never uses the art fit allowance.
pub fn sweep_sphere(
    from: Point,
    to: Point,
    radius: f64,
    target_from: Point,
    target_to: Point,
    target_radius: f64,
    interval: RangeInclusive<f64>,
) -> Option<SphereContact> {
    let (start, end) = (*interval.start(), *interval.end());
    if !(0.0..=1.0).contains(&start)
        || !(start..=1.0).contains(&end)
        || !radius.is_finite()
        || radius < 0.0
        || !target_radius.is_finite()
        || target_radius <= 0.0
    {
        return None;
    }
    let relative_from = subtract(from, target_from);
    let relative_to = subtract(to, target_to);
    let separation = radius + target_radius;
    let units = max_component(relative_from)
        .max(max_component(relative_to))
        .max(separation);
    if !finite(relative_from) || !finite(relative_to) || !units.is_finite() {
        return None;
    }
    let in_units = |p: Point| Point {
        x: p.x / units,
        y: p.y / units,
        z: p.z / units,
    };
    let offset = in_units(relative_from);
    let motion = subtract(in_units(relative_to), offset);
    let r = separation / units;
    let speed = magnitude(motion);
    // At an executed endpoint, world-space placement and flight integration
    // can each round their position before this subtraction.
    let endpoint_roundoff =
        4.0 * f64::EPSILON * (max_component(from).max(max_component(target_from)) / units).max(r);
    let (first, last, tangent) = if speed == 0.0 {
        let gap = magnitude(offset) - r;
        if gap > endpoint_roundoff {
            return None;
        }
        (
            f64::NEG_INFINITY,
            f64::INFINITY,
            gap.abs() <= endpoint_roundoff,
        )
    } else {
        let direction = scale(motion, 1.0 / speed);
        let axial = dot(offset, direction);
        let distance = magnitude(cross(offset, direction));
        let gap = r - distance;
        let roundoff = 8.0 * f64::EPSILON * r.max(distance);
        if gap < -roundoff {
            return None;
        }
        let tangent = gap <= roundoff;
        let half = if tangent {
            0.0
        } else {
            (gap * (r + distance)).sqrt()
        };
        ((-axial - half) / speed, (-axial + half) / speed, tangent)
    };
    let enter = first.max(start);
    let exit = last.min(end);
    if enter > exit {
        return None;
    }
    let separation = add(offset, scale(motion, enter));
    let length = magnitude(separation);
    let normal = if length > 0.0 {
        scale(separation, 1.0 / length)
    } else if speed > 0.0 {
        scale(motion, -1.0 / speed)
    } else {
        UP
    };
    Some(SphereContact {
        enter,
        exit: if tangent { enter } else { exit },
        point: add(
            interpolate(target_from, target_to, enter),
            scale(normal, target_radius),
        ),
        normal,
        kind: if tangent {
            ContactKind::Tangent
        } else if first < start {
            ContactKind::Overlap
        } else {
            ContactKind::Entry
        },
        inward: !tangent && (first == enter || dot(separation, motion) < 0.0),
    })
}
