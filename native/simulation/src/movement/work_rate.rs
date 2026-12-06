//! One read of authored throughput for hands-on work. Saved progress is in
//! nominal work seconds; predictions divide by the rate used to earn it.
use crate::execution::ExecutionError;
use crate::simulation::SimulationState;
use crate::state::Entity;

pub(crate) fn work_rate(
    state: &SimulationState,
    actor: &Entity,
    action_kind: &str,
) -> Result<f64, ExecutionError> {
    let Some((profile, nourishment)) = crate::body::nourishment_profile(&state.installed, actor)
    else {
        return Ok(1.0);
    };
    if !profile.work_phases.iter().any(|phase| phase == action_kind) {
        return Ok(1.0);
    }
    let recovering = state
        .installed
        .status_read(&state.physical)
        .nourishment_recovering(actor)?;
    Ok(profile.tier_for_span(nourishment.deficit_seconds, recovering).work_factor)
}
