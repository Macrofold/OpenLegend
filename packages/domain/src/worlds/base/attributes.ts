import { SLING_HANDLING } from './practical-competence.js';
import type { AttributeDefinition } from '../../world-modules.js';

export const PERCEPTION: AttributeDefinition = {
  id: 'wilderness:perception',
  version: 1,
  implementation: 'number-v1',
  name: 'Perception',
  disclosure: 'owner',
  presentation: { icon: 'ui.inview', color: 'accent' },
  schema: { kind: 'number', min: 0, max: 100, initial: 50, unit: '' },
  meaning:
    'Perception supports noticing and recognizing the physical details this person can actually receive. It does not improve hearing range, memory or combat accuracy.',
};

export const FOCUS: AttributeDefinition = {
  id: 'wilderness:focus',
  version: 1,
  implementation: 'number-v1',
  name: 'Focus',
  disclosure: 'owner',
  presentation: { icon: 'ui.inview', color: 'accent' },
  schema: { kind: 'number', min: 0, max: 100, initial: 50, unit: '' },
  meaning:
    'Focus supports sustaining detail about received surroundings. It does not change what the senses receive or guarantee understanding, safety or memory.',
};

/** Rain, snow and wading raise this, and only people carry it. docs/worlds/base/weather.md#people */
export const WETNESS: AttributeDefinition = {
  id: 'wilderness:wetness',
  version: 1,
  implementation: 'number-v1',
  name: 'Wetness',
  disclosure: 'owner',
  presentation: { icon: 'status.damp', color: 'accent', hud: false },
  schema: { kind: 'number', min: 0, max: 100, initial: 0, unit: '' },
  meaning:
    'How wet you are, from dry to soaked. Rain, snow and wading make you wetter, and wet clothes make cold air feel colder. You dry out over time, fastest beside a fire.',
};

/** Follows how the air feels to its owner. Bands here and the Cold and Freezing statuses share
 * their edges and margin, so a notice and its status come and go together. */
export const WARMTH: AttributeDefinition = {
  id: 'wilderness:warmth',
  version: 1,
  implementation: 'number-v1',
  name: 'Warmth',
  disclosure: 'owner',
  presentation: { icon: 'action.fire', color: 'accent', hud: false },
  critical: { compare: { operator: 'lessThan', value: 15, rounding: 'none' } },
  schema: { kind: 'number', min: 0, max: 100, initial: 100, unit: '' },
  meaning:
    'How warm you are, from freezing to comfortable. Cold air, wind and wet clothes lower it. A fire raises it, and a roof keeps off rain and most of the wind.',
  condition: {
    bands: [
      { below: 50, text: '{subject.subject} {subject.verb:be} cold.' },
      { below: 15, text: '{subject.subject} {subject.verb:be} freezing.' },
    ],
    clearText: '{subject.subject} {subject.verb:be} warm enough.',
    recoveryMargin: 5,
    criticalSeverity: 2,
    reviewSeconds: 21600,
  },
};

export const DEFAULT_ATTRIBUTES: AttributeDefinition[] = [
  PERCEPTION,
  FOCUS,
  SLING_HANDLING,
  {
    id: 'wilderness:health',
    version: 4,
    implementation: 'native-health-v1',
    nativeHealth: { units: 'points', precision: 'whole-points' },
    name: 'Health',
    disclosure: 'public',
    presentation: { icon: 'meter.health', color: 'meter.health' },
    critical: {
      compare: {
        operator: 'lessThanOrEqual',
        value: 0.2,
        unit: 'fractionOfRange',
        rounding: 'nearest-integer',
      },
    },
    editorCritical: {
      compare: { operator: 'lessThan', value: 0.4, unit: 'fractionOfRange', rounding: 'none' },
    },
    schema: { kind: 'number', min: 0, max: 100, initial: 100, unit: '' },
    concern: {
      below: 0.4,
      unit: 'fractionOfRange',
      text: '{subject.subject} {subject.verb:be} seriously injured.',
      mode: 'instant',
      notify: false,
      reconsider: false,
    },
    meaning:
      "Health counts whole points of bodily integrity, up to this body's maximum. Severe injury can prevent action. At zero, this body dies. Ordinary NPC and animal revival is unavailable. Human-controlled people can return in another life, carrying a scar and leaving some possessions on their old body.",
  },
  {
    id: 'wilderness:fullness',
    version: 2,
    implementation: 'number-v1',
    name: 'Food',
    disclosure: 'owner',
    presentation: { icon: 'meter.food', color: 'meter.food' },
    critical: { compare: { operator: 'lessThanOrEqual', value: 20, rounding: 'nearest-integer' } },
    editorCritical: { compare: { operator: 'lessThan', value: 30, rounding: 'none' } },
    schema: { kind: 'number', min: 0, max: 100, initial: 100, unit: '' },
    meaning:
      'Fullness measures nourishment; lower means hungrier. Edible food restores fullness. At zero, lack of nourishment periodically damages health and can kill this body.',
    condition: {
      bands: [
        { below: 40, text: '{subject.subject} {subject.verb:be} hungry.' },
        { below: 30, text: '{subject.subject} {subject.verb:be} very hungry.' },
        { below: 20, text: '{subject.subject} {subject.verb:be} famished.' },
        { below: 10, text: '{subject.subject} {subject.verb:be} starving.' },
        {
          below: 0,
          inclusive: true,
          text: '{subject.subject} {subject.verb:have} no nourishment left. Starvation is damaging {subject.possessive} health.',
        },
      ],
      clearText: '{subject.subject} {subject.verb:be} not currently hungry.',
      recoveryMargin: 2,
      criticalSeverity: 3,
      reviewSeconds: 3600,
    },
  },
  {
    id: 'wilderness:energy',
    version: 2,
    implementation: 'number-v1',
    name: 'Energy',
    disclosure: 'owner',
    presentation: { icon: 'meter.energy', color: 'meter.energy' },
    critical: { compare: { operator: 'lessThanOrEqual', value: 20, rounding: 'nearest-integer' } },
    editorCritical: { compare: { operator: 'lessThan', value: 25, rounding: 'none' } },
    schema: { kind: 'number', min: 0, max: 100, initial: 85, unit: '' },
    concern: {
      below: 25,
      text: '{subject.subject} {subject.verb:be} exhausted.',
      mode: 'instant',
      notify: false,
      reconsider: false,
    },
  },
  WETNESS,
  WARMTH,
];
