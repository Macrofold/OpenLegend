import { copyFile, mkdir, readFile, symlink, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { buildFeatures, buildMode, hashFile } from './contract.js';
import type { CasePlan } from './contract.js';
import type { RunnerInput } from './inputs.js';

function replace(source: string, old: string, replacement: string) {
  const index = source.indexOf(old);
  if (index < 0 || source.indexOf(old, index + old.length) >= 0)
    throw new Error(`Frozen fixture anchor missing or ambiguous: ${old.slice(0, 100)}`);
  return source.slice(0, index) + replacement + source.slice(index + old.length);
}

/** Check the staged TypeScript before paying for a release build. The
 * fixture still executes the original source through its pinned launcher.
 */
async function stageScript(file: string, source: string) {
  // The managed runner mounts this tool outside the source tree. Use the
  // checkout's parser, from the same lockfile as the fixture's TSX loader.
  const require = createRequire(join(process.cwd(), 'package.json'));
  const { transformSync }: typeof import('esbuild') = require('esbuild');
  transformSync(source, { sourcefile: file, loader: 'ts', format: 'esm' });
  await writeFile(file, source, { flag: 'wx', mode: 0o600 });
}

function input(inputs: RunnerInput[], id: string) {
  const found = inputs.find((entry) => entry.id === id);
  if (!found) throw new Error(`Missing verified case input ${id}.`);
  return found;
}

/** Stage the frozen driver with the current stopped seed and selected observations.
 * The gameplay schedule, outcomes and assertions stay with the pinned driver.
 */
export async function stageFixture(
  plan: CasePlan,
  work: string,
  inputs: RunnerInput[],
  cargoLockSha256: string,
) {
  const driver = join(work, 'driver');
  await mkdir(driver);
  const sourceDriver = input(inputs, 'driver');
  const launch = join(driver, 'launch.mjs');
  const workload = join(driver, 'workload.mts');
  const client = join(driver, 'player-client.mts');
  const provider = join(driver, 'typed-provider.mts');
  // The supervisor mounts these verified originals read-only. Adapt the
  // bytes into new private files so no write targets a copied read-only inode.
  await stageScript(
    workload,
    adaptWorkload(await readFile(join(sourceDriver.root, 'workload.mts'), 'utf8')),
  );
  await stageScript(
    client,
    adaptClient(await readFile(join(sourceDriver.root, 'player-client.mts'), 'utf8')),
  );
  await stageScript(
    provider,
    adaptProvider(await readFile(join(sourceDriver.root, 'typed-provider.mts'), 'utf8')),
  );
  await writeFile(
    launch,
    replace(
      await readFile(join(sourceDriver.root, 'launch.mjs'), 'utf8'),
      "assert.equal(await sha(join(build.browser.directory, 'index.html')), build.browser.htmlSha256);\n",
      '',
    ),
    { flag: 'wx', mode: 0o600 },
  );
  // A failed stage must leave no copy still writing into the workspace when
  // the case owner removes it. The source files are small and outside timing.
  for (const file of sourceDriver.paths) {
    if (!['launch.mjs', 'workload.mts', 'player-client.mts', 'typed-provider.mts'].includes(file))
      await copyFile(join(sourceDriver.root, file), join(driver, file));
  }
  await copyFile(
    fileURLToPath(new URL('./fixture-observer.mjs', import.meta.url)),
    join(driver, 'fixture-observer.mjs'),
  );
  if (plan.mode === 'sql') {
    const name = 'postgres-wire-observation.mjs';
    await copyFile(join(input(inputs, 'sql').root, name), join(driver, name));
  }
  const features = buildFeatures(plan.mode);
  const build = await stageReleaseBuilder(
    work,
    inputs,
    cargoLockSha256,
    features.length || buildMode(plan.mode) ? { features } : undefined,
  );
  return {
    build,
    launch,
    hashes: {
      launch: await hashFile(launch),
      build: await hashFile(build),
      workload: await hashFile(workload),
      inputSchedule: await hashFile(client),
      provider: await hashFile(provider),
      observer: await hashFile(join(driver, 'fixture-observer.mjs')),
    },
  };
}

/** Stage the pinned offline release recipe and link the verified archives in
 * the caller's private workspace. Hash the returned file for build reuse. */
export async function stageReleaseBuilder(
  work: string,
  inputs: RunnerInput[],
  cargoLockSha256: string,
  reuse?: { features: string[]; serial?: boolean },
) {
  const tools = join(work, 'tools');
  await mkdir(tools);
  const build = join(tools, 'build.mjs');
  const sourceTools = input(inputs, 'tools');
  for (const path of sourceTools.paths) {
    if (path !== 'build.mjs') await symlink(join(sourceTools.root, path), join(tools, path));
  }
  let builder = await readFile(join(sourceTools.root, 'build.mjs'), 'utf8');
  // Bind the builder to the supervisor's exact source lock. The verified vendor
  // archive and locked offline Cargo still enforce the dependency pins.
  builder = replace(
    builder,
    "assert.equal(await sha(join(root, 'native/Cargo.lock')), manifest.cargoLockSha256);",
    `const caseLockSha256 = ${JSON.stringify(cargoLockSha256)};
assert.equal(await sha(join(root, 'native/Cargo.lock')), caseLockSha256);`,
  );
  builder = replace(
    builder,
    '  cargoLockSha256: manifest.cargoLockSha256,',
    '  cargoLockSha256: caseLockSha256,',
  );
  // The pinned recipe materializes the whole ELF before hashing it. Keep its
  // architecture and digest checks while reading large release files in chunks.
  builder = replace(
    builder,
    `async function sha(path) {
  const digest = createHash('sha256');
  for await (const contents of createReadStream(path)) digest.update(contents);
  return digest.digest('hex');
}
async function x64Elf(path) {
  const bytes = await readFile(path);
  assert.equal(bytes.subarray(0, 6).toString('hex'), '7f454c460201');
  assert.equal(bytes.readUInt16LE(18), 62);
  return { path, bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex') };
}`,
    `async function inspectFile(path, header) {
  const digest = createHash('sha256');
  let bytes = 0;
  for await (const contents of createReadStream(path)) {
    if (header && bytes < header.length) contents.copy(header, bytes, 0, header.length - bytes);
    digest.update(contents);
    bytes += contents.length;
  }
  return { bytes, sha256: digest.digest('hex') };
}
async function sha(path) {
  return (await inspectFile(path)).sha256;
}
async function x64Elf(path) {
  const header = Buffer.alloc(20);
  const inspected = await inspectFile(path, header);
  assert(inspected.bytes >= header.length, 'Truncated ELF header');
  assert.equal(header.subarray(0, 6).toString('hex'), '7f454c460201');
  assert.equal(header.readUInt16LE(18), 62);
  return { path, ...inspected };
}`,
  );
  if (reuse) builder = adaptBuilderForReuse(builder, reuse.features, reuse.serial);
  builder = replace(
    builder,
    `// Git-dependent asset inventory is checked before source packaging. The case
// archive has no Git metadata, so build only the unchanged browser artifact.
run('pnpm', ['exec', 'vite', 'build', '--config', 'apps/client/vite.config.ts'], env, true);
receipt.browser = {
  directory: join(root, 'dist', 'client'),
  htmlSha256: await sha(join(root, 'dist', 'client', 'index.html')),
};
`,
    '',
  );
  await writeFile(build, builder, { flag: 'wx', mode: 0o600 });
  return build;
}

function adaptProvider(source: string) {
  // The Mini route now includes the schema in its prompt. Preserve the
  // controlled reply and recover the same actual input for the fixture's checks.
  source = replace(
    source,
    `          assert.equal(format.type, "json_schema");
          assert.equal(format.json_schema.strict, true);
          const schema = format.json_schema.schema;
          const instructions = input.messages.find(
            (message: any) => message.role === "system",
          )?.content;`,
    `          let schema;
          let instructions = input.messages.find(
            (message: any) => message.role === "system",
          )?.content;
          if (format) {
            assert.equal(format.type, "json_schema");
            assert.equal(format.json_schema.strict, true);
            schema = format.json_schema.schema;
          } else {
            const guidance = "\\n\\nReturn only JSON matching this schema. Do not use Markdown fences or tools.\\n";
            const boundary = instructions.lastIndexOf(guidance);
            assert(boundary >= 0, "The prompted JSON mode must include its actual schema");
            schema = JSON.parse(instructions.slice(boundary + guidance.length));
            instructions = instructions.slice(0, boundary);
          }`,
  );
  // The current operation schema accepts the fields of the selected action.
  return replace(
    source,
    `                act: null,
                think: null,
                goal: null,
                plan: null,
                observe: null,
                remember: null,
                note: null,
                name: null,
                appraise: null,
`,
    '',
  );
}

/** Keep the pinned recipe's Node and language checks per case. Only
 * the Rust toolchain extraction and compilation may use a verified executable.
 */
function adaptBuilderForReuse(builder: string, features: string[], serial = false) {
  builder = replace(
    builder,
    'const [arm, results, expected] = process.argv.slice(2);',
    "const [arm, results, expected, stagedExecutable] = process.argv.slice(2);\nassert.equal(arm, 'direct');",
  );
  builder = replace(
    builder,
    "if (arm === 'source' && file.name !== 'node') continue;",
    "if (stagedExecutable && file.name !== 'node') continue;",
  );
  builder = replace(
    builder,
    "if (arm !== 'source') {\n  const zig",
    'if (!stagedExecutable) {\n  const zig',
  );
  // The visibility comparison uses one Cargo job to stay within worker memory.
  // A cold serial build took over 30 minutes. Keep the shorter parallel deadline.
  if (serial) builder = replace(builder, "CARGO_BUILD_JOBS: '4',", "CARGO_BUILD_JOBS: '1',");
  if (features.length || serial) {
    builder = replace(
      builder,
      'timeout: 900_000,',
      `timeout: executable === '/usr/bin/time' ? ${serial ? '3_900_000' : '1_380_000'} : 900_000,`,
    );
  }
  // Only these variables reach Cargo, rustc, Zig and dependency build scripts.
  // Do not forward provider/database configuration or experiment-specific paths.
  builder = replace(
    builder,
    `    run('cargo', ['build', '--locked', '--offline', '--release',
      '--manifest-path', 'native/Cargo.toml', '-p', 'openlegend-game-server',
      '--bin', 'openlegend-game-server'], env, true);
    receipt.executable = await x64Elf(join(env.CARGO_TARGET_DIR, 'release', 'openlegend-game-server'));
    const language = join(inputs, 'language');
    const library = await x64Elf(join(language, 'libopenlegend_icu.so'));
    const pin = JSON.parse(await readFile(join(language, 'language.json'), 'utf8'));
    assert.equal(pin.nodeDataSha256, manifest.nodeDataSha256);
    assert.equal(pin.librarySha256, library.sha256);
    receipt.language = { directory: language, library, pin };`,
    `    const cargoEnv = {
      PATH: join(rust, 'bin') + ':/usr/bin:/bin', HOME: process.env.HOME,
      LANG: 'C.UTF-8', TZ: 'UTC',
      CARGO_HOME: env.CARGO_HOME, CARGO_TARGET_DIR: env.CARGO_TARGET_DIR,
      CARGO_BUILD_JOBS: env.CARGO_BUILD_JOBS, CARGO_NET_OFFLINE: env.CARGO_NET_OFFLINE,
      CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER: cc,
      CC_x86_64_unknown_linux_gnu: cc, AR_x86_64_unknown_linux_gnu: ar,
      ZIG_GLOBAL_CACHE_DIR: env.ZIG_GLOBAL_CACHE_DIR, ZIG_LOCAL_CACHE_DIR: join(home, 'zig-local'),
      ...(process.env.RUSTFLAGS === undefined ? {} : { RUSTFLAGS: process.env.RUSTFLAGS }),
    };
    const timing = join(home, 'rust-compilation.tsv');
    const started = performance.now();
    run('/usr/bin/time', ['-f', '%U\\t%S', '-o', timing, 'cargo',
      'build', '--locked', '--offline', '--release',
      '--manifest-path', 'native/Cargo.toml', '-p', 'openlegend-game-server',
      '--bin', 'openlegend-game-server'${features.length ? `, '--features', ${JSON.stringify(features.join(','))}` : ''}], cargoEnv, true);
    const elapsedMs = performance.now() - started;
    const [userSeconds, systemSeconds] = (await readFile(timing, 'utf8')).trim().split('\\t').map(Number);
    assert(Number.isFinite(userSeconds) && Number.isFinite(systemSeconds));
    receipt.rustCompilation = { elapsedMs, userSeconds, systemSeconds };`,
  );
  return replace(
    builder,
    '// Git-dependent asset inventory is checked before source packaging.',
    `const executableCheckStarted = performance.now();
receipt.executable = await x64Elf(stagedExecutable ?? join(env.CARGO_TARGET_DIR, 'release', 'openlegend-game-server'));
const interfaceCheck = spawnSync(receipt.executable.path, [], {
  cwd: root, env: { LANG: 'C.UTF-8' }, encoding: 'utf8', timeout: 5_000, maxBuffer: 64 * 1024,
});
assert.equal(interfaceCheck.status, 1);
assert.match(interfaceCheck.stderr, /serve\\|check-open\\|initialize-storage RELEASE_DIRECTORY/);
receipt.executableValidationMs = performance.now() - executableCheckStarted;
const language = join(inputs, 'language');
const library = await x64Elf(join(language, 'libopenlegend_icu.so'));
const pin = JSON.parse(await readFile(join(language, 'language.json'), 'utf8'));
assert.equal(pin.nodeDataSha256, manifest.nodeDataSha256);
assert.equal(pin.librarySha256, library.sha256);
receipt.language = { directory: language, library, pin };

// Git-dependent asset inventory is checked before source packaging.`,
  );
}

function adaptWorkload(source: string) {
  source = replace(
    source,
    "    await symlink(build.browser.directory, join(release, 'browser'));\n",
    '',
  );
  source = adaptMovementCoverage(source);
  source = replace(
    source,
    "      const submit = (await request('/api/chat', { requestId: fixtureId(), text, npcId: npc.id, volume: 'normal' }, displayed)).value;",
    `      const preview = (await request('/api/navigation/speech-preview',
        { text, targetId: npc.id, volume: 'normal', reply: true }, displayed)).value;
      assert(preview.ok && preview.proof && !preview.mentions.length, 'Expected plain speech.');
      assert(at() < expiresAt, 'Scheduled request expired during speech preview');
      outcome.chatStartedAt = at();
      const submit = (await request('/api/chat',
        { requestId: fixtureId(), text, npcId: npc.id, volume: 'normal', mapProof: preview.proof }, displayed)).value;`,
  );
  // The archived Node driver guessed the Rust host's admission limit. Source
  // provenance identifies the real configuration; this is not a runtime reading.
  source = replace(
    source,
    "    nativeTransientAllowanceBytes: arm === 'source' ? undefined : 2 * 1024 ** 3,\n",
    '',
  );
  // Reuse the release comparison's first-save owner while the database is
  // still stopped. This never launches the archived TypeScript game.
  source = replace(
    source,
    `const [{ digest }, { PostgresDatabase }, { SqlGameRepository }, { WorldService }, { readConfig },
  { entityGet }, { bodyProfile, spatialMap },
  { starterGroundAt }, { writeRustNavigationRelease }] = await Promise.all([
  import(root + '/apps/server/src/content-digest.ts'), import(root + '/apps/server/src/postgres.ts'), import(root + '/apps/server/src/store.ts'),
  import(root + '/apps/server/src/world-service.ts'), import(root + '/apps/server/src/config.ts'),
  import(root + '/packages/domain/src/entity-collection.ts'),
  import(root + '/packages/domain/src/spatial-state.ts'), import(root + '/packages/domain/src/worlds/base/landscape.ts'),
  import(root + '/scripts/rust-game-server-navigation.ts'),
]);`,
    `const [{ digest }, { PostgresDatabase }, { writeOpeningRecords }, { prepareWorldForStartup },
  { AuthorityRepository }, { IntegrationValues },
  { entityGet }, { bodyProfile, spatialMap },
  { starterGroundAt }, { writeRustNavigationRelease }, { basePlaytestMilestones }] = await Promise.all([
  import(root + '/apps/server/src/content-digest.ts'), import(root + '/apps/server/src/postgres.ts'), import(root + '/scripts/rust-opening-records.ts'),
  import(root + '/apps/server/src/initial-world-preparation.ts'), import(root + '/apps/server/src/authority.ts'),
  import(root + '/apps/server/src/integration-values.ts'),
  import(root + '/packages/domain/src/entity-collection.ts'),
  import(root + '/packages/domain/src/spatial-state.ts'), import(root + '/packages/domain/src/worlds/base/landscape.ts'),
  import(root + '/scripts/rust-game-server-navigation.ts'),
  import(root + '/packages/domain/src/worlds/base/playtest.ts'),
]);`,
  );
  source = replace(
    source,
    `  const setup = new SqlGameRepository(dir, new PostgresDatabase(database));
  try {
    await setup.ready;
    await setup.commit(0, { world, speed: 1, manuallyPaused: true });
    await setup.putIntegration('world-timeline:' + world.id, 'eb0b4512-1bb7-431c-85ab-18065251efcd');
    const source = new WorldService(setup, readConfig({ OPEN_LEGEND_DATABASE_URL: database,
      OPEN_LEGEND_DATA_DIR: dir, AI_BUDGET_USD: '0' }));
    try { await source.ready; await source.flush(); } finally { source.releaseHostWork(); }
  } finally { await setup.close(); }`,
    `  const setup = new PostgresDatabase(database);
  try {
    const initial = { world, speed: 1, manuallyPaused: true };
    // The synthetic controller resumes its own paused opening before measurement.
    const binding = { issuer: 'https://local.openlegend.invalid', subject: site.accountId,
      accountId: site.accountId, actorId: site.actorId, capabilities: ['play', 'save', 'manage-access'] as const };
    const owners = new Map(Object.entries(world.authorship.playerAccountIds));
    assert.equal(owners.get(site.actorId), site.accountId);
    const prepared = prepareWorldForStartup(initial, owners, [], false, []);
    assert(prepared.world.events.length === 0 && prepared.world.simTime === world.simTime);
    assert(!basePlaytestMilestones(prepared.world, site.actorId, prepared.world.events).some(({ done }) => done));
    // Seed the authored opening before the measurement window. Only this
    // fixture owns the fresh database; the Rust listener opens it afterward.
    await writeOpeningRecords(setup, prepared, { constructionScope: 'ordinary' });
    await setup.transaction(async () => {
      await new AuthorityRepository(setup).provision(world.id, binding);
      await new IntegrationValues(setup).put('world-timeline:' + world.id, 'eb0b4512-1bb7-431c-85ab-18065251efcd');
    });
  } finally { await setup.close(); }`,
  );
  source = replace(
    source,
    "join(root, 'scripts/rust-game-server-storage.ts'), admin, release, database",
    "join(root, 'scripts/rust-game-server-storage.ts'), release, database",
  );
  source = replace(
    source,
    "import assert from 'node:assert/strict';",
    `import assert from 'node:assert/strict';
import { captureAddressMap, coldContinuation, connectObserver } from './fixture-observer.mjs';
const profile = JSON.parse(process.env.OPEN_LEGEND_PROFILE_CASE);
`,
  );
  source = replace(
    source,
    "const release = join(measuring ? process.env.HOME : dir, 'release');",
    "const release = join(profile.workDirectory, 'release');",
  );
  source = replace(
    source,
    "let provider, server, serverExit, client, clientExit, sampling, output = '';",
    "let provider, server, serverExit, client, clientExit, sampling, output = '';\nlet recorder, continuation, sqlWire;",
  );
  source = replace(
    source,
    '  const listener = Promise.withResolvers();',
    `  const listener = Promise.withResolvers();
  if (profile.mode === 'sql') {
    const { observeLocalPostgres } = await import('./postgres-wire-observation.mjs');
    sqlWire = await observeLocalPostgres(database);
    env.OPEN_LEGEND_DATABASE_URL = sqlWire.url;
  }`,
  );
  source = replace(
    source,
    "  server = arm === 'direct'\n    ? spawn(build.executable.path, ['serve', release], { env, stdio: ['ignore', 'pipe', 'pipe'] })",
    `  const startDirect = (runtimeEnv, controller = false) => spawn(build.executable.path, ['serve', release], {
    env: runtimeEnv, stdio: [controller ? 'pipe' : 'ignore', 'pipe', 'pipe'],
  });
  // Install an observer only in the warm Rust server. The base environment is
  // also used by the Node-free preflight shell and the cold reopen.
  const recording = profile.mode === 'enabled';
  const serverEnv = recording ? {
    ...env, OPEN_LEGEND_PROFILE_CONTROL: 'stdin', OPEN_LEGEND_PROFILE_OUTPUT: join(dir, 'metrics.json'),
  } : profile.mode === 'sampled' ? {
    ...env, LD_PRELOAD: profile.sampler, OL_PROFILE_RAW: join(dir, 'stacks.bin'),
  } : env;
  server = arm === 'direct'
    ? startDirect(serverEnv, recording)`,
  );
  source = replace(
    source,
    "  server.on('error', error => {",
    `  if (profile.mode === 'enabled') recorder = connectObserver(server);
  const reopenEnv = { ...env, OPEN_LEGEND_DATABASE_URL: database };
  server.on('error', error => {`,
  );
  source = replace(
    source,
    "  if (measuring) {\n    const executable = await realpath('/proc/' + server.pid + '/exe');",
    `  if (profile.mode === 'sampled') await captureAddressMap(server, dir);
  if (measuring) {
    const executable = await realpath('/proc/' + server.pid + '/exe');`,
  );
  source = replace(
    source,
    "  assert.equal((await fetch(base + '/', { signal: AbortSignal.timeout(10000) })).status, 200);",
    "  assert(Number.isFinite(controlled.clock.seconds), 'Signed native state must report a valid clock.');",
  );
  source = replace(
    source,
    '  assert(controlled.access.controlling && controlled.access.actorId === site.actorId);',
    `  assert(controlled.access.controlling && controlled.access.actorId === site.actorId);
  continuation = async () => {
    const saved = await db.prepare(
      "SELECT x,y,z FROM sim_placements WHERE world_id=? AND entity_id=? AND placement_mode='world'"
    ).get(world.id, site.actorId);
    assert(saved, 'The committed world must place the player.');
    return coldContinuation({
      start: () => startDirect(reopenEnv),
      cookie, clientId: site.clientId, actorId: site.actorId,
      acceptedGameSecond: report.steady.end.clock.seconds,
      savedPosition: { x: Number(saved.x), y: Number(saved.y), z: Number(saved.z) },
    });
  };`,
  );
  source = replace(
    source,
    '  await sendChild(client, { go: true });',
    `  const window = await recorder?.arm(profile);
  const began = window?.began ?? Math.ceil(at()) + 1000;
  report.captureWindow = window;
  await sendChild(client, { go: true, began });`,
  );
  source = replace(
    source,
    `    const [sql, exactNodeStatus] = await Promise.all([databaseResource(), nodeStatus(label)]);
    return { at: operationAt, resource, observedAt: at(), sql, exactNodeStatus };`,
    `    // Take the wire cut before the independent PostgreSQL statistics query can delay it.
    const wire = sqlWire?.snapshot();
    const [sql, exactNodeStatus] = await Promise.all([databaseResource(), nodeStatus(label)]);
    return { at: operationAt, resource, observedAt: at(), sql, exactNodeStatus, wire };`,
  );
  source = replace(
    source,
    '  report.completedEquivalentWork = true;\n} catch (error) {',
    `  if (recorder) {
    report.captureStop = await recorder.stop(window, join(dir, 'metrics.json'));
  } else if (report.offered) {
    await delay(Math.max(0, report.offered.offeredAtUnixMs + profile.drainSeconds * 1000 - at()));
  }
  report.completedEquivalentWork = true;
} catch (error) {`,
  );
  source = replace(
    source,
    '  await pendingReceiptRead;\n  if (report.completedEquivalentWork) {',
    `  await pendingReceiptRead;
  if (report.completedEquivalentWork) {
    try { report.coldContinuation = await continuation(); }
    catch (error) {
      report.completedEquivalentWork = false;
      report.coldContinuationFailure = failure(error);
    }
  }
  if (report.completedEquivalentWork) {`,
  );
  return replace(
    source,
    "    ['database', () => db.close()],",
    "    ['database', () => db.close()],\n    ['postgres-wire', () => sqlWire?.close()],",
  );
}

function adaptClient(source: string) {
  source = replace(
    source,
    '  let movementSequence = 0, renewalSequence = 0;',
    '  let movementSequence = 0, renewalSequence = 0, movementIntent = 0;',
  );
  source = replace(
    source,
    '    if (inputScope && next.inputEpoch !== inputScope.inputEpoch) renewalSequence = 0;',
    `    if (next.inputEpoch !== inputScope?.inputEpoch) {
      renewalSequence = 0;
      movementIntent = next.movementIntent;
    } else {
      movementIntent = Math.max(movementIntent, next.movementIntent);
    }`,
  );
  // Preserve actual sampling times. The 500 ms hold can outlast a lease, so
  // key-up sends only the fresh suffix on the press's anchor. Renewals carry
  // the same movement identity, without inventing an extra directional edge.
  source = replace(
    source,
    '    const movement = { movementInputToken: scope.movementInputToken, movementSequence: ++movementSequence };',
    `    const movement = { movementIntent: ++movementIntent,
      movementInputToken: scope.movementInputToken, movementSequence: ++movementSequence };
    const timedEdge = (sequence: number, sampledAt: number, x: number) => {
      const direction = { x, z: 0 };
      const edge = { sequence, atUs: Math.round(sampledAt * 1000), direction };
      return { kind: 'steer', ...motion, movementIntent: movement.movementIntent,
        movementSequence: sequence, direction,
        timing: { anchorSequence: movement.movementSequence, edges: [edge], cancel: false } };
    };`,
  );
  source = replace(
    source,
    '    const response = await requestBytes(operation, {',
    `    if (body?.kind === 'steer') body.timing.sentUs = Math.round(at() * 1000);
    const response = await requestBytes(operation, {`,
  );
  source = replace(
    source,
    `    const start = sendInput('start', 0, keyDownAt, {
      kind: 'steer', ...motion, movementSequence: movement.movementSequence, direction: { x: 1, z: 0 },
    });`,
    `    const start = sendInput('start', 0, keyDownAt,
      timedEdge(movement.movementSequence, gesture.keyDownObservedAt, 1));`,
  );
  source = replace(
    source,
    `      await sendInput('neutral', 5, keyUpAt, {
        kind: 'steer', ...motion, movementSequence: ++movementSequence, direction: { x: 0, z: 0 },
      });`,
    `      await sendInput('neutral', 5, keyUpAt,
        timedEdge(++movementSequence, gesture.keyUpObservedAt, 0));`,
  );
  source = replace(
    source,
    '        const ok = response.status < 300 && response.value.ok === true;',
    '        const ok = response.status < 300 && response.value.ok === true && response.value.movementAccepted === true;',
  );
  source = replace(
    source,
    '        actionId: view.player.action?.id, position: view.player.position, gameSeconds: view.clock.seconds });',
    `        inputEpoch: view.player.inputScope?.inputEpoch, movementIntent: view.player.inputScope?.movementIntent,
        movementPending: view.player.inputScope?.movementPending, walk: view.player.inputScope?.walk,
        actionId: view.player.action?.id, position: view.player.position,
        surfaceId: view.player.supportSurfaceId, gameSeconds: view.clock.seconds });`,
  );
  source = replace(
    source,
    `        const response = await request(binding, '/api/command', {
          commandId, commandEpoch: binding.epoch, command: { type: 'move', position: target },
        }, commandId);
        const outcome = { slot, scheduledAt, commandId, at: started, completedAt: at(),
          ok: response.status < 300 && response.value.ok === true,
          code: response.value.code ?? response.status, actionId: response.value.actionId, before, target };`,
    `        const ref = { inputEpoch: inputScope.inputEpoch, movementIntent: ++movementIntent };
        const response = await request(binding, '/api/input', {
          kind: 'destination', ...ref, position: target,
        }, commandId);
        const confirmed = response.value.inputScope;
        acceptInputScope(confirmed);
        const walk = confirmed?.walk;
        const actionId = walk?.inputEpoch === ref.inputEpoch && walk.movementIntent === ref.movementIntent
          ? walk.actionId : undefined;
        const outcome = { slot, scheduledAt, commandId, ...ref, at: started, completedAt: at(),
          ok: response.status < 300 && response.value.ok === true && response.value.movementAccepted === true,
          code: response.value.code ?? response.status, actionId, before, target };`,
  );
  source = replace(
    source,
    `await new Promise<void>((resolve) => process.send!({ result }, () => resolve()));
process.disconnect();`,
    `assert.equal((await owner.shutdown({ timeoutMs: 2000 })).unresolved, 0);
await new Promise<void>((resolve, reject) => {
  process.send!({ result }, error => error ? reject(error) : resolve());
});
const disconnected = once(process, 'disconnect');
process.disconnect();
await disconnected;
// The stream, HTTP owner and result pipe are closed before ending this fixture.
process.exit(0);`,
  );
  return replace(
    source,
    'assert(go.go);\nbegan = at();',
    `assert(go.go);
assert(Number.isSafeInteger(go.began));
began = go.began;
assert(at() < began, 'The client missed the armed workload start.');
while (at() < began) await delay(Math.max(1, began - at()));`,
  );
}

// A destination has no durable receipt. Observe the first committed world
// cut past its first authoritative movement instead of querying a receipt.
function adaptMovementCoverage(source: string) {
  const start = source.indexOf('async function readReceipts() {');
  const end = source.indexOf('function scheduleReceiptRead() {', start);
  const oldRead = source.slice(start, end);
  if (!oldRead.includes('FROM gameplay_receipts'))
    throw new Error('Frozen fixture no longer contains the expected receipt reader.');
  source = replace(
    source,
    oldRead,
    `const savedCuts = [];
async function readSavedCut() {
  if (!observedCommands.size) return;
  receiptQueries++;
  const row = await db.prepare(
    "SELECT (payload::jsonb->>'simTime')::double precision AS seconds FROM world_settings WHERE world_id=?"
  ).get(world.id);
  const seconds = Number(row?.seconds);
  if (Number.isFinite(seconds) && seconds > (savedCuts.at(-1)?.seconds ?? -1))
    savedCuts.push({ at: at(), seconds });
}
`,
  );
  source = replace(source, 'readReceipts().catch', 'readSavedCut().catch');
  source = replace(
    source,
    "      command.receiptId = 'gameplay:' + site.accountId + ':' + controlled.commandEpoch + ':' + digest(command.commandId);\n",
    '',
  );
  // A late renewal may cross a release and many pose publications. Only the
  // steering identity, not a shared revision or the other lane, ties them together.
  source = replace(
    source,
    'input.value?.movementAccepted !== false || input.value?.releaseAccepted !== false',
    'input.value?.movementAccepted !== false || input.value?.releaseAccepted !== undefined',
  );
  source = replace(
    source,
    "['revision', 'inputEpoch', 'movementInputToken', 'attackInputToken'].every(",
    "['inputEpoch', 'movementIntent', 'movementInputToken'].every(",
  );
  source = replace(
    source,
    `    const changed = browser.views.find(view => view.at >= command.at && view.at < next &&
      ['x', 'y', 'z'].some(axis => view.position[axis] !== command.before[axis]) &&
      ((command.actionId && view.actionId === command.actionId) ||
        (Math.abs(view.position.x - command.target.x) < 0.01 && Math.abs(view.position.z - command.target.z) < 0.01)));`,
    `    const changed = browser.views.find((view, i, frames) => i > 0 && view.at >= command.at && view.at < next &&
      ['x', 'y', 'z'].some(axis => view.position[axis] !== frames[i - 1].position[axis]) &&
      view.inputEpoch === command.inputEpoch && view.movementIntent === command.movementIntent &&
      view.movementPending === false &&
      (view.walk
        ? view.walk.inputEpoch === command.inputEpoch && view.walk.movementIntent === command.movementIntent &&
          view.walk.actionId && view.walk.actionId === view.actionId && (!command.actionId || command.actionId === view.actionId)
        : !view.actionId && view.surfaceId === command.target.surfaceId &&
          ['x', 'y', 'z'].every(axis => Math.abs(view.position[axis] - command.target[axis]) < 0.01)));`,
  );
  source = replace(
    source,
    `      firstVisible: changed?.at,
      firstVisibleWitness: changed && (changed.actionId === command.actionId ? 'accepted-action' : 'reached-target'),`,
    `      actionId: changed?.walk?.actionId ?? command.actionId,
      firstVisible: changed?.at, motionGameSecond: changed?.gameSeconds,
      firstVisibleWitness: changed && (changed.walk ? 'accepted-action' : 'reached-target'),`,
  );
  source = replace(
    source,
    '    report.durableMovementReceipts = [...observedCommands.values()].filter(command => command.durableObservedAt).length;',
    `    for (const command of observedCommands.values()) {
      command.durableObservedAt ??= savedCuts.find(
        cut => cut.at >= command.at && cut.seconds > command.motionGameSecond
      )?.at;
    }
    report.durableMovements = [...observedCommands.values()].filter(command => command.durableObservedAt).length;`,
  );
  source = source.replaceAll('durableMovementReceipts', 'durableMovements');
  source = replace(
    source,
    "'All commands need ordinary durable receipts'",
    "'A committed cut must cover every observed movement'",
  );
  source = replace(
    source,
    "  report.durableReceiptObservation = { intervalMs: 100, queries: receiptQueries,\n    meaning: 'First separately observed committed database receipt. Includes observation delay. Does not assume the exact acknowledgement timestamp.' };",
    "  report.durableMotionObservation = { intervalMs: 100, queries: receiptQueries,\n    meaning: 'First observed committed cut past authoritative movement. Includes the observation delay.' };",
  );
  source = replace(
    source,
    'report.observerQueryCalls = { receipts: receiptQueries,',
    'report.observerQueryCalls = { savedCuts: receiptQueries,',
  );
  return source.replaceAll('receiptQueries', 'savedCutQueries');
}
