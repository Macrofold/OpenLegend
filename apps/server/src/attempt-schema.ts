// The paid service and native game share this ledger. A speech purchase's
// opaque part ID is also its attempt ID, including after failed dispatch.
export const ATTEMPT_SCHEMA = `
      CREATE TABLE IF NOT EXISTS attempts (
        id TEXT PRIMARY KEY, provider TEXT NOT NULL, status TEXT NOT NULL,
        reserved BIGINT NOT NULL CHECK (reserved >= 0), spent BIGINT NOT NULL DEFAULT 0 CHECK (spent >= 0),
        receipt TEXT, created_at BIGINT NOT NULL
      );
      CREATE INDEX IF NOT EXISTS attempts_unsettled ON attempts(id) WHERE status IN ('reserved','uncertain');
      CREATE INDEX IF NOT EXISTS attempts_created ON attempts(created_at,id);
      CREATE TABLE IF NOT EXISTS attempt_scopes (attempt_id TEXT PRIMARY KEY, actor_id TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS attempt_budgets (attempt_id TEXT PRIMARY KEY, budget_id TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS attempt_budget_scope ON attempt_budgets(budget_id, attempt_id);
      CREATE INDEX IF NOT EXISTS attempt_actor ON attempt_scopes(actor_id,attempt_id);
      CREATE TABLE IF NOT EXISTS speech_attempt_links (
        attempt_id TEXT PRIMARY KEY REFERENCES attempts(id),
        allocation TEXT NOT NULL, period TEXT NOT NULL, rate TEXT NOT NULL,
        audition BOOLEAN NOT NULL, binding TEXT NOT NULL, model TEXT NOT NULL,
        reserved_units BIGINT NOT NULL CHECK (reserved_units >= 0),
        spent_units BIGINT NOT NULL DEFAULT 0 CHECK (spent_units >= 0),
        dispatch_intent BOOLEAN NOT NULL DEFAULT false,
        overrun BOOLEAN NOT NULL DEFAULT false
      );
      CREATE INDEX IF NOT EXISTS speech_funding ON speech_attempt_links(allocation,period,attempt_id);
      CREATE INDEX IF NOT EXISTS speech_overrun ON speech_attempt_links(allocation,rate) WHERE overrun;
      CREATE INDEX IF NOT EXISTS speech_pending ON attempts(id) WHERE provider='elevenlabs' AND status='reserved';
      CREATE INDEX IF NOT EXISTS speech_provider_reference ON attempts ((receipt::json->>'providerId')) WHERE provider='elevenlabs';
`;
