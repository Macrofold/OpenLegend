# What players see and hear

[Destructible environment](README.md)

A player should be able to tell what can be worked, how it is going and what is about to happen by looking and listening. Text and icons support that. They don't replace it.

The example sentences here show the meaning that each message must carry. Final wording follows [player-facing language](../../ui-ux/player-facing-language.md).

## Before starting

Selecting a tree or rock gives a short, plain description and the jobs it allows:

> **Grown birch.** Cut down: about 25 seconds.

> **Boulder.** Break up: about 1 minute. A maul is three times as fast.

- What can't be done is shown with its reason. The control isn't just missing.
- Selecting doesn't reveal who owns a thing, what is behind it or what is inside rock.

**Choosing between things that overlap.** The pointer picks the nearest trunk under it. A faint outline shows which one is meant before the click. Leaves and grass never steal the pointer from a trunk behind them.

## While working

- **The character's movements match the job.** The tool meets the wood, and chips fly from that spot.
- **The time left** is shown, as for any other work.
- **Each hit sounds like its result.** A biting cut, a stone strike and a nearly finished trunk all sound different.
- **The strip** where a tree will land is visible to the player who is cutting it.

## Damage

A person can tell a whole tree or boulder from one that someone has started on, and from any side:

| State       | Tree                        | Boulder                  | Wall or roof                                                    |
| ----------- | --------------------------- | ------------------------ | --------------------------------------------------------------- |
| **Whole**   | Unmarked bark               | Smooth, natural cracks   | Sound                                                           |
| **Started** | A pale cut around the trunk | Open splits, fresh faces | Gouges and loose parts, then sagging and light through the gaps |

Shape carries the message. No state is shown by color alone.

## The warning and the fall

- **Sound first.** A sharp crack, then groaning wood. It comes from the right direction and is loud enough to turn heads nearby.
- **Then movement.** The trunk leans the way it will go, and comes down.
- **A person in the strip gets a clear prompt**, on screen and through captions: “Tree falling toward you.” It appears only if they could see or hear it.
- **Captions** give the sound and the direction: “[Wood cracks, to your left]”.
- **The camera** may shake a little on landing. Reduced motion turns this off.
- **Dust and leaves** settle within a few seconds and don't hide what the fall did.

A building about to come down follows the same order: creak, sag, dust, fall.

## Afterward

- The trunk, the stump and the branches are easy to pick out against the forest floor.
- The gap in the trees lets in light, and the view through it is real.

## From far away and after coming back

**A cut tree is gone at every distance.** It doesn't stay in the far view, come back when graphics settings change, flash into place while loading, or leave its shadow behind. The same is true for a quarry face, a ditch and a missing roof.

The far view may take a moment to match. It must never show a cut tree to a person who has already seen it gone.

**A tree grows in steps**, days apart. Each step is a visibly bigger tree.

**Memory stays honest.** On the map and in a character's memory, a place looks as they last knew it. When they see it again, the new picture replaces the old one.

## What a player is told

| Moment                                      | Message                                                          |
| ------------------------------------------- | ---------------------------------------------------------------- |
| Tool too weak                               | “You need an axe.”                                               |
| Someone is in the strip before the last cut | “Mara is where the tree will land.”                              |
| No clear direction                          | “Every way it can fall, it would hit a building.”                |
| Something known to be someone's             | “Mara planted this.” **Leave it** or **Cut it anyway**           |
| Removing a support                          | “This holds up two roof sections. They will come down.”          |
| The target is gone on arrival               | “That tree is already down.”                                     |
| Digging limit                               | “This is as deep as you can dig here.”                           |
| Not enough stone for the wall               | “You have stone for six sections. This needs fifteen.”           |
| Taking apart a wall known to be someone's   | “Mara built this wall.” **Leave it** or **Take it apart anyway** |
| Fishing where no fish are left              | “Nothing is biting here now.”                                    |

A message states what the character can tell. It doesn't give away hidden people, secret claims or things out of sight.

## Controls

The exact keys and layout belong to the [interface guidance](../../ui-ux/world-interaction.md). Trees and rocks use the controls players already have:

- **Select a tree, stump or rock, then choose a job.** The same menu as for people, supplies and buildings, with its keyboard route.
- **Stop**, as for any work.
- **Swing yourself** with the ordinary attack control.
- Mark a line for a low stone wall, and leave sections out of it. Confirm it.
- Mark an area to dig, raise or level. Confirm it. Undo the marking before work begins.

There is no control for the fall direction.

## Art and sound this needs

What exists: scanned and modeled trees, shrubs, boulders and rock faces used as scenery, chosen under the [current art direction](../../../art-direction/decisions.md#current-direction-at-a-glance). None of them was made to show a cut or come apart.

| Need                                                                                                                                                                       | Used for                              | Status                                            |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------- | ------------------------------------------------- |
| A cut around the trunk, per kind and size                                                                                                                                  | Unfinished cuts                       | Needs making                                      |
| Falling and fallen trees; branches lying by them                                                                                                                           | The fall, the two supplies            | Needs making. A bare log and a branch pile exist. |
| Stumps: fresh and rotting                                                                                                                                                  | What is left                          | Needs making. One released stump exists.          |
| Seedling, sapling, young, grown and old forms of each kind that read as one species                                                                                        | Growth, choosing a tree               | Partly. Several sizes exist as scenery.           |
| Boulders whole and split; loose stones                                                                                                                                     | Breaking rock                         | Partly. Whole boulders and loose stones exist.    |
| Low stone wall sections: whole, damaged, nearly broken and broken, with corners and ends, on level and sloping ground; stones being laid and lifted, in sound and movement | [Low stone walls](low-stone-walls.md) | Needs making                                      |
| Rock face blocks with fresh faces, ledges, rubble and flint                                                                                                                | Quarrying                             | Needs making                                      |
| Chop, crack, fall, landing, stone strike and digging sounds                                                                                                                | All feedback above                    | Needs making                                      |
| Character movements: chop, strike stone, plant, dig, climb over a wall                                                                                                     | All work                              | Needs making                                      |
| Flint and stone axes, maul, digging stick and spade                                                                                                                        | Tools                                 | Needs making                                      |
| Damaged and broken building pieces                                                                                                                                         | Buildings                             | Belongs to the building kit                       |
| Ground that changes shape and shows bare soil, then grass                                                                                                                  | Digging                               | Needs a test first                                |

Trees should look like the same trees when they are cut. A species whose standing model can't show a believable cut face needs a new model, not a patch. Follow [asset workflows](../../asset-workflow.md) for all of these.
