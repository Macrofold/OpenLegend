import type { ApiResult, GameSaveSummary } from './index.js';

/** Recovery establishes the original request's outcome, not a new permission to execute it.
 * For an action, successful admission is distinct from completion of physical work. */
export type RequestRecoveryResult<Result = ApiResult> =
  | {
      ok: true;
      scope: string;
      status: 'resolved';
      message: string;
      result: Result;
    }
  | {
      ok: true;
      scope: string;
      status: 'pending' | 'unknown';
      message: string;
    }
  | { ok: false; code: string; message: string };

export type CheckpointRequest = { requestId: string; timeline: string } & (
  | { operation: 'create'; label: string; scenario: boolean }
  | { operation: 'load'; saveId: string; keepCurrentModels: boolean }
);

export type CheckpointResult =
  | { ok: true; code: 'saved'; message: string; save: GameSaveSummary & { revision: number } }
  | { ok: true; code: 'loaded'; message: string }
  | { ok: false; code: string; message: string };

/** The recovery namespace survives a checkpoint's own timeline replacement, but not a
 * different account, session, grant, character or audience. It grants no authority. */
export interface RecoveryIdentity {
  recoveryScope: string;
  timeline: string;
}

export interface CheckpointContext extends RecoveryIdentity {
  scope: string;
  /** The current server admits a live administrative checkpoint load. */
  canLoad: boolean;
  /** A reviewed start for the current scenario can be loaded. */
  canRestart: boolean;
}
