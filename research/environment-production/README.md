# AI-assisted environment production for Open Legend

**Research and proposed experiments · 16 December 2026**

**A high-fidelity crossing is a credible experiment. The cost of a continent is unknown.** Old Hollinside shows how an artist can finish a particular view. City Sample shows how agents can edit reusable rules for many sites. Neither measures the cost of building, changing and running an inhabited Open Legend region. Reuse ordinary assets where rights permit. Spend original work on the silhouette, construction, history and route through a place.

**First try the inhabited crossing with the assets already cleared for it.** Can a traveler spot the destination, find it under the canopy, choose a place to stay and guide someone back? A ruined toll house is one optional landmark. A photo can guide the view, a measured plan the dimensions and a rough landscape the skyline. Give the agent those constraints and the available kit, then ask for a local revision.

## Choose a starting point

| Question | Read or try | Evidence strength |
| --- | --- | --- |
| How did a single artist make Old Hollinside? Can a reference image become a scene? | [Rebuild a site from photographs](reference-to-site.md) · [Tripo, Blender and whole-scene alternatives](reference-to-site.md#would-generating-the-whole-scene-first-save-time) | Artist breakdown and vendor walkthroughs. The comparison procedure is proposed. |
| Can an AI actually change an Unreal world generator? | [Reproduce the City Sample forest edit](city-sample.md) and adapt its rules to a medieval gate. | Downloadable graph, prompt in the asset and expected result. This is the best first agent exercise. |
| Can we start with New Zealand? | [Prepare a 4.032 km valley](terrain.md) · [Apply learned terrain detail inside a mask](terrain.md#use-ai-directly-on-the-terrain) | Public data and documented tools. Raster arithmetic and seams checked on synthetic data only. |
| How do we extend a valley into a continent? | [Five game pipelines, terrain, travel, settlements, forests and revision costs](continent.md) | Developer accounts and working examples. Applying them here is a recommendation. |
| What should fill the world? | [82 landscape studies organized by player interest](landscape-atlas.md) and by terrain, from a hidden orchard to a disappearing lake. | Real visual references, original fictional places and construction ideas. |

## The shortest practical route

1. **Test the journey with simple shapes.** Use two plausible sites and one visible destination. [Change the reason to stop](../../docs/research/procedural-generation/README.md#one-crossing-two-reasons-to-stay) before polishing the view. Once the route works, freeze it for the art comparisons.
2. **Pick the experiment that addresses the expensive step.** For repeated placement edits, try Epic’s small graph and its supplied answer with an agent. This needs no new generated models. For a missing shape, compare one approved prop with a generated candidate from permitted views. For uncertain composition, compare direct kit assembly against a generated scene guide. Skip steps that do not address a problem.
3. **Learn what a region costs.** Use GIS and Houdini for a separate valley study if those tools are available. Keep the same ground across procedural and hand-placed comparisons. Use Unreal’s procedural content generation (PCG) graphs for a controlled public patch if the existing approach needs improvement. A full Houdini setup is unnecessary for the first site.
4. **Expand by evidence.** Repeat the recipe at another crossing, change one route, cross a region boundary and revisit the first site. Then try a second geology and building tradition. [Compare the second valley](continent.md#try-the-same-kit-in-a-second-valley) for both the cost of reuse and the new choices it gives a traveler.

Do the expensive generation during authoring. The results the game needs are inspectable geometry, material maps, placements, rules and approved world facts. The player need not wait for a model to decide what lies across the next hill.

## What to source

Check the project’s existing library first. These are examples to evaluate if gaps remain. No files were acquired or approved by this study.

| Need | Candidate | First inspection |
| --- | --- | --- |
| Quiet ground and traveled path | [Forest Floor](https://polyhaven.com/a/forest_floor), [Mud Forest](https://polyhaven.com/a/mud_forest) | Match real leaf size, remove obvious repeats, check wet and dry response. |
| Bank and exposed roots | [Six mossy rocks](https://polyhaven.com/a/rock_moss_set_01), [Pine Roots](https://polyhaven.com/a/pine_roots) | Fit rock type and direction to the bank. Attach roots to a plausible tree or eroded soil. |
| Canopy and understory | [Fir Tree 01](https://polyhaven.com/a/fir_tree_01), [Island Tree 01](https://polyhaven.com/a/island_tree_01), [Fern 02](https://polyhaven.com/a/fern_02) | Compare silhouettes, species, wind support and shading from below. A coastal tree may belong only on the exposed headland. |
| Toll house | [Sandstone Blocks 04](https://polyhaven.com/a/sandstone_blocks_04), [Medieval Blocks 02](https://polyhaven.com/a/medieval_blocks_02) | Calibrate course height against the opening. Make reusable corners and a custom damaged crown. |

[Poly Haven assets are CC0](https://polyhaven.com/license). Open Legend’s [current visual and rights decisions](../../art-direction/decisions.md#current-visual-requirements) allow CC0 or CC BY for sourced third-party game art. Generated work has separate rights checks. Check display, AI input, game use and file redistribution separately. The [Fab Standard terms](https://www.fab.com/eula) restrict standalone redistribution. Individual runtime files may be exposed here. Use sample projects to study the method within their terms. If the project’s license policy adds substantial work or excludes a better asset, [review it separately with Mike under RP12](../../docs/maintainers/revisitable-policies.md#rp12--third-party-art-licenses). Show the best permitted alternative, the gap and which uses need permission.

For an actual import, follow [the project asset workflow](../../docs/asset-workflow.md) and [trace an asset through the Unreal package](../../docs/production-workflows/unreal/art.md). Retain source, author, rights, edits, exact revision, hashes, materials and dependencies outside Git as appropriate. Check the selected release, credits and full cooked result. Putting a model in a local editor folder does not put it in the distributed game.

## A pilot Mike can judge in motion

This is a proposed way to answer [AD09](../../docs/maintainers/art-direction.md#ad09--landscape-and-asset-comparisons) and the [procedural environment questions](../../docs/research/procedural-generation/README.md). The [Unreal 5.9 workflow](../../docs/production-workflows/unreal/README.md), [visual brief](../../art-direction/final-board/creative-brief.md) and [playable landscape acceptance](../../docs/features/unreal-player/landscapes-and-building.md#acceptance) remain authoritative. Use a study world and retain Main’s opening.

**One continuous journey.** Begin in the released woodland. Turn through irregular foreground boughs toward a distant notch. Follow a worn path to a gravel bank. Cross into an inhabited clearing, approach a clothed person in motion, step inside a building and look back across water. Keep a changeable structure on the route even if the landmark itself is only scenery.

**For an agent-assisted pass**, select the relevant inputs from a metric plan and section, fixed camera, annotated photos, approved catalog, example graph, public exclusion mask and requested change. Retain an independent view for comparison. AD09’s provider approval and source permissions still apply.

> Inspect the supplied plan, height profile, references and approved kit. Identify the smallest set of edits for the crossing. Mark measured, inferred and invented details. Preserve the skyline, water profile, approach width, entry and foundation. Report unknowns and missing pieces before generating anything. Work on the study copy. Return the changed rules, object list and transforms, before and after views, rejected candidates, cost and the affected area.

**Compare one choice at a time.** Hold the route revision, camera, geometry, weather, time, exposure, device and renderer settings steady within each pair, except the factor being evaluated.

| Trial | Hold fixed and change | Decision |
| --- | --- | --- |
| Surface finish | Same meshes, painted versus naturalistic materials. Test lighting separately. | Which makes bark, wet stone, cloth and roof edges read correctly in motion? |
| Reference strategy | Same kit and yard, direct assembly versus an intermediate generated scene. | Does it improve the withheld angle or reduce total work after repair? |
| Placement | Same art, hand placement versus existing rules. If costly or unclear, try [one seeded public patch](../unreal-engine-5-9-capabilities-and-workflows.md#experiment-c-one-seeded-decorative-patch-as-an-authoring-time-export). | Which produces a clearer route with less labor after moving the path? |
| Revision | Change the same gate or approach in each candidate. When supported, modify a shelter, leave and rejoin with two observers. | Did only appropriate content change? Did the edit persist? Could a gap in the trees, smoke, a shadow or a distant roof disclose a private change? |
| Delivery | Repeat the accepted walk on modest and richer settings, then vary dawn, noon, dusk, night, firelight and supported weather. | Do entrances, silhouettes, footing and people remain readable? Separate camera-only shimmer from wind motion and loading delays. |

**Record for each candidate** the input and recipe versions, device and settings, person-minutes for preparation through repair, generation cost including retries, waiting time, attempts, accepted assets, edit time, unplanned changes, visible defects, frame-time spikes, memory and streaming behavior. Divide total labor and spend separately by accepted outputs. A batch with zero accepted results is a failed batch. Keep unsupported checks open.

**Interpret each result separately.** A successful traversal establishes access. An unprompted detour or return is evidence of interest. Mike’s assessment covers atmosphere. A timed revision measures production work. If players want to go but lose the way, repair the approach. If they understand the choice and prefer somewhere else, learn why before making it louder or more expensive.

The [existing landscape task](../../docs/maintainers/art-direction.md#ad09--landscape-and-asset-comparisons) owns the art comparison. [FPV06 and FPV07](../../docs/maintainers/first-playable-validation.md#fpv06--observe-survival-building-and-character-choice) own ordinary play evidence. A directed study in a separate region cannot qualify Main. The atlas adds no required scenes, new gameplay or approval to purchase, upload or publish assets.
