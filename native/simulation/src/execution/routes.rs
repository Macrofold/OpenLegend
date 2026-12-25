//! The selected movement family's canonical route fields. Replanning does not
//! replace the actor, its action identity, or unrelated private continuation.
use super::*;
impl PhysicalMutation<'_> {
    /// A traffic retry on unchanged facts touches neither the journal nor the NPC scheduler.
    pub(crate) fn set_ground_wait(
        &mut self,
        handle: EntityHandle,
        action_id: &str,
        next: Option<crate::state::GroundWait>,
    ) -> Result<(), ExecutionError> {
        let owner = self
            .state
            .entities
            .resolve(handle)
            .ok_or(ExecutionError::MissingEntity)?;
        let action = owner
            .actor
            .as_ref()
            .and_then(|actor| actor.action.as_ref())
            .filter(|action| action.id == action_id)
            .ok_or(ExecutionError::Invariant)?;
        if action.ground_wait.as_deref() == next.as_ref() {
            return Ok(());
        }
        let funded = next
            .map(|wait| -> Result<_, ExecutionError> {
                let bytes = size_of::<crate::state::GroundWait>()
                    .checked_add(wait.heap_bytes().ok_or(ExecutionError::Capacity)?)
                    .ok_or(ExecutionError::Capacity)?;
                let guard = self.journal.budget.reserve_record(bytes)?;
                Ok((Box::new(wait), guard))
            })
            .transpose()?;
        let key = UndoKey::GroundWait(handle.slot, handle.generation);
        let first = self.journal.first(&key)?;
        let undo_bytes = if first { 2 * size_of::<Undo>() + action_id.len() } else { 0 };
        self.journal.reserve(size_of::<PhysicalChange>() + owner.id.len() + undo_bytes)?;
        if first {
            self.state.entities.retain_ground_wait(handle, &self.journal.budget)?;
        }
        self.journal.change(PhysicalChange::GroundDeadline { entity_id: owner.id.clone() })?;
        let before = self.state.entities.swap_ground_wait(handle, action_id, funded)?;
        if first {
            self.journal.retain(key, Undo::GroundWait {
                entity: handle,
                action_id: action_id.into(),
                before,
            })?;
        }
        Ok(())
    }
    /// Private sampling is saved route continuation, not a new outward change.
    /// docs/simulation-time.md#native-interval-contract
    pub(crate) fn set_motion_sample_remaining(
        &mut self,
        handle: EntityHandle,
        action_id: &str,
        remaining: f64,
    ) -> Result<(), ExecutionError> {
        if !remaining.is_finite() || remaining <= 0.0 {
            return Err(ExecutionError::Invariant);
        }
        let action = self
            .state
            .entities
            .resolve(handle)
            .and_then(|entity| entity.actor.as_ref())
            .and_then(|actor| actor.action.as_ref())
            .filter(|action| action.id == action_id && action.keeps_motion_sample())
            .ok_or(ExecutionError::Invariant)?;
        let before = action.motion_sample_remaining_metres;
        if before == Some(remaining) {
            return Ok(());
        }
        self.journal
            .reserve(2 * size_of::<Undo>() + action_id.len())?;
        let key = UndoKey::ActionSample(handle.slot, handle.generation);
        if self.journal.first(&key)? {
            self.journal.retain(
                key,
                Undo::ActionSample {
                    entity: handle,
                    action_id: action_id.into(),
                    before,
                },
            )?;
        }
        self.state
            .entities
            .resolve_mut(handle)
            .and_then(|entity| entity.actor.as_mut())
            .and_then(|actor| actor.action.as_mut())
            .filter(|action| action.id == action_id)
            .ok_or(ExecutionError::Invariant)?
            .motion_sample_remaining_metres = Some(remaining);
        Ok(())
    }
    /// Retain the selected action's actual observed movement without replacing
    /// the action or changing the target's physical authority.
    pub(crate) fn set_observed_aim_motion(
        &mut self,
        handle: EntityHandle,
        action_id: &str,
        motion: Option<crate::projectile::ObservedMotion>,
    ) -> Result<(), ExecutionError> {
        if motion.is_some_and(|motion| !motion.valid() || motion.at != self.state.header.sim_time) {
            return Err(ExecutionError::Invariant);
        }
        let before = self.state.entities.resolve(handle)
            .and_then(|entity| entity.actor.as_ref())
            .and_then(|actor| actor.action.as_ref())
            .filter(|action| action.id == action_id && action.stage == "working")
            .and_then(|action| action.ranged.as_ref())
            .ok_or(ExecutionError::Invariant)?
            .observed_motion;
        if before == motion {
            return Ok(());
        }
        self.journal.reserve(2 * size_of::<Undo>() + action_id.len())?;
        let key = UndoKey::ActionAimMotion(handle.slot, handle.generation);
        if self.journal.first(&key)? {
            self.journal.retain(key, Undo::ActionAimMotion {
                entity: handle, action_id: action_id.into(), before,
            })?;
        }
        self.state.entities.resolve_mut(handle)
            .and_then(|entity| entity.actor.as_mut())
            .and_then(|actor| actor.action.as_mut())
            .filter(|action| action.id == action_id)
            .and_then(|action| action.ranged.as_mut())
            .ok_or(ExecutionError::Invariant)?
            .observed_motion = motion;
        Ok(())
    }

    pub(crate) fn clear_action_navigation(
        &mut self,
        id: &str,
        action_id: &str,
    ) -> Result<(), ExecutionError> {
        let handle = self
            .state
            .entities
            .handle(id)
            .ok_or(ExecutionError::MissingEntity)?;
        let action = self
            .state
            .entities
            .resolve(handle)
            .and_then(|entity| entity.actor.as_ref())
            .and_then(|actor| actor.action.as_ref())
            .filter(|action| action.id == action_id)
            .ok_or(ExecutionError::Invariant)?;
        if action.navigation.is_none() {
            return Ok(());
        }
        self.journal.reserve(
            heap_sum([
                2 * size_of::<Undo>(),
                size_of::<PhysicalChange>(),
                action_id.len(),
                id.len(),
            ])
            .ok_or(ExecutionError::Capacity)?,
        )?;
        let key = UndoKey::ActionNavigation(handle.slot, handle.generation);
        let first = self.journal.first(&key)?;
        self.journal.change(PhysicalChange::Navigation {
            entity_id: id.into(),
        })?;
        let storage = self.journal.reservation.split_off(0)?;
        if first {
            self.state
                .entities
                .retain_action_navigation(handle, &self.journal.budget)?;
        }
        let before = action_storage::swap_navigation(
            self.state,
            handle,
            action_id,
            crate::state::FundedActionNavigation::from_storage(
                None,
                storage,
                &self.journal.budget,
            )?,
        )?;
        if first {
            self.journal.retain(
                key,
                Undo::ActionNavigation {
                    entity: handle,
                    action_id: action_id.into(),
                    before,
                },
            )?;
        }
        Ok(())
    }
    pub(crate) fn clear_movement_path(
        &mut self,
        id: &str,
        action_id: &str,
    ) -> Result<(), ExecutionError> {
        let handle = self
            .state
            .entities
            .handle(id)
            .ok_or(ExecutionError::MissingEntity)?;
        let _action = self
            .state
            .entities
            .resolve(handle)
            .and_then(|entity| entity.actor.as_ref())
            .and_then(|actor| actor.action.as_ref())
            .filter(|action| action.id == action_id && action.owns_ground_route())
            .ok_or(ExecutionError::Invariant)?;
        self.set_ground_wait(handle, action_id, None)?;
        self.journal.reserve(
            heap_sum([2 * size_of::<Undo>(), action_id.len()]).ok_or(ExecutionError::Capacity)?,
        )?;
        let key = UndoKey::ActionPath(handle.slot, handle.generation);
        let first = self.journal.first(&key)?;
        let storage = self.journal.reservation.split_off(0)?;
        if first {
            self.state
                .entities
                .retain_action_path(handle, &self.journal.budget)?;
        }
        let before = action_storage::swap_path(
            self.state,
            handle,
            action_id,
            crate::state::FundedActionPath::from_storage(
                Vec::new(),
                storage,
                &self.journal.budget,
            )?,
        )?;
        if first {
            self.journal.retain(
                key,
                Undo::ActionPath {
                    entity: handle,
                    action_id: action_id.into(),
                    before,
                },
            )?;
        }
        Ok(())
    }
    pub(crate) fn advance_timed_work(
        &mut self,
        id: &str,
        action_id: &str,
        seconds: f64,
        epsilon: f64,
    ) -> Result<bool, ExecutionError> {
        if !seconds.is_finite() || seconds < 0.0 {
            return Err(ExecutionError::Invariant);
        }
        let handle = self
            .state
            .entities
            .handle(id)
            .ok_or(ExecutionError::MissingEntity)?;
        let action = self
            .state
            .entities
            .resolve(handle)
            .and_then(|entity| entity.actor.as_ref())
            .and_then(|actor| actor.action.as_ref())
            .filter(|action| {
                action.id == action_id
                    && (action.is_evading()
                        || action.stage == "working"
                            && (action.has_ground_motion()
                                || action.is_natural_contact()
                                || action.is_manufacturing()
                                || action.is_coaching()
                                || action.is_visual_monitor() || action.is_treating_injury()))
            })
            .ok_or(ExecutionError::Invariant)?;
        let before = action.remaining_seconds;
        let ready = action.ranged.as_ref().filter(|aim| aim.manual).map(|aim| aim.ready);
        let ready_at = action.ranged.as_ref().and_then(|aim| aim.ready_at);
        let after = if let Some(evasion) = &action.evasion {
            (evasion.ends_at - self.state.header.sim_time).max(0.0)
        } else if let Some(motion) = &action.strike_motion {
            // A stored release time owns this boundary even when another
            // event lands within the ordinary duration epsilon before it.
            (motion.release_at - self.state.header.sim_time).max(0.0)
        } else if let Some(monitor) = &action.monitor {
            (monitor.deadline - self.state.header.sim_time).max(0.0)
        } else {
            let remaining = before - seconds;
            if remaining <= epsilon { 0.0 } else { remaining }
        };
        if after == before && (after > 0.0 || ready != Some(false)) {
            return Ok(after == 0.0);
        }
        self.journal
            .reserve(2 * size_of::<Undo>() + action_id.len())?;
        let key = UndoKey::ActionRemaining(handle.slot, handle.generation);
        if self.journal.first(&key)? {
            self.journal.retain(
                key,
                Undo::ActionRemaining {
                    entity: handle,
                    action_id: action_id.into(),
                    before,
                    ready,
                    ready_at,
                },
            )?;
        }
        let action = self.state
            .entities
            .resolve_mut(handle)
            .and_then(|entity| entity.actor.as_mut())
            .and_then(|actor| actor.action.as_mut())
            .filter(|action| action.id == action_id)
            .ok_or(ExecutionError::Invariant)?;
        action.remaining_seconds = after;
        if let Some(aim) = action.ranged.as_mut().filter(|aim| aim.manual) {
            aim.ready = after == 0.0;
            aim.ready_at = aim.ready.then_some(ready_at.unwrap_or(self.state.header.sim_time));
        }
        Ok(after == 0.0)
    }

    /// The part is ready but its space isn't. The work gets a little more time
    /// before it looks again, up to one deadline that later looks keep.
    pub(crate) fn wait_for_room(
        &mut self,
        id: &str,
        action_id: &str,
        until: f64,
        seconds: f64,
    ) -> Result<(), ExecutionError> {
        let handle = self
            .state
            .entities
            .handle(id)
            .ok_or(ExecutionError::MissingEntity)?;
        let action = self
            .state
            .entities
            .resolve(handle)
            .and_then(|entity| entity.actor.as_ref())
            .and_then(|actor| actor.action.as_ref())
            .filter(|action| action.id == action_id && action.stage == "working")
            .ok_or(ExecutionError::Invariant)?;
        let remaining = action.remaining_seconds;
        let before = action
            .assembly_phase
            .as_deref()
            .ok_or(ExecutionError::Invariant)?
            .waiting_until;
        self.journal
            .reserve(2 * size_of::<Undo>() + action_id.len())?;
        let key = UndoKey::BoundaryWait(handle.slot, handle.generation);
        if self.journal.first(&key)? {
            self.journal.retain(
                key,
                Undo::BoundaryWait {
                    entity: handle,
                    action_id: action_id.into(),
                    remaining,
                    until: before,
                },
            )?;
        }
        let action = self
            .state
            .entities
            .resolve_mut(handle)
            .and_then(|entity| entity.actor.as_mut())
            .and_then(|actor| actor.action.as_mut())
            .ok_or(ExecutionError::Invariant)?;
        action.remaining_seconds = seconds.min(action.total_seconds);
        action
            .assembly_phase
            .as_deref_mut()
            .ok_or(ExecutionError::Invariant)?
            .waiting_until = Some(until);
        self.behavior_changed(id, false)
    }

    pub(crate) fn increment_action_replans(
        &mut self,
        id: &str,
        action_id: &str,
    ) -> Result<(), ExecutionError> {
        let handle = self
            .state
            .entities
            .handle(id)
            .ok_or(ExecutionError::MissingEntity)?;
        let action = self
            .state
            .entities
            .resolve(handle)
            .and_then(|entity| entity.actor.as_ref())
            .and_then(|actor| actor.action.as_ref())
            .filter(|action| action.id == action_id)
            .ok_or(ExecutionError::Invariant)?;
        let before = action.replans;
        let next = before
            .unwrap_or(0)
            .checked_add(1)
            .filter(|value| *value <= MAX_SAFE_INTEGER)
            .ok_or(ExecutionError::Invariant)?;
        self.journal
            .reserve(2 * size_of::<Undo>() + action_id.len())?;
        let key = UndoKey::ActionReplans(handle.slot, handle.generation);
        if self.journal.first(&key)? {
            self.journal.retain(
                key,
                Undo::ActionReplans {
                    entity: handle,
                    action_id: action_id.into(),
                    before,
                },
            )?;
        }
        self.state
            .entities
            .resolve_mut(handle)
            .and_then(|entity| entity.actor.as_mut())
            .and_then(|actor| actor.action.as_mut())
            .filter(|action| action.id == action_id)
            .ok_or(ExecutionError::Invariant)?
            .replans = Some(next);
        Ok(())
    }
    pub(crate) fn replace_action_route(
        &mut self,
        id: &str,
        action_id: &str,
        after: crate::state::FundedActionRoute,
    ) -> Result<(), ExecutionError> {
        let handle = self
            .state
            .entities
            .handle(id)
            .ok_or(ExecutionError::MissingEntity)?;
        let action = self
            .state
            .entities
            .resolve(handle)
            .and_then(|entity| entity.actor.as_ref())
            .and_then(|actor| actor.action.as_ref())
            .filter(|action| action.id == action_id)
            .ok_or(ExecutionError::Invariant)?;
        if !action.owns_ground_route() {
            return Err(ExecutionError::UnsupportedFamily);
        }
        if !after.storage.is_funded_by(&self.journal.budget) {
            return Err(ExecutionError::Invariant);
        }
        if let Some(goal) = &action.approach {
            // Only the winning route binds a Move destination. Replace it in the
            // same journal write as the path, retaining the original observation.
            let target = after.value.path.last();
            if target != action.destination.as_ref().map(|to| to.physical()) {
                let custody = self.journal.budget.reserve(heap_sum([
                    action.id.len(), action.kind.len(), action.stage.len(),
                    goal.heap_bytes().ok_or(ExecutionError::Capacity)?,
                    target.map_or(0, |p| p.surface_id.len()),
                ]).ok_or(ExecutionError::Capacity)?)?;
                let mut next = crate::state::Action::approach_move(action.id.clone(), goal.clone());
                next.avoid_exposure = action.avoid_exposure;
                next.route_concern = action.route_concern;
                next.route_revision = action.route_revision;
                next.route_choice = action.route_choice;
                next.destination = target.cloned().map(Into::into);
                next.path = after.value.path;
                next.navigation = after.value.navigation;
                next.replans = after.value.replans;
                drop(after.storage);
                return self.publish_approach(id, next, custody);
            }
        }
        self.set_ground_wait(handle, action_id, None)?;
        self.journal.reserve(
            heap_sum([
                2 * size_of::<Undo>(),
                size_of::<PhysicalChange>(),
                action_id.len(),
                id.len(),
            ])
            .ok_or(ExecutionError::Capacity)?,
        )?;
        let key = UndoKey::ActionRoute(handle.slot, handle.generation);
        let first = self.journal.first(&key)?;
        self.journal.change(PhysicalChange::Navigation {
            entity_id: id.to_owned(),
        })?;
        if first {
            self.state
                .entities
                .retain_action_route(handle, &self.journal.budget)?;
        }
        let before = action_storage::swap_route(self.state, handle, action_id, after)?;
        if first {
            self.journal.retain(
                key,
                Undo::ActionRoute {
                    entity: handle,
                    action_id: action_id.into(),
                    before,
                },
            )?;
        }
        Ok(())
    }
    /// Replace the follower’s observation and timing without copying its
    /// path. The candidate keeps only the exact prior funded field for undo.
    pub(crate) fn replace_action_follow(
        &mut self,
        id: &str,
        action_id: &str,
        after: crate::state::FundedActionFollow,
    ) -> Result<(), ExecutionError> {
        let handle = self.state.entities.handle(id).ok_or(ExecutionError::MissingEntity)?;
        let current = self.state.entities.resolve(handle)
            .and_then(|entity| entity.actor.as_ref())
            .and_then(|actor| actor.action.as_ref())
            .filter(|action| action.id == action_id)
            .and_then(|action| action.follow.as_ref())
            .ok_or(ExecutionError::Invariant)?;
        if *current == after.value {
            return Ok(());
        }
        self.journal.reserve(
            heap_sum([2 * size_of::<Undo>(), action_id.len()])
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let key = UndoKey::ActionFollow(handle.slot, handle.generation);
        let first = self.journal.first(&key)?;
        if first {
            self.state.entities.retain_action_follow(handle, &self.journal.budget)?;
        }
        let before = self.state.entities.swap_action_follow(handle, action_id, after)?;
        if first {
            self.journal.retain(key, Undo::ActionFollow { entity: handle, action_id: action_id.into(), before })?;
        }
        Ok(())
    }
}

impl PhysicalMutation<'_> {
    /// Resolve an interaction only from the exact bound page and supported foot.
    /// The ordinary action inverse holds the prior choices and claims together.
    pub(crate) fn select_work_approach(
        &mut self,
        actor_id: &str,
        action_id: &str,
        page_candidate: usize,
        path: &[crate::state::SurfacePoint],
    ) -> Result<(), ExecutionError> {
        let action = self.pending_work(actor_id, action_id)?;
        let request = &action.navigation.as_ref().ok_or(ExecutionError::Invariant)?.request;
        let candidate = action.work_approach.as_ref().ok_or(ExecutionError::Invariant)?
            .matched(request, page_candidate, path).ok_or(ExecutionError::Invariant)?;
        let bytes = heap_sum([
            action.heap_bytes().ok_or(ExecutionError::Capacity)?,
            slice_route_bytes(path)?,
            candidate.stance.surface_id.len(),
        ]).ok_or(ExecutionError::Capacity)?;
        let custody = self.journal.budget.reserve(bytes)?;
        let mut selected = action.copy_approaching_work(Some(candidate)).ok_or(ExecutionError::Invariant)?;
        selected.path = path.to_vec();
        self.publish_approach(actor_id, selected, custody)
    }

    fn pending_work(&self, actor_id: &str, action_id: &str) -> Result<&crate::state::Action, ExecutionError> {
        self.state.entities.get(actor_id)
            .and_then(|actor| actor.actor.as_ref()?.action.as_ref())
            .filter(|action| action.id == action_id && action.work_approach.is_some())
            .ok_or(ExecutionError::Invariant)
    }

    fn publish_approach(
        &mut self,
        actor_id: &str,
        action: crate::state::Action,
        mut custody: ByteReservation,
    ) -> Result<(), ExecutionError> {
        custody.resize(action.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        let action = crate::state::FundedAction::from_storage(action, custody, &self.journal.budget)?;
        self.journal.reserve(size_of::<PhysicalChange>() + actor_id.len())?;
        self.journal.change(PhysicalChange::Navigation { entity_id: actor_id.into() })?;
        self.replace_action(actor_id, Some(action), ActionWrite {
            generation: PlanGenerationWrite::Preserve,
            behavior: None,
        })
    }
}

fn slice_route_bytes(path: &[crate::state::SurfacePoint]) -> Result<usize, ExecutionError> {
    path.iter().try_fold(0usize, |used, point| {
        used.checked_add(size_of::<crate::state::SurfacePoint>())?
            .checked_add(point.heap_bytes()?)
    }).ok_or(ExecutionError::Capacity)
}

impl CoreMutation<'_> {
    /// Recreate the semantic work points from their owning action and restart
    /// at the beginning. Physical feet and the travel profile may have changed.
    pub(crate) fn refresh_work_approach(
        &mut self,
        actor_id: &str,
        action_id: &str,
    ) -> Result<bool, ExecutionError> {
        use crate::state::{WorkApproach, WorkCandidate, WorkContact};
        let actor = self.state.physical.entities.get(actor_id).ok_or(ExecutionError::MissingActor)?;
        let action = actor.actor.as_ref().and_then(|state| state.action.as_ref())
            .filter(|action| action.id == action_id).ok_or(ExecutionError::Invariant)?;
        let repair = action.work_approach.is_none() && action.review_route.is_none();
        if action.stage != "approaching" || repair && action.replans.unwrap_or(0) >= self.state.installed.movement_settings.max_replans {
            return Ok(false);
        }
        let Some(from) = actor.supported_position() else { return Ok(false); };
        let mut custody = self.journal.budget.reserve(
            action.heap_bytes().ok_or(ExecutionError::Capacity)?,
        )?;
        let body = actor.travel_body_profile();
        // A blocked route can still lead to the same handle from a detour.
        // Exclude a contact only when the actor actually reached its stance.
        let failed_contact = repair && action.at_destination(
            actor, self.state.installed.movement_settings.arrival_tolerance,
        );
        let mut choices = Vec::new();
        let mut insert = |candidate: WorkCandidate| -> Result<(), ExecutionError> {
            if failed_contact && action.destination.as_ref().is_some_and(|d| d.physical() == &candidate.stance)
                && match candidate.contact {
                    WorkContact::Gate(side) => action.gate_work.as_ref().and_then(|w| w.side) == Some(side),
                    WorkContact::Point(point) => action.boundary_impact.as_ref().and_then(|w| w.point)
                        .or_else(|| action.assembly_phase.as_ref().and_then(|w| w.point)) == Some(point),
                }
            { return Ok(()); }
            if choices.iter().any(|choice: &WorkCandidate| choice == &candidate) {
                return Ok(());
            }
            if choices.len() == WorkApproach::MAX_CHOICES {
                return Err(ExecutionError::Capacity);
            }
            let bytes = heap_sum([
                custody.bytes(),
                size_of::<WorkCandidate>(),
                size_of::<crate::state::SurfacePoint>(),
                candidate.stance.heap_bytes().ok_or(ExecutionError::Capacity)?,
                candidate.stance.heap_bytes().ok_or(ExecutionError::Capacity)?,
            ]).ok_or(ExecutionError::Capacity)?;
            custody.resize(bytes)?;
            choices.try_reserve_exact(1).map_err(|_| ExecutionError::Capacity)?;
            choices.push(candidate);
            Ok(())
        };
        if let Some(work) = action.gate_work.as_deref() {
            let Some(gate) = work.intent.read(self.state) else { return Ok(false); };
            if !crate::assembly::observed_gate_geometry(self.state, actor_id, &gate, &work.intent)?
                || gate.gate.position != work.position || gate.gate.barred != work.barred
                || gate.edit.is_none_or(|edit| edit.actor_id != actor_id || edit.invocation_id != action_id)
                || self.journal.material_gather.scope()? != work.scope
                || work.scope == crate::construction_gather::ConstructionScope::Restricted
                    && self.journal.material_gather.gate_grant(self.state, &gate, &work.intent, Some(work))?.is_none()
            {
                return Ok(false);
            }
            for side in work.intent.sides() {
                let (contact, stance) = gate.stance(side, body.radius);
                if crate::commands::gate_handle_ray(
                    actor, stance.point(), contact, self.state.installed.movement.interaction_radius(),
                ).is_some() {
                    insert(WorkCandidate { stance, contact: WorkContact::Gate(side) })?;
                }
            }
        } else if let Some(work) = action.assembly_phase.as_deref() {
            if let (Some(root), Some(revision)) = (work.plan.root(), work.plan.expected_revision())
                && crate::assembly::observed_boundary(self.state, actor_id, root, revision)?.is_none()
            {
                return Ok(false);
            }
            let Ok(prepared) = crate::assembly::construction::prepare::prepare(
                self.state, actor_id, &work.plan, Some((action_id, work)), &self.journal.budget,
            )? else { return Ok(false); };
            for candidate in prepared.work_points {
                if crate::commands::gate_handle_ray(actor, candidate.stance.point(), candidate.point,
                    self.state.installed.movement.interaction_radius(),
                ).is_some() {
                    insert(WorkCandidate {
                        stance: candidate.stance, contact: WorkContact::Point(candidate.point),
                    })?;
                }
            }
        } else if let Some(work) = action.boundary_impact.as_deref() {
            let Some(ready) = crate::assembly::impact::ready(
                self.state, actor_id, &work.intent, Some((action_id, work)), &self.journal.budget,
            )? else { return Ok(false); };
            if !ready.target.observed(self.state, actor_id)? || crate::assembly::impact::current_grant(
                self.state, &self.journal.material_gather, &ready.target, Some(&work.grant),
            )?.is_none() {
                return Ok(false);
            }
            for candidate in ready.target.work_points(actor, self.state.installed.spatial.epsilon)
                .filter(|candidate| work.observed.contains(&candidate.point))
            {
                if crate::commands::gate_handle_ray(
                    actor, candidate.stance.point(), candidate.point, ready.profile.reach,
                ).is_some() {
                    insert(WorkCandidate {
                        stance: candidate.stance, contact: WorkContact::Point(candidate.point),
                    })?;
                }
            }
        } else {
            return Err(ExecutionError::Invariant);
        }
        if choices.is_empty() {
            return Ok(false);
        }
        let wait = action.navigation.as_ref().and_then(|nav| nav.request.wait.clone());
        let mut request = crate::state::NavigationRequest {
            avoid_exposure: action.avoid_exposure,
            from,
            body: body.into_owned(),
            destinations: Vec::new(),
            remaining: Vec::new(),
            incomplete: false,
            max_metres: None,
            refresh: false,
            approach: None,
            wait,
            routing: Some(crate::geometry::GeometryQueries::character_routing(
                self.state, actor_id, &self.journal.budget,
            )?),
            outside_bounds: None,
            geometry_revision: self.state.geometry_revision(),
        };
        let mut approach = WorkApproach::bind(choices, &mut request)?;
        approach.grip_height = Some(actor.body_profile().interaction_height);
        let mut refreshed = action.copy_approaching_work(None).ok_or(ExecutionError::Invariant)?;
        if repair { refreshed.replans = Some(action.replans.unwrap_or(0) + 1); }
        refreshed.choose_work_approach(approach, request);
        self.physical().publish_approach(actor_id, refreshed, custody)?;
        Ok(true)
    }
}

impl PhysicalMutation<'_> {
    pub(crate) fn set_route_decision(
        &mut self,
        id: &str,
        action_id: &str,
        avoid: bool,
        choice: Option<crate::state::RouteChoice>,
    ) -> Result<(), ExecutionError> {
        self.edit_route_decision(id, action_id, |action| {
            let revision = action
                .route_revision
                .unwrap_or(0)
                .checked_add(1)
                .filter(|v| *v <= crate::identity::MAX_SAFE_INTEGER)
                .ok_or(ExecutionError::Capacity)?;
            action.avoid_exposure = avoid;
            action.route_revision = Some(revision);
            action.route_choice = choice;
            action.review_route = None;
            Ok(())
        })
    }

    pub(crate) fn review_ground_route(
        &mut self,
        id: &str,
        action_id: &str,
        pending: Option<crate::state::RouteReview>,
    ) -> Result<(), ExecutionError> {
        self.edit_route_decision(id, action_id, |action| {
            action.review_route = pending;
            Ok(())
        })
    }

    fn edit_route_decision(
        &mut self,
        id: &str,
        action_id: &str,
        edit: impl FnOnce(&mut crate::state::Action) -> Result<(), ExecutionError>,
    ) -> Result<(), ExecutionError> {
        let entity = self
            .state
            .entities
            .handle(id)
            .ok_or(ExecutionError::MissingEntity)?;
        let action = self
            .state
            .entities
            .resolve_mut(entity)
            .and_then(|e| e.actor.as_mut())
            .and_then(|a| a.action.as_mut())
            .filter(|a| a.id == action_id)
            .ok_or(ExecutionError::Invariant)?;
        let before = (
            action.avoid_exposure,
            action.route_revision,
            action.route_choice,
            action.review_route,
        );
        let key = UndoKey::RouteDecision(entity.slot, entity.generation);
        self.journal.reserve(
            2 * size_of::<Undo>() + action_id.len() + size_of::<PhysicalChange>() + id.len(),
        )?;
        if self.journal.first(&key)? {
            self.journal.retain(
                key,
                Undo::RouteDecision {
                    entity,
                    action_id: action_id.into(),
                    before,
                },
            )?;
        }
        self.journal.change(PhysicalChange::Navigation {
            entity_id: id.to_owned(),
        })?;
        edit(action)
    }
}
