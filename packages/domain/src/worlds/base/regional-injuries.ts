import type { BodyPolicy } from '../../body-policy.js';

type Rules = NonNullable<NonNullable<BodyPolicy['combat']>['regionalInjuries']>;
const tissue = { depthResistance: 35, surfaceHarmFactor: 0.7 };

function limbRules(): Rules {
  const rules: Rules = {};
  for (const side of ['left', 'right']) {
    for (const [region, label] of [
      ['upper-arm', 'upper arm'],
      ['forearm', 'forearm'],
      ['hand', 'hand'],
    ]) {
      rules[`${side}-${region}`] = {
        ...tissue,
        name: `Injured ${side} ${label}`,
        description: 'Your attacks are weaker while this heals. Give it time to recover.',
        minimumHarm: 4,
        recoverySeconds: 1_200,
        movementFactor: 1,
        exertionFactor: 0.8,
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
