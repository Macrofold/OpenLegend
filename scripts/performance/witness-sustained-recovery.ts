import assert from 'node:assert/strict';
import { readFileSync, readlinkSync } from 'node:fs';
import { readFile, stat } from 'node:fs/promises';
import { join } from 'node:path';
import type { PostgresDatabase } from '../../apps/server/src/postgres.js';
import { hashFile, list, object, text } from './rust-profile/contract.js';

type RecoveryArm = 'on' | 'off' | 'removed';
type Post = (path: string, body: object) => Promise<unknown>;

// Compare explicit builds. Never infer the selected arm from a missing or failed response.
function status(reply: unknown, arm: RecoveryArm) {
  const result = object(reply);
  assert.equal(result.ok, true);
  const current = object(arm === 'removed' ? result.status : result.autosaves);
  if (arm === 'removed') {
    assert(!('autosaves' in result || 'settings' in current));
  } else {
    assert.deepEqual(current.settings, {
      enabled: arm === 'on',
      intervalMinutes: 5,
      retain: 3,
      revision: arm === 'on' ? 0 : 1,
    });
    assert(!current.settingsError);
  }
  return current;
}

/** Verify the fresh paused world before timing. Only the disabled control changes policy. */
export async function prepareRecovery(arm: RecoveryArm, post: Post) {
  const page = object(await post('/api/saves/list', {}));
  assert.deepEqual(page.saves, []);
  const initial = status(page, arm === 'off' ? 'on' : arm);
  assert(!initial.failure && !initial.saving && initial.unavailableSaves === 0);
  if (arm !== 'off') return initial;
  const body = { ...object(initial.settings), enabled: false };
  return status(await post('/api/saves/settings', body), arm);
}

// The pinned collector counts both live leaders and the parent's waited child ticks,
// stabilizing cgroup membership across reaping. Only this experiment expects file workers.
export function checkRecoveryMembers(
  members: { pid: number; parentPid: number }[],
  serverPid: number,
  executable: string,
) {
  assert(members.some(({ pid }) => pid === serverPid));
  for (const { pid, parentPid } of members) {
    if (pid === serverPid) continue;
    assert.equal(parentPid, serverPid);
    assert.equal(readlinkSync('/proc/' + pid + '/exe'), executable);
    const args = readFileSync('/proc/' + pid + '/cmdline', 'utf8').split('\0');
    assert.equal(args[1], 'checkpoint-file');
  }
}

/** After timing, check the final signed catalog and sequence, then hash each published file.
 * Directory timestamps delimit file activity only. They cannot prove restore or rotation. */
export async function recoveryEvidence(
  arm: RecoveryArm,
  catalog: unknown,
  db: PostgresDatabase,
  world: string,
  directory: string,
  start: number,
  end: number,
) {
  const page = object(catalog);
  const final = status(page, arm);
  const sequence = await db.readTransaction(() =>
    db.prepare('SELECT value FROM meta WHERE key=?').get('checkpoint:sequence:' + world),
  );
  const claims = Number(sequence?.['value'] ?? 0);
  const files = [];
  for (const entry of list(page.saves, 'retained points', 3)) {
    const save = object(entry);
    const id = text(save.id, 'point ID', /^[a-f0-9-]{36}$/);
    const root = join(directory, 'runtime', 'saves', id);
    const { birthtimeMs, ctimeMs } = await stat(root);
    const metadata = object(JSON.parse(await readFile(join(root, 'metadata.json'), 'utf8')));
    assert(metadata.id === id && metadata.worldId === world && metadata.kind === 'auto');
    assert.equal(await hashFile(join(root, 'world.jsonl')), metadata.checksum);
    const manifestAt = Date.parse(text(metadata.createdAt, 'manifest time'));
    files.push({
      sequence: save.sequence,
      revision: metadata.revision,
      bytes: metadata.bytes,
      stagedAt: birthtimeMs > 0 && birthtimeMs <= manifestAt ? birthtimeMs : null,
      manifestAt,
      directoryChangedAt: ctimeMs,
      inWindow: manifestAt >= start && manifestAt <= end && ctimeMs <= end,
    });
  }
  const expected = arm === 'on' && end - start === 750_000 ? 2 : 0;
  return {
    final,
    claims,
    files,
    preClaimDeferrals: null,
    filesComplete:
      !final.failure &&
      !final.saving &&
      final.unavailableSaves === 0 &&
      claims === expected &&
      files.length === expected &&
      files.every((file) => file.inWindow),
  };
}
