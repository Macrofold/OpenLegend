//! Actual action buffers and their host custody move together. These guards are
//! neither saved state nor another action representation/mutation authority.
use super::*;
use crate::attack_execution::AttackExecutionState;
use crate::execution::{ActionRouteWrite, ExecutionError};
use crate::host::retained_size::{HeapBytes, heap_sum};
use crate::host::{ByteBudget, ByteReservation, ResidentReservation};
use crate::reception::combat_observation::AttackObservers;
use std::sync::{Arc, OnceLock, Weak};

impl HeapBytes for Yield {
    fn heap_bytes(&self) -> Option<usize> {
        Some(self.definition_id.capacity())
    }
}
impl HeapBytes for NavigationRequest {
    fn heap_bytes(&self) -> Option<usize> {
        heap_sum([
            self.wait.heap_bytes()?,
            self.from.heap_bytes()?,
            self.destinations.heap_bytes()?,
            self.remaining.heap_bytes()?,
            self.approach.heap_bytes()?,
            self.body.id.capacity(),
        ])
    }
}
impl HeapBytes for NavigationPending {
    fn heap_bytes(&self) -> Option<usize> {
        heap_sum([self.request.heap_bytes()?, self.failure.heap_bytes()?])
    }
}
impl HeapBytes for crate::native_response::NativeLocomotion {
    fn heap_bytes(&self) -> Option<usize> {
        heap_sum([
            self.profile.heap_bytes()?,
            self.locomotion.capacity(),
            self.episode_id.heap_bytes()?,
        ])
    }
}
impl HeapBytes for Action {
    fn heap_bytes(&self) -> Option<usize> {
        // Installation and all selected writers refuse the actual unconverted
        // families. Their payload can never disappear from an allocation estimate.
        if self.has_unconverted_fields() {
            return None;
        }
        heap_sum([
            self.monitor.heap_bytes()?,
            self.native_locomotion.heap_bytes()?,
            self.ground_wait.heap_bytes()?,
            self.strike_motion.heap_bytes()?,
            self.ranged.heap_bytes()?,
            self.evasion.heap_bytes()?,
            self.ranged_policy_pin.heap_bytes()?,
            self.guard.heap_bytes()?,
            self.competence_pin.heap_bytes()?,
            self.coaching_episode_id.heap_bytes()?,
            self.weapon_item_id.heap_bytes()?,
            self.contact_weapon_digest.heap_bytes()?,
            self.ammo_item_id.heap_bytes()?,
            self.lethal_permission.heap_bytes()?,
            self.attack_observers.heap_bytes()?,
            self.attack_execution.heap_bytes()?,
            self.follow.heap_bytes()?,
            self.feeding.heap_bytes()?,
            self.gathering.heap_bytes()?,
            self.material_permission.heap_bytes()?,
            self.assembly_phase.heap_bytes()?,
            self.hearth_work.heap_bytes()?,
            self.scenery_work.heap_bytes()?,
            self.assembly_work.heap_bytes()?,
            self.construction_grant.heap_bytes()?,
            self.gate_work.heap_bytes()?,
            self.work_approach.heap_bytes()?,
            self.boundary_impact.heap_bytes()?,
            self.fishing.heap_bytes()?,
            self.food_preparation.heap_bytes()?,
            self.recipe_id.heap_bytes()?,
            self.scar_id.heap_bytes()?,
            self.injury_treatment.heap_bytes()?,
            self.recipe_pin.heap_bytes()?,
            self.manufacture_tools.heap_bytes()?,
            self.material_origin_ids.heap_bytes()?,
            self.heat_id.heap_bytes()?,
            self.item_id.heap_bytes()?,
            self.id.capacity(),
            self.kind.capacity(),
            self.stage.capacity(),
            self.target_id.heap_bytes()?,
            self.destination.heap_bytes()?,
            self.approach_site.heap_bytes()?,
            self.approach.heap_bytes()?,
            self.path.heap_bytes()?,
            self.navigation.heap_bytes()?,
            self.attribute_id.heap_bytes()?,
            self.definition_id.heap_bytes()?,
            self.resource_definition.heap_bytes()?,
            self.consumed.heap_bytes()?,
        ])
    }
}
impl HeapBytes for ActionRouteWrite {
    fn heap_bytes(&self) -> Option<usize> {
        heap_sum([
            self.path.heap_bytes()?,
            self.navigation.heap_bytes()?,
            self.stage.capacity(),
        ])
    }
}
fn heap<T: HeapBytes>(value: &T) -> Result<usize, ExecutionError> {
    value.heap_bytes().ok_or(ExecutionError::UnsupportedFamily)
}

// These are the independently replaced buffer graphs of one action. A route
// update moves only its path/navigation/stage guards; immutable before-images
// keep their existing shared candidate pins. No pinned guard is resized/split.
pub(crate) struct ActionStorage {
    base: crate::host::ResidentReservation,
    route: ActionRouteStorage,
    follow: Option<crate::host::ResidentReservation>,
    ground_wait: Option<crate::host::ResidentReservation>,
    strike_motion: Option<crate::host::ResidentReservation>,
    attack_observers: Option<crate::host::ResidentReservation>,
    attack_execution: Option<crate::host::ResidentReservation>,
}
pub(crate) struct ActionRouteStorage {
    // Derived display quote beyond the first waypoint. It moves with this
    // route and is invalidated whenever even its path alone is replaced.
    quote: std::sync::OnceLock<(f64, f64)>,
    path: crate::host::ResidentReservation,
    navigation: NavigationStorage,
    stage: crate::host::ResidentReservation,
}
pub(crate) struct NavigationStorage {
    record: ResidentReservation,
    // The sole strong reference follows the navigation before-image through
    // rollback. Only committing a replacement or removal retires a search.
    lifetime: OnceLock<Arc<ResidentReservation>>,
}
impl From<ResidentReservation> for NavigationStorage {
    fn from(record: ResidentReservation) -> Self {
        Self { record, lifetime: OnceLock::new() }
    }
}
impl ActionRouteStorage {
    fn from_storage(
        value: &ActionRouteWrite,
        mut storage: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let path = heap(&value.path)?;
        let navigation = heap(&value.navigation)?;
        let stage = value.stage.capacity();
        let total = heap_sum([path, navigation, stage]).ok_or(ExecutionError::Capacity)?;
        if storage.bytes() < total {
            return Err(ExecutionError::Capacity);
        }
        storage.resize(total)?;
        Ok(Self {
            quote: Default::default(),
            path: budget.adopt_record(storage.split_off(path)?)?,
            navigation: budget.adopt_record(storage.split_off(navigation)?)?.into(),
            stage: budget.adopt_record(storage)?,
        })
    }
    fn install(action: &Action, budget: &ByteBudget) -> Result<Self, ExecutionError> {
        Ok(Self {
            quote: Default::default(),
            path: budget.reserve_record(heap(&action.path)?)?,
            navigation: budget.reserve_record(heap(&action.navigation)?)?.into(),
            stage: budget.reserve_record(action.stage.capacity())?,
        })
    }
    pub(crate) fn is_funded_by(&self, budget: &ByteBudget) -> bool {
        [&self.path, &self.navigation.record, &self.stage]
            .iter()
            .all(|guard| budget.resident().owns(guard))
    }
    fn retain(&self, budget: &ByteBudget) -> Result<(), ExecutionError> {
        budget.retain_record(&self.path)?;
        budget.retain_record(&self.navigation.record)?;
        budget.retain_record(&self.stage)?;
        Ok(())
    }
}
impl ActionStorage {
    fn from_storage(
        value: &Action,
        mut storage: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let total = heap(value)?;
        if storage.bytes() < total {
            return Err(ExecutionError::Capacity);
        }
        storage.resize(total)?;
        let path = heap(&value.path)?;
        let navigation = heap(&value.navigation)?;
        let stage = value.stage.capacity();
        let ground_wait = value
            .ground_wait
            .as_ref()
            .map(|wait| {
                budget
                    .adopt_record(storage.split_off(heap(wait)?)?)
                    .map_err(ExecutionError::from)
            })
            .transpose()?;
        let follow = value
            .follow
            .as_ref()
            .map(|state| {
                budget
                    .adopt_record(storage.split_off(heap(state)?)?)
                    .map_err(ExecutionError::from)
            })
            .transpose()?;
        let strike_motion = value
            .strike_motion
            .as_ref()
            .map(|motion| {
                budget
                    .adopt_record(storage.split_off(heap(motion)?)?)
                    .map_err(ExecutionError::from)
            })
            .transpose()?;
        let attack_execution = value.attack_execution.as_ref().map(|execution| {
            budget.adopt_record(storage.split_off(heap(execution)?)?).map_err(ExecutionError::from)
        }).transpose()?;
        let attack_observers = value
            .attack_observers
            .as_ref()
            .map(|observers| {
                budget
                    .adopt_record(storage.split_off(heap(observers)?)?)
                    .map_err(ExecutionError::from)
            })
            .transpose()?;
        Ok(Self {
            route: ActionRouteStorage {
                quote: Default::default(),
                path: budget.adopt_record(storage.split_off(path)?)?,
                navigation: budget.adopt_record(storage.split_off(navigation)?)?.into(),
                stage: budget.adopt_record(storage.split_off(stage)?)?,
            },
            base: budget.adopt_record(storage)?,
            strike_motion,
            attack_observers,
            attack_execution,
            follow,
            ground_wait,
        })
    }
    pub(crate) fn is_funded_by(&self, budget: &ByteBudget) -> bool {
        budget.resident().owns(&self.base)
            && self.route.is_funded_by(budget)
            && self
                .attack_execution
                .as_ref()
                .is_none_or(|storage| budget.resident().owns(storage))
            && self
                .ground_wait
                .as_ref()
                .is_none_or(|storage| budget.resident().owns(storage))
            && self
                .follow
                .as_ref()
                .is_none_or(|storage| budget.resident().owns(storage))
            && self
                .attack_observers
                .as_ref()
                .is_none_or(|storage| budget.resident().owns(storage))
            && self
                .strike_motion
                .as_ref()
                .is_none_or(|storage| budget.resident().owns(storage))
    }
    pub(crate) fn retain(&self, budget: &ByteBudget) -> Result<(), ExecutionError> {
        budget.retain_record(&self.base)?;
        if let Some(storage) = &self.ground_wait {
            budget.retain_record(storage)?;
        }
        if let Some(storage) = &self.follow {
            budget.retain_record(storage)?;
        }
        if let Some(storage) = &self.strike_motion {
            budget.retain_record(storage)?;
        }
        if let Some(storage) = &self.attack_observers {
            budget.retain_record(storage)?;
        }
        if let Some(storage) = &self.attack_execution {
            budget.retain_record(storage)?;
        }
        self.route.retain(budget)
    }
}
pub(crate) struct FundedAction {
    pub value: Action,
    pub storage: ActionStorage,
}
impl FundedAction {
    pub(crate) fn from_storage(
        value: Action,
        storage: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let storage = ActionStorage::from_storage(&value, storage, budget)?;
        Ok(Self { value, storage })
    }
}
impl std::ops::Deref for FundedAction {
    type Target = Action;
    fn deref(&self) -> &Action {
        &self.value
    }
}
pub(crate) struct FundedActionFollow {
    pub value: crate::movement::follow::FollowState,
    storage: crate::host::ResidentReservation,
}
impl FundedActionFollow {
    pub(crate) fn from_storage(
        value: crate::movement::follow::FollowState,
        mut storage: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let bytes = heap(&value)?;
        if storage.bytes() < bytes {
            return Err(ExecutionError::Capacity);
        }
        storage.resize(bytes)?;
        Ok(Self { value, storage: budget.adopt_record(storage)? })
    }
}
pub(crate) struct FundedActionRoute {
    pub value: ActionRouteWrite,
    pub storage: ActionRouteStorage,
}
impl FundedActionRoute {
    pub(crate) fn from_storage(
        value: ActionRouteWrite,
        storage: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let storage = ActionRouteStorage::from_storage(&value, storage, budget)?;
        Ok(Self { value, storage })
    }
}
pub(crate) struct FundedActionPath {
    pub value: Vec<SurfacePoint>,
    pub storage: crate::host::ResidentReservation,
}
impl FundedActionPath {
    pub(crate) fn from_storage(
        value: Vec<SurfacePoint>,
        mut storage: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let bytes = heap(&value)?;
        if storage.bytes() < bytes {
            return Err(ExecutionError::Capacity);
        }
        storage.resize(bytes)?;
        Ok(Self {
            value,
            storage: budget.adopt_record(storage)?,
        })
    }
}
pub(crate) struct FundedActionNavigation {
    pub value: Option<NavigationPending>,
    pub storage: NavigationStorage,
}

pub(crate) struct FundedAttackExecution {
    value: Box<AttackExecutionState>,
    storage: crate::host::ResidentReservation,
}

impl FundedAttackExecution {
    pub(crate) fn from_storage(
        value: Box<AttackExecutionState>,
        mut storage: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let bytes = heap(&value)?;
        if storage.bytes() < bytes {
            return Err(ExecutionError::Capacity);
        }
        storage.resize(bytes)?;
        Ok(Self { value, storage: budget.adopt_record(storage)? })
    }
}

pub(crate) struct FundedAttackObservers {
    value: AttackObservers,
    storage: crate::host::ResidentReservation,
}

impl FundedAttackObservers {
    pub(crate) fn from_storage(
        value: AttackObservers,
        mut storage: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let bytes = heap(&value)?;
        if storage.bytes() < bytes {
            return Err(ExecutionError::Capacity);
        }
        storage.resize(bytes)?;
        Ok(Self {
            value,
            storage: budget.adopt_record(storage)?,
        })
    }
}

pub(crate) struct FundedStrikeMotion {
    pub value: Box<crate::contact::StrikeMotion>,
    storage: crate::host::ResidentReservation,
}

impl FundedStrikeMotion {
    pub(crate) fn from_storage(
        value: Box<crate::contact::StrikeMotion>,
        mut workspace: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let bytes = heap(&value)?;
        if workspace.bytes() < bytes {
            return Err(ExecutionError::Capacity);
        }
        workspace.resize(bytes)?;
        Ok(Self {
            value,
            storage: budget.adopt_record(workspace)?,
        })
    }
}
impl FundedActionNavigation {
    pub(crate) fn from_storage(
        value: Option<NavigationPending>,
        mut storage: ByteReservation,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let bytes = heap(&value)?;
        if storage.bytes() < bytes {
            return Err(ExecutionError::Capacity);
        }
        storage.resize(bytes)?;
        Ok(Self {
            value,
            storage: budget.adopt_record(storage)?.into(),
        })
    }
}

impl EntityStore {
    pub(crate) fn fund_installed_actions(
        &mut self,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        for slot in &mut self.slots {
            if slot.action_storage.is_some() {
                return Err(ExecutionError::Invariant);
            }
            if let Some(action) = slot
                .entity
                .as_ref()
                .and_then(|e| e.actor.as_ref())
                .and_then(|a| a.action.as_ref())
            {
                let route = ActionRouteStorage::install(action, budget)?;
                let other = heap(action)?
                    .checked_sub(
                        heap_sum([
                            heap(&action.path)?,
                            heap(&action.follow)?,
                            heap(&action.ground_wait)?,
                            heap(&action.navigation)?,
                            action.stage.capacity(),
                            heap(&action.strike_motion)?,
                            heap(&action.attack_observers)?,
                            heap(&action.attack_execution)?,
                        ])
                        .ok_or(ExecutionError::Capacity)?,
                    )
                    .ok_or(ExecutionError::Capacity)?;
                slot.action_storage = Some(ActionStorage {
                    base: budget.reserve_record(other)?,
                    route,
                    ground_wait: action
                        .ground_wait
                        .as_ref()
                        .map(|wait| {
                            budget
                                .reserve_record(heap(wait)?)
                                .map_err(ExecutionError::from)
                        })
                        .transpose()?,
                    follow: action
                        .follow
                        .as_ref()
                        .map(|state| {
                            budget
                                .reserve_record(heap(state)?)
                                .map_err(ExecutionError::from)
                        })
                        .transpose()?,
                    attack_execution: action
                        .attack_execution
                        .as_ref()
                        .map(|execution| {
                            budget
                                .reserve_record(heap(execution)?)
                                .map_err(ExecutionError::from)
                        })
                        .transpose()?,
                    attack_observers: action
                        .attack_observers
                        .as_ref()
                        .map(|observers| {
                            budget
                                .reserve_record(heap(observers)?)
                                .map_err(ExecutionError::from)
                        })
                        .transpose()?,
                    strike_motion: action
                        .strike_motion
                        .as_ref()
                        .map(|motion| {
                            budget
                                .reserve_record(heap(motion)?)
                                .map_err(ExecutionError::from)
                        })
                        .transpose()?,
                });
            }
        }
        Ok(())
    }
    pub(crate) fn route_quote(&self, id: &str) -> Option<&std::sync::OnceLock<(f64, f64)>> {
        Some(&self.action_storage(self.handle(id)?).ok()?.route.quote)
    }

    /// Walking became slower or quicker somewhere. A derived value, so nothing to undo.
    pub(crate) fn forget_route_quotes(&mut self) {
        for storage in self.slots.iter_mut().filter_map(|slot| slot.action_storage.as_mut()) {
            storage.route.quote.take();
        }
    }

    pub(crate) const NAVIGATION_LIFETIME_BYTES: usize =
        size_of::<ResidentReservation>() + 2 * size_of::<usize>();

    /// Allocate once for a dispatched search. Its ticket funds the weak
    /// reference's backing allocation even after the navigation is removed.
    pub(crate) fn navigation_lifetime(
        &self,
        id: &str,
        budget: &ByteBudget,
    ) -> Result<Weak<ResidentReservation>, ExecutionError> {
        let handle = self.handle(id).ok_or(ExecutionError::MissingEntity)?;
        let lifetime = &self.action_storage(handle)?.route.navigation.lifetime;
        let owner = match lifetime.get() {
            Some(owner) => owner,
            None => {
                let storage = budget.resident().reserve(Self::NAVIGATION_LIFETIME_BYTES)?;
                lifetime.get_or_init(|| Arc::new(storage))
            }
        };
        Ok(Arc::downgrade(owner))
    }
    pub(crate) fn action_storage(
        &self,
        handle: EntityHandle,
    ) -> Result<&ActionStorage, ExecutionError> {
        self.slots
            .get(handle.slot)
            .filter(|s| s.generation == handle.generation)
            .and_then(|s| s.action_storage.as_ref())
            .ok_or(ExecutionError::Invariant)
    }
    fn action_storage_mut(
        &mut self,
        handle: EntityHandle,
    ) -> Result<&mut ActionStorage, ExecutionError> {
        self.slots
            .get_mut(handle.slot)
            .filter(|s| s.generation == handle.generation)
            .and_then(|s| s.action_storage.as_mut())
            .ok_or(ExecutionError::Invariant)
    }
    pub(crate) fn retain_action_path(
        &self,
        handle: EntityHandle,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        budget.retain_record(&self.action_storage(handle)?.route.path)?;
        Ok(())
    }
    pub(crate) fn retain_action_navigation(
        &self,
        handle: EntityHandle,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        budget.retain_record(&self.action_storage(handle)?.route.navigation.record)?;
        Ok(())
    }
    pub(crate) fn retain_action_route(
        &self,
        handle: EntityHandle,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        self.action_storage(handle)?.route.retain(budget)
    }

    /// Move the old wait and its exact resident allocation into the action journal.
    pub(crate) fn swap_ground_wait(
        &mut self,
        handle: EntityHandle,
        action_id: &str,
        next: Option<(Box<GroundWait>, crate::host::ResidentReservation)>,
    ) -> Result<Option<(Box<GroundWait>, crate::host::ResidentReservation)>, ExecutionError> {
        let slot = self
            .slots
            .get_mut(handle.slot)
            .filter(|slot| slot.generation == handle.generation)
            .ok_or(ExecutionError::MissingEntity)?;
        let action = slot
            .entity
            .as_mut()
            .and_then(|entity| entity.actor.as_mut())
            .and_then(|actor| actor.action.as_mut())
            .filter(|action| action.id == action_id)
            .ok_or(ExecutionError::Invariant)?;
        let storage = &mut slot
            .action_storage
            .as_mut()
            .ok_or(ExecutionError::Invariant)?
            .ground_wait;
        if action.ground_wait.is_some() != storage.is_some() {
            return Err(ExecutionError::Invariant);
        }
        let old = action.ground_wait.take().zip(storage.take());
        if let Some((wait, guard)) = next {
            action.ground_wait = Some(wait);
            *storage = Some(guard);
        }
        Ok(old)
    }

    pub(crate) fn retain_ground_wait(
        &self,
        handle: EntityHandle,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        if let Some(storage) = &self.action_storage(handle)?.ground_wait {
            budget.retain_record(storage)?;
        }
        Ok(())
    }

    pub(crate) fn retain_action_follow(
        &self,
        handle: EntityHandle,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let storage = self.action_storage(handle)?.follow.as_ref().ok_or(ExecutionError::Invariant)?;
        budget.retain_record(storage)?;
        Ok(())
    }

    pub(crate) fn swap_action_follow(
        &mut self,
        handle: EntityHandle,
        action_id: &str,
        next: FundedActionFollow,
    ) -> Result<FundedActionFollow, ExecutionError> {
        let slot = self.slots.get_mut(handle.slot)
            .filter(|slot| slot.generation == handle.generation)
            .ok_or(ExecutionError::MissingEntity)?;
        let action = slot.entity.as_mut().and_then(|entity| entity.actor.as_mut())
            .and_then(|actor| actor.action.as_mut()).filter(|action| action.id == action_id)
            .ok_or(ExecutionError::Invariant)?;
        let value = action.follow.as_mut().ok_or(ExecutionError::Invariant)?;
        let storage = slot.action_storage.as_mut().and_then(|storage| storage.follow.as_mut())
            .filter(|storage| storage.shares_owner(&next.storage))
            .ok_or(ExecutionError::Invariant)?;
        Ok(FundedActionFollow {
            value: std::mem::replace(value, next.value),
            storage: std::mem::replace(storage, next.storage),
        })
    }

    pub(crate) fn retain_attack_observers(
        &self,
        handle: EntityHandle,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        if let Some(storage) = &self.action_storage(handle)?.attack_observers {
            budget.retain_record(storage)?;
        }
        Ok(())
    }

    pub(crate) fn swap_attack_observers(
        &mut self,
        handle: EntityHandle,
        action_id: &str,
        next: Option<FundedAttackObservers>,
        budget: &ByteBudget,
    ) -> Result<Option<FundedAttackObservers>, ExecutionError> {
        let slot = self
            .slots
            .get_mut(handle.slot)
            .filter(|slot| slot.generation == handle.generation)
            .ok_or(ExecutionError::MissingEntity)?;
        let action = slot
            .entity
            .as_mut()
            .and_then(|entity| entity.actor.as_mut())
            .and_then(|actor| actor.action.as_mut())
            .filter(|action| action.id == action_id)
            .ok_or(ExecutionError::Invariant)?;
        let storage = &mut slot
            .action_storage
            .as_mut()
            .ok_or(ExecutionError::Invariant)?
            .attack_observers;
        if action.attack_observers.is_some() != storage.is_some()
            || next
                .as_ref()
                .is_some_and(|body| !budget.resident().owns(&body.storage))
        {
            return Err(ExecutionError::Invariant);
        }
        let (next, custody) = next
            .map(|body| (Some(body.value), Some(body.storage)))
            .unwrap_or_default();
        let before = std::mem::replace(&mut action.attack_observers, next);
        let before_storage = std::mem::replace(storage, custody);
        Ok(before
            .zip(before_storage)
            .map(|(value, storage)| FundedAttackObservers { value, storage }))
    }

    pub(crate) fn retain_attack_execution(
        &self,
        handle: EntityHandle,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        if let Some(storage) = &self.action_storage(handle)?.attack_execution {
            budget.retain_record(storage)?;
        }
        Ok(())
    }

    pub(crate) fn swap_attack_execution(
        &mut self,
        handle: EntityHandle,
        action_id: &str,
        next: FundedAttackExecution,
        budget: &ByteBudget,
    ) -> Result<FundedAttackExecution, ExecutionError> {
        let slot = self.slots.get_mut(handle.slot)
            .filter(|slot| slot.generation == handle.generation)
            .ok_or(ExecutionError::MissingEntity)?;
        let value = slot.entity.as_mut().and_then(|entity| entity.actor.as_mut())
            .and_then(|actor| actor.action.as_mut())
            .filter(|action| action.id == action_id)
            .and_then(|action| action.attack_execution.as_mut())
            .ok_or(ExecutionError::Invariant)?;
        let storage = slot.action_storage.as_mut().and_then(|storage| storage.attack_execution.as_mut())
            .filter(|storage| storage.shares_owner(&next.storage) && budget.resident().owns(storage))
            .ok_or(ExecutionError::Invariant)?;
        Ok(FundedAttackExecution {
            value: std::mem::replace(value, next.value),
            storage: std::mem::replace(storage, next.storage),
        })
    }

    pub(crate) fn retain_strike_motion(
        &self,
        handle: EntityHandle,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        if let Some(storage) = &self.action_storage(handle)?.strike_motion {
            budget.retain_record(storage)?;
        }
        Ok(())
    }

    pub(crate) fn swap_funded_strike_motion(
        &mut self,
        handle: EntityHandle,
        action_id: &str,
        next: Option<FundedStrikeMotion>,
        budget: &ByteBudget,
    ) -> Result<Option<FundedStrikeMotion>, ExecutionError> {
        let slot = self
            .slots
            .get_mut(handle.slot)
            .filter(|slot| slot.generation == handle.generation)
            .ok_or(ExecutionError::MissingEntity)?;
        let action = slot
            .entity
            .as_mut()
            .and_then(|entity| entity.actor.as_mut())
            .and_then(|actor| actor.action.as_mut())
            .filter(|action| action.id == action_id)
            .ok_or(ExecutionError::Invariant)?;
        let storage = &mut slot
            .action_storage
            .as_mut()
            .ok_or(ExecutionError::Invariant)?
            .strike_motion;
        if action.strike_motion.is_some() != storage.is_some()
            || next
                .as_ref()
                .is_some_and(|motion| !budget.resident().owns(&motion.storage))
        {
            return Err(ExecutionError::Invariant);
        }
        let (next, custody) = next
            .map(|motion| (Some(motion.value), Some(motion.storage)))
            .unwrap_or_default();
        let before = std::mem::replace(&mut action.strike_motion, next);
        let before_storage = std::mem::replace(storage, custody);
        Ok(before
            .zip(before_storage)
            .map(|(value, storage)| FundedStrikeMotion { value, storage }))
    }
    pub(crate) fn swap_action_path_storage(
        &mut self,
        handle: EntityHandle,
        after: crate::host::ResidentReservation,
        bytes: usize,
    ) -> Result<crate::host::ResidentReservation, ExecutionError> {
        let route = &mut self.action_storage_mut(handle)?.route;
        route.quote.take();
        let old = &mut route.path;
        if old.bytes() < bytes || !old.shares_owner(&after) {
            return Err(ExecutionError::Invariant);
        }
        Ok(std::mem::replace(old, after))
    }
    pub(crate) fn swap_action_navigation_storage(
        &mut self,
        handle: EntityHandle,
        after: NavigationStorage,
        bytes: usize,
    ) -> Result<NavigationStorage, ExecutionError> {
        let old = &mut self.action_storage_mut(handle)?.route.navigation;
        if old.record.bytes() < bytes || !old.record.shares_owner(&after.record) {
            return Err(ExecutionError::Invariant);
        }
        Ok(std::mem::replace(old, after))
    }
    pub(crate) fn swap_action_route_storage(
        &mut self,
        handle: EntityHandle,
        after: ActionRouteStorage,
    ) -> Result<ActionRouteStorage, ExecutionError> {
        let old = &mut self.action_storage_mut(handle)?.route;
        if !old.path.shares_owner(&after.path)
            || !old.navigation.record.shares_owner(&after.navigation.record)
            || !old.stage.shares_owner(&after.stage)
        {
            return Err(ExecutionError::Invariant);
        }
        Ok(std::mem::replace(old, after))
    }
    pub(crate) fn swap_funded_action(
        &mut self,
        handle: EntityHandle,
        after: Option<FundedAction>,
    ) -> Result<Option<FundedAction>, ExecutionError> {
        let slot = self
            .slots
            .get_mut(handle.slot)
            .filter(|s| s.generation == handle.generation)
            .ok_or(ExecutionError::MissingEntity)?;
        let actor = slot
            .entity
            .as_mut()
            .and_then(|e| e.actor.as_mut())
            .ok_or(ExecutionError::MissingActor)?;
        if actor.action.is_some() != slot.action_storage.is_some() {
            return Err(ExecutionError::Invariant);
        }
        let (value, storage) = after
            .map(|a| (Some(a.value), Some(a.storage)))
            .unwrap_or((None, None));
        let before = std::mem::replace(&mut actor.action, value);
        let old = std::mem::replace(&mut slot.action_storage, storage);
        Ok(before
            .zip(old)
            .map(|(value, storage)| FundedAction { value, storage }))
    }
}
