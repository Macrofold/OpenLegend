//! One optional comparison per controller. It cannot keep the world waiting,
//! change the movement sequence or retain a reference after control ends.
use super::*;
use crate::player_references::ReferenceIssuer;
use openlegend_simulation::runtime::{RuntimeTrip, TripOption};
use tokio_util::sync::DropGuard;

pub(super) enum Comparison {
    Preparing { nonce: Uuid, _cancel: DropGuard },
    Ready(Arc<Offer>),
}

pub(crate) struct Offer {
    pub trip: RuntimeTrip,
    pub options: Vec<TripOption>,
    pub mark: WalkRef,
    pub nonce: Uuid,
    pub incomplete: bool,
}

#[derive(Serialize, Deserialize)]
struct Proof {
    owner: String,
    nonce: Uuid,
    index: usize,
}

impl Offer {
    pub fn token(
        &self,
        issuer: &ReferenceIssuer,
        scope: &RequestScope,
        index: usize,
    ) -> Option<String> {
        issuer.seal_route_choice(&Proof {
            owner: scope.key().ok()?,
            nonce: self.nonce,
            index,
        })
    }
}

impl WorldInputs {
    /// Reserve the slot before leaving the writer for a spatial lookup.
    /// A slow earlier request must never invalidate a newer visible panel.
    pub(crate) fn trip_mark(
        &self,
        audience: &AuthorizedScope,
        cancel: DropGuard,
    ) -> Result<(WalkRef, Uuid), AccessError> {
        self.with_trip(audience, |input| {
            let nonce = Uuid::new_v4();
            // Clearing this slot also retires the search, even while its
            // original HTTP request is still connected.
            input.trip = Some(Comparison::Preparing { nonce, _cancel: cancel });
            Ok((
                WalkRef {
                    input_epoch: input.scope.input_epoch,
                    movement_intent: input.scope.movement_intent,
                },
                nonce,
            ))
        })
    }

    fn with_trip<T>(
        &self,
        audience: &AuthorizedScope,
        f: impl FnOnce(&mut Input) -> Result<T, AccessError>,
    ) -> Result<T, AccessError> {
        let mut state = self.state.lock().map_err(|_| AccessError::Availability)?;
        self.authority
            .current(audience, Capability::Play, true, |scope, _| {
                let input = state
                    .actors
                    .get_mut(&scope.actor_id)
                    .filter(|i| {
                        same_controller(scope, &i.audience.scope) && !i.scope.movement_pending
                    })
                    .ok_or(AccessError::Changed)?;
                f(input)
            })?
    }

    pub(crate) fn publish_trip(
        &self,
        audience: &AuthorizedScope,
        offer: Arc<Offer>,
        disclose: impl FnOnce() -> Result<bool, AccessError>,
    ) -> Result<(), AccessError> {
        self.with_trip(audience, |i| {
            if !current(i, &offer)
                || !matches!(&i.trip, Some(Comparison::Preparing { nonce, .. }) if *nonce == offer.nonce)
                || !disclose()?
            {
                return Err(AccessError::Changed);
            }
            i.trip = Some(Comparison::Ready(offer));
            Ok(())
        })
    }

    pub(crate) fn resolve_trip(
        &self,
        audience: &AuthorizedScope,
        issuer: &ReferenceIssuer,
        token: &str,
        new_walk: bool,
    ) -> Result<(Arc<Offer>, usize), AccessError> {
        let proof: Proof = issuer
            .open_route_choice(token)
            .ok_or(AccessError::Changed)?;
        if audience.scope.key().ok().as_ref() != Some(&proof.owner) {
            return Err(AccessError::Changed);
        }
        self.with_trip(audience, |i| {
            let Some(Comparison::Ready(offer)) = &i.trip else {
                return Err(AccessError::Changed);
            };
            if offer.nonce != proof.nonce || !current(i, offer) {
                return Err(AccessError::Changed);
            }
            let row = offer.options.get(proof.index).ok_or(AccessError::Changed)?;
            if new_walk != (offer.trip.active.is_none() || row.exit_target.is_some()) {
                return Err(AccessError::Changed);
            }
            Ok((offer.clone(), proof.index))
        })
    }

    pub(crate) fn commit_trip<T>(
        &self,
        audience: &AuthorizedScope,
        offer: &Offer,
        settle: impl FnOnce() -> T,
    ) -> Result<T, AccessError> {
        self.with_trip(audience, |i| {
            if !i.holds_offer(offer) {
                return Err(AccessError::Changed);
            }
            i.trip = None;
            Ok(settle())
        })
    }
}

impl Input {
    /// Recheck under the same lock that consumes the offer. A new comparison
    /// can supersede it without changing the movement counter.
    pub(super) fn holds_offer(&self, offer: &Offer) -> bool {
        !self.scope.movement_pending
            && current(self, offer)
            && matches!(&self.trip, Some(Comparison::Ready(o)) if o.nonce == offer.nonce)
    }
}

fn current(i: &Input, o: &Offer) -> bool {
    i.scope.input_epoch == o.mark.input_epoch && i.scope.movement_intent == o.mark.movement_intent
}
