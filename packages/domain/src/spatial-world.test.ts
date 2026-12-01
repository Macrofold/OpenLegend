import { expectCurrentWorldEquivalent } from '../../../tests/assert-current-world.js';
import { stockedCamp } from '../../../tests/fixtures/world.js';
import { entityGet, entityKeys, entityValues } from './entity-collection.js';
import { occupiedBodySweepClear } from './spatial.js';
import { bodyProfile, worldPosition, worldSupport } from './spatial-state.js';
import {
  advanceWithNavigation as advanceWorld,
  prepareWorldNavigation,
} from '../../../tests/fixtures/navigation.js';
import { describe, expect, it } from 'vitest';
import {
  PLAYER_ID,
  NPC_ID,
  canReachEntity,
  executeCommand,
  freezeWorld,
  hearsEntity,
  quantityOf,
  replaceSpatialLayout,
  reviveActor,
  seesEntity,
  setSpatialPosition,
  soundOrigin,
  speechExposure,
  validateSpatialWorld,
  type WorldState,
} from './index.js';
import { commitBodyEffects } from './living.js';
import { validateWorldModules } from './world-modules.js';
import { projectEventEvidence } from './speech.js';
import { materializeNativeValues } from './native-values.js';

function active() {
  const world = stockedCamp();
  world.paused = false;
  return world;
}
function advance(world: WorldState, seconds: number) {
  return advanceWorld(world, seconds).world;
}

function departingBird(world: WorldState) {
  const bird = entityGet(world.entities, 'bird-1')!;
  bird.spatial.flight = { routeId: bird.spatial.flight!.routeId, next: 1, waitSeconds: 180 };
  return bird;
}

describe('native spatial-world integration without providers', () => {
  it('continues explicitly shaped flight after a current JSON roundtrip', () => {
    const world = active();
    const bird = departingBird(world);
    bird.spatial.body = { ...bird.spatial.body, id: 'glider', radius: 0.1, height: 0.35 };
    // Connected flight definitions must agree on this deliberately supplied body.
    for (const route of Object.values(world.flightRoutes)) route.body = { ...bird.spatial.body };
    const restored = JSON.parse(JSON.stringify(materializeNativeValues(world))) as WorldState;
    validateSpatialWorld(restored);
    const direct = advance(world, 200),
      continued = advance(restored, 200);
    expect(worldPosition(entityGet(continued.entities, 'bird-1')!)).toEqual(
      worldPosition(entityGet(direct.entities, 'bird-1')!),
    );
    expect(entityGet(continued.entities, 'bird-1')!.spatial.flight).toEqual(
      entityGet(direct.entities, 'bird-1')!.spatial.flight,
    );
    const malformed = JSON.parse(JSON.stringify(restored)) as WorldState;
    Reflect.deleteProperty(entityGet(malformed.entities, 'bird-1')!.spatial.body, 'height');
    expect(() => validateSpatialWorld(malformed)).toThrow('Invalid physical body profile');
    const wrongRoute = structuredClone(restored);
    for (const route of Object.values(wrongRoute.flightRoutes)) route.body.radius = 0.2;
    expect(() => validateSpatialWorld(wrongRoute)).toThrow('Invalid flight progress');
  });
  it('keeps a tall body in conservative candidates when its feet are far below', () => {
    const world = active(),
      actor = entityGet(world.entities, PLAYER_ID)!,
      other = entityGet(world.entities, NPC_ID)!;
    setSpatialPosition(world, other, { x: 5, y: 0, z: 3 }, 'terrain');
    other.spatial.body = { ...other.spatial.body, id: 'tall-column', height: 32 };
    expect(occupiedBodySweepClear(world, actor, { x: 4, y: 30, z: 3 }, { x: 6, y: 30, z: 3 })).toBe(
      false,
    );
  });
  it('checks restored standing clearance before reviving an inactive body', () => {
    const world = active(),
      actor = entityGet(world.entities, NPC_ID)!;
    setSpatialPosition(world, actor, { x: 20, y: 0, z: 5.5 }, 'terrain');
    actor.actor!.alive = false;
    world.map.spatial.surfaces.find((surface) => surface.id === 'lookout-deck')!.y = 1;
    world.map.spatial.revision++;
    expect(reviveActor(world, NPC_ID).outcome.ok).toBe(false);
  });
  it('uses saved inactive posture instead of a universal corpse shape', () => {
    const world = active(),
      actor = entityGet(world.entities, NPC_ID)!;
    actor.actor!.alive = false;
    actor.spatial.inactiveBody = {
      ...actor.spatial.body,
      height: 1.2,
      eyeHeight: 1,
      earHeight: 1,
      interactionHeight: 1,
    };
    expect(bodyProfile(actor).height).toBe(1.2);
    delete actor.spatial.inactiveBody;
    expect(bodyProfile(actor).height).toBe(actor.spatial.body.height);
  });
  it('moves onto the lookout, gathers its actual resource, and returns below', () => {
    // Match the server's published world through real navigation continuations.
    let world = freezeWorld(active());
    let t = executeCommand(world, {
      id: 'up',
      actorId: PLAYER_ID,
      type: 'move',
      destination: { x: 20, y: 3, z: 5.5, surfaceId: 'lookout-deck' },
    });
    expect(t.outcome.ok).toBe(true);
    world = advance(t.world, 280);
    expect(worldPosition(entityGet(world.entities, PLAYER_ID)!)).toEqual({ x: 20, y: 3, z: 5.5 });
    expect(worldSupport(entityGet(world.entities, PLAYER_ID)!)).toBe('lookout-deck');
    expect(entityGet(world.entities, PLAYER_ID)!.actor!.action).toBeNull();
    const before = quantityOf(world, PLAYER_ID, 'wood');
    t = executeCommand(world, {
      id: 'deck-gather',
      actorId: PLAYER_ID,
      type: 'gather',
      targetId: 'lookout-cache',
    });
    expect(t.outcome.ok).toBe(true);
    world = advance(t.world, entityGet(world.entities, 'lookout-cache')!.resource!.workSeconds + 1);
    expect(quantityOf(world, PLAYER_ID, 'wood')).toBeGreaterThan(before);
    t = executeCommand(world, {
      id: 'down',
      actorId: PLAYER_ID,
      type: 'move',
      destination: { x: 20, y: 0, z: 5.5, surfaceId: 'terrain' },
    });
    expect(t.outcome.ok).toBe(true);
    world = advance(t.world, 350);
    expect(worldPosition(entityGet(world.entities, PLAYER_ID)!)).toEqual({ x: 20, y: 0, z: 5.5 });
    validateSpatialWorld(world);
  });
  it('enforces floor and airborne reach and protects private speech through slabs', () => {
    const world = active(),
      a = entityGet(world.entities, PLAYER_ID)!,
      b = entityGet(world.entities, NPC_ID)!;
    setSpatialPosition(world, a, { x: 20, y: 0, z: 5.5 }, 'terrain');
    setSpatialPosition(world, b, { x: 20, y: 3, z: 5.5 }, 'lookout-deck');
    expect(canReachEntity(world, a, b, 1.6)).toBe(false);
    expect(seesEntity(world, a, b)).toBe(false);
    // The timber deck attenuates rather than blocks sound: ordinary speech carries through it,
    // but its loss makes a whisper that would be detectable in open air inaudible below.
    // docs/architecture.md#hearing-captions-and-perceived-events
    expect(hearsEntity(world, a, b)).toBe(true);
    expect(speechExposure(world, a, b, 'whisper').detail).toBe('undetected');
    const normal = executeCommand(world, {
      id: 'above-normal-speech',
      actorId: b.id,
      type: 'say',
      text: 'Audible words above the floor',
    });
    const event = normal.events.find((event) => event.type === 'speech')!;
    expect(event.audience).toContain(a.id);
    const evidence = normal.world.experience!.awareness[a.id]!.find(
      (entry) => entry.eventId === event.id,
    )!;
    const perceived = projectEventEvidence(event, evidence);
    expect(perceived.speech).toMatchObject({
      intelligibility: 'clear',
      speaker: null,
    });
    expect(perceived.data?.['text']).toBe('Audible words above the floor');
    // Clear words through an opaque floor do not identify this unfamiliar speaker.
    expect(perceived.actorId).toBeUndefined();
    expect(evidence.sourceBody).toBeUndefined();
    expect(
      executeCommand(world, {
        id: 'unseen-voice-strike',
        actorId: a.id,
        type: 'strike',
        targetId: b.id,
        definitionId: 'punch',
      }).outcome.ok,
    ).toBe(false);
    expect(perceived.origin).toBeUndefined();
    expect(perceived.text).not.toContain(b.name);
    const speech = executeCommand(world, {
      id: 'above-speech',
      actorId: b.id,
      type: 'say',
      text: 'Private words above the floor',
      volume: 'whisper',
    });
    expect(speech.events.find((event) => event.type === 'speech')?.audience).not.toContain(a.id);
    expect(speech.events.find((event) => event.type === 'speech')?.origin).toEqual(
      soundOrigin(world, b),
    );
    expect(
      speech.world.experience?.awareness[a.id]?.some((entry) =>
        speech.events.some((event) => event.type === 'speech' && event.id === entry.eventId),
      ) ?? false,
    ).toBe(false);
    const bird = entityGet(world.entities, 'bird-1')!;
    setSpatialPosition(world, bird, { x: 20, y: 6, z: 5.5 }, null);
    expect(canReachEntity(world, a, bird, 1.6)).toBe(false);
  });
  it('rejects wrong-floor commands, missing coordinates and stale geometry without effects', () => {
    const world = active();
    for (const destination of [
      { x: 20, y: 3, z: 5.5, surfaceId: 'terrain' },
      { x: 20, z: 5.5, surfaceId: 'terrain' },
      { x: 20, y: Infinity, z: 5.5, surfaceId: 'lookout-deck' },
    ]) {
      const result = executeCommand(world, {
        id: 'invalid',
        actorId: PLAYER_ID,
        type: 'move',
        destination,
      } as Parameters<typeof executeCommand>[1]);
      expect(result.outcome.ok).toBe(false);
      expect(result.world).toBe(world);
      expect(result.events).toEqual([]);
    }
    expect(replaceSpatialLayout(world, world.map.spatial, 99).outcome.ok).toBe(false);
    const next = structuredClone(world.map.spatial);
    next.surfaces = next.surfaces.filter((s) => s.id !== 'lookout-deck');
    expect(replaceSpatialLayout(world, next, world.map.spatial.revision).outcome.ok).toBe(false);
  });
  it('preserves a mid-ramp route through same-version JSON restoration', () => {
    let world = executeCommand(active(), {
      id: 'restore-up',
      actorId: PLAYER_ID,
      type: 'move',
      destination: { x: 20, y: 3, z: 5.5, surfaceId: 'lookout-deck' },
    }).world;
    for (
      let i = 0;
      i < 250 &&
      !(
        worldPosition(entityGet(world.entities, PLAYER_ID)!).y > 0.1 &&
        worldPosition(entityGet(world.entities, PLAYER_ID)!).y < 2.9
      );
      i++
    )
      world = advance(world, 1);
    expect(worldSupport(entityGet(world.entities, PLAYER_ID)!)).toBe('lookout-ramp');
    const restored = JSON.parse(JSON.stringify(materializeNativeValues(world))) as WorldState;
    validateWorldModules(restored);
    expectCurrentWorldEquivalent(advance(restored, 120), advance(world, 120));
  });
  it('executes native flight and grounded landing without an AI job', () => {
    let world = active();
    departingBird(world);
    world = freezeWorld(world);
    const ids = entityKeys(world.entities);
    world = advance(world, 240);
    expect(worldPosition(entityGet(world.entities, 'bird-1')!).y).toBeGreaterThan(3);
    expect(worldSupport(entityGet(world.entities, 'bird-1')!)).toBeNull();
    const restored = freezeWorld(
      JSON.parse(JSON.stringify(materializeNativeValues(world))) as WorldState,
    );
    expectCurrentWorldEquivalent(advance(world, 20), advance(restored, 20));
    const trip = advanceWorld(world, 650);
    world = trip.world;
    expect(trip.events.some((event) => event.type === 'landed' && event.actorId === 'bird-1')).toBe(
      true,
    );
    expect(entityKeys(world.entities)).toEqual(ids);
    validateSpatialWorld(world);
  });
  it('lands a dead flyer once without duplicating its identity or finite remains', () => {
    let world = active();
    departingBird(world);
    world = structuredClone(advance(world, 240));
    const bird = entityGet(world.entities, 'bird-1')!;
    commitBodyEffects(
      world,
      bird,
      [{ kind: 'health', amount: -100, targetId: bird.id }],
      'fixture',
      [],
    );
    expect(bird.actor!.alive).toBe(false);
    world = advance(world, 80);
    expect(worldSupport(entityGet(world.entities, 'bird-1')!)).not.toBeNull();
    expect(entityGet(world.entities, 'bird-1')!.spatial.flight).toBeUndefined();
    expect(entityGet(world.entities, 'bird-1')!.spatial.fallVelocity).toBeUndefined();
    expect(entityValues(world.entities).filter((e) => e.id === 'bird-1')).toHaveLength(1);
  });
  it('lands a fallen bird on real rock support and keeps the result restorable', () => {
    let world = active();
    const z = world.map.tiles.findIndex((row) => row.includes('rock'));
    const x = world.map.tiles[z]!.indexOf('rock');
    const bird = entityGet(world.entities, 'bird-1')!;
    setSpatialPosition(world, bird, { x, y: 6, z }, null);
    delete bird.spatial.flight;
    bird.spatial.fallVelocity = 0;
    bird.actor!.alive = false;
    world = advance(world, 80);
    expect(worldPosition(entityGet(world.entities, 'bird-1')!).y).toBe(2);
    expect(worldSupport(entityGet(world.entities, 'bird-1')!)).toBe(`terrain-solid:${x}:${z}`);
    validateSpatialWorld(JSON.parse(JSON.stringify(world)) as WorldState);
  });
  it('rejects a saved route whose waypoint silently changes floor', () => {
    const world = executeCommand(active(), {
      id: 'bad-save-route',
      actorId: PLAYER_ID,
      type: 'move',
      destination: { x: 20, y: 3, z: 5.5, surfaceId: 'lookout-deck' },
    }).world;
    const bad = structuredClone(prepareWorldNavigation(world));
    entityGet(bad.entities, PLAYER_ID)!.actor!.action!.path[0]!.y += 3;
    expect(() => validateSpatialWorld(bad)).toThrow('Invalid saved spatial route');
  });
  it('refuses a second airborne physical executor and invalid flight corridors', () => {
    const opening = active();
    const routeId = departingBird(opening).spatial.flight!.routeId;
    const world = advance(opening, 240);
    expect(
      executeCommand(world, {
        id: 'air-rest',
        actorId: 'bird-1',
        type: 'status-effect',
        definitionId: 'wilderness:restorative-rest',
        targetId: 'bird-1',
        operation: 'activate',
      }).outcome.code,
    ).toBe('unsupported-airborne-action');
    const broken = structuredClone(world);
    broken.flightRoutes[routeId]!.points[1]!.position.x += 1;
    expect(() => validateSpatialWorld(broken)).toThrow('vertical');
  });
});
