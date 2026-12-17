// One managed case keeps all comparisons on the same worker, build and PostgreSQL cluster.
// See witness-sustained-metrics.md#movement-with-fixed-visibility.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { externalDirectory } from '../model-files.js';
import {
  gitHash,
  identifier,
  jsonFile,
  object,
  standardWorker,
  text,
  writeJson,
} from './rust-profile/contract.js';
import { resolvePinnedInputs } from './rust-profile/inputs.js';
import {
  visibilityModes,
  visibilitySeconds,
  type VisibilityMode,
} from './witness-sustained-client-contract.js';
import { summarizeVisibility } from './witness-visibility-report.js';

// Preserve the order of the 4406123d comparison, including the alternating population.
const rounds: readonly (readonly VisibilityMode[])[] = [
  visibilityModes,
  [...visibilityModes].reverse(),
  ['0', '24', 'normal', '4', 'off'],
];
const populations = [1, 25];
const series = rounds.flatMap((round, r) =>
  round.flatMap((mode, i) =>
    ((r + i) % 2 ? [...populations].reverse() : populations).map((players) => ({
      label: `v-${players}-${mode}-${r}`,
      players,
      mode,
    })),
  ),
);

async function plan(taskId: string, file: string, revision: string) {
  const source = text(
    execFileSync('git', ['rev-parse', '--verify', '--end-of-options', revision + '^{commit}'], {
      encoding: 'utf8',
    }).trim(),
    'source commit',
    gitHash,
  );
  // The worker runs the benchmark in the requested build, including its client contracts.
  execFileSync('git', ['cat-file', '-e', source + ':scripts/performance/witness-visibility.ts']);
  const home = process.env['OPENLEGEND_VERIFICATION_HOME'];
  const bundles = await resolvePinnedInputs(
    home ? dirname(home) : join(homedir(), '.codex', 'verification', 'OpenLegend'),
  );
  await writeJson(externalDirectory(file), {
    taskId,
    cloudAllocationId: taskId,
    concurrency: 1,
    lifetime: 'durable',
    requireRetainedWorkers: true,
    // Original cold build and 30 runs took 46 minutes. Leave room for a cold
    // toolchain, variable game speed and the managed runner's cleanup window.
    deadlineSeconds: 5820,
    inputs: bundles.map(({ id, root, paths }) => ({ id, root, paths })),
    jobs: [
      {
        id: 'visibility',
        mode: 'batch',
        acceptance: 'measurement',
        timeoutSeconds: 5340,
        outputLimitBytes: 128 * 1024 ** 2,
        environment: {
          instanceType: standardWorker.instanceType,
          node: '24.13.0',
          pnpm: '10.33.0',
        },
        cases: [
          {
            id: 'main',
            source,
            inputs: bundles.map(({ id }) => ({ id, bundle: id })),
            steps: [
              {
                id: 'compare',
                argv: [
                  'node',
                  '--import',
                  'tsx',
                  'scripts/performance/witness-visibility.ts',
                  'worker',
                  '{results}',
                  '{inputs}',
                ],
              },
            ],
            requiredArtifacts: ['toolchain.json', 'series.json', 'summary.json'],
          },
        ],
      },
    ],
  });
  console.log(
    `Planned ${series.length} runs on committed source ${source}. Uncommitted edits are excluded.`,
  );
}

async function worker(output: string, inputs: string) {
  const { buildVisibilityServer, runVisibilityProcess } = await import(
    './witness-visibility-build.js'
  );
  const build = await buildVisibilityServer(output);
  await writeJson(join(output, 'series.json'), series);
  const failures = new Set<string>();
  const readRun = async (label: string) =>
    object(await jsonFile(output, label + '/result.json', 16 * 1024 ** 2));
  for (const { label, players, mode } of series) {
    console.log('Starting', label);
    // Each call owns a fresh database, Rust server and signed client process.
    try {
      await runVisibilityProcess(
        [
          '--import',
          'tsx',
          'scripts/performance/witness-sustained.ts',
          'visibility',
          String(players),
          String(visibilitySeconds),
          join(output, label),
          build.path,
          join(inputs, 'language'),
          join(inputs, 'driver'),
          mode,
        ],
        205_000,
      );
    } catch (error) {
      // Preserve independent repeats after a gameplay failure. Stop on broken
      // setup or cleanup rather than contaminate later results.
      const run = await readRun(label).catch(() => undefined);
      if (
        !run?.start ||
        !run.failure ||
        run.cleanupFailure ||
        object(run.disposableDatabase).removed !== true
      )
        throw error;
      failures.add(label);
    }
  }

  // Read a single cell at a time after measurement. Each 25-player run includes
  // up to 600 directed streams of positions, never an extra copy of the world.
  const cells = [];
  for (const players of populations) {
    for (const mode of visibilityModes) {
      const rows = series.filter((row) => row.players === players && row.mode === mode);
      if (rows.some((row) => failures.has(row.label))) continue;
      const runs = [];
      for (const row of rows) {
        const result = await readRun(row.label);
        const config = object(result.configuration);
        assert(
          result.source === build.source &&
            result.executableSha256 === build.sha256 &&
            config.scenario === 'visibility' &&
            config.visibilityMode === mode &&
            config.playerCount === players &&
            Array.isArray(result.players) &&
            result.players.length === players &&
            object(result.disposableDatabase).removed === true,
          'Unexpected build, workload or database cleanup in ' + row.label,
        );
        runs.push({ label: row.label, result });
      }
      cells.push(summarizeVisibility(runs));
    }
  }
  await writeJson(join(output, 'summary.json'), {
    source: build.source,
    executableSha256: build.sha256,
    failures: [...failures],
    cells,
  });
  assert(!failures.size, 'Incomplete comparisons. See summary.json and individual results.');
}

const [action, first, second, revision, ...extra] = process.argv.slice(2);
if (action === 'plan' && first && second && !extra.length)
  await plan(text(first, 'allocated task', identifier), second, revision ?? 'HEAD');
else if (action === 'worker' && first && second && revision === undefined)
  await worker(first, second);
else
  throw new Error('Usage: pnpm benchmark:visibility plan ALLOCATED_TASK NEW_PLAN.json [GIT_REF]');
