import { createNetworkOwner } from '@open-legend/network';
import { runRemoteProcess } from '@open-legend/network/node';
import { mkdir, mkdtemp, realpath } from 'node:fs/promises';
import { join, relative } from 'node:path';

import { prepareReusableCaseBuild } from './rust-profile/build-cache.js';
import { verifyExecutable } from './rust-profile/case-build.js';
import { hashFile, object, sha256, standardWorker, text } from './rust-profile/contract.js';
import { stageReleaseBuilder } from './rust-profile/fixture.js';
import { verifyMountedInputs } from './rust-profile/inputs.js';
import {
  assertWorkerPostgresDatabase,
  readVerifiedWorkerPostgres,
  readVerifiedWorkerSource,
} from './rust-profile/managed-postgres.js';

const commands = createNetworkOwner({ role: 'visibility-benchmark-process', capacity: 1 });

/** Run one bounded Node child and preserve its diagnostics in the supervisor's step log. */
export async function runVisibilityProcess(args: string[], timeoutMs: number) {
  const result = await commands.run({ timeoutMs }, (operation) =>
    runRemoteProcess(operation, { command: process.execPath, args, maxOutputBytes: 2 * 1024 ** 2 }),
  );
  process.stdout.write(result.stdout);
  process.stderr.write(result.stderr);
  if (result.signal || result.exitCode !== 0)
    throw new Error(`Visibility benchmark process ended with ${result.signal ?? result.exitCode}.`);
}

/** Build or verify one offline release for the entire comparison. The supervisor
 * retains the executable in the private case HOME until all runs finish. */
export async function buildVisibilityServer(output: string) {
  const env = (name: string) => text(process.env[name], name);
  const sourcePath = env('OPENLEGEND_VERIFICATION_MANIFEST');
  const { receipt: source, commit, execution } = await readVerifiedWorkerSource(sourcePath);
  await readVerifiedWorkerPostgres(env('OPENLEGEND_JOB_POSTGRES_OWNERSHIP'), execution);
  assertWorkerPostgresDatabase(new URL(env('OPEN_LEGEND_PROFILE_POSTGRES_URL')));
  const hardware = object(execution.hardware);
  if (
    commit !== env('OPENLEGEND_PROFILE_SOURCE_SHA') ||
    hardware.instanceType !== standardWorker.instanceType ||
    hardware.vcpus !== standardWorker.vcpus ||
    object(execution.machine).memoryMiB !== standardWorker.memoryMiB ||
    env('AI_BUDGET_USD') !== '0' ||
    process.env['OPENLEGEND_JOB_EXECUTION'] ||
    process.env['RUSTFLAGS'] !== undefined
  )
    throw new Error('Expected the supervised source and standard worker with a zero AI budget.');

  const inputs = await verifyMountedInputs(env('OPENLEGEND_JOB_INPUTS'));
  const home = await realpath(env('HOME'));
  const stagingDirectory = await mkdtemp(join(home, 'visibility-'));
  const lock = object(object(source.files)['native/Cargo.lock']);
  const features = ['benchmark-visibility'];
  const recipe = await stageReleaseBuilder(
    stagingDirectory,
    inputs,
    text(lock.sha256, 'supervised Cargo lock digest', sha256),
    { features, serial: true },
  );
  await mkdir(output, { mode: 0o700, recursive: true });
  const build = await prepareReusableCaseBuild(
    {
      mode: 'reuse-build',
      sourcePath,
      source,
      home,
      stagingDirectory,
      output,
      inputs,
      recipeSha256: await hashFile(recipe),
      features,
      rustflags: undefined,
    },
    (staged) =>
      runVisibilityProcess(
        [recipe, 'direct', output, commit, ...(staged ? [staged] : [])],
        4_200_000, // Includes toolchain extraction before the 65-minute serial Cargo deadline.
      ),
  );
  if (build.source !== commit || build.sourceArchiveSha256 !== source.archiveSha256)
    throw new Error('The benchmark build receipt identifies a different worker source.');
  const executable = object(build.executable);
  const path = text(executable.path, 'built executable path');
  return {
    ...(await verifyExecutable(home, relative(home, path), executable, true)),
    source: commit,
  };
}
