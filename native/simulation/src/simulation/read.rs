//! Accepted-boundary reads borrow one native authority. Detached products retain
//! their genuine evidence/byte custody; there is no writable TypeScript world.
use super::{Simulation, SimulationState};
use crate::capture::npc_self::{RuntimeNpcSelf, RuntimeNpcSelfSelection, capture_npc_self};
use crate::capture::{
    ActorReadPurpose, CapturedActorPerception, OwnActorProduct, PlayerSelfFacts,
    capture_actor_perception, encode_actor_self, require_supported_known_agreement_read,
    with_actor_self,
};
use crate::execution::ExecutionError;
use crate::host::{ByteBudget, ByteReservation, CandidatePhase, CapacityError};
mod interaction;
pub use interaction::{InteractionMode, PlayerInteractionFacts};

impl Simulation {
    pub(crate) fn with_player_targets<Body, Person>(
        &self,
        account: &str,
        actor: &str,
        budget: &ByteBudget,
        mut body: Body,
        mut person: Person,
    ) -> Result<(), ActorReadError>
    where
        Body: FnMut(crate::capture::PlayerObservedBody<'_>) -> bool,
        Person: FnMut(&str) -> bool,
    {
        if self.with_player_contacts(account, actor, budget, &mut body)? {
            return Ok(());
        }
        with_actor_self(
            &self.state,
            actor,
            ActorReadPurpose::PlayerView,
            budget,
            |own, _| {
                for subject in own.player_facts()?.communication_subjects() {
                    if person(subject.id) {
                        break;
                    }
                }
                Ok(())
            },
        )?;
        Ok(())
    }

    pub(crate) fn with_player_contacts(
        &self,
        account: &str,
        actor: &str,
        budget: &ByteBudget,
        matching: impl FnMut(crate::capture::PlayerObservedBody<'_>) -> bool,
    ) -> Result<bool, ActorReadError> {
        self.require_accepted_read()?;
        self.visit_accepted_player_contacts(account, actor, budget, matching)
    }

    /// Withhold trade terms unless the active owner and a scoped contact match.
    /// One permitted read supplies both current contacts and their remembered terms.
    pub(crate) fn visit_player_trade(
        &self,
        account: &str,
        actor: &str,
        budget: &ByteBudget,
        mut matching: impl FnMut(
            crate::capture::PlayerObservedBody<'_>,
            &crate::handover::ReceivedGifts,
        ) -> bool,
    ) -> Result<bool, ActorReadError> {
        self.require_player_owner(account, actor)?;
        let (perception, gifts) = crate::capture::capture_trade_perception(&self.state, actor, budget)?;
        for contact in crate::capture::PlayerPerception::new(&perception)?.bodies() {
            if matching(contact.ok_or(ExecutionError::Invariant)?, &gifts) {
                return Ok(true);
            }
        }
        Ok(false)
    }

    /// Borrow permitted contacts at the caller's already fenced accepted cut.
    /// The saved account binding still applies inside a disclosure lease.
    pub(crate) fn visit_accepted_player_contacts(
        &self,
        account: &str,
        actor: &str,
        budget: &ByteBudget,
        mut matching: impl FnMut(crate::capture::PlayerObservedBody<'_>) -> bool,
    ) -> Result<bool, ActorReadError> {
        self.require_player_owner(account, actor)?;
        let perception =
            capture_actor_perception(&self.state, actor, ActorReadPurpose::PlayerView, false, budget)?;
        for contact in crate::capture::PlayerPerception::new(&perception)?.bodies() {
            if matching(contact.ok_or(ExecutionError::Invariant)?) {
                return Ok(true);
            }
        }
        Ok(false)
    }
}

#[derive(Debug)]
pub(crate) enum ActorReadError {
    Busy,
    Denied,
    Capture(ExecutionError),
}
impl From<ExecutionError> for ActorReadError {
    fn from(error: ExecutionError) -> Self {
        Self::Capture(error)
    }
}
/// This native-only product is consumed by the server's permitted formatter.
/// Private source bindings stay in perception.evidence, alongside its values.
/// A player wire response must still use the scoped public projection owner.
pub(crate) struct AcceptedActorRead {
    pub(crate) native_validity: Option<crate::capture::DecisionValidityWitness>,
    pub accepted_cut: u64,
    pub purpose: ActorReadPurpose,
    own: Option<EncodedActorSelf>,
    npc_self: Option<RuntimeNpcSelf>,
    pub(crate) decision_frame:
        Option<std::sync::Arc<crate::capture::npc_self::RuntimeNpcDecisionFrame>>,
    appraisals: Option<crate::appraisals::CapturedActorAppraisals>,
    pub perception: CapturedActorPerception,
    actor_life: u64,
    actor_alive: bool,
    actor_participating: bool,
    self_body_lease: Option<String>,
    _self_body_reservation: Option<ByteReservation>,
}
struct EncodedActorSelf {
    json: String,
    _custody: ByteReservation,
}
/// Exact actor predicates for server input admission. This does not capture
/// perception/history or confer the server's live session/control authority.
#[derive(Clone, Copy, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PlayerInputState {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub physical_life: Option<u64>,
    pub alive: bool,
    pub can_steer: bool,
}
impl AcceptedActorRead {
    pub(crate) fn take_npc_self(&mut self) -> Option<RuntimeNpcSelf> {
        self.npc_self.take()
    }

    pub(crate) fn appraisal_read(&self) -> Option<&crate::appraisals::CapturedActorAppraisals> {
        self.appraisals.as_ref()
    }
    pub(crate) fn own_json(&self) -> &str {
        self.encoded_self()
            .expect("NPC reads always have encoded first-person facts")
    }
    pub(crate) fn encoded_self(&self) -> Option<&str> {
        self.own.as_ref().map(|own| own.json.as_str())
    }
    pub(crate) fn appraisals_json(&self) -> Option<&str> {
        self.appraisals
            .as_ref()
            .and_then(|appraisals| appraisals.bridge_json())
    }
}
impl Simulation {
    pub(crate) fn from_selected(
        installation: crate::install::SelectedInstallation,
    ) -> (Self, crate::administration::InstalledHostSettings) {
        let crate::install::SelectedInstallation {
            state,
            host_settings,
        } = installation;
        (
            Self {
                fence: std::sync::Arc::new(crate::host::CandidateFence::new()),
                state,
            },
            host_settings,
        )
    }
    /// The server additionally checks the live session/grant/control lease on
    /// request and publication. Saved actor ownership is an independent gate;
    /// knowing an actor ID or being its observer never grants its private self.
    pub(crate) fn read_player(
        &self,
        account_id: &str,
        actor_id: &str,
        budget: &ByteBudget,
    ) -> Result<AcceptedActorRead, ActorReadError> {
        self.require_player_read(account_id, actor_id)?;
        self.capture_actor_encoded(actor_id, ActorReadPurpose::PlayerView, &[], budget)
    }

    pub(crate) fn read_player_direct<T>(
        &self,
        account_id: &str,
        actor_id: &str,
        budget: &ByteBudget,
        prepare: impl FnOnce(PlayerSelfFacts<'_>, &ByteBudget) -> Result<T, CapacityError>,
    ) -> Result<(AcceptedActorRead, T), ActorReadError> {
        self.require_player_read(account_id, actor_id)?;
        self.capture_actor(
            actor_id,
            ActorReadPurpose::PlayerView,
            &[],
            budget,
            |product, budget| Ok((None, prepare(product.player_facts()?, budget)?)),
        )
    }
    pub(crate) fn player_input(
        &self,
        account_id: &str,
        actor_id: &str,
    ) -> Result<PlayerInputState, ActorReadError> {
        self.player_input_with_action(account_id, actor_id)
            .map(|(facts, _)| facts)
    }

    /// Stop and takeover need the actual action even when steering is unavailable.
    pub(crate) fn player_input_with_action(
        &self,
        account_id: &str,
        actor_id: &str,
    ) -> Result<(PlayerInputState, Option<&str>), ActorReadError> {
        self.require_player_read(account_id, actor_id)?;
        let entity = self
            .state
            .physical
            .entities
            .get(actor_id)
            .ok_or(ExecutionError::MissingActor)?;
        let actor = entity.actor.as_ref().ok_or(ExecutionError::MissingActor)?;
        let steering = crate::time::steering_eligibility(&self.state, entity)?;
        let facts = PlayerInputState {
            physical_life: actor.physical_life,
            alive: actor.alive,
            can_steer: steering == crate::time::SteeringEligibility::Available,
        };
        let action = actor.action.as_ref().map(|action| action.id.as_str());
        Ok((facts, action))
    }
    pub(crate) fn with_player_attack<T>(
        &self,
        account_id: &str,
        actor_id: &str,
        read: impl FnOnce(Option<(&str, bool)>) -> T,
    ) -> Result<T, ActorReadError> {
        self.require_player_read(account_id, actor_id)?;
        let action = self.state.physical.entities.get(actor_id)
            .and_then(|entity| entity.actor.as_ref())
            .filter(|actor| actor.alive && !actor.incapacitated)
            .and_then(|actor| actor.action.as_ref())
            .and_then(|action| {
                let execution = action.attack_execution.as_deref()?;
                execution.input.is_none().then_some((
                    action.id.as_str(), execution.pending_release.is_some(),
                ))
            });
        Ok(read(action))
    }

    pub(crate) fn require_player_read(
        &self,
        account_id: &str,
        actor_id: &str,
    ) -> Result<(), ActorReadError> {
        self.require_accepted_read()?;
        self.require_player_owner(account_id, actor_id)
    }

    /// Check the saved account binding on a previously established read
    /// boundary, including an already-held private disclosure lease.
    pub(crate) fn require_player_owner(
        &self,
        account_id: &str,
        actor_id: &str,
    ) -> Result<(), ActorReadError> {
        if self
            .state
            .administration
            .authorship
            .player_account_ids
            .get(actor_id)
            .is_none_or(|owner| owner != account_id)
        {
            return Err(ActorReadError::Denied);
        }
        Ok(())
    }
    /// Source inventory availability is evaluated after asynchronous view
    /// preparation. The application supplies its actual current pause/control
    /// facts; actor restrictions come from this accepted native authority.
    pub(crate) fn player_inventory_available(
        &self,
        account_id: &str,
        actor_id: &str,
        paused: bool,
        controlling: bool,
    ) -> Result<bool, ActorReadError> {
        self.require_player_read(account_id, actor_id)?;
        let Some(entity) = self.state.physical.entities.get(actor_id) else {
            return Ok(false);
        };
        let Some(actor) = entity.actor.as_ref() else {
            return Ok(false);
        };
        Ok(!paused
            && actor.alive
            && !actor.incapacitated
            && actor
                .participation
                .as_ref()
                .is_none_or(|state| state.phase != "inactive")
            && controlling
            && !self
                .state
                .installed
                .capabilities
                .capability_blocked(Some(entity), "actions")
                .map_err(|error| ActorReadError::Capture(error.into()))?)
    }
    pub(crate) fn read_player_events(
        &self,
        account_id: &str,
        actor_id: &str,
        event_window: usize,
        direct: bool,
        budget: &ByteBudget,
    ) -> Result<crate::experience::CapturedPlayerEvents, ActorReadError> {
        self.require_player_read(account_id, actor_id)?;
        crate::experience::capture_player_events(
            &self.state,
            actor_id,
            event_window,
            direct,
            budget,
        )
        .map_err(|error| ActorReadError::Capture(error.into()))
    }
    pub(crate) fn player_events_still_permitted(
        &self,
        account_id: &str,
        actor_id: &str,
        read: &crate::experience::CapturedPlayerEvents,
        selected_event_ids: &[String],
        budget: &ByteBudget,
    ) -> Result<bool, ActorReadError> {
        self.require_player_read(account_id, actor_id)?;
        read.still_permitted(&self.state, actor_id, selected_event_ids, budget)
            .map_err(|error| ActorReadError::Capture(error.into()))
    }
    /// Match the Source asynchronous view fence: unrelated accepted changes do
    /// not revoke an earlier view, but receiving-life/participation or one of
    /// its displayed current body leases may not disappear before publication.
    pub(crate) fn player_read_still_permitted(
        &self,
        account_id: &str,
        actor_id: &str,
        read: &AcceptedActorRead,
    ) -> Result<bool, ActorReadError> {
        self.require_player_read(account_id, actor_id)?;
        if !matches!(read.purpose, ActorReadPurpose::PlayerView)
            || read.perception.actor_id != actor_id
            || read.perception.world_id != self.state.physical.header.id
            || read.perception.evidence.generation() != self.state.generation
            || read.perception.item_offers().is_some_and(|offers| {
                !offers.permitted(&self.state, actor_id, &self.state.generation)
            })
        {
            return Ok(false);
        }
        let Some(entity) = self.state.physical.entities.get(actor_id) else {
            return Ok(false);
        };
        let Some(actor) = entity.actor.as_ref() else {
            return Ok(false);
        };
        if actor.physical_life.unwrap_or(0) != read.actor_life
            || actor.alive != read.actor_alive
            || entity.actively_participates() != read.actor_participating
        {
            return Ok(false);
        }
        let scope = crate::reception::CurrentBodyReadScope::prepare(
            &self.state.reception,
            &self.state.physical.entities,
            &self.state.installed,
            &self.state.experience,
            &crate::worlds::InstalledEvidenceMeaning,
            actor_id,
        )
        .map_err(|error| ActorReadError::Capture(error.into()))?;
        if let Some(lease) = &read.self_body_lease {
            let current = scope
                .as_ref()
                .map(|scope| scope.native_body(actor_id))
                .transpose()
                .map_err(|error| ActorReadError::Capture(error.into()))?
                .flatten();
            if current.is_none_or(|body| body.field.id != *lease) {
                return Ok(false);
            }
        }
        for body in &read.perception.bodies {
            let Some(entity) = self.state.physical.entities.get(&body.source_id) else {
                return Ok(false);
            };
            let Some(current) = scope
                .as_ref()
                .map(|scope| scope.native_body(&body.source_id))
                .transpose()
                .map_err(|error| ActorReadError::Capture(error.into()))?
                .flatten()
            else {
                return Ok(false);
            };
            if current.field.id != body.lease_id
                || entity
                    .actor
                    .as_ref()
                    .and_then(|actor| actor.physical_life)
                    .unwrap_or(0)
                    != body.physical_life.unwrap_or(0)
            {
                return Ok(false);
            }
        }
        Ok(true)
    }
    /// Only the native decision scheduler uses this entry. It is separate from
    /// account reads so a caller cannot select private NPC purpose on the wire.
    pub(crate) fn read_npc(
        &self,
        actor_id: &str,
        required_appraisals: &[crate::appraisals::AppraisalScope],
        selection: Option<RuntimeNpcSelfSelection<'_>>,
        budget: &ByteBudget,
    ) -> Result<AcceptedActorRead, ActorReadError> {
        self.require_accepted_read()?;
        if !self
            .state
            .physical
            .entities
            .get(actor_id)
            .is_some_and(|entity| {
                entity.has_memory()
                    && entity
                        .actor
                        .as_ref()
                        .is_some_and(|actor| actor.controller == "npc")
            })
        {
            return Err(ActorReadError::Denied);
        }
        let purpose = ActorReadPurpose::NpcDecision {
            bridge: selection.is_none(),
            query_origin: matches!(selection, Some(RuntimeNpcSelfSelection::Frame)),
        };
        let Some(selection) = selection else {
            return self.capture_actor_encoded(actor_id, purpose, required_appraisals, budget);
        };
        let (mut read, own) = self.capture_actor(
            actor_id,
            purpose,
            required_appraisals,
            budget,
            |product, budget| Ok((None, capture_npc_self(product, selection, budget)?)),
        )?;
        read.decision_frame = Some(own.frame.clone());
        read.npc_self = Some(own);
        Ok(read)
    }
    fn require_accepted_read(&self) -> Result<(), ActorReadError> {
        if self.fence.phase() != CandidatePhase::Idle {
            return Err(ActorReadError::Busy);
        }
        Ok(())
    }
    fn capture_actor_encoded(
        &self,
        actor_id: &str,
        purpose: ActorReadPurpose,
        required_appraisals: &[crate::appraisals::AppraisalScope],
        budget: &ByteBudget,
    ) -> Result<AcceptedActorRead, ActorReadError> {
        self.capture_actor(
            actor_id,
            purpose,
            required_appraisals,
            budget,
            |product, budget| {
                let (json, custody) = encode_actor_self(product, budget)?;
                Ok((
                    Some(EncodedActorSelf {
                        json,
                        _custody: custody,
                    }),
                    (),
                ))
            },
        )
        .map(|(read, ())| read)
    }

    fn capture_actor<T>(
        &self,
        actor_id: &str,
        purpose: ActorReadPurpose,
        required_appraisals: &[crate::appraisals::AppraisalScope],
        budget: &ByteBudget,
        prepare: impl FnOnce(
            &OwnActorProduct<'_>,
            &ByteBudget,
        ) -> Result<(Option<EncodedActorSelf>, T), ExecutionError>,
    ) -> Result<(AcceptedActorRead, T), ActorReadError> {
        // The writer's serialized lane owns this borrow. The fence alone never
        // makes tentative state readable; capture cannot overlap a mutable borrow.
        let state: &SimulationState = &self.state;
        let entity = state
            .physical
            .entities
            .get(actor_id)
            .ok_or(ExecutionError::MissingActor)?;
        let actor = entity.actor.as_ref().ok_or(ExecutionError::MissingActor)?;
        if matches!(purpose, ActorReadPurpose::NpcDecision { .. }) {
            require_supported_known_agreement_read(state, actor_id)?;
        }
        let (self_body_lease, self_body_reservation) =
            if matches!(purpose, ActorReadPurpose::PlayerView) {
                let scope = crate::reception::CurrentBodyReadScope::prepare(
                    &state.reception,
                    &state.physical.entities,
                    &state.installed,
                    &state.experience,
                    &crate::worlds::InstalledEvidenceMeaning,
                    actor_id,
                )
                .map_err(|error| ActorReadError::Capture(error.into()))?;
                let body = scope
                    .as_ref()
                    .map(|scope| scope.native_body(actor_id))
                    .transpose()
                    .map_err(|error| ActorReadError::Capture(error.into()))?
                    .flatten();
                if let Some(body) = body {
                    let guard = budget
                        .reserve(body.field.id.len())
                        .map_err(|error| ActorReadError::Capture(error.into()))?;
                    (Some(body.field.id.clone()), Some(guard))
                } else {
                    (None, None)
                }
            } else {
                (None, None)
            };
        let (own, prepared) = with_actor_self(state, actor_id, purpose, budget, prepare)?;
        let perception = capture_actor_perception(
            state, actor_id, purpose, matches!(purpose, ActorReadPurpose::PlayerView), budget,
        )?;
        let appraisals = if let ActorReadPurpose::NpcDecision { bridge, .. } = purpose {
            Some(crate::appraisals::capture_actor_appraisals(
                state,
                actor_id,
                required_appraisals,
                bridge,
                budget,
            )?)
        } else {
            None
        };
        Ok((
            AcceptedActorRead {
                native_validity: if matches!(purpose, ActorReadPurpose::NpcDecision { .. }) {
                    Some(crate::capture::DecisionValidityWitness::capture(
                        state,
                        actor_id,
                        required_appraisals,
                        budget,
                    )?)
                } else {
                    None
                },
                accepted_cut: state.accepted_cut,
                purpose,
                own,
                npc_self: None,
                decision_frame: None,
                appraisals,
                perception,
                actor_life: actor.physical_life.unwrap_or(0),
                actor_alive: actor.alive,
                actor_participating: entity.actively_participates(),
                self_body_lease,
                _self_body_reservation: self_body_reservation,
            },
            prepared,
        ))
    }
}
