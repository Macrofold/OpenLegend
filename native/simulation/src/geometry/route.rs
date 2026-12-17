//! Allocation custody for a finite physical route answer. Readiness and route
//! scoring consume this same provider product without granting movement.
use super::{Bounds, NavigationRequest, Point, RoutePlan, RouteQuery, SurfacePoint};
use crate::execution::ExecutionError;
use crate::host::retained_size::HeapBytes;
use crate::host::{ByteBudget, ByteReservation};
use std::mem::size_of;

pub(crate) struct GuardedRoutePlan(pub RoutePlan, pub ByteReservation);

pub(crate) fn route_plan(
    plan: RoutePlan,
    budget: &ByteBudget,
) -> Result<GuardedRoutePlan, ExecutionError> {
    let bytes = match &plan {
        RoutePlan::Reached { path, .. } => path.heap_bytes(),
        RoutePlan::Pending { request, .. } => request.heap_bytes(),
        _ => Some(0),
    }
    .ok_or(ExecutionError::Capacity)?;
    let guard = budget.reserve(
        size_of::<RoutePlan>()
            .checked_add(bytes)
            .ok_or(ExecutionError::Capacity)?,
    )?;
    Ok(GuardedRoutePlan(plan, guard))
}

fn outside(p: Point, b: &Bounds) -> bool {
    p.x < b.min.x
        || p.x > b.max.x
        || p.y < b.min.y
        || p.y > b.max.y
        || p.z < b.min.z
        || p.z > b.max.z
}

impl RouteQuery {
    /// The route owner will recheck motion and actual reach. First bind a
    /// direct answer to this exact query, including an empty path at origin.
    pub(super) fn accepts_terminal(&self, path: &[SurfacePoint]) -> bool {
        match self {
            Self::Surface { from, to, .. } => path.last().unwrap_or(from) == to,
            Self::Outside { from, bounds, .. } => {
                outside(path.last().unwrap_or(from).point(), bounds)
            }
            Self::Approach {
                from,
                source_interaction_height,
                goal,
                reach,
                options,
                ..
            } => {
                let foot = path.last().unwrap_or(from);
                let mut anchor = foot.point();
                anchor.y += *source_interaction_height;
                !options.excludes(from, &foot.surface_id, foot.point())
                    && crate::spatial::distance(anchor, *goal) <= *reach
            }
        }
    }
}

impl NavigationRequest {
    pub(super) fn accepts_terminal(&self, path: &[SurfacePoint], candidate: Option<usize>) -> bool {
        let foot = path.last().unwrap_or(&self.from);
        if let Some(bounds) = &self.outside_bounds {
            return candidate.is_none() && outside(foot.point(), bounds);
        }
        match candidate {
            Some(index) => self.goal(index) == Some(foot),
            None => {
                self.remaining.is_empty()
                    && self.destinations.as_slice() == std::slice::from_ref(foot)
            }
        }
    }
}
