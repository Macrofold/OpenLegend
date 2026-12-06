import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { lstat, readFile, realpath } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { z } from 'zod';
import type { PostgresDatabase } from '../../apps/server/src/postgres.js';
import { entityGet } from '../../packages/domain/src/entity-collection.js';
import { bodyProfile, supportedPosition } from '../../packages/domain/src/spatial-state.js';
import type { WorldState } from '../../packages/domain/src/types.js';
import { validateModuleManifest } from '../../packages/domain/src/world-modules.js';
import { baseFittedShieldBinding } from '../../packages/domain/src/worlds/base/shield-family.js';
import { NPC_ID } from '../../packages/domain/src/worlds/base/world.js';
import { hashFile, sha256 } from './rust-profile/contract.js';
import type { SustainedCombat } from './witness-sustained-client-contract.js';

export type CombatArm = 'coarse' | 'fitted';
export const combatWindowSeconds = 8;

const fitReceipt = z.object({
  bodyProfile: z.string().min(1),
  sha256: z.string().regex(sha256),
  path: z.string(),
  guardAttachment: z.boolean().optional(),
});

/** Bind one exact external fit before the world is exported. Both arms verify
 * the same file and receipt, while only the fitted arm installs the profile.
 */
export async function prepareSustainedCombat(
  world: WorldState,
  arm: CombatArm,
  receiptPath: string,
  receiptSha256: string,
) {
  const target = entityGet(world.entities, NPC_ID);
  const position = target && supportedPosition(target);
  assert(
    target?.actor && target.appearance && position,
    'The Main opening needs its supported Ada.',
  );
  assert(!world.moduleManifest.combatFits?.length, 'The unmodified opening already installs fits.');
  const receipt = await realpath(receiptPath);
  const file = await lstat(receipt);
  assert(file.isFile() && file.size <= 512 * 1024, 'Use the exact packaged fit receipt.');
  const bytes = await readFile(receipt);
  assert.equal(
    createHash('sha256').update(bytes).digest('hex'),
    receiptSha256,
    'Receipt digest changed.',
  );
  const parsed = z
    .object({ art: z.object({ combatFits: z.record(z.string(), fitReceipt) }) })
    .parse(JSON.parse(bytes.toString('utf8')));
  const selected = parsed.art.combatFits[target.appearance];
  assert(
    selected && selected.bodyProfile === bodyProfile(target).id,
    'The receipt needs Ada’s fitted body.',
  );
  const path = `combat-fits/${selected.sha256}.json`;
  assert.equal(selected.path, path, 'The receipt must select its digest-named fit.');
  const canonical = join(dirname(receipt), path);
  assert.equal(await realpath(canonical), canonical, 'Use the matching regular fit file.');
  const fit = await lstat(canonical);
  assert(fit.isFile() && fit.size <= 8 * 1024 ** 2, 'The selected fit file is unavailable.');
  assert.equal(await hashFile(canonical), selected.sha256, 'Packaged fit bytes changed.');
  if (arm === 'fitted') {
    world.moduleManifest.combatFits = [
      {
        appearance: target.appearance,
        bodyProfile: selected.bodyProfile,
        assetPath: path,
        sha256: selected.sha256,
        ...(selected.guardAttachment ? { guard: baseFittedShieldBinding(world) } : {}),
      },
    ];
    validateModuleManifest(world.moduleManifest);
  }
  const workload: SustainedCombat = {
    appearance: target.appearance,
    position,
    point: { x: position.x - 0.0308, y: position.y + 1.6838, z: position.z + 0.0302 },
    offsetsMs: [1_000, 4_000],
  };
  return {
    arm,
    targetId: target.id,
    fitDirectory: arm === 'fitted' ? dirname(canonical) : undefined,
    selectedFitSha256: selected.sha256,
    receiptSha256,
    workload,
  };
}

/** After timing, read only terminal events that reference this case's admitted
 * aim actions. The caller owns the disposable database and its connection.
 */
export async function savedCombatTerminals(
  db: PostgresDatabase,
  worldId: string,
  attackerId: string,
  aimIds: readonly string[],
) {
  if (!aimIds.length) return [];
  return db
    .prepare(
      `SELECT id, (payload::jsonb->>'at')::double precision AS "gameAt",
            payload::jsonb #>> '{data,actionId}' AS "aimId",
            payload::jsonb #>> '{data,result}' AS "result",
            payload::jsonb #>> '{data,interceptionId}' AS "interceptor",
            (payload::jsonb #>> '{data,damage}')::double precision AS "damage",
            (payload::jsonb #>> '{data,incomingX}')::double precision AS "incomingX",
            (payload::jsonb #>> '{data,incomingY}')::double precision AS "incomingY",
            (payload::jsonb #>> '{data,incomingZ}')::double precision AS "incomingZ",
            payload::jsonb #>> '{data,combatFit}' AS "fitSha256",
            payload::jsonb #>> '{data,contactRegion}' AS "region"
       FROM history_events
       WHERE world_id=? AND data_references && ?::text[]
         AND payload::jsonb->>'type'='projectile-ended'
         AND payload::jsonb #>> '{data,sourceId}'=?
         AND payload::jsonb #>> '{data,actionId}'=ANY(?::text[])
       ORDER BY position LIMIT ?`,
    )
    .all(worldId, aimIds, attackerId, aimIds, aimIds.length + 1);
}
