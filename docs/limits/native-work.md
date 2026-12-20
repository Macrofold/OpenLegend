# Native work and invalidation: limits and constraints

[Feature contract](../projects/completed/dependency-invalidation-feature-spec.md) · [Implementation work](../maintainers/dependency-invalidation.md) · [Tracking rules](README.md) · [Change backlog](../maintainers/limits-audit.md)

Values describe the stated baseline, not approved future targets. **Reported** means the merged implementation report (2026-09-26, `c133000` / `a90d411`); **Historical** means the original audit and needs code recheck. Ratings describe restrictiveness, not correctness or measured capacity. New rationale is an engineering assessment unless an authored decision is explicitly identified.

Implementation starting points: [work-budget.ts](../../packages/domain/src/work-budget.ts), [host-work.ts](../../apps/server/src/host-work.ts), [native-work.ts](../../packages/domain/src/native-work.ts).

## LA168

**Removed during spatial/cadence integration · Restrictiveness: — (superseded).**

The mandatory one-game-second integration step is removed. The host still wakes at 50 ms, while mechanics integrate boundary-limited elapsed prefixes and rendering uses device cadence. [NW12](#nw12) records the finite replacement bounds; [simulation time](../simulation-time.md) owns semantics.

## LA169

**Current — source inspected 2026-10-17 · Restrictiveness: Safe.**

[NW12](#nw12) owns the separate I/O-yield and coherent-publication targets, the earlier return for waiting ordinary operations and the indivisible-work exceptions. These are cooperative scheduling targets, not a command-latency ceiling.

The HTTP host returns after one such batch and retains remaining debt. One cancellable immediate wake continues runnable debt without waiting for the next 50-millisecond idle timer. Direct service calls may drain an offered interval. This avoids indefinitely delaying new elapsed-time admission and background thought opportunities while an earlier catch-up call runs; it does not discard owed time or guarantee 50-millisecond input latency.

**Reason / tradeoff:** Let network handling and other ready work run without exposing an unfinished world transition, replacing its writer or replenishing its work allowance. The authoritative mutation queue remains owned until the transition finishes; yielding does not itself admit another world mutation.

[Implementation](../../apps/server/src/world-service.ts) · [Detailed bounds](#nw10).

Original recommendation: **Keep**.

## LA170

**Current — source inspected 2026-10-06 · Restrictiveness: Medium.**

A gap strictly longer than 2 real seconds between the 50-millisecond timer callbacks is classified as possible host suspension. The service excludes the entire reported gap from elapsed play and discards pending simulated-time debt. Callbacks still update the gap measurement while an asynchronous tick is busy; a slow tick alone is not this signal.

**Reason / tradeoff:** Avoid applying unattended hunger, movement or other elapsed effects after a suspended host resumes. Missing callbacks are a heuristic, not proof that the host slept: a long indivisible event-loop operation can also cause a gap. Preserve that distinction when diagnosing lost simulation time; do not describe this as a measured suspension detector.

[Timer classification](../../apps/server/src/http.ts) · [Clock/debt handling](../../apps/server/src/world-service.ts).

Original recommendation: **Review**.

## NW01

**Reported · Restrictiveness: Medium.**

The whole server process shares the **WB02 world ceilings for retained work allocations** across its world instances: live/queued allocations, estimated retained bytes and subscriptions. Host admission sums active work and installed interfaces, retaining the larger old/new allocation during a pending commit and releasing it on rollback or close. It does not aggregate every world’s per-call candidate visits, predicate checks, input/output bytes or elapsed CPU time. There is no distributed coordinator. [Host accounting](../../apps/server/src/host-work.ts)

**Reason / tradeoff:** Contain the admitted retained work of one process without allowing a pending commit to borrow another world’s capacity. This is neither a complete process-heap bound nor a process-wide CPU or supported-population guarantee.

## NW02

**Reported · Restrictiveness: Medium.**

Limits are hardcoded, versioned constants, without deployment configuration.

**Reason / tradeoff:** Version saved deterministic work contracts; operator overrides have not been qualified.

## NW03

**Reported · Restrictiveness: Medium.**

Retained-work accounting estimates selected records from **JSON string length × 3**, with **256 bytes** added for each resource reservation and **1,024 bytes** for each status definition’s episode estimate. JavaScript string length is not a UTF-8 byte count or measured heap size. The group’s actual UTF-8 output accounting is separate.

**Reason / tradeoff:** Estimate admitted work without expensive heap tracing; estimates can undercount or overcount actual memory. Unmetered world data, derived caches, database state and temporary allocations are not made bounded by these constants. [Reservations](../../packages/domain/src/resource-claims.ts) · [Status/interface estimates](../../packages/domain/src/native-work.ts).

## NW04

**Reported · Restrictiveness: Medium.**

Installation estimates multiply interface subscriptions/work by **every independently placed world entity**, potentially rejecting configurations before their actual workload reaches the ceiling.

**Reason / tradeoff:** Static upper bounds avoid missing possible subscribers; placed-entity multiplication can substantially overestimate actual use.

## NW05

**Reported · Restrictiveness: Medium.**

Each active status-effect episode permits **1,024 accounting charges per recurrence interval of at least one simulated second**, with its admitted test/effect demand scaled by that burst. Renewal begins at the current simulation time rather than banking missed intervals. This is an operational work allowance, not a one-hertz server clock or a prescription to evaluate every status 1,024 times. [Native accounting](../../packages/domain/src/native-work.ts) · [Interval renewal](../../packages/domain/src/work-budget.ts)

**Reason / tradeoff:** Bound repeated native condition evaluation during elapsed simulation time. Captured episode accounting completes before health-rate lifecycle cleanup; an ended episode cannot recreate its live work root. Passive interfaces and installed body-policy predicates/service lookups join aggregate admission. Each of the three new survival rules costs installation work even when its damage is inactive. [Matched cost evidence](../verification/world-configured-survival.md#matched-flock-cost) distinguishes static bounds from measured throughput.

## NW06

**Reported · Restrictiveness: Medium.**

Child work must retain its parent’s actor, definition and work family; it cannot declare independent recurrence.

**Reason / tradeoff:** Prevent children escaping parent accounting; independent recurrence needs its own admitted root.

## NW07

**Reported · Restrictiveness: Medium.**

Recurring work cannot renew its interval while children remain pending and **cannot accumulate unused catch-up credit**.

**Reason / tradeoff:** Avoid overlapping recurrence and unbounded catch-up bursts; missed credit is not accumulated.

## NW08

**Reported · Restrictiveness: Medium.**

Saved top-level work currently recognizes status effects, feeling records/processes and the selected consensual coaching family. Coaching validates its exact active pair, participant life, definition pin and work identity through its own native owner. Adding another durable process family requires code integration.

**Reason / tradeoff:** Only integrated process owners have durable resume/recovery contracts.

## NW09

**Reported · Restrictiveness: Medium.**

Required-work budget failure can **pause the entire world** rather than defer just that process.

**Reason / tradeoff:** Do not silently lose required effects; safe local backpressure needs explicit progress semantics.

## QU13

**Reported · Restrictiveness: Safe.**

Two audience-specific caches each retain **32 scopes**.

**Reason / tradeoff:** Bound audience-specific projection cache memory; eviction causes recomputation.

## QU14

**Reported · Restrictiveness: Safe.**

Change tracking retains **4,096 distinct scopes** before falling back to broader invalidation; draft-history lookup stops after **1,024 links** and falls back to full comparison. These affect performance, not result completeness.

**Reason / tradeoff:** Bound bookkeeping; broad invalidation/full comparison preserves completeness at higher cost.

## WB01

**Reported · Restrictiveness: Medium.**

Per-call/group native work accumulates across all private yields. Output admission changed from 16,000,000 to 64,000,000 actual UTF-8 bytes to retain complete witness output. The current dense first-exposure workload still exceeds it; this is a [measured capacity failure](../verification/attention-and-memory-core.md#continued-normal-clock-qualification--october-28-2026), not a supported population. Other counters are unchanged.

**Reason / tradeoff:** Versioned conservative admission bounds; no claim that these values establish supported population. Overruns refuse admission or pause required work.

[Implementation starting point](../../packages/domain/src/work-budget.ts).

| Counter            |    Ceiling |
| ------------------ | ---------: |
| Candidate visits   |  2,000,000 |
| Predicate checks   |  4,000,000 |
| Input bytes        | 64,000,000 |
| Output bytes       | 64,000,000 |
| Effects            |    100,000 |
| Resource claims    |    100,000 |
| Subscriptions      |    100,000 |
| Live allocations   |     65,536 |
| Queued allocations |     65,536 |
| Retained bytes     | 64,000,000 |
| Nested work depth  |         32 |

## WB02

**Reported · Restrictiveness: Medium.**

Aggregate retained allocations

**Reason / tradeoff:** Versioned conservative admission bounds; no claim that these values establish supported population. Overruns refuse admission or pause required work.

[Implementation starting point](../../packages/domain/src/work-budget.ts).

| Scope                  |   Live | Queued | Retained bytes | Subscriptions |
| ---------------------- | -----: | -----: | -------------: | ------------: |
| Actor                  |  2,048 |  4,096 |      4,000,000 |         8,192 |
| Definition/work family | 32,768 | 32,768 |     32,000,000 |        65,536 |
| World                  | 65,536 | 65,536 |     64,000,000 |       100,000 |

## PB12

**Reported · Restrictiveness: Safe.**

Dependency authority-scope string: **512 characters maximum**.

**Reason / tradeoff:** Bound serialized request/record fields and validation work; exact length is a chosen envelope, not a population limit.

[Implementation starting point](../../packages/protocol/src/index.ts).

## NW10

**Changed · Restrictiveness: Too liberal for the full release-speed gate.**

Exposure membership reuses correctly invalidated derived inputs. Native actor/ambient/exposure phases yield private progress; the server yields to I/O after roughly 8 ms between checkpoints while retaining the same writer and work meter. Individual operations and finalization remain indivisible. Group output is 64 MB measured as UTF-8; the prior 16 MB allowance rejected the release-sized first crowd exposure.

**Reason / tradeoff:** Preserve witnesses, order and atomic publication. No audience truncation or meter replenishment. A valid 100-person/50-animal/500-added-object first exposure emitted 65,903 events; later steps improved but the first step remains expensive. All physical state still resides in one process. [Evidence](../verification/immediate-gameplay-limits.md#immediate-gameplay-limits); [remaining C18](../maintainers/limits-audit.md#c18).

## NW11

**Changed · Restrictiveness: Safe.**

Pending world mutations: 256; pending operations per SQL read/write lane: 512; pending age: five seconds. Executing work is never cancelled. HTTP simultaneous handlers and projection queue depth: four times player capacity (default 400). Aggregate retained request bodies: 16 MiB, plus existing per-request limits. Publication starts at most once per 50 ms window, sends immediately after idle, and yields between viewers after roughly 8 ms. Overloaded disconnect cleanup retries after one second, bounded by admitted transports. Rejection is explicit `busy`/503 with Retry-After.

**Reason / tradeoff:** Bound queued closures and body memory while preserving atomic writes and durable receipts. Age/depth are overload protection, not an execution deadline. Optional publication retries may refresh later; uncertain mutations are not automatically replayed. [Owner](../performance/scheduling.md#bounded-admission).

## NW12

**Current · Restrictiveness: Safe.**

A native advance accepts at most one game day, at most 4,096 intervals and at most 4,096 motion slices per call. A publication interval contains at most 32 motion slices; the server can share compatible intervals within that call limit and return earlier at a coherent boundary for its host budget or waiting operations. These are ceilings, not a latency guarantee. The bundled-world idle horizon is 60 game seconds; routine vision has a three-game-second sampling bound without future visibility prediction, and sight motion is limited to four metres or one quarter of a potentially interacting observer’s smaller positive non-hearing sense radius, using conservative reachable envelopes. Linear opposing/coupled non-health status and reservoir drain rates integrate as net flow; conserved replenishment against a drain and other serial-clamp cases retain a one-second fallback. Simultaneous body-health rates use raw proportional conversion and one lifecycle reconciliation; any active body-health rate requires immediate integration. A flyer follows at most 64 laps of its route inside one slice; if those laps take under one game second in total it holds after them rather than bounding the slice. An unavailable landing under one game second away, and any landing on a route whose whole lap takes under one game second, waits for the selected sensing cadence. Sight/contact crossing prediction looks ahead the larger of the slice and 60 game seconds, clears its memo of uncertain-outcome runs at 16,384 entries and treats intervals shorter than 10⁻⁹ game seconds as tangency. A strict threshold departure advances at least 0.000001 game seconds, or longer when the value is so large that a smaller step would not change it (about twice the value's floating-point rounding step divided by its rate); this numerical guard is not a biological tick or a cure for a stuck boundary.

**Application scheduling, updated 2026-10-17:** Private native work yields to I/O after at least 8 milliseconds between checkpoints. The service targets 32 milliseconds of batch wall time before requesting a coherent return, replacing the previous 8-millisecond publication target. Zero-time prepared-route boundaries permit a return for waiting operations; an uncontended batch continues to its next physical boundary instead of restarting the whole cohort for each ready route. An ordinary command, AI result or read waiting to enter the mutation queue requests the next coherent boundary immediately, including when it is still waiting for a background save. The current draft remains private and the mutation queue stays owned during I/O yields. Durability requests and computed-route publication use the simulation-progress path and do not trigger that early return. A native iterator call, finalization or save preparation can overrun these targets; neither is a maximum command delay.

The Source and pool-backed hosts share their [8 ms/32 ms scheduling targets](../../apps/server/src/native-advance-budget.ts). The pooled host checks for waiting foreground work at the I/O opportunity and sends a publication request bound to the currently preparing candidate. The elapsed cursor completes its current coherent endpoint and uses the ordinary rate, receiving, recording and acceptance path; the core reads no wall clock. Cancellation remains a separate rollback request. Idle or late publication requests cannot shorten another candidate. Save capture, acknowledgement and routine maintenance do not count as foreground pressure, and this classification changes no queue ordering. Explicit duration calls retain their caller-selected interval limit.

**Reason / tradeoff:** Bound work and sampled-perception error using finite native families. Private motion deadlines can reuse predictions and avoid repeated publication; body-only slices leave captured rates pending until a shared boundary, command or publication. The larger uncontended publication target reduces repeated draft preparation and finalization, at the cost of later visibility and queue admission for simulation-progress tasks; numerical grouping and stored details can differ. I/O yielding remains separate from admitting another world mutation. The 32-slice ceiling bounds an offline caller that supplies no earlier stop request. The 64-lap cap bounds a degenerate route; the one-second landing threshold stops a refused landing's shrinking gap from stalling the world while still landing exactly when the spot is free on arrival; the memo cap bounds retained crossing work. Dense qualification, sampled crossing onset/end and the remaining deadline matrix stay in PF13.11/PF13.16 ([evidence](../verification/regional-time-and-navigation.md)). Main's contributions, reservation expiries and appraisal deadlines use their existing owners and budgets. [Base time policy](../worlds/base/time.md), [boundary catalogue](../maintainers/simulation-boundaries.md), [RP06](../maintainers/revisitable-policies.md#rp06--elapsed-time-fidelity-and-integration-limits).

## NW13

**Current — native-action integration source review, 2026-09-26 · Restrictiveness: Safe.**

Private visual acquisition batches flush after 128 records; contact acquisition cooperatively yields every 64 candidates. These are construction/yield sizes, not evidence or actor quotas. Finalization still seals owned records through the shared domain owner, and a single indivisible operation may exceed the host's yield target.

**Reason / tradeoff:** Reduce repeated allocation and permit I/O between coherent pieces of native work without discarding evidence. [Events](../../packages/domain/src/events.ts), [contacts](../../packages/domain/src/contact-acquisition.ts); broader incremental perception remains [EPR](../maintainers/events-perception-and-reactions.md).

## NW14

**Current — Rust intake reviewed December 19, 2026 · Restrictiveness: Safe.**

In the [September 28 intake](../projects/completed/perception-reaction-intake.md), cognition and maintenance selected up to 64 ready actors before asynchronous schedule reads.

That director ordered work by priority and wait time and inspected candidates until one was admitted. Ineligible or incomplete spatial queries could not occupy the batch. Roster refresh compared identity tokens and reran visibility queries only for changed personal exposures, position or item definitions.

The [Rust scheduler](../../native/game-server/src/npc/schedule.rs) uses [the same 64-entry limit](../../apps/server/src/thought-trigger.ts) for dirty entries checked **per pass**, including nonmembers. Named wakes and roster enrollment share the limit. While both have work, reserve one position for the roster and return unused positions to named wakes. It ranks residents and inspects one winner. Producer urgency of **7** or a wait of **10 real seconds** gives top priority. Longest wait wins within each tier, then enrollment order. That limit bounds neither the ranking scan nor total CPU. A [due personal review](../technical/goals-and-intentions/cognition.md#give-the-npc-a-chance-to-choose) comes after urgent or aged work and before ordinary work. [Shared concurrency](cognition.md#la231) is separate. [CTR08](../projects/combat-and-threat-responses-tech-design.md#drain-ready-work-without-polling) tracks the scheduling experiment. A stale winner gives a ready peer one turn. Repeated contested mismatches restart its wait. Waiting for persistence preserves both urgency and age. Advancing a page resets age and consumes only the covered urgency.

**Reason / tradeoff:** Bound simultaneous preparation without losing wakeups or starving later eligible actors. The urgency threshold matches critical condition notices. Aging keeps a stream of urgent work from starving ordinary characters. Both are ordering hints only: they add no concurrency or spending. [PF03](../maintainers/performance.md) retains broader scheduling qualification.

## NW15

**Current — integrated PW08 implementation; crossing-lifetime correction October 17, 2026 · Restrictiveness: Too liberal for unqualified dense worlds.**

Certain sight/contact pairs have no independent count cap. Spatial candidate selection and existing work admission constrain construction; each live pair has exactly two reverse memberships. Shared mechanical rebuilds separately prune expired, missing or ineligible pairs and retain only pairs whose remaining original interval passes the [complete dependency contract](../simulation-time.md#native-interval-contract). Invalidation visits deduplicated incident keys. The uncertain-outcome memo retains NW12's 16,384-entry clear-and-recompute bound and is cleared at every shared rebuild. Each native call owns a fresh prediction cache, reused only within that call; later calls, immutable forks and loaded worlds rebuild from current poses. Commands and publications no longer inherit copied prediction maps/sets. None is saved authority. This changes reuse lifetime, not the prediction horizon or sampling bound.

**Reason / tradeoff:** Avoid repeated exact calculation within a call without discarding sightings or imposing a population cap. Reusing predictions with an older time origin across calls changed exact observation times and identities after loading; the [October 17 correction](../verification/performance/overhaul-simulation-implementation.md#crossing-predictions-now-belong-to-one-native-call--october-17-2026) removes that scheduling dependence. Rebuilding between calls can add preparation cost; its complete-caller cost remains separate qualification. Memory within a call still grows with relevant live pairs, and reconciliation still scans live pairs; this is not complete local simulation or a capacity guarantee. Unknown geometry/definition identity takes a full clear. [Implementation](../../packages/domain/src/motion-boundaries.ts), [PW08 evidence owner](../verification/perception-reaction-intake.md), [remaining C18](../maintainers/limits-audit.md#c18).

## NW16

**Current — integrated NP02 implementation · Restrictiveness: Safe bookkeeping; Too liberal retained growth for unqualified dense worlds.**

Independent sensory bookkeeping retains at most **4,096 combined source/observer scopes** before clearing the incomplete set and requesting a complete rebuild. This reuses QU14's ceiling; it does not cap world changes, witnesses or stored observations. Unknown draft internals, whole-table/record replacement, map/sense-policy changes, restored worlds and mismatched continuation ownership also rebuild. Incomplete or overflowed deferred writes additionally reconstruct contact starting positions with an authoritative root-table walk; this recovery cost grows with the population. Private source bins retain one copied entry per participating physical root; there is no independent count cap. Observer bins and counted dimensions grow with that population. Existing work admission still applies; bins only select candidates.

Preparation yields every **64 entries** during source rebuilding/updating, observer preparation and changed-neighborhood selection. Root-table enumeration, individual queries/audits and finalization remain indivisible, so the existing host yield intent is not a latency ceiling. The draft audit visits created draft records; observer scalar requirements refresh each phase. Default source/observer cells are **28 metres**, matching the existing candidate grid; contact cells are **one metre** with exact body-derived query extents. Queries choose occupied-cell traversal for large ranges, preserve canonical source order and still apply exact sense/disclosure rules. These dimensions affect preparation cost, not sensing distance or fidelity.

**Reason / tradeoff:** Bound invalidation bookkeeping and avoid recreating distant unchanged inputs while preserving complete observations. A single privately owned index transfers only after successful finalization, avoiding per-publication full copies; querying ancestors or abandoning a speculative continuation instead costs a cold rebuild. No mutable draft proxy is retained. The one-metre contact grid avoids populating an extent-sized grid anew each phase, while exact overlap remains authoritative. [Matched evidence](../verification/perception-reaction-intake.md#np02-sensory-preparation--october-3-2026) shows constant warm captures/comparisons at 60 across 100–5,000 distant objects, the 4,096-scope overflow peak and complete fallback outcomes. Small-scene overhead, full observer/source fan-out and growing native participant/publication work remain [C18](../maintainers/limits-audit.md#c18) / [EPR02](../maintainers/events-perception-and-reactions.md#epr02--eliminate-redundant-full-world-sensory-scans); this is no supported-population or resident-memory guarantee.

[Implementation](../../packages/domain/src/encounter-cache.ts), [coverage owner](../../packages/domain/src/draft.ts), [phase notices](../../packages/domain/src/dependencies.ts).

## NW17 — Anchored continuous native values

**Current — October 24, 2026 · Restrictiveness: Safe for eligible independent rates; ordered/coupled families remain eager.**

Eligible non-health continuous rates retain one earned-time scalar, current episode bindings and an entity/attribute lookup. There is no segment list, replay limit or periodic 64-segment compaction. A current value is its stored anchor plus the admitted same-sign rates multiplied by earned duration, clamped to the installed limits. Work charges remain with the existing invocation owner at integration. Explicit setters, changed/removed rates, ordinary command drafts and unsupported integration settle their required values first. Current validation checks anchors, exact definitions, threshold safety, work ownership and the complete current value; no old-format reader is provided.

A single episode may own several independent meters or several same-sign rates on a meter, within the existing admitted operation bound. Foreign numeric coupling, competing episode ownership of a meter, health, periodic changes, conserved transfers and incompatible ordered clamps use the existing eager/net-flow owner. No eligibility is inferred from an attribute name. Read cost follows the admitted operations, not the number of former time subdivisions. Elapsed evaluation does not increment a meter revision; explicit writes retain invalidation. Consumers of a continuously changing value include its earned-time input. Last-bit arithmetic differences are permitted for linear meters; event ordering, permissions, resources, effects, accounting and RNG remain strict.

**Reason / tradeoff:** remove replay and compaction without a second writable meter store. The former 64-segment bound is removed, rather than enlarged. Storage separates the small elapsed header from unchanged binding/subject records; older immutable snapshots keep their own values. [A15 design and qualification](../projects/performance-overhaul/animal-execution-tasks.md#a15--anchored-continuous-meters) and [PF09](../maintainers/performance.md#pf09-animal-execution-continuation) own evidence and remaining capacity acceptance. Earlier replay measurements remain historical comparisons, not the current algorithm.

## NW18 — Derived spatial and read reuse

**Current — October 24, 2026 · Restrictiveness: Safe.**

Per prepared geometry, sight retains at most **4,096 endpoint-region pairs**,
**64 shape references per uncertain region**, and **8,192 exact ray answers**.
Endpoint cells are **2 m × 0.125 m × 2 m**; they affect reuse, not accuracy.
Regional preparation stops after finding **65 opaque shapes**, then uses the
existing exact indexed ray instead of scanning/copying the whole neighborhood.
Identical rays within a preparation batch share one calculation.
Walking reuse retains **256 surface/body groups × 32 exact collinear corridors** and **8,192 exact segment answers** per prepared geometry. Existing corridor proofs finish locally before worker dispatch.
Range-entry reuse retains **128 observers × 512 spatial-cell deadlines** per index.
Eviction recomputes; geometry replacement invalidates dependent proofs.

Private perception preparation visits eight candidates per observer turn and yields
after at most 128 visits. Sight and static walking share batches of at most 128 unresolved physical queries. The
world service uses at most two geometry workers, each limited to 128 MiB V8 old space,
with no request backlog. Fewer than 32 queries run locally; 64 or more can split
between workers. A five-real-second worker timeout retires both workers and
falls back to exact local calculation; the unchanged failed map does not restart
workers. These are operational bounds, not observation quotas or latency promises.
A busy pool uses the existing exact local calculation instead of adding a queue. Navigation idle preparation uses the existing six-profile mesh bound.

The repository retains eight recent-job query limits and 128 actor/month/ceiling
usage reads. Writes invalidate them; cached display data grants no spending or
execution authority. Existing per-scope player-view retention remains unchanged.

**Reason / tradeoff:** Remove repeated preparation while bounding retained derived
data and worker concurrency. Cold rebuilds, worker startup/transport, large exact
queries and dense legitimate interactions remain costs. No world snapshot,
character knowledge, movement authority or saved cache schema is duplicated.
[Implementation and evidence](../verification/performance/2026-10/animal-reductions.md).

## NW19 — Animal execution bounds

**Installed; capacity remains open in PF09 — 2026-10-24 · Restrictiveness: Safe for execution bounds; fidelity choices separate.**

[PF09.A01–A21](../maintainers/performance.md#pf09-animal-execution-continuation) and the [implementation packets](../projects/performance-overhaul/animal-execution-tasks.md) own the current continuation. Reuse NW12/NW18 native/geometry budgets, the existing approximately 8 ms I/O opportunities and 32 ms coherent-publication target. Several internal intervals may share one edit; commands waiting at a complete boundary return sooner. These are operational scheduling targets, not increased action duration, omitted elapsed time or a hard latency guarantee. Deadline tables and compact frames retain current participants/dependencies only; no history chain or unbounded worker backlog is introduced. Each owned edit retains at most **65,536 scalar semantic-change notices** for independent consumer cursors. Unknown writers or overflow restore the existing full audit; this bounds derived memory, not gameplay events or population.

Main selects the installed change-fed broad/detail sight periods from [base attention](../worlds/base/attention.md), with per-observer saved progress. Only active observation consumers schedule a saved deadline; quiet native bodies retire obsolete clocks. Incidental contact sampling is a separate candidate; exact collision, support, explicit watching, required action sight and hearing do not inherit a relaxed frequency. Main's current 360° sense is unchanged. Selected fidelity remains owned by the world definitions; this entry describes the installed bounds. NW17 describes the installed replacement for supported independent continuous laws. Immutable record encodings retain payloads of at most 65,536 UTF-16 code units per weakly owned selected record; larger records encode normally. This bounds string length, not exact retained bytes. No runtime population or elapsed-time cap is added.

The final larger-population measurement gate requires the 50-added case to keep up within **2% measurement slack**, meet existing command-latency budgets, complete escape work and have no command errors/unbounded waits. Otherwise skip 100/200/500; 500 is not a capacity requirement. The A21 hardware-experiment gate requires a uniform pure batch with a plausible **10% whole occupied-CPU reduction** if eliminated, plus adequate observed batch sizes. Both are provisional investigation bounds selected to prevent low-value overload/prototype churn, not gameplay limits or permission to drop work. Record measured evidence before revising either. These measurement-selection bounds do not grant permission to omit gameplay work.

## NW20 — Runtime unification preparation

**Installed preparation changes; operating qualification open — 2026-10-31 · Restrictiveness: Safe for execution bounds.** [RU01–RU11](../maintainers/runtime-unification.md) uses current acquired views, pending membership, changed/due actor/history owners and incremental dependency summaries. Unchanged telemetry avoids thought refresh and navigation reconciliation. Model-index registration visits at most **64 actors per pass** before the existing **64 pending-actor page**; unfinished registration remains scheduled, including cold startup/model change. Current dispatch rechecks eligibility and durable source/model revision.

No population, history, clock, sensing, attention or paid-call quota is added. Unknown lineage, restore and policy replacement retain conservative rebuilds. Uncovered native conditions retain complete checks; no future-event predictor is introduced. ActorWork's 64 reads, navigation's 64 pending tasks, context/output allowances and source retention retain their [NW14](#nw14), [NW18](#nw18--derived-spatial-and-read-reuse), [CG04](cognition.md#cg04) and [scalability](product-scalability.md) owners. These are not total CPU bounds.

**Reason / tradeoff:** eliminate repeated discovery of unchanged work without adding another authority or generic scheduling framework. Initial rebuild and actual dense receiver/source work remain legitimate costs. The [design measurement plan](../projects/runtime-unification-tech-design.md#12-implementation-order-checks-and-cost-acceptance) requires preparation counts and complete paths; complete-game results and their limits remain with the RU tracker and SR07; source cleanup alone establishes no operating envelope.
