# Weather — technical design

| Status      | Current progress                                                                                                                  | Last updated |
| ----------- | --------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| In progress | Built on the server and in the Mac client. Snow and wet surfaces need [a more realistic look](../maintainers/weather.md#realism). | 2026-12-26   |

How the [weather feature](../features/weather/README.md) is built. The feature pages own behavior, [Bundled-world weather](../worlds/base/weather.md) owns the numbers and words, and [Weather limits](../limits/weather.md) owns every bound. [Rendering research](../research/weather/unreal-rendering.md) holds the evidence and the rejected alternatives for each visual choice.

## The idea in one minute

- **Weather is calculated, never simulated.** The server answers "what is the sky doing at time T?" from the world's seed, T and one authored file. Nothing about weather is saved, repaired after a restart, or ticked.
- **The server sends a stretch, not a stream.** Each player gets the conditions at the start and end of the current stretch, at most half a game hour. The client plays it on its own displayed clock.
- **Effects run on a fixed grid.** Every 120 game seconds (two real seconds) the server applies weather to bodies. Strikes land at their exact moment.
- **One question decides shelter.** `roof_over` measures built roofs above a patch. Bodies, fires, hearing, strikes and NPC advice all ask it. Materials already measure the same covers.
- **The client draws one shared state.** One component turns the stretch into a small set of shader values. Sky, falling water, ground, plants, bolts and sound all read those values.

```mermaid
flowchart LR
  Y[climate.yaml] --> G[generated world config] --> C[Climate in Rust]
  C --> E[Effects: bodies, fires, hearing, sight, strikes]
  C --> S[WeatherSpan in the player view]
  S --> W[OpenLegendWeather component]
  W --> M[Shared shader values]
  W --> A[Synthesized sound]
  M --> V[Sky, rain, ground, plants, snow]
```

## Server

### Files

| File                                                                                     | Owns                                                        |
| ---------------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| [climate.yaml](../../packages/domain/src/worlds/base/config/first-playable/climate.yaml) | Every number and word                                       |
| [climate.ts](../../packages/domain/src/climate.ts)                                       | The authored shape, and references that must exist          |
| [climate.rs](../../native/simulation/src/climate.rs)                                     | Installing one climate and checking its ranges              |
| [climate/timeline.rs](../../native/simulation/src/climate/timeline.rs)                   | Which day it is, and the air at any moment                  |
| [climate/ground.rs](../../native/simulation/src/climate/ground.rs)                       | Ground wetness and snow depth, replayed from recent weather |
| [climate/lightning.rs](../../native/simulation/src/climate/lightning.rs)                 | Where and when flashes fall                                 |
| [climate/effects.rs](../../native/simulation/src/climate/effects.rs)                     | The arithmetic from air to body, fire, ear and eye          |
| [climate/span.rs](../../native/simulation/src/climate/span.rs)                           | The stretch sent to players                                 |
| [weather.rs](../../native/simulation/src/weather.rs)                                     | Joining climate and roofs for one world state               |

### Authored climate

`world.climate` holds one definition, stored as the single `config_climate` record. It replaced the per-map daily rain window. A world without the record has no weather, and every consumer then behaves as if the sky did not exist.

The definition names its days as lists of keyframes. Conditions change evenly between keyframes, including across midnight. TypeScript checks the shape and that every named day exists. Rust checks numeric ranges because Rust does the arithmetic. Local time uses the existing `clockOffsetHours`.

**Chance** comes from SplitMix64 over the world seed, a purpose and an index. Two purposes never share a stream, so changing lightning cannot change tomorrow's rain. The cycle is dealt with a Fisher–Yates shuffle whose rolls come from the round number.

### Reading the air

`SimulationState::air()` returns the current `Air`. Read it once per batch and pass it down. `Climate::step_air(t)` returns the air as it was when the 120-second step holding `t` began, and keeps the latest answer because every pair of eyes, every fire and all stock ask for the same step. `rain_at(t)` is the share of the heaviest rain that wets materials, snow included, and reads the step too.

**Deadlines.** `weather_deadline(t)` is the next 120-second grid point, strike or warning. The time driver includes it beside its other absolute deadlines and lands on it exactly. This is what makes results independent of how the server divided the time between.

### Ground memory

`ground_at` replays half-hour steps from at most 30 days back, starting from dry ground. The answer depends only on the time asked about. One replay serves both ends of a stretch, and the finished stretch is cached and shared by every viewer.

### Consumers

| Consumer         | Reads                                       | Writes                                                            | Owner to change                                                                                                                                      |
| ---------------- | ------------------------------------------- | ----------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| Materials        | `rain_at(t)`                                | Existing moisture                                                 | None. Snow wets at the authored share.                                                                                                               |
| Bodies           | `weathered(air, surroundings, before, 120)` | Wetness and warmth attributes                                     | New `execution/exposure.rs`, called where the time driver settles material exposure                                                                  |
| Wading           | Existing ground wetness rate                | The same wetness attribute                                        | `execution/exposure.rs::apply_ground_wetness`. The old `LivingBody.conditions.wetness` is deleted, so there is one wetness.                          |
| Statuses         | The two attributes                          | —                                                                 | `status-effects.yaml`: Wet, Cold, Freezing                                                                                                           |
| Fires            | `fire_burn(air, roofed)`                    | Existing fuel                                                     | The one place that turns fuel and time into burning, shared by the forecast and the settlement                                                       |
| Hearing          | `background_db(air, still, roofed)`         | —                                                                 | `reception/sound.rs::current_hearing_floor`, per listener. `hearing_floor` stays the still, dry day and only gathers people who might hear           |
| Sight            | `sight_share(t)`                            | —                                                                 | `reception/sensors.rs::current_vision`, one factor for everyone. `vision_parameters` stays the clear-air range and only gathers people who might see |
| Lightning strike | `strikes(from, to)`, `strike_harm(metres)`  | Health through `HealthChangeCursor`, private and witnessed events | `time/advance/drive/lightning.rs`, a phase after projectiles settle and before senses end                                                            |
| NPC advice       | Air, roof, wetness, warmth                  | One line in their surroundings, shelter offer                     | `npc/decide/prepare.rs`, `capture/npc_candidates`                                                                                                    |
| Player view      | `local_weather(place)`                      | `clock.weather`                                                   | `capture/player.rs`, `player_view`                                                                                                                   |

**Bodies, step by step.**

1. At a grid point, take every living person who carries both attributes. Players and NPCs qualify, sleepers included. Animals, the dead and absent players do not.
2. Collect lit fires once. For each person find the nearest within reach, and measure `roof_over` at their feet with half a body width.
3. Read both attributes as shares of their installed range, call `weathered`, scale back and write only what changed, through `apply_ordinary_rate`.
4. Statuses and private notices follow from the attributes at the end of the same slice. No other code decides who is cold.

`weathered` snaps warmth to its goal once within a thousandth, so settled people cause no writes. A write makes the slice run its complete endpoint, and the grid bounds that to once every two real seconds.

**Cold can never kill.** Cold and Freezing drain energy only while energy is above 10 percent, because an exhausted person loses health. Rest restores more than either drains.

**Strikes, step by step.**

1. The driver lands exactly on `flash.at`. The strike belongs to the half-open interval (previous time, new time], in the same commit that moves the clock. A reload exactly at the strike cannot replay it, and nothing extra is saved.
2. Flush pending rates first, so health is current.
3. Find bodies within reach of the tree's foot. Skip anyone with a roof over at least half of them. Harm is `strike_harm × maximum health`, limited so that the authored share always remains.
4. Record one event at the tree. Trees are map scenery with no entity to be the source, so witnesses are found by sight of a point, as a passing projectile already does it, and named explicitly. The point is halfway up the tree: over low walls, yet in view for someone standing beside it in fog. Seeing a strike opens no model decision.
5. The warning is a private event at `flash.at − warning` for people inside the reach whom no roof protects, giving NPCs a reason to move. Being hurt is a second event, for that person and anyone who sees them. Each may open one model decision for an NPC it concerns. Sleepers get no warning. Being hurt ends whatever the world says an injury ends, so it wakes them through the same `interruptOn` rule as an attack, before the event, and they learn what happened.

**NPC wake cost.** The warmth attribute has two notice bands. Entering a colder band is a reason to reconsider. Freezing repeats at most every 21,600 game seconds, six real minutes. Rain starting, snow, thunder and being wet open no model call. Wetness and warmth move in small steps for hours, so their raw values never discard an answer already paid for. A new band does.

### Player view

`clock.weather` is resent only when a stretch or label changes. The view's `vision` and `hearing` sections also change with weather, and each is sent whole on its own instead of forcing a full view. The hearing floor shown is rounded up to a whole decibel, so a freshening wind does not resend it every moment:

```json
{
  "label": "Steady rain",
  "from": {
    "at": 28800,
    "cloud": 0.97,
    "rain": 0.55,
    "snow": 0,
    "temperature": 11,
    "wind": 4,
    "windFrom": 212.4,
    "gust": 0.25,
    "fog": 0.2,
    "storm": 0,
    "sight": 0.87,
    "groundWet": 1,
    "snowCentimetres": 0
  },
  "to": { "at": 30600, "…": "the same fields" },
  "lightning": [
    { "kind": "distant", "id": 48, "at": 29011.2, "power": 0.7, "bearing": 141.2, "metres": 2300 },
    {
      "kind": "strike",
      "id": 49,
      "at": 29600.4,
      "warnsAt": 29120.4,
      "power": 0.9,
      "x": 12.5,
      "y": 4.1,
      "z": -30.2,
      "height": 9.2
    }
  ],
  "scorches": [{ "id": 12, "at": 9000.1, "until": 268200.1, "x": 40, "y": 3, "z": 8 }]
}
```

While a strike's warning is running, a player whom it would tell also gets `warning`: the world's own words about it, for as long as they stand in reach. Everything else here is the same for every player.

Angles are compass degrees, 0 north and 90 east, and `windFrom` may pass 360 so that both ends blend the short way. North is negative z in the world's coordinates; check it against the map's compass before use. `lightning` covers one period before the stretch, for displays that lag, and one warning after it. Lightning positions are public because the whole region sees them. They reach a client up to a stretch early, and `scorches` can hold a strike that has not fallen yet, so a client draws nothing before its `at`. The world seed is never sent, because it would tell a client all future weather. A new world still starts from one default seed in the public source, so an operator who wants unpredictable weather sets another.

## Unreal client

All weather state is presentation. Losing it changes nothing in the world.

### Files

| File (under `apps/unreal`)                                  | Owns                                                                                                             |
| ----------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `Source/OpenLegend/Private/OpenLegendWeather.{h,cpp}`       | Reads `clock.weather`, plays the stretch, owns the wind and travel accumulators, writes the shared shader values |
| `Source/OpenLegend/Private/OpenLegendPrecipitation.{h,cpp}` | The falling mesh, splashes and drips                                                                             |
| `Source/OpenLegend/Private/OpenLegendShelterMap.{h,cpp}`    | The top-down height picture and its refresh                                                                      |
| `Source/OpenLegend/Private/OpenLegendSnowTrail.{h,cpp}`     | The trail picture around the player                                                                              |
| `Source/OpenLegend/Private/OpenLegendLightning.{h,cpp}`     | Bolt shapes, the light at a strike, warning, scorch and the flash limiter                                        |
| `Source/OpenLegend/Private/OpenLegendWeatherSound.{h,cpp}`  | Rain, wind and thunder synthesis                                                                                 |
| `Source/OpenLegend/Private/OpenLegendSceneSky.cpp`          | Sky, sun, cloud, fog, mist, the flash light, and wet or snow on people and animals                               |
| `tools/WeatherSurface.ush`, `tools/WeatherFall.ush`         | Wet, puddle, snow, wind and falling functions used by every generated material                                   |
| `tools/import_current_art.py`                               | Creates the shared values, the two pictures and the weather materials, and adds the shared functions to surfaces |

### Displayed weather

The component keeps the last stretch and evaluates it at the displayed clock. Outside the stretch it holds the nearest end. When a new stretch disagrees with what is on screen, for example after a creator changes the climate, it eases over two real seconds. A development command `ol.Weather` overrides any field for look development, next to the existing daylight preview.

**Accumulate, never multiply.** Cloud, rain, snow and gust offsets are added up from speed × real seconds, wrapped, and stop while the game is paused. Speed × clock would jump whenever speed changes, and game seconds run 60 times too fast for wind.

### Shared shader values

One Material Parameter Collection, `/Game/CurrentArt/Presentation/Weather`. A material can read at most two collections, so nothing else gets a collection of its own. Positions are Unreal centimetres.

| Vector        | R                           | G                                                | B              | A                              |
| ------------- | --------------------------- | ------------------------------------------------ | -------------- | ------------------------------ |
| `Sky`         | Rain 0–1                    | Snowfall 0–1                                     | Fog 0–1        | Storm 0–1                      |
| `Ground`      | Wetness 0–1                 | Snow cover 0–1                                   | Snow depth, cm | Puddle level 0–1               |
| `Wind`        | Direction x, toward         | Direction y, toward                              | Speed, m/s     | Gustiness 0–1                  |
| `Gust`        | Travel x, cm                | Travel y, cm                                     | Gust clock, s  | Motion 0–1 (reduce motion)     |
| `ShelterArea` | Corner x, cm                | Corner y, cm                                     | 1 / size       | 1 when the picture is valid    |
| `ShelterSpan` | Height looked down from, cm | −1, because the picture stores distance below it | Texel size, cm | 1 while the weather clock runs |
| `TrailArea`   | Center x                    | Center y                                         | 1 / size       | 1 when the picture is valid    |

A collection cannot hold textures. `ShelterHeight` and `SnowTrail` are fixed render-target assets beside it. Every material refers to them by asset, and code redraws their contents.

### Sky and light

`UpdateDaylight` keeps computing the clear-weather sky from the hour. Weather then blends each result toward an overcast version: sunlight falls and whitens with cloud, ambient light cools and dims less than sunlight, shadows soften, fog density and color follow fog, rain and snow. The clouds are the engine's stock material driven by coverage, density, type and storm parameters. The ambient cubemap is fixed, so its strength is set by hand. The sky never uses an extra capture per frame.

**The cloud shadow map is kept small.** The engine redraws it every frame. At its default size, 150 km each way, it took a quarter of the frame before weather existed too. It now reaches 37.5 km with a quarter of the pixels a side, which keeps the usual 600 m per pixel. Under broken cloud it narrows to 10 km at full resolution, about 40 m per pixel, so a patch of shade has an edge that can be seen to pass.

**Mist is measured from the player, not the camera.** The usual camera is high and orthographic, so ordinary fog would grey the whole frame evenly. One post-process material, `WeatherMist`, hides things by their distance from the player's eye. That distance is the player's clear-air sight range times the server's `sight` share, so the picture hides about what the server hides. The radius in the `vision` section is already shortened by weather, so the client first divides it by the share for that view. Ordinary height fog stays for low cameras. Something that rises between the camera and the player, such as a treetop, stands in front of the mist, so it gets the mist of the ground seen around it.

A flash lights the whole ground through one shadowed directional light that the scene owns. Bolts add only a small light at the foot of a strike.

### Falling rain and snow

One mesh of small quads follows the camera's position and never its rotation. The material gives each quad a place in the world, adds the accumulated fall and wraps it into a box around the camera. Quads beneath the shelter picture vanish. Rain, snow, far curtains, splashes, drips and ground snow are sections of that one mesh and differ in length, speed, flutter and color. Sleet is rain and snow together, each at its own speed. Far curtains are a few large soft sheets. Splashes sit at the shelter picture's height, so drops land on roofs and on open ground alike. All of it is drawn after the engine smooths the picture over several frames, which would fade and double quick streaks. Nothing tests depth that late, so the material fades out what lies behind something. Lightning brightens the drops by the same limited amount as the land.

### Shelter picture

One orthographic depth capture of terrain, structures and scenery looks straight down over the whole map at 2048 pixels, about 6 cm each on the 128 m map. Leaves are left out so woods still get wet. It is redrawn when geometry changes and at no other time. People, animals and loose items never appear in it.

### Surfaces

`WeatherSurface.ush` has four functions: shelter at a point, wet response, snow response and wind. Wet response follows [Lagarde's porosity model](../research/weather/unreal-rendering.md#wet-surfaces-and-puddles). Snow response uses the upward normal, a noise threshold and shelter. That leaves every steep side clean, and one film of water per surface looks like plastic. [WX27 and WX28](../maintainers/weather.md#realism) replace both. Each surface chooses its own porosity and how much snow it holds. Bark, leaves, stone, cloth and skin never share one response. The engine searches the picture for reflections on everything smoother than 0.6. On wet ground that cost more than the rain itself, and from the usual high camera it smeared a person at a puddle into a brown block. `AOpenLegendScene::ShowMist` therefore lowers the limit to 0.3 as the ground gets wet. Only the river is smoother than that, so it keeps its reflections, and puddles only shine. The sun itself shines less on wet ground, because a camera without perspective sees all level ground mirror it at once around noon, and wet earth then looked paler than dry. Turf never counts as a puddle. Surfaces look the same at every quality level, and rings thinner than a pixel fade out. Effects quality instead thins the falling quads. The lowest level drops splashes and drips, and the two lowest drop far curtains and blowing ground snow.

**People, animals and things** keep the materials of their own model files. One thin overlay, `WeatherCoat`, darkens and glosses them in rain and dusts them with snow. The client raises each figure's share while rain or snow reaches it in the open and lowers it under a roof or afterwards, using the same roof traces as sound, twice a second. Dry figures carry no overlay and cost nothing. Barrels, targets, dropped items, scanned rocks and the dead wear the same coat, but take their share from the wet or snow on the ground around them. Each rock carries the height of the river's surface, so the coat ends at the water. Leafy bushes go without, because the coat would fill the gaps between their leaves. This is a look only. How wet a person really is belongs to the server, and garments built by the wardrobe keep following the server's Wet status.

### Snow trails

A 1024-pixel picture covers 40 m around the player and scrolls in whole texels. Each drawn person or animal that moves on snow stamps a soft hollow with a raised rim for every stride, also when one slow frame carries it over several. Falling snow fades it. The terrain uses it for color and slope, so a track is shaded and the ground itself stays level. Trails exist only on this client, are never sent to the server and are never evidence, matching [the feature](../features/weather/living-with-weather.md#snow-and-wet-ground).

### Lightning and thunder

A bolt is built by repeatedly splitting a line and pushing the midpoint sideways, seeded by the flash ID so every client draws the same bolt. It is drawn as camera-facing strips for a third of a second. One curve drives the bolt, light and cloud glow. The limiter allows two flash starts in any second across everything. A flash that would break the limit still draws its bolt, without screen light. Soft flashes keep the bolt and remove the screen-wide change.

A strike's warning glows and sparks at the tree from `warnsAt`. The words in `warning` show near the top of the screen until the danger has passed, also while the player types, and above the window while they read a menu, because the Events list that keeps them is usually closed. The mark is pale bare wood between charred edges, since black on dark wet bark cannot be seen, and it fades over the second half of its time. Smoke rises over the crown, because the usual camera cannot see the foot of a tree. Thunder is scheduled at distance ÷ 343 m/s after the flash in unpaused real seconds.

### Sound

One synthesizer component generates everything on the audio thread through an `ISoundGenerator`: a rain bed plus random single drops, filtered wind noise that follows the same gust as the grass, and thunder made of cracks, a fading rumble and a low layer. The game thread sends plain target values. The audio thread smooths them. It never allocates, locks or reads game objects. Roof cover comes from five short traces straight up around the player, about three times a second.

### Interface

The time display shows the label and rounded temperature. Settings gain lightning flashes (full or soft) and weather volume, and the existing reduce-motion choice sets `Gust.a`. Wet, Cold and Freezing arrive through the existing status row.

## Performance

| Work                                  | Budget                                   | Why it holds                                                                      |
| ------------------------------------- | ---------------------------------------- | --------------------------------------------------------------------------------- |
| Reading the air                       | Under 2 µs, a few times per slice        | Three day lookups and nine interpolations                                         |
| One shared stretch                    | Under 1 ms, once per half game hour      | At most 1,488 replay steps plus lightning scan, cached for all viewers            |
| Body step for 100 people              | Under 0.2 ms, once per two real seconds  | One pass, fires collected once, roofs pruned by rectangle                         |
| Player updates                        | No bytes between stretches               | Ends are sent, not the changing middle                                            |
| Weather drawing at High, Apple M1 Pro | 2 ms of graphics time beyond a clear day | Existing [60 fps target](../performance.md). One mesh each for rain and splashes. |
| Shelter picture                       | Redrawn only when geometry changes       | —                                                                                 |
| Weather sound                         | Under 2 percent of one processor core    | One generator, about 40 active drops                                              |

These are targets until the [tracker](../maintainers/weather.md) records a measurement.

## Experiments

These choices are uncertain. Each stays marked as an experiment until it has a **Before | After** result, and each has a simple fallback. [Measurements](../maintainers/weather.md#measurements) holds the results. WE1 to WE5 passed. WE6 needs a person to listen.

| ID  | Question                                                 | Compare                                                                     | Keep if                                                         | Otherwise                                    |
| --- | -------------------------------------------------------- | --------------------------------------------------------------------------- | --------------------------------------------------------------- | -------------------------------------------- |
| WE1 | Does the 120-second grid slow long unattended stretches? | Advance one game day with and without a climate                             | Under 10 percent more server time                               | Lengthen the grid while no player is present |
| WE2 | Does weather drawing fit the graphics budget?            | Clear, light rain, downpour, blizzard at High on the M1 Pro                 | 2 ms or less                                                    | Fewer quads, then fewer curtain layers       |
| WE3 | Do streaks survive anti-aliasing?                        | Responsive AA against drawing after motion blur                             | Streaks read against bright sky and dark woods, no jagged roofs | The other option                             |
| WE4 | Do snow tracks read from the usual camera?               | The same walk with and without tracks, at normal camera height              | A viewer can point to the tracks                                | Remove them                                  |
| WE5 | Are flashes within the limit?                            | Flash analyzer over ten minutes of peak storm, both settings, day and night | No failure                                                      | Lower peak, longer rise                      |
| WE6 | Does synthesized thunder convince?                       | Listening on headphones and laptop speakers                                 | Listeners place it near or far correctly                        | Licensed recordings, already recommended     |

## Delivery order

Each step leaves the game working. Tasks and status are in [WX](../maintainers/weather.md).

1. Climate, stretch and deadlines on the server, replacing daily rain.
2. Bodies, statuses, wading, fires.
3. Hearing, sight, strikes, NPC advice.
4. Client weather state, sky and shared values.
5. Precipitation, shelter picture and surfaces.
6. Lightning, sound, interface and settings.
7. Snow trails.
8. Experiments, balance and review.

## Alternatives rejected

- **Saving weather state.** It would need saves, repair and migration to hold something a formula answers exactly.
- **Random weather with chances per hour.** It gives long unlucky runs. A shuffled set promises the balance.
- **Weather regions.** One place is small enough to share one sky. The climate record can gain regions later without changing consumers, because they already ask by place.
- **A server ground grid for snow.** Snow depth is one number for open ground, and roofs are geometry both sides know. A grid would only serve tracks as evidence, which [needs design](../maintainers/weather.md#wx20--tracks-as-evidence).
- **Paid sky and weather packs.** The engine's own sky covers the need, and a pack would own the clock, sky and post-processing that this game already owns.
- **Niagara for rain.** Rain needs no memory between frames, and the art pipeline cannot yet build Niagara assets unattended.

## Open questions

| Question                                          | Status        | Decision needed                                                                                                  |
| ------------------------------------------------- | ------------- | ---------------------------------------------------------------------------------------------------------------- |
| Is the balance of days and cold right?            | Awaiting play | Tune [climate.yaml](../../packages/domain/src/worlds/base/config/first-playable/climate.yaml) after a full cycle |
| Should real thunder recordings replace synthesis? | Awaiting WE6  | Developer chooses a licensed source                                                                              |

## Maintained records

- Tasks and measurements: [WX](../maintainers/weather.md). Limits: [WL](../limits/weather.md).
- Design disposition: the weather part of [ND08](../maintainers/needs-design.md#nd08--material-weather-heat-and-fire-interactions-beyond-campfires).
- Reused owners: [shelter geometry](editable-shelters-tech-design.md), [status effects](../status-effects.md), [saves](../save-and-load.md), [time](../maintainers/simulation-time.md), [hearing](../hearing-and-speech.md).

## Project resync

**Last resync** December 26, 2026. Written so that someone with no other context can continue.

**Agreed outcome.** Complete weather for the bundled world: changing sky, rain, snow, wind, fog, thunderstorms, survivable effects on people, fires, hearing and sight, and full Unreal picture and sound. Developer chose survivable effects, occasional cold spells, and strikes that rarely hurt. On December 26 Developer added the next goal: make weather and the ground it falls on as realistic as possible, at reasonable speed and with sound code.

### Current state and next action

| Part            | State                                                                                                                                                                                                                                                                                             |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Server          | Done and measured. No known faults                                                                                                                                                                                                                                                                |
| Client          | Works in play. Snow on sides, wet ground and dry ground look fake: [WX27 to WX30](../maintainers/weather.md#realism), **next**, not started                                                                                                                                                       |
| Sound           | Built, never heard by a person: [WE6](#experiments)                                                                                                                                                                                                                                               |
| Balance         | Waits for a person to play the 14-day cycle: [WX19](../maintainers/weather.md#delivery). In a week without a fire the player is Freezing from day 5 about 14:00 to day 7 about 07:00, and no NPC lit one                                                                                          |
| Real AI choices | NPCs are offered real roofs and fires. Whether a live model picks them sensibly is untested, because the runs spent nothing on AI                                                                                                                                                                 |
| Branch          | Continue on `weather-realism`, checked out at `/Volumes/OLWeather0449/checkout`. It starts from the end of `claude/kind-darwin-06c6c8`, which left `0449f1963`. Nothing is pushed or merged                                                                                                       |
| Newer `main`    | `30d9eacbc` adds felling, stone walls and workshops. A trial merge on December 26 conflicts in 24 files. The large ones are `import_current_art.py` (289 lines), `OpenLegendScene.h` (147), `packages/protocol/src/index.ts` (80) and `OpenLegendScenery.cpp` (42). The rest are a few lines each |

**Work order for the look.** First the reflection and roughness steps of WX28. They need only shader edits and are the strongest cause of the plastic look: wet ground reflects about twice as much sky as real water. Then the relief and litter of WX29, then WX27, then WX30. One visible change at a time, each with **Before | After** from the same views.

**Merge `main` after this work, not before.** The build folder on the drive holds art imported before `main` gained felling and workshops, so a merged checkout needs a full new import first. Until then keep new shader code in `WeatherSurface.ush` or a new `.ush` file, and new ground pieces in a file of their own. That keeps the merge from growing.

### Learnings so far

**The picture**

- The usual camera looks steeply down and shows no sky, so an effect that only changes the sky is invisible in ordinary play. It has no perspective either, so all level ground mirrors the sun or sky at once. That is why one constant roughness reads as plastic, and why the sun now shines less on wet ground.
- Judge the finished picture before any number. Several faults that all numbers passed were obvious at a glance: a person drawn as a brown block in a puddle, streaks with two ghosts, black shapes around dry plants, a scar nobody could see.
- Anything thinner than two pixels breaks into dots or crawls. Fine rings and grain fade with distance.
- Rain and snow are drawn after the engine smooths the picture over several frames. Before that, they lost half their strength in motion and looked right only when paused. **Always check moving things with the game running.**
- Snow is kept darker than real snow (0.57, 0.62, 0.70), because the game's exposure is fixed and flakes must still show against it.
- Below roughness 0.3 the engine searches the picture for reflections. On wet ground that cost 5.3 ms, more than the rain.
- Cloud shadows cost a quarter of each frame until their map was made small. Measure before blaming weather: smoothing alone takes 28 ms and the game runs at 10 to 14 frames a second on this Mac on a clear day too.
- Three surface paths exist: `OLGroundWeather`, `OLBarkWeather` and leaves, and the `OLCoat` overlay for people, animals and props. A change to one leaves the others as they were.
- Metal allows 16 samplers and the ground uses all of them. Weather pictures are read with `Load`. A new ground texture must share a sampler or replace something.
- `OLDry` returns early on a dry day so that a clear day costs and looks as before. Changes to dry ground belong in `OutdoorSurface.ush`, not in the weather file.
- `OpenLegendGust` exists twice, in `WeatherSurface.ush` and `OpenLegendWeather.cpp`. Change both. Its waves and the shared clock must keep wrapping without a jump.

**The engine**

- The game clock runs 60 times real time, so gusts and thunder use real seconds.
- The stock cloud material's coverage range is narrow and negative values are normal. The ambient cubemap does not darken by itself. A material reads at most two collections.
- Terrain, rocks and walls are procedural meshes: no Nanite, no distance field, no virtual texture, and a ray misses the 19 of 25 ground pieces built as sloped solids unless it tests simple shapes. The project also has Lumen, Nanite and automatic exposure off.
- A client in the background makes no sound.
- The hearing and sight guides ignore slopes and roofs. That predates weather and is its own [gap](../maintainers/weather.md).

**The tools**

- One local Unreal client at a time, always in the background. `play.py` waits its turn. Never close another session's client, cache server, database or drive.
- Editing one shared file must not rebuild everything. `build.sh` puts back the shared header settings that Unreal rewrites, skips its last Xcode step, and copies files only when their content changed. Without that each C++ build took about 20 minutes on a busy Mac.
- Use the private Zen cache in `env.sh`. The default one shut down another session's cache server.
- A world cannot be edited by hand. The server refuses rules that differ from the ones it saved. Make a fresh one with `world-weather.sh`.
- The server gives a database query 5 seconds and then fails to start on a busy Mac (`E57014`). `film.sh` retries. `patient.sh` makes a copy without that limit, for pictures only and never for timing.
- A Lab copy of a world fails with 503 unless the database has the synced art catalogue.
- The game shows nothing until graphics pipelines compile. For pictures the scripts turn that off. `timing.sh` leaves it on, because a stutter would spoil the numbers.
- `ol.camera reset` pulls back further than the first view of a session, so reset before every "usual" picture.
- The internal disk is nearly full (10.7 GB free on December 26) and Unreal's memory overflow grows there. Pictures and timings refuse to start below 8 GB. If the disk runs out, stop and tell Developer.
- Local `.env` points at a plain-HTTP server on port 3210, while the Rust server accepts only HTTPS for a real sign-in. The scripts use local mode instead.
- Unreal itself sometimes crashes at start inside its memory tracker on this Mac. `main` records it since `c228ea3b7`. Start again.
- `regenerate_art.py` calls the importer's builders by name. `main` renamed `make_fire_materials` to `make_noise_materials` and added more, so its `GROUPS` need an update after a merge.

### How to change and check the look

Everything heavy lives on the drive `/Volumes/OLWeather0449`. If it is missing, open `/Volumes/Extreme SSD 1/openlegend-weather-0449f1963/OLWeather0449.sparseimage`. The same scripts are in S3 as the [tools release](../../art-direction/studies/2026-12-26-weather/README.md#get-the-files). On December 26 a fresh world, the game and a ground shader rebuild (2 minutes 15 seconds) all worked from that checkout. A C++ build from it was not tried.

```sh
export REPO=/Volumes/OLWeather0449/checkout          # Always set it. The default is the first, retired worktree.
source /Volumes/OLWeather0449/tools/env.sh
(cd $REPO && pnpm install --frozen-lockfile)         # Only in a new checkout.

$OLW/tools/build.sh art terrain                      # After a shader or material edit. Groups are in regenerate_art.py.
$OLW/tools/build.sh cpp                              # After a C++ edit.
$OLW/tools/build.sh editor && $OLW/tools/build.sh cook   # After adding or removing an asset.

$OLW/tools/world-weather.sh NAME                     # A fresh world, in the background. Use a new NAME each time.
grep -o "ol_weather_[0-9a-f]*" $OLW/logs/world-NAME.log | head -1    # Its database.
WORLD=NAME $OLW/tools/take.sh defects DATABASE $OLW/app/Mac/OpenLegend.app $OLW/server-patient/final-3
echo q > $OLW/run/NAME.in                            # Stops the world and drops its database.
```

- `take.sh NAME` runs `tools/scripts/NAME.txt` and writes to `frames/NAME`. `defects` and `bark` hold the 24 fixed views. A take needs about three minutes and writes over the last one. For each new build, copy the script under a new name and change the folder inside it.
- `timing.sh NAME APP WORLD DATABASE` times rain, blizzard, lying snow and wet ground in sun, each against the clear spells on both sides of it. It waits for a calm Mac, prints milliseconds and keeps them in `frames/timing-NAME`. To judge a change, time `build-1600` and the new build one after the other in the same world. The older `gpu_round.sh` no longer runs, because the database of its world is gone.
- `upload.sh FOLDER ASSET_ID "TITLE" INDEX` keeps a finished folder of our own pictures privately in S3 and writes the index that belongs in Git. Run it again after an interruption. If the sign-in has expired, keep the folder on the drive and upload it later.
- [`ol.Weather`](#displayed-weather) sets any weather, `ol.timeofday HOUR` the light, and `ol.camera YAW PITCH DISTANCE HEIGHT FOV` a low view of the player.
- `/Volumes/OLWeather0449/app/build-1600/OpenLegend.app` is the build Developer saw. Keep it for **Before**.

### References in use

- [Evidence in S3](../../art-direction/studies/2026-12-26-weather/README.md): pictures, films, sounds, timings and tools, with the command that restores them.
- Research: [snow on sides](../research/weather/unreal-rendering.md#snow-on-sides-edges-and-bases), [wet surfaces](../research/weather/unreal-rendering.md#wet-surfaces-without-a-plastic-look), [ground relief](../research/weather/unreal-rendering.md#ground-relief-and-scatter), [reference pictures](../research/weather/reference-pictures.md).
- Results: [tracker](../maintainers/weather.md#measurements). Fixed faults and their causes: [December 25](../changelog/detailed/2026-12-25.md).
- [Client guide](../../apps/unreal/README.md) for the project's own background driver and rules.
