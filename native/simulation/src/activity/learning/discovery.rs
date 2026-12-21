//! Discovery and publication prove the same finite repertoire of groupings
//! against one bounded, actor-scoped history read.
use super::history::LearningHistory;
use super::*;
use crate::execution::ExecutionError;
use crate::host::retained_size::map_storage;
use crate::host::{ByteBudget, ByteReservation};
use std::mem::size_of;

#[derive(Clone, Copy)]
pub(super) enum LearningSeed {
    Pair { producer: usize, consumer: usize },
    Endpoint(usize),
    SelectedSpan(usize),
}

pub(super) struct LearningSlice {
    pub indices: Vec<usize>,
    pub incomplete: bool,
    pub deferred: bool,
    pub seed: LearningSeed,
}

fn permitted(row: &super::history::LearningRow, actor: &str) -> bool {
    row.entry.actor_id == actor && !row.denied && row.entry.revoked != Some(true)
}

fn causal(relation: ConnectionKind) -> bool {
    matches!(relation, ConnectionKind::Material | ConnectionKind::State)
}

fn has_grouping(entry: &ActivityOccurrence) -> bool {
    entry.connections.iter().any(|c| causal(c.relation)) || entry.selected_span.is_some()
}

/// Every replayable slice needs two named actions and a named consumer
/// (material/state link) or terminal (intact selection). Check all rows:
/// even an excluded endpoint can lead to a valid earlier pair. This is
/// only a work gate. Discovery still owns grouping, visits and progress.
pub(super) fn may_need_signature(
    history: &LearningHistory,
    names: &super::format::LearningTexts,
) -> bool {
    let mut named = 0;
    let mut linked = false;
    for (row, name) in history.rows.iter().zip(&names.texts) {
        if name.is_some() {
            named += 1;
            linked |= has_grouping(&row.entry);
            if named >= 2 && linked {
                return true;
            }
        }
    }
    false
}

/// The index is prepared once per scoped read, including publication of a
/// complete batch. Proof work consumes the existing discovery visit allowance.
pub(super) struct GroupingRead {
    by_id: IndexMap<String, usize>,
    maximum_nodes: usize,
    maximum_visits: usize,
    pub visited: usize,
    _storage: ByteReservation,
}
impl GroupingRead {
    pub fn new(
        history: &LearningHistory,
        state: &ActivityState,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let n = history.rows.len();
        let links = history
            .rows
            .iter()
            .map(|r| r.entry.connections.len())
            .sum::<usize>();
        let ids = history.rows.iter().map(|r| r.entry.id.len()).sum::<usize>();
        let bytes = map_storage::<String, usize>(n)
            .and_then(|b| b.checked_add(ids))
            .and_then(|b| {
                b.checked_add(
                    (n.checked_mul(12)?.checked_add(links.checked_mul(4)?)?)
                        .checked_mul(size_of::<usize>())?,
                )
            })
            .and_then(|b| b.checked_add(size_of::<Self>()))
            .ok_or(ExecutionError::Capacity)?;
        let storage = budget.reserve(bytes)?;
        Ok(Self {
            by_id: history
                .rows
                .iter()
                .enumerate()
                .filter(|(_, row)| permitted(row, &history.actor))
                .map(|(at, row)| (row.entry.id.clone(), at))
                .collect(),
            maximum_nodes: usize::try_from(state.limits.nodes)
                .map_err(|_| ExecutionError::Capacity)?,
            maximum_visits: usize::try_from(state.limits.visits)
                .map_err(|_| ExecutionError::Capacity)?,
            visited: 0,
            _storage: storage,
        })
    }

    pub fn index(&self, id: &str) -> Option<usize> {
        self.by_id.get(id).copied()
    }

    pub fn remap(&self, original: &LearningHistory, seed: LearningSeed) -> Option<LearningSeed> {
        let index = |at: usize| self.index(&original.rows.get(at)?.entry.id);
        Some(match seed {
            LearningSeed::Pair { producer, consumer } => LearningSeed::Pair {
                producer: index(producer)?,
                consumer: index(consumer)?,
            },
            LearningSeed::Endpoint(at) => LearningSeed::Endpoint(index(at)?),
            LearningSeed::SelectedSpan(at) => LearningSeed::SelectedSpan(index(at)?),
        })
    }

    fn closure<'a>(
        &mut self,
        history: &'a LearningHistory,
        seeds: impl IntoIterator<Item = &'a str>,
        whole_slice: bool,
    ) -> (Vec<usize>, bool, bool) {
        let mut pending: Vec<&str> = seeds.into_iter().collect();
        let mut selected = Vec::new();
        let mut incomplete = false;
        let mut deferred = false;
        while let Some(id) = pending.pop() {
            if self.index(id).is_some_and(|at| selected.contains(&at)) {
                continue;
            }
            if self.visited >= self.maximum_visits || selected.len() >= self.maximum_nodes {
                incomplete = true;
                break;
            }
            self.visited += 1;
            let Some(at) = self.index(id) else {
                incomplete = true;
                deferred |= history.source_deferred(id);
                continue;
            };
            selected.push(at);
            for connection in &history.rows[at].entry.connections {
                // A direct pair takes its earlier material and state as entry
                // requirements. Only a full dependency slice follows that ancestry.
                if connection.relation == ConnectionKind::Support
                    || (whole_slice && causal(connection.relation))
                {
                    // A causal edge must refer to an actual earlier occurrence.
                    if self.index(&connection.from).is_some_and(|from| from >= at) {
                        incomplete = true;
                    } else {
                        pending.push(&connection.from);
                    }
                }
            }
        }
        selected.sort_unstable();
        (selected, incomplete, deferred)
    }

    pub fn prove(
        &mut self,
        history: &LearningHistory,
        seed: LearningSeed,
    ) -> Option<LearningSlice> {
        let (indices, incomplete, deferred) = match seed {
            LearningSeed::Pair { producer, consumer } => {
                let from = &history.rows.get(producer)?.entry.id;
                let entry = &history.rows.get(consumer)?.entry;
                if producer >= consumer
                    || !entry
                        .connections
                        .iter()
                        .any(|c| causal(c.relation) && &c.from == from)
                {
                    return None;
                }
                self.closure(history, [from.as_str(), entry.id.as_str()], false)
            }
            LearningSeed::Endpoint(at) => {
                let entry = &history.rows.get(at)?.entry;
                if !entry.connections.iter().any(|c| causal(c.relation)) {
                    return None;
                }
                self.closure(history, [entry.id.as_str()], true)
            }
            LearningSeed::SelectedSpan(at) => {
                let terminal = &history.rows.get(at)?.entry;
                let ids = terminal.selected_span.as_ref()?;
                let parent = terminal.parent_id.as_ref()?;
                if ids.len() > self.maximum_nodes || ids.last()? != &terminal.id {
                    return None;
                }
                let mut ordered = Vec::with_capacity(ids.len());
                for id in ids {
                    if self.visited >= self.maximum_visits {
                        return Some(LearningSlice {
                            indices: ordered,
                            incomplete: true,
                            deferred: false,
                            seed,
                        });
                    }
                    self.visited += 1;
                    let Some(index) = self.index(id) else {
                        return Some(LearningSlice {
                            indices: ordered,
                            incomplete: true,
                            deferred: history.source_deferred(id),
                            seed,
                        });
                    };
                    let row = &history.rows[index];
                    if ordered.last().is_some_and(|prior| *prior >= index)
                        || row.entry.parent_id.as_ref() != Some(parent)
                        || row.entry.status != ActivityStatus::Completed
                    {
                        return None;
                    }
                    ordered.push(index);
                }
                (ordered, false, false)
            }
        };
        Some(LearningSlice {
            indices,
            incomplete,
            deferred,
            seed,
        })
    }
}

struct ActiveEndpoint {
    at: usize,
    full_budget: bool,
    pairs: Vec<LearningSeed>,
    next: usize,
    component: Option<LearningSlice>,
    selected: bool,
    deferred: bool,
}

pub(super) struct CandidateSlices {
    grouping: GroupingRead,
    endpoints: Vec<usize>,
    endpoint: usize,
    active: Option<ActiveEndpoint>,
    pub examined: Vec<String>,
    deferred: Vec<usize>,
    pub incomplete: bool,
    pub more: bool,
    maximum_candidates: usize,
    pub storage: ByteReservation,
}
impl CandidateSlices {
    pub fn new(
        history: &LearningHistory,
        state: &ActivityState,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let grouping = GroupingRead::new(history, state, budget)?;
        let bytes = size_of::<Self>()
            + history
                .rows
                .iter()
                .map(|r| r.entry.id.len() + size_of::<String>() + size_of::<usize>())
                .sum::<usize>()
            + history
                .rows
                .iter()
                .map(|r| r.entry.connections.len())
                .sum::<usize>()
                * size_of::<LearningSeed>();
        let storage = budget.reserve(bytes)?;
        let prior = state
            .learning
            .get(&history.actor)
            .and_then(|c| c.examined.as_ref());
        let endpoints = history
            .rows
            .iter()
            .enumerate()
            .rev()
            .filter_map(|(at, row)| {
                let entry = &row.entry;
                (history.is_seed(at)
                    && permitted(row, &history.actor)
                    && entry.status == ActivityStatus::Completed
                    && has_grouping(entry)
                    && prior.is_none_or(|p| !p.contains(&entry.id)))
                .then_some(at)
            })
            .collect();
        Ok(Self {
            grouping,
            endpoints,
            endpoint: 0,
            active: None,
            examined: Vec::new(),
            deferred: Vec::new(),
            incomplete: false,
            more: false,
            maximum_candidates: usize::try_from(state.limits.candidates)
                .map_err(|_| ExecutionError::Capacity)?,
            storage,
        })
    }

    pub fn visited(&self) -> usize {
        self.grouping.visited
    }

    fn discard_unresolved_if_stalled(&mut self, history: &LearningHistory) {
        if self.examined.is_empty() && !self.deferred.is_empty() {
            // The first unresolved endpoint already had read priority. Let
            // the next endpoint use the envelope when nothing else advanced.
            let unresolved = self.deferred.remove(0);
            self.examined
                .push(history.rows[unresolved].entry.id.clone());
        }
    }

    fn stop_at_visit_limit(&mut self, history: &LearningHistory, active: &ActiveEndpoint) {
        self.incomplete = true;
        if active.full_budget {
            // This endpoint could not finish even with the whole allowance.
            self.examined.push(history.rows[active.at].entry.id.clone());
        } else {
            self.discard_unresolved_if_stalled(history);
        }
        self.more = !active.full_budget
            || self.endpoint < self.endpoints.len()
            || !self.deferred.is_empty();
    }

    pub fn next(&mut self, history: &LearningHistory, candidates: usize) -> Option<LearningSlice> {
        loop {
            if let Some(mut active) = self.active.take() {
                if active.next >= active.pairs.len()
                    && active.component.is_none()
                    && !active.selected
                {
                    if active.deferred {
                        self.deferred.push(active.at);
                    } else {
                        self.examined.push(history.rows[active.at].entry.id.clone());
                    }
                    continue;
                }
                if candidates >= self.maximum_candidates {
                    self.more = true;
                    return None;
                }
                if self.grouping.visited >= self.grouping.maximum_visits {
                    self.stop_at_visit_limit(history, &active);
                    return None;
                }
                let slice = if active.selected {
                    // An intact chosen plan must reach assessment even when
                    // its individual edges would fill the candidate allowance.
                    active.selected = false;
                    self.grouping
                        .prove(history, LearningSeed::SelectedSpan(active.at))
                } else if let Some(&seed) = active.pairs.get(active.next) {
                    active.next += 1;
                    self.grouping.prove(history, seed)
                } else {
                    active.component.take()
                };
                if let Some(slice) = &slice {
                    active.deferred |= slice.deferred;
                    if slice.incomplete && self.grouping.visited >= self.grouping.maximum_visits {
                        self.stop_at_visit_limit(history, &active);
                        return None;
                    }
                }
                self.active = Some(active);
                if let Some(slice) = slice {
                    self.incomplete |= slice.incomplete;
                    if !slice.incomplete {
                        return Some(slice);
                    }
                }
                continue;
            }
            let Some(&at) = self.endpoints.get(self.endpoint) else {
                self.discard_unresolved_if_stalled(history);
                self.more = !self.deferred.is_empty();
                return None;
            };
            if candidates >= self.maximum_candidates {
                self.more = true;
                return None;
            }
            if self.grouping.visited >= self.grouping.maximum_visits / 2 {
                self.discard_unresolved_if_stalled(history);
                self.more = true;
                return None;
            }
            self.endpoint += 1;
            // Compute the dependency slice first; its real edges seed direct
            // pairs. A selected span is independent of either dependency proof.
            let full_budget = self.grouping.visited == 0;
            let component = self.grouping.prove(history, LearningSeed::Endpoint(at));
            let mut pairs = Vec::new();
            if let Some(component) = &component {
                for &consumer in &component.indices {
                    for connection in &history.rows[consumer].entry.connections {
                        if !causal(connection.relation) {
                            continue;
                        }
                        if let Some(producer) = self.grouping.index(&connection.from) {
                            pairs.push((
                                connection.relation != ConnectionKind::Material,
                                LearningSeed::Pair { producer, consumer },
                            ));
                        } else {
                            self.incomplete = true;
                        }
                    }
                }
            }
            pairs.sort_by_key(|(state, _)| *state);
            self.active = Some(ActiveEndpoint {
                at,
                full_budget,
                pairs: pairs.into_iter().map(|(_, seed)| seed).collect(),
                next: 0,
                component,
                selected: history.rows[at].entry.selected_span.is_some(),
                deferred: false,
            });
        }
    }
}
