import {
  panelGeometry,
  PANEL_TRIANGLES,
  spatialBlockers,
  surfaceHeight,
  surfacePolygon,
  type SpatialMap,
} from '@open-legend/spatial';

/** Mechanical geometry only: billboards never create navigation or collision. Terrain cells
 * retain authored non-supporting holes. Units/winding match the shared right-handed Y-up spatial contract.
 */
export function navigationTriangles(map: SpatialMap) {
  const positions: number[] = [],
    indices: number[] = [];
  const quad = (a: number[], b: number[], c: number[], d: number[]) => {
    const n = positions.length / 3;
    positions.push(...a, ...b, ...c, ...d);
    indices.push(n, n + 1, n + 2, n, n + 2, n + 3);
  };
  const slab = (
    x0: number,
    x1: number,
    z0: number,
    z1: number,
    top: (x: number, z: number) => number,
    bottom?: (x: number, z: number) => number,
    nonWalkable = false,
  ) => {
    const a = [x0, top(x0, z0), z0],
      b = [x0, top(x0, z1), z1],
      c = [x1, top(x1, z1), z1],
      d = [x1, top(x1, z0), z0];
    // Recast marks downward facing tops as non-walkable while retaining solid clearance.
    if (nonWalkable) quad(d, c, b, a);
    else quad(a, b, c, d);
    if (!bottom) return;
    const e = [x0, bottom(x0, z0), z0],
      f = [x0, bottom(x0, z1), z1],
      g = [x1, bottom(x1, z1), z1],
      h = [x1, bottom(x1, z0), z0];
    quad(h, g, f, e);
    quad(e, f, b, a);
    quad(d, c, g, h);
    quad(a, d, h, e);
    quad(f, g, c, b);
  };
  for (const s of map.spatial.surfaces) {
    if (s.terrain) {
      // One terrain patch is affine. Adjacent admitted cells in a row share the
      // same plane, so exporting their union avoids rasterizing internal seams.
      // Keep gaps and exact clipped edges; blockers still have their own solids.
      const minX = Math.max(0, Math.floor(s.minX + 0.5)),
        maxX = Math.min(map.width - 1, Math.ceil(s.maxX - 0.5)),
        minZ = Math.max(0, Math.floor(s.minZ + 0.5)),
        maxZ = Math.min(map.height - 1, Math.ceil(s.maxZ - 0.5));
      for (let z = minZ; z <= maxZ; z++) {
        const z0 = Math.max(s.minZ, z - 0.5),
          z1 = Math.min(s.maxZ, z + 0.5);
        let run: number | undefined;
        for (let x = minX; x <= maxX + 1; x++) {
          const tile = x <= maxX ? map.tiles[z]?.[x] : undefined,
            terrain = tile === undefined ? undefined : map.terrain[tile],
            admitted = terrain && (terrain.walkable || terrain.solid?.movement);
          if (admitted) run ??= x;
          else if (run !== undefined) {
            const x0 = Math.max(s.minX, run - 0.5),
              x1 = Math.min(s.maxX, x - 0.5);
            if (x0 < x1 && z0 < z1) {
              if (s.terrainHalf) {
                const polygon = surfacePolygon(s, x0, x1, z0, z1);
                if (polygon.length >= 3) {
                  const n = positions.length / 3;
                  for (const p of polygon) positions.push(p.x, p.y, p.z);
                  // Reverse XZ winding for an upward-facing Recast fan.
                  for (let i = 1; i + 1 < polygon.length; i++) indices.push(n, n + i + 1, n + i);
                }
              } else slab(x0, x1, z0, z1, (x, z) => surfaceHeight(s, x, z));
            }
            run = undefined;
          }
        }
      }
    } else
      slab(
        s.minX,
        s.maxX,
        s.minZ,
        s.maxZ,
        (x, z) => surfaceHeight(s, x, z),
        (x, z) => s.solidBase ?? surfaceHeight(s, x, z) - s.thickness,
      );
  }
  for (const blocker of spatialBlockers(map)) {
    if (!blocker.movement) continue;
    if (blocker.panel) {
      const n = positions.length / 3;
      positions.push(...panelGeometry(blocker.panel).vertices.flatMap((p) => [p.x, p.y, p.z]));
      for (let i = 0; i < PANEL_TRIANGLES.length; i += 3) {
        const [a, b, c] = PANEL_TRIANGLES.slice(i, i + 3);
        // Flexible roofs obstruct clearance but never become a navigation floor.
        indices.push(
          n + a!,
          n + (blocker.nonWalkable && i < 6 ? c! : b!),
          n + (blocker.nonWalkable && i < 6 ? b! : c!),
        );
      }
    } else {
      const { min, max } = blocker.bounds;
      slab(
        min.x,
        max.x,
        min.z,
        max.z,
        () => max.y,
        () => min.y,
        blocker.nonWalkable,
      );
    }
  }
  return { positions: new Float32Array(positions), indices: new Uint32Array(indices) };
}

/** Integer tile ranges relative to the installed map origin. Negative margins
 * may contain scenery without displacing a single interior tile boundary. */
export function navigationGrid(
  { positions, indices }: ReturnType<typeof navigationTriangles>,
  width: number,
) {
  const first = [0, 0];
  const end = [0, 0];
  let floor = Infinity;
  for (const index of indices) {
    floor = Math.min(floor, positions[index * 3 + 1]!);
    for (const axis of [0, 1]) {
      const cells = positions[index * 3 + axis * 2]! / width;
      first[axis] = Math.min(first[axis]!, Math.floor(cells));
      end[axis] = Math.max(end[axis]!, Math.ceil(cells));
    }
  }
  return { first, end, floor };
}
