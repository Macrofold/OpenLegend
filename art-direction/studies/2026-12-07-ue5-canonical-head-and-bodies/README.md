# 2026-12-07 — UE 5.8 Canonical Head & 9-Build Body Family (`ue5-character-v2`)

**Status:** `Gate 1` in progress (2026-12-14 — `Gate 1` not yet approved; posed 3D donor RBF + open-axilla `4K` map completion and 7-region visual defect remediation active; Phase 4 wardrobe strictly paused until explicit `Gate 1` sign-off).

## Summary

This study delivers the owner-confirmed Column 1 Pre-UE5 canonical head (`0.000 mm` `M050-F000` parity, `<= 0.00008 mm` `FACIAL_L/R_Eye` alignment, `0.000125 mm` shared 31-bone rest-matrix parity) paired with all 9 `(M, F)` UE 5.8 `LOD0` MetaHuman body builds (6 un-melted `Stage-B` fits + 3 dedicated Stage C `F050` Meshy 3D donors from `c17`–`c19`), sleek `linenBriefs`, gradient-preserving `4096²` per-build Body PBR textures, 6 feathered `bodyCompression` morphs, 14 watertight Mutable clip proxies, and 27 dynamic/locomotion test animations.

### Gate 1 Lock Upgrades (2026-12-07)
1. **Whole-head oval fullness & rounded submental double chin on `F050`/`F100` (`scripts/art/person_transfer/ue5_canonical_head.py`):** Restored cohesive 360° oval head/cheek/jowl fullness matching `c20`–`c22` head-to-shoulder proportions, rigid outward ear carriage, and a real rounded downward-and-forward submental double-chin roll visible across `Front`, `3/4`, and `90° Profile`, while preserving `0.0000 mm` crown-pole, orbital/eye (`<= 0.10 mm` Blink & Gaze), nose, and lip-seal invariants.
2. **Proximal-axilla skinning cleanup (`scripts/art/person_transfer/ue5_skeleton_and_lod0.py`):** Confined inferior axillary weight conditioning strictly to the true proximal axillary fold (`t_ax <= 0.32`), eliminating mid-humerus webbing on lean `M000-F000` and `M050-F000` in `Overhead 150` and `T-Pose 90` while preserving weighty `F100` underarms via per-build morphs.

## Deliverables & Pinning

- **Master plan:** [`docs/projects/ue5-character-and-wardrobe-master-plan.md`](../../../docs/projects/ue5-character-and-wardrobe-master-plan.md)
- **Pinned hashes:** [`scripts/art/person_transfer/foundation-sources.json`](../../../scripts/art/person_transfer/foundation-sources.json) (`activeUe5CharacterFamily` + `authoritativeUe5Sources.interpolatedMidpoints`)
- **Local external workspace (outside Git):** `$OPEN_LEGEND_ASSET_WORKSPACE/ue5-character-v2/`
  - `phase1_head/` — canonical Column 1 head transfer + eye/rig calibration receipt
  - `stage_c_f050/` — dedicated `c17`–`c19` Meshy 3D donors (`provenance.json` sanitized, zero expiring signed URLs) + solved `lod0.npz` fits
  - `family_9build/` — locked `SK_HumanMale_Body_LOD0.fbx` (`341` bones, `203.21 cm` native rest stature), `SK_HumanMale_Head_LOD0.fbx` (`874` bones), `SK_HumanMale_LinenBriefs.fbx`, `ue5_lod0_grid_package.npz`, `4K` per-build PBR textures, `14` watertight Mutable clip proxies, `27` FBX animations, and `lod0_transfer_receipt.json`
  - `gate1_boards/` — 8 refreshed `40`-spp Blender Cycles Gate 1 review boards + `gate1_review.md`
  - `s3-publication/ue5-character-v2-gate1.manifest.json` — `pnpm assets prepare`-validated private S3 (`art-library/curated-private`, `187` files / `653.98 MiB`) staging manifest (pending WSL `aws login --profile openlegend --region us-east-2` session renewal for upload)

## Cost Ledger

- **Stage C `F050` Meshy 3D donors (`M000-F050`, `M050-F050`, `M100-F050`):** `90` direct Meshy credits (`~$1.80` USD confirmed).
- **`150°` overhead 2D reference sheets (`M050-F000`, `M100-F000`, `M100-F100` v1/v2):** `4 × 2.5 = 10.0` Higgsfield `seedream_v5_pro` credits (`~$0.39–$0.49` USD estimated at Plus plan value).
- **Cumulative task spend to date:** `~$2.19–$2.29` USD out of the `$10.00` task allowance (`~$7.71–$7.81` remaining).
