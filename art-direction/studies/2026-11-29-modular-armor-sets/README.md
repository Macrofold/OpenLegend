# Modular UE5 Armor Sets Proof — Archer Leather (`a01`) & Full Plate (`p01`) (2026-11-29)

## State

**Paused under Two-Pass Stop Rule after fresh blind Gate 3 critique (`NEEDS FIXES` on both `a01` and `p01`); awaiting owner visual review and direction.** Built on branch `modular_wardrobe_unreal_art` (pinned canonical 9-sculpt body family `body-family-20261113-b1df98d9ff27`, `pinnedMatch: true`) to prove OpenLegend's updated UE5 modular garment workflow ([wardrobe.md](../../../docs/production-workflows/art-flows/wardrobe.md)) across two full multi-piece armor sets with covered body regions hidden under the armor (`hiddenRegions`) and `100%` exact equip/unequip restoration:

1. **`a01_archer_leather` — Wayfarer Archer Leather Armor (4 modular pieces):** `a01_torso`, `a01_legs`, `a01_gloves` (mirror-paired), `a01_boots` (mirror-paired). Hides `100%` of `bodySkin` (`15,196` faces) and `studioShorts` (`1,876` faces) plus lower trapezius/nape faces on `headSkin` while preserving the canonical head and exposed throat.
2. **`p01_full_plate` — Tempered 15th-Century Full Plate Armor (5 modular pieces):** `p01_helm`, `p01_torso`, `p01_legs`, `p01_gauntlets` (mirror-paired), `p01_sabatons` (mirror-paired). Hides `100%` of all enclosed body and head meshes (`bodySkin`, `studioShorts`, `headSkin`, `eyeLeft`, `eyeRight`, `lashes`, `teeth`, `oral`).

- **Technical checks (`PASS`):**
  - All 4 new modular scripts ([`armor_align.py`](../../../scripts/art/armor_align.py), [`armor_prep.py`](../../../scripts/art/armor_prep.py), [`armor_rig.py`](../../../scripts/art/armor_rig.py), [`armor_fit_qa.py`](../../../scripts/art/armor_fit_qa.py)) pass [`check-garment-scripts.py`](../../../scripts/art/check-garment-scripts.py) (`filesChecked: 4, findingCount: 0`).
  - All `13/13` exported UE5 `GLB` assets (9 standalone pieces + 4 animated characters across `M050-F000` and `M100-F100`, each paired with a sibling UE5 `FBX`) pass `art-tool.py report --strict` (`GARMENT_RC=0`, `CHARACTER_RC=0`).
  - `100%` exact canonical body restoration verified on unequip (`restoredExact: true`), and `BVHTree` closest-anatomy trunk-vs-arm skinning eliminated all armpit lift spikes across `Idle`, `Walk`, `Run`, `Raised arms`, and `150°` `Overhead150`.
- **Fresh blind Gate 3 visual critique outcome (`NEEDS FIXES` — paused after 2 targeted fix passes):**
  - **Pass 0 blind critique (`130e0990`, `NEEDS FIXES`):** Flagged severe armpit bat-wing spikes under arm lift, `a01` front V-collar pitch-black void, missing bronze metalness on `a01` buckles, `a01` wrist cuff slivers, `p01` flared rain-boot sabaton cuffs + ankle horns, `p01_helm` symmetrical breather holes, `p01` `M100-F000` back-culet leg poke-through, heavy-build belly/tasset buckling, and fragmented `Smart UV Project` confetti atlases.
  - **Pass 2 blind critique (`29d36325`, `NEEDS FIXES`):** Confirmed armpit spikes are 100% resolved (`a01` and `p01` deform cleanly across all 5 poses including `150°` `Overhead150` with zero spikes/twisting), `a01` front V-collar and boots/legs are strong, and `p01` satin steel breastplate + `M100` culet closure hold cleanly. Flagged two distinct buckets of remaining defects:
    1. **Script regressions from Pass 1–2 (fixable at `$0` API spend):** `a01` rear-nape sawtooth black void (`headSkin` rear cut too high above back collar rim); `p01_helm` chalky-white roughness corruption on wearer's right visor cheek (`r_hole` metallic drop around bright hole rims) plus residual dots near left ridge; `p01_sabatons` flattened vertically (`heightScale: 0.76` compressed foot height instead of ankle collar only) and `p01_gauntlets` outer cuff poke-through; `Smart UV Project` confetti micro-islands on `a01_torso` and `p01_torso`.
    2. **Structural Meshy-donor & monolithic-mesh limits (not solvable by parameter tuning):** `a01_torso` donor fuses Set A's center-split back skirt and smooths sleeve diamond quilting; `p01_torso` donor truncates Set A's long pointed Gothic back culet short above the buttocks and softens stepped steel plate lames/fan-fluting in bare clay; surface-binding monolithic torso meshes to `M050-F100`/`M100-F100` stretches rigid buckles (`a01`) and warps steel front tassets (`p01`) instead of moving rigid sub-parts on landmark frames (`fitMode: "rigid"`).
- **Storage / runtime:** Local working outputs stored strictly outside Git in `C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\`. Not archived to S3 or integrated into runtime.

## Brief & Workflow Execution

- **Direction:** [Current direction at a glance](../../decisions.md#current-direction-at-a-glance) and [creative brief](../../final-board/creative-brief.md) — grounded medieval wilderness survival craft (matte oiled chestnut leather, olive quilted wool, aged bronze hardware; satin-brushed battle-worn 15th-century steel, gunmetal 4-in-1 chainmail voiders, dark leather straps; zero fantasy glow, capes, or weapons).
- **Body Authority:** Pinned 9-sculpt canonical body family `body-family-20261113-b1df98d9ff27` (`C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof\v2\base-family-pkg\family.json`), validated on startup via `garment-fit.py validate-body`.
- **Pipeline:**
  1. **Set A On-Body References (`8` views):** Canonical A-pose dressed `Front`, `Back`, `Left`, and `Front34` references for `a01` and `p01` conditioned on neutral body renders (`refs/a01-setA/`, `refs/p01-setA/`).
  2. **Set B Isolated Pieces, Macros & Horizontal Rulers (`38` images):** Isolated 4-view turnarounds for all 9 modular pieces (single-side left pieces for `a01_gloves`, `a01_boots`, `p01_gauntlets`, `p01_sabatons` to double texel density via post-bake mirror pairing) plus 2 flat top-down material macros (`a01_macro.png`, `p01_macro.png`), ruler-checked in `refs/_rulers/setb_rulers_{a01,p01}.png`.
  3. **Direct Meshy 3D Donors (`9` tasks):** `meshy-7.1` Multi-Image-to-3D Ultra 2K + `meshy-7` 4K PBR (`--remove-lighting`) into `donors/<piece>/model.glb`.
  4. **Gate 1 (`scripts/art/armor_prep.py` + `scripts/art/armor_align.py`):** Landmark-driven canonical `REST` registration, inward `SOLIDIFY` + watertight `VOXEL REMESH` on porous-mail / perforated pieces (`p01_torso`, `p01_legs`, `p01_helm`), `DECIMATE` to UE5 `LOD0` (`<= 15k` tris), Cycles GPU `EMIT` direct-socket baking for `BaseColor`/`Roughness`/`Metallic` (preventing `Metallic=1` `DIFFUSE` blackout) + tangent `Normal_GL`/`Normal_DX` + self-`AO` + seamless `1024²` toroidal macro `Detail Normal`, and post-bake mirror pairing.
  5. **Gate 2 & Gate 3 (`scripts/art/armor_fit_qa.py` + `scripts/art/armor_rig.py`):** `BVHTree` closest-anatomy trunk-vs-arm decoupled UE5 8-influence `DATA_TRANSFER` skinning, non-destructive `hiddenRegions` masking with `100%` unequip restoration proof, 5-build evaluation (`M000-F000`, `M050-F000`, `M100-F000`, `M050-F100`, `M100-F100`), 5-pose motion (`Idle`, `Walk`, `Run`, `Raised arms`, `150°` `Overhead150`), and UE5 `FBX` + `GLB` exports.

## Exported Asset & Strict Budget Receipts

All 13 GLB exports (and sibling UE5 FBX files) live in `C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\gate3\{a01,p01}\exports\` with strict JSON reports in `gate3\reports\{garments_strict.json,characters_strict.json}`.

| Asset | Meshy Donor Task ID | Profile | Tris | Zero-Area | Mats | Max Inf | Lowest `Z` (m) | Size (MB) | Strict Budget |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `piece_a01_torso` | `01a22784-3dab-72e0-9ff4-24c8af756fa6` | `garment` | `14,198` | `0` | `1` | `8` | `0.8943` | `15.74` | `PASS` |
| `piece_a01_legs` | `01a22784-3dce-7739-a688-fd5f3c15339a` | `garment` | `11,999` | `0` | `1` | `5` | `0.1215` | `13.99` | `PASS` |
| `piece_a01_gloves` | `01a22784-3c97-75b7-8176-7b7909dc9655` | `garment` | `10,994` | `0` | `1` | `2` | `1.1041` | `14.54` | `PASS` |
| `piece_a01_boots` | `01a22784-3ec8-7103-908b-a1110e681844` | `garment` | `10,000` | `0` | `1` | `3` | `0.0001` | `13.38` | `PASS` |
| `piece_p01_helm` | `01a22784-3e88-70ef-b862-5d4f0e56d7c0` | `garment` | `11,491` | `0` | `1` | `3` | `1.6046` | `10.98` | `PASS` |
| `piece_p01_torso` | `01a22786-dd51-73b2-8749-aa389c068e84` | `garment` | `14,493` | `0` | `1` | `8` | `0.9063` | `14.02` | `PASS` |
| `piece_p01_legs` | `01a22786-dd4e-723f-8bc9-5fad049d3f85` | `garment` | `13,500` | `0` | `1` | `5` | `0.1307` | `17.58` | `PASS` |
| `piece_p01_gauntlets` | `01a22786-dd51-716b-85c7-ef5d752e65c5` | `garment` | `11,402` | `0` | `1` | `2` | `1.1180` | `15.29` | `PASS` |
| `piece_p01_sabatons` | `01a22786-dd46-72d1-9654-e3da2091c0d8` | `garment` | `9,984` | `0` | `1` | `3` | `0.0001` | `10.68` | `PASS` |
| `char_M050-F000_a01_archer_leather` | — | `character` | `63,257` | `0` | `9` | `8` | `0.0001` | `65.09` | `PASS` |
| `char_M100-F100_a01_archer_leather` | — | `character` | `63,071` | `0` | `9` | `8` | `0.0000` | `65.09` | `PASS` |
| `char_M050-F000_p01_full_plate` | — | `character` | `60,870` | `0` | `5` | `8` | `0.0001` | `68.66` | `PASS` |
| `char_M100-F100_p01_full_plate` | — | `character` | `60,870` | `0` | `5` | `8` | `0.0000` | `68.66` | `PASS` |

## Cost & Balance Ledger

Total verified paid spend across both armor sets (all within the `$10.00` task ceiling; `$0.00` additional API spend during Blender prep, fitting, rendering, and fix passes): **`92.00` Higgsfield Plus credits** (`~$4.05` est. USD across 46 completed `nano_banana_2_1` 2K images) + **`315` Direct Meshy credits** (`~$4.70` est. USD across 9 modular `meshy-7.1` Ultra 2K + `meshy-7` 4K PBR tasks) = **`~$8.75` total est. USD**.

| Provider | Operation | Model / Settings | Balance Before | Balance After | Delta | Est. USD |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Higgsfield (`mike@macrofold.ai`, Plus) | 8 Set A dressed views + 38 Set B piece views, fixes & material macros (`46` jobs) | `nano_banana_2_1`, `2k`, `medium` thinking | `1,550.25` cr | `1,458.25` cr | `-92.00` cr | `~$4.05` |
| Direct Meshy API v1 | 9 modular armor pieces (`a01` 4 pcs + `p01` 5 pcs) | `meshy-7.1` Ultra 2K + `meshy-7` 4K PBR (`--remove-lighting`) | `1,680` cr (`1,000` mo + `680` perm) | `1,365` cr (`685` mo + `680` perm) | `-315` cr | `~$4.70` |
| **Total** | **2 complete modular UE5 armor sets** | **Zero spend on Blender fix passes** | — | **HF `1,458.25` cr / Meshy `1,365` cr** | **HF `-92.00` cr / Meshy `-315` cr** | **`~$8.75`** |

## Key Technical Learnings (Armor Workflow)

1. **`EMIT` Direct-Socket Baking Is Mandatory for Metallic Armor:** Blender Cycles `bake(type='DIFFUSE')` evaluates `BaseColor * (1 - Metallic)`, turning `Metallic >= 0.8` steel pitch-black. Temporarily routing `Principled BSDF` inputs (`Base Color`, `Roughness`, `Metallic`) into `ShaderNodeEmission` and baking `'EMIT'` recovers exact metallic albedos and roughness cleanly.
2. **Inward `SOLIDIFY` + Watertight `VOXEL REMESH` (Without Cross-Wall `SHRINKWRAP`) Seals Porous 3D Mail:** Meshy reconstructs fine chainmail links as high-genus porous pinholes that stall QEM `DECIMATE`; inward `SOLIDIFY` (`offset=-1.0`, `use_even_offset=False`) + `VOXEL REMESH` (`3.2–3.5 mm`) produces watertight zero-hole `<= 14.5k`-tri meshes without cross-wall tubular snapping, though fine hard-surface bevels soften in bare clay.
3. **`BVHTree` Closest-Anatomy Partition Eliminates Armpit Lift Spikes:** Heuristic coordinate planes fail in A-pose because the downward-angled humerus intersects the ribcage flank projection; comparing exact `BVHTree` surface distances from each armor vertex to arm-stripped `body_torso` vs. pure `body_arm_l/r` (plus 18-ring armscye weight diffusion) yields clean `Raised arms` and `150°` `Overhead150` motion.
4. **Hard-Surface Hero Plate Needs Separate Rigid Sub-Meshes for Heavy Builds:** Monolithic skin-bound Meshy plate meshes cannot preserve unstretched belt buckles (`a01`) or undeformed rigid steel tassets/pauldrons (`p01`) on `M050-F100`/`M100-F100`; production hero plate requires separating rigid sub-parts onto bone/landmark frames (`fitMode: "rigid"`).

## External Workspace & Next Resume Point

- **Local external workspace (outside Git):** `C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\`
  - Descriptors: `descriptors/{a01_archer_leather.json,p01_full_plate.json}`
  - References & rulers: `refs/{a01-setA,p01-setA,a01-setB,p01-setB,_meshy_inputs,_rulers}/`
  - Donors: `donors/{9 pieces}/model.glb` + `meshy-task.json`
  - Gate 1 cache & 2K PBR textures: `gate1/{a01,p01}/`
  - Gate 3 boards, UE5 `FBX`/`GLB` exports & strict reports: `gate3/{a01,p01}/{boards,exports}/`, `gate3/reports/`
- **Next step:** Awaiting Mike's decision on whether to (1) run a targeted `$0` script-only fix pass on the 4 Pass 1–2 regressions (`a01` nape cut, `p01_helm` cheek roughness, `p01_sabatons`/`p01_gauntlets` cuffs, overlap-safe chart UVs), (2) upgrade hard-surface plate donors/separate rigid sub-meshes for `p01_torso` / `a01_torso`, or (3) archive/accept the study learnings as-is.
