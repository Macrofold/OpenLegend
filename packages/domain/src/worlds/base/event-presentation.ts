import { person, type Narration } from '../../narration.js';
import type { EventPresentation, EventPresentationPolicy } from '../../event-presentation.js';
import { BASE_OBSERVATION_RULES } from './observation-rules.js';

/** Native sight wording stays world-authored; names bind to the received moment. */
export function sightingNarration(
  observerId: string,
  subjectId: string,
  detail?: string,
  departed = false,
): Narration {
  return {
    parts: [
      person(observerId),
      ' ',
      departed
        ? BASE_OBSERVATION_RULES.sighting.wording.departed
        : detail
          ? BASE_OBSERVATION_RULES.sighting.wording.detail
          : BASE_OBSERVATION_RULES.sighting.wording.routine,
      {
        entityId: subjectId,
        role: 'name',
        article: departed || detail ? 'definite' : 'indefinite',
      },
      !departed && detail
        ? `${BASE_OBSERVATION_RULES.sighting.wording.detailPrefix}${detail}${BASE_OBSERVATION_RULES.sighting.wording.ending}`
        : BASE_OBSERVATION_RULES.sighting.wording.ending,
    ],
  };
}

const types: Record<string, EventPresentation> = {};
function register(
  category: EventPresentation['category'],
  icon: string,
  names: string[],
  displayToPlayer = false,
) {
  for (const name of names) types[name] = { category, icon, displayToPlayer };
}
register('speech', 'ui.speech', ['speech', 'expression'], true);
register(
  'actions',
  'action.craft',
  [
    'crafted',
    'construction-phase',
    'gate-operated',
    'structure-lowered',
    'cover-lowered',
    'method-learned',
    'taught',
    'equipped',
    'prepared',
    'declaration-admitted',
    'competence-improved',
    'coaching-completed',
    'coaching-ended',
  ],
  true,
);
register(
  'actions',
  'action.gather',
  [
    'gathered',
    'harvested',
    'items-picked-up',
    'items-dropped',
    'items-transferred',
    'items-arranged',
    'replenished',
    'item-offered',
    'item-shown',
    'offer-accepted',
    'offer-declined',
    'offer-withdrawn',
    'offer-unavailable',
    'offer-expired',
    'offer-lapsed',
  ],
  true,
);
register('actions', 'action.eat', ['ate', 'fed', 'cooked', 'cast-completed'], true);
register(
  'actions',
  'action.fire',
  ['hearth-placed', 'fire-lit', 'fire-out', 'fire-extinguished', 'fire-fueled'],
  true,
);
register('actions', 'action.rest', ['rested', 'recovered'], true);
register('actions', 'action.walk', ['action-started', 'action-stopped', 'moved']);
register(
  'conflict',
  'action.hunt',
  [
    'struck',
    'structure-struck',
    'shot',
    'shot-released',
    'projectile-contact',
    'death',
    'incapacitated',
    'guarded',
    'evasion-ended',
    'attack-preparation',
    'attack-cue',
    'aim-ready',
    'shot-ended',
    'projectile-ended',
    'threat-withdrew',
    'threat-stopped',
    'player-death',
  ],
  true,
);
register(
  'body',
  'ui.character',
  [
    'attribute-changed',
    'attribute-concern',
    'body-condition',
    'body-rotting',
    'body-removed',
    'body-effect',
    'state-changed',
    'contact',
    'scar-treated',
    'lightning-warning',
    'lightning-hurt',
  ],
  true,
);
register('observations', 'ui.inview', ['lightning-struck'], true);
register('observations', 'ui.inview', [
  BASE_OBSERVATION_RULES.sighting.eventType,
  'activity-observed',
]);
// Retain routine evidence, but never turn a new event family into player-facing noise by default.
register('observations', 'ui.inview', ['takeoff', 'landed', 'departed', 'returned', 'respawn']);

export const BASE_EVENT_PRESENTATION: EventPresentationPolicy = {
  types,
  fallback: { category: 'observations', icon: 'ui.inview', displayToPlayer: false },
  coordinateText: {
    eventType: 'moved',
    actionEventType: 'action-started',
    actionTypes: ['move', 'assemble'],
    prefixes: ['started moving to ', 'moved to '],
  },
};
