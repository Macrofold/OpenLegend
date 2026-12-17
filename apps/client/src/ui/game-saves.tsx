import { useEffect, useRef, useState } from 'react';
import type {
  CheckpointStatus,
  CheckpointUpdate,
  GameSaveCatalog,
  GameSaveSummary,
} from '@open-legend/protocol';
import { AccessError, AccessScopeChangedError, post, postPrivateRead } from '../api';
import { Button, Section } from '../design-system/components';
import { LoadingIndicator } from '../design-system/loading';
import { inCognitionLab } from '../lab-location';
import { useCheckpointDraft, type CheckpointOperation } from './checkpoint-operation';
import { EventTime } from './event-time';
import './lifecycle.css';

const bytesLabel = (bytes: number) =>
  bytes >= 1024 * 1024 * 1024
    ? `${(bytes / 1024 / 1024 / 1024).toFixed(1)} GB`
    : bytes >= 100 * 1024
      ? `${(bytes / 1024 / 1024).toFixed(1)} MB`
      : `${Math.ceil(bytes / 1024)} KB`;

function SaveDetails({ save }: { save: GameSaveSummary }) {
  return (
    <>
      <strong>{save.label}</strong>
      <small>
        {save.id}
        {save.revision !== undefined && ` · revision ${save.revision}`}
      </small>
      <small>
        {new Date(save.createdAt).toLocaleString(undefined, {
          dateStyle: 'medium',
          timeStyle: 'long',
        })}
        {' · '}
        {inCognitionLab ? (
          <EventTime time={save.simTime} />
        ) : (
          <>Elapsed game time: {save.simTime.toLocaleString()} seconds</>
        )}
      </small>
    </>
  );
}

export function GameSavesPanel({
  operation,
  visible,
}: {
  operation: CheckpointOperation;
  visible: boolean;
}) {
  const { access, draftKey, outcome, pending, sending, submit, dismiss, setMessage } = operation;
  const [draft, setDraft] = useCheckpointDraft(draftKey);
  const { label, scenario: startingScenario, bundleId, source, prepareId } = draft;
  const creating = sending && pending?.operation === 'create';
  const unresolved = !!pending;
  const mutationActive = useRef(false);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  const [saves, setSaves] = useState<GameSaveSummary[]>([]);
  const [lastStatus, setStatus] = useState<CheckpointStatus>();
  const [next, setNext] = useState<GameSaveCatalog['next']>();
  const [keepCurrentModels, setKeepCurrentModels] = useState(false);
  const [listing, setListing] = useState(false);
  const [catalogError, setCatalogError] = useState('');
  const listed = !!lastStatus;
  // Keep the outstanding notice on a failed refresh, but hide stale file and queue details.
  const status = catalogError ? undefined : lastStatus;
  const failure = lastStatus?.failure;
  const [rowBusy, setRowBusy] = useState(false);
  const [ackBusy, setAckBusy] = useState(false);
  const [confirm, setConfirm] = useState<{
    save: GameSaveSummary;
    action: 'load' | 'delete';
  } | null>(null);
  const confirmation = useRef<HTMLDivElement>(null);
  const catalogControls = useRef<HTMLDivElement>(null);
  const confirmTrigger = useRef<HTMLElement | null>(null);
  const visibleRef = useRef(visible);
  visibleRef.current = visible;
  const catalogRequest = useRef<AbortController | undefined>(undefined);
  const busy = listing || sending || rowBusy || ackBusy;
  async function refresh(more = false) {
    if (!visibleRef.current) return;
    // A replacement page can point "Before last load" at a different checkpoint.
    if (!more) setConfirm(null);
    catalogRequest.current?.abort();
    const request = new AbortController();
    catalogRequest.current = request;
    setListing(true);
    try {
      const result = await postPrivateRead<GameSaveCatalog>(
        '/api/saves/list',
        more ? { before: next } : {},
        request.signal,
      );
      if (request.signal.aborted) return;
      if (!result.ok) throw new Error(result.message);
      setCatalogError('');
      setSaves((previous) => (more ? [...previous, ...result.saves] : result.saves));
      setNext(result.next);
      setStatus(result.status);
    } catch (error) {
      if (request.signal.aborted || error instanceof AccessScopeChangedError) return;
      if (error instanceof AccessError) {
        setSaves([]);
        setNext(undefined);
        setStatus(undefined);
        setConfirm(null);
        confirmTrigger.current = null;
      }
      setCatalogError(error instanceof Error ? error.message : 'Could not refresh checkpoints.');
    } finally {
      if (!request.signal.aborted) {
        catalogRequest.current = undefined;
        setListing(false);
      }
    }
  }
  useEffect(() => {
    if (visible && !mutationActive.current) void refresh();
    else setListing(false);
    return () => {
      catalogRequest.current?.abort();
    };
  }, [visible, outcome.id]);
  useEffect(() => {
    if (confirm && visible) confirmation.current?.focus();
  }, [confirm, visible]);
  function closeConfirmation() {
    setConfirm(null);
    confirmTrigger.current?.focus();
  }
  function restoreCatalogFocus() {
    // A disappearing action cannot receive focus back. Stay within this task only if
    // its control left focus on the page, not after the user moved elsewhere.
    requestAnimationFrame(() => {
      if (visibleRef.current && document.activeElement === document.body)
        catalogControls.current?.querySelector('button')?.focus();
    });
  }
  function create() {
    if (mutationActive.current || pending) return;
    setConfirm(null);
    void submit({
      operation: 'create',
      requestId: crypto.randomUUID(),
      label: label.trim() || (startingScenario ? 'Starting scenario' : 'Manual save'),
      scenario: startingScenario,
      timeline: access.timeline,
    });
  }
  async function exchange(direction: 'import' | 'export' | 'start', id: string) {
    if (mutationActive.current || pending || !id.trim()) return;
    mutationActive.current = true;
    setRowBusy(true);
    try {
      const result = await post<{ ok: boolean; id?: string; message?: string }>(
        `/api/cognition-lab/scenarios/${direction}`,
        { id, ...(direction === 'start' ? { source } : {}) },
      );
      if (!alive.current) return;
      if (!result.ok) setMessage(result.message || 'The scenario files could not be verified.');
      else if (direction === 'export')
        setMessage(`Exported to exchange/${id} in the private Lab data directory.`);
      else {
        if (direction === 'start' && result.id !== id)
          throw new Error('Preparing the scenario was not confirmed.');
        setMessage('The scenario is available. Choose Load to replace the current scene.');
        setDraft((current) => {
          if (direction === 'start')
            return current.prepareId === id ? { ...current, prepareId: undefined } : current;
          return current.bundleId === id ? { ...current, bundleId: '' } : current;
        });
        await refresh();
      }
    } catch (error) {
      if (alive.current)
        setMessage(error instanceof Error ? error.message : 'Transfer could not be confirmed.');
    } finally {
      mutationActive.current = false;
      if (alive.current) setRowBusy(false);
    }
  }

  async function run(action: 'load' | 'delete', save: GameSaveSummary) {
    if (mutationActive.current || pending) return;
    setConfirm(null);
    restoreCatalogFocus();
    if (action === 'load') {
      void submit({
        operation: 'load',
        requestId: crypto.randomUUID(),
        saveId: save.id,
        keepCurrentModels,
        timeline: access.timeline,
      });
      return;
    }
    mutationActive.current = true;
    setRowBusy(true);
    try {
      const result = await post<CheckpointUpdate>('/api/saves/delete', { id: save.id });
      if (!alive.current) return;
      if (
        !result.message ||
        (result.ok && result.id !== save.id) ||
        (!result.ok && !['checkpoint-referenced', 'request', 'deferred'].includes(result.code))
      )
        throw new Error();
      if (result.ok) setSaves((rows) => rows.filter((row) => row.id !== save.id));
      setMessage(result.message, result.ok ? save.id : undefined);
    } catch {
      if (alive.current)
        setMessage(
          `Deleting “${save.label}” (${save.id}) was not confirmed. Review the list before deciding whether to delete it again.`,
        );
    } finally {
      mutationActive.current = false;
      if (alive.current) {
        setRowBusy(false);
        await refresh();
      }
    }
  }

  async function acknowledge(id: string) {
    if (mutationActive.current || pending) return;
    mutationActive.current = true;
    setAckBusy(true);
    try {
      const result = await post<CheckpointUpdate>('/api/saves/acknowledge', { id });
      if (!alive.current) return;
      if (result.ok === false && result.code === 'deferred' && result.message) {
        setMessage(result.message);
        return;
      }
      if (!result.ok || result.id !== id || !result.message) throw new Error();
      setStatus((previous) =>
        previous?.failure?.id === id ? { ...previous, failure: result.failure } : previous,
      );
      setMessage(result.message);
      restoreCatalogFocus();
    } catch {
      if (alive.current) {
        setMessage('The acknowledgement was not confirmed. Check the current notice.');
        await refresh();
      }
    } finally {
      mutationActive.current = false;
      if (alive.current) setAckBusy(false);
    }
  }
  return (
    <div className="ol-checkpoints">
      <Section title="Checkpoints">
        <p>
          Keep named points in this world’s history.
          {access.canLoad
            ? ' Loading replaces this Lab world and opens it paused.'
            : ' To restore a checkpoint, stop the server and recover it by world and checkpoint ID.'}
        </p>
        <p className="ol-setting-scope">Whole world · save permission required</p>
        <p className="ol-caption">
          Ordinary progress saves automatically. Make a checkpoint before changes you might need to
          undo.
        </p>
        {failure && (
          <div className="ol-notice" role="alert">
            <strong>Checkpoint protection needs attention</strong>
            <p>
              {new Date(failure.at).toLocaleString()}: {failure.message}
            </p>
            <p className="ol-caption">
              Acknowledging this notice records that you read it. The failure still needs attention.
            </p>
            <Button
              size="sm"
              variant="quiet"
              busy={ackBusy}
              disabled={busy || unresolved}
              onPress={() => void acknowledge(failure.id)}
            >
              Acknowledge notice
            </Button>
          </div>
        )}
        {pending && (
          <div className="ol-notice" role="status">
            <strong>
              {pending.operation === 'load' ? 'Loading checkpoint' : 'Creating checkpoint'}
            </strong>
            {dismiss ? (
              <>
                <p>
                  The server has no confirmed result for {pending.requestId}. The earlier
                  {pending.operation === 'load'
                    ? ' load could still replace this Lab world.'
                    : ' checkpoint could still appear.'}
                </p>
                <Button onPress={dismiss}>Dismiss unconfirmed result</Button>
              </>
            ) : (
              <>
                <LoadingIndicator active label="Waiting for the checkpoint result" />
                {!sending && (
                  <p>
                    Checking the original request automatically. Nothing will be submitted again.
                  </p>
                )}
              </>
            )}
          </div>
        )}
        {outcome.message && <p role="status">{outcome.message}</p>}
        {outcome.saved && (
          <div className="ol-save-row" role="status">
            <span>Last confirmed checkpoint in {access.worldId}</span>
            <SaveDetails save={outcome.saved} />
          </div>
        )}
        <div className="ol-checkpoint-create">
          {inCognitionLab && (
            <label>
              Save as
              <select
                value={startingScenario ? 'scenario' : 'checkpoint'}
                disabled={busy || unresolved}
                onChange={(event) =>
                  setDraft({ ...draft, scenario: event.target.value === 'scenario' })
                }
              >
                <option value="checkpoint">Continuation checkpoint</option>
                <option value="scenario">Reusable starting scenario</option>
              </select>
            </label>
          )}
          <label>
            {startingScenario ? 'Scenario name' : 'Checkpoint name'}
            <input
              value={label}
              maxLength={80}
              onChange={(event) => setDraft({ ...draft, label: event.target.value })}
              placeholder="Manual save"
            />
          </label>
          <Button variant="primary" busy={creating} disabled={busy || unresolved} onPress={create}>
            {startingScenario ? 'Save starting scenario' : 'Create checkpoint'}
          </Button>
        </div>
        {inCognitionLab && (
          <details>
            <summary>Prepare another starting scenario</summary>
            <label>
              Source
              <select
                value={source}
                disabled={busy || unresolved}
                onChange={(event) =>
                  setDraft({
                    ...draft,
                    source: event.target.value === 'game' ? 'game' : 'opening',
                    prepareId: undefined,
                  })
                }
              >
                <option value="opening">Reviewed opening</option>
                <option value="game">Current paused game</option>
              </select>
            </label>
            <Button
              size="sm"
              disabled={busy || unresolved}
              onPress={() => {
                const id = prepareId ?? crypto.randomUUID();
                if (!prepareId) setDraft({ ...draft, prepareId: id });
                void exchange('start', id);
              }}
            >
              Prepare starting scenario
            </Button>
            <p className="ol-caption">
              The current Lab stays open until you choose Load on the new scenario.
            </p>
          </details>
        )}
        {inCognitionLab && (
          <details>
            <summary>Import a private Lab export</summary>
            <label>
              Bundle ID
              <input
                value={bundleId}
                onChange={(event) => setDraft({ ...draft, bundleId: event.target.value.trim() })}
              />
            </label>
            <Button
              size="sm"
              disabled={busy || unresolved || !bundleId}
              onPress={() => void exchange('import', bundleId)}
            >
              Import scenario
            </Button>
            <p className="ol-caption">Use a bundle from this Lab’s private exchange directory.</p>
          </details>
        )}
        {!creating && status?.pendingManual && (
          <p role="status">A manual checkpoint is waiting for the current capture to finish.</p>
        )}
      </Section>
      <Section title="Saved checkpoints" count={saves.length}>
        <div className="ol-lifecycle-actions" ref={catalogControls}>
          <Button
            size="sm"
            variant="quiet"
            busy={listing}
            disabled={sending || rowBusy || ackBusy}
            onPress={() => void refresh()}
          >
            Refresh checkpoints
          </Button>
          {listed && (
            <span className="ol-caption">
              {saves.length} shown{next ? ' · more available' : ''}
            </span>
          )}
        </div>
        {catalogError && (
          <p role="alert">
            Could not refresh checkpoints: {catalogError}
            {saves.length > 0 ? ' The earlier list remains visible.' : ''}
          </p>
        )}
        <LoadingIndicator active={!listed && listing} label="Reading checkpoints" />
        {listed && !saves.length && !catalogError && (
          <p>No checkpoints are listed yet. Create one above to keep the current world.</p>
        )}
        {saves.map((save) => (
          <article className="ol-save-row" key={save.id}>
            <SaveDetails save={save} />
            <span className="ol-caption">
              {save.kind === 'recovery'
                ? 'Recovery checkpoint'
                : save.kind === 'scenario'
                  ? 'Starting scenario'
                  : 'Named checkpoint'}
            </span>
            {!save.compatible && (
              <p>
                Incompatible development version. This checkpoint cannot be loaded by the current
                game.
              </p>
            )}
            <div className="ol-save-actions">
              {inCognitionLab && (save.kind === 'scenario' || save.kind === 'manual') && (
                <Button
                  size="sm"
                  variant="quiet"
                  disabled={busy || unresolved || !save.compatible}
                  onPress={() => void exchange('export', save.id)}
                >
                  Export
                </Button>
              )}
              {access.canLoad && (
                <Button
                  size="sm"
                  disabled={busy || unresolved || !save.compatible}
                  aria-label={`Load ${save.label}`}
                  onPress={(event) => {
                    confirmTrigger.current =
                      event.target instanceof HTMLElement ? event.target : null;
                    setConfirm({ save, action: 'load' });
                  }}
                >
                  Load
                </Button>
              )}
              {(inCognitionLab || save.kind === 'manual') && (
                <Button
                  size="sm"
                  variant="quiet"
                  disabled={busy || unresolved}
                  aria-label={`Delete ${save.label}`}
                  onPress={(event) => {
                    confirmTrigger.current =
                      event.target instanceof HTMLElement ? event.target : null;
                    setConfirm({ save, action: 'delete' });
                  }}
                >
                  Delete
                </Button>
              )}
            </div>
            {confirm?.save.id === save.id && !unresolved && (
              <div
                className="ol-checkpoint-confirm"
                role="group"
                aria-label={`${confirm.action === 'load' ? 'Load' : 'Delete'} checkpoint ${confirm.save.label}`}
                tabIndex={-1}
                ref={confirmation}
                onKeyDown={(event) => {
                  if (event.key === 'Escape' && !rowBusy) {
                    event.preventDefault();
                    event.stopPropagation();
                    closeConfirmation();
                  }
                }}
              >
                <strong>
                  {confirm.action === 'load' ? 'Load' : 'Delete'} “{confirm.save.label}”?
                </strong>
                <p>
                  {confirm.action === 'load'
                    ? 'This replaces the Lab world and opens it paused. The server first saves “Before last load”. If that fails, the current world stays paused. Real spending is unchanged.'
                    : 'This permanently deletes the named checkpoint. It does not rewind or delete the current world.'}
                </p>
                {inCognitionLab && confirm.action === 'load' && (
                  <label>
                    <input
                      type="checkbox"
                      checked={keepCurrentModels}
                      onChange={(event) => setKeepCurrentModels(event.target.checked)}
                    />
                    Keep the current model choices and output limit
                  </label>
                )}
                <div className="ol-lifecycle-actions">
                  <Button
                    variant="danger"
                    busy={rowBusy}
                    disabled={busy || unresolved}
                    onPress={() => void run(confirm.action, confirm.save)}
                  >
                    Confirm {confirm.action}
                  </Button>
                  <Button variant="quiet" disabled={rowBusy} onPress={closeConfirmation}>
                    Cancel
                  </Button>
                </div>
              </div>
            )}
          </article>
        ))}
        {next && (
          <Button disabled={busy} onPress={() => void refresh(true)}>
            More checkpoints
          </Button>
        )}
        {status?.saving && <p role="status">A checkpoint is being written…</p>}
        {!!status?.unavailableSaves && (
          <p role="status">
            {status.unavailableSaves} damaged or incomplete checkpoint(s) could not be listed. Other
            checkpoints remain available.
          </p>
        )}
        {status?.storageBytes !== undefined && (
          <p className="ol-caption">
            Checkpoint folder: {bytesLabel(status.storageBytes)} on disk.
          </p>
        )}
      </Section>
    </div>
  );
}
