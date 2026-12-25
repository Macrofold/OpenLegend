//! The stretch of weather a player is shown. Conditions change evenly between its two
//! ends, so the client plays it from its own displayed clock and hears from the server
//! again only when the next stretch begins.
use super::{Air, Climate, FlashPlace, SECONDS_PER_HOUR, ground::Ground, ground::STEP_SECONDS};
use crate::geometry::GeometryMap;
use crate::state::Point;
use serde::{Serialize, Serializer};
use std::sync::{Arc, PoisonError};

fn thousandths<S: Serializer>(value: &f64, serializer: S) -> Result<S::Ok, S::Error> {
    serializer.serialize_f64((value * 1000.0).round() / 1000.0)
}

/// Every condition at one game time.
#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct Moment {
    at: f64,
    #[serde(serialize_with = "thousandths")]
    cloud: f64,
    #[serde(serialize_with = "thousandths")]
    rain: f64,
    #[serde(serialize_with = "thousandths")]
    snow: f64,
    #[serde(serialize_with = "thousandths")]
    temperature: f64,
    #[serde(serialize_with = "thousandths")]
    wind: f64,
    #[serde(serialize_with = "thousandths")]
    wind_from: f64,
    #[serde(serialize_with = "thousandths")]
    gust: f64,
    #[serde(serialize_with = "thousandths")]
    fog: f64,
    #[serde(serialize_with = "thousandths")]
    storm: f64,
    /// Share of clear-air sight left, so the picture hides what the server hides.
    #[serde(serialize_with = "thousandths")]
    sight: f64,
    #[serde(serialize_with = "thousandths")]
    ground_wet: f64,
    #[serde(serialize_with = "thousandths")]
    snow_centimetres: f64,
}

impl Moment {
    fn new(at: f64, air: Air, sight: f64, ground: Ground) -> Self {
        Self {
            at,
            cloud: air.cloud,
            rain: air.rain,
            snow: air.snow,
            temperature: air.temperature,
            wind: air.wind,
            wind_from: air.wind_from,
            gust: air.gust,
            fog: air.fog,
            storm: air.storm,
            sight,
            ground_wet: ground.wet,
            snow_centimetres: ground.snow,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(
    rename_all = "camelCase",
    rename_all_fields = "camelCase",
    tag = "kind"
)]
enum LightningView {
    Distant {
        id: u64,
        at: f64,
        power: f64,
        /// Compass degrees from the viewer; far enough away that everyone may share it.
        bearing: f64,
        metres: f64,
    },
    Strike {
        id: u64,
        at: f64,
        warns_at: f64,
        power: f64,
        x: f64,
        y: f64,
        z: f64,
        height: f64,
    },
}

#[derive(Clone, Debug, PartialEq, Serialize)]
struct Scorch {
    id: u64,
    at: f64,
    /// When it has faded away.
    until: f64,
    x: f64,
    y: f64,
    z: f64,
}

#[derive(Debug, PartialEq, Serialize)]
pub struct WeatherSpan {
    from: Moment,
    to: Moment,
    /// Flashes of this stretch and any strike already giving its warning.
    lightning: Vec<LightningView>,
    scorches: Vec<Scorch>,
}

impl WeatherSpan {
    /// The foot of each target whose warning is running.
    pub(crate) fn about_to_strike(&self, now: f64) -> impl Iterator<Item = Point> + '_ {
        self.lightning.iter().filter_map(move |flash| match *flash {
            LightningView::Strike {
                at,
                warns_at,
                x,
                y,
                z,
                ..
            } if (warns_at..at).contains(&now) => Some(Point { x, y, z }),
            _ => None,
        })
    }
}

impl Climate {
    fn span(&self, at: f64, map: &GeometryMap) -> WeatherSpan {
        let (air, seconds) = self.air_at(at);
        let step = ((at / STEP_SECONDS).floor() + 1.0) * STEP_SECONDS;
        let end = (at + seconds).min(step);
        // A client's displayed clock runs slightly behind the server's, so keep the flashes
        // it may still be about to show.
        let lightning = self
            .flashes(
                at - self.lightning.period_seconds,
                end + self.lightning.warning_seconds,
                map,
            )
            .into_iter()
            .map(|flash| match flash.place {
                FlashPlace::Distant { bearing, metres } => LightningView::Distant {
                    id: flash.period,
                    at: flash.at,
                    power: flash.power,
                    bearing,
                    metres,
                },
                FlashPlace::Strike { position, height } => LightningView::Strike {
                    id: flash.period,
                    at: flash.at,
                    warns_at: flash.at - self.lightning.warning_seconds,
                    power: flash.power,
                    x: position.x,
                    y: position.y,
                    z: position.z,
                    height,
                },
            })
            .collect();
        let lasts = self.lightning.scorch_hours * SECONDS_PER_HOUR;
        let scorches = self
            .strikes(end - lasts, end, map)
            .filter_map(|flash| match flash.place {
                FlashPlace::Strike { position, .. } => Some(Scorch {
                    id: flash.period,
                    at: flash.at,
                    until: flash.at + lasts,
                    x: position.x,
                    y: position.y,
                    z: position.z,
                }),
                FlashPlace::Distant { .. } => None,
            })
            .collect();
        let moment = |at, air, ground| Moment::new(at, air, self.sight_through(&air), ground);
        let [ground, later_ground] = self.ground_at([at, end]);
        WeatherSpan {
            from: moment(at, air, ground),
            to: moment(end, self.air_at(end).0, later_ground),
            lightning,
            scorches,
        }
    }

    /// One shared stretch for every viewer. Working out the ground replays up to 30 days of
    /// weather, so it runs once per stretch rather than once per player and frame.
    pub(crate) fn shown(&self, at: f64, map: &GeometryMap) -> Arc<WeatherSpan> {
        let mut shown = self.shown.lock().unwrap_or_else(PoisonError::into_inner);
        if let Some(span) = shown
            .as_ref()
            .filter(|span| (span.from.at..span.to.at).contains(&at))
        {
            return Arc::clone(span);
        }
        let span = Arc::new(self.span(at, map));
        *shown = Some(Arc::clone(&span));
        span
    }
}
