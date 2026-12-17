import type {
  SurfacePoint,
  WalkRef,
  WorldInputResult,
  WorldInputScope,
  WorldInputUpdate,
} from '@open-legend/protocol';

/** One allocator per tool controller. An unanswered request still used its number. */
export function createDestinationInput() {
  let last: WalkRef | undefined;
  return (scope: WorldInputScope | undefined, position: SurfacePoint) => {
    if (!scope) throw new Error('A current controlling view is required to walk.');
    const { inputEpoch } = scope;
    const issued = last?.inputEpoch === inputEpoch ? last.movementIntent : 0;
    const movementIntent = Math.max(issued, scope.movementIntent) + 1;
    if (!Number.isSafeInteger(movementIntent))
      throw new Error('Movement requires a fresh input scope.');
    last = { inputEpoch, movementIntent };
    return { kind: 'destination', ...last, position } satisfies WorldInputUpdate;
  };
}

export function sameWalk(request: WalkRef, observed: WalkRef | undefined) {
  return (
    observed !== undefined &&
    request.inputEpoch === observed.inputEpoch &&
    request.movementIntent === observed.movementIntent
  );
}

/** Serial capture and witness tools cannot continue after supersession or uncertain delivery. */
export function requireAcceptedWalk(request: WalkRef, result: WorldInputResult) {
  if (!result.ok || result.movementAccepted !== true)
    throw new Error(result.message || 'The selected walk was not accepted.');
  const scope = result.inputScope;
  if (
    !sameWalk(request, scope) ||
    scope.movementPending ||
    (scope.walk && !sameWalk(request, scope.walk))
  )
    throw new Error('The controlling view no longer confirms the selected walk.');
}
