//! A privately adopted occasion and its derived reminder share the actor's
//! existing review owner. The time supplies no action, place, or agreement.
use crate::values::is_safe_record_id;
use crate::{
    execution::{CoreMutation, ExecutionError, PhysicalChange},
    host::retained_size::HeapBytes,
    simulation::SimulationState,
    state::{Entity, FundedGoal, SurfacePoint},
};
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

/// Keep the supported foot, never the transient place alias. A digest lets
/// the saved reminder stay fixed-size without retaining map or memory data.
fn destination(point: &SurfacePoint) -> [u8; 32] {
    use sha2::{Digest, Sha256};
    let mut digest = Sha256::new();
    for coordinate in [point.x, point.y, point.z] {
        digest.update(if coordinate == 0. { 0_f64 } else { coordinate }.to_le_bytes());
    }
    digest.update(point.surface_id.as_bytes());
    digest.finalize().into()
}

#[derive(Clone, Copy, Debug)]
pub(crate) struct WalkLead {
    point: [u8; 32],
    pub(crate) seconds: f64,
}
impl WalkLead {
    pub(crate) fn new(point: &SurfacePoint, seconds: f64) -> Self {
        Self {
            point: destination(point),
            seconds,
        }
    }
}

/// One remaining-path scan per changed trip or NPC read. A blocked passage,
/// outstanding decision or pending route has no known arrival time.
pub(crate) fn trip<'a>(
    state: &SimulationState,
    entity: &'a Entity,
) -> Option<(&'a SurfacePoint, Option<f64>)> {
    let action = entity.actor.as_ref()?.action.as_ref()?;
    let goal = action.destination.as_ref()?.physical();
    let estimate = || {
        if action.stage != "approaching"
            || action.navigation.is_some()
            || action.review_route.is_some()
            || action.route_choice.is_some()
            || action.ground_wait_since().is_some()
            || action.path.last() != Some(goal)
        {
            return None;
        }
        let pace = state
            .installed
            .movement_speed_at(entity, state.physical.header.sim_time)
            .ok()?;
        let from = entity.supported_position()?;
        let seconds = state
            .installed
            .geometry
            .travel
            .path(&from, &action.path)
            .seconds
            / pace;
        (seconds.is_finite() && seconds >= 0.).then_some(seconds)
    };
    Some((goal, estimate()))
}

#[derive(Clone, Copy, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
enum LeadSource {
    NoLead,
    Explicit,
    Walk([u8; 32]),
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
    lead_source: LeadSource,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) default_at: Option<f64>,
}

impl AdoptedTiming {
    pub(crate) fn valid(&self) -> bool {
        self.target_at.is_finite()
            && self.target_at >= 0.0
            && self
                .target_through
                .is_none_or(|through| through.is_finite() && through >= self.target_at)
            && self.lead_seconds.is_finite()
            && self.lead_seconds >= 0.0
            && self.default_at.is_none_or(|at| at.is_finite() && at >= 0.0)
    }

    pub(crate) fn resolve(
        state: &SimulationState,
        actor: &str,
        decision_at: f64,
        input: &TimingInput,
        offered_at: Option<(f64, f64)>,
        offered_lead: Option<WalkLead>,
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
        let (lead_seconds, lead_source) = match (input.lead_seconds, offered_lead) {
            (Some(seconds), _) => (seconds, LeadSource::Explicit),
            (None, Some(walk)) => (walk.seconds, LeadSource::Walk(walk.point)),
            (None, None) => (0., LeadSource::NoLead),
        };
        let default_at = Self::rounded(
            state,
            state.physical.entities.get(actor)?,
            target_at - lead_seconds,
        );
        let timing = Self {
            target_at,
            target_through,
            lead_seconds,
            lead_source,
            default_at,
        };
        timing.valid().then_some(timing)
    }

    fn rounded(state: &SimulationState, entity: &Entity, latest: f64) -> Option<f64> {
        state
            .installed
            .time_rules
            .personal_clock_seconds(entity)
            .map(|width| {
                let offset = state.installed.status_policy.clock_offset_hours * 3600.0;
                let estimated = if width > 0.0 {
                    ((latest + offset) / width).floor() * width - offset
                } else {
                    latest
                };
                estimated.max(state.physical.header.sim_time)
            })
    }

    fn adjusted(
        mut self,
        state: &SimulationState,
        entity: &Entity,
        walk: WalkLead,
    ) -> Option<Self> {
        if self.lead_source != LeadSource::Walk(walk.point)
            || self.lead_seconds == walk.seconds
            || self.default_at? <= state.physical.header.sim_time
        {
            return None;
        }
        self.lead_seconds = walk.seconds;
        self.default_at = Some(Self::rounded(state, entity, self.target_at - walk.seconds)?);
        self.valid().then_some(self)
    }
}

pub(crate) struct Appointment {
    early: f64,
    late: f64,
    start: f64,
    width: f64,
}

impl Appointment {
    /// Next personal clock reading at which this estimate can change class.
    /// A reminder can wake once at the transition without polling each tick.
    pub(crate) fn arrival(&self, seconds: f64) -> (&'static str, Option<f64>) {
        let (outcome, margin) = if seconds <= self.early {
            ("onTime", self.early - seconds)
        } else if seconds <= self.late {
            ("uncertain", self.late - seconds)
        } else {
            return ("late", None);
        };
        let next = if self.width > 0. {
            self.start + ((margin / self.width).floor() + 1.) * self.width
        } else {
            // Advance the arrival instant, whose precision can be much
            // coarser than the current clock near the start of the world.
            (self.start + margin + seconds).next_up() - seconds
        };
        (outcome, next.is_finite().then_some(next))
    }
}

/// The next private occasion actually bound to this destination. Only
/// inspect active goals and supported personal reviews. Return the possible
/// remaining interval at the traveler's clock precision, never a world time.
pub(crate) fn appointment(
    state: &SimulationState,
    entity: &Entity,
    point: &SurfacePoint,
) -> Option<Appointment> {
    let actor = entity.actor.as_ref()?;
    if actor.controller != "npc"
        || (actor.thought_reviews.is_empty() && actor.agency.goals.is_empty())
    {
        return None;
    }
    let width = state.installed.time_rules.personal_clock_seconds(entity)?;
    let offset = state.installed.status_policy.clock_offset_hours * 3600.;
    let now = state.physical.header.sim_time;
    let start = if width > 0. {
        ((now + offset) / width).floor() * width - offset
    } else {
        now
    };
    let binding = LeadSource::Walk(destination(point));
    let goals = state
        .physical
        .entities
        .goal_reader(&entity.id)
        .into_iter()
        .flat_map(|reader| reader.active())
        .filter_map(|g| g.timing);
    let cue = goals
        .chain(
            actor
                .thought_reviews
                .iter()
                .filter_map(|r| r.supported_timing(state, &entity.id)),
        )
        .filter(|t| t.lead_source == binding && t.target_through.unwrap_or(t.target_at) >= start)
        .min_by(|a, b| a.target_at.total_cmp(&b.target_at))?;
    Some(Appointment {
        early: cue.target_at - start - width,
        late: cue.target_through.unwrap_or(cue.target_at) - start,
        start,
        width,
    })
}

/// Run alongside the existing change cursor. Never scan other actors or
/// move a fired reminder, an explicit lead or an independently timed review.
pub(crate) fn refresh_trips(
    core: &mut CoreMutation<'_>,
    cursor: crate::execution::PhysicalChangeCursor,
) -> Result<(), ExecutionError> {
    let budget = core.journal.byte_budget().clone();
    let changes = core.journal.physical.changes_since(cursor)?;
    let mut dirty = Vec::new();
    let mut storage = budget.reserve(0)?;
    for change in changes {
        let actor = match change {
            PhysicalChange::Behavior {
                entity_id,
                outward_change: true,
            }
            | PhysicalChange::Navigation { entity_id }
            | PhysicalChange::GroundDeadline { entity_id } => entity_id,
            _ => continue,
        };
        let Some(body) = core
            .state
            .physical
            .entities
            .get(actor)
            .and_then(|e| e.actor.as_ref())
        else {
            continue;
        };
        if body.controller != "npc"
            || body.action.as_ref().is_none_or(|a| a.destination.is_none())
            || (body.thought_reviews.is_empty() && body.agency.goals.is_empty())
        {
            continue;
        }
        storage.resize(storage.bytes() + 2 * size_of::<String>() + actor.len())?;
        dirty.push(actor.clone());
    }
    dirty.sort_unstable();
    dirty.dedup();
    for actor in dirty {
        let entity = core
            .state
            .physical
            .entities
            .get(&actor)
            .ok_or(ExecutionError::MissingActor)?;
        let person = entity.actor.as_ref().ok_or(ExecutionError::MissingActor)?;
        let derived = |t: Option<AdoptedTiming>| {
            t.is_some_and(|t| {
                matches!(t.lead_source, LeadSource::Walk(_)) && t.default_at.is_some()
            })
        };
        let active = core.state.physical.entities.goal_reader(&actor);
        if !person.thought_reviews.iter().any(|r| derived(r.timing))
            && !active.is_some_and(|reader| reader.active().any(|g| derived(g.timing)))
        {
            continue;
        }
        let Some((goal, Some(seconds))) = trip(core.state, entity) else {
            continue;
        };
        let walk = WalkLead::new(goal, seconds);
        let mut updated = None;
        for (index, cue) in person.thought_reviews.iter().enumerate() {
            let Some(timing) = cue
                .supported_timing(core.state, &actor)
                .and_then(|t| t.adjusted(core.state, entity, walk))
            else {
                continue;
            };
            if updated.is_none() {
                storage.resize(
                    storage.bytes()
                        + person
                            .thought_reviews
                            .heap_bytes()
                            .ok_or(ExecutionError::Capacity)?,
                )?;
                updated = Some(person.thought_reviews.clone());
            }
            if let Some(rows) = &mut updated {
                rows[index].timing = Some(timing);
            }
        }
        let mut goals = Vec::new();
        for goal in active.into_iter().flat_map(|reader| reader.active()) {
            if goal.deferred_review.is_some() {
                continue;
            }
            let Some(timing) = goal
                .timing
                .and_then(|t| t.adjusted(core.state, entity, walk))
            else {
                continue;
            };
            storage.resize(storage.bytes() + 2 * size_of::<(usize, FundedGoal)>())?;
            let custody = budget.reserve(goal.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
            let mut next = goal.clone();
            next.timing = Some(timing);
            let index = active
                .and_then(|reader| reader.position(&goal.id))
                .ok_or(ExecutionError::Invariant)?;
            goals.push((index, FundedGoal::new(next, custody, &budget)?));
        }
        if let Some(rows) = updated {
            core.physical().set_thought_reviews(&actor, rows)?;
        }
        for (index, goal) in goals {
            core.physical()
                .change_funded_goal(&actor, index, goal, &budget)?;
        }
    }
    Ok(())
}

/// A single delayed opportunity on an unchanged recurrence. Keep the
/// replaced occurrence suppressed even if its new delay loses support.
#[derive(Clone, Copy, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct DeferredReview {
    pub(crate) replaces_at: f64,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) at: Option<f64>,
}

impl DeferredReview {
    pub(crate) fn valid(self, first: f64, every: f64, now: f64) -> bool {
        (0.0..=now).contains(&self.replaces_at)
            && self
                .at
                .is_none_or(|at| at.is_finite() && at > self.replaces_at)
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
    let (mut due, mut next) = first.map_or((None, None), |at| {
        crate::time::review_occurrence(at, every, now)
    });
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
