import { BASE_LOCAL_AVOIDANCE } from './skilled-execution.js';
import { namePhrase, type Named } from '@open-legend/language';
import type { RangedPolicy } from '../../ranged-policy.js';
import { BASE_RANGED_TEXT } from './ranged-counterplay.js';
import { BASE_ACTION_DEFAULTS } from './action-defaults.js';

export const BASE_RANGED_POLICY: RangedPolicy = {
  id: 'base:ranged-actions',
  version: 1,
  implementation: 'finite-shot',
  targetRule: 'living-actor',
  pointFire: true,
  localAvoidance: BASE_LOCAL_AVOIDANCE,
  conditionAdjustment: 'none',
  conditionAccuracyFactor: 0.85,
  windupSeconds: BASE_ACTION_DEFAULTS.shotSeconds,
  approachBuffer: 3.5,
  // Short ranged weapons must not demand a stance inside ordinary body/aim clearance.
  minimumApproachRange: 2,
  invalidTargetText: 'Choose a living permitted target.',
  unavailableText: 'the target or ranged tool is no longer available.',
  targetLabel: 'a living permitted target',
  actionLabel: BASE_RANGED_TEXT.shotName,
  activityLabel: BASE_RANGED_TEXT.shootingLabel,
  description: BASE_RANGED_TEXT.shotDescription,
  scope:
    'One finite projectile travels until contact or the end of its range; contact does not promise injury or death.',
  accuracyExplanation: 'Movement and solid cover determine projectile contact.',
};

/** Bundled-world intent and eligible methods, not a hunger-to-action policy.
 * docs/worlds/base/survival.md#embodied-survival-and-authored-start
 */
export const BASE_HUNTING = {
  label: 'Hunt',
  purpose: 'for meat',
  scope: 'One attack.',
  knownPrey: ['hare', 'deer', 'bird'] as readonly string[],
  methods: { melee: true, rangedWeapon: true, unarmed: true },
  unarmedTool: 'bare hands',
};

export function huntingDescription(
  species: string | undefined,
  method: keyof typeof BASE_HUNTING.methods,
  target: Named | string,
  tool?: Named | string,
): string | undefined {
  if (!species || !BASE_HUNTING.knownPrey.includes(species) || !BASE_HUNTING.methods[method])
    return;
  return formatHuntingDescription(target, tool);
}
/** Wording for an already selected hunting interpretation. Eligibility stays
 * with huntingDescription and the native selected-world discovery owner. */
export function formatHuntingDescription(target: Named | string, tool?: Named | string): string {
  return `${BASE_HUNTING.label} ${namePhrase(target)} with ${tool ? namePhrase(tool) : BASE_HUNTING.unarmedTool} ${BASE_HUNTING.purpose}. ${BASE_HUNTING.scope}`;
}
