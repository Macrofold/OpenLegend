import { useAutomaticReconciliation } from './use-automatic-reconciliation';
import { useEffect, useRef, useState } from 'react';
import { sameAssetRevision, type AssetRevisionReference } from '@open-legend/assets';
import type { CheckpointContext } from '@open-legend/protocol';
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

/** Both owner entry points use the same exact choice and retained receipt. A
 * result check never dispatches a new selection after an uncertain reply. */
export function AssetReleaseControl({
  context,
  connected = true,
  selected,
  revision,
  onChanged,
}: {
  context: CheckpointContext;
  connected?: boolean;
  selected?: AssetRevisionReference;
  revision: number;
  onChanged?(): void;
}) {
  const key = assetSelectionRequestKey(context.recoveryScope);
  const [retained, setRetained] = useState<RetainedRequest<AssetReleaseSelectionRequest>>(() =>
    readRetainedRequest<AssetReleaseSelectionRequest>(key),
  );
  const [busy, setBusy] = useState(false);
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
    setMessage('');
    let request: AssetReleaseSelectionRequest;
    try {
      if (retained.status === 'pending') request = retained.request;
      else {
        request = {
          requestId: crypto.randomUUID(),
          timeline: context.timeline,
          reference: installedAssetRelease,
          expectedRevision: revision,
        };
        retainRequest(key, request);
        setRetained({ status: 'pending', request });
      }
      const result = await selectInstalledArtwork(request, operation, signal);
      if (!alive.current) return;
      if (!result.ok) throw new Error(result.message || 'Artwork selection is not confirmed.');
      if (result.reference || (operation === 'selection-result' && result.retryable === false)) {
        releaseRequest(key, request.requestId);
        setRetained({ status: 'empty' });
        setMessage(
          result.completedUnavailable
            ? 'The earlier artwork selection completed, but its artwork is unavailable. Refreshing the world.'
            : result.reference
              ? 'Artwork selection was saved. Refreshing the world.'
              : 'The earlier artwork choice is no longer current. Review the refreshed world before selecting again.',
        );
        onChanged?.();
      } else setMessage('No completed selection is recorded. You can retry the original choice.');
    } catch (error) {
      if (error instanceof AccessError) {
        if (alive.current) setMessage(error.message);
        return false;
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
    retained.status === 'pending'
      ? JSON.stringify([context.scope, retained.request.requestId])
      : undefined,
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
          <Button busy={busy} onPress={() => void send('install')}>
            Retry original artwork choice
          </Button>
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
