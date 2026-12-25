//! What one NPC can feel of the weather where it stands. It is read only while a prompt
//! or its choices are being built. Weather itself never wakes an NPC: only its own
//! conditions, events and results do.
use crate::conditions::band_severity;
use crate::execution::ExecutionError;
use crate::host::ByteBudget;
use crate::simulation::SimulationState;
use crate::state::{Entity, Point};
use crate::status::read_attribute;
use crate::values::AttributeValue;
use std::sync::Arc;

/// Measured shares are sums of areas, so a whole roof can read a hair under one.
const WHOLE_ROOF: f64 = 0.99;

#[derive(Clone)]
pub struct RuntimeNpcWeather {
    /// The climate's own name for this moment.
    pub label: Arc<str>,
    /// Degrees Celsius of the air, before wind, water or fire.
    pub temperature: f64,
    /// Metres per second that still reach this NPC under its roof.
    pub wind: f64,
    /// Whether a roof covers its whole body.
    pub roofed: bool,
    /// The wetness attribute's own value; zero when this body has none.
    pub wetness: f64,
    /// Rain or snow falling here, roof or not.
    pub(crate) falling: bool,
    /// Its warmth has reached one of the bands the world calls a condition.
    pub(crate) cold: bool,
}

impl RuntimeNpcWeather {
    pub(crate) fn wants_shelter(&self) -> bool {
        !self.roofed && (self.falling || self.cold)
    }
}

impl SimulationState {
    /// Whether a roof covers everything within `radius` of a standing point.
    pub(crate) fn whole_roof_over(
        &self,
        point: Point,
        radius: f64,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        Ok(self.roof_over(point, radius, budget, None)? >= WHOLE_ROOF)
    }

    /// None in a world without a climate, or for someone who stands nowhere.
    pub(crate) fn npc_weather(
        &self,
        entity: &Entity,
        budget: &ByteBudget,
    ) -> Result<Option<RuntimeNpcWeather>, ExecutionError> {
        let (Some(climate), Some(sky), Some(point)) =
            (self.climate(), self.air(), entity.world_position())
        else {
            return Ok(None);
        };
        let air = self.air_over(sky, point);
        let roof = self.roof_over(point, entity.actual_extent().radius, budget, None)?;
        let own = |id: &str| -> Result<_, ExecutionError> {
            let Some(definition) = self.installed.attributes.get(id) else {
                return Ok(None);
            };
            let definition = definition.value();
            let window = self.physical.pending_values.as_ref();
            Ok(match read_attribute(entity, definition, window)? {
                Some(AttributeValue::Number(value)) => Some((definition, value)),
                _ => None,
            })
        };
        let body = &climate.body;
        Ok(Some(RuntimeNpcWeather {
            label: climate.label(&air),
            temperature: air.temperature,
            wind: air.wind * (1.0 - body.cover_stops_wind * roof),
            roofed: roof >= WHOLE_ROOF,
            wetness: own(&body.wetness)?.map_or(0.0, |(_, value)| value),
            falling: air.rain + air.snow > 0.0,
            cold: own(&body.warmth)?.is_some_and(|(definition, value)| {
                definition
                    .condition
                    .as_ref()
                    .is_some_and(|condition| band_severity(&condition.bands, value) > 0)
            }),
        }))
    }
}
