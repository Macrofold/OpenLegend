//! Stationary work earns time on the same simulation clock. At completion the
//! place and the materials are checked again, then one step spends them and
//! produces the result. Work that stops for any reason has spent nothing.
use super::*;
use crate::{
    commands::ActivityOutput,
    manufacturing::{self, MaterialChoice, ToolRequest},
    reception::EventScalar,
    text::JsText,
};
use indexmap::IndexMap;

impl MoveAdvanceCursor {
    pub(super) fn advance_craft(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<Progress, ExecutionError> {
        let id = self.action_id.as_deref().ok_or(ExecutionError::Invariant)?;
        let (actor, action) = bound(core, &self.actor_id, id, self.physical_life)?;
        let installed = core.state.installed.clone();
        let method = manufacturing::current(&installed.retained, action);
        let Some(method) = method.filter(|method| {
            core.state
                .learned_capabilities
                .known_recipes(&self.actor_id)
                .contains(&method.pin.id)
        }) else {
            self.fail("the technique has changed or is no longer known.")?;
            return self.drive(core, None);
        };
        if !actor.actively_participates()
            || installed
                .capabilities
                .capability_blocked(Some(actor), "actions")?
        {
            self.fail("the character can no longer continue this work.")?;
            return self.drive(core, None);
        }
        let epsilon = installed.time_epsilon;
        if action.remaining_seconds > self.seconds + epsilon {
            core.physical()
                .advance_timed_work(&self.actor_id, id, self.seconds, epsilon)?;
            self.phase = Phase::Done;
            return Ok(Progress::Complete);
        }
        if !manufacturing::tools_current(&core.state.physical, &self.actor_id, action, method) {
            self.fail("the tool is no longer available.")?;
            return self.drive(core, None);
        }
        if let Some(reason) = manufacturing::missing_station(core.state, actor, method) {
            self.fail_with(reason)?;
            return self.drive(core, None);
        }
        let tools = action.manufacture_tools.as_deref().and_then(<[_]>::first)
            .map(|tool| IndexMap::from([(tool.role.clone(), tool.item_id.clone())]));
        let stock = match manufacturing::materials(
            core.state,
            &self.actor_id,
            method,
            ToolRequest::Exact(tools.as_ref()),
            &self.budget,
        )? {
            MaterialChoice::Available(stock) => stock,
            MaterialChoice::MissingTool => {
                self.fail("the tool is no longer available.")?;
                return self.drive(core, None);
            }
            MaterialChoice::Missing(need) => {
                self.fail_with(manufacturing::missing_material(&installed.retained, need))?;
                return self.drive(core, None);
            }
            MaterialChoice::Full(need) => {
                self.fail_with(manufacturing::full_material(&installed.retained, need))?;
                return self.drive(core, None);
            }
        };
        let origins = stock.output_origins(core.state, method, &self.budget)?;
        let guard = self.budget.reserve(
            1024 + 3 * self.actor_id.len()
                + id.len()
                + method.pin.id.len()
                + 2 * method.name.storage_bytes()
                + method
                    .outputs
                    .iter()
                    .map(|output| {
                        192 + output.port.len()
                            + 2 * output.definition.id.len()
                            + 2 * installed.retained.items[&output.definition.id]
                                .named
                                .name
                                .storage_bytes()
                    })
                    .sum::<usize>(),
        )?;
        if !manufacturing::finish_fits(core, method, &self.actor_id, id, &self.budget)? {
            self.fail("the completed work does not fit in the action record.")?;
            return self.drive(core, None);
        }
        let Some(debits) = core.plan_owned_debits(&self.actor_id, &stock.amounts)? else {
            self.fail("the materials are no longer available.")?;
            return self.drive(core, None);
        };
        if !core
            .physical()
            .advance_timed_work(&self.actor_id, id, self.seconds, epsilon)?
        {
            return Err(ExecutionError::Invariant);
        }
        core.record_owned_debit_sources(&self.actor_id, id, &debits)?;
        core.use_owned_lots(&self.actor_id, id, debits)?;
        let mut outputs = Vec::with_capacity(method.outputs.len());
        let mut narration: JsText = "made: ".into();
        for output in &method.outputs {
            let item_id = core.produce_carried_item(
                &self.actor_id,
                &output.definition.id,
                output.quantity,
                false,
                origins.as_ref().map(|(ids, _)| ids.as_slice()),
            )?;
            if !outputs.is_empty() {
                narration.push_str(", ");
            }
            if output.quantity > 1 {
                narration.push_str(&format!("{} × ", output.quantity));
            }
            narration.push_text(&installed.retained.items[&output.definition.id].named.name);
            outputs.push(ActivityOutput {
                port: output.port.clone(),
                item_id,
                definition_id: output.definition.id.clone(),
                quantity: output.quantity,
            });
        }
        narration.push_str(".");
        let event = crate::native_controller::feeding::stage_subject(
            core,
            &self.actor_id,
            None,
            "crafted",
            narration,
            IndexMap::from([(
                "recipeId".into(),
                EventScalar::Text(method.pin.id.clone().into()),
            )]),
        )?;
        self.reserve(event.id.len())?;
        self.event = Some(event.id.clone());
        self.after_event = Phase::Finish;
        self.production_result = Some(manufacturing::completion(method, outputs));
        self._reservation.merge(guard)?;
        Ok(Progress::Occurrence(event))
    }
}
