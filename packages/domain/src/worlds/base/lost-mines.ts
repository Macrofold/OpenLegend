/**
 * Authored locations and physical clues for the lost mines of the bundled world.
 *
 * - Mouths and clues live together here so each mine reads as one coherent site (sunken
 *   shaft hollows in a line uphill, grassy spoil heaps, dropped tools and three mouths).
 * - Clue descriptions report only physical signs and never name erebite or what lies
 *   behind the rubble.
 * - Clues sit at least 4.5 m from every mouth so `composeMainScenery` clears grass around
 *   clues without blocking `placeDeposits` from placing the 2.2 m mouths.
 * docs/worlds/base/resources-and-crafting.md#the-lost-mines
 */
import type { SurfacePoint } from '@open-legend/spatial';
import { entitySet } from '../../entity-collection.js';
import { rootMembershipChanged } from '../../entity-index.js';
import { worldPlacement } from '../../spatial-state.js';
import type { Entity, WorldState } from '../../types.js';
import { baseSpatial } from './spatial-definitions.js';

type Spot = readonly [x: number, z: number];

interface MineClue {
  readonly id: string;
  readonly name: string;
  readonly appearance: string;
  readonly description: string;
  readonly x: number;
  readonly z: number;
}

/** Three mouths on the main map, in the outer wooded country away from every rare rock. */
export const MAIN_MINE_MOUTHS: readonly Spot[] = [
  [66, 68],
  [70, 68],
  [68, 64],
];

/** Three mouths of the second lost mine on South Ridge, far south past the track. */
export const RIDGE_MINE_MOUTHS: readonly Spot[] = [
  [74, 178],
  [78, 180],
  [72, 182],
];

const MAIN_MINE_CLUES: readonly MineClue[] = [
  {
    id: 'mine-main-hollow-1',
    name: 'Sunken shaft hollow',
    appearance: 'clue.mine-hollow',
    description:
      'A shallow grass-grown ring sunken into the slope, rimmed with mossed rubble. It looks less like a natural dip than an old filled shaft.',
    x: 58,
    z: 54,
  },
  {
    id: 'mine-main-hollow-2',
    name: 'Sunken shaft hollow',
    appearance: 'clue.mine-hollow',
    description:
      'A second sunken ring of earth and flat stones, lined up straight uphill from the lower hollow.',
    x: 61,
    z: 57.5,
  },
  {
    id: 'mine-main-hollow-3',
    name: 'Sunken shaft hollow',
    appearance: 'clue.mine-hollow',
    description:
      'A third sunken shaft hollow on the same straight line, pointing directly toward collapsed banks just uphill.',
    x: 64,
    z: 61,
  },
  {
    id: 'mine-main-spoil-1',
    name: 'Grassy spoil heap',
    appearance: 'clue.mine-spoil',
    description:
      'A low mound of angular, tool-broken stone half-covered in turf. Too even and too plentiful to be a natural scree.',
    x: 61.5,
    z: 67,
  },
  {
    id: 'mine-main-spoil-2',
    name: 'Grassy spoil heap',
    appearance: 'clue.mine-spoil',
    description:
      'An overgrown bank of smashed waste stone piled beside the hillside—the cast-offs of long, heavy digging.',
    x: 74.5,
    z: 66.5,
  },
  {
    id: 'mine-main-hammer',
    name: 'Worn stone hammer',
    appearance: 'clue.mine-hammer',
    description:
      'A heavy grooved cobble worn flat at both ends from pounding rock, left half-buried in moss years ago.',
    x: 69.5,
    z: 59.5,
  },
  {
    id: 'mine-main-antler',
    name: 'Broken antler pick',
    appearance: 'clue.mine-antler',
    description:
      'A weathered stag antler with its brow tine ground stubby from prying stone out of tight cracks.',
    x: 68,
    z: 72.5,
  },
];

const RIDGE_MINE_CLUES: readonly MineClue[] = [
  {
    id: 'mine-ridge-hollow-1',
    name: 'Sunken shaft hollow',
    appearance: 'clue.mine-hollow',
    description:
      'A sunken ring of turf and damp stone above the southern track, too round to be a windfall pit.',
    x: 74,
    z: 163,
  },
  {
    id: 'mine-ridge-hollow-2',
    name: 'Sunken shaft hollow',
    appearance: 'clue.mine-hollow',
    description:
      'A second sunken shaft hollow straight uphill from the first, with pale chipped stone showing through the grass.',
    x: 74,
    z: 168,
  },
  {
    id: 'mine-ridge-hollow-3',
    name: 'Sunken shaft hollow',
    appearance: 'clue.mine-hollow',
    description:
      'A third sunken hollow continuing the same line up the slope toward dark mounded banks ahead.',
    x: 74,
    z: 173,
  },
  {
    id: 'mine-ridge-spoil-1',
    name: 'Grassy spoil heap',
    appearance: 'clue.mine-spoil',
    description:
      'A wide turf-covered mound of sharp tool-broken rock dumped clear of the old workings.',
    x: 79.5,
    z: 174.5,
  },
  {
    id: 'mine-ridge-spoil-2',
    name: 'Grassy spoil heap',
    appearance: 'clue.mine-spoil',
    description:
      'Weathered broken stone heaped in a long barrow under grass and moss, far too regular for a rockslide.',
    x: 67.5,
    z: 179.5,
  },
  {
    id: 'mine-ridge-step',
    name: 'Cut bank step',
    appearance: 'clue.mine-step',
    description:
      'Three narrow steps cut square into the hillside rock, their edges rounded by rain and decades of moss.',
    x: 75.5,
    z: 173.5,
  },
  {
    id: 'mine-ridge-hammer',
    name: 'Worn stone hammer',
    appearance: 'clue.mine-hammer',
    description:
      'A heavy grooved pounding stone scarred from striking hard rock, abandoned where the old workers stood.',
    x: 77,
    z: 184.5,
  },
];

/** Install inspectable landscape clues for the main mine, and the second mine on South Ridge. */
export function installLostMineClues(
  world: WorldState,
  ridge: boolean,
  groundAt: (x: number, z: number) => SurfacePoint,
): void {
  const clues = ridge ? [...MAIN_MINE_CLUES, ...RIDGE_MINE_CLUES] : MAIN_MINE_CLUES;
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
