# Art workflow

One shared procedure for every OpenLegend art request: concept studies, character sheets, UI kits, icons, props, weapons, foliage, architecture, 3D characters and creatures, materials, VFX, motion, and production files. Developer states what they want; the agent handles the brief, tool execution, file management, comparison sheets, and S3 preservation. On the full path, Developer decides at three points—direction, candidate, and acceptance (plus reference views before 3D spend under `exact` fidelity). On the simple path, the workflow delivers one usable result quickly for review. The goal is studio-grade craft, believability, and originality—never merely a passing script or exported file.

**The workflow has no look of its own.** It never hardcodes style, palette, proportions, pixel treatment, or interface character. It reads those from the selected world's art direction ([§3](#3-read-the-look-from-the-art-direction)), so visual direction can evolve—and other authored worlds can bring their own aesthetic—without rewriting these operational pages.

The [feature specification](../../projects/art-workflow-feature-spec.md) records why the system works this way; these pages own the active procedure.

## Start here: how to select and read companion docs

Read **[How to read and use the art workflow docs](reading-guide.md)** first whenever choosing which workflow pages apply to a task. This page (`art-flows/README.md`) owns **Level 1 (Universal Art Foundation)**—principles and lifecycle stages shared by _every_ 2D, UI, VFX, audio-visual, and 3D asset. All medium-specific, process-specific, and subject-specific detail lives in dedicated child branches so unrelated topics never distract the work at hand:

- **Shared look-ups (read only the matching entry):** [Tools and defaults](tools.md) (`#default-roster` + active tools) · [Deliverable profiles](profiles.md) (one subject profile) · [Art prompt direction](prompting.md) (matching operation only) · [Study record](study-record.md) · [Mistakes & failure-mode archive](mistakes-and-learnings.md) (matching section only) · [Supervisory art watchdog](supervisory-watchdog.md) (supervisory/manager threads only; authoring workers skip).
- **2D, UI, sprites, materials, scenes, VFX & audio:** [Production packages](production.md) (matching asset recipe only).
- **Level 2 — Universal 3D Foundation (inherited by all 3D work):** [3D models](3d-models.md).
  - _Cross-cutting 3D process modules (load only when used):_ [Generated 3D donor transfer (`Meshy`/`Tripo` → UE5)](meshy-to-ue5-transfer.md) · [Interactive Blender MCP (live diagnostics & surgical polish)](blender-mcp.md) · [Animation authoring](animation.md).
  - _Level 3 — Peer 3D subject branches (siblings; load **only** the branch you are building):_
    - [3D props, weapons, tools & mechanisms](3d-props-and-objects.md)
    - [3D environments, trees, foliage & modular architecture](3d-environments-and-architecture.md)
    - [3D nonhuman creatures & animals](3d-creatures.md)
    - [3D human bodies, heads & hair](character-anatomy.md) (+ [People built from parts](people.md) and, for multi-slider body grids, [Body reference families](body-reference-family.md))
    - [3D wearables & modular wardrobe](wardrobe.md) (consumes an approved body strictly through its thin host interface—do **not** load human-body authoring docs to build clothing or armor)

**Subject gates apply on both quality paths.** Check the subject's accepted design before choosing a source. For any new 3D person, [PPL01–PPL03](../../maintainers/art/people.md) require canonical bodies, adjustable face/hair, and separate removable clothing; `prototype` quality never permits a rejected stock body or fused one-piece clothed character.

## Contents

1. [Universal art principles (all media)](#universal-art-principles-all-media)
2. [Ask for art](#1-ask-for-art)
3. [Request settings](#2-request-settings)
4. [Read the look from the art direction](#3-read-the-look-from-the-art-direction)
5. [The seven stages](#4-the-seven-stages)
6. [Review with Developer](#5-review-with-developer)
7. [Spending](#6-spending)
8. [Working files, IDs and records](#7-working-files-ids-and-records)
9. [Compare tools or methods](#8-compare-tools-or-methods)
10. [Preserve and resume](#9-preserve-and-resume)
11. [Completion](#10-completion)

---

## Universal art principles (all media)

Every art workflow—whether 2D illustration, UI frames, icons, material studies, VFX, or 3D assets—obeys eight universal rules:

1. **The approved visual source is the sole target—and missing visual or construction references must be generated, never invented from procedural math.** Keep approved concepts or `Set A` reference images directly beside the work at every stage. When an earlier rendered output exists, place it to the side strictly as a **minimum-quality non-regression floor to surpass**—never imitate an earlier output's compromises where it fell short of the reference, and never regress below what already worked. Whenever a requested deliverable, distinct structural state, or key pose/view lacks an approved visual reference or matching construction source, **generate or acquire the proper reference and construction source** (within authorized task spend, or pause to request budget) rather than inventing artwork, forms, or textures from ad hoc procedural code or pixel arrays ([details](#keep-the-visual-source-authoritative)).
2. **In-context assembly truth (`Set A`) precedes isolated part views (`Set B`), and `Set B` must match `Set A`'s structural state.** Whenever a separable part attaches to or layers over a host (an ornament on a UI panel, a lid on a container, a scabbard on a belt, harness on a mount, or clothing on a body), lock **Set A (assembled in-context on the exact approved host)** first to govern proportions, contact seating, and silhouette, then derive **Set B (isolated neutral-lit part views + surface swatch)** from `Set A` in the **exact same structural configuration**—verifying `Set B` against `Set A` before downstream reconstruction rather than trying to warp a mismatched source later in code.
3. **Visual fidelity of the complete finished state in cold native-resolution holistic inspection is the ONLY real acceptance test—never verify from downscaled multi-panel sheets, never scan only a prior bug list, and never let numeric receipts declare an output clean.** Assembled multi-panel overview boards are downscaled by vision encoders and hide warped bakes, curled trims, seam holes, and proportion/tailoring drift; **never inspect downscaled multi-panel overview boards for visual verification, defect checking, or reference comparison** (use overview grids strictly for cross-family layout/progression _after_ every individual panel passes at native resolution). Every time an output is rendered, open **full-resolution native single-panel renders** (both whole-subject framing and `1:1` native-pixel regional crops, `≤ 4–6` panels per strip with `0` downscaling) directly beside the matched visual reference and aligned raw source, and inspect **cold in two mandatory passes** before reading any JSON metric, drift counter, or pass log: **(Pass 1) whole-subject silhouette, proportions, landmark seam placement, and structural cut vs. the visual target first** (deliberately setting aside the previous round's micro-bug list so bug-list tunnel vision never misses broad shape or fit errors), followed by **(Pass 2) top-to-bottom full-frame pixel scan across every corner of the native image** (including regions outside a crop's nominal focus). Evaluate **standalone/foundational assets** complete on their own merits (never excusing defects because a future layer might cover them), and evaluate **layered/assembled deliverables** in their **actual finished consumer-equivalent state**—with runtime layer-tuck hooks and interior occlusion/clipping masks active on temporary review copies (preserving open-edge overlap buffers while testing unequipped/standalone states on dedicated panels, so authors never distort visible outer artwork to chase invisible deep-interior overlaps that runtime masks out). Place a **matched visual reference beside every evaluated state or pose** (never judging complex states or poses in a vacuum), own **every pixel in the frame**, and **never declare an output `"clean"` or `"verified"` from passing script numbers while any visible defect remains in the rendered image** ([details](#holistic-visual-check-first--take-the-blinders-off)).
4. **Inspect the unmodified baseline first, iterate from clean upstream sources on one fast Tier-1 strip, and run an unprimed cold spot-check before locking or fanning out.** Measure exact dimensions, anchors, and color swatches upfront (`0` guessed constants). Render the unmodified upstream input or raw transfer **before** writing calibration or filtering code—when it already meets the target, add nothing (`Less is more`). Always rebuild from the clean upstream source rather than stacking patches onto an already-degraded intermediate. Test any needed change on **one fast representative specimen** (`Target | [Aligned Raw Source/Donor] | Clean Before | Candidate After`, whole-subject + `1:1` regional crops), verify zero unintended drift outside the edited region/variant, **revert immediately** if adjacent quality regresses, and pass a **fast unprimed `research` subagent cold visual check (`1–3` images) on the Tier-1 `1:1` strip before declaring a piece clean or launching multi-minute bakes, variant grids, or engine cooks** ([details](#matched-scale-comparison)).
5. **Two-pass diagnostic escalation (zero blind parameter looping or clamp/smoothing cover-ups).** If two consecutive parameter tweaks on the same defect fail to clear it—or trade one artifact for another—**do not run a third blind constant guess, and do not hide the artifact by clamping outputs or smoothing away target detail**. Switch modes immediately to **visual root-cause isolation**: render or plot the intermediate state directly (isolated layer/nine-slice/alpha bounds in 2D/UI; active weight/mask heatmaps, multi-part seam ownership, correspondence vectors, or raw stage outputs in 3D—using [Interactive Blender MCP](blender-mcp.md) when live 3D inspection and in-place fix prototyping speed up isolation) so the spatial cause (misplaced mask border, axis-sign flip, structural topology/source mismatch, or uncalibrated consumer display) is directly visible, then fix that structural mechanism or present a genuine capability/budget tradeoff to Developer.
6. **Preserve intentional detail; never game checks, weaken thresholds, or invent arbitrary proxy caps.** Real artwork contains crisp edges, high-contrast strokes, and steep local gradients. Never apply global smoothing, blur-ratio equalization, non-uniform stretching, or crude placeholder substitutions to make a check print `PASS` ([root rule](../../../AGENTS.md#never-game-requirements-or-checks)). Equally, **never weaken validation thresholds or skip checks on difficult cases** to excuse visible defects, and **never introduce arbitrary proxy caps** (such as script line-count caps or rigid global part/chart count quotas) that push agents to fragment code or distort artwork to satisfy a number while degrading visual quality.
7. **Pin canonical inputs in manifests, keep maintained scripts stage-modular, and quarantine degraded legacy paths.** Resolve active inputs from committed manifests with SHA-256 verification and `forbiddenInputs` blocklists; retiring a rejected source retires every downstream derivative or cache built from it unless independently re-verified cold. Inspect and adapt existing maintained scripts (`scripts/art/*`, `apps/unreal/tools/*`) when their upstream outputs pass cold `1:1` parity against the raw source—keeping orthogonal stages (raw-source conversion/bake, fitting, rigging/deformation, and review rendering) modular and stage-cached so localized edits cannot silently perturb already-qualified stages, and ensuring downstream passes assert rather than erode upstream stage invariants (never running generic topology, boundary-erosion, or smoothing filters after deliberate cuts or bakes). Conversely, before trusting any inherited script or cached stage intermediate (`.blend`, `.npz`, baked map), inspect its output cold `1:1` beside the raw source: if an inherited script or cache degrades the raw source through smoothing melts, detail deletion, or procedural synthesis, **retire and replace that superseded path cleanly** rather than piling patches onto degraded state ([root rule](../../../AGENTS.md#core-principle-less-is-more)). Keep top-of-file invariant headers and inline "why" comments current.
8. **Honor hard cross-layer foundation gates (even during `1:00–8:00 AM` quiet hours).** Never build dependent downstream layers onto an unapproved foundation layer whose revision would force redoing the downstream work.

---

## 1. Ask for art

Only the wanted result is required; every other setting has a sensible default.

- "Make concept art for Tavin Vale. Three directions."
- "Turn this character sheet into a finished, rigged 3D model for the game. Keep the face and the coat exactly."
- "Use the Standard flow for a quick prototype of this lantern: one static model with simple materials, to inspect its shape."
- "Generate this character with idle and walk animations."
- "Animate this saved model with a reaching motion; keep its rig and materials."
- "Polish and finalize that prototype for its selected gameplay use."
- "Use the Higgsfield flow for a UI style study: three directions, study only."
- "Make production-ready models of the wattle wall panels, intact and damaged."
- "Concepts with Nano Banana Pro, then 3D with Meshy; stop after I pick a model."
- "Refine the selected chest material; keep its shape and colours."
- "Resume study `2026-11-02-mara-reed-3d` from candidate m02."

These are examples, not reserved commands. "Regular", "manual", and "standard" all mean the default tool roster; "Higgs field" means Higgsfield; `/ol-design` invokes this same workflow.

## 2. Request settings

### Request and stopping point

Infer every setting from the request and conversation; ask only when a consequential choice cannot be inferred ([§5](#ask-only-what-changes-the-work)).

| Setting    | Meaning                                                                                                                                                                      | Default when not given                                                                                                                                            |
| ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Result     | The subject and what should exist at the end.                                                                                                                                | Required.                                                                                                                                                         |
| Profile    | The kind of subject: UI style, general style, asset/icon, character, creature, material/environment, motion, UI system, custom.                                              | Inferred; see [profiles](profiles.md).                                                                                                                            |
| Finish     | `study`, `production`, or `integrate` (below).                                                                                                                               | Inferred from the wording.                                                                                                                                        |
| Quality    | The simple path (`prototype`) or the full path (`finished`) ([below](#quality-the-simple-and-full-paths)); independent of file type and stop point.                          | `prototype` for model and animation generation; `finished` for a finished or game-ready asset, "polish/finalize", and every other request.                        |
| Steps      | Options that change one step without changing the path: concepts, views, candidates, cleanup, rig, animations, motion, materials, format, critique ([below](#step-options)). | The path's defaults, minus [what supplied material already covers](#what-supplied-material-skips).                                                                |
| Fidelity   | How closely to follow a supplied or selected source: `exact`, `faithful`, or `interpretive`, plus named **locks** and **free** areas ([below](#fidelity)).                   | `faithful` when a source is supplied or selected; otherwise not applicable.                                                                                       |
| Tools      | Platform and model per stage, or a preset: `standard`, `higgsfield`, `both` ([tools](tools.md#presets-and-overrides)).                                                       | `standard`: the default roster in [tools](tools.md#default-roster). A named tool replaces the default for its stage only.                                         |
| Candidates | How many alternatives each stage produces.                                                                                                                                   | Full path: 3 concept directions, 1 reference set per picked concept, 3 model candidates. Simple path: 1 of each. 1 of everything else; a focused edit produces 1. |
| References | Supplied images, saved candidate IDs, or approved art, each with a stated role (identity, material, palette, construction, composition, example to avoid).                   | Approved art for the same subject, if any.                                                                                                                        |
| Selection  | Who decides at each decision point.                                                                                                                                          | Developer. "Choose for me" or "pick the best" delegates the choice within the request's scope.                                                                    |
| Stop       | The last stage to complete.                                                                                                                                                  | The end of the inferred finish.                                                                                                                                   |
| Budget     | The task's spending ceiling ([§6](#6-spending)).                                                                                                                             | $10 per task under the [spending policy](../../../.agents/rules/verification.md#spending).                                                                        |
| Resume     | An exact study, candidate, or revision to continue.                                                                                                                          | A new study.                                                                                                                                                      |

**Finish.** "Study", "explore", "concept", and "compare" end at **study**: reviewable alternatives with saved sources and construction notes. "Production-ready", "export", "game-ready files", and "a model for the game" mean **production**: usable files checked against their consumer without installing them in the game. "Implement in the game" or "put it in the world" means **integrate**: production plus game integration and verification. "Use it" follows the scope of the preceding selection or proposal. Do not silently turn an implementation request into a study, or "looks good" into permission to integrate.

**Plan line.** Before the first paid step, state the resolved settings in one or two lines with the cost estimate and next decision point, then continue within existing authorization. Example: _"Spear from this sheet → finished FBX/GLB, exact blade and bindings, default tools, three candidates if no accepted reusable source fits; estimated cost ~$1.50 within the $10 task ceiling; next stop: pick a model."_ Fill estimates from the actual operation (`$0` for local reuse). Silence never approves spending or scope outside existing authorization.

### Quality: the simple and full paths

Every request runs on one of two paths:

- **Simple path (`quality=prototype`):** produces one usable result quickly to inspect, test in the consumer, or build on later.
- **Full path (`quality=finished`):** produces finished art—alternatives, Developer picks, full cleanup, polished motion, complete checks, independent critique, and Developer acceptance.

Both obey the world's art direction, subject identity/proportion rules, and S3 preservation rules, and neither integrates into the game unless requested.

| Wording in request                                                                           | Path   |
| -------------------------------------------------------------------------------------------- | ------ |
| "prototype", "quick", "rough", "blockout", "draft", "just to see it"                         | Simple |
| "finished", "final", "polished", "full", "game-ready", "production-ready", "polish/finalize" | Full   |

**Resolution rules.** An explicit quality word wins ("a quick model for the game" → simple; "a finished model" → full). Destination phrases alone ("for the game") choose neither. Asking to compare or pick ("three candidates", "stop after I pick a model") gives that step the full path's candidate count and pick on either path. Without a quality word, model and animation generation default to `prototype` (`finish=production`, 1 candidate), while finished/game-ready assets and all other requests (concepts, UI kits, materials) default to `finished`.

**Finalize later.** "Polish/finalize this model" reopens a simple-path output via [Polish or finalize a selected model](production.md#polish-or-finalize-a-selected-model), repairing only what final use requires while preserving working rigs, clips, and materials, followed by full-path checks and Developer acceptance.

| Stage      | Simple path (`prototype`)                                                                                                                  | Full path (`finished`)                                                                                                                                              |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 Brief    | Target result, subject look rules, real size, and required states/clips; ask only for an unresolved consequential fact                     | Full [brief](#stage-1--brief-no-spending): Look block, game facts/states, locks, references, play checks, and plan line                                             |
| 2 Explore  | Skipped when source supplied; otherwise 1 concept with no stop                                                                             | Skipped when source supplied; otherwise 3 distinct directions on a comparison sheet → Developer picks one                                                           |
| 3 Prepare  | 1 clean primary reconstruction view (cropped if clean, otherwise generated)                                                                | Clean multi-view or specimen set checked for alignment agreement; shown before 3D spend when no prior concept exists or under `exact` fidelity                      |
| 4 Make     | 1 candidate                                                                                                                                | 3 model candidates (or 1 kit) compared on one sheet → Developer picks one                                                                                           |
| 5 Finish   | Minimal cleanup blocking stated use; compatible rig where motion is needed; keep adequate materials                                        | Full cleanup, topology/material discipline, rig + extreme-pose checks, rough consumer rehearsal first, polished clips                                               |
| 6 Check    | [Prototype check](#prototype-path): export loads, form and scale match, clips play cleanly on target, and one look check in named consumer | Strict budget report, consumer look check, play checks, matched-scale comparison sheet, and blind [independent critique](#independent-critique) → Developer accepts |
| 7 Preserve | Upload meaningful outputs and sources to S3; record exact references                                                                       | Same S3 preservation rules                                                                                                                                          |

#### Prototype path

1. Reuse or generate one suitable candidate from the brief and references. Animation-only requests keep the supplied model and rig.
2. Produce only the required geometry, basic materials, and clips (reusing compatible motion first via [Animation authoring](animation.md); cyclic motions loop cleanly, one-shots finish cleanly; deliver real asset data, never video substitutes).
3. Reopen the actual exported file, verify form, real-world scale, loading, and playback in the named consumer, fix blockers to the stated use, archive outputs/sources to S3, record remaining cosmetic limits, and stop.

### Step options

Name an option to override a single step while keeping the path's other defaults:

| Option       | Controls                           | Values                          | Simple path                                   | Full path                                                                                                             |
| ------------ | ---------------------------------- | ------------------------------- | --------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| `concepts`   | Ideation and concept art (Explore) | `skip` or direction count       | `skip` if source supplied, else `1`           | `skip` if source supplied, else `3`                                                                                   |
| `views`      | Reference views (Prepare)          | `front` or `set`                | `front` (1 clean front view)                  | `set` (`Front`, `Back`, `Left`, `Right` + macro where needed)                                                         |
| `candidates` | Models or kits made (Make)         | Integer                         | `1`                                           | `3` models; `1` of other asset types                                                                                  |
| `cleanup`    | Source finishing (Finish)          | `minimal` or `full`             | `minimal`: normalize and clear blockers       | `full`: complete [3D](3d-models.md#step-7--clean-and-normalize-in-blender) or [package](production.md) finish         |
| `head`       | Person's head handling (Finish)    | `auto`, `keep`, or `generated`  | `keep` (`auto` when asked to fix a face)      | `auto`: diagnose surface vs. shape under [People](people.md)                                                          |
| `rig`        | Rigging route                      | `auto`, `none`, or named rig    | `auto`                                        | `auto`                                                                                                                |
| `animations` | Clip coverage                      | `auto`, `none`, or clip list    | `auto`                                        | `auto`                                                                                                                |
| `motion`     | Animation polish                   | `rough` or `polished`           | `rough`: clear poses, loops, contacts         | `polished`: full [motion order](../assets-and-animation.md#4-produce-motion-that-serves-an-action)                    |
| `materials`  | Surface finishing                  | `auto`, `simple`, or `preserve` | `auto`: resized generator maps / simple setup | `auto`: world production notes + [consumer materials](production.md#materials-and-textures)                           |
| `format`     | Export format                      | `auto` or explicit format       | `auto`                                        | `auto`                                                                                                                |
| `critique`   | Blind independent critique (Check) | `skip` or `run`                 | `skip`                                        | `run` for substantial studies, production packages, and new characters, wearable kits, or creatures; otherwise `skip` |

How `auto` resolves:

- **`rig=auto`:** Reuse a compatible existing rig; add rigging only when articulation/deformation is required (static objects need none).
- **`head=auto`:** Active on the full path or when asked to fix a face on either path. Diagnose geometry vs. surface paint/shader issues first; follow [People built from parts](people.md) for modular characters (or standalone repair on retained single-mesh studies).
- **`animations=auto`:** Modular assets sharing a canonical Unreal `USkeleton` omit embedded clips (clips live as shared `AnimSequence` assets). Animated walking characters require `Idle` and `Run` (plus `Walk` for ordinary locomotion) on their skeleton, plus any named actions.
- **`materials=auto`:** Preserve adequate existing materials; prototypes keep resized generator maps; full-path assets follow world production notes and shared consumer materials.
- **`format=auto`:** Export the consumer's native exchange format (**FBX**, **glTF 2.0 `.glb`**, or **USD** for Unreal Engine 5 Interchange; PNG/SVG/WAV etc. for 2D/UI/audio packages), retaining editable masters.

Common natural-language shortcuts: `"Pick the best yourself"` delegates decisions B/C (recorded as `agent-selected`, never `owner-approved`); `"Just one candidate"` sets `candidates=1`; `"Skip the critique"` sets `critique=skip`; `"No concepts"` sets `concepts=skip`; `"This is scratch"` keeps throwaway trials local; `"Stop after the model"` stops at decision B.

### What supplied material skips

| Supplied input                                     | Skipped / shortened work                                                                                                                             |
| -------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| Character sheet, concept, or approved art          | Skips Explore (`concepts=skip`); brief fills directly from the art and game facts.                                                                   |
| Views already meeting clean reconstruction rules   | Cropped directly at equal scale; only missing or conflicting views are generated.                                                                    |
| Saved model or candidate                           | Skips generation; starts at Finish ([animate](animation.md#animate-a-saved-model) or [finalize](production.md#polish-or-finalize-a-selected-model)). |
| Compatible rig / clips / head / adequate materials | Preserved and reused without redundant regeneration.                                                                                                 |
| Approved finished asset                            | Only the requested focused edit runs, followed by impact-scoped rechecks.                                                                            |

### What no option removes

- **Consumer & visual check:** Every game-bound asset requires technical file validation against consumer budgets **plus** cold visual inspection and a look check inside the named runtime consumer (for OpenLegend 3D assets, Unreal Engine 5 under both Lumen studio lighting and the active `apps/unreal` client profile). `exact` work always includes a matched-scale comparison sheet (`faithful` includes it on the full path).
- **Preservation:** Upload every meaningful output (concepts, views, all generated candidates including unselected ones, sheets, captures, editable masters, final exports) to private S3 as soon as its batch finishes. Asset binaries never enter Git, provider URLs expire within days, and local folders are caches, not archives.

### Fidelity

| Level          | Locked                                                                                                            | Free                                                                                                          | Typical phrasing                                 |
| -------------- | ----------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- | ------------------------------------------------ |
| `exact`        | Every visible detail: shapes, proportions, colors, textures, markings, fastener counts, and left/right asymmetry. | Only unshown surfaces, continued seamlessly from the visible design without inventing new motifs.             | "Exactly as shown", "production of this design". |
| `faithful`     | Identity: silhouette, proportions, key parts and their sides, palette, signature marks, plus named locks.         | Occluded construction, micro-detail density, budget simplification, material translation to the world's look. | Default when a source is supplied or selected.   |
| `interpretive` | Only explicitly named locks.                                                                                      | Redesign for craft, readability, and gameplay; present options when altering identity features.               | "Use this as inspiration", "make it better".     |

Record every consequential judgment (resolving conflicting views, inventing hidden undersides/backs, construction simplifications) in the study record's **Interpretations** list.

#### Keep the visual source authoritative

1. **Images over prose or intermediates:** Approved 2D concepts and `Set A` views remain active inputs throughout authoring and review. Pass actual reference images to makers and critics—never prose summaries alone. Derived turnaround views and generated intermediates are reconstruction aids, never likeness overrides when they contradict the approved target.
2. **Two-set references for separable parts (`Set A` → `Set B`):**
   - **Set A (in-context assembled ground truth first):** Condition directly on a distortion-free render or specimen of the **exact approved host** so proportions, contact landmarks, and fit align `1:1`. Never feed an assembled on-host image directly into part generation when the part must remain separable, and never non-uniformly stretch a part authored for one host onto mismatched proportions.
   - **Set B (isolated part construction + macro surface views second):** Condition the primary isolated view on `Set A`, and derive remaining orthographic angles plus a flat-lit `Macro` surface swatch strictly from that isolated anchor under even diffuse light (`0` harsh highlights or cast shadows, while retaining full tonal and texture richness). Audit `Set B` against `Set A` across alignment rulers before paid reconstruction.
3. **Pinned manifests & contamination cascade:** Store active input packages, hashes, roles (`sole_visual_target`, `geometry_donor`, `regression_floor_only`), and `forbiddenInputs` in committed manifests. Fail closed at CLI startup (`assert_not_forbidden_source()`) on retired or unpinned files and log every consumed file + SHA-256 in `receipt.json`. Retiring a contaminated source automatically retires every downstream derivative or cache built from it unless independently verified cold across all views. If required S3 inputs fail to restore or an independent target lacks a clean source, pause dependent work (or commission the missing clean source within authorized budget)—never substitute stale local files or average neighboring candidates.
4. **Maintained pipelines & domain-appropriate operations:** Inspect and adapt existing maintained scripts (`scripts/art/*`, `apps/unreal/tools/*`) rather than coding parallel scripts from scratch; keep top-of-file invariant headers and inline "why" comments updated whenever a failure mode is solved. Construct and deform artwork in the intrinsic space of its medium rather than via arbitrary coordinate-box multipliers, synthetic math blobs, or chained monkey-patch scripts.

---

## 3. Read the look from the art direction

Before writing a brief, read the selected world's art direction—for the bundled world, [Current direction at a glance](../../../art-direction/decisions.md#current-direction-at-a-glance) and only the subject owners it links. Copy into the brief's **Look** block:

- target aesthetic and explicit style rejections;
- proportion and real-world scale rules for this subject;
- permitted references, their roles, and generator-upload rights;
- production notes affecting asset vs. renderer ownership;
- required review conditions (camera distance/FOV, lighting states, motion).

If a request conflicts with accepted art direction, complete independent preparation and ask Developer before paid generation. Never write style rules into these workflow pages.

### Scripted steps

Document each script beside the step it performs. Link the source or preserved recipe and name the choices it controls. Include any downstream step that overrides them and how to tell which result reached the viewer. The [landscape build](../unreal/landscapes.md#match-the-build-before-comparing) illustrates this for public and private tree models.

Trace new or revised principles through commands, presets, script defaults and the code that uses the output. When a tool changes, check it against the governing principle. Update affected tools and instructions together. If a fix falls outside the request, flag the mismatch and identify the stale command so it cannot be mistaken for the current recipe.

Before rerunning a step, check what the script actually does, including hard-coded choices, against the current brief and principles. Verify the selected inputs and effective settings. For production revisions, rebuild from the first affected step and compare with the retained result in the intended viewer or game.

---

## 4. The seven stages

Skip stages already answered by supplied inputs. Route-specific execution lives in the companion pages mapped in the [reading guide](reading-guide.md).

```mermaid
flowchart LR
    B["1 Brief"] --> E["2 Explore"]
    E --> A{"Developer<br/>picks direction"}
    A --> P["3 Prepare"]
    P --> M["4 Make"]
    M --> C{"Developer<br/>picks candidate"}
    C --> F["5 Finish"]
    F --> K["6 Check"]
    K --> D{"Developer<br/>accepts"}
    D --> S["7 Preserve & hand off"]
    D -->|"send back"| F
```

### Stage 1 — Brief (no spending)

1. Read the request, prior decisions, existing study records for the subject, and the [Look](#3-read-the-look-from-the-art-direction).
2. Inspect every supplied reference directly. Record one line per reference: contribution, elements to ignore, and rights (`reference-only`, `licensed`, `first-party`). Pass references through each tool's actual image input—never as text paths a provider cannot read.
3. Read game facts from their owners: identity, real dimensions in metres/pixels, handedness/held items, supported actions, and **visible states recorded by the simulation** (`intact`/`damaged`, `full`/`depleted`, `lit`/`cold`).
4. Check reusable approved assets, [library sources](tools.md#library-sources), and existing modular parts before planning new generation.
5. Record the brief in `art-direction/studies/<study-id>/README.md` ([outline](study-record.md#brief)), including required outputs, [play checks](profiles.md#play-checks), and the plan line.

**Stop:** Deliver here if only a brief or prompt was requested; otherwise continue within authorized scope.

### Stage 2 — Explore (only when no approved visual source exists)

1. For an unfamiliar output class, generate and inspect one specimen before running a batch.
2. Generate distinct design directions from the brief (differing in silhouette, construction, or identity—not merely color tint), setting model, quality, resolution, aspect ratio, and background explicitly ([tools](tools.md#default-roster)).
3. Lock one anchor image per direction before deriving companion pieces; use targeted edits to repair localized flaws and keep the earlier image whenever an edit degrades quality. Put real typography over UI art in a layout tool rather than judging generated text.
4. Present a labeled [comparison sheet](#comparison-sheets).

**Produces:** `c01…` with exact prompts and settings. **Stop:** Decision A (Developer picks a direction; studies end here; simple path continues with 1 concept).

### Stage 3 — Prepare

Convert the selected concept into clean construction inputs for Stage 4:

- **3D assets:** clean orthographic/long-lens reconstruction views ([3D view rules](3d-models.md#step-3--make-clean-reference-views)) checked across horizontal alignment rulers (using `Set A` → `Set B` for separable attachments or wearables).
- **UI kits / sprites / materials:** neutral specimen arrangements, direction/pose tables, or target surface contexts ([profiles](profiles.md)).

**Check:** Views agree on scale, silhouette, part counts, colors, and left/right asymmetry. **Stop:** Under `exact` fidelity (or when no prior concept existed on the full path), obtain Developer view approval before paid Stage 4 generation.

### Stage 4 — Make

Estimate cost against the `$10` ceiling, generate or construct candidates (`m01…` for models, `k01…` for kits), save raw outputs unchanged with job IDs/settings, upload immediately to private S3, and inspect the actual files cold.

**Stop:** Decision B when `candidates > 1` (Developer selects a candidate).

### Stage 5 — Finish

Bring the selected candidate to the consumer contract through the matching subject guide ([reading guide](reading-guide.md)). Repair editable sources rather than patching exported binaries, and document each repeatable [script beside the work](#scripted-steps).

**Produces:** Finished revisions `f01…` and editable masters.

### Stage 6 — Check

1. Validate final exported consumer files against technical budgets and format contracts.
2. Inspect cold in a neutral reference environment **and** inside the named runtime consumer under representative viewing, scale, and lighting conditions (using the [packaged Unreal player](../unreal/art.md) for Unreal acceptance), running applicable [play checks](profiles.md#play-checks).
3. Build a [matched-scale comparison sheet](#matched-scale-comparison) against the visual target and list any remaining differences.
4. Run a blind [independent critique](#independent-critique) where required by the path/profile, and fix confirmed Blocking findings at their owning stage.

**Stop:** Decision C (Developer acceptance). Outside **`1:00 AM–8:00 AM` local time**, `/goal` or autonomous modes never waive Developer acceptance stops unless explicitly delegated. During **`1:00 AM–8:00 AM` local time**, snapshot provisional same-layer milestones (`agent-selected (provisional)`) and keep working—**except at hard cross-layer foundation gates** where building dependent downstream assets onto an unapproved upstream foundation would force redoing the work; at those hard gates, save all review boards/snapshots cleanly and switch only to genuinely independent already-authorized tasks (or stop cleanly if none exist).

### Stage 7 — Preserve and hand off

Archive all study and package outputs to S3 ([§9](#9-preserve-and-resume)), finalize the [study record](study-record.md), and report exact deliverables, paths, verification status (`created`, `checked for consumer`, `archived`, `owner-selected`, `integrated`), incurred cost, and any open gaps.

---

## 5. Review with Developer

### Holistic visual check first — take the blinders off

Before reading `gate_summary.json`, `receipt.json`, or numeric counters on **any** output:

1. **Never use downscaled multi-panel overview boards for visual verification or comparison—run a two-pass holistic cold check on full-resolution native single-panel renders:** Multimodal vision encoders downscale large multi-panel montages (shrinking 12-to-30-panel sheets until warped bakes, curled borders, seam holes, text/icon legibility, and tailoring distortions disappear), while multi-round bug fixing creates **bug-list tunnel vision** (scanning only the coordinates of the previous round's bug and declaring the image `"clean"` while looking straight past major silhouette errors or defects elsewhere in the same frame). Reserve multi-panel overview grids strictly for checking cross-family layout and progression _after_ individual renders pass, and open **un-downscaled native full-resolution single-panel renders** (paired with compact `1:1` native-pixel regional comparison strips, `≤ 4–6` panels per image, `≥ 512×512 px` per cropped region) directly beside the matched visual reference and aligned raw source in **two mandatory passes**:
   - **Pass 1 — Whole-subject silhouette, proportions & structural cut first:** Forget the previous round's micro-bug list and ask with fresh human eyes: _"Do the outer silhouette, shoulder/limb proportions, seam placement relative to joints, waist-to-hip cut line, posture, and volume match the visual target?"_
   - **Pass 2 — Top-to-bottom full-frame pixel scan second:** Scan every corner of the native frame from top to bottom—explicitly including background or adjacent anatomy/gear visible outside a close-up crop's nominal subject—checking linear motif straightness, rims/piping, overlap junctions, surface finish, and posed deformation. Write down visual defects first; check `receipt.json` input provenance (`SHA-256` against the pinned manifest) and numeric counters second.
2. **Numeric passes never certify visual quality, override visible defects, or justify weakened thresholds.** A `0.000` delta against an uninspected upstream file only proves an upstream defect was copied accurately, and mechanical defect counters (`0` intersections, `0` inverted faces, `report --strict`) say nothing about whether the artwork actually looks right. Never call a render `"clean"` while a visual defect remains on screen, never skip or relax checks on difficult states, and always run an unprimed `research` subagent cold visual check on the Tier-1 `1:1` strip before locking an asset or advancing across a batch boundary so authoring confirmation bias is caught immediately.
3. **Own every pixel in the frame, and judge the actual finished presentation state.** Inspect proportions, every component part of the subject, edges/seams, surface finish, camera perspective (`0%` aspect squish), and lighting/reflections. When qualifying a standalone or bare foundational asset, never excuse a visible flaw because an earlier stage produced it or because a future layer might cover it. Conversely, when qualifying an assembled multi-layer deliverable (such as dressed characters, modular gear, or layered UI), render with **all runtime state hooks, tuck variants, and deep-interior occlusion/clipping masks active on temporary render copies** (keeping open-edge overlap margins unmasked and checking unequipped states separately) so cold inspection judges what the player actually sees rather than triggering destructive edits over invisible interior triangles.
4. **Enforce two-pass diagnostic escalation.** Pair cold visual review with pre-flight invariants; if two consecutive parameter tweaks fail to clear a structural flaw (or trade one artifact for another), stop guessing constants and render a direct diagnostic isolation overlay ([Principle 5](#universal-art-principles-all-media)) to locate and fix the upstream cause.

### Comparison sheets

- One sheet per decision, every candidate labeled by ID on the same neutral background, scale, and viewing angle, with **exact `1:1` isotropic pixel aspect ratios (`0%` X/Y crop squish)** and **complete uncropped subject bounds** across all states and poses.
- Pair multi-candidate or multi-variant overview grids (for cross-family consistency) with dedicated **`1:1` native-pixel regional close-up strips (`≤ 4–6` panels per image)** whenever fine detail, joints, seams, faces, hardware, or small UI elements matter.
- Present the complete core comparison suite inline in the conversation (copying review boards to the active artifact directory on Windows when embedding inline alongside clickable `file:///C:/...` links), never only a tiny changed crop or raw local path.

### Matched-scale comparison

1. **Adjacent visual target, aligned intermediate source, and side regression floor:** Place the **original approved reference (`Set A` / concept)** directly adjacent to the current result at matched scale, framing, and pose across both whole-subject views and `1:1` regional crops. Whenever work transfers or adapts an **intermediate construction source** (such as a raw generated 3D sculpt donor or isolated `Set B` plate), place that **aligned unmodified intermediate source** directly beside the candidate (`Target | [Aligned Raw Source/Donor] | Candidate`) so lost detail or distortion is immediately attributable. Keep any **prior approved rendered output** to the side strictly as a **minimum-quality floor to surpass**—never wedged between target and candidate, and never treated as a target whose old flaws equal "parity."
2. **Isolate one variable at a time (asset truth vs. consumer display calibration):** Establish and approve asset structure and surface fidelity in a **consistent neutral reference environment** first, then verify and calibrate presentation inside the **target runtime consumer** so display/shader/camera miscalibration is never misdiagnosed as an asset defect (and approved assets are never distorted to fight consumer display settings).
3. **Two-tier visual convergence loop (de-biased fast inner loop before batch fan-out):**
   - **Upfront probe & unmodified baseline (`< 5 s` + 1 render):** Measure exact anchors, bounds, and color swatches upfront (`0` guessed constants) and render the **unmodified** transfer first so clean regions receive zero unnecessary post-processing.
   - **Tier 1 — Fast single-specimen `Target | [Raw Source/Donor] | Clean Before | Candidate After` strip (`< 2 s` pre-flight → `~10–20 s` render → fast cold spot-check):** Run deterministic pre-flight and **unchanged-region non-regression assertions** first, then render **one** compact diagnostic strip (whole-subject + `1:1` regional crops, `≤ 4–6` panels per image) from the **exact shipped output** on the single hardest specimen/state. Inspect cold across the whole specimen and **revert immediately** on any collateral regression. **Before launching multi-minute Tier-2 batches** (`4K` texture bakes, multi-build grids, multi-pose suites, or engine cooks), pass the Tier-1 strip (`1–3` images) to a **fast, unprimed read-only `research` subagent** to break author confirmation bias early; if two Tier-1 passes still fail, switch to visual diagnostic isolation ([Principle 5](#universal-art-principles-all-media)) rather than looping on constants.
   - **Tier 2 — Batch variants, motion & consumer verification:** Fan out to full variant grids, texture bakes, motion sets, consumer captures, and full blind critique **only after** Tier 1 passes cold inspection—batching all confirmed gate findings into one coordinated fix at their owning stage.
4. **Verify on the actual shipped deliverable:** Required silhouette, structural relief, and surface landmarks must survive on the **actual exported runtime file**, never only on an offline intermediate master.

### Independent critique

Use the [step defaults](#step-options) unless Developer selects `critique=run` or `critique=skip`. Skipping an optional critique leaves technical checks, fidelity requirements, and Developer's approval points in place.

When critique runs (default for substantial studies, production packages, support sculpts, characters, wearable kits, and creatures), launch fresh read-only reviewer(s) (`research` subagent(s) with zero editing authority) to inspect rendered outputs cold:

- **Full-resolution native single-panel inputs & bounded batch size (`≤ 6–8` native images per critic; `0` downscaled overview sign-offs):** Never ask a critic (or author) to sign off visual quality from downscaled multi-panel overview posters alone—use overview grids strictly to check cross-family progression after native panels pass, and supply **un-downscaled full-resolution single-panel whole-subject renders paired with `1:1` native-pixel regional strips (`≤ 4–6` panels per image)** alongside the approved visual targets (`Set A`, `Set B`), any aligned unmodified intermediate source (e.g., raw 3D donor clay/PBR), neutral panel labels, and any prior render labeled strictly as a `minimum-quality floor to surpass`. Instruct each critic to execute the two-pass cold protocol (**whole-silhouette/proportion match against the target first**, then **top-to-bottom full-frame pixel scan including off-focus crop regions**). When a deliverable spans large multi-board suites (such as 9-build character families, multi-piece wearable kits, or multi-screen UI packages), **split the audit across `2–6` domain-focused blind critics** rather than feeding downscaled montages into one overloaded reviewer.
- **Neutral, de-biased framing (withheld from the critic):** Withhold numeric receipts (`gate_summary.json`), code, what was just changed, author pass claims, leading status labels (`"final"`, `"verified"`), yes/no checklists, and **invented non-reference geometric prescriptions** (for example, never tell a critic to check `"straight arms"` when the visual target has curved elbows—instruct it simply to compare against the supplied visual targets and raw sources as an uncompromising quality-control lead).
- **Explicit design locks, finished-assembly rendering vs. zero `"covered later"` rationalization (required output):** Render assembled deliverables in their truthful runtime-masked/layered presentation state (and standalone/unequipped deliverables unmasked), and state upfront **only** unbuilt out-of-scope items and genuine owner-approved design locks (for example, _"shared anchor upper-face identity across body builds"_, or _"bare clay stage prior to texturing"_). Require a cold whole-frame + `1:1` side-by-side contour/surface comparison ranking discrepancies as **Blocking** vs. **Minor/Subjective** before `PASS/FAIL`. Every asset, state, or bare foundation being qualified on a board must pass on its own merits: **any unintended silhouette/pose/angle mismatch against the target, lost intermediate-source relief or volume, artificial shelf/pinch/asymmetry, visible clipping/holes/hollow-void gaps, broken seam, or faceted/plastic material is `Blocking`—never downgraded to `Minor / Non-Blocking` because a future unequipped layer, different viewing angle, or shader pass might conceal it.** Batch all confirmed Blocking findings into one coordinated source repair and re-verify before requesting Developer sign-off.

### Ask only what changes the work

Ask before dependent work only when an unresolvable choice changes what is built, preserved, or spent (except for reversible direction, candidate-pick, or same-layer sign-off choices during `1:00–8:00 AM` local time under the [overnight rule](../../../AGENTS.md#resolve-developer-questions-before-dependent-work)—spending caps, publication rights, credentials, mandatory all-work stops, and hard cross-layer foundation gates still apply). Group related questions, state what each answer determines, and lead with a clear recommendation. Recover running provider jobs (~4-minute checks on async tools) rather than resubmitting them.

---

## 6. Spending

- Standing authorization covers **$10 per assigned task** across all providers, subagents, batches, and retries ([spending policy](../../../.agents/rules/verification.md#spending)). Ask before exceeding it.
- Estimate every paid batch upfront ([cost guide](tools.md#estimate-and-record-cost)), log account balances before and after, record exact model IDs and job counts, and never run automatic paid retries or auto-top-ups.

## 7. Working files, IDs and records

- **Study ID & record:** `YYYY-MM-DD-<subject>[-<purpose>]` recorded at `art-direction/studies/<study-id>/README.md` ([outline](study-record.md)), linked from `art-direction/studies/README.md` and active maintainer trackers. Pin maintained script paths, raw source/donor paths, and prior non-regression boards directly in the record and active project resync block.
- **External workspace (strictly outside Git):** `$OPEN_LEGEND_ASSET_WORKSPACE/<study-id>/` (or `~/Documents/ChatGPT/OpenLegend-art/<study-id>/study/`) organized into `references/`, `concepts/`, `views/`, `models/`, `work/`, `export/`, `review/`, and `snapshots/`.
- **Dated milestone snapshots (`snapshots/YYYY-MM-DD_HHMM_<slug>/`) & permanent mistake archive:** Overwrite inner-loop trial renders in place, while freezing dated comparison boards + a short `README.md` at completed milestones, before applying new Developer steering, and at least daily on multi-day runs. Whenever a non-trivial visual, geometric, baking, rigging, or verification mistake is uncovered, freeze the actual failure render (plus its paired fix) in `$OPEN_LEGEND_ASSET_WORKSPACE/art-mistakes-archive/` (and private S3 `art-studies`) and append its symptom, root cause, and solution to the append-only [mistakes & failure-mode archive](mistakes-and-learnings.md) without omitting earlier entries.
- **Monotonic candidate IDs:** `c01…` (concepts), `v01…` (view sets), `m01…` (models), `k01…` (kits), `f01…` (finished revisions). Never renumber; name the parent ID on revisions.
- **Single coordinator:** One coordinator owns file writes, budget tracking, reference distribution, and sequential dependencies. Studies require no game database or full client rebuild unless consumer capture or integration needs it.

## 8. Compare tools or methods

`both` (or any explicit method/model comparison) runs both routes from **one frozen input set** (brief, references, specimen layout, coverage, review criteria) in separate IDs/folders under one coordinator, labeling whether the comparison tests **models** or **end-to-end workflows** and reporting quality, coherence, reuse, manual repair effort, wall time, and exact cost side-by-side.

## 9. Preserve and resume

Follow [Asset workflows](../../asset-workflow.md) and [storage decisions](../../projects/game-asset-storage-feature-spec.md#2-agreed-product-decisions):

- **Upload every meaningful batch to S3 immediately** (`--boundary art-studies --domain curated-private` for concepts, views, candidates, sheets, and [art captures](../../asset-workflow.md#where-files-belong); `--boundary art-library --domain curated-private` for editable masters and production packages; `public` requires explicit Developer approval).
- **Local retention:** use the [shared archival helper](../../research/README.md#archive-study-evidence) for study originals and local handoffs. Keep verified publication references in the study record.
- **Zero asset binaries in Git** regardless of size. Verify every publish by downloading back and checking SHA-256 hashes before treating local copies as disposable caches.
- **If S3 credentials are expired**, keep the external working folder intact, mark the record `"not yet archived"`, and report the exact login command needed—never invent workarounds or substitute stale local assets.

## 10. Completion

Report readiness as five distinct facts: **exported**, **checked for the named consumer**, **archived to S3**, **owner-selected**, and **integrated**. Recording an open gap is honest reporting, never completion.
