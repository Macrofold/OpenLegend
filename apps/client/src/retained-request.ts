import type { CheckpointRequest, RecoveryIdentity } from '@open-legend/protocol';
import {
  pendingRequest,
  rememberPendingRequest,
  forgetPendingRequest,
  prunePendingRequests,
} from './pending-requests';
import { workspaceStoragePrefix } from './lab-location';

export type RetainedRequest<T> =
  | { status: 'empty' }
  | { status: 'pending'; request: T }
  | { status: 'unavailable' };

/** A page-lifetime intention, never an executable retry queue or proof of success. */
export function readRetainedRequest<T>(key: string | undefined): RetainedRequest<T> {
  if (!key) return { status: 'unavailable' };
  const request = pendingRequest<T>(key);
  return request ? { status: 'pending', request } : { status: 'empty' };
}

export function retainRequest<T extends { requestId: string }>(
  key: string | undefined,
  request: T,
): void {
  if (!key) throw new Error('Reconnect before sending. Nothing was sent.');
  rememberPendingRequest(key, request);
}

export function releaseRequest(key: string | undefined, requestId: string): void {
  if (!key) return;
  const request = pendingRequest<{ requestId: string }>(key);
  if (request?.requestId === requestId) forgetPendingRequest(key, request);
}

/** One retained checkpoint operation for the native account/session/grant/character scope. */
const checkpointPrefix = `${workspaceStoragePrefix}checkpoint-request:`;
const assetSelectionPrefix = 'open-legend:asset-selection:';
export const checkpointRequestKey = (scope: string) => checkpointPrefix + scope;
export const assetSelectionRequestKey = (scope: string) => assetSelectionPrefix + scope;

/** Checkpoint and artwork receipts have a separate lifetime from same-owner commands. */
export function pruneAccessRequests(keepCommands: boolean, recovery?: RecoveryIdentity): void {
  const checkpoint = recovery && checkpointRequestKey(recovery.recoveryScope);
  const pending = pendingRequest<CheckpointRequest>(checkpoint);
  // A Load result belongs to the replaced timeline. A file alone cannot
  // prove which timeline requested Create after a replacement.
  const keepPoint = pending?.operation === 'load' || pending?.timeline === recovery?.timeline;
  const assets = recovery && assetSelectionRequestKey(recovery.recoveryScope);
  prunePendingRequests(
    (key) =>
      (key === checkpoint && keepPoint) ||
      key === assets ||
      (keepCommands && !key.startsWith(checkpointPrefix) && !key.startsWith(assetSelectionPrefix)),
  );
}
