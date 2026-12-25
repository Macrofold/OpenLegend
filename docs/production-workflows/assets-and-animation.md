# From an idea to a working object or animated entity

**Status:** proposed offline production procedures. The [shared workflow](README.md) owns briefs, handoffs, revision and tool-selection methods. The current mercenary is a delivered fixed-asset pilot; general imported/generated families, rig coverage and runtime appearance publication remain open in [V3D](../maintainers/3d-pixel-art.md).

For the tool-by-tool execution of these stages (reference views, generation or library fitting, cleanup, rigging, clips, export and in-game review), follow [3D models](art-flows/3d-models.md) in the [art workflow](art-flows/README.md); this chapter keeps the game purpose, behavior and integration.

The purpose is to create recognizable things and expressive people that participate in the game. A carried tool should look related to its inventory image. A body should communicate intention before contact and visibly recover afterward. Clothing and possessions should help identify a person at the camera distance where play happens. These aims follow the [current art direction](../../art-direction/decisions.md#current-direction-at-a-glance); no new style or character anatomy is selected here.

## Choose the representation before the tool

Model and animation generation default to the [prototype path](art-flows/README.md#prototype-path)
and stop at the requested usable export/preview. Requested motion includes only the needed rig
and clips. Later [polish/finalization](art-flows/production.md#polish-or-finalize-a-selected-model)
resumes that source; integration and family qualification apply only when their outcomes are requested.

| Need                                                     | Useful route                                                                            | Stages that can be omitted                                          |
| -------------------------------------------------------- | --------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| An existing thing already has suitable approved art      | Inspect and integrate exact reuse                                                       | New concept, generation and unnecessary source reconstruction       |
| A familiar object differs in supported material or parts | Compose a compatible family and finish                                                  | Whole-object generation; rigging when the result is rigid           |
| A new rigid silhouette matters                           | Concept when useful → model → material → export → working object                        | Concept image when direct modeling communicates the form adequately |
| A person can use a known compatible body and rig         | Identity/outfit design → fit parts → reuse or create motions → export → action bindings | New body generation and new rig creation                            |
| A different articulated form is needed                   | Body/behavior study → source geometry → family-appropriate rig → motion → qualification | Automatic assumption that a humanoid rig or clip will fit           |
| A final sprite or illustrated icon fully serves the use  | Editable 2D source → required directions/states → game representation                   | Mesh, skinning and 3D export                                        |

Camera compatibility remains an existing requirement. A fixed-angle sprite is insufficient for views it does not describe; a model with an attractive front can still fail from the back or above. Reuse the accepted camera and appearance-family decisions in [world presentation](../world-presentation.md) and [3D appearance families](../projects/3d-pixel-art-appearance-families.md). A production convenience does not silently restrict the camera.

## Rigid objects and equipment

### 1. Define the thing and the role of its appearance

**Consume:** the current object/definition, actual supported use, [presentation requirements](../invention-art-pipeline.md#2-the-shared-presentation-contract), creative direction, and a reproducible game scene.

**Produce:** a short object brief describing meaningful parts, scale, silhouette, material regions, contact surfaces, grip or pivot, required openings, and world/inventory/equipped representations that the current task needs. Record which features are identity-defining and which are cosmetic freedom.

The gameplay owner supplies facts; the art contributor translates them into visible cues. For a hypothetical container study, an opening and movable lid matter only if the selected task needs them, but a depicted opening should not misleadingly conceal an unusable solid surface. Do not add capacity, storage, protection or interaction merely because those are conventional for similarly named objects.

**Useful result:** a reviewer can explain what the player should recognize and what the appearance must preserve. If the item's benefit or identity is unclear, repair the brief before expensive finishing.

### 2. Explore the form and establish the usable blockout

**Consume:** the brief, existing approved assets and compatible parts, reference rights, and the physical dimensions or attachment requirements owned by the game.

**Produce:** the smallest useful visual comparison and a rough in-game or authoring blockout. Select exact reuse, composition, direct modeling, procedural geometry, or a generated candidate according to what is missing.

An art contributor or image model can explore form and material. A native integration contributor can prepare the existing supported interaction with a simple representation in parallel. Both use the same scale and functional facts. Neutral construction views can guide a mesh generator; a richly lit illustration can instead serve as an aesthetic reference. Label those purposes so painted lighting and imagined hidden geometry are not mistaken for construction data.

Inspect silhouette at gameplay size before surface detail. Include another object or person as a scale reference. Prefer deliberate alternatives that settle shape or identity over repeated random sampling of almost the same design.

**Useful result:** a chosen form that reads clearly in context and has an ordinary interaction path where that scope exists. If the form conflicts with actual use, revise the form or explicitly return the capability question to its owner. A model prompt cannot resolve a missing mechanic.

### 3. Produce an editable model and material source

**Consume:** the selected form, stable dimensions and parts, compatible material recipes and the runtime representation requirements.

**Produce:** an editable source containing correctly separated important parts, usable geometry, explicit pivots/anchors, UVs or other supported material mapping, and the required exported texture channels. Preserve the selected reference and source-to-output relationship.

Blender or another already selected authoring tool can construct and repair the source. Procedural tools are useful for repeated forms, proportion controls or material families. Image-to-3D generators from the [default tool roster](art-flows/tools.md#default-roster) supply candidates when they remove work; generated output still needs full-object inspection and finishing.

Check backs, undersides, handles, holes and contact surfaces. Remove accidental fused parts and surface features that imply a different function. Check whether texture highlights are baked into base color and whether they conflict with the game's lighting. Keep source geometry simple enough for the intended use, but preserve meaningful silhouette and openings rather than optimizing an arbitrary polygon number.

**Useful result:** the next contributor can make a specified change in the source without reconstructing the object. If the generator repeatedly produces the wrong topology or merged pieces, retain the useful concept and switch the production step to ordinary modeling or composition.

### 4. Export and inspect what the game will actually receive

**Consume:** the editable source and the current supported export/import profile.

**Produce:** the exact runtime artifact and dependent textures, with source revision and meaningful export settings recorded. Request or export only formats that the next stage consumes.

Normalize scale, orientation, root, and pivots in the correct source owner. Check the resulting bounds, hierarchy, material interpretation, texture color space, and supported features. Export **FBX**, **glTF 2.0 (`.glb`)**, or **USD** for **Unreal Engine 5 Interchange** (`1 m = 100 uu`, Z-up left-handed conversion) and inspect the imported asset in Unreal Engine 5; a Blender viewport alone does not prove the importer preserved normals, materials, or transforms.

The proposed general intake requirements remain in the [3D pipeline design](../projects/3d-pixel-art-asset-pipeline.md#6-quarantine-conversion-and-validation). A manually prepared trusted pilot can use its selected delivery path without claiming that arbitrary external intake is implemented. Reuse its actual scope and evidence.

**Useful result:** the exported artifact preserves the parts and appearance needed by the consumer. If a material or transform changes during export, repair the export/source convention instead of accumulating unexplained runtime offsets.

### 5. Produce coherent world, inventory and equipment views

**Consume:** the accepted object identity and each representation's actual display role.

**Produce:** only the needed alternate depictions. A render from the accepted model can provide a consistent icon; a separately finished icon can exaggerate small details for readability while retaining identity. A held version uses the compatible attachment and actual equipped object, rather than another unrelated decorative copy.

Review representations together at their real sizes. Keep orientation, silhouette, distinctive materials and markings coherent. An inventory image may need stronger separation than a world model, while live text, stack quantities and control states belong to the UI. Do not bake them into the artwork.

**Useful result:** the player can recognize the same thing across its views. If a beautiful icon suggests a different weapon or material, revise the icon or reconcile an intentional identity change before expanding the family.

### 6. Integrate and play the complete object

**Consume:** the prepared artifact, actual object identity and supported interaction, current state, and existing rendering/attachment contracts.

**Produce:** a working game representation, the relevant interaction evidence, and the source/export references needed to revise it.

Use the current renderer and native object owners. Art does not alter collision, reach, capacity, custody or permissions. Inspect the object in representative light and camera views, then use its real supported action. Where the task includes equipping or dropping, confirm that appearance follows the actual result and remains coherent during movement. A refused or pending action must not look completed.

Inspect changed loading, replacement and teardown behavior when those are part of the task. A delayed image or model must not restore a removed object or overwrite a later state. The [runtime appearance owner](../invention-art-pipeline.md#7-durable-work-storage-and-publication) owns those semantics; an isolated source-art study does not need an unrelated runtime test project.

**Useful result:** the item reads clearly, feels at home in the world and participates in the intended task. Record remaining artistic or device qualification honestly in the existing study and implementation records.

### 7. Establish the family when reuse is valuable

**Consume:** the accepted source and one meaningful requested change.

**Produce:** a second useful variation or revision using the preserved source, with the correction effort recorded.

A second material, length, ornament or compatible attachment is useful evidence only if the result is actually needed and the changed attribute is allowed by the underlying object. Do not change mechanics merely to demonstrate variety. Keep a one-off handcrafted object when that is the economical choice; a parameterized family earns its setup cost through recurring use.

## Articulated people and creatures

New bundled-world people follow the [people-from-parts production gate](../maintainers/art/people.md). The general techniques below do not authorize a clothed one-piece person or turn a rejected body into an approved source. Required body, face, hair and clothing separation is distinct from optional separation merely to improve a generation result.

### 1. Connect visible identity to character purpose

**Consume:** the selected character/body direction, permitted authored facts, actual supported behavior, equipment needs and the [current art direction](../../art-direction/decisions.md#current-direction-at-a-glance).

**Produce:** a visual identity brief with silhouette, posture, body shape, clothing, hair, skin/material identity, carried possessions and the actions that matter first. Define what distinguishes this person at gameplay distance and what a portrait or close view adds.

The character author and visual contributor work together. Clothing and habitual pose can suggest a person's concerns without requiring a generated biography to become public knowledge. Connect deeper authoring to [characters and play](characters-and-play.md); the art route does not invent personality, remembered events or authoritative anatomy.

In the existing brief, distinguish **features to preserve**, **the requested change**, and **unresolved construction**. Include the real body dimensions, an ordinary-play reference frame, the most useful close view, and the selected action/equipment cases. Mark which face, hair, skin, silhouette, asymmetry and possessions are already authored facts; leave unspecified details as art choices rather than invented history. A repaired coat may be an authored starting detail without a fabricated repair event. Clothing, facial structure or a gait must not become an automatic morality, personality, disability or private-emotion label.

Judge continuity from the features intended to be visible in the selected presentation. Deliberate concealment or a supported transformation may change what can be recognized; a portrait, icon or review rule must not reveal a concealed face, mark or association. This qualifies the art checks, not the world's recognition or disclosure rules.

Use anatomy/material reference and a few purposeful silhouettes or poses to settle the question that is actually open. If a generated concept needs reconstruction views, derive matching front/side/back views from the selected design with the same scale and pose; inspect disagreements before modeling. Retain a polished illustration as a mood reference separately from neutral construction information. Do not request a full turnaround when the existing editable model already answers the question.

Use the current mercenary source and [study record](../maintainers/art/mercenary.md) where compatible. Its existence means the next useful question can be motion quality, outfit fit, production effort or another expressive case, rather than another isolated proof that a 3D person can render.

**Useful result:** the character has a recognizable visual promise and a short list of actions needed by the selected play. More cosmetic detail is valuable when it supports that promise at the actual viewing scale.

### 2. Choose a body and rig family before detailed production

**Consume:** the identity brief, existing source bodies and rigs, attachment conventions, and action/pose requirements.

**Produce:** a chosen body/rig route and explicit compatibility assumptions. Use an existing fitted body where it serves the character. Generate or author a different body when its distinctive form matters. Treat a new anatomy as a separate production capability.

A skeleton with familiar joint names is not enough to prove compatible scale, proportions, bind pose or animation. Likewise, a provider's “automatic rigging” label does not establish nonhuman anatomy, garments or usable equipment contacts. The [appearance-family design](../projects/3d-pixel-art-appearance-families.md) and [V3D05–V3D06](../maintainers/3d-pixel-art.md#v3d05--rigged-character-and-equipment-family) own family coverage.

Before detailed finishing, fit a rough body and the most demanding selected garment/tool to the chosen rig, export them through the existing trusted path, and inspect a stand, turn and representative bend in the named consumer. Use PlayCanvas for browser checks and [Unreal art handoff](unreal/art.md) for native integration. This early rehearsal finds bad scale, bind pose, foot anchor, camera readability and material assumptions while they are cheap to change. Use the family's [compatibility record](../projects/3d-pixel-art-appearance-families.md#qualify-the-reusable-fit-envelope); a new generic importer is not a prerequisite for this bounded offline rehearsal.

**Useful result:** the team knows which geometry can share a rig and clips, which pieces are rigid attachments, and which shapes need deliberate deformation. If the intended costume depends on an unavailable fit or cloth solver, simplify that production choice or scope its missing capability explicitly.

### 3. Build, fit and skin the editable source

**Consume:** the accepted form, body/rig convention, materials, clothing and equipment boundaries.

**Produce:** editable mesh, skeleton, skin weights and fitted parts, with meaningful pivots and attachments. Keep body, garments, hair and rigid equipment separate where their use requires it.

Generate separate parts when independent control over an important feature saves more work than fitting and assembly. For example, replace an unsatisfactory head while preserving an approved body and outfit. Keep the same approved proportions, construction views and identity features across requests; check neck dimensions, seam position, surface normals, material continuity and deformation after assembly. A separately generated head may become part of one skinned source. Production parts, exported draw units and gameplay equipment are three different decisions: join or retain parts according to deformation, actual equipment changes and measured rendering cost, not according to how a generator happened to produce them. Separate requests do not establish interchangeable garments or a provider's automatic part-generation capability. Generating a part creates a candidate; segmentation splits existing geometry; completion reconstructs missing surfaces. Splitting a dressed shell does not recover a usable body underneath it. Inspect completed surfaces for invented anatomy or caps across intentional necklines, sleeves and hems; the [people-from-parts procedure](art-flows/people.md) and [requirements](../maintainers/art/people.md) still apply.

When a directly generated mesh preserves the intended form and supports the required movement, materials and runtime complexity, refine it instead of automatically rebuilding it. Use a high-detail source or rebuilt topology only when it solves a specific silhouette, deformation, shading or delivery problem; baked surface detail cannot restore a missing outer silhouette. Quad output is an authoring option, not an acceptance criterion: useful joint structure, final exported triangles, vertex splits, skinning and the rendered result matter. A low polygon count does not authorize the rejected visibly low-poly aesthetic.

Inspect deformation at representative joint extremes before creating a long animation set. Check shoulders, elbows, hips, knees, 30-bone hands/fingers, and other relevant joints for this anatomy. Test garment contact, active `bodyCompression`, and silhouette under movement. For a two-contact item, choose the primary attachment and a supported way to maintain the second contact (authored/baked joint motion or Unreal Control Rig / IK). A rigid bag or breastplate can follow a bone while a strap crossing a bending joint needs skinning (up to `8` influences in Unreal Engine 5). Fix base skin weights first, add **Unreal Pose-Space RBF (`Pose Driver`)** correctives for extreme joint bends where needed, drive hinged rigid armor plates (`pauldrons`, `fauld lames`, `tassets`) via **Unreal `RBAN`** colliding against the Physics Asset (`.phat`) and small hanging straps via **`AnimDynamics`**, and use **Unreal Chaos Cloth / Panel Cloth** (single-sided simulation proxy + render mesh) for cloaks, skirts, and loose drapes, retaining skinned fallbacks for distant LODs and reduced motion.

This work can run alongside rough action timing on the agreed rig, but changes to the body or skeleton must be communicated before dependent skinning or final clips are treated as complete.

Finish materials after the rough deformation pass. Check eyes/brows/hair, hands, garment closures, boots, and equipment at their actual screen size; add detail where it changes recognition or action reading. Keep quiet fabric and skin regions around those accents. Separate base color from directional light and highlights, inspect contiguous UV charts, `MikkTSpace` tangents, and `BC7`/`BC5` normal polarity, assign shared **Unreal Substrate / Master Materials** (with per-material tiling Detail Normals, Subsurface Profile/Substrate skin, Cloth Fuzz, Anisotropic Metal, Masked/POM Chainmail, Eye refraction, and Groom/hair shaders), and check the result under **both Lumen look-dev lighting (daylight, shade, firelight) and the active `apps/unreal` client renderer profile**. A provider's de-lighting option is not evidence that the output is free of painted lighting.

**Useful result:** the source deforms adequately for the supported actions while preserving identity. Repair a bad bend in geometry, weights or rig constraints rather than hiding it with a single camera angle.

### 4. Produce motion that serves an action

**Consume:** a compatible rig, the actual action's start, interruption and outcome meanings, equipment, contact targets and the intended emotional reading.

**Produce:** editable selected clips and transition requirements. Start with compatible existing motion where useful. For missing human motions, the [animation procedure](art-flows/animation.md) owns the selected Kimodo route, exact qualification status and target-preserving authoring steps; MotionBricks is optional for supplied-pose transitions. These routes run only when animation is needed, produce ordinary baked assets, and do not replace creature/specialist or hand-keyed work. The [current NVIDIA research](../../art-direction/research/3d-pixel-worlds/nvidia-animation-2026-11-04.md) records access, versions and rights; the earlier [motion assessment](../../archive/02-research/ai-game-development/07-image-3d-and-audio-models.md) remains historical source context.

Shape anticipation, weight transfer, contact and recovery so the player can read intention. Avoid treating every action as an arbitrary loop. Check feet, hands, held items, root displacement, turns and relevant interruption points. A clip that looks impressive in isolation may delay response, imply contact before a native outcome, or slide through the ground when attached to real movement.

A video can inspire timing or pose, but it is not a usable skeletal clip unless the selected tool exports the required motion data. Retargeting maps motion; it does not automatically fix contacts or adapt one anatomy's behavior to another.

For a junior contributor, use this order on each needed motion:

1. Observe or record suitable reference, identify the actual action and its native timing, and mark support, grip and contact moments. Establish which expression is authored/selected and which state is only an observer's interpretation.
2. Block a few timed poses: entry, preparation where the action provides it, useful contact/gesture, and recovery or held state. Review facing, weight and intention at ordinary play size before smoothing curves. Stepped blocking is an authoring aid, not a required playback rate.
3. Fit the motion to the supported action. A quick attack cannot gain a new wind-up delay for aesthetic reasons; a cancelled attempt cannot play a successful contact effect. Shorten or abbreviate visual motion within the existing timing contract, or return a genuine mismatch to the action owner.
4. Refine spacing, arcs, weight transfer and contacts. Check the first/last pose of a loop, travel speed versus foot placement, transitions into and out of movement, and interruption before and after the consequential moment. Fix the source clip or retargeting before using IK to conceal a large mismatch.
5. Add restrained follow-through or secondary hair/cloth motion only after the main action reads. Compare it disabled and enabled, including turning, stopping, pause/resume and the supported reduced-motion behavior. Stop polishing detail that disappears at normal play scale or competes with the action.

Apply the same craft to ordinary work, carrying, rest, greeting, humor and hesitation as to attacks. Breathing, blinking or settling may decorate an eligible supported pose; they cannot override death, rest or another incompatible state. Looking at a target, greeting, refusing or reacting needs permitted action/expression evidence. Neither cosmetic motion nor a meaningful gesture may choose conduct or broadcast hidden cognition. Reuse clips with compatible movement and contact, varying them to preserve the person’s authored identity. When [two people inspect an invention differently](../features/unreal-player/art-and-agent-production.md#bodies-wardrobe-and-motion), check that the distinction reads at play distance and both versions stop when interrupted.

**Useful result:** actual joints move correctly, the action reads at game scale, and motion can be reconciled with native timing. The wider sound/effect coordination belongs in [audio and feedback](audio-and-feedback.md).

### 5. Prepare the runtime body and motion together

**Consume:** the mesh, materials, skeleton, selected clips and declared attachment convention.

**Produce:** the supported runtime artifacts and enough source information to reproduce them. Inspect the exported skeleton and channels, actual non-root joint motion, required clips, hierarchy, bounds and texture/material behavior.

Keep the intended root-motion policy consistent with [world presentation](../world-presentation.md) and the current animation consumer. Animation callbacks cannot inflict damage, transfer an item or move the authoritative body through a separate path. For a rig, clip or attachment used in precise combat, follow the [shared motion export and fit checks](../projects/physical-combat-contact-tech-design.md#one-source-for-the-animated-body-and-its-hit-shapes) when preparing or revising it. If a visual clip travels, its integration must honor the native movement and support owners rather than allowing two position authorities.

Run the existing Unreal package recipe with `--combat-fit-plan /absolute/path/to/plan.json` for the fit experiment. The plan maps each selected appearance to its installed `bodyProfile`, per-bone game-space spheres and exact cooked clip suffixes with normalized sample phases. Packaging samples the imported clips and writes `combat-fits/<sha256>.json` and the fit's digest to the art receipt in the external build directory. Bind the exact published asset path and digest in the selected world before installing it. Compare the packaged landmarks, including gaps and the raised arm, before promoting the fit.

Keep the editable master and prepare an export copy (`FBX` primary for skeletal meshes, morph targets, and clips; `glTF` or `USD` where appropriate). Author in metres/Z-up (Blender `-Y` front) so **Unreal Interchange** converts cleanly to Unreal centimetres/Z-up, preserve the foot/support anchor, and resolve scale or mirroring before final binding; changing a bound rig's transforms requires rechecking its dependent skins and clips. Bake required constraints onto supported animated joints when necessary. Export only required meshes, materials/images, skeletons, morph targets, and clips; authoring controls and a Blender preview are not Unreal playback guarantees.

Reimport the exact final export into **Unreal Engine 5** (`Interchange`) and load it through the actual look-dev or runtime path. Check missing dependencies, axis/unit conversion, `BC7`/`BC5` normal polarity, outward faces, UVs, non-root joint deformation, `LOD0–LOD3` transitions, clip names/durations/loops, attachment transforms, and animated bounds. Inspect actual cooked geometry, material instances, skin influences, and streamed textures, not just the generator's requested face count. Record unsupported features rather than silently dropping an essential garment, facial movement, or state. Structural validation is separate from visual acceptance.

**Useful result:** the actual exported animation deforms the intended body and retains compatible attachments. A running timer, successful import or moving root alone does not pass this stage.

### 6. Integrate actions, transitions and equipment in play

**Consume:** native action/state results, supported movement, current body/equipment projections and the prepared visual family.

**Produce:** an integrated character whose movement, action cues, attachments and supported condition changes follow the current game. Test the needed transitions in a real scene, including relevant turns, interruptions, equipped changes and unavailable poses.

Inspect gameplay scale, camera orbit and pitch, lighting, depth, shadows and contact. Look for sliding, grip changes, interpenetration, disappearing limbs, unreadable silhouettes and visual success after a failed action. Distinguish an art problem from input delay, native timing, interpolation, support geometry or the animation selection logic.

Preserve adequate existing poses and representations when optional polish is unavailable. Do not add an unimplemented death, injury or body state merely because an asset contains a matching clip. Conversely, a supported important state must not be silently represented by an incompatible living/idle pose. Its adequacy requirement remains with the existing family contract.

**Useful result:** the person feels present, recognizable and responsive while their action remains understandable. The evidence applies to the actual body, clips, equipment and device checked; a single character does not qualify crowds or arbitrary rigs. A manually posed or triggered work/travel/social sequence is art evidence; it does not qualify autonomous behavior or enjoyable play, which remain with the existing cognition and first-playable qualification owners.

### 7. Test a useful variation, then preserve the working recipe

When family reuse is the intended benefit, repeat the process on a second compatible outfit, body or equipment case. Record the real adjustments required. A second humanoid does not prove a quadruped route; a motion that fits a bare body may fail with a cape, pack or held tool.

Preserve the source body, rig, material family, clips, export settings and accepted game context. Add the smallest reusable instruction or preparation tool that saves repeated work, improves a meaningful revision, or prevents an observed recurring defect. Keep valuable manual decisions visible rather than claiming a fully automatic pipeline because one candidate happened to work.

Use the [matched character-production comparison](../projects/3d-pixel-art-validation.md#matched-character-production-comparison) when selecting a route for repeat use. It measures the complete accepted result and the next useful revision, including failed attempts and manual finishing. The [professional-practice research and repertoire audit](../../art-direction/research/3d-pixel-worlds/character-production-2026-10-31.md) supply evidence and existing example coverage; they do not make every repertoire entry an asset request.

## Repair map and downstream effects

For a revision or finalization, reopen the exact selected source and record which inputs change. Keep unaffected geometry, rigs, clips, materials and still-valid evidence; rebuild and inspect the affected export rather than restarting generation. The table names the checks a change invalidates, scoped to the requested use. A failed identity requirement, unusable requested motion or broken file is a blocker on the prototype path too; only nonblocking cosmetic limitations can be left for later polish.

| Finding                                          | Repair owner                                         | Dependent work to revisit                                                                                                                              |
| ------------------------------------------------ | ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Weak identity at normal camera distance          | Silhouette, proportions, outfit/material contrast    | World representation, portrait/icon agreement and poses that hide key features                                                                         |
| Wrong scale or attachment location               | Source transforms and canonical grip/pivot           | Ground contact, held view, selected body/equipment fits and export                                                                                     |
| Fused parts or unusable openings                 | Source geometry or candidate supplier                | Materials/UVs, articulation and any depiction of use                                                                                                   |
| Bad deformation                                  | Geometry, skin weights or rig                        | Affected clips, garment fits and runtime bounds                                                                                                        |
| Sliding or mistimed contact                      | Motion, retargeting or its native-timing integration | Transition, effect/audio timing and relevant actions                                                                                                   |
| Surface colour, roughness or texture detail only | Material/image source, keeping mesh and UVs          | Changed maps and export assignments, lighting, viewing distance and identity; keep the rig, weights and clips                                          |
| UV layout changes                                | UV source and dependent texture transfer/bakes       | Every map using that UV set, seams, texel scale and exported materials; no new rig unless geometry also changes                                        |
| Topology or vertex order changes                 | Editable mesh and affected skin/morph bindings       | Weight/shape transfer, needed deformations, fitted parts, bounds and export; an old vertex binding cannot be assumed valid                             |
| Skeleton, rest pose or body proportions change   | Rig/body source and retargeting                      | Dependent skins, all retained clips, garment fits, attachments, foot/grip contacts and gait metadata; matching bone names do not preserve these checks |
| A selected head or hairstyle changes             | Head/hair source and its fit to the approved body    | Identity, neck seams and weights through retained motion, hair/hat clearance, material match and bounds; keep the unchanged body and clip data         |
| One clip is added or revised                     | Motion source and the selected rig                   | That clip's duration, loop/end/contact, root travel and transitions, plus required gait metadata; preserve every other requested clip                  |
| Correct source but broken runtime view           | Export and renderer consumption                      | Final artifacts, actual game poses and loading/replacement behavior                                                                                    |
| Repeated variants lose identity                  | Shared brief, references or family controls          | Variant generation and cross-representation review                                                                                                     |

Reimport and inspect the exact final artifact after the repair. If a previously checked dependency, consumer or look changed, its relevant check is no longer reusable. Added mandatory handoff work, reduced check coverage and uncertain repair methods remain [isolated experiments](../projects/art-workflow-tech-design.md#isolated-workflow-experiments) until qualified. New family or device qualification is required only when that coverage is part of the task; one repaired character supplies evidence for its inspected combination.

## Maintained records

- **Art and sources:** [art-direction progress](../maintainers/art-direction.md), [mercenary study](../maintainers/art/mercenary.md), [creative brief](../../art-direction/final-board/creative-brief.md).
- **Implementation and qualification:** [V3D](../maintainers/3d-pixel-art.md), relevant [persistent-object work](../maintainers/persistent-objects.md), [spatial presentation](../maintainers/spatial-world.md), and the affected gameplay owner. Art study acceptance does not close their broader work.
- **Limits and constraints:** [3D art inventory](../limits/3d-pixel-art.md), [spatial inventory](../limits/spatial.md), and the relevant object/action limits. This procedure introduces no new asset counts, geometry caps, animation cadence or hardware guarantees.
- **Research:** [procedural art and animation](../../archive/02-research/ai-game-development/03-procedural-art-and-animation.md), [inspected tooling](../../archive/02-research/ai-game-development/04-skills-and-tooling.md), [specialist models](../../archive/02-research/ai-game-development/07-image-3d-and-audio-models.md).
