# Progressive 3D pixel art — implementation tracker

**Direction change — 2026-10-31:** Mike replaced the dimensional pixel-art direction with plain 3D models and textures. Follow the [current visual requirements](../../art-direction/decisions.md#current-visual-requirements--october-31-2026); the [art changelog](../../art-direction/changelog/2026/2026-10-26.md#october-31-2026--plain-3d-models-replace-the-pixel-art-direction) records why. Pixel-specific tasks below (pixel style acceptance, sampling/stability of the pixel treatment, pixel-art studies) are retired in place, not delivered. Reusable tasks (appearance contracts, safe replacement, rigid and rigged families, generation, publication, performance) stay open pending re-scoping under [AD02](art-direction.md#ad02--re-scope-the-asset-pipeline-and-appearance-families-for-plain-3d); switching the running game to plain 3D is [AD01](art-direction.md#ad01--switch-the-runtime-presentation-to-plain-3d).

**Earlier preference (superseded):** beautiful dimensional pixel art with believable proportions; reject visibly low-poly, blocky, cutesy and big-head/small-body art. The proportion and style rejections carry forward into the plain-3D requirements.

**Status: Mike rejected both the first normal-3D scene finish and the later procedural Blender study. Technical inspection/review work is delivered; the revised strategy covers the existing starting world's people, animals, objects, environment and lighting. The source-based collection, natural-source replacements and their technical review are delivered. Creator acceptance, residual visual/initial-load limits, broader pipeline, remaining source rights and crowd/device gates stay open.** Last reconciled October 17, 2026.

## Maintained records

[Feature specification](../projects/3d-pixel-art-feature-spec.md) · [Technical design](../projects/3d-pixel-art-tech-design.md) · [Appearance families](../projects/3d-pixel-art-appearance-families.md) · [Art pipeline](../projects/3d-pixel-art-asset-pipeline.md) · [Qualification matrix](../projects/3d-pixel-art-validation.md) · [A3D limits](../limits/3d-pixel-art.md)

The original product goal was real dimensionality with detailed pixel-art output and progressive, reusable art during invention; after the October 31, 2026 direction change the output is plain 3D, while progressive, reusable art during invention remains the goal. The delivery unit is a playable, observable slice, not a shader demo or a provider endpoint alone.

## Ownership and parent tracking

The [offline production handbook](../production-workflows/README.md) supplies reusable creation and revision methods for the studies and families below. Its [asset and animation route](../production-workflows/assets-and-animation.md) connects editable source work to the existing feature, technical, intake and qualification documents. [Art-direction progress](art-direction.md) owns study records; this tracker retains task order, runtime delivery and technical acceptance. Researching a tool or completing an attractive source asset does not close a V3D gate.

This is a focused child tracker for the proposed 3D appearance pipeline. [SW13](spatial-world.md#sw13--invention-and-generated-art-integration) owns generated-art/spatial integration, SW18 owns presentation semantics and visual qualification, and SW19/PF retain full-stack scaling. [INV-3.4 and INV-4.6/4.9](inventions-and-world-evolution.md) own invention presentation and confirmed conjuring/coordination. INV-5 owns mechanical revision/activation and INV-8 owns invention portability. [INV-12](inventions-and-world-evolution.md#inv-12--progressive-in-game-art-and-compatible-publication) owns staged art delivery under [the runtime art contract](../invention-art-pipeline.md); V3D07–V3D10 supply its proposed 3D-pipeline implementation, not another publication or spending authority. [PO](persistent-objects.md) remains the owner of real items, equipment placement, containers and custody. EWF owns new trusted family capability integration.

Use these task IDs for appearance-specific deliverables and link evidence back to the relevant parent. Do not duplicate whole parent task bodies or mark an entire SW/INV/PO task complete because one renderer case passes. Same-version save integrity, privacy, funding, and lifecycle are required in every affected slice rather than deferred to a final hardening phase.

The completed [renderer comparison design](../projects/archive/2026/renderer-comparison-feature-spec.md) uses [RCP](completed/2026/renderer-comparison.md) for shared presentation extraction, PlayCanvas/Three.js backends and comparative evidence. It preserves the current art target and consumes these appearance families; it does not deliver or close their qualification.

## Dependency order

V3D01's pixel-art visual comparison is closed by the direction change (delivered experiments retained, acceptance retired). V3D02/V3D03 establish manifests and safe replacement; V3D04 adds useful rigid families. V3D05/V3D06 establish qualified actors, equipment and state composition. V3D07 adds durable image generation; V3D08 adds validated model production. V3D09 joins the existing workshop/invention flow. V3D10 expands portable reuse. V3D11 runs with each slice; V3D12 decides the release scope from evidence.

The authorized [starting-scene art revision](../projects/3d-pixel-art-first-scene-plan.md), tracked as V3D01.1–V3D01.12 below, now has [actual comparison and native-gameplay evidence](../verification/starting-scene-pixel-art.md). It preserves the existing starting scene and wider playtesting content while comparing lighting/sampling/outlines, motion/vegetation/effects and authored/generated coherence. V3D01.9's standalone texel-splatting result defers integration without blocking the ordinary renderer candidate. The early animation/prop experiments use trusted fixtures without waiting for the general V3D02–V3D08 infrastructure; they do not qualify that infrastructure. The implemented default is a provisional art profile for creator review, not an accepted production style.

The character art experiment in V3D01 must happen early even though rigid objects are the first simpler production path. A direct authored/procedural model does not depend on 2D generation. V3D08 depends on V3D07 only for the 2D-first production route and shared job infrastructure it actually uses; do not make every model pass through an image provider.

## V3D01 — Visual comparison and style decision

[Art-direction progress](art-direction.md) owns the study index. The [mercenary art record](art/mercenary.md) tracks editable source locations, visual feedback, milestones and pending art approval; this tracker retains technical delivery and qualification.

**Owners:** client presentation and art direction. **Depends on:** existing WorldRenderer/SW18, no provider integration.

The [October 14 research](../../art-direction/research/3d-pixel-worlds/README.md) is complete as documentation: 34 credited reference images, direct evidence for EthrA's articulated sprite parts, Noio's pixel-UV authoring, BitGem's textured modules, and cinematic/rendering/generation analysis. [Confirmed preferences](../../art-direction/decisions.md#dimensional-pixel-art-references--october-14-2026) emphasize Garbage Country, The Last Night, richer characters than EthrA and REPLACED. The [realtime follow-up](../../art-direction/research/3d-pixel-worlds/realtime-pixel-rendering.md) adds t3ssel8r’s endorsed animated character and revises the [proposed comparison](../../art-direction/research/3d-pixel-worlds/openlegend-adaptation.md) to prioritize designed realtime pixel shading on shaped models, retaining painted-material and articulated-sprite controls. A separate static texel-splatting experiment must establish perspective benefits before animated-character or graphics-backend integration. All supplied videos and transcripts are indexed; tool/license and animation guidance are documented. Mike has since agreed to the artistic direction and focused scene/experiment plan. Technique settings now have a provisional measured implementation below; actual creator acceptance and broader pipeline qualification remain open.

The owner supplied the mercenary study and authorized its earlier [default-scene integration](../projects/completed/mercenary-scene-pilot.md), with live idle/walk/cloth, fixed character images and actual-depth compositing. Its source, GLB and renderer remain preserved. [MER08](art/mercenary.md#completed-milestones) delivered permanent authored cells and [scoped source/browser evidence](../verification/mercenary-default.md#authored-voxel-iteration--october-14-2026), including hidden-character fading and interrupted/failed-load checks, but Mike explicitly rejected its box-like art. The preserved [MER09 sculpture](art/mercenary.md#rejected-first-block-figure-and-new-sculpted-iteration) uses the original evaluated anatomy and outfit during authoring, with permanent finer cells and deliberately painted regions rather than sampled texture colors. [Its own evidence](../verification/mercenary-default.md#sculpted-source-guided-iteration--october-14-2026) records source and fixed mesh/color data, inspected standing/walking-extreme coverage and scoped browser/load/lifecycle checks; the [completed iteration plan](../projects/completed/mercenary-voxel-iteration.md) owns the delivered scope. Mike later rejected the sculpted face and block-like body; its technical delivery remains historical, and creator art approval remains separate under MER05/MER07. The derived geometry retains unresolved imported-source rights. [World presentation](../world-presentation.md#animated-characters) owns rendering, and [SW18.14](spatial-world.md#sw18--world-presentation-delivery) tracks the pilot handoff. This revision does not accept the broader style comparison or production pipeline.

[MER10](art/mercenary.md#original-model-refinement) restored the original animated/textured model and moving cape through direct world rendering, with its own [historical scoped evidence](../verification/mercenary-default.md#original-model-refinement--october-14-2026). [MER11](art/mercenary.md#size-and-surface-pixel-correction) reduced rig scale to 1.1 and prepared 192-pixel diffuse maps, but Mike confirmed that apparent height and whole-figure pixel resolution were still wrong. [MER12](art/mercenary.md#visible-height-and-whole-character-pixels) supplied the preserved comparison baseline: it restores source maps within a fixed 64×112 complete-character image, normalizes displayed vertical size beside camera-facing people while preserving width/feet, and shares the displayed pixels/depth across interaction/effects. The [completed plan](../projects/completed/mercenary-visible-size-and-pixels.md) and [actual browser evidence](../verification/mercenary-default.md#visible-height-and-whole-character-pixels--october-15-2026) record 94 opaque rows versus the neighbor's 86 across tested camera views, matching interaction/effects and owned image/depth lifetime; [A3D18](../limits/3d-pixel-art.md#a3d18--restored-original-animated-mercenary) records the profile. These are sampled live 3D pixels that can change on rotation, not permanent 3D cells. All sources and earlier evidence remain preserved. This correction does not close the matched style comparison, creator approval, imported-source rights or crowd/device gates.

- [x] Deliver a separate reduced-geometry mercenary candidate while preserving the prior model. MER08's 5,890-triangle, one-material, texture-free asset is authored from fixed colored cells, with no skinning or cape solver; this is a delivered source candidate, not a crowd-performance result or final style approval.
- [x] Deliver MER09’s sculpted source, game integration and scoped technical qualification with its own [source/visual/browser evidence](../verification/mercenary-default.md#sculpted-source-guided-iteration--october-14-2026). Original-model likeness and bounded standing/walking coverage were inspected; fixed geometry/color, selection/reveal, fallback/load and replacement/teardown checks passed. Preserve the original study and both rejected block models. Mike subsequently rejected this sculpture’s face and block-like appearance; its technical checks do not establish accepted art direction. This delivery does not close creator style approval or imported-source rights.
- [x] Deliver MER10’s original-model restoration with its own [browser evidence](../verification/mercenary-default.md#original-model-refinement--october-14-2026): tall-adult size, face/fit inspection, lighting, pause, selection/reveal, fallback and lifecycle. Preserve both block trials and the completed [refinement plan](../projects/completed/mercenary-original-refinement.md); historical pilot/trial results do not qualify this revision.
- [x] Deliver MER11’s historical rig-scale/surface-density attempt and retain its [scoped technical evidence](../verification/mercenary-default.md#size-and-surface-pixel-correction--october-15-2026). Mike rejected its visible height and whole-figure resolution; those checks do not establish visual completion.
- [x] Deliver MER12’s visible-height/whole-character-pixel correction and its own [scoped browser qualification](../verification/mercenary-default.md#visible-height-and-whole-character-pixels--october-15-2026) under the [completed plan](../projects/completed/mercenary-visible-size-and-pixels.md): opaque heights across tested camera pitches/projections, coarse face/silhouette, matching interaction/effects, natural movement/pause, resize/DPR and owned image/depth cleanup. Final creator style acceptance remains separate.
- [ ] Run the matched moving multi-character benchmark before extending the mercenary to crowds. The sprite-only eight-fire performance evidence does not qualify any mercenary iteration. Add supported action/condition/equipment poses and accurate silhouette picking through V3D05; qualify sloped-foot placement and any simulated-cloth self-contact separately. Mike's style acceptance (now against the plain-3D direction, after [AD01](art-direction.md#ad01--switch-the-runtime-presentation-to-plain-3d)) and applicable production-rights review remain required; the preserved imported body/rig/texture rights are still open.

The earlier camp, character-treatment and creator-review checklist is expanded into the stable child tasks below. MER12 supplies the preserved comparison baseline; [A3D19](../limits/3d-pixel-art.md#a3d19--first-scene-experiment-profiles) records the current provisional settings and measured workload. Technical experiment completion does not record Mike's artistic acceptance.

### First-scene delivery and experiment tasks

V3D01.1–V3D01.11 are **Completed investigations, scoped implementation and technical verification**. V3D01.12 awaits Mike's creator review. The [feature specification](../projects/3d-pixel-art-feature-spec.md), [technical design](../projects/3d-pixel-art-tech-design.md) and [first-scene plan](../projects/3d-pixel-art-first-scene-plan.md) define scope. [Qualification E01–E08](../projects/3d-pixel-art-validation.md#first-scene-technique-experiments) owns comparison procedures; [the combined report](../verification/starting-scene-pixel-art.md) and its linked topic reports own actual evidence. This tracker owns work/dependencies/results. Existing A3D/VP01 limits and authorization continue to apply. A completed rejection/defer investigation is not an accepted production technique.

#### V3D01.1 — Character baseline and asset-use review

**Owner:** art direction and character presentation. **Depends on:** available MER10 delivery, its latest qualified successor, or a suitable cleared substitute; does not reopen its completed technical checks without a relevant failure.

- [x] Review scale, intentional face features, original identity and representative Idle/Walk garment coverage at normal and close views, daylight and firelight. Record permitted asset uses/source rights and any substitute needed for production or provider input; preserve prior art revisions.
- [x] Fix or isolate demonstrated baseline art/fit defects before judging a new pixel treatment. Record the baseline version, footage and unresolved poses/terrain cases. **Exit:** a usable comparison subject, with creator art acceptance still distinct from technical validity.

**Result:** [Character evidence](../verification/starting-scene-character.md) records conforming authored facial details, original identity, Idle/Walk coverage and face/height inspection. The current 96-row target measures 96 opaque rows against 86 for the neighboring person, a 1.096695 displayed-height ratio across the tested camera views. Raised facial details were rejected. Imported-character production rights, arbitrary poses, sloped feet and full cloth self-contact remain explicitly unqualified.

#### V3D01.2 — Existing starting scene and matched art controls

**Owner:** existing client scene/developer tooling and art direction. **Depends on:** V3D01.1 for the reviewed subject; existing WorldRenderer/SW18, without new provider services.

- [x] Inventory the existing starting scene and map the visual cases to its current people, equipment, shelter/occlusion, fire, vegetation, rocks and terrain. Restyle those assets/materials under the creative brief while preserving layout, characters, objects, encounters, resources, native interactions and wider playtest routes. Reuse the existing initializer and entry into play; no new art-only world/map/opening. Add only a justified missing demonstration object or small decorative patch, and identify it explicitly.
- [x] Supply repeatable snapshots/camera/light cases and developer controls that switch visual treatment on the same starting world without replacing its scenario or resetting active playtesting progress, retaining existing sprite/proxy/painted controls with comparable scale/detail intent. A separate polished 2D-rig pipeline is not a prerequisite; preserve it as an explicitly evaluated alternative. **Exit:** a repeatable art comparison in the existing scene, with existing playtest content preserved and only justified additions; temporary resources release on exit.

**Result:** The unchanged seed-1086 initializer supplies 129 native entities/27 actors, 27 supports, 10 blockers and 1,250 decorative records. Same-scene Baseline/Candidate and finite developer controls preserve original art and all native content without resetting active progress. [The native journey](../verification/starting-scene-gameplay.md) executes 33 authenticated commands and 22 travel legs through camp, lookout, workshop and encounter routes; exact map/item-definition hashes remain unchanged.

#### V3D01.3 — Realtime material and lighting comparison

**Owner:** existing presentation/material owner and art direction. **Depends on:** V3D01.2. **Procedure:** E01.

- [x] Compare ordinary drawing with controlled regions, designed light bands/transitions, ambient fill and material-aware highlights on identical assets. Reuse current lights, grading/bloom and shadows; inspect people and scenery together.
- [x] Record chosen/rejected variants, fire/daylight face readability, band popping and measured contribution. **Exit:** a justified candidate or revision task; a specialized many-light/deferred pass is considered only for a demonstrated unmet need.

**Result:** E01 compared twelve matched original/region × smooth/hard/soft × daylight/firelight treatments. Broad source-attached clothing regions and soft transitions are the provisional candidate; hard bands are rejected for conspicuous surface changes. The final controlled contribution run retains 180 displayed frames per profile. [The combined report](../verification/starting-scene-pixel-art.md#experiment-decisions) owns the result and measurement limits; no new deferred lighting pass was needed.

#### V3D01.4 — Camera sampling, filtering and pixel stability

**Owner:** existing camera/presentation owner. **Depends on:** V3D01.2 and a recorded material/light baseline from V3D01.3. **Procedure:** E02.

- [x] Compare adequate-resolution drawing, a compensated low-resolution path where applicable, source-detail/filtering choices and enlargement. Keep source art and pose fixed; exercise continuous supported camera movement, projections and viewport mapping.
- [x] Distinguish material crawl, silhouette sampling, light/shadow changes and zoom revealing existing detail; preserve face/tool readability, labels and picking. **Exit:** recorded sampling tradeoffs and remaining artifacts with no silent camera restriction, simulation snapping or universal zero-shimmer claim.

**Result:** E02 compared 40/60/80/96/378-row character detail, source/nearest/mipmap filtering, ordinary/close camera paths, both projections and full/half/third scene resolution. Keep 96 rows, source filtering and full scene resolution provisionally: coarser settings lose face/equipment detail. Material, silhouette and light/shadow sampling remain distinct recorded artifacts; rotation does not preserve permanent 3D cells. Rebuilt/imported texture controls and matching pointer mapping were corrected and checked.

#### V3D01.5 — Selective outlines and matching surface passes

**Owner:** presentation/shadow/reveal integration. **Depends on:** V3D01.3–V3D01.4 candidate. **Procedure:** E03.

- [x] Compare no outlines with the smallest useful depth/normal/object-aware treatment, adding a normal target only when needed. Inspect faces, thin equipment, foliage cutouts, grazing views and cloth deformation.
- [x] Verify current depth/reveal/selection behavior and matching poses in all contributing passes. **Exit:** adopt a measured restrained treatment or record why outlines are omitted; no edge may reveal forbidden content.

**Result:** E03 compared none, silhouette and depth edges on the same figure and orbit. Persistent outlines are omitted from the candidate because internal edges darken the small face and garment creases; no normal attachment was added. Existing selection/see-through reveal remains separate. [Environment evidence](../verification/starting-scene-environment.md) also records actual crown/shrub triangle picking, refusing hidden targets with reveal Off and permitting only the existing authorized reveal.

#### V3D01.6 — Pose timing, export and secondary motion

**Owner:** character pose/cloth and asset preparation. **Depends on:** V3D01.2; final combined review also uses V3D01.3–V3D01.5. **Procedure:** E04. Broader rig/equipment work stays in V3D05.

- [x] Compare smooth and selected held poses through actual export/import, while travel/camera/UI remain responsive. Review idle, walk/turn and a clearly labeled sharp-action fixture where no ordinary clip/mechanic exists.
- [x] Compare restrained secondary motion, garment clearance and relevant interruption/pause/teleport/frame-gap resets; keep tool, shadow and outline on the same evaluated pose. **Exit:** cadence/solver choices or rejections supported by motion footage, without treating root motion or animation events as gameplay authority.

**Result:** E04 exported and imported actual Blender STEP walks at 8/12 poses per second and smooth/held gesture controls. Held12 walk, smooth idle/heading and flowing cloth are provisional choices. [Character motion evidence](../verification/starting-scene-character.md) records continuous displayed travel, pose-matched cloth, pause/interruption, a true frame-gap reset, relocation/replacement and scoped resource checks. The staged gesture remains explicitly non-native.

#### V3D01.7 — Vegetation and selective environmental effects

**Owner:** landscape/material presentation. **Depends on:** V3D01.2 and V3D01.3 light baseline. **Procedure:** E05.

- [x] Compare a manageable instanced grass/card/mesh patch, coordinated ground colors, world-anchored wind and independent phases; bound interaction work by relevant nearby presented contributors. Record transparency, shadow and rotation costs.
- [x] Evaluate cloud shadows, simple water/shore treatment and restrained atmospheric focus/bloom only where a specific scene benefit justifies the trial. Record omitted/deferred water, reflections and strong bokeh explicitly. **Exit:** a coherent patch and justified environmental scope, not mandatory completion of every reference effect.

**Result:** E05 replaces only existing appearances with grouped shaped crowns/shrubs and quiet continuous ground, retaining all 1,250 records. Smooth world-anchored wind is provisionally preferred over still/held alternatives. Fifty-five 8-metre grass patches submit at most four relevant presented bodies each; buffers and planted bases remain fixed, pause freezes motion and reduced motion disables optional bending. [Environment evidence](../verification/starting-scene-environment.md) records corrected close-view bounds, orbit/firelight, stable rebuilds and explicit omission of added reflections, cloud shadows and strong bokeh.

#### V3D01.8 — Fire, smears and effects composition

**Owner:** existing presentation and visual-effect resources. **Depends on:** V3D01.2–V3D01.4; weapon effects use V3D01.6's evaluated pose when applicable. **Procedure:** E06.

- [x] Compare existing effect drawing with a separate effects image where useful; distinguish additive/emissive particles, smoke and a temporary tool smear. Inspect lighting of nearby receivers, depth, alpha/color space and camera/resize alignment.
- [x] Exercise interruption, replacement, pause and teardown; consequential scorch/hit cues follow permitted outcomes, while staged examples are labeled. **Exit:** a useful correctly occluded effect with measured combined cost, or a documented decision to retain the simpler drawing path.

**Result:** E06 exercised existing direct fire against a 720×480 color/depth effects image, plus labeled luminous/smoke and hand-tool smear fixtures. Pause/interruption, wall/person occlusion, resize and cleanup were checked; [the mapped smear](../verification/starting-scene-character.md#e06-staged-hand-tool-and-smear-comparison) stayed within 0.0005 screen pixels of its evaluated endpoints. The controlled final comparison adds one draw and 4,147,200 texture bytes for the buffer without a clear art benefit. Retain direct drawing; no new native weapon/hit/smoke outcome is claimed.

#### V3D01.9 — Standalone perspective texel-splatting investigation

**Owner:** rendering research. **Depends on:** V3D01.2 existing-scene comparison geometry/path; runs beside the ordinary-renderer work without a separate playable world. **Procedure:** E07.

- [x] Run the public technique separately with permitted static assets and matched camera paths. Inspect capture boundaries, disocclusion, thin geometry, zoom, lighting, sample memory and complete capture/shade/draw cost on named hardware.
- [x] Report integrate, revise or defer, including WebGPU/device requirements and open animated-geometry limitations. **Exit:** a decision with concrete evidence; application integration/backend changes require a scoped design update and cannot be inferred from a static pass. Rejection does not block first-scene acceptance.

**Result:** E07 performed [the standalone static texel-splatting investigation](../verification/texel-splatting.md) on 46 existing meshes, three capture densities and 2,520 measured frames. Defer application integration: capture/cell changes, thin-surface merging and higher costs remain, while animated skin/cloth is unqualified. No backend migration or ordinary-renderer blocker follows.

#### V3D01.10 — Authored/generated asset coherence

**Owner:** art production with the existing generation/rights owners. **Depends on:** V3D01.2 and a preferred V3D01.3–V3D01.5 treatment. **Procedure:** E08.

- [x] Place one rights-cleared generated rigid prop beside the reviewed authored character with the same material/render treatment. Existing approved generated output may be used; new external work follows actual account authorization and task cap. No general job/publication service is required for this offline proof.
- [x] Record source/runtime files, scale/material/semantic fit, rejected candidates, correction effort, actual cost/latency and reusable preparation steps. **Exit:** a useful pair or an honest production gap; this does not qualify arbitrary animated generation or V3D07/V3D08's durable service.

**Result:** E08 delivers [an attributed Meshy-generated rigid chest](../verification/generated-prop-coherence.md), retaining its actual generated geometry after bounded Blender cleanup. All five existing crate-family objects share two meshes/materials within unchanged caller-owned dimensions. Matched light/selection/reveal, late/failed/stale loading and repeated replacement/destruction were exercised. New provider cost is $0; historical generation latency/USD cost is unavailable. The rough ornament and 6,912 triangles per crate remain explicit tradeoffs; imported-character rights and creator approval remain open.

#### V3D01.11 — Integrated scene, varied subjects and device evidence

**Owner:** client presentation and performance/accessibility. **Depends on:** selected V3D01.3–V3D01.8 outcomes and V3D01.10 for the production pair; V3D01.9 is not a blocker.

- [x] Reuse several distinct moving people/props from the starting scene, adding a demonstration subject only where coverage is missing, and inspect the accepted effects together. Verify the scene inventory and representative pre-existing playtest routes remain intact. Run applicable existing Q scenarios for selection/reveal, load failure/staleness, resize, pause, replacement and teardown; preserve supported camera and non-canvas/reduced-motion access.
- [x] Record physical device/backend, viewport, workload, frame-time tails, CPU/GPU attribution where available, draws, cold/warm memory/loading and correction effort. **Exit:** a measured first-scene envelope and explicit missing-device/scale evidence. Link into V3D11; it retains full lower-end, population and accelerated-simulation qualification.

**Measured scope:** Production source `03919b947` builds successfully. The [combined report](../verification/starting-scene-pixel-art.md#integrated-evidence) records 1,200 displayed frames, 600 each at requested 1×/8×, on physical M1 Pro/ANGLE Metal, macOS 15.7.3, Chrome 155, 1440×960/DPR1, Detailed shadows, one sun/one shadowed fire, one 34-joint mercenary plus sprites, five shared generated crates and 1,250 scenery records. Displayed-frame p95 is 19.8/19.3 ms and maximum 24.2/24.5 ms respectively; complete application CPU and GPU measurements are recorded separately. This does not establish uninterrupted 60 Hz, a crowd or lower-end device capacity. Short poll-boundary native-clock observations do not close sustained accelerated-simulation qualification. The final ordinary-gameplay and labeled close-motion recordings, current-source resize, pause, reduced-motion, failed-load and cleanup checks all pass within the recorded scope.

**Integrated result:** The production React interface recording executes two real pointer-command travel legs plus selection/inventory and supported camera controls; it has no uncaught JavaScript errors or failed HTTP responses. The separate close recording explicitly labels staged walking/cape/orbit/detail/firelight inspection. The final browser checks retain the 65×114 character target through DPR 1.5 and a 1,191×793 viewport, preserve pose/source hashes and wind time during pause, and disable optional bending under reduced motion. Missing motion data leaves a usable sprite after six bounded free load attempts. Scene destruction releases vertex/index/uniform buffers to zero while retaining 150,232 bytes of engine texture bookkeeping. [The combined report](../verification/starting-scene-pixel-art.md#integrated-evidence) distinguishes warm-GPU startup observations and the initial performance-run HTTP diagnostic from the clean final recording. These completed technical checks do not record artistic approval.

#### V3D01.12 — Creator review and adopted style profile

**Owner:** creator art review and maintainers. **Depends on:** V3D01.11; independent research decisions such as V3D01.9 can be deferred with reasons.

- **Retired 2026-10-31, not delivered:** superseded by the [plain-3D direction](../../art-direction/decisions.md#current-visual-requirements--october-31-2026); pixel-art acceptance no longer applies. Original text: Review ordinary gameplay motion plus close inspection against the creative brief. Record preferred character/environment treatment, technique decisions, family alternatives, source-art/sample policy, workflow effort and scope of approval; preserve original and rejected comparisons.
- **Retired 2026-10-31, not delivered:** superseded by the [plain-3D direction](../../art-direction/decisions.md#current-visual-requirements--october-31-2026); pixel-art acceptance no longer applies. Original text: Adopt only verified settings/behavior through existing presentation/asset owners, then reconcile the current specifications, art decisions and relevant parent trackers. **Exit:** an approved or explicitly revised scene direction with reproducible preparation and honest qualification limits. The general pipeline and V3D12 release decision remain open.

**V3D01 exit:** a demonstrated moving first scene and scoped family recommendations, or an honest decision to retain sprites where the comparison fails. A still image, successful shader build, completed experiment or paper result alone is insufficient.

### V3D01.13 — Pixel-art environment and critical camera stability revision

**Owner:** existing character, environment and presentation owners. **Depends on:** the preserved first candidate and Mike’s October 15 feedback. The [authorized revision plan](../projects/3d-pixel-art-first-scene-plan.md#authorized-pixel-finish-and-stability-revision--october-15-2026) owns implementation sequence and scope. V3D01.1–.11 above describe the first finite investigations; their checkmarks do not establish an acceptable pixel-art scene after this rejection.

- [x] Compare the mercenary at full displayed resolution before a single final pixel treatment against the old double-sampled path, preserving apparent size, source identity, small objects and camera freedom.
- [x] Supply deliberate stable surface pixel clusters on the environment and compare common-grid and, if justified, separate scenery/subject drawing. Keep depth, lighting, shadows, fine boundaries, selection and see-through reveal aligned.
- [x] Run matched slow pan/orbit/zoom/still/light-isolation footage and a materially changed texel-splatting alternative. Record actual visual failures and supported stability boundaries; no unmeasured artifact-free claim or backend migration.
- **Retired 2026-10-31, not delivered:** superseded by the [plain-3D direction](../../art-direction/decisions.md#current-visual-requirements--october-31-2026); pixel-art acceptance no longer applies. Original text: Integrate the best supported result, verify scoped application/lifecycle behavior and complete-frame cost, reconcile current owners/limits/evidence and commit. Creator visual approval remains V3D01.12 and cannot be inferred from technical passes. **Trial/check portions delivered:** the provisional painted/full-scene/fixed-96 profile, filtered cell boundaries, corrected fixed-sun switch and owned target cleanup are implemented. Application, size/format/teardown, static/build/link checks and actual device costs are recorded in the [revision report](../verification/starting-scene-pixel-stability.md). The no-shimmer/art-quality bar, grainy mercenary detail and measured slow-frame tails are unresolved; this criterion remains unchecked and local-main readiness is not claimed. Earlier source assets and every rejected alternative are preserved.

### V3D01.14 — Licensed library sources and multiple authored choices

**Owner:** existing character/environment/animal presentation and offline preparation. **Depends on:** the agreed creative brief and preserved V3D01.13 candidates. Mike authorized this [continuation](../projects/3d-pixel-art-first-scene-plan.md#library-assets-and-authored-variants--authorized-october-15-2026), a $25 total task ceiling and multiple reviewable asset variants without pausing independent work for feedback.

- [x] Download and inspect a small useful set of free environment/animal source assets, including a hare/rabbit candidate. Retain official license/source evidence and provenance for each retained source; explain fit and limitations against the agreed references.
- [x] Prepare at least three faithful mercenary art variants and meaningful alternatives for changed library assets; preserve the originals, compare the same normal/close lighting and cameras, and show Mike the actual alternatives while continuing independent work.
- [x] Integrate a coherent provisional set into the existing starting scene without changing its content, world layout, physical rules or active progress. Reuse current visibility, picking, shared preparation and resource owners.
- [x] Verify changed assets and actual scene behavior through supported motion/cameras, fallback/late loads, resize, pause/reduced motion, replacement and teardown; measure current cost, review the complete diff, reconcile owners and commit. Record remaining art/stability/performance failures rather than inferring acceptance from successful checks.

**Result:** [Licensed library evidence](../verification/library-art-variants.md) records actual inspected free downloads, three preserved mercenary designs, three distinct hares, procedural/Kenney/Quaternius comparisons and provisional integration. Actual pointer/camera/resize/pause, fallback/late-load, shared-resource, same-canvas replacement, moving captures, build/static checks and independent diff review pass within the report's limits. Quaternius measured 16.7 ms median / 18.9 ms p95 displayed frames in the paused renderer fixture, with nearly twice the previous control's submitted triangles. No creator acceptance, native playthrough, strict 60 Hz, crowd/device or zero-shimmer qualification follows. V3D01.12/.13 remain open for the coarse face, moving edges and overall art acceptance; all earlier assets remain. Provider/Jev/purchase spending is $0, reserved/uncertain $0 of the authorized $25 ceiling.

### V3D01.15 — Representative Blender pixel-art study

**Owner:** offline nature/people/objects authors and existing client/developer presentation. **Depends on:** preserved V3D01.14 sources and [authorized study plan](../projects/3d-pixel-art-first-scene-plan.md#representative-blender-asset-study--authorized-october-15-2026). Mike delegates working selections, preserving alternatives and the $25 shared spending ceiling.

- **Retired 2026-10-31, not delivered:** superseded by the [plain-3D direction](../../art-direction/decisions.md#current-visual-requirements--october-31-2026); pixel-art acceptance no longer applies. Original text: Author meaningful finished 3D pixel-art alternatives for rocks, trees, berry bushes, chests, people, armor and swords/weapons, with actual repertoire links, clear faces, coherent scale and source rights. **Reopened after October 16 creator review:** the delivered thirty-option art does not satisfy the visual requirement; the mercenary was omitted. Technical source/export delivery remains recorded below.
- [x] Retain editable sources, reproducible preparation, GLBs/textures and provenance; inspect and revise actual early renders before selecting defaults against the agreed references.
- [x] Deliver a usable finite 3D inspection page with comparison and composed views, camera/light controls and existing developer entry; preserve all earlier assets and native world state.
- [x] Complete moving/scale/coverage, controls/failure/lifetime, reduced-motion/narrow-view and complete-renderer checks; review the affected diff, synchronize current owners/evidence/limits and commit. Final creator feedback and broader game release qualification remain distinct.

**Evidence:** [Representative study delivery and limits](../verification/representative-art-study.md). Technical inspection implementation is delivered; its artistic delivery is reopened after rejection. The requested code review has corrected and verified camera fitting, idle rendering, source winding, browser shortcuts/history restoration and shared loading/replacement; its actual checks remain valid within their recorded scope. The [replacement plan](../projects/3d-pixel-art-first-scene-plan.md#proposed-replacement-study--october-16-2026) retains the preceding critical gameplay/mercenary gates rather than replacing them.

**Replacement-study delivery, reconciled 2026-10-16 10:15 UTC:** Mike requested full implementation of the [revised strategy](../projects/3d-pixel-art-first-scene-plan.md#proposed-replacement-study--october-16-2026), including autonomous working selections. It supersedes the earlier short outline. The earlier checks describe the old tooling/exports; [the source-based report](../verification/source-based-starting-study.md) owns the new implementation, preserved comparisons and exact qualification limits. The following finite study deliverables are implemented; the overarching artistic acceptance checkbox above remains open:

- [x] Recover the original mercenary appearance as a control, refresh the starting-world visual-family inventory, prepare reference/scene-color targets, and calibrate adult/prop scale and actual viewing distances (stage A).
- [x] Produce the finished camp proof with meaningful preserved alternatives, compare asset art separately from rendering and lighting, and demonstrate readable moving people, foliage and thin equipment before expansion (stage B; existing E01–E03 and V3D01.13).
- [x] Demonstrate reuse on an ordinary adult, hare and contrasting materials, then complete the planned starting-world family coverage and composed location/light studies (stages C–E). Every missing candidate or retained fallback remains explicit; a catalog count does not close the artistic criterion.
- [x] Complete the [ordered visual/motion review](../projects/3d-pixel-art-validation.md#replacement-study-review-order), applicable interaction/lifetime checks, source/export records and complete-scene performance measurement; present a supported recommendation with all options preserved (stage F). V3D01.12 retains creator acceptance; this does not close broader pipeline/crowd/device work.

- [x] Complete the requested full implementation review: repair floor restoration/borrowed skins/shadows, duplicate mercenary shadow work, repeated held/paused pose evaluation, status-text-driven fire rendering, and measurement/capture lifetime; preserve world authority and all alternatives. [Review evidence](../verification/source-based-starting-study.md#requested-implementation-review--october-16-2026) distinguishes actual checks and the existing open acceptance gates.

**Superseded camera evidence, preserved:** The earlier human-adoption gate required qualifying the selected human art at the ordinary game's actual default camera before adoption. The review found that the former “Game distance” preset used a much closer view; its roughly128-pixel person image was not normal-play evidence. The corrected game-camera preset projects Mara's upright body line to about31pixels at the measured680-pixel stage, where facial detail is not reliably readable. The close-study people selections are **not accepted game-distance representations**. Resolve this through the existing V3D01.12/.13 camera/subject-detail and readability work; preserve modest real dimensions and avoid silently enlarging bodies, changing world rules or accepting an unreadable face. That was an existing art-adoption gate exposed accurately, not a new general asset-pipeline prerequisite. The replacement uses real anatomical source bodies and compares the actual new 5.5/0.68 default with the preserved 12/0.88 overview. This closes the incorrect-camera evidence gap, not Mike's judgment of facial or motion quality.

**October 17 detail/atmosphere iteration:** [Evidence and archive](../verification/small-subject-art-and-atmosphere.md) record the following scoped work:

- [x] Preserve all 331 recoverable historical files with verified hashes, retain new dated comparisons and avoid capture-name collisions.
- [x] Add finer fixed sampling for small imported subjects, preserve adult size, compare grounded daylight/low sun/dusk, and retain the former profiles.
- [x] Import four Poly Haven CC0 families with three preserved finishes/source controls, verify actual exported budgets, adopt the clear chest through the existing crate owner, and measure the moving scene.
- [ ] Acquire and qualify the replacement bear after Sketchfab access, preserving three finishes and completing motion/scale/source-rights review. The free WildMesh animated demo is marked noncommercial and is excluded. This is remaining work, not an accepted substitute or a completed task. The bear model is still needed under plain 3D; its three pixel finishes are no longer required.

**October 17 coarser-detail/foliage feedback:** the 30/60 comparison, open Poly Haven fir with three finishes/source control, softer canopy light, fixed grouped greens, subdued bark/ground patches and retained original/soft/new scene options are implemented. [Current evidence](../verification/small-subject-art-and-atmosphere.md#coarser-detail-and-open-foliage--october-17-2026) owns final checks, costs and limits. The previous sheet conifer is retained for comparison, rather than selected as the current tree. More detailed branches raise measured median GPU pass time by about 2.29 ms; the current 25.3 ms frame p95 does not qualify strict 60 Hz.

**Retired with V3D01.12/.13 on 2026-10-31 except where reusable:** the following was remaining pixel-art visual/performance acceptance; terrain/broadleaf art review, bear/human motion and the initial renderer-load hitch remain relevant to plain 3D and move to AD02/AD03 re-scoping: review rectangular terrain supports and the newly sourced broadleaf/pale-bark art against the organic reference; improve the angular bear/simple human motion if rejected; qualify subpixel/grazing-edge stability and unprepared states; resolve the measured initial renderer-load hitch before claiming consistently smooth startup. [Current replacement costs](../verification/natural-source-replacements.md#measured-scene-cost) supersede the preceding source mix without qualifying crowds or other devices; earlier reports retain the initial-load evidence. The larger natural scenery download/parse cost also needs cold-load qualification before claiming consistently smooth startup.

**October 17, 2026 00:18 EDT — Quaternius replacement delivered:** [The authorized plan](../projects/3d-pixel-art-first-scene-plan.md#replace-the-remaining-quaternius-selections--october-16-2026-edt) is implemented for all inventoried current selections. Nineteen new families preserve three finishes/original controls; the previous models and rejected conversions remain available. Source rigs, plant depletion, presentation-only adoption and reload were inspected. [Evidence and limits](../verification/natural-source-replacements.md) record 90 distinct audited exports and the matched camp's additional 3.26 ms median GPU time / 55 draws. Poly Haven supplies most nature/props; [credited other sources](../../art-direction/assets/source-study/natural-replacements.md) cover the missing animals/equipment. External spending is $0. The earlier bear and broader acceptance gates above remain open; this bounded replacement does not depend on Sketchfab access.

**October 17, 2026 01:25 EDT — reported animal/prop/light defects corrected:** the earlier head/motion acceptance was invalidated by Mike's screenshots. Mesh/joint naming, bounding travel, wolf stretching idle/loop, cloned bush tiers, arrow fletching and false ground-light bands now have preserved corrections and three options per changed family. Approved trees are unchanged. [Actual correction checks and frame costs](../verification/natural-source-replacements.md#animal-prop-and-light-correction--october-17-2026) replace the earlier motion claim; V3D01.12/.13 artistic/stability/performance gates and the bear gap remain open.

**October 17, 2026 02:05 EDT — deer stride / wolf paw refinement:** Mike's new feedback supersedes the preceding motion acceptance. The offline recipes now correct deer footfall order and leg bend/length constraints, plus the source wolf's animated foreleg stretching and toe curl. All three coats remain, prior exported/editable assets are preserved, and runtime geometry/joint/channel counts stay unchanged. [Focused gait evidence](../verification/natural-source-replacements.md#deer-stride-and-wolf-forepaws--october-17-2026) and the [moving comparisons](https://assets.openlegend.ai/studies/public/viewers/current-ca54817de5bc3f01018bb88a/art-direction/studies/2026-10-17-grounded-animal-gaits/comparison.html) own this bounded revision; existing broader V3D01.12/.13 gates remain open.

## V3D02 — Immutable appearance and artifact foundation

**Owners:** protocol, server appearance/storage, client asset intake. **Depends on:** V3D01 for the target profile; technical fixture work can precede final style approval.

The accepted [asset-storage/reference design](../projects/game-asset-storage-tech-design.md) and [AS01–AS07](game-asset-storage.md) supply shared S3/catalog/cache/study/migration implementation. AS01 implements the reference/publication foundation used here; V3D02 owns representation compatibility and saved bindings, and AS04 integrates the first real client with V3D03. V3D02 keeps appearance/compatibility/save acceptance; do not implement another blob store or wait for the entire AS program before integrating this slice. AS completion does not close this entire item.

- [ ] Introduce the smallest AppearanceDefinition/RepresentationManifest/VisualBinding contract and family compatibility data needed by one real consumer, extending the current `EntityView.appearance` seam. Keep provider and PlayCanvas types out of shared/domain data.
- [ ] Consume AS01's exact scoped lookup, immutable metadata/bytes, digests, reference rights, dependency closure and publication revisions; add the representation-specific compatibility admission through that same owner. Enforce A3D01–A3D05/A3D09/A3D10 before enabling imported content.
- [ ] Admit one trusted GLB and sprite, reject malformed/oversized/uncontrolled external dependencies, and persist exact references through the current-format save owner. No legacy save reader or paid regeneration on restore.

**Exit:** an approved reusable representation can be retrieved after restart by an authorized client; invalid/private/missing artifacts produce bounded explicit results without changing mechanics.

## V3D03 — Safe client replacement and lifetime

**Owners:** WorldRenderer/scene/presentation. **Depends on:** V3D02.

V3D03 owns replacing one object's representation. [RCP04/RCP08](completed/2026/renderer-comparison.md) own shared source preparation and replacing the active engine, with one frame owner, stopped input/drawing and settled native teardown. Use their shared lifecycle contract without conflating an engine switch with a qualified appearance-family replacement; the V3D03 scenarios and exit below remain open.

- [ ] Extract only the shared representation responsibility needed for sprite and mesh resources. Retain the existing camera, input, support-motion, captions, status, reveal and lighting owners.
- [ ] Implement bounded load/decode/residency, stale-world/entity/revision/authority fences, prepared current-state handoff, one effective caster/picker, shared-resource ownership and teardown.
- [ ] Exercise Q01–Q06, Q10–Q13, Q17, Q19 and Q23 where applicable: moving/support transitions, equipment, deleted corpse, missing pose, context loss, restore, private remembered appearance and concurrent publication.

**Exit:** an actual object changes representation without changing its identity, position/support, inventory, action outcome or observed knowledge. Repeated replacement/load/destroy shows no unexplained retained-resource growth.

## V3D04 — Rigid parts, materials and construction visuals

**Owners:** approved visual families and client composition; mechanical owners unchanged. **Depends on:** V3D02/V3D03.

- [ ] Deliver one useful rigid tool/container/furniture family with reusable parts/material regions, canonical pivot/grip and geometry-fit checks. Ground/equipped/contained views refer to the same real item where supported.
- [ ] Prove repeated components and material variation without full-object regeneration. Keep cosmetic parts distinct from persistent objects. Preserve semantic selection while batching only measured compatible geometry.
- [ ] Depict a modular shelter's supported or explicitly fixture-authored construction stages, openings and damage; coordinate actual mechanics with INV/SW rather than claiming a decorative model implements them.

**Exit:** real rigid-object reuse and a truthful modular construction representation, including incompatible fit and changed-part cases. No generated visual changes collision, capacity, navigation or weather protection.

## V3D05 — Rigged character and equipment family

V3D01.6 owns the early single-character timing/secondary-motion experiment. Reuse its accepted evidence here; it does not depend on this general family implementation or close the equipment/body coverage below.

The [animation research](../../art-direction/research/3d-pixel-worlds/animation-tools-and-techniques.md) supplies pose/hold timing, export, secondary-motion and smear guidance for this existing work. Installed support for held keys is not end-to-end qualification; no new animation runtime or cadence policy was delivered.

The [offline character workflow](../production-workflows/assets-and-animation.md#articulated-people-and-creatures), [fit envelope](../projects/3d-pixel-art-appearance-families.md#qualify-the-reusable-fit-envelope) and [matched production comparison](../projects/3d-pixel-art-validation.md#matched-character-production-comparison) specify selective part production, direct-mesh refinement and complete source-to-game acceptance. A trusted offline rehearsal/comparison may precede general family integration; it does not bypass the foundation dependencies below.

**Owners:** client pose/attachment and authored rig family, with body/PO projection consumers. **Depends on:** V3D02/V3D03; V3D01 supplies the early art prototype.

**Progress:** the in-place stride clips, speed-matched gait and strike clips of the mercenary and of the seven prepared library people (21 outfit files), retargeted onto their MPFB rig, are measured at gameplay size in the [character motion study](../../art-direction/studies/2026-10-31-character-motion/README.md) ([AF12](art-direction.md#art-flow-follow-through)); varied bodies, equipment and state coverage below remain open. The [people creator](../projects/people-from-parts-tech-design.md#authorized-pilot-and-current-progress) now has shared preview/game assembly and setup-time motion fitting with bounded construction/browser evidence; finished family art, rendered interchange and populated-game qualification remain open.

- [x] Specify the selected offline production refinement in the [feature](../projects/3d-pixel-art-feature-spec.md#repeatable-character-production), [technical source handoff](../projects/3d-pixel-art-tech-design.md#editable-source-handoff-and-reviewed-runtime-export), workflow and qualification owners. [Research and all-repertoire coverage](../../art-direction/research/3d-pixel-worlds/character-production-2026-10-31.md) preserve sources, useful conversation details and evidence limits. This closes design only.
- [ ] Qualify one humanoid rig and deliberately varied bodies/outfits through the fit envelope. Define rest/bind pose, semantic joints, measured or enumerated fit coverage, in-place animation, supported action/state cues and identity consistency with portraits/sprites; include rough deformation and an early exported in-game rehearsal before detailed finishing.
      For the bundled adult pilot, apply the [body and wardrobe design](../projects/people-from-parts-tech-design.md) to the measured wearer and a second body using the same garment release. Cover continuous intermediate proportions, bare and masked seams, layered wear, removal and restoration of coverage. Verify the dressed export on its own fitted skeleton through foot planting and hand contact, and measure the actual browser workload before enabling live assembly. [AF10 and AF13](art-direction.md#art-flow-follow-through) own the art and world-stature dependencies. [PPL04](art/people.md#production-and-play) owns the later playable creator path.
- [ ] When selecting or changing a route for repeat production, execute the matched character-production comparison on one approved useful design: appropriate authored/reused baseline, Meshy and a supported Tripo route within the selected budget/access. Record unavailable routes as not evaluated; compare complete finishing and one meaningful subsequent revision, including failed attempts, rights and source/runtime cost. A valid rejection completes that experiment, not family acceptance. Preserve scoped results for V3D08 instead of repeating the comparison there.
- [ ] Before admitting morph-target assets, establish independent morph-instance lifetime for reveal/hover copies: the pinned engine destroys the previous morph instance on assignment, so skin-style borrowing is unsafe. None of the 241 checked current client GLBs contains morph targets; this is an expansion gate, not a current asset failure.
- [ ] Add rigid attachments, garment fit/layer masks, hair/helmet policy, primary grips and declared fallbacks. Support secondary contacts where the selected interaction needs them; add bounded IK only when authored fit/poses cannot depict the required contact adequately, following [contact and carrying](../projects/3d-pixel-art-appearance-families.md#contact-and-carrying). Preserve actual equipment slots/custody; matching names alone do not establish rig compatibility.
- [ ] Exercise walking/turning/equip/drop and relevant supported use/rest/death states at normal gameplay size. Native action receipts remain authoritative; no root-motion or animation-event writes to the world.

**Exit:** a person can change compatible equipment and state without generating a complete new body, losing gear, or requiring new mechanics. Unknown fits and missing poses are visible, not silently accepted.

## V3D06 — Nonhuman and state-composition proof

**Owners:** visual family authors, status/action projections. **Depends on:** V3D02/V3D03 and only the V3D05 mechanisms actually reused.

- [ ] Deliver a genuinely nonhuman articulated-machine or animal family with its own semantic pose/contact coverage, not a renamed human rig. Preserve sense/movement authority; use touch-only fixture policy to detect hidden human/sight assumptions.
- [ ] Compose relevant supported condition/lifecycle/equipment/effect layers with family-owned conflict rules. No generation for every injury update, death or frame; no image-derived blood loss, fire, limb function or illumination.
- [ ] Verify repeated variation, critical-state fallback, delayed-state assets, concealed parts and bounded pose/effect work under A3D06.

**Exit:** a second coherent family reuses the architecture without adopting human anatomy or wilderness needs. Unsupported morphology/solver requirements remain explicit.

## V3D07 — Durable 2D art during play

**Owners:** existing invention/execution services, art coordinator, storage and publication. **Depends on:** V3D02/V3D03 and relevant INV-3.4 presentation input. Does not wait for arbitrary rig generation.

- [ ] Implement bounded coalesced ArtDemand, explicit plan/stage/attempt records, scoped reuse, reserves, before-dispatch journaling, returned-task persistence, status reconciliation, cancellation and no automatic paid retry. Enforce A3D07–A3D10.
- [ ] Supply authorized shared appearance briefs/reference images and validate a useful sprite with fallback/state coverage. Publish through the same immutable appearance owner; no mechanical rollback on art failure.
- [ ] Prove fixture failure/restart/private-reference cases before any live trial. Separately authorize a capped provider proof, recording actual useful-asset cost, latency and correction effort.

**Exit:** an admitted supported invention receives durable art during continued play; duplicates and reload do not buy another attempt. Missing permissions, capacity, result or budget remain explicit.

## V3D08 — Generated model promotion

**Owners:** art adapter, trusted conversion/validation, client publication. **Depends on:** V3D02/V3D03/V3D04 and the V3D07 job mechanism; 2D output is optional.

Reuse V3D05's [offline source comparison](../projects/3d-pixel-art-validation.md#matched-character-production-comparison) where it qualifies the exact selected operation and family. A P2/Studio label, an accepted single mesh or a paid account does not establish part-generation support, interchangeable rigs, rights to every input/output, or the live service below.

- [ ] Add one bounded model-production adapter and source quarantine, normalization/optimization, actual decoded-complexity checks, reference/identity fit, runtime profile validation and controlled preview.
- [ ] Demonstrate shared-brief sprite → rigid-model progression, successful sprite with failed model, wrong-identity rejection, removed initiating entity, subsequent authorized reuse, and retained bytes after provider expiry.
- [ ] Add generated humanoid rig/animation stages only after V3D05 coverage and provider evidence. Do not route arbitrary animals, structures, fitted clothing or machinery through unqualified automatic rigging.

**Exit:** a generated rigid representation is useful and safe in the real application. Rigged-model readiness remains a separate demonstrated capability, not a consequence of obtaining a GLB.

## V3D09 — Creator workshop and invention integration

**Owners:** existing INV workshop/UI and appearance service. **Depends on:** relevant delivered asset stages and INV authority.

- [ ] Expose natural-language appearance reuse/edit requests, current model/sprite preview, mechanical-envelope distinction, state/fit/provenance findings, exact review revision and spending plan through existing scoped services.
- [ ] Preserve ordinary automatic supported-recipe admission separately from the current creator session’s exact human review before its first live write. Broader automatic creator-session approval remains [INV-18.2](../world-agent-runtime.md#7-interaction-and-approval), not permission supplied by an art tool. Confirmed conjuring and consequential mechanical revisions retain their own approval requirements. Invoke optional missing art only within authorized funding, without a second invention debit or unconditional extra confirmation for ordinary recipes.
- [ ] Add optional bounded harness coordination only when needed; yield while waiting for art/review. Handle revoked grants, canceled conversations, stale candidates, partial success and private technical status.

**Exit:** a creator can request a distinctive supported object or appearance refinement without manually authoring JSON, while art, mechanics and instance creation remain separately truthful. Continue play with an adequate native representation while optional polish waits; a new family lacking an adequate permitted fallback remains unusable until its required representation is ready. No new broad workshop service is required.

## V3D10 — Retained reuse and portable appearance dependencies

**Owners:** art storage with INV-8/EWF/save/rights owners. **Depends on:** relevant prior stages; pack export additionally depends on existing portability support.

- [ ] Expand pin accounting across active worlds, retained current-format saves, candidates and permitted packs. Demonstrate safe collection, quota backpressure and recovery without generation. Basic pinning/save integrity already belongs to V3D02/V3D07, not this later milestone.
- [ ] Export/import the exact allowed appearance/style/family dependency closure and provenance/rights. Exclude private conversations, memories, unpublished dependencies and live execution/billing tokens.
- [ ] Validate destination compatibility and separate visual content from runnable mechanics; record partial/unsupported packs truthfully.

**Exit:** reusable art survives ordinary lifecycle and moves only with permitted dependencies. A marketplace or general public asset service is not a prerequisite.

## V3D11 — Performance, devices and accessibility

**Owners:** client/presentation/performance, with server pipeline attribution. **Depends on:** each delivered slice; runs continuously, not only at the end.

[V3D01.11's current first-scene measurements](#v3d0111--integrated-scene-varied-subjects-and-device-evidence) and [A3D19](../limits/3d-pixel-art.md#a3d19--first-scene-experiment-profiles) provide a finite 1440×960 M1 Pro result for one rig with ordinary sprites and shared props, including requested 1×/8× operation. They are a partial contribution to this gate. The lower-end device, matched multi-mercenary populations, actual 1920×1080/eight-fire workload, long native acceleration, command tails and wider fallback matrix below remain unqualified.

[RCP10/RCP11](completed/2026/renderer-comparison.md) extend the existing profiler for an initial PlayCanvas/WebGL2 versus Three.js/WebGL2 comparison. Reuse only evidence whose actual device, activity, art and measurement scope matches a requirement here. A valid narrower replay or a faster backend does not close V3D11's physical-device, live-game, accessibility or art acceptance.

- [ ] Measure actual physical-GPU cold/warm behavior, asset diversity, skinning, material/alpha/shadow cost, decode/upload stalls, simultaneous swap residency and cleanup. Use A3D targets as proposals, not results. Include a named physical lower-end integrated GPU and the M1 Pro reference at actual 1920×1080, Detailed/Economy, matched sprite and moving mercenary populations, eight shadowed fires and requested 3× native progress. Record achieved game-time ratio/debt, displayed-frame and CPU/GPU p50/p95/p99/max, command-to-display tails, peak/retained memory and visual fallback correctness. Lower-end hardware is not currently available; SwiftShader does not close this gate. The earlier eight-fire sprite result does not establish the model workload. Coordinate long sessions/storage contention with PF00/PF11 and cold/reveal correctness with SW18.16.
- [ ] Prove quality degradation preserves identity/state/gear, captions, input, reveal permissions and non-canvas alternatives. Test reduced motion, narrow screens, resize/DPR and unsupported/context-lost graphics.
- [ ] Profile the full application at ordinary and supported accelerated speeds, including the 8× goal. Distinguish renderer work from native spatial/sensory/cognition/persistence limits. Optimize the measured source instead of assuming mesh count or pixel count explains everything.

**Exit:** a documented device/workload envelope and graceful fallback with no claimed universal population or FPS. Deferred performance/privacy regressions remain with their parent owners.

## V3D12 — Release decision and canonical documentation

**Owners:** maintainer and creator art review. **Depends on:** the capabilities actually proposed for release, not every aspirational family.

- [ ] Review the moving camp against the creative brief and compare production effort with the retained sprite approach. Select which families adopt 3D, remain hybrid, or remain 2D.
- [ ] Attach actual Q-scenario, live-provider and device evidence to the completed tasks. Keep untested states/families/devices explicit and unchecked; distinguish native fixture success from real generation quality.
- [ ] Update current behavior only after delivery in world presentation, architecture, procedural/runtime art and relevant SW/INV/PO owners. Record accepted decisions in their existing decision/changelog owners; this proposal alone does not establish them.

**Exit:** a coherent scoped release and trustworthy documentation, not a claim that every invention can now produce an arbitrary fully functional 3D world object.

## Proposal coverage and deferred choices

The feature spec owns product scenarios and non-goals; the technical design owns data/lifecycle/rendering; the family document owns variations, bodies, garments, objects, construction and state; the pipeline owns 2D-first/direct-model generation and publication; validation owns concrete comparison and failure evidence; A3D owns numerical proposals. This split avoids parallel definitions of the same contract.

D24 retains art-production direction, D09/R01 retain device/performance selection, and R02 retains repeatable asset-production research. Open choices are the final pixel profile/scale, family-specific silhouette tolerances and animation cadence, selected provider/model/rights and useful-asset economics, and automatic-review thresholds. The recommended defaults are already in the proposal; these remaining choices need evidence, not an implementation blocker that demands a general framework first.

## Verification status

The current tracker reconciles the actual [starting-scene experiments and device report](../verification/starting-scene-pixel-art.md), linked character/environment/effects/prop/native-gameplay evidence and the deferred standalone splatting result. V3D01.1–V3D01.11 close their finite investigation and technical-verification criteria; V3D01.12 retains human review and style adoption. Broader pipeline/device tasks remain unchecked. This documentation reconciliation adds no executable behavior or provider work.

### Historical direction-only documentation verification

The earlier first-scene direction, design and tasks were revised from the then-current local documents and delivered MER10 evidence. That update changed zero executable logic lines and ran no rendering/animation/provider experiments; task boxes stayed unchecked. Its 18 affected documents passed pinned formatting, local file/heading-link review and task-owned diff/whitespace review; twelve unique child tasks and eight experiment procedures were checked. Those checks verified the design update only.

### Original proposal inspection

The baseline was read through the GitHub connector, including root/routed guidance, current presentation/spatial contracts, art-direction brief, runtime/procedural art, invention tracker, public entity view, renderer boundary and pinned PlayCanvas package. Public engine/glTF/provider documentation informs the proposed adapter boundaries with stated limitations. No application run, browser art comparison, paid execution, or runtime performance qualification was performed for this design-only task. Content/link/diff review of the completed documentation package is the applicable verification, not a runtime pass.
