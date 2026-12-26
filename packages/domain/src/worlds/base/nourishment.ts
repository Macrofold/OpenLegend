import type { NourishmentProfile } from '../../nourishment.js';
import type { StatusCondition, StatusEffectDefinition } from '../../status-effects.js';

const gameHour = 3600;

/** The adult human body in Main. See docs/worlds/base/survival.md#human-food-pacing-target. */
export const ADULT_NOURISHMENT: NourishmentProfile = {
  id: 'wilderness:adult-nourishment',
  foodAttributeId: 'wilderness:fullness',
  energyAttributeId: 'wilderness:energy',
  metabolicStatusId: 'wilderness:adult-metabolism',
  deficitConditionLabel: 'Weakness from prolonged hunger',
  ordinaryFoodPerSecond: 100 / (24 * gameHour),
  recoveryFoodPerSecond: 200 / (24 * gameHour),
  deficitTiers: [
    {
      id: 'healthy',
      minimumDeficitSeconds: 0,
      description: '{subject.subject} {subject.verb:have} recovered from prolonged hunger.',
      workFactor: 1,
      energyFactor: 1,
    },
    {
      id: 'weakened',
      minimumDeficitSeconds: 24 * gameHour,
      description: '{subject.subject} {subject.verb:be} weakened from going without food.',
      workFactor: 0.95,
      energyFactor: 0.9,
    },
    {
      id: 'famished',
      minimumDeficitSeconds: 48 * gameHour,
      description: '{subject.subject} {subject.verb:be} famished.',
      workFactor: 0.9,
      energyFactor: 0.8,
    },
    {
      id: 'starving',
      minimumDeficitSeconds: 144 * gameHour,
      description: '{subject.subject} {subject.verb:be} suffering from starvation.',
      workFactor: 0.8,
      energyFactor: 0.65,
    },
  ],
  workPhases: ['gather', 'harvest', 'work-scenery'],
  acuteCondition: {
    bands: [
      { below: 40, text: '{subject.subject} {subject.verb:be} hungry.' },
      { below: 20, text: '{subject.subject} {subject.verb:be} very hungry.' },
    ],
    clearText: '{subject.subject} {subject.verb:be} not hungry.',
    recoveryMargin: 2,
  },
  foodMeaning:
    'Food measures nourishment available now. Meals restore it. Going without food weakens the body over time. A meal provides nourishment for gradual recovery.',
  injury: {
    firstTier: 'starving',
    intervalSeconds: 24 * gameHour,
    maximumHealthFraction: 0.05,
    cause: 'needs',
    label: 'Starvation',
    text: 'Going without food for too long caused this loss of Health.',
  },
};

/** Compiled beside the bundled status rules. Rates and selected profile always
 * come from the same authored definition as the native physiology. */
export function adultMetabolism(): StatusEffectDefinition {
  const profile = ADULT_NOURISHMENT;
  const field = (
    name: Extract<StatusCondition, { field: unknown }>['field']['name'],
    value: string | boolean,
  ): StatusCondition => ({ field: { target: '$subject', name, operator: 'equal', value } });
  const hasReserve: StatusCondition = {
    hasAttribute: { target: '$subject', attribute: profile.foodAttributeId },
  };
  return {
    id: profile.metabolicStatusId,
    type: 'statusEffect',
    target: '$subject',
    label: 'Metabolism',
    enabled: true,
    requires: {
      all: [
        field('alive', true),
        field('incapacitated', false),
        field('nourishmentProfileId', profile.id),
        hasReserve,
      ],
    },
    automaticActivation: hasReserve,
    reactivationDelaySeconds: 0,
    occupiesAction: false,
    interruptOn: [],
    whileActive: (['fed', 'recovering'] as const).map((phase) => ({
      changeRate: {
        target: '$subject',
        attribute: profile.foodAttributeId,
        amount: -(phase === 'fed' ? profile.ordinaryFoodPerSecond : profile.recoveryFoodPerSecond),
        per: 'gameSecond',
      },
      when: field('nourishmentPhase', phase),
    })),
  };
}
