//! Fuel and its establishing occurrence are owned by the physical root. A
//! fuel-only write changes its saved record; extinguishing also changes sight.
use super::*;
use crate::activity::ActivityReference;

#[derive(Clone, Copy)]
enum HeatSourceWrite<'a> {
    Preserve,
    Replace(Option<&'a ActivityReference>),
}

impl CoreMutation<'_> {
    /// A material debit and the resulting heat condition commit with the
    /// activity that established it. Additional cold fuel makes attribution
    /// ambiguous, while adding fuel to a continuously lit hearth preserves
    /// its ignition source.
    pub(crate) fn complete_fire_condition(
        &mut self,
        handle: EntityHandle,
        actor: &str,
        action: &str,
        operation: crate::fire_care::FireOperation,
        after: (f64, bool),
    ) -> Result<(), ExecutionError> {
        use crate::fire_care::FireOperation;
        let heat = self.state.physical.entities.resolve(handle)
            .and_then(|entity| entity.heat.as_ref())
            .ok_or(ExecutionError::MissingEntity)?;
        let source = self.state.activity.active.get(action)
            .filter(|reference| reference.actor_id == actor);
        let write = match operation {
            FireOperation::Light => HeatSourceWrite::Replace(source),
            FireOperation::Fuel if heat.lit => HeatSourceWrite::Preserve,
            FireOperation::Fuel if heat.fuel_seconds == 0.0 => HeatSourceWrite::Replace(source),
            FireOperation::Fuel | FireOperation::Extinguish => HeatSourceWrite::Replace(None),
        };
        PhysicalMutation {
            state: &mut self.state.physical,
            journal: &mut self.journal.physical,
        }.set_heat(handle, after, write)
    }
}

impl PhysicalMutation<'_> {
    pub(crate) fn burn_heat(
        &mut self,
        handle: EntityHandle,
        fuel_used: f64,
    ) -> Result<bool, ExecutionError> {
        let Some(entity) = self.state.entities.resolve(handle) else {
            return Ok(false);
        };
        let Some(before) = &entity.heat else {
            return Ok(false);
        };
        let fuel_seconds = (before.fuel_seconds - fuel_used).max(0.0);
        let extinguished = before.lit && fuel_seconds == 0.0;
        self.set_heat(
            handle,
            (fuel_seconds, before.lit && !extinguished),
            if extinguished { HeatSourceWrite::Replace(None) } else { HeatSourceWrite::Preserve },
        )?;
        Ok(extinguished)
    }

    fn set_heat(
        &mut self,
        handle: EntityHandle,
        (fuel_seconds, lit): (f64, bool),
        source: HeatSourceWrite<'_>,
    ) -> Result<(), ExecutionError> {
        let entity = self.state.entities.resolve(handle).ok_or(ExecutionError::MissingEntity)?;
        let before = entity.heat.as_ref().ok_or(ExecutionError::MissingEntity)?;
        let source_changed = match source {
            HeatSourceWrite::Preserve => false,
            HeatSourceWrite::Replace(next) => before.established_by.as_deref() != next,
        };
        if before.fuel_seconds == fuel_seconds && before.lit == lit && !source_changed {
            return Ok(());
        }
        let outward_change = before.lit != lit;
        let key = UndoKey::Heat(handle.slot, handle.generation);
        let first = self.journal.first(&key)?;
        // The undo copy is retained once per candidate. Unchanged provenance
        // needs no allocation or residency adjustment on repeated fuel cuts.
        let undo_bytes = if first {
            before.established_by.heap_bytes().ok_or(ExecutionError::Capacity)?
        } else { 0 };
        let source_bytes = match source {
            HeatSourceWrite::Replace(Some(next)) if source_changed =>
                size_of::<ActivityReference>() + next.heap_bytes().ok_or(ExecutionError::Capacity)?,
            _ => 0,
        };
        self.journal.reserve(
            size_of::<Undo>() * 2 + undo_bytes + source_bytes
                + if outward_change {
                    entity.id.len() * 2 + size_of::<PhysicalChange>() * 2
                } else { 0 },
        )?;
        if first {
            self.journal.retain(key, Undo::Heat { entity: handle, before: before.clone() })?;
        }
        if outward_change {
            self.journal.change(PhysicalChange::Behavior {
                entity_id: entity.id.clone(),
                outward_change: true,
            })?;
        }
        let heat = self.state.entities.resolve_mut(handle)
            .and_then(|entity| entity.heat.as_mut()).ok_or(ExecutionError::Invariant)?;
        heat.fuel_seconds = fuel_seconds;
        heat.lit = lit;
        if source_changed {
            let HeatSourceWrite::Replace(next) = source else { return Err(ExecutionError::Invariant); };
            heat.established_by = next.map(|entry| Box::new(entry.clone()));
            self.state.entities.settle_heat_memory(handle, &mut self.journal.reservation, false)?;
        }
        Ok(())
    }
}
