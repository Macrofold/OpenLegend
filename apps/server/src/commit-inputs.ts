import type { HistoryProjection } from './history-preparation.js';
import type { PreparedMemorySources } from './memory-writer.js';
import type { RecordChanges } from './world-records.js';

/** One immutable accepted save cut, prepared by its semantic owner. This is a
 * transport input to the existing writer, never a second writable world.
 * docs/projects/native-simulation-core-tech-design.md#62-direct-changed-record-saving */
export interface CommitInputs {
  readonly worldId: string;
  readonly initial: boolean;
  readonly changes: RecordChanges;
  readonly history: HistoryProjection;
  readonly sources: PreparedMemorySources;
  readonly hotEventIds: readonly string[];
}
