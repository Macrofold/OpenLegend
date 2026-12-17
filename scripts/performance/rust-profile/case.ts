import { createHash } from 'node:crypto';
import { createNetworkOwner } from '@open-legend/network';
import { runRemoteProcess } from '@open-legend/network/node';
import { mkdir, mkdtemp, realpath, rm, symlink, writeFile } from 'node:fs/promises';
import { join } from 'node:path';

import { prepareReusableCaseBuild } from './build-cache.js';
import { readCaseBuild } from './case-build.js';
import { readRaw, writeCaseEvidence } from './case-evidence.js';
import { buildFeatures, buildMode, jsonFile, object, sha256, text, writeJson } from './contract.js';
import type { BuildMode, CasePlan } from './contract.js';
import { writeCpuEvidence } from './cpu-evidence.js';
import { stageFixture } from './fixture.js';
import { verifyCaseInputs } from './inputs.js';
import {
  assertWorkerPostgresDatabase,
  readVerifiedWorkerPostgres,
  readVerifiedWorkerSource,
} from './managed-postgres.js';

function environment(name: string) {
  return text(process.env[name], name);
}

/** Executes the pinned direct gameplay case inside its already claimed
 * worker and independent database. This function never allocates a machine.
 */
export async function runCase(plan: CasePlan, outputDirectory: string): Promise<void> {
  const preparationStarted = performance.now();
  const initializedAt = new Date().toISOString();
  const sourcePath = environment('OPENLEGEND_VERIFICATION_MANIFEST');
  const inputsRoot = environment('OPENLEGEND_JOB_INPUTS');
  const { receipt: source, execution, commit } = await readVerifiedWorkerSource(sourcePath);
  const hardware = object(execution.hardware);
  const machine = object(execution.machine);
  await readVerifiedWorkerPostgres(environment('OPENLEGEND_JOB_POSTGRES_OWNERSHIP'), execution);
  const database = new URL(environment('DATABASE_URL'));
  assertWorkerPostgresDatabase(database);
  if (
    commit !== plan.source ||
    execution.caseId !== plan.runnerCaseId ||
    hardware.instanceType !== plan.hardware.instanceType ||
    hardware.vcpus !== plan.hardware.vcpus ||
    machine.memoryMiB !== plan.hardware.memoryMiB ||
    typeof hardware.memoryMiB !== 'number' ||
    hardware.memoryMiB < 15 * 1024 ||
    process.platform !== 'linux' ||
    process.arch !== 'x64' ||
    process.getuid?.() === 0 ||
    environment('AI_BUDGET_USD') !== '0' ||
    !database.pathname.slice(1).startsWith(environment('OPENLEGEND_FIXTURE_DATABASE_PREFIX'))
  ) {
    throw new Error('Case ownership, executable source, worker or fresh database is unverified.');
  }
  await mkdir(outputDirectory, { mode: 0o700, recursive: true });
  const output = await realpath(outputDirectory);
  const home = await realpath(environment('HOME'));
  const work = await mkdtemp(join(home, 'rust-profile-'));
  const pairedBuild = join(home, `rust-build-${plan.runnerCaseId}`);
  let phase = 'verify-inputs';
  let failure: unknown;
  let executableSha256: string | null = null;
  let preparationMs: number | null = null;
  let gameplayMs: number | null = null;
  let adaptedInputs;
  let raw: Record<string, unknown> = {};
  let cleanup = 'case-workspace-released; supervisor owns database and worker cleanup';
  const commands = createNetworkOwner({ role: 'rust-profile-case-process', capacity: 1 });
  const deadline = performance.now() + plan.hardDeadlineSeconds * 1000;
  async function run(executable: string, args: string[], env: NodeJS.ProcessEnv) {
    const remainingMs = Math.floor(deadline - performance.now());
    if (remainingMs <= 0) throw new Error('The frozen case deadline expired.');
    const result = await commands.run({ timeoutMs: remainingMs }, (operation) =>
      runRemoteProcess(operation, {
        command: executable,
        args,
        env,
        maxOutputBytes: 2 * 1024 ** 2,
      }),
    );
    await writeFile(join(output, phase + '.log'), result.stdout + result.stderr, {
      flag: 'wx',
      mode: 0o600,
    });
    if (result.exitCode !== 0 || result.signal)
      throw new Error(`Managed subprocess ended with ${result.signal ?? result.exitCode}.`);
  }
  const diagnosticModes: ('sampled' | 'sql')[] =
    plan.mode === 'sampled' || plan.mode === 'sql' ? [plan.mode] : [];
  const cacheMode = buildMode(plan.mode);
  const usesFramePointers = plan.mode === 'sampled' || plan.mode === 'sampling-control';
  const features = buildFeatures(plan.mode);
  const rustflags =
    usesFramePointers || cacheMode === 'changed-build' ? '-C force-frame-pointers=yes' : undefined;
  try {
    const inputs = await verifyCaseInputs(inputsRoot, plan.inputHashes, diagnosticModes);
    phase = 'stage-fixture';
    const lock = object(object(source.files)['native/Cargo.lock']);
    const lockSha256 = text(lock.sha256, 'supervised Cargo lock digest', sha256);
    const fixture = await stageFixture(plan, work, inputs, lockSha256);
    adaptedInputs = fixture.hashes;
    phase = 'build-release';
    const build = (staged?: string) =>
      run(
        process.execPath,
        [fixture.build, 'direct', output, plan.source, ...(staged ? [staged] : [])],
        {
          ...process.env,
          RUSTFLAGS: rustflags,
          CARGO_PROFILE_RELEASE_DEBUG: usesFramePointers ? 'line-tables-only' : undefined,
          CARGO_PROFILE_RELEASE_STRIP: usesFramePointers ? 'none' : undefined,
        },
      );
    const cachedBuild = (mode: BuildMode, stagingDirectory: string) =>
      prepareReusableCaseBuild(
        {
          mode,
          sourcePath,
          source,
          home,
          stagingDirectory,
          output,
          inputs,
          recipeSha256: fixture.hashes.build,
          features,
          rustflags,
        },
        build,
      );
    const built = cacheMode
      ? await cachedBuild(cacheMode, work)
      : await readCaseBuild(plan, source, output, pairedBuild, async () => {
          // Keep the checked copy in the case home until both arms have run.
          // The supervisor releases this home after the matched pair.
          if (features.length) await cachedBuild('reuse-build', plan.sharedBuild ? home : work);
          else await build();
        });
    executableSha256 = text(object(built.executable).sha256, 'release executable digest', sha256);
    if (plan.repetition === 0) {
      const reuse = object(built.buildReuse, 'cache preparation receipt');
      if (reuse.status !== 'hit' && reuse.retained !== true)
        throw new Error('The untimed preparer could not retain the executable for the comparison.');
    }
    phase = 'ordinary-play';
    const gameplayStarted = performance.now();
    preparationMs = gameplayStarted - preparationStarted;
    try {
      await run(process.execPath, [fixture.launch, 'direct', output, plan.source], {
        ...process.env,
        OPEN_LEGEND_PROFILE_CASE: JSON.stringify({
          mode: plan.mode,
          probeIds: plan.probeIds,
          seed: plan.seed,
          samplingProbability: plan.samplingProbability,
          warmupSeconds: plan.warmupSeconds,
          measureSeconds: plan.measureSeconds,
          drainSeconds: plan.drainSeconds,
          workDirectory: work,
          ...(plan.mode === 'sampled'
            ? { sampler: join(inputsRoot, 'profile', 'ol-profile-sampler.so') }
            : {}),
        }),
      });
    } catch (error) {
      // Keep usable partial evidence without hiding the subprocess failure
      // if the driver did not finish writing its result.
      raw = await readRaw(output).catch(() => ({}));
      throw error;
    } finally {
      gameplayMs = performance.now() - gameplayStarted;
    }
    phase = 'reduce-instrument';
    raw = await readRaw(output);
    if (plan.mode === 'enabled') object(await jsonFile(output, 'metrics.json', 128 * 1024 ** 2));
    if (plan.mode === 'sampled') {
      // The retained symbolizer uses this relative layout. The links live
      // outside evidence, and point only to this case's verified artifacts.
      await symlink(output, join(work, 'sampled'));
      await symlink(join(output, 'toolchain.json'), join(work, 'toolchain.json'));
      await run('python3', [join(inputsRoot, 'profile', 'symbolize.py'), work], process.env);
      await writeCpuEvidence(output, raw);
    }
  } catch (error) {
    failure = error;
  } finally {
    try {
      const stopped = await commands.shutdown({ timeoutMs: 4000 });
      if (stopped.unresolved !== 0)
        throw new Error('Managed commands did not close. The supervisor retains the workspace.');
      await rm(work, { force: true, recursive: true });
      if (plan.sharedBuild?.role === 'second')
        await rm(pairedBuild, { force: true, recursive: true });
    } catch (error) {
      cleanup = 'case workspace cleanup failed';
      if (!failure) {
        phase = 'cleanup-case-workspace';
        failure = error;
      }
    }
  }
  const workload = await writeCaseEvidence(output, plan, raw);
  if (!failure && !Object.values(workload.checks).every(Boolean)) {
    phase = 'qualify-workload';
    failure = new Error('The actual gameplay journey did not satisfy the frozen case assertions.');
  }
  const completedAt = new Date().toISOString();
  await writeJson(join(output, 'manifest.json'), {
    id: plan.id,
    source: plan.source,
    toolSource: plan.toolSource,
    comparisonIdentity: plan.comparisonIdentity,
    runnerCaseId: plan.runnerCaseId,
    sharedBuild: plan.sharedBuild,
    mode: plan.mode,
    probeIds: plan.probeIds,
    samplingProbability: plan.samplingProbability,
    samplingSeed: plan.seed,
    executableSha256,
    inputHashes: plan.inputHashes,
    adaptedInputs,
    sourceArchiveSha256: source.archiveSha256,
    runId: execution.runId,
    generation: execution.generation,
    instanceType: hardware.instanceType,
    instanceId: text(machine.instanceId, 'owned worker instance'),
    hardware,
    databaseIdHash: createHash('sha256').update(database.pathname).digest('hex'),
    build: {
      profile: 'release',
      features,
      framePointers: rustflags !== undefined,
    },
    ...(cacheMode ? { preparationMs, gameplayMs } : {}),
    initializedAt,
    completedAt,
  });
  await writeJson(join(output, 'completion.json'), {
    status: failure ? 'failed' : 'completed',
    ...(failure ? { reason: phase, failureCode: safeFailureCode(failure) } : {}),
    cleanup,
  });
  if (failure)
    throw new Error(
      `The Rust profile case stopped at ${phase}. Preserve the original worker artifacts.`,
      { cause: failure },
    );
}

/** Keep the operating system failure classification without saving arbitrary
 * exception text, paths, environment values or subprocess arguments.
 */
function safeFailureCode(failure: unknown) {
  if (
    failure instanceof Error &&
    'code' in failure &&
    typeof failure.code === 'string' &&
    /^(?:E[A-Z0-9_]+|ERR_[A-Z0-9_]+)$/.test(failure.code) &&
    failure.code.length <= 32
  ) {
    return failure.code;
  }
  return undefined;
}
