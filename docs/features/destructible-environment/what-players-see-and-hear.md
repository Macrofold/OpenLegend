# What players see and hear

[Destructible environment](README.md)

A player should be able to tell what can be worked, how it is going and what is about to happen by looking and listening. Text and icons support that. They don't replace it.

The example sentences here show the meaning that each message must carry. Final wording follows [player-facing language](../../ui-ux/player-facing-language.md).

## Before starting

Looking at a thing and inspecting it gives a short, plain description:

> **Grown birch.** About nine meters tall. Enough for three logs. Cut a third of the way on the stream side.

> **Boulder.** About an hour's work with your stone hammer. A maul is three times as fast.

> **Dead pine.** Dry. Good firewood, no poles.

- Amounts are what the character can judge by eye. If the world lets kinds differ in ways that must be learned, an untrained character sees less.
- What can't be done is shown with its reason. The control isn't just missing.
- Looking doesn't reveal who owns a thing, what is behind it or what is inside rock.

**Choosing between things that overlap.** In a dense wood the pointer picks the trunk nearest the center of view. A faint outline shows which one is meant before the click. Leaves and grass never steal the pointer from a trunk behind them.

## While working

- **The character's movements match the job.** Feet are set, the tool meets the wood where the cut is, and chips fly from that spot.
- **Progress is in the thing itself.** The notch deepens. The crack in a boulder widens. A small progress ring with the time left is there for those who want it.
- **Each hit sounds like its result.** A biting cut, a clean aimed cut, a dull glance and a nearly finished trunk all sound different.
- **The strip** where a tree will land stays visible to the player who is cutting it. Other people see the notch and the worker, and can tell from the notch which way it will fall.

## Damage

Every breakable thing has at least three looks that can be told apart from a few steps away and from any side:

| State             | Tree                                                             | Boulder                        | Wall or roof                    |
| ----------------- | ---------------------------------------------------------------- | ------------------------------ | ------------------------------- |
| **Whole**         | Unmarked bark                                                    | Smooth, natural cracks         | Sound                           |
| **Damaged**       | A pale cut, as deep as the real one and on the side that was cut | Open splits, fresh faces       | Gouges, loose parts             |
| **Nearly broken** | A thin strip of wood left. Creaks in the wind.                   | Split through, pieces shifting | Sagging, light through the gaps |

Shape carries the message. Color only helps. No state is shown by color alone.

## The warning and the fall

- **Sound first.** A sharp crack, then groaning wood. It comes from the right direction and is loud enough to turn heads nearby.
- **Then movement.** The crown shivers and the trunk leans the way it will go.
- **A person in the strip gets a clear prompt**, on screen and through captions: “Tree falling toward you.” It appears only if they could see or hear it.
- **Captions** give the sound and the direction: “[Wood cracks, to your left]”.
- **The camera** may shake a little on landing. Reduced motion turns this off.
- **Dust and leaves** settle within a few seconds and don't hide what the fall did.

A building about to come down follows the same order: creak, sag, dust, fall.

## Afterward

- The trunk, the stump and the piles are easy to pick out against the forest floor.
- What was produced is stated once: “The birch gave three logs and four wood.”
- The gap in the trees lets in light, and the view through it is real.

## From far away and after coming back

**A cut tree is gone at every distance.** It doesn't stay in the far view, come back when graphics settings change, flash into place while loading, or leave its shadow behind. The same is true for a quarry face, a ditch and a missing roof.

The far view may take a moment to match. It must never show a cut tree to a person who has already seen it gone.

**Growth is gradual.** Nobody sees a tree jump in size.

**Memory stays honest.** On the map and in a character's memory, a place looks as they last knew it. When they see it again, the new picture replaces the old one.

## What a player is told

| Moment                                      | Message                                                                 |
| ------------------------------------------- | ----------------------------------------------------------------------- |
| Tool too weak                               | “Too thick for a cutting stone. You need an axe.”                       |
| Someone is in the way of the swing          | “Mara is too close.”                                                    |
| Someone is in the strip before the last cut | “Mara is where the tree will land.” **Wait** or **Cut it anyway**       |
| No clear direction                          | “There's no clear place for it to fall. This way it lands on the shed.” |
| Something known to be someone's             | “Mara planted this.” **Leave it** or **Cut it anyway**                  |
| Removing a support                          | “This holds up two roof sections. They will come down.”                 |
| The target is gone on arrival               | “The birch by the ford has already been cut.”                           |
| No room to grow                             | “This tree has no room to grow.”                                        |
| Digging limit                               | “This is as deep as you can dig here.”                                  |
| Building where a stump is                   | “A stump is in the way. Dig it out first.”                              |
| Not enough stone for the wall               | “You have stone for six sections. This needs fifteen.”                  |
| Taking apart a wall known to be someone's   | “Mara built this wall.” **Leave it** or **Take it apart anyway**        |
| Fishing where no fish are left              | “Nothing is biting here now.”                                           |

A message states what the character can tell. It doesn't give away hidden people, secret claims or things out of sight.

## Controls

The exact keys and layout belong to the [interface guidance](../../ui-ux/world-interaction.md). This feature needs these actions, each with a visible control and a keyboard route:

- Start the job. Stop.
- **Swing yourself**, and **Keep working** to hand back.
- **Cut a new notch** on the side where the character stands, when a tree already has one. There is no control for the fall direction.
- Mark several trees or stones to work through.
- Take hold of a log or stone. Let go.
- Mark a line for a low stone wall, and leave sections out of it. Confirm it.
- Mark an area to dig, raise or level. Confirm it. Undo the marking before work begins.

While a player is swinging for themselves, the attack control and the work control must be impossible to confuse. A work swing never hurts a person.

## Art and sound this needs

What exists: scanned and modeled trees, shrubs, boulders and rock faces used as scenery, chosen under the [current art direction](../../../art-direction/decisions.md#current-direction-at-a-glance). None of them can show a cut or come apart.

| Need                                                                                                                                                                       | Used for                              | Status                                  |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------- | --------------------------------------- |
| Trunk that shows a cut at any side and depth, per kind and size                                                                                                            | Notches, unfinished cuts              | Needs making                            |
| Falling and fallen tree, with and without branches; end grain                                                                                                              | The fall, trimming, lengths           | Needs making                            |
| Logs, thick logs, split poles and firewood that match the tree they came from                                                                                              | Working the trunk, piles              | Needs making                            |
| Stumps: fresh, sprouting, rotting; shoots at several heights                                                                                                               | What is left, coppicing               | Needs making                            |
| Seedling, sapling, young, grown, old and dead forms of each kind that read as one species                                                                                  | Growth, choosing a tree               | Partly. Several sizes exist as scenery. |
| Boulders whole, split and broken; loose stones and chips                                                                                                                   | Breaking rock                         | Needs making                            |
| Low stone wall sections: whole, damaged, nearly broken and broken, with corners and ends, on level and sloping ground; stones being laid and lifted, in sound and movement | [Low stone walls](low-stone-walls.md) | Needs making                            |
| Rock face blocks with fresh faces, ledges, rubble and flint                                                                                                                | Quarrying                             | Needs making                            |
| Chop, clean cut, glance, crack, lean, fall, landing, stone strike, split and digging sounds                                                                                | All feedback above                    | Needs making                            |
| Character movements: chop from both sides, walk round, trim, split, strike, dig, drag, roll, climb over, be knocked off one's feet and get up                              | All work                              | Needs making                            |
| Flint and stone axes, maul, digging stick and spade                                                                                                                        | Tools                                 | Needs making                            |
| Damaged and broken building pieces                                                                                                                                         | Buildings                             | Belongs to the building kit             |
| Ground that changes shape and shows bare soil, then grass                                                                                                                  | Digging                               | Needs a test first                      |

Trees should look like the same trees when they are cut. A species whose standing model can't show a believable cut face needs a new model, not a patch. Follow [asset workflows](../../asset-workflow.md) for all of these.
