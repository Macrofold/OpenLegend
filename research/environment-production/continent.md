# Build a continent by repeating the work that survives a revision

**Choose the terrain relationships and the journeys by hand. Generate candidate detail from their causes.** A low-fantasy world needs ordinary places that fit together economically and physically, plus occasional places worth remembering. The useful scaling unit is a watershed with a settlement, a route to a neighbor and a tested way to change both.

## What five teams actually did

These are precedents for authoring and automation. They do not establish that generative AI made those games’ environments.

| Production and first-hand evidence | Documented practice | What to try in Open Legend |
| --- | --- | --- |
| [Pax Dei world FAQ](https://playpaxdei.com/en-us/faq/world) · [Eetu Martola’s technical talk](https://www.youtube.com/watch?v=Vlyt8lDx-Zk) · [Artem Feodoroff’s rock modules](https://artemf.artstation.com/projects/K30emx) | Mainframe feeds a rough elevation sculpt, marked-up map and tables into Houdini. Geology and water precede human modifications, then vegetation. It also derives resource, navigation and map information. Feodoroff assembled scanned surfaces into shapes, merged and sculpted them and used tileable materials. | Edit map inputs to move a district. Rebuild only affected outputs. Make the quarry, retaining walls and local foundations share a rock family. |
| [Crimson Desert, Pearl Abyss](https://www.pearlabyss.com/ko-kr/Board/Detail?_boardNo=15224) · [BlackSpace Engine session](https://bizcommunity.gamescom.global/event/gamescom-biz-2026/planning/UGxhbm5pbmdfNDUwMDg0NA%3D%3D) | Rules handle repetitive terrain and plant work. Developers manage key landmarks, quests and events, tune density for movement and let players reach distant towers and villages. | Start with a distant silhouette. Trace a viable route there and design the arrival and reverse view. Give each type of landscape a hand-finished example before expanding it. |
| [Kingdom Come: Deliverance II, Ondřej Bittner](https://news.xbox.com/en-us/2025/02/04/building-an-authentic-bohemia-in-kingdom-come-deliverance-2/) · [Trosky by Matěj Bejček](https://matejbejcek.artstation.com/projects/rlDova) | Warhorse combined geography, later military maps, local expertise and historical views. A lost tower’s silhouette came from woodcuts, missing details from analogous towers. At Trosky, basalt, slopes, bailey, buildings and NPC access were developed together. | Give each source a defined job. Build the fort out of the ridge and its access road. Distinguish coppiced, grazed and wild woodland. |
| [Assassin’s Creed Origins, Jean Guesdon](https://blog.playstation.com/archive/2017/06/22/how-ubisoft-montreal-has-turned-egyptian-cartographer-for-assassins-creed-origins/) · [World validation at GDC](https://www.gdcvault.com/play/1025054/-Assassin-s-Creed-Origins) | The team represented population centers with boxes and traveled between them at horse speed to tune spacing while keeping geographic relationships. Daily validation covered authored and generated content. | Time a rough journey before filling land. Repeat checks on a hand-placed village after roads or surrounding terrain change. |
| [Far Cry 5, technical artist Étienne Carrier](https://blog.playstation.com/2018/03/22/the-procedural-world-generation-of-far-cry-5/) | Connected water, rock and biome tools used field observations, exposure, moisture, species competition and a wind field. Habitat also informed placement of harvestable plants. | Derive several visual cues from one environmental cause. Let the authoritative world decide whether a particular plant can be gathered. |

## Make the smallest useful set of inputs

Prepare these together for one valley. They describe the information an artist needs and leave engine storage open.

| Working input | Minimum useful information | Who changes it |
| --- | --- | --- |
| Region map | Coast, divide, basin outlet, dominant wind, bedrock, settlement relationships and features to preserve | World designer with terrain artist |
| Terrain grid and profiles | Metric transform, height, water levels, bank sections, slopes, rock faces, voids and previous revision | Terrain tools under review |
| Lines and polygons | Roads by mode, built frontage, bridges, paths, fields, foundations, no-build areas, sightlines and manual overrides | Level designer or approved agent edits |
| Habitat and construction tables | Regional species, moisture and light preferences, age mix, local stone, timber, roof treatments and permitted combinations | Environment artist |
| Asset catalog | Exact approved revision, dimensions, footprint, snap surfaces, role, permitted variation, material family, distance variants, wind, collision and reuse rights | Asset owner |
| Comparison route | Fixed cameras, path, interaction, time, weather, visual targets, baseline measurements and proposed edit | Reviewer |

Hand the agent the smallest relevant subset. Use a plan view for adjacency, a vertical profile for traversability and ground-level views for composition. A photo cannot answer all three questions.

## Size the map by journeys

How often should neighbors in two villages see each other? Can someone cross a kingdom in an evening? Would an expedition into a different climate span several sessions or weeks in the world? For a [new geography](../../docs/maintainers/needs-design.md#nd01--assemble-a-new-world-from-a-creators-premise), sketch those trips before choosing an area. Separate player minutes from world days. Allow time for the destination, a loaded return or a good place to stop and [resume later](../../docs/maintainers/needs-design.md#nd28--optional-session-endings-play-rhythms-and-returning-experience). Time the route both ways. A stretch worth lingering in can still be a chore on the tenth supply run.

## Author in dependency order

1. **Decide what travel means.** Locate seas, two or three great watersheds and a backbone of passes, ports and crossings on a coarse map. Give each proposed region a distinct way to move and make a living. Try an easy road that takes longer versus a high route with fewer stops. Rough in a market, a remote outpost and a destination visible across water. Traverse the actual surfaces at intended speeds. If the trip is tedious, change the distances before producing assets. At an illustrative 1.5 m/s, a 3 km walk takes roughly 33 minutes before interruptions.
2. **Form terrain and water together.** Follow the [terrain procedure](terrain.md). Give the valley a profile from ridge to river. Put exposed rock under the escarpment, loose debris below it and flatter deposits at a tributary mouth. Look for a short span with sound banks and a landing downstream. A wider crossing may win if the shortest approach bogs down carts. Ground-level cameras should read the valley direction even in dull light.
3. **Reserve important places before filling.** Draw a volume for the crossing, market, future building ground, long view and any protected landmark. Separate a visual preference from a route or legal building restriction. Preserve voids as first-class inputs. A view through two trunks can be as deliberate as the trunks themselves.
4. **Connect sites with plausible routes.** Supply points to [SideFX Road Networks](https://www.sidefx.com/contentlibrary/road-networks/). Use Terrain Analysis for slope costs and avoidance, Settlement Connections for candidate pairs and Pathfinding Global to trace routes. Charge for steepness, wet ground, earthworks and detours. Exclude open water except at chosen crossing links. Give carts, livestock and walkers different constraints. Fit the route, then inspect grades, turns, drainage, embankments and its connection to both bridge ends. Recompute affected water paths.
5. **Build outward from a livelihood.** The mill town below shows the sequence. Use [City Sample’s early footprints and shape grammars](city-sample.md) to fit modules along fronts. Keep the market, churchyard, animal pens and household access clear. [Project Pegasus](https://www.sidefx.com/tutorials/project-pegasus-architecture/) shows how to slice architectural masses and place modules against their faces. Make important interiors agree with the exterior.
6. **Generate ecology and surfaces from the corrected land.** Derive wetness, height above water, exposure, soil, shelter and land use. A wet hollow, grazed meadow and cut wood can share rainfall and differ radically. Use linked rules for ground color, understory, canopy gaps and debris. Seed local choices by stable region and feature identity, preserve authored exceptions and retain the generator and source versions.
7. **Finish the walk.** Revisit the skyline and the bends where a destination appears, vanishes and returns. Hand-place a small number of decisive forms, including the framing bough, leaning gate or collapsed pier. Refine transitions at feet, hands, thresholds and water edges. Move one building or path and determine which rules were cheap to revise.

### A worked settlement with a reason to exist

A stream drops to a larger river just above the ferry. Reserve the viable mill site and trace an upstream diversion, gently falling supply channel, pond, mill and lower return channel. Verify the drop and a route for overflow. Place the granary on dry ground with cart access, the market on the approach and the inn where a delayed crossing creates demand. Follow the grain uphill to the strip fields, then the wood supply to coppice and a charcoal clearing. Give the loaded cart a way back.

Add an older causeway abandoned when the main channel shifted. The old approach now ends in meadow, one pier survives in a gravel bar and the new landing uses stone from it. Reuse the same masonry in three states. [South Witham’s documented waterworks](https://historicengland.org.uk/listing/the-list/list-entry/1007688/) and [Willoughby’s surviving earthworks](https://historicengland.org.uk/listing/the-list/list-entry/1013884) are useful layout references. These relationships can be visible without a live medieval economy or simulated river migration.

**What changes if someone bridges the river?** A short span could draw merchants onto a toll road and away from the ferry inn. Some might still take the old road to hear news. An upstream bridge could threaten the toll keeper’s income. Players might finance the rival span, negotiate passage, defend or sabotage the works, or live far from both roads. These are story possibilities. First [move the approach](../../docs/research/procedural-generation/README.md#one-crossing-two-reasons-to-stay) and see who still wants to stop. Check whether the inn actually loses customers and who, if anyone, carries a rumor onward.

## Build reusable families

### Rock faces and ruins

Sketch the cliff profile and direction of bedding first. Fit a few large masses, then caps, narrow fractures, detached blocks and a fan of smaller debris. Preserve the same geological orientation across adjacent pieces. Displacement and fine textures come last. [Project Elderwood](https://www.sidefx.com/contentlibrary/project-elderwood/) includes Unreal project files. Its [cliff lesson](https://www.sidefx.com/tutorials/project-elderwood-cliffs/) uses Cluster, Inflate and compiled blocks for modules with later displacement. Its [Ruinify lesson](https://www.sidefx.com/tutorials/project-elderwood-ruinify/) starts from simple volumes, fractures them, moves between polygons and volumetric grids, adds sediment and prepares materials. Protect doorways and support faces before fracturing. Place the missing mass where gravity and later scavenging suggest.

### Trees and plants

Start with a recognizable species grown in three conditions. Give the open-grown tree a wide crown and low limbs, its forest counterpart a taller clear stem, and the exposed ridge form an asymmetric crown. Build younger and damaged silhouettes deliberately. Uniform scaling cannot make a sapling. Match bark size, branch taper, leaf size, underside light response and attachment. Test wind at trunk, bough and leaf scales. Anchor roots and avoid entire trunks rocking at the ground.

For an optional UE 5.9 study, enable the [Procedural Vegetation Editor](https://dev.epicgames.com/documentation/unreal-engine/procedural-vegetation-editor-in-unreal-engine?application_version=5.9) in an isolated project. Create a Procedural Vegetation Graph under Foliage. Inspect a growth example, adjust branching and light response, distribute leaf meshes through a foliage palette, then export variants. Place exported assets. [Nanite Foliage](https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-foliage) combines reusable assemblies, distant volume representation and skeletal animation. Epic labels these workflows experimental. Compare against simpler approved instanced trees on actual target devices before adopting them.

For the population, study [SideFX’s Biome Demo](https://www.sidefx.com/contentlibrary/biome-demo/). Give terrain-adjusted temperature, precipitation and soil to species rules. Place dominant trees first, then younger competitors, understory, clumped herbs, individual accents and litter. Vary spacing with conditions. Put young trees in a breach in the canopy, moss on shaded stable stone, exposed root mats on the eroding bank and larger driftwood at recent high water. Avoid decorating every patch.

**Small Unreal exercise.** In [Electric Dreams](https://dev.epicgames.com/documentation/unreal-engine/procedural-content-generation-in-electric-dreams), inspect `/Game/PCG/Graphs/Forest/DiscardPointsInBumpyAreas`. The Flat Area Detector probes four locations around each candidate. Adapt the spread to the object footprint. Reject large differences from the local supporting plane or divergent normals. A flat stone can sit on a tilted slab but should not float off a convex bank. Use a stronger support check for anything a person can stand on.

> On a duplicate graph, use the public ground, path footprint, waterline, sight corridor and approved meshes supplied here. Make candidate groups for dry crest, sheltered slope and scoured bank. Show each group before scattering. Count exclusions by reason. Flag any case where a footprint crosses the path although its center is outside. Move the test path, regenerate and return the changed area with before and after views. Leave interactive objects untouched.

## Try the same kit in a second valley

Use the mill town’s gate, roof bays, retaining wall, sheds, road surface and two tree families again. Keep enough similarity for a traveler to recognize the culture. Change the **relationship between the river, work and homes**.

| What stays or moves | A crossing town | A town above a gorge |
| --- | --- | --- |
| Gate and occupied yard | People pass the yard on their way to market. A house facing it makes a good shop. | The trade road passes above the houses. The same gate at the top of the stair becomes a place to meet carriers. |
| Landing and store | A short level carry connects boats and carts. The raised granary keeps grain off the floodplain. | A narrow stair separates landing and store. A lower shed lets crews put loads down before the climb. |
| Old approach | A redundant causeway records a change in the river. | Empty sockets below the road suggest an earlier platform. Decide what the author actually knows happened there. |
| View back | The traveler navigates by the roof beyond a gap in the trees. | The same roof disappears below the edge. A split boulder marks the stair down. |

Start with a person on foot and a visible destination. Try describing the route to another traveler. Could someone who liked the first place find a different life here? If both layouts still invite exactly the same choices, change access or use before buying a new kit. If the distinction depends entirely on a proposed freight system, test the difference in where people meet and build first.

## Scale the method without losing the world

**Keep distinct records.** Offline tools produce proposals. Accepted ground, openings, supports, resources, interactable objects and changes have to agree with the [playable world](../../docs/features/unreal-player/landscapes-and-building.md). Public visual detail can follow those facts. Keep editable inputs, accepted placements and subsequent player changes separate. A regenerated region needs a comparison and conflict resolution for affected persistent objects. A seed alone cannot preserve an edited world across tool and recipe changes.

**Bound the work.** Give each feature one owner across a border, sample enough context on both sides, and agree on joining profiles before splitting work. Run a local changed-area comparison. Moving the ferry approach should affect access, verges and appropriate dressing. A changed watershed can legitimately invalidate a whole downstream valley. Expand the work area based on those dependencies. Record every unexpected distant change.

**Test what streams.** [World Partition](https://dev.epicgames.com/documentation/unreal-engine/world-partition-in-unreal-engine) streams regions. [HLOD](https://dev.epicgames.com/documentation/unreal-engine/world-partition-hierarchical-level-of-detail-in-unreal-engine) represents distant groups with simpler proxies. [PCG generation modes](https://dev.epicgames.com/documentation/unreal-engine/using-pcg-generation-modes-in-unreal-engine) divide generation work. Evaluate them separately. Try an overlook, rapid crossing, turn-back and return after editing. Look for temporarily missing support, double scenery, a vanished path, stale roof silhouettes, shadow jumps and texture delays. Never bake private changes into shared proxies or clear public vegetation around concealed activity.

**Extrapolate from observed work.** Separate one-time kit and tool cost, ordinary area cost, cost per distinct settlement or landmark, and review after edits. Estimate person-hours as `setup + Σ(area × hours per ordinary km²) + Σ(site count × extra hours per site) + integration and revision hours`. Price forests, farms and streets separately. Include rejected work. Measure a second region that reuses the kit, then a contrasting one that needs new geology or building traditions. Use those measured ranges before assigning an area or delivery date to an entire continent.

**When does automation pay?** For a repeatable job divide the extra setup hours by the hours saved per accepted use, including review and repairs in both approaches. As an illustration, 24 hours to build a placement rule, 90 minutes by hand and 30 minutes with the rule break even at 24 uses. Add 45 minutes of repair per use and break-even moves to 96 uses. Add 60 instead and no amount of reuse repays setup. Compare like quality and count only places where the same rule works. Woodland placement might repay the investment across many valleys. For three royal palaces, reuse the masonry tools and give each palace its own plan.
