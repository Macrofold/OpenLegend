import * as R from 'recast-navigation';
import { generateTiledNavMesh } from 'recast-navigation/generators';
import {
  MOVEMENT,
  NAVIGATION_PAGE_SIZE,
  outsideNavigationBounds,
  validOutsideNavigationBounds,
  SPATIAL_LIMITS,
  canStand,
  canWalkSegment,
  distance3D,
  interpolate,
  sameFoot,
  simplifySurfacePath,
  surfaceContains,
  surfaceDiagonalDistance,
  surfaceHeight,
  surfacesInBounds,
  validateSpatialMap,
  type BodyProfile,
  type Bounds3,
  type NavigationRequest,
  type NavigationResult,
  type SpatialMap,
  type SurfacePoint,
  type WorldPoint,
} from '@open-legend/spatial';
import { initializeCollisionRuntime } from '@open-legend/spatial/rapier';
import { navigationGrid, navigationTriangles } from './geometry.js';

export async function initializeNavigationRuntime(): Promise<void> {
  await Promise.all([R.init(), initializeCollisionRuntime()]);
}
// Export the same numeric recipe that prepares opening meshes for the
// standalone Rust server. Per-body values are derived from these inputs.
export const navigationBuildRecipe = {
  cs: MOVEMENT.cellSize,
  ch: MOVEMENT.cellHeight,
  skin: MOVEMENT.skin,
  tileSize: 64,
  minimumRasterClimb: 3,
  minRegionArea: 0,
  mergeRegionArea: 0,
  maxEdgeLen: 120,
  maxSimplificationError: MOVEMENT.contourError,
  maxVertsPerPoly: 6,
  detailSampleDist: 6,
  detailSampleMaxError: 1,
  chunkyTriMeshTrisPerChunk: 256,
  buildBvTree: true,
} as const;

interface Prepared {
  mesh: R.NavMesh;
  query: R.NavMeshQuery;
}
/** Worker-owned, bounded derived state. Never persist polygon refs or run this constructor in
 * a domain transition. Whole-revision rebuilding is the initial policy; affected tiles remain
 * a measured expansion seam. archive/07-technical-architecture/spatial-world-runtime.md#navigation-preparation
 */
export class RecastPlanner {
  private readonly meshes = new Map<string, Prepared>();
  private readonly triangles: ReturnType<typeof navigationTriangles>;
  /** Validation and triangle export for this map (SW06.2a attribution). */
  readonly prepareMapMs?: number;
  /** Mesh builds since the last takeBuilds(), attributed separately from route queries. */
  private builds?: Array<{ profile: string; ms: number; reason: 'map' | 'first-use' }>;
  constructor(
    readonly map: SpatialMap,
    options: { profiling?: boolean } = {},
  ) {
    this.builds = options.profiling ? [] : undefined;
    const started = this.builds ? performance.now() : undefined;
    validateSpatialMap(map);
    this.triangles = navigationTriangles(map);
    if (started !== undefined) this.prepareMapMs = performance.now() - started;
  }
  takeBuilds() {
    const builds = this.builds;
    if (builds) this.builds = [];
    return builds;
  }
  prepare(body: BodyProfile, reason: 'map' | 'first-use' = 'map'): Prepared {
    const key = `${body.radius}:${body.height}:${body.maxSlope}`;
    let prepared = this.meshes.get(key);
    if (prepared) {
      this.meshes.delete(key);
      this.meshes.set(key, prepared);
      return prepared;
    }
    const started = this.builds ? performance.now() : undefined;
    const { cs, ch, skin, minimumRasterClimb, ...recipe } = navigationBuildRecipe;
    const generated = generateTiledNavMesh(this.triangles.positions, this.triangles.indices, {
      ...recipe,
      cs,
      ch,
      walkableRadius: Math.ceil((body.radius + skin) / cs),
      walkableHeight: Math.ceil((body.height + 2 * skin) / ch),
      walkableSlopeAngle: (Math.atan(body.maxSlope) * 180) / Math.PI,
      // Raster stair allowance only joins sampled slopes.
      walkableClimb: Math.max(minimumRasterClimb, Math.ceil((body.maxSlope * cs) / ch)),
    });
    if (!generated.success) throw new Error('Recast could not prepare the admitted geometry.');
    let query: R.NavMeshQuery;
    try {
      query = new R.NavMeshQuery(generated.navMesh, { maxNodes: 4096 });
    } catch (error) {
      // Cache ownership starts only after the query exists; release this successful mesh.
      generated.navMesh.destroy();
      throw error;
    }
    prepared = { mesh: generated.navMesh, query };
    if (this.meshes.size >= 6) {
      const oldest = this.meshes.keys().next().value!;
      this.release(this.meshes.get(oldest)!);
      this.meshes.delete(oldest);
    }
    this.meshes.set(key, prepared);
    if (this.builds && started !== undefined)
      this.builds.push({ profile: key, ms: performance.now() - started, reason });
    return prepared;
  }
  /** Export canonical public vertices and triangle indices as little-endian
   * 32-bit words. The layout is float positions followed by uint indices. */
  exportBuildInput() {
    const { positions, indices } = this.triangles;
    const bytes = Buffer.allocUnsafe(4 * (positions.length + indices.length));
    positions.forEach((word, index) => bytes.writeFloatLE(word, index * 4));
    indices.forEach((word, index) => bytes.writeUInt32LE(word, (positions.length + index) * 4));
    const grid = navigationGrid(
      this.triangles,
      navigationBuildRecipe.cs * navigationBuildRecipe.tileSize,
    );
    return { bytes, vertices: positions.length / 3, triangles: indices.length / 3, grid };
  }
  /** Build and export the exact tiled mesh for this profile into an independent
   * artifact. The planner still owns the mesh/cache through `destroy()`. */
  exportPreparedMesh(body: BodyProfile): Uint8Array {
    return R.exportNavMesh(this.prepare(body).mesh);
  }
  private release(p: Prepared) {
    const filter = p.query.defaultFilter;
    p.query.destroy();
    R.Raw.destroy(filter.raw);
    p.mesh.destroy();
  }
  destroy(): void {
    for (const p of this.meshes.values()) this.release(p);
    this.meshes.clear();
  }
  route(request: NavigationRequest): NavigationResult {
    if (
      request.geometryRevision !== this.map.spatial.revision ||
      (request.outsideBounds
        ? request.destinations.length !== 0 || !validOutsideNavigationBounds(request.outsideBounds)
        : !request.destinations.length || request.destinations.length > NAVIGATION_PAGE_SIZE)
    )
      return { status: 'invalid-endpoint', path: [] };
    const { from, body } = request;
    if (!canStand(this.map, from, body)) return { status: 'invalid-endpoint', path: [] };
    if (request.outsideBounds && outsideNavigationBounds(from, request.outsideBounds))
      return { status: 'reached', path: [], length: 0 };
    const prepared = this.prepare(body, 'first-use'),
      q = prepared.query;
    const outside =
      request.outsideBounds && this.outsideDestinations(prepared, request, request.outsideBounds);
    if (outside && 'status' in outside) return outside;
    let last: NavigationResult = { status: 'no-route', path: [] };
    for (const to of outside ? outside.destinations : request.destinations) {
      if (!canStand(this.map, to, body)) continue;
      // Small XYZ extents prevent "nearest" from silently finding another storey.
      const halfExtents = { x: 0.3, y: MOVEMENT.projectionTolerance, z: 0.3 };
      const start = q.findNearestPoly(from, { halfExtents }),
        end = q.findNearestPoly(to, { halfExtents });
      if (!start.success || !end.success || !start.nearestRef || !end.nearestRef) continue;
      const path = q.findPath(
        start.nearestRef,
        end.nearestRef,
        start.nearestPoint,
        end.nearestPoint,
        { maxPathPolys: SPATIAL_LIMITS.maxPathPoints },
      );
      const corridor = Array.from(path.polys.toTypedArray());
      path.polys.destroy();
      if ((path.status & (R.Detour.DT_OUT_OF_NODES | R.Detour.DT_BUFFER_TOO_SMALL)) !== 0) {
        last = { status: 'budget-exceeded', path: [] };
        continue;
      }
      if (
        !path.success ||
        corridor.at(-1) !== end.nearestRef ||
        (path.status & R.Detour.DT_PARTIAL_RESULT) !== 0
      )
        continue;
      const straight = q.findStraightPath(start.nearestPoint, end.nearestPoint, corridor, {
        maxStraightPathPoints: SPATIAL_LIMITS.maxPathPoints,
        straightPathOptions: R.Detour.DT_STRAIGHTPATH_ALL_CROSSINGS,
      });
      try {
        if (!straight.success || (straight.status & R.Detour.DT_BUFFER_TOO_SMALL) !== 0) {
          last = { status: 'budget-exceeded', path: [] };
          continue;
        }
        const raw = straight.straightPath.toTypedArray(),
          points: WorldPoint[] = [from];
        for (let i = 0; i < straight.straightPathCount * 3; i += 3)
          points.push({ x: raw[i]!, y: raw[i + 1]!, z: raw[i + 2]! });
        points.push(to);
        const projected = projectCorridor(this.map, points, from, to, body);
        if (!projected) {
          last = { status: 'unsafe-route', path: [] };
          continue;
        }
        let previous = from,
          length = 0;
        for (const p of projected) {
          length += distance3D(previous, p);
          previous = p;
        }
        return { status: 'reached', path: projected, length };
      } finally {
        straight.straightPath.destroy();
        straight.straightPathFlags.destroy();
        straight.straightPathRefs.destroy();
      }
    }
    if (outside?.overflow) return { status: 'budget-exceeded', path: [] };
    // A reachable exterior polygon without a physically validated corridor is an
    // incomplete geometric proof, not evidence that the person has no exit.
    return outside?.hasExterior && last.status === 'no-route'
      ? { status: 'unsafe-route', path: [] }
      : last;
  }

  /** Existential exit query over the same body-specific Detour graph. The circle
   * encloses the whole forbidden region: a route leaving it has already exited.
   * No partial node/buffer result can certify absence of an exit.
   * docs/projects/first-playable-world-tech-design.md#occupied-exits-through-shared-navigation
   */
  private outsideDestinations(
    prepared: Prepared,
    request: NavigationRequest,
    bounds: Bounds3,
  ): { destinations: SurfacePoint[]; overflow: boolean; hasExterior: boolean } | NavigationResult {
    const { query, mesh } = prepared,
      { from, body } = request;
    const start = query.findNearestPoly(from, {
      halfExtents: { x: 0.3, y: MOVEMENT.projectionTolerance, z: 0.3 },
    });
    if (!start.success || !start.nearestRef) return { status: 'unsafe-route', path: [] };
    const radius =
      Math.hypot(
        Math.max(
          Math.abs(bounds.min.x - start.nearestPoint.x),
          Math.abs(bounds.max.x - start.nearestPoint.x),
        ),
        Math.max(
          Math.abs(bounds.min.z - start.nearestPoint.z),
          Math.abs(bounds.max.z - start.nearestPoint.z),
        ),
      ) +
      MOVEMENT.cellSize * 2;
    const reachable = query.findPolysAroundCircle(start.nearestRef, start.nearestPoint, radius, {
      maxPolys: 4096,
    });
    if ((reachable.status & (R.Detour.DT_OUT_OF_NODES | R.Detour.DT_BUFFER_TOO_SMALL)) !== 0)
      return { status: 'budget-exceeded', path: [] };
    if (!reachable.success) return { status: 'unavailable', path: [] };
    const destinations: SurfacePoint[] = [],
      seen = new Set<string>();
    let hasExterior = false;
    // The SDK returns capacity-sized arrays; only resultCount entries are real.
    for (let index = 0; index < reachable.resultCount; index++) {
      const ref = reachable.resultRefs[index]!;
      const result = mesh.getTileAndPolyByRef(ref);
      if (!result.success) return { status: 'unavailable', path: [] };
      const vertices = Array.from({ length: result.poly.vertCount() }, (_, index) => {
        const offset = result.poly.verts(index) * 3;
        return {
          x: result.tile.verts(offset),
          y: result.tile.verts(offset + 1),
          z: result.tile.verts(offset + 2),
        };
      });
      for (const axis of ['x', 'y', 'z'] as const)
        for (const greater of [false, true]) {
          const edge = greater
            ? bounds.max[axis] + SPATIAL_LIMITS.epsilon
            : bounds.min[axis] - SPATIAL_LIMITS.epsilon;
          const region = clipOutsidePolygon(vertices, axis, edge, greater);
          if (!region.length) continue;
          hasExterior = true;
          const centre = region.reduce(
            (sum, p) => ({
              x: sum.x + p.x / region.length,
              y: sum.y + p.y / region.length,
              z: sum.z + p.z / region.length,
            }),
            { x: 0, y: 0, z: 0 },
          );
          for (const point of [centre, ...region]) {
            const tolerance = MOVEMENT.projectionTolerance;
            for (const surface of surfacesInBounds(this.map, {
              min: { x: point.x, y: point.y - tolerance, z: point.z },
              max: { x: point.x, y: point.y + tolerance, z: point.z },
            })) {
              if (!surfaceContains(surface, point)) continue;
              const supported = {
                x: point.x,
                y: surfaceHeight(surface, point.x, point.z),
                z: point.z,
                surfaceId: surface.id,
              };
              if (
                Math.abs(supported.y - point.y) > tolerance ||
                !outsideNavigationBounds(supported, bounds) ||
                !canStand(this.map, supported, body)
              )
                continue;
              const key = JSON.stringify([
                supported.surfaceId,
                supported.x,
                supported.y,
                supported.z,
              ]);
              if (seen.has(key)) continue;
              seen.add(key);
              // As with ordinary chosen destinations, attempt at most twelve complete
              // corridors. A positive proof suffices; untried goals remain explicit
              // budget exhaustion if every tried corridor fails.
              if (destinations.length === NAVIGATION_PAGE_SIZE)
                return { destinations, overflow: true, hasExterior };
              destinations.push(supported);
            }
          }
        }
    }
    return { destinations, overflow: false, hasExterior };
  }
}

/** Clip one convex navigation polygon to one exterior half-space. This selects
 * a goal region; all returned routes still pass ordinary physical projection.
 */
function clipOutsidePolygon(
  vertices: WorldPoint[],
  axis: 'x' | 'y' | 'z',
  edge: number,
  greater: boolean,
): WorldPoint[] {
  const output: WorldPoint[] = [];
  for (let i = 0; i < vertices.length; i++) {
    const from = vertices[i]!,
      to = vertices[(i + 1) % vertices.length]!;
    const insideFrom = greater ? from[axis] >= edge : from[axis] <= edge;
    const insideTo = greater ? to[axis] >= edge : to[axis] <= edge;
    if (insideFrom) output.push(from);
    if (insideFrom !== insideTo)
      output.push(interpolate(from, to, (edge - from[axis]) / (to[axis] - from[axis])));
  }
  return output;
}

/** Recast's raster heights are guidance, not the physical foot location. Split at exact patch
 * boundaries, keep named supports and explicit zero-distance seams, then sweep every segment.
 * Increasing projection tolerance must never permit a discontinuous jump between floors.
 */
function projectCorridor(
  map: SpatialMap,
  points: WorldPoint[],
  from: SurfacePoint,
  to: SurfacePoint,
  body: BodyProfile,
): SurfacePoint[] | null {
  const out: SurfacePoint[] = [];
  let current = from;
  const append = (p: SurfacePoint): boolean => {
    if (sameFoot(current, p)) return true;
    if (out.length >= SPATIAL_LIMITS.maxPathPoints || !canWalkSegment(map, current, p, body))
      return false;
    out.push(p);
    current = p;
    return true;
  };
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1]!,
      b = points[i]!;
    if (Math.hypot(b.x - a.x, b.z - a.z) < 1e-7) continue;
    // Reuse the physical support index: remote floors cannot support this corridor segment.
    const padding = MOVEMENT.projectionTolerance + SPATIAL_LIMITS.epsilon;
    const candidates = surfacesInBounds(map, {
      min: {
        x: Math.min(a.x, b.x) - padding,
        y: Math.min(a.y, b.y) - padding,
        z: Math.min(a.z, b.z) - padding,
      },
      max: {
        x: Math.max(a.x, b.x) + padding,
        y: Math.max(a.y, b.y) + padding,
        z: Math.max(a.z, b.z) + padding,
      },
    });
    const times = [0, 1];
    for (const s of candidates) {
      if (s.terrainHalf) {
        const start = surfaceDiagonalDistance(s, a);
        const delta = start - surfaceDiagonalDistance(s, b);
        if (Math.abs(delta) >= 1e-9) {
          const t = start / delta;
          if (t > 1e-7 && t < 1 - 1e-7 && surfaceContains(s, interpolate(a, b, t))) times.push(t);
        }
      }
      for (const [axis, edges] of [
        ['x', [s.minX, s.maxX]],
        ['z', [s.minZ, s.maxZ]],
      ] as const) {
        const delta = b[axis] - a[axis];
        if (Math.abs(delta) < 1e-9) continue;
        for (const edge of edges) {
          const t = (edge - a[axis]) / delta;
          if (t > 1e-7 && t < 1 - 1e-7) times.push(t);
        }
      }
    }
    const cuts = [...new Set(times)].sort((x, y) => x - y);
    for (let j = 1; j < cuts.length; j++) {
      if (cuts[j]! - cuts[j - 1]! < 1e-7) continue;
      const first = interpolate(a, b, cuts[j - 1]!),
        last = interpolate(a, b, cuts[j]!),
        mid = interpolate(first, last, 0.5);
      const choices = candidates
        .filter(
          (s) =>
            surfaceContains(s, mid) &&
            Math.abs(surfaceHeight(s, mid.x, mid.z) - mid.y) <= MOVEMENT.projectionTolerance,
        )
        .sort(
          (s, t) =>
            Number(t.id === current.surfaceId) - Number(s.id === current.surfaceId) ||
            Math.abs(surfaceHeight(s, mid.x, mid.z) - mid.y) -
              Math.abs(surfaceHeight(t, mid.x, mid.z) - mid.y) ||
            s.id.localeCompare(t.id),
        );
      let connected = false;
      for (const s of choices) {
        const entry = {
          x: first.x,
          y: surfaceHeight(s, first.x, first.z),
          z: first.z,
          surfaceId: s.id,
        };
        const exit = { x: last.x, y: surfaceHeight(s, last.x, last.z), z: last.z, surfaceId: s.id };
        // Preview both legs before mutating output; a failed candidate cannot leave a stray seam.
        if (!canWalkSegment(map, current, entry, body) || !canWalkSegment(map, entry, exit, body))
          continue;
        if (!append(entry) || !append(exit)) return null;
        connected = true;
        break;
      }
      if (!connected) return null;
    }
  }
  if (!append({ ...to })) return null;
  return simplifySurfacePath(map, from, out, body);
}
