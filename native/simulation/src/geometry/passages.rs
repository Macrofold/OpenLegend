//! Finite, private doorway geometry. Sweeping a foot here identifies a shared
//! opening; the normal movement query still proves support and solid clearance.
use crate::host::{
    ByteBudget, ResidentReservation,
    retained_size::{HeapBytes, heap_record},
};
use crate::install::InstallError;
use crate::state::{Bounds, Point, SurfacePoint};
use serde::{Deserialize, Serialize};
use std::mem::size_of;

#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "camelCase", deny_unknown_fields)]
pub enum PassageKey {
    Map { id: String },
    Assembly { root: String, id: String },
}
impl PassageKey {
    pub(crate) fn valid(&self) -> bool {
        match self {
            Self::Map { id } => crate::values::is_safe_record_id(id),
            Self::Assembly { root, id } => {
                crate::values::is_safe_record_id(root) && crate::values::is_safe_record_id(id)
            }
        }
    }
}
impl HeapBytes for PassageKey {
    fn heap_bytes(&self) -> Option<usize> {
        match self {
            Self::Map { id } => id.heap_bytes(),
            Self::Assembly { root, id } => root.capacity().checked_add(id.capacity()),
        }
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum MouthSide {
    First,
    Second,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct MapPassage {
    pub id: String,
    pub mouths: [SurfacePoint; 2],
    pub width: f64,
    pub height: f64,
}
heap_record!(MapPassage { id, mouths });

#[derive(Clone)]
pub(crate) struct Passage {
    pub key: PassageKey,
    first: Point,
    forward: [f64; 2],
    length: f64,
    slope: f64,
    half_width: f64,
    height: f64,
    bounds: Bounds,
}
heap_record!(Passage { key });
#[derive(Clone, Copy)]
pub(crate) struct PassageCrossing {
    pub side: MouthSide,
    pub enter: f64,
    pub leave: f64,
    pub starts_inside: bool,
    pub ends_inside: bool,
    pub lane: [f64; 2],
}
impl Passage {
    pub(crate) fn new(
        key: PassageKey,
        a: Point,
        b: Point,
        width: f64,
        height: f64,
    ) -> Option<Self> {
        let dx = b.x - a.x;
        let dz = b.z - a.z;
        let length = dx.hypot(dz);
        if ![a.x, a.y, a.z, b.x, b.y, b.z, width, height, length]
            .into_iter()
            .all(f64::is_finite)
            || width <= 0.
            || height <= 0.
            || length <= 0.
        {
            return None;
        }
        let forward = [dx / length, dz / length];
        let half_width = width / 2.;
        let x = half_width * forward[1].abs();
        let z = half_width * forward[0].abs();
        let bounds = Bounds {
            min: Point {
                x: a.x.min(b.x) - x,
                y: a.y.min(b.y),
                z: a.z.min(b.z) - z,
            },
            max: Point {
                x: a.x.max(b.x) + x,
                y: a.y.max(b.y) + height,
                z: a.z.max(b.z) + z,
            },
        };
        let slope = (b.y - a.y) / length;
        if ![
            slope,
            bounds.min.x,
            bounds.min.z,
            bounds.max.x,
            bounds.max.y,
            bounds.max.z,
        ]
        .into_iter()
        .all(f64::is_finite)
        {
            return None;
        }
        Some(Self {
            key,
            first: a,
            forward,
            length,
            slope,
            half_width,
            height,
            bounds,
        })
    }
    fn local(&self, p: Point) -> (f64, f64, f64) {
        let (x, z) = (p.x - self.first.x, p.z - self.first.z);
        let along = x * self.forward[0] + z * self.forward[1];
        let lateral = x * self.forward[1] - z * self.forward[0];
        (along, lateral, p.y - self.first.y - along * self.slope)
    }
    pub(crate) fn crossing(
        &self,
        from: Point,
        to: Point,
        radius: f64,
        height: f64,
    ) -> Option<PassageCrossing> {
        let (a, u, y) = self.local(from);
        let (b, v, z) = self.local(to);
        let mut enter: f64 = 0.;
        let mut leave: f64 = 1.;
        for (start, end, low, high) in [
            (a, b, -radius, self.length + radius),
            (u, v, -self.half_width - radius, self.half_width + radius),
            (y, z, -height, self.height),
        ] {
            if start == end {
                if start <= low || start >= high {
                    return None;
                }
            } else {
                let t = (low - start) / (end - start);
                let s = (high - start) / (end - start);
                enter = enter.max(t.min(s));
                leave = leave.min(t.max(s));
                if leave <= enter {
                    return None;
                }
            }
        }
        let side = if a <= -radius
            || (a < self.length + radius && (b > a || (a == b && a <= self.length / 2.)))
        {
            MouthSide::First
        } else {
            MouthSide::Second
        };
        let start = u + (v - u) * enter;
        let end = u + (v - u) * leave;
        // A leading edge touching the mouth from outside is still an entrant.
        // Transforming a clipped world-space foot back into the mouth frame
        // can put it a few f64 ulps inside. A refused entrant at that exact
        // foot must not gain occupant priority on the following interval.
        let coordinate = [
            from.x,
            from.z,
            to.x,
            to.z,
            self.first.x,
            self.first.z,
            self.length,
            radius,
        ]
        .into_iter()
        .map(f64::abs)
        .fold(1., f64::max);
        let touch = 8. * f64::EPSILON * coordinate;
        let inside = |s: f64, t: f64, h: f64| {
            s > -radius + touch
                && s < self.length + radius - touch
                && t.abs() < self.half_width + radius - touch
                && h > -height
                && h < self.height
        };
        Some(PassageCrossing {
            side,
            enter,
            leave,
            starts_inside: inside(a, u, y),
            ends_inside: inside(b, v, z),
            lane: [start.min(end) - radius, start.max(end) + radius],
        })
    }
    pub(crate) fn plugs_mouth(&self, side: MouthSide, p: Point, clearance: f64) -> bool {
        let (along, lateral, _) = self.local(p);
        let mouth = if side == MouthSide::First {
            0.
        } else {
            self.length
        };
        (along - mouth).abs() <= clearance && lateral.abs() <= self.half_width + clearance
    }
    pub(crate) fn observed_across(&self, side: MouthSide, foot: Point, other: Point) -> bool {
        let (a, _, _) = self.local(foot);
        let (b, _, _) = self.local(other);
        if side == MouthSide::First {
            b > a
        } else {
            b < a
        }
    }
    pub(crate) fn has_cleared(&self, p: Point, side: MouthSide, radius: f64) -> bool {
        let (along, _, _) = self.local(p);
        match side {
            MouthSide::First => along >= self.length + radius,
            MouthSide::Second => along <= -radius,
        }
    }
    pub(crate) fn holding_feet(
        &self,
        side: MouthSide,
        origin: Point,
        approach: Point,
        own: f64,
        other: f64,
        skin: f64,
    ) -> [Point; 2] {
        let (along, lateral, _) = self.local(origin);
        let (next, other_lateral, _) = self.local(approach);
        let (mouth, sign) = match side {
            MouthSide::First => (0., -1.),
            MouthSide::Second => (self.length, 1.),
        };
        let offset = if next != along {
            lateral + (mouth - along) * (other_lateral - lateral) / (next - along)
        } else {
            lateral
        };
        let offset = offset.clamp(-self.half_width, self.half_width);
        let normal = mouth + sign * (own + skin);
        let mut feet = [1., -1.].map(|which| {
            let side_offset = offset + which * sign * (own + other + skin);
            Point {
                x: self.first.x + normal * self.forward[0] + side_offset * self.forward[1],
                z: self.first.z + normal * self.forward[1] - side_offset * self.forward[0],
                y: origin.y,
            }
        });
        if crate::spatial::distance(origin, feet[1]) < crate::spatial::distance(origin, feet[0]) {
            feet.swap(0, 1);
        }
        feet
    }
}

struct Node {
    passage: Passage,
    subtree: Bounds,
}
pub(crate) struct PassageIndex {
    nodes: Vec<Node>,
    by_key: Vec<usize>,
    _storage: ResidentReservation,
}
fn union(a: &Bounds, b: &Bounds) -> Bounds {
    Bounds {
        min: Point {
            x: a.min.x.min(b.min.x),
            y: a.min.y.min(b.min.y),
            z: a.min.z.min(b.min.z),
        },
        max: Point {
            x: a.max.x.max(b.max.x),
            y: a.max.y.max(b.max.y),
            z: a.max.z.max(b.max.z),
        },
    }
}
fn overlaps(a: &Bounds, b: &Bounds) -> bool {
    a.min.x <= b.max.x
        && a.max.x >= b.min.x
        && a.min.y <= b.max.y
        && a.max.y >= b.min.y
        && a.min.z <= b.max.z
        && a.max.z >= b.min.z
}
impl PassageIndex {
    /// Built once per map or structure edit. A balanced tree shares the owned
    /// contiguous node allocation across every walk on that geometry revision.
    pub(crate) fn build(
        items: impl Iterator<Item = Passage>,
        count: usize,
        key_bytes: usize,
        budget: &ByteBudget,
    ) -> Result<Self, InstallError> {
        let bytes = count
            .checked_mul(size_of::<Node>() + size_of::<usize>())
            .and_then(|n| n.checked_add(key_bytes))
            .ok_or(InstallError::Capacity)?;
        let funding = budget.reserve(bytes).map_err(|_| InstallError::Capacity)?;
        let mut nodes = Vec::with_capacity(count);
        nodes.extend(items.map(|passage| Node {
            subtree: passage.bounds.clone(),
            passage,
        }));
        fn build(nodes: &mut [Node], axis: usize) -> Option<Bounds> {
            if nodes.is_empty() {
                return None;
            }
            let mid = nodes.len() / 2;
            let (left, root, right) = nodes.select_nth_unstable_by(mid, |a, b| {
                let center = |n: &Node| match axis {
                    0 => n.passage.first.x,
                    1 => n.passage.first.z,
                    _ => n.passage.first.y,
                };
                center(a)
                    .total_cmp(&center(b))
                    .then_with(|| a.passage.key.cmp(&b.passage.key))
            });
            for child in [left, right] {
                if let Some(bounds) = build(child, (axis + 1) % 3) {
                    root.subtree = union(&root.subtree, &bounds);
                }
            }
            Some(root.subtree.clone())
        }
        build(&mut nodes, 0);
        let mut by_key: Vec<_> = (0..count).collect();
        by_key.sort_unstable_by(|&a, &b| nodes[a].passage.key.cmp(&nodes[b].passage.key));
        if by_key
            .windows(2)
            .any(|ids| nodes[ids[0]].passage.key == nodes[ids[1]].passage.key)
        {
            return Err(InstallError::CurrentFormat);
        }
        Ok(Self {
            nodes,
            by_key,
            _storage: budget
                .adopt_record(funding)
                .map_err(|_| InstallError::Capacity)?,
        })
    }
    pub(crate) fn from_map(
        map: &super::GeometryMap,
        epsilon: f64,
        budget: &ByteBudget,
    ) -> Result<Self, InstallError> {
        let defs = map.spatial.passages.as_deref().unwrap_or_default();
        let key_bytes = defs
            .iter()
            .try_fold(0usize, |n, d| n.checked_add(d.id.len()))
            .ok_or(InstallError::Capacity)?;
        let _scratch = budget
            .reserve(
                defs.len()
                    .checked_mul(size_of::<Passage>())
                    .and_then(|n| n.checked_add(key_bytes))
                    .ok_or(InstallError::Capacity)?,
            )
            .map_err(|_| InstallError::Capacity)?;
        let mut items = Vec::with_capacity(defs.len());
        for d in defs {
            if !crate::values::is_safe_record_id(&d.id) {
                return Err(InstallError::CurrentFormat);
            }
            for foot in &d.mouths {
                let s = map
                    .spatial
                    .surfaces
                    .iter()
                    .find(|s| s.id == foot.surface_id)
                    .ok_or(InstallError::CurrentFormat)?;
                // Passage mouths use exact axis bounds and the same
                // diagonal tolerance as opening admission.
                if !(s.min_x..=s.max_x).contains(&foot.x)
                    || !(s.min_z..=s.max_z).contains(&foot.z)
                    || !s.inside_diagonal(foot.x, foot.z, epsilon)
                    || (foot.y - s.height_at(foot.x, foot.z)).abs() > 1e-8
                {
                    return Err(InstallError::CurrentFormat);
                }
            }
            items.push(
                Passage::new(
                    PassageKey::Map { id: d.id.clone() },
                    d.mouths[0].point(),
                    d.mouths[1].point(),
                    d.width,
                    d.height,
                )
                .ok_or(InstallError::CurrentFormat)?,
            );
        }
        Self::build(items.into_iter(), defs.len(), key_bytes, budget)
    }
    pub(crate) fn is_empty(&self) -> bool {
        self.nodes.is_empty()
    }
    pub(crate) fn get(&self, key: &PassageKey) -> Option<&Passage> {
        let at = self
            .by_key
            .binary_search_by(|&i| self.nodes[i].passage.key.cmp(key))
            .ok()?;
        Some(&self.nodes[self.by_key[at]].passage)
    }
    fn visit<'a>(&'a self, bounds: &Bounds, mut visit: impl FnMut(&'a Passage)) -> usize {
        fn walk<'a>(nodes: &'a [Node], b: &Bounds, v: &mut impl FnMut(&'a Passage)) -> usize {
            if nodes.is_empty() {
                return 0;
            }
            let (left, right) = nodes.split_at(nodes.len() / 2);
            let (root, right) = right.split_first().unwrap();
            if !overlaps(&root.subtree, b) {
                return 1;
            }
            if overlaps(&root.passage.bounds, b) {
                v(&root.passage);
            }
            1 + walk(left, b, v) + walk(right, b, v)
        }
        walk(&self.nodes, bounds, &mut visit)
    }
}
pub(crate) fn visit_crossings<'a>(
    state: &'a crate::simulation::SimulationState,
    from: Point,
    to: Point,
    radius: f64,
    height: f64,
    mut visit: impl FnMut(&'a Passage, PassageCrossing),
) -> usize {
    let swept = Bounds {
        min: Point {
            x: from.x.min(to.x) - radius,
            y: from.y.min(to.y),
            z: from.z.min(to.z) - radius,
        },
        max: Point {
            x: from.x.max(to.x) + radius,
            y: from.y.max(to.y) + height,
            z: from.z.max(to.z) + radius,
        },
    };
    let mut inspect = |p: &'a Passage| {
        if let Some(c) = p.crossing(from, to, radius, height) {
            visit(p, c)
        }
    };
    let nodes = state
        .installed
        .geometry
        .passage_index
        .visit(&swept, &mut inspect);
    nodes
        + state
            .physical
            .structures
            .as_ref()
            .map_or(0, |scene| scene.passages.visit(&swept, inspect))
}

pub(crate) fn lookup<'a>(
    state: &'a crate::simulation::SimulationState,
    key: &PassageKey,
) -> Option<&'a Passage> {
    match key {
        PassageKey::Map { .. } => state.installed.geometry.passage_index.get(key),
        PassageKey::Assembly { .. } => state.physical.structures.as_ref()?.passages.get(key),
    }
}
impl MouthSide {
    pub(crate) fn opposite(self) -> Self {
        match self {
            Self::First => Self::Second,
            Self::Second => Self::First,
        }
    }
}
