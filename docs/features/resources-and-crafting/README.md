# Resources, metals and making things

| Status      | Current progress                                                                                                                                                                                                                                                                        | Last updated |
| ----------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| In progress | The behavior is written. Stages 1 and 2 are built, and [the lost mines](lost-mines.md) come next. [Delivery](../../maintainers/resources-and-crafting.md) says what works today, and the [technical design](../../projects/resources-and-crafting-tech-design.md) says how it is built. | 2026-12-26   |

Ada breaks a green-streaked rock near the river and finds copper. There is tin on the far side of the valley, past the wolves. She digs clay, builds a kiln, and burns wood down to charcoal. The kiln bakes bricks. The bricks make a furnace, and the furnace gives her four bars of bronze. She casts a pick from two of them.

That pick bites into the red rock her maul only scratched. Iron needs an anvil, so her camp now has a smithy, and people come by to use it. Weeks later she wears a steel helm that her neighbor made. She is climbing toward a dark stone that fell from the sky, because nothing else holds an edge like it.

This is the behavior specification for **what people gather, what they turn it into, and what they can build and wear with it**. It covers resources, metals, workshops, making and protective gear. It applies to players and NPCs alike.

## What it is for

Gathering is only worth doing when people want what it leads to. This design starts from the things a player would be proud to own and works back to the ground they stand on. [Resources](resources.md#from-what-people-want) shows that chain.

Four things should be true in play:

1. **Every material opens a door.** Getting something new means there is something new to make, or somewhere new to dig.
2. **The world map is the progress bar.** Better materials lie farther out, in more dangerous places and in harder rock. People see how far someone has come by what they wear and what stands in their camp.
3. **A workshop is a place.** People build it, walk to it, share it and meet there.
4. **Old materials keep their use.** Bronze is still the easy metal when steel is common. Wood, stone and clay are needed at every step.

## Reading the specification

| When you need to know …                                                     | Read                                                                                                        |
| --------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Which resources there are, where they come from and what they lead to       | [Resources](resources.md)                                                                                   |
| The metals, from bronze to the rarest, and what sets each one apart         | [Metals](metals.md)                                                                                         |
| Adamant, and the buried mines of an older people                            | [The lost mines](lost-mines.md)                                                                             |
| Kilns, furnaces, anvils and other places to work, and how people build them | [Workshops](workshops.md)                                                                                   |
| How someone makes a thing, and what they are shown                          | [Making things](making-things.md)                                                                           |
| How armor protects                                                          | [Armor](armor.md)                                                                                           |
| The exact outcome of an unusual situation                                   | [Situations and outcomes](situations.md)                                                                    |
| Decisions, open questions and design tasks                                  | [Open questions and design tasks](open-questions.md)                                                        |
| What is historical and what is invented                                     | [Metals and materials in history](../../research/natural-resources-and-destruction/materials-in-history.md) |
| How it is built                                                             | [Technical design](../../projects/resources-and-crafting-tech-design.md)                                    |

These chapters describe behavior that any world built on the engine can use: rock that holds something, a place that is needed for a kind of work, a material that is harder than another, a garment that covers part of a body. The bundled world's own materials, amounts, times and values are in its [profile](../../worlds/base/resources-and-crafting.md). Examples here use that world.

## The path from bare hands to a legend

| Step                   | What people do                                                                           | What it opens                                                       |
| ---------------------- | ---------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| **1. Wood and stone**  | Pick up branches and flint. Make an axe and a maul.                                      | Trees and loose rock. Clay, copper and tin.                         |
| **2. Clay and fire**   | Build a kiln. Bake bricks and burn charcoal.                                             | The furnace                                                         |
| **3. Bronze**          | Smelt copper with tin. Cast tools, weapons and armor beside the furnace.                 | Iron                                                                |
| **4. Iron**            | Smelt iron. Build an anvil and forge on it.                                              | Silver, gold and crystal                                            |
| **5. Steel**           | Cook iron with more charcoal.                                                            | Star iron and mountain copper                                       |
| **6. The rare metals** | Make skysteel, which cuts best, or orichalcum, which is light and protects best          | Gear that others recognize across a field, and things worth a story |
| **7. The lost mines**  | Find a mine that an older people left, clear it, and make adamant, which never gives way | The deepest rock, and things that must hold                         |

Leather, planks, storage and jewelry branch off along the way. None of them is needed to reach the next step.

**Every step is short.** Each is one choice and a few seconds of work, plus the walking. What takes time is finding things, carrying them, and choosing what to spend them on.

## Decisions already made

Mike chose these on December 25 and 26, 2026.

| Question                     | Decision                                                                                                                                                          |
| ---------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Which resources matter most? | **Wood, stone, clay, metals and hide.** Charcoal comes from wood. Flint and fiber stay as small early supplies.                                                   |
| How deep is making?          | **Deep, with many things to make, and short steps.** Smelt, then forge. Each step is one click and a short wait.                                                  |
| Is there one good metal?     | **No, several.** Metals form a ladder like the one in RuneScape, with advanced metals at the top.                                                                 |
| What else is worth having?   | **Resources chosen from what people will want to build**, including ones that lead there only later.                                                              |
| What lies at the very end?   | **Another special metal from deep in the earth**, out of mines that great peoples of the past built and that are now lost and mostly buried.                      |
| How far does variety go?     | **Farther than it does now.** Someone who progresses and explores keeps meeting new resources that they can build with, craft with or process into useful things. |
| How realistic is it?         | **Stylized medieval.** History supplies ideas. The game takes liberties wherever that makes a better world to play in.                                            |

Every other rule here is a design choice made to fit those decisions. [Open questions](open-questions.md) lists the ones worth revisiting.

## Principles

1. **Start from the thing people want.** A resource joins the world when at least two things worth having are made from it.
2. **A few materials, many uses.** Variety comes from combining them. A new material has to do something the others can't.
3. **Every step ends in something useful.** No step exists only to feed the next.
4. **The right tool opens the rock.** A tool that is too weak does nothing and wastes nothing.
5. **Nothing is decided by chance.** The same materials always make the same thing.
6. **What people see is what it does.** Bronze looks like bronze. A breastplate protects the chest and nothing else.
7. **Nobody is made to grind.** Making the same thing again never teaches or unlocks anything here.
8. **Everyone follows the same rules.** NPCs use real materials, real workshops and the same times.

## What is included

| Stage                         | What players get                                                                                                                                                            | Can start when                                                                                                  |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| **1. Workshop and metals**    | Clay, charcoal, bricks, planks, leather. Kiln, furnace, anvil, workbench and tanning rack. Copper, tin, iron and steel. Tools, weapons, armor, shields, arrows and storage. | [Loose rock can be broken](../destructible-environment/README.md#what-is-included)                              |
| **2. Rare metals and jewels** | Silver, gold and crystal. Star iron and mountain copper. Skysteel, orichalcum, jewelry and crowns.                                                                          | Stage 1                                                                                                         |
| **The lost mines**            | Adamant, and the [buried mines](lost-mines.md) it comes from. First worked from the mouth, later walked into.                                                               | Stage 2. The part underground waits for [its own design](open-questions.md#design-tasks).                       |
| **3. Light and glass**        | Sand, glass, beeswax and resin. Candles, torches, lanterns and window panes.                                                                                                | A design for [light](open-questions.md#design-tasks)                                                            |
| **4. Cloth and color**        | Wool, flax and dyes. A loom. Clothes, banners, rugs and tents in the colors people choose.                                                                                  | Clothing that can be recolored, and animals or plants to supply it                                              |
| **5. The table**              | Salt, honey, grain and cooking pots. Food that keeps and meals worth sharing.                                                                                               | [Changing supplies](../../projects/changing-supplies-feature-spec.md)                                           |
| **6. Fine building**          | Lime mortar, roof tiles, marble and iron fittings.                                                                                                                          | The building kit in [ND07](../../maintainers/needs-design.md#nd07--editable-buildings-that-become-usable-homes) |

[Resources](resources.md) covers all of them, so that what is built first leaves room for the rest. **The lost mines come next.** Stages 3 to 6 each need a system that isn't there yet. They don't depend on each other.

### Not included

- **Money.** Metals are worth trading. Coins need a design for [exchange](../../maintainers/needs-design.md) first.
- **Tools and gear that wear out.** [Destructible environment](../destructible-environment/README.md) already decided this for tools.
- **Quality and skill levels.** Two people who make the same sword make the same sword. A project for skills can add craft and a maker's name on top.
- **Magic in metals.** The rare metals are remarkable and still only metal.
- **Digging new mines.** Ore lies in open ground, or in [old mines](lost-mines.md) that people clear. Nobody cuts a new tunnel.
- **Machines** such as mills, wind bellows and trip hammers.

## Who works on what

Mike set this boundary on December 26, 2026. Several projects run side by side, each on its own branch.

| This project owns                                                                                                                                                                        | Other projects own                                                                                                                                    |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Which natural resources exist, where they occur, which tools they need, how much each one gives, how long it takes, what comes back, and how players **and NPCs** find and collect them. | The crafting system, weapons, construction, skills, item quality, and what happens to homes while their owners are offline. Weather is also separate. |

The workshops, methods, armor and making list described in this specification are built and stay as they are. The project that owns crafting takes them from here.

**Where the two meet**, this project follows a working rule. It may add the one simple step that makes a new raw resource usable, such as a bar from ore, and any tool that is needed to collect a resource. It says what the resource is meant for, and leaves weapons, armor, building parts and quality to their owners.

## How it fits with other features

| Feature                                                                                                                | What changes                                                                                                                                                                                                                        |
| ---------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [Trees and rocks](../destructible-environment/README.md)                                                               | Ore rocks and clay banks are worked by the [same rules](../destructible-environment/working-with-tools.md) as trees and boulders. Metal axes and picks are faster. Charcoal gives felling a lasting purpose.                        |
| [Rocks that hold something](../destructible-environment/rocks-and-mining.md#flint-ore-and-other-seams)                 | Ore rocks are loose rock that holds ore. Seams inside cliffs follow when cliffs can be quarried.                                                                                                                                    |
| [Making and carrying](../../worlds/base/items.md)                                                                      | Hand crafts work as before. Some work now needs a workshop within reach.                                                                                                                                                            |
| [Combat](../../worlds/base/combat.md) and [body parts](../physical-combat/README.md)                                   | Metal weapons join the existing ones. Armor protects the part of the body it covers.                                                                                                                                                |
| [Shields](../../worlds/base/shield-defense.md)                                                                         | Metal-faced shields guard better than wooden ones, by the same guard action.                                                                                                                                                        |
| [Hunting](../../worlds/base/first-playable-survival.md)                                                                | Large animals also give hide.                                                                                                                                                                                                       |
| Buildings and homes                                                                                                    | Bricks, planks and iron are made here. The [building kit](../../maintainers/needs-design.md#nd07--editable-buildings-that-become-usable-homes) decides what walls and roofs need. A workshop piece is placed whole, like furniture. |
| [Property](../goals-and-intentions/property-and-exchange.md) and [cooperation](../goals-and-intentions/cooperation.md) | People lend a workshop, trade bars for a finished blade, or object when someone empties their ore pile.                                                                                                                             |
| [Heat and materials](../../projects/heat-and-materials-feature-spec.md)                                                | That proposal covers fire that spreads, and firing a clay bowl by hand over real heat. Kilns and furnaces here are complete without it. If it arrives, it owns their heat.                                                          |
| [Knowledge](../../worlds/base/knowledge.md)                                                                            | People learn a method from someone who knows it, as today.                                                                                                                                                                          |

## Maintained records

- [Delivery tasks and acceptance](../../maintainers/resources-and-crafting.md) · [Limits](../../limits/resources-and-crafting.md) · [Bundled world profile](../../worlds/base/resources-and-crafting.md)
- [Technical design](../../projects/resources-and-crafting-tech-design.md)
- Evidence: [materials in history](../../research/natural-resources-and-destruction/materials-in-history.md) · [what other games teach about resources](../../research/natural-resources-and-destruction/README.md)
- Wider ideas not selected here: [materials](../../repertoires/materials-resources.md), [objects](../../repertoires/objects.md) and [technology](../../repertoires/technology.md)
