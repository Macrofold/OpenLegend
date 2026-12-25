//! Where and when lightning falls. Time is cut into equal periods; each holds at most one
//! flash, decided by the storm's strength at that flash's own moment.
use super::{
    Climate, SECONDS_PER_DAY,
    timeline::{Roll, Timeline, roll},
};
use crate::geometry::GeometryMap;
use crate::state::Point;
use std::ops::Range;

#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) enum FlashPlace {
    /// Beyond the world: light and thunder only.
    Distant { bearing: f64, metres: f64 },
    /// The foot of a real tree or tall landmark, and its height.
    Strike { position: Point, height: f64 },
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct Flash {
    /// Which period it belongs to; one world never repeats it.
    pub(crate) period: u64,
    pub(crate) at: f64,
    /// 0.5 to 1: how bright and loud.
    pub(crate) power: f64,
    pub(crate) place: FlashPlace,
}

impl Climate {
    fn period_of(&self, at: f64) -> u64 {
        (at.max(0.0) / self.lightning.period_seconds) as u64
    }

    fn flash_in(
        &self,
        timeline: &mut Timeline<'_>,
        period: u64,
        within: Range<f64>,
        map: &GeometryMap,
    ) -> Option<Flash> {
        let rules = &self.lightning;
        let chance = |purpose| roll(self.seed, purpose, period);
        let at = (period as f64 + chance(Roll::FlashMoment)) * rules.period_seconds;
        // Choosing a target reads all scenery, so first ask whether anyone wants this flash.
        if at <= within.start || at > within.end {
            return None;
        }
        let storm = timeline.air(at).storm;
        if chance(Roll::FlashChance) >= storm * rules.chance {
            return None;
        }
        // A strike without time for its warning stays a distant flash.
        let strikes = storm >= rules.strikes_from
            && at >= rules.warning_seconds
            && chance(Roll::StrikeChance) < rules.strike_share;
        let target = strikes
            .then(|| self.strike_target(chance(Roll::StrikeTarget), map))
            .flatten();
        let place = target.unwrap_or_else(|| {
            // Flashes gather closer as the storm builds overhead.
            let span = rules.distant_metres.farthest - rules.distant_metres.nearest;
            let near = storm * chance(Roll::FlashDistance);
            FlashPlace::Distant {
                bearing: 360.0 * chance(Roll::FlashBearing),
                metres: rules.distant_metres.farthest - span * near,
            }
        });
        Some(Flash {
            period,
            at,
            power: 0.5 + 0.5 * chance(Roll::FlashPower),
            place,
        })
    }

    /// Choose among standing scenery only. Anything built or felled during play could
    /// otherwise move a strike whose warning has already been given.
    fn strike_target(&self, pick: f64, map: &GeometryMap) -> Option<FlashPlace> {
        let targets = &self.lightning.targets;
        let candidates = || {
            map.spatial.scenery.iter().flatten().filter(|scenery| {
                scenery.height >= targets.minimum_metres
                    && targets.appearances.contains(&scenery.appearance)
            })
        };
        let lowest = candidates()
            .map(|scenery| scenery.position.y)
            .fold(f64::INFINITY, f64::min);
        // Squaring the reach above the lowest ground makes the tallest clearly likelier.
        let weight = |position: Point, height: f64| (position.y - lowest + height).powi(2);
        let total: f64 = candidates()
            .map(|scenery| weight(scenery.position, scenery.height))
            .sum();
        let mut left = pick * total;
        let mut chosen = None;
        for scenery in candidates() {
            chosen = Some(scenery);
            left -= weight(scenery.position, scenery.height);
            if left < 0.0 {
                break;
            }
        }
        chosen.map(|scenery| FlashPlace::Strike {
            position: scenery.position,
            height: scenery.height,
        })
    }

    /// Every flash with `from < at <= to`, in order.
    pub(crate) fn flashes(&self, from: f64, to: f64, map: &GeometryMap) -> Vec<Flash> {
        let mut found = Vec::new();
        if to < 0.0 || from >= to {
            return found;
        }
        let mut timeline = Timeline::at(self, from);
        let mut period = self.period_of(from);
        let mut stormy_day = None;
        while period <= self.period_of(to) {
            // A period can straddle midnight, so either day's storm keeps it.
            let start = period as f64 * self.lightning.period_seconds + self.offset_seconds;
            let day = (start / SECONDS_PER_DAY).floor() as i64;
            if stormy_day.is_none_or(|(known, _)| known != day) {
                stormy_day = Some((day, self.storms_on(day) || self.storms_on(day + 1)));
            }
            if stormy_day.is_some_and(|(_, stormy)| stormy) {
                found.extend(self.flash_in(&mut timeline, period, from..to, map));
            }
            period += 1;
        }
        found
    }

    /// Strikes on real places with `from < at <= to`.
    pub(crate) fn strikes(
        &self,
        from: f64,
        to: f64,
        map: &GeometryMap,
    ) -> impl Iterator<Item = Flash> + use<> {
        self.flashes(from, to, map)
            .into_iter()
            .filter(|flash| matches!(flash.place, FlashPlace::Strike { .. }))
    }

    /// The first strike or start of a strike's warning with `at < edge < before`.
    pub(super) fn strike_edge_before(
        &self,
        at: f64,
        before: f64,
        map: &GeometryMap,
    ) -> Option<f64> {
        let warning = self.lightning.warning_seconds;
        self.strikes(at, before + warning, map)
            .flat_map(|flash| [flash.at - warning, flash.at])
            .filter(|edge| at < *edge && *edge < before)
            .min_by(f64::total_cmp)
    }
}
