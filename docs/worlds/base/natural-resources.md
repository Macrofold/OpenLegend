# Trees, rock and soil in the bundled world

[Base world](README.md) · [Feature specification](../../features/destructible-environment/README.md) · [Limits](../../limits/destructible-environment.md) · [Delivery](../../maintainers/destructible-environment.md)

**Selected starting values, December 25, 2026. Not implemented or played.** The [feature specification](../../features/destructible-environment/README.md) says how trees, rock and soil behave. This page gives the bundled world's kinds, tools, times and amounts. Every number is a starting point to test. Loose supplies that exist today stay in [gathering and recipes](first-playable-survival.md#authored-sources).

**Reading the times.** At normal speed one real second is one game minute, and one game day lasts 24 real minutes. See the [clock](time.md#clock-and-fallback-horizon). Growth runs only while the world is running.

## From bare hands to an axe

Nobody needs a tool to get started. Every input can be picked up.

| Step | Get or make   | From                              | Kept tool                   | Work, game seconds |
| ---- | ------------- | --------------------------------- | --------------------------- | -----------------: |
| 1    | Stone hammer  | Any loose stone, held in the hand | None                        |                 24 |
| 2    | Cutting stone | 1 flint                           | Stone hammer                |                 90 |
| 3    | Cord          | 2 raw fiber, cleaned and twisted  | None                        |                108 |
| 4    | **Flint axe** | 2 flint, 1 wood, 1 cord           | Stone hammer, cutting stone |                240 |

After gathering, that is about eight real seconds of work, plus the walking. Other tools:

| Tool              | From                            | Kept tool     | Work, game seconds | For                                                                                                                 |
| ----------------- | ------------------------------- | ------------- | -----------------: | ------------------------------------------------------------------------------------------------------------------- |
| **Stone axe**     | 2 stone, 1 wood, 1 cord         | Stone hammer  |              1,200 | The same work as a flint axe, in twice the time. It needs no flint, so nobody is stuck if others have taken it all. |
| **Stone maul**    | 1 field stone, 1 wood, 2 cord   | Stone hammer  |                240 | Boulders and outcrops                                                                                               |
| **Digging stick** | 1 straight pole                 | Cutting stone |                 90 | Digging, lifting seedlings, stumps                                                                                  |
| **Wooden spade**  | 1 straight pole, 1 wood, 1 cord | Cutting stone |                240 | Faster digging                                                                                                      |

People who know the elementary recipes at the start also know these. Tools don't wear out. An axe also does any job that asks for a [cutting tool](first-playable-survival.md).

As weapons and against [camp barriers](editable-shelters.md#damage-repair-and-material-recovery), the axe and maul need [their own numbers](../../features/destructible-environment/open-questions.md#design-tasks). Until then they do what a stone tool does: three damage for each valid blow.

## Trees

### Sizes

Sizes come from height. The trunk thickness belongs to that size.

| Size          | Height       | Trunk thickness | On the main map | On South Ridge |
| ------------- | ------------ | --------------- | --------------: | -------------: |
| Seedling      | Under 1 m    | A finger        |               0 |              0 |
| Sapling       | 1–3 m        | 3–6 cm          |               1 |             65 |
| Young tree    | 3–6 m        | 8–14 cm         |             115 |            297 |
| Grown tree    | 6–12 m       | 15–35 cm        |             116 |            417 |
| Old tree      | 12 m or more | 35–60 cm        |               0 |            192 |
| **Reachable** |              |                 |         **232** |        **971** |

The counts are the trees inside the walkable land when each map is created from its default settings, measured December 25, 2026. About 300 more on the main map and 138 on South Ridge stand beyond the edge and remain scenery. About one grown tree in twenty should be dead at the start.

### Kinds

| Kind                          | Sprouts from the stump | One log splits into        | Growing from seed                | Best for                            |
| ----------------------------- | ---------------------- | -------------------------- | -------------------------------- | ----------------------------------- |
| Broadleaf, including on banks | Yes                    | 3 straight poles or 8 wood | Ordinary                         | Firewood, and poles again and again |
| Birch                         | Yes                    | 3 straight poles or 6 wood | Three-quarters of the usual time | Filling a clearing quickly          |
| Conifer                       | No                     | 4 straight poles or 6 wood | Ordinary                         | Poles from one large tree           |

A thick log gives twice as much as a log of the same kind. In all other ways the kinds give the same.

### Felling

Steady work, from the first cut to the crack. The notch is the first third of it.

| Size       | Cutting stone or knife | Flint axe                | Swings with an axe | People who fit |
| ---------- | ---------------------- | ------------------------ | -----------------: | -------------: |
| Sapling    | 120 game s (2 real s)  | 60 game s (1 real s)     |                  1 |              1 |
| Young tree | 900 game s (15 real s) | 360 game s (6 real s)    |                  5 |              2 |
| Grown tree | Too thick              | 1,500 game s (25 real s) |                 20 |              2 |
| Old tree   | Too thick              | 4,500 game s (75 real s) |                 60 |              4 |

A steady swing takes 75 game seconds. A dead tree takes two-thirds of the time. A clean aimed hit counts as one and a half swings. Perfect aim therefore saves about a third on a grown or old tree, and one swing in five on a young one. A stone axe takes twice the flint axe's time.

### What a tree gives

A tree gives **one length for every full 3 m of height**.

| Size       | Trimming | Branches | Lengths              | Cutting each length | Stump                   |
| ---------- | -------- | -------: | -------------------- | ------------------: | ----------------------- |
| Sapling    | None     |   1 wood | None                 |                None | Pulled up by hand, 60 s |
| Young tree | 120 s    |   2 wood | 1 straight pole      |                None | 180 s, 1 wood           |
| Grown tree | 300 s    |   4 wood | 2 or 3 logs          |               240 s | 600 s, 2 wood           |
| Old tree   | 600 s    |   8 wood | 4 or more thick logs |               480 s | 1,800 s, 4 wood         |

Splitting a log takes 360 seconds into poles or 240 into firewood. A thick log takes twice as long. The [kind](#kinds) sets the amount.

Times are game seconds with a flint axe. A stone axe takes twice as long. A cutting stone can trim a young tree or a sapling clump in two and a half times as long, and can't cut or split logs. A spade clears a stump as fast as an axe, and a digging stick takes twice as long. A log or pole is one 2.40 m length. Splitting makes the same `straight_pole` that people pick up today. Logs from a dead tree give firewood only.

**A worked example.** A 9 m birch takes 1,500 seconds to fell, 300 to trim and 720 to cut into three logs. Splitting all three into poles takes 1,080 more. That is one game hour, or one real minute, for **nine poles and four wood**. A complete eight-section camp needs 30 poles: four such trees, or about four real minutes of work for one person. Picking up a loose pole takes 60 seconds, so loose poles are still the quick first choice.

### Falling

| Size       | Fall takes | Harm from the trunk | Harm from the crown | Force against structures |
| ---------- | ---------- | ------------------: | ------------------: | -----------------------: |
| Sapling    | No warning |                   0 |                   0 |                        0 |
| Young tree | 1 real s   |                  10 |                   5 |                        6 |
| Grown tree | 2 real s   |                  40 |                  10 |                       18 |
| Old tree   | 3 real s   |                  80 |                  20 |                       40 |

- The crack comes **2 real seconds** before the fall begins. A person covers about 6.6 m each real second at an ordinary walk, so anyone awake can leave the strip. At other world speeds the warning keeps step with walking.
- Harm is out of the usual 100 health. A person is hit by the trunk or the crown, whichever is worse, and is always left with at least 1 health. The trunk also puts them on the ground for 3 real seconds.
- Animals can be killed, including the [territorial stag](first-threat-encounter.md). Its confirmation prompt applies only to attacks.
- Force is spent as integrity damage on one piece after another. A wattle panel has 12, so a grown tree breaks one and damages the next.
- [Light canopies](editable-shelters.md) have no integrity. A trunk that lands on one lowers it, as losing a post does today. Its cloth and posts lie there unharmed.
- The strip is as long as the tree. The trunk's part is 1 m wide. The crown's part covers the upper half and is as wide as that tree's crown.
- A tree that was knocked down adds the cutting nobody did to its trimming. A grown tree that was cut halfway and then knocked down takes 300 + 750 seconds to trim.

### Sound

Proposed loudness at one meter, for the [sound profile](physical-sound.md#other-selected-producers): the warning crack 80 dB, and the landing 76 dB for a young tree, 88 for a grown one and 96 for an old one. On a quiet day the fall of an old tree reaches everyone on the current maps. Chopping uses the existing wood impact of 60 dB, which fades into the background after about 40 m.

### Living trees shed

| From one grown or old living tree | How much                                       | How to get it |
| --------------------------------- | ---------------------------------------------- | ------------- |
| Fallen branches                   | 1 wood every 10 game days, up to 2 lying there | Bare hands    |
| Seeds of its kind                 | 1 every 10 game days, up to 2 lying there      | Bare hands    |

A hundred trees therefore drop about ten wood a day between them. This keeps the first steps possible long after the starting piles are gone.

## Growing times

| Reaches this size | From seed or planting          | From a living stump            |
| ----------------- | ------------------------------ | ------------------------------ |
| First green shoot | At once                        | 3 game days (1.2 real hours)   |
| Sapling, 1 m      | 10 game days (4 real hours)    | 7 game days (2.8 real hours)   |
| Young tree, 3 m   | 35 game days (14 real hours)   | 21 game days (8.4 real hours)  |
| Grown tree, 6 m   | 100 game days (40 real hours)  | 80 game days (32 real hours)   |
| Old tree, 12 m    | 400 game days (160 real hours) | 380 game days (152 real hours) |

| Rule                                                                                     | Value                                                                                                                     |
| ---------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| Cutting a stump's clump of shoots between 3 m and 6 m tall                               | 3 straight poles and 2 wood, for the work of one young tree. The stump sprouts again.                                     |
| Cutting shoots under 3 m                                                                 | Nothing. It counts as tearing them off.                                                                                   |
| A clump that reaches 6 m                                                                 | It is now one grown tree and gives what a grown tree gives.                                                               |
| For each missing tree, a seedling in an open place 12 m or less from a grown or old tree | 10 to 30 game days after the place becomes open                                                                           |
| The same, farther from any such tree                                                     | 60 to 180 game days                                                                                                       |
| When a tree counts as missing                                                            | Its wood has fewer trees, seedlings and living stumps than when the world was made. Planted trees don't count.            |
| Space between trunks                                                                     | 2.5 m to plant or seed. Trees placed at the start may be closer.                                                          |
| Nothing sprouts near a building piece, hearth, bed, stack or stored goods                | Within 2 m                                                                                                                |
| Nothing sprouts on a used path                                                           | A path is ground that people or animals crossed at least 20 times in the last 20 game days. Seedlings on such ground die. |
| Planting one seed or seedling                                                            | 120 game seconds, by hand                                                                                                 |
| Digging up a seedling with its roots                                                     | 120 game seconds with a digging tool. It stays plantable for 1 game day and keeps its size.                               |
| A cut less than halfway heals                                                            | After 28 game days untouched                                                                                              |
| A dead stump rots away                                                                   | 60 game days (24 real hours)                                                                                              |
| An untouched trunk or log on open ground rots away                                       | 60 game days (24 real hours). It looks weathered from day 30.                                                             |
| Grass returns on bare soil                                                               | 7 game days                                                                                                               |

These times are far shorter than real ones. A hazel takes about seven years to grow back for cutting, or about 1,020 real hours on this clock. The order and proportions are kept: shoots before seedlings, poles long before timber, and great trees last of all.

**What this means for a whole map.** One person working without a break could fell all 232 trees on the main map in about an hour, plus walking. South Ridge would take over seven hours. If the main map's trees were cut and regrown without end, they would give roughly 50 wood each game day. One campfire kept burning uses [24](survival.md#tending-the-campfire). So growth alone supports about two fires that never go out. That is enough, because fires are only needed for cooking. One wood burns for a game hour, which cooks 40 portions. A group that puts its fire out afterwards needs one or two wood a day. Look at this again if fires ever give warmth, or anything else people need all day.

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
| Field stone   | 0.2–0.3 m              |             108 |            249 | Stone hammer 120, maul 100         | 4 stone, or carried whole      |
| Heavy stone   | 0.3–0.5 m              |             157 |            345 | Stone hammer 600, maul 300         | 10 stone                       |
| Boulder       | 0.5–1 m                |              30 |            212 | Stone hammer 3,600, maul 1,200     | 30 stone                       |
| Outcrop block | 1 m by 1 m, 0.5 m high |      95 squares |    234 squares | Maul 3,600. Too hard for a hammer. | 40 stone and 2 loads of rubble |

- An outcrop is counted here in squares of 1 m by 1 m on the map. Each square is a stack of blocks, so rock 2 m high is four blocks.
- Rubble can be cleared or used as fill at 60 game seconds a load.
- Picking up a loose stone takes 24 seconds, so it stays the quickest way to get a few.
- A flint seam block gives **4 flint and 20 stone**. Start with seams in about one outcrop in five, showing at the face. The 48 loose flint pieces stay.
- One person fits at a field stone, two at a heavy stone or boulder, and one at each open block.
- `stone` and `knappable_flint` are the same materials people pick up today.

Working all the loose rock on the main map would give about 2,900 stone, against 218 in today's gathering places. Hearths take four. [Low walls](#low-stone-walls) are the main use until stone buildings arrive. Stone is limited by labor and distance long before it runs out.

## Low stone walls

[How they work](../../features/destructible-environment/low-stone-walls.md). They arrive together with breaking loose rock.

| Rule                       | Value                                                                                                  |
| -------------------------- | ------------------------------------------------------------------------------------------------------ |
| One section                | 1 m long, 0.75 m high, 0.4 m thick                                                                     |
| Stone for one section      | 10. A heavy stone gives enough for one section, and a boulder for three.                               |
| Laying one section         | 240 game seconds (4 real seconds), by hand                                                             |
| Stones the builder can use | Those they carry, and loose ones within 2 m of the section                                             |
| Climbing over              | 60 game seconds (1 real second), for people and animals alike                                          |
| Taking one section apart   | 120 game seconds, by hand. A whole section gives back 10 stone, and a damaged one 8.                   |
| Integrity                  | 20 for each section                                                                                    |
| A maul                     | 3 damage for each blow, as against a camp barrier. Pulling the wall apart by hand is quicker.          |
| A [falling tree](#falling) | A young tree damages one section. A grown tree leaves one nearly broken. An old tree breaks up to two. |
| Repair                     | 2 stone and 120 game seconds make a damaged section whole, even one that is nearly broken              |
| Broken                     | 6 stone lie there. The other 4 are chips.                                                              |

**A worked example.** A ring 4 m by 4 m with a gap of one section takes 15 sections, or 150 stone. That is five boulders. With a maul they take 6,000 game seconds to break, and laying the wall takes 3,600. Together that is 2 minutes 40 seconds of real time, plus the walking.

Ten stones look like less than a metre of wall. The amount is chosen so that one person can finish a wall in a few minutes. The wall shows as many stones as it needs to look solid.

## Moving

| Load or obstacle                                     | Value                                                         |
| ---------------------------------------------------- | ------------------------------------------------------------- |
| Carrying a field stone                               | Both hands, three-quarters walking speed                      |
| Dragging a log                                       | Four-tenths of walking speed                                  |
| Rolling a heavy stone                                | A quarter of walking speed. Not uphill beyond a gentle slope. |
| Stepping over branches or a trunk under 0.3 m thick  | Three-quarters speed                                          |
| Climbing over a trunk 0.3–0.8 m thick, or low rubble | A quarter of walking speed                                    |
| Pushing through a fallen crown                       | About a third of walking speed                                |
| Climbing over a low stone wall                       | A fixed [60 game seconds](#low-stone-walls)                   |
| Scrambling over a trunk more than 0.8 m thick        | A tenth of walking speed. No tree this thick exists yet.      |

These join the [ground speeds](navigation.md) already in use.

## Soil

| Rule                                        | Value                                                                                                               |
| ------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| One spot                                    | 1 m by 1 m                                                                                                          |
| One step                                    | 0.25 m, one load of soil                                                                                            |
| Lowest and highest from the original ground | 1.5 m each way                                                                                                      |
| Steepest edge between two neighboring spots | 1 m. Work that would make a steeper one is refused. People can't walk up an edge this steep.                        |
| Digging one step                            | Hands 900 game seconds, digging stick 300, spade 180                                                                |
| Placing one load                            | 60 game seconds                                                                                                     |
| One load of soil takes up                   | 8 packing spaces. A basket holds three.                                                                             |
| Kept clear of digging and raising           | 1 m from building pieces, trunks, stumps, heavy stones and boulders. 2 m from water. 3 m from the edge of the land. |

**A worked example.** A ditch ten meters long, two meters wide and one meter deep is 80 steps. One person with a spade needs four hours of game time to dig it, or four real minutes. Heaping the soil into a bank beside it adds 80 real seconds.

## Supply against use

Compared on paper on December 25, 2026, for the main map. [Supply and use](../../research/natural-resources-and-destruction/supply-and-use.md) gives the working, the recorded play and the limits. Real use still has to be measured in play.

| Supply | What people need                                                                       | What the map holds and grows                                                                           | Result                                                                                                                                   |
| ------ | -------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Food   | 100 a day each: 5.6 berries, 3.3 cooked fish or 2.6 cooked meat                        | 332 berries, then up to 32 a day. 10 fish, then up to 8 a day. About 66 meat, which doesn't come back. | Berries and fish together feed about eight people. Seven start here.                                                                     |
| Wood   | 1 or 2 a day for a group to cook. 24 for a fire that never goes out.                   | 238 loose. About 50 a day from trees that are cut and regrow.                                          | Plenty for cooking                                                                                                                       |
| Poles  | 30 for a camp                                                                          | 96 loose, then trees                                                                                   | Three camps from loose poles. Trees supply the rest.                                                                                     |
| Fiber  | 94 for a camp. 32 for one person's tools and bags.                                     | 408, then up to 28 a day                                                                               | Sets the pace of building                                                                                                                |
| Stone  | 4 for a hearth, 1 to keep as a hammer, sling stones, and 10 for each metre of low wall | 218 loose, about 2,900 in rocks                                                                        | Enough for about 310 m of low wall if all of it is used. A hearth, a hammer and a 15 m wall for each of seven people take about a third. |
| Flint  | 1 for a cutting stone and 2 for an axe                                                 | 48 loose, and more in seams                                                                            | Enough for 16 people. After that, people make stone axes.                                                                                |

**One gathering time for each material.** Every loose pile and patch uses the shorter time that the named places already have: stone 24 game seconds, berries 30, raw fiber 36 and wood 42. The older woodland patches take 480 to 840 today, left over from an experiment. This change arrives with felling. Without it, picking up one branch from those patches would take about seven times as long as making one piece of firewood from a tree.

**Loose first, then trees.** A loose pole takes 60 game seconds, and one made from a felled 9 m birch takes about 380. A loose branch takes 42, and a piece of firewood from a 9 m broadleaf tree about 116. Loose supplies are quick and soon gone. Trees are slower and last.

**What to change first if play disagrees.** If hunting stops mattering, slow the berries. One every 7 game hours in each patch is the slowest that still feeds all seven people together with the fish. Go slower only when animals come back too, or the people on the map will starve.

## What stays as it is

- The [gathering places](first-playable-survival.md#authored-sources) for wood, poles, stone, flint and bone keep their fixed stock and don't refill.
- Camp pieces keep their recipes, strength and salvage.
- One wood burns for the same time, wherever it came from.
