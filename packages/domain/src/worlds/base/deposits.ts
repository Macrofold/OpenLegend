/** Where ore rocks and clay banks stand on the bundled maps.
 *
 * - Where one lies is part of the design, so every spot is chosen by hand. Copper stands near
 *   the camp, iron lies between the camp and the tin, and the best metals lie where something
 *   dangerous lives: docs/worlds/base/resources-and-crafting.md#ore-rocks
 * - The map is composed around them. A spot on water, a path, a steep slope or somebody's
 *   things stops the build with a list of every bad one, because a rock that no one can reach
 *   would look like ordinary scenery.
 * - What each one gives and which tool it takes is in natural-resources.ts.
 * - South Ridge contains the whole main map, so its list holds only what it adds.
 */
import type { SceneryInstance, SurfacePoint } from '@open-legend/spatial';
import { entitySet } from '../../entity-collection.js';
import { rootMembershipChanged } from '../../entity-index.js';
import { worldPlacement } from '../../spatial-state.js';
import type { Entity, WorldState } from '../../types.js';
import { MAIN_MINE_MOUTHS, RIDGE_MINE_MOUTHS } from './lost-mines.js';
import {
  AMBER_BED_SIZE,
  BASE_NATURAL_RESOURCES,
  BLACK_OAK_SIZE,
  CLAY_BANK_SIZE,
  LIMESTONE_ROCK,
  MINE_MOUTH,
  MINE_MOUTH_APPEARANCE,
  NIGHT_GLASS_ROCK,
  ORE_ROCK,
  PEARL_BED_SIZE,
  SHED_ANTLER_SIZE,
  SLATE_ROCK,
} from './natural-resources.js';
import { baseSpatial } from './spatial-definitions.js';

type Deposits = Readonly<Record<string, ReadonlyArray<readonly [x: number, z: number]>>>;
const CLAY = 'clay.bank';
const LIMESTONE = 'stone.limestone';
const SLATE = 'stone.slate';
const NIGHT_GLASS = 'stone.night-glass';
const BLACK_OAK = 'bog.black-oak';
const AMBER = 'amber.bed';
const PEARL = 'pearl.bed';
const ANTLER = 'antler.shed';
const DEPOSIT_SIZES: Readonly<Record<string, { height: number; width: number }>> = {
  [CLAY]: CLAY_BANK_SIZE,
  [LIMESTONE]: LIMESTONE_ROCK,
  [SLATE]: SLATE_ROCK,
  [NIGHT_GLASS]: NIGHT_GLASS_ROCK,
  [BLACK_OAK]: BLACK_OAK_SIZE,
  [AMBER]: AMBER_BED_SIZE,
  [PEARL]: PEARL_BED_SIZE,
  [ANTLER]: SHED_ANTLER_SIZE,
  [MINE_MOUTH_APPEARANCE]: MINE_MOUTH,
};
export const MAIN_DEPOSITS: Deposits = {
  'ore.copper': [
    [12, 34.6],
    [22.5, 36.2],
    [15, 39.6],
    [18.5, 39.6],
    [22, 39.6],
    [28.5, 45.5],
    [15, 42.7],
    [15, 45.6],
    [18.3, 46.6],
    [18.7, 50],
    [15.2, 48.8],
    [31, 35.6],
  ],
  'ore.iron': [
    [48.5, 29.5],
    [55, 28.5],
    [52, 36.5],
    [43, 38.5],
    [51, 40],
    [58, 29.5],
    [60.5, 31.5],
    [62.5, 29],
    [62, 34.5],
    [68, 33],
    [70, 29.5],
    [59, 37],
    [62.5, 39],
    [66.5, 37],
    [58.5, 43],
    [63, 44.5],
    [68, 42],
    [71, 35],
    [70.5, 38.2],
    [72.5, 43.5],
    [83, 36.5],
    [82.8, 39.8],
    [79, 32],
    [76, 31],
  ],
  'ore.tin': [
    [121.5, 38],
    [111.5, 41.8],
    [121, 46.5],
    [110.5, 45],
  ],
  'ore.silver': [
    [43, 90],
    [45.5, 88],
    [46, 92.5],
    [51.5, 93],
  ],
  'ore.gold': [
    [108, 9],
    [113, 13.5],
    [118.5, 9],
  ],
  'ore.crystal': [
    [105.5, 58.5],
    [109.5, 61],
    [114.5, 53.5],
  ],
  'ore.star': [
    [106.8, 73.4],
    [84, 92],
  ],
  'ore.mountain-copper': [
    [60, 98.5],
    [67, 94.5],
    [96.3, 101],
  ],
  [CLAY]: [
    [7.6, 29.6],
    [11, 43.4],
    [11.2, 46.2],
    [12.4, 49.2],
    [13.4, 52.2],
  ],
  [LIMESTONE]: [
    [48.5, 13.5],
    [54.5, 16.5],
    [60.5, 10.5],
    [66.5, 10.5],
    [66.5, 19.5],
    [72.5, 16.5],
  ],
  [SLATE]: [
    [26.5, 66.5],
    [32.5, 72.5],
    [38.5, 72.5],
    [23.5, 75.5],
    [29.5, 78.5],
  ],
  [ANTLER]: [
    [30.5, 99.5],
    [88.5, 74.5],
    [94.5, 18.5],
  ],
  [NIGHT_GLASS]: [
    [108.5, 85.5],
    [114.5, 88.5],
    [120.5, 88.5],
  ],
  [BLACK_OAK]: [
    [32.5, 87.5],
    [38.5, 84.5],
    [56.5, 84.5],
  ],
  [AMBER]: [
    [40.5, 8.5],
    [82.5, 11.5],
    [85.5, 17.5],
  ],
  [PEARL]: [
    [14.5, 62.4],
    [19.2, 80.4],
    [24.2, 96.4],
  ],
  [MINE_MOUTH_APPEARANCE]: MAIN_MINE_MOUTHS,
};
export const RIDGE_DEPOSITS: Deposits = {
  'ore.copper': [
    [41.5, 134],
    [40.5, 139.5],
    [44, 137],
    [27.5, 141],
  ],
  'ore.tin': [
    [93, 156],
    [83.5, 153.5],
  ],
  'ore.iron': [
    [157, 43.5],
    [173.5, 63.5],
    [166.5, 46],
    [152, 70.5],
    [151.5, 76],
    [168.5, 66],
    [172.5, 80],
    [161, 84],
    [152.5, 110],
    [161.5, 113.5],
    [163.5, 131.5],
    [163, 136],
  ],
  'ore.silver': [
    [182, 86.5],
    [188.5, 88],
  ],
  'ore.gold': [
    [156, 16],
    [169, 16],
  ],
  'ore.crystal': [
    [154, 23],
    [205, 45],
  ],
  'ore.star': [
    [206, 30],
    [212, 140],
  ],
  'ore.mountain-copper': [
    [200, 128],
    [206, 169],
    [154, 178],
  ],
  [CLAY]: [
    [26, 126],
    [23, 146],
    [20, 158],
  ],
  [LIMESTONE]: [
    [142.5, 138.5],
    [151.5, 132.5],
    [151.5, 138.5],
    [148.5, 144.5],
    [154.5, 144.5],
    [160.5, 144.5],
  ],
  [SLATE]: [
    [186.5, 58.5],
    [192.5, 58.5],
    [198.5, 58.5],
    [204.5, 61.5],
    [195.5, 64.5],
    [183.5, 70.5],
  ],
  [ANTLER]: [
    [183.5, 97.5],
    [125.5, 160.5],
    [143.5, 166.5],
    [196.5, 146.5],
  ],
  [NIGHT_GLASS]: [
    [188.5, 12.5],
    [194.5, 18.5],
    [190.5, 152.5],
    [208.5, 152.5],
  ],
  [BLACK_OAK]: [
    [28.5, 155.5],
    [37.5, 155.5],
    [37.5, 161.5],
    [55.5, 161.5],
  ],
  [AMBER]: [
    [173.5, 24.5],
    [191.5, 21.5],
    [176.5, 36.5],
    [200.5, 36.5],
  ],
  [PEARL]: [
    [28.2, 138.4],
    [26.2, 166.4],
    [28.2, 178.4],
  ],
  [MINE_MOUTH_APPEARANCE]: RIDGE_MINE_MOUTHS,
};

/** Free ground between a deposit and whatever else people work at. */
const WORKING_ROOM = 1;
/** Rise for each metre across. The bundled hills reach half a metre. */
const STEEPEST = 0.3;

/** How far people stand clear of an object that takes work, or null for one that takes none. */
function workRadius({ appearance, height }: SceneryInstance): number | null {
  const { matches, kinds } = BASE_NATURAL_RESOURCES;
  const kind = matches[appearance]?.find(({ below }) => height < below)?.kind;
  return kind ? (kinds[kind]?.work?.radius ?? null) : null;
}
/** Keeps trees and boulders out of the working room, and plants from growing through the rock. */
export function crowdsDeposit(item: SceneryInstance, deposits: readonly SceneryInstance[]) {
  const radius = workRadius(item);
  const room = radius === null ? item.width * 0.3 : radius + WORKING_ROOM;
  return deposits.some(
    ({ position: { x, z }, width }) =>
      Math.hypot(item.position.x - x, item.position.z - z) < width / 2 + room,
  );
}

/** The seed in `opening.yaml`, whose map the spots were picked on. Another seed moves trees and slopes, so a spot that
 * no longer fits is left out there. */
const AUTHORED_SEED = 73;

export function placeDeposits(
  deposits: Deposits,
  map: {
    id: string;
    seed: number;
    /** Open ground this far each way, without water, a path, a structure or anyone's things. */
    clear: (x: number, z: number, reach: number) => boolean;
    heightAt: (x: number, z: number) => number;
    /** Trees and boulders that were there first. */
    scenery: readonly SceneryInstance[];
  },
): SceneryInstance[] {
  const placed: SceneryInstance[] = [];
  const bad: string[] = [];
  const workable = map.scenery.filter((item) => workRadius(item) !== null);
  for (const [appearance, spots] of Object.entries(deposits)) {
    const { width, height } = DEPOSIT_SIZES[appearance] ?? ORE_ROCK;
    // Clay and river mussel beds lie right beside the water, so only the bed itself needs dry ground.
    const reach = width / 2 + (appearance === CLAY || appearance === PEARL ? 0 : WORKING_ROOM);
    for (const [index, [x, z]] of spots.entries()) {
      const at = `${appearance} at ${x}, ${z}`;
      if (!map.clear(x, z, reach)) {
        bad.push(`${at} is not on open ground`);
        continue;
      }
      const rise = Math.hypot(
        map.heightAt(x + reach, z) - map.heightAt(x - reach, z),
        map.heightAt(x, z + reach) - map.heightAt(x, z - reach),
      );
      const deposit: SceneryInstance = {
        id: `${map.id}-${appearance.replace('.', '-')}-${index}`,
        appearance,
        position: { x, y: Math.round(map.heightAt(x, z) * 1000) / 1000, z },
        width,
        height,
        seed: map.seed + placed.length * 19,
        castShadows: true,
      };
      const crowding = [...workable, ...placed].find((item) => crowdsDeposit(item, [deposit]));
      if (rise > STEEPEST * 2 * reach) bad.push(`${at} is too steep`);
      else if (crowding) bad.push(`${at} is too close to ${crowding.id}`);
      else placed.push(deposit);
    }
  }
  if (bad.length && map.seed === AUTHORED_SEED)
    throw new Error(`These deposits need better spots: ${bad.join('; ')}.`);
  return placed;
}

interface LandClue {
  readonly id: string;
  readonly name: string;
  readonly appearance: string;
  readonly description: string;
  readonly x: number;
  readonly z: number;
}

/** Flat blue-gray slate shingles washed down below the slate slopes.
 * docs/features/resources-and-crafting/resources.md#farther-out-better-things */
const MAIN_SLATE_CLUES: readonly LandClue[] = [
  {
    id: 'clue-main-slate-1',
    name: 'Washed slate shingle',
    appearance: 'clue.slate-shingle',
    description:
      'Flat, dark blue-gray stone chips washed down toward the damp bank—cleaved clean as roof tile from ledges farther up the southwest slope.',
    x: 17.5,
    z: 59.5,
  },
  {
    id: 'clue-main-slate-2',
    name: 'Washed slate shingle',
    appearance: 'clue.slate-shingle',
    description:
      'Thin splinters of blue-gray slate wedged in the grass where rainwater runs off the rising ground just uphill.',
    x: 23.5,
    z: 62.5,
  },
  {
    id: 'clue-main-slate-3',
    name: 'Washed slate shingle',
    appearance: 'clue.slate-shingle',
    description:
      'A scatter of dark, flat-splitting stone fragments carried downhill toward the river from rock faces to the southeast.',
    x: 17.5,
    z: 65.5,
  },
];

const RIDGE_SLATE_CLUES: readonly LandClue[] = [
  {
    id: 'clue-ridge-slate-1',
    name: 'Washed slate shingle',
    appearance: 'clue.slate-shingle',
    description:
      'Flat blue-gray stone chips gathered at the foot of the eastern ridge, shed from tilted slate ledges higher up the shoulder.',
    x: 214.5,
    z: 56.5,
  },
  {
    id: 'clue-ridge-slate-2',
    name: 'Washed slate shingle',
    appearance: 'clue.slate-shingle',
    description: 'Sharp, flat-cleaving dark stone shingle washed down off the eastern slope above.',
    x: 214.5,
    z: 62.5,
  },
];

/** Tea-black tannin-stained bog seeps hinting at sunken black oak trunks buried nearby.
 * docs/features/resources-and-crafting/resources.md#farther-out-better-things */
const MAIN_BOG_CLUES: readonly LandClue[] = [
  {
    id: 'clue-main-bog-1',
    name: 'Dark-stained bog seep',
    appearance: 'clue.bog-stain',
    description:
      'A pocket of peat-black water stained dark as strong tea, with iron-hard black bark splinters showing where old fallen oaks lie buried just south.',
    x: 29.5,
    z: 82.5,
  },
  {
    id: 'clue-main-bog-2',
    name: 'Dark-stained bog seep',
    appearance: 'clue.bog-stain',
    description:
      'Soggy dark peat oozing brown-black tannin around mossy tussocks—the telltale stain of centuries-old oak logs preserved in the bog ahead.',
    x: 53.5,
    z: 80.5,
  },
];

const RIDGE_BOG_CLUES: readonly LandClue[] = [
  {
    id: 'clue-ridge-bog-1',
    name: 'Dark-stained bog seep',
    appearance: 'clue.bog-stain',
    description:
      'Peat-black bog water pooled beside dark mossy hummocks, carrying slivers of ancient blackened oak from sunken trunks on the wet flats.',
    x: 31.5,
    z: 156.5,
  },
  {
    id: 'clue-ridge-bog-2',
    name: 'Dark-stained bog seep',
    appearance: 'clue.bog-stain',
    description:
      'A dark tannin stain seeping across the damp turf, hinting at waterlogged black oak buried in the boggy hollow nearby.',
    x: 46.5,
    z: 156.5,
  },
];

/** Install downhill slate-shingle and bog-stain landscape clues on Main, and on South Ridge when active. */
export function installDepositClues(
  world: WorldState,
  ridge: boolean,
  groundAt: (x: number, z: number) => SurfacePoint,
): void {
  const clues = ridge
    ? [...MAIN_SLATE_CLUES, ...RIDGE_SLATE_CLUES, ...MAIN_BOG_CLUES, ...RIDGE_BOG_CLUES]
    : [...MAIN_SLATE_CLUES, ...MAIN_BOG_CLUES];
  for (const clue of clues) {
    const point = groundAt(clue.x, clue.z);
    const entity: Entity = {
      id: clue.id,
      name: clue.name,
      appearance: clue.appearance,
      description: clue.description,
      kind: 'resource',
      spatial: baseSpatial('object'),
      placement: worldPlacement(point, point.surfaceId),
    };
    entitySet(world.entities, entity.id, entity);
    rootMembershipChanged(world, entity.id);
  }
}
