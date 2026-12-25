//! What the ground remembers: standing water and snow, replayed from recent weather.
use super::{Climate, SECONDS_PER_DAY, SECONDS_PER_HOUR, timeline::Timeline};

/// Fixed replay step. Readings between steps continue from the last whole step, so the
/// answer for one moment never depends on how the question was reached.
pub(super) const STEP_SECONDS: f64 = 1800.0;
/// Weather older than this no longer shapes the ground. docs/limits/weather.md#wl4
const REPLAY_DAYS: f64 = 30.0;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(super) struct Ground {
    /// 0 is dry ground, 1 is puddled.
    pub(super) wet: f64,
    /// Centimetres on open level ground.
    pub(super) snow: f64,
}

impl Climate {
    /// The ground at two moments, the second no earlier than the first. The past is replayed
    /// once and both continue from the last whole step before them.
    pub(super) fn ground_at(&self, moments: [f64; 2]) -> [Ground; 2] {
        let today = self.local_day(moments[0]) as f64;
        let remembered = (today - REPLAY_DAYS) * SECONDS_PER_DAY - self.offset_seconds;
        // Worlds begin on dry ground at time zero. Start on the same half-hour grid.
        let mut from = remembered.max(0.0);
        let mut timeline = Timeline::at(self, from);
        let mut known = Ground::default();
        moments.map(|at| {
            while from + STEP_SECONDS <= at {
                self.settle(&mut timeline, &mut known, from, STEP_SECONDS);
                from += STEP_SECONDS;
            }
            let mut ground = known;
            if from < at {
                self.settle(&mut timeline, &mut ground, from, at - from);
            }
            ground
        })
    }

    fn settle(&self, timeline: &mut Timeline<'_>, ground: &mut Ground, from: f64, seconds: f64) {
        let rules = self.ground;
        let air = timeline.air(from + seconds / 2.0);
        let hours = seconds / SECONDS_PER_HOUR;
        let melt = air.temperature.max(0.0) * rules.melt_centimetres_per_degree_hour
            + air.rain * rules.rain_melt_centimetres_per_hour;
        let thawing = melt > 0.0 && ground.snow > 0.0;
        ground.snow = (ground.snow + (air.snow * rules.snow_centimetres_per_hour - melt) * hours)
            .clamp(0.0, rules.maximum_snow_centimetres);
        // Meltwater soaks in like steady light rain.
        let water = air.rain.max(if thawing { 0.5 } else { 0.0 });
        let change = if water > 0.0 {
            water * hours * 60.0 / rules.soak_minutes
        } else if ground.snow > 0.0 {
            0.0
        } else {
            -hours / rules.dry_hours
        };
        ground.wet = (ground.wet + change).clamp(0.0, 1.0);
    }
}
