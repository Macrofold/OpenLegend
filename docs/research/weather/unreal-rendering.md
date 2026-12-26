# Drawing weather in Unreal Engine 5.9

[Weather research](README.md) · [What the player should see and hear](../../features/weather/seeing-and-hearing.md) · [How we build it](../../projects/weather-tech-design.md)

This page records how clouds, rain, snow, wet ground, lightning, fog, wind and weather sound can be drawn in Unreal Engine 5.9, which route was chosen for each, and what evidence supports it. The game's Unreal client runs on macOS and Windows. The technical design owns the chosen implementation. This page owns the reasons and the alternatives.

**This page is evidence and advice, not results.** What was built and measured since is in [Weather work](../../maintainers/weather.md#measurements). The three sections on [snow on sides](#snow-on-sides-edges-and-bases), [wet surfaces without a plastic look](#wet-surfaces-without-a-plastic-look) and [ground relief](#ground-relief-and-scatter) were added on December 26, 2026 after Developer played the first build, and nothing in them has been tried. The evidence is web pages opened on December 24–26, 2026, and the source code and assets of the engine installed on the development Mac (5.9.0, changelist 61469031). No published timing was found for an Apple M1 Pro. Treat every number as a guide to relative cost until the matching experiment has run.

## How to read the evidence

| Grade         | Meaning                                                                                                      |
| ------------- | ------------------------------------------------------------------------------------------------------------ |
| **Engine**    | Read in the installed 5.9 source or parsed from an installed asset. Says what the code does, not its cost.   |
| **Page**      | Stated on a page that was opened. Pages were read through a text-extraction tool, not a full visual reading. |
| **Notes**     | A third party's notes on someone else's talk, or a secondary article. Weaker than the original.              |
| **Excerpt**   | Seen only in a search result. A lead, never enough to decide.                                                |
| **Inference** | Our reasoning or arithmetic from the facts above. Untested.                                                  |

## Chosen routes at a glance

Routes marked † are recommendations from this research. The technical design settles them. The others are decided.

| Part                 | Chosen                                                                                                       | Runner-up                                                   |
| -------------------- | ------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------- |
| Clouds               | The engine's stock cloud material, driven by parameters                                                      | A custom cloud material                                     |
| Rain, snow, hail     | One mesh of small quads that follows the camera, moved entirely in its material                              | Particles from Niagara, Unreal's particle system            |
| Sheltering           | One top-down height picture of the world, redrawn only when structures change                                | A small picture around the camera, redrawn every few frames |
| Wet and snowy ground | One shared shader file and one shared parameter set used by every world material                             | A full-screen decal pass                                    |
| Snow trails †        | A server-owned snow record, a trail texture, and a denser ground mesh near the player                        | Painted-on trails with no change of shape                   |
| Lightning            | Branching bolts computed on the processor, one smooth flash per strike, a flash limiter and a softer setting | A Niagara beam                                              |
| Sound                | Synthesis in C++. Real thunder recordings are the recommended later upgrade                                  | MetaSounds, Unreal's node-based synthesizer                 |
| Wind †               | One wind function shared by every effect                                                                     | A simulated 3D grid of air                                  |
| Fog †                | The existing height fog plus a few local fog volumes                                                         | Fog drawn as large soft particles                           |
| Paid weather packs   | None                                                                                                         | Ultra Dynamic Sky                                           |

The project's [weather and fire effects playbook](../../../research/art-production/effects.md) covers photo references, studio examples, the production sequence, artist controls and acceptance. It still applies. The chosen route departs from it in two places:

- The playbook proposes a Niagara emitter near the player. Falling weather is drawn as a mesh animated in its material instead, because rain needs no memory between frames and the mesh needs no new asset-building route. Niagara stays the better tool for leaves, embers and debris.
- The playbook proposes cheap local masks before a world-sized shelter picture. One world-sized picture is used instead, because our structures change rarely, so a single picture can be reused for thousands of frames.

## Clouds

**Chosen.** Keep the stock material `m_SimpleVolumetricCloud`, which the game already uses through a runtime copy, and drive its parameters. No new shader is needed for clear, broken, overcast and storm skies (**Engine** for the parameters, **Inference** for the look):

| Wanted change              | Parameters                                                                            |
| -------------------------- | ------------------------------------------------------------------------------------- |
| Clear to overcast          | `Cloud_GlobalCoverage`, `Cloud_GlobalDensity`, `Layout_CloudType`                     |
| Dark storm base            | `StormClouds` from 0 to 1, `Storm_AlbedoColor`, `Cloud_AlbedoColor`                   |
| Travel with the wind       | `Layout_WindControls` or an accumulated offset in `Layout_GlobalTexturePlacement`     |
| A storm in one part of sky | Our own texture in `Layout_CloudGlobalPattern`                                        |
| Flash inside the cloud     | `Storm_LightningAnim`: random part (`Dynamic`) at 0, then pulse `ManualLightningAnim` |

At the game's present repeat distance of 164 km, a 1024-pixel pattern gives about 160 m per pixel, enough to place a storm cell but not to shape one (**Inference**).

**Runner-up: a custom cloud material.** It could draw an anvil-topped thunderhead or light the cloud at the exact strike point. Horizon Forbidden West did both: a local stencil overrides the cloud data inside a storm's radius, and the lightning system passes the flash position to the cloud renderer (**Notes**). It lost on effort. Our camera stays on the ground, where a dark base and falling light matter more than the shape of the cloud top. Two further options were set aside. Heterogeneous Volumes suit small local smoke and stop tracing at 300 m by default (**Engine**). Voxel clouds such as Guerrilla's later work have no ready path in the engine.

**Numbers.**

| Figure                                                                                                       | Hardware                             | Grade     |
| ------------------------------------------------------------------------------------------------------------ | ------------------------------------ | --------- |
| Guerrilla's original cloud renderer costs under 2 ms                                                         | PlayStation 4                        | **Page**  |
| Optimization steps for its ordinary clouds, not its storms: over 60 ms, then 22, then 3.34, then 2.0 or less | Not tied to one console in the notes | **Notes** |
| Example sky light refresh: 0.6 ms for sky and clouds plus 0.8 ms filtering                                   | Not recorded                         | **Page**  |

**Traps.**

- The game's ambient light uses a fixed neutral picture and its strength is set in code. It will not darken by itself under overcast. Drive it from the weather, or turn on real-time sky capture and pay for it. That capture is spread over frames by default and 5.9 can freeze it once a sky has settled (`r.SkyLight.RealTimeReflectionCapture.FreezeAfterCycles`) (**Engine**).
- The cloud layer is 2.3 km tall. Real thunderheads are several times taller. Raising the layer lengthens every ray and raises cost.
- By default only the two "atmosphere" lights light the clouds. Point lights reach them only through an experimental, expensive setting. The game's sun uses one slot. The moon is not an atmosphere light, so **the second slot is free for a lightning flash** (**Engine** for the slots, **Inference** for the use).
- `UseNoise3` is a compile-time switch. It cannot change while the game runs.
- Changing wind speed multiplied by time makes clouds jump. Accumulate the distance traveled instead.
- Clouds are off at the lowest effects quality. That level needs a sky color that still says "storm".

**Experiment.** Same place and time of day in clear, overcast and storm. Compare **Before | After** for graphics time spent on clouds, shadow contrast on the ground, and whether each state is named correctly from a still.

## Rain, snow, sleet and hail

**Chosen.** One mesh of several thousand small quads follows the camera's position but never its rotation. The vertex shader gives each quad a fixed place in the world, moves it by fall speed and wind, and wraps it into a box around the camera. The material hides any part below the shelter height. Rain, snow, sleet and hail are parameter sets on the same mesh. A second mesh draws splashes at ground height. Sheets at middle distance and hazy curtains over far hills are separate, simpler layers, because quads near the camera cannot reach that far.

**Runner-up: Niagara particles on the graphics processor.** Better for things with a life of their own, such as swirling flakes, blown leaves and debris. It lost for falling rain on three counts:

- Rain needs no state, so a simulation adds cost without adding anything visible.
- Our asset pipeline has never built a Niagara asset in an unattended run. Three routes exist: C++ editor functions called from our art-tools plugin (best), the beta Cascade converter library, or the experimental Niagara toolset (**Engine**). None has been tried.
- An open-source weather plugin for Unreal 5.8, [WorldWeatherPlugin][worldweather], needed its own C++ editor module because editor Python could not reach emitters (**Page**). It carries no license file, so its code must not be copied.

Niagara is enabled by default in 5.9 and nothing in the project turns it off (**Engine**). The client's build file would still need the module added.

**Numbers.**

| Figure                                                                                                                      | Hardware                             | Grade    |
| --------------------------------------------------------------------------------------------------------------------------- | ------------------------------------ | -------- |
| Processor-simulated particles at 4,000 a second: rain adds 3.4–4.0 ms and snow 6.8–7.4 ms to the game thread                | Unnamed PC, author's own measurement | **Page** |
| The same on the graphics processor: 0.3–0.7 ms and 0.2–0.6 ms, with graphics time up by 0.2 ms for rain and 0.7 ms for snow | Same                                 | **Page** |
| Whole frame in a storm: 5.20 ms without particles, 5.36 with them                                                           | Same, 1280×722                       | **Page** |
| _Remember Me_, all rain effects together: 2.8 ms and 2.86 ms                                                                | PlayStation 3 and Xbox 360, 1280×720 | **Page** |
| Of that, four layers of falling drops in two passes: about 1.7 ms on each                                                   | Same                                 | **Page** |

_Remember Me_ also gives useful amounts: 20, 40 and 60 splashes for light, moderate and heavy rain, and drips from thin cylinders placed along roof edges (**Page**).

**Traps.**

- Overlapping transparent quads near the camera are the main cost. Measure coverage of the screen, not the count of quads.
- The project's temporal anti-aliasing blends each frame with earlier ones, so thin fast streaks smear or vanish. Two material settings may help: _Responsive AA_, which the engine describes as meant for small moving particles, or drawing _After Motion Blur_, which the engine composes after anti-aliasing (**Engine**). The second may show jagged edges against roofs (**Inference**). [Both were tested](../../maintainers/weather.md#unreal-client-december-25-2026), and the second is in use.
- A vertex shader that moves quads far from the mesh's stated bounds gets the whole mesh culled. Set generous bounds.
- Fall distance computed from raw time loses precision after hours and jumps when speed changes. Accumulate it in code, wrap it to the box size, and pass the offset. Pausing then works for free.
- Transparent streaks ignore cloud shadow unless `r.SupportCloudShadowOnForwardLitTranslucent` is on (**Engine**).
- No report of Metal-specific Niagara failure was found. That is absence of reports, not proof of safety.

**Experiment.** No rain, light rain and heavy rain on the slowest supported Mac. Record graphics time. Judge whether streaks read against bright sky and against dark woods, and whether the camera ever appears to carry the rain with it.

## Keeping rain out of shelters

**Chosen.** One orthographic camera looks straight down and stores the height of the highest surface at each point. Any raindrop, wet patch or snow below that height is sheltered. The same picture serves falling weather, wet ground, snow cover and roof sound. It is redrawn only when a structure or large tree changes. A 300 m area in a 2048-pixel picture gives about 15 cm per pixel (**Inference**).

**Runner-up: a small picture that follows the camera.** _Remember Me_ used 256×256 pixels over 20 m, about 8 cm per pixel (**Page**). WorldWeatherPlugin redraws one every four frames (**Page**). It gives a sharper edge and works in a world of any size. It lost because it pays every few frames for a scene that has not changed. It becomes the better choice if the world outgrows one picture. Two routes were rejected: distance fields are off in this project and our terrain mesh type has none (**Engine**), and per-drop collision checks on the processor do not scale.

**Numbers.** Adding the picture every four frames raised WorldWeatherPlugin's frame from 5.36 to 5.61 ms. Every frame raised it to 6.00 ms. Its author found that the cost comes from running the full renderer, not from the 512-pixel size (**Page**, unnamed PC). A forum user reports a floor near 0.4 ms per capture whatever it contains (**Page**, one person's account). Both support capturing rarely and turning off lighting, fog, atmosphere and post-processing for the capture.

**Traps.**

- One height per point cannot describe two floors, a bridge or an open-sided shelter under a slope. Rain blown sideways will enter only as far as the wind-sheared lookup allows.
- A tree canopy is not a roof. Capture leaves separately or treat them as partial cover, or the woods will stay bone dry.
- Hide people, animals, loose objects and the rain itself from the capture.
- Soften the edge by about one pixel, or the dry boundary will show stair steps.

**Experiment.** Capture the camp once. Confirm that terrain, roofs and rocks all appear. Stand in a doorway in heavy rain, look out, then in. Compare the dry edge at 15 cm and 8 cm per pixel.

## Wet surfaces and puddles

**Chosen.** One shared shader file holds the wetness and snow functions. One shared parameter set (a Material Parameter Collection) carries the current weather to every material. Terrain, rock, bark, timber, canvas, leaves, skin and cloth each keep their own response. The physical model is Sébastien Lagarde's, published with code (**Page**). Rough porous surfaces darken most, and everything gets glossier:

```hlsl
float porosity = saturate((1 - gloss - 0.5) / 0.4);
float factor   = lerp(1, 0.2, (1 - metalness) * porosity);
diffuse *= lerp(1, factor, wet);
gloss    = lerp(1, gloss, lerp(1, factor, 0.5 * wet));
```

Lagarde uses gloss, the opposite of Unreal's roughness. Convert at the edges of the function. Puddles compare a flood level with the surface's height map: water fills low points first, flattens the normal, and drains last. Ripples come from one small tiling animated texture placed by world position, with four layers that switch on as rain strengthens (**Page**).

**Runner-up: a full-screen decal pass.** It touches no existing material, and the engine's decal buffer is on by default (`r.DBuffer` 1, **Engine**). It lost because it cannot tell bark from bronze, so everything would darken alike.

**Numbers.** Ripples cost 0.14 ms on PlayStation 3 and 0.15 ms on Xbox 360 at 1280×720 (**Page**). No figure was found for adding wetness to every material in Unreal.

**Traps.**

- A material can read at most two parameter collections (**Engine**). Use one for weather and leave one free.
- A collection holds numbers and vectors, not textures (**Engine**). The shelter picture and trail texture must be fixed texture assets that every material references and code rewrites (**Inference**).
- The ripple texture flickers at a distance because averaging its smaller copies loses the ripples. Fade ripples out with distance.
- Do not cover walls in running water. Lagarde's field observations found clear streams on vertical surfaces rare.
- Darken and gloss over about a minute, not instantly.

**Experiment.** Dry, damp, soaked and drying on soil, bark, canvas and skin side by side, at noon and by firelight. Compare total graphics time and shader count **Before | After**.

## Snow cover and trails

**Cover in every material is decided. Trails are recommended.** The work splits into three steps that each stand alone:

1. **Cover in every material.** Whiten what faces up and is unsheltered. Use the surface's height detail and a noise threshold so snow arrives in hollows first and melts in patches.
2. **Trails from the server's record.** The server owns snow depth and footprints so that everyone sees the same tracks. Half-meter cells over 300 m make 360,000 values, about 360 KB at one byte each. Footprints are separate events. The client draws nearby ones into a 1024-pixel texture that wraps around the player and covers 40 m, about 4 cm per pixel (all **Inference**).
3. **A denser ground mesh near the player**, so a track has real depth. 16 m at 8 cm spacing is about 40,000 points (**Inference**).

**Runner-up: painted trails only**, with shading that suggests depth. Far cheaper, and right for the lowest quality level. It lost for close views because the illusion breaks at the low angles where a walking player looks. Santa Monica Studio moved from this family of technique in _God of War_ (2018) to real displaced geometry in _Ragnarök_ and reports equal or better speed (**Page**).

Runtime virtual textures, an engine feature that caches ground shading, are a third option rather than an impossibility. In 5.9 our terrain's mesh type cannot write to one because it never declares support, while the engine's newer dynamic mesh type does (**Engine**). They would need a change of terrain component and are not needed for the chosen route.

**What other games establish.**

| Game                      | Technique                                                                                                 | Grade       |
| ------------------------- | --------------------------------------------------------------------------------------------------------- | ----------- |
| Rise of the Tomb Raider   | A height map follows the player, wraps at its edges, is updated by a compute shader and refills over time | **Page**    |
| Rise of the Tomb Raider   | About 0.19 ms for a 1024-pixel update on Xbox One                                                         | **Excerpt** |
| God of War Ragnarök       | Tessellated geometry carved by capsules. Particles read the same surface                                  | **Page**    |
| Horizon: The Frozen Wilds | Two lasting 8-bit buffers updated in turn                                                                 | **Excerpt** |
| Red Dead Redemption 2     | Widely praised. No official technical source was found                                                    | **Notes**   |

The shared lesson is that a raised rim and slow refilling sell a footprint more than its depth does.

**Traps.** Gaps where the dense mesh meets the terrain. Feet that sink or float unless the character's ground height uses the same snow depth. White surfaces that lose all detail, because the game fixes exposure rather than adapting it. Sparkle that shimmers: begin with cheap view-dependent noise. A 2023 method by Deliot and Belcour reports running 1.5 to 5 times faster than earlier work, with no license or absolute timing seen (**Page**).

**Experiment.** Fresh snow, one crossing, a worn path and a half-melted path, at noon and by moonlight, with and without the dense mesh. If players cannot tell the two apart at normal camera height, drop the mesh.

## Wet surfaces without a plastic look

**The problem.** Wet paths turn into one smooth blue-grey sheet, and wet trunks and boards look coated. Our darkening is about right. The plastic comes from an even and too strong reflection of the sky, over ground whose grit we have just erased. [WX28](../../maintainers/weather.md#wx28--wet-ground-bark-and-stone-that-do-not-look-like-plastic) owns the work.

**What causes it in our shaders**, strongest first. Read in the code on December 26. The estimates are **Inference**.

1. **The reflection is too strong.** `OLWet` raises wet specular to 0.42 and puddles get 0.80. Epic's value for water is 0.255 (**Page**, [Epic][ue-pbr]), which our river already uses. Looking 40 degrees down, our puddles return about 6.6 percent of the sky and real water 3.0. Level ground under a camera without perspective returns it evenly, as one sheet.
2. **One roughness everywhere.** `OLWet` takes the lower of the dry roughness and the film. Dry soil is nearly always rougher than the film, so all wet soil becomes exactly 0.62.
3. **Too much of a path becomes puddle.** The water line sits near the average height of the ground. A simulation of our noise at full puddle level covers 22 to 34 percent of level soil, and 55 to 73 percent where there are pits. Puddles then remove 80 percent of the painted shading and 94 percent of the relief.
4. **The sun's sparkle is gone.** `UpdateDaylight` cuts the sun's highlight by 70 percent on everything while the ground is wet, bark included. It works around the first two causes.
5. **Bark has no variation.** `bark_material` gives it one roughness and no shading in its furrows, so wet bark is a uniform 0.60. It reflects twice what water does and darkens only to 70 percent.

In the finished pictures, contrast on the path fell from 0.156 to 0.094 between dry and wet noon, and color strength from 0.30 to 0.14. Wet soil should gain color strength (**Page**, [Lagarde][lagarde-3a]).

**What to do, in order.** Values marked _sourced_ have a source. The rest are starting points, **Inference**.

| #   | Step                                     | Start with                                                                                                                                                                                                                                                                                                                                                                                                  | Source of the idea                                                           |
| --- | ---------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| 1   | Four states: dry, soaked, edge, standing | Standing water specular 0.255 (_sourced_). Soaked soil 0.20, less in cavities. Raise the lower water line in `Shore` from 0.52 to 0.60, which leaves 2 to 4 percent cover, or 14 to 23 with pits. Flatten relief only under the deepest water (_sourced_). Keep the painted shading. Darken puddles by 0.2, not 0.46. Keep soil porosity: 0.62 halves it, and measured loam fell to 0.47 of dry (_sourced_) | [Naughty Dog][nd-wet], [Lagarde][lagarde-3b], [soil measurements][usda-soil] |
| 2   | Roughness that varies with height        | Raised crumbs 0.80, soil 0.68, soaked low spots 0.45, standing water 0.31. Painted turf stays at 0.80 or above with specular 0.2 or less, so real blades carry the shine                                                                                                                                                                                                                                    | [Epic][ue-pbr], [Splash Damage][gears]                                       |
| 3   | Turn lost relief into roughness          | Variance 0.159, cap 0.18 (_sourced_). As a texture import option it costs nothing while playing. Then raise the wet sun from 0.30 toward 0.7 in steps, checking noon each time                                                                                                                                                                                                                              | [JCGT paper][jcgt-aa], [Call of Duty: WWII][codww2]                          |
| 4   | Bark                                     | Porosity 0.62, specular 0.25, roughness 0.45 in broken vertical streaks and 0.80 elsewhere, shading of about 0.5 in the furrows. Keep its relief                                                                                                                                                                                                                                                            | None found. No studio breakdown or measurement of wet bark turned up         |

Then the ground itself needs [relief and litter](#ground-relief-and-scatter).

**Traps.**

- Keep roughness at 0.3 or above, or the search for reflections returns and costs more than the rain.
- Step 3 does nothing until step 2 stops overwriting the roughness.
- Turning relief into roughness costs about 0.1 ms at 1080p on a small Intel chip (**Page**, the paper). Nobody published a time on Apple graphics for any of this.
- The engine's own option for this ignores normal maps (**Engine**, `MaterialTemplate.ush`). Use the texture import option (`TextureDefines.h`) or a few lines of our own.
- Skip clear coat. Its reflection is fixed at twice that of water and the engine reads reflections twice.

## Ground relief and scatter

**The problem.** The ground is flat even when dry. Each ground piece has corners only at its rim, and turf between the grass patches is a blend of colors. [WX29](../../maintainers/weather.md#wx29--ground-with-relief-pebbles-litter-and-grass) owns the work.

**What size matters.** At the usual camera one pixel covers about 0.8 cm across and 1.3 cm along the ground (**Inference**, from the player's height). Bumps of 3 to 50 cm read as shape. Anything smaller should be roughness and shading, not geometry.

| #   | Technique                                       | With our limits                                                                                                                                                                             | Trap                                                                                     |
| --- | ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| 1   | Small real things: clods, stones, litter, tufts | `OpenLegendScenery.cpp` already scatters instanced meshes. Start with stones of 3 to 12 cm, 4 to 8 per m² beside a path and almost none where feet go, and tufts of 10 to 25 cm along edges | They must use the same wet and snow functions, or they stay dry in the rain              |
| 2   | Layers that meet by height                      | Extend the existing `rise` blend to turf, so soil shows between tufts instead of fading                                                                                                     | Turf needs a height. Take it from a channel already read, since no sampler is free       |
| 3   | A finer mesh for the drawn ground near paths    | Corners every 10 cm, at most 3 to 4 cm of height, ruts 30 cm or wider, baked when the map loads                                                                                             | Drawing only. The server owns ground height, so feet and collision keep the flat surface |
| 4   | Parallax mapping                                | Only if the low view still looks flat                                                                                                                                                       | At the usual camera 2 cm of relief shifts about 2 pixels. Cost grows with its steps      |

[DICE][dice-bf] (**Page**, slide text) covered Star Wars Battlefront's scanned ground with scattered pieces of the same scans. Nixxes found sharper textures and parallax mapping insufficient for two important floors in Horizon Zero Dawn Remastered and rebuilt them as geometry (**Page**, [article][hzd-remaster]). [Call of Duty][cod-terrain] draws terrain detail from height baked per corner (**Page**). [Blending by height][height-blend] is an old and cheap method (**Page**).

**Not possible here:** Nanite and its tessellation. On a Mac they need Shader Model 6, which the engine allows only from an M2 (**Engine**, `MetalRHI.cpp`), and the ground is a procedural mesh.

**Not established.** No published density for scatter, no roughness measured for wet soil, gravel or grass, and nothing technical on wet ground from Remedy, Guerrilla or CD Projekt.

## Snow on sides, edges and bases

**The problem.** In the first build snow stops at every edge like paint. Walls, the ramp, boulders and targets stand spotless in deep snow. [WX27](../../maintainers/weather.md#wx27--snow-on-sides-edges-and-at-the-foot-of-things) owns the work.

**What real snow does.** It favors tops and still reaches sides.

- **Calm or light wind.** Upright road-sign plates in wet snow at about 3 m/s were roughly 12 to 20 percent covered, and plates tilted up reached 47 to 55 percent (**Page**, read off [a chart][sapporo-signs] whose angle labels disagree with its text). [Fearing][fearing]'s photographs show snow densest near the top and edges of a sign, and a light dusting on the small bumps of bark (**Page**).
- **Wind.** On poles 30 cm thick, drifting snow left a wedge 4.5 to 11 cm deep on the windward side only, thicker lower down (**Page**, [Tsugaru plain][tsugaru]). A small upright reflector was over half covered for 262 of 819 observed hours (**Page**, [reflector tests][sapporo-reflectors]).
- **Bases.** Wind scoops snow out in front of and beside a building and piles it deep behind. Drifting begins near 8 mph, 3.6 m/s (**Page**, [Canadian building digest][drift-digest]).
- **Falling off.** Five of seven observed falls from bridges came at 0 °C or warmer (**Page**, [Hokkaido][sapporo-falls]).

**Ways to draw it, most useful first.** No source gave a time in milliseconds. Costs are **Inference**.

| #   | Technique                           | Fixes                      | How, with what we have                                                                                                                           | Cost                       | Trap                                                                           |
| --- | ----------------------------------- | -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------- | ------------------------------------------------------------------------------ |
| 1   | A lip of snow that thins downward   | The ruler-straight edge    | Read the shelter picture just inside the wall. Its height minus this point is the distance below the top. Whiten an uneven strip, shade under it | 2 to 4 reads, steep pixels | A steep slope can pass for a lip. Use it only on faces that are nearly upright |
| 2   | Dust on sides                       | Spotless faces             | The surface's **detail** normal and grain, instead of the smooth shape                                                                           | Near zero                  | Sent through `OLSnowShare`, weak values are cut to 0                           |
| 3   | A bank at the foot                  | Things look pasted on      | Read the ground height just outside the wall. Higher downwind, lower upwind, broken by grain                                                     | 1 to 2 reads               | An even white skirt looks fake                                                 |
| 4   | Plaster that is remembered          | A blizzard leaves no trace | One more shared vector: the direction and amount of snow driven by past wind                                                                     | Near zero                  | It must not turn with today's wind                                             |
| 5   | Real snow caps and drifts as meshes | Flat outline from low down | Opaque pieces made ahead of time for ramps, big boulders and walls                                                                               | Vertices and shadows       | Pushing vertices outward splits hard corners                                   |
| 6   | Softer shelter edge and wind shadow | Hard dry border            | `OLOpenSky` mostly does this. Add one read upwind                                                                                                | A few reads                | Flat plateaus without grain                                                    |

[Company of Heroes 2][coh2] draws its side snow from a top-down picture and breaks the edge with noise, and found painted snow nearly as good as real caps from its high camera (**Page**, slide text). That supports 1 to 4 for our usual camera, and 5 only for the low one. [Ohlsson][ohlsson] adds noise of 0 to 0.4 to the slope before testing it (**Page**). [Slime Rancher 2][slime] makes its snow meshes offline (**Page**). God of War (2018) places snow decals at the edges and corners of objects (**Notes**, [frame analysis][gow-frame]).

**Where it goes in our shaders.** Three separate paths need it, and changing one leaves the others clean:

- Walls, ramp and boulders use `OLGroundWeather`.
- Trunks use `OLBarkWeather`, which has no shelter picture. Give it the foot and ledge parts only, because a height read beside a trunk misses it.
- Targets, signposts, barrels, people and animals use `OLCoat`, which looks only at the smooth normal. It needs the world position, and the object's foot and top height as primitive data. Slots 0 and 1 are taken.

A starting point for the first, **Inference** and untested:

```hlsl
float2 q = abs(N.x) > abs(N.y) ? P.yz : P.xz;    // The present grain coordinates smear on upright faces.
float Below = OLRoofHeight(/* P.xy - N.xy * 2 texels */) - P.z;
float Lip   = clamp(Depth * (.5 + g), 1, 12);     // cm, g is the side grain read at q
float Rim   = (1 - smoothstep(.6 * Lip, Lip, Below)) * (1 - smoothstep(.15, .30, N.z));
float Ledge = smoothstep(.25, .55, Detail.z);     // the detail normal
float Dust  = .4 * g * smoothstep(-.64, -.17, N.z);
float Side  = max(Rim, max(Ledge * .8, Dust)) * Cover * Open;
Snow = 1 - (1 - Snow) * (1 - Side);               // Combine after OLSnowShare, never through it.
```

For the foot, fade over about 1.5 times the snow depth, 3 to 30 cm. For plaster, build it up while snow falls in more than about 3 m/s ([a field study][accretion] saw it above that, **Page**, abstract), clear it as surfaces reach 0 °C, and start at 40 to 80 percent toward the wind, 10 percent on the flanks and none behind.

**Traps.**

- **Do not overdo it.** In calm snow keep walls 5 to 20 percent covered, mostly within a hand's width of the top, on ledges and at the foot. White walls belong to the windward side after a storm.
- The existing gale term is multiplied by present snowfall, so it vanishes when the flakes stop. At middling grain it gives about 4 percent at 7 m/s and 80 at 10 m/s.
- The shelter picture holds terrain, structures and scenery. Loose items and leaves are missing from it.
- Keep added snow meshes opaque. Holes cut in the pixel shader, and depth written there, slow Apple graphics (**Page**, [Apple][apple-hsr]).
- Skip tessellation. Ragnarök uses it for ground that deforms, not for walls. Skip full-screen snow, which cannot tell one material from another.

**Not established.** No technical source was found for how Red Dead Redemption 2, Horizon, Battlefront, Ghost of Tsushima, The Division or Days Gone put snow on sides.

## Lightning and flash safety

**Chosen.** Build each bolt on the processor by repeatedly splitting a line and pushing the midpoint sideways, with smaller branches, then draw it as thin glowing strips that face the camera. Drive the light, sky and cloud glow of a strike from one smooth curve.

**Runner-up: a Niagara beam** built from the engine's `StaticBeam` template, as WorldWeatherPlugin does (**Page**). It lost for the same asset-building reason as rain, and because every client must draw the same shape from the same seed. A C++ generator makes that simple.

**Numbers.** One open-source Rust generator reports under 0.1 ms per bolt, with 100 to 2,000 points and branches three to five levels deep (**Page**, its author's claim). Real strokes within one flash are about 20–50 ms apart, and thunder carries roughly 16 km (**Page**, US National Weather Service). **Copying that real flicker would break every safety limit below.**

**Flash limits.**

| Rule                                        | Content                                                                                                                                                                                                                                                        |
| ------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| WCAG 2.3.1 (**Page**)                       | No more than three flashes in any second. A flash is a pair of opposite brightness changes of 10% or more where the darker image is below 0.80. Smaller flashes pass if they fill no more than a quarter of any 10° of view. Saturated red has a stricter test |
| Xbox accessibility guideline 118 (**Page**) | About three a second and about 20% of the screen. Longer flashing at lower strength can also fail. Removing the flash is preferred to warning about it. It says nothing specific about lightning                                                               |

The feature page requires fewer than three flashes in any second even at the full setting. So the limiter must allow **at most two flash starts in any one-second window, counted across all strikes together**. The remaining values are our starting choices, not published ones: a fast rise, a decay near 0.4 seconds, any second pulse under a 10% change, and neutral or blue-white light only. The soft setting replaces the screen-wide change with a gentle glow. Several shipped games offer such a setting (**Notes**).

**Traps.**

- The moonlight casts no shadows and does not light the clouds. A night flash therefore needs its own light. If that light casts no shadows, it will shine through roofs into interiors.
- Fast changes leave ghost trails in volumetric fog, which reuses earlier frames. It also supports only one directional light (**Page**).
- The stock cloud's lightning comes from a repeating volume texture. It can glow, but not at the strike's true position (**Engine**).
- Passing a guideline is not a medical guarantee. The settings text must not suggest one.

**Experiment.** Record ten minutes of the heaviest storm at both settings, including overlapping strikes and night, and run a flash analyzer over the recording. Then check that a bolt behind a roof lights the yard but not the room.

## Sound

**Chosen.** Synthesize rain, wind and thunder in C++, because this task has no access to downloads or licensed recordings. **Real thunder recordings are the recommended later upgrade, starting with close cracks.** The [music and sound research](../audio/README.md) covers how to source them.

| Sound   | Recipe                                                                                                                                                                       | Grade                                    |
| ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------- |
| Rain    | A steady noise bed plus many random single impacts. Change the impact's tone for soil, water, canvas and roof. Water impacts add a short bubble tone                         | **Page**                                 |
| Thunder | One to five sharp cracks of narrow-band noise that fall in pitch, a rumble whose brightness fades over about 12 seconds, a deep layer below 80 Hz, then echo and compression | **Page**, Fineberg and colleagues (2022) |
| Delay   | Distance divided by 343 m/s. A strike 16 km away is heard after about 47 seconds. Remove high frequencies as distance grows                                                  | **Inference**                            |
| Wind    | Filtered noise whose strength and brightness follow the same gust value that moves the grass                                                                                 | **Inference**                            |

**Numbers.** In a listening test with 54 people, rating realism from 1 to 10, a real thunder recording had a median of 8.17. The best synthetic version, the recipe above, had 6.15. Three others scored 5.04, 5.0 and 2.47 (**Page**). That gap is the case for recordings.

**Runner-up: MetaSounds.** Its C++ builder can assemble sounds without the editor and is marked Beta (**Page**). It lost because the client already generates voice audio in C++, and plain C++ is easier to review and to repeat exactly.

**Traps.**

- The simple audio callback most examples use, `OnGenerateAudio`, is marked "soon to be deprecated". Write an `ISoundGenerator` and return it from `CreateSoundGenerator` (**Engine**).
- The audio thread must not allocate memory, lock or read game objects. Send it plain parameter changes.
- Thunder in flight must pause with the game, so schedule it in game time.
- Roof muffling should follow the shelter height, smoothed over a fraction of a second to avoid clicks. The base class already offers a low-pass filter (**Engine**).

**Experiment.** Blind comparison of our thunder against a licensed recording on headphones and laptop speakers. Ask listeners how far away the strike was, not just whether they like it.

## Wind

**Recommended.** One function returns the wind at a place and time. It exists once in shared shader code and once in C++, with matching results. Rain, snow, grass, leaves, smoke, cloth, clouds and sound all ask it. _Ghost of Tsushima_ shows this is enough for a windy landscape: one main direction with strength varied by moving noise, so gusts visibly cross a field (**Page**). It added local "vorticles", small spinning pushes sampled by selected effects, up to hundreds at once. They are a sensible later addition for a blast or a running animal.

**Runner-up: a simulated 3D grid of air**, as in _God of War_ (**Page** for the approach only; the article gives no grid size or cost). It lost because nothing in the wanted behavior needs air to flow around objects. The engine's own `DynamicWind` plugin was also set aside. It moves the bones of skeletal foliage, needs the newer SM6 graphics level, and labels itself extremely experimental (**Engine**). WorldWeatherPlugin does use it for large plants (**Page**), so it is an option if we adopt skeletal trees.

**Traps.** A gust driven by sped-up game time flickers. WorldWeatherPlugin hit exactly this at 60 times normal speed and moved to real seconds (**Page**). Our gust clock must also stop when the game pauses. Shader and C++ copies drift apart unless one test compares them.

**Experiment.** Calm, breeze and storm in one meadow. Watch one gust reach grass, then trees, then smoke, and hear it arrive at the same moment.

## Fog and mist

**Recommended.** Drive the density, height and color of the existing height fog for general haze. Add a second fog layer and a few Local Fog Volumes, which are soft ellipsoids of fog, for mist over water at dawn.

**Runner-up: fog drawn as large soft particles.** It allows wisps and motion. It lost because large overlapping transparent shapes are the most expensive thing to draw at our camera height.

**Numbers.** Epic gives volumetric fog as 1 ms on PlayStation 4 at High and 3 ms on a GTX 970 at Epic quality, which uses eight times as many cells. A shadowed point or spot light costs about three times an unshadowed one in that fog (**Page**).

**Traps.**

- Local volumes fade out within 10 m of the camera by default (**Engine**). That can suit us, since mist should hide distance before it hides feet, but a player who walks into a mist bank may see it vanish.
- A local volume with only a radial density draws nothing. The height density must be above zero, because the engine multiplies the two (**Engine**, and found the hard way by WorldWeatherPlugin, **Page**).
- With volumetric fog on, local volumes are drawn into its coarse grid and their density is clamped to 0.01 (**Engine**).
- Volumetric fog is off at the two lowest shadow quality levels (**Engine**). Thick fog must still hide distance there.

**Experiment.** Dawn mist at the highest and lowest quality. Walk in from 30 m and confirm that the far bank disappears first and that nothing pops.

## Smaller effects

| Effect             | Recommendation                                                                                                                                                                                      | Grade         |
| ------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- |
| Rainbow            | A sky-facing arc centered opposite the sun, radius about 41–42°, colored from a small lookup texture. Needs a low sun and rain in that direction. Fog-sized droplets give a broad, nearly white bow | **Page**      |
| Light through mist | The existing volumetric fog and the sun's light-shaft setting. Light shafts are off at the two lowest quality levels (**Engine**)                                                                   | **Inference** |
| Blizzard           | Steep wind angle and dense fog. Do not simply multiply flakes, because the fog hides them                                                                                                           | **Inference** |
| Moonlit snow       | Raise bounced light with snow cover. Check it against fixed exposure                                                                                                                                | **Inference** |
| Hail               | The rain mesh with small bright pellets, plus bouncing splashes                                                                                                                                     | **Inference** |
| Drops on the lens  | Leave off. The camera is not a person's eye and drops hide the world                                                                                                                                | **Inference** |
| Heat haze, aurora  | Defer. Neither is needed for a temperate valley                                                                                                                                                     | **Inference** |

## Ready-made packs

**Chosen: none.** The strongest candidate was Ultra Dynamic Sky, $49.99 on Epic's Fab store when checked (**Page**). It would replace the game's tuned sky, sun path and materials, and it does not know our server's weather, shelters or footprints. Its listing also carries a "no use with AI" label. What that label covers in practice was not established, because the full license was not read. Its public manual is still a useful checklist of controls. Epic's summary of the Fab license allows sharing through a private repository and forbids passing assets on as standalone files (**Page**).

**What would reopen this.** A decision to accept a stock sky and a check of the license label. A trial would then compare the pack's clear, overcast and storm skies with ours at the same hour.

## Order of experiments

Each one can cancel work that follows it.

1. **Shelter picture.** Everything else reads it.
2. **Rain mesh at three strengths** on the slowest supported Mac. Decides quad counts and quality levels.
3. **Storm sky** from stock parameters. Decides whether a custom cloud material is ever needed.
4. **Wetness in every material.** Shows the true cost of the shared shader file.
5. **Dense snow mesh against painted trails.** May remove the mesh.
6. **Flash analyzer** on recorded storms. A release condition, not an option.
7. **Thunder blind test.** Decides how soon recordings are needed.
8. **Unattended Niagara build.** Only if leaves, debris or swirling snow are wanted.

## Engine facts checked in 5.9

Paths are relative to the engine's `Engine` folder. Defaults are the engine's own. The project may override them.

| Fact                                                                                                                                                       | File                                                                                                                                                                                        |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Cloud defaults: `Cloud_GlobalCoverage` −0.2, `Cloud_GlobalDensity` 0.008, `Layout_CloudGlobalScale` 256 km, `Layout_CloudType` (1, 1, 1, 2)                | `Content/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud.uasset`                                                                                                                         |
| `Storm_LightningAnim` defaults to (0, 0.1, 0, 1). `StormClouds` stores no default, which normally means 0                                                  | Same                                                                                                                                                                                        |
| Pattern texture channels: red stratocumulus, green altostratus, blue cirrostratus, alpha storm                                                             | Same                                                                                                                                                                                        |
| Clouds: 768 view samples at most, 15 km to reach them, 2 minimum. Shadow map up to 2048 pixels. Local lights and empty-space skipping off and experimental | `Source/Runtime/Renderer/Private/VolumetricCloudRendering.cpp`                                                                                                                              |
| Clouds trace at quarter resolution and are rebuilt at half resolution (`r.VolumetricRenderTarget.Mode` 0)                                                  | `Source/Runtime/Renderer/Private/VolumetricRenderTarget.cpp`                                                                                                                                |
| Cloud glow is clamped between 0 and 65,000                                                                                                                 | `Shaders/Private/VolumetricCloud.usf`                                                                                                                                                       |
| Two atmosphere lights at most, chosen by `AtmosphereSunLightIndex`                                                                                         | `Source/Runtime/Engine/Public/EngineDefines.h`, `Source/Runtime/Engine/Classes/Components/DirectionalLightComponent.h`                                                                      |
| Real-time sky capture: spread over frames, two cube faces a frame, half-resolution clouds, optional freeze                                                 | `Source/Runtime/Renderer/Private/ReflectionEnvironmentRealTimeCapture.cpp`                                                                                                                  |
| Local Fog Volumes: start at 1,000 cm, density in volumetric fog clamped to 0.01, 32 per screen tile, not applied to transparent surfaces                   | `Source/Runtime/Renderer/Private/LocalFogVolumeRendering.cpp`                                                                                                                               |
| A local volume's radial and height densities are combined so that either at zero gives no fog                                                              | `Shaders/Private/LocalFogVolumes/LocalFogVolumeCommon.ush`                                                                                                                                  |
| Heterogeneous Volumes: 300 m trace limit, shadows off, unavailable at the two lowest effects levels                                                        | `Source/Runtime/Renderer/Private/HeterogeneousVolumes/HeterogeneousVolumes.cpp`, `Config/BaseScalability.ini`                                                                               |
| Quality levels: volumetric fog off at shadow levels 0 and 1, clouds off at effects level 0, light shafts off at the two lowest post-processing levels      | `Config/BaseScalability.ini`                                                                                                                                                                |
| Depth can be captured top-down without redrawing each frame (`ProjectionType`, `bCaptureEveryFrame`, `CaptureScene`, scene-depth source)                   | `Source/Runtime/Engine/Classes/Components/SceneCaptureComponent.h`, `SceneCaptureComponent2D.h`                                                                                             |
| Our terrain's mesh type draws only through the dynamic path, has no distance field and never declares runtime virtual texture support                      | `Plugins/Runtime/ProceduralMeshComponent/Source/ProceduralMeshComponent/Private/ProceduralMeshComponent.cpp`                                                                                |
| Runtime virtual textures accept dynamic meshes that declare support. Static meshes, landscapes and the dynamic mesh component do                           | `Source/Runtime/Renderer/Private/VT/RuntimeVirtualTextureRender.cpp`, `Source/Runtime/GeometryFramework/Private/Components/BaseDynamicMeshSceneProxy.cpp`                                   |
| Off by default: mesh distance fields, virtual shadow maps. On by default: the decal buffer                                                                 | `Source/Runtime/Engine/Private/DistanceFieldAtlas.cpp`, `Source/Runtime/Renderer/Private/VirtualShadowMaps/VirtualShadowMapArray.cpp`, `Source/Runtime/Core/Private/HAL/ConsoleManager.cpp` |
| Two parameter collections per material. A collection stores numbers and vectors only                                                                       | `Source/Runtime/Engine/Public/ParameterCollection.h`, `Source/Runtime/Engine/Public/Materials/MaterialParameterCollection.h`                                                                |
| Textures can be created and partly rewritten while the game runs (`CreateTransient`, `UpdateTextureRegions`)                                               | `Source/Runtime/Engine/Classes/Engine/Texture2D.h`                                                                                                                                          |
| Transparent materials offer Responsive AA and an After Motion Blur pass                                                                                    | `Source/Runtime/Engine/Public/Materials/Material.h`                                                                                                                                         |
| Synthesizer component: `CreateSoundGenerator`, low-pass filter, spatial and distance settings. `OnGenerateAudio` is on its way out                         | `Source/Runtime/AudioMixer/Public/Components/SynthComponent.h`                                                                                                                              |
| Niagara editor functions callable from C++ to create a system, add emitters and renderers, set inputs and read compile state                               | `Plugins/FX/Niagara/Source/NiagaraEditor/Public/NiagaraExternalSystemEditorUtilities.h`                                                                                                     |
| `DynamicWind`: version 0.1, off by default, experimental, not created below SM6                                                                            | `Plugins/Experimental/DynamicWind`                                                                                                                                                          |
| Mac builds target SM5 and SM6. SM5 has no Nanite. SM6 on Mac has no mesh shaders                                                                           | `Config/BaseEngine.ini`, `Config/Mac/DataDrivenPlatformInfo.ini`                                                                                                                            |

## What this research cannot tell us

- **Any cost on our hardware.** No source measures these effects on an Apple M1 Pro, and nothing has been profiled in our client.
- **Whether three engine behaviors work as expected**: pulsing the cloud's lightning by hand, using the pattern texture as a live weather map, and lighting clouds from the free atmosphere slot. Each follows from the parameters or code and has not been run.
- **How Red Dead Redemption 2 and The Last of Us Part II draw snow.** No detailed official source could be opened.
- **Current cost and version support of Ultra Dynamic Sky**, and what its AI label covers. Figures circulating in forums and videos are old or unsourced, so none is used here.
- **PlayStation guidance on flashing.** None was found.
- **WorldWeatherPlugin's figures** come from its author, on unnamed hardware, at 1280×722. They show relative cost only.

## Sources

"Page" means opened. Everything seen only in search excerpts is marked in the text above.

| Subject   | Source                                                                                                                                                          | Grade and use                                                                |
| --------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| Engine    | [5.9 release notes][ue-notes], [announcement][ue-announce]                                                                                                      | Page, Epic                                                                   |
| Clouds    | [Volumetric cloud component][ue-cloud], [cloud material][ue-cloud-mat]                                                                                          | Page, Epic. Settings and advice                                              |
| Clouds    | [Nubis, Evolved][nubis]                                                                                                                                         | Page, Guerrilla. PlayStation 4 budget                                        |
| Clouds    | [Notes on the Horizon superstorm talk][superstorm]                                                                                                              | Notes by an attendee. Stencils, flash position, optimization steps           |
| Clouds    | [A project's volumetric sky change][its-history]                                                                                                                | Page, one project's record                                                   |
| Rain      | [Lagarde, dynamic rain part A][lagarde-2a], [part B][lagarde-2b]                                                                                                | Page, the developer. Console timings and amounts                             |
| Rain      | [fxguide, game environments][fxguide]                                                                                                                           | Page, article on the same production                                         |
| Rain      | [WorldWeatherPlugin][worldweather], [precipitation change][ww-pr3], [release record][ww-pr15]                                                                   | Page, the author. Capture and particle timings, traps. No license file       |
| Rain      | [AI tools for Niagara][cosindra]                                                                                                                                | Page, vendor marketing. Background only                                      |
| Niagara   | [Niagara toolset Python reference][ue-niagara-py]                                                                                                               | Page, Epic                                                                   |
| Shelter   | [Scene capture overhead thread][capture-thread]                                                                                                                 | Page, one forum user's account                                               |
| Wetness   | [Lagarde, wet surfaces, theory][lagarde-3a], [model][lagarde-3b]                                                                                                | Page, the developer. Model and code                                          |
| Wetness   | [Naughty Dog, special materials][nd-wet]                                                                                                                        | Page, slide text of a Korean translation                                     |
| Wetness   | [Epic, physically based materials][ue-pbr], [Splash Damage, Gears Tactics materials][gears]                                                                     | Page                                                                         |
| Wetness   | [JCGT 2021, specular antialiasing][jcgt-aa], [Call of Duty: WWII materials][codww2]                                                                             | Page, paper and course notes. Constants and timing                           |
| Wetness   | [USDA soil table][usda-soil], [Jensen and others, wet materials][jensen-wet]                                                                                    | Page. Dry and wet brightness of soil, and why wet things darken              |
| Ground    | [DICE, photogrammetry][dice-bf], [Call of Duty terrain][cod-terrain], [height blending][height-blend]                                                           | Page                                                                         |
| Ground    | [Horizon Zero Dawn Remastered][hzd-remaster]                                                                                                                    | Page, the developer's article                                                |
| Snow      | [Rendering of Rise of the Tomb Raider][rottr]                                                                                                                   | Page, independent frame analysis                                             |
| Snow      | [Labs R&D, SIGGRAPH 2015 slides][labs]                                                                                                                          | Page, slide outline only                                                     |
| Snow      | [God of War Ragnarök's snow][ragnarok-snow]                                                                                                                     | Page, interview with its programmer                                          |
| Snow      | [Advances in Real-Time Rendering 2020][advances-2020]                                                                                                           | Page, abstract only                                                          |
| Snow      | [RDR2 rendering overview][rdr2]                                                                                                                                 | Notes, secondary                                                             |
| Snow      | [Deliot and Belcour, glints][glints]                                                                                                                            | Page, authors' summary                                                       |
| Snow      | [Company of Heroes 2 rendering][coh2]                                                                                                                           | Page, slide text only                                                        |
| Snow      | [Ohlsson, snow accumulation in real time][ohlsson], [Fearing, computer modelling of fallen snow][fearing]                                                       | Page, papers with figures                                                    |
| Snow      | [Slime Rancher 2 snow][slime], [God of War frame analysis][gow-frame]                                                                                           | Page, article. Notes, third-party analysis                                   |
| Snow      | [Signs][sapporo-signs], [reflectors][sapporo-reflectors], [falls from bridges][sapporo-falls], [poles][tsugaru], [accretion][accretion], [drifts][drift-digest] | Page, field measurements. The accretion study is its abstract only           |
| Snow      | [Apple, hidden surface removal][apple-hsr]                                                                                                                      | Page, talk transcript                                                        |
| Lightning | [Procedural lightning generator][bevy-lightning]                                                                                                                | Page, author's own claim                                                     |
| Lightning | [What is lightning?][nws]                                                                                                                                       | Page, US National Weather Service                                            |
| Safety    | [WCAG 2.3.1 explained][wcag], [Xbox guideline 118][xag118], [archived version][xag118-old]                                                                      | Page, W3C and Microsoft                                                      |
| Safety    | [Games with settings that reduce flashing][flash-games]                                                                                                         | Notes, secondary list                                                        |
| Sound     | [Fineberg and colleagues, thunder synthesis][thunder]                                                                                                           | Page, full paper. Recipe and listening test                                  |
| Sound     | [Liu, Cheng and Tong, rain sound][rain-sound]                                                                                                                   | Page, abstract only                                                          |
| Sound     | [Rain, from Designing Sound][farnell-rain]                                                                                                                      | Page, wiki port of Andy Farnell's recipe                                     |
| Sound     | [stormsynth][stormsynth]                                                                                                                                        | Page, small untested project. Reading only                                   |
| Sound     | [MetaSound builder][ue-metasound]                                                                                                                               | Page, Epic                                                                   |
| Wind      | [Vorticles in Ghost of Tsushima][vorticles]                                                                                                                     | Page, interview with its programmer                                          |
| Wind      | [Wind in God of War][gow-wind]                                                                                                                                  | Page, short article. Approach only                                           |
| Fog       | [Volumetric fog][ue-fog], [Local Fog Volumes][ue-lfv]                                                                                                           | Page, Epic. Timings and limits                                               |
| Rainbow   | [Laven, optics of rainbows and fogbows][laven]                                                                                                                  | Page, specialist                                                             |
| Packs     | [Ultra Dynamic Sky listing][uds], [manual][uds-manual]                                                                                                          | Page, vendor                                                                 |
| Packs     | [Fab license agreement][fab-eula], [license overview][fab-licenses], [distribution question][fab-question]                                                      | Page. Summary read, not the full agreement. The forum question is unanswered |

[ue-notes]: https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-9-release-notes
[ue-announce]: https://forums.unrealengine.com/t/unreal-engine-5-9-released/2880274
[ue-cloud]: https://dev.epicgames.com/documentation/unreal-engine/volumetric-cloud-component-in-unreal-engine?lang=en-US
[ue-cloud-mat]: https://dev.epicgames.com/documentation/unreal-engine/volumetric-cloud-material-in-unreal-engine?lang=en-US
[nubis]: https://www.guerrilla-games.com/read/nubis-evolved
[superstorm]: https://github.com/spiderlili/Game-Conference-Notes/blob/main/DevelopBrighton2022/The%20Real-Time%20Volumetric%20Superstorms%20of%20Horizon%20Forbidden%20West.md
[its-history]: https://github.com/tonypulsinelli/its-history/pull/232
[lagarde-2a]: https://seblagarde.wordpress.com/2012/12/27/water-drop-2a-dynamic-rain-and-its-effects/
[lagarde-2b]: https://seblagarde.wordpress.com/2013/01/03/water-drop-2b-dynamic-rain-and-its-effects/
[lagarde-3a]: https://seblagarde.wordpress.com/2013/03/19/water-drop-3a-physically-based-wet-surfaces/
[nd-wet]: https://www.slideshare.net/slideshow/4-4-special-case-materials-moss-wetness-glass/64946164
[ue-pbr]: https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine
[gears]: https://80.lv/articles/how-splash-damage-built-efficient-material-systems-for-gears-tactics
[jcgt-aa]: https://www.jcgt.org/published/0010/02/02/paper-lowres.pdf
[codww2]: https://realtimerendering.com/advances/s2018/MaterialAdvancesInWWII-course_notes.pdf
[usda-soil]: https://infosys.ars.usda.gov/WindErosion/publications/Andrew_pdf/1550.pdf
[jensen-wet]: https://groups.csail.mit.edu/graphics/pubs/wet_materials_egwr99.pdf
[dice-bf]: https://www.slideshare.net/slideshow/photogrammetry-and-star-wars-battlefront/60185500
[cod-terrain]: https://advances.realtimerendering.com/s2023/Etienne%28ATVI%29-Large%20Scale%20Terrain%20Rendering%20with%20notes%20%28Advances%202023%29.pdf
[height-blend]: https://gamedeveloper.com/programming/advanced-terrain-texture-splatting
[hzd-remaster]: https://blog.playstation.com/2024/10/17/horizon-zero-dawn-remastered-a-deep-dive-into-its-enhancements/
[lagarde-3b]: https://seblagarde.wordpress.com/2013/04/14/water-drop-3b-physically-based-wet-surfaces/
[fxguide]: https://www.fxguide.com/fxfeatured/game-environments-partb/
[worldweather]: https://github.com/draquel/WorldWeatherPlugin
[ww-pr3]: https://github.com/draquel/WorldWeatherPlugin/pull/3
[ww-pr15]: https://github.com/draquel/WorldWeatherPlugin/pull/15
[cosindra]: https://cosindra.ai/compare/ai-tools-for-niagara-vfx-unreal
[ue-niagara-py]: https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/NiagaraToolset_System?application_version=5.9
[capture-thread]: https://forums.unrealengine.com/t/scene-capture-2d-overhead-vs-ordinary-rendering/759741
[rottr]: https://www.elopezr.com/the-rendering-of-rise-of-the-tomb-raider/
[labs]: https://www.slideshare.net/slideshow/labs-siggraph15trxno-videos/130489149
[ragnarok-snow]: https://80.lv/articles/santa-monica-s-senior-programmer-on-how-god-of-war-ragnar-k-s-snow-system-was-made
[advances-2020]: https://advances.realtimerendering.com/s2020/index.html
[rdr2]: https://vectree.io/c/rdr2-rage-rendering-pipeline
[glints]: https://ggx-research.github.io/publication/2023/06/09/publication-glints.html
[coh2]: https://www.slideshare.net/proyZ/daniel-barrero-coh2renderingtech
[ohlsson]: https://ep.liu.se/ecp/013/007/ecp01307.pdf
[fearing]: https://graphics.stanford.edu/courses/cs448-01-spring/papers/fearing.pdf
[slime]: https://gamedeveloper.com/design/slime-rancher-2-snow-particle-effects
[gow-frame]: https://www.mamoniem.com/behind-the-pretty-frames-god-of-war/
[tsugaru]: https://www.cambridge.org/core/services/aop-cambridge-core/content/view/AFD03DC467B87764898F7417DCC2C659/S0260305500011423a.pdf/areal-investigation-of-drifting-snow-on-tsugaru-plain-japan.pdf
[sapporo-signs]: https://proceedings-sapporo2002.piarc.org/en/pdf/doc_pdf/communications/VI205e.pdf
[sapporo-reflectors]: https://proceedings-sapporo2002.piarc.org/en/pdf/doc_pdf/communications/VI180e.pdf
[sapporo-falls]: https://proceedings-sapporo2002.piarc.org/en/pdf/doc_pdf/communications/VI171e.pdf
[accretion]: https://www.jstage.jst.go.jp/article/aijs/76/659/76_659_45/_article/-char/en
[drift-digest]: https://web.mit.edu/parmstr/Public/NRCan/CanBldgDigests/cbd146_e.html
[apple-hsr]: https://developer.apple.com/videos/play/wwdc2020/10632
[bevy-lightning]: https://github.com/greysquirr3l/bevy_procedural_lightning
[nws]: https://www.weather.gov/mlb/what_is_lightning
[wcag]: https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html
[xag118]: https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-118-photosensitivity
[xag118-old]: https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/118
[flash-games]: https://gamingaccessibility.org/6-games-with-settings-that-reduce-flashing-visual-effects/
[thunder]: https://arxiv.org/html/2204.08026v1
[rain-sound]: https://history.siggraph.org/learning/physically-based-statistical-simulation-of-rain-sound-by-liu-cheng-and-tong/
[farnell-rain]: https://en.wikibooks.org/wiki/Designing_Sound_in_SuperCollider/Rain
[stormsynth]: https://github.com/mrmario2202/stormsynth
[ue-metasound]: https://dev.epicgames.com/documentation/unreal-engine/metasound-builder-api-in-unreal-engine
[vorticles]: https://www.gamedeveloper.com/design/using-vorticles-to-simulate-wind-in-i-ghost-of-tsushima-i-
[gow-wind]: https://80.lv/articles/santa-monica-studio-showed-how-interactive-wind-and-vegetation-were-made-for-god-of-war
[ue-fog]: https://dev.epicgames.com/documentation/unreal-engine/volumetric-fog-in-unreal-engine
[ue-lfv]: https://dev.epicgames.com/documentation/unreal-engine/local-fog-volumes-in-unreal-engine
[laven]: https://philiplaven.com/p5.html
[uds]: https://www.fab.com/listings/84fda27a-c79f-49c9-8458-82401fb37cfb?lang=en
[uds-manual]: https://www.ultradynamicsky.com/Documentation/V9/9-7
[fab-eula]: https://www.fab.com/eula
[fab-licenses]: https://dev.epicgames.com/documentation/fab/licenses-and-pricing-in-fab
[fab-question]: https://forums.unrealengine.com/t/github-project-distribution-and-free-fab-assets/2665655
