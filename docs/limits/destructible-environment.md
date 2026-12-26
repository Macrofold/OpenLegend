# Trees, rock, buildings and soil: limits and constraints

[Feature specification](../features/destructible-environment/README.md) · [Bundled world values](../worlds/base/natural-resources.md) · [Delivery](../maintainers/destructible-environment.md) · [Tracking rules](README.md)

**Selected December 25, 2026.** The [tracker](../maintainers/destructible-environment.md) says what is delivered. NRD-L01 and NRD-L12 follow Mike's decisions of December 24, 2026. NRD-L04, NRD-L06, NRD-L18, NRD-L19 and the use of stone in NRD-L20 follow his decisions of December 25. The rest are design choices to test. Ratings describe how much each one restricts play. They aren't evidence of cost or speed. Camp barriers keep their [own limits](editable-shelters.md), and the shared [map limits](spatial.md) still apply.

## NRD-L01 — Trees within reach are real

**Selected by Mike · Restrictiveness: Very safe.** Every tree inside the playable land is real and can be cut. Young, grown and old trees are solid. People push past seedlings and saplings. No tree in reach is decoration. There is **no limit** on how many can be felled.

**Reason / tradeoff:** Players never have to test a tree. The world saves only trees that someone has touched, so untouched ones cost nothing. Making trunks block movement is the expensive part: the current maps have 232 and 971 reachable trees, while [LA138](spatial.md#la138) allows 400 solid obstacles for each map. That is an [experiment of its own](../projects/destructible-environment-tech-design.md#experiments). If a map can't hold its trees, change the map. Don't make some trees fake, and don't drop any without saying so.

## NRD-L02 — A fixed amount in each thing

**Proposed · Restrictiveness: Safe.** What a tree or stone gives is set by its kind and size. Skill, aim, helpers and tools don't change it.

**Reason / tradeoff:** Material can't be created by playing cleverly, and nobody loses out by letting a character work. It leaves less reward for skill. Skill pays in time and control.

## NRD-L03 — Swinging yourself saves about a third of the time

**Proposed · Restrictiveness: Medium.** A player's own swing with a suitable tool does one and a half times the work that steady cutting does in the time the swing takes. Nothing does more.

**Reason / tradeoff:** More would make steady work feel like the wrong choice. Less may not be worth the attention. [Try it](../features/destructible-environment/open-questions.md#questions-to-settle-by-playing).

## NRD-L04 — Falling things don't kill people

**Selected by Mike · Restrictiveness: Medium.** A falling tree or roof always leaves a person at least 1 health, and does no further harm to someone already down. Animals have no such protection.

**Reason / tradeoff:** NPC death is lasting, and other deliberate killing needs a confirmed final blow. Leaving an NPC at zero health would be no kinder, because they have no way to recover from it alone. The world is a little less honest about danger. [Why](../features/destructible-environment/tradeoffs.md#falling-things-hurt-and-dont-kill).

## NRD-L05 — A falling tree doesn't bring down other trees

**Proposed · Restrictiveness: Medium.** Standing trees in its way stay up, and it comes to rest among them.

**Reason / tradeoff:** One cut can't clear a wood, and nobody is surprised by a second tree. Dominoes are lost, which some players enjoy in other games.

## NRD-L06 — Trees fall away from the last cut

**Selected by Mike, exact rule proposed · Restrictiveness: Medium.** Only the cut decides where a tree falls: directly away from whoever makes the last one. Slope, wind and lean don't change it. Trees don't lodge in each other, and trunks don't roll. The player is never asked for a direction.

**Reason / tradeoff:** People can predict every fall from one sentence, and steer it by walking to another side. Some real variety is lost. [Why](../features/destructible-environment/tradeoffs.md#a-tree-falls-away-from-the-last-cut).

## NRD-L07 — Room for workers

**No limit.** Any number of people can work one tree or rock, as long as each finds a place to stand within reach.

**Reason / tradeoff:** Bodies can't overlap, so space already limits a crowd. A number for each size would add a refusal that players can't see coming.

## NRD-L08 — Woods grow back to what they were, and no further

**Proposed · Restrictiveness: Medium.** A tree grows back only where one stood when the world was made, whether by itself or because someone planted it. It stops at grown size. Growing [takes game weeks](../worlds/base/natural-resources.md#growing-times).

**Reason / tradeoff:** Open land stays open, and the number of trees can't grow, so no count or cap is needed. People can't start a new wood or a hedge yet. [NRD-D23](../features/destructible-environment/open-questions.md#design-tasks) covers planting elsewhere.

## NRD-L09 — Buildings keep only nearby ground clear

**Proposed · Restrictiveness: Safe.** Growing waits while a building piece or hearth is within 2 m, or a person or animal is within 1 m. It tries again after a game day.

**Reason / tradeoff:** Trees must not come up through a floor. A larger distance stopped woods from returning in another game, and it lets people block regrowth with a few cheap posts.

## NRD-L10 — Whole trunks and heavy stones stay where they are

**Proposed · Restrictiveness: Medium.** People carry away poles, wood and loose stones. They can't move a trunk, a heavy stone or a boulder.

**Reason / tradeoff:** Nothing uses a whole log or boulder yet. [NRD-D9](../features/destructible-environment/open-questions.md#design-tasks) covers moving them once buildings do.

## NRD-L11 — One job at a time

**Proposed · Restrictiveness: Medium.** One click fells one tree or breaks one rock. There is no list of marked trees.

**Reason / tradeoff:** After each tree the player looks up and decides, and the woods don't vanish while nobody watches. Clearing a large site takes a click for each tree. Add marking if play shows that this is tedious.

## NRD-L12 — Rock never returns, and there are no tunnels

**Selected by Mike · Restrictiveness: Medium.** Broken rock is gone for good. Outcrops are worked from the open side and from the top down, to the level of the ground at the foot of the face. Nobody can dig a tunnel or a cave. [Lost mines](../features/resources-and-crafting/lost-mines.md), which Mike added on December 26, 2026, are places a world's author made: people clear what fell in and cut nothing new.

**Reason / tradeoff:** Places keep their history. An old world could run short, so outcrops are large and tools last. The top-down order is a design choice that keeps quarrying safe without collapse rules.

## NRD-L13 — A tool that is too weak does nothing

**Proposed · Restrictiveness: Very safe.** The blow glances off and uses nothing up. Steady work with that tool isn't offered.

**Reason / tradeoff:** Rock and flint don't return, so a mistake must not waste them.

## NRD-L14 — Digging depth and slope

**Proposed · Restrictiveness: Medium.** Soil can go 1.5 m down or up from where it began. Neighboring spots can differ by at most 1 m. Work that would pass a limit is refused with a reason. **Work that was accepted is never undone to make room.**

**Reason / tradeoff:** This is enough for ditches, banks, ramps and level floors. It keeps every place repairable. Deeper digging may be useful later. The number is a starting point, and it depends on the test of changing ground.

## NRD-L15 — Ground that can't be dug

**Proposed · Restrictiveness: Medium.** Digging and raising are refused in rock, sand and water, within 1 m of building pieces, trunks, stumps, heavy stones and boulders, within 2 m of water, and within 3 m of the edge of the land.

**Reason / tradeoff:** Undermined walls and flowing water need [their own designs](../features/destructible-environment/open-questions.md#design-tasks). A clear refusal is better than a wall that floats, or a heap of soil that lets anyone walk over a fence.

## NRD-L16 — Abandoned trunks rot

**Proposed · Restrictiveness: Safe.** A trunk and its branches are gone 60 game days after the tree fell, however much is left on them. Poles and wood that people have taken stay.

**Reason / tradeoff:** Forgotten trunks would slowly fill the woods.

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

**Use selected by Mike, details proposed · Restrictiveness: Medium.** A stone wall that people stack by hand is [0.75 m high](../worlds/base/natural-resources.md#low-stone-walls). It has one layer, and nothing can rest on it. People and animals can climb over it anywhere. How much wall people can build depends on their stone, the ground and [NRD-L21](#nrd-l21--200-sections-of-low-wall-in-one-world).

**Reason / tradeoff:** Stone gets a use without replacing fences or needing the building kit. A wall gives a delay and not safety. [Try it](../features/destructible-environment/open-questions.md#questions-to-settle-by-playing).

## NRD-L21 — 200 sections of low wall in one world

**Provisional · Restrictiveness: Medium.** A world holds at most 200 sections, or 200 m of wall. That is a wall round two camps of 25 by 25 m. The next one is refused with the reason. Sections don't count towards the 400 solid pieces of [LA138](spatial.md#la138), because nobody is stopped by them.

**Reason / tradeoff:** Everyone nearby keeps noticing each standing section, which costs the server more than walking or sight do. With all 200 in one camp, play at normal speed keeps its pace and fast-forward drops from 8 times to about 5. The [measurements](../projects/destructible-environment-tech-design.md#experiments) are in NRD-X4. A group that wants to wall in more has to take an old wall down. Make standing walls cheaper to notice before raising the number.

## NRD-L22 — How much work one player sees and hears at once

**Provisional · Restrictiveness: Very safe.** The game plays at most 12 work sounds, and the farthest gives way. It shows at most 200 chips within 45 m, 14 puffs of dust within 140 m and three captions for sounds. The same caption about someone's work waits 30 seconds before it shows again. A falling tree is always captioned.

**Reason / tradeoff:** A busy camp stays readable and costs little to draw. The numbers are a first judgment and haven't been measured. In a large work party some blows make no sound or throw no chips. The work itself doesn't change.
