//! Offer gathering from stocked sources and harvesting fresh remains.
//! Without these a resident could only reach either through a full generated
//! reply, so a hungry one beside berries was never shown them as a choice.
//! Contract: docs/action-capabilities.md#action-availability-and-temporary-execution
//!
//! One offer per material, plus one for remains, keeps the list short. Sources
//! are tried nearest first, and a refused one yields to the next of its kind:
//! the nearest patch can be behind a river. The ordinary command preview still
//! owns sight, reach, tools and permission, and execution checks them again.
//!
//! Detailed attention holds only a few subjects, so it cannot decide what is
//! offered here: a resident watching a visitor must still be able to choose the
//! berries beside them. `nearby` therefore reads all received sight, and only a
//! source that earns an offer stays in the decision and its prompt.
//!
//! A kind the resident is already collecting is left out; see `underway`.
use super::*;
use crate::capture::CapturedBodyBinding;
use crate::gathering::{self, GatheringBinding, GatheringMode};
use crate::narration::{NameArticle, name_phrase};
use crate::plans::{PlanStatus, StepStatus};
use crate::simulation::SimulationState;
use crate::text::JsText;
use crate::worlds::{base_gathering, base_harvest};

/// Installed material ordinals keep the order of kinds stable between reads.
#[derive(Clone, Copy, Eq, Ord, PartialEq, PartialOrd)]
enum Kind {
    Material(usize),
    Remains,
}

/// Nearest sources of one kind considered beyond detailed attention. More than
/// one, because the nearest can be hidden, taken or out of reach.
/// Contract: docs/limits/cognition.md#cg18--nearest-gathering-and-harvesting-choices
pub(super) const NEARBY_PER_KIND: usize = 3;

struct Site {
    kind: Kind,
    distance: f64,
    /// A target index, or a body ordinal before targets exist.
    target: usize,
}

/// Order kinds together, then each kind by distance.
fn by_distance(left: &Site, right: &Site) -> std::cmp::Ordering {
    left.kind
        .cmp(&right.kind)
        .then(left.distance.total_cmp(&right.distance))
        .then(left.target.cmp(&right.target))
}

pub(super) struct NearbySources {
    bodies: Vec<usize>,
    _storage: ByteReservation,
}

impl NearbySources {
    pub(super) fn bodies(&self) -> &[usize] {
        &self.bodies
    }
}

/// Find the nearest received sources of each kind in one pass over the actor's
/// current sight. The candidate sight check still decides whether each is seen.
pub(super) fn nearby(
    state: &SimulationState,
    read: &AcceptedActorRead,
    budget: &ByteBudget,
) -> Result<NearbySources, ExecutionError> {
    let entities = &state.physical.entities;
    let actor = entities
        .get(&read.perception.actor_id)
        .ok_or(ExecutionError::MissingActor)?;
    let origin = actor
        .world_position()
        .ok_or(ExecutionError::InvalidPosition)?;
    let cut = read.perception.evidence.cut();
    // Only a body able to do hand work can be offered either action.
    let rules = &state.installed.occurrence_rules.value().response.offers;
    let works = actor
        .actor
        .as_ref()
        .and_then(|actor| actor.body.as_ref())
        .is_some_and(|body| rules.manual_work_body_plans.contains(&body.plan));
    let received = if works { read.perception.bodies.len() } else { 0 };
    let storage = budget.reserve(
        size_of::<Site>()
            .checked_add(size_of::<usize>())
            .and_then(|bytes| bytes.checked_mul(received))
            .ok_or(ExecutionError::Capacity)?,
    )?;
    let mut sites = Vec::with_capacity(received);
    for (ordinal, binding) in read.perception.bodies.iter().take(received).enumerate() {
        let body = cut.current[binding.first..binding.first + binding.count]
            .iter()
            .find_map(|facet| match &facet.value {
                SensoryFacet::Body { body } => Some(body),
                _ => None,
            });
        let Some((body, entity)) = body.zip(entities.get(&binding.source_id)) else {
            continue;
        };
        let kind = if harvestable(entity, binding, body) {
            Kind::Remains
        } else if let Some((source, 1..)) =
            gathering::observed_source(state, &binding.source_id, body)
        {
            material(state, &source)?
        } else {
            continue;
        };
        sites.push(Site {
            kind,
            distance: crate::spatial::distance(origin, body.position),
            target: ordinal,
        });
    }
    sites.sort_unstable_by(by_distance);
    let bodies = sites
        .iter()
        .enumerate()
        .filter(|(index, site)| {
            index
                .checked_sub(NEARBY_PER_KIND)
                .is_none_or(|earlier| sites[earlier].kind != site.kind)
        })
        .map(|(_, site)| site.target)
        .collect();
    Ok(NearbySources {
        bodies,
        _storage: storage,
    })
}

/// Fresh remains of the same body the actor observed.
pub(super) fn harvestable(
    entity: &crate::state::Entity,
    binding: &CapturedBodyBinding,
    body: &crate::reception::ObservedBody,
) -> bool {
    body.remains_phase.is_some()
        && entity.physical_life() == binding.physical_life
        && base_harvest::fresh(entity)
}

fn material(
    state: &SimulationState,
    source: &gathering::Source<'_>,
) -> Result<Kind, ExecutionError> {
    state
        .installed
        .retained
        .items
        .get_index_of(&source.stock.definition_id)
        .map(Kind::Material)
        .ok_or(ExecutionError::Invariant)
}

/// The work an active plan is doing or will still do. The separate choice to
/// continue covers it. Choosing it afresh would cancel it, lose its progress
/// and prompt another decision about the cancellation, which can then repeat.
/// A blocked plan does not count: replacing it is how it is cleared.
pub(super) fn active_commands<'a>(
    state: &'a SimulationState,
    actor: &str,
) -> impl Iterator<Item = &'a NativeCommand> + use<'a> {
    state
        .physical
        .entities
        .get(actor)
        .and_then(|entity| entity.actor.as_ref())
        .and_then(|actor| actor.agency.plan.as_ref())
        .filter(|plan| plan.status == PlanStatus::Active)
        .into_iter()
        .flat_map(|plan| &plan.steps)
        .filter(|step| matches!(step.status, StepStatus::Queued | StepStatus::Running))
        .map(|step| &step.command)
}

/// Whether an active plan already collects this kind.
fn underway(state: &SimulationState, actor: &str, kind: Kind) -> Result<bool, ExecutionError> {
    for command in active_commands(state, actor) {
        let collected = match command {
            NativeCommand::Harvest { .. } => Some(Kind::Remains),
            NativeCommand::Gather { target_id, .. } => gathering::source(state, target_id)
                .map(|source| material(state, &source))
                .transpose()?,
            _ => None,
        };
        if collected == Some(kind) {
            return Ok(true);
        }
    }
    Ok(false)
}

pub(super) struct CollectingSites {
    sites: Vec<Site>,
    _storage: ByteReservation,
}

impl CollectingSites {
    /// Read the already selected targets once. Carried possessions are searched
    /// only when fresh remains are in view, and only up to the first cutter.
    fn prepare(
        core: &CoreMutation<'_>,
        actor: &str,
        targets: &[Target],
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let state = &*core.state;
        let origin = state
            .physical
            .entities
            .get(actor)
            .and_then(|entity| entity.world_position())
            .ok_or(ExecutionError::InvalidPosition)?;
        let collectable =
            |target: &&Target| target.visible && (target.gather_units > 0 || target.harvestable);
        let count = targets.iter().filter(collectable).count();
        let storage = budget.reserve(
            count
                .checked_mul(size_of::<Site>())
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut sites = Vec::with_capacity(count);
        let mut can_cut = None;
        for (index, target) in targets.iter().enumerate() {
            if !collectable(&target) {
                continue;
            }
            let kind = if target.harvestable {
                if can_cut.is_none() {
                    can_cut = Some(base_harvest::has_cutting_point(state, actor, || Ok(()))?);
                }
                if can_cut == Some(false) {
                    continue;
                }
                Kind::Remains
            } else {
                let source =
                    gathering::source(state, &target.id).ok_or(ExecutionError::Invariant)?;
                material(state, &source)?
            };
            if underway(state, actor, kind)? {
                continue;
            }
            sites.push(Site {
                kind,
                distance: crate::spatial::distance(origin, target.observed),
                target: index,
            });
        }
        sites.sort_unstable_by(by_distance);
        Ok(Self {
            sites,
            _storage: storage,
        })
    }
}

impl NpcCandidateCursor {
    /// Start checking one source. Returns false once every kind is settled.
    pub(super) fn offer_collecting(
        &mut self,
        core: &mut CoreMutation<'_>,
        index: usize,
        preparation_id: &str,
    ) -> Result<bool, ExecutionError> {
        if self.collecting.is_none() {
            self.collecting = Some(CollectingSites::prepare(
                core,
                &self.actor,
                &self.targets,
                &self.budget,
            )?);
        }
        let sites = &self
            .collecting
            .as_ref()
            .ok_or(ExecutionError::Invariant)?
            .sites;
        let Some(site) = sites.get(index) else {
            self.collecting = None;
            return Ok(false);
        };
        // Kinds are contiguous and nothing else is offered in between, so an
        // accepted nearer source of this kind is always the latest offer.
        let settled = match self.offers.last().map(|offer| &offer.meaning) {
            Some(NpcOfferMeaning::Gather { body } | NpcOfferMeaning::Harvest { body }) => sites
                [..index]
                .iter()
                .any(|prior| prior.kind == site.kind && self.targets[prior.target].body == *body),
            _ => false,
        };
        if settled {
            return Ok(true);
        }
        let target = &self.targets[site.target];
        let body = target.body;
        let (verb, prefix, meaning) = match site.kind {
            Kind::Material(_) => ("gather", "gather:", NpcOfferMeaning::Gather { body }),
            Kind::Remains => ("harvest", "harvest:", NpcOfferMeaning::Harvest { body }),
        };
        let mut input = CommandInput::new(&self.actor, preparation_id, verb);
        input.target_id = Some(&target.id);
        let (command, guard) = self.command(&input)?;
        let id = self.id(&[prefix, &target.id])?;
        // Replacing is also what lets this choice clear a blocked plan. A
        // queued one would be refused behind it, leaving the body unfed.
        self.start(core, id, meaning, command, guard, WorkTransitionMode::Replace)?;
        Ok(true)
    }

    /// Drop sources outside attention that earned no offer. Later stages and
    /// the prompt then see the same subjects as before this stage.
    pub(super) fn finish_collecting(&mut self) {
        let offers = &self.offers;
        self.targets.retain(|target| {
            !target.collecting_only
                || offers.iter().any(|offer| match offer.meaning {
                    NpcOfferMeaning::Gather { body } | NpcOfferMeaning::Harvest { body } => {
                        body == target.body
                    }
                    _ => false,
                })
        });
    }

    /// State the yield and time that execution uses, capped by the supply this
    /// resident observed.
    pub(super) fn describe_collecting(
        &self,
        core: &CoreMutation<'_>,
        offer: &mut PreparedNpcOffer,
    ) -> Result<(), ExecutionError> {
        let body = match offer.meaning {
            NpcOfferMeaning::Gather { body } | NpcOfferMeaning::Harvest { body } => body,
            _ => return Ok(()),
        };
        let state = &*core.state;
        let actor = state
            .physical
            .entities
            .get(&self.actor)
            .ok_or(ExecutionError::MissingActor)?;
        let named = self
            .description_context
            .as_ref()
            .and_then(|context| context.named_body(body))
            .ok_or(ExecutionError::Invariant)?;
        // Covers the article, the authored sentence and its decimal numbers.
        let bound = casting::text_bound([&named.name])?
            .checked_add(4096)
            .ok_or(ExecutionError::Capacity)?;
        let mut protection = self.budget.reserve(bound)?;
        let place = name_phrase(named, NameArticle::Definite, false);
        let description: JsText = match offer.command.command() {
            Some(NativeCommand::Gather { target_id, .. }) => {
                let source =
                    gathering::source(state, target_id).ok_or(ExecutionError::Invariant)?;
                let label = source.definition.gather_label.as_ref();
                let label_bound = casting::text_bound(label)?;
                protection.resize(
                    bound
                        .checked_add(label_bound)
                        .ok_or(ExecutionError::Capacity)?,
                )?;
                let available = self
                    .targets
                    .iter()
                    .find(|target| target.body == body)
                    .map(|target| target.gather_units)
                    .ok_or(ExecutionError::Invariant)?;
                let binding = GatheringBinding {
                    mode: GatheringMode::AvailableTools,
                    source: source.definition.pin.clone(),
                    tool: None,
                };
                let units = gathering::quantity(state, &self.actor, &source, &binding, None)?
                    .ok_or(ExecutionError::Invariant)?
                    .min(available);
                let rate = crate::movement::work_rate::work_rate(state, actor, "gather")?;
                base_gathering::choice(
                    label,
                    &place,
                    units,
                    available,
                    source.stock.work_seconds / rate,
                )
            }
            Some(NativeCommand::Harvest { target_id, .. }) => {
                let remains = state
                    .physical
                    .entities
                    .get(target_id)
                    .and_then(|entity| entity.remains.as_ref())
                    .ok_or(ExecutionError::Invariant)?;
                let items = &state.installed.retained.items;
                let mut yields = Vec::with_capacity(remains.yields.len());
                for item in remains.yields.iter().filter(|item| item.quantity > 0) {
                    let definition = items
                        .get(&item.definition_id)
                        .ok_or(ExecutionError::Invariant)?;
                    yields.push((item.quantity, &definition.named.name));
                }
                // The list is joined once, then copied into the sentence.
                let names = casting::text_bound(yields.iter().map(|(_, name)| *name))?;
                protection.resize(
                    names
                        .checked_mul(2)
                        .and_then(|names| names.checked_add(bound))
                        .ok_or(ExecutionError::Capacity)?,
                )?;
                let rate = crate::movement::work_rate::work_rate(state, actor, "harvest")?;
                let seconds = state.installed.ordinary_actions.value().harvest_seconds;
                base_harvest::choice(yields, &place, seconds / rate)
            }
            _ => return Err(ExecutionError::Invariant),
        };
        protection.resize(description.storage_bytes())?;
        offer._storage.merge(protection)?;
        offer.description = Some(description);
        Ok(())
    }
}
