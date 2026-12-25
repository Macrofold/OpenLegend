# Shaping the ground

[Destructible environment](README.md)

People can dig soil out, pile it up and level it. That is enough for a ditch round a camp, a bank to stand behind, a flat floor on a slope or a ramp over a ledge. It isn't enough to tunnel or to carve away a hill.

This is the last stage of the design. It depends on a [working test](open-questions.md#design-tasks) of changing ground in the installed Unreal version.

Limits, times and amounts for the bundled world are in its [profile](../../worlds/base/natural-resources.md#soil).

The ground is divided into square **spots**. A **step** is the smallest change in height. In the bundled world a spot is one meter square, and a step is a quarter of a meter.

## What people can do

| Action    | What it does                                                                                                          |
| --------- | --------------------------------------------------------------------------------------------------------------------- |
| **Dig**   | Lowers one spot by one step and gives one load of soil                                                                |
| **Raise** | Uses one load of soil to lift one spot by one step                                                                    |
| **Level** | Brings a marked area to the height of the ground at the person's feet. It digs the high spots and fills the low ones. |
| **Slope** | Makes an even ramp between two marked points                                                                          |

The player marks the area on the ground and sees the finished shape before work begins. The preview says how much soil is left over or missing, how long it takes, and what is in the way. Work goes one step at a time and can stop at any point.

The bundled world uses the same [steady or aimed](working-with-tools.md) way of working. Hands can dig soft soil slowly. A digging stick is better, and a spade is best.

## Limits

- **One height for each spot.** The ground can go up or down but can't fold over itself. So there are no tunnels, caves or overhangs.
- **Only so far from the original.** Each spot can be lowered or raised by a set amount from where it began, however many people work on it.
- **Soil won't stand upright.** One spot can be only so much higher than the next. Work that would make a steeper edge is refused: “Widen it first.” A deep ditch therefore has to be wide.
- **Digging stops at rock.** Some places have thin soil. The spot shows stone and can go no lower. [Quarrying](rocks-and-mining.md) is separate work.
- **Not in sand or water.** Loose sand and stream beds don't hold a shape.

When a limit stops the work, the person is told which one. “You've hit rock.” “This is as deep as you can dig here.” Nothing already dug is ever undone to make room for new work.

## Where soil goes

**Soil is moved. It isn't created or destroyed.** Digging a ditch gives the soil to build the bank beside it.

- A load of soil is bulky. A person can carry only a few.
- If the worker can't carry more, the soil is heaped at the edge of the area as the work goes on. A heap is ordinary soil that anyone can use.
- Rubble from a quarry can be used as fill in place of soil.

## What it does to the world

- **Walking.** Gentle slopes are easy. Steep ones slow people down, and the steepest stop them. That is what makes a ditch and bank useful. The same limits apply to everyone, including the builder, animals and attackers.
- **Seeing and hearing.** A bank hides people behind it. Standing on it gives a view.
- **Building.** Building pieces need ground they can stand on. Leveling makes more sites possible.
- **Remembering.** People [remember the ground](../navigation/geography.md) as they last saw it. A new ditch can surprise someone.
- **Growing.** Bare soil turns green again after a while. The shape stays. Seedlings may come up on it later, like anywhere else.

Digging doesn't find treasure, clay or ore by chance. If a world puts something in the ground, it shows [signs](rocks-and-mining.md#flint-ore-and-other-seams) on the surface.

## What digging can't disturb

| In the way                                                | Outcome                                                                                                                                     |
| --------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| A building piece standing on the spot, or right beside it | Digging and raising are both refused. “This ground holds up Mara's wall.” The name appears only if the character knows whose it is.         |
| A standing tree or a stump                                | Refused close to its trunk. Fell the tree and dig out the stump first.                                                                      |
| A boulder or heavy stone                                  | Refused under it and close to it. Break it up first.                                                                                        |
| Items, piles and logs                                     | They settle onto the new surface.                                                                                                           |
| A person or animal on the spot                            | Work waits for them to move. Nobody can be lifted or dropped by someone else's digging.                                                     |
| Seedlings, grass and shrubs                               | Removed. The preview shows seedlings.                                                                                                       |
| Water nearby                                              | Refused where the hole would fill. “Water would flood this.” Moats that hold water need [their own design](open-questions.md#design-tasks). |
| A grave or a protected place                              | Refused, with the reason                                                                                                                    |
| The edge of the playable land                             | Refused close to it, so the ground always meets the scenery beyond                                                                          |

So nobody can dig a wall down or pile soil up against it to walk over. People level a site before they build on it. Digging away the ground under someone else's wall is refused for now. It would be an attack on the building. [Buildings and furniture](buildings-and-furniture.md) has to settle how that works first.

## Getting out

A person in a pit can always climb out. If every side is too steep, they can cut footholds with their hands. It is slow, and they can be seen and heard doing it. A pit is a delay. It can't be a prison.

Animals that stumble into a pit look for a way out by the ordinary rules. If there is none, they stay there. A pit trap for animals can work this way, but [trapping](open-questions.md#design-tasks) needs its own design before the game teaches it.

## Dug land in a shared world

Changes to the ground last forever, so careless digging could leave a common place ugly and hard to cross. These rules keep it in check:

- Digging takes real time and leaves a heap that has to go somewhere.
- Anyone can fill a hole in. Filling is as easy as digging.
- The depth and height limits keep damage repairable.
- Digging up a shared path is plain to see. The people who use it can object, fill it in or [step in](people-and-property.md).
- A world can [protect](how-things-break.md#what-cant-be-broken) a place outright. The spot then says so before anyone digs.
