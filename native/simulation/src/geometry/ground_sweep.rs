//! Broad clearance for an upright body against an occupied axis-aligned box.
//! The provider uses f32 shape casts, so both callers must use its rounding
//! envelope before excluding a possible contact.
use crate::state::{BodyProfile, Bounds, Point};

pub const SKIN: f64 = 0.01;

/// Spatial slack for the provider's f32 shape casts at this coordinate scale.
pub(crate) fn rounding(maximum: f64) -> f64 {
    1e-3_f64.max(maximum * (1.0 / (1 << 20) as f64))
}

/// A negative result still requires the provider’s exact contact query.
pub fn disjoint_box(bounds: &Bounds, a: Point, b: Point, body: &BodyProfile) -> bool {
    let maximum = [a, b, bounds.min, bounds.max]
        .into_iter()
        .flat_map(|point| [point.x, point.y, point.z])
        .fold(body.radius.max(body.height), |largest, value| {
            largest.max(value.abs())
        });
    let rounding = rounding(maximum);
    let radius = body.radius + SKIN + rounding;
    a.x.max(b.x) + radius < bounds.min.x
        || a.x.min(b.x) - radius > bounds.max.x
        || a.z.max(b.z) + radius < bounds.min.z
        || a.z.min(b.z) - radius > bounds.max.z
        || a.y.max(b.y) + body.height + SKIN + rounding < bounds.min.y
        || a.y.min(b.y) - SKIN - rounding > bounds.max.y
}
