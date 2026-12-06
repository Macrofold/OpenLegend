import { validatePersonalSocial, type Awareness, type OfferLot } from '@open-legend/domain';
import { digest } from './content-digest.js';

type Reference = (id: string) => string;

/** Render only native, personally received terms. The source occurrence remains
 * authoritative: a later acceptance or an unseen withdrawal cannot rewrite it. */
export function receivedAgreementPresentation(entry: Awareness, ref: Reference) {
  if (entry.retentionClass !== 'memory' || typeof entry.eventData?.agreement !== 'string') return;
  const owner = entry.actorId;
  // Agreement identities join received revisions, not live entities or executable
  // choices. The original ID and revision stay in the captured source binding.
  const agreementReference = (family: string, id: string) =>
    `agreement-${digest([owner, family, id])}`;
  if (entry.eventData.personalAgreement !== true) return;
  const value: unknown = JSON.parse(entry.eventData.agreement);
  // Another native family keeps its existing payload until its semantic owner
  // supplies a projection. Do not infer a structure from arbitrary JSON strings.
  if (!value || typeof value !== 'object' || !('family' in value) || value.family !== 'item-offer')
    return;
  validatePersonalSocial(value, owner);
  if (value.family !== 'item-offer') return;
  const common = {
    family: value.family,
    reference: agreementReference(value.family, value.id),
    createdAt: value.createdAt,
    expiresAt: value.expiresAt,
    status: value.status,
    ...(value.cause ? { cause: value.cause } : {}),
  };
  const lots = (items: OfferLot[], descriptions: typeof value.descriptions.offered) =>
    items.map((lot, index) => ({
      item: ref(lot.itemId),
      quantity: lot.quantity,
      whole: lot.whole,
      ...(lot.capacity !== undefined ? { capacity: lot.capacity } : {}),
      ...descriptions[index]!,
    }));
  return {
    ...common,
    offerer: ref(value.offererId),
    recipient: ref(value.recipientId),
    offered: lots(value.offered, value.descriptions.offered),
    requested: lots(value.requested, value.descriptions.requested),
    ...(value.constructionUse
      ? {
          constructionUse: {
            ...value.constructionUse.terms,
            site: {
              ...value.constructionUse.terms.site,
              surfaceId: ref(value.constructionUse.terms.site.surfaceId),
            },
          },
        }
      : {}),
  };
}
