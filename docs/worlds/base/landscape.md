# Starting wilderness

Main preserves the earlier northwest wilderness around the camp and lookout within a [larger opening](#selected-first-playable-layout). Matching soil and an uneven forest margin soften the boundary. The native map remains finite. Walking beyond supported ground is refused. Existing saved worlds keep their recorded placements.

## Authored physical presets

[Spatial definitions](../../../packages/domain/src/worlds/base/spatial-definitions.ts) own the bundled terrain and starting body dimensions. Grass and sand support walking. The ford allows wading. Deep water blocks travel on foot. Ordinary rock rises two metres above its support. [South Ridge beds](../../../packages/domain/src/worlds/base/ridge.ts) range from 0.62 to 5.34 metres. All rock cells block movement and sight, transmit sound at a factor of 0.15 and support travel on top. The client reads the same terrain definitions for its existing artwork families and overview colors.

People, hares, deer, birds and objects receive their initial physical profiles from that source. Their saved shapes remain authoritative afterward. The bundled inactive posture keeps the current radius, caps height at 0.3 metres and uses 0.15-metre eye, ear and interaction anchors. These choices are this world's presets, not engine biology. [The spatial contract](../../spatial-world.md#authored-terrain-and-bodies) owns replacement, validation and cache dependencies.

## Places and inhabitants

The original camp, ford, lookout, supplies and bird flight corridor retain their working space. Beyond them are connected low rises, a bending river, more rock formations, scattered berry/wood/stone/fiber patches, and more hares and deer. Wolves and bears start farther east and south. They retain wandering, [threat responses](animal-responses.md), injury, harvest and decay. Their physical clearance reuses the quadruped profile. The [opening layout](first-playable-layout.md) selects the animals present, including the lookout bird only in the diagnostic camp. The [ecology profiles](../../../packages/domain/src/worlds/base/config/first-playable/ecology.yaml) govern foraging and hunting separately from scenery. Anatomy and harvest quantities belong to `bodies.ts`.

Broadleaf, birch and conifer silhouettes vary in height and width. Sparse trees and shrubs appear inland, with denser irregular woodland toward and beyond the perimeter. The woodland leaves about three in ten of its grid points empty, so it has room between trees rather than reading as one mass. This static artwork is decorative: trees do not add collision, sight barriers, harvestable wood or new actions. Resources and rock formations remain separate native objects/geometry. Future interactive trees need that physical/action owner rather than deriving mechanics from pixels.

**Selected change, not implemented.** The [destructible environment](../../features/destructible-environment/README.md) makes every tree inside the playable land a real one that can be cut. Young trees and larger are solid. Cut trees can grow back. The [resource profile](natural-resources.md) gives their sizes and amounts. Everything on this page about decorative trees describes today's game and applies until that work is delivered. Trees beyond the playable edge stay scenery.

## Composition and presentation

`landscape.ts` owns seeded placement, density, material patches and wildlife; `spatial.ts` owns the connected supported rises. Placement noise does not consume the world's shared action randomness. Rock speckling leaves clearance around authored animals and supplies. Playable hills use the exact supported heights and rocks rise from that ground. The solid beds determine footing and collision independently of fitted rock faces.

Static scenery travels as public saved artwork records with stable identities, trusted appearance keys, seeds, positions and sizes. It cannot disclose actors or private contents. The retained browser studies resolve keys through their finite generators. The Unreal player resolves the selected release through [cooked scenery bindings](../../../apps/unreal/README.md#main-outdoor-art). Neither route executes supplied code. Ground detail shares instanced draws and tree artwork/materials are shared by inputs. Existing scene and shadow owners release their resources when rebuilding or disposing the view. See [the reusable spatial contract](../../spatial-world.md#static-scenery) and [presentation](../../world-presentation.md#static-landscape).

## Selected first-playable layout

The [new layout](first-playable-layout.md) selects 128×112m supported Main terrain while preserving the existing northwest landmarks/geometry and useful scenario content, relocating the complete Watchpost and outer predators, and adding finite natural sources and three physically justified camp suggestions. [FPW02](../../maintainers/first-playable-world.md#fpw02--construct-the-complete-main-content-union) owns implementation and actual native validation. The older 62 × 54 m area occupies the northwest of the ordinary Main opening. Saved worlds keep their recorded placements.

On fresh Main creation, the seeded scenery pass reserves the approaches to actors' work areas, accessible supplies, exposed openings, camps and flight corridors. Trees frame the ford, lookout and Watchpost. Grass, stone and ferns follow the slope, bank, canopy and local clusters. Scattered saplings break up the edges of the woods. New openings fill gaps across the meadow in seeded patches and put more ferns in the shade. Tall grass clumps cast shadows. The Unreal client tilts grass to the local slope and fills in shorter blades within the same patch. These extra blades have no saved identity or collision. The [outdoor recipe](../../../packages/domain/src/worlds/base/outdoor-art.json) identifies the river and the plants and stones on its banks. Water flows visually through the connected ford. The separate shallow pool stays sheltered. The walkable tiles and supporting heights stay the same. These placements depend on authored geography and exposed starter objects. They never read a player's position or consume action randomness. The [source list and references](../../../art-direction/studies/2026-12-17-main-outdoors/README.md) identify the assets and intended views.

The three suggested building plots reserve the full width of a rotated tree crown. The west landing also leaves room for the shoulder camera. The off-map canopy and distant hills are decoration. They add no dry ground, river crossing, resource or route beyond the existing playable boundary.

Decorative foliage adds no navigation, movement, resource or cover rules. The original woodland's visible wood can still shorten the Unreal camera and intercept its cursor. New accents have no query triangles. The renderer excludes dressing and its canopy paint where the current public structures occupy the ground, so a committed addition or removal takes effect again on rejoin.

For the selected pace, wading and knowledge of changing terrain, see [ground travel and map sharing](navigation.md#ground-travel-and-map-sharing).

## Regional development sample

**Development sample sizes for faster iteration.** Keep [ordinary Main](../../../packages/domain/src/worlds/base/config/first-playable/opening.yaml) as the playable control, seed 73. Compare nominal area by grid size at one-metre spacing. Main’s 128 × 112 grid (14,336 cells) has [ground bounds](../../../packages/domain/src/worlds/base/spatial.ts) of x = 0–127 m and z = 0–111 m. Its northwest 62 × 54 cells include the original hearth and ford. Neither size sets an engine limit.

**South Ridge, 3× area.** [Select `--ridge`](../../../apps/unreal/README.md#optional-local-mac-smoke-check) for a fresh 224 × 192 Main (43,008 cells). [Ridge generation](../../../packages/domain/src/worlds/base/ridge.ts) replaces the east and south backdrop with supported land and a river reach. The original tiles, supports and in-bounds planting stay in place. The path climbs from (128, 54) to the pass at (166, 56), descends into the [surveyed hollow](../../../art-direction/studies/2026-12-17-main-outdoors/south-ridge.md#survey-patch) and climbs again before the southern lane. The return follows the two real shallows near z = 153 and 178 and meets the old edge at (33, 111). The extended map keeps markers and observation bounds without stretching the original parchment. Only solid rock and terrain affect travel here. Trees, fallen fragments and distant hills are scenery today. [Reachable trees and larger stones](natural-resources.md) are selected to become solid.

Follow the [woodland references and route](../../../art-direction/studies/2026-12-17-main-outdoors/south-ridge.md). Place groups along sheltered contours with open pasture between them. Choose families by bank, slope and light, leave young growth at the margins and let overlapping crowns shape the ground cover. Spill loose stone from an exposed face downhill onto clear ground, grading from large blocks to chips. Keep the worn line open.

**10× area experiment, pending implementation.** Extend Main east and south to roughly 405 × 354 cells. Keep the existing metre scale, pace, clock, starting cast, supplies, discoveries, Watchpost, three camp reservations and actual routes. Preserve existing coordinates, supports and access. Replace overlapping backdrop with real ground and cross the former boundary both ways. Use the normal game entry and initializer with an explicit development selection. Do not replace ordinary Main or regenerate an inhabited save.

| Place                     | What the walk should establish                                                                                                 |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| Hearth and ford           | Compare views and movement to the west landing at x = 0 and back. Keep the pool, worn path, gravel shallows and deep channel.  |
| Old woodland              | Broken canopy, clearings and a working path through substantial trunks, with actual timber sources and animal habitat.         |
| Rocky uplands             | Exposed bedding, fallen stone, a pass and a reachable ruin or lookout visible from below.                                      |
| River valley and wetlands | Follow the river inland. Reach the same destination via a second ford or a longer dry route over a fixed, supported bridge.    |
| Cultivated outskirts      | Trace a field boundary, lane and working yard to inhabited buildings. Compare a sociable site on the road with a secluded one. |

Ten times the area means roughly 3.16 times the distance across comparable terrain. Ten times **each side** would be 1,280 × 1,120 cells, **100× area**. That is a separate sizing example. The [regional trial](../../projects/procedural-landscapes-tech-design.md#qualification) measures travel, content density and cost before selecting larger workloads.

## Maintained records

- Implementation: [BW24](../../maintainers/base-world.md#bw24--fuller-starting-wilderness) · [Travel and map sharing](../../maintainers/spatial-world.md#sw05--ground-navigation-and-scoped-route-discovery).
- Limits and tuning: [BW13](../../limits/base-world.md#bw13--starting-wilderness); shared artwork bounds: [SP07](../../limits/spatial.md#sp07--public-static-scenery).
- Evidence: [native, persistence and browser checks](../../verification/wilderness-expansion.md).
