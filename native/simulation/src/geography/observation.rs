use super::*;
use crate::{
    assembly::scene::StructureScene,
    reception::{GeometryFragment, ReceivedGeometryState, SensoryFacet},
    simulation::SimulationState,
    state::Bounds,
};

/// Nearest supporting level at this point and the height above it.
fn support_below(map: &GeometryMap, p: Point) -> Option<(&str, f64)> {
    map.spatial
        .surfaces
        .iter()
        .filter(|s| s.contains_xz(p.x, p.z, 0.))
        .filter_map(|s| {
            let delta = p.y - s.height_at(p.x, p.z);
            (delta >= -1e-6).then_some((s.level_id.as_str(), delta))
        })
        .min_by(|a, b| a.1.total_cmp(&b.1))
}

fn each_plot(map: &GeometryMap, bounds: &Bounds, mut visit: impl FnMut(PlotKey)) {
    let Some(policy) = &map.spatial.map_navigation else {
        return;
    };
    let a = &bounds.min;
    let b = &bounds.max;
    for s in &map.spatial.surfaces {
        let (left, near) = (s.min_x.max(a.x), s.min_z.max(a.z));
        let (right, far) = (s.max_x.min(b.x), s.max_z.min(b.z));
        if right < left || far < near {
            continue;
        }
        let (x, z) = if s.terrain_half.is_some() {
            let Some(sample) = s.overlap_corner([left, near, right, far]) else {
                continue;
            };
            sample
        } else {
            (left, near)
        };
        let y = s.height_at(x, z);
        if y >= b.y
            || support_below(
                map,
                Point {
                    x,
                    y: a.y.max(y),
                    z,
                },
            )
            .map(|(level, _)| level)
                != Some(s.level_id.as_str())
        {
            continue;
        }
        let start = policy.key(map, &s.level_id, left, near);
        let end = policy.key(map, &s.level_id, right, far);
        for x in start.x..=end.x {
            for z in start.z..=end.z {
                let key = PlotKey {
                    level: s.level_id.clone(),
                    x,
                    z,
                };
                if s.terrain_half.is_some() {
                    let [x0, z0, x1, z1] = policy.extent(map, &key);
                    let rect = [left.max(x0), near.max(z0), right.min(x1), far.min(z1)];
                    if s.overlap_corner(rect).is_none() {
                        continue;
                    }
                }
                visit(key)
            }
        }
    }
}

/// Only the changed assembly is compared. Removing the last piece also marks
/// its former plot, so a later sighting can replace a remembered obstruction.
pub(crate) fn edit(
    map: &GeometryMap,
    old: Option<&StructureScene>,
    new: &StructureScene,
    root: &str,
    now: f64,
    atlas: &mut Atlas,
    journal: &mut MapUndo,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    if map.spatial.map_navigation.is_none() {
        return Ok(());
    }
    let old = old.map_or(&[][..], |s| s.root(root));
    let next = new.root(root);
    let _scratch = budget.reserve((old.len() + next.len()) * 512)?;
    // Match the same movement contributors as capture. Toggling movement
    // off still marks the old footprint as removed.
    let mut outstanding: BTreeMap<_, _> = old
        .iter()
        .filter(|s| s.movement)
        .map(|s| (s.id.as_str(), s))
        .collect();
    let mut keys = BTreeSet::new();
    let mut mark = |s: &SpatialBlocker| {
        each_plot(map, &s.bounds, |k| {
            keys.insert(k);
        })
    };
    for shape in next.iter().filter(|s| s.movement) {
        if let Some(before) = outstanding.remove(shape.id.as_str()) {
            if before.bounds == shape.bounds
                && before.boxes == shape.boxes
                && before.panel == shape.panel
                && before.sight == shape.sight
            {
                continue;
            }
            mark(before);
        }
        mark(shape);
    }
    for shape in outstanding.values() {
        mark(shape);
    }
    for key in keys {
        let id = digest(&("dirty", &key))?;
        let first = match atlas.get(&id) {
            Some(Entry::Dirty { first, .. }) => *first,
            _ => now,
        };
        journal.write(
            atlas,
            id,
            Some(Entry::Dirty {
                key,
                first,
                last: now,
            }),
            budget,
        )?;
    }
    Ok(())
}

pub(crate) fn deadline(state: &SimulationState) -> f64 {
    state
        .reception
        .geography
        .next_capture()
        .map_or(f64::INFINITY, |(at, _)| at)
}
pub(crate) fn capture_due(
    core: &mut CoreMutation<'_>,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let now = core.state.physical.header.sim_time;
    while let Some((at, key)) = core.state.reception.geography.next_capture()
        && at <= now
    {
        let key = key.clone();
        capture(core, &key, budget)?;
    }
    Ok(())
}

/// Intersect the real pieces separately, keeping the gaps between them.
fn clip(shape: &SpatialBlocker, [x, z, right, far]: [f64; 4]) -> Option<SpatialBlocker> {
    let crop = |b: &Bounds| {
        let mut b = b.clone();
        b.min.x = b.min.x.max(x);
        b.min.z = b.min.z.max(z);
        b.max.x = b.max.x.min(right);
        b.max.z = b.max.z.min(far);
        (b.min.x < b.max.x && b.min.z < b.max.z).then_some(b)
    };
    let bounds = crop(&shape.bounds)?;
    let boxes = shape
        .boxes
        .as_ref()
        .map(|v| v.iter().filter_map(crop).collect::<Vec<_>>());
    if boxes.as_ref().is_some_and(Vec::is_empty) {
        return None;
    }
    let mut panel = shape.panel.clone();
    if let Some(p) = &mut panel {
        // A shelter sheet is a plane with two horizontal frame axes.
        // Clip on that plane instead of turning its slope into a solid box.
        let [a, b, _, d] = p.corners;
        let slope = b.y - a.y;
        for vertex in &mut p.corners {
            vertex.x = vertex.x.clamp(x, right);
            vertex.z = vertex.z.clamp(z, far);
            let t = if (b.x - a.x).abs() > (b.z - a.z).abs() {
                (vertex.x - a.x) / (b.x - a.x)
            } else {
                (vertex.z - a.z) / (b.z - a.z)
            };
            vertex.y = a.y + slope * t;
        }
        if a == d || p.prism().is_none() {
            return None;
        }
    }
    Some(SpatialBlocker {
        id: String::new(),
        bounds,
        panel,
        boxes,
        non_walkable: Some(true),
        movement: true,
        sight: shape.sight,
        acoustic_transmission: 1.,
        material: String::new(),
    })
}

fn capture(
    core: &mut CoreMutation<'_>,
    key: &PlotKey,
    budget: &ByteBudget,
) -> Result<String, ExecutionError> {
    let atlas = &mut core.state.reception.geography;
    let journal = &mut core.journal.geography;
    let current = digest(&("current", key))?;
    let dirty = digest(&("dirty", key))?;
    let old = match atlas.get(&current) {
        Some(Entry::Current { layout, .. }) => Some(layout.clone()),
        _ => None,
    };
    let changed = atlas.get(&dirty).is_some();
    if !changed && let Some(id) = old.as_ref() {
        return Ok(id.clone());
    }
    let map = &core.state.installed.geometry;
    let policy = map
        .spatial
        .map_navigation
        .as_ref()
        .ok_or(ExecutionError::Invariant)?;
    let rect = policy.extent(map, key);
    let mut scratch = budget.reserve(512)?;
    let mut pieces = BTreeMap::new();
    if let Some(scene) = &core.state.physical.structures {
        for shape in scene.intersecting(rect).filter(|s| s.movement) {
            let Some(piece) = clip(shape, rect) else {
                continue;
            };
            let mut affected = false;
            each_plot(map, &piece.bounds, |k| affected |= &k == key);
            if !affected {
                continue;
            }
            scratch.resize(
                scratch.bytes() + piece.heap_bytes().ok_or(ExecutionError::Capacity)? + 2048,
            )?;
            let id = digest(&(&piece, key))?;
            pieces.insert(id.clone(), SpatialBlocker { id, ..piece });
        }
    }
    let value = Entry::Layout {
        key: key.clone(),
        opening: atlas.opening.clone(),
        shapes: pieces.into_values().collect(),
    };
    let id = identity(&value)?;
    if atlas.get(&id).is_none() {
        journal.write(atlas, id.clone(), Some(value), budget)?;
    }
    if old.as_ref() != Some(&id) {
        journal.write(
            atlas,
            current,
            Some(Entry::Current {
                key: key.clone(),
                layout: id.clone(),
            }),
            budget,
        )?;
        if let Some(prior) = old {
            journal.release(atlas, prior, budget)?;
        }
    }
    if changed {
        journal.write(atlas, dirty, None, budget)?;
    }
    Ok(id)
}

fn patch(f: &GeometryFragment) -> Option<&crate::reception::ObservedSurfacePatch> {
    if !f.movement {
        return None;
    }
    match &f.observation.facets.first()?.value {
        SensoryFacet::SurfacePatch { patch } => Some(patch),
        _ => None,
    }
}

fn qualifies(p: &crate::reception::ObservedSurfacePatch) -> bool {
    // Seeing an underside or the top of a high cover does not reveal its floor.
    p.normal.y >= -1e-8
}

fn center(p: &crate::reception::ObservedSurfacePatch) -> Point {
    Point {
        x: p.vertices.iter().map(|q| q.x).sum::<f64>() / 4.,
        y: p.vertices.iter().map(|q| q.y).sum::<f64>() / 4.,
        z: p.vertices.iter().map(|q| q.z).sum::<f64>() / 4.,
    }
}

// After the X/Z bounds check, test the remaining separating axes of the
// convex footprint. A triangle or a clipped trapezoid leaves part of its
// box unseen. Axis-aligned and collapsed edges add no further constraint.
fn overlaps_footprint(vertices: &[Point; 4], [left, near, right, far]: [f64; 4]) -> bool {
    vertices.iter().enumerate().all(|(i, u)| {
        let v = vertices[(i + 1) % 4];
        if u.x == v.x || u.z == v.z {
            return true;
        }
        let project = |x: f64, z: f64| (v.z - u.z) * x - (v.x - u.x) * z;
        let range = |values: [f64; 4]| {
            (
                values.into_iter().fold(f64::INFINITY, f64::min),
                values.into_iter().fold(f64::NEG_INFINITY, f64::max),
            )
        };
        let (lo, hi) = range(vertices.map(|q| project(q.x, q.z)));
        let (min, max) = range([
            project(left, near),
            project(left, far),
            project(right, near),
            project(right, far),
        ]);
        lo <= max && hi >= min
    })
}

fn plots(map: &GeometryMap, f: &GeometryFragment, mut visit: impl FnMut(PlotKey)) {
    let Some(p) = patch(f).filter(|p| qualifies(p)) else {
        return;
    };
    let Some(policy) = &map.spatial.map_navigation else {
        return;
    };
    let mut low = p.vertices[0];
    let mut high = low;
    for q in &p.vertices {
        low.x = low.x.min(q.x);
        low.y = low.y.min(q.y);
        low.z = low.z.min(q.z);
        high.x = high.x.max(q.x);
        high.z = high.z.max(q.z);
    }
    // A wall belongs to its foot. For sloping ground, the lowest vertex
    // sampled at the horizontal center would select a floor below the ramp.
    let mut mid = center(p);
    if p.normal.y <= 0. {
        mid.y = low.y;
    }
    let Some((level, height)) = support_below(map, mid) else {
        return;
    };
    if p.normal.y > 0. && height.abs() > p.error_radius {
        return;
    }
    let a = policy.key(map, level, low.x, low.z);
    let b = policy.key(map, level, high.x, high.z);
    for x in a.x..=b.x {
        for z in a.z..=b.z {
            let key = PlotKey {
                level: level.into(),
                x,
                z,
            };
            let [left, near, right, far] = policy.extent(map, &key);
            if low.x >= right
                || low.z >= far
                || (high.x <= left && low.x < left)
                || (high.z <= near && low.z < near)
            {
                continue;
            }
            if overlaps_footprint(&p.vertices, [left, near, right, far]) {
                visit(key);
            }
        }
    }
}

// A changed clipping rectangle or different page subdivision can split
// previously perceived ground. Require new world-space coverage before
// accepting information from an otherwise unchanged face.
fn covered(f: &GeometryFragment, previous: &[&GeometryFragment]) -> bool {
    let Some(next) = patch(f) else { return false };
    if previous
        .iter()
        .any(|old| old.observation.id == f.observation.id)
    {
        return true;
    }
    let samples = next
        .vertices
        .into_iter()
        .chain(std::iter::once(center(next)));
    samples.into_iter().all(|v| {
        previous.iter().filter_map(|old| patch(old)).any(|old| {
            let error = old.error_radius.max(next.error_radius);
            let in_span = |value: f64, axis: fn(Point) -> f64| {
                let values = old.vertices.map(axis);
                value >= values.into_iter().fold(f64::INFINITY, f64::min) - error
                    && value <= values.into_iter().fold(f64::NEG_INFINITY, f64::max) + error
            };
            in_span(v.x, |p| p.x)
                && in_span(v.y, |p| p.y)
                && in_span(v.z, |p| p.z)
                && overlaps_footprint(
                    &old.vertices,
                    [v.x - error, v.z - error, v.x + error, v.z + error],
                )
        })
    })
}

pub(crate) fn observe(
    core: &mut CoreMutation<'_>,
    actor: &str,
    previous: Option<&ReceivedGeometryState>,
    geometry: &ReceivedGeometryState,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let map = &core.state.installed.geometry;
    if map.spatial.map_navigation.is_none() {
        return Ok(());
    }
    let mut keys = BTreeMap::new();
    let _workspace = budget.reserve(previous.map_or(0, |g| g.fragments.len()) * 256)?;
    let mut prior = BTreeMap::<&str, Vec<&GeometryFragment>>::new();
    for old in previous.into_iter().flat_map(|g| &g.fragments) {
        prior.entry(&old.feature_id).or_default().push(old);
    }
    let mut scratch = budget.reserve(0)?;
    for f in &geometry.fragments {
        if prior
            .get(f.feature_id.as_str())
            .is_some_and(|before| covered(f, before))
        {
            continue;
        }
        plots(map, f, |key| {
            keys.entry(key).or_insert(&f.observation);
        });
        scratch.resize(keys.len() * 512)?;
    }
    let now = core.state.physical.header.sim_time;
    for (key, o) in keys {
        let life = o.observer.physical_life;
        let layout = capture(core, &key, budget)?;
        let origin = digest(&(actor, life, &o.id, o.received_order, &key))?;
        learn(
            core,
            Account {
                independent: Vec::new(),
                actor: actor.into(),
                life,
                key,
                layout,
                origin,
                observed: Some(now),
                order: o.received_order,
                direct: true,
                learned: now,
                source: o.id.clone(),
            },
            budget,
        )?;
    }
    Ok(())
}

/// Whoever fits or removes a part knows where it now stands without having to
/// see it. Otherwise a builder working in the dark plans the next walk through
/// the wall they have just raised. Only ground within reach of the work counts.
pub(crate) fn learn_from_work(
    core: &mut CoreMutation<'_>,
    actor: &str,
    action: &str,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let map = &core.state.installed.geometry;
    let Some(policy) = &map.spatial.map_navigation else {
        return Ok(());
    };
    let body = core.state.physical.entities.get(actor).ok_or(ExecutionError::MissingActor)?;
    let Some(life) = body.physical_life() else {
        return Ok(());
    };
    let at = body.supported_position().ok_or(ExecutionError::InvalidPosition)?;
    let reach = core.state.installed.movement.interaction_radius();
    let now = core.state.physical.header.sim_time;
    let keys = core.state.reception.geography.changed_at(now)
        .filter(|key| {
            let [x, z, right, far] = policy.extent(map, key);
            (at.x - at.x.clamp(x, right)).hypot(at.z - at.z.clamp(z, far)) <= reach
        })
        .cloned()
        .collect::<Vec<_>>();
    let _scratch = budget.reserve(keys.len() * 512)?;
    for key in keys {
        let layout = capture(core, &key, budget)?;
        let order = core.journal.acquisitions.received_order(actor, &mut core.state.physical.identity)?;
        learn(
            core,
            Account {
                independent: Vec::new(),
                actor: actor.into(),
                life,
                origin: digest(&("work", actor, life, action, &key))?,
                key,
                layout,
                observed: Some(now),
                order,
                direct: true,
                learned: now,
                source: action.into(),
            },
            budget,
        )?;
    }
    Ok(())
}

pub(crate) fn visible(state: &SimulationState, actor: &str) -> BTreeSet<PlotKey> {
    let mut keys = BTreeSet::new();
    let life = state
        .physical
        .entities
        .get(actor)
        .and_then(|e| e.physical_life());
    if let Some(view) = state
        .reception
        .perception_evidence
        .as_ref()
        .and_then(|s| s.get(actor))
        .filter(|owner| Some(owner.life) == life)
        .and_then(|o| o.geometry.as_ref())
    {
        for f in &view.fragments {
            plots(&state.installed.geometry, f, |k| {
                keys.insert(k);
            });
        }
    }
    keys
}

pub(super) fn contradicts(
    view: &ReceivedGeometryState,
    atlas: &Atlas,
    new: &Account,
    old: &Account,
) -> bool {
    let known = atlas.shapes(&old.layout);
    let proposed = atlas.shapes(&new.layout);
    view.fragments.iter().filter_map(patch).any(|p| {
        let covers = |shapes: &[SpatialBlocker]| {
            shapes.iter().any(|s| {
                let b = &s.bounds;
                p.vertices.iter().any(|v| {
                    v.x >= b.min.x
                        && v.x <= b.max.x
                        && v.z >= b.min.z
                        && v.z <= b.max.z
                        && v.y >= b.min.y
                        && v.y <= b.max.y
                })
            })
        };
        covers(known) != covers(proposed)
    })
}
