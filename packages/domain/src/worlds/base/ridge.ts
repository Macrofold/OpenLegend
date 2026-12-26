import type { SceneryInstance, Terrain, TerrainDefinition } from '@open-legend/spatial';
import firstPlayable from './config/first-playable.generated.json' with { type: 'json' };
import { crowdsDeposit, placeDeposits, RIDGE_DEPOSITS } from './deposits.js';

// Development sample sizes for faster iteration. The original rectangle remains
// the control, with its own complete seed-73 terrain and planting pass.
export const MAIN_CORE = firstPlayable.opening.extentMetres;
export const RIDGE_EXTENT = { width: 224, depth: 192 };

// Worn ground carries real road footing. The descending lane goes behind
// the ridge to bring the high approach and the waterside path back together.
type Point = readonly [number, number];
const ways: Point[][] = [
  [
    [126, 54],
    [134, 55],
    [141, 60],
    [147, 62],
    [154, 61],
    [161, 57],
    [169, 56],
    [177, 59],
    [187, 67],
    [195, 81],
    [197, 92],
    [195, 103],
    [184, 116],
    [176, 129],
    [174, 139],
    [163, 150],
    [150, 154],
    [132, 152],
    [111, 144],
    [99, 143],
    [78, 149],
    [66, 154],
    [53, 155],
    [39, 151],
    [26, 151],
    [17, 153],
    [8, 154],
    [6, 159],
    [6, 170],
    [10, 177],
    [19, 178],
    [29, 175],
    [44, 163],
    [53, 155],
  ],
  [
    [33, 110],
    [34, 118],
    [31, 125],
    [30, 130],
    [32, 142],
    [30, 147],
    [26, 151],
  ],
  [
    [143, 61],
    [141, 75],
    [146, 90],
    [144, 102],
    [136, 115],
    [130, 133],
    [132, 152],
  ],
  [
    [166, 56],
    [173, 42],
    [172, 31],
    [165, 24],
    [158, 22],
  ],
];

// Rasterize only the narrow corridor of each segment. The same footprint
// keeps trunks and tall plants out of the effective walking line.
function layTrack(tiles: Terrain[][], [ax, az]: Point, [bx, bz]: Point) {
  const dx = bx - ax,
    dz = bz - az;
  for (let z = Math.min(az, bz) - 2; z <= Math.max(az, bz) + 2; z++)
    for (let x = Math.min(ax, bx) - 2; x <= Math.max(ax, bx) + 2; x++) {
      if (x < MAIN_CORE.width && z < MAIN_CORE.depth) continue;
      const row = tiles[z]!;
      if (row[x] !== 'grass' && row[x] !== 'woodland') continue;
      const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)));
      const radius =
        1.12 + 0.19 * Math.sin(0.41 * x + 0.24 * z) + 0.09 * Math.sin(0.62 * z - 0.74 * x);
      if (Math.hypot(x - ax - t * dx, z - az - t * dz) <= radius) row[x] = 'road';
    }
}

// Narrow the broad reach below the old edge. The inside bar becomes a
// walkable bank. Both shallow shelves span the actual channel, bank to bank.
function river(z: number) {
  const along = z - MAIN_CORE.depth + 1;
  const bend = 17 + 3.3 * Math.sin(along * 0.108) - 1.8 * Math.sin(along * 0.18);
  const spread = 4.3 + 1.1 * Math.cos(along * 0.23);
  const u = Math.min(1, along / 21);
  const east = Math.round(23 + u * (bend + spread - 23));
  const west = Math.round((bend - spread) * u * u);
  return { east, west };
}

// Broken ribs of in-place rock. Each metre of exposed wall has the usual
// solid, sight and top support. Small fallen fragments are decorative.
// Controls use the principal beds (0–4), with half steps between them.
// Lower stones run farther down the dip at the entrances to the pass.
const beds = [
  ['rock-shelf', 0.62],
  ['rock-spur', 1.28],
  ['rock', 2],
  ['rock-shoulder', 2.38],
  ['rock-ledge', 2.93],
  ['rock-rib', 3.39],
  ['rock-brow', 4.07],
  ['rock-crest', 4.68],
  ['rock-tower', 5.34],
] as const;
const ribs: [x: number, z: number, bed: number][][] = [
  [
    [155, 19, 0],
    [159, 19, 2.5],
    [163, 20, 1.5],
    [165, 20, 0],
  ],
  [
    [160, 42, 0],
    [160, 45, 1.5],
    [159, 48, 3],
    [159, 49, 2.5],
    [160, 52, 0.5],
  ],
  [
    [164, 60, 0.5],
    [164, 62, 2.5],
    [164, 64, 4],
    [165, 69, 2.5],
    [164, 74, 1.5],
    [163, 77, 0],
  ],
  [
    [163, 63, 0],
    [163, 65, 1],
    [163, 67, 0],
  ],
  [
    [167, 79, 0.5],
    [168, 82, 1.5],
    [168, 85, 0],
  ],
  [
    [182, 89, 0],
    [185, 92, 2],
    [187, 92, 1],
  ],
  [
    [156, 109, 0],
    [158, 113, 2.5],
    [159, 118, 0],
  ],
  [
    [170, 130, 1],
    [170, 134, 2],
    [169, 137, 0],
  ],
  [
    [81, 159, 0],
    [84, 159, 1],
    [89, 157, 0],
  ],
  [
    [34, 136, 0],
    [37, 138, 2],
    [38, 138, 0],
  ],
  // Buttresses step down into the hillside. Their tops and flanks are
  // real supports and obstacles on either side of the route through the gap.
  [
    [158, 47, 0],
    [158, 49, 2],
    [159, 51, 0],
  ],
  [
    [165, 61, 0],
    [165, 64, 3],
    [165, 66, 1],
  ],
  [
    [164, 68, 0],
    [164, 70, 2],
    [164, 72, 1],
  ],
  [
    [166, 68, 0],
    [166, 70, 1],
    [166, 71, 0],
  ],
  [
    [169, 81, 0],
    [169, 83, 1],
    [169, 84, 0],
  ],
  [
    [157, 112, 0],
    [157, 114, 1],
    [157, 116, 0],
  ],
  [
    [83, 158, 0],
    [86, 158, 0],
  ],
  [
    [35, 138, 0],
    [36, 139, 0],
  ],
];

/** Complete a fresh Main tile array before preparing any routes. Never used on reload. */
export function extendToRidge(
  tiles: Terrain[][],
  terrainDefinitions: Record<string, TerrainDefinition>,
) {
  const rock = terrainDefinitions.rock!;
  for (const [name, height] of beds)
    if (name !== 'rock') terrainDefinitions[name] = { ...rock, solid: { ...rock.solid!, height } };
  for (let z = 0; z < RIDGE_EXTENT.depth; z++) {
    const row = (tiles[z] ??= []);
    const { west, east } = river(z);
    for (let x = row.length; x < RIDGE_EXTENT.width; x++) {
      let terrain = 'grass';
      if (z >= MAIN_CORE.depth && x >= west && x <= east) {
        const shallow =
          Math.abs(z - 153 + 0.13 * (x - 17)) < 1.65 || Math.abs(z - 178 + 0.07 * (x - 19)) < 1.6;
        terrain = shallow ? 'wading' : 'water';
      } else if (z >= MAIN_CORE.depth && (x === west - 1 || x === east + 1)) {
        terrain = 'sand';
      } else if (ridgeWoods(x, z) > 0.66) terrain = 'woodland';
      row.push(terrain);
    }
  }
  for (const path of ways)
    for (let i = 1; i < path.length; i++) layTrack(tiles, path[i - 1]!, path[i]!);
  for (const rib of ribs)
    for (let i = 1; i < rib.length; i++) {
      const [x, z, low] = rib[i - 1]!,
        [endX, endZ, high] = rib[i]!;
      const span = Math.max(Math.abs(endX - x), Math.abs(endZ - z));
      let previousX = x,
        previousZ = z;
      for (let s = 0; s <= span; s++) {
        const t = s / span;
        const px = Math.round(x + (endX - x) * t),
          pz = Math.round(z + (endZ - z) * t);
        const bed = Math.round(2 * (low + (high - low) * t));
        tiles[pz]![px] = beds[bed]![0];
        // A diagonal joint needs a return face rather than two touching corners.
        if (px !== previousX && pz !== previousZ)
          tiles[previousZ]![px] = beds[Math.max(0, bed - 2)]![0];
        previousX = px;
        previousZ = pz;
      }
    }
}

// A wooded approach, a break at the brow and a lee-side grove. Footing
// follows the habitat. Cutting one plant cannot change the travel cost.
export function ridgeWoods(x: number, z: number) {
  const fold = Math.sin(0.102 * x + 0.054 * z) + 0.62 * Math.cos(0.119 * z - 0.031 * x);
  const grove = Math.cos(0.18 * x - 0.108 * z + 0.8 * Math.sin(0.21 * z));
  return (
    0.39 +
    0.19 * fold +
    0.14 * grove +
    0.16 * Math.min(1, Math.max(0, (x - 182) / 16)) -
    0.32 * Math.exp(-(((x - 173) / 12) ** 2))
  );
}

// Low limestone showing through turf, as at Oxenber Wood. Pick the runs
// beside bends and on exposed shoulders. Leave long stretches of turf intact.
const pavement: [x: number, z: number, span: number][] = [
  // Lower fork, ascent and the break between the high woods.
  [130.3, 57.1, 0.87],
  [131.4, 57.6, 1.2],
  [135.7, 52, 1.46],
  [136.6, 51.2, 0.89],
  [138.8, 61.7, 1.05],
  [144.7, 59.1, 1.08],
  [145.6, 58.6, 0.73],
  [148.3, 64.7, 1.45],
  [148.9, 66, 0.92],
  [153.1, 58.1, 1.33],
  [156.2, 80.8, 1.5],
  [156.3, 82.1, 1.1],
  [160.5, 86.4, 0.91],
  // Flank the east lip, leaving a view through the fork.
  [168.7, 59.9, 1.31],
  [169.5, 59.4, 0.86],
  [171.9, 53.8, 1.6],
  [172.5, 52.9, 1.19],
  [173.9, 54.1, 0.91],
  [176.2, 55.4, 0.58],
  // Southern shoulder and the two paths home.
  [135.5, 149.8, 1.35],
  [134.4, 149, 0.95],
  [143.4, 155.5, 1.12],
  [148.7, 151.4, 1.43],
  [149.3, 150.4, 0.92],
  [154.5, 155.2, 0.77],
  [155.7, 149, 1.28],
  [165.9, 142.2, 1.53],
  [188.5, 107.5, 1.17],
  [189.6, 106.7, 0.8],
  [193.4, 87.6, 1.48],
];

// Taller silhouettes bracket the two views back down the valley. The lower
// pairs carry the eye between the two shallow shelves.
const featureTrees: [number, number, string, number][] = [
  [138, 27, 'tree-broadleaf', 11.4],
  [140, 32, 'tree-conifer', 13.1],
  [136, 35, 'tree-birch', 7.8],
  [134, 51, 'tree-broadleaf', 10.7],
  [148, 68, 'tree-birch', 8.1],
  [158, 54, 'tree-conifer', 12.6],
  [174, 64, 'tree-broadleaf', 9.6],
  [177, 29, 'tree-conifer', 13.4],
  [178.8, 32, 'tree-birch', 7.4],
  [190, 83, 'tree-broadleaf', 10.4],
  [176, 145, 'tree-conifer', 11.8],
  [135, 146, 'tree-broadleaf', 10],
  [75, 145, 'tree-birch', 8.5],
  // The lane winds through old trees on the limestone terrace. Stagger
  // the high crowns across the bends, leaving light at the fork and a
  // window onto the river opposite the exposed face.
  [26.2, 115.4, 'bank-broadleaf', 12.6],
  [37.6, 116.7, 'tree-broadleaf', 14.1],
  [26.6, 118, 'bank-broadleaf', 9.8],
  [28.9, 118.3, 'tree-birch', 6.5],
  [26.2, 120.3, 'bank-broadleaf', 10.4],
  [37.9, 122.3, 'tree-broadleaf', 14.7],
  [24.7, 122.6, 'bank-broadleaf', 12.3],
  [35.9, 126.3, 'tree-birch', 7.8],
  [25.7, 126.8, 'bank-broadleaf', 13.1],
  [37.3, 130.4, 'tree-broadleaf', 14.3],
  [27.9, 132.9, 'bank-broadleaf', 9.7],
  [35.7, 142.3, 'tree-broadleaf', 12.6],
  [24.7, 146, 'bank-broadleaf', 9.2],
  [24.6, 157.8, 'bank-broadleaf', 6.9],
  [2.6, 166, 'bank-broadleaf', 7.8],
  [28, 181, 'bank-broadleaf', 10],
];

// Sheltered stretches, from the river woods to the far side of the pass.
// Each line follows a bank or a contour. Leave the skyline and the pasture
// between the southern scar and the rising lane open to the sky.
const coppices: [number, number, number, number, number][] = [
  [29, 118, 40, 134, 15],
  [36, 125, 54, 124, 12],
  [8, 132, 4, 146, 10],
  [29, 159, 23, 187, 12],
  [49, 124, 75, 118, 12],
  [51, 151, 76, 132, 14],
  [67, 165, 98, 163, 11],
  [101, 121, 133, 139, 16],
  [112, 178, 135, 151, 15],
  [146, 124, 153, 84, 12],
  [149, 70, 149, 47, 11],
  [130, 8, 154, 6, 9],
  [136, 23, 141, 38, 7],
  [196, 18, 183, 52, 14],
  [204, 52, 193, 99, 14],
  [212, 114, 184, 143, 17],
  [166, 165, 193, 175, 15],
];

function shelter(x: number, z: number) {
  let cover = 0;
  for (const [ax, az, bx, bz, width] of coppices) {
    const dx = bx - ax,
      dz = bz - az;
    const along = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)));
    const distance = (x - ax - along * dx) ** 2 + (z - az - along * dz) ** 2;
    cover = Math.max(cover, 1 - distance / (width * width));
  }
  return cover;
}

/** Append only the new ground's decorative placements. Each foot uses
 * the final walking surface and a coordinate seed independent of save order. */
export function plantRidge(
  result: SceneryInstance[],
  tiles: Terrain[][],
  seed: number,
  noise: (seed: number, x: number, z: number) => number,
  patch: (seed: number, x: number, z: number, span: number) => number,
  heightAt: (x: number, z: number) => number,
) {
  const { width, depth } = RIDGE_EXTENT;
  const clear = (x: number, z: number, reach: number) => {
    if (
      x < 0 ||
      x > width - 1 ||
      z < 0 ||
      z > depth - 1 ||
      (x <= MAIN_CORE.width - 1 && z <= MAIN_CORE.depth - 1)
    )
      return false;
    for (let j = Math.round(z - reach); j <= Math.round(z + reach); j++)
      for (let i = Math.round(x - reach); i <= Math.round(x + reach); i++) {
        const tile = tiles[j]?.[i];
        if (tile !== 'grass' && tile !== 'woodland') return false;
      }
    return true;
  };
  const deposits = placeDeposits(RIDGE_DEPOSITS, {
    id: 'ridge',
    seed,
    clear,
    heightAt,
    scenery: [],
  });
  result.push(...deposits);
  const mm = (n: number) => Math.round(n * 1000) / 1000;
  const add = (id: string, appearance: string, x: number, z: number, w: number, h: number) => {
    const rx = mm(x),
      rz = mm(z);
    const instance = {
      id: 'ridge-' + id,
      appearance,
      position: { x: rx, y: mm(heightAt(rx, rz)), z: rz },
      width: mm(w),
      height: mm(h),
      seed: Math.floor(noise(seed + 320, Math.round(x * 100), Math.round(z * 100)) * 1000000),
      castShadows: h >= 0.42,
    };
    if (crowdsDeposit(instance, deposits)) return false;
    result.push(instance);
    return true;
  };
  const roots = new Map<number, Point>();
  const nearStem = (x: number, z: number, spacing: number) => {
    for (let j = Math.round(z - spacing); j <= Math.round(z + spacing); j++)
      for (let i = Math.round(x - spacing); i <= Math.round(x + spacing); i++) {
        const stem = roots.get(j * width + i);
        if (stem && Math.hypot(stem[0] - x, stem[1] - z) < spacing) return true;
      }
    return false;
  };
  const tree = (id: string, art: string, x: number, z: number, h: number) => {
    // Overlapping crowns, separate stems. Groups of saplings can sit closer.
    if (!clear(x, z, 1.15) || nearStem(x, z, h < 6 ? 1.5 : 2.28)) return;
    const spread = art === 'tree-conifer' ? 0.44 : art === 'tree-birch' ? 0.6 : 0.84;
    if (add(id, art, x, z, h * spread * (0.85 + 0.29 * patch(seed + 325, x, z, 3)), h))
      roots.set(Math.round(z) * width + Math.round(x), [x, z]);
  };
  for (const [x, z, art, h] of featureTrees)
    tree('lead-' + Math.round(x * 100) + '-' + Math.round(z * 100), art, x, z, h);

  // Keep the top exposed. On the lee slope evergreen groups give way to
  // broad crowns. Put small plants in drifts along their sunlit edges.
  const step = 2.14;
  const understory: { id: string; x: number; z: number; fern: boolean; h: number }[] = [];
  for (let j = 0; j * step < depth; j++)
    for (let i = 0; i * step < width; i++) {
      const x = step * (i + 0.06 + 0.88 * noise(seed + 310, i, j));
      const z = step * (j + 0.06 + 0.88 * noise(seed + 311, i, j));
      if (!clear(x, z, 0.18)) continue;
      const id = i + '-' + j;
      const banks = river(z);
      const bank = z >= MAIN_CORE.depth && Math.max(banks.west - x, x - banks.east) < 9;
      const woods = ridgeWoods(x, z);
      const shape = noise(seed + 312, i, j);
      const tuft = noise(seed + 313, i, j);
      const swell =
        0.5 +
        0.28 * Math.sin(0.32 * z + 0.19 * x + 1.7 * Math.cos(0.21 * z)) +
        0.22 * Math.cos(0.53 * x - 0.14 * z + 2 * Math.sin(0.23 * x));
      // Vary the edges at two scales. Footing follows ridgeWoods alone.
      const grove = patch(seed + 321, x + z * 0.36, z - x * 0.36, 11);
      const margin = patch(seed + 322, x - z * 0.53, z + x * 0.53, 4);
      const lee = shelter(x + 8 * (grove - 0.5), z + 5 * (margin - 0.5));
      const stand = Math.max(
        0,
        Math.max((woods - 0.38) * 0.64, 0.52 * lee - 0.09) +
          (grove - 0.5) * 0.51 +
          (margin - 0.5) * 0.31 +
          (bank ? 0.13 : 0),
      );
      // Thicken the sheltered interiors and open up the grass between them.
      const density = stand * (0.65 + 0.55 * lee);
      if (
        noise(seed + 314, i, j) < density &&
        !featureTrees.some(([tx, tz]) => Math.hypot(x - tx, z - tz) < 3.6)
      ) {
        // Stands share a dominant family. Wet roots favour alder and willow,
        // evergreen groups the eastern slope, and birch the lighter breaks.
        const family = 0.8 * patch(seed + 323, x, z, 16) + 0.2 * shape;
        const art = bank
          ? 'bank-broadleaf'
          : family < 0.34
            ? 'tree-birch'
            : family > (x > 181 ? 0.5 : 0.73)
              ? 'tree-conifer'
              : 'tree-broadleaf';
        // Open the views through the pass and both tight turns off the river.
        const gap = Math.min(
          Math.hypot(x - 165, z - 51),
          Math.hypot(x - 44, z - 172),
          Math.hypot(x - 50, z - 164),
          Math.hypot(x - 134, z - 105),
          Math.hypot(x - 155, (z - 84) * 0.53),
          Math.hypot(x - 157, z - 53),
          Math.hypot(x - 32, z - 147),
          Math.hypot(x - 28, z - 159),
          // Keep the west landing and two turns on the climb visible
          // from above. The camera looks past the verge onto the path.
          Math.hypot(x - 5.6, (z - 148.5) * 0.46),
          Math.hypot(x - 32, z - 165),
          Math.hypot((x - 121) * 0.27, z - 154.5),
          Math.hypot((x - 141) * 0.75, (z - 153) * 0.32),
          Math.hypot((x - 149) * 0.58, z - 57),
          Math.hypot(x - 160.5, (z - 83) * 0.52),
          Math.hypot(x - 163, (z - 156) * 0.63),
          // The rising ground behind the fork lifts the second row into view.
          Math.hypot((x - 162.25) * 3.4, (z - 156) * 0.28),
          Math.hypot(x - 185, z - 56),
        );
        const height =
          noise(seed + 326, i, j) < 0.41 - 0.23 * lee
            ? 2.4 + 3.4 * tuft
            : 6.2 + 5.2 * tuft + 3.1 * lee + (art === 'tree-conifer' ? 1.8 : 0);
        // Leave headroom for looking around a bend. Young stems can come
        // closer to the path than large overhanging trees.
        // The northern brow opens southwest. Let the descending ground
        // carry taller crowns as it drops away from the exposed lip.
        const brow = Math.hypot((x - 154) * 0.72, (z - 24) * (z < 24 ? 0.84 : 0.63));
        if (brow > 9 && (height < 7 || clear(x, z, 1.85)))
          tree(
            'wood-' + id,
            art,
            x,
            z,
            height * Math.min(1, 0.26 + 0.13 * gap, 0.25 + 0.08 * (brow - 9)),
          );
      }
      // Gravel gathers in short runs along the verge. Keep worn centres
      // clear and the shallow fragments small enough to follow the slope.
      if (swell > 0.45 && shape < 0.63) {
        const ix = Math.round(x);
        const iz = Math.round(z);
        if (
          tiles[iz]?.[ix - 1] === 'road' ||
          tiles[iz]?.[ix + 1] === 'road' ||
          tiles[iz - 1]?.[ix] === 'road' ||
          tiles[iz + 1]?.[ix] === 'road'
        ) {
          const across = tiles[iz]?.[ix - 1] === 'road' || tiles[iz]?.[ix + 1] === 'road';
          for (let k = 0; k < 4; k++) {
            const run = (k - 1) * 0.41 + shape * 0.22;
            const shift = 0.42 * (noise(seed + 400 + k, i, j) - 0.5);
            const px = x + (across ? shift : run);
            const pz = z + (across ? run : shift);
            if (!clear(px, pz, 0.16)) continue;
            const w = (0.49 - k * 0.086) * (0.43 + noise(seed + 414 + k, i, j));
            add('verge-' + id + '-' + k, 'bank-boulder', px, pz, w, w * (0.19 + tuft * 0.15));
          }
        }
      }
      const deep = density > 0.46;
      const shade = woods > 0.62 || deep;
      if (
        (shade || bank || (swell > 0.71 && shape < 0.31) || (lee > 0.25 && margin > 0.53)) &&
        noise(seed + 315, i, j) < 0.17 + 0.48 * margin &&
        clear(x, z, 0.72)
      ) {
        // Keep sightlines below the high boughs. The tallest scrub grows
        // along the lighter margins, with low ferns inside the wood.
        const fern = deep || (0.32 * shape + 0.68 * grove > 0.46 && (shade || bank || lee > 0.7));
        const h = fern ? 0.35 + 0.52 * tuft : 0.44 + (0.82 + 0.69 * lee) * tuft;
        understory.push({ id, x, z, fern, h });
      }
      // The low layer continues between shrubs. Each saved clump covers a broad
      // meadow patch (and expands into satellites in Unreal), so placing wider
      // clumps on roughly half the cells keeps continuous cover while staying
      // well below SP07 (12,288 scenery) and the 4 MB initial view ceiling.
      // Shrink patches in steps beside worn ground so narrow shoulders keep a verge.
      if (shape > 0.52 + (shade ? 0.16 : 0)) {
        const size = (2.65 + swell * 1.35 + tuft * 0.55) * (shade ? 0.82 : 1);
        let w = size;
        while (w > 0.32 && !clear(x, z, w * 0.55)) w *= 0.73;
        const h = (0.21 + 0.37 * swell + 0.18 * tuft) * (shade ? 0.63 : 1) * Math.min(1, w);
        add('turf-' + id, 'meadow-clump', x, z, w, h);
      }
    }
  // Plant around finished trunks so that later rows cannot grow through shrubs.
  for (const { id, x, z, fern, h } of understory) {
    const space = fern ? 0.42 : 0.75;
    let px = x;
    let pz = z;
    if (nearStem(x, z, space)) {
      const angle = 2 * Math.PI * noise(seed + 327, Math.round(x * 100), Math.round(z * 100));
      px += 1.05 * Math.cos(angle);
      pz += 1.05 * Math.sin(angle);
      if (!clear(px, pz, 0.72) || nearStem(px, pz, space)) continue;
    }
    // Leave low growth between the two branches of the southern bend.
    if (!fern && Math.hypot(px - 162, pz - 155) < 3) continue;
    add('leaf-' + id, fern ? 'shade-fern' : 'woodland-shrub', px, pz, h * (fern ? 2.31 : 1.6), h);
  }
  // Seat the scanned heads on the contour and scatter the smaller fragments
  // below them. The widths and proportions follow the flatter moss scans.
  for (const [x, z, span] of pavement) {
    const downhill = heightAt(x + 1, z) < heightAt(x - 1, z) ? 1 : -1;
    const side = noise(seed + 417, x * 10, z * 10) < 0.5 ? 1 : -1;
    for (const [i, fraction] of [1, 0.56, 0.33, 0.18].entries()) {
      const width = span * fraction;
      const px = x + downhill * span * i * (0.29 + 0.2 * noise(seed + 418 + i, x * 10, z * 10));
      const pz = z + side * span * (i ? noise(seed + 425 + i, x * 10, z * 10) - 0.35 : 0);
      // Any yaw can put a corner of the scan against the path.
      const reach = width * Math.SQRT1_2;
      if (!clear(px, pz, reach) || nearStem(px, pz, reach + 0.15)) continue;
      add(
        'pavement-' + x * 10 + '-' + z * 10 + '-' + i,
        'bank-boulder',
        px,
        pz,
        width,
        0.4 * width,
      );
    }
  }
  // Trace one fall line per exposed block. Prefer the downhill opening,
  // then let the fan widen from a buried toe to a few outlying chips.
  for (let z = 0; z < depth; z++)
    for (let x = z < MAIN_CORE.depth ? MAIN_CORE.width : 0; x < width; x++) {
      const stone = beds.some(([name]) => name === tiles[z]![x]);
      if (!stone && tiles[z]![x] !== 'sand') continue;
      // Shoals of flat chips alternate with bare strand. A uniform row of
      // upright blocks along the sand reads like fence posts.
      if (!stone && patch(seed + 327, x, z, 4) < 0.49) continue;
      let yaw = 0,
        best = Infinity;
      const drift = patch(seed + 317, x, z, 4);
      for (let k = 0; k < 8; k++) {
        const angle = ((k + drift) * Math.PI) / 4;
        const dx = Math.cos(angle),
          dz = Math.sin(angle);
        if (!clear(x + dx, z + dz, 0.12) || !clear(x + dx * 2, z + dz * 2, 0.12)) continue;
        const level = heightAt(x + 2 * dx, z + 2 * dz);
        // On level ground use a common bias for adjacent joints.
        const score = level + 0.11 * Math.cos(angle - 6.28 * drift);
        if (score < best) {
          yaw = angle;
          best = score;
        }
      }
      if (!Number.isFinite(best)) continue;
      // The last two faces above the gap drain onto the west shelf.
      // On this nearly level saddle both fans otherwise land in the same pocket.
      if (stone && x === 163 && (z === 76 || z === 77))
        yaw = Math.atan2(z === 76 ? -0.12 : 0.62, -1);
      const count = stone ? 7 : 3;
      for (let i = 0; i < count; i++) {
        const reach = stone ? 0.93 + 0.41 * i : 1.07 + 0.23 * i;
        const side = (noise(seed + 339 + i, x, z) - 0.5) * (0.64 + 0.37 * i);
        const px = x + reach * Math.cos(yaw) - side * Math.sin(yaw),
          pz = z + reach * Math.sin(yaw) + side * Math.cos(yaw);
        if (!clear(px, pz, 0.12)) continue;
        // Weight the near toe. Finer chips and protected pockets of
        // fern follow the same fan onto the exposed, downslope side.
        const h = stone
          ? (0.14 + 0.67 * (1 - i / count) ** 2.5) * (0.51 + noise(seed + 318 + i, x, z) * 0.62)
          : 0.13 * (1 - i * 0.1) * (0.54 + noise(seed + 318 + i, x, z) * 0.67);
        if (stone && i > 1 && noise(seed + 402 + i, x, z) > 0.73 && clear(px, pz, 0.48)) {
          const spread = 0.54 + 2.3 * h;
          add('frond-' + x + '-' + z + '-' + i, 'shade-fern', px, pz, spread, spread * 0.57);
          continue;
        }
        add(
          'fall-' + x + '-' + z + '-' + i,
          'bank-boulder',
          px,
          pz,
          h * ((stone ? 1.82 : 2.73) + 0.84 * noise(seed + 331 + i, x, z)),
          h,
        );
      }
    }
}
