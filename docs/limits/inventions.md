# Invention and generated content: limits and constraints

[Feature contract](../../archive/07-technical-architecture/declarations-and-evolution.md) · [Implementation work](../maintainers/inventions-and-world-evolution.md) · [Tracking rules](README.md) · [Change backlog](../maintainers/limits-audit.md)

Values describe the stated baseline, not approved future targets. **Reported** means the merged implementation report (2026-09-26, `c133000` / `a90d411`); **Historical** means the original audit and needs code recheck. Ratings describe restrictiveness, not correctness or measured capacity. New rationale is an engineering assessment unless an authored decision is explicitly identified.

LA092–LA118 below were source-checked on October 6, 2026. **Current** identifies the named implementation path, not newly executed acceptance; the character-context builder, finite workshop and reviewed owner session have different envelopes. Source-specific limits must not be treated as universal invention or world-size limits. Historical audit recommendations remain labeled below; no tuning or admission rule was changed by this review.

## LA092

**Current — source checked 2026-10-06 · Restrictiveness: Safe.**

The finite invention continuation path permits eight linked authoring follow-ups. Applying an exact saved ready proposal is exempt because it adds no authoring turn or provider call and grants no additional allowance.

**Reason / tradeoff:** Keep an explicit recursion stop so generated authoring work cannot repeatedly invoke itself without end.

[Continuation admission](../../apps/server/src/ai-director.ts).

Original recommendation: **Review**.

## LA098

**Current — source checked 2026-10-06 · Restrictiveness: Safe.**

Known-invention search prepares missing recipe embeddings in chunks of at most 8 definitions. The first request also includes the query when its embedding is not yet available, so that request can contain 9 texts. This batches indexing; it is not a limit on the number of learned recipes searched.

**Reason / tradeoff:** Keep manageable indexing batches; this does not need to limit how many inventions can eventually be searched.

[Search and embedding orchestration](../../apps/server/src/invention-search.ts).

Original recommendation: **Keep**.

## LA099

**Current — source checked 2026-10-06 · Restrictiveness: Safe.**

Known-invention reuse returns at most 5 suggestions. Exact learned recipe ID/name matches are placed first and do not require a semantic score of 0.25; remaining semantic matches must meet that threshold. The final five-result cap applies to the combined list, so even exact textual matches can exceed the displayed set.

**Reason / tradeoff:** Keep the small suggestion set provisionally, but report whether relevant reusable inventions are being missed.

[Scoped reuse ranking](../../apps/server/src/invention-search.ts).

Original recommendation: **Keep**.

## LA100

**Current — source checked 2026-10-06 · Restrictiveness: Very safe.**

The actor-context builder ranks the entire observed known-recipe collection by request words and supplies at most 24 recipe summaries, with later collection entries first on equal scores. The 24-summary limit is not a stored-recipe ceiling or proof of meaning-based retrieval. Reviewed owner-context and paged recipe tools have separate limits below.

**Reason / tradeoff:** Search all recipes known to the character and select relevant examples within the model's actual input allowance.

[Actor-context selection](../../apps/server/src/context.ts).

Original recommendation: **Replace**.

## LA101

**Current — source checked 2026-10-06 · Restrictiveness: Very safe.**

The stored actor-context path requests at most 12 relevant memories and includes the last 12 observer-permitted recent events before further byte reduction. This is the context used by the finite direct invention route, not a global limit on remembered events or the reviewed owner session.

**Reason / tradeoff:** Include the memories and events needed to understand the invention request rather than assuming twelve of each is sufficient.

[Stored actor-context assembly](../../apps/server/src/context.ts).

Original recommendation: **Replace**.

## LA103

**Current — source checked 2026-10-06 · Restrictiveness: Very safe.**

The actor-context builder excerpts actor/nearby/material display names to 40 Unicode code points, recipe names to 64, recipe descriptions to 120 and memory/event prose to 220, adding an ellipsis within those limits. Exact item/material identities and physical fields are retained; these excerpts do not shorten the canonical names or history records. Material labels may be omitted later under LA104.

**Reason / tradeoff:** Preserve complete meaning when it fits, and shorten only optional text when the whole request actually needs reduction.

[Actor-context excerpts](../../apps/server/src/context.ts) · [Material projection](../../apps/server/src/invention-context.ts).

Original recommendation: **Replace**.

## LA104

**Current — source checked 2026-10-06 · Restrictiveness: Very safe.**

The actor-context builder has a 100,000-byte serialized-JSON ceiling. It first reduces recipe summaries to 8, recent events to 4 and memories to 4, then recipes to 1, nearby entities to 0, recent events to 1 and memories to 1; material display names are omitted last. Exact inventory/material identities remain, and irreducible overflow throws before that context is used. The direct generation caller subsequently adds selected-family and prior-proposal/base metadata: this builder ceiling is not a complete outbound provider-request byte guarantee.

**Reason / tradeoff:** Replace fixed deletion order with situation-specific selection, and explicitly fail if required facts cannot fit without changing their meaning.

[Reduction and refusal](../../apps/server/src/context.ts) · [Direct generation assembly](../../apps/server/src/invention-service.ts).

Original recommendation: **Replace**.

## LA105

**Current — source checked 2026-10-06 · Restrictiveness: Very safe.**

Autonomous character invention context loads the 3 latest invention-job records for that actor and the current world timeline, including candidate, feedback and continuation identity. A matching world/actor/timeline/order index is available, and only the returned rows are hydrated. This bounds the history response, not retention or all database work.

**Reason / tradeoff:** Choose relevant previous invention attempts and feedback rather than always limiting the history to three records.

[Autonomous invention context](../../apps/server/src/actor-invention.ts).

Original recommendation: **Replace**.

## LA106

**Current — source checked 2026-10-06 · Restrictiveness: Safe.**

The autonomous-invention response permits a purpose of at most 1,000 characters and a complete candidate JSON string of at most 12,000. Finite workshop replies and the actor recipe-validation tool also cap candidate JSON strings at 12,000. These string guards are distinct from the reviewed owner submission's 24,000-byte normalized candidate limit under CTX03 and from LA111's native field limits.

**Reason / tradeoff:** Align authoring and model-response limits so the complete supported invention can pass through every validation stage.

[Autonomous response](../../apps/server/src/actor-invention.ts) · [Workshop reply](../../apps/server/src/invention-workshop.ts) · [Recipe tool](../../apps/server/src/invention-tools.ts).

Original recommendation: **Expand**.

## LA107

**Current — source checked 2026-10-06 · Restrictiveness: Safe.**

The direct supported-technique generation stage requests at most 1,800 output tokens after selecting an installed family. This does not set the limit for an autonomous full-cognition response, the multi-turn workshop or an external owner harness.

**Reason / tradeoff:** Expand output room when supported invention descriptions need it, while reserving the additional cost before the call.

[Direct generation request](../../apps/server/src/invention-service.ts).

Original recommendation: **Expand**.

## LA108

**Removed — source checked 2026-10-06 · Restrictiveness: — (removed).**

**Former limit, still removed:** The sixty-four-recipe admission ceiling is absent from current native admission. Valid distinct candidates may extend the recipe collection; exact duplicate content reuses its existing recipe and request receipts prevent repeated effects. LA100 limits supplied examples, not total stored inventions.

**Reason / tradeoff:** Removed the sixty-four-recipe admission ceiling. Recipe validity, identity, material provenance, permissions and duplicate-request handling remain.

[Native declaration admission](../../packages/domain/src/declarations.ts).

Original recommendation: **Completed removals**.

## LA109

**Current — source checked 2026-10-06 · Restrictiveness: Very safe.**

The four original base-world ranged weapon/ammunition/gathering-tool families retain 2–6 ingredient roles, 1–8 units per role and at most 20 units total, plus their required-role/material checks. This is authored family policy, not the engine-wide recipe envelope: cordage requires one fixed-quantity fiber role, while woven containers use two roles and derived quantities under their own contracts.

**Reason / tradeoff:** Allow richer recipes when the supported crafting mechanics can execute them correctly, keeping material accounting and balance rules explicit.

[Original family policy](../../packages/domain/src/worlds/base/recipe-families.ts) · [Cordage](../../packages/domain/src/worlds/base/cordage-family.ts) · [Containers](../../packages/domain/src/worlds/base/camp-container-family.ts).

Original recommendation: **Expand**.

## LA110

**Removed — source checked 2026-10-06 · Restrictiveness: — (removed).**

**Former limit, still removed:** There is no six-property output ceiling. Current candidates cannot directly declare output properties/components at all: only the output name and description are submitted, and the selected trusted family compiles supported native properties. Removing a numeric cap did not authorize arbitrary property or effect injection.

**Reason / tradeoff:** Removed the six-output-property ceiling from both native invention validation and the model response format. Supported property names and material provenance remain required.

[Strict candidate and native compiler](../../packages/domain/src/invention-families.ts).

Original recommendation: **Completed removals**.

## LA111

**Current — source checked 2026-10-06 · Restrictiveness: Safe.**

Current native recipe and output names are bounded to 80 and descriptions to 700; these limits appear in both the selected-family generation schema and native validation. Native string-length checks count UTF-16 code units, unlike LA103’s display excerpts. Stored recipe/output descriptions retain the admitted text rather than those shorter context excerpts.

**Reason / tradeoff:** Expand meaningful descriptions where necessary and keep the same limits in model instructions, response validation and stored records.

[Generated schemas and native field validation](../../packages/domain/src/invention-families.ts).

Original recommendation: **Expand**.

## LA112

**Current — source checked 2026-10-06 · Restrictiveness: Safe.**

The four original base-world ranged weapon/ammunition/gathering-tool families retain an integer crafting-time parameter of 48–480 game seconds. Cordage and woven-container times are instead fixed or derived by their authored family rules; 48–480 is not a universal engine or invention-time law.

**Reason / tradeoff:** Review the crafting-time range as a balance rule rather than removing it as though it only protects performance.

[Original family parameters](../../packages/domain/src/worlds/base/recipe-families.ts) · [Cordage](../../packages/domain/src/worlds/base/cordage-family.ts) · [Containers](../../packages/domain/src/worlds/base/camp-container-family.ts).

Original recommendation: **Review**.

## LA113

**Current — source checked 2026-10-06 · Restrictiveness: Safe.**

The installed base-world swing ranged weapon family retains damage 10–20 health points, range 3–7 metres and base accuracy 0.6–0.9. Runtime target eligibility, ammunition expenditure and accuracy modifiers remain with the native consumer; these are authored parameter bounds, not a claim of general projectile physics.

**Reason / tradeoff:** Review these weapon values as authored game balance while retaining validation of the mechanics the engine can execute.

[World-owned ranged weapon schema](../../packages/domain/src/worlds/base/recipe-families.ts).

Original recommendation: **Review**.

## LA114

**Current — source checked 2026-10-22 · Restrictiveness: Safe.**

The installed base-world flex ranged weapon family retains damage 16–28 health points, range 4–30 metres and base accuracy 0.6–0.9. Its body material must also be rigid. These are authored recipe parameters, not a general limit on other worlds or proof that every target is supported.

**Reason / tradeoff:** The owner expanded the previous 10-metre ceiling on October 22 so bows can reach beyond ordinary prey avoidance. Longer shots also strengthen armed encounters; finite flight, visibility, cover, ammunition and current admission remain strict. These values remain authored game balance rather than a general engine limit.

[World-owned ranged weapon schema and rigidity check](../../packages/domain/src/worlds/base/recipe-families.ts).

Original recommendation: **Review**.

## LA115

**Current — source checked 2026-10-06 · Restrictiveness: Safe.**

The base-world arrow family retains a damage bonus of 0–5 health points; the gathering-tool family retains an integer maximum batch yield of 2–4 units. Actual gathering is capped by remaining supply and uses the best compatible carried tool without stacking; the recipe parameter is not a guarantee of producing that quantity.

**Reason / tradeoff:** Change these values only as an intentional ammunition or gathering balance decision.

[World-owned ammunition/tool schemas](../../packages/domain/src/worlds/base/recipe-families.ts).

Original recommendation: **Review**.

## LA116

**Current — source checked 2026-10-06 · Restrictiveness: Safe.**

The private domain feedback event uses the first 700 UTF-16 code units of the message. The command receipt retains the original message as its identity digest; this is not a universal truncation of invention-job history or validation findings. Paused worlds leave feedback in request history rather than emitting that event.

**Reason / tradeoff:** Preserve enough feedback to explain why the invention failed, and make fuller failure details available separately if the display stays short.

[Private feedback and receipt](../../packages/domain/src/invention-feedback.ts).

Original recommendation: **Expand**.

## LA117

**Current — source checked 2026-10-06 · Restrictiveness: Safe.**

The current native invention-policy record permits a nonempty audit reason of at most 500 characters and an editor identifier of at most 100. The application establishes the principal; satisfying these length checks does not grant editing permission.

**Reason / tradeoff:** Keep policy-change records bounded while ensuring the reason and responsible editor remain understandable.

[Policy validation and change owner](../../packages/domain/src/invention-policy.ts).

Original recommendation: **Keep**.

## LA118

**Current — source checked 2026-10-06 · Restrictiveness: Medium.**

The bundled world installs eight trusted recipe families: swing ranged weapon, flex ranged weapon, arrow, gathering tool, woven container, cordage, shield and fishing-line tool. The former ranged weapon/ammunition/tool-only description is superseded by the container, cordage, shield and river-tool deliveries under RF01. Candidate data selects one exact installed family and its declared fields; it cannot introduce executable code, new host effects or arbitrary manufactured-material reuse. Another world’s installed manifest determines its supported family set.

**Reason / tradeoff:** Keep the boundary between proposed data and executable mechanics; add new invention families through validated engine support.

[Installed base-world selection](../../packages/domain/src/worlds/base/world.ts) · [Trusted family registry](../../packages/domain/src/worlds/base/recipe-families.ts) · [RF01](#rf01--world-owned-recipe-families).

Original recommendation: **Keep**.

## Reviewed authoring and remaining usage

The installed-condition removal consumer uses these existing candidate/session/record envelopes. Its additional complete retained-detail allowance and page size are owned by [CE01-B](creator-edits.md#ce01-b--complete-review-and-growing-work); approval is never a truncated graph result or top-K selection. Finite status-removal completeness does not widen the general graph/context bounds or close their qualification gaps.

**Current — September 2026 integration.** The finite recipe loop retains four model rounds, eight tool calls, 48,000 context bytes and 20,000 bytes per tool result. Owner sessions retain 64 drafts, 256 revisions per draft, 512 review plans, 2,048 edit receipts, 256 turns and a seven-day authorization lifetime; old records are not deleted on expiry. Four active/admitting turns and 32 short queued session operations bound local concurrency. These existing foundation guards bound work and retained operational growth; richer long-lived projects require INV-21 qualification before expansion. Paging does not grant additional work or money.

The default owner session cap is $5 and may be lowered; the finite workshop root defaults to $5 and is configurable from $0–$10, under the existing per-character monthly ceiling. Attributable Run reservations use remaining session exposure. Shared Worker capacity is separately owner-managed; the earlier all-inclusive compute allocation is removed by the owner’s decision. Players see abstract remaining usage, with no dollars, provider terms or invention-count estimates. See [runtime ownership](../world-agent-runtime.md#1-product-decisions), [budget accounting](../invention-budgets.md), and WW09/WW11 in [write delivery](../maintainers/world-agent-writes.md).

The relationship reader bounds 50,000 nodes / 200,000 edges, 1,024 examined entries and 50 public results per page; traces retain 100 visited nodes, depth 12 and 16 pages with explicit unfinished frontiers. These are synchronous safety ceilings, not measured population capacity. Current PostgreSQL memory inspection pages ten records through canonical cold storage, removing the obsolete 1,000-record hot-world cutoff. INV-15 and WW15 own expansion; current limits remain until evidence justifies it.

## World Agent context proposal

**Implemented finite foundation. Both the original no-question sample and the final compact question-enabled control met the complete-request targets; earlier misses remain recorded as historical evidence. Broader complexity/variance remains unqualified.** [Design](../projects/completed/world-agent-context-tech-design.md) and [WW17–WW23](../maintainers/world-agent-writes.md#context-and-invention-loop-design) own context work. Existing runtime/session/recipe guards remain controlling. These entries are defaults and qualification targets, not gameplay laws. WW18/WW23 recorded the finite measurement and revision; broader limits work belongs to the existing release and complexity owners rather than another duplicate implementation task.

### CTX01 — Context size and measured efficiency

**Qualification targets · Restrictiveness: Safe for the simple reference journey; unqualified for complex work.** Target at most 12,000 compact-JSON-equivalent bytes for the complete initial simple-recipe request, including tools/instructions, and 25,000 bytes for each subsequent request in that journey. Target at most three model generations to saved review plus explanation when no correction/clarification is needed. These are diagnostic acceptance targets, not truncation or turn limits. The old capture's initial/final sizes were 21,514/71,948 bytes; it failed to save and is not a successful matched baseline. Measure provider tokens/quality and complete matched journeys separately. The final explicit-invention sample measured 11,973 / 14,442 bytes, two model generations and one valid save; the same-model/medium matched earlier recipe stage measured 13,710 / 15,270 / 17,665 bytes plus a separate discovery Run. The earlier question-enabled control missed the initial target at 13,873 / 15,585 / 17,947 bytes. The final compact question-enabled control measures 11,967 / 14,600 bytes, two generations and one successful save, including the 1,514-byte native question descriptor. Schema-derived field/range guidance and removed duplication preserve required mechanics and strict validation. [Final question evidence](../verification/invention-questions.md#final-acceptance--september-29) records the successful matched run and intervening repair failure. This supports the tested path, not a size guarantee for every invention; [evidence](../verification/world-agent-context.md#final-local-qualification) retains scope and limitations.

**Reason / tradeoff:** A readable goal, selected mechanics/materials and typed submission should fit below the broad catalogue/history. Preserve units, consequences and uncertainty if a target is missed. Complex policy/investigation may exceed these targets under current resource admission; record why. No invention-count estimate or player-visible token budget is introduced.

### CTX02 — Preparation and disclosure work

**Current · Restrictiveness: Safe for measured finite fixtures; broader qualification remains open.** Packets bound observed material and accumulated reference records to 64; candidate extraction bounds nodes to 64 and examined dependency operations to 256. Existing search/page limits still apply. Each admitted turn, including a planned recipe stage, permits 32 new tool calls in total. Exact committed write replay and authenticated operation-result lookup remain available after this quota. Generated prompt text has a 64,000-byte ceiling. Required oversize packets fail before dispatch; oversized candidate analysis is retained as incomplete and cannot produce a review. There is no general resumable analysis executor in this version.

**Whole-request qualification remains open.** [Preparation](../../apps/server/src/world-authoring-analysis.ts) runs owning native validation before bounded candidate extraction; [status-policy impact](../../apps/server/src/world-authoring-kinds.ts) enumerates every world entity and effect instance and retains the affected episode tuples before hashing them. Cold policy/definition fingerprints also process whole catalogues; immutable source identities permit later reuse, not free cold setup. The 64/256 graph bounds therefore do not cap total CPU, temporary memory or server blocking. [WW11](../maintainers/world-agent-writes.md#remaining-implementation-and-qualification) owns measured cold/warm submission, review and approval cost while preserving exact impact and freshness.

**Reason / tradeoff:** Tiny output does not bound scans, graph construction or hydration. These provisional bounds cover selected candidate references with explicit overflow. Current whole-graph paths retain their larger construction ceilings; this design does not make them incremental automatically. WW18 supplies the delivered finite projection; WW15/PF retain broader index work. No global cap on world definitions, relevant knowledge or eventual investigation completeness is proposed.

### CTX03 — Retention, deduplication and cache scope

**Current · Restrictiveness: Safe.** Use request-scoped live-fact reuse and versioned immutable schema/description fragments. No new cross-session live-state cache or time-to-live initially. Match grants/audience, generation, dependency and projection versions. Derived packet versions remain while an active turn/unresolved operation needs them; at most one new packet per tool response under the existing admitted tool-work ceiling. The server enforces the aggregate tool ceiling across reads and writes; native quota/replay evidence is recorded in [context verification](../verification/world-agent-context.md). Never discard unresolved operations, exact approvals, selected candidate or required constraints to hit a byte target. Existing record/session caps apply to invalid drafts and receipts; capacity refusal preserves records. Session payloads are bounded at 128 KiB; tool arguments at 28,000 bytes and 64 JSON-container levels before recursive parsing (native status predicates still have their tighter domain limit); normalized candidates retain the existing 24,000-byte bound. One submission accepts at most 16 source-quoted annotations, with at most 64 retained requirements. These storage/transport guards reject oversize work without deleting prior records.

**Reason / tradeoff:** Observed duplication is largely within requests and schema reads. Global caching or lossy administrative memory adds privacy/invalidation risk before demonstrated need. Audit history stays with its current owner; no unlimited retention promise or automatic deletion policy. Harness compaction and provider-cache billing are not assumed.

### CTX04 — Tool profiles and templates

**Current qualified application profiles · Restrictiveness: Medium per run, not a global capability limit.** The recipe profile uses four named find/inspect/submit/capability-request operations; its complete guide is preloaded. Capability requests keep another supported kind reachable without broadening the active grant. Open-ended discovery has four tools; other kinds have five, or seven when entity/activity reads are required. Broader profiles remain reachable within grants through qualified session transitions. No-file runs expose no filesystem tools; legitimate file tasks retain appropriate affordances. YAML is readable generated context, not executable mutation syntax.

**Reason / tradeoff:** Smaller catalogues reduce irrelevant choices but require retained continuity when changing profiles. No dynamic grant expansion is assumed. A tested codec may omit irrelevant representation branches, never required effects or checks. Selected profiles are not a universal investigation ceiling. The intermediate five-tool profile is superseded by four: omit the redundant guide tool while retaining typed profile changes.

### CTX05 — Reasoning effort and paid work

**Implemented with actual provider-wire medium capture · Restrictiveness: Medium.** World Agent uses medium effort with strict forwarding and no silent fallback. Keep configured model/BYOK and existing session/monthly/Run admission, timeouts and output ceilings. This replaces authoring's former xhigh selection, not generic full cognition. New remote profiles/sessions preserve funding identity and reconcile prior exposure.

**Reason / tradeoff:** The owner requested medium. Lower effort may affect latency/cost and difficult-task quality; measure separately from context changes. Do not invent a lower output cap without evidence, increase spending automatically or treat continuation as a new allowance. Existing uncertainty and no-paid-retry rules remain binding.

### CTX06 — Initial graph, validation and pipeline scope

**Implemented finite scope · Restrictiveness: Medium; unsupported guarantees remain blocked.** Reuse existing relationship reader/index limits and aggregate CTX02 work accounting for candidate reference extraction; a nested graph call does not receive a fresh slice allowance. CTX02 separately identifies native validation, effect-impact enumeration and cold hashing outside that counter. Required overflow retains pending coverage and a continuation or explicit unsupported blocker. Complete finite-family admission is distinct from broader interaction coverage, which remains unevaluated unless a named analyzer establishes it. Only resolved exact edges enter the index; missing required endpoints remain findings.

Retained requirements, check plans, findings and readiness inherit existing authoring record/session/byte bounds and CTX03 retention rules; native quota/overflow evidence is recorded separately from live qualification. Large evidence stays referenced through bounded authorized readers, not copied into every draft/prompt. Do not add unbounded graph generations, hydration fan-out or a second history. A bounded native slice may refuse unsupported long analysis; it cannot keep a transaction/paid harness open or silently pass truncated checks.

**Reason / tradeoff:** The owner requested a real initial foundation for every critical invention stage, including dependencies. This adds native records and shared projections while keeping simple model inputs small. A candidate graph is derived, never independent write authority. Separate readiness and truthful existing/no-new-asset presentation can serve current families without compulsory paid art. Full interaction solvers, graphical editing and general job scheduling remain with their existing INV/PF owners. WW18/WW19/WW22/WW23 own supported-path delivery, measurement and explicit refusal/continuation; revisit these restrictions when a real supported family requires wider analysis.

## Structured invention question proposal

**Implemented safeguards; bounded native, browser and live acceptance complete.** [Feature spec](../projects/completed/invention-questions-feature-spec.md), [technical design](../projects/completed/invention-questions-tech-design.md) and [WW24–WW30](../maintainers/world-agent-writes.md#structured-invention-questions) own design/delivery. [Native and live evidence](../verification/invention-questions.md) qualifies bounded recipe and policy journeys, not general model quality or large-world capacity. These application safeguards do not restrict what an authored world can express. Existing authorization, context, record/session and spending limits remain controlling; these entries do not create fresh allowances.

### QST01 — Question and answer envelopes

**Current defaults · Restrictiveness: Medium.** One active question bundle per conversation; 1–3 questions per bundle, with 2–5 choices when choices are offered. A custom-only question may have zero options if the qualified adapter permits it. Prefer one question. Bound the normalized bundle to 16 KiB and accepted answer to 8 KiB UTF-8 including their envelope; validate the full source question payload under a 64 KiB raw parsing ceiling before retaining only the normalized original fields/digest. Existing 128 KiB operational-record bounds still apply; refusal preserves earlier records. Custom text replaces selections for that question in v1. No optional/unanswered entries, nested conditional forms, attachments or executable/rich widgets.

**Reason / tradeoff:** A small group avoids an overwhelming interview and bounds parsing/rendering/persistence. Accepting arbitrary native objects or silently dropping choices would change meaning. Reject unsupported/oversize bundles explicitly and stop their Run; never truncate a required choice. Native malformed/oversize and real recipe/policy event checks qualify these initial defaults; they are not token-efficiency measurements. Expand only when a supported real journey needs more; broader questionnaires are outside this feature.

### QST02 — Event work and retained growth

**Current defaults · Restrictiveness: Medium.** Read at most 100 Run events per page and four pages per reconciliation pass, with a 256 KiB response-body ceiling checked before JSON hydration. Persist progress and continue later under existing scheduling; a page cutoff is not proof of no question. Refuse an oversized response or unrecoverable cursor gap explicitly rather than skip events or resubmit paid work. Use the provider's chronological Run cursor; never scan every session or world to discover a question.

Retain at most one accepted bundle for each originating Run/turn. Duplicate events reuse it; changed payload under the same identity conflicts. After capture, fence and stop that Run rather than accumulate further bundles. Follow-up questions belong to deliberately continued turns under the existing 256-turn session ceiling. Each answer correction consumes a retained human turn under the same ceiling, including save-only corrections, and supersedes older unadmitted continuation. Thus retained bundles/answers/corrections have bounded growth without a separate arbitrary total interview cap. No automatic paid question loop or automatic deletion of old history. Existing session-wide discovery/retention remains under INV-21.7; this feature does not establish an unlimited archival guarantee.

**Reason / tradeoff:** A bounded visible card alone would not bound event downloads, object allocation, polling or stored history. These values may refuse large unrelated provider events. Actual event envelopes, pagination beyond four pages and interrupted reads have been qualified; each pass persists its cursor and later resumes without a new generation. No new global cache, cross-session hydration or general event bus. WW26/WW30 own measurement and explicit overflow/recovery behavior; unchanged broader retention gaps stay with WW11/INV-21.7.

### QST03 — Human waiting and continuation

**Current lifecycle · Restrictiveness: Medium.** No live paid Run is retained for human waiting after capture-and-stop completes. Existing cancellation/deadline/reconciliation bounds govern stopping, and uncertain exposure remains reserved. Do not add a human-answer countdown or auto-answer; current session authorization lifetime governs whether an old question remains actionable. No application executor slot or lock is held merely for an open question once its Run terminates. Shared Worker capacity is not shut down by this conversation.

Saving an answer is allowed while allowance or previous-work reconciliation blocks continuation. Only an explicit operation made when admission is ready may continue; a blocked send retains the answer but does not queue later paid work. Reconnect, restart, status reads and funding changes never resume it automatically. Fresh execution uses the original funding session and current scoped provider context.

**Reason / tradeoff:** Current Macrofold waiting keeps execution/deadline/Worker occupancy and is not a qualified suspension contract. End-and-readmit may add startup/context cost, but avoids indefinite human waits and stale native question state. Native same-run answer/suspension is deferred until actual identity, cost and restart behavior are qualified; it is not an initial release requirement. The existing no-paid-retry and uncertain-accounting rules are unchanged.

### QST04 — Initial audience and native support

**Current rollout boundary · Restrictiveness: Medium.** First release uses the current authorized owner World Agent conversation and a specifically qualified OpenCode adapter. Other profiles/harnesses retain existing ordinary-text behavior and permissions; enable structured questions only when the complete capture/UI/answer/continuation path is ready. No new permission to author, broaden tool grants, approve Apply, raise allowance or consume inventory follows from answering. A selected option grants only the design intent it actually describes.

**Reason / tradeoff:** Harness question schemas/defaults and answer APIs differ, and native availability alone does not establish safe application handling. Keep provider-specific normalization with the adapter while shared scoped records/UI support more harnesses later. This is not a new restriction on world mechanics or a substitute for player/multiplayer authorization design. Preserve separate complex-invention, NPC-clarification and module/conjuring roadmap work.

## RF01 — World-owned recipe families

**Delivered NP03 expansion · Restrictiveness: Very safe.** [NP03](../maintainers/parallel-batch-02-foundations-and-usability.md#np03--craft-with-an-invented-material) replaces the former family-wide native-input restriction with explicit role policy, preserving native-only inputs except for positively certified generated binding consumed by woven containers. The cordage producer takes native prepared fiber only, consumes two items and emits one item/unit in 60 game seconds, sharing existing [authored preparation rules](../worlds/base/items.md#cordage-manufacture-and-reuse). Different names confer no strength or yield difference. A final container issues no reusable-material certificate. This supports one producer-to-consumer edge, excluding fractional/multiple-unit conversions, arbitrary recursion, live replacement and automatic recipe knowledge. Positive structural/resource/interface/exact-dependency proof replaces inherited-tag eligibility; another trusted producer/consumer contract and qualified conservation/lifecycle behavior are required for expansion. The October 3 native/supplied, service, browser and PostgreSQL [evidence](../verification/camp-life.md#np03--manufactured-material-reuse-october-3-2026) passes. The later [PG01 live player journey](../verification/camp-life.md#live-player-journey--october-4-2026), recorded at `8b11815c`, adds actual model-generated cord and pouch recipes, consumption of the exact crafted cord, ordinary browser use and PostgreSQL reopen. That coached player path does not qualify voluntary NPC invention/material choice, the deployed owner harness, large catalogues or general composition; the earlier no-live-generation statement applies to the original NP03 run, not all current evidence. No overall family or stored-invention count ceiling is added.

**PW02 foundation; broader integration qualification remains tracked · Restrictiveness: Very safe.** [PW02](../maintainers/parallel-batch-01-playable-week.md#pw02--world-owned-invention-families-and-one-admission-path) replaced the common contract's fixed family switches with installed trusted family descriptors. Its four original generated families, the later woven-container family, NP03’s cordage family, AV02’s shield family and AV05’s fishing-line tool family use that same interface. These describe supported capabilities, not prewritten finished recipes or permission for generated code or arbitrary physics. No separate global family-count ceiling is added; selected-family schemas and installed metadata must avoid preparing every family for each request. Complete discovery at larger catalogue sizes remains subject to INV/EWF qualification.

The strict RecipeCandidate envelope carries a family ID/version, role inputs and family parameters; installed records carry trusted compiled native output plus exact family and typed dependency support. Existing engine callers move together with current-format validation, without an older-envelope reader. Editable fields and read-only facts share the family owner across model and browser. Existing authoring budgets and finite operation semantics remain; input origin/interface eligibility, roles and wording are world-authored. Unknown family/version or unsupported parameters are refused explicitly. General invented-input composition remains INV-3.6/3.7. Existing request, record and spending limits remain. AV02 adds a finite contact-defense consumer of native body material and positively certified binding. Its world-authored starting method uses the same compiler without granting inventory or attributing an invention to a character; [shield tuning and scope](../worlds/base/shield-defense.md) and [SD01](base-world.md#sd01--finite-chosen-shield-defense) own the restrictions. Broader recursive composition and live generated-shield quality remain unqualified. The four earlier families derive output tags from the non-food/non-fuel input union; woven containers and cordage emit their own fixed safe properties. Candidates cannot choose components or issue certificates. Discovery retains observed native definitions for parameter references even when they are ineligible ingredients; role validation still refuses their use as material. Manufactured definitions require positive consumer proof before listing. The complete item-handling policy is pinned conservatively; changing even an unused policy field refuses restoration of a dependent recipe. Producer mechanical pins exclude mutable attribution, knowledge and timestamps; ordinary discovery does not disclose their private graph.

**Reason / tradeoff:** Remove a repeated engine edit requirement for each family while retaining positive proof that an admitted object has real semantics. This deliberately does not pretend arbitrary material/effect composition is solved. Historical PW02 implementation base: inherited planning commit `8005f7c7`; its native four-family admission, repeated receipt, craft/use and exact current-state restore probes passed. Later container and NP03 evidence is linked above; whole request-cost measurements and broader integrated acceptance remain tracked under PW02. [Design](../projects/parallel-batch-01-playable-week-tech-design.md#pw02--family-definitions-not-engine-recipe-switches).

CF02 consumes admitted ranged weapon speed, range, ammunition and injury through the shared straight-flight owner for permitted living opponents. Base accuracy now means release steadiness; actual contact accounts for movement/cover instead of the old extra fleeing factor. [World definitions](../worlds/base/ranged-counterplay.md) retain tuning, and [Batch 06](../maintainers/parallel-batch-06-rivals-and-contested-ground.md) owns the new consumer qualification. No generated trajectory code, arbitrary effect or broader invented-input contract is admitted.

## WS01 — World Agent stream delivery

**Implemented; bounded native/browser evidence, deployed acceptance blocked · Restrictiveness: Safe.** [PW05](../maintainers/parallel-batch-01-playable-week.md#pw05--streamed-world-agent-replies) adds incremental owner-session delivery with these application-side guards:

- Bound an upstream SSE event frame before hydration at 256 KiB; process network batches in 64 KiB decode slices. Paged replay keeps a 256 KiB response plus 1 KiB envelope allowance and shrinks the same-cursor page from 100 down to 1 on explicit size overflow, retaining four successful pages per pass; retain the existing question/event replay windows and question payload limits. Oversize or unrecoverable event gaps stop that delivery path explicitly, without silently skipping questions or submitting a replacement Run.
- Keep one sanitized progress record per turn, with explicit discovery/reply Run transitions and private per-run cursor/redaction carry in the existing integration owner; at most 64 KiB of UTF-8 preview text and the existing 128 KiB whole-record ceiling including metadata. At the text boundary stop extending the preview, record omitted bytes/incompleteness and continue required question/final-result reconciliation. Do not call the preview complete or erase earlier retained text. The independently validated final result keeps the existing 48,000-character guard and oversized-result notice. Whole-record UTF-8/escaped-JSON overflow first removes optional preview, then applies that notice to oversized completed prose while preserving the terminal code/job ID, required question and separately committed effects. Required data that still cannot fit is rejected explicitly; it is never silently truncated.
- Coalesce durable progress snapshots at most once per 250 ms per active turn, with immediate terminal/question handling. This bounds write amplification, not provider generation or question delivery. Reuse existing active-turn admission; measure writes and payload bytes because repeatedly rewriting growing snapshots still costs work.
- Order every serialized turn write, including saved answers and cancellation, with a turn revision; this adds one bounded prior-record read per write. New Run/stage progress checks current permission/expiry again after the delayed turn read. Handoff checks again inside its writer, and each new provider dispatch adds two bounded owner-record reads after pending-journal/provisioning waits. Refused pre-HTTP work retains a rejected journal and releases only its exact reservation; accepted/ambiguous work retains recovery. The owner snapshot waits for its current committed operation and reads bounded draft/review change summaries plus allowance exposure so text-only delivery need not refresh the full workspace. Planned reply-stage intent remains private until its accepted receipt matches the expected Worker/worktree/session; a wrong or unknown target stays fenced without automatic cancellation, disclosure or settlement. Recovery settles a validated original terminal Run before progress delivery can refuse access, releasing only its matching lane without admitting replacement work.
- Keep at most one replaceable unsent progress snapshot per subscriber, within the existing 128 KiB record envelope. If the transport cannot accept it within the existing write timeout, detach and require an authorized fresh snapshot. No token-by-token backlog or second event archive. Use existing server connection admission and cleanup rather than an unbounded subscription map.
- Preserve the current 256-turn authoring-session ceiling, bounded authoring records and authorization lifetime. A progress record is associated with one retained turn; expiry does not delete history. Current client history can represent all admitted turns; expanding server retention requires changing client history windowing together.

**Reason / tradeoff:** First-token delivery should not create unbounded parsing, database writes or browser queues. Preview truncation is disclosed and cannot substitute for the complete result or required question history. These initial values are operational safeguards, not measured optima. The local delivery target and browser workload are in the [verification plan](../projects/parallel-batch-01-playable-week-tech-design.md#verification-plan); measure provider startup separately. Upstream replay/rotation is its native Run contract, not a new inference permission. Existing WW07/WW11 and INV-21 release/retention gaps remain open.

## IR01 — Ordinary invention browser recovery

**Process-memory recovery implemented December 7, 2026; broader IO02/IO07 qualification remains open · Restrictiveness: Safe.** Create retains at most one unconfirmed ordinary invention per native private character/world/save scope in process memory. It retains the original text, candidate JSON, continuation and identities independently of the editable draft, without a browser-storage prerequisite. Remount/reconnect keeps that request; full reload or tab/process exit loses it and reads current authorized history without replay. Existing UI limits of 12,000 characters for the proposal and 2,000 for the intent, and HTTP/native/provider/spending limits, remain unchanged.

Invention submission acknowledgements, exact original-result reads and history reads each have a 15-second browser timeout. Timeout means unconfirmed, not cancelled or safe to replace. Pending-only automatic receipt reads use the original identity and [IO-L01's backoff](persistence.md#io-l01--gameplay-io-isolation); only an unknown original result permits deliberate Resubmit. History has one active client read, polling after completion at 2 seconds for an active returned request or 15 seconds otherwise, and stops when hidden or disconnected. Older paging supersedes an in-flight head read. The existing server history page remains 50 rows; pages deliberately opened by the user accumulate without a new independent total cap. Large retained-history rendering remains part of INV-21's mature-retention qualification.

**Reason / tradeoff:** Retaining the original separately prevents uncertain paid admission from becoming a new invention when the player edits a draft. Removing serialized recovery records also removes their former 131,072-code-unit parse envelope and the shared helper's 8,192-code-unit envelope; neither was an HTTP or native input limit. Single-read ownership prevents stale history and a hung Older button. One unresolved request in this page is the recovery boundary, not an account-wide work queue. Optional unsent invention-draft storage remains until IO02's separate draft conversion; explicit server-saved drafts, duplicate admission, durable paid-attempt records, accounting and privacy remain unchanged. [Contract](../world-agent-runtime.md#ordinary-invention-request-recovery) · [Client](../../apps/client/src/ui/inventions.tsx) · [Earlier recovery evidence](../verification/player-experience-overhaul.md) · [IO02/IO07](../maintainers/production-data.md#gameplay-io-isolation).
