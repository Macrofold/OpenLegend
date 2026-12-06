# Space, movement and perception: limits and constraints

[Feature contract](../spatial-world.md) · [Implementation work](../maintainers/spatial-world.md) · [Tracking rules](README.md) · [Change backlog](../maintainers/limits-audit.md)

Values describe the stated baseline, not approved future targets. **Reported** means the merged implementation report (2026-09-26, `c133000` / `a90d411`); **Historical** means the original audit and needs code recheck. Ratings describe restrictiveness, not correctness or measured capacity. New rationale is an engineering assessment unless an authored decision is explicitly identified.

Implementation starting points: [types.ts](../../packages/spatial/src/types.ts), [queries.ts](../../packages/domain/src/queries.ts).

## LA120

**Removed at original audit; not reverified · Restrictiveness: — (removed).**

**Former limit, now removed:** A world can define at most 8 senses, and a character can be assigned at most 8 senses.

**Reason / tradeoff:** Removed eight-sense definition/binding ceilings. Supported detector implementations and one owner per detector remain required; this does not implement additional senses.

[Implementation starting point](../../packages/domain/src/world-modules.ts).

Original recommendation: **Completed removals**.

## LA121

**Current — source inspected 2026-10-06 · Restrictiveness: Very safe.**

Body-contact sensing requires touching physical body surfaces and an authored radius of zero. The installed vision detector accepts a strictly positive radius no greater than 32 metres. Hearing does not use that radius field: its detector admits a hearing floor from −120 to +200 dB SPL, with reach derived from source volume, background and the authored acoustic thresholds ([HR01](hearing-and-speech.md#hr01--acoustic-model-and-tuning)).

**Reason / tradeoff:** The former one-unit contact-radius maximum is obsolete. Physical body dimensions and numerical tolerance determine contact; review sight/hearing distances separately.

[Implementation starting point](../../packages/domain/src/world-modules.ts).

Original recommendation: **Review**.

## LA122

**Removed at original audit; not reverified · Restrictiveness: — (removed).**

**Former limit, now removed:** A character's touch/proximity perception acquires and stores information about at most 32 nearby beings or objects.

**Reason / tradeoff:** Removed the thirty-two-contact cutoff in both acquisition and saved-state validation. All acquired contacts remain receiver-private.

[Implementation starting point](../../packages/domain/src/world-modules.ts).

Original recommendation: **Replace**.

## LA136

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

The spatial terrain validator accepts rectangular maps with 2–128 rows and 2–128 columns, with matching tile-array dimensions. This bounds the terrain grid, not an independently supported 512-metre-wide navigable map; LA137 is a separate coordinate guard.

**Reason / tradeoff:** Increase map dimensions only with measured navigation and perception cost, rather than deleting the grid-size guard blindly.

[Implementation starting point](../../packages/spatial/src/validation.ts).

Original recommendation: **Review**.

## LA137

**Current — source inspected 2026-10-06 · Restrictiveness: Very safe.**

A valid world position must keep each coordinate within a magnitude of 512.

**Reason / tradeoff:** Allow larger coordinates when useful, but first check map, movement and rendering assumptions that currently depend on the smaller world.

[Implementation starting point](../../packages/spatial/src/geometry.ts).

Original recommendation: **Review**.

## LA138

**Current — source rechecked 2026-10-19 · Restrictiveness: Very safe.**

A spatial map admits 1–32 walkable surfaces and 1–16 named height levels. At most 256 physical blockers are allowed **in total across terrain cells whose authored definitions include solid geometry and explicit blocking shapes**; these are not two independent 256-entry allowances. Each box of a compound obstacle counts toward that same total; one object ID cannot hide additional physical-query work. The terrain contribution is not limited to rock. Static decorative scenery has its separate SP07 limit and does not add physical support or blocking.

**Reason / tradeoff:** The selected first-playable world and complete square camp require 137 represented physical pieces before its separate roof; the source world already uses 126. The 256-piece allowance preserves their actual terrain and camp geometry, with complete-query refusal above it. Qualification of the expanded construction, collision/navigation and native/server performance workload remains required; capacity is not a speed claim. [Current integration/evidence](../verification/first-playable-world/2026/2026-10-24-occupied-camps-and-reclamation.md#occupant-exit-comparison-integration-checkpoint).

[Implementation starting point](../../packages/spatial/src/validation.ts).

Original recommendation: **Expand**.

## LA139

**Current after spatial/cadence integration · Restrictiveness: Safe.**

The existing authored-geometry guard allows at most 16,384 accumulated integer XZ-grid sites across support patches. This remains a conservative map-admission envelope; it is no longer the size of a constructed navigation graph. Recast's actual query/worker bounds are [SP01](#sp01).

**Reason / tradeoff:** Retain the admitted geometry envelope until larger-map preparation, memory and perception are qualified. The legacy implementation name `maxGraphNodes` does not imply lattice routing remains installed.

[Implementation](../../packages/spatial/src/validation.ts).

## LA140

**Removed during spatial/cadence integration · Restrictiveness: — (superseded).**

The 32,768-expansion lattice-search budget is removed with that planner. Recast now uses a 4,096-node query pool and explicit incomplete/budget outcomes under [SP01](#sp01). No-route remains distinct from incomplete computation.

## LA141

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

A computed walking path may contain at most 2,048 points.

**Reason / tradeoff:** Allow longer journeys through suitable path processing rather than storing or searching indefinitely without a work budget.

[Implementation starting point](../../apps/server/src/navigation/backend.ts).

Original recommendation: **Review**.

## LA142

**Removed during spatial/cadence integration · Restrictiveness: — (superseded).**

The eight lattice endpoint connectors within 1.6 metres are removed with the old planner. Current nearest-polygon search uses 0.3 m horizontal and 0.2 m vertical half-extents, with physical support identity rechecked. See [SP02](#sp02); this approximation cannot authorize snapping to another floor.

## LA143

**Current — source inspected 2026-10-06 · Restrictiveness: Very safe.**

The search for a place to stand near an interaction target clamps its sampling radius to between 1 and 12 world units.

**Reason / tradeoff:** Make approach-point sampling respect the intended interaction reach without allowing an uncontrolled search over a huge area.

[Implementation starting point](../../packages/domain/src/spatial.ts).

Original recommendation: **Review**.

## LA144

**Removed at original audit; not reverified · Restrictiveness: — (removed).**

**Former limit, now removed:** A world can store at most 16 flight routes, each with 2–32 waypoints.

**Reason / tradeoff:** Removed the sixteen-flight-route and thirty-two-waypoint ceilings. At least two points, valid movement parameters and clear flight corridors remain required.

[Implementation starting point](../../packages/spatial/src/types.ts).

Original recommendation: **Completed removals**.

## LA145

**Current — source inspected 2026-10-18 · Restrictiveness: Very safe.**

A flight route's speed cannot exceed 1 world unit per simulation second, climbing cannot exceed its total speed, and waypoint waits cannot exceed 86,400 seconds.

The supported route family explicitly loops, lands finitely or joins another
route at the same mid-air point. Finite terminal landing has zero waypoint wait
and retained supported rest; an optional return must start at that actual perch.
Grounded handoff uses landing/resumption instead of a mid-air join. These current
family meanings preserve one physical path and prevent teleporting or restarting
a loop during settling. They add no route-count or waypoint-count ceiling.
[CTR03–CTR04](../maintainers/combat-and-threat-responses.md) retain danger-driven
aerial selection and complete qualification. Arbitrary free flight remains
outside this finite family.

Native response connections are admitted as at most **63 exact targets**, reserving
one retained flight within the shared 64-candidate preparation envelope. Missing
graph coverage stays distinct from a blocked or unexposed connection. Ground and
air share the complete danger/clearance comparison; an airborne point has no
invented floor and cannot complete settling.

**Reason / tradeoff:** Review speed and wait ceilings as flight-mechanic choices, preserving valid motion calculations when they change.

[Implementation starting point](../../packages/domain/src/spatial-state.ts).

Original recommendation: **Review**.

## LA146

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

A walkable surface must have positive thickness no greater than 32 world units.

**Reason / tradeoff:** Preserve valid collision geometry and check whether larger authored structures genuinely need a higher thickness allowance.

[Implementation starting point](../../packages/spatial/src/validation.ts).

Original recommendation: **Review**.

## LA147

**Current after spatial/cadence integration · Restrictiveness: Medium.**

Geometry retains a 0.00001 numerical tolerance and 0.015 m support/seam comparison. Final movement arrival allows a 0.02 m residual; no actor is teleported across that residual. These are numerical tolerances, not placement snapping. [SP02](#sp02) records the independent navigation approximation and body skin.

**Reason / tradeoff:** Avoid repeated tiny corrections while preserving swept collision, support identity and distance accounting.

[Implementation](../../packages/spatial/src/types.ts).

## LA148

**Removed during spatial/cadence integration · Restrictiveness: — (superseded).**

Four terrain samples per horizontal metre are replaced by exact crossed-cell traversal, including conservative diagonal-corner rejection. Swept round-body obstruction and exact named support checks remain separate. This removes gaps between samples rather than widening passable terrain.

[Implementation](../../packages/spatial/src/geometry.ts).

## LA149

**Current — source inspected 2026-10-06 · Restrictiveness: Safe.**

The sight-query cache admits up to 128 observer entries per immutable map and up to 512 target entries per admitted observer. It compares copied positions, body heights and the observer’s current range/eye height before reuse. Overflow computes exact results without evicting every established entry during a dense scan; these are cache-entry limits, not audience or visible-target limits. Mutable maps do not use this cache.

**Reason / tradeoff:** Keep the cache-size bound because it limits reusable computation, not which beings or objects can be seen.

[Implementation starting point](../../packages/domain/src/perception.ts).

Original recommendation: **Keep**.

## LA150

**Removed — delivered hearing model; source inspected 2026-10-06 · Restrictiveness: — (superseded).**

The former binary 0.65 transmission gate no longer determines hearing. The installed acoustic model uses received sound level, background/listener floor and separate detection, partial-speech and clear-speech thresholds. A positive transmission ratio below 0.65 can still yield audible speech; zero blocks the direct path. [HR01–HR02](hearing-and-speech.md#hr01--acoustic-model-and-tuning) own the replacement tuning and complete-audience contract.

**Reason / tradeoff:** Obstruction attenuates a sound instead of applying an unrelated fixed Boolean cutoff. This finite direct-path model does not claim room acoustics, diffraction or physical calibration.

[Acoustic calculation](../../packages/domain/src/acoustics.ts) · [Listener projection](../../packages/domain/src/perception.ts).

Original recommendation superseded by the delivered hearing model; preserve this ID for removal history.

## LA151

**Current — source inspected 2026-10-06 · Restrictiveness: Very safe.**

The item-handling policy permits reach up to 10 world units and pickup duration up to 3,600 game seconds.

**Reason / tradeoff:** Review these as authored interaction rules, with movement and action-duration validation preserved.

[Implementation starting point](../../packages/domain/src/item-handling.ts).

Original recommendation: **Review**.

## LA152

**Current — source inspected 2026-10-06 · Restrictiveness: Medium.**

The finite native falling family uses acceleration **0.04 metres per game-second squared** and terminal downward speed **3 metres per game second**. It integrates displacement to a supporting surface; without support, a destination below **−16 metres** throws an unsupported-world error rather than deleting the actor or inventing a landing. This is narrower than the general ±512 coordinate-validation envelope and is not a universal gravity model.

**Reason / tradeoff:** These are current finite-family assumptions, not generic software resource caps or a complete falling/impact system. [SW07.3](../maintainers/spatial-world.md#sw07--dynamic-obstacles-conflicts-and-support-loss) retains the broader ground/support-loss and consequence work; expansion must reconcile the world-owned rules and supported geometry rather than merely raising the numbers.

[Implementation starting point](../../packages/domain/src/flight.ts).

Original recommendation: **Review**.

## QU01

**Reported · Restrictiveness: Safe.**

Spatial query radius: **10,000 world units**.

**Reason / tradeoff:** Bound search extent; independent geometry-position bounds still apply.

## SP01

**Current, source-inspected during integration · Restrictiveness: Safe.**

The ordinary movement coordinator owns one navigation worker with at most six body-profile meshes and one active message; its pending queue contains at most 64 admitted actor tasks. An active message combines at most 64 routes for matching body profiles without splitting an animal's complete comparison. Boundary alternatives remain separate. Overflow remains saved/pending. Each query has 4,096 nodes, at most 12 candidate interaction destinations and 2,048 output/corridor points. The worker has a 128 MiB V8 old-generation JavaScript heap limit and a 20-second watchdog; neither is a total process-memory or end-to-end latency bound. Failed/incomplete work is explicit, not proof of unreachability. Native replanning allows two attempts. One completed reply may await mutation-lane admission, retrying publication after one real second without recomputing navigation. Shutdown drains retirement/publication. Prepared world creation uses a separate bounded worker owner under [WC-L13](world-creation.md#wc-l13--prepared-empty-creation-targets), so this is not an application-wide one-worker ceiling.

**Reason / tradeoff:** Bound CPU/memory and retain admitted intent. Required preparation pauses native time for the whole world while preserving prior debt; region-local blocking is unimplemented. These operating bounds are not latency/capacity certification. [Navigation owner](../../apps/server/src/navigation/coordinator.ts), [backend](../../apps/server/src/navigation/backend.ts), [contract](../../archive/07-technical-architecture/spatial-world-runtime.md#navigation-preparation).

## SP02

**Current · Restrictiveness: Medium.**

Recast uses 0.08 m horizontal / 0.05 m vertical cells, 64-cell tiles, contour error 0.1, 0.2 m candidate height projection, 0.01 m body skin and zero physical step height. Exact supports and full-body sweeps validate proposals. Direct cross-surface requests try checked endpoint support changes, then checked straight walking with exact final-support validation and the existing 2,048-point bound; [PX01](../verification/first-threat-encounter.md#px01-integrated-encounter--october-6-2026) removed a demonstrated false refusal without widening the 0.2 m projection tolerance or any collision limit. Same-support string pulling considers at most 24 future points per pass. Larger simplification work or coarser rasterization is not permission to cross geometry.

Native grounded movement can use up to half the body skin for an existing shallow contact when the step goes along or away from a solid. A standing check uses the same margin so the next step stays available. The moving body still keeps at least 0.005 m of clearance over the step.

**Reason / tradeoff:** Practical worker preparation with continuous placement and demonstrated narrow-passage calibration; broader geometry/profile qualification remains SW17. [Calibration contract](../../archive/07-technical-architecture/spatial-world-runtime.md#movement-calibration).

## SP03

**Changed — NP02 supersedes the separate object cache · Restrictiveness: Safe shape bound; see NW16 for sensory growth.**

The former static-object cache retained at most **256 observers** per immutable map/target set; overflow computed complete results and never truncated an audience. NP02 removes that separate implementation and its retention ceiling, sharing the privately owned sensory source/observer collection instead. [NW16](native-work.md#nw16) owns its current bookkeeping and uncapped population-dependent retention. Pose, eye/range, target membership/height/position and geometry still invalidate reuse; names and recognition remain live. Round-body shape reuse is unchanged at **32 body shapes**, with solid shapes weakly keyed.

**Reason / tradeoff:** The old 256-observer ceiling bounded a second derived cache. Removing its repeated target comparison/grid construction avoids duplicate preparation and gives object visibility the same phase/fork invalidation owner as other sources. The shared collection still grows with participating roots/observers; this does not qualify dense retained memory. The shape ceiling continues to bound reusable collision shapes. [Sensory owner](../../packages/domain/src/encounter-cache.ts), [shape adapter](../../packages/spatial/src/rapier.ts), [NP02 evidence](../verification/perception-reaction-intake.md#np02-sensory-preparation--october-3-2026).

## SP04

**Current — integrated PW08 implementation · Restrictiveness: Safe correctness boundary.**

Sight sampling and sight-crossing prediction consume the same body-height fractions from the perception owner. Reusing certain crossing results requires immutable map/definition identity and copied current sense/body/participation dependencies; mutable or unproved geometry clears the cache. Path equivalence uses the existing 10⁻⁹ motion tolerance at the union of remaining path breakpoints. [NW15](native-work.md#nw15) owns retained-pair growth and pruning; [native interval contract](../simulation-time.md#native-interval-contract) owns reuse semantics.

**Reason / tradeoff:** A cache miss costs recomputation; stale reuse could lose a brief sighting or contact. No new sensory, time-horizon or population limit is introduced.

## SP07 — Public static scenery

**Current · Restrictiveness: Medium.** A public spatial layout admits at most **4,096** static artwork instances. IDs/appearance keys use the existing safe 120-character identifier family, seed is a safe integer, foot coordinates have the existing **512-metre** magnitude bound, and positive width/height are at most **512**. Duplicate IDs and malformed geometry are rejected at construction/load. Decorative surrounding soil continues the border planes by **13 metres** for the current renderer, covering the forest artwork without granting supported destinations; a world with no ground surfaces emits no ground mesh. These bounds prevent unusable GPU transforms and unbounded cold asset/node work; they are not a measured maximum graphics capacity. The current client supports finite trusted artwork generators, omits unknown keys and gives scenery no physical/action authority. No arbitrary asset URL, code or external loader is admitted. [Contract](../spatial-world.md#static-scenery), [native/browser evidence](../verification/wilderness-expansion.md). Reconsider count/asset grouping with a concrete larger authored scene and measured setup, draw, shadow and lifecycle costs.

## SP08 — Static named places and private Known places

[CP04](../spatial-world.md#static-named-places-and-known-places) separates travel to remembered ground from fresh discovery. The marker requirement below describes current movement.

**Current — PX03, reviewed October 6, 2026 · Restrictiveness: Medium supported family; safe read bounds.** Static named places use a supported physical point, a currently perceptible landmark and an authored arrival radius. A missing, carried or retired marker leaves the authored site inactive, preserves valid current-format storage and grants no new exposure or movement. Moving interiors and procedural regions remain unsupported. This replaces batch 04’s proposed PX-L02 with a physical/evidence contract rather than a second navigation engine. Expand when a selected useful journey requires a moving or changing place, preserving identity and event-time evidence.

**No total-place or retained-memory cap.** Known places returns **20** latest retained observations per page. Search reuses the existing **2,000**-row metadata scan allowance and continuation; the UI/HTTP query accepts **200** characters and reuses up to **8** prefix words of **64** characters. Filtering precedes body hydration, and continuation reaches later places. These are application-consumption bounds, not a guaranteed database I/O ceiling: PostgreSQL planning depends on statistics, and fresh bulk data can cause a wider metadata scan before selecting the bounded page. The [query evidence](../verification/useful-discoveries.md#query-workload) records both cases; [PF08](../maintainers/performance.md#pf08--long-lived-worlds-hot-state-and-checkpoints) retains mature-history/planner qualification. Normal commits refresh only changed place identities through the scoped observation index. The October 6 review batches **250 observer/place pairs** across observers rather than issuing two statements per observer. Explicit history-wide eligibility changes enumerate **250** place identities per page through the same update batches; they may inspect the actor’s retained metadata, never hydrate all historical bodies. These numbers bound a request or maintenance batch, not stored knowledge. The list cannot grant live/unseen details, disputed-location movement, or hidden contents.

Place label/observed location labels accept **160** characters; authored descriptions accept **2,000** characters. Saved item observation text uses the existing inspection boundary. The October 6 review reads place metadata in bounded pages and batches their correction sources separately, preventing underestimated table statistics from multiplying whole-actor joins. Selected correction metadata is reused for body hydration. These integrity/display bounds preserve usable current-format records, not a limit on authored world population. Story admission and frequency remain with [narration](narration.md), and retained experience with [memory](../memory-architecture.md). [Contract](../spatial-world.md#static-named-places-and-known-places) · [Live reader](../../native/game-server/src/player_http/known_places.rs) · [Measured scope](../verification/useful-discoveries.md).
