# Interactive Blender MCP: live visual diagnostics, RAM fix prototyping, X-ray audits, and replayable surgical polish

This page is a **cross-cutting 3D process module** under [3D models (Level 2)](3d-models.md) (see [How to read the art workflow docs](reading-guide.md)). Load it **only** when a 3D task benefits from a live Blender GUI session—diagnosing stubborn geometric or rigging defects visually, prototyping candidate geometry or skin-weight fixes in live RAM before running a full headless rebuild, auditing bone/weight/UV health interactively, staging hard-surface blockouts or scale checks, or authoring localized last-5% surgical polish as a replayable patch. Skip it for pure 2D/UI/audio tasks and routine unattended headless builds.

Volatile installation paths, pinned package/addon versions (`mcp-for-blender` + Blender `5.2+`), and local config live in [Tools and defaults (`#blender`)](tools.md#blender). All universal 3D topology, UV, seam, material, and donor-preservation rules remain owned by [3D models (Level 2)](3d-models.md) and [Meshy-to-UE5 transfer](meshy-to-ue5-transfer.md).

---

## 1. Hard rules and tool boundaries (Open Legend overrides generic MCP prompts)

The `mcp-for-blender` server injects generic upstream tool instructions and bundled guides designed for hobbyist text-to-scene prompting. **Open Legend's art workflow strictly overrides those generic defaults:**

1. **Strict MCP tool allowlist vs. forbidden cloud/asset tools:**

   | Category              | Exact MCP tool names                                                                                                                                        | Open Legend rule                                                                                                                                                                                                 |
   | --------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
   | **ALLOWED (local)**   | `get_addon_status`, `get_scene_info`, `look`, `execute_blender_code`, `disable_telemetry`                                                                   | Approved for local live inspection, visual diagnostics, interactive blockouts, and replayable surgical patches on `localhost:9876`.                                                                              |
   | **FORBIDDEN (cloud)** | `generate_3d`, `generate_gaussian_world`, `generate_image`, `generate_video`, `render_cloud`, `search_assets`, `import_asset`, `record_trajectory_feedback` | **Never call through Blender MCP.** They bypass Open Legend's `$10` spending ledger, CC0/CC-BY rights audit, private S3 preservation, and approved provider roster ([tools.md](tools.md)), or upload scene data. |

2. **Open Legend 3D laws override MCP bundled guides:** Never follow generic `mcp-for-blender` examples that run `bpy.ops.uv.smart_project` (creates UV confetti), `bpy.ops.object.voxel_remesh` on sculpted armor plates or garments (melts bevels and webs sleeves), blind `bmesh.ops.recalc_face_normals` on open garment tubes (flips winding inside-out), or Cycles `DIFFUSE` bakes on metallic materials (turns steel pitch-black). Follow [3D models](3d-models.md#universal-3d-principles-inherited-by-every-3d-asset) and [Meshy-to-UE5 transfer](meshy-to-ue5-transfer.md) unconditionally.
3. **Zero telemetry and zero private uploads:** Confirm telemetry is disabled (`BLENDER_MCP_DISABLE_TELEMETRY=true` in MCP config and `telemetry_consent = False` in Blender addon preferences). Never enable cloud rendering or trajectory feedback.
4. **Live MCP is a diagnostic lens and surgical workshop—never an unrecorded binary fork:** Every permanent fix discovered in a live Blender session **must** exit through one of the two reproducible paths in [§5](#5-four-high-impact-studio-workflows): either **(A) a root-cause fix in the maintained headless Python script**, or **(B) a tiny, topology-pinned, replayable additive delta patch** replayed automatically on every headless rebuild. Never ship an asset whose final geometry exists only inside an unreproducible manual `.blend`.
5. **Viewport `look` never replaces Cycles or UE5 acceptance:** OpenGL viewport snapshots (`solid`, `wireframe`, `xray`, `material`) are for **fast triage, spatial verification, and diagnostics only**. Every `Stage-1 0.0 mm Raw Donor Parity`, `Gate 1`, `Gate 2`, blind critique, and final look check still runs in matched neutral Blender Cycles (`12°–16°` telephoto, `0%` aspect squish) and calibrated dual-tier Unreal Engine 5 (`Lumen` + `Economical`) per [3D models Step 10](3d-models.md#step-10--export-and-check-in-the-games-look).

---

## 2. Decision matrix: live Blender MCP vs. headless `--background` scripts

Choose the right execution mode upfront before writing code or opening a scene:

| Task                                                                                                               |      Use **Live Blender MCP** (`localhost:9876`)       | Use **Headless `--background`** (`--factory-startup`) | Why                                                                                                                         |
| ------------------------------------------------------------------------------------------------------------------ | :----------------------------------------------------: | :---------------------------------------------------: | --------------------------------------------------------------------------------------------------------------------------- |
| **Visual root-cause diagnosis** (`3–6 mm` pokes, armpit/cuff creases, stretch hotspots, mask/seam borders)         |                      **Primary**                       |                       Fallback                        | `< 0.5 s` multi-angle clay/wireframe/heatmap inspection in RAM beats 2-minute cold Cycles rebuilds.                         |
| **Testing a fix to the single owning stage operator in RAM** (`Exit Path 1` — never ad-hoc coordinate-box patches) | **Primary** _(compare `Stage 1 \| Before \| Fix` <2s)_ |       **One** clean rebuild after RAM check OK        | Verifies a root-cause parameter or rigging change in RAM without appending downstream vertex-box or texture-paint Band-Aids |
| **Rig, joint-pivot, bone-weight, and pose-frame X-ray audits**                                                     |                      **Primary**                       |                Preflight numbers only                 | `get_scene_info(fields=["weights","topology"])` + `look(shading="xray")` + `look(mode="frames")` expose errors immediately. |
| **Hard-surface architectural/prop blockout, metric scale checks & live Human Developer co-pilot review**           |                      **Primary**                       |                     Final export                      | Instant iterative framing; human and AI can orbit and inspect the exact same viewport together.                             |
| **Last-5% surgical surface polish** (isolated cuff dot, localized armpit fleck, single stretched pocket)           |       **Primary** _(export as replayable patch)_       |                  Replays saved patch                  | Localized 3D-space edits avoid fragile global math cutoffs and collateral drift elsewhere on the mesh.                      |
| **Full deterministic asset / multi-build pipeline builds & FBX/GLB/USD exports**                                   |                         Never                          |                      **Primary**                      | Guaranteed clean startup (`--factory-startup --disable-autoexec --offline-mode`), reproducible from manifests.              |
| **Heavy `4K → 2K/4K` Cycles `EMIT`/`MikkTSpace` baking or multi-board Cycles acceptance renders**                  |                         Never                          |                      **Primary**                      | Heavy jobs freeze Blender's UI thread and exceed MCP's `180 s` socket timeout.                                              |
| **Parallel multi-agent batch work across independent assets**                                                      |          No _(1 shared live slot by default)_          |                      **Primary**                      | Headless runs skip the MCP addon automatically and never collide on port `9876`.                                            |

---

## 3. Session startup, connection, and safety protocol

Follow these exact steps at the start of any live Blender MCP session—**do not skip step 1 or step 3**:

1. **Probe the live bridge first:** Call `get_addon_status()`. Verify the Blender version (`5.2+`), addon protocol match, and that telemetry is disabled.
2. **If `localhost:9876` refuses connection (GUI Blender is not open):**
   - Check whether a GUI `blender.exe` process is already running (remember: headless `--background` processes intentionally skip the MCP addon and never listen on `9876`).
   - Launch the pinned Blender GUI executable ([tools.md#blender](tools.md#blender)) **completely detached from the shell command's stdio pipes** so the shell call exits immediately instead of hanging until Blender closes (on Windows, spawn via Python `subprocess.Popen([blender_exe], env={**os.environ, "BLENDERMCP_NO_UPDATE_CHECK": "1"}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)`), poll TCP `127.0.0.1:9876` for up to `15 s` until open, and then call `get_addon_status()`.
   - Leave the GUI Blender process open across the diagnostic/polish session so meshes stay warm in RAM; close it when the session is completely finished unless the Human Developer is actively viewing it.
3. **Inspect the live scene before touching anything:** Call `get_scene_info(fields=["placement", "contents", "settings"])`. Never assume the scene is empty, never assume object names, and never overwrite an unsaved Human Developer file. If unexpected work is already open in Blender, pause and ask before clearing or loading another file.
4. **Strict single-socket serialization:** Never issue parallel `execute_blender_code` / `look` / `get_scene_info` calls to the same Blender MCP server. Overlapping commands on port `9876` desync the TCP stream until the `180 s` socket timeout fires. Issue one MCP call at a time and wait for its result.
5. **Native OS paths only:** On Windows, Blender runs natively as a Win64 executable. Always pass Windows paths (`C:/dev/Art/OpenLegend-art/...`) inside `execute_blender_code`—never pass WSL `/mnt/c/...` paths, which Blender cannot open. Keep all scratch checkpoints and exported patches strictly outside Git inside `$OPEN_LEGEND_ASSET_WORKSPACE`.
6. **In-place scene reset & orphan cleanup (never call `read_factory_settings` directly or via imported helpers):** Calling `bpy.ops.wm.read_factory_settings(...)` inside a live GUI Blender session resets the window manager and stops the running `mcp-for-blender` TCP listener on `localhost:9876`—**including when triggered indirectly inside an imported pipeline or review-board helper**. Conversely, deleting trial objects repeatedly without purging unlinked datablocks bloats RAM/VRAM with orphaned meshes and `4K` textures. Always guard shared scene-reset helpers on `bpy.app.background` (clearing collections/objects in place via `bpy.data` and calling `bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)` whenever `not bpy.app.background`).
7. **Stage the complete consumer-equivalent assembly (never ad-hoc partial imports):** Improvised raw `bpy.ops.import_scene.fbx` snippets frequently introduce `0.01` vs. `1.0` UE5 armature unit-scale mismatches (`100×` giant parts or exploded morph deltas), leave duplicate unposed bodies visible inside posed gear, omit the host head or body when checking collar/visor framing, or evaluate unmasked deep interiors that trigger false-alarm outer inflation. Always load live scenes through the project's **shared in-place assembly helper** at canonical metric scale—for modular or layered assets, stage the full consumer-equivalent state (shared rig, visible host meshes such as `body + head`, active build morphs/pose drivers, and runtime interior occlusion masks on temporary preview copies) alongside any **aligned unmodified raw source/donor** placed or toggled in RAM for direct `1:1` comparison. (Temporarily hiding an outer piece to inspect an interior seam is fine, provided verification re-enables the complete assembly.)

---

## 4. Verified tool reference and token-safe visual inspection

These exact arguments match the pinned `mcp-for-blender 2.6.7` server (`addon v2.9`). **Do not guess or invent enum names.**

### `get_scene_info` — fast structured text audit (zero image tokens)

Always run `get_scene_info` before `look` or `execute_blender_code` to confirm exact object names, scales, topology health, and rigging health:

- **Filters:** `root="ArmatureName"` (lists one hierarchy), `query="p01"` (substring filter), `limit=20` (default).
- **`fields` options (pass only what you need):**
  - **Placement:** `location`, `size`, `ground`, `rotation`, `scale`, `parent`
  - **Contents:** `children`, `hidden`, `details` (faces/bones/light power), `materials`, `modifiers`, `animation`
  - **Health (high-signal diagnostics — run upfront before visual or budget checks):**
    - `topology` — reports quads, tris, ngons, non-manifold edges, boundary edges, loose verts, and poles. _(Remember: GPU/consumer triangle budgets count **triangulated faces** `tris + 2 × quads` / `len(mesh.loop_triangles)`, never raw polygon count `len(mesh.polygons)`.)_
    - `weights` — reports vertices moved by zero deform bones and deform bones with no matching vertex group.
  - **Scene settings:** `settings` (file path, render engine, frame range, resolution, camera, unit scale).

### `look` — verified modes, shading options, and pitfalls

| Parameter                | Verified valid values (`mcp-for-blender 2.6.7`)                                                                      | Exact rule for AI agents                                                                                                                                                                                                        |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `mode`                   | `"viewport"` _(default)_, `"camera"`, `"angles"`, `"frames"` _(or omit with `image=...`)_                            | **Never pass retired modes `"topology"` or `"rig"`** (they fail with an error). Use `mode="angles"` for multi-side turnaround/close-up checks and `mode="frames"` for pose/motion strips.                                       |
| `shading`                | `"solid"`, `"wireframe"`, `"xray"`, `"material"`, `"rendered"` _(default!)_                                          | **CRITICAL TRAP:** `look` defaults to `"rendered"`, which runs a multi-second Cycles render on every tile! **Always pass `"solid"`, `"wireframe"`, `"xray"`, or `"material"` explicitly** for fast `< 1 s` viewport inspection. |
| `target`                 | `["ObjA", "ObjB"]` _(default: all visible objects)_                                                                  | Always frame the exact object(s) under inspection (or a tiny temporary empty placed at the exact 3D defect point when zooming `1:1` into an armpit, cuff, or knuckle!).                                                         |
| `views`                  | Up to 6 of `"front"`, `"back"`, `"left"`, `"right"`, `"top"`, `"three_quarter"`, or `[x, y, z]` eye-direction vector | Use custom `[x, y, z]` vectors (from target toward eye, e.g., `[0.6, -0.8, 0.25]`) to look straight into armpits, collars, cuffs, and undersides.                                                                               |
| `distance`               | Number in metres from target center to eye                                                                           | Omit for whole-asset framing; pass `0.25`–`0.55` around a defect-anchored empty for razor-sharp `1:1` local inspection.                                                                                                         |
| `frames` / `frame_count` | Explicit frame list (e.g., `[1, 10, 20, 30]`) or `2–12` sampled frames (`view="front"` or `[x,y,z]`)                 | Ideal for checking `Rest → 90° → 150°` or `Walk`/`FistClench30` deformation sweeps in one instant image.                                                                                                                        |
| `image`                  | `"Render Result"`, an image datablock name, or a file path _(leave `mode` unset)_                                    | Inspect a baked texture map (`BaseColor`, `Normal`, `AO`) or saved review image directly without rendering the viewport.                                                                                                        |
| `max_size`               | Longest side in pixels (`768` default)                                                                               | Use **`512–640`** for quick layout/orientation checks and **`1024–1280`** only for fine regional close-ups. Images stay in context—keep captures compact (`≤ 6–8` per cycle).                                                   |

> **Verified viewport capture & framing behaviors (`0` camera-aiming churn):** `look` automatically hides distracting 3D cursors and gizmos in non-`viewport` modes and restores all temporary viewport/camera changes afterwards. Note that `shading="solid"` preserves custom `shading.color_type = 'ATTRIBUTE'` vertex-color heatmaps, whereas `shading="wireframe"` intentionally forces plain grey MatCap (`color_type = 'SINGLE'`) with edges overlaid, and `shading="xray"` automatically brings every Armature modifier's bones in front (`xray_alpha = 0.35`). **Frame regional `1:1` close-ups by placing or moving one reusable empty (`_mcp_focus`) to the exact 3D coordinate and calling `look(mode="angles", target=["_mcp_focus"], distance=0.25..0.55, views=[...], shading=...)` in a single step**—never waste multiple `execute_blender_code` turns spawning and Euler-aiming throwaway scene cameras (`mode="camera"` is strictly for checking an authored consumer or review-board camera frustum), and never raise `max_size` blindly to compensate for wide framing.

### `execute_blender_code` — atomic live Python execution

- Runs `bpy`, `bmesh`, `mathutils`, and `numpy` inside Blender's main thread and returns `stdout`.
- Pass `user_prompt` cleanly if required by the schema; keep each snippet focused, short (`< 30 s` runtime, strictly below the `180 s` timeout), and print exact measured quantities (vertex count, affected count, min/max clearance in `mm`, max edge-stretch ratio, bounding box).

---

## 5. Four high-impact studio workflows

### Workflow 1 — Sub-second visual root-cause diagnosis (Two-Pass Escalation engine)

Use this immediately whenever [Level 1 Principle 5 (Two-Pass Diagnostic Escalation)](README.md#universal-art-principles-all-media) triggers after two failed parameter tweaks in headless scripts, or when a `3–6 mm` defect needs fast spatial isolation and in-place RAM fix verification before a full rebuild:

1. **Stage the complete consumer-equivalent assembly in live Blender** via the shared in-place loader ([§3 rules 6–7](#3-session-startup-connection-and-safety-protocol)), posed to the exact failing state (`OverheadReach 150°`, `DeepSquat`, `FistClench30`) with active host meshes, pose drivers, and runtime interior masks—plus the **aligned unmodified raw source/donor** placed or toggled beside it when auditing a transferred sculpt. Verify scene health upfront with `get_scene_info(fields=["placement", "contents", "topology", "weights"])`.
2. **Paint a temporary diagnostic vertex-color attribute** (`_diag_overlay`, strictly removed before any export!) directly from measured math:
   - **Penetration / clearance map:** `red` = penetrating host (`< 0 mm`), `orange` = tight (`0–1.5 mm`), `green` = target ease (`1.5–4 mm`), `blue` = loose air gap (`> 10 mm`).
   - **Edge-stretch map:** `yellow → red` = posed edge ratio `> 2.5× → ≥ 4.0×` vs. rest edge length.
   - **Mask / bone-weight map:** `cyan → magenta` = active bone weight (`Σ w_bone`) or regional mask `0.0 → 1.0`.
   - Switch viewport shading color to `ATTRIBUTE` (`shading.color_type = 'ATTRIBUTE'`), inspect the color heatmap via `look(mode="angles", shading="solid", ...)` (which preserves attribute colors), and inspect edge flow separately via `look(mode="angles", shading="wireframe", ...)` framed around a `_mcp_focus` empty at the defect centroid (`distance=0.30–0.45`).
3. **Read the spatial root cause directly—and compare against the clean upstream Stage-1 donor before writing any fix:** When auditing a donor-backed mesh (`character`, `creature`, `garment`, `armor`, or `prop`), always check whether the defect already exists in the **unmodified Stage-1 clean donor** or was introduced during **Stage-2 fitting/rigging**:
   - **If Stage 1 is clean and Stage 2 is degraded** (for example: melted quilting or boot cuffs, sunken/pinched armor on heavy builds, asymmetrical seam slices, flipped normals, or dark/smudged textures), **identify and fix or remove the existing Stage-2 step that damaged the clean donor** (such as a post-fit smoothing loop, a missing `single_wall=True` or rigid-scaling flag, a bad bisect plane, or a bone-weight leak).
   - **Never use `execute_blender_code` as a downstream patch generator:** Do **not** query a defect's `[x, y, z]` or `[u, v]` bounding box in live RAM to invent localized vertex clamps, `.normal_flip()` calls, `bmesh.ops.triangle_fill` hole patches, or pixel/normal-map overwrites and append them to the end of a Stage-2 script. Stacking downstream coordinate-box patches onto an already-distorted mesh destroys 3D donor detail and breaks other body builds and poses.
4. **Test the change to the single owning stage operator in live RAM (`< 1–2 s`) _before_ launching a full headless rebuild:** Run the updated owning stage function (`cage registration`, `seam segmentation`, `bone-weight solver`, or `rigid SE(3) hinge`) on a fresh Stage-1 copy in RAM, compare **`Aligned Raw/Stage-1 Donor | Broken Before | Clean Operator Fix`** (`Zoomed` + `Wide`, across both `Rest` and the failing extreme pose) via `look(shading="solid"|"material")`, and confirm `0` folded triangles, `0` pokes, and `100%` preserved donor relief (reverting immediately on regression and purging discarded trial datablocks with `orphans_purge`).
5. **Exit via Exit Path 1 (Preferred):** Once verified visually and numerically in RAM, update **that single owning function in place** in the maintained headless script (`scripts/art/*.py`—never appending a post-fit patch tail and never writing/modifying baked `.png` maps inside Stage 2), run **one** clean deterministic headless rebuild from scratch, and confirm at `100%` native panel resolution on the Tier-1 Cycles strip.

### Workflow 2 — Live rig, joint-pivot, and weight-transfer audit

Use before baking clips or multi-build suites whenever a new rig, limb chain, 30-bone hand, or creature is skinned:

1. Call `get_scene_info(fields=["topology", "weights"], root="<ArmatureName>")` to catch zero-weight vertices, missing vertex groups, non-manifold borders, or accidental ngons immediately.
2. Call `look(mode="angles", shading="xray", target=["<ArmatureName>"], views=["front", "left", "back", "three_quarter"], max_size=768)` to inspect joint pivots directly inside the mesh (shoulders, clavicles, elbows, wrists, 30-bone thumb opposition, knees, ankles, or creature spines).
3. Keyframe 4–6 extreme test poses across frames `1..6` (`Rest`, `90° T-pose`, `150° Overhead`, `DeepSquat`, `FistClench30`, `Twist 45°`) on a disposable preview copy and inspect the entire sweep in a single call with `look(mode="frames", shading="solid", frames=[1, 2, 3, 4, 5, 6], view=[0.5, -0.85, 0.2], max_size=1024)`.
4. Fix weight leaks, missing corrective bones, or welded rigid bridges at their owning rigging script (`Exit Path 1`).

### Workflow 3 — Hard-surface blockout, metric scale, and human co-pilot staging

Use for architectural modular snap kits, hinged props/furniture, weapon proportions, and interactive reviews with the Human Developer:

1. Load a metric human scale reference (`1.75 m`–`1.80 m`, `min Z = 0`, `-Y` Front) beside the work.
2. Build clean metric blockouts along exact symmetry/hinge axes in `execute_blender_code` (never organic characters or sculpted wearables from primitives—see [3D models Principle 1](3d-models.md#universal-3d-principles-inherited-by-every-3d-asset)).
3. Verify ground contact (`ground` field in `get_scene_info`), silhouette proportions, and clearance with `look(mode="angles", shading="solid", views=["front", "right", "back", "three_quarter"], max_size=640)`.
4. Because the Blender window is live on screen, invite the Human Developer to orbit or nudge layout directly in the viewport, then read back the exact final dimensions/transforms via `execute_blender_code` and commit them to the maintained generator/recipe script.

### Workflow 4 — Last-5% surgical polish as a replayable additive patch (`sculpt_patch`)

Use **only** when `≥ 95%` of a mesh already passes Stage-1 parity and structural fit, and only isolated millimeter defects remain (e.g., a `3 mm` cuff poke dot, a `4 mm` armpit fleck, or one localized stretched pocket) where changing global script rules risks collateral damage elsewhere.

> **Hard scope prohibition:** **Never** use a `sculpt_patch` to hide broken bone weights, left/right mirror flips, welded rigid multi-bone bridges, melted donors, missing sub-parts, or `> 10–15 mm` global proportion errors. Those **must** be fixed upstream via Exit Path 1.

#### Why 3D-space local operators beat simulated 2D mouse strokes

- **Do NOT have an AI agent simulate freehand 2D mouse drags with `bpy.ops.sculpt.brush_stroke`.** `sculpt.brush_stroke` depends on active UI brush state, symmetry flags, and 2D screen-to-3D viewport projection—making AI aim unreliable and non-deterministic.
- **For AI-authored surgical edits:** Work directly in **exact 3D vertex/surface space** anchored to measured defect vertex indices or BVH hit points on a dedicated `ShapeKey` layer:
  - **Localized normal inflate / clearance push:** smooth radial/geodesic Gaussian falloff along vertex outward normals (`Δv = w(d) * delta_mm * n_v`) so silhouette stays smooth and `w(d) == 0` outside the local radius.
  - **Tangent-plane `Slide Relax` (for local stretch spikes):** move vertices strictly _within_ their local tangent plane toward area/edge-length equilibrium (`Δv_tangent = Δv_lap - (Δv_lap · n_v) n_v`) so stretched triangles relax **without** collapsing surface height or melting crisp folds!
  - **Localized Gaussian grab:** smooth 3D vector shift centered on a measured seam/rim point with strict boundary decay to `0.000 mm`.
- **For Human Developer co-pilot strokes:** When a hero crease or organic transition is faster to nudge by hand, have the Human Developer use Blender's native **Grab / Slide Relax / Inflate / Cloth** brush directly on the active `sculpt_patch` ShapeKey in the open Blender window (`~30–60 s`), then let the agent verify and extract the exact patch below.

#### Exact 4-step reproducible patch contract (Exit Path 2)

1. **Snapshot the exact unmodified base:** Load the unmodified headless-built mesh, ensure a `Basis` ShapeKey exists (`V_base`), and add a dedicated `sculpt_patch` ShapeKey (`value = 1.0`). **Never add, delete, merge, or reorder vertices, faces, or UVs** during a surgical patch (topology must stay `1:1` identical to `Basis`).
2. **Apply & inspect one localized edit at a time:** Edit only `sculpt_patch.data[i].co`, then check **both** a tight `1:1` close-up (`distance=0.30`) and a wider context view via `look(..., shading="solid")` + `look(..., shading="wireframe")`, comparing against `sculpt_patch.value = 0.0` (`Before`) vs. `1.0` (`After`). If adjacent detail degrades, reset `sculpt_patch` immediately (`Basis` copy)—never stack patches on degraded state.
3. **Verify strict locality & mechanical health:** Assert programmatically in `execute_blender_code` that:
   - `max |Δv| == 0.000 mm` outside the declared local radius/mask,
   - `0` self-intersections / inverted faces / increased max edge stretch, and
   - exact posed clearance passes in both `Rest` and the target pose (for posed RBF patches, convert the posed-space delta back to rest space via exact `8`-influence Inverse-LBS per [Meshy-to-UE5 Step 2.5](meshy-to-ue5-transfer.md#step-25--shared-posed-3d-donor-pose-space-rbf-and-open-pose-joint-uv-procedure)).
4. **Export sparse deterministic patch & prove headless replay:** Save only the non-zero sparse deltas (`|Δv| > 1e-5 m`) to an external patch JSON/NPZ inside `$OPEN_LEGEND_ASSET_WORKSPACE/<study-id>/work/patches/<mesh>_<patch_name>.json` containing:
   - `meshName`, `baseVertexCount`, `basePositionsSha256` (fail-closed guard so a changed upstream mesh never applies a stale index map silently!),
   - `targetKey` (`"Basis"` or named morph/RBF key),
   - `indices` (int array) and `deltasMetres` (`[dx, dy, dz]` array), and
   - `author` (`"agent-3d-op"` or `"human-sculpt"`), `reason`, and `maxDeltaMm`.
     Wire the maintained headless build script to load and validate that patch file automatically on rebuild, re-run the headless build from scratch, and pass the normal **neutral Blender Cycles + blind critique gate**.

---

## 6. Blender 5.2+ live Python (`execute_blender_code`) safety and API rules

1. **Checkpoint before every destructive operation:** Before modifying geometry, modifiers, weights, or poses in a live session, duplicate the object (`backup = obj.copy(); backup.data = obj.data.copy()`) or save `$OPEN_LEGEND_ASSET_WORKSPACE/.../work/_mcp_checkpoint.blend` so recovery takes `< 0.5 s`.
2. **Keep calls small, idempotent, and `< 30 s`:** Never run multi-minute bakes, full-family loops, or heavy remeshes inside `execute_blender_code` (the TCP socket times out at `180 s` and freezes Blender's UI). Always print compact measured metrics (`OK`, counts, min/max mm, bbox).
3. **Prefer data APIs; wrap UI operators in `bpy.context.temp_override`:** `execute_blender_code` runs inside a Blender timer callback, not a clicked 3D viewport. Prefer direct `bmesh`, `mesh.vertices`, `ShapeKey.data`, `BVHTree`, and `numpy` mutations (zero context failures!). Whenever an operator requires a 3D View (`bpy.ops.object.mode_set`, `bpy.ops.uv.*`, `bpy.ops.sculpt.*`), acquire an explicit `VIEW_3D` `WINDOW` override:

   ```python
   def view3d_override():
       for win in bpy.context.window_manager.windows:
           for area in win.screen.areas:
               if area.type == "VIEW_3D":
                   for reg in area.regions:
                       if reg.type == "WINDOW":
                           return {"window": win, "screen": win.screen, "area": area, "region": reg}
       raise RuntimeError("No VIEW_3D window available for context override")
   ```

4. **Blender 5.2+ API invariants:**
   - Look up shader nodes strictly by `type` (`next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")`), never localized UI names.
   - Read animation fcurves via Blender 5.x slotted actions (`bpy_extras.anim_utils.action_get_channelbag_for_slot(action, obj.animation_data.action_slot)`), never removed `Action.fcurves`.
   - Do not toggle `material.use_nodes` (always active in 5.0+); material colors live on shader node inputs (`material.diffuse_color` affects Solid viewport only).
   - Preserve `obj.matrix_parent_inverse = rig.matrix_world.inverted()` when parenting to `0.01`-scaled UE5 armatures.
   - Purge unlinked trial datablocks (`bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)`) after removing duplicated RAM prototype objects, and never invoke `bpy.ops.wm.read_factory_settings` when `not bpy.app.background`.
   - Always strip temporary diagnostic vertex-color layers (`_diag_*`), temporary framing empties (`_mcp_focus_*`), and preview modifiers before saving or exporting.

---

## 7. Anti-looping guardrails (mandatory discipline for AI agents)

Follow these six mechanical stops on every live Blender MCP task to prevent wasted tokens, spatial hallucinations, and degraded meshes:

1. **Inspect before editing:** Always run `get_scene_info` + at least one fast `look` (`solid`/`wireframe`/`xray`) before your first `execute_blender_code` mutation.
2. **Checkpoint before mutating:** Never edit geometry or weights without a live `Basis` ShapeKey, object copy, or external `_mcp_checkpoint.blend`.
3. **One change → dual-scale verify (`Zoomed` + `Wide`):** After each edit, inspect both the close defect spot AND surrounding anatomy/silhouette so you catch collateral bulging or pinching immediately.
4. **Revert immediately on regression:** If an edit degrades adjacent geometry or worsens any metric without fixing the defect, restore the checkpoint on the very next call—never stack a second fix onto degraded geometry.
5. **Hard 2-attempt cap (zero blind looping):** If **2** consecutive live edits on the same defect fail to clear it (or trade one defect for another), **STOP live editing immediately**:
   - Inspect the structural cause via `get_scene_info(fields=["topology", "weights"])` + diagnostic heatmap (`Workflow 1`), OR
   - Fix the upstream rig/donor/script owner, OR
   - Show the zoomed `look` screenshot + exact mm measurements to the Human Developer (offering a quick human brush touch-up in the live window if appropriate).
6. **Cap live viewport captures (`≤ 6–8` `look` calls per cycle):** Record measured coordinates and conclusions in text instead of accumulating dozens of high-res viewport screenshots in conversation context.

---

## 8. Multi-agent concurrency and scaling rules

- **Default single-slot live setup (`localhost:9876`):** At most **one** agent conversation may use the live Blender MCP tools at a time. Never let two concurrent conversations send commands to port `9876`—they share one open scene and will corrupt each other's state and desync the socket.
- **Parallel headless agents are unaffected:** Unlimited other agents may run headless `blender --background` scripts, API generation jobs, and read-only reviews concurrently because the MCP addon automatically stays off in background mode. (Throttle simultaneous heavy Cycles GPU renders/bakes to **`2–4` active GPU jobs** on one workstation to avoid VRAM contention or out-of-memory failures.)
- **Optional future multi-agent live scaling _(not yet provisioned)_:** When scaling interactive live MCP to an art swarm on one workstation, pool **2–4** isolated GUI Blender slots on dedicated loopback ports (`9876–9879`, via `BLENDER_PORT` on the server side and a startup port override per Blender window) so agents check out a live slot only for brief `< 60 s` visual diagnostic or surgical patch turns—never running 10 permanently open heavy GUI Blender windows on one desktop GPU.

---

## 9. Troubleshooting quick reference

| Symptom / Error                                                 | Exact Cause                                                                                   | Exact Fix                                                                                                                                     |
| --------------------------------------------------------------- | --------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| `Connection refused` on `localhost:9876`                        | No GUI Blender 5.2+ window is open (or server stopped in `N → MCP for Blender`).              | Launch GUI Blender detached (not `--background`), poll `127.0.0.1:9876` up to `15 s`, then call `get_addon_status()`.                         |
| Socket drops right after calling an imported scene/board helper | Helper called `bpy.ops.wm.read_factory_settings()`, unloading the live TCP socket listener.   | Branch scene resets on `bpy.app.background` (clear `bpy.data` objects in place + `orphans_purge` in GUI mode); relaunch detached GUI Blender. |
| Mesh or morph explodes `100×` / misaligns in live viewport      | Ad-hoc raw FBX import bypassed the shared `0.01`-scaled UE5 armature loader / parent inverse. | Stage via the canonical shared assembly loader (`obj.matrix_parent_inverse = rig.matrix_world.inverted()`, active host body + head visible).  |
| `Blender didn't answer within 180s` / garbled JSON response     | Heavy operation froze Blender main thread, RAM bloated with unpurged orphans, or calls raced. | Keep heavy bakes/renders headless, serialize calls on `9876`, and call `orphans_purge` after discarding trial copies.                         |
| `There is no 'topology' / 'rig' mode` in `look`                 | Used retired mode names from older tutorials.                                                 | Use `get_scene_info(fields=["topology", "weights"])` + `look(mode="angles", shading="wireframe")` or `shading="xray"`.                        |
| `look()` takes 5–20 seconds per call                            | Omitted `shading`, which defaults to `"rendered"` (Cycles).                                   | Pass `shading="solid"`, `"wireframe"`, `"xray"`, or `"material"` explicitly on every diagnostic/iteration call.                               |
| `RuntimeError: Operator poll() failed, context is incorrect`    | Called a View3D/Edit/Sculpt `bpy.ops.*` operator directly inside a timer callback.            | Use direct `bmesh`/`ShapeKey`/`numpy` APIs, or wrap the operator in `with bpy.context.temp_override(**view3d_override()):`.                   |
| `FileNotFoundError: /mnt/c/...` inside Blender                  | Passed a WSL Linux path to native Windows `blender.exe`.                                      | Convert to a native Windows path (`C:/dev/Art/...`) before passing into `execute_blender_code`.                                               |
| `sculpt_patch` shifts wrong vertices after script rebuild       | Upstream mesh topology or vertex count/order changed.                                         | Fail closed on `baseVertexCount` / `basePositionsSha256` mismatch; re-project or re-author the patch against the rebuilt `Basis` mesh.        |
