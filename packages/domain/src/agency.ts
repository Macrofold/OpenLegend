import {
  accountResultEvidence,
  validResultEvidence,
  type ResultEvidence,
} from './result-evidence.js';
import { openingSemanticInterval, finishSemanticWork } from './semantic-opportunities.js';
import { attackSubject, validAimPointSubject } from './combat-execution.js';
import { isMaterialInputRole } from './native-inputs.js';
import { recordSemanticChange } from './dependencies.js';
import {
  selectedOrdinaryActionRules,
  selectedOutwardBodyActivity,
  selectedSpeechAction,
} from './world-composition.js';
import type { NativeExecutionPermissions } from './construction-permissions.js';
import { validGateUseIntent } from './gate-operations.js';
import { validBoundaryImpactIntent } from './boundary-impacts.js';
import { entityGet, entityHas, entityValues } from './entity-collection.js';
import { validResponsePurpose } from './action-capabilities.js';
import {
  activityEntityReferences,
  nativeOperationFields,
  validExactInventorySources,
} from './native-command-contracts.js';
import {
  preparationDefinition,
  validCookCommand,
  validCookReference,
  validCookingInputs,
} from './food-preparation.js';
import { activitySpendCeiling } from './activity-hosts.js';
import { person, type Narration } from './narration.js';
import { itemFor } from './objects.js';
import {
  activityHostForCommand,
  nativeActionMeaning,
  nativeCommandSupported,
} from './activity-hosts.js';
import {
  activityFrontier,
  reconcileActivityControl,
  startRequestedActivity,
  cancelActivityCommands,
  hasPendingActivityCommand,
  type ActivityExecution,
} from './activity-execution.js';
import {
  endActivity,
  occurrenceFor,
  selectedActivityReceipt,
  closeActivitySelection,
  renderActivity,
  validateActivityNode,
} from './action-experience.js';
import { releaseInvocationResources } from './resource-claims.js';
import {
  actionTargetsCurrent,
  captureActionTargets,
  validActionTargets,
  type ActionTargetEpisodes,
} from './action-targets.js';
import { capabilityBlocked } from './status-capabilities.js';
import {
  slotsKey,
  validActionFulfillment,
  validActionResolution,
  validIntentSlotShape,
  validIntentSlots,
  type ActionFulfillment,
  type ActionResolution,
  type IntentSlots,
} from './action-capabilities.js';
import { FOLLOW_RULES } from './follow.js';
import { finitePoint, type SurfacePoint } from '@open-legend/spatial';
import { validHearthCommand } from './hearths.js';
import { seesEntity } from './perception.js';
import { observerDescription } from './worlds/base/knowledge.js';
import { supportedPosition, validApproachGoal } from './spatial-state.js';
import { isFireCareCommand } from './worlds/base/fire.js';
import { validAssemblyPhase } from './assemblies.js';
import { validManufactureTools } from './manufacture.js';
import { cloneValue } from './draft.js';
import { appendMemory, outcome } from './events.js';
import { hasRecordFields, isSafeRecordId } from './records.js';
import type { ActorComponent, Command, Outcome, WorldState } from './types.js';

/** The item kind a producing step yields when that is known before it runs, from the step's
 * own target or the world's installed preparation definition. */
export function producedItemDefinition(world: WorldState, command: Command): string | undefined {
  if (command.type === 'pickup' && command.itemId)
    return itemFor(world, command.itemId)?.definitionId;
  return activityHostForCommand(world, command.type)?.outputDefinition?.(world, command);
}
type PlanWords = ReturnType<typeof selectedOrdinaryActionRules>['plan'];
type PlanOutcomeKey = {
  [K in keyof PlanWords]: PlanWords[K] extends { code: string; message: string } ? K : never;
}[keyof PlanWords];
type PlanTextKey = {
  [K in keyof PlanWords]: PlanWords[K] extends string ? K : never;
}[keyof PlanWords];
function planOutcome(world: WorldState, key: PlanOutcomeKey, ok = false): Outcome {
  const message = selectedOrdinaryActionRules(world).plan[key];
  return outcome(ok, message.code, message.message);
}
function planText(
  world: WorldState,
  key: PlanTextKey,
  values: Readonly<Record<string, string | number>>,
): string {
  return selectedOrdinaryActionRules(world).plan[key].replace(
    /\{([a-z]+)\}/gu,
    (marker, name: string) => (values[name] === undefined ? marker : String(values[name])),
  );
}
export const AGENCY_LIMITS = {
  attempts: 4,
  attemptCharacters: 500,
  steps: 8,
  history: 32,
  places: 8,
} as const;
/** Where this actor itself last saw something while acting on or following it. Private
 * evidence, never a live position; the oldest place is forgotten first.
 * docs/action-capabilities.md#62-binding-time-is-part-of-meaning
 */
export interface RememberedPlace {
  subjectId: string;
  /** How the actor described it then; matching never consults the live entity. */
  label: string;
  /** The perception episode of that sighting; a new encounter is not the same subject
   * unless recognition holds (subjectReferenceCurrent). */
  episode: string | null;
  point: SurfacePoint;
  at: number;
}
export interface GoalDetails {
  importance?: number;
  reason?: string;
  conditions?: string;
  progress?: string;
}
export type GoalDetailsEdit = { [Field in keyof GoalDetails]?: GoalDetails[Field] | null };

export function validGoalDetailsEdit(value: unknown): value is GoalDetailsEdit | null {
  if (value === null) return true;
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  return Object.entries(value).every(([key, item]) =>
    key === 'importance'
      ? item === null || (typeof item === 'number' && item >= 0 && item <= 10)
      : ['reason', 'conditions', 'progress'].includes(key) &&
        (item === null || (typeof item === 'string' && !!item.trim() && item.trim().length <= 500)),
  );
}

function reviseGoalDetails(prior: GoalDetails | undefined, change: GoalDetailsEdit | null) {
  if (!change) return undefined;
  const details = { ...prior };
  for (const field of ['importance', 'reason', 'conditions', 'progress'] as const) {
    const value = change[field];
    if (value === null) delete details[field];
    else if (typeof value === 'number') details.importance = value;
    else if (typeof value === 'string' && field !== 'importance') details[field] = value.trim();
  }
  return Object.keys(details).length ? details : undefined;
}

export interface ActorGoal {
  id: string;
  revision: number;
  objective: string;
  details?: GoalDetails;
  status: 'active' | 'paused' | 'completed' | 'abandoned';
  parentId: string | null;
  author: 'creator' | 'actor' | 'player' | 'god';
  sourceId: string;
  completion: 'actor-declared' | null;
  reviewAt?: number;
  timing?: AdoptedGoalTiming;
  reviewEverySeconds?: number;
  reviewWhilePaused?: true;
  deferredReview?: { replacesAt: number; at?: number };
  observedCue?: {
    binding:
      | {
          kind: 'encounter';
          subjectId: string;
          individual: string;
          firstEpisode: string;
          bindingSource: string;
        }
      | { kind: 'condition'; conditionId: string; version: number }
      | { kind: 'place'; placeId: string; revision: number }
      | {
          kind: 'activity';
          selector: { kind: 'attempt' | 'family'; id: string };
          armedAt: number;
        };
    life: number;
    repeat: boolean;
    latest?: { key: string; source: string; sequence: number; at: number };
  };
}
export type ObservedGoalCueRequest =
  | { kind: 'next-encounter'; subjectId: string; repeat: boolean }
  | { kind: 'condition-change'; conditionId: string; repeat: boolean }
  | { kind: 'next-visit'; placeId: string; repeat: boolean }
  | { kind: 'activity-result'; attemptId: string; repeat: boolean }
  | { kind: 'activity-result'; activityId: string; repeat: boolean };
export interface GoalTimingInput {
  source?: string | null;
  afterSeconds?: number | null;
  leadSeconds?: number | null;
  destination?: string | null;
}
export interface AdoptedGoalTiming {
  targetAt: number;
  targetThrough?: number;
  leadSeconds: number;
  leadSource: 'noLead' | 'explicit' | { walk: number[] };
  defaultAt?: number;
}
const nonnegativeTime = (value: unknown): value is number =>
  typeof value === 'number' && Number.isFinite(value) && value >= 0;
export function validGoalTimingInput(value: unknown): boolean {
  if (!hasRecordFields(value, [], ['source', 'afterSeconds', 'leadSeconds', 'destination']))
    return false;
  const { source, afterSeconds, leadSeconds, destination } = value;
  return (
    (source == null
      ? nonnegativeTime(afterSeconds)
      : isSafeRecordId(source) && afterSeconds == null) &&
    (leadSeconds == null || nonnegativeTime(leadSeconds)) &&
    (destination == null || isSafeRecordId(destination))
  );
}
export function validAdoptedGoalTiming(value: unknown): boolean {
  return (
    hasRecordFields(
      value,
      ['targetAt', 'leadSeconds', 'leadSource'],
      ['targetThrough', 'defaultAt'],
    ) &&
    (value.leadSource === 'noLead' ||
      value.leadSource === 'explicit' ||
      (hasRecordFields(value.leadSource, ['walk'], []) &&
        Array.isArray(value.leadSource.walk) &&
        value.leadSource.walk.length === 32 &&
        value.leadSource.walk.every((n) => Number.isInteger(n) && n >= 0 && n < 256))) &&
    nonnegativeTime(value.targetAt) &&
    (value.targetThrough === undefined ||
      (nonnegativeTime(value.targetThrough) && value.targetThrough >= value.targetAt)) &&
    nonnegativeTime(value.leadSeconds) &&
    (value.defaultAt === undefined || nonnegativeTime(value.defaultAt))
  );
}

function validDeferredGoalReview(goal: ActorGoal, first: number | undefined, now: number): boolean {
  const value = goal.deferredReview;
  const every = goal.reviewEverySeconds;
  if (value === undefined) return true;
  if (
    terminal(goal) ||
    first === undefined ||
    every === undefined ||
    !hasRecordFields(value, ['replacesAt'], ['at']) ||
    !nonnegativeTime(value.replacesAt) ||
    value.replacesAt < first ||
    value.replacesAt > now ||
    (value.at !== undefined && (!nonnegativeTime(value.at) || value.at <= value.replacesAt))
  )
    return false;
  const periods = Math.round((value.replacesAt - first) / every);
  return first + periods * every === value.replacesAt;
}

export interface GoalChange {
  operation: 'create' | 'revise' | 'pause' | 'resume' | 'complete' | 'abandon';
  goalId: string | null;
  expectedRevision: number | null;
  objective: string | null;
  details?: GoalDetailsEdit | null;
  parentId?: string | null;
  reviewAfterSeconds?: number | null;
  reviewEverySeconds?: number | null;
  observedCue?: ObservedGoalCueRequest | null;
  timing?: GoalTimingInput | null;
  skipReview?: boolean | null;
  /** Existing native review offered to this decision for promotion. */
  fromThought?: string | null;
  basis?: string | null;
}
export type ItemOutputCommand = {
  purpose?: string;
  chosenPurpose?: import('./action-capabilities.js').ResponsePurposeBinding;
  id: string;
  actorId: string;
  type: 'equip' | 'eat' | 'cook';
  itemFromStep: string;
  outputPort?: string;
  quantity?: number;
  heatId?: string;
  preparationId?: string;
  preparationVersion?: number;
  preparationDigest?: string;
  inputRole?: string;
  inputs?: Record<string, string>;
};
export type PlannedCommand = Command | ItemOutputCommand;
export interface StepReasons {
  goalIds: string[];
  independent: boolean;
}
export interface PlanStep {
  reasons?: StepReasons;
  targetEpisodes?: ActionTargetEpisodes;
  /** The activity node that produced this step; its outputs bind only under this key. */
  activityKey?: string;
  /** Native plans bind this exact earlier step to the item field at dispatch. */
  itemFromStep?: string;
  id: string;
  command: PlannedCommand;
  status: 'queued' | 'running' | 'completed' | 'blocked' | 'cancelled';
  actionId?: string;
  outcome?: Outcome;
  resultEvidence?: ResultEvidence;
}
export interface ActorPlan {
  resultEvidence?: ResultEvidence;
  activity?: ActivityExecution;
  id: string;
  revision: number;
  status: 'active' | 'blocked' | 'completed' | 'cancelled';
  steps: PlanStep[];
  /** Only an intact, single selection can supply a learned span. */
  intactSelection?: true;
}

export function invalidateActivitySelection(plan: ActorPlan): void {
  delete plan.intactSelection;
}
export interface ActorAgency {
  semantic?: import('./semantic-opportunities.js').SemanticContinuation;
  lastResultEvidence?: ResultEvidence;
  attempts: {
    id: string;
    description: string;
    normalized: string;
    targetEntityId: string | null;
    /** Exact references/amounts from the request; part of the intent identity. */
    slots?: IntentSlots;
    mode: 'enqueue' | 'replace' | 'interrupt';
    manifestRevision: number;
    status: 'needs-interpretation' | 'awaiting-confirmation';
    /** Why it did not bind; its signature suppresses unchanged autonomous retries. */
    resolution?: ActionResolution;
    alternative?: {
      targetEpisodes?: ActionTargetEpisodes;
      commands: Command[];
      fulfillment: ActionFulfillment;
      mode: 'enqueue' | 'replace' | 'interrupt';
      expectedPlan: number;
    };
  }[];
  revision: number;
  goals: ActorGoal[];
  plan: ActorPlan | null;
  /** One paused frontier, resumed after the interrupting work ends and revalidates. */
  suspended?: ActorPlan | null;
  history: PlanStep[];
  places?: RememberedPlace[];
}
/** Existing plan/history bounds limit these actor-local references. Retrieval applies
 * correction, forgetting and retention; execution receipts cannot recreate lost evidence. */
export function requiredOutcomeEvidence(world: WorldState, actorId: string): ResultEvidence[] {
  return requiredAgencyOutcomeEvidence(entityGet(world.entities, actorId)?.actor?.agency);
}
export interface OutcomeEvidenceRead {
  readonly lastResultEvidence?: ResultEvidence;
  readonly plan: {
    readonly resultEvidence?: ResultEvidence;
    readonly steps: readonly { readonly resultEvidence?: ResultEvidence }[];
  } | null;
  readonly suspended?: OutcomeEvidenceRead['plan'];
  readonly history: readonly { readonly resultEvidence?: ResultEvidence }[];
}
/** The scoped self product supplies only existing personal-evidence addresses.
 * Selecting them neither hydrates execution records nor renews a receipt. */
export function requiredAgencyOutcomeEvidence(
  agency: OutcomeEvidenceRead | undefined,
): ResultEvidence[] {
  if (!agency) return [];
  const evidence = [
    agency.lastResultEvidence,
    ...[agency.plan, agency.suspended].flatMap((plan) =>
      plan ? [plan.resultEvidence, ...plan.steps.map((step) => step.resultEvidence)] : [],
    ),
    ...agency.history.map((step) => step.resultEvidence),
  ].filter((value): value is ResultEvidence => !!value);
  return [...new Map(evidence.map((value) => [JSON.stringify(value), value])).values()];
}

export function seedAgency(objectives: string[] = []): ActorAgency {
  return {
    semantic: openingSemanticInterval(),
    revision: 0,
    goals: objectives.map((objective, index) => ({
      id: `seed-goal:${index}`,
      revision: 0,
      objective,
      status: 'active',
      parentId: null,
      author: 'creator',
      sourceId: 'creation',
      completion: null,
    })),
    plan: null,
    history: [],
    attempts: [],
  };
}
export function rememberSighting(
  world: WorldState,
  actorId: string,
  subjectId: string,
  point: SurfacePoint,
): void {
  const actor = entityGet(world.entities, actorId)!.actor!;
  const places = (actor.agency.places ??= []);
  const episode = world.perceptionEpisodes?.[actorId]?.[subjectId] ?? null;
  const last = places.at(-1);
  if (last?.subjectId === subjectId && last.episode === episode) {
    // Continuous observation updates one record instead of churning the list.
    last.point = { x: point.x, y: point.y, z: point.z, surfaceId: point.surfaceId };
    last.at = world.simTime;
    // A name learned during the same encounter describes this sighting too.
    last.label = observerDescription(world, actorId, subjectId).slice(0, 120);
    return;
  }
  const index = places.findIndex((place) => place.subjectId === subjectId);
  if (index >= 0) places.splice(index, 1);
  places.push({
    subjectId,
    label: observerDescription(world, actorId, subjectId).slice(0, 120),
    episode,
    point: { x: point.x, y: point.y, z: point.z, surfaceId: point.surfaceId },
    at: world.simTime,
  });
  if (places.length > AGENCY_LIMITS.places) places.shift();
}
export function rememberedPlace(
  actor: ActorComponent,
  subjectId: string,
): RememberedPlace | undefined {
  return actor.agency.places?.find((place) => place.subjectId === subjectId);
}
export function goalTexts(actor: ActorComponent): string[] {
  return activeGoalTexts(actor.agency.goals);
}
/** The same first-person selection accepts an owned native read without
 * constructing an actor or granting any goal mutation. */
export function activeGoalTexts(
  goals: readonly Pick<ActorGoal, 'status' | 'objective'>[],
): string[] {
  return goals.filter((goal) => goal.status === 'active').map((goal) => goal.objective);
}
export function currentGoal(actor: ActorComponent): string {
  return goalTexts(actor).join('; ');
}
function terminal(goal: ActorGoal): boolean {
  return goal.status === 'completed' || goal.status === 'abandoned';
}

/** All operational goal writes share this boundary; prose never edits intentions.
 * archive/07-technical-architecture/agent-agency-runtime.md#32-single-ownership-and-existing-fields
 */
export function changeGoal(
  world: WorldState,
  actor: ActorComponent,
  change: GoalChange,
  id: string,
  author: ActorGoal['author'],
  now?: number,
): Outcome {
  const agency = actor.agency;
  const reject = (message: string) => outcome(false, 'invalid-goal', message);
  if (
    !isSafeRecordId(id) ||
    !change ||
    !['create', 'revise', 'pause', 'resume', 'complete', 'abandon'].includes(change.operation) ||
    !(change.goalId === null || isSafeRecordId(change.goalId)) ||
    !(change.parentId == null || isSafeRecordId(change.parentId))
  )
    return reject('Invalid goal mutation identity or reference.');
  const create = change.operation === 'create';
  if (
    change.details != null &&
    (!['create', 'revise'].includes(change.operation) || !validGoalDetailsEdit(change.details))
  )
    return reject('Goal details need concise text and an importance between 0 and 10.');
  const goal =
    change.goalId === null ? undefined : agency.goals.find((entry) => entry.id === change.goalId);
  if (create ? change.goalId !== null : !goal || goal.revision !== change.expectedRevision)
    return reject('Goal identity or revision changed. Refresh this actor’s intentions.');
  if (create || change.operation === 'revise') {
    if (
      (create && change.objective === null) ||
      (change.objective !== null &&
        (typeof change.objective !== 'string' ||
          !change.objective.trim() ||
          change.objective.length > 500))
    )
      return reject('An objective needs 1–500 characters.');
    if (change.parentId) {
      const visited = new Set([create ? id : goal!.id]);
      let parent = agency.goals.find((entry) => entry.id === change.parentId);
      if (!parent || terminal(parent))
        return reject('Parent must be a current goal of this actor.');
      while (parent) {
        if (visited.has(parent.id)) return reject('Goals cannot contain parent cycles.');
        visited.add(parent.id);
        parent = agency.goals.find((entry) => entry.id === parent!.parentId);
      }
    }
  } else if (change.objective !== null || change.parentId != null)
    return reject('Status changes do not rewrite the objective or parent.');
  const maySetReview = ['create', 'revise', 'resume'].includes(change.operation);
  const maySetTime = maySetReview || change.operation === 'pause';
  const review =
    change.reviewAfterSeconds === null && !maySetReview ? undefined : change.reviewAfterSeconds;
  const reviewAt = review == null || now === undefined ? undefined : now + review;
  if (
    (review !== undefined && !maySetTime) ||
    (review != null && (!Number.isFinite(reviewAt) || !(reviewAt! > now!)))
  )
    return reject('A review needs an estimable time in the future.');
  if (change.observedCue != null && !maySetReview)
    return reject('Choose a recognized encounter or condition when editing an intention.');
  // The running simulation binds cues against received identity and body notices.
  // Offline authoring cannot manufacture either of those acquisitions.
  if (change.observedCue != null)
    return reject('A recognized encounter or condition must be chosen in the running world.');
  const cadence =
    change.reviewEverySeconds === null &&
    !(
      (maySetTime && review !== undefined) ||
      (maySetReview && goal?.reviewEverySeconds !== undefined)
    )
      ? undefined
      : change.reviewEverySeconds;
  if (cadence !== undefined && review === undefined)
    return reject('Set the first review when changing its repetition.');
  const repeat = cadence === undefined ? goal?.reviewEverySeconds : cadence;
  const first = review === undefined ? goal?.reviewAt : reviewAt;
  if (
    repeat != null &&
    (first !== undefined
      ? !Number.isFinite(first + repeat) || first + repeat <= first
      : cadence != null)
  )
    return reject('Repeated reviews need a positive game-time interval and a first review.');
  const statuses = {
    pause: 'paused',
    resume: 'active',
    complete: 'completed',
    abandon: 'abandoned',
  } as const;
  const status =
    change.operation === 'create' || change.operation === 'revise'
      ? undefined
      : statuses[change.operation];
  if (goal && terminal(goal) && change.operation !== 'resume' && status !== goal.status)
    return reject('Reopen an ended intention before changing it.');
  if (
    goal &&
    status === goal.status &&
    review === undefined &&
    change.objective === null &&
    change.parentId == null &&
    (change.observedCue === undefined || !maySetReview)
  )
    return {
      ...outcome(true, 'goal-updated', 'The intention already has that status.'),
      goalId: goal.id,
    };
  const ending = change.operation === 'complete' || change.operation === 'abandon';
  const children = ending && goal ? agency.goals.filter((entry) => entry.parentId === goal.id) : [];
  const affectedPlans =
    ending && goal
      ? [agency.plan, agency.suspended].filter(
          (plan): plan is ActorPlan =>
            !!plan &&
            (plan.activity?.reasons?.goalIds.includes(goal.id) ||
              plan.steps.some((step) => step.reasons?.goalIds.includes(goal.id))),
        )
      : [];
  if (
    !Number.isSafeInteger(agency.revision + 1) ||
    (!create && !Number.isSafeInteger(goal!.revision + 1)) ||
    children.some((child) => !Number.isSafeInteger(child.revision + 1)) ||
    affectedPlans.some((plan) => !Number.isSafeInteger(plan.revision + 1)) ||
    (affectedPlans.length > 0 && !Number.isSafeInteger(actor.planGeneration + 1))
  )
    return reject('Goal revisions are exhausted; the previous intentions were retained.');
  if (create) {
    if (agency.goals.some((entry) => entry.id === id))
      return reject('Goal identity already exists.');
    const details =
      change.details === undefined ? undefined : reviseGoalDetails(undefined, change.details);
    agency.goals.push({
      id,
      revision: 0,
      objective: change.objective!.trim(),
      ...(details ? { details } : {}),
      status: 'active',
      parentId: change.parentId ?? null,
      author,
      sourceId: id,
      completion: null,
      ...(reviewAt !== undefined ? { reviewAt } : {}),
      ...(reviewAt !== undefined && repeat != null ? { reviewEverySeconds: repeat } : {}),
    });
  } else {
    if (change.operation === 'revise') {
      if (change.objective !== null) goal!.objective = change.objective.trim();
      if (change.details !== undefined) {
        const details = reviseGoalDetails(goal!.details, change.details);
        if (details) goal!.details = details;
        else delete goal!.details;
      }
      if (change.parentId !== undefined) goal!.parentId = change.parentId;
    } else {
      goal!.status = status!;
      goal!.completion = change.operation === 'complete' ? 'actor-declared' : null;
    }
    if (ending) {
      goal!.parentId = null;
      for (const child of children) {
        child.parentId = null;
        child.revision++;
      }
      for (const plan of affectedPlans) {
        dropGoalReason(world, plan, goal!.id);
        if (plan === agency.suspended && plan.status === 'cancelled') agency.suspended = null;
      }
      if (affectedPlans.length) actor.planGeneration++;
    }
    if (terminal(goal!) || (maySetReview && change.observedCue === null)) delete goal!.observedCue;
    if (terminal(goal!)) delete goal!.timing;
    if (
      terminal(goal!) ||
      review === null ||
      (change.operation === 'resume' && goal!.reviewWhilePaused && review === undefined)
    ) {
      delete goal!.reviewAt;
      delete goal!.reviewEverySeconds;
      delete goal!.reviewWhilePaused;
      delete goal!.deferredReview;
    } else if (reviewAt !== undefined) {
      goal!.reviewAt = reviewAt;
      delete goal!.deferredReview;
      if (repeat == null) delete goal!.reviewEverySeconds;
      else goal!.reviewEverySeconds = repeat;
      if (goal!.status === 'paused') goal!.reviewWhilePaused = true;
      else delete goal!.reviewWhilePaused;
    }
    goal!.revision++;
    goal!.author = author;
    goal!.sourceId = id;
  }
  agency.revision++;
  return {
    ...outcome(
      true,
      'goal-updated',
      'Private intention updated; no physical achievement is implied.',
    ),
    goalId: create ? id : goal!.id,
  };
}

function dropGoalReason(world: WorldState, plan: ActorPlan, goalId: string): void {
  for (const step of plan.steps) {
    if (!step.reasons?.goalIds.includes(goalId)) continue;
    step.reasons.goalIds = step.reasons.goalIds.filter((id) => id !== goalId);
    if (
      !step.reasons.independent &&
      !step.reasons.goalIds.length &&
      (step.status === 'queued' || step.status === 'blocked')
    ) {
      step.status = 'cancelled';
      step.outcome ??= planOutcome(world, 'cancelledStep');
      invalidateActivitySelection(plan);
    }
  }
  if (plan.activity?.reasons)
    plan.activity.reasons.goalIds = plan.activity.reasons.goalIds.filter((id) => id !== goalId);
  if (retireReasonlessInvocation(plan)) {
    invalidateActivitySelection(plan);
    plan.status = 'cancelled';
    plan.revision++;
    return;
  }
  if (
    plan.status !== 'completed' &&
    plan.status !== 'cancelled' &&
    !plan.activity &&
    plan.steps.every((step) => step.status === 'completed' || step.status === 'cancelled')
  )
    plan.status = 'cancelled';
  else if (plan.status === 'blocked' && !plan.steps.some((step) => step.status === 'blocked'))
    plan.status = 'active';
  plan.revision++;
}

function retireReasonlessInvocation(plan: ActorPlan): boolean {
  const execution = plan.activity;
  if (
    !execution?.reasons ||
    execution.reasons.independent ||
    execution.reasons.goalIds.length ||
    plan.steps.some((step) => step.activityKey && step.status === 'running')
  )
    return false;
  if (plan.steps.some((step) => step.activityKey)) {
    if (!execution.pending.length && !plan.steps.some((step) => step.status === 'cancelled'))
      return false;
    execution.pending = [];
    return true;
  }
  invalidateActivitySelection(plan);
  delete plan.activity;
  return plan.steps.every((step) => step.status === 'completed' || step.status === 'cancelled');
}

/** Explicit player/god replacement uses the same mutations and preserves immutable creation seeds. */
export function replaceGoals(
  world: WorldState,
  actor: ActorComponent,
  objectives: string[],
  id: string,
  author: 'player' | 'god',
): Outcome {
  if (objectives.length > 8 || objectives.some((text) => !text.trim() || text.length > 500))
    return outcome(false, 'invalid-goal', 'Provide at most eight objectives of 1–500 characters.');
  const candidate = cloneValue(actor);
  for (const goal of candidate.agency.goals.filter((entry) => !terminal(entry))) {
    const result = changeGoal(
      world,
      candidate,
      {
        operation: 'abandon',
        goalId: goal.id,
        expectedRevision: goal.revision,
        objective: null,
      },
      `${id}:end:${goal.id}`.slice(0, 180),
      author,
    );
    if (!result.ok) return result;
  }
  for (const [index, objective] of objectives.entries()) {
    const result = changeGoal(
      world,
      candidate,
      { operation: 'create', goalId: null, expectedRevision: null, objective, parentId: null },
      `${id}:${index}`,
      author,
    );
    if (!result.ok) return result;
  }
  actor.agency = candidate.agency;
  actor.planGeneration = candidate.planGeneration;
  return outcome(true, 'goal-set', 'Private intentions updated.');
}

export function arrangePlan(
  world: WorldState,
  actor: ActorComponent,
  id: string,
  commands: PlannedCommand[],
  mode: 'enqueue' | 'replace' | 'interrupt',
  expectedRevision: number,
  goalId: string | null,
): Outcome {
  const agency = actor.agency;
  const current = agency.plan;
  if (
    !isSafeRecordId(id) ||
    !['enqueue', 'replace', 'interrupt'].includes(mode) ||
    new Set(commands.map((command) => command.id)).size !== commands.length
  )
    return planOutcome(world, 'invalidIdentity');
  if ((current?.revision ?? 0) !== expectedRevision) return planOutcome(world, 'stalePlan');
  if (goalId && !agency.goals.some((goal) => goal.id === goalId && goal.status === 'active'))
    return planOutcome(world, 'invalidGoal');
  if (!commands.length || commands.length > AGENCY_LIMITS.steps)
    return planOutcome(world, 'stepLimit');
  if (commands.some((command) => !nativeCommandSupported(world, command.type)))
    return planOutcome(world, 'unsupportedCapability');
  if (commands.some((command) => !isPlannedCommand(command, activityCommandSyntax(world))))
    return planOutcome(world, 'invalidCommand');
  if (mode === 'enqueue' && current?.activity?.control && !current.activity.terminal)
    return planOutcome(world, 'chosenActivityActive');
  const prior =
    mode === 'enqueue' && current?.status === 'active'
      ? current.steps.map((step) => step.command)
      : [];
  const indexed = indexPlanCommands([...prior, ...commands]);
  if (!indexed) return planOutcome(world, 'invalidOutputs');
  const queuedStep = (command: PlannedCommand): PlanStep => {
    const step: PlanStep = {
      id: command.id,
      command: cloneValue(command),
      targetEpisodes: captureActionTargets(world, command.actorId, [command]),
      status: 'queued',
      ...(goalId ? { reasons: { goalIds: [goalId], independent: false } } : {}),
    };
    // The native queue stores a sole-product binding on the step. Keep named
    // ports, quantities and other domain-only bindings on the command.
    // native/simulation/src/plans/previous_item.rs
    if (
      'itemFromStep' in step.command &&
      (step.command.type === 'eat' || step.command.type === 'equip') &&
      step.command.outputPort === undefined &&
      step.command.quantity === undefined &&
      suppliesPlanItem(indexed.get(step.command.itemFromStep)!)
    ) {
      const { itemFromStep, ...template } = step.command;
      step.itemFromStep = itemFromStep;
      step.command = { ...template, type: step.command.type, itemId: itemFromStep };
    }
    return step;
  };
  if (
    mode === 'enqueue' &&
    current &&
    current.status !== 'completed' &&
    current.status !== 'cancelled'
  ) {
    if (current.status === 'blocked') return planOutcome(world, 'planBlocked');
    if (current.steps.length + commands.length > AGENCY_LIMITS.steps)
      return planOutcome(world, 'frontierFull');
    invalidateActivitySelection(current);
    current.steps.push(...commands.map(queuedStep));
    current.revision++;
  } else {
    if (mode === 'replace') stopCurrentWork(world, commands[0]!.actorId);
    else if (mode === 'interrupt') {
      const refused = suspendCurrentWork(world, commands[0]!.actorId);
      if (refused) return refused;
    }
    if (agency.plan) retirePlan(world, actor);
    agency.plan = {
      id,
      revision: (current?.revision ?? 0) + 1,
      status: 'active',
      intactSelection: true,
      steps: commands.map(queuedStep),
    };
  }
  agency.revision++;
  // Queued edits are new execution intent too, even before any physical step starts.
  // docs/architecture.md#action-fulfillment-and-revision-approval
  actor.planGeneration++;
  return {
    ...planOutcome(world, 'queued', true),
    planId: agency.plan!.id,
  };
}
/** Move a finished or cancelled frontier's steps into bounded history. */
function retirePlan(world: WorldState, actor: ActorComponent, actorId?: string): void {
  const current = actor.agency.plan;
  if (!current) return;
  cancelPlan(world, actor, actorId);
  actor.agency.history.push(...current.steps.map(cloneValue));
  actor.agency.history = actor.agency.history.slice(-AGENCY_LIMITS.history);
  // Retirement consumes the frontier; replacement must not archive it again.
  actor.agency.plan = null;
}
/** Explicit replacement follows native cancellation: spent inputs are never refunded, and
 * work that was paused for later resumption is discarded too. */
export function stopCurrentWork(world: WorldState, actorId: string): void {
  const actor = entityGet(world.entities, actorId)!.actor!;
  retirePlan(world, actor, actorId);
  discardSuspended(world, actor, actorId);
  if (actor.action) {
    endActivity(
      world,
      actorId,
      actor.action.id,
      outcome(false, 'cancelled', 'Replaced by newly chosen work; committed effects remain.'),
    );
    releaseInvocationResources(world, actor.action.id);
    actor.action = null;
    actor.planGeneration++;
  }
}
/** End only the captured opponent's unfinished work within its exact admitted
 * plan. Other current work and other participants' actions retain their owners. */
export function stopOwnedOffense(
  world: WorldState,
  actorId: string,
  targetId: string,
  targetLife: number,
  owned: { invocationId: string; planId?: string },
): void {
  const entity = entityGet(world.entities, actorId)!,
    actor = entity.actor!,
    agency = actor.agency;
  const matches = (command: PlannedCommand | Command) =>
    ['strike', 'hunt', 'aim', 'shoot-once'].includes(command.type) &&
    'targetId' in command &&
    command.targetId === targetId;
  const stopped = outcome(
    false,
    'cancelled',
    'Stopped this unfinished attack; committed costs and released effects remain.',
  );
  const stopAction = () => {
    if (!actor.action || actor.action.strikePhase === 'recovery') return;
    const outward = selectedOutwardBodyActivity(world, entity);
    const memoryId = endActivity(world, actorId, actor.action.id, stopped);
    releaseInvocationResources(world, actor.action.id);
    actor.action = null;
    actor.planGeneration++;
    // Actual attack preparation ended even when its private controller emits no
    // narrative event. Every cancellation caller shares this mutation owner.
    // docs/projects/bookkeeping-simplification-tech-design.md#bk29-e--remove-generic-animal-announcements-and-private-invalidation
    recordSemanticChange(world, {
      kind: 'state',
      entityId: actorId,
      field: 'behavior',
      outwardChange: outward !== selectedOutwardBodyActivity(world, entity),
    });
    return memoryId;
  };
  for (const plan of [agency.plan, agency.suspended]) {
    if (!plan || plan.id !== owned.planId || !['active', 'blocked'].includes(plan.status)) continue;
    cancelActivityCommands(world, actorId, plan, matches);
    for (const step of plan.steps) {
      if (!['queued', 'running', 'blocked'].includes(step.status) || !matches(step.command))
        continue;
      if (
        actor.action &&
        actor.action.id === step.actionId &&
        actor.action.strikePhase === 'recovery'
      )
        continue;
      if (
        actor.action &&
        actor.action.id === step.actionId &&
        attackSubject(actor.action)?.life === targetLife
      )
        step.resultEvidence = stopAction();
      else if (step.actionId)
        step.resultEvidence = endActivity(world, actorId, step.actionId, stopped);
      step.status = 'cancelled';
      step.outcome = { ...stopped };
      invalidateActivitySelection(plan);
    }
    if (
      !plan.steps.some((step) => ['queued', 'running', 'blocked'].includes(step.status)) &&
      !plan.activity?.pending.length
    ) {
      plan.status = 'cancelled';
      if (plan === agency.suspended) discardSuspended(world, actor, actorId);
    }
    plan.revision++;
    agency.revision++;
  }
  if (
    actor.action?.id === owned.invocationId &&
    attackSubject(actor.action)?.id === targetId &&
    attackSubject(actor.action)?.life === targetLife
  )
    stopAction();
}
export function ownedOffenseContinues(
  world: WorldState,
  actorId: string,
  targetId: string,
  targetLife: number,
  owned: { invocationId: string; planId?: string },
): boolean {
  const actor = entityGet(world.entities, actorId)?.actor;
  if (!actor) return false;
  if (
    actor.action?.id === owned.invocationId &&
    attackSubject(actor.action)?.id === targetId &&
    attackSubject(actor.action)?.life === targetLife
  )
    return true;
  const matches = (command: PlannedCommand | Command) =>
    ['strike', 'hunt', 'aim', 'shoot-once'].includes(command.type) &&
    'targetId' in command &&
    command.targetId === targetId;
  for (const plan of [actor.agency.plan, actor.agency.suspended]) {
    if (!plan || plan.id !== owned.planId || !['active', 'blocked'].includes(plan.status)) continue;
    if (
      plan.steps.some(
        (step) => ['queued', 'running', 'blocked'].includes(step.status) && matches(step.command),
      ) ||
      (plan.activity &&
        hasPendingActivityCommand(plan.activity, actorId, matches, activityCommandSyntax(world)))
    )
      return true;
  }
  return false;
}
/** Why the current native work cannot stop at a safe boundary, if it cannot. Families that
 * already spent inputs or committed a strike finish or are replaced instead; nothing is
 * refunded and no progress is invented. docs/action-capabilities.md#15-resource-claims-interruption-and-timing
 */
export function pauseRefusal(world: WorldState, action: ActorComponent['action']): string | null {
  if (!action) return null;
  if (action.type === 'status-effect') return selectedOrdinaryActionRules(world).plan.pauseState;
  if (
    action.strikePhase ||
    (nativeActionMeaning(action.type)?.unpausableWhileWorking && action.stage === 'working')
  )
    return selectedOrdinaryActionRules(world).plan.pauseAttack;
  if (action.stage === 'working' && action.consumed.length)
    return selectedOrdinaryActionRules(world).plan.pauseMaterials;
  return null;
}

/** Read the same pause boundary used at commit, before offering an interruption. */
export function suspensionProblem(world: WorldState, actorId: string): Outcome | null {
  const actor = entityGet(world.entities, actorId)?.actor;
  if (!actor) return planOutcome(world, 'actorUnavailable');
  const plan = actor.agency.plan;
  if (!plan || plan.status !== 'active')
    return actor.action ? planOutcome(world, 'notChosenPlan') : null;
  if (actor.agency.suspended) return planOutcome(world, 'alreadyPaused');
  const running = plan.steps.find((step) => step.status === 'running');
  if (actor.action && running?.actionId !== actor.action.id)
    return planOutcome(world, 'notChosenPlan');
  const refusal = pauseRefusal(world, actor.action);
  if (refusal) return outcome(false, 'cannot-pause', refusal);
  if (running && !isSafeRecordId(`${running.id}:r${plan.revision}`))
    return planOutcome(world, 'pauseTooOften');
  return null;
}

/** Pause the current frontier for other work. The running step stops at a safe boundary and
 * is re-queued to restart from scratch later: effects already committed stay, elapsed work
 * on that step is not kept. One paused frontier at most. */
export function suspendCurrentWork(world: WorldState, actorId: string): Outcome | null {
  const actor = entityGet(world.entities, actorId)!.actor!;
  const problem = suspensionProblem(world, actorId);
  if (problem) return problem;
  const plan = actor.agency.plan;
  if (!plan || plan.status !== 'active') return null;
  const running = plan.steps.findIndex((step) => step.status === 'running');
  const step = running >= 0 ? plan.steps[running]! : undefined;
  if (plan.activity?.control) plan.activity.interrupted = true;
  const restartId = step && `${step.id}:r${plan.revision}`;
  if (actor.action) {
    if (step)
      step.resultEvidence = endActivity(
        world,
        actorId,
        actor.action.id,
        planOutcome(world, 'pausedStep'),
      );
    releaseInvocationResources(world, actor.action.id);
    actor.action = null;
  }
  if (step && restartId) {
    invalidateActivitySelection(plan);
    actor.agency.history.push({
      ...cloneValue(step),
      status: 'cancelled',
      outcome: planOutcome(world, 'pausedRestart'),
    });
    actor.agency.history = actor.agency.history.slice(-AGENCY_LIMITS.history);
    const {
      actionId: _action,
      outcome: _outcome,
      resultEvidence: _memory,
      ...rest
    } = cloneValue(step);
    plan.steps[running] = {
      ...rest,
      id: restartId,
      command: { ...rest.command, id: restartId },
      status: 'queued',
    };
    // Later steps that use this step's item follow the restarted step.
    for (const other of plan.steps) {
      if ('itemFromStep' in other.command && other.command.itemFromStep === step.id)
        other.command = { ...other.command, itemFromStep: restartId };
      if (other.itemFromStep === step.id) {
        const command = bindResultItem(other.command, restartId);
        if (command) {
          other.itemFromStep = restartId;
          other.command = command;
        }
      }
    }
  }
  plan.revision++;
  actor.agency.suspended = plan;
  actor.agency.plan = null;
  actor.agency.revision++;
  actor.planGeneration++;
  return null;
}

/** Entity references among an activity's bindings. Learned methods also bind spoken text,
 * which is not an entity and must not be checked as one. */
function activityObjectBindings(world: WorldState, plan: ActorPlan): string[] {
  const activity = plan.activity;
  if (!activity) return [];
  const root =
    activity.request?.root ?? world.actionExperience.methods[activity.methodId ?? '']?.root;
  return root ? activityEntityReferences(root, activity.bindings) : [];
}

export function permitsPlanReasons(
  reasons: StepReasons | undefined,
  goals: readonly ActorGoal[],
  allowPaused = false,
): boolean {
  return (
    !reasons ||
    reasons.independent ||
    reasons.goalIds.some((id) =>
      goals.some(
        (goal) =>
          goal.id === id && (goal.status === 'active' || (allowPaused && goal.status === 'paused')),
      ),
    )
  );
}

/** Shared identity/goal checks for automatic and explicitly chosen return. */
function suspendedWorkReason(world: WorldState, actorId: string, paused: ActorPlan): string | null {
  const actor = entityGet(world.entities, actorId)!.actor!;
  const next = paused.steps.find((step) => step.status === 'queued');
  const reasons = next ? next.reasons : paused.activity?.reasons;
  const objects = activityObjectBindings(world, paused);
  const changed = paused.steps.find(
    (step) =>
      step.status === 'queued' &&
      !('itemFromStep' in step.command) &&
      !actionTargetsCurrent(world, actorId, [step.command], step.targetEpisodes),
  );
  return !permitsPlanReasons(reasons, actor.agency.goals, true)
    ? selectedOrdinaryActionRules(world).plan.inactiveGoalReason
    : changed
      ? selectedOrdinaryActionRules(world).plan.changedTargetReason
      : objects.some(
            (id) => !entityHas(world.entities, id) || entityGet(world.entities, id)!.retirement,
          )
        ? selectedOrdinaryActionRules(world).plan.missingObjectReason
        : null;
}
export function suspendedWorkProblem(
  world: WorldState,
  actorId: string,
  planId: string,
  revision: number,
): Outcome | null {
  const paused = entityGet(world.entities, actorId)?.actor?.agency.suspended;
  if (!paused || paused.id !== planId || paused.revision !== revision)
    return planOutcome(world, 'stalePaused');
  const reason = suspendedWorkReason(world, actorId, paused);
  return reason
    ? outcome(
        false,
        'resume-refused',
        `${selectedOrdinaryActionRules(world).plan.resumeRefusedPrefix}${reason}`,
      )
    : null;
}
/** Called only after complete remaining-step preflight by the native command owner.
 * End the intervention without discarding the saved frontier or committed effects. */
export function resumeWorkByChoice(world: WorldState, actorId: string): void {
  const actor = entityGet(world.entities, actorId)!.actor!;
  if (actor.action) {
    endActivity(world, actorId, actor.action.id, planOutcome(world, 'returnedFromIntervention'));
    releaseInvocationResources(world, actor.action.id);
    actor.action = null;
  }
  resumeSuspended(world, actorId);
}

/** After the interrupting work ends, revalidate and reinstate the paused frontier. An
 * invalid resumption becomes an explicit blocked plan, never a silent retarget. */
function resumeSuspended(world: WorldState, actorId: string): void {
  const actor = entityGet(world.entities, actorId)!.actor!;
  const paused = actor.agency.suspended!;
  actor.agency.suspended = null;
  // Plan revisions keep increasing across the interrupting plan, so a decision made while
  // that plan ran can never match the resumed one.
  const latest = Math.max(paused.revision, actor.agency.plan?.revision ?? 0);
  if (actor.agency.plan) retirePlan(world, actor, actorId);
  const name =
    paused.activity?.request?.name ??
    world.actionExperience.methods[paused.activity?.methodId ?? '']?.name ??
    paused.steps.find((step) => step.status === 'queued')?.command.purpose ??
    selectedOrdinaryActionRules(world).plan.pausedWorkName;
  const reason = suspendedWorkReason(world, actorId, paused);
  const changed = paused.steps.find(
    (step) =>
      step.status === 'queued' &&
      !('itemFromStep' in step.command) &&
      !actionTargetsCurrent(world, actorId, [step.command], step.targetEpisodes),
  );
  paused.status = reason ? 'blocked' : 'active';
  if (reason && paused.activity)
    paused.activity.reason = `${selectedOrdinaryActionRules(world).plan.resumeRefusedPrefix}${reason}`;
  else if (reason) {
    // A plain plan records the reason on the step whose target changed, or otherwise on
    // the step that would have run next.
    const next =
      (reason === selectedOrdinaryActionRules(world).plan.changedTargetReason
        ? changed
        : undefined) ?? paused.steps.find((step) => step.status === 'queued');
    if (next) {
      next.status = 'blocked';
      next.outcome = outcome(
        false,
        'resume-refused',
        `${selectedOrdinaryActionRules(world).plan.resumeRefusedPrefix}${reason}`,
      );
    }
  }
  paused.revision = latest + 1;
  actor.agency.plan = paused;
  actor.agency.revision++;
  actor.planGeneration++;
  recordPlanResult(world, actorId, paused, {
    parts: [
      person(actorId, 'possessive'),
      reason
        ? planText(world, 'resumeBlocked', { name, reason })
        : planText(world, 'resumed', { name }),
    ],
  });
}

/** Plan-control results use the same personal memory owner as physical outcomes. */
export function recordPlanResult(
  world: WorldState,
  actorId: string,
  plan: ActorPlan,
  summary: string | Narration,
): void {
  linkPlanResult(
    world,
    actorId,
    plan,
    accountResultEvidence(
      appendMemory(world, actorId, {
        kind: 'episode',
        source: 'internal',
        importance: selectedOrdinaryActionRules(world).plan.controlImportance,
        entityIds: [actorId],
        summary,
      }),
    ),
  );
}
/** Retain existing personal evidence without writing a second account of the occurrence. */
export function linkPlanResult(
  world: WorldState,
  actorId: string,
  plan: ActorPlan,
  evidenceId: ResultEvidence | undefined,
): void {
  plan.resultEvidence = evidenceId;
  entityGet(world.entities, actorId)!.actor!.agency.lastResultEvidence = evidenceId;
}

/** Cancellation and suspended-work discard share one terminal report. The marker
 * prevents retiring the same watch later from inventing a second result. */
function summarizeStoppedActivity(
  world: WorldState,
  plan: ActorPlan,
  actorId?: string,
  reason?: string,
): void {
  const execution = plan.activity;
  const ownerId = actorId ?? plan.steps[0]?.command.actorId;
  if (!execution?.control) {
    if (ownerId)
      recordPlanResult(world, ownerId, plan, {
        parts: [
          person(ownerId, 'possessive'),
          planText(world, 'stoppedSummary', {
            time: world.simTime,
            queued: plan.steps.filter((step) => !step.actionId).length,
          }),
        ],
      });
    return;
  }
  if (execution.terminal) return;
  execution.pending = [];
  execution.terminal = true;
  execution.reason =
    reason ??
    'The chosen activity was stopped. Completed transfers remain in their actual destination.';
  if (ownerId) {
    recordPlanResult(
      world,
      ownerId,
      plan,
      `${execution.request?.name ?? 'Chosen activity'}: ${execution.reason}${execution.control.kind === 'counted' ? ` Used ${execution.spent ?? 0} selected units in ${execution.attempts ?? 0} attempts.` : ''} The chosen stopping time was simulation time ${execution.control.deadline}.${execution.interrupted ? ' Attendance was interrupted.' : ''}`,
    );
  }
}

/** An explicit stop ends paused work too; nothing of it resumes. The paused
 * watch's terminal report must survive discarding its future authority. */
export function discardSuspended(world: WorldState, actor: ActorComponent, actorId?: string): void {
  const paused = actor.agency.suspended;
  if (!paused) return;
  summarizeStoppedActivity(world, paused, actorId);
  actor.agency.suspended = null;
  actor.agency.history.push(
    ...paused.steps.map((step) =>
      step.status === 'queued'
        ? {
            ...cloneValue(step),
            status: 'cancelled' as const,
            outcome: planOutcome(world, 'discardedPaused'),
          }
        : cloneValue(step),
    ),
  );
  actor.agency.history = actor.agency.history.slice(-AGENCY_LIMITS.history);
  actor.agency.revision++;
}

export function cancelPlan(
  world: WorldState,
  actor: ActorComponent,
  actorId?: string,
  summarizeControl = true,
): void {
  const plan = actor.agency.plan;
  if (!plan || plan.status === 'completed' || plan.status === 'cancelled') return;
  invalidateActivitySelection(plan);
  for (const step of plan.steps)
    if (step.status === 'queued' || step.status === 'running') {
      if (actor.action && step.actionId === actor.action.id) {
        releaseInvocationResources(world, actor.action.id);
        actor.action = null;
        actor.planGeneration++;
      }
      if (step.actionId)
        step.resultEvidence = endActivity(
          world,
          step.command.actorId,
          step.actionId,
          planOutcome(world, 'cancelledStep'),
        );
      step.status = 'cancelled';
      step.outcome = planOutcome(world, 'cancelledStep');
    }
  plan.status = 'cancelled';
  if (summarizeControl) summarizeStoppedActivity(world, plan, actorId);
  plan.revision++;
  actor.agency.revision++;
  actor.planGeneration++;
}
export function finishPlanAction(
  world: WorldState,
  actorId: string,
  actionId: string,
  result: Outcome,
): void {
  finishSemanticWork(world, actorId, actionId);
  // Native movement can finish silently, including just inside its arrival
  // tolerance before a forecast deadline. Refresh its action/rate inputs even
  // without a plan or outward event; unrelated participants keep their forecasts.
  recordSemanticChange(world, { kind: 'state', entityId: actorId, field: 'behavior' });
  const resultEvidence = endActivity(world, actorId, actionId, result);
  releaseInvocationResources(world, actionId);
  const actor = entityGet(world.entities, actorId)!.actor!;
  const plan = actor.agency.plan;
  const step = plan?.steps.find(
    (entry) => entry.status === 'running' && entry.actionId === actionId,
  );
  if (!step) return;
  if (
    step.activityKey &&
    plan!.activity?.control?.kind === 'counted' &&
    plan!.activity!.control.budget.command === step.command.type
  ) {
    const ceiling =
      'itemFromStep' in step.command ? undefined : activitySpendCeiling(world, step.command);
    if (
      ceiling === undefined ||
      (result.ok && result.spent === undefined) ||
      (result.spent !== undefined &&
        (!Number.isSafeInteger(result.spent) ||
          result.spent < 0 ||
          result.spent > ceiling ||
          (plan!.activity.spent ?? 0) + result.spent > plan!.activity.control!.budget.maximumSpent))
    )
      throw new Error('Counted activity completion violated its trusted spending contract.');
    if (result.ok) plan!.activity.spent = (plan!.activity.spent ?? 0) + result.spent!;
  }
  step.resultEvidence =
    resultEvidence ??
    (!occurrenceFor(world, actorId, actionId)
      ? accountResultEvidence(
          appendMemory(world, actorId, {
            kind: 'episode',
            source: 'internal',
            importance: selectedOrdinaryActionRules(world).plan.resultImportance,
            entityIds: [actorId],
            summary: planText(world, 'fallbackResultSummary', {
              purpose: step.command.purpose ?? step.command.type,
              status: result.ok
                ? selectedOrdinaryActionRules(world).plan.completedResult
                : selectedOrdinaryActionRules(world).plan.refusedResult,
              message: result.message,
              code: result.code,
            }),
          }),
        )
      : undefined);
  actor.agency.lastResultEvidence = step.resultEvidence;
  step.outcome = result;
  const quantity = plan!.activity?.request?.quantity;
  if (
    quantity &&
    step.activityKey &&
    result.ok &&
    step.command.type === quantity.command &&
    (quantity.command !== 'eat' || result.code === 'ate')
  )
    plan!.activity!.completedUnits = (plan!.activity!.completedUnits ?? 0) + 1;
  // Key outputs by the producing node, never by whichever node ran last: a step queued
  // outside the activity must not overwrite an activity output binding.
  if (plan!.activity && step.activityKey)
    plan!.activity.outputs[step.activityKey] = cloneValue(result.outputs ?? []);
  if (!result.ok && plan!.activity) plan!.activity.reason = result.message;
  step.status = result.ok ? 'completed' : 'blocked';
  if (plan!.intactSelection) {
    if (!result.ok || !selectedActivityReceipt(world, actorId, plan!.id, step.id))
      invalidateActivitySelection(plan!);
  }
  if (!result.ok && plan!.activity?.control) {
    summarizeStoppedActivity(
      world,
      plan!,
      actorId,
      `${result.message} Completed transfers remain in their actual destination.`,
    );
  }
  plan!.status = retireReasonlessInvocation(plan!)
    ? 'cancelled'
    : !result.ok
      ? 'blocked'
      : (!plan!.activity || !plan!.activity.pending.length) &&
          // Ending exact consent may cancel only part of a mixed frontier. Those
          // steps remain unsuccessful history, but cannot keep finished work active.
          plan!.steps.every((entry) => entry.status === 'completed' || entry.status === 'cancelled')
        ? 'completed'
        : 'active';
  if (plan!.status === 'completed') closeActivitySelection(world, actorId, plan!);
  else if (plan!.status !== 'active') invalidateActivitySelection(plan!);
  plan!.revision++;
  actor.agency.revision++;
  // Exact action results already belong to personal memories. The plan retains references,
  // not another narrative of the same effects. Goal completion remains actor-declared.
}
/** The command has settled its isolated effects/refusal before the frontier
 * records that attempt. Immediate results share the ordinary action finisher. */
export function recordPlanDispatch(
  world: WorldState,
  actorId: string,
  stepId: string,
  result: Outcome,
): void {
  const actor = entityGet(world.entities, actorId)!.actor!;
  const step = actor.agency.plan!.steps.find((entry) => entry.id === stepId)!;
  step.status = 'running';
  step.actionId = actor.action?.id ?? stepId;
  step.outcome = result;
  actor.agency.plan!.revision++;
  actor.agency.revision++;
  if (!result.ok || !actor.action) finishPlanAction(world, actorId, step.actionId, result);
}

export function readyPlanStep(world: WorldState, actorId: string): PlanStep | undefined {
  const actor = entityGet(world.entities, actorId)!.actor!;
  // Paused work resumes once the interrupting frontier has ended, whatever its outcome.
  if (actor.agency.suspended && !actor.action && actor.agency.plan?.status !== 'active')
    resumeSuspended(world, actorId);
  const plan = actor.agency.plan;
  if (!plan || plan.status !== 'active') return;
  reconcileActivityControl(world, actorId, plan);
  if (plan.status !== 'active') return;
  const running = plan.steps.find((step) => step.status === 'running');
  if (running && running.actionId !== actor.action?.id)
    finishPlanAction(world, actorId, running.actionId!, planOutcome(world, 'interruptedStep'));
  if (
    plan.status !== 'active' ||
    actor.action ||
    !actor.alive ||
    actor.incapacitated ||
    capabilityBlocked(world, entityGet(world.entities, actorId), 'actions')
  )
    return;
  const next =
    plan.steps.find((step) => step.status === 'queued') ?? activityFrontier(world, actorId, plan);
  if (next && !permitsPlanReasons(next.reasons, actor.agency.goals)) return;
  const targetId = next && 'targetId' in next.command ? next.command.targetId : undefined;
  const target = targetId ? entityGet(world.entities, targetId) : undefined;
  const seen = target && supportedPosition(target);
  if (seen && seesEntity(world, entityGet(world.entities, actorId)!, target))
    rememberSighting(world, actorId, target.id, seen);
  return next;
}
export function validateAgency(world: WorldState): void {
  for (const entity of entityValues(world.entities)) {
    if (!entity.actor) continue;
    const action = entity.actor.action;
    if (
      action?.type === 'follow' &&
      (!action.follow ||
        !isSafeRecordId(action.targetId) ||
        !Number.isSafeInteger(action.targetLife) ||
        action.targetLife! < 0 ||
        !Number.isFinite(action.follow.distance) ||
        action.follow.distance <= 0 ||
        (!action.follow.complete && action.follow.distance < FOLLOW_RULES.minimumDistance) ||
        action.follow.distance > FOLLOW_RULES.maximumDistance ||
        !Number.isFinite(action.follow.nextRepathAt) ||
        action.follow.nextRepathAt < 0 ||
        (action.follow.lastObservedPosition !== undefined &&
          !finitePoint(action.follow.lastObservedPosition)) ||
        (action.follow.lastSeen !== undefined &&
          (!validPlacePoint(action.follow.lastSeen.point) ||
            !Number.isFinite(action.follow.lastSeen.at))) ||
        (action.follow.travelHeading !== undefined &&
          !Number.isFinite(action.follow.travelHeading)) ||
        (action.follow.episode !== undefined && !isSafeRecordId(action.follow.episode)) ||
        (action.follow.relation !== undefined &&
          !['behind', 'beside'].includes(action.follow.relation)) ||
        (action.follow.side !== undefined && ![1, -1].includes(action.follow.side)) ||
        (action.follow.onLost !== undefined && action.follow.onLost !== 'last-seen') ||
        (action.follow.pursuing !== undefined &&
          (action.follow.pursuing !== true || !action.follow.lastSeen)) ||
        (action.follow.until !== undefined && !Number.isFinite(action.follow.until)) ||
        (action.follow.complete !== undefined &&
          (action.follow.complete !== true ||
            action.follow.until === undefined ||
            action.follow.relation !== undefined ||
            action.follow.onLost !== undefined)))
    )
      throw new Error('Invalid saved follow activity.');
    const agency = entity.actor.agency;
    if (
      agency?.places !== undefined &&
      (!Array.isArray(agency.places) ||
        agency.places.length > AGENCY_LIMITS.places ||
        new Set(agency.places.map((place) => place.subjectId)).size !== agency.places.length ||
        agency.places.some(
          (place) =>
            !isSafeRecordId(place.subjectId) ||
            typeof place.label !== 'string' ||
            !place.label.trim() ||
            place.label.length > 120 ||
            !(place.episode === null || isSafeRecordId(place.episode)) ||
            !validPlacePoint(place.point) ||
            !Number.isFinite(place.at),
        ))
    )
      throw new Error('Invalid saved remembered places.');
    if (
      !agency ||
      (agency.lastResultEvidence !== undefined &&
        !validResultEvidence(agency.lastResultEvidence, entity.id)) ||
      !Array.isArray(agency.attempts) ||
      agency.attempts.length > AGENCY_LIMITS.attempts ||
      !Number.isSafeInteger(agency.revision) ||
      agency.revision < 0 ||
      !Array.isArray(agency.goals) ||
      !Array.isArray(agency.history) ||
      agency.history.length > 32 ||
      'goal' in entity.actor ||
      'goals' in entity.actor
    )
      throw new Error('Incompatible or invalid development agency state.');
    if (new Set(agency.attempts.map((attempt) => attempt.id)).size !== agency.attempts.length)
      throw new Error('Duplicate saved unlisted intent identities.');
    for (const attempt of agency.attempts) {
      if (
        !isSafeRecordId(attempt.id) ||
        typeof attempt.description !== 'string' ||
        !attempt.description.trim() ||
        attempt.description.length > AGENCY_LIMITS.attemptCharacters ||
        typeof attempt.normalized !== 'string' ||
        attempt.normalized !== normalizeAttempt(attempt.description) ||
        !(attempt.targetEntityId === null || isSafeRecordId(attempt.targetEntityId)) ||
        (attempt.slots !== undefined &&
          // Shape only at load: a later clock-policy edit must not make a save unloadable;
          // a stopping time the world no longer names is refused when the request is used.
          (!validIntentSlotShape(attempt.slots) || !slotsKey(attempt.slots))) ||
        !['enqueue', 'replace', 'interrupt'].includes(attempt.mode) ||
        !Number.isSafeInteger(attempt.manifestRevision) ||
        attempt.manifestRevision < 1 ||
        !['needs-interpretation', 'awaiting-confirmation'].includes(attempt.status) ||
        (attempt.resolution !== undefined &&
          (attempt.status !== 'needs-interpretation' || !validActionResolution(attempt.resolution)))
      )
        throw new Error('Invalid saved unlisted attempt.');
      if (attempt.status === 'awaiting-confirmation') {
        const a = attempt.alternative;
        if (
          !a ||
          (a.targetEpisodes !== undefined && !validActionTargets(a.targetEpisodes)) ||
          !validActionFulfillment(a.fulfillment) ||
          a.fulfillment.verdict !== 'confirm' ||
          a.fulfillment.requested !== attempt.description ||
          a.mode !== attempt.mode ||
          !['enqueue', 'replace', 'interrupt'].includes(a.mode) ||
          !Number.isSafeInteger(a.expectedPlan) ||
          a.expectedPlan < 0 ||
          !validAlternativeCommands(a.commands, entity.id, activityCommandSyntax(world))
        )
          throw new Error('Invalid saved action alternative.');
      }
    }
    const ids = new Set<string>();
    for (const goal of agency.goals) {
      const firstReview = goal.reviewAt ?? goal.timing?.defaultAt;
      if (
        !isSafeRecordId(goal.id) ||
        ids.has(goal.id) ||
        !Number.isSafeInteger(goal.revision) ||
        goal.revision < 0 ||
        typeof goal.objective !== 'string' ||
        !goal.objective.trim() ||
        goal.objective.length > 500 ||
        (goal.details !== undefined && (!goal.details || !validGoalDetailsEdit(goal.details))) ||
        !['active', 'paused', 'completed', 'abandoned'].includes(goal.status) ||
        !['creator', 'actor', 'player', 'god'].includes(goal.author) ||
        !isSafeRecordId(goal.sourceId) ||
        !(goal.parentId === null || isSafeRecordId(goal.parentId)) ||
        !(goal.completion === null || goal.completion === 'actor-declared') ||
        (goal.reviewWhilePaused !== undefined &&
          (goal.reviewWhilePaused !== true ||
            goal.status !== 'paused' ||
            goal.reviewAt === undefined)) ||
        (goal.reviewAt !== undefined &&
          (!Number.isFinite(goal.reviewAt) || goal.reviewAt < 0 || terminal(goal))) ||
        (goal.timing !== undefined && (!validAdoptedGoalTiming(goal.timing) || terminal(goal))) ||
        (goal.reviewEverySeconds !== undefined &&
          (firstReview === undefined ||
            !Number.isFinite(firstReview + goal.reviewEverySeconds) ||
            firstReview + goal.reviewEverySeconds <= firstReview)) ||
        !validDeferredGoalReview(goal, firstReview, world.simTime)
      )
        throw new Error('Invalid saved goal.');
      ids.add(goal.id);
    }
    const validReasons = (reasons: StepReasons, current = false): boolean =>
      typeof reasons.independent === 'boolean' &&
      Array.isArray(reasons.goalIds) &&
      new Set(reasons.goalIds).size === reasons.goalIds.length &&
      reasons.goalIds.every((id) => isSafeRecordId(id) && (!current || ids.has(id)));
    const byId = new Map(agency.goals.map((goal) => [goal.id, goal]));
    const done = new Set<string>();
    for (const goal of agency.goals) {
      const visiting = new Set<string>();
      let cursor: ActorGoal | undefined = goal;
      while (cursor && !done.has(cursor.id)) {
        if (visiting.has(cursor.id)) throw new Error('Cyclic saved goal.');
        visiting.add(cursor.id);
        if (!cursor.parentId) break;
        if (terminal(cursor)) throw new Error('Ended goal has a current parent.');
        cursor = byId.get(cursor.parentId);
        if (!cursor || terminal(cursor)) throw new Error('Missing current goal parent.');
      }
      for (const id of visiting) done.add(id);
    }
    if (
      agency.suspended &&
      (agency.suspended.status !== 'active' ||
        agency.suspended.steps.some((step) => step.status === 'running'))
    )
      throw new Error('Invalid saved paused work.');
    for (const plan of [agency.plan, agency.suspended ?? null]) {
      if (
        plan &&
        (!isSafeRecordId(plan.id) ||
          (plan.resultEvidence !== undefined &&
            !validResultEvidence(plan.resultEvidence, entity.id)) ||
          !Number.isSafeInteger(plan.revision) ||
          plan.revision < 1 ||
          !['active', 'blocked', 'completed', 'cancelled'].includes(plan.status) ||
          !Array.isArray(plan.steps) ||
          (plan.intactSelection !== undefined && plan.intactSelection !== true) ||
          (plan.intactSelection &&
            (plan.status !== 'active' ||
              plan.steps.some((step) => ['blocked', 'cancelled'].includes(step.status)))) ||
          (!plan.activity && plan.steps.length < 1) ||
          (plan.activity?.reasons !== undefined && !validReasons(plan.activity.reasons, true)) ||
          plan.steps.length > AGENCY_LIMITS.steps)
      )
        throw new Error('Invalid saved plan.');
      if (
        plan &&
        (new Set(plan.steps.map((step) => step.id)).size !== plan.steps.length ||
          plan.steps.filter((step) => step.status === 'running').length > 1 ||
          plan.steps.some(
            (step) => step.reasons !== undefined && !validReasons(step.reasons, true),
          ))
      )
        throw new Error('Invalid saved step identities or concurrent work.');
      if (
        plan &&
        ['active', 'blocked'].includes(plan.status) &&
        plan.steps.some(
          (step) =>
            ['queued', 'running', 'blocked'].includes(step.status) &&
            !nativeCommandSupported(world, step.command.type),
        )
      )
        throw new Error('Saved pending work requires its installed action support.');
      if (
        plan &&
        (!indexPlanCommands(plan.steps.map((step) => step.command)) ||
          plan.steps.some(
            (step, at) =>
              step.itemFromStep !== undefined &&
              ['queued', 'running', 'blocked'].includes(step.status) &&
              !plan.steps
                .slice(0, at)
                .some((prior) => prior.id === step.itemFromStep && suppliesPlanItem(prior.command)),
          ))
      )
        throw new Error('Invalid saved plan output references.');
    }
    for (const step of [
      ...(agency.plan?.steps ?? []),
      ...(agency.suspended?.steps ?? []),
      ...agency.history,
    ]) {
      if (
        (step.resultEvidence !== undefined &&
          !validResultEvidence(step.resultEvidence, entity.id)) ||
        (step.targetEpisodes !== undefined && !validActionTargets(step.targetEpisodes)) ||
        !isSafeRecordId(step.id) ||
        !isPlannedCommand(step.command, activityCommandSyntax(world)) ||
        (step.itemFromStep !== undefined &&
          (!(step.command.type === 'equip' || step.command.type === 'eat') ||
            !isSafeRecordId(step.itemFromStep) ||
            !('itemId' in step.command) ||
            step.command.itemId !== step.itemFromStep ||
            step.activityKey !== undefined)) ||
        (step.command.chosenPurpose !== undefined &&
          !validResponsePurpose(step.command.chosenPurpose)) ||
        step.command.id !== step.id ||
        step.command.actorId !== entity.id ||
        !['queued', 'running', 'completed', 'blocked', 'cancelled'].includes(step.status) ||
        (step.activityKey !== undefined && !isSafeRecordId(step.activityKey)) ||
        (step.status === 'running' && !isSafeRecordId(step.actionId)) ||
        (step.reasons !== undefined && !validReasons(step.reasons)) ||
        (['completed', 'blocked', 'cancelled'].includes(step.status) &&
          (!step.outcome ||
            typeof step.outcome.ok !== 'boolean' ||
            typeof step.outcome.code !== 'string' ||
            typeof step.outcome.message !== 'string'))
      )
        throw new Error('Invalid saved plan step.');
    }
  }
}

function validPlacePoint(point: unknown): point is SurfacePoint {
  return finitePoint(point) && isSafeRecordId((point as SurfacePoint).surfaceId);
}

export function normalizeAttempt(description: string): string {
  return description.normalize('NFKC').toLowerCase().trim().replace(/\s+/gu, ' ');
}

/** Explicit withdrawal/resolution releases a private intent slot, never a physical action.
 * docs/architecture.md#actor-agency-foundation
 */
/** Keep every accepted intention change within the current saved integer domain. */
function attemptRevisionAvailable(actor: ActorComponent): boolean {
  return Number.isSafeInteger(actor.agency.revision + 1);
}
function exhaustedAttemptRevision(): Outcome {
  return outcome(
    false,
    'invalid-attempt',
    'Existing intentions were kept; another change could not be recorded.',
  );
}

export function withdrawAttempt(actor: ActorComponent, id: string): Outcome {
  const index = actor.agency.attempts.findIndex((attempt) => attempt.id === id);
  if (index < 0)
    return outcome(false, 'attempt-unavailable', 'That private intent is no longer pending.');
  if (!attemptRevisionAvailable(actor)) return exhaustedAttemptRevision();
  actor.agency.attempts.splice(index, 1);
  actor.agency.revision++;
  return outcome(true, 'attempt-withdrawn', 'Private intent withdrawn; ongoing work is unchanged.');
}

/** A different amount, tool or recipient is a different request, never a repeat. */
export function sameAttempt(
  attempt: ActorAgency['attempts'][number],
  description: string,
  targetEntityId: string | null = null,
  mode: 'enqueue' | 'replace' | 'interrupt' = 'enqueue',
  slots: IntentSlots | null = null,
): boolean {
  return (
    attempt.normalized === normalizeAttempt(description) &&
    attempt.targetEntityId === targetEntityId &&
    attempt.mode === mode &&
    slotsKey(attempt.slots) === slotsKey(slots)
  );
}

export function resolveAttempt(
  actor: ActorComponent,
  description: string,
  targetEntityId: string | null = null,
  mode: 'enqueue' | 'replace' | 'interrupt' = 'enqueue',
  slots: IntentSlots | null = null,
): void {
  const matching = actor.agency.attempts.filter((attempt) =>
    sameAttempt(attempt, description, targetEntityId, mode, slots),
  );
  for (const pending of matching) withdrawAttempt(actor, pending.id);
}

/** Freeform intent is retained honestly; a missing interpreter is not physical impossibility. */
export function deferAttempt(
  world: WorldState,
  actorId: string,
  id: string,
  description: string,
  targetEntityId: string | null = null,
  mode: 'enqueue' | 'replace' | 'interrupt' = 'enqueue',
  slots: IntentSlots | null = null,
  resolution?: ActionResolution,
): Outcome {
  if (
    !isSafeRecordId(id) ||
    typeof description !== 'string' ||
    !description.trim() ||
    description.length > AGENCY_LIMITS.attemptCharacters ||
    !(targetEntityId === null || isSafeRecordId(targetEntityId)) ||
    !['enqueue', 'replace', 'interrupt'].includes(mode) ||
    (slots !== null && !validIntentSlots(world, slots)) ||
    (resolution !== undefined && !validActionResolution(resolution))
  )
    return outcome(false, 'invalid-attempt', 'An attempt needs 1–500 characters.');
  const actor = entityGet(world.entities, actorId)!.actor!;
  const normalized = normalizeAttempt(description);
  const prior = actor.agency.attempts.find(
    (attempt) =>
      sameAttempt(attempt, description, targetEntityId, mode, slots) &&
      attempt.manifestRevision === world.moduleManifest.revision,
  );
  if (prior) {
    // A fresh plain reason replaces a stale one; a held revision is never downgraded.
    if (
      resolution &&
      prior.status === 'needs-interpretation' &&
      JSON.stringify(prior.resolution) !== JSON.stringify(resolution)
    ) {
      if (!attemptRevisionAvailable(actor)) return exhaustedAttemptRevision();
      prior.resolution = cloneValue(resolution);
      actor.agency.revision++;
    }
    return outcome(
      true,
      'attempt-pending',
      'This intent already awaits interpretation; no action or paid work was repeated.',
    );
  }
  if (actor.agency.attempts.length >= AGENCY_LIMITS.attempts)
    return outcome(false, 'attempt-limit', 'Four unlisted intents already await interpretation.');
  if (actor.agency.attempts.some((attempt) => attempt.id === id))
    return outcome(false, 'attempt-conflict', 'This attempt identity belongs to different intent.');
  if (!attemptRevisionAvailable(actor)) return exhaustedAttemptRevision();
  actor.agency.attempts.push({
    id,
    description: description.trim(),
    normalized,
    targetEntityId,
    ...(slotsKey(slots) ? { slots: cloneValue(slots!) } : {}),
    mode,
    manifestRevision: world.moduleManifest.revision,
    status: 'needs-interpretation',
    ...(resolution ? { resolution: cloneValue(resolution) } : {}),
  });
  actor.agency.revision++;
  return outcome(
    true,
    'attempt-deferred',
    'Intent retained privately without an executable binding; no action was performed or invention admitted.',
  );
}

/** Finite native command families only; saved JSON never installs an executor. */
export function isPhysicalCommand(command: Command): boolean {
  if (
    !command ||
    !isSafeRecordId(command.id) ||
    !isSafeRecordId(command.actorId) ||
    (command.humanInitiated !== undefined && command.humanInitiated !== true)
  )
    return false;
  if (
    'autoEquip' in command &&
    command.autoEquip !== undefined &&
    typeof command.autoEquip !== 'boolean'
  )
    return false;
  switch (command.type) {
    case 'express':
      return (
        isSafeRecordId(command.verb) &&
        (command.targetId === undefined || isSafeRecordId(command.targetId))
      );
    case 'impact-boundary':
      return validBoundaryImpactIntent(nativeOperationFields(command));
    case 'operate-gate': {
      const intent = nativeOperationFields(command);
      return validGateUseIntent(intent);
    }
    case 'place-hearth':
      return validHearthCommand(command);
    case 'assemble': {
      const phase = nativeOperationFields(command);
      return validAssemblyPhase(phase);
    }
    case 'pickup':
      return (
        isSafeRecordId(command.targetId) &&
        (command.itemId === undefined || isSafeRecordId(command.itemId)) &&
        (command.quantity === undefined ||
          (command.itemId !== undefined &&
            Number.isSafeInteger(command.quantity) &&
            command.quantity > 0))
      );
    case 'drop':
      return (
        (command.sources === undefined ||
          validExactInventorySources(command.sources, command.quantity)) &&
        isSafeRecordId(command.itemId) &&
        Number.isSafeInteger(command.quantity) &&
        command.quantity > 0
      );
    case 'transfer-stock':
      return (
        isSafeRecordId(command.sourceId) &&
        isSafeRecordId(command.destinationId) &&
        isSafeRecordId(command.definitionId) &&
        Number.isSafeInteger(command.definitionVersion) &&
        command.definitionVersion > 0 &&
        typeof command.definitionDigest === 'string' &&
        command.definitionDigest.length > 0 &&
        command.definitionDigest.length <= 120 &&
        Number.isSafeInteger(command.quantity) &&
        command.quantity > 0 &&
        Number.isSafeInteger(command.minimumHeld) &&
        command.minimumHeld >= 0
      );
    case 'move':
      return command.approach === undefined
        ? validPlacePoint(command.destination)
        : command.destination === undefined &&
            validApproachGoal(command.approach) &&
            !command.approach.storage;
    case 'evade':
      return validPlacePoint(command.destination);
    case 'follow':
      return (
        isSafeRecordId(command.targetId) &&
        (command.distance === undefined ||
          (Number.isFinite(command.distance) &&
            command.distance > 0 &&
            (command.complete || command.distance >= FOLLOW_RULES.minimumDistance) &&
            command.distance <= FOLLOW_RULES.maximumDistance)) &&
        (command.relation === undefined ||
          ['behind', 'beside', 'left', 'right'].includes(command.relation)) &&
        (command.onLost === undefined || command.onLost === 'last-seen') &&
        (command.until === undefined || (Number.isFinite(command.until) && command.until >= 0)) &&
        (command.complete === undefined ||
          (command.complete === true &&
            command.until !== undefined &&
            command.relation === undefined &&
            command.onLost === undefined))
      );
    case 'gather':
      return (
        isSafeRecordId(command.targetId) &&
        (command.itemId === undefined || isSafeRecordId(command.itemId)) &&
        (command.gatheringMode === undefined ||
          (command.gatheringMode === 'bare-hands' && command.itemId === undefined) ||
          (command.gatheringMode === 'carried-tool' && isSafeRecordId(command.itemId)))
      );
    case 'harvest':
      return isSafeRecordId(command.targetId);
    case 'craft':
      return (
        isSafeRecordId(command.recipeId) &&
        (command.tools === undefined || validManufactureTools(command.tools))
      );
    case 'treat-scar':
      return isSafeRecordId(command.targetId) && isSafeRecordId(command.scarId);
    case 'replenish':
      return isSafeRecordId(command.targetId) && isSafeRecordId(command.attributeId);
    case 'equip':
      return isSafeRecordId(command.itemId);
    case 'eat':
      return command.sourceId === undefined
        ? isSafeRecordId(command.itemId) &&
            command.definitionId === undefined &&
            command.definitionVersion === undefined &&
            command.definitionDigest === undefined &&
            command.bodyPolicyId === undefined &&
            command.bodyPolicyVersion === undefined &&
            command.bodyPolicyDigest === undefined
        : command.itemId === undefined &&
            isSafeRecordId(command.sourceId) &&
            isSafeRecordId(command.definitionId) &&
            Number.isSafeInteger(command.definitionVersion) &&
            command.definitionVersion > 0 &&
            typeof command.definitionDigest === 'string' &&
            command.definitionDigest.length > 0 &&
            command.definitionDigest.length <= 180 &&
            isSafeRecordId(command.bodyPolicyId) &&
            Number.isSafeInteger(command.bodyPolicyVersion) &&
            command.bodyPolicyVersion > 0 &&
            typeof command.bodyPolicyDigest === 'string' &&
            command.bodyPolicyDigest.length > 0 &&
            command.bodyPolicyDigest.length <= 180;
    case 'guard':
      return (
        isSafeRecordId(command.itemId) &&
        (command.targetId !== undefined
          ? isSafeRecordId(command.targetId) && command.facing === undefined
          : typeof command.facing === 'number' && Number.isFinite(command.facing))
      );
    case 'inspect-inventory':
      return (
        (command.containerId === undefined || isSafeRecordId(command.containerId)) &&
        (command.after === undefined || isSafeRecordId(command.after)) &&
        (command.expectedScope === undefined ||
          (typeof command.expectedScope === 'string' && command.expectedScope.length <= 16000)) &&
        (command.expectedRevision === undefined ||
          (Number.isSafeInteger(command.expectedRevision) && command.expectedRevision >= 0))
      );
    case 'feed':
      return (
        isSafeRecordId(command.targetId) &&
        (command.itemId === undefined || isSafeRecordId(command.itemId))
      );
    case 'strike':
      return (
        isSafeRecordId(command.targetId) &&
        isSafeRecordId(command.definitionId) &&
        (command.weaponItemId === undefined || isSafeRecordId(command.weaponItemId))
      );
    case 'aim':
    case 'shoot-once':
      return (
        (command.targetId === undefined ? !!command.aimPoint : isSafeRecordId(command.targetId)) &&
        (command.aimPoint === undefined || finitePoint(command.aimPoint)) &&
        (command.aimPointSubject === undefined ||
          (!!command.aimPoint && validAimPointSubject(command.aimPointSubject))) &&
        (command.type !== 'aim' ||
          command.manualExecution === undefined ||
          command.manualExecution === true) &&
        (command.weaponItemId === undefined || isSafeRecordId(command.weaponItemId)) &&
        (command.ammoItemId === undefined || isSafeRecordId(command.ammoItemId))
      );
    case 'practice-shot':
    case 'hunt':
      return (
        isSafeRecordId(command.targetId) &&
        (command.weaponItemId === undefined || isSafeRecordId(command.weaponItemId)) &&
        (command.ammoItemId === undefined || isSafeRecordId(command.ammoItemId))
      );
    case 'coaching':
      return (
        isSafeRecordId(command.targetId) &&
        isSafeRecordId(command.attributeId) &&
        (command.operation === 'withdraw'
          ? isSafeRecordId(command.episodeId) && command.practiceAttemptId === undefined
          : ['give', 'receive'].includes(command.operation) &&
            command.episodeId === undefined &&
            isSafeRecordId(command.practiceAttemptId))
      );
    case 'fish':
      return isSafeRecordId(command.targetId) && isSafeRecordId(command.itemId);
    case 'cook':
      return validCookCommand(command);
    case 'tend-fire':
      return isFireCareCommand(command);
    case 'status-effect':
      return (
        isSafeRecordId(command.targetId) &&
        isSafeRecordId(command.definitionId) &&
        ['activate', 'deactivate'].includes(command.operation)
      );
    default:
      return false;
  }
}

/** Speech can be a chosen step without giving the speaker control of a reply. */
export interface ActivityCommandSyntax {
  readonly maximumSpeechCharacters: number;
  readonly speechSourceLevelsDb: Readonly<Record<string, number>>;
}
/** Finite installed syntax only: no actor, history or writable world is retained. */
export function activityCommandSyntax(
  world: Pick<WorldState, 'profile' | 'moduleManifest'>,
): ActivityCommandSyntax {
  return {
    maximumSpeechCharacters: selectedSpeechAction(world).maximumCharacters,
    speechSourceLevelsDb: world.moduleManifest.acoustics.sourceLevelDbSplAt1m,
  };
}
export function isActivityCommand(command: Command, syntax: ActivityCommandSyntax): boolean {
  return (
    isPhysicalCommand(command) ||
    (!!command &&
      command.type === 'say' &&
      isSafeRecordId(command.id) &&
      isSafeRecordId(command.actorId) &&
      typeof command.text === 'string' &&
      command.text.trim().length > 0 &&
      command.text.length <= syntax.maximumSpeechCharacters &&
      (command.targetId === undefined || isSafeRecordId(command.targetId)) &&
      (command.volume === undefined ||
        (typeof command.volume === 'string' &&
          Object.hasOwn(syntax.speechSourceLevelsDb, command.volume))))
  );
}
function isPlannedCommand(command: PlannedCommand, syntax: ActivityCommandSyntax): boolean {
  if (!command || !('itemFromStep' in command)) return isActivityCommand(command, syntax);
  return (
    isSafeRecordId(command.id) &&
    isSafeRecordId(command.actorId) &&
    isSafeRecordId(command.itemFromStep) &&
    (command.outputPort === undefined || isSafeRecordId(command.outputPort)) &&
    (command.quantity === undefined ||
      (Number.isSafeInteger(command.quantity) && command.quantity > 0)) &&
    ['equip', 'eat', 'cook'].includes(command.type) &&
    (command.type === 'cook'
      ? isSafeRecordId(command.heatId) &&
        validCookReference(command) &&
        isMaterialInputRole(command.inputRole) &&
        (command.inputs === undefined || validCookingInputs(command.inputs))
      : command.heatId === undefined)
  );
}
function suppliesPlanItem(command: PlannedCommand): boolean {
  return ['cook', 'craft', 'gather'].includes(command.type);
}
function indexPlanCommands(commands: PlannedCommand[]): Map<string, PlannedCommand> | undefined {
  const prior = new Map<string, PlannedCommand>();
  for (const command of commands) {
    if (prior.has(command.id)) return;
    if ('itemFromStep' in command) {
      const producer = prior.get(command.itemFromStep);
      if (
        !producer ||
        producer.actorId !== command.actorId ||
        // A plain reference needs a single receipt; a named port may read any output.
        !(
          producer.type === 'pickup' ||
          (command.outputPort
            ? nativeActionMeaning(producer.type)?.itemOutputs
            : nativeActionMeaning(producer.type)?.singleItemReceipt)
        )
      )
        return;
    }
    prior.set(command.id, command);
  }
  return prior;
}
function bindResultItem(command: PlannedCommand, itemId: string): Command | undefined {
  if ('itemFromStep' in command) return;
  if (command.type === 'equip' || (command.type === 'eat' && command.sourceId === undefined))
    return { ...command, itemId };
}

/** Resolve the receipt, never guess a matching item. Native dispatch rechecks possession and state.
 * docs/architecture.md#actor-agency-foundation
 */
export function resolvePlanCommand(plan: ActorPlan, step: PlanStep): Command | undefined {
  const command = step.command;
  if (step.itemFromStep !== undefined) {
    const at = plan.steps.indexOf(step);
    if (at < 1) return;
    const producer = plan.steps.slice(0, at).find((prior) => prior.id === step.itemFromStep);
    const outputs =
      producer?.status === 'completed' && producer.outcome?.ok
        ? producer.outcome.outputs
        : undefined;
    return outputs?.length === 1 && outputs[0]!.quantity > 0
      ? bindResultItem(command, outputs[0]!.itemId)
      : undefined;
  }
  if (!('itemFromStep' in command)) return command;
  const producer = plan.steps.find((entry) => entry.id === command.itemFromStep);
  const output = producer?.outcome?.outputs?.find(
    (entry) => entry.port === command.outputPort && entry.quantity >= (command.quantity ?? 1),
  );
  const itemId =
    producer?.status === 'completed' && producer.outcome?.ok
      ? command.outputPort
        ? output?.itemId
        : producer.outcome.itemId
      : undefined;
  if (!itemId) return;
  const {
    itemFromStep: _,
    outputPort: _port,
    quantity: _quantity,
    heatId,
    inputRole,
    inputs,
    preparationId,
    preparationVersion,
    preparationDigest,
    ...base
  } = command;
  return base.type === 'cook'
    ? {
        ...base,
        type: 'cook',
        preparationId: preparationId!,
        preparationVersion: preparationVersion!,
        preparationDigest: preparationDigest!,
        inputs: { ...inputs, [inputRole!]: itemId },
        heatId: heatId!,
      }
    : { ...base, type: base.type, itemId };
}

/** A held revision is either a plan-eligible native sequence or one bounded composition. */
function validAlternativeCommands(
  commands: Command[],
  actorId: string,
  syntax: ActivityCommandSyntax,
): boolean {
  if (!Array.isArray(commands) || !commands.length || commands.length > AGENCY_LIMITS.steps)
    return false;
  const [first] = commands;
  if (first?.type === 'compose') {
    if (commands.length !== 1 || first.actorId !== actorId || !isSafeRecordId(first.id))
      return false;
    try {
      validateActivityNode(first.root);
      return (
        typeof first.name === 'string' &&
        first.name.length <= 500 &&
        (first.subjects === undefined ||
          (Array.isArray(first.subjects) &&
            first.subjects.length <= 8 &&
            first.subjects.every((id) => isSafeRecordId(id))))
      );
    } catch {
      return false;
    }
  }
  return (
    !!indexPlanCommands(commands) &&
    commands.every((c) => isPlannedCommand(c, syntax) && c.actorId === actorId)
  );
}

/** An uncertain relaxation has no execution authority until the owner chooses it.
 * docs/architecture.md#action-fulfillment-and-revision-approval
 */
export function proposeActionRevision(
  world: WorldState,
  actorId: string,
  id: string,
  commands: Command[],
  fulfillment: ActionFulfillment,
  mode: 'enqueue' | 'replace' | 'interrupt',
  expectedPlan: number,
  targetEntityId: string | null = null,
  slots: IntentSlots | null = null,
): Outcome {
  if (
    !validActionFulfillment(fulfillment) ||
    fulfillment.verdict !== 'confirm' ||
    !['enqueue', 'replace', 'interrupt'].includes(mode) ||
    !Number.isSafeInteger(expectedPlan) ||
    expectedPlan < 0 ||
    !validAlternativeCommands(commands, actorId, activityCommandSyntax(world))
  )
    return outcome(
      false,
      'invalid-alternative',
      'The revised action is not a supported native plan.',
    );
  const held = deferAttempt(world, actorId, id, fulfillment.requested, targetEntityId, mode, slots);
  if (!held.ok) return held;
  const actor = entityGet(world.entities, actorId)!.actor!;
  const pending = actor.agency.attempts.find(
    (a) =>
      sameAttempt(a, fulfillment.requested, targetEntityId, mode, slots) &&
      a.manifestRevision === world.moduleManifest.revision,
  )!;
  if (pending.status !== 'awaiting-confirmation') {
    pending.status = 'awaiting-confirmation';
    // An understood revision supersedes the earlier plain refusal reason.
    delete pending.resolution;
    pending.alternative = {
      commands: cloneValue(commands),
      targetEpisodes: captureActionTargets(world, actorId, commands),
      fulfillment: cloneValue(fulfillment),
      mode,
      expectedPlan,
    };
    actor.agency.revision++;
    appendMemory(world, actorId, {
      kind: 'episode',
      source: 'internal',
      summary: {
        parts: [
          'A revised action needs ',
          person(actorId, 'possessive'),
          ` decision: ${fulfillment.executableDescription}. Not fulfilled: ${fulfillment.omitted.map((o) => o.requirement).join('; ')}.`,
        ],
      },
      entityIds: [actorId],
      importance: 6,
    });
  }
  return outcome(
    false,
    'needs-confirmation',
    `Accept revised action? ${fulfillment.executableDescription} Not fulfilled: ${fulfillment.omitted.map((o) => o.requirement).join('; ')}`,
  );
}

export function confirmActionRevision(
  world: WorldState,
  actorId: string,
  attemptId: string,
  id: string,
  permissions: NativeExecutionPermissions = {},
): Outcome {
  const actor = entityHas(world.entities, actorId)
    ? entityGet(world.entities, actorId)?.actor
    : undefined;
  if (
    !actor?.alive ||
    actor.incapacitated ||
    capabilityBlocked(world, entityGet(world.entities, actorId), 'actions')
  )
    return outcome(
      false,
      'actor-unavailable',
      'The actor must be awake and able to approve new work.',
    );
  const pending = actor.agency.attempts.find(
    (a) => a.id === attemptId && a.status === 'awaiting-confirmation',
  );
  const alternative = pending?.alternative;
  if (!pending || !alternative)
    return outcome(
      false,
      'attempt-unavailable',
      'That revised action is no longer awaiting your decision.',
    );
  if (
    !actionTargetsCurrent(world, actorId, alternative.commands, alternative.targetEpisodes) ||
    pending.manifestRevision !== world.moduleManifest.revision ||
    (alternative.mode !== 'enqueue' && actor.planGeneration !== alternative.expectedPlan)
  )
    return outcome(
      false,
      'stale-alternative',
      'The target encounter, mechanics or current work changed. Submit a fresh action instead of accepting this old revision.',
    );
  const composed = alternative.commands[0]!;
  const result =
    composed.type === 'compose'
      ? startRequestedActivity(
          world,
          actorId,
          id,
          {
            ...composed,
            actorId,
            id: `${id}:0`,
            mode: alternative.mode,
          },
          permissions,
        )
      : arrangePlan(
          world,
          actor,
          id,
          alternative.commands.map((c, index) => ({ ...c, actorId, id: `${id}:${index}` })),
          alternative.mode,
          actor.agency.plan?.revision ?? 0,
          null,
        );
  if (result.ok) withdrawAttempt(actor, attemptId);
  return result;
}
