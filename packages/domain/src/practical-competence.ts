import { entityGet, entityValues } from './entity-collection.js';
import { emit, outcome } from './events.js';
import { occurrenceFor, renderActivity } from './action-experience.js';
import { recordSemanticChange } from './dependencies.js';
import { hasRecordFields, isSafeRecordId } from './records.js';
import { isDefinitionPin, sameDefinitionPin } from './state-owners.js';
import { supportsManualWork } from './living.js';
import { nearbyBodyEntities, interactionAnchor, hasLineOfSight, distance } from './spatial.js';
import { baseRangedTargetPoint } from './worlds/base/ranged-counterplay.js';
import { worldPosition, bodyProfile } from './spatial-state.js';
import { chargeWork, requireWork, WORK_LIMITS } from './work-budget.js';
import { definitionPin, type AttributeDefinition, type DefinitionPin } from './world-modules.js';
import type {
  ActorComponent,
  Entity,
  ItemDefinition,
  Outcome,
  WorldEvent,
  WorldState,
  Position,
} from './types.js';

/** Trusted finite-release consumer; authored names/numbers live in the installed definition.
 * docs/projects/authored-stats-tech-design.md#owners-and-data-flow */
export interface PracticeProfile {
  coaching?: PracticeCoaching;
  presentation: PracticePresentation;
  family: DefinitionPin;
  independentReleases: number;
  missReduction?: number;
  spread?: PracticeSpread;
  windupSeconds: number;
  laneMargin: number;
  practiceLabel: string;
  scope: string;
  guidance: string;
  improvedText: string;
}
export interface PracticeSpread {
  quickRadiusDegrees: [number, number];
  settledRadiusDegrees: [number, number];
  settlingSeconds: number;
  excellentFactor: number;
  poorFactor: number;
}
export interface PracticePresentation {
  ranks: [string, string];
  unavailableRank: string;
  effect: string;
  progress: string;
  authoredStarting: string;
  evidenceHeading: string;
  evidenceItem: string;
  evidenceFallback: string;
  laneOutOfReach: string;
  laneBlocked: string;
  laneUnsafe: string;
  practiceDescription: string;
  practiceActivityLabel: string;
  selectedTool: string;
  missingTool: string;
  targetChance?: string;
}
export interface PracticeCoaching {
  eligibility: { communication: 'spoken'; manualWork: boolean };
  coachedReleases: number;
  feedbackSeconds: number;
  communicationRange: number;
  label: string;
  presentation: CoachingPresentation;
}
export interface CoachingPresentation {
  requestLabel: string;
  requestDescription: string;
  acceptLabel: string;
  acceptDescription: string;
  declineLabel: string;
  declineDescription: string;
  feedbackDescription: string;
  withdrawLabel: string;
  withdrawDescription: string;
  unavailable: string;
  observationRequired: string;
  requestResult: string;
  requestEventSuffix: string;
  acceptResult: string;
  acceptEventSuffix: string;
  endResult: string;
  observedEvent: string;
  completeResult: string;
  cancelResult: string;
  endedEvent: string;
}
/** Bounded descriptive substitution, never executable prose or permission. */
export function practiceText(
  profile: PracticeProfile,
  key: Exclude<keyof PracticePresentation, 'ranks'>,
  values: Readonly<Record<string, string | number>> = {},
): string {
  return renderPracticeText(profile.presentation[key] ?? '', values);
}

export function coachingText(
  profile: PracticeCoaching,
  key: keyof CoachingPresentation,
  values: Readonly<Record<string, string | number>> = {},
): string {
  return renderPracticeText(profile.presentation[key], values);
}
function renderPracticeText(
  template: string,
  values: Readonly<Record<string, string | number>>,
): string {
  return template.replace(/\{([a-zA-Z]+)\}/g, (match, name: string) =>
    Object.hasOwn(values, name) ? String(values[name]) : match,
  );
}
export function practiceRank(profile: PracticeProfile, value: 0 | 1 | undefined): string {
  return value === undefined
    ? profile.presentation.unavailableRank
    : profile.presentation.ranks[value];
}
export function describePractice(
  profile: PracticeProfile,
  targetName: string,
  toolName?: string,
  accuracy?: number,
): string {
  return practiceText(profile, 'practiceDescription', {
    label: profile.practiceLabel,
    target: targetName,
    tool: toolName
      ? practiceText(profile, 'selectedTool', { toolName })
      : profile.presentation.missingTool,
    windupSeconds: profile.windupSeconds,
    chance:
      accuracy === undefined
        ? ''
        : practiceText(profile, 'targetChance', { accuracyPercent: accuracy * 100 }),
    scope: profile.scope,
  });
}
export interface ReleaseSupport {
  occurrenceId: string;
  eventId: string;
}
export interface CoachingSupport {
  eventId: string;
  observed: ReleaseSupport;
  coachId: string;
  coachEvidenceId: string;
  learnerEvidenceId: string;
}
export interface PracticeProgress {
  starting: 0 | 1;
  revision: number;
  releases: ReleaseSupport[];
  coaching?: CoachingSupport;
}
export interface PracticeView {
  id: string;
  name: string;
  value: 0 | 1;
  starting: boolean;
  releases: number;
  independentRequired: number;
  coachedRequired?: number;
  coached?: boolean;
  scope: string;
  effect: string;
  rankLabel: string;
  progressText: string;
  authoredStartingText: string;
  evidenceHeading: string;
  evidenceItemTemplate: string;
  evidence: (ReleaseSupport & { description: string })[];
}
export type PracticeStatus = Omit<PracticeView, 'evidence'>;
export function competenceValue(
  actor: ActorComponent,
  definition: AttributeDefinition,
): 0 | 1 | undefined {
  return practiceValue(actor.practice?.[definition.id], definition.practice);
}
export function practiceValue(
  progress: PracticeProgress | undefined,
  profile: PracticeProfile | undefined,
): 0 | 1 | undefined {
  if (!progress || !profile) return;
  return progress.starting === 1 || hasEarnedPractice(progress, profile) ? 1 : 0;
}
export function hasEarnedPractice(progress: PracticeProgress, profile: PracticeProfile): boolean {
  return (
    progress.releases.length >= profile.independentReleases ||
    (!!profile.coaching &&
      !!progress.coaching &&
      progress.releases.length >= profile.coaching.coachedReleases)
  );
}
export function initializePractice(
  actor: ActorComponent,
  definition: AttributeDefinition,
  starting: unknown,
): void {
  if (starting !== 0 && starting !== 1)
    throw new Error('Starting competence must be explicitly rank 0 or rank 1.');
  if (actor.practice?.[definition.id]) throw new Error('Competence is already initialized.');
  (actor.practice ??= {})[definition.id] = { starting, revision: 0, releases: [] };
}
export function setStartingPractice(
  world: WorldState,
  entity: Entity,
  definition: AttributeDefinition,
  value: unknown,
): boolean {
  if (value !== 0 && value !== 1) throw new Error('Unsupported starting competence.');
  const progress = entity.actor?.practice?.[definition.id];
  if (!progress) throw new Error('Competence is not applicable.');
  if (progress.starting === value) return false;
  progress.starting = value;
  changed(world, entity, progress);
  return true;
}
function changed(world: WorldState, actor: Entity, progress: PracticeProgress): void {
  if (!Number.isSafeInteger(progress.revision + 1))
    throw new Error('Competence revision exhausted.');
  progress.revision++;
  recordSemanticChange(world, { kind: 'state', entityId: actor.id, field: 'attribute' });
}
export function practiceDefinition(world: WorldState, id: string): AttributeDefinition | undefined {
  return world.moduleManifest.definitions.find(
    (d) => d.id === id && d.implementation === 'finite-practice-v1',
  );
}
export function toolPracticeDefinition(
  world: WorldState,
  tool: ItemDefinition,
): AttributeDefinition | undefined {
  const recipe = tool.recipeId && world.recipes[tool.recipeId];
  return recipe
    ? world.moduleManifest.definitions.find(
        (d) =>
          d.practice &&
          recipe.source.kind === 'family' &&
          sameDefinitionPin(d.practice.family, recipe.source.familyPin),
      )
    : undefined;
}
export function handlingAccuracy(
  world: WorldState,
  actor: Entity,
  tool: ItemDefinition,
): { accuracy: number; competence?: 0 | 1; definition?: AttributeDefinition } {
  const definition = toolPracticeDefinition(world, tool);
  const competence = definition && actor.actor && competenceValue(actor.actor, definition);
  const accuracy = tool.rangedWeapon!.accuracy;
  return {
    accuracy:
      competence === 1
        ? accuracy + (definition?.practice?.missReduction ?? 0) * (1 - accuracy)
        : accuracy,
    ...(competence === undefined ? {} : { competence }),
    ...(definition ? { definition } : {}),
  };
}
export function practiceStatus(world: WorldState, actor: Entity): PracticeStatus[] {
  if (!actor.actor) return [];
  return practiceStatusFrom(world.moduleManifest.definitions, actor.actor.practice);
}
/** Installed definitions and the actor's own captured progress suffice. No
 * physical entity or unrelated person's knowledge enters this formatter. */
export function practiceStatusFrom(
  definitions: readonly AttributeDefinition[],
  progress: Readonly<Record<string, PracticeProgress>> | undefined,
): PracticeStatus[] {
  return definitions.flatMap((definition) => {
    const p = progress?.[definition.id],
      value = practiceValue(p, definition.practice),
      profile = definition.practice;
    return value === undefined || !p || !profile
      ? []
      : [
          {
            id: definition.id,
            name: definition.name,
            value,
            starting: p.starting === 1,
            releases: p.releases.length,
            independentRequired: profile.independentReleases,
            ...(profile.coaching
              ? { coachedRequired: profile.coaching.coachedReleases, coached: !!p.coaching }
              : {}),
            scope: profile.scope,
            effect: practiceText(profile, 'effect', {
              missReductionPercent: (profile.missReduction ?? 0) * 100,
            }),
            rankLabel: practiceRank(profile, value),
            progressText: practiceText(profile, 'progress', {
              releases: p.releases.length,
              independentRequired: profile.independentReleases,
              coached: p.coaching ? 'yes' : 'no',
            }),
            authoredStartingText: profile.presentation.authoredStarting,
            evidenceHeading: profile.presentation.evidenceHeading,
            evidenceItemTemplate: profile.presentation.evidenceItem,
          },
        ];
  });
}
export function ownPractice(world: WorldState, actor: Entity): PracticeView[] {
  return ownPracticeFrom(
    world.moduleManifest.definitions,
    actor.actor?.practice,
    (id) => occurrenceFor(world, actor.id, id)?.view,
  );
}
export function ownPracticeFrom(
  definitions: readonly AttributeDefinition[],
  progress: Readonly<Record<string, PracticeProgress>> | undefined,
  occurrenceView: (
    occurrenceId: string,
  ) => import('./action-experience.js').ActivityView | undefined,
): PracticeView[] {
  return practiceStatusFrom(definitions, progress).map((status) => ({
    ...status,
    evidence: progress![status.id]!.releases.map((support) => {
      const recorded = occurrenceView(support.occurrenceId);
      return {
        ...support,
        description: recorded
          ? renderActivity(recorded, 'What happened')
          : definitions.find((definition) => definition.id === status.id)!.practice!.presentation
              .evidenceFallback,
      };
    }),
  }));
}
export function creditRelease(
  world: WorldState,
  actor: Entity,
  tool: ItemDefinition,
  event: WorldEvent,
  events: WorldEvent[],
): ReleaseSupport | undefined {
  const definition = toolPracticeDefinition(world, tool),
    profile = definition?.practice;
  const progress = definition && actor.actor?.practice?.[definition.id];
  const actionId = event.data?.['actionId'];
  const occurrence = typeof actionId === 'string' && occurrenceFor(world, actor.id, actionId);
  if (!definition || !profile || !progress || !occurrence || occurrence.revoked) return;
  const support = { occurrenceId: occurrence.id, eventId: event.id };
  if (
    progress.releases.length >= profile.independentReleases ||
    progress.releases.some((s) => s.occurrenceId === occurrence.id)
  )
    return support;
  const before = competenceValue(actor.actor!, definition);
  progress.releases.push(support);
  changed(world, actor, progress);
  if (before === 0 && competenceValue(actor.actor!, definition) === 1)
    emit(
      world,
      events,
      'competence-improved',
      profile.improvedText,
      actor,
      undefined,
      { attributeId: definition.id, semanticTrigger: true, value: 1 },
      'private',
    );
  return support;
}
export function creditCoaching(
  world: WorldState,
  learner: Entity,
  definition: AttributeDefinition,
  support: CoachingSupport,
  events: WorldEvent[],
): void {
  const progress = learner.actor?.practice?.[definition.id];
  if (!definition.practice?.coaching || !progress || progress.coaching) return;
  const before = competenceValue(learner.actor!, definition);
  progress.coaching = support;
  changed(world, learner, progress);
  if (before === 0 && competenceValue(learner.actor!, definition) === 1)
    emit(
      world,
      events,
      'competence-improved',
      definition.practice!.improvedText,
      learner,
      undefined,
      { attributeId: definition.id, semanticTrigger: true, value: 1 },
      'private',
    );
}
/** Explicit evidence invalidation only. Compaction never calls this owner. */
export function revokePracticeSupport(
  world: WorldState,
  actorId: string,
  affected: ReadonlySet<string>,
): void {
  for (const actor of entityValues(world.entities)) {
    chargeWork({ tests: 1 });
    for (const progress of Object.values(actor.actor?.practice ?? {})) {
      let edited = false;
      if (actor.id === actorId) {
        const retained = progress.releases.filter(
          (s) => !affected.has(s.eventId) && !affected.has(s.occurrenceId),
        );
        edited = retained.length !== progress.releases.length;
        if (edited) progress.releases = retained;
      }
      const help = progress.coaching;
      if (
        help &&
        ((actor.id === actorId &&
          [
            help.eventId,
            help.observed.eventId,
            help.observed.occurrenceId,
            help.learnerEvidenceId,
          ].some((id) => affected.has(id))) ||
          (help.coachId === actorId &&
            [
              help.eventId,
              help.observed.eventId,
              help.observed.occurrenceId,
              help.coachEvidenceId,
            ].some((id) => affected.has(id))))
      ) {
        delete progress.coaching;
        edited = true;
      }
      if (edited) changed(world, actor, progress);
    }
  }
}
/** Body clearance is real, but this consumer has no simulated projectile trajectory. */
export function practiceLaneProblem(
  world: WorldState,
  actor: Entity,
  target: Entity,
  range: number,
  profile: PracticeProfile,
): Outcome | null {
  const eye = interactionAnchor(world, actor),
    aim = baseRangedTargetPoint(world, target);
  const length = distance(eye, aim);
  if (length > range) return outcome(false, 'out-of-reach', profile.presentation.laneOutOfReach);
  const spread = profile.spread
    ? length *
      Math.tan((profile.spread.quickRadiusDegrees[0] * profile.spread.poorFactor * Math.PI) / 180)
    : 0;
  const margin = profile.laneMargin + spread;
  const from = worldPosition(actor);
  const groundLength = distance(from, worldPosition(target));
  if (!hasLineOfSight(world, eye, aim))
    return outcome(false, 'blocked-lane', profile.presentation.laneBlocked);
  for (const entity of nearbyBodyEntities(world, from, groundLength + margin, true)) {
    chargeWork({ tests: 1 });
    if (entity.id === actor.id || !entity.actor?.alive) continue;
    const body = bodyProfile(entity);
    const foot = worldPosition(entity);
    if (
      crossesBody(
        eye,
        aim,
        { ...foot, y: foot.y - spread },
        body.radius + margin,
        body.height + 2 * spread,
      )
    )
      return outcome(false, 'blocked-lane', profile.presentation.laneUnsafe);
  }
  return null;
}
/** Clip the whole firing segment to the expanded body cylinder. Testing just the
 * body's centre misses bodies straddling an endpoint and fails on vertical segments. */
function crossesBody(
  from: Position,
  to: Position,
  body: Position,
  radius: number,
  height: number,
): boolean {
  const dx = to.x - from.x,
    dz = to.z - from.z,
    dy = to.y - from.y;
  const x = from.x - body.x,
    z = from.z - body.z;
  const a = dx * dx + dz * dz,
    b = x * dx + z * dz,
    c = x * x + z * z - radius * radius;
  let enter = 0,
    exit = 1;
  if (a === 0) {
    if (c > 0) return false;
  } else {
    const discriminant = b * b - a * c;
    if (discriminant < 0) return false;
    const span = Math.sqrt(discriminant);
    enter = Math.max(enter, (-b - span) / a);
    exit = Math.min(exit, (-b + span) / a);
  }
  if (dy === 0) {
    if (from.y < body.y || from.y > body.y + height) return false;
  } else {
    const low = (body.y - from.y) / dy,
      high = (body.y + height - from.y) / dy;
    enter = Math.max(enter, Math.min(low, high));
    exit = Math.min(exit, Math.max(low, high));
  }
  return enter <= exit;
}
const practiceLabelText = (s: unknown): s is string =>
  typeof s === 'string' && s.trim().length > 0 && s.length <= 1000;
function validCoaching(coaching: PracticeCoaching | undefined, independentReleases: number) {
  return (
    !!coaching &&
    hasRecordFields(coaching, [
      'eligibility',
      'coachedReleases',
      'feedbackSeconds',
      'communicationRange',
      'label',
      'presentation',
    ]) &&
    hasRecordFields(coaching.eligibility, ['communication', 'manualWork']) &&
    coaching.eligibility.communication === 'spoken' &&
    typeof coaching.eligibility.manualWork === 'boolean' &&
    Number.isSafeInteger(coaching.coachedReleases) &&
    coaching.coachedReleases > 0 &&
    coaching.coachedReleases <= independentReleases &&
    [coaching.feedbackSeconds, coaching.communicationRange].every(
      (n) => Number.isFinite(n) && n > 0,
    ) &&
    practiceLabelText(coaching.label) &&
    hasRecordFields(coaching.presentation, [
      'requestLabel',
      'requestDescription',
      'acceptLabel',
      'acceptDescription',
      'declineLabel',
      'declineDescription',
      'feedbackDescription',
      'withdrawLabel',
      'withdrawDescription',
      'unavailable',
      'observationRequired',
      'requestResult',
      'requestEventSuffix',
      'acceptResult',
      'acceptEventSuffix',
      'endResult',
      'observedEvent',
      'completeResult',
      'cancelResult',
      'endedEvent',
    ]) &&
    Object.values(coaching.presentation).every(
      (value) => typeof value === 'string' && value.trim().length > 0 && value.length <= 1600,
    )
  );
}

function validSpread(spread: PracticeSpread | undefined): boolean {
  return (
    !!spread &&
    hasRecordFields(spread, [
      'quickRadiusDegrees',
      'settledRadiusDegrees',
      'settlingSeconds',
      'excellentFactor',
      'poorFactor',
    ]) &&
    Array.isArray(spread.quickRadiusDegrees) &&
    Array.isArray(spread.settledRadiusDegrees) &&
    spread.quickRadiusDegrees.length === 2 &&
    spread.settledRadiusDegrees.length === 2 &&
    Number.isFinite(spread.settlingSeconds) &&
    spread.settlingSeconds > 0 &&
    Number.isFinite(spread.excellentFactor) &&
    spread.excellentFactor > 0 &&
    spread.excellentFactor <= 1 &&
    Number.isFinite(spread.poorFactor) &&
    spread.poorFactor >= 1 &&
    spread.quickRadiusDegrees.every(
      (quick, rank) =>
        Number.isFinite(quick) &&
        quick * spread.poorFactor < 90 &&
        Number.isFinite(spread.settledRadiusDegrees[rank]) &&
        spread.settledRadiusDegrees[rank]! > 0 &&
        spread.settledRadiusDegrees[rank]! < quick,
    ) &&
    spread.quickRadiusDegrees[1] < spread.quickRadiusDegrees[0] &&
    spread.settledRadiusDegrees[1] < spread.settledRadiusDegrees[0]
  );
}
export function validatePracticeProfile(definition: AttributeDefinition): void {
  const p = definition.practice;
  if (
    !p ||
    !hasRecordFields(
      p,
      [
        'presentation',
        'family',
        'independentReleases',
        'windupSeconds',
        'laneMargin',
        'practiceLabel',
        'scope',
        'guidance',
        'improvedText',
      ],
      ['coaching', 'missReduction', 'spread'],
    ) ||
    !hasRecordFields(
      p.presentation,
      [
        'ranks',
        'unavailableRank',
        'effect',
        'progress',
        'authoredStarting',
        'evidenceHeading',
        'evidenceItem',
        'evidenceFallback',
        'laneOutOfReach',
        'laneBlocked',
        'laneUnsafe',
        'practiceDescription',
        'practiceActivityLabel',
        'selectedTool',
        'missingTool',
      ],
      ['targetChance'],
    ) ||
    !Array.isArray(p.presentation.ranks) ||
    p.presentation.ranks.length !== 2 ||
    !Object.values(p.presentation)
      .flat()
      .every(
        (value) => typeof value === 'string' && value.trim().length > 0 && value.length <= 1600,
      ) ||
    definition.schema.kind !== 'number' ||
    definition.schema.min !== 0 ||
    definition.schema.max !== 1 ||
    ![0, 1].includes(definition.schema.initial) ||
    !isSafeRecordId(p.family?.id) ||
    !Number.isSafeInteger(p.family.version) ||
    p.family.version < 1 ||
    typeof p.family.digest !== 'string' ||
    !Number.isSafeInteger(p.independentReleases) ||
    p.independentReleases <= 0 ||
    ![p.windupSeconds, p.laneMargin].every((n) => Number.isFinite(n) && n > 0) ||
    ![p.practiceLabel, p.scope, p.guidance, p.improvedText].every(practiceLabelText) ||
    (Object.hasOwn(p, 'missReduction') &&
      (!Number.isFinite(p.missReduction) || p.missReduction! < 0 || p.missReduction! >= 1)) ||
    (Object.hasOwn(p, 'coaching') && !validCoaching(p.coaching, p.independentReleases)) ||
    (Object.hasOwn(p, 'spread') && (p.missReduction !== undefined || !validSpread(p.spread)))
  )
    throw new Error('Invalid finite practice consumer.');
  requireWork(
    { tests: p.independentReleases, retainedBytes: p.independentReleases * 256 },
    WORK_LIMITS.module,
  );
}
export function validReleaseSupport(
  world: WorldState,
  actorId: string,
  family: DefinitionPin,
  support: ReleaseSupport,
): boolean {
  const recorded = occurrenceFor(world, actorId, support.occurrenceId);
  return (
    isSafeRecordId(support.occurrenceId) &&
    isSafeRecordId(support.eventId) &&
    (!recorded ||
      (!recorded.revoked &&
        !!recorded.release &&
        recorded.release.eventId === support.eventId &&
        !!recorded.release.family &&
        sameDefinitionPin(recorded.release.family, family)))
  );
}
export function validatePractice(world: WorldState): void {
  for (const entity of entityValues(world.entities)) {
    for (const [id, progress] of Object.entries(entity.actor?.practice ?? {})) {
      const definition = practiceDefinition(world, id);
      if (
        !definition ||
        !supportsManualWork(entity) ||
        ![0, 1].includes(progress.starting) ||
        !Number.isSafeInteger(progress.revision) ||
        progress.revision < 0 ||
        !Array.isArray(progress.releases) ||
        progress.releases.length > definition.practice!.independentReleases ||
        new Set(progress.releases.map((s) => s.occurrenceId)).size !== progress.releases.length ||
        progress.releases.some(
          (s) => !validReleaseSupport(world, entity.id, definition.practice!.family, s),
        ) ||
        (progress.coaching &&
          (!definition.practice!.coaching ||
            ![
              progress.coaching.eventId,
              progress.coaching.coachId,
              progress.coaching.coachEvidenceId,
              progress.coaching.learnerEvidenceId,
              progress.coaching.observed.eventId,
              progress.coaching.observed.occurrenceId,
            ].every(isSafeRecordId))) ||
        entity.actor?.attributes?.[id]
      )
        throw new Error('Invalid current competence support.');
    }
    if (
      entity.practiceTarget &&
      (!practiceDefinition(world, entity.practiceTarget.attributeId) ||
        entity.actor ||
        entity.animal ||
        entity.remains ||
        entity.resource)
    )
      throw new Error('Invalid inert practice target.');
    const action = entity.actor?.action;
    if (action?.competencePin) {
      const definition = practiceDefinition(world, action.competencePin.id);
      if (
        !['hunt', 'aim', 'shoot-once', 'practice-shot', 'coaching'].includes(action.type) ||
        !isDefinitionPin(action.competencePin) ||
        !definition ||
        !sameDefinitionPin(action.competencePin, definitionPin(definition))
      )
        throw new Error('Invalid saved handling rule.');
    }
    if (
      action?.type === 'practice-shot' &&
      (!action.competencePin ||
        entityGet(world.entities, action.targetId ?? '')?.practiceTarget?.attributeId !==
          action.competencePin.id)
    )
      throw new Error('Invalid saved practice target or rule.');
  }
}
