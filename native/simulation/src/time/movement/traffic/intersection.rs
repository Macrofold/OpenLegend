//! Protect the exit of a crossing whose two current route legs would actually
//! meet. With short input cuts both walkers otherwise enter the rounded corner
//! between their bodies where neither can finish without first backing out.
use super::*;
use crate::spatial::interpolate;
use crate::state::Bounds;

fn cross(a: (f64, f64), b: (f64, f64)) -> f64 {
    a.0 * b.1 - a.1 * b.0
}
fn horizontal(from: Point, to: Point) -> (f64, f64) {
    (to.x - from.x, to.z - from.z)
}

struct Leg {
    start: Point,
    end: Point,
    duration: f64,
    speed: f64,
    max_distance: f64,
    occupied: Bounds,
    radius: f64,
}

impl Leg {
    fn of(body: &Body, entity: &Entity, seconds: f64, reach: f64) -> Option<Self> {
        let track = body.motion.as_deref()?;
        let (start, end, speed, max_distance) = track.straight_leg(reach)?;
        let duration = distance(start, end) / speed;
        if !(duration.is_finite() && duration > 0.) {
            return None;
        }
        let heading = track.heading_on_span(0., seconds);
        Some(Self {
            start,
            end,
            duration,
            speed,
            max_distance,
            occupied: body.occupied?.at(start, heading),
            radius: entity.travel_body_profile().radius,
        })
    }
    fn occupied_horizontal_extent(&self) -> f64 {
        (self.occupied.max.x - self.occupied.min.x).hypot(self.occupied.max.z - self.occupied.min.z)
            / 2.
    }
    /// A short live key has a direction, but no through-route. Use just one
    /// clearance width of its tangent to veto a step that would plug a turn.
    /// This probe cannot move the key, reserve more time, or request a sidestep.
    fn examine_key_clearance(&mut self, extra: f64) {
        let length = distance(self.start, self.end);
        if self.max_distance <= length {
            return;
        }
        let scale = (length + extra).min(self.max_distance) / length;
        self.end = interpolate(self.start, self.end, scale);
        self.duration *= scale;
    }
    fn point(&self, at: f64) -> Point {
        interpolate(self.start, self.end, (at / self.duration).min(1.))
    }
    /// When would this walker enter the full width of the through walker's
    /// lane? An already obstructing foot cannot be offered as a safe stop.
    fn hold_until(&self, through: &Leg, intersection_time: f64, clearance: f64) -> Option<f64> {
        if intersection_time < 0. {
            return None;
        }
        let (x, z) = horizontal(through.start, through.end);
        let len = x.hypot(z);
        let n = (z / len, -x / len);
        let projected_half =
            |b: &Bounds| (n.0.abs() * (b.max.x - b.min.x) + n.1.abs() * (b.max.z - b.min.z)) / 2.;
        let width = (projected_half(&self.occupied) + through.radius)
            .max(projected_half(&through.occupied) + self.radius)
            + clearance;
        let diff = horizontal(through.start, self.start);
        let separation = (diff.0 * n.0 + diff.1 * n.1).abs();
        // A previously computed stopping plane may differ by a few f64
        // operations. The larger f32 provider margin is already occupied
        // clearance; borrowing it here can strand a winner inside the lane.
        let roundoff = 8.
            * f64::EPSILON
            * (self.start.x.abs()
                + self.start.z.abs()
                + through.start.x.abs()
                + through.start.z.abs()
                + width);
        if separation + roundoff < width || separation <= 0. {
            return None;
        }
        Some((intersection_time * (1. - width / separation)).max(0.))
    }
}

impl GroundPlan {
    pub(super) fn prepare_crossing(
        &mut self,
        core: &mut CoreMutation<'_>,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        let pair = self.pair.as_mut().ok_or(ExecutionError::Invariant)?;
        let a = &self.bodies[pair.i];
        let b = &self.bodies[pair.j];
        // Named passage choices and courtesy phases have their own proof.
        if self.passage.decision(a.handle).is_some()
            || self.passage.decision(b.handle).is_some()
            || self.passage.priority(a.handle)
            || self.passage.priority(b.handle)
        {
            return Ok(false);
        }
        let entities = &core.state.physical.entities;
        let ae = entities
            .resolve(a.handle)
            .ok_or(ExecutionError::MissingEntity)?;
        let be = entities
            .resolve(b.handle)
            .ok_or(ExecutionError::MissingEntity)?;
        let range = a.reach + b.reach;
        let (Some(mut al), Some(mut bl)) = (
            Leg::of(a, ae, self.seconds, range),
            Leg::of(b, be, self.seconds, range),
        ) else {
            return Ok(false);
        };
        let ad = horizontal(al.start, al.end);
        let bd = horizontal(bl.start, bl.end);
        let between = horizontal(al.start, bl.start);
        let den = cross(ad, bd);
        if den == 0. {
            return Ok(false);
        }
        let at = cross(between, bd) / den * al.duration;
        let bt = cross(between, ad) / den * bl.duration;
        if (at < 0. && bt < 0.) || at.abs() * al.speed > range || bt.abs() * bl.speed > range {
            return Ok(false);
        }
        let magnitude = al
            .start
            .x
            .abs()
            .max(al.start.z.abs())
            .max(bl.start.x.abs())
            .max(bl.start.z.abs());
        let clearance = crate::geometry::ground_sweep::SKIN
            + crate::geometry::ground_sweep::rounding(magnitude);
        if a.manual || b.manual {
            let width = (al.occupied_horizontal_extent() + bl.radius)
                .max(bl.occupied_horizontal_extent() + al.radius)
                + clearance;
            let sine = den.abs() / (ad.0.hypot(ad.1) * bd.0.hypot(bd.1));
            let extent = (width / sine).min(range);
            if a.manual {
                al.examine_key_clearance(extent);
            }
            if b.manual {
                bl.examine_key_clearance(extent);
            }
        }
        // A centre may pass the intersection before its rear has cleared.
        // A routed leg ends at its first corner; a key has only its local probe.
        if at > al.duration || bt > bl.duration {
            return Ok(false);
        }
        let ah = al.hold_until(&bl, at, clearance);
        let bh = bl.hold_until(&al, bt, clearance);
        let (loser, cut) = match (ah, bh) {
            (Some(cut), None) => (pair.i, cut),
            (None, Some(cut)) => (pair.j, cut),
            (Some(ca), Some(cb)) => {
                let now = core.state.physical.header.sim_time;
                if a.since
                    .unwrap_or(now)
                    .total_cmp(&b.since.unwrap_or(now))
                    .then(ae.id.cmp(&be.id))
                    .is_le()
                {
                    (pair.j, cb)
                } else {
                    (pair.i, ca)
                }
            }
            _ => return Ok(false),
        };
        if cut >= self.seconds {
            return Ok(false);
        }
        let until = (at.max(bt) + range / al.speed.min(bl.speed)).min(al.duration.min(bl.duration));
        let forward = |who: &Leg, other: &Leg, entity: &Entity| {
            let to = who.point(until);
            let end = other.point(until);
            let relative = Point {
                x: to.x - (end.x - other.start.x),
                y: to.y - (end.y - other.start.y),
                z: to.z - (end.z - other.start.z),
            };
            (!crate::geometry::ground_sweep::disjoint_box(
                &other.occupied,
                who.start,
                relative,
                &entity.travel_body_profile(),
            ))
            .then(|| (who.start, relative, other.occupied.clone()))
        };
        let legs = [(forward(&al, &bl, ae), ae), (forward(&bl, &al, be), be)];
        let count = legs.iter().filter(|(probe, _)| probe.is_some()).count();
        if count == 0 {
            return Ok(false);
        }
        self.query = Some(super::contact::funded_query(
            legs,
            count,
            core.journal,
            &mut self.binding,
            budget,
        )?);
        pair.crossing_hold = Some((loser, cut));
        Ok(true)
    }
}
