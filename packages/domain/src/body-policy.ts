import { currentAttributeState } from './native-values.js';
import { narrationTemplate, type Narration } from './narration.js';
import { validNarrationTemplate, type Named } from '@open-legend/language';
import { canonicalJson } from './events.js';
import type { Entity, WorldState, MaterialProperty, ItemDefinition } from './types.js';
import type { AttributeDefinition } from './world-modules.js';
import { attributeDefinition, readAttribute } from './world-modules.js';
import { matchesStatusCondition, type StatusCondition } from './status-effects.js';
import { validateStatusCondition } from './status-effect-validation.js';
import { isWalkable } from './spatial.js';
import { bodyProfile } from './spatial-state.js';
import { validateReincarnationPolicy } from './reincarnation.js';
import { ACTIVITY_LIMITS } from './action-experience.js';
import { hasRecordFields, isSafeRecordId } from './records.js';
import { validateNourishmentProfiles, type NourishmentProfile } from './nourishment.js';

export interface MealPolicy {
  conditionId: string;
  maximumUnits: number;
  oneLabel: string;
  mealLabel: string;
  countLabel: string;
  startLabel: string;
  help: string;
}
export function validateMealPolicy(value: unknown): asserts value is MealPolicy {
  if (
    !hasRecordFields(value, [
      'conditionId',
      'maximumUnits',
      'oneLabel',
      'mealLabel',
      'countLabel',
      'startLabel',
      'help',
    ]) ||
    !isSafeRecordId(value.conditionId) ||
    !Number.isSafeInteger(value.maximumUnits) ||
    Number(value.maximumUnits) < 1 ||
    Number(value.maximumUnits) > ACTIVITY_LIMITS.iterations ||
    ['oneLabel', 'mealLabel', 'countLabel', 'startLabel', 'help'].some(
      (key) =>
        typeof value[key] !== 'string' ||
        !String(value[key]).trim() ||
        String(value[key]).length > ACTIVITY_LIMITS.text,
    )
  )
    throw new Error('Invalid installed meal selection policy.');
}

/** Finite installed body services. Policy chooses existing outcomes, never authority.
 * docs/projects/parallel-batch-01-playable-week/survival.md#installed-body-policy */
export interface BodyPolicy {
  id: string;
  version: number;
  nourishmentProfiles?: NourishmentProfile[];
  reincarnation: import('./reincarnation.js').ReincarnationPolicy | null;
  lethalAttackReview: import('./combat-consent.js').LethalReviewPolicy | null;
  evasion: null | {
    bodyPlans: Array<import('./living.js').LivingBody['plan']>;
    maximumDistance: number;
    seconds: number;
    repeatSeconds: number;
    label: string;
    description: string;
  };
  combat: null | {
    targets: Record<'player' | 'npc' | 'native', Array<'player' | 'npc' | 'native'>>;
    humanIssuedTargets: Array<'player' | 'npc' | 'native'>;
    projectileContact: 'injure-vulnerable-body' | 'stop-only';
    encounters: null | {
      recentSeconds: number;
      visiblePreparation: boolean;
      witnessWarning: boolean;
      preparingStrike: string;
      aiming: string;
      ended: string;
      closing: string;
      withdrawing: string;
      controls: Record<'speak' | 'stop', { label: string; description: string; success: string }>;
    };
    impactAttention: { importance: number; urgency: number };
    unavailableText: string;
    /** `leastThrough` is the part of any blow that armor always lets through, and `bluntStopped`
     * the part of its usual protection that armor keeps against a blunt blow. */
    armor?: { leastThrough: number; bluntStopped: number };
    regionalInjuries?: Record<
      string,
      {
        name: string;
        description: string;
        minimumHarm: number;
        recoverySeconds: number;
        movementFactor: number;
        exertionFactor: number;
        /** Apply the strength effect only to uses of this authored equipment port. */
        exertionPort?: string;
        depthResistance: number;
        surfaceHarmFactor: number;
      }
    >;
    regionalCare?: {
      bodyProfiles: string[];
      material: string;
      missingMaterial: string;
      unavailable: string;
      interrupted: string;
      bleedingLabel: string;
      pulseSeconds: number;
      maximumPulse: number;
      maximumMovementPenalty: number;
      maximumExertionPenalty: number;
      dressedPenaltyFraction: number;
      clotSeconds: [number, number, number];
      stableSeconds: [number, number, number];
      dressedSeconds: [number, number, number];
      pulse: [number, number, number];
      severityThresholds: [number, number, number];
      woundChances: [number, number, number];
      pressure: { id: string; label: string; complete: string; seconds: number };
      dressing: { id: string; label: string; complete: string; seconds: number };
    };
  };
  zeroHealth: {
    player: 'incapacitate' | 'die';
    npc: 'incapacitate' | 'die';
    native: 'incapacitate' | 'die';
    incapacitateNarration: string;
    deathNarration: string;
  };
  recovery: null | {
    controllers: Array<'player' | 'npc' | 'native'>;
    when: StatusCondition;
    anchor: 'safeReturnAnchor';
    floors: Array<{ attributeId: string; value: number }>;
    label: string;
    narration: string;
    successText: string;
    refusalText: string;
  };
  revival: { fillToMaximum: string[] };
  remains: null | {
    rotAfterSeconds: number;
    removeAfterSeconds: number;
    freshLabel: string;
    rottingLabel: string;
    rotNarration: string;
    removalNarration: string;
  };
  consumption: null | {
    meal?: MealPolicy;
    attributeId: string;
    quantityProperty: 'nutrition';
    refusals: Array<{ itemType: string; reason: string }>;
    label: string;
    narration: string;
    successText: string;
    unavailableText: string;
    suggestWhen: StatusCondition;
  };
  carryingConcern: null | { attributeId: string; itemProperty: MaterialProperty; text: string };
  backgroundThinking: {
    maintenanceBlockedWhen: StatusCondition | null;
    commitBlockedWhen: StatusCondition | null;
    reflectionBlockedWhen: StatusCondition | null;
    /** The director historically reconsidered at one boundary; intake also watches another. */
    reconsiderationInputs: Array<{ key: string; when: StatusCondition; director: boolean }>;
  };
}
function fields(
  value: unknown,
  required: string[],
  optional: string[] = [],
): asserts value is Record<string, unknown> {
  if (
    !value ||
    typeof value !== 'object' ||
    Array.isArray(value) ||
    required.some((key) => !Object.hasOwn(value, key)) ||
    Object.keys(value).some((key) => !required.includes(key) && !optional.includes(key))
  )
    throw new Error('Invalid body policy fields.');
}
function text(value: unknown, template = false): asserts value is string {
  if (
    typeof value !== 'string' ||
    !value.trim() ||
    value.length > 512 ||
    (template && !validNarrationTemplate(value, ['subject', 'item']))
  )
    throw new Error('Invalid body policy text.');
}
export function validateBodyPolicy(
  policy: BodyPolicy | null,
  definitions: AttributeDefinition[],
  statusIds?: Set<string>,
  itemDefinitions?: Record<string, ItemDefinition>,
  statusDefinitions?: WorldState['statusEffectPolicy']['definitions'],
): void {
  if (policy === null) return;
  fields(policy, [
    'id',
    'version',
    'reincarnation',
    'lethalAttackReview',
    'combat',
    'evasion',
    'zeroHealth',
    'recovery',
    'revival',
    'remains',
    'consumption',
    'carryingConcern',
    'backgroundThinking',
    ...(policy.nourishmentProfiles !== undefined ? ['nourishmentProfiles'] : []),
  ]);
  if (policy.nourishmentProfiles !== undefined)
    validateNourishmentProfiles(policy.nourishmentProfiles, definitions, statusDefinitions);
  validateReincarnationPolicy(policy.reincarnation);
  if (policy.evasion !== null) {
    fields(policy.evasion, [
      'bodyPlans',
      'maximumDistance',
      'seconds',
      'repeatSeconds',
      'label',
      'description',
    ]);
    const p = policy.evasion;
    if (
      !Array.isArray(p.bodyPlans) ||
      !p.bodyPlans.length ||
      new Set(p.bodyPlans).size !== p.bodyPlans.length ||
      p.bodyPlans.some((plan) => !['biped', 'quadruped', 'avian'].includes(plan)) ||
      ![p.maximumDistance, p.seconds, p.repeatSeconds].every((n) => Number.isFinite(n) && n > 0)
    )
      throw new Error('Invalid installed evasion profile.');
    text(p.label);
    text(p.description);
  }
  if (policy.combat !== null) {
    fields(
      policy.combat,
      [
        'targets',
        'humanIssuedTargets',
        'projectileContact',
        'encounters',
        'impactAttention',
        'unavailableText',
      ],
      ['regionalInjuries', 'regionalCare', 'armor'],
    );
    const { armor } = policy.combat;
    if (armor !== undefined) {
      fields(armor, ['leastThrough', 'bluntStopped']);
      for (const part of [armor.leastThrough, armor.bluntStopped])
        if (!(part >= 0 && part <= 1)) throw new Error('Invalid installed armor policy.');
    }
    const injuries = policy.combat.regionalInjuries;
    if (injuries !== undefined) {
      if (
        !injuries ||
        typeof injuries !== 'object' ||
        Array.isArray(injuries) ||
        !Object.keys(injuries).length
      )
        throw new Error('Invalid installed regional injury policy.');
      for (const [region, rule] of Object.entries(injuries)) {
        fields(
          rule,
          [
            'name',
            'description',
            'minimumHarm',
            'recoverySeconds',
            'movementFactor',
            'exertionFactor',
            'depthResistance',
            'surfaceHarmFactor',
          ],
          ['exertionPort'],
        );
        if (
          !/^[a-z0-9:-]+$/u.test(region) ||
          ![rule.minimumHarm, rule.recoverySeconds, rule.depthResistance].every(
            (n) => Number.isFinite(n) && n > 0,
          ) ||
          ![rule.movementFactor, rule.exertionFactor].every(
            (n) => Number.isFinite(n) && n > 0 && n <= 1,
          ) ||
          (rule.exertionPort !== undefined &&
            (!isSafeRecordId(rule.exertionPort) || rule.exertionPort === 'assembly')) ||
          !(rule.surfaceHarmFactor >= 0 && rule.surfaceHarmFactor <= 1)
        )
          throw new Error('Invalid regional injury rule.');
        text(rule.name);
        text(rule.description);
      }
    }
    const care = policy.combat.regionalCare;
    if (care !== undefined) {
      fields(care, [
        'bodyProfiles',
        'material',
        'missingMaterial',
        'unavailable',
        'interrupted',
        'bleedingLabel',
        'pulseSeconds',
        'maximumPulse',
        'maximumMovementPenalty',
        'maximumExertionPenalty',
        'dressedPenaltyFraction',
        'clotSeconds',
        'stableSeconds',
        'dressedSeconds',
        'pulse',
        'severityThresholds',
        'woundChances',
        'pressure',
        'dressing',
      ]);
      const key = (value: string): boolean =>
        typeof value === 'string' && /^[a-z0-9:_-]+$/u.test(value);
      const tuple = (value: number[], min: number, max: number): boolean =>
        Array.isArray(value) &&
        value.length === 3 &&
        value.every((n) => Number.isFinite(n) && n >= min && n <= max);
      if (
        !injuries ||
        !Array.isArray(care.bodyProfiles) ||
        !care.bodyProfiles.length ||
        !care.bodyProfiles.every(key) ||
        !key(care.material) ||
        care.pressure.id === care.dressing.id ||
        ![care.pulseSeconds, care.maximumPulse].every((n) => Number.isFinite(n) && n > 0) ||
        ![care.maximumMovementPenalty, care.maximumExertionPenalty].every((n) => n >= 0 && n < 1) ||
        !Number.isFinite(care.dressedPenaltyFraction) ||
        care.dressedPenaltyFraction < 0 ||
        care.dressedPenaltyFraction > 1 ||
        !tuple(care.clotSeconds, 0, Infinity) ||
        !tuple(care.stableSeconds, Number.MIN_VALUE, Infinity) ||
        !tuple(care.dressedSeconds, Number.MIN_VALUE, Infinity) ||
        !tuple(care.pulse, Number.MIN_VALUE, Infinity) ||
        !tuple(care.severityThresholds, 0, 1) ||
        !tuple(care.woundChances, 0, 1) ||
        !(
          care.severityThresholds[0] < care.severityThresholds[1] &&
          care.severityThresholds[1] < care.severityThresholds[2]
        )
      )
        throw new Error('Invalid installed regional care policy.');
      for (const method of [care.pressure, care.dressing]) {
        fields(method, ['id', 'label', 'complete', 'seconds']);
        if (!key(method.id) || !Number.isFinite(method.seconds) || !(method.seconds > 0))
          throw new Error('Invalid installed regional care method.');
        text(method.label);
        text(method.complete);
      }
      text(care.missingMaterial);
      text(care.unavailable);
      text(care.interrupted);
      text(care.bleedingLabel);
    }
    if (!['injure-vulnerable-body', 'stop-only'].includes(policy.combat.projectileContact))
      throw new Error('Invalid installed projectile contact response.');
    const encounter = policy.combat.encounters;
    if (encounter !== null) {
      fields(encounter, [
        'recentSeconds',
        'visiblePreparation',
        'witnessWarning',
        'preparingStrike',
        'aiming',
        'ended',
        'closing',
        'withdrawing',
        'controls',
      ]);
      if (
        ![encounter.recentSeconds].every((n) => Number.isFinite(n) && n > 0) ||
        typeof encounter.visiblePreparation !== 'boolean' ||
        typeof encounter.witnessWarning !== 'boolean'
      )
        throw new Error('Invalid installed encounter policy.');
      for (const value of [
        encounter.preparingStrike,
        encounter.aiming,
        encounter.ended,
        encounter.closing,
        encounter.withdrawing,
      ])
        text(value);
      fields(encounter.controls, ['speak', 'stop']);
      for (const control of Object.values(encounter.controls)) {
        fields(control, ['label', 'description', 'success']);
        text(control.label);
        text(control.description);
        text(control.success);
      }
    }
    fields(policy.combat.impactAttention, ['importance', 'urgency']);
    if (
      !Object.values(policy.combat.impactAttention).every(
        (value) => typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 10,
      )
    )
      throw new Error('Invalid combat impact attention.');
    fields(policy.combat.targets, ['player', 'npc', 'native']);
    for (const targets of [
      ...Object.values(policy.combat.targets),
      policy.combat.humanIssuedTargets,
    ])
      if (
        !Array.isArray(targets) ||
        new Set(targets).size !== targets.length ||
        targets.some((target) => !['player', 'npc', 'native'].includes(target))
      )
        throw new Error('Invalid combat participation targets.');
    text(policy.combat.unavailableText);
  }
  if (policy.lethalAttackReview !== null) {
    const review = policy.lethalAttackReview;
    const labels = [
      'title',
      'description',
      'rangedDescription',
      'confirmLabel',
      'confirmedText',
      'cancelLabel',
    ] as const;
    fields(review, [...labels, 'targetControllers', 'targetIds', 'includeCognitiveTargets']);
    for (const label of labels) text(review[label]);
    if (
      !Array.isArray(review.targetControllers) ||
      review.targetControllers.some((target) => !['player', 'npc', 'native'].includes(target)) ||
      !Array.isArray(review.targetIds) ||
      !review.targetIds.every(isSafeRecordId) ||
      typeof review.includeCognitiveTargets !== 'boolean'
    )
      throw new Error('Invalid final-blow review targets.');
  }
  if (
    typeof policy.id !== 'string' ||
    !/^[a-z][a-z0-9-]{0,39}:[a-z][a-z0-9-]{0,59}$/.test(policy.id) ||
    !Number.isSafeInteger(policy.version) ||
    policy.version < 1
  )
    throw new Error('Invalid body policy identity.');
  const world = { moduleManifest: { definitions } };
  const numeric = (
    id: unknown,
  ): AttributeDefinition & {
    schema: Extract<AttributeDefinition['schema'], { kind: 'number' }>;
  } => {
    const definition = definitions.find((d) => d.id === id);
    if (!definition || definition.schema.kind !== 'number')
      throw new Error('Body policy requires an installed numeric attribute.');
    return definition as AttributeDefinition & {
      schema: Extract<AttributeDefinition['schema'], { kind: 'number' }>;
    };
  };
  if (policy.reincarnation) {
    if (
      policy.zeroHealth.player !== 'die' ||
      !policy.remains ||
      !Array.isArray(policy.reincarnation.fillAttributes) ||
      new Set(policy.reincarnation.fillAttributes).size !==
        policy.reincarnation.fillAttributes.length ||
      (itemDefinitions &&
        policy.reincarnation.treatment &&
        !itemDefinitions[policy.reincarnation.treatment.materialId])
    )
      throw new Error('Incompatible reincarnation services.');
    policy.reincarnation.fillAttributes.forEach(numeric);
  }
  const condition = (value: unknown) => validateStatusCondition(world, value, statusIds);
  fields(policy.zeroHealth, ['player', 'npc', 'native', 'incapacitateNarration', 'deathNarration']);
  for (const controller of ['player', 'npc', 'native'] as const)
    if (!['incapacitate', 'die'].includes(policy.zeroHealth[controller]))
      throw new Error('Unsupported zero-health outcome.');
  text(policy.zeroHealth.incapacitateNarration, true);
  text(policy.zeroHealth.deathNarration, true);
  if (policy.recovery !== null) {
    const recovery = policy.recovery;
    fields(recovery, [
      'controllers',
      'when',
      'anchor',
      'floors',
      'label',
      'narration',
      'successText',
      'refusalText',
    ]);
    if (
      !Array.isArray(recovery.controllers) ||
      !recovery.controllers.length ||
      new Set(recovery.controllers).size !== recovery.controllers.length ||
      recovery.controllers.some((c) => !['player', 'npc', 'native'].includes(c)) ||
      recovery.anchor !== 'safeReturnAnchor' ||
      !Array.isArray(recovery.floors)
    )
      throw new Error('Invalid recovery service.');
    condition(recovery.when);
    if (new Set(recovery.floors.map((f) => f.attributeId)).size !== recovery.floors.length)
      throw new Error('Duplicate recovery floor.');
    for (const floor of recovery.floors) {
      fields(floor, ['attributeId', 'value']);
      const definition = numeric(floor.attributeId);
      if (
        !Number.isFinite(floor.value) ||
        floor.value < definition.schema.min ||
        floor.value > definition.schema.max
      )
        throw new Error('Invalid recovery floor.');
    }
    text(recovery.label);
    text(recovery.narration, true);
    text(recovery.successText);
    text(recovery.refusalText);
  }
  fields(policy.revival, ['fillToMaximum']);
  if (
    !Array.isArray(policy.revival.fillToMaximum) ||
    new Set(policy.revival.fillToMaximum).size !== policy.revival.fillToMaximum.length
  )
    throw new Error('Invalid revival meters.');
  policy.revival.fillToMaximum.forEach(numeric);
  if (policy.remains !== null) {
    const remains = policy.remains;
    fields(remains, [
      'rotAfterSeconds',
      'removeAfterSeconds',
      'freshLabel',
      'rottingLabel',
      'rotNarration',
      'removalNarration',
    ]);
    if (
      !Number.isFinite(remains.rotAfterSeconds) ||
      remains.rotAfterSeconds <= 0 ||
      !Number.isFinite(remains.removeAfterSeconds) ||
      remains.removeAfterSeconds <= remains.rotAfterSeconds
    )
      throw new Error('Invalid remains lifecycle deadlines.');
    text(remains.freshLabel);
    text(remains.rottingLabel);
    text(remains.rotNarration, true);
    text(remains.removalNarration, true);
  }
  if (policy.consumption !== null) {
    const consumption = policy.consumption;
    fields(consumption, [
      'attributeId',
      'quantityProperty',
      'refusals',
      'label',
      'narration',
      'successText',
      'unavailableText',
      'suggestWhen',
      ...(consumption.meal !== undefined ? ['meal'] : []),
    ]);
    if (consumption.meal !== undefined) validateMealPolicy(consumption.meal);
    numeric(consumption.attributeId);
    if (consumption.quantityProperty !== 'nutrition' || !Array.isArray(consumption.refusals))
      throw new Error('Unsupported consumption service.');
    if (new Set(consumption.refusals.map((r) => r.itemType)).size !== consumption.refusals.length)
      throw new Error('Duplicate consumption refusal.');
    for (const refusal of consumption.refusals) {
      fields(refusal, ['itemType', 'reason']);
      text(refusal.itemType);
      text(refusal.reason);
      if (itemDefinitions && !Object.hasOwn(itemDefinitions, refusal.itemType))
        throw new Error('Missing consumption refusal item definition.');
    }
    text(consumption.label);
    text(consumption.narration, true);
    text(consumption.successText);
    text(consumption.unavailableText);
    condition(consumption.suggestWhen);
  }
  if (policy.carryingConcern !== null) {
    fields(policy.carryingConcern, ['attributeId', 'itemProperty', 'text']);
    numeric(policy.carryingConcern.attributeId);
    text(policy.carryingConcern.itemProperty);
    text(policy.carryingConcern.text, true);
    if (
      itemDefinitions &&
      !Object.values(itemDefinitions).some((definition) =>
        definition.properties.includes(policy.carryingConcern!.itemProperty),
      )
    )
      throw new Error('Unknown carrying concern item property.');
  }
  const thinking = policy.backgroundThinking;
  fields(thinking, [
    'maintenanceBlockedWhen',
    'commitBlockedWhen',
    'reflectionBlockedWhen',
    'reconsiderationInputs',
  ]);
  for (const predicate of [
    thinking.maintenanceBlockedWhen,
    thinking.commitBlockedWhen,
    thinking.reflectionBlockedWhen,
  ])
    if (predicate !== null) condition(predicate);
  if (
    !Array.isArray(thinking.reconsiderationInputs) ||
    new Set(thinking.reconsiderationInputs.map((v) => v.key)).size !==
      thinking.reconsiderationInputs.length
  )
    throw new Error('Invalid body reconsideration inputs.');
  for (const input of thinking.reconsiderationInputs) {
    fields(input, ['key', 'when', 'director']);
    text(input.key);
    if (typeof input.director !== 'boolean') throw new Error('Invalid reconsideration consumer.');
    condition(input.when);
  }
}
export function bodyPolicy(world: WorldState): BodyPolicy | null {
  return world.moduleManifest.bodyPolicy;
}
export function bodyThinkingBlocked(
  world: WorldState,
  entity: Entity,
  purpose: 'maintenance' | 'commit' | 'reflection',
): boolean {
  const condition = bodyPolicy(world)?.backgroundThinking[`${purpose}BlockedWhen`];
  return (
    !!condition &&
    matchesStatusCondition(
      world,
      { subject: entity, source: entity, actionTarget: entity },
      condition,
    )
  );
}
export function bodyReconsiderationInputs(
  world: WorldState,
  entity: Entity,
  consumer: 'intake' | 'director' = 'intake',
): Array<{ key: string; value: boolean }> {
  return (bodyPolicy(world)?.backgroundThinking.reconsiderationInputs ?? [])
    .filter((input) => consumer === 'intake' || input.director)
    .map((input) => ({
      key: input.key,
      value: matchesStatusCondition(
        world,
        { subject: entity, source: entity, actionTarget: entity },
        input.when,
      ),
    }));
}
export function canRecoverAtCamp(world: WorldState, entity: Entity): boolean {
  const recovery = bodyPolicy(world)?.recovery,
    actor = entity.actor;
  const anchor = world.participationPolicy?.safeReturnAnchor;
  return (
    !!recovery &&
    !!actor?.alive &&
    !!anchor &&
    isWalkable(world, anchor, anchor.surfaceId, bodyProfile(entity)) &&
    recovery.controllers.includes(actor.controller) &&
    !!actor.body &&
    Number.isSafeInteger(actor.body.revision + 1) &&
    recovery.floors.every((floor) => {
      const definition = attributeDefinition(world, floor.attributeId);
      if (!definition || definition.schema.kind !== 'number') return false;
      const value = readAttribute(world, entity, definition);
      return (
        typeof value === 'number' &&
        (value >= floor.value ||
          definition.implementation === 'native-health-v1' ||
          Number.isSafeInteger(
            (currentAttributeState(world, entity, definition.id)?.revision ?? NaN) + 1,
          ))
      );
    }) &&
    matchesStatusCondition(
      world,
      { subject: entity, source: entity, actionTarget: entity },
      recovery.when,
    )
  );
}
export function applicableConsumption(
  world: WorldState,
  entity: Entity,
): BodyPolicy['consumption'] {
  const consumption = bodyPolicy(world)?.consumption,
    definition = consumption && attributeDefinition(world, consumption.attributeId);
  return consumption &&
    definition &&
    entity.actor &&
    typeof readAttribute(world, entity, definition) === 'number'
    ? consumption
    : null;
}
export function bodyNarration(template: string, subject: Entity, item?: Named): Narration {
  return narrationTemplate(template, { subject, item });
}

/** Exact eligibility inputs captured before background work; numeric meter drift is rechecked separately. */
export function bodyEligibilityRevision(world: WorldState, entity: Entity): string {
  return bodyEligibilityRevisionFor({
    manifest: world.moduleManifest.revision,
    bodyPolicy: world.moduleManifest.bodyPolicyPin,
    attributes: world.moduleManifest.pins,
    status: world.statusEffectPolicy.revision,
    cognition: world.cognitionPolicy,
    body: entity.actor?.body,
  });
}

/** A revision describes the already selected body's actual dependencies. Native
 * captures supply the same finite facts without recreating a world or Entity. */
export interface BodyEligibilityWitness {
  readonly manifest: WorldState['moduleManifest']['revision'];
  readonly bodyPolicy: WorldState['moduleManifest']['bodyPolicyPin'];
  readonly attributes: WorldState['moduleManifest']['pins'];
  readonly status: WorldState['statusEffectPolicy']['revision'];
  readonly cognition: WorldState['cognitionPolicy'];
  readonly body: NonNullable<Entity['actor']>['body'];
}
export function bodyEligibilityRevisionFor(witness: BodyEligibilityWitness): string {
  return canonicalJson(witness);
}
