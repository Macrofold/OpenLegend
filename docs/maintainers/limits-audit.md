# Limits to revisit

This is the running **Remove / Change / Expand** backlog. Within each section, items are ranked by how soon permitted gameplay can encounter them and how bad the consequence is, not by how arbitrary a constant looks. IDs are stable; order may change. Values below are recommendations, not adopted settings or measured capacity promises. The [feature inventories](../openlegend-limits-decisions.md) retain all limits, reasons, ratings, removals and ordinary defaults that need no action.

## Status and required dependency

The developer authorized the inventory migration and this follow-up source inspection/reranking. It does not certify every old finding or authorize runtime changes. Historical recommendations must be checked against their current consumer before implementation. The [production-data gate](production-data.md#current-delivery-boundary) still owns unverified workload/recovery acceptance. Preserve that dependency for the full post-foundation runtime audit; targeted future changes follow their focused tracker’s gates. Do not block routine inventory synchronization on broad scale qualification.

## Audit lifecycle

- [ ] **LA01 — Confirm readiness for the full runtime audit.** Record the production-data completion evidence; merge/normalized tables alone do not establish capacity or acceptance.
- [ ] **LA02 — Re-audit every original entry, 1–238.** Migration and the new report inventory are complete. Only the explicitly marked reconciliations and growth-path entries are checked against merged code; recheck remaining entries, including prior removals, for changed/moved/reintroduced enforcement and owning requirements.
- [ ] **LA03 — Resolve actionable findings.** Use the ranked rows below and focused work owners; verify rationale, impact and overflow, implement authorized changes, and retain explicit removed/no-limit decisions in feature inventories. Keep unclear product choices in the existing decision owner.
- [ ] **LA04 — Verify and close the runtime audit.** Run relevant native/runtime and stress qualification under normal verification policy, reconcile remaining coverage and obtain explicit disposition for every finding. Documentation import and old Completed labels are not fresh runtime acceptance.

This file owns audit lifecycle and candidate ranking. Linked focused trackers own implementation detail and acceptance; no duplicate checklist is created. [RP03–RP05](revisitable-policies.md) retain authority/review triggers for history, exact recall, account and native-work policies. Remove completed candidate rows here and update their permanent inventory records. Ordinary page sizes, cache sizes, UI durations, timeouts and authored balance remain inventory-only unless evidence motivates a change.

## Selected threat-response work

The October 17 [CTR design](../projects/combat-and-threat-responses-tech-design.md) allocates concrete replacements for current one-threat escape, busy action omission, automatic fear, single immediate decision slot and missing contextual continuity. Their canonical numerical/growth entries are [BW12](../limits/base-world.md#bw12--remains-and-native-escape), [FL24](../limits/feelings.md#fl24--interpreted-threat-reactions) and [CTR-L01–CTR-L06](../limits/combat-and-threat-responses.md). [CTR01–CTR10](combat-and-threat-responses.md) owns implementation and meaningful evidence; C06's broader reflection-prefix issue remains distinct from the selected complete threat-context consumer. No benchmark or blanket increase of unrelated limits is claimed.

## Selected situation-aware context

**Current request-preparation design: Done — designed; implementation and audit acceptance open.** The [feature specification](../features/situation-aware-cognition-context.md), [technical design](../technical/situation-aware-cognition-context.md) and [SC01–SC11](cognition-context.md) specify core required-source/dependency closure, selection before materialization, exact References, sparse response structure and complete-request admission. [Cognition limits](../limits/cognition.md#situation-aware-context-selection) owns the selected and unchanged bounds. Complete accepted About me and required actor-permitted evidence survive; an oversized required set defers/refuses the affected generation without a paid repair. The supplied-export [measurement](../projects/completed/2026/situation-aware-cognition-context-evidence-and-decisions.md) is design evidence, not a benchmark or a reason to close C17/LA01–LA04. Preserve SPK, NST and CTR contracts when installed; their delivery and SC12’s optional refinements are not core SC prerequisites. C06’s broader reflection-prefix work stays separate.

## Ranking method

Use the [shared decision rule](../limits/README.md#entry-structure) to assess whether the restriction belongs at all, then use the priorities below to decide when to revisit it.

- **P1 — ordinary play soon:** reachable through normal supported actions/populations, with a whole-world stall/stop, player refusal or broken common workflow. Investigate/fix these first.
- **P2 — sustained or conditional use:** meaningful gameplay/recovery/support impact after natural accumulation, a particular supported action or a failure. Move up when evidence shows frequent exposure.
- **P3 — extreme or future use:** thousands of deliberate creations/saves, advanced authoring, or a not-yet-connected consumer. A severe theoretical outcome alone does not make its trigger imminent.

Consider the permitted action path, automatic growth rate, hot-path frequency, protections before expensive work, scope of harm, recoverability and actual evidence. Do not assign precise probabilities without measurements. A world-wide pause is more serious than a refused optional request; a rapidly growing memory corpus deserves earlier attention than 10,000 manually created bows. A page/result limit, serialized lane or timeout is not automatically an input-work, backlog or resident-memory bound. Do not fix unbounded work by silently dropping protected information.

**Remaining immediate priorities:** C18 (dense native work), C17 (growing recall/preparation), E01 (sustained release qualification). E04, R03 and C19 are implemented and removed from this todo; their permanent inventories retain behavior and reasons. See [delivered scope and evidence](../verification/immediate-gameplay-limits.md#immediate-gameplay-limits). R04 (merge targets beyond the inventory page) is likewise removed; see [QU05](../limits/objects.md#qu05) and [player clarity evidence](../verification/player-clarity-ui.md#r04--merge-targets-beyond-the-page). E08 (characterless operator/spectator sessions and invite enrollment) is also implemented and removed; [MP02/MP05/MP15/MP17](../limits/multiplayer.md#mp02) retain behavior and [its evidence](../verification/multiplayer-entry-maintenance.md) records the checks. Open public sign-up is an owner decision in [D68](../../archive/05-project/open-decisions.md#d68--world-entry-beyond-invites). This is an engineering investigation order, not a claim that every risk has a measured failure threshold. Existing feature dependencies still apply. R02 remains an extreme/manual case. R01 now has installed ranged and shelter consumers, so its receipt-growth risk is assessed as sustained use rather than deferred future integration.

Original source-review baseline: `af1eb02`. The subsequent [implementation](../projects/completed/immediate-gameplay-limits.md) adds runtime evidence; broader LA01–LA04 acceptance remains open. [Inspected work and protections](../limits/README.md#growth-path-review-coverage) defines coverage and its limits.

<a id="c05"></a><a id="c23"></a><a id="c24"></a>

**Delivered save candidates, no longer ranked.** C05’s [earlier autosave controls and manual priority](save-and-load.md#recovery-qualifications-identified-by-the-save-limit-follow-up) retired with [periodic export](../limits/persistence.md#sv24). [Failure status](../limits/persistence.md#sb12) survives restart when persisted. C24 delivered [durable capture ordering](../limits/persistence.md#sb14). C23 delivered the [runtime checkpoint-worker watchdog and scoped slow-output qualification](../limits/persistence.md#sb16) under SL09-C. These results leave the large-vector restore failure, broader hosted capacity and the command-line backup’s separate snapshot limitation open.

<a id="c22"></a>

**Delivered restore-file candidate, no longer ranked:** C22’s initial in-process cleanup was followed by durable attempt journals, attempt-owned file markers and a database commit marker. The later real CLI interrupted-copy, rollback/uncertain commit, pre-existing/changed slot and shared-directory checks close this specific file-reconciliation gap. [SB18](../limits/persistence.md#sb18), [actual evidence](../verification/ordered-async-saves.md#operational-restore-file-reconciliation-sb18-d1d2) and [D1/D2 delivery](production-data.md#remaining-d1d2-implementation-and-evidence) retain the supported boundaries; broader power-loss, hosted and complete recovery qualification remain open with their owners.

## Remove

### R01

**P2. Sustained installed gameplay: repeated ranged shots and shelter work retain reservation receipts.** Accumulated terminal receipts can eventually block new admission; the exhaustion threshold has not been measured.

Move completed receipts out of live admission accounting while retaining durable idempotency evidence, and qualify repeated release/cancellation/construction through the actual consumers.

The historical `af1eb02` review found no non-test gameplay caller. Current aiming reserves a projectile and shelter phases reserve their actual material lots; consumed/released receipts still count toward retained-byte admission and have no cold-retention or expiry owner. This makes the source-confirmed growth reachable now, without establishing a measured failure rate or an immediate common-play threshold. BW21’s separate standing-portion claimant and receipt-retention dependency remain open; consent-aware offers themselves still use no holds. [ST09](../limits/state-effects.md#st09) owns the current source finding; [state contributions](state-contributions.md) retains reservation lifecycle integrity. This R01 item owns terminal-receipt retention and its qualification.

### R02

**P3. Extreme/manual: thousands of retained checkpoints, then more than 10,000.** Catalog work grows and operational backup eventually refuses; keep the cap until actual use justifies changing it.

Keep the 10,000-package operational-backup ceiling for now. Reconsider paged/indexed catalog traversal and a byte/work-based backup envelope only when actual retained-save counts approach it.

Manual save count is unlimited, but reaching this refusal requires extreme sustained saving. Full-directory catalog scans may become noticeable first; measure them. This is low priority beside ordinary gameplay and automatic history growth. [SV13](../limits/persistence.md#sv13), [SV17](../limits/persistence.md#sv17), [LA176](../limits/persistence.md#la176) · [Work](save-and-load.md)

## Change

### C18

**P1. Soon: meeting crowds and observing many actors/objects.** Native steps stall; required-work exhaustion can pause the world. Dense cost already measured.

Bound dense native phases and the active evidence working set while preserving every required outcome.

Delivered: unchanged-exposure reuse, incremental expiry, a bounded resident awareness tail, and private native checkpoints between actors/exposures. PW08 also delivers membership-only sighting edits, reverse incident-pair invalidation and conservatively certified certain-path retention ([PW08 branch evidence](../verification/perception-reaction-intake.md#pw08-bounded-sight-work--october-2-2026)). NP02 also delivers complete phase-local sensory notices, incremental source/bins/dimension preparation and old/new observer-neighborhood selection ([October 3 evidence](../verification/perception-reaction-intake.md#np02-sensory-preparation--october-3-2026), [NW16](../limits/native-work.md#nw16)). Warm source work is constant across 100–5,000 distant objects; small-scene timings remain mixed and dense native CPU remains higher. Selected work counts fall; matched shared-host runs do not establish CPU/tail or server-capacity acceptance. Remaining: genuine first-exposure fan-out, indivisible finalization, growing personal-memory arrays and sustained release qualification. A six-hour personal-memory window is not a byte cap, and checkpoints cannot preempt an individual operation. Budget exhaustion must not silently lose witnesses or effects. [Inventory](../limits/native-work.md#nw10) · [Work: PF03/PF09 / EPR02/EPR05](performance.md) [Active evidence window](../limits/memory.md#mh05).

### C17

**P1. Soon to sustained: recurring dialogue, observation and mature recall.** Repeated full-corpus work delays cognition; full hydration can block the host or exhaust memory.

Bound work before memory/context materialization; qualify exact/lexical retrieval as corpora grow.

**Selected preparation portion: Done — designed.** [SC02/SC08](cognition-context.md) supplies permitted ID/size discovery, dependency accounting, selected hydration and complete-caller qualification through [technical §§6/13](../technical/situation-aware-cognition-context.md#6-selection-dependency-closure-and-budget-admission). This does not implement or bound exact vector scoring, broad lexical ranking or cold restoration by itself, select production ANN, reduce required evidence or remove C17 from the actionable backlog. Preserve the delivered measurements and residuals below.

Delivered: actor-source/model-scoped coverage and lexical reuse, locale-independent positioned Unicode token-prefix search and pre-hydration source/byte admission with explicit overflow. [PW09's 18 matched runs](../verification/data-foundation.md#pw09--unicode-and-scoped-retrieval) preserve ordered caller results, remove one unrelated-source lexical rerank and both unaffected coverage counts, and still score 4,999 / 24,999 / 99,999 exact vectors for at most 300 results. Remaining: uncached exact vector/count work, broad text-match ranking, current-world observation construction and natural-history/provider-quality qualification. One 100k cold exact request and all six 100k restores fail unchanged deadlines; committed evidence survives rollback, but large restoration and shared-host tails are unqualified. The installed pgvector supports a separately scoped filtered approximate-index experiment; production ANN and recall-quality evidence remain absent. Preserve required evidence and existing maintenance continuation. The top-300 result bound does not bound search or required-source hydration. Approximate ranking needs recall-quality evidence; no arbitrary memory deletion. [Inventory](../limits/memory.md#mh01) · [Work: PF08 / CR](performance.md) [Required/conversation hydration](../limits/memory.md#mh04), [lexical search](../limits/memory.md#mh03), [coverage counts](../limits/memory.md#mh02), [world-context formatting](../limits/cognition.md#cg01).

### C06

**P2. Sustained: accumulated feelings, evidence and repeated maintenance.** Relevant context omitted or oversized sources block a maintenance batch; not directly native time.

Select relevant feelings/evidence within the full reflection input budget; provide continuation for remaining work instead of a first-24 prefix.

Small independent source/feeling batches can hide relevant causes; preserve resumable coverage and evaluate consolidation quality. [FL07](../limits/feelings.md#fl07), [FL08](../limits/feelings.md#fl08), [SV09](../limits/memory.md#sv09), [SV10](../limits/memory.md#sv10), [SB07](../limits/memory.md#sb07) · [Work](cognition-redesign.md)

### C01

**P2. Conditional: an actual memory correction/erasure.** Unrelated emotional continuity is lost; high semantic impact, less frequent trigger than ordinary recall.

Invalidate only feelings that depend on corrected/erased evidence; keep conservative fallback for unknown dependencies.

Current actor-wide invalidation discards unrelated continuity. [FL17](../limits/feelings.md#fl17) · [Work](agent-agency.md)

### C21

**P2. Conditional: creator edits/corrections after history accumulates.** Complete dependency hydration can stall mutation processing or exhaust memory.

Implemented indexed affected-dependency preparation outside mutation ownership and stale-checked atomic publication. Remaining growth follows the actual dependency closure and actor-wide appraisal privacy cleanup; resumable preparation requires measured need.

A small correction should not need every historical body in RAM. Keep complete propagation/privacy handling; qualify current slow paths before allowing partial materialization. [Inventory](../limits/memory.md#mh07) · [Work: D2 / PF08](production-data.md)

### C02

**P2. Sustained: a large active world or naturally growing history reaches package/record bounds.** New recovery checkpoints fail; ordinary database persistence is a separate path.

Make save size/count/time/worker bounds deployment policy; split oversized owner records and qualify restore memory before choosing higher values.

The 256 MiB package and 1 MiB record ceilings can block saves; increasing them alone risks full-memory restore. Loading also requires a new complete pre-load save, so a full disk or oversized current world can block a healthy older checkpoint. Qualify independent preservation, repair and protected retry under SL09-A ([SB13](../limits/persistence.md#sb13)). No defensible universal replacement number yet. [SV04](../limits/persistence.md#sv04), [SV05](../limits/persistence.md#sv05), [SV06](../limits/persistence.md#sv06), [SV07](../limits/persistence.md#sv07), [SV08](../limits/persistence.md#sv08), [SB06](../limits/persistence.md#sb06) · [Work](save-and-load.md)

### C20

**P2. Sustained: automatic history/vector growth without an aggregate storage policy.** Disk pressure eventually prevents commits and pauses the world; time-to-hit is unmeasured.

Monitor natural history/vector growth and implement explicit archival/eviction policy before capacity exhaustion.

Preserve meaningful evidence, correction provenance and uncertain paid work. Choose retention from consumer semantics and measured growth, not an arbitrary count that silently deletes memories. The declared thirty-day memory value has no active expiry consumer at the reviewed source ([LA016](../limits/memory.md#la016)); it is not protection against this growth and must not be activated as an unapproved deletion rule. Disk exhaustion can ultimately stop durable play. [Inventory](../limits/memory.md#mh06) · [Work: D2 / PF08](production-data.md)

### C04

**Resolved by host replacement.** The earlier idle worker could make checkpoint creation unavailable until server restart.

Each Rust capture starts a fresh child. No idle restart mechanism is needed. Keep uncertain publication and subsequent capture in [SL11](save-and-load.md#sl11--explicit-world-recovery) qualification.

[SB11](../limits/persistence.md#sb11)

### C12

**P2. Conditional: a confirmed same-operation text mismatch.** A speech/authoring action may fail or lose meaning; different limits on different routes alone do not establish a bug.

Align user/model/schema text and payload limits end to end; measure bytes consistently and never silently cut drafts or required evidence.

Audit connected producer/consumer contracts before raising limits. The 1,000-character player composer and matching HTTP schema currently agree; 1,200-character generated speech and 1,500-character native speech are different routes. Retain reasonable display limits and prioritize actual rejection/truncation reproductions. [LA017](../limits/memory.md#la017), [LA052](../limits/ai-execution.md#la052), [LA061](../limits/cognition.md#la061), [LA064](../limits/cognition.md#la064), [LA065](../limits/cognition.md#la065), [LA073](../limits/cognition.md#la073), [LA075](../limits/cognition.md#la075), [LA106](../limits/inventions.md#la106), [LA107](../limits/inventions.md#la107), [LA111](../limits/inventions.md#la111), [LA116](../limits/inventions.md#la116), [LA126](../limits/state-effects.md#la126), [LA132](../limits/state-effects.md#la132), [LA160](../limits/narration.md#la160), [LA161](../limits/narration.md#la161), [LA211](../limits/interface.md#la211), [LA212](../limits/interface.md#la212), [LA213](../limits/interface.md#la213), [LA214](../limits/interface.md#la214), [LA216](../limits/interface.md#la216), [LA218](../limits/interface.md#la218), [LA220](../limits/memory.md#la220), [LA234](../limits/narration.md#la234), [LA238](../limits/memory.md#la238) · [Work](cognition-redesign.md)

### C08

**P2. Soon but situational: relevant evidence falls outside a historical prefix.** Decision/invention quality suffers; recheck current consumers before expanding limits.

Replace positional truncation with relevant selection and explicit omissions across mind search, triggers and invention context.

The first 8 matching mind lines affect the later attention query, not the complete accepted mind or the retained-corpus query. Qualify an actual omission at that consumer before changing it. The current spontaneous trigger selects the newest eight eligible events. Direct invention ranks the whole known recipe library before selecting 24; it also selects up to twelve memories and twelve events before byte reduction, while actor-invention context includes the latest three jobs. Qualify useful information actually lost at those consumers before expansion. [LA008](../limits/memory.md#la008), [LA032](../limits/cognition.md#la032), [LA038](../limits/cognition.md#la038), [LA100](../limits/inventions.md#la100), [LA101](../limits/inventions.md#la101), [LA102](../limits/cognition.md#la102), [LA103](../limits/inventions.md#la103), [LA104](../limits/inventions.md#la104), [LA105](../limits/inventions.md#la105) · [Work](cognition-redesign.md)

### C07

**P2. Sustained: several goals/promises or growing subject notes.** Plans/knowledge are refused or repeatedly formatted; notes generally grow slower than automatic memory.

Separate durable private knowledge/goals/promises/plan history from per-decision selection and active execution budgets.

[AG14](agent-agency.md#ag14--personal-intentions-and-remembering-to-act) and BW17 cover the designed goal and promise changes. Keep C07 open through actual history costs and the remaining knowledge and plan work.

A stored intention should not be rejected merely because 8 goals or 16 promises exist; keep bounded active work. Distinguish the current inner-world file and active goal/commitment owners from residual structured-mind helpers: LA024/LA027 do not authorize expanding an obsolete parallel mind representation. [LA019](../limits/memory.md#la019), [LA020](../limits/memory.md#la020), [LA024](../limits/memory.md#la024), [LA027](../limits/memory.md#la027), [LA068](../limits/cognition.md#la068), [LA069](../limits/cognition.md#la069), [LA070](../limits/cognition.md#la070), [LA071](../limits/cognition.md#la071), [LA072](../limits/cognition.md#la072), [LA074](../limits/cognition.md#la074) · [Work](agent-agency.md) [Unbounded subject-note preparation](../limits/memory.md#kg01).

### C10

**P2. Sustained: many AI calls and a failure requiring investigation.** Diagnostic history/fields can disappear; support impact rather than a gameplay stop.

Keep full retained diagnostic history separately from UI caches; cursor-page older records, redact vector fields by schema, and mark missing exchanges explicitly. Bound optional captured payloads and preparation separately from necessary running-call bookkeeping: the delivered pending-write queue does not bound the recent-call cache or the traversal performed before capture reduction. The current 1,000-record storage target is periodic and counts both roots and steps; the 1,000-child query is shared across a root page. Report incomplete child coverage and cost subtotals honestly instead of implying that returned stage counts cover the whole workflow. Preserve durable accounting independently.

Completion needs bounded-memory evidence under slow storage and overlapping running calls, and truthful omission/continuation behavior for oversized captures, dropped exchanges and child-step limits. An absent timing category must also be distinguishable from zero work when the retained metric-name capacity is exhausted. These are source-identified gaps, not newly observed overload results. Periodic record retention and broad numeric-array redaction can erase the evidence needed to diagnose failures. [LA198](../limits/observability.md#la198), [LA199](../limits/observability.md#la199), [LA200](../limits/observability.md#la200), [LA201](../limits/observability.md#la201), [LA202](../limits/observability.md#la202), [LA203](../limits/observability.md#la203), [LA209](../limits/observability.md#la209) · [Work](performance-profiling.md)

### C09

**P2. Conditional: old request identities are replayed after retention.** Potential duplicate effects are severe, but the legacy path must first be confirmed reachable.

Use durable job/receipt retention for duplicate protection before retiring the old 300-ID rings.

Changing a ring size alone can re-enable old effects. LA028 is the unused residual structured-mind receipt helper, not the current inner-world publication route. The separate 300-entry response receipt ring remains active; assess its actual callers together with durable job evidence before changing retention or claiming a replay defect. Remove compatibility-only consumers under DF04 rather than preserving a second workflow to enlarge its ring. [LA028](../limits/memory.md#la028), [LA066](../limits/cognition.md#la066) · [Work](production-data.md)

### C16

**P2. Conditional: a supported continuous effect is expected on a carried object.** Expected object behavior does not run; qualify actual authored consumers first.

Apply supported authored gates to contained/equipped continuous effects and source departure instead of assuming placement implies behavior.

Carried objects cannot participate in existing continuous processing; source lifetime needs explicit semantics. [ST13](../limits/state-effects.md#st13), [ST14](../limits/state-effects.md#st14) · [Work](state-contributions.md)

### C03

**P2. Failure recovery: an old retained checkpoint is damaged.** Strict full backup is refused despite a healthy current world; uncommon trigger, important recovery impact.

Allow a clearly labeled partial operational backup when a retained slot is damaged, while keeping strict complete mode.

One broken old checkpoint should not eliminate the ability to back up a healthy current world; never silently omit it. [SB09](../limits/persistence.md#sb09) · [Work](save-and-load.md)

### C13

**P3. Authoring: changing an effect whose historical version is retained.** New revisions are blocked; ordinary use of existing definitions is unaffected.

Use immutable retained definition versions so authoring a new effect revision does not require changing old pinned records.

Ended history currently freezes effect authoring; exact historical interpretation must remain available. [ST15](../limits/state-effects.md#st15) · [Work](state-contributions.md)

### C14

**P3. Advanced authoring/new process consumers: enrollment or conservative estimates exhaust admission.** Refusal or required-work pause is serious, but no ordinary trigger threshold is established; promote on reproduction.

Add explicit process retirement/replacement and dependency-aware admission estimates; keep original work identity and owed effects.

Unremovable processes and overbroad static estimates consume capacity; local deferral needs a real resume contract before replacing world pause. [FL13](../limits/feelings.md#fl13), [NW04](../limits/native-work.md#nw04), [NW09](../limits/native-work.md#nw09) · [Work](dependency-invalidation.md)

### C15

**Selected bundled-world policy: design complete, implementation open.** Direct human PvP and actual bodily projectile collateral are allowed by the selected design. Current target admission uses installed body policy. [MP13](../limits/multiplayer.md#mp13), [CTR limits](../limits/combat-and-threat-responses.md#removed-or-superseded-policies) and the [world profiles](../worlds/base/lifecycle-and-protection.md#human-conflict-and-recovery) own current/selected truth.

[CTR01–CTR02/CTR09/CTR10](combat-and-threat-responses.md) owns the complete change and qualification across admission, released contact, observation, review and shortcuts. No separate opt-in mode is a prerequisite in this world. Keep this candidate open until that implementation is complete; preserve inactive protection, exact authority and other-world policy support.

## Expand

### E01

**P1. Before release: sustained 100-player mixed gameplay.** Admission now permits the release population, but a 100-player command burst still has excessive latency.

Qualify at least 100 simultaneous player streams/control connections for first release; configure HTTP/service/presence/session limits together, then qualify 10,000-player growth separately.

Delivered: coordinated capacity defaults for 100 players with 300 connections, 600 presence entries, 400 active API requests and at least 4,096 sessions. One hundred distinct synthetic accounts connected, controlled characters and committed simultaneous speech, with a roughly 11.5-second burst tail. This is not sustained mixed gameplay or hosted/OIDC qualification. Counts alone do not establish capacity. [LA164](../limits/multiplayer.md#la164), [AU07](../limits/multiplayer.md#au07), [AU08](../limits/multiplayer.md#au08), [AU04](../limits/multiplayer.md#au04) · [Work](multiplayer.md)

### E03

**P2. Conditional: a busy scene has more useful context than small prefixes.** Decision quality suffers; increase only if useful information fits complete input.

Qualify useful context omitted by the current entity/item prefixes and let required information use the complete request budget.

The 50,000-byte action value reserves headroom while selecting recall; it is not an eventual action-section cap. Action fitting already uses the remaining complete 100,000-byte allowance. Retain this candidate only for demonstrated useful omissions at the actual entity/item selection boundaries, measuring quality and provider spend rather than expanding a nonexistent half-context ceiling. [LA001](../limits/cognition.md#la001), [LA002](../limits/cognition.md#la002), [LA003](../limits/cognition.md#la003), [LA004](../limits/cognition.md#la004), [LA005](../limits/cognition.md#la005), [LA035](../limits/cognition.md#la035) · [Work](cognition-redesign.md)

### E02

**P2. Sustained: a real actor question needs older retained evidence omitted from its prepared context.** Qualify model-facing selection and any demonstrated need for additional retrieval; the player/inspector history views are delivered.

The SQL recall path already searches retained eligible sources beyond the latest-512 protected verbatim-speech pool. That pool governs consolidation, not all recall. Preserve complete required/current-conversation evidence and qualify whether the initial optional selection answers representative older-history questions. Add scoped query continuation only under the existing [demonstrated-omission gate](../memory-architecture.md#why-multi-turn-execution-matters); keep per-call output/model bytes, privacy and spending bounded.

Player and god-inspector paging and bounded search across all eligible retained speech and memory are delivered ([MH08](../limits/memory.md#mh08), [HR06](../limits/hearing-and-speech.md#hr06--history-paging-and-growth)); C11 is removed on the same delivery. The SQL raw-history preselection issue is addressed. The residual in-memory query's default/count ceiling is not evidence that current SQL recall cannot reach older speech, or a requirement to rebuild that older helper. [LA007](../limits/memory.md#la007), [LA029](../limits/memory.md#la029), [LA014](../limits/memory.md#la014) · [Work](cognition-redesign.md)

### E09

**P2. Conditional on a usable standing place being missed.** The nearest sampled feet can all be disconnected. [AC04.6](action-capabilities.md#ac046--walking-into-reach) requires separate measurements of the experimental continuous sample and second search page before adopting the changes to [LA143](../limits/spatial.md#la143) or [SP01](../limits/spatial.md#sp01). Keep an incomplete search distinct from a blocked route.

### E05

**P2. Conditional: richer creator feeling edits.** Some authoring operations cannot be selected; current authoring only supports qualitative NPC creation/resolution.

Add richer authored feeling/process controls as consumers need them.

The subject-picker half is delivered: the private-mind pickers now search every recognized visible person and note subject with continuation ([QU11](../limits/interface.md#qu11)). [FL16](../limits/feelings.md#fl16) · [Work](agent-agency.md)

### E07

**P2. Conditional: a supported plan/recipe/editor batch outgrows its shape.** Specific action is refused; prioritize reachable content over blanket limit multiplication.

Expand plan/dependency, reflection-update, recipe and authoring transaction capacity where complete supported content does not fit.

Retain per-request complexity/atomicity and staged execution; no demonstrated benefit from globally multiplying every cap now. [LA022](../limits/memory.md#la022), [LA062](../limits/cognition.md#la062), [LA109](../limits/inventions.md#la109), [LA129](../limits/state-effects.md#la129), [LA134](../limits/state-effects.md#la134), [LA135](../limits/state-effects.md#la135), [LA215](../limits/interface.md#la215), [LA235](../limits/narration.md#la235) · [Work](extensible-world-foundation.md)

### E06

**P3. Regional geography.** Main and the 3× sample fit. [South Ridge at seed 73](../../art-direction/studies/2026-12-17-main-outdoors/south-ridge.md#route-and-comparison) uses 12,263 of 12,288 public scenery records. The planned [10× sample](../worlds/base/landscape.md#regional-development-sample) exceeds the 256-cell limit on both axes.

Replace global quotas with justified protections at the work they bound. Measure representative larger maps and preserve explicit budget failure.

Follow the [spatial inventory](../limits/spatial.md#scaling-playable-landscapes) for LA136–139, LA141, SP01–03, SP07 and SP10, including separate plot and navigation bounds. [SW20](spatial-world.md#sw20--playable-procedural-landscapes) owns delivery.

## Remaining historical assessments

Older Replace/Expand/Review advice stays next to each original entry for LA02–LA03. It is not automatically high priority. Ordinary page/cache/buffer defaults stay inventory-only unless they hide accessible information or measured work escapes their envelope. Known completed changes are not reopened. Recheck current callers before claiming a legacy limit affects live play, and rerank when a dormant consumer becomes reachable.
