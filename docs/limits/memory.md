# Memory, knowledge and consolidation: limits and constraints

[Feature contract](../memory-architecture.md) · [Implementation work](../maintainers/cognition-redesign.md) · [Tracking rules](README.md) · [Change backlog](../maintainers/limits-audit.md)

Values describe the stated baseline, not approved future targets. Entries marked **source inspected 2026-10-06** retain their original review-branch evidence at `7fddcea7c7c1adf79bd53c1dfa16558111c772d3`. That historical evidence pin does not describe an outstanding branch integration; later current-source corrections are labeled separately and do not requalify every older row. **Reported** means the merged implementation report (2026-09-26, `c133000` / `a90d411`); **Historical** means the original audit and needs code recheck. Ratings describe restrictiveness, not correctness or measured capacity. Original recommendations preserve the audit rationale, not fresh implementation approval. In particular, the residual structured-mind helpers in LA024–LA030/LA238 are not the current inner-world publication path; do not expand them merely to preserve an earlier iteration. [DF04](../maintainers/production-data.md#df04--retire-residual-compatibility-paths) owns residual compatibility cleanup. New rationale is an engineering assessment unless an authored decision is explicitly identified.

Implementation starting points: [experience.ts](../../packages/domain/src/experience.ts), [memory-repository.ts](../../apps/server/src/memory-repository.ts), [cognition-maintenance.ts](../../apps/server/src/cognition-maintenance.ts).

## SSP-M01 — Stable recognition and known names

**Implemented for existing channels; integrated qualification remains open. Restrictiveness: Medium — evidence-dependent base-world recognition.** Reliable voice association requires prior familiarity, sufficient current evidence quality and the selected Perception rule. An unfamiliar first-heard voice alone supplies no reliable canonical actor association; words, classification, direction, recognition and name knowledge remain independently available or absent. A supported learned association can persist across departure, return and save/load without naming or conversation membership, while current-body permission still requires current evidence. Anonymous or tentative recognition cannot be replaced with a raw source ID, and later recognition does not refresh unseen position, equipment or activity or relabel all old unknown voices. Current-body continuity, learned familiarity and encounter recording bounds remain separate. Detailed biometric analysis, disguise and mistaken identity remain later world-owned rules. Forgotten/revoked associations follow their support/privacy owner instead of being restored from raw IDs; nonlinguistic bodies retain their own source rules. This replaces the former reliable-first-hearing simplification to preserve meaningful uncertainty without requiring a full biometric simulation. [Base-world policy](../worlds/base/knowledge.md#identity-and-recognition), [shared recognition/freshness contract](../projects/stealth-awareness-tech-design.md#shared-contracts), [SPK](../maintainers/speech-and-social-perception.md) and [shared delivery](../maintainers/stealth-awareness.md).

Module A's [design](../projects/perspective-perception-tech-design.md), [PP03–PP04](../maintainers/perspective-perception.md) and [limits](perspective-perception.md) own detailed familiarity and association rules. Existing raw/consolidated/verbatim-history policies remain here; acoustic response-pattern expiry is not identity forgetting. The [supported-channel evidence](../verification/personal-perception-foundation.md) covers local bodies, voice learning, scoped correction and restoration; future physical producers and full qualification remain open.

## SSP-M02 — Structured experience is the semantic source

**Implemented for supported experience; integrated qualification remains open. Restrictiveness: Medium — complete-source transport boundary; semantic fidelity/privacy are invariants.** Full structured observer-permitted experience survives supported memory adapters, SQL hydration, context preparation, indexing, compaction, consolidation and reflection/dream inputs. Human-facing wording is derived through shared functions, never the sole semantic source. Preserve supplied exact participant/recipient roles, quantities/units, source occurrence time/order separately from observer acquisition, each fact's original time/precision/support, identity/name distinctions and uncertainty; unknown fields are not filled from privileged truth. The [shared acquired-evidence cut](../projects/stealth-awareness-tech-design.md#threat-preparedness-and-surprise) cannot be backfilled by later awareness insertion, retrieval or interpretation, even when the source occurrence predates it. A summary needs retained structured evidence or a faithful structured representation with resolvable sources, not merely links to already lossy display strings. Speech summaries and automatic compaction require the native-derived structural attribution manifest and indexed support described in the technical design; its full size counts toward existing bounds. Missing or oversized attribution does not permit a prose-only fallback. Optional summaries can remain unselected while smaller relevant sources are used, without blocking complete mandatory evidence. The rule applies to speech and other supported experience families, without a new writable mind or per-field dictionary for all world mechanics. Existing row/byte/request limits bound work; overflow defers/refuses instead of silently discarding promised facts. Existing explicit forgetting/decay/privacy rules still govern genuine detail retirement, so this creates no unlimited lifetime-retention promise. [Memory contract](../memory-architecture.md#structured-permitted-experience) and [SPK](../maintainers/speech-and-social-perception.md) own end-to-end acceptance. DG23's later reinterpretation remains independent.

Module A extends this same manifest with source-relative facts and association support; [PP04–PP05](../maintainers/perspective-perception.md) owns integration under [its preservation contract](../projects/perspective-perception-tech-design.md#retention-correction-and-forgetting). Leaving bounded character recall is distinct from authorized forgetting or removal from retained player history.

## LA007

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

The latest 512 eligible linguistic speech experiences are protected from routine and daily consolidation. Heard partial words qualify; purely seen speech and speech with no intelligible words do not. This is the retained verbatim-speech pool, not a ceiling on searchable history or the current conversation. Repository-backed recall can select older retained eligible sources; the complete permitted active conversation has its own preparation/compaction contract ([LA014](#la014), [MH04](#mh04)).

**Reason / tradeoff:** Keep a finite exact-speech tail without confusing it with a first-512 search filter. The historical proposal to reach older retained speech is partly delivered; further model-facing query continuation needs a demonstrated omission under the existing recall owner.

[Speech-pool owner](../../apps/server/src/speech-recall.ts) · [SQL maintenance selection](../../apps/server/src/memory-repository.ts).

Original recommendation: **Expand**.

**Implemented supported-channel PS04-A policy; qualification open:** the [world attention profile](../worlds/base/attention.md#recent-history-and-lasting-memory) retains up to 512 exact ordinary speech sources within an additional byte allowance, while active exact-language obligations preserve their minimum necessary terms separately. Whole sources leave optional protection; no quote is clipped or replaced with invented wording. Explicit remembered impressions and actual source-closure expiry use the coordinated speech/history/knowledge owners under [the redesign](../projects/attention-and-scenes-tech-design.md#56-one-recording-boundary-and-lasting-retention).

## LA008

**Current — source inspected 2026-10-06 · Restrictiveness: Very safe.**

The later attention-selection query takes the first 8 private-mind lines matching its English concern/goal/belief keywords and clips the joined excerpt to 1,600 JavaScript string units. This is not the complete retained-corpus retrieval query: `RecallService.candidates` includes the full accepted inner-world text before its separate 8,000-byte query-embedding admission. The excerpt is a heuristic cue, not verified belief extraction or permission to truncate the accepted mind in final context.

**Reason / tradeoff:** Choose search clues by relevance instead of where they appear in the character's private text.

[Implementation starting point](../../apps/server/src/recall.ts).

Original recommendation: **Replace**.

## LA009

**Current — source inspected 2026-10-26 · Restrictiveness: Safe.**

A query sent for an embedding must fit 8,000 UTF-8 bytes. The retained-corpus candidate path skips paid query embedding when its complete query is too large and returns structured fallback with coverage instead; the later attention path explicitly rejects an oversized compact query. Neither outcome establishes that no matching memory exists. Ordinary lexical fallback independently admits the complete native stimulus plus current goal only within 8,000 UTF-8 bytes; an oversized or empty lexical query retains importance/recency discovery. Keep these different consumers and their reported retrieval quality distinct.

**Reason / tradeoff:** Keep a finite query-size limit, and explain oversized-query failures instead of treating them as no matching memories.

[Implementation starting point](../../apps/server/src/recall.ts).

Original recommendation: **Keep**.

## LA010

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

The later attention-selection path may index one batch of at most 32 eligible previously unindexed source texts, with an optional query prefix. The shared batcher also enforces 8,000 UTF-8 bytes per text and 64,000 bytes for the exact JSON text array; the adapter allows at most 33 texts including the query. Oversized optional source text remains available through structured recall instead of being truncated or deleted. The primary retained-corpus candidate query does not inline a complete source-indexing pass.

**Reason / tradeoff:** Keep indexing work per decision bounded, but report incomplete search coverage and preserve required facts through direct retrieval.

[Attention consumer](../../apps/server/src/recall.ts) · [Shared batcher](../../apps/server/src/embedding-batches.ts) · [Adapter bounds](../../packages/ai/src/embedding.ts).

Original recommendation: **Review**.

## LA011

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

The background indexer processes eligible memory sources, not only speech, through the same count-and-byte-bounded embedding batcher as LA010. It rotates through NPCs one batch at a time, returning each successfully indexed actor to the end of that background run's queue. One run can therefore process several batches for an actor without another character decision; every batch still needs spending admission and a recorded attempt. The 32-source ceiling applies to each batch, not the complete background run or retained speech.

**Reason / tradeoff:** Keep bounded, fairly scheduled indexing and preserve incomplete coverage explicitly. Additional batches still need admission; unfinished work does not authorize automatic paid retries.

[Background indexer](../../apps/server/src/recall.ts) · [Shared batcher](../../apps/server/src/embedding-batches.ts).

Original recommendation: **Keep**.

## LA012

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

The attention-selection cache retains embeddings for 16 recent queries per actor. The retained-corpus path separately stores one exact query entry under its world/actor key, checking query content, generation, model and dimension before reuse. Neither is a limit on the number of stored or searchable memories.

**Reason / tradeoff:** Bound replaceable query reuse. Eviction can require recomputation under spending admission; it does not delete source evidence or justify claiming complete semantic coverage when an embedding is unavailable.

[Implementation starting point](../../apps/server/src/recall.ts).

Original recommendation: **Keep**.

## LA013

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

Raw experiences become eligible for replacement by summaries after 6 game hours; this age alone does not prevent recalling them.

**Reason / tradeoff:** Keep the distinction between summarization eligibility and recall eligibility; do not hide an experience merely because it is older than six hours.

[Experience policy](../../packages/domain/src/experience.ts) · [SQL maintenance eligibility](../../apps/server/src/memory-repository.ts).

Original recommendation: **Keep**.

**Implemented attended-detail policy; qualification open:** six game hours is the preferred attended-detail horizon within explicit count/byte bounds, with actual shortened coverage disclosed. Ordinary attention starts capture without a watch action; useful lasting impressions are separate, and trivial sequences may expire. [PS-L02](product-scalability.md#ps-l02--attention-and-sensory-grouping) owns these coordinated current limits and their qualification. Ordinary raw-experience summarization eligibility above remains separate.

## LA014

**Changed — current SQL path checked · Restrictiveness: Liberal.**

Decision/reflection preparation reuses source bodies only within its actor/generation request. The cache retains at most the existing 8,192-row / 4 MiB preparation allowance and evicts on pressure; eviction causes rereading, never evidence truncation. Reused bytes still count against each hydration admission. Conversation-covered optional sources are excluded before SQL selection limits; independently required evidence and the complete conversation retain their separate admission guarantees.

The former 512-raw-record preselection is bypassed by repository-backed recall. PostgreSQL ranks current eligible indexed sources, returns 300 optional results, and supplements required sources; unindexed fallback uses importance and recency. Repository selection accepts 1–1,000. The legacy in-memory 512 setting still exists.

**Reason / tradeoff:** Search retained eligible history before limiting returned results; keep model context bounded. This does not guarantee semantic recall of unindexed sources. The [AE08 experiment](action-experience.md#ael08) can rank an eligible personal method collection under actual request space pressure, even when the memory count is below 300. Its separate method index rows share the existing indexing worker and request budgets without counting as personal history rows. Adoption awaits the AE08 comparative qualification.

[Implementation starting point](../../apps/server/src/recall.ts).

Original finding and recommendation superseded by the merged implementation; the ID remains stable.

**Accepted SPK integration:** The current complete-group guarantee is replaced by bounded automatic actor context: exact mandatory causes, an existing valid summary and recent exact suffix, with older relevant sources selected through scoped recall before hydration. Complete retained history remains available; it is not all required on each turn. Optional compaction/recall unavailability does not block a response that has complete mandatory evidence. [SPK](../maintainers/speech-and-social-perception.md) owns cutover; this row keeps the current SQL evidence.

## LA015

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

An experience with importance at least 8 out of 10 must be represented by a separate unchanged-text group when consolidated: its group contains exactly that one source and the original summary text. This protection is enforced at publication, not only in model instructions. It does not override explicit forgetting, correction or privacy obligations.

**Reason / tradeoff:** Review whether the importance score reliably identifies memories that must survive unchanged before moving the cutoff.

[Implementation starting point](../../packages/domain/src/experience.ts).

Original recommendation: **Review**.

## LA016

**Historical value — no active expiry consumer at the inspected revision · Restrictiveness: — (not enforced).**

The historical `historyDays: 30` constant remains declared, but the inspected runtime has no consumer applying it as an automatic summary-expiry window. Consolidation retains unrelated summaries; age alone does not delete them. The canonical memory contract labels weekly/thirty-day transformation as a future idea, not delivered expiry. Retained history therefore still has the growth exposure in [MH06](#mh06).

**Reason / tradeoff:** Do not promise automatic forgetting that does not run, or introduce deletion merely to make an unused constant true. A future retention rule needs an explicit accepted policy, preservation of required evidence and scoped verification; this correction is not a decision to retain everything forever.

[Declared value and summary publication](../../packages/domain/src/experience.ts) · [Future transformation ideas](../memory-architecture.md#future-memory-transformation-ideas--not-implemented).

Original recommendation: **Review**.

## LA017

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

Each generated consolidation summary must fit 1,200 UTF-8 bytes at native publication; the model schema independently allows up to 1,200 JavaScript string units. These are different checks for non-ASCII text. Protected-source identity and text preservation still apply; an oversized required source is not permission to truncate it.

**Reason / tradeoff:** Allow longer summaries when needed to preserve meaning, and use consistent size accounting for text containing non-English characters.

[Native admission](../../packages/domain/src/experience.ts) · [Response schema](../../apps/server/src/cognition-contracts.ts).

Original recommendation: **Expand**.

## LA018

**Current — source inspected 2026-10-06 · Restrictiveness: Too liberal.**

The SQL scheduling status signals pressure at 8,192 awareness records or 8,208 personal memories for an actor. It does not stop simulation, limit total retained history or mean that all of those records reside in the hot projection. The separate hot-memory bounds are in [MH05](#mh05).

**Reason / tradeoff:** Preserve movement and memories while improving long-history storage; this warning threshold alone does not prevent unlimited history growth.

[SQL scheduling facts](../../apps/server/src/memory-repository.ts) · [Maintenance scheduler](../../apps/server/src/cognition-maintenance.ts).

Original recommendation: **Review**.

## LA019

**Current — source inspected 2026-10-06 · Restrictiveness: Very safe.**

An accepted inner-world snapshot contains 1–10 files. `flattenFiles` also validates distinct permitted filenames and per-file text allowances; it rejects an invalid snapshot rather than accepting a truncated one.

**Reason / tradeoff:** Replace the file-count ceiling with a total text allowance, allowing the character to organize the same amount of information across more files.

[Implementation starting point](../../packages/domain/src/experience.ts).

Original recommendation: **Replace**.

## LA020

**Current — source inspected 2026-10-06 · Restrictiveness: Very safe.**

Each accepted inner-world file is limited to 500 normalized whitespace-delimited words and 8,000 UTF-8 bytes, counting the filename with the text. This is a per-file allowance in addition to LA019, not a single 80,000-byte pool that a larger file can borrow from.

**Reason / tradeoff:** Use a coherent total private-text allowance so important information is not rejected simply because one file needs more space.

[Implementation starting point](../../packages/domain/src/experience.ts).

Original recommendation: **Replace**.

## LA021

**Current — source inspected 2026-10-06 · Restrictiveness: Very safe.**

A reflection or dream inner-world publication supplies 1–3 nonempty short presentation thoughts, each at most 20 words; the response schema additionally checks at most 240 JavaScript string units. These are not the daily consolidation summaries, which use LA017, or the residual structured-mind thought in LA026.

**Reason / tradeoff:** Review this as a presentation choice; the short displayed thoughts do not need to contain the character's complete private reflection.

[Native publication](../../packages/domain/src/experience.ts) · [Reflection schema](../../apps/server/src/cognition-contracts.ts).

Original recommendation: **Review**.

## LA022

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

One reflection publication can include at most 16 knowledge-note changes, 16 learned-name changes, 8 goal changes and 8 appraisal changes. Each still uses its own authority, evidence and revision checks; the count allowances do not permit replacing player intentions.

**Reason / tradeoff:** Allow larger updates when they fit the request and can be validated and saved together safely.

[Publication owner](../../packages/domain/src/experience.ts) · [Reflection schema](../../apps/server/src/cognition-contracts.ts).

Original recommendation: **Expand**.

## LA023

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

A character retains only the latest 100 short thoughts produced for display in the thought-history list.

**Reason / tradeoff:** Keep a short display-history allowance for now, but make it clear that older thought text is removed from this structure.

[Implementation starting point](../../packages/domain/src/experience.ts).

Original recommendation: **Keep**.

## LA024

**Residual helper — source inspected 2026-10-06 · Restrictiveness: Very safe.**

The older structured representation of a character's mind permits 10 prose documents and 80 records describing beliefs, relationships or similar facts.

**Reason / tradeoff:** Replace separate object counts with a total storage allowance and retrieve only relevant information for each decision.

[Implementation starting point](../../packages/domain/src/mind.ts).

Original recommendation: **Replace**.

## LA025

**Residual helper — source inspected 2026-10-06 · Restrictiveness: Safe.**

A model's proposed update to the older structured character mind may contain at most 100,000 bytes.

**Reason / tradeoff:** Keep a total update-size guard to bound validation and saving work; reject oversized updates with an explicit reason.

[Implementation starting point](../../packages/domain/src/mind.ts).

Original recommendation: **Keep**.

## LA026

**Residual helper — source inspected 2026-10-06 · Restrictiveness: Safe.**

A displayed thought from the older structured-mind workflow is limited to 2,000 characters and 250 words.

**Reason / tradeoff:** Keep a finite display-text allowance, but distinguish this older workflow from the newer twenty-word reflection output.

[Implementation starting point](../../packages/domain/src/mind.ts).

Original recommendation: **Keep**.

## LA027

**Residual helper — source inspected 2026-10-06 · Restrictiveness: Safe.**

Each document or record update in `commitCognition` can cite at most 16 evidence links; this is not a single sixteen-link total for the entire proposed update. Each document title is limited to 120 JavaScript string units. These checks belong to the residual structured-mind helper, not the current freeform inner-world filename contract.

**Reason / tradeoff:** Preserve all evidence needed to support a belief within a total update allowance; a document-title limit can remain a separate display choice.

[Implementation starting point](../../packages/domain/src/mind.ts).

Original recommendation: **Replace**.

## LA028

**Residual helper — source inspected 2026-10-06 · Restrictiveness: Safe.**

The older character-mind workflow remembers only its latest 300 completed-update identifiers to avoid applying the same update twice.

**Reason / tradeoff:** Tie duplicate-update prevention to durable saved job records before changing how long these identifiers are retained.

[Implementation starting point](../../packages/domain/src/mind.ts).

Original recommendation: **Replace**.

## LA029

**Residual helper — source inspected 2026-10-06 · Restrictiveness: Very safe.**

The in-memory `get_memories` helper returns 30 entries by default and clamps the requested count to 0–300. It reports omitted and required-missing entries instead of granting them extra slots. These helper limits do not describe the retained-corpus SQL selection or the independently paged player/inspector history in MH08; the remaining structured-mind verification script is not evidence that the current director uses this older preparation path.

**Reason / tradeoff:** Select memories using relevance and available request space, and allow additional query pages rather than permanently hiding results beyond the count.

[Implementation starting point](../../packages/domain/src/mind.ts).

Original recommendation: **Replace**.

## LA030

**Residual helper — source inspected 2026-10-06 · Restrictiveness: Safe.**

The in-memory `get_memories` helper has a 30,000-byte default serialized-result allowance, clamped to 0–400,000 bytes. Required entries also consume it, with missing required IDs explicitly reported. Its older `cognitionContext` caller requests different tier-specific budgets and rejects missing required evidence. The production retained-corpus path has its own preparation and complete-context allowances.

**Reason / tradeoff:** Keep a response-size budget, but align it with the actual model request so the query does not return unusably large results.

[Implementation starting point](../../packages/domain/src/mind.ts).

Original recommendation: **Review**.

## LA031

**Removed — absence rechecked 2026-10-06 · Restrictiveness: — (removed).**

**Former limit, now removed:** The code advertises memory-query quotas of 300 experiences and 400,000 bytes in a metadata object, while separate code enforces the query limits.

**Reason / tradeoff:** Removed the duplicate 300-experience/400,000-byte metadata. The memory-query implementation still enforces its actual limits.

[Implementation starting point](../../packages/domain/src/mind.ts).

Original recommendation: **Completed removals**.

## LA082

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

Only one background memory-maintenance job runs at a time, and it waits while interactive cognition is busy.

**Reason / tradeoff:** Ensure memory summarization eventually runs even when characters continuously receive interactive requests, without starting unlimited simultaneous paid jobs.

[Implementation starting point](../../apps/server/src/cognition-maintenance.ts).

Original recommendation: **Review**.

## LA083

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

Background memory maintenance for the same character is spaced at least 60 real seconds apart.

**Reason / tradeoff:** Retain spending control, but adjust the spacing if summarization cannot keep up at faster simulation speeds.

[Implementation starting point](../../apps/server/src/cognition-maintenance.ts).

Original recommendation: **Review**.

## LA084

**Implemented · Restrictiveness: Safe.**

The maintenance scheduler checks simulation deadlines and changed actor sources for raw experiences older than 6 game hours that can be summarized. Advisory checks read the last durable snapshot instead of forcing a save per actor. New sources can wait until the next routine commit (normally one real second). Advisory SQL inspections are also limited to once per actor per real second; unchanged actors retain their simulation deadlines. Actual maintenance selection flushes first.

**Reason / tradeoff:** Keep summarization grouped into useful batches, while allowing the scheduler to respond when retained history grows too quickly.

[Implementation starting point](../../apps/server/src/cognition-maintenance.ts).

Original recommendation: **Review**.

## LA085

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

The SQL-backed daily-review selector can return one eligible source and partitions a completed day under SV09/SB07. The older pure `consolidationBatch` fallback requires at least two sources for daily mode; that check is not a universal runtime minimum. Protected-only selections can take native cleanup instead of buying a summarizer call.

**Reason / tradeoff:** Judge unnecessary summarization at the actual selected consumer. Do not add a two-source gate that strands a final one-record SQL partition, and do not infer unlimited whole-day preparation from the fallback selector.

[SQL selector](../../apps/server/src/memory-repository.ts) · [Fallback selector](../../apps/server/src/memory-consolidation.ts) · [Execution](../../apps/server/src/cognition-maintenance.ts).

Original recommendation: **Keep**.

## LA086

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

A native-downtime reflection opportunity requires no accepted reflection in the current game day and at least one game hour since the last accepted reflection. Separately, the maintenance scheduler durably records at most one reflection-harness attempt per actor per game day before starting it. Failure does not clear that attempt marker or authorize a retry; a later opportunity can remain queued for another eligible day. These rules do not schedule hourly paid reflection. Dream-episode eligibility, daily-summary cursors and the real-time maintenance cooldown remain separate.

**Reason / tradeoff:** Review reflection frequency as intended character behavior rather than assuming every new event needs another reflection call.

[Implementation starting point](../../apps/server/src/cognition-maintenance.ts).

Original recommendation: **Review**.

## LA087

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

The bundled cognition policy makes a dream eligible after 7,200 game seconds continuously in its configured restorative-rest effect. The engine reads the installed status-effect reference and elapsed threshold; an explicitly null dream policy disables this opportunity. Episode identity, current eligibility and spending admission still apply.

**Reason / tradeoff:** Treat the two-hour delay as an authored sleep/dream rule, not a universal engine requirement.

[Authored default](../../packages/domain/src/worlds/base/cognition.ts) · [Maintenance consumer](../../apps/server/src/cognition-maintenance.ts).

Original recommendation: **Review**.

## LA088

**Current — configured body gates, October 2 · Restrictiveness: Safe.** The bundled world's installed body policy requires health of at least 40% and food of at least 30 for provider-backed maintenance. Reflection additionally requires energy of at least 30. Domain cognition commits use their distinct energy threshold 15, exempting an active configured dream/rest episode; intake watches below 15 and below 10, while the director retains only its former below-15 reconsideration boundary. Action/controller/capability/participation guards still apply. These are separate authored predicates, not a merged universal distress rule.

Exact body/manifest/status/cognition dependency evidence is captured before asynchronous work and rechecked at completion, alongside current meter eligibility. Missing optional meters remain absent. A world can disable dreaming explicitly and author no body-based thinking gate. Native hourly protected-only cleanup retains its prior ungated housekeeping behavior; it is not a paid maintenance call.

**Reason / tradeoff:** Preserve the accepted differences between maintenance, commits and reflection while making their thresholds world-owned. Delay does not authorize a survival action or a provider retry. [Body policy](../../packages/domain/src/worlds/base/body-policy.ts), [maintenance consumer](../../apps/server/src/cognition-maintenance.ts), and [current native/server evidence](../verification/world-configured-survival.md) own behavior and its limits. No current live model-quality claim is made; broader maintenance tuning remains open.

## LA089

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

Memory-summarization input packing uses a 220,000-character allowance, counting encoded source text plus instructions and a 4,096-character framing estimate. This is distinct from the earlier 128-source/512-KiB SQL preparation allowance. A single source that cannot fit fails explicitly; additional complete-source partitions require separately admitted calls.

**Reason / tradeoff:** Keep complete-source batches small enough for the model, and split additional memories into further authorized requests.

[Summarization packing](../../apps/server/src/memory-consolidation.ts) · [SQL source preparation](../../apps/server/src/memory-repository.ts).

Original recommendation: **Review**.

## LA090

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

Each memory-summarization call permits 8,192 output tokens; batch sizing estimates 24,576 output characters plus 128 characters of fixed overhead.

**Reason / tradeoff:** Keep output room for faithful summaries without requiring the model to erase distinctions just to fit the batch.

[Output estimate and packing](../../apps/server/src/memory-consolidation.ts).

Original recommendation: **Review**.

## LA193

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

The remote inner-world workspace requests at most 20 listing entries and rejects a returned continuation cursor rather than silently accepting the first page. Export rejects an authored file reported above 8,000 bytes; the transport independently stops a file response above 16,000 bytes, and final `flattenFiles` admission enforces LA019/LA020 including filenames. Export also rechecks the workspace revision; listing, transfer and accepted-file quotas are different boundaries.

**Reason / tradeoff:** Keep bounded, complete snapshot export rather than silently omitting files. Any future increase in accepted file capacity must reconcile listing coverage and byte limits together; following extra pages is not currently delivered.

[Workspace listing/export](../../apps/server/src/workspace.ts) · [File transport](../../packages/ai/src/macrofold.ts).

Original recommendation: **Review**.

## LA208

**Current — revised 2026-10-14 · Restrictiveness: Safe (visible history is paged).**

The live player snapshot carries the selected character's committed memory revision and privacy epoch, without retrieving personal-memory text. While visible, the Character panel reads the newest **20** eligible history records through `/api/memories`; **Older memories** and search continue through every eligible retained record ([MH08](#mh08)). The latest unfiltered page refreshes after new personal evidence. Search and older pages keep their reading range and offer **New memories — refresh** instead. Hiding the panel stops further reads and preserves the query and requested page depth; reopening or renewed control reads that depth using current authorized cursors. Concurrent arrivals can shift that older range. God inspection of a non-player character uses the same paged, searchable history with a **Private thoughts only** filter for remembered private thoughts; reflection thoughts in the mind state are shown in full, because only the latest 100 are retained ([LA023](#la023)). Another human's memories are never available.

**Reason / tradeoff:** Avoid database retrieval and unrelated forced saves for an unread panel while keeping all retained memories reachable. The first page now follows chronological history instead of the former context selector's importance-ranked fallback. One active reader coalesces replacements; rows with an obsolete character, query, authority, timeline, privacy or visibility identity are hidden before a replacement read completes. Only eligible sources are read (forgotten sources, inferred duplicates and summaries built on forgotten or corrected sources stay excluded), so paging never widens recall eligibility. A corrected memory stays visible as witnessed history, and its correction is a separate event; labelling corrected entries would need a separate decision.

[Snapshot](../../apps/server/src/view.ts), [history pages](../../apps/server/src/memory-history.ts).

Original recommendation: **Replace** — delivered.

## LA219

**Removed — source inspected 2026-10-06 · Restrictiveness: — (removed).**

**Former limit, now removed:** When the domain event-handling code creates a memory, it stores identifiers for only the first 8 characters, animals or objects associated with that memory.

**Reason / tradeoff:** Removed the eight-reference memory cutoff. Memory creation copies every supplied permitted reference to the beings and objects involved.

[Memory creation](../../packages/domain/src/events.ts).

Original recommendation: **Completed removals**.

## LA220

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

The native `remember` proposal boundary still permits a summary of at most 700 JavaScript string units; this does not cap every stored awareness, reflected thought or consolidation summary. The current `appendMemory` deduplication checks the same event ID and memory kind among resident records, with no one-game-hour lookback. The historical lookback description is not a current repeat-observation rule.

**Reason / tradeoff:** Preserve a memory's full meaning and distinguish genuinely new events from repeated descriptions of the same observation.

[Proposal admission](../../packages/domain/src/kernel.ts) · [Memory append/deduplication](../../packages/domain/src/events.ts).

Original recommendation: **Expand**.

## LA238

**Residual helper — source inspected 2026-10-06 · Restrictiveness: Safe.**

The residual structured-mind helper accepts local document/record IDs of 1–64 ASCII letters, digits, underscores or hyphens, excluding unsafe object-property names. Current freeform inner-world filenames use their separate Unicode filename rule in `flattenFiles`; this helper limit is not a reason to narrow or rebuild that file interface.

**Reason / tradeoff:** Keep internal labels bounded and align them with every interface that reads or writes those same documents.

[Residual structured-mind admission](../../packages/domain/src/mind.ts) · [Current file admission](../../packages/domain/src/experience.ts).

Original recommendation: **Expand**.

## SV09

**Reported · Restrictiveness: Safe.**

**Maintenance preparation:** 128 sources and 512 KiB per batch. Both stored source bytes and normalized input are bounded. Remaining history waits for later batches.

**Reason / tradeoff:** Bound source hydration and model preparation; unfinished eligible history is resumed later.

[Implementation starting point](../../apps/server/src/memory-repository.ts).

## SV10

**Reported · Restrictiveness: Safe.**

**Maintenance publication:** One actor, up to 128 selected source IDs, at most 512 matching records per history table. Excessive aliases or related records cause refusal rather than unlimited loading.

**Reason / tradeoff:** Bound revision/alias validation at publication; protects latency but can refuse unusually connected history.

[Implementation starting point](../../apps/server/src/memory-repository.ts).

## SB07

**Reported · Restrictiveness: Safe.**

Consolidation commits one bounded batch at a time. A day is processed through resumable batches rather than one all-day transaction. This limits how much history can be considered together. An oversized individual source stops that batch rather than being skipped.

**Reason / tradeoff:** Bound maintenance work while preserving source coverage and resumable progress; cross-batch semantic quality remains to be qualified.

## QU10

**Reported · Restrictiveness: Safe.**

Knowledge-note pages: **40 default / 100 maximum**.

**Reason / tradeoff:** Bound each private-note page without limiting total notes.

## MH01

**Current — source inspected at `af1eb02` · Restrictiveness: Liberal.**

**Exact vector search has no corpus-size work cap.** No fixed maximum on eligible indexed vectors considered for one actor/model/generation. The application requests 300 optional results; repository selection accepts 1–1,000. SQL orders by exact cosine distance over the scoped vector corpus before applying LIMIT. The scope index is not an approximate nearest-neighbor index.

**Exposure / consequence:** Every semantic recall after sufficient history accumulates; conversations and witnessed events grow sources without extreme item creation. Optional retrieval gets slower or times out; it is not a direct world-stop mechanism. PostgreSQL uses a separate read lane and a 5-second statement timeout, which does not include queued wait or cap cumulative multi-query work.

**Reason / tradeoff:** Preserve complete eligible recall and avoid unqualified approximate-search omissions. Retain this policy while measuring mature corpora; improve/index search with recall-quality evidence rather than silently dropping old memories.

**Evidence:** Existing synthetic PostgreSQL top-100 evidence: about 100,000 sources cost 139 ms median / 319 ms p95 for vector selection and 180 / 498 ms for full local retrieval. These are [prior component measurements](../verification/data-foundation.md#data-foundation-runtime), not fresh measurements of the current top-300 caller. [Implementation](../../apps/server/src/memory-repository.ts) (`readSelection; initialize`). [Revisit C17](../maintainers/limits-audit.md#c17).

## MH02

**Current — source inspected at `af1eb02` · Restrictiveness: Liberal.**

**Coverage diagnostics count the whole scoped corpus.** No scanned-row cap in count/readCoverage: COUNT(\*) covers all eligible sources and matching vectors. It returns two scalar counts, not memory bodies. RecallService.candidates asks for coverage before selection on each recall; a one-row result does not bound database work.

**Exposure / consequence:** Repeated decisions in a mature world repeatedly count growing indexes. Cost can add to recall latency; this pass does not establish that counting dominates vector scoring.

**Reason / tradeoff:** Accurate coverage explains indexed/missing evidence. Prefer maintained revision-scoped counts or cheaper threshold checks if measured; retain truthful diagnostics.

**Evidence:** No new timing measurement; distinguish index scans from payload hydration. [Implementation](../../apps/server/src/memory-repository.ts) (`count; readCoverage; apps/server/src/recall.ts candidates`). [Revisit C17](../maintainers/limits-audit.md#c17).

**Implemented mitigation:** The 512-entry coverage cache follows actor source changes and exact actor/model/dimension vector publication. Unrelated actors and other models retain reuse; restore/global/unknown changes reset it, and explicit transactions bypass it. Active readers retain their stamps across eviction, so stale reads cannot republish reusable counts. Stamp maps are bounded by cached entries and outstanding readers. Misses still perform exact counts. [PW09 correctness evidence](../verification/data-foundation.md#pw09--unicode-and-scoped-retrieval).

## MH03

**PW09 Unicode/scoped reuse locally verified; large-history recovery and release qualification remain open.** [Matched 5k/25k/100k evidence](../verification/data-foundation.md#pw09--unicode-and-scoped-retrieval) preserves ordered lexical/caller results and removes unrelated reranking/counts. One 100k cold exact request and all six 100k restores fail unchanged deadlines; rollback preserves committed evidence. These failures remain in [C17](../maintainers/limits-audit.md#c17), without a retained-memory cap or production ANN switch.

**Changed · Restrictiveness: Liberal.**

**Indexed lexical recall has no total match-work cap.** Ordinary decision recall without a usable query vector and with an admitted lexical query (LA009), and selectContext(query != null), share a derived text projection with explicitly positioned quoted tsvector/GIN values. Projection/query normalization shares history’s NFKC, lowercase, dotted-I fold and Unicode letter/mark/number words; PostgreSQL locale cannot change boundaries. Original wording is preserved. Existing PostgreSQL lexeme bytes (<2,047), positions (16,383) and repeated positions (255) remain parser edges, not new history caps. Unique query tokens match word prefixes with OR semantics; native text rank replaces historical arbitrary substring-count scoring. Protected required records precede matches, then importance/recent fallback fills the optional limit (maximum 300). The null-query branch remains recent-history selection. Exact vector recall is separate and unchanged.

**Exposure / consequence:** Ordinary character recall and invention/world-assistant context reads on a mature actor can scan growing text. PostgreSQL can delay other read-lane work; bounded output alone does not bound scan work.

**Reason / tradeoff:** Keep all eligible history discoverable. Use an indexed lexical search and bounded preparation with explicit coverage, not a fixed newest-record prefilter that loses relevant older evidence.

**Evidence:** C and en_US.UTF-8 correctness checks preserve original wording and ordinary ASCII ordered scores. The [PW09 matrix](../verification/data-foundation.md#pw09--unicode-and-scoped-retrieval) records 18 synthetic PostgreSQL runs: after an unrelated source commit lexical SQL falls 6 → 5, with no rerank and unchanged freshness/body admission. Every warm selective/broad result remains ordered identically; new relevant evidence invalidates and outranks the old optional match. Broad matching still examines 4,999 / 24,999 / 99,999 sources. Shared-host timings do not qualify natural workloads. [Implementation](../../apps/server/src/memory-repository.ts) (`selectContext`). [Revisit C17](../maintainers/limits-audit.md#c17).

**Implemented mitigation:** Inverted indexes avoid parsing every JSON source on each miss; an indexed required/importance fallback avoids an extra full sort. Repeated normalized selectContext selections use a 64-entry actor-source/reset-scoped cache with snapshot source validation; unrelated actor/vector changes preserve reuse. Explicit transactions bypass shared entries. Broad matches still rank substantial postings, with no approximate/corpus cutoff. Hydration has MH04 admission checks. The derived projection/index adds disk/write cost and rebuilds from canonical sources under the revision-readiness contract in [MH15](#mh15--delayed-lexical-preparation). [Measured evidence](../verification/immediate-gameplay-limits.md#immediate-gameplay-limits).

## MH04

**Changed · Restrictiveness: Safe.**

Conversation/required/correction preparation allows 8,192 unique sources and 4 MiB of serialized bodies. Selection detects overflow before hydration in one scoped SQL snapshot. No partial required set is returned. Existing paged history provides access beyond one preparation.

**Reason / tradeoff:** Keep ordinary decisions from materializing arbitrary history while preserving all durable evidence. Conversation context now uses [actor-scoped compaction](narration.md#la236); metadata admission and uncovered-body hydration retain these safety bounds, so an oversized cold preparation still fails explicitly. Optional top-result limits do not bound exact search. [Owner](../memory-architecture.md#retrieval-preparation-admission).

**Accepted SPK integration:** Replace mandatory Conversation membership as a selector/cache dependency while retaining these admission bounds, complete mandatory source preparation and source/privacy revision validation. Select automatic and optional source sets before hydration; their bounded context does not require every retained utterance or an all-history metadata scan. An existing valid summary and recent exact suffix can support the response while optional older recall/compaction is unavailable. Structured source bodies and their semantic renderings both fit the applicable preparation path; a concise display sentence is not permission to drop selected meaning. [SSP-M02](#ssp-m02--structured-experience-is-the-semantic-source) and [SPK](../maintainers/speech-and-social-perception.md) own the stronger target; no new numeric allowance is selected.

## MH05

In the [personal cooperation target](../technical/goals-and-intentions/README.md), retain eligible trade evidence and actual scheduled work through their owners. An ordinary promise, felt duty or goal grants no special retention to its conversation and has no automatic fulfillment. Keep minimum supported details of an adopted intention. Test ordinary loss of the quotation, private retrieval of retained material after release from RAM, and withdrawal of the sole support for a detail separately. [AG14](../maintainers/agent-agency.md#ag14--personal-intentions-and-remembering-to-act) and BW17 own qualification.

**Changed · Restrictiveness: Safe for awareness; Too liberal for remaining personal-memory growth.**

Resident awareness: ordinary latest 256 records/actor, targeting 1 MiB while always preserving the latest 24 observation records and each latest eligible ongoing personally received agreement. Required agreement evidence is additional to the ordinary tail/byte target; unknown remote withdrawal does not erase remembered assent. Startup selects the indexed current agreement sources and row-bounded tail; post-commit eviction applies bytes to ordinary history. Every evicted source remains eligible in SQL. Personal memory records still use the six-hour window plus protected commitments. Expiry compaction may lag eligibility by one game minute to amortize copying.

**Reason / tradeoff:** Automatic observation growth should not pin six hours of bodies and event dependencies. Native continuity retains its 24-record tail; explicit old-source reads use SQL. Required native personal records are not silently removed to achieve a global byte claim. Individual admitted transitions still retain complete output until commit. [Owner](../performance/preparation.md#inactive-history-residency); [C18](../maintainers/limits-audit.md#c18).

## MH06

**Current — source inspected at `af1eb02` · Restrictiveness: Too liberal.**

**Canonical history and derived artifacts have no aggregate retention quota.** The finite attention/experience pools in [EC-L04](#ec-l04--no-new-lifetime-forgetting-or-physical-retention-promise) do not establish a general total-row/byte bound for all canonical history, retired source versions, revision-keyed vector cache and attempt provenance. Recall eligibility alone does not imply physical deletion. Indexing takes bounded pending batches, while other queue/cache/history storage can keep growing.

**Exposure / consequence:** Normal observation, speech, source edits and embedding work accumulate disk use. Eventually backup size, I/O and disk exhaustion matter; a failed durable commit pauses simulation. That is a long-running capacity risk, not evidence that ordinary short play already exhausts disk.

**Reason / tradeoff:** Preserve evidence, correction provenance and paid-artifact reuse until an explicit retention policy exists. Add growth monitoring and policy-owned archival/eviction before destructive pruning; protect important history and uncertain paid execution.

**Evidence:** Production-data D2 owns retention semantics; a storage quota must not silently erase meaningful events. [Implementation](../../apps/server/src/memory-repository.ts) (`project; pending; memory_vector_cache and memory_index_attempts`). [Revisit C20](../maintainers/limits-audit.md#c20).

## MH07

**Changed · Restrictiveness: Liberal.**

**Explicit edits prepare the full affected dependency set, with no source-count/byte cap.** Creator event edits, character-memory edits, correction and forgetting follow indexed source/event aliases, summary dependencies and correction links outside the mutation queue. Only requested event bodies and affected source bodies are loaded. All appraisals for affected actors are included because privacy invalidation clears terminal records too. Publication rejects a changed world rather than using stale preparation. No automatic retry is added.

**Exposure / consequence:** Ordinary small edits avoid unrelated lifetime memory/event bodies. A heavily referenced event or an actor with many appraisals can still require substantial RAM and work. The existing five-second read statement deadline can reject a large dependency query; affected records are never silently skipped. Full recovery and explicitly requested full actor-history maintenance still materialize complete scoped history.

**Reason / tradeoff:** Preserve complete correction/forgetting semantics while reducing unnecessary reads and mutation-lane occupancy. The former whole-world creator-edit preparation is removed. Resumable preparation remains a future response to measured large dependency closures, rather than speculative infrastructure.

**Evidence:** [Implementation](../../apps/server/src/history-edit.ts), [verification](../verification/history-storage-efficiency.md#history-storage-efficiency). [Revisit C21](../maintainers/limits-audit.md#c21); D2/PF08 retain larger dependency and hosted qualification.

## MH08

**Current — revised 2026-10-14 · Restrictiveness: Safe per request; no cap on reachable history.**

Owner memory history and search (`/api/memories`, god variant for inspectable non-player characters) select pages of **20** newest first by (time, ID, source kind), then return each page in chronological reading order, with a fenced continuation cursor of at most 2,048 characters. A search accepts up to **200** characters, which become at most **8** distinct Unicode letter/mark/number words of at most **64** characters each; every word must match the start of a word in the memory text the viewer is shown (`recall_sources.search_text`, AND semantics). The server matches after NFKC normalization, lowercasing and the dotted-İ fold (`İzmir` matches `izmir`), so matching does not depend on the database locale; accents must match (“eloise” does not find “Éloise”). A search or the **Private thoughts only** filter examines at most **2,000** eligible memories per request, read in chunks of 250 that stop once a page of matches is found; when that window holds no more matches, the response says so and the cursor continues into older memories. The same bounds apply to perceived-event search ([HR06](hearing-and-speech.md#hr06--history-paging-and-growth)). A plain browse request reads 21 index rows and hydrates at most 20 bodies within the shared [preparation allowance](#la014).

Hydrated and displayed rows retain their source family plus ID, including when two families share the same ID and timestamp. Pagination, ordering and client deduplication use that complete identity. The **Remembered speech only** filter uses the same 2,000-row window, selects records of words that reached this character and admits each body through the same native reader. A privacy edit or forgetting committed while a database read is pending rejects the older page before disclosure.

**Reason / tradeoff:** Predictable work per request on a growing corpus, while every eligible retained memory stays reachable through continuation. Matching only displayed text means a search adds no exposure beyond that text: it cannot confirm unheard words or forgotten sources. [BW22](../maintainers/base-world.md#bw22--observer-safe-names-in-event-text) repaired targeted-event names at occurrence: the stored perspective uses the witness's then-permitted name rather than the target's global name. Its [native/PostgreSQL evidence](../verification/camp-life.md#observer-safe-target-names-bw22) does not qualify arbitrary generated prose or authorize rewriting historical development saves. Search still matches only the resulting displayed text; it does not confer name knowledge. Prefix matching is weaker for scripts without spaces; semantic search would need paid query embeddings and is not used. Measured on one host with the earlier SQL matcher: a 2,000-row window with no match took 107 ms, the following continuation 21 ms; the chunked JavaScript matcher's private-thoughts window with no match took 38 ms ([evidence](../verification/player-clarity-ui.md#review-follow-up)). History retains its displayed-text AND-prefix matcher; [MH03](#mh03) now uses the same Unicode words with separately serialized OR-prefix database recall. [Source browse](../../apps/server/src/memory-history.ts) · [Rust browse](../../native/game-server/src/store/recall/browse.rs) · [search terms](../../apps/server/src/text-search.ts).

## KG01

**Current — source inspected at `af1eb02` · Restrictiveness: Too liberal.**

**Private-note candidates enumerate all actor documents.** subjectKnowledgeCandidates walks all documents in world.actorKnowledge[actorId], formats nonempty subject notes and creates candidate text before later relevance selection. Individual note lengths are bounded, but document count and total candidate-construction bytes have no bound here. The note collection is resident.

**Exposure / consequence:** Learning about many people or creator-authored notes increases per-decision preparation. It usually grows more slowly than automatic memory/awareness; 10,000 subject notes is an extreme fixture, not a forecast for a normal session.

**Reason / tradeoff:** Keep all known subjects available. Select scoped relevant documents before formatting; keep exact involved-subject lookup and per-document controls.

**Evidence:** Existing 10,000-pad fixture measured candidate projection at 77 ms median / 106 ms p95; [prior fixture evidence](../verification/items-and-knowledge.md#editable-knowledge-and-observer-names), not a new run or natural-growth estimate. [Implementation](../../apps/server/src/knowledge-context.ts) (`subjectKnowledgeCandidates`). [Revisit C07](../maintainers/limits-audit.md#c07).

**Implemented mitigation:** Current candidate preparation checks a combined 8,192 current-world/note items and 4 MiB of note text before formatting. The document collection is still resident; overflow is explicit, not silent note deletion.

## MH14 — Required recent action outcomes

**Current — October 5, 2026 · Restrictiveness: Medium.** Decision preparation follows result references from the latest action/control result, current and paused plans and the existing 32-step agency history. The same actor-scoped retrieval, correction/forgetting, conversation deduplication and request-local cache apply. Missing records disclose incomplete coverage; mandatory context overflow refuses preparation instead of truncating facts. No new retention duration or history-size cap is introduced.

**Reason / tradeoff:** Recent results must survive optional relevance failure without a second narrative store or full-history scan. Exact action facts increase mandatory prompt bytes; 33 cold references were exercised locally, not population-qualified. Existing consolidation and explicit forgetting still apply. [Canonical contract](../memory-architecture.md#2-semantic-levels-and-triggers) · [Evidence](../verification/cognition-context.md#october-5--unified-experience-and-unprescribed-choices). Broader history/preparation capacity remains C17/C18 and CR12.

The creator memory editor accepts up to 32,768 characters per personal summary (previously 20,000), reusing the native action-record byte ceiling as a sufficient character allowance. This preserves round-trip editing of a maximally sized native result; the existing 1 MiB editor HTTP envelope remains enforced. It does not increase native action-record or model-context budgets.

## EC-L01 — Existing authored capacity

**Proposed DG23 consumer · Restrictiveness: finite existing capacity, unresolved ordinary-context tradeoff.** [The feature](../projects/experience-shaped-characters-feature-spec.md) reuses accepted self-understanding: 1–10 files, at most 500 words and 8,000 UTF-8 bytes per file under current path/text accounting. Protected documents remain exact during reflection. The complete accepted state still accompanies ordinary semantic decisions; [CG09](cognition.md#cg09) owns the roughly 80-kB maximum and combined required-context overflow. No separate outlook inventory, file per lesson or larger quota is selected. Overflow preserves prior accepted state, without truncation or automatic paid repair. Owner: EC01–EC04/CR07 and CG09.

## EC-L02 — No numerical personality progression

**Proposed · Restrictiveness: intentionally descriptive.** No experience-point pool, trait count beyond existing authored capacity, conversion threshold, growth rate or forced-choice rule is introduced. Starting trait descriptions remain unchanged by automatic reflection; a specific current outlook can qualify them in existing mutable self-understanding. Real method learning and proficiency remain AE/DG14. A learned preference cannot enroll an appraisal process or write its policy; [FL06](feelings.md#fl06), D65 and ACT09 retain that boundary. Owner: ACT/EC02 and ND04.

## EC-L03 — Existing work admission and evidence limits

**Proposed reuse; baseline source inspected on main 0a3ab79b, October 6.** No new reflection interval, inference allowance or automatic retry. Existing maintenance uses one active job, interactive priority, a minimum 60 real seconds between a person's maintenance starts and at most one admitted reflection attempt per person per game day in the inspected scheduler. Current body and controller eligibility remain world-owned. Reflection carries at most 100,000 serialized UTF-8 bytes including instructions; [FL07–FL08](feelings.md#fl07) retain eight appraisal changes, 48 evidence sources and the first 24 active appraisals. That first-page limit does not erase omitted feelings or prove complete relevance. Missing context defers or rejects the proposal; it does not authorize invented support. [Inspected execution](https://github.com/Macrofold/OpenLegend/blob/0a3ab79b7a698a7f1941dc23722f89220d1ba425/apps/server/src/cognition-maintenance.ts). Owner: CR/EC04, existing AI spend and feeling limits. Historical cadence entries above retain their labels.

## EC-L04 — No new lifetime forgetting or physical-retention promise

**Finite supported attention pools implemented; aggregate lifetime capacity remains unqualified.** The [world profile](../worlds/base/attention.md#recent-history-and-lasting-memory) owns recent and lasting allowances, remembered impressions and actual source-closure expiry. Its recent baseline remains six game hours preferred age, 8 MiB and 131,072 changes per actor; pressure may shorten explicit optional coverage. Hot-tail eviction alone changes residency, not permission or forgetting. Required support and independently admitted capabilities/obligations retain their own growth.

The selected [frame representation](../projects/attention-and-scenes-runtime-design.md#3-compact-evidence-from-the-first-write) and [background reclamation](../projects/attention-and-scenes-runtime-design.md#52-one-derived-resident-reference-index) are design targets, not delivered replacements or larger quotas. Charge each actor's complete logical support separately from physical sharing, checkpoints, captures and unreclaimed bytes. Captured copies do not extend optional access; expiry promises neither a summary nor a paid call. These limits do not establish bounded ten-year storage across the other families in MH06 or complete broader EC06 rewriting/dream design. Historical LA016 is not evidence of delivered thirty-day fading. [PS04-A](../maintainers/product-scalability.md#ps04-a--core-attention-and-recording)/CR06/EC06 and D14/D59 retain implementation and qualification.

## EC-L05 — Complete meaning within bounded transformations

**Proposed · Restrictiveness: preserve meaning before accepting output.** Reuse existing source preparation, publication and supported output envelopes. Current consolidation preparation is 128 sources / 512 KiB per repository batch; grouping must not lose relevant chronology, uncertainty, distinct consequential incidents or protected commitments merely to fit it. No weekly full-life reread is added. A larger required episode needs the existing admitted continuation or an explicit deferred result. Repeating an interpretation never manufactures independent historical support. Owner: CR06/EC03/EC06; [MH04](#mh04) remains the distinct general retrieval bound.

SPK's [structured source preservation](#ssp-m02--structured-experience-is-the-semantic-source) is a selected prerequisite/consumer correction, not delivery of DG23's subjective reinterpretation, dream transformation or integrated character-quality acceptance.

## EC-L06 — Dependency closure and private ownership

**Proposed inherited requirement · Restrictiveness: complete affected evidence, growing work remains exposed.** All interpretations remain actor-owned and source-sensitive; human private text is not creator-visible by default. No new private growth log, hidden trait evidence or external memory authority. Current correction/forgetting may conservatively clear all affected nonprotected self-understanding, notes and appraisals rather than prove selective retention. [MH07](#mh07)/C21 retain uncapped affected-dependency work; a small output is no proof of bounded invalidation. Old jobs, saves and dream material cannot restore forgotten detail. Owner: CR/ACT privacy, EC03 and DG25.

## EC-L07 — Optional dreams and reviewable human suggestions

**Proposed optional consumers · Restrictiveness: no additional paid cadence.** Current dream eligibility is two continuous game hours in the configured sleep state, under episode deduplication and ordinary budget. The selected imaginative extension is separate from current faithful daily consolidation. No dream inventory, exclusive progress, compulsory nightly publication or missed-work backlog is introduced. A human suggestion publishes only the explicitly reviewed narrative scope, within that scope's existing limits; rejection leaves it unpublished. Owner: EC05/CR09 and human authoring/knowledge privacy.

## EC-L08 — Presentation and full-cost qualification

**Proposed · Restrictiveness: concise existing surfaces.** No growth panel, permanent change badge, automatic confession or extra notification count is required. Use existing permitted self-understanding, subject notes and short thought presentation; the current 1–3 thoughts, twenty-word presentation and latest-100 thought history remain their separate owners. A callback must concern actual supported activity. Bounded pages do not bound lifetime search, active context size, all history or queued work. EC04/CE05/CR12 qualify delayed voluntary conduct and total cost before optional expansion; numerical targets await the developmental baseline, not this documentation task.

## MH15 — Delayed lexical preparation

**Installed under BK12 verification — November 2, 2026; operating qualification pending · Restrictiveness: Safe.** One owned worker prepares at most 128 sources and approximately 512 KiB of source text per transaction; an already admitted oversized source runs alone. Canonical sources and admitted pending keys commit together. The existing ordered writer joins exact source revisions before publication. Queue accounting follows actual inserted/replaced/removed keys, rather than overcounting superseded revisions. The 65,536-key / 8 MiB metadata targets and actor-derived-data ceiling pause optional admission under pressure, never synchronously drain work before gameplay acknowledgment. Canonical evidence remains available independently.

Ordinary commit notifications share one wake scheduled one real second from the first notification; later notifications do not postpone it. Optional preparation yields to waiting player commands/reads or an outstanding background world save, preserving pending evidence and scheduling the same single wake again. The busy check runs before journal catch-up and again after writer admission; an already admitted batch remains atomic. A search requiring uncovered information cancels the delay and requests its actor's bounded batch; requested actors rotate fairly with ordinary oldest work. Subscribers recheck after relevant committed progress rather than awaiting a world-wide drain. Close and restore cancel the owned timer; saturation still catches up before acknowledgement. Continuous player activity can postpone optional catch-up, so the one-second wake is not a maximum indexing delay. This scheduling change is correctness-qualified for combined testing; its complete-game performance effect is unmeasured.

Indexed optional context search checks reconciled durable generation and actor-scoped pending-key coverage inside its actual SQL snapshot. If uncovered, it releases that view before waiting for preparation, then opens a fresh view and repeats under the same original five-second preparation deadline. A ready search performs no preliminary coverage query. Enqueuing another source invalidates a coverage claim even when earlier catch-up occurred within the same world revision. An uncovered caller-owned snapshot fails explicitly instead of retaining the snapshot while waiting for its own writer. Exact-source/history/place reads remain immediately usable. Ordinary cognition treats unavailable optional discovery as missing coverage and retains its already measured required context; it does not interpret an unfinished index as no relevant memory. Multi-cue lexical reads remain inside the same snapshot, row/body and preparation-time limits; warm-search evidence does not qualify cold readiness or sustained world load. A failed/stopped worker leaves durable work for restart or explicit readiness; no paid retry is introduced.

**Implemented — October 31; Restrictiveness: Safe.** [DE06](../maintainers/cognition-redesign.md#de06--useful-lifetime-continuation-and-preparation) scopes readiness and relevant catch-up to the requesting actor, with fair bounded batches on the existing worker. Caller cancellation and earlier deadlines shorten the original five-second wait; other actors' pending work no longer prevents a ready actor's read. Batch/backlog bounds, global pressure accounting and exact current-source/privacy checks stay unchanged. No new retained-memory cap or incomplete-search success is introduced.

Ordinary notifications share one wake one real second from the first notification; later notifications do not postpone it. Background preparation yields in bounded slices through the fair writer; an admitted batch remains atomic. A search may request bounded preparation outside mutation. Close and restore cancel the timer. Continuous player activity can postpone optional preparation, so the wake is not a maximum indexing delay.

Indexed optional search checks generation/head/coverage inside its actual snapshot. If merely queued, it releases that view before waiting under the original five-second deadline. Deliberately skipped or evicted lexical coverage leaves an actor-scoped omission marker; an empty queue cannot hide it. Such a search reports unavailable while canonical sources remain, without an automatic reconstruction loop. Pending source changes cannot use older indexed coverage. Exact lookup and bounded literal/history/place reads remain usable through canonical decoding. A stopped worker leaves admitted keys for restart; no paid retry is introduced.

**Reason/tradeoff:** Keep optional preparation out of physical advancement and source saving. Overload can make optional indexed recall unavailable, preserving honest coverage and required evidence. These engineering bounds do not qualify sustained speed or population capacity. [Worker](../../apps/server/src/lexical-projection.ts) · [Memory owner](../../apps/server/src/memory-repository.ts) · [BK12/BK16](../maintainers/production-data.md#database-work-reduction).

## MH16 — Busy routine witnesses

**Tested, not retained — October 16, 2026 · Restrictiveness: Medium.** The tested base-world rule omitted a low-importance, low-urgency external bystander's routine work start or result from the memory of a simulation-controlled character currently working at gathering, preparation or crafting. Routine result kinds are gathering and preparation; routine starts name one of those three working families. Both importance and urgency must be known numbers below 6, and the event must not be marked significant. The actor, directly involved recipients, human-controlled witnesses, speech, private evidence, active watching/coaching, important/urgent events and unknown kinds retain their existing paths. A completed crafted item has current importance 6 and therefore remains noticed.

**Reason/tradeoff:** Repeated routine work can create separate saved accounts for many nearby people. This experiments with a smaller incidental chronology rather than deleting exact accepted memories or inventing a later summary. Current sight, bodily state, work, item conservation and the actor's own outcomes stay exact. Missed occurrences cannot later be recalled as personal evidence. The world policy owns what merits noticing; the engine only invokes it for already eligible external bystanders. There is no distance-based simulation or population cap. Revisit the families and threshold with measured memory reduction and actual gameplay before treating them as settled tuning. [Rejected world-policy trial](../worlds/base/attention.md#busy-worker-attention-experiment--not-retained) · [Implementation and checks](../verification/performance/overhaul-compromises.md).

**MH16 retention decision:** The controlled trial omits 768 of 2,012 personal observations while retaining 51 own results, but does not reduce counted physical/status/sight work. The complete observation fails at 0.432× with unequal work and different contention. No sufficient complete-game benefit justifies losing incidental recollection. The runtime policy and unused hook were removed; this entry records the rejected trial, not current behavior. See the linked report for retained original failures.

## MH17 — Limit on subjects an NPC tracks for ordinary cues

**Installed in Base — November 20, 2026 · Restrictiveness: Medium.** An actor using the `npc` controller can follow at most one subject in detail solely because of an ordinary cue, such as a nearby animal moving. Discovery can also select a subject whose current description has yet to be presented, including a familiar subject that has changed. Urgency, direct involvement, deliberate focus and current work use their existing priority and capacity rules. Player-controlled characters use the usual attention capacity. Broad sight and loss, speech, warnings about danger to oneself and all required personal accounts keep their existing rules.

**Reason and tradeoff:** Incidental witnesses need broad awareness while most passing movement does not require a fine-grained personal record. Applying the choice at attention selection avoids later detailed acquisition, history capture and writing. The NPC can retain fewer intermediate movements and perform fewer optional danger checks involving subjects outside its detailed attention. The measured comparison used ten human NPCs. The installed base-world rule checks the controller regardless of species. This change adds no global cap on sight, NPC population, animals, or important evidence. [World behavior](../worlds/base/attention.md#how-many-incidental-subjects-an-npc-tracks) · [Measured decision](../benchmarks/native-runtime-foundations/2026/2026-11-20-perception-cost-experiments.md#bystander-attention-result)
