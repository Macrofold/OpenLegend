//! What the weather is doing to this world now: the installed climate joined with the clock
//! and the roofs people have built. The climate itself lives in `climate`.
use crate::climate::{Air, Climate, WeatherSpan};
use crate::geometry::rain::{ExposureError, Footprint, LocalCovers, Rectangle};
use crate::host::ByteBudget;
use crate::simulation::SimulationState;
use crate::state::Point;
use crate::work::WorkMeters;
use serde::Serialize;
use std::sync::Arc;

/// What every player is shown: a name for this moment and the stretch it belongs to.
#[derive(Clone, Serialize)]
pub struct ShownWeather {
    label: Arc<str>,
    #[serde(flatten)]
    span: Arc<WeatherSpan>,
}

impl PartialEq for ShownWeather {
    fn eq(&self, other: &Self) -> bool {
        self.label == other.label
            && (Arc::ptr_eq(&self.span, &other.span) || self.span == other.span)
    }
}

impl SimulationState {
    pub(crate) fn climate(&self) -> Option<&Climate> {
        self.installed.retained.climate.as_ref()
    }

    /// The air right now. Read it once per batch and pass it down.
    pub(crate) fn air(&self) -> Option<Air> {
        self.climate()
            .map(|climate| climate.air_at(self.physical.header.sim_time).0)
    }

    /// How much water falls on open ground during the weather step holding this moment, from
    /// 0 to 1. One value for the whole step keeps wetting independent of how time was divided.
    pub(crate) fn rain_at(&self, at: f64) -> f64 {
        self.climate().map_or(0.0, |climate| {
            let air = climate.step_air(at);
            (air.rain + air.snow * climate.body.snow_wetting).min(1.0)
        })
    }

    /// The next game time that no slice may run past.
    pub(crate) fn weather_deadline(&self, at: f64) -> f64 {
        self.climate().map_or(f64::INFINITY, |climate| {
            climate.deadline_after(at, &self.installed.geometry)
        })
    }

    /// Share of the sky hidden by built roofs above a small level patch: 0 open, 1 covered.
    /// Every rule that asks "is this sheltered?" asks here or measures the same covers.
    pub(crate) fn roof_over(
        &self,
        centre: Point,
        half_width: f64,
        budget: &ByteBudget,
        mut work: Option<&mut WorkMeters>,
    ) -> Result<f64, ExposureError> {
        let Some(structures) = self.physical.structures.as_deref() else {
            return Ok(0.0);
        };
        let patch = Footprint::level(
            Rectangle {
                min_x: centre.x - half_width,
                max_x: centre.x + half_width,
                min_z: centre.z - half_width,
                max_z: centre.z + half_width,
            },
            centre.y,
        );
        let covers = LocalCovers::prepare(
            structures.covers(),
            patch,
            patch,
            None,
            budget,
            work.as_deref_mut(),
        )?;
        let (_, roofed) = covers.measure(patch, None, patch.height, budget, work)?;
        Ok(roofed)
    }

    pub(crate) fn shown_weather(&self) -> Option<ShownWeather> {
        let climate = self.climate()?;
        let at = self.physical.header.sim_time;
        Some(ShownWeather {
            label: climate.label(&climate.air_at(at).0),
            span: climate.shown(at, &self.installed.geometry),
        })
    }
}
