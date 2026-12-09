import { z } from 'zod';
import {
  activityRequestDescriptors,
  appraisalPin,
  BASE_GUARD_CHOICE_COPY,
  decisionOfferDescription,
  formatObservedBodyHealth,
  itemOutputFamilies,
  knowledgePolicyInstructions,
  namedClockTimes,
  nativeCommandSupported,
  STIMULUS_POLICY,
  selectedAttentionPolicy,
  selectedActivityChoiceFormatter,
  selectedOccurrenceRules,
  selectedResponseExpressions,
  type WorldState,
} from '../packages/domain/src/index.js';
import {
  JUDGMENT_MAX_CHARACTERS,
  JUDGMENT_STATE_QUESTION_CHARACTERS,
} from '../packages/ai/src/index.js';
import {
  APPRAISAL_SOURCE_BINDINGS,
  authoredDecisionInstructions,
  authoredResponseSchema,
  boundReflectionJsonSchema,
  boundResponseSchema,
  COGNITION_VERSION,
  CONTEXT_BYTE_LIMIT,
  HARD_CONTEXT_LIMITS,
  REFLECTION_DOWNTIME,
  decisionAppraisalSchema,
  REFLECTION_WORKSPACE_GUIDANCE,
  REFLECTION_WORKSPACE_INSTRUCTIONS,
  responseInstructions,
} from '../apps/server/src/cognition-contracts.js';
import {
  COGNITION_PERMISSIONS,
  DEFAULT_MACROFOLD_MODEL,
  macrofoldModelParameters,
} from '../apps/server/src/macrofold-model.js';
import {
  attentionRequest,
  decisionActionAttentionRequest,
} from '../apps/server/src/attention-request.js';
import {
  formatCandidateDetails,
  formatCandidateTemporary,
} from '../apps/server/src/candidate-description.js';
import { ACTIVITY_COVERAGE } from '../apps/server/src/decision-activity-facts.js';
import { decisionPromptTextForCapabilities } from '../apps/server/src/decision-prompt-text.js';
import {
  SITUATION_QUERY_INSTRUCTIONS,
  situationResponseJsonSchema,
} from '../apps/server/src/decision-situation-query.js';
import {
  CONTEXT_ATTENTION_POLICY,
  CONTEXT_ATTENTION_THRESHOLD,
  decisionQuestions,
  LEVEL1_POLICY,
} from '../apps/server/src/jev-questions.js';
import { navigationInstructions } from '../apps/server/src/navigation-contracts.js';
import { INTAKE_LIMITS, NPC_INTAKE_SELECTION } from '../apps/server/src/thought-trigger.js';
import { RECORD_ACTOR_PATHS } from '../apps/server/src/world-record-schema.js';

// These build-time tokens are replaced by request-scoped aliases issued by
// the same native capture used for effects. No tokens are model-addressable.
const references = {
  entity: '@rgs:entity',
  action: '@rgs:action',
  knowledge: '@rgs:knowledge',
  identity: '@rgs:identity',
  physical: '@rgs:physical',
  attention: '@rgs:attention',
  retention: '@rgs:retention',
  goal: '@rgs:goal',
  condition: '@rgs:condition',
  visit: '@rgs:visit',
  activityAttempt: '@rgs:activity-attempt',
  activityFamily: '@rgs:activity-family',
};

function choiceText(world: WorldState) {
  const name = { name: '@name', nameForm: 'proper' as const };
  const description = (input: Parameters<typeof decisionOfferDescription>[0]) =>
    decisionOfferDescription(input).description;
  const activity = selectedActivityChoiceFormatter(world);
  return {
    activities: description({ kind: 'activities' }),
    inspection: description({ kind: 'inspection' }),
    continuation: [
      description({ kind: 'continuation', actionType: '@action', planPending: false }),
      description({ kind: 'continuation', planPending: true }),
      description({ kind: 'continuation', planPending: false }),
    ],
    follow: description({ kind: 'follow', target: name }),
    status: [
      description({ kind: 'status', label: '@label' }),
      description({ kind: 'status', label: '@label', targetName: '@name' }),
    ],
    approach: description({
      kind: 'approach',
      targetDescription: '@name',
      distance: '@distance',
      reach: 19759,
    }).replace('19759', '@reach'),
    probe: description({ kind: 'probe', direction: '@direction' }),
    guard: BASE_GUARD_CHOICE_COPY,
    strikes: Object.values(world.nativeStrikes ?? {}).map((definition) =>
      [false, true].map((hunting) =>
        description({ kind: 'natural-strike', target: name, definition, hunting }),
      ),
    ),
    probes: selectedOccurrenceRules(world).response.offers.probes.map((probe) => probe.direction),
    activations: world.statusEffectPolicy.definitions.map((entry) => entry.actions ?? null),
    activity: {
      camp: activity({ kind: 'camp-own' }),
      hands: activity({ kind: 'hands', label: '@label' }),
      person: activity({ kind: 'person', name }),
    },
    transitions: Object.fromEntries(
      (['continue', 'replace', 'interrupt', 'enqueue'] as const).map((transition) => [
        transition,
        formatCandidateDetails('', transition, true, undefined, undefined),
      ]),
    ),
    target: [false, true].map((withHealth) =>
      formatCandidateDetails('', 'continue', false, undefined, {
        description: '@name',
        health: withHealth ? '@health' : '',
        distance: 19759,
      }).replace('19759.0', '@distance'),
    ),
    temporary: [undefined, 19759].map((nextAt) =>
      formatCandidateTemporary('', { message: '@reason', nextAt }).replace('19759', '@next'),
    ),
    health: [
      formatObservedBodyHealth({ name: '@attr', value: 6543 } as Parameters<
        typeof formatObservedBodyHealth
      >[0]),
      formatObservedBodyHealth({ name: '@attr', value: 6543, max: 19759 } as Parameters<
        typeof formatObservedBodyHealth
      >[0]),
      formatObservedBodyHealth({ name: '@attr', value: 6543, max: 19759, min: 19757 } as Parameters<
        typeof formatObservedBodyHealth
      >[0]),
    ].map((text) =>
      text.replace('6543', '@value').replace('19757', '@min').replace('19759', '@max'),
    ),
  };
}

/** Export definitions and provider templates from the existing owners. The
 * release only stores trusted static data; it contains no actor or SQL cut. */
export function rustGameServerDecisionPolicy(world: WorldState) {
  const requests = activityRequestDescriptors(world);
  const namedTimes = namedClockTimes(world);
  const supported = selectedResponseExpressions(world, true);
  const unsupported = selectedResponseExpressions(world, false);
  const appraisalPolicies = (world.moduleManifest.appraisals?.definitions ?? []).flatMap(
    (entry, ordinal) =>
      entry.decision
        ? [
            {
              ordinal,
              pin: appraisalPin(entry),
              label: entry.label,
              value: entry.value,
              lifetime: entry.lifetime.kind,
            },
          ]
        : [],
  );
  const attention = selectedAttentionPolicy(world);
  const maxQueries = attention.scene.maximumQueries;
  const recallAlias = '@rgs:recall-candidate';
  const recallQuestion = attentionRequest({}, [[recallAlias, 'one optional candidate']]).questions[
    recallAlias
  ];
  if (recallQuestion?.type !== 'noul')
    throw new Error('The installed context-attention template is unavailable.');
  // The stand-alone host also accepts deterministic movement text.
  const actionCapabilities = {
    proposals: nativeCommandSupported(world, 'move') ? 'movement' : false,
  } as const;
  const schemas = [false, true].flatMap((speech) =>
    [false, true].map((expressions) => {
      const bound = boundResponseSchema(
        [references.entity],
        [references.action],
        {
          speech,
          expressions,
          expressionVerbs: expressions ? supported.expressionVerbs : [],
          ...actionCapabilities,
        },
        [references.knowledge],
        namedTimes,
        requests,
        appraisalPolicies.length ? decisionAppraisalSchema : undefined,
        [references.identity],
        [references.physical],
        {
          attention: [references.attention],
          retention: [references.retention],
          goals: [references.goal],
          conditions: [references.condition],
          visitCues: [references.visit],
          activityAttemptCues: [references.activityAttempt],
          activityFamilyCues: [references.activityFamily],
          // Schema projection uses the field's input shape. The retained
          // decision's actual coordinate frame owns conversion on admission.
          frame: {
            position: { x: 0, y: 0, z: 0 },
            axes: { right: { x: -1, z: 0 }, forward: { x: 0, z: 1 } },
            support: null,
          },
        },
      );
      return {
        speech,
        expressions,
        schema: situationResponseJsonSchema(bound, maxQueries),
      };
    }),
  );
  const maximum = world.cognitionPolicy.maxImmediateLevel;
  return {
    instructionsVersion: COGNITION_VERSION,
    responseInstructions: responseInstructions(actionCapabilities),
    authored: {
      ...authoredDecisionInstructions(),
      questions: decisionQuestions(false, 4, false, true, true),
      schema: z.toJSONSchema(
        authoredResponseSchema([references.entity], [references.action], [references.goal]),
        { target: 'draft-7' },
      ),
    },
    appraisalPolicies,
    appraisalSourceLimit: APPRAISAL_SOURCE_BINDINGS,
    reflection: {
      instructions: REFLECTION_WORKSPACE_INSTRUCTIONS,
      workspaceGuidance: REFLECTION_WORKSPACE_GUIDANCE,
      defaultModel: DEFAULT_MACROFOLD_MODEL,
      modelParameters: macrofoldModelParameters(undefined, 'medium'),
      ...REFLECTION_DOWNTIME,
      permissions: COGNITION_PERMISSIONS,
      schema: boundReflectionJsonSchema(
        [references.identity],
        [references.retention],
        [references.goal],
        [references.condition],
      ),
    },
    queryInstructions: SITUATION_QUERY_INSTRUCTIONS,
    contextBytes: CONTEXT_BYTE_LIMIT,
    text: decisionPromptTextForCapabilities(actionCapabilities),
    // The renderer lists stopping times only for proposal slots.
    namedTimes: [],
    outputFamilies: itemOutputFamilies(world),
    navigation: navigationInstructions(world, true),
    activityCoverage: ACTIVITY_COVERAGE,
    requests,
    knowledgeInstructions: world.knowledgePolicy
      ? knowledgePolicyInstructions(world.knowledgePolicy)
      : 'Knowledge is unavailable.',
    expressionGuidance: [unsupported.expressionGuidance, supported.expressionGuidance],
    questions: [false, true].flatMap((generation) =>
      [
        { addressed: false, speech: false },
        { addressed: false, speech: true },
        // A direct address and an independent physical cause can share a turn.
        // Keep the reply route and require normal action preparation.
        { addressed: true, speech: false },
        { addressed: true, speech: true },
      ].map(({ addressed, speech }) => ({
        addressed,
        speech,
        generation,
        questions: decisionQuestions(addressed, maximum, speech, generation),
      })),
    ),
    recallAttention: {
      policy: CONTEXT_ATTENTION_POLICY,
      question: recallQuestion,
    },
    recallThreshold: CONTEXT_ATTENTION_THRESHOLD,
    recentRecall: HARD_CONTEXT_LIMITS.memories,
    actionAttention: (['actions', 'choose-action'] as const).map((purpose) => {
      const request = decisionActionAttentionRequest(
        {},
        [{ id: 'bound', description: 'one offered action' }],
        purpose,
        world.cognitionPolicy.actionGuidance,
      );
      const state: Record<string, unknown> = request.state;
      const policy = state['attentionPolicy'];
      if (typeof policy !== 'string' || request.questions['bound']?.type !== 'noul')
        throw new Error('The installed action-attention template is unavailable.');
      return {
        policy,
        question: request.questions['bound'],
      };
    }),
    choiceThreshold: LEVEL1_POLICY.selectAt,
    judgmentCharacters: [JUDGMENT_MAX_CHARACTERS, JUDGMENT_STATE_QUESTION_CHARACTERS],
    references,
    schemas,
    choices: choiceText(world),
    scheduling: {
      ...INTAKE_LIMITS,
      selection: NPC_INTAKE_SELECTION,
      actorPaths: Object.fromEntries(RECORD_ACTOR_PATHS),
      stimuli: STIMULUS_POLICY,
      policyRevision: world.cognitionPolicy.revision,
      bodyPolicyPin: world.moduleManifest.bodyPolicyPin,
      discovery: attention.semantic.discovery,
      idleDiscoverySeconds: attention.semantic.npcIdleDiscoverySeconds,
      preparedResponses: world.cognitionPolicy.preparedResponses,
    },
  };
}
