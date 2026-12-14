# 2026-12-07 — UE 5.8 Canonical Head & 9-Build Body Family (`ue5-character-v2`)

**Status:** `Gate 1` blind-audit **`PASS`** (`0` blocking defects across all `12` `40`-spp Blender Cycles boards and `5` 2D turnaround sheets) — **awaiting Human Developer `Gate 1` approval** (2026-12-14; Phase 4 wardrobe and Phase 5 UE 5.8 cutover strictly paused until explicit `Gate 1` sign-off).

## Summary

This study delivers the owner-confirmed Column 1 Pre-UE5 canonical head (`0.000 mm` `M050-F000` parity, `<= 0.00008 mm` `FACIAL_L/R_Eye` alignment, `0.000125 mm` shared 31-bone rest-matrix parity) paired with all 9 `(M, F)` UE 5.8 `LOD0` MetaHuman body builds (6 un-melted `Stage-B` fits + 3 dedicated Stage C `F050` Meshy 3D donors from `c17`–`c19`), sleek `linenBriefs`, gradient-preserving `4096²` per-build Body PBR textures (`73` baked maps including `1024²` skin micro-pore detail normal), 6 feathered `bodyCompression` morphs, 14 watertight Mutable clip proxies, and 27 dynamic/locomotion test animations.

### Gate 1 Final Lock Upgrades (2026-12-14)
1. **Cohesive `F100` oval head/jaw/occipital fullness & `1.0 + 0.075 * F` head scaling (`scripts/art/person_transfer/ue5_canonical_head.py`):** Broadened temple/zygomatic/malar cheeks (`+9.6–12.8 mm`) with an inward-tapering lower jaw, lowered lateral neck/cone attachment (`crown_z - 0.242 / -0.252`), occipital fullness below `crown_z - 0.185`, and parallel outward ear carriage while keeping crown-pole, orbital/eye (`<= 0.10 mm` Blink & Gaze), nose, and lip-seal landmarks locked at `0.0000 mm` drift.
2. **Pure Epic 342-bone `Body.dna` RigLogic shoulders & physiological `150°` arms (`scripts/art/person_transfer/ue5_skeleton_and_lod0.py`):** Retired noisy posed-3D-donor NICP shoulder overrides in favor of Epic's native `MH_Conformed9Model_Body.dna` RigLogic (`72` solvers, `16` TwistSwing setups) plus localized C2 axillary/deltoid Taubin polish, physiological `150°` elevation (`clavicle 26.5°`, `upperarm 64.0°`, `-28°` humerus twist), and straight wrist alignment (`_align_hand_straight`), eliminating shoulder peg rings, collar creases, boxy L-brackets, and ulnar wrist kinks while speeding full-family rebuilds to `153.65 s`.
3. **Smooth heavy forearm-to-wrist taper & calm `FIST30`/`GRIP30` palm heel (`scripts/art/person_transfer/ue5_skeleton_and_lod0.py`):** Propagated `0.62×` radial fullness through the wrist (`t = 0.82`) then tapered cleanly to `0.22×` at the palm (`t = 1.08`) with `0.68`/`0.82` hypothenar calming and thicker heavy fingers/feet, eliminating both the distal forearm pinch cliff and hanging palm-heel sac during fist/grip poses.
4. **Monotonic `linenBriefs` side waistband, `1:1` `Body` weights & dynamic pose RBFs (`scripts/art/person_transfer/ue5_skeleton_and_lod0.py`, `scripts/art/person_transfer/ue5_cycles_boards.py`):** Replaced the erratic trochanter height probe (`z_flk_apex`) that cut `M050-F050` briefs short with a monotonic anatomical `fullness` curve, restored exact `1:1` barycentric `Body` skin weights on `SK_HumanMale_LinenBriefs.fbx`, and authored exact 9-support piecewise-bilinear `Deep Squat` RBF pairs (`18` targets), dedicated outward-only `rbf_stride_heavy_l/r` for `Walk`/`Run`, and belly-aware `Split Lunge` / `Extend` RBFs (`0` ray pokes, `0` self-intersections, `+1.98–2.78 mm` continuous 25-point rest clearance).
5. **Open-pose `4K` underarm/skin maps & natural micro-pore detail (`scripts/art/person_transfer/export_covered_glb.py`):** Lifted A-pose underarm shadow stains using open-pose reference tones, preserved broad painted anatomical shading and `M050-F000` dorsal back musculature, and added subtle `1024²` skin micro-pore normal detail.

## Deliverables & Pinning

- **Master plan:** [`docs/projects/ue5-character-and-wardrobe-master-plan.md`](../../../docs/projects/ue5-character-and-wardrobe-master-plan.md)
- **Pinned hashes:** [`scripts/art/person_transfer/foundation-sources.json`](../../../scripts/art/person_transfer/foundation-sources.json) (`activeUe5CharacterFamily` + `authoritativeUe5Sources.interpolatedMidpoints`)
- **Local external workspace (outside Git):** `$OPEN_LEGEND_ASSET_WORKSPACE/ue5-character-v2/`
  - `phase1_head/` — canonical Column 1 head transfer + eye/rig calibration receipt
  - `stage_c_f050/` — dedicated `c17`–`c19` Meshy 3D donors (`provenance.json` sanitized, zero expiring signed URLs) + solved `lod0.npz` fits
  - `references/overhead_150/` — `150°` overhead 2D orthographic reference sheets (`M050-F000`, `M100-F000`, `M100-F100`) + prompts + sanitized provenance
  - `posed_donors/` — 7 archived posed 3D Meshy donors (`M000/M100-F000_90`, `M000/M100-F100_90`, `M050/M100-F000_150`, `M100-F100_150`) with sanitized `provenance.json` (zero expiring signed URLs)
  - `family_9build/` — locked `SK_HumanMale_Body_LOD0.fbx` (`341` bones, `203.21 cm` native rest stature), `SK_HumanMale_Head_LOD0.fbx` (`874` bones), `SK_HumanMale_LinenBriefs.fbx`, `ue5_lod0_grid_package.npz`, `73` baked `4K`/`2K`/`1K` PBR textures + `ue5_4k_textures_receipt.json`, `14` watertight Mutable clip proxies, `27` FBX animations, and `lod0_transfer_receipt.json`
  - `gate1_boards/` — `12` refreshed `40`-spp Blender Cycles Gate 1 review boards (`9` overview + `3` dedicated `1:1` close-up boards) + `gate1_review.md`
  - `s3-publication/ue5-character-v2-gate1.manifest.json` — `pnpm assets prepare`-validated private S3 (`art-library/curated-private`, `272` files / `1,327.79 MiB`, canonical `64,782` B, `manifestSha256=6d9df518766ee322a4519173fc87797e9433ae0c8e4c0c2690e531e6244beabc`) staging manifest (pending WSL `aws login --profile openlegend --region us-east-2` session renewal for upload)

## Cost Ledger

- **Stage C `F050` Meshy 3D donors (`M000-F050`, `M050-F050`, `M100-F050`):** `90` direct Meshy credits (`~$1.80` USD confirmed).
- **`150°` overhead 2D reference sheets (`M050-F000`, `M100-F000`, `M100-F100` v1/v2):** `4 × 2.5 = 10.0` Higgsfield `seedream_v5_pro` credits (`~$0.39–$0.49` USD estimated at Plus plan value).
- **7 posed 3D Meshy donors (`M000/M100-F000_90`, `M000/M100-F100_90`, `M050/M100-F000_150`, `M100-F100_150`):** `210` direct Meshy credits (`~$4.20` USD confirmed; remaining Meshy balance `1,065` credits).
- **Cumulative task spend to date:** `~$6.39–$6.49` USD out of the `$10.00` task allowance (`~$3.51–$3.61` remaining).
