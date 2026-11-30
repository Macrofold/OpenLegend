# Art workflow

One procedure for every art request: concept studies, character sheets, UI kits, props, 3D characters and creatures, materials, motion and production files. Mike says what he wants; an agent (or an artist following these pages) does the brief, tool work, file handling, review sheets and preservation. On the full path Mike decides at three points: which direction, which candidate, and whether the result is accepted; under `exact` fidelity he also approves the reference views before any 3D spend. The simple path makes one result for him to look at. The aim is exceptional craft and originality, not merely a finished file.

**The workflow has no look of its own.** It never decides style, palette, proportions, pixel treatment or interface character. It reads those from the selected world's art direction ([§3](#3-read-the-look-from-the-art-direction)), so the look can change without editing these pages. This also lets another authored world bring its own direction to the same procedure.

The [feature specification](../../projects/art-workflow-feature-spec.md) records why it works this way and what remains open; these pages own the procedure itself.

## Contents

1. [Ask for art](#1-ask-for-art)
2. [Request settings](#2-request-settings)
3. [Read the look from the art direction](#3-read-the-look-from-the-art-direction)
4. [The seven stages](#4-the-seven-stages)
5. [Review with Mike](#5-review-with-mike)
6. [Spending](#6-spending)
7. [Working files, IDs and records](#7-working-files-ids-and-records)
8. [Compare tools or methods](#8-compare-tools-or-methods)
9. [Preserve and resume](#9-preserve-and-resume)
10. [Completion](#10-completion)

Companion pages: [Tools and defaults](tools.md) (which platform and model each stage uses, with commands and costs) · [Deliverable profiles](profiles.md) (what a good result covers for each kind of subject) · [3D models](3d-models.md) (concept or character sheet → finished prop, character or creature) · [People built from parts](people.md) (covered body, adjustable face, hair, recipe assembly and production gate) · [Body reference families](body-reference-family.md) (reference-led adjustable body grids) · [Modular wardrobe](wardrobe.md) (all 3D clothing, footwear, cloaks, armor and accessories fitted via `garment-fit.py` and `people.py`) · [Animation authoring](animation.md) (reuse, new motion, retargeting and clip assembly) · [Production packages](production.md) (finishing and packaging other assets) · [Study record](study-record.md) (what to write down).

**Subject requirements still apply on both quality paths.** Check the selected subject's current design before choosing a source. For new people, [PPL01–PPL03](../../maintainers/art/people.md) own canonical bodies, adjustable face/hair and removable clothing; a prototype option does not waive that gate or permit a rejected body or fused-clothing replacement. Retained study exceptions remain limited to their recorded scope.

## 1. Ask for art

Specialized body-authoring experiment: [Build an adjustable body family from visual references](body-reference-family.md). Use it for a planned source/shape batch; ordinary people production still follows the parts procedure and its qualification gate.

Only the wanted result is required. Everything else has a default.

- "Make concept art for Tavin Vale. Three directions."
- "Turn this character sheet into a finished, rigged 3D model for the game. Keep the face and the coat exactly."
- "Use the Standard flow for a quick prototype of this character: one unrigged GLB with simple materials, to inspect its shape."
- "Generate this character with idle and walk animations."
- "Animate this saved model with a reaching motion; keep its rig and materials."
- "Polish and finalize that prototype for its selected gameplay use."
- "Use the Higgsfield flow for a UI style study: three directions, study only."
- "Make production-ready models of the wattle wall panels, intact and damaged."
- "Concepts with Nano Banana Pro, then 3D with Meshy; stop after I pick a model."
- "Refine the selected chest material; keep its shape and colours."
- "Resume study `2026-11-02-mara-reed-3d` from candidate m02."

These are examples, not reserved commands; an earlier example never prescribes the medium, content, composition or scope of a later request. "Regular", "manual" and "standard" all mean the default tools; "Higgs field" means Higgsfield; `/ol-design` uses this same workflow.

## 2. Request settings

Infer every setting from the request and conversation; ask only when a consequential choice cannot be inferred ([§5](#ask-only-what-changes-the-work)).

| Setting    | Meaning                                                                                                                                                                      | Default when not given                                                                                                                                            |
| ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Result     | The subject and what should exist at the end.                                                                                                                                | Required.                                                                                                                                                         |
| Profile    | The kind of subject: UI style, general style, asset/icon, character, creature, material/environment, motion, UI system, custom.                                              | Inferred; see [profiles](profiles.md).                                                                                                                            |
| Finish     | `study`, `production` or `integrate` (below).                                                                                                                                | Inferred from the wording.                                                                                                                                        |
| Quality    | The simple path (`prototype`) or the full path (`finished`) ([below](#quality-the-simple-and-full-paths)); independent of the file type and the stop.                        | `prototype` for model and animation generation; `finished` for a finished or game-ready asset, "polish/finalize", and every other request.                        |
| Steps      | Options that change one step without changing the path: concepts, views, candidates, cleanup, rig, animations, motion, materials, format, critique ([below](#step-options)). | The path's defaults, minus [what supplied material already covers](#what-supplied-material-skips).                                                                |
| Fidelity   | How closely to follow a supplied or selected source: `exact`, `faithful` or `interpretive`, plus named **locks** and **free** areas ([below](#fidelity)).                    | `faithful` when a source is supplied or selected; otherwise not applicable.                                                                                       |
| Tools      | Platform and model per stage, or a preset: `standard`, `higgsfield`, `both` ([tools](tools.md#presets-and-overrides)).                                                       | `standard`: the default roster in [tools](tools.md#default-roster). A named tool replaces the default for its stage only.                                         |
| Candidates | How many alternatives each stage produces.                                                                                                                                   | Full path: 3 concept directions, 1 reference set per picked concept, 3 model candidates. Simple path: 1 of each. 1 of everything else; a focused edit produces 1. |
| References | Supplied images, saved candidate IDs or approved art, each with a stated role (identity, material, palette, construction, composition, example to avoid).                    | Approved art for the same subject, if any.                                                                                                                        |
| Selection  | Who decides at each decision point.                                                                                                                                          | Mike. "Choose for me" or "pick the best" delegates the choice within the request's scope.                                                                         |
| Stop       | The last stage to complete.                                                                                                                                                  | The end of the inferred finish.                                                                                                                                   |
| Budget     | The task's spending ceiling ([§6](#6-spending)).                                                                                                                             | $10 per task under the [spending policy](../../../.agents/rules/verification.md#spending).                                                                        |
| Resume     | An exact study, candidate or revision to continue.                                                                                                                           | A new study.                                                                                                                                                      |

**Finish.** "Study", "explore", "concept" and "compare" end at **study**: reviewable alternatives with saved sources and construction notes. "Production-ready", "export", "game-ready files" and "a model for the game" mean **production**: the actual usable files, checked against their consumer, without installing them in the game. "Implement in the game" or "put it in the world" means **integrate**: production plus the game change and its normal verification. "Use it" follows the scope of the preceding selection or proposal. A UI-system design covers tokens, components, states and representative screens; it is not an implementation. Do not silently turn an implementation request into a study, or "looks good" into permission to build.

**Plan line.** Before the first paid step, state the resolved settings in one or two lines, with the current estimate and the next decision point, then continue within existing authorization. For example: _"Spear from this sheet → finished GLB, exact blade and bindings, default tools, three candidates if no accepted reusable source fits; estimated cost from the selected route, within the task ceiling; next stop: pick a model."_ On the simple path: _"Selected rig → prototype reaching clip; keep its body, materials and existing clips; reuse the connected motion library or key the needed poses; next stop: the checked result."_ A new-person request names the unresolved PPL dependency instead of promising a dressed one-shell model. Fill estimates from the actual selected operation, including zero for unpaid reuse. Mike can redirect at any time; silence does not approve spending or work outside the stated scope.

### Quality: the simple and full paths

Every request runs on one of two paths. The **simple path** (`quality=prototype`) makes one usable result quickly, to look at, try in the game's renderer or build on later. The **full path** (`quality=finished`) makes finished art: alternatives, Mike's picks, full cleanup, polished motion, every check and Mike's acceptance. Both keep the look, the subject's identity and proportions and the same preservation rules, and neither installs anything in the game unless integration is requested. Quality is independent of the finish and the stop: a simple-path model is still production, exported files checked against their consumer.

| Say                                                                                          | Path   |
| -------------------------------------------------------------------------------------------- | ------ |
| "prototype", "quick", "rough", "blockout", "draft", "just to see it"                         | Simple |
| "finished", "final", "polished", "full", "game-ready", "production-ready", "polish/finalize" | Full   |

**Which words win.** A quality word decides: "a quick model for the game" is simple and "a finished model" is full. A destination such as "for the game" chooses neither. Asking to compare or pick ("three candidates", "stop after I pick a model") gives that step the full path's candidate count and Mike's pick, on either path. With no quality word, these defaults apply.

For a new 3D person, apply the [parts procedure and approval boundary](people.md) on either path, including a prototype. The generic image-to-3D, automatic rig and generated-head options apply to suitable individual parts or scoped existing-model studies. A concept study can stop before any body or wearable is made.

**Defaults.** Model and animation generation default to the simple path, `finish=production` (exported files only) and one candidate. A new finished or game-ready asset goes straight to the full path ([3D models](3d-models.md) for props, characters and creatures, otherwise the [production procedure](production.md)); it does not need a prototype first. Every other request, such as a concept study, a UI kit or a material, defaults to the full path, and "quick" or "rough" moves it to the simple one. Existing context and explicit constraints take precedence. These are request options read from ordinary language, not provider settings or a new service.

**Finalize later.** "Polish/finalize this model" reopens a simple-path result through the [finalize path](production.md#polish-or-finalize-a-selected-model). Its Finish repairs only what the final use needs and keeps the rig, clips and materials unless the request changes them or that use needs a change; necessary topology or binding repairs follow [Step 7's supported local route](3d-models.md#step-7--clean-and-normalize-in-blender). It then gets the full path's Check and Mike's acceptance.

| Stage      | Simple path (`prototype`)                                                                                                                                                                                          | Full path (`finished`)                                                                                                                                                                                                     |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 Brief    | The result, the look's rules for this subject, its real size and its clips, filled from the request; resolve only a consequential missing fact or selected-subject design dependency                               | The full [brief](#stage-1--brief-no-spending): Look block, game facts and states, locks, references, play checks and the plan line                                                                                         |
| 2 Explore  | Skipped when a source is supplied; otherwise one concept, with no stop. For a model, one image made to the [view rules](3d-models.md#step-3--make-clean-reference-views) serves as both concept and front view     | Skipped when a source is supplied; otherwise three directions on a comparison sheet, and Mike picks one                                                                                                                    |
| 3 Prepare  | One front view: the sheet's or the supplied image's, cropped, when it meets the [view rules](3d-models.md#step-3--make-clean-reference-views); otherwise one is generated (about 3 credits)                        | A clean view set, cropped where the sheet meets the view rules and generated otherwise, checked for agreement. With no concept or source, the front view is generated from the brief and shown to Mike before any 3D spend |
| 4 Make     | One candidate                                                                                                                                                                                                      | Three model candidates compared on one sheet; Mike picks one                                                                                                                                                               |
| 5 Finish   | Only what the stated use needs: normalize static pieces before binding, use the shared rig and compatible clips for a family person, or an automatic rig for an eligible individual biped; keep adequate materials | Full cleanup, a rig with skinning checks and a rough export first, blocked and refined clips, materials per the look's production notes                                                                                    |
| 6 Check    | The [short check](#prototype-path): the export loads, form and scale are right, an animated character's clips play on its body, and one look in its named consumer                                                 | Budgets report, look check, play checks, matched-scale fidelity sheet and independent critique; Mike accepts                                                                                                               |
| 7 Preserve | The same rules                                                                                                                                                                                                     | The same rules                                                                                                                                                                                                             |

[3D models](3d-models.md#simple-and-full-paths) shows which of its steps each path runs.

#### Prototype path

The simple path's procedure for models and animation:

1. Reuse or generate one suitable candidate from the brief and selected references. For animation-only
   work, use the selected model/rig or a compatible existing project target; do not generate a replacement
   body. Resolve a missing target only when it would change the required motion or compatibility.
2. Produce only the required geometry, basic materials and clips. Reuse compatible motion before
   authoring it ([shared motion procedure](animation.md)); use simple clear poses, appropriate timing and necessary contacts. Cyclic motions loop;
   discrete actions finish once. Deliver real model/animation data, not a video substitute.
3. Reopen the actual export; inspect form, scale, loading and required materials. Play clips on their
   target body, checking actual deformation, gross foot/grip errors and relevant loop/start/end behavior.
   Fix blockers to the stated use, preserve the result and available sources through the shared workflow,
   record remaining cosmetic limits, and stop. Required identity, proportions and art direction remain.

Skip detailed retopology, turnaround sheets, acting/secondary-motion polish, extra variants, custom
shaders, family qualification, provider contests and broad device campaigns unless the stated use
needs them. Prototype export follows this short path, not the full finishing recipe. Integration
retains its applicable runtime checks at either quality; a prototype does not close general family
qualification. Finalization resumes the retained candidate and still covers only its selected use.

### Step options

Each step's default comes from the path and from what is already supplied ([below](#what-supplied-material-skips)). Name an option to change one step and keep the rest: "a prototype, but with a polished walk", "the full path without concepts", "a finished model, no rig". Resolve the options once in the brief; anything not mentioned keeps its default, and nobody fills in a questionnaire.

| Option       | Controls                            | Values                           | Simple path                                                                        | Full path                                                                                                                                                                                                                                                   |
| ------------ | ----------------------------------- | -------------------------------- | ---------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `concepts`   | Ideation and concept art (Explore)  | `skip` or a number of directions | `skip` when a source is supplied, otherwise 1                                      | `skip` when a source is supplied, otherwise 3                                                                                                                                                                                                               |
| `views`      | Reference views (Prepare)           | `front` or `set`                 | `front`: one front view, cropped when it meets the view rules, otherwise generated | `set`: front, back, left and right, cropped where usable and generated otherwise                                                                                                                                                                            |
| `candidates` | Models or kits made (Make)          | A number                         | 1                                                                                  | 3 models; 1 of anything else                                                                                                                                                                                                                                |
| `cleanup`    | How far a model is cleaned (Finish) | `minimal` or `full`              | `minimal`: normalize and fix what blocks the stated use                            | `full`: all of [Step 7](3d-models.md#step-7--clean-and-normalize-in-blender)                                                                                                                                                                                |
| `head`       | A person's head (Finish)            | `auto`, `keep` or `generated`    | `keep`: the model's own head                                                       | `auto`: diagnose the [head check](3d-models.md#step-10--export-and-check-in-the-games-look); repair surface defects on sound geometry, or use a [generated head](3d-models.md#give-a-person-a-generated-head) when shape fails                              |
| `rig`        | Whether and how it is rigged        | `auto`, `none` or an exact rig   | `auto`                                                                             | `auto`                                                                                                                                                                                                                                                      |
| `animations` | Which clips                         | `auto`, `none` or a clip list    | `auto`                                                                             | `auto`                                                                                                                                                                                                                                                      |
| `motion`     | How polished the clips are          | `rough` or `polished`            | `rough`: clear poses, clean loops, necessary contacts                              | `polished`: the [motion order](../assets-and-animation.md#4-produce-motion-that-serves-an-action) in [Step 9](3d-models.md#step-9--make-the-clips), checked in the named consumer ([game checks](3d-models.md#step-10--export-and-check-in-the-games-look)) |
| `materials`  | Surface work                        | `auto`, `simple` or `preserve`   | `auto`: simple materials; a generated model keeps its own texture                  | `auto`: per the look's production notes                                                                                                                                                                                                                     |
| `format`     | Output files                        | `auto` or a named format         | `auto`                                                                             | `auto`                                                                                                                                                                                                                                                      |
| `critique`   | Independent critique (Check)        | `skip` or `run`                  | `skip`                                                                             | `run` for production packages and every new character or creature                                                                                                                                                                                           |

How `auto` decides, on either path:

| Option            | Default and overrides                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `rig=auto`        | Reuse a compatible existing rig; add one only for required articulation/deformation. Static models and rigid/root-only motion need none. The automatic rig takes only two-legged humanoids; other bodies need an [authored rig](3d-models.md#rig-routes). `none` or an exact rig reference can override the choice when compatible with the requested output.                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| `head=auto`       | When the look's [production notes](../../../art-direction/decisions.md#how-the-current-look-changes-production) ask for sculpted faces, diagnose a failed [head check](3d-models.md#step-10--export-and-check-in-the-games-look) first. Repair paint, UV, material or lighting defects on sound sculpted geometry in place. A head whose shape fails, including a face painted on a smooth head, gets a generated head: four close-up views of the bare head, one multiview head and the graft onto the rigged body, keeping its clips ([how](3d-models.md#give-a-person-a-generated-head); about 29 credits a person). One head serves every outfit of that person. Everything else keeps its own head; `keep` or `generated` overrides.                                                      |
| `animations=auto` | Model-only and modular body/wearable requests sharing a canonical Unreal `USkeleton` get no duplicated embedded clips (clips live as independent `AnimSequence` assets on the shared skeleton). An animated walking character for OpenLegend requires `Idle` and `Run` (plus `Walk` for ordinary locomotion) on its skeleton ([consumer contract](3d-models.md#consumer-contract-and-budgets)). Named motions are added to these, so "with a wave" adds `Wave`. Other requests get the simplest motion demonstrating their stated use, not a human rig or full action library. `none`, "only" or an explicit clip list overrides inference. If that leaves the named runtime consumer unsatisfied, report the unmet requirement; do not silently add clips or claim a complete runtime export. |
| `materials=auto`  | Preserve adequate existing materials. A new prototype uses simple materials: a generated model keeps the generator's own texture, resized to the budget. The full path follows the look's [production notes](../../../art-direction/decisions.md#how-the-current-look-changes-production) and Unreal Engine 5 [material and shader conventions](production.md#materials-and-textures). Finalization refines only what the intended use needs. "Untextured", "simple" or "preserve these materials" are explicit constraints.                                                                                                                                                                                                                                                                   |
| `format=auto`     | Use the named consumer's supported format: **FBX** (primary for skeletal meshes, rigs, morph targets and animations), **glTF 2.0 (`.glb`/`.gltf`)** (portable PBR exchange and static drops), or **USD** (complex assemblies and Chaos Cloth panels) imported through Unreal Engine 5 **Interchange** into native `.uasset` content. Keep available editable sources (`.blend`). Do not create unused format variants.                                                                                                                                                                                                                                                                                                                                                                         |

Animation source selection follows [Animation authoring](animation.md): preserve suitable existing
clips first; use the [default human-motion source](tools.md#human-motion-generation) for new or
replacement compatible human motion. Its planned adapter and provider/rig qualification must be
delivered before that route is executable. Existing reuse stays available without a new account.
Animation-only work keeps the supplied model and rig; creature motion follows its anatomy. These
defaults apply only when the request or consumer actually requires animation and preserve
`motion=rough|polished`.

Ordinary words set the common options too:

| Say                                       | Effect                                                                                                                                             |
| ----------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| "Pick the best yourself"                  | The agent makes decisions B (and C, if asked) and records them as agent-selected, not owner-approved                                               |
| "Just one candidate"                      | `candidates=1`: one model, with no alternate candidate ready if it fails                                                                           |
| "Skip the critique"                       | `critique=skip`                                                                                                                                    |
| "No concepts"                             | `concepts=skip`: start from the supplied image, or from a front view generated from the brief (shown to Mike before any 3D spend on the full path) |
| "This is scratch"                         | Files very likely to be temporary (test renders, failed exports, throwaway trials) stay local and are never uploaded                               |
| "Stop after the model"                    | Ends at decision B with the candidates, before finishing                                                                                           |
| "Fix the face", "a sculpted face"         | `head=auto` on either path: diagnose the failure and keep adequate geometry                                                                        |
| "Generate a new head", "replace the head" | `head=generated`, on either path                                                                                                                   |

### What supplied material skips

On either path, a step that the supplied material already answers is skipped or shortened:

| Supplied                                                                                   | Effect                                                                                                                                                                           |
| ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A character sheet, concept or approved art                                                 | No concepts: it is the direction. The brief fills itself from it and the game's own facts, asking only if something consequential is missing (for example who the character is). |
| A sheet whose views meet the [view rules](3d-models.md#step-3--make-clean-reference-views) | The views are cropped and used; only missing or unusable views are generated.                                                                                                    |
| A saved model or candidate                                                                 | No generation: work starts at Finish, as in "animate this saved model" ([how](3d-models.md#animate-a-saved-model)) or "polish that prototype".                                   |
| A compatible rig                                                                           | No new rig; its clips are reused before new ones are made.                                                                                                                       |
| A head model or close-up head views                                                        | Reuse the supplied views or head. Fit or graft it only when the selected repair needs that operation; preserve an already compatible fitted head.                                |
| Adequate materials                                                                         | They are kept.                                                                                                                                                                   |
| An approved finished asset                                                                 | Only the requested change is made (a focused edit), at the requested quality, then rechecked.                                                                                    |

### What no option removes

**Check.** A model the game will load needs the technical file check (height, feet at 0, facing, Unreal Engine 5 budgets, `Idle` and `Run` available on its skeleton for an animated character, no mesh named like a bone). Without it the engine fails to import cleanly or renders the model wrong. Every 3D model intended for OpenLegend also gets a look check in **Unreal Engine 5** under both neutral Lumen look-dev lighting (daylight, shade, and warm firelight) and the active `apps/unreal` renderer profile, because Substrate/Master Material shaders, lighting, `BC7`/`BC5` + `MikkTSpace` normals, and skeletal/cloth/RBAN deformation must survive the real runtime consumer, and a Blender viewport alone can mislead. An explicitly different consumer uses its own format and playback checks without extra game clips. Passing those checks does not establish OpenLegend compatibility. The relevant play checks stay on the full path; the simple path keeps those that bear on its stated use, and scale always. `exact` work always gets the matched-scale fidelity sheet, on either path; `faithful` work gets it on the full path. The independent critique is the only part that is fully optional. A study that ends at concepts needs only inspection at viewing size.

**Preserve.** Everything except very likely temporary scratch, on either path. Each meaningful output (concepts, views, every model candidate, sheets, captures, editable sources, finished files) is uploaded to S3 as soon as its batch finishes. The study record and any other local notes keep only the exact S3 references. Asset files can never go into Git, provider links expire (Meshy deletes its outputs after three days), and a local folder is not durable.

### Fidelity

Every conversion from one form to another needs judgment: a character sheet never shows everything a model needs. Fidelity says how much of that judgment the workflow may exercise, and where.

| Level          | Locked                                                                                                                                                     | Free                                                                                                                                                  | Typical request                                  |
| -------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------ |
| `exact`        | Everything visible in the source: shapes, colours, textures, marks and their sides. Reuse the source's own pixels or texture wherever the consumer allows. | Only what the source cannot show, continued from the visible design without new motifs.                                                               | "Exactly as shown", "production of this design". |
| `faithful`     | Identity: silhouette, proportions, face and hair, palette, key garments and equipment and which side they are on, distinctive marks, plus any named locks. | Hidden and ambiguous construction, surface detail density, simplification for readability or budget, material interpretation within the current look. | The default for a supplied or selected source.   |
| `interpretive` | Only the named locks.                                                                                                                                      | Everything else, including redesign for quality, readability and play. Offer alternatives when changing an identity feature.                          | "Use this as inspiration", "make it better".     |

Judgment enters in predictable places: resolving views that disagree, inventing hidden surfaces (backs, undersides, under a cape), choosing a body and rig family, interpreting materials for the current look, deciding topology, repairing generated defects, and acting in animation. Record each consequential interpretation in the study record's **Interpretations** list, so Mike can see what was decided rather than copied. Under `exact`, list every visible difference that remains, and verify it on a [matched-scale comparison sheet](#matched-scale-comparison).

The levels use the same vocabulary as the [runtime presentation contract](../../invention-art-pipeline.md#2-the-shared-presentation-contract): locks are its pinned features and free areas its cosmetic freedom; `exact` and `faithful` refine rendering, `interpretive` may redesign appearance.

#### Keep the visual source authoritative

For reference-matched work, the original images and accepted component views remain active inputs throughout construction, fitting and export. Descriptions, signature features, measurements and slider values supplement them; they never replace them. Give each maker and reviewer the actual relevant images and available geometry, not only a coordinator's summary. Derived views and generated 3D meshes are geometric reconstructions, not likeness overrides: compare them back to the approved 2D reference and never reproduce generator artifacts (such as thin cloth shrink-wrapped into body clefts, fused limb webs or blurred surface landmarks) merely to minimize mesh-to-donor distance. Mark hidden anatomy/construction and conflicting views as interpretations rather than measured facts.

**For any separable part that fits onto or attaches to a host body or object** (such as clothing, footwear, or headgear on a person, harness/barding on a creature, or a scabbard, lid, or pack on a prop), generate references in two ordered sets with distinct jobs:

1. **In-context assembled ground truth first:** Condition the image generator directly on an orthographic render of the actual 3D host geometry so proportions, slopes, and contact landmarks match `1:1`. These views govern silhouette, contact seating, waist/strap tension, edge thickness, and gravity drape. Never feed an assembled on-host image directly to image-to-3D when the part must remain separable from the host.
2. **Isolated single-part construction views second (conditioned on the approved assembled views):** Show only the detached part on a flat neutral backdrop (plus a macro close-up when surface weave, grain, or hardware matters). Isolated views supply occluded faces, seam layout, and optional high-resolution sculpt/texture bake detail—never final fitted volume. Never treat an isolated floating generation pushed radially outward to clear collisions as a substitute for modeling or retopologizing directly against the host surface.

**Pin canonical sources in repo manifests and validate on startup—never rely on chat memory or ad-hoc directory searches.** Active foundation packages, body families, reference hashes, and archive indexes live in committed repo manifests (such as [`foundation-sources.json`](../../../scripts/art/person_transfer/foundation-sources.json)). Authoring CLIs read those pinned manifests by default and run explicit startup invariant checks (for example `people.validate_body_family()`) before doing geometry or render work, failing immediately if a stale, retired, or unpinned source is supplied.

**Do not synthesize organic geometry, surface relief or texture procedurally.** Scripts own deterministic measurement, pose registration, mesh-to-mesh correspondence, native 3D deformers (`Surface Deform`, `Mesh Deform`, penetrating-only `Shrinkwrap`, `Data Transfer`), physics simulation, baking, binding, export and validation—never hand-coded organic form or surface art, bespoke procedural raycast garment builders (whether using raw world-meter cutoffs or skeleton-fraction formulas), monolithic per-garment math scripts, chains of incremental patch scripts (`apply_passNN.py`), or string-replace `exec()` monkey-patches across script versions. Do not build bodies, garments, creatures, cloth folds, quilting, fasteners or trim from `(phi, z)` or polar raycast cylinders, mathematical wave formulas, pixel-array (`numpy`) seam/trim drawings, or smoothed bare-body copies when a visual reference, reusable archetype template, cloth drape, or 3D donor applies; never replace a retopologized 3D donor's surface with parametric superellipses/cones during host fitting; never zero bone weights or slice angled limbs, garments or masks with hardcoded world-coordinate (`X`/`Y`/`Z`) cutoffs. Parameterize regions, seams, cross-sections and masks strictly from mesh topology, connected components, UV panels, skeleton joints, perpendicular bone-axis frames and skin weights, and enforce this boundary with [`scripts/art/check-garment-scripts.py`](../../../scripts/art/check-garment-scripts.py). Use procedural generation only for genuinely geometric, dimensionally specified manufactured repeats (such as uniform architectural tiles or simple parametric primitives).

Use the [comparison loop](#matched-scale-comparison) at each stage boundary before multiplying dependent work—run fast deterministic pre-render geometric, normal, UV, camera-ray visibility, and weight checks first so broken geometry fails in seconds before spending GPU or review tokens, **while keeping visual inspection mandatory at every gate** (never substituting numerical pass receipts for actually looking at rendered images). Keep silhouette/proportion, regional modeling, surface finish and consumer conversion as separate judgments. A correct rig, complete anatomy, working equipment or successful export cannot compensate for a visibly wrong identity. **Isolate the failing pipeline stage before changing code or method:** when a downstream stage (such as pose registration, fitting or multi-build binding) tears, flares or clips a mesh while upstream stages (such as an extracted outer donor shell and its native-space bake) succeeded, repair the failing transform at its owning stage and reuse cached upstream outputs—never silently discard a working upstream donor or template to hack a procedural fallback merely to clear a downstream defect list. **Apply a hard two-pass stop rule on parameter tuning:** if two consecutive targeted passes fail to clear the same structural defect or cause an adjacent region to oscillate, stop tweaking constants immediately and fix the underlying geometry route/template, topology, deformer cage, weight transfer, or body-compression morph—or escalate the tradeoff to Mike. Never conceal an upstream misalignment by over-smoothing or damping sculpted folds/relief after baking, erasing 3D landmarks, globally blurring normal maps, floating hardware off its host surface to force front-view visibility, or painting flat details over closed geometry. Reuse passing stages and valid checks; if the selected route hits a genuine capability or budget blocker, preserve the best result and report the exact blocker rather than pivoting silently.

## 3. Read the look from the art direction

Before writing a brief, read the selected world's current art direction. For the bundled world that is [Current direction at a glance](../../../art-direction/decisions.md#current-direction-at-a-glance), which names the current world-art requirements, the interface direction, the concept-art decision and **how the current look changes production**. Read the creative brief or design system it links only for the subject at hand.

Copy what the subject needs into the brief's **Look** block:

- the target look and what it rejects;
- the proportion and scale rules that apply to this subject;
- the references to use, with their roles and whether each may be uploaded to a generator;
- the production notes that change what you deliver (for example, whether the renderer applies the look or the asset must carry it);
- the review conditions the look depends on (camera, lighting, motion).

If the request conflicts with the current direction, do the independent preparation and ask Mike which applies before generating; a deliberate exception for one study does not change the direction. Never write a new style rule into these workflow pages; record accepted direction changes in the art-direction owner.

## 4. The seven stages

Each stage lists what to do, what it produces, how to check it, and where it stops. Skip stages the request does not need: a supplied character sheet skips Explore; a focused edit may need only Make, Check and Preserve. The stages below are the full path. On the [simple path](#quality-the-simple-and-full-paths), a model or animation request takes the [prototype path](#prototype-path) instead of the full Finish and Check. At either quality, fix the defects that prevent the requested use or quality at their source, and record the rest. The [step options](#step-options), [what supplied material skips](#what-supplied-material-skips) and [what no option removes](#what-no-option-removes) say what can be skipped, shortened or delegated, and what cannot. The route-specific detail lives in [3D models](3d-models.md) for props, characters and creatures and in [production](production.md) for everything else; the tools for each stage are in [tools](tools.md#default-roster).

```mermaid
flowchart LR
    B["1 Brief"] --> E["2 Explore"]
    E --> A{"Mike picks<br/>a direction"}
    A --> P["3 Prepare"]
    P --> M["4 Make"]
    M --> C{"Mike picks<br/>a candidate"}
    C --> F["5 Finish"]
    F --> K["6 Check"]
    K --> D{"Mike accepts"}
    D --> S["7 Preserve and hand off"]
    D -->|"send back"| F
```

### Stage 1 — Brief (no spending)

1. Read the request, prior decisions, any existing study for this subject, and the [look](#3-read-the-look-from-the-art-direction).
2. Inspect every supplied reference yourself. Write one line per reference: what it contributes, what to ignore, and its rights (reference-only, licensed, generated by us). A screenshot's border does not bring its layout, genre or mechanics. Supply references through each tool's real reference input, never as a list of links the generator cannot see.
3. Find the subject's game facts in their owners: who or what it is, real height or size in metres, which hand holds what, supported actions and **visible states the simulation actually records** (for example intact, damaged and broken; empty and full; lit and cold). Authored surface character, such as weathered wood or faded cloth, can belong to the approved design without a wear simulation. A depiction used to signal a changing game condition, such as fresh injury, wetness or broken parts, must correspond to that condition. A concept may explore an unimplemented appearance, clearly labelled as a proposal; it does not establish game behaviour.
4. Search for reusable approved assets, library sources and existing family bodies or parts before planning new work.
5. Write the brief in the study record ([§7](#7-working-files-ids-and-records)) using the [record outline](study-record.md#brief): purpose and the play moment it serves, settings, Look block, game facts and states, locks and free areas, references, consumer (where the files will be used), required outputs, play checks from the [profile](profiles.md), and the plan line.

**Check:** another person has the brief and exact visual sources needed to produce compatible work without reconstructing the design from prose. **Stop:** if the request is only for a brief or prompt, deliver that text here. Otherwise continue within the requested scope.

### Stage 2 — Explore (only when no approved source exists)

1. Make one representative specimen first when the output type is new to the project (one panel, one character, one prop) and inspect it before the batch.
2. Generate the requested directions from the same brief, each differing in construction or identity, not just hue. Use the [default concept tool](tools.md#default-roster) unless Tools names another. Select model, quality, resolution, aspect and transparency explicitly; never trust defaults. Choose strong settings for the quality wanted; a fast first draft is not an excellent result.
3. Establish one anchor image per direction before making its related pieces, and derive those pieces from that anchor. Use exact geometry or a source graph for repeated exact structure rather than asking a generator to redraw every corner. A reused seed does not reproduce identity.
4. When the right model for this kind of subject is unknown, run the same briefs on a second model as well (an audition) and say so in the plan line. Reuse a model that already worked for this kind of subject instead of auditioning again.
5. Inspect every output at its intended viewing size. Fix rendered placeholders, mangled text and anatomy errors with targeted edits rather than rerolling the batch, and keep the strongest earlier result when an edit makes things worse. Where typography matters, put real text over the artwork in a layout tool rather than judging generated lettering.
6. Build a [comparison sheet](#comparison-sheets) and present it.

**Produces:** concept candidates `c01…` with prompts and settings. **Stop:** decision A, Mike picks a direction (or the agent picks, when delegated). A study ends here. On the simple path there is no stop: the one concept goes straight on.

### Stage 3 — Prepare

Turn the picked concept or supplied source into exactly the input the making route needs:

- **3D:** clean reconstruction views, normally front (in the A-pose for bodies), back, left and right, made to the [view rules](3d-models.md#step-3--make-clean-reference-views) and checked for agreement.
- **New 3D person:** prepare the covered and dressed views, scaled face and body landmarks, and one construction sheet per independently worn piece. The [parts procedure](people.md) owns their fit and validation.
- **UI kit:** the fixed specimen arrangement and the parts list from the profile.
- **Sprites:** the direction and pose list from the consumer.
- **Materials:** the target surface, scale and lighting context.

**Check:** the inputs agree with each other and with the locks. If views disagree, name the canonical one and correct the others. **Stop:** under `exact`, Mike approves the views before Stage 4. Otherwise there is no stop; for a named character, show the views beside the model sheet.

### Stage 4 — Make

Produce candidates by the chosen route: generate 3D candidates, compose library parts, model by hand, generate a UI kit, paint frames. Estimate first, then run the batch. Keep every original output with its job ID and settings.

**Produces:** candidates `m01…` (models) or `k01…` (kits and other assets). **Check:** inspect each candidate's actual files, not provider thumbnails; for 3D use the [candidate checks](3d-models.md#step-5--inspect-and-compare-candidates). **Stop:** decision B, Mike picks a candidate when there is more than one.

### Stage 5 — Finish

Bring the picked candidate to the consumer's contract: clean, scale, separate parts, materials per the look's production notes, rig, animate, export. Follow [3D models](3d-models.md#step-7--clean-and-normalize-in-blender) or the matching [production recipe](production.md#3-finish-the-relevant-asset-types) at the requested quality; "polish/finalize" of a selected prototype follows the [finalize path](production.md#polish-or-finalize-a-selected-model). Fix the source, not the export; repeatable fixes go in a script beside the work.

**Produces:** finished revisions `f01…` with their editable sources.

### Stage 6 — Check

1. Inspect the final consumer files after all conversion: dimensions or height, counts against applicable [budgets](3d-models.md#consumer-contract-and-budgets), clips, alpha, seams.
2. Look at the result **in its named consumer**. For OpenLegend, inspect the imported asset in **Unreal Engine 5** (neutral look-dev level under both **Lumen** midday sun, shade, and warm local firelight and the active `apps/unreal` client renderer profile, at the default gameplay camera and permitted close view, beside an existing person for scale). Run the applicable profile's [play checks](profiles.md#play-checks).
3. For a supplied or selected source, make a [matched-scale comparison sheet](#matched-scale-comparison) and list remaining differences.
4. For production packages and every new character or creature, get an [independent critique](#independent-critique) and fix concrete findings.

**Stop:** decision C, Mike accepts or sends it back with reasons. Technical passes never stand in for acceptance: two mercenary iterations passed every check and were still rejected. When a route builds multiple support sculpts or sequential stages (such as a [body family](body-reference-family.md)), stop for Mike's explicit approval on each finished sculpt or stage boundary declared by that route before multiplying dependent work.

### Stage 7 — Preserve and hand off

Archive the study and package ([§9](#9-preserve-and-resume)), finish the study record, and report: what exists, where, its state (created, checked, archived, owner-selected, integrated), cost, and remaining gaps. Ask any choice needed for later work only after the study is saved, and never start implementation as part of that question; when the request already authorized the next stage, continue without asking again. Integration, when requested, continues through the normal development workflow and the existing component, renderer, appearance and world owners; [assets and animation](../assets-and-animation.md) covers putting an object or character into play.

## 5. Review with Mike

### Comparison sheets

Present choices as one sheet per decision: every candidate labelled with its ID, the same background, scale and viewing angle, aspect ratios preserved, and the concept or source beside them. For 3D, show the [turntable sheet](3d-models.md#step-5--inspect-and-compare-candidates) and a capture from the named consumer (the game's look for OpenLegend). Show the sheet directly in the conversation (or a review page when the host offers one), with a short recommendation and the reason; at any acceptance or sign-off checkpoint—including after a targeted single-region repair—present the complete core comparison suite inline rather than only the changed crop or local workspace paths. A link sent for review opens the comparison itself (in the art study, the subject's **Compare all**), not one version or the files the game uses, so Mike sees every alternative. Record Mike's choice and his words in the study record.

### Matched-scale comparison

When fidelity matters, draw the export the way its consumer draws it and place it beside the corresponding part of the source at the same scale and background. Compare texture, colour, edges and proportions side by side; never report fidelity from memory or from separate screenshots. The first Gildmoss production pass flattened textured edges and dimmed the glass to about 60% of the study's brightness; Mike caught it by asking, and matched-scale sheets are the method that now prevents it.

For reference-matched construction, repeat this comparison at the affected component boundaries, not only after final assembly:

1. Place the original reference and current result **directly adjacent** at matched scale (keeping any accepted intermediate or diagnostic column to the side, never wedged between them), including `1:1` regional crops that expose the disputed feature. Match pose, projection and lighting as far as the reference permits; a painted view is not a calibrated scan—use direct overlays against registered same-pose sources, and side-by-side regional contour comparison (never full-body pixel diffs or a conflicting second 3D donor) when an auxiliary pose drawing differs in limb length or stance. Use contours/overlays and grazing raking-light clay views (dimming diffuse sky fill while keeping the neutral camera backdrop via `LightPath → Is Camera Ray` so 3D folds, creases and seam steps never wash out) for shape, textured views for surface, and the actual consumer for conversion losses.
2. Identify the largest visible mismatch and its pipeline stage: reference views, outer donor extraction, pre-warp UV/bake, pose-matched registration, skinning/binding, or lighting. Before editing parameters for a visual defect, inspect intermediate outputs at stage boundaries and run a targeted geometric, normal, UV, swatch or weight check on the offending region to isolate the exact root cause rather than stacking trial-and-error offset tweaks. Render previews from the **exact unmodified runtime meshes** (never preview-only welds or modifiers that create phantom defects or hide real ones), inspect full-resolution `1:1` close-ups, the exported texture maps themselves (to verify UV fill, seam cleanliness and zero missed-ray or `AO` blotches), measured primary-surface `sRGB` swatches against the reference, and fast single-piece diagnostic previews before spending on broad multi-build grids or outside critiques; run fail-fast deterministic pre-flight checks (loop counts, outward normal alignment, UV overlap/fill/stretch, `< 0.1 mm` Inverse-LBS roundtrip, zero-area/inverted faces, bounded edge-stretch ratios, multi-angle camera-ray visibility pokes, **both minimum clearance and maximum-standoff envelope bounds**, and consumer budgets) across all slider builds and motion poses before rendering full multi-build sheets. Batch all confirmed defects per gate into one coordinated source fix, render again and compare **every** pass directly against the **original approved reference** across all views and regions using an explicit **feature-by-feature bare-clay structural presence check** (verifying every band, seam, opening, fold and fastener actually exists in 3D geometry rather than merely confirming the last patched bug disappeared)—never judge a pass merely as "better than the previous broken pass," and never narrow visual review to the one crop that changed. **Technical mesh hygiene (zero intersections, zero exposed backfaces, manifold topology, passing file budgets) is a required floor, never visual acceptance:** an asset that clears every collision check still fails if it floats off its host with air gaps, webs or balloons outward under motion or body sliders, reads as a thick concentric foam shell, erases natural folds or trims into a smooth cone or skin-tight suit, hangs stiffly against gravity, or blurs locked surface grain beside its approved in-context reference. A numeric distance or image score can aid diagnosis but cannot establish likeness.
3. Advance dependent work only when its required component fidelity holds **on the actual shipped runtime mesh**, not merely on an offline high-polygon master: because normal maps shade interior surfaces without changing grazing silhouettes, forms that shape silhouettes or exceed runtime triangle spacing—along with discrete anatomical/pigment landmarks—must survive in runtime geometry and shared textures (checked in clay with normal maps disabled and beside PBR), with only shallow sub-triangle detail deferred to a consumer-verified normal-map bake. When a body reference wears [baseline undergarments](../../worlds/base/people-appearance.md#baseline-coverage), compare the covered runtime assembly Apples-to-Apples across front, back, and an unobstructed arms-hidden side profile when lowered arms cross the pelvis, alongside one unmasked bare-mesh integrity check ([surface transfer](body-reference-family.md#7-transfer-the-entire-reliable-surface)). Preserve the high-quality source and compare before/after fitting, baking and reduction so successive approximations do not accumulate; if budget and visible fidelity conflict, expose the tradeoff instead of silently simplifying a locked feature.

Scale this loop to the requested change; it imposes no fixed iteration count or unrelated views on a small repair. Completion follows the requested visual result and acceptance boundary, not the number of controls, renders or passes. User limits and genuine unresolved capabilities remain stopping conditions.

### Independent critique

For a substantial study, a production package, a support sculpt or a new character, wearable kit or creature, ask a fresh reviewer (a separate read-only agent or person with no editing authority) to critique **all** rendered comparison/close-up boards and exported asset views against the brief, in-context and isolated references, and look at intended viewing conditions: appeal, originality, anatomy/proportion, surface relief, seating/drape, thickness, consistency and fidelity. Keep the reviewer **blind to numeric pass receipts, solver code, author pass claims, target-describing adjectives and yes/no confirmation checklists**: supply only neutral panel roles, explicit intentional scope exclusions (covering **only unbuilt stages outside the current task** such as unauthored facial expressions or an untextured stand-in body—**never instruct a reviewer to excuse, discount, or rationalize visible defects in silhouette, pose, drape, cuff/collar thickness, floating clearance, or material grain**, such as excusing A-pose cloak tenting as a technical pose artifact) and neutral region/element names, and require side-by-side contour comparison plus a ranked list of the top visible discrepancies tagged as **Blocking** (clipping/interpenetration, holes/tears/open seam cavities, inverted or degenerate geometry, floating gaps/horns/motion webbing or lateral ballooning, missing 3D structural features visible in bare clay such as collar/cuff bands or quilting relief, gross silhouette/pose/layering mismatch, aliased or washed-out materials, or broken budgets) or **Minor/Subjective** polish before grading `PASS/FAIL`. Batch all confirmed Blocking findings into a coordinated source fix and re-verify with a fresh blind critique before asking Mike to accept, adding recurring failure modes as automated pre-flight checks in the recipe. Fix Minor findings opportunistically alongside Blocking passes rather than looping solely on subjective micro-tweaks; if two consecutive targeted passes oscillate on conflicting sub-millimetre adjustments, fail to clear the same structural defect through parameter tuning, or hit a structural budget/fidelity tradeoff, stop looping and re-evaluate the underlying mesh/route or present the evidence and tradeoff to Mike.

### Ask only what changes the work

Resolve what the request, conversation, records and references already settle. Ask before dependent work only when the answer is consequential and cannot be inferred: what to make, what must be preserved, or what must be delivered. Put related questions in one message, explain what each answer decides, and offer a recommendation. Do not ask Mike to choose tools, write prompts or move files.

### Waiting on tools

Recover submitted jobs rather than resubmitting them. For a tool that sends no completion signal (for example a Claude Design round), check about every 4 minutes.

## 6. Spending

- Mike's standing authorization covers **$10 per task** across every provider, delegate, batch and retry ([spending policy](../../../.agents/rules/verification.md#spending)). Ask before exceeding it; never raise a provider cap yourself.
- Estimate each paid batch before sending it ([how](tools.md#estimate-and-record-cost)) and keep a running total, counting outstanding or uncertain jobs. Subscription credits count at their dollar value.
- Record the balance before and after each batch, the exact model IDs and the request counts in the study record.
- Never retry a failed paid request automatically, and never enable automatic top-ups. A refinement is a deliberate new batch with its own estimate. Cancellation or a missing receipt does not prove zero cost.
- If budget or access blocks the requested scope, preserve the finished work and report the exact shortfall. Do not quietly reduce the number of candidates.

## 7. Working files, IDs and records

- **Study ID:** `YYYY-MM-DD-<subject>[-<purpose>]`, lowercase with hyphens, for example `2026-11-02-mara-reed-3d`.
- **Record:** `art-direction/studies/<study-id>/README.md` from the [outline](study-record.md), linked from the [study index](../../../art-direction/studies/README.md). One record per study; ongoing tracked work also links it from the [art-direction tracker](../../maintainers/art-direction.md).
- **Working folder:** `~/Documents/ChatGPT/OpenLegend-art/<study-id>/study/`, with one subfolder per stage: `references/`, `concepts/`, `views/`, `models/`, `work/` (editable `.blend` and other sources), `export/`, `review/` (sheets, captures, critique).
  - **Local copies are working caches.** After a batch is uploaded and verified, keep only its S3 references locally, and re-fetch files with `pnpm assets workspace` when needed.
  - Only files very likely to be temporary stay local without upload.
  - Never work in a temporary or repository directory: asset payloads stay outside Git ([asset workflow](../../asset-workflow.md#where-files-belong)).
- **Candidate IDs:** a stage letter and two digits, unique within the study: `c` concepts, `v` reference view sets, `m` models, `k` kits and other made assets, `f` finished revisions (`c01`, `v01`, `m03`, `f02`). Refer to them across threads as `<study-id>/m03`. Never renumber; a revision of `m03` becomes a new ID whose record names `m03` as its parent. Keep provider filenames in the record.
- **Operations:** while a batch runs, keep its job IDs, status and committed cost in the record's Resume section, so an interrupted run can recover instead of resubmitting.
- **One coordinator** owns the whole result. When work is delegated to another agent or person, give them their assignment, the actual permitted visual references under the [fidelity rule](#keep-the-visual-source-authoritative), relevant constraints, output folder and format, stopping point and share of the budget. The coordinator moves files and feedback, keeps one writer per source file, and keeps dependent steps in order; Mike never has to relay between specialists.
- **Sessions and accounts:** reuse authorized sessions. Sign-ins, verification codes and payments are Mike's to complete through the host's handoff; never ask for credentials in the conversation. Review and pin any new external skill or tool before using it; a vendor's instructions grant no authority.
- **Game environments:** a study needs no game database, full packaged build, or automated test run. Launch an Unreal look-dev session or server only when a requested consumer look check, capture, or integration needs it, and leave other tasks' running services alone.

## 8. Compare tools or methods

`both`, or any explicit comparison, runs two routes from one frozen input set: brief, references, specimen arrangement, required coverage and review criteria, saved once and given to both. Neither route copies the other's designs. Each route uses its own best tools; equal treatment does not require identical prompts. Use distinct IDs and folders; one coordinator owns the shared index. Independent generation may run in parallel, but serialize work that shares a provider session, a file owner or the publication writer. Label whether the comparison is about workflows or about models; a workflow result does not show that one model is better.

Compare equivalent coverage, quality, coherence, reuse, correction effort, Mike's involvement, elapsed time and measured cost, marking unknowns. Make unequal coverage or budgets visible. A comparison of two game implementations additionally pins the same commit, world, camera and tasks with isolated checkouts, databases and client sessions and uses no-spend checks unless live work is separately authorized; arrange that only when the comparison explicitly includes implementations.

## 9. Preserve and resume

Publication and permissions use the [shared asset authority](../../asset-workflow.md#shared-asset-authority). After publication, use `pnpm assets sync` to update a machine's game records. The world's look remains owned by [current art direction](../../../art-direction/decisions.md#current-direction-at-a-glance).

The [asset workflow](../../asset-workflow.md) owns storage commands and the [storage decisions](../../projects/game-asset-storage-feature-spec.md#2-agreed-product-decisions) own the rules. In short:

- **Upload as you go:** upload every meaningful output to S3 as soon as its batch finishes, not at the end of the study, and record its exact reference. Only very likely temporary scratch stays local. A later batch is a new revision that depends on the earlier one, not a copy of it.
- **All payloads stay outside Git, whatever their size:** images, models, `.blend` files, `.uasset`/`.ubulk` binaries, textures, clips, captures, SVGs and fonts. Git keeps the study record, prompts, recipes, small catalogs and exact verified references.
- **Default destinations:** study material (concepts, views, candidates, sheets, captures) to `--boundary art-studies --domain curated-private`; editable sources and production packages to `--boundary art-library --domain curated-private`. Publishing anything publicly (`art-studies` / `public`) needs Mike's separate permission.
- **No workarounds:** embedding image or model data in source code is not a storage exception. Never invent bucket names, object paths, permissions, public URLs or command flags; follow the [AWS rules](../../../.agents/rules/aws.md) before AWS access, and coordinate the single publication writer instead of stopping another contributor's game.
- **Verify before claiming:** download the published files back and check every hash. A provider URL, local folder or signed link is not an archive. Keep the working copy until verification passes.
- **Practical rules:** see [publishing problems](../../asset-workflow.md#common-publishing-problems): which database is the asset authority, sign-in expiry, manifest size, frozen folders and resuming an interrupted publish.
- **Across branches:** when a study's record lives on another branch, copy only its records and catalogs to the working branch, never experimental application changes. Preserve every alternative while promoting only the explicitly selected files into the game's release.
- **Resume** from the study record's Resume section: the exact candidate, available files, open decision, next stage, and any outstanding jobs to recover first. A fresh thread receives one commit-pinned record link and fetches the files itself.

If storage access is unavailable, keep the working folder intact, write "not yet archived" in the record, and report the specific access needed. Upload as soon as access returns.

## 10. Completion

- A completed **study** has the requested candidates, profile coverage, an honest assessment, preserved outputs and a record another thread can resume from.
- A completed model or animation **prototype** has the requested usable files, the [prototype path](#prototype-path)'s checks, preserved sources and its stated limits.
- Any other completed **production** request also has the complete [package](production.md#5-package-preserve-and-hand-off), its technical checks and Mike's acceptance at decision C.
- A completed **integration** request also has the working game result and the project's normal verification.

Report readiness precisely: **exported**, **checked for the named consumer**, **archived**, **owner-selected** and **integrated** are separate facts. A partial package may be preserved and handed off as partial; recording a gap does not complete it.
