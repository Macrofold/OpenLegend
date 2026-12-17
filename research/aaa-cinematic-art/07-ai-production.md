# 07 · From AI concept to usable art

[Research index](README.md) · The [art workflow](../../docs/production-workflows/art-flows/README.md) owns tool defaults and production steps. The [AI evidence and benchmarks](15-ai-evidence-and-benchmarks.md) chapter goes family by family.

## Decide how much to generate

- **Lean on it early:** draft and compare concepts, build coherent references, propose material masks and test new rigid silhouettes. Check the [Midjourney version matrix](https://docs.midjourney.com/hc/en-us/articles/32199405667853-Version) rather than treating its tools as interchangeable: in December 2026, Style Reference and Moodboards are listed for V9, but Omni Reference is listed for V7, not V9. Record the exact supported model and reference files. A mood sheet answers how the object feels in the world. A modeling sheet answers what is actually there: consistent proportions and views, separated parts, neutral light and measurements. Use the already chosen design or blockout to correct conflicting views before image-to-3D.
- **Use selectively:** Meshy or Tripo as a 3D donor for a prop; texture/material proposals; video-derived or prompted animation as an editable source. Evaluate against a viable hand-built, scanned or premade choice. Don't choose a tool by how good its best render looks.
- **Keep core structure authored and checked:** fitted people, garments, rigged creatures, physical building parts, roads, water boundaries and motion contacts. AI can propose parts or solve a bounded repair; it doesn't decide how a character moves, where a settlement can be built or what a player can see.

## First good source comparison

Use the closed chest for the [in-game source test](18-first-production-rehearsal.md#2-finish-the-smallest-useful-source-test) or a jug for an offline shape test. Brief: front/back/underside, measured proportions, required clearances and material response. Use clean neutral views of the same proportions and an acceptable existing or manual control. Don't regenerate all views if one can be repaired. Pin source, provider/model, settings and repair-time cap before making candidates. If generation is authorized, use the project's [generation flow](../../docs/production-workflows/art-flows/3d-models.md), not a new automation.

Inspect silhouettes before investing in fit. For surviving candidates check rear and underside, holes, thickness, orientation, UVs, scale, lighting response, pivots and relevant contact. Compare the same placed view, or held use only if that action is supported. An offline result doesn’t qualify a shipped asset. Store exact editable/export revisions using the [study record](../../docs/production-workflows/art-flows/study-record.md). Return clear accept/reject reasons, active repair time separately from provider waiting and actual spend if any. Use a second related asset before changing the default.

| Symptom                                             | Cheapest credible next move                                                                                        |
| --------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Views disagree or surface marks migrate             | Correct a single reference or rebuild a small region; don't reroll all stages.                                     |
| Fused handle, missing backside or no grip clearance | Model the part manually or reject the donor. Remesh doesn't invent geometry.                                       |
| Highlights/shadows stay when the light moves        | Remove baked lighting and repair material maps; compare under reversed light.                                      |
| Props look cohesive in a sheet, scattered in play   | Compare true scale, material response and texture detail beside existing game art before altering the prompt.      |
| Repeat cleanup costs more than a library asset      | Switch source or narrow generation to the asset class it handles well. Don't count rejected outputs as production. |

Use the [asset workflow](../../docs/asset-workflow.md) to distinguish permitted private evaluation, packaged game distribution, individually downloadable assets, editable-source access and AI inputs. A provisional source can be useful without becoming a release dependency. If the contemplated use isn't allowed, select another candidate rather than stretching permission or delaying ordinary scene assembly.
