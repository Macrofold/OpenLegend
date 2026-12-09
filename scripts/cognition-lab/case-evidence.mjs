// Read-only navigation over retained study evidence. Reviews remain authoritative
// in their source files; this command neither grades nor chooses a best result.
import { readdir, readFile, stat } from 'node:fs/promises';
import { join, relative, resolve } from 'node:path';
import { parseArgs, promisify } from 'node:util';
import { execFile } from 'node:child_process';
import { pathToFileURL } from 'node:url';
import { authoredEvidence } from './authored-summary.mjs';

const archive = '.data/cognition-lab/npc-decision-study';
const rawRoot = '.data/npc-behavior';
const object = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const pointerKey = (key) => String(key).replaceAll('~', '~0').replaceAll('/', '~1');
// The reviewed row owns these links. The lookup displays them without opening
// any additional raw exports or choosing one review over another.
const runRelations = [
  'previousPath',
  'previousRunPath',
  'originalPath',
  'selectedPath',
  'priorPath',
  'comparedFullPath',
  'initialUnsentPath',
  'originalPreparedOnlyPath',
];
const sourceNames = new Set([
  'S160-screening-assessment.json',
  'semantic-reviews.json',
  'all-live-verified.json',
  'demonstrated-case-index.json',
  'manifest.json',
  'path-map.json',
  'paths.json',
]);
const sourceName = (name) =>
  sourceNames.has(name) ||
  /(?:^|[-_])(?:reviewed|assessment|assessments|verified|adjudicated)(?:[-_.]|$)/.test(name);

async function entries(path) {
  try {
    return (await readdir(path, { withFileTypes: true })).sort((a, b) =>
      a.name.localeCompare(b.name, 'en'),
    );
  } catch (error) {
    if (error.code === 'ENOENT') return [];
    throw error;
  }
}

// Enumerate metadata directories once per lookup. Do not read frozen episode or
// raw-run payloads; only named review/index JSON files are parsed by the caller.
async function sources(root, folder = archive) {
  const found = [];
  for (const entry of await entries(join(root, folder))) {
    const path = folder + '/' + entry.name;
    if (entry.isDirectory()) {
      if (!['episodes', 'node_modules', '.git'].includes(entry.name))
        found.push(...(await sources(root, path)));
    } else if (entry.isFile() && entry.name.endsWith('.json') && sourceName(entry.name)) {
      found.push(path);
    }
  }
  return found;
}

// Current reviewed panels use positions[] with each row's original path/grade.
// These few older documented layouts remain evidence sources, not new grading
// schemas. Return source JSON pointers so conflicting assessments stay visible.
function reviewRows(value) {
  const rows = [];
  const add = (items, pointer) => {
    if (!Array.isArray(items)) return false;
    items.forEach((row, index) => {
      if (!object(row)) return;
      const at = pointer + '/' + index;
      if (object(row.arms)) {
        for (const [arm, detail] of Object.entries(row.arms))
          if (object(detail))
            rows.push({
              row: { caseId: row.caseId, condition: row.condition, ...detail },
              pointer: at + '/arms/' + pointerKey(arm),
            });
      } else if (typeof row.newPath === 'string' && typeof row.newGrade === 'string') {
        rows.push({
          row: {
            ...row,
            grade: row.originalGrade ?? null,
            reason: row.originalReason ?? null,
            runFileSha256: row.originalDigest,
            reviewRole: 'original-arm',
          },
          pointer: at,
        });
        rows.push({
          row: {
            ...row,
            ...(object(row.review) ? row.review : {}),
            path: row.newPath,
            grade: row.newGrade,
            runFileSha256: row.newFileSha256,
            reviewRole: 'new-arm',
          },
          pointer: at,
        });
      } else rows.push({ row, pointer: at });
    });
    return true;
  };
  let supported = false;
  if (Array.isArray(value)) supported = add(value, '');
  if (!object(value)) return { rows, supported };
  supported = add(value.positions, '/positions') || supported;
  supported = add(value.positionsDetail, '/positionsDetail') || supported;
  if (object(value.panelRows)) {
    for (const [panel, items] of Object.entries(value.panelRows))
      supported = add(items, '/panelRows/' + pointerKey(panel)) || supported;
  }
  if (object(value.byCase)) {
    for (const [caseId, levels] of Object.entries(value.byCase)) {
      if (!object(levels)) continue;
      for (const [condition, items] of Object.entries(levels))
        supported =
          add(items, '/byCase/' + pointerKey(caseId) + '/' + pointerKey(condition)) || supported;
    }
  }
  if (object(value.scored)) {
    for (const [path, row] of Object.entries(value.scored)) {
      if (object(row)) rows.push({ row: { ...row, path }, pointer: '/scored/' + pointerKey(path) });
    }
    supported = true;
  }
  if (Array.isArray(value.positionEvidence)) {
    value.positionEvidence.forEach((position, index) => {
      for (const field of ['sameInputRuns', 'changedInputRuns']) {
        if (!Array.isArray(position[field])) continue;
        position[field].forEach((row, run) => {
          rows.push({
            row: {
              ...row,
              caseId: position.caseId,
              condition: position.condition,
              inputRelationship: field,
            },
            pointer: '/positionEvidence/' + index + '/' + field + '/' + run,
          });
        });
      }
    });
    supported = true;
  }
  // An adjudication records both the earlier and amended verdict. Do not replace
  // either with a synthetic latest/best grade or infer authority from file dates.
  if (Array.isArray(value.changes)) {
    value.changes.forEach((row, index) => {
      if (!object(row) || typeof row.path !== 'string') return;
      for (const field of ['original', 'final']) {
        if (typeof row[field + 'Grade'] !== 'string') continue;
        rows.push({
          row: {
            path: row.path,
            grade: row[field + 'Grade'],
            reason: row[field + 'Reason'],
            adjudication: field,
          },
          pointer: '/changes/' + index,
        });
      }
    });
  }
  return { rows, supported };
}

function rowPath(row) {
  return typeof row.path === 'string'
    ? row.path
    : typeof row.newPath === 'string'
      ? row.newPath
      : null;
}

function reviewSummary(row, source, pointer) {
  const assessment = object(row.assessment) ? row.assessment : row;
  const turns = Array.isArray(assessment.turns) ? assessment.turns : [];
  const attempts = turns.flatMap((turn) => (Array.isArray(turn.attempts) ? turn.attempts : []));
  const shapeStages =
    Array.isArray(row.shape) &&
    row.shape.every((stage) => object(stage) && typeof stage.stageId === 'string')
      ? row.shape
      : null;
  const stages = Array.isArray(row.stages)
    ? row.stages
    : Array.isArray(row.verifiedSentStages)
      ? row.verifiedSentStages
      : (shapeStages ?? attempts);
  const count = (read) => {
    const flags = stages.map(read);
    return flags.length && flags.every((flag) => typeof flag === 'boolean')
      ? flags.filter(Boolean).length
      : null;
  };
  return {
    source,
    pointer,
    grade: row.grade ?? row.behaviorGrade ?? assessment.grade ?? null,
    reason: row.reason ?? assessment.reason ?? null,
    turnReviews: turns.map((turn) => ({
      turnId: turn.turnId,
      grade: turn.grade ?? null,
      reason: turn.reason ?? null,
      scores: turn.scores ?? null,
    })),
    operationalStatus:
      row.operationalStatus ?? row.runStatus ?? assessment.runStatus ?? row.status ?? null,
    configuration: row.configuration ?? assessment.configuration ?? null,
    stageCounts: {
      recorded:
        Array.isArray(row.stages) || Array.isArray(row.verifiedSentStages) || shapeStages !== null
          ? stages.length
          : typeof row.stages === 'number'
            ? row.stages
            : attempts.length || null,
      sent: count((stage) => stage.sent ?? stage.transportStarted),
      returned: count(
        (stage) =>
          stage.responseReceived ??
          stage.receipt?.responseReceived ??
          stage.providerReceipt?.responseReceived ??
          (stage.outputAvailability === 'returned' ? true : undefined),
      ),
    },
    condition: row.condition ?? assessment.condition ?? null,
    variant: row.variant ?? null,
    arm: row.arm ?? row.experimentArm ?? null,
    relatedRunPaths: runRelations.flatMap((key) =>
      typeof row[key] === 'string' ? [{ relation: key, path: row[key] }] : [],
    ),
    comparison: row.comparison ?? row.purpose ?? row.experiment ?? null,
    inputRelationship: row.inputRelationship ?? null,
    adjudication: row.adjudication ?? null,
    reviewRole: row.reviewRole ?? null,
    pipelineComplete: row.pipelineComplete ?? null,
    recordedEpisodeSha256: row.episodeSha256 ?? null,
    recordedRunSha256:
      row.runFileSha256 ?? row.pathSha256 ?? assessment.runFileSha256 ?? assessment.sha256 ?? null,
    furtherReviewPath: row.reviewPath ?? row.gradeSource ?? null,
  };
}

async function exists(path) {
  try {
    return (await stat(path)).isFile();
  } catch (error) {
    if (error.code === 'ENOENT') return false;
    throw error;
  }
}

// Open exactly the explicitly selected run, reusing the existing transport and
// accounting interpretation. Full input/output bytes stay in the retained file;
// JSON pointers distinguish prepared input from the request actually sent.
async function inspectRun(root, path, caseId) {
  try {
    const run = JSON.parse(await readFile(join(root, path), 'utf8'));
    if (run.caseId !== caseId)
      return { unavailable: 'Raw record caseId differs from its directory.' };
    const evidence = authoredEvidence(run);
    return {
      status: run.status ?? null,
      mode: run.mode ?? null,
      sourceRevision: run.sourceRevision ?? null,
      configuration: run.declaration?.configuration ?? null,
      profile: run.declaration?.profile ?? null,
      condition: run.declaration?.condition ?? null,
      repeat: run.declaration?.repeat ?? null,
      declarationPointer: '/declaration',
      exportAvailability: evidence.available ? 'available' : 'unavailable',
      stageCounts: evidence.available
        ? {
            recorded: evidence.stageRecords,
            sent: evidence.costs.transportStarted,
            returned: evidence.attempts.filter((attempt) => attempt.responseReceived === true)
              .length,
            returnedUnknown: evidence.attempts.filter(
              (attempt) => attempt.responseReceived === null,
            ).length,
            preparedOnly: evidence.costs.preparedOnly,
            transportUnknown: evidence.costs.transportUnknown,
          }
        : null,
      coverage: run.coverage ?? null,
      turns: (run.export?.turns ?? []).map((turn, index) => ({
        turnId: turn.turnId,
        participantId: turn.packet?.participantId ?? null,
        status: turn.state ?? null,
        packetPointer: '/export/turns/' + index + '/packet',
        stages: (turn.stages ?? []).map((stage, stageIndex) => {
          const prefix = '/export/turns/' + index + '/stages/' + stageIndex;
          return {
            attemptId: stage.attemptId,
            stage: stage.details?.stage ?? null,
            transportStarted: stage.transportStarted ?? null,
            outputAvailability: stage.terminal?.outputAvailability ?? null,
            preparedInputPointer: stage.preparedInput == null ? null : prefix + '/preparedInput',
            actualInputPointer: stage.actualInput == null ? null : prefix + '/actualInput',
            rawOutputPointer: stage.rawOutput == null ? null : prefix + '/rawOutput',
            terminalPointer: stage.terminal == null ? null : prefix + '/terminal',
          };
        }),
      })),
    };
  } catch (error) {
    return {
      unavailable:
        error.code === 'ENOENT'
          ? 'Raw run file is missing.'
          : error instanceof SyntaxError
            ? 'Raw run file is not valid JSON.'
            : error.message,
    };
  }
}

export async function caseEvidence(root, caseId, runId, { details = false } = {}) {
  if (!/^S\d+$/.test(caseId))
    throw new Error('Use an exact stable case ID, for example S18 or S02.');
  if (runId !== undefined && !/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(runId))
    throw new Error('--run is a run ID without a directory or .json suffix.');
  const caseFolder = rawRoot + '/' + caseId;
  const runs = new Map();
  const ensure = (path) => {
    if (!runs.has(path)) runs.set(path, { path, reviews: [] });
    return runs.get(path);
  };
  for (const entry of await entries(join(root, caseFolder)))
    if (entry.isFile() && entry.name.endsWith('.json')) ensure(caseFolder + '/' + entry.name);
  const reviewSources = [];
  for (const source of await sources(root)) {
    try {
      const { rows, supported } = reviewRows(
        JSON.parse(await readFile(join(root, source), 'utf8')),
      );
      let matchingRows = 0;
      for (const { row, pointer } of rows) {
        const path = rowPath(row);
        if (!path || !path.startsWith(caseFolder + '/')) continue;
        const local = relative(join(root, caseFolder), resolve(root, path));
        if (local.startsWith('..') || local.includes('/') || local.includes('\\')) continue;
        ensure(caseFolder + '/' + local).reviews.push(reviewSummary(row, source, pointer));
        matchingRows++;
      }
      reviewSources.push({
        path: source,
        layout: supported ? 'reviewed-rows' : 'source-link-only',
        matchingRows,
      });
    } catch (error) {
      reviewSources.push({
        path: source,
        unavailable:
          error instanceof SyntaxError ? 'Review source is not valid JSON.' : error.message,
      });
    }
  }
  const caseRunCount = runs.size;
  const requestedPath = runId ? caseFolder + '/' + runId + '.json' : null;
  if (requestedPath) ensure(requestedPath);
  const output = [];
  for (const row of [...runs.values()].sort((a, b) => a.path.localeCompare(b.path, 'en'))) {
    row.rawAvailable = await exists(join(root, row.path));
    row.gradeAvailability = row.reviews.some((review) => review.grade !== null)
      ? 'recorded'
      : 'unavailable-in-supported-indexes';
    row.distinctRecordedGrades = [
      ...new Set(row.reviews.map((review) => review.grade).filter((grade) => grade !== null)),
    ];
    row.reviewsDisagree = row.distinctRecordedGrades.length > 1;
    row.rawDetails =
      row.path === requestedPath
        ? await inspectRun(root, row.path, caseId)
        : {
            unavailable:
              'Not opened; use --run with this run ID for exact metadata and capture pointers.',
          };
    output.push(row);
  }
  const shown = requestedPath ? output.filter((row) => row.path === requestedPath) : output;
  const relevantSources = new Set(
    shown.flatMap((row) => row.reviews.map((review) => review.source)),
  );
  const compact = (row) => ({
    path: row.path,
    rawAvailable: row.rawAvailable,
    gradeAvailability: row.gradeAvailability,
    conditions: [...new Set(row.reviews.map((review) => review.condition).filter(Boolean))],
    operationalStatuses: [
      ...new Set(row.reviews.map((review) => review.operationalStatus).filter(Boolean)),
    ],
    reviewCount: row.reviews.length,
    distinctRecordedGrades: row.distinctRecordedGrades,
    reviewsDisagree: row.reviewsDisagree,
  });
  return {
    root,
    caseId,
    status: output.some((row) => row.rawAvailable || row.reviews.length)
      ? 'located'
      : 'no-retained-case-evidence',
    interpretation:
      'No grading, winning-run selection, hash re-verification or provider calls. All discovered review versions remain visible; null metadata is unavailable, not zero or a pass. Use --run for exact review/capture pointers or --details for full case reviews and all source manifests; unsupported manifests may contain additional historical reviews.',
    archive,
    runDirectory: caseFolder,
    runCount: caseRunCount,
    returnedRunCount: shown.length,
    requestedRun: requestedPath
      ? { path: requestedPath, rawAvailable: shown[0].rawAvailable }
      : null,
    rawFilesOpened:
      requestedPath && output.some((row) => row.rawAvailable && row.path === requestedPath) ? 1 : 0,
    sourceSummary: {
      discovered: reviewSources.length,
      unavailable: reviewSources.filter((source) => source.unavailable).length,
      sourceLinkOnly: reviewSources.filter((source) => source.layout === 'source-link-only').length,
    },
    reviewSources:
      details && !requestedPath
        ? reviewSources
        : reviewSources.filter((source) => relevantSources.has(source.path)),
    runs: requestedPath || details ? shown : shown.map(compact),
  };
}

// Primary checkout discovery is local Git metadata only. The archive owner's
// completed verification marker selects its retained copy; lookup does not
// recopy, merge newer worktree evidence or repeat the archive's digest scan.
async function evidenceRoot(explicit) {
  if (explicit) return { root: resolve(explicit), selection: 'explicit' };
  const run = promisify(execFile);
  let current = resolve('.');
  try {
    const top = await run('git', ['rev-parse', '--show-toplevel'], { cwd: current });
    current = top.stdout.trim();
    const list = await run('git', ['worktree', 'list', '--porcelain', '-z'], { cwd: current });
    const primary = list.stdout
      .split('\0')
      .find((field) => field.startsWith('worktree '))
      ?.slice(9);
    const marker = archive + '/archive-verification.json';
    if (primary) {
      try {
        const verification = JSON.parse(await readFile(join(primary, marker), 'utf8'));
        const raw = await stat(join(primary, rawRoot));
        const reviews = await stat(join(primary, archive));
        if (verification.status === 'verified' && raw.isDirectory() && reviews.isDirectory())
          return {
            root: primary,
            selection: 'primary-verified-archive',
            marker,
            currentCheckout: current,
            note: 'Archive verification is recorded, not repeated by this lookup. Newer local evidence is not overlaid; use --root for that checkout and synchronize the final archive.',
          };
      } catch (error) {
        if (error.code !== 'ENOENT' && !(error instanceof SyntaxError)) throw error;
      }
    }
    return {
      root: current,
      selection: 'current-checkout',
      note: 'No completed primary archive verification marker was available.',
    };
  } catch (error) {
    return {
      root: current,
      selection: 'current-checkout',
      note: 'Primary archive discovery unavailable: ' + error.message,
    };
  }
}

async function main() {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      root: { type: 'string' },
      run: { type: 'string' },
      details: { type: 'boolean' },
      help: { type: 'boolean' },
    },
  });
  if (values.help) {
    process.stdout.write(
      'Usage: node scripts/cognition-lab/case-evidence.mjs S18 [--root CHECKOUT] [--run RUN_ID] [--details]\nRead-only JSON navigation. Default lists compact run/grade summaries; --run returns and opens only that run with its exact review pointers. --details includes full case reviews and source manifests. Without --root, prefer the primary checkout with an archive-verification.json status of verified; otherwise use the current checkout. Newer local runs are not overlaid. Future reviewed panels should retain positions[] rows with caseId, path, condition, grade and reason in a *-reviewed.json index. No review is recomputed or overwritten.\n',
    );
    return;
  }
  if (positionals.length !== 1) throw new Error('Supply one stable case ID; use --help for usage.');
  const rootSelection = await evidenceRoot(values.root);
  process.stdout.write(
    JSON.stringify(
      {
        rootSelection,
        ...(await caseEvidence(rootSelection.root, positionals[0], values.run, {
          details: values.details,
        })),
      },
      null,
      2,
    ) + '\n',
  );
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href)
  main().catch((error) => {
    process.stderr.write(error.message + '\n');
    process.exitCode = 1;
  });
