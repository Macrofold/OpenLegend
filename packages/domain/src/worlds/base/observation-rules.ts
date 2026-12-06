import type { BASE_SPECIES } from './bodies.js';

const deer = 'deer' satisfies (typeof BASE_SPECIES)[number];

/** Coarse outward vocabulary shared by Source sensing and its native family.
 * Values describe received appearance; they never disclose private physiology. */
export const BASE_OBSERVATION_RULES = {
  id: 'wilderness:observation-rules',
  version: 1,
  pileKind: 'item-pile',
  outwardActivity: {
    actions: ['strike', 'hunt', 'aim', 'shoot-once'],
    preparingPhase: 'preparing',
  },
  sighting: {
    eventType: 'encounter',
    wording: {
      departed: 'lost sight of ',
      detail: 'noticed ',
      routine: 'saw ',
      detailPrefix: ': ',
      ending: '.',
    },
    routine: { importance: 0, urgency: 0, semanticTrigger: false },
    changedBeing: { importance: 6, urgency: 2, semanticTrigger: true },
    episodeGraceSeconds: 0.5,
  },
  monitor: {
    activityLabel: 'Keep watch',
    categoryDetail: 'Watching for',
    // Common vocabulary for this method, independent of what is nearby.
    categories: {
      [deer]: { label: 'Deer', kind: 'animal', subtype: deer },
    },
    started: { code: 'monitor-started', message: 'You’re keeping watch.' },
    matched: { code: 'monitor-matched', message: 'You spotted what you were watching for.' },
    expired: { code: 'monitor-expired', message: 'Your watch ended without a new sighting.' },
    unavailable: { code: 'monitor-unavailable', message: 'You can’t keep this watch right now.' },
  },
  body: {
    unavailableCode: 'actor-unavailable',
    unavailableText: 'The body can no longer continue this work.',
    incapacitatedEvent: 'incapacitated',
    deathEvent: 'death',
    playerDeathEvent: 'player-death',
    rottingEvent: 'body-rotting',
    removedEvent: 'body-removed',
    healthEvent: 'attribute-changed',
    damagedVerb: 'took',
    recoveredVerb: 'recovered',
    damageName: 'damage',
  },
  conditions: {
    eventType: 'body-condition',
    recoveryImportance: 3,
    importance: 6,
    criticalUrgency: 7,
    urgency: 4,
  },
  outward: {
    incapacitated: 'incapacitated',
    alive: 'alive',
    dead: 'dead',
    burning: 'burning',
    unlit: 'unlit',
    materialPresent: 'material present',
    depleted: 'depleted',
    harvested: 'harvested',
    unharvested: 'unharvested',
  },
} as const;
