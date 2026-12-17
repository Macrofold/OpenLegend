//! Short, controller-only playback of its own accepted destination.
use super::SceneError;
use crate::world_input::WalkRef;
use openlegend_simulation::{
    capture::PlayerSelfFacts,
    host::{ByteBudget, ByteReservation},
    spatial::{distance, interpolate},
    state::SurfacePoint,
};
use serde::Serialize;

#[derive(Serialize, PartialEq)]
#[serde(rename_all = "camelCase")]
pub(super) struct WalkRoute {
    action_id: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    walk: Option<WalkRef>,
    max_slope: f64,
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    follow_from_anchor: bool,
    legs: Vec<Leg>,
    #[serde(skip_serializing_if = "Option::is_none")]
    hold: Option<&'static str>,
    revision: u64,
    #[serde(skip_serializing_if = "Option::is_none")]
    seconds: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    exposure_seconds: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    exposure_label: Option<String>,
    can_compare: bool,
    required: bool,
    avoid: bool,
    uncertain: bool,
}

#[derive(Serialize, PartialEq)]
#[serde(rename_all = "camelCase")]
struct Leg {
    to: SurfacePoint,
    game_seconds: f64,
}

pub(super) struct PreparedWalk {
    pub(super) route: WalkRoute,
    _custody: ByteReservation,
}

// Bound disclosure to the existing confirmed-walk continuity window. Eight
// points cover several turns (a support boundary can use two coincident feet).
const PREVIEW_SECONDS: f64 = 0.6;
const MAX_POINTS: usize = 8;

/// Copy just the nearby prefix of the accepted route under the same world cut
/// as the pose. Input authority is separate from permission to draw the path.
/// The retained view owns the point storage until its last reader is dropped.
pub(super) fn prepare(
    facts: &PlayerSelfFacts<'_>,
    walk: Option<WalkRef>,
    game_seconds_per_second: f64,
    budget: &ByteBudget,
) -> Result<Option<PreparedWalk>, SceneError> {
    let Some(trip) = facts.walk_playback() else {
        return Ok(None);
    };
    let path = trip.path;
    let prefix = &path[..path.len().min(MAX_POINTS)];
    let mut surface = facts.support_surface_id.ok_or(SceneError::Capture)?;
    let max_id = prefix
        .iter()
        .map(|p| p.surface_id.len())
        .fold(surface.len(), usize::max);
    let bytes = size_of::<Leg>()
        .checked_add(max_id)
        .and_then(|n| n.checked_mul(MAX_POINTS))
        .and_then(|n| n.checked_add(trip.action_id.len()))
        .and_then(|n| n.checked_add(trip.exposure_label.map_or(0, str::len)))
        .ok_or(SceneError::Capacity)?;
    let custody = budget.reserve(bytes)?;
    let mut legs = Vec::with_capacity(MAX_POINTS);
    let mut from = facts.position;
    let mut remaining = game_seconds_per_second * PREVIEW_SECONDS;
    let grid = facts.travel_grid();
    let mut reached = 0;
    for next in prefix {
        if legs.len() == MAX_POINTS {
            break;
        }
        let to = next.point();
        let length = distance(from, to);
        if length == 0. {
            if surface != next.surface_id {
                legs.push(Leg {
                    to: next.clone(),
                    game_seconds: 0.,
                });
            }
        } else {
            if remaining <= 0. {
                break;
            }
            // Never walk an unbounded leg to find a short prefix. Committed
            // geometry and pace are evaluated together, in departure order.
            let reach = length.min(remaining * trip.speed * grid.max_factor());
            let end = if reach < length {
                interpolate(from, to, reach / length)
            } else {
                to
            };
            let complete = grid.visit(surface, from, end, |lo, hi, footing| {
                if legs.len() == MAX_POINTS || remaining <= 0. {
                    return false;
                }
                let duration = (hi - lo) * reach / (trip.speed * footing.factor);
                let seconds = duration.min(remaining);
                let clipped = seconds < duration;
                let foot = if !clipped && hi == 1. && reach == length {
                    next.clone()
                } else {
                    let at = if clipped {
                        lo + (hi - lo) * seconds / duration
                    } else {
                        hi
                    };
                    let p = interpolate(from, end, at);
                    SurfacePoint {
                        x: p.x,
                        y: p.y,
                        z: p.z,
                        surface_id: surface.to_owned(),
                    }
                };
                // A sub-ulp remainder at a terrain boundary can price a
                // positive duration while interpolating to the previous foot.
                // Unreal accepts only instantaneous support changes there.
                let previous = legs.last().map_or(from, |leg| leg.to.point());
                if foot.point() != previous || foot.surface_id != surface {
                    legs.push(Leg {
                        game_seconds: if foot.point() == previous { 0. } else { seconds },
                        to: foot,
                    });
                }
                remaining -= seconds;
                !clipped
            });
            if !complete || reach < length {
                break;
            }
        }
        reached += 1;
        from = to;
        surface = &next.surface_id;
    }
    Ok(Some(PreparedWalk {
        route: WalkRoute {
            action_id: trip.action_id.to_owned(),
            revision: trip.revision,
            seconds: trip.seconds,
            exposure_seconds: trip.exposure_seconds,
            exposure_label: trip.exposure_label.map(str::to_owned),
            can_compare: trip.can_compare,
            required: trip.required,
            avoid: trip.avoid,
            uncertain: trip.uncertain,
            walk,
            max_slope: facts.body_profile.max_slope,
            follow_from_anchor: trip.anchored && !legs.is_empty(),
            legs,
            hold: trip.hold.filter(|_| reached == path.len()),
        },
        _custody: custody,
    }))
}
