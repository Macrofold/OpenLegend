import { parseSourceJson } from './native-source-preparation.js';
import { sqlRowBatches } from './sql-rows.js';
import {
  accountClass,
  ensureExperienceAccounting,
  experienceMaintenancePressure,
  updateWorld,
  appendedRecordCount,
  type WorldState,
  type ExperienceEntry,
  type PersonalSourceRef,
} from '@open-legend/domain';
import {
  accountRetentionMetadata,
  type AccountRetentionMetadata,
} from './retention-record-metadata.js';
import { personalAccountRecordId, personalAccountRevision } from './personal-accounts.js';
import type { SavedWorld } from './saved-world.js';
import type { SqlDatabase } from './sql-database.js';
import type { RecordChanges, RowChange } from './world-records.js';
import type { RetentionRow, RetentionTable } from './retention-metadata-queries.js';
import {
  sourceArchiveChargesSql,
  sourceVersionPriority,
  type SourceVersionCategory as Category,
  sourceDependentClassesSql,
  sourceLearningRevisionSql,
  sourcePredecessorSql,
  sourceRetiredBodiesSql,
  SOURCE_VERSION_TABLES as tables,
} from './source-version-queries.js';

export { SOURCE_RETENTION_CLOSURE_ROUNDS } from './source-version-queries.js';

export interface VersionKey {
  actorId: string;
  kind: string;
  id: string;
  revision: string;
}
export interface RetainedSourceVersion extends VersionKey {
  payload?: string;
  category: Category;
  bytes: number;
}
export interface SourceVersionState {
  category: Category;
  bytes: number;
}
export interface SourceVersionChange extends VersionKey {
  expectedPrior: SourceVersionState | null;
  desired: (SourceVersionState & { payload?: string }) | null;
}
export interface SourceVersionPlan {
  changes: SourceVersionChange[];
}
export interface SourceVersionContext {
  readonly worldId: string;
  readonly forgotten: ReadonlyMap<string, ReadonlySet<string>>;
}
export interface SourceVersionPreparation {
  /** Exact current headers immediately before these mutations, including pending rows. */
  before: { get(table: RetentionTable, id: string): RetentionRow | undefined };
  actorIds?: readonly string[];
  /** Selected original bodies already hydrated by account retirement. */
  previous?: ReadonlyMap<string, ReadonlyMap<string, unknown>>;
}
const key = (value: VersionKey) =>
  JSON.stringify([value.actorId, value.kind, value.id, value.revision]);
const sourceKey = (actorId: string, kind: string, id: string) =>
  JSON.stringify([actorId, kind, id]);
const zero = () => ({
  optional: { bytes: 0, count: 0 },
  required: { bytes: 0, count: 0 },
  speech: { bytes: 0, count: 0 },
});
export function sourceVersionPreparationNeeded(
  before: Pick<WorldState, 'memories' | 'experience'> | undefined,
  after: WorldState,
): boolean {
  if (!before) return false;
  if (before.experience?.privacyRevisions !== after.experience?.privacyRevisions) return true;
  if (before.experience?.summaries !== after.experience?.summaries) return true;
  for (const [old, next] of [
    [before.memories, after.memories],
    [before.experience?.awareness, after.experience?.awareness],
  ] as const) {
    if (old === next) continue;
    for (const actorId of new Set([...Object.keys(old ?? {}), ...Object.keys(next ?? {})])) {
      const a = old?.[actorId] ?? [],
        b = next?.[actorId] ?? [];
      if (a === b) continue;
      const appended = appendedRecordCount(a, b);
      if (appended === undefined && a.length) return true;
      if (
        b
          .slice(appended === undefined ? 0 : b.length - appended)
          .some((value) => 'manifest' in value && !!value.manifest)
      )
        return true;
    }
  }
  return false;
}
/** Existing TypeScript ownership applies the same exact plan to its own
 * account counters. Native callers capture the finite context and apply that
 * plan through their sole temporal/accounting journal before acceptance. */
export async function prepareSourceVersions(
  db: SqlDatabase,
  state: SavedWorld,
  changes: RecordChanges,
  preparation: SourceVersionPreparation,
): Promise<{ state: SavedWorld; plan: SourceVersionPlan }> {
  const actors = new Set<string>();
  for (const [kind, table] of Object.entries(tables))
    for (const id of [
      ...(changes.deletes.get(table) ?? []),
      ...(changes.writes.get(table) ?? []).map((row) => row.id),
    ])
      actors.add((parseSourceJson(id) as string[])[kind === 'memory' ? 2 : 3]!);
  const forgotten = new Map(
    [...actors].map((actor) => [actor, new Set(state.world.experience?.forgotten[actor])]),
  );
  const plan = await prepareSourceVersionPlan(
    db,
    { worldId: state.world.id, forgotten },
    changes,
    preparation,
  );
  const world = applySourceVersionAccounting(state.world, plan);
  return { state: world === state.world ? state : { ...state, world }, plan };
}

/** Exact selected source/version planning reads encoded changed records and
 * immutable actor privacy only. It retains the same bounded SQL predecessor,
 * dependency and archive queries; no native caller supplies a world adapter. */
export async function prepareSourceVersionPlan(
  db: SqlDatabase,
  context: SourceVersionContext,
  changes: RecordChanges,
  preparation: SourceVersionPreparation,
): Promise<SourceVersionPlan> {
  const selected = preparation.actorIds && new Set(preparation.actorIds);
  type Changed = {
    actorId: string;
    kind: keyof typeof tables;
    recordId: string;
    prior: RetentionRow | undefined;
    row?: RowChange;
    next?: ExperienceEntry;
    nextMetadata?: AccountRetentionMetadata;
    nextRevision?: string;
  };
  const changed: Changed[] = [];
  const affected = new Map<string, VersionKey>();
  const include = (actorId: string, source: PersonalSourceRef) => {
    if (!Object.hasOwn(tables, source.kind)) return;
    const value = { actorId, kind: source.kind, id: source.id, revision: source.revision };
    affected.set(key(value), value);
  };
  for (const [kind, table] of Object.entries(tables) as Array<
    [keyof typeof tables, (typeof tables)[keyof typeof tables]]
  >) {
    const writes = new Map((changes.writes.get(table) ?? []).map((row) => [row.id, row]));
    const missing = new Map<string, Changed>();
    for (const recordId of new Set([...(changes.deletes.get(table) ?? []), ...writes.keys()])) {
      const path = parseSourceJson(recordId) as string[],
        actorId = path[kind === 'memory' ? 2 : 3]!;
      if (selected && !selected.has(actorId)) continue;
      if (!context.forgotten.has(actorId))
        throw new Error('Selected exact source privacy metadata is unavailable.');
      const row = writes.get(recordId);
      const next = row
        ? ({ source: kind, value: parseSourceJson(row.payload) } as ExperienceEntry)
        : undefined;
      const item: Changed = {
        actorId,
        kind,
        recordId,
        prior: preparation.before.get(table, recordId),
        ...(row ? { row } : {}),
        ...(next
          ? {
              next,
              nextMetadata: accountRetentionMetadata(next),
              nextRevision: personalAccountRevision(row!.payload),
            }
          : {}),
      };
      changed.push(item);
      if (!row?.create && !item.prior) missing.set(recordId, item);
    }
    // The finite catalogue can omit selected cold predecessors. Resolve only
    // those exact keys, once per bounded table batch in the same live-before cut.
    for (const batch of sqlRowBatches(
      [...missing.values()].map((item) => [item.actorId, item.recordId]),
    )) {
      const requests = batch.map(([actor_id, id]) => ({ actor_id, id }));
      for (const old of await db
        .prepare(sourcePredecessorSql(table, '?', '?'))
        .all(JSON.stringify(requests), context.worldId)) {
        const item = missing.get(String(old['id']))!;
        item.prior = {
          table,
          id: item.recordId,
          parent: String(old['parent_id']),
          position: Number(old['position']),
          actorId: item.actorId,
          columns: old,
          encodedBytes: Number(old['encoded_bytes']),
        };
      }
    }
    for (const item of missing.values())
      if (!item.prior) {
        if (item.row) item.row.create = true;
        else if (!changes.expired?.get(table)?.includes(item.recordId))
          throw new Error('Changed account requires its exact previous metadata.');
      }
  }
  const changedRevisions = new Map<string, string>();
  const learning = new Map<string, { actorId: string; kind: keyof typeof tables; id: string }>();
  for (const item of changed) {
    const { actorId, prior, next, nextMetadata } = item;
    if (prior) {
      include(actorId, {
        kind: item.kind,
        id: String(prior.columns['source_id']),
        revision: String(prior.columns['account_revision']),
      });
      for (const source of (prior.columns['retention_metadata'] as AccountRetentionMetadata)
        .versions)
        include(actorId, source);
    }
    if (nextMetadata) for (const source of nextMetadata.versions) include(actorId, source);
    const id = next
      ? next.source === 'awareness'
        ? next.value.eventId
        : next.value.id
      : prior && String(prior.columns['source_id']);
    const revision = item.nextRevision ?? prior?.columns['account_revision'];
    if (id && revision) changedRevisions.set(sourceKey(actorId, item.kind, id), String(revision));
    for (const source of [
      ...(prior ? (prior.columns['retention_metadata'] as AccountRetentionMetadata).learning : []),
      ...(nextMetadata?.learning ?? []),
    ])
      if (Object.hasOwn(tables, source.kind))
        learning.set(sourceKey(actorId, source.kind, source.id), {
          actorId,
          kind: source.kind as keyof typeof tables,
          id: source.id,
        });
  }
  const unresolved = new Map<keyof typeof tables, Array<{ actorId: string; id: string }>>();
  for (const [id, source] of learning) {
    const revision =
      changedRevisions.get(id) ??
      preparation.before.get(
        tables[source.kind],
        personalAccountRecordId(source.actorId, source.kind, source.id),
      )?.columns['account_revision'];
    if (revision) {
      include(source.actorId, { kind: source.kind, id: source.id, revision: String(revision) });
      continue;
    }
    let group = unresolved.get(source.kind);
    if (!group) unresolved.set(source.kind, (group = []));
    group.push(source);
  }
  // Learning aliases bind to exact revisions. Multiple changed owners can share
  // one alias; resolve it once, with no per-reference SQL or changed.find walk.
  for (const [kind, sources] of unresolved)
    for (const batch of sqlRowBatches(sources.map((source) => [source.actorId, source.id]))) {
      const requests = batch.map(([actor_id, source_id]) => ({ actor_id, source_id }));
      const found = new Map<string, string>();
      for (const row of await db
        .prepare(sourceLearningRevisionSql(tables[kind], '?', '?'))
        .all(JSON.stringify(requests), context.worldId))
        found.set(
          sourceKey(String(row['actor_id']), kind, String(row['source_id'])),
          String(row['account_revision']),
        );
      for (const [actorId, id] of batch) {
        const revision = found.get(sourceKey(String(actorId), kind, String(id)));
        if (!revision) throw new Error('Exact learned-identity source is unavailable.');
        include(String(actorId), { kind, id: String(id), revision });
      }
    }
  const future = new Map<string, Category>();
  const needed = (value: VersionKey, category: Category) => {
    if (context.forgotten.get(value.actorId)?.has(value.id)) return;
    const id = key(value),
      old = future.get(id);
    if (old === undefined || sourceVersionPriority(category) > sourceVersionPriority(old))
      future.set(id, category);
  };
  const keys = [...affected.values()];
  const versionsBySource = new Map<string, VersionKey[]>();
  for (const value of keys) {
    const id = sourceKey(value.actorId, value.kind, value.id);
    let versions = versionsBySource.get(id);
    if (!versions) versionsBySource.set(id, (versions = []));
    versions.push(value);
  }
  const changedOwners = changed.map((item) => ({
    actor_id: item.actorId,
    kind: item.kind,
    id: item.next
      ? item.next.source === 'awareness'
        ? item.next.value.eventId
        : item.next.value.id
      : item.prior
        ? String(item.prior.columns['source_id'])
        : (parseSourceJson(item.recordId) as string[]).at(-1)!,
  }));
  const currentRevisions = new Set(
    changed.flatMap((item) =>
      item.next
        ? [
            key({
              actorId: item.actorId,
              kind: item.kind,
              id: item.next.source === 'awareness' ? item.next.value.eventId : item.next.value.id,
              revision: item.nextRevision!,
            }),
          ]
        : [],
    ),
  );
  const archives = new Map<string, RetainedSourceVersion>();
  for (let offset = 0; offset < keys.length; offset += 256) {
    const batch = keys.slice(offset, offset + 256).map((value) => ({
      actor_id: value.actorId,
      kind: value.kind,
      id: value.id,
      revision: value.revision,
    }));
    const rows = await db
      .prepare(sourceDependentClassesSql('?', '?', '?'))
      .all(
        JSON.stringify(batch),
        JSON.stringify(changedOwners),
        ...Object.keys(tables).map(() => context.worldId),
        context.worldId,
      );
    for (const row of rows)
      needed(
        {
          actorId: String(row['actor_id']),
          kind: String(row['kind']),
          id: String(row['id']),
          revision: String(row['revision']),
        },
        row['retention_class'] as Category,
      );
    const old = await db
      .prepare(sourceArchiveChargesSql('?', '?'))
      .all(JSON.stringify(batch), context.worldId);
    for (const row of old) {
      const value = {
        actorId: String(row['actor_id']),
        kind: String(row['source_kind']),
        id: String(row['source_id']),
        revision: String(row['revision']),
        category: row['retention_class'] as Category,
        bytes: Number(row['logical_bytes']),
      };
      archives.set(key(value), value);
    }
  }
  for (const item of changed)
    if (item.next) {
      const meta = item.nextMetadata!,
        category = accountClass(item.next);
      for (const source of meta.versions) needed({ actorId: item.actorId, ...source }, category);
      for (const source of meta.learning)
        for (const value of versionsBySource.get(sourceKey(item.actorId, source.kind, source.id)) ??
          [])
          needed(value, category);
    }
  const oldOwners = new Map(
    changed.flatMap((item) =>
      item.prior
        ? [
            [
              key({
                actorId: item.actorId,
                kind: item.kind,
                id: String(item.prior.columns['source_id']),
                revision: String(item.prior.columns['account_revision']),
              }),
              item,
            ] as const,
          ]
        : [],
    ),
  );
  const bodyGroups = new Map<
    string,
    { actorId: string; kind: keyof typeof tables; items: Changed[] }
  >();
  const archivedBodies = new Map<string, string>();
  for (const value of keys) {
    const id = key(value),
      owner = oldOwners.get(id);
    if (!future.has(id) || archives.has(id) || currentRevisions.has(id) || !owner) continue;
    const previous = preparation.previous?.get(tables[owner.kind])?.get(owner.recordId);
    if (previous !== undefined) {
      const payload = JSON.stringify(previous);
      if (personalAccountRevision(payload) !== value.revision)
        throw new Error('Selected exact source changed before retention.');
      archivedBodies.set(id, payload);
      continue;
    }
    const groupKey = JSON.stringify([value.actorId, owner.kind]);
    let group = bodyGroups.get(groupKey);
    if (!group)
      bodyGroups.set(groupKey, (group = { actorId: value.actorId, kind: owner.kind, items: [] }));
    group.items.push(owner);
  }
  for (const group of bodyGroups.values())
    for (let offset = 0; offset < group.items.length; ) {
      const batch: Changed[] = [];
      let bytes = 0;
      while (offset < group.items.length) {
        const item = group.items[offset]!,
          size = item.prior!.encodedBytes;
        if (size > 4 * 1024 * 1024)
          throw new Error('Exact source closure exceeds bounded preparation.');
        if (batch.length && bytes + size > 4 * 1024 * 1024) break;
        batch.push(item);
        bytes += size;
        offset++;
      }
      const wanted = new Map(batch.map((item) => [item.recordId, item]));
      for (const row of await db
        .prepare(sourceRetiredBodiesSql(tables[group.kind], '?', '?', '?'))
        .all(context.worldId, group.actorId, [...wanted.keys()])) {
        const item = wanted.get(String(row['id']));
        if (!item || item.prior!.columns['account_revision'] !== row['account_revision'])
          throw new Error('Selected exact source changed before retention.');
        archivedBodies.set(
          key({
            actorId: group.actorId,
            kind: group.kind,
            id: String(row['source_id']),
            revision: String(row['account_revision']),
          }),
          String(row['payload']),
        );
      }
      if (
        batch.some(
          (item) =>
            !archivedBodies.has(
              key({
                actorId: item.actorId,
                kind: item.kind,
                id: String(item.prior!.columns['source_id']),
                revision: String(item.prior!.columns['account_revision']),
              }),
            ),
        )
      )
        throw new Error('Selected exact source changed before retention.');
    }
  const plan: SourceVersionPlan = { changes: [] };
  for (const value of keys) {
    const id = key(value),
      old = archives.get(id),
      category = future.get(id);
    // An unchanged current source needs no second archived body.
    const isOldChanged = oldOwners.has(id) && !currentRevisions.has(id);
    if (!old && (!category || !isOldChanged)) continue;
    let desired: SourceVersionChange['desired'] = null;
    if (category) {
      if (old) desired = { category, bytes: old.bytes };
      else {
        const payload = archivedBodies.get(id);
        if (payload === undefined)
          throw new Error('Selected exact source changed before retention.');
        desired = { category, bytes: Buffer.byteLength(payload), payload };
      }
    }
    if (old && desired && old.category === desired.category && old.bytes === desired.bytes)
      continue;
    plan.changes.push({
      ...value,
      expectedPrior: old ? { category: old.category, bytes: old.bytes } : null,
      desired,
    });
  }
  return plan;
}

/** Apply each exact archive delta once on native acceptance. Saving only persists it. */
export function applySourceVersionAccounting(
  world: WorldState,
  plan: SourceVersionPlan,
): WorldState {
  if (!plan.changes.length) return world;
  return updateWorld(
    world,
    (draft) => {
      const pressure = new Map<string, Set<Category>>();
      for (const change of plan.changes) {
        ensureExperienceAccounting(draft, change.actorId);
        const accounts = draft.experience!.temporal!.actors[change.actorId]!.accounts!;
        accounts.archives ??= zero();
        for (const [value, direction] of [
          [change.expectedPrior, -1],
          [change.desired, 1],
        ] as const)
          if (value) {
            for (const totals of [accounts, accounts.archives]) {
              totals[value.category].bytes += direction * value.bytes;
              totals[value.category].count += direction;
              if (totals[value.category].bytes < 0 || totals[value.category].count < 0)
                throw new Error('Exact archived support accounting underflow.');
            }
          }
        if (
          change.desired &&
          (!change.expectedPrior ||
            change.desired.category !== change.expectedPrior.category ||
            change.desired.bytes > change.expectedPrior.bytes)
        ) {
          let pools = pressure.get(change.actorId);
          if (!pools) pressure.set(change.actorId, (pools = new Set()));
          pools.add(change.desired.category);
        }
      }
      // Reclaiming an archive does not age a current account. Only actual
      // additions/reclassification above the existing pool target need a wake.
      for (const [actorId, pools] of pressure) {
        const accounts = draft.experience!.temporal!.actors[actorId]!.accounts!;
        if (
          [...pools].some((pool) =>
            experienceMaintenancePressure(draft, pool, accounts[pool], 'start'),
          )
        )
          accounts.nextDue = Math.min(accounts.nextDue ?? Infinity, draft.simTime);
      }
    },
    { retainNativeValues: true },
  );
}

/** A multi-round candidate starts its next preparation from the unchanged
 * durable archive charges. This never runs on an accepted publication. */
export function resetPreparedSourceVersionAccounting(
  world: WorldState,
  plan: SourceVersionPlan,
): WorldState {
  return applySourceVersionAccounting(world, {
    changes: plan.changes.map((change) => ({
      ...change,
      expectedPrior: change.desired && {
        category: change.desired.category,
        bytes: change.desired.bytes,
      },
      desired: change.expectedPrior,
    })),
  });
}

/** Sparse archive mutations share the existing world transaction; unrelated versions survive. */
export async function applySourceVersions(
  db: SqlDatabase,
  worldId: string,
  revision: number,
  plan: SourceVersionPlan,
): Promise<void> {
  if (!plan.changes.length) return;
  const rows = plan.changes.map((change) => ({
    actor_id: change.actorId,
    kind: change.kind,
    id: change.id,
    revision: change.revision,
    old_class: change.expectedPrior?.category ?? null,
    old_bytes: change.expectedPrior?.bytes ?? null,
    category: change.desired?.category ?? null,
    bytes: change.desired?.bytes ?? null,
    payload: change.desired?.payload ?? null,
  }));
  for (const batch of sqlRowBatches(rows.map((row) => [row]))) {
    const encoded = JSON.stringify(batch.map(([row]) => row));
    const shape =
      'actor_id text,kind text,id text,revision text,old_class text,old_bytes bigint,category text,bytes bigint,payload text';
    const conflict = await db
      .prepare(
        `SELECT 1 AS conflict FROM jsonb_to_recordset(?::jsonb)q(${shape})
      LEFT JOIN mind_source_versions v ON v.world_id=? AND v.actor_id=q.actor_id AND v.source_kind=q.kind AND v.source_id=q.id AND v.revision=q.revision
      WHERE (v.retention_class,v.logical_bytes) IS DISTINCT FROM(q.old_class,q.old_bytes) LIMIT 1`,
      )
      .get(encoded, worldId);
    if (conflict) throw new Error('Exact archived support changed before saving.');
    await db
      .prepare(
        `DELETE FROM mind_source_versions v USING jsonb_to_recordset(?::jsonb)q(${shape})
      WHERE v.world_id=? AND v.actor_id=q.actor_id AND v.source_kind=q.kind AND v.source_id=q.id AND v.revision=q.revision AND q.category IS NULL`,
      )
      .run(encoded, worldId);
    await db
      .prepare(
        `UPDATE mind_source_versions v SET retention_class=q.category,logical_bytes=q.bytes FROM jsonb_to_recordset(?::jsonb)q(${shape})
      WHERE v.world_id=? AND v.actor_id=q.actor_id AND v.source_kind=q.kind AND v.source_id=q.id AND v.revision=q.revision AND q.category IS NOT NULL AND q.payload IS NULL`,
      )
      .run(encoded, worldId);
    await db
      .prepare(
        `INSERT INTO mind_source_versions(world_id,actor_id,source_kind,source_id,revision,payload,retired_revision,retention_class,logical_bytes)
      SELECT ?,q.actor_id,q.kind,q.id,q.revision,q.payload,?,q.category,q.bytes FROM jsonb_to_recordset(?::jsonb)q(${shape})
      WHERE q.category IS NOT NULL AND q.payload IS NOT NULL
      ON CONFLICT(world_id,actor_id,source_kind,source_id,revision)DO UPDATE SET retention_class=excluded.retention_class,logical_bytes=excluded.logical_bytes`,
      )
      .run(worldId, revision, encoded);
  }
}
