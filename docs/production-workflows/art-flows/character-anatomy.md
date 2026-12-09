# Character anatomy: universal, sex-frame, physique-regime, and 7-region anatomical guide

This guide is a **Level-3 subject branch** under [3D models (Level 2)](3d-models.md) and the [universal art workflow (Level 1)](README.md), governing 3D human bodies, heads, and hair targeting **Unreal Engine 5 (`UE 5.8`)**. It is a **peer sibling** of [Modular wardrobe](wardrobe.md), [3D props & objects](3d-props-and-objects.md), [3D environments & architecture](3d-environments-and-architecture.md), and [3D creatures](3d-creatures.md) (see [How to read the art workflow docs](reading-guide.md)).

**How to read this guide selectively:**

- Read **`§1` (Universal human body laws)** for every human character or body task.
- Read **only the matching foundation in `§2`** (`§2.1 Masculine` _or_ `§2.2 Feminine`—skip the opposite sex section).
- Read **the relevant physique/age regime(s) in `§3`** (`§3.1 Slender`, `§3.2 High-Muscle`, `§3.3 F050 Midpoints`, `§3.4 F100 Heavy`, `§3.5 Adult Age`).
- Read **all 7 compositional body regions in `§4` (`§4.1–§4.7`)** whenever authoring or reviewing a full body or `(M, F)` body grid—or read **`§4.1–§4.2` only** when sculpting or auditing a standalone head/neck.

**Boundaries & companion technical procedures:**

- **Engine vs. bundled-world boundary:** This page defines engine-neutral 3D human anatomical craft and UE5 technical execution. World-specific appearance controls, age anchors, stature intervals, and baseline-coverage rules live in the selected world's profile ([Bundled human appearance](../../worlds/base/people-appearance.md)).
- **Companion human-branch procedures:** [Meshy-to-UE5 Part 3](meshy-to-ue5-transfer.md#part-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig) owns `.dna` skeleton / `875`-bone facial rig synchronization; [People built from parts](people.md) owns modular character recipe assembly; [Body reference families](body-reference-family.md) owns multi-build `(M, F)` grid compilation and the [`person-transfer.py`](../../../scripts/art/person-transfer.py) CLI runbook. _(Do **not** load this page when authoring clothing or armor—[wardrobe.md](wardrobe.md) defines its own self-contained host-body consumer interface.)_

---

## 1. Universal principles for ALL human bodies (any sex, frame, age, or build)

1. **Whole-person build coherence (cranium to toes — zero disconnected heads or frozen extremities):**
   - A physique variation (`muscleMass`, `fullness`, `breadth`, `adultAgeYears`) is complete **only when every region of the person changes coherently together**: cranial/scalp soft-tissue envelope, cheeks/jowls/masseter/submental pad, neck, shoulder girdle, thorax/back, abdomen/flanks, pelvis/glutes, upper/lower limbs, wrists/hands/fingers, and ankles/feet/toes.
   - Never leave a lean `0%`-fullness chiseled face or skinny stock MetaHuman doll hands/feet attached to a heavy `100%`-fullness torso, and never leave oversized neutral paddle hands/feet on a slender `0%`-mass frame.
2. **Subcutaneous skeletal-landmark anchoring across the entire skeleton:**
   - Human surface form is never an unarticulated rubber cylinder; it is governed everywhere by **subcutaneous bony landmarks** where bone sits close to the skin with minimal overlying fat or muscle—including the **frontal brow/glabella, nasal bridge, zygomatic arch, mandibular border/gonion, mastoid process; suprasternal notch, clavicular S-curve, acromion, sternum, 10th-rib costal arch, C7 vertebra prominens, scapular spine; iliac crest, anterior/posterior superior iliac spines (`ASIS`/`PSIS`), sacrum, greater trochanter; humeral epicondyles, olecranon elbow point, ulnar furrow, ulnar/radial wrist styloids, metacarpal knuckles; patella, tibial tuberosity, anterior tibial shin crest, medial/lateral ankle malleoli, and calcaneus heel**.
   - On slender builds these landmarks project slightly as crisp bony ridges; on high-muscle builds they invert into structural furrows or dimples flanked by swollen muscle bellies; on high-fullness builds subcutaneous fat pads swell _between_ these deep fascial/skeletal tethers while joint hinges and bony anchors continue to structure the silhouette. Never erase skeletal landmarks with global smoothing or uniform cylinder inflation.
3. **Muscle relief emerges naturally from `muscleMass × fullness` (plus per-build map switching):**
   - Lean builds reveal crisp muscle bellies, tendon cords, and bony landmarks; increasing `muscleMass` enlarges muscle volumes and deepens inter-muscular sulci; increasing `fullness` adds subcutaneous adipose that rounds silhouettes and softens surface grooves naturally (no separate "definition" slider).
   - Never flatten a lean sculpt to fake softness, and **never wire a lean six-pack normal map onto a high-fullness `F100` abdomen** (`CO_HumanBase` in Unreal Mutable must switch/blend per-build `4K` Body normal and albedo maps alongside geometry morphs).
4. **Assembly seams and blend zones are never landmark-erasure zones:**
   - Mesh and UV boundaries—especially the `headSkin ↔ bodySkin` collar seam across the lower neck/suprasternal notch/clavicles, plus wrist, ankle, and pelvic boundaries—must weld at **`0.000 mm` positional gap with continuous cross-seam normals, identical `8`-influence bone weights, and matched low-frequency skin tone** while **preserving `100%` of 3D sculptural relief, normal detail, and cavity shading right across both sides of the seam**.
   - Never run wide multi-ring Laplacian smoothing or wide cavity/normal fades across a seam, and always preserve **intermediate anatomical inflections** (for example, the neck indenting narrower below full jowls before flaring into trapezius and acromion, or the wrist tapering narrower between forearm muscles and palm pads) rather than interpolating a featureless cone.
5. **Complete underlying anatomy beneath separate, non-indenting baseline coverage (`compress_under_briefs = 0.0`):**
   - Retain a complete, smooth, non-explicit bare pelvis, two full top-to-bottom rounded gluteal domes, and complete bare chest anatomy on `bodySkin` underneath separate `1.5–2.5 mm` woven-linen baseline coverage (`MM_Cloth`, unaffected by skin tinting and swappable via `hiddenRegions` / Mutable `Clip Mesh With Mesh`).
   - Keep all **6 garment-driven `bodyCompression` morphs** (`compress_waist_belt`, `compress_chest_corset`, `compress_calf_boot`, `compress_cuff_wrist`, `compress_thigh_tuck`, `hat_hair_flatten`) at **`0.0`** when bare or wearing baseline coverage. Author `bodyCompression` strictly for outer clothing/armor using gentle `2–5 mm` inward surface-normal displacement scaled by `fullness`, with `≥ 4–6 cm` smooth interior feathering and `0.000 mm` drift outside the target zone ([Modular wardrobe §5](wardrobe.md#5-garment-driven-body-compression-morphs)).
6. **Physiological UE 5.8 Substrate skin, eye, and hair shading & whole-body chromaticity harmony:**
   - Feed split `2K–4K` Head and Body `BC7`/`BC5` maps into shared UE5 **Substrate / Subsurface Profile** skin (`MM_CharacterSkin`): dielectric `Specular = 0.50` (`F0 ≈ 0.035–0.04`), dual-lobe specular sheen matched across Head and Body (never dry chalk or oiled plastic), physiological Burley SSS (`~0.18–0.30` on torso/limbs vs. thin ear/nostril scatter up to `1.0`, calibrated in `L_CharacterStudio` so muscle/facial grooves stay as crisp as Cycles without waxy orange blur), balanced anatomical sulcus `Cavity` (`~[0.52, 1.0]`), and subtle cellular micro-pore **Detail Normals** (never Gaussian white-noise grit).
   - Bake Body `4K` maps directly from each build's clean 3D donor **preserving broad painted anatomical value gradients** (`0` `albedo / blur_512` wipeout), and harmonize hands, fingers, feet, toes, covered pelvis, and neck-collar chromaticity/luminance seamlessly with forearm, shin, torso, and Head maps (`0` pale ghost extremities).

---

## 2. Sex- and frame-specific body foundations (masculine vs. feminine)

_Read **only** `§2.1` or `§2.2` matching the foundation you are building._ `masculine` and `feminine` body bases share identical engine architecture (`LOD0` morph decomposition, `8`-influence `USkeleton` conventions, Master Materials, `garment-fit.py` / Mutable descriptors), while **never sharing hardcoded offsets, world-meter bands, or non-uniformly stretched geometry**. Author each foundation from its own approved 2D turnaround references and 3D donors.

### 2.1 Masculine adult body foundation

- **Skeletal & muscular proportions:** Wider biacromial shoulder and clavicular span relative to a narrower, steeper iliac/pelvic girdle; deeper anteroposterior thoracic ribcage; longer torso-to-waist distance with a lower, squarer oblique flank above the iliac crest; broader wrist/hand/ankle/foot bone breadths; prominent brow/glabella, nasal bridge, mandibular angle (`gonion`), thyroid larynx, trapezius, latissimus V-taper, forearm extensor, quadriceps `vastus medialis` teardrop, and anterior tibial shin landmarks.
- **Pectoral response across `(M, F)`:** On slender `M000-F000`, pectorals flatten cleanly into a bony sternum without carved cleavage trenches; on `M100-F000`, thick clavicular and sternocostal muscle slabs form a crisp median sternal furrow and sharp inferior horizontal border; on high-fullness `F100`, subcutaneous adipose adds natural lower-lateral pectoral fullness and soft inferior fold hang without turning into conical or spherical feminine breasts.
- **Baseline coverage & pelvic contour:** High-cut fitted woven-linen briefs (or brief-cut loincloth) sitting below the iliac crest in back and tucked cleanly into the sub-belly crease beneath any `F > 0` belly overhang in front—leaving upper thighs, hip flexors, and lower glutes clear, tension-bridging the posterior intergluteal cleft (`≤ 2–3 mm` soft shadow dip), and following a smooth, rounded non-explicit masculine lower-cup front contour (`0` flat neuter saddle, `0` pointy profile spout).

### 2.2 Feminine adult body foundation

Apply every structural lesson from the masculine transfer so zero historical mistakes repeat on the feminine grid:

- **Skeletal & soft-tissue proportions (zero scaled-masculine or stock-preset shortcuts):** Narrower biacromial shoulder span relative to iliac/trochanteric hip breadth, shallower ribcage anteroposterior depth, higher and more tapered natural waist break above a wider pelvic flare, slightly greater femoral `Q-angle` from hip to knee, fuller gluteal/lateral-thigh/subcutaneous envelope softening angular tendon corners even on lean athletic builds, smoother brow/jaw/larynx contours, and finer wrist/ankle/neck columns. Never derive a feminine foundation by non-uniformly scaling a masculine mesh or silently substituting an unapproved stock MetaHuman preset (`Vivian`).
- **Dual-component chest & mammary mechanics:**
  - Distinguish underlying ribcage/pectoralis structure (`breadth`, `muscleMass`) from mammary soft-tissue volume, natural teardrop gravity slope (fuller lower pole than upper slope in profile—never weightless pasted hemispheres), slight outward lateral pitch, sternal separation, and inframammary fold depth (`fullness`, `chestVolume`).
  - **Pin discrete UV and topological landmarks** (`nipples/areolae`, `inframammary fold`, `sternal notch`, `clavicles`, `umbilicus`) to consistent canonical vertices across all `(M, F)` supports, and commission dedicated **`Stage C` `F050` midpoint 3D donors** whenever mammary or abdominal vertical gravity drop between `F000` and `F100` would cause linear blend ghosting.
  - Use **mesh-to-mesh surface correspondence** across the chest—never 1D cylindrical/radial torso raycasts, which bridge or crush the sternal cleavage between the breasts.
- **Two-piece baseline coverage (`bra` + `briefs`) & bare-chest integrity:**
  - Segment both `bra` (band, cups, shoulder straps) and `briefs` rims on the 3D donor, fit separate canonical woven-linen `bra` and `briefs` meshes (`1.5–2.5 mm` thickness) with **one-sided outer tension bridging** across both the **anterior sternal cleavage** and **posterior intergluteal cleft** (`cloth >= bare_skin + 1.5–2.5 mm`, matching 2D fabric tension rather than shrink-wrapping cloth into skin cracks).
  - Derive hidden bare `bodySkin` strictly inside the segmented `bra` and `briefs` rims (`0 mm` dilation onto exposed skin) so unmasked bare clay retains **two complete, naturally separated rounded breasts and two complete rounded gluteal domes** (`0` flattened "uniboob" bare shelf under the bra, `0` horizontal perineal craters).
  - Conform `Body.dna` (`342` bones + RBF helpers + pectoral/chest helper joints) and align `FACIAL_L/R_Eye` (`<= 0.10 mm`) directly to the measured feminine `LOD0` neutral geometry in one shared rest frame.

---

## 3. Build-archetype guidance (`Slender`, `Muscular`, `Midpoint`, `Heavy`, and `Age`)

### 3.1 Slender / low-mass lean builds (`M000-F000`)

- **Skeletal and tendinous readability across all 7 regions:** With minimal muscle mass and minimal fat, anatomical believability depends on **subtle bony and tendinous landmarks**: crisp zygomatic/jaw planes, `SCM` cords, clavicular S-curves, supraclavicular/suprasternal hollows, flat bony sternum (**never** carve artificial deep pectoral cleavage grooves where muscle bellies are thin), subtle 10th-rib costal arch, visible scapular spines and C7, `ASIS` hip points, trochanteric contour, slim bicep/forearm shafts with distinct elbow `olecranon` and wrist `ulnar styloid`, slim thighs with clear `patellae`, sharp tibial shin crests, ankle `malleoli`, and Achilles/extensor tendons.
- **Bidirectional `< 1.0` extremity slimming:** Propagate wrist, palm, finger, ankle, and foot dimensions **downward (`< 1.0`)** in local bone-perpendicular frames from measured donor breadths—never clamping extremity scales at `>= 1.0` stock neutral, which leaves oversized paddle hands and feet on slender limbs.
- **No world-axis waist crushing:** Never multiply world `X` coordinates to force a narrower waist (which caves in the ribcage and starves the neck); register directly to the approved `M000-F000` 3D donor.

### 3.2 High-muscle builds (`M100-F000` lean muscular vs. `M100-F100` strong and full)

- **Whole-chain muscular hypertrophy:** High `muscleMass` expands upper trapezius, `sternocleidomastoid`, nape, lower-jaw `masseter`, 3-head deltoids, pectorals, `latissimus` wings, deep `erector spinae` columns (recessing the spine into a deep dorsal furrow), biceps/triceps/brachioradialis, gluteus maximus/medius, sweeping quadriceps (`vastus lateralis` + `vastus medialis` teardrop), hamstrings, and `gastrocnemius` calves together—never clamp `headSkin` mid-throat, which strands a skinny cylindrical neck on wide muscular shoulders.
- **`M100-F000` vs. `M100-F100` surface character:** `M100-F000` displays crisp inter-muscular grooves (`linea alba`, tendinous intersections, serratus digitations, triceps horseshoe, iliotibial furrow). `M100-F100` ("strongman / powerlifter" build) preserves massive underlying shoulder, chest, back, arm, and thigh musculature wrapped in a thick, smooth subcutaneous adipose blanket—visibly distinct from both cut `M100-F000` and narrow-shouldered un-muscled `M000-F100`.

### 3.3 Moderate-fullness midpoints (`F050`)

- **Gravity landmark shift requires real `Stage C` 3D donors:** Between lean `F000` and overhanging `F100`, soft-tissue landmarks (`nipples/areolae`, `pectoral/inframammary folds`, `umbilicus`, `sub-belly crease`) drop `~4–6 cm` vertically. Pure `0.5 × (F000 + F100)` vertex/texture averaging creates double ghost nipples and sagging chest flaps.
- **Clean solution (zero fake Gaussian midpoints):** Commission dedicated `Stage C` Meshy 3D donors from the approved `F050` 3-view turnaround sheets and solve them with pinned UV landmarks—never fake `F050` by lowering `F100` blend weights (`0.20–0.36`), stamping Python Gaussian belly bumps, or box-blurring chest albedo/normal maps.

### 3.4 High-fullness / heavy builds (`F100`)

1. **Authentic 3D cross-sections (`M000-F100` pear vs. `M100-F100` broad heavy):** An un-muscled heavy build (`M000-F100`) naturally carries softer narrow shoulders expanding into wider lower-abdomen, flank, and hip/thigh fullness, whereas `M100-F100` pairs broad deltoid/upper-back muscle mass with full trunk/limb volume. Never enforce synthetic cross-build waist inequalities (`waist(M000-F100) < waist(M050-F100)`) or squash world `X` without `Y` (which crushes round 3D bellies into narrow deep torpedoes).
2. **Natural head-to-body proportion on `F100` (avoiding both `"pumpkin-head"` bloat and `"pinhead"` freeze):**
   - _Why both naive extremes fail:_ Raw un-normalized Meshy donors drift `+15%–22%` in overall skull scale (bloating eye sockets away from `FACIAL_L/R_Eye` bones), whereas freezing `100%` of the upper cranium/scalp at `0.000 mm` lean neutral width leaves an `8.5+`-head-tall tiny dome perched on a massive `F100` neck and shoulder girdle.
   - _Balanced anatomical rule:_ Normalize donor cranial drift first, hold core sensory identity landmarks (interpupillary/eye-socket apertures, nasal bridge, mouth) crisp, and allow **both** (a) a smooth `360°` outward surface-normal subcutaneous scalp/temple/occipital soft-tissue envelope (`~4–7 mm` on `F100`) blending seamlessly into full buccal cheeks, jowls, a rounded downward-and-forward submental double-chin pad, and a thick neck/nape column, **and** where needed for whole-figure proportion (b) a subtle coupled uniform `head`-complex fullness scale (`~+3%–5%` at `F100`) applied identically to head vertices, eyeballs, teeth, and `FACIAL_*` bone pivots in lockstep (`<= 0.10 mm` eye-pivot sync preserved so `Blink` and `Eye Gaze` stay watertight).
3. **Sub-belly panniculus overhang spilling _over_ the tucked anterior waistband:**
   - On `F100` (and `F050` where overhanging), real soft belly tissue drapes downward over the front elastic/tie line of briefs or low-waisted trousers.
   - Seat the anterior `linenBriefs` waistband loop **down inside the sub-belly crease** (matching the 2D target and `Stage-B`/`Stage-C` donor garment rim) with one-sided outward skin clearance (`cloth >= bare_skin + 1.5 mm`, gated by a front/`3/4` camera-ray visibility check)—**never** pull the underpants waistband high up over the front of the belly dome, and **never** let cloth slip _behind_ the overhanging belly skin into a U-shaped bare-skin crater.
4. **Pose-extreme soft-tissue drape (`F100` raised arms & deep squats):**
   - When `F100` arms lift (`90°`–`150°`), lateral pectoral/axillary/latissimus adipose hangs and transitions softly rather than carving a rigid sharp V-indent; when knees flex `-118°` in `DeepSquat`, thick posterior calf and hamstring tissue compresses laterally/tangentially via smooth Pose-Space RBF corrective morphs rather than slicing through itself.

### 3.5 Adult age progression

- **Structural & gravitational aging (never normal-map wrinkles painted onto a 25-year-old body):** Advancing adult age (`18 → 35 → 60 → 80`) acts across true 3D volume, tissue gravity settle, and skeletal posture: slight upper-thoracic/cervical forward settle, deeper orbital hollows with upper-lid hooding and infraorbital bags, lengthened philtrum/earlobes, descended buccal/jowl and submental platysma bands, slightly more prominent clavicles/knuckles/joint condyles alongside reduced limb muscle belly peak (`sarcopenia`), lower gravitational rest position of pectoral/mammary and infra-umbilical soft tissue, and finer skin micro-relief paired with reduced subsurface oiliness. Keep age anchors believable, dignified, and physically capable for gameplay locomotion without caricature.

---

## 4. Complete 7-region part-by-part anatomical review checklist

When authoring or reviewing a human body or `(M, F)` body family, inspect **every single anatomical sub-part across all 7 regions below** cold in bare clay (raking light, normal maps disabled) and PBR across `Front`, unobstructed `90° Side`, `Back`, `3/4`, and `1:1` regional crops. Skipping regions invites blind spots.

### 4.1 Cranium, face, and sensory organs

- **Cranial vault & skull proportions:** Mesocephalic depth-to-width (`~1.25–1.32` in `90°` profile—never flattened front-to-back or filter-warped into a round sphere), distinct frontal bosses, temporal line, parietal width above the ears, rounded occipital shelf curving cleanly into the upper nape, and smooth `360°` scalp soft-tissue continuity across `(M, F)`.
- **Brow, orbits, eyelids, and eyes (`100%` verbatim rig & map fidelity):**
  - Sculpted superciliary brow arch and glabella plane overhang framing deep-set orbital sockets (`0` face painted onto a smooth egg).
  - Real upper and lower eyelid rim thicknesses (`palpebral fissure`, upper tarsal fold, medial lacrimal caruncle, crisp lateral canthus wrap hugging the eyeball curvature with `0` gap).
  - Align `FACIAL_L_Eye` and `FACIAL_R_Eye` rest bone heads within **`<= 0.10 mm`** of measured eyeball geometric sphere centers (`Slot 3`/`Slot 4`) and eyelid/lip `FACIAL_*` bones within **`<= 1.0 mm`** of rim landmarks, verifying `1:1` `Facial Blink` (clean lid seal, zero accordion crumpling) and `Eye Gaze ±15°` (zero cheek/lid clipping) across neutral and `F100` builds.
  - Keep natural off-white sclera (`~0.80–0.85` albedo—never procedurally darkened to muddy grey), crisp iris color (`IrisTint = (1, 1, 1)` default in UE5 `MM_Eye`), and `100%` intact painted/Groom eyebrow hairs and lash lines.
- **Nose, midface, lips, jaw, chin, and ears:**
  - **Nose:** Bony nasal root/bridge break, cartilaginous dorsum, distinct tip cartilages, and crisp alar wings/nostril sills (`2.1–4.0 cm` projection ahead of the cornea in `90°` profile).
  - **Midface & cheeks:** Zygomatic arch sweeping from tragus to malar cheekbone prominence; lean buccal hollow vs. full rounded `F100` cheek pad and natural nasolabial fold.
  - **Mouth & chin:** Sculpted philtrum columns, Cupid's bow, distinct upper and lower vermilion lip rolls (upper lip overhanging slightly in profile, tucked oral commissure corners—never flat slit cuts), labiomental crease, bony `mentum` chin pad, and enclosed inner oral bag (`teeth`/`tongue` aligned to `FACIAL_*` jaw pivots).
  - **Mandible & submental contour:** Distinct mandibular border and `gonion` jaw angle (`masseter` fullness scaling with `M`; soft jowl fullness + rounded downward-and-forward submental pad scaling with `F`; beard volume never substituting for missing jaw bone).
  - **External ears (`pinnae`):** Complete sculpted helix rim, antihelix Y-crura, tragus, antitragus, deep concha bowl, earlobe, and clean retroauricular crease behind the ear (`0` melted cauliflower blobs or white baked SSS blowouts).
  - **Orthogonality:** Facial identity (`facePresets` / `canonicalHeadSource`), local facial sliders, apparent age, and `(M, F)` soft-tissue fullness combine cleanly without overwriting one another.

### 4.2 Neck and shoulder girdle

- **Full-column cervical transition & collar weld:**
  - Natural slight forward-and-upward cervical slant in `90°` profile (nape sitting higher than the suprasternal throat pit—never a vertical pipe).
  - Because UE5 MetaHuman `headSkin` reaches down to the **clavicles and suprasternal notch (`~1.65 m`)**, solve `(M, F)` neck, `sternocleidomastoid`, nape, and collar morphs smoothly across the **entire anatomical neck column** down into `0.000 mm` welded position and normal continuity at the `bodySkin` collar (`0` `8`-hop mid-throat clamps, `<= 1.0°` cross-seam normal delta in rest and post-RBF poses).
- **Throat, `SCM` cords, clavicles, trapezius, and deltoid cap:**
  - **Anterior throat & clavicles:** Subtle larynx/thyroid contour, bilateral `sternocleidomastoid` (`SCM`) V-cords framing the **suprasternal jugular notch**, full 3D **clavicular S-curve** from sternal head out to the **acromioclavicular (`AC`) prominence**, and supraclavicular hollows (crisp on lean/muscular builds; softened naturally—never wiped flat—as `fullness` rises).
  - **Trapezius & nape:** Smooth muscular flare from occiput and `C7` (`vertebra prominens`) out to the spine of the scapula and acromion, thickening continuously on `M100` and carrying natural nape fullness on `F100`.
  - **Three-head deltoid:** Distinct `anterior` (clavicular), `lateral` (acromial), and `posterior` (scapular-spine) deltoid bellies tapering into the lateral humeral insertion tendon between biceps and triceps (`0` spherical ball shoulders, `0` caved-in deltoid saddle).
- **Axilla (armpit) & 4-layer flesh deformation at pose extremes (`90°` T-pose and `150°` overhead reach):**
  - Standard 8-influence Linear Blend Skinning (`LBS`) alone cannot model human shoulder biomechanics: excess `upperarm` weight on the lateral chest drags ribs outward into **"bat-wing" webbing**, whereas horizontal world-`Z` weight stripping (`z < ua_z - 7 cm`) snaps a **razor-sharp diagonal shear crease** across the `pectoralis major`. Combine **four layers together**:
    1. **Physiological `~2:1` scapulohumeral bone rhythm:** Above `~30°` arm abduction, elevate `clavicle_l/r` `~1°` per `2°` of `upperarm_l/r` elevation (`~25°–32°` clavicle lift at `150°` overhead) so the acromion rises naturally toward the neck.
    2. **Tight lateral-ribcage anchor + geodesic axillary weight falloff (`0` world-`Z` cliffs):** Anchor lateral ribcage vertices below the axillary fold to `spine_03/04` while blending `upperarm_*`, `upperarm_twist_*`, `clavicle_*`, and `pectoralis_*`/`latissimus_*` helpers along smooth topological/geodesic muscle-insertion loops.
    3. **Matched `90°` & `150°` 2D pose references + live shipped Pose-Space RBF (`Pose Driver`) corrective morphs:** Use matched-stature 2D orthographic `90°`/`150°` `Front`/`Back` pose references across contrasting builds (`M000-F000`, `M050-F000`, `M100-F000`, `M100-F100`) to guide qualitative contour shape (contracted upper deltoid/trapezius dome, hollow lean axilla framed by distinct anterior pectoral and posterior latissimus tendon walls vs. soft `F100` axillary adipose drape, taut flank line), author `rbf_arm_raise_90_l/r` and `rbf_arm_overhead_150_l/r` driven by swing/twist quaternions in UE5 `ABP_Body_PostProcess`, and evaluate those exact shipped RBF morphs live in Blender Cycles motion boards (`Gate 1 Board 6`) as well as UE5 runtime.
    4. **Dynamic tangents & un-crushed axillary maps:** Enable UE5 GPU SkinCache `RecomputeTangents` on `LOD0` skin and keep baked axillary `Cavity` (`≥ 0.55`) and `BaseColor` free of crushed black A-pose shadow triangles.

### 4.3 Thorax, chest, and back

- **Ribcage barrel, sternum, and costal arch:** True 3D ovoid ribcage cross-section expanding downward from the upper chest to the `8th–10th` ribs, bony sternal plane (`manubrium` angle + sternal body + `xiphoid` epigastric notch), and traceable **costal arch** transition on lean/athletic builds (`0` flat slab chests or crushed lateral ribs).
- **Pectorals / breasts & pinned nipple/areola landmarks:**
  - Smooth clavicular-to-axillary pectoral fan (`§2.1` masculine plates vs. `§2.2` feminine dual-component ribcage + teardrop mammary volume and inframammary fold).
  - Discrete 3D relief and pigment boundaries of **nipples and areolae** pinned to fixed canonical vertices/UVs across all `(M, F)` supports (`0` smeared/double-ghosted nipples at `F050` or `0.25/0.75` blends).
- **Lateral thorax (`serratus` & `latissimus` overlap):** Oblique `serratus anterior` and intercostal rib rhythm visible beneath the lateral pectoral border on lean/muscular builds, transitioning smoothly into soft sub-axillary lateral fullness on `F100`.
- **Upper & mid back (`scapulae`, `latissimus dorsi`, `erector spinae`, `spinal furrow`):**
  - Traceable **scapular spine**, medial/inferior scapular borders, and `infraspinatus`/`teres major` pads (bony wing hints on `M000-F000`; thick cushioned muscle slabs on `M100-F000`; smooth rounded back contours on `F100`).
  - Broad `latissimus dorsi` fan creating the dorsal V-taper from posterior axilla down to the thoracolumbar fascia.
  - Bilateral `erector spinae` paraspinal columns flanking a clean median **spinal furrow** from `C7` down to the sacrum (`vertebral spinous tips` slightly proud on very slender `M000-F000`, recessed inside a deep muscular trough on `M100-F000`, soft shallow groove on `F100`).

### 4.4 Abdomen, waist, and flanks

- **Epigastric hollow, `rectus abdominis`, and `linea alba`:** Sub-xiphoid epigastric plane transitioning into the paired `rectus abdominis` columns divided by the median `linea alba` (strongest above the umbilicus, fading smoothly below) and subtle asymmetric transverse tendinous intersections (`M × F` natural relief—never cookie-cutter grid bricks, and `100%` smoothed over by subcutaneous adipose + `F100` normal maps on heavy builds).
- **Umbilicus (navel):** Real 3D recessed umbilical pit and superior skin hood pinned to canonical vertices/UVs—shallow vertical oval on lean `F000`, deeper horizontally hooded recess shifting downward naturally with gravity on `F050`/`F100` (`0` flat painted dot or stretched vertical slit).
- **External obliques, natural waist break, and flanks:** Clean waist indentation between the 10th rib and the iliac crest, flanked by the `external oblique` pad wrapping continuously from anterior semilunar line around the lateral flank ("love-handle" zone) into the posterior lumbar region (`0` pinched world-`X` hourglass artifacts).
- **Lumbar lordosis & sub-belly fold:** Natural S-curve profile balance between thoracic kyphosis, curved lumbar hollow, anterior abdominal wall, and gluteal counterbalance; on `F > 0` builds, smooth infra-umbilical `panniculus` belly fullness overhanging the sub-belly crease where `linenBriefs` tucks cleanly underneath (`§3.4`).

### 4.5 Pelvis, hips, and gluteal seat

- **Bony pelvic anchors & lateral hip contour:** Traceable `iliac crest` curve, `anterior superior iliac spine (ASIS)` landmarks framing the upper groin, posterior `PSIS` sacral dimples framing the flat **sacral triangle** above the gluteal cleft, and lateral `greater trochanter` width (showing a natural subtle trochanteric depression / "hip dip" between `gluteus medius` and `trochanter` on lean/muscular builds vs. a continuous rounded lateral hip-to-thigh arc on fuller/feminine builds).
- **Inguinal crease & bare pelvic integrity:** Clean oblique **inguinal ligament crease** separating lower abdomen/flank from the anterior thigh (`sartorius`/`tensor fasciae latae`/`iliopsoas`), `0 mm` outward exclusion dilation beyond the segmented `donorGarmentRim`, and smooth, complete non-explicit bare pubic/perineal geometry underneath baseline coverage.
- **Gluteal domes, cleft, and inferior gluteal fold:** Upper-lateral `gluteus medius` fan flowing into **two complete, individually rounded `gluteus maximus` domes** separated by a clean vertical intergluteal cleft and bounded below by a natural **gluteal sulcus (fold)** wrapping into the upper hamstrings (`0` rectangular fat-shelf borders, `0` flat squashed buttocks, `0` melted thigh-into-back tubes).
- **Baseline coverage fit (`linen_briefs.py`):** Mesh-to-mesh fit (`1.5–2.5 mm` sleek ease, `compress_under_briefs = 0.0`), one-sided outer tension bridge across narrow intergluteal/sternal clefts (`0` generator wedgies, `0` `+7 mm` winged hip horns), and lockstep `8`-influence `bodySkin` weights (`0` world-`Z` `thigh_*` stripping that lifts rear brief fins in `SplitLunge`).

### 4.6 Upper and lower limbs

- **Upper arm (`biceps`, `brachialis`, `triceps`):** Anterior `biceps brachii` belly tapering into its distal cubital tendon, lateral `brachialis` divider ridge below the deltoid insertion, and posterior 3-head `triceps brachii` horseshoe (`lateral`, `long`, and lower `medial` heads framing a flat distal tendinous sheet above the elbow—never a uniform cylindrical sausage arm).
- **Elbow hinge (`olecranon` & `cubital fossa`):** Distinct posterior bony `olecranon` point flanked by medial/lateral humeral epicondyles in both `Rest` and `120°` flexion, paired with a clean anterior `cubital` skin crease (`0` pinched flat ribbon fold).
- **Forearm taper & `33% / 67%` pronation/supination twist:** High proximal muscle mass (`brachioradialis` crest wrapping over the lateral elbow, dorsal `extensor` group, volar `flexor/pronator` belly, subcutaneous posterior `ulnar furrow` from olecranon to wrist) tapering smoothly into a tendinous distal wrist shaft, driven identically in Cycles pose previews and UE5 runtime by `lowerarm_twist_01/02` (`~33% / 67%` twist distribution, plus `upperarm_twist_*`, `thigh_twist_*`, `calf_twist_*`—`0` candy-wrapper wrist pinch).
- **Thigh (`quadriceps`, `adductors`, `hamstrings`):**
  - Gentle forward-convex femur bow in `90°` profile (never straight vertical pipe legs).
  - Sweeping anterior/lateral `quadriceps` (`rectus femoris`, broad lateral `vastus lateralis` bounded by the `iliotibial` tract groove, and lower-positioned medial `vastus medialis` teardrop just above the medial patella).
  - Clean oblique `sartorius` and upper-medial `adductor` contour (full natural inner-thigh contact softness on `M100`/`F100` without fused midline Meshy webbing).
  - Paired posterior `hamstring` columns separating cleanly above the back of the knee.
- **Knee hinge (`patella`, `popliteal fossa`) & `-118°` `DeepSquat` RBF:**
  - Sculpted shield-shaped `patella` (kneecap), patellar ligament, slight infrapatellar fat pads, tibial tuberosity, and medial femoral/tibial condyle breadth in front; tendon-framed `popliteal` diamond behind.
  - Shipped **Pose-Space RBF knee corrective morph** (`rbf_knee_squat_l/r`) spreading compressed posterior calf and hamstring soft tissue laterally at `-118°` `DeepSquat` so thick `M100`/`F100` legs compress like real flesh instead of self-intersecting.
- **Lower leg (`calf`, `shin crest`, `Achilles`):**
  - Asymmetric `gastrocnemius` bellies (**high lateral head vs. fuller, slightly lower-hanging medial head**) sitting over the longer `soleus` muscle.
  - Crisp subcutaneous **anterior tibial shin crest** sweeping slightly medially down the front of the leg alongside the anterolateral `tibialis anterior`/`peroneal` muscle plane.
  - Tapering **Achilles tendon** cord flanked by clear hollow grooves behind both ankle bones, inserting cleanly into the posterior `calcaneus` heel.

### 4.7 Hands, wrists, ankles, and feet (`30-bone` extremities)

- **Wrists, palms, thumbs, and fingers (`30-bone` `.dna` hand):**
  - **Wrist & metacarpus:** Distinct distal dorsal `ulnar styloid` bump and `radial` breadth (`0` dislocated wrist knobs under twist), subtly convex dorsal metacarpal arch with fanned extensor tendons leading to the four `MCP` knuckle hills, and fleshy palmar `thenar` (thumb eminence), `hypothenar` (pinky side), and distal metacarpal pads divided by natural palmar flexion creases.
  - **Bidirectional extremity fullness:** Exclude webbed inter-digit Meshy triangles from raw surface snapping, and propagate forearm-to-fingertip thickness smoothly from measured donor wrist and palm breadths using **bidirectional (`< 1.0` slender slimming to `> 1.0` heavy fullness) local bone-perpendicular radial scaling + outward surface-normal soft-tissue offset** while keeping phalanx pivots aligned to `.dna` joints.
  - **Exact `.dna` thumb opposition & phalanx detail:** Read `thumb_01..03` carpometacarpal curl/opposition axes directly from the conformed `Body.dna` rest matrices (thumb rotated `~45°–60°` out of the palm plane so its pad opposes the index/middle fingers—never guessing world Euler angles that mash an un-opposed thumb beside the index finger). Preserve clean inter-digital web slopes, proximal → middle → distal phalanx taper, dorsal `PIP`/`DIP` knuckle skin creases, fleshy volar fingertip pads, and crisp recessed nail beds/cuticles. Verify cold on `1:1` `Rest`, `FistClench30`, and `WeaponGrip30` renders.
- **Ankles, heels, arches, soles, and five toes:**
  - **Asymmetric ankle `malleoli`:** **Medial tibial malleolus sits higher and more anterior; lateral fibular malleolus sits lower and more posterior**—never level symmetric sphere bumps!
  - **Heel, arch & instep:** Projecting weight-bearing `calcaneus` heel pad in `90°` profile, elevated **medial longitudinal arch** contrasting with the grounded lateral fifth-metatarsal border, sloping dorsal instep (`extensor` tendon hints on lean builds, fuller dorsal cushion on `F100`), and bidirectional `< 1.0` to `> 1.0` breadth scaling matching the calf/ankle.
  - **Grounded sole & five separated toes (`Z = 0`):** Heel pad, lateral border, ball of the foot, hallux (big toe with distinct `IP` joint and broader nail bed), and toes `2–5` (stepping down cleanly in length and width with open inter-toe crevices and crisp nail beds—`0` melted blob mittens) sit **planted level on `Z = 0`** (`1D` `ΔZ = 0` sole contact with horizontal `X/Y` free to slim or widen naturally).
