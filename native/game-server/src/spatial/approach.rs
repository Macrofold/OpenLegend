//! Flexible walk-to-interact endpoints. See walk-to-interact-tech-design §2.
//! Rank only compact, in-range samples. Direct probes and deferred routes
//! apply the same reach and observed-body checks in the permitted scene.

use super::{
    Bounds, NavigationRequest, Point, RoutePlan, RouteQuery, SpatialProvider, collision, distance,
    dot, id_cmp, lerp, scene::StandardSupport, sub,
};
use openlegend_simulation::state::{ApproachInput, BodyProfile};

#[derive(Clone, Copy)]
pub(super) struct Sample<'a> {
    support: &'a StandardSupport,
    point: Point,
    distance: f64,
}

fn search_bounds(target: Point, goal: Point, height: f64, reach: f64) -> Bounds {
    let r = reach.clamp(1.0, 12.0);
    let y = goal.y - height;
    Bounds {
        min: Point {
            x: target.x - r,
            y: y - reach,
            z: target.z - r,
        },
        max: Point {
            x: target.x + r,
            y: y + reach,
            z: target.z + r,
        },
    }
}

#[derive(Clone, Copy)]
struct Patch {
    min_x: f64,
    max_x: f64,
    min_z: f64,
    max_z: f64,
}

impl Patch {
    fn clip(s: &StandardSupport, bounds: &Bounds) -> Self {
        Self {
            min_x: s.min_x.max(bounds.min.x),
            max_x: s.max_x.min(bounds.max.x),
            min_z: s.min_z.max(bounds.min.z),
            max_z: s.max_z.min(bounds.max.z),
        }
    }

    fn lattice(self) -> [std::ops::RangeInclusive<i64>; 2] {
        [
            self.min_x.ceil() as i64..=self.max_x.floor() as i64,
            self.min_z.ceil() as i64..=self.max_z.floor() as i64,
        ]
    }

    // Experiment A. Intersect the approach segment with this footprint,
    // then intersect its lifted anchor segment with the 3D reach sphere.
    fn projection(
        self,
        s: &StandardSupport,
        from: Point,
        input: &ApproachInput,
        tolerance: f64,
    ) -> Option<Point> {
        let goal = input.goal;
        let (mut lo, mut hi) = (0.0_f64, 1.0_f64);
        for (start, end, min, max) in [
            (from.x, goal.x, self.min_x, self.max_x),
            (from.z, goal.z, self.min_z, self.max_z),
        ] {
            if min > max {
                return None;
            }
            if start == end {
                if !(min..=max).contains(&start) {
                    return None;
                }
            } else {
                let a = (min - start) / (end - start);
                let b = (max - start) / (end - start);
                lo = lo.max(a.min(b));
                hi = hi.min(a.max(b));
            }
        }
        if let Some(plane) = s.diagonal() {
            let a = dot(plane.normal, from) - plane.bound;
            let b = dot(plane.normal, goal) - plane.bound;
            if a > 0. && b > 0. {
                return None;
            }
            if a > 0. {
                lo = lo.max(a / (a - b));
            } else if b > 0. {
                hi = hi.min(a / (a - b));
            }
        }
        if lo > hi {
            return None;
        }
        let lift = |t| {
            let p = lerp(from, goal, t);
            Point {
                y: s.y_at(p.x, p.z) + input.source_interaction_height,
                ..p
            }
        };
        let a = lift(lo);
        let b = lift(hi);
        let delta = sub(b, a);
        let length2 = dot(delta, delta);
        if length2 == 0.0 {
            return Some(a); // The common exact range check handles a single point.
        }
        let centre = dot(sub(goal, a), delta) / length2;
        let offset = sub(lerp(a, b, centre), goal);
        let span2 = input.reach * input.reach - dot(offset, offset);
        if span2 < 0.0 {
            return None;
        }
        let half = (span2 / length2).sqrt();
        let enter = (centre - half).max(0.0);
        let exit = (centre + half).min(1.0);
        (enter <= exit).then(|| {
            let step = (tolerance / length2.sqrt()).min((exit - enter) * 0.5);
            lerp(a, b, enter + step)
        })
    }
}

fn anchor(foot: Point, input: &ApproachInput) -> Point {
    Point {
        y: foot.y + input.source_interaction_height,
        ..foot
    }
}

impl SpatialProvider {
    /// Bound both sample groups without copying IDs. The same vector is
    /// reused across groups and queries. Previews stream directly to probes.
    pub(super) fn approach_bound(&self, query: &RouteQuery) -> (Bounds, usize) {
        let RouteQuery::Approach {
            target_position,
            goal,
            source_interaction_height,
            reach,
            options,
            target_support,
            ..
        } = query
        else {
            unreachable!()
        };
        let bounds = search_bounds(*target_position, *goal, *source_interaction_height, *reach);
        if options.preview {
            return (bounds, 0);
        }
        let mut lattice = usize::from(target_support.is_some());
        let mut projections = 0;
        self.scene.visit_supports(&bounds, |_, s| {
            let [x, z] = Patch::clip(s, &bounds).lattice();
            lattice += x.count() * z.count();
            projections += 1;
        });
        (bounds, lattice.max(projections))
    }

    pub(super) fn interaction_line(&self, from: Point, to: Point, movement: bool) -> bool {
        if movement {
            !self
                .scene
                .visit_segment(from, to, None, &mut |shape, _| shape.solid.is_some())
        } else {
            self.clear_sight(from, to)
        }
    }

    pub(super) fn reaches_contact(
        &self,
        foot: Point,
        input: &ApproachInput,
        body: &BodyProfile,
    ) -> bool {
        let from = anchor(foot, input);
        distance(from, input.goal) <= input.reach
            && input
                .occupied
                .as_ref()
                .is_none_or(|bounds| collision::sweep_box(bounds, foot, foot, body).is_none())
            && self.interaction_line(from, input.goal, input.movement_line)
    }

    pub(super) fn approach_route<'a>(
        &'a self,
        query: &RouteQuery,
        samples: &mut Vec<Sample<'a>>,
        avoid_exposure: bool,
    ) -> RoutePlan {
        let RouteQuery::Approach {
            from,
            body,
            source_interaction_height,
            target_position,
            target_support,
            reach,
            goal,
            options,
        } = query
        else {
            unreachable!()
        };
        if !self.can_stand(from, body) {
            return RoutePlan::InvalidEndpoint {
                path: [],
                expanded: 0,
            };
        }
        let mut input = ApproachInput {
            target_position: *target_position,
            target_support: None,
            goal: *goal,
            source_interaction_height: *source_interaction_height,
            reach: *reach,
            movement_line: options.movement_line,
            occupied: options.occupied.clone(),
        };
        let bounds = search_bounds(*target_position, *goal, *source_interaction_height, *reach);
        let mut first = Vec::new();
        let mut remaining = Vec::new();
        let mut incomplete = false;
        let mut probe = |Sample { support, point, .. }: Sample<'a>| {
            if options.excludes(from, &support.id, point)
                || !self.can_stand_on(point, support, body)
                || !self.reaches_contact(point, &input, body)
            {
                return false;
            }
            // Experiment B. Only another eligible foot beyond both pages
            // proves exhaustion uncertain. Never probe it for a direct win.
            if first.len() + remaining.len() == NavigationRequest::MAX_CHOICES {
                incomplete = true;
                return true;
            }
            let to = support.point(point.x, point.z);
            let page = if first.len() < NavigationRequest::MAX_DESTINATIONS {
                &mut first
            } else {
                &mut remaining
            };
            if page.is_empty() {
                page.reserve_exact(if options.preview {
                    1
                } else {
                    NavigationRequest::MAX_DESTINATIONS
                });
            }
            page.push(to);
            options.preview
        };

        for supplemental in [false, true] {
            samples.clear();
            // Always lift the target onto its own support. Skip its duplicate
            // on the lattice or projection before spending a stance test.
            let mut emit = |s: &'a StandardSupport, x: f64, z: f64| {
                let point = Point {
                    x,
                    z,
                    y: s.y_at(x, z),
                };
                if !s.contains(point) || distance(anchor(point, &input), *goal) > *reach {
                    return false;
                }
                let sample = Sample {
                    support: s,
                    point,
                    distance: distance(from.point(), point),
                };
                if options.preview {
                    return probe(sample);
                }
                samples.push(sample);
                false
            };
            let target = target_support.as_ref().and_then(|p| {
                let s = self.scene.named(&p.surface_id)?;
                ((s.y_at(p.x, p.z) - p.y).abs() <= super::walking::SUPPORT).then_some((s, p))
            });
            if !supplemental && target.is_some_and(|(s, p)| emit(s, p.x, p.z)) {
                break;
            }
            let stopped = self.scene.any_support(&bounds, |_, s| {
                let patch = Patch::clip(s, &bounds);
                let emit_once =
                    |x, z| !target.is_some_and(|(t, p)| t.id == s.id && p.x == x && p.z == z);
                if supplemental {
                    return patch
                        .projection(s, from.point(), &input, options.arrival_tolerance)
                        .is_some_and(|p| {
                            (p.x.fract() != 0.0 || p.z.fract() != 0.0)
                                && emit_once(p.x, p.z)
                                && emit(s, p.x, p.z)
                        });
                }
                let [xs, zs] = patch.lattice();
                for z in zs {
                    for x in xs.clone() {
                        let (x, z) = (x as f64, z as f64);
                        if emit_once(x, z) && emit(s, x, z) {
                            return true;
                        }
                    }
                }
                false
            });
            if stopped {
                break;
            }
            if !options.preview {
                samples.sort_unstable_by(|a, b| {
                    a.distance
                        .total_cmp(&b.distance)
                        .then_with(|| id_cmp(&a.support.id, &b.support.id))
                        .then_with(|| a.point.z.total_cmp(&b.point.z))
                        .then_with(|| a.point.x.total_cmp(&b.point.x))
                });
                if samples.iter().copied().any(&mut probe) {
                    break;
                }
            }
        }
        // Settle an immediate winner only if direct routes or conservative
        // time bounds account for every eligible foot, including projections.
        let mut best = None;
        let mut fastest_unresolved = f64::INFINITY;
        for to in first.iter().chain(&remaining) {
            let bound = distance(from.point(), to.point()) / self.travel.max_factor();
            if best.as_ref().is_some_and(
                |(cost, _): &(openlegend_simulation::geometry::travel::TravelCost, _)| {
                    cost.seconds < bound
                },
            ) {
                continue;
            }
            if let Some(route @ RoutePlan::Reached { travel, .. }) =
                self.direct_route(from, to, body)
                && self.direct_is_optimal(from, to, &route, avoid_exposure)
            {
                if best
                    .as_ref()
                    .is_none_or(|(previous, _)| travel.cmp_time(previous).is_lt())
                {
                    best = Some((travel, route));
                }
            } else {
                fastest_unresolved = fastest_unresolved.min(bound);
            }
        }
        if !incomplete
            && let Some((travel, route)) = best
            && travel.seconds < fastest_unresolved
        {
            return route;
        }
        if first.is_empty() {
            return RoutePlan::NoRoute {
                path: [],
                expanded: 0,
            };
        }
        input.target_support = target_support.clone();
        let mut pending = self.pending_route(from, first, body, None);
        if let RoutePlan::Pending { request, .. } = &mut pending {
            request.remaining = remaining;
            request.incomplete = incomplete;
            request.approach = Some(Box::new(input));
        }
        pending
    }
}
