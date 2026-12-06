import { ADULT_NOURISHMENT } from './nourishment.js';

/** Base-default description only. Active saved status definitions remain authoritative.
 * docs/worlds/base/survival.md */
export const WILDERNESS_NEEDS = {
  fullnessPerSecond: ADULT_NOURISHMENT.ordinaryFoodPerSecond,
} as const;
export const WILDERNESS_NEEDS_GUIDE =
  'Adults use food while awake and asleep. Going without food weakens the body over time. Eating provides nourishment for gradual recovery, while exhaustion and prolonged starvation can harm health.';
