# Open questions and design tasks

[Resources, metals and making things](README.md)

The IDs begin with RCR, for resources and crafting. Nothing here blocks reading the rest. Every open question has a **working answer** that the other chapters already use, so the design is complete as written.

Statuses: **Open** (nobody has decided), **Working answer** (in use until decided or tested), **Decided**, **Not started**, **In progress**, **Done**.

## Decided

| ID     | Question                            | Decision                                                                             | Who and when            |
| ------ | ----------------------------------- | ------------------------------------------------------------------------------------ | ----------------------- |
| RCR-Q1 | Which resources are the pillars?    | Wood, stone, clay, metals and hide, with charcoal made from wood                     | Mike, December 25, 2026 |
| RCR-Q2 | How many steps does making take?    | Few and short: smelt, then forge, each one click and a short wait                    | Mike, December 25, 2026 |
| RCR-Q3 | One good metal or several?          | Several, with advanced metals at the top                                             | Mike, December 25, 2026 |
| RCR-Q4 | How are the other resources chosen? | From what players will want to build, with ideas from history and room for invention | Mike, December 25, 2026 |

## Questions to settle by playing

| ID      | Question                                                       | Working answer                                                                                      | What to watch                                                                                        | Status         |
| ------- | -------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | -------------- |
| RCR-Q5  | Is there enough ore for the number of people?                  | Enough for three or four people to have a full set each on the main map, and one or two rare pieces | Ore taken by each person. Whether anyone who joins later is shut out.                                | Working answer |
| RCR-Q6  | Do late starters need help once near ore is gone?              | No special rule. Old gear is melted, traded or given.                                               | Whether a newcomer can reach bronze in a world a month old                                           | Working answer |
| RCR-Q7  | Is bronze worth making, or do people rush past it?             | It opens iron and needs no anvil. That is enough.                                                   | How long people use bronze. Whether anyone makes a second bronze thing.                              | Working answer |
| RCR-Q8  | Does armor make fights dull?                                   | It takes a fixed amount off, and a quarter of every blow gets through                               | Length of fights between equal people. Whether anyone still carries a knife.                         | Working answer |
| RCR-Q9  | Should heavy armor slow people down?                           | No                                                                                                  | Whether anyone ever chooses to go without                                                            | Working answer |
| RCR-Q10 | Is a mace a real choice against armor?                         | Armor stops half as much of a blunt blow                                                            | Which weapons people carry against armored opponents                                                 | Working answer |
| RCR-Q11 | Do skysteel and orichalcum feel different, or is one the best? | Skysteel for tools and heavy blows, orichalcum for armor and quick weapons                          | Which people make first, and what they say about it                                                  | Working answer |
| RCR-Q12 | Is hide too scarce while animals don't come back?              | Leather goes into a few pieces of each set. One bear gives enough for several.                      | Whether leather, not metal, stops people. If so, lower its use before raising the number of animals. | Working answer |
| RCR-Q13 | Is the making list easy with this many things in it?           | It opens on what can be made here, one entry for each shape                                         | Time to find a wanted thing for the first time                                                       | Working answer |

## Design tasks

Work that needs its own design before it can be built. The [delivery tracker](../../maintainers/resources-and-crafting.md) says when each one is due.

| ID      | What needs designing                                         | Why it matters                                                                                                                  | Status                                                                 |
| ------- | ------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| RCR-D1  | **Technical design for stages 1 and 2**                      | Workshop pieces, methods that need them, and armor all touch shared systems.                                                    | [Done](../../projects/resources-and-crafting-tech-design.md)           |
| RCR-D2  | **NPCs who choose metalwork**                                | Dozens of extra choices would slow and cost every decision. They need a short list that fits what they want and where they are. | Not started                                                            |
| RCR-D3  | **Falling stars**: look, sound, who notices, where they land | It is the only new source of the rarest metal, and the best shared event in the design.                                         | Not started                                                            |
| RCR-D4  | **Light** from fires, candles, lanterns and windows          | Stage 3 has no purpose until night is dark and a lamp helps.                                                                    | Not started                                                            |
| RCR-D5  | **Cloth, looms and dyes**                                    | Color is how camps and people tell themselves apart. It needs clothing that takes color.                                        | Not started                                                            |
| RCR-D6  | **Salt, honey, grain and cooking pots**                      | Food worth storing and sharing belongs with [changing supplies](../../projects/changing-supplies-feature-spec.md).              | Not started                                                            |
| RCR-D7  | **Lime, tile, marble and iron fittings**                     | The building kit in ND07 says which pieces want them.                                                                           | Not started                                                            |
| RCR-D8  | **A maker's name on what they made**                         | A named or marked blade is worth more than a better one. It belongs with skills and craft quality.                              | Not started                                                            |
| RCR-D9  | **Models** for metal gear, ore rocks and workshop pieces     | Each metal has to be recognized at a glance. Work goes through the [asset workflow](../../asset-workflow.md).                   | In progress                                                            |
| RCR-D10 | **Animals that come back**                                   | Hide and meat are finite today.                                                                                                 | Belongs to [changing supplies](../../maintainers/changing-supplies.md) |
| RCR-D11 | **Seams inside cliffs**                                      | Quarrying can hold far more ore than loose rock, and hide it.                                                                   | Waits for [quarrying](../../maintainers/destructible-environment.md)   |

## How the design changes with other projects

| Project                                                | What changes here                                                                                                                                                |
| ------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Weapons**, being built separately                    | It adds iron weapons made cold from salvage, because the world had no forge. Its iron weapons and these share one set of values, so a player sees one iron tier. |
| **Construction**, being built separately               | Its planks, bricks and iron fittings are the ones made here. Workshop pieces are placed whole and don't depend on it.                                            |
| **Skills and item quality**, being designed separately | Every method belongs to one kind of work, so it can be assigned to a skill. Until then everyone's work is equal.                                                 |
