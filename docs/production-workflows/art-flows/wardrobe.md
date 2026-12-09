# Modular wardrobe: clothing, footwear, cloaks, gloves, armor, and accessories

This page is a **Level-3 subject branch** under [3D models (Level 2)](3d-models.md) and the [universal art workflow (Level 1)](README.md)—a **peer sibling** of Human Bodies, Props, Environments, and Creatures (see [How to read the art workflow docs](reading-guide.md)). Every 3D wearable item in OpenLegend—shirts, tunics, trousers, vests, coats, cloaks, boots, gloves, gauntlets, headwear, leather/plate armor, and worn accessories—follows this procedure, the [family authoring contract](../../projects/people-from-parts-authoring-contract.md#external-family-package) in [`scripts/art/people.py`](../../../scripts/art/people.py), **Parts 1 & 2** of [Meshy-to-UE5 transfer](meshy-to-ue5-transfer.md), and [`scripts/art/garment-fit.py`](../../../scripts/art/garment-fit.py) targeting **Unreal Engine 5 (`UE 5.8`)**.

**How to read this guide selectively (skip unrelated docs and classes):**

- **Do NOT load human-body authoring docs** (`character-anatomy.md`, `people.md`, `body-reference-family.md`, or `Meshy-to-UE5 Part 3`) when creating or refitting wearables. Clothing consumes an already-approved host body strictly through the self-contained **Host body consumer interface** box below.
- **Inside this page**, read the shared rules (**Host body consumer interface**, **Core architectural rules**, **§1–§2**, and **§4–§7**) plus **only the subsection(s) in `§3` (`§3.1–§3.6`) matching the item(s) you are building**.

---

## Host body consumer interface (everything wardrobe needs from the character foundation)

Wearable authoring treats the character body as an **immutable, pre-approved external socket**:

1. **Pinned manifest & hard `Gate 1` sign-off prerequisite (overrides `1:00–8:00 AM` quiet hours):** Resolve `activeBodyFamily` strictly from [`foundation-sources.json`](../../../scripts/art/person_transfer/foundation-sources.json) via `garment-fit.py validate-body` / `people.validate_body_family()` and `runtime_env.assert_not_forbidden_source()`. **Zero** wardrobe authoring or fitting may start until **all 9 whole-person `(M, F)` `LOD0` builds and the canonical head** have explicit Human Developer sign-off in matched Blender Cycles (`Gate 1`). Never edit body meshes, head meshes, or `.dna` rigs from a wardrobe task.
2. **Welded neutral collider surface:** Import the approved neutral `LOD0` `bodySkin` and `headSkin` in their shared native rest frame (`bake_anim=False`, clearing any auto-assigned action; runtime `stature` applies once at actor level) and **weld their collar-border vertices** before building upper-body dress-form colliders or transferring collar weights (omitting `headSkin` truncates collars below the clavicles). Keep `linenBriefs` equipped in neutral/review renders whenever trousers are unequipped.
3. **Shared `USkeleton` & post-RBF follower contract:** Export every wearable against the canonical `342`-bone `Body` `USkeleton` (`≤ 8` bone influences/vertex, `CustomizableObjectNumBoneInfluences=Eight` in UE5 Mutable) and drive runtime pose via `LeaderPoseComponent` / `CopyPoseFromMesh` reading `Body`'s **post-RBF** bone transforms (including `*_twist_*`, 30 finger bones, and `ABP_Body_PostProcess` RBF helpers).
4. **Six declarative compression & tuck hooks:** Garments request inward soft-tissue/hair tuck purely through the 6 named `bodyCompression` morph keys in [`§5`](#5-garment-driven-body-compression-morphs) and hide deeply covered skin purely through face-region IDs / watertight solid Mutable `Clip Mesh With Mesh` proxies in [`§6`](#6-hidden-body-and-inner-layer-masks-hiddenregions--mutable-clip-mesh--strict-4-step-order).

---

## Core architectural rules (zero hand-carved Python garments)

1. **Transfer from verified 3D Meshy sculpts, then refine—never hand-carve garments, folds, cuffs, or textures in Python:**
   - **Primary geometry & texture authority:** Generate clean per-piece **Meshy Multi-Image-to-3D + `4K` PBR donors** from isolated, flat-lit `Set B` views (or audit existing paid `donors/*/model.glb` files on disk **cold in Blender Cycles first**), extract the hole-free outer surface, project/retopologize clean animation-ready quad topology (`0 mm` native overlap), bake `4K → 2K` maps once via direct-socket Cycles `EMIT` + `MikkTSpace`, and **refine only fit (`1.5–3 mm` slim ease), rim thickness/lip returns, anchored hardware seating, multi-build morphs, `8`-influence skinning, and real cloth/rigid physics**.
   - **What archetype quad templates (`ue5_wardrobe_templates.py`) are—and are NOT:** Archetype templates supply **clean quad deformation topology, proven armscye loops, and metric UV panel layouts to project onto a 3D donor sculpt** (or to drape under genuine cloth-simulation physics). They are **never** standalone procedural meshes to inflate into balloons, clamp with coordinate `x_cap`/`y_cap` math, extrude into `1`-pixel UV cuffs, or paint with `numpy` pixel-row darkening. Validate every helper with [`scripts/art/check-garment-scripts.py`](../../../scripts/art/check-garment-scripts.py).
2. **Pinned donor manifest & SHA-256 provenance:**
   - Pin every piece's `Set A` views, `Set B` views, and `authoritativeHighPolyDonors3D` paths + SHA-256 digests in [`wardrobe-sources.json`](../../../scripts/art/wardrobe-sources.json) and record every consumed file in `receipt.json`. Where an older `Set A` concept sheet was rendered over a retired mannequin, `Set A` governs **only** garment design while head/body anatomy comes strictly from `activeBodyFamily`.
3. **Inspect and adapt maintained scripts; run stage-cached gates:**
   - Reuse and adapt [`garment-fit.py`](../../../scripts/art/garment-fit.py), [`armor_prep.py`](../../../scripts/art/armor_prep.py), [`armor_align.py`](../../../scripts/art/armor_align.py), [`armor_rig.py`](../../../scripts/art/armor_rig.py), and [`people.py`](../../../scripts/art/people.py), keeping top-of-file invariant headers and inline "why" comments current. Keep all binaries/textures/boards outside Git ([asset workflow](../../asset-workflow.md)) and cache `Gate 1` native bakes so `Gate 2`/`Gate 3` fit or weight tweaks reuse clean `2K` maps without rebaking.

---

## 1. Tailor once per body family and plan Unreal Engine 5 budgets

- **Single neutral fit → automatic 9-build adaptation (`0` cross-skeleton non-uniform stretching):**
  - Fit each wearable **once** onto the Gate-1-approved welded neutral `LOD0` body (`SK_HumanMale_Body_LOD0.fbx` or feminine equivalent) in its native rest frame.
  - Never non-uniformly stretch a donor across mismatched skeleton proportions (`align_torso_sleeves` warping diagonal X-straps). Pose-match limb joints to the donor first, fit per topological region in local bone-perpendicular cross-sections, and unpose via exact `8`-influence Inverse-LBS (`< 0.1 mm` roundtrip; [Meshy-to-UE5 Part 2](meshy-to-ue5-transfer.md#part-2--articulated-and-deforming-donor-transfer-wearables-armor-creatures-articulated-gear)).
  - Declare explicit topology-shared `variants` (`untucked` vs. `tucked_in_boots`, `tucked_under_bracers`, `over_plate`) where one garment spans distinct layered shapes.
- **Unreal Engine 5 hero wearable budgets ([A3D04–A3D06](../../limits/3d-pixel-art.md#a3d04--mesh-complexity)):**
  - **Geometry (`LOD0`):** `6,000–15,000` triangles per modular wearable slot (including real 3D collars, folded cuffs, stepped bindings, lip returns, open-bore eyelets, laces, straps, and buckles), or `30,000–65,000` triangles across a multi-slot articulated hero armor suit split into `≤ 15,000`-triangle modular sub-pieces (`helm`, `cuirass+pauldrons`, `vambraces+gauntlets`, `fauld+tassets`, `greaves+sabatons`), within an `80,000–120,000`-triangle assembled hero `LOD0`. Auto-generate `LOD1–LOD3` (`~40k`/`~18k`/`~6k`) in Unreal with `bRemapMorphTargets=True` and `bLockEdges=True`.
  - **Multi-material & UE 5.8 Substrate / Master Materials (`≤ 16` slots assembled):** Assign distinct physical surfaces to dedicated Material Slots (with distinct placeholder `Principled BSDF` base colors on FBX export so Interchange never merges slots) or clean `16 px`-dilated `2048²` **RGB Material / Wear / Dye / Wetness Masks** routed to shared Master Materials:
    - `MM_Cloth` (**Cloth / Fuzz**, **Used with Clothing** enabled);
    - `MM_Leather` (single-lobe natural satin roughness, `0` plastic clear-coat);
    - `MM_Metal` (**`Anisotropy = 0.0` default**; directional anisotropy only on brush-aligned UVs);
    - `MM_Chainmail` (**Opacity-Masked / POM** + anisotropic 4-in-1 ring normals + **Used with Clothing**).
      Pair `2048×2048` donor-baked macro maps (`BC7` `BaseColor` & `ORM`, `BC5` `MikkTSpace` DirectX `-Y` `Normal`) with per-material `Set B` macro **tiling Detail Normals & Detail Roughness**.
  - **Deformation, Mutable, and physics:** Configure `CustomizableObjectNumBoneInfluences=Eight` in `Config/DefaultMutable.ini` and enable `bEnableRealTimeMorphTargets=True`, `bEnable16BitBoneWeights=True`, and `bEnablePhysicsAssetMerge=True` on Mutable `Customizable Object`s (evaluating `Clip Mesh With Mesh` in neutral bind space after upstream body/`bodyCompression` morphs). Drive cloaks/skirts with **`ChaosClothAsset`**, hinged armor plates (`pauldrons`, `fauld/culet lames`, `tassets`) with **`RBAN`** against fullness-scaled `.phat` capsules, and hanging belt tails/straps with **`AnimDynamics`**.

---

## 2. Generate two ordered reference sets per wearable

Follow [visual-source authority](README.md#keep-the-visual-source-authoritative) and [clean-view hygiene](3d-models.md#step-3--make-clean-reference-views):

1. **Set A — On-body dressed ground truth (`4` views for the full outfit + `4` per individual piece):**
   - Condition directly on `12°–16°` telephoto orthographic renders of the **Gate-1-approved neutral `LOD0` body** wearing close-fitting [baseline coverage](../../worlds/base/people-appearance.md#baseline-coverage) in a clear standing pose (`~15°–20°` relaxed arms or canonical `~40°` A-pose; record the exact arm angle per outfit so `Gate 2` comparisons match `Set A` `1:1`).
   - Lock concrete tailoring and hardware details in the prompt: silhouette taper and slim `1.5–3 mm` ease; gravity folds at elbows, waist, knees, and boot tops; collar seating, placket gap width, V-slit depth, and mitered side vents; sleeveless armhole U-curve medial to the acromion (`|X| ≤ acromion_X`); and **complete fastener routing** (exact eyelet/buckle/clasp counts, front + rear strap anchors, keeper loops, and how clasps physically join overlapping panels).
   - Lock the **full assembled outfit Set A first** so layering, hem lengths, collar stacking, and palette agree before generating per-piece Set A views. Never send on-body Set A images into image-to-3D.
2. **Set B — Isolated construction views & macro material swatch (`5` images per piece):**
   - Condition **only** the primary isolated Set B anchor view on Set A (cropping tightly to one piece), then condition the remaining views (`Front`, `Back`, `Left`, `Right`) and `1` top-down edge-to-edge **`Macro` material swatch** strictly on that isolated Set B anchor (avoiding safety refusals and framing drift).
   - Use **even, diffuse overcast/softbox light** (`0` specular hotspots, `0` cast shadows) on neutral grey **while preserving `100%` of Set A's fine weave, leather patina, stitching, and tonal richness**. Show sleeved tops with arms clear of the trunk, footwear as **one single left boot**, gloves/gauntlets as **one single open left hand with spread fingers**, and cloaks in **natural arms-down gravity hang** (never tented over A-pose arms). Keep unobstructed pure-interior swatch regions in `Macro` for seamless toroidal Detail Normal extraction.
   - Verify all 4 views on a horizontal alignment ruler sheet (`garment-tool.py views-sheet`) and audit `Set B` directly against `Set A` before spending Meshy credits.

---

## 3. Build thin, tailored runtime geometry by wearable class

Execute **Parts 1 & 2 of [Meshy-to-UE5 transfer](meshy-to-ue5-transfer.md)** across every wearable piece:

1. **Audit or generate the per-piece `4K` Meshy 3D donor (`donors/<piece>/model.glb`) cold in Blender Cycles** against `Set A` and `Set B` first. Pin every donor's path and SHA-256 in `wardrobe-sources.json` (`authoritativeHighPolyDonors3D`).
2. **Extract the hole-free outer shell** (`0` `10–16 mm` interior foam walls, explicit outward BVH normal orientation `> +0.85`, `0` blind `recalc_face_normals` on open tubes).
3. **Project/retopologize clean manifold quad topology (`0 mm` native donor overlap)** with `1–2` concentric opening/trim quad loops, pre-modeled 3D cuffs/bindings/lip returns, and `≤ 30–48` contiguous UV charts (hard bevels = UV seams, `0` overlaps, `16 px` margin dilation).
4. **Bake `BaseColor`/`Roughness`/`Metallic` (`EMIT`), `MikkTSpace` `NORMAL`, and `AO` (`≥ 0.55–0.60` floor) once in native `0 mm` overlap space** directly from the welded `4K` Meshy donor—preserving `100%` of sculpted folds and expressive surface variation—before pose/fit registration.
5. **Enforce slim surface-first fitting (`1.5–3 mm` ease, `0` radial ballooning):** Activate declared [`bodyCompression`](#5-garment-driven-body-compression-morphs) on the neutral body first → fit the unified base garment shell (`1.5–3 mm` ease; **never** `+10–30 mm` pre-clipping inflation, and **never** pushing radial clearance grids across raised diagonal straps/baldrics) → keep 3D trims, straps, and rigid fasteners seated flush (`+1.5–2.5 mm`) in their host triangle frames with lockstep `1:1` split-normal inward lip returns (`delta_lip = delta_rim`).

_Read **only** the class subsection(s) (`§3.1–§3.6`) below matching the item(s) you are building:_

### 3.1 Soft and tailored woven cloth (`shirts`, `tunics`, `trousers`, `doublets`)

- **Real sculpted folds & tailored hems (`0` smooth stove-pipe tubes or coordinate-clamped skirts):** Transfer the Meshy donor's natural collar band/keyhole placket, shoulder seam drop, elbow/forearm compression folds, cuff gathers, lumbar waist gathers, tunic skirt hang with crisp mitered side vents, seat/crotch tailoring, knee articulation folds, and bloused boot-top ankle pleats onto clean quad topology (supplemented only where helpful by a gentle gravity cloth settle over a watertight body collider—never wiping folds out with `20–36` passes of XY vertex smoothing, and never clamping hems with `x_cap`/`y_cap` math boxes). Keep slim `1.5–3 mm` ease throughout.
- **Rich multi-scale fabric maps (`0` simplistic tiled blocks or NumPy pixel lines):** Bake full `2K` macro weave, panel seam shading, top-stitching, and fold AO directly from the `4K` Meshy donor so trousers and tunics carry natural tonal depth and real 3D panel construction, layered with `Set B` toroidal macro `DetailNormal` in `MM_Cloth`. Never replace donor maps with a tiny mirror-flipped swatch tiled uniformly across leg tubes, and never fake panel seams by darkening `4 px` pixel rows in `numpy`.
- **Anatomy-isolated leg & trunk colliders:** Fit paired trousers against **strict per-leg (`L`/`R`-isolated) BVHs** so inner thighs never cross-snap across the midline, and query an **arm-stripped trunk BVH** for waistbands and tunic skirts so lowered A-pose wrists never push hems outward.

### 3.2 Structured vests, jerkins, and multi-layer outerwear (`quilted vests`, `leather jerkins`, `coats`)

- **Tailored waist fit & zero armhole bleed (`0` balloon vests):**
  - Drape or fit sleeveless outerwear strictly over a **watertight, outward-oriented armless dress form** built from the settled inner tunic/body (torso + smooth bounded deltoid cap, arm/neck/leg openings capped)—never over a full-armed tunic (which flares armholes onto biceps and bleeds vest geometry into the arms) and never stacking `+6–15 mm` radial cushions on top of an inflated inner shirt.
  - Activate `compress_chest_corset` and `compress_waist_belt` so the vest tapers cleanly into the natural waist matching `Set A`.
  - Keep sleeveless shoulder straps **strictly medial to the acromion crease (`|X| ≤ acromion_X`)** curving through a smooth rounded U-bottom below the axilla across the full front-to-back glenohumeral depth (`0.000` arm-bone weight leak).
- **Clean 3D border bindings, collar bands & trim geometry (`0` jagged UV-cutoff color thresholding):**
  - Align quad edge flow to directional relief (`45°` quad loops for diamond quilting so pillows hold sharp 3D volume in bare clay) and model raised border bindings, armhole piping, collar bands, bottom hem trims, and front plackets as **continuous stepped 3D quad strips (`+1.5–3 mm` physical relief)** assigned to their own clean leather Material Slot (`MM_Leather`) or clean UV-island `DyeWearMask` (`16 px` dilation)—never recoloring ragged cloth rows via RGB or `V > 0.75` pixel thresholds across quilted wool, and never running 3D Laplacian smoothing on convex open boundary loops (which shrinks bindings inward beneath the wool).
- **Physically connected straps, buckles, eyelets, and laces (`0` random floating buckles):**
  - Every buckle, clasp, keeper loop, and grommet must be **visibly anchored to a continuous physical strap, belt, cinch tab, or placket band** seated flush (`+1.5–2.5 mm`) on the garment surface with both front and rear strap terminations modeled cleanly—never spawn disconnected metal buckle boxes floating on a side panel, and never arch side hardware outward into empty air to force visibility past an arm in `Front` view.

### 3.3 Cloaks, capes, hoods, and long drapes (`ChaosCloth` + real fabric material & physics)

- **Organic draped silhouette & undulating bottom hem (`0` geometric cones or ruler-straight bottom lines):**
  - Transfer from the arms-down `Set B` Meshy 3D cloak donor (`donors/g05-meshy` or equivalent) and/or a full multi-second un-damped cloth simulation so vertical drape flutes, lowered hood cowl folds, front chest fall, and the **bottom hem's natural wavy fabric undulation** exist in the actual 3D geometry (`Clay` and `PBR`)—never build a cloak from a flat mathematical trapezoid/cone whose bottom edge is a dead-straight horizontal line, and never follow cloth simulation with multi-pass `SMOOTH` modifiers that erase fabric folds.
- **Flush gravity shoulder contact (`0` floating shoulder pads or rigid upper-cape boards):**
  - Seat the upper cloak flush (`1.5–3 mm` contact ease) directly onto the shoulders, clavicles, and upper back—**never** push cloak shoulders `+15–20 mm` upward in `+Z`, never tent over `42°` A-pose arms, and **never** pin the upper `35%` of the cloak at `MaxDistance = 0` (which turns the upper cape into a rigid hovering board).
  - Paint `MaxDistance` = `0.0` **only** along the narrow anatomical collar/brooch anchor ring and medial clavicle rest contact, ramping `MaxDistance` smoothly outward across the outer deltoids and downward to the hem (with geodesic Long-Range Attachment tethers + XPBD bending/shear constraints matching fulled wool or linen) so the cape settles onto the shoulders under real gravity in **both** Blender cloth verification and Unreal **`ChaosClothAsset`** (lightweight single-sided simulation proxy driving the thick rendered cloak mesh, paired with **`MM_Cloth` Cloth/Fuzz** and **Used with Clothing** enabled).
- **Functional clasp / brooch closure:**
  - Model two real overlapping or meeting front cloak collar lapels/tabs across the upper chest and seat the 3D brooch, pin, or cord **physically bridging and fastening both sides together** (`rigid_single` `100%` `spine_05` frame)—never float a ring-pin ornament disconnected in front of a gap or closed ring.

### 3.4 Footwear (`boots`, `shoes`, `greaves-over-boots`)

- **High-resolution single-boot Meshy transfer + post-bake mirror pairing (`0` "low-res" washed-out boots):**
  - Reconstruct **one single left boot** from `Set B` 4-views in Meshy (`4K` PBR), retopologize into a clean `5,000–7,500`-triangle (`10,000–15,000` per pair) manifold quad mesh preserving distinct heel blocks, outsole welt lip, midfoot arch cutaways, vamp/instep/ankle flex creases, quarter seams, and sleek toe profile, unwrap clean contiguous leather/sole UV islands filling the `2048²` sheet, bake `BaseColor`/`Roughness`/`Metallic`/`Normal`/`AO` directly from the `4K` donor (`EMIT` + `MikkTSpace` + `Set B` macro leather `DetailNormal`), and **mirror-pair after baking** (`2×` texel density, reversed face winding on the mirrored boot).
- **Pre-unwrapped 3D folded top cuffs & inward lip returns (`0` post-bake single-pixel UV extrusions):**
  - Model folded-over top cuffs, turnover side splits, buckled ankle/calf straps, and `8–15 mm` inward split-normal lip returns **as real 3D geometry with dedicated continuous, un-stretched UV strips _before_ UV packing and `4K → 2K` baking**—never extrude top boundary edges downward after baking or assign constant `(u, v)` coordinates to cuff faces.
- **Dual-zone shaft/sole binding:** Bind flexible leather boot shafts via `surface` fit (`compress_calf_boot: 1.0`, `L`/`R`-isolated leg BVHs, paired with `tucked_in_boots` trouser variant) while keeping soles, heels, and ankle buckles `rigid` (`groundSupport`, flat floor contact `min Z = 0`, rigid per-foot translation + proportional foot-breadth scaling across `(M, F)` builds so heels never shear).

### 3.5 Articulated 30-bone gloves, bracers, and gauntlets

- **Mandatory skeleton-to-donor thumb & finger pose registration _before_ binding (`0` misplaced thumbs or marshmallow mittens):**
  - Generate **one single open left glove/gauntlet with spread, separated fingers** in `Set B` → Meshy `4K` donor.
  - Before running weight transfer or clearance checks, **rotate the target 30-bone hand skeleton's `thumb_01..03` carpometacarpal opposition and `index..pinky_01..03` phalanges into exact coincidence with the sculpted donor digits** (cleanly separating any minor inter-finger donor webbing). Never run raw Euclidean proximity binding between a differently posed rest skeleton and a donor hand (which binds the sculpted thumb onto the index bone and inflates palms), and **never discard a sculpted glove or gauntlet for an inflated copy of the bare hand mesh**.
- **Leather gloves vs. articulated plate gauntlets:**
  - _Leather/cloth gloves:_ transfer anatomy-partitioned `gloves_30bone` weights (`≤ 8` influences + `lowerarm_twist_01/02` wrist transition, `compress_cuff_wrist: 1.0`), unpose via exact Inverse-LBS (`< 0.1 mm`), and mirror-pair.
  - _Plate gauntlets:_ separate rigid dorsal metacarpal cuff/hour-glass plate (`rigid_single` `hand_l/r`), hinged knuckle gadlings, and discrete rigid finger-phalanx lames (`100%` single phalanx bone per metal lame so steel never stretches like rubber) layered over a continuous, smoothly weighted dark leather inner glove liner (`MM_Leather`). Verify every glove and gauntlet on `1:1` Cycles crops of `Rest`, `FistClench30`, and `WeaponGrip30`.

### 3.6 Hard-surface modular plate armor, chainmail voiders, and helmets

- **Crisp hard-surface retopo (`0` Voxel-melted plates, `0` dropped cuisses/sabatons, `0` blown-out chrome):**
  - Retopologize every anatomical sub-piece from its welded `4K` Meshy donor (`helm+visor`, `gorget`, `cuirass+backplate`, `pauldrons+besagews`, `rerebraces+couters+vambraces`, `fauld+rear V-culet+tassets`, `thigh cuisses+knee poleyns+shin greaves`, `multi-lame sabatons`; `50k–65k` tris across the full suit) with `customdata_custom_splitnormals_clear()`, `≤ 30–48` contiguous UV charts, **every hard bevel edge marked as a UV seam**, and `BEVEL` + `WEIGHTED_NORMAL` modifiers.
  - **Never** run `Voxel Remesh` across primary steel plates (which melts lames, flutes, rolled edges, rivets, and visor slots), **never** drop or merge separate thigh `cuisses` or `sabaton` lames via shrinkwrap shortcuts, **never** slice or `-Z` taffy-pull overlapping V-shaped rear `culet` lames, resolve overlapping helm/torso gorgets into **one** clean neck defense, and keep low-cut sabatons clearing greave hems without ankle spikes.
  - Bake `4K → 2K` maps via direct-socket Cycles **`EMIT`** calibrated to `Set A`'s **dark tempered satin steel** (`MM_Metal`, `Anisotropy = 0.0` default, `16 px` neutral metallic gutter dilation—never blown-out white mirror chrome).
- **Continuous under-armor doublet/hose & chainmail voiders (`0` ragged joint cutouts):**
  - Back every open articulation gap (armpits, inner elbows, groin, back of knees) with a continuous, manifold, smoothly skinned arming doublet/hose (`MM_Cloth`) plus contiguously unwrapped chainmail voider shells (`MM_Chainmail`: Opacity-Masked / POM + anisotropic 4-in-1 ring normals). Include a closed matte-dark interior liner inside open-visor and closed-visor helmets (`TwoSided=False` backface safety, exposing the canonical head cleanly when open).
- **Mechanical rigging & rigid multi-build sizing (`0` rubber-warped steel):**
  - Weight each plate component **before** assembly: `rigid_single` (`100%` owning bone) on breastplate, backplate, helm, vambraces, cuisses, greaves, sabatons, and buckles; `rigid_bisector` (`50/50` upper/lower joint) on elbow `couters` and knee `poleyns`; **`RBAN`** physics bodies colliding against fullness-scaled `.phat` capsules on articulating `pauldrons`, hinged `fauld`/`culet` lames, and `tassets` (preventing pauldron-into-helm crush at `150°` overhead reach and tasset splay); and **`AnimDynamics`** on small hanging straps.
  - Across `(M, F)` builds, adapt rigid steel pieces strictly via **per-piece rigid centroid translation + uniform radial `XY` scale** clearing the underlying doublet/mail envelope (anchoring collars/helms to `head`/`neck` joints without `+Z` trapezius lift into the jaw)—never per-vertex surface-conforming steel onto `F100` belly curves.

---

## 4. Bind to canonical anatomy, layer envelopes, and Unreal skeleton

- **Topological zone tagging (`0` world-coordinate thresholds):** Tag vertex zones at authoring time (`torso`, `sleeve_l/r`, `skirt`, `leg_l/r`, `lip`, `hardware`).
- **Multi-build `(M, F)` + `stature_scale` adaptation ([`ue5_wardrobe_core.py`](../../../scripts/art/ue5_wardrobe_core.py)):**
  - _Flexible cloth & leather (`fitClass: "surface"`):_ Bind sleeved garments against a smooth tailor's dress-form `fitSurface` (underarm axilla bridging capped `≤ 7–8 mm`, declared `bodyCompression` active) and sleeveless layers strictly against a watertight torso-only dress form. Smooth **only the low-frequency build-adaptation delta** (`pos_build - pos_neutral`) across `~5–14` rings with `~3–4 mm` outward BVH clearance so neutral sculpted seams, piping, and quilting stay `100%` razor-sharp across `M000`, `M100`, and `F100`. Anchor sleeve lengths along the shoulder-to-wrist bone arc and drop lower skirts/peplums/tassets vertically along a **gravity plumb-line** over `F100` bellies rather than shrink-wrapping inward into the sub-belly undercut. Copy paired outer-rim deltas `1:1` onto inward lip-return vertices.
  - _Rigid hardware, plates & boot soles (`fitClass: "rigid"`):_ Translate and orient each rigid fastener or plate uniformly from its single host triangle orthonormal frame or owning bone (`1.0` unit scale on buckles/clasps so metal never stretches or sinks across body sliders).
- **Synchronized `8`-influence motion weights & post-RBF runtime evaluation:**
  - Transfer component-isolated `8`-influence weights (`DATA_TRANSFER` `VGROUP_WEIGHTS`, `--max-influences 8`) in the matched pose from welded `bodySkin + headSkin` (including `*_twist_*` and 30 finger bones), keeping **identical active bone groups and lockstep rim weights** across overlapping inner/outer waist, torso, and opening bands (`3–5 cm`) so stacked layers never poke during `Run` or `DeepSquat`.
  - Drive all equipped garments from `Body`'s **post-RBF** bone transforms (`LeaderPoseComponent` carrying full `ABP_Body_PostProcess` RBF/twist helpers, or `CopyPoseFromMesh`), adding garment Pose-Space RBF correctives only where extreme joint articulation needs extra volume preservation.

---

## 5. Garment-driven body compression morphs

Real belts, laced vests, cuirasses, tight cuffs, tall boots, and helmets compress underlying soft tissue and hair—especially on fuller builds—allowing sleek `1.5–3 mm` tailoring without barrel inflation:

- **Six canonical reusable morph targets (authored once per body/hair family):**
  - `compress_waist_belt` — smooth inward waist/lower-belly tuck along the natural belt line;
  - `compress_chest_corset` — gentle upper-torso/ribcage adipose firming under snug vests, doublets, or cuirasses;
  - `compress_calf_boot` — lower-calf soft-tissue tuck inside tall fitted boots;
  - `compress_cuff_wrist` — lower-forearm/wrist settle entering snug cuffs, bracers, and gauntlets;
  - `compress_thigh_tuck` — upper-thigh/hip settle under fitted breeches or tassets;
  - `hat_hair_flatten` — crown hair compression under caps, hoods, and helmets while preserving exposed fringe.
- **Declarative rules & runtime behavior:**
  - Declare `bodyCompression` entries (`meshId`, `target`, `weight`, `scaleByControl: "fullness"`, `minScale: 0.15–0.20`) in each garment JSON descriptor.
  - Keep all compression weights at **`0.0`** during bare-body and `linenBriefs` baseline renders; hold exact `0.000 mm` displacement outside each morph's target zone (so waist/thigh morphs never drift hands inside 30-bone gloves); feather `≥ 4–6 cm` smoothly inside the covering garment's rim (`0` visible skin ledges); combine overlapping items via **`max`** per target (never summing `> 1.0`); and restore automatically on unequip.

---

## 6. Hidden-body and inner-layer masks (`hiddenRegions` / Mutable Clip Mesh) — strict 4-step order

1. **Keep master geometry intact:** Never delete covered body or inner-garment triangles in editable sources.
2. **Watertight solid Mutable `Clip Mesh With Mesh` proxies:** Label canonical face-region IDs for offline `hiddenRegions` and export matching UE5 Mutable clip proxies (`SM_*_ClipProxy.fbx`) as **vertex-welded, closed, watertight single-wall solid volumes** (`0` open boundary edges, `0` hollow double-walled `Solidify` shells).
3. **Preserve a `3–5 cm` unmasked visible rim band** around every collar, V-slit, keyhole, armhole, cuff, waistband, side vent, and boot top—measured **perpendicular to the local bone axis**—sharing lockstep skin weights with the garment rim so oblique views and motion never expose black interior voids. Evaluate automated clipping checks strictly on **visible unmasked faces** (never inflating outer armor `+10–15 mm` over hidden interior triangles; instead activate `bodyCompression` and inward underlayer tuck morphs `tucked_in_boots` / `tucked_under_bracers` / `over_plate`).
4. **Mandatory 4-step execution order (never mask early to hide bad tailoring or bad weights):**
   - **Step 1:** Tailor **unmasked** on the neutral body (`bodyCompression` active) until silhouette, folds, trims, hardware, and slim `1.5–3 mm` ease match `Set A` cold in Cycles.
   - **Step 2:** Bind and pose **unmasked** across contrasting builds (`M000-F000`, `M050-F000`, `M100-F000`, `M050-F100`, `M100-F100`) and full motion poses, fixing fit or weight defects first.
   - **Step 3:** Apply `hiddenRegions` / Mutable Clip Mesh to deeply covered interior faces (`3–5 cm` rim preserved) and verify zero black voids or visible pokes.
   - **Step 4:** Verify `100%` equip, swap, and unequip restoration of underlying skin, compression morphs, and inner layers across builds.

---

## 7. Stage-cached execution, fail-fast pre-flight probes, and mandatory visual gates

Follow the [cold holistic visual check](README.md#holistic-visual-check-first--take-the-blinders-off), [two-tier comparison loop](README.md#matched-scale-comparison), and **hard two-pass root-cause stop rule**:

- **Gate 0 — `< 2 s` startup pin & 9-body Cycles sign-off verification (`$0`):**
  - Run `garment-fit.py validate-body`, confirm explicit Human Developer Cycles `Gate 1` sign-off on all 9 bodies + canonical head, verify every `wardrobe-sources.json` donor SHA-256 (`assert_not_forbidden_source()`), and run `check-garment-scripts.py` on any edited script.
- **Gate 1 — Native-space donor audit, quad retopo, 3D trims/hardware & `4K → 2K` maps (cached across fit passes):**
  - _`< 2 s` pre-flight probe (after joining all 3D hardware, straps, liners, and lip returns):_ custom split normals cleared, expected opening loops, `0` non-manifold/zero-area/miter-spike faces, outward normal alignment `> +0.85`, **`≤ 30–48` contiguous UV charts** (`0` overlaps, hard bevels = UV seams, pre-unwrapped cuff/lip strips), `MikkTSpace` tangents, `0` missed bake rays (`16 px` dilation), valid ORM ranges, and `Set A`-calibrated swatches.
  - _Cold Cycles inspection:_ inspect **Raw Meshy Donor | Retopo Bare Clay (with all 3D trims & anchored hardware) | Baked `2K` PBR | `2×2` Map Sheet** cold at `1:1` resolution before touching multi-build fitting.
- **Gate 2 — Neutral on-body fit, pose-matched `Set A` comparison & single-piece lock (`~10–25 s` Tier-1 inner loop):**
  - _`< 2 s` pre-flight probe:_ sleeveless `|X| ≤ acromion_X`, `0` multi-angle camera-ray skin/underlayer pokes, slim `1.5–3 mm` `p95` ease (`0` balloon standoff), `< 0.1 mm` Inverse-LBS roundtrip, `0.000` sleeveless arm-weight leak, pose-registered 30-bone digit weights, and lockstep stacked-layer bone groups.
  - _Cold Cycles inspection (lock standalone inner pieces before layering outer pieces):_ render `Front`, `Back`, **true `90°` `Left Profile`**, `Front 3/4` (`12°–16°` telephoto FOV, raking `Clay` + `PBR` + `1:1` regional crops across collar/clasp, shoulders/armholes, straps/buckles, waist/hems, knees/cuffs, boot folds, hands/thumbs) **posed at that exact outfit's `Set A` arm angle** (e.g., `~20°` relaxed stand where `Set A` has lowered arms vs. `~40°` canonical A-pose where `Set A` is in A-pose—never applying one outfit's lowered-arm pose to an A-pose `Set A` comparison, and keeping `linenBriefs` equipped whenever trousers are off) directly beside **`Set A` as the sole visual target**.
- **Gate 3 (Wardrobe Cycles Sign-Off Stop → Phase 5 UE 5.8 Cutover):**
  - _`< 3 s` multi-build & extreme-pose pre-flight:_ across all 5/9 contrasting builds (`+ stature_scale`) and extreme poses (`Idle`, `Walk`, `Run`, `DeepSquat`, `90°` T-pose, **`150°` overhead reach**, `30`-bone `FistClench30` & `WeaponGrip30`), assert `0` visible pokes, edge stretch `< 1.8`, preserved `F100` cuff reach and plumb-line hem drop, undeformed `rigid_mode` steel bevels, `100%` unequip restoration, and `art-tool.py report --strict` budget pass.
  - _Cold Cycles Gate 2/3 sign-off → UE 5.8 dual-tier calibration:_ pass cold self-audit + fresh unprimed [independent critique](README.md#independent-critique) on full multi-build and motion Cycles boards, **stop for explicit Human Developer Cycles approval before UE 5.8 cutover**, and then verify inside calibrated `L_CharacterStudio` (**Lumen** daylight/shade/firelight + **Economical** tier) for Substrate Master Materials (`MM_Cloth` Fuzz, `MM_Leather`, `MM_Metal`, `MM_Chainmail`), `0` `BC5 + DetailNormal` faceting, `LOD0–LOD3` morph retention, Mutable `8`-influence `Clip Mesh With Mesh` & live dye presets, `ChaosClothAsset` shoulder/hem drape, and `RBAN`/`AnimDynamics` secondary motion.

---

## Worked wardrobe

| Modular slot / layer                   | Transfer & authoring summary                                                                                                                                                              | Verification focus                                                                                               |
| -------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| **Baseline undergarments**             | Mesh-to-mesh `linen_briefs.py` fit (`1.5–2.5 mm` ease, `compress_under_briefs = 0.0`, `F100` sub-belly crease tuck, cleft tension bridge).                                                | Bare + covered clay across all 9 builds, `SplitLunge`, `DeepSquat`, and `100%` unequip restoration.              |
| **Tunic, trousers & 30-bone gloves**   | `Set B` Meshy `4K` donor → outer-shell quad retopo + native `0 mm` `EMIT`/`MikkTSpace` bake → `garment-fit.py` (`compress_waist_belt`, `compress_cuff_wrist`, pose-aligned 30-bone hand). | Natural elbow/knee/ankle folds, crisp weave, `FistClench30`/`WeaponGrip30` thumb opposition, `150°` axillae.     |
| **Quilted vest / leather cuirass**     | `Set B` Meshy `4K` donor → `45°`-aligned quad retopo over watertight armless dress form (`abs(X) ≤ acromion_X`, `compress_chest_corset`, stepped 3D leather bindings, anchored buckles).  | Tailored waist taper (`0` ballooning or arm bleed), flush connected buckles, `0.000` arm-weight leak.            |
| **Full plate, mail voiders & helmets** | Per-piece `4K` Meshy donors → hard-surface quad retopo (`0` Voxel melt, hard bevels = UV seams, dark tempered `EMIT` steel) + continuous doublet/`MM_Chainmail` voiders + helm liner.     | Complete cuisses/poleyns/greaves/sabatons/V-culet, rigid `F100` sizing, `RBAN` pauldrons/tassets at `150°` lift. |
| **Hooded cloak / mantle**              | Arms-down `Set B` Meshy `4K` donor → organic folded quad mesh + undulating bottom hem + functional lapel-bridging clasp + narrow collar pin mask → UE5 `ChaosClothAsset` + `MM_Cloth`.    | Flush gravity shoulder contact (`0` floating humps or ruler-flat hem), natural motion drape without clipping.    |
| **Boots**                              | Single-boot `Set B` Meshy `4K` donor → quad retopo with pre-unwrapped 3D folded top cuff & lip return → `4K → 2K` bake → mirror-pair (`compress_calf_boot` shaft + `rigid` sole).         | Crisp `2K` stitching/welt/cuff fold (`0` single-texel stretch), planted soles, clean `tucked_in_boots` join.     |
| **Headwear, hair & rigid accessories** | `hat_hair_flatten` crown morph on Groom/hair under caps/helms; single-triangle `rigid` landmark frames on ear studs, clasps, and pendants.                                                | Head turns, jaw/fullness morphs, and clean hair restoration when headgear unequips.                              |
