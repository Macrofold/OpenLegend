//! Read the existing harvest rule for a currently observed source.

use super::*;
use crate::{
    capture::PlayerObservedBody, reception::ObservedBody, simulation::SimulationState,
    state::Entity, worlds::base_harvest as rules,
};

#[derive(Clone, Copy)]
pub struct RuntimeHarvestOffer<'a> {
    pub label: &'a str,
    pub description: &'a str,
    pub reason: Option<&'a str>,
    pub sequence: u64,
}

pub(super) fn observed_remains<'a>(
    state: &'a SimulationState,
    body: &PlayerObservedBody<'_>,
    observed: &ObservedBody,
) -> Option<&'a Entity> {
    observed.remains_phase?;
    let target = state.physical.entities.get(body.source_id)?;
    (target.physical_life() == body.physical_life && rules::applies(target)).then_some(target)
}

pub(super) fn offer<'a>(
    state: &'a SimulationState,
    actor: &Entity,
    target: &Entity,
    has_tool: &mut Option<bool>,
) -> Result<RuntimeHarvestOffer<'a>, RuntimeError> {
    let mut reason = crate::projectile::held_posture_refusal(&state.installed, actor)
        .map_err(failure)?;
    if reason.is_none() {
        reason = crate::consumption::action_problem(
            &state.installed,
            actor,
            state.physical.header.paused,
        )
            .map_err(failure)?
            .map(|problem| problem.message.as_str());
    }
    if reason.is_none() {
        if !rules::fresh(target) {
            reason = Some(rules::UNAVAILABLE);
        } else {
            if has_tool.is_none() {
                *has_tool =
                    Some(rules::has_cutting_point(state, &actor.id, || Ok(())).map_err(failure)?);
            }
            if *has_tool == Some(false) {
                reason = Some(rules::MISSING_TOOL);
            }
        }
    }
    Ok(RuntimeHarvestOffer {
        label: rules::LABEL,
        description: rules::DESCRIPTION,
        reason,
        sequence: state.physical.header.sequence,
    })
}
