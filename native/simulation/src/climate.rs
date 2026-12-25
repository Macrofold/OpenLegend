//! The world's sky. Everything here is a pure function of the world seed, game time and
//! the installed definition, so weather has nothing to save, nothing to repair after a
//! restart and nothing to tick: any moment, past or future, can simply be asked for.
//!
//! - `timeline` answers "what is the air doing at this moment?"
//! - `ground` answers "how wet is the ground and how deep is the snow?"
//! - `lightning` answers "where and when does lightning fall?"
//! - `effects` answers "what does this air do to a body, a fire, an ear or an eye?"
//! - `span` packs a stretch of all three for the game client to play smoothly.
//!
//! Consumers read one [`Air`] per batch and pass it down; do not ask again per person.
//! Contract and reasons: docs/projects/weather-tech-design.md
use crate::host::ByteBudget;
use crate::host::retained_size::{HeapBytes, heap_record};
use crate::install::{InstallError, reserve_typed_parse};
use crate::values::{deserialize_safe_integer, is_safe_record_id};
use indexmap::IndexMap;
use serde::Deserialize;
use std::sync::{Arc, Mutex};

mod effects;
mod ground;
mod lightning;
mod span;
mod timeline;

pub(crate) use effects::{BodyWeather, EFFECT_SECONDS, Surroundings};
pub(crate) use lightning::FlashPlace;
pub use span::WeatherSpan;
pub(crate) use timeline::Air;
use timeline::{Keyframe, Timeline};

const SECONDS_PER_HOUR: f64 = 3600.0;
const HOURS_PER_DAY: f64 = 24.0;
const SECONDS_PER_DAY: f64 = HOURS_PER_DAY * SECONDS_PER_HOUR;

#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Wind {
    from_degrees: f64,
    spread_degrees: f64,
}

#[derive(Clone, Copy, Deserialize)]
#[serde(deny_unknown_fields)]
struct Variation {
    hours: f64,
    strength: f64,
}

#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Snowfall {
    all_snow_below: f64,
    all_rain_above: f64,
}

#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct GroundRules {
    soak_minutes: f64,
    dry_hours: f64,
    snow_centimetres_per_hour: f64,
    maximum_snow_centimetres: f64,
    melt_centimetres_per_degree_hour: f64,
    rain_melt_centimetres_per_hour: f64,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct LightningRules {
    period_seconds: f64,
    chance: f64,
    distant_metres: DistantMetres,
    strikes_from: f64,
    strike_share: f64,
    targets: LightningTargets,
    pub(crate) warning_seconds: f64,
    scorch_hours: f64,
    pub(crate) strike: StrikeRules,
}

#[derive(Clone, Copy, Deserialize)]
#[serde(deny_unknown_fields)]
struct DistantMetres {
    nearest: f64,
    farthest: f64,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct LightningTargets {
    minimum_metres: f64,
    appearances: Vec<String>,
}

/// What a strike on a real place does to people and what it says.
#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct StrikeRules {
    pub(crate) reach_metres: f64,
    /// A person with at least this share of the sky hidden above them is safe.
    pub(crate) safe_under_roof: f64,
    /// Share of maximum health lost at the target, falling to nothing at the reach.
    pub(crate) harm: f64,
    /// Share of maximum health a strike can never take a person below.
    pub(crate) leaves_health: f64,
    pub(crate) struck: String,
    pub(crate) warning: String,
    pub(crate) hurt: String,
}

/// How weather reaches a person who carries both attributes.
#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct BodyRules {
    pub(crate) wetness: String,
    pub(crate) warmth: String,
    pub(crate) soak_minutes: f64,
    /// Snow wets skin, cloth and stock at this share of the same rain.
    pub(crate) snow_wetting: f64,
    pub(crate) dry_minutes: f64,
    pub(crate) fire_dry_minutes: f64,
    pub(crate) wind_chill_per_metre_per_second: f64,
    pub(crate) wind_chill_metres_per_second: f64,
    pub(crate) cover_stops_wind: f64,
    pub(crate) soaked_feels_colder: f64,
    /// Closer than this a fire warms fully. Its warmth fades to nothing at the reach.
    pub(crate) fire_full_metres: f64,
    pub(crate) fire_reach_metres: f64,
    pub(crate) fire_feels_warmer: f64,
    pub(crate) comfortable_from: f64,
    pub(crate) empty_below: f64,
    pub(crate) cool_minutes: f64,
    pub(crate) warm_minutes: f64,
}

/// Multiples of ordinary fuel use for an uncovered fire at full intensity.
#[derive(Clone, Copy, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct FireRules {
    pub(crate) rain: f64,
    pub(crate) snow: f64,
}

#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct HearingRules {
    pub(crate) rain_db_spl: f64,
    pub(crate) wind_db_spl: f64,
    pub(crate) wind_metres_per_second: f64,
    pub(crate) cover_quiets_db: f64,
}

/// Share of ordinary sight distance lost at full strength; the strongest one counts.
#[derive(Clone, Copy, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct SightRules {
    pub(crate) fog: f64,
    pub(crate) snow: f64,
    pub(crate) rain: f64,
}

#[derive(Clone, Copy, Default, Deserialize)]
#[serde(default, deny_unknown_fields)]
struct LabelThresholds {
    rain: f64,
    snow: f64,
    wind: f64,
    storm: f64,
    fog: f64,
    cloud: f64,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct LabelInput {
    text: String,
    at_least: LabelThresholds,
}

struct Label {
    text: Arc<str>,
    at_least: LabelThresholds,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ClimateInput {
    id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    version: u64,
    implementation: String,
    wind: Wind,
    variation: Variation,
    opening: Vec<String>,
    cycle: Vec<Vec<String>>,
    days: IndexMap<String, Vec<Keyframe>>,
    snowfall: Snowfall,
    ground: GroundRules,
    lightning: LightningRules,
    body: BodyRules,
    fires: FireRules,
    hearing: HearingRules,
    sight: SightRules,
    labels: Vec<LabelInput>,
}

pub(crate) struct Climate {
    /// Local time is `game time + offset`, the same clock that moves the sun.
    offset_seconds: f64,
    seed: u64,
    wind: Wind,
    variation: Variation,
    opening: Vec<usize>,
    cycle: Vec<Vec<usize>>,
    cycle_days: usize,
    days: Vec<Vec<Keyframe>>,
    snowfall: Snowfall,
    ground: GroundRules,
    pub(crate) lightning: LightningRules,
    pub(crate) body: BodyRules,
    pub(crate) fires: FireRules,
    pub(crate) hearing: HearingRules,
    pub(crate) sight: SightRules,
    labels: Vec<Label>,
    /// The stretch every player is currently shown. Purely derived: losing it only means
    /// computing it again, so it never enters a save, a comparison or a decision.
    shown: Mutex<Option<Arc<WeatherSpan>>>,
    /// The latest step's start and its air, on the same terms.
    kept: Mutex<Option<(f64, Air)>>,
}

heap_record!(LightningTargets { appearances });
heap_record!(StrikeRules {
    struck,
    warning,
    hurt
});
heap_record!(LightningRules { targets, strike });
heap_record!(BodyRules { wetness, warmth });
impl HeapBytes for Label {
    fn heap_bytes(&self) -> Option<usize> {
        self.text.len().checked_add(2 * size_of::<usize>())
    }
}
// `shown` is one short stretch of numbers, too small and too short-lived to fund.
heap_record!(Climate {
    opening,
    cycle,
    days,
    lightning,
    body,
    labels
});

impl Climate {
    /// Admit exactly what the arithmetic below relies on: ordered hours that cannot cross
    /// midnight when a day runs early or late, positive divisors and shares within 0 to 1.
    pub(crate) fn install(
        body: &str,
        seed: u64,
        offset_hours: f64,
        budget: &ByteBudget,
    ) -> Result<Self, InstallError> {
        let _parse = reserve_typed_parse::<ClimateInput>(body, 0, None, budget)?;
        let input: ClimateInput =
            serde_json::from_str(body).map_err(|_| InstallError::DefinitionBody)?;
        let day = |name: &String| {
            input
                .days
                .get_index_of(name)
                .ok_or(InstallError::DefinitionBody)
        };
        let opening = input.opening.iter().map(day).collect::<Result<_, _>>()?;
        let cycle = input
            .cycle
            .iter()
            .map(|spell| spell.iter().map(day).collect())
            .collect::<Result<Vec<Vec<usize>>, _>>()?;
        let share = |value: f64| (0.0..=1.0).contains(&value);
        let positive = |value: f64| value > 0.0 && value.is_finite();
        let v = input.variation;
        let l = &input.lightning;
        let b = &input.body;
        let valid = is_safe_record_id(&input.id)
            && input.version > 0
            && input.implementation == "shuffled-days"
            && offset_hours.is_finite()
            && input.wind.from_degrees.is_finite()
            && (0.0..=180.0).contains(&input.wind.spread_degrees)
            && (0.0..12.0).contains(&v.hours)
            && share(v.strength)
            && !cycle.is_empty()
            && cycle.iter().all(|spell| !spell.is_empty())
            && input.days.values().all(|frames| {
                !frames.is_empty()
                    && frames[0].hour > v.hours
                    && frames[frames.len() - 1].hour + v.hours <= HOURS_PER_DAY
                    && frames.windows(2).all(|pair| pair[0].hour < pair[1].hour)
                    && frames.iter().all(Keyframe::valid)
            })
            && input.snowfall.all_snow_below < input.snowfall.all_rain_above
            && positive(input.ground.soak_minutes)
            && positive(input.ground.dry_hours)
            && [
                input.ground.snow_centimetres_per_hour,
                input.ground.maximum_snow_centimetres,
                input.ground.melt_centimetres_per_degree_hour,
                input.ground.rain_melt_centimetres_per_hour,
                l.distant_metres.nearest,
                l.distant_metres.farthest,
                l.targets.minimum_metres,
                l.scorch_hours,
                b.wind_chill_per_metre_per_second,
                b.wind_chill_metres_per_second,
                b.soaked_feels_colder,
                b.fire_full_metres,
                b.fire_feels_warmer,
                input.hearing.cover_quiets_db,
            ]
            .into_iter()
            .all(|value| value >= 0.0 && value.is_finite())
            // Finding old scorch marks looks at every period they can last.
            // docs/limits/weather.md#wl5
            && l.period_seconds >= 60.0
            && l.period_seconds.is_finite()
            && l.scorch_hours <= 30.0 * HOURS_PER_DAY
            && (0.0..=SECONDS_PER_DAY).contains(&l.warning_seconds)
            && [
                l.chance,
                l.strikes_from,
                l.strike_share,
                l.strike.harm,
                l.strike.leaves_health,
                l.strike.safe_under_roof,
                b.snow_wetting,
                b.cover_stops_wind,
                input.sight.fog,
                input.sight.snow,
                input.sight.rain,
            ]
            .into_iter()
            .all(share)
            && [
                l.strike.reach_metres,
                b.soak_minutes,
                b.dry_minutes,
                b.fire_dry_minutes,
                b.cool_minutes,
                b.warm_minutes,
                input.hearing.rain_db_spl,
                input.hearing.wind_db_spl,
                input.hearing.wind_metres_per_second,
            ]
            .into_iter()
            .all(positive)
            && b.empty_below < b.comfortable_from
            && b.fire_reach_metres.is_finite()
            && b.fire_full_metres < b.fire_reach_metres
            // Weather never makes a fire last longer than it would in the dry.
            && input.fires.rain >= 1.0
            && input.fires.snow >= 1.0
            && input.fires.rain.is_finite()
            && input.fires.snow.is_finite()
            && !input.labels.is_empty()
            && input.labels.iter().all(|label| !label.text.trim().is_empty());
        if !valid {
            return Err(InstallError::DefinitionBody);
        }
        Ok(Self {
            offset_seconds: offset_hours * SECONDS_PER_HOUR,
            seed,
            wind: input.wind,
            variation: v,
            opening,
            cycle_days: cycle.iter().map(Vec::len).sum(),
            cycle,
            days: input.days.into_values().collect(),
            snowfall: input.snowfall,
            ground: input.ground,
            lightning: input.lightning,
            body: input.body,
            fires: input.fires,
            hearing: input.hearing,
            sight: input.sight,
            labels: input
                .labels
                .into_iter()
                .map(|label| Label {
                    text: label.text.into(),
                    at_least: label.at_least,
                })
                .collect(),
            shown: Mutex::new(None),
            kept: Mutex::new(None),
        })
    }

    /// Conditions at one moment and the seconds until their next change of direction.
    pub(crate) fn air_at(&self, at: f64) -> (Air, f64) {
        let mut timeline = Timeline::at(self, at);
        (timeline.air(at), timeline.edge_after(at) - at)
    }

    /// The first authored name whose every condition is met.
    pub(crate) fn label(&self, air: &Air) -> Arc<str> {
        let named = self.labels.iter().find(|label| {
            let least = label.at_least;
            air.rain >= least.rain
                && air.snow >= least.snow
                && air.wind >= least.wind
                && air.storm >= least.storm
                && air.fog >= least.fog
                && air.cloud >= least.cloud
        });
        Arc::clone(&named.unwrap_or(&self.labels[self.labels.len() - 1]).text)
    }
}
