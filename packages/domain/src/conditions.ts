import { selectedObservationRules } from './world-composition.js';
import { validNarrationTemplate } from '@open-legend/language';
import { narrationTemplate, renderNarration } from './narration.js';
import { emit } from './events.js';
import { hasMemory } from './living.js';
import { activelyParticipates } from './participation-state.js';
import { capabilityBlocked } from './status-capabilities.js';
import { attributeDefinitions, readAttribute, type AttributeDefinition } from './world-modules.js';
import type { Entity, WorldEvent, WorldState } from './types.js';
import { readOnlyDraftView } from './draft.js';
import { resolveNourishment } from './nourishment.js';

/** Authored interpretation of an existing value; never another writable meter.
 * docs/projects/embodied-survival-tech-design.md#body-descriptions-and-transition-lifecycle */
export interface ConditionPolicy {
  bands: { below: number; inclusive?: boolean; text: string }[];
  clearText: string;
  recoveryMargin: number;
  criticalSeverity?: number;
  reviewSeconds?: number;
}
export interface ConditionEpisode {
  version: number;
  severity: number;
  notified: number;
  revision: number;
  pending: boolean;
  nextReviewAt?: number;
}
export function conditionSeverity(policy: ConditionPolicy, value: number): number {
  return policy.bands.filter((b) => (b.inclusive ? value <= b.below : value < b.below)).length;
}

function nourishmentFor(world: WorldState, entity: Entity) {
  return resolveNourishment(world.moduleManifest.bodyPolicy?.nourishmentProfiles, entity.actor);
}

export function conditionText(
  world: WorldState,
  entity: Entity,
  definition: AttributeDefinition,
  value: unknown,
): string | undefined {
  const profile = nourishmentFor(world, entity);
  const policy =
    profile?.foodAttributeId === definition.id ? profile.acuteCondition : definition.condition;
  if (!policy || typeof value !== 'number') return;
  return levelText(world, entity, policy, conditionSeverity(policy, value));
}

function levelText(world: WorldState, entity: Entity, policy: ConditionPolicy, level: number) {
  return renderNarration(
    world,
    narrationTemplate(level ? policy.bands[level - 1]!.text : policy.clearText, {
      subject: entity,
    }),
    entity.id,
  );
}

/** Whether an owner-private internal change can become conscious evidence now. While not,
 * condition notices stay pending and reservoir concerns write no record (their current state
 * still reaches context by projection); physical state is unaffected either way.
 * docs/events-perception-and-reactions.md#7-internal-triggers-and-native-survival */
export function canNoticeInternalChange(world: WorldState, entity: Entity): boolean {
  const stored = readOnlyDraftView(entity).actor;
  const actor = stored && readOnlyDraftView(stored);
  const capabilities = actor?.capabilities && readOnlyDraftView(actor.capabilities);
  return (
    !!actor?.alive &&
    !actor.incapacitated &&
    capabilities?.cognition !== false &&
    !capabilityBlocked(world, entity, 'actions')
  );
}
/** Called at each owning write/elapsed boundary. Only meaningful changes mutate episodes.
 * Awake consideration is private; sleeping bodies retain pending state without fake awareness. */
export function reconcileConditions(world: WorldState, entity: Entity, events: WorldEvent[]): void {
  const actor = entity.actor;
  if (!actor || !hasMemory(entity) || !activelyParticipates(entity)) return;
  const definitions = attributeDefinitions(world);
  const notices = selectedObservationRules(world).conditions;
  const nourishment = nourishmentFor(world, entity);
  for (const definition of definitions) {
    const acute = nourishment?.foodAttributeId === definition.id;
    const policy: ConditionPolicy | undefined = acute
      ? nourishment.acuteCondition
      : definition.condition;
    const version = acute
      ? (world.moduleManifest.bodyPolicy?.version ?? definition.version)
      : definition.version;
    const value = policy && readAttribute(world, entity, definition);
    if (!policy || typeof value !== 'number') continue;
    const severity = conditionSeverity(policy, value);
    const prior = actor.conditions?.[definition.id];
    const changedPolicy = prior?.version !== version;
    // A band counts as left once the value is a full margin above it. Recovery is reported
    // then and only then, so hovering at an edge says nothing.
    let notified = changedPolicy ? 0 : prior.notified;
    while (
      notified > severity &&
      value >= policy.bands[notified - 1]!.below + policy.recoveryMargin
    )
      notified--;
    const due = prior?.nextReviewAt !== undefined && world.simTime >= prior.nextReviewAt;
    const pending = severity > 0 && (changedPolicy || prior.pending || severity > notified || due);
    const canNotice = canNoticeInternalChange(world, entity);
    const notice = pending && canNotice;
    const critical = policy.criticalSeverity !== undefined && severity >= policy.criticalSeverity;
    const nextReviewAt =
      critical && policy.reviewSeconds !== undefined
        ? notice || changedPolicy || prior.nextReviewAt === undefined
          ? world.simTime + policy.reviewSeconds
          : prior.nextReviewAt
        : undefined;
    const nextNotified = notice ? severity : notified;
    if (
      prior &&
      !changedPolicy &&
      prior.severity === severity &&
      prior.notified === nextNotified &&
      prior.pending === (pending && !notice) &&
      prior.nextReviewAt === nextReviewAt
    )
      continue;
    const revision = (prior?.revision ?? 0) + 1;
    (actor.conditions ??= {})[definition.id] = {
      version,
      severity,
      notified: nextNotified,
      revision,
      pending: pending && !notice,
      ...(nextReviewAt !== undefined ? { nextReviewAt } : {}),
    };
    // A recovery describes the level come back to. Short of the next band's margin the value may
    // already read as clear, but that band has not been left and its own recovery is still to come.
    if (prior && !changedPolicy && notified < prior.notified && canNotice)
      emit(
        world,
        events,
        notices.eventType,
        `${levelText(world, entity, policy, notified)} ${definition.name}: ${value}${definition.schema.kind === 'number' ? definition.schema.unit : ''}.`,
        entity,
        undefined,
        {
          attributeId: definition.id,
          severity,
          value,
          change: 'recovery',
          importance: notices.recoveryImportance,
        },
        'private',
      );
    if (notice)
      emit(
        world,
        events,
        notices.eventType,
        `${levelText(world, entity, policy, severity)} ${definition.name}: ${value}${definition.schema.kind === 'number' ? definition.schema.unit : ''}.`,
        entity,
        undefined,
        {
          attributeId: definition.id,
          definitionVersion: version,
          conditionRevision: revision,
          severity,
          value,
          semanticTrigger: true,
          importance: notices.importance,
          urgency: critical ? notices.criticalUrgency : notices.urgency,
          change: changedPolicy ? 'initial' : due ? 'review' : 'worsening',
        },
        'private',
      );
  }
  for (const id of Object.keys(actor.conditions ?? {}))
    if (
      id !== nourishment?.metabolicStatusId &&
      !definitions.some(
        (d) =>
          d.id === id &&
          (d.condition || id === nourishment?.foodAttributeId) &&
          typeof readAttribute(world, entity, d) === 'number',
      )
    )
      delete actor.conditions![id];
}

export function nextConditionReview(entity: Entity): number {
  if (!entity.actor?.alive || entity.actor.incapacitated) return Infinity;
  return Math.min(
    Infinity,
    ...Object.values(entity.actor.conditions ?? {}).flatMap((s) =>
      s.nextReviewAt === undefined || s.pending ? [] : [s.nextReviewAt],
    ),
  );
}

export function validateConditionPolicy(definition: AttributeDefinition): void {
  const policy = definition.condition;
  if (
    definition.meaning !== undefined &&
    (typeof definition.meaning !== 'string' || definition.meaning.length > 1600)
  )
    throw new Error('Invalid attribute meaning.');
  if (!policy) return;
  const schema = definition.schema;
  if (
    schema.kind !== 'number' ||
    !Array.isArray(policy.bands) ||
    !policy.bands.length ||
    !Number.isFinite(policy.recoveryMargin) ||
    policy.recoveryMargin < 0 ||
    (policy.reviewSeconds !== undefined &&
      (!Number.isFinite(policy.reviewSeconds) ||
        policy.reviewSeconds <= 0 ||
        policy.criticalSeverity === undefined)) ||
    (policy.criticalSeverity !== undefined &&
      (!Number.isSafeInteger(policy.criticalSeverity) ||
        policy.criticalSeverity < 1 ||
        policy.criticalSeverity > policy.bands.length)) ||
    typeof policy.clearText !== 'string' ||
    policy.clearText.length > 160 ||
    !validNarrationTemplate(policy.clearText, ['subject'])
  )
    throw new Error('Invalid condition policy.');
  for (const [index, band] of policy.bands.entries())
    if (
      !Number.isFinite(band.below) ||
      band.below < schema.min ||
      band.below > schema.max ||
      (index > 0 && band.below >= policy.bands[index - 1]!.below) ||
      (band.inclusive !== undefined && typeof band.inclusive !== 'boolean') ||
      typeof band.text !== 'string' ||
      !band.text.trim() ||
      band.text.length > 160 ||
      !validNarrationTemplate(band.text, ['subject'])
    )
      throw new Error('Invalid condition band.');
}

export function validateConditionEpisodes(world: WorldState, entity: Entity): void {
  const nourishment = nourishmentFor(world, entity);
  for (const [id, episode] of Object.entries(entity.actor?.conditions ?? {})) {
    const definition = world.moduleManifest.definitions.find((d) => d.id === id);
    const chronic = id === nourishment?.metabolicStatusId;
    const acute = id === nourishment?.foodAttributeId;
    const version =
      acute || chronic ? world.moduleManifest.bodyPolicy?.version : definition?.version;
    const maxSeverity = chronic
      ? nourishment.deficitTiers.length - 1
      : acute
        ? nourishment.acuteCondition.bands.length
        : definition?.condition?.bands.length;
    if (
      maxSeverity === undefined ||
      (!chronic && (!definition || typeof readAttribute(world, entity, definition) !== 'number')) ||
      episode.version !== version ||
      !Number.isSafeInteger(episode.revision) ||
      episode.revision < 1 ||
      ![episode.severity, episode.notified].every(
        (n) => Number.isSafeInteger(n) && n >= 0 && n <= maxSeverity,
      ) ||
      typeof episode.pending !== 'boolean' ||
      (episode.nextReviewAt !== undefined &&
        (acute || chronic || !Number.isFinite(episode.nextReviewAt) || episode.nextReviewAt < 0))
    )
      throw new Error('Invalid condition episode.');
  }
}
