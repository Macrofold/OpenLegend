---
name: openlegend-art
description: >-
  Run OpenLegend art requests (concepts, character sheets, UI kits, props, 3D characters and
  creatures, materials, motion) through the shared workflow: simple or full paths, step options, tool defaults,
  fidelity levels and review points.
---

# Run an art request

Load **only** the workflow layers your task uses—never preload 3D, MetaHuman, or wardrobe guides for 2D, UI, prop, or motion tasks:

1. **Always read first:** [Art workflow (Level 1 principles & stages)](../../../docs/production-workflows/art-flows/README.md), [Tools `#default-roster`](../../../docs/production-workflows/art-flows/tools.md#default-roster) + only used tool sections, and the single matching [profile](../../../docs/production-workflows/art-flows/profiles.md). Keep the [study record](../../../docs/production-workflows/art-flows/study-record.md) and obey root art-direction, UI, and [asset-storage](../../../docs/asset-workflow.md) rules (`UE 5.8` baseline).
2. **Route by subject:**
   - **2D, UI, icons, sprites, materials, scenes, VFX, audio:** [Production packages](../../../docs/production-workflows/art-flows/production.md) (matching recipe only).
   - **3D props, weapons, containers, trees/foliage, buildings, creatures:** [3D models](../../../docs/production-workflows/art-flows/3d-models.md). When transferring an image-to-3D (`Meshy`/`Tripo`) donor to UE5, add [Meshy-to-UE5 transfer](../../../docs/production-workflows/art-flows/meshy-to-ue5-transfer.md) (**Tier 1** static; add **Tier 2** for rigged gear/creatures).
   - **3D people, heads/faces, or hair:** [People](../../../docs/production-workflows/art-flows/people.md), [Character anatomy](../../../docs/production-workflows/art-flows/character-anatomy.md) (`§1` + matching sex/build/region sections), and [Meshy-to-UE5 Tier 3](../../../docs/production-workflows/art-flows/meshy-to-ue5-transfer.md#tier-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig). For `(M, F)` body grids or sculpt transfers, follow [Body reference families](../../../docs/production-workflows/art-flows/body-reference-family.md) and [`person-transfer.py`](../../../scripts/art/person-transfer.py).
   - **3D wearables (clothes, boots, gloves, cloaks, headgear, armor, accessories):** [Modular wardrobe](../../../docs/production-workflows/art-flows/wardrobe.md) (common rules + matching `§3` class) and [Meshy-to-UE5 Tiers 1–2](../../../docs/production-workflows/art-flows/meshy-to-ue5-transfer.md). Validate pinned manifests ([`foundation-sources.json`](../../../scripts/art/person_transfer/foundation-sources.json), [`wardrobe-sources.json`](../../../scripts/art/wardrobe-sources.json)), transfer from cold-audited `Set B` Meshy `4K` 3D donors rather than hand-carving Python geometry, fit via [`garment-fit.py`](../../../scripts/art/garment-fit.py) / Mutable, and check scripts with [`check-garment-scripts.py`](../../../scripts/art/check-garment-scripts.py).
   - **Skeletal motion:** [Animation authoring](../../../docs/production-workflows/art-flows/animation.md). **Prompts:** [Prompt direction](../../../docs/production-workflows/art-flows/prompting.md#start-with-the-current-brief) + matching template only.

## Defaults and execution discipline

- Infer settings ([simple vs. full path](../../../docs/production-workflows/art-flows/README.md#quality-the-simple-and-full-paths), [step options](../../../docs/production-workflows/art-flows/README.md#step-options)), state one plan line with estimated spend (`$10` task ceiling) and next stop, then work. Model/animation generation defaults to `prototype` (`1` candidate); finished/game-ready work and other media default to `finished` (`3` directions/candidates, Human Developer picks & acceptance); `faithful` when a source exists. "Regular"/"manual"/"standard" = default roster; "Higgs field" = Higgsfield; "both" = frozen-input comparison.
- Take style strictly from the world's art direction. [Never game checks](../../../AGENTS.md#never-game-requirements-or-checks): measure pivots/swatches upfront (`0` guessed constants), inspect unmodified baselines cold in Blender Cycles first, iterate on one fast `Target | Before | After` strip with immediate revert on regressions, stop after **two** downstream passes to fix upstream root causes, calibrate UE 5.8 shaders/lighting/`12°–16°` cameras to match Cycles, and never cross unapproved foundation gates. Editing workflow docs never authorizes generation or game integration.
