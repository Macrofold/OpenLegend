//! The actor owns the goal rows in creation order. Derived indexes keep edits,
//! due reviews and context selection independent of the goal history's length.
use super::*;
use crate::execution::ExecutionError;
use crate::host::retained_size::{HeapBytes, heap_sum, tree_node_bound};
use crate::host::{ByteBudget, ByteReservation, ResidentReservation};
use std::collections::BTreeSet;
use std::mem::size_of;

impl HeapBytes for Goal {
    fn heap_bytes(&self) -> Option<usize> {
        heap_sum([
            self.id.heap_bytes()?,
            self.objective.heap_bytes()?,
            self.details.heap_bytes()?,
            self.status.heap_bytes()?,
            self.parent_id.heap_bytes()?,
            self.author.heap_bytes()?,
            self.source_id.heap_bytes()?,
            self.completion.heap_bytes()?,
            self.support.heap_bytes()?,
            self.observed_cue.heap_bytes()?,
        ])
    }
}

impl Goal {
    pub fn intended_time(&self) -> Option<(f64, Option<f64>)> {
        self.timing.map(|timing| (timing.target_at, timing.target_through))
    }

    /// The explicit review, or the anchor of a recurring, adopted review.
    pub fn first_review_at(&self) -> Option<f64> {
        self.review_at.or_else(|| self.review_every_seconds.and(self.adopted_review_at()))
    }

    pub(crate) fn adopted_review_at(&self) -> Option<f64> {
        self.timing.and_then(|timing| timing.default_at)
    }

    pub fn deferred_review_at(&self) -> Option<f64> {
        (self.status == "active").then_some(self.deferred_review?.at).flatten()
    }

    pub(crate) fn latest_series_occurrence(&self, at: f64) -> Option<f64> {
        let first = self.first_review_at()?;
        let every = self.review_every_seconds?;
        crate::time::review_occurrence(first, Some(every), at).0
    }

    pub(crate) fn defer_occurrence(
        &self,
        reviewed_at: f64,
        at: f64,
    ) -> Option<crate::plans::review_timing::DeferredReview> {
        if self.status != "active" || !self.matches_timed_review(reviewed_at) {
            return None;
        }
        let replaces_at = self.latest_series_occurrence(reviewed_at)?;
        if replaces_at != reviewed_at && self.deferred_review_at() != Some(reviewed_at) {
            return None;
        }
        // A later delayed review coalesces with already elapsed natural times.
        // Postponing it again must not revive one after its mark is pruned.
        Some(crate::plans::review_timing::DeferredReview { replaces_at, at: Some(at) })
    }

    pub(crate) fn review_armed(&self) -> bool {
        self.status == "active" || self.status == "paused" && self.review_while_paused
    }

    pub fn matches_timed_review(&self, at: f64) -> bool {
        self.review_armed() && self.review_occurrence(at).0 == Some(at)
    }

    pub fn matches_observed_review(&self, key: &str) -> bool {
        self.status == "active"
            && self
                .observed_cue
                .as_ref()
                .is_some_and(|cue| cue.matches(key))
    }

    /// Latest elapsed occurrence and next future review, if this goal has a timer.
    pub(crate) fn review_occurrence(&self, now: f64) -> (Option<f64>, Option<f64>) {
        crate::plans::review_timing::review_with_deferral(
            self.first_review_at(), self.review_every_seconds, self.fallback_review(),
            self.deferred_review.filter(|_| self.status == "active"), now,
        )
    }

    pub(crate) fn fallback_review(&self) -> Option<f64> {
        let recurring_anchor = self.review_at.is_none() && self.review_every_seconds.is_some();
        (self.status == "active" && !recurring_anchor).then(|| self.adopted_review_at()).flatten()
    }
}

#[derive(Default)]
struct GoalIndexes {
    by_id: BTreeMap<String, usize>,
    active: BTreeSet<(Option<u64>, usize)>,
    paused: BTreeSet<(Option<u64>, usize)>,
    ended: BTreeSet<(Option<u64>, usize)>,
    reviews: BTreeSet<(u64, usize)>,
    repeating_reviews: BTreeSet<(u64, usize)>,
    encounter_cues: BTreeSet<usize>,
    condition_cues: BTreeMap<String, BTreeSet<usize>>,
    place_cues: BTreeMap<String, BTreeSet<usize>>,
    activity_cues: BTreeMap<String, BTreeSet<usize>>,
    observed_reviews: BTreeSet<usize>,
    children: BTreeMap<String, BTreeSet<usize>>,
}
#[derive(PartialEq)]
enum ArmedCue<'a> {
    Encounter,
    Condition(&'a str),
    Place(&'a str),
    Activity(&'a str),
}

impl GoalIndexes {
    fn observed(goal: &Goal) -> (Option<ArmedCue<'_>>, bool) {
        let Some(cue) = goal
            .observed_cue
            .as_ref()
            .filter(|_| goal.status == "active")
        else {
            return (None, false);
        };
        let armed = cue.armed().then(|| match &cue.binding {
            crate::plans::GoalCueBinding::Encounter { .. } => ArmedCue::Encounter,
            crate::plans::GoalCueBinding::Condition { condition_id, .. } => {
                ArmedCue::Condition(condition_id)
            }
            crate::plans::GoalCueBinding::Place { place_id, .. } => ArmedCue::Place(place_id),
            crate::plans::GoalCueBinding::Activity { selector, .. } => ArmedCue::Activity(selector.id()),
        });
        (armed, cue.has_match())
    }
    fn compare_observed(
        &mut self,
        prior: (Option<ArmedCue<'_>>, bool),
        next: (Option<ArmedCue<'_>>, bool),
        at: usize,
    ) {
        if prior.0 != next.0 {
            match prior.0 {
                Some(ArmedCue::Encounter) => {
                    self.encounter_cues.remove(&at);
                }
                Some(ArmedCue::Condition(id)) => {
                    Self::remove_signal(&mut self.condition_cues, id, at)
                }
                Some(ArmedCue::Place(id)) => Self::remove_signal(&mut self.place_cues, id, at),
                Some(ArmedCue::Activity(id)) => Self::remove_signal(&mut self.activity_cues, id, at),
                None => {}
            }
            match next.0 {
                Some(ArmedCue::Encounter) => {
                    self.encounter_cues.insert(at);
                }
                Some(ArmedCue::Condition(id)) => {
                    self.condition_cues
                        .entry(id.to_owned())
                        .or_default()
                        .insert(at);
                }
                Some(ArmedCue::Place(id)) => {
                    self.place_cues.entry(id.to_owned()).or_default().insert(at);
                }
                Some(ArmedCue::Activity(id)) => {
                    self.activity_cues.entry(id.to_owned()).or_default().insert(at);
                }
                None => {}
            }
        }
        if prior.1 != next.1 {
            if next.1 {
                self.observed_reviews.insert(at);
            } else {
                self.observed_reviews.remove(&at);
            }
        }
    }
    fn remove_signal(lane: &mut BTreeMap<String, BTreeSet<usize>>, id: &str, at: usize) {
        if let Some(members) = lane.get_mut(id) {
            members.remove(&at);
            if members.is_empty() {
                lane.remove(id);
            }
        }
    }

    fn reviews(goal: &Goal, index: usize) -> impl Iterator<Item = (bool, (u64, usize))> {
        let first = goal.first_review_at().filter(|_| goal.review_armed()).map(|at| {
            (
                goal.review_every_seconds.is_some(),
                (Self::time_key(at), index),
            )
        });
        let fallback = goal.fallback_review().map(|at| (false, (Self::time_key(at), index)));
        let deferred = goal.deferred_review_at().map(|at| (false, (Self::time_key(at), index)));
        first.into_iter().chain(fallback.filter(|fallback| Some(*fallback) != first))
            .chain(deferred.filter(|deferred| Some(*deferred) != first && Some(*deferred) != fallback))
    }
    fn time_key(at: f64) -> u64 {
        if at == 0.0 { 0 } else { at.to_bits() }
    }
    fn review_lane(&mut self, repeats: bool) -> &mut BTreeSet<(u64, usize)> {
        if repeats {
            &mut self.repeating_reviews
        } else {
            &mut self.reviews
        }
    }
    fn lane_key(goal: &Goal, at: usize) -> (Option<u64>, usize) {
        (
            (goal.status != "completed" && goal.status != "abandoned")
                .then_some(goal.details.as_ref().and_then(|details| details.importance))
                .flatten()
                .map(Self::time_key),
            at,
        )
    }
    fn lane(&mut self, status: &str) -> &mut BTreeSet<(Option<u64>, usize)> {
        match status {
            "active" => &mut self.active,
            "paused" => &mut self.paused,
            _ => &mut self.ended,
        }
    }
    fn insert(&mut self, goal: &Goal, at: usize) {
        self.by_id.insert(goal.id.clone(), at);
        self.lane(&goal.status).insert(Self::lane_key(goal, at));
        self.compare_observed((None, false), Self::observed(goal), at);
        for (repeats, review) in Self::reviews(goal, at) {
            self.review_lane(repeats).insert(review);
        }
        if let Some(parent) = &goal.parent_id {
            self.children.entry(parent.clone()).or_default().insert(at);
        }
    }
    fn remove_parent(&mut self, parent: &str, at: usize) {
        if let Some(children) = self.children.get_mut(parent) {
            children.remove(&at);
            if children.is_empty() {
                self.children.remove(parent);
            }
        }
    }
    fn replace(&mut self, before: &Goal, after: &Goal, at: usize) {
        let old_lane = Self::lane_key(before, at);
        let new_lane = Self::lane_key(after, at);
        if before.status != after.status || old_lane != new_lane {
            self.lane(&before.status).remove(&old_lane);
            self.lane(&after.status).insert(new_lane);
        }
        self.compare_observed(Self::observed(before), Self::observed(after), at);
        for (repeats, review) in Self::reviews(before, at)
            .filter(|prior| !Self::reviews(after, at).any(|next| *prior == next))
        {
            self.review_lane(repeats).remove(&review);
        }
        for (repeats, review) in Self::reviews(after, at)
            .filter(|next| !Self::reviews(before, at).any(|prior| *next == prior))
        {
            self.review_lane(repeats).insert(review);
        }
        if before.parent_id != after.parent_id {
            if let Some(parent) = &before.parent_id {
                self.remove_parent(parent, at);
            }
            if let Some(parent) = &after.parent_id {
                self.children.entry(parent.clone()).or_default().insert(at);
            }
        }
    }
    fn remove(&mut self, goal: &Goal, at: usize) {
        self.by_id.remove(&goal.id);
        self.lane(&goal.status).remove(&Self::lane_key(goal, at));
        self.compare_observed(Self::observed(goal), (None, false), at);
        for (repeats, review) in Self::reviews(goal, at) {
            self.review_lane(repeats).remove(&review);
        }
        if let Some(parent) = &goal.parent_id {
            self.remove_parent(parent, at);
        }
    }
}

#[derive(Clone, Copy)]
pub(crate) struct GoalRead<'a> {
    rows: &'a [Goal],
    index: &'a GoalIndexes,
    stamp: u64,
}
impl<'a> GoalRead<'a> {
    pub(crate) fn stamp(self) -> u64 {
        self.stamp
    }
    pub(crate) fn position(self, id: &str) -> Option<usize> {
        self.index.by_id.get(id).copied()
    }
    pub(crate) fn get(self, id: &str) -> Option<&'a Goal> {
        self.position(id).and_then(|at| self.rows.get(at))
    }
    pub(crate) fn active(self) -> impl Iterator<Item = &'a Goal> + Clone {
        self.index
            .active
            .iter()
            .rev()
            .map(move |&(_, at)| &self.rows[at])
    }
    pub(crate) fn paused(self) -> impl Iterator<Item = &'a Goal> {
        self.index
            .paused
            .iter()
            .rev()
            .map(move |&(_, at)| &self.rows[at])
    }
    pub(crate) fn ended(self) -> impl Iterator<Item = &'a Goal> {
        self.index
            .ended
            .iter()
            .rev()
            .map(move |&(_, at)| &self.rows[at])
    }
    /// One-time active reviews in game-time order. Consumers can stop at
    /// their horizon. Repeating reviews are read separately because their
    /// current occurrence can be later than their saved first occurrence.
    pub(crate) fn reviews(self) -> impl Iterator<Item = (f64, &'a Goal)> {
        self.index
            .reviews
            .iter()
            .map(move |&(time, at)| (f64::from_bits(time), &self.rows[at]))
    }
    pub(crate) fn repeating_reviews(self) -> impl Iterator<Item = &'a Goal> {
        self.index
            .repeating_reviews
            .iter()
            .map(move |&(_, at)| &self.rows[at])
    }
    /// The B-tree seeks past already elapsed one-time reviews. Only actually
    /// armed recurring goals have to compute a future time.
    pub(crate) fn next_review_after(self, now: f64) -> Option<f64> {
        use std::ops::Bound::{Excluded, Unbounded};
        let after = (GoalIndexes::time_key(now), usize::MAX);
        let one_time = self
            .index
            .reviews
            .range((Excluded(after), Unbounded))
            .next()
            .map(|&(at, _)| f64::from_bits(at));
        one_time
            .into_iter()
            .chain(
                self.repeating_reviews()
                    .filter_map(|goal| goal.review_occurrence(now).1),
            )
            .min_by(f64::total_cmp)
    }
    pub(crate) fn observed_reviews(self) -> impl Iterator<Item = &'a Goal> {
        self.index
            .observed_reviews
            .iter()
            .map(move |&at| &self.rows[at])
    }
    pub(crate) fn has_activity_cues(self) -> bool {
        !self.index.activity_cues.is_empty()
    }
    pub(crate) fn signal_cues(
        self,
        signal: crate::plans::GoalSignal<'_>,
        from: usize,
    ) -> impl Iterator<Item = (usize, &'a Goal)> {
        let lane = match signal {
            crate::plans::GoalSignal::Condition(id) => self.index.condition_cues.get(id),
            crate::plans::GoalSignal::Place(id) => self.index.place_cues.get(id),
            crate::plans::GoalSignal::ActivityAttempt(id) | crate::plans::GoalSignal::ActivityFamily(id) =>
                self.index.activity_cues.get(id),
        };
        lane.into_iter()
            .flat_map(move |goals| goals.range(from..))
            .map(move |&at| (at, &self.rows[at]))
    }
    pub(crate) fn encounter_cues(self, from: usize) -> impl Iterator<Item = (usize, &'a Goal)> {
        self.index
            .encounter_cues
            .range(from..)
            .map(move |&at| (at, &self.rows[at]))
    }
    pub(crate) fn children(self, id: &str) -> impl Iterator<Item = (usize, &'a Goal)> {
        self.index
            .children
            .get(id)
            .into_iter()
            .flatten()
            .map(move |&at| (at, &self.rows[at]))
    }
}

pub(super) struct GoalStorage {
    index: GoalIndexes,
    members: ResidentReservation,
    backing: ResidentReservation,
    stamp: u64,
}
impl GoalStorage {
    /// Charge each row for its one ID, status position and any optional review
    /// and parent entries. Shared tree leaves are charged at their upper bound.
    fn member_bytes(goal: &Goal) -> Option<usize> {
        let (armed, matched) = GoalIndexes::observed(goal);
        heap_sum([
            goal.heap_bytes()?,
            goal.id.len(),
            tree_node_bound::<String, usize>()?,
            tree_node_bound::<usize, ()>()?,
            GoalIndexes::reviews(goal, 0).count().checked_mul(tree_node_bound::<(u64, usize), ()>()?)?,
            match armed {
                Some(ArmedCue::Encounter) => tree_node_bound::<usize, ()>()?,
                Some(ArmedCue::Condition(id) | ArmedCue::Place(id) | ArmedCue::Activity(id)) => heap_sum([
                    id.len(),
                    tree_node_bound::<String, BTreeSet<usize>>()?,
                    tree_node_bound::<usize, ()>()?,
                ])?,
                None => 0,
            },
            if matched {
                tree_node_bound::<usize, ()>()?
            } else {
                0
            },
            if let Some(parent) = &goal.parent_id {
                heap_sum([
                    parent.len(),
                    tree_node_bound::<String, BTreeSet<usize>>()?,
                    tree_node_bound::<usize, ()>()?,
                ])?
            } else {
                0
            },
        ])
    }

    pub(super) fn new(goals: &Vec<Goal>, budget: &ByteBudget) -> Result<Self, ExecutionError> {
        let member_bytes = goals
            .iter()
            .try_fold(0usize, |bytes, row| {
                bytes.checked_add(Self::member_bytes(row)?)
            })
            .ok_or(ExecutionError::Capacity)?;
        let members = budget.reserve_backing(member_bytes)?;
        let backing = budget.reserve_backing(
            goals
                .capacity()
                .checked_mul(size_of::<Goal>())
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut index = GoalIndexes::default();
        for (position, goal) in goals.iter().enumerate() {
            if index.by_id.contains_key(&goal.id) {
                return Err(ExecutionError::Invariant);
            }
            index.insert(goal, position);
        }
        Ok(Self {
            index,
            members,
            backing,
            stamp: 0,
        })
    }

    fn ensure_room(
        &mut self,
        rows: &mut Vec<Goal>,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        if rows.len() == rows.capacity() {
            let capacity = rows
                .capacity()
                .checked_mul(2)
                .ok_or(ExecutionError::Capacity)?
                .max(4);
            let bytes = capacity
                .checked_mul(size_of::<Goal>())
                .ok_or(ExecutionError::Capacity)?;
            let before = self.backing.bytes();
            budget.resize_backing(&mut self.backing, bytes)?;
            if rows.try_reserve_exact(capacity - rows.len()).is_err() {
                self.backing.resize(before)?;
                return Err(ExecutionError::Capacity);
            }
        }
        Ok(())
    }

    fn replace(
        &mut self,
        rows: &mut [Goal],
        index: usize,
        after: FundedGoal,
    ) -> Result<FundedGoal, ExecutionError> {
        let row = rows.get_mut(index).ok_or(ExecutionError::Invariant)?;
        if row.id != after.value.id || !self.members.shares_owner(&after.storage) {
            return Err(ExecutionError::Invariant);
        }
        let storage = self
            .members
            .split_off(Self::member_bytes(row).ok_or(ExecutionError::Capacity)?)?;
        self.members.merge(after.storage)?;
        self.index.replace(row, &after.value, index);
        let value = std::mem::replace(row, after.value);
        Ok(FundedGoal { value, storage })
    }
}

pub(crate) struct FundedGoal {
    pub value: Goal,
    storage: ResidentReservation,
}
impl FundedGoal {
    /// Moves a prepared single row and its admitted index growth into resident
    /// custody. Callers can release their transient construction allowance.
    pub(crate) fn new(
        value: Goal,
        mut storage: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        storage.resize(GoalStorage::member_bytes(&value).ok_or(ExecutionError::Capacity)?)?;
        Ok(Self {
            value,
            storage: budget.adopt_backing(storage)?,
        })
    }
}

pub(crate) struct FundedGoals {
    pub value: Vec<Goal>,
    storage: GoalStorage,
}
impl FundedGoals {
    /// Only explicit evidence erasure replaces a collection. Ordinary edits
    /// use the single-row owner and reuse positions and backing.
    pub(crate) fn new(
        value: Vec<Goal>,
        _construction: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let storage = GoalStorage::new(&value, budget)?;
        Ok(Self { value, storage })
    }
}

impl EntityStore {
    pub(crate) fn goal_reader(&self, actor: &str) -> Option<GoalRead<'_>> {
        let handle = self.handle(actor)?;
        let slot = self.slots.get(handle.slot)?;
        let rows = &slot.entity.as_ref()?.actor.as_ref()?.agency.goals;
        let storage = slot.goal_storage.as_ref()?;
        Some(GoalRead {
            rows,
            index: &storage.index,
            stamp: storage.stamp,
        })
    }

    pub(crate) fn fund_installed_goals(
        &mut self,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        for slot in &mut self.slots {
            if slot.goal_storage.is_some() {
                return Err(ExecutionError::Invariant);
            }
            if let Some(actor) = slot
                .entity
                .as_ref()
                .and_then(|entity| entity.actor.as_ref())
            {
                slot.goal_storage = Some(GoalStorage::new(&actor.agency.goals, budget)?);
            }
        }
        Ok(())
    }

    fn goal_parts(
        &mut self,
        handle: EntityHandle,
    ) -> Result<(&mut Vec<Goal>, &mut GoalStorage), ExecutionError> {
        let slot = self
            .slots
            .get_mut(handle.slot)
            .filter(|slot| slot.generation == handle.generation)
            .ok_or(ExecutionError::MissingEntity)?;
        let actor = slot
            .entity
            .as_mut()
            .and_then(|entity| entity.actor.as_mut())
            .ok_or(ExecutionError::MissingActor)?;
        let storage = slot
            .goal_storage
            .as_mut()
            .ok_or(ExecutionError::Invariant)?;
        Ok((&mut actor.agency.goals, storage))
    }

    pub(crate) fn replace_funded_goals(
        &mut self,
        handle: EntityHandle,
        mut after: FundedGoals,
    ) -> Result<FundedGoals, ExecutionError> {
        let (_, storage) = self.goal_parts(handle)?;
        after.storage.stamp = storage
            .stamp
            .checked_add(1)
            .ok_or(ExecutionError::Invariant)?;
        self.swap_funded_goals(handle, after)
    }

    pub(crate) fn swap_funded_goals(
        &mut self,
        handle: EntityHandle,
        mut after: FundedGoals,
    ) -> Result<FundedGoals, ExecutionError> {
        let (rows, storage) = self.goal_parts(handle)?;
        std::mem::swap(rows, &mut after.value);
        std::mem::swap(storage, &mut after.storage);
        Ok(after)
    }

    pub(crate) fn change_funded_goal(
        &mut self,
        handle: EntityHandle,
        at: usize,
        after: FundedGoal,
        budget: &ByteBudget,
    ) -> Result<Option<FundedGoal>, ExecutionError> {
        let (rows, storage) = self.goal_parts(handle)?;
        let stamp = storage
            .stamp
            .checked_add(1)
            .ok_or(ExecutionError::Invariant)?;
        if at < rows.len() {
            let before = storage.replace(rows, at, after)?;
            storage.stamp = stamp;
            return Ok(Some(before));
        }
        if at != rows.len() || storage.index.by_id.contains_key(&after.value.id) {
            return Err(ExecutionError::Invariant);
        }
        storage.ensure_room(rows, budget)?;
        storage.members.merge(after.storage)?;
        storage.index.insert(&after.value, at);
        rows.push(after.value);
        storage.stamp = stamp;
        Ok(None)
    }

    pub(crate) fn restore_funded_goal(
        &mut self,
        handle: EntityHandle,
        at: usize,
        before: Option<FundedGoal>,
    ) -> Result<(), ExecutionError> {
        let (rows, storage) = self.goal_parts(handle)?;
        let stamp = storage
            .stamp
            .checked_sub(1)
            .ok_or(ExecutionError::Invariant)?;
        if let Some(before) = before {
            drop(storage.replace(rows, at, before)?);
        } else {
            if at + 1 != rows.len() {
                return Err(ExecutionError::Invariant);
            }
            let value = rows.pop().ok_or(ExecutionError::Invariant)?;
            storage.index.remove(&value, at);
            drop(
                storage.members.split_off(
                    GoalStorage::member_bytes(&value).ok_or(ExecutionError::Capacity)?,
                )?,
            );
        }
        storage.stamp = stamp;
        Ok(())
    }
}
