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
import type { SceneryInstance, SurfacePoint } from '@open-legend/spatial';
import { entitySet } from '../../entity-collection.js';
import { rootMembershipChanged } from '../../entity-index.js';
import { worldPlacement } from '../../spatial-state.js';
import type { Entity, WorldState } from '../../types.js';
import { GALLERY_FALL, GALLERY_FALL_APPEARANCE } from './natural-resources.js';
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

/** RCR10 / RCR-X4 experimental walkable gallery beside the main lost mine.
 * Uses flat ground at y = 0.1 (+0 LA138 surfaces), 4 stone blockers (side/back walls + roof slab),
 * 1 west-facing entrance passage, and 1 clearable solid rockfall dividing outer vestibule from
 * inner chamber.
 * docs/projects/resources-and-crafting-tech-design.md#going-underground-rcr-d12 */
export const TEST_GALLERY = {
  minX: 78,
  maxX: 88,
  minZ: 62,
  maxZ: 67,
  wallThickness: 0.6,
  headroom: 2.5,
  roofThickness: 0.8,
  rockfall: { x: 83, z: 64.5 },
  pillar: { x: 86, z: 64.5 },
} as const;

export function galleryReservations() {
  return [
    {
      minX: TEST_GALLERY.minX - 1.5,
      maxX: TEST_GALLERY.maxX + 1.5,
      minZ: TEST_GALLERY.minZ - 1.5,
      maxZ: TEST_GALLERY.maxZ + 1.5,
    },
  ];
}

export function installTestGallery(
  world: WorldState,
  groundAt: (x: number, z: number) => SurfacePoint,
): void {
  const {
    minX,
    maxX,
    minZ,
    maxZ,
    wallThickness: t,
    headroom,
    roofThickness,
    pillar,
  } = TEST_GALLERY;
  const floor = Math.min(groundAt(minX, minZ).y, groundAt(maxX, maxZ).y);
  const roofMinY = floor + headroom;
  const wallTop = roofMinY;
  const roofMaxY = roofMinY + roofThickness;
  world.map.spatial.blockers.push(
    {
      id: 'gallery:north-wall',
      material: 'stone',
      movement: true,
      sight: true,
      acousticTransmission: 0.04,
      bounds: {
        min: { x: minX, y: floor - 0.1, z: minZ },
        max: { x: maxX, y: wallTop, z: minZ + t },
      },
    },
    {
      id: 'gallery:south-wall',
      material: 'stone',
      movement: true,
      sight: true,
      acousticTransmission: 0.04,
      bounds: {
        min: { x: minX, y: floor - 0.1, z: maxZ - t },
        max: { x: maxX, y: wallTop, z: maxZ },
      },
    },
    {
      id: 'gallery:east-wall',
      material: 'stone',
      movement: true,
      sight: true,
      acousticTransmission: 0.04,
      bounds: {
        min: { x: maxX - t, y: floor - 0.1, z: minZ + t },
        max: { x: maxX, y: wallTop, z: maxZ - t },
      },
    },
    {
      id: 'gallery:roof',
      material: 'stone',
      movement: true,
      sight: true,
      acousticTransmission: 0.08,
      bounds: { min: { x: minX, y: roofMinY, z: minZ }, max: { x: maxX, y: roofMaxY, z: maxZ } },
    },
  );
  const midZ = (minZ + maxZ) / 2;
  (world.map.spatial.passages ??= []).push({
    id: 'gallery:mouth',
    mouths: [groundAt(minX - 0.2, midZ), groundAt(minX + 0.2, midZ)],
    width: maxZ - minZ - 2 * t,
    height: headroom,
  });
  world.map.spatial.revision++;

  const pillarPoint = groundAt(pillar.x, pillar.z);
  const relic: Entity = {
    id: 'gallery-inner-pillar',
    name: 'Squared roof pillar',
    appearance: 'clue.mine-pillar',
    description:
      'A squared stone pillar left standing to bear the roof of this old gallery. Faint pick-marks line the corner, and a narrow dark streak runs across the stone behind it.',
    kind: 'resource',
    spatial: baseSpatial('object'),
    placement: worldPlacement(pillarPoint, pillarPoint.surfaceId),
  };
  entitySet(world.entities, relic.id, relic);
  rootMembershipChanged(world, relic.id);
}

export function galleryScenery(
  seed: number,
  heightAt: (x: number, z: number) => number,
): SceneryInstance[] {
  const { x, z } = TEST_GALLERY.rockfall;
  return [
    {
      id: 'scenery-gallery-fall',
      appearance: GALLERY_FALL_APPEARANCE,
      position: { x, y: Math.round(heightAt(x, z) * 1000) / 1000, z },
      width: GALLERY_FALL.width,
      height: GALLERY_FALL.height,
      seed: seed + 907,
      castShadows: true,
    },
  ];
}
