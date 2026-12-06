import { entityGet } from '../../entity-collection.js';
import {
  prepareCurrentBodyReadScope,
  currentObservedFacetValues,
} from '../../perception-evidence.js';
import { projectAttributes, type AttributeView } from '../../world-modules.js';
import type { WorldState } from '../../types.js';

/** Readable visible body condition follows its installed meter's disclosure; private needs and unseen bodies do not.
 * docs/worlds/base/survival.md#embodied-survival-and-authored-start
 */
export function observedBodyHealth(
  world: WorldState,
  observerId: string,
  targetId: string,
): string {
  return formatObservedBodyHealth(observedBodyHealthValue(world, observerId, targetId));
}
export function observedBodyHealthValue(
  world: WorldState,
  observerId: string,
  targetId: string,
): AttributeView | undefined {
  const own = observerId === targetId,
    target = own ? entityGet(world.entities, targetId) : undefined;
  if (own && !target?.actor) return undefined;
  const reads = own ? undefined : prepareCurrentBodyReadScope(world, observerId);
  if (!own && !reads?.nativeBody(targetId)) return undefined;
  const attributes = own
    ? projectAttributes(world, target!, 'owner')
    : currentObservedFacetValues(world, observerId, targetId, ['public-attributes'], reads).flatMap(
        (facet) => (facet.value.kind === 'public-attributes' ? facet.value.attributes : []),
      );
  return attributes.find((attribute) => attribute.bodyHealth);
}
export function formatObservedBodyHealth(health: AttributeView | undefined): string {
  if (!health || typeof health.value !== 'number') return '';
  const range =
    health.max === undefined
      ? ''
      : health.min !== undefined && health.min !== 0
        ? ` (range ${health.min}–${health.max})`
        : `/${health.max}`;
  return `${health.name}: ${Number(health.value.toPrecision(4))}${range}.`;
}
