import { panelGeometry } from './finite-panel.js';
import { finitePoint, surfaceContains, surfaceHeight, surfacePolygon } from './geometry.js';
import {
  SPATIAL_LIMITS,
  type SpatialMap,
  type BodyProfile,
  type TerrainDefinition,
  type GroundFooting,
} from './types.js';
const safeId = (v: unknown): v is string =>
  typeof v === 'string' &&
  /^[a-zA-Z0-9][a-zA-Z0-9:_-]{0,119}$/.test(v) &&
  !['constructor', 'prototype', '__proto__'].includes(v);
/** A look can name its group first, as an icon does: `ore.copper`. */
const safeLook = (v: unknown): v is string =>
  typeof v === 'string' && v.split('.').every((part) => safeId(part));
/** Numeric geometry is current body state; an authored name never chooses dimensions. */
export function validateBodyProfile(body: BodyProfile): void {
  if (
    !body ||
    !safeId(body.id) ||
    ![
      body.radius,
      body.height,
      body.eyeHeight,
      body.earHeight,
      body.interactionHeight,
      body.maxSlope,
    ].every(Number.isFinite) ||
    body.radius <= 0 ||
    body.height <= 0 ||
    body.radius > SPATIAL_LIMITS.maxExtent ||
    body.height > SPATIAL_LIMITS.maxExtent ||
    body.maxSlope < 0 ||
    body.maxSlope > 1 ||
    [body.eyeHeight, body.earHeight, body.interactionHeight].some((v) => v < 0 || v > body.height)
  )
    throw new Error('Invalid physical body profile.');
}
const color = (value: unknown): value is string =>
  typeof value === 'string' && /^#[0-9a-f]{6}$/i.test(value);
const overviewColor = (value: unknown): value is string =>
  color(value) ||
  (typeof value === 'string' &&
    /^color-mix\(in srgb, var\(--[a-z-]+\) (?:100|[0-9]{1,2})%, var\(--[a-z-]+\)\)$/.test(value));
function validFooting(value: GroundFooting | undefined): boolean {
  return (
    value === undefined ||
    (!!value &&
      value.factor > 0 &&
      Number.isFinite(value.factor) &&
      Number.isFinite(1 / value.factor) &&
      typeof value.exposed === 'boolean' &&
      (value.wetnessPerSecond === undefined ||
        (value.exposed && Number.isFinite(value.wetnessPerSecond) && value.wetnessPerSecond >= 0)))
  );
}
function validateTerrain(definitions: Record<string, TerrainDefinition>): void {
  if (
    !definitions ||
    typeof definitions !== 'object' ||
    Array.isArray(definitions) ||
    !Object.keys(definitions).length
  )
    throw new Error('Invalid terrain definitions.');
  for (const [id, definition] of Object.entries(definitions)) {
    const p = definition?.presentation,
      solid = definition?.solid;
    if (
      !safeId(id) ||
      !definition ||
      typeof definition.walkable !== 'boolean' ||
      !validFooting(definition.footing) ||
      !p ||
      !['ground', 'earth', 'liquid'].includes(p.style) ||
      !color(p.color) ||
      !overviewColor(p.overviewColor) ||
      (p.patternColors !== undefined &&
        (!Array.isArray(p.patternColors) ||
          !p.patternColors.length ||
          !p.patternColors.every(color))) ||
      [p.bankColors, p.glintColors].some(
        (v) => v !== undefined && (!Array.isArray(v) || v.length !== 2 || !v.every(color)),
      ) ||
      (p.style === 'liquid' && (!p.patternColors || !p.bankColors || !p.glintColors))
    )
      throw new Error('Invalid terrain definition.');
    if (
      solid &&
      (!Number.isFinite(solid.height) ||
        solid.height <= 0 ||
        solid.height > SPATIAL_LIMITS.maxExtent ||
        typeof solid.movement !== 'boolean' ||
        typeof solid.sight !== 'boolean' ||
        !Number.isFinite(solid.acousticTransmission) ||
        solid.acousticTransmission < 0 ||
        solid.acousticTransmission > 1 ||
        !safeId(solid.material) ||
        typeof solid.name !== 'string' ||
        !solid.name.trim() ||
        solid.name.length > 80)
    )
      throw new Error('Invalid terrain solid.');
    if (definition.solid !== undefined && !solid) throw new Error('Invalid terrain solid.');
  }
}
/** Validate once at construction/load/mutation, never silently reinterpret invalid geometry as air. */
export function validateSpatialExtent(width: number, height: number): void {
  if (
    !Number.isInteger(width) ||
    !Number.isInteger(height) ||
    width < 2 ||
    height < 2 ||
    width > SPATIAL_LIMITS.maxTerrainAxis ||
    height > SPATIAL_LIMITS.maxTerrainAxis
  )
    throw new Error('Invalid spatial terrain extent.');
}

export function validateSpatialMap(map: SpatialMap): void {
  validateTerrain(map?.terrain);
  validateSpatialExtent(map?.width, map?.height);
  if (
    !map ||
    !Array.isArray(map.tiles) ||
    map.tiles.length !== map.height ||
    map.tiles.some(
      (row) =>
        !Array.isArray(row) ||
        row.length !== map.width ||
        row.some((tile) => typeof tile !== 'string' || !Object.hasOwn(map.terrain, tile)),
    )
  )
    throw new Error('Invalid spatial terrain.');
  if (
    map.tiles.reduce((n, row) => n + row.filter((tile) => map.terrain[tile]?.solid).length, 0) +
      (map.spatial?.blockers?.reduce((count, blocker) => count + (blocker.boxes?.length ?? 1), 0) ??
        0) >
    SPATIAL_LIMITS.maxBlockers
  )
    throw new Error('Too many physical terrain blockers.');
  const layout = map.spatial;
  const navigation = layout?.mapNavigation;
  if (
    navigation !== undefined &&
    (!navigation ||
      ![navigation.plotSize, navigation.quietSeconds, navigation.maximumSeconds].every(
        (v) => Number.isFinite(v) && v > 0,
      ) ||
      // A single newly visible face can cover a whole level. Bound work
      // before converting its extent to plot indices.
      Math.ceil((map.width - 1) / navigation.plotSize) *
        Math.ceil((map.height - 1) / navigation.plotSize) >
        SPATIAL_LIMITS.maxObservationPlots ||
      navigation.quietSeconds > navigation.maximumSeconds ||
      (navigation.exposureLabel !== undefined &&
        (typeof navigation.exposureLabel !== 'string' || !navigation.exposureLabel.trim())) ||
      !Array.isArray(navigation.herePhrases) ||
      navigation.herePhrases.some((p) => typeof p !== 'string' || !p.trim()))
  ) {
    throw new Error('Invalid map observation policy.');
  }
  if (
    !layout ||
    layout.version !== 1 ||
    layout.disclosure !== 'public' ||
    !Number.isSafeInteger(layout.revision) ||
    layout.revision < 0 ||
    !Array.isArray(layout.surfaces) ||
    layout.surfaces.length < 1 ||
    layout.surfaces.length > SPATIAL_LIMITS.maxSurfaces ||
    !Array.isArray(layout.blockers) ||
    layout.blockers.reduce((count, blocker) => count + (blocker.boxes?.length ?? 1), 0) >
      SPATIAL_LIMITS.maxBlockers ||
    !Array.isArray(layout.levels) ||
    layout.levels.length < 1 ||
    layout.levels.length > 16
  )
    throw new Error('Unsupported spatial layout.');
  const ids = new Set<string>();
  if (layout.scenery !== undefined) {
    if (!Array.isArray(layout.scenery) || layout.scenery.length > SPATIAL_LIMITS.maxScenery)
      throw new Error('Too much static scenery.');
    const sceneryIds = new Set<string>();
    for (const instance of layout.scenery) {
      if (
        !instance ||
        !safeId(instance.id) ||
        sceneryIds.has(instance.id) ||
        !safeLook(instance.appearance) ||
        !Number.isSafeInteger(instance.seed) ||
        !finitePoint(instance.position) ||
        !Number.isFinite(instance.width) ||
        !Number.isFinite(instance.height) ||
        instance.width <= 0 ||
        instance.height <= 0 ||
        instance.width > SPATIAL_LIMITS.maxExtent ||
        instance.height > SPATIAL_LIMITS.maxExtent ||
        typeof instance.castShadows !== 'boolean'
      )
        throw new Error('Invalid static scenery.');
      sceneryIds.add(instance.id);
    }
  }
  const levels = new Set<string>();
  for (const level of layout.levels) {
    if (
      !safeId(level.id) ||
      levels.has(level.id) ||
      typeof level.name !== 'string' ||
      level.name.length > 80 ||
      !Number.isFinite(level.focusY) ||
      Math.abs(level.focusY) > SPATIAL_LIMITS.maxExtent
    )
      throw new Error('Invalid spatial level.');
    levels.add(level.id);
  }
  let supportSites = 0;
  for (const s of layout.surfaces) {
    if (
      !safeId(s.id) ||
      s.id.startsWith('terrain-solid:') ||
      ids.has(s.id) ||
      !levels.has(s.levelId) ||
      typeof s.name !== 'string' ||
      s.name.length > 80 ||
      !safeId(s.material) ||
      (s.terrain !== undefined && typeof s.terrain !== 'boolean') ||
      (s.terrainHalf !== undefined &&
        (!s.terrain || (s.terrainHalf !== 'min' && s.terrainHalf !== 'max'))) ||
      !validFooting(s.footing) ||
      (s.terrain && s.footing !== undefined) ||
      ![
        s.minX,
        s.maxX,
        s.minZ,
        s.maxZ,
        s.y,
        s.slopeX,
        s.slopeZ,
        s.thickness,
        s.acousticTransmission,
      ].every(Number.isFinite) ||
      s.minX < 0 ||
      s.minZ < 0 ||
      s.maxX > map.width - 1 ||
      s.maxZ > map.height - 1 ||
      s.minX >= s.maxX ||
      s.minZ >= s.maxZ ||
      s.thickness <= 0 ||
      s.thickness > 32 ||
      Math.hypot(s.slopeX, s.slopeZ) > 1 ||
      s.acousticTransmission < 0 ||
      s.acousticTransmission > 1
    )
      throw new Error('Invalid spatial surface.');
    const ys = surfacePolygon(s).map((p) => p.y);
    if (
      ys.some((y) => Math.abs(y) > SPATIAL_LIMITS.maxExtent) ||
      (s.solidBase !== undefined &&
        (!Number.isFinite(s.solidBase) ||
          s.solidBase > Math.min(...ys) ||
          s.solidBase < -SPATIAL_LIMITS.maxExtent))
    )
      throw new Error('Invalid surface height or base.');
    // Both terrain halves still visit the enclosing integer range in preparation.
    supportSites +=
      (Math.floor(s.maxX) - Math.ceil(s.minX) + 1) * (Math.floor(s.maxZ) - Math.ceil(s.minZ) + 1);
    ids.add(s.id);
  }
  if (supportSites > SPATIAL_LIMITS.maxSupportSites)
    throw new Error('Spatial layout exceeds its support site budget.');
  if (layout.passages !== undefined) {
    if (!Array.isArray(layout.passages)) throw new Error('Invalid ground passages.');
    const passageIds = new Set<string>();
    const supports = new Map(layout.surfaces.map((s) => [s.id, s]));
    for (const p of layout.passages) {
      if (
        !p ||
        !safeId(p.id) ||
        passageIds.has(p.id) ||
        !Number.isFinite(p.height) ||
        p.height <= 0 ||
        !Number.isFinite(p.width) ||
        p.width <= 0 ||
        !Array.isArray(p.mouths) ||
        p.mouths.length !== 2 ||
        !p.mouths.every((m) => {
          if (!finitePoint(m)) return false;
          const s = supports.get(m.surfaceId);
          return (
            s &&
            m.x >= s.minX &&
            m.x <= s.maxX &&
            m.z >= s.minZ &&
            m.z <= s.maxZ &&
            surfaceContains(s, m) &&
            Math.abs(m.y - surfaceHeight(s, m.x, m.z)) <= 1e-8
          );
        }) ||
        (p.mouths[0].x === p.mouths[1].x && p.mouths[0].z === p.mouths[1].z)
      )
        throw new Error('Invalid ground passage.');
      passageIds.add(p.id);
    }
  }
  for (const b of layout.blockers) {
    if (
      !safeId(b.id) ||
      b.id.startsWith('terrain-solid:') ||
      ids.has(b.id) ||
      !b.bounds ||
      !finitePoint(b.bounds.min) ||
      !finitePoint(b.bounds.max) ||
      b.bounds.min.x >= b.bounds.max.x ||
      b.bounds.min.y >= b.bounds.max.y ||
      b.bounds.min.z >= b.bounds.max.z ||
      typeof b.movement !== 'boolean' ||
      typeof b.sight !== 'boolean' ||
      (b.nonWalkable !== undefined && typeof b.nonWalkable !== 'boolean') ||
      !safeId(b.material) ||
      !Number.isFinite(b.acousticTransmission) ||
      b.acousticTransmission < 0 ||
      b.acousticTransmission > 1
    )
      throw new Error('Invalid spatial blocker.');
    if (b.boxes !== undefined) {
      if (
        !Array.isArray(b.boxes) ||
        !b.boxes.length ||
        b.boxes.length > SPATIAL_LIMITS.maxBlockers ||
        b.panel
      )
        throw new Error('Invalid finite box union.');
      for (const box of b.boxes)
        if (
          !box ||
          !finitePoint(box.min) ||
          !finitePoint(box.max) ||
          (['x', 'y', 'z'] as const).some((axis) => box.min[axis] >= box.max[axis])
        )
          throw new Error('Invalid solid box.');
      for (const axis of ['x', 'y', 'z'] as const)
        if (
          b.bounds.min[axis] !== Math.min(...b.boxes.map((box) => box.min[axis])) ||
          b.bounds.max[axis] !== Math.max(...b.boxes.map((box) => box.max[axis]))
        )
          throw new Error('Finite box bounds disagree with their exact union.');
      for (let i = 0; i < b.boxes.length; i++)
        for (let j = i + 1; j < b.boxes.length; j++) {
          const a = b.boxes[i]!,
            other = b.boxes[j]!;
          if (
            (['x', 'y', 'z'] as const).every(
              (axis) =>
                Math.min(a.max[axis], other.max[axis]) > Math.max(a.min[axis], other.min[axis]),
            )
          )
            throw new Error('Solid box interiors must be disjoint.');
        }
    }
    if (b.panel) {
      const panel = b.panel;
      if (
        !Array.isArray(panel.corners) ||
        panel.corners.length !== 4 ||
        !panel.corners.every(finitePoint) ||
        !Number.isFinite(panel.thickness) ||
        panel.thickness <= 0 ||
        panel.thickness > SPATIAL_LIMITS.maxExtent
      )
        throw new Error('Invalid finite panel.');
      const [a, cornerB, c, d] = panel.corners;
      const u = { x: cornerB.x - a.x, y: cornerB.y - a.y, z: cornerB.z - a.z },
        v = { x: d.x - a.x, y: d.y - a.y, z: d.z - a.z };
      if (
        Math.hypot(u.x, u.y, u.z) < SPATIAL_LIMITS.epsilon ||
        Math.hypot(v.x, v.y, v.z) < SPATIAL_LIMITS.epsilon ||
        Math.abs(u.x * v.x + u.y * v.y + u.z * v.z) > SPATIAL_LIMITS.epsilon ||
        ['x', 'y', 'z'].some(
          (axis) =>
            Math.abs(
              Reflect.get(c, axis) -
                Reflect.get(cornerB, axis) -
                Reflect.get(d, axis) +
                Reflect.get(a, axis),
            ) > SPATIAL_LIMITS.epsilon,
        )
      )
        throw new Error('A finite panel needs one planar rectangle.');
      const bounds = panelGeometry(panel).bounds;
      if (
        ['min', 'max'].some((edge) =>
          ['x', 'y', 'z'].some(
            (axis) =>
              Math.abs(
                Reflect.get(Reflect.get(bounds, edge), axis) -
                  Reflect.get(Reflect.get(b.bounds, edge), axis),
              ) > SPATIAL_LIMITS.epsilon,
          ),
        )
      )
        throw new Error('Finite panel bounds disagree with its exact shape.');
    }
    ids.add(b.id);
  }
}
