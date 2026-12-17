//! The command stream owns duplicate admission. Only one unfinished
//! hearth route per actor needs to be reachable by Stop or replacement.
use crate::{store::StoreError, world::WorldError};
use openlegend_simulation::host::{ByteBudget, ByteReservation};
use std::{
    collections::BTreeMap,
    sync::{Arc, Mutex},
};
use tokio_util::sync::CancellationToken;

#[derive(Default, Clone)]
pub(super) struct PendingRoutes(Arc<Mutex<BTreeMap<String, Arc<CancellationToken>>>>);

pub(super) struct RouteLease {
    owner: PendingRoutes,
    actor: String,
    token: Arc<CancellationToken>,
    _storage: ByteReservation,
}

impl RouteLease {
    pub(super) fn cancellation(&self) -> CancellationToken {
        self.token.as_ref().clone()
    }
}

impl Drop for RouteLease {
    fn drop(&mut self) {
        if let Ok(mut routes) = self.owner.0.lock()
            && routes
                .get(&self.actor)
                .is_some_and(|token| Arc::ptr_eq(token, &self.token))
        {
            routes.remove(&self.actor);
        }
    }
}

impl PendingRoutes {
    pub(super) fn start(&self, actor: &str, budget: &ByteBudget) -> Result<RouteLease, WorldError> {
        let lease = RouteLease {
            _storage: budget
                .reserve(4 * size_of::<RouteLease>() + actor.len() * 2)
                .map_err(|_| StoreError::Capacity)?,
            owner: self.clone(),
            actor: actor.to_owned(),
            token: Arc::new(CancellationToken::new()),
        };
        let prior = self
            .0
            .lock()
            .map_err(|_| StoreError::InvalidRecord)?
            .insert(lease.actor.clone(), lease.token.clone());
        if let Some(prior) = prior {
            prior.cancel();
        }
        Ok(lease)
    }

    pub(super) fn cancel(&self, actor: &str) {
        if let Ok(mut routes) = self.0.lock()
            && let Some(token) = routes.remove(actor)
        {
            token.cancel();
        }
    }
}
