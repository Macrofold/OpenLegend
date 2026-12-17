# Authoring and presentation: limits and constraints

[Feature contract](../ui-design-brief.md) · [Implementation work](../maintainers/TODO.md) · [Tracking rules](README.md) · [Change backlog](../maintainers/limits-audit.md)

Values describe the stated baseline, not approved future targets. **Reported** means the merged implementation report (2026-09-26, `c133000` / `a90d411`); **Historical** means the original audit and needs code recheck. Ratings describe restrictiveness, not correctness or measured capacity. New rationale is an engineering assessment unless an authored decision is explicitly identified.

For current behavior follow the [Rust routes](../../native/game-server/src/player_http.rs), [protocol](../../packages/protocol/src/index.ts) and [Unreal coverage](../projects/unreal-engine-5-migration-coverage.md#player-and-tool-destinations). TypeScript host entries describe the earlier browser game. Look up retired filenames under `apps/server/src/` at [the conversion baseline](../maintainers/native-simulation-core-coverage.md#full-server-conversion-inventory).

## LA179

**Current · Restrictiveness: Medium.**

[Changing speed](../../native/game-server/src/player_http.rs#L439-L467) requires God mode and creator access. [Available speeds](../../apps/server/src/world-control-display.json) are **0.5×, 1×, 3× and 8×**. [Rust](../../native/game-server/src/game_clock.rs) scales admitted active elapsed time by the [installed world’s base ratio](../../scripts/rust-game-server-view.ts#L43) and selected speed. [Base](../../packages/domain/src/worlds/base/time.ts) uses **60 game seconds per real second**. That ratio requires no particular number of integration steps and does not establish sustainable speed. [Elapsed-time ownership](../simulation-time.md) covers pause, barriers and unadvanced time.

**Reason / tradeoff:** Treat these as game-speed presets and measure how much simulation work the server can complete before offering faster choices.

The TypeScript host used the same [configured ratio](../../apps/server/src/config.ts) in `world-service.ts`.

Original recommendation: **Review**.

## LA197

**Current — source inspected October 6, 2026 · Restrictiveness: Medium.**

The [Node configuration](../../apps/server/src/config.ts) accepts ports 1,024–65,535 and world-generation seeds 1–2,147,483,647.

**Reason / tradeoff:** Keep valid configuration ranges unless a concrete deployment or reproducible-world requirement needs values outside them.

These ranges describe configuration inputs. OS port privileges and native seed representations are separate.

Original recommendation: **Keep**.

## LA205

**TypeScript host — source inspected October 6, 2026 · Restrictiveness: Safe.**

The invention-job repository defaults to **50 records** and accepts a selected page size of **1–50**. The person-memory editor uses **100 records**, with a **101-row** lookahead over eligible awareness, memory and summary sources. The SQL page is tied to the current storage generation; its caller rechecks current private-inspection authority. These are record-count bounds, not total payload or preparation-time bounds. The memory editor’s resident fallback sorts its available entries before slicing; it is not a complete cold-history substitute. Other player memory/history views use their own page sizes.

**Reason / tradeoff:** Keep pagination so large histories remain available without loading them all at once.

Invention pages use `store.ts`, memory pages use `memory-repository.ts`, scope checks use `world-service.ts` and the fallback uses `person-memory-page.ts`. See the [Rust person editor](../../native/game-server/src/player_http/person_editor.rs) for current reads.

Original recommendation: **Keep**.

## LA206

**TypeScript host — source inspected October 6, 2026 · Restrictiveness: Safe.**

The stored-event editor returns **100 events** and queries **101** to detect continuation. The ordinary history read defaults to **40** and clamps its selected page size to **1–100**. These distinct readers retain their own audience, timeline, ordering and cursor checks; the person-memory editor and owner memory browser are not the same route.

**Reason / tradeoff:** Keep paginated history access and make the next page available whenever additional records exist.

TypeScript host `history.ts` and `http.ts`. See [current history access](#la207).

Original recommendation: **Keep**.

## LA207

**Current. Restrictiveness: Safe (live snapshot only).**

The [live view](../../native/game-server/src/player_view.rs) selects from the newest 512 perceived events and [projects](../../native/game-server/src/player_events.rs) at most 30 conversation entries and 60 journal entries. These feed captions, overhead notices and Trade’s recent conversation. Reply outcomes appear in the signed recent-job display and the original request’s receipt. [Events](../../native/game-server/src/player_http/event_history.rs) supports paging, time seek and search. Story and the installed promise list have separate cursors ([HR06](hearing-and-speech.md#hr06--history-paging-and-growth)).

Keep live updates small while preserving older permitted history. The proposed [Plans reader](../technical/goals-and-intentions/player.md) also pages independently. Coalesce refreshes behind one active read per reader to bound redundant work. Search and active reminders can grow beyond one page. [CPL08–09](first-playable-cooperation.md#cpl08--retained-history-preparation-and-operating-work) cover that work.

Original recommendation: **Replace** — delivered through the durable history routes.

## LA211

**Browser — source inspected October 16, 2026. Restrictiveness: Safe.**

The browser composer allows 1,000 UTF-16 code units for a direct AI reply request and 1,500 for other speech. The optional item mention contributes a visible name-only prefix within that total. Over-limit combined text is refused before sending, with the draft and removable mention retained. Neither draft storage nor sending truncates text. Recipient, mode and mentioned-item drafts are distinct. The October 16 change preserved the route limits.

**Reason / tradeoff:** Keep editing and submission consistent while making the cost of the optional item prefix visible. Removing the mention frees its characters without deleting the player's words. [Conversation contract](../ui-ux/chat-and-invention.md) and [current evidence](../verification/game-interaction-redesign.md) distinguish the implemented guard from native-IME and assistive-device qualification.

[Speak and private drafts](../../apps/client/src/ui/world-composer.tsx) · [Rust direct reply admission](../../native/game-server/src/npc/speech.rs#L97) · [Unreal submission](../../apps/unreal/Source/OpenLegend/Private/OpenLegendPlayer.cpp#L2054).

Original recommendation: **Expand**.

## LA212

**Browser — source inspected October 6, 2026 · Restrictiveness: Safe.**

The browser’s World Agent composer and invention-purpose field allow **2,000 characters**. Rust retains `/api/world-agent/messages` for existing-recipe reuse with up to 2,000 UTF-16 code units after trimming. [Live authoring is deferred](#iw02--invention-workspace). This UI/route envelope does not define all authoring tool, question-answer or candidate limits; those belong to [the invention inventory](inventions.md).

**Reason / tradeoff:** Align these input allowances with downstream authoring validators so accepted text does not fail later because another limit is smaller.

[World Agent composer](../../apps/client/src/ui/world-agent-session.tsx) · [Invention-purpose UI](../../apps/client/src/ui/inventions.tsx) · [Rust reuse route](../../native/game-server/src/player_http/inventions/reuse.rs).

Original recommendation: **Expand**.

## LA213

**TypeScript host — source inspected October 6, 2026 · Restrictiveness: Safe.**

The direct native **say** command accepts **1–1,500 characters**. The **350-character** check belongs to the direct **goal** command, which replaces the actor’s goals; it is not a private-thought command. Model-generated speech, structured goal operations and person editing retain their separate schemas and limits.

**Reason / tradeoff:** Identify the operation actually constrained before changing a limit. A direct-goal envelope must not be applied to private memories or used as evidence that model thought text has the same bound.

[Domain admission](../../packages/domain/src/kernel.ts) · TypeScript command envelope in `world-service.ts`.

Original recommendation: **Expand**.

## LA214

**TypeScript host — source inspected October 6, 2026 · Restrictiveness: Safe.**

The person editor allows an 80-character name, 2,000-character description, 1,000-character personality and 4,000-character backstory.

**Reason / tradeoff:** Expand descriptions when useful while preserving clear total character-data and model-input allowances.

Editor schema in `http.ts` · [Domain person editing](../../packages/domain/src/god-tools.ts) · [Human form](../../apps/client/src/ui/god-tools.tsx). These are person-editor fields, not permission to include all authored private text in another actor’s model context.

Original recommendation: **Expand**.

## LA215

**Current — source inspected October 6, 2026 · Restrictiveness: Very safe.**

Under [AG14](../maintainers/agent-agency.md#ag14--personal-intentions-and-remembering-to-act), apply goal input limits to the relevant edit or seed batch. Editing one page must never replace unseen goals.

The person creation form permits **8 selected traits** and **8 initial goals**; the person editor’s replacement goal list also permits **8**, with **500 characters per goal**. These authoring envelopes do not define every native goal operation or a lifetime limit on learned techniques, experiences or character development.

**Reason / tradeoff:** Allow richer authored characters without forcing every trait and goal into every model request.

[Native creation](../../native/simulation/src/runtime/person_creation.rs) · [Person editing](../../native/simulation/src/runtime/person_editor.rs) · [Domain tools](../../packages/domain/src/god-tools.ts).

Original recommendation: **Expand**.

## LA216

**TypeScript host — source inspected October 6, 2026 · Restrictiveness: Safe.**

The generic memory/event editor envelopes permit **20,000-character text**, **100 referenced entity IDs**, and **1,000 source IDs** on summaries or **1,000 audience IDs** on events. These fields are not interchangeable. The native edit boundary still rejects forbidden speech, identity, evidence and unresolved-commitment changes; fitting the envelope and holding creator permission do not grant a new disclosure or correction capability.

**Reason / tradeoff:** Ensure legitimate large-group events and their explanations can be edited without losing who participated or who perceived them.

Editor schemas in `http.ts` · Edit preparation in `history-edit.ts` · [Current memory contract](../memory-architecture.md).

Original recommendation: **Expand**.

## LA217

**TypeScript host — source inspected October 6, 2026 · Restrictiveness: Liberal.**

One owner request can edit up to 10,000 memory/event records, subject also to the editor HTTP request's 1 MiB size limit.

**Reason / tradeoff:** Measure and bound total editing work rather than assuming the large entry count alone makes a batch safe.

Batch schemas in `http.ts` · [Editor request bytes](multiplayer.md#la163) · Edit preparation in `history-edit.ts`. The envelope does not qualify a 10,000-record workload or bypass per-record expected-content, private-data and dependency checks.

Original recommendation: **Review**.

## LA218

**TypeScript host — source inspected October 6, 2026 · Restrictiveness: Safe.**

Save labels allow **80 characters**, person-memory editor entry identifiers **200**, and that editor’s `before` cursor **240**. The **300-character** identifier belongs to **narration regeneration**, not a general inspection-request ID. Character/history cursors and inventory/discovery cursors have different envelopes ([PB04](#pb04), [IW01](#iw01--inventory-task-workspace)); none of these numbers is a universal identifier length.

**Reason / tradeoff:** Keep labels readable and ensure identifiers fit consistently through every endpoint that stores or reads the same record.

Route schemas in `http.ts`. [Rust narration regeneration](../../native/game-server/src/player_http/history.rs#L44-L49) separately limits the narration ID to 300 UTF-16 code units and the request ID to 120 ASCII characters.

Original recommendation: **Expand**.

## LA221

**Current — source inspected October 6, 2026 · Restrictiveness: Safe.**

A rendered ground-item pile uses only its first 12 item types, at most 3 decorative copies per type and 18 decorative pieces total.

**Reason / tradeoff:** Keep decorative geometry small while showing the pile's real contents and quantities through the item interface.

[Implementation starting point](../../apps/client/src/art.ts).

Original recommendation: **Keep**.

## LA222

**Current — source checked 2026-10-04 · Restrictiveness: Safe.**

The browser retains visual entries for only 128 remembered beings or objects.

**Reason / tradeoff:** Keep visual memory manageable while ensuring rendering cleanup does not imply that the character forgot the corresponding game information. Remembered fire imagery now also retains its last-permitted illumination; the same eviction removes that remembered light. Fresh observation replaces its remembered state, and scope/timeline changes clear it. No hidden live source data is sent. [Presentation](../world-presentation.md#motion-and-depth).

**Selected replacement; implementation open:** [SPX-L03](stealth-player-experience.md#spx-l03--historical-scene-decorations) reuses the 128-entry display ceiling but requires explicit eligible historical records, clear age/uncertainty, no live target authority and no remembered illumination, shadow, sound or motion. [SPX01/SPX03/SPX07](../maintainers/stealth-player-experience.md) owns delivery and qualification. The retained-light behavior above is the current baseline, not the selected honest-perspective target.

[Visual-memory owner](../../apps/client/src/scene.ts) · [Light selection](../../apps/client/src/world-presentation.ts).

Original recommendation: **Review**.

## LA223

**Current — native/browser checked October 3, 2026 · Restrictiveness: Safe.**

Over-character status messages show at most 3 temporary notices, lasting 4 seconds and cut to 240 characters. Accepted gesture notices (2026-09-28) share these bounds; a burst beyond three per character keeps only the newest, and the gesture stays in perceived Events. Permitted numeric drift feedback aggregates within a fixed four-second window, rounded to two decimal places, rather than extending one accumulating notice forever. Attributes configured for committed-effect feedback instead show each permitted actual damage/healing event separately; routine Food/Energy drain remains silent under its installed presentation policy. Categorical changes name their new value. Injured visible bodies keep a separate 54×4 CSS-pixel health bar; full health remains displayed for four seconds after an observed change. Visibility/timeline changes reset comparison baselines. [Behavior and evidence](../verification/embodied-feedback.md).

**Reason / tradeoff:** Keep brief overhead messages while providing important full explanations in the appropriate panel or history.

[Implementation starting point](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/character-status.tsx).

Original recommendation: **Keep**.

## LA224

**Current — source inspected October 6, 2026 · Restrictiveness: Safe.**

The over-character status manager’s set of seen event identifiers shrinks from **more than 600** to its newest **300** entries. This is local notice deduplication, not a global browser history limit or the storage boundary for speech and memories.

**Reason / tradeoff:** Keep notification deduplication memory bounded, recognizing that very old repeated event deliveries may be announced again.

[Character-status owner](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/character-status.tsx).

Original recommendation: **Keep**.

## LA225

**Removed by the retained on-demand policy — functional checks pass; short comparison improves results, October 15, 2026 · Restrictiveness: Deliberate interaction cost.**

The former quick-action interface showed up to **3 contextual suggestions** and **3 saved pins**, activated with 1–3. The authorized on-demand policy removes that bar and its saved assignments/activation behavior, replacing it with **Actions** opening the complete permitted catalogue. There is still no corresponding action-count ceiling on complete discovery. Existing stored local assignments are unused, not migrated into a second interface. [PG03 evidence](../verification/player-clarity-ui.md#pg03--action-discovery-and-commitments--october-3-2026) remains a historical exact-tool-pin observation.

**Reason / tradeoff:** Stop constructing and checking suggestions and pin candidates on every world update. Players lose one-key saved actions and automatic suggestions; explicit self, target, item and recipe menus retain the supported choices. [PF16.62](../maintainers/performance.md) records passing native/HTTP/browser checks and a short matched graphical benefit; sustained 3× speed and smooth-frame acceptance remain open.

[Current interaction owner](../ui-ux/world-interaction.md#current-ordinary-action-menu) · [Action launcher](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/main.tsx).

Original recommendation: **Review**; superseded by the measured-cost on-demand policy.

## LA226

**Current — source inspected October 6, 2026 · Restrictiveness: Safe.**

Collapsed diagnostic value previews shorten each string to **240 characters** plus an ellipsis and display up to **4 eligible object fields**, excluding null fields and `receipt`, `schema` and `requestId`. Arrays show a count rather than all members. These are preview rules, not a recursive aggregate byte limit, saved-diagnostic retention policy or assurance that capture retained every original field.

**Reason / tradeoff:** Keep previews brief while allowing the user to inspect or copy the full saved data.

[Diagnostic value preview](../../apps/client/src/ui/diagnostics.tsx) · [Capture and retention limits](observability.md).

Original recommendation: **Keep**.

## LA227

**TypeScript host — source inspected October 6, 2026 · Restrictiveness: Safe.**

The native World Agent session owner initializes its conversation title from the first **60 characters** of the opening text when the title is absent; the earlier **36-character** description is obsolete. A temporary main-screen notice clears after **6 seconds**. Title initialization, notice display and durable conversation/error records are separate concerns.

**Reason / tradeoff:** Keep compact titles and temporary notices without deleting the underlying conversation or important error information.

Session title in `world-authoring.ts` · [Main-screen notice](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/main.tsx).

Original recommendation: **Keep**.

## LA228

**Current — zoom limit changed November 1, 2026 · Restrictiveness: Medium.**

Both clients clamp zoom to **4–15**. Tilt below horizontal ranges from **4–75 degrees** in Unreal and **25–75 degrees** in the browser. In the browser, a manual pan first clamps each input delta to **±1,000 viewport pixels**, then converts it using zoom, viewport height, pitch and yaw; those are not metre-per-command bounds. Only that manual-pan path clamps horizontal focus to **−64–192**. An explicit finite focus point is accepted without those coordinate clamps. The October 16 camera revision removes level selection and its floor shortcuts; physical support and camera focus remain separate. These presentation controls neither move the actor nor grant sight outside its permitted projection.

**Reason / tradeoff:** Choose camera bounds that fit the actual authored world and viewport rather than only the starter map. Mike halved the zoom-out limit from 30 to 15: wider views were GPU-bound at 30 fps on the measured Mac, because the scenery in view grows with the square of the zoom ([SW18.18](../maintainers/spatial-world.md#sw18--world-presentation-delivery), [evidence](../verification/wide-view-frame-rate.md)). At the default browser tilt, zoom 15 shows about 53×48 m of ground in a 16:9 view, most of the original clearing but about a sixth of the 128×112 m Main; no view now shows all of Main at once. A stored preference above 15 restores as 15.

[Browser camera](../../apps/client/src/world-camera.ts) · [Unreal camera](../../apps/unreal/Source/OpenLegend/Private/OpenLegendCamera.cpp).

Original recommendation: **Review**.

## LA229

**Current — source inspected October 6, 2026 · Restrictiveness: Safe.**

The renderer adds at most 0.1 seconds to its animation clock for one frame.

**Reason / tradeoff:** Keep protection against visual jumps after a stalled frame without changing the server's authoritative simulation time.

[Scene animation clock](../../apps/client/src/scene.ts). Suspended presentation returns before advancing this clock; authoritative movement and game time retain their own owners.

Original recommendation: **Keep**.

## LA230

**Current — source inspected October 6, 2026 · Restrictiveness: Medium.**

The bundled wilderness’s Food and Energy use **0–100 percent**. Its Health definition has a nominal 0–100 schema, but the installed points-based health projection uses each actual body's maximum (for example 36 points for the stag and 72 for a bear). Numeric meters project their authored or native body range and unit; categorical attributes project their defined values, and missing values stay explicitly unknown. Special native implementations retain their own interpretation and validation. Probability, confidence and social-value constraints belong to their respective native families, not one blanket body-value range.

**Reason / tradeoff:** Preserve each field’s actual meaning and authored range. UI normalization, editing and explanatory text must consume the current definition rather than force another world’s meter into wilderness physiology.

[Bundled definitions](../../packages/domain/src/worlds/base/attributes.ts) · [Attribute projection](../../packages/domain/src/world-modules.ts) · [Configured body services](state-effects.md#st17--passive-meters-and-configured-body-services).

Original recommendation: **Review**.

## QU11

**TypeScript host — implemented 2026-09-28 · Restrictiveness: Medium.**

The private-mind subject pickers (knowledge notepads and creator-authored feelings) search the inspected character's subjects on the server: every currently recognized visible person plus every subject that character has notes about. The former cap of the **first 40 visible people** is **removed**. Results come in pages of **40** with a fenced continuation cursor (at most 2,048 characters, shared with [PB04](#pb04)); queries are at most 120 characters and debounced by [QU15](#qu15). A search request makes one in-memory pass over that character's current sightings and note subjects with no independent cap on either count and no storage read. Paging is keyed by (status, label, ID): entries can appear, leave or move to a later status group between pages as sightings change, so a person can come back on a later page; the picker lists each person once. A changed query, scope or world generation restarts the search. When a search finds no one, a status line under the field says so, because the fixed first choice keeps the list itself non-empty.

**Reason / tradeoff:** Every permitted subject is reachable without sending an unbounded list on each mind load. Search and ordering use only the character's own labels (learned given names or species descriptions), never global names, so a query cannot reveal who an unnamed stranger is. Identical labels such as “a person” are distinguished only by status and distance. Measure large crowds or note collections before caching sorted candidates. The [browser picker](../../apps/client/src/ui/subject-picker.tsx) uses the [Rust subject reader](../../native/game-server/src/player_http/notes/subjects.rs). The earlier reader was `continuity-view.ts`.

## QU12

**Reported · Restrictiveness: Safe.**

Inventory/character cursors restart after relevant state changes; they are not stable historical snapshots.

**Reason / tradeoff:** Restart after invalidation to avoid stale authority/state; callers must handle restarts.

## QU15

**Reported · Restrictiveness: Safe.**

UI search debounce: **150 ms**; departure fade: **0.4 seconds**; displayed numeric feelings: **3 decimal places**.

**Reason / tradeoff:** Reduce query churn and visual noise; rounding is display-only.

## HV01

**Current — implemented 2026-09-28 · Restrictiveness: Safe (display only).**

The world hover card previews at most the first **8** item stacks of a pile, followed by “+N more · Look closer lists all N”. It flips and clamps to stay at least 12 px inside the viewport, is at most 320 px wide (long names truncate) and renders above the HUD because it follows the pointer and ignores pointer events. Stored contents, the projected `EntityView.contents`, In view inspection and the searchable Pick Up pullout are not capped.

Holding Command prepares and displays the exact contextual action through one scoped catalogue read. Its label, permitted consequence facts and current refusal reason appear without the ordinary hover delay; text wraps within the existing width so the selected action can be read before commitment. A pending read cannot queue a click, and a changed action cancels the captured gesture. Ordinary item-stack previews retain their eight-row bound.

The ordinary world hover label and silhouette outline begin after **200 ms** over the same selectable target and fade over **80 ms**; reduced motion keeps the delay and removes the fade. These are pointer-feedback timings, not simulation clocks. One hovered target uses two canvas-sized color textures and one mask depth target, reused across target changes; no per-entity outline framebuffer exists. Leaving/cancellation/replacement or permission loss releases the current mask copies. The latest timing replaces the previous 300 ms delay and 250 ms fade; the outline has 0.42 strength with a five-sample soft edge. The brief delay suppresses fly-by noise while the fast fade makes deliberate hovering responsive. [Contract](../world-presentation.md#selection-and-hover), [current hover evidence](../verification/embodied-feedback.md#browser-playthrough) and [earlier visibility evidence](../verification/character-visibility.md).

**Reason / tradeoff:** A pointer-following card cannot scroll, so an unbounded list overflowed the viewport at edges and rebuilt every row on each pointer update. The complete lists stay one action away. Eight rows matches the pullout convention of eight visible rows before scrolling. Measured complete-list costs at 1,001 stacks (production build): In view detail 130–190 ms to commit; Pick Up pullout 438 ms to open and 109–268 ms per search keystroke. No virtualization yet; reconsider if ordinary play produces piles of hundreds of stacks or these costs rise. [Evidence](../verification/player-clarity-ui.md#bw11--very-large-piles), [world-hover.tsx](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/ui/world-hover.tsx).

## PB04

**Reported · Restrictiveness: Safe.**

Character-view cursor: **2,048 characters maximum**.

**Reason / tradeoff:** Bound serialized request/record fields and validation work; exact length is a chosen envelope, not a population limit.

[Implementation starting point](../../packages/protocol/src/index.ts).

## VP01

**Current after spatial/cadence integration · Restrictiveness: Medium.**

Ordinary see-through reveal draws eligible subjects over scenery. People, animals and ordinary objects still obscure subjects behind them. Currently perceived selected targets always receive foreground presentation, with no radius/strength preference restriction. Current server projection and the existing sight-focus picking restriction still apply. This supersedes the earlier rule that allowed the effect over every obstruction, protecting character readability. One color-free protection submission accompanies each eligible character silhouette; no target-by-occluder CPU query matrix or new target count cap is introduced. [Contract](../world-presentation.md#see-through-reveal), [evidence](../verification/character-visibility.md).

See-through presentation supports off, player-only and nearby authorized targets (default nearby). Radius is 2–12 m, default 6; strength is 0.2–0.95, default 0.7. The UI offers even-metre radius presets and 0.35/0.7/0.9 strength presets. Preferences belong to the account and survive gameplay rewind. Held Option temporarily uses all currently observed targets at **0.95 strength**, bypassing the local radius/mode only while held; focus loss, UI input, cancellation or suspension restores preferences. No count cap hides eligible targets and no target-by-occluder CPU scan is added; draw cost grows with currently visible target meshes and screen coverage. They grant no new bodily sight or knowledge. Lighting selects up to eight nearby currently observed or last-permitted remembered lit stations in Detailed or two in Economy, each with an eight-metre visual range; while the sun is weak, all selected stations cast dynamic shadows into the same shared atlas. Those shadows fade out as daylight (0 at night, 1 at the sun's highest) rises from **0.1 to 0.4** and fade back in as it falls; above 0.4 a station casts no shadow and its six shadow views are not drawn. With the base world's 06:00–18:00 day the fades run about 06:23–07:34 and 16:26–17:37, roughly 70 real seconds each at the ordinary 60:1 clock. A freshly observed unlit state, remembered-source eviction or scope/timeline reset removes the corresponding light; mere loss of sight retains its last-observed illumination. Absence from the current entity list alone does not distinguish removal from occlusion. Unseen fuel or motion is not consulted, trading exact hidden light evolution for continuity under the [accepted presentation policy](../world-presentation.md#sprite-lighting). This supersedes eight illuminating sources with one shadow caster because secondary lights passed through walls/floors. The intermediate four-source Detailed limit is expanded following measured shadow submission optimizations. Repeated eight-fire baselines did not reproduce the earlier 27.84 ms GPU result; it is no longer treated as an inherent capacity limit. Eight sources share the unchanged atlas, trading per-source map detail for broader occluded illumination. [Current 3× evidence](../verification/eight-fire-three-times.md) records workload-specific capacity and remaining tails. Unselected fire artwork stays emissive. Selected sources get a 1 m distance-priority bias to avoid admission churn; evicted sources and sources last observed unlit are excluded first. Quality changes reselect immediately, including while paused. Selection still scans the retained scene images and sorts qualifying lit-source candidates before taking the selected quality’s count. This includes current projected entities plus at most [LA222](#la222) remembered images; that visual-memory limit is not a bound on the currently observed population or the total source-preparation cost.

The renderer uses one framebuffer pixel per CSS pixel, with device pixel ratio capped at one. A 1920×1080 canvas renders at 1920×1080 in both quality modes; the unconditional 0.8 canvas scale is removed at the owner’s request. This increases pixel work by 56.25% for the same window versus that prior scale; it is a workload ratio, not a predicted frame-time increase. Larger windows remain supported without a new resolution cap, but require separate capacity evidence.

Detailed uses clustered PCF5 with a 2048-pixel shared atlas, fire intensity 2.8, height offset 0.8 m and normal bias 0.025. Clustered lights use the shared atlas rather than a per-light resolution. Sunlight retains its 2048 map, 40 m distance and 0.04 normal bias; it uses PCSS with spread 0.015, 16 blocker-search samples and eight filtered samples and the engine's capability fallback to PCF. The selected survival atmosphere uses sun intensity `1.08 × daylight` and ambient RGB `(0.35, 0.40, 0.50) + daylight × (0.05, 0.04, −0.02)`. The retained brighter atmospheres use `1.2 × daylight` and ambient RGB `(0.50, 0.56, 0.68) + daylight × (0.08, 0.06, −0.06)`. The sun is disabled below daylight 0.001 in every atmosphere. Fire RGB is `(1, 0.64, 0.33)`. Economy is the default for a new device preference; existing selections persist. [Source-based measurements](../verification/source-based-starting-study.md#complete-scene-measurements) and [atmosphere evidence](../verification/small-subject-art-and-atmosphere.md) retain the actual profiles, initial-load and wider-device gaps. These are visual approximations, not a physical photometric/sky model.

Economy selects PCF5 for the sun and PCF3 for clustered local shadows, with a 2048-pixel sun map and a 1024-pixel shared local atlas. The sun's former 1024 map undersampled small foliage at ordinary framing; increasing only this map costs an additional 12 MiB of 32-bit depth storage while retaining the smaller local atlas and two-fire limit. PCF5 uses nine hardware comparison fetches rather than PCF3's four. Detailed PCSS blends four neighboring depth comparisons per filter sample (32 depth reads plus 16 blocker reads), with at least a 1.5-texel filter radius; a missed blocker search uses four central comparison reads. Separate blocker depths and current geometry/contact remain intact. These choices reduce thin-edge jumps without inflating every light's map. Economy still trades local-light coverage, local map detail and sun contact-hardening softness for lower graphics cost. The existing local preference store owns this per-device choice; it is independent of account visibility preferences and saves. Supported PlayCanvas setters release replaced maps.

Lit forward material configurations prepare at most four quality × sun-present/absent programs (the current program and up to three counterparts), shared by the engine cache. Material copies retain the scene’s actual sun description, including while disabled. This trades some shader setup/cache cost for avoiding first-use compilation during ordinary quality and day/night changes; it adds no draw, texture, light or geometry budget. No general stutter-free deadline or unbounded background preparation queue is introduced. Newly encountered variants, immediate switches and driver/context behavior still require qualification.

Sprite casters retain the full-resolution alpha-tested front and add a shallow relief behind it. Inference uses at most 48 samples along the longest image dimension, conservative occupancy at alpha 24/255, Manhattan distance to transparency, two-cell depth quantization and depth of 0.75 times that distance normalized by grid width. Thin details stay shallow; equal-depth faces merge. The grid bounds inference to 2,304 cells and a conservative upper bound of 14,018 triangles per unique texture (ordinary assets are much smaller); source-alpha reading still scales with source pixel count. Geometry is generated lazily per texture/frame, shared by its instances, retained across inactive frames and released with its texture/appearance. One shared two-triangle front plane serves sprite reveal so the back cannot reveal itself. Contact padding is derived from the union of opaque pixels across asset frames (alpha at least 24/255), rather than authored per-image anatomy. There is no extra total caster-count cap: work scales with authorized entities and rendered scenery. Mesh assets use their geometry; fire/ground-grass imagery adds no caster. This supersedes the initial 19-variant compound profile cache (up to 448 triangles per body), which mismatched camera-facing art. The subsequent zero-thickness sheet was replaced by this derived relief to retain an edge-on shadow. It still follows camera orientation and cannot supply anatomical or camera-independent volume. Sprite normal bias is oriented toward each light for a two-sided sheet; mesh bias remains unchanged. General generated model loading and directional artwork remain separate asset capabilities.

Compatible sprite shadows group within 16 m XYZ cells, approximately a local light diameter. There is no per-cell caster cap or omitted member: conservative union bounds trade some extra vertex work for fewer driver submissions. Four/eight/sixteen-metre comparisons selected sixteen on the measured workload. Buffers grow to a power-of-two instance capacity (21 floats per instance); empty groups release resources, and source/scene disposal owns cleanup. Frames/transforms are refreshed every render, without a shadow-cache lifetime or stale-pose allowance. Artwork caches use the same procedural type/name/seed inputs, not a new authored metadata requirement.

Instanced scenery (trees, shrubs, grass) groups by appearance and shadow casting within **8 m** square cells. Each cell is one draw per model part that the camera, the sun and every face of a selected fire's shadow cull as a single box. This supersedes 16 m tree/shrub cells, which drew whole stands of 30,000-triangle firs outside the view or a fire's 8 m range. On the starting world, 8 m cells submit 15–27% fewer triangles at zoom 4–20 (9% at zoom 30) and 37% fewer in the camp fire's shadow, for 82–340 more draws and up to about 0.8 ms more CPU submission per frame; GPU time fell 5–9% at zoom 4–20 and 1–3% at zoom 30 on the measured Mac. 6 m and 4 m cells removed little more geometry for up to 760 more draws. The picture is unchanged; there is no per-cell instance cap. [Evidence](../verification/wide-view-frame-rate.md).

The sun evaluator consumes projected world-authored daylight boundaries and elevation; [base-world daylight](../worlds/base/time.md#daylight-presentation) owns the bundled preset and rationale. One phase supplies the tilted circular direction and existing sine daylight curve. There is no artificial minimum elevation or shadow-length clamp: near-horizon shadows can extend beyond the existing 40 m shadow distance as sunlight fades. Received clock updates bound progression: the renderer interpolates ordinary samples over 50 ms and then holds the exact last received value. Discontinuities apply immediately; a forward delta exceeding `max(1, 0.25 × baseRatio × speed)` simulation seconds counts as a jump. This allows ordinary publication jitter while keeping save/time changes immediate. No sunlight is extrapolated beyond received time. Calendar, latitude, seasons, varying sun color and moonlight are not implemented. The installed daylight policy is the existing seam for another environment's daily arc.

**Reason / tradeoff:** Adjustable local legibility and bounded graphical work. These are presentation approximations, not physical light/sense rules or measured GPU capacity. Quality-dependent source counts with occlusion and set retention replace the earlier eight-source/one-shadow policy. The daylight fade, Mike's November 1, 2026 choice, trades daytime fire occlusion for the cost of drawing it: by day a selected fire's light passes through walls and floors within its 8 m range. Outdoors that is lost in sunlight, and no starting-world fire has a wall or floor in range. Before fires can burn under roofs or beside interior walls, keep those stations' shadows by day, for example whenever a structural surface lies within range. A world without a daylight policy keeps full daylight, so its fires never cast shadows. Alpha-derived relief preserves the front image and adds inferred edge-on volume at a higher triangle/setup cost than a sheet; it trades away the initial camera-independent proxy orientation. The sprite-specific bias can soften very close shadow contacts from other objects. Local PCF lacks contact-dependent softness. The daily orbit improves time-of-day cues without an astronomy subsystem or extra shadow pass. [Shadow evidence](../verification/shadow-quality.md) records matched Metal and software-renderer workloads on one Mac, not universal low-end capacity. [Presentation contract](../world-presentation.md), [implementation](../../apps/client/src/world-presentation.ts), [preferences](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/ui/world-visual-settings.tsx).

## IW01 — Inventory task workspace

**Current — redesigned interaction implemented 2026-10-04; final qualification pending · Restrictiveness: Safe.** [UIUX08](../maintainers/ui-ux.md#uiux08) replaces routine destination discovery with an explicitly opened object beside belongings. Each side retains current-container search and one bounded page, with no total inventory cap. [UXL06/07/09/10](ui-ux.md#uxl06) own the grid, single-external-container and continued-work bounds. The remaining storage/recipient discovery owner returns at most **40 choices** after examining at most **200 candidates** per response, using permitted direct children and the observer’s received current body records. It is used for explicit activity-supply and recipient choices, not to require a destination selection for each ordinary item move. Continuation distinguishes incomplete discovery from no matches; unavailable reads cannot certify an empty search. Owned-contents index reconstruction, reading current-facet records and sorting eligible received body IDs, and native admission for a selected bag are separate work, so these numbers do not bound total query latency or transfer work. The shared picker can choose permitted storage for a camp task without moving anything or offering to a recipient. NP04 adds a declared activity mode for visible distant dropped bags: appearance/location only until current admitted inspection. Exact refresh and explicit Approach reuse the same disclosure owner. Role pages use the same 40/200 envelope, a 160-character query and a 3,000-character opaque cursor; private traversal IDs remain sealed and scope-bound. Selected identities remain independent of page membership. Ground materials come only from the current character-inspected page; own materials traverse permitted nested possessions in bounded windows. This is a discovery scope, not a larger native stock allowance. [October 3 evidence](../verification/camp-life.md#np04--camp-supply-discovery-october-3-2026) records cold versus warm work separately.

Quick move captures the exact inspected available quantity; reserved units remain where they are. The ordinary Move control uses the other open collection directly. A requested amount, split or drop retains an exact draft and uses its native action; Offer remains a separate consent-based recipient flow. No all-belongings search, bulk transfer, loadout preset or trading transaction is implied. Comparison uses native characteristics and the actual equipped counterpart with matching meanings and units, without a synthetic total score or invented unknown values. Existing contents bounds remain under [QU03–QU04](objects.md#qu03). World containers show at most 16 actually inspected lots; Next, First, reinspection and nested Open use existing native inspection commands and uncertain-result recovery. Search and grouping never include uninspected remainder stock.

Inventory opens expanded by default; World Agent retains optional expansion. The expanded width remains **792 CSS pixels**, clamped to available scaled width minus **184 pixels**, with the existing **336-pixel** compact floor. Ordinary panel widths retain their existing defaults. The inventory's two collections adapt to the workspace's actual width while retaining both endpoint names; the [browser verification matrix](../projects/parallel-batch-01-playable-week-tech-design.md#verification-plan) samples short/narrow/enlarged layouts rather than defining new device support limits. Selection and exact quantity drafts survive hiding and layout changes within the same private owner. New access invalidates read evidence and disables stale actions; changing the account, actor, world or save timeline cannot carry a draft into another destination. Exact unresolved commands use a separate native recovery scope and remain blocked until their result is known.

PW10's October 2 shared-layout consumer also tracks usable height: at most 600 logical pixels after interface scale uses the existing single active sheet, as does the existing width trigger below 720 logical pixels. This replaces width-only selection of the docked layout, which clipped the activity's Start/Stop controls at 1,024×600 and enlarged scale. Resizing into the sheet keeps the panel containing keyboard focus active; if browser movement loses focus, the same connected visible control regains it without overriding a different focused control. It preserves text size, panels and private drafts; it is an adaptation trigger, not a minimum supported device size or a new row/content cap. The tradeoff is one visible panel at a time in short windows. [Implementation plan](../projects/parallel-batch-01-playable-week/camp-activities.md#engineer-3-implementation-plan--october-2-2026) and [dated evidence](../verification/camp-life.md#engineer-3--containers-and-chosen-activities-october-2-2026) keep this scoped fix separate from PW04 qualification.

**Reason / tradeoff:** Improve the concrete camp task without hiding rows or inventing unsupported transaction semantics. Current query scopes and continuation remain under [objects](objects.md); broader search must acquire an indexed, permission-aware contract before claiming completeness. This scoped PW10 layout evidence does not complete PW04 performance/browser acceptance; its original planning baseline remains `6664144a`.

Expanding a workspace also uses more vertical HUD space until the player chooses **Compact workspace**. The panel-fit calculation accounts for that larger task surface and can temporarily remove another panel from the visible slots; Compact restores ordinary space accounting and normal slot placement. This favors a usable task workspace over retaining every prior panel alongside it. Expansion grants no additional access or mutation authority.

Explicit pages keep routine reads small while preserving access to later eligible choices. Cold-index/native-bag costs and broader search need their own evidence. [PW04 evidence](../verification/parallel-batch-01-playable-week-engineer-4.md#pw04--native-inventory-and-partial-browser-checks) covers native 250-owned/230-private-granted discovery, exact transfers and contents/offer fences through `4f86b1e1`, with partial actual layout/draft observations. Final current-server, large-content and input acceptance remains in PW04. See `inventory-view.ts` for that baseline. [Rust inventory](../../native/game-server/src/player_http/inventory.rs) · [Browser inventory](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/ui/inventory.tsx) · [Shared destination picker](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/ui/inventory-destinations.tsx).

<a id="iw02--proposed-invention-workspace"></a>

## QS01 — Quick-slot item facts

The ten hotbar slots store exact item IDs in the current character's private browser session. One explicit read resolves at most **10 IDs**, matching the displayed slots, through existing owned-possession and parent-container access checks. It returns compact identity, quantity, equipment, artwork and accessible-bag exterior facts; comparisons, packing, exposure, methods and actions remain on deliberately opened readers. Missing, moved or inaccessible objects return no body. The live view's 60-item summary window does not limit shortcut availability. Assignment reuses the inventory's bounded current-container search, paging and nested-bag navigation.

The read renews on private/control scope, history epoch, bound IDs or the compact binding revision, which covers current stock, holds, equipment, definitions and artwork, and when the active game workspace resumes. It does not scan every possession or repeat on ordinary clock/position updates. The bound limits requested facts, not native execution or inventory size; actual activation opens the current action reader. Exact binding preparation and containment-access work are not a measured latency guarantee.

[Shortcut read](../../native/game-server/src/player_http/inventory.rs#L100-L137) · [Slot count](../../packages/domain/src/object-storage.json) · [Hotbar and assignment](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/ui/gildmoss-hud.tsx) · [Inventory pages](objects.md#qu03).

## TD01 — Remembered trade item pages

The remembered-item chooser returns at most **6 rows** after examining at most **200 item-disclosure candidates** per response, with one extra SQL row for continuation. These engine-owned read bounds keep the chooser compact and bound each search window. They are independent of the bundled world's generated suggestion policy and the native **16-lot** exchange envelope. Continuation reaches older retained disclosures; a selection survives page/search changes and remains an exact remembered reference rather than a query of the other person's live stock.

The canonical SQL evidence owner supplies both pages and at most 16 exact admission references, including records outside hot memory after reopening. A compact participant/item-key index selects matching personal evidence; latest-source preparation runs once per distinct item in a page, and only selected lot fields are returned. An opaque position continuation binds current actor/access, other person, query, storage generation and private history epoch. New appends can continue older pages; correction, forgetting and restore invalidate the affected evidence scope. Database work still depends on matching retained sources; the 6/200 bounds are not a total latency or memory certificate.

The [exchange design](../technical/goals-and-intentions/exchange.md#2-allow-inspection-without-assent) applies the same paging and evidence rules to goods shown without an offer.

[Query bounds](../../apps/server/src/trade-disclosure-sql.ts) · [Read owner](../../native/game-server/src/player_http/trade/disclosures.rs) · [Bundled handover policy](../worlds/base/social.md#offering-and-accepting-possessions) · [Native trade envelope](base-world.md#bw11).

## IW02 — Invention workspace

**TypeScript host evidence 2026-10-02 · final browser/stream qualification pending · Restrictiveness: Very safe for direct editing, Safe for presentation.** Rust retains inspection and existing-recipe reuse. [Live sessions, draft editing and application remain deferred](../maintainers/native-simulation-core-coverage.md#default-server-cutover-dispositions).

In the TypeScript host, [PW11](../maintainers/parallel-batch-01-playable-week.md#pw11--inspectable-and-editable-invention-workspace) supplies exact saved-work inspection for the current authoring kinds; [Batch 07](../maintainers/parallel-batch-07-playable-world-creation.md) adds the eighth, initial-world opening, with history and structural comparison. Direct structured human edits cover recipe fields supplied by installed native family metadata and supported opening fields supplied by the world-owned profile; other kinds retain conversational revision and current exact review. Changed fields without editor metadata remain accessible as scoped exact values, without a second model summary or invented mechanical claim. Revision history and reviews for one exact draft/revision return **20 entries** with **21-row lookahead** and explicit continuation; they do not scan the latest session review page to infer that an old revision has no review.

The server rejects new human Save, Prepare, review decisions and Apply while that session has an active or recovering turn or unanswered question. Read-only inspection, native Preview and Check remain available when current disclosure permits them. Reconciliation of an earlier exact Save/Prepare/Apply receipt precedes new-mutation admission; retaining a request identity grants no new authority. Existing [session/revision/record/operation quotas](inventions.md#reviewed-authoring-and-remaining-usage) remain; no extra retained-history cap or automatic deletion.

Local editable fields and saved-work selection persist on the device under world/access/session/draft/revision scope, with explicit Keep editing/Discard on a dirty selection change. Retained fields absent from refreshed family metadata remain inspectable and block a new Save/reapplication rather than being silently dropped. Save creates a new immutable revision through the existing owner. A stale revision preserves attempted input but requires inspection and deliberate reapplication to the newer base; a saved edit needs fresh validation/review and cannot inherit another revision's approval. Native preview, checking and structured editing need no provider call. Ordinary players receive permitted learned-recipe output, materials, facts, limitations and native Craft, without creator controls.

**Reason / tradeoff:** Make corrections and comparisons practical without a parallel server draft store, paid rewrite for numeric changes, or races between two writers. A player may prepare local changes while a turn runs, but new mutations wait for the native gate to clear. Owner-described recipe/opening forms avoid pretending arbitrary policy payloads have validated human templates. [Batch 07 evidence](../verification/playable-world-creation.md#browser-interaction) qualifies the changed opening interface, without closing PW11’s separate broader interface/streaming gates. [TypeScript host evidence](../verification/parallel-batch-01-playable-week-engineer-4.md#pw11--exact-saved-work-and-native-receipt-authority) covers V2/history/receipt/gate/reopen and expiry/delayed-title revocation with `b4580543`; local-field preservation is reviewed through `51ebeafa`. [Task brief](../projects/parallel-batch-01-playable-week/invention-workspace.md) defines remaining actual browser/stream, deployment and broad accessibility qualification. Implementation: [saved-work view](../../apps/client/src/ui/world-agent-work.tsx), [structured draft editor](../../apps/client/src/ui/world-agent-draft-editor.tsx), TypeScript owner `world-authoring.ts`.

## IW03 — Creator editor layout

**Current — existing shared layout restored to the limits inventory; broader input/display qualification open · Restrictiveness: Safe for presentation.** The reusable creator editor uses at most **860 × 700 layout pixels**, constrained in each dimension to the viewport minus **24 CSS pixels**, divided by the current UI scale before scaling. Drag and resize corrections keep its rendered rectangle within an **8 CSS-pixel** edge inset when the available geometry permits. These are presentation bounds, not a minimum supported viewport or a content/record cap. The heading and action footer surround the separately scrolling content. At a container width of **560 layout pixels or less**, section controls become a horizontally scrolling strip; visible text labels collapse while icons, accessible names and title text remain; meter fields reflow. Footer controls wrap.

The invention Work list/detail uses a scaled-viewport scroll allowance of `max(180px, 100dvh / ui-scale - 180px)`; two panes appear at **700 logical pixels**. Recipe and Work actions remain in reading order instead of covering focused fields with a sticky row. [IW01](#iw01--inventory-task-workspace) and [IW02](#iw02--invention-workspace) retain the workspace and revision scopes. Meter values, ranges and permissions come from native projections under [ST17](state-effects.md#st17--passive-meters-and-configured-body-services), not these CSS dimensions.

**Reason / tradeoff:** Keep creator fields and commit controls within a scaled viewport while retaining the same edit. Horizontal navigation and content scrolling trade simultaneous information for reachable controls; collapsed labels depend on accessible names and learned symbols, so this does not establish general discoverability or assistive-device acceptance. The [recorded meter-editor observation](../verification/parallel-batch-01-playable-week-engineer-4.md#pw07--real-alternate-world-ui-final-pairing-pending) shows 366×820 rendered pixels at 390×844/130% and 1000×576 at 1024×600/130%, including retained input and explicit discard. These are historical selected-content observations, not new measurements or evidence for browser/text zoom. [UIUX03](../maintainers/ui-ux.md#uiux03) and [UIUX15/UIUX18](../maintainers/ui-ux.md#uiux15) retain complete long-content, short/narrow, keyboard/IME, assistive-device and composed-editor qualification. Reassess these layout bounds when actual content/input evidence demonstrates an obstruction; do not add content truncation to make the panel fit. [PW07](../maintainers/parallel-batch-01-playable-week.md#pw07--world-configured-survival) and PW04/PW11 retain their broader combined-editor and Work qualification; these source descriptions are not new browser evidence.

[Shared window and clamping](../../apps/client/src/ui/editor.tsx) · [Layout owner](../../apps/client/src/design-system/layout.css) · [Current creator presentation](../../apps/client/src/ui/creator-workspaces.css) · [Work layout](../../apps/client/src/ui/world-agent-work.css).

## NPV01 — Private NPC reply preview

**Backend capability retained; ordinary player preview UI retired October 16, 2026. Restrictiveness: Very safe (conservative disclosure).** The current Speak/Events interface displays final admitted speech only. The following limits describe the existing preview service and its historical qualification, not an active player transcript or the accepted NST target below. [NP05](../maintainers/parallel-batch-02-foundations-and-usability.md#np05--read-npc-replies-before-generation-finishes) previews only a complete strictly validated first operation when it is independent directed speech to the requesting player, with current clear hearing, visible observer-safe speaker attribution and active conversation membership. Its job must also lack a decision root, so eligible decision-escalation jobs do not use this path. Background/other-recipient/later-operation/partial-hearing replies and unsupported adapters wait for final admission. No partial string or first-token promise. [Evidence](../verification/npc-reply-preview.md) qualifies the configured Macrofold fast/complex route after an authorized local Jev correction. Its former transcript used only pending dots with accessible waiting information; that player surface has been retired.

Keep one volatile current snapshot per actual running attempt (plus one cleared terminal snapshot for reconnect) and one replaceable queued snapshot per authorized connection. Release prepared-world/parser closures when the attempt ends; completed or failed decoding releases its parser immediately. Reuse current operation/level/adapter limits: 16 operations, 1,200 speech characters, at most 1,000,000 decoded decision bytes; enabled invention adds at most 80,000 bytes to the level envelope for its separate bounded proposal. The incremental library parser's integrity wrapper permits depth 32 and 256 keys per object, enough for current schemas with bounded overhead. These limits are unchanged by the replacement of the custom lexer. Native stream framing permits at most 4,000,000 wire bytes and a 1,000,000-byte frame to cover escaped JSON envelopes plus final result, with no token archive. Overflow withdraws presentation and never spends on repair. Shared private delivery uses the existing 250 ms coalescing cadence, 128 KiB snapshot frame, 15-second heartbeat, 30-second blocked-consumer closure and configured connection cap ([WS01](inventions.md#ws01--world-agent-stream-delivery)). These transport bounds do not cap real speech audiences or establish server capacity.

Lifecycle changes, rather than provider chunks, publish snapshots. No durable preview table, saved draft speech or new paid request. Final schema validation, native admission and actual heard history remain authoritative; correlation uses existing public message IDs after native utterance resolution. The former player transcript geometry is preserved as historical context in [CV01](#cv01--conversation-reading-space); it no longer constrains compact Speak or Events.

**Reason / tradeoff:** The existing structured response lets the model select recipients and private operations. Closed-operation validation and current authorization reduce premature disclosure risk at the cost of latency benefit and supported situations. The historical [feature/design](../projects/completed/parallel-batch-02-foundations-and-usability-feature-spec.md#np05--read-npc-replies-before-generation-finishes) defines that preview's gate, lifecycle and acceptance. [AI execution](ai-execution.md) and [narration](narration.md) retain broader work/retention limits. Expansion to another route/caller requires its own real-provider feasibility and disclosure qualification. Parser/framing caps can expand when a supported schema exceeds them, with bounded-work evidence; their current values do not establish population capacity.

**Accepted successor; design done, runtime pending:** the [shared NPC speech feature](../projects/npc-speech-streaming-feature-spec.md) and [technical design](../projects/npc-speech-streaming-tech-design.md) settle the public expansion. Complete validated literal records can contribute approved, durably admitted words before the whole response completes. The existing caption and Events occurrence grow in place; published text is retained speech, with a fixed first-publication hearing snapshot and terminal semantic readiness. This supersedes the requesting-player, first-complete-operation and retractable-preview product restriction for the new public path; it does not reinterpret NP05 evidence as qualification. No partial JSON parser, raw-token broadcast or retired Talk hook is required. [NST01–NST10](../maintainers/npc-speech-streaming.md) own implementation and [NST-L01–NST-L09](npc-speech-streaming.md) own its new restrictions. NPV01 retains the old backend limits and historical scope above; its private delivery cadence is not the selected public speech latency target.

## CV01 — Conversation reading space

**Superseded October 16, 2026.** Compact Speak and the separate Events reader replace the player conversation dock; [current ownership](../../apps/client/src/design-system/README.md#player-speech-and-event-reading-layout) and [overhaul evidence](../verification/player-experience-overhaul.md) govern their layout. The following earlier dimensions are historical evidence, not requirements for the new surfaces.

**Historical presentation bounds — browser behavior verified 2026-10-03.** The desktop conversation dock targeted 420 CSS pixels of height, constrained by its top/bottom HUD insets. Narrow/short layouts give the conversation the sheet below the shared Game/navigation reservation (100 unscaled CSS pixels with one open panel, 148 with multiple panels at the current spacing tokens) and above the bottom range-control strip ([RG01](#rg01--perception-range-guide-display)); tight windows reserve the full remaining reading area. These dimensions follow user UI scaling. The input grows to a 64px visible envelope before its own text scrolls; there is no new message-content cap. The volume rail is 24–104px high with a 44px-wide interaction area and a 32×24px thumb. Three stops expose the existing authored speech presets, not a new hearing rule.

**Reason / tradeoff:** Fixed mode controls, volume and input leave messages as the primary reading scroller. This replaces the previous nested controls/history scroller, which preserved the input but made volume controls disappear and left too little reading space. Opening Conversation may cover part of the condition card or world; hiding it restores that space. The input envelope reserves useful message/slider space under enlarged text. Reassess the sheet/insets for measured software-keyboard or safe-area failures; do not impose a total history or draft cap.

[Current UI owner](../../apps/client/src/design-system/README.md#player-speech-and-event-reading-layout) · [Implementation](../../apps/client/src/design-system/layout.css) · [Evidence](../verification/multiplayer-entry-maintenance.md#conversation-redesign--october-3-2026).

## CV02 — Creator conversation reading space

**Current — October 16 source implementation; whole-creator/input qualification remains scoped to recorded browser evidence · Restrictiveness: Safe for presentation.** **World editor** has separate navigation, reading and composer/status rows. **Chat**, **Saved changes** and **Options** remain visible choices; the navigation scrolls locally when it cannot fit. The message box and Send control remain outside the separately scrolling **6em** status/recovery area, while the transcript uses the remaining space. The earlier **45%** footer cap was removed after browser measurement showed it resolving against its own automatic grid row and clipping the composer. Ordinary composer text grows to **6em** before its own scrolling. At viewport heights of **700 CSS pixels or less**, its envelope is **3em plus two space-2 units** and padding is reduced; this is a visible input envelope, never a draft-length limit. Long conversation titles use two displayed lines with the full title available on hover. Optional details retain the underlying reader without making its hidden controls active.

Compact desktop Create and World editor target **480 layout pixels** of panel height, moving upward only as needed within the HUD inset and the shared camera-clearance boundary. They remain expandable. Ordinary Create keeps its own Invent / Recipes / Requests navigation; the invention allowance appears on Invent and full recipe knowledge expands on demand. No count cap or automatic paid operation was added. The [current overhaul evidence](../verification/player-experience-overhaul.md) owns observed layout and remaining qualification; CSS allocations are not a guarantee that every font, language, device or software keyboard fits.

**Historical evidence, prior layout:** the October 15 integrated review repaired a native 1280×720, 100% UI case whose 28-pixel footer clipped input and Send inside 110 pixels of content. Its repaired panel measured 480 pixels tall with a 111-pixel footer. At 320×568 and 130% scale with two panels open, the October 6 controlled production-component observation retained 68.078 physical pixels of normal reading and 62.391 pixels during disconnection, a full question or pending work. Its Conversation/Work row measured 47.781 physical pixels with or without the unread cue. Those measurements qualify the earlier revision, not the new navigation and footer. [October 15 native evidence](../verification/ui-implementation-review.md#native-in-app-inspection) and [October 6 narrow evidence](../verification/game-interaction-redesign.md#narrow-controls-and-creator-reading) retain their original limits.

**Reason / tradeoff:** stable task navigation and progressive details replace changing workspace controls and large always-expanded cards. The bounded footer keeps long pending/error detail from consuming the whole reading area; it can require scrolling to reach an inactive composer. The unread cue occupies the navigation row instead of covering questions or Save answer, and keyboard focus reveals only that local strip. Reassess allocations against actual ordinary, narrow, enlarged and input-device interaction rather than imposing a history or draft cap. Player speech and Events now follow [perceived-world events](../perceived-world-events.md), separately from this owner authoring interface.

[Current UI owner](../../apps/client/src/design-system/README.md#creator-conversation-reading-layout) and [scoped styles](../../apps/client/src/ui/creator-workspaces.css).

## RG01 — Perception range-guide display

**Current — geometry native/browser checked 2026-10-03; October 14 visibility tuning browser checked · Restrictiveness: Safe for sampled presentation.** The inner sight guide reuses `VISION_FOCUS.clearFraction = 0.6`; it adds no observation tier. Field sampling uses 128 angular rays, 32 shared radial rings and 8 binary refinements per sampled crossing. The grid contains 8,064 base triangles per band; clipping can split one into two. Up to two subdivision rounds refine only cells rejected by the clipped center/edge checks, plus neighboring shared edges needed for connected topology. Each round splits a cell into at most four, bounding the theoretical fully refined mesh at 129,024 triangles per band before clipping; ordinary open ground does not subdivide. Native center and edge-midpoint checks still reject hidden or unsupported final pieces. This trades some additional geometry work near corners for smaller conservative notches, without increasing the global ray/ring grid. [October 16 native evidence](../verification/perception-overlays.md#wall-corner-refinement--october-16-2026) records actual counts and timing limits. Full-cell interiors and shared edge samples reuse native classification across bands within a build. Changed projections coalesce with at least 100ms between completed builds; camera motion uses cached points and disabled guides do no field work. Cached graphics translate each frame with the displayed foot; movement beyond 0.04m from the last sample schedules a rebuild. This replaces the 250ms cadence to reduce walking jumps, at increased calculation frequency; clipping/topology can still change discretely. Calculation yields between grid/sample/triangle batches with a nominal 4ms slice budget. Previous graphics remain visible until the result is complete; changed map/disclosure, support/senses, world/timeline/access or controls cancel pending work and clear obsolete graphics. Individual queries, garbage collection and graphics replacement can exceed that budget; it is not a hard frame deadline.

A 0.05m support-height tolerance prevents triangles spanning discontinuous support sheets. Remaining mesh edges form closed outlines around each displayed patch and hole. Map boundaries now close the clipped display area; they are not invented sensory thresholds. This replaces the former 3m chord-join limit and deliberate contour gaps so the tint and boundary agree. Sampling can still miss narrow occluders/openings; no arbitrary bridge joins separate patches. The surface-selection/reference-body approximation is owned by the [current feature contract](../spatial-world.md#display-approximation-and-updates).

All boundary cores are **0.024m** wide, lifted 0.035m from sampled support to avoid z-fighting. One static halo uses 3× core width and 0.025 opacity; core opacity is **0.55**. Band brightness is 0.92/0.58/0.34. Hearing dashes retain a 0.7m stroke and 0.4m gap. Each sense's outer area has **0.025 opacity**; inner bands add no extra fill. The October 14 adjustment replaces the October 4 values of 0.018m core width, 0.38 core opacity and 0.006 area opacity, restoring the earlier faint area tint while modestly strengthening thin, dim boundaries. The cores remain narrower than the earlier 0.0375m lines; no extra meshes or calculation work are introduced. Boundary hover has a 6 CSS-pixel tolerance and follows the existing 20Hz world-hover cadence; it loses to world objects, camera obstruction and UI. Fills and lines remain depth-tested, nonanimated and non-pickable.

**Reason / tradeoff:** Closed, matching fills and outlines make the reachable area legible even when its edge is off-screen. Native checks and bounded sampling remain outside the frame loop. Filled triangles cost more than the former isolated contours: current matched local measurements and broader calculation/device qualification are in [verification](../verification/perception-overlays.md#connected-outlines-and-faint-fills--october-3-2026) and SW09.4b. [Current walking evidence](../verification/embodied-feedback.md#guide-and-escape-costs) records frame-following graphics, cooperative calculation slices and separate replacement costs. These values are presentation choices, not proven optimal accuracy or a hardware guarantee. Geometry-query work still grows with already-public surface/blocker count; entity population and sound-source lists are excluded. No geometry-count truncation or gameplay range clamp is introduced. Reassess sampling or move calculation off-thread when measured fidelity or main-thread latency warrants it; do not quietly substitute new perception rules.

[Calculation](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/perception-field.ts) · [Graphics lifecycle](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/perception-overlay.ts) · [Measured evidence](../verification/perception-overlays.md).

## HC01 — Narrow HUD controls

**Current — actual-App controlled interaction 2026-10-06 UTC; broader display/input qualification open · Restrictiveness: Safe for presentation.** Tight closed views and open narrow sheets use one horizontally scrolling strip for the existing launcher groups. A single open task omits the redundant open-task tab row; multiple tasks retain their tabs. Narrow panel headers omit the width-expansion button because both widths have the same sheet geometry. Desktop expansion preferences remain stored. Explicit Hide returns focus to that panel's launcher and reveals it; ordinary toolbar reentry retains its remembered choice. The horizontal strip's focus outline uses a **−2-layout-pixel offset**, preserving the shared ring width and color while keeping the complete ring inside its clipping boundary.

Desktop launcher rails remain vertically centered independently of the condition summary and Current work. Current work is a separate collapsible panel behind other workspaces; its body has a **160-layout-pixel** scrolling ceiling and shrinks to available height. It cannot change panel or rail geometry when walking starts or ends. This is a presentation bound, not a limit on queued work; the full permitted task remains available in Character. The October 16 change replaces work content inside the condition summary, which had resized unrelated workspaces.

In a **closed narrow view**, camera controls and the **Actions** button share a region at most **460 layout pixels** wide. Its calculated maximum height uses the available space below the existing HUD/launcher geometry, with a **40-layout-pixel floor for that maximum** under current tokens; the region itself has a zero minimum height. Camera tracks use six minimum **32-layout-pixel** columns. The region scrolls vertically. The retained on-demand policy removes the former horizontally scrolling shortcut row and its **4-layout-pixel** focus clearance, configuration and source-review surfaces; the button opens the existing separate picker. Portaled lists/tooltips retain their clipping behavior. Open sheets retain their separate Sight/Hearing strip.

**Reason / tradeoff:** This replaces independent camera/shortcut offsets that overlapped controls and put hit targets beyond the viewport. Short windows require scrolling to reach some controls. Camera capabilities remain; the later on-demand policy deliberately removes saved shortcuts as recorded in [LA225](#la225). Caption avoidance uses the visible shared rectangle instead of clipped descendants and excludes hidden HUD elements. Subject picking removes the hidden action-button area from layout and hit testing. Controlled App checks cover **390×844, 320×740 and 320×568 at 130% UI scale**, including pointer reachability, wheels, keyboard navigation, popup dismissal and source-review cancellation. These are sampled display cases, not native gameplay or general assistive-device acceptance. Reassess the available-space rule for smaller effective viewports, software keyboards or longer localized controls.

[HUD layout](../../apps/client/src/design-system/layout.css) · [Caption measurement](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/ui/hud-layout.ts) · [Verification](../verification/game-interaction-redesign.md#narrow-controls-and-creator-reading).

## RF01 — Submitted graphics frames

**Current — software-renderer/lifecycle observations and selected native browser integration 2026-10-06 UTC; broader graphics qualification open · Restrictiveness: Safe for presentation.** The WebGL scene permits at most **two outstanding frame-completion waits**. When both are occupied, animation-frame updates and input continue, while the next render uses the current scene after a slot becomes available. One-shot redraw requests survive waiting and suspension. The installed PlayCanvas completion helper uses a **4ms polling interval** with a zero synchronous wait timeout; this is scheduling cadence, not a four-millisecond GPU or input guarantee. Other graphics-device implementations keep their existing unrestricted submission behavior.

**Reason / tradeoff:** The measured software GPU queued roughly 14–16 stale frames. Two slots retain CPU/GPU overlap while reducing delayed camera feedback; fewer intermediate images can be submitted on a slow device. No scene content, visual quality, native simulation or input update is removed. This replaces the scene's previously unrestricted submission. Rejection frees its own admission slot; context loss clears membership and requests redraw. Engine fence polls themselves are not cancellable; late completions cannot restart a disposed scene or release a newer slot. Reassess the bound/poll cadence if measured supported hardware throughput, input response or engine API changes warrant it. This evidence does not establish optimality across GPUs.

[Renderer owner](../../apps/client/src/scene.ts) · [Measured correction and lifecycle limits](../verification/game-interaction-redesign.md#bounded-graphics-submission) · [Cold browser evidence](../verification/multiplayer-entry-maintenance.md#cold-scene-with-pending-graphics--november-22-2026).

## RF02 — First scene scheduling

**Current — matched controlled input/lifecycle evidence, source review and native Time/Spatial/Camera integration 2026-10-06 UTC; broader device qualification open · Restrictiveness: Safe for presentation.** A new active scene schedules graphics allocation after **two animation frames and a subsequent browser task**, then uses the same boundary before publishing the allocation for its first permitted world view. Ordinary updates of an existing scene retain their current immediate owner. A fresh tab blocked by another controller allocates no graphics until explicit Resume. An unpublished allocation is discarded if its canvas, world/timeline, character, permission or controlling-tab status changes. Saved display preferences and existing inspected-object selection apply when the first view is available. After a scene failure, **Retry scene** gives the next renderer a fresh canvas so it can create a new graphics context. It still waits for a completed frame. Canvas selection, context menus and camera commands require a scene view; the delay grants no permission to act.

**Reason / tradeoff:** Large initial graphics tasks previously prevented timely observation of the Resume dialog's dismissal. Separating allocation from first world population gives browser input and painting an opportunity between stages. The two frames and task are scheduling boundaries, not fixed milliseconds, a hard input guarantee or less total graphics work. In the matched software-renderer pair, Time settings opened earlier and the original dialog assertion passed, while the first world image arrived later. Preserve that tradeoff and the unchanged native deadlines. Reassess the sequencing only against actual interaction, cancellation and first-world readiness on supported devices; do not infer responsiveness solely from a timer or DOM mutation.

[App lifecycle](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/main.tsx) · [Scene input](../../apps/client/src/scene.ts) · [Measured evidence](../verification/game-interaction-redesign.md#resume-input-between-graphics-stages) · [Context loss and Retry](../verification/multiplayer-entry-maintenance.md#browser-scene-retry-after-context-loss--november-22-2026).

## AP01 — Ordinary action discovery

**Current behavior — PG03/October 14 preparation work plus October 15 retained, functionally verified on-demand changes · Restrictiveness: Explicit interaction cost.** Context queries remain selected-subject reads; the explicit complete catalogue enumerates all supported known choices over permitted current possessions, recipes and perceived targets. It has no relevance top-k, paid ranking, universal equipment score or stored-content quota. Exact weapon/projectile commands and display facts come from existing native owners. Unknown techniques, hidden targets and another character’s private knowledge remain unavailable.

The picker requests on opening and possession/pause/authority/timeline/privacy changes, without polling. Ordinary published views carry facts and direct controls rather than complete action arrays; [LA225](#la225) records removal of the automatic suggestion/pin bar. A selected known recipe is checked explicitly, and T requests zero or one exact held-item/target command instead of preparing one for every perceived entity. The one-result bound expresses that exact gesture, not a cap on complete discovery. [Interaction ownership and tradeoffs](../ui-ux/world-interaction.md#current-ordinary-action-menu) include the added recipe/equipment steps and neutral targeting emphasis. Existing rows retain opening order; new identities append. Right-click quick suggestions show available contextual actions. **All actions** also includes permitted known unavailable choices, dimmed with visible reasons and hover/keyboard explanations; those rows never execute. Unknown actions are not synthesized or granted. Category labels do not require invented leaf actions. A category with no usable choice is gray; a truly empty category is disabled without a submenu, while real known blocked actions retain their explanations. Move intentions remain omitted because primary click already walks. Explicit browsers also omit walking rows. It has no hide-unavailable toggle, complete-browser entry or freeform-request footer. **Actions** and **Settings & help → Browse known actions** open the complete situational browser; inventory’s explicit uses browser retains its exact item scope. Those browsers always include permitted known unavailable choices, independent of the stored visibility preference, and retain editable invention drafts. Speak/Act replace the freeform-request footer. Unknown/private techniques remain excluded.

Ordinary menus show at most **five** immediate contextual choices, counting the relevant Speak, Act and Look closer utilities. The selected world’s shared priorities rank the initial shortcuts; existing deterministic order is retained within equal priorities. Categories containing one action show that row directly, omitting a duplicate when the action is already among the immediate shortcuts. Larger categories use counted right-opening submenus, initially mounting at most **40** choices; their actions remain available there even when shown as shortcuts. God-mode tools follow ordinary action categories. Creation menus retain their separate short-group rule. Submenus flip left at an edge or overlap the parent when neither side fits; Left/Escape returns to the trigger. The five-row shortcut allowance is not a total catalogue cap; explicitly opened submenus expose their full permitted choices. Search visits the complete permitted result, including displayed target/tool identity, with the existing **1,000-character** bound, and initially shows at most 40 matches directly. Scrolling within **80 CSS pixels** of the end reveals another 40 rows without changing focus, making later unavailable choices reachable by scrolling. Multiple events before the next render reveal only one window. **Show more choices** remains a keyboard route and focuses the first added command. Valid refresh retains reading windows; query/scope changes reset them. Enter in search chooses a displayed available action. Pickup retains Take all first. Category popups use the existing 300px width and 384px scrolling-body ceiling, shrinking in short viewports; names/reasons wrap. Hover retains longer facts without duplicate expandable details. The October 16 singleton-row decision supersedes the earlier all-categories-as-submenus rule: an extra opening step serves no choice when only one action exists. The earlier small-inline treatment for two-choice action categories remains removed; those use submenus. Failed reads suppress old facts/commands, and execution independently rechecks current conditions.

Full and selected-item discovery bypass the compact offer builder's six-lot/default top-level selection, using all permitted accessible possessions or only the exact selected item. The complete catalogue includes every fuel lot rather than one per definition. Accessible nested lots are included; inaccessible contents cannot return selected-item details. Compact/NPC defaults and native admission are unchanged. Request-scoped definition, target, item, recipe, tool-name and ammunition lookups are reused across candidates; no persistent authorization or preview cache is added. Client target filtering follows changes to visible identities, while current entity data still updates subject/icon presentation; position-only patches do not repeat catalogue/search filtering.

First-opening work is pruned before unrelated families are prepared. Menus reuse the inventory action owner but omit discarded item comparison, packing and detailed method prose. Exact command-object preview answers are shared only within one synchronous request. The action HTTP read keeps its durable SQL permission check and current scope/maintenance/loading/generation guards, then reads the published immutable world outside the mutation queue. It can describe conditions before an unfinished command commits rather than waiting for it; actual execution still checks current conditions. This adds no previous-menu or retained eligibility cache, and no new observation/privacy path. [First-opening evidence](../verification/command-frame-spikes.md#first-opening-action-menus-and-sections--october-14-2026) owns the measured gain and remaining cost.

Cooking discovery requires choosing an exact perceived fire; inventory no longer offers the implicit-fire shortcut. Preparation explicitly discloses its existing supply-based, cross-lot consumption. These are presentation/selection boundaries, with native command admission unchanged.

**Reason / tradeoff:** Category headings keep other action families reachable before scrolling through one large family. Larger categories add a deliberate opening step; singleton rows and the five immediate contextual shortcuts preserve direct routes without duplicating singleton actions. Search initially mounts at most 40 rows, and each Show more adds 40 to its section; explicit expansion can still grow the DOM. This replaces the prior flat initial 40-row window without hiding choices. Complete target-by-tool/resource discovery and structural previews remain proportional to supported combinations. [PG03 review evidence](../verification/player-clarity-ui.md#requested-review-follow-up--october-4-2026) records its historical workloads and interference. [PG04 evidence](../verification/command-frame-spikes.md#pg04-preview-work-and-larger-load-follow-up--october-4-2026) demonstrates cheaper offer refusals and omitted discarded drop-preview records, with an equivalent 1,443-choice native warm median of 272.42 → 175.87 ms. The actual Metal browser's 5,291-choice sample still takes 1.36 seconds to open and a 1.28-second median to refresh. Accepted offers/structural transfers and repeated inventory detail reads retain cost; PF05 owns comparable complete-path tails, longer runs and physical-device qualification. This introduces no stored-inventory, target or catalogue cap. Remapping, native IME, assistive devices and full accessibility remain open.

## SA01 — Player descriptive Act

**Current · Restrictiveness: Safe.** Act accepts 1–500 characters and makes one request through the existing configured nano cleanup model, with a 512-token output ceiling and a 1–240-character admitted past-tense predicate. It records an expressly non-mechanical perceived expression and cannot execute commands. Explicit target tokens preserve the clicked object and observer-specific identities. Speak retains the existing 1–1,500-character native speech limit and authored acoustic presets. No automatic retry or model fallback is added. These bounds keep a short status usable and spending bounded; the existing overhead queue/lifetime can still shorten its display, while canonical event text remains intact. [Contract](../narration-and-conversations.md#player-speak-and-descriptive-act).

## Unreal client qualification

**Selected target, unmeasured · Restrictiveness: material for hardware and consumer access.** [Desktop access and qualification](../features/unreal-player/desktop-access.md) selects native Windows and Apple Silicon Mac with ordinary keyboard and pointing-device input. On the controlling player’s screen, cap unconfirmed steering at one advertised input lease beyond the last confirmed input progress. Renewals can keep an intention alive during a server stall. This bound limits how far the display can drift; Rust grants actual travel. [UE03 movement and correction](../projects/unreal-engine-5-migration-movement.md#open-legends-movement-contract)

**WASD input bounds, device qualification open.** The existing 32-change history and host input lease bound pending changes per controller and the number of records in one packet. The Rust input endpoint accepts up to 8 KiB so a full batch fits. An exhausted history must still allow a stop. For each unsettled direction, Unreal merges adjacent periods spent against a visible obstruction and discards them as Rust settles the input. The same 32-record bound caps those periods per direction. At the cap Unreal merges the oldest pair and waits for confirmation of any clear distance between them. Compare zero intentional buffering against one 50 ms clock interval only if ordinary arrival jitter remains visible. Extra buffering delays authoritative reach and combat. Keep it only if matched results justify the cost. [Movement design and acceptance](../projects/unreal-engine-5-migration-movement.md#responsive-wasd-movement)

**Ground-click playback, device qualification open.** Unreal waits for [authorized destination motion](spatial.md#sp10). Only direct steering uses an input lease for prediction. [Timed playback](../projects/ground-navigation-controls.md#1-project-one-short-timed-route) keeps the same horizon across changes of pace. Rust sends only the controlling player the next eight waypoints or 0.6 seconds of travel, whichever comes first. This bounds projection and collision work while letting the display round corners between updates. At the end of that path the client waits for new information. [Ground-click movement](../projects/unreal-engine-5-migration-movement.md#ground-click-movement)

Measure an M2 MacBook Air and a named modest Windows laptop as design targets. Neither is a published minimum. The [technical design](../projects/unreal-engine-5-migration-tech-design.md#target-devices-and-decision-owners) names candidate configurations and first-run settings. Confirm the actual test units and measure them before choosing published hardware, frame delivery, download/update tolerances, additional input or assistive-device commitments. Lower settings may simplify cosmetic detail while preserving routes, physical cover, authorized cues and available actions. An ordinary consumer browser, console or offline release has no selected floor. Existing browser numbers and engine-vendor examples do not establish these limits. There is no new minimum model polygon count, permanent world-size cap, player capacity guarantee or requirement to render every entity at full detail.

**Current request lifetime, qualification open.** [Process-lifetime request recovery](../projects/gameplay-io-isolation-tech-design.md#client) uses bounded in-memory request slots, with [transient movement](#io08--movement-transport) outside command recovery. Rust still bounds command bodies to **16 KiB**. Storage availability no longer gates dispatch. Secure storage holds credentials. Same-process uncertainty keeps recoverable requests in their original scope. A restart reads current server state without replay. Permitted private drafts should survive remount and reconnect within the same process or tab. [Speak can lose a draft when retaking control](../maintainers/unreal-engine-5-migration.md#gameplay-interruptions--november-25-2026). Full reload or exit discards them. Explicit server-saved work remains durable. [IO02/IO07](../maintainers/production-data.md#gameplay-io-isolation) owns qualification.

**Work that can grow.** A large region, crowded construction or content release can grow interest sets, initial hydration, actors, texture/animation residency, queued deltas/imports, cache size and patch/download cost even when the final screen is small. [UE03, UE06 and UE08](../maintainers/unreal-engine-5-migration.md) must verify bounded selection, loading, queues and eviction in the packaged route, measure their costs and set release budgets before promising support. [Spatial limits](spatial.md), [asset limits](game-asset-storage.md) and [host limits](native-simulation-core.md) retain their own scope and safeguards.

### IO08 — Movement transport

**Experiment C, qualification open · Restrictiveness: Medium.** [Input dispatch](../projects/player-movement-input-tech-design.md#transport-pressure) keeps recovery’s 16 concurrent Unreal reads (at most 14 optional, leaving room for a baseline and a gameplay receipt) and eight writes per session. Share the writes. Admit at most six ordinary writes and four regular inputs, at most seven combined. Reserve one slot exclusively for a locomotion Stop, focus cancellation or timed neutral. Within regular input allow at most two overlapping directions and three renewals ([lease divided by cadence, rounded up](action-execution-and-skill-expression.md#ase-l08--inputnetwork-work-and-pending-state)). Count draining cancellations. A fixed three-write limit would reject a fourth ordinary action with five slots idle. With six writes stalled, the shared rule can delay a turn or renewal. Measure those failures before adoption.

[SV24](persistence.md#sv24) describes the combined server limits. Compare file, panel and receipt pressure together. Other writes can still fill the host.

Retain just the newest unsent movement choice and reuse the one-second input request timeout for provisional destinations from selection. At capacity coalesce superseded input, report failed independent submissions and expire unconfirmed markers. A slow route may still appear from the ordered view. This timeout bounds local uncertainty, never distance, simulation time or server authority. [IO08](../maintainers/production-data.md#io08--player-movement-input) owns qualification.
