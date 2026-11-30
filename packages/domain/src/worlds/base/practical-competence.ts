import type { AttributeDefinition } from '../../world-modules.js';
import { canonicalJson, contentLabel } from '../../events.js';
import { BASE_RECIPE_FAMILIES } from './recipe-families.js';
import { BASE_ACTION_DEFAULTS } from './action-defaults.js';
import { BASE_PROJECTILE_CONTACT_WARNING } from './ranged-counterplay.js';

function practiceFamily(id: string) {
  const family = BASE_RECIPE_FAMILIES.find((entry) => entry.definition.id === id)!.definition;
  return { id, version: family.version, digest: contentLabel(canonicalJson(family)) };
}

export const SLING_HANDLING: AttributeDefinition = {
  id: 'wilderness:sling-handling',
  version: 1,
  implementation: 'finite-practice-v1',
  name: 'Sling handling',
  disclosure: 'owner',
  presentation: { icon: 'meter.energy', color: 'meter.energy' },
  schema: { kind: 'number', min: 0, max: 1, initial: 0, unit: 'rank' },
  meaning:
    'Beginners can already hunt. Actual released sling shots, including misses, improve handling once; a willing practiced coach can reduce the remaining practice. This grants no recipe, personality trait or guaranteed hit.',
  practice: {
    presentation: {
      ranks: ['Beginner', 'Practiced'],
      unavailableRank: 'unavailable',
      effect:
        '{missReductionPercent}% reduction of the tool-related miss chance; later shots only.',
      progress: '{releases}/{independentRequired} real releases; Completed coaching: {coached}',
      authoredStarting: 'Practiced starting competence was explicitly authored.',
      evidenceHeading: 'Supporting releases',
      evidenceItem: 'Release {number}: {description}',
      evidenceFallback:
        'Retained released-shot evidence; inspect the recorded action for its historical details.',
      laneOutOfReach: 'The practice target is outside a clear firing range. No shot was released.',
      laneBlocked: 'The firing lane is blocked. No shot was released.',
      laneUnsafe: 'The firing lane is not safely clear. No shot was released.',
      practiceDescription: `{label} at {target}. {tool} {windupSeconds} game seconds of preparation after approach; one real projectile is consumed only on release. {chance}{scope} No automatic next shot. The firing lane must remain safely clear; stopping before release spends no projectile and earns no practice. ${BASE_PROJECTILE_CONTACT_WARNING}`,
      practiceActivityLabel: 'Practicing a shot',
      selectedTool: 'Tool: {toolName}.',
      missingTool: 'Select a compatible tool and ammunition first.',
      targetChance: 'Sling handling: {accuracyPercent}%. The target does not dodge. ',
    },
    coaching: {
      eligibility: { communication: 'spoken', manualWork: true },
      coachedReleases: 3,
      feedbackSeconds: 30,
      communicationRange: BASE_ACTION_DEFAULTS.interactionRadius,
      label: 'Give/receive sling coaching',
      presentation: {
        requestLabel: 'Ask {target} for {skill} coaching',
        requestDescription:
          'Ask {target} to observe one actual release and, if both later choose, give guided feedback. They may decline or lack the applicable competence. {scope} Completed help does not stack or disclose a private recipe.',
        acceptLabel: 'Agree to observe {target}',
        acceptDescription:
          "Choose to observe {target}'s next eligible release for {skill} coaching. Speaking agreement alone does not start observation; choose this action if willing. This promises no future shot or feedback and does not transfer a recipe. I can decline or later withdraw.",
        declineLabel: 'Decline coaching {target}',
        declineDescription:
          "Decline {target}'s request. They keep their independent practice route; nothing is taught or transferred.",
        feedbackDescription:
          'Choose {feedbackSeconds} game seconds of guided feedback with {target} about the shot actually observed in this episode. Speaking advice alone does not complete feedback; both must choose this activity and remain able to communicate. {guidance} A completed episode helps once; it grants no recipe or personality trait.',
        withdrawLabel: 'Withdraw from this coaching episode',
        withdrawDescription:
          'End this unfinished episode now. Actual released shots remain; incomplete feedback earns no coaching benefit.',
        unavailable:
          'This coaching episode is unavailable. Actual releases still count independently.',
        observationRequired:
          'Feedback requires a shot actually observed during this agreed episode, and each person must choose feedback once.',
        requestResult: 'Requested one coaching episode. The other person can accept or decline.',
        requestEventSuffix:
          ' for {skill} coaching. Agreement does not choose any future shot or feedback.',
        acceptResult: 'Agreed to observe. The learner still chooses each real shot.',
        acceptEventSuffix: '. Both still choose feedback after an actual observed shot.',
        endResult: 'Coaching ended without completed feedback; actual shots remain.',
        observedEvent:
          'The agreed coach observed a released shot and its visible result. Each person can now choose the guided feedback activity.',
        completeResult:
          '{guidance} Completed coaching is retained once. {remaining} further real releases remain for the coached route.',
        cancelResult: 'Feedback ended without completion. Actual shots remain.',
        endedEvent:
          'The coaching episode {reason}. No completed lesson was credited; actual shots remain.',
      },
    },
    family: practiceFamily('base:swing'),
    independentReleases: 6,
    missReduction: 0.25,
    windupSeconds: BASE_ACTION_DEFAULTS.shotSeconds,
    laneMargin: 0.25,
    practiceLabel: 'Practice one sling shot',
    scope:
      'Supported sling mechanisms only; hunting and inert-target releases can mix. Six real releases, or three and one completed coaching episode. Bows, watching and recipe teaching do not count.',
    guidance:
      'Use the sling with compatible ammunition and a clear target in range. Hits and misses both provide practice; handling improves future aim steadiness, not damage or range.',
    improvedText:
      'Practiced with slings. Your shots are harder to dodge. Ammunition, range, damage, moving bodies and solid cover still apply; a hit is never guaranteed.',
  },
};
export const SLING_TARGET = {
  id: 'sling-practice-target',
  name: 'Inert sling practice target',
  description:
    'A reusable nonliving mark for one chosen sling shot at a time. Use a clear firing lane; each released hit or miss spends one real projectile. No damage, loot or ammunition recovery.',
  attributeId: SLING_HANDLING.id,
  position: { x: 15, y: 0, z: 16 },
};

export const BOW_HANDLING: AttributeDefinition = {
  id: 'wilderness:bow-handling',
  version: 1,
  implementation: 'finite-practice-v1',
  name: 'Bow handling',
  disclosure: 'owner',
  presentation: { icon: 'meter.energy', color: 'meter.energy' },
  schema: { kind: 'number', min: 0, max: 1, initial: 0, unit: 'rank' },
  meaning: 'Practiced archers shoot with less spread. Hunting and target practice both count.',
  practice: {
    family: practiceFamily('base:flex'),
    independentReleases: 6,
    spread: {
      quickRadiusDegrees: [2, 1.25],
      settledRadiusDegrees: [0.65, 0.4],
      settlingSeconds: 36,
      excellentFactor: 0.85,
      poorFactor: 1.2,
    },
    windupSeconds: BASE_ACTION_DEFAULTS.shotSeconds,
    laneMargin: 0.25,
    practiceLabel: 'Practice one bow shot',
    scope:
      'Six bow releases, including misses, improve later shots. Practice and hunting both count.',
    guidance: 'Use a bow and an arrow. Take time after the bow is ready to steady your aim.',
    improvedText:
      'Your bow shots now group more tightly, whether you shoot quickly or take time to aim.',
    presentation: {
      ranks: ['Beginner', 'Practiced'],
      unavailableRank: 'unavailable',
      effect: 'Less spread on quick and settled bow shots.',
      progress: '{releases}/{independentRequired} bow releases',
      authoredStarting: 'Started with practiced bow handling.',
      evidenceHeading: 'Practice releases',
      evidenceItem: 'Release {number} — {description}',
      evidenceFallback: 'The release is recorded. Its activity details are unavailable.',
      laneOutOfReach: 'The practice mark is outside a clear firing range.',
      laneBlocked: 'Something blocks the shot to the practice mark.',
      laneUnsafe: 'Someone is too close to the line of fire.',
      practiceDescription:
        '{label} at {target}. {tool} Prepare for {windupSeconds} game seconds once in range. A release uses one arrow. Wait until the firing lane is clear. {scope} ' +
        BASE_PROJECTILE_CONTACT_WARNING,
      practiceActivityLabel: 'Practicing a bow shot',
      selectedTool: 'Using {toolName}.',
      missingTool: 'Choose a bow and compatible arrows.',
    },
  },
};

export const BOW_TARGET = {
  id: 'bow-practice-target',
  name: 'Bow practice mark',
  description: 'An inert mark for bow practice. Keep the firing lane clear before releasing.',
  attributeId: BOW_HANDLING.id,
  position: { x: 13, y: 0, z: 19 },
};

export const BASE_PRACTICE_COMMAND_DESCRIPTIONS = {
  'practice-shot':
    'Choose one shot at an inert practice mark with its matching weapon. The shot consumes one projectile. Each weapon skill lists which releases and lessons count.',
  coaching:
    'Request, accept, decline or withdraw from sling coaching. A practiced coach must actually observe a release; both separately choose and complete feedback. This shares no recipe and never forces another person to agree.',
};
