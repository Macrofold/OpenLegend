# Events, perception, and reactions — implementation tracker

## Spatial integration dependencies

Use [SW04/SW08/SW09](spatial-world.md) for geometry, height-aware senses and camera exposure. Retain EPR scope, hysteresis, observer detail, coalescing and privacy gates here. The delivered hearing contract preserves listener-specific clear, partial and detected-without-words evidence. Reuse [HE01–HE04](hearing-and-speech.md) rather than recreating auditory contact or broadening exact-word audiences to simulate muffled unidentified sound.

**Status:** partial native delivery; checked subsets describe implemented code, not completion of the broader acceptance gates. Mike approved implementing the proposed contract on 2026-09-28 for EPR00, EPR01, EPR03, the remaining EPR04 writer/sleep/initial-opportunity work, EPR05 (except the durable-evidence hold) and EPR06, under the [perception-reaction intake plan](../projects/completed/perception-reaction-intake.md). Subsequent approved children include PW08, the completed NP02 source-preparation work below and October 14's FR13 durable-input prerequisite, now delivered under EPR05. Their delivery does not approve every remaining generalization or satisfy the parent qualification gates. [Design](../events-perception-and-reactions.md) owns the contract; [research](../../archive/02-research/engine-perception-and-event-architectures.md) owns external evidence and the pinned source audit.

This tracker owns the new stimulus/perception/reaction integration. PF retains general performance qualification, CR retains cognition/recall behavior, NC retains conversations/story, and SL retains save/load. Cross-reference their work; do not recreate completed actor, Narrator, history, or save systems.

[AG07](agent-agency.md#ag07--meaningful-feedback-survival-and-bounded-reconsideration) adds agency causes to EPR01/EPR05 intake. EPR owns common scope, episode identity, coalescing and cursor mechanics; AG owns operational goal/plan continuation and native-response adequacy. Basic AG01–AG04 state/admission work does not wait for all EPR performance gates.

**October 17 selected combat consumer — design complete, runtime/qualification open:** [CTR02/CTR06/CTR08](combat-and-threat-responses.md) consume EPR01/EPR03/EPR05/EPR06/EPR08 through observer-scoped attack evidence and exact harm, reach, sight, action-result and chosen-deadline transitions. Native invalidation is immediate; paid reconsideration uses the [selected hysteresis and finite commitments](../worlds/base/threat-response-options.md#5-first-delivery-commitments-and-reconsideration-tuning), distinct from the Command shortcut's grace. Preserve every actual cause, pending evidence after a captured cut and explicit unknown source. Suppress only this pipeline's own known appraisal receipts as duplicate input, not subsequent physical results or independent danger. The [selected concurrency change](../projects/combat-and-threat-responses-tech-design.md#bounded-urgent-concurrency) extends the existing director to two bounded actor/job-owned pipelines; the checked single-slot delivery below remains the current baseline. Shared durable-input gating, fair intake, native commits, privacy and cancellation stay authoritative. CTR owns implementation/acceptance of this subset without another reaction service or duplicate EPR tasks.

Attribute concerns now have a native private event/awareness path, saved hysteresis and band-fed ActorWork invalidation. This is a first EPR01/EPR04/EPR05 integration, not complete scope/episode/reminder delivery; see [Architecture](../architecture.md#extensible-attribute-foundation).

## Read first and establish the baseline

Read `AGENTS.md`, `docs/architecture.md`, `docs/events-perception-and-reactions.md`, `docs/performance.md`, `docs/save-and-load.md`, `docs/memory-architecture.md`, and the existing PF, CR, NC, and SL trackers. Use `docs/maintainers/README.md` for current owners.

Inspect these current code areas before implementation:

| Area                               | Files / symbols                                                                                                  |
| ---------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Native needs, movement, encounters | `packages/domain/src/kernel.ts`: `nativeReservoirResponse`, `advanceWorld`, `observeActor`                       |
| Sensing and spatial candidates     | `packages/domain/src/spatial.ts`: `spatialCandidates`, `nearbyEntities`; `perception.ts`                         |
| Event and experience authority     | `packages/domain/src/events.ts`: `emit`, `finish`; `experience.ts`: `mutateExperience`; `types.ts`               |
| Actor capabilities                 | `packages/domain/src/living.ts` and current body/actor mutations                                                 |
| Reaction scheduling                | `apps/server/src/actor-work.ts`; `ai-director.ts`: `considerThought`, interactive admission, urgent supersession |
| Interests and context              | `apps/server/src/interests.ts`, `decision-context.ts`, `response-context.ts`, `recall.ts`                        |
| Acceptance, persistence, restore   | `apps/server/src/world-service.ts`, `history.ts`, `store.ts`, `game-saves.ts`                                    |
| Existing consumers                 | `cognition-maintenance.ts`, `narrator.ts`, `view.ts`, `intelligence-log.ts`                                      |
| Test and profiling entrypoints     | Current `package.json`, existing domain/server tests, PF00 profiling tools                                       |

Do not rely on line numbers from an earlier audit. The research pins a reference commit; implementation must inspect the current branch and preserve unrelated changes.

## Scope and execution order

1. EPR00: short baseline and correctness inventory.
2. EPR01: typed scope and intake contracts.
3. EPR02: behavior-preserving spatial scan fixes.
4. EPR03 and EPR04: private perception acquisitions and internal thresholds.
5. EPR05: change-fed reaction intake and cursors.
6. EPR06 and EPR07: ongoing stimuli and existing consumer integration.
7. EPR08 and EPR09: complete restore, failure, and performance qualification.
8. EPR10: advanced indexing only if its measured gate is met.

Run relevant tests as each slice lands. EPR08 save semantics must be considered during EPR01, not designed after adding new state. EPR00 is not a requirement to finish a large benchmarking platform before fixing a confirmed scan.

**Non-goals:** a new engine/ECS, global broker, per-object queues, arbitrary executable subscriptions, automatic paid retries, legacy-save compatibility, all-world event sourcing, physics LOD, new population promises, or a broad rewrite of cognition.

## EPR00 — Baseline, invariants, and task ownership

**Dependencies:** none. Coordinate with PF00/PF09.

- [x] Record the current commit and locate the actual implementations and completed work. Read the [development save policy](../../AGENTS.md#development-save-policy); use disposable current-format saves for experiments. Baseline `be68b1e0`; [evidence](../verification/perception-reaction-intake.md#epr00--baseline).
- [x] Trace one directed speech request, one living-actor encounter, one ordinary-object acquisition, one need-protection episode, one reflection wakeup, and one story-selector decision. Separate physical occurrence, evidence, wakeup, model dispatch, and effect admission. Source-inspected [traces](../verification/perception-reaction-intake.md#traced-flows-source-inspected).
- [x] Add bounded counters to existing profiling: full entity traversals, spatial builds, query candidates, exact sense tests, event-audience candidates, actor input scans, retained experiences inspected, accepted/deferred opportunities, and queue age. No per-counter SQL writes. Domain counters are process-local and inert unless the native profiler installs a sink. They cover root scans, spatial builds/queries/candidates, sight tests and cache hits, observers examined/skipped, audience scans/candidates, recorded events, awareness writes, and exposure entries/exits/details. `ActorWork` publishes aggregate metrics for queue age of inspectable work, input scans, read-cap hits, failed inspections, evidence records read, and admitted/deferred/unchanged outcomes. Per-cause wake counts stay in its local statistics because of the 32-name metric cap. The native profiler adds a per-step outcome/audience/RNG trace.
- [x] Record current numerical thresholds and their distinct policy roles. Preserve existing survival, sleep, model gating, unchanged-opportunity suppression, and urgent-single-refresh behavior unless a later task explicitly changes the documented semantic boundary. [Inventory](../verification/perception-reaction-intake.md#current-thresholds-and-policy-roles).
- [x] Record the current save/restore invalidation hooks and authority-generation identity. Find existing startup/cursor recovery rather than inventing another durable queue. [Recorded](../verification/perception-reaction-intake.md#saverestore-invalidation-and-generation-identity), including the EPR08 gap that loading deletes thought schedules.
- [x] Resolve tracker overlap: PF09 links to EPR02/EPR05/EPR10 for this subsystem; PF02 links to EPR05 for remaining trigger intake. The October 3 documentation review confirms those links and reconciles the obsolete PF09c implementation checkbox with delivered private noticing. Broader qualification remains with PF; detailed subsystem work stays here.

**Exit:** a short reproducible trace identifies actual scans, a current-policy inventory exists in the relevant owner, and every planned code change has an owner. No benchmark or full-suite success may be claimed without execution.

## EPR01 — Typed stimulus scope and actor intake

Coordinate EWF01 host metadata through [EWF](extensible-world-foundation.md); existing native adapters suffice without full EWF qualification.

**Dependencies:** EPR00. Design §§2–4, 9–11.

October 13 scoped correction: projectile contact/terminal events supply their physical occurrence origin before the existing owner records history, preserving shooter attribution and observation permissions. Native manual save/load checks match retained origins to the actual flight positions; no second event path or broad EPR acceptance is added. [Evidence](../verification/rivals-and-contested-ground.md#ordinary-guard-choices-and-physical-projectile-records--october-13-2026).

- [x] Add the smallest typed extension to existing event/experience records for external sensory, owner-private internal, and system-only sources. Do not add a parallel world-event table. A small domain module such as `stimuli.ts` is appropriate only if it makes ownership clearer than extending existing modules. `WorldEvent.scope` is the closed `EventScope` (`external`/`private`/`system`); system notices have no audience, awareness, appraisal, promise or obligation effect and are never story candidates. Creator capability grants and schema migration are system notices.
- [x] Define typed actor-intake metadata: actor, authority generation, source/episode, stable order, reason, applicable policy revision, simulation/wall deadline kind, and disposition. Reuse existing response/job identities where applicable. Tickets carry the actor, the restore generation (their scope), coalesced typed causes (`IntakeReason`), producer urgency, wait start and insertion order, wall (`wallAt`) and simulation (`simAt`) deadlines, and aggregate outcomes (`IntakeOutcome`: admitted, deferred, unchanged). Source and episode identity stays in the authoritative evidence (event, awareness, condition episode), and the applicable policy revision stays in the opportunity fingerprint, not duplicated on tickets.
- [x] Require scope to be assigned by trusted native/server code. Reject arbitrary model/client changes to audience, internal owner, policy, or priority authority. Only `emit`/`recordEvent` assign scope. Commands carry no scope or audience field; the creator event editor can change only event text (`editWorldEvents` rejects other structural changes); creator awareness edits reject importance outside 0–10.
- [x] Keep payload projection separate from record identity. The October 14 foundation correction records each non-speech witness's permitted payload/type/text/identities once. Hidden targets and hidden third participants yield world-authored partial activity; exact item-offer terms stay with the parties, and bodily metrics stay with the injured person. Cold history and cognition reuse stored facts without raw-event fallback. `event-disclosure.test.ts` covers actual admitted Gather and Punch outcomes with hidden/visible targets, private/owner controls, actual item offers and private-versus-ground creator additions, explicit target-only contact and third-participant fixtures, then real PostgreSQL eviction/retrieval, public/AI projections and missing-fact refusal at complete checkpoint admission. These checks do not complete advanced hearing/detail tiers or wider EPR qualification.
- [x] Classify new fields as saved authority, deterministic derived state, or process resources. Update the save manifest/current format under the [development save policy](../../AGENTS.md#development-save-policy). [Classification](../verification/perception-reaction-intake.md#epr01--typed-scope-and-intake-metadata-stage-3): the `system` value travels in existing event JSON; intake metadata, counters and capture caches are rebuildable process state. No manifest change was needed.
- [ ] Preserve native consequences in the existing ordered transition. Define which later consumers receive after-commit IDs rather than callbacks capable of mutating world state immediately.

**Tests:** scope cannot be forged; system-only signals never produce awareness; private thoughts remain absent from ordinary story input, and another actor's private evidence remains absent from the viewer; the viewer's own designated visual acquisition can reach its story selector; accepted IDs survive same-version save/load.

**Exit:** external and internal sources can express the same intake metadata without sharing an unsafe audience or retention policy.

## EPR02 — Eliminate redundant full-world sensory scans

Delivered [NP02](parallel-batch-02-foundations-and-usability.md#np02--sensory-work-follows-changed-objects) removes repeated all-source capture/comparison for complete warm phase changes. The [technical contract](../projects/completed/parallel-batch-02-foundations-and-usability-tech-design.md#np02--sensory-work-follows-changed-objects) and [October 3 evidence](../verification/perception-reaction-intake.md#np02-sensory-preparation--october-3-2026) cover incremental source preparation, old/new observer neighborhoods, conservative recovery and exact observation parity. This closes that child, while EPR02 dense-world, finer target-only and publication qualification stay open.

**Dependencies:** EPR01 contract sufficient; does not require new private-event behavior. Coordinate with PF09, not a second spatial implementation.

- [ ] Qualify the implemented scalar spatial candidate pass and unchanged visibility-array identity. Initial acquisition no longer calls an external audience resolver; external events now use receiver-volume candidates and validated scalar inputs, with explicit stable-flight-phase reuse. Dense qualification remains open. SR10 in [maintainer TODO](TODO.md#spatial-review-regression-todos) owns observer-private acquisition and introduction regression coverage rather than the removed phase-local audience-cache implementation.
- [x] Restrict external-event audience discovery to relevant listener candidates, then apply exact hearing/sight, capability, life and sleep rules. Preserve self handling deliberately.
- [x] Avoid repeated mutable-draft `nearbyEntities` index rebuilds in external-event emission. Use an explicit event/phase-valid candidate context or equivalent reuse, with safe rebuilding when validity cannot be proved.
- [x] Invalidate candidates on relevant movement, teleport, spawn, removal and sense-range changes. An event's audience uses positions at its occurrence, not the end of a multi-step batch.
- [ ] Preserve deterministic candidate/recipient ordering, sense formulas, native transition boundaries and RNG use. Follow the accepted [elapsed-time contract](../simulation-time.md); compare equal actual game-time spans, document its sensing approximation and do not treat larger requested calls as completed work.
- [ ] Reduce the remaining affected-observer query, cold-rebuild and publication costs after NP02, using matched current profiles. The earlier full perception sample accounted for 46% of staggered-flight slice cost in the [regional-time attribution](../verification/regional-time-and-navigation.md#remaining-limits-and-gaps); that is historical attribution, not the cost of the current incremental preparation path. PF13.11 retains dense 8× flight qualification. The sensory-crossing scheduler in `packages/domain/src/motion-boundaries.ts` uses the shared `SIGHT_BODY_FRACTIONS` owner with `visionQuery`'s sight rule in `perception.ts` (foot-to-foot range, eye height and body samples); keep the shared rule and both consumers consistent or brief sightings can be skipped again. NP02 delivers the source-preparation portion of stage 2; affected observers still query their full relevant population, and cold recovery/publication remain. Broader approach: stage 2 of the [proportional step work plan](../projects/proportional-step-work.md#stage-2--sight-work-follows-change).
- [x] Record candidate/rebuild counts before extending the existing dynamic spatial index. NP02 records matched captures, root visits, bin preparation, exact tests, selected observers, rebuild reasons and scope peaks; see its evidence above. Static SW geometry already has its own index; this task does not require a new worker or persistent reverse graph.

**Tests:** current-schema naive-query oracle versus optimized queries for random seeded positions, boundaries, obstacles where applicable, movement during a step, source removal after emission, sleepers, and ordinary/native animals. Compare audiences and event order, not only final position. Add a deliberately invalid index case that fails safely or rebuilds.

**Exit:** the common object pass no longer performs one full-world scan per observer, and stable-geometry event bursts reuse candidate work without altering sensory results. Ordinary external emissions revalidate receiver scalars; only a synchronous flight-evidence phase shares validated candidates without rescanning. [Current evidence](../verification/spatial-cadence-main-integration.md#performance-follow-through) covers native audiences and simultaneous moving-receiver landing, not the full qualification matrix.

PW08 branch delivery reduces repeated mapping assignments and exact crossing work without changing the sight test or recording new evidence. The [PW08 branch evidence](../verification/perception-reaction-intake.md#pw08-bounded-sight-work--october-2-2026) covers continued/returning identities, ordered notices, disjoint-pair invalidation, fork isolation and conservative body/path/map/sense checks. The [independent review](../verification/perception-reaction-intake.md#independent-review-follow-through) also repairs demonstrated contact/wall restore timing by retaining sampling progress while rebuilding all derived rates/caches, with exact native and real PostgreSQL/checkpoint continuation. NP02 subsequently removes complete warm all-source comparisons and sensory-bin reconstruction. Affected observers still rescan relevant visible membership; native participant enumeration, cold rebuilds and finalization still grow with world size. Dense CPU/tail attribution, server capacity and broader release qualification remain open. This is partial evidence for EPR02/EPR03/EPR10, not completion of their remaining requirements.

## EPR03 — Actor-private perception acquisition and exposure deltas

**Dependencies:** EPR01–EPR02. This task includes intentional semantics, so distinguish it from the behavior-preserving optimization above. [Batch 08 (`MY02`)](parallel-batch-08-the-missing-belonging.md#my02--preserve-and-retrieve-exact-personal-evidence) extends observer-private `inventory_inspected` acquisition with event-time `observerPlaceId`, `observerPlaceLabel`, `holderLabel` and `readableText`, preserving historical inspection evidence after the object moves or changes ([verification](../verification/parallel-batch-08-the-missing-belonging.md)).

**Selected module-A design complete; new runtime work remains open.** [PP01–PP02 and PP06–PP07](perspective-perception.md) extend this episode/observation owner with once-only weak evidence, independent current support and retained continuity, per-fact detail, native acquired-evidence cuts and same-format continuation. The [feature specification](../projects/perspective-perception-feature-spec.md) and [technical design](../projects/perspective-perception-tech-design.md) own the exact cases and integration. Existing checked delivery below remains its original scope. Completing the new design does not satisfy the unchecked hysteresis, cold-restore, geometry or scaling acceptance, and PP introduces no second EPR store or reaction intake.

- [x] Separate native visual acquisition from an outwardly observable encounter/action. `encounterEmitter` records observed evidence for only its awake observer through the existing ledger/experience owner. Designated introductions remain available only to that observer through the ordinary story policy; a September 28 fix restored this after the recorder's `acquisition` flag and the story selector's check diverged. This completes the initial scope correction, not the broader exposure-delta/hysteresis tasks below.
- [x] Use current versus prior exposure to produce entry/exit/meaningful-feature deltas. Retain living-actor encounter opportunities, current ordinary-object baseline behavior, and supported recognition uncertainty. Memory-bearing people now produce private arrival, departure (`change: 'end'`) and outward-change records; the one-hour re-record window reads awareness, where sightings live, instead of the old memory array. Under the bundled policy, routine animal/object appearances and disappearances update membership without arrival/departure records; supported outward feature changes can still produce their own private detail records.
- [ ] Keep live exposure, last-seen evidence, and encounter-episode hysteresis distinct. Linger must not provide current hidden updates or extend action reach. Delivered for people, partially: a return within 30 game seconds of a recorded departure reuses the episode, derived from saved awareness rather than new state; live lists, detail records and action reach stay exact. Only the first departure in the one-hour re-record window is recorded, so the 30-second grace counts from it: returns within 30 seconds of it keep the episode, later ones start a new episode however brief the latest exit was. Animals and objects have no departure record, so their episodes still end on exit; extending linger to them needs saved per-observer linger state coordinated with the save owner.
- [x] Add invalidation for stationary observers seeing moved sources, movement within a cell, source feature changes, sense/capability changes, and removal. Do not depend only on observer movement. The exposure cache re-examines an observer when any changed source's old or new position is within exact range, or its own settings change; a [stationary-observer scenario](../verification/perception-reaction-intake.md#epr03--exposure-deltas-stage-4) records arrival and departure. Dead bodies and remains are still excluded from visual exposure pending an owner decision.
- [x] Reappraise currently exposed candidates when relevant actor goals, needs, knowledge, or accepted mind change. Do not require an exit/re-entry to discover new relevance. Goal, plan, knowledge, mind and condition changes are typed intake causes: the character is re-inspected and its changed fingerprint is one ordinary opportunity. That decision re-attends the currently visible candidates, with salient ones ranked first, and compiles fresh interests; there is no global scan and no exit/re-entry. Until that decision runs, native interest matching falls back to plan prerequisites. Suppressing self-authored goal wake loops remains AG07.
- [ ] Qualify new-world initialization separately from same-version restore rebaselining. Fresh initialization now establishes exposure before the first target-bound plan; existing saves retain their episodes. The native equip→strike fixture passes, but the broader restore/sense-change matrix must still prove that already-active relationships do not get fabricated encounters.

**Tests:** A already sees the sword while B arrives; A does not receive a duplicate entry. C sees A but cannot see the sword; C must not acquire the sword through A's private acquisition. Source becomes bright without movement; old observers can get updated evidence. Actor becomes interested in an already-visible tree. Boundary jitter does not repeatedly dispatch. Losing sight retains historical facts but not live updates.

**Exit:** acquisition and outward action have distinct evidence semantics, and changes other than entry are handled without scanning or rethinking everything.

## EPR04 — Private internal threshold events and native protection

**Implemented refinement; remaining qualification stays below:** the [embodied-survival proposal](../projects/embodied-survival-tech-design.md#body-descriptions-and-transition-lifecycle) removes automatic berry seeking/eating for bundled cognitive people. The former deterministic feeding behavior is intentionally replaced with deterministic physiology plus cognitive choice; provider unavailability can leave a person unfed even with food available. Preserve sleep/incapacity and unrelated world policies. [BW07](../limits/base-world.md#bw07) records current provisional bands/rearm/reminders; [D54](../../archive/05-project/open-decisions.md#perception-and-attention) retains production tuning.

Coordinate EWF02 typed state through [EWF](extensible-world-foundation.md); existing native adapters suffice without full EWF qualification.

**Dependencies:** EPR01. Can proceed alongside EPR03.

- [x] Centralize named threshold policies and their owning state updates; distinguish condition descriptions, notification/rearm, physical effects, rest and action capability. Remove obsolete eating/berry-seeking thresholds with the requested controller change; do not turn the new descriptive bands into forced actions or apply a universal health-20 rule.
- [x] Emit owner-private crossing/escalation/recovery records from authoritative attribute/body updates. Use sparse per-policy episode/latch state; no event per tiny numeric decrement.
- [x] Provide a recovery margin/hysteresis contract. Preserve production defaults where already defined; leave unselected reminder/margin policies configurable and use explicit test fixtures to exercise them.
- [x] Keep bodily effects, genuine incapacity and already admitted native execution independent of Jev/credentials/budget. Remove food-specific semantic protection whose adequacy depended on the deleted feeding controller. Prevent duplicate cognition without promising a meal during provider unavailability.
- [x] Cover all meaningful native writers, including eating/healing, damage, creator meter overrides, and body-effect changes—not only hunger decay in `advanceWorld`. Eating, camp recovery, strikes, body effects, status rates, the typed state port and reservoir writers reconcile through their owners. Creator health edits use the installed zero-health policy; ordinary edits cannot revive a dead body, and creator spawn runs the condition detector at admission. The October 2 [survival extraction](../verification/world-configured-survival.md#native-consumer-and-integrity-checks) moves food and energy to sparse attributes and adds instant health/energy concern descriptions without extra notifications or reconsideration. Food retains its saved condition episodes, private notices and review opportunities. These are authored bundled-world choices, not mandatory concerns for every installed world.
- [x] Respect sleep and cognitive capability: an internal physical change can require native handling without manufacturing a conscious memory for a sleeping or non-memory actor. Condition notices remain deferred; notifying latched attribute concerns use `canNoticeInternalChange`, while their physical latch and projected concern stay current. The thought scheduler's sleep deferral does not consume evidence. The approved survival stages preserve quiet starvation damage without waking a sleeper; health-rate effects do not fabricate an injury event. Choosing a different wake policy remains a separate world-owner change.
- [x] Persist or reproduce the state that prevents duplicate crossings and preserves due reminders through same-version save/load.
- [x] Seed one initial-condition opportunity for an already hungry new actor without manufacturing a prior crossing; carry policy/version and consumed/pending evidence through scheduling. Derive current labels from authoritative state and keep generic engine intake independent of hunger names or thresholds. Admission (fresh world or spawn) runs the detector, so a hungry newcomer gets one `initial` notice and a new pending intake ticket. The scheduler drops notices from a replaced policy version or a lower current severity, and consumes evidence only when a decision completes.

**Evidence and remaining coverage:** [Native checks](../verification/embodied-survival.md) cover initial/worsening/rearm, pending capability restoration, privacy, charge/shutdown and PostgreSQL continuity. [September 28 checks](../verification/perception-reaction-intake.md#epr04--remaining-writers-stage-6) cover creator health edits through the body owner, the detector at spawn, reservoir concern sleep gating and dropping superseded notices. [October 2 checks](../verification/world-configured-survival.md) add the exact interval comparison, sleeping starvation, lethal simultaneous health rates, creator editing/revival and an entire installed world without food, energy or dreaming. The checked items describe implemented code. Qualification of every direct writer, all sleeping/long-advance partitions, in-flight arrival/recovery and multi-actor scheduling remains incomplete, shared with AG06/AG07. A notifying latched concern that begins while its owner cannot notice is not recorded later as evidence; it reaches the next context as current projected state.

**Tests:** each band entry fires once, recovery/re-entry behaves deterministically, cross-and-recover within a batch retains required events, no credentials still permits physiology/incapacity handling and reports unavailable cognition, observer B cannot read actor A's internal event, outward symptoms require a separate actual effect/event, and god overrides use the same detector without bypassing reconciliation.

**Exit:** internal changes use the common stimulus contract; bodily simulation remains deterministic and independent of paid work, while bounded opportunities support actor-chosen survival actions. Repeated numerical samples cannot create paid storms. Removal of automatic feeding is a deliberate behavior change, not a claim of equal survival reliability.

## EPR05 — Change-fed ActorWork and one reaction intake

- [x] Implement the [demand-driven durability/admission correction](../projects/combat-and-threat-responses-tech-design.md#demand-driven-durability-and-reaction-admission): captured target, one consumer demand, ordered wait registration and coalesced completion wake through the existing writer/intake/clock. [Isolated native and managed evidence](../verification/cognition-context/2026/2026-11-05-readiness-and-admission.md) separates these changes, covering-write savings, stopped/cognition-disabled controls and measured CPU. Wider storage-failure/restore, fairness and natural ordinary-clock response acceptance remain in the existing qualification below; this does not reopen FR13 or DE06.
- [ ] Complete the remaining demand/wake lifecycle and ordinary-clock qualification listed in the linked evidence, retaining original uncertain requests and unchanged deadlines. Do not infer a latency pass from successful saving or a held-Lab reply.

Coordinate EWF05 sense evidence through [EWF](extensible-world-foundation.md); existing native adapters suffice without full EWF qualification.

**Dependencies:** EPR03–EPR04; coordinate PF02/PF09 and CR10.

- [x] Extend the existing `ActorWork`, not a second scheduler. Feed precise accepted changes into actor-specific dirty reasons and due state. Tickets carry typed causes, producer urgency and wait start. Changes are detected by identity tokens the native owner already maintains, including per-observer exposure lists, not a new event stream.
- [x] Remove general `telemetryRevision` from cognitive invalidation after replacing any genuinely required dependencies. Opening diagnostics, changing unrelated UI state, or finishing unrelated logging must not rescan everyone's perception.
- [x] Avoid recomputing every actor's nearby visibility before checking per-actor eligibility. Cheap dirty/deadline state selects candidates; only sensory changes cause sensory recomputation. This was checked earlier while the server still queried every mind per poll; since September 28 a character's query reruns only when its own exposure lists, position or item definitions change (1 of 8 minds in the [arrival scenario](../verification/perception-reaction-intake.md#epr05--one-fair-intake-stage-5)).
- [x] Replace full retained-experience reconstruction for trigger selection with bounded new-awareness/typed-reason consumption. Use existing durable order/cursors; full recall remains available for actual context assembly. Since September 28, `unseenExperiences` reads only records newer than the cursor under the same forgetting/correction rules; before that the director still materialized and sorted resident history per inspection.
- [x] Adapt direct speech, autonomous evidence, private thresholds, exposure changes, and reminders into one intake. Preserve interactive priority and ensure one directed turn does not also create duplicate autonomous admission for the same response. The interactive path records `directed-speech`; a directed turn owns its speech event whatever its outcome; subscription deadlines surface as `reminder`. Action/invention results remain the AG07 `result` seam.
- [x] Preserve fairness, current global concurrency, cancellation, and the explicitly bounded urgent context-refresh policy. Do not introduce automatic provider-failure retries or unlimited supersession loops. Selection is urgent-or-aged first, then longest wait ([NW14](../limits/native-work.md#nw14)); the single shared slot and one-retry interruption policy remain. The [October 14 correction](../ai-providers.md#admission-and-cancellation) replaces unconditional interactive preemption with the existing busy refusal, preserving an admitted decision while a new player request waits for explicit resubmission.
- [x] Keep attempted-opportunity and consumed-evidence state distinct. A coalesced or deferred item is not completed evidence. The considered-evidence cursor advances only when a decision completes; admission records the attempted opportunity and native deferral records a skipped one.
- [x] Make dirty-state acknowledgement generation-aware: a wakeup arriving while processing must remain pending after that run finishes. A stale run cannot clear newer dirty reasons.
- [x] Hold paid wakeups until their required input evidence is durably available. October 14 foundation correction: autonomous and maintenance `ActorWork` capture the existing save ticket only on a relevant input change or explicit wake, and `ready`/acknowledgement consult `isDurable`. Successful commits release them on the existing scheduler pass; no second queue, per-event callback or polling loop is added. Unchanged polls cannot postpone work behind unrelated simulation progress. Considered-evidence cursors are capped at `durable.nextId` (awareness/personal memories share allocation order, not event sequence). The repository remains the sole committed schedule cache; generation-checked publication shares restore's existing mutation lane. Startup reconstructs pending work from saved evidence. `cognition-durability.test.ts` exercises delayed success, actual PostgreSQL transaction failure while native time progresses, held completion across restore and repository reopen with pending evidence. `actor-work.test.ts` covers repeated readiness, newer wakes and generation replacement. Injected model results only; no paid call or claim of live model quality. Existing context preparation still flushes required sources for interactive/autonomous decisions; the fix makes the scheduler prerequisite explicit rather than claiming the old code dispatched paid work before commit.

The [foundation follow-up](../verification/foundation-hardening.md#requested-follow-up-review) also fences every maintenance scheduling write and start to the generation that selected its work. A held real PostgreSQL read across restore cannot consume a new reflection request or write old review progress into the restored game. Cancellation remains effective while start metadata is pending; no additional scheduler or automatic paid retry is introduced.

**Tests:** idle steady world produces no repeated visibility/history scans beyond explicitly due work; unrelated actor changes stay scoped; new autonomous evidence is eligible without an actor cooldown; new wake during completion is not lost; commit-before-notification crash recovers; uncommitted rollback schedules no paid work; explicit speech has one admitted response; no model credentials never block native work.

**Exit:** expensive trigger discovery follows meaningful changes and deadlines rather than UI telemetry, all actors, and retained experience collections on every poll.

## EPR06 — Persistent stimuli and bounded actor-local relevance

### Perception and attention framework

The [behavior collection](../features/perception-and-attention/README.md), [technical counterpart](../projects/perception-and-attention-tech-design.md), [world profile](../worlds/base/perception-and-attention.md) and [limits](../limits/perception-and-attention.md) specify the selected target. The design specifies the target; runtime integration and qualification remain open. Previously checked subsets below retain their original scope.

| Scope                                                | Status                      | Dependency and completion criterion                                                                                                                                 |
| ---------------------------------------------------- | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Complete functional design                           | Completed as design         | Sensory admission, behavior, authoring, 40 scenarios, world defaults, constraints and technical mechanisms agree; remaining evidence is explicitly tracked.                            |
| Shared background and sensory admission | Not started | ACS/A/B source and reception owners; complete physical energy with coarse ordinary acquisition before observer-source expansion; exact speech/work/consequences preserved; loud/rough vocalization requires a supported producer. |
| Supported observations and reason lifecycle          | Not started for this target | EPR03–EPR05 and actual producer capabilities; brief notice, continuing demand, strongest current reason and unknown/clear behavior work through personal evidence.  |
| Selective compiled conditions and active bindings    | Not started                 | Supported input/dependency contracts; unrelated and same-family nonmatching definitions add no per-definition evaluation; broad unsupported monitors are refused.   |
| Continued pursuit and general cognition handoff | Not started                 | ATI01/ATI02/ATI04 and actual movement/sense consumers; compact honest steering; ordinary cognition chooses continuation, action or investigation; no special assessment or provider-dependent freeze. |
| Received sound groups and repeated cues | Not started | Bounded region/time support, salience separate from novelty, scoped ignore and one pending sensory choice; cognition interprets the evidence without hidden scene identity or automatic action.                                 |
| Persistence, correction and pressure                 | Not started                 | EPR08; original deadlines, quiet/ignore/handled revisions, bounded groups, matched occurrences and failed/incomplete exact coverage survive the applicable lifecycle without replay.                   |
| Gameplay, scaling and human acceptance               | Not started                 | EPR09 and ATI08; connected camp/pursuit/watch cases, quiet/noisy rooms, fifty fire witnesses/coordinated screamers, independent catalogue/source/receiver growth, complete latency/CPU/memory, and observed player understanding.           |

The main documentation base and separately inspected Rust branch are pinned in the technical design. Before implementation select the actual runtime base and reconcile its newer noticing/remembering owner; source inspection is not a merge or runtime qualification. Numerical defaults are provisional with complete specified behavior, not unanswered product questions.

### Previously delivered subset

**Dependencies:** EPR03–EPR05; use CR attention rather than a new LLM pipeline.

- [x] Cache only safe shared descriptor work, keyed by relevant source/definition/detail versions. Keep recognition and private appraisal actor-specific. The outward-feature descriptor stays cached per immutable record; stimulus salience reads only its coarse outward states, while names/recognition keep using the observer-specific description owner.
- [x] Separate physical salience, contextual relevance, novelty, urgency, and story significance in typed policy use. Do not reuse a story-editor field as generic cognition admission. `ActiveStimulus` carries physical salience and novelty; relevance stays with interests, urgency with events/conditions and intake ordering, and story significance with the story selector.
- [x] Represent ongoing exposure as active stimulus state. Feed a bounded permitted current description into later contexts while applicable, without recording it as a new experience each tick. Each visible source's physical salience (`stimulusSalience`, from coarse outward states) ranks it earlier among the existing surroundings attention candidates, whose text describes a lit fire, a body or a collapsed being; attention's own budget bounds context. `activeStimuli` derives the bounded ordered set from live exposure and is used for review deadlines. Forced context inclusion stays an owner decision. Bodies are not yet in visual exposure, so `dead` salience currently affects attention ranking only.
- [x] Support onset, meaningful escalation, recovery, and configurable due-review policies. Preserve existing production thresholds/cadence until changed explicitly; no automatic mandatory paid hourly thought. Onset and escalation keep the existing detail records for beings; recovery is disappearance from the derivation; a policy review cadence adds a simulation-clock intake deadline and a fresh opportunity key. The base world defines none ([CG11](../limits/cognition.md#cg11)).
- [x] Reuse bounded native candidate construction and existing Jev attention. A failed optional helper cannot expose hidden data or disable mandatory native protection. Salience is a pure function of coarse outward states feeding the existing candidate ranking; native protection is untouched.
- [x] Define deterministic grouping/overflow behavior for many persistent cues under existing context and work budgets. Do not allocate a queue on every world object. Fixed order (salience, novelty, onset, ID), a per-observer limit of 8 and an omitted count; no per-object state.

**Tests:** bright source remains represented in later context without per-tick model calls; source stopping or becoming hidden removes live context; goals/recognition changes reappraise already-visible objects; hidden legendary metadata gives no knowledge; many cues stay bounded; reminder pause/speed/restore uses the correct clock.

**Exit:** actors can remain aware of compelling ongoing conditions without repeated novelty, unlimited context, or repeated paid decisions.

## EPR07 — Named consumer integration without a universal engine bus

**Dependencies:** EPR05–EPR06. [Batch 08 (`MY02`/`MY04`)](parallel-batch-08-the-missing-belonging.md) routes two-source comparison (`POST /api/world-events/sources`) and **World Events** revision updates through the existing history/experience projection paths without creating a new event bus or triggering cognitive stimuli ([verification](../verification/parallel-batch-08-the-missing-belonging.md)).

- [ ] Use a small typed dispatch mapping for reaction intake and existing optional consumers. Connections are world-scoped and explicitly released/rebuilt on shutdown/restore.
- [ ] Keep awareness, native social consequences, commitments, and required invalidation in the authoritative transaction. Do not convert them into best-effort post-commit callbacks.
- [ ] Forward only appropriate committed IDs to reflection scheduling and the existing story selector. Preserve its own eligibility rules, private source policy, and durable job queue.
- [ ] Keep cognition importance independent from story eligibility. Ordinary encounters or internal thresholds do not become Narrator jobs merely by entering this framework.
- [ ] Keep UI/SSE and diagnostics on existing projection paths. A diagnostic update must not recursively become a cognitive stimulus.
- [ ] Route any later action requested by a consumer through normal admission. Bound causal chains; no handler can recursively mutate the world or grant new mechanics.

**Tests:** no reentrant event storm; no duplicate Narrator job for one cause; no story from a forbidden internal event; no extra trigger caused by viewing diagnostics; failed optional consumer does not roll back a committed action or corrupt accounting.

**Exit:** multiple systems reuse the notification boundary while retaining their existing authority, privacy, and durability contracts.

## EPR08 — Save/load, generation fencing, and overload

**Dependencies:** begin design with EPR01; complete after EPR05–EPR07. Coordinate SL and PF, retaining their ownership. [Batch 08 (`MY05`)](parallel-batch-08-the-missing-belonging.md#my05--full-continuity-and-completion) qualifies current-format PostgreSQL save/load of inspection evidence, pending/accepted/refused satchel offers, moved/removed clues, and delayed-response fencing across `forgetMemory`, `correctMemory` and save-timeline restore ([verification](../verification/parallel-batch-08-the-missing-belonging.md)).

- [ ] Register semantic episode/latch/deadline state in current-format save capture where it affects continuation. Rebuild only truly derived spatial/ready indexes.
- [ ] Fence old callbacks and pending work by current restore authority generation even when world ID and entity IDs recur. Do not use a rotating command-retry token as an unexplained substitute.
- [ ] Restore paused, rebuild a correct baseline without new paid calls or fake entries, and preserve current forgetting/access/accounting authority.
- [ ] Bound pending metadata by count/bytes and processing by the existing performance budgets. Coalesce repeated wakeups while retaining distinct authoritative evidence in existing durable records.
- [ ] On overflow, retain unconsumed cursors/backlog and expose actual coverage/deferred counts; never advance past lost evidence or block native emergency behavior behind optional work.
- [ ] Define shutdown treatment of optional notifications separately from authoritative commits and paid attempts. Follow the [development save policy](../../AGENTS.md#development-save-policy).

**Tests:** same-version save/restore mid-exposure, mid-threshold episode, and with pending due work; old result after restore; queue saturation; slow store; failure during commit; privacy deletion followed by load; zero replayed paid work; no new-world initialization hooks called during rebaseline.

**Exit:** the framework survives ordinary failure and same-version restore without changing native continuation, revealing an abandoned timeline, or inventing completion.

## EPR09 — Differential and performance acceptance

**Dependencies:** each prior slice's focused tests; final pass after EPR08.

- [ ] Run current-schema differential tests for behavior-preserving optimizations using naive test-only sensing oracles. Compare audience, ordering, native effects, time, and RNG, not just final visible output.
- [ ] For intentional private-acquisition/internal-event semantics, assert explicit expected behavior rather than demanding equivalence to the old unsafe scope. Identify those intentional differences clearly.
- [ ] Run the baseline matrix below with providers disabled and record counters plus timing distributions. Use existing PF00 profiler, native/command budgets, and environment reporting.
- [ ] Repair affected stale tests without removing their meaningful privacy, cancellation, ordering, or accounting assertions. Report unrelated existing failures separately.
- [ ] Run applicable static/full checks and relevant browser smoke tests. Do not claim live reasoning quality from native or synthetic execution.
- [ ] Update actual Architecture/Implementation status only for delivered behavior; put measured evidence in Verification. Keep pending workload qualification and deferred tasks open.

### Baseline matrix

Begin with two observers and hundreds of objects so the user's scenario has a concrete test. Larger cases are proposed qualification workloads, not population claims or mandatory production load tests.

| Case                                   | Variable isolated                       | Expected result                                                          |
| -------------------------------------- | --------------------------------------- | ------------------------------------------------------------------------ |
| Static tree + sword, two actors        | First entry versus steady exposure      | One logical acquisition per actor/episode; no recurring paid thought     |
| B approaches while A stays             | Observer-specific novelty               | Only B receives the new entry                                            |
| Moving source, stationary observers    | Source-side invalidation                | New/changed exposure is detected                                         |
| Movement within a grid cell            | Exact geometry despite same bin         | Range crossings are detected                                             |
| Many distant objects, fixed nearby set | World footprint versus local candidates | No per-observer full-world scan; report any remaining index rebuild cost |
| Many colocated observers/sources       | True dense fan-out                      | Bounded optional reasoning; honest pair/candidate cost                   |
| Only needs change                      | Spatial versus internal dependency      | Private threshold work without unnecessary spatial rebuilding            |
| Only goals/recognition change          | Relevance without movement              | Relevant current objects reconsidered, no global scan                    |
| Long retained history, one new event   | Trigger cursor efficiency               | No full retained-experience reconstruction just to select the trigger    |
| Many sounds in one stable phase        | Event-time listener reuse               | Shared candidate work with exact per-event audiences                     |
| Hidden object, visible observer        | Private acquisition versus broadcast    | No third-party knowledge leak                                            |
| Diagnostics open/closed                | Non-semantic telemetry                  | No extra perception or paid admission from inspection                    |
| Pause/speed/restore                    | Clock and generation                    | No fabricated elapsed simulation or encounters                           |

Record: seed, commit, runtime/build, hardware, database topology, actor/object counts, distribution, movement rate, emitted/acquired events, candidate and index counts, heap/allocations, native CPU, achieved simulation speed/debt, queue age, and command latency. Use the existing PF target budgets rather than inventing a competing target table.

Initial attribution can be short. Larger tail-percentile or soak claims require the sample sizes and conditions already defined under PF00. No pass can rely on dropping accepted events, ignoring unseen native simulation, or silently reducing simulation speed/fidelity.

**Exit:** results demonstrate the removed scaling multipliers, correct privacy and continuation, and remaining bottlenecks. If the small-world budget passes, stop before EPR10.

## EPR10 — Conditional incremental spatial/deadline infrastructure

**Dependencies:** measured EPR/PF attribution identifies index rebuilds or ticket scanning as a material remaining cost; a full parent capacity pass is not a prerequisite to remove its measured cause. NP02 satisfied the source-preparation gate and delivered the scoped index work below. PF09/PF11 retain population qualification.

- [x] Record the source-preparation trigger and matched work metrics through NP02: complete warm changes previously recaptured all physical roots. Its report separates captures, comparisons, rebuild reasons, observer selection and retained outputs from total native/server cost. Other proposed mechanisms still need their own measured gate.
- [x] Maintain source membership by spawn/remove/move and sense-relevant writes, with old/new-neighborhood observer selection and within-cell invalidation. NP02 uses complete phase-specific write coverage, immutable-snapshot ownership and conservative cold/unknown/overflow/policy rebuilds in the existing encounter owner. This is not an arbitrary cross-subsystem subscription graph or elimination of all observer/target scans.
- [ ] Add reverse observer relationships only if routing source-feature changes is otherwise costly; cap/rebuild them by current generation and source lifetime.
- [ ] Add a deadline heap only when due-ticket scans dominate; retain a distinct clock domain and deterministic same-time tie-breaking.
- [ ] Re-run the same correctness and workload matrix, including cache invalidation failure, restore, crowded hotspots, and total index memory.

**Exit:** measured benefit exceeds maintenance/complexity cost, with unchanged native semantics and explicit retained limits. Workers, GPU sensing, distributed brokers, dormant regions, and analytic simulation remain outside this tracker unless separately approved through existing owners.

## Completion report

Report the actual commit, completed EPR IDs, touched canonical docs, native/fixture checks, unrun live checks, measured before/after counters and timings, unresolved product policies, and deferred gates. Do not label a proposed system implemented because the documents were added.

The coarse-contact slice adds saved private onset/detail/end episodes, receiver-aware default vision/hearing adapters and `felt`/`internal` awareness modalities through the existing intake path. That initial slice was partial EPR01/EPR04 integration. Subsequent EPR05/EPR06 and NP02 delivery adds the typed intake, ongoing stimuli and incremental source preparation described above; the arbitrary episode/evaluator service, richer reminders and complete qualification remain open. [Current scope](../architecture.md#registered-senses-and-coarse-contact) and [native evidence](../verification/attributes-and-actor-state.md#extensible-attribute-runtime) retain those distinctions; the existing task exit criteria remain open.

## Incoming foundation coverage

The integrated native action slice and [remaining hearing coverage](remaining-foundational-work.md#branch-coverage-snapshot) implement meaningful parts of event-time evidence and admission; do not duplicate them. EPR01/EPR03–EPR06 already supply closed occurrence scopes, private supported-sense evidence, bodily-condition notices, witnessed people departure/return and change-fed intake. Remaining work concerns the explicit unchecked general episode/evaluator, reminder, appraisal-consumer and correction-cursor requirements; do not recreate those delivered native paths. Keep raw physical occurrence, actor knowledge, optional wakeup and paid execution distinct. Integrate EPR08 cursors/episodes through SL00 and current data owners; EPR09 must measure dense actual recipients and cold retained history together with cadence, not just isolated speech throughput. Preserve all native outcomes and authorized evidence when coalescing optional work.

## Delivered native slice and remaining integration

- [x] Observer-private visual acquisition through the existing event/experience owner; observed modality, meaningful living contacts and ordinary-object non-trigger policy retained. Real speech/gestures remain separate outward events.
- [x] Bounded batches of at most 128 new awareness entries and final-phase sealing of newly owned evidence; no raw-state append shortcut or dropped witness history.
- [x] Reuse native exposure membership when the relevant observer/source/map/sense facts are unchanged; preserve stationary-observer source-motion invalidation, current coarse feature changes, asleep/sightless behavior and same-version baselines.
- [x] Retain main's static-object exposure cache and scalar phase captures; current observations support ongoing stimuli without a duplicate event every interval.
- [x] Reuse `ActorWork` with main's dependency/load-generation fences and at most 64 eligible schedule reads per pass. Since September 28 selection is urgent-or-aged first, then by wait time, instead of insertion-order rotation. Main's current-evidence and cold-history owners supersede the branch-only ordered raw-array cursor; further intake cost reduction remains measured work.
- [x] Goal/learned-technique changes can create an ordinary reconsideration opportunity under existing Jev routing, current eligibility, fairness and budgets. They do not directly buy generation or grant private knowledge.
- [x] Cooperative native checkpoints preserve atomic coherent native prefixes and event-time evidence while allowing host I/O to run. These are not later-game-tick delivery or a second simulation owner.
- [ ] Complete the general EPR01 typed source/episode interfaces, arbitrary sensory-detail evaluators, owner-private threshold/reminder generalization, source-correction cursors and feature-specific policy. The native finite feature adapter is not those systems. September 28 added the closed occurrence scope, typed intake causes, departure records and derived ongoing stimuli; the general episode service, arbitrary evaluators and source-correction cursors remain.
- [ ] Replace the remaining lightweight per-mind/per-entity signature pass and conservative global inventory/manifest invalidation only when profiles justify a mutation-fed regional index. General external-event audience discovery still uses the exact existing path, not a speculative reverse graph.
- [ ] Qualify cold rotation of own-response provenance, fairness under long-running provider work, all-speed long-session/recovery and concurrent editor mutations. The current shared workflow's finite concurrency and protected native survival are unchanged.

Current facts are in [Architecture](../architecture.md#change-driven-exposure-and-reaction-intake); actual runtime/performance evidence is in [Verification](../verification/integration-summaries.md#perception-performance-implementation). Deferred automated cases remain in [TODO](TODO.md#perception-performance--deferred-automated-validation). Do not mark the broader EPR00–EPR10 acceptance complete from these native observations.

## Rebased implementation boundary

Private acquisition batching, main's regional scalar/object exposure reuse, unchanged-episode reuse and status-aware perception loss are implemented. The existing knowledge owner retains observer labels and continuous recognition; shared mechanical caches do not grant shared knowledge. Current-evidence coalescing follows main rather than an oldest-history dispatch backlog. NP02 now maintains sensory source indexes from complete phase changes; this is no longer a missing implementation. Richer sense semantics, target-only recomputation, broader cross-subsystem invalidation, reminders and the full failure/scale matrix remain subject to their specific open items.

Measured kernel/server work and residual persistence gates belong to [PF](performance.md#perceptionevidence-and-burst-delivery); automated regression work remains in [TODO](TODO.md#rebased-actionperception-regression-todos). No new scheduler, sensory registry or inference loop was introduced.
