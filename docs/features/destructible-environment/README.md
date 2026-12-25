# Trees, rocks and a world you can change

| Status      | Current progress                                                                                                                                                                              | Last updated |
| ----------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| In progress | The behavior and the [technical design](../../projects/destructible-environment-tech-design.md) are written. [Delivery](../../maintainers/destructible-environment.md) says what works today. | 2026-12-25   |

Ada needs poles for a fence. She finds a birch by the stream and sees her neighbor's hut on the far side, so she walks round and cuts from there. The trunk cracks and comes down away from her, onto the open bank, with a crash that people hear across the valley. She takes the poles from the trunk and leaves the stump. When she comes back weeks later, a new tree is growing from it. The gap is still there, and her neighbor can now see the ford from the door.

This is the behavior specification for **things in the world that people can cut, break, clear, plant and reshape**. It covers trees, rocks, plants, buildings, furniture and soil. It applies to players and NPCs alike.

## Why these belong together

Trees, rocks, walls and soil look like separate features. They share the same hard questions:

- What does each blow or cut do, and does it last?
- What holds a thing up, and what happens when that goes?
- What is left behind, and who can use it?
- What can now be seen, heard, reached or blocked?
- What do people who weren't there still believe?

So the answer is **one shared set of rules** for damage, support, failure, leftovers and evidence. [How things break](how-things-break.md) owns it. Each kind of thing then adds what makes it different. A tree falls and grows back. Rock splits and stays gone. A roof needs its posts. Soil moves from one place to another.

The light camp barriers people build today already follow an early version of these rules. They keep their [current numbers and behavior](../../worlds/base/editable-shelters.md#damage-repair-and-material-recovery).

## Reading the specification

| When you need to know …                                                            | Read                                                                       |
| ---------------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| What every breakable thing has in common, including support, warnings and collapse | [How things break](how-things-break.md)                                    |
| How cutting and breaking work, by click or by your own swings, alone or together   | [Working with tools](working-with-tools.md)                                |
| How a tree is cut, falls and becomes wood                                          | [Trees](trees.md)                                                          |
| How stones, boulders and rock faces are worked, and where flint and ore come from  | [Rocks and mining](rocks-and-mining.md)                                    |
| What a low stone wall does, and how to build one                                   | [Low stone walls](low-stone-walls.md)                                      |
| What grows back, how fast, where it won't, and how planting helps                  | [Regrowth and planting](regrowth-and-planting.md)                          |
| How walls, roofs and furniture are damaged, repaired and brought down              | [Buildings and furniture](buildings-and-furniture.md)                      |
| How people dig, raise and level soil, and the limits on it                         | [Shaping the ground](shaping-the-ground.md)                                |
| How NPCs do this work, who minds, and what counts as someone's tree                | [People and property](people-and-property.md)                              |
| What the player sees, hears and is told, and what art and sound are needed         | [What players see and hear](what-players-see-and-hear.md)                  |
| The exact outcome of an unusual situation                                          | [Situations and outcomes](situations.md)                                   |
| Why these rules were chosen and what was turned down                               | [Alternatives and tradeoffs](tradeoffs.md)                                 |
| What is still undecided or needs its own design                                    | [Open questions and design tasks](open-questions.md)                       |
| How it is built                                                                    | [Technical design](../../projects/destructible-environment-tech-design.md) |

These chapters describe behavior that any world built on the engine can use. The bundled world's own species, tools, times and amounts are in its [natural resources profile](../../worlds/base/natural-resources.md). Examples here use that world.

## One tree from start to finish

1. **Choose a tree.** Selecting one shows its kind and size, how long the job takes and whether your tool is good enough.
2. **Cut.** Click once and your character works until the tree is down. They pick a side that drops it clear of buildings, and tell you if there isn't one. Or swing the axe yourself, which is somewhat faster.
3. **See where it will land.** A strip on the ground shows it. The tree falls away from whoever makes the last cut, so standing on another side makes it land somewhere else.
4. **Step clear.** The trunk cracks before it goes. Anyone in the strip has time to walk out of it.
5. **It lands.** The trunk can hurt people and animals and break light structures.
6. **Use it.** Gather straight poles from the trunk and wood from the branches.
7. **Leave or clear the stump.** A living stump grows a new tree. Digging it out frees the ground.
8. **The world has changed.** People can see and walk where the tree stood. Someone who hasn't been back still remembers it standing.

## Decisions already made

Mike chose the first five on December 24, 2026 and the last six on December 25.

| Question                                           | Decision                                                                                                                                                                                                                                        |
| -------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Which trees are real?                              | **Every tree you can walk up to.** Each one is real, can be cut and stays cut. Young trees and larger block the way, and people push past seedlings and saplings. Only trees beyond the edge of the playable land are scenery.                  |
| What comes back?                                   | **Trees do. Rock doesn't.** Trees return as real seedlings that take game weeks or longer to mature. Planting helps, and clear-cut land recovers slowly. Mined rock stays gone, so people move on, work another outcrop or trade.               |
| How does the work feel?                            | **Steady work, with optional swings you aim.** One click keeps the character working at a normal pace. Taking over lets you choose where to cut, which decides which way the tree falls, and work somewhat faster. NPCs follow the same rules.  |
| How far does destruction go?                       | **Objects, buildings and a little of the ground.** Trees, rocks, furniture, walls and roofs break and collapse piece by piece. People can also raise, lower and flatten soil within limits. Digging tunnels and caves anywhere is not included. |
| What comes first?                                  | **Trees and rocks.**                                                                                                                                                                                                                            |
| Do players pick which way a tree falls?            | **No. The cut decides.** A tree falls according to which side was cut. With one click the character picks a sensible side. The player is warned only if it would hit something.                                                                 |
| Can a falling tree or roof kill a person?          | **No.** It can hurt them badly and always leaves them a little health. Animals can die.                                                                                                                                                         |
| Do berries and reeds grow back?                    | **Yes, together with the trees.** Picked patches slowly refill to what they held at the start, and never beyond it.                                                                                                                             |
| Are homes safe while all their owners are offline? | **Each world decides.** Players are told before they build. Our own world keeps today's rule, which gives no protection, until Mike picks its final setting.                                                                                    |
| Do fish come back?                                 | **Yes, together with the trees.** Fish swim in from up and down the river until a fishing place holds what it held at the start.                                                                                                                |
| What is stone for before stone buildings arrive?   | **Low stone walls.** They come with breaking loose rock. They slow people and animals, and don't shut them out.                                                                                                                                 |

Every other rule here is a design choice made to fit those decisions. Choices that Mike may want to revisit are listed under [open questions](open-questions.md).

## Principles

1. **What you see is what is there.** If you can walk up to a tree or a boulder, it is real and can be worked. If something can't be, it must look different or say why.
2. **Changes last.** A felled tree stays felled in every view, after every reconnect and for every visitor. Only regrowth or planting puts a new tree there.
3. **Effort counts.** A half-finished cut stays half finished. Anyone can carry on with it.
4. **Attention saves time and never makes material.** Playing closely is faster and safer. It doesn't produce more wood.
5. **Warnings come first.** Danger is fair when people can see it, hear it and get clear.
6. **Everyone follows the same rules.** NPCs cut real trees with real tools. They have no hidden supply.
7. **Being able to is not the same as being welcome to.** The world decides what is possible. People decide how they feel about it.

## What is included

| Stage                          | What players get                                                                                                                           | Can start when                                                                                                                         |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------- |
| **1. Felling trees**           | Every reachable tree is real. People can cut it, gather its poles and wood, clear the stump and see the land change. NPCs can do the same. | The [technical design](../../projects/destructible-environment-tech-design.md)                                                         |
| **2. Regrowth and planting**   | Stumps sprout, trees grow back where they stood, and planting speeds that up. Berry and reed patches and fishing places refill.            | Stage 1. It must arrive before any shared world meant to last                                                                          |
| **3. Breaking loose rock**     | People pick up field stones, break boulders where they lie and stack loose stone into low walls.                                           | The shared rules from stage 1                                                                                                          |
| **4. Quarrying outcrops**      | People work rock faces back block by block, find flint and other seams, and leave a changed cliff.                                         | Stage 3, plus a way to change where people can stand and walk                                                                          |
| **5. Buildings and furniture** | Walls, roofs and furniture break piece by piece, warn before they collapse and can be repaired.                                            | The shared rules, plus the building kit in [ND07](../../maintainers/needs-design.md#nd07--editable-buildings-that-become-usable-homes) |
| **6. Shaping the ground**      | People dig ditches, raise banks and level sites within limits.                                                                             | A working test of changing ground in the installed Unreal version                                                                      |

Stages 5 and 6 don't depend on each other. Each stage is complete on its own and leaves no half-working controls behind.

### Not included

- Tunnels, caves or overhangs that people dig.
- Forest fires. [Heat and materials](../../projects/heat-and-materials-feature-spec.md) owns burning.
- Storms that blow trees down, seasons, and trees that catch disease.
- What ore, clay and hide become. [Resources, metals and making things](../resources-and-crafting/README.md) covers that.
- Tools that wear out.
- Moving whole logs and heavy stones, by hand, cart, sled or rope.
- Climbing trees, or building in them.

[Open questions](open-questions.md) says which of these need their own design later.

## How it fits with other features

| Feature                                                                                                                | What changes                                                                                                                                                                                          |
| ---------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [Gathering supplies](../../worlds/base/first-playable-survival.md)                                                     | Loose branches, poles and stones stay the quick first source. Felling becomes the steady source of wood. Every poor starting point still works with bare hands.                                       |
| [Camp construction](../../worlds/base/editable-shelters.md)                                                            | Standing trees occupy building ground until they are cleared. Falling trunks can damage camp barriers. Low stone walls need no poles or fiber, and are easier to cross than a fence.                  |
| [Finding a way](../navigation/README.md)                                                                               | Standing trees are part of the ground people know. A felled tree opens a route. People learn this the ordinary way.                                                                                   |
| [Noticing and remembering](../noticing-and-remembering/README.md)                                                      | A crash, a new gap or a missing tree is evidence. It gives nobody knowledge they didn't see, hear or get told.                                                                                        |
| [Hearing](../../worlds/base/physical-sound.md)                                                                         | Chopping, cracking and falling make real sounds that can give someone away.                                                                                                                           |
| [Seeing](../../worlds/base/vision-and-gaze.md)                                                                         | Trunks block sight. Leaves thin it. Clearing trees takes away cover.                                                                                                                                  |
| [Property](../goals-and-intentions/property-and-exchange.md) and [cooperation](../goals-and-intentions/cooperation.md) | People can work a tree together, promise wood, ask before cutting, or object afterward.                                                                                                               |
| [Changing supplies](../../projects/changing-supplies-feature-spec.md)                                                  | That proposal covers food that spoils and berries that ripen again. This design now decides [which patches refill](regrowth-and-planting.md#other-plants) and how fast. Nothing appears from nowhere. |
| [River fishing](../../worlds/base/river-fishing.md)                                                                    | Fishing places [refill](regrowth-and-planting.md#fish). Tools, casts and cooking stay the same.                                                                                                       |
| [Stats](../../projects/authored-stats-feature-spec.md)                                                                 | Hunger slows this work through the existing work-rate rule. Strength and skill join when that project adds them.                                                                                      |

## Maintained records

- [Delivery tasks and acceptance](../../maintainers/destructible-environment.md) · [Limits](../../limits/destructible-environment.md) · [Bundled world profile](../../worlds/base/natural-resources.md)
- [What other games teach us](../../research/natural-resources-and-destruction/README.md) · [Unreal world interaction research](../../../research/art-production/world-interaction.md)
- Existing barrier design: [behavior](../../projects/editable-shelters-feature-spec.md) · [technical design](../../projects/editable-shelters-tech-design.md#11-first-playable-camp-construction-and-defense)
- [Technical design](../../projects/destructible-environment-tech-design.md): what each part of the code does, what is saved and sent, and the experiments that still need a measurement
