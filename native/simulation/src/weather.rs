//! What the weather is doing to this world now: the installed climate joined with a
//! creator's optional finite shower. The climate itself lives in `climate`.
use crate::climate::{Air, Climate, WeatherSpan};
use crate::encoding::content_label;
use crate::geometry::rain::{ExposureError, Footprint, LocalCovers, Rectangle};
use crate::host::ByteBudget;
use crate::install::{InstallError, reserve_typed_parse};
use crate::simulation::SimulationState;
use crate::state::Point;
use crate::values::{DefinitionPin, deserialize_safe_integer};
use crate::work::WorkMeters;
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use serde_json::value::RawValue;
use std::sync::Arc;

#[derive(Clone, Copy, PartialEq)]
pub(crate) struct IncidentRain {
    pub(crate) min_x: f64,
    pub(crate) max_x: f64,
    pub(crate) min_z: f64,
    pub(crate) max_z: f64,
    pub(crate) intensity: f64,
}

impl IncidentRain {
    /// One sky covers the whole world.
    fn everywhere(intensity: f64) -> Self {
        Self {
            min_x: f64::NEG_INFINITY,
            max_x: f64::INFINITY,
            min_z: f64::NEG_INFINITY,
            max_z: f64::INFINITY,
            intensity: intensity.min(1.0),
        }
    }

    fn valid(self) -> bool {
        [self.min_x, self.max_x, self.min_z, self.max_z]
            .into_iter()
            .all(f64::is_finite)
            && self.min_x < self.max_x
            && self.min_z < self.max_z
            && (0.0..=1.0).contains(&self.intensity)
    }

    fn reaches(self, point: Point) -> bool {
        (self.min_x..=self.max_x).contains(&point.x) && (self.min_z..=self.max_z).contains(&point.z)
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct FiniteRainInput {
    pub(crate) family: DefinitionPin,
    min_x: f64,
    max_x: f64,
    min_z: f64,
    max_z: f64,
    intensity: f64,
    starts_at: f64,
    ends_at: f64,
}

pub(crate) struct FiniteRain {
    rain: IncidentRain,
    starts_at: f64,
    ends_at: f64,
}

impl FiniteRain {
    fn falling(&self, at: f64) -> Option<IncidentRain> {
        (self.rain.intensity > 0.0 && (self.starts_at..self.ends_at).contains(&at))
            .then_some(self.rain)
    }
}

impl FiniteRainInput {
    pub(crate) fn verify(
        &self,
        families: &IndexMap<String, &RawValue>,
        budget: &ByteBudget,
    ) -> Result<FiniteRain, InstallError> {
        let rain = IncidentRain {
            min_x: self.min_x,
            max_x: self.max_x,
            min_z: self.min_z,
            max_z: self.max_z,
            intensity: self.intensity,
        };
        if !self.family.is_valid()
            || !rain.valid()
            || !self.starts_at.is_finite()
            || !self.ends_at.is_finite()
            || self.starts_at < 0.0
            || self.starts_at >= self.ends_at
        {
            return Err(InstallError::CurrentFormat);
        }
        let family = families
            .get(&self.family.id)
            .ok_or(InstallError::DefinitionBody)?
            .get();
        let _parse = reserve_typed_parse::<DefinitionIdentity>(family, 0, None, budget)?;
        let identity: DefinitionIdentity =
            serde_json::from_str(family).map_err(|_| InstallError::DefinitionBody)?;
        if identity.id != self.family.id
            || identity.version != self.family.version
            || content_label(family) != self.family.digest
        {
            return Err(InstallError::DefinitionBody);
        }
        Ok(FiniteRain {
            rain,
            starts_at: self.starts_at,
            ends_at: self.ends_at,
        })
    }
}

#[derive(Deserialize)]
struct DefinitionIdentity {
    id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    version: u64,
}

/// What one player is shown: a name for this moment and the stretch it belongs to.
#[derive(Clone, Serialize)]
pub struct LocalWeather {
    label: Arc<str>,
    #[serde(flatten)]
    span: Arc<WeatherSpan>,
}

impl PartialEq for LocalWeather {
    fn eq(&self, other: &Self) -> bool {
        self.label == other.label
            && (Arc::ptr_eq(&self.span, &other.span) || self.span == other.span)
    }
}

/// One reading for a whole time slice. Rates come from its beginning, like every other
/// rate in the interval contract, and no slice runs past either boundary.
pub(crate) struct WeatherInterval {
    /// Water falling on exposed materials: the climate everywhere, then the finite shower.
    pub(crate) incident: [Option<IncidentRain>; 2],
    /// Until a creator's finite shower starts or stops.
    pub(crate) seconds_to_edge: f64,
    /// Game time the climate must be met at exactly.
    pub(crate) deadline: f64,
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

    pub(crate) fn weather_at(&self, at: f64) -> WeatherInterval {
        let mut seconds_to_edge = f64::INFINITY;
        let ordinary = self.climate().and_then(|climate| {
            let air = climate.air_at(at).0;
            let wet = air.rain + air.snow * climate.body.snow_wetting;
            (wet > 0.0).then(|| IncidentRain::everywhere(wet))
        });
        let finite = self.finite_rain.as_ref().and_then(|cue| {
            for edge in [cue.starts_at, cue.ends_at] {
                if edge > at {
                    seconds_to_edge = seconds_to_edge.min(edge - at);
                }
            }
            cue.falling(at)
        });
        WeatherInterval {
            incident: [ordinary, finite],
            seconds_to_edge,
            deadline: self.weather_deadline(at),
        }
    }

    pub(crate) fn weather_deadline(&self, at: f64) -> f64 {
        self.climate().map_or(f64::INFINITY, |climate| {
            climate.deadline_after(at, &self.installed.geometry)
        })
    }

    /// The air at one place now, with a creator's local shower where it reaches.
    pub(crate) fn air_over(&self, air: Air, place: Point) -> Air {
        self.air_over_at(air, place, self.physical.header.sim_time)
    }

    /// The same at another moment. A rate settled after the clock has moved must ask about the
    /// time it covered, or a shower ending there would already be gone.
    pub(crate) fn air_over_at(&self, mut air: Air, place: Point, at: f64) -> Air {
        let shower = self
            .finite_rain
            .as_ref()
            .and_then(|cue| cue.falling(at))
            .filter(|rain| rain.reaches(place));
        if let Some(shower) = shower {
            air.rain = air.rain.max(shower.intensity);
        }
        air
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
        let (_, roofed) = covers.measure(patch, None, patch.height, &[None, None], budget, work)?;
        Ok(roofed)
    }

    pub(crate) fn local_weather(&self, position: Point) -> Option<LocalWeather> {
        // Labels belong to the selected world rule. A finite cue alone has no
        // standalone label in the authored player presentation.
        let climate = self.climate()?;
        let at = self.physical.header.sim_time;
        let sky = climate.air_at(at).0;
        let air = self.air_over(sky, position);
        let mut span = climate.shown(at, &self.installed.geometry);
        if air.rain > sky.rain {
            span = Arc::new(span.with_rain(air.rain));
        }
        Some(LocalWeather {
            label: climate.label(&air),
            span,
        })
    }
}
