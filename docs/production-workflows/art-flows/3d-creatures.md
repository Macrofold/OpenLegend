# 3D nonhuman creatures and animals

This page is a **Level-3 subject branch** under [3D models (Level 2)](3d-models.md) and the [universal art workflow (Level 1)](README.md). Load it **only** when creating, rigging, or reviewing a nonhuman animal, mount, ambient wildlife asset, or fictional creature (see the [reading guide](reading-guide.md)). Do **not** load human `character-anatomy.md`, `body-reference-family.md`, `wardrobe.md`, props, or environment pages for creature work.

---

## 1. Species biomechanics and compositional anatomy first

1. **Ground every creature—real or fantastical—in the functional biomechanics of its specific locomotive bauplan.**
   - Before generating views or sculpting, identify how _this exact creature_ stands, bears weight, breathes, bites/strikes, and propels itself: for example, which limb joints correspond to the **scapula/humerus, elbow, carpus/wrist, metacarpus, femur/stifle (knee), tarsus/hock (ankle), and phalanges/digits**, and whether the stance is **digitigrade** (walking on toes with raised wrist/hock), **unguligrade** (hoof-tip), **plantigrade** (full sole/heel), **avian/winged**, or **serpentine/multi-limbed**.
   - **Never force humanoid proportions, straight vertical pillar legs, or human knee/ankle bend directions onto a nonhuman skeleton.** Study skeletal + muscular anatomy of the target animal (or the real biological analog anchoring a fictional creature) and lock those exact joint heights and limb angles in the `Stage 1` brief and `Step 3` horizontal-ruler multi-views.
2. **Neutral symmetrical bind stance with clear air gaps.**
   - Author reference views and rest geometry in a **natural, balanced, bilaterally symmetric standing rest pose** (mouth slightly parted or cleanly closed without fused lip/fang webbing, tail extended gently behind in a natural curve without curling tightly against the flank, wings extended/spread cleanly if winged, clear daylight gap between left/right legs and under the chest/belly) so image-to-3D reconstruction and skin weighting never fuse inner thighs, ears, jaws, or toes.

### Part-by-part cold visual review checklist (all physical regions of the creature)

Inspect **every anatomical region** of the creature cold in bare clay (raking light, normal maps disabled) and PBR across `Front`, **true `90°` `Side`**, `Back`, `3/4`, `Top` (dorsal taper), and `1:1` head/foot crops:

1. **Skull, muzzle/beak, jaw hinge, teeth, eyes, and ears/horns:**
   - **Cranium & muzzle planes:** Distinct bony brow ridge, zygomatic arch, nasal bridge, and muzzle/snout volume tapering cleanly to nose pad or beak (`0` amorphous melted cone).
   - **Articulated lower jaw & oral cavity:** Separate lower mandible geometry/pivot hinged at the **true temporomandibular condyle** (in front of the ear canal, never mid-cheek!), with an enclosed inner mouth bag, distinct gums/tongue, and separated upper vs. lower fangs/teeth (`0` upper-to-lower tooth stalactite fusion when the jaw opens `35°–55°`).
   - **Eyes & eyelids:** Spherical eyeballs seated inside real upper/lower lid thicknesses and canthus corners (matching species skull placement—forward binocular predator vs. lateral herbivore sightlines—with wet Substrate/eye cornea specularity, never flat painted decals on smooth cheek clay).
   - **Pinnae (ears), horns, or crests:** Clean cupped inner ear concha with real rim thickness (or distinct horn growth rings seated into cranial bosses without melted skin putty).
2. **Cervical neck, throat, and shoulder/withers transition:**
   - Continuous muscular neck column linking occiput and throat into the **withers / dorsal scapular ridge** and sternum/brisket (`0` pinch ring or abrupt cylinder-stuck-into-barrel seam), preserving slack throat skin/dewlap or mane volume needed for deep head-down grazing/biting and head-up howling/rearing poses.
3. **Thorax (ribcage barrel), spine, and abdomen/flank:**
   - **Deep structural ribcage barrel** (widest/deepest behind the forelegs at the heart girth) transitioning cleanly into a narrower, softer **lumbar waist/tuck-up and flank fold** ahead of the hindquarters—**Top view** must show clean scapular → ribcage → waist → pelvic hour-glass/wedge rhythm rather than a uniform sausage tube.
   - Traceable dorsal spine/withers/croup landmarks and visible breathing/rib-arch planes appropriate to the species' muscle and coat thickness.
4. **Forequarters & scapular girdle (`scapula`, `shoulder`, `elbow`, `forelimb`):**
   - Sloped **sliding scapula** visible at the withers and point-of-shoulder (`humerus` angling backward to the **olecranon/elbow pocket** tucked cleanly beside the lower brisket, then angling forward to the wrist/carpus)—never a straight vertical peg attached to the underside of the chest.
   - Clean axillary/brisket skin fold separating foreleg from chest barrel with zero webbed armpit bridge.
5. **Hindquarters, pelvis, and tail (`pelvis/croup`, `thigh`, `stifle`, `hock`, `tail`):**
   - Distinct pelvic landmarks (iliac crest/hook, ischial pin bones, croup slope) anchoring powerful biceps femoris/hamstring mass, forward-bending **stifle (true knee)** connected by a real flank fold (`plica lateralis`) to the lower abdomen, and backward-jutting **calcaneus/hock (true ankle)** leading cleanly down the rear cannon/metatarsus.
   - **Tail root-to-tip continuity:** Tail emerges organically from the sacral croup continuation (`0` pinched stick socket) with clean gradual taper or directional tail-tuft/plume cards.
6. **Paws, hooves, talons, or wings & ground contact (`Z = 0`):**
   - Separated weight-bearing digits/toes, metacarpal/digital paw pads, dewclaws, claws, or hoof wall/coronet/frog sitting **planted and level on `Z = 0`** (`0` melted blob mittens, `0` tiptoe floating, `0` sunken toes).
   - On winged creatures: anatomically ordered humerus → radius/ulna → wrist → primary/secondary flight-feather layering (`each feather overlapping the next consistently so wings fold and extend cleanly`).
7. **Pelt, fur, scales, or feathers (`3-tier detail ownership`):**
   - Underlying anatomical muscle/bone planes must read cleanly in **bare `LOD0` clay first**; overlay directional clump silhouettes (ruff, mane, haunches, fetlocks, tail brush) via sculpted tufts + layered directional alpha/shell fur cards or UE5 Groom where budgeted, and drive fine hair/scale grain through `MikkTSpace` normals + Master Material roughness/sheen (`0` baked lighting hotspots on dorsal fur).

---

## 2. Retopology, species rigging, and skinning

1. **Clean deforming quad topology (`≤ 100,000` `LOD0` hero budget, contiguous anatomical-region UV charts with `0` confetti):**
   - When starting from a `Meshy` / `Tripo` sculpt, follow `Parts 1–2` of [Meshy-to-UE5 transfer](meshy-to-ue5-transfer.md#part-1--base-static-and-general-3d-donor-transfer-all-generated-3d-assets) (`Cold donor audit → clean quad retopo with concentric loops around eyes, jaw/muzzle hinges, shoulder/hip roots, knees/stifles, wrists/hocks, and tail base → direct 4K → 2K/4K Cycles EMIT + MikkTSpace bake`).
2. **Species-accurate armature (never renamed humanoid auto-rigs):**
   - Build the skeleton from a matching **Blender `Rigify` species metarig** (`quadruped`, `wolf`, `horse`, `cat`, `bird`, `shark`, or custom modular spine/limb chains) or an authored species armature (`≤ 256` deform joints, `≤ 8` influences/vertex)—**never** force a humanoid biped auto-rigger onto a non-biped body.
   - Place joint pivots inside the **true anatomical bone centers**: include a **functional clavicle/scapula bone** on quadrupeds (essential so foreleg stride slides across the ribcage instead of tearing the chest!), multi-bone cervical neck (`3–6` joints), multi-bone thoracic/lumbar spine (`4–7` joints), hinged `jaw` + `eye_l`/`eye_r` + `ear_l`/`ear_r` bones, `4–8` `tail` joints (driven by clips or **`AnimDynamics`**), and full digit/paw-roll pivots.
3. **Extreme-pose skinning & UE 5.9 rehearsal before clips:**
   - Test cold in bare clay + PBR across **maximum gallop/leap extension, gathered crouch/pounce coil, `45°` spine turn, full `45°` jaw bite roar, head-to-ground sniff/graze, and rough UE5 Interchange import (`1 m = 100 uu`)** before authoring clips. Add **Unreal Pose-Space RBF (`Pose Driver`)** targets wherever deep stifle, hock, elbow, or scapular folds pinch or balloon.

---

## 3. Gameplay readability, locomotion, and combat telegraphs

Follow [Animation authoring](animation.md) with three creature-specific priorities:

1. **Block combat telegraphs (`wind-up`, `strike/contact`, `recovery`) first:**
   - A player reading a creature from `4–12 m` away at gameplay camera angle must recognize an incoming bite, pounce, swipe, charge, or ranged spit **during the `wind-up` silhouette alone** (weight shift onto hindquarters, lowered withers/bared fangs, raised forepaw, coiled spine)—block and verify those three key poses from `Front`, `Side`, `Rear`, and **gameplay camera angle** _before_ polishing ambient `Idle` fidgets.
2. **Gaits matched to real world travel speed (`0` foot sliding):**
   - Author distinct phase-accurate species gaits (`Walk` 4-beat lateral sequence, `Trot` diagonal pairs, `Canter/Gallop` asymmetric rotary/transverse suspension + spine flexion/extension) in place, measure exact ground-contact phase travel (`art-tool.py clips`), and verify zero paw/hoof skating inside **Unreal Engine 5** at the creature's authored movement speed.
3. **Secondary motion (`AnimDynamics` / `ChaosCloth`):**
   - Layer subtle spring/pendulum lag on tail tips, heavy jowls/dewlaps, ears, or harness gear via UE5 `AnimDynamics` only _after_ primary skeletal weight shifts read solid and heavy.
