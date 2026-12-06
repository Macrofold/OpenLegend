# Readable promises — technical design

| Status      | Current progress                                                                                                 | Last updated |
| ----------- | ---------------------------------------------------------------------------------------------------------------- | ------------ |
| In progress | Rust serves the private list and exact gathering outcomes, with paging beyond resident history still unverified. | 2026-12-03   |

This is the installed read-only [BW17](../maintainers/base-world.md#bw17--readable-promises-and-commitment-management) slice from [player clarity](completed/player-clarity-ui.md). Its [feature specification](readable-promises-feature-spec.md) covers the original behavior. For new work follow the [Journal](../technical/goals-and-intentions/player.md) and [retirement of formal promises](../technical/goals-and-intentions/social.md).

## 1. Owners and existing contracts

- **Obligation state:** [commitments.ts](../../packages/domain/src/commitments.ts) records an `Obligation` inside a `MemoryRecord` of kind `commitment` (`revision`, `status`, `dueAt`, `completion {eventType, targetId?, definitionId?}`, `evidenceId`, `fulfilledBy`, `fulfilledAt`). The experience owner is the only writer. Recognition, the 16-record admission limit and completion matching are unchanged.
- **Residency:** unresolved obligations always stay in `world.memories`. Resolved ones can leave resident memory after the raw-history window but remain in PostgreSQL `mind_memories` and the derived `recall_sources` index (`memory_kind='commitment'`, `required=1` while unresolved, partial index `recall_commitments`).
- **Existing surfaces:** `POST /api/commitment` amends through Rust with the current player control and exact obligation revision. The read-only panel does not call it. Creator mind inspection keeps its own summary.

## 2. Read contract

`POST /api/commitments` inside the authorized dispatcher with body `{ cursor?: string ≤ 2048 }` (strict). No actor parameter: the route always reads `scope.actorId`, so another character cannot be named. Default `play` capability; not a controlling route.

Response `OwnPromisePage`:

```ts
interface OwnPromise {
  id: string; // the owner's own record identity
  revision: number;
  words: string; // the owner's spoken words
  recipient: string | null; // observer-scoped label
  recipientId: string | null; // scoped person reference only when recognized
  madeAt: number; // sim seconds
  status: 'open' | 'overdue' | 'kept' | 'cancelled';
  terms: string; // server-written, bundled-world wording
  dueAt: number | null;
  keptAt: number | null;
  evidence: string | null; // server-written description of the fulfilling event
}
interface OwnPromisePage {
  ok: true;
  worldId: string;
  generation: string;
  open: OwnPromise[]; // first page only; ≤ admission limit
  openLimit: number; // current admission limit (16)
  counted: number; // unresolved commitments admission counts; can exceed open.length
  past: OwnPromise[];
  next: string | null;
  partial: boolean; // true when past history could not be read from storage
}
```

## 3. Algorithm

The open list contains the owner's visible active and overdue obligations on the first page. The separate count includes every record that blocks admission, including forgotten records and those without a spoken obligation. Past pages read the same actor's eligible resolved records in descending `(at, id)` order, with one extra row to detect continuation. The server uses observer-scoped names and gives a person reference only when the owner recognizes the recipient.

The former Source handler used its scoped memory repository under the HTTP mutation lane. The [Rust route](../../native/game-server/src/player_http/promises.rs) captures the accepted actor, current privacy state and original durable revision. It pins the visible open records and the newest eligible resolved records for the requested page. The past page uses the existing indexed PostgreSQL read on a separate request-owned connection, so waiting for history does not block gameplay receipts. SQL supplies bodies the pinned page lacks. Rust combines that result with accepted completions still waiting for their ordinary save. It checks the original scope, privacy and selected source revisions again during synchronous response encoding. An unavailable SQL read returns the bounded resident page marked partial. A changed durable revision can require a fresh read. The continuation binds the original tab, actor, world generation and privacy revision.

Recognition, gathering interpretation and the limit come from the [bundled promise rules](../../packages/domain/src/worlds/base/promises.ts). Rust retains the earlier Source projection’s [terms and evidence wording](../../packages/domain/src/worlds/base/config/promise-presentation.json). An unfamiliar completion rule receives a generic explanation.

## 4. Privacy and authority

- Read only the selected owner’s list. Recheck permission after asynchronous reads.
- Render the recipient as known to this person. Never substitute a hidden name.
- Evidence is always the owner's own event (completion matching requires `actorId` equality); it is described, not linked by raw ID.
- Raw `eventType` strings and event IDs never leave the server. Forgotten records are excluded both resident (`experience.forgotten`) and stored (`eligible`).
- Fetch list pages on demand outside `GameView`.

## 5. Performance and bounds

- Rust scans the selected actor's resident memories once per request. The retained resolved set and the PostgreSQL `recall_commitments` selection each hold at most 21 records. The lookup, including transfer admission, stays in one reversible read snapshot. The response keeps at most 20 past rows, including on the partial fallback.
- The former Source handler scanned resident memory separately for display and admission. Its partial fallback returned the resident resolved list without Rust’s page bound.
- Client fetches on mount and on explicit Refresh; no polling.

Page size (20) and the reuse of the admission limit are recorded in [BW04](../limits/base-world.md#bw04).

## 6. Client

The retained browser reader (`apps/client/src/ui/promises.tsx`) serves Journal and person details. Keep shared reading controls, wrapping on narrow displays, text status and accessible announcements of errors and pending reads. Unreal uses the Commitments reader in `OpenLegendReading.cpp`. Invalidate private pages on access, timeline or disclosure change.

## 7. Extension seams and deferred work

- The installed amendment API supports only the owner's deadline, permitted completion rule and unilateral cancellation. Its revisioned change preserves the original words and evidence, and projects the changed status in the ordinary PostgreSQL transaction. A saved cancellation does not establish agreement from a recipient.
- Cancellation time and overdue history are not recorded by the domain; the view does not invent them.

## 8. Verification

The [Rust and two-account verification](../verification/player-clarity-ui.md#promises-on-the-stand-alone-rust-server) covers exact text, real gathering, paging, permissions, held history and restart. The older [Source check](../verification/player-clarity-ui.md#bw17--read-only-promises) also covers overdue, cancellation and the admission cap. Those Rust checks kept all bodies resident. BW17 carries the outstanding check for reading older evidence after normal release from resident memory into the Journal work.

## Maintained records

- Implementation: [BW17](../maintainers/base-world.md#bw17--readable-promises-and-commitment-management).
- Limits and constraints: [base-world BW04](../limits/base-world.md#bw04).
- Related contract/design: [feature specification](readable-promises-feature-spec.md), [player clarity plan](completed/player-clarity-ui.md).
