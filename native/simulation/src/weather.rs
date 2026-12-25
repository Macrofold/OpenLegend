//! What the weather is doing to this world now: the installed climate joined with the clock
//! and the roofs people have built. The climate itself lives in `climate`.
use crate::climate::{Air, Climate, WeatherSpan};
use crate::conditions::can_notice_internal_change;
use crate::execution::ExecutionError;
use crate::geometry::rain::{ExposureError, Footprint, LocalCovers, Rectangle};
use crate::host::ByteBudget;
use crate::simulation::SimulationState;
use crate::state::{Entity, Point};
use crate::text::JsText;
use crate::work::WorkMeters;
use serde::Serialize;
use std::sync::Arc;

/// What a player is shown: a name for this moment and the stretch it belongs to, both shared
/// by everyone, and this person's own warning while lightning is about to strike beside them.
#[derive(Clone, Serialize)]
pub struct ShownWeather {
    label: Arc<str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    warning: Option<JsText>,
    #[serde(flatten)]
    span: Arc<WeatherSpan>,
}

impl PartialEq for ShownWeather {
    fn eq(&self, other: &Self) -> bool {
        self.label == other.label
            && self.warning == other.warning
            && (Arc::ptr_eq(&self.span, &other.span) || self.span == other.span)
    }
}

impl ShownWeather {
    /// Bytes held for this player alone.
    pub(crate) fn own_bytes(&self) -> usize {
        self.warning.as_ref().map_or(0, JsText::storage_bytes)
    }
}

/// Level metres from a struck foot, for a body on or near its ground and within `reach`.
pub(crate) fn metres_from_strike(body: &Entity, foot: Point, reach: f64) -> Option<f64> {
    let place = body.world_position()?;
    let metres = (place.x - foot.x).hypot(place.z - foot.z);
    (metres < reach && (place.y - foot.y).abs() <= reach).then_some(metres)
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

    /// Whether a roof keeps lightning beside this body from hurting it.
    pub(crate) fn safe_from_strike(
        &self,
        climate: &Climate,
        body: &Entity,
        place: Point,
        budget: &ByteBudget,
        work: Option<&mut WorkMeters>,
    ) -> Result<bool, ExecutionError> {
        let radius = body.ordinary_body_profile().radius;
        let roofed = self.roof_over(place, radius, budget, work)?;
        Ok(roofed >= climate.lightning.strike.safe_under_roof)
    }

    /// Whether this person feels that lightning is about to strike at `foot`. Someone asleep or
    /// unconscious cannot act on it, and an animal cannot be told. Someone the roof protects is
    /// safest where they are.
    pub(crate) fn feels_strike(
        &self,
        climate: &Climate,
        person: &Entity,
        foot: Point,
        budget: &ByteBudget,
        work: Option<&mut WorkMeters>,
    ) -> Result<bool, ExecutionError> {
        let Some(place) = person.world_position() else {
            return Ok(false);
        };
        Ok(person.actively_participates()
            && person.has_memory()
            && metres_from_strike(person, foot, climate.lightning.strike.reach_metres).is_some()
            && can_notice_internal_change(&self.installed, person)?
            && !self.safe_from_strike(climate, person, place, budget, work)?)
    }

    /// The warning also goes out once as an event, for memory and for NPCs. A player is shown
    /// it for as long as they stand in reach, however they came to be there.
    pub(crate) fn shown_weather(
        &self,
        viewer: &Entity,
        budget: &ByteBudget,
    ) -> Result<Option<ShownWeather>, ExecutionError> {
        let Some(climate) = self.climate() else {
            return Ok(None);
        };
        let at = self.physical.header.sim_time;
        let span = climate.shown(at, &self.installed.geometry);
        let mut warning = None;
        for foot in span.about_to_strike(at) {
            if self.feels_strike(climate, viewer, foot, budget, None)? {
                let words = &climate.lightning.strike.warning;
                let _text = budget.reserve(crate::status::own_template_bound(words, viewer)?)?;
                warning = Some(crate::status::own_text(words, viewer));
                break;
            }
        }
        Ok(Some(ShownWeather {
            label: climate.label(&climate.air_at(at).0),
            warning,
            span,
        }))
    }
}
