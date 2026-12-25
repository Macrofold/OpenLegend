# Bundled-world weather

The bundled world's own climate: its days, numbers and words. [Weather](../../features/weather/README.md) explains the behavior every world shares. The single authored source is [climate.yaml](../../../packages/domain/src/worlds/base/config/first-playable/climate.yaml). Edit it and run `pnpm config:generate`. One game hour passes in one real minute.

## The cycle of days

Every new world opens with the same seven days, then plays rounds of thirteen in a new order each time. Every round holds exactly the days below, so no kind of day goes missing and rain cannot settle in for a week.

| Day              | What it is like                                                                                      | In each 13-day round               | Opening day |
| ---------------- | ---------------------------------------------------------------------------------------------------- | ---------------------------------- | ----------- |
| `passing-shower` | Cloud gathers after two. Rain from four to about half past six, heaviest just before five, then sun. | 2                                  | 1           |
| `mist-morning`   | Thick river mist from before dawn, burning off by ten. A warm afternoon.                             | 1                                  | 2           |
| `thunderstorm`   | Hot, still and heavy. The storm breaks after four, peaks at six and clears by ten.                   | 1                                  | 3           |
| `fair`           | Scattered cloud, a light afternoon breeze.                                                           | 3                                  | 4           |
| `cold-front`     | The day grows colder. Sleet after one, snow by four, a blizzard at eight.                            | 1, always followed by the next two | 5           |
| `snow-day`       | Snow until midday, then a clear, bitter afternoon and night.                                         | 1                                  | 6           |
| `thaw`           | Frost at dawn, dripping and mild by afternoon. Patches of snow, puddles, evening mist.               | 1                                  | 7           |
| `grey`           | A dry overcast day.                                                                                  | 1                                  | —           |
| `breezy`         | Bright with fast cloud. Strong gusts in the afternoon.                                               | 1                                  | —           |
| `steady-rain`    | Light to moderate rain from morning to early evening. No storm.                                      | 1                                  | —           |

The first day's shower falls where the [first shelter lesson](editable-shelters.md#rain-and-drying-for-the-first-scene) expects it. The thunderstorm and the cold spell arrive once a player has had time to learn the roof and the fire.

After the opening, a day can run up to half an hour early or late and up to 15 percent stronger or weaker. Wind comes mostly from the southwest and turns by up to 60 degrees from day to day.

**How much bad weather is that?** Rain or snow falls in about 15 hours of every hundred, and heavily in about four. Other survival games were criticized for rain that came often and could not be answered, so every cost here has a quick answer: a roof, a fire or time. See [what other games taught us](../../research/weather/games.md).

## Ground

| Rule         | Value                                                            |
| ------------ | ---------------------------------------------------------------- |
| Rain or snow | All snow at 0 °C or below, all rain at 2 °C or above             |
| Ground soaks | 40 game minutes of full rain                                     |
| Ground dries | 7 game hours                                                     |
| Snow builds  | 2.2 cm an hour in the heaviest snowfall, up to 35 cm             |
| Snow melts   | 0.5 cm an hour for each degree above zero, and 3 cm in full rain |

The opening cold spell leaves about 25 cm of snow. It is gone by late afternoon on the day of the thaw.

## People

Two personal qualities, [Wetness and Warmth](../../../packages/domain/src/worlds/base/attributes.ts), run from 0 to 100. Warmth moves toward what the air feels like to that person:

> **Feels like** = air temperature − wind chill − up to 10° when soaked + up to 18° beside a lit fire

| Rule           | Value                                                                                           |
| -------------- | ----------------------------------------------------------------------------------------------- |
| Wind chill     | 0.6° for each metre per second, counted up to 15. A full roof removes 70 percent of it.         |
| Fire           | Full effect within one and a half metres, fading to nothing at five. Only the best fire counts. |
| Warmth settles | At 100 when it feels 10° or warmer, at 0 when it feels −6° or colder                            |
| Speed          | Cooling closes most of the gap in 90 game minutes, warming in 30                                |
| Getting soaked | 40 game minutes in full rain. Snow wets at a fifth of that. Wading adds to the same wetness.    |
| Drying         | 180 game minutes in the open, 45 beside a fire                                                  |

| Condition    | When                                | Effect                                                                              |
| ------------ | ----------------------------------- | ----------------------------------------------------------------------------------- |
| **Wet**      | Wetness 35 or more                  | None. Its explanation says it makes cold bite harder and that a fire dries fastest. |
| **Cold**     | Warmth below 50, until it passes 55 | Energy drains by a further 1.8 an hour while above 10                               |
| **Freezing** | Warmth below 15, until it passes 20 | Energy drains by a further 3.6 an hour while above 10                               |

Sleep restores 12.5 energy an hour, so rest always wins over cold. Neither state touches health.

The three conditions appear with a person's other conditions on screen. The two numbers have no bar there, because they rest at 0 and 100 on most days. The Character panel lists them.

| Situation                                 | Feels like | Result                                                        |
| ----------------------------------------- | ---------- | ------------------------------------------------------------- |
| Fair night, no fire                       | 8°         | Comfortable                                                   |
| The first afternoon's shower with no roof | 1°         | Soaked and chilly, but not Cold. Dry again within three hours |
| Out in the thunderstorm to the end        | −3°        | Cold from about six in the evening until after midnight       |
| The blizzard, dry, in the open            | −10°       | Cold after an hour, Freezing after nearly three               |
| The same evening beside a fire            | 8° or more | Comfortable                                                   |
| The snowy night under a roof with no fire | −8°        | Freezing by morning, rested all the same                      |

## Fires, hearing and sight

- An uncovered fire burns fuel **four times** as fast in the heaviest rain and twice as fast in the heaviest snowfall. A shower therefore costs a campfire a few hours of burning, and a storm can finish a small one.
- The heaviest rain hides sounds as loudly as 40 decibels at the listener's ear, against 28 on a calm day. Ordinary speech stays clear at about two and a half metres instead of ten, and a shout at fourteen. Wind reaches the same loudness only in a gale. A roof quiets both by 5 decibels.
- Thick fog takes up to 65 percent of ordinary sight, heavy snow 55 and heavy rain 15. Only the strongest counts.

## Lightning

A storm at its height flashes about every fifteen real seconds. Most flashes are far off. A thunderstorm day brings about two strikes on a real tree at least 3.5 metres tall. The tree crackles for eight real seconds first. Anyone within five metres and not under a roof loses up to 30 percent of their maximum health, less with distance, and is always left with at least a quarter. The scorch mark lasts three days.

## Words

Labels run from "Clear sky" to "Blizzard" and are listed in the authored file, most dramatic first. The first whose conditions are all met is shown. The game writes the temperature after it, as in "Steady rain, 11°".

## Tuning record

- Reversed on December 24, 2026: daily rain from four to six at full strength, and the rule that rain has no effect on bodies or fires. [Limits](../../limits/weather.md#wl1) records why.
- These values are reasoned from the existing energy, food and shelter rules and from [research](../../research/weather/README.md). They have not been tuned by play. The [open questions](../../features/weather/README.md#questions-that-stay-open) say what to watch.
