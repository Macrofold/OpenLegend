import { sourceVersionPriority } from './source-version-queries.js';

export const restoreArchiveSelectionRows = 256;

/** During installation references come from the restored canonical accounts.
 * The previous timeline’s reverse index cannot describe them. */
export function restoreArchiveSelectionSql(input: string, world: string) {
  const derived = (table: string, kind: string) => `
      SELECT w.ordinal AS archive_index,r.retention_class FROM wanted w
      JOIN ${table} r ON r.world_id=${world} AND r.actor_id=w.actor_id
      WHERE ${kind === 'memory' ? "r.kind<>'impression' AND" : ''}
        r.retention_metadata->'versions' @> jsonb_build_array(jsonb_build_object(
          'kind',w.kind,'id',w.id,'revision',w.revision))
        AND NOT EXISTS (SELECT 1 FROM mind_forgotten f WHERE f.world_id=r.world_id
          AND f.actor_id=w.actor_id AND f.source_id=w.id)`;
  // An invalid class sorts first so the consumer still refuses stored damage.
  const ranks = (['optional', 'required', 'speech'] as const)
    .map((category) => `WHEN '${category}' THEN ${sourceVersionPriority(category)}`)
    .join(' ');
  return `
      WITH wanted AS (SELECT * FROM jsonb_to_recordset(${input}::jsonb)
        w(ordinal integer,actor_id text,kind text,id text,revision text))
      SELECT DISTINCT ON (archive_index) archive_index,retention_class FROM (
        ${derived('mind_memories', 'memory')} UNION ALL
        ${derived('mind_summaries', 'summary')}
      ) retained ORDER BY archive_index,CASE retention_class ${ranks} ELSE 3 END DESC`;
}
