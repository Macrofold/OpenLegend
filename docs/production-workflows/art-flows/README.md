# Art workflow

One shared procedure for every OpenLegend art request: concept studies, character sheets, UI kits, icons, props, weapons, foliage, architecture, 3D characters and creatures, materials, VFX, motion, and production files. The Human Developer states what they want; the agent handles the brief, tool execution, file management, comparison sheets, and S3 preservation. On the full path, the Human Developer decides at three points—direction, candidate, and acceptance (plus reference views before 3D spend under `exact` fidelity). On the simple path, the workflow delivers one usable result quickly for review. The goal is studio-grade craft, believability, and originality—never merely a passing script or exported file.

**The workflow has no look of its own.** It never hardcodes style, palette, proportions, pixel treatment, or interface character. It reads those from the selected world's art direction ([§3](#3-read-the-look-from-the-art-direction)), so visual direction can evolve—and other authored worlds can bring their own aesthetic—without rewriting these operational pages.

The [feature specification](../../projects/art-workflow-feature-spec.md) records why the system works this way; these pages own the active procedure.

## Selective loading: read only the layers your task uses

Guidance is organized from universal art principles down to medium-, transfer-, anatomy-, and wearable-specific rules. **Load only the layers matching the current assignment**—never preload unrelated 3D, MetaHuman, or clothing guides for a 2D, UI, prop, or motion task:

| Layer & scope                                                           | Canonical owner                                         | Load when                                                                                                                                                                            |
| ----------------------------------------------------------------------- | ------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Level 1 — Universal art principles & 7-stage lifecycle**              | This page (`art-flows/README.md`)                       | Every art request (2D, UI, icons, materials, VFX, audio-visual, 3D, animation).                                                                                                      |
| **Tools, models, CLI flags, pricing & UE5/Blender export settings**     | [Tools and defaults](tools.md)                          | Read `#default-roster` plus **only** the specific tool sections used in this run.                                                                                                    |
| **Subject coverage & play checks**                                      | [Deliverable profiles](profiles.md)                     | Read **only** the single profile matching the subject (`UI style`, `Assets and icons`, `Character appearance`, `Creatures`, etc.).                                                   |
| **Prompt construction**                                                 | [Art prompt direction](prompting.md)                    | Read `#start-with-the-current-brief` and **only** the matching operation template when drafting or repairing generation prompts.                                                     |
| **Non-3D & general package finishing (UI, 2D, sprites, materials, FX)** | [Production packages](production.md)                    | Finishing production files for 2D/UI/VFX/audio, or reading shared UE5 Master Material / Substrate conventions (`#materials-and-textures`).                                           |
| **Level 2A — 3D foundations & non-character categories**                | [3D models](3d-models.md)                               | Any 3D prop, weapon, tool, container, tree/foliage, modular building, creature, or character model.                                                                                  |
| **Level 2B — Image-to-3D (Meshy / Tripo) → Blender → UE5 transfer**     | [Meshy-to-UE5 transfer guide](meshy-to-ue5-transfer.md) | Converting any generated 3D donor to UE5: **Tier 1** (static props/weapons/foliage), **Tier 2** (rigged gear/creatures), **Tier 3** (canonical bodies/heads + MetaHuman `.dna` rig). |
| **Level 3A — Human body, sex/frame, build & sub-anatomy principles**    | [Character anatomy guide](character-anatomy.md)         | Any 3D human body, face/head, eye rig, neck/clavicle, raised-arm shoulder/axilla, hand/foot, or masculine/feminine/lean/muscular/heavy build.                                        |
| **Level 3B — Modular person assembly from parts**                       | [People built from parts](people.md)                    | Creating or qualifying a 3D person (separate covered body, head, hair, and removable outfit) on either the simple or full path.                                                      |
| **Level 3C — Multi-build `(M, F)` body-grid engineering & CLI runbook** | [Body reference families](body-reference-family.md)     | Authoring, fitting, or compiling a multi-slider `(muscleMass, fullness)` body grid via `person-transfer.py` and `body-grid.py`.                                                      |
| **Level 4 — Modular clothing, footwear, cloaks, gloves & armor**        | [Modular wardrobe](wardrobe.md)                         | Authoring, transferring, fitting, rigging, or verifying any 3D wearable item (read common rules + **only** the item's wearable class).                                               |
| **Level 5 — Skeletal motion & clip retargeting**                        | [Animation authoring](animation.md)                     | Reusing, generating, retargeting, or assembling skeletal animation clips.                                                                                                            |
| **Study tracking & handoff record**                                     | [Study record](study-record.md)                         | Creating or updating `art-direction/studies/<study-id>/README.md`.                                                                                                                   |

**Subject gates apply on both quality paths.** Check the subject's accepted design before choosing a source. For any new 3D person, [PPL01–PPL03](../../maintainers/art/people.md) require canonical bodies, adjustable face/hair, and separate removable clothing; `prototype` quality never permits a rejected stock body or fused one-piece clothed character.

## Contents

1. [Universal art principles (all media)](#universal-art-principles-all-media)
2. [Ask for art](#1-ask-for-art)
3. [Request settings](#2-request-settings)
4. [Read the look from the art direction](#3-read-the-look-from-the-art-direction)
5. [The seven stages](#4-the-seven-stages)
6. [Review with the Human Developer](#5-review-with-the-human-developer)
7. [Spending](#6-spending)
8. [Working files, IDs and records](#7-working-files-ids-and-records)
9. [Compare tools or methods](#8-compare-tools-or-methods)
10. [Preserve and resume](#9-preserve-and-resume)
11. [Completion](#10-completion)

---

## Universal art principles (all media)

Every art workflow—whether 2D illustration, UI frames, material studies, 3D props, bodies, or armor—obeys eight universal rules:

1. **The approved visual source is the sole target; prior renders are a floor, never the target.** Keep approved 2D concepts or `Set A` reference images directly beside the work at every stage. When an earlier rendered output exists, place it to the side strictly as a **minimum-quality non-regression floor to surpass**—never copy an earlier render's compromises where it fell short of the concept, and never regress below what already worked ([details](#keep-the-visual-source-authoritative)).
2. **In-context assembly truth (`Set A`) precedes isolated part views (`Set B`).** Whenever a separable part attaches to or fits over a host (garments on a body, scabbard on a belt, lid on a chest, saddle on a mount, ornament on a UI frame), lock **Set A (assembled in-context on the exact approved host)** first to govern proportions, contact seating, and silhouette, then derive **Set B (isolated neutral-lit part views + macro surface swatch)** from `Set A` to supply occluded construction and high-resolution surface extraction.
3. **Cold holistic visual inspection comes BEFORE numeric receipts.** Every time an output is rendered, open the full-resolution PNGs **cold** before reading any JSON metric, drift counter, or pass log, and ask: _"Looking at this entire image with plain human eyes, does anything look wrong?"_ Own **every pixel in the frame**—never ignore an inherited upstream defect, cropping error, camera distortion, or lighting flaw as "not my stage." Numeric metrics catch objective faults; they never certify visual quality ([details](#holistic-visual-check-first--take-the-blinders-off)).
4. **Inspect the unmodified baseline first, then iterate in a fast single-specimen `Target | Before | After` loop with immediate revert.** Measure exact dimensions, pivots, and color swatches upfront (`0` guessed constants). Render the unmodified upstream input or raw transfer **before** writing calibration or smoothing code—when it already meets the target, add nothing (`Less is more`). Test any needed change on **one fast representative specimen** (`Target | Clean Before | Candidate After`), inspect the whole specimen cold, and **revert immediately** if adjacent quality regresses rather than stacking patches onto degraded state ([details](#matched-scale-comparison)).
5. **Two-pass root-cause escalation (zero blind parameter looping).** If two consecutive downstream tuning passes fail to resolve a structural defect—or cause adjacent features to oscillate—**stop tweaking downstream constants immediately**. Isolate which pipeline stage introduced the fault and fix the upstream root cause (contradictory 2D views, flawed 3D donor, bad topology/UVs, wrong deformer or rig frame, or uncalibrated renderer setup), or present a genuine capability/budget tradeoff to the Human Developer.
6. **Preserve intentional detail; never game proxy metrics.** Real artwork contains sharp creases, high-contrast strokes, and steep local gradients. Never use global smoothing, blur-ratio equalization, non-uniform UV stretching, or crude primitive substitutions to make a script print `PASS` ([root rule](../../../AGENTS.md#never-game-requirements-or-checks)).
7. **Pin canonical inputs in manifests and adapt maintained scripts first.** Resolve active inputs from committed manifests with SHA-256 verification and `forbiddenInputs` blocklists; retiring a rejected source retires every downstream fit or cache derived from it unless independently re-verified cold. Always inspect and adapt existing maintained scripts (`scripts/art/*`, `apps/unreal/tools/*`) rather than coding replacements from scratch, keeping top-of-file invariant headers and inline "why" comments current.
8. **Honor hard cross-layer foundation gates (even during `1:00–8:00 AM` quiet hours).** Never build dependent downstream layers (such as wardrobe over unapproved bodies, clips over broken skinning, or engine material workarounds over unapproved asset bakes) until the foundation layer passes its required approval gate.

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
| Selection  | Who decides at each decision point.                                                                                                                                          | The Human Developer. "Choose for me" or "pick the best" delegates the choice within the request's scope.                                                          |
| Stop       | The last stage to complete.                                                                                                                                                  | The end of the inferred finish.                                                                                                                                   |
| Budget     | The task's spending ceiling ([§6](#6-spending)).                                                                                                                             | $10 per task under the [spending policy](../../../.agents/rules/verification.md#spending).                                                                        |
| Resume     | An exact study, candidate, or revision to continue.                                                                                                                          | A new study.                                                                                                                                                      |

**Finish.** "Study", "explore", "concept", and "compare" end at **study**: reviewable alternatives with saved sources and construction notes. "Production-ready", "export", "game-ready files", and "a model for the game" mean **production**: usable files checked against their consumer without installing them in the game. "Implement in the game" or "put it in the world" means **integrate**: production plus game integration and verification. "Use it" follows the scope of the preceding selection or proposal. Do not silently turn an implementation request into a study, or "looks good" into permission to integrate.

**Plan line.** Before the first paid step, state the resolved settings in one or two lines with the cost estimate and next decision point, then continue within existing authorization. Example: _"Spear from this sheet → finished FBX/GLB, exact blade and bindings, default tools, three candidates if no accepted reusable source fits; estimated cost ~$1.50 within the $10 task ceiling; next stop: pick a model."_ Fill estimates from the actual operation (`$0` for local reuse). Silence never approves spending or scope outside existing authorization.

### Quality: the simple and full paths

Every request runs on one of two paths:

- **Simple path (`quality=prototype`):** produces one usable result quickly to inspect, test in the renderer, or build on later.
- **Full path (`quality=finished`):** produces finished art—alternatives, Human Developer picks, full cleanup, polished motion, complete checks, independent critique, and Human Developer acceptance.

Both obey the world's art direction, subject identity/proportion rules, and S3 preservation rules, and neither integrates into the game unless requested.

| Wording in request                                                                           | Path   |
| -------------------------------------------------------------------------------------------- | ------ |
| "prototype", "quick", "rough", "blockout", "draft", "just to see it"                         | Simple |
| "finished", "final", "polished", "full", "game-ready", "production-ready", "polish/finalize" | Full   |

**Resolution rules.** An explicit quality word wins ("a quick model for the game" → simple; "a finished model" → full). Destination phrases alone ("for the game") choose neither. Asking to compare or pick ("three candidates", "stop after I pick a model") gives that step the full path's candidate count and pick on either path. Without a quality word, model and animation generation default to `prototype` (`finish=production`, 1 candidate), while finished/game-ready assets and all other requests (concepts, UI kits, materials) default to `finished`. For any new 3D person, apply [People built from parts](people.md) on either path.

**Finalize later.** "Polish/finalize this model" reopens a simple-path output via [Polish or finalize a selected model](production.md#polish-or-finalize-a-selected-model), repairing only what final use requires while preserving working rigs, clips, and materials, followed by full-path checks and Human Developer acceptance.

| Stage      | Simple path (`prototype`)                                                                                                                                    | Full path (`finished`)                                                                                                                                                                |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 Brief    | Target result, subject look rules, real size in metres, and required clips; ask only for an unresolved consequential fact                                    | Full [brief](#stage-1--brief-no-spending): Look block, game facts/states, locks, references, play checks, and plan line                                                               |
| 2 Explore  | Skipped when source supplied; otherwise 1 concept with no stop (made directly to [clean view rules](3d-models.md#step-3--make-clean-reference-views) for 3D) | Skipped when source supplied; otherwise 3 distinct directions on a comparison sheet → Human Developer picks one                                                                       |
| 3 Prepare  | 1 front view (cropped if clean, otherwise generated)                                                                                                         | Clean multi-view set (cropped where usable, generated otherwise) checked for horizontal ruler agreement; shown before 3D spend when no prior concept exists or under `exact` fidelity |
| 4 Make     | 1 candidate                                                                                                                                                  | 3 model candidates compared on one turntable sheet → Human Developer picks one                                                                                                        |
| 5 Finish   | Minimal cleanup blocking stated use; shared family rig for people or automatic/authored rig as needed; keep adequate materials                               | Full cleanup, retopology/UV/bake discipline, rig + extreme-pose skinning checks, rough consumer export first, polished clips, full Master Material setup                              |
| 6 Check    | [Prototype check](#prototype-path): export loads, form and scale match, clips play cleanly on target body, and one look check in named consumer              | Strict budget report, dual-tier consumer look check, play checks, matched-scale comparison sheet, and blind [independent critique](#independent-critique) → Human Developer accepts   |
| 7 Preserve | Upload meaningful outputs and sources to S3; record exact references                                                                                         | Same S3 preservation rules                                                                                                                                                            |

#### Prototype path

1. Reuse or generate one suitable candidate from the brief and references. Animation-only requests keep the supplied model and rig.
2. Produce only the required geometry, basic materials, and clips (reusing compatible motion first via [Animation authoring](animation.md); cyclic motions loop cleanly, one-shots finish cleanly; deliver real mesh/animation data, never video substitutes).
3. Reopen the actual exported file, verify form, real-world scale, loading, and deformation in the named consumer, fix blockers to the stated use, archive outputs/sources to S3, record remaining cosmetic limits, and stop.

### Step options

Name an option to override a single step while keeping the path's other defaults:

| Option       | Controls                           | Values                          | Simple path                                   | Full path                                                                                                                   |
| ------------ | ---------------------------------- | ------------------------------- | --------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `concepts`   | Ideation and concept art (Explore) | `skip` or direction count       | `skip` if source supplied, else `1`           | `skip` if source supplied, else `3`                                                                                         |
| `views`      | Reference views (Prepare)          | `front` or `set`                | `front` (1 clean front view)                  | `set` (`Front`, `Back`, `Left`, `Right` + macro where needed)                                                               |
| `candidates` | Models or kits made (Make)         | Integer                         | `1`                                           | `3` models; `1` of other asset types                                                                                        |
| `cleanup`    | Mesh/source finishing (Finish)     | `minimal` or `full`             | `minimal`: normalize and clear blockers       | `full`: complete [3D cleanup](3d-models.md#step-7--clean-and-normalize-in-blender) / package                                |
| `head`       | Person's head handling (Finish)    | `auto`, `keep`, or `generated`  | `keep`                                        | `auto`: diagnose surface vs. shape; transfer canonical head or [generate head](3d-models.md#give-a-person-a-generated-head) |
| `rig`        | Rigging route                      | `auto`, `none`, or named rig    | `auto`                                        | `auto`                                                                                                                      |
| `animations` | Clip coverage                      | `auto`, `none`, or clip list    | `auto`                                        | `auto`                                                                                                                      |
| `motion`     | Animation polish                   | `rough` or `polished`           | `rough`: clear poses, loops, contacts         | `polished`: full [motion order](../assets-and-animation.md#4-produce-motion-that-serves-an-action)                          |
| `materials`  | Surface finishing                  | `auto`, `simple`, or `preserve` | `auto`: resized generator maps / simple setup | `auto`: world production notes + UE5 [Master Materials](production.md#materials-and-textures)                               |
| `format`     | Export format                      | `auto` or explicit format       | `auto`                                        | `auto`                                                                                                                      |
| `critique`   | Blind independent critique (Check) | `skip` or `run`                 | `skip`                                        | `run` for production packages and every new character, wearable kit, or creature                                            |

How `auto` resolves:

- **`rig=auto`:** Reuse a compatible canonical or existing rig; add rigging only when articulation/deformation is required (static props need none; nonhumans never use a renamed humanoid rig).
- **`head=auto`:** When sculpted faces are required, diagnose bare-clay geometry vs. texture/shader issues first. Repair surface-only flaws in place; use canonical head transfer ([Meshy-to-UE5 Tier 3](meshy-to-ue5-transfer.md#tier-3--body-and-head-donor-transfer-onto-ue5-canonical-topology-and-metahuman-rig)) for modular family people, or the standalone [generated-head graft](3d-models.md#give-a-person-a-generated-head) for authorized retained single-mesh repairs.
- **`animations=auto`:** Modular bodies and wearables sharing a canonical Unreal `USkeleton` omit embedded clips (clips live as shared `AnimSequence` assets). Animated walking characters require `Idle` and `Run` (plus `Walk` for ordinary locomotion) on their skeleton, plus any named actions.
- **`materials=auto`:** Preserve adequate existing materials; prototypes keep resized generator maps; full-path assets use shared Unreal Master Materials / Substrate instances.
- **`format=auto`:** Export **FBX** (primary for skeletal meshes, morph targets, `MikkTSpace` tangents, and animations), **glTF 2.0 (`.glb`)** (portable static PBR exchange), or **USD** (multi-part assemblies and Chaos Cloth panels) for **Unreal Engine 5 Interchange**, retaining editable `.blend` masters.

Common natural-language shortcuts: `"Pick the best yourself"` delegates decisions B/C (recorded as `agent-selected`, never `owner-approved`); `"Just one candidate"` sets `candidates=1`; `"Skip the critique"` sets `critique=skip`; `"No concepts"` sets `concepts=skip`; `"This is scratch"` keeps throwaway trials local; `"Stop after the model"` stops at decision B.

### What supplied material skips

| Supplied input                                                                            | Skipped / shortened work                                                                                                                             |
| ----------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| Character sheet, concept, or approved art                                                 | Skips Explore (`concepts=skip`); brief fills directly from the art and game facts.                                                                   |
| Views already meeting [clean-view rules](3d-models.md#step-3--make-clean-reference-views) | Cropped directly at equal scale; only missing or conflicting views are generated.                                                                    |
| Saved 3D model or candidate                                                               | Skips generation; starts at Finish ([animate](animation.md#animate-a-saved-model) or [finalize](production.md#polish-or-finalize-a-selected-model)). |
| Compatible rig / clips / head / adequate materials                                        | Preserved and reused without redundant regeneration.                                                                                                 |
| Approved finished asset                                                                   | Only the requested focused edit runs, followed by impact-scoped rechecks.                                                                            |

### What no option removes

- **Consumer & visual check:** Every game-bound 3D asset requires technical validation (scale, floor contact, facing, budgets, no mesh sharing a bone name, required clips on animated skeletons) **plus** cold visual inspection and a look check in **Unreal Engine 5** under both Lumen studio lighting (daylight, shade, firelight) and the active `apps/unreal` client profile. `exact` work always includes a matched-scale comparison sheet (`faithful` includes it on the full path).
- **Preservation:** Upload every meaningful output (concepts, views, all generated candidates including unselected ones, sheets, captures, editable `.blend` masters, final exports) to private S3 as soon as its batch finishes. Asset binaries never enter Git, provider URLs expire within days, and local folders are caches, not archives.

### Fidelity

| Level          | Locked                                                                                                                  | Free                                                                                                          | Typical phrasing                                 |
| -------------- | ----------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- | ------------------------------------------------ |
| `exact`        | Every visible detail: shapes, proportions, colors, textures, markings, fastener counts, and left/right asymmetry.       | Only unshown surfaces, continued seamlessly from the visible design without inventing new motifs.             | "Exactly as shown", "production of this design". |
| `faithful`     | Identity: silhouette, proportions, face/hair, palette, key garments/gear and their sides, signature marks, named locks. | Occluded construction, micro-detail density, budget simplification, material translation to the world's look. | Default when a source is supplied or selected.   |
| `interpretive` | Only explicitly named locks.                                                                                            | Redesign for craft, readability, and gameplay; present options when altering identity features.               | "Use this as inspiration", "make it better".     |

Record every consequential judgment (resolving conflicting views, inventing hidden backs/undersides, topology/material choices) in the study record's **Interpretations** list.

#### Keep the visual source authoritative

1. **Images over prose or intermediates:** Approved 2D concepts and `Set A` views remain active inputs through modeling, fitting, baking, and engine review. Pass actual reference images to makers and critics—never prose summaries alone. Generated 3D donors and derived turnaround views are geometric helpers, never overrides when they contradict the approved 2D target (such as generator limb webbing, blurred landmarks, or cloth shrink-wrapped into body clefts).
2. **Two-set references for separable parts (`Set A` → `Set B`):**
   - **Set A (in-context assembled ground truth first):** Condition directly on a `12°–16°` telephoto render of the **exact approved 3D host geometry** in its target pose so proportions, contact landmarks, and slim ease (`1.5–3 mm` where covered interiors hide at runtime) align `1:1`. Never feed an on-host assembled image directly into image-to-3D when the part must remain separable, and never non-uniformly stretch a part sculpted for one host onto mismatched proportions.
   - **Set B (isolated part construction + macro surface views second):** Condition the primary isolated view on `Set A`, and derive remaining orthographic angles (`Front`, `Back`, `Left`, `Right`) plus a flat-lit top-down `Macro` swatch strictly from that isolated anchor under even diffuse overcast light (`0` harsh highlights or cast shadows, while retaining full tonal and texture richness). Audit `Set B` against `Set A` across horizontal alignment rulers before any 3D spend.
3. **Pinned manifests & contamination cascade:** Store active foundation packages, donor hashes, roles (`sole_visual_target`, `geometry_donor`, `base_body`, `regression_floor_only`), and `forbiddenInputs` in committed manifests ([`foundation-sources.json`](../../../scripts/art/person_transfer/foundation-sources.json), [`wardrobe-sources.json`](../../../scripts/art/wardrobe-sources.json)). Fail closed at CLI startup (`assert_not_forbidden_source()`) on retired or unpinned files and log every consumed file + SHA-256 in `receipt.json`. Retiring a contaminated source automatically retires every downstream `.npz`, fit, template, or texture derived from it unless independently verified cold across all views. If required S3 inputs fail to restore or an independent target lacks a clean donor, pause dependent work (or commission the missing clean donor within authorized budget)—never substitute stale local files or average neighboring candidates.
4. **Maintained pipelines & intrinsic operations:** Inspect and adapt existing maintained scripts (`scripts/art/*`, `apps/unreal/tools/*`) rather than coding parallel scripts from scratch; keep top-of-file invariant headers and inline "why" comments updated whenever a failure mode is solved. For 3D work, follow the [3D intrinsic-space and detail-preservation rules](3d-models.md#core-3d-principles-all-3d-assets)—never hand-carving organic anatomy, garments, or textures with world-box multipliers, Gaussian blobs, polar raycast cylinders, or chained `apply_passNN.py` monkey-patches.

---

## 3. Read the look from the art direction

Before writing a brief, read the selected world's art direction—for the bundled world, [Current direction at a glance](../../../art-direction/decisions.md#current-direction-at-a-glance) and only the subject owners it links. Copy into the brief's **Look** block:

- target aesthetic and explicit style rejections;
- proportion and real-world scale rules for this subject;
- permitted references, their roles, and generator-upload rights;
- production notes affecting geometry vs. shader ownership;
- required review conditions (camera distance/FOV, lighting states, motion).

If a request conflicts with accepted art direction, complete independent preparation and ask the Human Developer before paid generation. Never write style rules into these workflow pages.

---

## 4. The seven stages

Skip stages already answered by supplied inputs. Route-specific execution lives in [3D models](3d-models.md), [Meshy-to-UE5 transfer](meshy-to-ue5-transfer.md), [People](people.md), [Modular wardrobe](wardrobe.md), and [Production packages](production.md).

```mermaid
flowchart LR
    B["1 Brief"] --> E["2 Explore"]
    E --> A{"Human Developer<br/>picks direction"}
    A --> P["3 Prepare"]
    P --> M["4 Make"]
    M --> C{"Human Developer<br/>picks candidate"}
    C --> F["5 Finish"]
    F --> K["6 Check"]
    K --> D{"Human Developer<br/>accepts"}
    D --> S["7 Preserve & hand off"]
    D -->|"send back"| F
```

### Stage 1 — Brief (no spending)

1. Read the request, prior decisions, existing study records for the subject, and the [Look](#3-read-the-look-from-the-art-direction).
2. Inspect every supplied reference directly. Record one line per reference: contribution, elements to ignore, and rights (`reference-only`, `licensed`, `first-party`). Pass references through each tool's actual image input—never as text paths a provider cannot read.
3. Read game facts from their owners: identity, real dimensions in metres, handedness/held items, supported actions, and **visible states recorded by the simulation** (`intact`/`damaged`, `full`/`depleted`, `lit`/`cold`).
4. Check reusable approved assets, library kits, and existing canonical family parts before planning new generation.
5. Record the brief in `art-direction/studies/<study-id>/README.md` ([outline](study-record.md#brief)), including required outputs, [play checks](profiles.md#play-checks), and the plan line.

**Stop:** Deliver here if only a brief or prompt was requested; otherwise continue within authorized scope.

### Stage 2 — Explore (only when no approved visual source exists)

1. For an unfamiliar output class, generate and inspect one specimen before running a batch.
2. Generate distinct design directions from the brief (differing in silhouette, construction, or identity—not merely color tint), setting model, quality, resolution, aspect ratio, and background explicitly ([tools](tools.md#default-roster)).
3. Lock one anchor image per direction before deriving companion pieces; use targeted edits to repair localized flaws and keep the earlier image whenever an edit degrades quality. Put real typography over UI art in a layout tool rather than judging generated text.
4. Present a labeled [comparison sheet](#comparison-sheets).

**Produces:** `c01…` with exact prompts and settings. **Stop:** Decision A (Human Developer picks a direction; studies end here; simple path continues with 1 concept).

### Stage 3 — Prepare

Convert the selected concept into clean construction inputs for Stage 4:

- **3D props, creatures, or standalone models:** clean orthographic/long-lens reconstruction views ([view rules](3d-models.md#step-3--make-clean-reference-views)) checked across horizontal alignment rulers.
- **3D people & modular wearables:** baseline-covered body views ([Character anatomy](character-anatomy.md), [Body reference families](body-reference-family.md)) and two-set (`Set A` on-body → `Set B` isolated + macro) wearable sheets ([Modular wardrobe](wardrobe.md#2-generate-two-ordered-reference-sets-per-wearable)).
- **UI kits / sprites / materials:** neutral specimen arrangements, direction/pose tables, or target surface contexts ([profiles](profiles.md)).

**Check:** Views agree on height, silhouette, fastener counts, colors, and left/right asymmetry. **Stop:** Under `exact` fidelity (or when no prior concept existed on the full path), obtain Human Developer view approval before 3D spend.

### Stage 4 — Make

Estimate cost against the `$10` ceiling, generate or construct candidates (`m01…` for models, `k01…` for kits), save raw outputs unchanged with job IDs/settings, upload immediately to private S3, and inspect the actual files cold (starting in bare clay for 3D; [Step 5](3d-models.md#step-5--inspect-and-compare-candidates)).

**Stop:** Decision B when `candidates > 1` (Human Developer selects a candidate).

### Stage 5 — Finish

Bring the selected candidate to the consumer contract: clean, retopologize/unwrap/bake, separate parts, assign Master Materials, rig, animate, and export ([3D models](3d-models.md#step-7--clean-and-normalize-in-blender), [Meshy-to-UE5 transfer](meshy-to-ue5-transfer.md), [Production packages](production.md#3-finish-the-relevant-asset-types)). Repair editable sources rather than patching exported binaries, and encode repeatable steps in maintained scripts.

**Produces:** Finished revisions `f01…` and editable `.blend`/source masters.

### Stage 6 — Check

1. Validate final exported consumer files against technical budgets ([UE5 budgets](3d-models.md#consumer-contract-and-budgets)).
2. Inspect cold in neutral reference renders (Blender Cycles for 3D geometry/maps) **and** inside the named runtime consumer (**Unreal Engine 5** under both Lumen daylight/shade/firelight and the active `apps/unreal` economical client tier, beside a reference human for scale), running applicable [play checks](profiles.md#play-checks).
3. Build a [matched-scale comparison sheet](#matched-scale-comparison) against the visual target and list any remaining differences.
4. Run a blind [independent critique](#independent-critique) for production packages and every new character, wearable kit, or creature, and fix confirmed Blocking findings at their owning stage.

**Stop:** Decision C (Human Developer acceptance). Outside **`1:00 AM–8:00 AM` local time**, `/goal` or autonomous modes never waive Human Developer acceptance stops unless explicitly delegated. During **`1:00 AM–8:00 AM` local time**, snapshot provisional same-layer milestones (`agent-selected (provisional)`) and keep working—**except at hard cross-layer foundation gates** (such as full 9-body + canonical-head Blender Cycles approval before starting dependent modular wardrobe authoring or engine cutover), where downstream work must pause (switching only to genuinely independent tasks) so unapproved foundations never force full downstream redos.

### Stage 7 — Preserve and hand off

Archive all study and package outputs to S3 ([§9](#9-preserve-and-resume)), finalize the [study record](study-record.md), and report exact deliverables, paths, verification status (`created`, `checked for consumer`, `archived`, `owner-selected`, `integrated`), incurred cost, and any open gaps.

---

## 5. Review with the Human Developer

### Holistic visual check first — take the blinders off

Before reading `gate_summary.json`, `receipt.json`, clearance logs, or UV counters on **any** render:

1. **Open full-resolution PNGs cold (`Front`, unobstructed true `90°` `Side`, `Back`, `3/4`, and `1:1` close-ups) and ask:** _"Looking at this whole image with human eyes, does anything look wrong?"_ Write down visual defects first; check `receipt.json` provenance (`SHA-256` inputs against the pinned manifest) and numeric counters second.
2. **Numeric passes never certify visual quality or uninspected upstream inputs.** A `0.000 mm` surface match to an uninspected array only proves an upstream defect was copied accurately.
3. **Own every pixel in the frame.** Inspect cranial/facial profiles, head-to-body ratios, neck/clavicle transitions, garment ease and drape, strap continuity, joint backs, hands/thumbs, texture sharpness, camera perspective (`12°–16°` telephoto, `0%` aspect squish), and studio reflections. Never excuse a visible deformity because an earlier stage produced it.
4. **Enforce the two-pass stop rule.** Pair cold visual review with numeric pre-flight gates; if two targeted passes fail to clear a structural flaw, halt downstream tweaking and repair the upstream input.

### Comparison sheets

- One sheet per decision, every candidate labeled by ID on the same neutral background, scale, and camera angle, with **exact `1:1` isotropic pixel aspect ratios (`0%` X/Y crop squish)** and **uncropped subject bounds** across all poses (pad framing on `140°–160°` overhead arm raises so hands, weapons, and headgear never clip panel edges).
- Present the complete core comparison suite inline in the conversation (copying review boards to the active artifact directory on Windows when embedding inline alongside clickable `file:///C:/...` links), never only a tiny changed crop or raw local path.

### Matched-scale comparison

1. **Adjacent visual target vs. side regression floor:** Place the **original approved 2D reference (`Set A` / concept)** directly adjacent to the current render at matched scale, pose, and camera, including `1:1` close-up crops. Keep any **prior approved 3D/2D render** to the side strictly as a **minimum-quality floor to surpass**—never wedged between target and candidate, and never treated as a target whose old flaws equal "parity."
2. **Isolate asset truth from renderer calibration (single-variable discipline):** For 3D work, lock and approve geometry (`grazing raking-light bare clay` with normal maps disabled) and PBR maps in **matched neutral Blender Cycles** first. Afterward, calibrate **Unreal Engine 5** shaders, SSS scatter radius, `SkyLight` HDRI/exposure, and `12°–16°` telephoto cameras until `Blender Cycles | UE5 Lumen | UE5 Economical` match side-by-side—never altering approved geometry or darkening/washing out textures to fight engine shader settings, while fixing genuine engine-exposed mechanics (`BC5 + DetailNormal` UV-seam flips, Mutable clip pokes, LOD reduction, physics collisions) cleanly at their source.
3. **Two-tier visual convergence loop (fast inner loop before batch fan-out):**
   - **Upfront probe & unmodified baseline (`< 5 s` + 1 render):** Measure exact pivots, bounds, seams, and linear/`sRGB` swatches upfront (`0` guessed constants) and render the **unmodified** transfer first so clean regions receive zero unnecessary post-processing.
   - **Tier 1 — Fast single-specimen `Target | Clean Before | Candidate After` strip (`< 2 s` pre-flight → `~10–20 s` render):** Run deterministic pre-flight assertions first (manifold loops, outward normals, UV chart count/overlap/stretch, `<= 0.1 mm` pivot & Inverse-LBS sync, camera-ray poke checks, clearance & standoff bounds, budgets). Render **one** compact strip (`Clay` + `PBR` + `1:1` crop) on the single hardest specimen/pose from the **exact exported runtime mesh**. Inspect cold across the whole specimen and **revert immediately** on any collateral regression.
   - **Tier 2 — Full multi-build, motion & engine batch:** Fan out to full body/outfit grids, held-out motion poses, UE5 dual-tier captures, and blind critique **only after** Tier 1 is visually clean—batching all confirmed gate findings into one coordinated fix at their owning stage.
4. **Verify on the actual shipped runtime mesh:** Silhouette-shaping forms, medium folds, bevel steps, and discrete anatomical/trim landmarks must survive on the **shipped `LOD0` clay mesh itself**—never only on an unshipped high-poly sculpt or painted normal map.

### Independent critique

For substantial studies, production packages, support sculpts, characters, wearable kits, and creatures, launch a fresh read-only reviewer (`research` subagent with zero editing authority) to inspect **all** rendered boards cold:

- **Inputs supplied to the blind critic:** Full-resolution PNG boards, approved visual targets (`Set A`, `Set B`), any prior render labeled strictly as a `minimum-quality floor to surpass`, neutral panel labels, and explicit scope exclusions covering **only genuinely unbuilt items outside the scope** (such as unauthored facial expressions)—**never** instructing the critic to excuse visible head/body proportions, A-pose tenting, thick cuffs, floating hardware, rear joint cutouts, camera distortion, or washed-out materials.
- **Inputs withheld from the critic:** Numeric receipts (`gate_summary.json`), solver code, what was just fixed, author pass claims, leading adjectives, and yes/no checklists.
- **Required output:** Cold whole-frame visual audit + side-by-side contour comparison + ranked discrepancies classified as **Blocking** (clipping, holes/ragged cutouts, inverted/faceted shading, cranial/facial/proportion deformities, floating balloon ease, disconnected hardware, rubber-warped armor plates, motion bat-winging, missing bare-clay structural relief, plastic/washed-out materials, broken budgets) vs. **Minor/Subjective** polish before `PASS/FAIL`. Batch all confirmed Blocking findings into one coordinated source repair and re-verify before requesting Human Developer sign-off.

### Ask only what changes the work

Ask before dependent work only when an unresolvable choice changes what is built, preserved, or spent (except during `1:00–8:00 AM` quiet hours under the [overnight rule](../../../AGENTS.md#resolve-developer-questions-before-dependent-work)). Group related questions, state what each answer determines, and lead with a clear recommendation. Recover running provider jobs (~4-minute checks on async tools) rather than resubmitting them.

---

## 6. Spending

- Standing authorization covers **$10 per assigned task** across all providers, subagents, batches, and retries ([spending policy](../../../.agents/rules/verification.md#spending)). Ask before exceeding it.
- Estimate every paid batch upfront ([cost guide](tools.md#estimate-and-record-cost)), log account balances before and after, record exact model IDs and job counts, and never run automatic paid retries or auto-top-ups.

## 7. Working files, IDs and records

- **Study ID & record:** `YYYY-MM-DD-<subject>[-<purpose>]` recorded at `art-direction/studies/<study-id>/README.md` ([outline](study-record.md)), linked from `art-direction/studies/README.md` and active maintainer trackers. Pin maintained script paths, raw 3D donor paths, and prior non-regression boards directly in the record and active project resync block.
- **External workspace (strictly outside Git):** `$OPEN_LEGEND_ASSET_WORKSPACE/<study-id>/` (or `~/Documents/ChatGPT/OpenLegend-art/<study-id>/study/`) organized into `references/`, `concepts/`, `views/`, `models/`, `work/` (`.blend`), `export/`, `review/`, and `snapshots/`.
- **Dated milestone snapshots (`snapshots/YYYY-MM-DD_HHMM_<slug>/`):** Overwrite inner-loop trial renders in place, while freezing dated comparison boards + a short `README.md` at completed milestones, before applying new Human Developer steering, and at least daily on multi-day runs.
- **Monotonic candidate IDs:** `c01…` (concepts), `v01…` (view sets), `m01…` (models), `k01…` (kits), `f01…` (finished revisions). Never renumber; name the parent ID on revisions.
- **Single coordinator:** One coordinator owns file writes, budget tracking, reference distribution, and sequential dependencies. Studies require no game database or full client rebuild unless consumer capture or integration needs it.

## 8. Compare tools or methods

`both` (or any explicit method/model comparison) runs both routes from **one frozen input set** (brief, references, specimen layout, coverage, review criteria) in separate IDs/folders under one coordinator, labeling whether the comparison tests **models** or **end-to-end workflows** and reporting quality, coherence, reuse, manual repair effort, wall time, and exact cost side-by-side.

## 9. Preserve and resume

Follow [Asset workflows](../../asset-workflow.md) and [storage decisions](../../projects/game-asset-storage-feature-spec.md#2-agreed-product-decisions):

- **Upload every meaningful batch to S3 immediately** (`--boundary art-studies --domain curated-private` for concepts, views, candidates, sheets, and captures; `--boundary art-library --domain curated-private` for editable `.blend` masters and production packages; `public` requires explicit Human Developer approval).
- **Zero asset binaries in Git** regardless of size. Verify every publish by downloading back and checking SHA-256 hashes before treating local copies as disposable caches.
- **If S3 credentials are expired**, keep the external working folder intact, mark the record `"not yet archived"`, and report the exact login command needed—never invent workarounds or substitute stale local assets.

## 10. Completion

Report readiness as five distinct facts: **exported**, **checked for the named consumer**, **archived to S3**, **owner-selected**, and **integrated**. Recording an open gap is honest reporting, never completion.
