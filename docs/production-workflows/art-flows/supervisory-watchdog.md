# Supervisory art watchdog: monitoring and steering long-running art workflows

This page owns the supervisory procedure and `schedule` prompts for **watching, auditing, and steering another AI agent executing an Open Legend art workflow** (for example, from a supervisory `/btw` side thread or coordinator conversation monitoring a multi-hour 2D/UI package, 3D character or body build, modular wardrobe pass, creature, prop, or environment run).

**Load only when supervising—authoring workers skip this page.** Load this module **only** when the Human Developer asks an agent to monitor, watch, or steer another agent's art workflow. **Worker agents executing an art request directly must skip this page** so scheduling and transcript-audit mechanics never clutter authoring context. All substantive visual, geometric, donor-transfer, and runtime rules remain owned by [Art workflow (`Level 1`)](README.md), [3D models (`Level 2`)](3d-models.md), the active Level-3 subject branch ([reading guide](reading-guide.md)), and the [Mistakes & failure-mode archive](mistakes-and-learnings.md).

---

## 1. Wakeup cadence, quota conservation, and timer lifecycle

Supervisory watchdogs typically run on the highest-capability multimodal model over large visual histories. Waking too often burns usage quota before multi-panel renders, texture bakes, or blind critiques finish.

1. **Hard `15-minute` (`>= 900 s`) minimum wakeup floor (non-negotiable):**
   - **Never** schedule any timer or cron that could wake the supervisory conversation within **`15 minutes` (`900 seconds`)** of **either** `now` **or** the next recurring hourly cron tick.
   - Aim to wake **less**: use **one standing hourly daemon cron** (`CronExpression`, e.g., `"50 * * * *"` or `"0 * * * *"`, `IsDaemon: true`, `ExactTiming: false`) as the primary heartbeat, relying on direct worker completion messages (`send_message`) between ticks. Add a single one-shot interim timer (`DurationSeconds: 1200–1800+`, `20–30+ minutes`) **only** when waiting on an imminent render or gate check that lands `>= 15 minutes` clear of the next hourly tick.
   - Always run `manage_task(Action="list")` and cancel superseded timers (`manage_task(Action="kill", TaskId=...)`) before scheduling a new timer so schedules never overlap.
2. **Early cancellation via `TimerCondition` (prevent double-wakeups):**
   - Pass `TimerCondition` on every one-shot `schedule(DurationSeconds=...)` timer so an incoming message wakes the supervisor once and cancels the pending timer:
     - Watching a **child subagent** spawned by the supervisor (`invoke_subagent`): pass `TimerCondition="<subagent-conversation-id>"`.
     - Watching a **parent or peer worker conversation** (such as from a `/btw` supervisory side thread): pass `TimerCondition="any"` (sender-ID filters only accept child subagents or background tasks belonging to the current conversation).
3. **High-leverage, consolidated steering:**
   - Because wakeups are deliberately spaced out, **every steer must be thorough, root-cause-driven, and self-contained**—auditing the whole state in one pass and giving the worker both the high-level principles and concrete owning-stage fixes needed to execute end-to-end without micro-nudges.
4. **Clean teardown at stopping points:**
   - As soon as the watched workflow reaches its agreed Human Developer decision/approval gate (`Decision A/B/C`, `Gate 1`, `Gate 2`) or finishes its authorized scope, cancel the standing `IsDaemon: true` cron via `manage_task(Action="kill", TaskId=...)` so no orphaned daemon wakes an idle thread.

---

## 2. Four-step supervisory tick procedure

Execute these four steps in order on every watchdog wakeup:

### Step 1 — Fast live repository, guardrail, and worker-trajectory check

Batch a single fast check inspecting:

- **Repository and disk state:** `git status -s`, `git log -n 5 --oneline`, newest output/render timestamps in `$OPEN_LEGEND_ASSET_WORKSPACE`, and static workflow guardrails (such as [`scripts/art/check-garment-scripts.py`](../../../scripts/art/check-garment-scripts.py), preflight checks, and `receipt.json` SHA-256 provenance against pinned source manifests).
- **Worker execution trajectory (`transcript.jsonl`):** Read the latest steps of the worker conversation's `transcript.jsonl` (opening specific lines of `transcript_full.jsonl` only when `truncated_fields` is set) to verify _how_ the worker is solving problems—catching process regressions before hours are wasted:
  - Procedural geometry, `bmesh` synthesis, analytical blobs, or synthetic texture generation used in place of approved 2D/3D references or raw donors;
  - Global smoothing loops, heavy decimation, shrinkwrap melts, clamping, or loosened check thresholds used to hide defects or make a script print `PASS`;
  - More than **two** consecutive constant tweaks on the same defect without switching to [Two-Pass Diagnostic Escalation](README.md#universal-art-principles-all-media) (or unrecorded manual state forks in [Interactive Blender MCP](blender-mcp.md) that are not written back to maintained scripts or topology-pinned patches);
  - Patching an already-degraded intermediate file instead of rebuilding cleanly from the locked upstream baseline or raw donor.

### Step 2 — Mandatory `100%` native-resolution two-pass holistic cold visual audit

- **Zero downscaled overview sign-offs & zero blind trust in text summaries:** Never verify, compare, or approve art quality from downscaled multi-panel overview sheets (`gate1_board*.png`, `gate2_board*.png`, or large contact montages), and never rely on a worker's or blind subagent's `"0 Blocking"` text verdict without inspecting the renders cold yourself. Overview grids are checked strictly for cross-family layout and progression _after_ individual native renders pass.
- **Open full-resolution native single-panel renders** (both whole-subject views and `1:1` native-pixel regional close-ups, `<= 4–6` panels per strip, `0` downscaling) directly beside the **approved native visual target (`Set A` / `Set B` / concept)** and, whenever an intermediate construction source exists, the **aligned unmodified raw source / 3D donor**, executing both passes in strict order ([Level 1 §5](README.md#holistic-visual-check-first--take-the-blinders-off)):
  1. **Pass 1 — Whole-subject silhouette, proportions, and structural cut first (deliberately set aside the prior bug list):** Compare overall outer contours, proportions, landmark/joint alignment, waist/shoulder/hem cut lines, and layering volume directly against the visual target so bug-list tunnel vision never misses broad shape, tailoring, or identity drift.
  2. **Pass 2 — Top-to-bottom full-frame pixel scan second:** Scan every corner of the native frame from top to bottom—explicitly including background and adjacent regions outside a close-up's nominal focus—checking linear motif/flute/strap straightness, sculpted relief and normal-map crispness, border trims, collar/cuff/ankle/seam junctions, contact clearance or clipping, extreme-variant (`F100`) integrity, and dynamic-pose (`90°`/`150°` arms, squat, 30-bone fist/grip) deformation. Evaluate layered deliverables in their finished consumer-equivalent occlusion/tuck state and standalone/unequipped deliverables unmasked on dedicated panels.

### Step 3 — Permanent mistake archival (`0` omissions)

Whenever a distinct new visual, geometric, baking, rigging, or verification failure is uncovered:

1. Copy and lock the actual full-resolution failure PNG read-only inside `$OPEN_LEGEND_ASSET_WORKSPACE/art-mistakes-archive/<study-or-project>/` (never committing binary images into Git).
2. Update and validate the archive's `s3-publication` manifest via `pnpm assets prepare` (publishing to private S3 `art-studies` when credentials are active).
3. Append the symptom, root cause, archived exhibit reference, and generalizable prevention rule to [Mistakes & failure-mode archive](mistakes-and-learnings.md) without omitting any prior entries.

### Step 4 — Root-cause steering and hard gate enforcement

- **When defects or rule violations remain:** Hold the gate open and send **one consolidated `send_message` steer** to the worker conversation containing:
  1. _High-level observations and principles:_ clearly explain what fails visually against the reference and why the current approach or workflow shortcut cannot produce studio-grade fidelity;
  2. _Generalizable root-cause mechanism:_ state the exact owning stage and structural mechanism to fix—instructing a **clean revert/reset to the locked upstream source or raw donor** whenever stacked patches have degraded baseline quality;
  3. _Canonical workflow owners:_ link the exact governing sections in `README.md`, `3d-models.md`, `meshy-to-ue5-transfer.md`, `blender-mcp.md`, `mistakes-and-learnings.md`, and the active Level-3 subject doc.
- **Enforce hard scope, spend, and foundation gates:**
  - Enforce the standing **$10 per-task paid-API ceiling** ([§6 Spending](README.md#6-spending)).
  - Enforce **hard cross-layer foundation approval gates** (such as `Gate 1` body/head sign-off before dependent wearables, or `Gate 2` neutral Cycles parity before UE5/Mutable cutover)—even during `1:00 AM–8:00 AM` local quiet hours under [`AGENTS.md`](../../../AGENTS.md#resolve-developer-questions-before-dependent-work).
  - Verify clean Git hygiene (`0` binary assets, `__pycache__`, temporary scratch files, or unauthorized directory edits) before allowing a milestone commit or advancing to an explicitly authorized next phase.

---

## 3. Copy-ready watchdog `schedule` prompts

Fill the bracketed placeholders (`<worker-conversation-id>`, `<branch-name>`, `<active-stage-and-gate>`, `<native-render-dirs>`, `<mistakes-archive-subdir>`, `<next-authorized-step-or-hard-stop>`) for the active art run before calling `schedule`.

### Standing hourly daemon cron

Call `schedule` with `CronExpression: "50 * * * *"` (or the chosen minute of the hour), `IsDaemon: true`, `ExactTiming: false`, and the `Prompt` below:

```text
Hourly supervisory art-workflow watchdog tick for worker conversation `<worker-conversation-id>` on branch `<branch-name>` (`<active-stage-and-gate>`):

0. **CORE WAKEUP & QUOTA CONSERVATION LAW (NON-NEGOTIABLE):**
   - **NEVER schedule any timer or cron that could wake this conversation more than once every 15 minutes (`>= 900 seconds` strict minimum gap from BOTH `now` AND the next hourly cron tick).**
   - **Aim to wake LESS (`20–30+ minutes` only when waiting on imminent builds, multi-panel renders, or staggered blind-critic runs — or rely purely on this hourly cron + direct worker `send_message` wakeups, passing `TimerCondition="any"` when watching a parent/peer conversation from `/btw`, or `TimerCondition="<subagent-id>"` when watching a child subagent, so an arriving message cancels any one-shot timer instead of double-waking).**
   - Because you wake infrequently on the highest-capability model, **every steer you send must be thorough, principle-driven, and complete**—auditing the full picture in one pass so the worker can execute end-to-end without micro-nudges.

1. **Inspect live repo, guardrails & worker trajectory:** Check `git status -s`, `git log -n 5 --oneline`, `<worker-conversation-id>`'s latest `transcript.jsonl` steps, Live GUI Blender MCP compliance (`docs/production-workflows/art-flows/blender-mcp.md`), blind-critic verdicts, static script guardrails (e.g., `scripts/art/check-garment-scripts.py` and `receipt.json` SHA-256 provenance), and newest render timestamps. Catch any procedural geometry/map synthesis, smoothing/decimation melts, clamp/threshold cover-ups, `>2`-tweak constant looping, or patch-stacking onto degraded intermediates immediately.

2. **MANDATORY NATIVE-RESOLUTION TWO-PASS HOLISTIC COLD VISUAL AUDIT (ZERO DOWNSCALED OVERVIEW VERIFICATION & ZERO BUG-LIST TUNNEL VISION):**
   - **NEVER inspect, compare, or sign off visual quality from downscaled multi-panel overview sheets** (e.g., `gate1_board*.png`, `gate2_board*.png`). Overview sheets are for cross-family layout checks ONLY *after* native panels pass.
   - **ALWAYS open full-resolution native single-panel renders** (`<native-render-dirs>`, whole-subject + `1:1` native-pixel regional strips) directly beside the native approved `2D` visual targets (`Set A` / `Set B` / concept) and aligned `Unmodified Raw 3D Donor` / upstream source renders, and execute BOTH passes in strict order:
     - **PASS 1 — Whole-Subject Silhouette, Proportions & Structural Cut FIRST (forget the prior bug list!):** Compare outer contours, proportions, landmark/joint seam placement, cut lines, and volume/layering bulk directly against the `2D Target`.
     - **PASS 2 — Top-to-Bottom Full-Frame Pixel Scan SECOND:** Scan every corner of the native frame from top to bottom—including background/adjacent regions outside a crop's nominal focus—checking motif/seam straightness, preserved raw-donor relief and texture crispness, border trims, joint/cuff/collar junctions, contact clearance or clipping, extreme-variant (`F100`) integrity, and dynamic-pose (`90°`/`150°` arms, squat, 30-bone fist/grip) deformation in the finished presentation state.

3. **Archive any newly uncovered visual mistake permanently (`0` omissions):** Copy and lock any distinct new native failure PNG read-only into `$OPEN_LEGEND_ASSET_WORKSPACE/art-mistakes-archive/<mistakes-archive-subdir>/`, validate its `s3-publication` manifest via `pnpm assets prepare`, and append its symptom, root cause, and generalizable fix to `docs/production-workflows/art-flows/mistakes-and-learnings.md`.

4. **Steer deeply & enforce gate boundaries (`$10` task spend cap, hard foundation gates):**
   - If ANY defect or workflow violation remains on the native-resolution two-pass holistic cold check or staggered blind `research` critics, block gate completion and deliver ONE complete, high-level + root-cause `send_message` steer referencing `docs/production-workflows/art-flows/` owners (ordering a clean reset to locked upstream sources whenever iterative patches degraded baseline fidelity).
   - ONLY once `100%` of native single-panel renders pass both cold visual passes + required staggered blind `research` critics (`0 Blocking findings`) + clean Git status/commit: `<next-authorized-step-or-hard-stop>` (and cancel this daemon cron via `manage_task(Action="kill")` when stopping for Human Developer approval).
```

### Optional one-shot interim check (`>= 15 min` spacing)

Use only when an active render or critic batch will finish well before the next hourly tick (`DurationSeconds >= 1200`, at least `900 s` before the next hourly cron trigger, with `TimerCondition: "any"` for `/btw` parent/peer monitoring or `TimerCondition: "<subagent-id>"` for a child subagent):

```text
Interim supervisory art-workflow check (`>= 15 min` strict minimum spacing from both `now` and the next hourly cron tick):
1. Inspect `<worker-conversation-id>`'s latest transcript steps, static guardrail checks, and fresh render timestamps in `<native-render-dirs>`.
2. Once fresh native renders are on disk, run the complete `100%` Native-Resolution Two-Pass Holistic Cold Visual Audit (`Pass 1 Whole-Subject Silhouette & Proportions -> Pass 2 Top-to-Bottom Full-Frame Pixel Scan`) beside the native `2D Target` and `Unmodified Raw Source/Donor`, archive any distinct new failure PNG read-only into `$OPEN_LEGEND_ASSET_WORKSPACE/art-mistakes-archive/<mistakes-archive-subdir>/` + `mistakes-and-learnings.md` (`0` omissions), and either send ONE comprehensive root-cause steer or enforce `<next-authorized-step-or-hard-stop>`.
```
