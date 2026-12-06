import type { Outcome, WorldState } from './types.js';
import { pendingItemOfferCounts } from './handover.js';
import { outcome } from './events.js';

export interface PendingSocialOfferCounts {
  incoming: number;
  outgoing: number;
}

/** Inspect only this participant's indexed records. The result is admission,
 * never disclosure of another person's inbox or an instruction to accept.
 * docs/limits/first-playable-cooperation.md#cpl04--admission-and-inbox-growth */
export function pendingSocialOfferCounts(
  world: WorldState,
  actorId: string,
  excluding?: string,
): PendingSocialOfferCounts {
  return pendingItemOfferCounts(world, actorId, excluding);
}
export function socialOfferAdmissionProblem(
  world: WorldState,
  proposerId: string,
  recipientId: string,
  excluding?: string,
): Outcome | undefined {
  const policy = world.socialOfferPolicy;
  if (!policy)
    return outcome(
      false,
      'social-offers-unavailable',
      'This world does not install social offers.',
    );
  if (pendingSocialOfferCounts(world, proposerId, excluding).outgoing >= policy.outgoing)
    return outcome(false, 'social-offer-limit', policy.messages.outgoing);
  if (pendingSocialOfferCounts(world, recipientId, excluding).incoming >= policy.incoming)
    return outcome(false, 'social-offer-limit', policy.messages.incoming);
}

/** Full current-format validation is legitimate full-set work, once at installation. */
export function validateSocialOffers(world: WorldState): void {
  const actors = new Set<string>(),
    pairs = new Set<string>();
  for (const offer of Object.values(world.itemOffers ?? {})) {
    actors.add(offer.offererId);
    actors.add(offer.recipientId);
    if (world.socialOfferPolicy?.onePendingPerPair && offer.expiresAt > world.simTime) {
      const key = JSON.stringify([offer.offererId, offer.recipientId].sort());
      if (pairs.has(key)) throw new Error('Duplicate pending offers for one pair.');
      pairs.add(key);
    }
  }
  if (!world.socialOfferPolicy) {
    if (actors.size) throw new Error('Social records need their installed offer policy.');
    return;
  }
  for (const id of actors) {
    const counts = pendingSocialOfferCounts(world, id);
    if (
      counts.outgoing > world.socialOfferPolicy.outgoing ||
      counts.incoming > world.socialOfferPolicy.incoming
    )
      throw new Error('Saved pending social offers exceed the installed admission limit.');
  }
}
