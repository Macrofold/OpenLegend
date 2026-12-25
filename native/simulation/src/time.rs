//! One ordered native advance lane. Participant membership is preparation over
//! canonical components; it contains no cloned world or new mutation authority.
pub(crate) mod local_clock;
mod participants;
pub(crate) use participants::{NativeParticipants, ParticipantPreparation};
mod travel;
use travel::MotionTravelBounds;
mod prediction;
mod projectiles;
pub(crate) use prediction::MechanicalForecast;
mod flight;
mod motion;
pub(crate) use motion::{next_animal_review, private_motion_seconds};
mod actions;
pub(crate) use actions::SliceActions;
mod endpoint;
mod gifts;
mod scenery;
pub(crate) use endpoint::{EndpointAnswer, EndpointCursor, EndpointStep};
mod input;
mod movement;
pub(crate) mod witness_motion;
pub(crate) use input::{can_steer, steering_eligibility, SteeringEligibility};
pub use input::{AdmittedWorldInput, Direction, ReleaseInput, SteeringInput, SteeringWait};
pub(crate) use movement::MotionSliceCursor;
mod advance;
mod navigation;
pub(crate) use navigation::{
    PendingActionNavigation, PreparedActionNavigation, action_navigation_pending, action_route_origin_current,
};
mod reconcile;
mod sensing;
pub(crate) use advance::{
    AcceptedAdvanceContinuation, AdvanceAnswer, AdvanceContinuation, AdvanceCursor, AdvanceError,
    AdvanceStep, CompletedAdvance,
};

/// Latest elapsed occurrence and the next future boundary on a selected game
/// clock cadence. Resume at the latest occurrence without replaying old turns.
pub(crate) fn review_occurrence(first: f64, every: Option<f64>, now: f64) -> (Option<f64>, Option<f64>) {
    if now < first {
        return (None, Some(first));
    }
    let Some(every) = every else { return (Some(first), None) };
    let periods = ((now - first) / every).floor();
    if !periods.is_finite() {
        return (Some(first), None);
    }
    let boundary = |index| first + index * every;
    let mut due = boundary(periods);
    let mut next = boundary(periods + 1.0);
    if due > now && periods > 0.0 {
        next = due;
        due = boundary(periods - 1.0);
    } else if next <= now {
        due = next;
        next = boundary(periods + 2.0);
    }
    (Some(due).filter(|at| at.is_finite() && *at <= now),
     Some(next).filter(|at| at.is_finite() && *at > now))
}
