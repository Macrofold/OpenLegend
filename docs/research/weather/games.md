# How shipped games handle weather

[Weather research](README.md) · [Open Legend's weather specification](../../features/weather/README.md) · [Drawing weather in Unreal Engine](unreal-rendering.md) · [Game dossiers](../../../archive/02-research/game-inspiration/README.md)

This page records how twenty-six released games choose their weather, what it does to players, how players learn what is coming, and what those players and studios said went wrong. It informs decisions. The [specification](../../features/weather/README.md) owns what Open Legend does.

Pages were read on December 24, 2026, mostly through a tool that returns extracted passages. No game was played and no video was watched for this study.

## What the evidence supports

- **Complaints concentrate on weather that takes something away and offers no answer.** Rain that stops climbing in Zelda, a slowdown on every surface in Foxhole and frequent rain with slow drying in Enshrouded each drew criticism or a redesign.
- **Frequency and recovery time matter as much as strength.** Enshrouded made rain rarer and sped up drying within three weeks of shipping it. Valheim players argue about the same penalty depending on whether they think of a fire as five seconds away.
- **Warning turns punishment into a decision.** Rain World, The Long Dark, Sea of Thieves and Death Stranding all show danger before it arrives.
- **The most repeated technical fault in this sample is weather that ignores a roof.** Enshrouded, Valheim and STALKER 2 each shipped a fix for it.
- **No game examined was documented as giving each NPC its own knowledge of the weather.** That part of Open Legend's design has no precedent here to copy or to learn from.

## How to read the evidence

The first letter of each source number is its grade. Follow the number to the page, or look it up in [Sources](#sources).

| Grade | Meaning                                                                                                              |
| ----- | -------------------------------------------------------------------------------------------------------------------- |
| **D** | Developer. The studio's own page or notes, including reposts, or a named developer quoted in an interview.           |
| **C** | Code or game data, published by the community. Close to the real rules, but not released or confirmed by the studio. |
| **W** | Community wiki. Often detailed and usually right, with no guarantee that a number matches the current version.       |
| **G** | Press article or written guide.                                                                                      |
| **P** | Player post. Shows that somebody felt this way. Never shows how many.                                                |
| **S** | Search summary only. The page itself was not opened. Treat it as a lead. No link is given.                           |
| **I** | Our arithmetic or interpretation.                                                                                    |

## Comparison

A name links to the game's full dossier where one exists.

| Game                                                                                                                                                                                                                                                  | How weather is chosen                                                 | Main effect on play                      | Warning                                      | Main complaint, cut or repair                         |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- | ---------------------------------------- | -------------------------------------------- | ----------------------------------------------------- |
| [Valheim](../../../archive/02-research/game-inspiration/dossiers/valheim.md)                                                                                                                                                                          | A weighted roll every 666 seconds, seeded by the world clock [C2][C4] | Being wet slows recovery                 | Little. One weather fades into the next      | Wet too often, with nothing to wear against rain [P1] |
| [Minecraft](../../../archive/02-research/game-inspiration/dossiers/minecraft.md)                                                                                                                                                                      | Two independent random timers for the whole world [W1]                | Monster spawning, fire, crops            | The sky darkens                              | Sleeping every night almost abolished rain [G4]       |
| [Pax Dei](../../../archive/02-research/game-inspiration/dossiers/pax-dei.md)                                                                                                                                                                          | Undocumented                                                          | Appearance, as far as players report     | None found                                   | Players ask for weather that matters [P4]             |
| [Red Dead Redemption 2](../../../archive/02-research/game-inspiration/dossiers/red-dead-redemption-2.md)                                                                                                                                              | By region and time (S), with scripted exceptions (I)                  | Clothing against temperature (S)         | The sky                                      | NPCs warned of cold in hot weather [G6]               |
| [Breath of the Wild](../../../archive/02-research/game-inspiration/dossiers/the-legend-of-zelda-breath-of-the-wild.md) and [Tears of the Kingdom](../../../archive/02-research/game-inspiration/dossiers/the-legend-of-zelda-tears-of-the-kingdom.md) | A table of rates for each of twenty climates [C6]                     | Climbing, fire, lightning                | A forecast strip (S)                         | Rain stops climbing [G8][G9]                          |
| [The Long Dark](../../../archive/02-research/game-inspiration/dossiers/the-long-dark.md)                                                                                                                                                              | Patterns that differ by region [D10]                                  | Body heat, fire, tracks, walking speed   | Cloud, snow, wind, then fog                  | Hard to predict even so [P8]                          |
| [Project Zomboid](../../../archive/02-research/game-inspiration/dossiers/project-zomboid.md)                                                                                                                                                          | Warm, cold and stationary fronts [C9]                                 | Wetness, cold, wind                      | A radio forecast (S)                         | Little evidence found                                 |
| Ghost of Tsushima, Ghost of Yōtei                                                                                                                                                                                                                     | Storms tied to the hero's reputation [G10]                            | Mood. Wind shows the way                 | Sky and wind                                 | Constant storms lose their drama [G10]                |
| [Sea of Thieves](../../../archive/02-research/game-inspiration/dossiers/sea-of-thieves.md)                                                                                                                                                            | One storm on a fixed route around the map [W5]                        | Steering, flooding, lightning            | Seen and heard from far away                 | Too persistent (S)                                    |
| [Don't Starve Together](../../../archive/02-research/game-inspiration/dossiers/dont-starve-together.md)                                                                                                                                               | Moisture that builds up, then empties as rain [W7]                    | Wetness, sanity, spoiled food            | Gradual build-up                             | Not researched                                        |
| Death Stranding 1 and 2                                                                                                                                                                                                                               | Moving zones shown on a map [G12]                                     | Rain wears out cargo                     | Map forecast. Sandstorms seen approaching    | Long waits under shelter (S)                          |
| [Kingdom Come: Deliverance II](../../../archive/02-research/game-inspiration/dossiers/kingdom-come-deliverance-ii.md)                                                                                                                                 | Undocumented                                                          | Unclear                                  | The sky                                      | How rain was implemented [G14]                        |
| [STALKER 2](../../../archive/02-research/game-inspiration/dossiers/stalker-2-heart-of-chornobyl.md)                                                                                                                                                   | Undocumented                                                          | What NPCs hear. Lethal "emission" storms | A message and a marker for the nearest cover | Rain that never ended, fog indoors [D13][D14]         |
| [Crimson Desert](../../../archive/02-research/game-inspiration/dossiers/crimson-desert.md)                                                                                                                                                            | Undocumented                                                          | Cold drains stamina (S)                  | A gauge (S)                                  | Visual noise in rain and puddles [D20]                |
| [Enshrouded](../../../archive/02-research/game-inspiration/dossiers/enshrouded.md)                                                                                                                                                                    | Undocumented                                                          | A long stamina penalty when wet          | A cold meter                                 | Too much rain at first [D15]                          |
| [Outward](../../../archive/02-research/game-inspiration/dossiers/outward.md)                                                                                                                                                                          | By region and season [W9]                                             | Body temperature drifts                  | Status icons                                 | Little evidence found                                 |
| [Rain World](../../../archive/02-research/game-inspiration/dossiers/rain-world.md)                                                                                                                                                                    | A random length of time before lethal rain [W10]                      | Reach shelter or die                     | A staged countdown                           | Not researched                                        |
| Horizon Zero Dawn                                                                                                                                                                                                                                     | Undocumented                                                          | Visibility                               | The sky                                      | Random lightning strikes, removed [D16]               |
| Foxhole                                                                                                                                                                                                                                               | Large circular storms that stay put [W11]                             | Cold, mud, ice, sight                    | Weather stations that players build          | Slowing everyone everywhere, replaced [D18]           |
| Vintage Story                                                                                                                                                                                                                                         | Neighboring regions blended together [W12]                            | Fire, crops, cold                        | The sky                                      | Not researched                                        |

Three more games supply one point each: [Rust](../../../archive/02-research/game-inspiration/dossiers/rust.md), Assassin's Creed Shadows and Grand Theft Auto VI. They appear under [other games](#other-games).

## Game by game

### Valheim

The best numbers come from a fan-made calculator that rebuilds the game's weather in its own code. **They are not Iron Gate's figures.** Its weather data was last updated on September 13, 2026, four days after version 1.0.

- **Choosing.** Every 666 seconds one roll, seeded by the period number, picks from each region's weighted list. A game day is 1,800 seconds, so weather ignores time of day. The world starts with 2,040 seconds of thunderstorm [C2][C3][C4]. A mod author describes the same idea: everyone gets the same weather because the seed comes from the world clock [C5].
- **Balance.** Meadows, where everyone starts, weighs clear weather 25 against 1 each for rain, light rain, mist and thunderstorm [C2]. That is wet about 10 percent of the time, or one wet period in every 107 minutes on average (I). Black Forest is about 9 percent wet and Ocean 21 percent (I). Swamp always rains.
- **Wind.** Four layers of random change, over 1,000, 500, 250 and 125 seconds, then limited by the current weather: 0.1–0.6 of full strength when clear, 0.8–1 in a storm [C2][C3].
- **Being wet.** It lasts two minutes after the last soaking, cuts health recovery by 25 percent and stamina recovery by 15 percent, and prevents sleep. A fire dries someone about ten times faster [G1][G2]. Freezing on mountains stops health recovery and removes one health each second [G2].
- **Buildings.** Rain never takes an exposed piece below half its durability, and a roof prevents the damage [G2]. Version 1.0 added snow that loads roofs and can bring down ceilings, deep snow that must be cleared before building, and a snow shovel. October's patch 1.0.21 stopped storms blowing inside houses [G2]. Patch 1.0.30 made cleared snow return over time and reduced snowstorm particles for speed [D1].
- **Players.** A 2021 thread calls being wet and cold nearly permanent and asks for a hood against rain. Others in it answer that a fire fixes it in seconds and that cold-resistant clothing comes later [P1]. A second thread describes constant rain while others blame perception [P2]. No developer reply appears in either.

### Minecraft

- **Choosing.** In the Java edition rain lasts 10–20 minutes and stays away for 10 minutes to 2.5 hours. Thunder runs on its own timer, 3–13 minutes on [W1]. If those rolls are even, it rains about 16 percent of the time (I). The same state covers the whole world, and hot biomes stay dry.
- **The sleep fault.** Sleeping restarted the countdown, so players who slept every night hardly ever saw daytime rain. Since version 1.18, sleeping resets the weather only when it is already raining [G4][W1].
- **Effects.** Rain dims daylight from 15 to 12, shortens the view by 30 percent, puts out open fire but not lit campfires, and makes fish bite sooner [W2]. During thunder, monsters can appear at any hour [W1].
- **Lightning.** Each loaded area has a 1 in 100,000 chance every twentieth of a second. The spot is random. A rod within 128 blocks attracts the bolt instead [W3]. The wiki describes no warning.
- **Snow.** It settles only in low light and melts beside strong light. Java stops at one layer by default. The Bedrock edition builds up and melts layer by layer [W4].

### Pax Dei

The notes for release R50 do not mention weather, only a winter event that runs until January 14 [D2][D3][D4]. Players in the same weeks report snow in valleys and on mountains. One takes it as a good sign. Another says weather should affect land and clothing rather than just appearance [P4]. In 2024 a player recalled hearing that the studio wants weather, that it costs performance and that it needs a reason in play [P5]. That is secondhand, and no developer statement was found to confirm it.

### Red Dead Redemption 2

- **Kinds of weather.** A community list of script values names 22 types, including drizzle, shower, sleet, hail, ground blizzard and whiteout. A change takes a set number of seconds [C7]. Variants named after places and story chapters suggest that scenes override the general weather [C8] (I).
- **Drawing it.** Rockstar's 2019 conference abstract describes clouds, fog and scattered light sharing one solution that artists can direct [D5]. A pre-release analysis noted footprints and troughs in snow [G5].
- **The wrong remark.** For months, camp NPCs told players to dress warmly however hot it was. Players called it immersion-breaking. The remark had stopped by July 2021 [G6].

### Zelda: Breath of the Wild and Tears of the Kingdom

- **Choosing.** Game data for version 1.5.0 defines twenty climates with five rates each. One example is 60 clear, 20 cloudy, 10 rain, 5 heavy rain, 5 storm [C6]. The page does not say how long a spell lasts or how the rates combine.
- **Intent.** Director Hidemaro Fujibayashi said the team considered letting players control the weather and dropped it, partly because facing nature is more fun when you cannot command it [D9].
- **Cost.** Critics object to one thing above all: rain makes climbing nearly impossible. One stops exploring and waits at a stable whenever clouds gather [G8]. Another waited about a game week on a cliff, then left by fast travel [G9].
- **Benefit.** In Tears of the Kingdom rain also strengthens some weapons and lightning, lengthens the waterfalls below sky islands, and makes grass faster for shield surfing [G7].

### The Long Dark

A 2015 update aimed for smoother changes, more consistent visual warning and different patterns by region. The creative director described prediction as a survival skill [D10]. A player guide from that spring describes the usual escalation as cloud, snow, wind, fog, then blizzard. Wind slows walking, carries scent further to wolves and blows out unprotected fires. Snowfall hides footprints and blood trails sooner [P7]. Players name departing birds, fast grey cloud and sudden cold as signs, and disagree about how far to trust them [P8]. All of this predates the current version.

### Project Zomboid

A listing of the game's code for build 41.65 names warm, cold and stationary fronts, front strength, weather periods, a forecaster, a history, snow strength, fog, wind that pushes characters, wind noise, and messages that send weather from server to players [C9]. The listing contains names without explanations, so it shows that these parts exist and not how they behave. Fronts and a year-long climate arrived in 2018, a radio gives a two-day forecast, and rain dulls zombies' senses (S).

### Ghost of Tsushima and Ghost of Yōtei

- **One wind.** The whole island shares one wind direction, with strength that varies from place to place. It does not flow around mountains, and the team did no fluid simulation. A gust toward the goal replaces a map marker [D7]. Smoke and other particles follow the same wind and can read how wet the world is [D6].
- **Snow.** In Yōtei, characters press their movement into a buffer that deforms the snow. Snow falls from trees they knock [D8].
- **Overuse.** Storms are tied to the hero's growing reputation as the Ghost and begin during combat. A 2020 article asks for a way to turn that off, because constant thunder stops being dramatic. The writer plays a flute to clear the sky, and the storms return [G10].

### Sea of Thieves

- **One storm.** It follows a fixed looping route that is the same on every server and ignores the wind. A lap takes about four days and four hours of real time [W5].
- **Effects.** Rain fills a ship slowly at the edge and faster in the center, where compasses spin, the wheel pulls and waves open holes. Shores are calmer [W5].
- **Lightning.** A bolt costs about 20 health, or about 70 for someone holding a cutlass, who is also likelier to be hit. It passes through a hull and destroys gunpowder barrels [W5].
- **Repair.** In 2022 the wheel stopped behaving erratically near islands [W5].

### Don't Starve Together

The clearest published example of weather with a memory.

- **Choosing.** Moisture rises each second while it is dry. When it reaches a randomly chosen upper limit, rain starts, and heavier rain empties the moisture faster. Rain stops at a random lower limit. Each season changes the speed and the limits [W7].
- **Getting wet.** Harm rises much faster than rain does. Gaining one point of wetness takes about 108 seconds in the lightest rain and 1.3 seconds in the heaviest [W7]. Trees block 35 percent, an umbrella 90 and a rain coat all of it [W8].
- **Consequences.** Someone half wet can feel about 15 degrees colder. Wet fuel lasts three quarters as long and wet food spoils 30 percent faster [W8].
- **Ground.** It counts as wet above 35 and stays wet until it falls below 15. Winter rain turns to snow below 5 degrees and back above 10 [W7]. Both gaps stop the state from flickering.
- **Benefits, original game only.** Rain speeds crops and lets picked mushrooms regrow, and also burns open fires faster [W6].

### Death Stranding and Death Stranding 2

Rain wears out cargo containers [G11]. A weather station unlocks a forecast that marks where it will fall and which way it is moving, and players build shelters that protect gear [G12]. Routes that many players travel become smoother and faster [G13]. For the sequel, lead level designer Hiroaki Yoshiike said sandstorms move and fade so that a player who learns to recognize one can choose to avoid it. The team also achieved real-time river flooding that it could not manage in the first game [D11].

### Kingdom Come: Deliverance II

Rain drew some of the first concentrated criticism after the February 2025 launch [G14]. The passage that was readable does not name the faults. Search summaries mention night-time noise and rain in sunshine or under roofs (S). In the **first** game only, one perk cuts footstep noise by 70 percent whenever it rains, even for someone who is indoors [W13].

### STALKER 2

- **Emissions.** The studio's guide says these lethal storms are announced, some residents watch for them and warn others, and the player's map marks the nearest shelter [D12].
- **Senses.** Update 2.0.5 adjusted what NPCs hear in fog, rain and thunder [D13].
- **Faults.** Update 1.2 fixed rain that lasted for the rest of the game after one mission, NPCs stuck in doorways after an emission, and a shelter marker on a building nobody could enter [D14]. Update 2.0.5 fixed fog left indoors after rain, rain that vanished after loading, and emissions that jumped to clear sky [D13].
- **Players.** A 2024 thread complains of near-constant rain. Others in it love the rain [P9].

### Crimson Desert

September 2026's patch 2.01.00 reduced visual noise in rain and around puddles [D20]. Cold drains stamina, and a developer called the effect of temperature small (S).

### Enshrouded

- **Correction.** Weather arrived on November 5, 2024 [W14]. The patch of November 21 made rain less frequent and slightly longer, made roofs stop it more reliably, sped up drying under cover and doubled the time before unprotected players freeze, from 10 to 20 seconds. The notes say there had been too much rain [D15].
- **Benefit.** The same patch says animals' senses are dulled in rain, as enemies' already were, which makes hunting and taming easier [D15].
- **Still long.** As of October 2026 being wet takes 30 percent off stamina and its recovery for 15 minutes. A fire removes it [G15].

### Outward

Body temperature runs from 0 to 100, with no penalty from 41 to 59. Each environment has a target and a speed. Cold weather, for example, pulls toward 26 at 20 points every two game hours. Clothing slows the change and never moves the target. A campfire shifts the target. Only the strongest source of heat and the strongest source of cold count. Rain weakens cold protection slightly for eight seconds at a time. Seasons last about 15–20 days [W9]. Two community wikis give different values, so use the structure and not the numbers.

### Rain World

Each cycle lasts a random 6.5–13 minutes. The background darkens a minute before the end, shaking and rumbling start 30 seconds before, and rain then builds from drizzle to lethal over about 45 seconds [W10]. A milder rain can follow a failed shelter. During it, creatures often try to return to their dens [W10].

### Horizon Zero Dawn

Game director Mathijs de Jonge said the team tried lightning that randomly hit enemies and players, and removed it because players had no control over sudden heavy damage [D16].

### Foxhole

Storms cover circles roughly 2,000–3,650 meters in radius and do not move [W11]. Update 57 replaced a rain slowdown on every surface with puddles. Mud weighs down those who walk through one, and a shovel or bucket removes it. The studio linked the change to player feedback and to giving players more control [D17][D18]. Severe snow freezes rivers and lakes. Vehicles can break the ice, and it freezes again. Several connected weather stations forecast better than one [D17].

### Vintage Story

The world is divided into regions 512 blocks across. Weather at any point blends the four nearest. Rain becomes snow below 4 °C and builds up to three layers. Rain puts out exposed fires and waters crops. Strong wind chills anyone outside an enclosed room. Lightning costs 6 health within 8 blocks [W12].

### Other games

- **Rust.** The studio's wiki lists clear, dust, fog, overcast, light rain, heavy rain and storm. Server owners can set the chance of each and how wet rain and snow make people. It gives no default values or timing [D19].
- **Assassin's Creed Shadows.** The art director said weather changes neither player nor enemy behavior [D21]. A producer is reported as saying that rain moves guards (S).
- **Grand Theft Auto VI.** Rain falls on small areas, and some players concluded that it never rains. The author saw it start and stop while flying through one cloud bank. A patch also fixed weather that stayed stuck [G16].

## Lessons

These are interpretations of the evidence above.

1. **Give everyone the same weather from one source.** Valheim and Sea of Thieves show that a fixed calculation or route is enough. No constant exchange of data is needed.
2. **Protect the long-run mix.** Minecraft let an ordinary habit, sleeping, erase a whole feature. A mix that depends on a timer can be broken by whatever touches the timer.
3. **Prefer rarer, longer rain.** Enshrouded moved that way within weeks. Grand Theft Auto VI shows the opposite risk: weather so local that players doubt it exists.
4. **Let weather build and pass.** Don't Starve Together and The Long Dark reward watching the sky. Valheim is the counterexample. Its rolls have no memory, and the game thrived.
5. **Warn in layers, through more than one sense.** Rain World uses light, then shaking and sound, then drizzle.
6. **Put the cure within reach.** Valheim's defenders point to the fire. Enshrouded shortened drying.
7. **Never cancel a core activity outright.** Zelda's rain is remembered for stopping climbing. Foxhole replaced a slowdown that nobody could avoid with puddles that players can avoid or remove.
8. **Make bad weather good for something.** Quieter footsteps, dulled senses, faster grass, watered crops. Players still notice the cost first.
9. **Weaken senses for everyone, by place.** STALKER 2 and Enshrouded include NPCs and animals. The perk in the first Kingdom Come works even indoors, which is easy to compute and hard to believe.
10. **Trust one test for cover.** Repeated fixes for rain, fog and storms indoors suggest separate systems disagreeing about what a roof is.
11. **Lightning needs a rule that a player can learn.** Horizon removed random strikes. Sea of Thieves ties risk to the cutlass in hand. Minecraft keeps random strikes, but they are rare and a rod answers them.
12. **Use one wind for everything.** Tsushima's wind can carry meaning because grass, smoke and cloth agree.
13. **Move a body toward a target at a speed.** Outward shows that warmth can be gradual, that clothing can act on speed alone, and that counting only the strongest source prevents stacking fires.
14. **Let the ground remember, with a gap between starting and stopping.** Don't Starve Together's two thresholds avoid flicker. Valheim's returning snow keeps a cleared path from lasting forever.
15. **NPCs must speak from what is true around them.** One wrong remark, repeated for months, was enough to make Red Dead Redemption 2's camp feel broken.
16. **Limit damage to buildings, and offer a remedy.** Valheim stops at half durability and lets a roof prevent it.
17. **Match the size of a weather area to the world.** Minecraft uses one state. Vintage Story blends many because its world is far larger.
18. **Ration drama.** Storms that return with almost every fight wore thin for one Tsushima critic.

## What Open Legend took from this

| Lesson                         | Where the specification applies it                                                                                                                                                                         |
| ------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. One source                  | [Everyone shares the same weather](../../features/weather/changing-conditions.md#everyone-shares-the-same-weather)                                                                                         |
| 2. Protected mix               | [Days dealt from a shuffled set, a fixed number of each](../../features/weather/changing-conditions.md#how-weather-changes-over-time)                                                                      |
| 3. Rarer rain                  | [Ordinary days stay ordinary](../../features/weather/README.md#what-good-weather-play-feels-like), with the bundled counts in [the cycle of days](../../worlds/base/weather.md#the-cycle-of-days)          |
| 4. Build and pass              | [Conditions change gradually](../../features/weather/changing-conditions.md#how-weather-changes-over-time)                                                                                                 |
| 5. Layered warning             | [One storm from start to finish](../../features/weather/README.md#one-storm-from-start-to-finish) and [sky and light](../../features/weather/seeing-and-hearing.md#sky-and-light)                          |
| 6. Cure within reach           | [Drying several times faster by a fire](../../features/weather/living-with-weather.md#getting-wet-and-drying-off)                                                                                          |
| 7. Nothing canceled            | [Fires can still be lit in rain](../../features/weather/living-with-weather.md#fires), and [snow and wet ground do not slow walking](../../features/weather/living-with-weather.md#snow-and-wet-ground)    |
| 8. Benefits                    | [It gives as well as takes](../../features/weather/README.md#what-good-weather-play-feels-like)                                                                                                            |
| 9. Senses, for everyone        | [Sound](../../features/weather/living-with-weather.md#sound) and [sight](../../features/weather/living-with-weather.md#sight)                                                                              |
| 10. One cover test             | [Shelter](../../features/weather/living-with-weather.md#shelter), and [no rain drawn indoors](../../features/weather/seeing-and-hearing.md#rain-sleet-and-snow)                                            |
| 11. Learnable lightning        | [Strikes prefer tall trees and high ground, with a visible warning](../../features/weather/changing-conditions.md#lightning)                                                                               |
| 12. One wind                   | [Wind](../../features/weather/seeing-and-hearing.md#wind)                                                                                                                                                  |
| 13. Drift toward a target      | [Staying warm](../../features/weather/living-with-weather.md#staying-warm), where only the best fire counts                                                                                                |
| 14. Remembering ground, gaps   | [The ground remembers](../../features/weather/changing-conditions.md#what-describes-the-weather), and [cold ends a little past where it began](../../features/weather/living-with-weather.md#staying-warm) |
| 15. NPCs speak from experience | [How NPCs respond](../../features/weather/living-with-weather.md#how-npcs-respond)                                                                                                                         |
| 17. One area for one place     | [Local differences](../../features/weather/changing-conditions.md#local-differences)                                                                                                                       |
| 18. Rationed drama             | [The cycle of days](../../worlds/base/weather.md#the-cycle-of-days), with one thunderstorm in each round                                                                                                   |

## Lessons deliberately not followed

| What another game does                                                                                  | What Open Legend does instead, and why                                                                                                                                                                                                                  |
| ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Moisture that builds up and empties (Don't Starve Together), or simulated fronts (Project Zomboid)      | [A shuffled set of authored days](../../features/weather/changing-conditions.md#how-weather-changes-over-time). Players and NPCs get a guaranteed mix, and the server can work out the sky at any moment without having stored what came before.        |
| Independent weighted rolls (Valheim)                                                                    | The same shuffled set. Rolls allow long unlucky runs and ignore the time of day.                                                                                                                                                                        |
| Wetness that climbs steeply in heavy rain (Don't Starve Together)                                       | [Wetness rises in proportion to the rain](../../features/weather/living-with-weather.md#getting-wet-and-drying-off). One simple rule covers bodies, half-covered spots and supplies. Harm comes later, through cold.                                    |
| Trees that shelter partly, or umbrellas and rain coats (Don't Starve Together)                          | [Trees give no reliable cover](../../features/weather/living-with-weather.md#shelter), so "under a roof" is the only idea to learn. Clothing that warms or sheds rain is an [open question](../../features/weather/README.md#questions-that-stay-open). |
| Rain that puts fires out at once (Minecraft, Vintage Story)                                             | [Rain burns through the fuel faster](../../features/weather/living-with-weather.md#fires). A player gets time to notice and act.                                                                                                                        |
| A forecast on a map, a radio or a station (Death Stranding, Foxhole, Project Zomboid)                   | The sky is the forecast, and [NPCs do not know what is coming](../../features/weather/living-with-weather.md#how-npcs-respond).                                                                                                                         |
| Lightning drawn to what someone carries (Zelda, Sea of Thieves), or a rod that redirects it (Minecraft) | [Tall trees and high ground](../../features/weather/changing-conditions.md#lightning), with several seconds of warning at the spot. Nobody needs to know about their gear to be safe.                                                                   |
| Rain, snow or storms that damage buildings (Valheim)                                                    | [Buildings are left intact](../../features/weather/README.md#scope-and-decisions). Repair needs its own design. If that changes, lesson 16 applies.                                                                                                     |
| Snow that slows walking, frozen rivers, puddles that weigh people down (Foxhole)                        | [Not included](../../features/weather/README.md#scope-and-decisions). A slowdown with no answer adds time without a decision, and changing water or footing changes routes.                                                                             |
| Paths shaped by repeated travel and saved for everyone (Death Stranding)                                | [Tracks are drawn as scenery](../../features/weather/living-with-weather.md#snow-and-wet-ground) and count as evidence for nobody. Whether they should is an [open question](../../features/weather/README.md#questions-that-stay-open).                |
| Wet food that spoils faster (Don't Starve Together)                                                     | [Not included](../../features/weather/README.md#scope-and-decisions). It is a separate question of balance.                                                                                                                                             |
| Rain that waters crops, grows mushrooms or improves fishing (Minecraft, Don't Starve, Vintage Story)    | Not in the specification. Its benefits are quieter movement, readable tracks, fog that hides and company around a fire. These would be natural additions if players see only the costs.                                                                 |
| Wind that carries scent and blows out fires (The Long Dark)                                             | Not in the specification. Wind changes warmth, hearing and appearance.                                                                                                                                                                                  |

## Where the evidence disagrees

- **How sleeping changed Minecraft's weather.** A news report says sleep gave the rain timer a new random value [G4]. The wiki says older versions cleared the weather and left the timers alone [W1]. Both agree on the 1.18 change.
- **Which Valheim roofs are safe from snow.** One guide says 67-degree roof pieces shed it [G2]. Another says safety belongs to particular pieces and not to the angle [G3].
- **Whether Valheim is too wet.** The rebuilt numbers make its starting region dry about nine tenths of the time, while threads call it a monsoon [C2][P2]. Swamps, swimming, long nights and memory may explain the gap. Nothing here measures it.
- **Whether Valheim's weather is random.** Players argue both ways [P3]. The code answers both: a roll picks it, and the clock fixes the roll [C3].
- **Whether rain affects guards in Assassin's Creed Shadows.** Two members of the studio are reported as saying opposite things [D21] (S).
- **Outward's values.** Two community wikis differ. This page uses one of them [W9].

## What this research cannot tell us

- **How players feel in general.** Player threads show that a complaint exists. They do not show how common it is.
- **Exact rules** for weather in Red Dead Redemption 2, Kingdom Come: Deliverance II, STALKER 2, Crimson Desert, Enshrouded or Pax Dei. No reliable description was found.
- **How long** a spell of weather lasts in the Zelda games or The Long Dark.
- **How players react** to Project Zomboid's and Outward's weather.
- **Whether Open Legend's balance feels right.** That needs [play](../../features/weather/README.md#questions-that-stay-open).

Skyrim and Horizon Forbidden West were considered, but only search summaries turned up. No developer source on Frostpunk's weather was found. All three are left out. Many useful sites refused automated reading, including Fandom wikis, the Project Zomboid wiki and blog, GameSpot, SteamDB, the Sea of Thieves forum, Enshrouded's voting board and Mojang's bug tracker.

## Sources

All were opened on December 24, 2026.

### Developer

| No.   | Source                                                                                            | Date or version                |
| ----- | ------------------------------------------------------------------------------------------------- | ------------------------------ |
| [D1]  | Iron Gate, Valheim patch 1.0.30                                                                   | November 25, 2026              |
| [D2]  | Mainframe, Pax Dei patch-note index                                                               | Undated list, newest entry R50 |
| [D3]  | Mainframe, Pax Dei R50 patch notes                                                                | Undated, December 2026         |
| [D4]  | Mainframe, Pax Dei R50 release notes                                                              | Undated, December 2026         |
| [D5]  | SIGGRAPH course page, abstract of Fabian Bauer's talk on Red Dead Redemption 2. Slides not opened | 2019                           |
| [D6]  | PlayStation Blog, visual effects in Ghost of Tsushima                                             | January 12, 2021               |
| [D7]  | Game Developer, Sucker Punch on simulating wind in Ghost of Tsushima                              | Date not recorded              |
| [D8]  | PlayStation Blog, Adrian Bentley on Ghost of Yōtei's technology                                   | October 23, 2025               |
| [D9]  | Nintendo Everything, reporting Game Informer's interview with Hidemaro Fujibayashi                | February 17, 2018              |
| [D10] | PC Gamer, The Long Dark's weather overhaul, quoting Raphael van Lierop                            | September 18, 2015             |
| [D11] | Automaton, interview with Hiroaki Yoshiike on Death Stranding 2                                   | May 9, 2025                    |
| [D12] | GSC Game World support, emissions in STALKER 2                                                    | Undated                        |
| [D13] | STALKER 2 update 2.0.5 notes, reposted by Shacknews                                               | September 10, 2026             |
| [D14] | STALKER 2 update 1.2 notes, reposted by Shacknews                                                 | February 13, 2025              |
| [D15] | Keen Games, Enshrouded patch v0.7.4.1                                                             | November 21, 2024              |
| [D16] | GamesRadar, quoting Mathijs de Jonge on Horizon Zero Dawn                                         | February 16, 2017              |
| [D17] | Foxhole update 57 release notes                                                                   | Date not recorded              |
| [D18] | Foxhole update 57 announcement, copied by Dev Trackers                                            | Date not recorded              |
| [D19] | Facepunch wiki, Rust weather settings                                                             | Undated                        |
| [D20] | Crimson Desert patch 2.01.00 notes, quoted by Wccftech                                            | September 4, 2026              |
| [D21] | Gameranx, relaying an interview with Thierry Dansereau on Assassin's Creed Shadows                | September 23, 2024             |

### Code and game data published by the community

| No.  | Source                                                                 | Date or version                       |
| ---- | ---------------------------------------------------------------------- | ------------------------------------- |
| [C1] | Kirilloid's Valheim calculator, repository                             | Weather data as of September 13, 2026 |
| [C2] | The same, weather types and weights by region                          | As above                              |
| [C3] | The same, how weather and wind are picked                              | As above                              |
| [C4] | The same, lengths of the day, weather and wind periods                 | As above                              |
| [C5] | Odin's Almanac, a Valheim mod, author's description                    | Undated                               |
| [C6] | ZeldaMods, Breath of the Wild climate data                             | Game version 1.5.0                    |
| [C7] | Red Dead Redemption 2 weather types, from a community script-data list | Undated                               |
| [C8] | The same, weather variations                                           | Undated                               |
| [C9] | Project Zomboid code listing for the climate manager, names only       | Build 41.65                           |

### Community wikis

| No.   | Source                                              | Note                                     |
| ----- | --------------------------------------------------- | ---------------------------------------- |
| [W1]  | Minecraft Wiki, Weather                             | Java and Bedrock differ                  |
| [W2]  | Minecraft Wiki, Rain                                |                                          |
| [W3]  | Minecraft Wiki, Lightning                           |                                          |
| [W4]  | Minecraft Wiki, Snow                                | First part of a long page                |
| [W5]  | Sea of Thieves Wiki, Storms                         |                                          |
| [W6]  | Don't Starve Wiki, Rain                             | Original game, not Don't Starve Together |
| [W7]  | Don't Starve Wiki, Rain in Don't Starve Together    | Formulas and season table                |
| [W8]  | Don't Starve Wiki, Wetness in Don't Starve Together |                                          |
| [W9]  | Outward Wiki, Temperature                           | First part of a long page                |
| [W10] | Rain World Wiki, Rain                               |                                          |
| [W11] | Foxhole Wiki, Weather                               |                                          |
| [W12] | Vintage Story Wiki, Weather                         |                                          |
| [W13] | Kingdom Come: Deliverance Wiki, Rain Man            | First game only                          |
| [W14] | Senseos, Enshrouded update list                     |                                          |

### Press and guides

| No.   | Source                                                                       | Date                      |
| ----- | ---------------------------------------------------------------------------- | ------------------------- |
| [G1]  | Metabot, Valheim's wet status                                                | Undated                   |
| [G2]  | MGN, Valheim weather, cold and wet                                           | Updated December 22, 2026 |
| [G3]  | Mostly Alive Survival Gaming, Valheim building materials and snow            | Undated, version 1.0      |
| [G4]  | Automaton (Japanese), Minecraft's sleep and rain fault                       | November 4, 2021          |
| [G5]  | GamingBolt, Red Dead Redemption 2 technology, before release                 | October 24, 2018          |
| [G6]  | Shacknews, Red Dead Redemption 2's cold warnings                             | July 14, 2021             |
| [G7]  | Automaton, rain in Tears of the Kingdom                                      | June 27, 2023             |
| [G8]  | Gaming Trend, criticism of Breath of the Wild                                | March 27, 2017            |
| [G9]  | Kotaku, Riley MacLeod waiting out Zelda's rain                               | August 12, 2019           |
| [G10] | Push Square, wishes for Ghost of Tsushima                                    | August 2020               |
| [G11] | Screen Rant, what timefall does in Death Stranding                           | Undated                   |
| [G12] | Samurai Gamers, Death Stranding forecast and shelters                        | Undated                   |
| [G13] | MP1st, Death Stranding demonstration at Tokyo Game Show                      | 2019                      |
| [G14] | OpenCritic, carrying Game Rant on Kingdom Come: Deliverance II. Extract only | February 22, 2025         |
| [G15] | AllThings.How, Enshrouded's wet penalty                                      | Updated October 24, 2026  |
| [G16] | Kotaku, Zack Zwiezen on rain in Grand Theft Auto VI                          | November 24, 2026         |

### Player posts

| No.  | Source                                                      | Date                          |
| ---- | ----------------------------------------------------------- | ----------------------------- |
| [P1] | Steam, Valheim, wet penalty                                 | March 7, 2021                 |
| [P2] | Steam, Valheim, constant rain                               | Date not recorded             |
| [P3] | Steam, Valheim, whether weather is random                   | Date not recorded             |
| [P4] | Steam, Pax Dei, weather and snow                            | From December 18, 2026        |
| [P5] | Steam, Pax Dei, weather and seasons                         | June 17, 2024                 |
| [P6] | Steam, Pax Dei, dynamic weather. A question with no replies | December 4, 2023              |
| [P7] | Steam, The Long Dark, weather guide                         | April 2015, alpha version 215 |
| [P8] | Steam, The Long Dark, predicting weather                    | August 17, 2016               |
| [P9] | Steam, STALKER 2, constant rain                             | December 14, 2024             |

### Opened without a usable finding

[Pax Dei news post](https://store.steampowered.com/news/app/1995520/view/3664288067547757161) · [Pax Dei discussion index](https://steamcommunity.com/app/1995520/discussions/0/) · [Pax Dei thread](https://steamcommunity.com/app/1995520/discussions/0/4638238788728927921/) · [Valheim news post](https://store.steampowered.com/news/app/892970/view/532126482488624997) · [Kingdom Come: Deliverance II thread](https://steamcommunity.com/app/1771300/discussions/0/601895662819293998) · [Sea of Thieves Wiki, Lightning](https://seaofthieves.wiki.gg/wiki/Lightning), which only redirects · [GamesRadar on snow in Assassin's Creed Shadows](https://www.gamesradar.com/games/assassin-s-creed/assassins-creed-shadows-open-world-rivals-red-dead-redemption-2s-attention-to-detail-thanks-to-snow-that-melts-in-real-time-in-sunny-weather) and [on Grand Theft Auto VI's weather](https://www.gamesradar.com/games/grand-theft-auto/gta-6s-weather-is-completely-re-engineered-from-red-dead-redemption-2-and-it-has-hurricanes-rainbows-proper-cloud-formations-and-more/), headlines only

[C1]: https://github.com/kirilloid/valheim
[C2]: https://raw.githubusercontent.com/kirilloid/valheim/main/src/data/env.ts
[C3]: https://raw.githubusercontent.com/kirilloid/valheim/main/src/view/pages/Weather.tsx
[C4]: https://raw.githubusercontent.com/kirilloid/valheim/main/src/model/game.ts
[C5]: https://thunderstore.io/c/valheim/p/BeardedGiants/Odins_Almanac/
[C6]: https://zeldamods.org/wiki/Normal.bwinfo
[C7]: https://raw.githubusercontent.com/femga/rdr3_discoveries/master/weather/weather_types.lua
[C8]: https://raw.githubusercontent.com/femga/rdr3_discoveries/master/weather/weather_variations.lua
[C9]: https://zomboid-javadoc.com/41.65/zombie/iso/weather/ClimateManager.html
[D1]: https://www.valheimgame.com/news/patch-1-0-30/
[D2]: https://playpaxdei.com/en-us/news/patch-notes
[D3]: https://playpaxdei.com/en-us/news/patch-notes/r50-patch-notes
[D4]: https://playpaxdei.com/en-us/news/patch-notes/r50-release-notes
[D5]: https://advances.realtimerendering.com/s2019/index.htm
[D6]: https://blog.playstation.com/2021/01/12/how-stunning-visual-effects-bring-ghost-of-tsushima-to-life/
[D7]: https://www.gamedeveloper.com/design/using-vorticles-to-simulate-wind-in-i-ghost-of-tsushima-i-
[D8]: https://blog.playstation.com/?p=411201
[D9]: https://nintendoeverything.com/zelda-breath-of-the-wild-devs-considered-giving-players-control-of-the-weather/
[D10]: https://www.pcgamer.com/the-long-dark-update-adds-new-region-and-improved-but-no-less-lethal-weather/
[D11]: https://automaton-media.com/en/news/death-stranding-2-on-the-beach-emphasizes-combat-and-player-choice-with-a-game-system-shaped-by-feedback-from-the-first-game/
[D12]: https://support.stalker2.com/hc/en-us/articles/27929344430353-Emission
[D13]: https://www.shacknews.com/article/150689/stalker-2-update-205-patch-notes
[D14]: https://www.shacknews.com/article/143108/stalker-2-update-1-2-patch-notes
[D15]: https://enshrouded.com/en-US/news/changelog-for-patch-5-v0741
[D16]: https://www.gamesradar.com/au/horizon-zero-dawns-weather-system-nearly-had-random-lightning-strikes-but-it-just-felt-unfair/
[D17]: https://www.foxholegame.com/post/update-57-release-notes
[D18]: https://devtrackers.gg/foxhole/p/92b9f3ba-update-57-released-weather-revamp-new-logistics-ship-quality-of-life
[D19]: https://wiki.facepunch.com/rust/Weather
[D20]: https://wccftech.com/crimson-desert-patch-2-01-00-clean-image-players-demanded/
[D21]: https://gameranx.com/updates/id/509907/article/assassins-creed-shadows-dev-confirms-weather-elements-dont-affect-gameplay/
[W1]: https://minecraft.wiki/w/Weather
[W2]: https://minecraft.wiki/w/Rain
[W3]: https://minecraft.wiki/w/Lightning
[W4]: https://minecraft.wiki/w/Snow
[W5]: https://seaofthieves.wiki.gg/wiki/Storms
[W6]: https://dontstarve.wiki.gg/wiki/Rain
[W7]: https://dontstarve.wiki.gg/wiki/Rain/DST
[W8]: https://dontstarve.wiki.gg/wiki/Wetness/DST
[W9]: https://outward.wiki.gg/wiki/Temperature
[W10]: https://rainworld.miraheze.org/wiki/Rain
[W11]: https://foxhole.wiki.gg/wiki/Weather
[W12]: https://wiki.vintagestory.at/Weather
[W13]: https://kingdomcomedeliverance.wiki.gg/wiki/Rain_Man
[W14]: https://senseos.gg/wiki/enshrouded/updates/
[G1]: https://metabot.gg/en/valheim/status-effects/Wet
[G2]: https://mgn.gg/valheim/weather-cold-and-wet
[G3]: https://mostlyalivesurvivalgaming.com/valheim/guides/complete-deep-north-building-materials-snow-damage-guide/
[G4]: https://automaton-media.com/articles/newsjp/20211104-181176/
[G5]: https://gamingbolt.com/red-dead-redemption-2-tech-analysis-animations-physics-post-processing-effects-weather-systems-and-more
[G6]: https://shacknews.com/article/125589/red-dead-redemption-2s-youll-freeze-bug-has-seemingly-been-fixed
[G7]: https://automaton-media.com/en/news/20230627-19790/
[G8]: https://gamingtrend.com/feature/how-zelda-breath-of-the-wild-gets-in-the-way-of-its-own-fun
[G9]: https://kotaku.com/everything-i-did-while-waiting-for-the-rain-to-stop-in-1837172676
[G10]: https://www.pushsquare.com/news/2020/08/feature_ghost_of_tsushima_-_7_things_we_want_from_future_updates
[G11]: https://screenrant.com/death-stranding-timefall-age-effects-cargo-humans-plants/
[G12]: https://samurai-gamers.com/death-stranding/timefall-and-timefall-shelter-guide/
[G13]: https://mp1st.com/news/death-stranding-multiplayer-details-revealed-at-tgs-2019
[G14]: https://opencritic.com/news/12745/kingdom-come-deliverance-2-players-arent-happy-about-the-games-rain
[G15]: https://allthings.how/enshrouded-how-to-get-rid-of-wet-debuff/
[G16]: https://kotaku.com/yes-despite-what-some-say-online-there-are-thunderstorms-in-gta-6-2001000112
[P1]: https://steamcommunity.com/app/892970/discussions/0/3102389184728081108
[P2]: https://steamcommunity.com/app/892970/discussions/0/3192486000812706813
[P3]: https://steamcommunity.com/app/892970/discussions/0/5946473955227498355
[P4]: https://steamcommunity.com/app/1995520/discussions/0/581690910205728317/
[P5]: https://steamcommunity.com/app/1995520/discussions/0/6811212350652720344/
[P6]: https://steamcommunity.com/app/1995520/discussions/0/4035851135398881214/
[P7]: https://steamcommunity.com/sharedfiles/filedetails/?id=392149014
[P8]: https://steamcommunity.com/app/305620/discussions/0/355043117502636301/
[P9]: https://steamcommunity.com/app/1643320/discussions/0/676200171205307410
