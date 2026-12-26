import assemblyOpacity from './assembly-opacity.json' with { type: 'json' };
import { BASE_FOOD_ACTION_WORDING } from './action-views.js';
import { BASE_GUARD_TEXT } from './shield-defense.js';
import { BASE_RANGED_TEXT } from './ranged-counterplay.js';
import type { ItemInstance, WorldState } from '../../types.js';
import { prepareManufactureChoices } from '../../manufacture.js';
import type { AssemblyFamily } from '../../assembly-types.js';
import type { ItemArt } from '../../presentation-art.js';
import type { MapArtDefinition } from '../../cartography.js';

const targetActionLabels = {
  gather: { label: 'Gathering', lowercase: true },
  harvest: { label: 'Harvesting', lowercase: true },
  strike: { label: 'Striking', lowercase: false },
  hunt: { label: 'Hunting', lowercase: true },
};

/** The bundled world's observed forms choose their public presentation kind. */
const observedBodyKinds = {
  animal: 'animal',
  npc: 'actor',
  player: 'actor',
  remains: 'remains',
  'item-pile': 'item-pile',
  resource: 'resource',
  'practice-target': 'practice-target',
} as const;
const observedBodyFallback = 'station';
export function baseObservedBodyKind(kind: string) {
  return Object.hasOwn(observedBodyKinds, kind)
    ? observedBodyKinds[kind as keyof typeof observedBodyKinds]
    : observedBodyFallback;
}

/** The player's ordinary publication uses this world's words and action
 * families. Source and native captures feed the same finite formatter. */
export const BASE_PLAYER_VIEW_RULES = {
  defaultAppearance: 'sprite',
  observedBodyKinds,
  observedBodyFallback,
  working: 'Working',
  activeState: 'Active state',
  preparingRoute: 'Preparing route',
  waitingForFeedback: 'Waiting for the other person to choose feedback',
  stopLabel: 'Stop all work',
  noWork: 'No work to stop.',
  pausedAction: 'Resume the world to act.',
  unavailableAction: 'You cannot act in your current condition.',
  recoverReason: 'Personal playtest recovery; world history is retained.',
  respawnReason: 'Resume here before continuing.',
  attackNormally: 'Attack normally',
  cancelLabel: 'Cancel',
  selectedTool: 'Selected tool',
  targetActionLabels,
  journalMovement: {
    eventType: 'action-started',
    actionType: 'move',
    textSuffix: ' started move.',
  },
  actionStatusTypes: ['aim'],
  noProgressTypes: ['follow'],
  workingStatusTypes: [
    'gather',
    'craft',
    'assemble',
    'cook',
    'harvest',
    'treat-scar',
    'hunt',
    'aim',
    'shoot-once',
    'practice-shot',
    'coaching',
    'strike',
    'guard',
    'replenish',
    'tend-fire',
    'work-scenery',
  ],
} as const;
export interface BasePlayerWorkContext {
  readonly scarLabel?: string;
  readonly replenishmentLabel?: string;
  readonly statusLabel?: string;
  readonly targetName?: string | false;
  readonly waitingForFeedback: boolean;
  readonly toolName?: string;
  readonly rangedReady: boolean;
  readonly evasionLabel?: string;
  readonly fireOperation?: string;
  readonly craftOutputs?: readonly string[];
}
export function basePlayerWorkLabels(input: BasePlayerWorkContext): Record<string, string> {
  const target = input.targetName;
  const labelTarget = (kind: keyof typeof targetActionLabels) => {
    const { label, lowercase } = targetActionLabels[kind];
    return target ? `${label} ${lowercase ? target.toLowerCase() : target}` : label;
  };
  return {
    'treat-scar': input.scarLabel ?? BASE_PLAYER_VIEW_RULES.working,
    move: 'Walking',
    follow: 'Following',
    replenish: input.replenishmentLabel ?? BASE_PLAYER_VIEW_RULES.working,
    'status-effect': input.statusLabel ?? BASE_PLAYER_VIEW_RULES.activeState,
    gather: labelTarget('gather'),
    harvest: labelTarget('harvest'),
    strike: labelTarget('strike'),
    'practice-shot': 'Preparing one practice shot',
    coaching: input.waitingForFeedback
      ? BASE_PLAYER_VIEW_RULES.waitingForFeedback
      : 'Guided feedback',
    evade: input.evasionLabel ?? 'Moving',
    hunt: labelTarget('hunt'),
    aim: `${input.toolName !== undefined ? `${input.toolName}: ` : ''}${input.rangedReady ? BASE_RANGED_TEXT.readyLabel : BASE_RANGED_TEXT.aimingLabel}${target ? ` (${target})` : ''}`,
    'shoot-once': `${BASE_RANGED_TEXT.shootingLabel}${target ? ` (${target})` : ''}`,
    cook: 'Cooking',
    fish: 'Fishing',
    'tend-fire':
      input.fireOperation === 'light'
        ? 'Lighting the fire'
        : input.fireOperation === 'fuel'
          ? 'Adding fuel'
          : 'Putting out the fire',
    craft: `Crafting${input.craftOutputs ? ` ${input.craftOutputs.join(', ')}` : ''}`,
  };
}

export function basePlayerControlCanUseInactive(command: {
  type: string;
  coachingOperation?: string;
}): boolean {
  return (
    command.type === 'cancel' ||
    (command.type === 'coaching' &&
      (command.coachingOperation === 'withdraw' || command.coachingOperation === 'decline'))
  );
}

const itemArt = (file: string): ItemArt => ({
  path: `apps/client/src/design-system/gildmoss/art/world/base/items/${file}.png`,
});
export const BASE_SHIELD_ART: ItemArt = {
  ...itemArt('wooden-shield'),
  detailPath: itemArt('wooden-shield-large').path,
};
export const BASE_POUCH_ART = itemArt('woven-gathering-pouch');
export const BASE_SLING_ART = itemArt('field-sling');
export const BASE_ARROW_ART = itemArt('field-arrow');
export const BASE_BOW_ART: ItemArt = {
  path: 'apps/client/src/design-system/gildmoss/icons/svg/silver/category-ranged-weapons.svg',
};

/** The initializer binds an authored method's actual returned definition ID.
 * Generated IDs are never guessed from output names or invention families. */
export function bindBaseItemArt(world: WorldState, definitionId: string, art: ItemArt): void {
  if (world.presentation)
    world.presentation.itemArt = { ...world.presentation.itemArt, [definitionId]: art };
}

/** Bundled appearance only; the construction mechanism does not require a
 * transparent covering, and render opacity changes no physical perception. */
export function baseAssemblyPresentation(family: AssemblyFamily) {
  return {
    postColor: family.presentation.postColor,
    coverColor: family.presentation.coverColor,
    coverOpacity: assemblyOpacity[family.implementation],
  };
}

/** Vocabulary belongs to the installed native capability, not to an inventory widget.
 * These adapters describe the bundled native families; they do not install effects. */
export const BASE_WORLD_PRESENTATION: NonNullable<WorldState['presentation']> = {
  worldName: 'The Wilderness',
  locationName: 'The first clearing',
  timeLabel: 'Time in the wilderness',
  calendar: {
    dayLabel: 'Day',
    historyTemplate:
      'Your time in this world began on {startDay}. You have been here for {elapsedDays} full days.',
  },
  daylight: { startTime: 'dawn', endTime: 'dusk', noonElevationDegrees: 60 },
  itemArt: {
    bone: itemArt('bone-fragment'),
    cooked_meat: itemArt('cooked-meat'),
    cooked_river_fish: itemArt('cooked-river-fish'),
    cord: itemArt('fiber-cord'),
    stone_tool: itemArt('flaked-cutting-stone'),
    knife: itemArt('knife'),
    travel_cloak: itemArt('large-travel-cloak'),
    canopy_post: itemArt('light-canopy-post'),
    prepared_fiber: itemArt('prepared-fibers'),
    raw_meat: itemArt('raw-meat'),
    raw_river_fish: itemArt('raw-river-fish'),
    raw_fiber: itemArt('reed-fibers'),
    stone: itemArt('small-stone'),
    straight_pole: itemArt('light-canopy-post'),
    weather_cloth: itemArt('spare-weather-cloth'),
    wood: itemArt('supple-branch'),
    canopy_tall_post: itemArt('tall-canopy-post'),
    tavins_sorting_note: itemArt('tavins-sorting-note'),
    torn_red_fastening: itemArt('torn-red-fastening'),
    berries: itemArt('wild-berries'),
    woven_bag: itemArt('woven-bag'),
  },
  portraits: {
    'study:mike-field-tunic': {
      path: 'apps/client/src/design-system/gildmoss/art/sample-characters/portrait-mike.png',
      headPath: 'apps/client/src/design-system/gildmoss/art/sample-characters/head-mike.png',
      figurePath:
        'apps/client/src/design-system/gildmoss/art/sample-characters/mike-fullbody-227x560@2x.png',
    },
    'study:mara-travel-coat': {
      path: 'apps/client/src/design-system/gildmoss/art/sample-characters/portrait-mara-reed.png',
      headPath: 'apps/client/src/design-system/gildmoss/art/sample-characters/head-mara-reed.png',
    },
  },
};

// The parchment's fixed image bounds also define the coordinate transform for its marks.
const STARTING_MAP_BOUNDS = { minX: -20, minZ: 0, maxX: 148, maxZ: 112 };

export function baseMapArt({
  width,
  height,
}: Pick<WorldState['map'], 'width' | 'height'>): MapArtDefinition {
  const maxX = width - 1;
  const maxZ = height - 1;
  const fitsParchment = maxX <= STARTING_MAP_BOUNDS.maxX && maxZ <= STARTING_MAP_BOUNDS.maxZ;
  return {
    ...(fitsParchment
      ? {
          path: 'apps/client/src/design-system/gildmoss/art/world/base/map-starting-land-parchment.jpg',
          bounds: { ...STARTING_MAP_BOUNDS },
        }
      : { bounds: { minX: 0, minZ: 0, maxX, maxZ } }),
    northDegrees: 0,
    maxMarkers: 500,
    labelCharacters: 40,
    markerIcons: [
      { id: 'pin', label: 'Pin', icon: 'ui.map-marker' },
      { id: 'place', label: 'Place', icon: 'ui.places' },
      { id: 'camp', label: 'Camp', icon: 'structure.campfire' },
      { id: 'star', label: 'Star', icon: 'ui.special' },
      { id: 'warning', label: 'Warning', icon: 'ui.unavailable' },
    ],
  };
}

export const BASE_ACTION_DESCRIPTIONS = {
  gather:
    'Approach a resource and collect a small batch into your inventory. Supplies at each source are finite.',
  craft:
    'Make an item using a technique you know. Materials are used when the work is finished, and you keep them if you stop.',
  equip:
    'Select one individual tool from your inventory. A ranged tool needs compatible ammunition before you can fire.',
  hunt: 'Approach a living animal and attempt one shot with your equipped ranged tool. Each attempt consumes ammunition and can miss. A killed animal leaves harvestable remains.',
  harvest:
    'Use a cutting point to collect the remaining materials from animal remains. Each set of remains can be harvested once.',
  guard: BASE_GUARD_TEXT.description,
  cook: BASE_FOOD_ACTION_WORDING.cookingDescription,
  fish: BASE_FOOD_ACTION_WORDING.fishingDescription,
  'tend-fire':
    'Light a campfire that has fuel laid, add one piece of carried fuel, or put it out. Materials are used only when the work finishes; unburnt fuel stays in a fire that is put out.',
};

const actionIcons: Readonly<Partial<Record<string, string>>> = {
  move: 'action.walk',
  harvest: 'action.gather',
  cook: 'action.fire',
  'tend-fire': 'action.fire',
  'place-hearth': 'action.fire',
  handover: 'ui.inventory',
  equip: 'ui.inventory',
  unequip: 'ui.inventory',
  pickup: 'ui.inventory',
  drop: 'ui.inventory',
  'transfer-item': 'ui.inventory',
  'split-item': 'ui.inventory',
  'merge-item': 'ui.inventory',
  cancel: 'ui.close',
  recover: 'meter.health',
  replenish: 'meter.energy',
  teach: 'action.talk',
  express: 'action.talk',
  'status-effect': 'ui.cognition',
};
export function nativeActionIcon(type: string): string {
  return (Object.hasOwn(actionIcons, type) ? actionIcons[type] : undefined) ?? `action.${type}`;
}

export function nativeGatherShortcut(world: WorldState, definitionId: string) {
  const definition = world.itemDefinitions[definitionId];
  if (!definition) return undefined;
  return {
    id: `gather-type:${definition.id}`,
    label: definition.gatherLabel ?? 'Gather this material',
    ...(definition.icon ? { icon: definition.icon } : {}),
  };
}

/** One permitted method index and stock preparation per inventory/catalogue read. */
export function prepareNativeInventoryActions(world: WorldState, actorId: string) {
  const byInput = new Map<string, string[]>();
  for (const known of world.knowledge[actorId] ?? []) {
    const recipe = world.recipes[known.recipeId];
    if (!recipe) continue;
    for (const definitionId of new Set(recipe.inputs.map((input) => input.definitionId))) {
      const methods = byInput.get(definitionId) ?? [];
      methods.push(recipe.id);
      byInput.set(definitionId, methods);
    }
  }
  const craftCommand = prepareManufactureChoices(world, actorId);
  return (item: ItemInstance) =>
    (byInput.get(item.definitionId) ?? []).map((id) => {
      const recipe = world.recipes[id]!;
      return { id: `craft-${id}`, label: recipe.name, command: craftCommand(recipe) };
    });
}
