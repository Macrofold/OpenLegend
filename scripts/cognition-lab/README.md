# Repeatable Cognition Lab episodes

The [controlled decision study](../../docs/technical/npc-behavior/README.md) uses the authored decision kind below, without native discovery, checkpoints or execution. Native episodes retain their separate path. Implementation and evidence status remain in [CL14](../../docs/maintainers/cognition-lab.md#cl14--casebook-controls-and-private-run-evidence); an export or successful preparation does not establish model quality.

## Authored decision campaigns

The [checked-in base-world packets](../../packages/domain/src/worlds/base/npc-decision-study/README.md) cover the first comparison, startup panel and reserved cases. The [case evidence lookup](../../docs/features/npc-behavior/lab-evidence.md#controlled-casebook-decisions) locates the exact inputs and replies from the full study.

An authored episode has `kind: "authored-decision"`, a portable `id` (1–96 letters/digits/underscores/hyphens, starting with a letter or digit), canonical case ID and case/packet/action revisions, `condition`, `profile` (or null), positive `repeat`, `configuration`, finite positive `limits.maxCalls`/`wallSeconds`, and ordered `turns`. Each turn supplies `turnId`, `participantId`, an embedded `context` or `contextFile` relative to its episode file, and the immediately previous turn's ID in `predecessor` after the first turn. Preserve case IDs exactly, including a leading zero in IDs such as `S04`. Canonical case membership and packet meaning are checked during input review; the path validator checks safe syntax. `reviewer.files` is an explicit list of JSON paths relative to the episode; planning freezes their exact contents as reviewer documents separately, and never sends them to cognition.

`plan` freezes expanded packets, reviewer declarations, every selected/unselected position and its digest. The declaration's `sourceRevision` must name the nominated host's actual build. Optional campaign `review` freezes cohort/rubric/confirmation choices alongside the index. A repetition group uses `{template, runs: [{id, repeat}]}` in place of a single episode path. Planning expands each group to complete standalone episodes. References are resolved once at planning; execution reads only frozen files. Run IDs distinguish every condition, profile and repeat. Use different IDs for preparation and execution, since both retain their original evidence.

```sh
node --import tsx scripts/cognition-lab/campaign.mjs plan --input /private/study/declaration.json --output /private/study/plan
node --import tsx scripts/cognition-lab/campaign.mjs run --index /private/study/plan/matrix-index.json --origin http://127.0.0.1:3000 --output .data/npc-behavior
node --import tsx scripts/cognition-lab/campaign.mjs run --index /private/study/execution-plan/matrix-index.json --origin http://127.0.0.1:3000 --output .data/npc-behavior --execute --concurrency 1
node --import tsx scripts/cognition-lab/campaign.mjs aggregate --index /private/study/execution-plan/matrix-index.json --collected .data/npc-behavior --output /private/study/summary
```

Preparation renders the opening without dispatch. Later turns remain in the declaration and are marked not prepared until a genuine preceding turn completes. Execution requires separately authorized funding through the existing host. Independent authored runs may use an explicit positive `--concurrency`; default one. The server's approved capacity and shared spending admission still control dispatch. Busy/unstarted positions are retained without retry; a failed position does not prevent unrelated positions from finishing. Turns within a run are sequential. Native and authored episodes cannot share a campaign, and the native `workers` packager rejects authored runs rather than creating a world/database per repeat.

Run submission uses the existing signed controller and presence in a dedicated, manually paused Lab. A campaign shares its operator session across independent runs. Collection of an original run uses the signed scope without acquiring controller presence. The initial state read supplies scope and pause status. The adapter leaves the clock paused, and the world contributes no model input. Optional `precedingEvidence: "own-response"` supplies the same participant's actual preceding contribution; `"heard-speech"` explicitly supplies only another participant's actual previous speech. The server owns that materialization. A fixed later packet supplies new circumstances, never assumed earlier choices or automatic action success. `intervention` records reviewer-visible supplied circumstances and is not rendered independently as character knowledge.

Each result is exclusively created at `.data/npc-behavior/<case-id>/<run-id>.json` relative to this checkout and remains private outside Git. It contains the frozen local declaration, original submission IDs/dispositions and exact authorized server export. Pending IDs and a distinct registration identity are written before submission. A lost creation receipt leaves the exact matching registration available for inspection. An acknowledged creation receipt allows finalization of that instance. Finalization cancels its unfinished turn, exports partial evidence and reads the saved file back. The separate 30-second finalization observation uses the existing request budget and cannot renew provider execution. Missing evidence remains explicit; summaries retain exact paths and missing/unselected positions. Authored summaries count stage records and distinct attempt IDs, report transport starts separately from provider dispatch, and keep original reservations, pending/uncertain ledger commitments, settled ledger amounts and receipt price estimates separate. Missing amounts remain unknown; duplicate attempts count once, and conflicting facts are excluded from known totals. Summaries omit raw inputs/outputs; open the private run file for those. A completed collection describes request/evidence processing, not a completed physical action or a quality pass.

To collect an interrupted original, use `collect` with the original index, origin, output and execution mode (`--execute` for an executed run). Repeating `run` for an existing identical file also only collects; it never dispatches the unfinished turns. A finalized, read-back-verified file is left intact. Collection uses an exclusive `<run-id>.json.lock` directory; after a killed process, inspect that original process before manually removing its stale lock. No collector deletes server evidence or source records. Retain server artifacts until their complete authorized export is usable; an unavailable artifact is a coverage gap, not permission to recreate a paid request.

## Find retained case evidence

Use `node scripts/cognition-lab/case-evidence.mjs S229` to locate raw exports and review indexes by case ID. Add `--run <run-id>` to inspect one export’s configuration and ordered stages, or `--details` to show the review notes and sources for every run of the selected case. Use `--root <checkout>` to select a specific archive. The lookup prefers a verified archive in the primary local checkout, then the current checkout. Raw files and reviewer judgments remain private. The lookup only reads them and makes no provider requests.

Each model stage records `preparedInput`, `actualInput`, `rawOutput`, and `terminal.proposal` in the raw export. Read the review rationale to understand what the model’s choices establish. The stage receipt and ledger record transport, timing and settlement. When the retained provider body includes usage details, read `rawOutput` for reported cache and reasoning tokens. Missing provider evidence stays unknown. A grade with missing raw evidence is explicitly incomplete. For new comparisons, retain a review JSON with a `positions` array. Each reviewed position includes `caseId`, the repository-relative raw `path`, its `grade` and the reason. Name the file `*-reviewed.json`, `*-assessment.json` or `*-verified.json` so future lookups find it. Preserve the original review when an adjudication changes a grade. Use `priorPath` for a known paired run and keep the original prepared-only path in `originalPreparedOnlyPath` when a first send follows an admission interruption. The lookup lists the retained relationships without opening those raw files.

Before retiring a worktree, copy the private `.data/npc-behavior` and `.data/cognition-lab/npc-decision-study` trees to the corresponding ignored locations in the primary checkout on the same authorized machine. Reuse identical files, retain any original with a differing digest, and verify every copied payload and report can be opened with owner-only permissions. Write `.data/cognition-lab/npc-decision-study/archive-verification.json` with `status: "verified"` after the copy passes, preserving full original paths relative to the archive’s repo root. Keep any separately stored artifact available to authorized reviewers. [Evidence entry point](../../docs/features/npc-behavior/lab-evidence.md#controlled-casebook-decisions)

## Native checkpoint episodes

A campaign freezes its complete list of experiments. Each selected episode restores one native Lab checkpoint, submits its declared stimuli through the signed player or creator controls, and retains the Rust job receipts. Use a dedicated Lab. Each restore replaces that Lab’s active timeline. The game runs separately.

## Declare and freeze

Create a manual or starting-scenario checkpoint in the Lab. Use its UUID and the exact authored profile names of NPCs visible to the signed creator. Keep study files and results in a private directory outside Git.

An episode file such as `greeting.json` contains:

```json
{
  "id": "greeting",
  "checkpoint": "00000000-0000-4000-8000-000000000001",
  "setupSeconds": 30,
  "limits": { "simulatedSeconds": 180, "wallSeconds": 90, "maxCalls": 6 },
  "stimuli": [{ "kind": "say", "target": "Ada", "text": "Are you free to talk?" }]
}
```

Replace the example UUID and name with your checkpoint and character. The optional setup advances the native clock by the declared simulated seconds while holding every provider call. Allow enough time for normal perception to identify nearby people. A missing or ambiguous profile stops the episode. Omit `actor` for the signed player’s directed speech. An NPC speaker uses `actor` and may select a different `focal` NPC. For a descriptive NPC action use `kind: "act"`, `actor`, `focal` and `text`. Optional `settings` accepts the same `fastModel`, `complexModel` and `outputTokens` as the Lab. The native server checks each choice.

A campaign declaration supplies `sourceRevision` (the full Git SHA used to build the nominated host), `expectedPositions` and `episodes` (paths relative to the declaration). A separately launched host’s source revision is operator-supplied. The runner verifies episode contents and the live server’s checkpoint and restore receipts.

```sh
pnpm cognition:campaign plan --input ./study/declaration.json --output ./study/plan
pnpm cognition:campaign run --index ./study/plan/matrix-index.json --origin http://127.0.0.1:3000 --output ./study/prepared
pnpm cognition:campaign run --index ./study/plan/matrix-index.json --origin http://127.0.0.1:3000 --output ./study/executed --execute
pnpm cognition:campaign aggregate --index ./study/plan/matrix-index.json --collected ./study/executed --output ./study/summary
```

Use repeated `--select ID` on the plan to execute a subset while keeping every position in the summary. Changed declarations or selections need a fresh plan directory. Each run directory is exclusive. Repeating a completed invocation skips its completed positions. An interrupted position retains its original checkpoint, load, stimulus, job and retention IDs as available. Inspect those original operations in the Lab before explicitly allocating a fresh experiment directory.

## What the results show

Preparation records the digest of the actual held request and cancels before dispatch. Execution enables one complete native response per stimulus with background autonomy off and one shared episode allowance for simulated time, wall time and model calls. Read `outcome.applied`, `outcome.received`, `outcome.dispatched` and the interval stop reason to distinguish effects, provider work and refusals. A completed preparation can have a cancelled native job. Raw inputs and outputs stay behind the signed stage reader. Each episode records its own restore ID. The aggregate retains missing and unselected positions.

The CLI authenticates through the configured local sign-in on an explicit loopback origin or accepts the signed-in session token for the nominated HTTPS host in `OPEN_LEGEND_LAB_SESSION`. Supply it through a private environment and keep it out of declarations, logs and worker inputs.

## Managed workers

The worker planner uses the same frozen episode index. Each worker opens a separate Rust server and two fresh PostgreSQL databases. Declare `source: "opening"` to use the reviewed opening or `source: "game"` to copy the signed, paused game from the backup. The worker creates the declared checkpoint UUID in its own Lab before restoring it. Private checkpoints from an existing Lab stay under their original source permissions.

A worker declaration contains the following fields:

- `taskId`, `cloudAllocationId`, `concurrency`, `deadlineSeconds` and the per-job `timeoutSeconds` from the managed worker plan.
- `sourceHash`, the source archive SHA-256 from the pinned native executable’s toolchain record.
- `runtime`, `release` and `backup`. Each has a local `root`, an explicit list of relative `paths` and the input bundle’s `sha256` manifest digest. Use the verified native runtime, reviewed release (including its opening) and stopped native backup from the worker procedure.
- `mode: "prepare"` for zero provider calls. For execution, use `mode: "execute"` and `paid: { "limitMicroUsd": 1000000, "lanes": ["judge", "generate"] }` with the actual funded lane IDs. The numeric example permits up to one dollar **per selected job**. The episode’s `limits.maxCalls` also enters the worker grant. Funding, provider credentials and task-wide limits belong to the shared service. These files contain no token.

```sh
pnpm cognition:campaign workers --index ./study/plan/matrix-index.json --input ./study/worker.json --output ./study/worker-plan
pnpm verify:worker plan ./study/worker-plan/campaign.json
pnpm verify:worker run ./study/worker-plan/campaign.json
pnpm verify:worker collect CAMPAIGN_ID ./study/collected
pnpm cognition:campaign aggregate --index ./study/plan/matrix-index.json --collected ./study/collected --output ./study/worker-summary
```

Planning packages the reviewed files locally. Worker execution requires its normal capacity and funding. The supervisor’s job, case, source and original attempt ID bind each Rust receipt to its central spending record. A lost result stays uncertain; its original service attempt can be inspected without authorizing another request. The native worker supports its single granted judgment lane and up to two granted generation lanes for fast and complex decisions. The worker provides source revision, source archive hash and executable hash with the completed episode. The shared execution endpoint must use HTTPS.

The separate request-format study compiles four output-format variants of a frozen generation request and submits them through its original funded worker. Its source and procedure are in `response-format.ts` on main. It does not make gameplay claims. Ordinary lab request comparisons use the source-authorized stage in the Lab.
