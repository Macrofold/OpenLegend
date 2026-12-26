# Does the main map hold enough? Supply against use

Checked December 25, 2026. This page compares what the bundled world's main map holds and grows with what people use. It supports the [resource profile](../../worlds/base/natural-resources.md#supply-against-use), which owns the selected numbers. Nothing here was changed in the game.

## Recorded play says little about use

The saved local worlds were read without changing them.

- **The longest one ran for 75 game days**, or 30 real hours, with one player and six residents. **Every gathering place still held its full starting amount.** Four meals were eaten, all on the first day.
- **All six residents died between days 24 and 28.** Each had no food left, and the recorded cause was unmet needs. The map still held 332 berries. Residents took no recorded action after day 7.5. This check doesn't show why, or whether AI was still choosing for them by then.
- **The next longest played worlds** ran for about one game day or less. Eight were checked. The most gathering in any of them was nine pieces, by one player.

So these worlds can't show how much wood, stone, fiber or food a person really uses. The rest of this page works from the game's own rules. It says what people would need, not what they will choose to do.

## What people need

One game day is 24 real minutes.

| Use                           | Amount                                                                            | Where the number comes from                                                                                         |
| ----------------------------- | --------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| Food for one person           | 100 a day: 5.6 berries, 3.3 cooked fish or 2.6 portions of cooked meat            | [Food pacing](../../worlds/base/survival.md#human-food-pacing-target)                                               |
| Fire for cooking              | One wood burns for a game hour, long enough to cook 40 portions one after another | [Fire care](../../worlds/base/survival.md#tending-the-campfire)                                                     |
| A fire that never goes out    | 24 wood a day                                                                     | The same                                                                                                            |
| One person's tools and bags   | 32 fiber, 9 wood, 3 flint, 1 bone                                                 | A comb, two hooks, a pouch, a basket, a shield, a river line, a cutting stone and a flint axe                       |
| A complete eight-section camp | 30 poles and 94 fiber. A hearth adds 4 stone.                                     | [Construction budget](../../worlds/base/first-playable-survival.md#construction-budget-and-value-of-improved-tools) |

## One week for one person and for seven

These are seven game days, or 2.8 real hours. Each group burns two wood a day and lights one fire a day.

|                          | One person, one camp | Seven people, two camps | Seven people, a camp each |    Loose on the main map |
| ------------------------ | -------------------: | ----------------------: | ------------------------: | -----------------------: |
| Fiber                    |                  133 |                     426 |                       931 | 408, plus up to 28 a day |
| Poles                    |                   30 |                      60 |                       210 |                       96 |
| Wood                     |                   18 |                      81 |                       126 |                      238 |
| Stone                    |                    5 |                      15 |                        35 |                      218 |
| Flint                    |                    3 |                      21 |                        21 |                       48 |
| Food, counted in berries |                   39 |                     272 |                       272 | 332, plus up to 32 a day |

Wood is counted after the five offcuts that each camp gives back. Sling stones, repairs, lost gear and waste are left out.

## What this shows

**Berries feed more people than the design said.** The earlier figure of about two people used an older food need of 259 a day. Today's need is 100. If every patch keeps growing, 32 berries a day feed 5.8 people. Seven people start on the main map, so berries alone almost feed them all.

**Berries were the only food planned to come back.** The map holds ten fish and about 66 portions of meat. This table shows what would happen if neither returned.

| Berry speed                                     | Berries alone feed | Seven people run out of all food after |
| ----------------------------------------------- | -----------------: | -------------------------------------: |
| One every 6 game hours in each patch (selected) |         5.8 people |     about 71 game days (28 real hours) |
| One every 16 game hours in each patch           |         2.2 people |      about 18 game days (7 real hours) |

Slower berries would push people towards hunting and fishing, and then starve them when the animals and fish were gone. The selected speed stays.

**Fish will come back too.** Mike chose this after seeing the comparison. One every 6 game hours in each of the two fishing places feeds 2.4 more people. Berries and fish together then feed about eight, so seven people don't have to run out. They would need to pick and catch most of what returns. With the fish, berries could slow to one every 7 game hours and still feed seven.

**Poles run out before fiber today.** The loose poles make three camps, and the fiber makes four. Once trees can be felled, fiber sets the pace. After the first 408 is gone, the map grows enough for one camp about every 80 real minutes. A camp for each of the seven would take about seven real hours longer than the starting fiber allows.

**Cooking needs very little wood.** A group that puts its fire out after cooking needs one or two wood a day. Trees that are cut and regrow give about 50 a day. The map can't support many fires that never go out, but nothing in the game needs one.

**Stone had almost no use.** People need about five each, once. The map has 218 loose and about 2,900 more in its rocks. Mike then chose [low stone walls](../../features/destructible-environment/low-stone-walls.md), at 6 stone for each metre. If seven people each build 15 m, a hearth and a hammer, they use about 665, a fifth of it all. Taking a whole wall apart gives every stone back.

**Two gathering speeds make trees look wrong.** Firewood from a 9 m broadleaf tree costs about 116 game seconds for each piece. Picking up a branch takes 42 at a named place and 840 at an older woodland patch. With the shorter time everywhere, loose supplies are the quick choice and trees are the large one. A loose pole takes 60 seconds, and one made from a felled 9 m birch takes about 380.

**Gathering time isn't what limits people.** A day's food takes under three real seconds to pick at the shorter speed. Walking, danger and what has grown back matter far more.

## South Ridge comparison (December 26, 2026)

South Ridge (`224 × 192`, `3.0×` the area of the `128 × 112` main map) contains the entire main map in its northwest corner and adds southern and eastern valleys, ridges and old-growth woods. Auditing the freshly built databases (`ol_forge_base` and `ol_forge_bare_ridge`) and `view.json` scenery counts directly shows a sharp split between **map scenery/deposits** (which scale strongly) and **loose gathering patches and wildlife** (which currently remain concentrated inside the main-map core):

| Supply                                 | Main (`128 × 112`)                                              | South Ridge (`224 × 192`, 3.0× area)                                   | Ratio        |
| -------------------------------------- | --------------------------------------------------------------- | ---------------------------------------------------------------------- | ------------ |
| Reachable trees                        | 230 (1 sapling, 114 young, 115 grown, 0 old)                    | 957 (62 sapling, 294 young, 412 grown, **189 old**)                    | **4.16×**    |
| Standing straight poles / branch wood  | 1,300 poles / 689 wood (3,289 if poles split)                   | 8,644 poles / 3,810 wood (21,098 if poles split)                       | **6.65×**    |
| Sustained wood/day from regrowth       | ~41–50 wood/day (supports ~2 nonstop fires)                     | ~182–220 wood/day (supports ~7–9 nonstop fires)                        | **4.4×**     |
| Breakable loose rocks                  | 2,654 stone (106 field, 148 heavy, 25 boulders)                 | 10,186 stone (244 field, 327 heavy, **198 boulders**)                  | **3.84×**    |
| Metal ore rocks (8 surface kinds)      | 55 rocks (96 iron bars, 64 bronze, 8 skysteel, 8 orichalcum)    | 84 rocks (144 iron bars, 96 bronze, 16 skysteel, 16 orichalcum)        | **1.5–2×**   |
| Lost mine mouths (erebite)             | 3 mouths / 1 mine (14 erebite bars)                             | 6 mouths / 2 mines (28 erebite bars)                                   | **2.0×**     |
| Clay banks (refill every 5 days)       | 5 banks (60 clay / 5 days)                                      | 8 banks (96 clay / 5 days, incl. 3 along the southern river)           | **1.6×**     |
| Further country finds (RCR11, 7 kinds) | 26 spots (6 lime, 5 slate, 3 each antler/glass/oak/amber/pearl) | 57 spots (12 lime, 11 slate, 7 each antler/glass/oak/amber, 6 pearl)   | **2.2×**     |
| **Loose berry patches**                | **8 patches (332 berries, +32/day)**                            | **14 patches (548 berries, +56/day — 6 added in outer valley & east)** | **1.75×**    |
| **Loose raw fiber / reeds**            | **7 patches (408 fiber, +28/day)**                              | **12 patches (648 fiber, +48/day — 5 added along south river & east)** | **1.71×**    |
| **Fishing spots**                      | **2 spots (10 fish, +8/day)**                                   | **4 spots (22 fish, +16/day — 2 added along southern riverbanks)**     | **2.00×**    |
| **Loose flint / stone / wood / poles** | **48 flint, 218 stone, 262 wood, 96 poles**                     | **90 flint, 218 stone, 370 wood, 144 poles (8 outer patches added)**   | **1.4–1.9×** |
| **Wildlife (meat and hides)**          | **19 animals (6 deer, 1 stag, 3 wolves, 2 bears, 7 hares)**     | **19 animals (15 hides, ~66 meat — still only in Main core)**          | **1.0×**     |

**What this means for South Ridge play:**

1. **Timber, stone, clay, ore and exploration finds support 2–4× as many people.** Standing timber alone holds enough poles for 288 eight-section camps (vs 43 on Main), breakable stone supports ~1,700 m of low stone walls, and ore plus lost mines equip 5–6 full iron/steel sets and two full rare-metal expeditions.
2. **Outer loose supplies and southern river fishing now support independent outer camps.** Adding 6 outer berry patches (`+216` berries, `+24/day`), 5 outer reed/fiber patches (`+240` fiber, `+20/day`), 2 southern river fishing reaches (`south-river-reach` on the east bank and `lower-river-bend` on the west bank across the southern ford, `+12` fish, `+8/day`), 3 outer loose flint patches (`+42` flint), 3 fallen branch patches (`+108` wood) and 2 fallen straight-pole patches (`+48` poles) raised South Ridge's renewable food ceiling from **~8.1 people** to **~14.8 people** (`10.0` from berries + `4.8` from cooked fish) and fiber renewal from `28` to **`48/day`** (`1` camp every ~47 real minutes), at `+0 B` to the initial camp download (`2.21 MB`) because distant entities stay hidden until approached.
3. **Remaining gap before lasting multi-camp play:** wildlife (deer, hares, wolves, bears) still lives only inside the `128 × 112` northwest core (`15` hides, `~66` meat), so hide and wild meat stay `1.0×` until an outer South Ridge wildlife population is authored.

## Limits of this check

- Growth figures are the most possible. They assume that no patch is ever full.
- Animals also eat each other, so people would get less than all the meat.
- Walking, distance and competition were not measured (except in solo bare-hands playthroughs recorded in the [resources profile](../../worlds/base/resources-and-crafting.md#measured-bare-hands-playthroughs-december-26-2026)).
- Real multi-player use per person each day is still unknown. [NRD-Q13](../../features/destructible-environment/open-questions.md#questions-to-settle-by-playing) asks for it.
