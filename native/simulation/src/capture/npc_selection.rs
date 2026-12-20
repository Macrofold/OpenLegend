//! The decision menu's target order is the received body order, filtered by
//! actual detailed attention and explicit expansions. A broad scene or the raw
//! current-value packet is not a grant to discover every physical participant.
use crate::execution::ExecutionError;
use crate::host::{ByteBudget, ByteReservation};
use crate::reception::CurrentBodyReadScope;
use crate::simulation::{AcceptedActorRead, SimulationState};
use std::mem::size_of;
use std::sync::Arc;
use super::{NpcEventLinks, NpcEventSourceSelection};

pub(crate) struct NpcObservationSelection {
    body_ordinals: Vec<usize>,
    event_only: Vec<usize>,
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

    pub(crate) fn event_only(&self, ordinal: usize) -> bool {
        self.event_only.binary_search(&ordinal).is_ok()
    }

    /// The ordinary attention view keeps its own selection. Additions from
    /// personal event roles survive only the positive candidate sight result.
    pub(crate) fn finish_event_sight(&mut self, visible: &[usize]) {
        if let Some(links) = self.event_links.as_mut().and_then(Arc::get_mut) {
            links.links.retain(|link| link.body.is_none_or(|body| visible.binary_search(&body).is_ok()));
            self.body_ordinals.retain(|body| {
                self.event_only.binary_search(body).is_err() || visible.binary_search(body).is_ok()
            });
        }
    }

    pub(crate) fn prepare(
        state: &SimulationState,
        read: &AcceptedActorRead,
        expanded_body_ordinals: &[usize],
        event_sources: Option<NpcEventSourceSelection<'_>>,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        if !matches!(read.purpose, super::ActorReadPurpose::NpcDecision { .. })
            || read.accepted_cut != state.accepted_cut
            || read.perception.world_id != state.physical.header.id
            || read.perception.evidence.generation() != state.generation
            || expanded_body_ordinals
                .iter()
                .any(|index| *index >= read.perception.bodies.len())
        {
            return Err(ExecutionError::InvalidCheckpoint);
        }
        let body_bytes = read.perception.bodies.len()
            .checked_mul(size_of::<usize>())
            .ok_or(ExecutionError::Capacity)?;
        let mut storage = budget.reserve(body_bytes)?;
        let mut body_ordinals = Vec::with_capacity(read.perception.bodies.len());
        let mut event_only = Vec::new();
        let mut event_links = None;
        let _expanded_storage = budget.reserve(read.perception.bodies.len())?;
        let mut expanded = vec![0u8; read.perception.bodies.len()];
        for index in expanded_body_ordinals {
            expanded[*index] = 1;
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
                        if expanded[body] == 0 {
                            expanded[body] = 2;
                            additions += 1;
                        }
                    }
                    let bytes = size_of::<usize>().checked_mul(additions)
                        .and_then(|extra| body_bytes.checked_add(extra))
                        .ok_or(ExecutionError::Capacity)?;
                    storage.resize(bytes)?;
                    event_only = Vec::with_capacity(additions);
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
                    if expanded[index] == 2 && !attended {
                        event_only.push(index);
                    }
                }
            }
        }
        Ok(Self {
            body_ordinals,
            event_only,
            event_links,
            _storage: storage,
        })
    }
}
