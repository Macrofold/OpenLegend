import { openContentsProfile, openContentsRoot } from './contents-exposure.js';
import { entityGet } from './entity-collection.js';
import {
  incidentExposure,
  BoundsIndex,
  type CoverPanel,
  footprintMinimumHeight,
  coverFootprint,
  type ExposureFootprint,
  type SpatialMap,
} from '@open-legend/spatial';
import { readOnlyDraftView } from './draft.js';
import { assemblyShapes } from './assembly-geometry.js';
import { bodyProfile, effectiveBodyProfile, spatialMap, worldPosition } from './spatial-state.js';
import { worldRootEntities } from './entity-index.js';
import { exposedMaterialIds } from './objects.js';
import { chargeWork } from './work-budget.js';
import { readState, stateAddress, writeState } from './state-owners.js';
import { attributeDefinition } from './world-modules.js';
import { countDomainWork } from './diagnostic-counters.js';
import type { FlexibleBayFamily } from './assembly-types.js';
import type { WorldState, WorldEvent } from './types.js';

const panelViews = new WeakMap<
  SpatialMap,
  { panels: CoverPanel[]; byId: Map<string, CoverPanel> }
>();
const panelIndexes = new WeakMap<readonly CoverPanel[], BoundsIndex<number>>();
type MaterialRead = Pick<WorldState, 'entities' | 'itemDefinitions'> & {
  footprints: Map<string, ExposureFootprint>;
};
/** An already-drafted parent may still hold live child drafts. Unwrap only records
 * inspected immediately; families deliberately retain their live path. */
function readMaterialRecord<T extends object>(record: T | undefined): T | undefined {
  return record && readOnlyDraftView(record);
}
/** Immediate queries only: preserve the actual draft for indexes/writes and retain no
 * base record across an interval. Family references keep their old path. */
function materialRead(
  world: WorldState,
  footprints = new Map<string, ExposureFootprint>(),
): MaterialRead {
  const latest = readOnlyDraftView(world);
  return {
    entities: readOnlyDraftView(latest.entities),
    itemDefinitions: readOnlyDraftView(latest.itemDefinitions),
    footprints,
  };
}
/** The spatial owner supplies a new map whenever actual shelter geometry changes.
 * Moisture updates can reuse the same finite panels and their immutable bounds tree. */
function materialPanelView(world: WorldState) {
  const map = spatialMap(world);
  const existing = panelViews.get(map);
  if (existing) return existing;
  const panels = worldRootEntities(world, true).flatMap((root) =>
    root.assembly ? assemblyShapes(world, root).panels : [],
  );
  const view = { panels, byId: new Map(panels.map((panel) => [panel.id, panel])) };
  panelViews.set(map, view);
  return view;
}
function materialPanels(world: WorldState): CoverPanel[] {
  return materialPanelView(world).panels;
}
/** Conservative swept bounds retain every possible overlap, including height
 * crossings. Exact area/layer tests still decide exposure; tree order never does. */
function nearbyPanels(
  panels: readonly CoverPanel[],
  from: ExposureFootprint,
  to = from,
): CoverPanel[] {
  if (!panels.length) return [];
  let index = panelIndexes.get(panels);
  if (!index) {
    index = new BoundsIndex(panels.map((panel, value) => ({ value, bounds: panel.bounds })));
    panelIndexes.set(panels, index);
  }
  const minX = Math.min(from.minX, to.minX),
    maxX = Math.max(from.maxX, to.maxX),
    minZ = Math.min(from.minZ, to.minZ),
    maxZ = Math.max(from.maxZ, to.maxZ),
    minY = Math.min(footprintMinimumHeight(from), footprintMinimumHeight(to));
  const found: number[] = [];
  index.visit(
    (bounds) => {
      chargeWork({ candidates: 1 });
      return (
        bounds.max.x > minX &&
        bounds.min.x < maxX &&
        bounds.max.z > minZ &&
        bounds.min.z < maxZ &&
        bounds.max.y >= minY
      );
    },
    (value) => {
      found.push(value);
      return false;
    },
  );
  return found.sort((a, b) => a - b).map((value) => panels[value]!);
}

/** Exposure is a material form at its actual custody/attachment, never another placement. */
export function materialFootprint(world: WorldState, id: string): ExposureFootprint | undefined {
  return materialFootprintFromRead(world, id, materialRead(world));
}
function materialFootprintFromRead(
  world: WorldState,
  id: string,
  read: MaterialRead,
): ExposureFootprint | undefined {
  const item = readMaterialRecord(entityGet(read.entities, id)),
    lot = readMaterialRecord(item?.item),
    definition = lot && readMaterialRecord(read.itemDefinitions[lot.definitionPin.id]);
  const descriptor = readMaterialRecord(definition?.assemblyMaterial),
    family = descriptor && world.assemblyFamilies?.[descriptor.familyId];
  if (
    family?.implementation !== 'four-corner-flexible-bays' ||
    !descriptor ||
    !['cover', 'fiber'].includes(descriptor.role) ||
    !item?.placement ||
    item.retirement
  )
    return;
  const placement = readMaterialRecord(item.placement)!;
  if (placement.mode === 'attached' && placement.portId === 'assembly') {
    // Installed material reads the spatial owner's existing finite shape, rather
    // than preparing another prism at both ends of every moisture interval.
    const cover = materialPanelView(world).byId.get(id);
    return cover && coverFootprint(cover);
  }
  if (placement.mode === 'world') return;
  const parent = readMaterialRecord(entityGet(read.entities, placement.parentEntityId));
  if (parent?.container && openContentsProfile(world, parent)) {
    const root = openContentsRoot(world, parent);
    if (!root) return;
    const body = bodyProfile(parent),
      point = worldPosition(root);
    const y =
      point.y +
      (root.actor?.alive ? effectiveBodyProfile(world, root).interactionHeight : body.height);
    const key = JSON.stringify(['open-contents', parent.id, point.x, point.z, y, body.radius]);
    const previous = read.footprints.get(key);
    if (previous) {
      countDomainWork('materialFootprintsReused');
      return previous;
    }
    const footprint = {
      minX: point.x - body.radius,
      maxX: point.x + body.radius,
      minZ: point.z - body.radius,
      maxZ: point.z + body.radius,
      y,
    };
    read.footprints.set(key, footprint);
    countDomainWork('materialFootprintsBuilt');
    return footprint;
  }
  if (
    !parent ||
    readMaterialRecord(parent.placement)?.mode !== 'world' ||
    (!parent.actor && parent.kind !== 'item-pile')
  )
    return;
  const point = worldPosition(parent),
    profile = effectiveBodyProfile(world, parent);
  const worn = descriptor.role === 'cover' && placement.mode === 'attached';
  const form = worn
    ? family.exposure.worn
    : descriptor.role === 'fiber'
      ? family.exposure.fiber
      : family.exposure.folded;
  const y =
    point.y +
    (parent.actor
      ? worn
        ? profile.height
        : profile.interactionHeight
      : 'height' in form
        ? Number(form.height)
        : 0);
  // Equal dimensions at the same current owner's physical point are the same
  // footprint. This phase-local cache has no moisture/placement lifetime.
  const key = JSON.stringify([parent.id, point.x, point.z, y, form.width, form.length]);
  const previous = read.footprints.get(key);
  if (previous) {
    countDomainWork('materialFootprintsReused');
    return previous;
  }
  const footprint = {
    minX: point.x - form.width / 2,
    maxX: point.x + form.width / 2,
    minZ: point.z - form.length / 2,
    maxZ: point.z + form.length / 2,
    y,
  };
  countDomainWork('materialFootprintsBuilt');
  read.footprints.set(key, footprint);
  return footprint;
}
/** Wet materials out in the open dry while an opening is prepared. Rain and wetting belong to
 * the live native climate: docs/projects/weather-tech-design.md#authored-climate */
export function* dryExposedMaterials(
  world: WorldState,
  seconds: number,
  events: WorldEvent[],
): Generator<void> {
  if (!(seconds > 0)) return;
  const read = materialRead(world);
  // Copied first: a material that becomes dry leaves the index.
  for (const id of [...exposedMaterialIds(world, true)]) {
    yield;
    chargeWork({ candidates: 1 });
    const lot = readMaterialRecord(readMaterialRecord(entityGet(read.entities, id))?.item),
      definition = lot && readMaterialRecord(read.itemDefinitions[lot.definitionPin.id]),
      descriptor = readMaterialRecord(definition?.assemblyMaterial),
      family = descriptor && world.assemblyFamilies?.[descriptor.familyId];
    if (family?.implementation !== 'four-corner-flexible-bays') continue;
    const moisture = attributeDefinition(world, family.moistureAttribute);
    if (!moisture || !materialFootprintFromRead(world, id, read)) continue;
    const state = readState(world, stateAddress(id, moisture), 'owner');
    if (state.status !== 'known' || typeof state.value !== 'number' || state.value === 0) continue;
    writeState(
      world,
      stateAddress(id, moisture),
      state.revision,
      { kind: 'replace', value: Math.max(0, state.value - seconds / family.dryingSeconds) },
      events,
      'material exposure',
      'transition',
      'silent',
    );
  }
}
export function materialExposureView(
  world: WorldState,
  id: string,
): { label: string; process: 'wetting' | 'drying'; coveredFraction: number } | undefined {
  const read = materialRead(world);
  const item = readMaterialRecord(entityGet(read.entities, id)),
    lot = readMaterialRecord(item?.item),
    definition = lot && readMaterialRecord(read.itemDefinitions[lot.definitionPin.id]),
    descriptor = readMaterialRecord(definition?.assemblyMaterial),
    family = descriptor && world.assemblyFamilies?.[descriptor.familyId];
  if (family?.implementation !== 'four-corner-flexible-bays') return;
  const footprint = materialFootprintFromRead(world, id, read),
    value = family && readMaterialRecord(item?.attributes)?.[family.moistureAttribute]?.value;
  if (!family || !footprint || typeof value !== 'number') return;
  const panels = nearbyPanels(materialPanels(world), footprint);
  const { coveredArea } = incidentExposure(footprint, panels);
  const labels = family.moistureLabels;
  return {
    label:
      value >= 1
        ? labels.saturated
        : value >= labels.wetMinimum
          ? labels.wet
          : value > labels.dryMaximum
            ? labels.damp
            : labels.dry,
    process: 'drying',
    coveredFraction:
      coveredArea / ((footprint.maxX - footprint.minX) * (footprint.maxZ - footprint.minZ)),
  };
}
