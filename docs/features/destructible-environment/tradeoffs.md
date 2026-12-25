# Alternatives and tradeoffs

[Destructible environment](README.md)

This page records why the rules are what they are, what was turned down and what would change the choice. The evidence is in the [research summary](../../research/natural-resources-and-destruction/README.md).

## One shared system or one for each thing

| Choice                                     | For                                                                                                                    | Against                                                                                                           |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| **Shared rules, separate shapes** (chosen) | A trunk can hit a wall, and both already speak the same language of damage, support and results. New things cost less. | The shared part must stay small, or every thing carries rules it doesn't need.                                    |
| Trees as their own feature                 | Fastest first result                                                                                                   | Buildings and rock would each invent damage, warnings and leftovers again. A falling tree meets all of them.      |
| Everything made of small blocks            | Total freedom                                                                                                          | It suits neither realistic trees and houses nor the look of this game, and every block has to be stored and sent. |
| Everything simulated by physics            | Endless surprises                                                                                                      | Results differ between computers. A shared, lasting world needs one answer.                                       |

The first version of the shared rules needs only what trees use. Rock and buildings extend them when their stages begin.

## Every reachable tree is real

**Mike's choice.** The alternative was a few marked trees among scenery.

- **It keeps a simple promise.** Players never test a tree to see whether it counts.
- **It costs a lot.** The larger current map has 971 reachable trees. Today's limit for solid obstacles on a map is 400. Technical design has to raise that safely before anything else.
- **It makes the woods matter.** Cover, routes and views change when trees go.

**If the cost proves too high,** thin the woods or make fewer, larger trees before making some of them fake.

## Trees fall only toward the notch

Real trees also follow their lean, the wind and the slope. Fellers can only correct a small lean.

**Mike's choice.** The cut alone decides. Everyone can see from the notch where a tree will go, and the same tree falls the same way on every screen. Eco made a similar change: its trees now fall towards the side that was hit first.

| Choice                                                | Effect                                                                                                      |
| ----------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| **The cut decides** (chosen)                          | Natural enough to understand at a glance, and always the same.                                              |
| The cut, plus lean and slope                          | More natural and harder to predict. Some trees beside houses could never be dropped safely.                 |
| Full physics, with trunks that bounce, roll and catch | The most dramatic. Accidents become common, and keeping every player's screen in agreement costs much more. |

Wind and lean may return with [storms](open-questions.md#design-tasks), where the player can see the cause.

**No hung-up trees.** Real trees often lodge in their neighbors. In a dense wood that would happen all the time and turn each job into two. Trunks slide off and reach the ground.

**A new notch can be cut.** In an earlier draft the first notch was final. Someone could then cut a tree most of the way through, leave it pointing at a neighbor's hut, and the neighbor could never make it safe.

**No rolling logs.** Valheim's rolling logs are exciting and kill people by accident. They would also need moving objects to agree across every player's screen. Trunks stay where they land.

## Nobody is asked for a direction

An earlier draft let the player turn an arrow before one-click work began. Mike turned this down on December 25, 2026, because it asks the player to manage too much detail. A tree should simply fall the way it was cut.

So the character picks a sensible side, and most players never think about it. The strip on the ground remains, because it warns people. It isn't a control.

Swinging for yourself still gives more: a faster job, a say in where the tree lands, and a finish in awkward places. Someone who can't aim can put the place in a typed request. They are never prompted for it.

## Aimed swings save time only

- **Extra wood for good aim** was turned down. It would make aiming compulsory for anyone who cares about supplies, and it would create wood that the tree didn't have.
- **A streak that resets on a miss**, as in Rust, was turned down. It punishes looking around and talking.
- **A timing bar** was turned down. It takes the eyes off the tree.

About a third less time for perfect play on a large tree is a starting value. If players feel forced to aim, lower it. If nobody bothers, first improve the feel, then raise it.

## Falling things hurt, and don't kill

| Choice                                          | Effect                                                                                     |
| ----------------------------------------------- | ------------------------------------------------------------------------------------------ |
| No harm at all                                  | A crashing tree feels fake. No reason to look first.                                       |
| **Hurt, down to a last bit of health** (chosen) | Danger is real and gives good stories. Careless or cruel people can't end a life this way. |
| Can kill                                        | The most honest. It opens an easy way to kill without the confirmation other attacks need. |

**Mike's choice**, on December 25, 2026. NPC death is lasting in this world, so an accident with a tree would be a heavy price. Leaving people helpless at zero health was turned down as well. An NPC has no way to recover from that by themselves, so it would be death by another name.

## Stumps that sprout

Games disagree. In some, leaving the stump brings the tree back. In others, clearing it does. Real broadleaf trees sprout, and conifers don't.

Following nature gives each kind of tree a use. Birch and broadleaf give poles again and again from one stump. A conifer gives more poles from a single felling, and comes back only from seed. The stump _shows_ which it is, so players don't need to know any other game's rule.

## Slow regrowth, no resets

**Resetting land when nobody is near** is what Enshrouded and many shared servers do. It is cheap. It also breaks the promise that a cut tree stays cut.

**Regrowing somewhere else** is what BitCraft does. Supply stays steady, but the place you cleared never heals, and trees appear where nobody would expect them.

**Growing in place, slowly** keeps the promise. The risk is that people cut faster than woods grow. Bellwright and Manor Lords players describe this. Coppicing, planting and fallen branches are there to answer it. If a busy world still runs bare, change growing times and the number of trees before adding any hidden supply.

**Regrowth must not wait.** Icarus shipped lasting worlds without it and added it more than two years later. Here it comes before any world that is meant to last.

## Berries and reeds refill

**Mike's choice.** Two others were turned down.

- **Reeds only** would have kept food pressing people toward hunting, fishing and exploring.
- **Neither** would have ended building on the main map after about four complete camps, when the fiber ran out.

The danger is that food becomes too easy. The bundled world's patches together can feed almost six people, if someone keeps picking every one of them. Seven start there. With the [fish that come back](#fish-come-back), there is enough for all of them. Much slower berries were considered and turned down for now. Animals don't come back, so [people would starve](../../research/natural-resources-and-destruction/supply-and-use.md#what-this-shows) once those were gone. If hunting stops mattering, slow the berries [a little](../../worlds/base/natural-resources.md#supply-against-use) before the reeds.

## Fish come back

**Mike's choice**, on December 25, 2026.

- **Leaving fish as they were** would have ended fishing on the main map after ten catches. Berries would have been the only lasting food.
- **Fish that breed**, fewer when few are left, would be more natural. A place fished empty might then never recover. It also needs a design for how animals live and multiply.
- **Fish that swim in at a steady pace** (chosen) are simple to understand, and no place is lost for good.

The cost is that food gets easier again, and hunting is needed less. It still gives bones and a change of diet.

## A first use for stone

**Mike's choice**, on December 25, 2026: low stone walls come with breaking loose rock. The alternative was to wait for stone buildings. Breaking rock would then have had little point beyond clearing ground.

The rules for the wall itself are proposals to test:

- **Low, so it doesn't replace the fence.** A wall as tall as a fence would need no poles or fiber, and fences would lose their purpose. Taller stone walls wait for the building kit.
- **Everyone can climb it, animals too.** A ring that wolves couldn't cross would let someone shoot them in complete safety.
- **Climbing takes a set time.** A wall is so thin that merely walking slower across it would hardly be noticed.
- **Anyone can take it apart by hand.** This keeps a wall from blocking a path for good. It also means that a wall protects nothing by itself.

## Rock that never returns

**Mike's choice.** It gives places a history and makes a good outcrop worth something.

The danger is an old world with nothing left to mine. Large outcrops, tools that don't wear and material that can be reused push that far away. If it still happens, open new land before making rock grow.

## Quarrying from the top down

- **Free tunnelling** was ruled out by Mike.
- **Cutting under a ledge** would need rock that hangs, cracks and falls. It is dramatic. It would also need the full collapse rules, and it kills by surprise.
- **Taking the top block first** looks like a real quarry. It is safe, and it changes the land just as much.

## Digging with a shallow limit

Valheim allows eight meters up or down. This design starts at 1.5 meters, about shoulder height, for three reasons. The ground on the current maps is only a few meters tall in places. Every change must agree with walking, water, buildings and people's memory of the place. A shallow limit also keeps a careless digger from ruining a shared field.

**The first recommendation was to leave the ground alone** and break only objects and buildings. Mike chose to include soil, within limits. The main reason to be careful is technical: Epic's own guidance for earlier Unreal versions calls changing the ground during play a massive task. So this stage begins with a test, and it is last.

## Workers that cut real trees

Medieval Dynasty's woodcutters produce logs without felling anything. It never fails, and it never makes sense either. NPCs here live by the same rules as players, so their work has to be real.

The cost is that they can fail. Paths get blocked, tools go missing, and woods run out. A failure that explains itself is a story. A failure that doesn't is a bug report.

## Tools without wear

Wear would use up flint, which never returns, and add a chore. Games that make one axe last for one or two trees are criticized for it. If tools are ever to wear, there must first be a renewable way to repair them.

## Heavy logs stay in the world

A bag that holds six logs is convenient. It removes the reason to choose a tree near home, to split wood on the spot, to ask for help or to wish for a sled. The easy path, splitting where it fell, keeps this from becoming a burden.

If hauling turns out to be the dullest part of the job, make processing on the spot better before making logs lighter. Dragging also waits until something uses a whole log. Before that it would be work without a purpose.

## Homes while their owners are offline

**Mike's choice:** each world decides.

- **Always protected** means nobody loses a house overnight. An abandoned house could then block a good spot for good.
- **Never protected** is today's rule. In other games, losing a base while offline is a common reason to quit.

Small groups of friends and large public worlds need different answers, so one rule for all of them would be wrong somewhere.
