import { useCallback, useEffect, useRef, useState } from 'react';
import type { GameView } from '@open-legend/protocol';
import {
  AccessError,
  SignInRequiredError,
  acceptAccess,
  changeToolControl,
  clearAccess,
  getOperations,
  getState,
  invalidateStreamAccess,
  logOut,
  onToolAccessChanged,
  startPresence,
} from '../api';
import { Button } from '../design-system/components';
import { LoadingIndicator } from '../design-system/loading';
import { usePlayerAiUsage } from '../player-ai-usage';
import { onToolLogout } from '../tool-session';
import { ClockPresentationProvider } from './event-time';
import { WorldAgent } from './world-agent';
import { EntryNotice } from './entry-notice';
import { RecipeDetails } from './recipe-details';
import { WorldAuthoringTools } from './world-authoring-tools';
import './world-agent-console.css';

const signIn = '/auth/login?returnTo=%2F%3Fview%3Dworld-agent';

export function WorldAgentConsole() {
  const [view, setView] = useState<GameView>();
  const selected = useRef<GameView | undefined>(undefined);
  const active = useRef<AbortController | undefined>(undefined);
  const [error, setError] = useState('');
  const [signedOut, setSignedOut] = useState(false);
  const [busy, setBusy] = useState(false);
  const [connected, setConnected] = useState(false);
  const refresh = useCallback(async (force = false) => {
    if (active.current) {
      if (!force) return;
      active.current.abort();
    }
    const controller = new AbortController();
    active.current = controller;
    try {
      const access = await getOperations(controller.signal, 'authoring');
      controller.signal.throwIfAborted();
      if (
        !access.actorId ||
        !access.capabilities.includes('create') ||
        !access.capabilities.includes('inspect')
      )
        throw new AccessError(
          'World Agent requires an assigned character with Create and Inspect access.',
        );
      if (force || selected.current?.access?.scope !== access.scope) {
        setConnected(false);
        const next = await getState(controller.signal);
        controller.signal.throwIfAborted();
        if (next.access?.scope !== access.scope)
          throw new AccessError('Your world access changed.');
        acceptAccess(next);
        selected.current = next;
        setView(next);
      }
      setSignedOut(false);
      setError('');
      setConnected(true);
    } catch (failure) {
      if (controller.signal.aborted) return;
      if (failure instanceof AccessError) {
        clearAccess();
        selected.current = undefined;
        setView(undefined);
      }
      setConnected(false);
      setSignedOut(failure instanceof SignInRequiredError);
      setError(failure instanceof AccessError ? failure.message : 'World Agent could not connect.');
    } finally {
      if (active.current === controller) active.current = undefined;
    }
  }, []);
  useEffect(() => {
    function visibleRefresh() {
      if (document.visibilityState === 'visible') void refresh();
    }
    void refresh();
    const timer = setInterval(visibleRefresh, 5000);
    document.addEventListener('visibilitychange', visibleRefresh);
    function signedOut() {
      active.current?.abort();
      clearAccess();
      selected.current = undefined;
      setView(undefined);
      setConnected(false);
      setSignedOut(true);
      setError('Sign in to open World Agent.');
    }
    const unsubscribe = onToolLogout(signedOut);
    const unsubscribeScope = onToolAccessChanged((change) => {
      if (change === 'signed-out') {
        signedOut();
        return;
      }
      // A poll sent before the denial can still contain the old grant. Withdraw
      // its facts now and keep drafts until the fresh view proves their owner.
      if (selected.current) invalidateStreamAccess(selected.current);
      selected.current = undefined;
      setView(undefined);
      setConnected(false);
      setError('');
      void refresh(true);
    });
    return () => {
      active.current?.abort();
      clearInterval(timer);
      document.removeEventListener('visibilitychange', visibleRefresh);
      unsubscribe();
      unsubscribeScope();
    };
  }, [refresh]);
  const controllingScope = connected && view?.access?.controlling ? view.access.scope : undefined;
  useEffect(
    () => (controllingScope ? startPresence(controllingScope) : undefined),
    [controllingScope],
  );
  async function changeControl() {
    if (!view?.access || busy || !connected) return;
    setBusy(true);
    try {
      const { controlling, controlledElsewhere } = view.access;
      await changeToolControl(
        view,
        controlling ? 'release' : controlledElsewhere ? 'replace' : 'acquire',
      );
      await refresh(true);
    } catch (failure) {
      void refresh();
      setError(
        failure instanceof Error ? failure.message : 'Character control could not be confirmed.',
      );
    } finally {
      setBusy(false);
    }
  }
  const controlLabel = view?.access?.controlling
    ? 'Release character control'
    : view?.access?.controlledElsewhere
      ? 'Take control from the other session'
      : 'Take character control';
  return (
    <ClockPresentationProvider clock={view?.clock}>
      <div className="ol-root ol-operations ol-world-agent-console" data-theme="gildmoss">
        <header className="ol-operations-head">
          <h1 className="ol-heading">World Agent</h1>
          <nav className="ol-operations-links" aria-label="Open Legend tools">
            <a href="/">Open Legend</a>
            <a href="/?view=operations">World operations</a>
            {view?.access?.mode === 'oidc' && (
              <Button
                variant="quiet"
                onPress={() =>
                  void logOut().catch(() => setError('Sign-out could not be confirmed.'))
                }
              >
                Log out
              </Button>
            )}
          </nav>
        </header>
        <EntryNotice />
        {error && <p role="alert">{error}</p>}
        {!view ? (
          signedOut ? (
            <a href={signIn}>Sign in</a>
          ) : error ? (
            <Button onPress={() => void refresh()}>Check access again</Button>
          ) : (
            <LoadingIndicator active label="Checking World Agent access" />
          )
        ) : (
          <main>
            <div className="ol-agent-console-toolbar">
              <Button
                variant="secondary"
                disabled={!connected}
                busy={busy}
                onPress={() => void changeControl()}
              >
                {controlLabel}
              </Button>
            </div>
            <AgentWorkspace
              key={JSON.stringify([
                view.worldId,
                view.saveTimeline,
                view.access?.privateDraftScope,
              ])}
              view={view}
              connected={connected}
              refresh={() => void refresh(true)}
            />
          </main>
        )}
      </div>
    </ClockPresentationProvider>
  );
}

function AgentWorkspace({
  view,
  connected,
  refresh,
}: {
  view: GameView;
  connected: boolean;
  refresh(): void;
}) {
  const [task, setTask] = useState<'author' | 'inspect' | 'invent' | 'tools'>('author');
  const [policy, setPolicy] = useState(0);
  const [recipe, setRecipe] = useState<string>();
  const usage = usePlayerAiUsage(view.access?.scope, connected && task === 'invent', '');
  const selected = view.recipes.find((entry) => entry.id === recipe);
  return (
    <>
      <div className="ol-creator-views" aria-label="World authoring tasks">
        <Button variant="quiet" aria-pressed={task === 'author'} onPress={() => setTask('author')}>
          Conversations
        </Button>
        <Button variant="quiet" aria-pressed={task === 'invent'} onPress={() => setTask('invent')}>
          Inventions
        </Button>
        {view.access?.canInspectWorld && (
          <Button
            variant="quiet"
            aria-pressed={task === 'inspect'}
            onPress={() => setTask('inspect')}
          >
            Inspect world
          </Button>
        )}
        {(view.godMode || view.access?.canEditPersonMemory) && (
          <Button variant="quiet" aria-pressed={task === 'tools'} onPress={() => setTask('tools')}>
            Creator tools
          </Button>
        )}
      </div>
      {task === 'tools' ? (
        <WorldAuthoringTools view={view} connected={connected} refresh={refresh} />
      ) : (
        <WorldAgent
          mode={task}
          worldId={view.worldId}
          actorId={view.player.id}
          accessScope={view.access?.privateDraftScope ?? ''}
          requestScope={view.access?.scope ?? ''}
          inspectionScope={JSON.stringify([view.access?.scope, view.historyEpoch])}
          allowanceLimitUsd={view.ai.allowanceLimitUsd}
          usage={usage}
          enabled={task === 'inspect' ? view.access?.canInspectWorld : true}
          controlling={connected && !!view.access?.controlling}
          saveTimeline={view.saveTimeline}
          inventionSeed={null}
          visible
          recipes={view.recipes}
          browseRecipe={setRecipe}
          connected={connected}
          conditionPolicyRevision={policy}
          onStatusPolicyChanged={() => setPolicy((value) => value + 1)}
        />
      )}
      {task === 'invent' && selected && <RecipeDetails recipe={selected} />}
    </>
  );
}
