---
name: openlegend-art
description: >-
  Run OpenLegend art requests (concepts, character sheets, UI kits, props, 3D characters and
  creatures, materials, motion) through the shared workflow: simple or full paths, step options, tool defaults,
  fidelity levels and review points.
---

# Run an art request

Load **only** the ancestors and exact subject branch your task uses—read deep part-by-part checklists for what you are building, and **skip all sibling categories** ([reading guide & use-case table](../../../docs/production-workflows/art-flows/reading-guide.md)):

1. **Always read first:** [Reading guide](../../../docs/production-workflows/art-flows/reading-guide.md), [Art workflow (Level 1 universal principles)](../../../docs/production-workflows/art-flows/README.md), [Tools `#default-roster`](../../../docs/production-workflows/art-flows/tools.md#default-roster) + only active tool sections, and the single matching [profile](../../../docs/production-workflows/art-flows/profiles.md). Keep the [study record](../../../docs/production-workflows/art-flows/study-record.md) and obey root art-direction, UI, and [asset-storage](../../../docs/asset-workflow.md) rules (`UE 5.8` baseline).
2. **Route by subject (peer branches—load ONLY the one you are building):**
   - **2D, UI, icons, sprites, materials, scenes, VFX, audio:** [Production packages](../../../docs/production-workflows/art-flows/production.md) (matching recipe only).
   - **Any 3D task — load [3D models (Level 2)](../../../docs/production-workflows/art-flows/3d-models.md) + ONE Level-3 subject branch:**
     - _Props, weapons, tools, containers, mechanisms:_ [3d-props-and-objects.md](../../../docs/production-workflows/art-flows/3d-props-and-objects.md) (`§1` + matching `§2–§4`).
     - _Trees, foliage, rocks, modular buildings:_ [3d-environments-and-architecture.md](../../../docs/production-workflows/art-flows/3d-environments-and-architecture.md) (`§1` + `§2` _or_ `§3`).
     - _Nonhuman creatures & animals:_ [3d-creatures.md](../../../docs/production-workflows/art-flows/3d-creatures.md).
     - _Human bodies, heads/faces, or hair:_ [character-anatomy.md](../../../docs/production-workflows/art-flows/character-anatomy.md) (`§1`, matching `§2.1`/`§2.2`, relevant `§3`, all 7 regions in `§4`), [people.md](../../../docs/production-workflows/art-flows/people.md), and (for `(M, F)` grids) [body-reference-family.md](../../../docs/production-workflows/art-flows/body-reference-family.md) + [`person-transfer.py`](../../../scripts/art/person-transfer.py).
     - _Wearables (clothes, boots, gloves, cloaks, headgear, armor — peer sibling, do NOT load human-body authoring docs):_ [wardrobe.md](../../../docs/production-workflows/art-flows/wardrobe.md) (host interface + shared rules + matching `§3` class only). Validate [`foundation-sources.json`](../../../scripts/art/person_transfer/foundation-sources.json) & [`wardrobe-sources.json`](../../../scripts/art/wardrobe-sources.json), transfer from cold-audited `Set B` Meshy `4K` donors rather than hand-carving Python geometry, fit via [`garment-fit.py`](../../../scripts/art/garment-fit.py), and check scripts with [`check-garment-scripts.py`](../../../scripts/art/check-garment-scripts.py).
   - **On-demand process modules (load only when used):** [Meshy-to-UE5 transfer](../../../docs/production-workflows/art-flows/meshy-to-ue5-transfer.md) (**Part 1** static → **Part 2** rigged gear/wearables/creatures → **Part 3** morphable human bodies/heads); [Animation authoring](../../../docs/production-workflows/art-flows/animation.md); [Prompt direction](../../../docs/production-workflows/art-flows/prompting.md#start-with-the-current-brief) + matching template only.

## Defaults and execution discipline

- Infer settings ([simple vs. full path](../../../docs/production-workflows/art-flows/README.md#quality-the-simple-and-full-paths), [step options](../../../docs/production-workflows/art-flows/README.md#step-options)), state one plan line with estimated spend (`$10` task ceiling) and next stop, then work. Model/animation generation defaults to `prototype` (`1` candidate); finished/game-ready work and other media default to `finished` (`3` directions/candidates, Human Developer picks & acceptance); `faithful` when a source exists. "Regular"/"manual"/"standard" = default roster; "Higgs field" = Higgsfield; "both" = frozen-input comparison.
- Take style strictly from the world's art direction. [Never game checks](../../../AGENTS.md#never-game-requirements-or-checks): measure pivots/swatches upfront (`0` guessed constants), inspect unmodified baselines/donors cold in Blender Cycles first, iterate on one fast whole-subject + `1:1` regional `Target | [Raw Source/Donor] | Before | After` strip (verifying unchanged-region non-regression and running a fast cold `research` spot-check before multi-minute bakes or batch fan-outs), switch after **two** failed parameter tweaks to visual diagnostic overlays (layer/mask/weight/seam heatmaps) to fix the structural root cause rather than clamping or smoothing away detail, calibrate UE 5.8 shaders/lighting/`12°–16°` cameras to match Cycles, and never cross unapproved foundation gates. Editing workflow docs never authorizes generation or game integration.
