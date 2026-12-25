import { entityValues } from './entity-collection.js';
import { validNarrationTemplate } from '@open-legend/language';
import { validateStatusInstallation } from './native-work.js';
import { isSafeRecordId } from './records.js';
import { canonicalJson, contentLabel } from './events.js';
import {
  validContributionLifetime,
  capabilityContributionDefinition,
} from './state-contributions.js';
import { attributeDefinition, validateAttributeValue } from './world-modules.js';
import { visitStatusCondition } from './status-condition-references.js';
import { TIME_EPSILON } from './simulation-time.js';
import { periodicChangeCount } from './status-effects.js';
import type {
  StatusEffectPolicy,
  StatusEffectDefinition,
  StatusCondition,
  EntityReference,
} from './status-effects.js';
import type { WorldState } from './types.js';
const refs: EntityReference[] = ['$subject', '$source', '$actionTarget'];
function fail(message: string): never {
  throw new Error(`Invalid status effect: ${message}`);
}
function object(
  value: unknown,
  required: string[],
  optional: string[] = [],
): asserts value is Record<string, any> {
  if (
    !value ||
    typeof value !== 'object' ||
    Array.isArray(value) ||
    required.some((k) => !Object.hasOwn(value, k)) ||
    Object.keys(value).some((k) => !required.includes(k) && !optional.includes(k))
  )
    fail('unknown or missing fields.');
}
function number(value: unknown, min = -Infinity, max = Infinity): void {
  if (typeof value !== 'number' || !Number.isFinite(value) || value < min || value > max)
    fail('numeric value out of range.');
}
function text(value: unknown, max = 256): void {
  if (typeof value !== 'string' || !value.trim() || value.length > max) fail('invalid text.');
}
function reference(value: unknown): void {
  if (!refs.includes(value as EntityReference)) fail('unbound target reference.');
}
function attribute(
  world: { moduleManifest: Pick<WorldState['moduleManifest'], 'definitions'> },
  id: unknown,
  writable: boolean,
): void {
  const d = typeof id === 'string' ? attributeDefinition(world, id) : undefined;
  if (
    !d ||
    d.schema.kind !== 'number' ||
    (writable && !['native-health-v1', 'number-v1', 'reservoir-v1'].includes(d.implementation))
  )
    fail('attribute missing, nonnumeric or not writable by this operation.');
}
export function validateStatusCondition(
  world: { moduleManifest: Pick<WorldState['moduleManifest'], 'definitions'> },
  value: unknown,
  ids: Set<string> | undefined,
  depth = 0,
  budget = { remaining: 128 },
): asserts value is StatusCondition {
  if (depth > 12 || --budget.remaining < 0) fail('condition exceeds evaluation complexity limit.');
  object(
    value,
    [],
    ['all', 'any', 'compare', 'hasAttribute', 'field', 'dailyWindow', 'statusActive'],
  );
  if (Object.keys(value).length !== 1) fail('condition must contain one operator.');
  if ('all' in value || 'any' in value) {
    const children = value.all ?? value.any;
    if (!Array.isArray(children) || !children.length) fail('empty condition group.');
    for (const child of children)
      validateStatusCondition(world, child, undefined, depth + 1, budget);
  } else if ('compare' in value) {
    const c = value.compare;
    object(c, ['target', 'attribute', 'operator', 'value'], ['unit']);
    reference(c.target);
    attribute(world, c.attribute, false);
    number(c.value);
    if (c.unit !== undefined && c.unit !== 'fractionOfRange') fail('comparison unit.');
    if (
      !['equal', 'notEqual', 'lessThan', 'lessThanOrEqual', 'greaterThanOrEqual'].includes(
        c.operator,
      )
    )
      fail('unsupported comparison.');
  } else if ('hasAttribute' in value) {
    const c = value.hasAttribute;
    object(c, ['target', 'attribute']);
    reference(c.target);
    if (typeof c.attribute !== 'string' || !attributeDefinition(world, c.attribute))
      fail('unknown attribute reference.');
  } else if ('field' in value) {
    const c = value.field;
    object(c, ['target', 'name', 'operator', 'value']);
    reference(c.target);
    if (
      ![
        'controller',
        'alive',
        'incapacitated',
        'grounded',
        'activeWork',
        'nativeResponseActive',
        'nativeForagingActive',
        'controllerProfileId',
        'nourishmentProfileId',
        'nourishmentPhase',
        'kind',
      ].includes(c.name) ||
      !['equal', 'notEqual'].includes(c.operator)
    )
      fail('unsupported field.');
    if (
      [
        'controller',
        'kind',
        'controllerProfileId',
        'nourishmentProfileId',
        'nourishmentPhase',
      ].includes(c.name)
        ? typeof c.value !== 'string'
        : typeof c.value !== 'boolean'
    )
      fail('field value type.');
    if (
      c.name === 'nourishmentPhase' &&
      !['', 'fed', 'recovering', 'unfed'].includes(c.value as string)
    )
      fail('unsupported nourishment phase.');
  } else if ('dailyWindow' in value) {
    const c = value.dailyWindow;
    object(c, ['target', 'clock', 'start', 'end']);
    number(c.start, 0, 23.999999);
    number(c.end, 0, 23.999999);
    if (c.target !== '$world' || c.clock !== 'localTime' || c.start === c.end)
      fail('invalid clock/window.');
  } else {
    const c = value.statusActive;
    object(c, ['target', 'definitionId', 'value']);
    reference(c.target);
    if (!isSafeRecordId(c.definitionId) || typeof c.value !== 'boolean')
      fail('unknown status reference.');
  }
  if (depth === 0 && ids)
    visitStatusCondition(value as StatusCondition, '', (condition) => {
      if ('statusActive' in condition && !ids.has(condition.statusActive.definitionId))
        fail('unknown status reference.');
    });
}
export function validateStatusEffectPolicy(
  world: WorldState,
  value: unknown,
): asserts value is StatusEffectPolicy {
  validateStatusEffectDefinitions(world, value);
  validateStatusInstallation(world, value);
}

/** Definition admission is independent of a live population. The mutable
 * runtime still admits the actual installed/per-actor work through its owner.
 */
export function validateStatusEffectDefinitions(
  world: { moduleManifest: Pick<WorldState['moduleManifest'], 'definitions'> },
  value: unknown,
): asserts value is StatusEffectPolicy {
  object(value, ['revision', 'clockOffsetHours', 'namedTimes', 'definitions']);
  if (!Number.isSafeInteger(value.revision) || value.revision < 1) fail('revision.');
  number(value.clockOffsetHours, 0, 23.999999);
  // A world may name no times; each name is a short lowercase word usable in a sentence.
  if (
    !value.namedTimes ||
    typeof value.namedTimes !== 'object' ||
    Array.isArray(value.namedTimes) ||
    Object.keys(value.namedTimes).length > 8
  )
    fail('named times.');
  for (const [name, hour] of Object.entries(value.namedTimes)) {
    if (!/^[a-z]+(?: [a-z]+)?$/u.test(name) || name.length > 24) fail('named time name.');
    number(hour, 0, 23.999999);
  }
  if (!Array.isArray(value.definitions)) fail('definition budget exceeded.');
  const ids = new Set<string>();
  for (const d of value.definitions) {
    if (!d || !isSafeRecordId(d.id) || ids.has(d.id)) fail('invalid or duplicate ID.');
    ids.add(d.id);
  }
  for (const d of value.definitions) {
    object(
      d,
      [
        'id',
        'type',
        'target',
        'label',
        'enabled',
        'requires',
        'reactivationDelaySeconds',
        'occupiesAction',
        'interruptOn',
        'whileActive',
      ],
      [
        'activationCondition',
        'automaticActivation',
        'automaticDeactivation',
        'presentation',
        'onActivate',
        'onDeactivate',
        'actions',
        'contribution',
        'lifecycleCause',
        'meaning',
      ],
    );
    if (
      d.type !== 'statusEffect' ||
      d.target !== '$subject' ||
      typeof d.enabled !== 'boolean' ||
      typeof d.occupiesAction !== 'boolean'
    )
      fail('definition type or target.');
    if (d.contribution) {
      object(d.contribution, ['disclosure', 'lifetime'], ['seconds']);
      if (
        !capabilityContributionDefinition(d as unknown as StatusEffectDefinition) ||
        !['public', 'owner'].includes(d.contribution.disclosure) ||
        !['explicit-removal', 'source-sustained', 'fixed'].includes(d.contribution.lifetime) ||
        (d.contribution.lifetime === 'fixed'
          ? !Number.isFinite(d.contribution.seconds) || d.contribution.seconds <= 0
          : d.contribution.seconds !== undefined)
      )
        fail('unsupported contribution family or lifetime.');
    }
    text(d.label);
    if (d.meaning !== undefined) text(d.meaning);
    if (d.lifecycleCause !== undefined) text(d.lifecycleCause, 64);
    number(d.reactivationDelaySeconds, 0, 86400);
    if (!Array.isArray(d.interruptOn) || d.interruptOn.length > 32) fail('interrupt reasons.');
    d.interruptOn.forEach((s: unknown) => text(s, 64));
    validateStatusCondition(world, d.requires, ids);
    for (const key of ['activationCondition', 'automaticActivation', 'automaticDeactivation'])
      if (d[key] !== undefined) validateStatusCondition(world, d[key], ids);
    if (!Array.isArray(d.whileActive) || !d.whileActive.length || d.whileActive.length > 32)
      fail('operation budget.');
    for (const op of d.whileActive) {
      object(op, [], ['changeRate', 'changeEvery', 'when', 'restrictCapabilities']);
      if (!('restrictCapabilities' in op) && 'changeRate' in op !== 'changeEvery' in op) {
        const periodic = 'changeEvery' in op;
        const c = periodic ? op.changeEvery : op.changeRate;
        object(
          c,
          periodic
            ? ['target', 'attribute', 'amount', 'everyGameSeconds', 'unit']
            : ['target', 'attribute', 'amount', 'per'],
        );
        reference(c.target);
        attribute(world, c.attribute, true);
        number(c.amount, -1000000, 1000000);
        if (periodic) {
          number(c.everyGameSeconds, TIME_EPSILON * 2);
          if (!['attribute', 'fractionOfRange'].includes(c.unit)) fail('periodic unit.');
        } else {
          if (c.per !== 'gameSecond') fail('rate unit.');
          const definition = attributeDefinition(world, c.attribute);
          if (
            definition?.implementation === 'native-health-v1' &&
            definition.nativeHealth?.precision === 'whole-points'
          )
            fail('whole-point health requires periodic changes, not a continuous rate.');
        }
        if (op.when !== undefined) validateStatusCondition(world, op.when, ids);
      } else if (
        'restrictCapabilities' in op &&
        !('changeRate' in op) &&
        !('changeEvery' in op) &&
        !('when' in op)
      ) {
        const c = op.restrictCapabilities;
        object(c, ['target', 'capabilities']);
        if (
          c.target !== '$subject' ||
          !Array.isArray(c.capabilities) ||
          !c.capabilities.length ||
          c.capabilities.some(
            (s: unknown) =>
              !['actions', 'locomotion', 'speech', 'perception'].includes(s as string),
          )
        )
          fail('capability restriction.');
      } else fail('unsupported operation.');
    }
    if (d.presentation !== undefined) {
      object(d.presentation, [], ['pose', 'particle', 'icon']);
      if (d.presentation.icon !== undefined) text(d.presentation.icon, 128);
      if (d.presentation.pose !== undefined && d.presentation.pose !== 'horizontal') fail('pose.');
      if (d.presentation.particle !== undefined) {
        const c = d.presentation.particle;
        object(c, ['text', 'anchor', 'motion']);
        text(c.text, 32);
        if (c.anchor !== 'head' || c.motion !== 'floatAway') fail('particle.');
      }
    }
    if (d.actions !== undefined) {
      object(
        d.actions,
        ['activate', 'deactivate', 'allowOther', 'activateOther'],
        ['activateIcon', 'deactivateIcon'],
      );
      text(d.actions.activate);
      text(d.actions.deactivate);
      for (const key of ['activateIcon', 'deactivateIcon'])
        if (d.actions[key] !== undefined) text(d.actions[key], 128);
      if (typeof d.actions.allowOther !== 'boolean' || typeof d.actions.activateOther !== 'boolean')
        fail('action scope.');
    }
    for (const key of ['onActivate', 'onDeactivate'])
      if (d[key] !== undefined) {
        object(d[key], ['emit']);
        const c = d[key].emit;
        object(c, ['target', 'type', 'narration']);
        reference(c.target);
        text(c.narration, 512);
        if (
          c.type !== 'stateChanged' ||
          !validNarrationTemplate(c.narration, ['subject', 'source', 'actionTarget'])
        )
          fail('event template.');
      }
  }
}
export function validateStatusEffects(world: WorldState): void {
  validateStatusEffectPolicy(world, world.statusEffectPolicy);
  for (const entity of entityValues(world.entities)) {
    if (entity.actor && entity.attributes) fail('duplicate attribute owner.');
    for (const [id, state] of Object.entries(entity.attributes ?? {})) {
      const d = attributeDefinition(world, id);
      if (!d || !['number-v1', 'reservoir-v1', 'category-v1'].includes(d.implementation))
        fail('object attribute binding.');
      validateAttributeValue(d, state.value);
      if (!Number.isSafeInteger(state.revision) || state.revision < 0) fail('attribute revision.');
    }
    for (const [id, state] of Object.entries(entity.statusEffects ?? {})) {
      const d = world.statusEffectPolicy.definitions.find(
        (d) => d.id === (state.contribution?.definitionId ?? id),
      );
      if (!d) fail('unknown saved definition.');
      if (state.active && !entity.actor && entity.placement?.mode !== 'world')
        fail('contained processing requires an admitted continuation.');
      object(
        state,
        ['active', 'episode', 'elapsedSeconds', 'automaticAfter', 'sourceId', 'actionTargetId'],
        ['contribution'],
      );
      if (state.contribution) {
        const contribution = state.contribution;
        object(contribution, [
          'definitionId',
          'definitionDigest',
          'revision',
          'lifetimeStartedAt',
          'lifetime',
        ]);
        if (
          !entity.actor ||
          !capabilityContributionDefinition(d) ||
          !d.contribution ||
          contribution.lifetime.kind !== d.contribution.lifetime ||
          id !== state.episode ||
          !Number.isSafeInteger(contribution.revision) ||
          contribution.revision < 1 ||
          !Number.isFinite(contribution.lifetimeStartedAt) ||
          contribution.lifetimeStartedAt < 0 ||
          contribution.lifetimeStartedAt > world.simTime ||
          (contribution.lifetime.kind === 'fixed' &&
            contribution.lifetime.expiresAt < contribution.lifetimeStartedAt) ||
          contribution.definitionDigest !== contentLabel(canonicalJson(d)) ||
          !validContributionLifetime(contribution.lifetime, 0)
        )
          fail('invalid contribution.');
      }
      if (
        typeof state.active !== 'boolean' ||
        !isSafeRecordId(state.episode) ||
        !isSafeRecordId(state.sourceId) ||
        !isSafeRecordId(state.actionTargetId)
      )
        fail('invalid saved instance.');
      number(state.elapsedSeconds, 0);
      number(state.automaticAfter, 0);
      if (state.active)
        for (const operation of d.whileActive) {
          if (!('changeEvery' in operation)) continue;
          const every = operation.changeEvery.everyGameSeconds;
          const completed = periodicChangeCount(state.elapsedSeconds, every);
          const next = (completed + 1) * every;
          if (
            !Number.isSafeInteger(completed) ||
            !Number.isFinite(next) ||
            !(next > state.elapsedSeconds)
          )
            fail('periodic progress cannot represent its next deadline.');
        }
      if (
        state.active &&
        d.occupiesAction &&
        (!entity.actor?.alive ||
          entity.actor.incapacitated ||
          entity.actor.action?.id !== state.episode ||
          entity.actor.action.definitionId !== id)
      )
        fail('instance/action mismatch.');
    }
    const action = entity.actor?.action;
    if (
      action?.type === 'status-effect' &&
      (!entity.statusEffects?.[action.definitionId!]?.active ||
        entity.statusEffects[action.definitionId!]!.episode !== action.id)
    )
      fail('action/instance mismatch.');
  }
}
