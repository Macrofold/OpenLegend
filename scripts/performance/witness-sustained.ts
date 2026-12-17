import assert from 'node:assert/strict';
import { execFileSync, fork, spawn, type ChildProcess } from 'node:child_process';
import { createHash } from 'node:crypto';
import { once } from 'node:events';
import { createReadStream, readFileSync } from 'node:fs';
import { mkdir, mkdtemp, realpath, symlink, writeFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { basename, dirname, isAbsolute, join, relative, resolve, sep } from 'node:path';
import { performance } from 'node:perf_hooks';
import { setTimeout as delay } from 'node:timers/promises';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { digest } from '../../apps/server/src/content-digest.js';
import { AuthorityRepository } from '../../apps/server/src/authority.js';
import { prepareWorldForStartup } from '../../apps/server/src/initial-world-preparation.js';
import { IntegrationValues } from '../../apps/server/src/integration-values.js';
import { PostgresDatabase } from '../../apps/server/src/postgres.js';
import { entityValues } from '../../packages/domain/src/entity-collection.js';
import { initializeCollisionRuntime } from '../../packages/spatial/src/rapier.js';
import type { GameView, SpeechMapPreview } from '@open-legend/protocol';
import { createDisposableDatabase } from '../disposable-postgres.mjs';
import { externalDirectory } from '../model-files.js';
import { writeRustGameServerStorage } from '../rust-game-server-storage.js';
import { writeOpeningRecords } from '../rust-opening-records.js';
import {
  movementIntervalMs,
  movementOffsetMs,
  visibilityModes,
  visibilitySeconds,
  type SustainedClientMessage,
  type SustainedClientResult,
  type SustainedClientSettings,
  type SustainedPlayer,
} from './witness-sustained-client-contract.js';
import {
  assertWorkerPostgresDatabase,
  readVerifiedWorkerPostgres,
  readVerifiedWorkerSource,
} from './rust-profile/managed-postgres.js';
import { object, sha256, standardWorker } from './rust-profile/contract.js';
import { summarizeClock, type HealthProbe } from './witness-sustained-clock.js';
import {
  combatWindowSeconds,
  prepareSustainedCombat,
  savedCombatTerminals,
} from './witness-sustained-combat.js';
import { actorActivity, observeSaves } from './witness-sustained-saves.js';
import { stageSustainedDriver } from './witness-sustained-driver.js';
import { createSustainedHttp, type SustainedHttpWrite } from './witness-sustained-http.js';
import { createSustainedNormalOpening } from './witness-sustained-normal.js';
import {
  checkRecoveryMembers,
  prepareRecovery,
  recoveryEvidence,
} from './witness-sustained-recovery.js';
import { createSustainedCrowdOpening } from './witness-sustained-opening.js';

const [
  scenario,
  count,
  duration,
  output,
  executable,
  language,
  driver,
  variant,
  fitReceipt,
  fitReceiptSha256,
  ...extra
] = process.argv.slice(2);
const playerCount = Number(count);
const seconds = Number(duration);
const layout = variant === 'districts' ? variant : 'dense';
const combatArm =
  scenario === 'combat' && (variant === 'coarse' || variant === 'fitted') ? variant : undefined;
const recoveryArm =
  scenario === 'recovery' && (variant === 'on' || variant === 'off' || variant === 'removed')
    ? variant
    : undefined;
const visibilityMode =
  scenario === 'visibility' ? visibilityModes.find((mode) => mode === variant) : undefined;
const withSpeech = scenario === 'normal' || Boolean(recoveryArm);
if (
  (!withSpeech && !visibilityMode && scenario !== 'crowd' && scenario !== 'combat') ||
  (playerCount !== 1 && playerCount !== 25) ||
  !Number.isSafeInteger(seconds) ||
  seconds < 8 ||
  (recoveryArm ? playerCount !== 1 || (seconds !== 8 && seconds !== 750) : seconds > 300) ||
  !output ||
  !executable ||
  !language ||
  !driver ||
  (visibilityMode && seconds !== visibilitySeconds) ||
  (scenario === 'combat'
    ? !combatArm ||
      seconds !== combatWindowSeconds ||
      !fitReceipt ||
      !fitReceiptSha256 ||
      !sha256.test(fitReceiptSha256)
    : (!recoveryArm &&
        !visibilityMode &&
        variant !== undefined &&
        variant !== 'dense' &&
        (variant !== 'districts' || scenario !== 'crowd')) ||
      fitReceipt !== undefined ||
      fitReceiptSha256 !== undefined) ||
  extra.length
)
  throw new Error(
    'Usage: witness-sustained.ts normal|crowd 1|25 SECONDS NEW_OUTPUT RUST_EXECUTABLE LANGUAGE_DIR DRIVER_TAR_GZ [dense|districts], recovery 1 8|750 NEW_OUTPUT RUST_EXECUTABLE LANGUAGE_DIR DRIVER_TAR_GZ on|off|removed, combat 1|25 8 NEW_OUTPUT RUST_EXECUTABLE LANGUAGE_DIR DRIVER_TAR_GZ coarse|fitted FIT_RECEIPT FIT_RECEIPT_SHA256, or use benchmark:visibility for the managed visibility comparison.',
  );
const admin =
  process.env['OPENLEGEND_BUILD_DATABASE_ADMIN_URL'] ??
  process.env['OPEN_LEGEND_PROFILE_POSTGRES_URL'];
assert(admin, 'Supply the explicit loopback PostgreSQL administrative URL.');
const pgWitness = process.env['OPENLEGEND_JOB_POSTGRES_OWNERSHIP'];
const executionManifest = process.env['OPENLEGEND_VERIFICATION_MANIFEST'];
const managed = executionManifest ? await readVerifiedWorkerSource(executionManifest) : undefined;
let verifiedPostgres: Awaited<ReturnType<typeof readVerifiedWorkerPostgres>> | undefined;
const requiresWorker = Boolean(combatArm || recoveryArm || visibilityMode);
if (requiresWorker) {
  assert(managed && pgWitness, 'This case requires the managed worker and its owned database.');
  const hardware = object(managed.execution.hardware);
  const machine = object(managed.execution.machine);
  assert(
    hardware.instanceType === standardWorker.instanceType &&
      hardware.vcpus === standardWorker.vcpus &&
      machine.memoryMiB === standardWorker.memoryMiB &&
      process.platform === 'linux' &&
      process.arch === 'x64',
    'This case requires the standard worker.',
  );
  assertWorkerPostgresDatabase(new URL(admin));
  verifiedPostgres = await readVerifiedWorkerPostgres(pgWitness, managed.execution);
}
const requestedDirectory = resolve(output);
const directory = requiresWorker
  ? externalDirectory(
      join(await realpath(dirname(requestedDirectory)), basename(requestedDirectory)),
    )
  : requestedDirectory;
if (requiresWorker) {
  const fromSource = relative(await realpath(process.cwd()), directory);
  assert(
    isAbsolute(fromSource) || fromSource === '..' || fromSource.startsWith('..' + sep),
    'Managed results and fit exports belong outside the supervised source.',
  );
}
await mkdir(directory, { mode: 0o700 });
// Managed collection exports every file under results and rejects symlinks.
// The case supervisor owns cleanup of its private home, including failed runs.
const work = managed ? await mkdtemp(join(homedir(), 'sustained-')) : directory;
const driverDirectory = join(work, 'driver');
await mkdir(driverDirectory);
await stageSustainedDriver(driver, driverDirectory, {
  mounted: Boolean(visibilityMode),
  provider: withSpeech,
  resources: Boolean(pgWitness && managed),
});

const root = process.cwd();
const executablePath = await realpath(executable);
const executableHash = createHash('sha256');
for await (const bytes of createReadStream(executablePath)) executableHash.update(bytes);
const warmupSeconds = seconds < 60 ? 5 : 10;

const providerUsd = 0;
// Local play funds all actors from one session. Held NPC calls must leave
// room for Speak in the same way as the other loopback witness scenarios.
const fixtureAllowanceUsd = withSpeech ? 2 : 0;
const now = () => performance.timeOrigin + performance.now();
function bounded<T>(promise: Promise<T>, message: string, ms: number): Promise<T> {
  let timer: ReturnType<typeof setTimeout>;
  return Promise.race([
    promise,
    new Promise<never>((_, reject) => {
      timer = setTimeout(() => reject(Error(message)), ms);
    }),
  ]).finally(() => clearTimeout(timer));
}
function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((yes, no) => {
    resolve = yes;
    reject = no;
  });
  void promise.catch(() => {});
  return { promise, resolve, reject };
}

const accounts = Array.from({ length: playerCount }, (_, i) =>
  i === 0 ? 'local-player' : 'sustained-player-' + (i + 1),
);
await initializeCollisionRuntime();
const opening =
  scenario === 'crowd'
    ? { ...createSustainedCrowdOpening(playerCount, accounts, layout), constructionSeeds: [] }
    : createSustainedNormalOpening(playerCount, accounts);

const { world, playerIds, npcIds, animalIds, routes, rootObjectCount } = opening;
const combat = combatArm
  ? await prepareSustainedCombat(world, combatArm, fitReceipt!, fitReceiptSha256!)
  : undefined;
assert.equal(playerIds.length, playerCount);
const clockRatio = world.timePolicy?.normalGameSecondsPerSecond;
assert.equal(clockRatio, 60);
const constructionSeeds = opening.constructionSeeds;
const talkAt = withSpeech ? [4, 4.25, 4.5, 60, 120, 180, 240].filter((s) => s < seconds) : [];
const warmupMs = warmupSeconds * 1000;
const measuredMs = seconds * 1000;
function scheduledMovesBefore(index: number, relativeMs: number) {
  return combat
    ? 0
    : Math.max(0, Math.ceil((relativeMs - movementOffsetMs(index)) / movementIntervalMs));
}
const expectedWarm = playerIds.map((_, index) => scheduledMovesBefore(index, warmupMs));
const expectedMeasured = expectedWarm.map(
  (warm, index) => scheduledMovesBefore(index, warmupMs + measuredMs) - warm,
);
const report: Record<string, unknown> = {
  source:
    managed?.commit ?? execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim(),
  sourceCheckoutDirty: managed
    ? undefined
    : Boolean(execFileSync('git', ['status', '--porcelain'], { encoding: 'utf8' }).trim()),
  executableSha256: executableHash.digest('hex'),
  configuration: {
    scenario,
    visibilityMode,
    recoveryArm,
    layout: scenario === 'crowd' ? layout : undefined,
    seconds,
    warmupSeconds,
    movementMs: movementIntervalMs,
    talkAt,
    providerUsd,
    fixtureAllowanceUsd,
    baseGameSecondsPerRealSecond: clockRatio,
    playerCount,
    npcCount: npcIds.length,
    animalCount: animalIds.length,
    rootObjectCount,
    ...(combat
      ? {
          combat: {
            arm: combat.arm,
            targetId: combat.targetId,
            attackerId: playerIds[0],
            stationaryObservers: playerCount - 1,
            fitSha256: combat.selectedFitSha256,
            receiptSha256: combat.receiptSha256,
            ...combat.workload,
          },
        }
      : {}),
    expectedWarmMoves: expectedWarm.reduce((sum, count) => sum + count, 0),
    expectedMeasuredMoves: expectedMeasured.reduce((sum, count) => sum + count, 0),
    playerIds,
    npcIds,
    animalIds,
    routes: combat ? [] : routes,
  },
};
const reportFile = join(directory, 'result.json');
const writeReport = () =>
  writeFile(reportFile, JSON.stringify(report, null, visibilityMode ? 0 : 2));
const owned = await createDisposableDatabase(admin);
report['disposableDatabase'] = { ...owned.details, removed: false };
const database = new URL(owned.url);
database.searchParams.set('sslmode', 'disable');
let server: ChildProcess | undefined;
let client: ChildProcess | undefined;
let serverExit: Promise<unknown[]> | undefined;
let clientExit: Promise<unknown[]> | undefined;
let operatorHttp: ReturnType<typeof createSustainedHttp> | undefined;
let observer: PostgresDatabase | undefined;
let provider:
  | {
      certPath: string;
      close(): Promise<void>;
      summary(): { heldRequests: number; exchanges: unknown[]; problems: unknown[] };
    }
  | undefined;
let stdout = '';
let stderr = '';
let clientStderr = '';
let stoppingFixture = false;
const interrupt = new AbortController();
const stop = () => interrupt.abort(Error('Fixture interrupted'));
process.once('SIGINT', stop);
process.once('SIGTERM', stop);
const interrupted = new Promise<never>((_, reject) =>
  interrupt.signal.addEventListener('abort', () => reject(interrupt.signal.reason), { once: true }),
);
void interrupted.catch(() => {});
const measurement = new AbortController();
const measurementSignal = AbortSignal.any([interrupt.signal, measurement.signal]);
const until = async (at: number) => {
  while (now() < at) await delay(Math.max(1, at - now()), undefined, { signal: measurementSignal });
  measurementSignal.throwIfAborted();
};
const guarded = <T>(promise: Promise<T>) => Promise.race([promise, interrupted]);

try {
  const setupAt = now();
  const bindings = playerIds.map((actorId, index) => ({
    issuer: index === 0 ? 'https://local.openlegend.invalid' : 'https://fixture.openlegend.invalid',
    subject: accounts[index]!,
    accountId: accounts[index]!,
    actorId,
    capabilities:
      index === 0
        ? (['play', 'create', 'inspect', 'save', 'manage-access'] as const)
        : (['play'] as const),
  }));
  // The large startup validation is synchronous. Finish it before starting
  // the database adapter's connection deadline.
  const initial = prepareWorldForStartup(
    { world, speed: 1, manuallyPaused: true },
    new Map(bindings.map((binding) => [binding.actorId, binding.accountId])),
    constructionSeeds,
    false,
    [],
  );
  const seed = new PostgresDatabase(database.href);
  const tokens: string[] = [];
  try {
    await writeOpeningRecords(seed, initial, { constructionScope: 'ordinary' });
    await seed.transaction(async () => {
      const authority = new AuthorityRepository(seed);
      for (const binding of bindings) {
        await authority.provision(world.id, {
          ...binding,
          capabilities: [...binding.capabilities],
        });
        tokens.push((await authority.login(binding, Date.now(), 3_600_000)).token);
      }
      for (const permission of constructionSeeds) await authority.seedConstruction(permission);
      await new IntegrationValues(seed).put(
        'world-timeline:' + world.id,
        'eb0b4512-1bb7-431c-85ab-18065251efcd',
      );
    });
  } finally {
    await seed.close();
  }
  const release = join(work, 'release');
  await writeRustGameServerStorage(release, database.href, undefined, true, combat?.fitDirectory);
  await symlink(await realpath(language), join(release, 'language'));
  const providerSettings: { macrofoldUrl?: string; macrofoldKey?: string } = {};
  if (withSpeech) {
    const { startTypedProvider } = await import(
      pathToFileURL(join(driverDirectory, 'typed-provider.mts')).href
    );
    provider = await startTypedProvider({
      caseName: 'Sustained normal speech with held model requests',
      config: providerSettings,
      holdRequests: true,
    });
    assert.equal(new URL(providerSettings.macrofoldUrl!).hostname, '127.0.0.1');
  }
  // Choose the same observer slots in every arm. Solo shows real opening bodies
  // without adding controllers, changing the world, or selecting by distance.
  const roster = visibilityMode && [
    ...bindings.map(({ actorId, accountId }) => ({ actorId, accountId })),
    ...(playerCount === 1
      ? entityValues(world.entities)
          .filter((e) => e.kind === 'npc' || e.kind === 'animal')
          .slice(0, 24)
          .map(({ id }) => ({ actorId: id }))
      : []),
  ];
  const listening = deferred<string>();
  const launchAt = now();
  server = spawn(executablePath, ['serve', release], {
    env: {
      PATH: '/usr/bin:/bin',
      LANG: 'C.UTF-8',
      PORT: '0',
      OPEN_LEGEND_DATABASE_URL: database.href,
      OPEN_LEGEND_DATA_DIR: join(work, 'runtime'),
      OPEN_LEGEND_HOST: '127.0.0.1',
      OPEN_LEGEND_AUTH_MODE: 'local',
      ...(visibilityMode && {
        OPEN_LEGEND_DIAGNOSTIC_VISIBILITY: visibilityMode,
        OPEN_LEGEND_BENCHMARK_PLAYERS: JSON.stringify(roster),
        OPENLEGEND_VERIFICATION_MANIFEST: executionManifest,
        OPENLEGEND_FIXTURE_DATABASE_PREFIX: process.env['OPENLEGEND_FIXTURE_DATABASE_PREFIX'],
      }),
      AI_BUDGET_USD: provider ? String(fixtureAllowanceUsd) : '0',
      ...(provider && {
        MACROFOLD_API_KEY: providerSettings.macrofoldKey,
        MACROFOLD_BASE_URL: providerSettings.macrofoldUrl,
        SSL_CERT_FILE: provider.certPath,
        JEV_INPUT_USD_PER_MILLION: '0',
        JEV_CALL_RESERVE_USD: '0.005',
        MACROFOLD_RUN_MAX_USD: '0.25',
        EMBEDDING_CALL_RESERVE_USD: '0.01',
      }),
    },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  server.on('error', listening.reject);
  server.stdout!.on('data', (bytes: Buffer) => {
    stdout = (stdout + bytes).slice(-64_000);
    const address = /OpenLegend listening on (127\.0\.0\.1:\d+)\n/.exec(stdout)?.[1];
    if (address) listening.resolve('http://' + address);
  });
  server.stderr!.on('data', (bytes: Buffer) => {
    stderr = (stderr + bytes).slice(-64_000);
  });
  serverExit = once(server, 'close');
  void serverExit.then(
    (outcome) => listening.reject(Error('Server exited at startup: ' + JSON.stringify(outcome))),
    listening.reject,
  );
  const base = await guarded(
    bounded(listening.promise, 'Server did not open its listener', 120_000),
  );
  report['setup'] = { fixturePreparationMs: launchAt - setupAt, listenMs: now() - launchAt };
  observer = new PostgresDatabase(database.href, true);
  const saves = observeSaves(observer, world.id, now);
  const actors = [...playerIds, ...npcIds, ...animalIds];
  const initialSave = await saves.activity(actors);

  const http = (operatorHttp = createSustainedHttp(base, 'sustained-workload-operator', 4, 25_000));
  const operatorSession = { cookie: 'ol_session=' + tokens[0], clientId: 'sustained-tab-0' };
  async function operatorRequest<T>(
    path: string,
    write?: SustainedHttpWrite,
    signal = interrupt.signal,
  ): Promise<T> {
    const { status, result } = await http.request<T>(operatorSession, path, write, signal);
    assert(status >= 200 && status < 300, path + ' ' + status + ' ' + JSON.stringify(result));
    return result;
  }
  const resourceSamples: Array<{ scheduledAt: number; at: number } & Record<string, unknown>> = [];
  const resourceErrors: { scheduledAt: number; error: string }[] = [];
  let resources: { ticksPerSecond: number; sample(scheduledAt: number): void } | undefined;
  let resourceUnavailable: string | undefined = 'No verified managed PostgreSQL ownership receipt.';
  if (pgWitness && managed) {
    try {
      assertWorkerPostgresDatabase(database);
      const { cgroup } =
        verifiedPostgres ?? (await readVerifiedWorkerPostgres(pgWitness, managed.execution));
      const pgRoot = '/sys/fs/cgroup' + cgroup;
      const accounting = await import(
        pathToFileURL(join(driverDirectory, 'linux-process-accounting.mjs')).href
      );
      const caseGroup: string = accounting.caseCgroup();
      assert(
        pgRoot !== caseGroup &&
          !pgRoot.startsWith(caseGroup + '/') &&
          !caseGroup.startsWith(pgRoot + '/'),
        'PostgreSQL and case resource scopes must be separate.',
      );
      const ticksPerSecond = Number(execFileSync('getconf', ['CLK_TCK']));
      const pageBytes = Number(execFileSync('getconf', ['PAGESIZE']));
      assert(ticksPerSecond > 0 && pageBytes > 0, 'Process accounting units are unavailable.');
      resources = {
        ticksPerSecond,
        sample(scheduledAt) {
          const at = now();
          const owners = accounting.sampleProcessOwners(caseGroup, pageBytes, {
            application: server!.pid,
            browser: client!.pid,
            harness: process.pid,
          });
          if (recoveryArm)
            checkRecoveryMembers(owners.application.members, server!.pid!, executablePath);
          else
            assert(
              owners.application?.members.length === 1,
              'The sampled server must remain a standalone process.',
            );
          const cpuMicroseconds = Number(
            /^usage_usec (\d+)$/m.exec(readFileSync(join(pgRoot, 'cpu.stat'), 'utf8'))?.[1],
          );
          const memoryBytes = Number(readFileSync(join(pgRoot, 'memory.current'), 'utf8'));
          assert(Number.isFinite(cpuMicroseconds) && Number.isFinite(memoryBytes));
          resourceSamples.push({
            scheduledAt,
            at,
            ...owners,
            postgres: { cpuMicroseconds, memoryBytes },
            concurrentServerPostgresBytes: owners.application.rss + memoryBytes,
          });
        },
      };
      resourceUnavailable = undefined;
    } catch (error) {
      resourceUnavailable = String(error);
    }
  }
  report['resources'] = {
    available: Boolean(resources),
    unavailableReason: resourceUnavailable,
    ticksPerSecond: resources?.ticksPerSecond,
    samples: resourceSamples,
    errors: resourceErrors,
  };
  if (combat || visibilityMode)
    assert(resources, resourceUnavailable ?? 'Process accounting is unavailable.');

  const players: SustainedPlayer[] = bindings.map((binding, index) => ({
    accountId: binding.accountId,
    actorId: binding.actorId,
    cookie: 'ol_session=' + tokens[index],
    clientId: 'sustained-tab-' + index,
    destinations: combat ? [] : routes[index]!,
  }));
  const booted = deferred<void>();
  const ready = deferred<string[]>();
  const clockStarted = deferred<{ receivedAt: number; gameSeconds: number }>();
  const finished = deferred<SustainedClientResult>();
  const offeredEnd = deferred<{ offeredAtUnixMs: number; observedAtUnixMs: number }>();
  client = fork(fileURLToPath(new URL('./witness-sustained-client.ts', import.meta.url)), [], {
    execArgv: ['--import', 'tsx'],
    stdio: ['ignore', 'ignore', 'pipe', 'ipc'],
    env: { PATH: process.env['PATH'], TSX_TSCONFIG_PATH: join(root, 'tsconfig.json') },
  });
  client.on('message', (message: SustainedClientMessage) => {
    if ('booted' in message) booted.resolve();
    else if ('ready' in message) ready.resolve(message.commandEpochs);
    else if ('clockStarted' in message) clockStarted.resolve(message.clockStarted);
    else if ('result' in message) finished.resolve(message.result);
    else if ('offeredEnd' in message) offeredEnd.resolve(message.offeredEnd);
    else {
      report['firstStreamFailure'] ??= message.streamFailure;
      if (!startedOffering)
        clientFailure(Error('A signed stream closed before the workload started.'));
    }
  });
  function clientFailure(error: unknown) {
    for (const waiter of [booted, ready, clockStarted, finished, offeredEnd]) waiter.reject(error);
  }
  let startedOffering = false;
  void serverExit.then((outcome) => {
    if (stoppingFixture) return;
    if (!startedOffering) {
      clientFailure(
        Error('Rust server exited before the workload started: ' + JSON.stringify(outcome)),
      );
    } else if (client?.connected) {
      report['prematureServerExit'] = outcome;
      client.send({ stop: true });
    }
  }, clientFailure);
  client.on('error', clientFailure);
  client.stderr!.on('data', (bytes: Buffer) => {
    clientStderr = (clientStderr + bytes).slice(-64_000);
  });
  clientExit = once(client, 'close');
  void clientExit.then(([code, signal]) => {
    if (code !== 0) clientFailure(Error('Signed client exited: ' + [code, signal].join('/')));
  }, clientFailure);
  await guarded(bounded(booted.promise, 'Signed client failed to load', 30_000));
  const clientSettings: SustainedClientSettings = {
    root,
    driverDirectory,
    base,
    players,
    visibilityMode,
    ...(combat ? { combat: combat.workload } : {}),
  };
  client.send(clientSettings);
  const commandEpochs = await guarded(
    bounded(ready.promise, 'Signed clients did not all receive their initial views', 180_000),
  );
  assert.equal(commandEpochs.length, playerCount);
  const operator = await operatorRequest<GameView>('/api/state');
  const generation = operator.historyEpoch?.split(':')[0];
  assert(
    operator.access?.controlling && operator.commandStream && generation,
    'Expected a controlling signed player view.',
  );
  const operatorAuthority = { generation, scope: operator.access.scope };
  report['allStreamsReadyMs'] = now() - launchAt;
  if (visibilityMode) {
    assert(
      stderr.includes(
        `diagnostic_visibility=${visibilityMode} recurring_perception=${visibilityMode === 'normal'}`,
      ),
      'Server did not confirm the requested benchmark mode.',
    );
  }
  const recoveryPost = (view: GameView) => (path: string, body: object) => {
    const generation = view.historyEpoch?.split(':')[0];
    assert(view.access?.scope && generation);
    return operatorRequest(path, { authority: { generation, scope: view.access.scope }, body });
  };
  if (recoveryArm)
    report['initialRecovery'] = await prepareRecovery(recoveryArm, recoveryPost(operator));
  const resumeRequestedAt = now();
  assert(
    (
      await operatorRequest<{ ok: boolean }>('/api/control', {
        authority: operatorAuthority,
        body: { paused: false },
      })
    ).ok,
    'The clock did not resume.',
  );

  report['resumeRequestedAt'] = resumeRequestedAt;
  const firstProgress = await guarded(
    bounded(
      clockStarted.promise,
      'Clock resumed but the primary stream never showed one elapsed game second',
      120_000,
    ),
  );
  report['firstProgress'] = firstProgress;
  const began = Math.ceil(now() + 750);
  const start = began + warmupMs;
  const end = start + measuredMs;
  startedOffering = true;
  client.send({ go: true, began, start, end });
  report['start'] = start;
  report['end'] = end;

  const health: HealthProbe[] = [];
  const speech: {
    scheduledAt: number;
    at: number;
    sentAt?: number;
    completedAt: number;
    commandId?: string;
    ok?: boolean;
    error?: string;
  }[] = [];
  const probes = async () => {
    // Only sample completed observations. A delayed probe cannot create
    // an overlapping queue of host status requests.
    const targets = [start];
    for (let target = start + 60_000; target < end; target += 60_000) targets.push(target);
    targets.push(end);
    for (const target of targets) {
      if (now() > end + 100) break;
      await until(target);
      const sample: HealthProbe = { scheduledAt: target, at: now() };
      health.push(sample);
      try {
        const { runtime } = await operatorRequest<{ runtime: object }>(
          '/api/performance',
          undefined,
          measurementSignal,
        );
        Object.assign(sample, runtime, { receivedAt: now() });
      } catch (error) {
        Object.assign(sample, { receivedAt: now(), error: String(error) });
      }
    }
  };
  let speechSequence = 0;
  const speak = async (offset: number) => {
    const scheduledAt = start + offset * 1000;
    await until(scheduledAt);
    const at = now();
    if (at >= end) {
      speech.push({ scheduledAt, at, completedAt: at, error: 'late-skipped' });
      return;
    }
    const draft = { volume: 'normal', text: 'I am walking along the wayside.' };
    let sentAt: number | undefined;
    let commandId: string | undefined;
    try {
      const preview = await operatorRequest<SpeechMapPreview>(
        '/api/navigation/speech-preview',
        { authority: operatorAuthority, body: { ...draft, reply: false } },
        measurementSignal,
      );
      assert(preview.ok && preview.proof && !preview.mentions.length, 'Expected plain speech.');
      assert(now() < end, 'Speech preview exceeded the measurement window.');
      commandId = `${operator.commandStream}.${++speechSequence}`;
      sentAt = now();
      const response = await operatorRequest<{ ok: boolean }>(
        '/api/command',
        {
          authority: operatorAuthority,
          body: {
            commandId,
            commandEpoch: operator.commandEpoch,
            command: { type: 'say', ...draft, mapProof: preview.proof },
          },
        },
        measurementSignal,
      );
      speech.push({ scheduledAt, at, sentAt, completedAt: now(), commandId, ...response });
    } catch (error) {
      speech.push({ scheduledAt, at, sentAt, completedAt: now(), commandId, error: String(error) });
    }
  };
  const sampleResources = async () => {
    if (!resources) return;
    for (let target = start; target <= end; target += 1000) {
      await until(target);
      // A delayed parent skips expired ticks instead of scanning /proc in
      // a catch-up burst while clients are still offering input.
      if (now() - target >= 1000 || now() >= end + 250) continue;
      try {
        resources.sample(target);
      } catch (error) {
        resourceErrors.push({ scheduledAt: target, error: String(error) });
      }
    }
  };
  const savedMotionCuts: (Awaited<ReturnType<typeof saves.motion>> & { target: number })[] = [];
  const motionObservationErrors: { target: number; error: string }[] = [];
  const motionTask = (async () => {
    const observedIds = [...npcIds, ...animalIds];
    const targets = seconds >= 60 ? [start, end - 30_000] : [start];
    for (const target of targets) {
      try {
        await until(target);
        savedMotionCuts.push({ target, ...(await saves.motion(observedIds)) });
      } catch (error) {
        if (measurementSignal.aborted) return;
        motionObservationErrors.push({ target, error: String(error) });
      }
    }
  })();
  const resourceTask = sampleResources().catch((error) => {
    if (!measurementSignal.aborted) report['resourceObservationError'] = String(error);
  });
  const observations = Promise.allSettled([probes(), ...talkAt.map(speak), motionTask]);
  report['health'] = health;
  report['speech'] = speech;
  const observedEnd = await guarded(
    bounded(
      offeredEnd.promise,
      'Signed client did not reach the scheduled end',
      (seconds + warmupSeconds + 30) * 1000,
    ),
  );
  const earlyClientEnd = observedEnd.offeredAtUnixMs < end;
  report['observedEnd'] = observedEnd;
  if (earlyClientEnd) measurement.abort();
  let finalCatalog: unknown;
  try {
    // Releasing the last controller can invalidate the final Inspect read
    // as well as the recovery catalog. The client has frozen its cutoff.
    if (!earlyClientEnd) await Promise.all([resourceTask, observations]);
    if (recoveryArm && !earlyClientEnd) {
      const post = recoveryPost(await operatorRequest<GameView>('/api/state'));
      finalCatalog = await post('/api/saves/list', {});
    }
  } catch (error) {
    report['catalogFailure'] = String(error);
  } finally {
    client.send({ observationsFinished: true });
  }
  const result = await guarded(
    bounded(finished.promise, 'Signed client did not return its observations', 45_000),
  );
  if (earlyClientEnd) await observations;

  const keysById = new Map<string, string>();
  function selectReceipt(accountIndex: number, commandId: string) {
    const key =
      'gameplay:' +
      accounts[accountIndex] +
      ':' +
      commandEpochs[accountIndex] +
      ':' +
      digest(commandId);
    keysById.set(key, commandId);
  }
  for (const [index, player] of result.pockets.entries()) {
    for (const shot of player.shots ?? []) {
      if (shot.aim?.sent) selectReceipt(index, shot.aim.commandId);
      if (shot.release?.sent) selectReceipt(index, shot.release.commandId);
    }
  }
  for (const attempt of speech) if (attempt.commandId) selectReceipt(0, attempt.commandId);

  // The read observes one committed prefix after the client drains. The
  // receipt census cannot assign a commit to the nominal cutoff.
  const liveAtFinalRead = server.exitCode === null && server.signalCode === null;
  const final = await saves
    .activity(actors, { receiptKeys: [...keysById.keys()], modelJobs: Boolean(provider) })
    .catch((error: unknown) => {
      report['saveObservationError'] = String(error);
      return undefined;
    });
  const persisted =
    final && new Map(final.savedReceipts.map(({ id, ok }) => [keysById.get(id)!, ok]));
  function savedEvidence(commandId: string | undefined) {
    const savedAccepted = commandId ? persisted?.get(commandId) : undefined;
    return {
      durableBeforeShutdown: commandId && persisted ? savedAccepted !== undefined : undefined,
      savedAccepted,
    };
  }
  report['speech'] = speech.map((attempt) => ({
    ...attempt,
    ...savedEvidence(attempt.commandId),
  }));

  const cutoff = observedEnd.offeredAtUnixMs;
  const progress = summarizeClock(result.clock, health, start, end, cutoff, clockRatio);
  const shots = result.pockets[0]?.shots ?? [];
  let allMeasuredShotsResolved: boolean | undefined;
  if (combat) {
    const aimIds = shots.flatMap((shot) => (shot.aim?.actionId ? [shot.aim.actionId] : []));
    const terminals = await savedCombatTerminals(observer, world.id, playerIds[0]!, aimIds);
    const finalStreamGameTime = progress.samples.at(-1)?.gameSeconds;
    const allShotSlotsRecorded = shots.length === combat.workload.offsetsMs.length;
    const allMeasuredShotCommandsAcceptedAndSaved =
      allShotSlotsRecorded &&
      shots.every(
        ({ aim, release }) =>
          aim?.ok &&
          release?.ok &&
          aim.at >= start &&
          release.completedAt < cutoff &&
          persisted?.get(aim.commandId) === true &&
          persisted?.get(release.commandId) === true,
      );
    const allMeasuredShotsSavedAsHits =
      allShotSlotsRecorded &&
      terminals.length === shots.length &&
      new Set(terminals.map((row) => row['aimId'])).size === shots.length &&
      terminals.every(
        (row) =>
          row['result'] === 'hit' &&
          row['interceptor'] === combat.targetId &&
          Number(row['damage']) > 0 &&
          row['fitSha256'] === (combat.arm === 'fitted' ? combat.selectedFitSha256 : null),
      );
    // The signed clock establishes progress past the saved events only. The
    // terminal event is a database observation, never a client delivery receipt.
    const signedClockReachedSavedTerminals =
      terminals.length > 0 &&
      finalStreamGameTime !== undefined &&
      terminals.every((row) => Number(row['gameAt']) <= finalStreamGameTime);
    allMeasuredShotsResolved =
      allMeasuredShotCommandsAcceptedAndSaved &&
      allMeasuredShotsSavedAsHits &&
      signedClockReachedSavedTerminals;
    report['combat'] = {
      shots: shots.map((shot) => ({
        ...shot,
        durableAim: savedEvidence(shot.aim?.commandId),
        durableRelease: savedEvidence(shot.release?.commandId),
      })),
      terminals,
      finalStreamGameTime,
      allMeasuredShotCommandsAcceptedAndSaved,
      allMeasuredShotsSavedAsHits,
      signedClockReachedSavedTerminals,
      allMeasuredShotsResolved,
    };
  }
  report['progress'] = { ...progress, firstPause: result.firstPause };

  const npcActivity = final && actorActivity(npcIds, initialSave.roster, final.roster);
  const animalActivity = final && actorActivity(animalIds, initialSave.roster, final.roster);
  const lastMotion = savedMotionCuts.at(-1);
  const placementChangesSinceLastCut = (ids: readonly string[]) =>
    ids.filter((id) => {
      const revision = lastMotion?.placementRevisions[id];
      const saved = final?.roster.get(id);
      return revision !== undefined && saved && saved.placementRevision > revision;
    });
  report['activity'] = {
    initialSave: initialSave.save,
    finalSave: final && { ...final.save, liveAtFinalRead },
    savedMotionCuts,
    motionObservationErrors,
    movementAfterLastCut: final &&
      lastMotion && {
        from: lastMotion.save,
        to: final.save,
        npcs: placementChangesSinceLastCut(npcIds),
        animals: placementChangesSinceLastCut(animalIds),
      },
    backgroundJobs: final?.backgroundJobs,
    players: final && actorActivity(playerIds, initialSave.roster, final.roster),
    npcs: npcActivity,
    animals: animalActivity,
  };
  const providerResult = provider?.summary();
  if (providerResult) {
    const { exchanges, heldRequests, problems } = providerResult;
    report['provider'] = { completedExchanges: exchanges.length, heldRequests, problems };
  }

  const defaults = {
    scheduled: 0,
    sent: 0,
    accepted: 0,
    acknowledgedBeforeCutoff: 0,
    warmupDispatches: 0,
    streamedMotion: 0,
  };
  const totals = { sent: 0, accepted: 0 };
  const inMeasuredWindow = (at: number) => at >= start && at < cutoff;
  const playerReports = result.pockets.map((player) => {
    const measured = { ...defaults };
    measured.scheduled = player.lateness.filter(
      (slot) => slot.kind === 'movement' && slot.scheduledAt >= start && slot.scheduledAt < end,
    ).length;
    const commands = player.commands.map((command) => {
      const scheduledInWindow = command.scheduledAt >= start && command.scheduledAt < end;
      const dispatchedInWindow = command.sent && inMeasuredWindow(command.at);
      const acknowledgedBeforeCutoff =
        dispatchedInWindow && command.ok && command.completedAt < cutoff;
      if (command.sent) totals.sent++;
      if (command.ok) totals.accepted++;
      if (dispatchedInWindow) {
        measured.sent++;
        if (!scheduledInWindow) measured.warmupDispatches++;
        if (command.ok) measured.accepted++;
        if (acknowledgedBeforeCutoff) measured.acknowledgedBeforeCutoff++;
        if (command.firstStreamMovementAt !== undefined) measured.streamedMotion++;
      }
      return {
        ...command,
        scheduledInWindow,
        measured: dispatchedInWindow,
        acknowledgedBeforeCutoff,
        firstStreamMovementMs:
          command.firstStreamMovementAt === undefined
            ? undefined
            : command.firstStreamMovementAt - command.at,
        commandResponseMs:
          command.status === undefined ? undefined : command.completedAt - command.at,
      };
    });
    return { ...player, commands, measured };
  });
  report['players'] = playerReports;
  report['commandTotals'] = totals;
  const allPlayers =
    playerReports.length === playerCount &&
    playerReports.every((player, index) => player.actorId === playerIds[index]);
  const coverage = {
    allSpeechAcceptedAndSaved: providerResult
      ? speech.length === talkAt.length &&
        speech.every(
          (attempt) =>
            attempt.ok && attempt.commandId && persisted?.get(attempt.commandId) === true,
        )
      : undefined,
    fullMeasurementWindow: !earlyClientEnd,
    oneTimesClockConfirmed:
      progress.samples.length > 0 &&
      progress.samples.every((sample) => sample.speed === 1) &&
      health.every(
        (sample) => sample.configuredSpeed === undefined || sample.configuredSpeed === 1,
      ),
    allMeasuredMovesSent: combat
      ? undefined
      : allPlayers &&
        playerReports.every(
          (player, index) =>
            player.measured.sent === expectedMeasured[index] &&
            player.measured.warmupDispatches === 0,
        ),
    allMeasuredMovesAccepted: combat
      ? undefined
      : allPlayers &&
        playerReports.every(
          (player, index) =>
            player.measured.accepted === expectedMeasured[index] &&
            player.measured.warmupDispatches === 0,
        ),
    everyPlayerObservedInMotion: combat
      ? undefined
      : allPlayers && playerReports.every((player) => player.measured.streamedMotion > 0),
    everyStreamShowedPositionChange: combat
      ? undefined
      : allPlayers && playerReports.every((player) => player.streamObservedPositionChange),
    everyStreamDeliveredMeasuredPatches:
      allPlayers && playerReports.every((player) => player.measuredPatchFrames > 0),
    everyStreamClosedNormally:
      allPlayers && playerReports.every((player) => player.stream.close.reason === 'disconnect'),
    allMeasuredShotsResolved,
    combatResourceCutsObserved: combat
      ? [start, end].every((scheduledAt) =>
          resourceSamples.some((cut) => cut.scheduledAt === scheduledAt),
        )
      : undefined,
    crowdWorkDurationQualified: scenario === 'crowd' ? false : undefined,
  };
  report['coverage'] = coverage;
  if (visibilityMode) {
    assert(
      !result.firstPause && !health.some((sample) => sample.paused || sample.saveFailed),
      'Clock paused or ordinary saving failed during the measurement.',
    );
  }
  if (recoveryArm) {
    assert(finalCatalog, 'Final recovery catalog unavailable. See result.json.');
    const evidence = await recoveryEvidence(
      recoveryArm,
      finalCatalog,
      observer,
      world.id,
      work,
      start,
      end,
    );
    const resourceSamplesComplete =
      resourceErrors.length === 0 && resourceSamples.length === seconds + 1;
    // A configured speed of one also survives a pause. Require signed progress
    // covering both five-minute intervals, including in the two control arms.
    const runningSecondsLowerBound = (progress.fractionBounds?.lower ?? 0) * seconds;
    const clockCovered =
      !result.firstPause &&
      !health.some((sample) => sample.paused) &&
      progress.samples.every((sample) => !sample.paused) &&
      (seconds === 8 || runningSecondsLowerBound >= 600);
    report['recovery'] = {
      ...evidence,
      resourceSamplesComplete,
      runningSecondsLowerBound,
      clockCovered,
    };
    assert(
      evidence.filesComplete && resourceSamplesComplete && clockCovered,
      'Recovery evidence incomplete. See result.json.',
    );
  }

  assert(coverage.fullMeasurementWindow, 'The workload ended before its measured cutoff.');
  assert(
    coverage.oneTimesClockConfirmed,
    'The stream did not confirm the 1× clock in the measured window.',
  );
  assert(
    coverage.everyStreamDeliveredMeasuredPatches && coverage.everyStreamClosedNormally,
    'At least one player did not receive measured update patches or its stream closed early.',
  );
  if (combat) {
    assert(
      allMeasuredShotsResolved && coverage.combatResourceCutsObserved,
      'A scheduled shot or a measurement boundary was missing.',
    );
    assert(
      final &&
        final.save.revision > initialSave.save.revision &&
        final.save.gameSeconds > initialSave.save.gameSeconds,
      'The combat case did not observe durable game progress.',
    );
  } else {
    assert(
      playerReports.every((player) => player.measured.accepted > 0),
      'At least one player did not receive acceptance for a movement sent in the measured window.',
    );
    assert(
      coverage.everyPlayerObservedInMotion,
      'At least one player lacked an action-correlated movement update in the measured window.',
    );
    if (seconds === 300 || seconds === 750)
      assert(
        coverage.allMeasuredMovesSent && coverage.allMeasuredMovesAccepted,
        'At least one movement slot was missed or refused in the sustained case.',
      );
    assert(
      final &&
        final.save.revision > initialSave.save.revision &&
        final.save.gameSeconds > initialSave.save.gameSeconds &&
        actorActivity(playerIds, initialSave.roster, final.roster).placementAdvanced.length > 0,
      'Ordinary saves did not show both game progress and controlled player movement.',
    );
  }
  if (scenario === 'crowd')
    assert(npcActivity?.placementAdvanced.length, 'No independent NPC movement became durable.');
  assert(
    animalActivity &&
      (animalActivity.placementAdvanced.length || animalActivity.behaviorChanged.length),
    'No native animal activity became durable.',
  );
  if (providerResult) {
    assert.equal(
      providerResult.exchanges.length,
      0,
      'The held provider unexpectedly completed model work.',
    );
    assert.equal(providerResult.problems.length, 0);
    assert(
      coverage.allSpeechAcceptedAndSaved,
      'At least one scheduled speech request did not reach an ordinary save.',
    );
  }
} catch (error) {
  report['failure'] = error instanceof Error ? error.stack : String(error);
  if (error instanceof Error) {
    const cause = error.cause;
    const leaves = cause instanceof AggregateError ? cause.errors : [cause];
    report['failureCauses'] = leaves.filter(Boolean).map((value: unknown) =>
      String(value)
        .replace(/postgres(?:ql)?:\/\/[^\s]+/gi, '[PostgreSQL URL]')
        .slice(0, 1000),
    );
  }
  process.exitCode = 1;
} finally {
  stoppingFixture = true;
  interrupt.abort();
  operatorHttp?.stop();
  try {
    // Disconnect held requests after the measurement and before asking the
    // Rust listener to drain and close. Each owner still gets its cleanup.
    const providerCleanup = await Promise.allSettled([provider?.close()]);
    const outcomes = await Promise.allSettled(
      [
        [client, clientExit],
        [server, serverExit],
      ].map(async ([child, exited]) => {
        if (!child || !exited) return;
        const processChild = child as ChildProcess;
        const done = exited as Promise<unknown[]>;
        if (processChild.exitCode === null && processChild.signalCode === null)
          processChild.kill('SIGTERM');
        try {
          return await bounded(done, 'Fixture process failed to stop', 15_000);
        } catch {
          processChild.kill('SIGKILL');
          return await bounded(done, 'Fixture process could not be reaped', 5_000);
        }
      }),
    );
    report['shutdown'] = outcomes;
    const connections = await Promise.allSettled([observer?.close()]);
    const databaseCleanup = await Promise.allSettled([owned.close()]);
    if (databaseCleanup[0]?.status === 'fulfilled')
      report['disposableDatabase'] = { ...owned.details, removed: true };
    const failures = [...providerCleanup, ...outcomes, ...connections, ...databaseCleanup].filter(
      (item) => item.status === 'rejected',
    );
    if (failures.length) throw new Error(failures.map((item) => String(item.reason)).join(' | '));
    const serverOutcome = outcomes[1];
    if (
      serverOutcome?.status === 'fulfilled' &&
      serverOutcome.value &&
      serverOutcome.value[0] !== 0
    )
      throw new Error(
        'Rust server did not shut down cleanly: ' + JSON.stringify(serverOutcome.value),
      );
  } catch (error) {
    report['cleanupFailure'] = String(error);
    process.exitCode = 1;
  } finally {
    process.removeListener('SIGINT', stop);
    process.removeListener('SIGTERM', stop);
    await Promise.all([
      writeReport(),
      writeFile(join(directory, 'server.log'), stdout + stderr),
      writeFile(join(directory, 'client.log'), clientStderr),
    ]);
  }
}
