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
    pub standing_exposure: Vec<(EntityHandle, f64)>,
    pub(in crate::time) aims: Option<Box<super::movement::AimTracks>>,
    pub(in crate::time) strikes: Option<super::projectiles::melee::StrikeBoundaries>,
    _reservation: ByteReservation,
}
impl SliceActions {
    pub(in crate::time) fn at_strike_boundary(
        core: &CoreMutation<'_>,
        strikes: super::projectiles::melee::StrikeBoundaries,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let mut storage = budget.reserve(size_of::<Self>() + map_storage::<EntityHandle, CapturedWork>(strikes.entities().count())
            .ok_or(ExecutionError::Capacity)?)?;
        let mut working = IndexMap::with_capacity(strikes.entities().count());
        for handle in strikes.entities() {
            if let Some(body) = core.state.physical.entities.resolve(handle)
                && let Some(action) = body.actor.as_ref()
                .and_then(|actor| actor.action.as_ref())
                .filter(|action| action.strike_phase == Some(crate::contact::StrikePhase::Active))
            {
                storage.resize(storage.bytes().checked_add(action.id.len()).ok_or(ExecutionError::Capacity)?)?;
                working.insert(handle, CapturedWork {
                    id: action.id.clone(),
                    rate: crate::movement::work_rate::work_rate(core.state, body, &action.kind)?,
                });
            }
        }
        Ok(Self {
            working,
            approaching: Vec::new(),
            standing_exposure: Vec::new(),
            aims: None,
            strikes: Some(strikes),
            _reservation: storage,
        })
    }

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
        let mut standing_exposure = Vec::new();
        let wetness = core
            .state
            .climate()
            .map(|climate| climate.body.wetness.as_str());
        for handle in participants.actors() {
            let Some(entity) = core.state.physical.entities.resolve(*handle) else {
                continue;
            };
            let Some(actor) = entity.actor.as_ref().filter(|actor| actor.alive) else {
                continue;
            };
            // Reuse the active roster; only remember wet feet. Ground motions
            // replace this static sample with their checked trajectory.
            if let Some((point, support)) = entity.world_support()
                && let (Some(wetness), Some(qualities)) = (wetness, &actor.attributes)
                && qualities.contains_key(wetness)
            {
                let rate = core
                    .state
                    .installed
                    .geometry
                    .travel
                    .at(support, point)
                    .wetness_per_second;
                if rate > 0. {
                    if standing_exposure.len() == standing_exposure.capacity() {
                        let extra = standing_exposure.len().max(4);
                        reservation.resize(
                            reservation.bytes() + extra * size_of::<(EntityHandle, f64)>(),
                        )?;
                        standing_exposure.reserve_exact(extra);
                    }
                    standing_exposure.push((*handle, rate));
                }
            }
            let Some(action) = actor.action.as_ref().filter(|_| !actor.incapacitated) else {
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
                    || action.is_guard() || action.is_coaching() || action.is_visual_monitor() || action.is_treating_injury())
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
            standing_exposure,
            aims,
            strikes: None,
            _reservation: reservation,
        })
    }
}
