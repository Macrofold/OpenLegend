//! One finite physical sound-exposure batch. Hearing thresholds and propagation
//! are invoked through the installed world law; sight attribution is separate
//! and must use the same physical candidate's exact sight result.
//!
//! Rain and wind raise the quietest level a listener can pick out, by how loud they are at
//! that listener's own ears. They never lower it, so `hearing_floor`, a still dry day, is the
//! farthest anyone can ever hear. Code that only gathers people who might hear uses that;
//! what someone does hear always comes from `current_hearing_floor`.

use super::AcousticPolicy;
use super::sensors::{SensorError, hearing_floor};
use crate::climate::Air;
use crate::geometry::rain::ExposureError;
use crate::geometry::{GeometryAnswers, GeometryBinding, GeometryQueries, SightRay};
use crate::host::{ByteBudget, ByteReservation};
use crate::simulation::SimulationState;
use crate::state::{Entity, Point};
use crate::values::DefinitionPin;
use crate::worlds::{
    InstalledAcousticExposure as AcousticExposure, InstalledHearingDetail as HearingDetail,
};
use serde::{Deserialize, Serialize};
use std::mem::size_of;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AcousticEmission {
    pub origin: Point,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub emitter_id: Option<String>,
    pub source_level_db_spl_at1m: f64,
}

pub fn sound_origin(entity: &Entity) -> Option<Point> {
    entity.world_position().map(|position| Point {
        y: position.y + entity.body_profile().ear_height,
        ..position
    })
}

/// The quietest level this person can pick out where they stand: their own limit, or the
/// rain and wind at their ears when those are louder. `air` is `state.air()`, read once for
/// everyone hearing the same sound. In a world with weather this measures the roofs above
/// the listener, so ask only about someone close enough to hear on a still day.
pub(crate) fn current_hearing_floor(
    state: &SimulationState,
    air: Option<Air>,
    observer: &Entity,
    budget: &ByteBudget,
) -> Result<Option<f64>, SensorError> {
    let floor = hearing_floor(&state.installed, observer);
    let (Some(quietest), Some(climate), Some(air)) = (floor, state.climate(), air) else {
        return Ok(floor);
    };
    let ears = sound_origin(observer).ok_or(SensorError::PhysicalPosition)?;
    let roofed = state
        .roof_over(ears, observer.body_profile().radius, budget, None)
        .map_err(|error| match error {
            ExposureError::Capacity => SensorError::Capacity,
            ExposureError::Invalid | ExposureError::Work(_) => SensorError::Geometry,
        })?;
    let still = state.installed.acoustics.value().background_level();
    let weather = climate.background_db(&state.air_over(air, ears), still, roofed);
    Ok(Some(quietest.max(weather)))
}

struct SoundCheck {
    observer_id: String,
    floor: Option<f64>,
    separation: f64,
    transmission_index: Option<usize>,
    exposure: AcousticExposure,
}

pub(crate) struct SoundBatch {
    queries: GeometryQueries,
    checks: Vec<SoundCheck>,
    acoustic_pin: DefinitionPin,
    source_level: f64,
    reservation: ByteReservation,
}

pub(crate) struct SoundResults {
    checks: Vec<SoundCheck>,
    binding: GeometryBinding,
    _reservation: ByteReservation,
}

fn silent() -> AcousticExposure {
    AcousticExposure {
        detail: HearingDetail::Undetected,
        received_level_db_spl: None,
        clarity_margin_db: None,
    }
}

impl SoundBatch {
    pub(crate) fn prepare(
        state: &SimulationState,
        emission: &AcousticEmission,
        observers: &[&str],
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, SensorError> {
        let (physical, installed) = (&state.physical, &state.installed);
        let air = state.air();
        let pin = installed.acoustics.pin();
        let string_bytes = observers.iter().try_fold(
            pin.id
                .len()
                .checked_add(pin.digest.len())
                .ok_or(SensorError::Capacity)?,
            |bytes, id| bytes.checked_add(id.len()).ok_or(SensorError::Capacity),
        )?;
        let bytes = size_of::<SoundBatch>()
            .checked_add(
                observers
                    .len()
                    .checked_mul(size_of::<SoundCheck>() + size_of::<SightRay>())
                    .ok_or(SensorError::Capacity)?,
            )
            .and_then(|bytes| bytes.checked_add(string_bytes))
            .ok_or(SensorError::Capacity)?;
        let mut reservation = budget.reserve(bytes).map_err(|_| SensorError::Capacity)?;
        let mut queries = GeometryQueries::new(binding);
        queries
            .sound
            .try_reserve_exact(observers.len())
            .map_err(|_| SensorError::Capacity)?;
        let mut checks = Vec::new();
        checks
            .try_reserve_exact(observers.len())
            .map_err(|_| SensorError::Capacity)?;
        for id in observers {
            let observer = physical
                .entities
                .get(id)
                .ok_or(SensorError::MissingObserver)?;
            let floor = hearing_floor(installed, observer);
            let enabled = observer.actor.as_ref().is_some_and(|actor| actor.alive)
                && observer.actively_participates()
                && !installed
                    .capabilities
                    .capability_blocked(Some(observer), "perception")
                    .map_err(|_| SensorError::Capability)?;
            let mut check = SoundCheck {
                observer_id: (*id).to_owned(),
                floor,
                separation: 0.0,
                transmission_index: None,
                exposure: silent(),
            };
            if enabled && let Some(floor) = floor {
                let listener = sound_origin(observer).ok_or(SensorError::PhysicalPosition)?;
                check.separation = crate::spatial::distance(listener, emission.origin);
                let within = |floor| {
                    let reach = installed.acoustics.value().reach_at_level(
                        floor,
                        emission.source_level_db_spl_at1m,
                        None,
                    );
                    check.separation <= 0.25_f64.max(reach)
                };
                // The still-day reach comes first: most listeners are beyond even that, and
                // only the rest are worth measuring roofs for.
                let heard = if within(floor) {
                    current_hearing_floor(state, air, observer, budget)?
                        .filter(|floor| within(*floor))
                } else {
                    None
                };
                if heard.is_some() {
                    check.floor = heard;
                    check.transmission_index = Some(queries.sound.len());
                    queries.sound.push(SightRay {
                        from: listener,
                        to: emission.origin,
                    });
                }
            }
            checks.push(check);
        }
        let acoustic_pin = pin.clone();
        reservation
            .resize(
                size_of::<SoundBatch>()
                    + checks.capacity() * size_of::<SoundCheck>()
                    + checks
                        .iter()
                        .map(|check| check.observer_id.capacity())
                        .sum::<usize>()
                    + queries.sound.capacity() * size_of::<SightRay>()
                    + acoustic_pin.id.capacity()
                    + acoustic_pin.digest.capacity(),
            )
            .map_err(|_| SensorError::Capacity)?;
        Ok(Self {
            queries,
            checks,
            acoustic_pin,
            source_level: emission.source_level_db_spl_at1m,
            reservation,
        })
    }

    pub(crate) fn queries(&self) -> &GeometryQueries {
        &self.queries
    }

    pub(crate) fn finish(
        self,
        answers: GeometryAnswers,
        policy: &crate::install::VerifiedDefinition<AcousticPolicy>,
    ) -> Result<SoundResults, SensorError> {
        self.queries
            .validate_answers(&answers)
            .map_err(|_| SensorError::Geometry)?;
        self.finish_exposure(answers.binding, &answers.sound, policy)
    }
    pub(crate) fn finish_exposure(
        mut self,
        binding: GeometryBinding,
        transmissions: &[f64],
        policy: &crate::install::VerifiedDefinition<AcousticPolicy>,
    ) -> Result<SoundResults, SensorError> {
        if binding != self.queries.binding
            || transmissions.len() != self.queries.sound.len()
            || transmissions.iter().any(|transmission| {
                !transmission.is_finite() || !(0.0..=1.0).contains(transmission)
            })
        {
            return Err(SensorError::Geometry);
        }
        if policy.pin() != &self.acoustic_pin {
            return Err(SensorError::Geometry);
        }
        for check in &mut self.checks {
            if let Some(index) = check.transmission_index {
                check.exposure = policy
                    .value()
                    .exposure_at_level(
                        check
                            .floor
                            .expect("An admitted acoustic ray has a hearing floor"),
                        self.source_level,
                        check.separation,
                        transmissions[index],
                    )
                    .map_err(|_| SensorError::PhysicalPosition)?;
            }
        }
        let binding = self.queries.binding;
        drop(self.queries);
        drop(self.acoustic_pin);
        self.reservation
            .resize(
                size_of::<SoundResults>()
                    + self.checks.capacity() * size_of::<SoundCheck>()
                    + self
                        .checks
                        .iter()
                        .map(|check| check.observer_id.capacity())
                        .sum::<usize>(),
            )
            .map_err(|_| SensorError::Capacity)?;
        Ok(SoundResults {
            checks: self.checks,
            binding,
            _reservation: self.reservation,
        })
    }
}

impl SoundResults {
    pub(crate) fn binding(&self) -> GeometryBinding {
        self.binding
    }
    pub(crate) fn exposure(&self, observer_id: &str) -> Option<&AcousticExposure> {
        self.checks
            .iter()
            .find(|check| check.observer_id == observer_id)
            .map(|check| &check.exposure)
    }
    pub(crate) fn iter(&self) -> impl Iterator<Item = (&str, &AcousticExposure)> {
        self.checks
            .iter()
            .map(|check| (check.observer_id.as_str(), &check.exposure))
    }
}
