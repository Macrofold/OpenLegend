# Resources, metals and making things: limits and constraints

[Feature specification](../features/resources-and-crafting/README.md) · [Bundled world values](../worlds/base/resources-and-crafting.md) · [Delivery](../maintainers/resources-and-crafting.md) · [Tracking rules](README.md)

**Selected December 25 and 26, 2026.** The [tracker](../maintainers/resources-and-crafting.md) says what is delivered. These are design choices to test. Ratings describe how much each one restricts play. They aren't evidence of cost or speed.

## RCR-L01 — Ore is finite

**Current · Restrictiveness: Medium.** Broken ore rock never returns. A world holds what its author placed, and what falls from the sky once [falling stars](../features/resources-and-crafting/resources.md#fallen-stars) exist.

**Reason / tradeoff:** It keeps places worth traveling to and gives metal a price. A very old world can run short. Gear doesn't wear out, and old metal [can be melted](../features/resources-and-crafting/metals.md#melting-down). [Whether that is enough](../features/resources-and-crafting/open-questions.md#questions-to-settle-by-playing) is RCR-Q5 and RCR-Q6.

## RCR-L02 — Melting gives back half

**Current · Restrictiveness: Medium.** Half the bars, rounded down. Something made of one bar gives nothing and can't be melted.

**Reason / tradeoff:** More would make every choice free to undo. Less would make old gear worthless.

## RCR-L03 — Rock needs a hard enough tool

**Current · Restrictiveness: Safe.** Each ore rock names the tools that work on it. Any other does nothing.

**Reason / tradeoff:** This is what makes the metals a path. It shuts a player out of a rock they can see, so the reason is always given.

## RCR-L04 — A quarter of every blow gets through

**Current · Restrictiveness: Medium.** However strong the armor, at least a quarter of a blow reaches the body.

**Reason / tradeoff:** Nobody becomes untouchable, and a crowd of weak opponents stays dangerous. The strongest armor is slightly less impressive against small bites.

## RCR-L05 — One piece of armor in each place

**Current · Restrictiveness: Medium.** Head, middle and legs each hold one piece. Arms, hands and neck can't be covered.

**Reason / tradeoff:** People can see what protects someone and where they are open. Gauntlets, collars and layers of mail are left out for now.

## RCR-L06 — Work at a piece within 1.2 m of its edge

**Current · Restrictiveness: Safe.** Someone farther away can't use it.

**Reason / tradeoff:** The work happens where others can see it. There is **no limit** on how many people share a piece, except the room to stand.

## RCR-L07 — One workshop piece for each method, and one kept tool

**Current · Restrictiveness: Medium.** A method can need at most one kind of piece and keep at most one tool.

**Reason / tradeoff:** Every step stays one choice in one place. Work that needs a furnace and an anvil at once has to be two methods.

## RCR-L08 — Only the builder takes a piece down

**Current · Restrictiveness: Safe.** Others can use it and can't remove it. It can't be broken either, until [furniture can be](../features/destructible-environment/buildings-and-furniture.md).

**Reason / tradeoff:** Nobody loses a workshop overnight. An abandoned piece stays until its world has a rule for abandoned things.

## RCR-L09 — NPCs aren't offered metalwork yet

**Current · Restrictiveness: Very safe.** NPCs can use, wear, trade and be given what players make. They aren't offered the new methods, the workshop pieces or low walls when they decide what to do.

**Reason / tradeoff:** Over a hundred extra choices would make each NPC decision slower and more expensive. The same holds for breaking rock, digging clay and working ore, which [RCR12](../maintainers/resources-and-crafting.md#rcr12--npcs-who-dig-and-mine) is to add. [RCR-D2](../features/resources-and-crafting/open-questions.md#design-tasks) designs a short, fitting list. Until then a smith NPC can't exist, which is a real loss.

## RCR-L10 — Erebite comes only from the lost mines

**Current · Restrictiveness: Medium.** It is found nowhere in the open, and only an erebite pick works the deepest part of a mine. Players can clear an old mine and can't dig a new one.

**Reason / tradeoff:** The place is the point. A person who never finds a mine never makes erebite, so nothing else may need it. The first bars have to pay for the pick that opens the rest, which [RCR-Q21](../features/resources-and-crafting/open-questions.md#questions-to-settle-by-playing) watches.
