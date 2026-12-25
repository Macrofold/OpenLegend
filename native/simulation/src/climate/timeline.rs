//! Which authored day it is, and the air at any moment of it.
use super::{Climate, HOURS_PER_DAY, SECONDS_PER_DAY, SECONDS_PER_HOUR};
use crate::host::retained_size::HeapBytes;
use serde::Deserialize;

/// Authored conditions at one local hour of a day.
#[derive(Clone, Copy, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Keyframe {
    pub(super) hour: f64,
    temperature: f64,
    wind: f64,
    #[serde(default)]
    cloud: f64,
    #[serde(default)]
    precipitation: f64,
    #[serde(default)]
    gust: f64,
    #[serde(default)]
    fog: f64,
    #[serde(default)]
    pub(super) storm: f64,
}

impl Keyframe {
    pub(super) fn valid(&self) -> bool {
        self.hour.is_finite()
            && self.temperature.is_finite()
            && self.wind >= 0.0
            && self.wind.is_finite()
            && [
                self.cloud,
                self.precipitation,
                self.gust,
                self.fog,
                self.storm,
            ]
            .into_iter()
            .all(|share| (0.0..=1.0).contains(&share))
    }
}

impl HeapBytes for Keyframe {
    fn heap_bytes(&self) -> Option<usize> {
        Some(0)
    }
}

/// The air over the whole world at one moment. Shares run from 0 to 1.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct Air {
    pub(crate) cloud: f64,
    pub(crate) rain: f64,
    pub(crate) snow: f64,
    /// Degrees Celsius.
    pub(crate) temperature: f64,
    /// Metres per second.
    pub(crate) wind: f64,
    /// Compass degrees the wind blows from; not wrapped, so two readings of one stretch mix.
    pub(crate) wind_from: f64,
    pub(crate) gust: f64,
    pub(crate) fog: f64,
    pub(crate) storm: f64,
}

/// Separate streams of repeatable chance, so one roll never decides two things.
#[derive(Clone, Copy)]
pub(super) enum Roll {
    Shuffle,
    DayShift,
    DayStrength,
    WindTurn,
    FlashMoment,
    FlashChance,
    StrikeChance,
    StrikeTarget,
    FlashBearing,
    FlashDistance,
    FlashPower,
}

fn mix(value: u64) -> u64 {
    // SplitMix64's finisher: every input bit changes about half the output bits.
    let value = value.wrapping_add(0x9E37_79B9_7F4A_7C15);
    let value = (value ^ (value >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    let value = (value ^ (value >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    value ^ (value >> 31)
}

/// The same world, purpose and index always give the same number from 0 up to 1.
pub(super) fn roll(seed: u64, purpose: Roll, index: u64) -> f64 {
    let bits = mix(mix(seed ^ mix(purpose as u64)) ^ index);
    (bits >> 11) as f64 / (1_u64 << 53) as f64
}

#[derive(Clone, Copy)]
struct DayRead<'a> {
    frames: &'a [Keyframe],
    shift: f64,
    strength: f64,
    wind_from: f64,
}

/// Reads for one day and its neighbours. Walking forward through many moments re-reads
/// only when midnight passes, which keeps the ground and lightning scans cheap.
pub(super) struct Timeline<'a> {
    climate: &'a Climate,
    day: i64,
    reads: [DayRead<'a>; 3],
}

impl<'a> Timeline<'a> {
    /// Start at the day holding this moment, so the first read costs three days, not six.
    pub(super) fn at(climate: &'a Climate, at: f64) -> Self {
        let day = climate.local_day(at);
        Self {
            climate,
            day,
            reads: climate.days_around(day),
        }
    }

    fn turn_to(&mut self, day: i64) {
        if day == self.day {
            return;
        }
        let climate = self.climate;
        self.reads = if day == self.day + 1 {
            [self.reads[1], self.reads[2], climate.day(day + 1)]
        } else {
            climate.days_around(day)
        };
        self.day = day;
    }

    /// The keyframes either side of a moment, as hours from today's midnight.
    fn around(&mut self, at: f64) -> (f64, [(f64, Keyframe, DayRead<'a>); 2]) {
        let local = at + self.climate.offset_seconds;
        let day = (local / SECONDS_PER_DAY).floor();
        self.turn_to(day as i64);
        let hour = (local - day * SECONDS_PER_DAY) / SECONDS_PER_HOUR;
        let [yesterday, today, tomorrow] = self.reads;
        let next = today
            .frames
            .partition_point(|frame| frame.hour + today.shift <= hour);
        let pick = |read: DayRead<'a>, index: usize, midnight: f64| {
            let frame = read.frames[index];
            (midnight + frame.hour + read.shift, frame, read)
        };
        let before = match next {
            0 => pick(yesterday, yesterday.frames.len() - 1, -HOURS_PER_DAY),
            _ => pick(today, next - 1, 0.0),
        };
        let after = if next < today.frames.len() {
            pick(today, next, 0.0)
        } else {
            pick(tomorrow, 0, HOURS_PER_DAY)
        };
        (hour, [before, after])
    }

    pub(super) fn air(&mut self, at: f64) -> Air {
        let (hour, [(from, before, was), (to, after, will)]) = self.around(at);
        let share = ((hour - from) / (to - from)).clamp(0.0, 1.0);
        let mix = |a: f64, b: f64| a + (b - a) * share;
        // A stronger day has more of everything the sky throws, never past full.
        let grown = |value: fn(&Keyframe) -> f64| {
            mix(
                (value(&before) * was.strength).min(1.0),
                (value(&after) * will.strength).min(1.0),
            )
        };
        let temperature = mix(before.temperature, after.temperature);
        let falling = grown(|frame| frame.precipitation);
        let limits = self.climate.snowfall;
        let frozen = ((limits.all_rain_above - temperature)
            / (limits.all_rain_above - limits.all_snow_below))
            .clamp(0.0, 1.0);
        Air {
            cloud: mix(before.cloud, after.cloud),
            rain: falling * (1.0 - frozen),
            snow: falling * frozen,
            temperature,
            wind: mix(before.wind * was.strength, after.wind * will.strength),
            wind_from: mix(was.wind_from, will.wind_from),
            gust: grown(|frame| frame.gust),
            fog: grown(|frame| frame.fog),
            storm: grown(|frame| frame.storm),
        }
    }

    /// Game time of the next keyframe, always later than `at`.
    pub(super) fn edge_after(&mut self, at: f64) -> f64 {
        let (_, [_, (to, ..)]) = self.around(at);
        let midnight = self.day as f64 * SECONDS_PER_DAY - self.climate.offset_seconds;
        let edge = midnight + to * SECONDS_PER_HOUR;
        // Rounding may land a hair before the keyframe it aimed for.
        if edge > at { edge } else { at.next_up() }
    }
}

impl Climate {
    pub(super) fn local_day(&self, at: f64) -> i64 {
        ((at + self.offset_seconds) / SECONDS_PER_DAY).floor() as i64
    }

    fn days_around(&self, day: i64) -> [DayRead<'_>; 3] {
        [day - 1, day, day + 1].map(|day| self.day(day))
    }

    fn day(&self, day: i64) -> DayRead<'_> {
        // Before the world began it was already its first day.
        let day = day.max(0) as usize;
        let seeded = |purpose| 2.0 * roll(self.seed, purpose, day as u64) - 1.0;
        let wind_from = self.wind.from_degrees + self.wind.spread_degrees * seeded(Roll::WindTurn);
        if let Some(plan) = self.opening.get(day) {
            return DayRead {
                frames: &self.days[*plan],
                shift: 0.0,
                strength: 1.0,
                wind_from,
            };
        }
        DayRead {
            frames: &self.days[self.cycle_day(day - self.opening.len())],
            shift: self.variation.hours * seeded(Roll::DayShift),
            strength: 1.0 + self.variation.strength * seeded(Roll::DayStrength),
            wind_from,
        }
    }

    /// Each round deals every spell once in a new order, so no kind of day can go missing
    /// and none can repeat for weeks, yet nobody can count on what comes next.
    fn cycle_day(&self, day: usize) -> usize {
        let round = (day / self.cycle_days) as u64;
        let mut within = day % self.cycle_days;
        let mut order: Vec<usize> = (0..self.cycle.len()).collect();
        for last in (1..order.len()).rev() {
            let index = round
                .wrapping_mul(self.cycle.len() as u64)
                .wrapping_add(last as u64);
            let pick = (roll(self.seed, Roll::Shuffle, index) * (last + 1) as f64) as usize;
            order.swap(last, pick.min(last));
        }
        for spell in order {
            let spell = &self.cycle[spell];
            if within < spell.len() {
                return spell[within];
            }
            within -= spell.len();
        }
        self.cycle[0][0]
    }

    /// Whether any moment of a local day can thunder; scans skip the rest.
    pub(super) fn storms_on(&self, day: i64) -> bool {
        self.day(day).frames.iter().any(|frame| frame.storm > 0.0)
    }
}
