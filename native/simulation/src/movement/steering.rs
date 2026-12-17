//! Steering may use the unspent part of one request to slide along a fixed
//! wall. The ordinary path cursor still checks support, occupancy and placement.
use super::{MotionCursor, MovementError, Phase, SurfacePoint, distance, interpolate};
use crate::geometry::SteeringWallAnswer;

#[derive(Clone, Copy)]
pub(super) enum SteeringTravel {
    Straight,
    Contact { x: f64, z: f64, speed_scale: f64 },
    Sliding { speed_scale: f64, blocked: bool },
}

impl SteeringTravel {
    pub(super) fn speed_scale(self) -> f64 {
        match self {
            Self::Sliding { speed_scale, .. } => speed_scale,
            _ => 1.,
        }
    }
}

impl MotionCursor {
    pub(super) fn enable_wall_slide(&mut self) {
        self.steering = Some(SteeringTravel::Straight);
    }

    pub(super) fn checks_steering_wall(&self) -> bool {
        matches!(
            self.steering,
            Some(SteeringTravel::Straight | SteeringTravel::Sliding { blocked: false, .. })
        ) && self.delta > self.epsilon
            && self.start.surface_id == self.next.surface_id
            && (self.next.x - self.start.x).hypot(self.next.z - self.start.z) > self.epsilon
    }

    pub(super) fn answer_wall(&mut self, answer: SteeringWallAnswer) -> Result<(), MovementError> {
        let SteeringWallAnswer::Wall { fraction, normal } = answer else {
            return self.answer_clear(matches!(answer, SteeringWallAnswer::Clear));
        };
        match &mut self.steering {
            Some(steering @ SteeringTravel::Straight) => {
                let dx = self.next.x - self.start.x;
                let dz = self.next.z - self.start.z;
                let length = dx.hypot(dz);
                let inward = (dx * normal.x + dz * normal.z) / length;
                let x = dx / length - inward * normal.x;
                let z = dz / length - inward * normal.z;
                let speed_scale = x.hypot(z).min(1.0);
                *steering = SteeringTravel::Contact { x, z, speed_scale };
            }
            Some(SteeringTravel::Sliding { blocked, .. }) => *blocked = true,
            _ => return Err(MovementError::InvalidAnswer),
        }
        let point = interpolate(self.start.point(), self.next.point(), fraction);
        self.next = SurfacePoint {
            x: point.x,
            y: point.y,
            z: point.z,
            surface_id: self.start.surface_id.clone(),
        };
        self.delta = distance(self.start.point(), point);
        self.full_waypoint = false;
        self.pending_to = self.next.clone();
        // Use the same exact static prefix for both contacts. An occupant
        // can still stop the cursor earlier through the ordinary body checks.
        self.answer_clear(true)
    }

    /// Once the checked prefix ends at a wall, redirect the straight leg or
    /// stop the tangent. The tangent never gets a second redirection.
    pub(super) fn finish_wall_contact(&mut self) -> bool {
        let (x, z, speed_scale) = match self.steering {
            Some(SteeringTravel::Contact { x, z, speed_scale }) => (x, z, speed_scale),
            Some(SteeringTravel::Sliding { blocked: true, .. }) => {
                self.phase = Phase::Done(false);
                return true;
            }
            _ => return false,
        };
        let left = self.remaining * self.max_rate();
        if left * speed_scale <= self.epsilon || speed_scale <= 1e-5 {
            self.phase = Phase::Done(false);
        } else {
            self.pending_to = SurfacePoint {
                x: self.position.x + left * x,
                y: self.position.y,
                z: self.position.z + left * z,
                surface_id: self.position.surface_id.clone(),
            };
            self.steering = Some(SteeringTravel::Sliding {
                speed_scale,
                blocked: false,
            });
            self.phase = Phase::SlideLine;
        }
        true
    }

    pub(super) fn answer_slide_line(
        &mut self,
        path: Vec<SurfacePoint>,
    ) -> Result<(), MovementError> {
        if !matches!(self.phase, Phase::SlideLine) {
            return Err(MovementError::InvalidAnswer);
        }
        if path.is_empty() {
            self.phase = Phase::Done(false);
            return Ok(());
        }
        self.path = path;
        self.consumed_points = 0;
        self.phase = Phase::Next;
        Ok(())
    }
}
