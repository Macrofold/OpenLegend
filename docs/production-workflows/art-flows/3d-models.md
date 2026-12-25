# 3D models: universal 3D foundations, consumer budgets, and shared procedure

This page owns **Level 2 (Universal 3D Art Foundation)** of the [art workflow](README.md): the geometric, topological, UV, normal/tangent, seam, rendering, and **Unreal Engine 5 (`UE 5.9`)** consumer laws inherited by **every** 3D asset, plus the shared 11-step 3D lifecycle.

**Load ONLY your asset's Level-3 subject branch and active process modules (skip all sibling branches; see the [reading guide](reading-guide.md)):**

- **Peer Level-3 subject branches (pick the one you are building):**
  - **Props, weapons, tools, containers & mechanisms:** [3d-props-and-objects.md](3d-props-and-objects.md)
  - **Trees, foliage, rocks & modular architecture:** [3d-environments-and-architecture.md](3d-environments-and-architecture.md)
  - **Nonhuman creatures & animals:** [3d-creatures.md](3d-creatures.md)
  - **Human bodies, heads & hair:** [character-anatomy.md](character-anatomy.md) + [people.md](people.md) (+ [body-reference-family.md](body-reference-family.md) when authoring multi-slider `(M, F)` grids)
  - **Wearables & modular wardrobe (clothing, footwear, cloaks, gloves, armor):** [wardrobe.md](wardrobe.md) _(peer sibling of human bodies—do not load human-body authoring docs to build wearables)_
- **Cross-cutting 3D process modules (load only when your route uses them):**
  - **Converting an image-to-3D (`Meshy` / `Tripo`) sculpt to UE5:** [meshy-to-ue5-transfer.md](meshy-to-ue5-transfer.md)
  - **Live 3D visual diagnosis, X-ray rig audits & replayable surgical polish:** [blender-mcp.md](blender-mcp.md)
  - **Skeletal animation & retargeting:** [animation.md](animation.md)

Commands and provider settings live in [Tools and defaults](tools.md). Visual style, proportions, and palette come strictly from the world's [art-direction production notes](../../../art-direction/decisions.md#how-the-current-look-changes-production).

---

## Universal 3D principles (inherited by every 3D asset)

1. **Construct in intrinsic 3D space—preserve raw `4K` 3D sculpt donors intact, and never invent visible geometry/textures in code or disguise donor destruction as "cleanup."**
   - _Choose the construction method that fits the physical form:_ Model manufactured straight architectural grids, timber beams, and exact mechanical hinges directly along true symmetry axes and metric dimensions in Blender. Conversely, **every organic, anatomical, sculpted, tailored, or armored wearable/creature 3D surface—including all visible trims, bindings, pipings, plackets, collars, cuffs, eyelets, laces, straps, buckles, rivets, pauldrons, elbow/knee wings, chainmail voiders/skirts, and textures—must carry over directly from a cold-audited `4K` 3D sculpt donor (or genuine physical cloth/botanical simulation over clean flat panels)**. Whenever a required sub-part, distinct structural configuration (e.g., open vs. closed cloak or visor, separable cowl), or extreme multi-plane joint pose (`90°`/`150°` raised limbs) lacks a matching 2D/3D source, **generate the matching 2D reference views and `4K` 3D sculpt donor first** within authorized task spend.
   - _What counts as forbidden procedural generation in headless Blender Python (never rationalize code-built art as "hardware/trim construction" or "macro baking"):_
     - Creating **any** visible exterior 3D surface, trim, cord, lace, strap, belt, buckle, clasp, eyelet, collar/bib, shoulder lame/pauldron, arm tube, chainmail skirt, or inflated-bare-body "glove/undershirt" from code (`bmesh.verts.new` or `from_pydata` boxes, tubes, strips, rings, cones, or grids; `bmesh.ops.create_*`; `bpy.ops.mesh.primitive_*`; `math.sin`/`math.cos`/`np.exp` wave, dome, or cushion formulas; or polar `(phi, z)` angle warps turning closed meshes into open ones).
     - Synthesizing or overwriting `BaseColor`, `Normal`, `Roughness`, or `Metallic` maps in code (`use_selected_to_active=False` self-bakes without the `4K` high-poly donor, procedural `sin`/`cos`/`exp` diamond-quilting or stitch-dash paint, single-texel/constant-UV solid-color swatches, or replacing a `4K` donor's baked textures with a flat repeating 2D macro tile). `Set B` 2D macros serve **strictly** as secondary high-frequency micro-grain **Detail Normals / Detail Roughness** layered gently in the shader _over_ an intact `selected_to_active=True` `4K` donor bake—never as a substitute for the donor's own `BaseColor`, `Normal`, or `ORM`.
     - _The ONLY legitimate geometry constructed in code during donor transfer:_ (a) surface-locked retopology, decimation, or flat (`smooth=0.0`) long-edge subdivision whose vertices remain directly on the raw 3D donor surface, (b) a narrow **`6–10 mm` hidden inward rim return** turning an open 1-edge border inward after stripping an interior double-wall cavity (plus **`2–2.5 mm` closed matte-dark inner thickness walls** on flared/overhanging rigid armor cups so raised-arm views never expose hollow single-sided voids), (c) a **strictly recessed interior articulation backing** hidden behind split rigid armor plate/knuckle seams (`0` pokes through rest-pose donor armor, `0` replacing exterior donor chainmail or palms, real conformal UVs) so bare skin never flashes when rigid plates hinge, and (d) invisible runtime collision or Mutable `SM_*_ClipProxy` helper volumes.
   - _What counts as forbidden destructive donor mangling (never disguise donor amputation or melting as "mesh cleanup"):_
     - Pruning disconnected donor sub-parts by coarse area thresholds (such as `< 0.5%–1.0%` of total mesh area, which silently deletes real sculpted buckles, clasps, rivets, eyelets, and lace tips on import—prune only microscopic floating generator dust `< 0.005%` area sitting `> 5 mm` in empty air off the surface).
     - Slicing out (`bisect_plane`) or smoothing flat (`smooth_vert`, `SMOOTH`, `LAPLACIANSMOOTH`, `Taubin` loops on detailed meshes, `VOXEL` remesh) real sculpted laces, cords, plackets, belts, buckles, armor ridges, or helmet visors on either the high-poly bake source or the game mesh.
     - Merging vertices (`remove_doubles` / `WELD`) with a threshold wide enough (`> 0.05 mm` in real-world metres, or applied before scaling normalized `.glb` units to real metres) to collapse helmet breathing holes, lace gaps, finger clefts, or overlapping plate seams.
     - Deleting inner cavity faces via local per-face `dot(normal, radial)` cutoffs (which chew ragged holes into deep exterior folds, armpit cloth, rolled collars, and winged couters) instead of paired opposite-wall + topological region classification, or squashing conformal UV charts into distorted rectangles (`pack_rectified_treemap_uvs`) to chase an artificial UV-fill percentage.
   - _Sound 3D operations_ act in the object's physical coordinate frame: clean hard-surface architectural modeling along true symmetry/hinge axes, detail-preserving two-sided low-frequency registration (`pos_fitted = pos_donor + Δ_low`) against verified 3D sculpts in the donor's actual sculpted pose, displacements along **outward surface normals**, radial scaling in **planes perpendicular to local shaft or bone axes**, rigid per-part transforms on unbending wood/stone/metal, and real physical simulation—never multiplying one horizontal world axis (`x *= α` while leaving `y` untouched) or slicing angled parts with world-`Z`/`|X|` cutoffs.
   - _Intrinsic regional masks & visual diagnostic overlays (`0` blind coordinate guessing):_ Define spatial influence and lock masks from **topological part/material groups, the skeleton's own bone-weight partitions (`Σ w_bone`), local bone-axis coordinates `(s_along, r_perp)`, and geodesic surface diffusion across welded seams** rather than world `(X, Y, Z)` meter thresholds. When a 3D deformation, mask boundary, or correspondence pass pinches, kinks, or misses after two tries ([two-pass diagnostic escalation](README.md#universal-art-principles-all-media)), **inspect a diagnostic clay + vertex-color heatmap** (active mask weights `0 → 1`, multi-mesh seam ownership, triangle stretch, or ray-hit vectors—ideally live in `< 1 s` via [Interactive Blender MCP](blender-mcp.md#workflow-1--sub-second-visual-root-cause-diagnosis-two-pass-escalation-engine)) and verify explicit axis signs (`-Y` forward vs. `+Y` backward, `+Z` up) before editing solver math again.
2. **Three-tier detail ownership: `LOD0` geometry vs. `MikkTSpace` tangent normals vs. tiling Detail Normals.**
   - **Runtime `LOD0` geometry** owns every silhouette-breaking contour, primary structural/organic volume, major/medium fold, and stepped bevel/trim (`≥ 1.5–4 mm`)—verified cold in **grazing raking-light bare clay** with normal maps disabled.
   - **`MikkTSpace` tangent-space `Normal` + `AO` maps** (`2048²–4096²` baked once directly from high-resolution `4K` sources) own shallow sub-triangle creases, surface carving, and fine stitching.
   - **UE5 Master Material tiling `Detail Normals` & `Detail Roughness`** own micro-surface grain.
   - _Never_ run blind global Laplacian/dihedral smoothing loops or blur-ratio texture equalizers (`albedo / blur_512`) that melt intentional bevels, ridges, or structural landmarks to satisfy a global proxy number.
3. **Clean normals, contiguous panel-and-part-proportional UV charts (`0` confetti), and the Hard-Edge = UV-Seam Law.**
   - Clear imported custom split normals (`customdata_custom_splitnormals_clear()`), orient face normals explicitly outward (`0` blind `recalc_face_normals` on open-boundary tubes), unwrap into **clean contiguous topological UV charts proportional to actual physical panels, anatomical regions, and disconnected rigid sub-parts** (`1–3` contiguous charts per panel or disconnected sub-part—typically `~8–30` on a simple single-shell prop or garment, and scaling naturally with sub-part count on multi-part articulated mechanisms or armor—with `0` overlaps, `8–16 px` margin dilation, and **never `Smart UV Project` or un-remeshed `1,000+`-island decimation confetti**), mark **every sharp/hard bevel edge and material boundary as a UV seam**, and export exact `MikkTSpace` tangents (`use_tspace=True` after triangulating only `>4`-gons). Never merge separate articulating parts, skip hard-bevel seams, or collapse rim-return UVs into degenerate slivers to hit an arbitrary island-count number, and never non-uniformly stretch curved 3D charts into rectangles (or compress inner-joint/underarm UVs) to inflate UV-fill percentages.
4. **Multi-mesh and UV assembly-seam transparency.**
   - Whenever a continuous physical surface is split across separate mesh parts, modular tiles, or UV charts, **the technical split must be visually and geometrically invisible**: weld paired border positions (`0.000 mm`), unify cross-seam vertex normals/tangents, match skin weights on shared deforming borders, match base albedo/roughness across the join, and **never apply wide seam-hiding smoothing or cavity/normal fades that erase real 3D features crossing or bordering the split**.
   - When a posed deformation or sculpt transfer spans a welded multi-mesh split (such as shoulder/trapezius elevation crossing a `Head ↔ Body` collar seam), solve and unpose the deformation across the **unified welded multi-mesh graph** partitioned by bone weights—never freezing a wide dead-zone around the seam on one mesh while the adjacent mesh moves, which collapses the border into a flat shelf or pinched V-notch.
5. **Physical separation, functional pivots, and the Three Physical Motion Classes for 3D articulation.**
   - Separate what detaches, hinges, equips, or swaps independently in gameplay into distinct objects, placing each object's origin/pivot at its **true physical ground contact (`min Z = 0`), grip point, hinge pin, or modular snap socket**.
   - Match every moving 3D part's geometry connectivity and rigging strictly to its **physical material class**:
     - **Rigid unbending parts** _(forged steel/brass plates, gauntlet finger scales, buckles, clasps, boot soles, weapon blades, hinged chest lids)_: `0%` multi-bone gradient blending and **`0` shared welded triangles bridging two different bones or hinge pivots**. Physically split every separately moving rigid piece along its seam border into its own **non-welded sub-mesh island** (`1` uniform bone/pivot owner per connected rigid island, closed bevel rims) layered over any continuous soft underlayer—assigning different rigid bone weights across a still-welded triangle sheet tears connecting bridges into razor shrapnel spikes and crumpled folds.
     - **Soft deforming anatomy & fitted cloth** _(human/creature skin, muscle & fat, sleeves, trousers, leather gloves)_: Smooth topology-partitioned `≤ 8`-influence skinning (`*_twist_*` chains + strict per-limb/per-digit partitions with `0.000` limb-bone bleed onto torso walls). Because real-time bone-skinned meshes (`LBS`) are hollow shells with zero volume preservation or gravity—and 1D silhouette curves or Laplacian smoothing collapse concave joint pockets into minimal-surface **"bat-wing" webbing**—drive large multi-plane joint bends (`90°`/`150°` shoulders, deep squats/crouches) with **Pose-Space RBF (`Pose Driver`)** corrective morphs transferred from posed 3D sculpts (or physical cloth drape) alongside un-occluded, uncompressed inner-joint UVs ([Meshy-to-UE5 Step 2.5](meshy-to-ue5-transfer.md#step-25--shared-posed-3d-donor-pose-space-rbf-and-open-pose-joint-uv-procedure)).
     - **Free-flowing drapes & loose appendages** _(cloaks, mantles, long skirts, hanging straps, tails)_: Driven by **`ChaosClothAsset`** (lightweight single-sided simulation proxy driving the thick render mesh) or **`AnimDynamics`**, pinned `MaxDistance = 0` strictly at the physical attachment seam/anchor.
6. **Separate asset truth (neutral Blender Cycles) from renderer calibration (UE 5.9).**
   - Verify and approve geometry (`Clay`) and PBR maps (`PBR`) cold in **matched neutral Blender Cycles** (`12°–16°` telephoto FOV, `0%` aspect squish) beside the 2D visual target first.
   - Then import into **Unreal Engine 5** and calibrate Master Materials/Substrate, `SkyLight` HDRI reflections, manual exposure, and `12°–16°` cameras until **`Blender Cycles | UE5 Lumen | UE5 Economical`** match side-by-side—never altering approved geometry or darkening/bleaching albedo maps to fight engine shader settings, while fixing genuine engine-exposed mechanics (`BC5 + DetailNormal` UV-seam flips, LOD reduction, clip pokes, physics collisions) cleanly at their source.

---

## Simple and full paths

Steps 1–3 belong to Brief/Prepare, 4–6 to Make, 7–9 to Finish, 10 to Check, and 11 to Preserve. Both paths honor subject gates (such as separate body/head/wardrobe parts for people under [PPL01–PPL03](../../maintainers/art/people.md)).

| Step           | Simple path (`prototype`)                                                                               | Full path (`finished`)                                                                                        |
| -------------- | ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| 1 Route        | Cheapest identity-preserving route satisfying subject gates                                             | Full route evaluation                                                                                         |
| 2 3D facts     | Real size in metres, pivots, and required clips (other fields only where stated use needs them)         | Complete 3D contract facts                                                                                    |
| 3 Views        | 1 clean front view (cropped if clean, otherwise generated)                                              | Clean multi-view set + horizontal alignment ruler check                                                       |
| 4–6 Candidates | 1 generated/sourced candidate                                                                           | 3 candidates, matched-scale turntable sheet, and Developer pick                                               |
| 7 Clean        | `normalize` (`--profile prop` for static objects); raw-rigged prototypes keep their returned bind frame | Full topology, UV, seam, and native-space bake discipline ([Step 7](#step-7--clean-and-normalize-in-blender)) |
| 8 Rig          | Compatible rig only where articulation is needed; check representative bends                            | Full rig route, extreme-pose skinning checks, and rough UE5 export rehearsal first                            |
| 9 Clips        | Shared [motion procedure](animation.md) (`motion=rough`)                                                | Full motion order, in-place stride measurement, polished contacts and transitions                             |
| 10 Check       | `art-tool.py report` + cold visual look check in **Unreal Engine 5**                                    | All six technical, Cycles, dual-tier UE5, play, fidelity, and blind-critique gates                            |
| 11 Preserve    | Immediate S3 archival of sources and exports                                                            | Same S3 archival rules                                                                                        |

---

## Consumer contract and budgets

OpenLegend's native desktop consumer is **Unreal Engine 5** (`UE 5.9` baseline, Windows DX12 and Apple Silicon Metal). For Unreal delivery, also check the [imported and cooked result](../unreal/art.md).

| Item                | Current Unreal Engine 5 requirement                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | Owner                                                                                           |
| ------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| Format              | **FBX** (primary for skeletal meshes, rigs, morph targets, `MikkTSpace` tangents, and animations), **glTF 2.0 (`.glb`/`.gltf`)** (portable static PBR exchange), or **USD** (assemblies and Chaos Cloth panels) imported via **Unreal Interchange** into `.uasset`/`.ubulk`. No cameras, lights, or embedded scripts.                                                                                                                                                                                                                                                            | [A3D02](../../limits/3d-pixel-art.md#a3d02--encoded-intake-and-runtime-payload)                 |
| Units and axes      | Author in Blender Z-up **metres**, ground/base at `Z = 0` (or functional grip/hinge pivot), facing `-Y` front (`glTF +Z`). **Unreal Interchange** converts cleanly to left-handed Z-up **centimetres** (`1 m = 100 uu`). Verify orientation, mirror symmetry, and scale in Unreal.                                                                                                                                                                                                                                                                                               | [Spatial world](../../spatial-world.md)                                                         |
| Size                | Real physical size in metres (`1.75 m` = `175 cm` in Unreal). Nothing is enlarged into toy proportions for readability.                                                                                                                                                                                                                                                                                                                                                                                                                                                          | [World presentation](../../world-presentation.md#animated-characters)                           |
| Clips               | Shared skeletons store `Idle`, `Walk`, `Run`, and action clips as **independent `AnimSequence` assets** retargeted via **Unreal IK Retargeter** / Control Rig (never duplicating locomotion clips inside every modular mesh FBX).                                                                                                                                                                                                                                                                                                                                                | [Animation authoring](animation.md)                                                             |
| Names               | `<subject>` root, `<subject>-<part>` meshes; **no mesh object may share a name with a bone**.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | [`art-tool.py`](../../../scripts/art/art-tool.py)                                               |
| Mesh (`LOD0`)       | **Measured in true triangulated faces (`loop_triangles` = `tris + 2 × quads`, never raw polygon count or post-bake `Decimate` shortcuts).** **Static props & architecture:** **Nanite**-ready with conventional LOD fallbacks (`≤ 100,000` tris while `apps/unreal/Config/DefaultEngine.ini` keeps Nanite disabled in the live economical profile). **Hero creatures:** `≤ 100,000` `LOD0`. **Hero characters:** `80,000–120,000` assembled `LOD0` (`6,000–15,000` per wearable slot; `30,000–65,000` across multi-piece armor), auto-reduced `LOD1–LOD3` (`~40k`/`~18k`/`~6k`). | [A3D04](../../limits/3d-pixel-art.md#a3d04--mesh-complexity)                                    |
| Textures & Mats     | Source maps up to `4,096 px` (`2,048²` standard hero maps), `≤ 67,108,864 px` aggregate source area, `≤ 16` shared **Substrate / Master Material** instances (Substrate enabled in the look-dev studio; live client currently runs economical `DefaultEngine.ini`) with optional **RGB Material / Wear / Dye / Wetness Masks** per assembly. Cooked to **`BC7`** (`BaseColor` sRGB, linear `ORM`) and **`BC5`** (`MikkTSpace` DirectX `-Y` `Normal`) with Texture Streaming + tiling **Detail Normals**.                                                                         | [A3D05](../../limits/3d-pixel-art.md#a3d05--textures-and-materials)                             |
| Rig, morphs & cloth | `≤ 256` deform joints, `≤ 8` bone influences/vertex (`CustomizableObjectNumBoneInfluences=Eight` in Mutable), `≤ 64` clips, **Skeletal Mesh Morph Targets** (including **Pose-Space RBF** `Pose Driver`), **Chaos Cloth**, **`RBAN`** colliding rigid bodies, and **`AnimDynamics`** secondary chains.                                                                                                                                                                                                                                                                           | [A3D06](../../limits/3d-pixel-art.md#a3d06--articulation-and-visual-composition)                |
| Source exchange     | `≤ 128 MiB` uncompressed source exchange file (`.fbx`/`.glb`/`.usd`) prior to Unreal cook.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       | [A3D02](../../limits/3d-pixel-art.md#a3d02--encoded-intake-and-runtime-payload)                 |
| Look-specific       | Geometry vs. shader responsibilities and Lumen review conditions.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                | [Production notes](../../../art-direction/decisions.md#how-the-current-look-changes-production) |

---

## Step 1 — Choose the build route

Pick the most direct route that satisfies the brief's locks:

| Route                    | Use when                                                                                     | Subject branch / process guide                                                                                                  |
| ------------------------ | -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| **Reuse or library**     | An approved project asset or licensed CC0/CC-BY library source already has the right form    | Verify scale, UVs, and Master Material parity                                                                                   |
| **Hand-modelled**        | Exact snap grids, openings, hinges, or repeated dimensional modules dominate                 | [3d-environments-and-architecture.md](3d-environments-and-architecture.md) · [3d-props-and-objects.md](3d-props-and-objects.md) |
| **Hybrid**               | Mathematically straight/hinged structural base combined with sculpted/generated detail parts | [3d-props-and-objects.md](3d-props-and-objects.md) + [meshy-to-ue5-transfer.md](meshy-to-ue5-transfer.md)                       |
| **Image to 3D + Retopo** | Distinctive organic, creature, or wearable form reconstructed from clean 2D views            | [meshy-to-ue5-transfer.md](meshy-to-ue5-transfer.md) + matching Level-3 subject branch                                          |
| **Family fit / Wrapped** | Modular characters, heads, or multi-build body grids sharing canonical topology and skeleton | [people.md](people.md) · [character-anatomy.md](character-anatomy.md) · [body-reference-family.md](body-reference-family.md)    |

### Wrapped family members

Fitting a sculpted body or head onto shared canonical `LOD0` topology so morph targets, UVs, and modular bindings remain `1:1` compatible belongs to the human-character branch: follow [People built from parts](people.md), [Character anatomy](character-anatomy.md), [Body reference families (§7 & §15)](body-reference-family.md#7-transfer-the-entire-reliable-surface), and [Meshy-to-UE5 Part 3](meshy-to-ue5-transfer.md#part-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig). _(Retained CC0 MakeHuman/MPFB scripts such as `scripts/prepare-human-study.py` are permanently rejected for visible characters and reserved strictly for authorized maintenance of archived historical studies.)_

---

## Step 2 — Add the 3D facts to the brief

Record alongside the shared [Stage 1 brief](README.md#stage-1--brief-no-spending):

- **Real dimensions in metres** from the game definition or character brief.
- **Separable parts & functional pivots:** which components move, hinge, detach, or equip separately, and where each pivot sits.
- **Simulation states:** visible states recorded by the game (`intact`, `damaged`, `empty`, `full`, `lit`), authored from one shared-origin `.blend`.
- **Articulation & clips:** required skeleton/hinge behavior and `AnimSequence` clips where movement applies.
- **Signature & locks:** defining silhouette, construction joins, and left/right asymmetric features.

---

## Step 3 — Make clean reference views

Image-to-3D and modeling sheets require clean, unambiguous visual information:

- **Framing & projection:** Single complete subject including base/feet, centered on a shared ground line and identical scale across all views, `12°–16°` long-telephoto / near-orthographic projection (`0` wide-angle distortion), `≥ 1,024 px` (`2K` preferred) PNG, zero edge cropping.
- **Diffuse illumination:** Even softbox/overcast neutral light (`0` cast shadows, `0` harsh specular hotspots, `0` rim glow or fog) on a plain neutral light-grey background, **preserving full material grain and painted tonal variation**.
- **Separation & symmetry:** Remove separate held items or detachable gear into their own asset views; depict **one single left item** for bilaterally symmetric pairs (`2×` texel density via post-bake mirror pairing); keep clear air gaps between articulated limbs; and use ordered **`Set A` (in-context on host) → `Set B` (isolated + macro)** views for any separable wearable or attachment.
- **Horizontal ruler agreement check (mandatory before 3D spend):** Crop usable supplied views or generate `v01-front.png`, `v01-back.png`, `v01-left.png`, `v01-right.png` ([tools](tools.md#higgsfield)), stitch them across horizontal alignment rulers (`garment-tool.py views-sheet`), and verify identical landmark heights, part counts, colors, and left/right side assignments (mirroring a clean profile on symmetric subjects if the opposite generated side staggers).

---

## Step 4 — Generate model candidates

1. Estimate credits/cost against the `$10` task ceiling ([tools](tools.md#estimate-and-record-cost)).
2. Generate `3` candidates on the full path (`2` Meshy Multi-Image-to-3D seeds + `1` Tripo H3.1 Multiview; `1` Meshy candidate on the simple path) requesting `40,000–100,000` donor triangles + `4K`/`2K` PBR maps ([settings](tools.md#image-to-3d)). Leave rigging until Step 8.
3. Save raw `.glb` downloads unchanged (`models/m0N-<subject>.glb`) with job JSONs and upload immediately to private S3 (`art-studies` / `curated-private`).

---

## Step 5 — Inspect and compare candidates

Inspect actual 3D files cold—**bare clay first** (textures hide geometric faults), then PBR—across `Front`, **true `90°` `Side`**, `Back`, and `3/4` ([cold visual check](README.md#holistic-visual-check-first--take-the-blinders-off)):

| Check                        | Reject or repair when                                                                         |
| ---------------------------- | --------------------------------------------------------------------------------------------- |
| Silhouette, axes & locks     | Proportions or locked details miss the 2D views, or straight structural axes bend             |
| Fused or webbed parts        | Separate elements merged across air gaps or hinges fused solid                                |
| Missing / hallucinated forms | Flattened backs, holes, invented parts, or 3D structure painted flat onto smooth clay         |
| Asymmetry                    | Asymmetric marks/parts mirrored or placed on the wrong side                                   |
| Texture cleanliness          | Baked specular hotspots, crushed black shadows, blurred surface detail, or off-palette colors |

Run `art-tool.py report` (`--profile prop|creature|character|garment`, omitting `--strict` clip checks on unrigged raw candidates) and render a matched-scale turntable comparison sheet (`art-tool.py sheet models`) beside a reference human and the 2D views. Fix repeated view contradictions at Step 3 or switch routes rather than rerolling blindly.

---

## Step 6 — Developer picks a candidate

Present the turntable comparison sheet inline with cleanup estimates and a concise recommendation (adding a rough UE5 look-dev capture when shader/lighting readability decides the pick). Record Developer's choice.

---

## Step 7 — Clean and normalize in Blender

Work in an editable copy `work/f01-<subject>.blend` using Blender `5.2+` ([tools](tools.md#blender)); never overwrite `models/m0N-*.glb`. Keep repeatable builds, bakes, and exports in headless `--background` scripts; use [Interactive Blender MCP](blender-mcp.md) when live viewport diagnostics, X-ray audits, or replayable last-5% surgical patches speed up convergence.

1. **Execution order:** Local/canonical rigs run `cleanup → rig/skin → clips`. Raw-URL auto-rigging (`3d_rigging`) rigs the raw front-facing candidate first, followed by weight-preserving local cleanup.
2. **Normalize unrigged static models:** Run `art-tool.py normalize` (`--height H --rotate-deg 0|-90 --max-texture 2048 --blend ...`, adding `--profile prop` for static objects) to set metric scale, `min Z = 0`, `-Y` Front facing, `0.1 mm` duplicate weld, and helper cleanup. On rigged meshes, preserve the armature rest coordinate frame (`0` blind unrigged transforms).
3. **Topology, UVs, seams, baking, and Stage-1 `1:1` Raw Donor Parity Gate:**
   - Apply the [Universal 3D principles](#universal-3d-principles-inherited-by-every-3d-asset) above, your Level-3 subject branch's structural checklist, and (for image-to-3D donors) [Meshy-to-UE5 Part 1](meshy-to-ue5-transfer.md#part-1--base-static-and-general-3d-donor-transfer-all-generated-3d-assets): clear custom split normals, orient outward normals explicitly, physically separate movable/equippable/articulating sub-parts with accurate pivots, build clean manifold topology (`Nanite`-ready static meshes or clean surface-locked `LOD0` deforming topology preserving `100%` of raw donor trims, hardware, and silhouettes), unwrap conformal panel/part-proportional contiguous UV charts (`0` confetti, `0` rectangular UV squashing) with **every hard bevel edge marked as a UV seam**, bake `4K → 2K/4K` maps via `use_selected_to_active=True` direct-socket Cycles `EMIT` + `MikkTSpace` directly from the unmodified `4K` donor in native `0 mm` overlap space, and **pass the [Stage-1 `0.0 mm` Raw Donor `1:1` Visual Parity Gate](meshy-to-ue5-transfer.md#step-16--stage-1-00-mm-raw-donor-11-visual-parity-gate-hard-block-before-fitting-or-rigging) before running any body fitting, morphs, or skeletal rigging**.
   - **Stage order & non-interference:** Run decimation, sliver removal, and dangling-tab cleanup (`≥ 3` boundary edges only—never `≥ 2`-boundary-edge faces, which erodes narrow strips and rims) **before** deliberate planar/curve cuts (`bisect_plane`), seam splits, or UV baking so generic micro-face filters never chew sawtooth notches into freshly cut straight rims (fairing cut-rim boundary normals smoothly along the cut tangent before any shell solidification). Whenever outward conformity or clearance offsets move thin or double-walled geometry, displace paired inner/outer walls and rim returns coherently together and assert `0` newly folded/inverted faces (`dot(n_after, n_before) > 0`).
4. **Shared UE5 Master Materials:** Assign semantic material slots (`≤ 16` per assembly, distinct placeholder `Principled BSDF` base colors per slot for Interchange) targeting shared Unreal Master Materials / Substrate instances ([Production materials](production.md#materials-and-textures)).

---

## Step 8 — Rig and skin

Skip this step for unarticulated static objects (or place simple rigid hinge pivots for mechanical doors/lids).

### Rig routes

| Route                      | Use for                                          | Owner / procedure                                                                                                                                                                  |
| -------------------------- | ------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Canonical family rig**   | Modular human bodies, heads, hair, and wearables | [Meshy-to-UE5 Part 3](meshy-to-ue5-transfer.md#part-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig) · [People](people.md) · [Wardrobe](wardrobe.md) |
| **Species / authored rig** | Nonhuman creatures, quadrupeds, birds, monsters  | [3D creatures](3d-creatures.md) (Blender `Rigify` species templates or custom anatomical armatures)                                                                                |
| **Automatic humanoid rig** | Standalone non-family biped prototypes           | `3d_rigging` on front-facing (`glTF +Z`) textured GLBs ([tools](tools.md#rigging-and-clips))                                                                                       |

### Skinning checks

1. Pose **every** articulated mesh through its full extreme range (`90°` and `150°` multi-bone limb elevations including `clavicle`/scapula lift, `120°` hinge bends, deep crouch/squat, `45°` axial twist, full `30`-bone digit curl/grip, or jaw/hinge opening) and inspect cold in bare clay + PBR (whole-subject + `1:1` regional crops directly beside matched posed 2D references; use [Interactive Blender MCP Workflow 2](blender-mcp.md#workflow-2--live-rig-joint-pivot-and-weight-transfer-audit) for instant X-ray pivot and multi-frame pose sweeps when diagnosing skinning or clearance) before authoring clips. Whenever comparing a posed render against a 2D reference pose, match the skeleton's joint angles, natural joint curve, and palm/foot orientation to that reference silhouette first so pose-angle discrepancies never masquerade as skinning or sculpt errors. Drive secondary plates, flaps, and corrective morphs strictly from the **physically causal local child-to-parent joint angle** calibrated across the exact peak animation keyframes (never a correlated downstream joint or world axis), and never cull "occluded" inner geometry within an articulating joint's flexion travel from static rest-pose occlusion alone. Never exempt articulating meshes (such as gauntlets, gloves, or sleeves) from posed preflight checks, and evaluate posed edge stretch using true `max` edge ratios across all edges (including `< 3 mm` bevels/seams) rather than `99.9th`-percentile filters or loosened `15×` thresholds.
2. When fitting or skinning a donor whose pose differs from canonical `REST`, follow [Meshy-to-UE5 Part 2](meshy-to-ue5-transfer.md#part-2--articulated-and-deforming-donor-transfer-wearables-armor-creatures-articulated-gear): pose-match the skeleton to the raw donor first, solve detail-preserving two-sided conformity (`pos_fitted = pos_donor + Δ_low`), pose-align and topologically partition articulated digits before weight transfer, physically disconnect rigid multi-bone sub-shells before component-isolated skinning, and unpose via exact `8`-influence Inverse-LBS (`< 0.1 mm` roundtrip).
3. Pair clean `8`-influence base skinning with **Unreal Pose-Space RBF (`Pose Driver`)** joint correctives, **`ChaosClothAsset`** single-sided sim proxies for flowing cloth, **`RBAN`** for colliding rigid plates, and **`AnimDynamics`** for hanging straps/tails.
4. **Rough UE5 export rehearsal first:** Import the rigged mesh into **Unreal Engine 5** immediately after skinning to verify `1 m = 100 uu` scale, left-handed axis conversion, bind pose, contacts, and joint bends before final clip or texture polish.

### Give a person a generated head

Head authoring and repair belong to the human-character branch: follow [People built from parts](people.md), [Character anatomy (§4.1 Cranium, Face & Sensory Organs)](character-anatomy.md#41-cranium-face-and-sensory-organs), and [Meshy-to-UE5 Part 3](meshy-to-ue5-transfer.md#part-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig). _(For explicitly authorized maintenance of archived 2026-11-03 single-mesh study figures only, use `art-tool.py head` per `art-direction/studies/2026-11-03-character-fixes/README.md`.)_

---

## Step 9 — Make the clips

Follow [Animation authoring](animation.md) for clip reuse, new motion generation, **Unreal IK Retargeter** / Control Rig setup, and `art-tool.py clips` stride measurement. Fix blocking rig or weight defects before finalizing motion.

### Animate a saved model

Restore the archived model and rig from S3 and follow [Animate a saved model](animation.md#animate-a-saved-model) without re-running mesh generation.

---

## Step 10 — Export and check in the game's look

1. **Export for UE5 Interchange:** Export **FBX** (`mesh_smooth_type='FACE'`, `use_tspace=True`, `add_leaf_bones=False`, `use_armature_deform_only=True`, `bake_anim=False` on shared-skeleton modular parts; [Blender settings](tools.md#blender)), `.glb`, or `.usd` to `export/f01-<subject>.fbx`.
2. **Strict technical report:** Run `art-tool.py report --out "$S/review/reports" --profile prop|creature|character|garment [--nanite] --strict "$S/export/f01-<subject>.fbx"` on the **actual exported file** (`0` zero-area faces, valid bounds/ground contact, `≤ 8` influences, passing budgets).
3. **Neutral Cycles gate → Dual-tier Unreal Engine 5 look check:**
   - Approve geometry (`Clay`) and maps (`PBR`) cold in **matched Blender Cycles** first ([Matched-scale comparison](README.md#matched-scale-comparison)).
   - Import via **Unreal Interchange** into `/Game/LookDev/L_CharacterStudio` (`12°–16°` telephoto FOV, unobstructed `SkyLight` studio HDRI, manual exposure; [UE5 studio rules](tools.md#unreal-engine-5)) beside a reference human under **both Lumen hero lighting (daylight, shade, warm firelight) and the active economical `DefaultEngine.ini` client profile**.
   - Inspect cold across `Front`, **true `90°` `Side`**, `Back`, `3/4`, and `1:1` close crops using your Level-3 subject branch's part-by-part checklist, confirming `1 m = 100 uu` scale, mirror symmetry, `BC5` normal polarity, **zero `MikkTSpace` + `DetailNormal` triangle faceting**, Substrate/Master Material shading, and clean LOD/Nanite transitions.
4. **Play checks, fidelity sheet & blind critique:** Complete the profile's [play checks](profiles.md#play-checks), render the matched-scale comparison sheet against `Set A` / concept art, and pass a blind [independent critique](README.md#independent-critique) where required.

---

## Props, structures and state sheets

Rigid props and modular structures skip skeletal rigging (Steps 8–9) unless articulated; keep all simulation-recorded states (`<subject>-intact`, `<subject>-damaged`, `<subject>-depleted`) in one shared-origin `.blend` exporting one file per state (`export/f01-<subject>-<state>.fbx`). Detailed part-by-part rules live in [3d-props-and-objects.md](3d-props-and-objects.md) and [3d-environments-and-architecture.md](3d-environments-and-architecture.md).

---

## Step 11 — Accept, preserve and hand off

Obtain Developer acceptance (Decision C), publish all study candidates/sheets/critiques to `--boundary art-studies --domain curated-private` and final `.blend` masters, FBX/GLB/USD exports, maps, reports, and scripts to `--boundary art-library --domain curated-private` ([preserve rules](README.md#9-preserve-and-resume)), verify fresh restore hashes, and finalize the [study record](study-record.md). Game installation proceeds separately through [Assets and animation](../assets-and-animation.md) when integration is authorized.
