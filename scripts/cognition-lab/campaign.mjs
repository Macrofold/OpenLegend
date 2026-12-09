// A frozen index retains every declared position, including unselected and
// unfinished episodes. Script settings never grant access to a Lab or provider.
import { parseArgs } from 'node:util';
import { mkdir } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { fileURLToPath } from 'node:url';
import { json } from '../verification-workers/files.mjs';
import { planWorkers } from './workers.mjs';
import { episodeDigest, runEpisode, validateEpisode } from './episode.mjs';
import { openAuthoredLab, portableId, readEpisode, runAuthored } from './authored.mjs';
import { authoredEvidence, authoredTotals } from './authored-summary.mjs';

async function freeze(file, value) {
  try {
    await json(file, value, { exclusive: true });
  } catch (error) {
    if (error.code !== 'EEXIST' || !isDeepStrictEqual(await json(file), value))
      throw new Error('Frozen output differs: ' + file);
  }
}

async function position(index, row) {
  const spec = validateEpisode(await json(join(dirname(index), 'episodes', row.id + '.json')));
  const authored = spec.kind === 'authored-decision';
  if (
    spec.id !== row.id ||
    episodeDigest(spec) !== row.sha256 ||
    authored !== (row.kind === 'authored-decision') ||
    (authored && spec.caseId !== row.caseId)
  )
    throw new Error('A frozen episode differs from its index.');
  return spec;
}

async function auditedIndex(file) {
  const index = await json(file);
  if (
    !/^[a-f0-9]{40}$/.test(index.sourceRevision ?? '') ||
    !Array.isArray(index.positions) ||
    new Set(index.positions.map((p) => p.id)).size !== index.positions.length ||
    index.positions.some((p) => !portableId(p.id) || !/^[a-f0-9]{64}$/.test(p.sha256))
  )
    throw new Error('Invalid campaign position or digest.');
  return index;
}

async function main() {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      input: { type: 'string' },
      index: { type: 'string' },
      output: { type: 'string' },
      select: { type: 'string', multiple: true },
      origin: { type: 'string' },
      collected: { type: 'string' },
      execute: { type: 'boolean', default: false },
      concurrency: { type: 'string' },
    },
  });
  const [command] = positionals;
  if (
    positionals.length !== 1 ||
    !values.output ||
    !['plan', 'run', 'collect', 'aggregate', 'workers'].includes(command)
  )
    throw new Error(
      'Choose plan --input FILE, run/collect --index INDEX --origin URL [--execute], or aggregate --index INDEX --collected DIR, each with --output DIR.',
    );
  const out = resolve(values.output);
  const concurrency = values.concurrency === undefined ? 1 : Number(values.concurrency);
  if (
    !Number.isSafeInteger(concurrency) ||
    concurrency < 1 ||
    (values.concurrency !== undefined && command !== 'run')
  )
    throw new Error(
      'Only run accepts a positive integer --concurrency. Native episodes remain serial.',
    );
  if (command === 'plan') {
    if (!values.input || values.execute || values.index || values.origin || values.collected)
      throw new Error('Plan accepts --input and optional --select IDs.');
    const file = resolve(values.input),
      declared = await json(file);
    if (
      !Array.isArray(declared.episodes) ||
      !declared.episodes.length ||
      !/^[0-9a-f]{40}$/.test(declared.sourceRevision) ||
      !Number.isSafeInteger(declared.expectedPositions) ||
      declared.expectedPositions < 1
    )
      throw new Error('Declare sourceRevision, expectedPositions and a complete list of episodes.');
    const episodes = [];
    for (const entry of declared.episodes) {
      if (typeof entry === 'string') {
        episodes.push(validateEpisode(await readEpisode(resolve(dirname(file), entry))));
        continue;
      }
      if (
        entry === null ||
        typeof entry !== 'object' ||
        Array.isArray(entry) ||
        Object.keys(entry).some((key) => !['template', 'runs'].includes(key)) ||
        typeof entry.template !== 'string' ||
        !entry.template.trim() ||
        !Array.isArray(entry.runs) ||
        !entry.runs.length
      )
        throw new Error('An authored repeat group needs a template file and explicit runs.');
      const template = await readEpisode(resolve(dirname(file), entry.template));
      if (template.kind !== 'authored-decision')
        throw new Error('Repeat groups apply only to authored decisions.');
      for (const run of entry.runs) {
        if (
          run === null ||
          typeof run !== 'object' ||
          Array.isArray(run) ||
          Object.keys(run).some((key) => !['id', 'repeat'].includes(key)) ||
          run.id === undefined ||
          run.repeat === undefined
        )
          throw new Error('Each repeat supplies only its explicit id and repeat number.');
        // Expand once at preparation; frozen episodes retain the ordinary complete
        // contract. Repeats cannot override model input, settings or review rules.
        episodes.push(validateEpisode({ ...template, id: run.id, repeat: run.repeat }));
      }
    }
    if (declared.expectedPositions !== episodes.length)
      throw new Error('expectedPositions must equal the number of expanded runs.');
    const positions = [],
      ids = new Set(),
      selection = new Set(values.select);
    for (const episode of episodes) {
      if (ids.has(episode.id)) throw new Error('Duplicate campaign position ' + episode.id);
      ids.add(episode.id);
      positions.push({
        id: episode.id,
        sha256: episodeDigest(episode),
        ...(episode.kind === 'authored-decision' && { kind: episode.kind, caseId: episode.caseId }),
        selected: selection.size === 0 || selection.has(episode.id),
      });
      await freeze(join(out, 'episodes', episode.id + '.json'), episode);
    }
    if ([...selection].some((id) => !ids.has(id)))
      throw new Error('One of the selected jobs does not exist.');
    await freeze(join(out, 'matrix-index.json'), {
      sourceRevision: declared.sourceRevision,
      ...(declared.review !== undefined && { review: declared.review }),
      positions,
    });
    return { positions: positions.length, selected: positions.filter((p) => p.selected).length };
  }
  if (command === 'workers') {
    if (
      !values.input ||
      !values.index ||
      values.origin ||
      values.execute ||
      values.select ||
      values.collected
    )
      throw new Error('Workers needs --index and --input WORKER_DECLARATION.');
    const file = resolve(values.index);
    return planWorkers(
      file,
      await auditedIndex(file),
      resolve(values.input),
      out,
      position,
      freeze,
    );
  }
  if (!values.index || values.input || values.select)
    throw new Error('Use a frozen --index for this operation.');
  const file = resolve(values.index),
    index = await auditedIndex(file);
  if (command === 'run' || command === 'collect') {
    if (!values.origin || values.collected)
      throw new Error('Choose the dedicated signed Lab origin.');
    const selected = index.positions.filter((p) => p.selected);
    const authored = selected.every((row) => row.kind === 'authored-decision');
    if (!authored && selected.some((row) => row.kind === 'authored-decision'))
      throw new Error('Keep authored decisions and mutable native episodes in separate campaigns.');
    if (!authored && (concurrency !== 1 || command === 'collect'))
      throw new Error('Parallel execution and collect require an entirely authored campaign.');
    // Native preflight remains serial at execution and validates the whole
    // selected matrix. Authored workers admit their own exact packet on demand.
    const nativeSpecs = authored
      ? []
      : await Promise.all(selected.map((row) => position(file, row)));
    const results = [];
    let authoredSession;
    const parallelRuns = Math.min(concurrency, selected.length);
    const session = () =>
      (authoredSession ??= openAuthoredLab(values.origin, {
        parallelRuns,
        collectOnly: command === 'collect',
      }));
    // Authored runs have independent immutable inputs. The host still owns its
    // finite admission and task-wide funding; busy positions are not retried.
    let next = 0;
    const consume = async () => {
      while (next < selected.length) {
        const i = next++;
        const row = selected[i];
        if (authored) {
          try {
            const spec = await position(file, row);
            const { status, reason } = await runAuthored(spec, {
              address: values.origin,
              output: out,
              execute: values.execute,
              sourceRevision: index.sourceRevision,
              collectOnly: command === 'collect',
              session,
            });
            results[i] = { status, reason };
          } catch (error) {
            // Preserve the original file and finish unrelated positions. A local
            // failure or busy response never allocates a replacement experiment.
            results[i] = { status: 'interrupted', reason: error.message };
          }
          continue;
        }
        // Native episodes share one mutable clock/controller and remain serial.
        const spec = nativeSpecs[i];
        const folder = join(out, row.id);
        let past;
        try {
          past = await json(join(folder, 'episode.json'));
        } catch (error) {
          if (error.code !== 'ENOENT') throw error;
        }
        if (past) {
          if (
            past.status === 'completed' &&
            past.episodeSha256 === row.sha256 &&
            past.mode === (values.execute ? 'execute' : 'prepare')
          ) {
            results[i] = { status: past.status };
            continue;
          }
          throw new Error(
            'An earlier native run exists. Inspect its original IDs in ' +
              folder +
              ' before starting a distinct experiment.',
          );
        }
        await mkdir(out, { recursive: true, mode: 0o700 });
        const { status, reason } = await runEpisode(spec, {
          address: values.origin,
          output: folder,
          execute: values.execute,
        });
        results[i] = { status, reason };
      }
    };
    try {
      await Promise.all(Array.from({ length: parallelRuns }, consume));
    } finally {
      // One current signed controller owns all concurrent requests, without
      // sharing any model packet or continuation state between runs.
      if (authoredSession) await (await authoredSession.catch(() => null))?.close();
    }
    return {
      selected: selected.length,
      completed: results.filter((r) => r.status === 'completed').length,
      failures: results.flatMap((r, i) =>
        r.status === 'completed'
          ? []
          : [{ id: selected[i].id, status: r.status, reason: r.reason }],
      ),
      mode: values.execute ? 'execute' : 'prepare',
    };
  }
  if (!values.collected || values.origin || values.execute)
    throw new Error('Aggregate needs --collected; it opens only local results.');
  const rows = [];
  for (const row of index.positions) {
    const spec = await position(file, row);
    let result;
    const paths =
      spec.kind === 'authored-decision'
        ? [resolve(values.collected, spec.caseId, spec.id + '.json')]
        : ['episode.json', 'cases/episode/results/episode/episode.json'].map((name) =>
            resolve(values.collected, row.id, name),
          );
    for (const name of paths) {
      try {
        result = await json(name);
        break;
      } catch (error) {
        if (error.code !== 'ENOENT') throw error;
      }
    }
    if (result && (result.id !== row.id || result.episodeSha256 !== row.sha256))
      throw new Error('A collected result belongs to another episode.');
    if (
      result &&
      spec.kind === 'authored-decision' &&
      (result.sourceRevision !== index.sourceRevision || result.caseId !== spec.caseId)
    )
      throw new Error('A collected authored result has a different source revision or case.');
    rows.push({
      ...row,
      status: result?.status ?? (row.selected ? 'missing' : 'unselected'),
      mode: result?.mode ?? null,
      ...(spec.kind === 'authored-decision' && {
        path: paths[0],
        coverage: result?.coverage ?? ['Run file unavailable.'],
        turns: result?.export?.turns.map(({ turnId, state }) => ({ turnId, state })) ?? [],
        evidence: authoredEvidence(result),
      }),
      steps:
        result?.steps?.map((s) => ({
          jobId: s.jobId,
          stage: s.prepared?.stage,
          inputSha256: s.prepared?.inputSha256,
          interval: s.interval,
          outcome: s.outcome,
        })) ?? [],
    });
  }
  const authored = authoredTotals(rows);
  await freeze(join(out, 'summary.json'), {
    sourceRevision: index.sourceRevision,
    positions: rows,
    ...(authored && { authored }),
  });
  return { positions: rows.length, completed: rows.filter((r) => r.status === 'completed').length };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const result = await main();
    console.log(JSON.stringify(result));
    if (result.failures?.length) process.exitCode = 1;
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
