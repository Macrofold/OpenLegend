# Weather research

What successful games and current rendering practice teach us about weather. Collected December 24–26, 2026. The last day answers Developer's first look at the finished build: snow only on tops, and wet ground like plastic.

| Read                                                       | For                                                                                                                    |
| ---------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| [Weather in other games](games.md)                         | How Valheim, Minecraft, Pax Dei and others use weather in play, what players praised and what had to be changed        |
| [Weather in the best-looking games](reference-pictures.md) | Pictures to compare ours with, what to match in each, and the ten biggest differences                                  |
| [Drawing weather in Unreal](unreal-rendering.md)           | Ways to draw clouds, rain, snow, wet ground, lightning, fog, wind and sound in Unreal Engine 5.9, with costs and traps |

Earlier collected material: [weather and fire effects playbook](../../../research/art-production/effects.md) and the [game dossiers](../../../archive/02-research/game-inspiration/README.md).

## What we took from it

| Lesson                                                                                                        | What we did                                                                                           |
| ------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| Weather is remembered when it changes a decision, and resented when it only takes something away              | Every cost has an answer within reach: a roof, a fire or time                                         |
| Frequent rain and slow drying draw complaints. Enshrouded reduced both within three weeks of shipping them    | A shuffled set of days fixes the share of bad weather, and a fire dries a person several times faster |
| Players forgive hard weather they saw coming                                                                  | Cloud, wind, light and far thunder lead the rain. A strike gives eight seconds of warning             |
| Weather that ignores a roof was the most repeated fault. Enshrouded, Valheim and STALKER 2 each had to fix it | Shelter comes before richer effects, and one measured roof decides them all                           |
| One shared sky keeps players talking about the same storm                                                     | The server decides everything that matters. Clients only draw it                                      |
| Snow is loved for tracks and quiet, and disliked when it slows every trip                                     | Snow changes ground, sound and tracks. It does not change walking speed                               |
| Bright flashes harm some people                                                                               | Flashes are limited at every setting, and a soft setting removes them                                 |

The [feature specification](../../features/weather/README.md) and [technical design](../../projects/weather-tech-design.md) hold the decisions. The design departs from the rendering page in one place: snow trails are drawn on each client from movement it was shown, because a shared track record would be evidence and [needs its own design](../../maintainers/weather.md#wx20--tracks-as-evidence).
