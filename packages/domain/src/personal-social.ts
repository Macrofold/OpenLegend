import { entityGet } from './entity-collection.js';
import { seesEntity, hearsEntity } from './perception.js';
import { hasRecordFields, isSafeRecordId, isImmutableData } from './records.js';
import { cloneValue } from './draft.js';
import { isOfferLot } from './handover.js';
import { STOCK_TRANSFER_LIMITS } from './stock-transfer.js';
import { validContributionTerms } from './construction-contributions.js';
import type { ItemOffer, OfferLot, KnownTradeLot } from './handover.js';
import type { ItemDefinition, WorldState } from './types.js';
import type { Awareness } from './experience.js';

/** Derived lookup facts only. Exact acquired terms remain in their original
 * personal evidence, independently of whether live assent still exists. */
export function personalAgreementMetadata(
  entry: Awareness,
): { key: string; open: boolean; until?: number } | undefined {
  if (
    entry.retentionClass !== 'memory' ||
    typeof entry.eventData?.agreement !== 'string' ||
    entry.eventData.personalAgreement !== true
  )
    return;
  const value = JSON.parse(entry.eventData.agreement) as
    | PerceivedItemOffer
    | PerceivedItemPresentation;
  return {
    key: JSON.stringify([value.family, value.id]),
    open: value.status === 'pending',
    ...(value.family === 'item-offer' && value.status === 'pending'
      ? { until: value.expiresAt }
      : {}),
  };
}

/** Residency is not forgetting. Preserve each latest eligible ongoing agreement,
 * including personally remembered assent whose unseen ending is unknown. */
export function retainedAgreementEvidence(world: WorldState, actorId: string): Set<string> {
  const omitted = new Set(world.experience?.forgotten[actorId] ?? []),
    corrections = world.experience?.corrections?.[actorId],
    latest = new Map<string, { id: string; open: boolean; until?: number }>();
  for (const entry of world.experience?.awareness[actorId] ?? []) {
    if (omitted.has(entry.eventId) || corrections?.[entry.eventId]) continue;
    const metadata = personalAgreementMetadata(entry);
    if (metadata) latest.set(metadata.key, { ...metadata, id: entry.eventId });
  }
  return new Set(
    [...latest.values()]
      .filter((entry) => entry.open && (entry.until ?? Infinity) > world.simTime)
      .map((entry) => entry.id),
  );
}

interface PersonalTerms {
  id: string;
  revision: number;
  createdAt: number;
  expiresAt: number;
}
interface TradeDescription {
  name: string;
  description: string;
  unitValue?: ItemDefinition['unitValue'];
}

interface PerceivedItemPresentation {
  family: 'item-presentation';
  status: 'ended';
  id: string;
  createdAt: number;
  offererId: string;
  recipientId: string;
  offered: OfferLot[];
  descriptions: { offered: TradeDescription[]; requested: [] };
}

function validTradeDescription(description: unknown): description is TradeDescription {
  return (
    hasRecordFields(description, ['name', 'description'], ['unitValue']) &&
    typeof description.name === 'string' &&
    typeof description.description === 'string' &&
    (description.unitValue === undefined ||
      (hasRecordFields(description.unitValue, ['unit', 'amount']) &&
        isSafeRecordId(description.unitValue.unit) &&
        typeof description.unitValue.amount === 'number' &&
        Number.isFinite(description.unitValue.amount) &&
        description.unitValue.amount >= 0 &&
        description.unitValue.amount <= Number.MAX_SAFE_INTEGER))
  );
}

export interface PerceivedItemOffer extends PersonalTerms {
  family: 'item-offer';
  offererId: string;
  recipientId: string;
  offered: OfferLot[];
  requested: OfferLot[];
  constructionUse?: {
    terms: import('./construction-contributions.js').ConstructionContributionTerms;
  };
  descriptions: { offered: TradeDescription[]; requested: TradeDescription[] };
  status: 'pending' | 'ended';
  cause?: string;
  lapsed?: true;
  settlement?: { operation: string; items: string[] };
}
export function mutualSocialReception(
  world: WorldState,
  firstId: string,
  secondId: string,
): boolean {
  const first = entityGet(world.entities, firstId),
    second = entityGet(world.entities, secondId);
  return (
    !!first?.actor?.alive &&
    !!second?.actor?.alive &&
    seesEntity(world, first, second) &&
    seesEntity(world, second, first) &&
    hearsEntity(world, first, second) &&
    hearsEntity(world, second, first)
  );
}
export function itemOfferSnapshot(
  world: WorldState,
  offer: ItemOffer,
  actorId: string,
  cause?: string,
): PerceivedItemOffer {
  const previous = perceivedItemOffers(world, actorId).find(
      (known) => known.id === offer.id && known.revision === offer.revision,
    ),
    description = (lot: OfferLot) => ({
      name: world.itemDefinitions[lot.definitionPin.id]!.name,
      description: world.itemDefinitions[lot.definitionPin.id]!.description,
    });
  return {
    family: 'item-offer',
    id: offer.id,
    revision: offer.revision,
    createdAt: offer.createdAt,
    expiresAt: offer.expiresAt,
    offererId: offer.offererId,
    recipientId: offer.recipientId,
    offered: cloneValue(offer.offered),
    requested: cloneValue(offer.requested),
    ...(offer.constructionUse
      ? { constructionUse: { terms: cloneValue(offer.constructionUse.terms) } }
      : {}),
    descriptions: previous?.descriptions ?? {
      offered: offer.offered.map(description),
      requested: offer.requested.map(description),
    },
    status: cause ? 'ended' : 'pending',
    ...(cause ? { cause } : {}),
  };
}
function validCommon(value: Record<string, unknown>): boolean {
  return (
    isSafeRecordId(value.id) &&
    Number.isSafeInteger(value.revision) &&
    Number(value.revision) > 0 &&
    typeof value.createdAt === 'number' &&
    Number.isFinite(value.createdAt) &&
    value.createdAt >= 0 &&
    typeof value.expiresAt === 'number' &&
    Number.isFinite(value.expiresAt) &&
    value.expiresAt >= value.createdAt
  );
}
export function validatePersonalSocial(
  value: unknown,
  actorId: string,
): asserts value is PerceivedItemOffer | PerceivedItemPresentation {
  const fail = (): never => {
    throw new Error('Invalid personally received social terms.');
  };
  if (!value || typeof value !== 'object' || Array.isArray(value)) fail();
  const record = value as Record<string, unknown>;
  if (record.family === 'item-presentation') {
    if (
      !hasRecordFields(record, [
        'family',
        'status',
        'id',
        'createdAt',
        'offererId',
        'recipientId',
        'offered',
        'descriptions',
      ]) ||
      record.status !== 'ended' ||
      ![record.id, record.offererId, record.recipientId].every(isSafeRecordId) ||
      ![record.offererId, record.recipientId].includes(actorId) ||
      record.offererId === record.recipientId ||
      typeof record.createdAt !== 'number' ||
      !Number.isFinite(record.createdAt) ||
      !Array.isArray(record.offered) ||
      !record.offered.length ||
      record.offered.length > STOCK_TRANSFER_LIMITS.movedLots ||
      !record.offered.every(isOfferLot) ||
      new Set(record.offered.map((lot) => lot.itemId)).size !== record.offered.length ||
      !hasRecordFields(record.descriptions, ['offered', 'requested']) ||
      !Array.isArray(record.descriptions.offered) ||
      record.descriptions.offered.length !== record.offered.length ||
      !record.descriptions.offered.every(validTradeDescription) ||
      !Array.isArray(record.descriptions.requested) ||
      record.descriptions.requested.length
    )
      fail();
    return;
  }
  if (!validCommon(record)) fail();
  if (record.family === 'item-offer') {
    if (
      !hasRecordFields(
        record,
        [
          'family',
          'id',
          'revision',
          'createdAt',
          'expiresAt',
          'offererId',
          'recipientId',
          'offered',
          'requested',
          'descriptions',
          'status',
        ],
        ['constructionUse', 'cause', 'lapsed', 'settlement'],
      ) ||
      !isSafeRecordId(record.offererId) ||
      !isSafeRecordId(record.recipientId) ||
      ![record.offererId, record.recipientId].includes(actorId) ||
      record.offererId === record.recipientId ||
      !Array.isArray(record.offered) ||
      !record.offered.length ||
      !record.offered.every(isOfferLot) ||
      !Array.isArray(record.requested) ||
      !record.requested.every(isOfferLot) ||
      record.offered.length + record.requested.length > STOCK_TRANSFER_LIMITS.movedLots ||
      new Set([...record.offered, ...record.requested].map((lot) => lot.itemId)).size !==
        record.offered.length + record.requested.length ||
      !hasRecordFields(record.descriptions, ['offered', 'requested']) ||
      !Array.isArray(record.descriptions.offered) ||
      record.descriptions.offered.length !== record.offered.length ||
      !Array.isArray(record.descriptions.requested) ||
      record.descriptions.requested.length !== record.requested.length ||
      !record.descriptions.offered.every(validTradeDescription) ||
      !record.descriptions.requested.every(validTradeDescription) ||
      (record.cause !== undefined && typeof record.cause !== 'string') ||
      typeof record.status !== 'string' ||
      !['pending', 'ended'].includes(record.status) ||
      (record.status === 'ended') !== (typeof record.cause === 'string') ||
      (record.lapsed !== undefined && (record.lapsed !== true || record.status !== 'ended')) ||
      (record.settlement !== undefined &&
        (record.cause !== 'offer-accepted' ||
          !hasRecordFields(record.settlement, ['operation', 'items']) ||
          !isSafeRecordId(record.settlement.operation) ||
          !Array.isArray(record.settlement.items) ||
          record.settlement.items.length !== record.offered.length + record.requested.length ||
          !record.settlement.items.every(isSafeRecordId))) ||
      (record.constructionUse !== undefined &&
        (record.offered.length !== 1 ||
          !hasRecordFields(record.constructionUse, ['terms']) ||
          !validContributionTerms(record.constructionUse.terms)))
    )
      fail();
  } else fail();
}
type Received = {
  offers: PerceivedItemOffer[];
  disclosures: Map<string, Map<string, KnownTradeLot>>;
};
const received = new WeakMap<
  object,
  { forgotten: unknown; corrections: unknown; value: Received }
>();
function personallyReceived(world: WorldState, actorId: string): Received {
  const entries = world.experience?.awareness[actorId] ?? [],
    forgotten = world.experience?.forgotten[actorId],
    corrections = world.experience?.corrections?.[actorId],
    immutable =
      isImmutableData(entries) && isImmutableData(forgotten) && isImmutableData(corrections),
    cached = immutable ? received.get(entries) : undefined;
  if (cached && cached.forgotten === forgotten && cached.corrections === corrections)
    return cached.value;
  const omitted = new Set(forgotten ?? []),
    offers = new Map<string, PerceivedItemOffer>(),
    disclosures = new Map<string, Map<string, KnownTradeLot>>();
  for (const entry of entries) {
    if (
      entry.retentionClass !== 'memory' ||
      omitted.has(entry.eventId) ||
      corrections?.[entry.eventId] ||
      entry.eventData?.personalAgreement !== true ||
      typeof entry.eventData.agreement !== 'string'
    )
      continue;
    const value: unknown = JSON.parse(entry.eventData.agreement);
    validatePersonalSocial(value, actorId);
    if (value.family === 'item-offer' && (offers.get(value.id)?.revision ?? 0) <= value.revision)
      offers.set(value.id, value);
    if (
      value.recipientId !== actorId ||
      !['item-offered', 'item-shown'].includes(entry.eventType ?? '')
    )
      continue;
    let rows = disclosures.get(value.offererId);
    if (!rows) disclosures.set(value.offererId, (rows = new Map()));
    value.offered.forEach((item, index) => {
      rows!.delete(item.itemId);
      rows!.set(item.itemId, {
        lot: item,
        ...value.descriptions.offered[index]!,
        disclosedAt: value.createdAt,
      });
    });
  }
  const value = { offers: [...offers.values()], disclosures };
  if (immutable) received.set(entries, { forgotten, corrections, value });
  return value;
}
export function perceivedItemOffers(world: WorldState, actorId: string): PerceivedItemOffer[] {
  return personallyReceived(world, actorId).offers;
}
export function perceivedOffersBetween(world: WorldState, actorId: string, otherId: string) {
  const known = perceivedItemOffers(world, actorId).filter(
    (offer) => offer.status === 'pending' && offer.expiresAt > world.simTime,
  );
  return {
    incoming: known.filter((offer) => offer.offererId === otherId && offer.recipientId === actorId),
    outgoing: known.filter((offer) => offer.offererId === actorId && offer.recipientId === otherId),
  };
}
export function rememberedTradeLots(
  world: WorldState,
  actorId: string,
  otherId: string,
  limit: number,
): KnownTradeLot[] {
  return [...(personallyReceived(world, actorId).disclosures.get(otherId)?.values() ?? [])]
    .reverse()
    .slice(0, limit);
}

const emptyTradeDisclosures: ReadonlyMap<string, KnownTradeLot> = new Map();
/** Prepared personal evidence only; consumers must retain their actor's read scope. */
export function rememberedTradeDisclosureIndex(
  world: WorldState,
  actorId: string,
  otherId: string,
): ReadonlyMap<string, KnownTradeLot> {
  return personallyReceived(world, actorId).disclosures.get(otherId) ?? emptyTradeDisclosures;
}

/** Exact submitted references use the same personally received evidence index.
 * Candidate display windows cannot decide whether a disclosed lot is known. */
export function rememberedTradeLotReferences(
  world: WorldState,
  actorId: string,
  otherId: string,
  itemIds: readonly string[],
): ReadonlyMap<string, OfferLot> {
  const disclosed = rememberedTradeDisclosureIndex(world, actorId, otherId);
  const selected = new Map<string, OfferLot>();
  for (const id of itemIds) {
    const entry = disclosed.get(id);
    if (entry) selected.set(id, entry.lot);
  }
  return selected;
}
export function validatePersonalSocialEvidence(world: WorldState): void {
  for (const [actorId, entries] of Object.entries(world.experience?.awareness ?? {}))
    for (const entry of entries)
      if (entry.eventData?.personalAgreement === true) {
        if (typeof entry.eventData.agreement !== 'string')
          throw new Error('Missing personally received social terms.');
        validatePersonalSocial(JSON.parse(entry.eventData.agreement), actorId);
      }
}
