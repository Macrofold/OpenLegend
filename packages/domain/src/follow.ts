import { selectedOccurrenceRules } from './world-composition.js';
import { navigationMembershipChanged } from './entity-index.js';
import { entityGet, entityHas } from './entity-collection.js';
import { seesEntity } from './perception.js';
import {
  canReachEntity,
  distance,
  observedApproach,
  observedApproachPath,
  findPath,
  interactionAnchor,
  isWalkable,
} from './spatial.js';
import {
  bodyProfile,
  bodySpaceAt,
  currentRouteBody,
  spatialMap,
  supportedPosition,
  worldPosition,
  worldSupport,
} from './spatial-state.js';
import {
  headingFrame,
  sameFoot,
  surfaceById,
  surfaceContains,
  surfaceHeight,
} from '@open-legend/spatial';
import { subjectReferenceCurrent } from './worlds/base/knowledge.js';
import { activelyParticipates } from './participation-state.js';
import { capabilityBlocked } from './status-capabilities.js';
import { rememberSighting } from './agency.js';
import type { RoutePlan, SurfacePoint } from '@open-legend/spatial';
import type { Action, Command, Entity, WorldState } from './types.js';

import { FOLLOW_OUTCOMES, FOLLOW_RULES } from './worlds/base/navigation.js';
export { FOLLOW_RULES } from './worlds/base/navigation.js';

/** Initial controller state from the admitted command; the kernel owns the action. */
export function followState(
  world: WorldState,
  actor: Entity,
  command: Extract<Command, { type: 'follow' }>,
  separation: number,
): NonNullable<Action['follow']> {
  const state: NonNullable<Action['follow']> = { distance: separation, nextRepathAt: 0 };
  if (command.relation === 'behind') state.relation = 'behind';
  else if (command.relation) {
    state.relation = 'beside';
    const target = entityGet(world.entities, command.targetId);
    // "Beside" keeps whichever side the follower starts on, judged from the visible pose.
    const { right } = headingFrame(target?.spatial.heading ?? 0);
    const from = target ? worldPosition(target) : worldPosition(actor);
    const here = worldPosition(actor);
    state.side =
      command.relation === 'left'
        ? -1
        : command.relation === 'right'
          ? 1
          : (here.x - from.x) * right.x + (here.z - from.z) * right.z < 0
            ? -1
            : 1;
  }
  if (command.onLost) state.onLost = command.onLost;
  if (command.until !== undefined) state.until = command.until;
  if (command.complete) state.complete = true;
  return state;
}

function perceived(world: WorldState, actor: Entity, action: Action): Entity | undefined {
  const target =
    action.targetId && entityHas(world.entities, action.targetId)
      ? entityGet(world.entities, action.targetId)
      : undefined;
  // Check current evidence before reading a target transform: identity is not tracking permission.
  if (!target || !activelyParticipates(target) || !seesEntity(world, actor, target)) return;
  // After a disappearance, a new sighting is the same subject only through recognition,
  // never because the server knows it is the same entity.
  const episode = action.follow?.episode;
  // A native follower may have no episodic-memory association. Once sight was
  // broken, absence of that proof cannot become permission to re-identify a body.
  if (episode === undefined && action.follow?.pursuing)
    return subjectReferenceCurrent(world, actor.id, target.id, undefined) ? target : undefined;
  return episode === undefined || subjectReferenceCurrent(world, actor.id, target.id, episode)
    ? target
    : undefined;
}

/** Read permitted sight once per decision. A missing target permits only
 * last-seen pursuit. A refusal ends Follow before any route can be used. */
export function followTarget(
  world: WorldState,
  actor: Entity,
  action: Action,
): Entity | string | null {
  const follow = action.follow;
  if (!follow) return selectedOccurrenceRules(world).response.offers.availability.followUnperceived;
  if (capabilityBlocked(world, actor, 'actions') || capabilityBlocked(world, actor, 'locomotion'))
    return selectedOccurrenceRules(world).response.offers.availability.followRestricted;
  if (!supportedPosition(actor))
    return selectedOccurrenceRules(world).response.offers.availability.followUnsupported;
  const target = perceived(world, actor, action);
  // The disclosed loss policy moves only to the recorded sighting; nothing tracks the target.
  if (!target)
    return follow.onLost === 'last-seen' && follow.lastSeen
      ? null
      : selectedOccurrenceRules(world).response.offers.availability.followUnperceived;
  if (!target.actor?.alive)
    return selectedOccurrenceRules(world).response.offers.availability.followDead;
  if ((target.actor.physicalLife ?? 0) !== action.targetLife)
    return selectedOccurrenceRules(world).response.offers.availability.followChanged;
  return target;
}

/** Record only what the follower sees now: position, support and travel direction. */
function observe(
  world: WorldState,
  actor: Entity,
  action: Action,
  target: Entity,
  recordSighting: boolean,
): void {
  const follow = action.follow!;
  const point = supportedPosition(target);
  if (!point) return;
  const previous = follow.lastSeen?.point;
  const moved = previous && distance(previous, point) >= FOLLOW_RULES.headingEvidence;
  if (moved) follow.travelHeading = Math.atan2(point.x - previous.x, point.z - previous.z);
  if (!previous || previous.surfaceId !== point.surfaceId || moved || !follow.lastSeen)
    follow.lastSeen = { point: { ...point }, at: world.simTime };
  else follow.lastSeen.at = world.simTime;
  follow.episode ??= world.perceptionEpisodes?.[actor.id]?.[target.id];
  if (recordSighting) rememberSighting(world, actor.id, target.id, follow.lastSeen.point);
}

/** Behind/beside need an observed travel direction; until one exists, or when that stance
 * is not usable ground, hold near instead. */
function relationSlot(
  world: WorldState,
  actor: Entity,
  action: Action,
  target: Entity,
): SurfacePoint | null {
  const follow = action.follow!;
  const base = supportedPosition(target);
  if (!follow.relation || follow.travelHeading === undefined || !base) return null;
  const { forward, right } = headingFrame(follow.travelHeading);
  const offset =
    follow.relation === 'behind'
      ? { x: -forward.x, z: -forward.z }
      : { x: right.x * (follow.side ?? 1), z: right.z * (follow.side ?? 1) };
  const x = base.x + offset.x * follow.distance,
    z = base.z + offset.z * follow.distance;
  const surface = surfaceById(spatialMap(world), base.surfaceId);
  if (!surface || !surfaceContains(surface, { x, z })) return null;
  const slot = { x, y: surfaceHeight(surface, x, z), z, surfaceId: surface.id };
  return isWalkable(world, slot, slot.surfaceId, bodyProfile(actor)) ? slot : null;
}

function routeTo(world: WorldState, actor: Entity, point: SurfacePoint) {
  return findPath(
    world,
    worldPosition(actor),
    point,
    worldSupport(actor) ?? undefined,
    point.surfaceId,
    bodyProfile(actor),
  );
}

function dueToRepath(
  world: WorldState,
  follow: NonNullable<Action['follow']>,
  target: Entity,
): boolean {
  return (
    world.simTime >= follow.nextRepathAt &&
    (!follow.lastObservedPosition ||
      distance(follow.lastObservedPosition, worldPosition(target)) >=
        FOLLOW_RULES.targetDisplacement)
  );
}

function holdingPosition(
  world: WorldState,
  actor: Entity,
  action: Action,
  target: Entity,
  slot: SurfacePoint | null,
): boolean {
  const follow = action.follow!;
  const holding = action.stage === 'working';
  return follow.complete
    ? canReachEntity(world, actor, target, follow.distance)
    : slot
      ? distance(worldPosition(actor), slot) <=
          FOLLOW_RULES.slotTolerance + (holding ? FOLLOW_RULES.resumeMargin : 0) &&
        canReachEntity(world, actor, target, follow.distance + FOLLOW_RULES.slotTolerance)
      : canReachEntity(
          world,
          actor,
          target,
          follow.distance + (holding ? FOLLOW_RULES.resumeMargin : 0),
        );
}

/** Waiting and detached completion may see new evidence before the next
 * Follow turn. Check the same hold and destination without recording sight. */
export function followRouteCurrent(world: WorldState, actor: Entity, action: Action): boolean {
  const target = followTarget(world, actor, action);
  if (typeof target === 'string') return false;
  const slot = target && relationSlot(world, actor, action, target);
  if (target && holdingPosition(world, actor, action, target, slot)) return false;
  return matchesFollowGoal(world, action, target, slot);
}

function matchesFollowGoal(
  world: WorldState,
  action: Action,
  target: Entity | null,
  slot: SurfacePoint | null,
): boolean {
  const navigation = action.navigation,
    follow = action.follow;
  if (!navigation || !follow || (follow.until !== undefined && world.simTime >= follow.until))
    return false;
  const { request, failure } = navigation;
  const exact = request.destinations.length === 1 ? request.destinations[0] : undefined;
  if (!target)
    return (
      !!follow.pursuing &&
      !!follow.lastSeen &&
      !!exact &&
      !request.approach &&
      sameFoot(exact, follow.lastSeen.point)
    );
  if (follow.pursuing || dueToRepath(world, follow, target)) return false;
  // Only a pending route can tolerate drift until the next scheduled replan.
  // A miss concerns the exact attempted goal.
  if (slot) {
    if (request.approach || !exact || exact.surfaceId !== slot.surfaceId) return false;
    if (sameFoot(slot, exact)) return true;
    const origin = follow.lastObservedPosition,
      current = worldPosition(target);
    return (
      !failure &&
      !!origin &&
      Math.hypot(
        slot.x - current.x - (exact.x - origin.x),
        slot.z - current.z - (exact.z - origin.z),
      ) < 1e-7
    );
  }
  const input = request.approach;
  if (
    !input?.occupied ||
    input.movementLine ||
    input.reach !== follow.distance ||
    (input.targetSupport?.surfaceId ?? null) !== worldSupport(target) ||
    (failure && distance(input.targetPosition, worldPosition(target)) > 0)
  )
    return false;
  // Position drift can wait for the next replan. A changed pose cannot.
  const foot = input.targetPosition;
  const space = bodySpaceAt(world, target, foot);
  return (
    distance(input.goal, interactionAnchor(world, target, foot)) === 0 &&
    distance(input.occupied.min, space.min) === 0 &&
    distance(input.occupied.max, space.max) === 0
  );
}

/** A follower waits alone. Preview actions stay outside the world's wait index. */
function setFollowRoute(
  world: WorldState,
  actor: Entity,
  action: Action,
  path: Extract<RoutePlan, { status: 'reached' | 'pending' }>,
  admitted: boolean,
) {
  action.path = path.path;
  action.navigation =
    path.status === 'pending' ? { request: { ...path.request, wait: 'entity' } } : undefined;
  if (admitted && action.navigation) navigationMembershipChanged(world, actor.id, 'entity');
}

/** Lost sight under the last-seen policy: walk to the recorded point, then stop honestly. */
function pursue(
  world: WorldState,
  actor: Entity,
  action: Action,
  admitted: boolean,
): string | null {
  const follow = action.follow!;
  const point = follow.lastSeen!.point;
  if (
    worldSupport(actor) === point.surfaceId &&
    distance(worldPosition(actor), point) <= FOLLOW_RULES.resumeMargin
  )
    return FOLLOW_OUTCOMES.lastSeenReached;
  action.stage = 'approaching';
  if (
    action.navigation &&
    currentRouteBody(world, actor, action.navigation.request) &&
    matchesFollowGoal(world, action, null, null)
  )
    return action.navigation.failure ?? null;
  delete action.navigation;
  if (!follow.pursuing || !action.path.length) {
    follow.pursuing = true;
    const path = routeTo(world, actor, point);
    if (!path || (path.status !== 'reached' && path.status !== 'pending'))
      return FOLLOW_OUTCOMES.lastSeenNoRoute;
    setFollowRoute(world, actor, action, path, admitted);
  }
  return null;
}

/** Admission only prepares a disposable action. The kernel commits navigation
 * membership and a sighting once the action is accepted. */
export function updateFollowPath(
  world: WorldState,
  actor: Entity,
  action: Action,
  recordSighting = true,
): string | null {
  const target = followTarget(world, actor, action);
  if (typeof target === 'string') return target;
  const follow = action.follow!;
  if (!target) return pursue(world, actor, action, recordSighting);
  observe(world, actor, action, target, recordSighting);
  if (follow.pursuing) {
    // Reacquired through real sight: resume ordinary following from here.
    delete follow.pursuing;
    delete action.navigation;
    action.path = [];
  }
  const slot = relationSlot(world, actor, action, target);
  if (holdingPosition(world, actor, action, target, slot)) {
    action.stage = 'working';
    delete action.navigation;
    if (action.path.length) action.path = [];
    return null;
  }
  action.stage = 'approaching';
  if (action.navigation) {
    if (
      currentRouteBody(world, actor, action.navigation.request) &&
      matchesFollowGoal(world, action, target, slot)
    )
      return action.navigation.failure ?? null;
    delete action.navigation;
  }
  if (!action.path.length || dueToRepath(world, follow, target)) {
    // A slot off supported ground falls back to ordinary proximity rather than failing.
    const path =
      (slot && routeTo(world, actor, slot)) ||
      observedApproachPath(world, actor, observedApproach(world, target), follow.distance);
    if (!path || (path.status !== 'reached' && path.status !== 'pending'))
      return path?.status === 'budget-exceeded'
        ? selectedOccurrenceRules(world).response.offers.availability.followBudget
        : selectedOccurrenceRules(world).response.offers.availability.followNoRoute;
    setFollowRoute(world, actor, action, path, recordSighting);
    follow.lastObservedPosition = { ...worldPosition(target) };
    follow.nextRepathAt = world.simTime + FOLLOW_RULES.repathSeconds;
  }
  return null;
}
