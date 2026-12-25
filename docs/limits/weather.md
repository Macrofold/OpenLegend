# Weather limits

[Weather](../features/weather/README.md) owns behavior, [the technical design](../projects/weather-tech-design.md) the mechanism, [WX](../maintainers/weather.md) the open work. Values live in [climate.yaml](../../packages/domain/src/worlds/base/config/first-playable/climate.yaml) unless an entry says otherwise.

## WL1

**Weather affects people and fires, and cannot kill by cold.** Current · Medium. Being cold drains energy only while energy is above 10 percent of its range and never touches health. Strikes always leave at least a quarter of maximum health. Developer chose "real but survivable" on December 24, 2026. This reverses the earlier rule, [SH-L19](editable-shelters.md#sh-l19--ordinary-daily-rain-and-bounded-source-overlap), that rain has no effect on bodies, rest or fires. That rule existed to prove shelters without punishment, before a fire, a roof and rest were all easy to reach. It excludes deadly winters. Reconsider with clothing warmth.

## WL2

**Weather acts on bodies, sight and strikes on a 120-second grid of game time.** Current · Liberal. Two real seconds at ordinary speed. The grid makes results independent of how the server divides time, and holds the complete endpoint a changed person causes to once every two real seconds. No slice of time is longer than 120 seconds in a world with weather. The value is an engine constant. [WE1](../projects/weather-tech-design.md#experiments) measures the cost for long unattended stretches.

## WL3

**One sky covers the whole world.** Current · Safe. The bundled world is 128 by 112 metres, smaller than any real shower. It excludes a storm seen crossing the map, different climates in different regions, and a shower a creator places by hand.

## WL4

**The ground remembers 30 days.** Current · Liberal. Snow depth and wetness are replayed from at most 30 local days back. The bundled world's snow lasts three days. A climate whose snow should lie longer than a month would lose the oldest snow. The value bounds each replay to 1,488 half-hour steps.

## WL5

**At most one flash in each period of at least 60 game seconds, and scorch marks last at most 30 days.** Current · Liberal. The bundled period is 600 game seconds, ten real seconds. Together the bounds limit the search for old strikes. Whole days without storms are skipped.

## WL6

**Rain falls straight down for every rule.** Current · Medium. "I am under the roof" always means "I am dry". Wind-blown rain is only drawn. It excludes shelters that work on one side only.

## WL7

**Trees are not shelter.** Current · Medium. Only built roofs keep rain, wind and lightning off. Trees have no surveyed canopy on the server. A player who hides under a dense tree gets wet, and the picture softens rain there. Reconsider with canopy shapes.

## WL8

**At most two screen-brightening flashes start in any second, across all lightning.** Current · Safe. Keeps below the three-a-second threshold in published photosensitivity guidance with room to spare. Extra flashes still draw their bolt. A client constant.

## WL9

**Snow trails cover 40 metres around the player and exist only on that client.** Current · Medium. Tracks farther away, or made while nobody was shown them, do not appear. [WX20](../maintainers/weather.md#wx20--tracks-as-evidence) would replace this.

## WL10

**Freezing asks an NPC to reconsider at most once in 21,600 game seconds.** Current · Medium. Six real minutes. Each repeat can open one paid decision. Growing cold and starting to freeze each ask once more. So do a strike's warning and being hurt by one. Rain, snow, thunder and being wet never ask.

## WL11

**A decision considers the two nearest roofs in sight with a free covered spot, at most three such spots under each, and the nearest lit fire once the NPC is cold.** Current · Liberal. They join what the NPC is already watching. Each spot costs one walk preview, so the pair bounds that work at six. Two roofs and a fire leave a choice without crowding out other actions. It excludes a third, farther roof when the NPC cannot walk to any free spot under the first two. The NPC can look again on its next decision. Engine constants in [shelter.rs](../../native/simulation/src/capture/npc_candidates/shelter.rs).
