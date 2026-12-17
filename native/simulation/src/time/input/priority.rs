//! Private priority for one already-admitted direction edge. The host retains the
//! accepted value on that window. Forecasts only read it; speculative candidates
//! replace their own handle and can be discarded without touching the live input.
use super::{AdmittedWorldInput, PreparedSteering, SteeringInput, SteeringRoute};
use crate::execution::ExecutionError;
use crate::host::retained_size::HeapBytes;
use crate::host::{ByteBudget, ByteReservation};
use crate::state::{EntityStore, GroundConflict, GroundWait, SurfacePoint};
use std::mem::size_of;
use std::sync::Arc;

#[derive(Debug)]
struct DeniedStep {
    conflict: GroundConflict,
    since: f64,
    _custody: ByteReservation,
}

/// Opaque, shared ownership of an unsaved manual right-of-way claim. Its single
/// allocation includes custody for the private conflict key until the last
/// snapshot or live input window releases it.
#[derive(Clone, Debug)]
pub struct SteeringWait(Arc<DeniedStep>);

impl SteeringWait {
    fn new(
        since: f64,
        key_bytes: Option<usize>,
        budget: &ByteBudget,
        conflict: impl FnOnce() -> GroundConflict,
    ) -> Result<Self, ExecutionError> {
        let bytes = key_bytes
            .and_then(|n| n.checked_add(size_of::<DeniedStep>() + 2 * size_of::<usize>()))
            .ok_or(ExecutionError::Capacity)?;
        let custody = budget.reserve(bytes)?;
        Ok(Self(Arc::new(DeniedStep {
            conflict: conflict(),
            since,
            _custody: custody,
        })))
    }

    pub(crate) fn since_for(&self, conflict: &GroundConflict) -> Option<f64> {
        (&self.0.conflict == conflict).then_some(self.0.since)
    }

    pub(crate) fn ordinary_since(&self, foot: &SurfacePoint) -> Option<f64> {
        match &self.0.conflict {
            GroundConflict::Leg { endpoint } if endpoint == foot => Some(self.0.since),
            _ => None,
        }
    }
}

/// Record the real stopping foot or passage selected for this direction in the
/// executed positive interval. Ordinary steering has no waypoint: leaving its
/// resting foot ends that episode. An unchanged hold needs no new allocation.
pub(in crate::time) fn settle_steering_wait(
    inputs: &mut [AdmittedWorldInput],
    route: &SteeringRoute,
    passage_wait: Option<&GroundWait>,
    ordinary_wait: Option<(&SurfacePoint, f64)>,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let input = inputs
        .get_mut(route.input_index)
        .and_then(|row| row.steering.as_mut())
        .ok_or(ExecutionError::Invariant)?;
    let old = input.wait.as_ref();
    let next = if let Some(wait) = passage_wait {
        if old
            .and_then(|prior| prior.since_for(&wait.conflict))
            .is_some()
        {
            return Ok(());
        }
        Some(SteeringWait::new(
            wait.since,
            wait.conflict.heap_bytes(),
            budget,
            || wait.conflict.clone(),
        )?)
    } else if let Some((foot, since)) = ordinary_wait {
        if old.and_then(|prior| prior.ordinary_since(foot)).is_some() {
            return Ok(());
        }
        Some(SteeringWait::new(since, foot.heap_bytes(), budget, || {
            GroundConflict::Leg {
                endpoint: foot.clone(),
            }
        })?)
    } else {
        input.clear_wait();
        return Ok(());
    };
    input.wait = next;
    input.wait_changed = true;
    Ok(())
}

impl SteeringInput {
    fn clear_wait(&mut self) {
        if self.wait.take().is_some() {
            self.wait_changed = true;
        }
    }
}

impl PreparedSteering {
    /// Only active windows with an existing claim need this lookup. Missing
    /// routes mean there was no supported or eligible move in this cut.
    pub(in crate::time) fn clear_unprepared_waits(
        &self,
        inputs: &mut [AdmittedWorldInput],
        entities: &EntityStore,
        at: f64,
    ) {
        for (index, row) in inputs.iter_mut().enumerate() {
            let Some(key) = row.steering.as_mut() else {
                continue;
            };
            if key.wait.is_some()
                && key.starts_at <= at
                && at < key.ends_at
                && entities
                    .handle(&row.actor_id)
                    .and_then(|handle| self.routes.get(&handle))
                    .is_none_or(|route| route.input_index != index)
            {
                key.clear_wait();
            }
        }
    }
}
