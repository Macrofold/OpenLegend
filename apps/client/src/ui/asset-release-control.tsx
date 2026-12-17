import { useAutomaticReconciliation } from './use-automatic-reconciliation';
import { useEffect, useRef, useState } from 'react';
import { sameAssetRevision, type AssetRevisionReference } from '@open-legend/assets';
import type { OperationsView, RecoveryIdentity } from '@open-legend/protocol';
import { installedAssetRelease } from '../asset-files';
import { AccessError, selectInstalledArtwork, type AssetReleaseSelectionRequest } from '../api';
import {
  assetSelectionRequestKey,
  readRetainedRequest,
  retainRequest,
  releaseRequest,
  type RetainedRequest,
} from '../retained-request';
import { Button } from '../design-system/components';

/** A result check never dispatches a new selection after an uncertain reply. */
export function AssetReleaseControl({
  scope,
  recovery,
  connected = true,
  selected,
  revision,
  refresh,
}: {
  scope: string;
  recovery: RecoveryIdentity;
  connected?: boolean;
  selected?: AssetRevisionReference;
  revision: number;
  refresh(): Promise<OperationsView | undefined>;
}) {
  const key = assetSelectionRequestKey(recovery.recoveryScope);
  const [retained, setRetained] = useState<RetainedRequest<AssetReleaseSelectionRequest>>(() =>
    readRetainedRequest<AssetReleaseSelectionRequest>(key),
  );
  const [busy, setBusy] = useState(false);
  const [retryable, setRetryable] = useState(false);
  const [message, setMessage] = useState('');
  const sending = useRef(false);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  const installed = sameAssetRevision(selected, installedAssetRelease);
  async function send(operation: 'install' | 'selection-result', signal?: AbortSignal) {
    if (sending.current || retained.status === 'unavailable') return;
    if (retained.status === 'empty' && (installed || operation !== 'install')) return;
    sending.current = true;
    setBusy(true);
    if (operation === 'install') {
      setRetryable(false);
      setMessage('');
    }
    let request: AssetReleaseSelectionRequest;
    try {
      if (retained.status === 'pending') request = retained.request;
      else {
        request = {
          requestId: crypto.randomUUID(),
          timeline: recovery.timeline,
          reference: installedAssetRelease,
          expectedRevision: revision,
        };
        retainRequest(key, request);
        setRetained({ status: 'pending', request });
      }
      if (operation === 'selection-result') {
        const current = await refresh();
        if (
          !alive.current ||
          signal?.aborted ||
          current?.recovery?.recoveryScope !== recovery.recoveryScope
        )
          return;
      }
      const result = await selectInstalledArtwork(request, operation, signal);
      if (!alive.current || signal?.aborted) return;
      if (!result.ok) throw new Error(result.message || 'Artwork selection is not confirmed.');
      if (result.reference && !sameAssetRevision(result.reference, request.reference))
        throw new Error('The artwork result did not match the selected release.');
      if (result.reference || (operation === 'selection-result' && result.retryable === false)) {
        releaseRequest(key, request.requestId);
        setRetained({ status: 'empty' });
        setMessage(
          result.completedUnavailable
            ? 'The earlier artwork selection completed, but its artwork is unavailable. Refreshing the world.'
            : result.reference
              ? 'Artwork selection was saved. Refreshing the world.'
              : 'The earlier artwork choice is unconfirmed and can’t be retried. Review the current selection and your access.',
        );
        void refresh();
      } else if (operation === 'selection-result' && result.retryable) {
        setRetryable(true);
        setMessage('No completed selection is recorded. You can retry the original choice.');
      }
    } catch (error) {
      if (error instanceof AccessError) {
        if (alive.current) void refresh();
        return;
      }
      if (alive.current) {
        setRetained(readRetainedRequest<AssetReleaseSelectionRequest>(key));
        setMessage(error instanceof Error ? error.message : 'Artwork selection is not confirmed.');
      }
    } finally {
      sending.current = false;
      if (alive.current) setBusy(false);
    }
  }
  useAutomaticReconciliation(
    retained.status === 'pending' ? JSON.stringify([scope, retained.request.requestId]) : undefined,
    connected,
    busy,
    (signal) => send('selection-result', signal),
  );
  return (
    <div>
      <p>
        {installed
          ? 'The artwork installed with this game is selected.'
          : 'Select the artwork installed with this game. This changes the world’s saved artwork choice for everyone.'}
      </p>
      {retained.status === 'pending' ? (
        <>
          <p role="status">The artwork choice is being confirmed automatically.</p>
          {retryable && recovery.timeline === retained.request.timeline && (
            <Button busy={busy} onPress={() => void send('install')}>
              Retry original artwork choice
            </Button>
          )}
        </>
      ) : retained.status === 'unavailable' ? (
        <p role="alert">Reconnect before selecting artwork.</p>
      ) : (
        !installed && (
          <Button busy={busy} onPress={() => void send('install')}>
            Use installed game art
          </Button>
        )
      )}
      {message && <p role="status">{message}</p>}
    </div>
  );
}
