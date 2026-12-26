import { baseAnimalResponse } from './animal-response-profile.js';
import { entityGet, entitySet, entityValues } from '../../entity-collection.js';
import { BASE_RESOURCE_GATHERING_SECONDS } from './resources.js';
import { baseSpatial } from './spatial-definitions.js';
import { crowdsDeposit, MAIN_DEPOSITS, placeDeposits } from './deposits.js';
import { galleryScenery } from './lost-mines.js';
import { MAIN_CORE, plantRidge } from './ridge.js';
import {
  surfaceContains,
  surfaceHeight,
  type SceneryInstance,
  type SpatialLayout,
  type Terrain,
} from '@open-legend/spatial';
import { worldPlacement } from '../../spatial-state.js';
import { nativeActor } from './bodies.js';
import type { Entity, WorldState } from '../../types.js';
import { BASE_BIRD_REFUGES, BASE_BIRD_REFUGE_CLEARANCE } from './flight-profile.js';

/** Authored new-world composition; no live save is reseeded. */
export const STARTER_EXTENT = { width: 62, depth: 54 } as const;
export const TERRITORIAL_STAG_ID = 'territorial-stag';
/** Shared authored sites keep seeded terrain clear beneath the installed encounter. */
export const FIRST_THREAT_LOCATIONS = {
  home: [32, 28],
  refuge: [38, 31],
  cache: [36.8, 26],
  tracks: [28, 24],
  brush: [30, 24],
  screen: [29.5, 28],
} as const;
const firstThreatLocations = Object.values(FIRST_THREAT_LOCATIONS);
const birdRefuges = Object.values(BASE_BIRD_REFUGES);
/** The solo opening uses this centre, with at least a metre beyond its outer supplies
 * kept clear so seeded rock cells cannot occupy their immediate work stances. */
export const BASE_SOLO_CLEARING = { x: 13, z: 28, halfWidth: 4, halfDepth: 4 } as const;
const inSoloClearing = (x: number, z: number): boolean =>
  Math.abs(x - BASE_SOLO_CLEARING.x) <= BASE_SOLO_CLEARING.halfWidth &&
  Math.abs(z - BASE_SOLO_CLEARING.z) <= BASE_SOLO_CLEARING.halfDepth;
const WOODLAND_ANIMALS: Array<['hare' | 'deer' | 'wolf' | 'bear', number, number]> = [
  ['hare', 30, 19],
  ['hare', 27, 33],
  ['hare', 17, 36],
  ['hare', 46, 17],
  ['hare', 40, 43],
  ['deer', 35, 19],
  ['deer', 26, 37],
  ['deer', 43, 31],
  ['deer', 22, 45],
  ['deer', 51, 25],
  ['wolf', 48, 39],
  ['wolf', 51, 41],
  ['wolf', 54, 35],
  ['bear', 53, 47],
  ['bear', 37, 47],
];
const WOODLAND_PATCHES: Array<[string, string, number, number, number, number]> = [
  ['berries', 'Berry thicket', 28, 29, 24, BASE_RESOURCE_GATHERING_SECONDS.berries],
  ['berries', 'Berry bush', 37, 17, 18, BASE_RESOURCE_GATHERING_SECONDS.berries],
  ['berries', 'Berry thicket', 19, 35, 28, BASE_RESOURCE_GATHERING_SECONDS.berries],
  ['berries', 'Berry bush', 44, 44, 22, BASE_RESOURCE_GATHERING_SECONDS.berries],
  ['wood', 'Fallen branches', 33, 31, 40, BASE_RESOURCE_GATHERING_SECONDS.wood],
  ['wood', 'Fallen branches', 49, 20, 32, BASE_RESOURCE_GATHERING_SECONDS.wood],
  ['wood', 'Fallen branches', 24, 46, 34, BASE_RESOURCE_GATHERING_SECONDS.wood],
  ['stone', 'Loose stones', 38, 25, 36, BASE_RESOURCE_GATHERING_SECONDS.stone],
  ['stone', 'Loose stones', 51, 45, 42, BASE_RESOURCE_GATHERING_SECONDS.stone],
  ['raw_fiber', 'Dry grass fibers', 30, 23, 36, BASE_RESOURCE_GATHERING_SECONDS.raw_fiber],
  ['raw_fiber', 'Dry grass fibers', 46, 35, 30, BASE_RESOURCE_GATHERING_SECONDS.raw_fiber],
  ['raw_fiber', 'River reeds', 10, 40, 42, BASE_RESOURCE_GATHERING_SECONDS.raw_fiber],
];
/** Share of perimeter-woodland grid points left without a tree, so the stand has room
 * between trees instead of reading as one dense mass.
 * docs/limits/base-world.md#bw13--starting-wilderness */
const WOODLAND_GAP_SHARE = 0.3;
const noise = (seed: number, x: number, z: number): number => {
  let n =
    Math.imul(seed ^ Math.imul(x + 317, 374761393), 668265263) ^ Math.imul(z + 911, 1274126177);
  n = Math.imul(n ^ (n >>> 13), 1274126177);
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
};
export interface StartingGroundReservation {
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
}
export function starterTiles(
  seed: number,
  width: number,
  depth: number,
  reservations: readonly StartingGroundReservation[] = [],
): Terrain[][] {
  const tiles: Terrain[][] = [];
  for (let z = 0; z < depth; z++) {
    const river = z <= 23 ? 2 : 2 + (z - 23) * 0.24 + Math.sin((z - 23) * 0.28) * 1.5;
    tiles.push(
      Array.from({ length: width }, (_, x) => {
        if (z >= 11 && z <= 12 && x <= 4) return x === 1 || x === 2 ? 'wading' : 'grass';
        if (x < river + 0.6) return 'water';
        if (x < river + 1.6) return 'sand';
        return 'grass';
      }),
    );
  }
  // Keep the camp's established rock formations; more lie in the outer meadows.
  const formations = [
    [17, 6],
    [17, 7],
    [17, 8],
    [18, 8],
    [7, 18],
    [8, 18],
    [21, 17],
    [22, 17],
    [34, 15],
    [35, 15],
    [35, 16],
    [41, 23],
    [42, 23],
    [43, 23],
    [48, 33],
    [49, 33],
    [29, 38],
    [30, 38],
    [30, 39],
    [19, 43],
    [20, 43],
    [53, 46],
    [54, 46],
    [54, 47],
  ];
  for (const [x, z] of formations) if (tiles[z!]?.[x!] !== undefined) tiles[z!]![x!] = 'rock';
  // Stable speckling selects appearance variants without consuming the world's action randomness.
  for (let z = 25; z < depth - 4; z++)
    for (let x = 12; x < width - 4; x++)
      if (
        tiles[z]![x] === 'grass' &&
        !inSoloClearing(x, z) &&
        !reservations.some(
          (r) => x + 0.5 >= r.minX && x - 0.5 <= r.maxX && z + 0.5 >= r.minZ && z - 0.5 <= r.maxZ,
        ) &&
        noise(seed + 29, x, z) < 0.009 &&
        !WOODLAND_ANIMALS.some(([, ax, az]) => Math.hypot(x - ax, z - az) < 1.5) &&
        !WOODLAND_PATCHES.some(([, , px, pz]) => Math.hypot(x - px, z - pz) < 1.5) &&
        !birdRefuges.some(
          (perch) => Math.hypot(x - perch.x, z - perch.z) < BASE_BIRD_REFUGE_CLEARANCE,
        ) &&
        !firstThreatLocations.some(([px, pz]) => Math.hypot(x - px, z - pz) < 1.5)
      )
        tiles[z]![x] = 'rock';
  // The road curves round the north of the woods. A shallow channel across
  // the low ground has dry ends, so a short crossing can be worth the risk.
  for (let z = 8; z < Math.min(25, depth); z++) {
    for (let x = 14; x < Math.min(46, width); x++) {
      if (
        tiles[z]![x] !== 'grass' ||
        inSoloClearing(x, z) ||
        reservations.some(
          (r) => x + 0.5 >= r.minX && x - 0.5 <= r.maxX && z + 0.5 >= r.minZ && z - 0.5 <= r.maxZ,
        )
      )
        continue;
      const road = Math.round(13 + Math.max(0, 4 - Math.abs(x - 27) * 0.45));
      if (z === road || z === road + 1) tiles[z]![x] = 'road';
      else if (x === 17 && z >= 14 && z <= 21) tiles[z]![x] = 'wading';
      else if (x >= 16 && x <= 18 && z >= 15 && z <= 20) tiles[z]![x] = 'mud';
      else if (x >= 26 && x <= 41 && z > road + 1) tiles[z]![x] = 'woodland';
    }
  }
  return tiles;
}
export function starterGroundAt(layout: SpatialLayout, x: number, z: number) {
  const surface = layout.surfaces.find(
    (s) => s.material === 'ground' && surfaceContains(s, { x, z }),
  );
  if (!surface) throw new Error('Starting content needs supported ground.');
  return { x, y: surfaceHeight(surface, x, z), z, surfaceId: surface.id };
}
const mm = (n: number) => Math.round(n * 1000) / 1000;
export function starterScenery(
  seed: number,
  width: number,
  depth: number,
  tiles: Terrain[][],
  layout: SpatialLayout,
): SceneryInstance[] {
  const result: SceneryInstance[] = [];
  const ground = (x: number, z: number) =>
    starterGroundAt(
      layout,
      Math.max(0, Math.min(width - 1, x)),
      Math.max(0, Math.min(depth - 1, z)),
    ).y;
  const add = (
    appearance: string,
    x: number,
    z: number,
    w: number,
    h: number,
    castShadows: boolean,
    variant: number,
  ) => {
    const rx = mm(x),
      rz = mm(z);
    result.push({
      id: `scenery-${result.length}`,
      appearance,
      seed: seed + variant * 19,
      position: { x: rx, y: mm(ground(rx, rz)), z: rz },
      width: mm(w),
      height: mm(h),
      castShadows,
    });
  };
  for (let row = 0, z = -6; z < depth + 6; row++, z += 3.1)
    for (let col = 0, x = -6; x < width + 6; col++, x += 3.1) {
      const n = noise(seed, col, row),
        px = x + (n - 0.5) * 1.8,
        pz = z + (noise(seed + 3, col, row) - 0.5) * 1.8;
      const edge = Math.min(px, pz, width - 1 - px, depth - 1 - pz);
      const perimeter = 6 + Math.sin(px * 0.25) * 2 + Math.cos(pz * 0.31) * 1.8;
      const outside = px < 0 || pz < 0 || px > width - 1 || pz > depth - 1;
      const ground = tiles[Math.round(pz)]?.[Math.round(px)];
      if (!outside && ground !== 'grass' && ground !== 'woodland') continue;
      if (inSoloClearing(px, pz)) continue;
      if (
        birdRefuges.some(
          (perch) => Math.hypot(px - perch.x, pz - perch.z) < BASE_BIRD_REFUGE_CLEARANCE,
        )
      )
        continue;
      // The original camp and lookout keep their working space, flight corridor and sightlines.
      if (Math.hypot(px - 11, pz - 12) < 5.5 || (px > 17 && px < 26 && pz > 3 && pz < 14)) continue;
      if (edge > perimeter && (n > 0.075 || (px < 27 && pz < 23))) continue;
      if (edge <= perimeter && noise(seed + 41, col, row) < WOODLAND_GAP_SHARE) continue;
      const shape = noise(seed + 7, col, row),
        h = shape < 0.35 ? 6.2 + n * 3.2 : 4.5 + n * 3.5;
      add(
        shape < 0.35 ? 'tree-conifer' : shape < 0.65 ? 'tree-birch' : 'tree-broadleaf',
        px,
        pz,
        h * (shape < 0.35 ? 0.52 : 0.8),
        h,
        true,
        Math.floor(n * 4),
      );
    }
  // Subordinate ground detail is batched by appearance, not one scene node per blade.
  for (let i = 0; i < 1000; i++) {
    const x = noise(seed + 11, i, 1) * (width - 1),
      z = noise(seed + 13, i, 2) * (depth - 1);
    if (tiles[Math.round(z)]?.[Math.round(x)] !== 'grass') continue;
    const h = 0.16 + noise(seed + 17, i, 3) * 0.28;
    add('meadow-grass', x, z, h * 1.5, h, false, 0);
  }
  for (let i = 0; i < 50; i++) {
    const x = 8 + noise(seed + 23, i, 1) * (width - 12),
      z = 3 + noise(seed + 31, i, 2) * (depth - 7);
    if (
      tiles[Math.round(z)]?.[Math.round(x)] !== 'grass' ||
      Math.hypot(x - 11, z - 12) < 4 ||
      inSoloClearing(x, z)
    )
      continue;
    const h = 0.45 + noise(seed + 37, i, 3) * 0.6;
    add('woodland-shrub', x, z, h * 1.6, h, false, i % 3);
  }
  return result;
}

// The ford and lookout have distinct silhouettes. The Watchpost's trees frame
// its rear and leave the exposed front and side openings readable from afar.
const MAIN_LANDMARK_ART = [
  { id: 'ford-tree', art: 'bank-broadleaf', x: 7.7, z: 3.6, h: 4.4, ratio: 0.93 },
  { id: 'ford-slab', art: 'bank-boulder', x: 5.2, z: 8.2, h: 0.43, ratio: 1.82 },
  { id: 'ford-shade-fern', art: 'shade-fern', x: 5.55, z: 6.6, h: 0.4, ratio: 2.31 },
  { id: 'ford-downstream-stone', art: 'bank-boulder', x: 6.3, z: 20.1, h: 0.46, ratio: 1.82 },
  { id: 'riverbank-tree', art: 'bank-broadleaf', x: 7.7, z: 25.5, h: 2.3, ratio: 0.93 },
  { id: 'riverbank-fern', art: 'shade-fern', x: 6.8, z: 23.2, h: 0.36, ratio: 2.31 },
  { id: 'lookout-west', art: 'bank-broadleaf', x: 13.4, z: 1.9, h: 5.2, ratio: 0.93 },
  { id: 'lookout-east', art: 'bank-broadleaf', x: 29.3, z: 6.2, h: 5.6, ratio: 0.93 },
  { id: 'lookout-footstone', art: 'bank-boulder', x: 15.25, z: 7.9, h: 0.49, ratio: 1.82 },
  { id: 'lookout-fern', art: 'shade-fern', x: 30.8, z: 7.6, h: 0.37, ratio: 2.31 },
  { id: 'watchpost-west', art: 'bank-broadleaf', x: 92.5, z: 30.4, h: 5.8, ratio: 0.93 },
  { id: 'watchpost-east', art: 'bank-broadleaf', x: 118.5, z: 35.2, h: 4.6, ratio: 0.93 },
  { id: 'watchpost-fern', art: 'shade-fern', x: 93.3, z: 35.2, h: 0.38, ratio: 2.31 },
] as const;

// Stagger the opposite bank's skyline on the existing decorative border.
const WEST_BANK_TREES = [
  ['north-canopy', -9.7, 2.5, 4.4],
  ['north-sapling', -6.7, 5.9, 2.8],
  ['ford-north-canopy', -9.55, 8.8, 5.05],
  ['ford-back-canopy', -10.05, 12.4, 4.25],
  ['south-sapling', -7.4, 16.4, 3.7],
  ['south-canopy', -9.45, 19.5, 5.3],
  ['bend-sapling', -7.05, 24, 3.3],
  ['bend-canopy', -10.25, 25.2, 3.9],
] as const;

// A high broken shoulder upstream and a smaller spur below the crossing.
// Width and height vary independently so the same scan can form a low shelf.
const WEST_BANK_ROCKS = [
  [-8.8, 4.8, 4.9, 3.1],
  [-8.2, 7.4, 3.5, 2.2],
  [-6.0, 4.7, 3.7, 1.1],
  [-5.4, 6.9, 2.4, 1.4],
  [-4.6, 8.1, 1.5, 0.7],
  [-3.1, 7.6, 1.9, 0.53],
  [-8.1, 15.8, 3.9, 1.3],
  [-6.8, 17.9, 3.4, 1.85],
  [-5.3, 15.6, 2.8, 0.95],
  [-4.3, 17.1, 1.6, 0.78],
  [-2.8, 15.3, 1.3, 0.41],
] as const;

// Small pockets split by open shoreline, the working clearing and the road.
const MAIN_UNDERSTORY = [
  ['upper-ford-fern', 'shade-fern', 6.4, 5.45, 0.55],
  ['upper-ford-fronds', 'shade-fern', 5.25, 7.65, 0.43],
  ['upper-ford-shrub', 'woodland-shrub', 6.7, 4.35, 0.64],
  ['lower-ford-fern', 'shade-fern', 4.85, 17.85, 0.47],
  ['lower-ford-fronds', 'shade-fern', 5.35, 19.25, 0.54],
  ['lower-ford-shrub', 'woodland-shrub', 5.75, 18.4, 0.57],
  ['lower-bank-stone', 'bank-boulder', 4.9, 20.65, 0.34],
  ['lower-bank-fern', 'shade-fern', 5.25, 21.15, 0.5],
  ['lower-bank-fronds', 'shade-fern', 6.3, 21.9, 0.36],
  ['bend-bank-fronds', 'shade-fern', 7.2, 24.4, 0.53],
  ['bend-bank-shrub', 'woodland-shrub', 8.85, 25.15, 0.64],
  ['lookout-rock-fern', 'shade-fern', 14.25, 7, 0.53],
  ['lookout-rock-fronds', 'shade-fern', 15.1, 6.6, 0.42],
  ['lookout-rock-shrub', 'woodland-shrub', 15.6, 5.8, 0.55],
  ['lookout-east-fronds', 'shade-fern', 29.45, 8.05, 0.58],
  ['lookout-east-fern', 'shade-fern', 30.1, 9.2, 0.43],
  ['lookout-east-shrub', 'woodland-shrub', 31.6, 9.8, 0.68],
  ['lookout-trail-fern', 'shade-fern', 21.05, 9.65, 0.49],
  ['roadside-fern', 'shade-fern', 21.65, 24.4, 0.52],
  ['roadside-fronds', 'shade-fern', 22.6, 24.65, 0.44],
  ['roadside-stone', 'bank-boulder', 23.45, 24.95, 0.35],
  ['lower-rise-fern', 'shade-fern', 38.2, 29.3, 0.51],
  ['lower-rise-fronds', 'shade-fern', 39.1, 29.05, 0.65],
  ['lower-rise-shrub', 'woodland-shrub', 39.75, 30.35, 0.59],
  ['lower-rise-stone', 'bank-boulder', 38.55, 30.45, 0.41],
] as const;
const UNDERSTORY_WIDTH = { 'shade-fern': 2.31, 'woodland-shrub': 1.6, 'bank-boulder': 1.82 };
// These drifts trace the shoulders of the road, the rise and the Watchpost
// approaches. Their long axes follow the terrain, leaving open ground between them.
const MAIN_MEADOW_DRIFTS = [
  [23.5, 12.7, 0.25, 'shade-fern'],
  [28.5, 13.8, -0.1, 'shade-fern'],
  [34.3, 12.1, -0.5, 'bank-boulder'],
  [40.2, 17.2, -0.3, 'bank-boulder'],
  [42.2, 21.3, 0.1, 'shade-fern'],
  [34.9, 30.4, 0.8, 'shade-fern'],
  [35.7, 34.9, 1.25, 'bank-boulder'],
  [39.3, 37.2, 1.4, 'shade-fern'],
  [45.2, 37.1, 0.2, 'bank-boulder'],
  [47.4, 40.5, -0.65, 'shade-fern'],
  [45.3, 44.4, 0.05, 'shade-fern'],
  [50.8, 45.3, 1.55, 'bank-boulder'],
  [38.3, 50.4, 0.85, 'woodland-shrub'],
  [49.6, 52.5, 1.4, 'shade-fern'],
  [47.0, 57.3, 0.2, 'bank-boulder'],
  [96.8, 20.4, -0.4, 'shade-fern'],
  [110.9, 26.7, 0.95, 'bank-boulder'],
  [110.0, 36.9, 0.35, 'woodland-shrub'],
  [117.9, 45.6, 1.2, 'bank-boulder'],
  [114.2, 54.7, 0.75, 'woodland-shrub'],
  [119.1, 59.5, -1.1, 'shade-fern'],
] as const;

// Broad-canopy scans give a second silhouette to the thin woodland margins,
// with a few paired recruits in the wetter southwest. They supply no query wood.
const MAIN_MARGIN_SAPLINGS = [
  [34.9, 33.4, 0.29],
  [48.7, 38.4, 0.84],
  [53.2, 43.4, 0.36],
  [61.1, 60.8, 0.65],
  [111.9, 45.8, 0.69],
  [116.0, 51.4, 0.24],
  [109.4, 67.4, 0.93],
  [103.8, 90.7, 0.78],
  [108.5, 95.3, 0.45],
  [68.0, 86.4, 0.56],
  [22.8, 64.6, 0.59],
  [28.5, 73.1, 0.87],
  [32.2, 76.2, 0.17],
] as const;

// Exposed authored objects with a visible working stance and no terrain reservation.
const MAIN_CLEARING_APPROACHES = [
  'branches',
  'stones',
  'reeds',
  'reeds-east',
  'berries-west',
  'berries-east',
  'sling-practice-target',
  'riverside-workshop',
] as const;

// Blend between nearby noise samples so open ground and stands have soft edges.
function patchNoise(seed: number, x: number, z: number, span: number): number {
  const ix = Math.floor(x / span),
    iz = Math.floor(z / span);
  const dx = x / span - ix,
    dz = z / span - iz;
  const north = noise(seed, ix, iz) * (1 - dx) + noise(seed, ix + 1, iz) * dx;
  const south = noise(seed, ix, iz + 1) * (1 - dx) + noise(seed, ix + 1, iz + 1) * dx;
  return north * (1 - dz) + south * dz;
}

/** Dress the full installed Main scene once at creation. Reuses its seeded feet,
 * terrain reservations and actual opening geometry without granting physical effects. */
export function composeMainScenery(
  world: WorldState,
  reservations: readonly StartingGroundReservation[],
  plots: readonly StartingGroundReservation[],
  ridge: boolean,
): SceneryInstance[] {
  const { seed, map } = world;
  const { width, depth } = MAIN_CORE;
  const { spatial: layout } = map;
  // Keep the approved density and candidate ranking independent of transport limits.
  const mainPlantings = 4096;
  const tiles = ridge ? map.tiles.slice(0, depth).map((row) => row.slice(0, width)) : map.tiles;
  // Reuse the terrain grid to amortize clearance for all the art candidates.
  const groundMask = 1;
  const dressingMask = 2;
  // Fallen stone can tuck into an outcrop, keeping the other exclusions.
  const outcropMask = 4;
  const shadeMask = 8;
  const blocked = tiles.map((row) =>
    Uint8Array.from(row, (tile) =>
      tile === 'grass' || tile === 'woodland' ? 0 : tile === 'rock' ? outcropMask : groundMask,
    ),
  );
  const reserve = ({ minX, maxX, minZ, maxZ }: StartingGroundReservation, mask = groundMask) => {
    const from = Math.max(0, Math.round(minX)),
      to = Math.min(width - 1, Math.round(maxX));
    for (let z = Math.max(0, Math.round(minZ)); z <= Math.min(depth - 1, Math.round(maxZ)); z++) {
      const row = blocked[z]!;
      for (let x = from; x <= to; x++) row[x] = row[x]! | mask;
    }
  };
  for (const reservation of reservations) reserve(reservation);
  reserve({ minX: 0, maxX: 6, minZ: 9.5, maxZ: 12.5 });
  reserve({ minX: 8, maxX: 16, minZ: 9.5, maxZ: 22.5 });
  // Keep gaps where the lower meadow meets the two main approaches up the rise.
  reserve({ minX: 30.5, maxX: 33, minZ: 26.5, maxZ: 30.5 });
  reserve({ minX: 38.5, maxX: 41.5, minZ: 42.5, maxZ: 45.5 });
  for (const id of MAIN_CLEARING_APPROACHES) {
    const entity = entityGet(world.entities, id);
    if (entity?.placement?.mode !== 'world') continue;
    const { x, z } = entity.placement.position;
    const buffer = entity.spatial.body.radius + 0.9;
    reserve({ minX: x - buffer, maxX: x + buffer, minZ: z - buffer, maxZ: z + buffer });
  }
  for (const surface of layout.surfaces) if (surface.material !== 'ground') reserve(surface);
  for (const {
    mouths: [a, b],
    width,
  } of layout.passages ?? []) {
    // Respect each installed opening's approach, including both Watchpost gaps.
    const dx = (a.x - b.x) * 6,
      dz = (a.z - b.z) * 6,
      halfWidth = width / 2 + 0.7;
    reserve({
      minX: Math.min(a.x + dx, b.x - dx) - halfWidth,
      maxX: Math.max(a.x + dx, b.x - dx) + halfWidth,
      minZ: Math.min(a.z + dz, b.z - dz) - halfWidth,
      maxZ: Math.max(a.z + dz, b.z - dz) + halfWidth,
    });
  }
  // Clear planted feet from installed bodies and plots, while preserving the
  // separate clearance rules for existing query trunks.
  for (const plot of plots) reserve(plot, dressingMask);
  for (const entity of entityValues(world.entities)) {
    if (entity.placement?.mode !== 'world') continue;
    const { x, z } = entity.placement.position;
    const gap = entity.spatial.body.radius + 0.4;
    reserve({ minX: x - gap, maxX: x + gap, minZ: z - gap, maxZ: z + gap }, dressingMask);
  }
  const flightLegs = Object.values(world.flightRoutes).flatMap(({ points }) =>
    points.slice(1).map(({ position }, i) => ({ from: points[i]!.position, to: position })),
  );
  const slopes = layout.surfaces.filter(
    (surface) => surface.material === 'ground' && Math.hypot(surface.slopeX, surface.slopeZ) > 0.05,
  );
  const bank = tiles.map((row) => row.findIndex((tile) => tile !== 'water' && tile !== 'sand'));
  const result: SceneryInstance[] = [];
  let deposits: readonly SceneryInstance[] = [];
  const fits = (
    x: number,
    z: number,
    widthMetres: number,
    heightMetres: number,
    mask = groundMask | dressingMask | outcropMask,
  ) => {
    // Width controls both horizontal axes of the art before its seeded yaw.
    const reach = widthMetres * Math.SQRT1_2;
    const minX = Math.max(0, Math.round(x - reach)),
      maxX = Math.min(width - 1, Math.round(x + reach));
    const minZ = Math.max(0, Math.round(z - reach)),
      maxZ = Math.min(depth - 1, Math.round(z + reach));
    for (let row = minZ; row <= maxZ; row++)
      for (let col = minX; col <= maxX; col++) if (blocked[row]![col]! & mask) return false;
    if (heightMetres < 2) return true;
    return !flightLegs.some(({ from, to }) => {
      const dx = to.x - from.x,
        dz = to.z - from.z;
      const t = Math.max(
        0,
        Math.min(1, ((x - from.x) * dx + (z - from.z) * dz) / (dx * dx + dz * dz || 1)),
      );
      return (
        Math.hypot(x - from.x - t * dx, z - from.z - t * dz) < reach + BASE_BIRD_REFUGE_CLEARANCE
      );
    });
  };
  const add = (
    id: string,
    appearance: string,
    x: number,
    z: number,
    w: number,
    h: number,
    variant: number,
    castShadows = false,
    allowOutcrop = false,
  ) => {
    const reach = w * Math.SQRT1_2;
    // Stay on the decorative border. Leave the whole shoulder camera corridor
    // open at the landing, including crowns that overhang it from either side.
    if (x < 0) {
      const nearLanding = z - reach < 13.5 && z + reach > 9.5;
      if (x - reach < -13 || x + reach > (nearLanding ? -4.7 : -0.5)) return;
    }
    if (
      result.length >= mainPlantings ||
      z < 0 ||
      x > width - 1 ||
      z > depth - 1 ||
      !fits(x, z, w, h, allowOutcrop ? groundMask | dressingMask : undefined)
    )
      return;
    // Unreal extends the west border at the height of the clamped terrain edge.
    const rx = mm(x),
      rz = mm(z);
    const { y } = starterGroundAt(layout, Math.max(0, rx), rz);
    const instance = {
      id,
      appearance,
      position: { x: rx, y: mm(y), z: rz },
      width: mm(w),
      height: mm(h),
      seed: seed + variant * 19,
      castShadows,
    };
    if (crowdsDeposit(instance, deposits)) return;
    result.push(instance);
    return instance;
  };
  for (const { id, art, x, z, h, ratio } of MAIN_LANDMARK_ART)
    add(`scenery-${id}`, art, x, z, h * ratio, h, 0, art !== 'shade-fern');
  const worldLandmarks = result.filter(({ height }) => height >= 2);
  for (const [id, x, z, h] of WEST_BANK_TREES)
    add(`scenery-west-bank-${id}`, 'bank-broadleaf', x, z, h * 0.93, h, 0, true);
  for (const [i, [x, z, w, h]] of WEST_BANK_ROCKS.entries())
    add(`scenery-west-ledge-${i}`, 'bank-boulder', x, z, w, h, i, true);
  for (const [id, art, x, z, h] of MAIN_UNDERSTORY)
    add(`scenery-${id}`, art, x, z, h * UNDERSTORY_WIDTH[art], h, 0, art === 'bank-boulder');
  // After the hand-placed scenery, so that a clash is reported and not quietly dropped.
  deposits = placeDeposits(MAIN_DEPOSITS, {
    id: 'scenery',
    seed,
    clear: (x, z, reach) => fits(x, z, reach * Math.SQRT2, 0),
    heightAt: (x, z) => starterGroundAt(layout, x, z).y,
    scenery: [...result, ...(layout.scenery ?? [])],
  });
  result.push(...deposits);
  result.push(...galleryScenery(seed, (x, z) => starterGroundAt(layout, x, z).y));
  for (const [index, original] of (layout.scenery ?? []).entries()) {
    if (result.length >= mainPlantings) break;
    if (crowdsDeposit(original, deposits)) continue;
    const {
      id,
      appearance,
      position: { x, z },
      width: w,
      height: h,
    } = original;
    const edge = Math.min(x, z, width - 1 - x, depth - 1 - z);
    const damp = edge >= 0 && x - bank[Math.round(z)]! < 6;
    const detail = noise(seed + 53, index, 1);

    if (appearance === 'meadow-grass') continue;
    const stand = patchNoise(seed + 47, x, z, 12);
    if (appearance === 'woodland-shrub') {
      if (stand > 0.57 && fits(x, z, w, h)) result.push(original);
      continue;
    }
    // The west landing is the map edge. A trunk just outside the map
    // pushed the shoulder camera into the character at the waterline.
    // Keep the return camera and the ford clear of low branches too.
    const crown = w * 0.5;
    if (x < 4 && x + crown > -2.5 && z - crown < 13.5 && z + crown > 9.5) continue;
    // Keep the existing trunks, sizes and query meshes. Thin only where
    // they would obstruct a reserved approach or overlap a feature tree.
    if (
      edge >= 0 &&
      (!fits(x, z, 0.55, h, groundMask | outcropMask) ||
        // For plots keep the entire rotated crown clear, even on the uphill side.
        plots.some(
          (plot) =>
            Math.hypot(
              Math.max(0, plot.minX - x, x - plot.maxX),
              Math.max(0, plot.minZ - z, z - plot.maxZ),
            ) <=
            w * Math.SQRT1_2,
        ) ||
        worldLandmarks.some(
          ({ position: p, width }) => Math.hypot(x - p.x, z - p.z) < (width + w) * 0.31,
        ))
    )
      continue;
    result.push(original);
    if (edge > 2 && (stand > 0.55 || damp) && detail > 0.35) {
      // Break the line of trunks with an asymmetric skirt.
      const angle = noise(seed + 67, index, 2) * 2 * Math.PI;
      const shrub = 0.48 + 0.95 * stand * detail;
      add(
        `${id}-skirt`,
        'woodland-shrub',
        x + 1.2 * Math.cos(angle),
        z + 1.2 * Math.sin(angle),
        1.6 * shrub,
        shrub,
        index % 4,
      );
    }
    if (
      edge > 2.5 &&
      detail < 0.64 &&
      (damp ||
        stand > 0.57 ||
        slopes.some((surface) => surfaceContains(surface, original.position)))
    ) {
      // Leaf litter and damp shade get occasional ferns just under the crown.
      const angle = noise(seed + 61, index, 1) * 2 * Math.PI;
      const fernHeight = 0.3 + detail * 0.48;
      add(
        `${id}-fern`,
        'shade-fern',
        x + Math.cos(angle) * 1.5,
        z + Math.sin(angle) * 1.5,
        fernHeight * 2.31,
        fernHeight,
        index % 4,
      );
    }
  }
  const canopy = result.filter(
    ({ appearance }) => appearance.startsWith('tree-') || appearance === 'bank-broadleaf',
  );
  // Scatter taller decorative saplings at the edge of existing stands, leaving
  // their query trunks and the clear band along the walking boundary alone.
  const addSapling = (id: string, x: number, z: number, size: number) => {
    if (canopy.some(({ position }) => Math.hypot(x - position.x, z - position.z) < 3.6)) return;
    const height = 2.5 + size * 2.2;
    const sapling = add(
      id,
      'bank-broadleaf',
      x,
      z,
      height * (0.66 + size * 0.19),
      height,
      Math.floor(size * 16),
      true,
    );
    if (sapling) canopy.push(sapling);
  };
  for (const [i, [x, z, size]] of MAIN_MARGIN_SAPLINGS.entries())
    addSapling(`scenery-margin-sapling-${i}`, x, z, size);

  const addGrassDrift = (
    id: string,
    x: number,
    z: number,
    angle: number,
    count: number,
    heightScale: number,
  ) => {
    const alongX = Math.cos(angle);
    const alongZ = Math.sin(angle);
    for (let i = 0; i < count; i++) {
      const shape = noise(seed + 115 + i, Math.round(x * 10), Math.round(z * 10));
      const offset = (i - (count - 1) / 2) * 0.85;
      const cross = (shape - 0.5) * 1.45;
      const height = (0.23 + shape * 0.31) * heightScale;
      add(
        `${id}-grass-${i}`,
        'meadow-clump',
        x + alongX * offset - alongZ * cross,
        z + alongZ * offset + alongX * cross,
        height * (2.6 + 0.6 * shape),
        height,
        i,
      );
    }
  };
  for (const [i, [x, z, angle, art]] of MAIN_MEADOW_DRIFTS.entries()) {
    const id = `scenery-approach-${i}`;
    addGrassDrift(id, x, z, angle, 9, 1.2);
    for (let j = 0; j < 3; j++) {
      const detail = noise(seed + 121, i, j);
      const offset = (j - 1) * 1.4;
      const height = 0.41 + detail * (art === 'woodland-shrub' ? 0.85 : 0.35);
      add(
        `${id}-skirt-${j}`,
        art,
        x + Math.cos(angle) * offset + Math.sin(angle) * detail,
        z + Math.sin(angle) * offset - Math.cos(angle) * detail,
        height * UNDERSTORY_WIDTH[art],
        height,
        i + j,
        art === 'bank-boulder',
      );
    }
  }

  // Keep stone, fern and sapling accents on the shoulders of the rise and
  // in the damp hollows. The meadow cover is placed separately below.
  for (let row = 0; row * 4 < depth - 1; row++) {
    for (let col = 0; col * 4 < width - 1; col++) {
      const x = 1 + col * 4 + noise(seed + 111, col, row) * 3;
      const z = 1 + row * 4 + noise(seed + 112, col, row) * 3;
      const inland = bank[Math.round(z)];
      if (inland === undefined || x < inland + 1.8 || x >= width - 1 || z >= depth - 1) continue;
      const slope = slopes.some((surface) => surfaceContains(surface, { x, z }));
      const damp = x < inland + 11;
      const stand = patchNoise(seed + 47, x, z, 12);
      const density = patchNoise(seed + 113, x, z, 9) + (slope ? 0.18 : 0) + (damp ? 0.07 : 0);
      if (density < 0.39) continue;
      const id = `scenery-meadow-${row}-${col}`;
      const angle = noise(seed + 114, col, row) * 2 * Math.PI;
      const accent = noise(seed + 116, col, row);
      if ((damp || stand > 0.52) && density > 0.52 && accent > 0.38) {
        const art = accent > 0.78 && !damp ? 'woodland-shrub' : 'shade-fern';
        const height = 0.5 + accent * (art === 'shade-fern' ? 0.34 : 0.85);
        add(
          `${id}-edge`,
          art,
          x - Math.sin(angle) * 1.05,
          z + Math.cos(angle) * 1.05,
          height * UNDERSTORY_WIDTH[art],
          height,
          col + row,
        );
        if (damp || density > 0.68) {
          // Let a shorter neighbor break the isolated silhouette in rich soil.
          const low = 0.35 + 0.32 * noise(seed + 117, col, row);
          add(
            `${id}-fronds`,
            'shade-fern',
            x + Math.cos(angle + 0.35) * 1.05,
            z + Math.sin(angle + 0.35) * 1.05,
            low * UNDERSTORY_WIDTH['shade-fern'],
            low,
            col + row + 1,
          );
        }
      } else if (slope && density > 0.53 && accent < 0.17) {
        const height = 0.15 + density * 0.32;
        add(`${id}-stone`, 'bank-boulder', x, z, height * 2.5, height, col + row, true);
      }
      if (
        stand > 0.54 &&
        density > 0.55 &&
        accent > 0.9 &&
        Math.min(x - inland, z, width - 1 - x, depth - 1 - z) > 6
      )
        addSapling(
          `${id}-sapling`,
          x + Math.sin(angle) * 1.8,
          z - Math.cos(angle) * 1.8,
          (accent - 0.9) / 0.1,
        );
    }
  }

  // Broken dry-bank fans start inland and taper toward the reeds. They offer
  // occasional exposed slabs and leave bare runs of bank between deposits.
  for (let row = 5; row < depth - 3; row += 5) {
    const inland = bank[row]!;
    const deposit = noise(seed + 71, inland, row);
    if (inland < 0 || deposit < 0.23 || (row >= 10 && row <= 15)) continue;
    const x = inland + 2.8 + deposit * 1.8;
    const z = row + (noise(seed + 72, row, 0) - 0.5) * 3.8;
    const lean = noise(seed + 73, row, 0) - 0.5;
    const id = `scenery-bank-fan-${row}`;
    for (let i = 0; i < 8; i++) {
      const shape = noise(seed + 74, row, i);
      const offset = (i - 3.5) * 0.66;
      const art =
        i < 2 || (i === 2 && deposit > 0.72)
          ? 'bank-boulder'
          : i === 3 || i === 7
            ? 'shade-fern'
            : 'meadow-clump';
      const height =
        art === 'bank-boulder' ? (0.25 + shape * 0.33) * (i === 0 ? 1.45 : 1) : 0.28 + shape * 0.29;
      const spread = art === 'bank-boulder' ? 2.7 : art === 'shade-fern' ? 2.31 : 2.85;
      add(
        `${id}-${i}`,
        art,
        x + lean * offset + (shape - 0.5) * 2.4,
        z + offset,
        height * spread,
        height,
        i + row,
        art === 'bank-boulder',
      );
    }
  }
  // Lower skirts along the far shore. Broken drifts of grass taper toward
  // the water, with taller plants and fallen stone at their inland ends.
  for (let row = 1; row < depth - 1; row++) {
    const density = patchNoise(seed + 79, -3, row, 5);
    if (density < 0.28) continue;
    const x = -1.35 - noise(seed + 80, row, 0) * 5.8;
    for (let i = 0; i < 9 * density; i++) {
      const z = row + 2.1 * (noise(seed + 81, row, i) - 0.5);
      const offset = i * 0.33 + noise(seed + 82, row, i) - 0.5;
      if (x + offset >= 0) continue;
      const stone = i === 0 && noise(seed + 83, row, i) > 0.59;
      const art = stone ? 'bank-boulder' : i === 1 ? 'shade-fern' : 'meadow-clump';
      // Broader grass fans read across the water and leave more scene budget
      // for the ground seen close up on the playable side.
      if (art === 'meadow-clump' && i >= 2 && i % 2 === 0) continue;
      const h = (0.26 + noise(seed + 84, row, i) * 0.42) * (1 - i * 0.07);
      const w = art === 'meadow-clump' ? 0.75 + h * 2 : h * UNDERSTORY_WIDTH[art];
      add(`scenery-west-shore-${row}-${i}`, art, x + offset, z, w, h, i, stone);
    }
  }
  // Concentrate scree on one side of each formation. The low end reaches
  // out into the grass without suggesting a new step onto the solid rock.
  for (const [z, row] of tiles.entries()) {
    for (const [x, terrain] of row.entries()) {
      if (terrain !== 'rock') continue;
      const bearing = noise(seed + 129, x, z) * Math.PI * 2;
      for (let i = 0; i < 6; i++) {
        const size = noise(seed + 132 + i, x, z);
        const angle = bearing + (i % 2 ? -1 : 1) * (0.28 + i * 0.37);
        const reach = 0.53 + i * 0.125;
        const px = x + Math.cos(angle) * reach;
        const pz = z + Math.sin(angle) * reach;
        if (tiles[Math.round(pz)]?.[Math.round(px)] === 'rock') continue;
        const stone = i < 3 || size > 0.64;
        const h = stone ? (0.26 + size * 0.31) * (1 - 0.135 * i) : 0.16 + size * 0.37;
        add(
          `scenery-scree-${x}-${z}-${i}`,
          stone ? 'bank-boulder' : 'meadow-clump',
          px,
          pz,
          h * (stone ? 2.48 : 2.9),
          h,
          i,
          stone && h > 0.22,
          true,
        );
      }
    }
  }

  // Crown interiors get low, broken turf. Damp banks, open slopes and the
  // broken woodland margin have taller swaths and occasional understory.
  for (const {
    position: { x, z },
    width,
  } of canopy) {
    const half = width * 0.28;
    reserve({ minX: x - half, maxX: x + half, minZ: z - half, maxZ: z + half }, shadeMask);
  }
  const grass: { x: number; z: number; w: number; h: number; id: string; rank: number }[] = [];
  const spacing = 1.88;
  for (let row = 0; row * spacing < depth - 1; row++) {
    for (let col = 0; col * spacing < width - 1; col++) {
      const x = (col + 0.08 + 0.84 * noise(seed + 140, col, row)) * spacing;
      const z = (row + 0.08 + 0.84 * noise(seed + 141, col, row)) * spacing;
      if (x > width - 1 || z > depth - 1) continue;
      const tileX = Math.round(x);
      const tileZ = Math.round(z);
      const masks = blocked[tileZ]![tileX]!;
      if (masks & (groundMask | dressingMask | outcropMask)) continue;

      const bankDistance = x - bank[tileZ]!;
      const damp = Math.max(0, 1 - Math.abs(bankDistance - 3) / 8);
      const shaded = (masks & shadeMask) !== 0 || tiles[tileZ]![tileX] === 'woodland';
      const point = { x, z };
      const slope = slopes.some((surface) => surfaceContains(surface, point));
      // Stretch the larger patches across the hills and disturb their edges
      // with a second, shorter pattern so they do not form straight strips.
      const swath =
        0.7 * patchNoise(seed + 142, x + z * 0.3, z * 1.65, 11) +
        0.3 * patchNoise(seed + 143, x, z, 4.4);
      const form = noise(seed + 144, col, row);
      const id = `scenery-groundcover-${row}-${col}`;
      const rank =
        noise(seed + 145, col, row) +
        swath * 0.56 +
        damp * 0.21 +
        (slope ? 0.16 : 0) -
        (shaded ? 0.14 : 0);
      const h = (0.13 + 0.4 * swath + 0.16 * form + 0.21 * damp) * (shaded ? 0.62 : 1);
      const w = (1.25 + 1.02 * swath + 0.24 * form) * (shaded ? 0.85 : 1);
      grass.push({ x, z, w, h, id, rank });

      const accent = noise(seed + 146, col, row);
      if (swath < 0.55 || accent < 0.93 || (!shaded && damp < 0.44 && (!slope || swath < 0.68)))
        continue;
      const art = damp > 0.44 || (shaded && form < 0.68) ? 'shade-fern' : 'woodland-shrub';
      const height = art === 'shade-fern' ? 0.45 + 0.38 * form : 0.52 + 0.65 * form;
      add(
        `${id}-understory`,
        art,
        x + 0.5,
        z - 0.4,
        height * UNDERSTORY_WIDTH[art],
        height,
        col + row,
      );
    }
  }
  // Allocate the remaining public scenery budget across the whole landscape,
  // so neither a lush seed nor a dense bank drops the far end of the map.
  grass.sort((a, b) => b.rank - a.rank);
  for (const { id, x, z, w, h } of grass) {
    if (result.length >= mainPlantings) break;
    const variant = Math.round(h * 32);
    // A narrow tuft can stand on the verge when the wider patch would
    // hang into a path, structure, rock or working space.
    // Tall open stands cast raking shadows. The shallow undergrowth already
    // lies beneath the tree canopy and takes its shade from those trees.
    if (!add(id, 'meadow-clump', x, z, w, h, variant, h >= 0.4))
      add(id, 'meadow-clump', x, z, w * 0.52, h * 0.76, variant, h * 0.76 >= 0.4);
  }
  if (!ridge) return result;
  // The old painted perimeter is now supported ground, including open water.
  const extended = result.filter(({ position: p }) => p.x <= width - 1 && p.z <= depth - 1);
  plantRidge(
    extended,
    map.tiles,
    seed,
    noise,
    patchNoise,
    (x, z) => starterGroundAt(layout, x, z).y,
  );
  return extended;
}

export function populateOuterWilderness(world: WorldState): void {
  const layout = world.map.spatial;
  if (!layout) throw new Error('Starting wildlife needs a spatial layout.');
  const energy = world.moduleManifest.definitions.filter((d) => d.id === 'wilderness:energy');
  for (const [index, [species, x, z]] of WOODLAND_ANIMALS.entries()) {
    const p = starterGroundAt(layout, x, z),
      id = `woodland-${species}-${index}`;
    const entity: Entity = {
      id,
      name: species[0]!.toUpperCase() + species.slice(1),
      kind: 'animal',
      ...(species === 'hare'
        ? {}
        : {
            appearance: {
              deer: 'study:deer-woodland-doe',
              wolf: 'study:wolf-field-grey',
              bear: 'study:bear-forest-brown',
            }[species],
          }),
      spatial: baseSpatial(species === 'hare' ? 'hare' : 'deer'),
      placement: worldPlacement(p, p.surfaceId),
      actor: nativeActor(species, world.simTime, energy),
      animal: baseAnimalResponse(world, species, 120 + index * 7),
    };
    entitySet(world.entities, id, entity);
  }
  for (const [
    index,
    [definitionId, name, x, z, quantity, workSeconds],
  ] of WOODLAND_PATCHES.entries()) {
    const p = starterGroundAt(layout, x, z),
      id = `woodland-patch-${index}`;
    entitySet(world.entities, id, {
      id,
      name,
      ...(definitionId === 'berries' ? {} : { nameForm: 'plural' as const }),
      kind: 'resource',
      spatial: baseSpatial('object'),
      placement: worldPlacement(p, p.surfaceId),
      appearance: (
        {
          berries: 'study:berry-bush-fruit-groups',
          wood: 'study:fallen-wood-loose-branches',
          stone: 'loose-stones',
          raw_fiber:
            name === 'River reeds' ? 'study:reeds-river-fan' : 'study:dry-fiber-standing-stems',
        } as Record<string, string>
      )[definitionId],
      resource: { definitionId, quantity, workSeconds },
    });
  }
}
