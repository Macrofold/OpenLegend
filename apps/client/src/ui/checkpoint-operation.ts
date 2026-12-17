import { useState } from 'react';
import type {
  CheckpointRequest,
  CheckpointResult,
  GameSaveSummary,
  OperationsView,
  RecoveryIdentity,
  RequestRecoveryResult,
} from '@open-legend/protocol';
import { AccessError, AccessScopeChangedError, post, postPrivateRead } from '../api';
import { pendingRequest } from '../pending-requests';
import { privateStateAccess, usePrivateState } from '../private-state';
import { checkpointRequestKey, retainRequest, releaseRequest } from '../retained-request';
import { useAutomaticReconciliation } from './use-automatic-reconciliation';

type Access = RecoveryIdentity & { worldId: string; scope: string; canLoad: boolean };
type Phase = 'sending' | 'waiting' | 'unknown' | 'unresolved';
type Outcome = { message: string; saved?: GameSaveSummary; id?: string };
export type CheckpointOperation = NonNullable<ReturnType<typeof useCheckpointOperation>>;

type CheckpointDraft = {
  label: string;
  scenario: boolean;
  bundleId: string;
  source: 'opening' | 'game';
  prepareId?: string;
};
const emptyDraft: CheckpointDraft = { label: '', scenario: false, bundleId: '', source: 'opening' };

// Only the panel needs to render while the operator types.
export function useCheckpointDraft(key: string) {
  return usePrivateState(key, emptyDraft);
}

/** Owned by the signed workspace. Panel closure or stream replacement must
 * never dispatch another mutation or lose observation of a pending Load. */
export function useCheckpointOperation(
  access: Access | undefined,
  refreshAccess: (signal: AbortSignal) => Promise<OperationsView | undefined>,
  reconnect?: () => void,
) {
  const key = access && checkpointRequestKey(access.recoveryScope);
  const draftKey = JSON.stringify([key, access?.timeline]);
  const [outcome, setOutcome] = usePrivateState<Outcome>('checkpoint-outcome:' + draftKey, {
    message: '',
  });
  const [progress, setProgress] = useState<{ id: string; phase: Phase }>();
  const pending = pendingRequest<CheckpointRequest>(key);
  const phase = pending && progress?.id === pending.requestId ? progress.phase : 'waiting';
  const sending = phase === 'sending' && pending?.timeline === access?.timeline;
  const owns = (request: CheckpointRequest) => pendingRequest(key) === request;

  function finish(request: CheckpointRequest, message: string, saved?: GameSaveSummary) {
    if (!owns(request)) return;
    releaseRequest(key, request.requestId);
    setProgress(undefined);
    setOutcome((previous) => ({ id: request.requestId, message, saved: saved ?? previous.saved }));
    if (request.operation === 'create' && saved) {
      const memory = privateStateAccess();
      const draft = memory.read(draftKey, emptyDraft);
      if (draft.label.trim() === request.label && draft.scenario === request.scenario)
        memory.write(draftKey, { ...draft, label: '' });
    }
  }

  function settle(request: CheckpointRequest, result: CheckpointResult) {
    if (!owns(request) || typeof result?.ok !== 'boolean' || typeof result.message !== 'string')
      return;
    if (!result.ok) {
      if (['request', 'idempotency-conflict', 'loading', 'deferred'].includes(result.code))
        finish(request, result.message);
    } else if (request.operation === 'create' && result.code === 'saved') {
      const save = result.save;
      if (
        save?.id === request.requestId &&
        save.label === request.label &&
        save.kind === (request.scenario ? 'scenario' : 'manual') &&
        Number.isSafeInteger(save.revision) &&
        Number.isFinite(save.simTime) &&
        save.createdAt
      )
        finish(request, result.message, save);
    } else if (request.operation === 'load' && result.code === 'loaded') {
      finish(request, result.message);
      if (request.timeline === access?.timeline) reconnect?.();
    }
  }

  async function submit(request: CheckpointRequest) {
    if (!access || !key || pendingRequest(key) || request.timeline !== access.timeline) return;
    retainRequest(key, request);
    setProgress({ id: request.requestId, phase: 'sending' });
    setOutcome((previous) => ({ ...previous, message: '' }));
    try {
      const result =
        request.operation === 'create'
          ? await post<CheckpointResult>('/api/saves/create', {
              id: request.requestId,
              label: request.label,
              scenario: request.scenario,
            })
          : await post<CheckpointResult>('/api/saves/load', {
              id: request.saveId,
              requestId: request.requestId,
              keepCurrentModels: request.keepCurrentModels,
            });
      settle(request, result);
    } catch {
      // An interrupted or unreadable reply proves neither refusal nor success.
    } finally {
      if (owns(request))
        setProgress((previous) =>
          previous?.phase === 'sending' ? { id: request.requestId, phase: 'waiting' } : previous,
        );
    }
  }

  useAutomaticReconciliation(
    pending && access ? JSON.stringify([access.scope, pending.requestId]) : undefined,
    !!access && !sending && phase !== 'unresolved',
    false,
    async (signal) => {
      if (!pending || !access || !owns(pending)) return;
      try {
        const fresh = await refreshAccess(signal);
        if (!fresh || signal.aborted || !owns(pending)) return;
        if (
          fresh.scope !== access.scope ||
          fresh.recovery?.recoveryScope !== access.recoveryScope
        ) {
          reconnect?.();
          return;
        }
        const receipt = await postPrivateRead<RequestRecoveryResult<CheckpointResult>>(
          '/api/saves/receipt',
          pending,
          signal,
        );
        if (signal.aborted || !owns(pending)) return;
        if (receipt.ok === false) {
          // A failed read says nothing about admission. A conflicting identity
          // does prove the retained request cannot own this result.
          if (receipt.code === 'idempotency-conflict') settle(pending, receipt);
          return;
        }
        if (receipt.ok !== true || receipt.scope !== fresh.scope) return;
        if (receipt.status === 'resolved') settle(pending, receipt.result);
        else if (receipt.status === 'pending' || receipt.status === 'unknown')
          setProgress({
            id: pending.requestId,
            phase:
              receipt.status === 'pending'
                ? 'waiting'
                : phase === 'unknown'
                  ? 'unresolved'
                  : 'unknown',
          });
      } catch (error) {
        if (signal.aborted || !owns(pending) || !(error instanceof AccessError)) return;
        if (!(error instanceof AccessScopeChangedError))
          finish(pending, 'Access changed. The checkpoint result is unavailable.');
        reconnect?.();
      }
    },
  );

  if (!access) return;
  return {
    access,
    draftKey,
    outcome,
    pending,
    sending,
    submit,
    setMessage: (message: string, deleted?: string) =>
      setOutcome((previous) => ({
        ...previous,
        message,
        saved: deleted === previous.saved?.id ? undefined : previous.saved,
      })),
    dismiss:
      pending && phase === 'unresolved'
        ? () => finish(pending, 'The earlier result remains unconfirmed.')
        : undefined,
  };
}
