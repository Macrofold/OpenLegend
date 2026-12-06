import { captureActorFrame } from './action-capabilities.js';
import { temporalReadSourceRevoked } from './temporal-read-context.js';
import { recordObservationSupport, recordSnapshotSupport } from './experience.js';
import { attentionCandidates } from './attention.js';
import {
  constructionPermissionBatch,
  absorbConstructionPermissionBatch,
  finishConstructionPermissionBatch,
  type NativeExecutionPermissions,
} from './construction-permissions.js';
import {
  currentBodyObservation,
  evidenceCutEligible,
  type ObservationContribution,
  type CapturedCurrentFacet,
} from './perception-evidence.js';
import {
  acknowledgeAttention,
  setAttentionFocus,
  type AttentionPresentation,
} from './attention.js';
import { rememberInterpretation, reinforceExperience } from './experience.js';
import {
  retainedTemporalReceipt,
  retainCapturedTemporalSupport,
  temporalReceiptSource,
  temporalFacetEligible,
  type TemporalReceiptLocator,
  type TemporalReceipt,
  type TemporalValue,
} from './temporal-evidence.js';
import { selectedTemporalPolicy, selectedOccurrenceRules } from './world-composition.js';
import { entityGet, entityHas, entityOwn } from './entity-collection.js';
import { changeAppraisal, type AppraisalChange, type AppraisalBindings } from './appraisals.js';
import { accessiblePossession } from './object-access.js';
import { subjectNarration, person } from './narration.js';
import { namePhrase } from '@open-legend/language';
import { commitExpression } from './expressions.js';
import { installedActionMeaning } from './activity-hosts.js';
import { activelyParticipates } from './participation-state.js';
import {
  actionTargetsCurrent,
  type ActionTarget,
  type ActionTargetEpisodes,
} from './action-targets.js';
import {
  editKnowledge,
  knowledgeDocument,
  type KnowledgeEdit,
  type ObserverSubject,
} from './knowledge.js';
import {
  assignSubjectName,
  canAddressRememberedSubject,
  observerIndividual,
  canRememberSubject,
  rememberSubject,
  type GivenNameEdit,
} from './worlds/base/knowledge.js';
import { capabilityBlocked } from './status-capabilities.js';
import {
  bindActionInvocation,
  validActionFulfillment,
  validIntentSlotShape,
  validIntentSlots,
  type ActionResolution,
  type IntentSlots,
  type ActionInvocation,
  type ActionFulfillment,
  choiceWorkCurrent,
  type ActionChoice,
} from './action-capabilities.js';
import { discardSuspended, proposeActionRevision, activityCommandSyntax } from './agency.js';
import { isSpeechVolume, type SpeechVolume } from './acoustics.js';
import { isSpeechTargetRole, type SpeechTargetRole } from './speech.js';
import { hasMemory } from './living.js';
import {
  resolveAttempt,
  deferAttempt,
  arrangePlan,
  cancelPlan,
  changeGoal,
  type GoalChange,
  type GoalTimingInput,
  type ObservedGoalCueRequest,
  validGoalDetailsEdit,
  validGoalTimingInput,
  type PlannedCommand,
  isActivityCommand,
} from './agency.js';
import { getOwn, isSafeRecordId } from './records.js';
import { current, isDraft } from 'immer';
import {
  appendSnapshot,
  appendedEventCount,
  beginCommandBatch,
  cloneValue,
  draftWorld,
} from './draft.js';
import { executeCommand, prepareNativeChoice } from './kernel.js';
import { appendMemory, canonicalJson, contentLabel, emit, finish, outcome } from './events.js';
import { seesEntity } from './perception.js';
import type { Command, Outcome, Transition, WorldState } from './types.js';
import type { ActivityNode, ActivityPredicate } from './action-experience.js';
import { resolveSemanticCause } from './semantic-opportunities.js';
import { RESPONSE_LIMITS, RESPONSE_RECEIPT_LIMIT } from './response-settings.js';
export {
  RESPONSE_LIMITS,
  RESPONSE_RECEIPT_LIMIT,
  COMMAND_CHOICE_PREPARATION_ID,
} from './response-settings.js';

export interface SituationProposalBinding {
  /** Trusted server-captured native conditions, never supplied by model output. */
  semanticCauses?: readonly {
    key: string;
    qualitativeRevision: string;
    severity: number;
    generation: number;
  }[];
  privacyRevision: number;
  attentionReferences: Record<string, string>;
  retentionReferences: Record<string, TemporalReceiptLocator>;
  /** Exact already selected cold bodies; the server fences membership after awaits. */
  receiptDetails?: Record<string, { receipt: TemporalReceipt; values: TemporalValue[] }>;
  observationReferences?: Record<string, ObservationContribution>;
  currentReferences?: Record<string, CapturedCurrentFacet>;
  presented?: readonly AttentionPresentation[];
}

export interface ResponseOperation {
  observe?: { subjects: string[] };
  remember?: { sources: string[]; text: string };
  appraise?: AppraisalChange;
  note?: Omit<KnowledgeEdit, 'subjectId'> & { subjectId: string | null };
  name?: GivenNameEdit;
  localId: string;
  requiresAccepted: string[];
  talk?: {
    text: string;
    addresseeEntityId: string | null;
    /** Server-derived from the selected permitted reference, never model authority. */
    addresseeRole?: SpeechTargetRole;
    volume: SpeechVolume;
    selfIntroduction?: string | null;
  };
  act?: {
    kind: 'known' | 'expression' | 'proposal' | 'invoke';
    invocation?: ActionInvocation | null;
    /** Proposal-only exact references; see unmetSlots for the admission check. */
    slots?: IntentSlots | null;
    actionId: string | null;
    verb: string | null;
    targetEntityId: string | null;
    description: string | null;
    mode: 'enqueue' | 'replace' | 'interrupt';
  };
  think?: {
    text: string;
    aboutEntityIds: string[];
    reviewAfterSeconds?: number | null;
    reviewEverySeconds?: number | null;
    observedCue?: ObservedGoalCueRequest | null;
    timing?: GoalTimingInput | null;
    skipReview?: boolean | null;
  };
  goal?: GoalChange;
  plan?: {
    mode: 'enqueue' | 'replace' | 'interrupt' | 'cancel';
    expectedRevision: number;
    goalId: string | null;
    steps: {
      actionId: string | null;
      itemFromStep: number | null;
      useItemAs: 'equip' | 'eat' | null;
      reasons?: { goalIds: string[]; independent: boolean } | null;
    }[];
  };
}
export interface ActorResponse {
  operations: ResponseOperation[];
}
export interface AttemptBinding {
  /** Only resolved request-local operations carry these pins; offered descriptions are not authority. */
  operationId?: string;
  manifestRevision?: number;
  targetEpisodes?: ActionTargetEpisodes;
  fulfillment?: ActionFulfillment;
  /** A recognized request that cannot bind; commands are empty. */
  resolution?: ActionResolution;
  /** Retain the unresolved intent (paid interpretation failed); free typed refusals are
   * restated on resubmission and occupy no pending slot. */
  keep?: boolean;
  description: string;
  commands: Command[];
}

export interface ResponseReceipt {
  digest: string;
  components: Record<string, Outcome>;
  outcome: Outcome;
}
export function validResponseEnvelope(value: ActorResponse): boolean {
  if (
    !value ||
    typeof value !== 'object' ||
    Object.keys(value).join() !== 'operations' ||
    !Array.isArray(value.operations) ||
    value.operations.length > RESPONSE_LIMITS.operations
  )
    return false;
  if (new TextEncoder().encode(JSON.stringify(value)).length > RESPONSE_LIMITS.bytes) return false;
  const ids = new Set<string>();
  const fields = [
    'talk',
    'act',
    'think',
    'goal',
    'plan',
    'note',
    'name',
    'appraise',
    'observe',
    'remember',
  ] as const;
  for (const op of value.operations) {
    if (
      !op ||
      Object.keys(op).length !== 3 ||
      !Object.hasOwn(op, 'localId') ||
      !Object.hasOwn(op, 'requiresAccepted') ||
      typeof op.localId !== 'string' ||
      !/^[a-z][a-z0-9_]{0,23}$/.test(op.localId) ||
      !isSafeRecordId(op.localId) ||
      ids.has(op.localId) ||
      !Array.isArray(op.requiresAccepted) ||
      op.requiresAccepted.length > 16 ||
      new Set(op.requiresAccepted).size !== op.requiresAccepted.length ||
      op.requiresAccepted.some((id) => !ids.has(id))
    )
      return false;
    const field = fields.find((key) => Object.hasOwn(op, key));
    const payload = field && op[field];
    if (!payload || typeof payload !== 'object' || Array.isArray(payload)) return false;
    const record = (value: unknown, keys: string[]) =>
      !!value &&
      typeof value === 'object' &&
      !Array.isArray(value) &&
      Object.keys(value).length === keys.length &&
      keys.every((key) => Object.hasOwn(value, key));
    const text = (value: unknown) => typeof value === 'string';
    const nullableText = (value: unknown) => value === null || text(value);
    const strings = (value: unknown) => Array.isArray(value) && value.every(text);
    const observedCue = (cue: ObservedGoalCueRequest | null | undefined) => {
      if (cue == null) return true;
      if (typeof cue.repeat !== 'boolean') return false;
      switch (cue.kind) {
        case 'next-encounter':
          return record(cue, ['kind', 'subjectId', 'repeat']) && text(cue.subjectId);
        case 'condition-change':
          return record(cue, ['kind', 'conditionId', 'repeat']) && text(cue.conditionId);
        case 'next-visit':
          return record(cue, ['kind', 'placeId', 'repeat']) && text(cue.placeId);
        case 'activity-result':
          return 'attemptId' in cue
            ? record(cue, ['kind', 'attemptId', 'repeat']) && isSafeRecordId(cue.attemptId)
            : record(cue, ['kind', 'activityId', 'repeat']) && isSafeRecordId(cue.activityId);
      }
      return false;
    };
    if (
      op.talk &&
      (!record(op.talk, [
        'text',
        'addresseeEntityId',
        'volume',
        ...(op.talk.selfIntroduction !== undefined ? ['selfIntroduction'] : []),
        ...(op.talk.addresseeRole !== undefined ? ['addresseeRole'] : []),
      ]) ||
        (op.talk.addresseeRole !== undefined &&
          (op.talk.addresseeEntityId === null || !isSpeechTargetRole(op.talk.addresseeRole))) ||
        !isSpeechVolume(op.talk.volume) ||
        !text(op.talk.text) ||
        !nullableText(op.talk.addresseeEntityId) ||
        (op.talk.selfIntroduction !== undefined && !nullableText(op.talk.selfIntroduction)))
    )
      return false;
    if (
      op.think &&
      (!record(op.think, [
        'text',
        'aboutEntityIds',
        ...(op.think.reviewAfterSeconds !== undefined ? ['reviewAfterSeconds'] : []),
        ...(op.think.reviewEverySeconds !== undefined ? ['reviewEverySeconds'] : []),
        ...(op.think.observedCue !== undefined ? ['observedCue'] : []),
        ...(op.think.timing !== undefined ? ['timing'] : []),
        ...(op.think.skipReview !== undefined ? ['skipReview'] : []),
      ]) ||
        !text(op.think.text) ||
        !strings(op.think.aboutEntityIds) ||
        [op.think.reviewAfterSeconds, op.think.reviewEverySeconds].some(
          (seconds) => seconds != null && (!Number.isFinite(seconds) || seconds < 1),
        ) ||
        (op.think.reviewEverySeconds != null && op.think.reviewAfterSeconds == null) ||
        !observedCue(op.think.observedCue) ||
        (op.think.timing != null && !validGoalTimingInput(op.think.timing)) ||
        (op.think.skipReview != null && typeof op.think.skipReview !== 'boolean'))
    )
      return false;
    if (
      op.act &&
      (!record(op.act, [
        'kind',
        'actionId',
        'verb',
        'targetEntityId',
        'description',
        'mode',
        ...(op.act.invocation !== undefined ? ['invocation'] : []),
        ...(op.act.slots !== undefined ? ['slots'] : []),
      ]) ||
        !['known', 'expression', 'proposal', 'invoke'].includes(op.act.kind) ||
        !(op.act.slots == null || validIntentSlotShape(op.act.slots)) ||
        !['enqueue', 'replace', 'interrupt'].includes(op.act.mode) ||
        ![op.act.actionId, op.act.verb, op.act.targetEntityId, op.act.description].every(
          nullableText,
        ))
    )
      return false;
    if (
      op.goal &&
      (!record(op.goal, [
        'operation',
        'goalId',
        'expectedRevision',
        'objective',
        ...(op.goal.parentId !== undefined ? ['parentId'] : []),
        ...(op.goal.reviewAfterSeconds !== undefined ? ['reviewAfterSeconds'] : []),
        ...(op.goal.reviewEverySeconds !== undefined ? ['reviewEverySeconds'] : []),

        ...(op.goal.basis !== undefined ? ['basis'] : []),
        ...(op.goal.details !== undefined ? ['details'] : []),
        ...(op.goal.observedCue !== undefined ? ['observedCue'] : []),
        ...(op.goal.timing !== undefined ? ['timing'] : []),
        ...(op.goal.skipReview !== undefined ? ['skipReview'] : []),
        ...(op.goal.fromThought !== undefined ? ['fromThought'] : []),
      ]) ||
        !(op.goal.basis == null || typeof op.goal.basis === 'string') ||
        !(op.goal.details === undefined || validGoalDetailsEdit(op.goal.details)) ||
        !observedCue(op.goal.observedCue) ||
        (op.goal.timing != null && !validGoalTimingInput(op.goal.timing)) ||
        (op.goal.skipReview != null && typeof op.goal.skipReview !== 'boolean') ||
        (op.goal.fromThought != null && !isSafeRecordId(op.goal.fromThought)) ||
        !(
          op.goal.reviewAfterSeconds == null ||
          (Number.isFinite(op.goal.reviewAfterSeconds) && op.goal.reviewAfterSeconds > 0)
        ) ||
        !(
          op.goal.reviewEverySeconds == null ||
          (Number.isFinite(op.goal.reviewEverySeconds) && op.goal.reviewEverySeconds > 0)
        ) ||
        !['create', 'revise', 'pause', 'resume', 'complete', 'abandon'].includes(
          op.goal.operation,
        ) ||
        ![op.goal.goalId, op.goal.objective].every(nullableText) ||
        !(op.goal.parentId === undefined || nullableText(op.goal.parentId)) ||
        !(
          op.goal.expectedRevision === null ||
          (Number.isSafeInteger(op.goal.expectedRevision) && op.goal.expectedRevision >= 0)
        ))
    )
      return false;
    if (
      op.plan &&
      (!record(op.plan, ['mode', 'expectedRevision', 'goalId', 'steps']) ||
        !['enqueue', 'replace', 'interrupt', 'cancel'].includes(op.plan.mode) ||
        !Number.isSafeInteger(op.plan.expectedRevision) ||
        op.plan.expectedRevision < 0 ||
        !nullableText(op.plan.goalId) ||
        !Array.isArray(op.plan.steps) ||
        op.plan.steps.length > 8 ||
        op.plan.steps.some(
          (step, index) =>
            !record(step, [
              'actionId',
              'itemFromStep',
              'useItemAs',
              ...(step.reasons !== undefined ? ['reasons'] : []),
            ]) ||
            (step.reasons != null &&
              (!record(step.reasons, ['goalIds', 'independent']) ||
                !strings(step.reasons.goalIds) ||
                typeof step.reasons.independent !== 'boolean')) ||
            (step.actionId !== null
              ? typeof step.actionId !== 'string' ||
                step.itemFromStep !== null ||
                step.useItemAs !== null
              : !Number.isSafeInteger(step.itemFromStep) ||
                step.itemFromStep! < 0 ||
                step.itemFromStep! >= index ||
                !['equip', 'eat'].includes(step.useItemAs!)),
        ))
    )
      return false;
    if (
      op.note &&
      (!record(op.note, ['subjectId', 'expectedRevision', 'text']) ||
        !nullableText(op.note.subjectId) ||
        !text(op.note.text) ||
        !Number.isSafeInteger(op.note.expectedRevision))
    )
      return false;
    if (
      op.name &&
      (!record(op.name, ['subjectId', 'expectedRevision', 'givenName']) ||
        !text(op.name.subjectId) ||
        !text(op.name.givenName) ||
        !Number.isSafeInteger(op.name.expectedRevision))
    )
      return false;
    if (
      op.observe &&
      (!record(op.observe, ['subjects']) ||
        !strings(op.observe.subjects) ||
        op.observe.subjects.length > 32 ||
        new Set(op.observe.subjects).size !== op.observe.subjects.length)
    )
      return false;
    if (
      op.remember &&
      (!record(op.remember, ['sources', 'text']) ||
        !strings(op.remember.sources) ||
        !op.remember.sources.length ||
        op.remember.sources.length > 8 ||
        !text(op.remember.text) ||
        !op.remember.text.trim() ||
        op.remember.text.length > 1200)
    )
      return false;
    ids.add(op.localId);
  }
  return true;
}
/** Only the next selected action must be possible now. Later steps may depend on
 * earlier equipment or typed outputs; their native owner rechecks when they start.
 * docs/projects/parallel-batch-01-playable-week-tech-design.md#admission-before-execution
 */
function admitPlan(...args: Parameters<typeof arrangePlan>): Outcome {
  const [world, , , commands, mode] = args;
  const first = commands[0];
  if (first && !('itemFromStep' in first)) {
    const prepared = prepareNativeChoice(world, first.actorId, first, mode);
    const available = 'ok' in prepared ? prepared : prepared.outcome;
    if (!available.ok) return available;
  }
  return arrangePlan(...args);
}

/** Stopping conditions of a composition, counting a follow's deadline as a time condition. */
function activityConditions(node: ActivityNode): ActivityPredicate[] {
  if (node.kind === 'invoke') {
    const until = node.command === 'follow' ? node.args['until'] : undefined;
    return until && 'literal' in until && typeof until.literal === 'number'
      ? [{ test: 'time', at: until.literal }]
      : [];
  }
  if (node.kind === 'sequence') return node.children.flatMap(activityConditions);
  if (node.kind === 'branch')
    return [
      node.when,
      ...activityConditions(node.yes),
      ...(node.no ? activityConditions(node.no) : []),
    ];
  if (node.kind === 'repeat') return [node.until, ...activityConditions(node.body)];
  return [node.until];
}

/** Names the requested details a bound native result would not keep. Methods have no
 * native enforcement yet, so a requested method is always reported as not kept.
 * docs/action-capabilities.md#preserve-the-consequential-slots
 */
export function unmetSlots(
  world: WorldState,
  commands: readonly Command[],
  slots?: IntentSlots | null,
): string[] {
  if (!slots) return [];
  const field = (command: Command, key: string): unknown =>
    Object.getOwnPropertyDescriptor(command, key)?.value;
  // A composition keeps a reference through its bindings and control through its conditions.
  const composed = commands.flatMap((c) => (c.type === 'compose' ? [c] : []));
  const bound = new Set(composed.flatMap((c) => Object.values(c.bindings)));
  const conditions = composed.flatMap((c) => activityConditions(c.root));
  const uses = (id: string, keys: string[]) =>
    bound.has(id) || commands.some((command) => keys.some((key) => field(command, key) === id));
  const unmet: string[] = [];
  if (slots.itemId && !uses(slots.itemId, ['itemId'])) unmet.push('the requested item');
  // Which fields name a tool, and which families handle one unit per command, are facts the
  // world declares about its families (worlds/base/actions.ts), not engine knowledge.
  if (
    slots.instrumentId &&
    !bound.has(slots.instrumentId) &&
    !commands.some((c) =>
      (
        installedActionMeaning(world, c.type)?.toolFields ?? (c.type === 'equip' ? ['itemId'] : [])
      ).some((key) => field(c, key) === slots.instrumentId),
    )
  )
    unmet.push('the requested tool');
  if (slots.recipientId && !uses(slots.recipientId, ['targetId']))
    unmet.push('the requested recipient');
  if (
    slots.quantity !== null &&
    !(slots.quantityMode === 'exact'
      ? commands.some((command) => field(command, 'quantity') === slots.quantity) ||
        commands.filter(
          (c) => installedActionMeaning(world, c.type)?.unitPerCommand || c.type === 'eat',
        ).length === slots.quantity
      : conditions.some((p) => p.test === 'holding' && p.quantity === slots.quantity))
  )
    unmet.push('the requested amount');
  if (
    slots.until &&
    !conditions.some((p) => p.test === 'time') &&
    !commands.some((command) => command.type === 'follow' && command.until !== undefined)
  )
    unmet.push(`the requested stopping time (${slots.until})`);
  if (slots.method) unmet.push(`the requested method (${slots.method})`);
  return unmet;
}

/** One saved transition, independent component outcomes, no generated effects. */
/** An admitted finite input retains its dated evidence after ordinary expiry.
 * Explicit correction/forgetting remains authoritative for each selected fact. */
export function situationReceiptDetailsCurrent(
  world: WorldState,
  details: SituationProposalBinding['receiptDetails'],
): boolean {
  return Object.values(details ?? {}).every(
    ({ receipt, values }) =>
      receipt.at <= world.simTime &&
      receipt.facets.length === values.length &&
      !temporalReadSourceRevoked(world, receipt.actorId, receipt.id) &&
      receipt.sourceIds.every((id) => !temporalReadSourceRevoked(world, receipt.actorId, id)) &&
      receipt.facets.every((facet, at) =>
        temporalFacetEligible(world, receipt.actorId, facet, values[at]!),
      ),
  );
}

export function commitActorResponse(
  input: WorldState,
  id: string,
  actorId: string,
  response: ActorResponse,
  actions: Record<string, ActionChoice>,
  entityIds: string[],
  expectedPlan: number,
  attemptBindings: AttemptBinding[] = [],
  expectedEncounters?: Record<string, string>,
  evidenceIds: string[] = [],
  knowledgeReferences: Record<string, ObserverSubject> = {},
  appraisalBindings?: AppraisalBindings,
  identityReferences: Record<string, ObserverSubject> = {},
  entityLeases: Record<string, string> = {},
  situationBinding?: SituationProposalBinding,
  permissions: NativeExecutionPermissions = {},
  capturedActorFrame?: string,
): Transition {
  const reject = (message: string): Transition => ({
    world: input,
    events: [],
    outcome: outcome(false, 'response-rejected', message),
  });
  const unavailable = (message: string): Transition => ({
    world: input,
    events: [],
    outcome: outcome(false, 'actor-unavailable', message),
  });
  if (!isSafeRecordId(id) || id.length > 100 || !validResponseEnvelope(response))
    return reject('Malformed decision envelope, aliases, dependencies or aggregate limits.');
  const digest = canonicalJson({
    ...(capturedActorFrame !== undefined ? { capturedActorFrame } : {}),
    actorId,
    response,
    actions,
    entityIds,
    expectedPlan,
    attemptBindings,
    expectedEncounters,
    evidenceIds,
    knowledgeReferences,
    identityReferences,
    entityLeases,
    ...(situationBinding
      ? {
          situationBinding: {
            privacyRevision: situationBinding.privacyRevision,
            attentionReferences: situationBinding.attentionReferences,
            retentionReferences: situationBinding.retentionReferences,
            observationReferences: Object.fromEntries(
              Object.entries(situationBinding.observationReferences ?? {}).map(
                ([key, observation]) => [key, [observation.id, observation.revision]],
              ),
            ),
            currentReferences: Object.fromEntries(
              Object.entries(situationBinding.currentReferences ?? {}).map(([key, snapshot]) => [
                key,
                [
                  snapshot.confirmation,
                  snapshot.valueMeasuredFrom,
                  snapshot.valueMeasuredThrough,
                  snapshot.valueAcquiredAt,
                  snapshot.value,
                ],
              ]),
            ),
            presented: situationBinding.presented,
            semanticCauses: situationBinding.semanticCauses,
          },
        }
      : {}),
    ...(appraisalBindings ? { appraisalBindings } : {}),
  });
  const prior = getOwn(input.responseReceipts ?? {}, id);
  if (prior) {
    return prior.digest === digest
      ? {
          world: input,
          events: [],
          outcome: { ...prior.outcome, code: 'duplicate' },
        }
      : reject('Response identity was reused with different content.');
  }
  const actor = entityOwn(input.entities, actorId);
  // Paused commits wait for resume at the paid-work boundary rather than turning
  // an admitted response into a failure. See docs/architecture.md#paid-work-absence-and-recovery.
  if (input.paused)
    return {
      world: input,
      events: [],
      outcome: outcome(false, 'paused', 'The response is waiting for the world to resume.'),
    };
  if (!actor?.actor) return unavailable('The person is no longer available.');
  if (!activelyParticipates(actor)) return unavailable('The person is not participating.');
  if (!actor.actor.alive)
    return unavailable(
      `${namePhrase(actor, 'definite', { capitalize: true })} is dead and cannot respond.`,
    );
  if (actor.actor.incapacitated)
    return unavailable(
      `${namePhrase(actor, 'definite', { capitalize: true })} is incapacitated and cannot respond.`,
    );
  // A speech-only restriction must not suppress nonverbal decisions. Preserve the
  // existing fully restricted response gate; native speech/action owners check each call.
  // docs/architecture.md#reviewed-action-binding-and-approval-boundaries
  if (capabilityBlocked(input, actor, 'speech') && capabilityBlocked(input, actor, 'actions'))
    return unavailable(
      `${namePhrase(actor, 'definite', { capitalize: true })} cannot respond in their current state.`,
    );
  if (
    situationBinding &&
    (situationBinding.privacyRevision !== (input.experience?.privacyRevisions?.[actorId] ?? 0) ||
      !situationReceiptDetailsCurrent(input, situationBinding.receiptDetails))
  )
    return reject('The supplied observations changed or expired before this response.');
  const permitted = new Set(entityIds);
  const targetEpisodes =
    expectedEncounters &&
    Object.fromEntries(
      entityIds.map((targetId) => [targetId, expectedEncounters[targetId] ?? null]),
    );
  let world = draftWorld(input, { materializeNativeEntities: [actorId] });
  // Each command keeps its isolated refusal boundary; only this response publishes.
  // Forks also preserve rollback of a replacement whose later start is refused.
  // docs/projects/attention-and-scenes-runtime-design.md#51-immutable-publication
  beginCommandBatch(world);
  let admittedEvidenceIds = evidenceIds;
  const construction = constructionPermissionBatch(
    input.id,
    permissions.constructionPermissions ?? [],
    permissions.campAssetPermissions ?? [],
  );

  const events: Transition['events'] = [];
  const components: ResponseReceipt['components'] = {};
  let localId = '';
  let appendOnlyCommands = true;
  /** Only the next selected action must be possible now. Later steps may depend on
   * earlier equipment or typed outputs; their native owner rechecks when they start.
   * docs/projects/parallel-batch-01-playable-week-tech-design.md#admission-before-execution
   */
  const admitPlan = (...args: Parameters<typeof arrangePlan>): Outcome => {
    const [world, , , commands, mode] = args;
    const first = commands[0];
    if (first && !('itemFromStep' in first)) {
      const prepared = prepareNativeChoice(
        world,
        first.actorId,
        first,
        mode,
        construction.permissions,
        undefined,
        construction.campAssets,
      );
      const available = 'ok' in prepared ? prepared : prepared.outcome;
      if (!available.ok) return available;
    }
    return arrangePlan(...args);
  };

  const command = (part: 'talk' | 'act', value: Command) => {
    const beforeEvents = isDraft(world.events) ? current(world.events) : world.events;
    let transition = executeCommand(world, value);
    world = draftWorld(transition.world, { materializeNativeEntities: [actorId] });
    const emitted = new Set(transition.events.map((event) => event.id));
    const appended = appendedEventCount(beforeEvents, transition.world.events);
    appendOnlyCommands &&= appended !== undefined;
    // Metadata belongs to these new occurrences, not a mutation of retained history.
    // Keep the proven prefix through nested response commands for the journal/history writers.
    // docs/hearing-and-speech.md#performance-and-invalidation
    const annotated =
      appended === undefined
        ? undefined
        : appendSnapshot(
            beforeEvents,
            transition.world.events.slice(beforeEvents.length).map((event) => ({
              ...cloneValue(event),
              ...(emitted.has(event.id) ? { data: { ...event.data, responseId: id } } : {}),
            })),
          );
    if (annotated) world.events = annotated;
    else if (emitted.size) {
      // Non-append commands retain the ordinary mutation path; never invent an append proof.
      for (let i = world.events.length - 1; i >= 0 && emitted.size; i--) {
        const saved = world.events[i]!;
        if (emitted.delete(saved.id)) saved.data = { ...saved.data, responseId: id };
      }
    }
    events.push(
      ...transition.events.map((event) => ({ ...event, data: { ...event.data, responseId: id } })),
    );
    components[localId] = transition.outcome;
  };
  for (const op of response.operations) {
    localId = op.localId;
    if (op.requiresAccepted.some((dependency) => !components[dependency]?.ok)) {
      components[localId] = outcome(
        false,
        'dependency-rejected',
        'An admission dependency was rejected.',
      );
      continue;
    }
    if (op.observe || op.remember) {
      const binding = situationBinding;
      if (
        !binding ||
        binding.privacyRevision !== (world.experience?.privacyRevisions?.[actorId] ?? 0)
      ) {
        components[localId] = outcome(
          false,
          'situation-expired',
          'The supplied observation is no longer available.',
        );
        continue;
      }
      if (op.observe) {
        const keys = op.observe.subjects.map((reference) =>
          getOwn(binding.attentionReferences, reference),
        );
        const accepted =
          keys.every((key): key is string => key !== undefined) &&
          setAttentionFocus(world, actorId, keys);
        components[localId] = accepted
          ? outcome(
              true,
              'attention-selected',
              'Focus preferences updated from the supplied observations; detailed tracking remains limited and can be interrupted.',
            )
          : outcome(
              false,
              'attention-unavailable',
              'Those observations are no longer available for attention.',
            );
      } else if (op.remember) {
        const beforeRemember = world;
        world = draftWorld(world, { materializeNativeEntities: [actorId] });
        const received: Array<{ receipt: TemporalReceipt; values: TemporalValue[] }> = [];
        let available = true;
        // A repeated granted reference selects one source, not another captured receipt.
        for (const reference of new Set(op.remember.sources)) {
          const locator = getOwn(binding.retentionReferences, reference);
          if (locator) {
            const captured =
              getOwn(binding.receiptDetails ?? {}, reference) ??
              retainedTemporalReceipt(world, locator);
            if (
              !captured ||
              !captured.values.length ||
              locator.actorId !== actorId ||
              captured.receipt.actorId !== actorId ||
              locator.physicalLife !== captured.receipt.physicalLife ||
              locator.epoch !== captured.receipt.epoch ||
              locator.batchOrder !== captured.receipt.batchOrder ||
              locator.entryIndex !== captured.receipt.entryIndex
            ) {
              available = false;
              break;
            }
            received.push(captured);
            continue;
          }
          const snapshot = getOwn(binding.currentReferences ?? {}, reference);
          if (snapshot) {
            if (
              snapshot.observer.actorId !== actorId ||
              !evidenceCutEligible(world, {
                observer: snapshot.observer,
                at: world.simTime,
                privacyRevision: binding.privacyRevision,
                lastIncludedOrder: 0,
                acquired: [],
                current: [snapshot],
              })
            ) {
              available = false;
              break;
            }
            const issued = recordSnapshotSupport(world, actorId, snapshot);
            const captured = issued && retainedTemporalReceipt(world, issued);
            if (!captured) {
              available = false;
              break;
            }
            received.push(captured);
            continue;
          }
          const observation = getOwn(binding.observationReferences ?? {}, reference);
          if (
            !observation ||
            !evidenceCutEligible(world, {
              observer: observation.observer,
              at: world.simTime,
              privacyRevision: binding.privacyRevision,
              lastIncludedOrder: 0,
              acquired: [observation],
              current: [],
            }) ||
            observation.observer.actorId !== actorId
          ) {
            available = false;
            break;
          }
          const issued = recordObservationSupport(world, actorId, observation, {
            sourceIds: [observation.id],
            admission: { kind: 'deliberate' },
          });
          const captured = issued && retainedTemporalReceipt(world, issued);
          if (!captured) {
            available = false;
            break;
          }
          received.push(captured);
        }
        const accepted =
          available &&
          rememberInterpretation(
            world,
            actorId,
            'remember-' + contentLabel(canonicalJson([id, localId])),
            op.remember.text,
            received,
          );
        if (!accepted) {
          world = beforeRemember;
        }
        components[localId] = accepted
          ? outcome(
              true,
              'interpretation-remembered',
              'An interpretation was remembered with its supplied sources.',
            )
          : outcome(
              false,
              'remember-unavailable',
              'The supplied sources or memory allowance are unavailable.',
            );
      }
      continue;
    }
    if (op.appraise) {
      const appraisalEvents: import('./types.js').WorldEvent[] = [];
      components[localId] = appraisalBindings?.decision
        ? changeAppraisal(
            world,
            actorId,
            op.appraise,
            'appraisal-response-' + contentLabel(canonicalJson([id, localId])),
            {
              ...appraisalBindings,
              publication: { ...appraisalBindings.publication, responseId: id },
            },
            appraisalEvents,
          )
        : outcome(false, 'appraisal-rejected', 'Decision appraisal changes are unavailable.');
      for (const event of appraisalEvents) event.data = { ...event.data, responseId: id };
      events.push(...appraisalEvents);
      continue;
    }
    const goalRef = (ref: string | null): string | null | undefined => {
      if (!ref?.startsWith('$')) return ref;
      const alias = ref.slice(1);
      return op.requiresAccepted.includes(alias) ? components[alias]?.goalId : undefined;
    };
    const actionCommands: ActionTarget[] =
      op.act?.kind === 'known'
        ? [actions[op.act.actionId ?? '']?.invocation].filter((c): c is Command => !!c)
        : op.plan
          ? op.plan.steps.flatMap((step) =>
              step.actionId && actions[step.actionId]?.invocation
                ? [actions[step.actionId]!.invocation!]
                : [],
            )
          : [];
    const directTarget =
      op.talk?.addresseeEntityId ?? op.act?.invocation?.targetEntityId ?? op.act?.targetEntityId;
    const slotReferences = [
      op.act?.slots?.itemId,
      op.act?.slots?.instrumentId,
      op.act?.slots?.recipientId,
    ].filter((ref): ref is string => !!ref);
    const slots = op.act?.slots;
    const kindOf = (id: string | null | undefined) =>
      id ? entityOwn(input.entities, id)?.kind : undefined;
    // Scope first: an unpermitted reference gets one answer whatever it names, so hidden
    // entity kinds cannot be probed through slot errors.
    if (
      (directTarget && !permitted.has(directTarget)) ||
      slotReferences.some((ref) => !permitted.has(ref))
    ) {
      components[localId] = outcome(
        false,
        'unpermitted-target',
        'The requested target was not in this decision context.',
      );
      continue;
    }
    if (
      (slots?.itemId && kindOf(slots.itemId) !== 'item') ||
      (slots?.instrumentId && kindOf(slots.instrumentId) !== 'item') ||
      (slots?.recipientId && !entityOwn(input.entities, slots.recipientId)?.actor)
    ) {
      components[localId] = outcome(
        false,
        'invalid-slot',
        'An item or tool reference must name an item, and a recipient must name a living being.',
      );
      continue;
    }
    if (slots && !validIntentSlots(input, slots)) {
      components[localId] = outcome(
        false,
        'invalid-slot',
        'That stopping time is not one this world names.',
      );
      continue;
    }
    if (directTarget && op.act) actionCommands.push({ actorId, targetId: directTarget });
    if (op.act?.slots?.recipientId)
      actionCommands.push({ actorId, targetId: op.act.slots.recipientId });
    if (
      actionCommands.some(
        (command) =>
          command.targetId &&
          entityLeases[command.targetId] !== undefined &&
          currentBodyObservation(world, actorId, command.targetId)?.id !==
            entityLeases[command.targetId],
      )
    ) {
      components[localId] = outcome(
        false,
        'stale-body',
        'The observed body is no longer the same current observation.',
      );
      continue;
    }
    if (targetEpisodes && !actionTargetsCurrent(world, actorId, actionCommands, targetEpisodes)) {
      components[localId] = outcome(
        false,
        'stale-encounter',
        'The referenced target encounter changed.',
      );
      continue;
    }
    const wireSubject = op.name?.subjectId ?? op.note?.subjectId;
    const noteReference = op.note?.subjectId
      ? getOwn(knowledgeReferences, op.note.subjectId)
      : undefined;
    const identityReference = wireSubject ? getOwn(identityReferences, wireSubject) : undefined;
    const subject: ObserverSubject | null = wireSubject
      ? (noteReference ?? identityReference ?? { kind: 'entity', entityId: wireSubject })
      : null;
    if (
      subject?.kind === 'entity' &&
      !noteReference &&
      !canAddressRememberedSubject(world, actorId, subject.entityId) &&
      expectedEncounters &&
      expectedEncounters[subject.entityId] !==
        world.perceptionEpisodes?.[actorId]?.[subject.entityId]
    ) {
      components[localId] = outcome(
        false,
        'stale-encounter',
        'The perceived subject encounter changed.',
      );
      continue;
    }
    const permittedSubjects: ObserverSubject[] = [
      ...entityIds.map((entityId) => ({ kind: 'entity' as const, entityId })),
      ...Object.values(identityReferences),
    ];
    let beforeKnowledge: WorldState | undefined;
    const previousEvidenceIds = admittedEvidenceIds;
    if (op.note || op.name) {
      const knownIndividual = subject && observerIndividual(world, actorId, subject)?.individualId;
      const received = Object.values(situationBinding?.receiptDetails ?? {}).filter(
        ({ receipt }) =>
          subject === null ||
          (subject?.kind === 'entity' &&
            (receipt.subject === subject.entityId ||
              receipt.contextSubjects?.includes(subject.entityId) ||
              (receipt.subjectIdentity?.kind === 'entity' &&
                receipt.subjectIdentity.entityId === subject.entityId))) ||
          (receipt.subjectIdentity?.kind === 'individual' &&
            receipt.subjectIdentity.individualId ===
              (subject?.kind === 'individual' ? subject.individualId : knownIndividual)),
      );
      if (received.some(({ receipt }) => !retainedTemporalReceipt(world, receipt))) {
        beforeKnowledge = world;
        world = draftWorld(world, { materializeNativeEntities: [actorId] });
        const additions: string[] = [];
        let available = true;
        for (const capture of received) {
          if (retainedTemporalReceipt(world, capture.receipt)) continue;
          const support = retainCapturedTemporalSupport(
            world,
            actorId,
            capture,
            selectedTemporalPolicy(world).optional,
          );
          if (!support) {
            available = false;
            break;
          }
          additions.push(JSON.stringify(temporalReceiptSource(support.receipt)));
        }
        if (!available) {
          world = beforeKnowledge;
          components[localId] = outcome(
            false,
            'evidence-unavailable',
            'The selected evidence could not be retained.',
          );
          continue;
        }
        admittedEvidenceIds = [...new Set([...admittedEvidenceIds, ...additions])];
      }
    }
    if (op.name && subject)
      components[localId] = assignSubjectName(
        world,
        actorId,
        { ...op.name, subjectId: subject },
        permittedSubjects,
        admittedEvidenceIds,
      );
    if (op.note) {
      const existingDocument = noteReference && knowledgeDocument(world, actorId, subject);
      const rememberable =
        subject === null ||
        (subject.kind === 'entity'
          ? canRememberSubject(world, actorId, subject.entityId) ||
            canAddressRememberedSubject(world, actorId, subject.entityId)
          : !!observerIndividual(world, actorId, subject)?.individualId);
      if (subject !== null && (noteReference ? !existingDocument : !rememberable))
        components[localId] = outcome(
          false,
          'recognition-unavailable',
          'The subject has no supported identity binding.',
        );
      else {
        components[localId] = editKnowledge(
          world,
          actorId,
          { ...op.note, subjectId: subject },
          noteReference ? [noteReference] : permittedSubjects,
          admittedEvidenceIds,
        );
        if (components[localId]!.ok && subject?.kind === 'entity' && !noteReference)
          rememberSubject(world, actorId, subject.entityId);
      }
    }
    if (beforeKnowledge && !components[localId]?.ok) {
      world = beforeKnowledge;
      admittedEvidenceIds = previousEvidenceIds;
    }
    if (op.talk) {
      const validTarget =
        op.talk.addresseeEntityId === null ||
        (permitted.has(op.talk.addresseeEntityId) &&
          entityHas(world.entities, op.talk.addresseeEntityId));
      if (!op.talk.text.trim() || op.talk.text.length > 1200 || !validTarget)
        components[localId] = outcome(
          false,
          'invalid-speech',
          !validTarget
            ? 'talk.addresseeEntityId must be null for ambient speech or a permitted existing entity ID.'
            : 'Speech must contain 1–1200 characters.',
        );
      else
        command('talk', {
          id: `${id}:${localId}`,
          actorId,
          type: 'say',
          text: op.talk.text,
          ...(op.talk.selfIntroduction ? { selfIntroduction: op.talk.selfIntroduction } : {}),
          volume: op.talk.volume,
          ...(op.talk.addresseeEntityId
            ? { targetId: op.talk.addresseeEntityId, targetRole: op.talk.addresseeRole ?? 'body' }
            : {}),
        });
    }
    const act = op.act;
    const invalidActShape =
      !!act &&
      ((act.kind !== 'invoke' && act.invocation != null) ||
        (act.kind !== 'proposal' && act.slots != null) ||
        (act.kind === 'invoke' &&
          (!act.invocation || act.actionId || act.verb || act.targetEntityId || act.description)) ||
        (act.kind === 'known' &&
          (!act.actionId || act.verb || act.targetEntityId || act.description)) ||
        (act.kind === 'expression' && (!act.verb || act.actionId || act.description)) ||
        (act.kind === 'proposal' &&
          (!act.description ||
            act.description.length > 500 ||
            act.actionId ||
            act.verb ||
            (act.targetEntityId && !permitted.has(act.targetEntityId)))));
    if (invalidActShape) {
      components[localId] = outcome(
        false,
        'invalid-action-response',
        'The proposed action fields do not match its kind.',
      );
    } else if (act?.kind === 'invoke') {
      if (
        act.invocation?.family === 'move' &&
        act.invocation.frame === 'actor' &&
        (capturedActorFrame === undefined ||
          capturedActorFrame !== captureActorFrame(world, actorId))
      ) {
        components[localId] = outcome(
          false,
          'stale-actor-frame',
          'Your position, support or facing changed after this relative movement was chosen.',
        );
        continue;
      }
      const bound = bindActionInvocation(
        world,
        actorId,
        `${id}:${localId}`,
        act.invocation,
        entityIds,
      );
      if ('ok' in bound) components[localId] = bound;
      else if (
        act.mode !== 'enqueue' &&
        entityGet(input.entities, actorId)!.actor!.planGeneration !== expectedPlan
      )
        components[localId] = outcome(false, 'stale-plan', 'The current task changed.');
      else if (bound.type === 'compose') {
        if (bound.mode !== act.mode)
          components[localId] = outcome(
            false,
            'activity-choices',
            'The requested activity and action must choose the same handling of current work.',
          );
        else command('act', bound);
      } else
        components[localId] = admitPlan(
          world,
          entityGet(world.entities, actorId)!.actor!,
          `${id}:${localId}`,
          [bound],
          act.mode,
          entityGet(world.entities, actorId)!.actor!.agency.plan?.revision ?? 0,
          null,
        );
    } else if (act?.kind === 'known' && !Object.hasOwn(actions, act.actionId!)) {
      components[localId] = outcome(
        false,
        'unoffered-action',
        'The proposed action was not offered.',
      );
    } else if (act?.kind === 'known') {
      const choice = actions[act.actionId!]!,
        selected = choice.invocation;
      if (
        !choiceWorkCurrent(world, actorId, choice) ||
        (choice.transition !== 'continue' && act.mode !== choice.transition) ||
        (act.mode !== 'enqueue' &&
          entityGet(input.entities, actorId)!.actor!.planGeneration !== expectedPlan)
      )
        components[localId] = outcome(false, 'stale-plan', 'The current task changed.');
      else if (
        selected &&
        choice.transition === 'continue' &&
        isActivityCommand(selected, activityCommandSyntax(world))
      ) {
        const prepared = prepareNativeChoice(world, actorId, selected, 'continue');
        const available = 'ok' in prepared ? prepared : prepared.outcome;
        if (!available.ok) components[localId] = available;
        else command('act', { ...selected, actorId, id: `${id}:${localId}` });
      } else if (
        selected &&
        [
          'activity',
          'compose',
          'inspect-activities',
          'teach',
          'handover',
          'transfer-item',
          'cancel',
          'resume-work',
          'recover',
          'release-shot',
          'withdraw-attempt',
          'confirm-attempt',
        ].includes(selected.type)
      ) {
        const beforeAction = world,
          beforeEventCount = events.length;
        const beforeAppendOnly: boolean = appendOnlyCommands;
        let start = true;
        if (selected.type === 'activity' && !selected.resume && act.mode === 'replace') {
          command('act', { type: 'cancel', actorId, id: `${id}:${localId}:cancel` });
          start = components[localId]?.ok === true;
        }
        // The kernel pauses and starts together, so a refused start leaves work running.
        if (start)
          command('act', {
            ...selected,
            ...(selected.type === 'activity' && !selected.resume && act.mode === 'interrupt'
              ? { interrupt: true }
              : {}),
            actorId,
            id: `${id}:${localId}`,
          });
        // A chosen method may become unavailable during the decision wait. Its
        // replacement and start form one operation; retain independently accepted
        // speech, but never commit just the cancellation when the start refuses.
        if (!components[localId]?.ok && selected.type === 'activity') {
          world = beforeAction;
          events.length = beforeEventCount;
          appendOnlyCommands = beforeAppendOnly;
        }
      } else if (selected)
        components[localId] = admitPlan(
          world,
          entityGet(world.entities, actorId)!.actor!,
          `${id}:${localId}`,
          [{ ...selected, actorId, id: `${id}:${localId}` }],
          act.mode,
          entityGet(world.entities, actorId)!.actor!.agency.plan?.revision ?? 0,
          null,
        );
      else
        components[localId] = outcome(
          true,
          'continued',
          choice.purpose
            ? `Selected purpose: ${choice.purpose.description}. Existing behavior continues.`
            : 'Existing behavior continues.',
        );
    } else if (act?.kind === 'expression') {
      components[localId] =
        !act.verb || (act.targetEntityId && !permitted.has(act.targetEntityId))
          ? outcome(
              false,
              'invalid-expression',
              selectedOccurrenceRules(world).response.expression.unavailable,
            )
          : commitExpression(world, events, actorId, act.verb, act.targetEntityId ?? undefined, id);
    } else if (act?.kind === 'proposal') {
      // Server-scoped interpretation chooses existing commands, never effects. Admission
      // remains native and a composition queues sequential work rather than executing it here.
      // docs/architecture.md#actor-agency-foundation
      const matches = attemptBindings.filter(
        (binding) => binding.operationId === localId && binding.description === act.description,
      );
      const component = entityGet(world.entities, actorId)!.actor!;
      if (matches.length === 1 && matches[0]!.resolution) {
        // Nothing physical starts; the plain reason is the result.
        const resolution = matches[0]!.resolution;
        const held = matches[0]!.keep
          ? deferAttempt(
              world,
              actorId,
              `${id}:${localId}`,
              act.description!,
              act.targetEntityId,
              act.mode,
              act.slots ?? null,
              resolution,
            )
          : undefined;
        components[localId] = outcome(
          false,
          resolution.category,
          !held || held.ok ? resolution.reason : `${resolution.reason} ${held.message}`,
        );
      } else if (matches.length === 1) {
        const binding = matches[0]!;
        if (binding.manifestRevision !== world.moduleManifest.revision) {
          components[localId] = outcome(
            false,
            'stale-mechanics',
            'Mechanics changed after this action was interpreted.',
          );
          continue;
        }
        const selected = binding.commands;
        if (!actionTargetsCurrent(world, actorId, selected, binding.targetEpisodes)) {
          components[localId] = outcome(
            false,
            'stale-encounter',
            'The interpreted target encounter changed.',
          );
          continue;
        }
        // A lexical binding cannot override the explicit target, even before revision review.
        // docs/architecture.md#action-fulfillment-and-revision-approval
        if (
          act.targetEntityId &&
          selected.some(
            (command) =>
              ('targetId' in command &&
                command.targetId !== undefined &&
                command.targetId !== act.targetEntityId) ||
              ('heatId' in command && command.heatId !== act.targetEntityId) ||
              // A composition naming things, in its steps or as what it is about (where a
              // walk goes), must name the selected one; one that records only places (a bare
              // offset, a wait) carries no competing target.
              (command.type === 'compose' &&
                (Object.values(command.bindings).some((value) => typeof value === 'string') ||
                  !!command.subjects?.length) &&
                !Object.values(command.bindings).some((value) => value === act.targetEntityId) &&
                !command.subjects?.some((id) => id === act.targetEntityId)),
          )
        ) {
          components[localId] = outcome(
            false,
            'target-mismatch',
            'The explicit target does not match the resolved native action.',
          );
          continue;
        }
        const fulfillment = matches[0]!.fulfillment;
        if (
          !fulfillment ||
          !validActionFulfillment(fulfillment) ||
          fulfillment.requested !== act.description
        ) {
          components[localId] = outcome(
            false,
            'invalid-fulfillment',
            'The action fulfillment report is invalid.',
          );
          continue;
        }
        // A binding that drops a requested tool, recipient, item or amount can only be
        // offered as a disclosed revision, never admitted as an exact fulfillment.
        const unmet = unmetSlots(world, selected, act.slots);
        if (unmet.length && fulfillment.verdict === 'exact') {
          components[localId] = outcome(
            false,
            'slot-mismatch',
            `The resolved action does not keep ${unmet.join(', ')}.`,
          );
          continue;
        }
        if (fulfillment.verdict === 'confirm') {
          if (
            act.mode !== 'enqueue' &&
            entityGet(input.entities, actorId)!.actor!.planGeneration !== expectedPlan
          ) {
            components[localId] = outcome(false, 'stale-plan', 'The current native task changed.');
            continue;
          }
          components[localId] = proposeActionRevision(
            world,
            actorId,
            `${id}:${localId}`,
            selected.map((c, index) => ({
              ...c,
              // A held composition runs in the mode the initiator chose.
              ...(c.type === 'compose' ? { mode: act.mode } : {}),
              actorId,
              id: `${id}:${localId}:${index}`,
            })),
            fulfillment,
            act.mode,
            component.planGeneration,
            act.targetEntityId,
            act.slots ?? null,
          );
          continue;
        }
        if (
          act.mode !== 'enqueue' &&
          entityGet(input.entities, actorId)!.actor!.planGeneration !== expectedPlan
        )
          components[localId] = outcome(false, 'stale-plan', 'The current native task changed.');
        else if (selected.length === 1 && selected[0]!.type === 'compose')
          command('act', { ...selected[0]!, mode: act.mode, actorId, id: `${id}:${localId}` });
        else if (
          selected.length === 1 &&
          [
            'teach',
            'handover',
            'transfer-item',
            'cancel',
            'recover',
            'withdraw-attempt',
            'confirm-attempt',
          ].includes(selected[0]!.type)
        )
          command('act', { ...selected[0]!, actorId, id: `${id}:${localId}` });
        else
          components[localId] = admitPlan(
            world,
            component,
            `${id}:${localId}`,
            selected.map((command, index) => ({
              ...command,
              actorId,
              id: `${id}:${localId}:${index}`,
            })),
            act.mode,
            component.agency.plan?.revision ?? 0,
            null,
          );
        if (components[localId]?.ok)
          resolveAttempt(
            entityGet(world.entities, actorId)!.actor!,
            act.description!,
            act.targetEntityId,
            act.mode,
            act.slots ?? null,
          );
      } else
        components[localId] = deferAttempt(
          world,
          actorId,
          `${id}:${localId}`,
          act.description!,
          act.targetEntityId,
          act.mode,
          act.slots ?? null,
        );
    }

    if (op.think) {
      const thought = selectedOccurrenceRules(world).response.thought;
      const invalidReferences = op.think.aboutEntityIds.some(
        (target) => !permitted.has(target) || !entityHas(world.entities, target),
      );
      if (
        !hasMemory(entityGet(world.entities, actorId)) ||
        !op.think.text.trim() ||
        op.think.text.length > 240 ||
        op.think.aboutEntityIds.length > 8 ||
        invalidReferences
      )
        components[localId] = outcome(
          false,
          'invalid-thought',
          'The proposed thought exceeds its limits or references unavailable entities.',
        );
      else {
        const memoryId = appendMemory(world, actorId, {
          kind: 'episode',
          source: thought.source,
          summary: subjectNarration(actorId, `${thought.summaryPrefix}${op.think.text}`),
          entityIds: op.think.aboutEntityIds,
          importance: thought.importance,
          responseId: id,
        });
        const { reviewAfterSeconds: after, reviewEverySeconds: every } = op.think;
        const earliest = world.simTime + (after ?? 0);
        const skip = op.think.skipReview === true;
        let cueUnavailable =
          !skip && (after != null || op.think.observedCue != null || op.think.timing != null);
        if (
          !skip &&
          memoryId &&
          after != null &&
          actor.actor.controller === 'npc' &&
          Number.isFinite(earliest) &&
          earliest > world.simTime &&
          (every == null || (Number.isFinite(earliest + every) && earliest + every > earliest))
        ) {
          const tracked = actor.actor.thoughtReviews ?? [];
          const known = tracked.length
            ? new Set(world.memories[actorId]?.map((record) => record.id))
            : undefined;
          actor.actor.thoughtReviews = [
            ...tracked.filter((cue) => cue.memoryId !== memoryId && known?.has(cue.memoryId)),
            { memoryId, firstAt: earliest, ...(every != null ? { everySeconds: every } : {}) },
          ].sort((a, b) => (a.memoryId === b.memoryId ? 0 : a.memoryId < b.memoryId ? -1 : 1));
          cueUnavailable = op.think.observedCue != null || op.think.timing != null;
        }
        components[localId] = cueUnavailable
          ? outcome(
              true,
              'thought-review-unavailable',
              'Private thought considered. A requested reminder was unavailable.',
            )
          : outcome(true, 'thought', 'Private thought remembered.');
      }
    }

    if (op.goal) {
      const goalId = goalRef(op.goal.goalId);
      const parentSupplied = op.goal.parentId !== undefined;
      const parentId = goalRef(op.goal.parentId ?? null);
      components[localId] =
        actor.actor.controller === 'player'
          ? outcome(false, 'player-intention', 'Player intentions require explicit player input.')
          : goalId === undefined || (parentSupplied && parentId === undefined)
            ? outcome(
                false,
                'invalid-goal-reference',
                'Local goal references require an accepted goal dependency.',
              )
            : changeGoal(
                world,
                entityGet(world.entities, actorId)!.actor!,
                { ...op.goal, goalId, ...(parentSupplied ? { parentId: parentId ?? null } : {}) },
                `${id}:${localId}`,
                'actor',
                world.simTime,
              );
    }
    if (op.plan) {
      const component = entityGet(world.entities, actorId)!.actor!;
      const goalId = goalRef(op.plan.goalId);
      if (
        goalId === undefined ||
        op.plan.steps.some(
          (step) => step.actionId !== null && !getOwn(actions, step.actionId)?.invocation,
        )
      )
        components[localId] = outcome(
          false,
          'unoffered-action',
          'Plan references require supplied actions and accepted goals.',
        );
      else if (op.plan.mode === 'cancel') {
        if (
          op.plan.steps.length ||
          op.plan.goalId !== null ||
          (component.agency.plan?.revision ?? 0) !== op.plan.expectedRevision
        )
          components[localId] = outcome(
            false,
            'invalid-plan',
            'Cancellation requires the current plan revision and no new steps or goal.',
          );
        else {
          cancelPlan(world, component, actorId);
          // Cancelling ends paused work too, as the player's Stop does.
          discardSuspended(world, component, actorId);
          components[localId] = outcome(
            true,
            'cancelled',
            'Future dispatch cancelled; goals and spent resources retained.',
          );
        }
      } else if (
        op.plan.steps.some(
          (step) =>
            step.actionId !== null && !choiceWorkCurrent(world, actorId, actions[step.actionId]!),
        )
      )
        components[localId] = outcome(
          false,
          'stale-plan',
          'The work affected by this choice changed.',
        );
      else if (
        op.plan.steps[0]?.actionId &&
        actions[op.plan.steps[0].actionId]!.transition !== op.plan.mode
      )
        components[localId] = outcome(
          false,
          'work-transition',
          'The plan must preserve the selected first action’s handling of current work.',
        );
      else
        components[localId] = admitPlan(
          world,
          component,
          `${id}:${localId}`,
          op.plan.steps.map(
            (step, index): PlannedCommand =>
              step.actionId !== null
                ? {
                    ...actions[step.actionId]!.invocation!,
                    actorId,
                    id: `${id}:${localId}:${index}`,
                  }
                : {
                    type: step.useItemAs!,
                    itemFromStep: `${id}:${localId}:${step.itemFromStep}`,
                    actorId,
                    id: `${id}:${localId}:${index}`,
                  },
          ),
          op.plan.mode,
          op.plan.expectedRevision,
          goalId,
        );
    }
  }
  if (appendOnlyCommands && world.events !== input.events) {
    // All command prefixes were proved; expressions only append. Seal the composed suffix
    // once so intermediate metadata forks do not force durable history to diff the old prefix.
    const entries = isDraft(world.events) ? current(world.events) : world.events;
    world.events =
      appendSnapshot(input.events, cloneValue(entries.slice(input.events.length))) ?? world.events;
  }
  const accepted = Object.values(components).filter((part) => part.ok).length;
  const rejected = Object.values(components).filter((part) => !part.ok).length;
  const overall = !Object.keys(components).length
    ? outcome(true, 'response-empty', 'No new response was chosen.')
    : rejected === 0
      ? outcome(true, 'responded', 'Response completed.')
      : accepted > 0
        ? outcome(true, 'response-partial', 'Response completed with rejected components.')
        : outcome(
            false,
            'response-rejected',
            `No response component was accepted. ${Object.entries(components)
              .map(([part, result]) => `${part}: ${result.message}`)
              .join(' ')}`,
          );
  if (
    overall.ok &&
    situationBinding &&
    situationBinding.privacyRevision === (world.experience?.privacyRevisions?.[actorId] ?? 0)
  ) {
    acknowledgeAttention(world, actorId, situationBinding.presented ?? []);
    for (const cause of situationBinding.semanticCauses ?? []) {
      const attention = world.perceptionEvidence?.[actorId]?.attention;
      const latch = attention?.latches[cause.key];
      const candidate =
        latch && attentionCandidates(world, actorId, [latch.anchorKey])[latch.anchorKey];
      if (
        latch?.active &&
        latch.generation === cause.generation &&
        candidate &&
        cause.qualitativeRevision === candidate.descriptionRevision
      )
        resolveSemanticCause(world, actorId, cause.key, cause.qualitativeRevision, cause.severity);
    }
    reinforceExperience(world, actorId, admittedEvidenceIds);
  }
  const receipts = (world.responseReceipts ??= {});
  receipts[id] = { digest, components, outcome: overall };
  // This is only the recent in-state idempotency/debug window. Actor memories,
  // world events, durable jobs and conversation history keep their own retention.
  for (const oldId of Object.keys(receipts).slice(0, -RESPONSE_RECEIPT_LIMIT))
    delete receipts[oldId];
  return finishConstructionPermissionBatch(finish(world, events, overall), construction);
}

/** Player-authored fiction has one event, never an executable command. Participants stay
 * structured so a witness cannot learn a target's hidden name from generated prose.
 * docs/narration-and-conversations.md#player-speak-and-descriptive-act */
export function recordPlayerExpression(
  input: WorldState,
  id: string,
  actorId: string,
  predicate: string,
  targetId?: string,
): Transition {
  const digest = canonicalJson({ actorId, predicate, targetId });
  const previous = input.responseReceipts?.[id];
  if (previous)
    return {
      world: input,
      events: [],
      outcome:
        previous.digest === digest
          ? previous.outcome
          : outcome(false, 'idempotency-conflict', 'This expression identity was already used.'),
    };
  const source = entityGet(input.entities, actorId);
  const target = targetId ? entityGet(input.entities, targetId) : undefined;
  const reject = (code: string, message: string): Transition => ({
    world: input,
    events: [],
    outcome: outcome(false, code, message),
  });
  if (
    !activelyParticipates(source) ||
    !source?.actor?.alive ||
    source.actor.incapacitated ||
    capabilityBlocked(input, source, 'actions')
  )
    return reject('actor-unavailable', 'Your character cannot act now.');
  if (
    targetId &&
    (!target ||
      targetId === actorId ||
      (!seesEntity(input, source, target) && !accessiblePossession(input, actorId, targetId)))
  )
    return reject('target', 'The selected object is no longer available.');
  if (
    !predicate.trim() ||
    predicate.length > 240 ||
    (targetId ? !predicate.includes('{target}') : predicate.includes('{target}'))
  )
    return reject(
      'invalid-expression',
      'The action description did not match its selected target.',
    );
  const world = draftWorld(input, { materializeNativeEntities: [actorId] }),
    events: import('./types.js').WorldEvent[] = [];
  const parts = predicate
    .split('{target}')
    .flatMap((part, index) => (index && target ? [person(target, 'object'), part] : [part]));
  emit(
    world,
    events,
    selectedOccurrenceRules(world).response.expression.eventType,
    subjectNarration(source, parts),
    entityGet(world.entities, actorId),
    targetId,
    {
      mechanical: false,
      descriptive: true,
      responseId: id,
      semanticTrigger: true,
    },
  );
  const result = outcome(true, 'expressed', 'Expression shown. No mechanical effects.');
  const receipts = (world.responseReceipts ??= {});
  receipts[id] = { digest, components: { action: result }, outcome: result };
  for (const oldId of Object.keys(receipts).slice(0, -RESPONSE_RECEIPT_LIMIT))
    delete receipts[oldId];
  return finish(world, events, result);
}
