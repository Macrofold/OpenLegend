# Models of destruction in other games

Scope: what breaks, how support works, what lasts and how clients agree, for designing destructible trees, rocks, buildings and limited digging. Researched December 25, 2026.

Labels: **Documented** means a developer or official source. **Player evidence** means tests or opinion from players or press. **Interpretation** is ours. Valheim appears only for one terrain-performance fact.

## Comparison

| Game | What breaks | Support | How long it lasts | Debris | How players read it |
| --- | --- | --- | --- | --- | --- |
| Teardown | Small voxels in separate objects | Separated parts become new moving objects; no stress model documented in the sources read | Session or quicksave | Real objects, corrected from the host | Not researched |
| Red Faction: Guerrilla | Pre-made pieces of buildings, not terrain | Calculated stress; the building lurches and tilts first | Match in multiplayer; campaign rule not found | Moving pieces; salvage as currency | Movement, sound and taught examples |
| The Finals | Pre-cut building pieces and props; ground excluded | Falling structures can damage others since Season 8; calculation not found | Match | Mixed; split not documented | One consistent rule: everything above ground |
| Battlefield 6 | Authored parts | Buildings wear down to an exposed core | Match | Rubble stays as cover; small debris spawning is prioritized and culled | Surface damage plus matching sound |
| Astroneer | Smooth terrain | None found | Saved world | Not researched | Not researched |
| Hytale, early access | Blocks | Cutting the lowest trunk block fells the tree; general support not verified | Saved world | Not researched | Blocks |

The rest of this page gives sources for the table.

## What each game teaches

### Teardown: send the cause, not the wreckage

**Documented, March 2026.** Teardown's founder published a [multiplayer account](https://blog.voxagon.se/2026/03/13/teardown-multiplayer.html). A 2021 experiment sent changed voxel data and choked the connection when large objects broke. The released design instead sends ordered commands such as cutting a hole at a position, changing which object owns a shape or reconnecting a joint. Every machine applies them identically. Moving objects use a separate, loss-tolerant stream of about one megabit per second per client, with visible objects first. Busy scenes can visibly snap when corrected.

Late joiners receive the recorded commands and replay them. The buffer has a limit, and joining is disabled when it fills because replay would take too long. A full scene save was often 30-50 MB or more.

**Interpretation:** Record committed breaks as small ordered facts. A permanent world cannot rely on replaying its whole history, so each area also needs a compact current state.

### Red Faction: Guerrilla: support creates belief and tension

**Developer talk, reported by an attendee.** [Notes from Luke Schneider's GDC 2009 session](https://www.gamedeveloper.com/design/gdc-2009---day-5-4---those-who-seek-destruction-find-luke) contain unusually direct lessons:

- Without calculated stress, players liked the destruction but did not find it realistic. Large buildings on few supports had to fall.
- Partly damaged structures lurched and leaned before collapse.
- Large destruction used a different calculation from small destruction to protect performance.
- Flying debris could kill enemies but not the player.
- The team spent much time stopping excess sound and camera shake.
- Enemy destruction was limited because players could trick enemies into it.
- Everything in multiplayer was flattened within 10 minutes, so rounds lasted 10 minutes.
- Some testers never tried breaking anything until the game taught them to.

**Documented.** A developer told [CBS](https://www.cbsnews.com/news/red-faction-guerrilla-q-a) that artists had to act as structural engineers because unsound buildings crumbled when placed. Weakened bridges could fail when driven over. The art director later said that [pieces stay hidden until needed](https://gamedeveloper.com/design/the-destructible-world-building-i-red-faction-armageddon-i-), that size varies by material, and that very small pieces cost too much. The always-available hammer also prevented players becoming trapped by rubble. The [game excluded terrain destruction](https://en.wikipedia.org/wiki/Red_Faction:_Guerrilla), unlike its predecessor. Why it did so was not established.

### The Finals: draw one understandable line

**Documented.** Embark said [the ground and things joined to it do not break](https://mp1st.com/news/the-finals-interview-embark-talks-balancing-destruction-and-more), partly because players could otherwise dig through the map. Buildings, architecture and props do. Its designer argued that consistency lets people use destruction tactically. An article on the studio's tools says [pieces are cut in advance](https://80.lv/articles/how-embark-studios-built-procedural-environments-for-the-finals-using-houdini), because cutting during play was too costly and unpredictable. The studio promotes [server-side destruction](https://www.pcgamer.com/uk/i-almost-dont-believe-the-destructibility-in-this-fps-is-real/), but a public account of its exact network split was not found.

[Season 8 in 2025](https://80.lv/articles/the-finals-new-destruction-system-brings-realism-and-simply-epic-vibes) let falling structures damage others, beginning with cranes and suspended structures. Some players, according to [Creative Bloq](https://www.creativebloq.com/3d/video-game-design/the-finals-new-destruction-tech-unleashes-total-havoc-and-i-love-it), said the architecture looked weightless.

### Battlefield 6: show progress and leave useful remains

**Documented, before release.** A [2025 test update](https://www.ea.com/games/battlefield/battlefield-6/news/battlefield-labs-destruction) set a goal of consistent visual and audio cues for what can break. Surfaces keep damage before failing. A wall weakened by explosives becomes vulnerable to bullets. Rubble remains as cover. EA was still testing whether players could tell breakable and unbreakable objects apart, so this was not presented as solved.

**Documented, after release.** [EA's account](https://www.ea.com/en/news/how-battlefield-6-redefined-destruction) says designers wanted ruins, "not a moon landscape." Debris piles were planned to reshape routes, and people beneath a building could be hurt. Effects and sound used the same material settings. Network work prioritized and skipped lesser part and debris events. Older Battlefield collapse set pieces and Portal lessons were not verified.

### Astroneer, Valheim, Hytale and Noita: brief lessons

- **Astroneer, documented early-access post.** [System Era](https://blog.astroneer.space/?p=279) wrote that objects did not unload before patch 125, leaving possibly more than 10,000 active after three to four hours. It planned unloading and faster terrain surface generation. The post does not prove that terrain edits caused save slowdown.
- **Valheim, documented April 2021 patch.** [Patch 0.150.3](https://www.pcgamer.com/valheim-patch-overhauls-terrain-buffs-hoe) replaced its terrain system to reduce networked objects and smooth loading. Terrain edits were also set to load before buildings. Players reported mixed results, including some conversions that erased digging.
- **Hytale, 2026 early access.** A [press test](https://heise.de/-11152485) found that cutting the bottom block fells the whole tree. This gives the expected result without modelling every branch.
- **Noita, documented.** Its developer warned that [realistic simulation does not automatically make good play](https://www.gamedeveloper.com/game-platforms/road-to-the-igf-nolla-games-i-noita-i-) and can obstruct it.

## Unreal Engine 5.9 constraints

These are from current Epic pages unless noted.

1. **Fracture is a client tool, not a saved-world model.** Chaos joins pre-cut pieces and [breaks connections under strain](https://dev.epicgames.com/documentation/en-us/unreal-engine/destruction-overview). That page gives no replication or debris-removal guidance. Cached playback suits complex known collapses.
2. **Prepare sound meshes.** Geometry Collections need closed, non-overlapping pieces; overlaps can push apart unpredictably. Lower-end platforms need a [fallback for Nanite](https://dev.epicgames.com/documentation/unreal-engine/geometry-collections-user-guide).
3. **Scenery can become an interactive object.** The Instanced Actors plugin records [destroyed instances and changes](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/InstancedActors/UInstancedActorsData) and copies them to clients. Its pages state no maturity level. Its built-in authority assumes an Unreal server, so our Rust server must remain the owner.
4. **Navigation repairs should be small.** Changed ground rebuilds whole tiles. Epic advises [32-128 cells per tile side](https://dev.epicgames.com/documentation/en-us/unreal-engine/optimizing-navigation-mesh-generation-speed-in-unreal-engine) and avoiding many tiles at once.
5. **Cheaper navigation changes cannot add ground.** Modifier-only updates can process affected tiles [up to 50% more cheaply](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-how-to-modify-the-navigation-mesh-in-unreal-engine), but create no new walkable surface. A log bridge or raised soil needs another method, such as a prepared link or full tile rebuild. World-partitioned navigation is [marked Experimental](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partitioned-navigation-mesh) and builds dynamically only in loaded space.
6. **Stock Landscape has no ready-made runtime digging.** Epic's [knowledge-base article](https://dev.epicgames.com/community/learning/knowledge-base/vzrZ/unreal-engine-runtime-landscape-editing), tagged for versions 4.27 and 5.0-5.3, says its edit layers work only in the editor and calls enabling them during play "a massive endeavor." Its suggested route moves the surface in the material, then separately rebuilds collision, grass, surface types and navigation. Reading heights back from the graphics card takes at least two frames; heights changed on the processor can update collision directly. Whether 5.9 changed this was not established. Prototype this before promising digging.

## Interpretation for our shared model

1. Use authored pieces for buildings, a few clear states for trees and rocks, and small height steps for soil. Voxels are unnecessary for the chosen scope.
2. Save which piece broke, what remains and where useful pieces rest. Let each client invent dust and chips.
3. Compute support from a simple connection graph on the server. Show the unsafe state through leaning, cracking, falling dust and sound, with time to leave.
4. Apply one rule to a visible material everywhere. Give exceptions a visible reason.
5. Match games avoid permanent emptiness by ending. We need repair, regrowth, cost and permission instead.

## Evidence limits

GDC recordings were not watched; Red Faction's talk comes from one attendee's informal notes. The Finals' technical GDC talk was not accessible. Astroneer's persistence rules, save cost and support behavior were not found. Only part of the 5.9 release notes was read, with no Landscape change found in that part. Nothing was measured in Unreal.
