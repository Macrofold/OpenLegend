import { mkdir, open, readFile, rename, rm, stat } from 'node:fs/promises';
import { join } from 'node:path';
import { createHash, randomUUID } from 'node:crypto';
import { z } from 'zod';
import { CHECKPOINT_ENCODING, CHECKPOINT_LIMITS } from './checkpoint-format.js';

export interface CheckpointAllowanceDetails {
  allowance: 'recordBytes' | 'totalBytes' | 'records';
  observed: number;
  limit: number;
  acceptedBytes: number;
  acceptedLines: number;
}
/** Safe operational diagnosis contains counters only, never a saved payload. */
export class CheckpointAllowanceError extends Error {
  constructor(readonly details: CheckpointAllowanceDetails) {
    const label = {
      recordBytes: 'single-record byte',
      totalBytes: 'total byte',
      records: 'record-count',
    }[details.allowance];
    super(
      `Checkpoint exceeds its ${label} allowance (${details.observed} > ${details.limit}); previous saves retained.`,
    );
    this.name = 'CheckpointAllowanceError';
  }
}

const metadataSchema = z.object({
  id: z.string().uuid(),
  worldId: z.string().min(1),
  label: z.string().min(1).max(80),
  createdAt: z.string().datetime(),
  simTime: z.number().finite(),
  format: z.string().min(1),
  checksum: z.string().regex(/^[a-f0-9]{64}$/),
  encoding: z.literal(CHECKPOINT_ENCODING),
  kind: z.literal('manual'),
  bytes: z.number().int().positive().max(CHECKPOINT_LIMITS.bytes),
  rows: z.number().int().positive().max(CHECKPOINT_LIMITS.rows),
  revision: z.number().int().nonnegative().optional(),
  // Durable capture order (SL09-B). Wall-clock createdAt is display only.
  sequence: z.number().int().positive().optional(),
});
export type SaveFileMetadata = z.infer<typeof metadataSchema>;

export async function syncDirectory(path: string) {
  const directory = await open(path, 'r');
  try {
    await directory.sync();
  } finally {
    await directory.close();
  }
}

/** Immutable local slots: only complete packages are published into this namespace. */
export class SaveFiles {
  constructor(private readonly directory: string) {}
  private path(id: string) {
    if (!z.string().uuid().safeParse(id).success) throw new Error('Invalid save identifier.');
    return join(this.directory, id);
  }
  async metadata(id: string): Promise<SaveFileMetadata | null> {
    const path = join(this.path(id), 'metadata.json');
    try {
      if ((await stat(path)).size > 16 * 1024)
        throw new Error('Save metadata exceeds its allowance.');
      const metadata = metadataSchema.parse(JSON.parse(await readFile(path, 'utf8')));
      if (metadata.id !== id) throw new Error('Save metadata identity mismatch.');
      return metadata;
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === 'ENOENT') return null;
      throw error;
    }
  }
  async writeStream(
    metadata: Omit<SaveFileMetadata, 'checksum' | 'encoding' | 'bytes' | 'rows'>,
    lines: AsyncIterable<string>,
  ): Promise<void> {
    await mkdir(this.directory, { recursive: true, mode: 0o700 });
    const destination = this.path(metadata.id);
    const staging = join(this.directory, `.pending-${process.pid}-${randomUUID()}`);
    await mkdir(staging, { mode: 0o700 });
    try {
      const file = await open(join(staging, 'world.jsonl'), 'wx', 0o600);
      const hash = createHash('sha256');
      let bytes = 0,
        rows = 0,
        pending = '',
        pendingBytes = 0;
      try {
        for await (const chunk of lines) {
          const size = Buffer.byteLength(chunk);
          const allowance =
            size > CHECKPOINT_LIMITS.rowBytes
              ? {
                  allowance: 'recordBytes' as const,
                  observed: size,
                  limit: CHECKPOINT_LIMITS.rowBytes,
                }
              : bytes + size > CHECKPOINT_LIMITS.bytes
                ? {
                    allowance: 'totalBytes' as const,
                    observed: bytes + size,
                    limit: CHECKPOINT_LIMITS.bytes,
                  }
                : rows + 1 > CHECKPOINT_LIMITS.rows
                  ? {
                      allowance: 'records' as const,
                      observed: rows + 1,
                      limit: CHECKPOINT_LIMITS.rows,
                    }
                  : undefined;
          if (allowance)
            throw new CheckpointAllowanceError({
              ...allowance,
              acceptedBytes: bytes,
              acceptedLines: rows,
            });
          bytes += size;
          rows++;
          hash.update(chunk);
          pending += chunk;
          pendingBytes += size;
          if (pendingBytes >= 256 * 1024) {
            await file.writeFile(pending);
            pending = '';
            pendingBytes = 0;
          }
        }
        if (pending) await file.writeFile(pending);
        await file.sync();
      } finally {
        await file.close();
      }
      const complete = {
        ...metadata,
        encoding: CHECKPOINT_ENCODING,
        checksum: hash.digest('hex'),
        bytes,
        rows,
      };
      metadataSchema.parse(complete);
      const manifest = await open(join(staging, 'metadata.json'), 'wx', 0o600);
      try {
        await manifest.writeFile(JSON.stringify(complete));
        await manifest.sync();
      } finally {
        await manifest.close();
      }
      await syncDirectory(staging);
      // A published destination is nonempty: rename cannot replace it. Staging
      // paths are private and never interpreted as restore points after interruption.
      await rename(staging, destination);
      await syncDirectory(this.directory);
    } catch (error) {
      await rm(staging, { recursive: true, force: true });
      throw error;
    }
  }
}
