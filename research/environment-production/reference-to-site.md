# Old Hollinside and the path from a photograph to a playable site

**Use a whole scene to settle composition. Use individual parts to settle construction.** A useful test is whether someone can move the gate, see the other side, change the sun and come back through it. Each of those operations exposes a different kind of missing information.

## What Seb Vomvas did

[Process images and first-person account](https://sebvomvas.com/projects/BkZna6) · [Finished stills](https://sebvomvas.com/projects/qJxEeN?album_id=15222697) · [Moving camera](https://www.youtube.com/watch?v=j8w5kj5uGwY)

1. He encountered a ruined fortified manor in northeast England on a hike. He wanted to reproduce a particular photograph in UE5. He collected further references, learned how halls with an upper principal floor were built and retained real proportions.
2. He planned reusable pieces while blocking out the building in Blender. He combined simple forms displaced with Megascans surface detail and individual broken sections made from photographs in Meshy. Limited photography motivated the latter choice.
3. He varied the stonework to match the site. Decals localized color and evidence of past use, including a reddish trace at a former hearth. Much of the remaining dressing, including vegetation and a bench, came from Megascans on Fab.

This is a useful illustrated **production breakdown**. The posts do not supply a complete project, source photo set, Meshy model version or prompts, repair time, asset budgets, collision setup or a playable benchmark. The procedure below is our reconstruction of a workable method. Do not attribute its settings to Vomvas.

An independent check changes how one would model the place. [Historic England](https://historicengland.org.uk/listing/the-list/list-entry/1025137?section=comments-and-photos) describes a possible 13th-century origin, large corner stones, sandstone rubble, carefully laid courses below, a recessed window and surviving internal features. A modular kit can encode a strong corner, a rough field of stone between corners and a distinct opening. Random stone variation alone misses the construction logic.

## Choose an input that actually answers the question

| Available input | First operation | Reasonable output and limit |
| --- | --- | --- |
| One evocative still | Match its camera, mark the skyline and draw the visible masses. | Composition and proportions along visible planes. Depth, physical size and unseen rooms remain hypotheses. |
| Plan, elevation, historical view, known length | Register them in one coordinate system. Note dates and incompatible renovations. | Structural constraints. Give a surveyed plan precedence over a perspective painting for wall positions. |
| Several sparse views of one object | Crop the same isolated piece from each view. Try one model with a single view and one with multiple views. | Plausible fragments. Verify backs, thickness and scale independently. |
| Overlapping photos of a stable place | Reconstruct cameras and surfaces with photogrammetry. Establish scale. | A measured reference where coverage is good. Water, moving leaves and hidden faces can fail. |
| Walkthrough or posed views | Try a scene reconstruction and inspect a path outside the captured views. | Fast spatial reference. Look for joined objects, view-dependent lighting and invented occluded detail. |
| Coarse terrain, house boxes or a bridge mockup | Render fixed cameras, depth and object masks. Ask an image model for alternate treatments inside masks. | Appearance studies constrained by a layout. Compare silhouettes against the source geometry before accepting changes. |
| Good existing graph and asset library | Give the editor agent selected examples, paths and editable inputs. | A reusable rule. Test by changing an input in the [City Sample exercise](city-sample.md). |

These references complement one another. A georeferenced height field fixes the horizon and drainage. A measured plan fixes the door. A close-up fixes stone size. A target image tells the artist which of these deserves attention.

## Build a first original site

Use a small toll house beside a crossing. The old bridge has lost an arch. Its surviving abutment now supports a timber stair to the ferry. This is an exercise in visual history. Whether a ferry or bridge actually works belongs to the world design.

### 1. Lock the evidence

Prepare a plan with a north arrow and units, one approach photo, one reverse view, close-ups with something of known size and a separate light reference. Label each input with source, rights, date, subject and purpose. Keep one view out of generation to test the result. If using a public photograph for study, check permission separately before uploading it to a service or extracting textures.

> From these numbered references, list fixed dimensions, visible relationships, plausible inferences and unknowns separately. Name the view behind each claim. Draw no conclusions about hidden rooms from the front image. Return a proposed kit, how often each part repeats, where it joins and the cheapest way to acquire it.

With straight architectural edges, [fSpy](https://fspy.io/tutorial/) can estimate the camera from two perpendicular sets of parallel lines. Correct obvious lens distortion, set a shared origin and use a known length for scale. For a wooded bank with few straight lines, start from the survey or a rough terrain model instead. Avoid changing the camera to conceal a modeling error.

### 2. Establish the space before generating detail

In Blender, use metres. Give the terrain, floor, bridge, landing, walls, openings, stairs and major canopy masses separate named objects. Set floor levels and wall thickness. Fit the approach view, check the plan and walk the reverse path with a person for scale. Export a measured test piece along with the blockout and confirm size, axes and pivot in Unreal. Save camera transforms, field of view and the plain shaded renders.

> Keep the camera, river edge, ridge silhouette, threshold, opening widths and bridge deck fixed. In the wall mask only, study two repairs to a flood-damaged stone hall. Try reused dressed blocks below a timber gallery, then a lighter boarded repair. Keep the original footing visible. Give both versions the same overcast light. Identify any change that would require new geometry.

Overlay each result on the blockout. Transfer selected ideas into a named object, material or placement rule. If a new stair appears only in the picture, either build and test it or drop it.

### 3. Acquire detail according to how it behaves

- **Repeated construction.** Make straight wall bays, inside and outside turns, plinth, lintel, jamb, sill, coping, stair and roof modules with compatible contact planes. Use trim strips for cut edges and tiling material for long faces. Use an explicit empty volume for each passage. Keep door leaf, hinge and swing space separate.
- **One-off damage.** Try the same broken parapet crop in [Meshy Multi-Image](https://docs.meshy.ai/en/api/multi-image-to-3d) and [Tripo Multi-View](https://www.tripo3d.ai/product-doc/studio/model-generation/multi-view-to-3d). Meshy takes one to four views of one object. Tripo takes two to four, starting with front and side. Keep the subject, pose, framing and exposure consistent. Remove neighboring walls from the crop. Compare untextured silhouettes first. A model-invented reverse view supplies an idea, never an independent measurement.
- **Accessible unique forms.** For a root plate, exposed riverbank or carved stone, move around it with overlapping photos at several heights and stable light. [RealityScan’s capture guidance](https://rshelp.capturingreality.com/en-US/tutorials/takingpictures.htm) recommends keeping successive viewpoint changes below 30 degrees. Align, mask distractions, inspect gaps, [set a distance between two control points](https://rshelp.capturingreality.com/en-US/tutorials/scaling.htm) and check a second length. Use a full-site scan as a locked reference under separately editable meshes. [CD Projekt Red’s Witcher 4 tech demo](https://www.realityscan.com/spotlights/how-cd-projekt-red-used-realityscan-to-create-the-witcher-4-unreal-engine-5-tech-demo) used AI masking and alignment for field scans of rocks, trees and forest floor.
- **Common detail.** Reuse approved rocks, leaves, timber and ground surfaces. Start with the [sourcing and rights notes](README.md#what-to-source). Spend original modeling time on the collapsed arch profile, the repair joint and the landing worn by people dragging boats.

**Try the same split on a [watermill](continent.md#a-worked-settlement-with-a-reason-to-exist).** Ask the agent to match the trees, footbridge and mossy retaining wall in a permitted photo to the approved kit. Repeat stone and timber bays along the plan, with the timber frame above the masonry. Build the wheel separately and check its clearance against the diversion channel and water levels in section. Keep unseen gearing hypothetical. Try generating only a missing form, such as a splintered spoke. Milling grain would need separate game rules.

### 4. Turn a candidate into something reusable

Inspect the back and underside in neutral light. Remove fused ground, floating islands and duplicate faces. Rebuild load-bearing or mating surfaces to fit the kit. Preserve silhouette under simplification, unwrap, rebake detail from the dense source where useful and recheck the seam at gameplay distance. Put the pivot on a meaningful joint. Retain separate simple collision where needed. Do a second placement against a different wall before investing in texture repair.

For physically based rendering (PBR), remove photographed lighting from base color, inspect roughness under grazing light, verify the normal map orientation and keep height physically scaled. Ordinary wood and stone are nonmetallic. Check a repeated patch for seams, conspicuous repeated stains and detail that shimmers at distance. Large-scale dampness can follow the bank, middle-scale joints the masonry and fine grain a shared detail map. Offset the repetition of color and grain without separating cracks from their normals. Reserve geometric relief for visible silhouettes, deep cavities and joints.

[Ubisoft La Forge](https://www.ubisoft.com/en-us/studio/laforge/news/1i3YOvQX2iArLlScBPqBZs/generative-base-material-an-opensource-prototype-for-pbr-material-estimation-debuting-at-siggraph-asia-2025) describes a prototype that conditions tile generation on inputs such as height or line art, estimates PBR channels with CHORD and upscales them. Ubisoft’s [published ComfyUI implementation](https://github.com/ubisoft/ComfyUI-Chord/blob/main/README.md) is research-only and copyleft. Treat it as a method to study. Exclude it from the production recipe absent appropriate rights.

For a practical trial, photograph a licensed or self-captured patch square on in diffuse light. Include a ruler in a separate framing shot. Rectify and crop to a recorded physical size. In [Substance 3D Sampler](https://www.adobe.com/learn/substance-3d-sampler/web/image-to-material) try Image to Material (AI Powered), which [already removes lighting](https://experienceleague.adobe.com/en/docs/substance-3d-sampler/using/filters/tools/delight-ai-powered), then [Make it Tile](https://experienceleague.adobe.com/en/docs/substance-3d-sampler/using/filters/tools/make-it-tile). Remove a distinctive mark if it repeats visibly. Export aligned maps, use color space appropriate to each channel and compare a three-by-three repeat at the measured scale. Treat inferred reflectance as a candidate. Rotate the light, compare dry and wet surfaces and check a close shot next to a trusted material.

### 5. Build evidence of use

Carry the former floor line around a corner. Put beam sockets along it, soot above the lost hearth, a rain streak below a failed gutter and fallen stone under the missing parapet. Leave the maintained landing clear. A worn step should meet an actual path. Check the same site at noon, in low lateral light and by firelight. Then move the gate and regenerate adjacent dressing. Keep the original camera for comparison.

## Would generating the whole scene first save time?

**Closest published agent walkthrough.** [Tripo’s Codex and Blender walkthrough](https://www.tripo3d.ai/tutorials/codex-tripo-studio-mcp) reports roughly two hours for a small scene from one image. Its summary says six objects while the detailed example describes eight, with generation taking less than half an hour. Do not derive a per-object rate. The agent found duplicated table settings fused into different models and needed a repair decision. Inspect each crop for shared objects before generation. [Tripo’s Agentic Canvas walkthrough](https://www.tripo3d.ai/tutorials/agentic-canvas-game-scene) shows a street scene assembled from parts and exported to UE5. The vendor’s roughly 20-minute example covers a different job from the Blender walkthrough. Neither reports the effort to qualify a playable district.

1. Pick a close composition such as the toll-house yard with several separated objects. Preserve a calibrated camera, ground plane and known wall length in a clean Blender study. Record fixed anchor positions in metres.
2. Where approved, connect [Tripo Studio MCP](https://www.tripo3d.ai/blog/tripo-studio-mcp) and a reviewed Blender integration to the same agent in an isolated workspace. MCP is the interface the agent uses to call the tools. Verify it can read the scene first. Studio jobs consume account credits. Set a spending cap and record job identifiers so waiting never resubmits a request.
3. Ask for the object list and proposed transforms first. Substitute matching approved assets. Generate only missing subjects after inspecting the split images. Import into a separate collection. Set scale against known dimensions, snap bases to support and solve positions against the original and reverse cameras. Save transforms and source references alongside the study.
4. With the web interface instead, create an Agentic Canvas, add a scene reference, request separation and inspect the nodes. Use AI 3D Lab for assembly and lighting. The demonstrated UE5 export includes a Python importer. Inspect code and dependencies separately before use. Keep that project isolated from Open Legend. Transferring approved meshes through the normal asset process remains an option.

> The plan controls position and size. The photo controls appearance. Leave the bank, door swing and steps locked. Identify the winch, split bollard, basket, worn trough and stacked timber. For each, return a matching library asset or a justified missing piece, estimated scale, support and uncertainty. After approval, reuse the matches and generate only approved gaps. Return separate named objects, an overhead view, the matched view and a reverse view. Show any unresolved overlap. Stop at the agreed budget.

**Precedent outside games.** [Promise’s television production](https://www.promise.ai/post/inside-harlan-coben-s-final-twist-using-hybrid-production-to-reconstruct-crime-scenes) turned archival images into World Labs splats. Artists reconstructed geometry, repaired missing areas and refined textures for a camera-tracked LED stage. That establishes a route to convincing views. The production used proprietary tools and controlled filming conditions.

| Route | What to do and what to check |
| --- | --- |
| Meshy or Tripo | [Meshy’s agent](https://www.meshy.ai/features/3d-agent) can help extract individual assets. [Scene Compose](https://docs.meshy.ai/en/webapp/guides/scene-video/scene-compose) retains its scene layout in the web app. Export models individually and retain transforms separately. [Tripo segmentation](https://www.tripo3d.ai/product-doc/studio/module-post-processing/segmentation) can break up a model. Check the new internal surfaces, scale and connections. [Echoes of the Past](https://developers.tripo3d.ai/en/showcase/echoes-of-the-past) is a UE5 market recreation from a hackathon, with little process or performance evidence. |
| World Labs Atlas | Start in [Viewfinder](https://docs.atlas.worldlabs.ai/how-to-use-atlas) for overlapping images or **Chisel** for a 3D blockout. These are separate paths. A completed Viewfinder splat cannot simply be reopened in Chisel. A Gaussian splat represents appearance with many colored spatial primitives. Inspect new views behind the parapet and under the arch. [Splats2Mesh](https://docs.atlas.worldlabs.ai/api-reference/splats2-mesh) can produce a textured GLB and optional box colliders. Inspect camera coverage, navigable openings and underside geometry before using it as a tracing guide. |
| Video to editable scene | [NVIDIA’s SceneAnything](https://research.nvidia.com/labs/rtr/project/sceneanything/) demonstrates labeled, separate objects in Blender from video, including buildings, boats and trees in a harbor. This is especially relevant to rebuilding a place from parts. Verify available access, rights and behavior on a new location before depending on a research demonstration. |

**Run a fair trial.** Give two builders the same references, measured anchors, kit and editable deliverable. One builds directly from the plan and photos. The other can add a generated scene as a guide. If solo, swap which approach goes first on a second comparable site. Score the withheld view, travel in both directions, the underside, relighting and a surprise edit to the landing. Include upload, generation, failed attempts, extraction, cleanup and rebuilding in the cost. Keep the intermediate stage only if it improves quality at equal cost or reduces total work at equal quality.

The cost distinction matters. [Begemann and Hutson’s single stylized tavern comparison](https://digitalcommons.lindenwood.edu/faculty-research-papers/813/) reports 238 minutes for the Hunyuan first pass, including 79 for generation and 159 for placement and adjustment in Blender. The manual comparison took about 716 minutes including experimentation and consulting tutorials. The same artist used the manual room as a reference. The reconstruction had 103 objects and 32,781,505 triangles versus 123 objects and 293,828 triangles by hand. That’s **about 112 times the triangle count**, with no corresponding frame-time measurement.

The [timing breakdown, pp. 5–6](https://ijhrsss.com/storage/articles/pdf/articles_20260630_095454.pdf#page=5) excludes substantial finishing work from the assisted time, including rebuilding topology and UVs, baking textures, collision, distance variants and engine validation. Clipping and texture damage during simplification matter when reusing pieces. Measure through the second accepted placement and a revision before claiming any production speedup.
