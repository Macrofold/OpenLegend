# Modular UE5 Armor Sets Proof — Archer Leather (`a01`) & Full Plate (`p01`) (2026-11-29)

## State

**Paused under Two-Pass Stop Rule after post-review fresh blind Gate 3 critique (`NEEDS FIXES` on both `a01` and `p01`); awaiting owner visual review and direction.** Built on branch `modular_wardrobe_unreal_art` (pinned canonical 9-sculpt body family `body-family-20261113-b1df98d9ff27`, `pinnedMatch: true`) to prove OpenLegend's updated UE5 modular garment workflow ([wardrobe.md](../../../docs/production-workflows/art-flows/wardrobe.md)) across two full multi-piece armor sets with covered body regions hidden under the armor (`hiddenRegions`) and `100%` exact equip/unequip restoration:

1. **`a01_archer_leather` — Wayfarer Archer Leather Armor (4 modular pieces):** `a01_torso`, `a01_legs`, `a01_gloves` (mirror-paired), `a01_boots` (mirror-paired). Hides `100%` of `bodySkin` (`15,196` faces) and `studioShorts` (`1,876` faces) plus deeply covered lower clavicle/trapezius faces (`372–500` faces across builds) on `headSkin`, preserving the canonical head and intact exposed neck cylinder down inside the collar.
2. **`p01_full_plate` — Tempered 15th-Century Full Plate Armor (5 modular pieces):** `p01_helm`, `p01_torso`, `p01_legs`, `p01_gauntlets` (mirror-paired), `p01_sabatons` (mirror-paired). Hides `100%` of all enclosed body and head meshes (`bodySkin`, `studioShorts`, `headSkin`, `eyeLeft`, `eyeRight`, `lashes`, `teeth`, `oral`).

- **Technical checks (`PASS`):**
  - All 14 modular garment + armor scripts (including [`armor_align.py`](../../../scripts/art/armor_align.py), [`armor_prep.py`](../../../scripts/art/armor_prep.py), [`armor_rig.py`](../../../scripts/art/armor_rig.py), [`armor_fit_qa.py`](../../../scripts/art/armor_fit_qa.py)) compile cleanly and pass [`check-garment-scripts.py`](../../../scripts/art/check-garment-scripts.py) (`filesChecked: 14, findingCount: 0`).
  - All `13/13` exported UE5 `GLB` assets (9 standalone pieces + 4 animated characters across `M050-F000` and `M100-F100`, each paired with a sibling UE5 `FBX`) pass `art-tool.py report --strict` (`GARMENT_RC=0`, `CHARACTER_RC=0`, `0` zero-area faces, clean single-texture normal wiring cutting character GLBs from `65–69 MiB` down to `53–57 MiB`).
  - `100%` exact canonical body restoration verified on unequip (`restoredExact: true`).
- **Fresh blind Gate 3 visual critique outcome (`NEEDS FIXES` on both sets — paused under Two-Pass Stop Rule):**
  - **Pass 0 → Pass 2 → Post-review pass (`cc63f398`) verified improvements:** Eliminated `a01` back-of-neck black void and `Walk`/`Run` neck cavity, added laser-straight Set A center-back V-split skirt and matte oiled leather / aged bronze calibration on `a01_torso`, cleaned `p01_helm` left visor cheek (zero stray holes) and right-cheek chalky-white roughness blotch, added pointed Gothic rear V-culet on `p01_torso`, restored full sabaton height with blunt heel buckle, eliminated `p01_gauntlets` vambrace poke-through spike, removed glTF invalid-mesh warnings, and tightened `a01_gloves`/`p01_gauntlets` Gate 1 framing.
  - **Remaining blocking defects flagged by blind critic (`cc63f398`):**
    1. **`a01_archer_leather`:** Un-remeshed non-manifold Meshy `DECIMATE` on `a01_torso` (`52` non-manifold edges) forces `2,427` small UV islands (`uvFill=0.27`) with dark gutters; Meshy donor melts baldric/buckles/bracer straps and smooths sleeve diamond quilting in bare clay; extreme builds still show tiny rear upper-back skin specks on `M100-F000`/`M100-F100`, a pale upper-chest patch on `M000-F000`, and soft leather belly stretch on `F100`; elevated `90°`/`150°` poses pinch armpits and collapse the single-skinned pauldron into the collar.
    2. **`p01_full_plate`:** Voxel-sealing Meshy's porous donor softens hard-surface lames/fluting/breather holes in bare clay and leaves a tiny bare-clay elbow slit; `p01_sabatons` retains an upper shin cuff that collides with `p01_legs` greaves into lateral ankle spikes, and both `p01_helm` and `p01_torso` donors include overlapping V-gorgets; UV atlas margins need full pixel dilation against non-black neutral backgrounds and cleaner inner-elbow chainmail; monolithic skin-bound `p01_torso` balloons over `F100` bellies while hinged front tassets splay wide (`~45°`) and pauldrons crush into the helm under `90°`/`150°` arm raises.
- **Storage / runtime:** Local working outputs stored strictly outside Git in `C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\`. Not archived to S3 or integrated into runtime.

## Brief & Workflow Execution

- **Direction:** [Current direction at a glance](../../decisions.md#current-direction-at-a-glance) and [creative brief](../../final-board/creative-brief.md) — grounded medieval wilderness survival craft (matte oiled chestnut leather, olive quilted wool, aged bronze hardware; satin-brushed battle-worn 15th-century steel, gunmetal 4-in-1 chainmail voiders, dark leather straps; zero fantasy glow, capes, or weapons).
- **Body Authority:** Pinned 9-sculpt canonical body family `body-family-20261113-b1df98d9ff27` (`C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof\v2\base-family-pkg\family.json`), validated on startup via `garment-fit.py validate-body`.
- **Pipeline:**
  1. **Set A On-Body References (`8` views):** Canonical A-pose dressed `Front`, `Back`, `Left`, and `Front34` references for `a01` and `p01` conditioned on neutral body renders (`refs/a01-setA/`, `refs/p01-setA/`).
  2. **Set B Isolated Pieces, Macros & Horizontal Rulers (`38` images):** Isolated 4-view turnarounds for all 9 modular pieces (single-side left pieces for `a01_gloves`, `a01_boots`, `p01_gauntlets`, `p01_sabatons` to double texel density via post-bake mirror pairing) plus 2 flat top-down material macros (`a01_macro.png`, `p01_macro.png`), ruler-checked in `refs/_rulers/setb_rulers_{a01,p01}.png`.
  3. **Direct Meshy 3D Donors (`9` tasks):** `meshy-7.1` Multi-Image-to-3D Ultra 2K + `meshy-7` 4K PBR (`--remove-lighting`) into `donors/<piece>/model.glb`.
  4. **Gate 1 (`scripts/art/armor_prep.py` + `scripts/art/armor_align.py`):** Landmark-driven canonical `REST` registration, planar rear skirt bisection (`a01_torso`), pointed Gothic rear V-culet sculpting (`p01_torso`), blunt heel clamping (`p01_sabatons`), inward `SOLIDIFY` + watertight `VOXEL REMESH` on porous-mail / perforated pieces (`p01_torso`, `p01_legs`, `p01_helm`), `DECIMATE` to UE5 `LOD0` (`<= 15k` tris), Euler-disk + exact 2D overlap-checked chart UVs, Cycles GPU `EMIT` direct-socket baking for `BaseColor`/`Roughness`/`Metallic` (preventing `Metallic=1` `DIFFUSE` blackout) + tangent `Normal_GL`/`Normal_DX` + self-`AO` + seamless `1024²` toroidal macro `Detail Normal`, and post-bake mirror pairing.
  5. **Gate 2 & Gate 3 (`scripts/art/armor_fit_qa.py` + `scripts/art/armor_rig.py`):** `BVHTree` closest-anatomy trunk-vs-arm decoupled UE5 8-influence `DATA_TRANSFER` skinning, collar-over-neck clearance + non-destructive `hiddenRegions` masking with `100%` unequip restoration proof, 5-build evaluation (`M000-F000`, `M050-F000`, `M100-F000`, `M050-F100`, `M100-F100`), 5-pose motion (`Idle`, `Walk`, `Run`, `Raised arms`, `150°` `Overhead150`), and UE5 `FBX` + `GLB` exports.

## Exported Asset & Strict Budget Receipts

All 13 GLB exports (and sibling UE5 FBX files) live in `C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\gate3\{a01,p01}\exports\` with strict JSON reports in `gate3\reports\{garments_strict.json,characters_strict.json}`.

| Asset | Meshy Donor Task ID | Profile | Tris | Zero-Area | Mats | Max Inf | Lowest `Z` (m) | Size (MiB) | Strict Budget |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `piece_a01_torso` | `01a22784-3dab-72e0-9ff4-24c8af756fa6` | `garment` | `14,198` | `0` | `1` | `8` | `0.8943` | `14.35` | `PASS` |
| `piece_a01_legs` | `01a22784-3dce-7739-a688-fd5f3c15339a` | `garment` | `11,999` | `0` | `1` | `5` | `0.1215` | `11.33` | `PASS` |
| `piece_a01_gloves` | `01a22784-3c97-75b7-8176-7b7909dc9655` | `garment` | `10,994` | `0` | `1` | `2` | `1.1041` | `12.20` | `PASS` |
| `piece_a01_boots` | `01a22784-3ec8-7103-908b-a1110e681844` | `garment` | `10,000` | `0` | `1` | `3` | `0.0001` | `11.63` | `PASS` |
| `piece_p01_helm` | `01a22784-3e88-70ef-b862-5d4f0e56d7c0` | `garment` | `11,491` | `0` | `1` | `3` | `1.6050` | `8.07` | `PASS` |
| `piece_p01_torso` | `01a22786-dd51-73b2-8749-aa389c068e84` | `garment` | `14,497` | `0` | `1` | `8` | `0.9063` | `10.82` | `PASS` |
| `piece_p01_legs` | `01a22786-dd4e-723f-8bc9-5fad049d3f85` | `garment` | `13,498` | `0` | `1` | `5` | `0.1189` | `11.06` | `PASS` |
| `piece_p01_gauntlets` | `01a22786-dd51-716b-85c7-ef5d752e65c5` | `garment` | `11,424` | `0` | `1` | `2` | `1.1173` | `12.95` | `PASS` |
| `piece_p01_sabatons` | `01a22786-dd46-72d1-9654-e3da2091c0d8` | `garment` | `9,992` | `0` | `1` | `3` | `0.0001` | `10.19` | `PASS` |
| `char_M050-F000_a01_archer_leather` | — | `character` | `63,483` | `0` | `9` | `8` | `0.0001` | `56.96` | `PASS` |
| `char_M100-F100_a01_archer_leather` | — | `character` | `63,423` | `0` | `9` | `8` | `0.0000` | `56.96` | `PASS` |
| `char_M050-F000_p01_full_plate` | — | `character` | `60,902` | `0` | `5` | `8` | `0.0001` | `53.20` | `PASS` |
| `char_M100-F100_p01_full_plate` | — | `character` | `60,902` | `0` | `5` | `8` | `0.0000` | `53.20` | `PASS` |

## Cost & Balance Ledger

Total verified paid spend across both armor sets (all within the `$10.00` task ceiling; `$0.00` additional API spend during all Blender prep, fitting, rendering, and post-review fix passes): **`92.00` Higgsfield Plus credits** (`~$4.05` est. USD across 46 completed `nano_banana_2_1` 2K images) + **`315` Direct Meshy credits** (`~$4.70` est. USD across 9 modular `meshy-7.1` Ultra 2K + `meshy-7` 4K PBR tasks) = **`~$8.75` total est. USD**.

| Provider | Operation | Model / Settings | Balance Before | Balance After | Delta | Est. USD |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Higgsfield (`mike@macrofold.ai`, Plus) | 8 Set A dressed views + 38 Set B piece views, fixes & material macros (`46` jobs) | `nano_banana_2_1`, `2k`, `medium` thinking | `1,550.25` cr | `1,458.25` cr | `-92.00` cr | `~$4.05` |
| Direct Meshy API v1 | 9 modular armor pieces (`a01` 4 pcs + `p01` 5 pcs) | `meshy-7.1` Ultra 2K + `meshy-7` 4K PBR (`--remove-lighting`) | `1,680` cr (`1,000` mo + `680` perm) | `1,365` cr (`685` mo + `680` perm) | `-315` cr | `~$4.70` |
| **Total** | **2 complete modular UE5 armor sets** | **Zero spend on Blender fix passes** | — | **HF `1,458.25` cr / Meshy `1,365` cr** | **HF `-92.00` cr / Meshy `-315` cr** | **`~$8.75`** |

## Key Technical Learnings (Armor Workflow)

1. **`EMIT` Direct-Socket Baking Is Mandatory for Metallic Armor:** Blender Cycles `bake(type='DIFFUSE')` evaluates `BaseColor * (1 - Metallic)`, turning `Metallic >= 0.8` steel pitch-black. Temporarily routing `Principled BSDF` inputs (`Base Color`, `Roughness`, `Metallic`) into `ShaderNodeEmission` and baking `'EMIT'` recovers exact metallic albedos and roughness cleanly.
2. **Inward `SOLIDIFY` + Watertight `VOXEL REMESH` Seals Porous Mail — With a Hard-Surface Cost:** Meshy reconstructs fine chainmail links as high-genus porous pinholes that stall QEM `DECIMATE`; inward `SOLIDIFY` (`offset=-1.0`) + `VOXEL REMESH` produces watertight zero-hole `<= 14.5k`-tri meshes (`82` clean contiguous UV islands on `p01_legs`), but softens sharp forged lames, fluting, and visor seams in bare clay.
3. **`BVHTree` Closest-Anatomy Partition Improves Arm Lift, While Rigid Pauldrons/Tassets Need Discrete Rigid Sub-Meshes:** Partitioning torso vs. arm skin weights by exact `BVHTree` distance eliminates catastrophic armpit spike bursts across `Raised arms` and `150°` `Overhead150`, but AAA hard-surface plate still requires **discrete rigid sub-meshes** (breastplate, articulated pauldrons, hinged tassets, couters, low-cut sabatons, single gorget, rigid buckles) anchored on bone/landmark frames (`fitMode: "rigid"`) rather than monolithic skin-bound Meshy shells.
4. **Watertight Manifold Retopology + Full UV Gutter Dilation Are Required for UE5 Mips:** Raw Meshy QEM-decimated shells carry non-manifold pinches (`52` non-manifold edges on `a01_torso`) that prevent large contiguous overlap-free UV charts; hero wearables need clean manifold retopology/archetype meshes plus `16 px` UV edge dilation against neutral matching backgrounds so UE5 mipmaps never bleed black/non-metallic seams.

## External Workspace & Next Resume Point

- **Local external workspace (outside Git):** `C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\`
  - Descriptors: `descriptors/{a01_archer_leather.json,p01_full_plate.json}`
  - References & rulers: `refs/{a01-setA,p01-setA,a01-setB,p01-setB,_meshy_inputs,_rulers}/`
  - Donors: `donors/{9 pieces}/model.glb` + `meshy-task.json`
  - Gate 1 cache & 2K PBR textures: `gate1/{a01,p01}/`
  - Gate 3 boards, UE5 `FBX`/`GLB` exports & strict reports: `gate3/{a01,p01}/{boards,exports}/`, `gate3/reports/`
- **Next step:** Awaiting Mike's review of the updated Gate 3 boards and direction on whether to (1) upgrade hero armor pieces to clean hard-surface manifold retopology with discrete rigid sub-parts (separate pauldrons, hinged tassets, single gorget, low-cut sabatons, separate leather baldric/buckles) and 16 px UV dilation, or (2) archive the study proof as-is and move on to the next priority.
