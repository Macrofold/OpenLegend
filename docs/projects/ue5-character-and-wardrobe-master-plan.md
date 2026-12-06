# Unreal Engine 5 canonical head, 9-body foundation, and modular wardrobe master plan

| Status      | Current progress                                                                                                                                                                                           | Last updated |
| ----------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| Not started | Supersedes the two canceled Nov 29 UE5 upgrade plans after full root-cause audit of `V10` bodies/head and `V8e` garments; ready for clean execution starting at Phase 1 with a hard Cycles stop at Gate 1. | 2026-12-06   |

This master project plan replaces both [the canceled UE5 body foundation upgrade plan](ue5-body-foundation-upgrade-plan.md) and [the canceled UE5 modular wardrobe upgrade plan](ue5-modular-wardrobe-upgrade-plan.md). It defines **every verified defect and root cause** in the rejected `V10` (`ue5-body-v1/zero_warp_family_v1/`) and `V8e` (`ue5-wardrobe-v1/`) outputs, carries forward **every authoritative file reference and SHA-256 hash**, and sets an unambiguous, deterministic path to deliver:

1. **The owner-confirmed Column 1 Pre-UE5 Canonical Head** (`2026-11-25-garment-authoring-proof/v2/body-M050-F000/covered.glb` == `fits/M050-F000/headSkin.npz['reference']`) transferred cleanly onto Unreal Engine 5.8 (`UE 5.8.4`) `LOD0` MetaHuman head topology (`24,414` Slot-0 skin vertices + aligned eyes, teeth, oral cavity, lashes, intact painted eyebrows/lashes, natural warm hazel-brown iris and clean off-white sclera, and `< 0.1 mm` `Face.dna` RigLogic joint alignment), **held `100%` fixed (`0.000 mm` vertex delta) across all 9 `(M, F)` body builds** above the lower neck-to-collar seam transition.
2. **All 9 `(M, F)` Adult Masculine `LOD0` Body Builds** (`M{000,050,100} × F{000,050,100}`) with crisp un-melted `Stage-B` sculptural anatomy on the 6 corner/edge supports, **dedicated Stage C 3D donors (`c17`–`c19`)** for the 3 `F050` fullness midpoints, coherent wrist/hand/finger/ankle/foot fullness continuity, sleek `1.5–2.5 mm` close-fitting high-cut `linenBriefs`, gradient-preserving `4096²` PBR skin/normal/cavity maps, clean `342`-bone `8`-influence + Pose-Space RBF dynamic poses, and gentle soft-tissue-scaled `bodyCompression` morphs—**finished completely and approved by Mike in matched Blender Cycles (`Gate 1`) before any garment or UE 5.8 runtime work runs**.
3. **All Three Modular Wardrobe Suites (`Wayfarer g01–g05`, `Archer Leather a01`, `15th-Century Full Plate p01`)** rebuilt cleanly onto that **Gate-1-approved** 9-body foundation, verified first in **matched Blender Cycles (`Gate 2`)**, and then integrated into **calibrated UE 5.8 (`Gate 3`)** where shaders, lighting, and cameras match the approved Cycles renders without orange tinting, waxy SSS blur, neon-blue iris overrides, or wide-angle lens distortion.

---

## 1. Non-negotiable ground rules and hard approval gates

Every agent working on this project must enforce these five rules without exception:

1. **Confirmed Column 1 Canonical Head (`0.000 mm` drift across all 9 builds):**
   - Mike inspected a millimeter-matched 5-column Blender Cycles head comparison (`Col 1: Nov 25 Pre-UE5` vs `Col 2: Dec 1 UE5 Conformed` vs `Col 3: Stage-B f99` vs `Col 4: c15 2D` vs `Col 5: V10 Current`) and confirmed **Column 1 (`2026-11-25-garment-authoring-proof/v2/body-M050-F000/covered.glb` / `v2/base-family-pkg/compiled.json` / `fits/M050-F000/headSkin.npz['reference']`) is the sole canonical head**.
   - Never solve a face from `donors/*/model.glb`, never run procedural Gaussian facial plastic surgery, never run UE 5.8's `import_from_template` PCA face auto-conformer over our sculpted head vertices, and **never** inflate or morph the skull, cheeks, jowls, chin, jaw, brow, nose, lips, ears, or eyes on `F050`, `F100`, `M000`, or `M100` builds (`0.000 mm` vertex delta on all head vertices `> 8` geodesic hops above the 92-vertex neck collar across all 9 builds; strictly the `1..8`-hop lower-neck collar band adapts harmonically to weld `0.000 mm` onto each build's 92-vertex body collar).
2. **Blender Cycles is the primary geometry & material sign-off renderer:**
   - All head, 9-body, `linenBriefs`, and wardrobe visual comparisons must be rendered in **matched high-fidelity Blender Cycles** (`scripts/art/blender_scene.py`, matched orthographic / `85–135 mm` portrait framing, neutral studio lighting, `0.00%` tile aspect-ratio distortion) directly beside the 2D target sheets and pre-UE5 Cycles baselines (`Nov 25` Wayfarer / `Stage-B` / `Nov 29` Armor).
   - Unreal Engine 5.8 is an integration target whose shaders, lighting, and cameras must be calibrated to match the Cycles-approved assets—never an uncalibrated viewport used to judge or excuse broken geometry or textures.
3. **HARD HUMAN DEVELOPER APPROVAL STOP AT GATE 1 (9 Bodies + Canonical Head) BEFORE ANY GARMENT OR UE5 WORK (`OVERRIDES 1:00–8:00 AM QUIET HOURS`):**
   - **Zero** garment authoring, garment retopology, cloth draping, armor fitting, or UE 5.8 `apps/unreal` import work (`Phase 4` or `Phase 5`) may start until **all 9 `(M, F)` bodies + the fixed Column 1 canonical head + sleek `linenBriefs` + `4K` PBR maps + dynamic motion poses + 6 `bodyCompression` morphs** are completely finished, rendered in matched Blender Cycles (`Gate 1`), and **explicitly approved by Mike in chat**.
   - **Explicit quiet-hours & subagent override:** Neither overnight quiet hours (`1:00 AM–8:00 AM` local time) nor an automated metric script nor a blind subagent critique can authorize crossing `Gate 1` into garments or crossing `Gate 2` into UE5 cutover. If `Gate 1` or `Gate 2` is reached during `1:00 AM–8:00 AM`, save all boards/receipts cleanly and stop this track (or work only on unrelated authorized tasks outside this dependency chain) until Mike reviews and approves the Cycles boards.
4. **Never stack coordinate multipliers, Gaussian blobs, or global Laplacian melts on solved meshes:**
   - Never apply global dihedral Laplacian smoothing (`960 + 280` passes) that melts clavicles, ribs, patellae, and shins to hit a synthetic dihedral angle number.
   - Never apply arbitrary X/Y/Z bounding-box multipliers (`0.862x` hip/waist crushes) to game synthetic monotonicity checks.
   - Never fake `F050` midpoints, pectoral creases, or navels with analytical `np.exp(...)` Gaussian coordinate bumps.
5. **Single native `203.19 cm` rest frame + exact runtime stature scale (`178.0 cm`):**
   - `Col 1` (`covered.glb` / `headSkin.npz['reference']`) and all 6 `Stage-B` `fits/<ID>/lod0.npz['full']` bodies already live in the **exact same `203.19 cm` (`2.0319 m`) rest coordinate frame** (`0.00096 mm` head identity, `0` cross-body non-uniform warp). Keep all body meshes, the Column 1 `LOD0` head, `.dna` skeletons, `linenBriefs`, and wardrobe pieces in that single `203.19 cm` rest frame (`0.0 mm` mismatch between mesh and `.dna` bone pivots!), and apply runtime character stature strictly once as uniform actor scale (`TargetStatureCm / ReferenceHeightCm` with `ReferenceHeightCm == 203.19f` verified against `lod0_transfer_receipt.json`).

---

## 2. Pinned input and target file manifest

[`scripts/art/person_transfer/foundation-sources.json`](../../scripts/art/person_transfer/foundation-sources.json) and [`scripts/art/wardrobe-sources.json`](../../scripts/art/wardrobe-sources.json) are the **single machine-readable sources of truth** enforced via `runtime_env.resolve_verified_ue5_canonical_head_sources()`, `runtime_env.resolve_verified_ue5_support_sources()`, `runtime_env.load_wardrobe_manifest()`, and `runtime_env.assert_not_forbidden_source()`. All `workspaceRel` paths below are relative to `$OPEN_LEGEND_ASSET_WORKSPACE` (`C:\dev\Art\OpenLegend-art` on this Windows workstation) and backed by committed S3 `.index.json` manifests (`stage-b-6support.index.json`, `grid-9.index.json`).

### 2.1 Owner-confirmed Column 1 canonical head, textures & neutral UE 5.8 `LOD0` topology containers

| Role                     | Workspace-relative path (`$OPEN_LEGEND_ASSET_WORKSPACE/...`)                                             |      Bytes | SHA-256                                                            | Exact usage                                                                                                                 |
| ------------------------ | -------------------------------------------------------------------------------------------------------- | ---------: | ------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------- |
| `coveredWitnessGlb`      | `2026-11-25-garment-authoring-proof/v2/body-M050-F000/covered.glb`                                       |  8,611,176 | `02b7e31e7fad852adf6f3592692dcec25976714aeb355081612174806c9accc2` | **Sole visual & 3D geometry authority** for `headSkin` (`6,185`v), `eyeLeft`/`eyeRight` (`242`v), `teeth`, `oral`, `lashes` |
| `baseFamilyCompiledJson` | `2026-11-25-garment-authoring-proof/v2/base-family-pkg/compiled.json`                                    | 29,865,649 | `f36b34f0c7a31a8079bcdcdaf1bc4854d2e47ddef37893fb8fdebd04b192773d` | Pre-UE5 compiled family package with exact neck seam order, landmarks, and part bindings                                    |
| `headSkinReferenceNpz`   | `2026-11-12-body-reference-family/stage-b-6support-restored/family-20261113/fits/M050-F000/headSkin.npz` |    303,731 | `61ee58fd2c1f5e42460ec5bcf5b34b02aa0fbaa627beb0b199e91f657d97ff6b` | Read **`['reference']` ONLY** (`0.00096 mm` identical to `covered.glb`); **`['full']` is FORBIDDEN** (squashed chin)        |
| `skinAlbedoPng`          | `2026-11-25-garment-authoring-proof/v2/base-family-pkg/textures/0.png`                                   |  2,304,965 | `c6432f925f8c940afc21c433ddf3b651cab6130b8acd1e61026170d5e852aa7c` | Left half (`U ∈ [0, 0.5]`) = canonical head skin albedo with **intact painted eyebrows, lash line & warm facial tone**      |
| `skinNormalPng`          | `2026-11-25-garment-authoring-proof/v2/base-family-pkg/textures/1.png`                                   |  3,568,266 | `b2431d1f231b5b34123a30d2e47409356e1e004562809daac31d336d5ad6a7d5` | Left half (`U ∈ [0, 0.5]`) = canonical head tangent normal map                                                              |
| `eyesAlbedoPng`          | `2026-11-25-garment-authoring-proof/v2/base-family-pkg/textures/3.png`                                   |    355,116 | `f1637df8e3401f6d7d1c1d57663fbae21913eb863a9e9a7fa95178fa434853ce` | Canonical warm hazel-brown iris + clean natural off-white sclera (`~0.82` albedo; never darken to grey!)                    |
| `teethAlbedoPng`         | `2026-11-25-garment-authoring-proof/v2/base-family-pkg/textures/4.png`                                   |    463,958 | `4303044a6c7ff8bf60491f9a109a19a8da5022c37fca43b4458c93a0fd510217` | Canonical teeth & gums albedo                                                                                               |
| `lashesAlbedoPng`        | `2026-11-25-garment-authoring-proof/v2/base-family-pkg/textures/5.png`                                   |     66,255 | `f485dcee6c772014352bcdd155bb5233124a27c748c7ccfba9c0ee6342f198c7` | Canonical eyelash alpha/albedo                                                                                              |
| `neutralBodyFbx`         | `ue5-body-v1/neutral_master/fbx/MH_NeutralMale_Body.fbx`                                                 |  2,846,656 | `6bb7b10c43bc5b0b024ba4d0999b0cfd942140943568296e3f07a7b22956a05f` | Clean UE 5.8 `LOD0` body topology (`32,502` raw / `29,853` welded verts) & UV container **only**                            |
| `neutralHeadFbx`         | `ue5-body-v1/neutral_master/fbx/MH_NeutralMale_Head.fbx`                                                 |  4,159,856 | `7365a36c5fa50837959f09244f4c4e11f5edaca52920f248379f00afe94f4dd8` | Clean UE 5.8 `LOD0` head topology (`24,414` Slot-0 verts, `U_mh = 2*U_col1, V_mh = V_col1`) & UV container **only**         |
| `canonicalTriangles`     | `person-transfer-foundation/v1/transfer-arrays.npz` (`lod0Base`, `lod0Triangles` **only**)               |  6,669,879 | `923a819451c2c71e2066b649bd6903e7cfca1c1dd6b4d7b29d328d1629223c57` | Exact `1:1` BFS graph isomorphism mapping `fits/<ID>/lod0.npz['full']` onto `MH_NeutralMale_Body.fbx` (`0` mismatches)      |
| `frontAndRightProfile2D` | `2026-11-12-body-reference-family/study/grid-9-20261112/review/grid-3x3-front-profile.png`               |  8,772,461 | `143ce760235ffd1bfe897b654333c9eac439be31c650adcb6ada8ebdd8e51f79` | 3×3 overview sheet (front + right profile)                                                                                  |
| `turnarounds2D`          | `2026-11-12-body-reference-family/study/grid-9-20261112/review/grid-3x3-turnarounds.png`                 | 12,514,473 | `d75861e0525ec252c119df45a7f3147e8ebe05609233effb28ccf867455d3aa4` | 3×3 overview sheet (front/side/back turnarounds)                                                                            |

### 2.2 Authoritative 9-build `(M, F)` body & `linenBriefs` files

| Coordinate  | Sole 2D Visual Target (`grid-9-20261112/candidates/...`)           | Authoritative `LOD0` Body Basis (`.../fits/<ID>/lod0.npz['full']`) | Clean 3D Donor (`.../donors/<ID>/model.glb`) — Body & `4K` Body Skin Only | Briefs Drape Witness (`.../export/f*-covered.glb`) & Floor-Only Board                                                  |
| ----------- | ------------------------------------------------------------------ | ------------------------------------------------------------------ | ------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| `M000-F000` | `c14-M000-F000.png` (`6,023,511` B, `d8841a32d1e0...`)             | `M000-F000/lod0.npz` (`1,597,561` B, `c54f65ea3d84...`)            | `M000-F000/model.glb` (`12,063,716` B, `c4a0979d2291...`)                 | `f54-M000-F000-covered.glb` (`3693dcdf299a...`) · `review/f54-M000-F000/concept-vs-donor-clay-pbr.png` (`30e21375...`) |
| `M050-F000` | `c15-M050-F000.png` (`5,339,350` B, `b7820ec720c0...`) _(neutral)_ | `M050-F000/lod0.npz` (`1,594,760` B, `110d0b8f4ce3...`)            | `M050-F000/model.glb` (`6,687,536` B, `b2018f864325...`)                  | `f99-M050-F000-covered.glb` (`08c465ba9bdf...`) · `fits/M050-F000/fast-1to1-iteration-sheet.png` (`06d67812...`)       |
| `M100-F000` | `c16-M100-F000.png` (`5,879,694` B, `c3e1956b2a4d...`)             | `M100-F000/lod0.npz` (`1,599,442` B, `90ddc17ee3ad...`)            | `M100-F000/model.glb` (`13,827,064` B, `fd00c27e8dd1...`)                 | `f90-M100-F000-covered.glb` (`97d1c48244b1...`) · `review/f90-M100-F000/concept-vs-donor-clay-pbr.png` (`3ec938cd...`) |
| `M000-F050` | `c17-M000-F050.png` (`4,698,208` B, `5b5401fa2e6c...`)             | **Stage C dedicated `LOD0` fit** from new `c17` Meshy 3D donor     | **Commission clean Meshy 3D donor from `c17-M000-F050.png`** (`~$1.20`)   | Fit `linen_briefs.py` directly to `c17` donor garment rim + `2–3 mm` inward bare-pelvis offset                         |
| `M050-F050` | `c18-M050-F050.png` (`5,810,915` B, `7af3c89050c6...`)             | **Stage C dedicated `LOD0` fit** from new `c18` Meshy 3D donor     | **Commission clean Meshy 3D donor from `c18-M050-F050.png`** (`~$1.20`)   | Fit `linen_briefs.py` directly to `c18` donor garment rim + `2–3 mm` inward bare-pelvis offset                         |
| `M100-F050` | `c19-M100-F050.png` (`5,736,452` B, `655ee7d1c852...`)             | **Stage C dedicated `LOD0` fit** from new `c19` Meshy 3D donor     | **Commission clean Meshy 3D donor from `c19-M100-F050.png`** (`~$1.20`)   | Fit `linen_briefs.py` directly to `c19` donor garment rim + `2–3 mm` inward bare-pelvis offset                         |
| `M000-F100` | `c20-M000-F100.png` (`5,208,444` B, `2c1dd723c1d4...`)             | `M000-F100/lod0.npz` (`1,599,921` B, `c908bf557c3e...`)            | `M000-F100/model.glb` (`10,306,360` B, `534039b788a8...`)                 | `f54-M000-F100-covered.glb` (`c0f82ad7de24...`) · `review/f54-M000-F100/concept-vs-donor-clay-pbr.png` (`4e14ea5c...`) |
| `M050-F100` | `c21-M050-F100.png` (`6,102,333` B, `f38d7cfe285d...`)             | `M050-F100/lod0.npz` (`1,599,482` B, `644490f7b245...`)            | `M050-F100/model.glb` (`9,303,088` B, `79bb704c8be0...`)                  | `f91-M050-F100-covered.glb` (`ed1558f6c0eb...`) · `review/f91-M050-F100/concept-vs-donor-clay-pbr.png` (`a4ded4c2...`) |
| `M100-F100` | `c22-M100-F100.png` (`5,610,562` B, `ad915a82c698...`)             | `M100-F100/lod0.npz` (`1,599,320` B, `f19a9f12ab2a...`)            | `M100-F100/model.glb` (`10,197,680` B, `ddccf7d24781...`)                 | `f38-M100-F100-covered.glb` (`db13a412ad98...`) · `review/f38-M100-F100/concept-vs-donor-clay-pbr.png` (`d2097a75...`) |

_(Full 64-character SHA-256 digests for every entry above are pinned in [`scripts/art/person_transfer/foundation-sources.json`](../../scripts/art/person_transfer/foundation-sources.json).)_

### 2.3 Pinned wardrobe and armor source manifest

All SHA-256 hashes below are pinned in [`scripts/art/wardrobe-sources.json`](../../scripts/art/wardrobe-sources.json) and are **strictly gated behind `Gate 1` 9-body Cycles owner approval**:

| Item ID   | Sole 2D Visual Target (`Set A` — governs garment/armor only, never head/body)                        | Authoritative 3D Geometry / `4K` Sculpt Source                                                                                                                                               | `Set B` Construction Views & Macro Swatch                                                                      | Pre-UE5 Cycles Baseline / Floor Witness _(surpass or match; never load floor GLBs)_                        |
| --------- | ---------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| **`g01`** | `2026-11-25-garment-authoring-proof/archive-v4/refs/g01-setA/g01-setA-{front,left,back,front34}.png` | 2D `sleeved_top` sewing-pattern cloth drape on **Gate-1-approved** `203.19 cm` `LOD0` `M050-F000` body                                                                                       | `.../archive-v4/refs/g01-setB/*` · `g01-setB-macro.png` (`1822e9f64333...`)                                    | `2026-11-25-garment-authoring-proof/v2/` Wayfarer renders & `board-v3-g01-compare.png` (`fb755507224c...`) |
| **`g02`** | `2026-11-25-garment-authoring-proof/archive-v4/refs/g02-setA/g02-setA-{front,left,back,front34}.png` | 2D `sleeveless_vest` `45°` diamond-quilt pattern draped over watertight armless `g01` dress form                                                                                             | `.../archive-v4/refs/g02-setB/*` · `g02-setB-macro.png` (`4957ee6aadf4...`)                                    | `2026-11-25-garment-authoring-proof/v2/` Wayfarer renders & `board-v3-g02-compare.png` (`2b9ebfa6bccd...`) |
| **`g03`** | `2026-11-25-garment-authoring-proof/archive-v4/refs/g03-setA/g03-setA-{front,left,back,front34}.png` | 2D `trousers` sewing-pattern drape (`untucked` + `tucked` topology-shared variants) on Gate-1-approved `LOD0` body                                                                           | `.../archive-v4/refs/g03-setB/*` · `g03-setB-macro.png` (`b4f4dad1246c...`)                                    | `2026-11-25-garment-authoring-proof/v2/` Wayfarer ensemble renders                                         |
| **`g04`** | `2026-11-25-garment-authoring-proof/archive-v4/refs/g04-setA/g04-setA-{front,left,back,front34}.png` | Single-boot sculpt/retopo mirror-paired onto Gate-1-approved `LOD0` body (`compress_calf_boot` + rigid `groundSupport` sole)                                                                 | `.../archive-v4/refs/g04-setB/*` · `g04-setB-macro.png` (`71fd88606049...`)                                    | `2026-11-25-garment-authoring-proof/v2/` Wayfarer ensemble renders                                         |
| **`g05`** | `2026-11-25-garment-authoring-proof/archive-v4/refs/kit-setA/kit-setA-{front,left,back,front34}.png` | 2D `cloak_panel` arms-down shoulder mantle + hood pattern (`Nov 25` sleek shoulder seating, zero puffed pads!) -> USD -> UE5 `ChaosClothAsset`                                               | `.../archive-v4/refs/g05-setB/g05-setB-{front,left,back,right}.png` · `g05-setB-macro.png` (`6d0e0054d0a7...`) | `2026-11-25-garment-authoring-proof/v2/` Wayfarer ensemble renders                                         |
| **`a01`** | `2026-11-29-modular-armor-sets/refs/a01-setA/a01-setA-{front,left,back,front34}.png`                 | High-poly `4K` sculpts `2026-11-29-modular-armor-sets/donors/a01_{torso,legs,gloves,boots}/model.glb` (`d9ad1a1a...`, `d71af2a1...`, `ef4b8aca...`, `e6b1a533...`) + separable Cowl          | `2026-11-29-modular-armor-sets/refs/a01-setB/*` · `a01_macro.png` (`960ea18c7e2d...`)                          | `2026-11-29-modular-armor-sets/gate3/a01/boards/a01_archer_leather_{vs_setA,closeups,5builds}.png`         |
| **`p01`** | `2026-11-29-modular-armor-sets/refs/p01-setA/p01-setA-{front,left,back,front34}.png`                 | High-poly `4K` sculpts `2026-11-29-modular-armor-sets/donors/p01_{helm,torso,legs,gauntlets,sabatons}/model.glb` (`8222f3fa...`, `ffcc705d...`, `7de7f5b0...`, `c8cfce0d...`, `6876cf9b...`) | `2026-11-29-modular-armor-sets/refs/p01-setB/*` · `p01_macro.png` (`7a8703f5d688...`)                          | `2026-11-29-modular-armor-sets/gate3/p01/boards/p01_full_plate_{vs_setA,closeups,5builds}.png`             |

### 2.4 Explicitly banned inputs (`forbiddenInputs`)

| Banned path / pattern                                                          | Why it is permanently blocked                                                                                                                                                  |
| ------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `ue5-body-v1/zero_warp_family_v1/*` and `ue5-body-v1/zero_warp_v2/*`           | Rejected `V10` exports (`+15.5%` inflated `c15` head, `+54.8 mm` `F100` pumpkin-head bloat, `39.5 mm` `FACIAL_Eye` bone desync, `960`-pass Laplacian body melt, `F050` blobs). |
| `ue5-body-v1/conformed_m_tal_nrw/fbx/MH_ConformedMale_Head.fbx`                | Rejected `Dec 1` (`Col 2`) UE5 `MetaHumanCharacter` PCA face auto-conformer output (inflated head `~1.3x`, gaunt cheeks, eyeballs popped forward out of eyelids).              |
| `2026-11-12-body-reference-family/.../fits/*/headSkin.npz#full`                | Squashed-chin Stage-B export variant (`Col 3`); read **only** `fits/M050-F000/headSkin.npz#reference` or `v2/body-M050-F000/covered.glb` (`Col 1`).                            |
| `person-transfer-foundation/v1/authoring-controls.npz`                         | Legacy Nov 11 Stage-A body array; use `fits/<ID>/lod0.npz['full']` instead.                                                                                                    |
| `person-transfer-foundation/v1/transfer-arrays.npz#{donorRaw,donorRegistered}` | Rejected Nov 11 bearded/haired boxer-shorts scan.                                                                                                                              |
| `orlando_master/*`, `MH_OrlandoMale*`, or stock `MH_Neutral*` identity         | Stock UE 5.8 MetaHuman presets; MetaHuman is an invisible topology/rig container only.                                                                                         |
| `2026-11-29-modular-armor-sets/gate3/{a01,p01}/exports/*`                      | Browser-era low-poly floor exports; rebuild cleanly from `donors/{a01,p01}_*/model.glb`.                                                                                       |
| `ue5-wardrobe-v1/*`                                                            | Rejected premature Dec 5–6 garment/armor exports built on the unapproved `207.62 cm` `V10` body before `Gate 1`.                                                               |

---

## 3. Complete root-cause inventory of all 32 issues in `V10` & `V8e`

Do **not** skip or skim this section. Every defect below was verified visually in Cycles/UE5 renders and mathematically in code/mesh audits (`v10_audit_metrics.json`). Any next pass must verify that **zero** of these 32 failure modes recur.

### Category A — Head, face, skull, eyes & `.dna` facial rig (`H1`–`H9`)

- **`H1` — Wrong facial identity (`c15` low-poly body-donor NICP + 200 lines of procedural plastic surgery instead of Column 1):**
  - _Symptom:_ `V10` (`Col 5`) has a soft, puffy, baby-faced mannequin head with a bulbous nose, pinched squinted eyes, and generic lips bearing zero likeness to the grounded adult male pre-UE5 head (`Col 1`).
  - _Root cause:_ The old plan misclassified `fits/M050-F000/headSkin.npz['reference']` (`0.00096 mm` identical to `Col 1` `v2/body-M050-F000/covered.glb`) as a `"forbidden Peacock hair-shelf skull"`, forcing `ue5_lod0_head_fitter.py` to solve a head via NICP onto `donors/M050-F000/model.glb` (a full-body Meshy mesh with coarse low-poly facial triangles) followed by 200 lines of hand-coded Gaussian coordinate offsets (`w_brow`, `w_nose_tip`, `w_cheek`, `w_hollow`, `w_chin`, `w_gonial` at `ue5_lod0_head_fitter.py:1467–1637`).
- **`H2` — Oversized bobblehead scale (`+11.5%` to `+37.2%` wider skull vs. Column 1):**
  - _Symptom:_ At matched `178.0 cm` stature, `Col 1` has `14.26 cm` skull width and `14.79 cm` ear-to-ear span (`203.19 cm` native stature). `V10` inflated `M050-F000` to `15.90 cm` skull width / `16.31 cm` ear-to-ear (`207.62 cm` native stature) and inflated `M000-F100` to `19.56 cm` skull width (`+37.2%` pumpkin head!).
  - _Root cause:_ `ue5_lod0_head_fitter.py:1430` called `_scale_donor_head_above_neck(don_in, s_prop=1.155)` (`+15.5%` inflation above `z = 1.69 m`), added `+4.5%` vault broadening (`line 1453`), and on `F100` multiplied by another `s_head = 1.045–1.095` (`line 1722`) + `+5.8%` vault broadening (`line 1740`).
- **`H3` — Broken canonical-face isolation (`7.4 mm` to `54.8 mm` facial mutation across builds):**
  - _Symptom:_ Instead of one fixed canonical head, `V10`'s face drifts from `M050-F000` by `7.41 mm` (`M000-F000`), `25.49 mm` (`M100-F000`), `34.85 mm` (`M100-F050`), `48.09 mm` (`M050-F100`), `54.37 mm` (`M000-F100`), and `54.76 mm` (`M100-F100`), turning heavy builds into completely different fat-cheeked/jowly people (`v10_cycles_bodies_04_heads_6builds.png`).
  - _Root cause:_ `deform_m050_lod0_head_to_support()` (`ue5_lod0_head_fitter.py:1666–1802`) and `ue5_skeleton_and_lod0.py:4797, 4965` ran per-build `s_head` rescaling and donor NICP across the skull, cheeks, jaw, and submental chin instead of locking `100%` of the head/face (`hops > 8` above collar) at `0.000 mm` delta.
- **`H4` — Defective cranial-ratio gate (`1.12–1.18` bogus target + gamed ear-width check):**
  - _Symptom:_ `lod0_transfer_receipt.json` recorded `neurocraniumDepthOverWidth = 1.4002` while printing `PASS`.
  - _Root cause:_ Normal human mesocephalic skulls (`Col 1`) measure `D/W ≈ 1.288` (`14.26 cm × 18.37 cm` at `178 cm`, cephalic index `77.6%`). The old plan demanded an extreme round `1.12–1.18` ratio (which wrongly banned `Col 1`!), and `ue5_skeleton_and_lod0.py:4771` gamed the check by dividing depth by **ear-to-ear** width (`<= 1.28`) instead of neurocranium width.
- **`H5` — Catastrophic `39.5 mm` RigLogic facial bone-to-mesh desync (`FACIAL_L_Eye` sits `3.95 cm` below eyeball mesh!):**
  - _Symptom:_ In `V10` `SK_HumanMale_Head_LOD0.fbx`, `Slot 3 (EyeLeft)` mesh center sits at `[3.555, -8.253, 195.314] cm`, while `FACIAL_L_Eye` bone sits at `[3.003, -6.994, 191.602] cm` (`39.5 mm` offset!); `FACIAL_C_MouthUpper` (`Z = 184.89 cm`) sits below `Slot 1 (Teeth)` (`Z = 187.04 cm`); `conformedHeadAlignmentMm` is `mean 32.02 mm, p95 40.10 mm`. Consequently, `BLINK 1:1` (`board_gate1_bare_pelvis_and_motion.png`) crumples closed eyelids into accordion pleats, and any eye rotation swings eyeballs out through the cheeks/forehead.
  - _Root cause:_ `_export_conformed_head_fbx` (`ue5_skeleton_and_lod0.py:2394`) wrote `207.62 cm` inflated head vertices into an armature whose `875` `.dna` bones were conformed at `203.2 cm` (`4.4 cm` lower!) and left `"UNTOUCHED"`.
- **`H6` — UE 5.8 `MetaHumanCharacter` PCA face auto-conformer (`import_from_template`) warps likeness & pops eyeballs (`Dec 1` `Col 2`):**
  - _Symptom:_ `Col 2` (`MH_ConformedMale_Head.fbx`) enlarged head scale `~1.3x`, hollowed gaunt cheeks, altered nose/jaw shape, and popped eyeballs forward out of the eyelids.
  - _Root cause:_ `sub.import_from_template()` / `fit_face_state_from_body_with_eyes_teeth_template()` in `apps/unreal/tools/export_metahuman_neutral.py:178–190` projects input meshes onto MetaHuman's parametric PCA face space rather than preserving exact vertex positions.
- **`H7` — Synthetic `+8.5° / -7.8°` eyelid squint pinch (`ue5_lod0_head_fitter.py:1651`):**
  - _Symptom:_ Narrow, sleepy squinted eyes vs. `Col 1`'s calm open gaze.
  - _Root cause:_ Line `1651` manually rotated upper eyelids down `+8.5°` and lower eyelids up `+7.8°` (`16.3°` closure).
- **`H8` — Dark grey-brown zombie sclera (`export_covered_glb.py:3742–3775`):**
  - _Symptom:_ Pitch-dark muddy eyes with almost zero white sclera in Cycles (`Col 5`).
  - _Root cause:_ Lines `3742–3750` painted procedural sclera at `[0.545..0.340]` multiplied by `0.46` (`~0.15` black!) instead of using `Col 1`'s clean eye texture (`textures/3.png`, `f1637df8...`).
- **`H9` — Erased painted eyebrows & lash line replaced by blurry smudge (`export_covered_glb.py:2976–3026`):**
  - _Symptom:_ Bald `V10` renders look like an eyebrowless alien mannequin while leaving faint blotchy spots on the right cheek (`M050 HEAD TURN/NOD`).
  - _Root cause:_ `freckle_w = 0.92` (`lines 2989–3004`) erased `92%` of `0.png`'s real painted eyebrow hairs as `"dark dips"`, then painted a blurry `radius=4` smudge (`w_brow_c = 0.24`).

### Category B — 9-body sculpt, anatomy, proportions & `F050` midpoints (`B1`–`B8`)

- **`B1` — Global `960 + 280`-pass Laplacian dihedral melt (`_fair_body_dihedrals`, `ue5_skeleton_and_lod0.py:4339–4405, 4522–4541`):**
  - _Symptom:_ Compared to `Stage-B BEFORE` (`v10_cycles_bodies_01_f000_lean.png`), `V10` melted away crisp clavicles, serratus/rib intercostals, patellae, shin tibial crests, ankle malleoli, deltoid-bicep grooves, and forearm extensors into soft waxy tubes.
  - _Root cause:_ Running `24 × 40 = 960` Stage-1 + `140–280` Stage-2 Laplacian smoothing passes across the body outside `|x| < 13.5 cm` to game a synthetic `max_vis_deg <= 42°` dihedral gate (`line 4582`).
- **`B2` — `M000-F000` coordinate-crush starvation & pinched scapula grooves (`ue5_skeleton_and_lod0.py:4417–4432`):**
  - _Symptom:_ Waist shrank `-4.13 cm` (`27.72 -> 23.59 cm`), hips shrank `-3.72 cm` (`32.40 -> 28.68 cm`), neck became an emaciated stick (`0.935x`) under an oversized head (`board_phase4_locomotion_5builds.png`), chest caved in, and `-8.5 mm` scapula pushes carved diagonal back grooves.
  - _Root cause:_ `_calibrate_support_proportions()` multiplied trunk X by `0.905x`, neck X by `0.935x`, pushed scapulae `-8.5 mm`, and point-shrank hands `0.91x` on top of an already-solved `Stage-B` `lod0.npz['full']` fit.
- **`B3` — `M050-F000` boxy ribcage/waist stretch & lumbar swayback (`ue5_skeleton_and_lod0.py:4433–4450`):**
  - _Symptom:_ Athletic V-taper became wider/flatter at the waist (`26.94 × 19.74 cm -> 27.82 × 18.62 cm`) with `+8.2%` ribcage stretch and exaggerated side-profile lordosis (`BARE PELVIS SIDE CLAY`).
  - _Root cause:_ Hand-coded coordinate multipliers (`rib_x +8.2%`, `pec_x +4.5%`, `waist_x +2.0%`) + global Laplacian smoothing.
- **`B4` — `M100-F000` narrow cylindrical neck on massive shoulders & medial shin lump (`ue5_skeleton_and_lod0.py:4451–4453`):**
  - _Symptom:_ Narrow neck column sitting abruptly on massive horizontal shoulders (`M100_F000_now_pbr__front.png`, missing `c16`'s thick trapezius flare) plus a bumpy medial shin below a melted knee (`motion_overhead_m100`).
  - _Root cause:_ Over-constraining the neck collar toward the narrower anchor curve + Laplacian smoothing across clavicles and patellae.
- **`B5` — `M000-F100` lateral torpedo squash (`-5.73 cm` waist / `-8.92 cm` hip X-crush at `ue5_skeleton_and_lod0.py:4454–4463`):**
  - _Symptom:_ `M000-F100` (`39.74 cm` hip width × `46.15 cm` hip depth!) is narrower side-to-side than front-to-back with crushed thighs (`20.58 cm` vs. `23.97 cm` in `Stage-B`), contradicting `c20-M000-F100.png`'s wide pear-shaped heavy silhouette.
  - _Root cause:_ Multiplying `M000-F100` trunk X by `0.862x` and hip/thigh X by `0.875x` with zero Y scaling solely to force a synthetic check `waist_width(M000-F100) < waist_width(M050-F100)`.
- **`B6` — Fake analytical Gaussian pectoral & navel blobs on `F100` (`ue5_skeleton_and_lod0.py:4472–4489, 4542–4551`):**
  - _Symptom:_ Unnatural horizontal chest ledges and mismatched circular belly-button holes (`14.5 mm` deep pit punched on `M050-F100` vs. `2.5 mm` on `M100-F100`).
  - _Root cause:_ Stamping `np.exp(...)` Gaussian blobs after Laplacian smoothing erased real donor landmarks.
- **`B7` — Broken `F050` midpoint synthesis (`M000-F050`, `M050-F050`, `M100-F050`):**
  - _Symptom:_ Pure `0.5 * (F000 + F100)` (`board_phase2_9grid_bald_lumen.png` Row 2) produced double ghost nipples and sagging chest flaps across the `5.3 cm` `F000 -> F100` landmark drop; `V10`'s replacement (`ue5_skeleton_and_lod0.py:4796–4962`) used `w_body_f1 = 0.28 / 0.32 / 0.36` and `w_limb_f1 = 0.20–0.26` (`M000-F050` hips `31.42 cm` are skinnier than `Stage-B` `M000-F000`!) plus 165 lines of Gaussian belly/flank lumps and a `15.5 mm` circular stomach hole (`M000_F050_now_pbr__front.png`).
  - _Root cause:_ Failing to execute [body-reference-family.md §4](../production-workflows/art-flows/body-reference-family.md#stages-and-advancement)'s **Stage C escalation** (authoring 3 dedicated clean Meshy 3D donors from `c17`, `c18`, `c19`).
- **`B8` — Frozen lean stock-MetaHuman hands, wrists, ankles & feet on `F100` and `M000` (`ue5_skeleton_and_lod0.py:4268–4273`):**
  - _Symptom:_ Skinny bony doll hands/wrists and lean narrow feet protruding from massive `F100` arms and calves (`motion_squat_m100_f100`, `ext_lunge_M100F100`).
  - _Root cause:_ `free_w` clamped `100%` of hand and foot vertices to stock `MH_NeutralMale_Body` instead of tapering radial soft-tissue fullness smoothly into wrists, palms, fingers, ankles, and foot dorsum.

### Category C — `linenBriefs` baseline undergarment defects (`C1`–`C3`)

- **`C1` — Winged diaper/bikini triangle horns, rolled hip muffin-top shelf & thick shell puffiness (`ue5_skeleton_and_lod0.py:1487–2258`):**
  - _Symptom:_ Briefs flare outward `+5–7 mm` at lateral hip corners like winged bikini horns, dig a rolled step shelf into `F050`/`F100` flanks, and look twice as wide as `M000-F000`'s thighs (`board_phase4_locomotion_5builds.png` Col 1).
  - _Root cause:_ `1,600+` lines of stacked rim-snugging + an `"LOD-safe dome"` ballooning interior vertices `+5.4–7.4 mm` outward (`lines 1809–1828`) + mismatched `F050` brief blend weights (`0.14 / 0.16 / 0.25` vs. `0.28 / 0.32 / 0.36` body weights at `line 2101`).
- **`C2` — Giant U-shaped front waistband crater / belly poke-through on `M100-F100` (`board_phase3_mutable_and_lods.png`, `board_phase2_9grid_bald_lumen.png`):**
  - _Symptom:_ The overhanging `M100-F100` belly carves a deep U-shaped crater/hole out of the front center of `linenBriefs`.
  - _Root cause:_ Pulling the center waistband inward under the overhanging `F100` panniculus instead of seating it cleanly in the sub-belly crease with continuous outward clearance matching `f38-M100-F100-covered.glb`.
- **`C3` — `SplitLunge` & `DeepSquat` rear brief fin lift and front thigh pinch (`board_phase4_extreme_poses.png`):**
  - _Symptom:_ Rear brief hem lifts off the glute in `M050 SPLIT LUNGE` and disappears into the belly-thigh crease in `M100-F100 SPLIT LUNGE`.
  - _Root cause:_ Ad-hoc `alpha_f1` cross-build weight mixing (`lines 2639–2655`) + stripping `thigh_*` weights above `pel_z - 0.055` (`line 578`).

### Category D — Dynamic poses, skin weights, neck seam & compression morphs (`P1`–`P6`)

- **`P1` — Neck collar seam rips open into a visible step/ring in `DeepSquat`, `SplitLunge`, `HeadTurn/Nod` & `F100` locomotion:**
  - _Symptom:_ Sharp dark/bright horizontal ring around the base of the neck in `motion_squat_m100_f100`, `ext_lunge_M100F100`, `M050 HEAD TURN/NOD`, and `WALK/RUN M100_F100`.
  - _Root cause:_ `207.62 cm` head vertices bound to `203.2 cm` head bones (`H5` pivot mismatch under `neck_01`/`head` rotation) + diverging `F100` morph slopes above vs. below the 92-vertex collar while custom split normals remained frozen at `Basis`.
- **`P2` — `OverheadReach` (`146°`) anterior pectoral razor fold + `T-Pose` (`90°`) deltoid saddle trench (`motion_overhead_m100`, `ext_tpose_M050`):**
  - _Symptom:_ Sharp diagonal pinch fold with bright white specular glare across both anterior armpits at `146°`, plus concave shoulder trenches at `90°`.
  - _Root cause:_ `_symmetrize_and_condition_8inf_body_weights` (`ue5_skeleton_and_lod0.py:610–637`) stripped `72–76%` of `upperarm_*` and `latissimus_*` weights below `ua_z - 0.070` onto static `spine_03`/`spine_04`, creating a steep shear cliff across the anterior axillary fold.
- **`P3` — `FistClench30` / `WeaponGrip30` dislocated ulnar wrist knob, wavy forearm twist & un-opposed thumb (`motion_fist_m050`, `ext_grip_M100`):**
  - _Symptom:_ Protruding ulnar lump at the wrist, wavy forearm ridges, and a twisted thumb mashed beside the index finger instead of wrapping across the curled fingers.
  - _Root cause:_ `_pose_fist_body` (`lines 3637–3650`) left `lowerarm_twist_01/02` at `0°` identity in standalone poses and applied wrong local Euler axes `(34°, 56°, 38°)` to MetaHuman's angled `thumb_01` bone.
- **`P4` — `DeepSquat` thigh-calf self-intersection & boxy patellae (`M100 DEEP SQUAT`, `motion_squat_m100_f100`):**
  - _Symptom:_ Calves clip deep into hamstrings at `-118°` knee flexion, patellae flatten into angular boxes, and `F100` inner elbows crease like rubber hoses.
  - _Root cause:_ Melted knee topology (`B1`) + unverified `ABP_Body_PostProcess` RBF Pose Driver corrective evaluation at the exact `203.19 cm` bone scale.
- **`P5` — Abrupt concave dents & bottlenecks in `bodyCompression` morphs (`board_phase3_compression_morphs.png`):**
  - _Symptom:_ `compress_waist_belt` carves an hourglass corset waist; `compress_thigh_tuck` gouges concave outer-thigh dents above a sharp mid-thigh shelf; `compress_cuff_wrist` pinches the forearm into a bottleneck.
  - _Root cause:_ `_build_bone_parameterized_compression_morphs` (`lines 776–831`) pushed vertices `-8 to -11 mm` inward over narrow Z-bands regardless of build fullness instead of gentle `2–4 mm` wide-feathered soft-tissue settling scaled by `fullness`.
- **`P6` — `LOD1–LOD3` morph-target & collar-seam normal verification (`board_phase3_mutable_and_lods.png`):**
  - _Root cause:_ Auto-generated `LOD1–LOD3` were only checked on default `M050-F000`; must enable `bRemapMorphTargets = True` and verify collar continuity across `LOD0–LOD3` on `M000-F000`, `M050-F000`, `M100-F000`, and `M100-F100`.

### Category E — `4K` skin, normal, cavity & eye texture defects (`T1`–`T4`)

- **`T1` — Erased painted anatomical value gradients (`eq_ratio_512` division in `export_covered_glb.py:3340, 3487–3492`):**
  - _Symptom:_ `Stage-B BEFORE` had rich, warm anatomical value modulation; `V10` looks flat, dull, monochromatic muddy brown.
  - _Root cause:_ Dividing each donor's texture by its own low-frequency blur (`body_base_lo_512 / don_lo_512`) + `_neutralize_tan_hue(sat_keep=0.88)` wiped out the broad painted value gradients required by [art-direction/decisions.md](../../art-direction/decisions.md).
- **`T2` — 7-patch fallback stitching & pale ghost hands/feet (`export_covered_glb.py:3194–3504`):**
  - _Symptom:_ Pale grey-pink hands and feet visibly mismatched against darker orange-tan forearms/shins (`cycles_wardrobe_01` Row 3, `v10_cycles_bodies_01..03`), plus flat `b_chest_med` solid fills on pelvis/sacrum.
  - _Root cause:_ Excluding hands and feet (`torso_limb_w` at `line 2944`) from torso color matching while stitching 7 blurred `0.png` patches onto donor bakes.
- **`T3` — `F050` anterior torso blur & normal-map wipeout (`export_covered_glb.py:3651–3662`):**
  - _Symptom:_ `F050` chests/stomachs look like featureless airbrushed plastic.
  - _Root cause:_ Box-blurring (`radius=10`) `88%` of the anterior torso albedo and zeroing `88%` of the normal map to hide `F000 + F100` double-nipple ghosting (eliminated cleanly by Stage C `F050` donors!).
- **`T4` — Compressed cavity/AO map (`[0.72, 1.0]` clamp at `export_covered_glb.py:3552`):**
  - _Symptom:_ Muscle sulci, clavicles, serratus, and umbilicus lack crisp PBR shadow depth.
  - _Root cause:_ Over-clamping `ao_cav` to `[0.72, 1.0]` after erasing donor albedo gradients.

### Category F — UE 5.8 shaders, lighting, cameras, Mutable & premature wardrobe regressions (`U1`–`U5`)

- **`U1` — Uncalibrated UE 5.8 skin/eye shaders, harsh no-GI shadows & wide-angle lens distortion:**
  - _Root causes verified in `apps/unreal/`:_
    1. **`MM_CharacterSkin` double-tinting (`build_character_studio.py:363–377`, `OpenLegendArt.h:28`, `OpenLegendMutableCharacter.h:66`):** Multiplied already-colored skin textures by `MelaninTint (0.86, 0.78, 0.71)` × `UndertoneTint (1.03, 0.97, 0.92)` (`0.65x` blue crush -> orange-tan mud) and crushed `Cavity` to `0.38`. Default neutral tints must be `(1.0, 1.0, 1.0)`.
    2. **Single static skin map in `CO_HumanBase` (`build_mutable_human_base.py`):** Bound only `M050-F000`'s skin/normal maps across all slider values, stamping lean 6-pack normals onto fat `F100` bellies (`MUTABLE M100-F100`).
    3. **`SP_CharacterSkin` excessive `1.35 cm` orange SSS (`build_character_studio.py:337–339`):** Saturated `(1.0, 0.28, 0.10)` subsurface scattering blurred `LOD0` muscle relief into waxy clay and made ears glow neon orange.
    4. **`MM_Eye` procedural iris override (`build_character_studio.py:457–487`, `OpenLegendArt.h:30`):** Overrode `Col 1` eye textures with off-center `IrisCenter=(0.48, 0.51)`, `IrisRadius=0.168`, and neon blue-green `IrisTint=(0.72, 0.86, 0.94)` (`MUTABLE MELANIN+IRIS 1:1`).
    5. **Economical no-GI shadow crush & `42°–50°` wide-angle close-up cameras:** `DefaultEngine.ini` (`r.DynamicGlobalIlluminationMethod=0`, `FXAA`) lacked balanced hemisphere fill light, and `42°–50°` close-up FOV fisheye-distorted faces compared to Cycles.
- **`U2` — `ReferenceHeightCm` synchronization (`apps/unreal/tools/current-art.json:103`, `OpenLegendArt.h:58`):**
  - _Root cause:_ `ReferenceHeightCm = 203.19f` drifted `4.43 cm` away when `V10` inflated stature to `207.62 cm`. Locking the native rest frame back to `Col 1` + `Stage-B`'s exact `203.19 cm` (`2.0319 m`) restores exact `1:1` synchronization (verified via automated receipt assertion).
- **`U3` — `OpenLegendMutableCharacter.cpp:510` activates `compress_under_briefs = 1.0f` when wearing `linenBriefs`:**
  - _Root cause:_ Setting `compress_under_briefs = !bHasLegs ? 1.0f : 0.0f` dented pelvic skin inward beneath `linenBriefs` fitted to uncompressed (`0.0`) anatomy. Must default to `0.0f`.
- **`U4` — Premature `Wayfarer`, `Archer a01`, and `Full Plate p01` regressions built onto broken `V10` bodies (`cycles_wardrobe_01..05`):**
  - _Symptoms verified in matched Cycles:_
    - **Wayfarer (`g01–g05`):** Oversized pale `V10` head + pale ghost hands; `g05` cloak shoulders puffed into stiff `+3–4 cm` football-pad humps with a rolled sausage collar; `g01` tunic skirt flared into a stiff lampshade; `g03` trousers ballooned into wide stove-pipes.
    - **Archer (`a01`):** Scooped sagging neckline exposing a wrinkled green rug at the throat instead of `Set A` / `Nov 29`'s crisp high dark collar; droopy melted pauldrons; baggy wrinkled green sleeves; wide splayed tassets and stove-pipe boots.
    - **Full Plate (`p01`):** Blown-out flat white-silver chrome (`0` dark tempered-steel contrast vs. `Set A` & `Nov 29`); **missing thigh cuisses** (bare grey smooth legs!); **missing sabaton lames** (flat duck-paddle feet); tiny shrunken floating knee poleyns; crumpled rear culet; marshmallow gauntlets.
  - _Root cause:_ Skipping the hard Cycles body approval gate during `1:00–8:00 AM` quiet hours and running automated voxel/shrinkwrap scripts (`ue5_armor_retopo.py`) onto the unapproved `207.62 cm` `V10` body.
- **`U5` — Script accumulation in `ue5_lod0_head_fitter.py` & `ue5_skeleton_and_lod0.py`:**
  - _Root cause:_ Layering 20+ iterative hotfix passes (`7,100+` combined lines of competing coordinate boxes, Laplacian loops, and blend overrides) instead of keeping clean modular stages from verified inputs.

---

## 4. Keep vs. clean-restart architecture decision

To prevent the next AI session from inheriting `V10`/`V8e`'s tangled hotfixes, follow this explicit per-layer disposition:

| Asset / code layer                                                                                                          | Decision                     | Exact instruction                                                                                                                                                                                                                                  |
| --------------------------------------------------------------------------------------------------------------------------- | ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Pinned `Col 1` head (`v2/body-M050-F000/covered.glb`, `headSkin.npz#reference`, `0.png..5.png`)                             | **KEEP verbatim (`$0`)**     | Sole head/face/eye/brow/teeth authority (`203.19 cm` native rest frame).                                                                                                                                                                           |
| Pinned `c14–c22` 2D sheets, 6 `Stage-B` `fits/<ID>/lod0.npz['full']`, 6 `donors/<ID>/model.glb`, `export/f*-covered.glb`    | **KEEP verbatim (`$0`)**     | Crisp, un-melted `203.19 cm` body & briefs inputs before `V10`'s Laplacian melt and X-crush hacks.                                                                                                                                                 |
| Neutral UE 5.8 `LOD0` topology containers (`MH_NeutralMale_Body.fbx`, `MH_NeutralMale_Head.fbx`) & `1:1` BFS bijection      | **KEEP verbatim (`$0`)**     | Clean manifold `LOD0` topology & UV containers.                                                                                                                                                                                                    |
| 3 `F050` midpoint builds (`M000-F050`, `M050-F050`, `M100-F050`)                                                            | **CLEAN STAGE C ESCALATION** | Commission 3 clean Meshy 3D donors from `c17`, `c18`, `c19` (`~$3.60–$4.50` total within the `\$10` task allowance) and fit through `person-transfer.py` `LOD0` solve (`0` ghosting, `0` Gaussian blobs).                                          |
| `ue5-body-v1/zero_warp_family_v1/`, `ue5-body-v1/textures_4k/`, `ue5-wardrobe-v1/`                                          | **RETIRE / DO NOT READ**     | Blocked in `forbiddenInputs`; write all new clean outputs into fresh external folders `$OPEN_LEGEND_ASSET_WORKSPACE/ue5-character-v2/` and `$OPEN_LEGEND_ASSET_WORKSPACE/ue5-wardrobe-v2/`.                                                        |
| `ue5_lod0_head_fitter.py` donor-NICP & Gaussian facial surgery (`solve_m050_lod0_head`, `deform_m050_lod0_head_to_support`) | **REPLACE CLEANLY**          | Replace with deterministic `Col 1 -> LOD0` exact UV (`U_mh = 2*U_col1, V_mh = V_col1`) + subdivision/biharmonic surface transfer + `0.000 mm` 9-build head lock + `1..8`-hop harmonic neck-collar weld.                                            |
| `ue5_skeleton_and_lod0.py` `_fair_body_dihedrals`, `_calibrate_support_proportions`, `F050` blobs & `+7.4 mm` brief dome    | **PURGE HACKS / REBUILD**    | Keep clean `1:1` BFS transfer, local `< 30`-tri cuticle untangle, 14 bone-parameterized watertight clip proxies, and FBX/shape-key exporters; delete all global Laplacian melts, X-crush multipliers, `F050` Gaussian blobs, and brief ballooning. |
| `export_covered_glb.py` `eq_ratio_512` gradient eraser, `freckle_w` brow eraser & dark-grey sclera                          | **REPAIR CLEANLY**           | Transfer `Col 1` `0.png`/`1.png`/`3.png`/`4.png` cleanly for Head/Eyes/Teeth (intact brows & `~0.82` off-white sclera); bake per-build `4K` Body maps preserving donor value gradients and unified hand/foot/torso/collar skin tone.               |
| `apps/unreal/` C++ (`OpenLegendMutableCharacter`, `OpenLegendShowcase`) & Python Interchange/Studio tools                   | **REUSE + APPLY 6 FIXES**    | Sound architecture; apply the 6 shader/tint/SSS/eye/compression/camera/lighting calibrations in Phase 5 after `Gate 1` and `Gate 2` Cycles approvals.                                                                                              |

---

## 5. Phased execution plan

### Phase 1 — Exact Column 1 canonical head transfer & synchronized `203.19 cm` `.dna` rig

1. **Verify all pinned hashes upfront:**
   - Call `runtime_env.resolve_verified_ue5_canonical_head_sources()` and `runtime_env.resolve_verified_ue5_support_sources()` at startup. Fail closed if AWS S3 restore is needed and credentials are expired (ask Mike to run `aws login --profile openlegend --region us-east-2`).
2. **Deterministic `Col 1` -> UE 5.8 `LOD0` head transfer in native `203.19 cm` rest space:**
   - Map `Col 1` (`2026-11-25-garment-authoring-proof/v2/body-M050-F000/covered.glb` `headSkin`, `6,185` verts == MetaHuman `LOD1` head with `U_mh = 2.0 * U_col1`, `V_mh = V_col1`) directly onto `MH_NeutralMale_Head.fbx` Slot 0 (`24,414` verts) in the exact `203.19 cm` frame (`0.0 mm` scale inflation, `0` donor-NICP, `0` Gaussian feature offsets, `0` synthetic eyelid squint).
   - Transfer `eyeLeft` (`Slot 3`), `eyeRight` (`Slot 4`), `teeth` (`Slot 1`), `oral`, and `lashes`/`lacrimal` slots directly to `Col 1`'s exact eyeball sphere centers (`[±3.15, -7.45, 192.15] cm` in native `203.19 cm` space), oral opening, and palpebral rims (`0` eyeball pop, `0` lid-to-cornea clipping).
3. **Synchronized `203.19 cm` `Body.dna` (`342` bones) & `Face.dna` (`875` bones) alignment:**
   - Conform `Body.dna` (`342` bones + `ABP_Body_PostProcess` RBF `Pose Driver`) to the exact `203.19 cm` `M050-F000` `LOD0` body via `conform_body_to_target` + `set_body_mesh(..., reposition_helper_joints=True)`.
   - Align `Face.dna` (`875` RigLogic joints) directly to the `203.19 cm` `Col 1` `LOD0` head landmarks—**never** letting `import_from_template` overwrite head vertices—asserting:
     - `FACIAL_L_Eye` and `FACIAL_R_Eye` rest heads match the geometric centers of `Slot 3` and `Slot 4` eyeballs to **`<= 0.10 mm`** (fixing `V10`'s `39.5 mm` error!);
     - Eyelid, lip, and jaw RigLogic bones sit **`<= 1.0 mm`** from their `Col 1` `LOD0` anatomical landmarks;
     - Every shared bone (`root`, `pelvis`, `spine_01..05`, `clavicle_l/r`, `neck_01`, `neck_02`, `head`) has **bit-for-bit identical world rest matrices (`0.000 mm` / `0.000°`)** in `SK_HumanMale_Body_LOD0.fbx` and `SK_HumanMale_Head_LOD0.fbx`.
4. **Canonical `4K` Head, Eye & Teeth textures (`Col 1` fidelity):**
   - Build `T_HumanMale_Head_BaseColor.png` (`4096²`) and `T_HumanMale_Head_Normal.png` (`4096²`) directly from the left half (`U ∈ [0, 0.5]`) of `Col 1`'s `textures/0.png` and `1.png`, **retaining `100%` of `Col 1`'s painted eyebrows, lash-line definition, and warm facial skin tone** (zero `freckle_w` brow erasure!).
   - Build `T_HumanMale_Eyes_BaseColor.png` directly from `Col 1`'s `textures/3.png` (warm hazel-brown iris + clean `~0.82` off-white sclera) and `T_HumanMale_Teeth_BaseColor.png` from `textures/4.png`.
5. **Phase 1 Self-Check in Matched Blender Cycles:**
   - Render a `1:1` 4-row × 2-column matched Cycles head comparison (`Col 1 Pre-UE5 GLB` vs. `New UE5 LOD0 Head FBX` across `PBR Front`, `Clay Front`, `PBR 3/4`, `PBR 90° Profile`, plus `RigLogic Blink` and `Eye Gaze ±15°` checks) and verify visual indistinguishability before proceeding to Phase 2.

### Phase 2 — Clean 9-build `LOD0` body family, Stage C `F050` midpoints, sleek `linenBriefs`, `4K` maps & motion

1. **Commission & fit the 3 Stage C `F050` midpoint 3D donors (`M000-F050`, `M050-F050`, `M100-F050`):**
   - Using the approved 3-view turnaround sheets `c17-M000-F050.png`, `c18-M050-F050.png`, and `c19-M100-F050.png` (front/side/back panels cropped cleanly at equal scale), generate 3 clean Meshy multi-image-to-3D donors (`~$3.60–$4.50` total within the standing `\$10` task allowance; log exact job IDs, hashes, and spend).
   - Fit `M000-F050`, `M050-F050`, and `M100-F050` onto the `203.19 cm` `LOD0` body topology through `scripts/art/person-transfer.py` (`scripts/art/person_transfer/`) using the exact same `LOD0` solver as the 6 Stage-B supports, and record their `donors/<ID>/model.glb` and `fits/<ID>/lod0.npz` SHA-256s in `foundation-sources.json`.
2. **Transfer all 9 `(M, F)` `LOD0` bodies cleanly (`0` global Laplacian melt, `0` X-crush hacks):**
   - Map all 9 `fits/<ID>/lod0.npz['full']` arrays onto `MH_NeutralMale_Body.fbx` via the exact `1:1` BFS isomorphism (`0` mismatches).
   - Run **only** local intrinsic self-inversion untangling (`untangle_body_with_cuticle_safety`, `< 30` cuticle/crease vertices) and local pin-border seam fairing where needed—**banning** global `140–960`-pass dihedral Laplacian smoothing and `_calibrate_support_proportions` coordinate crushes so `Stage-B`'s crisp clavicles, ribs, serratus, 6-pack abs, patellae, tibial crests, and `M000-F100` wide pear silhouette survive `100%` intact.
   - Add smooth anatomical soft-tissue extremity tapering across wrists, palms/hand dorsum, fingers, ankles, and foot dorsum driven by `(muscleMass, fullness)` (keeping soles planted flat at `Z = 0` and finger joint centers aligned) so `F100` builds have full fleshy hands/feet matching `c20–c22` and `M000-F000` has naturally slender hands/feet matching `c14`.
3. **Enforce `0.000 mm` canonical head lock + seamless `1..8`-hop neck-collar weld across all 9 builds:**
   - For every build `bid` in `M{000,050,100}-F{000,050,100}`, hold **every head vertex `> 8` geodesic hops above the 92-vertex neck collar** (100% of face, cheeks, jowls, chin, jaw, ears, cranium, eyes, teeth, lashes) at **`0.0000 mm` displacement** from the Phase 1 `Col 1` `LOD0` head.
   - Solve strictly the `1..8`-hop lower-neck collar band via biharmonic SPD boundary interpolation so the 92-vertex head border matches each build's 92-vertex body collar to **`0.0000 mm` position** and **`<= 0.5°` cross-seam normal continuity** across all 9 builds.
4. **Fit sleek `1.5–2.5 mm` `linenBriefs` across all 9 uncompressed bodies:**
   - Fit `scripts/art/person_transfer/linen_briefs.py` directly from `Stage-B` `export/f*-covered.glb` (for `F000`/`F100`) and the 3 Stage C `F050` donor brief rims at a clean **`1.5–2.5 mm` outward normal offset** over natural uncompressed (`0.0`) anatomy—zero `+7.4 mm` balloon domes, zero winged hip horns, zero rolled hip shelves, and smooth sub-panniculus waistband seating on `M000-F100` / `M050-F100` / `M100-F100` (`0` U-shaped front crater!).
5. **Bake gradient-preserving `4096²` per-build Body PBR maps:**
   - Bake `4096²` `BaseColor`, `MikkTSpace` `Normal`, `Roughness`, `Cavity` (`>= 0.55` natural floor, never clamped to `[0.72, 1.0]`), and `SSS Thickness` for each build from its clean 3D donor **preserving** broad painted anatomical value gradients (no `eq_ratio_512` division wipeout!), unifying extremity (hands/feet), pelvis, torso, and 92-edge neck-collar tone seamlessly with `T_HumanMale_Head_BaseColor.png`.
6. **Repair dynamic poses, `8`-influence weights & gentle `bodyCompression` morphs:**
   - Preserve smooth physiological `upperarm_* -> clavicle_* -> spine_04` axillary weight gradients (eliminating `OverheadReach`'s anterior pectoral razor fold and `T-Pose`'s deltoid trench).
   - Fix `FistClench30` / `WeaponGrip30` by distributing `lowerarm_twist_01/02` (`33% / 67%` of hand pronation/supination) and rotating `thumb_01..03` around MetaHuman's true carpometacarpal opposition axis (`0` wrist lump, clean wrapped fist).
   - Author the 6 canonical `bodyCompression` morphs (`compress_waist_belt`, `compress_chest_corset`, `compress_calf_boot`, `compress_cuff_wrist`, `compress_thigh_tuck`, `hat_hair_flatten`) with wide feathered transitions and **`2–5 mm` soft-tissue-scaled amplitudes** (`0` hourglass gouges or mid-thigh shelves; `compress_under_briefs = 0.0` by default), plus the 14 watertight Mutable `Clip Mesh With Mesh` proxy FBXs.

### Phase 3 — HARD GATE 1: Matched Blender Cycles 9-body & head owner sign-off (`MANDATORY STOP`)

Render all Gate 1 boards in **matched high-fidelity Blender Cycles** (`0.00%` aspect squish, identical camera/lighting to `cycles_head_comparison_pre_ue5_vs_now.png` and `Stage-B` boards), embed them in a review artifact, inspect every panel cold across the full frame before reading numeric receipts, and **STOP FOR EXPLICIT HUMAN DEVELOPER APPROVAL**:

1. **Board 1 — Canonical Head & Eye `1:1` Verification:** `Col 1 Pre-UE5 Head` vs. `New UE5 LOD0 Head` (`PBR Front`, `Clay Front`, `PBR 3/4`, `PBR 90° Profile`) + all 9 builds' head/neck crops proving **`0.000 mm` facial/cranial drift** across `F000`, `F050`, and `F100`, crisp painted brows/lashes, natural warm sclera/iris, and seamless neck-collar weld.
2. **Boards 2–4 — Full 9-Build `(M, F)` Comparison (`F000` Lean, `F050` Midpoints, `F100` Heavy):** Side-by-side **`2D Target (c14–c22) | Pre-UE5 / Stage-B Before | New UE5 LOD0 PBR | New UE5 LOD0 Clay`** across `Front`, unobstructed (`arms-hidden`) **`90° Side Profile`**, `Back`, and `3/4`, plus a `3×3` All-9 Front PBR & Clay overview grid.
3. **Board 5 — Bare Pelvis/Glute Clay & 6 `bodyCompression` Morphs:** Unmasked bare pelvis/glute clay (`Front`, `90° Side`, `Back`, `1:1`) + all 6 `bodyCompression` morphs on `M050-F000` and `M100-F100`.
4. **Board 6 — Held-Out Dynamic Motion Poses in Blender Cycles:** `T-Pose 90°`, `Overhead Reach 150°`, `DeepSquat`, `SplitLunge`, `30-Bone Fist/Weapon Grip (1:1)`, `RigLogic Blink (1:1)`, `Head Turn/Nod`, and `Idle / Walk / Run` across 5 contrasting builds (`M000-F000`, `M050-F000`, `M100-F000`, `M050-F100`, `M100-F100`) verifying `0.000 mm` neck-seam step, `0` pectoral razor folds, `0` wrist knobs, `0` brief craters, and full hand/foot continuity.

> **HARD STOP (`GATE 1`):** Do **not** touch `g01`–`g05`, `a01`, `p01`, or `apps/unreal` imports until Mike explicitly replies in chat approving all 9 bodies and the canonical head on the Gate 1 Blender Cycles boards.

### Phase 4 — Modular wardrobe rebuild on the Gate-1-approved 9-body foundation & Cycles `Gate 2` (`STRICTLY AFTER GATE 1 APPROVAL`)

Once Mike approves `Gate 1` in chat, pin the approved `ue5-character-v2` family in `foundation-sources.json` (`activeBodyFamily`) and author/re-drape the three wardrobe suites cleanly into `$OPEN_LEGEND_ASSET_WORKSPACE/ue5-wardrobe-v2/` via `scripts/art/garment-fit.py` and `armor_prep.py` / `armor_align.py` / `armor_rig.py` (enforcing `scripts/art/check-garment-scripts.py`):

1. **Wayfarer 5-Piece Suite (`g01` Tunic, `g02` Quilted Vest, `g03` Trousers, `g04` Boots, `g05` Hooded Cloak):**
   - Drape `g01` (`sleeved_top`), `g02` (`45°` diamond-quilted `sleeveless_vest` over armless `g01` dress form, 3 material slots `MM_Cloth` + `MM_Leather` + `MM_Metal`), `g03` (`untucked` + `tucked` tailored trousers, zero stove-pipe ballooning!), `g04` (sculpted mirror-paired boots + `compress_calf_boot` + `groundSupport`), and `g05` (arms-down `cloak_panel` matching **`Nov 25`'s sleek natural shoulder seating and full length—zero `+3–4 cm` football-pad shoulder humps or sausage collar!**).
2. **Archer 4-Piece Leather Armor + Separable Cowl (`a01`):**
   - Clean `≤ 30–48`-chart quad retopo + `4K -> 2K` `EMIT`/`MikkTSpace` cage bake from `donors/a01_{torso,legs,gloves,boots}/model.glb` onto the Gate-1-approved `203.19 cm` body at slim `1.5–3 mm` ease—restoring `Set A` / `Nov 29`'s **crisp high dark collar** (zero sagging scooped green throat rug!), flush contoured pauldrons, tailored quilted sleeves, clean uncreased diagonal baldric, **30-bone articulated leather gloves**, and sleek ranger boots.
3. **15th-Century Modular Full Plate Armor + Closed & Open-Visor Armets (`p01`):**
   - Clean `≤ 30–48`-chart hard-surface retopo (`customdata_custom_splitnormals_clear()`, hard bevels = UV seams, Weighted Normals) + `4K -> 2K` `EMIT`/`MikkTSpace` cage bake from `donors/p01_{helm,torso,legs,gauntlets,sabatons}/model.glb` with **dark tempered steel PBR values matching `Set A` & `Nov 29`** (never blown-out white chrome!), **complete articulated thigh cuisses, knee poleyns (`50/50` bisector), greaves, multi-lame sabatons, intact V-shaped rear culet, 30-bone steel gauntlets**, continuous dark arming doublet/hose + `MM_Chainmail` voiders behind open joints, and both closed + open-visor helmet variants exposing the approved `Col 1` face.
4. **HARD GATE 2 (Matched Blender Cycles Wardrobe Sign-Off Stop):**
   - Render matched Blender Cycles comparison boards (`2D Set A Target | Pre-UE5 Nov 25 / Nov 29 Cycles Baseline | New PBR | New Clay`) for `Wayfarer`, `Archer a01`, and `Full Plate p01` across `Front`, `Left`, `Back`, `3/4`, **`5` body builds (`M000-F000`..`M100-F100`)**, and dynamic poses (`Idle`, `Walk`, `Run`, `150°` overhead reach, `DeepSquat`, `30`-bone weapon grip). **Stop and obtain Mike's explicit chat sign-off before Phase 5 UE 5.8 cutover.**

### Phase 5 — UE 5.8 calibration, Mutable assembly, live Win64 verification & S3 archival (`Gate 3`)

After `Gate 2` Cycles approval, bring `apps/unreal` into visual parity with Blender Cycles and complete live runtime qualification:

1. **Apply all 6 UE 5.8 look-dev, shader, and Mutable fixes in `apps/unreal/`:**
   - **Fix 1 (`ReferenceHeightCm`):** Verify `ReferenceHeightCm == 203.19f` in `apps/unreal/Source/OpenLegend/Private/OpenLegendArt.h` and `apps/unreal/tools/current-art.json` matches `lod0_transfer_receipt.json` (`nativeStatureCm`) to `< 0.1 mm` so `178.0 cm` actor scale is exact.
   - **Fix 2 (`compress_under_briefs`):** Set default `compress_under_briefs = 0.0f` in `OpenLegendMutableCharacter.cpp:510` when wearing `linenBriefs`.
   - **Fix 3 (`MM_CharacterSkin` neutral defaults & per-build `4K` textures):** Change default `MelaninTint` and `UndertoneTint` to `(1.0f, 1.0f, 1.0f)` across `build_character_studio.py`, `build_mutable_*.py`, `OpenLegendArt.h`, and `OpenLegendMutableCharacter.h`; restore natural `Cavity` strength (`~0.85–1.0`); and wire per-build `4K` Body `BaseColor`/`Normal`/`SkinMasks` texture switching/blending across `(muscleMass, fullness)` inside `CO_HumanBase`.
   - **Fix 4 (`SP_CharacterSkin` calibrated SSS):** Reduce SSS scatter radius and red-orange saturation in `build_character_studio.py` so `LOD0` muscle grooves stay as crisp as Cycles without waxy blur or neon-orange ears.
   - **Fix 5 (`MM_Eye` neutral defaults):** Set `IrisTint = (1.0f, 1.0f, 1.0f)` and align `IrisCenterU/V` & `IrisRadius` directly to `T_HumanMale_Eyes_BaseColor` (`Col 1`'s warm hazel-brown iris + clean off-white sclera) with zero blue-green override.
   - **Fix 6 (`L_CharacterStudio` camera & dual-tier lighting parity):** Enforce `12°–16°` telephoto FOV (`~100–135 mm` portrait lens, `0` wide-angle fisheye) and add balanced studio sky/hemisphere fill + `TSR`/`TAA` in both **Lumen** (`daylight`, `shade_fire`) and **Economical** (`DefaultEngine.ini`) captures, placing **Blender Cycles vs. UE5 Lumen vs. UE5 Economical** side-by-side to prove UE5 matches the approved Cycles look.
2. **Qualify full UE 5.8 runtime features, performance & S3 archival:**
   - Verify `CO_HumanBase` + `CO_ModularWardrobe` (`CustomizableObjectNumBoneInfluences=Eight`, `Clip Mesh With Mesh`, `Skeletal Mesh Reshape`, live equip/unequip/mix-and-match across all 9 builds, RGB dye/wear presets), `g05` `ChaosClothAsset`, `p01` `RBAN` colliding pauldrons/fauld/culet/tassets + `AnimDynamics` straps, optional modular **Groom** hair (`None`/bald default + `hat_hair_flatten`), and morph-remapped `LOD0–LOD3`.
   - Run packaged Win64 in-world verification (`OpenLegendShowcase` / live client) and `Unreal Insights` `1`- and `4`-actor profiling against [A3D04–A3D06](../limits/3d-pixel-art.md#a3d04--mesh-complexity) (`80k–120k` assembled hero `LOD0`, `<= 256` joints, `8` influences, `<= 16` mats) and [A3D12](../limits/3d-pixel-art.md#a3d12--performance-targets-and-device-profiles).
   - Publish final editable masters, textures, `.dna`, `.fbx`/`.usd`, Cycles + UE5 boards, and profiling traces to private S3 (`ol-game-assets`) and verify clean restore hashes.

---

## 6. Maintained records

- **Superseded project plans (marked `Canceled` 2026-12-06):** [Unreal Engine 5 body foundation and character studio upgrade plan](ue5-body-foundation-upgrade-plan.md), [Unreal Engine 5 modular wardrobe and armor upgrade plan](ue5-modular-wardrobe-upgrade-plan.md).
- **Machine-readable source manifests:** [`scripts/art/person_transfer/foundation-sources.json`](../../scripts/art/person_transfer/foundation-sources.json), [`scripts/art/wardrobe-sources.json`](../../scripts/art/wardrobe-sources.json).
- **Workflow owners:** [Body reference families](../production-workflows/art-flows/body-reference-family.md), [People built from parts](../production-workflows/art-flows/people.md), [Modular wardrobe](../production-workflows/art-flows/wardrobe.md), [3D models](../production-workflows/art-flows/3d-models.md), [Tools and defaults](../production-workflows/art-flows/tools.md), [Production packages](../production-workflows/art-flows/production.md), [Animation authoring](../production-workflows/art-flows/animation.md).
- **Design, limits, and trackers:** [People-from-parts feature spec](people-from-parts-feature-spec.md), [People-from-parts tech design](people-from-parts-tech-design.md), [People-from-parts authoring contract](people-from-parts-authoring-contract.md), [Bundled human appearance profile](../worlds/base/people-appearance.md), [Unreal Engine 5 migration tech design](unreal-engine-5-migration-tech-design.md), [3D art limits (`A3D04–A3D06`, `A3D12`)](../limits/3d-pixel-art.md), [People tracker (`PPL03–PPL07`)](../maintainers/art/people.md), [MetaHuman POC tracker (`MHP08–MHP11`)](../maintainers/art/metahuman-poc.md), [UE5 migration tracker](../maintainers/unreal-engine-5-migration.md).

---

## Project resync

_Last resync: 2026-12-06 12:38 EST_

### Current state and next action

- **Agreed outcome:** Deliver the owner-confirmed Column 1 Pre-UE5 canonical head (`0.000 mm` facial/cranial drift across all 9 builds) + all 9 finished `(M, F)` `LOD0` body builds (6 un-melted `Stage-B` supports + 3 Stage C dedicated `F050` 3D donors from `c17`–`c19`) + sleek `linenBriefs` + `4K` maps + dynamic poses, **stop for explicit Human Developer Cycles approval at `Gate 1`**, then rebuild `Wayfarer g01–g05`, `Archer a01`, and `Full Plate p01` for Cycles `Gate 2` approval, and finally calibrate UE 5.8 shaders/lighting/cameras + Mutable/Win64 runtime for `Gate 3`.
- **What is completed right now:**
  - Old parent thread (`d18962fd`) stopped cleanly at safety checkpoint `766d3d0c`; daemon watchdog cron cancelled.
  - Exhaustive 32-issue audit completed across Cycles boards, UE5 motion/compression/Mutable captures, code (`ue5_lod0_head_fitter.py`, `ue5_skeleton_and_lod0.py`, `export_covered_glb.py`, `apps/unreal/`), and quantitative Blender mesh/bone audits (`v10_audit_metrics.json`).
  - Confirmed `Col 1` (`2026-11-25-garment-authoring-proof/v2/body-M050-F000/covered.glb`) == `fits/M050-F000/headSkin.npz['reference']` to `0.00096 mm` in the exact `203.19 cm` rest frame of `Stage-B` `fits/<ID>/lod0.npz['full']`, with exact MetaHuman `LOD1 -> LOD0` UV correspondence (`U_mh = 2*U_col1`, `V_mh = V_col1`).
  - Pinned `Col 1` canonical head + textures + Stage C `F050` rules + `forbiddenInputs` in `scripts/art/person_transfer/foundation-sources.json` and `scripts/art/wardrobe-sources.json`, and added `resolve_verified_ue5_canonical_head_sources()` in `scripts/art/person_transfer/runtime_env.py`.
- **Next action for the fresh conversation:** Start **Phase 1** (`Col 1 -> UE 5.8 LOD0` deterministic head transfer + synchronized `203.19 cm` `Body.dna`/`Face.dna` alignment with `< 0.1 mm` `FACIAL_L/R_Eye` center match + `Col 1` `4K` head/eye/teeth maps) into `$OPEN_LEGEND_ASSET_WORKSPACE/ue5-character-v2/`, verify `1:1` Cycles parity against `Col 1`, then execute **Phase 2** (3 Stage C `F050` Meshy donors + all 9 un-melted bodies + `0.000 mm` head lock + sleek `linenBriefs` + poses/morphs) and **STOP AT GATE 1** with matched Blender Cycles boards for Mike's explicit approval.
- **Remaining task budget:** Full standing `\$10` task allowance available (`~$3.60–$4.50` expected for the 3 Stage C `c17`–`c19` Meshy 3D donors).

### Learnings so far

1. **Never ban `Col 1` over a synthetic `1.12–1.18` skull-ratio number:** Normal human mesocephalic skulls (`Col 1`) have `D/W ≈ 1.288` (`14.26 × 18.37 cm` at `178 cm`). Mislabeling `Col 1` as `"elongated"` forced `V10` onto blurry full-body Meshy head scans + `+15.5%` head inflation (`207.62 cm`), which simultaneously ruined facial likeness AND desynced `875` `.dna` facial bones by `32–40 mm`.
2. **Never let UE 5.8 `import_from_template` overwrite sculpted head geometry (`Col 2`):** MetaHuman's PCA face solver warps facial proportions and pops eyeballs out of their sockets. Align `.dna` joints directly to our `203.19 cm` `Col 1` landmarks while keeping our exact `Col 1` `LOD0` vertices.
3. **Hold `100%` of the head/face at `0.000 mm` delta across all 9 builds:** Morphing cheeks, jowls, double chins, or skulls on `F050`/`F100` (`+48–55 mm` in `V10`) turns body presets into different people and rips the neck seam open under rotation.
4. **Never run global dihedral Laplacian smoothing or X-crush multipliers on `Stage-B` `lod0.npz['full']`:** `960 + 280` Laplacian passes melted `Stage-B`'s crisp muscles/knees/clavicles, and `0.862x` X-crushes turned `M000-F100` into a laterally squashed torpedo.
5. **Use Stage C dedicated 3D donors (`c17`–`c19`) for `F050`:** Because `F000` (high landmarks, carved abs) and `F100` (`5.3 cm` lower landmarks, overhanging apron) cannot linearly average cleanly, both `0.5 * (F000 + F100)` and `V10`'s `0.28`-weight Gaussian blobs fail visually.
6. **Hard Cycles owner-approval stop (`Gate 1`) overrides `1:00–8:00 AM` quiet hours:** Advancing to wardrobe on unapproved bodies destroyed `Wayfarer`, `Archer a01`, and `Full Plate p01` simultaneously.

### References in use

- Master plan: `docs/projects/ue5-character-and-wardrobe-master-plan.md`
- Source manifests: `scripts/art/person_transfer/foundation-sources.json`, `scripts/art/wardrobe-sources.json`, `scripts/art/person_transfer/runtime_env.py`
- Art workflows: `docs/production-workflows/art-flows/body-reference-family.md`, `docs/production-workflows/art-flows/people.md`, `docs/production-workflows/art-flows/wardrobe.md`
- Blender & transfer tooling: `scripts/art/blender_scene.py`, `scripts/art/person-transfer.py`, `scripts/art/person_transfer/linen_briefs.py`, `scripts/art/person_transfer/export_covered_glb.py`, `scripts/art/garment-fit.py`, `scripts/art/check-garment-scripts.py`
- Unreal studio & Mutable runtime (Phase 5 only, after Gates 1 & 2): `apps/unreal/tools/build_character_studio.py`, `apps/unreal/tools/build_mutable_human_base.py`, `apps/unreal/tools/build_mutable_wardrobe.py`, `apps/unreal/Source/OpenLegend/Private/OpenLegendArt.h`, `apps/unreal/Source/OpenLegend/Private/OpenLegendMutableCharacter.cpp`
