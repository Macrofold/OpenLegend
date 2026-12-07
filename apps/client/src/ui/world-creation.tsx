import { LoadingIndicator } from '../design-system/loading';
import { useEffect, useRef, useState } from 'react';
import type {
  WorldAgentExactDraftView,
  WorldAgentWorkResult,
  WorldCreationOpeningChoice,
} from '@open-legend/protocol';
import { Button } from '../design-system/components';
import { getScoped, post, privateDraftScope } from '../api';
import { pendingRequest, rememberPendingRequest, forgetPendingRequest } from '../pending-requests';
import { privateStateAccess } from '../private-state';
import { holdActionFocus } from './action-focus';
import { authoringKey } from './world-agent-identity';
import './world-creation.css';

type Selection = { openingId: string; operationId: string };
function readSelection(key: string): Selection | null {
  return pendingRequest<Selection>(key) ?? null;
}
const sameSelection = (a: Selection, b: Selection) => a === b;
function writeSelection(key: string, selection: Selection, clear = false) {
  if (clear) forgetPendingRequest(key, selection);
  else rememberPendingRequest(key, selection);
}

/** Choosing a supplied opening retains a draft through the current authoring owner. */
export function WorldCreationSelector({
  worldId,
  sessionId,
  connected,
  visible,
  freshRecovery = false,
  mutationReason,
  ensureSession,
  onSelected,
}: {
  worldId: string;
  sessionId: string;
  connected: boolean;
  visible: boolean;
  freshRecovery?: boolean;
  mutationReason?: string | null;
  ensureSession(): Promise<void>;
  onSelected(draft: WorldAgentExactDraftView): void;
}) {
  const key = authoringKey('opening-selection', worldId, privateDraftScope(), sessionId);
  const memory = privateStateAccess();
  const [choices, setChoices] = useState<WorldCreationOpeningChoice[]>();
  const [retained, setRetained] = useState(() => readSelection(key));
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [reload, setReload] = useState(0);
  const alive = useRef(true);
  const working = useRef(false);
  const section = useRef<HTMLElement>(null);
  const restoreRefreshFocus = useRef(() => {});
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  useEffect(() => {
    if (!visible || !connected) return;
    const controller = new AbortController();
    setLoading(true);
    setError('');
    void getScoped<WorldAgentWorkResult<WorldCreationOpeningChoice[]>>(
      '/api/world-agent/creation/openings',
      controller.signal,
    )
      .then((result) => {
        if (controller.signal.aborted) return;
        if (!result.ok || !result.data)
          throw new Error(result.message ?? 'Prepared openings are unavailable.');
        setChoices(freshRecovery ? result.data.filter((choice) => choice.recovery) : result.data);
      })
      .catch((failure) => {
        if (!controller.signal.aborted) {
          setChoices(undefined);
          setError(
            failure instanceof Error ? failure.message : 'Prepared openings are unavailable.',
          );
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
          restoreRefreshFocus.current();
        }
      });
    return () => controller.abort();
  }, [visible, connected, reload, freshRecovery]);
  async function select(openingId: string, retry = false) {
    if (working.current || !connected || mutationReason || (!retry && retained)) return;
    working.current = true;
    const restoreFocus = holdActionFocus(section.current);
    setBusy(true);
    setError('');
    let dispatched = false;
    let acknowledged = '';
    try {
      const stored = readSelection(key);
      if (stored && (!retry || !retained || !sameSelection(stored, retained))) {
        setRetained(stored);
        throw new Error('Resolve the original opening selection before preparing another one.');
      }
      const selection = retry ? retained : { openingId, operationId: crypto.randomUUID() };
      if (!selection) return;
      writeSelection(key, selection);
      setRetained(selection);
      await ensureSession();
      if (!alive.current || !memory.isCurrent()) return;
      dispatched = true;
      const result = await post<WorldAgentWorkResult<WorldAgentExactDraftView>>(
        '/api/world-agent/creation/draft',
        { worldId, sessionId, ...selection },
      );
      if (!alive.current) return;
      if (!result.ok || !result.data) {
        if (result.status !== 'unavailable') {
          acknowledged = result.message ?? 'The original opening selection was refused.';
          writeSelection(key, selection, true);
          setRetained(null);
        }
        throw new Error(result.message ?? 'The opening could not be retained.');
      }
      acknowledged = `The original selection prepared saved revision ${result.data.revision}.`;
      writeSelection(key, selection, true);
      setRetained(null);
      onSelected(result.data);
    } catch (failure) {
      if (alive.current)
        setError(
          `${acknowledged ? `${acknowledged} ` : ''}${failure instanceof Error ? failure.message : 'The original selection needs confirmation.'}${dispatched ? '' : ' No opening selection request was sent.'}`,
        );
    } finally {
      working.current = false;
      if (alive.current) {
        setBusy(false);
        restoreFocus();
      }
    }
  }
  const reason = !connected ? 'Reconnect before preparing an opening.' : mutationReason;
  return (
    <section
      ref={section}
      tabIndex={-1}
      className="ol-world-creation"
      hidden={!visible}
      aria-label="Create a world"
    >
      <h3>Choose a playable beginning</h3>
      <p>
        These supplied openings need no generation. Inspect and edit the retained proposal before
        choosing where to start it.
      </p>
      {freshRecovery && (
        <p>
          A separate run keeps the original creation seed and starts with new world and player
          identities. Belongings, relationships and personal memories do not transfer. Your original
          world and lost life remain saved. Choose a prepared destination and review its
          availability before confirming Start.
        </p>
      )}
      {reason && <p role="status">{reason}</p>}
      <LoadingIndicator active={loading} label="Reading supported openings" />
      {choices?.length === 0 && <p>No supported prepared opening is currently available.</p>}
      <div className="ol-world-creation-choices">
        {choices?.map((choice) => (
          <article key={choice.id}>
            <h4>{choice.label}</h4>
            <p>{choice.description}</p>
            <Button
              disabled={!!reason || busy || loading || !!retained}
              busy={busy}
              onPress={() => void select(choice.id)}
            >
              Prepare {choice.label}
            </Button>
          </article>
        ))}
      </div>
      {retained && (
        <div role="status">
          <p>The original selection needs confirmation. It has not started a world.</p>
          <Button
            disabled={!!reason || busy}
            busy={busy}
            onPress={() => void select(retained.openingId, true)}
          >
            Retry original selection
          </Button>
        </div>
      )}
      {error && <p role="alert">{error}</p>}
      <Button
        size="sm"
        variant="quiet"
        disabled={loading || busy || !connected}
        onPress={() => {
          restoreRefreshFocus.current = holdActionFocus(section.current);
          setReload((value) => value + 1);
        }}
      >
        Refresh supported openings
      </Button>
    </section>
  );
}
