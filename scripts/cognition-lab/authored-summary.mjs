// Summaries retain identities and measured/accounting facts, never raw packets.
// The saved server ledger is authoritative; receipt prices remain estimates.
import { isDeepStrictEqual } from 'node:util';

const finite = (value) => typeof value === 'number' && Number.isFinite(value) && value >= 0;
const boolean = (value) => (typeof value === 'boolean' ? value : null);
const micros = (value) => (Number.isSafeInteger(value) && value >= 0 ? String(value) : null);

export function authoredEvidence(result) {
  const attempts = [],
    byStage = {};
  let stageRecords = 0;
  for (const turn of result?.export?.turns ?? []) {
    for (const stage of turn.stages ?? []) {
      stageRecords++;
      const name = typeof stage.details?.stage === 'string' ? stage.details.stage : 'unknown';
      byStage[name] = (byStage[name] ?? 0) + 1;
      const receipt = stage.ledgerReceipt ?? stage.terminal?.receipt;
      const ledger = stage.ledger;
      attempts.push({
        attemptId: stage.attemptId ?? null,
        turnId: turn.turnId,
        stage: name,
        preparedOnly: turn.packet?.prepareOnly === true,
        transportStarted: boolean(receipt?.transportStarted ?? stage.transportStarted),
        dispatched: boolean(receipt?.dispatched),
        responseReceived: boolean(receipt?.responseReceived),
        completionUncertain: boolean(receipt?.completionUncertain),
        requestedModel: receipt?.requestedModel ?? null,
        model: receipt?.model ?? null,
        latencyMs: finite(receipt?.latencyMs) ? receipt.latencyMs : null,
        receiptEstimatedCostUsd: finite(receipt?.estimatedCostUsd)
          ? receipt.estimatedCostUsd
          : null,
        usage: receipt?.usage ?? null,
        ledger: ledger
          ? {
              status: ledger.status,
              reservedMicroUsd: micros(ledger.reservedMicroUsd),
              spentMicroUsd: micros(ledger.spentMicroUsd),
            }
          : null,
      });
    }
  }
  return {
    available: !!result?.export,
    collectedAt: result?.collectedAt ?? null,
    stageRecords,
    byStage,
    attempts,
    costs: costFacts(attempts),
  };
}

function distinct(attempts) {
  const unique = new Map(),
    duplicates = new Set(),
    conflicts = new Set();
  let missingIds = 0;
  for (const attempt of attempts) {
    if (typeof attempt.attemptId !== 'string' || !attempt.attemptId) {
      missingIds++;
      continue;
    }
    const prior = unique.get(attempt.attemptId);
    if (prior) {
      duplicates.add(attempt.attemptId);
      if (!isDeepStrictEqual(prior, attempt)) conflicts.add(attempt.attemptId);
    } else unique.set(attempt.attemptId, attempt);
  }
  return { unique, duplicates, conflicts, missingIds };
}

// Original reservations are not added to settled charges. Pending rows count
// spent+reserved; uncertain rows retain their conservative recorded commitment.
// All micro-USD totals are decimal strings so large campaigns remain exact.
function costFacts(attempts) {
  const { unique, duplicates, conflicts, missingIds } = distinct(attempts);
  const rows = [...unique.values()].filter((row) => !conflicts.has(row.attemptId));
  const sum = (select) => {
    let amount = 0n,
      known = 0;
    for (const row of rows) {
      const value = select(row);
      if (value !== null) {
        amount += BigInt(value);
        known++;
      }
    }
    return { knownMicroUsd: known ? String(amount) : null, knownAttempts: known };
  };
  const estimates = rows.filter((row) => row.receiptEstimatedCostUsd !== null);
  return {
    uniqueAttempts: unique.size,
    duplicateAttemptIds: [...duplicates],
    conflictingAttemptIds: [...conflicts],
    recordsWithoutAttemptId: missingIds,
    transportStarted: rows.filter((row) => row.transportStarted === true).length,
    transportNotStarted: rows.filter((row) => row.transportStarted === false).length,
    transportUnknown: rows.filter((row) => row.transportStarted === null && !row.preparedOnly)
      .length,
    preparedOnly: rows.filter((row) => row.preparedOnly).length,
    originalReservations: sum((row) => row.ledger?.reservedMicroUsd ?? null),
    settledLedgerSpent: sum((row) =>
      row.ledger?.status === 'settled' ? row.ledger.spentMicroUsd : null,
    ),
    uncertainLedgerCommitments: sum((row) =>
      row.ledger?.status === 'uncertain' ? row.ledger.spentMicroUsd : null,
    ),
    pendingReservations: sum((row) =>
      row.ledger?.status === 'reserved' ? row.ledger.reservedMicroUsd : null,
    ),
    accountedCommitment: sum((row) => {
      const ledger = row.ledger;
      if (
        !ledger ||
        !['reserved', 'settled', 'uncertain'].includes(ledger.status) ||
        ledger.spentMicroUsd === null ||
        (ledger.status === 'reserved' && ledger.reservedMicroUsd === null)
      )
        return null;
      return String(
        BigInt(ledger.spentMicroUsd) +
          (ledger.status === 'reserved' ? BigInt(ledger.reservedMicroUsd) : 0n),
      );
    }),
    receiptEstimates: {
      knownUsd: estimates.length
        ? estimates.reduce((total, row) => total + row.receiptEstimatedCostUsd, 0)
        : null,
      knownAttempts: estimates.length,
    },
    missingLedgerAttemptIds: rows
      .filter((row) => !row.ledger && !row.preparedOnly)
      .map((row) => row.attemptId),
    missingEstimateAttemptIds: rows
      .filter((row) => row.receiptEstimatedCostUsd === null && !row.preparedOnly)
      .map((row) => row.attemptId),
    uncertainAttemptIds: rows
      .filter(
        (row) =>
          row.completionUncertain === true ||
          row.ledger?.status === 'uncertain' ||
          row.ledger?.status === 'reserved',
      )
      .map((row) => row.attemptId),
  };
}

export function authoredTotals(positions) {
  const rows = positions.filter((row) => row.kind === 'authored-decision');
  if (!rows.length) return undefined;
  const byStage = {};
  for (const row of rows)
    for (const [stage, count] of Object.entries(row.evidence.byStage))
      byStage[stage] = (byStage[stage] ?? 0) + count;
  return {
    stageRecords: rows.reduce((total, row) => total + row.evidence.stageRecords, 0),
    byStage,
    costs: costFacts(rows.flatMap((row) => row.evidence.attempts)),
    incompletePositions: rows
      .filter((row) => row.selected && row.status !== 'completed')
      .map((row) => ({ id: row.id, path: row.path, status: row.status })),
    unknownEvidencePositions: rows
      .filter(
        (row) =>
          row.selected &&
          (!row.evidence.available ||
            row.status === 'missing' ||
            row.evidence.costs.transportUnknown ||
            row.evidence.costs.recordsWithoutAttemptId ||
            row.evidence.costs.missingLedgerAttemptIds.length ||
            row.evidence.costs.conflictingAttemptIds.length),
      )
      .map((row) => ({ id: row.id, path: row.path })),
    uncertainCostPositions: rows
      .filter((row) => row.evidence.costs.uncertainAttemptIds.length)
      .map((row) => ({ id: row.id, path: row.path })),
    interpretation:
      'Transport start is handoff, not provider acknowledgement. Ledger commitments, settled ledger amounts and receipt price estimates are separate; missing facts are not zero cost. Repeated attempt IDs count once; conflicting facts are excluded from known subtotals.',
  };
}
