# 3D models: foundations, asset categories, and concept-to-UE5 procedure

This page owns **Level 2A** of the [art workflow](README.md): the universal 3D modeling, topology, UV, material, and consumer rules that apply across **every** 3D asset (props, weapons, tools, containers, trees/foliage, modular architecture, creatures, and characters), plus the step-by-step path from concept or brief to a checked **Unreal Engine 5 (`UE 5.8`)** `.fbx`, `.glb`, or `.usd` asset.

**Route to specialized 3D layers when applicable (load only what your asset uses):**

- **Converting an image-to-3D (`Meshy` / `Tripo`) sculpt to UE5:** follow [Meshy-to-UE5 transfer](meshy-to-ue5-transfer.md) (**Tier 1** for static props/weapons/foliage, **Tier 2** for rigged wearables/creatures, **Tier 3** for canonical bodies/heads + MetaHuman `.dna` rig).
- **Any new 3D person, head, or adjustable body grid:** start with [People built from parts](people.md) and [Character anatomy](character-anatomy.md) (plus [Body reference families](body-reference-family.md) for multi-slider `(M, F)` grids). Never generate a person with clothing fused to skin.
- **Any 3D wearable item (clothing, boots, gloves, cloaks, armor, accessories):** follow [Modular wardrobe](wardrobe.md).
- **Skeletal animation & clip retargeting:** follow [Animation authoring](animation.md).

Commands and provider flags live in [Tools and defaults](tools.md). Style, palette, and proportions come strictly from the world's [art-direction production notes](../../../art-direction/decisions.md#how-the-current-look-changes-production).

---

## Core 3D principles (all 3D assets)

These five principles govern **every** 3D model—whether a sword, oak tree, chest, wolf, human body, or suit of plate armor:

1. **Construct and deform in intrinsic 3D space—never arbitrary world-coordinate boxes or fake procedural blobs.**
   - _Sound 3D operations_ respect the object's physical structure: mesh-to-mesh correspondence against verified 3D donors, clean hard-surface modeling along true symmetry/hinge axes, smooth displacements along **outward surface normals**, radial scaling in **planes perpendicular to local bone or shaft axes**, rigid per-part transforms on unbending metal/wood/stone, and real physical cloth/rigid simulation.
   - _Destructive shortcuts_ multiply one world axis (`x *= α` leaving `y` unchanged, crushing round cross-sections into flat slabs), slice angled parts with world-`Z`/`|X|` cutoffs, synthesize organic forms from `(phi, z)` polar raycast cylinders or `np.exp(...)` Gaussian math bumps, or draw 3D relief by darkening pixels in `numpy`.
2. **Three-tier detail ownership: geometry vs. tangent normals vs. tiling Detail Normals.**
   - **Runtime `LOD0` geometry** owns every silhouette-breaking contour, primary anatomical/structural form, major/medium fold, and stepped bevel/trim (`≥ 1.5–4 mm`)—verified cold in **grazing raking-light bare clay** with normal maps disabled.
   - **`MikkTSpace` tangent-space `Normal` + `AO` maps** (`2048²–4096²` baked once directly from high-res `4K` sources) own shallow sub-triangle creases, surface carving, and fine dashed stitching.
   - **UE5 Master Material tiling `Detail Normals` & `Detail Roughness`** own micro-surface grain (skin pores, fabric weave, leather grain, wood grain, bark, brushed steel).
   - _Never_ run blind global Laplacian/dihedral smoothing loops or blur-ratio texture equalizers (`albedo / blur_512`) that melt sharp bevels, blades, bark ridges, or bony landmarks to satisfy a global proxy number.
3. **Clean normals, contiguous `≤ 30–48`-chart UVs, and the Hard-Edge = UV-Seam Law.**
   - Always clear imported custom split normals (`customdata_custom_splitnormals_clear()`), unwrap into `≤ 30–48` contiguous topological UV charts per piece (`0` overlaps, `8–16 px` margin dilation, **never `Smart UV Project` or `1,000+`-island decimation confetti**), mark **every sharp/hard bevel edge as a UV seam**, never non-uniformly stretch curved 3D charts into rectangles just to inflate UV-fill numbers, and export exact `MikkTSpace` tangents (`use_tspace=True` after triangulating only `>4`-gons).
4. **Separate asset truth (neutral Blender Cycles) from renderer calibration (UE 5.8).**
   - Verify and approve geometry (`Clay`) and PBR maps (`PBR`) in **matched neutral Blender Cycles** (`12°–16°` telephoto lens, `0%` aspect squish) beside the 2D visual target first.
   - Then import into **Unreal Engine 5** and calibrate Master Materials, `SkyLight` HDRI reflections, exposure, and `12°–16°` cameras until **`Blender Cycles | UE5 Lumen | UE5 Economical`** match side-by-side—never altering approved geometry or darkening/washing out textures to fight engine shader settings, while fixing genuine engine-exposed asset issues (`BC5 + DetailNormal` UV-seam flips, LOD reduction, clip pokes, physics collisions) cleanly at their source.
5. **Real physical separation & accurate functional pivots.**
   - Separate what moves, detaches, or swaps in gameplay (held weapons, container lids, gate leaves, scabbards, modular building pieces, body vs. removable clothes), placing each object's origin/pivot at its **true physical grip, hinge, or ground contact (`min Z = 0`)**.

---

## Simple and full paths

Steps 1–3 belong to Brief/Prepare, 4–6 to Make, 7–9 to Finish, 10 to Check, and 11 to Preserve. Both paths enforce the [people-from-parts gate](../../maintainers/art/people.md) (no fused clothing on people).

| Step           | Simple path (`prototype`)                                                                                                  | Full path (`finished`)                                                                                               |
| -------------- | -------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| 1 Route        | Parts procedure for people; cheapest identity-preserving route for props, foliage, buildings, creatures, or isolated parts | Full route evaluation                                                                                                |
| 2 3D facts     | Real size in metres and required clips (other fields only where stated use needs them)                                     | Complete 3D contract facts                                                                                           |
| 3 Views        | 1 clean front view (cropped if clean, otherwise generated)                                                                 | Clean multi-view set + horizontal alignment ruler check                                                              |
| 4–6 Candidates | 1 generated/sourced candidate (or family recipe for people)                                                                | 3 candidates, matched-scale turntable sheet, and Human Developer pick                                                |
| 7 Clean        | `normalize` (`--profile prop` for static props); raw-rigged prototypes keep their returned bind frame                      | Full topology, UV, outer-shell, and native-space bake discipline ([Step 7](#step-7--clean-and-normalize-in-blender)) |
| 8 Rig          | Qualified family rig for people; automatic or Rigify template for creatures where motion is requested; check key bends     | Full rig route, extreme-pose skinning checks, and rough UE5 export rehearsal first                                   |
| 9 Clips        | Shared [motion procedure](animation.md) (`Idle`, `Walk`, `Run` for walking characters; `motion=rough`)                     | Full motion order, in-place stride measurement, polished contacts and transitions                                    |
| 10 Check       | `art-tool.py report` + cold visual look check in **Unreal Engine 5**                                                       | All six technical, Cycles, dual-tier UE5, play, fidelity, and blind-critique gates                                   |
| 11 Preserve    | Immediate S3 archival of sources and exports                                                                               | Same S3 archival rules                                                                                               |

---

## Consumer contract and budgets

OpenLegend's native desktop consumer is **Unreal Engine 5** (`UE 5.8` baseline, Windows DX12 and Apple Silicon Metal).

| Item                | Current Unreal Engine 5 requirement                                                                                                                                                                                                                                                                                                                                                                                    | Owner                                                                                           |
| ------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| Format              | **FBX** (primary for skeletal meshes, rigs, morph targets, `MikkTSpace` tangents, and animations), **glTF 2.0 (`.glb`/`.gltf`)** (portable static PBR exchange), or **USD** (assemblies and Chaos Cloth panels) imported via **Unreal Interchange** into `.uasset`/`.ubulk`. No cameras, lights, or embedded scripts.                                                                                                  | [A3D02](../../limits/3d-pixel-art.md#a3d02--encoded-intake-and-runtime-payload)                 |
| Units and axes      | Author in Blender Z-up **metres**, lowest point at `Z = 0`, centered horizontally, facing `-Y` front (`glTF +Z`). **Unreal Interchange** converts cleanly to left-handed Z-up **centimetres** (`1 m = 100 uu`). Verify orientation, mirror symmetry, and scale in Unreal.                                                                                                                                              | [Spatial world](../../spatial-world.md)                                                         |
| Size                | Real physical size in metres (`1.75 m` = `175 cm` in Unreal). Nothing is enlarged into toy proportions for readability.                                                                                                                                                                                                                                                                                                | [World presentation](../../world-presentation.md#animated-characters)                           |
| Clips               | Characters and modular wearables share a canonical `USkeleton` while `Idle`, `Walk`, `Run`, and action clips live as **independent `AnimSequence` assets** retargeted via **Unreal IK Retargeter** / Control Rig (never duplicating locomotion clips inside every modular FBX).                                                                                                                                        | [Animation authoring](animation.md)                                                             |
| Names               | `<subject>` root, `<subject>-<part>` meshes; **no mesh object may share a name with a bone**.                                                                                                                                                                                                                                                                                                                          | [`art-tool.py`](../../../scripts/art/art-tool.py)                                               |
| Mesh (`LOD0`)       | **Hero characters:** `80,000–120,000` tris assembled `LOD0` (`6,000–15,000` per modular wearable slot; `30,000–65,000` across a multi-slot articulated armor suit in `≤ 15k`-tri sub-pieces), with UE5 auto-generating `LOD1–LOD3` (`~40k`/`~18k`/`~6k`). **Hero creatures:** `≤ 100,000` `LOD0`. **Static props/architecture:** **Nanite**-enabled (or `≤ 100,000` conventional LOD fallback for masked foliage).     | [A3D04](../../limits/3d-pixel-art.md#a3d04--mesh-complexity)                                    |
| Textures & Mats     | Source maps up to `4,096 px` (`2,048²` standard hero maps), `≤ 67,108,864 px` aggregate source area, `≤ 16` shared **Substrate / Master Material** instances (with optional **RGB Material / Wear / Dye / Wetness Masks**) per hero assembly. Cooked to **`BC7`** (`BaseColor` sRGB, linear `ORM`) and **`BC5`** (`MikkTSpace` DirectX `-Y` `Normal`) with Texture Streaming + per-material tiling **Detail Normals**. | [A3D05](../../limits/3d-pixel-art.md#a3d05--textures-and-materials)                             |
| Rig, morphs & cloth | `≤ 256` deform joints (full MetaHuman/Manny body + 30 finger bones + `*_twist_*` helpers + RigLogic face), `≤ 8` bone influences/vertex (`CustomizableObjectNumBoneInfluences=Eight` in Mutable), `≤ 64` clips, **Skeletal Mesh Morph Targets** (physique, `bodyCompression`, **Pose-Space RBF** `Pose Driver`), **Chaos Cloth**, **`RBAN`** rigid armor plates, and **`AnimDynamics`** hanging straps.                | [A3D06](../../limits/3d-pixel-art.md#a3d06--articulation-and-visual-composition)                |
| Source exchange     | `≤ 128 MiB` uncompressed source exchange file (`.fbx`/`.glb`/`.usd`) prior to Unreal cook.                                                                                                                                                                                                                                                                                                                             | [A3D02](../../limits/3d-pixel-art.md#a3d02--encoded-intake-and-runtime-payload)                 |
| Look-specific       | Geometry vs. shader responsibilities and Lumen review conditions.                                                                                                                                                                                                                                                                                                                                                      | [Production notes](../../../art-direction/decisions.md#how-the-current-look-changes-production) |

---

## Asset-category 3D guidance (non-character & creature specifics)

Apply the matching category rules alongside Steps 1–11 so precision, pivots, and engine shaders fit the physical subject:

### Weapons, tools, and held equipment

- **True straightness & symmetry axes:** Image-to-3D frequently introduces subtle banana-bends or thickness wobble along straight blades, spear shafts, axe handles, and bow limbs. Always align the weapon's primary shaft/blade along a cardinal Blender axis, replace or true warped cylindrical hafts and flat beveled blades with clean straight hard-surface geometry, and transfer/retain sculpted guards, pommels, leather wraps, and carvings from the 3D donor.
- **Grip & attachment pivots:** Place the root origin at the **exact palm grip contact frame** (with forward/edge orientation consistent across the weapon family) and record secondary two-hand or scabbard socket landmarks in the study record. Verify actual hand closure in a `1:1` 30-bone `WeaponGrip30` render ([Character anatomy §4.4](character-anatomy.md#44-hands-wrists-ankles-and-feet-30-bone-extremities)).
- **Hard bevels & materials:** Mark every sharp blade ridge, fuller border, and guard bevel as a UV seam (`use_tspace=True`) and separate steel (`MM_Metal`, `Anisotropy = 0.0` default unless blade UVs run strictly parallel to grind direction), oiled wood hafts, and leather grip wraps onto clean material slots or masks.

### Props, containers, and interactive mechanisms

- **Real hollow cavities & separated moving parts:** Anything that opens, tilts, or detaches in play (`chest_lid`, `door_leaf`, `lantern_bail`, `lever`) must be a separate mesh object with its pivot at the **physical hinge pin** and a closed interior cavity (never a solid painted black cap across an open container).
- **State coherence (`intact`, `damaged`, `depleted`):** Author all simulation-recorded states in one `.blend` scene (one collection per state sharing identical root origin and ground contact; [state sheets](#props-structures-and-state-sheets)) by displacing, cracking, or removing real structural parts rather than regenerating an unrelated mesh per state.

### Trees, foliage, rocks, and natural scatter

- **Natural growth silhouette (zero cloud-balls or stacked cones):** Follow accepted [world nature direction](../../../art-direction/decisions.md#current-visual-requirements--october-31-2026): irregular crowns with real sky gaps between boughs, visible interior trunk/branch structure, and readable shaded undersides—never solid green marshmallow canopies, stacked-cone cartoon pines, or opaque paper-flat leaf tiers.
- **Nanite trunks/rocks vs. masked foliage & wind:** Author solid trunks, branches, boulders, and cliffs as closed manifold **Nanite** meshes (`min Z = 0` rooted slightly below terrain contact so slopes never expose floating bases). For masked leaf clusters, ferns, and grass, provide clean alpha-tested foliage cards with edited upward/outward vertex normals (softening harsh self-shadowing), conventional `LOD0–LOD3` fallbacks, and clean vertex-color/pivot gradients for world wind sway (`AD07`).

### Modular buildings and architectural kits

- **Exact grid dimensions & snap seams:** Hand-model structural wall panels, posts, beams, roofs, doors, and window openings directly to the game's exact metric build dimensions and snap pivots—using image-to-3D or sculpting only for localized surface accents (carved lintels, stone trim, iron hardware) baked onto clean low-poly modular pieces. Keep individual repeated building parts lightweight (avoiding multi-thousand-triangle unreduced corner posts).

### Nonhuman creatures and animals

- **Species-accurate anatomy & dedicated rigs:** Start from verified specialist/library sources (such as approved `WildMesh 3D` / `Fantasy Creatures` benchmarks) or thoroughly audited multi-view sculpts. **Never rename or force a humanoid auto-rig onto a quadruped, bird, or creature**—use Blender `Rigify` species templates (`quadruped`, `horse`, `cat`, `wolf`, `bird`, `shark`) or a custom anatomical armature ([rig routes](#rig-routes)).
- **Telegraph poses first:** Block and verify attack `wind-up`, `contact`, and `recovery` silhouettes from front, side, behind, and gameplay camera elevation before polishing idles ([Creatures profile](profiles.md#creatures)).

---

## Step 1 — Choose the build route

Pick the most direct route that satisfies the brief's locks:

| Route                     | Use when                                                                                                         | Typical subjects                                                                                       |
| ------------------------- | ---------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| **Reuse or library**      | An approved project asset or licensed CC0/CC-BY library model already has the right form                         | Familiar wildlife, plants, rocks, common tools                                                         |
| **Family fit**            | Subject shares an accepted canonical body, rig, and clip set                                                     | Character and outfit combinations on an approved body family                                           |
| **Image to 3D + Retopo**  | Distinctive organic or sculpted form transferred via [Meshy-to-UE5 transfer](meshy-to-ue5-transfer.md)           | Signature props, creatures, modular clothing, footwear, armor, hero heads/bodies                       |
| **Hybrid**                | Rigid geometric base (straight weapon blade/shaft, architectural frame) combined with sculpted/transferred parts | Weapons, hinged chests, ornate furniture                                                               |
| **Wrapped family member** | Fitting a sculpted body or head onto canonical shared vertex topology ([below](#wrapped-family-members))         | Canonical body-grid supports and head identities ([Body reference families](body-reference-family.md)) |
| **Hand-modelled**         | Exact snap grids, openings, hinges, or repeated modules dominate                                                 | Modular wall panels, gates, posts, architectural kits                                                  |

### Family fit for people

Retained historical study note: [`scripts/prepare-human-study.py`](../../../scripts/prepare-human-study.py) built the early study cast on CC0 MakeHuman/MPFB bodies, which are **permanently rejected as visible game people** ([art direction](../../../art-direction/decisions.md#how-the-current-look-changes-production)). Use that script strictly for explicitly authorized maintenance of retained historical study files—never to create a new person or substitute for the UE5 canonical body family (`foundation-sources.json`).

### Wrapped family members

Transferring a distinctive sculpted body or face onto shared canonical `LOD0` topology so every build shares vertex order, UVs, morph targets, and wardrobe bindings follows [Meshy-to-UE5 Tier 3](meshy-to-ue5-transfer.md#tier-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig), [Character anatomy](character-anatomy.md), and the committed [`scripts/art/person-transfer.py`](../../../scripts/art/person-transfer.py) pipeline ([Body reference families §7 & §15](body-reference-family.md#7-transfer-the-entire-reliable-surface)).

---

## Step 2 — Add the 3D facts to the brief

Record alongside the shared [Stage 1 brief](README.md#stage-1--brief-no-spending):

- **Size in metres:** exact real-world height or dimensions (individual stature for people, game-definition dimensions for objects).
- **Handedness & separable parts:** which items are separate equippable/movable assets vs. permanent parts of the mesh, plus grip, socket, and hinge pivots.
- **Simulation states:** visible states recorded by the game (`intact`, `damaged`, `empty`, `full`, `lit`), authored from one shared-origin `.blend`.
- **Clips:** `Idle`, `Walk`, and `Run` for walking characters (independent `AnimSequence` assets on shared UE5 `USkeleton`s), plus requested action/attack clips.
- **Signature & locks:** defining silhouette, construction, and left/right asymmetric landmarks.

---

## Step 3 — Make clean reference views

Image-to-3D reconstructs exactly what the views show—dramatic shadows, perspective distortion, or cropped limbs bake directly into 3D errors.

**Clean-view rules (technique, not style):**

- Single complete subject including feet/base, centered on a shared ground line and identical scale across all views, `≥ 1,024 px` (`2K` preferred) PNG, zero edge cropping.
- Even, diffuse softbox/overcast studio light (`0` cast shadows, `0` harsh specular hotspots, `0` rim light or fog) on a plain neutral light-grey background, **preserving full material grain and painted tonal variation**.
- Long-telephoto / near-orthographic camera (`12°–16°` FOV) at mid-height (`0` wide-angle distortion).
- **Bodies in canonical A-pose:** arms `~35°–42°` down from horizontal clear of the torso, legs slightly apart, palms open with separated fingers, neutral closed-mouth expression, wearing world-selected [fitted baseline undergarments](../../worlds/base/people-appearance.md#baseline-coverage).
- **Separate what gameplay separates:** exclude held weapons, shields, and removable packs from body/garment views; generate **one single left item** for symmetric pairs (boots, gauntlets, pauldrons). For wearables, generate **Set A (on-body)** first and **Set B (isolated + macro)** second ([Modular wardrobe §2](wardrobe.md#2-generate-two-ordered-reference-sets-per-wearable)).

**View generation & ruler agreement check (mandatory before 3D spend):**

1. Crop existing views only if they already meet every rule above; otherwise generate `v01-front.png`, `v01-back.png`, `v01-left.png`, `v01-right.png` conditioned on the approved concept and anchor view ([tools](tools.md#higgsfield); inspect GPT Image back views for side-by-side double figures and verify side-view nose facing).
2. Stitch all views across horizontal alignment ruler lines (`garment-tool.py views-sheet`) and verify identical landmark heights, fastener routing, colors, and left/right side assignments. Mirror a clean side view on bilaterally symmetric subjects if the opposite generated profile staggers in perspective.

### Head views

For a standalone [generated head](#give-a-person-a-generated-head), prepare four `2K` `3:4` orthographic head-and-neck bust views (crown to clavicles, neutral open-eyed closed-mouth expression, plain dark-grey crew undershirt below the collarbones, consistent hair lock/braid side description across all four views).

---

## Step 4 — Generate model candidates

1. Estimate credits/cost against the `$10` task ceiling ([tools](tools.md#estimate-and-record-cost)).
2. Generate `3` candidates on the full path (`2` Meshy Multi-Image-to-3D seeds + `1` Tripo H3.1 Multiview; `1` Meshy candidate on the simple path) requesting `40,000–100,000` donor triangles + `4K`/`2K` PBR maps ([settings](tools.md#image-to-3d)). Leave rigging until Step 8.
3. Save raw `.glb` downloads unchanged (`models/m0N-<subject>.glb`) with job JSONs and upload the batch immediately to private S3 (`art-studies` / `curated-private`).

---

## Step 5 — Inspect and compare candidates

Inspect actual 3D files cold—**bare clay first** (textures hide geometric faults), then PBR—across `Front`, **true `90°` `Side`**, `Back`, and `3/4` ([cold visual check](README.md#holistic-visual-check-first--take-the-blinders-off)):

| Check                            | Reject or repair when                                                                              |
| -------------------------------- | -------------------------------------------------------------------------------------------------- |
| Silhouette, straightness & locks | Proportions or locked details miss the 2D views, or rigid weapon blades/shafts bend                |
| Fused or webbed parts            | Fingers merged into mittens, sleeves webbed to ribs, robes bridging legs, props fused into hands   |
| Missing / hallucinated forms     | Flattened backs, holes, invented belts/ornaments, or 3D features painted flat onto smooth clay     |
| Asymmetry                        | Asymmetric marks/straps mirrored or placed on the wrong side                                       |
| Texture cleanliness              | Baked specular hotspots, crushed black shadows, blurred facial/weave detail, or off-palette colors |

Run `art-tool.py report` (`--profile character|creature|garment|prop`, omitting `--strict` clip checks on unrigged raw candidates) and render a matched-scale turntable comparison sheet (`art-tool.py sheet models`) beside the reference figure and 2D views. If candidates repeat the same flaw, fix contradictory views at Step 3 or switch build routes rather than rerolling blindly.

---

## Step 6 — Human Developer picks a candidate

Present the turntable comparison sheet inline with cleanup notes and a concise recommendation (adding a rough UE5 look-dev capture when shader/lighting readability affects the choice). Record the Human Developer's selection.

---

## Step 7 — Clean and normalize in Blender

Work in an editable copy `work/f01-<subject>.blend` using Blender `5.2+` ([tools](tools.md#blender)); never overwrite `models/m0N-*.glb`.

1. **Choose execution order:** Local/canonical rigs run `cleanup → rig/skin → clips`. Higgsfield's `3d_rigging` URL route rigs the raw front-facing candidate first, followed by weight-preserving local cleanup.
2. **Normalize unrigged static models:** Run `art-tool.py normalize` (`--height H --rotate-deg 0|-90 --max-texture 2048 --blend ...`, adding `--profile prop` for props) to center horizontally, place `min Z = 0`, face `-Y` Front, weld `0.1 mm` duplicates, and strip stray cameras/lights. On rigged meshes, preserve the armature rest coordinate frame (`0` blind unrigged transforms).
3. **Execute Meshy-to-UE5 topology, outer-shell, UV, and `4K → 2K` `EMIT` bake rules:**
   - Follow [Meshy-to-UE5 Tier 1](meshy-to-ue5-transfer.md#tier-1--universal-meshy-to-ue5-transfer-all-3d-assets-props-weapons-foliage-creatures-bodies-wearables) in full: clear custom split normals (`customdata_custom_splitnormals_clear()`), extract hole-free outer shells on thin/open items (`0` blind `recalc_face_normals` on open tubes), project clean manifold quad topology (`1–2` concentric opening/trim loops, pre-modeled cuff folds and split-normal lip returns, `0` raw AI decimation confetti, `0` Voxel Remesh across plates or limb gaps), unwrap `≤ 30–48` contiguous UV charts with **every hard bevel edge marked as a UV seam**, and bake `BaseColor`/`Roughness`/`Metallic` (`EMIT`), `MikkTSpace` `NORMAL`, and `AO` (`≥ 0.55–0.60` floor, `16 px` dilation) in **native `0 mm` overlap space** before pose/fit deformation.
   - During boundary cleanup, delete only dangling single-face tabs (`≥ 3` boundary edges)—never `≥ 2`-boundary-edge faces, which erodes narrow straps and collars.
4. **Assign shared UE5 Master Materials:** Name material slots semantically (`≤ 16` per hero assembly, distinct placeholder `Principled BSDF` base colors per slot for Interchange) targeting shared Unreal Master Materials / Substrate instances ([Production materials](production.md#materials-and-textures)).

---

## Step 8 — Rig and skin

### Rig routes

| Route                      | Use for                                               | Procedure                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| -------------------------- | ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Canonical family rig**   | Modular human bodies, heads, hair, and wearables      | Shared **UE5 MetaHuman / Manny-compatible hierarchy** (`≤ 256` deform joints: `*_twist_*` chains, 30 finger bones, clavicle/hip helpers, `875`-bone facial RigLogic, `≤ 8` influences) synchronized in one measured native rest frame ([Meshy-to-UE5 Tier 3](meshy-to-ue5-transfer.md#tier-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig)). Never use legacy MPFB or 24-bone browser rigs for new UE5 characters. |
| **Automatic humanoid rig** | Standalone non-family biped prototypes                | `3d_rigging` at real height on a front-facing (`glTF +Z`) textured GLB ([tools](tools.md#rigging-and-clips)), followed by clip retargeting or local weight refinement.                                                                                                                                                                                                                                                                            |
| **Authored / Rigify rig**  | Quadrupeds, birds, monsters, and non-humanoid anatomy | Enable Blender `Rigify` species templates (`quadruped`, `horse`, `cat`, `wolf`, `bird`, `shark`) or build an anatomical armature; refine weights manually and export deform bones only.                                                                                                                                                                                                                                                           |

### Skinning checks

Before authoring animation clips, pose the rigged mesh through full articulation extremes and inspect cold in bare clay + PBR:

- arms raised horizontally (`90°` T-pose) and overhead (`150°` reach with `~2:1` clavicle-to-humerus rhythm);
- elbows and knees flexed `~120°` and full `DeepSquat`;
- `45°` axial torso twist and `SplitLunge`;
- **30-bone hands/gauntlets** opening, clenching a tight fist (`FistClench30`), and gripping a weapon (`WeaponGrip30`).

Apply [Meshy-to-UE5 Tier 2](meshy-to-ue5-transfer.md#tier-2--rigged--deforming-meshy-transfers-wearables-armor-creatures-articulated-gear) and [Character anatomy §4.3–§4.4](character-anatomy.md#43-shoulders-axillae-and-flesh-deformation-at-pose-extremes-90-and-150): pose-matched registration + `< 0.1 mm` exact `8`-influence Inverse-LBS roundtrip, pose-aligned thumb/finger binding, component-isolated mechanical weights, shipped **Pose-Space RBF (`Pose Driver`)** joint correctives, **`RBAN`** colliding armor plates, **`AnimDynamics`** straps, and **Unreal `ChaosClothAsset`** single-sided sim proxies for cloaks and long skirts.

**Rough UE5 export rehearsal first:** Import the rigged mesh and most demanding attachment into **Unreal Engine 5** immediately after skinning to verify scale (`1 m = 100 uu`), left-handed axis conversion, bind pose, foot planting, and joint bends before spending time on final clips or look-dev polish.

### Give a person a generated head

- **Modular UE5 family people (default):** Never neck-chop a one-piece body; transfer the canonical or sculpted head onto the shared UE5 `LOD0` head topology + `875`-bone facial armature with `0.000 mm` welded collar continuity ([Meshy-to-UE5 Tier 3](meshy-to-ue5-transfer.md#tier-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig), [Character anatomy §4.1](character-anatomy.md#41-faces-heads-and-eyes)).
- **Authorized maintenance of retained standalone single-mesh study figures only:** Diagnose bare-clay head shape first (`≥ 2.1–4.0 cm` sculpted nose projection, real brow/lid/lip relief). If surface-only paint/UVs failed on sound sculpted geometry, repair textures in place. If head geometry failed, generate `4` [head views](#head-views), reconstruct via Tripo H3.1 Multiview (`left, back, right, front`, `--texture_alignment geometry --face_limit 20000`), measure pupil centers and spacing programmatically, graft ~4 cm inside the lowest neckline via `art-tool.py head`, keep `2048²–4096²` facial maps and original clip frame rates (`30 fps`), and inspect the neck join standing and mid-run from all four angles (`2026-11-03-character-fixes` study record).

---

## Step 9 — Make the clips

Follow [Animation authoring](animation.md) for motion reuse, new Kimodo human motion, **Unreal IK Retargeter** / Control Rig setup, and `art-tool.py clips` stride measurement. Walking characters require `Idle` and `Run` (plus `Walk` for standard locomotion) on their skeleton. Fix blocking rig, skin-weight, or garment clearance issues before finalizing clips.

### Animate a saved model

Restore the archived model and rig from S3 and follow [Animate a saved model](animation.md#animate-a-saved-model) without re-running 3D mesh generation.

---

## Step 10 — Export and check in the game's look

1. **Export for UE5 Interchange:** Export **FBX** (`mesh_smooth_type='FACE'`, `use_tspace=True`, `add_leaf_bones=False`, `use_armature_deform_only=True`, `bake_anim=False` on shared-skeleton modular parts; [exact Blender call](tools.md#blender)), `.glb`, or `.usd` to `export/f01-<subject>.fbx`.
2. **Strict technical report:** Run `art-tool.py report --out "$S/review/reports" --profile character|garment|creature|prop [--nanite] --strict "$S/export/f01-<subject>.fbx"` on the **actual exported file** (`0` zero-area faces, valid height/ground contact, `≤ 8` influences, passing budgets).
3. **Neutral Cycles gate → Dual-tier Unreal Engine 5 look check:**
   - Approve geometry (`Clay`) and maps (`PBR`) cold in **matched Blender Cycles** first ([Matched-scale comparison](README.md#matched-scale-comparison)).
   - Import via **Unreal Interchange** into `/Game/LookDev/L_CharacterStudio` (`12°–16°` telephoto FOV, unobstructed `SkyLight` studio HDRI, manual exposure; [UE5 studio rules](tools.md#unreal-engine-5)) beside a reference human under **both Lumen hero lighting (daylight, shade, warm firelight) and the active economical `DefaultEngine.ini` client profile**.
   - Inspect cold across `Front`, **true `90°` `Side`**, `Back`, `3/4`, and `1:1` crops: verify `1 m = 100 uu` scale, mirror symmetry, `BC5` normal polarity, **zero `MikkTSpace` + `DetailNormal` triangle faceting**, Substrate/Master Material response (`MM_CharacterSkin` SSS, `MM_Eye`, `MM_Cloth` Fuzz, `MM_Leather`, `MM_Metal`, `MM_Chainmail`, Groom), `LOD0–LOD3` morph retention, planted feet at world travel speed, and post-RBF / Mutable / ChaosCloth / RBAN behavior.
4. **Play checks, fidelity sheet & blind critique:** Complete the profile's [play checks](profiles.md#play-checks), render the matched-scale comparison sheet against `Set A` / concept art, and pass a blind [independent critique](README.md#independent-critique) for every new character, wearable kit, or creature.

---

## Props, structures and state sheets

Rigid props and modular structures run Steps 1–7, 10, and 11 (skipping Steps 8–9 unless articulated):

- Model modular building parts to exact game dimensions and openings.
- Keep all simulation-recorded states in one `.blend` (`<subject>-intact`, `<subject>-damaged`, `<subject>-depleted`) sharing one origin/pivot so state swaps never jump, and export `export/f01-<subject>-<state>.fbx` (or `.glb`).
- Separate invention/construction kit pieces into individual objects with pivots at join sockets and material names matching physical composition.

---

## Step 11 — Accept, preserve and hand off

Obtain Human Developer acceptance (Decision C), publish all study candidates/sheets/critiques to `--boundary art-studies --domain curated-private` and final `.blend` masters, FBX/GLB/USD exports, maps, reports, and scripts to `--boundary art-library --domain curated-private` ([preserve rules](README.md#9-preserve-and-resume)), verify fresh restore hashes, and finalize the [study record](study-record.md). Game installation proceeds separately through [Assets and animation](../assets-and-animation.md) when integration is authorized.
