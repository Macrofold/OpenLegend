//! Offer working the nearest tree, rock, clay bank, ore or mine layer that gives a supply
//! this resident lacks. Scenery belongs to the map and is never received as bodies, so this
//! stage finds it itself and asks the ordinary sight question about each.
//!
//! - What is already at hand comes first. A supply that the resident carries or was just
//!   offered to gather needs no new scenery work. Neither does one that a falling tree is
//!   about to leave: a resident decides again before their own tree lands, and would
//!   otherwise start on the next one.
//! - Someone already collecting anything is offered no scenery work. Breaking a rock or
//!   cutting a tree takes far longer than a batch of berries. Offering each in place of the
//!   other could cancel both in turn, with a paid decision every time.
//! - Falling scenery (trees) is offered whenever the resident lacks one of its supplies and
//!   carries a tool for it. Non-falling scenery (rock, clay, ore, mine layers) additionally
//!   requires a concrete personal reason so idle residents do not receive every nearby rock
//!   or dig hillsides out of habit: a known method input, an active personal goal naming it,
//!   or recent non-revoked heard speech from someone else mentioning it.
//! - One offer covers everything its object gives, so a grove or vein adds at most one
//!   choice for each missing wanted supply and never one per trunk or boulder.
//! - Only steady work is offered. It keeps a falling tree off buildings and people.
//! - A tree that would fall on someone in sight is not offered. Work would stop before
//!   the last cut, and offering the same tree again would stop there again at once, with
//!   a paid decision every time. Non-falling scenery checks only sight to itself.
//!
//! The ordinary command preview still owns reach, tools and buildings, and execution checks
//! everything again.
//! docs/projects/destructible-environment-tech-design.md#npcs
//! docs/projects/resources-and-crafting-tech-design.md#npcs-who-dig
//! Contract: docs/limits/cognition.md#cg20--nearest-tree-to-cut
use super::collecting::NEARBY_PER_KIND;
use super::*;
use crate::experience::{AccountClass, PersonalSourceKind};
use crate::reception::{point_sight_ray, vision_parameters};
use crate::scenery::{self, Manner};
use crate::simulation::SimulationState;
use crate::text::{JsText, TextRef, substitute_fields};
use indexmap::{IndexMap, IndexSet};

/// How far back in game time recent heard speech counts as an active request
/// for a non-falling natural resource (6 game hours).
const SPEECH_REQUEST_WINDOW_SECONDS: f64 = 21_600.0;
/// Bounded tail of resident awareness records scanned at most once per decision
/// when workable non-falling scenery is in sight.
const SPEECH_REQUEST_SCAN_LIMIT: usize = 16;

pub(super) struct FellingSites {
    /// Nearest first, with how many people might be under each (0 for non-falling).
    /// The sight answer removes those they can't see and falling ones that would land
    /// on someone they can.
    trees: IndexMap<String, usize>,
    /// Supplies that no accepted offer gives yet.
    wanted: Vec<String>,
    _storage: ByteReservation,
}

impl NpcCandidateCursor {
    /// The first step finds workable scenery and asks which are seen. Each later one checks
    /// a candidate. Returns false once nothing is left to check.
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
        let actor = state
            .physical
            .entities
            .get(&self.actor)
            .ok_or(ExecutionError::MissingActor)?;
        let busy_collecting = actor
            .actor
            .as_ref()
            .and_then(|state| state.action.as_ref())
            .is_some_and(|action| {
                matches!(action.kind.as_str(), "work-scenery" | "gather" | "harvest")
            });
        if busy_collecting
            || work::underway(state, &self.actor).any(|command| {
                matches!(
                    command,
                    NativeCommand::WorkScenery { .. }
                        | NativeCommand::Gather { .. }
                        | NativeCommand::Harvest { .. }
                )
            })
        {
            return Ok(false);
        }
        let from = actor
            .world_position()
            .ok_or(ExecutionError::InvalidPosition)?;
        let range = vision_parameters(&state.installed, actor).radius;
        let mut storage = self.budget.reserve(size_of::<FellingSites>())?;
        // Many objects share few kinds and supplies, so each of those is judged once.
        let mut able = IndexMap::new();
        let mut coming = IndexSet::new();
        let mut near = Vec::new();
        for (distance, tree) in scenery::near(&state.installed, &state.physical, from, range) {
            let Some(work) = tree.kind.work.as_ref() else {
                continue;
            };
            if work.products.is_empty() {
                continue;
            }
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
                let found = (distance, tree, work.falls.as_ref(), ray);
                storage.resize(
                    storage
                        .bytes()
                        .checked_add(2 * size_of_val(&found))
                        .ok_or(ExecutionError::Capacity)?,
                )?;
                near.push(found);
            }
        }
        if near.is_empty() {
            return Ok(false);
        }
        near.sort_unstable_by(|(a, left, ..), (b, right, ..)| {
            a.total_cmp(b).then_with(|| left.original.id.cmp(&right.original.id))
        });
        let mut lacks_cache: IndexMap<&str, bool> = IndexMap::new();
        let mut reason_cache: IndexMap<(&str, &str), bool> = IndexMap::new();
        let mut speech_texts: Option<Vec<String>> = None;
        let mut wanted = IndexMap::new();
        for (_, tree, falls, _) in &near {
            for item in tree.gives() {
                let lacked = if let Some(&cached) = lacks_cache.get(item) {
                    cached
                } else {
                    let value = !coming.contains(item) && self.lacks(state, item)?;
                    lacks_cache.insert(item, value);
                    value
                };
                if !lacked {
                    continue;
                }
                let allowed = if falls.is_some() {
                    true
                } else if let Some(&cached) = reason_cache.get(&(tree.kind_id, item)) {
                    cached
                } else {
                    let value = self.has_reason_for(
                        state,
                        item,
                        &tree.kind.name,
                        &mut speech_texts,
                    )?;
                    reason_cache.insert((tree.kind_id, item), value);
                    value
                };
                if allowed {
                    wanted.entry(item).or_insert(0usize);
                }
            }
        }
        near.retain(|(_, tree, falls, _)| {
            let mut useful = false;
            for item in tree.gives() {
                let permitted = falls.is_some()
                    || reason_cache.get(&(tree.kind_id, item)).copied().unwrap_or(false);
                if permitted
                    && let Some(kept) = wanted.get_mut(item)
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
            if let Some(falls) = falls {
                // They walk up from here, so this is about where it would fall. It is exact
                // once they stand beside it.
                let people = tree.strip(falls, from)
                    .people(&state.installed, &state.physical, actor, from)?;
                trees.insert(tree.original.id.clone(), people.len());
                sight.push(ray);
                sight.extend(people);
            } else {
                trees.insert(tree.original.id.clone(), 0);
                sight.push(ray);
            }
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

    /// Whether this resident has a concrete personal reason to work non-falling scenery
    /// (`kind_name`) for `item`: a known method input, an active personal goal, or recent
    /// heard speech from someone else. Reads only installed definitions and actor state.
    fn has_reason_for(
        &self,
        state: &SimulationState,
        item: &str,
        kind_name: &str,
        speech_cache: &mut Option<Vec<String>>,
    ) -> Result<bool, ExecutionError> {
        // 1. Known method input: exact definition ID match, no text parsing.
        if state
            .learned_capabilities
            .known_recipes(&self.actor)
            .iter()
            .any(|recipe_id| {
                state
                    .installed
                    .retained
                    .manufacture
                    .get(recipe_id)
                    .is_some_and(|method| {
                        method.inputs.iter().any(|input| input.definition_id == item)
                    })
            })
        {
            return Ok(true);
        }

        let item_name = state
            .installed
            .retained
            .items
            .get(item)
            .and_then(|definition| definition.named.name.as_unicode())
            .unwrap_or("");
        let shared = longest_shared_phrase(item_name, kind_name);
        let mentions = |text: &str| {
            contains_word_phrase(text, item_name)
                || contains_word_phrase(text, kind_name)
                || shared
                    .as_deref()
                    .is_some_and(|phrase| contains_word_phrase(text, phrase))
        };

        // 2. Active personal goals naming the supply or source.
        if let Some(goals) = state.physical.entities.goal_reader(&self.actor) {
            for goal in goals.active() {
                if goal.objective.as_unicode().is_some_and(mentions)
                    || goal.details.as_ref().is_some_and(|details| {
                        details
                            .reason
                            .as_ref()
                            .and_then(|t| t.as_unicode())
                            .is_some_and(mentions)
                            || details
                                .conditions
                                .as_ref()
                                .and_then(|t| t.as_unicode())
                                .is_some_and(mentions)
                            || details
                                .progress
                                .as_ref()
                                .and_then(|t| t.as_unicode())
                                .is_some_and(mentions)
                    })
                {
                    return Ok(true);
                }
            }
        }

        // 3. Recent non-revoked heard speech from another speaker.
        let speeches = match speech_cache {
            Some(cached) => cached,
            None => {
                *speech_cache = Some(collect_recent_heard_speech(state, &self.actor));
                speech_cache.as_ref().expect("just initialized")
            }
        };
        Ok(speeches.iter().any(|spoken| mentions(spoken)))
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

/// Extract recent non-revoked heard speech spoken by someone other than `actor_id`.
/// Reads only the bounded resident awareness tail and only heard segments (never narrator
/// framing text), so background prose cannot falsely trigger natural-resource digging.
fn collect_recent_heard_speech(state: &SimulationState, actor_id: &str) -> Vec<String> {
    let Ok(Some(collection)) = state
        .experience
        .optional_collection(actor_id, PersonalSourceKind::Awareness)
    else {
        return Vec::new();
    };
    let privacy = state.experience.actor(actor_id).map(|history| &history.privacy);
    let now = state.physical.header.sim_time;
    let mut spoken = Vec::new();
    for record in collection.records().rev().take(SPEECH_REQUEST_SCAN_LIMIT) {
        let header = record.header();
        if header.class != AccountClass::Speech
            || header.evidence_source_id.as_deref() == Some(actor_id)
            || (now - header.at) > SPEECH_REQUEST_WINDOW_SECONDS
            || privacy.is_some_and(|p| p.revoked(&header.reference.id))
        {
            continue;
        }
        let Ok(body) = serde_json::from_str::<serde_json::Value>(record.payload()) else {
            continue;
        };
        let mut combined = String::new();
        if let Some(segments) = body
            .get("speech")
            .and_then(|speech| speech.get("segments"))
            .and_then(serde_json::Value::as_array)
        {
            for segment in segments {
                if segment.get("kind").and_then(serde_json::Value::as_str) == Some("heard")
                    && let Some(text) = segment.get("text").and_then(serde_json::Value::as_str)
                {
                    if !combined.is_empty() {
                        combined.push(' ');
                    }
                    combined.push_str(text);
                }
            }
        }
        if combined.is_empty()
            && let Some(content) = body.get("content").and_then(serde_json::Value::as_str)
        {
            combined.push_str(content);
        }
        if !combined.is_empty() {
            spoken.push(combined);
        }
    }
    spoken
}

fn ascii_words(text: &str) -> Vec<String> {
    text.split(|c: char| !c.is_ascii_alphanumeric())
        .filter(|part| !part.is_empty())
        .map(str::to_ascii_lowercase)
        .collect()
}

/// Longest contiguous word phrase shared by an item name and its scenery kind name
/// (e.g. "Copper ore" ∩ "copper rock" -> "copper"; "Mountain copper ore" ∩
/// "mountain copper rock" -> "mountain copper"; "Small stone" ∩ "copper rock" -> None).
fn longest_shared_phrase(left: &str, right: &str) -> Option<String> {
    let a = ascii_words(left);
    let b = ascii_words(right);
    let mut best: Option<(usize, usize, String)> = None;
    for i in 0..a.len() {
        for j in 0..b.len() {
            let mut len = 0;
            while i + len < a.len() && j + len < b.len() && a[i + len] == b[j + len] {
                len += 1;
            }
            if len == 0 {
                continue;
            }
            if len == 1 && a[i].len() < 3 {
                continue;
            }
            let phrase = a[i..i + len].join(" ");
            let chars = phrase.len();
            if best
                .as_ref()
                .is_none_or(|(best_words, best_chars, _)| (len, chars) > (*best_words, *best_chars))
            {
                best = Some((len, chars, phrase));
            }
        }
    }
    best.map(|(_, _, phrase)| phrase)
}

/// Whole-word ASCII phrase match, allowing an optional plural 's' on the final word.
fn contains_word_phrase(haystack: &str, phrase: &str) -> bool {
    let needle = ascii_words(phrase);
    if needle.is_empty() {
        return false;
    }
    let words = ascii_words(haystack);
    if words.len() < needle.len() {
        return false;
    }
    let last = needle.len() - 1;
    words.windows(needle.len()).any(|window| {
        window[..last] == needle[..last]
            && (window[last] == needle[last]
                || (needle[last].len() >= 3
                    && window[last].len() == needle[last].len() + 1
                    && window[last].starts_with(&needle[last])
                    && window[last].ends_with('s')))
    })
}
