import outputRules from './config/recipe-output-rules.json' with { type: 'json' };
import { BASE_ATTACK_EXECUTION } from './skilled-execution.js';
import { BASE_CANOPY, CANOPY_ITEMS } from './canopies.js';
import type { ItemDefinition } from '../../types.js';
import type { DefinitionPin } from '../../world-modules.js';
import type { MaterialInterface } from '../../invention-families.js';
import { BASE_KNIFE_EQUIPMENT, BASE_SPEAR_EQUIPMENT } from './equipment.js';
import { BASE_CORD_TWISTING, BASE_MATERIAL_ITEMS } from './material-methods.js';

/** Native preparation and invented cord share these authored costs and output semantics.
 * docs/worlds/base/items.md#cordage-manufacture-and-reuse */
export const BASE_CORDAGE_RULE = {
  label: BASE_CORD_TWISTING.name,
  input: BASE_CORD_TWISTING.inputs[0]!.definitionId,
  inputQuantity: BASE_CORD_TWISTING.inputs[0]!.quantity,
  output: BASE_CORD_TWISTING.outputs[0]!.definitionId,
  outputQuantity: BASE_CORD_TWISTING.outputs[0]!.quantity,
  workSeconds: BASE_CORD_TWISTING.workSeconds,
  properties: ['binding', 'flexible'] as const,
  packingLoad: 1,
};
export const BASE_BINDING_MATERIAL: MaterialInterface = {
  id: 'base:binding-material',
  version: 1,
  unitsPerItem: 1,
};
/** Weapon facts a player compares in the inventory. The server fills in each value.
 * docs/worlds/base/weapons.md#what-each-weapon-is-for */
const CONTACT_CHARACTERISTICS: ItemDefinition['characteristics'] = [
  { key: 'damage', label: 'Damage', path: 'melee.damage', unit: 'health points' },
  { key: 'accuracy', label: 'Chance to hit', path: 'melee.accuracy', scale: 100, unit: 'percent' },
  { key: 'range', label: 'Reach', path: 'melee.range', unit: 'metres' },
  { key: 'preparation', label: 'Preparation', path: 'melee.windupSeconds', unit: 'game seconds' },
  { key: 'recovery', label: 'Recovery', path: 'melee.recoverySeconds', unit: 'game seconds' },
];
/** A shot can still miss when its target moves or finds cover, so this names aim, not a hit. */
export const RANGED_CHARACTERISTICS: ItemDefinition['characteristics'] = [
  { key: 'ammunition', label: 'Ammunition', path: 'rangedWeapon.ammunitionKind' },
  { key: 'damage', label: 'Damage', path: 'rangedWeapon.damage', unit: 'health points' },
  {
    key: 'accuracy',
    label: 'Aim steadiness',
    path: 'rangedWeapon.accuracy',
    scale: 100,
    unit: 'percent',
  },
  { key: 'range', label: 'Range', path: 'rangedWeapon.range', unit: 'metres' },
  { key: 'recovery', label: 'Recovery', path: 'rangedWeapon.recoverySeconds', unit: 'game seconds' },
];

/** Unfamiliar constructed objects can earn an introduction; ordinary materials
 * remain quiet. The story selector still owns all admission. */
export const CONSTRUCTED_ITEM_STORY_FIELDS = outputRules.constructedStoryFields;

const existingItems: Readonly<Record<string, ItemDefinition>> = {
  ...CANOPY_ITEMS,
  raw_river_fish: {
    id: 'raw_river_fish',
    version: 1,
    portable: true,
    packingLoad: 1,
    name: 'Raw river fish',
    description: 'A river catch; cook it over a lit fire before eating.',
    properties: ['food'],
    cooked: false,
  },
  cooked_river_fish: {
    id: 'cooked_river_fish',
    version: 1,
    portable: true,
    packingLoad: 1,
    name: 'Cooked river fish',
    description: 'A river fish cooked through over a dependable fire.',
    properties: ['food'],
    nutrition: 30,
    cooked: true,
  },
  knife: {
    icon: 'resource.flint',
    mechanismFields: { story_importance: { story_importance: 7 } },
    equipment: BASE_KNIFE_EQUIPMENT,
    id: 'knife',
    version: 1,
    portable: true,
    packingLoad: 1,
    name: 'Knife',
    description: 'A small sharp blade for close-range cutting and stabbing.',
    properties: ['rigid', 'point'],
    characteristics: CONTACT_CHARACTERISTICS,
    melee: {
      damage: 8,
      accuracy: 0.75,
      range: 1.3,
      approachRange: 0.8,
      windupSeconds: 6,
      recoverySeconds: 18,
    },
  },
  spear: {
    icon: 'category.melee-weapons',
    execution: BASE_ATTACK_EXECUTION.spear,
    id: 'spear',
    version: 1,
    portable: true,
    packingLoad: 2,
    name: 'Lookout spear',
    equipment: BASE_SPEAR_EQUIPMENT,
    description:
      'A long pole with a forged iron head, left at the lookout. It reaches farther than a knife but takes longer to ready and recover.',
    properties: ['rigid', 'shaft', 'point'],
    characteristics: CONTACT_CHARACTERISTICS,
    melee: {
      damage: 10,
      accuracy: 0.8,
      range: 2.2,
      approachRange: 1.8,
      windupSeconds: 18,
      recoverySeconds: 36,
    },
    mechanismFields: { story_importance: { story_importance: 8 } },
  },
  hammer: {
    icon: 'category.melee-weapons',
    id: 'hammer',
    version: 1,
    portable: true,
    packingLoad: 3,
    name: 'Camp hammer',
    description:
      'A heavy hammer for close contact strikes. It prepares and recovers slowly; a carefully released blow can improve its impact.',
    properties: ['rigid'],
    equipment: BASE_SPEAR_EQUIPMENT,
    characteristics: CONTACT_CHARACTERISTICS,
    execution: BASE_ATTACK_EXECUTION.hammer,
    melee: {
      damage: 14,
      accuracy: 0.75,
      range: 1.4,
      approachRange: 1,
      windupSeconds: 24,
      recoverySeconds: 48,
    },
  },
  woven_bag: {
    icon: 'ui.inventory',
    id: 'woven_bag',
    version: 1,
    portable: true,
    packingLoad: 2,
    name: 'Woven bag',
    description:
      'A portable woven bag with 24 packing-load units of capacity. Nested contents count toward the limit.',
    properties: ['fiber', 'pouch'],
    characteristics: [
      {
        key: 'capacity',
        label: 'Capacity',
        path: 'container.capacity',
        unit: 'packing-load units',
      },
      {
        key: 'packing-load',
        label: 'Packing requirement',
        path: 'packingLoad',
        unit: 'packing-load units',
      },
    ],
    container: { capacity: 24, maximumDepth: 16 },
  },
  raw_fiber: {
    tracksMaterialOrigins: true,
    icon: 'resource.reed',
    gatherLabel: 'Gather reed fibers',
    id: 'raw_fiber',
    version: 1,
    portable: true,
    packingLoad: 1,
    name: 'Reed fibers',
    nameForm: 'plural',
    description: 'Unprepared plant fibers stripped from reeds.',
    properties: ['fiber'],
  },
  prepared_fiber: {
    icon: 'resource.fiber',
    assemblyMaterial: { familyId: BASE_CANOPY.id, role: 'fiber' },
    id: 'prepared_fiber',
    version: 1,
    portable: true,
    packingLoad: 1,
    name: 'Prepared fibers',
    nameForm: 'plural',
    description: 'Cleaned flexible fibers, suitable for weaving a pouch or fletching.',
    properties: ['fiber', 'flexible', 'pouch'],
  },
  cord: {
    icon: 'resource.cord',
    assemblyMaterial: { familyId: BASE_CANOPY.id, role: 'binding' },
    id: 'cord',
    version: 1,
    portable: true,
    packingLoad: BASE_CORDAGE_RULE.packingLoad,
    name: 'Fiber cord',
    nameForm: 'mass',
    description: 'Twisted fibers suitable for fastening and transmitting tension.',
    properties: [...BASE_CORDAGE_RULE.properties],
  },
  wood: {
    tracksMaterialOrigins: true,
    icon: 'resource.branch',
    gatherLabel: 'Gather branches',
    id: 'wood',
    version: 1,
    portable: true,
    packingLoad: 1,
    name: 'Supple branch',
    description: 'A workable branch: rigid as a short shaft, flexible over its length.',
    properties: ['rigid', 'flexible', 'shaft', 'fuel'],
  },
  stone: {
    tracksMaterialOrigins: true,
    icon: 'resource.pebble',
    gatherLabel: 'Gather stones',
    id: 'stone',
    version: 1,
    portable: true,
    packingLoad: 1,
    name: 'Small stone',
    description: 'A rounded stone that can serve as sling ammunition.',
    properties: ['rigid', 'projectile'],
    ammunition: { kind: 'stone', damageBonus: 0 },
  },
  bone: {
    id: 'bone',
    version: 1,
    portable: true,
    packingLoad: 1,
    name: 'Bone fragment',
    description: 'A workable hard fragment suitable for a simple point.',
    properties: ['rigid', 'point'],
  },
  stone_tool: {
    icon: 'resource.flint',
    id: 'stone_tool',
    version: 1,
    portable: true,
    packingLoad: 1,
    name: 'Flaked cutting stone',
    description: 'A modest existing possession, used to prepare animal remains.',
    properties: ['rigid', 'point'],
  },
  berries: {
    icon: 'resource.berry',
    gatherLabel: 'Gather berries',
    id: 'berries',
    version: 1,
    portable: true,
    packingLoad: 1,
    name: 'Wild berries',
    nameForm: 'plural',
    description: 'Familiar edible berries.',
    properties: ['food'],
    nutrition: 18,
  },
  raw_meat: {
    icon: 'resource.meat',
    id: 'raw_meat',
    version: 1,
    nutrition: 24,
    portable: true,
    packingLoad: 1,
    name: 'Raw meat',
    nameForm: 'mass',
    description: 'Fresh meat. Cook it at a lit campfire before eating.',
    properties: ['food'],
    cooked: false,
  },
  cooked_meat: {
    icon: 'resource.meat',
    id: 'cooked_meat',
    version: 1,
    portable: true,
    packingLoad: 1,
    name: 'Cooked meat',
    nameForm: 'mass',
    description: 'Meat cooked through over a dependable fire.',
    properties: ['food'],
    nutrition: 38,
    cooked: true,
  },
  torn_red_fastening: {
    id: 'torn_red_fastening',
    version: 1,
    portable: true,
    packingLoad: 1,
    name: 'Torn red fastening',
    description:
      'A frayed red-dyed fiber strap with a distinctive blue cross-stitch and a torn end, snagged from a satchel clasp.',
    properties: ['fiber'],
    mechanismFields: { story_importance: { story_importance: 7 } },
  },
  tavins_sorting_note: {
    id: 'tavins_sorting_note',
    version: 1,
    portable: true,
    packingLoad: 1,
    name: "Tavin's sorting note",
    description: 'A folded bark-and-reed note left at the Mending Clearing work spot.',
    inscription:
      'I moved the red-stitched bag from the shared work spot to the Reed-side Store, beside the split stone. The fastening snagged as I lifted it. — Tavin.',
    properties: [],
    mechanismFields: { story_importance: { story_importance: 8 } },
  },
  red_stitched_satchel: {
    id: 'red_stitched_satchel',
    version: 1,
    portable: true,
    packingLoad: 2,
    container: { capacity: 24, maximumDepth: 16 },
    name: 'Red-stitched satchel',
    description:
      'A woven fiber satchel with matching red-and-blue cross-stitching, a damaged fastening clasp where a red strap tore away, and “Mara Reed” stitched on its exterior flap. Inspect its contents to see what rests inside.',
    properties: ['fiber', 'pouch'],
    mechanismFields: { story_importance: { story_importance: 8 } },
  },
};

export function baseItemDefinitions(
  materialItems: readonly ItemDefinition[],
  coverProfile: DefinitionPin = BASE_CANOPY.defaultCover,
): Record<string, ItemDefinition> {
  const selectedItems: Record<string, ItemDefinition> = Object.fromEntries(
    Object.entries(existingItems).map(([id, definition]) => [
      id,
      definition.assemblyMaterial?.role === 'cover'
        ? { ...definition, assemblyMaterial: { ...definition.assemblyMaterial, coverProfile } }
        : definition,
    ]),
  );
  for (const definition of materialItems) {
    if (Object.hasOwn(selectedItems, definition.id))
      throw new Error('New authored material cannot replace an existing item definition.');
    selectedItems[definition.id] = {
      ...definition,
      ...(definition.melee ? { characteristics: CONTACT_CHARACTERISTICS } : {}),
      ...(definition.rangedWeapon ? { characteristics: RANGED_CHARACTERISTICS } : {}),
    };
  }
  return selectedItems;
}
export const NATIVE_ITEMS: Readonly<Record<string, ItemDefinition>> =
  baseItemDefinitions(BASE_MATERIAL_ITEMS);
