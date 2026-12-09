// Authored episodes stop at proposals. This adapter owns only immutable local
// declarations and private collection; the signed Lab owns dispatch and evidence.
import { createHash, randomUUID } from 'node:crypto';
import { mkdir, rm } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { isDeepStrictEqual } from 'node:util';
import { json } from '../verification-workers/files.mjs';
import { openLab } from './session.mjs';

export const authoredRoot = fileURLToPath(new URL('../../.data/npc-behavior/', import.meta.url));
export const portableId = (value) =>
  typeof value === 'string' && /^[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}$/.test(value);
const object = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const nonempty = (value) => typeof value === 'string' && value.trim().length > 0;
const positive = (value) => Number.isSafeInteger(value) && value > 0;
const hash = (value) => createHash('sha256').update(JSON.stringify(value)).digest('hex');
const terminal = (state) => ['prepared', 'completed', 'failed', 'interrupted'].includes(state);

export function validateAuthored(spec) {
  if (
    !object(spec) ||
    spec.kind !== 'authored-decision' ||
    !portableId(spec.id) ||
    typeof spec.caseId !== 'string' ||
    !/^S[0-9]{1,95}$/.test(spec.caseId) ||
    !['caseRevision', 'packetRevision', 'actionRevision'].every((key) => nonempty(spec[key])) ||
    !['coarse', 'sophisticated'].includes(spec.condition) ||
    !(spec.profile === null || nonempty(spec.profile)) ||
    !positive(spec.repeat) ||
    !object(spec.configuration) ||
    !object(spec.limits) ||
    !positive(spec.limits.maxCalls) ||
    !positive(spec.limits.wallSeconds) ||
    !Number.isSafeInteger(spec.limits.wallSeconds * 1000 + Date.now()) ||
    !Array.isArray(spec.turns) ||
    !spec.turns.length
  )
    throw new Error(
      'Authored episodes require portable IDs, case/packet/action revisions, a condition, profile, repeat, configuration, finite call/wall limits and ordered turns.',
    );
  const seen = new Set();
  for (const [index, turn] of spec.turns.entries()) {
    if (
      !object(turn) ||
      !portableId(turn.turnId) ||
      !portableId(turn.participantId) ||
      seen.has(turn.turnId) ||
      !object(turn.context) ||
      (index === 0
        ? turn.predecessor !== undefined
        : turn.predecessor !== spec.turns[index - 1].turnId)
    )
      throw new Error(
        'Each authored turn needs a unique ID, participant, expanded context and exact preceding turn ID.',
      );
    if (
      turn.precedingEvidence !== undefined &&
      (index === 0 || !['own-response', 'heard-speech'].includes(turn.precedingEvidence))
    )
      throw new Error(
        'Previous response evidence requires a preceding turn and an explicit own-response or heard-speech acquisition.',
      );
    if (
      turn.precedingEvidence !== undefined &&
      (turn.participantId === spec.turns[index - 1].participantId) !==
        (turn.precedingEvidence === 'own-response')
    )
      throw new Error('Use own-response for the same participant or heard-speech for another.');
    if (turn.contextFile !== undefined || turn.prepareOnly !== undefined)
      throw new Error('Freeze expanded contexts; preparation mode belongs to the run invocation.');
    seen.add(turn.turnId);
  }
  return spec;
}

// Read referenced context once while planning. Frozen episodes then contain all
// model inputs and can be checked without mutable source files or world access.
export async function readEpisode(file) {
  const spec = await json(file);
  if (spec.kind !== 'authored-decision') return spec;
  if (!Array.isArray(spec.turns)) return validateAuthored(spec);
  for (const turn of spec.turns) {
    if (turn.contextFile === undefined) continue;
    if (!nonempty(turn.contextFile) || turn.context !== undefined)
      throw new Error('Choose one context file or embedded context for each authored turn.');
    turn.context = await json(resolve(dirname(file), turn.contextFile));
    delete turn.contextFile;
  }
  if (spec.reviewer?.files !== undefined) {
    if (
      !Array.isArray(spec.reviewer.files) ||
      !spec.reviewer.files.every(nonempty) ||
      spec.reviewer.documents !== undefined
    )
      throw new Error('Choose reviewer file paths or frozen reviewer documents, not both.');
    spec.reviewer.documents = [];
    for (const source of spec.reviewer.files)
      spec.reviewer.documents.push({ source, content: await json(resolve(dirname(file), source)) });
    delete spec.reviewer.files;
  }
  return validateAuthored(spec);
}

export function authoredPath(spec, root = authoredRoot) {
  validateAuthored(spec);
  if (resolve(root) !== resolve(authoredRoot))
    throw new Error(
      'Authored run evidence belongs under this repository’s .data/npc-behavior directory.',
    );
  return join(root, spec.caseId, spec.id + '.json');
}

function declaration(spec, declarationDigest) {
  const {
    caseId,
    caseRevision,
    packetRevision,
    actionRevision,
    condition,
    profile,
    repeat,
    configuration,
    limits,
  } = spec;
  return {
    kind: 'authored-decision',
    runId: spec.id,
    caseId,
    caseRevision,
    packetRevision,
    actionRevision,
    condition,
    profile,
    repeat,
    declarationDigest,
    configuration,
    limits,
  };
}

function identity(snapshot, result) {
  if (
    snapshot.runId !== result.id ||
    snapshot.definition?.declarationDigest !== result.declarationDigest
  )
    throw new Error('The server record belongs to a different frozen authored run.');
  return snapshot;
}

export async function openAuthoredLab(address, { parallelRuns = 1, collectOnly = false } = {}) {
  const host = await openLab(address, { parallelRuns, holdOnClose: false });
  try {
    if (collectOnly) await host.state();
    else await host.control({ requireManualPause: true });
    return host;
  } catch (error) {
    try {
      await host.close();
    } finally {
      throw error;
    }
  }
}

// A run file is exclusively created before registration. Updates use the same
// frozen identity and an exclusive collector lock; a process killed without its
// finally block leaves that lock for explicit inspection, never automatic replay.
export async function runAuthored(
  spec,
  { address, output = authoredRoot, execute = false, sourceRevision, collectOnly = false, session },
) {
  if (typeof sourceRevision !== 'string' || !/^[a-f0-9]{40}$/.test(sourceRevision))
    throw new Error('Use the declared source revision of the nominated Lab host.');
  const path = authoredPath(spec, output);
  const episodeSha256 = hash(spec);
  await mkdir(dirname(path), { recursive: true, mode: 0o700 });
  const lock = path + '.lock';
  try {
    await mkdir(lock, { mode: 0o700 });
  } catch (error) {
    if (error.code === 'EEXIST')
      throw new Error(
        'Another collector owns ' +
          lock +
          '; inspect that original process before removing a stale lock.',
      );
    throw error;
  }
  let host,
    result,
    ownsResult = false;
  const write = () => json(path, result);
  try {
    try {
      result = await json(path);
    } catch (error) {
      if (error.code !== 'ENOENT') throw error;
    }
    const mode = execute ? 'execute' : 'prepare';
    const existing = !!result;
    if (result) {
      if (
        result.id !== spec.id ||
        result.episodeSha256 !== episodeSha256 ||
        result.mode !== mode ||
        !isDeepStrictEqual(result.declaration, spec) ||
        result.sourceRevision !== sourceRevision
      )
        throw new Error(
          'An existing run has different frozen inputs, source revision or mode. Allocate a distinct run ID.',
        );
      if (result.export?.state === 'finalized' && result.readBack === 'verified') return result;
      if (
        typeof result.declarationDigest !== 'string' ||
        !/^[a-f0-9]{64}$/.test(result.declarationDigest)
      )
        throw new Error('This archived file has no current Lab registration identity.');
      ownsResult = true;
      delete result.readBack;
    } else {
      if (collectOnly)
        throw new Error('Collection requires the original private run file: ' + path);
      result = {
        kind: spec.kind,
        id: spec.id,
        caseId: spec.caseId,
        episodeSha256,
        // Each local invocation owns one server registration. A frozen packet
        // hash alone cannot distinguish separate collections of the same case.
        declarationDigest: hash({ episodeSha256, sourceRevision, mode, nonce: randomUUID() }),
        sourceRevision,
        mode,
        declaration: spec,
        status: 'started',
        startedAt: new Date().toISOString(),
        registration: 'not-submitted',
        submissions: [],
        coverage: ['Server evidence has not yet been collected.'],
      };
      await json(path, result, { exclusive: true });
      ownsResult = true;
    }
    host = await (session ? session() : openAuthoredLab(address, { collectOnly: existing }));
    const base = '/runs/' + encodeURIComponent(spec.id);
    let failure;
    if (!existing && !collectOnly) {
      try {
        await host.scope(spec.limits.wallSeconds * 1000, async (session) => {
          result.registration = 'pending';
          await write();
          let registered;
          try {
            registered = await session.request(
              '/runs',
              declaration(spec, result.declarationDigest),
            );
            if (registered.runId !== result.id || typeof registered.created !== 'boolean')
              throw new Error('The Lab returned an incomplete registration receipt.');
          } catch (error) {
            result.registration = error.code === 'authored-run-conflict' ? 'refused' : 'uncertain';
            throw error;
          }
          if (!registered.created) {
            result.registration = 'existing';
            throw new Error(
              'This registration already exists and can be inspected through collection.',
            );
          }
          result.registration = 'acknowledged';
          await write();
          for (const turn of spec.turns) {
            if (!execute && turn.predecessor) {
              result.submissions.push({
                turnId: turn.turnId,
                state: 'not-prepared',
                reason:
                  'The opening was prepared only. No original response exists for continuation.',
              });
              continue;
            }
            const submission = { turnId: turn.turnId, state: 'pending' };
            result.submissions.push(submission);
            await write();
            try {
              const {
                turnId,
                participantId,
                predecessor,
                context,
                intervention,
                precedingEvidence,
              } = turn;
              await session.request(base + '/turns', {
                declarationDigest: result.declarationDigest,
                turn: {
                  turnId,
                  participantId,
                  predecessor,
                  context,
                  intervention,
                  precedingEvidence,
                  prepareOnly: !execute,
                },
              });
              submission.state = 'acknowledged';
            } catch (error) {
              submission.state =
                error.status === 409 && error.code === 'authored-busy' ? 'unstarted' : 'uncertain';
              submission.reason = error.message;
              await write();
              throw error;
            }
            await write();
            const observed = await session.waitFor(async () => {
              const snapshot = identity(
                await session.request(base + '/authored?turnId=' + encodeURIComponent(turn.turnId)),
                result,
              );
              const original = snapshot.turns.find((row) => row.turnId === turn.turnId);
              return original && terminal(original.state) ? original : undefined;
            });
            submission.outcome = observed.state;
            await write();
            if (!['prepared', 'completed'].includes(observed.state))
              throw new Error('Original authored turn ended as ' + observed.state + '.');
          }
        });
      } catch (error) {
        failure = error;
        result.status = 'interrupted';
        result.reason = error.message;
        await write();
      }
    }
    // A known creation receipt permits finishing only this exact original.
    // Uncertain and pre-existing registrations are collected read-only.
    if (result.registration === 'acknowledged') {
      try {
        await host.scope(30000, async (session) => {
          const current = identity(await session.request(base + '/authored'), result);
          if (current.state === 'finalized') return;
          await session.request(base + '/finish', { declarationDigest: result.declarationDigest });
          await session.waitFor(async () => {
            const snapshot = identity(await session.request(base + '/authored'), result);
            return snapshot.state === 'finalized' ? snapshot : undefined;
          });
        });
      } catch (error) {
        result.finishObservation = error.message;
      }
    }
    try {
      result.export = identity(
        await host.request(base + '/export', undefined, { method: 'POST' }),
        result,
      );
      result.coverage = result.export.coverage;
      const complete =
        result.export.state === 'finalized' &&
        spec.turns.every((turn) =>
          result.export.turns.some(
            (row) =>
              row.turnId === turn.turnId && row.state === (execute ? 'completed' : 'prepared'),
          ),
        );
      const unstarted =
        result.export.turns.length === 0 && result.submissions[0]?.state === 'unstarted';
      result.status = complete ? 'completed' : unstarted ? 'unstarted' : 'partial';
      if (failure && !complete) result.reason = failure.message;
      else if (!complete && result.submissions.some((turn) => turn.state === 'not-prepared'))
        result.reason = 'The original response required by the later turns was not requested.';
    } catch (error) {
      result.status = 'interrupted';
      result.coverage = ['Exact server export unavailable: ' + error.message];
    }
    result.collectedAt = new Date().toISOString();
    await write();
    if (!isDeepStrictEqual(await json(path), result))
      throw new Error('Private run read-back differs from its collected record.');
    result.readBack = 'verified';
    await write();
    return result;
  } catch (error) {
    if (ownsResult) {
      result.status = 'interrupted';
      result.reason = error.message;
      await write();
    }
    throw error;
  } finally {
    try {
      if (!session) await host?.close();
    } finally {
      await rm(lock, { recursive: true });
    }
  }
}
