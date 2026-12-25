import { entityGet, entitySet, entityValues } from './entity-collection.js';
import { retirePerceptionLife } from './perception-evidence.js';
import { equippedItems } from './equipment.js';
import { canStand, distance3D, surfaceHeight, type SurfacePoint } from '@open-legend/spatial';
import { bodyPolicy, bodyNarration } from './body-policy.js';
import { resetNourishmentForLife } from './nourishment.js';
import { validNameTemplate } from '@open-legend/language';
import { nextEntityId, nextRandom } from './data.js';
import { seedAgency, cancelPlan, discardSuspended } from './agency.js';
import { recordSemanticChange } from './dependencies.js';
import { rootMembershipChanged, worldRootEntities } from './entity-index.js';
import { emit, outcome } from './events.js';
import { directChildIds, itemFor, moveLot, setItemQuantity, unequipLot } from './objects.js';
import { releaseInvocationResources, availableItemQuantity } from './resource-claims.js';
import {
  setSpatialPosition,
  spatialMap,
  supportedPosition,
  worldPosition,
} from './spatial-state.js';
import { attributeDefinition, attributeRange, setAttribute } from './world-modules.js';
import { reconcileBody } from './living.js';
import { setBodyHealth } from './body-state.js';
import { canReachEntity, nearbyLivingEntities } from './spatial.js';
import { activelyParticipates } from './participation-state.js';
import { forgetProjectileBodyEncounters } from './ranged.js';
import { hasRecordFields, isSafeRecordId } from './records.js';
import { selectedObservationRules } from './world-composition.js';
import type { Entity, Outcome, WorldEvent, WorldState } from './types.js';

export interface DeathScar {
  id: string;
  name: string;
  description: string;
  movementFactor: number;
  outgoingInjuryFactor: number;
  incomingInjuryFactor: number;
}
/** Optional installed world law; the engine supplies custody and replacement-body execution. */
export interface ReincarnationPolicy {
  implementation: 'rest-replacement';
  qualifyingController: 'player';
  corpseKind: Entity['kind'];
  restKind: Entity['kind'];
  radius: number;
  retainedTypeFraction: number;
  spawnOffset: number;
  placement: {
    samples: number;
    neighborMargin: number;
    occupantClearance: number;
    threatReachMargin: number;
  };
  /** Every new life starts these full. */
  fillAttributes: string[];
  /** Every new life starts these as a new person does. */
  resetAttributes: string[];
  /** An empty authored list disables death scars and their random selection. */
  scars: DeathScar[];
  /** Required for configured scars; a scar-free world needs no treatment dependencies. */
  treatment: { materialId: string; quantity: number; workSeconds: number; reach: number } | null;
  arrivalText: string;
  arrivalNarration: string;
  continueLabel: string;
  continueUnavailableText: string;
  noUsableRestText: string;
  deathText: string;
  downedText: string;
  giveUpLabel: string;
  giveUpText: string;
  retainedLabel: string;
  lostLabel: string;
  treatmentLabel: string;
  treatmentText: string;
  treatmentStartClause: string;
  treatmentInterruptedText: string;
}
export interface PendingDeath {
  at: number;
  position: import('./types.js').Position;
  corpseId: string;
  retained: Array<{ name: string; quantity: number }>;
  left: Array<{ name: string; quantity: number }>;
}
export function reincarnationPolicy(world: WorldState): ReincarnationPolicy | null {
  return bodyPolicy(world)?.reincarnation ?? null;
}
export function replacementRest(world: WorldState, entity: Entity): boolean {
  const policy = reincarnationPolicy(world);
  return !!policy && entity.kind === policy.restKind;
}
export { scarFactor } from './scar-effects.js';

/** Called only by the body owner after a real player death. Each lot is visited once;
 * quantities never become individual lottery entries. Bags count independently of contents.
 * docs/worlds/base/lifecycle-and-protection.md#accepted-player-danger-and-death-revision */
export function separateDeadLife(world: WorldState, entity: Entity, events: WorldEvent[]): void {
  const policy = reincarnationPolicy(world),
    actor = entity.actor!;
  if (!policy || actor.controller !== policy.qualifyingController || actor.pendingDeath) return;
  if (actor.action) releaseInvocationResources(world, actor.action.id);
  cancelPlan(world, actor, entity.id);
  discardSuspended(world, actor, entity.id);
  actor.action = null;
  for (const item of equippedItems(world, entity.id)) unequipLot(world, entity.id, item.id);
  delete actor.combatReadyAt;
  delete actor.evasionReadyAt;
  const corpseId = nextEntityId(world, 'body');
  const body = actor.body!;
  const corpse: Entity = {
    id: corpseId,
    name: entity.name,
    nameForm: entity.nameForm,
    kind: policy.corpseKind,
    appearance: entity.appearance,
    spatial: { ...entity.spatial },
    placement: entity.placement && { ...entity.placement },
    actor: {
      controller: 'native',
      species: actor.species,
      capabilities: {
        cognition: false,
        memory: false,
        innerWorld: false,
        speech: false,
        language: false,
      },
      body: {
        ...body,
        conditions: { ...body.conditions },
        susceptibility: { ...body.susceptibility },
        harvestYield: [],
      },
      health: 0,
      alive: false,
      incapacitated: false,
      bornAt: actor.bornAt,
      physicalLife: actor.physicalLife ?? 0,
      action: null,
      planGeneration: 0,
      agency: seedAgency(),
    },
    remains: { ...entity.remains!, sourceId: entity.id, yields: [] },
  };
  delete corpse.spatial.flight;
  delete corpse.spatial.localPose;
  delete corpse.spatial.localAvoidanceReadyAt;
  entitySet(world.entities, corpseId, corpse);
  const appearances = world.appearanceRecipes;
  const appearance = appearances?.[entity.id];
  if (appearances && appearance && appearance.physicalLife === (actor.physicalLife ?? 0))
    appearances[corpseId] = { ...appearance };
  rootMembershipChanged(world, corpseId);
  // Snapshot the existing indexed custody tree before moving anything. Deepest first lets
  // a retained child leave a lost bag without exceeding another bag's capacity or depth.
  const lots: Array<{ id: string; parent: string; type: string }> = [];
  const pending = [entity.id];
  while (pending.length) {
    const parent = pending.pop()!;
    for (const id of directChildIds(world, parent)) {
      const item = itemFor(world, id)!;
      lots.push({ id, parent, type: item.definitionId });
      if (entityGet(world.entities, id)?.container) pending.push(id);
    }
  }
  const types = [...new Set(lots.map((lot) => lot.type))].sort();
  const retained = new Set<string>();
  for (let i = 0; i < Math.floor(types.length * policy.retainedTypeFraction); i++) {
    const chosen = i + Math.floor(nextRandom(world) * (types.length - i));
    [types[i], types[chosen]] = [types[chosen]!, types[i]!];
    retained.add(types[i]!);
  }
  const totals = new Map<string, number>();
  for (const lot of lots)
    totals.set(lot.type, (totals.get(lot.type) ?? 0) + itemFor(world, lot.id)!.quantity);
  const summary = (keep: boolean) =>
    [...totals]
      .filter(([id]) => retained.has(id) === keep)
      .map(([id, quantity]) => ({ name: world.itemDefinitions[id]!.name, quantity }));
  const decisions = new Map(lots.map((lot) => [lot.id, retained.has(lot.type)]));
  for (let i = lots.length - 1; i >= 0; i--) {
    const lot = lots[i]!;
    const keep = decisions.get(lot.id)!;
    if (lot.parent === entity.id ? !keep : decisions.get(lot.parent) !== keep)
      moveLot(
        world,
        lot.id,
        keep ? entity.id : corpseId,
        itemFor(world, lot.id)!.quantity,
        'death',
        false,
      );
  }
  const scar = policy.scars.length
    ? policy.scars[Math.floor(nextRandom(world) * policy.scars.length)]
    : undefined;
  if (scar) {
    const scars = (actor.scars ??= {});
    if (!Number.isSafeInteger((scars[scar.id] ?? 0) + 1)) throw new Error('Scar count exhausted.');
    scars[scar.id] = (scars[scar.id] ?? 0) + 1;
  }
  actor.pendingDeath = {
    at: world.simTime,
    position: { ...worldPosition(entity) },
    corpseId,
    retained: summary(true),
    left: summary(false),
  };
  delete entity.remains;
  rootMembershipChanged(world, entity.id);
  emit(
    world,
    events,
    selectedObservationRules(world).body.playerDeathEvent,
    policy.deathText,
    entity,
    undefined,
    {
      corpseId,
      ...(scar ? { scarId: scar.id } : {}),
      retainedTypes: retained.size,
      lostTypes: types.length - retained.size,
    },
    'private',
  );
}

/** Resolve physical custody, not observer recognition. A captured old body must
 * follow death's exact corpse link, never a replacement life on the same person. */
export function physicalBodyForLife(
  world: WorldState,
  entity: Entity,
  life: number,
): Entity | undefined {
  if (!entity.actor || (entity.actor.physicalLife ?? 0) !== life) return undefined;
  const corpseId = entity.actor.pendingDeath?.corpseId;
  return corpseId ? entityGet(world.entities, corpseId) : entity;
}

function spawnCandidates(
  world: WorldState,
  entity: Entity,
  rest: Entity,
  exclusionDistance: number,
): SurfacePoint[] {
  const policy = reincarnationPolicy(world)!,
    support = supportedPosition(rest);
  if (!support) return [];
  const map = spatialMap(world),
    surface = map.spatial.surfaces.find((s) => s.id === support.surfaceId);
  if (!surface) return [];
  // An authored search allowance cannot hide a body whose actual exclusion reaches
  // a sampled point. The request computes this bound once from current living roots.
  const neighborRange =
    policy.spawnOffset + Math.max(policy.placement.neighborMargin, exclusionDistance);
  const nearby = nearbyLivingEntities(world, support, neighborRange).filter(
    (other) =>
      other.id !== entity.id &&
      other.actor?.alive &&
      activelyParticipates(other) &&
      distance3D(worldPosition(other), support) <= neighborRange,
  );
  return Array.from({ length: policy.placement.samples }, (_, i) => {
    const angle = (i * Math.PI * 2) / policy.placement.samples;
    const x = support.x + Math.cos(angle) * policy.spawnOffset,
      z = support.z + Math.sin(angle) * policy.spawnOffset;
    return { ...support, x, z, y: surfaceHeight(surface, x, z) };
  }).filter(
    (point) =>
      // Return creates a living body; the still-dead actor's inactive posture cannot
      // establish clearance for the taller shape that will occupy this point.
      canStand(map, point, entity.spatial.body) &&
      !nearby.some(
        (other) =>
          distance3D(worldPosition(other), point) <
          (other.threat
            ? other.threat.policy.attackRange + policy.placement.threatReachMargin
            : policy.placement.occupantClearance),
      ),
  );
}
/** Player intention commits a new physical life; reconnect alone never resurrects a body. */
export function respawnPlayer(world: WorldState, entity: Entity, events: WorldEvent[]): Outcome {
  const policy = reincarnationPolicy(world),
    actor = entity.actor!,
    death = actor.pendingDeath;
  if (!policy || !death || actor.alive || actor.controller !== policy.qualifyingController)
    return outcome(
      false,
      'respawn-unavailable',
      policy?.continueUnavailableText ?? 'There is no lost life to continue.',
    );
  if (actor.participation?.phase !== undefined && actor.participation.phase !== 'active')
    return outcome(false, 'inactive', 'Return to the world before continuing.');
  const roots = worldRootEntities(world, true);
  const exclusionDistance = roots.reduce(
    (maximum, other) =>
      other.id !== entity.id && other.actor?.alive && activelyParticipates(other) && other.threat
        ? Math.max(maximum, other.threat.policy.attackRange + policy.placement.threatReachMargin)
        : maximum,
    policy.placement.occupantClearance,
  );
  const rests = roots
    .filter((rest) => replacementRest(world, rest))
    .map((rest) => ({ rest, distance: distance3D(death.position, worldPosition(rest)) }))
    .sort((a, b) => a.distance - b.distance || a.rest.id.localeCompare(b.rest.id));
  // Rare replacement-body work, not a tick scan. Test nearest candidates lazily once no
  // in-range rest is usable; a larger world does not build every camp's spawn geometry.
  let choices = rests
    .filter((entry) => entry.distance <= policy.radius)
    .map((entry) => ({
      ...entry,
      points: spawnCandidates(world, entity, entry.rest, exclusionDistance),
    }))
    .filter((entry) => entry.points.length);
  if (!choices.length) {
    for (const entry of rests) {
      const points = spawnCandidates(world, entity, entry.rest, exclusionDistance);
      if (points.length) {
        choices = [{ ...entry, points }];
        break;
      }
    }
  }
  if (!choices.length) return outcome(false, 'respawn-unavailable', policy.noUsableRestText);
  if (!Number.isSafeInteger((actor.physicalLife ?? 0) + 1))
    throw new Error('Physical life exhausted.');
  const choice =
    choices[choices.length === 1 ? 0 : Math.floor(nextRandom(world) * choices.length)]!;
  const point = choice.points[Math.floor(nextRandom(world) * choice.points.length)]!;
  forgetProjectileBodyEncounters(world, entity.id, actor.physicalLife ?? 0);
  retirePerceptionLife(world, entity.id);
  actor.physicalLife = (actor.physicalLife ?? 0) + 1;
  const appearance = world.appearanceRecipes?.[entity.id];
  if (appearance) appearance.physicalLife = actor.physicalLife;
  actor.alive = true;
  actor.incapacitated = false;
  resetNourishmentForLife(actor, bodyPolicy(world)?.nourishmentProfiles);
  actor.body!.conditions = { burning: 0 };
  setBodyHealth(world, actor, actor.body!.maxHealth);
  actor.action = null;
  delete actor.combatReadyAt;
  delete actor.evasionReadyAt;
  delete actor.pendingDeath;
  delete entity.spatial.flight;
  delete entity.spatial.fallVelocity;
  delete entity.spatial.localPose;
  delete entity.spatial.localAvoidanceReadyAt;
  setSpatialPosition(world, entity, point, point.surfaceId);
  for (const id of [...policy.fillAttributes, ...policy.resetAttributes]) {
    const definition = attributeDefinition(world, id)!;
    if (definition.schema.kind === 'number') {
      const value = policy.fillAttributes.includes(id)
        ? attributeRange(actor, definition, world).max
        : definition.schema.initial;
      setAttribute(world, entity, definition, value, events, 'now', {
        cause: 'respawn',
      });
    }
  }
  reconcileBody(world, entity, events, 'respawn');
  rootMembershipChanged(world, entity.id);
  recordSemanticChange(world, { kind: 'state', entityId: entity.id, field: 'body' });
  emit(
    world,
    events,
    'respawn',
    bodyNarration(policy.arrivalNarration, entity),
    entity,
    undefined,
    { significant: true },
  );
  return outcome(true, 'respawned', policy.arrivalText);
}

export function scarTreatmentProblem(
  world: WorldState,
  actor: Entity,
  scarId: string,
  restId: string,
): string | null {
  const policy = reincarnationPolicy(world),
    treatment = policy?.treatment,
    rest = entityGet(world.entities, restId);
  if (
    !policy ||
    !treatment ||
    !actor.actor?.scars?.[scarId] ||
    !policy.scars.some((scar) => scar.id === scarId)
  )
    return 'That scar no longer needs treatment.';
  if (
    !rest ||
    !replacementRest(world, rest) ||
    !canReachEntity(world, actor, rest, treatment.reach)
  )
    return 'Stay beside a rest spot to treat this scar.';
  if (
    ![...directChildIds(world, actor.id)].some((id) => {
      const item = itemFor(world, id)!;
      return (
        item.definitionId === treatment.materialId &&
        availableItemQuantity(world, id) >= treatment.quantity
      );
    })
  )
    return `Treatment needs ${treatment.quantity} ${world.itemDefinitions[treatment.materialId]?.name ?? 'material'} in your carried inventory.`;
  return null;
}
export function completeScarTreatment(
  world: WorldState,
  actor: Entity,
  scarId: string,
  restId: string,
  events: WorldEvent[],
): Outcome {
  const problem = scarTreatmentProblem(world, actor, scarId, restId);
  if (problem) return outcome(false, 'treatment-unavailable', problem);
  const policy = reincarnationPolicy(world)!;
  const treatment = policy.treatment!;
  const id = [...directChildIds(world, actor.id)].find((id) => {
    const item = itemFor(world, id)!;
    return (
      item.definitionId === treatment.materialId &&
      availableItemQuantity(world, id) >= treatment.quantity
    );
  })!;
  setItemQuantity(world, id, itemFor(world, id)!.quantity - treatment.quantity, 'scar-treatment');
  const scars = actor.actor!.scars!;
  if (--scars[scarId]! === 0) delete scars[scarId];
  reconcileBody(world, actor, events, 'scar-treatment');
  emit(world, events, 'scar-treated', policy.treatmentText, actor, undefined, { scarId });
  return outcome(true, 'completed', policy.treatmentText);
}

export function validateReincarnationPolicy(policy: ReincarnationPolicy | null): void {
  if (policy === null) return;
  if (
    !hasRecordFields(policy, [
      'implementation',
      'qualifyingController',
      'corpseKind',
      'restKind',
      'radius',
      'retainedTypeFraction',
      'spawnOffset',
      'placement',
      'fillAttributes',
      'resetAttributes',
      'scars',
      'treatment',
      'arrivalText',
      'arrivalNarration',
      'continueLabel',
      'continueUnavailableText',
      'noUsableRestText',
      'deathText',
      'downedText',
      'giveUpLabel',
      'giveUpText',
      'retainedLabel',
      'lostLabel',
      'treatmentLabel',
      'treatmentText',
      'treatmentStartClause',
      'treatmentInterruptedText',
    ]) ||
    !hasRecordFields(policy.placement, [
      'samples',
      'neighborMargin',
      'occupantClearance',
      'threatReachMargin',
    ]) ||
    !Array.isArray(policy.scars)
  )
    throw new Error('Invalid installed reincarnation policy.');
  const treatment = policy.treatment;
  if (
    policy.implementation !== 'rest-replacement' ||
    policy.qualifyingController !== 'player' ||
    !isSafeRecordId(policy.corpseKind) ||
    !['campfire', 'resource', 'item-pile'].includes(policy.restKind) ||
    !Number.isFinite(policy.retainedTypeFraction) ||
    policy.retainedTypeFraction < 0 ||
    policy.retainedTypeFraction > 1 ||
    ![policy.radius, policy.spawnOffset].every((value) => Number.isFinite(value) && value > 0) ||
    !policy.placement ||
    !Number.isSafeInteger(policy.placement.samples) ||
    policy.placement.samples < 1 ||
    policy.placement.samples > 64 ||
    ![
      policy.placement.neighborMargin,
      policy.placement.occupantClearance,
      policy.placement.threatReachMargin,
    ].every((value) => Number.isFinite(value) && value >= 0) ||
    (treatment === null
      ? policy.scars.length > 0
      : !treatment ||
        ![treatment.workSeconds, treatment.reach].every(
          (value) => Number.isFinite(value) && value > 0,
        ) ||
        !Number.isSafeInteger(treatment.quantity) ||
        treatment.quantity <= 0 ||
        !isSafeRecordId(treatment.materialId)) ||
    policy.scars.length > 16 ||
    new Set(policy.scars.map((scar) => scar.id)).size !== policy.scars.length ||
    policy.scars.some(
      (scar) =>
        !isSafeRecordId(scar.id) ||
        !scar.name ||
        !scar.description ||
        ![scar.movementFactor, scar.outgoingInjuryFactor, scar.incomingInjuryFactor].every(
          (factor) => Number.isFinite(factor) && factor > 0 && factor <= 4,
        ),
    ) ||
    ![
      policy.arrivalText,
      policy.arrivalNarration,
      policy.continueLabel,
      policy.continueUnavailableText,
      policy.noUsableRestText,
      policy.deathText,
      policy.downedText,
      policy.giveUpLabel,
      policy.giveUpText,
      policy.retainedLabel,
      policy.lostLabel,
      ...(treatment
        ? [
            policy.treatmentLabel,
            policy.treatmentText,
            policy.treatmentStartClause,
            policy.treatmentInterruptedText,
          ]
        : []),
    ].every((text) => typeof text === 'string' && text.trim().length > 0 && text.length <= 1024) ||
    !validNameTemplate(policy.arrivalNarration, ['subject'])
  )
    throw new Error('Invalid installed reincarnation policy.');
}
export function validateReincarnation(world: WorldState): void {
  const policy = reincarnationPolicy(world);
  for (const entity of entityValues(world.entities)) {
    const actor = entity.actor;
    if (!actor) continue;
    if (
      actor.physicalLife !== undefined &&
      (!Number.isSafeInteger(actor.physicalLife) || actor.physicalLife < 0)
    )
      throw new Error('Invalid physical life.');
    if (
      actor.scars &&
      (!policy ||
        Object.entries(actor.scars).some(
          ([id, count]) =>
            !policy.scars.some((scar) => scar.id === id) ||
            !Number.isSafeInteger(count) ||
            count <= 0,
        ))
    )
      throw new Error('Invalid saved scars.');
    const death = actor.pendingDeath;
    if (
      death &&
      (!policy ||
        actor.controller !== policy.qualifyingController ||
        actor.alive ||
        actor.action ||
        entity.remains ||
        !Number.isFinite(death.at) ||
        death.at < 0 ||
        death.at > world.simTime ||
        ![death.position.x, death.position.y, death.position.z].every(Number.isFinite) ||
        ![death.retained, death.left].every(
          (items) =>
            Array.isArray(items) &&
            items.every(
              (item) =>
                typeof item.name === 'string' &&
                item.name.length > 0 &&
                item.name.length <= 256 &&
                Number.isSafeInteger(item.quantity) &&
                item.quantity > 0,
            ),
        ) ||
        entityGet(world.entities, death.corpseId)?.remains?.sourceId !== entity.id)
    )
      throw new Error('Invalid pending player death.');
  }
}
