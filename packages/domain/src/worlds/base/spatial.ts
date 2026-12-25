import { BASE_BODY_PROFILES } from './spatial-definitions.js';
import type { SpatialLayout, SpatialMap, WalkableSurface } from '@open-legend/spatial';
import type { FlightRoute } from '../../spatial-state.js';
import { starterGroundAt } from './landscape.js';
import { MAIN_CORE } from './ridge.js';
import { BASE_BIRD_DECK_PERCH, BASE_BIRD_DECK_ROUTE, BASE_BIRD_REFUGES } from './flight-profile.js';

export function starterSpatialLayout(width: number, depth: number, ridge = false): SpatialLayout {
  return {
    version: 1,
    revision: ridge ? 2 : 1,
    disclosure: 'public',
    mapNavigation: {
      plotSize: 5.12,
      quietSeconds: 600,
      maximumSeconds: 3600,
      exposureLabel: 'wading',
      herePhrases: ['here', 'right here'],
    },
    levels: [
      { id: 'ground', name: 'Clearing', focusY: 0 },
      { id: 'lookout', name: 'Lookout deck', focusY: 3 },
    ],
    surfaces: [
      ...starterGroundSurfaces(width, depth, ridge),
      {
        id: 'lookout-deck',
        name: 'Lookout deck',
        levelId: 'lookout',
        minX: 18,
        maxX: 25,
        minZ: 4,
        maxZ: 7,
        y: 3,
        slopeX: 0,
        slopeZ: 0,
        thickness: 0.35,
        acousticTransmission: 0.45,
        material: 'timber',
      },
      {
        id: 'lookout-ramp',
        name: 'Lookout ramp',
        levelId: 'ground',
        minX: 23,
        maxX: 25,
        minZ: 7,
        maxZ: 13,
        y: 3,
        slopeX: 0,
        slopeZ: -0.5,
        thickness: 0.25,
        solidBase: 0,
        acousticTransmission: 0.25,
        material: 'stone',
      },
    ],
    blockers: [
      {
        id: 'lookout-pillar-west',
        bounds: { min: { x: 18.15, y: 0, z: 4.15 }, max: { x: 18.55, y: 2.65, z: 4.55 } },
        movement: true,
        sight: true,
        acousticTransmission: 0.4,
        material: 'timber',
      },
      {
        id: 'lookout-pillar-east',
        bounds: { min: { x: 24.45, y: 0, z: 4.15 }, max: { x: 24.85, y: 2.65, z: 4.55 } },
        movement: true,
        sight: true,
        acousticTransmission: 0.4,
        material: 'timber',
      },
      {
        id: 'lookout-wall',
        bounds: { min: { x: 18, y: 3, z: 4 }, max: { x: 21, y: 4.4, z: 4.2 } },
        movement: true,
        sight: true,
        acousticTransmission: 0.4,
        material: 'timber',
      },
    ],
  };
}
export function starterFlightRoutes(map: SpatialMap): Record<string, FlightRoute> {
  const deckPerch = () => ({
    ...BASE_BIRD_DECK_PERCH,
    position: { ...BASE_BIRD_DECK_PERCH.position },
  });
  const deckRoute: FlightRoute = {
    id: BASE_BIRD_DECK_ROUTE,
    body: { ...BASE_BODY_PROFILES.bird },
    speed: 0.12,
    climbSpeed: 0.06,
    continuation: { kind: 'land' },
    points: [
      deckPerch(),
      { position: { x: 22, y: 5.5, z: 5.5 }, waitSeconds: 0 },
      { position: { x: 15, y: 5.5, z: 9 }, waitSeconds: 0 },
      { position: { x: 10, y: 4.5, z: 15 }, waitSeconds: 0 },
      { position: { x: 20, y: 5.5, z: 16 }, waitSeconds: 0 },
      { position: { x: 22, y: 5.5, z: 5.5 }, waitSeconds: 0 },
      deckPerch(),
    ],
  };
  const routes: Record<string, FlightRoute> = { [deckRoute.id]: deckRoute };
  for (const [side, perch] of Object.entries(BASE_BIRD_REFUGES)) {
    const ground = starterGroundAt(map.spatial, perch.x, perch.z),
      above = { x: perch.x, y: perch.altitude, z: perch.z },
      junction = side === 'west' ? 3 : 4,
      entry = deckRoute.points[junction]!.position,
      escapeId = `clearing-bird-${side}-escape`,
      returnId = `clearing-bird-${side}-return`;
    routes[escapeId] = {
      id: escapeId,
      body: { ...BASE_BODY_PROFILES.bird },
      speed: deckRoute.speed,
      climbSpeed: deckRoute.climbSpeed,
      continuation: { kind: 'land', resumeRouteId: returnId },
      points: [
        { position: { ...entry }, waitSeconds: 0 },
        { position: above, waitSeconds: 0 },
        {
          position: { x: ground.x, y: ground.y, z: ground.z },
          landingSurfaceId: ground.surfaceId,
          waitSeconds: 0,
        },
      ],
    };
    routes[returnId] = {
      id: returnId,
      body: { ...BASE_BODY_PROFILES.bird },
      speed: deckRoute.speed,
      climbSpeed: deckRoute.climbSpeed,
      continuation: { kind: 'join', routeId: deckRoute.id, next: junction + 1 },
      points: [
        {
          position: { x: ground.x, y: ground.y, z: ground.z },
          landingSurfaceId: ground.surfaceId,
          waitSeconds: 0,
        },
        { position: { ...above }, waitSeconds: 0 },
        { position: { ...entry }, waitSeconds: 0 },
      ],
    };
  }
  const connections: NonNullable<FlightRoute['responseConnections']> = [
    ...['west', 'east'].flatMap((side) => [
      { kind: 'landing' as const, routeId: `clearing-bird-${side}-escape`, next: 0 },
      { kind: 'landing' as const, routeId: `clearing-bird-${side}-escape`, next: 2 },
      { kind: 'transit' as const, routeId: `clearing-bird-${side}-escape`, next: 1 },
    ]),
    ...[1, 2, 3, 4, 5].map((next) => ({
      kind: 'transit' as const,
      routeId: deckRoute.id,
      next,
    })),
  ];
  for (const route of Object.values(routes))
    route.responseConnections = connections.map((connection) => ({ ...connection }));
  return routes;
}

// South Ridge, EA SD86sw 2 m bare-earth survey. Each row starts with
// world Z, followed by elevations at the interior eastings. Source cells,
// datum and boundary constraints are in the South Ridge study, “Survey patch”.
const scarX = [127, 135, 141, 155, 161, 165, 171, 181, 191, 205];
const scarRows = [
  [34, 3.82, 6.5, 9.86, 9.93, 9.75, 9.72, 9.46, 8.36],
  [42, 1.56, 4.12, 9.84, 10.54, 10.19, 9.45, 8.96, 8.67],
  [48, 0.77, 2.65, 9.45, 10.7, 10.58, 9.72, 8.75, 8.77],
  [58, 0.41, 1.15, 6.49, 9.78, 10.44, 9.93, 8.56, 8.1],
  [76, 0.3, 1.06, 2.98, 4.59, 6.37, 8.63, 9.56, 8.28],
  [86, 0.82, 1.36, 2.75, 3.68, 4.59, 6.91, 9.9, 8.59],
  [96, 0.61, 1.32, 2.67, 3.4, 4.0, 5.45, 10.7, 9.65],
  [111, -0.39, 0.67, 2.12, 3.15, 3.8, 4.42, 7.02, 11.06],
  [127, 0.97, 1.48, 2.48, 2.97, 3.13, 3.29, 4.46, 5.95],
  [143, 2.87, 3.44, 4.33, 4.74, 5.05, 5.85, 5.98, 5.12],
  [155, 4.16, 4.7, 5.96, 6.35, 6.65, 7.08, 7.4, 7.29],
] as const;
const scarNorth = 26,
  scarSouth = 174;

function starterGroundSurfaces(width: number, depth: number, ridge: boolean): WalkableSurface[] {
  // Preserve the original planes and their IDs, including the former edge.
  // The original surveyed section still defines the rim of the eastern hill.
  // EA 2022 2 m DTM, SD86sw. North from (383501, 463347), two survey
  // metres per world metre in both axes. Keep the saddle between the tops.
  // See the South Ridge study for the sampled line and datum.
  const east = ridge
    ? [MAIN_CORE.width - 1, 135, 141, 155, 161, 165, 171, 191, 205, width - 1]
    : [];
  const south = ridge ? [MAIN_CORE.depth - 1, 143, depth - 1] : [];
  const xBreaks = [0, 32, 40, 48, 56, ...east];
  const zBreaks = [0, 26, 34, 42, 48, ...south];
  const xs = [...xBreaks, width - 1].filter((n, i, a) => n <= width - 1 && a.indexOf(n) === i);
  const zs = [...zBreaks, depth - 1].filter((n, i, a) => n <= depth - 1 && a.indexOf(n) === i);
  const rise = (p: number, points: number[], heights: number[]) => {
    for (let i = 1; i < points.length; i++)
      if (p <= points[i]!)
        return (
          heights[i - 1]! +
          ((heights[i]! - heights[i - 1]!) * (p - points[i - 1]!)) / (points[i]! - points[i - 1]!)
        );
    return heights[points.length - 1]!;
  };
  const xHeights = [0, 0, 1.4, 1.4, 0.1, 0.1, 2.79, 6, 10.71, 9.55, 9.59, 11.17, 8.02, 4.66, 2.64];
  const zHeights = [0, 0, 0.6, 0.6, 0, 0, -0.28, -1.5];
  const xHeight = (x: number) => rise(x, xBreaks, xHeights);
  const zHeight = (z: number) => rise(z, zBreaks, zHeights);
  const result: WalkableSurface[] = [];
  function ground(
    id: string,
    minX: number,
    maxX: number,
    minZ: number,
    maxZ: number,
    y: number,
    slopeX: number,
    slopeZ: number,
    terrainHalf?: WalkableSurface['terrainHalf'],
  ) {
    result.push({
      id,
      name: 'Woodland ground',
      levelId: 'ground',
      minX,
      maxX,
      minZ,
      maxZ,
      y,
      slopeX,
      slopeZ,
      thickness: 1,
      solidBase: -16,
      acousticTransmission: 0,
      material: 'ground',
      terrain: true,
      ...(terrainHalf && { terrainHalf }),
    });
  }
  const west = scarX[0]!,
    eastEdge = scarX[scarX.length - 1]!;
  for (let zi = 1; zi < zs.length; zi++)
    for (let xi = 1; xi < xs.length; xi++) {
      const x = xs[xi - 1]!,
        x1 = xs[xi]!,
        z1 = zs[zi]!;
      let z = zs[zi - 1]!;
      if (ridge && x >= west && x1 <= eastEdge && z >= scarNorth) {
        if (z1 <= scarSouth) continue;
        z = scarSouth;
      }
      ground(
        xi === 1 && zi === 1 ? 'terrain' : `terrain-${xi}-${zi}`,
        x,
        x1,
        z,
        z1,
        xHeight(x) + zHeight(z),
        (xHeight(x1) - xHeight(x)) / (x1 - x),
        (zHeight(z1) - zHeight(z)) / (z1 - z),
      );
    }
  if (!ridge) return result;

  // Tie every perimeter point to the existing plane. Inside, each pair
  // shares its two diagonal endpoints, even where the grade reverses.
  const rim = (z: number) => scarX.map((x) => xHeight(x) + zHeight(z));
  let z = scarNorth,
    north = rim(z);
  for (const [z1, ...heights] of [...scarRows, [scarSouth] as const]) {
    const southEdge =
      z1 === scarSouth
        ? rim(z1)
        : [xHeight(west) + zHeight(z1), ...heights, xHeight(eastEdge) + zHeight(z1)];
    for (let i = 1; i < scarX.length; i++) {
      const x = scarX[i - 1]!,
        x1 = scarX[i]!,
        dx = x1 - x,
        dz = z1 - z;
      const a = north[i - 1]!,
        b = north[i]!,
        c = southEdge[i - 1]!,
        d = southEdge[i]!;
      const id = `scar-${x}-${z}`;
      ground(id, x, x1, z, z1, a, (b - a) / dx, (c - a) / dz, 'min');
      ground(id + '-far', x, x1, z, z1, b + c - d, (d - c) / dx, (d - b) / dz, 'max');
    }
    z = z1;
    north = southEdge;
  }
  return result;
}
