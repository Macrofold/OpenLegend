# Transferring generated 3D models (Meshy / Tripo) to Blender and Unreal Engine 5

Image-to-3D generators (`Meshy`, `Tripo`, `Hunyuan3D`) excel at reconstructing rich sculptural silhouette, organic folds, worn surface relief, and painted `4K` texture character from clean 2D orthographic views—far surpassing anything hand-carved by procedural Python math. At the same time, raw image-to-3D outputs are **high-density visual and geometric sculpt donors, never finished Unreal Engine 5 runtime assets**.

Use this layered procedure whenever converting an image-to-3D `.glb`/`.fbx` donor into a game-ready **Unreal Engine 5 (`UE 5.8`)** asset. Load **Tier 1** for every transfer, add **Tier 2** when the asset rigs or deforms (garments, armor, creatures, articulated gear), and add **Tier 3** when transferring a human body or head onto canonical topology and a MetaHuman `.dna` / `875`-bone facial skeleton.

---

## Why raw image-to-3D meshes fail if shipped or edited naively

Understanding the exact physical structure of a raw `Meshy` / `Tripo` `.glb` prevents the five recurring mistakes that ruin transfers:

| Raw image-to-3D characteristic                                               | What breaks if handled naively                                                                                                                                             | Studio-grade transfer rule                                                                                                                                                |
| ---------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`1,000+` fragmented UV islands + imported custom split normals**           | Blind `Decimate` + glTF custom normals flip `MikkTSpace` tangents across every island border, creating a faceted triangle checkerboard under UE5's `BC5` + `DetailNormal`. | Clear custom split normals, build/project `≤ 30–48` contiguous topological UV charts with hard bevels = UV seams, and bake once from the welded `4K` donor.               |
| **`10–16 mm` thick double-walled "foam" shells on open garments/containers** | Keeping or radially inflating both walls creates bulky barrel clothing, bell cuffs, and internal self-collisions.                                                          | Extract **only the hole-free outer surface** (`0` interior cavity walls) and project thin (`1.5–2.5 mm` lip-returned) clean quad topology `0 mm` onto that outer surface. |
| **Baked lighting / specular hotspots or `Metallic > 0` surfaces**            | Harsh 2D reference lighting bakes permanent highlights into `BaseColor`; Cycles `DIFFUSE` baking evaluates `BaseColor × (1 - Metallic)`, turning steel pitch-black.        | Condition `Set B` views under flat diffuse softbox light (preserving full painted grain) and bake `BaseColor`/`Roughness`/`Metallic` via direct-socket Cycles **`EMIT`**. |
| **Porous pinholes on chainmail/filigree & narrow inter-digit/limb gaps**     | Running `Voxel Remesh` across primary steel plates or garments melts crisp bevels/buckles flat and fuses sleeves to ribcages into permanent webbing.                       | Keep `Voxel Remesh` off primary sculpted plates and cloth; use clean quad retopo/templates, and exclude webbed inter-digit triangles from surface snapping.               |
| **`+15%–22%` AI head/part scale drift & un-posed rest thumb/limb angles**    | Raw donor scale bloats skulls (`"pumpkin-head"`), desyncs facial bone pivots, or binds sculpted thumbs onto index-finger bones.                                            | Normalize rigid landmark scale (`1.000×` cranial lock on heads) and pose-align the target skeleton's limbs/digits to the donor **before** fitting or weight transfer.     |

---

## Tier 1 — Universal Meshy-to-UE5 transfer (all 3D assets: props, weapons, foliage, creatures, bodies, wearables)

### Step 1.1 — Feed image-to-3D clean, ruler-aligned diffuse views (`Set B`)

1. **Flat diffuse softbox illumination with full surface expressiveness:** Image-to-3D treats bright highlights as white paint and deep cast shadows as black paint or cavities. Generate isolated `Front`, `Back`, `Left`, and `Right` views on flat neutral light-grey under even overcast/softbox lighting (`0` mirror hotspots, `0` harsh cast shadows, `0` rim glow) **while preserving 100% of the approved design's fine weave, grain, tonal variation, and roughness contrast**.
2. **Near-orthographic framing & horizontal ruler verification:** Use a long-telephoto / near-orthographic projection at mid-height with consistent ground contact and full bounds visible. Before spending 3D credits, stitch all four views onto a horizontal alignment ruler sheet (`garment-tool.py views-sheet`) and verify against `Set A` / concept art that collars, shoulders, waists, cuffs, hilts, and hems align to the same pixel rows and zero hallucinated belts/ornaments appeared. When a bilaterally symmetric object's generated left and right profiles stagger slightly in perspective, mirror the cleaner side view.
3. **Single-piece generation for symmetric pairs (`2×` resolution, `0` fused pairs):** For paired items (left/right boots, gauntlets, gloves, pauldrons, sconces), depict **one single left item** across all four views (with open, separated fingers on gloves/gauntlets), generate and bake that single piece at full `2K–4K` UV resolution, and mirror-pair in Blender afterward with reversed face winding.
4. **High-resolution donor settings:** Request `30,000–50,000` quads (`60,000–100,000+` tris) or Direct Meshy Ultra geometry + `4K` PBR maps (`--remove-lighting` / `--enable_pbr true`). Save the raw `.glb`, `4K` textures, and `meshy-task.json` unchanged and archive them immediately.

### Step 1.2 — Cold raw-donor audit in Blender Cycles (before any retopo or fitting)

Never write fitting or cleanup code around an uninspected `.glb`:

1. Import the raw `.glb` into Blender `5.2+`, bake its world transform into vertices at identity scale/meters, clear custom split normals (`bpy.ops.mesh.customdata_custom_splitnormals_clear()`), and run a **UV-preserving tight vertex weld (`0.1 mm`)** with smooth shading (`use_smooth = True`) so raw triangle-soup faceting does not masquerade as surface detail.
2. Render the **unmodified raw donor** in matched Blender Cycles (`Front`, **true `90°` `Side`**, `Back`, `3/4`, raking bare `Clay` + `PBR`) directly beside the `Set A` / `Set B` 2D targets.
3. **Gate decision on the raw donor:**
   - Check bare clay cold: do key forms, folds, bevels, buckles, and facial/anatomical landmarks exist as **real 3D relief**, or only as flat 2D paint on a smooth tube? Did the generator fuse limbs, invent geometry, or banana-bend a straight weapon shaft?
   - If the donor itself missed primary proportions or fused critical parts beyond clean local separation, fix the contradicting `Set B` view or regenerate/select a clean candidate now—do not spend hours writing Python surgery to rescue a broken donor.
   - For rigid manufactured axes that must be mathematically straight or axisymmetric (sword blades, spear shafts, bow risers, turned columns, wheel rims), replace or true only the warped shaft/blade axis with clean hard-surface modeling while transferring sculpted guards, pommels, bindings, or carvings from the donor.

### Step 1.3 — Solid manifold cleanup vs. hole-free outer-shell extraction

Choose by physical object type:

- **Closed solid objects (rocks, tree trunks, masonry, closed crates, solid weapons, full-body anatomy):**
  - Keep a closed watertight manifold shell. For **Nanite-enabled static props and architecture** in UE5 (`--profile prop --nanite`), clean loose debris, true pivots/ground contact (`min Z = 0`), unwrap clean contiguous `≤ 30–48`-chart UVs (or preserve clean non-confetti UVs where tiled Detail Normals are not tangent-sensitive), and bake `4K → 2K` maps without unnecessary low-poly silhouette loss.
- **Open hollow / thin-walled shells (`1–3 mm` garments, vests, sleeves, trousers, boots, open helmets, open containers):**
  - Image-to-3D inflates thin walls into `10–16 mm` hollow double-walled tubes. Delete **only the interior-cavity wall** (plus any fused stand-in mannequin neck/cap trimmed cleanly along the opening seam) using paired-wall ray visibility and outward normal agreement against a watertight reference BVH.
  - **Restore small crease islands:** Deep elbow, armpit, or buckle folds occasionally fail a naive radial dot-product test—restore small connected exterior pockets so outer extraction leaves **`0` interior holes**.
  - **Open-tube normal law:** Never call `bmesh.ops.recalc_face_normals` blindly on an open-hem or open-neck tube (open boundary rings frequently flip Blender's volume heuristic inside-out, silently inverting clearance checks). Orient face normals explicitly outward against a watertight host/centroid BVH and assert mean outward alignment `> +0.85`.

### Step 1.4 — Clean target topology & contiguous `≤ 30–48`-chart UVs (`0` AI confetti)

For any asset that deforms, uses `BC5` tangent-space normals + UE5 tiled `DetailNormal` maps, or builds `LOD0–LOD3` Skeletal Meshes:

1. **Project clean quad topology `0 mm` onto the outer donor:** Never ship QEM-decimated raw AI triangle soup (`1,000+` micro-islands and non-manifold pinches). Project or retopologize a clean manifold quad mesh—with **`1–2` concentric quad boundary loops** along every opening, cuff, collar, and trim step, axial joint loops at bends, and quad flow aligned to directional 3D relief (such as `45°` loops for diamond quilting or hard support bevels along armor plates)—directly onto the welded outer Meshy surface (`0.0 mm` offset) so `100%` of the donor's sculpted folds, silhouette cut, and relief survive in grazing bare clay.
2. **Model folded cuffs, stepped trims, and lip returns _before_ UV pack & bake:** Never extrude cuff folds or rim bands _after_ baking and pin their UVs to a single texel. Construct 3D folded cuffs, collar steps, and inward split-normal lip returns (`1.5–2.5 mm` rim depth, `8–15 mm` tuck on moving cuffs/hems, `2–4 cm` on static openings, starting from coincident sharp-marked outer rim vertices) with proper un-stretched UV strips so every visible turn receives crisp full-resolution texels.
3. **Contiguous UV charts & Hard-Edge = UV-Seam Law:**
   - Unwrap into **`≤ 30–48` contiguous topological-disk UV charts per piece** (`+Z → +V` upright grain where directional weaves/brushes apply; **never `Smart UV Project`**).
   - Mark **every sharp/hard bevel edge and every material-panel border as a UV seam** so `MikkTSpace` + `BC5` compression never creates dark specular creases across smooth or metallic bevels.
   - Pack with **`0` overlapping islands**, `8–16 px` (`2K`) margin padding, and **proportion-preserving low stretch** (never non-uniformly squashing curved 3D shells into rectangles merely to inflate a UV-fill percentage, and never merging separate modular items onto one downsampled shared atlas). Run the numerical UV audit **after** joining all hardware, liners, and lip returns.

### Step 1.5 — Native-space (`0 mm`) direct-socket `4K → 2K/4K` Cycles `EMIT` + `MikkTSpace` bake

Bake textures **exactly once**, directly from the welded `4K` high-poly Meshy donor onto the clean target mesh **while both sit in exact `0.0 mm` native overlap** (strictly _before_ any pose unposing, body fitting, or clearance inflation, and _isolated per piece_ so overlapping layers never ray-bleed):

1. **Direct-socket `EMIT` baking for `BaseColor`, `Roughness`, and `Metallic`:** Wire each high-poly donor `Principled BSDF` input socket (`Base Color`, `Roughness`, `Metallic`) temporarily into a `ShaderNodeEmission` (`strength = 1.0`) and run Cycles `bake(type='EMIT')`. Never use `DIFFUSE` (which multiplies albedo by `1 - Metallic` and blacks out metals), never resample an already-baked low-poly `2K` map onto repacked UVs, and never wipe out Meshy's painted tonal variation with monochrome color fills or low-frequency blur division (`albedo / blur_512`).
2. **`MikkTSpace` tangent-space `NORMAL` & natural-floor `AO`:** Triangulate only `>4`-gons, bake Cycles tangent-space `NORMAL` via an explicit ray-checked outward cage (`0` missed rays, matching UE5 DirectX `-Y` green polarity or setting `Flip Green Channel` at UE5 import) and self-`AO` (clamping tight-crease floors to `≥ 0.55–0.60` so folds never bake black soot), with **`16 px` `EXTEND` margin dilation** against neutral matching backgrounds so UE5 mipmaps never bleed black or non-metallic gutters.
3. **Synchronized relief & scar healing:** Keep low-poly 3D fold geometry `100%` unchanged after tangent-space normal baking (smoothing geometry after baking erases medium folds from _both_ mesh and normal map, and box-blurring normal maps destroys stitch crispness). Where generator limb-contact scars or pressed webs are healed, heal **`BaseColor`, `NORMAL`, and `AO` together**.
4. **FBX / Interchange export:** Export with `mesh_smooth_type='FACE'`, `use_tspace=True`, distinct `Principled BSDF` placeholder colors per material slot (preventing UE5 Interchange from merging slots), `sRGB` on `BaseColor`, and `sRGB=False` (`TC_MASKS` / `TC_NORMALMAP`) on linear `ORM`, `DyeWearMask`, and `Normal` maps.

### Step 1.6 — Asset truth (Blender Cycles) vs. Renderer calibration (UE 5.8)

1. Verify `2D Target | Raw Meshy Donor | Retopo + Baked Runtime Mesh (Clay & PBR)` side-by-side in **matched neutral Blender Cycles** (`12°–16°` telephoto FOV, `0%` aspect squish) first.
2. Import into **Unreal Engine 5 (`UE 5.8`)** and place **`Blender Cycles | UE5 Lumen | UE5 Economical`** side-by-side. Resolve color, SSS translucency, specular, shadow bias, exposure, and FOV discrepancies **inside UE 5.8 Master Materials and `L_CharacterStudio` camera/lighting**—never mutating approved meshes or darkening eye/skin/steel albedos to compensate for uncalibrated engine shaders. If UE 5.8 exposes a genuine engine-mechanic asset fault (`BC5 + DetailNormal` UV-tangent flip, LOD reduction tear, Mutable clip poke, or cloth/RBAN collision), fix that exact UV seam, clip proxy, LOD setting, or collider at its source and re-verify Cycles parity.

---

## Tier 2 — Rigged & deforming Meshy transfers (wearables, armor, creatures, articulated gear)

Apply all of **Tier 1**, then enforce these five rigging and fitting rules:

1. **Zero non-uniform cross-skeleton stretching:** Never non-uniformly stretch a 3D donor sculpted on one body's proportions onto a different skeleton's limb/torso ratios (which warps diagonal chest/back X-straps, collar heights, and armor plates). Condition `Set A`/`Set B` on—and register rigidly/uniformly to—the **exact approved target body**.
2. **Pose-matched limb registration + exact `8`-influence Inverse-LBS roundtrip (`< 0.1 mm`):**
   - When a 3D donor stands in a relaxed pose (`~15°–30°` arms) while the canonical rig's bind `REST` is a `~42°` A-pose, **rotate the target skeleton's limb joints to match the donor's medial limb axes first**.
   - Fit surfaces per topological region along **planes perpendicular to each local bone axis** (never global Euclidean Thin-Plate Spline across sleeve-to-hip air gaps, and never vertical world-`X` or horizontal world-`Z` slices across angled arms) using native 3D deformers (`SURFACE_DEFORM` / `MESH_DEFORM` carrier cages + penetrating-only `SHRINKWRAP` `OUTSIDE_SURFACE` at slim `1.5–3 mm` ease with declared `bodyCompression` active).
   - Transfer skin weights (`≤ 8` influences, matching `CustomizableObjectNumBoneInfluences=Eight` in UE5 Mutable) in that matched pose, then unpose vertices back to canonical `REST` by inverting the **exact exported Linear Blend Skinning (`LBS`) matrix** (`v_rest = (Σ w_j M_skin_j)^{-1} v_posed`, asserting `< 0.1 mm` roundtrip error—never Blender Dual-Quaternion or simplified 2-bone approximations).
3. **Pose-register articulated digits/sub-parts _before_ weight transfer or clearance:**
   - Raw Meshy gloves, gauntlets, and creature paws rarely hold their thumbs or digits at the exact rest angles of a 30-bone hand skeleton. Binding by raw Euclidean proximity strands the sculpted thumb on the index-finger bone or crushes fingers when curled.
   - Always pose-align the target skeleton's `thumb_01..03` opposition and `index..pinky_01..03` spread into coincidence with the sculpted donor digits **first** (separating webbed inter-finger gaps cleanly where needed), transfer anatomy-partitioned 30-bone weights (or per-phalanx rigid plate weights over a soft inner liner), unpose via exact Inverse-LBS, and verify on `1:1` `FistClench30` and `WeaponGrip30` renders—**never discarding a sculpted glove or gauntlet for an inflated bare-hand extrusion**.
4. **Component-isolated mechanical skinning (weight _before_ merging overlapping parts):**
   - Never transfer or smooth a single weight field across a merged multi-part mesh where pauldrons overlap sleeves/cuirasses, tassets overlap thighs, or buckles sit on cloth (which leaks arm weights onto ribs into raised-arm "bat-wings" and stretches metal hardware like rubber).
   - Weight each mechanical piece by its physical motion class before joining: `sleeved_torso` (exact `BVHTree` closest-anatomy split between arm-stripped trunk and arm-only copies + geodesic armscye blend), `sleeveless_torso` (`0.000` arm-bone leak), `legs_pair`/`boots_pair` (`L`/`R`-isolated BVHs), `gloves_30bone`, `rigid_single` (`100%` single bone or single host-triangle frame for breastplates, greaves, buckles, clasps, and boot soles), and `rigid_bisector` (`50/50` upper/lower joint split for elbow `couters` and knee `poleyns`).
5. **Real UE5 secondary physics for drapes & hinged plates:** Drive cloaks, mantles, and long skirts via **Unreal `ChaosClothAsset`** (lightweight single-sided simulation proxy driving the thick rendered mesh, with `Used with Clothing` enabled on `MM_Cloth`), hinged rigid armor plates (`pauldrons`, `fauld/culet lames`, `tassets`) via **`Rigid Body AnimNode (RBAN)`** colliding against fullness-scaled `.phat` capsules, and small hanging straps/belt tails via **`AnimDynamics`**.

---

## Tier 3 — Body and head donor transfer onto UE5 canonical topology and MetaHuman rig

When transferring sculpted human bodies and heads onto Unreal Engine 5.8 (`UE 5.8.4`) MetaHuman / Manny `LOD0` containers (`MH_NeutralMale_*` / `MH_NeutralFemale_*`, `342`-bone `Body.dna`, and `875`-bone `Face_Archetype_Skeleton`), enforce five additional invariants alongside **Tiers 1 & 2** and [Character anatomy](character-anatomy.md):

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
4. **Single shared canonical `8`-influence weight table + shipped Pose-Space RBF correctives:**
   - Because live slider characters evaluate one shared skin-weight table per mesh across all `(M, F)` morph combinations, every standalone pose preview and Cycles motion board must evaluate **that exact same build-independent `8`-influence weight table + `ABP_Body_PostProcess` RBF `Pose Driver` helper joints + shipped RBF shoulder/knee corrective morph targets** (`0` per-build weight overrides, `0` unshipped offline pose hacks).
5. **Post-RBF pose synchronization & seam-normal continuity in UE 5.8:**
   - Weld cross-seam positions (`0.000 mm`) and vertex normals with identical `8`-influence weights across paired `headSkin` and `bodySkin` collar-border vertices, export `MikkTSpace` tangents (`recompute_normals=False`, `recompute_tangents=False`, `use_mikk_t_space=True` on Interchange import), pad Skeletal Mesh bounds for `F100` morphs, auto-generate `LOD1–LOD3` with `bRemapMorphTargets=True` and `bLockEdges=True` verified on extreme builds, and drive `Head` (`CopyPoseFromMesh` layered below facial animation) plus equipped garments (`LeaderPoseComponent` carrying full RBF/twist helpers) from `Body`'s **post-RBF** bone transforms.
