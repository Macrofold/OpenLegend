import { pendingRequest, rememberPendingRequest, forgetPendingRequest } from '../pending-requests';
import { useAutomaticReconciliation } from './use-automatic-reconciliation';
import { AccessError, postPrivateRead } from '../api';
import { useEffect, useRef, useState } from 'react';
import type {
  CommandReceiptResult,
  EntityView,
  GameView,
  InventoryAccessView,
  SurfacePoint,
} from '@open-legend/protocol';
import { getState, post, postContactRead } from '../api';
import type { CommandDispatcher, CommandRequestIdentity } from '../command-request';
import { Button } from '../design-system/components';
import './container-opening.css';

export interface OpenContainerRequest {
  requestId: string;
  containerId: string;
  name: string;
  scope: string;
  opener?: HTMLElement | null;
}
type Movement = CommandRequestIdentity & { stance: SurfacePoint; actionId?: string; seen: boolean };
type Attempt = {
  token: number;
  scope: string;
  entityId: string;
  containerId: string;
  name: string;
  geometry: string;
  placementRevision: number;
  geometryRevision: number;
  opener?: HTMLElement | null;
  phase: 'checking' | 'out-of-reach' | 'walking' | 'unknown' | 'blocked';
  message: string;
  movement?: Movement;
  inspection?: CommandRequestIdentity;
  cancelRequested?: boolean;
};
function geometry(entity: EntityView): string {
  return JSON.stringify([entity.position, entity.supportSurfaceId, entity.radius]);
}
function atStance(view: GameView, stance: SurfacePoint): boolean {
  const { position, supportSurfaceId } = view.player;
  return (
    supportSurfaceId === stance.surfaceId &&
    position.x === stance.x &&
    position.y === stance.y &&
    position.z === stance.z
  );
}

/** Explicit Open records the existing native inspection before reading contents.
 * Movement still starts only with the player's explicit Walk action. */
export function useContainerOpening(
  view: GameView | null,
  connected: boolean,
  dispatch: CommandDispatcher,
) {
  const requestKey = view?.access?.commandRecoveryScope
    ? 'open-legend:container-request:' +
      JSON.stringify([
        view.access.commandRecoveryScope,
        view.worldId,
        view.saveTimeline,
        view.player.id,
      ])
    : undefined;
  const [opening, setOpening] = useState<Attempt | null>(
    () => pendingRequest<Attempt>(requestKey) ?? null,
  );
  const [openContainer, setOpenContainer] = useState<OpenContainerRequest>();
  const current = useRef<Attempt | null>(opening);
  const owner = useRef(requestKey);
  const sequence = useRef(0);
  const read = useRef<AbortController | null>(null);
  const latest = useRef({ view, connected, dispatch });
  latest.current = { view, connected, dispatch };

  function retain(value: Attempt | null) {
    if (owner.current && current.current) forgetPendingRequest(owner.current, current.current);
    if (requestKey && value) rememberPendingRequest(requestKey, value);
    owner.current = requestKey;
    current.current = value;
    setOpening(value);
  }
  function sameScope(value: Attempt): boolean {
    const now = latest.current;
    return (
      current.current?.token === value.token &&
      now.connected &&
      now.view?.access?.scope === value.scope
    );
  }
  function active(value: Attempt): boolean {
    const now = latest.current;
    const target = now.view?.entities.find((entity) => entity.id === value.entityId);
    return (
      sameScope(value) &&
      !!target &&
      target.storage?.containerId === value.containerId &&
      target.storage.placementRevision === value.placementRevision &&
      now.view?.map.spatial.revision === value.geometryRevision &&
      geometry(target) === value.geometry
    );
  }
  function stopFollowing() {
    sequence.current++;
    read.current?.abort();
    retain(null);
  }
  function blocked(value: Attempt, message: string) {
    if (current.current?.token !== value.token) return;
    read.current?.abort();
    retain({ ...value, ...current.current, phase: 'blocked', message });
  }
  function finishInspection(value: Attempt) {
    if (!sameScope(value)) return;
    if (current.current?.cancelRequested) return stopFollowing();
    if (!active(value)) return blocked(value, 'The container is no longer visible. Open it again.');
    setOpenContainer({
      requestId: crypto.randomUUID(),
      containerId: value.containerId,
      name: value.name,
      scope: value.scope,
      opener: value.opener,
    });
    retain(null);
  }
  async function inspectContents(value: Attempt) {
    const now = latest.current;
    if (value.inspection || !active(value) || !now.view?.commandEpoch) return;
    const inspection = { commandId: crypto.randomUUID(), commandEpoch: now.view.commandEpoch };
    const checking = {
      ...value,
      inspection,
      phase: 'checking' as const,
      message: 'Inspecting contents…',
    };
    retain(checking);
    let result;
    try {
      result = await now.dispatch(
        {
          id: 'inspect-container',
          label: `Inspect ${value.name}`,
          enabled: true,
          command: { type: 'inspect-inventory', containerId: value.containerId },
        },
        inspection,
      );
    } catch {
      if (sameScope(checking))
        retain({
          ...current.current!,
          phase: 'unknown',
          message: 'The inspection response was lost. Its result will be confirmed automatically.',
        });
      return;
    }
    if (!sameScope(checking)) return;
    if (result.code === 'unconfirmed') {
      retain({
        ...current.current!,
        phase: 'unknown',
        message: 'The inspection response was lost. Its result will be confirmed automatically.',
      });
      return;
    }
    retain({ ...current.current!, inspection: undefined });
    if (result.ok) finishInspection(checking);
    else if (current.current?.cancelRequested) stopFollowing();
    else blocked(checking, result.message);
  }
  async function inspectAccess(value: Attempt, approach: boolean) {
    read.current?.abort();
    const abort = new AbortController();
    read.current = abort;
    retain({
      ...value,
      phase: 'checking',
      message: approach ? 'Finding a place to stand…' : 'Checking access…',
    });
    try {
      const access = await postContactRead<InventoryAccessView>(
        '/api/inventory/access',
        {
          containerId: value.containerId,
          ...(approach ? { approach: true } : {}),
        },
        [value.containerId],
        abort.signal,
      );
      if (abort.signal.aborted || !active(value) || current.current?.cancelRequested) return;
      if (access.scope !== value.scope || access.container?.id !== value.containerId) {
        blocked(value, access.message ?? 'This container is no longer available.');
        return;
      }
      if (
        access.container.rootId !== value.entityId ||
        access.container.placementRevision !== value.placementRevision ||
        access.container.geometryRevision !== value.geometryRevision
      ) {
        blocked(value, 'The container or its surroundings changed. Open it again.');
        return;
      }
      if (access.status === 'ready' && access.ok) {
        await inspectContents(value);
      } else if (access.status === 'out-of-reach' && approach && access.stance) {
        await walk(value, access.stance);
      } else {
        retain({
          ...value,
          phase: access.status === 'out-of-reach' ? 'out-of-reach' : 'blocked',
          message: access.message ?? 'This container is unavailable.',
        });
      }
    } catch (reason) {
      if (!abort.signal.aborted && active(value)) blocked(value, String(reason));
    }
  }
  function examineMovement(value: Attempt, snapshot: GameView, freshRead = false) {
    const movement = value.movement;
    if (!movement?.actionId || !active(value) || snapshot.access?.scope !== value.scope) return;
    const action = snapshot.player.action;
    if (action?.id === movement.actionId) {
      if (!movement.seen) retain({ ...value, movement: { ...movement, seen: true } });
      return;
    }
    // A fresh post-admission read also covers walks that finish between stream frames.
    if (!movement.seen && !freshRead && !atStance(snapshot, movement.stance)) return;
    if (action || !atStance(snapshot, movement.stance)) {
      blocked(
        value,
        'The walk ended before this container could be opened. Open it again when ready.',
      );
      return;
    }
    void inspectAccess(value, false);
  }
  async function followAdmitted(value: Attempt, actionId: string) {
    if (!value.movement || !sameScope(value)) return;
    const pending = current.current;
    if (!pending) return;
    const following: Attempt = {
      ...pending,
      phase: 'walking',
      message: 'Walking to this container…',
      movement: { ...value.movement, actionId },
    };
    if (pending.cancelRequested) return stopMovement(following);
    if (!active(value) || pending.phase === 'blocked') {
      retain({ ...following, phase: 'blocked', message: pending.message });
      return;
    }
    retain(following);
    try {
      const snapshot = await getState();
      const streamed = latest.current.view;
      const newest =
        streamed &&
        streamed.access?.scope === snapshot.access?.scope &&
        streamed.revision > snapshot.revision
          ? streamed
          : snapshot;
      if (active(following) && current.current?.phase === 'walking')
        examineMovement(current.current, newest, true);
    } catch {
      if (active(following))
        blocked(following, 'The walk could not be checked. Reopen the container when connected.');
    }
  }
  async function walk(value: Attempt, stance: SurfacePoint) {
    const now = latest.current;
    if (!active(value) || !now.view?.commandEpoch || now.view.clock.paused) {
      if (active(value))
        blocked(value, 'Press Play to resume the world, then open this container again.');
      return;
    }
    const movement: Movement = {
      stance,
      seen: false,
      commandId: crypto.randomUUID(),
      commandEpoch: now.view.commandEpoch,
    };
    const moving: Attempt = {
      ...value,
      phase: 'checking',
      message: 'Starting the walk…',
      movement,
    };
    retain(moving);
    const result = await now.dispatch(
      {
        id: 'walk-to-container',
        label: `Walk to ${value.name}`,
        enabled: true,
        command: { type: 'move', position: stance },
      },
      movement,
    );
    if (!sameScope(moving)) return;
    if (result.ok && result.actionId) await followAdmitted(moving, result.actionId);
    else if (result.code === 'unconfirmed' && current.current)
      retain({
        ...current.current,
        phase: 'unknown',
        message: 'The walk response was lost. Its result will be confirmed automatically.',
      });
    else if (current.current?.cancelRequested) stopFollowing();
    else blocked(moving, result.message);
  }
  async function checkResult(signal?: AbortSignal) {
    const value = current.current;
    if (!value || !sameScope(value)) return;
    if (value.inspection) {
      retain({ ...value, phase: 'checking', message: 'Checking the original inspection…' });
      try {
        const receipt = await postPrivateRead<CommandReceiptResult>(
          '/api/command/receipt',
          {
            ...value.inspection,
            command: { type: 'inspect-inventory', containerId: value.containerId },
          },
          signal,
        );
        if (!sameScope(value)) return;
        if (receipt.scope !== value.scope) {
          retain({
            ...current.current!,
            phase: 'unknown',
            message: 'Refresh access before checking this inspection.',
          });
          return;
        }
        if (receipt.status === 'resolved') {
          retain({ ...current.current!, inspection: undefined });
          if (receipt.result.ok) finishInspection(value);
          else if (current.current?.cancelRequested) stopFollowing();
          else blocked(value, receipt.result.message);
        } else {
          retain({ ...current.current!, phase: 'unknown', message: receipt.message });
          if (receipt.status === 'expired') {
            retain({
              ...current.current!,
              inspection: undefined,
              movement: undefined,
              phase: 'blocked',
              message: receipt.message,
            });
            return false;
          }
          if (receipt.status === 'unavailable') return false;
        }
      } catch (reason) {
        if (reason instanceof AccessError) {
          if (sameScope(value))
            retain({ ...current.current!, phase: 'unknown', message: reason.message });
          return false;
        }
        if (sameScope(value))
          retain({ ...current.current!, phase: 'unknown', message: String(reason) });
      }
      return;
    }
    if (!value.movement) return;
    const movement = value.movement;
    retain({ ...value, phase: 'checking', message: 'Checking the original walk…' });
    try {
      const receipt = await postPrivateRead<CommandReceiptResult>(
        '/api/command/receipt',
        {
          commandId: movement.commandId,
          commandEpoch: movement.commandEpoch,
          command: { type: 'move', position: movement.stance },
        },
        signal,
      );
      if (!sameScope(value)) return;
      if (receipt.scope !== value.scope)
        return blocked(value, 'Refresh your access and reopen this container.');
      if (receipt.status === 'resolved') {
        if (receipt.result.ok && receipt.result.actionId)
          await followAdmitted(value, receipt.result.actionId);
        else blocked(value, receipt.result.message);
      } else if (current.current) {
        retain({ ...current.current, phase: 'unknown', message: receipt.message });
        if (receipt.status === 'expired') {
          retain({
            ...current.current!,
            inspection: undefined,
            movement: undefined,
            phase: 'blocked',
            message: receipt.message,
          });
          return false;
        }
        if (receipt.status === 'unavailable') return false;
      }
    } catch (reason) {
      if (reason instanceof AccessError) {
        if (sameScope(value))
          retain({ ...current.current!, phase: 'unknown', message: reason.message });
        return false;
      }
      if (sameScope(value) && current.current)
        retain({ ...current.current, phase: 'unknown', message: String(reason) });
    }
  }
  function open(entity: EntityView, opener?: HTMLElement | null) {
    // An uncertain original inspection must settle before another Open can replace it.
    if (current.current?.inspection) return;
    stopFollowing();
    const now = latest.current;
    if (!entity.storage || !now.view?.access?.scope || !now.connected) return;
    const value: Attempt = {
      token: ++sequence.current,
      scope: now.view.access.scope,
      entityId: entity.id,
      containerId: entity.storage.containerId,
      name: entity.name,
      geometry: geometry(entity),
      placementRevision: entity.storage.placementRevision,
      geometryRevision: now.view.map.spatial.revision,
      opener,
      phase: 'checking',
      message: 'Checking access…',
    };
    retain(value);
    void inspectAccess(value, false);
  }
  function retry() {
    const entity = latest.current.view?.entities.find(
      (entry) => entry.id === current.current?.entityId,
    );
    if (entity) open(entity, current.current?.opener);
  }
  async function stopMovement(value: Attempt) {
    if (!value.movement?.actionId || !sameScope(value)) return;
    read.current?.abort();
    const cancelled: Attempt = {
      ...value,
      cancelRequested: true,
      phase: 'checking',
      message: 'Stopping this walk…',
    };
    retain(cancelled);
    const result = await latest.current.dispatch({
      id: 'stop-container-walk',
      label: 'Stop walking',
      enabled: true,
      command: { type: 'cancel', expectedActionId: value.movement.actionId },
    });
    if (!sameScope(value)) return;
    if (result.code === 'unconfirmed')
      retain({
        ...cancelled,
        phase: 'unknown',
        message: 'The stop could not be confirmed. The walk will be confirmed automatically.',
      });
    else stopFollowing();
  }
  function cancel() {
    const value = current.current;
    if (value?.inspection) {
      retain({
        ...value,
        cancelRequested: true,
        message: 'Waiting for the original inspection result…',
      });
      if (value.phase === 'unknown') void checkResult();
      return;
    }
    if (!value?.movement) return stopFollowing();
    if (value.cancelRequested && value.phase === 'checking') return;
    read.current?.abort();
    const cancelled: Attempt = {
      ...value,
      cancelRequested: true,
      message: 'Cancelling the opening. Waiting for the original walk result…',
    };
    retain(cancelled);
    if (value.movement.actionId) void stopMovement(cancelled);
    else if (value.phase === 'unknown') void checkResult();
  }
  useEffect(() => {
    const original = pendingRequest<Attempt>(requestKey);
    if (!original || !view?.access?.scope) {
      if (owner.current !== requestKey) {
        current.current = null;
        setOpening(null);
        owner.current = requestKey;
      }
      return;
    }
    sequence.current = Math.max(sequence.current, original.token);
    if (
      connected &&
      (owner.current !== requestKey ||
        original.scope !== view.access.scope ||
        original.phase === 'checking')
    ) {
      retain({
        ...original,
        scope: view.access.scope,
        phase: original.inspection || original.movement ? 'unknown' : original.phase,
      });
    }
  }, [requestKey, view?.access?.scope, connected]);
  useAutomaticReconciliation(
    opening &&
      ['unknown', 'checking'].includes(opening.phase) &&
      (opening.inspection || opening.movement)
      ? JSON.stringify([requestKey, view?.access?.scope, opening.token])
      : undefined,
    connected,
    opening?.phase !== 'unknown',
    checkResult,
  );
  useEffect(() => {
    const value = current.current;
    if (!value) return;
    if (!connected) {
      read.current?.abort();
      return;
    }
    if (view?.access?.scope !== value.scope) return;
    const target = view.entities.find((entity) => entity.id === value.entityId);
    if (
      !target ||
      target.storage?.containerId !== value.containerId ||
      target.storage.placementRevision !== value.placementRevision ||
      view.map.spatial.revision !== value.geometryRevision ||
      geometry(target) !== value.geometry
    ) {
      if (value.inspection) {
        if (value.phase !== 'unknown')
          retain({
            ...value,
            phase: 'unknown',
            message: 'The container changed. Confirming the previous inspection automatically.',
          });
      } else if (value.phase !== 'blocked')
        blocked(value, 'The container moved or is no longer visible. Open it again.');
      return;
    }
    if (value.phase === 'walking') examineMovement(value, view);
  }, [view, connected]);
  useEffect(
    () => () => {
      read.current?.abort();
      current.current = null;
    },
    [],
  );
  return {
    opening,
    openContainer,
    open,
    stopFollowing,
    cancel,
    retry,
    checkResult,
    walk: () => {
      if (current.current?.phase === 'out-of-reach') void inspectAccess(current.current, true);
    },
  };
}

export function ContainerOpening({
  state,
  paused,
}: {
  state: ReturnType<typeof useContainerOpening>;
  paused: boolean;
}) {
  const value = state.opening;
  if (!value) return null;
  return (
    <section className="ol-container-opening" aria-label={`Opening ${value.name}`}>
      <h3 className="ol-heading">{value.name}</h3>
      <p role="status">{value.message}</p>
      <div className="ol-actions">
        {value.phase === 'out-of-reach' && (
          <Button variant="primary" disabled={paused} onPress={state.walk}>
            Walk to and open
          </Button>
        )}
        {value.phase === 'blocked' && <Button onPress={state.retry}>Check access again</Button>}
        <Button
          variant="quiet"
          disabled={value.cancelRequested && value.phase === 'checking'}
          onPress={state.cancel}
        >
          {value.movement ? 'Stop walking' : 'Dismiss'}
        </Button>
      </div>
      {value.phase === 'out-of-reach' && paused && (
        <p className="ol-caption">Press Play to walk to this container.</p>
      )}
    </section>
  );
}
