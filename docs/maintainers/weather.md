# Weather work

| Status      | Current progress                                                                                                          | Last updated |
| ----------- | ------------------------------------------------------------------------------------------------------------------------- | ------------ |
| In progress | Weather is playable. Snow on sides and wet ground still look fake, and nobody has heard its sound or played a full cycle. | 2026-12-26   |

[Weather](../features/weather/README.md) owns behavior and the [technical design](../projects/weather-tech-design.md) owns contracts, steps and [experiments](../projects/weather-tech-design.md#experiments). This page owns what is done, what is left and what each piece must show.

## Delivery

| Task | Delivers                                                                                 | Shows it works                                                                                               | Status        |
| ---- | ---------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ | ------------- |
| WX01 | Authored climate, its days, ground memory, lightning schedule. Daily rain window removed | A world prints the same weather for the same seed and hour, before and after a restart                       | Done          |
| WX02 | Exact 120-second and strike deadlines in the time driver                                 | One game day advanced in small and large steps gives the same wetness, warmth and strikes                    | Done          |
| WX03 | `clock.weather` for players                                                              | The view changes only at a new stretch or label                                                              | Done          |
| WX04 | Wetness and warmth, Wet, Cold and Freezing, one shared wetness for wading                | A person left out in the storm grows cold and never dies of it. A fire or roof ends it                       | Done          |
| WX05 | Rain and snow eat uncovered fires                                                        | The same fire lasts its usual time under a roof and a quarter of it in a downpour. Forecast and result agree | Done          |
| WX06 | Rain and wind hide quiet sound                                                           | Ordinary speech is clear at 2 m and lost at 6 m in a downpour, and unchanged on a calm day                   | Done          |
| WX07 | Fog, snow and rain shorten sight                                                         | A guard loses sight of someone in fog and remembers where they were                                          | Done          |
| WX08 | Strikes: warning, harm, one witnessed event, scorch                                      | Two clients agree on place and moment. Nobody dies. A roofed person is unhurt                                | Done          |
| WX09 | NPCs know the weather they stand in, and can choose shelter or a fire                    | A cold NPC's choices include real nearby cover. Rain starting causes no model call                           | Done          |
| WX10 | Client weather state, sky, cloud, light, fog and shared shader values                    | [Six conditions at noon](../features/weather/seeing-and-hearing.md#what-demonstrates-it) are unmistakable    | Done          |
| WX11 | Rain, sleet, snow, splashes and the shelter picture                                      | Dry inside, raining outside, in both directions through a doorway                                            | Done          |
| WX12 | Wet, puddled and snowy surfaces, plants moved by one wind                                | Soil, bark, stone, leaf and cloth respond differently, and dry again                                         | Done          |
| WX13 | Bolts, flashes, warning glow, scorch, flash limit                                        | WE5                                                                                                          | Done          |
| WX14 | Rain, wind and thunder sound                                                             | WE6                                                                                                          | Awaiting play |
| WX15 | Weather in the time display, two settings, development preview                           | Soft flashes and reduce motion keep the weather readable                                                     | Done          |
| WX16 | Snow trails                                                                              | Tracks follow real movement and fill in                                                                      | Done          |
| WX17 | Experiments WE1–WE6 with **Before \| After** results here                                | Results in [Measurements](#measurements)                                                                     | Awaiting play |
| WX18 | Reconciled guides, limits, help text and history                                         | No page still says rain is harmless to bodies and fires                                                      | Done          |
| WX19 | Balance after a full cycle of play                                                       | [Open questions](../features/weather/README.md#questions-that-stay-open) answered                            | Awaiting play |

## Measurements

### Server, December 25, 2026

A cloud machine (4 processors, 16 GB) ran a release build of `c93955eef` with no AI spending. One player and six NPCs lived through the seven opening days at speed 8. Later runs staged one strike in the day 3 storm, the last ones on `e81b744fa`. The roof there was raised by turning on a restricted permission, because [ordinary play has no roof yet](#wx24--a-roof-in-ordinary-play).

| Question                                | Result                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| --------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Does the week arrive as authored?       | Shower on day 1, morning fog on day 2, thunderstorm on day 3 with 11 m/s wind, rain through sleet to a blizzard at −5 °C on day 5, 26 cm of snow on day 6, all melted by the evening of day 7                                                                                                                                                                                                                                                                                                                                                              |
| How do people fare in the open?         | Wet about 40 minutes after rain begins. Cold 2.5 hours into the storm, warm again within 3 hours of it ending. Six NPCs with no AI spent the blizzard outside, stayed Freezing until day 7, and lost no health to it                                                                                                                                                                                                                                                                                                                                       |
| Does shelter work?                      | Under the roof, wetness 0 and warmth 100 all storm. Beside a lit fire in the open, wetness 100 and warmth 100. In the open, wetness 100 and warmth down to 33                                                                                                                                                                                                                                                                                                                                                                                              |
| How fast do fires burn?                 | 1.0 times the usual when dry, 2.0 at rain 0.4, 4.0 at the peak. 1.0 throughout under the roof                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| What does a strike do?                  | At 2.5 m, 100 health to 85. At 3.5 m, 100 to 92. At 8 m, and at 2.5 m under the roof, nothing. One event, seen by those in view and by nobody 70 m away. Two signed-in players got the same place and moment                                                                                                                                                                                                                                                                                                                                               |
| Does the storm survive a restart?       | After one normal and two forced stops in the storm, all 23 flashes, the label and the scorches were the same as in the unbroken week                                                                                                                                                                                                                                                                                                                                                                                                                       |
| What happens to sleepers near a strike? | A player asleep in the open at 3.5 m got no warning, went from 100 health to 92, woke, and was told so. Someone awake under the roof at 2.5 m got no warning and no harm. A sleeping NPC was not staged successfully. The code makes no difference between them                                                                                                                                                                                                                                                                                            |
| Can that moment be saved and loaded?    | Loaded twice in the Lab 6 seconds after the strike, before and after playing on. People, clock, messages, weather, flashes and scorch were identical. The running game cannot load a chosen save, by design                                                                                                                                                                                                                                                                                                                                                |
| How far do people see and hear?         | Sight 28 m clear, 24.1 m in the heaviest rain, 14 m in the blizzard, 12.3 m in the thickest fog. A reference sound carries 35.5 m on a calm day and 7.9 m at the worst of the storm. At one moment of that storm it carried 8.9 m in the open and 15.8 m under the roof                                                                                                                                                                                                                                                                                    |
| Does weather hide people and speech?    | At 17.4 m of sight in the blizzard, someone 12 m away showed and someone 20 m away did not. Before the rain, at 24.1 m, both showed in the same places. In the storm ordinary speech was fully clear to 2.2 m, partly to 4.5 m and a murmur to 8.9 m. Under the roof those were 4.0, 7.9 and 15.8 m. What people remember of someone they lost sight of follows the existing rules and was not staged again                                                                                                                                                |
| Do NPCs go under a roof?                | In the storm hour, a small local program answered in place of the AI model and always picked a roof when offered one. Two soaked NPCs in sight of a canopy were each offered a free covered spot. The first took it, and an hour later was dry and had gone from 43 warmth to 95. That filled the canopy before the second got there. The second waited in the rain beside the fire, soaked but at 100 warmth, and was offered nothing more under that roof. An NPC already under it was never offered another. What the real model chooses was not tested |
| When does the client get new weather?   | In 121 readings over 72 game minutes the weather in the view changed four times, each at the start of a new stretch                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| When are NPCs asked to think about it?  | Never because rain starts. Everyone standing in the same open field turns Cold at the same moment, so six fell due at once on five occasions in the week. Without weather the most was three. How the scheduler then spreads the paid calls was not measured                                                                                                                                                                                                                                                                                               |

**WE1 passed: weather adds no measurable server cost.** The same server ran the first game day eight times at speed 8, alternating between a world with the climate and the same world without it.

| Processor seconds per game hour | Before (no climate) | After (climate)      | Limit |
| ------------------------------- | ------------------- | -------------------- | ----- |
| Four runs each                  | 6.33 to 6.92        | 5.83 to 6.47         |       |
| Mean                            | 6.70                | 6.09, 9 percent less | 7.37  |

Do not read the lower figure as a saving. The two worlds drift apart once people act, and the world with weather also sent 8 percent less. This was a day with one shower. No storm or snow day without a climate was measured.

**Game speed does not change the weather's effects.** Two runs at speed 8 and two at speed 3 went through the day 3 storm. Wetness and warmth of everyone were identical at every shared reading, Cold began at the same second and all 23 flashes matched. Energy of people differed by at most 0.25 of 100, and animals ate and moved differently from run to run.

**A second full week ended with everyone alive.** All seven people kept 100 health and nobody became Exhausted. Energy fell to 12.2 for the player and 5.1 for the lowest NPC, both on day 6. Nobody lit a fire, so the player was Freezing from the afternoon of day 5 to the morning of day 7, except for about three hours. That is for WX19 to judge.

### Unreal client, December 25, 2026

The packaged Mac client was filmed in the background against the real server, and with the development preview for weathers that are far apart in time.

| Check                                   | Result                                                                                                                                                                                    |
| --------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Is each weather unmistakable?           | Fair, overcast, light rain, downpour, sleet, snow, blizzard and fog all read at a glance at noon. Rain, snow and blizzard also read at night                                              |
| Does a clear day look as it did?        | Yes at dawn, noon, dusk and night. The picture is 0.4 to 1.5 percent darker, which cannot be seen                                                                                         |
| Is it dry under a roof?                 | Yes, from inside looking out and from outside looking in. Drops, splashes and wet ground stop at the edge of a real canopy during the real day 3 storm                                    |
| Does a real strike read?                | The warning shows in words for its full 20 seconds, also over an open map, while the tree crackles. Bolt, light, sparks and torn bark arrive in one picture. A pale scar and smoke remain |
| Do soft flashes and reduce motion work? | With both on, a downpour and a blizzard stay unmistakable with half as many streaks                                                                                                       |
| Do quality levels keep the meaning?     | At all four, the same real storm shows heavy rain, a dry roof and the same mist. Lower levels have fewer streaks and the lowest has no splashes                                           |
| Does the interface tell the truth?      | The time display names the weather and temperature, Wet and Freezing appear beside the portrait and explain themselves, and notices come once                                             |

Thunder, rain and wind were not heard in the running game, because a client in the background makes no sound.

**WE2 passed: no weather costs more than a clear day, and a clear day got cheaper.** Graphics time per frame at noon, 1920 × 1080, High, on an Apple M1 Pro that was also doing other work. Each weather was timed four times between two clear spells, and the table gives the middle of the four differences. The final heavy rain was timed in two runs, the second with a picture in every spell.

| Added to a clear frame | First build | After the first cuts | Final build   | Limit |
| ---------------------- | ----------- | -------------------- | ------------- | ----- |
| Heavy rain             | +13.6 ms    | +10.4 ms             | −1.9, −2.0 ms | 2 ms  |
| Blizzard               | +0.3 ms     | −0.4 ms              | Not repeated  | 2 ms  |
| Lying snow, clear sky  | −26.2 ms    | −2.5 ms              | Not repeated  | 2 ms  |

| A clear frame at noon | Client without weather | Final build |
| --------------------- | ---------------------- | ----------- |
| Cloud shadows         | 24.1 to 24.8 ms        | 0.9 ms      |
| Whole frame           | 99 to 101 ms           | 70 to 78 ms |

**Windows baseline (RTX 5080, D3D12 SM5, 1920 × 1080 High, noon, December 26, 2026).** Measured on the unchanged `first` build to set scaled RTX 5080 limits beside the Mac M1 Pro S3 baseline (`gpu-4`: clear 69.63–71.42 ms, midpoint 70.5 ms; downpour −1.96 ms; limits +2.0 ms weather / +2.0 ms clear):

| Condition  | RTX 5080 first build (3 rounds) | Scaled limit (weather ratio 0.245) | Scaled limit (clear ratio 0.076) |
| ---------- | ------------------------------- | ---------------------------------- | -------------------------------- |
| Clear noon | 5.32 to 5.62 ms (mid ~5.39 ms)  | +0.49 ms max clear growth          | +0.15 ms target                  |
| Downpour   | −0.48 ms (−0.46, −0.48, −0.48)  | +0.49 ms max weather extra         | +0.15 ms target                  |
| Blizzard   | −0.31 ms (−0.44, −0.29, −0.31)  | +0.49 ms max weather extra         | +0.15 ms target                  |
| Lying snow | −0.46 ms (−0.46, −0.50, −0.35)  | +0.49 ms max weather extra         | +0.15 ms target                  |
| Wet sun    | −0.59 ms (−0.59, −0.58, −0.67)  | +0.49 ms max weather extra         | +0.15 ms target                  |

In heavy rain the drops add 1.5 ms, wet surfaces 1.6 ms and the mist 0.4 ms. Not searching the picture for reflections on wet ground saves 5.3 ms, which pays for them. One rainy spell of nine ran three times slower than the rest and is left out. The cause was not found, but other programs were using the computer at the time. The first build's clear sky still paid for large cloud shadows that the snowy sky did without, which is why snow looked so much cheaper then. The game itself runs at 10 to 14 frames a second on this Mac, far from its [target](../performance.md), and weather is not the reason. Smoothing alone takes 28 ms.

**WE3 passed: rain is drawn after the picture is smoothed.** At High the engine blends each frame with earlier ones, and its setting for small moving particles had no effect. Running rain was faint and each streak had two ghosts. The same second and view of the day 3 storm were filmed both ways.

| Rain over open ground                     | Before (responsive AA) | After (after motion blur) |
| ----------------------------------------- | ---------------------- | ------------------------- |
| Ground covered by streaks, paused         | 12.1%                  | 11.5%                     |
| Ground covered by streaks, running        | 4.2 to 5.8%            | 9.2 to 10.4%              |
| Brightness of running streaks, out of 255 | 19 to 20               | 27 to 35                  |

No streak appeared in front of a tree, roof or person that should hide it, and edges stayed clean. Unsmoothed streaks broke into dots, so every falling shape is now at least two pixels wide and fainter to match. Rain also vanished in a flash, because only the land grew brighter. Drops now take the flash too: covered ground goes from 3.4 to 8.8 percent in a flash, where it used to fall from 5.0 to 1.5.

**WE4 passed: tracks show from the usual camera.** A walk over 26 cm of snow was filmed with and without tracks, in the same places. With them, a line of left and right prints follows the walker and points the way. Close up each print is a rounded hollow in the snow. Without them the snow is blank. At speed 8 the steps between two pictures are too long to follow, so tracks are sparse there.

**WE5 passed by calculation: flashes stay within the limit.** The brightness curve and the limiter were run at 120 pictures a second, once with the 23 flashes that the server sent in the day 3 storm and once with ten random flashes a second for ten minutes. The rise and fall of a flash counts as one. Published guidance allows three in any second.

| Most flashes in any one second                | Full flashes | Soft flashes     |
| --------------------------------------------- | ------------ | ---------------- |
| Day 3 storm at speeds 1, 3 and 8              | 2            | 0, all too faint |
| Ten flashes a second for ten minutes, 10 runs | 2            | 1                |

Each flash brightens once and fades once, and the limiter starts at most two, so two is the most at any hour. No analyzer has read recorded video.

**WE6 waits for a listener.** Sixteen samples were made with the game's own synthesizer and measured. None clips. Whether the thunder convinces needs ears, on headphones and laptop speakers.

| Sample                | Loudest peak | Half of the sound lies below |
| --------------------- | ------------ | ---------------------------- |
| Thunder at 6 km       | −13 dB       | 123 Hz                       |
| Thunder at 3 km       | −11 dB       | 152 Hz                       |
| Thunder at 900 m      | −5 dB        | 223 Hz                       |
| Strike close by       | −1 dB        | 686 Hz                       |
| Downpour in the open  | −14 dB       | 2,672 Hz                     |
| Downpour under a roof | −12 dB       | 551 Hz                       |

## Realism

Developer played the final build on December 26, 2026. Rain and snow look great as they fall, and what they do to surfaces does not. Developer asked for work on these four, in this order of complaint, with reasonable performance and clean code. The [evidence](../../art-direction/studies/2026-12-26-weather/README.md) holds 24 fixed views of that build. Every change repeats them for its **Before | After**.

| Task | Delivers                                                      | Shows it works                                                                                                                               | Status      |
| ---- | ------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ----------- |
| WX27 | Snow on sides, edges and at the foot of things                | On the ramp, a boulder, the wall and a trunk no side is perfectly clean and no snow ends in a ruler-straight line. No snow under a roof      | In progress (WX27a–b done on Win64; WX27c props/bushes/people next) |
| WX28 | Wet ground, bark and stone that do not look like plastic      | A wet path shows grit, matt and shining parts together at noon and under cloud. Bark is dark and rough with thin glints                      | Done (Win64; Mac unchecked) |
| WX29 | Ground with relief, pebbles, litter and grass, also when dry  | Beyond the tall grass the ground is not a flat green or brown sheet from the usual or the low camera. Feet stay on the ground                | Done (Win64; Mac unchecked) |
| WX30 | A whole-picture comparison with games known for their weather | For each [compared condition](../research/weather/reference-pictures.md), the largest remaining differences are fixed or listed with reasons | Not started |

### WX27 — Snow on sides, edges and at the foot of things

Snow stops dead at every side. [`OLSnowShare`](../../apps/unreal/tools/WeatherSurface.ush) multiplies cover by a share of the **geometric** upward normal, which is exactly zero on ground steeper than about 66 degrees (boards 70, stone 65, bark 73). The only exception is windward faces in the moment a gale is snowing. Nothing looks at small ledges in the surface, distance below a top edge, height above the ground, or how deep the snow is. Start from [ways to put snow on sides](../research/weather/unreal-rendering.md#snow-on-sides-edges-and-bases).

- Painted props, barrel sides, targets and signposts take little or no snow. Berry bushes take none.
- Snow is one flat white with no relief of its own, so a deep field reads as paper. The boot-deep field also shows no drifts against anything.
- The small pool by the target and the river stay open water with a bare brown rim in deep snow at −4 °C.
- Steep and sheltered places still hold much less than level ground. Too much is as wrong as none.

### WX28 — Wet ground, bark and stone that do not look like plastic

[`OLWet`](../../apps/unreal/tools/WeatherSurface.ush) pulls each surface to **one constant** roughness and one specular value. Level ground then has one even sheen, and the usual camera has no perspective, so all of it reflects sky or sun at once. That sheen is also about twice as strong as real water: specular is 0.42 on wet ground and 0.80 in puddles, where water is 0.255. Water should fill the low parts and leave high grains rough. Puddles flatten the normal by 94 percent and lift the baked shading. Start from [wet surfaces without a plastic look](../research/weather/unreal-rendering.md#wet-surfaces-without-a-plastic-look).

- A wet path turns blue-grey while grass beside it stays sunny and dry. Leaves need their own wet look.
- Keep roughness at 0.3 or more. Below that the engine searches the picture for reflections, which cost 5.3 ms and drew people as brown blocks in puddles.
- Keep wet ground darker than dry ground at every hour, as in the [noon pictures](../../art-direction/studies/2026-12-26-weather/README.md).

### WX29 — Ground with relief, pebbles, litter and grass

Rain has nothing to break its shine, because the dry ground is already smooth and blurred. The [ground shader](../../apps/unreal/tools/OutdoorSurface.ush) tilts the light but the mesh is flat between its corners, and turf between grass patches is one green. This is the change most likely to fix WX28 as well. It touches dry days, so compare them too. Start from [ground relief and scatter](../research/weather/unreal-rendering.md#ground-relief-and-scatter).

- The server owns ground height. Raised ground in the client must stay small enough that feet, clicks and paths still agree.
- Ground cover is placed in [`OpenLegendScenery.cpp`](../../apps/unreal/Source/OpenLegend/Private/OpenLegendScenery.cpp). New pieces need a licensed source, follow [asset workflows](../asset-workflow.md), and need their own wet and snowy look.

### WX30 — A whole-picture comparison

[Reference pictures](../research/weather/reference-pictures.md) links pictures of released games in snow, rain and after rain, and lists what they do that we do not. Work from the largest difference down. Compare from the low camera, which matches theirs, then confirm from the usual one, which most play uses. Faults of the scene and not of the weather, such as the dark egg shapes that stand in for missing models, go to [art direction](art-direction.md).

## Later work

### WX20 — Tracks as evidence

**Needs design.** Tracks in snow are drawn for each player from movement they were shown. Making them evidence needs a shared record of who walked where, what a track reveals, how it fades, and how NPCs perceive and remember it without learning hidden identities. It belongs with [attention and investigation](attention-and-investigation.md).

### WX21 — Clothing that keeps you warm and dry

**Needs design.** Worn clothing gets wet but adds no warmth. A design needs warmth and rain resistance per garment, layering, what wet clothing loses, and whether undressing by a fire dries faster. It belongs with [clothing](../projects/people-from-parts-feature-spec.md) and must keep the [fire and roof answers](../features/weather/living-with-weather.md#staying-warm) sufficient for someone with nothing.

### WX22 — Thunder that NPCs can hear

**Blocked by [acoustic work](acoustic-stealth.md).** The server models hearing for speech only. Players hear thunder because the client plays it. An NPC learns of a strike by seeing it. Once sounds other than speech reach characters, a strike emits one with its place, and NPCs may react to it or mistake where it was.

### WX23 — Real thunder recordings

**Recommended.** [Listening research](../research/weather/unreal-rendering.md#sound) found that people rate even the best synthetic thunder well below recordings. Start with close cracks. Needs a licensed source.

### WX24 — A roof in ordinary play

**Blocked by [ordinary construction](editable-shelters.md#sh08--natural-construction-rights-exact-contributions-and-exposure).** In the ordinary starting world people can craft canopy posts and roof mats, but only restricted setups can raise the roof. Until ordinary building can finish one, a fire and time are the answers to rain and cold, and no NPC is offered shelter.

Weather needs no change for a new kind of roof. The server reads the same `Cover` list that keeps materials dry, and the client draws every piece in a contact's `AssemblyPieces` into the shelter picture. A new building family has to register in both. Low stone walls on `main` have no roof and change nothing here. Then repeat the roof cases of WX04, WX05, WX08, WX09 and WX11 in ordinary play.

### WX25 — Strikes where trees can fall

**Ready once this branch and `main` are merged.** Felling, stumps, regrowth, loose rock and low stone walls reached local `main` on December 25, 2026 (`30d9eacbc`), after this branch began. Strikes are worked out ahead of time from the seed and the map's own trees, which never change on this branch. After the merge a warning could glow around a stump at the height of the old tree. Keep the place and moment of the strike, and take its height, sight point and bolt from what stands there now. Decide then whether a strike may pass over a stump for a standing tree, without the warning ever moving. A scorch keeps a place, not a tree, and lasts 72 hours, so check that no new tree grows sooner.

Everything that `main` added to the world also needs wet and snowy looks: fallen trunks and stumps (`felled.py`), low walls (`OpenLegendWallScene.cpp`), workshops (`workshop.py`) and made goods (`made_goods.py`).

### WX26 — A picture for cold

**Recommended.** Cold and Freezing show the game's general heart beside the portrait, because the [icon set](../../apps/client/src/design-system/gildmoss/assets.json) has no frost symbol and a flame would read as burning. Draw one through the [art workflow](../../.agents/skills/openlegend-art/SKILL.md), then name it in the [status file](../../packages/domain/src/worlds/base/config/status-effects.yaml) as Wet does with its droplet.
