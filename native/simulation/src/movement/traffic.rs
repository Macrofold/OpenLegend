//! A checked physical route can be shortened at a timed body contact before
//! it commits. Preserve its named support and the exact original waypoint
//! cursor at each corner. The public/sensory track alone cannot restore those.
use super::{MotionCursor, MotionForecast, MotionOperation, MovementError, Phase};
use crate::execution::ExecutionError;
use crate::host::{ByteBudget, ByteReservation};
use crate::spatial::{distance, interpolate};
use crate::state::{Point, SurfacePoint};
use std::mem::size_of;

struct Knot {
    at: f64,
    foot: SurfacePoint,
    heading: f64,
    steps: u64,
    consumed: usize,
    travelled: f64,
    wetness: f64,
}

pub(super) struct GroundTrace {
    knots: Vec<Knot>,
    storage: ByteReservation,
}

impl GroundTrace {
    pub(super) fn new(cursor: &MotionCursor, budget: &ByteBudget) -> Result<Self, ExecutionError> {
        let mut trace = Self {
            knots: Vec::new(),
            storage: budget.reserve(size_of::<Self>())?,
        };
        trace
            .push(&cursor.position, cursor.heading, 0, 0, 0., 0., 0.)
            .map_err(super::execution_error)?;
        Ok(trace)
    }
    pub(super) fn push(
        &mut self,
        foot: &SurfacePoint,
        heading: f64,
        steps: u64,
        consumed: usize,
        travelled: f64,
        at: f64,
        wetness: f64,
    ) -> Result<(), MovementError> {
        let extra = if self.knots.len() == self.knots.capacity() {
            self.knots.capacity().max(2)
        } else {
            0
        };
        let bytes = extra
            .checked_mul(size_of::<Knot>())
            .and_then(|n| n.checked_add(foot.surface_id.len()))
            .and_then(|n| n.checked_add(self.storage.bytes()))
            .ok_or(MovementError::Capacity)?;
        self.storage
            .resize(bytes)
            .map_err(|_| MovementError::Capacity)?;
        if extra > 0 {
            self.knots
                .try_reserve_exact(extra)
                .map_err(|_| MovementError::Capacity)?;
        }
        self.knots.push(Knot {
            at,
            foot: foot.clone(),
            heading,
            steps,
            consumed,
            travelled,
            wetness,
        });
        Ok(())
    }
}

/// Holds one checked cursor and its geometry storage through arbitration.
/// Consumed once by the ordinary motion writer, including steering leases.
pub(crate) struct PreparedGroundMotion {
    pub(super) operation: MotionOperation,
}
impl PreparedGroundMotion {
    pub(crate) fn new(operation: MotionOperation) -> Self {
        Self { operation }
    }
    fn cursor(&self) -> &MotionCursor {
        self.operation
            .cursor
            .as_ref()
            .expect("prepared motion cursor")
    }
    pub(crate) fn heading_at(&self, at: f64) -> f64 {
        let knots = &self
            .cursor()
            .ground_trace
            .as_ref()
            .expect("dynamic motion knots")
            .knots;
        if at <= 0. {
            return knots[0].heading;
        }
        let last = &knots[knots.partition_point(|k| k.at <= at).saturating_sub(1)];
        if at > last.at {
            super::travel_heading(last.foot.point(), self.position(at), last.heading)
        } else {
            last.heading
        }
    }
    /// A split induced by a neighbour's corner must retain this body's full
    /// leg heading even if the shared span covers only a tiny displacement.
    pub(crate) fn heading_on_span(&self, at: f64, until: f64) -> f64 {
        if at < until {
            let knots = &self
                .cursor()
                .ground_trace
                .as_ref()
                .expect("dynamic motion knots")
                .knots;
            if let Some(next) = knots.get(knots.partition_point(|k| k.at <= at)) {
                return next.heading;
            }
        }
        self.heading_at(at.min(until))
    }
    /// The first authored leg can establish who has space to cross. Never
    /// extend a slide, a blocked proposal, a turn or a support transition.
    /// Return the checked segment, its speed and the maximum distance for
    /// the key clearance probe at that same speed.
    pub(crate) fn straight_leg(&self, reach: f64) -> Option<(Point, Point, f64, f64)> {
        let cursor = self.cursor();
        let knots = &cursor.ground_trace.as_ref()?.knots;
        let first = knots.first()?;
        let end = cursor.path.first()?;
        if first.foot.surface_id != end.surface_id
            || cursor.result() != Some(true)
            || matches!(
                cursor.steering,
                Some(super::steering::SteeringTravel::Sliding { .. })
            )
        {
            return None;
        }
        let p = first.foot.point();
        let first_move = knots.iter().find(|k| k.at > 0.)?;
        let actual = first_move.foot.point();
        let speed = distance(p, actual) / first_move.at;
        let cross = (actual.x - p.x) * (end.z - p.z) - (actual.z - p.z) * (end.x - p.x);
        let forward = (actual.x - p.x) * (end.x - p.x) + (actual.z - p.z) * (end.z - p.z);
        let length = distance(p, end.point());
        if forward <= 0. || cross.abs() > length * cursor.epsilon {
            return None;
        }
        // The predictive lane test assumes one velocity. Never extrapolate
        // across a change of footing. The ordinary pair solver still sweeps
        // both complete tracks over the union of their actual timed knots.
        let mut limit = if cursor.steering.is_some() {
            reach
        } else {
            reach.min(length)
        };
        if let Some(grid) = &cursor.grid
            && !cursor.fixed_rate
        {
            let probe = interpolate(p, end.point(), limit / length);
            grid.visit(&first.foot.surface_id, p, probe, |_, hi, _| {
                limit *= hi;
                false
            });
        }
        let last = interpolate(p, end.point(), (limit / length).min(1.));
        Some((p, last, speed, limit))
    }

    pub(crate) fn next_knot(&self, after: f64, limit: f64) -> f64 {
        let p = self.cursor().preview.as_ref().expect("prepared track");
        p.track
            .at
            .get(p.track.at.partition_point(|v| *v <= after))
            .copied()
            .unwrap_or(limit)
            .min(limit)
    }
    pub(crate) fn position(&self, at: f64) -> Point {
        if at <= 0. {
            return self
                .cursor()
                .ground_trace
                .as_ref()
                .expect("dynamic motion knots")
                .knots[0]
                .foot
                .point();
        }
        let trace = &self
            .cursor()
            .preview
            .as_ref()
            .expect("prepared track")
            .track;
        let end = trace.at.partition_point(|v| *v <= at);
        let start = end.saturating_sub(1);
        if end == trace.at.len() {
            return trace.pose[start];
        }
        interpolate(
            trace.pose[start],
            trace.pose[end],
            ((at - trace.at[start]) / (trace.at[end] - trace.at[start])).clamp(0., 1.),
        )
    }
    /// Lend the funded track to projectile prediction. Once the interval is
    /// accepted the predictor returns it for witness and aim effects. Earlier
    /// event boundaries discard the whole trial; no path copies are needed.
    pub(crate) fn take_forecast(&mut self) -> Result<Option<MotionForecast>, ExecutionError> {
        self.operation
            .cursor
            .as_mut()
            .ok_or(ExecutionError::Invariant)?
            .take_motion_track()
            .map_err(super::execution_error)
    }
    pub(crate) fn return_forecast(&mut self, forecast: MotionForecast) {
        self.operation.forecast = Some(forecast);
    }
    /// Select the checked prefix. Interior points of a transition between
    /// different named supports cannot inherit a support by interpolation.
    pub(crate) fn safe_stop_time(&self, time: f64) -> f64 {
        let knots = &self
            .cursor()
            .ground_trace
            .as_ref()
            .expect("dynamic motion knots")
            .knots;
        let end = knots.partition_point(|k| k.at <= time);
        let last = &knots[end.saturating_sub(1)];
        if knots
            .get(end)
            .is_some_and(|k| k.foot.surface_id != last.foot.surface_id)
        {
            last.at
        } else {
            time
        }
    }
    pub(crate) fn clip(&mut self, time: f64) -> Result<(), ExecutionError> {
        let time = self.safe_stop_time(time).max(0.);
        self.operation.contact_seconds = Some(time);
        let cursor = self
            .operation
            .cursor
            .as_mut()
            .ok_or(ExecutionError::Invariant)?;
        let trace = cursor
            .ground_trace
            .as_ref()
            .ok_or(ExecutionError::Invariant)?;
        let end = if time <= 0. {
            1
        } else {
            trace.knots.partition_point(|k| k.at <= time)
        };
        let left = &trace.knots[end.saturating_sub(1)];
        cursor.position = left.foot.clone();
        cursor.steps = left.steps;
        cursor.consumed_points = left.consumed;
        cursor.heading = left.heading;
        cursor.travelled = left.travelled;
        cursor.elapsed = left.at;
        cursor.wetness = left.wetness;
        if let Some(right) = trace.knots.get(end).filter(|_| time > left.at) {
            let from = left.foot.point();
            let foot = interpolate(
                from,
                right.foot.point(),
                (time - left.at) / (right.at - left.at),
            );
            cursor.position.x = foot.x;
            cursor.position.y = foot.y;
            cursor.position.z = foot.z;
            cursor.heading = super::travel_heading(from, foot, left.heading);
            cursor.steps += u64::from(foot != from);
            cursor.travelled += distance(from, foot);
            cursor.elapsed = time;
            cursor.wetness +=
                (right.wetness - left.wetness) * (time - left.at) / (right.at - left.at);
        }
        let preview = cursor.preview.as_mut().ok_or(ExecutionError::Invariant)?;
        let keep = preview.track.at.partition_point(|t| *t <= time);
        preview.track.at.truncate(keep);
        preview.track.pose.truncate(keep);
        if time <= 0. {
            preview.track.pose[0] = cursor.position.point();
            preview.rounded_waypoint = None;
        }
        if preview.track.at.last().is_some_and(|t| *t < time) {
            preview
                .push(time, cursor.position.point())
                .map_err(super::execution_error)?;
        }
        preview.rounded_waypoint = preview.rounded_waypoint.filter(|(index, _)| *index < keep);
        preview.support_changed = trace.knots[..end]
            .windows(2)
            .any(|k| k[0].foot.surface_id != k[1].foot.surface_id);
        cursor.body_blocked = true;
        cursor.phase = Phase::Done(false);
        Ok(())
    }
}
