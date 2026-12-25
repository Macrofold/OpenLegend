# Buildings and furniture

[Destructible environment](README.md)

Walls, roofs, doors and furniture break piece by piece. The same rules cover a hut that was there when the world began and one a player built.

This chapter sets the behavior that a building kit must meet. [ND07](../../maintainers/needs-design.md#nd07--editable-buildings-that-become-usable-homes) owns the kit itself: which pieces exist and how people build with them. Light camp barriers already have their own [finished rules](../../worlds/base/editable-shelters.md#damage-repair-and-material-recovery), which stay as they are. [Low stone walls](low-stone-walls.md) have their own chapter and arrive earlier.

## Pieces

A building is made of pieces a person would name: a foundation stone, a post, a beam, a wall section, a door, a window shutter, a roof section, a floor section, a stair. Each one is damaged, repaired and removed on its own. **There is no health bar for a whole building.**

Furniture is usually one piece. A bed, a chest, a table or a loom can be damaged and broken.

**What it is made of decides what harms it.** An axe opens a wooden wall quickly and hardly marks a stone one. Hands harm neither. Weapons that aren't made for breaking things do little.

## What damage does

| Piece                      | Damaged                                                | Nearly broken                      | Broken                                                 |
| -------------------------- | ------------------------------------------------------ | ---------------------------------- | ------------------------------------------------------ |
| Wall section               | Visible gouges. Still blocks people, sight and arrows. | Split and loose. Still blocks.     | An opening. People, sight, sound and weather pass.     |
| Door or gate               | Still works                                            | Hangs badly. Still works.          | The way is open                                        |
| Post or beam               | Still holds                                            | Creaks. What it holds is strained. | What it held [comes down](how-things-break.md#support) |
| Roof section               | Still sheltering                                       | Still sheltering, sagging          | Open to the sky. The ground below gets rain and light. |
| Floor section or stair     | Still walkable                                         | Creaks underfoot                   | A gap. Anyone on it gets the warning first.            |
| Chest or other container   | Still closed                                           | Still closed                       | Open. Its contents spill beside it, unharmed.          |
| Bed, table or work surface | Still usable                                           | Still usable                       | Gone. Whatever was on it is on the ground.             |

**Function lasts until the piece breaks.** A damaged roof keeps the rain out, so players don't need to chase small dents.

**An opening is an opening.** Someone who breaks a wall can walk in, see in and be seen. What people inside know doesn't spread by itself. The newcomer learns what they can now see.

## Bringing a building down

Buildings follow the [support rules](how-things-break.md#support). The player-facing version:

> Everything needs a path down to the ground. Posts and walls hold what is above and near them. Take one away and the game shows you what goes with it.

**A collapse is staged.** Strain shows first: sagging, dust and noise. Then comes the warning, then the fall. A bigger piece warns for longer.

**People inside** hear and feel it. The warning lasts long enough to get out of an ordinary room. Someone who is hit is hurt, as with [anything that falls](how-things-break.md#falling-things). They end up beside the rubble. Nobody is buried.

**Contents survive.** A collapse doesn't destroy stored belongings. They lie among the rubble, where people can reach them.

**Rubble stays.** The wreck gives back part of the material. It is low, slow to walk on, and takes work to clear. It makes modest cover.

## Taking apart, repairing, rebuilding

- **Taking apart** returns every piece in its present condition. The game asks the person to deal with whatever depends on it first, or shows what will come down.
- **Repairing** a damaged piece takes matching material and time. It is always cheaper than replacing it.
- **Rebuilding** a broken piece costs what a new one costs, less what is saved from the rubble. The outline of a piece that has just been lost stays visible to its builder, so they can put it back the same way.

Buildings don't decay with time in this design.

## While people are away

[Existing rules](../../worlds/base/lifecycle-and-protection.md) already say that a building isn't protected just because its owner is offline, and that nobody can attack it while the world is stopped. The rules here don't change that. They do make more things breakable, so three safeguards come with them:

1. **Tell people before they invest.** Building previews already say that barriers can be damaged while the owner is away. Every breakable building piece says the same.
2. **Tell people what happened.** A returning owner finds the actual damage. They can look for evidence and ask those who were there. The game doesn't name a culprit.
3. **Don't make it cheap.** Breaking into a sound house takes real time, makes real noise and gives neighbors a chance to act.

**Each world decides whether homes are safe while their owners are offline.** Mike chose this on December 25, 2026. Whoever sets up a world picks one rule:

| Rule          | What it means                                                                                  |
| ------------- | ---------------------------------------------------------------------------------------------- |
| **Open**      | Buildings can be damaged whenever the world is running, whoever is away. This is today's rule. |
| **Protected** | While every owner of a home is offline, people can't break it.                                 |

- **Players know before they invest.** The rule is shown before someone joins the world, and again in the building preview.
- **Our own world is Open for now.** Mike picks its [final setting](open-questions.md#questions-for-mike) before strangers share it.
- **Protected needs [its own design](open-questions.md#design-tasks) first.** It has to say who counts as an owner, what happens when a fight is already under way, whether accidents count, and what becomes of a home that nobody returns to. Until then, every world is Open.

## Buildings that were already there

A ruin, a cottage and a player's hut follow the same rules. A ruin's pieces simply start damaged. If the story needs one building to survive, the world marks it as [protected](how-things-break.md#what-cant-be-broken), and it must look or say so.
