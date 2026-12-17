//! The opening is shared. A personal map can supersede it one level and
//! plot at a time, without authorizing an interaction with a remembered object.
use crate::{
    encoding::json_record_digest,
    execution::{CoreMutation, ExecutionError},
    geometry::{GeometryMap, SpatialBlocker},
    host::{
        ByteBudget, ByteReservation, ResidentReservation,
        retained_size::{HeapBytes, heap_record},
    },
    install::InstallError,
    records::{
        RecordEncodingError, RecordLedger, RecordSchema, RowEncoder, encode_sparse_map_changes,
    },
    state::{Point, RouteReview, SurfacePoint},
};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use std::{
    collections::{BTreeMap, BTreeSet},
    mem::size_of,
};

mod storage;
pub(crate) use storage::{Atlas, CapturedLayout, MapUndo};
mod observation;
pub(crate) use observation::{capture_due, deadline, edit, observe, visible};
pub(crate) mod reports;
pub use reports::{Clarification, LocationOptions, MapReport, PlotMention};

pub(crate) const FIELD: &str = "navigationPlots";
pub(crate) const TABLE: &str = "navigation_plots";

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct MapPolicy {
    pub plot_size: f64,
    pub quiet_seconds: f64,
    pub maximum_seconds: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub exposure_label: Option<String>,
    pub here_phrases: Vec<String>,
}
heap_record!(MapPolicy {
    here_phrases,
    exposure_label
});

#[derive(Debug, PartialEq, Eq, Clone, Hash, Serialize, Deserialize, PartialOrd, Ord)]
#[serde(deny_unknown_fields)]
pub struct PlotKey {
    pub level: String,
    pub x: u32,
    pub z: u32,
}

impl MapPolicy {
    pub(crate) fn valid(&self) -> bool {
        self.plot_size.is_finite()
            && self.plot_size > 0.
            && self.quiet_seconds > 0.
            && self.maximum_seconds.is_finite()
            && self.maximum_seconds >= self.quiet_seconds
            && self
                .exposure_label
                .as_ref()
                .is_none_or(|s| !s.trim().is_empty())
            && self.here_phrases.iter().all(|s| !s.trim().is_empty())
    }
    fn index(&self, coord: f64, size: u64) -> u32 {
        // Division can round a decimal plot boundary onto the wrong side.
        // Compare against the same edges used for clipping and map selection.
        let edge = size.saturating_sub(1) as f64;
        let point = coord.min(edge);
        let i = (point / self.plot_size) as u32;
        let [start, end] = self.span(i, size);
        if point < start || start >= edge {
            i.saturating_sub(1)
        } else if point >= end && end < edge {
            i.saturating_add(1)
        } else {
            i
        }
    }
    fn span(&self, index: u32, size: u64) -> [f64; 2] {
        let i = f64::from(index);
        [
            i * self.plot_size,
            ((i + 1.) * self.plot_size).min(size.saturating_sub(1) as f64),
        ]
    }
    pub(crate) fn key(&self, map: &GeometryMap, level: &str, x: f64, z: f64) -> PlotKey {
        PlotKey {
            level: level.into(),
            x: self.index(x, map.width),
            z: self.index(z, map.height),
        }
    }
    /// Public opening geography can be read, pointed at or described by
    /// the same key. A key never grants access to changed physical contents.
    pub(crate) fn covers(&self, map: &GeometryMap, key: &PlotKey) -> bool {
        let [x0, z0, x1, z1] = self.extent(map, key);
        x0 < x1
            && z0 < z1
            && map.spatial.surfaces.iter().any(|s| {
                s.level_id == key.level
                    && s.min_x < x1
                    && s.max_x > x0
                    && s.min_z < z1
                    && s.max_z > z0
            })
    }
    pub(crate) fn extent(&self, map: &GeometryMap, key: &PlotKey) -> [f64; 4] {
        let [x, right] = self.span(key.x, map.width);
        let [z, far] = self.span(key.z, map.height);
        [x, z, right, far]
    }
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Account {
    pub(crate) actor: String,
    pub(crate) life: u64,
    pub(crate) key: PlotKey,
    pub(crate) layout: String,
    pub(crate) origin: String,
    pub(crate) observed: Option<f64>,
    pub(crate) order: u64,
    pub(crate) direct: bool,
    learned: f64,
    source: String,
    independent: Vec<Proof>,
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Proof {
    origin: String,
    observed: Option<f64>,
    order: u64,
    direct: bool,
    learned: f64,
    source: String,
}
impl Account {
    fn proof(&self) -> Proof {
        Proof {
            origin: self.origin.clone(),
            observed: self.observed,
            order: self.order,
            direct: self.direct,
            learned: self.learned,
            source: self.source.clone(),
        }
    }
    fn use_proof(&mut self, p: Proof) {
        self.origin = p.origin;
        self.observed = p.observed;
        self.order = p.order;
        self.direct = p.direct;
        self.learned = p.learned;
        self.source = p.source;
    }
}

#[derive(Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "camelCase", deny_unknown_fields)]
pub(crate) enum Entry {
    Account(Account),
    Layout {
        key: PlotKey,
        opening: String,
        shapes: Vec<SpatialBlocker>,
    },
    Dirty {
        key: PlotKey,
        first: f64,
        last: f64,
    },
    Current {
        key: PlotKey,
        layout: String,
    },
}

#[derive(Serialize)]
#[serde(transparent)]
struct Stored {
    value: Entry,
    #[serde(skip)]
    _resident: ResidentReservation,
}

fn digest(v: &impl Serialize) -> Result<String, ExecutionError> {
    json_record_digest(v).map_err(|_| ExecutionError::Invariant)
}

fn identity(value: &Entry) -> Result<String, ExecutionError> {
    match value {
        Entry::Account(a) => digest(&("account", &a.actor, a.life, &a.key)),
        Entry::Dirty { key, .. } => digest(&("dirty", key)),
        Entry::Current { key, .. } => digest(&("current", key)),
        Entry::Layout { .. } => digest(value),
    }
}

#[derive(Serialize, Clone, Copy, PartialEq, Eq, Debug, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Learning {
    Shared,
    New,
    Replaced,
    Confirmed,
    Repeated,
    Older,
    Contradicted,
}

/// A report names the original observation, independently of who relayed
/// it or when. A return trip through another listener cannot refresh a map.
fn learn(
    core: &mut CoreMutation<'_>,
    candidate: Account,
    budget: &ByteBudget,
) -> Result<Learning, ExecutionError> {
    let atlas = &core.state.reception.geography;
    let prior = atlas.account(&candidate.actor, candidate.life, &candidate.key);
    let changed = prior.is_none_or(|a| a.layout != candidate.layout);
    let opened = prior.is_some_and(|a| !atlas.shapes(&a.layout).is_empty());
    let review = (changed && (opened || !atlas.shapes(&candidate.layout).is_empty()))
        .then(|| affected_trip(core.state, &candidate, opened))
        .flatten();
    let view = core
        .state
        .reception
        .perception_evidence
        .as_ref()
        .and_then(|s| s.get(&candidate.actor))
        .filter(|owner| owner.life == candidate.life)
        .and_then(|o| o.geometry.as_ref());
    let outcome = remember(
        &mut core.state.reception.geography,
        &mut core.journal.geography,
        candidate,
        view,
        budget,
    )?;
    if matches!(outcome, Learning::New | Learning::Replaced)
        && let Some((actor, id, kind)) = review
    {
        core.physical()
            .review_ground_route(&actor, &id, Some(kind))?;
    }
    Ok(outcome)
}

/// Only a changed, usable layout can disturb a trip. A new obstacle has
/// to touch the remaining corridor. For a removal, even a shortcut off the
/// path must be considered if it could beat the remaining travel time.
fn affected_trip(
    state: &crate::simulation::SimulationState,
    account: &Account,
    opened: bool,
) -> Option<(String, String, RouteReview)> {
    let entity = state.physical.entities.get(&account.actor)?;
    let actor = entity.actor.as_ref()?;
    let a = actor.action.as_ref()?;
    if actor.physical_life != Some(account.life)
        || a.review_route == Some(RouteReview::Replan)
        || !a.has_planned_trip()
    {
        return None;
    }
    let map = &state.installed.geometry;
    let [x, z, right, far] = map
        .spatial
        .map_navigation
        .as_ref()?
        .extent(map, &account.key);
    let radius = entity.travel_body_profile().radius;
    let foot = entity.supported_position()?;
    let meets = std::iter::once(&foot)
        .chain(&a.path)
        .zip(&a.path)
        .any(|(p, q)| {
            p.x.max(q.x) + radius >= x
                && p.x.min(q.x) - radius <= right
                && p.z.max(q.z) + radius >= z
                && p.z.min(q.z) - radius <= far
        });
    let mut kind = RouteReview::Replan;
    if !meets {
        if a.review_route.is_some() {
            return None;
        }
        // The unselected continuation may cross a different plot after the fork.
        if a.route_choice.is_none() && !opened {
            return None;
        }
        if a.can_keep_walk()
            && !(a.avoid_exposure && map.travel.at(&foot.surface_id, foot.point()).exposed)
        {
            kind = RouteReview::Shortcut;
            let goal = a.path.last()?;
            let lower = |p: &SurfacePoint| {
                (p.x - p.x.clamp(x - radius, right + radius))
                    .hypot(p.z - p.z.clamp(z - radius, far + radius))
            };
            if lower(&foot) + lower(goal)
                > map.travel.path(&foot, &a.path).seconds * map.travel.max_factor()
            {
                return None;
            }
        }
    }
    Some((account.actor.clone(), a.id.clone(), kind))
}

fn remember(
    atlas: &mut Atlas,
    journal: &mut MapUndo,
    mut candidate: Account,
    view: Option<&crate::reception::ReceivedGeometryState>,
    budget: &ByteBudget,
) -> Result<Learning, ExecutionError> {
    let mut outcome = Learning::New;
    let mut release = None;
    if let Some(old) = atlas.account(&candidate.actor, candidate.life, &candidate.key) {
        if candidate.origin == old.origin
            || old.independent.iter().any(|p| p.origin == candidate.origin)
        {
            return Ok(Learning::Repeated);
        }
        let same = old.layout == candidate.layout;
        let later = (candidate.observed, candidate.order, candidate.direct)
            > (old.observed, old.order, old.direct);
        if !same {
            if !candidate.direct
                && view.is_some_and(|v| observation::contradicts(v, atlas, &candidate, old))
            {
                return Ok(Learning::Contradicted);
            }
            if !later {
                return Ok(Learning::Older);
            }
            release = Some(old.layout.clone());
            outcome = Learning::Replaced;
        } else {
            // Repeated direct perception replaces the earlier direct support.
            // A separate report remains valid if another source is corrected.
            let mut witnesses = old.independent.clone();
            if later {
                if candidate.direct {
                    witnesses.retain(|p| !p.direct);
                }
                if !old.direct || !candidate.direct {
                    witnesses.push(old.proof());
                }
            } else {
                witnesses.push(candidate.proof());
                candidate.use_proof(old.proof());
            }
            candidate.independent = witnesses;
            outcome = Learning::Confirmed;
        }
    }
    journal.put(atlas, Entry::Account(candidate), budget)?;
    if let Some(old) = release {
        journal.release(atlas, old, budget)?;
    }
    Ok(outcome)
}

/// A small display invalidation hint. Opaque travel references are rechecked
/// against exact evidence, never against this hint.
pub(crate) fn revision(state: &crate::simulation::SimulationState, actor: &str) -> u64 {
    use std::hash::{DefaultHasher, Hash, Hasher};
    let mut hash = DefaultHasher::new();
    if let Some(life) = state
        .physical
        .entities
        .get(actor)
        .and_then(|b| b.physical_life())
    {
        life.hash(&mut hash);
        state
            .reception
            .geography
            .revision(actor, life)
            .hash(&mut hash);
        visible(state, actor).hash(&mut hash);
    }
    hash.finish()
}

pub(crate) fn withdraw(
    core: &mut CoreMutation<'_>,
    actor: &str,
    affected: &indexmap::IndexSet<String>,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    if affected.is_empty() {
        return Ok(());
    }
    let current_life = core
        .state
        .physical
        .entities
        .get(actor)
        .and_then(|e| e.physical_life());
    let atlas = &mut core.state.reception.geography;
    let revoked = |source: &str| crate::reception::geometry_source_revoked(source, 0, affected);
    let mut changes = Vec::new();
    let mut scratch = budget.reserve(0)?;
    let mut lost_obstruction = false;
    for (id, a, bytes) in atlas.accounts(actor) {
        let primary = revoked(&a.source)?;
        if !primary
            && !a.independent.iter().try_fold(false, |hit, p| {
                Ok::<_, ExecutionError>(hit || revoked(&p.source)?)
            })?
        {
            continue;
        }
        scratch.resize(
            scratch
                .bytes()
                .checked_add(bytes)
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut next = a.clone();
        for i in (0..next.independent.len()).rev() {
            if revoked(&next.independent[i].source)? {
                next.independent.swap_remove(i);
            }
        }
        if primary {
            let best = next
                .independent
                .iter()
                .enumerate()
                .max_by(|(_, a), (_, b)| {
                    (a.observed, a.order, a.direct)
                        .partial_cmp(&(b.observed, b.order, b.direct))
                        .unwrap_or(std::cmp::Ordering::Equal)
                })
                .map(|(i, _)| i);
            let Some(index) = best else {
                lost_obstruction |=
                    current_life == Some(a.life) && !atlas.shapes(&a.layout).is_empty();
                changes.push((id.to_owned(), a.layout.clone(), None));
                continue;
            };
            let proof = next.independent.swap_remove(index);
            next.use_proof(proof);
        }
        changes.push((id.to_owned(), a.layout.clone(), Some(Entry::Account(next))));
    }
    for (id, layout, new) in changes {
        core.journal.geography.write(atlas, id, new, budget)?;
        core.journal.geography.release(atlas, layout, budget)?;
    }
    // A planned detour or choice may still encode the forgotten obstruction.
    // Rebuild it once from surviving evidence, without keeping the old path.
    if lost_obstruction
        && let Some(action) = core
            .state
            .physical
            .entities
            .get(actor)
            .and_then(|e| e.actor.as_ref()?.action.as_ref())
            .filter(|a| a.has_planned_trip() && a.review_route != Some(RouteReview::Replan))
    {
        let id = action.id.clone();
        core.physical()
            .review_ground_route(actor, &id, Some(RouteReview::Replan))?;
    }
    Ok(())
}
