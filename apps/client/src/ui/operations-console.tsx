import { JadeGlass, configureJadeGlass } from '../design-system/jade-glass';
import { useCallback, useEffect, useRef, useState } from 'react';
import type { AccessCapability, OperationsView, WorldOverview } from '@open-legend/protocol';
import { ACCESS_CAPABILITY_TEXT, worldClockText } from '@open-legend/protocol';
import { ClockPresentationProvider } from './event-time';
import {
  AccessError,
  SignInRequiredError,
  WorldCreationHostError,
  clearAccess,
  getOperations,
  logOut,
} from '../api';
import { Tab, TabList, TabPanel, Tabs } from 'react-aria-components';
import { Button, Section, Tag } from '../design-system/components';
import { LoadingIndicator } from '../design-system/loading';
import { isTheme } from '../design-system/themes';
import { EntryNotice } from './entry-notice';
import { useCheckpointOperation } from './checkpoint-operation';
import { GameSavesPanel } from './game-saves';
import { AssetReleaseControl } from './asset-release-control';
import { AccessSection } from './operations-access';
import { MaintenanceNotice } from './maintenance-notice';
import { MaintenanceSection } from './operations-maintenance';
import { usePreference } from '../preferences';
import { onToolLogout } from '../tool-session';
import './operations.css';

/** Characterless sessions poll instead of streaming: no presence, no control lease. */
const REFRESH_MS = 5_000;
const PAUSE_TEXT = {
  manual: 'Paused',
  away: 'Paused while players are away',
  storage: 'Paused: storage needs attention',
  maintenance: 'Paused for maintenance',
} as const;
const ENTRY_HEADINGS = {
  'signed-out': 'Sign in to World operations',
  forbidden: 'No access to World operations',
  failed: 'World operations could not connect',
  'awaiting-creation': 'Waiting for a world',
  'host-unavailable': 'World created. The host is unavailable.',
  ready: 'World operations',
} as const;

/** World operations for operators, spectators and creators; see
 * docs/projects/completed/multiplayer-entry-maintenance.md. */
export function OperationsConsole() {
  const [theme] = usePreference('open-legend:theme', 'gildmoss', isTheme);
  const [reduceMotion] = usePreference(
    'open-legend:reduce-motion',
    false,
    (value): value is boolean => typeof value === 'boolean',
  );
  useEffect(() => {
    // This route can open without mounting the character application.
    configureJadeGlass({ enabled: theme === 'gildmoss', reduceMotion });
    document.documentElement.dataset.theme = theme;
    document.documentElement.dataset.reduceMotion = String(reduceMotion);
    // This characterless projection carries no authored daylight policy.
    document.documentElement.dataset.lighting = 'day';
  }, [theme, reduceMotion]);
  const [view, setView] = useState<OperationsView | null>(null);
  const [error, setError] = useState('');
  const [entry, setEntry] = useState<keyof typeof ENTRY_HEADINGS>();
  const [refreshing, setRefreshing] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [updatedAt, setUpdatedAt] = useState<number>();
  const [task, setTask] = useState('overview');
  const latest = useRef(0);
  const inFlight = useRef<Promise<OperationsView | undefined>>(undefined);
  const awaitingAdoption = useRef(false);
  const read = useCallback(async () => {
    const request = ++latest.current;
    setRefreshing(true);
    try {
      const next = await getOperations();
      if (request !== latest.current) return;
      awaitingAdoption.current = false;
      setView(next);
      setError('');
      setEntry(undefined);
      setUpdatedAt(Date.now());
      return next;
    } catch (reason) {
      if (request !== latest.current) return;
      if (reason instanceof WorldCreationHostError) {
        // Checking a committed opening can retry runtime adoption. Leave the
        // next attempt to the operator instead of using the live-world poll.
        awaitingAdoption.current = reason.host.status !== 'ready';
        clearAccess();
        setView(null);
        setEntry(reason.host.status);
      } else if (reason instanceof AccessError) {
        clearAccess();
        setView(null);
        setEntry(reason instanceof SignInRequiredError ? 'signed-out' : 'forbidden');
      } else {
        setEntry('failed');
      }
      setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      inFlight.current = undefined;
      if (request === latest.current) setRefreshing(false);
    }
  }, []);
  // Polling, explicit refresh and result observers all need the same signed
  // baseline. A slow poll must neither start extra reads nor starve observers.
  const refresh = useCallback(() => (inFlight.current ??= read()), [read]);
  useEffect(() => {
    void refresh();
    const timer = setInterval(() => {
      if (!awaitingAdoption.current && document.visibilityState === 'visible') void refresh();
    }, REFRESH_MS);
    const unsubscribe = onToolLogout(() => {
      latest.current++;
      clearAccess();
      setView(null);
      setEntry('signed-out');
      setError('Sign in to continue.');
      setRefreshing(false);
    });
    return () => {
      unsubscribe();
      clearInterval(timer);
      latest.current++;
    };
  }, [refresh]);
  const checkpoint = useCheckpointOperation(
    view?.recovery && {
      ...view.recovery,
      scope: view.scope,
      worldId: view.worldId,
      canLoad: false,
    },
    refresh,
  );
  const checkingCreationHost =
    entry === 'awaiting-creation' || entry === 'host-unavailable' || entry === 'ready';
  const can = (capability: AccessCapability) => !!view?.capabilities.includes(capability);
  const selectedTask =
    (task === 'access' && !view?.access) ||
    (task === 'maintenance' && !can('create')) ||
    (task === 'checkpoints' && !checkpoint)
      ? 'overview'
      : task;
  return (
    <ClockPresentationProvider clock={view?.clock}>
      <div className="ol-root ol-operations" data-theme={theme}>
        <header className="ol-operations-head">
          <h1 className="ol-wordmark t-wordmark">OPEN LEGEND</h1>
          <span className="ol-heading">World operations</span>
          <div className="ol-operations-links">
            <a href="/">Open Legend</a>
            <a href="/cognition">Cognition Lab</a>
            {view?.actorId && can('create') && can('inspect') && (
              <a href="/?view=world-agent">World Agent</a>
            )}
            {view?.mode === 'oidc' && (
              <Button
                size="sm"
                variant="quiet"
                busy={loggingOut}
                onPress={() => {
                  setLoggingOut(true);
                  void logOut().catch((reason: unknown) => {
                    setLoggingOut(false);
                    setError(reason instanceof Error ? reason.message : String(reason));
                  });
                }}
              >
                Log Out
              </Button>
            )}
          </div>
        </header>
        <EntryNotice />
        {view && (
          <div className="ol-operations-notices">
            <MaintenanceNotice maintenance={view.maintenance} />
          </div>
        )}
        {!view ? (
          <main className="ol-card ol-operations-card ol-operations-entry">
            <JadeGlass identity="operations-console:ol-operations-card:ol-operations-entry:card:1" />
            <h2 className="ol-heading">{entry ? ENTRY_HEADINGS[entry] : 'World operations'}</h2>
            {error ? (
              <p role={checkingCreationHost ? 'status' : 'alert'}>{error}</p>
            ) : (
              <LoadingIndicator active={refreshing} label="Checking world access" />
            )}
            {entry === 'forbidden' && (
              <p>
                Ask the world operator to check this account’s access, or sign in with another
                account.
              </p>
            )}
            {entry === 'awaiting-creation' && (
              <p>
                Prepare and review an opening in the source world’s World Agent, then choose this
                host.
              </p>
            )}
            <div className="ol-operations-row">
              {entry === 'signed-out' ? (
                <a
                  className="ol-btn"
                  data-variant="primary"
                  href="/auth/login?returnTo=%2F%3Fview%3Doperations"
                >
                  Sign in
                </a>
              ) : (
                entry && (
                  <Button busy={refreshing} onPress={() => void refresh()}>
                    {checkingCreationHost
                      ? 'Check host again'
                      : entry === 'forbidden'
                        ? 'Check access again'
                        : 'Retry connection'}
                  </Button>
                )
              )}
              {entry === 'forbidden' && (
                <a href="/auth/login?change-account=true&returnTo=%2F%3Fview%3Doperations">
                  Change account
                </a>
              )}
            </div>
          </main>
        ) : (
          <main className="ol-operations-workspace">
            <section
              className="ol-card ol-operations-card ol-operations-summary"
              aria-label="World and account status"
            >
              <JadeGlass identity="operations-console:ol-operations-card:ol-operations-summary:card:2" />
              <div>
                <h2 className="ol-heading">World status</h2>
                <p className="ol-operations-clock">
                  {worldClockText(view.clock.seconds, view.clock.offsetHours, view.clock.dayLabel)}{' '}
                  ·{' '}
                  {view.clock.paused
                    ? PAUSE_TEXT[view.clock.pauseReason ?? 'manual']
                    : `Running at ${view.clock.speed}×`}
                </p>
                <p className="ol-muted">
                  {view.actorId
                    ? 'Open the Open Legend desktop app to play your character.'
                    : 'This account has no character here. Viewing operations does not control a character or keep the world running.'}
                </p>
              </div>
              <div className="ol-operations-summary-actions">
                <Button size="sm" variant="quiet" busy={refreshing} onPress={() => void refresh()}>
                  Refresh world status
                </Button>
                {updatedAt && (
                  <span className="ol-caption">
                    Updated {new Date(updatedAt).toLocaleTimeString()}
                  </span>
                )}
                <details>
                  <summary>World and account details</summary>
                  <p className="ol-caption">World: {view.worldId}</p>
                  <p className="ol-caption">Account: {view.accountId}</p>
                </details>
              </div>
              {error && (
                <p role="alert">
                  World status could not refresh. The previous view remains visible. {error}
                </p>
              )}
            </section>
            <Tabs
              key={JSON.stringify([view.worldId, view.accountId])}
              className="ol-operations-tabs"
              selectedKey={selectedTask}
              onSelectionChange={(key) => setTask(String(key))}
            >
              <TabList aria-label="World operations tasks" className="ol-operations-task-list">
                <Tab id="overview" className="ol-operations-task ol-navigation-tab">
                  <span>Overview and access</span>
                </Tab>
                {view.access && (
                  <Tab id="access" className="ol-operations-task ol-navigation-tab">
                    <span>People and invitations</span>
                  </Tab>
                )}
                {can('create') && (
                  <Tab id="maintenance" className="ol-operations-task ol-navigation-tab">
                    <span>Maintenance</span>
                  </Tab>
                )}
                {checkpoint && (
                  <Tab id="checkpoints" className="ol-operations-task ol-navigation-tab">
                    <span>Checkpoints</span>
                  </Tab>
                )}
              </TabList>
              <TabPanel id="overview" className="ol-operations-task-panel" shouldForceMount>
                <div className="ol-operations-grid">
                  <section className="ol-card ol-operations-card">
                    <JadeGlass identity="operations-console:ol-operations-card:card:3" />
                    <Section title="Your permitted tasks">
                      <p>
                        These permissions belong to this account in this world. Opening a tab does
                        not perform an operation.
                      </p>
                      <ul className="ol-operations-tags" aria-label="Granted operations">
                        {view.capabilities.map((capability) => (
                          <li key={capability}>
                            <Tag>{ACCESS_CAPABILITY_TEXT[capability]}</Tag>
                          </li>
                        ))}
                      </ul>
                    </Section>
                    {view.recovery && (
                      <Section title="World artwork">
                        <AssetReleaseControl
                          key={view.recovery.recoveryScope}
                          scope={view.scope}
                          recovery={view.recovery}
                          selected={view.presentationRelease}
                          revision={view.presentationReleaseRevision ?? 0}
                          refresh={refresh}
                        />
                      </Section>
                    )}
                  </section>
                  <section
                    className="ol-card ol-operations-card"
                    aria-label="Public world overview"
                  >
                    <JadeGlass identity="operations-console:ol-operations-card:card:4" />
                    <Section title="Public world overview">
                      <p className="ol-caption">
                        A read-only map of broad categories. It does not show private names,
                        possessions, speech or character knowledge.
                      </p>
                      {view.overview ? (
                        <OverviewMap overview={view.overview} />
                      ) : (
                        <p>
                          This account does not have access to the public map. Its permitted world
                          status is shown above.
                        </p>
                      )}
                    </Section>
                  </section>
                </div>
              </TabPanel>
              {view.access && (
                <TabPanel
                  id="access"
                  className="ol-operations-task-panel ol-card ol-operations-card"
                  shouldForceMount
                >
                  <JadeGlass identity="operations-console:ol-operations-task-panel:ol-operations-card:card:5" />
                  <AccessSection
                    view={view}
                    access={view.access}
                    describe={(capability) => ACCESS_CAPABILITY_TEXT[capability]}
                    onChanged={() => void refresh()}
                  />
                </TabPanel>
              )}
              {can('create') && (
                <TabPanel
                  id="maintenance"
                  className="ol-operations-task-panel ol-card ol-operations-card"
                  shouldForceMount
                >
                  <JadeGlass identity="operations-console:ol-operations-task-panel:ol-operations-card:card:6" />
                  <MaintenanceSection
                    current={
                      view.maintenance?.status === 'scheduled' ||
                      view.maintenance?.status === 'active'
                        ? view.maintenance
                        : undefined
                    }
                    history={view.maintenanceHistory ?? []}
                    onChanged={() => void refresh()}
                  />
                </TabPanel>
              )}
              {checkpoint && (
                <TabPanel
                  id="checkpoints"
                  className="ol-operations-task-panel ol-card ol-operations-card"
                  shouldForceMount
                >
                  <JadeGlass identity="operations-console:ol-operations-task-panel:ol-operations-card:card:7" />
                  <GameSavesPanel
                    key={JSON.stringify([
                      checkpoint.access.recoveryScope,
                      checkpoint.access.timeline,
                    ])}
                    operation={checkpoint}
                    visible={selectedTask === 'checkpoints'}
                  />
                </TabPanel>
              )}
            </Tabs>
          </main>
        )}
      </div>
    </ClockPresentationProvider>
  );
}

const CATEGORY_TEXT = {
  person: 'People',
  animal: 'Animals',
  resource: 'Resources',
  fire: 'Fires',
  object: 'Objects',
} as const;

/** Top-down public map. Terrain rows merge equal neighbouring tiles to bound DOM size. */
function OverviewMap({ overview }: { overview: WorldOverview }) {
  const counts = new Map<keyof typeof CATEGORY_TEXT, number>();
  for (const body of overview.bodies)
    counts.set(body.category, (counts.get(body.category) ?? 0) + 1);
  const summary = [...counts].map(([category, count]) => `${CATEGORY_TEXT[category]}: ${count}`);
  return (
    <>
      <svg
        className="ol-overview-map"
        viewBox={`0 0 ${overview.map.width} ${overview.map.height}`}
        role="img"
        aria-label={`Public world map. ${summary.join(', ') || 'No visible bodies'}.`}
      >
        {overview.map.tiles.flatMap((row, z) => {
          const runs: Array<{ x: number; width: number; terrain: string }> = [];
          row.forEach((terrain, x) => {
            const last = runs.at(-1);
            if (last?.terrain === terrain) last.width++;
            else runs.push({ x, width: 1, terrain });
          });
          return runs.map((run) => (
            <rect
              key={`${z}:${run.x}`}
              x={run.x}
              y={z}
              width={run.width}
              height={1}
              data-terrain={run.terrain}
              fill={overview.map.terrain[run.terrain]?.presentation.overviewColor}
            />
          ));
        })}
        {overview.bodies.map((body, index) => (
          <circle
            key={index}
            cx={body.x + 0.5}
            cy={body.z + 0.5}
            r={body.category === 'person' ? 0.6 : 0.4}
            data-category={body.category}
          />
        ))}
      </svg>
      <ul className="ol-overview-legend">
        {(Object.keys(CATEGORY_TEXT) as Array<keyof typeof CATEGORY_TEXT>).map((category) => (
          <li key={category}>
            <svg viewBox="0 0 2 2" aria-hidden="true">
              <circle cx={1} cy={1} r={0.8} data-category={category} />
            </svg>
            {CATEGORY_TEXT[category]} {counts.get(category) ?? 0}
          </li>
        ))}
      </ul>
      {overview.omitted > 0 && (
        <p className="ol-muted">{overview.omitted} further bodies are not drawn.</p>
      )}
    </>
  );
}
