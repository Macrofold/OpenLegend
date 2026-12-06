//! Bind endpoint work to actions already working at the slice's start. Arrival
//! after motion cannot give newly started work any of that elapsed interval.
//! See docs/simulation-time.md#native-interval-contract.
use super::NativeParticipants;
use super::input::PreparedSteering;
use crate::execution::{CoreMutation, ExecutionError};
use crate::host::retained_size::{heap_sum, map_storage};
use crate::host::{ByteBudget, ByteReservation};
use crate::state::{Action, EntityHandle};

pub(super) fn advances_ground(action: &Action) -> bool {
    action.has_ground_motion() && action.stage == "approaching"
        || action.strike_motion.is_some()
        || action.has_contact_approach()
}
use indexmap::IndexMap;
use std::mem::size_of;

pub(crate) struct CapturedWork {
    pub id: String,
    pub rate: f64,
}

pub(crate) struct SliceActions {
    pub working: IndexMap<EntityHandle, CapturedWork>,
    pub approaching: Vec<EntityHandle>,
    pub(in crate::time) aims: Option<Box<super::movement::AimTracks>>,
    _reservation: ByteReservation,
}
impl SliceActions {
    pub(crate) fn capture(
        core: &CoreMutation<'_>,
        participants: &NativeParticipants,
        steering: &PreparedSteering,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let count = participants.actors().len();
        let mut reservation = budget.reserve(
            heap_sum([
                size_of::<Self>(),
                map_storage::<EntityHandle, CapturedWork>(count).ok_or(ExecutionError::Capacity)?,
                count
                    .checked_mul(size_of::<EntityHandle>())
                    .ok_or(ExecutionError::Capacity)?,
            ])
            .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut working = IndexMap::with_capacity(count);
        let mut approaching = Vec::with_capacity(count);
        let mut aims = None;
        for handle in participants.actors() {
            let Some(entity) = core.state.physical.entities.resolve(*handle) else {
                continue;
            };
            let Some(actor) = entity
                .actor
                .as_ref()
                .filter(|actor| actor.alive && !actor.incapacitated)
            else {
                continue;
            };
            let Some(action) = &actor.action else {
                continue;
            };
            if !action.supported_native_action() || action.has_unconverted_fields() {
                return Err(ExecutionError::UnsupportedFamily);
            }
            if action.ranged.is_some() && action.stage == "working" {
                super::movement::AimTracks::start(
                    core, *handle, entity, action, steering, budget, &mut aims,
                )?;
            }
            let restricted = core
                .state
                .installed
                .capabilities
                .capability_blocked(Some(entity), "locomotion")?;
            if action.follow.is_none()
                && !action.holds_ready_aim()
                && !core.state.physical.coaching.action_waits_for_feedback(action)
                && (action.stage == "working" || action.awaiting_moving_contact())
                && (!restricted
                    || action.kind == "status-effect"
                    || action.is_natural_contact()
                    || action.is_manufacturing()
                    || action.is_guard() || action.is_coaching() || action.is_visual_monitor())
            {
                reservation.resize(
                    reservation
                        .bytes()
                        .checked_add(action.id.len())
                        .ok_or(ExecutionError::Capacity)?,
                )?;
                working.insert(*handle, CapturedWork {
                    id: action.id.clone(),
                    rate: if action.is_visual_monitor() {
                        1.0
                    } else {
                        crate::movement::work_rate::work_rate(core.state, entity, &action.kind)?
                    },
                });
            }
            if (!restricted || action.is_evading()) && advances_ground(action) {
                approaching.push(*handle);
            }
        }
        Ok(Self {
            working,
            approaching,
            aims,
            _reservation: reservation,
        })
    }
}
