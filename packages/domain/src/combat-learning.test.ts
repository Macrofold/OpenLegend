import { describe, expect, it } from 'vitest';
import { fixture, command } from '../../../tests/fixtures/combat-execution.js';
import { advanceWithNavigation } from '../../../tests/fixtures/navigation.js';
import { advanceWorld, lethalAttackOffer } from './kernel.js';
import { freezeWorld } from './draft.js';
import { entityGet } from './entity-collection.js';
import { createItemLot } from './objects.js';
import { PLAYER_ID, NPC_ID } from './worlds/base/world.js';
import { worldPosition } from './spatial-state.js';
import { occurrenceFor } from './action-experience.js';
import { validateWorldModules } from './world-modules.js';
import type { TimedReleaseInput } from './execution-input.js';
import type { Command } from './types.js';

function completed(kind: 'strike' | 'aim', input: TimedReleaseInput, pointOnly = false) {
  const { world, toolId } = fixture();
  const target = entityGet(world.entities, NPC_ID)!;
  const targetLife = { id: target.id, life: target.actor!.physicalLife ?? 0 };
  const targetPosition = worldPosition(target);
  const aimPoint = { ...targetPosition, y: targetPosition.y + 0.2 };
  const base = { id: `ordinary-${kind}`, actorId: PLAYER_ID, targetId: NPC_ID };
  let ordinary: Extract<Command, { type: 'strike' | 'shoot-once' }>;
  let before = world;
  if (kind === 'strike') {
    const weaponItemId = createItemLot(world, PLAYER_ID, 'spear', 1);
    before = command(world, { type: 'equip', itemId: weaponItemId });
    ordinary = { ...base, type: 'strike', definitionId: 'spear', weaponItemId };
  } else {
    ordinary = { ...base, type: 'shoot-once', weaponItemId: toolId };
  }
  before = freezeWorld(before);
  let held = command(
    before,
    ordinary.type === 'strike'
      ? { ...ordinary, id: 'held-strike', manualExecution: true }
      : {
          id: 'held-aim',
          type: 'aim',
          ...(pointOnly ? { aimPoint } : { targetId: NPC_ID }),
          manualExecution: true,
        },
  );
  const action = entityGet(held.entities, PLAYER_ID)!.actor!.action!;
  held = advanceWorld(held, action.remainingSeconds).world;
  const release: Command =
    kind === 'strike'
      ? {
          type: 'release-strike',
          id: `confirmed-release-${action.id}`,
          actorId: PLAYER_ID,
          expectedActionId: action.id,
          releaseInput: input,
        }
      : {
          type: 'release-shot',
          id: `confirmed-release-${action.id}`,
          actorId: PLAYER_ID,
          aimId: action.id,
          releaseInput: input,
        };
  const review = lethalAttackOffer(held, release);
  if (kind === 'strike') expect(review).not.toBeNull();
  held = command(
    held,
    review ? { ...review.command, lethalPermission: review.permission } : { ...release },
  );
  const releaseOccurrence = occurrenceFor(held, PLAYER_ID, release.id)!;
  expect(releaseOccurrence.command).not.toHaveProperty('lethalPermission');
  held = advanceWorld(held, 40).world;
  const attack = occurrenceFor(held, PLAYER_ID, action.id)!;
  expect(attack.status).toBe('completed');
  expect(attack.noLearningControl).toBe(true);
  expect(attack.attackExecution!.input).toEqual(input);
  validateWorldModules(held);
  return { before, held, ordinary, attack, targetLife, aimPoint };
}

describe('held attack evidence and ordinary subject attacks', () => {
  it.each(['strike', 'aim'] as const)(
    'records a neutral held %s and completes a fresh ordinary attack without a release command',
    (kind) => {
      const { before, held, ordinary, attack, targetLife } = completed(kind, { kind: 'ordinary' });
      if (kind === 'strike') expect(attack.command).toMatchObject({ targetId: NPC_ID });
      else expect(attack.release?.aimTarget).toEqual(targetLife);
      const canonical = structuredClone(attack);
      const review = lethalAttackOffer(before, ordinary);
      const started = command(
        before,
        review ? { ...review.command, lethalPermission: review.permission } : { ...ordinary },
      );
      const actionId = entityGet(started.entities, PLAYER_ID)!.actor!.action!.id;
      const { world, outcome } = advanceWithNavigation(started, 100);
      expect(outcome.ok, outcome.message).toBe(true);
      expect(
        world.events.filter(
          (event) =>
            event.type === (kind === 'strike' ? 'struck' : 'shot-released') &&
            event.data?.['actionId'] === actionId,
        ),
      ).toHaveLength(1);
      expect(entityGet(world.entities, PLAYER_ID)!.actor!.action).toBeNull();
      const resolved = occurrenceFor(world, PLAYER_ID, actionId)!;
      expect(resolved.status).toBe('completed');
      expect(resolved.attackExecution).toBeUndefined();
      expect(resolved.command).toMatchObject({ type: ordinary.type, targetId: NPC_ID });
      expect(resolved.command).not.toHaveProperty('manualExecution');
      expect(resolved.command).not.toHaveProperty('aimPoint');
      expect(resolved.command).not.toHaveProperty('lethalPermission');
      expect(occurrenceFor(held, PLAYER_ID, attack.actionId)).toEqual(canonical);
      validateWorldModules(world);
    },
  );

  it('keeps a zero-score timed strike marked as human-controlled in the action record', () => {
    const { attack } = completed('strike', { kind: 'timed-release', phase: 0.2 });
    expect(attack.attackExecution!.assessment).toMatchObject({ score: 0, mode: 'manual' });
    expect(attack.noLearningControl).toBe(true);
  });

  it('retains a neutral point shot without recording the point as a subject', () => {
    const { attack, aimPoint } = completed('aim', { kind: 'ordinary' }, true);
    expect(attack.command).toMatchObject({ aimPoint });
    expect(attack.command).not.toHaveProperty('targetId');
    expect(attack.release).toBeDefined();
    expect(attack.release!.aimTarget).toBeUndefined();
  });
});
