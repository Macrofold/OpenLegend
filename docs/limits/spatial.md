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

## Scaling playable landscapes

**Selected design, implementation pending.** No fixed game-wide quota on land area, scenery, obstacles or journey length. Each world still defines its actual extent. Today the checks below **are enforced**. Treat unmeasured allowances as provisional. Format and precision constraints still apply until the representation changes. [Development samples for faster iteration](../worlds/base/landscape.md#regional-development-sample) select workloads only. A sample’s dimensions and population must never supply engine admission checks or action rules.

| Current restriction                                                                                                                                  | Disposition and evidence needed to retire it                                                                                                                                                                                                                                                                                                                                                                                               |
| ---------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| [LA136](#la136) · 2–256 rows and columns                                                                                                             | Remove the upper bounds once preparation, storage, visibility, travel and client loading handle larger extents. Keep valid grid dimensions and complete rows. Check the two-point minimum against interpolation before supporting thinner grids.                                                                                                                                                                                           |
| [LA137](#la137) · ±512 m                                                                                                                             | Replace the absolute position cap with checked, representable positions and valid support where required. Verify precision at far edges and across joins. Separate size, radius, reach and height checks sharing this number before widening coordinates.                                                                                                                                                                                  |
| [LA138](#la138) · 282 supports, 16 levels, 400 blocking pieces                                                                                       | Remove total counts as game rules. Check complete local geometry even for stacked floors, dense construction and compound objects. Bound actual preparation and query memory. Never drop a piece to fit.                                                                                                                                                                                                                                   |
| [LA139](#la139) · 65,536 support sites                                                                                                               | Retire the former planner’s proxy after bounding real allocations and traversal of support patches. Overlapping supports count separately today.                                                                                                                                                                                                                                                                                           |
| [SP10](#sp10) · 16,384 horizontal map plots                                                                                                          | Independent of LA139. Require distinct finite plot edges and [representable indices](../../native/simulation/src/geography.rs) on each axis, even for tiny plots. Bound observation and map reads by coverage. Check a huge face, sparse empty pages and mixed-age evidence per level.                                                                                                                                                     |
| [Recast generation](../../native/game-server/src/spatial/recast/generator.rs) · 16,384 horizontal tile columns, highly restrictive at regional scale | Both full builds and [local preparation](../../native/game-server/src/spatial/recast/generator/columns.rs) can refuse the whole grid. Separate addressable extent from resident work. Prove tile references, border clearance, raster height range and complete contributor sets before changing representation. The current raster fits 8,191 height steps and a saturated contributor list is ambiguous. Never install clipped geometry. |
| [SP07](#sp07--public-static-scenery) · 12,288 public art records                                                                                     | [Main](../../packages/domain/src/worlds/base/landscape.ts) ranks the original meadow within its 4,096 placements. The [ridge](../../packages/domain/src/worlds/base/ridge.ts) adds seeded stands independently. Measure preparation, transfer and display before increasing density. [Validation](../../packages/spatial/src/validation.ts) rejects oversize input. Client-only blades do not count.                                       |
| [SP01](#sp01) · 1–6 navigation profiles per [release](../../scripts/rust-game-server-navigation.ts)                                                  | Both [release](../../native/game-server/src/spatial/release.rs) and [planner](../../native/game-server/src/spatial/recast.rs) limit distinct radius, height and slope combinations. Bound preparation and resident bytes per active profile. Check cold selection and refusal before expansion. Never approximate clearance to fit more species.                                                                                           |
| [SP01](#sp01), [SP02](#sp02), [SP10](#sp10) and [LA141](#la141) · 4,096 search nodes and 2,048 path points                                           | Retain bounded work per search and stored result. Qualify longer trips, queues, profile preparation and exact continuation before retuning. An incomplete search cannot prove impossibility or optimality.                                                                                                                                                                                                                                 |

Apply the [limit rule](README.md#entry-structure) to each replacement. Record units, consumer, workload, observed cost or failure, reason for the value, excluded case, overflow behavior and retest trigger. Mark estimates **provisional** until measured. Keep format, precision, permission and resource protections. Refuse unsupported input before committing effects, or yield incomplete work through its owner. Update [E06](../maintainers/limits-audit.md#e06) and the affected entries with [SW20 evidence](../maintainers/spatial-world.md#sw20--playable-procedural-landscapes).

## LA136

**Current · Provisional for the [regional development sample](../worlds/base/landscape.md#regional-development-sample).**

The spatial terrain validator accepts rectangular maps with 2–256 rows and 2–256 columns, with matching tile-array dimensions. This bounds the terrain grid, not an independently supported 512-metre-wide navigable map; LA137 is a separate coordinate guard.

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

**Current · Provisional for the [regional development sample](../worlds/base/landscape.md#regional-development-sample).**

A spatial map admits 1–282 walkable surfaces and 1–16 named height levels. At most 400 physical blockers are allowed **in total across terrain cells whose authored definitions include solid geometry and explicit blocking shapes**; these share one allowance. Each box of a compound obstacle counts toward that same total; one object ID cannot hide additional physical-query work. The terrain contribution is not limited to rock. [Low walls](destructible-environment.md#nrd-l21--600-sections-of-low-wall-in-one-world) stop nobody from walking, so they have their own limit. Static decorative scenery has its separate SP07 limit and does not add physical support or blocking.

**Reason / tradeoff:** [South Ridge](../worlds/base/landscape.md#regional-development-sample) uses 216 triangular and 58 rectangular ground planes plus two lookout surfaces. The provisional allowance retains six spare surfaces. This adds work to support scans and seam checks. The independent site budget still applies. General qualification remains open under [SW20.1](../maintainers/spatial-world.md#sw20--playable-procedural-landscapes).

The selected first-playable world and complete square camp require 137 represented physical pieces before its separate roof; the source world already uses 126. Seed 73 starts with 105 pieces on ordinary Main and 244 on South Ridge. The provisional 400-piece allowance leaves Ridge 156 more pieces for construction, comparable to Main’s 151 under the former 256-piece allowance. Queries still refuse incomplete geometry. A [319-piece layout opened on Mac](../../art-direction/studies/2026-12-17-main-outdoors/south-ridge.md#packaged-mac-evidence). Construction, collision, navigation and native/server performance still need verification at 400 pieces. The planned [solid, cuttable trees](destructible-environment.md#nrd-l01--trees-within-reach-are-real) don't fit: Main has 232 trees in reach and South Ridge has 971. [NRD01](../maintainers/destructible-environment.md#nrd01--technical-design-for-shared-rules-and-real-trees) must settle this allowance first. [Current integration/evidence](../verification/first-playable-world/2026/2026-10-24-occupied-camps-and-reclamation.md#occupant-exit-comparison-integration-checkpoint).

[Implementation starting point](../../packages/spatial/src/validation.ts).

Original recommendation: **Expand**.

## LA139

**Current · Provisional for the [regional development sample](../worlds/base/landscape.md#regional-development-sample).**

The existing authored-geometry guard allows at most 65,536 accumulated integer XZ-grid sites across support patches. Count the full bounding rectangle for each half, including shared sites (61,661 total on South Ridge). This remains a conservative map-admission envelope; it is no longer the size of a constructed navigation graph. Recast's actual query/worker bounds are [SP01](#sp01).

**Reason / tradeoff:** Retain the admitted geometry envelope until larger-map preparation, memory and perception are qualified. The [map observation budget](#sp10) counts horizontal plots separately.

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

**Current · Restrictiveness: Medium.** [Ordinary approaches](../../native/game-server/src/spatial/approach.rs) sample the supported target foot and a one-metre lattice within a horizontal box of half-width `clamp(reach, 1 m, 12 m)`. Exact 3D reach still applies. This limits the footprint to at most 25 × 25 lattice samples per intersecting support. Narrow usable strips and more distant feet for long reach may be missed. [Offline source](../../packages/domain/src/spatial.ts)

**Experiment A · Qualification open.** After the lattice, try at most one continuous approach sample per intersecting support along the direction of travel to cover gaps between lattice points. This keeps the same extent. The sampling radius does not bound the count of intersecting supports or the number of targets a caller evaluates. With S nearby supports, up to `626S + 1` samples per target precede selection. The indexed reservation funds candidate collection and sorting before the [SP01](#sp01) page bound applies. Measure clustered targets and stacked supports before adopting the [sampler](../projects/walk-to-interact-tech-design.md#geometry-and-order).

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

**Historical TypeScript coordinator · Restrictiveness: Safe at integration.**

The ordinary movement coordinator owns one navigation worker with at most six body-profile meshes and one active message; its pending queue contains at most 64 admitted actor tasks. An active message combines at most 64 routes for matching body profiles without splitting an animal's complete comparison. Boundary alternatives remain separate. Overflow remains saved/pending. Each query has 4,096 nodes, at most 12 candidate interaction destinations and 2,048 output/corridor points. The worker has a 128 MiB V8 old-generation JavaScript heap limit and a 20-second watchdog; neither is a total process-memory or end-to-end latency bound. Failed/incomplete work is explicit, not proof of unreachability. Native replanning allows two attempts. One completed reply may await mutation-lane admission, retrying publication after one real second without recomputing navigation. Shutdown drains retirement/publication. Prepared world creation uses a separate bounded worker owner under [WC-L13](world-creation.md#wc-l13--prepared-empty-creation-targets), so this is not an application-wide one-worker ceiling.

**Reason / tradeoff:** Bound CPU/memory and retain admitted intent. Required preparation pauses native time for the whole world while preserving prior debt; region-local blocking is unimplemented. These operating bounds are not latency/capacity certification. [Current native preparation](../../native/game-server/src/spatial.rs), [backend](../../apps/server/src/navigation/backend.ts), [historical contract](../../archive/07-technical-architecture/spatial-world-runtime.md#navigation-preparation).

**Rust structural detours · Performance qualification open.** A work approach can offer at most 24 stances over two pages of 12. The current families generate at most 16. Each candidate can query the opening mesh once and the derived mesh once. Charge both, and retain the candidate’s actual search status. Build only on a deferred scoped detour. One installed world can hold one derived mesh and run one cold build at a time. Build scratch is funded separately and dropping an idle store reclaims its full Wasm heap. The [offline fixture](../verification/editable-shelters.md#standalone-rust-generator) retained 64 MiB for the derived query. Compare ordinary input, shared-world holds and retained bytes before adopting the policy or selecting tile-local rebuilds. [Design and experiments](../projects/navigation-around-built-structures-tech-design.md#acceptance-and-experiments)

**Experiment B · Qualification open · Restrictiveness: Medium.** [Ordinary interactions](../projects/walk-to-interact-tech-design.md#finite-work-per-search) share the existing work allowance of two pages of 12 distinct choices to reach alternatives behind nearer disconnected feet while bounding detour work. At most 24 candidate route probes and 48 mesh queries per search, excluding retries and mesh preparation. A remaining eligible foot makes a negative search incomplete. This provisional allowance can still miss a useful stance. [AC04.6](../maintainers/action-capabilities.md#ac046--walking-into-reach) requires separate cost and correctness comparisons before adoption. [Limits review E09](../maintainers/limits-audit.md#e09)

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

**Current · Restrictiveness: Medium.** A public spatial layout admits at most **12,288** static artwork instances. IDs/appearance keys use the existing safe 120-character identifier family, seed is a safe integer, foot coordinates have the existing **512-metre** magnitude bound, and positive width/height are at most **512**. Duplicate IDs and malformed geometry are rejected at construction/load. Decorative surrounding soil continues the border planes by **13 metres** for the current renderer, covering the forest artwork without granting supported destinations; a world with no ground surfaces emits no ground mesh. These bounds prevent unusable GPU transforms and unbounded cold asset/node work; they are not a measured maximum graphics capacity. The current client supports finite trusted artwork generators, omits unknown keys and gives scenery no physical/action authority. No arbitrary asset URL, code or external loader is admitted. The optional [scanned meadow](../../apps/unreal/Source/OpenLegend/Private/OpenLegendScenery.cpp) tries up to 128 plants per saved patch and 380,000 per rebuild, thinning proportionally. The renderer culls the small scanned grasses and flowers beyond 53 m. These provisional work limits bound setup and distant drawing in the 3× sample. They exclude the separate ford, shoreline and horizon passes. The [distant mountains](../../apps/unreal/Source/OpenLegend/Private/OpenLegendHorizon.cpp) use a separate provisional budget of 176 trees, favouring stands on visible slopes. Recheck drawing cost and silhouette together. [Contract](../spatial-world.md#static-scenery), [native/browser evidence](../verification/wilderness-expansion.md). Reconsider count/asset grouping with a concrete larger authored scene and measured setup, draw, shadow and lifecycle costs.

## SP08 — Static named places and private Known places

[CP04](../spatial-world.md#static-named-places-and-known-places) separates travel to remembered ground from fresh discovery. The marker requirement below describes current movement.

**Current — PX03, reviewed October 6, 2026 · Restrictiveness: Medium supported family; safe read bounds.** Static named places use a supported physical point, a currently perceptible landmark and an authored arrival radius. A missing, carried or retired marker leaves the authored site inactive, preserves valid current-format storage and grants no new exposure or movement. Moving interiors and procedural regions remain unsupported. This replaces batch 04’s proposed PX-L02 with a physical/evidence contract rather than a second navigation engine. Expand when a selected useful journey requires a moving or changing place, preserving identity and event-time evidence.

**No total-place or retained-memory cap.** Known places returns **20** latest retained observations per page. Search reuses the existing **2,000**-row metadata scan allowance and continuation; the UI/HTTP query accepts **200** characters and reuses up to **8** prefix words of **64** characters. Filtering precedes body hydration, and continuation reaches later places. These are application-consumption bounds, not a guaranteed database I/O ceiling: PostgreSQL planning depends on statistics, and fresh bulk data can cause a wider metadata scan before selecting the bounded page. The [query evidence](../verification/useful-discoveries.md#query-workload) records both cases; [PF08](../maintainers/performance.md#pf08--long-lived-worlds-hot-state-and-checkpoints) retains mature-history/planner qualification. Normal commits refresh only changed place identities through the scoped observation index. The October 6 review batches **250 observer/place pairs** across observers rather than issuing two statements per observer. Explicit history-wide eligibility changes enumerate **250** place identities per page through the same update batches; they may inspect the actor’s retained metadata, never hydrate all historical bodies. These numbers bound a request or maintenance batch, not stored knowledge. The list cannot grant live/unseen details, disputed-location movement, or hidden contents.

Place label/observed location labels accept **160** characters; authored descriptions accept **2,000** characters. Saved item observation text uses the existing inspection boundary. The October 6 review reads place metadata in bounded pages and batches their correction sources separately, preventing underestimated table statistics from multiplying whole-actor joins. Selected correction metadata is reused for body hydration. These integrity/display bounds preserve usable current-format records, not a limit on authored world population. Story admission and frequency remain with [narration](narration.md), and retained experience with [memory](../memory-architecture.md). [Contract](../spatial-world.md#static-named-places-and-known-places) · [Live reader](../../native/game-server/src/player_http/known_places.rs) · [Measured scope](../verification/useful-discoveries.md).

## SP09

**Restrictiveness: local single-file admission where bodies conflict.** Local priority applies only to walkers competing for the same physical space. An occupied exit, closed gate or insufficient clearance can prevent passage for any duration. Original activity deadlines and player cancellation still apply. A selected single-file entrance admits conflicting crossings in turn. Ordinary movement at an unmarked opening still checks bodies. A voluntary routed walker can try the two sides of a local obstruction. The return tries its original foot, then at most one checked point on its first remaining leg if someone occupies that foot. These local checks avoid searching for distant alcoves. A tight unmarked gap can stay blocked. These bounds protect physical reach, voluntary control and passage order. They give no walker a right to displace another.

There is no world or passage queue size cap. Keep wait state with the eligible movement and consider nearby bodies and intersecting passages through spatial indexes. The work and temporary storage can grow with the number and shape of conflicting paths in one place. The design uses the existing native work and memory budgets and preserves every relevant contender when those budgets require continuation. Rechecking an unchanged stationary wait should be cheap. Footsteps require neither a navigation mesh rebuild nor a paid decision. Compare clear ground, sustained local contention and added distant actors before adopting further indexing or caching. Capacity and speedup remain unmeasured. [Design and qualification](../projects/ground-movement-conflicts-tech-design.md) · [SW07.2](../maintainers/spatial-world.md#sw07--dynamic-obstacles-conflicts-and-support-loss)

## SP10

**Ground travel and map sharing · Experimental, scale unmeasured · Restrictiveness: Medium.** [Navigation](../features/navigation/README.md) and [SW05](../maintainers/spatial-world.md#sw05--ground-navigation-and-scoped-route-discovery) retain [SP01](#sp01) search protections and [SP09](#sp09) occupancy. A pending or incomplete comparison cannot certify a fastest or impossible route.

- The [bundled profile](../worlds/base/navigation.md#ground-travel-and-map-sharing) provisionally spans 0.50–1.15 times ordinary pace on its listed passable ground, preserving firm ground. These are tuning choices to make footing change a journey, with no universal speed cap. Compare shortcuts, mixed crossings, handoffs and real arrival times before tuning.
- Start with one targeted alternative per relevant comparison. This limits delay and repetitive decisions at the expense of seeing every combination of preferences. Honor all mandatory conditions. Zero speculative travel toward a new destination prevents wrong-way steps. Retain [direct steering and authorized playback](interface.md#unreal-client-qualification). Measure the cost for short clicks.
- A 5.12 m square per level and one active remembered layout per plot trade fine partial discovery for useful directions. One visible face can span a level. Its full plot grid must fit the separate 16,384-plot budget so tiny plot sizes cannot cause unbounded enumeration. A grounded spoken reference conveys the full shareable plot to each understanding listener. Keep precise targets and visit credit separate. Compare [smaller and larger plots](../features/navigation/tradeoffs.md#how-much-one-description-should-reveal) before committing to scale.
- The provisional 10 game minutes of quiet or one game hour since the first pending edit combine unobserved changes without losing a state someone learned. This avoids a permanent version per hammer blow and limits delay during sustained work. Immediate observation and movement override batching. An unneeded old layout can go without evicting anyone's active knowledge.

**Rust search bounds · Experiment.** [Weighted search](../projects/ground-navigation-routing.md#3-search-and-certify) starts with the [Rust provider's](../../native/game-server/src/spatial/recast.rs) 4,096 search nodes and 2,048 path points. Charge all labels including distance-constrained alternatives against that node pool per search. Share the search across interchangeable goals within SP01's two pages. One requested alternative gets the same allowance. Up to three samples per positive portal overlap retain middle and near-edge choices without enumerating a continuous edge. Check a flat 20 × 20 field with one convex piece per tile and a disconnected goal. Its 760 internal edges at three samples have 4,560 possible nodes when split by arrival side versus 2,280 when equivalent sides share one. These are counts before start and goal, not measured search costs. Compare reachability, narrow passages, travel time and exhaustion with and without sharing. Report budget exhaustion as incomplete. The single cold build and byte-funded workspace protect live play. No dedicated heap per actor. [Playback limits](interface.md#unreal-client-qualification) remain separate.

**No fixed count or age cutoff** on explored plots, shared versions still needed, or the number of distinct plots mentioned within permitted speech. Growth depends on people, explored levels, different ages of knowledge, construction density, references and listeners. A single route or note can hide substantial work finding candidates, evaluating crossings and updating listeners. Keep search, preparation, history reads and retention subject to the existing work, memory and speech protections. Under pressure distinguish waiting or incomplete work from fictional failure. Never silently drop a listener's knowledge, change the route ranking or expose a newer version. [Isolated comparisons](../projects/ground-navigation-tech-design.md#qualification-before-adoption) remain open.
