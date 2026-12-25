# Build an adjustable body family from visual references

**Design for a bounded experiment; production qualification remains gated.** This **Level-3 human-body-grid** procedure authors corresponding, reference-led multi-build `(muscleMass, fullness)` body grids and compiles them into OpenLegend's character evaluator and **Unreal Engine 5 (`UE 5.9`)** Skeletal Mesh Morph Targets / **Mutable** `Customizable Object`s (see [How to read the art workflow docs](reading-guide.md)). [MHP10](../../maintainers/art/metahuman-poc.md#peacock-anatomy-controls) owns first body/shirt acceptance; [PPL05–PPL07](../../maintainers/art/people.md#family-asset-delivery) own broader sex-base, age, and structural coverage; the [family authoring contract](../../projects/people-from-parts-authoring-contract.md) owns file schemas. _(Skip this page when authoring clothing or armor—use [wardrobe.md](wardrobe.md) instead.)_

**Read companion owners instead of duplicating rules inline:**

- **Human anatomical, sex-frame (`masculine` vs. `feminine`), physique-regime (`M000`, `M100`, `F050`, `F100`, `Age`) & 7-region checklist:** [Character anatomy](character-anatomy.md)
- **UE 5.9 MetaHuman `LOD0` topology, `.dna` skeleton, `875`-bone facial rig & `4K` bake mechanics:** [Meshy-to-UE5 transfer (Parts 1–3)](meshy-to-ue5-transfer.md)
- **Universal visual comparison loop, cold check & blind critique:** [Art workflow §5](README.md#5-review-with-developer)

## Contents

1. [Outcome and boundaries](#1-outcome-and-boundaries) · 2. [Inputs and authority](#2-inputs-and-authority) · 3. [Controls](#3-controls-independent-inputs-interacting-anatomy) · 4. [Sampling plan](#4-sampling-plan-and-model-counts) · 5. [Concept generation and donors](#5-concept-generation-and-source-admission) · 6. [Measurements and fidelity gates](#6-measurements-and-whole-body-acceptance) · 7. [Surface transfer](#7-transfer-the-entire-reliable-surface) · 8. [Grid compilation](#8-compile-supports-into-the-existing-evaluator) · 9. [Head and coverage](#9-replaceable-head-and-separate-coverage) · 10. [Shirt acceptance](#10-the-shirt-is-part-of-acceptance) · 11. [Visual and motion review](#11-visual-and-motion-review-protocol) · 12. [Ownership](#12-data-and-module-ownership) · 13. [Cost and performance](#13-cost-performance-and-isolated-experiments) · 14. [Refinement and preservation](#14-dependency-aware-refinement-and-preservation) · 15. [Checklist & CLI runbook](#15-execution-checklist-and-completion-claims) · 16. [Design evidence](#16-design-evidence)

---

## 1. Outcome and boundaries

An artist or agent establishes consistent 2D turnaround targets across a sampled `(muscleMass, fullness)` body grid, reconstructs high-detail 3D Meshy donors, transfers whole-person surfaces onto canonical `LOD0` topology in one shared rest frame, and compiles corresponding shapes into deterministic morph targets. Visual targets remain beside the work at every stage.

- **First delivery unit:** One adult `masculine` family at fixed apparent age, reference stature, and structural frame with two continuous physique sliders—**`muscleMass` (`M`) and `fullness` (`F`)**—where surface muscle relief [follows naturally from those two](#muscle-relief-follows-from-the-two-sliders), paired with the owner-pinned canonical head (`canonicalHeadSource`), complete underlying bare anatomy, separate multi-build woven-linen baseline coverage (`linenBriefs`), all 6 `bodyCompression` morphs, and the **same premade shirt** working across every recipe and motion.
- **Whole-person completeness:** Every `(M, F)` grid node is a **complete whole-person variation**—including coherent cheek, jowl, masseter, submental, scalp, and full-neck soft-tissue progression welded `0.000 mm` to the body collar while keeping core sensory/eye-rig identity (`FACIAL_L/R_Eye <= 0.10 mm`) locked ([Character anatomy §1, §3.4, §4.1](character-anatomy.md)).
- **Staged expansions (never implied automatically by one grid):** An independently authored `feminine` body grid ([Character anatomy §2.2](character-anatomy.md#22-feminine-adult-body-foundation)), adult age anchors (`18 / 35 / 60 / 80`), structural breadth/proportion controls, and youth transitions (`PPL07`) are explicit staged deliverables with their own donor grids and qualification evidence.

### What must remain reusable

- Canonical `LOD0` vertex order, UV layout, region tags, ordered neck ring, synchronized `342`/`875`-bone rest skeleton, and editable fitting data.
- Committed source manifest ([`foundation-sources.json`](../../../scripts/art/person_transfer/foundation-sources.json)) pinning `activeBodyFamily`, `authoritativeUe5Sources`, SHA-256 digests, and `forbiddenInputs`, enforced via `runtime_env.assert_not_forbidden_source()` and logged in `receipt.json`.
- One build-agnostic offline transfer/compiler pipeline ([`person-transfer.py`](../../../scripts/art/person-transfer.py) → [`body-grid.py`](../../../scripts/art/body-grid.py) → [`people.py`](../../../scripts/art/people.py) / UE5 Morph Targets & Mutable)—never per-preset deformation branches.

---

## 2. Inputs and authority

Resolve these six inputs in the [study record](study-record.md) before running paid or batch jobs:

| Input                   | Required value and authority                                                                                                                                                   |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Task and stopping point | Concept sheets, donor generation, family qualification, or runtime integration; never infer downstream authorization from an earlier stage.                                    |
| Selected anchor body    | Exact approved 2D reference sheets, `canonicalHeadSource`, and canonical `LOD0` topology revision (`M050-F000` lean athletic anchor preserved at `0.000 mm` head parity).      |
| Reference roles         | Approved 2D views govern silhouette, anatomical/pigment landmarks, and undergarment seating; 3D donors supply exposed 3D volume and never overrule 2D views on generator webs. |
| Fixed quantities        | Apparent age, physical reference stature (`sole-to-crown`), neutral skeletal frame, head identity, pose, camera (`12°–16°` FOV), and lighting.                                 |
| Runtime context         | Active `foundation-sources.json` pin, UE 5.9 `LOD0` budgets ([3d-models.md](3d-models.md#consumer-contract-and-budgets)), shared shirt and locomotion clip revisions.          |
| Cost and access         | Remaining balance within the `$10` task ceiling, verified provider pricing, source rights, and S3 credentials (`aws login --profile openlegend --region us-east-2`).           |

---

## 3. Controls: independent inputs, interacting anatomy

Normalized control values run `0…1` (`0%` and `100%` authored as visibly distinct, plausible anatomical extremes so ordinary characters live comfortably in interior ranges; judge each slider with orthogonal sliders held fixed).

| Control               | What changes                                                                                                                                                                                        | What remains protected / orthogonal                                                                                                                  |
| --------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| Body base             | Selects an independently authored anatomical foundation (`masculine` or `feminine`; [Character anatomy §2](character-anatomy.md#2-sex--and-frame-specific-body-foundations-masculine-vs-feminine)). | Personal gender is separate world data; cross-base blending is unsupported unless explicitly qualified.                                              |
| Apparent age          | Whole-body & facial structure, posture/volume distribution, and age-conditioned `(M, F)` responses.                                                                                                 | Wrinkle maps never substitute for structural shape; chronological aging is a separate gameplay mechanic.                                             |
| Stature               | Uniform anatomical height applied **strictly once** from bare soles (`TargetStatureCm / ReferenceHeightCm`).                                                                                        | Excludes hair, hats, and boot heels; synchronized from measured sole-to-crown height in `lod0_transfer_receipt.json`.                                |
| Structural breadth    | Global (`breadth`) and residual (`shoulderBreadth`, `hipBreadth`) ribcage/shoulder/pelvic frame spans.                                                                                              | Moves internal skeletal landmarks without altering soft-tissue mass/fullness or scaling the head.                                                    |
| Muscle mass (`M`)     | Muscle-group volume and natural relief across neck/trapezius, lower-jaw `masseter`, chest, back, shoulders, arms, glutes, and legs.                                                                 | Preserves stature, bone lengths, upper-face identity, and eye pivots (`<= 0.10 mm`).                                                                 |
| Fullness (`F`)        | Subcutaneous adipose volume across face/jowls/submental pad/scalp, neck, torso, pelvis, limbs, wrists/hands/fingers, and ankles/feet/toes.                                                          | Preserves internal limb joint centers, sole-to-crown stature, core upper-face sensory identity, and `<= 0.10 mm` `FACIAL_L/R_Eye` alignment.         |
| Local soft anatomy    | Residual `belly` and `chestVolume` refinements over `(M, F)`.                                                                                                                                       | Smoothly feathered (`0` hard borders); never substitutes for ribcage breadth or pectoral muscle mass.                                                |
| Proportions           | `legLength`, `armLength`, `neckLength`, `neckGirth` with trunk-length stature compensation.                                                                                                         | Rebuilds affected rest joints cleanly without scaling head or hand dimensions.                                                                       |
| Pigment, head & parts | Skin/eye/hair palettes, replaceable `facePresets`, Groom hair, and modular wearables.                                                                                                               | Material swaps reuse geometry/rig; no ancestry or ability inference ([Bundled profile](../../worlds/base/people-appearance.md#control-definitions)). |

### Muscle relief follows from the two sliders

Surface muscle definition has **no third slider** (which would double support sculpts from 6 to 12 for `~1–5 mm` of surface groove change already muted at high fullness). Lean references (`F = 0`) carry clear muscle bellies and skeletal landmarks scaled by `M`; increasing `F` adds smooth adipose thickness that softens relief naturally, keeping `M100-F100` visibly powerful and thick rather than either cut like `M100-F000` or soft-framed like `M000-F100` ([Character anatomy §3](character-anatomy.md#3-build-archetype-guidance-slender-muscular-midpoint-heavy-and-age)).

---

## 4. Sampling plan and model counts

For one adult base/age/frame, the validation matrix is the `3 × 3` Cartesian grid (`9` coordinates: `M{000|050|100}-F{000|050|100}`). Distinguish **2D reference sheets**, **independent 3D Meshy donors**, **solved `LOD0` supports**, **interpolated validation nodes**, and **decomposed runtime morph targets**.

### Stages and advancement

| Stage                             | Independent 3D donors / supports | Scope and advancement gate                                                                                                                                                                                                                                                                                                                                                           |
| --------------------------------- | -------------------------------: | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Stage A — Lean/full pair**      |                        `2` total | Anchor `M050-F000` + heavy `M050-F100` at identical skeleton, stature, age, and A-pose. Prove whole-person correspondence, head/neck/extremity fullness, and clean motion before batching.                                                                                                                                                                                           |
| **Stage B — Mass corners**        |                        `6` total | Add `M000-F000`, `M100-F000`, `M000-F100`, `M100-F100` (every support backed by its own clean 3D donor—never averaged from neighbors). Compile and test all `9` nodes + `6` slider sweeps.                                                                                                                                                                                           |
| **Stage C — `F050` midpoint row** |                        `9` total | Whenever vertical landmark drop (`nipples/areolae`, `inframammary/pectoral folds`, `umbilicus` shifting `~4–6 cm` between `F000` and `F100`) causes synthesized `F = 0.5` midpoints to ghost or miss `c17`–`c19`, commission all `3` dedicated `F050` Meshy donors (`M000-F050`, `M050-F050`, `M100-F050`) within authorized budget so all `9` nodes are independently donor-solved. |

**Qualification set:** All `9` static grid recipes (`M{000,050,100} × F{000,050,100}`), interior quarter points (`0.25`, `0.75`), and all `6` full-range single-axis sweeps (`3` fullness sweeps at `M ∈ {0, 0.5, 1}`; `3` mass sweeps at `F ∈ {0, 0.5, 1}`).

**Broader multi-base & multi-age planning counts:** `3 ages × 2 bases × 9 coordinates = 54` validation coordinates (after `MHP10`, the adult milestone tests ages `30` and `75` + midpoint `52.5` across `2` bases = `24` required comparisons; the full bundled target names adult anchors `18, 35, 60, 80` × `2` bases × `6–9` supports = `48–72` corresponding supports). Stature uses uniform scaling (`0` extra donor grids); structural breadth and proportions use targeted endpoint/corner rows rather than blind full-Cartesian multiplication.

---

## 5. Concept generation and source admission

1. **Orthographic 3-view turnaround sheets (`Front`, unobstructed `90° Side`, `Back`):** Equal scale and floor line, bald neutral canonical head, neutral spine/pelvis, `12°–16°` near-orthographic framing, even diffuse studio lighting (`0` cast shadows, `0` rim glow, full crown-to-toe visibility), wearing world-selected [fitted baseline coverage](../../worlds/base/people-appearance.md#baseline-coverage) (`linenBriefs` for masculine—never prompt `"braies"`; opaque linen `bra` + `briefs` for feminine). Verify whole-person endpoint contrast against interior builds and ruler-check all three views before Meshy spend.
2. **Auxiliary `90°` T-pose & `150°` overhead 2D pose references & posed 3D sculpt donors (`--generate-tpose-ref`):** For contrasting endpoint builds (`M000-F000`, `M050-F000`, `M100-F000`, `M000-F100`, `M100-F100`), generate matched-stature orthographic `Front + Back` raised-arm reference sheets (`90°` horizontal T-pose and `150°` overhead reach) and reconstruct **posed 3D sculpt donors** to author **Pose-Space RBF (`Pose Driver`)** shoulder/axilla corrective morphs and open-pose `4K` underarm maps ([Character anatomy §4.2](character-anatomy.md#42-neck-and-shoulder-girdle), [Meshy-to-UE5 Part 3](meshy-to-ue5-transfer.md#part-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig)). Audit every raw posed 3D donor cold in Cycles clay + `2D vs. 3D` contour overlay before transfer: keep skeleton bone lengths locked (`0` bone-length warping to 2D pixel diffs), and repair or regenerate any posed donor where the 3D generator hallucinated lean bicep grooves or carved-out hollow armpit arches against an `F100` adipose 2D target.
3. **3D donor generation & cold clay audit:** Submit clean `Front / Side / Back` crops to Meshy Multi-Image-to-3D (`4K` PBR), archive raw `donors/<ID>/model.glb` + task metadata immediately, and audit raw untextured clay cold against the 2D sheet ([Meshy-to-UE5 Step 1.2](meshy-to-ue5-transfer.md#step-12--cold-raw-donor-audit-in-blender-cycles-before-any-retopo-or-fitting)) before running `person-transfer.py`.

---

## 6. Measurements and whole-body acceptance

Measure **2D target → registered 3D donor → solved `LOD0` master → UE5 imported Skeletal Mesh** in one shared coordinate system (`sole-to-crown` reference stature, `min Z = 0`, `-Y` front):

| Region                     | Required anatomical & metric observations                                                                                                                                                                                                                                                                                                   |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Whole body**             | Sole-to-crown height, joint heights, L/R limb symmetry, regional volumes, and `Front` / unobstructed `90° Side` / `Back` / `3/4` silhouette overlays.                                                                                                                                                                                       |
| **Trunk & landmarks**      | Cross-sections (width, depth, circumference) at axilla, chest/nipple, lower sternum/ribs, waist, navel, `F > 0` sub-belly overhang, pelvis, and seat; UV/3D positions of `sternal notch`, `nipples/areolae`, `umbilicus`.                                                                                                                   |
| **Shoulders, back & seat** | Biacromial skeletal span vs. outer deltoid span, trapezius slope, latissimus V-taper, spinal furrow, lumbar curve, and gluteal projection (`0` rectangular fat borders).                                                                                                                                                                    |
| **Pelvis & coverage**      | Covered `bodySkin + baseline coverage` signed surface distance against donor (`inward-from-outside` raycasts), `F100` sub-belly crease waistband tuck (`0` front skin pokes), tension-bridged intergluteal/sternal clefts, and unmasked bare-pelvis/glute/breast clay integrity (`0` T-craters, `0` flattened shelves).                     |
| **Limbs, hands & feet**    | Cross-sections at deltoid, bicep, elbow, forearm, wrist, palm, proximal/middle fingers, thigh, knee, calf, ankle, instep, and toes (`< 1.0` slender slimming to `> 1.0` heavy fullness, flat soles, open inter-digit gaps).                                                                                                                 |
| **Head, neck & eye rig**   | `0.000 mm` `canonicalHeadSource` parity on `M050-F000`, `<= 0.10 mm` `FACIAL_L/R_Eye` sphere-center sync, coherent `(M, F)` cheek/jowl/submental/scalp/neck progression ([Character anatomy §3.4 & §4.1](character-anatomy.md#34-high-fullness--heavy-builds-f100)), visible clavicles, and `0.000 mm` / `<= 1.0°` posed collar continuity. |

### Initial fidelity gates

- **Exposed donor surface distance** (excluding verified generator limb/digit webs and shrink-wrapped clefts): `p95 ≤ 0.2%` of stature (`3.5 mm` at `1.75 m`) and no unreviewed patch `> 0.5%` (`8.75 mm`).
- **Named external width/depth sections:** within **`≤ 2%`** of registered target dimensions across every trunk, limb, wrist, ankle, and thigh section (reporting worst-case `LOD0` outliers honestly); key landmarks within **`≤ 0.3%`** of stature.
- **Shipped `LOD0` clay relief:** **`80–120%`** of donor crest-to-valley relief retained directly on the exported `LOD0` clay mesh (`0` global dihedral/Laplacian washout).
- **Zero topological or posed faults:** `0` cracks, inverted/zero-area triangles, self-intersections, axillary bat-wing webs, pectoral razor folds, dislocated wrist knobs, mashed thumbs, or squat calf-through-hamstring clipping across `Rest`, `90°` T-pose, `150°` overhead reach, `DeepSquat`, `SplitLunge`, and `30`-bone `FistClench30`/`WeaponGrip30`.
- **Evaluator parity:** offline compiler, `people.py`, and UE5 morph-target reconstruction agree within **`≤ 1e-6 m`** (subject only to documented float32/FBX precision).

---

## 7. Transfer the entire reliable surface

Execute surface transfer in [`scripts/art/person-transfer.py`](../../../scripts/art/person-transfer.py) (`scripts/art/person_transfer/`) obeying [Meshy-to-UE5 Part 3](meshy-to-ue5-transfer.md#part-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig) and the full 7-region checklist in [Character anatomy (§1–§4)](character-anatomy.md#4-complete-7-region-part-by-part-anatomical-review-checklist):

1. **Topological & joint-parameterized masks (`0` world-meter boxes or lean `0.0 mm` hard pins):**
   - Duplicate the canonical `LOD0` containers with frozen vertex order and UVs. Enforce `1D` crown height (`max Z == referenceStatureMetres`), `1D` plantar sole contact (`ΔZ = 0`, horizontal `X/Y` free to widen/slim), and sagittal midline `X = 0`.
   - Parameterize every region, seam, exclusion, and weight ramp strictly from **canonical vertex groups, connected components, segmented donor garment rims, skeleton joints, and bone-perpendicular local frames**—never hardcoded world-`Z`/`|X|` cutoffs, hop-count throat clamps, world-box multipliers (`x *= α`), or Gaussian anatomy bumps.
2. **Whole-person welded solve + pinned landmarks + exact `8`-influence Inverse-LBS:**
   - Solve `bodySkin` and the physique-responsive regions of `headSkin` as one welded surface (`0.000 mm` collar seam, preserving clavicles and neck inflections), propagate bidirectional (`< 1.0` to `> 1.0`) bone-radial + outward-normal extremity fullness across wrists/hands/fingers and ankles/feet/toes, pin discrete anatomical/pigment UV landmarks (`nipples/areolae`, `inframammary fold`, `umbilicus`, `clavicles`, `patellae`), and invert the **exact exported `8`-influence LBS operator** between A-pose donor space and canonical `REST`.
   - On already-clean Stage-B supports, restrict post-solve mesh repair to localized cuticle/crease self-inversion untangling (`0` global dihedral smoothing); on fresh Stage-C Meshy donors, apply bounded volume-preserving Taubin relaxation only where needed to clear raw diffusion pebble noise, verified in raking Cycles clay (`Before | After`).
3. **Exact `donorGarmentRim` segmentation & mesh-to-mesh baseline coverage (`linen_briefs.py`):**
   - Stop donor garment exclusions at the **exact segmented `donorGarmentRim` (`0 mm` outward dilation onto bare skin)** so `F100` sub-belly overhang, hip flexors, and lower glutes transfer at `100%` strength.
   - Fit canonical `linenBriefs` (or `bra` + `briefs`) via mesh-to-mesh constrained Laplacian correspondence (`1.5–2.5 mm` sleek outward ease, anterior waistband tucked into the `F100` sub-belly crease, one-sided outer tension bridge across narrow intergluteal/sternal clefts, `0` `+7 mm` LOD-dome hip horns), transfer lockstep `8`-influence `bodySkin` weights, and derive smooth `2–3 mm` inset bare `bodySkin` inside the rim preserving two complete rounded glutes (and two complete breasts under a feminine `bra`).
4. **Gradient-preserving `4K` maps, single shared weight table, RBF & `bodyCompression` morphs:**
   - Copy `canonicalHeadSource` `4K` head/eye/teeth/lash maps verbatim (`100%` intact brows/lashes, `~0.82` off-white sclera); bake per-build `4096²` Body `BaseColor`, `MikkTSpace` `Normal`, `Roughness`, `Cavity` (`≥ 0.55` floor), and `SSS Thickness` preserving donor value gradients and seamless torso-to-hand/foot/pelvis/collar skin tone; author shipped Pose-Space RBF shoulder/knee correctives, the 6 feathered `bodyCompression` morphs (`0.0` at baseline), and the 14 watertight Mutable `Clip Mesh With Mesh` proxies.

---

## 8. Compile supports into the existing evaluator

[`scripts/art/body-grid.py`](../../../scripts/art/body-grid.py) decomposes the `9`-node corresponding `LOD0` grid `S(m, f)` (`m, f ∈ {0, 0.5, 1}`) into **neutral `B = S(0.5, 0.5)`** (note: grid center, **not** lean `M050-F000`) plus **at most `8` bipolar and pair-interaction morph arrays** (`4` single-axis + `4` `mass × fullness` pair residuals) exported identically to `people.py`, **UE5 Skeletal Mesh Morph Targets**, and **Unreal Mutable**:

```text
For each nonempty subset A of {mass, fullness} and endpoint side s ∈ {0, 1}^|A|
(processed in increasing subset size: single axes first, then the pair):
  x = [0.5, 0.5] with coordinates in A set to s
  C[A, s] = S(x) - B - sum(C[T, s|_T] for every nonempty proper subset T of A)

Runtime evaluation (at most 2 single-axis + 1 pair target active at any recipe):
  negative(v) = max(1 - 2*v, 0),   positive(v) = max(2*v - 1, 0)
  P(recipe)   = B + sum(product(driver excursions) * C)
```

- **Never omit pair interactions** (which hold `M100-F100`'s softened muscular-heavy interaction) and recompute the full decomposition cleanly whenever `Stage C` donors replace synthesized `F = 0.5` midpoints.
- **Surface-bound baseline coverage (`G(m, f)`):** Bind once at grid neutral `B` via `people.bind_surface(B, 'bodySkin', G(0.5, 0.5))`. Because `fit_parts` already carries neutral offsets onto shaped triangle frames `R_{mf}` (`G_passive(m, f)`), **never** pass raw world-space `G(m, f)` into `body-grid.py` (which double-applies body displacement); keep zero-array `G_passive` or pass only frame-converted residuals `G(0.5, 0.5) + R_0 @ R_{mf}^T @ (G(m, f) - G_passive(m, f))`.
- **Interpolation & structural/age checks:** Verify algebraic parity (`≤ 1e-6 m`) across all `9` nodes and `(0.25, 0.75)` interior points, and inspect `1:1` Cycles clay/PBR on `F = 0.5` midpoints and intermediate slider sweeps (`F = 0.25, 0.75`) for landmark swim. Age anchors `a` store neutral deltas `B_a - B_0` and conditioned interaction deltas `C_a - C_0` without double-applying `C_0`; internal skeletal joint-rest age samples require dedicated landmark-owner support before claiming cross-age skeleton changes.

---

## 9. Replaceable head and separate coverage

- **Canonical head & neck seam:** Keep `canonicalHeadSource` pinned in `foundation-sources.json` (`0.000 mm` `M050-F000` parity, `<= 0.10 mm` `FACIAL_L/R_Eye` sync across all builds, coherent `(M, F)` cheek/jowl/masseter/submental/scalp/neck progression, `0` hair/beard volume baked into skull arrays, `0.000 mm` / `<= 1.0°` welded cross-seam normal parity in rest and post-RBF poses via `CopyPoseFromMesh`), propagating neck/collar morphs into garment fit supports.
- **Separate woven-linen baseline coverage:** Keep `linenBriefs` (or `bra` + `briefs`) as an independent multi-build `PersonPart` / UE5 Skeletal Mesh (`MM_Cloth` `Cloth/Fuzz`, unaffected by skin tinting, `compress_under_briefs = 0.0`) over intact bare `bodySkin`, swapping cleanly via `hiddenRegions` / Mutable `Clip Mesh With Mesh` and restoring `100%` on unequip.

---

## 10. The shirt is part of acceptance

Body-family qualification requires the existing premade reference shirt (and downstream modular wardrobe) to fit and animate cleanly across **every tested `(M, F)` node and intermediate sweep**:

1. Bind once at neutral using one shared canonical `PersonSurfaceBinding` and `8`-influence `surface_skin_weights` (`0` per-build procedural shirt inflation or weight overrides), keeping natural tailoring ease over muscle grooves and frame-converted `R_0 @ R_{mf}^T` residuals only where demonstrated.
2. Verify **with body-hiding masks OFF** across `Rest`, `90°`/`150°` raised arms, `Idle`, `Walk`, and `Run`, plus `100%` unequip restoration, before enabling runtime `hiddenRegions` / Mutable clip masks.

---

## 11. Visual and motion review protocol

1. **Matched Blender Cycles `Gate 1` suite (mandatory HARD STOP before wardrobe or UE5 cutover):**
   - Render from the **exact exported runtime `LOD0` FBX/meshes** (`0%` aspect squish, uncropped `150°` overhead framing, bald default):
     - **Board 1:** `1:1` Canonical Head (`Col 1 Pre-UE5 | New UE5 LOD0` across `Front`, `3/4`, `90° Profile`, `Clay` + `PBR`, `Facial Blink`, `Eye Gaze ±15°`) + all 9 builds' `1:1` head/neck `Front` & `90° Profile` crops beside `c14`–`c22`.
     - **Boards 2–4:** All 9 builds (`F000` lean, `F050` midpoints, `F100` heavy) showing **`2D Target | Prior/Stage-B Floor | New UE5 LOD0 PBR | New UE5 LOD0 Raking Clay`** across `Front`, unobstructed (`arms-hidden`) **`90° Side Profile`**, `Back`, and `3/4`, plus a `3×3` All-9 overview grid.
     - **Board 5:** Unmasked bare pelvis/glute/breast clay (`Front`, `90° Side`, `Back`, `1:1`) + all 6 `bodyCompression` morphs (`0.0 Off | Active`) on neutral and `M100-F100`.
     - **Board 6:** Held-out dynamic poses (`90° T-Pose`, `150° Overhead Reach` beside `90°`/`150°` 2D pose refs, `DeepSquat`, `SplitLunge`, `1:1` `30-Bone Fist/Weapon Grip`, `Head Turn/Nod`, `Idle/Walk/Run`) evaluated with the **single shared `8`-influence weight table + live shipped Pose-Space RBF morphs** across 5 contrasting builds (`M000-F000`, `M050-F000`, `M100-F000`, `M050-F100`, `M100-F100`).
2. **Build-agnostic live-code non-regression:** Re-run earlier supports through **one continuous, build-agnostic solver** (`0` coordinate-specific `if bid == ...` branches) to prove shared fixes never regress approved builds.
3. **Cold self-check → Blind critique → Hard Developer approval stop:** Inspect every board cold before reading `gate_summary.json`, pass a fresh unprimed [blind independent critique](README.md#independent-critique), and **stop completely for explicit Developer approval** (never advancing into wardrobe or UE 5.9 cutover overnight). Afterward, verify slider sweeps and dual-tier Lumen + Economical parity in calibrated UE 5.9 `L_CharacterStudio`.

---

## 12. Data and module ownership

| Owner                                                                                                           | Responsibility                                                                                                                                                                                     |
| --------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [`scripts/art/person-transfer.py`](../../../scripts/art/person-transfer.py) + `person_transfer/`                | Manifest-pinned (`foundation-sources.json`) S3 bootstrap, view cropping, donor dispatch, `LOD0` whole-person + `linen_briefs.py` solve, `4K` maps, 18-board Cycles QA, and blind-critique prompts. |
| [`scripts/art/body-grid.py`](../../../scripts/art/body-grid.py) & [`people.py`](../../../scripts/art/people.py) | Corresponding-grid validation, 1D stature/sole/seam invariants, `8`-array target decomposition, `PersonSurfaceBinding`, and float32 parity.                                                        |
| **Unreal Engine 5 (`apps/unreal/`)** & `apps/client/src/characters/person-family.ts`                            | Native Skeletal Mesh Morph Targets, **Mutable** `CO_HumanBase` (`8` influences, per-build `4K` map switching, `Clip Mesh With Mesh`), `Pose Driver` RBF, and Substrate skin/eye/Groom rendering.   |
| Bundled world (`packages/domain/src/worlds/base/people-appearance.ts`)                                          | World-specific bases, control ranges, presets, baseline coverage, and equipment slots (never hardcoded as engine-wide laws).                                                                       |

---

## 13. Cost, performance and isolated experiments

Dense float32 morph targets cost `12 × V` bytes per array (`~1.92 MB` per 8-array 20k-vertex mesh before cooking). Keep hero assemblies within [UE5 character budgets](3d-models.md#consumer-contract-and-budgets) (`80k–120k` `LOD0` tris, `LOD1–LOD3` auto-reduced, `BC7`/`BC5` streamed maps, `≤ 16` Master Material instances, `≤ 256` joints, `8` influences) and measure `1`- and `4`-actor CPU/GPU p50/p95 (`≤ 16 ms` shape update, `≤ 100 ms` input-to-visible, `0` per-frame CPU refit on settled actors) via `Unreal Insights`.

### Experiment register for implementation

| Experiment                         | Isolated variable                                                                           | Pass / fail evidence                                                                                                           |
| ---------------------------------- | ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| Reference-led whole-body fit       | Fitting solver/weights on fixed donor, `LOD0` topology, rig, and Cycles camera              | `≤ 2%` sections, `80–120%` `LOD0` clay relief, full silhouette; fail if torso relief sacrifices neck, limbs, waist, or glutes. |
| Grid-to-target conversion          | Direct bilinear math vs. `body-grid.py` / `people.py` / UE5 Morph Targets                   | `≤ 1e-6 m` parity across all `9` nodes + `(0.25, 0.75)` interior points and edit-order invariance.                             |
| Additional support targets (`C`)   | `6`-support synthesized `F050` vs. `9`-support Stage-C donor-solved `F050`                  | `1:1` Cycles clay/PBR midpoint landmark fidelity vs. morph-buffer residency and slider p50/p95.                                |
| Runtime `LOD1–LOD3` reduction      | Single UE5 Skeletal Mesh LOD setting (`bRemapMorphTargets`, `bLockEdges`) or Detail Normal  | Distance silhouette & morph retention across `M000-F000` and `M100-F100` without collar tears or pelvic brief pokes.           |
| Coverage & shirt fit/weights       | Zero-array passive `PersonSurfaceBinding` vs. frame-converted `G_authored` residuals        | Unmasked rest + motion clearance across all `9` recipes and sweeps; prefer passive binding when residuals add no visual gain.  |
| Structural / age landmark support  | Internal joint-rest landmark evaluation on frozen age/proportion targets                    | Accurate joint bind rebuild, stature compensation, foot/hand contacts, and garment fit before claiming cross-age ranges.       |
| Pose drivers & per-build `4K` maps | Base `8`-influence LBS vs. shipped Pose-Space RBF (`Pose Driver`) & Mutable `4K` map switch | `90°`/`150°`/`DeepSquat` visual gain vs. `1`- & `4`-actor `Unreal Insights` steady-state CPU/GPU p50/p95 (`≤ max(1 ms, 10%)`). |

---

## 14. Dependency-aware refinement and preservation

| Change scope                             | Reusable unchanged                                           | Rebuild / requalify                                                                                |
| ---------------------------------------- | ------------------------------------------------------------ | -------------------------------------------------------------------------------------------------- |
| Improved donor sculpt (same `LOD0` mesh) | Evaluator, control IDs, skeleton convention, asset authority | Affected morph targets, `LOD1–LOD3`, `4K` maps, fitted coverage/wardrobe clearance, motion boards. |
| Skin pigment / roughness calibration     | All geometry, morphs, skeleton, and garment bindings         | Material Instances / textures and dual-tier Cycles + UE5 lighting captures.                        |
| New head identity (same ordered collar)  | Body grid, `Body.dna`, and body-bound clothing               | Head `LOD0` + `FACIAL_*` eye/mouth pivot alignment, neck blend, hair/helmets, and collar witness.  |
| Structural proportions / rest skeleton   | `LOD0` connectivity and approved 2D concepts                 | `.dna` rest joints/helpers, reach/foot contacts, garment bindings/weights, and retargeted clips.   |
| Canonical `LOD0` topology / UV layout    | 2D reference sheets, raw 3D donors, and world control specs  | All correspondence fits, morph arrays, seams, skin maps, and garment bindings (stabilize early!).  |

---

## 15. Execution checklist and completion claims

1. Pin manifest inputs, SHA-256 allowlist/blocklist, remaining `$10` budget, and baseline witnesses in `foundation-sources.json` and the study record.
2. Lock ruler-checked 3-view turnaround sheets (`c14`–`c22` or feminine equivalent) plus contrasting `90°`/`150°` 2D raised-arm pose references before 3D spend.
3. Reconstruct, archive, and cold-audit raw Meshy 3D donors (`Stage A` → `Stage B`, escalating cleanly to `Stage C` `F050` donors where landmarks drop vertically).
4. Solve whole-person `LOD0` bodies, cranial-normalized `(M, F)` head/neck soft tissue, bidirectional extremity fullness, mesh-to-mesh baseline coverage, `4K` gradient-preserving maps, shared `8`-influence weights + shipped Pose-Space RBF shoulder/knee correctives, and the 6 `bodyCompression` morphs in one measured rest frame.
5. Pass cold Cycles inspection, live build-agnostic non-regression, and blind independent critique across all `Gate 1` boards, and **stop for explicit Developer Cycles approval** before wardrobe or UE 5.9 work.
6. Qualify premade shirt/wardrobe fit, calibrated UE 5.9 dual-tier look-dev (`Cycles | UE5 Lumen | UE5 Economical`), `1`- and `4`-actor `Unreal Insights` profiling, and verified S3 archival; verify that shipped family evaluation and standalone family rebuilds run with Unreal Editor, MetaHuman authoring tools, and provider services closed; reconcile `MHP10` / `PPL` trackers accurately (masculine fixed-age completion never claims feminine, cross-age, or full-wardrobe completion).

### Single-sculpt execution runbook

Always run [`scripts/art/person-transfer.py`](../../../scripts/art/person-transfer.py) (`--profile` defaults to [`foundation-sources.json`](../../../scripts/art/person_transfer/foundation-sources.json)) rather than ad hoc fitting scripts:

1. **Bootstrap & `--plan` (`$0`):** Set `OPEN_LEGEND_ASSET_WORKSPACE` outside Git, run `python3 scripts/art/person-transfer.py bootstrap --workspace "$OPEN_LEGEND_ASSET_WORKSPACE"`, then `python3 scripts/art/person-transfer.py --subject-id <ID> --revision f01 --mode signoff --plan` to confirm pinned hashes and `$0`/bounded spend.
2. **Prepare views, pose refs & 3D donor:** Reuse verified turnarounds, `90°`/`150°` pose sheets, and Meshy donors; pass `--generate-tpose-ref` or `--generate-donor` only when missing and within budget, auditing raw donor clay cold first.
3. **Fast inner loop (`--mode fast` `~12–15 s` or `--mode pelvis` `~45–60 s`):** Run `--subject-id <ID> --revision fNN --mode fast` (incrementing `fNN` monotonically), inspecting `fast-1to1-iteration-sheet.png` cold across all 7 anatomical regions in [Character anatomy §4](character-anatomy.md#4-complete-7-region-part-by-part-anatomical-review-checklist) (cranium/face/eyes, neck/clavicles/shoulders, chest/back, abdomen/flanks, covered & bare pelvis/glutes, upper/lower limbs, `30`-bone hands/feet, and `90°`/`150°` raised-arm crops).
4. **Full sign-off & live non-regression (`--mode signoff`):** Run `--mode signoff` (adding `--sync-fit-dir` once clean), inspect all rendered boards **cold before reading `gate_summary.json`**, and confirm `allNumericGatesPass == true` (`0` bad faces, `0.000 mm` collar gap, `≤ 2%` sections, `80–120%` `LOD0` relief, clean 10-pose + RBF clay/PBR, `≤ 0.50 mm` live non-regression).
5. **Blind critique, inline presentation & S3 archival:** Run a fresh read-only subagent on `blind_critique_prompt.md`, fix all Blocking defects at their source, present `coreSignoffPresentationBoards` inline for Developer sign-off, and archive to private S3 (`art-studies` / `curated-private`) with restore-hash verification.

---

## 16. Design evidence

Historical context and early input constraints live in the [2026-11-12 body-reference study](../../../art-direction/studies/2026-11-12-body-reference-family/README.md), the [Jessa feminine donor study](../../../art-direction/studies/2026-11-11-jessa-meshy-body/README.md) (whose canonical `LOD0` feminine grid fit remains its own staged milestone), and the [character production research strategy](../../research/character-production/archive/2026/2026-11-11-strategy.md).
