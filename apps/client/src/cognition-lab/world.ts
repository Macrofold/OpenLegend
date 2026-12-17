import { useCallback, useEffect, useRef, useState } from 'react';
import type { GamePatch, GameView } from '@open-legend/protocol';
import {
  AccessError,
  SignInRequiredError,
  LabUnavailableError,
  acceptAccess,
  applyGamePatch,
  clearAccess,
  eventsUrl,
  getOperations,
  getState,
  invalidateStreamAccess,
  startPresence,
} from '../api';
import { useAutomaticReconciliation } from '../ui/use-automatic-reconciliation';
import { useCheckpointOperation } from '../ui/checkpoint-operation';
import { browserSubscription } from '../browser-network';
import { onToolLogout } from '../tool-session';

/** Reading a Lab view opens no control or presence. The native event stream creates presence only for the explicit controller. */
export function useLabWorld() {
  const [view, setView] = useState<GameView>();
  const [error, setError] = useState('');
  const [current, setCurrent] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const [signedOut, setSignedOut] = useState(false);
  const [reconnecting, setReconnecting] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [revision, setRevision] = useState(0);
  const latest = useRef<GameView | undefined>(undefined);
  const opened = useRef(false);
  const refresh = useCallback(() => setRevision((value) => value + 1), []);
  const withdraw = useCallback((message: string, interrupted = false) => {
    if (interrupted) {
      if (latest.current) invalidateStreamAccess(latest.current);
    } else {
      clearAccess();
      opened.current = false;
    }
    latest.current = undefined;
    setView(undefined);
    setCurrent(false);
    setError(message);
    setReconnecting(interrupted);
  }, []);
  useAutomaticReconciliation('lab-stream', reconnecting, connecting || current, async () =>
    refresh(),
  );
  const checkpoint = useCheckpointOperation(
    view?.checkpoint && { ...view.checkpoint, worldId: view.worldId },
    getOperations,
    () => withdraw('Reconnecting to the current Lab world…', true),
  );
  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    let awaitingStream = reconnecting;
    const show = (next: GameView) => {
      if (signal.aborted) return;
      acceptAccess(next);
      opened.current = true;
      setUnavailable(false);
      setSignedOut(false);
      latest.current = next;
      setView(next);
      setCurrent(true);
      setError('');
    };
    setCurrent(false);
    setConnecting(true);
    void getState(signal)
      .then((next) => {
        show(next);
        if (signal.aborted || !next.access) return;
        const connection = browserSubscription(
          eventsUrl(next),
          signal,
          'game',
          (frame, context) => {
            context.throwIfStopped();
            if (signal.aborted || !latest.current) return;
            if (awaitingStream) {
              setReconnecting(false);
              awaitingStream = false;
            }
            if (frame.kind === 'comment') return;
            if (frame.event === 'patch')
              show(applyGamePatch(latest.current, JSON.parse(frame.data) as GamePatch));
            else if (frame.event === 'reset') show(JSON.parse(frame.data) as GameView);
            else if (frame.event === 'access-changed' || frame.event === 'timeline-changed') {
              withdraw('Reconnecting to the current Lab world…', true);
            }
          },
        );
        void connection.done
          .then((result) => {
            if (signal.aborted) return;
            const status =
              result.reason === 'connection_failed' && result.failure.kind === 'http_status'
                ? result.failure.status
                : undefined;
            if (status === 401) {
              setSignedOut(true);
              withdraw('Sign in to open the Lab.');
            } else {
              // A stream may refuse its obsolete scope during replacement.
              // Only a fresh signed state can establish the current owner.
              withdraw('Reconnecting to the Lab…', true);
            }
          })
          .catch(() => {
            if (!signal.aborted) withdraw('Reconnecting to the Lab…', true);
          });
      })
      .catch((reason) => {
        if (signal.aborted) return;
        const needsSetup = reason instanceof LabUnavailableError && !opened.current;
        setUnavailable(needsSetup);
        setSignedOut(reason instanceof SignInRequiredError);
        withdraw(
          reason instanceof Error ? reason.message : 'The Lab could not be opened.',
          !(reason instanceof AccessError || needsSetup),
        );
      })
      .finally(() => {
        if (!signal.aborted) setConnecting(false);
      });
    const unsubscribe = onToolLogout(() => {
      setSignedOut(true);
      withdraw('Sign in to open the Lab.');
      controller.abort();
    });
    return () => {
      controller.abort();
      unsubscribe();
    };
  }, [revision, withdraw]);
  const controllingScope = current && view?.access?.controlling ? view.access.scope : undefined;
  useEffect(
    () => (controllingScope ? startPresence(controllingScope) : undefined),
    [controllingScope],
  );
  return { view, error, current, refresh, unavailable, signedOut, checkpoint };
}
