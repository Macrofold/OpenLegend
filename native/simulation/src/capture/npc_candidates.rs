//! Actor-scoped preparation runs under a private candidate checkpoint. The
//! same owner displays remaining work for recall and the executable catalogue.
//! Only the catalogue path probes commands. Neither path admits an action.
use super::{ActorReadPurpose, NpcObservationSelection};
use crate::commands::{
    ActivityDisplayCursor, CommandChoiceAnswer, CommandChoiceCursor, CommandChoiceStep,
    CommandEnvelope, CompletedActivityDisplay, NativeCommand, Outcome, StatusOperation,
    WorkTransitionMode,
};
use crate::execution::{CoreMutation, ExecutionError};
use crate::geometry::{
    GeometryAnswers, GeometryBinding, GeometryQueries, RoutingScope, SightRay,
};
use crate::host::retained_size::{HeapBytes, heap_sum};
use crate::host::{ByteBudget, ByteReservation, CandidateKey};
use crate::reception::SensoryFacet;
use crate::response::ResponseWorkIdentity;
use crate::runtime::RuntimeNpcLearnedStarts;
use crate::simulation::AcceptedActorRead;
use crate::state::{Point, SurfacePoint};
use serde::Serialize;
use std::mem::size_of;

mod product;
pub(crate) use product::*;
mod enumerate;
mod geometry;
mod work;
pub(crate) use work::NpcWorkContext;
mod activity;
pub use activity::{NpcActivityChoice, NpcActivityFacts};
pub(crate) use activity::LotStamp;
mod descriptions;
use activity::NpcActivityRead;
use descriptions::DescriptionContext;
pub use descriptions::{NpcDescriptionOffer, NpcDescriptionSubject, NpcDescriptionsRequest};
pub(crate) use descriptions::NpcDescriptionsAnswer;
pub use product::NpcOfferMeaning;
mod casting;
use casting::CastTools;
mod collecting;
use collecting::CollectingSites;
mod felling;
use felling::FellingSites;
mod cooking;
use cooking::{CookingChoices, SuccessfulCooks};
mod learned;
use learned::{PendingLearned, FirstPreview};
pub(crate) use learned::PreparedLearnedContext;
mod learned_bindings;
use learned_bindings::LearnedStock;

mod fire;
use fire::FuelChoices;
mod pickup;
use pickup::PickupChoice;
pub(crate) mod gifts;
use gifts::GiftProposals;
mod defense;
mod evasion;
pub use evasion::NpcEvasionChoice;
use defense::GuardChoices;
pub use defense::NpcGuardTool;
mod melee;
use melee::MeleeChoices;
mod ranged;
use ranged::RangedChoices;

struct Target {
    body: usize,
    id: String,
    observed: Point,
    current_pose: bool,
    interaction_height: f64,
    alive: bool,
    heat_lit: Option<bool>,
    /// Observed supply of a source that can be gathered. Zero means none.
    gather_units: u64,
    /// Observed remains of this same body that still yield materials.
    harvestable: bool,
    /// Outside attention and considered solely as something to collect.
    collecting_only: bool,
    pickups: Vec<PickupChoice>,
    visible: bool,
}
#[derive(Clone, Copy)]
enum Enumerate {
    Visibility,
    Inventory,
    Pickup(usize),
    Learned(usize, usize),
    Continue,
    Stop,
    GiftProposal(usize, usize, usize),
    Follow(usize, usize),
    Status(usize, usize),
    Evade(usize),
    Probe(usize),
    Approach(usize),
    Collect(usize),
    Fell(usize),
    Fish(usize, usize),
    Fire(usize, usize),
    Cook(usize, usize),
    Strike(usize, usize),
    EquippedStrike(usize, usize),
    Ranged(usize, usize, usize),
    Guard(usize, usize),
    CurrentWork(usize),
    PausedWork(usize),
    Done,
}
pub(crate) struct NpcCandidateCursor {
    actor: String,
    candidate: CandidateKey,
    coverage: Option<NpcOfferCoverage>,
    learned_starts: Option<RuntimeNpcLearnedStarts>,
    learned_manifest: Option<crate::activity::LearnedManifestRead>,
    learned_meter: Option<crate::work::MeterToken>,
    selection: Option<NpcObservationSelection>,
    targets: Vec<Target>,
    stage: Enumerate,
    preview_routing: Option<RoutingScope>,
    queries: Option<GeometryQueries>,
    _query_storage: Option<ByteReservation>,
    sight: Option<crate::reception::SightBatch>,
    sight_checked: bool,
    child: Option<CommandChoiceCursor>,
    plan_display: Option<ActivityDisplayCursor>,
    plan_display_slot: Option<(bool, usize)>,
    work_context: Option<NpcWorkContext>,
    child_copy: Option<ByteReservation>,
    pending: Option<PreparedNpcOffer>,
    pending_learned: Option<PendingLearned>,
    first_previews: Vec<FirstPreview>,
    learned_stock: Option<LearnedStock>,
    learned_retry_from: usize,
    learned_refusal: Option<(Outcome, ByteReservation)>,
    blocked_learned: Vec<PreparedLearnedContext>,
    successful_fire: Vec<(usize, bool)>,
    offers: Vec<PreparedNpcOffer>,
    pending_trade_counters: Vec<(usize, PreparedNpcOffer)>,
    work: Option<ResponseWorkIdentity>,
    work_storage: Option<ByteReservation>,
    budget: ByteBudget,
    storage: Option<ByteReservation>,
    _cursor_storage: ByteReservation,
    done: bool,
    description_context: Option<DescriptionContext>,
    description_request: Option<std::sync::Arc<NpcDescriptionsRequest>>,
    descriptions_done: bool,
    activity_done: Option<NpcActivityRead>,
    cast_tools: Option<CastTools>,
    collecting: Option<CollectingSites>,
    felling: Option<FellingSites>,
    cooking: Option<CookingChoices>,
    successful_cooks: Option<SuccessfulCooks>,
    learned_coverage_complete: bool,
    fuels: Option<FuelChoices>,
    gift_proposals: Option<GiftProposals>,
    guard_threat: Option<crate::runtime::RuntimeNpcGuardThreat>,
    guard_choices: Option<GuardChoices>,
    melee_choices: Option<MeleeChoices>,
    ranged_choices: Option<RangedChoices>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct CommandInput<'a> {
    actor_id: &'a str,
    id: &'a str,
    #[serde(skip_serializing_if = "Option::is_none")]
    purpose: Option<&'a str>,
    #[serde(rename = "type")]
    kind: &'a str,
    #[serde(skip_serializing_if = "Option::is_none")]
    target_id: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    expected_action_id: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    definition_id: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    item_id: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    quantity: Option<u64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    expected_claim_revision: Option<u64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    operation: Option<StatusOperation>,
    #[serde(skip_serializing_if = "Option::is_none")]
    destination: Option<&'a SurfacePoint>,
    #[serde(skip_serializing_if = "Option::is_none")]
    manner: Option<crate::scenery::Manner>,
}
impl<'a> CommandInput<'a> {
    fn new(actor: &'a str, id: &'a str, kind: &'a str) -> Self {
        Self {
            actor_id: actor,
            id,
            purpose: None,
            kind,
            target_id: None,
            expected_action_id: None,
            definition_id: None,
            item_id: None,
            quantity: None,
            expected_claim_revision: None,
            operation: None,
            destination: None,
            manner: None,
        }
    }
}

impl NpcCandidateCursor {
    /// A missing offer coverage selects only the recall view of current work.
    /// Both paths own the same-cut attended body selection.
    pub(crate) fn prepare(
        core: &CoreMutation<'_>,
        read: &AcceptedActorRead,
        expanded: &[usize],
        event_sources: Option<super::NpcEventSourceSelection<'_>>,
        coverage: Option<NpcOfferCoverage>,
        learned_starts: Option<RuntimeNpcLearnedStarts>,
        guard_threat: Option<crate::runtime::RuntimeNpcGuardThreat>,
        candidate: CandidateKey,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        if candidate.base_cut != read.accepted_cut
            || !matches!(read.purpose, ActorReadPurpose::NpcDecision { .. })
        {
            return Err(ExecutionError::InvalidCheckpoint);
        }
        if let Some(starts) = &learned_starts {
            starts.check_custody(budget)?;
        }
        // Attention limits detailed tracking, not sight. The nearest sources to
        // collect from are considered even when the actor attends elsewhere.
        let nearby = coverage
            .map(|_| collecting::nearby(core.state, read, budget))
            .transpose()?;
        let selection = NpcObservationSelection::prepare(
            core.state,
            read,
            expanded,
            event_sources,
            nearby.as_ref().map_or(&[][..], |nearby| nearby.bodies()),
            budget,
        )?;
        drop(nearby);
        let offered_bodies = coverage.map_or(&[][..], |_| selection.body_ordinals());
        let bytes = offered_bodies
            .len()
            .checked_mul(size_of::<Target>())
            .and_then(|n| n.checked_add(read.perception.actor_id.len() + size_of::<Self>()))
            .ok_or(ExecutionError::Capacity)?;
        let mut storage = budget.reserve(bytes)?;
        let mut targets = Vec::with_capacity(offered_bodies.len());
        let cut = read.perception.evidence.cut();
        let receiver = core
            .state
            .physical
            .entities
            .get(&read.perception.actor_id)
            .ok_or(ExecutionError::MissingActor)?;
        let actor = receiver
            .actor
            .as_ref()
            .ok_or(ExecutionError::MissingActor)?;
        let can_pick_up = !offered_bodies.is_empty()
            && crate::consumption::action_problem(
                &core.state.installed,
                receiver,
                core.state.physical.header.paused,
            )?
            .is_none();
        for &index in offered_bodies {
            let binding = &read.perception.bodies[index];
            if binding.source_id == read.perception.actor_id {
                continue;
            }
            let facets = &cut.current[binding.first..binding.first + binding.count];
            let body = facets
                .iter()
                .find_map(|facet| match &facet.value {
                    SensoryFacet::Body { body } => Some(body),
                    _ => None,
                })
                .ok_or(ExecutionError::Invariant)?;
            let target = core
                .state
                .physical
                .entities
                .get(&binding.source_id)
                .ok_or(ExecutionError::MissingEntity)?;
            let profile = crate::status::effective_body_profile(target, budget)?;
            storage.resize(
                storage
                    .bytes()
                    .checked_add(binding.source_id.len())
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            let collecting_only = selection.collecting_only(index);
            let pickups = if can_pick_up && !collecting_only {
                PickupChoice::capture(core.state, receiver, target, facets, &mut storage)?
            } else {
                Vec::new()
            };
            targets.push(Target {
                body: index,
                id: binding.source_id.clone(),
                observed: body.position,
                // Sight is checked in one batch before any offers. A later
                // profile may only fill in height on this exact observation.
                current_pose: target.physical_life() == binding.physical_life
                    && target.world_position() == Some(body.position)
                    && target.spatial.heading == body.heading
                    && target.world_support().map(|(_, id)| id) == body.support_surface_id.as_deref()
                    && profile.height == body.height
                    && profile.radius == body.radius,
                interaction_height: profile.interaction_height,
                alive: target.actor.as_ref().is_some_and(|actor| actor.alive),
                heat_lit: body.heat_lit,
                gather_units: crate::gathering::observed_source(core.state, &binding.source_id, body)
                    .map_or(0, |(_, quantity)| quantity),
                harvestable: collecting::harvestable(target, binding, body),
                collecting_only,
                pickups,
                visible: false,
            });
        }
        let (work, work_storage) = coverage
            .map(|_| ResponseWorkIdentity::capture(core.state, &read.perception.actor_id, budget))
            .transpose()?
            .unzip();
        let work_context = NpcWorkContext::prepare(core, &read.perception.actor_id, budget)?;
        let description_context = coverage
            .map(|_| DescriptionContext::prepare(core, read, offered_bodies, budget))
            .transpose()?;
        let guard_threat = guard_threat.filter(|threat| {
            threat.for_receiver(core.state, &receiver.id, receiver.physical_life())
        });
        let stage = if !actor.alive || actor.incapacitated || core.state.physical.header.paused {
            Enumerate::Done
        } else if coverage.is_none() {
            Enumerate::CurrentWork(0)
        } else {
            Enumerate::Visibility
        };
        Ok(Self {
            actor: read.perception.actor_id.clone(),
            candidate,
            coverage,
            learned_starts,
            learned_manifest: None,
            learned_meter: None,
            selection: Some(selection),
            targets,
            stage,
            preview_routing: None,
            queries: None,
            _query_storage: None,
            sight: None,
            sight_checked: false,
            child: None,
            plan_display: None,
            plan_display_slot: None,
            work_context: Some(work_context),
            child_copy: None,
            pending: None,
            pending_learned: None,
            first_previews: Vec::new(),
            learned_stock: None,
            learned_retry_from: 0,
            learned_refusal: None,
            blocked_learned: Vec::new(),
            successful_fire: Vec::new(),
            offers: Vec::new(),
            pending_trade_counters: Vec::new(),
            work,
            work_storage,
            budget: budget.clone(),
            storage: Some(budget.reserve(size_of::<PreparedNpcRead>())?),
            _cursor_storage: storage,
            done: false,
            description_context,
            description_request: None,
            descriptions_done: false,
            activity_done: None,
            cast_tools: None,
            collecting: None,
            felling: None,
            cooking: None,
            successful_cooks: None,
            learned_coverage_complete: true,
            fuels: None,
            gift_proposals: None,
            guard_threat,
            guard_choices: None,
            melee_choices: None,
            ranged_choices: None,
        })
    }
    fn reserve(&mut self, bytes: usize) -> Result<(), ExecutionError> {
        let storage = self
            .storage
            .as_mut()
            .ok_or(ExecutionError::InvalidCheckpoint)?;
        storage.resize(
            storage
                .bytes()
                .checked_add(bytes)
                .ok_or(ExecutionError::Capacity)?,
        )?;
        Ok(())
    }
    fn append(&mut self, offer: PreparedNpcOffer) -> Result<(), ExecutionError> {
        if offer
            .command
            .handover()
            .and_then(crate::handover::NpcHandover::unproven_counter)
            .is_some()
        {
            self.reserve(size_of::<(usize, PreparedNpcOffer)>())?;
            self.pending_trade_counters
                .try_reserve_exact(1)
                .map_err(|_| ExecutionError::Capacity)?;
            self.pending_trade_counters.push((self.offers.len(), offer));
            return Ok(());
        }
        if self.offers.len() == self.offers.capacity() {
            let next = self
                .offers
                .capacity()
                .max(2)
                .checked_mul(2)
                .ok_or(ExecutionError::Capacity)?;
            self.reserve(
                (next - self.offers.capacity())
                    .checked_mul(size_of::<PreparedNpcOffer>())
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            self.offers.reserve_exact(next - self.offers.len());
        }
        self.offers.push(offer);
        Ok(())
    }
    fn command(
        &self,
        input: &CommandInput<'_>,
    ) -> Result<(NativeCommand, ByteReservation), ExecutionError> {
        let fields = 3
            + usize::from(input.purpose.is_some())
            + usize::from(input.target_id.is_some())
            + usize::from(input.expected_action_id.is_some())
            + usize::from(input.definition_id.is_some())
            + usize::from(input.item_id.is_some())
            + usize::from(input.quantity.is_some())
            + usize::from(input.expected_claim_revision.is_some())
            + usize::from(input.operation.is_some())
            + usize::from(input.destination.is_some())
            + usize::from(input.manner.is_some());
        self.bind_offer(input.id, input.purpose, input, fields, 0, |envelope| {
            let target = || input.target_id.ok_or(ExecutionError::Invariant).map(str::to_owned);
            let definition = || input.definition_id.ok_or(ExecutionError::Invariant).map(str::to_owned);
            Ok(match input.kind {
                "cancel" => NativeCommand::Cancel {
                    envelope,
                    expected_action_id: input.expected_action_id.map(str::to_owned),
                    dismiss_review: false,
                },
                "inspect-inventory" => NativeCommand::InspectInventory {
                    envelope, selected: None, world: None,
                },
                "follow" => NativeCommand::Follow {
                    envelope,
                    target_id: target()?,
                    target_life: None,
                    distance: None,
                    parameters: crate::movement::follow::FollowParameters {
                        relation: None, on_lost: None, until: None, complete: None,
                    },
                },
                "status-effect" => NativeCommand::StatusEffect {
                    envelope,
                    target_id: target()?,
                    definition_id: definition()?,
                    operation: input.operation.ok_or(ExecutionError::Invariant)?,
                    facing_heading: None,
                    resting_place_id: None,
                    resting_bay: None,
                },
                "move" => NativeCommand::Move {
                    preference: None,
                    envelope,
                    goal: crate::commands::MoveGoal::Point(input.destination.ok_or(ExecutionError::Invariant)?.clone().into()),
                },
                "evade" => NativeCommand::Evade {
                    envelope,
                    destination: input.destination.ok_or(ExecutionError::Invariant)?.clone().into(),
                },
                "fish" => NativeCommand::Fish {
                    envelope,
                    target_id: target()?,
                    item_id: input.item_id.ok_or(ExecutionError::Invariant)?.into(),
                },
                "gather" => NativeCommand::Gather {
                    envelope,
                    target_id: target()?,
                    tool: crate::gathering::ToolChoice::new(None, None)
                        .ok_or(ExecutionError::Invariant)?,
                },
                "harvest" => NativeCommand::Harvest {
                    envelope,
                    target_id: target()?,
                },
                "work-scenery" => NativeCommand::WorkScenery {
                    envelope,
                    target_id: target()?,
                    manner: input.manner.ok_or(ExecutionError::Invariant)?,
                },
                "eat" => NativeCommand::Eat {
                    envelope,
                    item_id: input.item_id.ok_or(ExecutionError::Invariant)?.into(),
                },
                "pickup" => NativeCommand::Pickup {
                    envelope,
                    target_id: target()?,
                    item_id: Some(input.item_id.ok_or(ExecutionError::Invariant)?.into()),
                    quantity: input.quantity,
                    expected_claim_revision: input.expected_claim_revision,
                },
                "strike" => NativeCommand::Strike {
                    envelope,
                    target_id: target()?,
                    target_life: None,
                    definition_id: definition()?,
                    weapon_item_id: None,
                    auto_equip: None,
                    aim_point: None,
                },
                _ => return Err(ExecutionError::UnsupportedFamily),
            })
        })
    }

    fn bind_offer(
        &self,
        id: &str,
        purpose: Option<&str>,
        input: &impl Serialize,
        fields: usize,
        map_storage: usize,
        bind: impl FnOnce(CommandEnvelope) -> Result<NativeCommand, ExecutionError>,
    ) -> Result<(NativeCommand, ByteReservation), ExecutionError> {
        let length =
            crate::encoding::json_record_len(input).map_err(|_| ExecutionError::Invariant)?;
        // The emitted form and its immutable backing may overlap. The
        // borrowed arguments bound the copied typed text by the same length.
        let mut guard = self.budget.reserve(
            length
                .checked_mul(3)
                .and_then(|bytes| bytes.checked_add(map_storage))
                .and_then(|bytes| bytes.checked_add(size_of::<CommandEnvelope>()))
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let envelope = CommandEnvelope::offered(id, &self.actor, purpose, input, fields)
            .map_err(|_| ExecutionError::Invariant)?;
        let command = bind(envelope)?;
        guard.resize(command.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        Ok((command, guard))
    }

    fn start(
        &mut self,
        core: &mut CoreMutation<'_>,
        id: (String, ByteReservation),
        meaning: NpcOfferMeaning,
        command: NativeCommand,
        mut guard: ByteReservation,
        transition: WorkTransitionMode,
    ) -> Result<(), ExecutionError> {
        let (id, id_guard) = id;
        guard.merge(id_guard)?;
        let copy = self
            .budget
            .reserve(command.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        let preview = command.clone();
        self.preview_offer(
            core,
            preview,
            copy,
            PreparedNpcOffer {
                description: None,
                id,
                meaning,
                command: PreparedNpcInstruction::Command(command),
                transition,
                temporary: None,
                next_at: None,
                _storage: guard,
            },
        )
    }

    fn preview_offer(
        &mut self,
        core: &mut CoreMutation<'_>,
        command: NativeCommand,
        copy: ByteReservation,
        offer: PreparedNpcOffer,
    ) -> Result<(), ExecutionError> {
        let binding = GeometryBinding::new(
            self.candidate,
            core.state.geometry_revision(),
            core.journal.next_provider_serial()?,
        );
        let mut child = CommandChoiceCursor::new(command, offer.transition, binding, &self.budget)?;
        if offer.command.command().is_some_and(|c| c.envelope().actor_id == self.actor) {
            child.use_routing(self.preview_routing.clone());
        }
        self.child = Some(child);
        self.child_copy = Some(copy);
        self.pending = Some(offer);
        Ok(())
    }
    fn id(&self, parts: &[&str]) -> Result<(String, ByteReservation), ExecutionError> {
        let bytes = parts
            .iter()
            .try_fold(0usize, |n, p| n.checked_add(p.len()))
            .ok_or(ExecutionError::Capacity)?;
        let guard = self.budget.reserve(bytes)?;
        let mut id = String::with_capacity(bytes);
        for part in parts {
            id.push_str(part)
        }
        Ok((id, guard))
    }
    pub(crate) fn geometry_request(&self) -> Option<&GeometryQueries> {
        self.queries
            .as_ref()
            .or_else(|| {
                self.sight
                    .as_ref()
                    .map(crate::reception::SightBatch::queries)
            })
            .or_else(|| {
                self.child
                    .as_ref()
                    .and_then(CommandChoiceCursor::geometry_request)
            })
    }
    pub(crate) fn display_cursor(&mut self) -> Option<&mut ActivityDisplayCursor> {
        self.plan_display.as_mut().or_else(|| {
            self.child
                .as_mut()
                .and_then(CommandChoiceCursor::display_cursor)
        })
    }
    pub(crate) fn abort(&mut self, core: &mut CoreMutation<'_>) -> Result<(), ExecutionError> {
        if let Some(child) = self.child.as_mut() {
            child.abort(core)?
        }
        self.finish_learned_offers(core)?;
        self.done = true;
        Ok(())
    }

    pub(crate) fn step<'a>(
        &'a mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<NpcCandidateAnswer>,
    ) -> Result<NpcCandidateStep<'a>, ExecutionError> {
        if self.done {
            return Err(ExecutionError::InvalidCheckpoint);
        }
        let mut child_answer = None;
        if let Some(answer) = answer {
            match answer {
                NpcCandidateAnswer::Descriptions(answer) => {
                    let request = self
                        .description_request
                        .as_ref()
                        .ok_or(ExecutionError::InvalidCheckpoint)?;
                    if request.binding != answer.binding {
                        return Err(ExecutionError::InvalidCheckpoint);
                    }
                    if answer.descriptions.len() != self.offers.len() {
                        // The pure formatter may shed precisely the optional
                        // learned suffix, but every ordinary offer must survive.
                        let ordinary = request.ordinary_offer_count();
                        if answer.descriptions.len() != ordinary
                            || self.discard_learned_offers() != Some(ordinary)
                        {
                            return Err(ExecutionError::InvalidCheckpoint);
                        }
                    }
                    self.description_request = None;
                    let mut descriptions = answer.descriptions;
                    let bytes = descriptions.heap_bytes().ok_or(ExecutionError::Capacity)?;
                    if let Err(error) = self.reserve(bytes) {
                        self.blocked_learned = Vec::new();
                        if self.reserve(bytes).is_err() {
                            let Some(first) = self.discard_learned_offers() else { return Err(error); };
                            descriptions.truncate(first);
                            self.reserve(descriptions.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
                        }
                    }
                    for (offer, description) in self.offers.iter_mut().zip(descriptions) {
                        // Completed interaction terms already carry their
                        // authored wording. The formatter adds no more detail.
                        if matches!(
                            offer.meaning,
                            NpcOfferMeaning::Handover { .. } | NpcOfferMeaning::PublicAppeal
                        ) {
                            continue;
                        }
                        if let Some(prepared) = offer.description.as_mut() {
                            casting::append_offer_details(
                                prepared,
                                &description,
                                &mut offer._storage,
                                &self.budget,
                            )?;
                        } else {
                            offer.description = Some(description);
                        }
                    }
                    self.activity_done
                        .as_mut()
                        .ok_or(ExecutionError::Invariant)?
                        .finish_labels(answer.activity_labels)?;
                    self.descriptions_done = true;
                }
                NpcCandidateAnswer::Geometry(answer) if self.sight.is_some() => {
                    let sight = self
                        .sight
                        .take()
                        .ok_or(ExecutionError::Invariant)?
                        .finish(answer)
                        .map_err(sensor_error)?;
                    self.sight_checked = true;
                    for target in &mut self.targets {
                        target.visible = sight.seen(&target.id) == Some(true);
                    }
                    let selection = self.selection.as_ref().ok_or(ExecutionError::Invariant)?;
                    self.targets.retain(|target| target.visible || !selection.sight_only(target.body));
                }
                NpcCandidateAnswer::Geometry(answer) if self.queries.is_some() => {
                    if self.felling.is_some() {
                        self.finish_tree_sight(answer)?
                    } else {
                        self.finish_gift_reach(core, answer)?
                    }
                }
                NpcCandidateAnswer::Geometry(answer) => {
                    child_answer = Some(CommandChoiceAnswer::Geometry(answer))
                }
                NpcCandidateAnswer::Display(answer) if self.plan_display.is_some() => {
                    self.finish_work_view(core, answer)?;
                }
                NpcCandidateAnswer::Display(answer) => {
                    child_answer = Some(CommandChoiceAnswer::Display(answer))
                }
            }
        }
        loop {
            if self.description_request.is_some() {
                return Ok(NpcCandidateStep::Descriptions(
                    self.description_request
                        .as_ref()
                        .ok_or(ExecutionError::Invariant)?,
                ));
            }
            if self.sight.is_some() {
                return Ok(NpcCandidateStep::Geometry(
                    self.sight
                        .as_ref()
                        .ok_or(ExecutionError::Invariant)?
                        .queries(),
                ));
            }
            if self.plan_display.is_some() {
                return Ok(NpcCandidateStep::Display(
                    self.plan_display
                        .as_mut()
                        .ok_or(ExecutionError::Invariant)?,
                ));
            }
            if self.queries.is_some() {
                return Ok(NpcCandidateStep::Geometry(
                    self.queries.as_ref().ok_or(ExecutionError::Invariant)?,
                ));
            }
            if let Some(child) = self.child.as_mut() {
                let completed = match child.step(core, child_answer.take()) {
                    Ok(CommandChoiceStep::Complete(value)) => Some(value),
                    Ok(_) => None,
                    Err(error) if self.pending_learned.is_some() && learned::limited(&error) =>
                    {
                        child.abort(core)?;
                        self.pending_learned = None;
                        self.child = None;
                        self.learned_coverage_complete = false;
                        self.finish_learned_offers(core)?;
                        continue;
                    }
                    Err(error) => return Err(error),
                };
                if let Some(completed) = completed {
                    let already_near = completed.already_near;
                    let approaching = completed.approaching;
                    let (outcome, guard) = completed.into_parts();
                    if let Some(pending) = self.pending_learned.take() {
                        self.child = None;
                        match self.complete_learned(core, pending, outcome, guard, approaching) {
                            Ok(()) => (),
                            Err(error) if learned::limited(&error) => {
                                self.learned_coverage_complete = false;
                                self.finish_learned_offers(core)?;
                            }
                            Err(error) => return Err(error),
                        }
                        continue;
                    }
                    let mut offer = self.pending.take().ok_or(ExecutionError::Invariant)?;
                    if outcome.ok && !already_near {
                        self.describe_collecting(core, &mut offer)?;
                        self.describe_felling(core, &mut offer)?;
                        self.describe_cast(core, &mut offer)?;
                        self.describe_cooking(core, &mut offer)?;
                        self.describe_fire(core, &mut offer)?;
                        self.describe_equipped_strike(core, &mut offer)?;
                        self.describe_ranged(core, &mut offer)?;
                        match self.record_successful_cook(core, &offer, approaching) {
                            Ok(()) => (),
                            Err(ExecutionError::Capacity) => {
                                self.successful_cooks = None;
                                self.learned_coverage_complete = false;
                            }
                            Err(error) => return Err(error),
                        }
                        if let Some(proposals) = self.gift_proposals.as_mut()
                            && offer
                                .command
                                .handover()
                                .is_some_and(|choice| !choice.offered_lots().is_empty())
                        {
                            proposals.completed += 1;
                        }
                        if matches!(offer.meaning, NpcOfferMeaning::FireCare { .. })
                            && matches!(self.learned_starts.as_ref(), Some(RuntimeNpcLearnedStarts::Ranked(methods, _)) if !methods.is_empty())
                        {
                            if self.successful_fire.len() == self.successful_fire.capacity() {
                                let extra = self.successful_fire.capacity().max(1);
                                if self.reserve(extra.checked_mul(size_of::<(usize, bool)>()).ok_or(ExecutionError::Capacity)?).is_err()
                                    || self.successful_fire.try_reserve_exact(extra).is_err()
                                {
                                    self.learned_coverage_complete = false;
                                }
                            }
                            if self.successful_fire.len() < self.successful_fire.capacity() {
                                self.successful_fire.push((self.offers.len(), approaching));
                            }
                        }
                        self.append(offer)?;
                    } else if matches!(
                        offer.meaning,
                        NpcOfferMeaning::Strike { .. } | NpcOfferMeaning::Evade { .. }
                    )
                        && matches!(
                            outcome.code.as_str(),
                            "combat-recovery" | "evasion-recovery"
                        )
                    {
                        offer.next_at = core
                            .state
                            .physical
                            .entities
                            .get(&self.actor)
                            .and_then(|entity| entity.actor.as_ref())
                            .and_then(|actor| {
                                if outcome.code == "combat-recovery" {
                                    actor.combat_ready_at
                                } else {
                                    actor.evasion_ready_at
                                }
                            });
                        offer.temporary = Some(outcome);
                        offer._storage.merge(guard)?;
                        self.append(offer)?;
                    }
                    self.child = None;
                    self.child_copy = None;
                } else if self.child.as_ref().and_then(CommandChoiceCursor::geometry_request).is_some() {
                    let query = self.child.as_ref().and_then(CommandChoiceCursor::geometry_request)
                        .ok_or(ExecutionError::Invariant)?;
                    // Point, Follow and work previews plan from the same actor's
                    // observations. Share only that immutable view within this
                    // cursor, never the physical scene or a route to a prior goal.
                    if self.preview_routing.is_none()
                        && (!query.routes.is_empty() || query.planning_support)
                        && matches!(query.routing, RoutingScope::Character(_))
                        && (self.pending_learned.is_some() || self.pending.as_ref().and_then(|offer| offer.command.command())
                            .is_some_and(|c| c.envelope().actor_id == self.actor))
                    {
                        self.preview_routing = Some(query.routing.clone());
                    }
                    return Ok(NpcCandidateStep::Geometry(query));
                } else {
                    return Ok(NpcCandidateStep::Display(
                        self.child
                            .as_mut()
                            .and_then(CommandChoiceCursor::display_cursor)
                            .ok_or(ExecutionError::Invariant)?,
                    ));
                }
                continue;
            }
            if child_answer.is_some() {
                return Err(ExecutionError::InvalidCheckpoint);
            }
            if self.enumerate(core)? {
                continue;
            }
            if self.coverage.is_none() {
                self.done = true;
                return Ok(NpcCandidateStep::Complete(PreparedNpcRead::Recall(
                    PreparedNpcRecall {
                        selection: self.selection.take().ok_or(ExecutionError::Invariant)?,
                        work_context: self.work_context.take().ok_or(ExecutionError::Invariant)?,
                        _storage: self.storage.take().ok_or(ExecutionError::Invariant)?,
                    },
                )));
            }
            if self.activity_done.is_none() {
                let activity = NpcActivityRead::prepare(
                    core, &self.actor, &self.targets, &self.budget,
                )?;
                // The optional portion must not block the rest of a usable decision.
                match self.offer_portion(core, &activity) {
                    Ok(()) | Err(ExecutionError::Capacity) => (),
                    Err(error) => return Err(error),
                }
                self.activity_done = Some(activity);
                // Required and ordinary alternatives are prepared first.
                // Positive acquisitions then fill their independent suggestion slots.
                if self.learned_starts.is_some() {
                    self.stage = Enumerate::Learned(0, 0);
                    continue;
                }
            }
            if !self.descriptions_done
                && (!self.offers.is_empty()
                    || self
                        .activity_done
                        .as_ref()
                        .is_some_and(|activity| !activity.labels.is_empty()))
            {
                match NpcDescriptionsRequest::prepare(
                    core,
                    &mut self.description_context,
                    &self.targets,
                    &self.offers,
                    self.activity_done
                        .as_ref()
                        .ok_or(ExecutionError::Invariant)?,
                    self.candidate,
                    &self.budget,
                ) {
                    Ok(request) => self.description_request = Some(request),
                    Err(ExecutionError::Capacity) if !self.blocked_learned.is_empty() => {
                        self.blocked_learned = Vec::new();
                    }
                    Err(ExecutionError::Capacity) if self.discard_learned_offers().is_some() => (),
                    Err(error) => return Err(error),
                }
                continue;
            }
            self.description_context = None;
            self.done = true;
            self.reserve(
                self.targets
                    .len()
                    .checked_mul(size_of::<usize>())
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            let mut visible_body_ordinals = Vec::with_capacity(self.targets.len());
            visible_body_ordinals.extend(
                self.targets
                    .iter()
                    .filter(|target| target.visible)
                    .map(|target| target.body),
            );
            self.selection.as_mut().ok_or(ExecutionError::Invariant)?
                .finish_sight(&visible_body_ordinals);
            return Ok(NpcCandidateStep::Complete(PreparedNpcRead::Offers(
                PreparedNpcCandidates {
                    offers: std::mem::take(&mut self.offers),
                    learned_coverage_complete: self.learned_coverage_complete,
                    blocked_learned: std::mem::take(&mut self.blocked_learned),
                    pending_trade_counters: std::mem::take(&mut self.pending_trade_counters),
                    trade: None,
                    work_context: self.work_context.take().ok_or(ExecutionError::Invariant)?,
                    sight_checked: self.sight_checked,
                    visible_body_ordinals,
                    activity: self.activity_done.take().ok_or(ExecutionError::Invariant)?,
                    selection: self.selection.take().ok_or(ExecutionError::Invariant)?,
                    work: self.work.take().ok_or(ExecutionError::Invariant)?,
                    _work_storage: self.work_storage.take().ok_or(ExecutionError::Invariant)?,
                    _storage: self.storage.take().ok_or(ExecutionError::Invariant)?,
                },
            )));
        }
    }
}
fn sensor_error(error: crate::reception::SensorError) -> ExecutionError {
    use crate::reception::SensorError::*;
    match error {
        Capacity => ExecutionError::Capacity,
        MissingObserver => ExecutionError::MissingActor,
        PhysicalPosition => ExecutionError::InvalidPosition,
        UnsupportedFamily => ExecutionError::UnsupportedFamily,
        Capability | Geometry => ExecutionError::Invariant,
    }
}
