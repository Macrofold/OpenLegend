import type { BodyPolicy } from '../../body-policy.js';

type Rules = NonNullable<NonNullable<BodyPolicy['combat']>['regionalInjuries']>;
const tissue = { depthResistance: 35, surfaceHarmFactor: 0.7 };

function limbRules(): Rules {
  const rules: Rules = {};
  for (const [side, port] of [
    ['left', 'off-hand'],
    ['right', 'main-hand'],
  ] as const) {
    for (const [region, label] of [
      ['upper-arm', 'upper arm'],
      ['forearm', 'forearm'],
      ['hand', 'hand'],
    ]) {
      rules[`${side}-${region}`] = {
        ...tissue,
        name: `Injured ${side} ${label}`,
        description: `Attacks that use your ${side} arm are weaker while it heals.`,
        minimumHarm: 4,
        recoverySeconds: 1_200,
        movementFactor: 1,
        exertionFactor: 0.8,
        exertionPort: port,
      };
    }
    for (const [region, label] of [
      ['thigh', 'thigh'],
      ['lower-leg', 'lower leg'],
      ['foot', 'foot'],
      ['front-upper-leg', 'front leg'],
      ['front-lower-leg', 'front leg'],
      ['front-foot', 'front foot'],
      ['hind-upper-leg', 'hind leg'],
      ['hind-lower-leg', 'hind leg'],
      ['hind-foot', 'hind foot'],
    ]) {
      rules[`${side}-${region}`] = {
        ...tissue,
        name: `Injured ${side} ${label}`,
        description: 'You move more slowly while this heals. Give it time to recover.',
        minimumHarm: 4,
        recoverySeconds: 1_800,
        movementFactor: 0.72,
        exertionFactor: 1,
      };
    }
  }
  return rules;
}

/** First regional injury tuning. Only qualified fitted contact can use it. */
export const BASE_REGIONAL_INJURIES: Rules = {
  ...limbRules(),
  ...Object.fromEntries(
    [
      ['head', 'Head injury'],
      ['neck', 'Neck injury'],
      ['upper-torso', 'Upper torso injury'],
      ['lower-torso', 'Lower torso injury'],
      ['pelvis', 'Hip injury'],
    ].map(([region, name]) => [
      region,
      {
        ...tissue,
        name,
        description: 'This is healing with time.',
        minimumHarm: 6,
        recoverySeconds: 1_800,
        movementFactor: 1,
        exertionFactor: 1,
      },
    ]),
  ),
};

/** Selected physical-contact care starts with the person puncture course. */
export const BASE_REGIONAL_CARE: NonNullable<NonNullable<BodyPolicy['combat']>['regionalCare']> = {
  bodyProfiles: ['person'],
  material: 'prepared_fiber',
  missingMaterial: 'You need one prepared fiber to dress this wound.',
  unavailable: 'You need to be on steady ground and able to act.',
  interrupted: 'Your treatment was interrupted by a new injury.',
  bleedingLabel: 'bleeding',
  pulseSeconds: 300,
  maximumPulse: 3,
  maximumMovementPenalty: 0.4,
  maximumExertionPenalty: 1 / 3,
  dressedPenaltyFraction: 0.5,
  clotSeconds: [1_800, 3_600, 0],
  stableSeconds: [5_400, 18_000, 43_200],
  dressedSeconds: [1_800, 5_400, 10_800],
  pulse: [1, 2, 3],
  severityThresholds: [0.05, 0.15, 0.3],
  woundChances: [0.35, 0.6, 1],
  pressure: {
    id: 'apply-pressure',
    label: 'Apply pressure',
    complete: 'The bleeding has stopped.',
    seconds: 180,
  },
  dressing: {
    id: 'dress-wounds',
    label: 'Dress wound',
    complete: 'You dressed the wound.',
    seconds: 600,
  },
};
