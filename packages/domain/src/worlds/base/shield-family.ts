import arms from './config/armament-manufacture.json' with { type: 'json' };
import type { RecipeFamilyDescriptor } from '../../invention-families.js';
import type { RecipeCandidate, WorldState } from '../../types.js';
import { BASE_BINDING_MATERIAL } from './items.js';
import { BASE_SHIELD_EQUIPMENT } from './equipment.js';
import { BASE_GUARD_PROFILE, guardDescription } from './shield-defense.js';
import { installRecipe } from '../../declarations.js';
import type { FittedGuardBinding } from '../../world-modules.js';

const rules = {
  woodQuantity: arms.shieldCandidate.inputs.find((input) => input.role === 'body')!.quantity,
  cordQuantity: arms.shieldCandidate.inputs.find((input) => input.role === 'binding')!.quantity,
  workSeconds: arms.shieldWorkSeconds,
  packingLoad: arms.shieldPackingLoad,
  minimumReduction: 0.25,
  maximumReduction: 0.6,
  minimumCoverage: 90,
  maximumCoverage: 140,
};
export const BASE_SHIELD_FAMILY: RecipeFamilyDescriptor = {
  definition: {
    id: arms.shieldCandidate.family.id,
    version: arms.shieldCandidate.family.version,
    interface: 'recipe-family-v1',
    implementationVersion: 1,
    name: 'Held contact shield',
    description: 'Bind a rigid body into an off-hand shield for a finite chosen contact guard.',
    inputs: {
      roles: [
        {
          id: 'body',
          label: 'Rigid body',
          properties: ['rigid'],
          required: true,
          accepts: { native: true, generatedMaterials: [] },
        },
        {
          id: 'binding',
          label: 'Binding',
          properties: ['binding'],
          required: true,
          accepts: { native: true, generatedMaterials: [BASE_BINDING_MATERIAL] },
        },
      ],
      minimumRoles: 2,
      maximumRoles: 2,
      minimumQuantity: 1,
      maximumQuantity: 3,
      maximumTotal: 5,
      rejectNutrition: true,
      excludedDefinitionIds: [],
    },
    parameterSchema: {
      type: 'object',
      additionalProperties: false,
      required: ['reduction', 'coverageDegrees'],
      properties: {
        reduction: {
          type: 'number',
          minimum: rules.minimumReduction,
          maximum: rules.maximumReduction,
        },
        coverageDegrees: {
          type: 'number',
          minimum: rules.minimumCoverage,
          maximum: rules.maximumCoverage,
        },
      },
    },
    editor: {
      fields: [
        { path: 'name', label: 'Technique name' },
        { path: 'description', label: 'Technique description' },
        { path: 'output.name', label: 'Shield name' },
        { path: 'output.description', label: 'Shield description' },
        { path: 'inputs.body.definitionId', label: 'Rigid body material' },
        { path: 'inputs.body.quantity', label: 'Body quantity' },
        { path: 'inputs.binding.definitionId', label: 'Binding material' },
        { path: 'inputs.binding.quantity', label: 'Binding quantity' },
        { path: 'parameters.reduction', label: 'Contact injury reduction', unit: 'fraction' },
        { path: 'parameters.coverageDegrees', label: 'Front coverage', unit: 'degrees' },
      ],
      derivedFacts: [{ path: 'facts.guard', label: 'Chosen guard', readOnly: true }],
    },
    nativeConsumer: 'equipment:attachment; contact-defense:contactImpact',
    uses: ['craft', 'equip', 'guard'],
    effects: ['finite-crafted-item', 'one-contact-injury-reduction'],
    reads: ['known-recipe', 'inventory', 'body-ports', 'chosen-facing', 'contact-phase'],
    limitation:
      'Chosen contact blows and supported stone/arrow projectile impacts; no passive armor, durability, stamina, automatic retaliation or permission to harm another player.',
    guidance: [
      'Use three rigid body items and two binding items. Guard timing and exclusive physical action rules are fixed by this world.',
      `Choose injury reduction ${rules.minimumReduction}–${rules.maximumReduction} and front coverage ${rules.minimumCoverage}–${rules.maximumCoverage} degrees.`,
      'Crafting uses real inputs when the work is finished and produces one shield. Guard is a separate finite choice.',
    ],
    rules: { ...rules, guard: BASE_GUARD_PROFILE, equipment: BASE_SHIELD_EQUIPMENT },
  },
  validate(_world, candidate) {
    return candidate.inputs.find((i) => i.role === 'body')?.quantity === rules.woodQuantity &&
      candidate.inputs.find((i) => i.role === 'binding')?.quantity === rules.cordQuantity
      ? []
      : ['Use three rigid body items and two binding items.'];
  },
  compile(_world, candidate) {
    const profile = {
      ...BASE_GUARD_PROFILE,
      reduction: Number(candidate.parameters.reduction),
      coverageDegrees: Number(candidate.parameters.coverageDegrees),
    };
    return {
      workSeconds: rules.workSeconds,
      outputDefinition: {
        portable: true,
        packingLoad: rules.packingLoad,
        properties: ['rigid', 'binding'],
        equipment: structuredClone(BASE_SHIELD_EQUIPMENT),
        contactDefense: profile,
      },
      facts: [
        {
          id: 'craft-work',
          label: 'Crafting time',
          value: rules.workSeconds,
          unit: 'game seconds',
        },
        {
          id: 'reduction',
          label: 'Contact injury reduction',
          value: profile.reduction * 100,
          unit: '%',
        },
        {
          id: 'coverage',
          label: 'Front coverage',
          value: profile.coverageDegrees,
          unit: 'degrees',
        },
        { id: 'guard', label: 'Chosen guard', value: guardDescription(profile) },
        {
          id: 'packing-load',
          label: 'Packing requirement',
          value: rules.packingLoad,
          unit: 'packing-load units',
        },
      ],
    };
  },
};
export const KNOWN_SHIELD_METHOD = {
  candidate: arms.shieldCandidate,
} satisfies { candidate: RecipeCandidate };
export function installKnownShieldMethod(world: WorldState) {
  return installRecipe(world, KNOWN_SHIELD_METHOD.candidate, {
    source: 'authored-world',
    profile: { id: world.profile.id, version: world.profile.version },
  }).recipe;
}

/** The first fitted wooden shield absorbs the modeled contact without
 * transmitting harm. Ordinary shield variants keep their existing guard. */
export function baseFittedShieldBinding(world: WorldState): FittedGuardBinding {
  const shield = installKnownShieldMethod(world).outputs[0]!.definition;
  return { item: { ...shield }, material: { glanceBelowCosine: 0.22 } };
}
