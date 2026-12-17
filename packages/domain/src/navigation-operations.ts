/** Offline action navigation. The kernel commits admitted effects and owns
 * elapsed work. Route preparation cannot advance time or consume resources. */
import { selectedMovementRules, selectedOrdinaryActionRules } from './world-composition.js';
import {
  currentRouteBody,
  effectiveBodyProfile,
  worldPosition,
  worldSupport,
  bodyProfile,
  spatialMap,
  supportedPosition,
  requiresApproachSite,
} from './spatial-state.js';
import { pendingNavigationEntityIds } from './entity-index.js';
import { pendingBoundaryExitPreparation } from './boundary-assemblies.js';
import { type BoundaryExitPreparations } from './boundary-exits.js';
import { type ConstructionPermissionBatch } from './construction-permissions.js';
import {
  nativeRefugePreparationReady,
  type NativeRefugePreparations,
} from './native-response-navigation.js';
import { nativeResponseProfile } from './native-response.js';
import { navigationResultProblem } from './navigation-result.js';
import { entityGet } from './entity-collection.js';
import { baseRangedTargetPoint } from './worlds/base/ranged-counterplay.js';
import { castDefinition } from './finite-casts.js';
import { rangedApproachRange } from './ranged-policy.js';
import { itemFor } from './objects.js';
import { territorialDetourAvailable } from './territorial-threat.js';
import { reincarnationPolicy } from './reincarnation.js';
import { strikeDefinition, movingStrikeInReach, movingStrikeStance } from './strikes.js';
import { followRouteCurrent } from './follow.js';
import { isDraft } from 'immer';
import {
  distance3D,
  nextApproachPage,
  MOVEMENT,
  type RoutePlan,
  type NavigationRequest,
  type NavigationResult,
  type SurfacePoint,
} from '@open-legend/spatial';
import { draftWorld, finishTransitionWorld, readOnlyDraftView } from './draft.js';
import { canonicalJson, finish, finishInDraft, outcome } from './events.js';
import { visionRadius, directProbe } from './perception.js';
import {
  distance,
  interactionAnchor,
  findPath,
  hasLineOfSight,
  canReachEntity,
  findApproachPath,
  observedApproachPath,
  canReachPoint,
} from './spatial.js';
import {
  type Action,
  type Entity,
  type Outcome,
  type Position,
  type Transition,
  type WorldState,
} from './types.js';

export function actionReach(world: WorldState, action: Action): number {
  if (action.type === 'fish')
    return (
      castDefinition(world, entityGet(world.entities, action.targetId ?? ''))?.stanceTolerance ?? 0
    );
  if (action.type === 'pickup' || action.type === 'feed') return world.itemHandling.reach;
  if (action.type === 'treat-scar') return reincarnationPolicy(world)?.treatment?.reach ?? 0;
  if (action.type === 'strike') {
    const definition = strikeDefinition(action.definitionId, world, action.weaponItemId);
    return (
      (action.attackExecution
        ? definition?.range
        : action.strikeMotion
          ? definition?.preparationMotion?.standOffRange
          : definition?.preparationMotion?.startRange) ??
      definition?.approachRange ??
      definition?.range ??
      0
    );
  }
  if (!['hunt', 'practice-shot', 'aim', 'shoot-once'].includes(action.type))
    return action.approach?.storage
      ? world.itemHandling.reach
      : selectedMovementRules(world).interactionRadius;
  const range =
    world.itemDefinitions[itemFor(world, action.weaponItemId ?? '')?.definitionId ?? '']
      ?.rangedWeapon?.range ?? 0;
  // The selected profile owns its approach allowance. Completion rechecks actual range.
  return rangedApproachRange(world, range);
}
/** These activities travel to an explicitly chosen stance rather than a target's
 * current body. Keep endpoint selection and route completion on the same rule. */
function approachesChosenDestination(action: Action): boolean {
  switch (action.type) {
    case 'move':
    case 'assemble':
    case 'operate-gate':
    case 'impact-boundary':
    case 'place-hearth':
    case 'fish':
      return true;
    default:
      return false;
  }
}
export function targetPosition(world: WorldState, action: Action): Position | undefined {
  if (action.approach) return action.approach.position;
  if (action.ranged?.aimPoint) return action.ranged.aimPoint;
  return approachesChosenDestination(action)
    ? action.destination
    : worldPosition(actionTarget(world, action));
}
function actionTarget(world: WorldState, action: Action): Entity | undefined {
  return entityGet(
    world.entities,
    (action.ranged ? action.ranged.aimTarget?.id : (action.targetId ?? action.heatId)) ?? '',
  );
}
export function actionInReach(
  world: WorldState,
  actor: Entity,
  action: Action,
  origin = worldPosition(actor),
): boolean {
  if (action.approach)
    return (
      !!worldSupport(actor) &&
      !action.path.length &&
      canReachPoint(world, actor, action.approach.goal, actionReach(world, action), origin)
    );
  // A route in progress ends at its last point, not wherever a slice happens to stop inside
  // the tolerance, so arrival does not depend on how elapsed time was divided.
  if (approachesChosenDestination(action))
    return (
      !!action.destination &&
      !action.path.length &&
      worldSupport(actor) === action.destination.surfaceId &&
      distance(origin, action.destination) <=
        (action.type === 'fish' ? actionReach(world, action) : MOVEMENT.arrivalTolerance)
    );
  if (action.ranged?.aimPoint) return true;
  const target = actionTarget(world, action);
  if (
    target &&
    action.type === 'strike' &&
    strikeDefinition(action.definitionId, world, action.weaponItemId)?.preparationMotion
  )
    return movingStrikeInReach(world, actor, target, actionReach(world, action), origin);
  if (target && action.ranged)
    return (
      distance(interactionAnchor(world, actor, origin), baseRangedTargetPoint(world, target)) <=
        (action.attackExecution
          ? world.itemDefinitions[itemFor(world, action.weaponItemId!)!.definitionId]!.rangedWeapon!
              .range
          : actionReach(world, action)) &&
      (action.type !== 'practice-shot' ||
        hasLineOfSight(
          world,
          interactionAnchor(world, actor, origin),
          baseRangedTargetPoint(world, target),
        ))
    );
  return !!target && canReachEntity(world, actor, target, actionReach(world, action), origin);
}
export function approachPath(world: WorldState, actor: Entity, action: Action): RoutePlan | null {
  if (action.approach)
    return observedApproachPath(world, actor, action.approach, actionReach(world, action));
  const destination = targetPosition(world, action);
  if (!destination) return null;
  if (action.strikeMotion) {
    const target = actionTarget(world, action),
      definition = strikeDefinition(action.definitionId, world, action.weaponItemId),
      stance =
        target &&
        definition?.preparationMotion &&
        movingStrikeStance(world, actor, target, definition.preparationMotion.standOffRange);
    return stance
      ? findPath(
          world,
          worldPosition(actor),
          stance,
          worldSupport(actor)!,
          stance.surfaceId,
          bodyProfile(actor),
        )
      : null;
  }
  if (visionRadius(world, actor) === 0) {
    const path = directProbe(
      world,
      worldPosition(actor),
      destination,
      worldSupport(actor)!,
      approachesChosenDestination(action)
        ? action.destination!.surfaceId
        : (worldSupport(actionTarget(world, action)) ?? undefined),
      bodyProfile(actor),
    );
    return path ? { status: 'reached', path, length: 0, expanded: 0 } : null;
  }
  if (approachesChosenDestination(action))
    return findPath(
      world,
      worldPosition(actor),
      action.destination!,
      worldSupport(actor)!,
      action.destination!.surfaceId,
      bodyProfile(actor),
    );
  const target = actionTarget(world, action);
  return target
    ? findApproachPath(
        world,
        actor,
        target,
        actionReach(world, action),
        actor.actor?.controller === 'native' && !!actor.animal,
        action.ranged ? baseRangedTargetPoint(world, target) : undefined,
      )
    : null;
}
export function siteCurrent(
  world: WorldState,
  action: Action,
  target = actionTarget(world, action),
): boolean {
  const placement = target?.placement,
    site = action.approachSite;
  return (
    !!site &&
    !!target &&
    placement?.mode === 'world' &&
    placement.revision === site.revision &&
    placement.supportSurfaceId === site.support &&
    (target.actor ? (target.actor.physicalLife ?? 0) : null) === site.life &&
    distance3D(placement.position, site.position) === 0
  );
}

/** Forecast and execution discard the same obsolete endpoint. */
export function endpointUseful(world: WorldState, actor: Entity, action: Action): boolean {
  const last = action.path.at(-1);
  if (!last || (action.approachSite && !siteCurrent(world, action))) return false;
  if (action.approach)
    return canReachPoint(world, actor, action.approach.goal, actionReach(world, action), last);
  if (approachesChosenDestination(action))
    return (
      !!action.destination &&
      last.surfaceId === action.destination.surfaceId &&
      distance(last, action.destination) <=
        (action.type === 'fish' ? actionReach(world, action) : MOVEMENT.arrivalTolerance)
    );
  if (action.ranged) return actionInReach(world, actor, action, last);
  const target = actionTarget(world, action);
  return !!target && canReachEntity(world, actor, target, actionReach(world, action), last);
}

export interface ApproachEffects {
  territorialDetour?: true;
  navigationWait?: 'entity' | 'world';
}
/** Prepare a disposable action without spending an episode allowance or publishing
 * navigation membership. Preview, execution and motion shadows share this route owner. */
export function prepareApproach(
  world: WorldState,
  actor: Entity,
  action: Action,
  suppliedRoute?: SurfacePoint[],
): ApproachEffects | Outcome {
  const ordinaryRules = selectedOrdinaryActionRules(world);
  if (requiresApproachSite(action)) {
    if (!action.approachSite) {
      const target = actionTarget(world, action),
        placement = target?.placement;
      if (!target || placement?.mode !== 'world')
        return outcome(false, 'missing-target', ordinaryRules.movementMissingDestination);
      action.approachSite = {
        position: { ...placement.position },
        support: placement.supportSurfaceId,
        revision: placement.revision,
        life: target.actor ? (target.actor.physicalLife ?? 0) : null,
      };
    } else if (!siteCurrent(world, action))
      return outcome(false, 'missing-target', ordinaryRules.movementMissingDestination);
  }
  if (!targetPosition(world, action))
    return outcome(false, 'missing-target', 'That target no longer exists.');
  if (suppliedRoute) {
    const from = supportedPosition(actor);
    if (!from || !action.destination)
      return outcome(false, 'unsupported', 'Native movement requires actual support.');
    const map = spatialMap(world),
      body = bodyProfile(actor);
    const problem = navigationResultProblem(
      map,
      { from, destinations: [action.destination], body, geometryRevision: map.spatial.revision },
      { status: 'reached', path: suppliedRoute, length: 0 },
      body,
    );
    if (problem) return outcome(false, 'invalid-native-route', problem);
    const inReach = actionInReach(world, actor, action);
    action.path = suppliedRoute.map((point) => ({ ...point }));
    if (!inReach) action.stage = 'approaching';
    delete action.navigation;
    return {};
  }
  if (actionInReach(world, actor, action)) {
    if (action.approach) action.destination = supportedPosition(actor)!;
    return {};
  }
  const path = approachPath(world, actor, action);
  if (!path)
    return outcome(false, ordinaryRules.unreachable.code, ordinaryRules.unreachable.message);
  if (path.status !== 'reached' && path.status !== 'pending')
    return outcome(false, path.status, ordinaryRules.noRoute.message);
  if (path.status === 'pending' && !territorialDetourAvailable(actor))
    return outcome(
      false,
      'route-allowance',
      'The animal has exhausted this pursuit route allowance.',
    );
  action.stage = 'approaching';
  action.path = path.path;
  if (action.approach)
    action.destination =
      path.status === 'pending' ? undefined : (path.path.at(-1) ?? supportedPosition(actor)!);
  // Only unresolved requests join the wait index. A direct leg never
  // requires publishing navigation membership or reading the wait policy.
  if (path.status === 'reached') {
    delete action.navigation;
    return {};
  }
  const native = actor.actor?.controller === 'native' && actor.animal;
  const wait =
    native &&
    nativeResponseProfile(world, native.episode?.profilePin ?? native.profile)?.candidates
      .navigationWait;
  action.navigation = { request: { ...path.request, ...(wait ? { wait } : {}) } };
  return { territorialDetour: true, navigationWait: wait || 'world' };
}
/** One saved physical input check for waiting, route completion and advancement.
 * Completion additionally proves the exact request and validates every returned step. */
export function currentNavigationProfile(
  world: WorldState,
  actor: Entity,
  request: NavigationRequest,
) {
  const action = actor.actor?.action;
  if (!action?.navigation) return;
  const body = currentRouteBody(world, actor, request);
  if (!body || (action.type === 'follow' && !followRouteCurrent(world, actor, action))) return;
  const input = request.approach;
  if (action.approachSite) {
    const target = actionTarget(world, action);
    if (!target || !siteCurrent(world, action, target)) return;
    const goal = action.ranged
      ? baseRangedTargetPoint(world, target)
      : interactionAnchor(world, target);
    if (!input || distance3D(goal, input.goal) !== 0) return;
  }
  if (action.approach && (!input || distance3D(action.approach.goal, input.goal) !== 0)) return;
  if (
    input &&
    (action.approachSite || action.approach) &&
    input.reach !== actionReach(world, action)
  )
    return;
  return body;
}

type NavigationConstruction = Pick<ConstructionPermissionBatch, 'permissions' | 'campAssets'> & {
  boundaryExits?: BoundaryExitPreparations;
};

/** World-blocking navigation is a technical barrier; entity waits keep only their requester
 * stationary. Stale requests do not
 * block time: the next native step reconciles them. Never include another actor's destination
 * in the public barrier indicator. docs/architecture.md#navigation-preparation
 */
function pendingNavigation(
  world: WorldState,
  actorIds?: readonly string[],
  prepared?: NativeRefugePreparations,
  construction?: NavigationConstruction,
  worldOnly = true,
): boolean {
  const candidates = pendingNavigationEntityIds(world, worldOnly);
  if (!candidates.size) return false;
  const actors = actorIds
    ? actorIds.filter((id) => candidates.has(id)).map((id) => entityGet(world.entities, id)!)
    : [...candidates]
        .map((id) => entityGet(world.entities, id))
        .filter((entity): entity is Entity => !!entity);
  return actors.some((entity) => {
    if (entity.actor?.action?.assemblyExitPending) {
      if (!construction) return true;
      const checked = pendingBoundaryExitPreparation(
        world,
        entity.id,
        construction.permissions,
        construction.campAssets,
        construction.boundaryExits,
      );
      if (checked?.outcome.code === 'construction-exit-pending') return true;
    }
    if (
      (entity?.animal?.episode?.proposal || entity?.animal?.foraging?.proposal) &&
      (!worldOnly ||
        (entity.animal.episode?.proposal ?? entity.animal.foraging?.proposal)?.wait !== 'entity') &&
      !nativeRefugePreparationReady(world, entity, prepared)
    )
      return true;
    const request = entity.actor?.action?.navigation?.request;
    if (
      !entity.actor ||
      !request ||
      entity.actor.action?.navigation?.failure ||
      (worldOnly && request.wait === 'entity')
    )
      return false;
    if (
      entity.actor.action?.nativeLocomotion?.mode === 'escape' &&
      entity.animal?.episode &&
      entity.animal.episode.reviewAt <= world.simTime &&
      !entity.animal.episode.proposal
    )
      return false;
    return !!currentNavigationProfile(world, entity, request);
  });
}

/** Pending work of either scope, used by the existing worker coordinator. */
export function navigationPending(
  world: WorldState,
  actorIds?: readonly string[],
  prepared?: NativeRefugePreparations,
  construction?: NavigationConstruction,
): boolean {
  return pendingNavigation(world, actorIds, prepared, construction, false);
}
/** Only requests explicitly selecting entity waits may let the clock continue. */
export function navigationBlocked(
  world: WorldState,
  actorIds?: readonly string[],
  prepared?: NativeRefugePreparations,
  construction?: NavigationConstruction,
): boolean {
  return pendingNavigation(world, actorIds, prepared, construction);
}

/** Route results are untrusted derived data. Only a matching current action may accept them;
 * preparation may finish while paused, but this transition never moves or consumes anything.
 * archive/07-technical-architecture/spatial-world-runtime.md#navigation-preparation
 */
export function completeNavigation(
  original: WorldState,
  actorId: string,
  actionId: string,
  request: NavigationRequest,
  result: NavigationResult,
): Transition {
  return completeNavigationResult(original, actorId, actionId, request, result, false);
}

export interface NavigationCompletion {
  actorId: string;
  actionId: string;
  request: NavigationRequest;
  result: NavigationResult;
}

/** Preserve each answer's checks and reconciliation in order, without repeatedly
 * finalizing earlier answers. Nothing advances between these derived completions.
 * docs/performance.md#navigation-failure-and-shutdown
 */
export function completeNavigationBatch(
  original: WorldState,
  answers: readonly NavigationCompletion[],
): WorldState {
  if (!answers.length) return original;
  const world = draftWorld(original, {
    materializeNativeEntities: [...new Set(answers.map((answer) => answer.actorId))],
  });
  let accepted = false;
  for (const answer of answers) {
    const transition = completeNavigationResult(
      world,
      answer.actorId,
      answer.actionId,
      answer.request,
      answer.result,
      true,
    );
    accepted ||= transition.outcome.ok;
  }
  return accepted ? finishTransitionWorld(world) : original;
}

function completeNavigationResult(
  original: WorldState,
  actorId: string,
  actionId: string,
  request: NavigationRequest,
  result: NavigationResult,
  batched: boolean,
): Transition {
  const source = entityGet(readOnlyDraftView(readOnlyDraftView(original).entities), actorId),
    action = source?.actor?.action;
  const stale = (): Transition => ({
    world: original,
    events: [],
    outcome: outcome(false, 'stale-route', 'The route request is no longer current.'),
  });
  if (
    !source ||
    !action?.navigation ||
    action.navigation.failure ||
    action.id !== actionId ||
    canonicalJson(action.navigation.request) !== canonicalJson(request)
  )
    return stale();
  const profile = currentNavigationProfile(original, source, request);
  if (!profile) return stale();
  const failure = navigationResultProblem(
    spatialMap(original),
    request,
    result.status === 'no-route' && request.incomplete
      ? { status: 'budget-exceeded', path: [] }
      : result,
    profile,
  );
  const world =
      batched && isDraft(original)
        ? original
        : draftWorld(original, { materializeNativeEntities: [actorId] }),
    current = entityGet(world.entities, actorId)!.actor!.action!;
  const next = nextApproachPage(current.navigation!.request, result);
  if (next) {
    current.navigation!.request = next;
    return (batched ? finishInDraft : finish)(
      world,
      [],
      outcome(true, 'route-pending', 'Preparing the route.'),
    );
  }
  if (failure) current.navigation!.failure = failure;
  else {
    current.path = result.path.map((p) => ({ ...p }));
    if (current.approach) current.destination = current.path.at(-1) ?? { ...request.from };
    delete current.navigation;
  }
  return (batched ? finishInDraft : finish)(
    world,
    [],
    outcome(true, failure ? 'route-blocked' : 'route-ready', failure ?? 'Route ready.'),
  );
}
