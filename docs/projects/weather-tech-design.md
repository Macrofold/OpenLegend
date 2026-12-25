# Weather — technical design

| Status      | Current progress                                                                                 | Last updated |
| ----------- | ------------------------------------------------------------------------------------------------ | ------------ |
| In progress | Design complete. Server climate written. Delivery is tracked in [WX](../maintainers/weather.md). | 2026-12-25   |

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

| File                                                                                     | Owns                                                                    |
| ---------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| [climate.yaml](../../packages/domain/src/worlds/base/config/first-playable/climate.yaml) | Every number and word                                                   |
| [climate.ts](../../packages/domain/src/climate.ts)                                       | The authored shape, and references that must exist                      |
| [climate.rs](../../native/simulation/src/climate.rs)                                     | Installing one climate and checking its ranges                          |
| [climate/timeline.rs](../../native/simulation/src/climate/timeline.rs)                   | Which day it is, and the air at any moment                              |
| [climate/ground.rs](../../native/simulation/src/climate/ground.rs)                       | Ground wetness and snow depth, replayed from recent weather             |
| [climate/lightning.rs](../../native/simulation/src/climate/lightning.rs)                 | Where and when flashes fall                                             |
| [climate/effects.rs](../../native/simulation/src/climate/effects.rs)                     | The arithmetic from air to body, fire, ear and eye                      |
| [climate/span.rs](../../native/simulation/src/climate/span.rs)                           | The stretch sent to players                                             |
| [weather.rs](../../native/simulation/src/weather.rs)                                     | Joining climate, a creator's local shower and roofs for one world state |

### Authored climate

`world.climate` holds one definition, stored as the single `config_climate` record. It replaced the per-map daily rain window. A world without the record has no weather, and every consumer then behaves as if the sky did not exist.

The definition names its days as lists of keyframes. Conditions change evenly between keyframes, including across midnight. TypeScript checks the shape and that every named day exists. Rust checks numeric ranges because Rust does the arithmetic. Local time uses the existing `clockOffsetHours`.

**Chance** comes from SplitMix64 over the world seed, a purpose and an index. Two purposes never share a stream, so changing lightning cannot change tomorrow's rain. The cycle is dealt with a Fisher–Yates shuffle whose rolls come from the round number.

### Reading the air

`SimulationState::air()` returns the current `Air`. Read it once per batch and pass it down. `air_over(air, place)` adds a creator's local shower. `weather_at(t)` is the time-slice reading and also carries the rain that wets materials and the next exact deadline.

**Deadlines.** `weather_deadline(t)` is the next 120-second grid point, strike or warning. The time driver includes it beside its other absolute deadlines and lands on it exactly. This is what makes results independent of how the server divided the time between.

### Ground memory

`ground_at` replays half-hour steps from at most 30 days back, starting from dry ground. The answer depends only on the time asked about. It runs once per stretch, because the finished stretch is cached and shared by every viewer.

### Consumers

| Consumer         | Reads                                       | Writes                                         | Owner to change                                                                                                         |
| ---------------- | ------------------------------------------- | ---------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Materials        | `weather_at().incident`                     | Existing moisture                              | None. Snow wets at the authored share.                                                                                  |
| Bodies           | `weathered(air, surroundings, before, 120)` | Wetness and warmth attributes                  | New `execution/exposure.rs`, called where the time driver settles material exposure                                     |
| Wading           | Existing ground wetness rate                | The same wetness attribute                     | `execution/body.rs::apply_ground_wetness`. The old `LivingBody.conditions.wetness` is deleted, so there is one wetness. |
| Statuses         | The two attributes                          | —                                              | `status-effects.yaml`: Wet, Cold, Freezing                                                                              |
| Fires            | `fire_burn(air, roofed)`                    | Existing fuel                                  | The one place that turns fuel and time into burning, shared by the forecast and the settlement                          |
| Hearing          | `background_db(air, still, roofed)`         | —                                              | `reception/sound.rs::hearing_floor`, per listener                                                                       |
| Sight            | `sight_share(t)`                            | —                                              | `reception/sensors.rs::vision_parameters`, one factor for everyone                                                      |
| Lightning strike | `strikes(from, to)`, `strike_harm(metres)`  | Health through `HealthChangeCursor`, one event | New phase in the time driver after projectiles settle and before senses end                                             |
| NPC advice       | Air, roof, wetness, warmth                  | One line in their surroundings, shelter offer  | `npc/decide/prepare.rs`, `capture/npc_candidates`                                                                       |
| Player view      | `local_weather(place)`                      | `clock.weather`                                | `capture/player.rs`, `player_view`                                                                                      |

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
4. Record one event at the tree. Trees are map scenery with no entity to be the source, so witnesses are found by sight of a point, as a passing projectile already does it, and named explicitly.
5. The warning is a private event at `flash.at − warning` for people inside the reach, giving NPCs a reason to move. It is addressed to them, so it may open one model decision each.

**NPC wake cost.** The warmth attribute has two notice bands. Entering a colder band is a reason to reconsider. Freezing repeats at most every 21,600 game seconds, six real minutes. Rain starting, snow, thunder and being wet open no model call.

### Player view

`clock.weather` is resent only when a stretch or label changes:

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
  "scorches": [{ "id": 12, "at": 9000.1, "x": 40, "y": 3, "z": 8 }]
}
```

Angles are compass degrees, 0 north and 90 east, and `windFrom` may pass 360 so that both ends blend the short way. North is negative z in the world's coordinates; check it against the map's compass before use. `lightning` covers one period before the stretch, for displays that lag, and one warning after it. Lightning positions are public because the whole region sees them.

## Unreal client

All weather state is presentation. Losing it changes nothing in the world.

### Files

| File (under `apps/unreal`)                                  | Owns                                                                                                             |
| ----------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `Source/OpenLegend/Private/OpenLegendWeather.{h,cpp}`       | Reads `clock.weather`, plays the stretch, owns the wind and travel accumulators, writes the shared shader values |
| `Source/OpenLegend/Private/OpenLegendPrecipitation.{h,cpp}` | The falling mesh, splashes and drips                                                                             |
| `Source/OpenLegend/Private/OpenLegendShelterMap.{h,cpp}`    | The top-down height picture and its refresh                                                                      |
| `Source/OpenLegend/Private/OpenLegendSnowTrail.{h,cpp}`     | The trail picture around the player                                                                              |
| `Source/OpenLegend/Private/OpenLegendLightning.{h,cpp}`     | Bolt shapes, flash light, warning, scorch and the flash limiter                                                  |
| `Source/OpenLegend/Private/OpenLegendWeatherSound.{h,cpp}`  | Rain, wind and thunder synthesis                                                                                 |
| `Source/OpenLegend/Private/OpenLegendScene.cpp`             | Sky, sun, cloud and fog, by blending weather into `UpdateDaylight`                                               |
| `tools/WeatherSurface.ush`, `tools/WeatherFall.ush`         | Wet, puddle, snow, wind and falling functions used by every generated material                                   |
| `tools/import_current_art.py`                               | Creates the shared values, the two pictures and the weather materials, and adds the shared functions to surfaces |

### Displayed weather

The component keeps the last stretch and evaluates it at the displayed clock. Outside the stretch it holds the nearest end. When a new stretch disagrees with what is on screen, for example after a creator changes the climate, it eases over two real seconds. A development command `ol.Weather` overrides any field for look development, next to the existing daylight preview.

**Accumulate, never multiply.** Cloud, rain, snow and gust offsets are added up from speed × real seconds, wrapped, and stop while the game is paused. Speed × clock would jump whenever speed changes, and game seconds run 60 times too fast for wind.

### Shared shader values

One Material Parameter Collection, `/Game/CurrentArt/Presentation/Weather`. A material can read at most two collections, so nothing else gets a collection of its own. Positions are Unreal centimetres.

| Vector        | R                   | G                   | B              | A                           |
| ------------- | ------------------- | ------------------- | -------------- | --------------------------- |
| `Sky`         | Rain 0–1            | Snowfall 0–1        | Fog 0–1        | Storm 0–1                   |
| `Ground`      | Wetness 0–1         | Snow cover 0–1      | Snow depth, cm | Puddle level 0–1            |
| `Wind`        | Direction x, toward | Direction y, toward | Speed, m/s     | Gustiness 0–1               |
| `Gust`        | Travel x, cm        | Travel y, cm        | Gust clock, s  | Motion 0–1 (reduce motion)  |
| `Fall`        | Fallen x, cm        | Fallen y, cm        | Fallen z, cm   | Snow flutter clock, s       |
| `ShelterArea` | Corner x            | Corner y            | 1 / size       | 1 when the picture is valid |
| `ShelterSpan` | Lowest height       | Height range        | Texel size, cm | —                           |
| `TrailArea`   | Center x            | Center y            | 1 / size       | 1 when the picture is valid |

A collection cannot hold textures. `ShelterHeight` and `SnowTrail` are fixed render-target assets beside it. Every material refers to them by asset, and code redraws their contents.

### Sky and light

`UpdateDaylight` keeps computing the clear-weather sky from the hour. Weather then blends each result toward an overcast version: sunlight falls and whitens with cloud, ambient light cools and dims less than sunlight, shadows soften, fog density and color follow fog, rain and snow. The clouds are the engine's stock material driven by coverage, density, type and storm parameters. The ambient cubemap is fixed, so its strength is set by hand. The sky never uses an extra capture per frame.

### Falling rain and snow

One mesh of small quads follows the camera's position and never its rotation. The material gives each quad a place in the world, adds the accumulated fall and wraps it into a box around the camera. Quads beneath the shelter picture vanish. Rain, sleet, snow and hail share the mesh and differ in length, speed, flutter and color. Far curtains are a few large soft sheets. Splashes are a second mesh placed at the shelter picture's height, so drops land on roofs and on open ground alike.

### Shelter picture

One orthographic depth capture of terrain, structures and scenery looks straight down over the whole map at 2048 pixels, about 6 cm each on the 128 m map. Leaves are left out so woods still get wet. It is redrawn when geometry changes and at no other time. People, animals and loose items never appear in it.

### Surfaces

`WeatherSurface.ush` has four functions: shelter at a point, wet response, snow response and wind. Wet response follows [Lagarde's porosity model](../research/weather/unreal-rendering.md#wet-surfaces-and-puddles). Snow response uses the upward normal, a noise threshold and shelter. Each surface chooses its own porosity and how much snow it holds. Bark, leaves, stone, cloth and skin never share one response. The lowest quality level drops puddle ripples and trail relief and keeps darkening, snow cover and shelter.

### Snow trails

A 1024-pixel picture covers 40 m around the player and scrolls in whole texels. Each drawn person or animal that moves on snow stamps a soft hollow with a raised rim. Falling snow fades it. The terrain uses it for color, normal and a small sink. Trails exist only on this client, are never sent to the server and are never evidence, matching [the feature](../features/weather/living-with-weather.md#snow-and-wet-ground).

### Lightning and thunder

A bolt is built by repeatedly splitting a line and pushing the midpoint sideways, seeded by the flash ID so every client draws the same bolt. It is drawn as camera-facing strips for a third of a second. One curve drives the bolt, light and cloud glow. The limiter allows two flash starts in any second across everything. A flash that would break the limit still draws its bolt, without screen light. Soft flashes keep the bolt and remove the screen-wide change.

A strike's warning glows and sparks at the tree from `warnsAt`. Thunder is scheduled at distance ÷ 343 m/s after the flash in unpaused real seconds.

### Sound

One synthesizer component generates everything on the audio thread through an `ISoundGenerator`: a rain bed plus random single drops, filtered wind noise that follows the same gust as the grass, and thunder made of cracks, a fading rumble and a low layer. The game thread sends plain target values. The audio thread smooths them. It never allocates, locks or reads game objects. Roof cover comes from the shelter picture's height at the listener.

### Interface

The time display shows the label and rounded temperature. Settings gain lightning flashes (full or soft) and weather volume, and the existing reduce-motion choice sets `Gust.a`. Wet, Cold and Freezing arrive through the existing status row.

## Performance

| Work                                  | Budget                                   | Why it holds                                                                      |
| ------------------------------------- | ---------------------------------------- | --------------------------------------------------------------------------------- |
| Reading the air                       | Under 2 µs, a few times per slice        | Two day lookups and nine interpolations                                           |
| One shared stretch                    | Under 1 ms, once per half game hour      | 1,440 replay steps plus lightning scan, cached for all viewers                    |
| Body step for 100 people              | Under 0.2 ms, once per two real seconds  | One pass, fires collected once, roofs pruned by rectangle                         |
| Player updates                        | No bytes between stretches               | Ends are sent, not the changing middle                                            |
| Weather drawing at High, Apple M1 Pro | 2 ms of graphics time beyond a clear day | Existing [60 fps target](../performance.md). One mesh each for rain and splashes. |
| Shelter picture                       | Redrawn only when geometry changes       | —                                                                                 |
| Weather sound                         | Under 2 percent of one processor core    | One generator, about 40 active drops                                              |

These are targets until the [tracker](../maintainers/weather.md) records a measurement.

## Experiments

These choices are uncertain. Each stays marked as an experiment until it has a **Before | After** result, and each has a simple fallback.

| ID  | Question                                                 | Compare                                                                     | Keep if                                                         | Otherwise                                    |
| --- | -------------------------------------------------------- | --------------------------------------------------------------------------- | --------------------------------------------------------------- | -------------------------------------------- |
| WE1 | Does the 120-second grid slow long unattended stretches? | Advance one game day with and without a climate                             | Under 10 percent more server time                               | Lengthen the grid while no player is present |
| WE2 | Does weather drawing fit the graphics budget?            | Clear, light rain, downpour, blizzard at High on the M1 Pro                 | 2 ms or less                                                    | Fewer quads, then fewer curtain layers       |
| WE3 | Do streaks survive anti-aliasing?                        | Responsive AA against drawing after motion blur                             | Streaks read against bright sky and dark woods, no jagged roofs | The other option                             |
| WE4 | Does trail relief add anything beyond shading?           | The same tracks with and without sink, at normal camera height              | A viewer can tell them apart                                    | Shading only                                 |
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

**Last resync** December 25, 2026.

**Agreed outcome.** Complete weather for the bundled world: changing sky, rain, snow, wind, fog, thunderstorms, survivable effects on people, fires, hearing and sight, and full Unreal picture and sound. Developer chose survivable effects, occasional cold spells, and strikes that rarely hurt.

**State.** See the [tracker](../maintainers/weather.md). Nothing is pushed.

**Pitfalls.** The usual camera looks down about 45 degrees and shows no sky, so an effect that only changes the sky is invisible in ordinary play. The game clock runs 60 times real time, so gusts and thunder use real seconds. The stock cloud material's coverage range is narrow and negative values are normal. The ambient cubemap does not darken by itself. A material reads at most two collections. Terrain is a procedural mesh with no distance field.
