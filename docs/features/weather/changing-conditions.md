# Changing conditions

[Weather](README.md) · What weather is, how it changes and what an author controls.

## What describes the weather

At any moment a world with weather has one set of conditions. Each is a quantity with a meaning, so any mixture is possible and no list of named weather types limits what can happen.

| Condition         | Meaning                                                    | At zero       | At full                             |
| ----------------- | ---------------------------------------------------------- | ------------- | ----------------------------------- |
| **Cloud**         | How much of the sky is covered, and how heavy the cover is | Open sky      | Solid, dark overcast                |
| **Precipitation** | How hard water or snow is falling                          | Nothing falls | A downpour or a blizzard's snowfall |
| **Temperature**   | Air temperature in degrees Celsius                         | —             | —                                   |
| **Wind**          | Speed, the direction it blows from, and how gusty it is    | Still air     | A gale                              |
| **Fog**           | How much mist hangs in the air near the ground             | Clear air     | A few steps of clear view           |
| **Storm**         | How much lightning the clouds carry                        | No lightning  | Frequent flashes                    |

**Temperature decides what falls.** Warm air brings rain. Cold air brings snow. In the narrow band between, both fall together as sleet. Moving a storm from a warm day to a cold spell turns the same precipitation into snow without another rule.

Example mixtures:

- Low cloud, no wind, high fog, 7 °C: a misty dawn on the river.
- Heavy cloud, strong wind, no rain, rising storm value: the uneasy quarter hour before a thunderstorm.
- Broken cloud with light rain and a low sun: a sunlit shower with a rainbow.
- Heavy precipitation, strong wind, −4 °C: a blizzard.
- Clear sky, no wind, −8 °C over settled snow: a bright, bitter night.

**The ground remembers.** Two further facts follow from what has already fallen and how warm it has been: how **wet** open ground is, and how **deep** settled snow lies. Rain wets the ground and it dries over hours. Snow builds while it falls in cold air, then melts with warmth and rain, leaving wet ground.

## How weather changes over time

- **Conditions change gradually.** Between any two moments every condition moves smoothly. Cloud and wind lead rain. Rain never switches on at full strength.
- **A day has a shape.** An author describes a day of weather as a short list of times and conditions, such as clear at dawn, heavy cloud by two, storm from four to nine, clear by midnight. Weather therefore follows the local clock. Mist belongs to dawn, storms build through warm afternoons, the coldest hour comes before sunrise.
- **Days come from a shuffled set.** An author lists the days the world should have and how many of each. The world plays through that set in a shuffled order, then shuffles again. Players cannot predict tomorrow from yesterday, and still get exactly the promised balance. If the set holds two showers in ten days, every ten days hold two showers. Long unlucky runs of rain cannot happen.
- **Some days belong together.** A cold spell can be written as a cold front followed by a snowy day. The shuffle keeps such a group whole and in order.
- **A world can open with chosen days.** An author can fix the first few days so new players meet weather in a sensible order, then hand over to the shuffled set.
- **Small variations.** The world shifts each day's timing and strength a little, within limits the author sets, so the same kind of day is recognizable without being identical.

### Everyone shares the same weather

Weather belongs to the world and its clock. Two players, an NPC and a returning player all get the same answer for the same moment. Joining late, looking away or changing graphics settings changes nothing. The same world always has the same weather at the same hour, however often it is saved, closed and reopened.

| Situation                                | What happens                                                                                                                                                        |
| ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| The world is paused                      | Weather holds. Drops, clouds, wind and thunder stop with it. Nothing gets wetter, drier, colder or deeper.                                                          |
| Game time runs faster                    | Weather keeps pace with the clock. A storm lasts the same number of game hours.                                                                                     |
| The world is saved and reopened          | It resumes at the same moment of the same storm. Snow depth, wet ground and scorch marks match. No missed strikes are replayed.                                     |
| Nobody has been playing                  | Game time that did not pass brought no weather.                                                                                                                     |
| A creator changes the climate of a world | The new climate applies from the next moment. Conditions ease from the old to the new on screen. Consequences that already happened to people and supplies remain.  |
| A world has no weather                   | No sky changes, no rain, no temperature effects and no weather text. An underground world, for example, simply leaves weather out. It shows no empty weather panel. |

### Local differences

One climate covers the whole world. What reaches a particular spot differs because of real shelter and real fires, covered in [Living with weather](living-with-weather.md). A creator can also place a **local shower** over a chosen rectangle for a chosen time. Where a local shower and the general weather overlap, the heavier of the two falls. They never add together.

## Lightning

While storm conditions last, flashes come at irregular intervals. More storm means more flashes. Most are **distant**: they light clouds and rumble from beyond the playable land and touch nothing. A few are **strikes** that hit a real point in the world.

- A strike picks from places that stand out: tall trees and high ground. Taller means likelier. A tree on a ridge is the likeliest of all. Open low ground is never chosen while anything stands out.
- A strike announces itself. For several real seconds the target crackles, sparks and glows faintly before the bolt. Anyone nearby has time to notice and move away. [What the player sees](seeing-and-hearing.md#lightning-and-thunder)
- A strike happens once. It leaves a scorch mark at the target that fades over days.
- [What a strike does to people](living-with-weather.md#lightning-strikes).

## What an author provides

An author writes a **climate** for a world: the kinds of days, their shapes and words, how many of each per cycle, the opening days, which way the wind usually blows, how fast snow builds and melts, how storms behave, and how weather affects bodies, fires, hearing and sight. The engine supplies the clockwork and the physics of falling water, cover and drying. It contains no weather names, numbers or wording of its own.

**Example, a different world.** A desert climate could hold eight clear days, one dust storm made of strong wind and heavy fog with a warm temperature, and one rare cloudburst. No engine change is needed. Its author writes "Dust storm" as the label, makes fog cut sight sharply, and sets a comfort range that suits its nights.

**Invalid climates are refused with a reason** before the world starts: a day whose times are out of order, a set with no days, a day name that does not exist, a condition outside its range, or wording left blank.

[Seeing and hearing weather](seeing-and-hearing.md) · [Living with weather](living-with-weather.md) · [Bundled climate](../../worlds/base/weather.md)
