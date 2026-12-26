# Resources, metals and making things — RCR

**Status: stages 1 and 2 of the specification are built, December 25, 2026. What still has to be built or checked is open below.** The [feature specification](../features/resources-and-crafting/README.md) owns behavior, and the [technical design](../projects/resources-and-crafting-tech-design.md) owns how it is built. The [bundled world profile](../worlds/base/resources-and-crafting.md) owns materials, amounts and values. [Limits](../limits/resources-and-crafting.md) records bounds. [DG39](needs-design.md#dg39--resources-metals-and-crafting) records the design decision.

Trees, loose rock and digging stay with [NRD](destructible-environment.md), animals and food with [CS](changing-supplies.md), fire with [HM](heat-and-materials.md), and houses with [ND07](needs-design.md#nd07--editable-buildings-that-become-usable-homes).

| Task  | Stage in the specification | Waits for      |
| ----- | -------------------------- | -------------- |
| RCR01 | 1                          | Nothing        |
| RCR02 | 1                          | Nothing        |
| RCR03 | 1                          | RCR02          |
| RCR04 | 1 and 2                    | RCR01, RCR03   |
| RCR05 | 1                          | RCR04          |
| RCR06 | 1 and 2                    | RCR02–RCR05    |
| RCR07 | 1 and 2                    | RCR04, RCR06   |
| RCR08 | Every stage                | Stages 1 and 2 |

## RCR01 — Ore, clay and hide in the world

- [x] Ore rocks of eight kinds that give their ore and need the right tool.
- [x] Clay banks that fill again.
- [x] An empty clay bank says in its name that it is filling again.
- [x] Hide from wolves, deer and bears.
- [x] Both maps have their own ore and clay, placed by hand.
- [x] Every kind of deposit can be reached and worked on both maps.

**Exit:** with the right tools, one person can gather every material on each map.

## RCR02 — Workshop pieces people can place

- [x] Five pieces can be placed, built and taken down. Each faces its builder.
- [x] They refuse a blocked or uneven place with the reason, and leave a side to work from.
- [ ] They block walking, if [RCR-X2](../projects/resources-and-crafting-tech-design.md#experiments) holds up.
- [x] They are saved, loaded and sent to everyone who can see them.

**Exit:** a player builds a furnace, walks around it, leaves, returns, and takes it down again with nothing lost.

## RCR03 — Methods that need a workshop

- [x] A method can name the kind of piece it needs. It is refused with the reason when none is in reach, and stops if the person leaves.
- [x] Nothing being worn or held is used as material. Materials are spent when the work ends, so stopping loses nothing.
- [x] A long list of methods doesn't slow the game or its messages down ([RCR-X1](../projects/resources-and-crafting-tech-design.md#experiments)).

**Exit:** a sword can be forged beside an anvil and nowhere else.

## RCR04 — Materials, metals and everything made from them

- [x] Materials, bars, tools, weapons, armor, shields, arrows, storage and jewelry, with the values in the profile.
- [x] Metal picks and axes work faster on rock and trees.
- [x] Melting gives back half.

**Exit:** one person goes from bare hands to skysteel and orichalcum in one world.

## RCR05 — Armor

- [x] Worn pieces take their amount off blows and arrows that land where they cover, by [the armor rules](../features/resources-and-crafting/armor.md).
- [x] Shields of each metal guard by their own values.

**Exit:** the same blow on a covered and an uncovered part gives the two results in [the situations](../features/resources-and-crafting/situations.md#wearing-and-fighting).

## RCR06 — Making and building in the interface

- [x] The list opens on what can be made here, joins the metals of one shape, and names what is missing.
- [x] The build menu has the workshop pieces, with an outline that says why a place doesn't fit.
- [ ] Someone who isn't at the piece is told where to go. The panel offers to walk to a piece that is in sight. It can't yet offer one that the character only remembers.

**Exit:** a new player finds and makes a wanted thing without help, in two separate tries.

## RCR07 — How it looks and sounds

- [ ] Every ore rock, metal and workshop piece can be told apart at a glance (RCR-D9).
- [ ] Gear shows on the person who wears or holds it.
- [x] Work at a piece has a movement, and a furnace glows while it is used.
- [ ] Someone listens to the sounds of each piece at a normal volume. Building a piece has a movement of its own.

**Exit:** a player names the metal someone is wearing from across a camp.

## RCR08 — Play and cost

- [ ] One full playthrough from bare hands to a rare metal on each map. On Main, one run reached a steel pick in 31 game hours. Every method was then made once from given materials, up to skysteel and orichalcum.
- [x] Two people share one workshop, and one leaves in the middle.
- [ ] Answer [RCR-Q5 to RCR-Q13](../features/resources-and-crafting/open-questions.md#questions-to-settle-by-playing) with several people over several days.
- [ ] Bring NPCs into metalwork (RCR-D2).

**Exit:** the questions have answers, or named reasons to keep waiting.

## Later stages

Light and glass, cloth and color, the table, and fine building each start with [their own design task](../features/resources-and-crafting/open-questions.md#design-tasks).
