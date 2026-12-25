//! The decision menu's target order is the received body order, filtered by
//! actual detailed attention and explicit expansions. A broad scene or the raw
//! current-value packet is not a grant to discover every physical participant.
//! Two finite additions sit outside attention and must pass the candidate sight
//! check: bodies in a personal event role, and the nearest things to collect.
use crate::execution::ExecutionError;
use crate::host::{ByteBudget, ByteReservation};
use crate::reception::CurrentBodyReadScope;
use crate::simulation::{AcceptedActorRead, SimulationState};
use std::mem::size_of;
use std::sync::Arc;
use super::{NpcEventLinks, NpcEventSourceSelection};

pub(crate) struct NpcObservationSelection {
    body_ordinals: Vec<usize>,
    sight_only: Vec<usize>,
    /// The part of `sight_only` present solely as something to collect.
    collecting: Vec<usize>,
    event_links: Option<Arc<NpcEventLinks>>,
    _storage: ByteReservation,
}
impl NpcObservationSelection {
    pub(crate) fn body_ordinals(&self) -> &[usize] {
        &self.body_ordinals
    }

    pub(crate) fn contains_body(&self, ordinal: usize) -> bool {
        // Preparation visits the captured bodies in ordinal order.
        self.body_ordinals.binary_search(&ordinal).is_ok()
    }

    pub(crate) fn events(&self) -> Option<&Arc<NpcEventLinks>> {
        self.event_links.as_ref()
    }

    pub(crate) fn sight_only(&self, ordinal: usize) -> bool {
        self.sight_only.binary_search(&ordinal).is_ok()
    }

    pub(crate) fn collecting_only(&self, ordinal: usize) -> bool {
        self.collecting.binary_search(&ordinal).is_ok()
    }

    /// The ordinary attention view keeps its own selection. Every addition
    /// outside it survives only the positive candidate sight result.
    pub(crate) fn finish_sight(&mut self, visible: &[usize]) {
        if let Some(links) = self.event_links.as_mut().and_then(Arc::get_mut) {
            links.links.retain(|link| link.body.is_none_or(|body| visible.binary_search(&body).is_ok()));
        }
        if !self.sight_only.is_empty() {
            self.body_ordinals.retain(|body| {
                self.sight_only.binary_search(body).is_err() || visible.binary_search(body).is_ok()
            });
        }
    }

    pub(crate) fn prepare(
        state: &SimulationState,
        read: &AcceptedActorRead,
        expanded_body_ordinals: &[usize],
        event_sources: Option<NpcEventSourceSelection<'_>>,
        nearby_collecting: &[usize],
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        if !matches!(read.purpose, super::ActorReadPurpose::NpcDecision { .. })
            || read.accepted_cut != state.accepted_cut
            || read.perception.world_id != state.physical.header.id
            || read.perception.evidence.generation() != state.generation
            || expanded_body_ordinals
                .iter()
                .chain(nearby_collecting)
                .any(|index| *index >= read.perception.bodies.len())
        {
            return Err(ExecutionError::InvalidCheckpoint);
        }
        let body_bytes = read.perception.bodies.len()
            .checked_mul(size_of::<usize>())
            .ok_or(ExecutionError::Capacity)?;
        let mut storage = budget.reserve(
            // Collecting additions appear in both narrower lists below.
            size_of::<usize>()
                .checked_mul(2 * nearby_collecting.len())
                .and_then(|extra| body_bytes.checked_add(extra))
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut body_ordinals = Vec::with_capacity(read.perception.bodies.len());
        let mut sight_only = Vec::with_capacity(nearby_collecting.len());
        let mut collecting = Vec::with_capacity(nearby_collecting.len());
        let mut event_links = None;
        let _expanded_storage = budget.reserve(read.perception.bodies.len())?;
        let mut expanded = vec![0u8; read.perception.bodies.len()];
        const REQUESTED: u8 = 1;
        const EVENT_ROLE: u8 = 2;
        const TO_COLLECT: u8 = 3;
        for index in nearby_collecting {
            expanded[*index] = TO_COLLECT;
        }
        for index in expanded_body_ordinals {
            expanded[*index] = REQUESTED;
        }
        let scope = CurrentBodyReadScope::prepare(
            &state.reception,
            &state.physical.entities,
            &state.installed,
            &state.experience,
            &crate::worlds::InstalledEvidenceMeaning,
            &read.perception.actor_id,
        )?;
        if let Some(scope) = scope {
            if let Some(sources) = event_sources {
                let links = NpcEventLinks::prepare(state, read, sources, &scope, budget)?;
                if !links.links.is_empty() {
                    let mut additions = 0;
                    for body in links.links.iter().filter_map(|link| link.body) {
                        if matches!(expanded[body], 0 | TO_COLLECT) {
                            expanded[body] = EVENT_ROLE;
                            additions += 1;
                        }
                    }
                    let bytes = size_of::<usize>().checked_mul(additions)
                        .and_then(|extra| storage.bytes().checked_add(extra))
                        .ok_or(ExecutionError::Capacity)?;
                    storage.resize(bytes)?;
                    sight_only.reserve_exact(nearby_collecting.len() + additions);
                    event_links = Some(Arc::new(links));
                }
            }
            let entries = scope
                .state()
                .attention
                .as_ref()
                .map(|attention| &attention.entries);
            for (index, body) in read.perception.bodies.iter().enumerate() {
                let attended = entries.is_some_and(|entries| {
                        entries
                            .iter()
                            .any(|entry| entry.source_id == body.source_id)
                    });
                if expanded[index] == 0 && !attended {
                    continue;
                }
                // A read can be held across application awaits. Preparation
                // binds the real same-cut lease rather than trusting its ID.
                if scope
                    .native_body(&body.source_id)?
                    .is_some_and(|current| current.field.id == body.lease_id)
                {
                    body_ordinals.push(index);
                    if !attended && expanded[index] != REQUESTED {
                        sight_only.push(index);
                        if expanded[index] == TO_COLLECT {
                            collecting.push(index);
                        }
                    }
                }
            }
        }
        Ok(Self {
            body_ordinals,
            sight_only,
            collecting,
            event_links,
            _storage: storage,
        })
    }
}
