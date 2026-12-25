//! A fire already lit before discrete work uses that interval's fuel, faster
//! where rain or snow reaches it. The emitted occurrence goes through ordinary receiving and history.
use super::*;
use crate::events::{AudienceSelection, EmissionText, EventEmissionIntent, EventScope};
use crate::host::retained_size::heap_sum;

pub(super) struct HeatCursor {
    /// Each lit fire and the seconds of fuel it used.
    burning: std::vec::IntoIter<(EntityHandle, f64)>,
    pending: Option<ByteReservation>,
    _storage: ByteReservation,
}

impl HeatCursor {
    pub(super) fn capture(
        core: &mut CoreMutation<'_>,
        sources: &[EntityHandle],
        seconds: f64,
        budget: &ByteBudget,
    ) -> Result<Option<Self>, ExecutionError> {
        if sources.is_empty() || seconds == 0.0 {
            return Ok(None);
        }
        let storage = budget.reserve(
            sources
                .len()
                .checked_mul(size_of::<(EntityHandle, f64)>())
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut burning = Vec::with_capacity(sources.len());
        // One forecast covers this whole interval and never leaves its step of weather, so the
        // rate at the middle is the rate that forecast used.
        let during = core.state.physical.header.sim_time - seconds / 2.0;
        for handle in sources.iter().copied() {
            let Some(fire) = core
                .state
                .physical
                .entities
                .resolve(handle)
                .filter(|entity| entity.heat.as_ref().is_some_and(|heat| heat.lit))
            else {
                continue;
            };
            let burn =
                core.state
                    .fire_burn(fire, during, budget, Some(&mut core.journal.meters))?;
            burning.push((handle, seconds * burn));
        }
        if burning.is_empty() {
            return Ok(None);
        }
        Ok(Some(Self {
            burning: burning.into_iter(),
            pending: None,
            _storage: storage,
        }))
    }

    pub(super) fn step(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<CompletedOccurrence>,
        budget: &ByteBudget,
    ) -> Result<Option<StagedOccurrence>, ExecutionError> {
        match (self.pending.take(), answer) {
            // The event owner has already completed the occurrence journal.
            // Advance checked its receipt before delivering it to this cursor.
            (Some(_guard), Some(_)) => (),
            (None, None) => (),
            _ => return Err(ExecutionError::UnfinishedOccurrence),
        }
        for (handle, fuel_used) in self.burning.by_ref() {
            if !core.physical().burn_heat(handle, fuel_used)? {
                continue;
            }
            let source = &core
                .state
                .physical
                .entities
                .resolve(handle)
                .ok_or(ExecutionError::MissingEntity)?
                .id;
            let rules = core
                .state
                .installed
                .occurrence_rules
                .value()
                .fire_out
                .as_ref()
                .ok_or(ExecutionError::UnsupportedFamily)?;
            let bytes = heap_sum([
                source.len(),
                rules.event_type.len(),
                rules.message.storage_bytes(),
            ])
            .ok_or(ExecutionError::Capacity)?;
            let guard = budget.reserve(bytes)?;
            let event = core.stage_event(EventEmissionIntent {
                event_type: rules.event_type.clone(),
                text: EmissionText::Literal(rules.message.clone()),
                audience: AudienceSelection::Physical,
                source_id: Some(source.clone()),
                target_id: None,
                data: None,
                scope: EventScope::External,
                origin: None,
                exposure: None,
            })?;
            self.pending = Some(guard);
            return Ok(Some(event));
        }
        Ok(None)
    }
}
