/** Right-handed, Y-up metres. These data contracts contain no rendering or physics SDK objects. */
export interface WorldPoint {
  x: number;
  y: number;
  z: number;
}
export interface SurfacePoint extends WorldPoint {
  surfaceId: string;
}
export interface Bounds3 {
  min: WorldPoint;
  max: WorldPoint;
}
/** Ordered upper rectangle, extruded by its normal thickness into a finite prism.
 * Corners wind toward the upper normal; bounds are only its broad phase. */
export interface FinitePanel {
  corners: [WorldPoint, WorldPoint, WorldPoint, WorldPoint];
  thickness: number;
}
/** Authored identifiers; their meaning is supplied by the map, never inferred from the name. */
export type Terrain = string;
/** Multiplier of effective ground speed. Exposure refers to the world's selected crossing. */
export interface GroundFooting {
  factor: number;
  exposed: boolean;
  wetnessPerSecond?: number;
}
export interface TerrainDefinition {
  footing?: GroundFooting;
  walkable: boolean;
  solid?: {
    height: number;
    movement: boolean;
    sight: boolean;
    acousticTransmission: number;
    material: string;
    name: string;
  };
  presentation: {
    style: 'ground' | 'earth' | 'liquid';
    color: string;
    overviewColor: string;
    patternColors?: string[];
    bankColors?: [string, string];
    glintColors?: [string, string];
  };
}

/** A finite planar support patch. Heights are relative to (minX, minZ) on its plane.
 * Additional geometry families belong behind this boundary, not in consumers' coordinate math.
 * archive/07-technical-architecture/spatial-world-runtime.md#initial-native-provider
 */
export interface WalkableSurface {
  id: string;
  name: string;
  levelId: string;
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
  y: number;
  slopeX: number;
  slopeZ: number;
  thickness: number;
  /** Filled ramp/terrain down to this height; absent means a finite parallel-sided slab. */
  solidBase?: number;
  acousticTransmission: number;
  /** Apply the map's authored cell walkability to this support patch. */
  terrain?: boolean;
  /** Terrain only. Keep the min/min or max/max side of the diagonal
   * from (minX,maxZ) to (maxX,minZ), including the shared edge. */
  terrainHalf?: 'min' | 'max';
  /** Terrain supports use the cell instead. Named decks default to ordinary walking. */
  footing?: GroundFooting;
  material: string;
}
export interface SpatialBlocker {
  /** A finite panel is collision geometry and can never become a supporting floor. */
  nonWalkable?: boolean;
  id: string;
  bounds: Bounds3;
  panel?: FinitePanel;
  /** Disjoint finite boxes belonging to this one obstacle; bounds enclose their union. */
  boxes?: Bounds3[];
  movement: boolean;
  sight: boolean;
  acousticTransmission: number;
  material: string;
}
/** A straight physical throat. The line joining the mouth centres points through
 * the opening. Width spans the perpendicular at each mouth; height is above its floor. */
export interface GroundPassage {
  id: string;
  mouths: [SurfacePoint, SurfacePoint];
  width: number;
  height: number;
}
export interface SpatialLayout {
  mapNavigation?: {
    plotSize: number;
    quietSeconds: number;
    maximumSeconds: number;
    exposureLabel?: string;
    herePhrases: string[];
  };
  /** Private movement arbitration. Only the installed geometry contains these openings. */
  passages?: GroundPassage[];
  version: 1;
  revision: number;
  /** This first provider is for explicitly public starter geometry, not hidden world topology. */
  disclosure: 'public';
  surfaces: WalkableSurface[];
  blockers: SpatialBlocker[];
  levels: Array<{ id: string; name: string; focusY: number }>;
  /** Public static artwork only. Native support/blockers remain the physical authority. */
  scenery?: SceneryInstance[];
}
export interface SceneryInstance {
  id: string;
  appearance: string;
  seed: number;
  position: WorldPoint;
  width: number;
  height: number;
  castShadows: boolean;
}
export interface SpatialMap {
  width: number;
  /** Number of cells along Z, retained from the map contract; not world-space Y. */
  height: number;
  tiles: Terrain[][];
  terrain: Record<string, TerrainDefinition>;
  spatial: SpatialLayout;
}
export interface BodyProfile {
  id: string;
  radius: number;
  height: number;
  eyeHeight: number;
  earHeight: number;
  interactionHeight: number;
  maxSlope: number;
}
/** World units are metres; these are tolerances, not position quantization. The navmesh
 * is approximate; its output is reprojected onto an identified physical support.
 */
export const MOVEMENT = {
  skin: 0.01,
  // Eight-centimetre rasterization preserves the measured person-width passage; not placement snapping.
  cellSize: 0.08,
  cellHeight: 0.05,
  contourError: 0.1,
  projectionTolerance: 0.2,
  arrivalTolerance: 0.02,
  maxStepHeight: 0,
  maxReplans: 2,
} as const;
/** Native navigation compares two bounded pages in one search. Keep these
 * aligned with NavigationRequest::MAX_DESTINATIONS in native simulation. */
export const NAVIGATION_PAGE_SIZE = 12;
export const MAX_APPROACH_CHOICES = 2 * NAVIGATION_PAGE_SIZE;

/** Inputs retained with a supported approach. The caller selects the target. */
export interface ApproachInput {
  targetPosition: WorldPoint;
  targetSupport: SurfacePoint | null;
  goal: WorldPoint;
  sourceInteractionHeight: number;
  reach: number;
  movementLine: boolean;
  occupied: Bounds3 | null;
}
export interface NavigationRequest {
  avoidExposure?: true;
  maxMetres?: number;
  approach?: ApproachInput;
  remaining?: SurfacePoint[];
  incomplete?: true;
  /** Absent/world holds simulation; entity holds only its requester. */
  wait?: 'world' | 'entity';
  from: SurfacePoint;
  destinations: SurfacePoint[];
  /** An existential supported exit, with no chosen destination. These derived
   * checks use empty destinations and never become an actor's saved movement. */
  outsideBounds?: Bounds3;
  body: BodyProfile;
  geometryRevision: number;
}
export type NavigationResult =
  | { status: 'reached'; path: SurfacePoint[]; length: number }
  | {
      status: 'no-route' | 'invalid-endpoint' | 'budget-exceeded' | 'unsafe-route' | 'unavailable';
      path: [];
      reason?: string;
    };
export type RoutePlan =
  | { status: 'reached'; path: SurfacePoint[]; length: number; expanded: number }
  | { status: 'pending'; path: []; request: NavigationRequest; expanded: number }
  | { status: 'invalid-endpoint' | 'no-route' | 'budget-exceeded'; path: []; expanded: number };
export const SPATIAL_LIMITS = {
  epsilon: 1e-5,
  supportTolerance: 0.015,
  maxExtent: 512,
  // Provisional preparation budgets, independent of the selected opening.
  // docs/limits/spatial.md#scaling-playable-landscapes
  maxTerrainAxis: 256,
  maxSurfaces: 282,
  maxBlockers: 400,
  maxScenery: 12288,
  maxSupportSites: 65536,
  maxObservationPlots: 16384,
  maxPathPoints: 2048,
} as const;
export interface RayHit {
  id: string;
  kind: 'surface' | 'blocker';
  fraction: number;
  exitFraction: number;
  point: WorldPoint;
  transmission: number;
}
