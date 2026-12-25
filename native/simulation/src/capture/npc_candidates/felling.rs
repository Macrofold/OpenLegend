//! Offer cutting down the nearest tree that gives a supply this resident lacks.
//! Trees belong to the map and are never received as bodies, so this stage finds them
//! itself and asks the ordinary sight question about each.
//!
//! - What is already at hand comes first. A supply that the resident carries or was just
//!   offered to gather needs no tree. Neither does one that a falling tree is about to
//!   leave: a resident decides again before their own tree lands, and would otherwise
//!   start on the next one.
//! - Someone already collecting anything is offered no tree. A tree takes far longer than
//!   a batch of berries. Offering each in place of the other could cancel both in turn,
//!   with a paid decision every time.
//! - One offer covers everything its tree gives, so a wood adds at most one choice for
//!   each missing supply and never one for each trunk.
//! - Only steady work is offered. It keeps a tree off buildings and people.
//! - A tree that would fall on someone in sight is not offered. Work would stop before
//!   the last cut, and offering the same tree again would stop there again at once, with
//!   a paid decision every time.
//!
//! The ordinary command preview still owns reach and buildings, and execution checks
//! everything again.
//! docs/projects/destructible-environment-tech-design.md#npcs
//! Contract: docs/limits/cognition.md#cg20--nearest-tree-to-cut
use super::collecting::{NEARBY_PER_KIND, active_commands};
use super::*;
use crate::reception::{point_sight_ray, vision_parameters};
use crate::scenery::{self, Manner};
use crate::simulation::SimulationState;
use crate::text::{JsText, TextRef, substitute_fields};
use indexmap::{IndexMap, IndexSet};

pub(super) struct FellingSites {
    /// Nearest first, with how many people might be under each. The sight answer removes
    /// those they can't see and those that would land on someone they can.
    trees: IndexMap<String, usize>,
    /// Supplies that no accepted offer gives yet.
    wanted: Vec<String>,
    _storage: ByteReservation,
}

impl NpcCandidateCursor {
    /// The first step finds trees and asks which are seen. Each later one checks a tree.
    /// Returns false once nothing is left to check.
    pub(super) fn offer_felling(
        &mut self,
        core: &mut CoreMutation<'_>,
        step: usize,
        preparation_id: &str,
    ) -> Result<bool, ExecutionError> {
        let Some(index) = step.checked_sub(1) else {
            return self.find_trees(core);
        };
        let sites = self.felling.as_ref().ok_or(ExecutionError::Invariant)?;
        let Some((target, _)) = sites.trees.get_index(index) else {
            return Ok(false);
        };
        let tree = scenery::object(&core.state.installed, &core.state.physical, target)
            .ok_or(ExecutionError::Invariant)?;
        if !tree.gives().any(|item| sites.wanted.iter().any(|wanted| wanted == item)) {
            return Ok(true);
        }
        let mut input = CommandInput::new(&self.actor, preparation_id, "work-scenery");
        input.target_id = Some(target);
        input.manner = Some(Manner::Steady);
        let (command, guard) = self.command(&input)?;
        let id = self.id(&["work-scenery:", target])?;
        self.start(
            core,
            id,
            NpcOfferMeaning::WorkScenery,
            command,
            guard,
            WorkTransitionMode::Replace,
        )?;
        Ok(true)
    }

    fn find_trees(&mut self, core: &mut CoreMutation<'_>) -> Result<bool, ExecutionError> {
        let state = &*core.state;
        if active_commands(state, &self.actor).any(|command| {
            matches!(
                command,
                NativeCommand::WorkScenery { .. }
                    | NativeCommand::Gather { .. }
                    | NativeCommand::Harvest { .. }
            )
        }) {
            return Ok(false);
        }
        let actor = state
            .physical
            .entities
            .get(&self.actor)
            .ok_or(ExecutionError::MissingActor)?;
        let from = actor
            .world_position()
            .ok_or(ExecutionError::InvalidPosition)?;
        let range = vision_parameters(&state.installed, actor).radius;
        let mut storage = self.budget.reserve(size_of::<FellingSites>())?;
        // Many trees share few kinds and supplies, so each of those is judged once.
        let mut able = IndexMap::new();
        let mut coming = IndexSet::new();
        let mut near = Vec::new();
        for (distance, tree) in scenery::near(&state.installed, &state.physical, from, range) {
            let Some(work) = tree.kind.work.as_ref() else {
                continue;
            };
            let Some(falls) = &work.falls else {
                continue;
            };
            if tree.falling() {
                coming.extend(tree.gives());
                continue;
            }
            if !able.contains_key(tree.kind_id) {
                let speed = scenery::speed(state, &self.actor, work, Manner::Steady)?;
                able.insert(tree.kind_id, speed.is_some());
            }
            if !able[tree.kind_id] {
                continue;
            }
            let at = tree.original.position;
            let middle = Point { y: at.y + tree.size().0 / 2.0, ..at };
            if let Some(ray) =
                point_sight_ray(&state.installed, actor, middle).map_err(sensor_error)?
            {
                let found = (distance, tree, falls, ray);
                storage.resize(
                    storage
                        .bytes()
                        .checked_add(2 * size_of_val(&found))
                        .ok_or(ExecutionError::Capacity)?,
                )?;
                near.push(found);
            }
        }
        near.sort_unstable_by(|(a, left, ..), (b, right, ..)| {
            a.total_cmp(b).then_with(|| left.original.id.cmp(&right.original.id))
        });
        let supplies: IndexSet<&str> = near.iter().flat_map(|(_, tree, ..)| tree.gives()).collect();
        let mut wanted = IndexMap::new();
        for item in supplies {
            if !coming.contains(item) && self.lacks(state, item)? {
                wanted.insert(item, 0);
            }
        }
        near.retain(|(_, tree, ..)| {
            let mut useful = false;
            for item in tree.gives() {
                if let Some(kept) = wanted.get_mut(item)
                    && *kept < NEARBY_PER_KIND
                {
                    *kept += 1;
                    useful = true;
                }
            }
            useful
        });
        if near.is_empty() {
            return Ok(false);
        }
        let wanted: Vec<_> = wanted.into_keys().map(str::to_owned).collect();
        let mut trees = IndexMap::with_capacity(near.len());
        let mut sight = Vec::with_capacity(near.len());
        for (_, tree, falls, ray) in near {
            // They walk up from here, so this is about where it would fall. It is exact
            // once they stand beside it.
            let people = tree.strip(falls, from)
                .people(&state.installed, &state.physical, actor, from)?;
            trees.insert(tree.original.id.clone(), people.len());
            sight.push(ray);
            sight.extend(people);
        }
        storage.resize(
            trees
                .heap_bytes()
                .zip(wanted.heap_bytes())
                .and_then(|(trees, wanted)| heap_sum([size_of::<FellingSites>(), trees, wanted]))
                .ok_or(ExecutionError::Capacity)?,
        )?;
        self._query_storage = Some(self.budget.reserve(
            size_of::<GeometryQueries>() + sight.capacity() * size_of::<SightRay>(),
        )?);
        self.queries = Some(GeometryQueries {
            sight,
            ..GeometryQueries::new(self.binding(core)?)
        });
        self.felling = Some(FellingSites {
            trees,
            wanted,
            _storage: storage,
        });
        Ok(true)
    }

    pub(super) fn finish_tree_sight(
        &mut self,
        answer: GeometryAnswers,
    ) -> Result<(), ExecutionError> {
        let queries = self.queries.take().ok_or(ExecutionError::Invariant)?;
        self._query_storage = None;
        queries
            .validate_answers(&answer)
            .map_err(|_| ExecutionError::Invariant)?;
        let mut seen = answer.sight.into_iter();
        self.felling
            .as_mut()
            .ok_or(ExecutionError::Invariant)?
            .trees
            .retain(|_, people| {
                let tree = seen.next() == Some(true);
                // Takes every answer about this tree before the next one starts.
                let someone = seen.by_ref().take(*people).filter(|seen| *seen).count() > 0;
                tree && !someone
            });
        Ok(())
    }

    /// They carry none, and no source of it was just offered.
    fn lacks(&self, state: &SimulationState, item: &str) -> Result<bool, ExecutionError> {
        let gathers = |command: &NativeCommand| match command {
            NativeCommand::Gather { target_id, .. } => crate::gathering::source(state, target_id)
                .is_some_and(|source| source.stock.definition_id == item),
            _ => false,
        };
        if self
            .offers
            .iter()
            .filter_map(|offer| offer.command.command())
            .any(gathers)
        {
            return Ok(false);
        }
        let carried = state.inventory.visit_owned_until(
            &state.physical.entities,
            &self.actor,
            &self.actor,
            &mut |entity, _| {
                Ok(entity
                    .item
                    .as_ref()
                    .is_some_and(|lot| lot.definition_pin.id == item))
            },
        )?;
        Ok(!carried)
    }

    /// State the yield and time that execution uses, and count its supplies as offered.
    pub(super) fn describe_felling(
        &mut self,
        core: &CoreMutation<'_>,
        offer: &mut PreparedNpcOffer,
    ) -> Result<(), ExecutionError> {
        let Some(NativeCommand::WorkScenery { target_id, .. }) = offer.command.command() else {
            return Ok(());
        };
        let state = &*core.state;
        let tree = scenery::object(&state.installed, &state.physical, target_id)
            .ok_or(ExecutionError::Invariant)?;
        let work = tree.open_work().ok_or(ExecutionError::Invariant)?;
        let rules = scenery::rules(&state.installed).ok_or(ExecutionError::Invariant)?;
        let actor = state
            .physical
            .entities
            .get(&self.actor)
            .ok_or(ExecutionError::MissingActor)?;
        let from = actor
            .world_position()
            .ok_or(ExecutionError::InvalidPosition)?;
        let speed = scenery::speed(state, &self.actor, work, Manner::Steady)?
            .ok_or(ExecutionError::Invariant)?;
        let rate = crate::movement::work_rate::work_rate(state, actor, "work-scenery")?;
        let distance = crate::spatial::distance(from, tree.original.position);
        // Covers both spellings of the authored words and the short numbers.
        let words = rules.choice.len() + work.title.len() + work.description.len();
        let mut protection = self.budget.reserve(
            words
                .checked_mul(12)
                .and_then(|bytes| bytes.checked_add(4096))
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let time = crate::worlds::base_gathering::work_time(tree.seconds_left(work, speed) / rate);
        let description: JsText = substitute_fields(
            &rules.choice,
            &[
                ("title", TextRef::Unicode(&work.title)),
                ("distance", TextRef::Unicode(&format!("{distance:.1}"))),
                ("description", TextRef::Unicode(&work.description)),
                ("time", TextRef::Unicode(&time)),
            ],
        );
        protection.resize(description.storage_bytes())?;
        offer._storage.merge(protection)?;
        offer.description = Some(description);
        self.felling
            .as_mut()
            .ok_or(ExecutionError::Invariant)?
            .wanted
            .retain(|item| !tree.gives().any(|given| given == item));
        Ok(())
    }
}
