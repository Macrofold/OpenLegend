//! Saved entity-local routes use the real immutable physical provider outside
//! the mutation lane. Only exact proposal/body/life/geometry matches reach the
//! existing controller; preparing an answer never advances time or randomness.
use super::*;
use crate::geometry::{GeometryAnswers, GeometryBinding, GeometryQueries, RoutePlan, RouteQuery};
use crate::native_refuge::navigation::{ProposalBinding, binding};
use crate::native_refuge::{PendingRefugeNavigation, PreparedRefugeNavigation};
use crate::native_response::NavigationWait;
use crate::time::{PendingActionNavigation, PreparedActionNavigation};
use std::mem::size_of;

const MAXIMUM_PREPARED: usize = 64;
struct PreparedEntry {
    actor: String,
    answer: PreparedNavigation,
    _custody: ByteReservation,
}
enum PreparedNavigation {
    Action(PreparedActionNavigation),
    Refuge(PreparedRefugeNavigation),
}
pub(super) struct PreparedNavigationCache {
    entries: Vec<PreparedEntry>,
    _custody: ByteReservation,
}
impl PreparedNavigationCache {
    pub(super) fn new(budget: &ByteBudget) -> Result<Self, RuntimeError> {
        let custody = budget
            .reserve(MAXIMUM_PREPARED * size_of::<PreparedEntry>())
            .map_err(failure)?;
        Ok(Self {
            entries: Vec::with_capacity(MAXIMUM_PREPARED),
            _custody: custody,
        })
    }
    pub(super) fn take(
        &mut self,
        budget: &ByteBudget,
    ) -> Result<(Vec<(String, PreparedRefugeNavigation)>, ByteReservation), RuntimeError> {
        let mut refuge = self
            .entries
            .iter()
            .filter(|entry| matches!(entry.answer, PreparedNavigation::Refuge(_)));
        let count = refuge.clone().count();
        let bytes = count * size_of::<(String, PreparedRefugeNavigation)>();
        // AdvanceCursor admits its own transferred collection before this
        // preparation owner is dropped. Keep actor strings funded across it.
        let actors = refuge
            .try_fold(bytes, |n, entry| n.checked_add(entry.actor.capacity()))
            .ok_or_else(|| failure("capacity"))?;
        let custody = budget.reserve(actors).map_err(failure)?;
        let mut answers = Vec::with_capacity(count);
        for entry in self.entries.extract_if(.., |entry| {
            matches!(entry.answer, PreparedNavigation::Refuge(_))
        }) {
            if let PreparedNavigation::Refuge(answer) = entry.answer {
                answers.push((entry.actor, answer));
            }
        }
        Ok((answers, custody))
    }

    pub(super) fn action_answers(&self) -> impl Iterator<Item = (&str, &PreparedActionNavigation)> {
        self.entries.iter().filter_map(|entry| match &entry.answer {
            PreparedNavigation::Action(answer) => Some((entry.actor.as_str(), answer)),
            PreparedNavigation::Refuge(_) => None,
        })
    }

    /// Admit only the borrowed input slots. Answer bodies remain with the
    /// independent preparation until the candidate has accepted the routes.
    pub(super) fn prepare_actions(
        &self,
        budget: &ByteBudget,
    ) -> Result<(Vec<(&str, &PreparedActionNavigation)>, ByteReservation), RuntimeError> {
        let count = self.action_answers().count();
        let custody = budget
            .reserve(count * size_of::<(&str, &PreparedActionNavigation)>())
            .map_err(failure)?;
        let mut answers = Vec::with_capacity(count);
        answers.extend(self.action_answers());
        // Independent route replies cannot choose the writer's change order.
        answers.sort_unstable_by(|(left, _), (right, _)| left.cmp(right));
        Ok((answers, custody))
    }

    pub(super) fn prune_actions(
        &mut self,
        physical: &crate::simulation::PhysicalState,
        generation: u64,
    ) {
        self.entries.retain(|entry| match &entry.answer {
            PreparedNavigation::Action(answer) => {
                answer.still_pending(physical, &entry.actor, generation)
            }
            PreparedNavigation::Refuge(_) => true,
        });
    }

    fn action_read(
        &mut self,
        state: &crate::simulation::SimulationState,
        actor: &str,
        pending: PendingActionNavigation,
        next_serial: &mut u64,
        budget: &ByteBudget,
    ) -> Result<Option<RuntimeNavigationRead>, RuntimeError> {
        let serial = pending.queries.binding.serial;
        let routing = GeometryQueries::character_routing(state, actor, budget).map_err(failure)?;
        let current = pending.page_current(state, actor, &routing, budget).map_err(failure)?;
        let already_prepared = self.action_answers().any(|(candidate, answer)| {
            candidate == actor && answer.matches_input(&routing, &pending.queries.navigation_reach, current)
        });
        if already_prepared {
            return Ok(None);
        }
        self.entries.retain(|entry| {
            entry.actor != actor || !matches!(&entry.answer, PreparedNavigation::Action(_))
        });
        if !current {
            let refresh = pending.finish(None, routing, budget).map_err(failure)?;
            self.store(actor, PreparedNavigation::Action(refresh), budget)?;
            *next_serial = serial;
            return Ok(None);
        }
        let custody = budget
            .reserve(
                size_of::<RuntimeNavigationRead>() + actor.len()
                    + crate::state::EntityStore::NAVIGATION_LIFETIME_BYTES,
            )
            .map_err(failure)?;
        let lifetime = state.physical.entities.navigation_lifetime(actor, budget).map_err(failure)?;
        *next_serial = serial;
        Ok(Some(RuntimeNavigationRead {
            routing,
            structures: state.physical.structures.clone(),
            actor: actor.into(),
            phase: NavigationPhase::Action(pending, lifetime),
            _custody: custody,
        }))
    }

    fn store(
        &mut self,
        actor: &str,
        answer: PreparedNavigation,
        budget: &ByteBudget,
    ) -> Result<(), RuntimeError> {
        let existing = self.entries.iter().position(|entry| {
            entry.actor == actor
                && std::mem::discriminant(&entry.answer) == std::mem::discriminant(&answer)
        });
        let custody = budget
            .reserve(size_of::<PreparedEntry>() + actor.len())
            .map_err(failure)?;
        let entry = PreparedEntry {
            actor: actor.into(),
            answer,
            _custody: custody,
        };
        if let Some(at) = existing {
            self.entries[at] = entry;
        } else {
            // Eviction discards derived work, never a saved request or authority.
            if self.entries.len() == MAXIMUM_PREPARED {
                self.entries.remove(0);
            }
            self.entries.push(entry);
        }
        Ok(())
    }
}
enum NavigationPhase {
    Action(PendingActionNavigation, Weak<ResidentReservation>),
    Direct {
        scope: ProposalBinding,
        queries: GeometryQueries,
        _custody: ByteReservation,
    },
    Pending(PendingRefugeNavigation),
    Done,
}
pub struct RuntimeNavigationRead {
    routing: crate::geometry::RoutingScope,
    pub structures: Option<Arc<crate::assembly::scene::StructureScene>>,
    actor: String,
    phase: NavigationPhase,
    _custody: ByteReservation,
}
impl RuntimeNavigationRead {
    /// Cooperative cancellation only. A live ticket still needs the full
    /// current actor, request and geometry checks at settlement.
    pub fn retired(&self) -> bool {
        matches!(&self.phase, NavigationPhase::Action(_, owner) if owner.strong_count() == 0)
    }

    pub fn routing(&self) -> &crate::geometry::RoutingScope {
        &self.routing
    }

    pub fn packet(&self, budget: &ByteBudget) -> Result<RuntimeJson, RuntimeError> {
        RuntimeJson::encode(self.queries()?, budget)
    }

    /// The read keeps the exact route request and current-source binding alive.
    pub fn queries(&self) -> Result<&GeometryQueries, RuntimeError> {
        match &self.phase {
            NavigationPhase::Action(value, _) => Ok(&value.queries),
            NavigationPhase::Direct { queries, .. } => Ok(queries),
            NavigationPhase::Pending(value) => Ok(value.queries()),
            NavigationPhase::Done => Err(failure("navigation preparation was consumed")),
        }
    }
}
impl NativeWorldSession {
    pub(super) fn navigation_binding(&self, state: &crate::simulation::SimulationState) -> Result<GeometryBinding, RuntimeError> {
        let serial = self.next_read_serial.checked_add(1)
            .filter(|s| *s <= crate::identity::MAX_SAFE_INTEGER)
            .ok_or_else(|| failure("read identity exhausted"))?;
        let key = CandidateKey {
            id: serial,
            base_cut: state.accepted_cut,
            generation: self.session.operational_generation(),
        };
        Ok(GeometryBinding::new(key, state.geometry_revision(), serial))
    }

    /// Take the first dispatchable route in exactly the requested class.
    /// A superseded world wait must not give an unrelated background search
    /// the shared clock's priority. Stale pages stage a refresh instead.
    pub fn read_deferred_navigation(
        &mut self,
        wait: NavigationWait,
    ) -> Result<Option<RuntimeNavigationRead>, RuntimeError> {
        self.require_active()?;
        let state = &self.session.accepted().map_err(failure)?.state;
        self.navigation.prune_actions(&state.physical, self.session.operational_generation());
        if wait == NavigationWait::World || self.entity_routes_pending {
            let mut binding = self.navigation_binding(state)?;
            for id in state.physical.entities.ordered_ids() {
                let Some(pending) = PendingActionNavigation::capture(
                    state, id, binding, wait, &self.budget,
                ).map_err(failure)? else { continue };
                if let Some(read) = self.navigation.action_read(
                    state, id, pending, &mut self.next_read_serial, &self.budget,
                )? {
                    return Ok(Some(read));
                }
                // A staged refresh also owns a serial.
                binding = self.navigation_binding(state)?;
            }
        }
        if wait == NavigationWait::World {
            return Ok(None);
        }
        // A returned refuge ticket removes its own entry. Failed reads leave
        // the remaining handles in place, so only the selected ID needs custody.
        let count = self.pending_navigation.as_ref().map_or(0, |(pending, _)| pending.len());
        for i in 0..count {
            let Some((pending, _)) = &self.pending_navigation else { break };
            let Some((handle, _)) = pending.get(i) else { break };
            let state = &self.session.accepted().map_err(failure)?.state;
            let Some(entity) = state.physical.entities.resolve(*handle) else { continue };
            let _custody = self.budget.reserve(entity.id.len()).map_err(failure)?;
            let id = entity.id.clone();
            if let Some(read) = self.read_refuge(&id)? {
                return Ok(Some(read));
            }
        }
        Ok(None)
    }

    // Actions were considered in order above. A queued refuge handle can
    // outlive the proposal and must never pick up a replacement action.
    fn read_refuge(&mut self, actor: &str) -> Result<Option<RuntimeNavigationRead>, RuntimeError> {
        let state = &self.session.accepted().map_err(failure)?.state;
        let request = self.navigation_binding(state)?;
        let generation = request.generation;
        let serial = request.serial;
        if !crate::native_controller::proposal_current(&state.physical, &state.installed, actor)
            .map_err(failure)?
        {
            return Ok(None);
        }
        let entity = state
            .physical
            .entities
            .get(actor)
            .ok_or_else(|| failure("missing navigation actor"))?;
        let proposal = entity
            .animal
            .as_ref()
            .and_then(|a| a.episode.as_ref())
            .and_then(|e| e.proposal.as_ref())
            .ok_or_else(|| failure("missing proposal"))?;
        if proposal.wait != Some(crate::native_response::NavigationWait::Entity) {
            return Ok(None);
        }
        let routing = GeometryQueries::character_routing(state, actor, &self.budget).map_err(failure)?;
        if let Some(prepared) =
            self.navigation
                .entries
                .iter()
                .find_map(|entry| match &entry.answer {
                    PreparedNavigation::Refuge(answer) if entry.actor == actor => Some(answer),
                    _ => None,
                })
        {
            if prepared
                .is_current(&state.physical, &routing, actor, generation, &self.budget)
                .map_err(failure)?
            {
                return Ok(None);
            }
        }
        let Some(candidate) = proposal.candidates.first() else {
            return Ok(None);
        };
        let custody = self
            .budget
            .reserve(size_of::<RuntimeNavigationRead>() + actor.len())
            .map_err(failure)?;
        if let Some((pending, _)) = self.pending_navigation.as_mut() {
            if let Some(at) = pending.iter().rposition(|(handle, value)| {
                state
                    .physical
                    .entities
                    .resolve(*handle)
                    .is_some_and(|entity| entity.id == actor)
                    && value
                        .queries()
                        .navigation
                        .first()
                        .is_some_and(|request| request.wait.as_deref() == Some("entity"))
            }) {
                if pending[at]
                    .1
                    .is_current(&state.physical, &routing, actor, generation, &self.budget)
                    .map_err(failure)?
                {
                    let (_, pending) = pending.swap_remove(at);
                    return Ok(Some(RuntimeNavigationRead {
                        routing,
                        structures: state.physical.structures.clone(),
                        actor: actor.into(),
                        phase: NavigationPhase::Pending(pending),
                        _custody: custody,
                    }));
                }
            }
        }
        let query_custody = self
            .budget
            .reserve(
                size_of::<GeometryQueries>()
                    + size_of::<RouteQuery>()
                    + proposal.origin.surface_id.len()
                    + candidate.point.surface_id.len()
                    + entity.ordinary_body_profile().id.len(),
            )
            .map_err(failure)?;
        let mut queries = GeometryQueries::new(request);
        queries.routing = routing.clone();
        queries.bound_refuge(state, entity).map_err(failure)?;
        queries.routes = vec![RouteQuery::Surface {
            from: proposal.origin.clone(),
            to: candidate.point.clone(),
            body: entity.travel_body_profile().into_owned(),
        }];
        let scope =
            binding(&state.physical, routing.clone(), actor, generation, &self.budget).map_err(failure)?;
        self.next_read_serial = serial;
        Ok(Some(RuntimeNavigationRead {
            routing,
            structures: state.physical.structures.clone(),
            actor: actor.into(),
            phase: NavigationPhase::Direct {
                scope,
                queries,
                _custody: query_custody,
            },
            _custody: custody,
        }))
    }
    /// True requests a second finite physical phase; false consumes the read.
    pub fn resolve_navigation(
        &mut self,
        read: &mut RuntimeNavigationRead,
        input: &[u8],
    ) -> Result<bool, RuntimeError> {
        self.require_active()?;
        let _decode = decode_preparation(input, &self.budget)?;
        let answer: GeometryAnswers = serde_json::from_slice(input).map_err(failure)?;
        self.apply_navigation(read, answer)
    }

    /// Consume the independent physical provider's owned answer under its
    /// original query and accepted-state fence.
    pub fn resolve_navigation_direct(
        &mut self,
        read: &mut RuntimeNavigationRead,
        answer: GeometryAnswers,
        custody: ByteReservation,
    ) -> Result<bool, RuntimeError> {
        self.require_active()?;
        if !self.budget.owns(&custody) {
            return Err(failure(
                "navigation answer belongs to another native budget",
            ));
        }
        let result = self.apply_navigation(read, answer);
        drop(custody);
        result
    }

    fn apply_navigation(
        &mut self,
        read: &mut RuntimeNavigationRead,
        answer: GeometryAnswers,
    ) -> Result<bool, RuntimeError> {
        let state = &self.session.accepted().map_err(failure)?.state;
        // A detached search may return after removal or world replacement.
        // Retire its ticket before asking for the former traveler's map.
        let generation = self.session.operational_generation();
        let current = match &read.phase {
            NavigationPhase::Action(pending, _) => pending.is_current(
                &state.physical, &read.actor, generation, &self.budget,
            ),
            NavigationPhase::Direct { .. } | NavigationPhase::Pending(_) =>
                crate::native_controller::proposal_current(
                    &state.physical, &state.installed, &read.actor,
                ),
            NavigationPhase::Done => return Err(failure("navigation preparation was consumed")),
        }.map_err(failure)?;
        if !current || read.routing
            != GeometryQueries::character_routing(state, &read.actor, &self.budget).map_err(failure)?
        {
            read.phase = NavigationPhase::Done;
            return Ok(false);
        }
        match std::mem::replace(&mut read.phase, NavigationPhase::Done) {
            NavigationPhase::Action(pending, _) => {
                if !pending.page_current(state, &read.actor, &read.routing, &self.budget).map_err(failure)? {
                    return Ok(false);
                }
                pending.queries.validate_answers(&answer).map_err(failure)?;
                let result = answer
                    .navigation
                    .into_iter()
                    .next()
                    .ok_or_else(|| failure("missing action route answer"))?;
                let prepared = pending.finish(Some(result), read.routing.clone(), &self.budget).map_err(failure)?;
                self.navigation.store(
                    &read.actor,
                    PreparedNavigation::Action(prepared),
                    &self.budget,
                )?;
                Ok(false)
            }
            NavigationPhase::Direct { scope, queries, .. } => {
                if !scope.is_current(
                    &state.physical, &read.routing, &read.actor, generation, &self.budget,
                ).map_err(failure)? {
                    return Ok(false);
                }
                queries.validate_answers(&answer).map_err(failure)?;
                let mut routes = answer.routes;
                if let Some(RoutePlan::Pending { request, .. }) = routes.pop() {
                    read.phase = NavigationPhase::Pending(
                        PendingRefugeNavigation::from_request(
                            scope,
                            request,
                            "entity",
                            queries.binding,
                            &self.budget,
                        )
                        .map_err(failure)?,
                    );
                    Ok(true)
                } else {
                    Ok(false)
                }
            }
            NavigationPhase::Pending(pending) => {
                if !pending.is_current(
                    &state.physical, &read.routing, &read.actor, generation, &self.budget,
                ).map_err(failure)? {
                    return Ok(false);
                }
                let prepared = pending.finish(answer, &self.budget).map_err(failure)?;
                self.navigation.store(
                    &read.actor,
                    PreparedNavigation::Refuge(prepared),
                    &self.budget,
                )?;
                Ok(false)
            }
            NavigationPhase::Done => unreachable!(),
        }
    }
}
