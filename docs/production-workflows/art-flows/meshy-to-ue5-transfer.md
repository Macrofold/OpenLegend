# Transferring generated 3D models (Meshy / Tripo) to Blender and Unreal Engine 5

This page is a **cross-cutting 3D process module** under [3D models (Level 2)](3d-models.md) (see [How to read the art workflow docs](reading-guide.md)). Load it **only** when converting an image-to-3D (`.glb`/`.fbx` from `Meshy`, `Tripo`, or `Hunyuan3D`) sculpt into a game-ready **Unreal Engine 5 (`UE 5.8`)** asset—and **stop reading at the highest tier your asset actually uses**:

- **Part 1 — Base static and general 3D donor transfer:** Read for **every** generated 3D asset. **Stop at the end of Part 1** for static props, weapons, containers, boulders, and tree trunks.
- **Part 2 — Articulated and deforming donor transfer:** Add for **rigged or deforming** assets (clothing, footwear, gloves, armor, nonhuman creatures, articulated gear). **Stop at the end of Part 2** for wearables and creatures.
- **Part 3 — Shared-topology and MetaHuman `.dna` rig transfer:** Add **only** when transferring morphable human bodies or heads onto canonical `LOD0` topology and a `342`-bone `Body.dna` / `875`-bone `Face_Archetype_Skeleton`.

---

## Why raw image-to-3D meshes fail if shipped or edited naively

Image-to-3D generators excel at reconstructing rich sculptural silhouette, organic folds, worn surface relief, and painted `4K` texture character from clean 2D views—far surpassing procedural Python math—while remaining **raw sculpt donors rather than finished runtime meshes**:

| Raw image-to-3D characteristic                                               | What breaks if handled naively                                                                                                                                             | Studio-grade transfer rule                                                                                                                                                |
| ---------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`1,000+` fragmented UV islands + imported custom split normals**           | Blind `Decimate` + glTF custom normals flip `MikkTSpace` tangents across every island border, creating a faceted triangle checkerboard under UE5's `BC5` + `DetailNormal`. | Clear custom split normals, build/project `≤ 30–48` contiguous topological UV charts with hard bevels = UV seams, and bake once from the welded `4K` donor.               |
| **`10–16 mm` thick double-walled "foam" shells on open garments/containers** | Keeping or radially inflating both walls creates bulky barrel clothing, bell cuffs, and internal self-collisions.                                                          | Extract **only the hole-free outer surface** (`0` interior cavity walls) and project thin (`1.5–2.5 mm` lip-returned) clean quad topology `0 mm` onto that outer surface. |
| **Baked lighting / specular hotspots or `Metallic > 0` surfaces**            | Harsh 2D reference lighting bakes permanent highlights into `BaseColor`; Cycles `DIFFUSE` baking evaluates `BaseColor × (1 - Metallic)`, turning steel pitch-black.        | Condition `Set B` views under flat diffuse softbox light (preserving full painted grain) and bake `BaseColor`/`Roughness`/`Metallic` via direct-socket Cycles **`EMIT`**. |
| **Porous pinholes on chainmail/filigree & narrow inter-digit/limb gaps**     | Running `Voxel Remesh` across primary steel plates or garments melts crisp bevels/buckles flat and fuses sleeves to ribcages into permanent webbing.                       | Keep `Voxel Remesh` off primary sculpted plates and cloth; use clean quad retopo/templates, and exclude webbed inter-digit triangles from surface snapping.               |
| **`+15%–22%` AI head/part scale drift & un-posed rest thumb/limb angles**    | Raw donor scale bloats skulls (`"pumpkin-head"`), desyncs facial bone pivots, or binds sculpted thumbs onto index-finger bones.                                            | Normalize rigid landmark scale (`1.000×` cranial lock on heads) and pose-align the target skeleton's limbs/digits to the donor **before** fitting or weight transfer.     |

---

## Part 1 — Base static and general 3D donor transfer (all generated 3D assets)

### Step 1.1 — Feed image-to-3D clean, ruler-aligned diffuse views (`Set B`)

1. **Flat diffuse softbox illumination with full surface expressiveness:** Image-to-3D treats bright highlights as white paint and deep cast shadows as black paint or cavities. Generate isolated `Front`, `Back`, `Left`, and `Right` views on flat neutral light-grey under even overcast/softbox lighting (`0` mirror hotspots, `0` harsh cast shadows, `0` rim glow) **while preserving `100%` of the approved design's fine weave, grain, tonal variation, and roughness contrast**.
2. **Near-orthographic framing & horizontal ruler verification:** Use a `12°–16°` long-telephoto / near-orthographic projection at mid-height with consistent ground contact and full bounds visible. Before spending 3D credits, stitch all four views onto a horizontal alignment ruler sheet (`garment-tool.py views-sheet`) and verify against `Set A` / concept art that landmarks align to the same pixel rows and zero hallucinated parts appeared (mirroring the cleaner profile when a bilaterally symmetric item's opposite generated profile staggers).
3. **Single-piece generation for symmetric pairs (`2×` resolution, `0` fused pairs):** For paired items (left/right boots, gauntlets, gloves, pauldrons, sconces), depict **one single left item** across all four views (with open, separated digits where articulated), generate and bake that single piece at full `2K–4K` UV resolution, and mirror-pair in Blender afterward with reversed face winding.
4. **High-resolution donor settings:** Request `30,000–50,000` quads (`60,000–100,000+` tris) or Direct Meshy Ultra geometry + `4K` PBR maps (`--remove-lighting` / `--enable_pbr true`). Save the raw `.glb`, `4K` textures, and `meshy-task.json` unchanged and archive them immediately.

### Step 1.2 — Cold raw-donor audit in Blender Cycles (before any retopo or fitting)

Never write fitting or cleanup code around an uninspected `.glb`:

1. Import the raw `.glb` into Blender `5.2+`, bake its world transform into vertices at identity scale/meters, clear custom split normals (`bpy.ops.mesh.customdata_custom_splitnormals_clear()`), and run a **UV-preserving tight vertex weld (`0.1 mm`)** with smooth shading (`use_smooth = True`) so raw triangle-soup faceting does not masquerade as surface detail.
2. Render the **unmodified raw donor** in matched Blender Cycles (`Front`, **true `90°` `Side`**, `Back`, `3/4`, raking bare `Clay` + `PBR`) directly beside the `Set A` / `Set B` 2D targets.
3. **Gate decision on the raw donor:**
   - Check bare clay cold: do key forms, folds, bevels, fasteners, and surface landmarks exist as **real 3D relief**, or only as flat 2D paint on a smooth tube? Did the generator fuse separate parts, invent geometry, or warp straight manufactured axes?
   - If the donor itself missed primary proportions or fused critical parts beyond clean local separation, fix the contradicting `Set B` view or select/regenerate a clean candidate now rather than writing brittle Python rescue surgery.
   - Where straight manufactured axes warp slightly on an otherwise strong sculpted donor, combine straight hard-surface shafts/blades with sculpted donor details per your Level-3 subject branch ([3D props & objects §2](3d-props-and-objects.md#2-weapons-tools-and-handheld-equipment)).

### Step 1.3 — Solid manifold cleanup vs. hole-free outer-shell extraction

Choose by physical wall structure:

- **Closed solid volumes:** Keep a closed watertight manifold shell. For **Nanite-enabled static meshes** in UE5 (`--profile prop --nanite`), remove loose debris, set accurate metric pivots/ground contact (`min Z = 0`), unwrap clean contiguous `≤ 30–48`-chart UVs, and bake `4K → 2K` maps without unnecessary low-poly silhouette loss.
- **Open thin-walled shells (`1–3 mm` openings, garments, sleeves, boots, open helmets):**
  - Image-to-3D inflates thin sheets into `10–16 mm` hollow double-walled tubes. Delete **only the interior-cavity wall** (plus any stand-in mannequin plug trimmed cleanly along the opening seam) using paired-wall ray visibility and outward normal agreement against a watertight reference BVH.
  - **Restore small crease islands:** Deep fold pockets occasionally fail a naive radial dot-product test—restore small connected exterior pockets so outer extraction leaves **`0` interior holes**.
  - **Open-tube normal law:** Never call `bmesh.ops.recalc_face_normals` blindly on an open-boundary tube (open rings frequently flip Blender's volume heuristic inside-out). Orient face normals explicitly outward against a watertight host/centroid BVH and assert mean outward alignment `> +0.85`.

### Step 1.4 — Clean target topology & contiguous `≤ 30–48`-chart UVs (`0` AI confetti)

For any asset that deforms, uses `BC5` tangent-space normals + UE5 tiled `DetailNormal` maps, or builds `LOD0–LOD3` Skeletal Meshes:

1. **Project clean quad topology `0 mm` onto the outer donor:** Never ship QEM-decimated raw AI triangle soup (`1,000+` micro-islands and non-manifold pinches). Project or retopologize a clean manifold quad mesh—with **`1–2` concentric quad boundary loops** along every opening, cuff, collar, and trim step, axial joint loops at bends, and quad flow aligned to directional 3D relief—directly onto the welded outer Meshy surface (`0.0 mm` offset) so `100%` of the donor's sculpted relief survives in grazing bare clay.
2. **Model folded cuffs, stepped trims, and lip returns _before_ UV pack & bake:** Never extrude cuff folds or rim bands _after_ baking and pin their UVs to a single texel. Construct 3D folded cuffs, collar steps, and inward split-normal lip returns (`1.5–2.5 mm` rim depth, `8–15 mm` tuck on moving rims, `2–4 cm` on static openings, starting from coincident sharp-marked outer rim vertices) with dedicated un-stretched UV strips before UV packing.
3. **Contiguous UV charts & Hard-Edge = UV-Seam Law:**
   - Unwrap into **`≤ 30–48` contiguous topological-disk UV charts per piece** (`+Z → +V` upright grain where directional weaves/brushes apply; **never `Smart UV Project`**).
   - Mark **every sharp/hard bevel edge and every material-panel border as a UV seam** so `MikkTSpace` + `BC5` compression never creates dark specular creases across bevels.
   - Pack with **`0` overlapping islands**, `8–16 px` (`2K`) margin padding, and **proportion-preserving low stretch** (never non-uniformly squashing curved 3D shells into rectangles merely to inflate UV-fill numbers, and never merging separate modular items onto one downsampled shared atlas). Run the numerical UV audit **after** joining all sub-parts and lip returns.

### Step 1.5 — Native-space (`0 mm`) direct-socket `4K → 2K/4K` Cycles `EMIT` + `MikkTSpace` bake

Bake textures **exactly once**, directly from the welded `4K` high-poly Meshy donor onto the clean target mesh **while both sit in exact `0.0 mm` native overlap** (strictly _before_ any pose unposing, body fitting, or clearance inflation, and _isolated per piece_ so overlapping parts never ray-bleed):

1. **Direct-socket `EMIT` baking for `BaseColor`, `Roughness`, and `Metallic`:** Wire each high-poly donor `Principled BSDF` input socket (`Base Color`, `Roughness`, `Metallic`) temporarily into a `ShaderNodeEmission` (`strength = 1.0`) and run Cycles `bake(type='EMIT')`. Never use `DIFFUSE` (which multiplies albedo by `1 - Metallic` and blacks out metals), never resample an already-baked low-poly `2K` map onto repacked UVs, and never wipe out Meshy's painted tonal variation with monochrome fills or low-frequency blur division (`albedo / blur_512`).
2. **`MikkTSpace` tangent-space `NORMAL` & natural-floor `AO`:** Triangulate only `>4`-gons, bake Cycles tangent-space `NORMAL` via an explicit ray-checked outward cage (`0` missed rays, matching UE5 DirectX `-Y` green polarity or setting `Flip Green Channel` at UE5 import) and self-`AO` (clamping tight-crease floors to `≥ 0.55–0.60` so folds never bake black soot), with **`16 px` `EXTEND` margin dilation** against neutral matching backgrounds so UE5 mipmaps never bleed dark or non-metallic gutters.
3. **Synchronized relief & scar healing:** Keep low-poly 3D relief `100%` unchanged after tangent-space normal baking (smoothing geometry after baking erases medium folds from _both_ mesh and normal map). Where generator contact scars are healed, heal **`BaseColor`, `NORMAL`, and `AO` together**.
4. **FBX / Interchange export:** Export with `mesh_smooth_type='FACE'`, `use_tspace=True`, distinct `Principled BSDF` placeholder colors per material slot (preventing UE5 Interchange from merging slots), `sRGB` on `BaseColor`, and `sRGB=False` (`TC_MASKS` / `TC_NORMALMAP`) on linear `ORM`, `DyeWearMask`, and `Normal` maps.

### Step 1.6 — Asset truth (Blender Cycles) vs. Renderer calibration (UE 5.8)

1. Verify `2D Target | Raw Meshy Donor | Retopo + Baked Runtime Mesh (Clay & PBR)` side-by-side in **matched neutral Blender Cycles** (`12°–16°` telephoto FOV, `0%` aspect squish) first.
2. Import into **Unreal Engine 5 (`UE 5.8`)** and place **`Blender Cycles | UE5 Lumen | UE5 Economical`** side-by-side. Resolve color, SSS translucency, specular, exposure, and FOV discrepancies **inside UE 5.8 Master Materials and `L_CharacterStudio` camera/lighting**—never mutating approved meshes or darkening/bleaching albedos to compensate for uncalibrated engine shaders, while fixing genuine engine-exposed mechanics (`BC5 + DetailNormal` UV-seam flips, LOD reduction, clip pokes, physics collisions) cleanly at their source.

> **Stopping point for static assets:** Stop here for unrigged static props, handheld weapons/tools, containers, boulders, and tree trunks. Continue to **Part 2** only if the asset rigs, skins, or deforms.

---

## Part 2 — Articulated and deforming donor transfer (wearables, armor, creatures, articulated gear)

Apply all of **Part 1**, then enforce these five rigging and fitting rules:

1. **Zero non-uniform cross-skeleton stretching:** Never non-uniformly stretch a 3D donor sculpted on one body's proportions onto a different skeleton's limb/torso ratios (which warps diagonal straps, collar heights, and armor plates). Condition `Set A`/`Set B` on—and register rigidly/uniformly to—the **exact approved target skeleton/body**.
2. **Pose-matched limb registration + exact `8`-influence Inverse-LBS roundtrip (`< 0.1 mm`):**
   - When a 3D donor stands in a relaxed pose (`~15°–30°` limbs) while the target rig's bind `REST` is a `~42°` A-pose, **rotate the target skeleton's limb joints to match the donor's medial limb axes first**.
   - Fit surfaces per topological region along **planes perpendicular to each local bone axis** (never global Euclidean Thin-Plate Spline across limb-to-trunk air gaps, and never vertical world-`X` or horizontal world-`Z` slices across angled limbs) using native 3D deformers (`SURFACE_DEFORM` / `MESH_DEFORM` carrier cages + penetrating-only `SHRINKWRAP` `OUTSIDE_SURFACE` at slim `1.5–3 mm` ease with declared `bodyCompression` active).
   - Transfer skin weights (`≤ 8` influences, matching `CustomizableObjectNumBoneInfluences=Eight` in UE5 Mutable) in that matched pose, then unpose vertices back to canonical `REST` by inverting the **exact exported Linear Blend Skinning (`LBS`) matrix** (`v_rest = (Σ w_j M_skin_j)^{-1} v_posed`, asserting `< 0.1 mm` roundtrip error—never Blender Dual-Quaternion or simplified 2-bone approximations).
3. **Pose-register articulated digits/sub-parts _before_ weight transfer or clearance:**
   - Raw Meshy gloves, gauntlets, and creature paws rarely hold their thumbs or digits at the exact rest angles of a multi-bone hand/paw skeleton. Binding by raw Euclidean proximity strands the sculpted thumb on the index-finger bone or crushes digits when curled.
   - Always pose-align the target skeleton's `thumb_01..03` opposition and `index..pinky_01..03` (or paw digit) spread into coincidence with the sculpted donor digits **first** (separating webbed inter-digit gaps cleanly where needed), transfer anatomy-partitioned weights (or per-phalanx rigid plate weights over a soft inner liner), unpose via exact Inverse-LBS, and verify on `1:1` flexed/grip renders—**never discarding a sculpted glove or gauntlet for an inflated bare-hand extrusion**.
4. **Component-isolated mechanical skinning (weight _before_ merging overlapping parts):**
   - Never transfer or smooth a single weight field across a merged multi-part mesh where pauldrons overlap sleeves/cuirasses, tassets overlap thighs, or buckles sit on cloth (which leaks limb weights onto ribs into raised-arm "bat-wings" and stretches metal hardware like rubber).
   - Weight each mechanical piece by its physical motion class before joining: `sleeved_torso` (exact `BVHTree` closest-anatomy split between arm-stripped trunk and arm-only copies + geodesic armscye blend), `sleeveless_torso` (`0.000` arm-bone leak), `legs_pair`/`boots_pair` (`L`/`R`-isolated BVHs), `gloves_30bone`, `rigid_single` (`100%` single bone or single host-triangle frame for rigid plates, buckles, clasps, and boot soles), and `rigid_bisector` (`50/50` upper/lower joint split for elbow `couters` and knee `poleyns`).
5. **Real UE5 secondary physics for drapes & hinged plates:** Drive cloaks, mantles, and long skirts via **Unreal `ChaosClothAsset`** (lightweight single-sided simulation proxy driving the thick rendered mesh, with `Used with Clothing` enabled on `MM_Cloth`), hinged rigid armor plates (`pauldrons`, `fauld/culet lames`, `tassets`) via **`Rigid Body AnimNode (RBAN)`** colliding against fullness-scaled `.phat` capsules, and small hanging straps/tails via **`AnimDynamics`**.

> **Stopping point for wearables, creatures, and rigged gear:** Stop here for modular clothing, footwear, gloves, armor, nonhuman creatures, and articulated props. Continue to **Part 3** **only** when authoring morphable canonical human bodies or heads.

---

## Part 3 — Body and head donor transfer onto UE5 canonical topology and MetaHuman rig

When transferring sculpted human bodies and heads onto Unreal Engine 5.8 (`UE 5.8.4`) MetaHuman / Manny `LOD0` containers (`MH_NeutralMale_*` / `MH_NeutralFemale_*`, `342`-bone `Body.dna`, and `875`-bone `Face_Archetype_Skeleton`), enforce five additional invariants alongside **Parts 1 & 2** and [Character anatomy](character-anatomy.md):

1. **MetaHuman is an invisible topology and rig container ONLY:**
   - Never keep stock `MH_Neutral*` or `MH_Orlando*` facial likeness or body proportions, and **never pass a sculpted head through `MetaHumanCharacter.import_from_template()`'s PCA face auto-conformer** (which projects custom faces onto MetaHuman's parametric PCA subspace, inflating craniums, hollowing cheeks, and popping eyeballs forward past the eyelids).
   - Transfer the pinned `canonicalHeadSource` (`foundation-sources.json`) directly onto the neutral `LOD0` head topology in Blender via exact shared UV/subdivision correspondence (`0.000 mm` parity on the neutral anchor, verbatim `4K` painted brows/lashes/eyes/teeth), and map solved `LOD0` body arrays onto the neutral `LOD0` body container via exact `1:1` topological graph isomorphism (`0` global dihedral/Laplacian smoothing passes; localized cuticle/crease untangling only).
2. **One measured native rest coordinate frame across all meshes, `.dna`, and `875` facial bones (`Principle 5`):**
   - Skinning, `RigLogic` facial joints, and `ABP_Body_PostProcess` RBF pose drivers rotate vertices around **bone rest pivots**. Scaling head or body vertices out of sync with armature joints desyncs `FACIAL_L/R_Eye` by centimetres (`Blink` accordion pleats, eyeballs swinging through cheeks, posed neck-collar step rings).
   - Keep `Head LOD0`, all `Body LOD0` builds/morphs, `Body.dna` (`342` bones), `Face_Archetype_Skeleton` (`875` bones), `linenBriefs`, and all wearables in **one exact native rest frame**:
     - Conform `Body.dna` (`conform_body_to_target` + `set_body_mesh(..., reposition_helper_joints=True)`) to the exact neutral `LOD0` body so primary, `*_twist_*`, and RBF helper joints match its anatomy (never dragging primary bones manually in Blender without updating `.dna` helpers).
     - **Compute** exact geometric eyeball sphere centers (`Slot 3`/`Slot 4`), palpebral rims, lip corners, jaw, and sole-to-crown height directly from the transferred `LOD0` geometry (`0` hardcoded approximate coordinates), align `FACIAL_L/R_Eye` within **`<= 0.10 mm`** and surrounding `FACIAL_*` joints within **`<= 1.0 mm`** without altering head vertices, assert **`0.000 mm / 0.000°` world rest-matrix identity** across all shared `Body`/`Head` bones (`root..head`), and verify that UE 5.8's imported head `USkeleton` retains those rest transforms (not overwritten by `Skeleton` translation retargeting).
     - Synchronize `ReferenceHeightCm` directly from the transfer receipt so runtime `stature` scaling (`TargetStatureCm / ReferenceHeightCm`) applies **strictly once** at actor/component level.
3. **Pinned UV/topological landmarks & dedicated `Stage C` midpoint donors:**
   - Pin discrete anatomical and pigment landmarks (`nipples/areolae`, `umbilicus`, `clavicles`, `sternal notch`, `iliac crests`, `patellae`, `malleoli`, `palpebral/lip corners`) to fixed canonical vertices and UVs across every build so multi-build morph targets and `4K` skin maps align `1:1` without sliding.
   - Where gravity shifts landmarks vertically by `~4–6 cm` between lean (`F000`) and heavy (`F100`) builds, pure linear interpolation ghosts double nipples and smears folds—commission dedicated `Stage C` Meshy 3D midpoint donors (`F050`) and fit them through the same landmark-pinned correspondence pipeline rather than faking midpoints with skewed blend weights, Gaussian bumps, or blurred torso textures.
4. **Single shared canonical `8`-influence weight table + posed-3D-donor Pose-Space RBF correctives & open-pose UV completion:**
   - Because live slider characters evaluate one shared skin-weight table per mesh across all `(M, F)` morph combinations, every standalone pose preview and Cycles motion board must evaluate **that exact same build-independent `8`-influence weight table + `ABP_Body_PostProcess` RBF `Pose Driver` helper joints + shipped RBF shoulder/knee/hip corrective morph targets** (`0` per-build weight overrides, `0` unshipped offline pose hacks).
   - **Posed 3D sculpt transfer for multi-plane joint RBFs & A-pose-occluded UVs (`90°` & `150°` raised arms):** Never attempt to sculpt complex posed 3D joint junctions (overlapping anterior `pectoralis` wall, concave 3D `axillary fossa` pocket, posterior `latissimus`/`teres` wall, 3-head `deltoid` sulci, gravity-hanging `triceps`) from 1D outer-silhouette curves, analytical Gaussian bumps, or multi-pass Taubin/Laplacian smoothing (which collapses concave pockets into minimal-surface "bat-wing" tents), and never replace A-pose self-occluded underarm/inner-arm `Normal`/`Cavity` maps with flat `[0.5, 0.5, 1.0]` / `0.96` (which stretches into featureless plastic when raised). Instead:
     1. Generate and cold-audit **posed 3D sculpt donors** (`Meshy`/`Tripo` multi-view 3D) from the approved orthographic `Front + Back` `90°` and `150°` reference sheets;
     2. Pose-align the unified `Body + Head` `LOD0` rig to the posed donor's limb axes, register the posed shoulder/axilla/arm/upper-torso mesh onto the 3D donor surface with pinned anatomical landmarks (`0` wide Laplacian melting), and invert the exact `8`-influence LBS matrix (`v_rest_delta = A_lbs^{-1}(P_registered_3d - P_lbs)`) to author the shipped `Pose-Space RBF` morph targets;
     3. Bake `4K` tangent-space `Normal` (transformed consistently to the rest `MikkTSpace` tangent frame), `Cavity/AO` (`≥ 0.55`), and chromaticity-matched `BaseColor` from the un-occluded posed 3D donor strictly into the A-pose-occluded axilla/medial-arm/upper-lat UV patch so raised-arm poses reveal authentic sculpted muscle relief and texture.
5. **Post-RBF pose synchronization & seam-normal continuity in UE 5.8:**
   - Weld cross-seam positions (`0.000 mm`) and vertex normals with identical `8`-influence weights across paired `headSkin` and `bodySkin` collar-border vertices, export `MikkTSpace` tangents (`recompute_normals=False`, `recompute_tangents=False`, `use_mikk_t_space=True` on Interchange import), pad Skeletal Mesh bounds for `F100` morphs, auto-generate `LOD1–LOD3` with `bRemapMorphTargets=True` and `bLockEdges=True` verified on extreme builds, and drive `Head` (`CopyPoseFromMesh` layered below facial animation) plus equipped garments (`LeaderPoseComponent` carrying full RBF/twist helpers) from `Body`'s **post-RBF** bone transforms.
