import type { ApiResult } from './index.js';

/** Recovery establishes the original request's outcome, not a new permission to execute it.
 * For an action, successful admission is distinct from completion of physical work. */
export type RequestRecoveryResult =
  | {
      ok: true;
      scope: string;
      status: 'resolved';
      message: string;
      result: ApiResult;
    }
  | {
      ok: true;
      scope: string;
      status: 'pending' | 'unknown';
      message: string;
    }
  | { ok: false; code: string; message: string };

export type CheckpointRequest =
  | { operation: 'create'; requestId: string; label: string; timeline: string }
  | { operation: 'load'; requestId: string; saveId: string; label: string; timeline: string };

/** The recovery namespace survives a checkpoint's own timeline replacement, but not a
 * different account, session, grant, character or audience. It grants no authority. */
export interface CheckpointContext {
  scope: string;
  recoveryScope: string;
  timeline: string;
  /** The current server admits a live administrative checkpoint load. */
  canLoad: boolean;
  /** A reviewed start for the current scenario can be loaded. */
  canRestart: boolean;
}
