import { hasRecordFields, isSafeRecordId } from './records.js';

/** One installed policy is shared by all participating native offer families. */
export interface SocialOfferPolicy {
  id: string;
  version: number;
  implementation: 'bounded-local-offers';
  pendingSeconds: number;
  outgoing: number;
  incoming: number;
  onePendingPerPair: boolean;
  messages: { outgoing: string; incoming: string; pair: string };
}
export function validateSocialOfferPolicy(value: unknown): asserts value is SocialOfferPolicy {
  if (
    !hasRecordFields(value, [
      'id',
      'version',
      'implementation',
      'pendingSeconds',
      'outgoing',
      'incoming',
      'onePendingPerPair',
      'messages',
    ]) ||
    !isSafeRecordId(value.id) ||
    !Number.isSafeInteger(value.version) ||
    Number(value.version) < 1 ||
    value.implementation !== 'bounded-local-offers' ||
    typeof value.pendingSeconds !== 'number' ||
    !Number.isFinite(value.pendingSeconds) ||
    value.pendingSeconds <= 0 ||
    !['outgoing', 'incoming'].every(
      (key) => Number.isSafeInteger(value[key]) && Number(value[key]) > 0,
    ) ||
    typeof value.onePendingPerPair !== 'boolean' ||
    !hasRecordFields(value.messages, ['outgoing', 'incoming', 'pair']) ||
    Object.values(value.messages).some(
      (text) => typeof text !== 'string' || !text.trim() || text.length > 1000,
    )
  )
    throw new Error('Invalid installed social-offer policy.');
}
