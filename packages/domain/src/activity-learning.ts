import { recentResultEligible, resultEvidenceId } from './result-evidence.js';
import learningCopy from './activity-learning-copy.json' with { type: 'json' };
import { isNativeInputField } from './native-inputs.js';
import { activityCommandFields, isManufactureToolField } from './native-command-contracts.js';
import { entityGet } from './entity-collection.js';
import {
  commandEntityFields,
  nativeOutputBinding,
  activitySelfBinding,
  validActivityBinding,
  reusableActivityCommand,
  reusableActivityLiteral,
} from './native-command-contracts.js';
import { preparationDefinition } from './food-preparation.js';
import { canonicalJson, contentLabel } from './events.js';
import { cloneValue } from './draft.js';
import { isActivityCommand, activityCommandSyntax } from './agency.js';
import {
  ACTIVITY_LIMITS,
  validateLearnedActivityMethod,
  activityConsumesOutput,
  renderActivity,
  type ActivityMethod,
  type ActivityAcquisition,
  type ActivityNode,
  type ActivityOccurrence,
  type ActivityBinding,
} from './action-experience.js';
import { definitionPin, activityManifest } from './world-modules.js';
import {
  activityHostForCommand,
  activityHostPin,
  installedActivityHost,
} from './activity-hosts.js';
import { accessiblePossession } from './object-access.js';
import { inspectedContainer } from './inventory-inspection.js';
import { seesEntity } from './perception.js';
import { isSafeRecordId } from './records.js';
import { isDefinitionPin } from './state-owners.js';
import { STOCK_TRANSFER_LIMITS } from './stock-transfer.js';
import { sharedNativeActivityName } from './world-composition.js';
import { finitePoint } from '@open-legend/spatial';
import type { WorldState } from './types.js';

export type ActivityLearningSeed =
  | { kind: 'selected'; terminalId: string }
  | { kind: 'dependency'; endpointId: string; from?: string };

export interface ActivityCandidate {
  seed: ActivityLearningSeed;
  signature: string;
  method: ActivityMethod;
  occurrenceIds: string[];
  description: string;
  bindings: Record<string, ActivityBinding>;
  otherEvidence?: string[];
  /** Discovery annotations only. Execution keeps each original step once, even
   * when two compatible known spans overlap. Never shown as another's knowledge. */
  matches?: { methodId: string; occurrenceIds: string[] }[];
  matchingDeferred?: boolean;
}

/** The same bounded history preparation is used by the SQL-backed Source
 * service and the native learner. These are operational read limits, not
 * authored limits on a character's retained knowledge. */
export const ACTIVITY_LEARNING_PREPARATION = Object.freeze({
  page: 128,
  rows: 512,
  bytes: 4 * 1024 * 1024,
  linkPasses: 12,
});
export const ACTIVITY_LEARNING_FAILURE_CODES: readonly string[] = Object.freeze(['miss']);

/** Only already selected personal attempt views enter this formatter. It
 * creates no candidate, binding or evidence permission. */
export function activityLearningDescription(
  name: string,
  entries: readonly Pick<ActivityOccurrence, 'parentId' | 'parentName' | 'view'>[],
  incomplete: boolean,
): string {
  const purpose = entries[0]?.parentName;
  const commonPurpose =
    purpose &&
    entries.every(
      (entry) => entry.parentId === entries[0]!.parentId && entry.parentName === purpose,
    );
  const children = entries.map((entry) =>
    !commonPurpose && entry.parentName && entry.parentName !== entry.view.name
      ? { name: entry.parentName, facts: [], children: [entry.view] }
      : entry.view,
  );
  return `${renderActivity({ name: commonPurpose ? purpose : name, facts: [], children }, 'What happened')}${learningCopy.evidence}${incomplete ? learningCopy.incomplete : ''}`;
}
export function activityLearningFailureDescription(
  views: readonly ActivityOccurrence['view'][],
): string {
  return views.length
    ? `${learningCopy.otherAttempts}${views.map((view) => renderActivity(view)).join('; ')}.`
    : '';
}

/** One current binding check shared by the native chooser and prepared offers.
 * Seeing a basket does not disclose its contents or authorize fresh stock selection.
 * docs/projects/parallel-batch-01-playable-week/camp-activities.md#actual-outputs-and-learning */
export function activityRoleCompatible(
  world: WorldState,
  actorId: string,
  requirement: ActivityMethod['roles'][string],
  value: ActivityBinding | undefined,
): boolean {
  if (requirement.kind === 'self')
    return value === actorId && !!entityGet(world.entities, actorId)?.actor;
  if (requirement.kind === 'place')
    return (
      validActivityBinding('place', value) &&
      typeof value === 'object' &&
      Object.keys(value).length === 4 &&
      Object.keys(value).every((key) => ['x', 'y', 'z', 'surfaceId'].includes(key))
    );
  const entity = typeof value === 'string' ? entityGet(world.entities, value) : undefined;
  const actor = entityGet(world.entities, actorId);
  if (!entity || entity.retirement || !actor?.actor) return false;
  const carried = accessiblePossession(world, actorId, entity.id);
  const stockContainer = requirement.commandFields.some((field) =>
    ['sourceId', 'destinationId'].includes(field),
  );
  const inspected = stockContainer ? inspectedContainer(world, actorId) : undefined;
  if (
    entity.id !== actorId &&
    !carried &&
    inspected?.id !== entity.id &&
    !seesEntity(world, actor, entity)
  )
    return false;
  if (
    (requirement.definitionId &&
      (entity.item?.definitionPin.id !== requirement.definitionId ||
        entity.item.definitionPin.version !== requirement.definitionVersion ||
        entity.item.definitionPin.digest !== requirement.definitionDigest)) ||
    (requirement.entityKind && entity.kind !== requirement.entityKind) ||
    (requirement.maximumHealth !== undefined &&
      (entity.actor?.health ?? Infinity) > requirement.maximumHealth)
  )
    return false;
  if (stockContainer) {
    if (!(entity.container || entity.kind === 'item-pile')) return false;
    if (!carried && inspected?.id !== entity.id) return false;
  }
  const material = requirement.gatheredDefinition;
  if (material) {
    const definition = world.itemDefinitions[material.id];
    if (
      !definition ||
      entity.resource?.definitionId !== material.id ||
      canonicalJson(definitionPin(definition)) !== canonicalJson(material)
    )
      return false;
  }
  if (
    requirement.targetHost &&
    !installedActivityHost(world, requirement.targetHost)?.acceptsTarget?.(world, entity.id)
  )
    return false;
  return true;
}

/** Only the committed custody owner supplies reusable meaning. Its exact lots and
 * revisions prove this attempt; they must never become future transaction authority. */
function supportedStockOccurrence(entry: ActivityOccurrence): boolean {
  if (entry.command.type !== 'transfer-stock') return true;
  const command = entry.command,
    resolution = entry.stockResolution;
  return (
    !!resolution &&
    isDefinitionPin(resolution.definition) &&
    resolution.sourceId === command.sourceId &&
    resolution.destinationId === command.destinationId &&
    resolution.definition.id === command.definitionId &&
    resolution.definition.version === command.definitionVersion &&
    resolution.definition.digest === command.definitionDigest &&
    resolution.quantity === command.quantity &&
    resolution.minimumHeld === command.minimumHeld &&
    Number.isSafeInteger(resolution.destinationRevision) &&
    resolution.destinationRevision >= 0 &&
    Array.isArray(resolution.lots) &&
    resolution.lots.length > 0 &&
    resolution.lots.length <= STOCK_TRANSFER_LIMITS.movedLots &&
    resolution.lots.every(
      (lot) =>
        !!lot &&
        isSafeRecordId(lot.itemId) &&
        Number.isSafeInteger(lot.quantity) &&
        lot.quantity > 0 &&
        Number.isSafeInteger(lot.revision) &&
        lot.revision >= 0 &&
        Number.isSafeInteger(lot.placementRevision) &&
        lot.placementRevision >= 0,
    ) &&
    new Set(resolution.lots.map((lot) => lot.itemId)).size === resolution.lots.length &&
    resolution.lots.reduce((sum, lot) => sum + lot.quantity, 0) === command.quantity &&
    entry.outputs.length > 0 &&
    entry.outputs.every(
      (output) =>
        output.definitionId === command.definitionId &&
        isSafeRecordId(output.itemId) &&
        Number.isSafeInteger(output.quantity) &&
        output.quantity > 0,
    ) &&
    new Set(entry.outputs.map((output) => output.itemId)).size === entry.outputs.length &&
    entry.outputs.reduce((sum, output) => sum + output.quantity, 0) === command.quantity
  );
}
/** A completed neutral attack can demonstrate the ordinary subject action. Keep
 * the exact human occurrence unchanged; never turn a scored phase, point-only shot
 * or controlled parent span into autonomous work or a promised contact/quality.
 * docs/projects/action-execution-and-skill-expression-tech-design.md#53-exact-continuation-and-privacy */
function resolvedLearningOccurrence(entry: ActivityOccurrence): ActivityOccurrence {
  const command = entry.command;
  if (!('manualExecution' in command) || command.manualExecution !== true) return entry;
  if (
    entry.status !== 'completed' ||
    entry.parentId !== undefined ||
    entry.outputs.length !== 0 ||
    entry.attackExecution?.input.kind !== 'ordinary' ||
    !(command.type === 'aim' ? entry.release?.aimTarget : command.targetId)
  )
    return entry.noLearningControl ? entry : { ...entry, noLearningControl: true };
  if (command.type === 'strike') {
    const { manualExecution: _manual, ...ordinary } = command;
    return { ...entry, command: ordinary, noLearningControl: undefined };
  }
  if (command.type === 'aim') {
    const {
      manualExecution: _manual,
      aimPoint: _point,
      aimPointSubject: _pointBody,
      ...ordinary
    } = command;
    return {
      ...entry,
      command: {
        ...ordinary,
        type: 'shoot-once',
        targetId: entry.release!.aimTarget!.id,
      },
      noLearningControl: undefined,
    };
  }
  return entry;
}
/** Generalize only actual native object bindings. Definitions and demonstrated
 * quantities remain fixed; prose and adjacency never prove equivalence. */
function normalizeProvenActivity(
  world: WorldState,
  actorId: string,
  entries: ActivityOccurrence[],
  seed: ActivityLearningSeed,
  preparedManifest?: string,
  describe = true,
): ActivityCandidate | undefined {
  if (entries.length < 2 || entries.length >= ACTIVITY_LIMITS.nodes) return;
  entries = entries.map(resolvedLearningOccurrence);
  if (
    entries.some(
      (entry) =>
        entry.actorId !== actorId ||
        entry.revoked ||
        (entry.resultEvidence !== undefined &&
          !recentResultEligible(world, actorId, entry.resultEvidence)) ||
        entry.noLearningControl ||
        !reusableActivityCommand(world, entry.command.type) ||
        !supportedStockOccurrence(entry) ||
        (entry.command.type === 'tend-fire' && entry.command.onlyWhenLow === true) ||
        entry.status !== 'completed' ||
        !entry.outcome?.ok ||
        entry.incomplete ||
        // Preserve historical records, but do not infer current ingredient quantities
        // for a reusable method from a preparation whose meaning has since changed.
        (entry.command.type === 'cook' && !preparationDefinition(world, entry.command)) ||
        !isActivityCommand(entry.command, activityCommandSyntax(world)),
    )
  )
    return;
  const roles: ActivityMethod['roles'] = {};
  const bindings: Record<string, ActivityBinding> = {};
  const identities = new Map<string, string>();
  const outputs = new Map<
    string,
    { step: string; occurrenceId: string; port: string; quantity: number; ambiguous: boolean }
  >();
  const children: ActivityNode[] = [];
  for (const [index, entry] of entries.entries()) {
    const args: Extract<ActivityNode, { kind: 'invoke' }>['args'] = {};
    const entityFields = new Set(commandEntityFields(entry.command));
    for (const [field, value] of Object.entries(activityCommandFields(entry.command))) {
      if (
        ['id', 'actorId', 'type', 'purpose', 'chosenPurpose', 'humanInitiated'].includes(field) ||
        value === undefined
      )
        continue;
      if (typeof value === 'string' && entityFields.has(field)) {
        const produced = outputs.get(value);
        if (produced && nativeOutputBinding(field)) {
          const required =
            entry.command.type === 'cook' && isNativeInputField(field)
              ? (world.foodPreparations[entry.command.preparationId]?.inputs.find(
                  (input) => `input:${input.role}` === field,
                )?.quantity ?? 1)
              : entry.command.type === 'craft' && isManufactureToolField(field)
                ? (world.recipes[entry.command.recipeId]?.retainedTools.find(
                    (tool) => `tool:${tool.role}` === field,
                  )?.quantity ?? 1)
                : 1;
          const quantity =
            'quantity' in entry.command && field === 'itemId'
              ? (entry.command.quantity ?? required)
              : required;
          const consumed = activityConsumesOutput(entry.command, field);
          if (
            produced.ambiguous ||
            produced.quantity < quantity ||
            !entry.connections.some(
              (link) =>
                link.from === produced.occurrenceId &&
                link.port === produced.port &&
                (consumed
                  ? link.relation === 'material' && (link.quantity ?? 0) >= quantity
                  : link.relation === 'support' ||
                    (link.relation === 'material' && (link.quantity ?? 0) >= quantity)),
            )
          )
            return;
          args[field] = { output: produced.step, port: produced.port, quantity };
          continue;
        }
        const self = activitySelfBinding(field) && value === actorId;
        const identity = canonicalJson([self, value]);
        let role = identities.get(identity);
        if (!role) {
          role = `object${identities.size + 1}`;
          identities.set(identity, role);
          const object = entry.objects[value];
          const definitionId = object?.definitionId;
          if (
            !self &&
            (!object ||
              (['sourceId', 'destinationId'].includes(field) &&
                !definitionId &&
                object.kind !== 'item-pile'))
          )
            return;
          roles[role] = {
            commandFields: [],
            kind: self ? 'self' : 'object',
            ...(!self && definitionId
              ? {
                  definitionId,
                  definitionVersion: object?.definitionVersion,
                  definitionDigest: object?.definitionDigest,
                }
              : !self
                ? { entityKind: object?.kind }
                : {}),
          };
          const entryHealth = entry.effects?.find(
            (effect) => effect.subjectId === value && effect.property === 'health',
          );
          if (
            field === 'targetId' &&
            entryHealth &&
            typeof entryHealth.before === 'number' &&
            ['strike', 'hunt'].includes(entry.command.type)
          ) {
            roles[role]!.maximumHealth = entryHealth.before;
          }
          bindings[role] = value;
        }
        if (!roles[role]!.commandFields.includes(field)) roles[role]!.commandFields.push(field);
        if (entry.command.type === 'gather' && field === 'targetId') {
          const materials = new Set(entry.outputs.map((output) => output.definitionId));
          if (materials.size !== 1) return;
          const definition = world.itemDefinitions[entry.outputs[0]!.definitionId];
          const pin = entry.gatheredDefinition;
          if (
            !definition ||
            !pin ||
            canonicalJson(pin) !== canonicalJson(definitionPin(definition))
          )
            return;
          if (
            roles[role]!.gatheredDefinition &&
            canonicalJson(roles[role]!.gatheredDefinition) !== canonicalJson(pin)
          )
            return;
          roles[role]!.gatheredDefinition = pin;
        }
        const host = activityHostForCommand(world, entry.command.type);
        if (host?.acceptsTarget && ['targetId', 'heatId'].includes(field)) {
          const pin = activityHostPin(host);
          if (
            roles[role]!.targetHost &&
            canonicalJson(roles[role]!.targetHost) !== canonicalJson(pin)
          )
            return;
          roles[role]!.targetHost = pin;
        }
        args[field] = { role };
      } else if (
        reusableActivityLiteral(entry.command.type, field) &&
        (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean')
      ) {
        args[field] = { literal: value };
      } else if (
        field === 'destination' &&
        value &&
        typeof value === 'object' &&
        finitePoint(value) &&
        'surfaceId' in value &&
        typeof value.surfaceId === 'string'
      ) {
        const role = `place${index + 1}`;
        roles[role] = { commandFields: [field], kind: 'place' };
        bindings[role] = { x: value.x, y: value.y, z: value.z, surfaceId: value.surfaceId };
        args[field] = { role };
      } else return;
    }
    const key = `step${index + 1}`;
    const safeName = sharedNativeActivityName(world, entry.command, entry.outputs[0]?.definitionId);
    children.push({
      kind: 'invoke',
      key,
      name: safeName,
      command: entry.command.type,
      args,
      ...(entry.outputs.length
        ? { outputs: entry.outputs.map(({ itemId: _itemId, ...output }) => output) }
        : {}),
    });
    for (const output of entry.outputs)
      outputs.set(output.itemId, {
        step: key,
        occurrenceId: entry.id,
        ...output,
        ambiguous: entry.outputs.filter((other) => other.port === output.port).length !== 1,
      });
  }
  const name = children
    .map((node) => node.name)
    .join(', then ')
    .slice(0, ACTIVITY_LIMITS.text);
  const root: ActivityNode = { kind: 'sequence', name, children };
  const executable = true;
  const manifest = preparedManifest ?? activityManifest(world);
  const signature = canonicalJson({ root, roles, manifest, executable });
  const candidate: ActivityCandidate = {
    seed,
    signature,
    method: {
      executable,
      id: `activity-${contentLabel(signature)}`,
      signature,
      manifest,
      name,
      root,
      roles,
    },
    occurrenceIds: entries.map((entry) => entry.id),
    bindings,
    description: '',
  };
  try {
    validateLearnedActivityMethod(world, candidate.method, true);
    if (describe) candidate.description = activityLearningDescription(name, entries, false);
  } catch {
    // Optional derived work cannot pause physical simulation on overflow.
    return;
  }
  return candidate;
}

function hasSupport(acquisition: ActivityAcquisition): boolean {
  return acquisition.supports.some((support) => !support.revoked);
}

/** Personal destinations are evidence for their exact surface and coordinates,
 * in their original order. Fresh object bindings may vary across attempts. */
export function matchesFixedActivityBindings(
  roles: ActivityMethod['roles'],
  expected: Record<string, ActivityBinding>,
  actual: Record<string, ActivityBinding>,
): boolean {
  return Object.entries(roles).every(([id, role]) => {
    if (role.kind !== 'place') return true;
    const left = expected[id],
      right = actual[id];
    return (
      !!left &&
      typeof left === 'object' &&
      !!right &&
      typeof right === 'object' &&
      left.surfaceId === right.surfaceId &&
      left.x === right.x &&
      left.y === right.y &&
      left.z === right.z
    );
  });
}

interface LearningHistory {
  entries: ActivityOccurrence[];
  byId: Map<string, ActivityOccurrence>;
  order: Map<string, number>;
  failures: Map<string, ActivityOccurrence[]>;
}

function learningHistory(
  actorId: string,
  supplied: readonly ActivityOccurrence[],
): LearningHistory {
  const entries = supplied
    .slice(-ACTIVITY_LIMITS.visits)
    .filter((entry) => entry.actorId === actorId);
  const failures = new Map<string, ActivityOccurrence[]>();
  for (const entry of entries) {
    if (
      entry.revoked ||
      entry.noLearningControl ||
      !('targetId' in entry.command) ||
      !entry.command.targetId ||
      !(
        entry.outcome?.ok === false ||
        (!!entry.outcome?.code && ACTIVITY_LEARNING_FAILURE_CODES.includes(entry.outcome.code))
      )
    )
      continue;
    const related = failures.get(entry.command.targetId) ?? [];
    related.push(entry);
    failures.set(entry.command.targetId, related);
  }
  return {
    entries,
    byId: new Map(entries.map((entry) => [entry.id, entry])),
    order: new Map(entries.map((entry, index) => [entry.id, index])),
    failures,
  };
}

/** Resolve only recorded edges or the exact terminal selection proof. Missing,
 * revoked and oversized dependencies cannot produce a partial reusable trace. */
function provenActivity(
  history: LearningHistory,
  seed: ActivityLearningSeed,
  budget: { visited: number; incomplete: boolean },
): ActivityOccurrence[] | undefined {
  if (seed.kind !== 'selected' && seed.kind !== 'dependency') return;
  const endpoint = history.byId.get(seed.kind === 'selected' ? seed.terminalId : seed.endpointId);
  if (!endpoint || endpoint.revoked) return;
  if (seed.kind === 'selected') {
    const ids = endpoint.selectedSpan;
    if (
      !ids ||
      ids.length < 2 ||
      ids.length >= ACTIVITY_LIMITS.nodes ||
      ids.at(-1) !== endpoint.id ||
      new Set(ids).size !== ids.length ||
      !endpoint.parentId
    )
      return;
    if (budget.visited + ids.length > ACTIVITY_LIMITS.visits) {
      budget.incomplete = true;
      return;
    }
    budget.visited += ids.length;
    const entries: ActivityOccurrence[] = [];
    let before = -1;
    for (const id of ids) {
      const entry = history.byId.get(id);
      const index = history.order.get(id);
      if (!entry || index === undefined) {
        budget.incomplete = true;
        return;
      }
      if (index <= before || entry.parentId !== endpoint.parentId) return;
      before = index;
      entries.push(entry);
    }
    return entries;
  }
  if (
    seed.from !== undefined &&
    !endpoint.connections.some(
      (link) => link.from === seed.from && ['material', 'state', 'support'].includes(link.relation),
    )
  )
    return;
  const selected = new Set<string>();
  const pending = seed.from === undefined ? [endpoint.id] : [seed.from, endpoint.id];
  while (pending.length) {
    const id = pending.pop()!;
    if (selected.has(id)) continue;
    if (budget.visited >= ACTIVITY_LIMITS.visits || selected.size >= ACTIVITY_LIMITS.nodes - 1) {
      budget.incomplete = true;
      return;
    }
    budget.visited++;
    const entry = history.byId.get(id);
    if (!entry) {
      budget.incomplete = true;
      return;
    }
    selected.add(id);
    // A direct pair includes its required support. Only a complete
    // dependency slice follows earlier material and state suppliers.
    for (const connection of entry.connections)
      if (
        connection.relation === 'support' ||
        (seed.from === undefined && connection.relation !== 'purpose')
      )
        pending.push(connection.from);
  }
  if (selected.size < 2) return;
  const trace = [...selected]
    .sort((left, right) => history.order.get(left)! - history.order.get(right)!)
    .map((id) => history.byId.get(id)!);
  if (trace.at(-1)?.id !== endpoint.id) return;
  return trace;
}

function sameTrace(entries: readonly ActivityOccurrence[], ids: readonly string[]): boolean {
  return entries.length === ids.length && entries.every((entry, index) => entry.id === ids[index]);
}

function learningSeeds(entry: ActivityOccurrence): ActivityLearningSeed[] {
  return [
    ...(entry.selectedSpan ? [{ kind: 'selected' as const, terminalId: entry.id }] : []),
    ...entry.connections
      .filter((link) => link.relation !== 'purpose')
      .map((link) => ({
        kind: 'dependency' as const,
        endpointId: entry.id,
        from: link.from,
      })),
    ...(entry.connections.length ? [{ kind: 'dependency' as const, endpointId: entry.id }] : []),
  ];
}

/** Direct callers may supply their ordered trace, but only the actor's actual
 * recorded selection or dependency evidence can authorize it. */
export function normalizeActivity(
  world: WorldState,
  actorId: string,
  entries: ActivityOccurrence[],
  incomplete = false,
): ActivityCandidate | undefined {
  if (incomplete || entries.length < 2 || entries.length >= ACTIVITY_LIMITS.nodes) return;
  const history = learningHistory(actorId, world.actionExperience.occurrences[actorId] ?? []);
  const ids = entries.map((entry) => entry.id);
  const endpoint = history.byId.get(ids.at(-1)!);
  if (!endpoint) return;
  const budget = { visited: 0, incomplete: false };
  for (const seed of learningSeeds(endpoint)) {
    const trace = provenActivity(history, seed, budget);
    if (trace && sameTrace(trace, ids)) return normalizeProvenActivity(world, actorId, trace, seed);
  }
}
/** Other permitted unsuccessful attempts are assessment context, never
 * executable steps or arbitrary caller-supplied support dependencies. */
function relatedLearningFailures(
  world: WorldState,
  history: LearningHistory,
  trace: readonly ActivityOccurrence[],
): ActivityOccurrence[] {
  const ids = new Set(trace.map((entry) => entry.id));
  const targets = new Set(
    trace.flatMap((entry) =>
      'targetId' in entry.command && entry.command.targetId ? [entry.command.targetId] : [],
    ),
  );
  return [...targets]
    .flatMap((target) => history.failures.get(target) ?? [])
    .filter((entry) => !ids.has(entry.id) && reusableActivityCommand(world, entry.command.type))
    .sort((left, right) => history.order.get(left.id)! - history.order.get(right.id)!)
    .slice(-8);
}
/** Bounded pairs, endpoint backward slices and intact selected spans. The caller
 * supplies a scoped history page; missing support stays incomplete. */
export function discoverActivities(
  world: WorldState,
  actorId: string,
  supplied: ActivityOccurrence[],
): {
  candidates: ActivityCandidate[];
  visited: number;
  incomplete: boolean;
  examined: string[];
  more: boolean;
  matchWork: number;
} {
  const history = learningHistory(actorId, supplied);
  const { entries, byId } = history;
  // Serialize installed definitions once per page, only if a trace reaches signing.
  let manifest: string | undefined;
  const assessed = new Set(world.actionExperience.learning[actorId]?.assessed ?? []);
  const owned = world.actionExperience.acquisitions[actorId] ?? {};
  const definitions = new Map(
    Object.keys(owned).map((id) => {
      const method = world.actionExperience.methods[id]!;
      return [method.signature, method] as const;
    }),
  );
  const candidates: ActivityCandidate[] = [];
  const priorExamined = new Set(world.actionExperience.learning[actorId]?.examined ?? []);
  const examined: string[] = [];
  let more = false;
  const budget = { visited: 0, incomplete: supplied.length > ACTIVITY_LIMITS.visits };
  const emit = (trace: ActivityOccurrence[], seed: ActivityLearningSeed): void => {
    const candidate = normalizeProvenActivity(world, actorId, trace, seed, manifest);
    if (!candidate) return;
    manifest = candidate.method.manifest;
    const known = definitions.get(candidate.signature);
    const acquisition = known && owned[known.id];
    if (
      (assessed.has(candidate.signature) && !acquisition) ||
      (acquisition &&
        hasSupport(acquisition) &&
        !matchesFixedActivityBindings(
          candidate.method.roles,
          acquisition.bindings,
          candidate.bindings,
        )) ||
      (acquisition &&
        acquisition.supports.length >= ACTIVITY_LIMITS.links &&
        hasSupport(acquisition)) ||
      acquisition?.supports.some((support) => sameTrace(trace, support.occurrenceIds)) ||
      candidates.some((other) => other.signature === candidate.signature)
    )
      return;
    const failures = relatedLearningFailures(world, history, trace);
    if (failures.length) {
      candidate.otherEvidence = failures.map((entry) => entry.id);
      candidate.description += activityLearningFailureDescription(
        failures.map((entry) => entry.view),
      );
    }
    candidates.push(candidate);
  };
  // Terminal selections are separate evidence from independent dependencies.
  // Evaluate the complete selection before its smaller linked fragments.
  for (const endpoint of [...entries].reverse()) {
    if (endpoint.status !== 'completed' || endpoint.revoked || priorExamined.has(endpoint.id))
      continue;
    const seeds = learningSeeds(endpoint);
    if (!seeds.length) continue;
    if (
      candidates.length >= ACTIVITY_LIMITS.candidates ||
      budget.visited >= ACTIVITY_LIMITS.visits
    ) {
      more = true;
      break;
    }
    for (const seed of seeds) {
      const trace = provenActivity(history, seed, budget);
      if (trace) emit(trace, seed);
      if (
        candidates.length >= ACTIVITY_LIMITS.candidates ||
        budget.visited >= ACTIVITY_LIMITS.visits
      ) {
        more = true;
        break;
      }
    }
    if (!more) examined.push(endpoint.id);
    else break;
  }
  let matchWork = 0;
  const lengths = [
    ...new Set(
      [...definitions.values()]
        .filter(
          (method) =>
            method.root.kind === 'sequence' &&
            method.root.children.every((node) => node.kind === 'invoke'),
        )
        .map((method) => (method.root.kind === 'sequence' ? method.root.children.length : 0)),
    ),
  ].filter((length) => length >= 2);
  for (const candidate of candidates) {
    const trace = candidate.occurrenceIds.map((id) => byId.get(id)!);
    candidate.matches = [];
    for (const length of lengths)
      for (let start = 0; start + length <= trace.length; start++) {
        if (matchWork + length > ACTIVITY_LIMITS.visits) {
          candidate.matchingDeferred = true;
          break;
        }
        matchWork += length;
        const segment = trace.slice(start, start + length);
        const span = normalizeProvenActivity(
          world,
          actorId,
          segment,
          candidate.seed,
          manifest,
          false,
        );
        const definition = span && definitions.get(span.signature);
        if (
          span &&
          definition &&
          owned[definition.id] &&
          hasSupport(owned[definition.id]!) &&
          matchesFixedActivityBindings(
            span.method.roles,
            owned[definition.id]!.bindings,
            span.bindings,
          )
        )
          candidate.matches.push({ methodId: definition.id, occurrenceIds: span.occurrenceIds });
      }
  }
  return { candidates, ...budget, examined, more, matchWork };
}

/** Existing saved-world transaction publishes the immutable definition and private
 * acquisition together. Declining never creates an orphan catalogue entry. */
export function retainActivity(
  world: WorldState,
  actorId: string,
  candidate: ActivityCandidate,
): string | undefined {
  const manifest = activityManifest(world);
  if (!candidate.seed || candidate.method.manifest !== manifest) return;
  const history = learningHistory(actorId, world.actionExperience.occurrences[actorId] ?? []);
  const sources = provenActivity(history, candidate.seed, { visited: 0, incomplete: false });
  if (!sources || !sameTrace(sources, candidate.occurrenceIds)) return;
  const verified = normalizeProvenActivity(
    world,
    actorId,
    sources,
    candidate.seed,
    manifest,
    false,
  );
  if (
    !verified ||
    verified.signature !== candidate.signature ||
    canonicalJson(verified.method) !== canonicalJson(candidate.method) ||
    canonicalJson(verified.bindings) !== canonicalJson(candidate.bindings)
  )
    return;
  const otherEvidence = candidate.otherEvidence ?? [];
  const failures = relatedLearningFailures(world, history, sources).filter((entry) =>
    otherEvidence.includes(entry.id),
  );
  if (failures.length !== otherEvidence.length) return;
  const state = world.actionExperience;
  const owned = (state.acquisitions[actorId] ??= {});
  let method = Object.values(state.methods).find(
    (entry) => entry.signature === candidate.signature,
  );
  if (!method && Object.keys(state.methods).length >= ACTIVITY_LIMITS.definitions) return;
  if (!method) {
    let id = candidate.method.id,
      suffix = 0;
    while (state.methods[id]) id = `${candidate.method.id}-${++suffix}`;
    method = { ...cloneValue(verified.method), id };
  }
  if (!owned[method.id] && Object.keys(owned).length >= ACTIVITY_LIMITS.acquisitions) return;
  const previous = owned[method.id];
  if (previous) {
    const supported = hasSupport(previous);
    if (
      supported &&
      !matchesFixedActivityBindings(method.roles, previous.bindings, verified.bindings)
    )
      return;
    const duplicate = previous.supports.find(
      (support) => canonicalJson(support.occurrenceIds) === canonicalJson(candidate.occurrenceIds),
    );
    if (duplicate) return duplicate.revoked ? undefined : method.id;
    if (previous.supports.length >= ACTIVITY_LIMITS.links) return supported ? method.id : undefined;
  }
  const acquisition = cloneValue<ActivityAcquisition>(
    previous ?? {
      id: method.id,
      methodId: method.id,
      actorId,
      at: world.simTime,
      supports: [],
      status: 'tentative',
      bindings: cloneValue(verified.bindings),
    },
  );
  if (
    previous &&
    !hasSupport(previous) &&
    Object.values(method.roles).some((r) => r.kind === 'place')
  ) {
    acquisition.bindings = cloneValue(verified.bindings);
    acquisition.at = world.simTime;
  }
  acquisition.supports.push({
    occurrenceIds: [...verified.occurrenceIds],
    evidenceIds: [
      ...new Set([
        ...sources.flatMap((entry) => [
          ...entry.evidenceIds,
          ...(entry.resultEvidence ? [resultEvidenceId(entry.resultEvidence)!] : []),
        ]),
        ...failures.flatMap((entry) => [entry.id, ...entry.evidenceIds]),
      ]),
    ],
    revoked: false,
  });
  if (
    new TextEncoder().encode(JSON.stringify(acquisition)).length > ACTIVITY_LIMITS.acquisitionBytes
  )
    return;
  state.methods[method.id] = method;
  owned[method.id] = acquisition;
  return method.id;
}
/** An independently retained method keeps its causal edit address, not personal
 * replay of expired raw results. Cold edit preparation supplies linked occurrences. */
export function retainedActivityEvidence(
  world: WorldState,
  actorId: string,
  sourceId: string,
): boolean {
  const occurrenceId =
    world.actionExperience.occurrences[actorId]?.find(
      (entry) => resultEvidenceId(entry.resultEvidence) === sourceId,
    )?.id ?? sourceId;
  return Object.values(world.actionExperience.acquisitions[actorId] ?? {}).some((acquisition) =>
    acquisition.supports.some(
      (support) =>
        !support.revoked &&
        (support.occurrenceIds.includes(occurrenceId) || support.evidenceIds.includes(sourceId)),
    ),
  );
}

export function revokeActivityEvidence(world: WorldState, actorId: string, ids: string[]): void {
  const selected = new Set(ids);
  for (const entry of world.actionExperience.occurrences[actorId] ?? [])
    if (
      selected.has(entry.id) ||
      entry.evidenceIds.some((id) => selected.has(id)) ||
      (entry.resultEvidence && selected.has(resultEvidenceId(entry.resultEvidence)!))
    )
      entry.revoked = true;
  for (const acquisition of Object.values(world.actionExperience.acquisitions[actorId] ?? {}))
    for (const support of acquisition.supports)
      if (
        support.occurrenceIds.some((id) => selected.has(id)) ||
        support.evidenceIds.some((id) => selected.has(id))
      )
        support.revoked = true;
}
export function acquiredActivities(world: WorldState, actorId: string): ActivityMethod[] {
  const manifest = activityManifest(world);
  return Object.values(world.actionExperience.acquisitions[actorId] ?? {})
    .filter(hasSupport)
    .map((acquisition) => world.actionExperience.methods[acquisition.methodId]!)
    .filter(
      (method) =>
        method &&
        method.manifest === manifest &&
        method.root.kind === 'sequence' &&
        method.root.children.every((node) => {
          if (node.kind !== 'invoke' || !reusableActivityCommand(world, node.command)) return false;
          if (node.command !== 'cook') return true;
          const id = node.args.preparationId,
            version = node.args.preparationVersion,
            digest = node.args.preparationDigest;
          return (
            !!id &&
            'literal' in id &&
            typeof id.literal === 'string' &&
            !!version &&
            'literal' in version &&
            typeof version.literal === 'number' &&
            !!digest &&
            'literal' in digest &&
            typeof digest.literal === 'string' &&
            !!preparationDefinition(world, {
              preparationId: id.literal,
              preparationVersion: version.literal,
              preparationDigest: digest.literal,
            })
          );
        }) &&
        Object.values(method.roles).every((role) => {
          if (role.targetHost && !installedActivityHost(world, role.targetHost)) return false;
          return [
            ...(role.definitionId
              ? [
                  {
                    id: role.definitionId,
                    version: role.definitionVersion,
                    digest: role.definitionDigest,
                  },
                ]
              : []),
            ...(role.gatheredDefinition ? [role.gatheredDefinition] : []),
          ].every((required) => {
            const definition = world.itemDefinitions[required.id];
            return (
              !!definition && canonicalJson(definitionPin(definition)) === canonicalJson(required)
            );
          });
        }),
    );
}
