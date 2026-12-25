import { openContentsProfile, openContentsRoot } from './contents-exposure.js';
import { entityGet } from './entity-collection.js';
import {
  exposureCrossings,
  incidentExposure,
  BoundsIndex,
  type CoverPanel,
  footprintMinimumHeight,
  coverFootprint,
  type ExposureFootprint,
  type SpatialMap,
  type IncidentRain,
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
 * inspected immediately; captured rain/families deliberately retain their live path. */
function readMaterialRecord<T extends object>(record: T | undefined): T | undefined {
  return record && readOnlyDraftView(record);
}
/** Immediate queries only: preserve the actual draft for indexes/writes and retain no
 * base record across an interval. Captured rain/family references keep their old path. */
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
  // footprint. This phase-local cache has no moisture/rain/placement lifetime.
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
interface MaterialSample {
  id: string;
  family: FlexibleBayFamily;
  footprint: ExposureFootprint;
}
export interface MaterialExposureInterval {
  at: number;
  panels: CoverPanel[];
  rain: readonly IncidentRain[];
  materials: MaterialSample[];
}
/** Offline preparation knows only a creator's finite shower. The live climate belongs to the
 * native simulation: docs/projects/weather-tech-design.md#authored-climate */
function finiteShower(world: WorldState): readonly IncidentRain[] {
  const shower = world.finiteRain;
  return shower &&
    shower.intensity > 0 &&
    world.simTime >= shower.startsAt &&
    world.simTime < shower.endsAt
    ? [shower]
    : [];
}
/** Captured once per native motion slice; changes at its endpoint affect only future time. */
export function captureMaterialExposure(world: WorldState): MaterialExposureInterval {
  const materials: MaterialSample[] = [];
  const rain = finiteShower(world);
  const raining = rain.length > 0;
  const read = materialRead(world);
  for (const id of exposedMaterialIds(world, !raining)) {
    const item = readMaterialRecord(entityGet(read.entities, id))!,
      lot = readMaterialRecord(item.item);
    if (!lot) continue;
    chargeWork({ candidates: 1 });
    const definition = readMaterialRecord(read.itemDefinitions[lot.definitionPin.id]),
      descriptor = readMaterialRecord(definition?.assemblyMaterial);
    const family = descriptor && world.assemblyFamilies?.[descriptor.familyId];
    if (family?.implementation !== 'four-corner-flexible-bays') continue;
    const moisture = readMaterialRecord(item.attributes)?.[family.moistureAttribute];
    // The native weather boundary ends this interval before any future rain starts.
    // A dry material has no drying work; movement cannot make it wetter without rain.
    if (!family || !moisture || (!raining && moisture.value === 0)) continue;
    const footprint = materialFootprintFromRead(world, item.id, read);
    if (footprint) materials.push({ id: item.id, family, footprint });
  }
  return {
    at: world.simTime,
    panels: raining && materials.length ? materialPanels(world) : [],
    rain,
    materials,
  };
}
export function weatherBoundary(world: WorldState, maximum: number): number {
  const rain = world.finiteRain;
  if (!rain) return maximum;
  for (const at of [rain.startsAt, rain.endsAt])
    if (at > world.simTime) maximum = Math.min(maximum, at - world.simTime);
  return maximum;
}
const between = (a: ExposureFootprint, b: ExposureFootprint, t: number): ExposureFootprint => ({
  minX: a.minX + (b.minX - a.minX) * t,
  maxX: a.maxX + (b.maxX - a.maxX) * t,
  minZ: a.minZ + (b.minZ - a.minZ) * t,
  maxZ: a.maxZ + (b.maxZ - a.maxZ) * t,
  y: a.y + (b.y - a.y) * t,
  ...(a.heightPlane ? { heightPlane: a.heightPlane } : {}),
  ...(a.ownPanelId ? { ownPanelId: a.ownPanelId } : {}),
});
export function* integrateMaterialExposure(
  world: WorldState,
  interval: MaterialExposureInterval,
  seconds: number,
  events: WorldEvent[],
): Generator<void> {
  if (!(seconds > 0)) return;
  const rain = interval.rain;
  const raining = rain.length > 0;
  const footprints = new Map<string, ExposureFootprint>();
  const exposureSegments = new Map<
    ExposureFootprint,
    Map<ExposureFootprint, Array<{ seconds: number; incident: number }>>
  >();
  for (const sample of interval.materials) {
    yield;
    const to = materialFootprintFromRead(world, sample.id, materialRead(world, footprints)),
      definition = attributeDefinition(world, sample.family.moistureAttribute);
    if (!to || !definition) continue;
    const state = readState(world, stateAddress(sample.id, definition), 'owner');
    if (state.status !== 'known' || typeof state.value !== 'number') continue;
    let value = state.value;
    let byDestination = exposureSegments.get(sample.footprint);
    if (!byDestination) exposureSegments.set(sample.footprint, (byDestination = new Map()));
    let segments = byDestination.get(to);
    if (!segments) {
      segments = [];
      const panels = raining ? nearbyPanels(interval.panels, sample.footprint, to) : [];
      const exposure = (t: number, layerHeight: number) => {
        const result = incidentExposure(
          { ...between(sample.footprint, to, t), orderingY: layerHeight },
          panels,
          rain,
        );
        chargeWork({ candidates: panels.length + result.clips });
        return result.fraction;
      };
      const crossings = raining ? exposureCrossings(sample.footprint, to, panels, rain) : [0, 1];
      chargeWork({ candidates: crossings.length });
      for (let n = 1; n < crossings.length; n++) {
        const a = crossings[n - 1]!,
          b = crossings[n]!,
          duration = seconds * (b - a);
        // Height crossings change ordering discontinuously; both endpoints use
        // this segment's midpoint ordering, since the boundary has zero duration.
        const layerHeight = sample.footprint.y + ((to.y - sample.footprint.y) * (a + b)) / 2;
        const mid = raining ? exposure((a + b) / 2, layerHeight) : 0;
        // Keep the original three-point numerator and material arithmetic order.
        const incident =
          mid > 0 ? exposure(a, layerHeight) + 4 * mid + exposure(b, layerHeight) : 0;
        segments.push({ seconds: duration, incident });
      }
      byDestination.set(to, segments);
    }
    // Equal actual rim footprints share geometry work, never child state or material law.
    for (const segment of segments)
      value =
        segment.incident > 0
          ? Math.min(
              1,
              value + (segment.seconds * segment.incident) / 6 / sample.family.wettingSeconds,
            )
          : Math.max(0, value - segment.seconds / sample.family.dryingSeconds);
    if (value !== state.value)
      writeState(
        world,
        stateAddress(sample.id, definition),
        state.revision,
        { kind: 'replace', value },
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
  const incident = incidentExposure(footprint, panels, finiteShower(world));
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
    process: incident.fraction > 0 ? 'wetting' : 'drying',
    coveredFraction:
      incident.coveredArea /
      ((footprint.maxX - footprint.minX) * (footprint.maxZ - footprint.minZ)),
  };
}
