import { openingContentReservations } from './opening-content.js';
import { galleryReservations } from './lost-mines.js';
import { watchpostReservations } from './watchpost.js';
import { canStand } from '@open-legend/spatial';
import { entityGet, entitySet } from '../../entity-collection.js';
import { spatialMap, worldPlacement } from '../../spatial-state.js';
import { occupiedBodySweepClear } from '../../spatial.js';
import type { WorldState } from '../../types.js';
import type { BaseOpeningGeometry, BaseResourceSource } from './first-playable-config.js';
import { starterGroundAt, type StartingGroundReservation } from './landscape.js';
import { baseSpatial } from './spatial-definitions.js';

/** Only initial terrain preparation uses these bounds. They grant no build rights
 * and do not flatten fixed terrain or move an invalid authored source. */
export function baseResourceReservations(
  opening: BaseOpeningGeometry,
  sources: readonly BaseResourceSource[],
): StartingGroundReservation[] {
  return [
    ...opening.campReservations,
    ...openingContentReservations(opening.content),
    ...watchpostReservations(opening.content.watchpostOffset),
    ...galleryReservations(),
    ...sources.flatMap((source) => {
      if (source.placement.kind !== 'anchor') return [];
      const anchor = opening.anchors[source.placement.anchor]!;
      const x = anchor.xMetres + source.placement.offsetMeters.x,
        z = anchor.zMetres + source.placement.offsetMeters.z,
        margin = opening.sourceApproachClearanceMetres;
      return [{ minX: x - margin, maxX: x + margin, minZ: z - margin, maxZ: z + margin }];
    }),
  ];
}

/** Isolated fresh-world stage, before recipe admission and initial perceptions.
 * Restore never calls it, so depletion is not replenished by reopening. */
export function installBaseMaterialSources(
  world: WorldState,
  opening: BaseOpeningGeometry,
  sources: readonly BaseResourceSource[],
): void {
  const map = spatialMap(world);
  for (const source of sources) {
    const definition = world.itemDefinitions[source.item];
    if (!definition || definition.recipeId)
      throw new Error(`Source ${source.id} requires an installed native item.`);
    const prior = entityGet(world.entities, source.id);
    if (source.placement.kind === 'retained-opening') {
      if (
        !prior?.resource ||
        prior.resource.definitionId !== source.item ||
        prior.placement?.mode !== 'world'
      )
        throw new Error(`Missing exact retained source: ${source.id}`);
      prior.name = source.name;
      prior.resource.quantity = source.quantity;
      prior.resource.workSeconds = source.workSeconds;
    } else {
      if (prior) throw new Error(`Authored source identity collision: ${source.id}`);
      const anchor = opening.anchors[source.placement.anchor]!;
      const point = starterGroundAt(
        world.map.spatial!,
        anchor.xMetres + source.placement.offsetMeters.x,
        anchor.zMetres + source.placement.offsetMeters.z,
      );
      const entity = {
        id: source.id,
        name: source.name,
        kind: 'resource' as const,
        spatial: baseSpatial('object'),
        icon: definition.icon,
        placement: worldPlacement(point, point.surfaceId),
        resource: {
          definitionId: source.item,
          quantity: source.quantity,
          workSeconds: source.workSeconds,
        },
      };
      if (
        !canStand(map, point, entity.spatial.body) ||
        !occupiedBodySweepClear(world, entity, point, point)
      )
        throw new Error(`Authored source has no clear supported body: ${source.id}`);
      entitySet(world.entities, entity.id, entity);
    }
  }
}

interface RidgeLooseSource {
  readonly id: string;
  readonly item: 'berries' | 'raw_fiber' | 'knappable_flint' | 'wood' | 'straight_pole';
  readonly name: string;
  readonly x: number;
  readonly z: number;
  readonly quantity: number;
  readonly workSeconds: number;
  readonly appearance?: string;
}

/** Loose everyday supplies across South Ridge's southern valley and eastern slopes so
 * camps outside the northwest main-map core do not face a 150 m hike for berries, reeds,
 * flint or fallen timber. Refilling items (berries, raw_fiber) use the same 6-hour world
 * rule in BASE_NATURAL_RESOURCES.refills as Main.
 * docs/worlds/base/natural-resources.md#supply-against-use */
export const RIDGE_MATERIAL_SOURCES: readonly RidgeLooseSource[] = [
  // Berries (+6 patches, +216 berries, +24/day)
  {
    id: 'ridge-berries-sw',
    item: 'berries',
    name: 'Berry thicket',
    x: 41,
    z: 129,
    quantity: 42,
    workSeconds: 30,
    appearance: 'study:berry-bush-fruit-groups',
  },
  {
    id: 'ridge-berries-south',
    item: 'berries',
    name: 'Berry thicket',
    x: 94,
    z: 136,
    quantity: 42,
    workSeconds: 30,
    appearance: 'study:berry-bush-fruit-groups',
  },
  {
    id: 'ridge-berries-far-south',
    item: 'berries',
    name: 'Berry bush',
    x: 60,
    z: 179,
    quantity: 30,
    workSeconds: 30,
    appearance: 'study:berry-bush-fruit-groups',
  },
  {
    id: 'ridge-berries-se',
    item: 'berries',
    name: 'Berry thicket',
    x: 159,
    z: 126,
    quantity: 36,
    workSeconds: 30,
    appearance: 'study:berry-bush-fruit-groups',
  },
  {
    id: 'ridge-berries-east-north',
    item: 'berries',
    name: 'Berry bush',
    x: 156,
    z: 31,
    quantity: 30,
    workSeconds: 30,
    appearance: 'study:berry-bush-fruit-groups',
  },
  {
    id: 'ridge-berries-far-east',
    item: 'berries',
    name: 'Berry thicket',
    x: 180,
    z: 129,
    quantity: 36,
    workSeconds: 30,
    appearance: 'study:berry-bush-fruit-groups',
  },
  // Reeds and dry plant fibers (+5 patches, +240 fiber, +20/day)
  {
    id: 'ridge-reeds-sw',
    item: 'raw_fiber',
    name: 'River reeds',
    x: 26,
    z: 147,
    quantity: 54,
    workSeconds: 36,
    appearance: 'study:reeds-river-fan',
  },
  {
    id: 'ridge-reeds-far-south',
    item: 'raw_fiber',
    name: 'River reeds',
    x: 45,
    z: 167,
    quantity: 48,
    workSeconds: 36,
    appearance: 'study:reeds-river-fan',
  },
  {
    id: 'ridge-fiber-south',
    item: 'raw_fiber',
    name: 'Dry plant fibers',
    x: 112,
    z: 142,
    quantity: 48,
    workSeconds: 36,
    appearance: 'study:dry-fiber-standing-stems',
  },
  {
    id: 'ridge-fiber-east',
    item: 'raw_fiber',
    name: 'Dry plant fibers',
    x: 140,
    z: 92,
    quantity: 48,
    workSeconds: 36,
    appearance: 'study:dry-fiber-standing-stems',
  },
  {
    id: 'ridge-fiber-se',
    item: 'raw_fiber',
    name: 'Dry plant fibers',
    x: 140,
    z: 177,
    quantity: 42,
    workSeconds: 36,
    appearance: 'study:dry-fiber-standing-stems',
  },
  // Loose flint (+3 patches, +42 flint)
  {
    id: 'ridge-flint-sw',
    item: 'knappable_flint',
    name: 'Unworked flint',
    x: 84,
    z: 139,
    quantity: 14,
    workSeconds: 30,
  },
  {
    id: 'ridge-flint-east',
    item: 'knappable_flint',
    name: 'Unworked flint',
    x: 137,
    z: 71,
    quantity: 14,
    workSeconds: 30,
  },
  {
    id: 'ridge-flint-ridge',
    item: 'knappable_flint',
    name: 'Unworked flint',
    x: 210,
    z: 39,
    quantity: 14,
    workSeconds: 30,
  },
  // Fallen branches (+3 patches, +108 wood) and straight poles (+2 patches, +48 poles)
  {
    id: 'ridge-branches-south',
    item: 'wood',
    name: 'Fallen branches',
    x: 87,
    z: 179,
    quantity: 36,
    workSeconds: 42,
    appearance: 'study:fallen-wood-loose-branches',
  },
  {
    id: 'ridge-branches-east',
    item: 'wood',
    name: 'Fallen branches',
    x: 132,
    z: 43,
    quantity: 36,
    workSeconds: 42,
    appearance: 'study:fallen-wood-loose-branches',
  },
  {
    id: 'ridge-branches-far-east',
    item: 'wood',
    name: 'Fallen branches',
    x: 207,
    z: 144,
    quantity: 36,
    workSeconds: 42,
    appearance: 'study:fallen-wood-loose-branches',
  },
  {
    id: 'ridge-poles-sw',
    item: 'straight_pole',
    name: 'Fallen straight poles',
    x: 45,
    z: 158,
    quantity: 24,
    workSeconds: 60,
  },
  {
    id: 'ridge-poles-east',
    item: 'straight_pole',
    name: 'Fallen straight poles',
    x: 177,
    z: 69,
    quantity: 24,
    workSeconds: 60,
  },
];

/** Fresh-world South Ridge outer gathering supplies; never called on Main or reload. */
export function installRidgeMaterialSources(world: WorldState): void {
  const map = spatialMap(world);
  for (const source of RIDGE_MATERIAL_SOURCES) {
    const definition = world.itemDefinitions[source.item];
    if (!definition || definition.recipeId)
      throw new Error(`Ridge source ${source.id} requires an installed native item.`);
    if (entityGet(world.entities, source.id))
      throw new Error(`Ridge source identity collision: ${source.id}`);
    const point = starterGroundAt(world.map.spatial!, source.x, source.z);
    const entity = {
      id: source.id,
      name: source.name,
      ...(source.item === 'berries' || source.item === 'knappable_flint'
        ? {}
        : { nameForm: 'plural' as const }),
      kind: 'resource' as const,
      spatial: baseSpatial('object'),
      ...(source.appearance ? { appearance: source.appearance } : {}),
      icon: definition.icon,
      placement: worldPlacement(point, point.surfaceId),
      resource: {
        definitionId: source.item,
        quantity: source.quantity,
        workSeconds: source.workSeconds,
      },
    };
    if (
      !canStand(map, point, entity.spatial.body) ||
      !occupiedBodySweepClear(world, entity, point, point)
    )
      throw new Error(`Ridge source has no clear supported body: ${source.id}`);
    entitySet(world.entities, entity.id, entity);
  }
}
