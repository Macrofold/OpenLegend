import { strikeDefinition } from './strikes.js';
import type { Entity, WorldState } from './types.js';
export interface ObservedActionAnimation {
  id: string;
  kind: 'punch' | 'melee';
  phase: 'windup' | 'active' | 'recovery';
  tool?: string;
  progress: number;
  direction: { x: number; z: number };
}
/** Prepare the public strike pose from the measured body heading without sampling target sight.
 * Explicit null clears the animation after completion or cancellation. */
export function observedActionAnimation(
  world: WorldState,
  entity: Entity,
): ObservedActionAnimation | null {
  const action = entity.actor?.action;
  if (action?.type !== 'strike' || action.stage !== 'working') return null;
  const definition = strikeDefinition(action.definitionId, world, action.weaponItemId);
  if (!definition) return null;
  return {
    id: action.id,
    kind: definition.animation,
    phase: action.strikePhase ?? 'windup',
    ...(action.weaponItemId ? { tool: world.itemDefinitions[definition.id]!.name } : {}),
    progress:
      action.totalSeconds === 0
        ? 1
        : Math.max(0, Math.min(1, 1 - action.remainingSeconds / action.totalSeconds)),
    direction: { x: Math.sin(entity.spatial.heading), z: Math.cos(entity.spatial.heading) },
  };
}
