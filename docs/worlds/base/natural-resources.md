# Trees, rock and soil in the bundled world

[Base world](README.md) · [Feature specification](../../features/destructible-environment/README.md) · [Limits](../../limits/destructible-environment.md) · [Delivery](../../maintainers/destructible-environment.md)

**Selected starting values, December 25, 2026.** The [tracker](../../maintainers/destructible-environment.md) says which of them work today. None has been tuned by play. The [feature specification](../../features/destructible-environment/README.md) says how trees, rock and soil behave. This page gives the bundled world's kinds, tools, times and amounts. Every number is a starting point to test. Loose supplies that exist today stay in [gathering and recipes](first-playable-survival.md#authored-sources).

**Reading the times.** At normal speed one real second is one game minute, and one game day lasts 24 real minutes. See the [clock](time.md#clock-and-fallback-horizon). Growth runs only while the world is running.

## From bare hands to an axe

Nobody needs a tool to get started. Every input can be picked up.

| Step | Get or make   | From                              | Kept tool    | Work, game seconds |
| ---- | ------------- | --------------------------------- | ------------ | -----------------: |
| 1    | Stone hammer  | Any loose stone, held in the hand | None         |                 24 |
| 2    | Cutting stone | 1 flint                           | Stone hammer |                 90 |
| 3    | Cord          | 2 raw fiber, cleaned and twisted  | None         |                108 |
| 4    | **Flint axe** | 2 flint, 1 wood, 1 cord           | Stone hammer |                240 |

After gathering, that is about eight real seconds of work, plus the walking. The cutting stone isn't needed for the axe. It fells young trees slowly and does the [small cutting jobs](first-playable-survival.md). Other tools:

| Tool              | From                            | Kept tool     | Work, game seconds | For                                                                                                                 |
| ----------------- | ------------------------------- | ------------- | -----------------: | ------------------------------------------------------------------------------------------------------------------- |
| **Stone axe**     | 2 stone, 1 wood, 1 cord         | None          |              1,200 | The same work as a flint axe, in twice the time. It needs no flint, so nobody is stuck if others have taken it all. |
| **Stone maul**    | 4 stone, 1 wood, 2 cord         | None          |                240 | Boulders and outcrops                                                                                               |
| **Digging stick** | 1 straight pole                 | Cutting stone |                 90 | [Soil](#soil), when it arrives                                                                                      |
| **Wooden spade**  | 1 straight pole, 1 wood, 1 cord | Cutting stone |                240 | Faster digging, when it arrives                                                                                     |

People who know the elementary recipes at the start also know these. Tools don't wear out. An axe also does any job that asks for a [cutting tool](first-playable-survival.md).

As weapons and against [camp barriers](editable-shelters.md#damage-repair-and-material-recovery), the natural-resource tools sit cleanly below [metal tools](resources-and-crafting.md#weapons) and dedicated early weapons (`NRD-D4`):

| Tool       | Melee damage | Chance | Reach | Prepare / recover | Blow  | Camp-barrier impact |
| ---------- | -----------: | -----: | ----: | ----------------- | ----- | ------------------- |
| Flint axe  |            6 |   0.70 |   1.4 | 12 / 28 s         | Edge  | 4 in 150 game s     |
| Stone axe  |            5 |   0.70 |   1.4 | 14 / 30 s         | Edge  | 3 in 165 game s     |
| Stone maul |            7 |   0.65 |   1.4 | 18 / 36 s         | Blunt | 6 in 180 game s     |

A flint axe matches a wooden club's raw blow at a slower axe cadence (below a bronze axe's 8) and chops a 12-integrity wattle wall in three strokes. A stone axe is heavier and duller than flint. A stone maul hits hardest per slow blunt blow (below a bronze hammer's 8) and breaks a wattle panel in two heavy strikes while staying too slow and clumsy to replace a club or spear in a fight.

**Splitting a pole** by hand gives 2 wood for 1 straight pole, in 60 game seconds. This is how a tree trunk becomes firewood.

## Trees

### Sizes

Sizes come from height, and each has its own trunk thickness. The table gives a conifer’s. Broadleaf and birch trunks are 2.4 times as thick.

| Size          | Height       | Trunk thickness | On the main map | On South Ridge |
| ------------- | ------------ | --------------- | --------------: | -------------: |
| Seedling      | Under 1 m    | A finger        |               0 |              0 |
| Sapling       | 1–3 m        | 3–6 cm          |               1 |             62 |
| Young tree    | 3–6 m        | 8–14 cm         |             114 |            294 |
| Grown tree    | 6–12 m       | 15–35 cm        |             116 |            416 |
| Old tree      | 12 m or more | 35–60 cm        |               0 |            191 |
| **Reachable** |              |                 |         **231** |        **963** |

The counts are the trees inside the walkable land when each map is created from its default settings, measured December 25, 2026. About 300 more on the main map and 138 on South Ridge stand beyond the edge and remain scenery.

### Kinds

| Kind                          | Its stump        | Growing                          | Best for                            |
| ----------------------------- | ---------------- | -------------------------------- | ----------------------------------- |
| Broadleaf, including on banks | Grows a new tree | Ordinary                         | Firewood, and poles again and again |
| Birch                         | Grows a new tree | Three-quarters of the usual time | Filling a clearing quickly          |
| Conifer                       | Rots away        | Ordinary                         | Poles from one large tree           |

### Felling

Steady work, from the first cut to the crack.

| Size       | Cutting stone or knife | Flint axe                | Stone axe                 |
| ---------- | ---------------------- | ------------------------ | ------------------------- |
| Sapling    | 120 game s (2 real s)  | 60 game s (1 real s)     | 120 game s (2 real s)     |
| Young tree | 900 game s (15 real s) | 360 game s (6 real s)    | 720 game s (12 real s)    |
| Grown tree | “You need an axe.”     | 1,500 game s (25 real s) | 3,000 game s (50 real s)  |
| Old tree   | “You need an axe.”     | 4,500 game s (75 real s) | 9,000 game s (150 real s) |

A seedling is pulled up by hand in 30 game seconds. A player who [swings the axe](../../features/destructible-environment/working-with-tools.md#swinging-yourself) does one and a half times the steady work for the time each swing takes.

NPCs cut by the same times and tools. They choose from the [nearest tree](../../limits/cognition.md#cg20--nearest-tree-to-cut) that gives something they lack.

### What a tree gives

| Size       | Trunk, straight poles   | Branches, wood | Digging out the stump, with a flint axe |
| ---------- | ----------------------- | -------------: | --------------------------------------- |
| Seedling   | None                    |              0 | No stump                                |
| Sapling    | None                    |              1 | No stump                                |
| Young tree | 2                       |              2 | 180 game s, 1 wood                      |
| Grown tree | 8, or 10 from a conifer |              4 | 600 game s, 2 wood                      |
| Old tree   | 24                      |              8 | 1,800 game s, 4 wood                    |

People gather from a trunk at 60 game seconds a pole and from branches at 42 a piece, as from the loose piles.

**A worked example.** A grown birch takes 1,500 seconds to fell and 648 to clear of its eight poles and four wood. That is 36 real seconds. A complete eight-section camp needs 30 poles: four such trees, or about two and a half real minutes of work for one person.

### Falling

| Size       | Fall takes | Harm from the trunk | Harm from the crown | Force against structures |
| ---------- | ---------- | ------------------: | ------------------: | -----------------------: |
| Sapling    | No warning |                   0 |                   0 |                        0 |
| Young tree | 1 real s   |                  10 |                   5 |                        6 |
| Grown tree | 2 real s   |                  40 |                  10 |                       18 |
| Old tree   | 3 real s   |                  80 |                  20 |                       40 |

- The crack comes **120 game seconds** (2 real seconds) before the fall begins. A person walks about 6.6 m each real second, so anyone awake can leave the strip. At other world speeds the warning keeps step with walking.
- Harm is out of the usual 100 health. A person is hit by the trunk or the crown, whichever is worse, and is always left with at least 1 health.
- Animals can be killed, including the [territorial stag](first-threat-encounter.md). Its confirmation prompt applies only to attacks.
- Force is spent as integrity damage on one piece after another. A wattle panel has 12, so a grown tree breaks one and damages the next.
- [Light canopies](editable-shelters.md) have no integrity, so a trunk does nothing to them.
- The strip is as long as the tree. The trunk's part is 1 m wide. The crown's part covers the upper half and is as wide as that tree's crown.

### Sound

Loudness at one meter, for the [sound profile](physical-sound.md#other-selected-producers): the warning crack 80 dB, and the landing 88 dB. On a quiet day the landing carries across the main map. Chopping uses the existing wood impact of 60 dB, which fades into the background after about 40 m.

## Growing times

| What stands there                  | Becomes     | After                                        |
| ---------------------------------- | ----------- | -------------------------------------------- |
| Living stump                       | Sapling     | 7 game days (2.8 real hours)                 |
| Conifer stump                      | Open ground | 60 game days (24 real hours)                 |
| Open ground where a tree stood     | Seedling    | 20 to 40 game days, different for each place |
| The same, when someone plants      | Seedling    | 120 game seconds of work, by hand            |
| Seedling                           | Sapling     | 10 game days (4 real hours)                  |
| Sapling                            | Young tree  | 20 game days (8 real hours)                  |
| Young tree                         | Grown tree  | 60 game days (24 real hours)                 |
| A felled tree's trunk and branches | Nothing     | 60 game days (24 real hours)                 |

So a living stump gives poles again after 27 game days, or about 11 real hours, and a planted tree after 30, or 12 real hours. Birch takes three-quarters of the time as a seedling, sapling and young tree.

New trees are 0.6 m tall as seedlings, 2 m as saplings, 4.5 m as young trees and 9 m as grown ones. Growing waits while a building piece or hearth is within 2 m, or a person or animal is within 1 m. It is tried again after a game day.

These times are far shorter than real ones. A hazel takes about seven years to grow back for cutting, or about 1,020 real hours on this clock. The order is kept: a stump beats a seedling, and poles come long before timber.

**What this means for a whole map.** One person working without a break could fell all 231 trees on the main map in about an hour, plus walking. South Ridge would take over seven hours. If the main map's trees were cut and regrown without end, they would give roughly 50 wood each game day. One campfire kept burning uses [24](survival.md#tending-the-campfire). So growth alone supports about two fires that never go out. That is enough, because fires are only needed for cooking. One wood burns for a game hour, which cooks 40 portions. A group that puts its fire out afterwards needs one or two wood a day. Look at this again if fires ever give warmth, or anything else people need all day.

## Berries and reeds

Every patch of berries, reeds and fiber grass [refills after picking](../../features/destructible-environment/regrowth-and-planting.md#other-plants).

| Rule                      | Value                                                                                         |
| ------------------------- | --------------------------------------------------------------------------------------------- |
| Growth                    | One berry or one raw fiber every 6 game hours (6 real minutes), in each patch that isn't full |
| Most a patch holds        | What it held when the world was made: 18 to 96 berries, or 30 to 126 raw fiber                |
| From empty to full        | 4.5 game days for the smallest berry bush, 31.5 for the largest reed bed                      |
| Patches on the main map   | 8 of berries, holding 332. 7 of reeds and fiber grass, holding 408.                           |
| The most the map can grow | 32 berries and 28 raw fiber each game day, if no patch is ever full                           |

That many berries feed almost six people, at 100 food a day each. Seven people start on the main map. That much fiber is enough for a complete camp, which takes 94, about every 80 real minutes, a little over three game days.

## Fish

Each [fishing place](river-fishing.md) [refills](../../features/destructible-environment/regrowth-and-planting.md#fish) from up and down the river. This arrives together with tree regrowth.

| Rule                     | Value                                                                       |
| ------------------------ | --------------------------------------------------------------------------- |
| Return                   | One fish every 6 game hours (6 real minutes), in each place that isn't full |
| Most a place holds       | What it began with: 4 near the camp and 6 at the far bend                   |
| From empty to full       | 1 game day near the camp, 1.5 at the far bend                               |
| The most that can return | 8 fish each game day, if neither place is ever full                         |

Eight cooked fish are 240 food, enough for 2.4 people. With the berries, that makes about eight.

## Rock

| Kind          | Height on the map      | On the main map | On South Ridge | Tool and work, game seconds        | Gives                          |
| ------------- | ---------------------- | --------------: | -------------: | ---------------------------------- | ------------------------------ |
| Pebble        | Under 0.2 m            |              35 |            714 | None                               | Nothing. Ground cover.         |
| Field stone   | 0.2–0.3 m              |             106 |            245 | Stone hammer 120, maul 100         | 4 stone                        |
| Heavy stone   | 0.3–0.5 m              |             152 |            331 | Stone hammer 600, maul 300         | 10 stone                       |
| Boulder       | 0.5–1 m                |              27 |            199 | Stone hammer 3,600, maul 1,200     | 30 stone                       |
| Outcrop block | 1 m by 1 m, 0.5 m high |      95 squares |    234 squares | Maul 3,600. Too hard for a hammer. | 40 stone and 2 loads of rubble |

- An outcrop is counted here in squares of 1 m by 1 m on the map. Each square is a stack of blocks, so rock 2 m high is four blocks.
- Rubble can be cleared or used as fill at 60 game seconds a load.
- Picking up a loose stone takes 24 seconds, so it stays the quickest way to get a few.
- A flint seam block gives **4 flint and 20 stone**. Start with seams in about one outcrop in five, showing at the face. The 48 loose flint pieces stay.
- `stone` and `knappable_flint` are the same materials people pick up today.

Working all the loose rock on the main map would give about 2,750 stone, against 218 in today's gathering places. Hearths take four. [Low walls](#low-stone-walls) are the main use until stone buildings arrive. Stone is limited by labor and distance long before it runs out.

## Low stone walls

[How they work](../../features/destructible-environment/low-stone-walls.md).

| Rule                       | Value                                                                                                          |
| -------------------------- | -------------------------------------------------------------------------------------------------------------- |
| One section                | Fills a square of 1 m. 0.75 m high and 0.4 m thick.                                                            |
| Stone for one section      | 6. A heavy stone gives enough for one section, and a boulder for five.                                         |
| Laying one section         | 240 game seconds (4 real seconds), by hand                                                                     |
| Crossing one section       | At 0.15 of the usual pace. That is about 60 game seconds (1 real second) for a person who walks straight over. |
| Highest step between sides | The ground under a section may differ by 0.6 m at most. Neighbors join if they differ by no more than that.    |
| Taking one section apart   | 120 game seconds, by hand. It gives back all 6 stone.                                                          |
| A [falling tree](#falling) | A grown or old trunk breaks every section it lands on. A young tree breaks none.                               |
| Broken                     | 4 stone lie there. The other 2 are chips.                                                                      |

**A worked example.** A ring 4 m by 4 m with a gap of one section takes 15 sections, or 90 stone. That is three boulders. With a maul they take 3,600 game seconds to break, and laying the wall takes 3,600. Together that is 2 minutes of real time, plus the walking. A person who carries 24 stone lays 4 sections before fetching more.

Six stones look like less than a metre of wall. The amount is chosen so that one person can finish a wall in a few minutes, and so that a load of stone is worth carrying. The wall shows as many stones as it needs to look solid.

**The pace is a share, so everyone is slowed alike.** A wolf crosses sooner than a person because it is faster everywhere.

## Soil

| Rule                                        | Value                                                                                                                       |
| ------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| One spot                                    | 1 m by 1 m                                                                                                                  |
| One step                                    | 0.25 m, one load of soil                                                                                                    |
| Lowest and highest from the original ground | 1.5 m each way                                                                                                              |
| Steepest edge between two neighboring spots | 1 m. Work that would make a steeper one is refused. People can't walk up an edge this steep.                                |
| Digging one step                            | Hands 900 game seconds, digging stick 300, spade 180                                                                        |
| Placing one load                            | 60 game seconds                                                                                                             |
| One load of soil takes up                   | 8 packing spaces. A basket holds three.                                                                                     |
| Kept clear of digging and raising           | 1 m from building pieces, standing trees, stumps, heavy stones and boulders. 2 m from water. 3 m from the edge of the land. |

**A worked example.** A ditch ten meters long, two meters wide and one meter deep is 80 steps. One person with a spade needs four hours of game time to dig it, or four real minutes. Heaping the soil into a bank beside it adds 80 real seconds.

## Supply against use

Compared on paper on December 25, 2026, for the main map. [Supply and use](../../research/natural-resources-and-destruction/supply-and-use.md) gives the working, the recorded play and the limits. Real use still has to be measured in play.

| Supply | What people need                                                                      | What the map holds and grows                                                                           | Result                                                                                                                                   |
| ------ | ------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Food   | 100 a day each: 5.6 berries, 3.3 cooked fish or 2.6 cooked meat                       | 332 berries, then up to 32 a day. 10 fish, then up to 8 a day. About 66 meat, which doesn't come back. | Berries and fish together feed about eight people. Seven start here.                                                                     |
| Wood   | 1 or 2 a day for a group to cook. 24 for a fire that never goes out.                  | 238 loose. About 50 a day from trees that are cut and regrow.                                          | Plenty for cooking                                                                                                                       |
| Poles  | 30 for a camp                                                                         | 96 loose, then trees                                                                                   | Three camps from loose poles. Trees supply the rest.                                                                                     |
| Fiber  | 94 for a camp. 32 for one person's tools and bags.                                    | 408, then up to 28 a day                                                                               | Sets the pace of building                                                                                                                |
| Stone  | 4 for a hearth, 1 to keep as a hammer, sling stones, and 6 for each metre of low wall | 218 loose, about 2,750 in rocks                                                                        | Enough for about 490 m of low wall if all of it is used. A hearth, a hammer and a 15 m wall for each of seven people take about a fifth. |
| Flint  | 1 for a cutting stone and 2 for an axe                                                | 48 loose, and more in seams                                                                            | Enough for 16 people. After that, people make stone axes.                                                                                |

**One gathering time for each material.** Every loose pile and patch uses the shorter time that the named places have: stone 24 game seconds, berries 30, raw fiber 36 and wood 42. At the 480 to 840 of an earlier experiment, picking up one branch would take about six times as long as making one piece of firewood from a tree.

**Loose first, then trees.** A loose pole takes 60 game seconds, and one from a grown birch about 270 with the felling counted. A loose branch takes 42, and a piece of firewood from the same tree about 130. Loose supplies are quick and soon gone. Trees are slower and last.

**What to change first if play disagrees.** If hunting stops mattering, slow the berries. One every 7 game hours in each patch is the slowest that still feeds all seven people together with the fish. Go slower only when animals come back too, or the people on the map will starve.

**South Ridge comparison (December 26, 2026).** South Ridge holds **4.16×** the reachable trees (957, including 189 old trees: 8,644 poles and ~182 sustained wood/day), **3.84×** the breakable rock (10,186 stone), **1.5–2×** the ore and lost mines, **1.6×** the clay banks (8), **2.2×** the RCR11 country finds, and—after adding 19 outer loose gathering patches and 2 southern river fishing reaches—**1.75×** the berry patches (14 patches, 548 berries, +56/day), **1.71×** the reed/fiber patches (12 patches, 648 fiber, +48/day), **2.0×** the fishing places (4 reaches, 22 fish, +16/day; renewable food for ~14.8 people), and **1.88×** the loose flint (90). Only wildlife (19 animals, 15 hides) remains inside the northwest main-map core; see [Supply and use](../../research/natural-resources-and-destruction/supply-and-use.md#south-ridge-comparison-december-26-2026).

## What stays as it is

- The [gathering places](first-playable-survival.md#authored-sources) for wood, poles, stone, flint and bone keep their fixed stock and don't refill.
- Camp pieces keep their recipes, strength and salvage.
- One wood burns for the same time, wherever it came from.
