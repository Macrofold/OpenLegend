//! What stands between a small area and the sky. Rain falls evenly on the whole world, so only
//! the covers above an area decide how much of it arrives.

use crate::work::WorkError;

mod cover;
pub(crate) use cover::{Cover, Footprint, LocalCovers};

#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct Rectangle {
    pub min_x: f64,
    pub max_x: f64,
    pub min_z: f64,
    pub max_z: f64,
}

impl Rectangle {
    pub(crate) fn between(self, next: Self, time: f64) -> Self {
        let mix = |a, b| a + (b - a) * time;
        Self {
            min_x: mix(self.min_x, next.min_x),
            max_x: mix(self.max_x, next.max_x),
            min_z: mix(self.min_z, next.min_z),
            max_z: mix(self.max_z, next.max_z),
        }
    }
}

#[derive(Debug)]
pub(crate) enum ExposureError {
    Capacity,
    Invalid,
    Work(WorkError),
}

impl From<WorkError> for ExposureError {
    fn from(error: WorkError) -> Self {
        Self::Work(error)
    }
}

impl From<crate::host::CapacityError> for ExposureError {
    fn from(_: crate::host::CapacityError) -> Self {
        Self::Capacity
    }
}
