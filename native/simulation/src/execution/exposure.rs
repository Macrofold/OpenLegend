//! Weather and water underfoot reaching bodies, and weather reaching fires. The arithmetic
//! belongs to `climate::effects`. This file reads what surrounds each one and writes the result.
//! docs/projects/weather-tech-design.md
use super::*;
use crate::climate::{BodyWeather, EFFECT_SECONDS, Surroundings};
use crate::simulation::InstalledWorld;
use crate::state::Entity;
use crate::status::AttributeSchema;
use crate::time::NativeParticipants;
use crate::values::AttributeValue;
use crate::work::{WorkMeters, WorkUnit};

/// One of the two personal qualities a climate names. Its rules work in shares of the full
/// range, and people carry it in the installed attribute's own units.
struct Quality<'a> {
    definition: &'a AttributeDefinition,
    min: f64,
    max: f64,
}

impl<'a> Quality<'a> {
    fn named(installed: &'a InstalledWorld, id: &str) -> Option<Self> {
        let definition = installed.attributes.get(id)?.value();
        match definition.schema {
            AttributeSchema::Number { min, max, .. } => Some(Self {
                definition,
                min,
                max,
            }),
            AttributeSchema::Category { .. } => None,
        }
    }

    /// Absent for anyone the world does not give this quality, which is every animal and object
    /// in the bundled world.
    fn of(&self, state: &SimulationState, entity: &Entity) -> Result<Option<f64>, ValueError> {
        let value = state
            .installed
            .status_read(&state.physical)
            .value(&entity.id, &self.definition.id)?;
        Ok(match value {
            Some(AttributeValue::Number(value)) => Some(value),
            _ => None,
        })
    }

    fn share(&self, value: f64) -> f64 {
        (value - self.min) / (self.max - self.min)
    }

    fn value(&self, share: f64) -> f64 {
        self.min + share * (self.max - self.min)
    }
}

impl SimulationState {
    /// How many times as fast this fire uses its fuel at a moment. The forecast of when it goes
    /// out and the fuel it then uses both ask here. The climate is read at the start of the
    /// weather step holding that moment and a creator's shower at the moment itself, so the
    /// answer changes only where a step or a shower begins or ends.
    pub(crate) fn fire_burn(
        &self,
        fire: &Entity,
        at: f64,
        budget: &ByteBudget,
        work: Option<&mut WorkMeters>,
    ) -> Result<f64, ExposureError> {
        let (Some(climate), Some(place)) = (self.climate(), fire.world_position()) else {
            return Ok(1.0);
        };
        let step = (at / EFFECT_SECONDS).floor() * EFFECT_SECONDS;
        let air = self.air_over_at(climate.air_at(step).0, place, at);
        if air.rain == 0.0 && air.snow == 0.0 {
            return Ok(1.0);
        }
        let roofed = self.roof_over(place, fire.ordinary_body_profile().radius, budget, work)?;
        Ok(climate.fire_burn(&air, roofed))
    }
}

impl CoreMutation<'_> {
    /// When a step of weather has just ended, let it reach everyone who can be wet or cold.
    /// Whether one has ended is read from the clock alone. Every slice moves the clock forward,
    /// stops at each step on its way and calls here once, so a step counts exactly once however
    /// the time was divided and wherever the world was saved and loaded.
    pub(crate) fn weather_people(
        &mut self,
        participants: &NativeParticipants,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        if self.state.physical.header.sim_time % EFFECT_SECONDS != 0.0 {
            return Ok(());
        }
        let installed = self.state.installed.clone();
        let (Some(climate), Some(air)) = (installed.retained.climate.as_ref(), self.state.air())
        else {
            return Ok(());
        };
        let (Some(wetness), Some(warmth)) = (
            Quality::named(&installed, &climate.body.wetness),
            Quality::named(&installed, &climate.body.warmth),
        ) else {
            return Ok(());
        };
        let entities = &self.state.physical.entities;
        let sources = participants.heat_sources();
        let _storage = budget.reserve(sources.len() * size_of::<Point>())?;
        let mut fires = Vec::with_capacity(sources.len());
        fires.extend(sources.iter().filter_map(|handle| {
            let fire = entities.resolve(*handle)?;
            fire.heat.as_ref().filter(|heat| heat.lit)?;
            fire.world_position()
        }));
        for handle in participants.actors().iter().copied() {
            self.journal
                .meters
                .charge(&[(WorkUnit::Candidates, 1 + fires.len() as u64)])?;
            // Sleeping and helpless people feel the weather too. The dead do not.
            let Some(entity) = self
                .state
                .physical
                .entities
                .resolve(handle)
                .filter(|entity| {
                    entity.actively_participates()
                        && entity.actor.as_ref().is_some_and(|actor| actor.alive)
                })
            else {
                continue;
            };
            let (Some(place), Some(wet), Some(warm)) = (
                entity.world_position(),
                wetness.of(self.state, entity)?,
                warmth.of(self.state, entity)?,
            ) else {
                continue;
            };
            let around = Surroundings {
                roofed: self.state.roof_over(
                    place,
                    entity.ordinary_body_profile().radius,
                    budget,
                    Some(&mut self.journal.meters),
                )?,
                fire: fires
                    .iter()
                    .map(|fire| crate::spatial::distance(place, *fire))
                    .min_by(f64::total_cmp),
            };
            let after = climate.weathered(
                &self.state.air_over(air, place),
                around,
                BodyWeather {
                    wetness: wetness.share(wet),
                    warmth: warmth.share(warm),
                },
                EFFECT_SECONDS,
            );
            self.set_quality(handle, &wetness, wetness.value(after.wetness))?;
            self.set_quality(handle, &warmth, warmth.value(after.warmth))?;
        }
        Ok(())
    }

    /// Water underfoot makes a person wet. It is the same wetness that rain brings. Ground
    /// authors its rate in that quality's own units, and nobody gets wet in a world without
    /// a climate to name it.
    pub(crate) fn apply_ground_wetness(
        &mut self,
        handle: EntityHandle,
        amount: f64,
    ) -> Result<(), ExecutionError> {
        if amount <= 0.0 {
            return Ok(());
        }
        let installed = self.state.installed.clone();
        let Some(wetness) = installed
            .retained
            .climate
            .as_ref()
            .and_then(|climate| Quality::named(&installed, &climate.body.wetness))
        else {
            return Ok(());
        };
        let entity = self
            .state
            .physical
            .entities
            .resolve(handle)
            .ok_or(ExecutionError::MissingEntity)?;
        if entity.actor.as_ref().is_none_or(|actor| !actor.alive) {
            return Ok(());
        }
        match wetness.of(self.state, entity)? {
            Some(before) => self.set_quality(handle, &wetness, before + amount),
            None => Ok(()),
        }
    }

    fn set_quality(
        &mut self,
        handle: EntityHandle,
        quality: &Quality<'_>,
        value: f64,
    ) -> Result<(), ExecutionError> {
        let value = value.clamp(quality.min, quality.max);
        let entity = self
            .state
            .physical
            .entities
            .resolve(handle)
            .ok_or(ExecutionError::MissingEntity)?;
        // Settled people cost no write and leave retained rates undisturbed.
        if quality.of(self.state, entity)? == Some(value) {
            return Ok(());
        }
        let exposed = self
            .state
            .installed
            .account_law()
            .affects_observation(entity, &quality.definition.id);
        self.journal.physical.reserve(entity.id.len())?;
        let id = entity.id.clone();
        self.physical()
            .apply_ordinary_rate(&id, quality.definition, value, exposed)
    }
}
