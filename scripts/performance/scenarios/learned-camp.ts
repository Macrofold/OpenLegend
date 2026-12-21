import assert from 'node:assert/strict';
import '../../../packages/domain/src/index.js';
import { initializeCollisionRuntime } from '../../../packages/spatial/src/rapier.js';
import type {
  ActivityAcquisition,
  ActivityMethod,
  ActivityNode,
} from '../../../packages/domain/src/action-experience.js';
import { arrangePlan, type PlannedCommand } from '../../../packages/domain/src/agency.js';
import { setAttentionFocus } from '../../../packages/domain/src/attention.js';
import { applicableConsumption } from '../../../packages/domain/src/body-policy.js';
import { reserveEntityId } from '../../../packages/domain/src/data.js';
import { updateWorld } from '../../../packages/domain/src/draft.js';
import { entityGet, entitySet } from '../../../packages/domain/src/entity-collection.js';
import { cookingChoices } from '../../../packages/domain/src/food-preparation.js';
import {
  advanceWorld,
  executeCommand,
  initializePerception,
  inventoryFor,
  queryMemories,
} from '../../../packages/domain/src/kernel.js';
import { createItemLot, itemFor, retireItem } from '../../../packages/domain/src/objects.js';
import { seesEntity } from '../../../packages/domain/src/perception.js';
import { setSpatialPosition, worldPlacement } from '../../../packages/domain/src/spatial-state.js';
import type { Command, Entity, WorldState } from '../../../packages/domain/src/types.js';
import { attributeDefinition, setAttribute } from '../../../packages/domain/src/world-modules.js';
import { BASE_FIRE_CARE } from '../../../packages/domain/src/worlds/base/fire-rules.js';
import { prepareBaseInitialWorldState } from '../../../packages/domain/src/worlds/base/initial-opening.js';
import { starterGroundAt } from '../../../packages/domain/src/worlds/base/landscape.js';
import { BASE_RESOURCE_GATHERING_SECONDS } from '../../../packages/domain/src/worlds/base/resources.js';
import { baseSpatial } from '../../../packages/domain/src/worlds/base/spatial-definitions.js';
import {
  createActor,
  createFreshBaseWorld,
} from '../../../packages/domain/src/worlds/base/world.js';

const actorId = 'camp-resident';
const playerId = 'camp-player';
const hearthIds = {
  lit: 'camp-lit-hearth',
  fueled: 'camp-fueled-hearth',
  empty: 'camp-empty-hearth',
};
const sourceIds = { reeds: 'camp-reeds', branches: 'camp-branches' };
const drillId = 'camp-drill';
const oldCookedId = 'camp-old-cooked';
const freshRawId = 'camp-fresh-raw';
const freshFuelId = 'camp-fresh-fuel';
const freshTinderId = 'camp-fresh-tinder';

interface CampOptions {
  mode?: 'practical' | 'control' | 'mixed' | 'speech' | 'interleaved';
  repetitions?: 1 | 2;
  focusCamp?: boolean;
  accountId?: string;
  seed?: number;
}

interface Demonstration {
  planId: string;
  steps: number;
  occurrenceIds: string[];
  productId: string;
}

function person(world: WorldState, id: string, controller: 'player' | 'npc', x: number, z: number) {
  assert(world.map.spatial);
  const position = starterGroundAt(world.map.spatial, x, z);
  reserveEntityId(world, id);
  entitySet(world.entities, id, {
    id,
    name: controller === 'player' ? 'Traveler' : 'Alex',
    nameForm: 'proper',
    kind: controller,
    spatial: { ...baseSpatial('person'), heading: Math.PI },
    placement: worldPlacement(position, position.surfaceId),
    actor: createActor(world, controller, 55, { initialGoals: [] }, 90),
  });
  world.memories[id] = [];
  world.knowledge[id] = [];
}

function scenery(
  world: WorldState,
  id: string,
  name: string,
  x: number,
  z: number,
  component: Pick<Entity, 'kind' | 'resource' | 'heat'>,
) {
  assert(world.map.spatial);
  const position = starterGroundAt(world.map.spatial, x, z);
  reserveEntityId(world, id);
  entitySet(world.entities, id, {
    id,
    name,
    spatial: baseSpatial('object'),
    placement: worldPlacement(position, position.surfaceId),
    ...component,
  });
}

function resident(world: WorldState): Entity & { actor: NonNullable<Entity['actor']> } {
  const entity = entityGet(world.entities, actorId);
  assert(entity?.actor);
  return entity as Entity & { actor: NonNullable<Entity['actor']> };
}

function relocateForSetup(world: WorldState) {
  assert(world.map.spatial);
  const actor = resident(world);
  const position = starterGroundAt(world.map.spatial, 11, 13);
  setSpatialPosition(world, actor, position, position.surfaceId, { heading: Math.PI });
  // Each demonstration begins with a hungry, rested participant. This is
  // deliberate scenario preparation before any selected work is submitted.
  const consumption = applicableConsumption(world, actor);
  const fullness = consumption && attributeDefinition(world, consumption.attributeId);
  const energy = attributeDefinition(world, 'wilderness:energy');
  assert(fullness?.schema.kind === 'number' && energy?.schema.kind === 'number');
  setAttribute(
    world,
    actor,
    fullness,
    fullness.schema.min + (fullness.schema.max - fullness.schema.min) * 0.55,
    [],
  );
  setAttribute(
    world,
    actor,
    energy,
    energy.schema.min + (energy.schema.max - energy.schema.min) * 0.9,
    [],
  );
  initializePerception(world, []);
}

function supplyMeal(world: WorldState, planId: string, steps: number) {
  // Discard only the previous setup's surplus material. A gathering result is
  // a real lot with its original lineage, so use the ordinary lot owner.
  for (const item of inventoryFor(world, actorId)) {
    if (item.definitionId === 'wood' || item.definitionId === 'raw_fiber')
      retireItem(world, item.id, `${planId}-setup`);
  }
  const rawId = createItemLot(world, actorId, 'raw_meat', 1, `${planId}-raw`);
  if (steps === 4) createItemLot(world, actorId, 'wood', 1, `${planId}-fuel`);
  if (steps >= 3 && steps < 6) createItemLot(world, actorId, 'raw_fiber', 1, `${planId}-tinder`);

  // Re-establish this fixture's initial hearth condition between independent
  // demonstrations, including clearing any previous establishment references.
  const fire = entityGet(world.entities, hearthIds.empty);
  assert(fire);
  fire.heat = {
    lit: steps === 2,
    fuelSeconds: steps <= 3 ? BASE_FIRE_CARE.fuel.secondsPerUnit : 0,
  };
  relocateForSetup(world);
  return rawId;
}

function mealCommands(
  world: WorldState,
  planId: string,
  steps: number,
  rawId: string,
  mixed = false,
): PlannedCommand[] {
  const commands: PlannedCommand[] = [];
  const id = (suffix: string) => `${planId}-${suffix}`;
  if (steps === 6)
    commands.push({
      type: 'gather',
      targetId: sourceIds.reeds,
      gatheringMode: 'bare-hands',
      id: id('reeds'),
      actorId,
    });
  if (steps >= 5)
    commands.push({
      type: 'gather',
      targetId: sourceIds.branches,
      gatheringMode: 'bare-hands',
      id: id('branches'),
      actorId,
    });
  if (steps >= 4)
    commands.push({
      type: 'tend-fire',
      operation: 'fuel',
      targetId: hearthIds.empty,
      ...(steps === 4 ? { itemId: id('fuel') } : {}),
      id: id('add-fuel'),
      actorId,
    });
  if (steps >= 3)
    commands.push({
      type: 'tend-fire',
      operation: 'light',
      targetId: hearthIds.empty,
      id: id('light'),
      actorId,
    });

  const cook = cookingChoices(world, inventoryFor(world, actorId), hearthIds.empty, rawId).find(
    (choice) => choice.preparationId === 'base:cook-meat',
  );
  assert(cook);
  commands.push({ ...cook, id: id('cook'), actorId });
  if (mixed)
    commands.push({ type: 'say', text: 'The breeze feels cool.', id: id('talk'), actorId });
  commands.push({
    type: 'eat',
    itemFromStep: id('cook'),
    id: id('eat'),
    actorId,
  });
  return commands;
}

/** Run one intact chosen plan through the domain interval owner, including its
 * ordinary dispatch, earlier-result binding and timed work completion. */
function completePlan(world: WorldState, planId: string, commands: PlannedCommand[]) {
  let next = updateWorld(world, (draft) => {
    const owner = resident(draft).actor;
    const result = arrangePlan(
      draft,
      owner,
      planId,
      commands,
      'replace',
      owner.agency.plan?.revision ?? 0,
      null,
    );
    assert(result.ok, JSON.stringify(result));
  });
  for (
    let interval = 0;
    interval < 128 && resident(next).actor.agency.plan?.status === 'active';
    interval++
  ) {
    const result = advanceWorld(next, 30);
    assert(result.outcome.ok, JSON.stringify(result.outcome));
    next = result.world;
  }
  const plan = resident(next).actor.agency.plan;
  assert(plan?.status === 'completed', JSON.stringify(plan));
  assert(plan.steps.every((step) => step.status === 'completed' && step.outcome?.ok));
  const occurrences = next.actionExperience.occurrences[actorId] ?? [];
  const rows = commands.map((command) => {
    const row = occurrences.find((entry) => entry.commandId === command.id);
    assert(row?.parentId === planId && row.status === 'completed', JSON.stringify(row));
    return row;
  });
  assert.deepEqual(
    rows.at(-1)?.selectedSpan,
    rows.map((row) => row.id),
  );
  return { world: next, rows };
}

function say(world: WorldState, command: Extract<Command, { type: 'say' }>) {
  const result = executeCommand(world, command);
  assert(result.outcome.ok, JSON.stringify(result.outcome));
  return result.world;
}

/** Prepare only the source history. Start the signed Rust server on this
 * snapshot and wait for idle learning to drain before measuring retrieval. */
export async function prepareLearnedCamp(options: CampOptions = {}) {
  await initializeCollisionRuntime();
  const mode = options.mode ?? 'practical';
  const repetitions = options.repetitions ?? 1;
  const accountId = options.accountId ?? 'local-player';
  let world = createFreshBaseWorld(
    options.seed ?? 1086,
    { creatorAccountIds: [accountId], playerAccountId: accountId },
    { worldId: `learned-camp-${mode}`, playerId },
  );
  person(world, playerId, 'player', 13, 11);
  person(world, actorId, 'npc', 11, 13);
  // The five simultaneous starts need detailed attention on five objects
  // plus the speaker. Ordinary incidental sight alone does not grant it.
  if (options.focusCamp !== false) resident(world).actor.attentionCapacity = 13;
  scenery(world, sourceIds.reeds, 'River reeds', 11, 11.5, {
    kind: 'resource',
    resource: {
      definitionId: 'raw_fiber',
      quantity: 48,
      workSeconds: BASE_RESOURCE_GATHERING_SECONDS.raw_fiber,
    },
  });
  scenery(world, sourceIds.branches, 'Fallen branches', 11, 9.5, {
    kind: 'resource',
    resource: {
      definitionId: 'wood',
      quantity: 36,
      workSeconds: BASE_RESOURCE_GATHERING_SECONDS.wood,
    },
  });
  scenery(world, hearthIds.lit, 'Burning hearth', 13, 8, {
    kind: 'campfire',
    heat: { lit: true, fuelSeconds: BASE_FIRE_CARE.fuel.maximumFuelSeconds },
  });
  scenery(world, hearthIds.fueled, 'Hearth with laid fuel', 9, 8, {
    kind: 'campfire',
    heat: { lit: false, fuelSeconds: BASE_FIRE_CARE.fuel.secondsPerUnit },
  });
  scenery(world, hearthIds.empty, 'Central hearth', 11, 7.5, {
    kind: 'campfire',
    heat: { lit: false, fuelSeconds: 0 },
  });
  createItemLot(world, actorId, 'spear', 1, drillId);
  const bag = createItemLot(world, actorId, 'woven_bag', 1, 'camp-bag');
  createItemLot(world, bag, 'cooked_meat', 1, oldCookedId);
  prepareBaseInitialWorldState(world);
  world.paused = false;

  const demonstrations: Demonstration[] = [];
  const lengths =
    mode === 'control' ? [2] : mode === 'practical' || mode === 'mixed' ? [2, 3, 4, 5, 6] : [];
  for (const steps of lengths) {
    for (let repeat = 1; repeat <= repetitions; repeat++) {
      const planId = `camp-plan-${steps}-${repeat}`;
      let rawId: string | undefined;
      world = updateWorld(world, (draft) => {
        rawId = supplyMeal(draft, planId, steps);
      });
      assert(rawId);
      const completed = completePlan(world, planId, mealCommands(world, planId, steps, rawId));
      world = completed.world;
      const rows = completed.rows;
      const cook = rows.find((row) => row.command.type === 'cook');
      const eat = rows.at(-1);
      const productId = cook?.outputs.find(
        (output) => output.definitionId === 'cooked_meat',
      )?.itemId;
      assert(productId && eat?.command.type === 'eat' && eat.command.itemId === productId);
      assert(!itemFor(world, productId) && !itemFor(world, rawId));
      assert.equal(itemFor(world, oldCookedId)?.quantity, 1);
      assert.equal(itemFor(world, drillId)?.quantity, 1);
      if (steps === 4) assert(!itemFor(world, `${planId}-fuel`));
      if (steps >= 3 && steps < 6) assert(!itemFor(world, `${planId}-tinder`));
      for (const gather of rows.filter((row) => row.command.type === 'gather')) {
        const [output] = gather.outputs;
        assert(output && output.quantity > 0);
        assert.equal(itemFor(world, output.itemId)?.quantity ?? 0, output.quantity - 1);
        const operation = output.definitionId === 'wood' ? 'fuel' : 'light';
        const use = rows.find(
          (row) => row.command.type === 'tend-fire' && row.command.operation === operation,
        );
        assert(
          use?.connections.some(
            (link) =>
              link.from === gather.id &&
              link.relation === 'material' &&
              link.port === output.port &&
              link.quantity === 1,
          ),
        );
      }
      demonstrations.push({
        planId,
        steps,
        occurrenceIds: rows.map((row) => row.id),
        productId,
      });
    }
  }

  const speechOccurrenceIds: string[] = [];
  if (mode === 'mixed' || mode === 'speech') {
    world = updateWorld(world, relocateForSetup);
    const planId = 'camp-ordinary-speech';
    const lines = [
      'The clouds look high today.',
      'I heard water nearby.',
      'The clouds look high today.',
    ];
    const spoken = completePlan(
      world,
      planId,
      lines.map((line, index) => ({
        type: 'say',
        text: line,
        id: `${planId}-${index + 1}`,
        actorId,
        ...(index === 1 ? { targetId: playerId } : {}),
      })),
    );
    world = spoken.world;
    speechOccurrenceIds.push(...spoken.rows.map((row) => row.id));
  }
  if (mode === 'mixed' || mode === 'interleaved') {
    const mixedPlan = 'camp-mixed-meal';
    let mixedRawId: string | undefined;
    world = updateWorld(world, (draft) => {
      mixedRawId = supplyMeal(draft, mixedPlan, 2);
    });
    assert(mixedRawId);
    const completed = completePlan(
      world,
      mixedPlan,
      mealCommands(world, mixedPlan, 2, mixedRawId, true),
    );
    world = completed.world;
    const [cook, talk, eat] = completed.rows;
    const productId = cook?.outputs.find((output) => output.definitionId === 'cooked_meat')?.itemId;
    assert(
      cook &&
        productId &&
        talk?.command.type === 'say' &&
        eat?.command.type === 'eat' &&
        eat.command.itemId === productId,
    );
    speechOccurrenceIds.push(talk.id);
    demonstrations.push({
      planId: mixedPlan,
      steps: 2,
      occurrenceIds: [cook.id, eat.id],
      productId,
    });
  }

  world = updateWorld(world, (draft) => {
    for (const item of inventoryFor(draft, actorId)) {
      if (item.definitionId === 'wood' || item.definitionId === 'raw_fiber')
        retireItem(draft, item.id, 'camp-final-setup');
    }
    createItemLot(draft, actorId, 'raw_meat', 2, freshRawId);
    createItemLot(draft, actorId, 'wood', 1, freshFuelId);
    createItemLot(draft, actorId, 'raw_fiber', 1, freshTinderId);
    const fire = entityGet(draft.entities, hearthIds.empty);
    assert(fire);
    fire.heat = { lit: false, fuelSeconds: 0 };
    relocateForSetup(draft);
  });
  if (mode === 'mixed') {
    world = say(world, {
      type: 'say',
      text: 'The river path is quiet this morning.',
      id: 'camp-player-utterance',
      actorId: playerId,
      targetId: actorId,
    });
    assert(
      queryMemories(world, actorId, { entityId: playerId, limit: 300 }).some(
        (memory) => memory.speakerId === playerId && memory.eventType === 'speech',
      ),
    );
  }

  assert.equal(Object.keys(world.actionExperience.acquisitions[actorId] ?? {}).length, 0);
  assert(world.actionExperience.learning[actorId]?.pending.length);
  const targets = [...Object.values(sourceIds), ...Object.values(hearthIds)];
  if (options.focusCamp !== false) {
    world = updateWorld(world, (draft) => {
      const attention = draft.perceptionEvidence![actorId]!.attention!;
      const keys = targets.map((id) => {
        const key = Object.keys(attention.annotations).find(
          (key) => attention.annotations[key]!.sourceId === id,
        );
        assert(key, `Missing perception of ${id}`);
        return key;
      });
      assert(setAttentionFocus(draft, actorId, keys));
      assert(targets.every((id) => attention.entries.some((entry) => entry.sourceId === id)));
    });
  }
  for (const id of targets) {
    const target = entityGet(world.entities, id);
    assert(target && seesEntity(world, resident(world), target), `Camp target not visible: ${id}`);
  }

  return {
    world,
    actorId,
    playerId,
    demonstrations,
    hearthIds,
    sourceIds,
    drillId,
    oldCookedId,
    freshRawId,
    freshFuelId,
    freshTinderId,
    speechOccurrenceIds,
  };
}

/** Check saved Rust acquisitions against the completed actions. Identical
 * demonstrations can share one offer within a discovery batch. */
export function verifyCampLearning(
  camp: Awaited<ReturnType<typeof prepareLearnedCamp>>,
  methods: ActivityMethod[],
  acquisitions: ActivityAcquisition[],
) {
  const byLength = new Map<number, string>();
  const sources = new Map(
    camp.world.actionExperience.occurrences[camp.actorId]!.map((row) => [row.id, row]),
  );
  const subroutines = new Set<string>();
  const acrossSpeech = camp.demonstrations.find((demo) => demo.planId === 'camp-mixed-meal');
  let linkedAcrossSpeech = false;
  assert.equal(new Set(methods.map((method) => method.signature)).size, methods.length);
  assert.equal(acquisitions.length, methods.length);
  for (const acquisition of acquisitions) {
    const method = methods.find((method) => method.id === acquisition.methodId);
    assert(method?.executable && method.root.kind === 'sequence');
    const steps: ActivityNode[] = method.root.children;
    assert.equal(acquisition.actorId, camp.actorId);
    assert(acquisition.supports.length > 0);
    for (const support of acquisition.supports) {
      assert(
        !support.revoked &&
          support.occurrenceIds.every((id) => !camp.speechOccurrenceIds.includes(id)),
      );
      const rows = support.occurrenceIds.map((id) => sources.get(id)!);
      assert.equal(steps.length, rows.length);
      for (const [i, step] of steps.entries()) {
        const command = rows[i]!.command;
        assert(step.kind === 'invoke' && step.command === command.type);
        if (command.type === 'tend-fire')
          assert.deepEqual(step.args.operation, { literal: command.operation });
        if (command.type === 'eat') {
          const cook = steps[i - 1];
          const output = rows[i - 1]?.outputs.find((item) => item.itemId === command.itemId);
          assert(cook?.kind === 'invoke' && cook.command === 'cook' && output);
          assert.deepEqual(step.args.itemId, { output: cook.key, port: output.port, quantity: 1 });
        }
      }
      const [from, to] = rows;
      if (rows.length === 2) {
        // Independent pairs also reinforce a known method inside longer plans.
        assert(
          from &&
            to &&
            to.connections.some((link) => link.from === from.id && link.relation === 'material'),
        );
        if (from.command.type === 'gather' && to.command.type === 'tend-fire') {
          subroutines.add(to.command.operation);
          continue;
        }
        assert(from.command.type === 'cook' && to.command.type === 'eat');
        if (acrossSpeech?.occurrenceIds[0] === from.id && acrossSpeech.occurrenceIds[1] === to.id)
          linkedAcrossSpeech = true;
      } else {
        assert(
          camp.demonstrations.some(
            ({ occurrenceIds }) =>
              occurrenceIds.length === rows.length &&
              occurrenceIds.every((id, i) => id === rows[i]!.id),
          ),
          'Expected a complete selected meal',
        );
      }
      assert.equal(byLength.get(rows.length) ?? method.id, method.id);
      byLength.set(rows.length, method.id);
    }
  }
  if (acrossSpeech) assert(linkedAcrossSpeech, 'Lost the Cook → Eat dependency across speech');
  assert.deepEqual(
    new Set(byLength.keys()),
    new Set(camp.demonstrations.map((demo) => demo.steps)),
  );
  assert.deepEqual(subroutines, byLength.has(6) ? new Set(['fuel', 'light']) : new Set());
  assert.equal(methods.length, byLength.size + subroutines.size);
  return byLength;
}
