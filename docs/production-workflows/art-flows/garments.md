# Modular garment authoring

Body-independent procedure for authoring hollow, open-cavity, multi-layer 3D wearable donors for OpenLegend before binding them onto adjustable character bodies. [People built from parts](people.md) and [Body reference families](body-reference-family.md) own shared rigging, `PersonSurfaceBinding`, 4-influence skin weights, body-hiding masks, and family qualification; this page covers only isolated garment donor generation, cavity finishing, and static multi-layer fit checks.

**This workflow has no look of its own.** Read palette, materials, construction cues, and proportions from the selected world's art direction ([art workflow §3](README.md#3-read-the-look-from-the-art-direction)) before writing prompts. Keep every garment payload, `.blend`, texture, and review board outside Git under the external asset workspace ([asset workflow](../../asset-workflow.md#where-files-belong)).

## Core rules

1. **Concrete 2D references first (`2D reference > 3D donor`).** Never procedurally sculpt or generate clothing from scratch without synchronized visual references.
2. **Ghost-mannequin in `~35°–45°` A-pose.** Reference views show the empty, hollow garment on an invisible form with zero human skin, head, hands, or mannequin hardware. Author sleeved garments in an open `~35°–45°` A-pose—never with arms hanging low against the ribs, which causes image-to-3D reconstruction to fuse ~15–20 cm of underarm webbing across the sleeve-to-torso seam.
3. **Fit on registered rest-pose character bodies, never raw low-pose donors.** In the active [nine-body reference family](body-reference-family.md), raw 2D sheets and raw Meshy body donors use a relaxed low-arm pose to expose rib/lat contours, whereas `person-transfer.py` unposes and exports all nine registered bodies in the canonical `~42°` A-pose bind rest (`Idle` animates the arms back down). Always fit and align garments against the registered rest-pose body exports (clearing any auto-assigned glTF clip on import), never the raw low-pose body donors. Keep `garment-tool.py mannequin` strictly as a fallback measurement gauge when no sculpted body exists.
4. **Visual inspection and runtime-budget honesty.** Inspect Clay, PBR, opening cavities, `Red=Backface` diagnostics, on-body fit, and blind independent critiques ([independent critique](README.md#independent-critique)) at every stage, and check triangle/byte totals against the proposed [3D runtime limits](../../limits/3d-pixel-art.md) (`A3D02`, `A3D04`, `A3D05`).

## Stage 1 — Synchronized 4-view orthographic references

Generate four lossless orthographic ghost-mannequin views (`Front`, `Back`, `Left`, `Right`) on a neutral grey studio backdrop with soft diffuse lighting and zero cast shadows, using the active multi-reference image tools and parameters in [Tools and defaults](tools.md):

- Condition `Left` and `Right` on `Front`, and `Back` on `[Front, Left]`; switch to the secondary multi-reference editor in [tools](tools.md) if a rear view hits a false-positive safety refusal.
- **Footwear:** Author **one single boot** across all four views to double effective 3D/texture density and avoid fused pairs; mirror-pair it during finishing (`--mirror-pair-spacing-x`).
- **Symmetric side views:** If one side view introduces perspective stagger on a symmetric garment, horizontally mirror the clean orthographic side profile rather than feeding staggered views to 3D reconstruction.
- **Alignment gate:** Stitch all four views with `scripts/art/garment-tool.py views-sheet` and verify that collar/waist, elbows/knees, cuffs/ankles, and hems align on the horizontal ruler lines before spending 3D credits.

## Stage 2 — 3D donor generation & cavity audit

Reconstruct a high-resolution textured 3D donor with `scripts/art/garment_providers.py meshy-multiview` (check [tools](tools.md) for current resolution, texture-model, and credit settings), then run `scripts/art/garment-tool.py inspect` immediately:

- **Choose finishing mode from measured cavities, not assumptions.** Check whether collar, sleeve, waist, and hem passages are already hollow double-walled cavities or blocked by internal diaphragms.
- **Skip provider quad remeshing on thin double-walled cloth.** Coarse provider quad remeshing (`~12k–16k` quads) spans thin cloth walls, shredding cuffs and fine lacing without removing internal diaphragms.

## Stage 3 — Structural finishing, pose alignment & layer conform

Run `scripts/art/garment-tool.py finish` (`scripts/art/garment_finish.py`):

| Donor cavity state                                                                | Mode                            | Behavior                                                                                                                                                                                                                                                                                                                         |
| --------------------------------------------------------------------------------- | ------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Naturally hollow double-walled** (clean open tunnels, zero mid-tube diaphragms) | `--hollow-mode preserve-cavity` | Tight UV-seam weld, optional pre-decimate normal-outward wall thickening (`--pre-thicken-mm`) so decimated chords never cross thin walls, un-delimited UV-preserving Collapse Decimate, non-manifold sliver cleanup, mesh-scaled pinhole sealing, and connected-component normal unification verified against the raw donor BVH. |
| **Blocked or paper-thin narrow tubes** (e.g. trousers with blind leg diaphragms)  | `--hollow-mode outer-shell`     | Conical outward-normal visibility stripping, manifold ear/sliver cleanup preserving `--keep-openings` canonical openings while inheriting neighbor UVs on sealed tears, spanning-edge splits, and zero-spike inward `EXTRUDE` Solidify with a darkened matte lining.                                                             |

Key finishing rules:

- **Retopology vs. runtime budgets:** `--retopo decimate` (default) preserves crisp sculpted stitching, lacing, quilting, and hardware on study/donor assets, whereas `--retopo quad` (`Voxel Remesh` → `QuadriFlow` → `Shrinkwrap` → Cycles PBR bake) softens fine 3D relief. Decimated donors at `~20k–28k` triangles per piece exceed multi-garment runtime character budgets (`A3D04` `40,000` skinned character triangles; `A3D02` `16 MiB` payload) when stacked—run feature-preserving retopology and LODs before shipping in live gameplay.
- **3D skeleton-driven limb alignment & region splits (never `|X|` planes):**
  - `--align-limbs-body <body.glb> --align-limbs-mode arms|legs` reads the body's rest-pose arm or leg bone chains (`upperarm`/`lowerarm`/`hand`, `thigh`/`calf`/`foot`, or standard aliases), isolates sleeves inside a 3D shoulder-to-tip tube so flared hems are untouched, preserves authored sleeve length and cuff width by default (`--sleeve-wrist-scale` is opt-in), and scales elbow ease strictly by actual forearm bend angle.
  - `--conform-over` separates sleeves from the torso by **3D proximity to the arm bone chain** (both when auto-excluding inner sleeves under sleeveless `torso` vests and when partitioning `torso_and_arms` seams). Never use vertical `|X|` plane cutoffs on rigged bodies—full-bodied builds (`F = 100%`) have wide waists and hips that cross fixed shoulder `|X|` planes.
- **Draped cloaks & UE5 Chaos Cloth proxy shells:**
  - Keep draped cloaks and mantles **full-length** by default so animated `Idle`/`Walk` clips (which lower the arms from the `~42°` A-pose rest) never show permanent side-skirt cutouts; use `--apose-cloak-lift` only for static unrigged A-pose previews.
  - Simulating both walls of a thick hollow garment directly in UE5 Chaos Cloth causes inner/outer cloth self-collision. Pass `--out-sim-shell` (supported in both `outer-shell` and `preserve-cavity` modes) to export a **single-sided outer simulation proxy** that drives the double-walled render mesh via deformer/skin-weight transfer.
- **Decoupled PBR calibration:** Remap cloth/leather roughness to the world's matte material range, pack `BaseColor` (JPEG) + `Normal`/`ORM` (PNG) after pixel edits, and tune `--dehighlight-albedo` (baked studio highlight compression) independently of `--metal-threshold` (hardware clasp/buckle metallic retention).

## Stage 4 — Verification & family handoff

1. **Per-garment 3-board Cycles audit (`garment-tool.py inspect`):** Overview (`2D Ref` vs. `Clay` vs. `PBR`), close-up opening cavities + `Red=Backface` check, wireframe + on-body fit, and `A3D` budget status in `*.garment-report.json`.
2. **Ensemble & blind critique (`garment-tool.py ensemble`):** Full-body Clay/PBR turntables, dynamically spaced benchmark comparison, stature-scaled seam close-ups, `*.ensemble-report.json`, and blind independent visual critique ([independent critique](README.md#independent-critique)) with zero P0 blockers.
3. **Hand off to `people.md` for family binding:** Static fit on one body does not qualify an adjustable character kit. Refit and bind finished garments across the active [body reference family](body-reference-family.md#10-the-shirt-is-part-of-acceptance) through `scripts/art/people.py` (`PersonSurfaceBinding` + shared 4-influence skinning) and verify `Idle`/`Walk`/`Run` motion with body-hiding masks off.
