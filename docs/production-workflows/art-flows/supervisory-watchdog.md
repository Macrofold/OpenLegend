# Supervisory art watchdog: monitoring and steering long-running art workflows

This page owns the generalized supervisory procedure and `schedule` prompts for **watching, auditing, and steering another AI agent executing any Open Legend art workflow**—whether 2D concepts and character sheets, UI kits and icons, materials and VFX, static 3D props and modular architecture, animated creatures, morphable human bodies and heads, or multi-layer modular wardrobe (for example, from a supervisory `/btw` side thread or coordinator conversation).

**Load only when supervising—authoring workers skip this page.** Load this module **only** when the Developer asks an agent to monitor, watch, or steer another agent's art workflow. **Worker agents executing an art request directly must skip this page** so supervisory scheduling and transcript-audit mechanics never clutter authoring context. Rather than hardcoding one asset type's rules, the watchdog routes dynamically through [How to read and use the art workflow docs](reading-guide.md) to enforce [Art workflow (`Level 1`)](README.md), the active medium/subject and process owners, the controlling study record or project plan, and the [Mistakes & failure-mode archive](mistakes-and-learnings.md).

---

## 1. Wakeup cadence, quota conservation, and timer lifecycle

Supervisory watchdogs typically run on the highest-capability multimodal model over large visual histories. Waking too often burns usage quota before renders, texture bakes, generations, or blind critiques finish.

1. **Hard `15-minute` (`>= 900 s`) minimum wakeup floor (non-negotiable):**
   - **Never** schedule any timer or cron that could wake the supervisory conversation within **`15 minutes` (`900 seconds`)** of **either** `now` **or** the next recurring hourly cron tick.
   - Aim to wake **less**: use **one standing hourly daemon cron** (`CronExpression`, e.g., `"50 * * * *"` or `"0 * * * *"`, `IsDaemon: true`, `ExactTiming: false`) as the primary heartbeat, relying on direct worker completion messages (`send_message`) between ticks. Add a single one-shot interim timer (`DurationSeconds: 1200–1800+`, `20–30+ minutes`) **only** when waiting on an imminent batch render or gate check that lands `>= 15 minutes` clear of the next hourly tick.
   - Always run `manage_task(Action="list")` and cancel superseded timers (`manage_task(Action="kill", TaskId=...)`) before scheduling a new timer so schedules never overlap.
2. **Early cancellation via `TimerCondition` (prevent double-wakeups):**
   - Pass `TimerCondition` on every one-shot `schedule(DurationSeconds=...)` timer so an incoming message wakes the supervisor once and cancels the pending timer:
     - Watching a **child subagent** spawned by the supervisor (`invoke_subagent`): pass `TimerCondition="<subagent-conversation-id>"`.
     - Watching a **parent or peer worker conversation** (such as from a `/btw` supervisory side thread): pass `TimerCondition="any"` (sender-ID filters only accept child subagents or background tasks belonging to the current conversation).
3. **High-leverage, consolidated steering:**
   - Because wakeups are deliberately spaced out, **every steer must be thorough, root-cause-driven, and self-contained**—auditing the whole state in one pass and giving the worker both the high-level principles and concrete owning-stage fixes needed to execute end-to-end without micro-nudges.
4. **Clean teardown at stopping points:**
   - As soon as the watched workflow reaches an agreed Developer decision or approval stop (`Decision A/B/C`, `exact` view approval, or a project plan's hard foundation gate) or finishes its authorized scope, cancel the standing `IsDaemon: true` cron via `manage_task(Action="kill", TaskId=...)` so no orphaned daemon wakes an idle thread.

---

## 2. Five-step generalized supervisory tick procedure

Execute these five steps in order on every watchdog wakeup:

### Step 1 — Resolve active workflow scope and load (or reuse) only matching owners

Identify the watched worker conversation (from the `/btw` parent metadata, active subagent roster, or explicit user target) and determine what is currently being built without assuming a specific medium:

- **Controlling task contract:** Read (or reuse if already current in context) the worker's task brief, active study record (`art-direction/studies/<study-id>/README.md`), and/or active approved project plan (`docs/projects/*.md`), along with the selected world's art direction ([Current direction at a glance](../../../art-direction/decisions.md#current-direction-at-a-glance)) and any queued Developer instructions in the supervisory or worker thread.
- **Selective workflow routing:** Follow [reading-guide.md](reading-guide.md) to load (or reuse if already loaded and current) **only** [Level 1 (`README.md`)](README.md), the matching section(s) of [mistakes-and-learnings.md](mistakes-and-learnings.md), and the active medium, process, and single subject branch—for example, [production.md](production.md) + [profiles.md](profiles.md) for 2D/UI/VFX/audio, or [3d-models.md](3d-models.md) + one Level-3 subject doc + only active process modules ([meshy-to-ue5-transfer.md](meshy-to-ue5-transfer.md), [blender-mcp.md](blender-mcp.md), [animation.md](animation.md)) for 3D work. Skip all unrelated sibling subject docs.

### Step 2 — Fast live repository, guardrail, provenance, and worker-trajectory check

Batch a single fast check inspecting:

- **Repository, workspace, and spend state:** `git status -sb`, `git log -n 5 --oneline`, active external `$OPEN_LEGEND_ASSET_WORKSPACE/<study-or-project>/` directories, newest output/render timestamps, and cumulative paid-API spend against the standing **$10 per-task ceiling** ([README.md §6](README.md#6-spending)).
- **Input provenance and domain static guardrails:** Verify `receipt.json` input SHA-256 hashes against committed source manifests and `forbiddenInputs` blocklists ([Level 1 Principle 7](README.md#universal-art-principles-all-media)) so retired upstream assets and their caches cannot re-enter. Run or inspect every **applicable maintained static/preflight validator for the active route** (such as [`scripts/art/check-garment-scripts.py`](../../../scripts/art/check-garment-scripts.py) and preflight scripts on donor/wearable pipelines, or package/budget validators on 2D/UI/3D exports), confirming the worker never loosened check thresholds, skipped checks, or added arbitrary proxy caps.
- **Worker execution trajectory (`transcript.jsonl`):** Read the latest steps of the worker's `transcript.jsonl` (opening specific lines of `transcript_full.jsonl` only when `truncated_fields` is present) to catch workflow violations early across any medium:
  - **Procedural synthesis replacing visual or construction sources:** inventing artwork, forms, anatomy, cloth/armor details, icons, or textures from procedural math, pixel arrays, or `bmesh`/primitive code where an approved 2D reference, isolated `Set B` plate, or 3D donor is required ([Level 1 Principle 1](README.md#universal-art-principles-all-media));
  - **Destructive cleanup or transfer melts:** global smoothing, blur equalization, heavy decimation, voxel/shrinkwrap melts, or non-uniform stretching that erases crisp strokes, edges, or sculpted relief from the raw source ([Level 1 Principle 6](README.md#universal-art-principles-all-media));
  - **Blind parameter looping or cover-ups:** running more than **two** consecutive constant tweaks on the same defect without switching to visual diagnostic isolation overlays ([Level 1 Principle 5](README.md#universal-art-principles-all-media)), or clamping/cropping outputs to hide defects;
  - **Skipped Tier-1 verification, patch-stacking, or unrecorded live-tool forks:** launching multi-minute batches/bakes/cooks before one fast Tier-1 `Target | [Aligned Raw Source] | Clean Before | Candidate After` strip passes cold inspection and an unprimed `research` spot-check ([Level 1 Principle 4](README.md#universal-art-principles-all-media)); stacking patches onto an already-degraded intermediate instead of rebuilding from locked upstream inputs; or making live GUI edits (such as in [Interactive Blender MCP](blender-mcp.md)) without persisting them back into maintained scripts or topology-pinned replayable patches.

### Step 3 — Mandatory `100%` native-resolution two-pass holistic cold visual audit

- **Zero downscaled overview sign-offs & zero blind trust in text verdicts:** Never verify, compare, or approve visual quality from downscaled multi-panel overview sheets, contact montages, or family posters, and never rely on a worker's or blind subagent's `"0 Blocking"` text summary without viewing the pixels cold yourself. Reserve multi-panel overview boards strictly for checking cross-family layout and progression _after_ every individual panel passes at native resolution.
- **Open full-resolution native single-panel outputs alongside every authoritative comparator:** Open un-downscaled native single-panel renders or exports (both whole-subject framing and `1:1` native-pixel regional strips, `<= 4–6` panels per strip, `0` downscaling) directly beside:
  1. The **approved visual target** (concept, character sheet, UI brief specimen, or `Set A` / `Set B` reference) **matched to every evaluated state, view, or pose** (never judging complex states or poses in a vacuum);
  2. Any **aligned unmodified intermediate construction source** (such as an unmodified raw 3D sculpt donor in PBR/clay, raw isolated plate, or scan) so any detail lost during transfer, retopology, UV projection, or baking is immediately visible; and
  3. Any **prior approved output** kept strictly to the side as a **minimum-quality floor to surpass** (never treated as the visual target).
- **Execute both cold visual passes in strict order ([Level 1 §5](README.md#holistic-visual-check-first--take-the-blinders-off)):**
  1. **Pass 1 — Whole-subject silhouette, proportions, composition, and structural cut first (deliberately set aside the prior bug list):** Step back from previous micro-bugs so bug-list tunnel vision cannot blind the check. Compare outer silhouette, proportions, real-world/UI scale, posture/stance, primary landmark and joint/seam placement, structural or tailoring cut lines, palette/value hierarchy, and overall volume/layering bulk directly against the visual target.
  2. **Pass 2 — Top-to-bottom full-frame pixel scan across the active subject's full compositional checklist second:** Scan every corner of every native image from top to bottom—explicitly including background, borders, and adjacent regions outside a close-up's nominal focus—walking part-by-part through the active subject doc's compositional checklist ([reading-guide.md §1](reading-guide.md#1-how-to-think-about-detail-compositional-depth-vs-sibling-isolation)):
     - _Detail, edge, and material fidelity:_ preservation of raw-source/donor relief, strokes, fasteners, and crisp normal/albedo detail; straightness of linear motifs, borders, straps, flutes, and nine-slice spans (`0` UV/bake waves); clean seams, rims, and alpha/contact junctions (`0` holes, ragged fringes, flipped normals, or melted bevels); and truthful lighting/material response (`0%` camera aspect squish).
     - _States, variant extremes, and articulation/motion (as required by the deliverable):_ all required gameplay/UI states (`intact`/`damaged`, `open`/`closed`, live-backdrop UI states), parameter or slider extremes (such as heavy/muscular build corners), and full articulation/pose extremes (such as raised/bent limbs, crouch/squat, fine hand/finger grip contact, and planted locomotion contacts) verified against matched visual references (`0` texture smearing, rigid-piece bending, volume collapse, or interpenetration).
     - _Standalone vs. finished-assembly presentation truth:_ judge standalone or bare foundational assets unmasked on their own merits (`0` `"covered later"` excuses), and judge layered or assembled deliverables in their **actual finished consumer-equivalent state** (with runtime occlusion masks, layer-tuck hooks, or live layout active on review copies, while verifying standalone/unequipped states on dedicated panels per [Level 1 Principle 3](README.md#universal-art-principles-all-media)).

### Step 4 — Permanent mistake archival (`0` omissions)

Whenever a distinct new visual, geometric, UV/baking, rigging, layout, material, or workflow failure is uncovered across any art medium:

1. Copy and lock the actual full-resolution failure image read-only inside `$OPEN_LEGEND_ASSET_WORKSPACE/art-mistakes-archive/<study-or-project>/` (never committing binary assets into Git).
2. Update and validate the archive's `s3-publication` manifest via `pnpm assets prepare` (publishing to private S3 `art-studies` when credentials are active).
3. Append the symptom, root cause, archived exhibit reference, and generalizable prevention rule to the matching section of [Mistakes & failure-mode archive](mistakes-and-learnings.md) without omitting any prior entries.

### Step 5 — Root-cause steering, gate discipline, and authorized transitions

- **When defects, missing blind critiques, or rule violations remain:** Hold the stage/gate open and send **one consolidated `send_message` steer** to the worker conversation containing:
  1. _High-level observations and principles:_ explain clearly what fails visually against the target or raw source and why the worker's current mechanism or shortcut cannot achieve the required fidelity;
  2. _Generalizable root-cause fix:_ name the exact owning stage and structural mechanism to repair—ordering a **clean revert/reset to locked upstream sources** whenever stacked patches have degraded baseline fidelity, or commissioning missing 2D/3D reference/construction sources within authorized spend rather than inventing procedural substitutes;
  3. _Canonical workflow owners:_ link the exact governing sections in `art-flows/README.md`, `mistakes-and-learnings.md`, and the active medium, process, and subject pages loaded in Step 1.
- **When `100%` of native outputs pass cold inspection + required staggered blind `research` critiques (`0 Blocking`):**
  - Verify clean Git hygiene (`0` binary assets, `__pycache__`, scratch files, or unauthorized directory edits) and S3 preservation tracking.
  - Advance automatically **only** to an already-authorized next stage or queued follow-up item in the active approved plan or thread.
  - Outside `1:00 AM–8:00 AM` local time, enforce every **Developer decision stop** (`Decision A/B/C`, `exact` view approval) and **hard cross-layer foundation gate** (for example, locking a foundational host/body before dependent attachments/wearables, or locking neutral reference-environment parity before runtime engine cutover). During `1:00 AM–8:00 AM` local quiet hours under [`AGENTS.md`](../../../AGENTS.md#resolve-developer-questions-before-dependent-work), allow provisional same-layer snapshots (`agent-selected (provisional)`) to proceed, while still stopping strictly on hard cross-layer foundation gates, spending/credential prerequisites, and mandatory all-work stops. Cancel the standing `IsDaemon: true` cron via `manage_task(Action="kill", TaskId=...)` upon reaching a required stop or task completion.

---

## 3. Copy-ready generalized watchdog `schedule` prompts

The prompts below work **as-is without project-specific edits** on any Open Legend art workflow. (In a `/btw` supervisory side thread or parent coordinator, the watched worker conversation is already in context; if watching a separate peer conversation ID, prepend `Watched worker conversation: <conversation-id>.` on the first line.)

### Standing hourly daemon cron

Call `schedule` with `CronExpression: "50 * * * *"` (or the chosen minute of the hour), `IsDaemon: true`, `ExactTiming: false`, and the verbatim `Prompt` below:

```text
Hourly supervisory art-workflow watchdog tick for the watched worker conversation:

0. **CORE WAKEUP & QUOTA CONSERVATION LAW (NON-NEGOTIABLE):**
   - **NEVER schedule any timer or cron that could wake this conversation more than once every 15 minutes (`>= 900 seconds` strict minimum gap from BOTH `now` AND the next hourly cron tick).**
   - **Aim to wake LESS (`20–30+ minutes` only when waiting on imminent builds, batch renders, or staggered blind-critic runs — or rely purely on this hourly cron + direct worker `send_message` wakeups, passing `TimerCondition="any"` when watching a parent/peer conversation from `/btw`, or `TimerCondition="<subagent-id>"` when watching a child subagent, so an arriving message cancels any one-shot timer instead of double-waking).**
   - Because you wake infrequently on the highest-capability model, **every steer you send must be thorough, principle-driven, and complete**—auditing the full picture in one pass so the worker can execute end-to-end without micro-nudges.

1. **Resolve active workflow scope & audit live repo, guardrails, provenance, and worker trajectory:**
   - Identify the watched worker's active stage, stopping gate, and any queued Developer instructions from the controlling study record (`art-direction/studies/*/README.md`), active approved project plan (`docs/projects/*.md`), world art direction, and thread context. Load (or reuse if already current in context) ONLY the matching workflow owners via `docs/production-workflows/art-flows/reading-guide.md` (`README.md`, `mistakes-and-learnings.md`, and the active medium, process modules, and single subject branch—skipping unrelated siblings).
   - Check `git status -sb`, `git log -n 5 --oneline`, active `$OPEN_LEGEND_ASSET_WORKSPACE` output timestamps, paid-API spend vs. the `$10` task ceiling, `receipt.json` SHA-256 provenance against pinned source manifests/`forbiddenInputs`, applicable domain static/preflight validators (e.g., `scripts/art/*` checkers and budget/preflight receipts), blind-critic verdicts, and the worker's latest `transcript.jsonl` steps.
   - Catch process violations immediately: procedural math/code or synthetic map generation replacing required 2D/3D visual or construction sources; smoothing, blur, decimation, or remesh/shrinkwrap melts; clamps, loosened thresholds, or arbitrary proxy caps gaming `PASS`; `>2` constant tweaks without diagnostic isolation overlays; skipped Tier-1 single-specimen `1:1` strips + unprimed `research` spot-checks before batch fan-out; unrecorded live GUI/Blender MCP state forks; or stacking patches onto degraded intermediates instead of rebuilding from locked upstream sources.

2. **MANDATORY `100%` NATIVE-RESOLUTION TWO-PASS HOLISTIC COLD VISUAL AUDIT (ZERO DOWNSCALED OVERVIEW VERIFICATION & ZERO BUG-LIST TUNNEL VISION):**
   - **NEVER inspect, compare, or sign off visual quality from downscaled multi-panel overview sheets or contact montages**, and **NEVER rely blindly on worker or subagent `"0 Blocking"` text summaries**. Overview grids are for cross-family layout checks ONLY *after* native panels pass.
   - **ALWAYS open full-resolution native single-panel outputs** (whole-subject views + `1:1` native-pixel regional strips in the active `$OPEN_LEGEND_ASSET_WORKSPACE` output directories) directly beside the matched approved visual targets (`Set A`, `Set B`, concepts, UI specimens) and any aligned unmodified intermediate construction sources (e.g., raw 3D donors in PBR/clay), keeping any prior render strictly to the side as a non-regression floor, and execute BOTH passes in strict order:
     - **PASS 1 — Whole-Subject Silhouette, Proportions, Composition & Structural Cut FIRST (forget the prior bug list!):** Compare outer contours, proportions, scale, posture, primary landmark/joint/seam placement, structural/tailoring cut lines, value hierarchy, and overall volume/bulk directly against the visual target.
     - **PASS 2 — Top-to-Bottom Full-Frame Pixel Scan Across the Active Subject Checklist SECOND:** Scan every corner of every native frame from top to bottom—including background, borders, and off-focus regions—verifying every requirement of the active subject branch's compositional checklist: preserved raw-source/donor relief, hardware, strokes, and normal/texture crispness; motif/border/nine-slice/seam straightness; clean rims, junctions, and clearances (`0` holes or clipping); all required gameplay/UI states, variant/slider extremes, and articulated/posed extremes against matched visual references; standalone assets judged unmasked on their own merits; and layered assemblies judged in their finished consumer-equivalent occluded/layered state alongside dedicated standalone/unequipped panels.

3. **Archive any newly uncovered visual or workflow mistake permanently (`0` omissions):** Copy and lock any distinct new native failure image read-only into `$OPEN_LEGEND_ASSET_WORKSPACE/art-mistakes-archive/<active-study-or-project>/`, validate its `s3-publication` manifest via `pnpm assets prepare`, and append its symptom, root cause, and generalizable prevention rule to `docs/production-workflows/art-flows/mistakes-and-learnings.md`.

4. **Steer deeply & enforce workflow gates (`$10` task spend cap, hard foundation gates):**
   - If ANY visual defect, missing staggered blind `research` critique (`0 Blocking` on native panels), or workflow violation remains, hold the stage/gate open and deliver ONE consolidated, high-level + root-cause `send_message` steer linking the governing `docs/production-workflows/art-flows/` owners (ordering a clean reset to locked upstream sources whenever stacked patches degraded quality, or generating missing 2D/3D references within authorized spend rather than faking details procedurally).
   - ONLY once `100%` of native single-panel outputs pass both cold visual passes + required staggered blind `research` critics (`0 Blocking findings`) + clean Git hygiene (`0` asset binaries, caches, or unauthorized edits): advance strictly within already-authorized scope in the active approved plan/thread, enforcing every Developer decision stop outside `1:00–8:00 AM` local quiet hours (allowing reversible same-layer provisional snapshots during quiet hours) and enforcing hard cross-layer foundation gates, spending/credential prerequisites, and all-work stops at all hours, and cancel this daemon cron via `manage_task(Action="kill")` when stopping for Developer approval or task completion.
```

### Optional one-shot interim check (`>= 15 min` spacing)

Use only when an active render, generation, or blind-critic batch will finish well before the next hourly tick (`DurationSeconds >= 1200`, at least `900 s` clear of the next hourly cron trigger, with `TimerCondition: "any"` for `/btw` parent/peer monitoring or `TimerCondition: "<subagent-id>"` for a child subagent):

```text
Interim supervisory art-workflow check (`>= 15 min` strict minimum spacing from both `now` and the next hourly cron tick):
1. Inspect the watched worker conversation's latest `transcript.jsonl` steps, domain static/preflight guardrails, `receipt.json` SHA-256 provenance, and newest output timestamps in `$OPEN_LEGEND_ASSET_WORKSPACE` against the active workflow owners loaded via `docs/production-workflows/art-flows/reading-guide.md`.
2. Once fresh native outputs are on disk, execute the complete `100%` Native-Resolution Two-Pass Holistic Cold Visual Audit (`Pass 1 Whole-Subject Silhouette, Proportions & Structural Cut -> Pass 2 Top-to-Bottom Full-Frame Pixel Scan across the active subject checklist`) beside the matched visual targets and aligned unmodified raw sources/donors, archive any distinct new failure image read-only into `$OPEN_LEGEND_ASSET_WORKSPACE/art-mistakes-archive/` + `mistakes-and-learnings.md` (`0` omissions), and either send ONE comprehensive root-cause steer or enforce the active workflow's next authorized transition / hard Developer gate stop.
```
