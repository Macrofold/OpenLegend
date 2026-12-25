//! How the air reaches bodies, fires, ears and eyes. Plain arithmetic on an [`Air`] and
//! one person's or fire's surroundings; the owners of those values read the surroundings
//! and write the results.
use super::{Air, Climate};
use crate::geometry::GeometryMap;
use std::sync::PoisonError;

/// Every effect of weather advances on this fixed grid of game time, two real seconds at
/// ordinary speed. Results then never depend on how the work between was divided.
/// docs/limits/weather.md#wl2
pub(crate) const EFFECT_SECONDS: f64 = 120.0;

/// Sight distance changes in steps this large, so drifting mist does not make every
/// character look again on every step.
const SIGHT_STEP: f64 = 0.02;
/// Warmth this near its goal has arrived. Settled people then cost no writes.
const SETTLED: f64 = 0.001;

/// What stands between one place and the sky.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(crate) struct Surroundings {
    /// Share of the sky above hidden by built roofs.
    pub(crate) roofed: f64,
    /// Metres to the nearest lit fire.
    pub(crate) fire: Option<f64>,
}

/// Wetness and warmth as shares of their full ranges.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct BodyWeather {
    pub(crate) wetness: f64,
    pub(crate) warmth: f64,
}

/// The start of the step holding a moment.
fn step_of(at: f64) -> f64 {
    (at / EFFECT_SECONDS).floor() * EFFECT_SECONDS
}

fn mix(from: f64, to: f64, share: f64) -> f64 {
    from + (to - from) * share
}

impl Climate {
    /// The next moment a time slice must land on exactly: a step of weather's effects, a
    /// strike, or the start of a strike's warning.
    pub(crate) fn deadline_after(&self, at: f64, map: &GeometryMap) -> f64 {
        let step = step_of(at) + EFFECT_SECONDS;
        self.strike_edge_before(at, step, map).unwrap_or(step)
    }

    /// The air as it was when the step holding this moment began. Everything whose result must
    /// not depend on how time was divided reads this one. The latest answer is kept, because
    /// every pair of eyes, every fire and all stock in the world ask for the same step.
    pub(crate) fn step_air(&self, at: f64) -> Air {
        let start = step_of(at);
        let mut kept = self.kept.lock().unwrap_or_else(PoisonError::into_inner);
        match *kept {
            Some((step, air)) if step == start => air,
            _ => {
                let air = self.air_at(start).0;
                *kept = Some((start, air));
                air
            }
        }
    }

    fn fire_share(&self, around: Surroundings) -> f64 {
        let body = &self.body;
        let fading = body.fire_reach_metres - body.fire_full_metres;
        around.fire.map_or(0.0, |metres| {
            ((body.fire_reach_metres - metres) / fading).clamp(0.0, 1.0)
        })
    }

    /// Degrees Celsius as this person feels them, here.
    pub(crate) fn feels_like(&self, air: &Air, around: Surroundings, wetness: f64) -> f64 {
        let body = &self.body;
        let wind = air.wind.min(body.wind_chill_metres_per_second)
            * (1.0 - body.cover_stops_wind * around.roofed);
        air.temperature
            - body.wind_chill_per_metre_per_second * wind
            - body.soaked_feels_colder * wetness
            + body.fire_feels_warmer * self.fire_share(around)
    }

    /// One person after some seconds in these conditions.
    pub(crate) fn weathered(
        &self,
        air: &Air,
        around: Surroundings,
        before: BodyWeather,
        seconds: f64,
    ) -> BodyWeather {
        let body = &self.body;
        let minutes = seconds / 60.0;
        let falling = (air.rain + air.snow * body.snow_wetting) * (1.0 - around.roofed);
        let change = if falling > 0.0 {
            falling * minutes / body.soak_minutes
        } else {
            let fire = self.fire_share(around);
            -minutes * mix(1.0 / body.dry_minutes, 1.0 / body.fire_dry_minutes, fire)
        };
        let wetness = (before.wetness + change).clamp(0.0, 1.0);
        let goal = ((self.feels_like(air, around, wetness) - body.empty_below)
            / (body.comfortable_from - body.empty_below))
            .clamp(0.0, 1.0);
        let pace = if goal < before.warmth {
            body.cool_minutes
        } else {
            body.warm_minutes
        };
        let warmth = goal + (before.warmth - goal) * (-minutes / pace).exp();
        BodyWeather {
            wetness,
            warmth: if (warmth - goal).abs() < SETTLED {
                goal
            } else {
                warmth
            },
        }
    }

    /// How many times as fast an ordinary fire uses its fuel here.
    pub(crate) fn fire_burn(&self, air: &Air, roofed: f64) -> f64 {
        let extra = (self.fires.rain - 1.0) * air.rain + (self.fires.snow - 1.0) * air.snow;
        1.0 + extra * (1.0 - roofed)
    }

    /// Background loudness at a listener: a still day's own murmur, rain and wind together.
    pub(crate) fn background_db(&self, air: &Air, still_db: f64, roofed: f64) -> f64 {
        let rules = self.hearing;
        let energy = |db: f64| 10_f64.powf(db / 10.0);
        // Water moving twice as much makes twice the sound; wind noise grows with about the
        // sixth power of its speed.
        let falling = energy(rules.rain_db_spl) * air.rain;
        let blowing = energy(rules.wind_db_spl) * (air.wind / rules.wind_metres_per_second).powi(6);
        let muffled = energy(-rules.cover_quiets_db * roofed);
        10.0 * (energy(still_db) + (falling + blowing) * muffled).log10()
    }

    /// Share of ordinary sight distance left through this air.
    pub(super) fn sight_through(&self, air: &Air) -> f64 {
        1.0 - (air.fog * self.sight.fog)
            .max(air.snow * self.sight.snow)
            .max(air.rain * self.sight.rain)
    }

    /// The same share as every character's eyes use it at this moment.
    pub(crate) fn sight_share(&self, at: f64) -> f64 {
        (self.sight_through(&self.step_air(at)) / SIGHT_STEP).round() * SIGHT_STEP
    }

    /// Share of maximum health a strike takes from an unroofed body this far away.
    pub(crate) fn strike_harm(&self, metres: f64) -> f64 {
        let strike = &self.lightning.strike;
        strike.harm * (1.0 - metres / strike.reach_metres).clamp(0.0, 1.0)
    }
}
