import {
  MOVEMENT,
  SPATIAL_LIMITS,
  type BodyProfile,
  type Bounds3,
  type RayHit,
  type SpatialMap,
  type SurfacePoint,
  type WalkableSurface,
  type WorldPoint,
  type SpatialBlocker,
} from './types.js';
import { panelGeometry } from './finite-panel.js';
import { BoundsIndex, type BoundsQueryCursor } from './bounds-index.js';
import { bodyIntersects, type CollisionSolid } from './body-query.js';
import { segmentBoundsQuery } from './segment-bounds.js';
const EPS = SPATIAL_LIMITS.epsilon;
const SEAM_ROUNDING = 1e-12;
const EMPTY_IDS: ReadonlySet<string> = new Set();
export const distance3D = (a: WorldPoint, b: WorldPoint): number =>
  Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z);
/** Euclidean distance to the closed extent, including a zero interior distance. */
export function distanceBounds(bounds: Bounds3, point: WorldPoint): number {
  return Math.hypot(
    Math.max(bounds.min.x - point.x, point.x - bounds.max.x, 0),
    Math.max(bounds.min.y - point.y, point.y - bounds.max.y, 0),
    Math.max(bounds.min.z - point.z, point.z - bounds.max.z, 0),
  );
}
export const horizontalDistance = (
  a: Pick<WorldPoint, 'x' | 'z'>,
  b: Pick<WorldPoint, 'x' | 'z'>,
): number => Math.hypot(a.x - b.x, a.z - b.z);
/** Horizontal angular admission shared by native sight and its public guide. */
export function horizontalCone(origin: WorldPoint, heading: number, radians: number) {
  if (radians >= 2 * Math.PI) return (_point: WorldPoint) => true;
  const x = Math.sin(heading),
    z = Math.cos(heading),
    edge = Math.cos(radians / 2);
  return (point: WorldPoint) => {
    const dx = point.x - origin.x,
      dz = point.z - origin.z,
      length = Math.hypot(dx, dz);
    // The cone includes its boundary. Account only for arithmetic/trigonometric
    // rounding, not a world-authored angular or positional tolerance.
    const rounding = 8 * Number.EPSILON * (Math.abs(dx) + Math.abs(dz) + length);
    return dx * x + dz * z + rounding >= edge * length;
  };
}
export function finitePoint(p: unknown): p is WorldPoint {
  if (!p || typeof p !== 'object') return false;
  const v = p as WorldPoint;
  return (
    Number.isFinite(v.x) &&
    Number.isFinite(v.y) &&
    Number.isFinite(v.z) &&
    Math.max(Math.abs(v.x), Math.abs(v.y), Math.abs(v.z)) <= SPATIAL_LIMITS.maxExtent
  );
}
export function interpolate(a: WorldPoint, b: WorldPoint, t: number): WorldPoint {
  return { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, z: a.z + (b.z - a.z) * t };
}
export function surfaceHeight(surface: WalkableSurface, x: number, z: number): number {
  return surface.y + (x - surface.minX) * surface.slopeX + (z - surface.minZ) * surface.slopeZ;
}
// Outward unit normal keeps margins and tolerances in metres on non-square patches.
function terrainDiagonal(s: WalkableSurface): Plane {
  const width = s.maxX - s.minX,
    depth = s.maxZ - s.minZ;
  const length = (s.terrainHalf === 'min' ? 1 : -1) * Math.hypot(width, depth);
  const x = depth / length,
    z = width / length;
  return [x, 0, z, x * s.minX + z * s.maxZ];
}
function diagonalDistance([x, , z, bound]: Plane, p: Pick<WorldPoint, 'x' | 'z'>): number {
  return bound - (x * p.x + z * p.z);
}
/** Signed metres inside the diagonal edge. Rectangles have no diagonal constraint. */
export function surfaceDiagonalDistance(
  s: WalkableSurface,
  p: Pick<WorldPoint, 'x' | 'z'>,
): number {
  if (!s.terrainHalf) return Infinity;
  const [nx, , nz] = terrainDiagonal(s);
  // Stay in patch coordinates so a step ending on the seam keeps its support.
  return (s.minX - p.x) * nx + (s.maxZ - p.z) * nz;
}
/** Clip a cell run or the entire patch in XZ winding order, starting at min/min.
 * The affine height always uses the original surface origin. */
export function surfacePolygon(
  s: WalkableSurface,
  minX = s.minX,
  maxX = s.maxX,
  minZ = s.minZ,
  maxZ = s.maxZ,
): WorldPoint[] {
  const point = (x: number, z: number) => ({ x, y: surfaceHeight(s, x, z), z });
  const corners = [point(minX, minZ), point(maxX, minZ), point(maxX, maxZ), point(minX, maxZ)];
  if (!s.terrainHalf) return corners;
  if (minX === s.minX && maxX === s.maxX && minZ === s.minZ && maxZ === s.maxZ) {
    corners.splice(s.terrainHalf === 'min' ? 2 : 0, 1);
    return corners;
  }
  const plane = terrainDiagonal(s);
  const distance = (p: WorldPoint) => {
    const d = diagonalDistance(plane, p);
    // Normalize rounding at a shared vertex so a crossing doesn't duplicate it.
    return Math.abs(d) <= SEAM_ROUNDING ? 0 : d;
  };
  const polygon: WorldPoint[] = [];
  let a = corners[3]!,
    da = distance(a);
  for (const b of corners) {
    const db = distance(b);
    if ((da < 0 && db > 0) || (da > 0 && db < 0)) {
      const t = da / (da - db);
      polygon.push(point(a.x + (b.x - a.x) * t, a.z + (b.z - a.z) * t));
    }
    if (db >= 0) polygon.push(b);
    a = b;
    da = db;
  }
  return polygon;
}
/** First physically usable support in this column, ordered around the supplied
 * elevation. This selects no route, destination preference or personal fact. */
export function standingSurfaceAt(
  map: SpatialMap,
  x: number,
  z: number,
  referenceY: number,
  body: BodyProfile,
): SurfacePoint | undefined {
  return surfacesInBounds(map, {
    min: { x, y: -Infinity, z },
    max: { x, y: Infinity, z },
  })
    .map((surface) => ({ x, y: surfaceHeight(surface, x, z), z, surfaceId: surface.id }))
    .sort(
      (a, b) =>
        Math.abs(a.y - referenceY) - Math.abs(b.y - referenceY) ||
        a.surfaceId.localeCompare(b.surfaceId),
    )
    .find((point) => canStand(map, point, body));
}

/** Probe a support column at an already selected distance along a horizontal ray. */
export function standingSurfaceAlong(
  map: SpatialMap,
  origin: WorldPoint,
  direction: Pick<WorldPoint, 'x' | 'z'>,
  distance: number,
  body: BodyProfile,
): SurfacePoint | undefined {
  return standingSurfaceAt(
    map,
    origin.x + direction.x * distance,
    origin.z + direction.z * distance,
    origin.y,
    body,
  );
}
export function surfaceContains(
  surface: WalkableSurface,
  point: Pick<WorldPoint, 'x' | 'z'>,
  margin = 0,
): boolean {
  return (
    point.x >= surface.minX + margin - EPS &&
    point.x <= surface.maxX - margin + EPS &&
    point.z >= surface.minZ + margin - EPS &&
    point.z <= surface.maxZ - margin + EPS &&
    surfaceDiagonalDistance(surface, point) >= margin - EPS
  );
}
/** Fit a centred XZ rectangle inside the patch. Check the returned site against
 * the terrain mask with surfaceSupportsRectangle before placing anything. */
export function clampSurfaceFootprint(
  surface: WalkableSurface,
  x: number,
  z: number,
  halfX: number,
  halfZ: number,
): Pick<WorldPoint, 'x' | 'z'> | null {
  const left = surface.minX + halfX,
    right = surface.maxX - halfX;
  const near = surface.minZ + halfZ,
    far = surface.maxZ - halfZ;
  if (left > right || near > far) return null;
  x = Math.max(left, Math.min(right, x));
  z = Math.max(near, Math.min(far, z));
  if (!surface.terrainHalf) return { x, z };
  // Slide towards the retained corner until the opposite corner fits.
  const min = surface.terrainHalf === 'min',
    sign = min ? 1 : -1;
  const cx = min ? left : right,
    cz = min ? near : far;
  const diagonal = terrainDiagonal(surface);
  const distance = (x: number, z: number) =>
    diagonalDistance(diagonal, { x: x + sign * halfX, z: z + sign * halfZ });
  const outside = -distance(x, z);
  if (outside <= 0) return { x, z };
  const inside = distance(cx, cz);
  if (inside < 0) return null;
  const t = outside / (outside + inside);
  return { x: x + t * (cx - x), z: z + t * (cz - z) };
}
/** Complete rectangular support, including holes in raster ground between its corners.
 * Native surface/cell ownership remains here; consumers do not restate terrain laws. */
export function surfaceSupportsRectangle(
  map: SpatialMap,
  surface: WalkableSurface,
  footprint: Pick<WalkableSurface, 'minX' | 'maxX' | 'minZ' | 'maxZ'>,
): boolean {
  if (
    !surfaceContains(surface, { x: footprint.minX, z: footprint.minZ }) ||
    !surfaceContains(surface, { x: footprint.maxX, z: footprint.maxZ })
  )
    return false;
  if (!surface.terrain) return true;
  if (
    footprint.minX < 0 ||
    footprint.minZ < 0 ||
    footprint.maxX > map.width - 1 ||
    footprint.maxZ > map.height - 1
  )
    return false;
  for (let z = Math.floor(footprint.minZ + 0.5); z < Math.ceil(footprint.maxZ + 0.5); z++)
    for (let x = Math.floor(footprint.minX + 0.5); x < Math.ceil(footprint.maxX + 0.5); x++)
      if (!terrainWalkable(map, { x, y: 0, z })) return false;
  return true;
}
/** A disk can touch a cell boundary without occupying the square beyond it. */
export function surfaceSupportsDisk(
  map: SpatialMap,
  surface: WalkableSurface,
  centre: Pick<WorldPoint, 'x' | 'z'>,
  radius: number,
): boolean {
  if (!surfaceContains(surface, centre, radius)) return false;
  if (!surface.terrain) return true;
  if (
    centre.x - radius < 0 ||
    centre.z - radius < 0 ||
    centre.x + radius > map.width - 1 ||
    centre.z + radius > map.height - 1
  )
    return false;
  for (let z = Math.floor(centre.z - radius + 0.5); z < Math.ceil(centre.z + radius + 0.5); z++)
    for (let x = Math.floor(centre.x - radius + 0.5); x < Math.ceil(centre.x + radius + 0.5); x++) {
      const dx = Math.max(Math.abs(centre.x - x) - 0.5, 0);
      const dz = Math.max(Math.abs(centre.z - z) - 0.5, 0);
      if (dx * dx + dz * dz < radius * radius && !terrainWalkable(map, { x, y: 0, z }))
        return false;
    }
  return true;
}
export function surfaceById(map: SpatialMap, id: string): WalkableSurface | undefined {
  return preparedShapes(map).supportById.get(id);
}
export function terrainWalkable(map: SpatialMap, point: WorldPoint): boolean {
  if (point.x < 0 || point.z < 0 || point.x > map.width - 1 || point.z > map.height - 1)
    return false;
  const tile = map.tiles[Math.round(point.z)]?.[Math.round(point.x)];
  return tile !== undefined && map.terrain[tile]?.walkable === true;
}
/** Resolve exact support only. Never snap an unspecified point to a different floor. */
export function resolveSupport(
  map: SpatialMap,
  point: WorldPoint,
  surfaceId?: string,
): SurfacePoint | null {
  if (!finitePoint(point)) return null;
  if (surfaceId) {
    const surface = surfaceById(map, surfaceId);
    if (!surface || !surfaceContains(surface, point)) return null;
    const y = surfaceHeight(surface, point.x, point.z);
    return Math.abs(y - point.y) <= SPATIAL_LIMITS.supportTolerance &&
      (!surface.terrain || terrainWalkable(map, point))
      ? { x: point.x, y, z: point.z, surfaceId: surface.id }
      : null;
  }
  let best: SurfacePoint | null = null,
    bestOrder = Infinity;
  preparedShapes(map).supportIndex.visit(
    (bounds) =>
      columnIntersects(bounds, point) &&
      bounds.min.y <= point.y + SPATIAL_LIMITS.supportTolerance &&
      bounds.max.y >= point.y - SPATIAL_LIMITS.supportTolerance,
    ({ surface, order }) => {
      if (!surfaceContains(surface, point)) return false;
      const y = surfaceHeight(surface, point.x, point.z);
      if (
        order < bestOrder &&
        Math.abs(y - point.y) <= SPATIAL_LIMITS.supportTolerance &&
        (!surface.terrain || terrainWalkable(map, point))
      ) {
        best = { x: point.x, y, z: point.z, surfaceId: surface.id };
        bestOrder = order;
      }
      return false;
    },
  );
  return best;
}
function columnIntersects(bounds: Bounds3, point: WorldPoint): boolean {
  return (
    point.x >= bounds.min.x - EPS &&
    point.x <= bounds.max.x + EPS &&
    point.z >= bounds.min.z - EPS &&
    point.z <= bounds.max.z + EPS
  );
}
export function supportBelow(map: SpatialMap, point: WorldPoint): SurfacePoint | null {
  let best: SurfacePoint | null = null,
    bestOrder = Infinity;
  preparedShapes(map).supportIndex.visit(
    (bounds) => columnIntersects(bounds, point) && bounds.min.y <= point.y + EPS,
    ({ surface, order }) => {
      if (!surfaceContains(surface, point)) return false;
      const y = surfaceHeight(surface, point.x, point.z);
      if (y <= point.y + EPS && (!best || y > best.y || (y === best.y && order < bestOrder))) {
        best = { x: point.x, y, z: point.z, surfaceId: surface.id };
        bestOrder = order;
      }
      return false;
    },
  );
  return best;
}
/** Candidate support patches; callers still check plane height, stance and exact reach. */
export function surfacesInBounds(map: SpatialMap, bounds: Bounds3): WalkableSurface[] {
  const found: Array<{ surface: WalkableSurface; order: number }> = [];
  preparedShapes(map).supportIndex.visit(
    (b) =>
      b.min.x <= bounds.max.x + EPS &&
      b.max.x >= bounds.min.x - EPS &&
      b.min.y <= bounds.max.y + EPS &&
      b.max.y >= bounds.min.y - EPS &&
      b.min.z <= bounds.max.z + EPS &&
      b.max.z >= bounds.min.z - EPS,
    (entry) => {
      found.push(entry);
      return false;
    },
  );
  return found.sort((a, b) => a.order - b.order).map((entry) => entry.surface);
}
/** Bounded preparation for physical-source producers. Exhaustion is an unfinished
 * candidate search, never a claim that the remaining surfaces are absent. */
export function querySurfacesInBounds(
  map: SpatialMap,
  bounds: Bounds3,
  allowance: number,
  cursor?: BoundsQueryCursor,
) {
  const result = preparedShapes(map).supportIndex.query(
    (b) =>
      b.min.x <= bounds.max.x + EPS &&
      b.max.x >= bounds.min.x - EPS &&
      b.min.y <= bounds.max.y + EPS &&
      b.max.y >= bounds.min.y - EPS &&
      b.min.z <= bounds.max.z + EPS &&
      b.max.z >= bounds.min.z - EPS,
    allowance,
    cursor,
  );
  return { ...result, values: result.values.map((entry) => entry.surface) };
}
// Halfspaces ax + by + cz <= d allow the same finite slabs/wedges to serve rays and body sweeps.
type Plane = readonly [number, number, number, number];
function boxPlanes(bounds: Bounds3): Plane[] {
  return [
    [1, 0, 0, bounds.max.x],
    [-1, 0, 0, -bounds.min.x],
    [0, 1, 0, bounds.max.y],
    [0, -1, 0, -bounds.min.y],
    [0, 0, 1, bounds.max.z],
    [0, 0, -1, -bounds.min.z],
  ];
}
function surfacePlanes(s: WalkableSurface): Plane[] {
  const intercept = s.y - s.minX * s.slopeX - s.minZ * s.slopeZ;
  return [
    s.terrainHalf === 'min' ? terrainDiagonal(s) : [1, 0, 0, s.maxX],
    s.terrainHalf === 'max' ? terrainDiagonal(s) : [-1, 0, 0, -s.minX],
    [0, 0, 1, s.maxZ],
    [0, 0, -1, -s.minZ],
    [-s.slopeX, 1, -s.slopeZ, intercept],
    s.solidBase === undefined
      ? [s.slopeX, -1, s.slopeZ, s.thickness - intercept]
      : [0, -1, 0, -s.solidBase],
  ];
}
/** Matching top and bottom at both ends proves the entire affine interval. */
function matchingColumn(s: WalkableSurface, t: WalkableSurface, x: number, z: number) {
  const a = surfaceHeight(s, x, z),
    b = surfaceHeight(t, x, z);
  return (
    Math.abs(a - b) <= SEAM_ROUNDING &&
    Math.abs((s.solidBase ?? a - s.thickness) - (t.solidBase ?? b - t.thickness)) <= SEAM_ROUNDING
  );
}
function terrainSide(s: WalkableSurface, face: number) {
  if (!s.terrain || s.terrainHalf === (face % 2 === 0 ? 'min' : 'max')) return;
  return face < 2
    ? ([face === 0 ? s.maxX : s.minX, s.minZ, s.maxZ] as const)
    : ([face === 2 ? s.maxZ : s.minZ, s.minX, s.maxX] as const);
}
/** Determine internal faces once per map. A long edge can meet several
 * shorter neighbours. Keep exposed sides, steps and gaps inset. */
function markTerrainFaces(shapes: PreparedShape[], index: BoundsIndex<PreparedShape>) {
  const groups = new Map<string, PreparedShape[]>();
  const spans: [number, number][] = [];
  for (const shape of shapes) {
    const s = shape.surface;
    if (!s?.terrain) continue;
    for (let face = 0; face < 4; face++) {
      const edge = terrainSide(s, face);
      if (!edge) continue;
      const [axis, lo, hi] = edge;
      const alongZ = face < 2;
      spans.length = 0;
      index.visit(
        (b) =>
          alongZ
            ? b.min.x <= axis && b.max.x >= axis && b.min.z < hi && b.max.z > lo
            : b.min.z <= axis && b.max.z >= axis && b.min.x < hi && b.max.x > lo,
        (candidate) => {
          const t = candidate.surface;
          if (!t || s.levelId !== t.levelId) return false;
          const other = terrainSide(t, face ^ 1);
          if (!other || other[0] !== axis) return false;
          const a = Math.max(lo, other[1]),
            b = Math.min(hi, other[2]);
          const matches = (p: number) =>
            alongZ ? matchingColumn(s, t, axis, p) : matchingColumn(s, t, p, axis);
          if (!matches(a) || !matches(b)) return false;
          spans.push([a, b]);
          return a === lo && b === hi;
        },
      );
      let end = lo;
      for (const [a, b] of spans.sort((a, b) => a[0] - b[0])) {
        if (a > end) break;
        end = Math.max(end, b);
      }
      if (end === hi) shape.sharedFaces = (shape.sharedFaces ?? 0) | (1 << face);
    }
    if (!s.terrainHalf) continue;
    const key = JSON.stringify([s.levelId, s.minX, s.maxX, s.minZ, s.maxZ]);
    const group = groups.get(key);
    if (group) group.push(shape);
    else groups.set(key, [shape]);
  }
  for (const group of groups.values()) {
    for (const min of group) {
      const s = min.surface!;
      if (s.terrainHalf !== 'min') continue;
      const max = group.find((candidate) => {
        const t = candidate.surface!;
        if (t.terrainHalf !== 'max' || (candidate.sharedFaces ?? 0) & (1 << 1)) return false;
        return matchingColumn(s, t, s.minX, s.maxZ) && matchingColumn(s, t, s.maxX, s.minZ);
      });
      if (max) {
        min.sharedFaces = (min.sharedFaces ?? 0) | (1 << 0);
        max.sharedFaces = (max.sharedFaces ?? 0) | (1 << 1);
      }
    }
  }
}
// The positive-facing side (Min half on a diagonal) owns the seam.
function planeInset(sharedFaces: number | undefined, index: number) {
  return ((sharedFaces ?? 0) & (1 << index)) === 0
    ? EPS
    : index % 2 === 0
      ? -SEAM_ROUNDING
      : SEAM_ROUNDING;
}
function clipSegment(
  from: WorldPoint,
  to: WorldPoint,
  shape: SightObstacle & Pick<PreparedShape, 'surface'>,
  body?: BodyProfile,
): [number, number] | null {
  const sharedFaces = body ? undefined : shape.sharedFaces;
  let enter = 0,
    exit = 1;
  for (let i = 0; i < shape.planes.length; i++) {
    const [a, b, c, bound] = shape.planes[i]!;
    // The round body's projection on a vertical diagonal is its radius.
    // A box overestimates the interval over which we must clear the adjacent slope.
    const expansion = body
      ? (body.radius + MOVEMENT.skin) *
          (shape.surface && b === 0 && a !== 0 && c !== 0
            ? Math.hypot(a, c)
            : Math.abs(a) + Math.abs(c)) +
        Math.max(0, -b * body.height) +
        Math.abs(b) * MOVEMENT.skin
      : 0;
    const origin = a * from.x + b * from.y + c * from.z;
    const delta = a * (to.x - from.x) + b * (to.y - from.y) + c * (to.z - from.z);
    const inset = planeInset(sharedFaces, i);
    const limit = bound + expansion - inset;
    if (Math.abs(delta) < Math.abs(inset)) {
      if (origin > limit || (inset === SEAM_ROUNDING && origin === limit)) return null;
      continue;
    }
    const t = (limit - origin) / delta;
    if (delta < 0) enter = Math.max(enter, t);
    else exit = Math.min(exit, t);
    if (enter > exit) return null;
  }
  return enter <= 1 && exit >= 0 ? [Math.max(0, enter), Math.min(1, exit)] : null;
}
interface PreparedShape {
  panel?: SpatialBlocker['panel'];
  surface?: WalkableSurface;
  id: string;
  kind: 'surface' | 'blocker';
  planes: Plane[];
  /** Bit per vertical plane (+X, -X, +Z, -Z). A diagonal replaces one X plane. */
  sharedFaces?: number;
  /** Unshrunk corners and edge directions for exact separating-axis rejection. */
  vertices: WorldPoint[];
  edges: WorldPoint[];
  bounds: Bounds3;
  movement: boolean;
  sight: boolean;
  transmission: number;
}
interface SupportEntry {
  surface: WalkableSurface;
  order: number;
}
interface StanceMemo {
  radius: number;
  height: number;
  maxSlope: number;
  allowed: boolean;
}
interface PreparedGeometry {
  revision: number;
  terrain: SpatialMap['terrain'];
  shapes: PreparedShape[];
  blockers: SpatialBlocker[];
  supports: WalkableSurface[];
  supportById: Map<string, WalkableSurface>;
  shapeIndex: BoundsIndex<PreparedShape>;
  supportIndex: BoundsIndex<SupportEntry>;
  stances: WeakMap<SurfacePoint, StanceMemo>;
  features?: { byId: Map<string, PhysicalFeature>; index: BoundsIndex<PhysicalFeature> };
}
/** Exact source-owned convex pieces, shared by all receivers. Source names and
 * hidden topology stay here; receivers disclose only certified local extents. */
export interface PhysicalFeature {
  movement: boolean;
  id: string;
  sourceId: string;
  kind: 'support' | 'solid-face';
  vertices: [WorldPoint, WorldPoint, WorldPoint, WorldPoint];
  /** Excludes repeated vertices and internal triangulation edges. */
  physicalEdges: [boolean, boolean, boolean, boolean];
  normal: WorldPoint;
  bounds: Bounds3;
}
function featureBounds(points: readonly WorldPoint[]): Bounds3 {
  return {
    min: {
      x: Math.min(...points.map((p) => p.x)),
      y: Math.min(...points.map((p) => p.y)),
      z: Math.min(...points.map((p) => p.z)),
    },
    max: {
      x: Math.max(...points.map((p) => p.x)),
      y: Math.max(...points.map((p) => p.y)),
      z: Math.max(...points.map((p) => p.z)),
    },
  };
}
function physicalFeatures(map: SpatialMap) {
  const prepared = preparedShapes(map);
  if (prepared.features) return prepared.features;
  const values: PhysicalFeature[] = [];
  const addSupport = (
    surface: WalkableSurface,
    minX: number,
    maxX: number,
    minZ: number,
    maxZ: number,
  ) => {
    if (maxX <= minX || maxZ <= minZ) return;
    const polygon = surfacePolygon(surface, minX, maxX, minZ, maxZ);
    if (polygon.length < 3) return;
    const length = Math.hypot(surface.slopeX, 1, surface.slopeZ);
    const key = ['support', surface.id, surface.levelId, minX, maxX, minZ, maxZ];
    const add = (
      vertices: PhysicalFeature['vertices'],
      physicalEdges: PhysicalFeature['physicalEdges'],
      index?: number,
    ) =>
      values.push({
        movement: true,
        id: JSON.stringify(index === undefined ? key : [...key, index]),
        sourceId: surface.id,
        kind: 'support',
        vertices,
        physicalEdges,
        normal: {
          x: -surface.slopeX / length || 0,
          y: 1 / length,
          z: -surface.slopeZ / length || 0,
        },
        bounds: featureBounds(vertices),
      });
    // A clipped quadrilateral need not be a parallelogram. Keep ordinary
    // rectangles intact and fan clipped pieces into the existing triangle form.
    if (
      polygon.length === 4 &&
      polygon[0]!.x === minX &&
      polygon[0]!.z === minZ &&
      polygon[2]!.x === maxX &&
      polygon[2]!.z === maxZ
    ) {
      add([polygon[0]!, polygon[1]!, polygon[2]!, polygon[3]!], [true, true, true, true]);
    } else {
      for (let i = 1; i + 1 < polygon.length; i++) {
        add(
          [polygon[0]!, polygon[i]!, polygon[i + 1]!, polygon[i + 1]!],
          [i === 1, true, false, i + 2 === polygon.length],
          i,
        );
      }
    }
  };
  for (const surface of prepared.supports) {
    if (!surface.terrain) {
      addSupport(surface, surface.minX, surface.maxX, surface.minZ, surface.maxZ);
      continue;
    }
    // Merge compatible actual cell runs once. A hole or differing authored cell
    // remains a boundary; observers never independently subdivide the whole map.
    let active = new Map<string, { minX: number; maxX: number; minZ: number; maxZ: number }>();
    for (
      let z = Math.max(0, Math.floor(surface.minZ + 0.5));
      z <= Math.min(map.height - 1, Math.floor(surface.maxZ + 0.5));
      z++
    ) {
      const row = new Map<string, { minX: number; maxX: number; minZ: number; maxZ: number }>();
      let x = Math.max(0, Math.floor(surface.minX + 0.5));
      while (x <= Math.min(map.width - 1, Math.floor(surface.maxX + 0.5))) {
        const tile = map.tiles[z]?.[x];
        if (!tile || !map.terrain[tile]?.walkable) {
          x++;
          continue;
        }
        const start = x++;
        while (
          x <= Math.min(map.width - 1, Math.floor(surface.maxX + 0.5)) &&
          map.tiles[z]?.[x] === tile
        )
          x++;
        const minX = Math.max(surface.minX, start - 0.5, 0),
          maxX = Math.min(surface.maxX, x - 0.5, map.width - 1);
        const key = JSON.stringify([tile, minX, maxX]),
          old = active.get(key);
        const rectangle = {
          minX,
          maxX,
          minZ: old?.minZ ?? Math.max(surface.minZ, z - 0.5, 0),
          maxZ: Math.min(surface.maxZ, z + 0.5, map.height - 1),
        };
        row.set(key, rectangle);
        active.delete(key);
      }
      for (const rectangle of active.values())
        addSupport(surface, rectangle.minX, rectangle.maxX, rectangle.minZ, rectangle.maxZ);
      active = row;
    }
    for (const rectangle of active.values())
      addSupport(surface, rectangle.minX, rectangle.maxX, rectangle.minZ, rectangle.maxZ);
  }
  const pieces = new Map<string, number>();
  for (const shape of prepared.shapes) {
    const piece = (pieces.get(shape.id) ?? 0) + 1;
    pieces.set(shape.id, piece);
    // Terrain's planar support is already represented above. Slab sides and
    // solid faces are useful finite context, never a disclosed hidden volume.
    for (let ordinal = 0; ordinal < shape.planes.length; ordinal++) {
      if (shape.kind === 'surface' && ordinal === 4) continue;
      const [a, b, c, d] = shape.planes[ordinal]!,
        length = Math.hypot(a, b, c),
        normal = { x: a / length, y: b / length, z: c / length };
      const points = shape.vertices.filter(
        (p, index, vertices) =>
          Math.abs(a * p.x + b * p.y + c * p.z - d) <= EPS * 4 &&
          !vertices.slice(0, index).some((other) => distance3D(p, other) <= EPS),
      );
      if (points.length !== 3 && points.length !== 4) continue;
      const centre = {
        x: points.reduce((n, p) => n + p.x, 0) / points.length,
        y: points.reduce((n, p) => n + p.y, 0) / points.length,
        z: points.reduce((n, p) => n + p.z, 0) / points.length,
      };
      const u = {
          x: points[0]!.x - centre.x,
          y: points[0]!.y - centre.y,
          z: points[0]!.z - centre.z,
        },
        v = cross(normal, u);
      const dot = (p: WorldPoint, q: WorldPoint) =>
        (p.x - centre.x) * q.x + (p.y - centre.y) * q.y + (p.z - centre.z) * q.z;
      points.sort((p, q) => Math.atan2(dot(p, v), dot(p, u)) - Math.atan2(dot(q, v), dot(q, u)));
      const triangle = points.length === 3;
      if (triangle) points.push(points[2]!);
      values.push({
        movement: shape.movement,
        id: JSON.stringify(['face', shape.kind, shape.id, piece, ordinal]),
        sourceId: shape.id,
        kind: 'solid-face',
        vertices: points as PhysicalFeature['vertices'],
        physicalEdges: [true, true, !triangle, true],
        normal,
        bounds: featureBounds(points),
      });
    }
  }
  return (prepared.features = {
    byId: new Map(values.map((value) => [value.id, value])),
    index: new BoundsIndex(values.map((value) => ({ value, bounds: value.bounds }))),
  });
}
export function physicalFeatureById(map: SpatialMap, id: string): PhysicalFeature | undefined {
  return physicalFeatures(map).byId.get(id);
}
export function queryPhysicalFeatures(
  map: SpatialMap,
  bounds: Bounds3,
  allowance: number,
  cursor?: BoundsQueryCursor,
  selection?: { intersects?: (bounds: Bounds3) => boolean; priority?: (bounds: Bounds3) => number },
) {
  return physicalFeatures(map).index.query(
    (b) =>
      b.min.x <= bounds.max.x &&
      b.max.x >= bounds.min.x &&
      b.min.y <= bounds.max.y &&
      b.max.y >= bounds.min.y &&
      b.min.z <= bounds.max.z &&
      b.max.z >= bounds.min.z &&
      (!selection?.intersects || selection.intersects(b)),
    allowance,
    cursor,
    selection?.priority,
  );
}
const shapeCache = new WeakMap<SpatialMap, PreparedGeometry>();
function surfaceHull(s: WalkableSurface): { vertices: WorldPoint[]; edges: WorldPoint[] } {
  const vertices: WorldPoint[] = [];
  for (const x of [s.minX, s.maxX])
    for (const z of [s.minZ, s.maxZ]) {
      if (
        (s.terrainHalf === 'min' && x === s.maxX && z === s.maxZ) ||
        (s.terrainHalf === 'max' && x === s.minX && z === s.minZ)
      )
        continue;
      const top = surfaceHeight(s, x, z);
      vertices.push({ x, y: top, z }, { x, y: s.solidBase ?? top - s.thickness, z });
    }
  const edges = [
    { x: 1, y: s.slopeX, z: 0 },
    { x: 0, y: s.slopeZ, z: 1 },
    { x: 0, y: 1, z: 0 },
    { x: 1, y: 0, z: 0 },
    { x: 0, y: 0, z: 1 },
  ];
  if (s.terrainHalf) {
    const [a, , c] = terrainDiagonal(s);
    edges.push({ x: c, y: c * s.slopeX - a * s.slopeZ, z: -a });
    if (s.solidBase !== undefined) edges.push({ x: c, y: 0, z: -a });
  }
  return { vertices, edges };
}
function surfaceBounds(s: WalkableSurface, topOnly = false): Bounds3 {
  const ys = surfacePolygon(s).map((p) => p.y);
  return {
    min: {
      x: s.minX,
      y: topOnly ? Math.min(...ys) : (s.solidBase ?? Math.min(...ys) - s.thickness),
      z: s.minZ,
    },
    max: { x: s.maxX, y: Math.max(...ys), z: s.maxZ },
  };
}
function preparedShapes(map: SpatialMap) {
  const cached = shapeCache.get(map);
  if (cached?.revision === map.spatial.revision && cached.terrain === map.terrain) return cached;
  const pieceCount = map.spatial.blockers.reduce(
    (count, blocker) => count + (blocker.boxes?.length ?? 1),
    0,
  );
  if (pieceCount > SPATIAL_LIMITS.maxBlockers)
    throw new Error('Spatial query geometry exceeds its complete-query budget.');
  // Keep one source identity across exact pieces. Ray contacts and ignored IDs
  // still name the real obstacle, while its enclosing bounds never fill a hole.
  const blockers: SpatialBlocker[] = [];
  for (const blocker of map.spatial.blockers) {
    if (!blocker.boxes) blockers.push(blocker);
    else {
      const { boxes, ...properties } = blocker;
      for (const bounds of boxes) blockers.push({ ...properties, bounds });
    }
  }

  const ground = map.spatial.surfaces.filter((surface) => surface.terrain);
  // Compile authored cell solids once with the map, never once per actor or query.
  const terrainNames = new Map<string, string>();
  for (let z = 0; z < map.height; z++)
    for (let x = 0; x < map.width; x++) {
      const tile = map.tiles[z]?.[x],
        solid = tile === undefined ? undefined : map.terrain[tile]?.solid;
      if (solid) {
        // Cell solids remain attached to raised ground, including a slope junction.
        const heights = [-0.5, 0.5].flatMap((dx) =>
          [-0.5, 0.5].map((dz) => {
            const px = Math.max(0, Math.min(map.width - 1, x + dx));
            const pz = Math.max(0, Math.min(map.height - 1, z + dz));
            const surface = ground.find((s) => surfaceContains(s, { x: px, z: pz }));
            return surface ? surfaceHeight(surface, px, pz) : 0;
          }),
        );
        const id = `terrain-solid:${x}:${z}`;
        terrainNames.set(id, solid.name);
        blockers.push({
          id,
          bounds: {
            min: { x: x - 0.5, y: Math.min(...heights), z: z - 0.5 },
            max: { x: x + 0.5, y: Math.max(...heights) + solid.height, z: z + 0.5 },
          },
          movement: solid.movement,
          sight: solid.sight,
          acousticTransmission: solid.acousticTransmission,
          material: solid.material,
        });
      }
    }
  if (
    blockers.length > SPATIAL_LIMITS.maxBlockers ||
    map.spatial.surfaces.length > SPATIAL_LIMITS.maxSurfaces
  )
    throw new Error('Spatial query geometry exceeds its complete-query budget.');
  const shapes: PreparedShape[] = map.spatial.surfaces.map((surface) => ({
    id: surface.id,
    surface,
    kind: 'surface',
    planes: surfacePlanes(surface),
    ...surfaceHull(surface),
    bounds: surfaceBounds(surface),
    movement: true,
    sight: true,
    transmission: surface.acousticTransmission,
  }));
  shapes.push(
    ...blockers.map(
      (b): PreparedShape => ({
        id: b.id,
        kind: 'blocker',
        panel: b.panel,
        ...solidGeometry(b),
        bounds: b.bounds,
        movement: b.movement,
        sight: b.sight,
        transmission: b.acousticTransmission,
      }),
    ),
  );
  const supports = [
    ...map.spatial.surfaces,
    ...blockers
      .filter((b) => terrainNames.has(b.id) && b.movement)
      .map(
        (b): WalkableSurface => ({
          id: b.id,
          name: terrainNames.get(b.id)!,
          levelId:
            map.spatial.surfaces.find((s) => s.terrain)?.levelId ?? map.spatial.levels[0]!.id,
          minX: b.bounds.min.x,
          maxX: b.bounds.max.x,
          minZ: b.bounds.min.z,
          maxZ: b.bounds.max.z,
          y: b.bounds.max.y,
          slopeX: 0,
          slopeZ: 0,
          thickness: b.bounds.max.y - b.bounds.min.y,
          acousticTransmission: b.acousticTransmission,
          material: b.material,
        }),
      ),
  ];
  const shapeIndex = new BoundsIndex(shapes.map((s) => ({ value: s, bounds: s.bounds })));
  markTerrainFaces(shapes, shapeIndex);
  const result: PreparedGeometry = {
    revision: map.spatial.revision,
    terrain: map.terrain,
    stances: new WeakMap(),
    shapes,
    blockers,
    supports,
    supportById: new Map(supports.map((s) => [s.id, s])),
    shapeIndex,
    supportIndex: new BoundsIndex(
      supports.map((surface, order) => ({
        value: { surface, order },
        bounds: surfaceBounds(surface, true),
      })),
    ),
  };
  shapeCache.set(map, result);
  return result;
}
/** Solid tops derive from the same authored cells as their collision volume; no second
 * writable terrain geometry is introduced. */
export function supportSurfaces(map: SpatialMap): readonly WalkableSurface[] {
  return preparedShapes(map).supports;
}
export function spatialBlockers(map: SpatialMap): readonly SpatialBlocker[] {
  return preparedShapes(map).blockers;
}
/** Conservative full-extent candidates from the existing physical shape index.
 * Exact overlap, range, visibility and disclosure remain with each caller. */
export function spatialBlockerCandidates(
  map: SpatialMap,
  bounds: Bounds3,
): Array<{ id: string; bounds: Bounds3 }> {
  const result: Array<{ id: string; bounds: Bounds3 }> = [];
  preparedShapes(map).shapeIndex.visit(
    (candidate) =>
      (['x', 'y', 'z'] as const).every(
        (axis) =>
          candidate.min[axis] <= bounds.max[axis] && candidate.max[axis] >= bounds.min[axis],
      ),
    (shape) => {
      if (shape.kind === 'blocker') result.push({ id: shape.id, bounds: shape.bounds });
      return false;
    },
  );
  return result;
}
function visitHits(
  map: SpatialMap,
  from: WorldPoint,
  to: WorldPoint,
  channel: 'sight' | 'sound' | 'movement',
  ignore: ReadonlySet<string>,
  body: BodyProfile | undefined,
  visit: (shape: PreparedShape, interval: [number, number]) => boolean,
): boolean {
  if (!finitePoint(from) || !finitePoint(to)) throw new Error('Invalid spatial ray.');
  return preparedShapes(map).shapeIndex.visit(segmentBoundsQuery(from, to, body), (shape) => {
    if (
      ignore.has(shape.id) ||
      (channel === 'sight' && !shape.sight) ||
      (channel === 'movement' && !shape.movement)
    )
      return false;
    const interval = clipSegment(from, to, shape, body);
    if (!interval) return false;
    if (channel === 'sound' && !body && shape.sharedFaces) {
      // A ray ending on the cut can cross only the rounding margin of
      // the other half. That artificial sliver is not a second solid.
      for (let i = 0; i < 4; i++) {
        if (!(shape.sharedFaces & (1 << i))) continue;
        const plane = shape.planes[i]!;
        const start = -diagonalDistance(plane, from),
          end = -diagonalDistance(plane, to);
        const limit = 1.5 * SEAM_ROUNDING;
        if (
          Math.max(start, end) > limit &&
          Math.abs(end - start) >= SEAM_ROUNDING &&
          Math.abs(start + (end - start) * interval[0]) <= limit &&
          Math.abs(start + (end - start) * interval[1]) <= limit
        )
          return false;
      }
    }
    return visit(shape, interval);
  });
}
export function rayHits(
  map: SpatialMap,
  from: WorldPoint,
  to: WorldPoint,
  channel: 'sight' | 'sound' | 'movement' = 'sight',
  ignore: ReadonlySet<string> = EMPTY_IDS,
  body?: BodyProfile,
): RayHit[] {
  const hits: RayHit[] = [];
  visitHits(map, from, to, channel, ignore, body, (shape, interval) => {
    hits.push({
      id: shape.id,
      kind: shape.kind,
      fraction: interval[0],
      exitFraction: interval[1],
      point: interpolate(from, to, interval[0]),
      transmission: shape.transmission,
    });
    return false;
  });
  return hits.sort((a, b) => a.fraction - b.fraction || a.id.localeCompare(b.id));
}
// A surface or corner touched only at one point is visible; penetration still blocks.
// Direct and prepared sight queries must agree. docs/spatial-world.md#seeing-and-hearing-in-3d
const blocksSight = (interval: readonly [number, number] | null): boolean =>
  !!interval && interval[0] < interval[1];
interface SightRegion {
  from: Bounds3;
  to: Bounds3;
  bounds: Bounds3;
  shapes: readonly PreparedShape[];
  certain?: boolean;
}
const sightRegions = new WeakMap<object, Map<string, SightRegion>>();
const sightAnswers = new WeakMap<object, Map<string, boolean>>();
const sightKey = (from: WorldPoint, to: WorldPoint) =>
  JSON.stringify([from.x, from.y, from.z, to.x, to.y, to.z]);
function rememberSight(
  geometry: PreparedGeometry,
  from: WorldPoint,
  to: WorldPoint,
  seen: boolean,
) {
  let answers = sightAnswers.get(geometry);
  if (!answers) sightAnswers.set(geometry, (answers = new Map()));
  if (answers.size >= 8192) answers.delete(answers.keys().next().value!);
  answers.set(sightKey(from, to), seen);
}
export interface SightRay {
  from: WorldPoint;
  to: WorldPoint;
}
export interface WalkingSegment {
  from: SurfacePoint;
  to: SurfacePoint;
  body: BodyProfile;
}
export type GeometryBatch = { readonly map: SpatialMap } & (
  | { readonly kind: 'sight'; readonly queries: readonly SightRay[] }
  | { readonly kind: 'walking'; readonly queries: readonly WalkingSegment[] }
);
const pendingSight = new WeakMap<GeometryBatch, PreparedGeometry>();
/** Cheap region proofs finish locally. Only unresolved rays need host computation.
 * The immutable request owns exact geometry/points; no character knowledge crosses it. */
export function prepareSightBatch(
  map: SpatialMap,
  rays: readonly SightRay[],
): GeometryBatch | undefined {
  const geometry = preparedShapes(map),
    pending: SightRay[] = [],
    pendingKeys = new Set<string>();
  for (const ray of rays) {
    const key = sightKey(ray.from, ray.to);
    if (pendingKeys.has(key) || sightAnswers.get(geometry)?.has(key)) continue;
    const region = sightRegion(geometry, ray.from, ray.to);
    if (region && (region.certain !== undefined || region.shapes.length < 4)) {
      rememberSight(geometry, ray.from, ray.to, clearRegion(region, ray.from, ray.to));
      continue;
    }
    pendingKeys.add(key);
    pending.push(
      Object.freeze({ from: Object.freeze({ ...ray.from }), to: Object.freeze({ ...ray.to }) }),
    );
  }
  if (!pending.length) return;
  const batch = Object.freeze({ map, kind: 'sight' as const, queries: Object.freeze(pending) });
  pendingSight.set(batch, geometry);
  return batch;
}
export function evaluateGeometryBatch(batch: GeometryBatch): boolean[] {
  return batch.kind === 'sight'
    ? batch.queries.map((ray) => clearSegment(batch.map, ray.from, ray.to))
    : batch.queries.map((segment) =>
        canWalkSegment(batch.map, segment.from, segment.to, segment.body),
      );
}
/** Install results of the trusted geometry executor only for its unchanged request.
 * Public commands/model output never accept these host-owned preparations. */
export function completeGeometryBatch(batch: GeometryBatch, results?: readonly boolean[]): void {
  if (batch.kind === 'walking') {
    const geometry = pendingWalking.get(batch);
    if (!geometry) return;
    results ??= evaluateGeometryBatch(batch);
    if (
      geometry !== preparedShapes(batch.map) ||
      results.length !== batch.queries.length ||
      results.some((v) => typeof v !== 'boolean')
    )
      throw new Error('Walking preparation changed or is incomplete.');
    batch.queries.forEach((query, index) => rememberWalking(geometry, query, results![index]!));
    pendingWalking.delete(batch);
    return;
  }
  const geometry = pendingSight.get(batch);
  if (!geometry && results === undefined) return;
  results ??= evaluateGeometryBatch(batch);
  if (
    !geometry ||
    geometry !== preparedShapes(batch.map) ||
    results.length !== batch.queries.length ||
    results.some((value) => typeof value !== 'boolean')
  )
    throw new Error('Sight preparation changed or is incomplete.');
  batch.queries.forEach((ray, index) => rememberSight(geometry, ray.from, ray.to, results[index]!));
  pendingSight.delete(batch);
}
const regionBounds = (p: WorldPoint): Bounds3 => {
  const min = {
    x: Math.floor(p.x / 2) * 2,
    y: Math.floor(p.y * 8) / 8,
    z: Math.floor(p.z / 2) * 2,
  };
  return { min, max: { x: min.x + 2, y: min.y + 0.125, z: min.z + 2 } };
};
const boxCorners = (b: Bounds3): WorldPoint[] =>
  [b.min.x, b.max.x].flatMap((x) =>
    [b.min.y, b.max.y].flatMap((y) => [b.min.z, b.max.z].map((z) => ({ x, y, z }))),
  );
/** Every segment between the two cells crosses one interior plane of this solid.
 * Plane intersections are within the convex hull of the corner-pair intersections;
 * proving those inside the solid proves the entire family, not just sampled rays. */
function regionOccluded(region: SightRegion, shape: PreparedShape): boolean {
  for (const axis of ['x', 'y', 'z'] as const) {
    const plane = (shape.bounds.min[axis] + shape.bounds.max[axis]) / 2;
    if (
      !(
        (region.from.max[axis] < plane - EPS && region.to.min[axis] > plane + EPS) ||
        (region.to.max[axis] < plane - EPS && region.from.min[axis] > plane + EPS)
      )
    )
      continue;
    const first = boxCorners(region.from),
      second = boxCorners(region.to);
    let covered = true;
    outer: for (const a of first)
      for (const b of second) {
        const t = (plane - a[axis]) / (b[axis] - a[axis]);
        const p = interpolate(a, b, t);
        if (
          shape.planes.some(([x, y, z, limit]) => x * p.x + y * p.y + z * p.z > limit - 4 * EPS)
        ) {
          covered = false;
          break outer;
        }
      }
    if (covered) return true;
  }
  return false;
}
function sightRegion(
  geometry: PreparedGeometry,
  from: WorldPoint,
  to: WorldPoint,
): SightRegion | undefined {
  const a = regionBounds(from),
    b = regionBounds(to);
  const first = [a.min.x, a.min.y, a.min.z],
    second = [b.min.x, b.min.y, b.min.z];
  const key = JSON.stringify(
    JSON.stringify(first) < JSON.stringify(second) ? [first, second] : [second, first],
  );
  let regions = sightRegions.get(geometry);
  if (!regions) sightRegions.set(geometry, (regions = new Map()));
  const old = regions.get(key);
  if (old) return old;
  const bounds = {
    min: {
      x: Math.min(a.min.x, b.min.x),
      y: Math.min(a.min.y, b.min.y),
      z: Math.min(a.min.z, b.min.z),
    },
    max: {
      x: Math.max(a.max.x, b.max.x),
      y: Math.max(a.max.y, b.max.y),
      z: Math.max(a.max.z, b.max.z),
    },
  };
  const shapes: PreparedShape[] = [];
  const overflow = geometry.shapeIndex.visit(
    (v) =>
      v.min.x <= bounds.max.x &&
      v.max.x >= bounds.min.x &&
      v.min.y <= bounds.max.y &&
      v.max.y >= bounds.min.y &&
      v.min.z <= bounds.max.z &&
      v.max.z >= bounds.min.z,
    (shape) => {
      if (shape.sight) shapes.push(shape);
      return shapes.length > 64;
    },
  );
  // A diagonal region can enclose much more scenery than its actual ray. Stop
  // collecting before regional reuse costs a whole-neighborhood scan; the exact
  // indexed ray below remains authoritative, including for worker preparation.
  if (overflow) return;
  const region: SightRegion = { from: a, to: b, bounds, shapes };
  if (!shapes.length) region.certain = true;
  else if (shapes.some((shape) => regionOccluded(region, shape))) region.certain = false;
  if (region.certain !== undefined) region.shapes = [];
  if (regions.size >= 4096) regions.delete(regions.keys().next().value!);
  regions.set(key, region);
  return region;
}
export const clearSegment = (map: SpatialMap, from: WorldPoint, to: WorldPoint): boolean => {
  const geometry = preparedShapes(map);
  const prepared = sightAnswers.get(geometry)?.get(sightKey(from, to));
  if (prepared !== undefined) return prepared;
  const region = sightRegion(geometry, from, to);
  return region
    ? clearRegion(region, from, to)
    : !visitHits(map, from, to, 'sight', EMPTY_IDS, undefined, (_shape, interval) =>
        blocksSight(interval),
      );
};
function clearRegion(region: SightRegion, from: WorldPoint, to: WorldPoint): boolean {
  return (
    region.certain ?? !region.shapes.some((shape) => blocksSight(clipSegment(from, to, shape)))
  );
}
/** One bounded caller-owned sight probe for unchanged geometry. A clear convex box
 * certifies every contained segment; an old blocker can prove a negative directly.
 * Neither result supplies character knowledge. Replace the probe when the map changes. */
export interface SightProbe {
  (from: WorldPoint, to: WorldPoint): boolean;
  known(from: WorldPoint, to: WorldPoint): boolean | undefined;
}
export function createSightProbe(map: SpatialMap): SightProbe {
  let geometry = preparedShapes(map),
    blocker: PreparedShape | undefined,
    clear: Bounds3 | undefined;
  const inside = (point: WorldPoint, bounds: Bounds3) =>
    point.x >= bounds.min.x &&
    point.x <= bounds.max.x &&
    point.y >= bounds.min.y &&
    point.y <= bounds.max.y &&
    point.z >= bounds.min.z &&
    point.z <= bounds.max.z;
  const synchronize = () => {
    const latest = preparedShapes(map);
    if (latest !== geometry) {
      geometry = latest;
      blocker = undefined;
      clear = undefined;
    }
  };
  const known = (from: WorldPoint, to: WorldPoint): boolean | undefined => {
    synchronize();
    if (clear && inside(from, clear) && inside(to, clear)) return true;
    if (blocker && blocksSight(clipSegment(from, to, blocker))) return false;
    return sightAnswers.get(geometry)?.get(sightKey(from, to));
  };
  const rememberOpen = (from: WorldPoint, to: WorldPoint) => {
    const bounds = {
      min: {
        x: Math.min(from.x, to.x) - 2,
        y: Math.min(from.y, to.y),
        z: Math.min(from.z, to.z) - 2,
      },
      max: {
        x: Math.max(from.x, to.x) + 2,
        y: Math.max(from.y, to.y),
        z: Math.max(from.z, to.z) + 2,
      },
    };
    if (
      !geometry.shapeIndex.visit(
        (b) =>
          b.min.x <= bounds.max.x &&
          b.max.x >= bounds.min.x &&
          b.min.y <= bounds.max.y &&
          b.max.y >= bounds.min.y &&
          b.min.z <= bounds.max.z &&
          b.max.z >= bounds.min.z,
        (shape) => shape.sight,
      )
    )
      clear = bounds;
  };
  const probe: SightProbe = (from, to) => {
    synchronize();
    if (clear && inside(from, clear) && inside(to, clear)) return true;
    if (blocker && blocksSight(clipSegment(from, to, blocker))) return false;
    const prepared = sightAnswers.get(geometry)?.get(sightKey(from, to));
    if (prepared === true) {
      rememberOpen(from, to);
      return true;
    }
    const region = sightRegion(geometry, from, to);
    if (!region) {
      return !visitHits(map, from, to, 'sight', EMPTY_IDS, undefined, (shape, interval) => {
        if (!blocksSight(interval)) return false;
        blocker = shape;
        return true;
      });
    }
    if (region.certain !== undefined) {
      if (region.certain) clear = region.bounds;
      return region.certain;
    }
    // Establish the local blocker even after a worker's negative answer. Otherwise
    // each tiny movement would dispatch the same cheaply blocked pair again.
    for (const shape of region.shapes)
      if (blocksSight(clipSegment(from, to, shape))) {
        blocker = shape;
        return false;
      }
    rememberOpen(from, to);
    return true;
  };
  probe.known = known;
  return probe;
}
/** Physical work cannot reach through a transparent movement blocker. End-face
 * contact uses the same shrunken planes as ordinary rays, without ignoring a part. */
export const clearPhysicalSegment = (map: SpatialMap, from: WorldPoint, to: WorldPoint): boolean =>
  !visitHits(map, from, to, 'movement', EMPTY_IDS, undefined, () => true);

function boxHull(bounds: Bounds3) {
  return {
    vertices: [0, 1, 2, 3, 4, 5, 6, 7].map((i) => ({
      x: i & 1 ? bounds.max.x : bounds.min.x,
      y: i & 2 ? bounds.max.y : bounds.min.y,
      z: i & 4 ? bounds.max.z : bounds.min.z,
    })),
    edges: [
      { x: 1, y: 0, z: 0 },
      { x: 0, y: 1, z: 0 },
      { x: 0, y: 0, z: 1 },
    ],
  };
}
function solidGeometry(solid: CollisionSolid) {
  return solid.panel
    ? panelGeometry(solid.panel)
    : solid.surface
      ? { planes: surfacePlanes(solid.surface), ...surfaceHull(solid.surface) }
      : { planes: boxPlanes(solid.bounds), ...boxHull(solid.bounds) };
}
function solidsOverlap(
  a: ReturnType<typeof solidGeometry>,
  b: ReturnType<typeof solidGeometry>,
): boolean {
  const axes = [...a.planes, ...b.planes].map(([x, y, z]) => ({ x, y, z }));
  for (const left of a.edges) for (const right of b.edges) axes.push(cross(left, right));
  for (const axis of axes) {
    const length = Math.hypot(axis.x, axis.y, axis.z);
    if (length < 1e-12) continue;
    let aMin = Infinity,
      aMax = -Infinity,
      bMin = Infinity,
      bMax = -Infinity;
    for (const p of a.vertices) {
      const value = axis.x * p.x + axis.y * p.y + axis.z * p.z;
      aMin = Math.min(aMin, value);
      aMax = Math.max(aMax, value);
    }
    for (const p of b.vertices) {
      const value = axis.x * p.x + axis.y * p.y + axis.z * p.z;
      bMin = Math.min(bMin, value);
      bMax = Math.max(bMax, value);
    }
    if (Math.min(aMax, bMax) - Math.max(aMin, bMin) <= EPS * length) return false;
  }
  return true;
}
/** Positive-volume exact overlap. Contact qualification remains with the caller's
 * admitted family; bounds only prune candidates and never supply that permission. */
export function solidOverlap(a: CollisionSolid, b: CollisionSolid): boolean {
  if (a.boxes) return a.boxes.some((bounds) => solidOverlap({ bounds }, b));
  if (b.boxes) return b.boxes.some((bounds) => solidOverlap(a, { bounds }));
  return solidsOverlap(solidGeometry(a), solidGeometry(b));
}
export function physicalIntersections(map: SpatialMap, solid: CollisionSolid) {
  const queries = solid.boxes?.map((bounds) => solidGeometry({ bounds })),
    query = queries ? undefined : solidGeometry(solid),
    hits: Array<{
      id: string;
      kind: 'surface' | 'blocker';
      bounds: Bounds3;
      panel?: SpatialBlocker['panel'];
    }> = [];
  preparedShapes(map).shapeIndex.visit(
    (b) =>
      b.min.x < solid.bounds.max.x &&
      b.max.x > solid.bounds.min.x &&
      b.min.y < solid.bounds.max.y &&
      b.max.y > solid.bounds.min.y &&
      b.min.z < solid.bounds.max.z &&
      b.max.z > solid.bounds.min.z,
    (shape) => {
      if (
        shape.movement &&
        (queries
          ? queries.some((piece) => solidsOverlap(piece, shape))
          : solidsOverlap(query!, shape))
      )
        hits.push({ id: shape.id, kind: shape.kind, bounds: shape.bounds, panel: shape.panel });
      return false;
    },
  );
  return hits;
}
/** A shrunken sight polytope returned by sightSweep; opaque outside this module. */
export interface SightObstacle {
  readonly planes: readonly Plane[];
  readonly sharedFaces?: number;
}
function separated({ planes, sharedFaces }: SightObstacle, points: readonly WorldPoint[]): boolean {
  for (let i = 0; i < planes.length; i++) {
    const plane = planes[i]!,
      a = plane[0],
      b = plane[1],
      c = plane[2],
      bound = plane[3] - planeInset(sharedFaces, i);
    let outside = true;
    for (let j = 0; j < points.length; j++) {
      const p = points[j]!;
      if (!(a * p.x + b * p.y + c * p.z > bound)) {
        outside = false;
        break;
      }
    }
    if (outside) return true;
  }
  return false;
}
const cross = (u: WorldPoint, v: WorldPoint): WorldPoint => ({
  x: u.y * v.z - u.z * v.y,
  y: u.z * v.x - u.x * v.z,
  z: u.x * v.y - u.y * v.x,
});
const minus = (u: WorldPoint, v: WorldPoint): WorldPoint => ({
  x: u.x - v.x,
  y: u.y - v.y,
  z: u.z - v.z,
});
/** The ray-family edges and face axes are independent of the obstacle being tested. */
function prepareSightHull(points: readonly WorldPoint[]) {
  const edges: WorldPoint[] = [];
  for (let i = 0; i < points.length; i++)
    for (let j = i + 1; j < points.length; j++) edges.push(minus(points[j]!, points[i]!));
  const axes: WorldPoint[] = [];
  for (let i = 0; i < edges.length; i++)
    for (let j = i + 1; j < edges.length; j++) axes.push(cross(edges[i]!, edges[j]!));
  return { edges, axes };
}
/** Keep projection order and arithmetic exact without allocating a vector or iterator
 * for every ray-edge/obstacle-edge axis. All inputs belong to this one query. */
function hullAxisSeparated(
  shape: PreparedShape,
  points: readonly WorldPoint[],
  x: number,
  y: number,
  z: number,
): boolean {
  if (Math.abs(x) + Math.abs(y) + Math.abs(z) < 1e-12) return false;
  let low = Infinity,
    high = -Infinity,
    shapeLow = Infinity,
    shapeHigh = -Infinity;
  for (let i = 0; i < points.length; i++) {
    const p = points[i]!,
      value = x * p.x + y * p.y + z * p.z;
    low = Math.min(low, value);
    high = Math.max(high, value);
  }
  for (let i = 0; i < shape.vertices.length; i++) {
    const p = shape.vertices[i]!,
      value = x * p.x + y * p.y + z * p.z;
    shapeLow = Math.min(shapeLow, value);
    shapeHigh = Math.max(shapeHigh, value);
  }
  // An internal edge admits rays on the rounding boundary of its unshrunk hull.
  const pad = !shape.sharedFaces
    ? 0
    : 4 * SEAM_ROUNDING * (Math.abs(x) + Math.abs(y) + Math.abs(z));
  return high < shapeLow - pad || shapeHigh < low - pad;
}
/** Separating-axis rejection of a ray family's hull (up to four points) from a shape: its
 * face planes, the hull's face normals and edge-by-edge cross products. The shape's unshrunk
 * corners make every rejection conservative for the shrunken polytope clipSegment tests. */
function hullSeparated(
  shape: PreparedShape,
  points: readonly WorldPoint[],
  hull: () => ReturnType<typeof prepareSightHull>,
): boolean {
  if (separated(shape, points)) return true;
  const prepared = hull();
  for (let i = 0; i < prepared.axes.length; i++) {
    const axis = prepared.axes[i]!;
    if (hullAxisSeparated(shape, points, axis.x, axis.y, axis.z)) return true;
  }
  for (let i = 0; i < prepared.edges.length; i++) {
    const edge = prepared.edges[i]!;
    for (let j = 0; j < shape.edges.length; j++) {
      const direction = shape.edges[j]!;
      if (
        hullAxisSeparated(
          shape,
          points,
          edge.y * direction.z - edge.z * direction.y,
          edge.z * direction.x - edge.x * direction.z,
          edge.x * direction.y - edge.y * direction.x,
        )
      )
        return true;
    }
  }
  return false;
}
/** Shapes that may block a segment inside this ray family's hull. Face-plane and
 * separating-axis rejection conservatively exclude shapes that no such segment can enter. */
function sightObstacles(map: SpatialMap, points: readonly WorldPoint[]): readonly SightObstacle[] {
  const min = { x: Infinity, y: Infinity, z: Infinity },
    max = { x: -Infinity, y: -Infinity, z: -Infinity };
  for (const p of points) {
    if (!finitePoint(p)) throw new Error('Invalid spatial ray.');
    min.x = Math.min(min.x, p.x - EPS);
    max.x = Math.max(max.x, p.x + EPS);
    min.y = Math.min(min.y, p.y - EPS);
    max.y = Math.max(max.y, p.y + EPS);
    min.z = Math.min(min.z, p.z - EPS);
    max.z = Math.max(max.z, p.z + EPS);
  }
  const shapes: PreparedShape[] = [];
  // One moving ray has one hull, regardless of how many nearby shapes are tested.
  // Delay preparation until a shape survives the cheaper face-plane rejection.
  let prepared: ReturnType<typeof prepareSightHull> | undefined;
  const hull = () => (prepared ??= prepareSightHull(points));
  preparedShapes(map).shapeIndex.visit(
    (b) =>
      b.min.x <= max.x &&
      b.max.x >= min.x &&
      b.min.y <= max.y &&
      b.max.y >= min.y &&
      b.min.z <= max.z &&
      b.max.z >= min.z,
    (shape) => {
      if (shape.sight && !hullSeparated(shape, points, hull)) shapes.push(shape);
      return false;
    },
  );
  return shapes;
}
/** Certify the WHOLE convex target, not only its corner rays. Any possible opaque
 * intersection inside the receptor/target hull conservatively rejects it. Shapes
 * behind the target are outside this hull. Producers may split a rejected region;
 * rejection itself supplies no boundary or negative spatial fact. */
export function clearConvexView(
  map: SpatialMap,
  from: WorldPoint,
  target: readonly WorldPoint[],
): boolean {
  if (
    !finitePoint(from) ||
    target.length < 1 ||
    target.length > 4 ||
    target.some((point) => !finitePoint(point))
  )
    throw new Error('Invalid convex sight target.');
  return sightObstacles(map, [from, ...target]).length === 0;
}
/** Bounded version for optional contextual acquisition. Exhaustion never grants
 * a visible interior; the caller may keep the unproved fringe unknown. */
export function queryConvexView(
  map: SpatialMap,
  from: WorldPoint,
  target: readonly WorldPoint[],
  allowance: number,
) {
  if (
    !finitePoint(from) ||
    target.length < 1 ||
    target.length > 4 ||
    target.some((point) => !finitePoint(point))
  )
    throw new Error('Invalid convex sight target.');
  const points = [from, ...target],
    bounds = featureBounds(points);
  const result = preparedShapes(map).shapeIndex.query(
    (b) =>
      b.min.x <= bounds.max.x + EPS &&
      b.max.x >= bounds.min.x - EPS &&
      b.min.y <= bounds.max.y + EPS &&
      b.max.y >= bounds.min.y - EPS &&
      b.min.z <= bounds.max.z + EPS &&
      b.max.z >= bounds.min.z - EPS,
    allowance,
  );
  let hull: ReturnType<typeof prepareSightHull> | undefined;
  const blocked = result.values.find(
    (shape) =>
      shape.sight && !hullSeparated(shape, points, () => (hull ??= prepareSightHull(points))),
  );
  return {
    visited: result.visited,
    complete: result.status === 'complete',
    clear: !blocked && result.status === 'complete',
    ...(blocked ? { blockingVertices: blocked.vertices } : {}),
  };
}
/** clearSegment for a segment inside the hull its obstacles were gathered from. */
export function clearOf(
  obstacles: readonly SightObstacle[],
  from: WorldPoint,
  to: WorldPoint,
): boolean {
  return !obstacles.some((obstacle) => blocksSight(clipSegment(from, to, obstacle)));
}
/** Real roots of a·t² + b·t + c, appended; cancellation-free form, linear when a vanishes. */
export function quadraticRoots(a: number, b: number, c: number, roots: number[]): void {
  if (Math.abs(a) <= 1e-12 * (Math.abs(b) + Math.abs(c))) {
    if (b !== 0) roots.push(-c / b);
    return;
  }
  const discriminant = b * b - 4 * a * c;
  if (discriminant < 0) return;
  const q = -0.5 * (b + (b < 0 ? -1 : 1) * Math.sqrt(discriminant));
  roots.push(q / a);
  if (q !== 0) roots.push(c / q);
}
/** Fractions in (0, 1) where clearSegment's answer can change while both segment endpoints
 * move linearly (from0→from1, to0→to1), against obstacles gathered for a hull containing all
 * four points. They are the roots of the comparisons clipSegment makes: parallel-rule switches,
 * crossings of a segment end, and an entered plane's crossing fraction meeting an exited one's
 * inside the segment (only those can flip enter < exit). Between consecutive fractions the
 * answer is constant; callers classify each piece with clearOf, never from these roots.
 * docs/maintainers/simulation-boundaries.md#perception-sound-and-cognition */
function sightChangeFractions(
  obstacles: readonly SightObstacle[],
  from0: WorldPoint,
  from1: WorldPoint,
  to0: WorldPoint,
  to1: WorldPoint,
): number[] {
  const roots: number[] = [],
    candidates: number[] = [];
  const linear = (value: number, slope: number) => {
    if (slope !== 0) roots.push(-value / slope);
  };
  const dot = (a: number, b: number, c: number, p: WorldPoint) => a * p.x + b * p.y + c * p.z;
  for (const obstacle of obstacles) {
    const shape = obstacle.planes;
    // origin(t) = o + o'·t, delta(t) = d + d'·t, remaining(t) = limit - origin(t) = p + q·t.
    const planes = shape.map(([a, b, c, bound], i) => {
      const o = dot(a, b, c, from0),
        slope = dot(a, b, c, from1) - o,
        d = dot(a, b, c, to0) - o,
        dSlope = dot(a, b, c, to1) - o - slope - d;
      const inset = planeInset(obstacle.sharedFaces, i);
      return { p: bound - inset - o, q: -slope, d, dSlope, parallel: Math.abs(inset) };
    });
    for (const { p, q, d, dSlope, parallel } of planes) {
      linear(d - parallel, dSlope);
      linear(d + parallel, dSlope);
      linear(-p, -q);
      linear(d - p, dSlope - q);
    }
    for (let i = 0; i < planes.length; i++)
      for (let j = i + 1; j < planes.length; j++) {
        const u = planes[i]!,
          v = planes[j]!;
        // Equal crossing fractions: remaining_i·delta_j - remaining_j·delta_i = 0.
        candidates.length = 0;
        quadraticRoots(
          u.q * v.dSlope - v.q * u.dSlope,
          u.p * v.dSlope + u.q * v.d - v.p * u.dSlope - v.q * u.d,
          u.p * v.d - v.p * u.d,
          candidates,
        );
        for (const t of candidates) {
          const du = u.d + u.dSlope * t,
            dv = v.d + v.dSlope * t;
          if (Math.abs(du) < u.parallel || Math.abs(dv) < v.parallel || du * dv > 0) continue;
          const at = (u.p + u.q * t) / du;
          if (at >= -1e-9 && at <= 1 + 1e-9) roots.push(t);
        }
      }
  }
  return roots.filter((t) => t > 0 && t < 1).sort((a, b) => a - b);
}
/** Exact changes and candidate shapes for one moving ray. Both calculations use the same
 * four-point hull, so accepted candidates need no second separating-axis test. The result
 * lives only for this query; classification still uses clearOf's exact segment predicate.
 */
export function sightSweep(
  map: SpatialMap,
  from0: WorldPoint,
  from1: WorldPoint,
  to0: WorldPoint,
  to1: WorldPoint,
) {
  const obstacles = sightObstacles(map, [from0, from1, to0, to1]);
  return {
    obstacles,
    fractions: obstacles.length ? sightChangeFractions(obstacles, from0, from1, to0, to1) : [],
  };
}
/** Exact ordered transmission, or null once attenuation proves this threshold impossible.
 * Every admitted factor is in [0,1]: a single weaker crossing can reject before the remaining
 * tree/ray work. Successful answers retain canonical multiplication order and full precision.
 * docs/performance.md#eight-times-spatial-and-sensory-budget
 */
export function soundTransmissionAtLeast(
  map: SpatialMap,
  from: WorldPoint,
  to: WorldPoint,
  minimum: number,
): number | null {
  if (!Number.isFinite(minimum) || minimum < 0 || minimum > 1)
    throw new Error('Invalid sound transmission threshold.');
  const hits: { id: string; fraction: number; transmission: number }[] = [];
  if (
    visitHits(map, from, to, 'sound', EMPTY_IDS, undefined, (shape, interval) => {
      if (shape.transmission < minimum) return true;
      hits.push({ id: shape.id, fraction: interval[0], transmission: shape.transmission });
      return false;
    })
  )
    return null;
  hits.sort((a, b) => a.fraction - b.fraction || a.id.localeCompare(b.id));
  const value = hits.reduce((total, hit) => total * hit.transmission, 1);
  return value < minimum ? null : value;
}
/** Broadband energy ratio for the pinned hearing policy, not pressure amplitude.
 * docs/hearing-and-speech.md#3-geometry-attenuation-and-noise */
export function soundTransmission(map: SpatialMap, from: WorldPoint, to: WorldPoint): number {
  // Attenuation needs no display points or exit fractions. Preserve canonical multiplication
  // order for non-neutral crossings; an opaque crossing makes every ordering exactly zero.
  // docs/hearing-and-speech.md#performance-and-invalidation
  const crossings: Pick<RayHit, 'id' | 'fraction' | 'transmission'>[] = [];
  const blocked = visitHits(map, from, to, 'sound', EMPTY_IDS, undefined, (shape, interval) => {
    if (shape.transmission === 0) return true;
    if (shape.transmission !== 1)
      crossings.push({ id: shape.id, fraction: interval[0], transmission: shape.transmission });
    return false;
  });
  if (blocked) return 0;
  crossings.sort((a, b) => a.fraction - b.fraction || a.id.localeCompare(b.id));
  return crossings.reduce((value, hit) => value * hit.transmission, 1);
}

function onlySupportContact(
  map: SpatialMap,
  shape: PreparedShape,
  interval: readonly [number, number],
  from: SurfacePoint,
  to: SurfacePoint,
  body: BodyProfile,
): boolean {
  // Cell solids keep their blocker faces and have separately indexed walkable tops.
  const s = shape.surface ?? surfaceById(map, shape.id);
  if (!s) return false;
  if (shape.bounds.max.y <= Math.min(from.y, to.y) + SPATIAL_LIMITS.supportTolerance) return true;
  const support = surfaceById(map, from.surfaceId)!;
  const toeAllowance = body.radius * Math.hypot(support.slopeX, support.slopeZ);
  return aboveSurfaceDuringContact(s, from, to, interval, toeAllowance);
}
function aboveSurfaceDuringContact(
  s: WalkableSurface,
  from: WorldPoint,
  to: WorldPoint,
  interval: readonly [number, number],
  allowance = 0,
): boolean {
  const times = [...interval];
  // Clamping to patch bounds makes this piecewise linear; include every change of slope.
  const cuts = (a: number, b: number, ...edges: number[]) => {
    if (Math.abs(b - a) < EPS) return;
    for (const boundary of edges) {
      const t = (boundary - a) / (b - a);
      if (t > interval[0] && t < interval[1]) times.push(t);
    }
  };
  cuts(from.x, to.x, s.minX, s.maxX);
  cuts(from.z, to.z, s.minZ, s.maxZ);
  const diagonal = s.terrainHalf && terrainDiagonal(s);
  if (diagonal) {
    // Projection can enter or leave the diagonal at either endpoint.
    const [x, , z] = diagonal;
    const along = (p: WorldPoint) => (p.x - s.minX) * z - (p.z - s.maxZ) * x;
    cuts(diagonalDistance(diagonal, from), diagonalDistance(diagonal, to), 0);
    cuts(along(from), along(to), 0, (s.maxX - s.minX) * z + (s.maxZ - s.minZ) * x);
  }
  return times.every((t) => {
    const p = interpolate(from, to, t);
    if (diagonal) {
      const offset = Math.min(0, diagonalDistance(diagonal, p));
      p.x += diagonal[0] * offset;
      p.z += diagonal[2] * offset;
    }
    return (
      p.y + allowance + SPATIAL_LIMITS.supportTolerance >=
      surfaceHeight(
        s,
        Math.max(s.minX, Math.min(s.maxX, p.x)),
        Math.max(s.minZ, Math.min(s.maxZ, p.z)),
      )
    );
  });
}

export function canStand(map: SpatialMap, point: SurfacePoint, body: BodyProfile): boolean {
  // Navigation reuses immutable points for many adjacent edges. Cache their exact stance,
  // not a guessed clearance class. Mutable positions always take the complete query path.
  // The owning map/revision invalidates these weak entries with all other derived geometry.
  // archive/07-technical-architecture/spatial-world-runtime.md#initial-native-provider
  const memo = Object.isFrozen(point) ? preparedShapes(map).stances : undefined;
  const prior = memo?.get(point);
  if (
    prior &&
    prior.radius === body.radius &&
    prior.height === body.height &&
    prior.maxSlope === body.maxSlope
  )
    return prior.allowed;
  const support = resolveSupport(map, point, point.surfaceId);
  const surface = surfaceById(map, point.surfaceId);
  if (!support || !surface || Math.hypot(surface.slopeX, surface.slopeZ) > body.maxSlope)
    return false;
  // Stance/clearance are boolean queries; do not allocate and sort a complete hit list.
  const allowed = !visitHits(
    map,
    point,
    point,
    'movement',
    new Set([point.surfaceId]),
    body,
    (shape, interval) =>
      !onlySupportContact(map, shape, interval, point, point, body) &&
      bodyIntersects(shape, point, point, body),
  );
  memo?.set(point, { radius: body.radius, height: body.height, maxSlope: body.maxSlope, allowed });
  return allowed;
}
const pendingWalking = new WeakMap<GeometryBatch, PreparedGeometry>();
const walkingAnswers = new WeakMap<PreparedGeometry, Map<string, boolean>>();
const walkingKey = (query: WalkingSegment) =>
  JSON.stringify([
    query.from.x,
    query.from.y,
    query.from.z,
    query.from.surfaceId,
    query.to.x,
    query.to.y,
    query.to.z,
    query.to.surfaceId,
    query.body.radius,
    query.body.height,
    query.body.maxSlope,
  ]);
function rememberWalking(geometry: PreparedGeometry, query: WalkingSegment, answer: boolean) {
  let answers = walkingAnswers.get(geometry);
  if (!answers) walkingAnswers.set(geometry, (answers = new Map()));
  if (answers.size >= 8192) answers.delete(answers.keys().next().value!);
  answers.set(walkingKey(query), answer);
}
/** Worker inputs contain static physical facts only. Exact geometry/body/endpoint
 * keys are checked again by canWalkSegment when the movement owner consumes them. */
export function prepareWalkingBatch(
  map: SpatialMap,
  segments: readonly WalkingSegment[],
): GeometryBatch | undefined {
  const geometry = preparedShapes(map),
    pending = new Map<string, WalkingSegment>();
  for (const query of segments) {
    const key = walkingKey(query);
    if (walkingAnswers.get(geometry)?.has(key)) continue;
    const corridor = knownWalkingCorridor(map, geometry, query.from, query.to, query.body);
    if (corridor !== undefined) {
      rememberWalking(geometry, query, corridor);
      continue;
    }
    pending.set(
      key,
      Object.freeze({
        from: Object.freeze({ ...query.from }),
        to: Object.freeze({ ...query.to }),
        body: Object.freeze({ ...query.body }),
      }),
    );
  }
  if (!pending.size) return;
  const batch = Object.freeze({
    map,
    kind: 'walking' as const,
    queries: Object.freeze([...pending.values()]),
  });
  pendingWalking.set(batch, geometry);
  return batch;
}
type WalkCorridor = { from: SurfacePoint; to: SurfacePoint };
const walkCorridors = new WeakMap<object, Map<string, WalkCorridor[]>>();
function corridorContains(corridor: WalkCorridor, point: SurfacePoint): boolean {
  const a = corridor.from,
    b = corridor.to;
  if (point.surfaceId !== a.surfaceId) return false;
  const dx = b.x - a.x,
    dy = b.y - a.y,
    dz = b.z - a.z;
  const axis = Math.abs(dx) >= Math.abs(dz) ? 'x' : 'z';
  const span = b[axis] - a[axis];
  if (span === 0) return point.x === a.x && point.y === a.y && point.z === a.z;
  const t = (point[axis] - a[axis]) / span;
  // Exact collinearity only: a positional tolerance is not a clearance proof.
  return (
    t >= 0 &&
    t <= 1 &&
    point.x === a.x + dx * t &&
    point.y === a.y + dy * t &&
    point.z === a.z + dz * t
  );
}
function knownWalkingCorridor(
  map: SpatialMap,
  geometry: PreparedGeometry,
  from: SurfacePoint,
  to: SurfacePoint,
  body: BodyProfile,
): boolean | undefined {
  if (from.surfaceId !== to.surfaceId) return;
  const key = JSON.stringify([from.surfaceId, body.radius, body.height, body.maxSlope]);
  if (
    walkCorridors
      .get(geometry)
      ?.get(key)
      ?.some((c) => corridorContains(c, from) && corridorContains(c, to))
  )
    return !surfaceById(map, from.surfaceId)?.terrain || terrainSegmentWalkable(map, from, to);
}
export function canWalkSegment(
  map: SpatialMap,
  from: SurfacePoint,
  to: SurfacePoint,
  body: BodyProfile,
): boolean {
  const geometry = preparedShapes(map);
  const prepared = walkingAnswers.get(geometry)?.get(walkingKey({ from, to, body }));
  if (prepared !== undefined) return prepared;
  let groups = walkCorridors.get(geometry);
  if (!groups) walkCorridors.set(geometry, (groups = new Map()));
  const key = JSON.stringify([from.surfaceId, body.radius, body.height, body.maxSlope]);
  const corridors = groups.get(key);
  const known = knownWalkingCorridor(map, geometry, from, to, body);
  if (known !== undefined) return known;
  if (!walkSegmentClear(map, from, to, body)) return false;
  if (from.surfaceId === to.surfaceId) {
    if (!corridors) {
      if (groups.size >= 256) groups.delete(groups.keys().next().value!);
      groups.set(key, []);
    }
    const current = groups.get(key)!;
    if (current.length >= 32) current.shift();
    current.push({ from: { ...from }, to: { ...to } });
  }
  return true;
}
function walkSegmentClear(
  map: SpatialMap,
  from: SurfacePoint,
  to: SurfacePoint,
  body: BodyProfile,
): boolean {
  if (
    from.surfaceId !== to.surfaceId &&
    (horizontalDistance(from, to) > EPS ||
      Math.abs(from.y - to.y) > SPATIAL_LIMITS.supportTolerance)
  )
    return false;
  if (!canStand(map, from, body) || !canStand(map, to, body)) return false;
  const a = surfaceById(map, from.surfaceId)!,
    b = surfaceById(map, to.surfaceId)!;
  const ignored = new Set([from.surfaceId, to.surfaceId]);
  // Supported patches are convex planes: the chord stays on its admitted surface. Different
  // supports connect only at a coincident seam, never through a wall or between floors.
  if (from.surfaceId === to.surfaceId && (!surfaceContains(a, to) || !surfaceContains(b, from)))
    return false;
  if (
    visitHits(
      map,
      from,
      to,
      'movement',
      ignored,
      body,
      (shape, interval) =>
        !onlySupportContact(map, shape, interval, from, to, body) &&
        bodyIntersects(shape, from, to, body),
    )
  )
    return false;
  return !a.terrain || terrainSegmentWalkable(map, from, to);
}
/** Visit crossed terrain cells exactly instead of sampling every 25 cm. Short diagonal
 * water crossings must not disappear between samples; this is not position quantization.
 * docs/spatial-world.md#movement
 */
function terrainSegmentWalkable(map: SpatialMap, from: WorldPoint, to: WorldPoint): boolean {
  let x = Math.round(from.x),
    z = Math.round(from.z);
  const dx = to.x - from.x,
    dz = to.z - from.z;
  const sx = Math.sign(dx),
    sz = Math.sign(dz);
  const crossing = (cell: number, step: number, start: number, delta: number) =>
    delta === 0 ? Infinity : (cell + 0.5 * step - start) / delta;
  let tx = crossing(x, sx, from.x, dx);
  let tz = crossing(z, sz, from.z, dz);
  const scale = Math.max(1, Math.abs(from.x), Math.abs(from.z), Math.abs(to.x), Math.abs(to.z));
  const cornerTolerance = (8 * Number.EPSILON * scale) / Math.max(Math.abs(dx), Math.abs(dz));
  const allowed = (cx: number, cz: number): boolean => {
    const tile = map.tiles[cz]?.[cx];
    return tile !== undefined && map.terrain[tile]?.walkable === true;
  };
  while (true) {
    if (!allowed(x, z)) return false;
    const next = Math.min(tx, tz);
    // Independent boundary divisions can differ by roundoff at a true corner.
    // Check both side cells, including at the endpoint, but advance the actual first axis.
    if (
      next <= 1 &&
      Math.abs(tx - tz) <= cornerTolerance &&
      (!allowed(x + sx, z) || !allowed(x, z + sz))
    )
      return false;
    if (next >= 1) return terrainWalkable(map, to);
    if (tx === next) {
      x += sx;
      tx = crossing(x, sx, from.x, dx);
    }
    if (tz === next) {
      z += sz;
      tz = crossing(z, sz, from.z, dz);
    }
  }
}
export function canFlySegment(
  map: SpatialMap,
  from: WorldPoint,
  to: WorldPoint,
  body: BodyProfile,
  supportIds: string[] = [],
): boolean {
  // Landing/takeoff may touch a named support's top, never pass through its underside.
  // Ignoring the whole landing slab would allow a vertical route up through a ceiling.
  return !visitHits(map, from, to, 'movement', EMPTY_IDS, body, (shape, interval) => {
    if (!bodyIntersects(shape, from, to, body)) return false;
    if (shape.kind !== 'surface' || !supportIds.includes(shape.id)) return true;
    const surface = surfaceById(map, shape.id)!;
    return !aboveSurfaceDuringContact(surface, from, to, interval);
  });
}
/** Camera picking hits physical top faces. Focus filters presentation only, not collision. */
export function pickSurfaces(
  map: SpatialMap,
  from: WorldPoint,
  to: WorldPoint,
  levelId: string | null,
): Array<{ point: SurfacePoint; fraction: number }> {
  const hits: Array<{ point: SurfacePoint; fraction: number }> = [];
  const candidates: WalkableSurface[] = [];
  preparedShapes(map).supportIndex.visit(segmentBoundsQuery(from, to), ({ surface }) => {
    candidates.push(surface);
    return false;
  });
  for (const surface of candidates) {
    if (levelId && surface.levelId !== levelId) continue;
    const dy = to.y - from.y - surface.slopeX * (to.x - from.x) - surface.slopeZ * (to.z - from.z);
    if (Math.abs(dy) < EPS) continue;
    const t = (surfaceHeight(surface, from.x, from.z) - from.y) / dy;
    if (t < 0 || t > 1) continue;
    const point = { ...interpolate(from, to, t), surfaceId: surface.id };
    if (surfaceContains(surface, point) && (!surface.terrain || terrainWalkable(map, point)))
      hits.push({ point, fraction: t });
  }
  return hits.sort(
    (a, b) => a.fraction - b.fraction || a.point.surfaceId.localeCompare(b.point.surfaceId),
  );
}

export function intersectBox(from: WorldPoint, to: WorldPoint, bounds: Bounds3): number | null {
  return clipSegment(from, to, { planes: boxPlanes(bounds) })?.[0] ?? null;
}
