# Parts and materials

[Overview](README.md) · [Planning](planning.md) · [Building work](building-work.md) · [Holding up and falling down](support-and-collapse.md) · [Site work](site-work.md) · [Rooms and living](rooms-and-living.md) · [Changing and repairing](changing-and-repairing.md) · [Damage and protection](damage-and-protection.md) · [Homes and settlements](homes-and-settlements.md) · [NPC builders](npc-builders.md) · [What each world decides](world-settings.md) · [Journeys](scenarios.md) · [Tradeoffs](tradeoffs.md)

Tavin swings a ladder round and splits the shutter on Ada's cottage. Ada doesn't need a new house, or even a new wall. They fetch a spare shutter of the same size, fit it, and put the split one by the fire for kindling. The shutter was a real thing made of real wood. So is every other piece of the cottage. There are 54 of them.

## What exists

**Only parts exist.** A part is one real piece, such as a post, a wall panel or a roof section. "House", "room" and "wall" are words for groups of parts. Nobody can hit, burn or repair "the house". They hit, burn or repair one part of it. A building has no health of its own and no single material.

Every part has these facts of its own:

| Fact                                       | Example: one panel in Ada's back wall                                                          |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------- |
| Kind                                       | Plain wall panel                                                                               |
| Material                                   | Wattle and daub                                                                                |
| Exact size                                 | 1.67 m wide and 2.4 m high                                                                     |
| Place                                      | The middle bay of the back wall                                                                |
| Condition                                  | Intact. The words are in [Condition](changing-and-repairing.md#condition).                     |
| Wetness, where the material can hold water | None. The thatch above it can be wet.                                                          |
| What holds it                              | The ground under it and the posts on both sides                                                |
| Who fitted it                              | Tavin. Only people who were there or were told [know this](building-work.md#working-together). |
| What is in it                              | The actual rods, earth and straw Tavin used                                                    |

- **Nails, pegs and ties are not separate things.** A joint belongs to the parts it joins. It needs no material of its own and can't be broken separately from those parts.
- **An existing thing used as a part stays that thing.** If Mara stretches their cloak over two poles as a roof, it is still Mara's cloak, with its own wear and wetness. Taken down, it can be worn again. A beam carved by Mara's grandmother is still that beam after it is fitted.
- **What a place does comes from its parts.** Naming a hut "the fortress" makes it no stronger.

## Sizes and bays

**Each kind of part has a smallest and a largest size.** Within that range a part is made to the exact size the plan asks for. Past the largest size, the plan adds another part. The reason is that every piece should look right, be possible to carry and be worth replacing by itself.

**A finished part is never stretched.** It can be cut down, and the offcut is real material.

- _Cutting down:_ Ada takes a 1.67 m beam from an old wall and needs one of 1.33 m. They cut it. The beam fits, and 0.34 m of wood is left over.
- _Not stretching:_ Ada has a 1.33 m beam and needs 1.67 m. It can't be used there. The plan asks for a new one and names the size.

### How a wall is divided

A wall with a frame is divided into bays. A bay is the stretch between two neighboring posts. The [bundled world's sizes](../../worlds/base/construction.md#sizes) aim for bays of 1.5 m and allow 0.6 m to 2.0 m. They give the number of bays like this:

1. Divide the wall's length by 1.5 m.
2. Round to the nearest whole number. An exact half rounds up.
3. If the answer is 0, use 1.
4. Divide the length by that number. If each bay would be longer than 2.0 m, use one more bay.
5. Make all the bays equal.

**A 2.2 m wall, step by step.** 2.2 ÷ 1.5 is 1.47. That rounds to 1. One bay would be 2.2 m, which is over 2.0 m, so use one more. 2.2 ÷ 2 is 1.1. The wall has two bays of 1.1 m each.

| Wall length (bundled world) | Length ÷ 1.5 | Rounds to | Bay longer than 2.0 m?  |  Bays | Each bay |
| --------------------------: | -----------: | --------: | ----------------------- | ----: | -------: |
|                       0.6 m |         0.40 |   0, so 1 | No                      | **1** |    0.6 m |
|                       1.5 m |         1.00 |         1 | No                      | **1** |    1.5 m |
|                       2.2 m |         1.47 |         1 | Yes: 2.2 m, so one more | **2** |    1.1 m |
|                      2.25 m |         1.50 |         2 | No                      | **2** |  1.125 m |
|                       3.0 m |         2.00 |         2 | No                      | **2** |    1.5 m |
|                       4.0 m |         2.67 |         3 | No                      | **3** |   1.33 m |
|                       5.0 m |         3.33 |         3 | No                      | **3** |   1.67 m |
|                       5.5 m |         3.67 |         4 | No                      | **4** |  1.375 m |
|                       6.0 m |         4.00 |         4 | No                      | **4** |    1.5 m |
|                        10 m |         6.67 |         7 | No                      | **7** |   1.43 m |

The extra bay in step 4 is only ever needed for walls longer than 2.0 m and shorter than 2.25 m. Lengths such as 1.67 m are shown rounded. The parts themselves are exact, so three of them make 5 m.

**Length is measured along the middle of the wall, corner to corner.** The 5 m wall of the example cottage runs from the middle of one corner post to the middle of the next.

**Posts.** A wall standing by itself has one more post than it has bays. A 5 m garden wall has three bays and four posts. Walls that close into a ring share their corner posts, so the ring has exactly as many posts as bays.

**Posts that stay put.** The rule is applied separately to each stretch between two fixed posts. Corner posts, posts where another wall joins, posts someone moved by hand and posts already built are [fixed](planning.md#walls-and-rooms). In a new 5 m wall Mara moves the first inner post from 1.67 m to 1.4 m, to line up with a table. That leaves one bay of 1.4 m on one side. On the other side 3.6 m becomes two bays of 1.8 m. A post can't be moved so close to the next fixed one that the bay between them is too short.

**Keep bays at 1.5 m.** Equal bays look right, but a panel from a 5 m wall is 1.67 m wide and won't fit the 1.33 m bays of a 4 m wall without being cut. A builder who cares more about moving parts between walls can switch on **Keep bays at 1.5 m**. The wall then has as many 1.5 m bays as fit, and one odd bay takes the rest. A 4 m wall becomes 1.5, 1.5 and 1.0 m. If the rest would be too short to be a bay, it is added to the last 1.5 m and that stretch is divided by the ordinary rule. A 5 m wall becomes 1.5, 1.5 and 2.0 m.

### Solid walls, heights and openings

- **Solid walls** have no posts. They are made of sections, and the number along the wall follows the same rule. In the bundled world a section is at most 1.2 m high, so walls are built in equal rows. A stone wall 5 m long and 2.4 m high is three sections long and two rows high: six sections.
- **Height.** In the bundled world one story of wall can be 1.0 m to 3.5 m high and starts at 2.4 m. All the posts of a level wall are the same height.
- **Openings.** A door, window or gap has to fit inside its bay. In the bundled world a doorway is at least 0.9 m wide and 2.1 m high, and a person can climb through any opening of at least 0.5 m by 0.6 m.
- **Openings in a solid wall** sit within the length of one section, just as they sit inside one bay. Every section they pass through is fitted with the gap already in it. It is still one section, one step and the same load, and it still carries what is above. The section over the gap acts as its own lintel, so a door or window there can be no wider than flat stone reaches, which is 1.5 m in the bundled world. Cob and turf can't span a gap, so the plan adds a flat stone or a timber beam over it, as one more part and one more step.
- **Gateways** may be wider than the widest bay, up to 3.0 m in the bundled world. A gateway stands between two posts or piers of its own, with one longer beam or an arch across the top. The wall divides itself separately on each side of it.

How walls are drawn and changed is in [Walls and rooms](planning.md#walls-and-rooms).

## The example cottage

These pages use one small building in their examples. It is 5 m by 4 m, with 2.4 m walls, one door, one shuttered window and an earth floor. The frame is timber, the panels are wattle and the roof is thatch. The roof has two slopes. Its top line, the ridge, runs along the 5 m side at a slope of 45 degrees, so the ridge is 4.4 m above the ground.

```text
P = post    D = bay with the door    W = bay with the window

    P-------P-------P-------P
    |                       |
    P                       P
    |                       |      4 m: three bays of 1.33 m
    P                       P
    |                       |
    P-------P---D---P---W---P
     Front, 5 m: three bays of 1.67 m
```

Four walls of three bays make 12 bays. The front has the door and the window. The back and both ends are plain.

| Part         | How many | Where and what size                                                                                         |
| ------------ | -------: | ----------------------------------------------------------------------------------------------------------- |
| Post         |       12 | 4 at the corners, 2 along each long wall, 2 along each short wall. All 2.4 m high.                          |
| Beam         |       12 | One above each bay: 6 of 1.67 m and 6 of 1.33 m                                                             |
| Plain panel  |       10 | 4 of 1.67 m and 6 of 1.33 m, all 2.4 m high                                                                 |
| Door panel   |        1 | Middle bay of the front, 1.67 m                                                                             |
| Window panel |        1 | The bay beside it, 1.67 m                                                                                   |
| Door         |        1 | Planks, hung in the door panel                                                                              |
| Shutter      |        1 | Planks, hung in the window panel                                                                            |
| Roof frame   |        4 | One across the 4 m width above each facing pair of posts on the long walls. Each is a triangle of timber.   |
| Roof section |        6 | 3 on each slope, one for each bay of the long wall. Each runs from the lower edge of the roof to the ridge. |
| Gable panel  |        6 | 3 at each end, cut to fill the triangle under the roof                                                      |
| **Total**    |   **54** |                                                                                                             |

The floor is the site's own ground, so it isn't a part. The 54 parts go up in [24 steps](building-work.md#steps), because one step can fit a small group.

**What a change does to the count.** Mara pulls the long walls from 5 m to 6 m. Each now has four bays, not three. The cottage has 14 bays, so 14 posts, 14 beams and 14 panels, one door, one shutter, 5 roof frames, 8 roof sections and the same 6 gable panels: 63 parts.

## Kinds of part

Each kind is defined by its job and by what holds it. **Held** always means joined, not just touching. [Three questions](support-and-collapse.md#three-questions) explains it in full. Kinds arrive [in stages](README.md#scope-and-stages).

| Family                                                 | What it does                                                                                       | What holds it                                                                                                                                  |
| ------------------------------------------------------ | -------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| Posts                                                  | Stand up and carry beams, floors and roof frames                                                   | Firm ground, a foundation, or a part below that can carry them                                                                                 |
| Beams                                                  | Join posts and carry floors and roof frames                                                        | Something at both ends                                                                                                                         |
| Panels: plain, door, window, half-height, open lattice | Fill a bay. One that reaches the beam also holds it up, if its material can carry it. Cloth can't. | The ground, foundation, floor or beam under it. It is fitted between two posts, but stays up if one of them is lost.                           |
| Solid wall sections                                    | Make a wall without posts                                                                          | The ground, a foundation, or a part below that can carry them                                                                                  |
| Doors, gates, shutters, bars, locks                    | Close an opening                                                                                   | The panel or wall they hang in. A bar or lock is held by its door, gate or shutter.                                                            |
| Roof frames                                            | Cross the building and give the roof its shape                                                     | Something at both ends                                                                                                                         |
| Roof sections                                          | Keep rain off what is beneath them                                                                 | Two opposite edges                                                                                                                             |
| Floor sections                                         | Give people a floor above the ground                                                               | Two opposite edges                                                                                                                             |
| Stairs, ladders, hatches                               | Let people go up and down                                                                          | Stairs and ladders: their foot and their top. A hatch: the floor or roof section it is set in.                                                 |
| Foundations: pad, footing, raised base                 | Spread weight, reach firm ground, make a slope level                                               | Firm ground                                                                                                                                    |
| Fences and railings                                    | Mark an edge or stop a fall                                                                        | A fence: the ground. A railing: the floor, stair or deck it is fixed to.                                                                       |
| Piers, arches, decks                                   | Cross a gap                                                                                        | A pier: firm ground or a foundation. An arch or deck: something at both ends.                                                                  |
| Chimneys, smoke holes, hearths                         | Hold a fire and let smoke out                                                                      | A chimney or hearth: the ground, a foundation, or a part below that can carry it. A smoke hole is an opening in a roof section or gable panel. |
| Scaffolding and props                                  | Hold people or sagging parts for a while                                                           | The ground, or a floor below                                                                                                                   |

Furniture, chests and workstations are not on this list. They are [placed as themselves](rooms-and-living.md#furniture-and-reach) and take up real space.

### Kinds from a very different world

A world can add its own kinds of part. The rules never assume wood, ground or weather. For people to plan, fit, repair and break a new kind, its world has to state all of this:

| What it must state                                 | Example: a hull panel on an orbital station                                                    |
| -------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| The job it does                                    | Closes one opening in the hull frame and keeps the air in                                      |
| Its sizes, and what is added past the largest      | Exactly 0.5, 1 or 2 m wide. Past 2 m, another panel with a frame between them.                 |
| What holds it                                      | Hull frames on two opposite edges. The frames are fixed to the hull. Nothing stands on ground. |
| How far it reaches, and what it can carry          | 2 m between frames. It carries nothing else.                                                   |
| What it lets through at each condition             | Intact or Damaged: nothing. Nearly broken: air leaks and sound passes.                         |
| What it is made of and how it is brought           | One metal sheet and one seal. It is light but bulky, so people tow one at a time.              |
| Who knows how to fit it, and how long a step takes | Everyone there knows how. One step of 5 seconds.                                               |
| How it breaks, and what is left                    | Only its caretakers can break one there. All of it is left, floating nearby.                   |

If one of these is missing, the kind can't be offered in plans. A picture or a name is not enough. The station's sizes here are only an example. [Three contrasting worlds](world-settings.md#three-contrasting-worlds) compares worlds side by side.

## Same job, same cost

**Parts of the same kind, material and size cost the same materials, whatever style they have.** A plain wattle panel, one woven in a herringbone pattern and one with a carved edge all cost the same at 1.67 m. This lets people build the look they want without giving up a better number.

- **Style never changes strength**, reach, warmth, sound or how long a part takes to force.
- **A door panel or window panel costs what a plain panel of that size does.** The door or shutter in it is a separate part with its own cost. A builder who swaps a plain panel for a window panel gets the old one back.
- **Style can be changed later** as one step, no longer than fitting that part new. It uses no material. Paint, plaster and other real coverings are materials and do get used.
- **A different material or size is a different cost.** How much goes into a part of each size is still to be designed: [CON-N03](README.md#needs-design).

## Materials and their trade-offs

**No material is the next level of another.** A wattle cottage isn't an unfinished stone one. Every material is good at something and pays for it elsewhere, so a rich, skilled builder can still have a reason to choose thatch.

**These two tables describe the bundled world.** They compare in words. The numbers for sizes, reach, loads and times belong to [the bundled world's materials](../../worlds/base/construction.md#materials), and where a word here seems to disagree with a number there, the number is right.

**Bundled world: building with it.** Reach means how far it crosses between two supports.

| Material             | Mainly used for                   | Reach                                                      | What it carries                                                                     | Weight and labor                         | Where it comes from                         |
| -------------------- | --------------------------------- | ---------------------------------------------------------- | ----------------------------------------------------------------------------------- | ---------------------------------------- | ------------------------------------------- |
| Light poles          | Small frames, scaffolding         | Short                                                      | A light roof of cloth, hide, reed or thatch, with its pole frames and wattle gables | Light and quick                          | Young trees and straight branches           |
| Timber               | Posts, beams, roof frames, stairs | Long                                                       | Upper stories and any roof                                                          | Heavy pieces; needs an axe or saw        | Felled trees                                |
| Log                  | Solid walls                       | Stands by itself                                           | Upper stories and a roof                                                            | Heavy; little shaping, but a lot of wood | Straight tree trunks                        |
| Wattle and daub      | Panels                            | Fills one bay                                              | The beam above it                                                                   | Light and quick                          | Thin rods, earth and straw                  |
| Planks               | Panels, floors, doors, shutters   | Needs beams beneath                                        | People and goods, as a floor; the beam above, as a panel                            | Light to carry, more work to make        | Timber, split or sawn                       |
| Cloth and hide       | Coverings, curtains, tents        | Needs poles or a line beneath                              | Nothing                                                                             | Lightest of all; packs up                | Weaving and hunting                         |
| Reed or straw thatch | Roofs                             | Rests on roof frames                                       | Nothing                                                                             | Light but bulky                          | Reed beds and fields                        |
| Wood shingles        | Roofs                             | Rest on roof frames                                        | Nothing                                                                             | Light; many small pieces to split        | Wood                                        |
| Turf                 | Low solid walls, roofs            | Stands by itself; as a roof, needs timber or stone beneath | As a wall, a roof                                                                   | Heavy; simple to cut                     | Grassy ground; needs no trees               |
| Cob                  | Solid walls                       | Stands by itself                                           | One upper story and a roof                                                          | Heavy; slow to raise                     | Earth, straw and water, often from the site |
| Rough stone          | Footings, low and full walls      | Very short laid flat; longest of all as an arch            | Many stories; other stone                                                           | Heaviest to haul; little shaping         | Loose stones and outcrops                   |
| Cut stone            | Walls, piers, arches, chimneys    | As rough stone                                             | As rough stone                                                                      | Heaviest to haul; the most shaping       | Rough stone, worked                         |
| Brick                | Walls, infill, arches, chimneys   | As stone                                                   | As stone                                                                            | Heavy; must be fired first               | Clay and fuel                               |
| Clay tile            | Roofs                             | Rests on timber or stone, never on poles                   | Nothing                                                                             | Heavy; must be fired first               | Clay and fuel                               |
| Slate                | Roofs                             | Rests on timber or stone, never on poles                   | Nothing                                                                             | Heavy; must be split                     | Slate rock                                  |

**Bundled world: living with it.** Time to force runs from moments through short, medium and long to longest. Warmth and burning say what these materials are meant to be like. The [heat design](README.md#needs-design) (CON-N01) will own how they work.

| Material             | Fire                | Warmth                      | Dulls sound      | Time to force | The trade-off                                                 |
| -------------------- | ------------------- | --------------------------- | ---------------- | ------------- | ------------------------------------------------------------- |
| Light poles          | Burn                | None: they are only a frame | No               | Short         | Quick shelter anywhere, but small and only lightly roofed     |
| Timber               | Burns slowly        | None: it is only a frame    | No               | Long          | Wide rooms and upper floors, for skilled work and good trees  |
| Log                  | Burns slowly        | Warm                        | Well             | Long          | Strong and warm walls that use up a wood                      |
| Wattle and daub      | Burns               | Fair                        | A little         | Short         | A cheap house in an afternoon, but quick to force             |
| Planks               | Burn                | Fair                        | More than wattle | Medium        | Tight, neat and light, for extra making                       |
| Cloth and hide       | Burn                | Little                      | Hardly           | Moments       | Moves with you and keeps rain off, but stops nobody           |
| Reed or straw thatch | Burns easily        | Warm                        | A little         | Short         | A warm, light, cheap roof that fears sparks                   |
| Wood shingles        | Burn                | Fair                        | A little         | Medium        | Longer work than thatch for a tighter, sturdier roof          |
| Turf                 | Doesn't feed a fire | Very warm                   | Well             | Medium        | Warm where trees are scarce, but heavy and low                |
| Cob                  | Doesn't feed a fire | Warm                        | Well             | Long          | Warm and quiet from the site's own earth, but slow and low    |
| Rough stone          | Doesn't feed a fire | Cold until heated           | Most             | Longest       | Lasts and holds out longest, but every section is a load      |
| Cut stone            | Doesn't feed a fire | Cold until heated           | Most             | Longest       | Arches, tall walls and a fine face, for the most work of all  |
| Brick                | Doesn't feed a fire | Cold until heated           | Most             | Longest       | Stone's strengths where there is clay, for the cost of firing |
| Clay tile            | Doesn't feed a fire | Little                      | A little         | Medium        | A roof safe from sparks that demands a strong frame           |
| Slate                | Doesn't feed a fire | Little                      | A little         | Medium        | As tile, where the rock is near                               |

_Example._ The walls of the example cottage in wattle are 12 bays, which is 4 hand loads in the bundled world. The same walls in stone are 24 sections, some with the gaps for the door and window in them, which is 24 loads. In return, a stone section holds out against a thief several times longer than a wattle panel. Someone deep in the woods may still prefer wattle, and spend the time on a second room.

**Heavy walls.** In the bundled world turf, cob, stone and brick walls count as heavy. [Heavy walls](support-and-collapse.md#what-each-material-can-do) stand only on the ground, a foundation, another heavy wall or an arch. Logs count as timber.

**Mixing materials.** Every part is judged by its own material, so one wall can mix them freely. On the ground story, stone or brick can also fill a bay between timber posts. That infill stands on the ground or a footing, and the posts stay. Upstairs the same bay needs a lighter panel, because the floor can't carry a heavy one.

**Wet and dry.** Wetness stays with the part. A wet thatch section that is taken down and fitted elsewhere is still wet and dries at the [ordinary pace](../../projects/editable-shelters-feature-spec.md#61-wetness-is-persistent-state). Being wet makes no part weaker. Wet and dry materials are kept as separate piles.

### New and invented materials

**A new material can be used wherever its own properties meet the needs of the part.** There is no list of approved names. If someone in the world invents a hardened reed board, the plan looks at what the board is known to do.

| To be used as                     | The material must state                                                            |
| --------------------------------- | ---------------------------------------------------------------------------------- |
| Anything at all                   | The sizes it can be made in, whether it is heavy, and how it is worked and broken  |
| A post, wall section or pier      | How many stories and what kind of roof it carries                                  |
| A beam, roof frame, floor or arch | How far it reaches between supports and how far it can stick out past the last one |
| A panel that holds the beam above | That it can carry that beam                                                        |
| A roof section                    | Whether it keeps rain off                                                          |

**A property nobody has established is shown as "not known".** It is never assumed to be good.

- If the part needs that property, the plan says "Needs something first" and names it. Tavin wants the reed board as a floor beam. "Reach: not known" stops it.
- If the part doesn't need it, the material can be used and the gap stays in view. Tavin uses the board as a wall panel between two posts. The plan shows "Burns: not known".

How people test a material and learn its properties belongs to [CON-N02](README.md#needs-design).

## Knowing how

Three things are easy to confuse. Each is separate, and having one never gives another.

| Question                        | What it takes                                                 | Example: a stone arch                                                                    |
| ------------------------------- | ------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| **Can you draw it?**            | Your character has seen that kind of part or been told of it. | Ada crossed an arched bridge last spring, so Ada can put an arch in a plan.              |
| **Do you know how to make it?** | Your character has learned the method.                        | Ada doesn't know how. The plan marks the arch "You don't know how to build an arch yet." |
| **Has it been built?**          | Real materials were brought and the part was fitted.          | The arch exists when it stands. Until then nobody can cross it.                          |

Seeing an arch, copying one into a plan or loading a saved design with an arch in it teaches nobody how to build one.

**To fit a part, someone must know its method or work beside someone who does.** "Beside" means the person who knows is at the same building site, awake, and has agreed to help or to show how. They need not touch that part. If they leave, the step already under way finishes and the next one can't start. The same rule holds for NPCs.

In the bundled world everyone [starts with](../../worlds/base/construction.md#what-people-start-knowing) methods that make a good shelter: poles, wattle, thatch, cloth and hide, turf, cob and rough stone footings. The rest, such as timber framing, planks, full stone walls and arches, is learned in one of three ways: being shown, helping to fit three such parts beside someone who knows, or working it out.

_Example._ Mara is new and wants the example cottage. Its frame is timber and its door is planks, which Mara hasn't learned. Mara can ask Tavin, who knows both, to work beside them. Or they can build the same cottage in light poles. Poles are too short to cross its 4 m width in one go, so it needs two posts standing indoors, one under each of the two inner roof frames. A hide hangs in the doorway until Mara learns planks.

**The project owner agreed on December 25, 2026 that methods are learned** ([CON-Q05](README.md#answered-questions)). How learning works still needs design ([CON-N02](README.md#needs-design)). Until learning is designed, everyone knows every method the current [stage](README.md#scope-and-stages) offers, because helpers who could teach arrive only in stage 3. Another world may let everyone know every method from the start. Drawing and building work the same there.

## What happens when

| Situation                                                               | What happens                                                                                                                                                                                                                                                                                                                              |
| ----------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A part with a shelf, lamp or picture on it is swapped                   | Whatever was on it, in it or fixed to it ends up beside it, unharmed, and still belongs to whoever it belonged to. A hearth or station is put out or emptied first. See [Swap](changing-and-repairing.md#swap).                                                                                                                           |
| An offcut is too small to be a part                                     | It becomes loose material of the same kind. A strip of wattle panel 0.34 m wide becomes rods, earth and straw. A short piece of timber is firewood. Nothing is lost. If the part was harmed, both pieces keep its condition, and the loose material is reduced as when a [harmed part is broken up](changing-and-repairing.md#take-down). |
| A wet thatch section is moved indoors                                   | It stays wet and dries at the ordinary pace. It holds as well as a dry one.                                                                                                                                                                                                                                                               |
| The only beam of the right size is a named keepsake                     | The plan never picks it by itself. The builder can choose it by name. It keeps its name and story as part of the building, and its pieces keep them if it breaks.                                                                                                                                                                         |
| A builder chooses to cut a keepsake                                     | The plan says it will be cut and asks once. Both pieces keep its story.                                                                                                                                                                                                                                                                   |
| A part from an old building has another style                           | It fits if its kind and size are right. It keeps its old look until someone changes the style.                                                                                                                                                                                                                                            |
| A part from an old building is a little too big                         | It can be cut to size. The offcut is kept.                                                                                                                                                                                                                                                                                                |
| A part from an old building is a little too small                       | It can't be used there. The plan names the size it needs.                                                                                                                                                                                                                                                                                 |
| A new material's strength is not known                                  | It can't be used where that strength is needed. It can be used elsewhere with "not known" showing.                                                                                                                                                                                                                                        |
| A property thought to be good turns out to be bad                       | What people know changes. Parts already standing don't fall because of it. New plans use what is known now.                                                                                                                                                                                                                               |
| Two rooms share a wall                                                  | It is one wall with one set of parts, paid for once. Taking a panel out opens both rooms to each other.                                                                                                                                                                                                                                   |
| Someone wants a curved wall or round tower                              | Not offered. Many short straight bays at small angles give the look, down to the shortest bay allowed. True curves need design: [CON-N05](README.md#needs-design).                                                                                                                                                                        |
| A wall mixes wattle, planks and brick infill                            | Allowed. Each bay is judged by its own panel. The wattle bay is still the quickest to force.                                                                                                                                                                                                                                              |
| A wall is too short for its door                                        | "The door doesn't fit. It needs 0.9 m, and this bay is 0.6 m." The builder makes the wall longer, moves the door or leaves it out. Nothing is deleted for them.                                                                                                                                                                           |
| A wall is drawn shorter than the shortest bay                           | It is refused as too short. In the bundled world that is under 0.6 m.                                                                                                                                                                                                                                                                     |
| A wall is drawn higher than one story allows                            | The plan stops at the limit and offers another story, or another row for a solid wall.                                                                                                                                                                                                                                                    |
| A wall of equal bays is made longer after it is built                   | Built posts stay where they are. A finished 5 m wall pulled to 6 m keeps its three bays of 1.67 m and gains one of 1.0 m. Spacing the bays evenly is offered beside it, with the beams and panels that would have to be cut or swapped.                                                                                                   |
| Someone who doesn't know a method points at that part and presses Build | Nothing is fitted and nothing is used up. The message names the method, and names a person who knows it only if this character knows of one.                                                                                                                                                                                              |
| A player's saved design uses a kind this world doesn't have             | The part is named as unknown and left as a gap to fill. The player picks a stand-in. Nothing is swapped silently.                                                                                                                                                                                                                         |
