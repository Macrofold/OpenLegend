import {
  selectedActivityResultMetadata,
  selectedRoutineMovement,
  selectedTemporalPolicy,
  selectedOrdinaryActionRules,
} from './world-composition.js';
import { appendTemporalReceipt } from './temporal-evidence.js';
import activityResultCopy from './activity-result-copy.json' with { type: 'json' };
import { hasMemory } from './living.js';
import {
  accountResultEvidence,
  resultEvidenceId,
  validResultEvidence,
  type ResultEvidence,
} from './result-evidence.js';
import { validAttackExecutionEvidence, validAimPointSubject } from './combat-execution.js';
import { finitePoint } from '@open-legend/spatial';
import { validTimedReleaseInput } from './execution-input.js';
import { validApproachGoal } from './spatial-state.js';
import { isNativeInputField } from './native-inputs.js';
import { releaseGateWork } from './gate-operations.js';
import { activityCommandFields, isManufactureToolField } from './native-command-contracts.js';
import { validActionTargets } from './action-targets.js';
import { entityGet, entityValues } from './entity-collection.js';
import { validResponsePurpose } from './action-capabilities.js';
import { endOwnOffense } from './combat-encounters.js';
import { validExactInventorySources } from './native-command-contracts.js';
import {
  activityInvocationFields,
  activitySelfBinding,
  commandEntityFields,
  nativeBindingKind,
  nativeOutputBinding,
  activityRoleKinds,
  reusableActivityCommand,
  trustedReusableActivityCommand,
  reusableActivityLiteral,
  validActivityBinding,
  exactFields,
} from './native-command-contracts.js';
import { person, personalText } from './narration.js';
import type { Command, Outcome, WorldState } from './types.js';
import { isSafeRecordId } from './records.js';
import { appendMemory, canonicalJson } from './events.js';

import { isActivityCommand, activityCommandSyntax, type ActivityCommandSyntax } from './agency.js';
import {
  nativeCommandSupported,
  installedActivityHost,
  activityCommandSupported,
  activitySpendCeiling,
  trustedActivityHost,
} from './activity-hosts.js';
import { bindActivityCommand, validateChosenActivityControl } from './activity-execution.js';
import { preparationDefinition } from './food-preparation.js';
import { hasRecordFields } from './records.js';
import { isDefinitionPin, sameDefinitionPin } from './state-owners.js';
import { STOCK_TRANSFER_LIMITS } from './stock-transfer.js';
import { cloneValue } from './draft.js';
import { activityManifest, definitionPin } from './world-modules.js';

/** Admission bounds, not promises about how much an actor remembers. Historical
 * records can live in the repository after leaving the resident working set.
 * docs/projects/action-experience-tech-design.md#four-records-one-execution-owner
 */
export const ACTIVITY_LIMITS = {
  nodes: 64,
  depth: 12,
  iterations: 16,
  /** One game day, so "until dawn" is expressible from any hour. */
  waitSeconds: 86400,
  facts: 48,
  detailEntries: 16,
  text: 500,
  outputs: 16,
  links: 64,
  candidates: 4,
  visits: 512,
  definitions: 256,
  acquisitions: 64,
  page: 128,
  expandedWork: 4096,
  assessed: 1024,
  assessmentBytes: 262144,
  acquisitionBytes: 65536,
  recordBytes: 32768,
  retainedRecords: 100000,
} as const;

/** Ordinary bounded activity projection, also used by received-result validation. */
export const ACTIVITY_DISPLAY_BYTES = 16000;

export interface ActivityOutput {
  port: string;
  itemId: string;
  definitionId: string;
  quantity: number;
}
export interface ActivityConnection {
  from: string;
  relation: 'material' | 'support' | 'state' | 'purpose';
  quantity?: number;
  port?: string;
}
/** These are permitted, event-time observations, never privileged snapshots. */
export type ActivityScalar = string | number | boolean;
export type ActivityRow = Record<string, ActivityScalar | ActivityScalar[]>;
export type ActivityDetail =
  | ActivityScalar
  | ActivityScalar[]
  | ActivityRow
  | ActivityRow[]
  | Record<string, ActivityRow | ActivityRow[]>;
export interface ActivityFact {
  name: string;
  value: ActivityDetail;
  critical: boolean;
  sentence?: string;
}
export interface ActivityView {
  name: string;
  actor?: string;
  target?: string;
  tool?: string;
  facts: ActivityFact[];
  children?: ActivityView[];
  result?: string;
}
export interface ActivityOccurrence {
  attackExecution?: import('./combat-execution.js').AttackExecutionEvidence;
  release?: {
    eventId: string;
    aimTarget?: import('./combat-execution.js').AimPointSubject;
    tool: import('./world-modules.js').DefinitionPin;
    family?: import('./world-modules.js').DefinitionPin;
    competence?: number;
    accuracy: number;
    ammunitionItemId: string;
    ammunitionDefinitionId: string;
    quantity: 1;
    hit?: boolean;
    damage?: number;
  };
  id: string;
  actorId: string;
  commandId: string;
  actionId: string;
  parentId?: string;
  parentName?: string;
  /** The finished intact plan's ordered realized children, on its last receipt. */
  selectedSpan?: string[];
  /** Exact meaning of the material actually produced by completed gathering. */
  gatheredDefinition?: import('./world-modules.js').DefinitionPin;
  methodId?: string;
  at: number;
  endedAt?: number;
  command: Command;
  objects: Record<
    string,
    { kind: string; definitionId?: string; definitionVersion?: number; definitionDigest?: string }
  >;
  view: ActivityView;
  status: 'running' | 'completed' | 'blocked' | 'cancelled';
  outputs: ActivityOutput[];
  connections: ActivityConnection[];
  outcome?: Outcome;
  evidenceIds: string[];
  /** Reference to the personal result; the execution record is not a recall store. */
  resultEvidence?: ResultEvidence;
  effects?: {
    id: string;
    subjectId: string;
    label: string;
    property: string;
    unit?: string;
    before: ActivityScalar;
    after: ActivityScalar;
  }[];
  /** Changed only by explicit evidence correction/revocation, not compaction. */
  revoked?: boolean;
  incomplete?: boolean;
  /** Trusted native admission links reusable meaning to one actual lot attempt. */
  stockResolution?: import('./stock-transfer.js').StockTransferAdmission;
  /** Requested guarded controls are one-session evidence, not inferred methods. */
  noLearningControl?: boolean;
}

/** Snapshot only the facts used by selected recording policy before an event batch
 * can finish or replace the activity. No live occurrence escapes into a memory. */
export function activityRecordingContext(
  entry: ActivityOccurrence,
): import('./attention.js').ActivityRecordingContext {
  const result = entry.outcome;
  return {
    commandType: entry.command.type,
    status: entry.status,
    bound: !!(
      entry.parentId ||
      entry.methodId ||
      entry.command.chosenPurpose ||
      entry.connections.length ||
      entry.incomplete ||
      entry.revoked ||
      result?.goalId ||
      result?.planId
    ),
    effects: !!entry.effects?.length,
    outputs: !!(
      entry.outputs.length ||
      result?.outputs?.length ||
      result?.itemId ||
      result?.entityId ||
      result?.recipeId
    ),
    spending: result?.spent !== undefined && result.spent !== 0,
    ...(result ? { outcome: { ok: result.ok, code: result.code } } : {}),
  };
}

export type ActivityPredicate =
  | { test: 'registered'; definition: import('./world-modules.js').DefinitionPin; role: string }
  | { test: 'alive' | 'available' | 'equipped' | 'lit'; role: string }
  | { test: 'output'; step: string; port: string; quantity: number }
  /** The actor's own accessible possessions hold at least this many of a definition. */
  | { test: 'holding'; definitionId: string; quantity: number }
  /** Simulation time has reached an absolute deadline bound when the request was admitted. */
  | { test: 'time'; at: number };
export type ActivityBinding = string | import('@open-legend/spatial').SurfacePoint;
export type ActivityArgument =
  | { role: string }
  | { output: string; port: string; quantity: number }
  | { literal: string | number | boolean };
/** Chosen future work retains exact meaning without claiming its future stock. */
export type ActivityRequirement =
  | { kind: 'recipe'; definition: import('./world-modules.js').DefinitionPin }
  | { kind: 'work-policy'; definition: import('./world-modules.js').DefinitionPin }
  | {
      kind: 'body-policy';
      definition: import('./world-modules.js').DefinitionPin;
    }
  | { kind: 'item-definition'; definition: import('./world-modules.js').DefinitionPin }
  | {
      kind: 'source';
      role: string;
      definition: import('./world-modules.js').DefinitionPin;
      workSeconds: number;
    }
  | { kind: 'item'; role: string; definition: import('./world-modules.js').DefinitionPin };
export interface ActivityQuantity {
  command: 'eat' | 'gather' | 'craft';
  requested: number;
  unitLabel: string;
}
/** Progress describes actual matching native completions, not entered iterations. */
export function validateActivityQuantity(root: ActivityNode, value: ActivityQuantity): void {
  if (
    !hasRecordFields(value, ['command', 'requested', 'unitLabel']) ||
    !['eat', 'gather', 'craft'].includes(value.command) ||
    !Number.isSafeInteger(value.requested) ||
    value.requested < 1 ||
    value.requested > ACTIVITY_LIMITS.iterations ||
    typeof value.unitLabel !== 'string' ||
    !value.unitLabel.trim() ||
    value.unitLabel.length > ACTIVITY_LIMITS.text
  )
    throw new Error('Invalid selected activity quantity.');
  const matches = (node: ActivityNode) => node.kind === 'invoke' && node.command === value.command;
  if (
    !(
      root.kind === 'sequence' &&
      root.children.length === value.requested &&
      root.children.every(matches)
    ) &&
    !(
      root.kind === 'repeat' &&
      root.finishAtMaximum === true &&
      root.maximum === value.requested &&
      matches(root.body)
    )
  )
    throw new Error('The selected quantity does not describe this finite activity.');
}
export type ActivityNode = { requirements?: ActivityRequirement[] } & (
  | {
      kind: 'invoke';
      key: string;
      name: string;
      command: Command['type'];
      args: Record<string, ActivityArgument>;
      outputs?: Omit<ActivityOutput, 'itemId'>[];
    }
  | { kind: 'sequence'; name: string; children: ActivityNode[] }
  | { kind: 'branch'; name: string; when: ActivityPredicate; yes: ActivityNode; no?: ActivityNode }
  | {
      kind: 'repeat';
      name: string;
      until: ActivityPredicate;
      maximum: number;
      finishAtMaximum?: true;
      body: ActivityNode;
    }
  | { kind: 'wait'; name: string; until: ActivityPredicate; seconds: number }
);
export interface ActivityMethod {
  executable: boolean;
  id: string;
  signature: string;
  manifest: string;
  name: string;
  root: ActivityNode;
  roles: Record<
    string,
    {
      commandFields: string[];
      kind: 'object' | 'place' | 'self';
      definitionId?: string;
      definitionVersion?: number;
      definitionDigest?: string;
      entityKind?: string;
      maximumHealth?: number;
      /** A source must provide the material actually produced in the learner's trace. */
      gatheredDefinition?: import('./world-modules.js').DefinitionPin;
      /** The installed adapter, rather than an entity label, supplies target compatibility. */
      targetHost?: import('./world-modules.js').DefinitionPin;
    }
  >;
}
export interface ActivityAcquisition {
  id: string;
  methodId: string;
  actorId: string;
  at: number;
  supports: { occurrenceIds: string[]; evidenceIds: string[]; revoked: boolean }[];
  status: 'tentative';
  bindings: Record<string, ActivityBinding>;
}
export interface ActivityLearningCursor {
  after: string | null;
  position?: number;
  examined?: string[];
  pending: string[];
  assessed: string[];
}
export interface ActionExperienceState {
  version: 1;
  /** Monotone admission count includes cold repository records. Never decremented
   * by residency compaction; a full allowance refuses new recorded work. */
  admitted: number;
  occurrences: Record<string, ActivityOccurrence[]>;
  methods: Record<string, ActivityMethod>;
  acquisitions: Record<string, Record<string, ActivityAcquisition>>;
  learning: Record<string, ActivityLearningCursor>;
  current: Record<string, string>;
  active: Record<string, { actorId: string; occurrenceId: string }>;
  items: Record<
    string,
    { actorId: string; occurrenceId: string; port: string; quantity: number; ambiguous?: boolean }[]
  >;
  changes: Record<string, { actorId: string; occurrenceId: string }[]>;
}
export const emptyActionExperience = (): ActionExperienceState => ({
  version: 1,
  admitted: 0,
  occurrences: {},
  methods: {},
  acquisitions: {},
  learning: {},
  current: {},
  active: {},
  items: {},
  changes: {},
});

/** Recording a committed transaction does not make its revision-bound command a
 * reusable plan. Such transactions remain inspectable through the same history. */
export function isRecordedActivityCommand(
  command: Command,
  syntax: ActivityCommandSyntax,
): boolean {
  if (isActivityCommand(command, syntax)) return true;
  if (!command || !isSafeRecordId(command.id) || !isSafeRecordId(command.actorId)) return false;
  // A past storage walk is inspectable, but it cannot be replayed as a plan.
  if (command.type === 'move' && command.approach?.storage)
    return command.destination === undefined && validApproachGoal(command.approach);
  if (command.type === 'release-shot')
    return (
      isSafeRecordId(command.aimId) &&
      (command.aimTarget === undefined ||
        (!command.aimPoint && validAimPointSubject(command.aimTarget))) &&
      (command.aimPoint === undefined || finitePoint(command.aimPoint)) &&
      (command.aimPointSubject === undefined ||
        (!!command.aimPoint && validAimPointSubject(command.aimPointSubject))) &&
      (command.releaseInput === undefined || validTimedReleaseInput(command.releaseInput))
    );
  if (command.type === 'release-strike')
    return (
      isSafeRecordId(command.expectedActionId) &&
      (command.releaseInput === undefined || validTimedReleaseInput(command.releaseInput))
    );
  if (command.type === 'recover') return true;
  if (command.type === 'learn-record')
    return (
      isSafeRecordId(command.itemId) &&
      Number.isSafeInteger(command.expectedRevision) &&
      Number.isSafeInteger(command.placementRevision) &&
      isDefinitionPin(command.recordPin)
    );
  if (command.type === 'teach')
    return isSafeRecordId(command.targetId) && isSafeRecordId(command.recipeId);
  if (command.type === 'unequip')
    return (
      isSafeRecordId(command.itemId) &&
      Number.isSafeInteger(command.expectedRevision) &&
      Number.isSafeInteger(command.placementRevision)
    );
  if (
    ['transfer-item', 'split-item', 'merge-item'].includes(command.type) &&
    'targetRevision' in command
  )
    return (
      (!('sources' in command) ||
        command.sources === undefined ||
        (command.type === 'transfer-item' &&
          validExactInventorySources(command.sources, command.quantity))) &&
      isSafeRecordId(command.itemId) &&
      isSafeRecordId(command.targetId) &&
      Number.isSafeInteger(command.quantity) &&
      command.quantity > 0 &&
      [command.expectedRevision, command.placementRevision, command.targetRevision].every(
        (value) => typeof value === 'number' && Number.isSafeInteger(value) && value >= 0,
      )
    );
  return false;
}

/** Exact event-time facts for the personal record, independent of prompt/display budgets.
 * Summaries never replace the source facts. docs/engine-and-world-boundaries.md#preserve-precise-history-and-solve-the-general-cause */
export function activityRecordText(view: ActivityView): string {
  const facts = view.facts.map(
    (fact) =>
      `${fact.name}: ${typeof fact.value === 'string' ? fact.value : JSON.stringify(fact.value)}`,
  );
  return [
    view.name,
    ...(view.actor ? [`actor: ${view.actor}`] : []),
    ...(view.target ? [`target: ${view.target}`] : []),
    ...(view.tool ? [`tool: ${view.tool}`] : []),
    ...facts,
    ...(view.children?.map(activityRecordText) ?? []),
    ...(view.result ? [`Result: ${view.result}`] : []),
  ].join('; ');
}

/** Input is already scoped by the observation owner. Labels and sentences cover
 * common facts; only critical unhandled data reaches the narrow JSON fallback. */
export function projectActivity(
  view: ActivityView,
  header?: 'Can do' | 'Doing now' | 'What happened' | 'Remaining',
  byteLimit = ACTIVITY_DISPLAY_BYTES,
  detailDepth = ACTIVITY_LIMITS.depth as number,
) {
  if (!Number.isInteger(detailDepth) || detailDepth < 0 || detailDepth > ACTIVITY_LIMITS.depth)
    throw new Error('Invalid activity detail depth.');
  // Brackets/newlines in names or quoted speech are data, never new steps.
  const prose = (value: string): string =>
    value
      .replaceAll('[', '［')
      .replaceAll(']', '］')
      .replace(/[\r\n]+/g, ' ');
  const safeDetail = (value: unknown, depth = 0): void => {
    if (depth > 4) throw new Error('Activity detail nesting exceeded.');
    if (typeof value === 'number' && !Number.isFinite(value))
      throw new Error('Non-finite activity detail.');
    if (value === null || !['string', 'number', 'boolean', 'object'].includes(typeof value))
      throw new Error('Unsupported activity detail.');
    if (typeof value === 'string' && value.length > ACTIVITY_LIMITS.text)
      throw new Error('Activity detail text exceeded.');
    if (value && typeof value === 'object') {
      if (Object.keys(value).length > ACTIVITY_LIMITS.detailEntries)
        throw new Error('Activity detail size exceeded.');
      for (const [label, child] of Object.entries(value)) {
        if (
          !Array.isArray(value) &&
          (!label.trim() || label.length > 80 || /[_.:]|^(id|schema|kind|code|basis)$/i.test(label))
        )
          throw new Error('Activity detail needs a plain human label.');
        safeDetail(child, depth + 1);
      }
    }
  };
  const prepare = (optional: boolean) => {
    const covered: string[] = [],
      fallback: string[] = [];
    let count = 0,
      omitted = false;
    const render = (node: ActivityView, depth: number, path: string): string => {
      if (++count > ACTIVITY_LIMITS.nodes || depth > ACTIVITY_LIMITS.depth)
        throw new Error('Activity display structure exceeded.');
      if (
        typeof node.name !== 'string' ||
        !node.name.trim() ||
        node.name.length > ACTIVITY_LIMITS.text ||
        !Array.isArray(node.facts) ||
        node.facts.length > ACTIVITY_LIMITS.facts
      )
        throw new Error('Invalid activity display.');
      const details = [
        node.actor && `actor: ${prose(node.actor)}`,
        node.target && `target: ${prose(node.target)}`,
        node.tool && `tool: ${prose(node.tool)}`,
      ].filter(Boolean);
      const extra: Record<string, ActivityDetail> = {};
      for (const [index, fact] of node.facts.entries()) {
        if (!fact.critical && (!optional || depth > detailDepth)) {
          omitted = true;
          continue;
        }
        safeDetail(fact.value);
        if (!fact.name.trim() || fact.name.length > 80)
          throw new Error('A missing fact needs a readable description before it can be supplied.');
        const key = `${path}.facts.${index}`;
        if (fact.sentence) details.push(prose(fact.sentence));
        else if (typeof fact.value !== 'object')
          details.push(`${prose(fact.name)}: ${prose(String(fact.value))}`);
        else if (fact.critical) {
          extra[fact.name] = fact.value;
          fallback.push(key);
        } else {
          omitted = true;
          continue;
        }
        covered.push(key);
      }
      const children = node.children
        ?.map(
          (child, index) =>
            `${depth >= detailDepth ? `Step ${index + 1} within ${prose(node.name)}: ` : ''}${render(child, depth + 1, `${path}.${index}`)}`,
        )
        .join('; ');
      return `${prose(node.name)}${details.length ? ` (${details.join('; ')})` : ''}${children ? (depth >= detailDepth ? `. Nested layout is not shown. ${children}` : ` [${children}]`) : ''}${node.result && node.result !== node.children?.at(-1)?.result ? `. Result: ${prose(node.result)}` : ''}${Object.keys(extra).length ? `. Extra details: ${JSON.stringify(extra)}` : ''}`;
    };
    let text = `${header ? `${header}: ` : ''}${render(view, 0, 'action')}`;
    if (omitted) text += '. Optional details are not shown.';
    return { text, covered, fallback, omitted, bytes: new TextEncoder().encode(text).length };
  };
  const full = prepare(true);
  if (full.bytes <= byteLimit) return full;
  const required = prepare(false);
  if (required.bytes > byteLimit)
    throw new Error(
      'Required activity information exceeds the input budget; preparation is unfinished.',
    );
  return required;
}
export function renderActivity(
  view: ActivityView,
  header?: 'Can do' | 'Doing now' | 'What happened' | 'Remaining',
): string {
  return projectActivity(view, header).text;
}

export function occurrenceFor(
  world: WorldState,
  actorId: string,
  actionId: string,
): ActivityOccurrence | undefined {
  return world.actionExperience.occurrences[actorId]?.find((entry) => entry.actionId === actionId);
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

/** Project committed results, retaining event-time wording and observed changes;
 * never describe a recipe's possible future yield as a completed result. */
export function activityResultFacts(
  world: WorldState,
  outputs: readonly ActivityOutput[],
  recorded?: readonly ActivityFact[],
): ActivityFact[] {
  if (recorded)
    return recorded.filter(
      (fact) => fact.name === activityResultCopy.produced || fact.name === 'observed changes',
    );
  const produced = outputs.map((output) => ({
    quantity: output.quantity,
    material:
      world.itemDefinitions[output.definitionId]?.name ?? activityResultCopy.unknownMaterial,
  }));
  return produced.length
    ? [
        {
          name: activityResultCopy.produced,
          // Each admitted label retains its own text bound; several valid outputs
          // must not fail because their combined sentence exceeds one label's limit.
          value: produced.map(({ quantity, material }) => ({
            [activityResultCopy.quantity]: quantity,
            [activityResultCopy.material]: material,
          })),
          sentence: `${activityResultCopy.producedPrefix}${produced.map(({ quantity, material }) => `${quantity} ${material}`).join(', ')}`,
          critical: true,
        },
      ]
    : [];
}

/** Actual material debits establish their own causal links at commit. A retained
 * item can instead use the exact custody provenance at admission. */
export function activityConsumesOutput(command: Command, field: string): boolean {
  return (
    (command.type === 'cook' && isNativeInputField(field)) ||
    (command.type === 'eat' && field === 'itemId') ||
    (command.type === 'tend-fire' && field === 'itemId') ||
    field === 'ammoItemId'
  );
}
/** Prepare the exact retained record without installing it or changing owned history.
 * Previews must keep size/display admission even when they skip disposable effects.
 * docs/action-capabilities.md#action-availability-and-temporary-execution */
export function prepareActivity(
  world: WorldState,
  command: Command,
  actionId: string,
  view: ActivityView,
  parentId?: string,
): { record: ActivityOccurrence; existing: boolean } | Outcome {
  // A learned success may reproduce the physical action, never a human's one-attack consent.
  const { humanInitiated: _human, ...recordable } = command;
  command = recordable;
  if (
    ['strike', 'hunt', 'aim', 'shoot-once', 'release-shot', 'release-strike'].includes(
      command.type,
    ) &&
    'lethalPermission' in command
  ) {
    const { lethalPermission: _permission, ...physical } = command;
    command = physical;
  }
  if (command.chosenPurpose !== undefined && !validResponsePurpose(command.chosenPurpose))
    return {
      ok: false,
      code: 'invalid-purpose',
      message: 'The selected purpose binding is malformed.',
    };
  const state = world.actionExperience;
  const entries = state.occurrences[command.actorId] ?? [];
  const existing = entries.find((entry) => entry.commandId === command.id);
  if (existing) return { record: existing, existing: true };
  const objects: ActivityOccurrence['objects'] = {};
  const entityFields = new Set(commandEntityFields(command));
  for (const [field, value] of Object.entries(activityCommandFields(command))) {
    if (!entityFields.has(field) || typeof value !== 'string') continue;
    const entity = entityGet(world.entities, value);
    if (!entity) continue;
    objects[value] = {
      kind: entity.kind,
      ...(entity.item
        ? {
            definitionId: entity.item.definitionPin.id,
            definitionVersion: entity.item.definitionPin.version,
            definitionDigest: entity.item.definitionPin.digest,
          }
        : {}),
    };
  }
  if ('sources' in command && command.sources) {
    for (const source of command.sources) {
      const entity = entityGet(world.entities, source.itemId);
      if (entity?.item)
        objects[source.itemId] = {
          kind: entity.kind,
          definitionId: entity.item.definitionPin.id,
          definitionVersion: entity.item.definitionPin.version,
          definitionDigest: entity.item.definitionPin.digest,
        };
    }
  }
  const record: ActivityOccurrence = {
    ...(('manualExecution' in command && command.manualExecution) ||
    ('aimPoint' in command && command.aimPoint) ||
    command.type === 'release-strike' ||
    (command.type === 'release-shot' && !!command.releaseInput) ||
    ['practice-shot', 'coaching'].includes(command.type) ||
    ('sources' in command && command.sources)
      ? { noLearningControl: true }
      : {}),
    id: command.id,
    commandId: command.id,
    actionId,
    actorId: command.actorId,
    ...(parentId ? { parentId } : {}),
    at: world.simTime,
    // A learned frontier can supply a draft plan step; history owns a plain snapshot.
    command: cloneValue(command),
    objects,
    view,
    status: 'running',
    outputs: [],
    connections: [],
    evidenceIds: [],
  };
  // A concrete supplied item can be the output of earlier work even if this
  // action moves or equips it without consuming it. Reuse the lot owner's
  // exact provenance; mixtures and other actors' work are external inputs.
  for (const [field, value] of Object.entries(activityCommandFields(command))) {
    if (
      !nativeOutputBinding(field) ||
      activityConsumesOutput(command, field) ||
      typeof value !== 'string'
    )
      continue;
    const sources = state.items[value];
    const source = sources?.length === 1 ? sources[0] : undefined;
    const item = entityGet(world.entities, value)?.item;
    if (
      source &&
      item &&
      !source.ambiguous &&
      source.actorId === command.actorId &&
      source.occurrenceId !== record.id &&
      source.quantity >= item.quantity &&
      !record.connections.some(
        (link) => link.from === source.occurrenceId && link.port === source.port,
      ) &&
      record.connections.length < ACTIVITY_LIMITS.links
    )
      record.connections.push({
        from: source.occurrenceId,
        relation: 'support',
        port: source.port,
      });
  }
  const plan = entityGet(world.entities, command.actorId)?.actor?.agency.plan;
  if (
    parentId &&
    plan?.id === parentId &&
    (plan.activity?.control || plan.activity?.request?.quantity) &&
    plan.steps.some((step) => step.id === command.id && step.activityKey)
  )
    record.noLearningControl = true;
  if (parentId && plan?.id === parentId) {
    const method = plan.activity?.methodId ? state.methods[plan.activity.methodId] : undefined;
    const name =
      plan.activity?.request?.name ??
      method?.name ??
      plan.steps.find((step) => step.command.purpose)?.command.purpose;
    if (name) record.parentName = name;
    if (method) record.methodId = method.id;
  }
  const problem = activityRecordProblem(record);
  return problem ?? { record, existing: false };
}
export function beginActivity(
  world: WorldState,
  command: Command,
  actionId: string,
  view: ActivityView,
  parentId?: string,
): ActivityOccurrence | Outcome {
  const prepared = prepareActivity(world, command, actionId, view, parentId);
  if ('ok' in prepared) return prepared;
  const { record } = prepared;
  if (prepared.existing) return record;
  const state = world.actionExperience;
  const entries = (state.occurrences[command.actorId] ??= []);
  entries.push(record);
  state.admitted++;
  state.current[command.actorId] = actionId;
  state.active[actionId] = { actorId: command.actorId, occurrenceId: record.id };
  state.learning[command.actorId] ??= { after: null, pending: [], assessed: [] };
  return record;
}

/** Find the exact recent child receipt within the learner's bounded history read. */
export function selectedActivityReceipt(
  world: WorldState,
  actorId: string,
  planId: string,
  stepId: string,
): ActivityOccurrence | undefined {
  const entries = world.actionExperience.occurrences[actorId] ?? [];
  for (
    let index = entries.length - 1;
    index >= Math.max(0, entries.length - ACTIVITY_LIMITS.visits);
    index--
  ) {
    const entry = entries[index]!;
    if (
      entry.id === stepId &&
      entry.parentId === planId &&
      entry.status === 'completed' &&
      entry.outcome?.ok
    )
      return entry;
  }
}

/** Pin an intact selection to its actual terminal occurrence. Missing or oversized
 * receipt coverage is ineligible for optional learning; the plan still completes. */
export function closeActivitySelection(
  world: WorldState,
  actorId: string,
  plan: import('./agency.js').ActorPlan,
): void {
  if (!plan.intactSelection) return;
  delete plan.intactSelection;
  if (
    plan.status !== 'completed' ||
    plan.steps.some((step) => step.status !== 'completed') ||
    (plan.activity &&
      (plan.activity.control ||
        plan.activity.cancelledKeys?.length ||
        plan.activity.pending.length ||
        plan.activity.serial >= ACTIVITY_LIMITS.nodes))
  )
    return;
  const ids = plan.activity
    ? Array.from({ length: plan.activity.serial }, (_, index) => `${plan.id}:step:${index + 1}`)
    : plan.steps.map((step) => step.id);
  if (ids.length < 2 || ids.length >= ACTIVITY_LIMITS.nodes) return;
  const terminal = selectedActivityReceipt(world, actorId, plan.id, ids.at(-1)!);
  if (!terminal) return;
  if (activityRecordProblem({ ...terminal, selectedSpan: ids })) return;
  terminal.selectedSpan = ids;
  const cursor = world.actionExperience.learning[actorId]!;
  if (cursor.examined) cursor.examined = cursor.examined.filter((id) => id !== terminal.id);
  if (!cursor.pending.includes(terminal.id)) cursor.pending.push(terminal.id);
  if (cursor.pending.length > ACTIVITY_LIMITS.page) cursor.pending.shift();
}
export function bindActivityAction(
  world: WorldState,
  entry: ActivityOccurrence,
  actionId: string,
): void {
  delete world.actionExperience.active[entry.actionId];
  entry.actionId = actionId;
  world.actionExperience.current[entry.actorId] = actionId;
  world.actionExperience.active[actionId] = { actorId: entry.actorId, occurrenceId: entry.id };
}
export function activeActivity(
  world: WorldState,
  actionId: string,
): ActivityOccurrence | undefined {
  const ref = world.actionExperience.active[actionId];
  return (
    ref &&
    world.actionExperience.occurrences[ref.actorId]?.find((entry) => entry.id === ref.occurrenceId)
  );
}
/** Called by the lot owner with actual committed amounts. Merged provenance can
 * identify contributors, but never pretends to identify indistinguishable units. */
export function connectActivityItem(
  world: WorldState,
  type: 'split' | 'merge' | 'consume',
  sourceId: string,
  quantity: number,
  cause: string,
  targetId?: string,
): void {
  const state = world.actionExperience;
  const sources = state.items[sourceId];
  if (!sources?.length) return;
  const entry = activeActivity(world, cause);
  const sourceSize =
    (entityGet(world.entities, sourceId)?.item?.quantity ?? 0) + (type === 'split' ? quantity : 0);
  const ambiguous =
    sources.length > 1 ||
    sources.some((source) => source.ambiguous) ||
    sources.reduce((sum, source) => sum + source.quantity, 0) < sourceSize;
  if (type === 'consume' && entry) {
    recordConsumedSources(entry, sources, quantity, ambiguous);
  }
  if (targetId) {
    const target = (state.items[targetId] ??= []);
    for (const source of sources) {
      const prior = target.find(
        (value) =>
          value.actorId === source.actorId &&
          value.occurrenceId === source.occurrenceId &&
          value.port === source.port,
      );
      const moved = Math.min(quantity, source.quantity);
      if (prior) {
        prior.quantity += moved;
        prior.ambiguous ||= ambiguous;
      } else if (target.length < ACTIVITY_LIMITS.links)
        target.push({ ...source, quantity: moved, ...(ambiguous ? { ambiguous: true } : {}) });
    }
  }
  const remaining =
    type === 'merge'
      ? 0
      : Math.max(
          0,
          (entityGet(world.entities, sourceId)?.item?.quantity ?? 0) -
            (type === 'consume' ? quantity : 0),
        );
  for (const source of sources) {
    // In a mixture, each number is only an upper bound on a source's remaining
    // units. Never publish those bounds as exact consumption quantities.
    source.quantity = ambiguous
      ? Math.min(source.quantity, remaining)
      : Math.max(0, source.quantity - quantity);
    source.ambiguous ||= ambiguous;
  }
  if (sources.every((source) => source.quantity === 0)) delete state.items[sourceId];
}
function recordConsumedSources(
  entry: ActivityOccurrence,
  sources: ActionExperienceState['items'][string],
  quantity: number,
  ambiguous: boolean,
): void {
  for (const source of sources) {
    if (source.actorId !== entry.actorId || source.occurrenceId === entry.id) continue;
    if (entry.connections.length >= ACTIVITY_LIMITS.links) break;
    entry.connections.push({
      from: source.occurrenceId,
      relation: 'material',
      port: source.port,
      ...(!ambiguous ? { quantity: Math.min(quantity, source.quantity) } : {}),
    });
  }
  if (ambiguous) entry.incomplete = true;
  if (
    ambiguous &&
    !entry.view.facts.some((fact) => fact.name === activityResultCopy.ingredientHistory)
  )
    entry.view.facts.push({
      name: activityResultCopy.ingredientHistory,
      value: activityResultCopy.mixedIngredientHistory,
      critical: true,
    });
}
export function connectActivityState(
  world: WorldState,
  targetId: string,
  cause: string,
  before: number,
  after: number,
  permitted: boolean,
): void {
  const state = world.actionExperience;
  const entry = activeActivity(world, cause);
  const previous = state.changes[targetId] ?? [];
  if (entry && permitted) {
    for (const prior of previous)
      if (
        prior.actorId === entry.actorId &&
        prior.occurrenceId !== entry.id &&
        !entry.connections.some(
          (link) => link.from === prior.occurrenceId && link.relation === 'state',
        )
      ) {
        if (entry.connections.length < ACTIVITY_LIMITS.links)
          entry.connections.push({ from: prior.occurrenceId, relation: 'state' });
        else entry.incomplete = true;
      }
    recordActivityEffect(world, cause, {
      subjectId: targetId,
      property: 'health',
      before,
      after,
    });
    state.changes[targetId] = [
      ...previous,
      { actorId: entry.actorId, occurrenceId: entry.id },
    ].slice(-ACTIVITY_LIMITS.iterations);
  } else if (before !== after) {
    // An unobserved/external change breaks complete causal support. Later work can
    // still retain the observed entry condition, never another actor's private work.
    delete state.changes[targetId];
  }
}
/** The committing family supplies already permitted actual values, after clamps.
 * A change is one effect on a subject, never another child action to count twice. */
export function recordActivityEffect(
  world: WorldState,
  cause: string,
  effect: Omit<NonNullable<ActivityOccurrence['effects']>[number], 'id' | 'label'>,
): void {
  const entry = activeActivity(world, cause);
  if (!entry) return;
  const effects = (entry.effects ??= []);
  const previous = effects.find(
    (value) => value.subjectId === effect.subjectId && value.property === effect.property,
  );
  if (previous) previous.after = effect.after;
  else {
    if (effects.length >= ACTIVITY_LIMITS.outputs)
      throw new Error('The admitted action effect allowance is full.');
    effects.push({
      ...effect,
      label: personalText(world, entry.actorId, { parts: [person(effect.subjectId, 'object')] }),
      id: `${entry.id}:effect:${effects.length}`,
    });
  }
  const fact: ActivityFact = {
    name: 'observed changes',
    critical: true,
    value: effects.map(({ label, property, unit, before, after }) => ({
      target: label,
      property,
      ...(unit ? { unit } : {}),
      before,
      after,
    })),
    sentence: effects
      .map((value) => {
        const { label, property, before, after } = value;
        if (typeof before === 'boolean' && typeof after === 'boolean')
          return `${label}: ${property} ${before === after ? `remained ${after ? 'active' : 'inactive'}` : after ? 'began' : 'ended'}`;
        const change =
          typeof before === 'number' && typeof after === 'number' ? after - before : undefined;
        return `${label}: ${property} ${before} to ${after}${change === undefined ? '' : ` (${change >= 0 ? '+' : ''}${change})`}`;
      })
      .join('; '),
  };
  const index = entry.view.facts.findIndex((value) => value.name === fact.name);
  if (index < 0) entry.view.facts.push(fact);
  else entry.view.facts[index] = fact;
}
export function endActivity(
  world: WorldState,
  actorId: string,
  actionId: string,
  result: Outcome,
): ResultEvidence | undefined {
  const work = entityGet(world.entities, actorId)?.actor?.action;
  if (work?.id === actionId && work.gateWork) releaseGateWork(world, actorId, work);
  const entry = occurrenceFor(world, actorId, actionId);
  if (!entry || entry.status !== 'running') return entry?.resultEvidence;
  if ('targetId' in entry.command && entry.command.targetId !== undefined)
    endOwnOffense(world, actorId, entry.command.targetId, actionId);
  applyActivityResult(world, entry, result);
  for (const output of entry.outputs) {
    const sources = (world.actionExperience.items[output.itemId] ??= []);
    if (sources.length < ACTIVITY_LIMITS.links)
      sources.push({
        actorId,
        occurrenceId: entry.id,
        port: output.port,
        quantity: output.quantity,
      });
  }
  delete world.actionExperience.active[actionId];
  if (world.actionExperience.current[actorId] === actionId)
    delete world.actionExperience.current[actorId];
  // Forgetting a running attempt revokes its personal evidence, not its already
  // admitted physical work. Completion must not recreate the forgotten episode.
  if (!entry.revoked && !world.experience?.forgotten[actorId]?.includes(entry.id)) {
    if (
      hasMemory(entityGet(world.entities, actorId)) &&
      selectedRoutineMovement(world, actorId, activityRecordingContext(entry), 'result')
    ) {
      const text = personalText(world, actorId, {
        parts: [
          person(actorId, 'possessive'),
          ` action ${entry.status} at simulation time ${world.simTime}: ${activityRecordText(entry.view)}`,
        ],
      });
      const receipt = appendTemporalReceipt(
        world,
        actorId,
        {
          subject: entry.id,
          change: 'occurrence',
          required: true,
          sourceIds: [entry.id],
          facets: [
            {
              role: 'direct',
              asOf: world.simTime,
              measuredFrom: world.simTime,
              measuredThrough: world.simTime,
              acquiredAt: world.simTime,
              value: {
                kind: 'action-result',
                id: entry.id,
                text,
                status: result.ok ? 'completed' : 'cancelled',
                outcome: { ok: result.ok, code: result.code },
                facts: cloneValue(entry.view.facts),
              },
            },
          ],
        },
        selectedTemporalPolicy(world).recent,
      );
      if (!receipt) throw new Error('Required personal result could not be received.');
      entry.resultEvidence = { kind: 'recent', subject: entry.id, receipt };
    } else
      entry.resultEvidence ??= accountResultEvidence(
        appendMemory(
          world,
          actorId,
          {
            kind: 'episode',
            source: 'internal',
            importance: world.cognitionPolicy.recording.actionResultImportance,
            activityId: entry.id,
            // Retain the completed speech in personal history without making a speaker
            // answer their own output after the original decision's saved watermark.
            ...selectedActivityResultMetadata(world, actorId, entry.command.type),
            summary: {
              parts: [
                person(actorId, 'possessive'),
                ` action ${entry.status} at simulation time ${world.simTime}: ${activityRecordText(entry.view)}`,
              ],
            },
            entityIds: [actorId],
          },
          activityRecordingContext(entry),
        ),
      );
  }
  entityGet(world.entities, actorId)!.actor!.agency.lastResultEvidence = entry.resultEvidence;
  const cursor = world.actionExperience.learning[actorId]!;
  if (!cursor.pending.includes(entry.id)) cursor.pending.push(entry.id);
  if (cursor.pending.length > ACTIVITY_LIMITS.page) cursor.pending.shift();
  return entry.resultEvidence;
}
function applyActivityResult(world: WorldState, entry: ActivityOccurrence, result: Outcome): void {
  entry.status = result.ok ? 'completed' : result.code === 'cancelled' ? 'cancelled' : 'blocked';
  entry.endedAt = world.simTime;
  entry.outcome = result;
  entry.outputs = result.outputs ?? entry.outputs;
  if (result.ok && entry.command.type === 'gather' && entry.outputs.length === 1) {
    const material = world.itemDefinitions[entry.outputs[0]!.definitionId];
    if (material) entry.gatheredDefinition = definitionPin(material);
  }
  entry.view.result = result.message;
  const last = entry.view.children?.at(-1);
  if (last && !last.result) last.result = result.message;
  const priorFactNames: Readonly<Record<string, string>> =
    selectedOrdinaryActionRules(world).beforeAttemptFacts;
  for (const fact of entry.view.facts)
    if (Object.hasOwn(priorFactNames, fact.name)) fact.name = priorFactNames[fact.name]!;
  entry.view.facts.push(...activityResultFacts(world, entry.outputs));
}
/** Refuse an unsaveable native capture before it replaces work or spends resources. */
function activityRecordProblem(entry: ActivityOccurrence): Outcome | null {
  if (new TextEncoder().encode(JSON.stringify(entry)).length > ACTIVITY_LIMITS.recordBytes)
    return {
      ok: false,
      code: 'experience-capacity',
      message: 'Required action history exceeds the stored-record allowance.',
    };
  try {
    renderActivity(entry.view);
  } catch {
    return {
      ok: false,
      code: 'experience-capacity',
      message: 'Required action facts exceed the display allowance.',
    };
  }
  return null;
}
/** Check the same completed facts and known material links without issuing items,
 * memories or evidence. Actual consumption remains their sole writable owner. */
export function activityCompletionProblem(
  world: WorldState,
  entry: ActivityOccurrence,
  result: Outcome,
  materials: readonly { itemId: string; quantity: number }[] = [],
): Outcome | null {
  const proposed = cloneValue(entry);
  for (const material of materials) {
    const sources = world.actionExperience.items[material.itemId];
    if (!sources?.length) continue;
    const ambiguous =
      sources.length > 1 ||
      sources.some((source) => source.ambiguous) ||
      sources.reduce((sum, source) => sum + source.quantity, 0) <
        (entityGet(world.entities, material.itemId)?.item?.quantity ?? 0);
    recordConsumedSources(proposed, sources, material.quantity, ambiguous);
  }
  applyActivityResult(world, proposed, result);
  proposed.resultEvidence ??= accountResultEvidence(`memory-${Number.MAX_SAFE_INTEGER}`);
  return activityRecordProblem(proposed);
}
/** Executable fields are closed even when a save or a model supplies extra JSON.
 * This describes existing native commands, never installs a new executor. */

export function validateActivityNode(root: ActivityNode): void {
  let count = 0,
    expanded = 0;
  const keys = new Set<string>();
  const ports = new Map<string, Set<string>>();
  const walk = (node: ActivityNode, depth: number, multiplier: number): void => {
    if (
      !node ||
      ++count > ACTIVITY_LIMITS.nodes ||
      depth > ACTIVITY_LIMITS.depth ||
      (expanded += multiplier) > ACTIVITY_LIMITS.expandedWork ||
      typeof node.name !== 'string' ||
      !node.name.trim() ||
      node.name.length > ACTIVITY_LIMITS.text
    )
      throw new Error('Invalid or oversized activity structure.');
    const predicate = (p: ActivityPredicate): void => {
      if (
        !p ||
        ![
          'alive',
          'available',
          'equipped',
          'lit',
          'output',
          'holding',
          'time',
          'registered',
        ].includes(p.test) ||
        (p.test === 'registered' &&
          (!p.definition ||
            !isSafeRecordId(p.definition.id) ||
            !Number.isSafeInteger(p.definition.version) ||
            p.definition.version < 1 ||
            typeof p.definition.digest !== 'string' ||
            !p.definition.digest ||
            Object.keys(p.definition).sort().join(',') !== 'digest,id,version')) ||
        (p.test === 'output'
          ? !keys.has(p.step) ||
            !ports.get(p.step)?.has(p.port) ||
            !isSafeRecordId(p.port) ||
            !Number.isSafeInteger(p.quantity) ||
            p.quantity <= 0
          : p.test === 'holding'
            ? !isSafeRecordId(p.definitionId) ||
              !Number.isSafeInteger(p.quantity) ||
              p.quantity <= 0
            : p.test === 'time'
              ? !Number.isFinite(p.at) || p.at < 0
              : !isSafeRecordId(p.role))
      )
        throw new Error('Invalid activity condition.');
      exactFields(
        p,
        p.test === 'registered'
          ? ['test', 'definition', 'role']
          : p.test === 'output'
            ? ['test', 'step', 'port', 'quantity']
            : p.test === 'holding'
              ? ['test', 'definitionId', 'quantity']
              : p.test === 'time'
                ? ['test', 'at']
                : ['test', 'role'],
      );
    };
    if (node.requirements !== undefined) {
      if (
        !Array.isArray(node.requirements) ||
        node.requirements.length > ACTIVITY_LIMITS.detailEntries
      )
        throw new Error('Invalid activity definition requirements.');
      for (const requirement of node.requirements) {
        if (
          !requirement ||
          !['recipe', 'work-policy', 'body-policy', 'item-definition', 'source', 'item'].includes(
            requirement.kind,
          ) ||
          !isDefinitionPin(requirement.definition) ||
          ((requirement.kind === 'source' || requirement.kind === 'item') &&
            !isSafeRecordId(requirement.role)) ||
          (requirement.kind === 'source' &&
            (!Number.isFinite(requirement.workSeconds) || requirement.workSeconds <= 0))
        )
          throw new Error('Invalid activity definition requirement.');
        exactFields(
          requirement,
          requirement.kind === 'source'
            ? ['kind', 'role', 'definition', 'workSeconds']
            : requirement.kind === 'item'
              ? ['kind', 'role', 'definition']
              : ['kind', 'definition'],
        );
      }
    }
    switch (node.kind) {
      case 'invoke': {
        exactFields(node, ['kind', 'key', 'name', 'command', 'args', 'outputs', 'requirements']);
        if (
          node.outputs &&
          (node.outputs.length > ACTIVITY_LIMITS.outputs ||
            node.outputs.some(
              (output) =>
                !isSafeRecordId(output.port) ||
                !isSafeRecordId(output.definitionId) ||
                !Number.isSafeInteger(output.quantity) ||
                output.quantity < 1,
            ))
        )
          throw new Error('Invalid activity output description.');
        for (const output of node.outputs ?? [])
          exactFields(output, ['port', 'definitionId', 'quantity']);
        const fields = activityInvocationFields(node.command, node.args);
        if (
          !fields ||
          !isSafeRecordId(node.key) ||
          keys.has(node.key) ||
          !node.args ||
          fields.required.some((field) => !(field in node.args))
        )
          throw new Error('Invalid activity invocation.');
        const inputFields =
          node.command === 'cook' ? Object.keys(node.args).filter(isNativeInputField) : [];
        if (node.command === 'cook' && !inputFields.length)
          throw new Error('Cooking needs exact input bindings.');
        const toolFields =
          node.command === 'craft' ? Object.keys(node.args).filter(isManufactureToolField) : [];
        exactFields(node.args, [
          ...fields.required,
          ...(fields.optional ?? []),
          ...inputFields,
          ...toolFields,
        ]);
        for (const [field, arg] of Object.entries(node.args)) {
          if (!arg || typeof arg !== 'object') throw new Error('Invalid activity argument.');
          if ('role' in arg) {
            exactFields(arg, ['role']);
            if (!isSafeRecordId(arg.role)) throw new Error('Invalid activity role.');
          } else if ('output' in arg) {
            exactFields(arg, ['output', 'port', 'quantity']);
            if (
              !nativeOutputBinding(field) ||
              !keys.has(arg.output) ||
              !ports.get(arg.output)?.has(arg.port) ||
              !isSafeRecordId(arg.port) ||
              !Number.isSafeInteger(arg.quantity) ||
              arg.quantity <= 0
            )
              throw new Error('Invalid activity output reference.');
          } else {
            if (nativeBindingKind(field) !== undefined)
              throw new Error('Personal activity values must use private bindings.');
            exactFields(arg, ['literal']);
            if (
              !('literal' in arg) ||
              !['string', 'number', 'boolean'].includes(typeof arg.literal) ||
              (typeof arg.literal === 'number' && !Number.isFinite(arg.literal)) ||
              (typeof arg.literal === 'string' && arg.literal.length > ACTIVITY_LIMITS.text)
            )
              throw new Error('Invalid activity literal.');
          }
        }
        keys.add(node.key);
        ports.set(node.key, new Set(node.outputs?.map((output) => output.port) ?? []));
        break;
      }
      case 'sequence':
        exactFields(node, ['kind', 'name', 'children', 'requirements']);
        if (!Array.isArray(node.children) || !node.children.length)
          throw new Error('Empty activity sequence.');
        for (const child of node.children) walk(child, depth + 1, multiplier);
        break;
      case 'branch':
        exactFields(node, ['kind', 'name', 'when', 'yes', 'no', 'requirements']);
        predicate(node.when);
        walk(node.yes, depth + 1, multiplier);
        if (node.no) walk(node.no, depth + 1, multiplier);
        break;
      case 'repeat':
        exactFields(node, [
          'kind',
          'name',
          'until',
          'maximum',
          'body',
          'finishAtMaximum',
          'requirements',
        ]);
        if (node.finishAtMaximum !== undefined && node.finishAtMaximum !== true)
          throw new Error('Invalid successful repetition limit.');
        if (
          !Number.isInteger(node.maximum) ||
          node.maximum < 1 ||
          node.maximum > ACTIVITY_LIMITS.iterations
        )
          throw new Error('Unbounded activity repetition.');
        walk(node.body, depth + 1, multiplier * node.maximum);
        predicate(node.until);
        break;
      case 'wait':
        exactFields(node, ['kind', 'name', 'until', 'seconds', 'requirements']);
        predicate(node.until);
        if (
          !Number.isFinite(node.seconds) ||
          node.seconds <= 0 ||
          node.seconds > ACTIVITY_LIMITS.waitSeconds
        )
          throw new Error('Unbounded activity wait.');
        break;
      default:
        throw new Error('Unsupported activity operator.');
    }
  };
  walk(root, 0, 1);
}

/** Current work needs exact installed support; finished work retains trusted
 * observation meaning and binding integrity without authorizing another attempt. */
export function validateInstalledActivityConditions(
  world: WorldState,
  root: ActivityNode,
  bindings?: Record<string, ActivityBinding>,
  requireInstalled = true,
): void {
  if (
    bindings &&
    root.requirements?.some(
      (requirement) => 'role' in requirement && !Object.hasOwn(bindings, requirement.role),
    )
  )
    throw new Error('Missing saved activity source binding.');
  if (root.kind === 'invoke') {
    if (
      bindings &&
      Object.values(root.args).some((arg) => 'role' in arg && !Object.hasOwn(bindings, arg.role))
    )
      throw new Error('Missing saved activity binding.');
    if (requireInstalled && !nativeCommandSupported(world, root.command))
      throw new Error('Missing installed native action support.');
    return;
  }
  if (root.kind === 'sequence') {
    root.children.forEach((child) =>
      validateInstalledActivityConditions(world, child, bindings, requireInstalled),
    );
    return;
  }
  const condition = root.kind === 'branch' ? root.when : root.until;
  if (
    condition.test === 'registered' &&
    (!isDefinitionPin(condition.definition) ||
      !(
        requireInstalled
          ? installedActivityHost(world, condition.definition)
          : trustedActivityHost(condition.definition)
      )?.evaluateCondition ||
      (bindings && typeof bindings[condition.role] !== 'string'))
  )
    throw new Error('Missing installed activity observation support or binding.');
  if (root.kind === 'branch') {
    validateInstalledActivityConditions(world, root.yes, bindings, requireInstalled);
    if (root.no) validateInstalledActivityConditions(world, root.no, bindings, requireInstalled);
  }
  if (root.kind === 'repeat')
    validateInstalledActivityConditions(world, root.body, bindings, requireInstalled);
}

function validateStockResolution(entry: ActivityOccurrence): void {
  const receipt = entry.stockResolution,
    command = entry.command;
  if (receipt === undefined) {
    if (command.type === 'transfer-stock' && entry.status === 'completed' && entry.outcome?.ok)
      throw new Error('Missing committed stock-transfer resolution.');
    return;
  }
  if (
    !hasRecordFields(receipt, [
      'sourceId',
      'destinationId',
      'destinationRevision',
      'definition',
      'quantity',
      'minimumHeld',
      'lots',
    ]) ||
    command.type !== 'transfer-stock' ||
    entry.status !== 'completed' ||
    !entry.outcome?.ok ||
    receipt.sourceId !== command.sourceId ||
    receipt.destinationId !== command.destinationId ||
    receipt.sourceId === receipt.destinationId ||
    !isSafeRecordId(receipt.sourceId) ||
    !isSafeRecordId(receipt.destinationId) ||
    !isDefinitionPin(receipt.definition) ||
    !sameDefinitionPin(receipt.definition, {
      id: command.definitionId,
      version: command.definitionVersion,
      digest: command.definitionDigest,
    }) ||
    !Number.isSafeInteger(receipt.destinationRevision) ||
    receipt.destinationRevision < 0 ||
    receipt.quantity !== command.quantity ||
    !Number.isSafeInteger(receipt.quantity) ||
    receipt.quantity < 1 ||
    receipt.minimumHeld !== command.minimumHeld ||
    !Number.isSafeInteger(receipt.minimumHeld) ||
    receipt.minimumHeld < 0 ||
    !Array.isArray(receipt.lots) ||
    !receipt.lots.length ||
    receipt.lots.length > STOCK_TRANSFER_LIMITS.movedLots
  )
    throw new Error('Invalid committed stock-transfer resolution.');
  let quantity = 0;
  const lotIds = new Set<string>();
  for (const lot of receipt.lots) {
    if (
      !hasRecordFields(lot, ['itemId', 'quantity', 'revision', 'placementRevision']) ||
      !isSafeRecordId(lot.itemId) ||
      lotIds.has(lot.itemId) ||
      !Number.isSafeInteger(lot.quantity) ||
      lot.quantity < 1 ||
      !Number.isSafeInteger(lot.revision) ||
      lot.revision < 0 ||
      !Number.isSafeInteger(lot.placementRevision) ||
      lot.placementRevision < 0 ||
      !Number.isSafeInteger((quantity += lot.quantity))
    )
      throw new Error('Invalid committed stock-transfer lot.');
    lotIds.add(lot.itemId);
  }
  if (
    quantity !== receipt.quantity ||
    entry.outputs.length !== receipt.lots.length ||
    new Set(entry.outputs.map((output) => output.itemId)).size !== entry.outputs.length ||
    entry.outputs.reduce((sum, output) => sum + output.quantity, 0) !== receipt.quantity ||
    entry.outputs.some(
      (output, index) =>
        output.definitionId !== receipt.definition.id ||
        output.port !== receipt.definition.id ||
        output.quantity !== receipt.lots[index]!.quantity,
    )
  )
    throw new Error('Stock-transfer resolution disagrees with its actual outputs.');
}

/** Learned methods contain only the realized, reusable native leaves. Requested
 * compositions retain their separate syntax (including speech and control). Every
 * saved method must satisfy the trusted grammar even after an installation change. */
export function validateLearnedActivityMethod(
  world: WorldState,
  method: ActivityMethod,
  requireInstalled: boolean,
  requireCurrentDefinitions = requireInstalled,
): void {
  exactFields(method, ['executable', 'id', 'signature', 'manifest', 'name', 'root', 'roles']);
  validateActivityNode(method.root);
  if (
    !isSafeRecordId(method.id) ||
    method.executable !== true ||
    method.root.kind !== 'sequence' ||
    method.root.children.length < 2 ||
    method.root.requirements !== undefined ||
    method.name !== method.root.name ||
    typeof method.manifest !== 'string' ||
    method.signature !==
      canonicalJson({
        root: method.root,
        roles: method.roles,
        manifest: method.manifest,
        executable: true,
      }) ||
    new TextEncoder().encode(JSON.stringify(method)).length > ACTIVITY_LIMITS.recordBytes
  )
    throw new Error('Invalid learned activity definition.');
  if (
    !method.roles ||
    typeof method.roles !== 'object' ||
    Array.isArray(method.roles) ||
    Object.keys(method.roles).length > ACTIVITY_LIMITS.nodes
  )
    throw new Error('Invalid activity roles.');
  for (const [role, rule] of Object.entries(method.roles)) {
    exactFields(rule, [
      'commandFields',
      'kind',
      'definitionId',
      'definitionVersion',
      'definitionDigest',
      'entityKind',
      'maximumHealth',
      'gatheredDefinition',
      'targetHost',
    ]);
    if (
      !isSafeRecordId(role) ||
      !['object', 'place', 'self'].includes(rule.kind) ||
      !Array.isArray(rule.commandFields) ||
      !rule.commandFields.length ||
      rule.commandFields.length > 8 ||
      new Set(rule.commandFields).size !== rule.commandFields.length ||
      rule.commandFields.some((field) => nativeBindingKind(field) === undefined) ||
      (rule.kind === 'place' &&
        rule.commandFields.some((field) => nativeBindingKind(field) !== 'place')) ||
      (rule.kind === 'self' && rule.commandFields.some((field) => !activitySelfBinding(field))) ||
      (rule.kind !== 'object' &&
        (rule.definitionId !== undefined ||
          rule.definitionVersion !== undefined ||
          rule.definitionDigest !== undefined ||
          rule.entityKind !== undefined ||
          rule.maximumHealth !== undefined ||
          rule.gatheredDefinition !== undefined ||
          rule.targetHost !== undefined)) ||
      (rule.kind === 'object' &&
        (rule.commandFields.some((field) => nativeBindingKind(field) !== 'object') ||
          (rule.definitionId === undefined
            ? !isSafeRecordId(rule.entityKind)
            : rule.entityKind !== undefined))) ||
      (rule.definitionId === undefined) !== (rule.definitionVersion === undefined) ||
      (rule.definitionId === undefined) !== (rule.definitionDigest === undefined) ||
      (rule.definitionId !== undefined &&
        (!isSafeRecordId(rule.definitionId) ||
          !Number.isSafeInteger(rule.definitionVersion) ||
          rule.definitionVersion! < 1 ||
          typeof rule.definitionDigest !== 'string')) ||
      (rule.maximumHealth !== undefined &&
        (!Number.isFinite(rule.maximumHealth) || rule.maximumHealth < 0)) ||
      [rule.gatheredDefinition, rule.targetHost].some(
        (pin) =>
          pin !== undefined &&
          (rule.kind !== 'object' ||
            Object.keys(pin).sort().join(',') !== 'digest,id,version' ||
            !isSafeRecordId(pin.id) ||
            !Number.isSafeInteger(pin.version) ||
            pin.version < 1 ||
            typeof pin.digest !== 'string' ||
            !pin.digest),
      )
    )
      throw new Error('Invalid activity role constraint.');
  }

  const fields = new Map<string, Set<string>>();
  const usedPlaces = new Set<string>();
  const outputs: Record<string, ActivityOutput[]> = {};
  const bindings: Record<string, ActivityBinding> = Object.fromEntries(
    Object.entries(method.roles).map(([key, role]) => [
      key,
      role.kind === 'place'
        ? { x: 0, y: 0, z: 0, surfaceId: 'surface' }
        : role.kind === 'self'
          ? 'actor'
          : key,
    ]),
  );
  const syntax = activityCommandSyntax(world);
  for (const node of method.root.children) {
    if (
      node.kind !== 'invoke' ||
      node.requirements !== undefined ||
      !trustedReusableActivityCommand(node.command) ||
      (requireInstalled && !reusableActivityCommand(world, node.command))
    )
      throw new Error('Unsupported learned activity leaf.');
    for (const [field, arg] of Object.entries(node.args)) {
      if ('role' in arg) {
        const rule = method.roles[arg.role];
        if (
          !rule ||
          !rule.commandFields.includes(field) ||
          (rule.kind === 'place' && usedPlaces.has(arg.role))
        )
          throw new Error('Unbound learned activity role.');
        if (rule.kind === 'place') usedPlaces.add(arg.role);
        const used = fields.get(arg.role) ?? new Set<string>();
        used.add(field);
        fields.set(arg.role, used);
      } else if ('literal' in arg) {
        if (!reusableActivityLiteral(node.command, field))
          throw new Error('Non-reusable learned activity argument.');
      } else {
        const matches = outputs[arg.output]?.filter((output) => output.port === arg.port) ?? [];
        if (matches.length !== 1 || matches[0]!.quantity < arg.quantity)
          throw new Error('Missing or ambiguous learned output.');
      }
    }
    const command = bindActivityCommand(node, { bindings, outputs }, 'actor', node.key, syntax);
    if (!command || (command.type === 'tend-fire' && command.onlyWhenLow === true))
      throw new Error('Invalid learned activity command.');
    for (const [field, arg] of Object.entries(node.args)) {
      if ('output' in arg && activityConsumesOutput(command, field)) {
        const receipt = outputs[arg.output]!.find((output) => output.port === arg.port)!;
        receipt.quantity -= arg.quantity;
        if (receipt.quantity < 0) throw new Error('Learned activity spends the same output twice.');
      }
    }
    if (command.type === 'cook') {
      const preparation = preparationDefinition(world, command);
      if (!preparation && requireCurrentDefinitions)
        throw new Error('Missing current learned food preparation.');
      if (
        preparation &&
        (Object.keys(command.inputs).length !== preparation.inputs.length ||
          preparation.inputs.some((input) => {
            const argument = node.args[`input:${input.role}`];
            if (!argument) return true;
            if ('output' in argument) {
              const prior = outputs[argument.output]?.find(
                (output) => output.port === argument.port,
              );
              return (
                prior?.definitionId !== input.definitionId || argument.quantity !== input.quantity
              );
            }
            return (
              !('role' in argument) ||
              method.roles[argument.role]?.definitionId !== input.definitionId
            );
          }) ||
          canonicalJson(node.outputs) !==
            canonicalJson(
              preparation.outputs.map((output) => ({
                ...output,
                port: output.definitionId,
              })),
            ))
      )
        throw new Error('Invalid learned food preparation bindings.');
    }
    if (command.type === 'gather') {
      const target = node.args.targetId;
      if (
        !target ||
        !('role' in target) ||
        !method.roles[target.role]?.gatheredDefinition ||
        node.outputs?.some(
          (output) => output.definitionId !== method.roles[target.role]!.gatheredDefinition!.id,
        ) ||
        !node.outputs?.length
      )
        throw new Error('Missing demonstrated gathering material.');
    }
    outputs[node.key] = (node.outputs ?? []).map((output, index) => ({
      ...output,
      itemId: `${node.key}:output:${index}`,
    }));
  }
  for (const [role, rule] of Object.entries(method.roles))
    if (fields.get(role)?.size !== rule.commandFields.length)
      throw new Error('Unused learned activity binding.');
}

export function validateActionExperience(world: WorldState): void {
  const state = world.actionExperience;
  if (
    !state ||
    state.version !== 1 ||
    !state.occurrences ||
    !state.methods ||
    !state.acquisitions ||
    !state.learning ||
    !state.active ||
    !state.current ||
    !state.items ||
    !state.changes ||
    !Number.isSafeInteger(state.admitted) ||
    state.admitted < 0 ||
    state.admitted > ACTIVITY_LIMITS.retainedRecords
  )
    throw new Error(
      'Incompatible development action-experience format. Create a separate current-format world.',
    );
  if (Object.keys(state.methods).length > ACTIVITY_LIMITS.definitions)
    throw new Error('Too many retained activity methods.');
  const manifest = activityManifest(world);
  const signatures = new Set<string>();
  for (const [id, method] of Object.entries(state.methods)) {
    validateLearnedActivityMethod(world, method, method.manifest === manifest, false);
    if (id !== method.id || signatures.has(method.signature))
      throw new Error('Invalid or duplicate activity definition.');
    signatures.add(method.signature);
  }
  let resident = 0;
  const all = new Map(
    Object.values(state.occurrences)
      .flat()
      .map((entry) => [entry.id, entry]),
  );
  const order = new Map(
    Object.values(state.occurrences).flatMap((entries) =>
      entries.map((entry, index) => [entry.id, index] as const),
    ),
  );
  if (
    all.size !== Object.values(state.occurrences).reduce((sum, entries) => sum + entries.length, 0)
  )
    throw new Error('Duplicate action occurrence identity.');
  for (const [actorId, entries] of Object.entries(state.occurrences)) {
    const ids = new Set<string>();
    for (const entry of entries) {
      resident++;
      if (
        !isSafeRecordId(entry.id) ||
        ids.has(entry.id) ||
        entry.actorId !== actorId ||
        !isSafeRecordId(entry.actionId) ||
        (entry.resultEvidence !== undefined &&
          (!validResultEvidence(entry.resultEvidence, actorId) ||
            (entry.resultEvidence.kind === 'recent' &&
              entry.resultEvidence.subject !== entry.id))) ||
        (entry.parentId !== undefined && !isSafeRecordId(entry.parentId)) ||
        (entry.parentName !== undefined &&
          (typeof entry.parentName !== 'string' ||
            !entry.parentName.trim() ||
            entry.parentName.length > ACTIVITY_LIMITS.text)) ||
        (entry.selectedSpan !== undefined &&
          (!entry.parentId ||
            entry.status !== 'completed' ||
            !entry.outcome?.ok ||
            !Array.isArray(entry.selectedSpan) ||
            entry.selectedSpan.length < 2 ||
            entry.selectedSpan.length >= ACTIVITY_LIMITS.nodes ||
            entry.selectedSpan.at(-1) !== entry.id ||
            new Set(entry.selectedSpan).size !== entry.selectedSpan.length ||
            entry.selectedSpan.some((id, index) => {
              const child = all.get(id);
              return (
                !isSafeRecordId(id) ||
                (child !== undefined &&
                  (child.parentId !== entry.parentId ||
                    child.actorId !== actorId ||
                    child.status !== 'completed' ||
                    !child.outcome?.ok ||
                    (index > 0 &&
                      order.has(entry.selectedSpan![index - 1]!) &&
                      order.get(id)! <= order.get(entry.selectedSpan![index - 1]!)!)))
              );
            }))) ||
        (entry.gatheredDefinition !== undefined &&
          (entry.command.type !== 'gather' ||
            entry.status !== 'completed' ||
            !isDefinitionPin(entry.gatheredDefinition) ||
            entry.outputs.length !== 1 ||
            entry.outputs[0]!.definitionId !== entry.gatheredDefinition.id)) ||
        (entry.command.type === 'gather' &&
          entry.status === 'completed' &&
          (!entry.outcome?.ok ||
            entry.outputs.length !== 1 ||
            entry.gatheredDefinition === undefined ||
            canonicalJson(entry.outcome.outputs) !== canonicalJson(entry.outputs))) ||
        (entry.methodId !== undefined && !state.methods[entry.methodId]) ||
        entry.command.id !== entry.id ||
        entry.command.actorId !== actorId ||
        !isRecordedActivityCommand(entry.command, activityCommandSyntax(world)) ||
        (entry.command.chosenPurpose !== undefined &&
          !validResponsePurpose(entry.command.chosenPurpose)) ||
        !Number.isFinite(entry.at) ||
        entry.at < 0 ||
        !['running', 'completed', 'blocked', 'cancelled'].includes(entry.status) ||
        !Array.isArray(entry.outputs) ||
        entry.outputs.length > ACTIVITY_LIMITS.outputs ||
        !Array.isArray(entry.connections) ||
        entry.connections.length > ACTIVITY_LIMITS.links ||
        !Array.isArray(entry.evidenceIds) ||
        entry.evidenceIds.length > ACTIVITY_LIMITS.links ||
        entry.evidenceIds.some((id) => !isSafeRecordId(id)) ||
        (entry.noLearningControl !== undefined && typeof entry.noLearningControl !== 'boolean') ||
        new TextEncoder().encode(JSON.stringify(entry)).length > ACTIVITY_LIMITS.recordBytes ||
        (entry.status !== 'running' &&
          (!Number.isFinite(entry.endedAt) ||
            entry.endedAt! < entry.at ||
            !entry.outcome ||
            typeof entry.outcome.ok !== 'boolean'))
      )
        throw new Error('Invalid action experience.');
      ids.add(entry.id);
      const release = entry.release;
      if (
        release &&
        (!['hunt', 'practice-shot', 'aim', 'shoot-once'].includes(entry.command.type) ||
          !isSafeRecordId(release.eventId) ||
          (release.aimTarget !== undefined && !validAimPointSubject(release.aimTarget)) ||
          !isDefinitionPin(release.tool) ||
          (release.family !== undefined && !isDefinitionPin(release.family)) ||
          (release.competence !== undefined &&
            release.competence !== 0 &&
            release.competence !== 1) ||
          !Number.isFinite(release.accuracy) ||
          release.accuracy < 0 ||
          release.accuracy > 1 ||
          !isSafeRecordId(release.ammunitionItemId) ||
          !isSafeRecordId(release.ammunitionDefinitionId) ||
          release.quantity !== 1 ||
          (release.hit !== undefined && typeof release.hit !== 'boolean') ||
          (release.damage !== undefined &&
            (!Number.isFinite(release.damage) || release.damage < 0)) ||
          (release.hit === false && release.damage !== undefined && release.damage !== 0) ||
          (entry.command.type === 'practice-shot' &&
            release.damage !== undefined &&
            release.damage !== 0))
      )
        throw new Error('Invalid committed shot evidence.');
      if (
        entry.attackExecution !== undefined &&
        (!['aim', 'strike'].includes(entry.command.type) ||
          !entry.noLearningControl ||
          !validAttackExecutionEvidence(entry.attackExecution) ||
          entry.attackExecution.committedAt < entry.at ||
          entry.attackExecution.committedAt > world.simTime ||
          (entry.endedAt !== undefined && entry.attackExecution.committedAt > entry.endedAt))
      )
        throw new Error('Invalid committed attack execution evidence.');
      validateStockResolution(entry);
      for (const link of entry.connections) {
        const source = all.get(link.from);
        if (
          !isSafeRecordId(link.from) ||
          link.from === entry.id ||
          !['material', 'support', 'state', 'purpose'].includes(link.relation) ||
          (source &&
            (source.actorId !== actorId ||
              source.at > entry.at ||
              order.get(source.id)! >= order.get(entry.id)!)) ||
          (link.quantity !== undefined && (!Number.isFinite(link.quantity) || link.quantity <= 0))
        )
          throw new Error('Invalid activity connection.');
      }
      for (const output of entry.outputs)
        if (
          !isSafeRecordId(output.port) ||
          !isSafeRecordId(output.itemId) ||
          !isSafeRecordId(output.definitionId) ||
          !Number.isSafeInteger(output.quantity) ||
          output.quantity < 1
        )
          throw new Error('Invalid action output.');
      if (
        entry.effects &&
        (entry.effects.length > ACTIVITY_LIMITS.outputs ||
          new Set(entry.effects.map((effect) => effect.id)).size !== entry.effects.length ||
          entry.effects.some(
            (effect) =>
              !isSafeRecordId(effect.id) ||
              !isSafeRecordId(effect.subjectId) ||
              [effect.label, effect.property].some(
                (value) =>
                  typeof value !== 'string' || !value.trim() || value.length > ACTIVITY_LIMITS.text,
              ) ||
              (effect.unit !== undefined &&
                (typeof effect.unit !== 'string' || effect.unit.length > ACTIVITY_LIMITS.text)) ||
              [effect.before, effect.after].some(
                (value) =>
                  !['string', 'number', 'boolean'].includes(typeof value) ||
                  (typeof value === 'number' && !Number.isFinite(value)) ||
                  (typeof value === 'string' && value.length > ACTIVITY_LIMITS.text),
              ),
          ))
      )
        throw new Error('Invalid observed action effect.');
      renderActivity(entry.view);
    }
  }
  if (resident > state.admitted) throw new Error('Activity storage accounting is incomplete.');
  for (const cursor of Object.values(state.learning)) {
    if (
      Object.keys(cursor).some(
        (key) => !['after', 'position', 'examined', 'pending', 'assessed'].includes(key),
      ) ||
      !Array.isArray(cursor.assessed) ||
      cursor.assessed.length > ACTIVITY_LIMITS.assessed ||
      cursor.assessed.some((value) => typeof value !== 'string') ||
      new TextEncoder().encode(JSON.stringify(cursor.assessed)).length >
        ACTIVITY_LIMITS.assessmentBytes ||
      !Array.isArray(cursor.pending) ||
      cursor.pending.length > ACTIVITY_LIMITS.page ||
      (cursor.examined?.length ?? 0) > ACTIVITY_LIMITS.visits ||
      [...cursor.pending, ...(cursor.examined ?? [])].some((id) => !isSafeRecordId(id)) ||
      (cursor.position !== undefined &&
        (!Number.isSafeInteger(cursor.position) || cursor.position < -1))
    )
      throw new Error('Invalid activity learning cursor.');
  }
  for (const [actionId, ref] of Object.entries(state.active)) {
    const entry = all.get(ref.occurrenceId);
    if (
      !entry ||
      entry.actorId !== ref.actorId ||
      entry.actionId !== actionId ||
      entry.status !== 'running'
    )
      throw new Error('Invalid active action occurrence.');
  }
  for (const [actorId, actionId] of Object.entries(state.current))
    if (state.active[actionId]?.actorId !== actorId)
      throw new Error('Invalid current action occurrence.');
  for (const [itemId, sources] of Object.entries(state.items)) {
    if (
      !isSafeRecordId(itemId) ||
      !Array.isArray(sources) ||
      sources.length > ACTIVITY_LIMITS.links ||
      sources.some(
        (source) =>
          !isSafeRecordId(source.actorId) ||
          !isSafeRecordId(source.occurrenceId) ||
          !isSafeRecordId(source.port) ||
          !Number.isSafeInteger(source.quantity) ||
          source.quantity < 0 ||
          (source.ambiguous !== undefined && typeof source.ambiguous !== 'boolean'),
      )
    )
      throw new Error('Invalid action item provenance.');
  }
  for (const [subjectId, sources] of Object.entries(state.changes))
    if (
      !isSafeRecordId(subjectId) ||
      !Array.isArray(sources) ||
      sources.length > ACTIVITY_LIMITS.iterations ||
      sources.some(
        (source) => !isSafeRecordId(source.actorId) || !isSafeRecordId(source.occurrenceId),
      )
    )
      throw new Error('Invalid action state provenance.');
  for (const [actorId, acquisitions] of Object.entries(state.acquisitions)) {
    if (Object.keys(acquisitions).length > ACTIVITY_LIMITS.acquisitions)
      throw new Error('Too many personal activity acquisitions.');
    for (const [id, acquisition] of Object.entries(acquisitions)) {
      exactFields(acquisition, [
        'id',
        'methodId',
        'actorId',
        'at',
        'supports',
        'status',
        'bindings',
      ]);
      if (
        new TextEncoder().encode(JSON.stringify(acquisition)).length >
          ACTIVITY_LIMITS.acquisitionBytes ||
        acquisition.actorId !== actorId ||
        id !== acquisition.id ||
        id !== acquisition.methodId ||
        !Number.isFinite(acquisition.at) ||
        acquisition.at < 0 ||
        acquisition.at > world.simTime ||
        !state.methods[acquisition.methodId] ||
        !Array.isArray(acquisition.supports) ||
        !acquisition.supports.length ||
        acquisition.status !== 'tentative' ||
        acquisition.supports.length > ACTIVITY_LIMITS.links ||
        acquisition.supports.some(
          (support) =>
            !hasRecordFields(support, ['occurrenceIds', 'evidenceIds', 'revoked']) ||
            !Array.isArray(support.occurrenceIds) ||
            !Array.isArray(support.evidenceIds) ||
            support.occurrenceIds.length < 2 ||
            support.occurrenceIds.length >= ACTIVITY_LIMITS.nodes ||
            new Set(support.occurrenceIds).size !== support.occurrenceIds.length ||
            support.occurrenceIds.some((id) => {
              const source = all.get(id);
              return (
                source !== undefined &&
                (source.actorId !== actorId || (!support.revoked && source.revoked))
              );
            }) ||
            support.evidenceIds.length > ACTIVITY_LIMITS.nodes * ACTIVITY_LIMITS.links ||
            [...support.occurrenceIds, ...support.evidenceIds].some((id) => !isSafeRecordId(id)) ||
            typeof support.revoked !== 'boolean',
        )
      )
        throw new Error('Invalid personal activity acquisition.');
      validateActivityBindings(state.methods[acquisition.methodId]!, acquisition.bindings, actorId);
    }
  }
  for (const execution of entityValues(world.entities).flatMap((entity) =>
    [entity.actor?.agency.plan?.activity, entity.actor?.agency.suspended?.activity].flatMap(
      (activity) => (activity ? [{ entity, activity }] : []),
    ),
  )) {
    const { entity, activity } = execution;
    const plan =
      entity.actor!.agency.plan?.activity === activity
        ? entity.actor!.agency.plan!
        : entity.actor!.agency.suspended!;
    validateExecution(world, entity.id, activity, plan, manifest);
  }
}

/** A requested activity carries its own validated root; a learned one names its method. */
function validateExecution(
  world: WorldState,
  actorId: string,
  execution: import('./activity-execution.js').ActivityExecution,
  plan: import('./agency.js').ActorPlan,
  manifest: string,
): void {
  const state = world.actionExperience,
    simTime = world.simTime;
  exactFields(execution, [
    'humanInitiated',
    'methodId',
    'request',
    'bindings',
    'targetEpisodes',
    'pending',
    'outputs',
    'serial',
    'processed',
    'archivedSteps',
    'completedUnits',
    'activeKey',
    'cancelledKeys',
    'reason',
    'control',
    'attempts',
    'lastAttemptId',
    'spent',
    'interrupted',
    'terminal',
  ]);
  if (
    (execution.humanInitiated !== undefined && execution.humanInitiated !== true) ||
    !validActionTargets(execution.targetEpisodes) ||
    !execution.bindings ||
    typeof execution.bindings !== 'object' ||
    Array.isArray(execution.bindings) ||
    !Array.isArray(execution.pending) ||
    !execution.outputs ||
    typeof execution.outputs !== 'object' ||
    Array.isArray(execution.outputs)
  )
    throw new Error('Invalid saved activity execution shape.');
  {
    const method = execution.request
      ? undefined
      : execution.methodId
        ? state.methods[execution.methodId]
        : undefined;
    const root = execution.request?.root ?? method?.root;
    if (!execution.request && execution.completedUnits !== undefined)
      throw new Error('Unrequested quantity progress.');
    if (execution.request !== undefined) {
      if (!hasRecordFields(execution.request, ['name', 'root'], ['chosenPurpose', 'quantity']))
        throw new Error('Invalid saved requested activity shape.');
      if (
        execution.methodId !== undefined ||
        (execution.request.chosenPurpose !== undefined &&
          !validResponsePurpose(execution.request.chosenPurpose)) ||
        typeof execution.request.name !== 'string' ||
        !execution.request.name.trim() ||
        execution.request.name.length > ACTIVITY_LIMITS.text
      )
        throw new Error('Invalid saved requested activity.');
      validateActivityNode(execution.request.root);
      if (execution.request.quantity !== undefined)
        validateActivityQuantity(execution.request.root, execution.request.quantity);
      if (
        execution.request.quantity
          ? !Number.isSafeInteger(execution.completedUnits) ||
            execution.completedUnits! < 0 ||
            execution.completedUnits! > execution.request.quantity.requested ||
            execution.completedUnits! > execution.serial
          : execution.completedUnits !== undefined
      )
        throw new Error('Invalid actual completed quantity.');
      const roles = activityRoleKinds(execution.request.root);
      if (
        Object.keys(execution.bindings).length !== roles.size ||
        [...roles].some(
          ([role, kind]) =>
            !isSafeRecordId(role) || !validActivityBinding(kind, execution.bindings[role]),
        )
      )
        throw new Error('Invalid saved requested activity bindings.');
    }
    if (
      !root ||
      (!execution.request && (!method || !state.acquisitions[actorId]?.[method.id])) ||
      !Number.isSafeInteger(execution.serial) ||
      execution.serial < 0 ||
      execution.serial > ACTIVITY_LIMITS.expandedWork ||
      !Number.isSafeInteger(execution.processed) ||
      execution.processed < 0 ||
      execution.processed > ACTIVITY_LIMITS.expandedWork ||
      (execution.archivedSteps !== undefined &&
        (!Number.isSafeInteger(execution.archivedSteps) ||
          execution.archivedSteps < 0 ||
          execution.archivedSteps > execution.serial)) ||
      execution.pending.length > ACTIVITY_LIMITS.nodes
    )
      throw new Error('Invalid saved activity execution.');
    if (method) validateActivityBindings(method, execution.bindings, actorId);
    // Finished work records what happened; resumable work still needs every current
    // installation. Exact trusted observation and receipt meaning remains validated.
    const requireInstalled =
      plan.status !== 'completed' && plan.status !== 'cancelled' && execution.terminal !== true;
    if (method && requireInstalled && method.manifest !== manifest)
      throw new Error('Saved resumable activity requires its current exact world definitions.');
    if (method && requireInstalled) validateLearnedActivityMethod(world, method, true);
    validateInstalledActivityConditions(world, root, execution.bindings, requireInstalled);
    const control = execution.control;
    if (control !== undefined) {
      if (!execution.request || execution.methodId !== undefined)
        throw new Error('A chosen watch cannot be a learned activity control.');
      validateChosenActivityControl(
        world,
        root,
        execution.bindings,
        control,
        false,
        requireInstalled,
      );
      if (control.kind === 'counted') {
        const attemptPrefix = `${plan.id}:step:`,
          attemptParts =
            typeof execution.lastAttemptId === 'string'
              ? execution.lastAttemptId.slice(attemptPrefix.length).split(':r')
              : [];
        const validAttemptId =
          isSafeRecordId(execution.lastAttemptId) &&
          execution.lastAttemptId.startsWith(attemptPrefix) &&
          attemptParts.every(
            (part, index) =>
              /^[1-9]\d*$/u.test(part) &&
              Number.isSafeInteger(Number(part)) &&
              Number(part) <= (index === 0 ? execution.serial : plan.revision),
          );
        let retainedAttempts = 0,
          retainedSpent = 0;
        const retainedIds = new Set<string>();
        for (const step of [
          ...plan.steps,
          ...entityGet(world.entities, actorId)!.actor!.agency.history,
        ]) {
          if (
            !step.id.startsWith(attemptPrefix) ||
            !step.activityKey ||
            step.command.type !== control.budget.command ||
            retainedIds.has(step.id)
          )
            continue;
          retainedIds.add(step.id);
          if (step.actionId !== undefined) retainedAttempts++;
          const spent = step.outcome?.spent;
          const ceiling =
            'itemFromStep' in step.command
              ? undefined
              : activitySpendCeiling(world, step.command, requireInstalled);
          if (spent === undefined) {
            if (step.status === 'completed' && step.outcome?.ok)
              throw new Error('A completed counted action needs its spending receipt.');
            continue;
          }
          if (
            !Number.isSafeInteger(spent) ||
            spent < 0 ||
            ceiling === undefined ||
            spent > ceiling ||
            (spent > 0 && (!step.outcome?.ok || step.actionId === undefined))
          )
            throw new Error('Invalid saved chosen activity spending receipt.');
          retainedSpent += spent;
        }
        // Older steps can leave the frontier and bounded history; available evidence
        // still prevents resetting counters below native attempts and committed costs.
        if (
          !Number.isSafeInteger(execution.attempts) ||
          execution.attempts! < retainedAttempts ||
          execution.attempts! > control.budget.maximumAttempts ||
          (execution.attempts === 0 ? execution.lastAttemptId !== undefined : !validAttemptId) ||
          !Number.isSafeInteger(execution.spent) ||
          execution.spent! < retainedSpent ||
          execution.spent! > control.budget.maximumSpent ||
          typeof execution.interrupted !== 'boolean' ||
          typeof execution.terminal !== 'boolean' ||
          (entityGet(world.entities, actorId)?.actor?.agency.suspended?.activity === execution &&
            !execution.interrupted) ||
          (execution.terminal &&
            (plan.status === 'active' ||
              execution.pending.length > 0 ||
              plan.steps.some((step) => step.status === 'queued' || step.status === 'running')))
        )
          throw new Error('Invalid saved chosen activity counters or terminal work.');
      } else if (
        execution.attempts !== undefined ||
        execution.spent !== undefined ||
        execution.lastAttemptId !== undefined ||
        typeof execution.interrupted !== 'boolean' ||
        typeof execution.terminal !== 'boolean' ||
        (entityGet(world.entities, actorId)?.actor?.agency.suspended?.activity === execution &&
          !execution.interrupted) ||
        (execution.terminal &&
          (plan.status === 'active' ||
            execution.pending.length > 0 ||
            plan.steps.some((step) => step.status === 'queued' || step.status === 'running')))
      ) {
        throw new Error('Invalid saved finite activity continuation.');
      }
    } else if (
      [
        execution.attempts,
        execution.lastAttemptId,
        execution.spent,
        execution.interrupted,
        execution.terminal,
      ].some((value) => value !== undefined)
    )
      throw new Error('Saved chosen activity counters need their admitted control.');
    const subtrees = new Set<string>(),
      keys = new Set<string>();
    const visit = (node: ActivityNode): void => {
      subtrees.add(canonicalJson(node));
      if (node.kind === 'invoke') keys.add(node.key);
      if (node.kind === 'sequence') node.children.forEach(visit);
      if (node.kind === 'branch') {
        visit(node.yes);
        if (node.no) visit(node.no);
      }
      if (node.kind === 'repeat') visit(node.body);
    };
    visit(root);
    if (control?.kind === 'counted' && execution.lastAttemptId !== undefined) {
      const lastAttempt = [
        ...plan.steps,
        ...entityGet(world.entities, actorId)!.actor!.agency.history,
      ].find((step) => step.id === execution.lastAttemptId);
      const runningAttempt = plan.steps.find(
        (step) =>
          step.status === 'running' &&
          step.activityKey !== undefined &&
          step.command.type === control!.budget.command,
      );
      // Paused watches can outlive bounded history. Check retained evidence without
      // making that history's residency a new promise about suspended work.
      if (
        (runningAttempt && runningAttempt.id !== execution.lastAttemptId) ||
        (lastAttempt &&
          (lastAttempt.command.type !== control.budget.command ||
            !lastAttempt.activityKey ||
            !keys.has(lastAttempt.activityKey)))
      )
        throw new Error('Invalid saved chosen activity attempt identity.');
    }
    for (const frame of execution.pending) {
      if (!hasRecordFields(frame, ['node', 'iteration'], ['startedAt']))
        throw new Error('Invalid saved activity frontier shape.');
      if (
        !subtrees.has(canonicalJson(frame.node)) ||
        !Number.isSafeInteger(frame.iteration) ||
        frame.iteration < 0 ||
        frame.iteration > ACTIVITY_LIMITS.iterations ||
        (frame.startedAt !== undefined &&
          (!Number.isFinite(frame.startedAt) || frame.startedAt < 0 || frame.startedAt > simTime))
      )
        throw new Error('Invalid saved activity frontier.');
    }
    if (
      (execution.activeKey && !keys.has(execution.activeKey)) ||
      (execution.cancelledKeys !== undefined &&
        (!Array.isArray(execution.cancelledKeys) ||
          new Set(execution.cancelledKeys).size !== execution.cancelledKeys.length ||
          (execution.activeKey !== undefined &&
            execution.cancelledKeys.includes(execution.activeKey)) ||
          execution.cancelledKeys.some((key) => !keys.has(key)))) ||
      Object.keys(execution.outputs).some((key) => !keys.has(key))
    )
      throw new Error('Invalid saved activity output key.');
    for (const outputs of Object.values(execution.outputs))
      if (
        !Array.isArray(outputs) ||
        outputs.length > ACTIVITY_LIMITS.outputs ||
        outputs.some(
          (output) =>
            !hasRecordFields(output, ['itemId', 'port', 'definitionId', 'quantity']) ||
            !isSafeRecordId(output.itemId) ||
            !isSafeRecordId(output.port) ||
            !isSafeRecordId(output.definitionId) ||
            !Number.isSafeInteger(output.quantity) ||
            output.quantity < 1,
        )
      )
        throw new Error('Invalid saved activity output.');
  }
}

export function validateActivityBindings(
  method: ActivityMethod,
  bindings: Record<string, ActivityBinding>,
  actorId?: string,
): void {
  if (!bindings || Object.keys(bindings).length !== Object.keys(method.roles).length)
    throw new Error('Invalid activity bindings.');
  for (const [role, rule] of Object.entries(method.roles)) {
    const value = bindings[role];
    if (
      !validActivityBinding(rule.kind, value) ||
      (rule.kind === 'self' && actorId !== undefined && value !== actorId)
    )
      throw new Error('Invalid activity binding.');
    if (rule.kind === 'place' && typeof value === 'object')
      exactFields(value, ['x', 'y', 'z', 'surfaceId']);
  }
}
