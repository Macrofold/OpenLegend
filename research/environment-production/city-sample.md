# City Sample as an editable worldbuilding lesson

**Start with the small city.** Duplicate Epic’s graph, ask an agent to convert half the subdistricts into woodland, then compare its work with Epic’s supplied answer. This tests whether the agent can change a rule and regenerate the result. A convincing screenshot could hide hundreds of individually placed meshes.

## What Epic actually built

The original UE5 city used Houdini. The **August 2026 UE 5.8 update** kept it and added two levels built inside Unreal with Claude’s assistance. Epic supplied meshes, assembled groups of props, style data, reusable graph fragments, examples and instructions. The artist can draw curves called splines to declare intent. A procedural content generation graph (PCG) turns those guides into geometry and placements. Unreal MCP gives a compatible agent access to inspect and change the editor. The saved graph works independently of the conversation. Epic publishes the result and example edits. The individual contributions of the artists and Claude are undocumented at the level of individual assets or nodes.

[Release and embedded talk](https://www.unrealengine.com/learning/city-sample-gets-a-major-update-with-pcg-and-unreal-mcp-workflows) · [Download on Fab](https://www.fab.com/listings/4898e707-7855-404b-af0e-a505ee690e68) · [From Words to Worlds](https://www.youtube.com/watch?v=lDf_y-YPELo) · [Epic’s illustrated graph guide](https://dev.epicgames.com/documentation/unreal-engine/city-sample-pcg-for-unreal-engine)

### The original Houdini city

Epic published detailed instructions for both sides of this earlier pipeline. Use them to study how an external generator passes data to an engine. The steps below are independent of the later PCG exercise.

1. In [the Houdini guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/city-sample-quick-start-for-generating-a-city-and-freeway-using-houdini), draw a closed boundary and the principal roads. Configure the street network and zones for different building heights. Draw the freeway separately. Feed the second output of City Layout into the first input of City Processor and the attributed freeway curve into the second. Process the network, connect the freeway, generate caches and export geometry and point cloud Alembics (PBC).
2. In [the Unreal guide](https://dev.epicgames.com/documentation/unreal-engine/city-sample-quick-start-for-generating-a-city-and-freeway-in-unreal-engine-5?lang=en-US), create the matching city folder with Geometry and PBC subfolders. Start a Houdini Engine session, import the data and prepare an open-world level. Assign the matching point clouds in `RuleProcessor_City` and run the rules. Repeat with the freeway processor. Traffic uses additional Zone Graph setup.
3. The PBC data tells the engine where and how to apply rules. It is generated layout data, distinct from a LiDAR scan. Epic recommends Houdini **18.5.532** and describes a Windows 10 workflow. Keep this older setup separate from the [Houdini 22 terrain study](terrain.md#use-ai-directly-on-the-terrain). The newer Unreal-native exercise below needs no Houdini export.

### How the 18 Unreal graphs fit together

Open `L_CitySamplePCG_demo`. In **Spline Guides**, inspect the island outline on a 3 × 3 km mesh terrain, the city boundary, arterial routes, highways and high-rise zones. The main tower and quarter-scale Central Park are deliberately located. Each reserves ground early and receives its visible treatment later. The following groups trace the numbered graphs in Epic’s guide. The medieval column is a proposed adaptation.

| Order | Epic’s input and output | Try at the crossing |
| --- | --- | --- |
| 1.1–1.3 | Terrain shaping, distant urban silhouette and precomputed mountain silhouettes | Valley surface, near ridge, distant watershed. Identify which peaks can actually be reached. |
| 2.1–2.2 | Tower and park footprints passed downstream as exclusions | Reserve the ferry approach and a walled precinct before subdivision. |
| 3.1.1–3.1.4 | Boundary and arteries divide districts into blocks. Roads solve intersections, fit modules, grade slopes and supply footprints. Highways have their own pass. Lots consume the remaining space. | Follow a contour road, spur to a ford and older footpath. Check the grade after fitting. Face plots onto access, leave working yards behind. |
| 3.2.1–3.2.3 | Ground modules, leftover plots and parking | Open market, drainage, common pasture and cart turning space. Keep some land unbuilt. |
| 3.3.1–3.3.2 | Building footprints become styled volumes, then rooftop assemblies | Place approved house bays, then appropriate roof finishes. Keep entries, chimneys and structure coherent. |
| 4.1–4.2 | Tower and park visuals, paths, lake, vegetation and museum | Fit a bridgehead tower and an orchard around the reserved spaces. |
| 5.1–5.2 | Shoreline facilities and outer forest with density and size tapering near water | Landing, towpath, wet woodland, gravel bars. Use local ecology to choose where a bank stays open. |

An early change may be expensive. Roads modify terrain, which can trigger everything sampling that terrain. Adjusting how leftover lots are filled affects a much smaller part of the result. Keep the data that explains *why* a site is empty when moving it to another tool.

## Reproduce a documented edit

1. Open a **disposable copy** matched to the installed sample version. Choose the PCG content. `Big_City_LVL` belongs to the legacy pipeline. Show plugin content in the Content Browser. Find `/CitySamplePCG/Examples/City`, `/PCGPrimitives/Examples` and `/PCGPrimitives/Primitives`. Search by the asset names below if folder layouts differ. Use `CitySample_generator_steps` to see dependencies, then `City_Circular_1km_2_arteries_slopes` to study uneven ground.
2. Open `City_Circular_1km_2_arteries`. Trace boundary → main routes → district subdivision → blocks → roads → lots. Record seed, inputs and a top-down view. Duplicate the graph and assign the copy to the existing PCG component in the disposable level. If using a second overlapping volume, clear the first component’s generated output and disable its generation. Two simultaneous results can look like a failed exclusion. Pause automatic PCG execution while editing. Use debug shapes for roads, lots and buildings where available. A full reset through **Tools → PCG Framework → Cleanup All PCG Components** is optional, clears generated results across the level and belongs only in the disposable copy. Regenerate in Outliner order.
3. **Connect one agent.** On [5.8](https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor?application_version=5.8), follow that version’s plugin instructions, restart and check **Editor Preferences → General → Model Context Protocol**. On [5.9](https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor?application_version=5.9), use Unreal Assistant with Codex or Claude Code, or connect an external client. Check **Edit → Plugins** for Unreal MCP, PCG, PCG Primitives, PCG Toolset and Editor Toolset. In 5.9 check **Editor Preferences → Agentic Workflows → Model Context Protocol** for the running endpoint. The 5.9 server normally starts automatically. `ModelContextProtocol.StartServer` starts it manually. For an external client, the editor console supports `ModelContextProtocol.GenerateClientConfig Codex` or `ModelContextProtocol.GenerateClientConfig ClaudeCode`. Preserve existing configuration. Verify the project, map and toolsets before any edit. Follow [Open Legend’s editor workflow](../../docs/production-workflows/unreal/editor.md) for session isolation and approved inputs.
4. Select the **duplicate** and its volume. Send the inspection prompt first. Review the intended connection and recipients before sending the edit prompt. Inspect the edited graph and confirm the result after regeneration. Compare with `City_Circular_1km_2_arteries_Half_Forest` in **Edits**. The description in each example records its intended change. Change the seed or arterial spline once. If the forest stays behind on top of new buildings, the edit failed.
5. Try changing an existing parameter before adding a new system. Epic gives examples of filtering building eras through style metadata, capping building heights, routing leftover lots into parking and swapping trees from an available library. A broader edit can require more than one rule. Removing car parks still leaves cars in the sidewalk grammar.

### Prompts to adapt

> Inspect the selected graph and its volume. Read Skill_PCGGraphGeneration. Find the closest example and identify where subdistricts become blocks. List the data carried on that connection, the recipients and the smallest change that can divert some subdistricts. Return the paths you inspected. Stop before editing.

> On the selected copy, reserve roughly half the subdistricts as woodland before dividing the rest into blocks. Preserve the main routes. Use the existing forest example and the approved tree set. Make the selection repeatable. Show the changed connections, count of woodland versus developed subdistricts, and overlaps with road footprints. Regenerate and show the overhead result and a road-level view.

> Inspect the first node where an unwanted tree survives. Use Data View on a few points around that junction. Show the relevant attributes before and after the exclusion. If inspection just switched on, run the graph again. Fix the earliest incorrect input and repeat the original check.

Epic recommends supplying existing graphs and an explicit selection. Add good local examples through **Project Settings → Plugins → PCG Toolset → Example Graph Directories**. Data View reads the last inspected run and has limits inside loops. Ask for a few rows and named attributes. Puget Systems documented a blank-level trial where the apparent PCG city consisted entirely of static placements.

[PCG agent workflow](https://dev.epicgames.com/documentation/unreal-engine/working-with-pcg-and-llms-using-unreal-mcp-in-unreal-engine) · [Epic’s prompt examples](https://dev.epicgames.com/documentation/unreal-engine/city-sample-pcg-and-mcp-server-interaction-in-unreal-engine) · [Independent blank-level trial](https://www.pugetsystems.com/blog/2026/07/09/unreal-engine-mcp-hands-on-testing-ai-inside-the-editor/)

## Build a medieval grammar once

A shape grammar is a set of rules for fitting pieces along a line. Epic’s buildings read a purpose-built style library through `LoadCitySampleData`. Medieval forms need their own modules, joints, dimensions and permitted arrangements. Start smaller than a town.

**Worked exercise, a boundary wall.** Select a straight wall, corner and gate with known pivots and widths. Read `Skill_PCGShapeGrammarDefinition`. Inspect `/CitySamplePCG/PCG/DataAssets/Roads` for a working pattern. Create a `BP_ShapeGrammarRule` with a straight section named `A`, its actual width and forward axis. Use `A*` to repeat it. In a `BP_ShapeGrammarDefinition` create a slot referencing that rule, give the slot symbol `C` a size in centimetres and enable scaling. Use `C` as the main grammar. Follow Epic’s horizontal orientation example, enable grammar and choose the spline placement mode. Pass a spline and definition to `Assign_ShapeGrammarDefinition`. Set its `Size` to the desired cross-section width. This is distinct from the length of a wall bay along the run. Inspect its spawn points and footprint. Reserve corners and cut the gate opening out of the input runs first. Resolve a short remainder with a suitable end piece or an adjusted joint. Check both ends on sloping ground, then feed the footprint to planting exclusions. Widen the gate and verify that the entire opening stays clear.

## What the demo leaves to solve

- **Streaming.** The PCG demo uses World Partition with streaming initially off and generated results unpartitioned. In a copy, enable partitioning on the participating graphs, turn on the building collision option, generate with the required actors loaded, enable world streaming and load the desired regions. The example grid starts at 128 m, with individual actors for buildings. Rebuilding can require all source actors loaded. Test a boundary from both sides. The demo omits the original traffic and pedestrian systems.
- **Vegetation.** The release advertises five Megaplants species. Epic’s level guide identifies black alder as the default and describes graph and project Nanite Foliage switches for Megaplants. Inspect the actual meshes used by your graph.
- **Open Legend.** Use the pattern of early reservations, generated candidates and local revisions. The project’s [landscape contract](../../docs/features/unreal-player/landscapes-and-building.md) governs which routes and structures exist. An imported sample level cannot establish those facts or prove continent-scale performance.
