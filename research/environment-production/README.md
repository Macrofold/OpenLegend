# AI-assisted environment production for Open Legend

**Research and proposed experiments · 16 December 2026**

A small team can credibly attempt a woodland, ruin and crossing at the target visual quality with existing tools. The strongest approach is to **generate and revise the rules for a place**, buy or reuse the ordinary ingredients where rights permit, and spend original work on its silhouette, construction, history and route through it. The evidence supports individual assets, convincing scenes and large procedural worlds. We have no measured cost or performance case for an entire Open Legend continent at this finish.

**My first experiment would be a ruined toll house on the inhabited crossing.** A photograph fixes the intended view. A plan fixes the dimensions. A rough landscape fixes the skyline. A curated kit supplies most surfaces and parts. An agent fits the pieces, edits generation rules and brings back matched views. Moving the crossing after the first pass tells us whether we have a repeatable method.

## Choose a starting point

| Question | Read or try | Evidence strength |
| --- | --- | --- |
| How did a single artist make Old Hollinside? Can a reference image become a scene? | [Rebuild a site from photographs](reference-to-site.md) · [Tripo, Blender and whole-scene alternatives](reference-to-site.md#would-generating-the-whole-scene-first-save-time) | Artist breakdown and vendor walkthroughs. The comparison procedure is proposed. |
| Can an AI actually change an Unreal world generator? | [Reproduce the City Sample forest edit](city-sample.md) and adapt its rules to a medieval gate. | Downloadable graph, prompt in the asset and expected result. This is the best first agent exercise. |
| Can we start with New Zealand? | [Prepare a 4.032 km valley](terrain.md) · [Apply learned terrain detail inside a mask](terrain.md#use-ai-directly-on-the-terrain) | Public data and documented tools. Raster arithmetic and seams checked on synthetic data only. |
| How do we extend a valley into a continent? | [Five game pipelines, terrain, travel, settlements, forests and revision costs](continent.md) | Developer accounts and working examples. Applying them here is a recommendation. |
| What should fill the world? | [Sixteen linked landscape studies](landscape-atlas.md) from wet fiords and upland passes to worked hillsides, mining towns and tidal ports. | Real visual references, original fictional places and construction ideas. |

## The shortest practical route

1. **Learn the editor interaction in a sample.** Try Epic’s small graph with Codex or Claude. Give it a selected graph and working example. Confirm that redrawing a road regenerates its dependent lots and forest. Avoid paying for generated models during this exercise.
2. **Make an original place with a small kit.** Use an approved set of props, vegetation and materials. Assemble a measured blockout in Blender. Generate individual missing pieces from owned images where the fit is forgiving. Keep a direct kit-based assembly as the baseline. Test the optional whole-scene intermediary on the same brief.
3. **Learn what a region costs.** Use GIS and Houdini for a separate valley study if those tools are available. Keep the same ground across procedural and hand-placed comparisons. Use Unreal’s procedural content generation (PCG) graphs for a controlled public patch if the existing approach needs improvement. A full Houdini setup is unnecessary for the first site.
4. **Expand by evidence.** Repeat the recipe at another crossing, change one route, cross a region boundary and revisit the first site. Then try a second geology and building tradition. Compare time saved on reuse with time spent on cleanup and revisions.

Do the expensive generation during authoring. The results the game needs are inspectable geometry, material maps, placements, rules and approved world facts. The player need not wait for a model to decide what lies across the next hill.

## What to source

Check the project’s existing library first. These are examples to evaluate if gaps remain. No files were acquired or approved by this study.

| Need | Candidate | First inspection |
| --- | --- | --- |
| Quiet ground and traveled path | [Forest Floor](https://polyhaven.com/a/forest_floor), [Mud Forest](https://polyhaven.com/a/mud_forest) | Match real leaf size, remove obvious repeats, check wet and dry response. |
| Bank and exposed roots | [Six mossy rocks](https://polyhaven.com/a/rock_moss_set_01), [Pine Roots](https://polyhaven.com/a/pine_roots) | Fit rock type and direction to the bank. Attach roots to a plausible tree or eroded soil. |
| Canopy and understory | [Fir Tree 01](https://polyhaven.com/a/fir_tree_01), [Island Tree 01](https://polyhaven.com/a/island_tree_01), [Fern 02](https://polyhaven.com/a/fern_02) | Compare silhouettes, species, wind support and shading from below. A coastal tree may belong only on the exposed headland. |
| Toll house | [Sandstone Blocks 04](https://polyhaven.com/a/sandstone_blocks_04), [Medieval Blocks 02](https://polyhaven.com/a/medieval_blocks_02) | Calibrate course height against the opening. Make reusable corners and a custom damaged crown. |

[Poly Haven assets are CC0](https://polyhaven.com/license). Open Legend’s [current visual and rights decisions](../../art-direction/decisions.md#current-visual-requirements) allow CC0 or CC BY for sourced third-party game art. Generated work has separate rights checks. A license to display something, upload it to a generator, ship it in a game and redistribute its underlying file can grant very different permissions. The [Fab Standard terms](https://www.fab.com/eula) restrict standalone redistribution. Individual runtime files may be exposed here. Use sample projects to study the method within their terms. Bring a superior restricted asset to [RP12](../../docs/maintainers/revisitable-policies.md#rp12--third-party-art-licenses) for a separate decision.

For an actual import, follow [the project asset workflow](../../docs/asset-workflow.md) and [trace an asset through the Unreal package](../../docs/production-workflows/unreal/art.md). Retain source, author, rights, edits, exact revision, hashes, materials and dependencies outside Git as appropriate. Check the selected release, credits and full cooked result. Putting a model in a local editor folder does not put it in the distributed game.

## A pilot Mike can judge in motion

This is a proposed way to answer [AD09](../../docs/maintainers/art-direction.md#ad09--landscape-and-asset-comparisons) and the [procedural environment questions](../../docs/research/procedural-generation/README.md). The [Unreal 5.9 workflow](../../docs/production-workflows/unreal/README.md), [visual brief](../../art-direction/final-board/creative-brief.md) and [playable landscape acceptance](../../docs/features/unreal-player/landscapes-and-building.md#acceptance) remain authoritative. Use a study world and retain Main’s opening.

**One continuous journey.** Begin in the released woodland. Turn through irregular foreground boughs toward a distant notch. Follow a worn path to a gravel bank. Cross into an inhabited clearing, approach a clothed person in motion, step inside a building and look back across water. Frame a damaged toll house as a landmark. Keep a changeable structure on the route even if the ruin itself is only scenery.

**Give the agent** a plan and section in metres, anchor locations, a held camera, annotated photos with their purposes, the approved catalog, the most relevant working graph, an exclusion mask built from public inputs and the proposed change. Retain an extra view outside its input.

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

**The deciding observation** is an uncoached player noticing a destination, wanting to go, reaching it, identifying somewhere to build and recognizing a change on return. Record Mike’s assessment of atmosphere separately. Prefer the simplest approach that preserves those results and reduces the cost of the second place. This research made no player, renderer, asset, policy or world-generation changes.
