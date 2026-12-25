# Trees, rock, buildings and soil: limits and constraints

[Feature specification](../features/destructible-environment/README.md) · [Bundled world values](../worlds/base/natural-resources.md) · [Delivery](../maintainers/destructible-environment.md) · [Tracking rules](README.md)

**Proposed, December 25, 2026. Not implemented or measured.** NRD-L01 and NRD-L12 follow Mike's decisions of December 24, 2026. NRD-L04, NRD-L06, NRD-L18, NRD-L19 and the use of stone in NRD-L20 follow his decisions of December 25. The rest are design choices to test. Ratings describe how much each one restricts play. They aren't evidence of cost or speed. Camp barriers keep their [own limits](editable-shelters.md), and the shared [map limits](spatial.md) still apply.

## NRD-L01 — Trees within reach are real

**Selected by Mike · Restrictiveness: Very safe.** Every tree inside the playable land is real and can be cut. Young, grown and old trees are solid. People push past seedlings and saplings. No tree in reach is decoration. There is **no limit** on how many can be felled.

**Reason / tradeoff:** Players never have to test a tree. The cost is thousands of solid, saved things. The current maps have 232 and 971 reachable trees, while [LA138](spatial.md#la138) allows 400 solid obstacles for each map. Technical design must raise or replace that limit before stage 1. If a map can't hold its trees, change the map. Don't make some trees fake, and don't drop any without saying so.

## NRD-L02 — A fixed amount in each thing

**Proposed · Restrictiveness: Safe.** What a tree or stone gives is set by its kind and size. Skill, aim, helpers and tools don't change it.

**Reason / tradeoff:** Material can't be created by playing cleverly, and nobody loses out by letting a character work. It leaves less reward for skill. Skill pays in time and control.

## NRD-L03 — Aimed swings save up to a third of the time

**Proposed · Restrictiveness: Medium.** A clean aimed hit does one and a half swings of work. Nothing does more. Knocking a tree over with another one doesn't skip any work either: the cutting that nobody did is added to its trimming.

**Reason / tradeoff:** More would make steady work feel like the wrong choice. Less may not be worth the attention. [Try it](../features/destructible-environment/open-questions.md#questions-to-settle-by-playing).

## NRD-L04 — Falling things don't kill people

**Selected by Mike · Restrictiveness: Medium.** A falling tree or roof always leaves a person at least 1 health, and does no further harm to someone already down. Animals have no such protection.

**Reason / tradeoff:** NPC death is lasting, and other deliberate killing needs a confirmed final blow. Leaving an NPC at zero health would be no kinder, because they have no way to recover from it alone. The world is a little less honest about danger. [Why](../features/destructible-environment/tradeoffs.md#falling-things-hurt-and-dont-kill).

## NRD-L05 — A falling tree brings down only smaller or prepared trees

**Proposed · Restrictiveness: Safe.** It knocks down a standing tree only if that tree is a smaller size, or is no larger and already cut halfway or more. There is no limit on how many prepared trees can follow one another.

**Reason / tradeoff:** One cut can't clear a wood, and dominoes are still possible for people who do the work first. Each tree falls in its own time, so a long row doesn't arrive all at once.

## NRD-L06 — Trees fall toward the notch

**Selected by Mike · Restrictiveness: Medium.** Only the cut decides where a tree falls. Slope, wind and lean don't change it. Trees don't lodge in each other, and trunks don't roll. The player is never asked for a direction. Anyone can cut a new notch before the last cut, for the same work as the first.

**Reason / tradeoff:** People can tell from the notch where a tree will go. Some real variety is lost. [Why](../features/destructible-environment/tradeoffs.md#trees-fall-only-toward-the-notch).

## NRD-L07 — Room for workers

**Proposed · Restrictiveness: Safe.** One person at a sapling, two at a young or grown tree, four at an old tree, one at a field stone, two at a heavy stone or boulder and one at each quarry block. A person who doesn't fit is told so.

**Reason / tradeoff:** People need space to swing. A larger group works faster by spreading out. The numbers come from the size of the thing.

## NRD-L08 — Woods grow back to what they were, and no further

**Proposed · Restrictiveness: Medium.** By itself, a wood never holds more trees than it began with. Each missing tree is replaced by one seedling. Planted trees are extra and have **no limit** beyond the space they need. Growing [takes game weeks](../worlds/base/natural-resources.md#growing-times).

**Reason / tradeoff:** Open land stays open, and the number of trees can't grow without anyone acting. A wood that began thin stays thin unless someone plants. If planting on a large scale causes trouble, measure it before adding a cap.

## NRD-L09 — Buildings keep only nearby ground clear

**Proposed · Restrictiveness: Safe.** Nothing sprouts within 2 m of a building piece, hearth, bed, stack or stored goods. Trees need 2.5 m between trunks.

**Reason / tradeoff:** Trees must not come up through a floor. A larger distance stopped woods from returning in another game, and it lets people block regrowth with a few cheap posts. A wide yard can still get a seedling, which anyone can pull up.

## NRD-L10 — One person moves only so much

**Proposed · Restrictiveness: Medium.** Logs and heavy stones don't go in bags. Once whole logs have a use, one person can drag a log or roll a heavy stone. Thick logs and whole trunks must be split first. Nobody can move a boulder.

**Reason / tradeoff:** Weight gives distance a meaning. Splitting on the spot keeps the ordinary job simple. [Carrying together](../features/destructible-environment/open-questions.md#design-tasks) will widen this.

## NRD-L11 — Marked jobs

**Proposed · Restrictiveness: Medium.** A player can mark up to **ten** trees or stones for their character to work through. The eleventh is refused with a reason.

**Reason / tradeoff:** It saves repeated clicks and still leaves a natural point to look up and decide. It isn't a measured technical bound.

## NRD-L12 — Rock never returns, and there are no tunnels

**Selected by Mike · Restrictiveness: Medium.** Broken rock is gone for good. Outcrops are worked from the open side and from the top down, to the level of the ground at the foot of the face. Nobody can dig a tunnel or a cave.

**Reason / tradeoff:** Places keep their history. An old world could run short, so outcrops are large and tools last. The top-down order is a design choice that keeps quarrying safe without collapse rules.

## NRD-L13 — A tool that is too weak does nothing

**Proposed · Restrictiveness: Very safe.** The blow glances off. It uses nothing up, and steady work stops after one try.

**Reason / tradeoff:** Rock and flint don't return, so a mistake must not waste them.

## NRD-L14 — Digging depth and slope

**Proposed · Restrictiveness: Medium.** Soil can go 1.5 m down or up from where it began. Neighboring spots can differ by at most 1 m. Work that would pass a limit is refused with a reason. **Work that was accepted is never undone to make room.**

**Reason / tradeoff:** This is enough for ditches, banks, ramps and level floors. It keeps every place repairable. Deeper digging may be useful later. The number is a starting point, and it depends on the test of changing ground.

## NRD-L15 — Ground that can't be dug

**Proposed · Restrictiveness: Medium.** Digging and raising are refused in rock, sand and water, within 1 m of building pieces, trunks, stumps, heavy stones and boulders, within 2 m of water, and within 3 m of the edge of the land.

**Reason / tradeoff:** Undermined walls and flowing water need [their own designs](../features/destructible-environment/open-questions.md#design-tasks). A clear refusal is better than a wall that floats, or a heap of soil that lets anyone walk over a fence.

## NRD-L16 — Abandoned trunks rot

**Proposed · Restrictiveness: Safe.** A trunk or log left untouched on open ground is gone after 60 game days. It looks weathered from day 30. Logs that are stacked or under a roof, and all other belongings, stay.

**Reason / tradeoff:** Forgotten trunks would slowly fill the woods. People get a visible warning and an easy way to keep what they want.

## NRD-L17 — Tools don't wear out

**Proposed · No limit on use.** A flint axe works for as long as someone has it.

**Reason / tradeoff:** Wear would spend flint, which never returns, on a chore. A reason to repair tools can come later, with a renewable way to do it.

## NRD-L18 — Berry and reed patches refill to what they were

**Selected by Mike · Restrictiveness: Medium.** Every patch of berries, reeds and fiber grass grows back to what it held when the world was made, and no further. Each patch that isn't full grows [one piece every six game hours](../worlds/base/natural-resources.md#berries-and-reeds). The speed is a starting value to test.

**Reason / tradeoff:** Building doesn't stop for good when the fiber runs out, and a known patch stays worth visiting. Berries alone can feed almost six people, and seven start on the main map. Hunting therefore matters less than it did. The speed stays because animals don't come back, and berries and fish together feed only about eight. Much slower berries would leave people to starve. [Supply and use](../research/natural-resources-and-destruction/supply-and-use.md) has the working.

## NRD-L19 — Fishing places refill to what they were

**Selected by Mike · Restrictiveness: Medium.** Each fishing place gains [one fish every six game hours](../worlds/base/natural-resources.md#fish) until it holds what it held when the world was made, and no more. The speed is a starting value to test.

**Reason / tradeoff:** Fishing stays worth doing, and berries aren't the only lasting food. The fish arrive from elsewhere on the river, so people can't wipe them out. That is simpler and less natural than fish that breed.

## NRD-L20 — Stone walls are low and can be climbed

**Use selected by Mike, details proposed · Restrictiveness: Medium.** A stone wall that people stack by hand is [0.75 m high](../worlds/base/natural-resources.md#low-stone-walls). It has one layer, and nothing can rest on it. People and animals can climb over it anywhere. There is **no limit** on how much wall people can build, beyond their stone and the ground.

**Reason / tradeoff:** Stone gets a use without replacing fences or needing the building kit. A wall gives a delay and not safety. Every section is one more solid thing on the map, so technical design must count walls when it replaces [LA138](spatial.md#la138). [Try it](../features/destructible-environment/open-questions.md#questions-to-settle-by-playing).
