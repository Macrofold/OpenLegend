# Make a person from a selected concept

**Accepted for the first family pilot.** The Human Developer accepted the [character and wardrobe feature spec](../../projects/people-from-parts-feature-spec.md) and [technical design](../../projects/people-from-parts-tech-design.md), and authorized the [adjustable-people proof](../../../art-direction/studies/2026-11-05-adjustable-people-proof/README.md). Routine character production requires a qualified body, rig, and modular parts library through the [people build gate](../../maintainers/art/people.md). A concept-only request ends at its selected drawing.

This **Level 3B** procedure turns an approved character concept or description into a **reusable appearance recipe**: separate editable anatomy, head/face, hair/facial hair, baseline coverage, and removable modular garments sharing a canonical **Unreal Engine 5 (`UE 5.8`)** skeleton. Changing a character's coat or armor leaves their face, body build, and animations untouched, and a second character of different build can equip the same coat automatically.

**Companion layers (load as needed, never duplicate inline):**

- **Anatomical, sex/frame, build-archetype & regional sub-anatomy rules:** [Character anatomy](character-anatomy.md)
- **UE5 MetaHuman topology, `.dna` skeleton & `875`-bone facial rig transfer:** [Meshy-to-UE5 Tier 3](meshy-to-ue5-transfer.md#tier-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig)
- **Multi-build `(M, F)` grid authoring, compilation & `person-transfer.py` CLI:** [Body reference families](body-reference-family.md)
- **Clothing, footwear, cloaks, 30-bone gloves & armor:** [Modular wardrobe](wardrobe.md)
- **File schemas & world control definitions:** [Family authoring contract](../../projects/people-from-parts-authoring-contract.md) and [Bundled human appearance](../../worlds/base/people-appearance.md#control-definitions)

---

## Prepare the family once

Before building individual characters or outfits at scale, author and lock each canonical body foundation (`masculine`, `feminine`, and staged age anchors) once:

1. **Pin canonical sources and world controls:** Start from the selected world's art direction and [appearance profile](../../worlds/base/people-appearance.md). Pin the active family revision, SHA-256 allowlist (`authoritativeUe5Sources`), and `forbiddenInputs` in [`foundation-sources.json`](../../../scripts/art/person_transfer/foundation-sources.json) (`activeBodyFamily`) so all downstream CLIs validate provenance automatically via `people.validate_body_family()`. Preserve identical `LOD0` vertex correspondence, UVs, and ordered collar seams across every physique (`muscleMass`, `fullness`, `breadth`), age, and [`bodyCompression` morph target](wardrobe.md#5-garment-driven-body-compression-morphs) (`compress_waist_belt`, `compress_chest_corset`, `compress_calf_boot`, `compress_cuff_wrist`, `compress_thigh_tuck`, `hat_hair_flatten`). Muscle relief follows naturally from `muscleMass × fullness` with no separate definition slider.
2. **Synchronize `LOD0` geometry, `.dna` rig, facial pivots, and UE5 shaders in one native rest frame:** Follow [Meshy-to-UE5 Tier 3](meshy-to-ue5-transfer.md#tier-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig) and [Character anatomy](character-anatomy.md):
   - Transfer the pinned `canonicalHeadSource` (`0.000 mm` neutral parity, verbatim `4K` painted brows/lashes/eyes/teeth, `<= 0.10 mm` `FACIAL_L/R_Eye` pivot-to-eyeball alignment) and all 9 `(M, F)` `LOD0` body builds (including `Stage C` midpoint donors where landmarks drop vertically) onto the neutral UE 5.8 `LOD0` containers in **one shared native rest frame** (`0.000 mm` shared `root..head` bone rest-matrix parity across `342`-bone `Body.dna` and `875`-bone `Face_Archetype_Skeleton`, `stature` applied strictly once at actor level).
   - Deliver **whole-person `(M, F)` coherence** across every build—coherent cheek/jowl/masseter/submental/scalp/neck soft tissue welded `0.000 mm` to the body collar, visible clavicles, bidirectional bone-radial hand/finger/foot fullness, shipped **Pose-Space RBF (`Pose Driver`)** shoulder/knee correctives, split `4K` `BC7`/`BC5` **Substrate** skin maps (`MM_CharacterSkin`) + `MM_Eye` + optional modular **Groom** hair (`None`/bald default for body reviews), and sleek `1.5–2.5 mm` multi-build woven-linen [baseline coverage](../../worlds/base/people-appearance.md#baseline-coverage) (`compress_under_briefs = 0.0`) over complete underlying bare pelvis/glutes/chest anatomy.
3. **Hard Blender Cycles `Gate 1` sign-off before any wardrobe or UE 5.8 cutover (overrides `1:00–8:00 AM` quiet hours):**
   - Inspect all 9 finished whole-person builds, bare/covered pelvis integrity, all 6 `bodyCompression` morphs, and held-out dynamic poses (`90°` T-pose, `150°` overhead reach, `DeepSquat`, `SplitLunge`, `30`-bone `FistClench30`/`WeaponGrip30`, `Facial Blink`, `Eye Gaze ±15°`, `Head Turn/Nod`) cold in **matched Blender Cycles** (`0%` aspect squish) beside the 2D targets.
   - Stop for **explicit Human Developer approval** before authoring or refitting any modular garment or running UE 5.8 look-dev calibration. Afterward, calibrate UE 5.8 shaders, SSS radius, studio lighting, and `12°–16°` telephoto cameras to match Cycles rather than distorting approved assets.
4. **Prepare reusable fit supports and Mutable volumes:** Author smooth dress-form `fitSurfaces`, `bodyCompression` descriptors, and watertight solid Mutable `Clip Mesh With Mesh` proxy volumes as the first outfit requires, qualifying them across contrasting builds before admitting parts to the shared library.

---

## From a description to separate parts

1. **Brief and concepts:** Extract authored appearance facts (stature in metres, apparent age, build, signature facial/hair features, clothing layers, closures, held items, and motions) under the world's art direction. Offer `3` concept directions on the full path when no approved visual source exists, or start directly from a supplied character sheet.
2. **Construction sheets:** Prepare clean orthographic views of the person in [fitted baseline undergarments](../../worlds/base/people-appearance.md#baseline-coverage) (`Front`, unobstructed `90° Side`, `Back` on a shared floor line and scale bar), close-up neutral face/scalp views, and ordered two-set (`Set A` on-body → `Set B` isolated + macro) construction sheets for each removable wearable piece ([Modular wardrobe §2](wardrobe.md#2-generate-two-ordered-reference-sets-per-wearable)).
3. **Body and face first:** Select the matching canonical base (`masculine` or `feminine`), dial continuous `(muscleMass, fullness, breadth, stature)` controls against the sheet, and fit facial identity via `facePresets` + local controls—or transfer a distinctive sculpted/generated head onto the canonical `LOD0` head layout while preserving the shared neck ring, `FACIAL_L/R_Eye` (`<= 0.10 mm`) eye/lid rig, and expression topology ([Character anatomy §4.1](character-anatomy.md#41-faces-heads-and-eyes)). If a character's anatomy exceeds the family's qualified envelope, save the closest fit and report uncovered landmarks to the Human Developer.
4. **Hair, brows, and beard:** Fit sculpted hair locks, **UE5 Groom** strands, or anisotropic hair cards to the canonical scalp, providing `hat_hair_flatten` crown compression for headwear while keeping exposed fringe intact and restoring full volume when bareheaded. Rig long braids or ponytails with dedicated secondary bones or Chaos simulation. Keep hair, beard, brow, skin, and iris pigment independent.
5. **Modular wardrobe:** Reuse compatible library wearables or author new pieces through [Modular wardrobe](wardrobe.md) (`Set B` Meshy `4K` 3D donor → clean quad retopo + native `0 mm` `EMIT`/`MikkTSpace` bake → `garment-fit.py` / Unreal Mutable binding, `bodyCompression`, and `hiddenRegions`).
6. **Assembly and handoff:** Evaluate body, face, hair, materials, active `bodyCompression` morphs, fitted wearables (in strict inner-to-outer `layerOrder`), and `hiddenRegions` / Mutable `Clip Mesh With Mesh` masks, then export for Unreal Interchange and archive each modular part separately from assembled witnesses.

---

## Match components before assembly

Approve underlying anatomy before dependent garments, and facial bone structure before hair/beards. Inspect each component alone and assembled using the [two-tier matched-scale comparison loop](README.md#matched-scale-comparison):

| Component               | Required cold visual & structural checks                                                                                                                                                                                                                                                                    |
| ----------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Covered body**        | `Front`, unobstructed `90° Side`, `Back` silhouette; head-to-body ratio; visible clavicles & full neck transition; discrete 3D/UV landmarks (`nipples/areolae`, `umbilicus`); coherent extremity fullness; `F100` sub-belly overhang spilling _over_ tucked briefs; tension-bridged gluteal/sternal clefts. |
| **Face & eyes**         | Bare-clay + PBR `Front`, `90° Profile`, `3/4` skull/brow/nose/lip/jaw relief (`2.1–4.0 cm` nose projection; beard volume never substitutes for jaw bone); clean `~0.82` off-white sclera, intact brows/lashes, watertight `Facial Blink` & `Eye Gaze ±15°`.                                                 |
| **Hair, beard & brows** | Hairline, parting, root seating, lock silhouette, asymmetry, Groom/card shading under Lumen, and clean `hat_hair_flatten` tuck/restore under headgear without ear clipping.                                                                                                                                 |
| **Each wearable**       | Slim `1.5–3 mm` ease matching `Set A`; donor-transferred folds, quilting, and weave/patina; connected flush straps/buckles/clasps; pre-unwrapped boot cuffs; pose-registered 30-bone fingers/thumbs; split-normal lip returns; `0` motion bat-wings or plate warp.                                          |

### Generated guides and modular garments

- **Bodies & heads:** Follow [Meshy-to-UE5 Tier 3](meshy-to-ue5-transfer.md#tier-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig) and [Character anatomy](character-anatomy.md). MetaHuman is strictly an invisible topology/rig donor (`0` `import_from_template` PCA face overwrites, `0` stock preset identities, `0` global Laplacian body melts or world-box coordinate multipliers).
- **Wearables:** Follow [Modular wardrobe](wardrobe.md). Transfer every piece from a cold-audited `Set B` Meshy `4K` 3D donor onto clean quad topology rather than hand-carving garments in Python; a fused one-piece clothed character scan may serve only as a visual reference, never a modular deliverable.

---

## Motion, acceptance and preservation

- **Shared animations & dynamic physics:** Retarget locomotion (`Idle`, `Walk`, `Run`) and action clips onto the shared `USkeleton` via **Unreal IK Retargeter** / Control Rig ([Animation authoring](animation.md)), synchronizing `Head` (`CopyPoseFromMesh`) and garments (`LeaderPoseComponent`) to `Body`'s **post-RBF** pose (`Pose Driver` joint correctives, `ChaosClothAsset` single-sided sim proxies for cloaks/skirts, `RBAN` colliding armor plates, `AnimDynamics` straps).
- **Multi-build & live equip/unequip verification:** Exercise starting frames, slider endpoints (`M000`/`M100`, `F000`/`F100`), intermediate blends (`0.25`, `0.50`, `0.75`), and the target character through `Idle`, `Walk`, `Run`, `90°`/`150°` arm raises, `DeepSquat`, head turns under helmets, and 30-bone weapon grips in **Unreal Engine 5** (Lumen daylight/shade/firelight + Economical client tier) at both gameplay camera distance and `1:1` close crops. Swap and unequip every piece to prove `100%` anatomy, hair, compression, and underlayer restoration with zero holes.
- **Preservation:** Record candidate IDs, measurements, exact family/part/clip SHA-256 revisions, rights, provider spend, and consumer verification in the [study record](study-record.md), and publish each modular source and export outside Git via the [asset workflow](../../asset-workflow.md).
