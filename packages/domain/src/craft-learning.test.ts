import { describe, expect, it } from 'vitest';
import { stockedCamp } from '../../../tests/fixtures/world.js';
import { advanceWithNavigation } from '../../../tests/fixtures/navigation.js';
import { admitDeclaration } from './declarations.js';
import { executeCommand } from './kernel.js';
import { entityGet, entityValues } from './entity-collection.js';
import { createItemLot, custodian, itemContainerCapacity } from './objects.js';
import { freezeWorld } from './draft.js';
import { PLAYER_ID } from './data.js';
import { canonicalJson } from './events.js';
import { ACTIVITY_LIMITS, occurrenceFor, type ActivityMethod } from './action-experience.js';
import { activityManifest, validateWorldModules } from './world-modules.js';
import type { Command, WorldState } from './types.js';

function fixture() {
  const world = stockedCamp();
  for (const body of entityValues(world.entities))
    if (body.actor) {
      body.actor.action = null;
      body.actor.agency.plan = null;
      if (body.id !== PLAYER_ID) body.actor.incapacitated = true;
    }
  createItemLot(world, PLAYER_ID, 'prepared_fiber', 20);
  createItemLot(world, PLAYER_ID, 'cord', 10);
  const admitted = admitDeclaration(
    world,
    {
      family: { id: 'base:woven-container', version: 1 },
      name: 'Small travel pouch',
      description: 'A woven pouch secured with cord.',
      inputs: [
        { role: 'pouch', definitionId: 'prepared_fiber', quantity: 2 },
        { role: 'binding', definitionId: 'cord', quantity: 1 },
      ],
      output: { name: 'Small travel pouch', description: 'A portable pouch.' },
      parameters: {},
    },
    {
      actorId: PLAYER_ID,
      requestId: 'learning-pouch',
      source: 'test-fixture',
      authority: { origin: 'player', policyRevision: 1 },
    },
  );
  expect(admitted.outcome.ok, admitted.outcome.message).toBe(true);
  return { world: freezeWorld(admitted.world), recipeId: admitted.outcome.recipeId! };
}
function perform(world: WorldState, fields: Omit<Command, 'actorId'>): WorldState {
  const result = executeCommand(world, {
    actorId: PLAYER_ID,
    humanInitiated: true,
    ...fields,
  } as Command);
  expect(result.outcome.ok, result.outcome.message).toBe(true);
  return freezeWorld(result.world);
}
function advance(world: WorldState, seconds: number): WorldState {
  const result = advanceWithNavigation(world, seconds);
  expect(result.outcome.ok, result.outcome.message).toBe(true);
  return freezeWorld(result.world);
}
function makeAndSetDown(world: WorldState, recipeId: string, id: string) {
  world = perform(world, { type: 'craft', id: `${id}-craft`, recipeId } as Command);
  const action = entityGet(world.entities, PLAYER_ID)!.actor!.action!;
  world = advance(world, world.recipes[recipeId]!.workSeconds);
  const made = occurrenceFor(world, PLAYER_ID, action.id)!;
  expect(made.status).toBe('completed');
  expect(made.outputs).toHaveLength(1);
  const itemId = made.outputs[0]!.itemId;
  world = perform(world, { type: 'drop', id: `${id}-drop`, itemId, quantity: 1 } as Command);
  world = advance(world, 1);
  const dropped = world.actionExperience.occurrences[PLAYER_ID]!.find(
    (entry) => entry.command.id === `${id}-drop`,
  )!;
  expect(dropped.status).toBe('completed');
  const crafted = occurrenceFor(world, PLAYER_ID, action.id)!;
  expect(dropped.connections).toContainEqual({
    from: crafted.id,
    relation: 'support',
    port: crafted.outputs[0]!.port,
  });
  return { world, itemId, crafted, dropped };
}

describe('ordinary manufacture and produced items', () => {
  it('executes a saved craft and drop method with the newly produced pouch', () => {
    const f = fixture();
    const ordinary = makeAndSetDown(f.world, f.recipeId, 'ordinary');
    const sources = [ordinary.crafted, ordinary.dropped];
    const canonical = structuredClone(sources);
    const recipe = ordinary.world.recipes[f.recipeId]!;
    const [output] = recipe.outputs;
    expect(ordinary.crafted.outputs).toEqual([
      {
        port: output!.port,
        definitionId: output!.definition.id,
        quantity: 1,
        itemId: ordinary.itemId,
      },
    ]);
    const name = 'Make a pouch and set it down';
    const manifest = activityManifest(ordinary.world);
    const meaning: Pick<ActivityMethod, 'executable' | 'manifest' | 'roles' | 'root'> = {
      manifest,
      executable: true,
      roles: {},
      root: {
        kind: 'sequence',
        name,
        children: [
          {
            kind: 'invoke',
            key: 'make',
            name: recipe.name,
            command: 'craft',
            args: { recipeId: { literal: recipe.id } },
            outputs: [{ port: output!.port, definitionId: output!.definition.id, quantity: 1 }],
          },
          {
            kind: 'invoke',
            key: 'set-down',
            name: 'Set the pouch down',
            command: 'drop',
            args: {
              itemId: { output: 'make', port: output!.port, quantity: 1 },
              quantity: { literal: 1 },
            },
          },
        ],
      },
    };
    const method: ActivityMethod = {
      ...meaning,
      id: 'fixture-craft-and-drop',
      name,
      signature: canonicalJson(meaning),
    };
    expect(new TextEncoder().encode(JSON.stringify(method)).length).toBeLessThanOrEqual(
      ACTIVITY_LIMITS.recordBytes,
    );
    let world = structuredClone(ordinary.world);
    // Supply the retained method explicitly. This fixture exercises execution and admission.
    world.actionExperience.methods[method.id] = method;
    world.actionExperience.acquisitions[PLAYER_ID] = {
      [method.id]: {
        id: method.id,
        methodId: method.id,
        actorId: PLAYER_ID,
        at: world.simTime,
        supports: [
          {
            occurrenceIds: sources.map((source) => source.id),
            evidenceIds: sources.flatMap((source) => source.evidenceIds),
            revoked: false,
          },
        ],
        status: 'tentative',
        bindings: {},
      },
    };
    world = freezeWorld(world);
    expect(itemContainerCapacity(world, entityGet(world.entities, ordinary.itemId)!)).toBe(8);
    expect(entityGet(world.entities, custodian(world, ordinary.itemId))!.kind).toBe('item-pile');
    validateWorldModules(world);
    const replay = {
      type: 'activity',
      actorId: PLAYER_ID,
      id: 'ordinary-replay',
      methodId: method.id,
      bindings: {},
    } satisfies Command;
    const changedMeaning = structuredClone(world);
    // A definition edit invalidates the method without a version bump.
    changedMeaning.moduleManifest.appraisals!.definitions[0]!.label += ' changed';
    expect(activityManifest(changedMeaning)).not.toBe(method.manifest);
    expect(executeCommand(freezeWorld(changedMeaning), replay).outcome.code).toBe('unknown-method');
    const withoutManufacture = structuredClone(world);
    withoutManufacture.moduleManifest.activityHosts =
      withoutManufacture.moduleManifest.activityHosts.filter(
        (pin) => pin.id !== 'base:manufacturing',
      );
    expect(executeCommand(freezeWorld(withoutManufacture), replay).outcome.ok).toBe(false);
    world = perform(world, replay);
    world = advance(world, recipe.workSeconds + 2);
    const outputs = entityValues(world.entities).filter(
      (body) => body.item?.definitionPin.id === output!.definition.id && !body.retirement,
    );
    expect(outputs).toHaveLength(2);
    const fresh = outputs.find((body) => body.id !== ordinary.itemId)!;
    expect(fresh).toBeDefined();
    expect(itemContainerCapacity(world, fresh)).toBe(8);
    expect(entityGet(world.entities, custodian(world, fresh.id))!.kind).toBe('item-pile');
    expect(
      world.actionExperience.occurrences[PLAYER_ID]!.some(
        (entry) =>
          entry.status === 'completed' &&
          entry.command.type === 'drop' &&
          entry.command.itemId === fresh.id,
      ),
    ).toBe(true);
    expect(sources.map((source) => occurrenceFor(world, PLAYER_ID, source.actionId))).toEqual(
      canonical,
    );
    validateWorldModules(world);
  });
});
