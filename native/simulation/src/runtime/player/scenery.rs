//! What a player can do to one tree, stump or rock, and why not.
//!
//! The map's objects are public, so an ID from the client needs no private reference. The
//! command checks everything again when it starts.
//! docs/projects/destructible-environment-tech-design.md#player-choices
use super::*;
use crate::scenery::{self, Binding, Manner};

pub struct RuntimeSceneryOffer<'a> {
    pub category: &'a str,
    pub label: &'a str,
    pub description: &'a str,
    /// Game seconds left with the best thing they carry for it.
    pub seconds: Option<f64>,
    pub reason: Option<&'a str>,
    /// A second choice, offered when every side would drop it on a building.
    pub anyway: Option<(&'a str, &'a str)>,
    pub sequence: u64,
}

impl NativeWorldSession {
    pub fn with_player_scenery_offer<T>(
        &self,
        account: &str,
        actor: &str,
        target: &str,
        use_offer: impl FnOnce(RuntimeSceneryOffer<'_>) -> Result<T, RuntimeError>,
    ) -> Result<Option<T>, RuntimeError> {
        self.require_active()?;
        let simulation = self.session.accepted().map_err(failure)?;
        simulation.require_player_read(account, actor).map_err(failure)?;
        let _lease = self.session.fence().begin_publication().map_err(failure)?;
        let state = &simulation.state;
        let Some(rules) = scenery::rules(&state.installed) else {
            return Ok(None);
        };
        let Some(object) = scenery::object(&state.installed, &state.physical, target) else {
            return Ok(None);
        };
        let Some(work) = &object.kind.work else {
            return Ok(None);
        };
        let body = state.physical.entities.get(actor)
            .ok_or_else(|| failure("scenery actor unavailable"))?;
        let speed = scenery::speed(state, actor, work, Manner::Steady).map_err(failure)?;
        let mut reason = crate::projectile::held_posture_refusal(&state.installed, body)
            .map_err(failure)?;
        if reason.is_none() {
            reason = crate::consumption::action_problem(
                &state.installed,
                body,
                state.physical.header.paused,
            )
            .map_err(failure)?
            .map(|problem| problem.message.as_str());
        }
        if reason.is_none() {
            reason = if object.falling() {
                Some(&rules.refusals.falling.message)
            } else if speed.is_none() {
                Some(work.needs.as_str())
            } else {
                None
            };
        }
        let mut anyway = None;
        if reason.is_none()
            && let Some(falls) = &work.falls
        {
            let mut binding = Binding {
                target: target.into(),
                kind: object.kind_id.into(),
                point: None,
                manner: Manner::Steady,
            };
            if scenery::work_points(state, body, &binding).map_err(failure)?.is_empty() {
                binding.manner = Manner::Anyway;
                let reachable = !scenery::work_points(state, body, &binding).map_err(failure)?.is_empty();
                reason = Some(if reachable {
                    &rules.refusals.building.message
                } else {
                    &rules.refusals.unreachable.message
                });
                anyway = reachable
                    .then_some((falls.anyway_label.as_str(), falls.anyway_description.as_str()));
            }
        }
        use_offer(RuntimeSceneryOffer {
            category: &rules.category,
            label: &work.title,
            description: &work.description,
            seconds: speed.map(|speed| object.seconds_left(work, speed)),
            reason,
            anyway,
            sequence: state.physical.header.sequence,
        })
        .map(Some)
    }
}
