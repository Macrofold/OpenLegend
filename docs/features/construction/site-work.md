# Site work

[Construction](README.md) · [Planning](planning.md) · [Parts and materials](parts-and-materials.md) · [Building work](building-work.md) · [Holding up and falling down](support-and-collapse.md) · [Rooms and living](rooms-and-living.md) · [Changing and repairing](changing-and-repairing.md) · [Damage and protection](damage-and-protection.md) · [Homes and settlements](homes-and-settlements.md) · [NPC builders](npc-builders.md) · [World settings](world-settings.md) · [Scenarios](scenarios.md) · [Tradeoffs](tradeoffs.md)

Mara wants a cottage on the hillside, with a view of the river. Mara draws a level site, and the plan shows soil coming off the high side and filling the low side, with none left over. A minute later the ground is flat. Then Mara starts a deep pit right beside Tavin's wall, and the game answers "The wall stands on this ground." The answer would be the same if the wall were Mara's own.

Site work is digging, filling, leveling and paving around something you build. It is drawn first and then done, like the rest of a building. Numbers here are the bundled world's starting values, to be tested by playing. Each world [sets its own](../../worlds/base/construction.md#site-work), and a world may allow no digging at all. All times are real time at normal speed.

## What site work can do

| Action         | What you draw                     | What happens                                                                                                                                              |
| -------------- | --------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Level          | An area                           | High ground is cut and low ground filled until it is flat. The plan first offers the height at which the cut equals the fill. You can move it up or down. |
| Cut            | An area and a depth               | Ground is lowered. The soil goes to a heap.                                                                                                               |
| Raise          | An area and a height              | Ground is raised with soil you have.                                                                                                                      |
| Slope          | An edge and how far it should run | A steep edge becomes a ramp or a gentle bank.                                                                                                             |
| Ditch          | A line, a width and a depth       | A long, narrow cut. The soil goes to a heap.                                                                                                              |
| Cellar         | A space under a building          | The soil is dug out, with walls to hold the sides and a way in.                                                                                           |
| Path or paving | A line or an area, and a covering | A surface that is easier to walk on.                                                                                                                      |
| Fill back      | An area dug or raised earlier     | The ground returns to its natural height.                                                                                                                 |

Before any work begins, each action shows where it reaches, how deep it goes, how much soil will be dug, how much is needed as fill, what is left over or missing, and the number of loads. How much soil makes a load is not settled ([CON-N03](README.md#needs-design)).

**One press works through the whole drawn area.** The character goes on until it is finished, the player moves or presses Stop, or something [interrupts them](building-work.md#interruptions). Several people can work on one area, each on their own patch.

**Pace.** Work is counted in **patches**. In the bundled world a patch is 1 x 1 m and 0.25 m deep, which is a quarter of a cubic meter. A patch is only a measure. The ground isn't divided into squares, and half a patch takes half the time.

| Work                                                       | Bundled world                                                  |
| ---------------------------------------------------------- | -------------------------------------------------------------- |
| Dig one patch of soil and put it on a heap beside the work | 2 s                                                            |
| Dig one patch of stony ground                              | 6 s                                                            |
| Dig bedrock                                                | Not possible                                                   |
| Place one patch of soil when raising or filling            | 2 s                                                            |
| Lay one square meter of path                               | 2 s                                                            |
| Tool                                                       | None for the first 0.25 m of depth. A digging tool below that. |

**Anything buried stops the work.** Digging may uncover real things that were already there. It never destroys belongings, a body or a grave. The work stops with "Something is buried here." The digger can go around it, or deal with what was found as a separate, deliberate act.

**Trees, stumps and rocks** in the drawn area are shown before work begins. Clearing one is ordinary work with its ordinary yield. None vanishes because the ground was leveled. A standing tree holds the ground at its foot in the same way as [a standing part](#digging-near-buildings), so it is felled first or left with its ground.

## Where and how far

**Site work belongs to something:** a building, path, ditch, garden, bank or bridge that is planned or already standing. It can't be done for its own sake in the middle of nowhere. A world sets how far from that thing it may reach, and how far below or above the natural ground.

| Limit                                             | Bundled world                                            |
| ------------------------------------------------- | -------------------------------------------------------- |
| Distance from the edge of the thing it belongs to | 10 m                                                     |
| Depth below, or height above, the natural ground  | 3 m                                                      |
| Cellar                                            | One level, 2.4 m deep, only under a building's footprint |
| Tallest steep edge without a slope or a wall      | 1 m                                                      |

**Natural ground** means the ground as it was before anyone's site work. Digging 3 m, waiting a week and digging again doesn't go deeper.

**Who may do it.** Site work for a building is part of its building plan, so drawing it and doing it need the [same rights](homes-and-settlements.md#caretakers-and-rights) as any other part of that plan. Anyone may dig a ditch or lay a path of their own on open ground, because [nobody claims land by building](homes-and-settlements.md#four-different-questions).

**When.** Ground that a part will stand on is shaped before that part is fitted.

**There are no tunnels.** Nobody can dig sideways into a hill under a roof of earth, or cut into a cliff beyond the limits above.

**A hole is never a mine.** Digging gives soil to fill with, and stony ground gives stony soil. Stone, clay and ore for use come from ordinary gathering. Otherwise the best quarry would be somebody's garden.

**Steep edges.** An edge higher than the world's limit must be a slope of 45 degrees or gentler, or be held by a retaining wall. The plan shows the line the ground would slip back to. If someone digs a 2 m hole with no wall, its sides slip to 45 degrees as it is dug, so the hole ends 2 m wider on every side. That extra soil is counted in the plan. **Ground slips only while it is being dug, never later.** A finished bank doesn't fail one night without a cause.

## Soil is real

Soil dug from one place is the soil that fills another. Digging makes a heap or a load. Raising needs soil from somewhere. One patch dug is one patch to use: soil neither swells nor shrinks. Leveling always uses the high side to fill the low side first. What is left over is a heap, which can be moved, used or spread.

The plan shows where the heap will lie, and the player can move it. A heap can't be put where it would close a door, a way out, or the last way through a [kept-clear place](damage-and-protection.md#building-used-to-harm-others) ([CON-Q04](README.md#open-questions)).

### Leveling the cottage's site

Mara's site is 5 x 4 m. The hill falls evenly along the 5 m side, 20 cm for every meter, so one end is 1 m higher than the other. Mara levels it at the middle height.

Take the site in five strips, each 1 m long and 4 m wide, starting at the high end:

| Strip     | Ground compared with the new level         |     Soil cut |  Soil filled |
| --------- | ------------------------------------------ | -----------: | -----------: |
| 1         | 0.4 m above, on average                    |     1.6 cu m |              |
| 2         | 0.2 m above                                |     0.8 cu m |              |
| 3         | Half is 0.05 m above, half is 0.05 m below |     0.1 cu m |     0.1 cu m |
| 4         | 0.2 m below                                |              |     0.8 cu m |
| 5         | 0.4 m below                                |              |     1.6 cu m |
| **Total** |                                            | **2.5 cu m** | **2.5 cu m** |

- **Strip 1, worked out:** 1 m x 4 m x 0.4 m = 1.6 cubic meters. In strip 3, each half is 0.5 m x 4 m x 0.05 m = 0.1.
- **The cut equals the fill.** Nothing is left over and nothing is missing.
- **In patches:** 2.5 ÷ 0.25 = **10 patches** dug and 10 placed.
- **Time:** 10 x 2 s to dig and 10 x 2 s to place is **40 seconds**. With walking from one side to the other, the target is about a minute.
- **Tool:** the ground is cut 0.5 m deep at the high end, so Mara needs a digging tool there.
- **Edges:** a bank 0.5 m high is left at each end. That is under 1 m, so neither needs a slope or a wall.

**Made ground.** Raised soil carries a light building at once. The timber and wattle cottage can stand on it the moment it is level. Heavy walls, in the bundled world turf, cob, stone and brick, need a footing that reaches down to natural ground. If this cottage were stone, its walls on the low half would need footings, up to 0.5 m deep at the low end.

### A cellar

Mara adds a cellar under the whole cottage, on level ground: 5 x 4 m, measured outside the cellar walls, and 2.4 m deep.

- **Soil:** 5 x 4 x 2.4 = **48 cubic meters**, or 48 ÷ 0.25 = **192 patches**.
- **Digging time:** 192 x 2 s = 384 s, or **6 minutes 24 seconds** alone. Four people take about a quarter of that, 1 minute 36 seconds. In stony ground, one person needs 192 x 6 s, a little over 19 minutes.
- **Where the soil goes:** 48 cubic meters is a lot. It would raise a terrace of 12 x 8 m by half a meter. The plan asks where to put it before the first patch is dug.
- **Walls:** the sides are 2.4 m high, so they must be held. Stone walls around the edge take 12 sections to a row and two rows, which is 24 sections. That is 24 x 6 s = 2 minutes 24 seconds of fitting and 24 loads of stone.
- **Order:** the plan has each side walled, a stretch at a time, so that no tall side is ever left unheld.
- **Way in:** stairs, a ladder or a hatch must be in place before the floor above closes the cellar. Otherwise that floor is refused, because it would leave [no way out](building-work.md#a-way-out).
- **Light:** a cellar is dark unless it has an opening or a lamp.

### A ditch and a terrace

Ada digs a ditch beside a garden, 10 m long, 1 m wide and 0.5 m deep. That is 10 x 1 x 0.5 = 5 cubic meters, or 20 patches: 40 seconds of digging.

Ada wants the soil for a terrace of 4 x 3 m, raised 0.5 m. It needs 4 x 3 x 0.5 = 6 cubic meters. The plan says 1 cubic meter is missing. Ada draws the ditch 1.2 m wide instead, which gives 10 x 1.2 x 0.5 = 6, and now it comes out even.

The ditch is a shape in the ground. Anyone can see it and climb through it. It doesn't drain the garden, because [water doesn't flow](#water) through it.

### Holding a bank with a wall

Joss cuts a flat yard into a hillside, which leaves a bank 1.5 m high and 5 m long. That is over 1 m, so the plan offers two answers:

| Answer               | Work                                                                                                            | What it costs                                |
| -------------------- | --------------------------------------------------------------------------------------------------------------- | -------------------------------------------- |
| Slope at 45 degrees  | Half of 1.5 x 1.5 m, along 5 m, is 5.625 cubic meters, or 22.5 patches: 45 seconds                              | The slope takes up a strip 1.5 m wide        |
| Stone retaining wall | 5 m takes 3 sections to a row. Sections are at most 1.2 m high, so 1.5 m takes two rows: 6 sections, 36 seconds | 6 loads of stone, and the whole yard is flat |

A retaining wall is an ordinary wall made of ordinary parts. It stands on the ground at the foot of the bank and follows the [support rules](support-and-collapse.md#three-questions). If it is later taken down or broken, the bank stays as it is, because ground slips only while it is being dug. Nobody can dig that bank further without a slope or a new wall.

**Undoing takes real soil too.** To fill Ada's ditch back, someone needs 6 cubic meters of soil. If the terrace is still wanted, it must come from somewhere else. A cellar can be filled only when no people, animals or goods are in it. Taking a building down leaves the ground as it was shaped.

## Building on a slope

When a building is drawn on uneven ground, the plan offers whichever of these three ways are possible there. It says which needs the least work for this building in this place, and the player chooses. Least work means the shortest total time to dig, place and fit. The loads are shown beside it.

| Way                     | What it does                                                                                                             | When it needs the least work                                                                                |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------- |
| **Level the ground**    | Cuts the high side and fills the low side. The floor can be plain earth.                                                 | The ground is soil and the slope is gentle, so there is little to dig.                                      |
| **Posts reaching down** | Leaves the ground alone. Posts on the low side are longer, in the bundled world by up to 1.5 m. The floor must be built. | Digging is slow or impossible, as on stony ground or bedrock, the walls are light, and the posts can reach. |
| **Raised stone base**   | A low stone wall makes up the difference and carries the building.                                                       | Digging is slow or impossible, and either the walls are heavy or the drop is more than posts can reach.     |

The same 5 x 4 m cottage in three places, in the bundled world:

- **Soil, falling 1 m.** Leveling takes 40 seconds and no material. Longer posts take no longer to fit, but they need a raised floor: twelve sections and the four floor beams under them, at 3 seconds each, take 48 seconds. Leveling is named as the least work.
- **Stony ground, falling 1.4 m.** Leveling means 3.5 cubic meters, or 14 patches: 14 x 6 s to dig and 14 x 2 s to place, 112 seconds. The raised floor still takes 48. Posts are named.
- **Bedrock falling 1 m, with stone walls.** Nothing can be dug, and heavy walls can't stand on timber posts. The base is the only way offered, and the plan says why.

**Floors are level** unless the player asks for something else. Floors in one building may be at different heights, joined by steps. On the first site, Mara could split the cottage into two 2.5 m halves with floors 0.5 m apart. Each half then needs only 0.625 cubic meters cut, 1.25 in all. That is half the digging.

**Fences and walls** can follow the slope or go down it in level steps. The player chooses, and the plan shows both.

## Digging near buildings

**Nobody can dig away the ground that a standing part rests on while that part stands on it.** This covers every standing part, such as a post, a wall section, a fence post or a bridge pier. The answer names the part: "The wall stands on this ground." If the character can't know the part is there, such as a neighbor's cellar wall deep underground, the plan shows nothing. Digging then stops there with only "Something's in the way."

**It is a physical reason, like a rock in the way.** It isn't permission, and it has nothing to do with whose building it is. The answer is the same for a stranger, a helper, an NPC, the person who built the wall and the building's own caretaker. The message never says who looks after the building, because that plays no part in it.

In the bundled world, the protected ground reaches 1 m around the part's foot.

There are two ways to dig there:

1. **Remove the part first.** A caretaker can [take it down](changing-and-repairing.md#take-down). Anyone else would have to [break it](damage-and-protection.md#breaking-a-part), with the time and noise that takes. Then nothing stands there, and the ground is ordinary ground.
2. **Give the part a deeper footing.** Then the ground beside it can be dug as far down as the bottom of the new footing, and no further.

**A bank that would slip counts as digging.** Mara wants a hole 2 m deep beside Tavin's wall, in the bundled world.

| What Mara draws                                           | Result                                                                                                                                                                                          |
| --------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A hole starting 0.5 m from the wall                       | Refused at any depth, because it cuts into the protected meter.                                                                                                                                 |
| A hole starting 1 m from the wall, with no retaining wall | Refused. Its side would slip back 2 m and take the ground from under the wall.                                                                                                                  |
| The same, with a retaining wall holding that side         | Allowed by this rule. The proposed rule about [building within 1 m](damage-and-protection.md#building-used-to-harm-others) of someone's home is separate ([CON-Q04](README.md#open-questions)). |
| A hole whose bottom starts 3 m from the wall              | Allowed. The side slopes up over 2 m and stops at the protected meter.                                                                                                                          |

**A cellar under a house that already stands** follows the same rule, so its plan works in this order: a footing and a stretch of cellar wall go in under each standing part, one stretch at a time. Once a part rests on the new wall, the soil beside it can be dug. The house never stands on nothing. Mara can do this under Mara's own cottage. Doing it under Tavin's means fitting parts to Tavin's building, which needs [Tavin's agreement](homes-and-settlements.md#neighbors) under the proposed rule ([CON-Q04](README.md#open-questions)).

**Filling against a building.** Its caretakers, and people they allow, may raise ground against it. A bank halfway up a blank wall is fine. A bank across the only door is refused with the same words as a wall there: "This would leave no way out of here."

**Soil near someone else's building follows the same proposed rule as parts.** Nobody may raise ground or put a heap against a building someone else looks after, or within 1 m of one that has a roof or closes in a space, unless a caretaker agrees ([CON-Q04](README.md#open-questions)). Otherwise a stranger could bury a window, or build a ramp of earth to the roof. The answer is the one for parts: "Someone looks after this building. Ask them first."

## Water

- A hole that opens into a river, lake or pond fills to the same level as that water. If any ground is left between them, the hole stays dry.
- Digging never drains a river or lake, and never floods ground outside the hole.
- Rain doesn't fill holes, ditches or cellars.
- Water in a hole doesn't flow. Ada can join a ditch to the river, and it fills and lies still. Moats with a current, drains, watering a field and floods are not designed yet ([CON-N04](README.md#needs-design)).

## Paths

A path makes walking easier than rough ground. Two kinds exist:

- **Laid:** drawn as a line or an area and covered with soil, gravel, stone or planks. A path 12 m long and 1 m wide from Mara's door to the road is 12 square meters, so 24 seconds of work in the bundled world. The covering is real material and comes back when the path is taken up.
- **Worn:** appears by itself where people keep walking the same line. It needs no plan and belongs to nobody. How much walking it takes, and whether an unused path fades, is not designed yet ([CON-N20](README.md#needs-design)).

How much faster a path is belongs to [travel](../../worlds/base/navigation.md#ground-travel-and-map-sharing). Anyone can use any path. **Laying a path gives no claim to the land** under it or beside it. People learn of a new path by seeing it or being told, like any [change to the land](../navigation/geography.md#changing-the-landscape).

## What happens when

| Situation                                                         | What happens                                                                                                                                                                                                                                                                                                                                                         |
| ----------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Work stops halfway                                                | Every finished patch stays as it is, and the soil dug so far is in the heap. The patch under way isn't dug. Nothing fills back by itself.                                                                                                                                                                                                                            |
| Two people reach for the same patch                               | The first to begin has it. The other takes the next one.                                                                                                                                                                                                                                                                                                             |
| A person, animal or object is where someone is digging or filling | The work waits, then stops, as when [something is in the way](building-work.md#people-and-things-in-the-way). Ground is never dug from under anyone, and nobody is buried.                                                                                                                                                                                           |
| There isn't enough soil to finish raising                         | The plan said so beforehand. Work goes on until the soil runs out, then stops and names the amount missing.                                                                                                                                                                                                                                                          |
| Soil is left on ground another person uses                        | It is a real heap. It can lie there unless it closes a door, a way out or a kept-clear place, or is [too near a building](#digging-near-buildings) someone else looks after ([CON-Q04](README.md#open-questions)). Anyone can move it. The neighbor can object, as with [anything left there](../goals-and-intentions/property-and-exchange.md#crossing-a-boundary). |
| A heap would block a door                                         | It can't be put there. The player picks another spot before digging goes on.                                                                                                                                                                                                                                                                                         |
| Someone digs under a tree                                         | The tree stands on that ground. Fell it first, or dig outside its ground.                                                                                                                                                                                                                                                                                            |
| Someone fells the tree but leaves the stump                       | The stump is shown and must be cleared as ordinary work before that spot can be leveled.                                                                                                                                                                                                                                                                             |
| A cellar would reach under a neighbor's land                      | A cellar can only lie under its own building's footprint. No line on the ground counts, only standing parts: digging may not touch the ground they rest on.                                                                                                                                                                                                          |
| The plan reaches the edge of the world                            | "Can't go here" beyond the edge. The rest can still be dug.                                                                                                                                                                                                                                                                                                          |
| Digging reaches bedrock                                           | It stops there. The finished part stays, and the plan offers posts, a stone base or a shallower depth.                                                                                                                                                                                                                                                               |
| It is winter                                                      | Digging takes the same time. Seasons don't harden the ground in the bundled world.                                                                                                                                                                                                                                                                                   |
| The digger has no digging tool                                    | They can dig the first 0.25 m in the bundled world. Then: "You need a digging tool to go deeper."                                                                                                                                                                                                                                                                    |
| A ditch is dug as a trap                                          | It is visible. In the bundled world, a person can climb out of anything up to 1.5 m deep, and out of anything deeper by cutting a step, with no tool. Sides that can't be cut, such as stone walls, can be [forced from inside](damage-and-protection.md#building-used-to-harm-others) by someone with no other way out.                                             |
| An animal is in a deep hole and can't climb                       | It stays until someone makes a slope or opens a side. Digging never starts under an animal.                                                                                                                                                                                                                                                                          |
| A ditch would cross a road                                        | Refused if it closes the last way through a kept-clear road ([CON-Q04](README.md#open-questions)). With a wide enough bridge fitted first, it is allowed.                                                                                                                                                                                                            |
| Someone fits a post to stop another person's digging              | It protects only the ground at its own foot, 1 m around in the bundled world. The digger can go around it, ask for its removal, or [break it](damage-and-protection.md#breaking-a-part) like any part.                                                                                                                                                               |
| A wall is broken by force and the ground under it is then dug     | Allowed. Nothing stands there now. Breaking the wall had its own time, noise and evidence.                                                                                                                                                                                                                                                                           |
| The building that site work belonged to is gone                   | The shaped ground stays. More work there needs something planned or standing nearby.                                                                                                                                                                                                                                                                                 |
| A cellar's walls are taken down                                   | A part that rests on them loses its support by the [ordinary rule](support-and-collapse.md#when-support-is-lost). The ground at the sides stays as it is.                                                                                                                                                                                                            |
| Goods are in a cellar that someone wants to fill                  | Refused with "Something's in the way" until they are moved.                                                                                                                                                                                                                                                                                                          |
| A graveyard or a buried chest lies in the drawn area              | If the character knows of it, the plan shows it. If not, the work stops on reaching it.                                                                                                                                                                                                                                                                              |
