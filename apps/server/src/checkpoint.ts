import { ReceivedValueOwnership } from './received-value-ownership.js';
import { auditHistoryEventCount } from './history-writer.js';
import { HISTORY_TABLES } from './history-storage-schema.js';
import { MEMORY_HISTORY_TABLES } from './memory-storage-schema.js';
import { RECORD_NODES } from './world-record-schema.js';
import { WorldRecords } from './world-records.js';
import type { SqlDatabase } from './sql-database.js';
import { SaveFiles, type SaveFileMetadata } from './save-files.js';
import { CHECKPOINT_ENCODING } from './checkpoint-format.js';
import { tableRows } from './record-pages.js';

export const CHECKPOINT_TABLES = [
  ...RECORD_NODES.keys(),
  ...HISTORY_TABLES,
  ...MEMORY_HISTORY_TABLES,
];

/** Stream the prepared opening from one database snapshot into its private release slot. */
export async function writeCheckpoint(
  db: SqlDatabase,
  files: SaveFiles,
  identity: Pick<SaveFileMetadata, 'id' | 'worldId' | 'label' | 'format' | 'kind' | 'sequence'>,
  options: { expectedRevision: number },
) {
  const snapshot = db.readTransaction?.bind(db) ?? db.transaction.bind(db);
  await snapshot(async () => {
    const head = await new WorldRecords(db).head();
    if (!head || head.worldId !== identity.worldId || head.revision !== options.expectedRevision)
      throw new Error('Checkpoint capture revision changed.');
    const settings = await db
      .prepare('SELECT payload FROM world_settings WHERE world_id=?')
      .get(head.worldId);
    if (!settings) throw new Error('Checkpoint world settings missing.');
    const simTime = Number(JSON.parse(String(settings['payload'])).simTime);
    await auditHistoryEventCount(db, head.worldId);
    await new ReceivedValueOwnership(db).validate(head.worldId, 'retained');
    await files.writeStream(
      { ...identity, createdAt: new Date().toISOString(), simTime, revision: head.revision },
      checkpointLines(db, head.worldId, identity.format, head.revision),
    );
  });
}

async function* checkpointLines(
  db: SqlDatabase,
  worldId: string,
  format: string,
  revision: number,
) {
  yield JSON.stringify({
    encoding: CHECKPOINT_ENCODING,
    format,
    worldId,
    revision,
    tables: CHECKPOINT_TABLES,
  }) + '\n';
  const started = performance.now();
  for (const table of CHECKPOINT_TABLES) {
    if (performance.now() - started > 120_000)
      throw new Error('Checkpoint capture exceeded two minutes; previous saves retained.');
    yield JSON.stringify({ table }) + '\n';
    for await (const row of tableRows(db, table, worldId, 'retained')) {
      if (performance.now() - started > 120_000)
        throw new Error('Checkpoint capture exceeded two minutes; previous saves retained.');
      yield JSON.stringify({ table, row }) + '\n';
    }
  }
}
