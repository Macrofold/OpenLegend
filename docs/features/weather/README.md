# Weather you can see coming, live through and remember

| Status      | Current progress                                                                                                                                                           | Last updated |
| ----------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| In progress | Playable in the Mac client. Snow and wet ground need [a more realistic look](../../maintainers/weather.md#realism), and a player still has to judge its sound and balance. | 2026-12-26   |

Late in the afternoon the light goes yellow and the wind turns the leaves over. Ada looks up from the woodpile and starts carrying armfuls under the roof. The player keeps fishing. Twenty seconds later the far bank fades behind a curtain of rain, the river starts to hiss and the campfire someone left in the open begins eating through its logs. A bolt splits the tall pine on the ridge. By dusk the player is soaked, tired and very glad of Ada's fire. The next morning the ground still shines, mist lies along the river and the pine has a long pale scar that people point out for days.

Weather in Open Legend is **one shared condition of the world**. The sky everyone sees, the rain that wets a basket, the cold that tires a traveler and the thunder that hides footsteps all come from the same facts at the same moment. A storm gives warning, asks for a decision, changes what is possible for a while, then leaves evidence behind.

## Reading the specification

| When you need to know …                                                                                             | Read                                                  |
| ------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------- |
| What kinds of weather exist, how they build and pass, how they follow day and night, and what authors control       | [Changing conditions](changing-conditions.md)         |
| What weather does to people, fires, supplies, hearing, sight and the ground, how shelter helps and how NPCs respond | [Living with weather](living-with-weather.md)         |
| What a player sees, hears and reads, with comfort, accessibility and quality rules                                  | [Seeing and hearing weather](seeing-and-hearing.md)   |
| The bundled world's own climate, numbers and wording                                                                | [Bundled-world weather](../../worlds/base/weather.md) |
| Why these choices, and what other games and engine techniques taught us                                             | [Weather research](../../research/weather/README.md)  |

## What good weather play feels like

- **You can read it.** Cloud, wind, light and distant thunder change before the first drop. A player who watches the sky can decide in time.
- **It asks for a small decision.** Finish the job or cover the wood. Wait under the roof or run. Walk home in fog or stay the night. Every penalty has an ordinary answer within reach: a roof, a fire, dry clothes, time. Ordinary play [cannot raise a roof yet](../../maintainers/weather.md#wx24--a-roof-in-ordinary-play), so a fire and time carry that promise for now.
- **It is survivable.** Weather can tire and hurt someone. Weather alone never kills. An inexperienced player who ignores a blizzard gets a miserable, memorable evening.
- **It gives as well as takes.** Rain covers a quiet approach. Snow shows where someone walked. Fog opens a route past a lookout. A shared fire in a storm gives people a reason to sit together and talk.
- **Ordinary days stay ordinary.** Fair weather is the most common condition. Rain never settles in for session after session.
- **It belongs to the place.** Two players standing together see the same cloud, the same bolt and the same puddles. An NPC beside them can talk about it.

## One storm from start to finish

1. **Building.** The world's schedule brings a storm. Clouds thicken over real minutes, wind rises, light dims and far thunder starts. Nothing has happened to anyone yet.
2. **Arriving.** Rain reaches open ground. Supplies, clothing and people under real cover stay dry. Uncovered fires burn through fuel faster. Quiet sounds disappear under the rain.
3. **Peak.** Lightning flashes in the distance, and occasionally strikes a real tall target nearby after a visible, audible warning. Thunder follows each flash by the time sound needs to travel.
4. **Passing.** Rain thins, light returns, wind settles. Soaked people dry by a fire or slowly on their own.
5. **Remaining.** Puddles and wet ground linger for hours. A scorch mark stays for days. People who noticed can remember it and mention it.

A cold spell follows the same shape over a day or two: colder air and heavier cloud, sleet, settling snow, a bright freezing night, then thaw and wet ground.

## Scope and decisions

| Subject                       | Decision                                                                                                                                                                                                                                             | Reason                                                                                                                                                           |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Effects on people             | Real and survivable. People get wet and cold, which tires them faster and slows how fast rest restores them. Cold alone never kills. Developer's choice, December 24, 2026. It reverses the earlier rule that rain has no effect on bodies or fires. | Weather that changes nothing becomes wallpaper. Weather that kills on a timer becomes a chore.                                                                   |
| Snow                          | Occasional cold spells bring a cold day or two. Snow builds, is trodden down and melts. No calendar of seasons. Developer's choice, December 24, 2026.                                                                                               | Snow stays special, and the woodland keeps its green trees.                                                                                                      |
| Lightning                     | Bolts hit real places, prefer tall trees and high ground, and leave a mark. Someone very close can be hurt but not killed. A strike gives clear warning first. Fire does not spread. Developer's choice, December 24, 2026.                          | A strike should be a story people retell, never an unexplained death.                                                                                            |
| Weather as shared world fact  | The world decides weather. Every client draws the same conditions. A client setting changes how weather looks and sounds, and never what it does.                                                                                                    | Players and NPCs have to be able to talk about the same storm.                                                                                                   |
| Deep snow slowing travel      | Not included. Snow changes how ground looks and shows tracks. It does not change walking speed.                                                                                                                                                      | Every trip in a cold spell would take longer with no decision to make. Reconsider together with roads, sledges or footwear that would give the player an answer. |
| Storm damage to buildings     | Not included. Rain, wind and lightning leave structures intact.                                                                                                                                                                                      | Repair chores need their own design under [destructible buildings](../../maintainers/needs-design.md#nd07--editable-buildings-that-become-usable-homes).         |
| Spreading fire                | Not included. A strike scorches and never ignites anything.                                                                                                                                                                                          | Developer's choice. [Heat and materials](../../projects/heat-and-materials-feature-spec.md) owns ignition and spread.                                            |
| Seasons and climate regions   | Not included. The [climate definition](changing-conditions.md#what-an-author-provides) leaves room for both.                                                                                                                                         | One place with varied weather comes first.                                                                                                                       |
| Floods, frozen rivers, mud    | Not included. The river keeps its level and stays open in cold spells.                                                                                                                                                                               | Changing water and footing would change [routes](../navigation/README.md) and needs its own rules.                                                               |
| Food spoiling faster when wet | Not included. [Changing supplies](../../worlds/base/changing-supplies.md) keeps its own rule.                                                                                                                                                        | Separate balance question.                                                                                                                                       |

## Questions that stay open

| Question                                                                       | Status        | How it gets answered                                                                                                        |
| ------------------------------------------------------------------------------ | ------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Does the bundled mix of fair, wet and cold days feel right over several hours? | Awaiting play | Developer plays through a full cycle. Tuning lives in one [authored file](../../worlds/base/weather.md#the-cycle-of-days).  |
| Do people find the cold fair, and do they notice the fire and roof as answers? | Awaiting play | Watch a new player's first cold evening. Adjust warmth numbers before adding new messages.                                  |
| Should tracks in snow become evidence that NPCs and players can follow?        | Needs design  | Belongs with [tracks and traces](../../maintainers/weather.md#wx20--tracks-as-evidence). Today tracks are drawn, not known. |
| Should worn clothing add warmth or keep rain off?                              | Needs design  | Belongs with [clothing warmth](../../maintainers/weather.md#wx21--clothing-that-keeps-you-warm-and-dry).                    |

## Maintained records

- Implementation: [Weather tasks](../../maintainers/weather.md).
- Limits and constraints: [Weather inventory](../../limits/weather.md).
- Related contract/design: [Technical design](../../projects/weather-tech-design.md). It covers the weather part of [ND08](../../maintainers/needs-design.md#nd08--material-weather-heat-and-fire-interactions-beyond-campfires).
- Bundled values: [Bundled-world weather](../../worlds/base/weather.md).
- Neighboring behavior: [Landscapes](../unreal-player/landscapes-and-building.md#light-air-and-time), [shelters](../../worlds/base/editable-shelters.md), [survival](../../worlds/base/survival.md), [hearing](../../hearing-and-speech.md), [status effects](../../status-effects.md).
