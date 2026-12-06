//! A privately adopted occasion and its derived reminder share the actor's
//! existing review owner. The time supplies no action, place, or agreement.
use crate::simulation::SimulationState;
use crate::values::is_safe_record_id;
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct TimingInput {
    pub source: Option<String>,
    pub after_seconds: Option<f64>,
    pub lead_seconds: Option<f64>,
    pub destination: Option<String>,
}

impl TimingInput {
    pub(crate) fn valid(&self) -> bool {
        let duration = |value: f64| value.is_finite() && value >= 0.0;
        self.source.as_deref().is_some_and(is_safe_record_id) != self.after_seconds.is_some()
            && self.source.as_deref().is_none_or(is_safe_record_id)
            && self.after_seconds.is_none_or(duration)
            && self.lead_seconds.is_none_or(duration)
            && self.destination.as_deref().is_none_or(is_safe_record_id)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct AdoptedTiming {
    pub(crate) target_at: f64,
    /// Latest possible time from a received clock reading. Actor-authored
    /// delays have no received reading and keep their anchor private.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) target_through: Option<f64>,
    pub(crate) lead_seconds: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) default_at: Option<f64>,
}

impl AdoptedTiming {
    pub(crate) fn valid(&self) -> bool {
        self.target_at.is_finite() && self.target_at >= 0.0
            && self.target_through.is_none_or(|through| through.is_finite() && through >= self.target_at)
            && self.lead_seconds.is_finite() && self.lead_seconds >= 0.0
            && self.default_at.is_none_or(|at| at.is_finite() && at >= 0.0)
    }

    pub(crate) fn resolve(
        state: &SimulationState,
        actor: &str,
        decision_at: f64,
        input: &TimingInput,
        offered_at: Option<(f64, f64)>,
        offered_lead: Option<f64>,
    ) -> Option<Self> {
        if !input.valid() {
            return None;
        }
        let (target_at, target_through) = if let Some(delay) = input.after_seconds {
            (decision_at + delay, None)
        } else {
            let (at, through) = offered_at?;
            (at, Some(through))
        };
        let lead_seconds = input.lead_seconds.or(offered_lead).unwrap_or(0.0);
        let entity = state.physical.entities.get(actor)?;
        let latest = target_at - lead_seconds;
        let default_at = state.installed.time_rules.personal_clock_seconds(entity).map(|width| {
            let offset = state.installed.status_policy.clock_offset_hours * 3600.0;
            let estimated = if width > 0.0 {
                ((latest + offset) / width).floor() * width - offset
            } else {
                latest
            };
            estimated.max(state.physical.header.sim_time)
        });
        let timing = Self { target_at, target_through, lead_seconds, default_at };
        timing.valid().then_some(timing)
    }
}

/// A single delayed opportunity on an unchanged recurrence. Keep the
/// replaced occurrence suppressed even if its new delay loses support.
#[derive(Clone, Copy, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct DeferredReview {
    pub(crate) replaces_at: f64,
    #[serde(default, deserialize_with = "crate::values::deserialize_present_option", skip_serializing_if = "Option::is_none")]
    pub(crate) at: Option<f64>,
}

impl DeferredReview {
    pub(crate) fn valid(self, first: f64, every: f64, now: f64) -> bool {
        (0.0..=now).contains(&self.replaces_at)
            && self.at.is_none_or(|at| at.is_finite() && at > self.replaces_at)
            && crate::time::review_occurrence(first, Some(every), self.replaces_at).0
                == Some(self.replaces_at)
    }
}

/// Reduce a deliberate review and its last-chance fallback to the latest due
/// occurrence and the next useful boundary. Crossing multiple elapsed
/// opportunities never replays the character's missed choices.
pub(crate) fn occurrences(
    first: Option<f64>,
    every: Option<f64>,
    fallback: Option<f64>,
    now: f64,
) -> (Option<f64>, Option<f64>) {
    review_with_deferral(first, every, fallback, None, now)
}

/// Apply an optional replacement to the same scheduler's occurrence scan.
pub(crate) fn review_with_deferral(
    first: Option<f64>,
    every: Option<f64>,
    fallback: Option<f64>,
    deferred: Option<DeferredReview>,
    now: f64,
) -> (Option<f64>, Option<f64>) {
    let (mut due, mut next) = first.map_or((None, None), |at| crate::time::review_occurrence(at, every, now));
    if let Some(replaced) = deferred.map(|cue| cue.replaces_at) {
        due = due.filter(|at| *at != replaced);
        if next == Some(replaced) {
            next = first.and_then(|at| crate::time::review_occurrence(at, every, replaced).1);
        }
    }
    for at in fallback.into_iter().chain(deferred.and_then(|cue| cue.at)) {
        if at <= now {
            due = Some(due.map_or(at, |prior| prior.max(at)));
        } else {
            next = Some(next.map_or(at, |prior| prior.min(at)));
        }
    }
    (due, next)
}
