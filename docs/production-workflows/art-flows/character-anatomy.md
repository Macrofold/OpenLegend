# Character anatomy: universal, sex-frame, build-archetype, and regional sub-anatomy guide

This guide owns **Level 3A** of the [art workflow](README.md): the anatomical, sculptural, shading, and deformation rules for 3D human bodies and heads targeting **Unreal Engine 5 (`UE 5.8`)**.

Read **§1 (All human bodies)** for every character task, then load **only** the matching foundation (**§2 Masculine vs. Feminine**), build archetype (**§3 Slender / Muscular / Midpoint / Heavy**), and anatomical sub-regions (**§4 Faces & Eyes · Neck & Clavicles · Shoulders, Axillae & Pose-Extreme Flesh · Hands & Feet · Pelvis & Undergarments**).

- **Engine vs. bundled-world boundary:** This page defines engine-neutral 3D human anatomical craft and UE5 technical execution. Specific world appearance controls, age anchors, stature intervals, and cultural baseline-coverage choices live in the selected world's profile ([Bundled human appearance](../../worlds/base/people-appearance.md)).
- **Companion technical procedures:** [Meshy-to-UE5 Tier 3](meshy-to-ue5-transfer.md#tier-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig) owns `.dna` skeleton / `875`-bone facial rig synchronization; [People built from parts](people.md) owns modular recipe assembly; [Body reference families](body-reference-family.md) owns multi-build `(M, F)` grid compilation and the `person-transfer.py` CLI runbook.

---

## 1. Universal principles for ALL human bodies (any sex, frame, age, or build)

1. **Whole-person build coherence (zero disconnected heads or frozen extremities):**
   - A physique variation (`muscleMass`, `fullness`, `breadth`, `adultAgeYears`) is complete **only when the entire person changes coherently together**: facial/submental/scalp soft tissue, neck, clavicles/shoulders, chest, abdomen, back, pelvis/glutes, upper/lower limbs, wrists/hands/fingers, and ankles/feet/toes.
   - Never leave a lean `0%`-fullness chiseled face or skinny stock MetaHuman doll hands/feet attached to a heavy `100%`-fullness torso, and never leave oversized neutral paddle hands/feet on a slender `0%`-mass frame.
2. **Muscle relief emerges naturally from `muscleMass × fullness` (no separate "definition" slider):**
   - Lean builds reveal crisp muscle bellies, tendon cords, and skeletal landmarks; increasing `muscleMass` enlarges muscle volumes and deepens inter-muscular grooves; increasing `fullness` adds subcutaneous adipose that rounds silhouettes and softens surface grooves naturally. Never flatten a lean sculpt to fake softness, and never stamp sharp six-pack normal maps onto a high-fullness abdomen.
3. **Assembly seams and blend zones are never landmark-erasure zones:**
   - Mesh and UV boundaries—especially the `headSkin ↔ bodySkin` collar seam near the clavicles/suprasternal notch, plus wrist, ankle, and pelvic boundaries—must weld at **`0.000 mm` positional gap with continuous cross-seam normals, identical `8`-influence bone weights, and matched low-frequency skin tone** while **preserving 100% of sculptural relief, normal detail, and cavity shading right across both sides of the seam**.
   - Never run wide multi-ring Laplacian smoothing or wide cavity/normal fades across a seam (which erases clavicles and sternocleidomastoid cords), and always preserve **intermediate anatomical inflections** (such as a neck indenting narrower below full jowls before flaring into trapezius and acromion) rather than interpolating a featureless cone.
4. **Complete underlying anatomy beneath separate, non-indenting baseline coverage (`compress_under_briefs = 0.0`):**
   - Retain a complete, smooth, non-explicit bare pelvis, two full top-to-bottom rounded gluteal domes, and complete bare chest anatomy on `bodySkin` underneath separate `1.5–2.5 mm` woven-linen baseline coverage (`MM_Cloth`, unaffected by skin tinting and swappable via `hiddenRegions` / Mutable `Clip Mesh With Mesh`).
   - Keep all **6 garment-driven `bodyCompression` morphs** (`compress_waist_belt`, `compress_chest_corset`, `compress_calf_boot`, `compress_cuff_wrist`, `compress_thigh_tuck`, `hat_hair_flatten`) at **`0.0`** when bare or wearing baseline coverage. Author `bodyCompression` strictly for outer clothing/armor using gentle `2–5 mm` inward surface-normal displacement scaled by `fullness`, with `≥ 4–6 cm` smooth interior feathering and `0.000 mm` drift outside the target zone ([Modular wardrobe §5](wardrobe.md#5-garment-driven-body-compression-morphs)).
5. **Physiological UE 5.8 Substrate skin shading & whole-body chromaticity harmony:**
   - Feed split `2K–4K` Head and Body `BC7`/`BC5` maps into shared UE5 **Substrate / Subsurface Profile** skin (`MM_CharacterSkin`): dielectric `Specular = 0.50` (`F0 ≈ 0.035–0.04`), dual-lobe specular sheen matched across Head and Body (never dry chalk or oiled plastic), physiological Burley SSS (`~0.18–0.30` on torso/limbs vs. thin ear/nostril scatter up to `1.0`, calibrated in `L_CharacterStudio` so muscle grooves stay as crisp as Cycles without waxy orange blur), balanced anatomical sulcus `Cavity` (`~[0.52, 1.0]`), and subtle cellular micro-pore **Detail Normals** (never Gaussian white-noise grit).
   - Bake Body `4K` maps directly from each build's clean 3D donor **preserving broad painted anatomical value gradients** (`0` `albedo / blur_512` wipeout), and harmonize hands, fingers, feet, toes, covered pelvis, and neck-collar chromaticity/luminance seamlessly with forearm, shin, torso, and Head maps (`0` pale ghost extremities).

---

## 2. Sex- and frame-specific body foundations (masculine vs. feminine)

`masculine` and `feminine` body bases share identical engine architecture (`LOD0` morph decomposition, `8`-influence `USkeleton` conventions, Master Materials, `garment-fit.py` / Mutable descriptors), while **never sharing hardcoded offsets, world-meter bands, or non-uniformly stretched geometry**. Author each foundation from its own approved 2D turnaround references and 3D donors.

### 2.1 Masculine adult body foundation

- **Skeletal & muscular architecture:** Wider biacromial shoulder and clavicular span tapering to a narrower iliac/pelvic girdle; broad flat sternal and clavicular pectoralis major plates; higher waist-to-hip ratio; prominent trapezius, latissimus, forearm extensor, quadriceps tear-drop (`vastus medialis`), and tibial shin landmarks.
- **Pectoral response across `(M, F)`:** On slender `M000-F000`, pectorals flatten cleanly into a bony sternum without carved cleavage trenches; on `M100-F000`, thick sternal/clavicular muscle slabs form a crisp median sulcus; on high-fullness `F100`, subcutaneous adipose adds natural lower-outer pectoral fullness and soft inferior fold hang without turning into conical or spherical feminine breasts.
- **Baseline coverage & pelvic contour:** High-cut fitted woven-linen briefs (or brief-cut loincloth) sitting at the iliac line in back and tucked cleanly into the sub-belly crease beneath any `F > 0` belly overhang in front—leaving upper thighs, hip flexors, and lower glutes clear, tension-bridging the posterior intergluteal cleft (`≤ 2–3 mm` soft shadow dip), and following a smooth, rounded non-explicit masculine lower-cup front contour (`0` flat neuter saddle, `0` pointy profile spout).

### 2.2 Feminine adult body foundation

Apply every structural lesson from the masculine transfer so zero historical mistakes repeat on the feminine grid:

- **Skeletal & soft-tissue architecture (zero scaled-masculine or stock-preset shortcuts):** Narrower biacromial shoulder span relative to iliac/trochanteric hip breadth, shallower ribcage anteroposterior depth, higher natural waist break, smoother iliac-to-greater-trochanter lateral curve, fuller anterior/lateral thigh and gluteal subcutaneous distribution, and more slender wrist/ankle/neck columns. Never derive a feminine foundation by non-uniformly scaling a masculine mesh or silently substituting an unapproved stock MetaHuman preset (`Vivian`).
- **Dual-component chest & mammary mechanics:**
  - Distinguish underlying ribcage/pectoralis structure (`breadth`, `muscleMass`) from mammary soft-tissue volume, projection, lateral pitch, and gravity hang (`fullness`, `chestVolume`).
  - **Pin discrete UV and topological landmarks** (`nipples/areolae`, `inframammary fold`, `sternal notch`, `clavicles`, `umbilicus`) to consistent canonical vertices across all `(M, F)` supports, and commission dedicated **`Stage C` `F050` midpoint 3D donors** whenever mammary or abdominal vertical gravity drop between `F000` and `F100` would cause linear blend ghosting.
  - Use **mesh-to-mesh surface correspondence** across the chest—never 1D cylindrical/radial torso raycasts, which bridge or crush the sternal cleavage between the breasts.
- **Two-piece baseline coverage (`bra` + `briefs`) & bare-chest integrity:**
  - Segment both `bra` (band, cups, shoulder straps) and `briefs` rims on the 3D donor, fit separate canonical woven-linen `bra` and `briefs` meshes (`1.5–2.5 mm` thickness) with **one-sided outer tension bridging** across both the **anterior sternal cleavage** and **posterior intergluteal cleft** (`cloth >= bare_skin + 1.5–2.5 mm`, matching 2D fabric tension rather than shrink-wrapping cloth into skin cracks).
  - Derive hidden bare `bodySkin` strictly inside the segmented `bra` and `briefs` rims (`0 mm` dilation onto exposed skin) so unmasked bare clay retains **two complete, naturally separated rounded breasts and two complete rounded gluteal domes** (`0` flattened "uniboob" bare shelf under the bra, `0` horizontal perineal craters).
  - Conform `Body.dna` (`342` bones + RBF helpers + pectoral/chest helper joints) and align `FACIAL_L/R_Eye` (`<= 0.10 mm`) directly to the measured feminine `LOD0` neutral geometry in one shared rest frame.

---

## 3. Build-archetype guidance (`Slender`, `Muscular`, `Midpoint`, `Heavy`)

### 3.1 Slender / low-mass lean builds (`M000-F000`)

- **Skeletal and tendinous readability:** With minimal muscle mass and minimal fat, anatomical believability comes from **bony and tendinous landmarks**: crisp clavicular S-curves, supraclavicular and suprasternal hollows, flat bony sternum (**never** carve artificial deep pectoral cleavage grooves where muscle bellies are thin), subtle lower rib/costal-arch hints, anterior superior iliac spines, scapular spines, distinct kneecaps (`patellae`), sharp tibial shin crests, ankle `malleoli`, and Achilles/sternocleidomastoid tendons.
- **Bidirectional `< 1.0` extremity slimming:** Propagate wrist, palm, finger, ankle, and foot dimensions **downward (`< 1.0`)** in local bone-perpendicular frames from measured donor breadths—never clamping extremity scales at `>= 1.0` stock neutral, which leaves oversized clown hands and feet on slender limbs.
- **No world-axis waist crushing:** Never multiply world `X` coordinates to force a narrower waist (which caves in the ribcage and starves the neck); register directly to the approved `M000-F000` 3D donor.

### 3.2 High-muscle builds (`M100-F000` lean muscular vs. `M100-F100` strong and full)

- **Continuous trapezius-to-neck flare:** Heavy musculature thickens the upper trapezius, `sternocleidomastoid`, nape, and lower-jaw `masseter` together—never clamp `headSkin` mid-throat, which leaves a narrow cylindrical neck sitting abruptly on wide horizontal shoulders.
- **`M100-F000` vs. `M100-F100` surface character:** `M100-F000` carries deep muscle-belly sulci (`linea alba`, serratus/intercostals, triceps horseshoe, recessed spinal furrow between thick erector columns). `M100-F100` ("powerlifter / strongman" build) retains massive underlying shoulder, chest, arm, and thigh volume covered by a smooth, heavy subcutaneous adipose layer—**never** wire `M050-F000`'s or `M100-F000`'s cut six-pack normal map onto `F100` builds in Unreal Mutable (`CO_HumanBase` must switch/blend per-build `4K` Body normal and albedo maps alongside geometry morphs).

### 3.3 Moderate-fullness midpoints (`F050`)

- **Gravity landmark shift requires real `Stage C` 3D donors:** Between lean `F000` and overhanging `F100`, soft-tissue landmarks (`nipples/areolae`, `pectoral/inframammary folds`, `umbilicus`, `sub-belly crease`) drop `~4–6 cm` vertically. Pure `0.5 × (F000 + F100)` vertex/texture averaging creates double ghost nipples and sagging chest flaps.
- **Clean solution (zero fake Gaussian midpoints):** Commission dedicated `Stage C` Meshy 3D donors from the approved `F050` 3-view turnaround sheets and solve them with pinned UV landmarks—never fake `F050` by lowering `F100` blend weights (`0.20–0.36`), stamping Python Gaussian belly bumps, or box-blurring chest albedo/normal maps.

### 3.4 High-fullness / heavy builds (`F100`)

1. **Authentic 3D cross-sections (`M000-F100` pear vs. `M100-F100` broad heavy):** An un-muscled heavy build (`M000-F100`) naturally carries wider lower-hip/flank adipose spread relative to narrow shoulders than a muscular build (`M050-F100` / `M100-F100`). Never enforce synthetic cross-build waist inequalities (`waist(M000-F100) < waist(M050-F100)`) or squash world `X` without `Y` (which crushes round bellies into narrow deep torpedoes).
2. **Natural head-to-body proportion on `F100` (avoiding both `"pumpkin-head"` bloat and `"pinhead"` freeze):**
   - _Why both naive extremes fail:_ Raw un-normalized Meshy donors drift `+15%–22%` in overall skull scale (bloating eye sockets away from `FACIAL_L/R_Eye` bones), whereas freezing `100%` of the upper cranium/scalp at `0.000 mm` lean neutral width leaves an `8.5+`-head-tall tiny dome perched on a massive `F100` neck and shoulder girdle.
   - _Balanced anatomical rule:_ Normalize donor cranial drift first, hold core sensory identity landmarks (interpupillary/eye-socket apertures, nasal bridge, mouth) crisp, and allow **both** (a) a smooth `360°` outward surface-normal subcutaneous scalp/temple/occipital soft-tissue envelope (`~4–7 mm` on `F100`) blending seamlessly into full buccal cheeks, jowls, a rounded downward-and-forward submental double-chin pad, and a thick neck/nape column, **and** where needed for whole-figure proportion (b) a subtle coupled uniform `head`-complex fullness scale (`~+3%–5%` at `F100`) applied identically to head vertices, eyeballs, teeth, and `FACIAL_*` bone pivots in lockstep (`<= 0.10 mm` eye-pivot sync preserved so `Blink` and `Eye Gaze` stay watertight).
3. **Sub-belly panniculus overhang spilling _over_ the tucked anterior waistband:**
   - On `F100` (and `F050` where overhanging), real soft belly tissue drapes downward over the front elastic/tie line of briefs or low-waisted trousers.
   - Seat the anterior `linenBriefs` waistband loop **down inside the sub-belly crease** (matching the 2D target and `Stage-B`/`Stage-C` donor garment rim) with one-sided outward skin clearance (`cloth >= bare_skin + 1.5 mm`, gated by a front/`3/4` camera-ray visibility check)—**never** pull the underpants waistband high up over the front of the belly dome, and **never** let cloth slip _behind_ the overhanging belly skin into a U-shaped bare-skin crater.
4. **Pose-extreme soft-tissue drape (`F100` raised arms & deep squats):**
   - When `F100` arms lift (`90°`–`150°`), lateral pectoral/axillary/latissimus adipose hangs and transitions softly rather than carving a rigid sharp V-indent; when knees flex `-118°` in `DeepSquat`, thick posterior calf and hamstring tissue compresses laterally/tangentially via smooth Pose-Space RBF corrective morphs rather than slicing through itself.

---

## 4. Regional sub-anatomy deep dives

### 4.1 Faces, heads, and eyes

- **Sculpted 3D clay relief:** Every person's face must read clearly in untextured bare clay (`2.1–4.0 cm` nose projection ahead of the cornea, sculpted brow ridge, eyelid thickness, philtrum, lips, cheekbones, jaw angle, and ear pinnae; mesocephalic cranial depth-to-width `~1.25–1.32`). Never accept a face painted onto a smooth egg or filter a valid head through synthetic round-skull bounding-box ratios.
- **Orthogonal facial controls:** Facial identity (`facePresets` / `canonicalHeadSource`), local facial sliders (`jawWidth`, `noseBridge`, `eyeAperture`), apparent age, and `(M, F)` physique soft-tissue fullness act orthogonally without overwriting one another.
- **Eyes, brows, and lashes (`100%` verbatim fidelity):**
  - Align `FACIAL_L_Eye` and `FACIAL_R_Eye` rest bone heads within **`<= 0.10 mm`** of measured eyeball geometric sphere centers (`Slot 3`/`Slot 4`) and eyelid/lip `FACIAL_*` bones within **`<= 1.0 mm`** of rim landmarks, verifying `1:1` `Facial Blink` (clean lid seal, zero accordion crumpling) and `Eye Gaze ±15°` (zero cheek/lid clipping) in Cycles across neutral and `F100` builds.
  - Keep natural off-white sclera (`~0.80–0.85` albedo—never procedurally darkened to muddy grey), crisp iris color (`IrisTint = (1, 1, 1)` default in UE5 `MM_Eye`), and `100%` intact painted/Groom eyebrow hairs and lash lines (never erased by procedural freckle/dark-dip filters).

### 4.2 Neck, throat, and clavicles

- **Full-column neck transition:** In UE5 MetaHuman topology, `headSkin` reaches down to the **clavicles and suprasternal notch (`~1.65 m`)**. Always solve `(M, F)` neck, `sternocleidomastoid`, nape, and collar morphs smoothly across the **entire anatomical neck column** down into `0.000 mm` welded position and normal continuity at the `bodySkin` collar—never clamp `headSkin` at a low `8`-hop mid-throat ring (which chokes a skinny cylinder onto a wide `M100`/`F100` torso shelf).
- **Visible clavicles & throat pit:** Preserve the 3D clavicular S-curve, suprasternal jugular notch, acromioclavicular prominence, and sternocleidomastoid V-cords in both `LOD0` clay geometry and `4K` normal/cavity maps across lean and muscular builds (softening naturally—never vanishing into a featureless rubber tube—as `fullness` increases).

### 4.3 Shoulders, axillae, and flesh deformation at pose extremes (`90°` and `150°`)

Standard 8-influence Linear Blend Skinning (`LBS`) alone cannot model human shoulder biomechanics at `90°` T-pose and `150°` overhead reach: too much `upperarm` weight on the lateral chest drags ribs outward into **"bat-wing" webbing**, while horizontal world-`Z` weight stripping (`z < ua_z - 7 cm`) snaps a **razor-sharp diagonal shear crease** across the `pectoralis major` and caves in the deltoid saddle.

Studio-grade UE5 flesh deformation combines **four layers working together**:

1. **Physiological `~2:1` scapulohumeral bone rhythm:** Above `~30°` arm abduction, elevate `clavicle_l/r` `~1°` for every `2°` of `upperarm_l/r` elevation (up to `~25°–32°` clavicle lift at `150°` overhead) so the acromion rises toward the neck rather than hinging the humerus inside a frozen shoulder socket.
2. **Tight lateral-ribcage anchor + geodesic axillary weight falloff (`0` world-`Z` cliffs):** Keep lateral ribcage vertices below the axillary fold firmly anchored to `spine_03/04` while blending `upperarm_*`, `upperarm_twist_*`, `clavicle_*`, and `pectoralis_*`/`latissimus_*` helper influences along **smooth topological/geodesic muscle-insertion boundaries**.
3. **Matched `90°` & `150°` 2D pose references + shipped Pose-Space RBF (`Pose Driver`) corrective morphs:**
   - Because A-pose 3D donors never show overhead muscle contraction or axillary fat settle, generate matched-stature 2D orthographic `Front`/`Back` pose references (`90°` horizontal T-pose and `150°` overhead reach) for contrasting builds (`M000-F000`, `M050-F000`, `M100-F000`, `M100-F100`) to guide **qualitative contour shape** (contracted upper deltoid/trapezius dome, tucked/hollowed lean axilla vs. soft heavy `F100` axillary hang, taut armpit-to-waist flank line).
   - Author smooth **Pose-Space RBF corrective morph targets** (`rbf_arm_raise_90_l/r`, `rbf_arm_overhead_150_l/r`) driven by swing/twist joint quaternions in UE5 `ABP_Body_PostProcess` (`Pose Driver`), and **evaluate those exact shipped RBF morphs live** in Blender Cycles motion boards (`Gate 1 Board 6`) as well as UE5 runtime (`0` unshipped offline render hacks).
4. **Dynamic tangents & un-crushed axillary maps:** Enable UE5 GPU SkinCache `RecomputeTangents` on `LOD0` skin so stretched underarm normals re-orthogonalize cleanly under Substrate SSS, and keep baked axillary `Cavity` (`≥ 0.55`) and `BaseColor` free of crushed black A-pose shadow triangles that look like dark stretched webbing when the arm lifts.

### 4.4 Hands, wrists, ankles, and feet (`30-bone` extremities)

- **Continuous forearm-to-fingertip and calf-to-toe fullness:** Exclude webbed inter-digit Meshy triangles from raw surface snapping, and propagate extremity thickness smoothly from measured donor wrist, palm, ankle, and instep breadths using **bidirectional (`< 1.0` and `> 1.0`) local bone-perpendicular radial scaling + outward surface-normal soft-tissue offset**—holding plantar soles flat on `Z = 0`, inter-digit gaps open, nail beds crisp, and phalanx pivots aligned to `.dna` finger/toe joints.
- **Exact `.dna` thumb opposition & forearm twist chains (`33% / 67%`):** Read `thumb_01..03` carpometacarpal curl/opposition axes directly from the conformed `Body.dna` rest matrices (never guessing world Euler angles, which mash an un-opposed thumb beside the index finger) and drive `lowerarm_twist_01/02` (`~33% / 67%` of hand pronation/supination, plus `upperarm_twist_*`, `thigh_twist_*`, `calf_twist_*`) identically in standalone Cycles pose checks and UE5 runtime (`0` dislocated ulnar wrist knobs). Verify on `1:1` `FistClench30` and `WeaponGrip30` renders.

### 4.5 Pelvis, glutes, and baseline undergarment clefts

- **`0 mm` outward exclusion dilation:** Stop donor garment exclusions at the **exact segmented `donorGarmentRim`** so lower abdominal overhang, hip flexors, inguinal creases, and lower gluteal folds retain `100%` donor-sculpted volume right up to the cloth edge.
- **Mesh-to-mesh garment fit & cleft tension bridging (`linen_briefs.py`):** Snap canonical coverage loops to `donorGarmentRim`, project convex cup/hip panels onto symmetrized donor garment triangles (`1.5–2.5 mm` sleek ease), solve a one-sided outer tension bridge across the narrow intergluteal cleft (`0` generator wedgies, `0` winged `+7 mm` hip-horn domes), transfer lockstep `bodySkin` `8`-influence weights (`0` world-`Z` `thigh_*` stripping that lifts rear brief fins in `SplitLunge`), and derive smooth `2–3 mm` inset bare `bodySkin` inside the rim preserving two complete rounded gluteal domes.
