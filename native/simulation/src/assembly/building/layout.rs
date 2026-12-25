//! Turn a drawn plan into places for real parts. Nothing else may compute a
//! building's geometry. This reads no world, so the plan preview, the timed
//! work, the finished shapes and a loaded save always agree.
//!
//! Positions are divided the same way from either end of a wall, and a slot's
//! name comes from its place. Redrawing a wall therefore keeps every fitted
//! part whose place did not move.
use super::*;
use std::collections::BTreeSet;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum BuildingRole {
    Post,
    Beam,
    Wall,
    DoorWall,
    WindowWall,
    Gable,
    RoofFrame,
    RoofSection,
}
impl BuildingRole {
    pub(crate) const ALL: [Self; 8] = [
        Self::Post, Self::Beam, Self::Wall, Self::DoorWall, Self::WindowWall, Self::Gable,
        Self::RoofFrame, Self::RoofSection,
    ];
}
impl HeapBytes for BuildingRole {
    fn heap_bytes(&self) -> Option<usize> { Some(0) }
}

/// One action of building work, in the order a building goes up.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub(crate) enum StepKind {
    Bay,
    Frame,
    Roof,
}
impl StepKind {
    pub(crate) const ALL: [Self; 3] = [Self::Bay, Self::Frame, Self::Roof];
    fn name(self) -> &'static str {
        match self { Self::Bay => "bay", Self::Frame => "frame", Self::Roof => "roof" }
    }
    /// A step's name starts with its kind.
    pub(crate) fn of(step: &str) -> Option<Self> {
        let kind = step.split(':').next()?;
        Self::ALL.into_iter().find(|value| value.name() == kind)
    }
}
impl HeapBytes for StepKind {
    fn heap_bytes(&self) -> Option<usize> { Some(0) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Along {
    X,
    Z,
}

/// The one description of a part's shape. Collision, rain cover and the drawn
/// mesh all come from it. `at` is the middle of the footprint at the part's base.
///
/// Upright parts fill `length` × `height` × `depth`. `rise` is the extra height
/// above that at the start, middle and end. It runs along `length` for a gable
/// and a roof frame. A roof section slopes across `depth` instead, `at` is
/// its underside, and `height` is its thickness.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PartFrame {
    pub at: Point,
    pub along: Along,
    pub length: f64,
    pub height: f64,
    pub depth: f64,
    #[serde(default, skip_serializing_if = "flat")]
    pub rise: [f64; 3],
    /// Width, bottom and top of a doorway or window in the middle of the part.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub opening: Option<[f64; 3]>,
}
heap_record!(PartFrame {});
fn flat(rise: &[f64; 3]) -> bool {
    *rise == [0.; 3]
}
impl PartFrame {
    pub(crate) fn moved(&self, by: Point) -> Self {
        Self {
            at: Point { x: self.at.x + by.x, y: self.at.y + by.y, z: self.at.z + by.z },
            ..self.clone()
        }
    }
    pub(crate) fn valid(&self) -> bool {
        [self.at.x, self.at.y, self.at.z].into_iter().chain(self.rise)
            .chain(self.opening.into_iter().flatten()).all(f64::is_finite)
            && [self.length, self.height, self.depth].into_iter().all(|n| n.is_finite() && n > 0.)
    }
}

#[derive(Debug)]
pub(crate) struct Slot {
    pub role: BuildingRole,
    pub frame: PartFrame,
    /// Each inner list needs at least one standing part.
    pub needs: Vec<Vec<usize>>,
}

/// Where a builder can work on a step: beside one point of a wall line.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Contact {
    pub at: [f64; 2],
    pub along: Along,
    pub half_depth: f64,
}

#[derive(Debug)]
pub(crate) struct Step {
    pub id: String,
    pub kind: StepKind,
    pub slots: Vec<usize>,
    pub contacts: Vec<Contact>,
}

#[derive(Debug, Default)]
pub(crate) struct Layout {
    pub slots: IndexMap<String, Slot>,
    pub steps: Vec<Step>,
}

/// Why a plan cannot be built, and which wall or roof is at fault.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub(crate) struct PlanProblem {
    pub code: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub wall: Option<usize>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub roof: Option<usize>,
}
impl PlanProblem {
    pub(crate) const CODES: [&'static str; 12] = [
        "nothing-drawn", "too-large", "wall-height", "wall-slanted", "wall-too-short",
        "wall-too-long", "walls-cross", "opening-does-not-fit", "room-too-wide",
        "roof-needs-walls", "roofs-overlap", "no-way-out",
    ];
    fn plan(code: &'static str) -> Self { Self { code, wall: None, roof: None } }
    fn wall(code: &'static str, wall: usize) -> Self { Self { code, wall: Some(wall), roof: None } }
    fn roof(code: &'static str, roof: usize) -> Self { Self { code, wall: None, roof: Some(roof) } }
}

/// Coordinates stay small enough that every sum below is exact.
const FARTHEST: i32 = 100_000;

struct Bay {
    wall: usize,
    along: Along,
    /// Both ends in centimeters. `from` is the smaller one.
    from: [f64; 2],
    to: [f64; 2],
    beam: usize,
    door: bool,
}
impl Bay {
    fn covers(&self, [x, z]: [f64; 2]) -> bool {
        const NEAR: f64 = 0.5;
        x >= self.from[0] - NEAR && x <= self.to[0] + NEAR && z >= self.from[1] - NEAR && z <= self.to[1] + NEAR
    }
}

/// Split a stretch into equal bays near the chosen size. Half rounds up, and a
/// bay wider than the limit adds one more. docs/worlds/base/construction.md#sizes
fn bays(length: f64, size: &rules::BaySize) -> Option<usize> {
    let count = ((length / size.target + 0.5).floor() as usize).max(1);
    let count = count + usize::from(length / count as f64 > size.maximum + 1e-9);
    (length / count as f64 >= size.minimum - 1e-9).then_some(count)
}

fn division(from: f64, to: f64, index: usize, count: usize) -> f64 {
    if index == count { to } else { from + (to - from) * index as f64 / count as f64 }
}

fn name(kind: &str, from: [f64; 2], to: [f64; 2]) -> String {
    format!("{kind}:{:.0}:{:.0}:{:.0}:{:.0}", from[0], from[1], to[0], to[1])
}

fn point(x: f64, y: f64, z: f64) -> Point {
    Point { x: x / 100., y, z: z / 100. }
}

/// Distances along each wall where another wall ends on it. Two walls may
/// meet at an end. They may not cross or lie on top of each other.
fn joints(plan: &DrawnPlan) -> Result<Vec<BTreeSet<i32>>, PlanProblem> {
    let axis = |wall: &Wall| usize::from(wall.a[0] == wall.b[0]);
    let span = |wall: &Wall, axis: usize| (wall.a[axis].min(wall.b[axis]), wall.a[axis].max(wall.b[axis]));
    let mut found = plan.walls.iter().map(|_| BTreeSet::new()).collect::<Vec<_>>();
    for (index, wall) in plan.walls.iter().enumerate() {
        let along = axis(wall);
        let across = 1 - along;
        let (low, high) = span(wall, along);
        for (other_index, other) in plan.walls.iter().enumerate().filter(|(other, _)| *other != index) {
            let (near, far) = span(other, along);
            if axis(other) == along {
                if other.a[across] == wall.a[across] && near < high && far > low {
                    return Err(PlanProblem::wall("walls-cross", index.max(other_index)));
                }
                continue;
            }
            let at = other.a[along];
            let (left, right) = span(other, across);
            let line = wall.a[across];
            if at <= low || at >= high || line < left || line > right {
                continue;
            }
            if line != left && line != right {
                return Err(PlanProblem::wall("walls-cross", index.max(other_index)));
            }
            found[index].insert(at);
        }
    }
    Ok(found)
}

pub(crate) fn layout(plan: &DrawnPlan, rules: &BuildingRules) -> Result<Layout, PlanProblem> {
    let sizes = &rules.sizes;
    let height = f64::from(plan.height) / 100.;
    if plan.walls.is_empty() {
        return Err(PlanProblem::plan("nothing-drawn"));
    }
    if plan.walls.len() > rules.limits.walls || plan.roofs.len() > rules.limits.roofs {
        return Err(PlanProblem::plan("too-large"));
    }
    if height < sizes.height.minimum || height > sizes.height.maximum {
        return Err(PlanProblem::plan("wall-height"));
    }
    for (index, wall) in plan.walls.iter().enumerate() {
        if wall.a.iter().chain(&wall.b).any(|n| n.abs() > FARTHEST) {
            return Err(PlanProblem::wall("too-large", index));
        }
        if (wall.a[0] == wall.b[0]) == (wall.a[1] == wall.b[1]) {
            return Err(PlanProblem::wall("wall-slanted", index));
        }
        let length = (wall.a[0] - wall.b[0]).abs().max((wall.a[1] - wall.b[1]).abs());
        if f64::from(length) / 100. > sizes.longest_wall {
            return Err(PlanProblem::wall("wall-too-long", index));
        }
    }
    let joints = joints(plan)?;
    let mut out = Layout::default();
    let mut frame = Frame { sizes, height, out: &mut out, bays: Vec::new() };
    for (index, wall) in plan.walls.iter().enumerate() {
        frame.wall(index, wall, &joints[index])?;
    }
    for (index, roof) in plan.roofs.iter().enumerate() {
        // Joined roofs need valleys, which no part makes yet.
        let edge = 2. * sizes.roof.overhang * 100.;
        if plan.roofs[..index].iter().any(|other| (0..2).all(|axis| {
            f64::from(roof.min[axis]) < f64::from(other.max[axis]) + edge
                && f64::from(other.min[axis]) < f64::from(roof.max[axis]) + edge
        })) {
            return Err(PlanProblem::roof("roofs-overlap", index));
        }
        frame.roof(index, roof)?;
    }
    if out.slots.len() > rules.limits.parts {
        return Err(PlanProblem::plan("too-large"));
    }
    Ok(out)
}

struct Frame<'a> {
    sizes: &'a rules::Sizes,
    height: f64,
    out: &'a mut Layout,
    bays: Vec<Bay>,
}

impl Frame<'_> {
    fn slot(&mut self, id: String, role: BuildingRole, frame: PartFrame, needs: Vec<Vec<usize>>) -> usize {
        let entry = self.out.slots.entry(id);
        let index = entry.index();
        entry.or_insert(Slot { role, frame, needs });
        index
    }

    /// Walls that meet share the post where they meet.
    fn post(&mut self, [x, z]: [f64; 2]) -> usize {
        let side = self.sizes.post;
        self.slot(format!("post:{x:.0}:{z:.0}"), BuildingRole::Post, PartFrame {
            at: point(x, 0., z), along: Along::X, length: side, height: self.height - self.sizes.beam,
            depth: side, rise: [0.; 3], opening: None,
        }, Vec::new())
    }

    fn wall(&mut self, index: usize, wall: &Wall, joints: &BTreeSet<i32>) -> Result<(), PlanProblem> {
        let axis = usize::from(wall.a[0] == wall.b[0]);
        let along = [Along::X, Along::Z][axis];
        let forward = wall.a[axis] < wall.b[axis];
        let (low, high) = (wall.a[axis].min(wall.b[axis]), wall.a[axis].max(wall.b[axis]));
        let line = f64::from(wall.a[1 - axis]);
        let place = |n: f64| if axis == 0 { [n, line] } else { [line, n] };
        let mut edges = vec![f64::from(low)];
        for (from, to) in std::iter::once(&low).chain(joints).zip(joints.iter().chain(std::iter::once(&high))) {
            let (from, to) = (f64::from(*from), f64::from(*to));
            let count = bays((to - from) / 100., &self.sizes.bay)
                .ok_or(PlanProblem::wall("wall-too-short", index))?;
            edges.extend((1..=count).map(|n| division(from, to, n, count)));
        }
        let count = edges.len() - 1;
        let mut openings = vec![None; count];
        for opening in &wall.openings {
            // The plan counts from the end the wall was drawn from.
            let bay = usize::from(opening.bay);
            let bay = if forward { Some(bay) } else { count.checked_sub(bay + 1) };
            match bay.and_then(|bay| openings.get_mut(bay)) {
                Some(empty @ None) => *empty = Some(opening.kind),
                _ => return Err(PlanProblem::wall("opening-does-not-fit", index)),
            }
        }
        for (ends, opening) in edges.windows(2).zip(openings) {
            let (from, to) = (place(ends[0]), place(ends[1]));
            let wide = (ends[1] - ends[0]) / 100.;
            let middle = place((ends[0] + ends[1]) / 2.);
            let s = self.sizes;
            let clear = wide - s.post;
            let panel_height = self.height - s.beam;
            let (role, hole) = match opening {
                None => (BuildingRole::Wall, None),
                Some(OpeningKind::Door) => {
                    let width = s.door.width.min(clear);
                    if width < s.door.minimum - 1e-9 || s.door.height > panel_height + 1e-9 {
                        return Err(PlanProblem::wall("opening-does-not-fit", index));
                    }
                    (BuildingRole::DoorWall, Some([width, 0., s.door.height.min(panel_height)]))
                }
                Some(OpeningKind::Window) => {
                    if s.window.width >= clear || s.window.top >= panel_height {
                        return Err(PlanProblem::wall("opening-does-not-fit", index));
                    }
                    (BuildingRole::WindowWall, Some([s.window.width, s.window.bottom, s.window.top]))
                }
            };
            let posts = [self.post(from), self.post(to)];
            let beam = self.slot(name("beam", from, to), BuildingRole::Beam, PartFrame {
                at: point(middle[0], panel_height, middle[1]), along, length: wide, height: s.beam,
                depth: s.post, rise: [0.; 3], opening: None,
            }, posts.iter().map(|post| vec![*post]).collect());
            let panel = self.slot(name("wall", from, to), role, PartFrame {
                at: point(middle[0], 0., middle[1]), along, length: clear, height: panel_height,
                depth: s.panel, rise: [0.; 3], opening: hole,
            }, vec![vec![beam]]);
            self.out.steps.push(Step {
                id: name(StepKind::Bay.name(), from, to), kind: StepKind::Bay, slots: vec![posts[0], posts[1], beam, panel],
                contacts: vec![Contact { at: [middle[0] / 100., middle[1] / 100.], along, half_depth: s.post / 2. }],
            });
            self.bays.push(Bay { wall: index, along, from, to, beam, door: opening == Some(OpeningKind::Door) });
        }
        Ok(())
    }

    /// Posts and beams that can carry a load at one point of the wall tops.
    fn bearing(&self, at: [f64; 2]) -> Vec<usize> {
        let post = self.out.slots.get_index_of(&format!("post:{:.0}:{:.0}", at[0], at[1]));
        post.into_iter().chain(self.bays.iter().filter(|bay| bay.covers(at)).map(|bay| bay.beam)).collect()
    }

    /// Whether walls cover the whole of one side, and whether it has a door.
    fn side(&self, along: Along, from: [f64; 2], to: [f64; 2]) -> (bool, bool) {
        let axis = usize::from(along == Along::Z);
        let on = self.bays.iter().filter(|bay| {
            bay.along == along && bay.from[1 - axis] == from[1 - axis]
                && bay.from[axis] >= from[axis] - 0.5 && bay.to[axis] <= to[axis] + 0.5
        });
        let (length, door) = on.fold((0., false), |(length, door), bay| {
            (length + bay.to[axis] - bay.from[axis], door || bay.door)
        });
        (length >= to[axis] - from[axis] - 0.5, door)
    }

    fn roof(&mut self, index: usize, roof: &Roof) -> Result<(), PlanProblem> {
        let s = self.sizes;
        if roof.min.iter().chain(&roof.max).any(|n| n.abs() > FARTHEST)
            || roof.min[0] >= roof.max[0] || roof.min[1] >= roof.max[1]
        {
            return Err(PlanProblem::roof("roof-needs-walls", index));
        }
        let ridge = usize::from(roof.ridge == Ridge::Z);
        let along = [Along::X, Along::Z][ridge];
        let across = [Along::Z, Along::X][ridge];
        let min = roof.min.map(f64::from);
        let max = roof.max.map(f64::from);
        let place = |r: f64, a: f64| if ridge == 0 { [r, a] } else { [a, r] };
        let (start, end) = (min[ridge], max[ridge]);
        let (low, high) = (min[1 - ridge], max[1 - ridge]);
        let span = (high - low) / 100.;
        if span > s.span + 1e-9 {
            return Err(PlanProblem::roof("room-too-wide", index));
        }
        let sides = [
            self.side(along, place(start, low), place(end, low)),
            self.side(along, place(start, high), place(end, high)),
            self.side(across, place(start, low), place(start, high)),
            self.side(across, place(end, low), place(end, high)),
        ];
        if sides.iter().all(|(closed, _)| *closed) && !sides.iter().any(|(_, door)| *door) {
            return Err(PlanProblem::roof("no-way-out", index));
        }
        let count = bays((end - start) / 100., &s.bay).ok_or(PlanProblem::roof("roof-needs-walls", index))?;
        let middle = (low + high) / 2.;
        let peak = span / 2. * s.roof.slope;
        let mut frames = Vec::with_capacity(count + 1);
        for n in 0..=count {
            let r = division(start, end, n, count);
            let needs = [low, high].map(|side| self.bearing(place(r, side)));
            if needs.iter().any(Vec::is_empty) {
                return Err(PlanProblem::roof("roof-needs-walls", index));
            }
            let at = place(r, middle);
            let frame = self.slot(name("frame", place(r, low), place(r, high)), BuildingRole::RoofFrame, PartFrame {
                at: point(at[0], self.height, at[1]), along: across, length: span, height: s.beam,
                depth: s.post, rise: [0., peak, 0.], opening: None,
            }, needs.into());
            let mut slots = vec![frame];
            if (n == 0 && sides[2].0) || (n == count && sides[3].0) {
                // Bays of the end wall and its gable line up, because both
                // divide the same length by the same rule.
                let pieces = bays(span, &s.bay).unwrap_or(1);
                for piece in 0..pieces {
                    let (from, to) = (division(low, high, piece, pieces), division(low, high, piece + 1, pieces));
                    let at = place(r, (from + to) / 2.);
                    let top = |a: f64| (a - low).min(high - a) / 100. * s.roof.slope;
                    slots.push(self.slot(name("gable", place(r, from), place(r, to)), BuildingRole::Gable, PartFrame {
                        at: point(at[0], self.height, at[1]), along: across, length: (to - from) / 100.,
                        height: s.beam, depth: s.panel, rise: [top(from), top((from + to) / 2.), top(to)],
                        opening: None,
                    }, vec![vec![frame]]));
                }
            }
            frames.push((r, frame));
            self.out.steps.push(Step {
                id: name(StepKind::Frame.name(), place(r, low), place(r, high)), kind: StepKind::Frame, slots,
                contacts: [low, high].map(|side| place(r, side)).map(|at| Contact {
                    at: [at[0] / 100., at[1] / 100.], along, half_depth: s.post / 2.,
                }).into(),
            });
        }
        let out = s.roof.overhang;
        for (n, pair) in frames.windows(2).enumerate() {
            let [(from, first), (to, second)] = [pair[0], pair[1]];
            let left = from - if n == 0 { out * 100. } else { 0. };
            let right = to + if n + 1 == count { out * 100. } else { 0. };
            for (side, sign) in [(low, -1.), (high, 1.)] {
                let eave = side + sign * out * 100.;
                let at = place((left + right) / 2., (eave + middle) / 2.);
                let run = span / 2. + out;
                let climb = run * s.roof.slope;
                let rise = if sign < 0. { [0., climb / 2., climb] } else { [climb, climb / 2., 0.] };
                let slot = self.slot(name("roof", place(from, side), place(to, middle)), BuildingRole::RoofSection, PartFrame {
                    at: point(at[0], self.height + s.beam - out * s.roof.slope, at[1]), along,
                    length: (right - left) / 100., height: s.roof.thickness, depth: run, rise, opening: None,
                }, vec![vec![first], vec![second]]);
                let work = place((from + to) / 2., side);
                self.out.steps.push(Step {
                    id: name(StepKind::Roof.name(), place(from, side), place(to, middle)), kind: StepKind::Roof, slots: vec![slot],
                    contacts: vec![Contact { at: [work[0] / 100., work[1] / 100.], along, half_depth: s.post / 2. }],
                });
            }
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "kebab-case")]
pub(crate) enum Readiness {
    Done,
    Ready,
    Waiting,
}

impl Layout {
    /// A step is ready when each part it still needs to fit would be held up by
    /// something standing or by another part of the same step.
    pub(crate) fn readiness(&self, step: &Step, fitted: &BTreeSet<&str>) -> Readiness {
        let stands = |slot: usize| self.slots.get_index(slot).is_some_and(|(id, _)| fitted.contains(id.as_str()));
        if step.slots.iter().all(|slot| stands(*slot)) {
            return Readiness::Done;
        }
        let held = step.slots.iter().filter(|slot| !stands(**slot)).all(|slot| {
            self.slots[*slot].needs.iter().all(|any| any.iter().any(|need| stands(*need) || step.slots.contains(need)))
        });
        if held { Readiness::Ready } else { Readiness::Waiting }
    }

    /// Walls first, then roof frames, then roof. Nearest first within each.
    pub(crate) fn next_step(&self, fitted: &BTreeSet<&str>, from: [f64; 2]) -> Option<&Step> {
        let distance = |step: &Step| step.contacts.iter()
            .map(|contact| (contact.at[0] - from[0]).hypot(contact.at[1] - from[1]))
            .fold(f64::INFINITY, f64::min);
        self.steps.iter().filter(|step| self.readiness(step, fitted) == Readiness::Ready)
            .min_by(|a, b| a.kind.cmp(&b.kind).then(distance(a).total_cmp(&distance(b))))
    }

    pub(crate) fn step(&self, id: &str) -> Option<&Step> {
        self.steps.iter().find(|step| step.id == id)
    }
}
