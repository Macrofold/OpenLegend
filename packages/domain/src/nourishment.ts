import { validNarrationTemplate } from '@open-legend/language';
import { getOwn, hasRecordFields, isSafeRecordId } from './records.js';
import type { StatusCondition, StatusEffectDefinition } from './status-effects.js';
import type { ActorComponent } from './types.js';
import type { AttributeDefinition } from './world-modules.js';

/** Authored body profile. The reserve is the bound attribute, while these balances
 * record time spent underfed and progress toward the next injury. */
export interface NourishmentProfile {
  id: string;
  foodAttributeId: string;
  energyAttributeId: string;
  metabolicStatusId: string;
  deficitConditionLabel: string;
  ordinaryFoodPerSecond: number;
  recoveryFoodPerSecond: number;
  deficitTiers: Array<{
    id: string;
    minimumDeficitSeconds: number;
    description: string;
    energyFactor: number;
    workFactor: number;
  }>;
  workPhases: Array<'gather' | 'harvest' | 'work-scenery'>;
  acuteCondition: {
    bands: Array<{ below: number; text: string }>;
    clearText: string;
    recoveryMargin: number;
  };
  foodMeaning: string;
  injury: {
    firstTier: string;
    intervalSeconds: number;
    maximumHealthFraction: number;
    cause: string;
    label: string;
    text: string;
  };
}

export interface NourishmentState {
  profileId: string;
  deficitSeconds: number;
  injuryProgressSeconds: number;
}

export function resolveNourishment(
  profiles: readonly NourishmentProfile[] | undefined,
  actor: ActorComponent | undefined,
) {
  const id = actor?.nourishment?.profileId;
  return id === undefined ? undefined : profiles?.find((profile) => profile.id === id);
}

/** Use the same authored wording in the owner's meter and its change events. */
export function attributeMeaning(
  attribute: AttributeDefinition,
  profile: NourishmentProfile | undefined,
): string | undefined {
  return profile?.foodAttributeId === attribute.id ? profile.foodMeaning : attribute.meaning;
}

export function nourishmentTier(profile: NourishmentProfile, deficitSeconds: number) {
  let current: NourishmentProfile['deficitTiers'][number] | undefined;
  for (const tier of profile.deficitTiers) {
    if (tier.minimumDeficitSeconds > deficitSeconds) break;
    current = tier;
  }
  return current;
}

/** A new body's hunger and weakness start fresh. The old life's felt events
 * remain in personal memory. Meals and edits during one life never call this. */
export function resetNourishmentForLife(
  actor: ActorComponent,
  profiles: readonly NourishmentProfile[] | undefined,
): void {
  if (!actor.nourishment) return;
  const profile = resolveNourishment(profiles, actor);
  actor.nourishment.deficitSeconds = 0;
  actor.nourishment.injuryProgressSeconds = 0;
  if (actor.conditions && profile) {
    delete actor.conditions[profile.foodAttributeId];
    delete actor.conditions[profile.metabolicStatusId];
  }
}

const positive = (value: number) => Number.isFinite(value) && value > 0;
const factor = (value: number) => positive(value) && value <= 1;
const boundedText = (value: string) =>
  typeof value === 'string' && value.length <= 512 && value.trim().length > 0;
const feedback = (value: string) =>
  boundedText(value) && validNarrationTemplate(value, ['subject']);
// Authoring can arrive as JSON despite the public interface. Keep the known
// member types when checking that the runtime value actually has array shape.
const array = (value: unknown): boolean => Array.isArray(value);

/** Definition and reference admission only. Checks supported targets, bounds
 * and a single or explicitly disjoint reserve writer without scanning bodies. */
export function validateNourishmentProfiles(
  profiles: readonly NourishmentProfile[],
  attributes: readonly AttributeDefinition[],
  statuses?: readonly StatusEffectDefinition[],
): void {
  if (
    !array(profiles) ||
    new Set(profiles.map(({ id }) => id)).size !== profiles.length ||
    new Set(profiles.map(({ metabolicStatusId }) => metabolicStatusId)).size !== profiles.length
  )
    throw new Error('Invalid nourishment profile identities.');

  for (const p of profiles) {
    const food = attributes.find(({ id }) => id === p.foodAttributeId),
      energy = attributes.find(({ id }) => id === p.energyAttributeId);
    if (
      !isSafeRecordId(p.id) ||
      !isSafeRecordId(p.metabolicStatusId) ||
      attributes.some(({ id }) => id === p.metabolicStatusId) ||
      !food ||
      food.implementation !== 'number-v1' ||
      food.schema.kind !== 'number' ||
      food.schema.min !== 0 ||
      !positive(food.schema.max) ||
      !energy ||
      food === energy ||
      energy.implementation !== 'number-v1' ||
      energy.schema.kind !== 'number' ||
      !attributes.some(({ implementation }) => implementation === 'native-health-v1') ||
      !positive(p.ordinaryFoodPerSecond) ||
      !positive(p.recoveryFoodPerSecond) ||
      !boundedText(p.foodMeaning) ||
      !boundedText(p.deficitConditionLabel) ||
      !array(p.workPhases) ||
      new Set(p.workPhases).size !== p.workPhases.length ||
      p.workPhases.some((phase) => !['gather', 'harvest', 'work-scenery'].includes(phase))
    )
      throw new Error('Invalid nourishment reserve or work profile.');
    const energyRange = energy.schema;
    if (
      !array(p.deficitTiers) ||
      p.deficitTiers[0]?.minimumDeficitSeconds !== 0 ||
      new Set(p.deficitTiers.map(({ id }) => id)).size !== p.deficitTiers.length ||
      p.deficitTiers.some(
        ({ id, minimumDeficitSeconds, description, workFactor, energyFactor }, index) =>
          !isSafeRecordId(id) ||
          !Number.isFinite(minimumDeficitSeconds) ||
          (index > 0 &&
            minimumDeficitSeconds <= p.deficitTiers[index - 1]!.minimumDeficitSeconds) ||
          !factor(energyFactor) ||
          energyRange.max * energyFactor <= energyRange.min ||
          !factor(workFactor) ||
          !feedback(description),
      ) ||
      !p.injury ||
      !p.deficitTiers.some((tier) => tier.id === p.injury.firstTier) ||
      !positive(p.injury.intervalSeconds) ||
      !factor(p.injury.maximumHealthFraction) ||
      !isSafeRecordId(p.injury.cause) ||
      !boundedText(p.injury.label) ||
      !boundedText(p.injury.text)
    )
      throw new Error('Invalid deficit tiers or starvation injury policy.');
    const schema = food.schema,
      a = p.acuteCondition;
    if (
      !a ||
      !Number.isFinite(a.recoveryMargin) ||
      a.recoveryMargin < 0 ||
      !feedback(a.clearText) ||
      !array(a.bands) ||
      a.bands.length === 0 ||
      a.bands.some(
        ({ below, text }, index) =>
          !positive(below) ||
          below + a.recoveryMargin > schema.max ||
          (index > 0 && below >= a.bands[index - 1]!.below) ||
          !feedback(text),
      )
    )
      throw new Error('Invalid acute hunger policy.');
    if (statuses) validateReserveWriters(p, statuses);
  }
}

function requiredField(
  condition: StatusCondition | undefined,
  target: '$subject' | '$source' | '$actionTarget',
  name: 'nourishmentProfileId' | 'nourishmentPhase',
): string | undefined {
  if (!condition) return;
  if ('all' in condition) {
    for (const child of condition.all) {
      const value = requiredField(child, target, name);
      if (value !== undefined) return value;
    }
  }
  if ('field' in condition) {
    const field = condition.field;
    if (field.target === target && field.name === name && field.operator === 'equal')
      return typeof field.value === 'string' ? field.value : undefined;
  }
}

function validateReserveWriters(
  profile: NourishmentProfile,
  statuses: readonly StatusEffectDefinition[],
) {
  const { id, foodAttributeId, metabolicStatusId } = profile;
  const metabolism = statuses.find((definition) => definition.id === metabolicStatusId);
  if (
    !metabolism?.enabled ||
    metabolism.target !== '$subject' ||
    !metabolism.automaticActivation ||
    requiredField(metabolism.requires, '$subject', 'nourishmentProfileId') !== id ||
    metabolism.whileActive.length !== 2 ||
    !(['fed', 'recovering'] as const).every((phase) =>
      metabolism.whileActive.some(
        (operation) =>
          'changeRate' in operation &&
          operation.changeRate.target === '$subject' &&
          operation.changeRate.attribute === foodAttributeId &&
          operation.changeRate.amount ===
            -(phase === 'fed' ? profile.ordinaryFoodPerSecond : profile.recoveryFoodPerSecond) &&
          requiredField(operation.when, '$subject', 'nourishmentPhase') === phase,
      ),
    )
  )
    throw new Error('Nourishment profile requires its selected metabolism.');

  for (const definition of statuses) {
    if (!definition.enabled || definition === metabolism) continue;
    for (const operation of definition.whileActive) {
      if (!('changeRate' in operation) || operation.changeRate.attribute !== foodAttributeId)
        continue;
      const { target } = operation.changeRate;
      const scope =
        requiredField(operation.when, target, 'nourishmentProfileId') ??
        requiredField(definition.requires, target, 'nourishmentProfileId');
      if (scope === undefined || scope === id)
        throw new Error('Nourishment reserves require a single continuous writer per profile.');
    }
  }
}

export function validateNourishmentState(
  profiles: readonly NourishmentProfile[] | undefined,
  actor: ActorComponent,
): void {
  const state = actor.nourishment;
  if (state === undefined) return;
  if (!hasRecordFields(state, ['profileId', 'deficitSeconds', 'injuryProgressSeconds']))
    throw new Error('Invalid nourishment state.');
  const profile = resolveNourishment(profiles, actor);
  if (profile === undefined) throw new Error('Unknown saved nourishment profile.');
  const tier = profile.deficitTiers.find(({ id }) => id === profile.injury.firstTier);
  if (
    !actor.body ||
    !actor.attributes ||
    typeof getOwn(actor.attributes, profile.foodAttributeId)?.value !== 'number' ||
    typeof getOwn(actor.attributes, profile.energyAttributeId)?.value !== 'number' ||
    !tier ||
    !Number.isFinite(state.deficitSeconds) ||
    state.deficitSeconds < 0 ||
    !Number.isFinite(state.injuryProgressSeconds) ||
    state.injuryProgressSeconds < 0 ||
    state.injuryProgressSeconds >= profile.injury.intervalSeconds ||
    state.injuryProgressSeconds > Math.max(0, state.deficitSeconds - tier.minimumDeficitSeconds)
  )
    throw new Error('Invalid saved nourishment progress.');
}
