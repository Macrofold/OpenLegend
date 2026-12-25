# Building work

[Construction](README.md) · [Planning](planning.md) · [Parts and materials](parts-and-materials.md) · [Holding up and falling down](support-and-collapse.md) · [Site work](site-work.md) · [Rooms and living](rooms-and-living.md) · [Changing and repairing](changing-and-repairing.md) · [Damage and protection](damage-and-protection.md) · [Homes and settlements](homes-and-settlements.md) · [NPC builders](npc-builders.md) · [World settings](world-settings.md) · [Scenarios](scenarios.md) · [Tradeoffs](tradeoffs.md)

Mara has drawn a cottage, and its outline stands in the grass beside a pile of timber, wattle and thatch. Mara presses **Keep building**. The character lifts an armful, walks to the first corner and raises a post, a beam and a woven panel in one movement. Five seconds later there is a real piece of wall. When Tavin arrives, they start on the opposite side without being given a job. Ada sits down exactly where the last wall goes, and the wall waits until Ada gets up. Before the evening rain, only the door and the shutter are left. Mara was saving those.

This page says how an outline becomes a building. Numbers here are the bundled world's starting values, to be tested by playing. Each world [sets its own](../../worlds/base/construction.md#work-and-loads). All times are real time at normal speed.

## Steps

Work is done in **steps**. One step is one visible act that fits one part, or a small group of parts that goes up together. The parts are separate again as soon as the step ends: each can later be swapped, repaired, taken down or broken alone. Grouping exists because the example cottage has 54 parts, and 54 separate acts would be dull.

| One step                                        | What goes up together                                                                                                                                             | Bundled world |
| ----------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------: |
| Framed bay                                      | The beam, the panel, and any post at either end that isn't standing yet. A post shared by two bays, corner posts included, goes up with whichever is built first. |           5 s |
| Roof frame                                      | The frame. An end frame includes its gable panels.                                                                                                                |           5 s |
| Roof section                                    | One section                                                                                                                                                       |           4 s |
| Door                                            | One door                                                                                                                                                          |           4 s |
| Shutter                                         | One shutter                                                                                                                                                       |           3 s |
| Floor section                                   | One section                                                                                                                                                       |           3 s |
| Stair flight                                    | One flight                                                                                                                                                        |           6 s |
| Solid wall section                              | One section of stone, brick, log or earth                                                                                                                         |           6 s |
| Scaffold bay                                    | One bay                                                                                                                                                           |           2 s |
| A single part, when the player asks for just it | One post, beam or panel                                                                                                                                           |           3 s |

Every other kind of part, such as a footing or a length of fence, is one step each, with a time set by the world.

**A step is all or nothing.** Until it ends, none of its parts is there. When it ends, all of them are.

**Asking for one part.** The player can fit a single part instead of its group, for example to raise the whole frame first and fill in the panels later. This takes longer in total: a bay's post, beam and panel fitted one by one take 9 seconds in the bundled world instead of 5.

**Not enough materials for the group.** The step fits what it can, frame first. If Mara has a post and a beam but no wattle, the post and beam go up. The panel stays in the plan. A short step never takes longer than the full one.

**Tools.** The builder needs a tool that suits the material. In the bundled world, poles, wattle, thatch, cloth and turf need only the cutting tool used for gathering. Timber, planks and logs need an axe or a saw. Stone and brick need a hammer. Building never uses a tool up. Without the right one the step doesn't start: "You need an axe or a saw to fit timber." The builder must also [know how](parts-and-materials.md#knowing-how).

**Body.** Building uses energy like other work. In the bundled world, being hurt or hungry doesn't slow it.

### The example cottage in 24 steps

[The example cottage](parts-and-materials.md#the-example-cottage) is 5 x 4 m with timber frame, wattle panels, thatched roof, one door and one shuttered window. Mara has drawn it on level ground, has the stock on site and knows timber framing. Mara marks the door and the shutter **Leave for now**, then presses **Keep building**.

- **Steps 1 to 12, the walls.** The first bay raises two posts, a beam and a panel. Each of the next ten needs one new post. The twelfth meets a post at both ends, so only its beam and panel are added. One bay holds the door panel, with an open doorway. Another holds the window panel. By step 12, 36 parts are standing and Mara can walk in and out through the doorway.
- **Steps 13 to 16, the roof frames.** Four frames stand across the house, resting on the two long walls. Each end frame brings the three gable panels that close the triangle beneath it. The house now has its shape and no roof. Rain falls straight in.
- **Steps 17 to 22, the roof.** Six thatch sections, three on each slope. Each one keeps the ground beneath it dry from the moment it is fitted. **Keep building** now stops: "Two parts are left for now."
- **Step 23, the door.** Mara points at it and presses **Build**.
- **Step 24, the shutter.** The same again.

| Steps    | What is fitted           |  Count | Parts in them                    | Time each, bundled world |     Total |
| -------- | ------------------------ | -----: | -------------------------------- | -----------------------: | --------: |
| 1 to 12  | Wall bays                |     12 | 12 posts, 12 beams and 12 panels |                      5 s |      60 s |
| 13 to 16 | Roof frames, with gables |      4 | 4 frames and 6 gable panels      |                      5 s |      20 s |
| 17 to 22 | Roof sections            |      6 | 6 sections                       |                      4 s |      24 s |
| 23       | Door                     |      1 | 1 door                           |                      4 s |       4 s |
| 24       | Shutter                  |      1 | 1 shutter                        |                      3 s |       3 s |
| **All**  |                          | **24** | **54 parts**                     |                          | **111 s** |

That is 1 minute 51 seconds of fitting. [How long it should take](#how-long-it-should-take) explains the rest of the five minutes.

## Loads and site stock

**Site stock** is the material a builder can draw on without a special trip. It must be all of these:

- lying or stored near the site: in the bundled world, within 20 m of the edge of the planned building;
- somewhere the builder can walk to and reach, including a chest they can open;
- theirs to use: their own, left at this plan's drop-off spot, offered to them for this building, or loose material they have no reason to think is anyone's.

Nothing arrives by magic. Timber stacked by the river 200 m away isn't site stock until someone brings it.

**Drop-off spot.** Anyone allowed to change the plan can mark one. Anyone allowed to help can leave materials there. They remain ordinary goods until fitted, so a passerby can physically take them.

**What the game never takes by itself.** It never uses a part of a standing building, something the character knows is someone else's, or something kept or treasured. The player can still choose such a source by name. If the only oak beam nearby is one Mara saved from a parent's old house, the list says a beam is missing. Mara may still pick that beam by name.

**Loads.** The materials list counts armfuls, called loads, because nobody wants to count sticks. In the bundled world:

| What is carried to the example cottage      | How it is counted | Hand loads |
| ------------------------------------------- | ----------------- | ---------: |
| 12 wall bays, with the door and the shutter | 3 bays to a load  |          4 |
| 4 roof frames with their gable panels       | All in one load   |          1 |
| 6 roof sections                             | 2 to a load       |          3 |
| **Total**                                   |                   |      **8** |

A simple sled of poles and cord carries 3 hand loads, so 8 loads are 3 sled trips. One stone, brick or cob section is one load, and two turf sections are one load. A real stone section weighs far more than a person can lift, so this is a deliberate simplification.

**There is no carrying limit in the game today.** A character can pick up any amount, so one person could carry the whole cottage at once, and neither loads nor the sled would mean anything. The counts above are targets. They depend on [CON-N03](README.md#needs-design), which must settle how much material each part takes and how much a person can carry. Until then, don't read the hauling times on this page as promises.

## Build and Keep building

**Build** does one step: the step that contains the part you point at. The character picks up what it needs from site stock, walks to the place, fits it and stops. Straight after drawing, with nothing pointed at, Build does the first ready step in the order below. So a player who doesn't care to plan ahead can draw and start at once.

**Keep building** does step after step without another press.

It stops in exactly these cases:

| Why it stops                                                                                                      | When                                                                                            |
| ----------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| The player moves the character                                                                                    | After the step being fitted. At once, if they were only carrying.                               |
| The player presses Stop                                                                                           | At once. The unfinished step is dropped and the materials kept.                                 |
| The work is [interrupted](#interruptions)                                                                         | At once                                                                                         |
| No ready step can be done, even partly, with the site stock                                                       | Before the next step. It names what is missing and where the character knows more can be found. |
| Every part left is marked **Leave for now**, blocked, being fitted by someone else, or waiting for a part that is | Before the next step. It names the reason.                                                      |
| Everything in the plan is fitted                                                                                  | At the end                                                                                      |

A part is **ready** when what holds it already stands. Pressing Build on a part that isn't ready starts nothing and says why: "This roof frame needs both walls under it first." [Checks run again](planning.md#checks-and-messages) as each step starts and ends, because the world may have changed since the plan was drawn.

**The order Keep building follows.** First it finishes bays already begun, such as a frame without its panel. Then it takes ready parts, lowest first and nearest first among those. It never fits a part that would close off another part still to come. If a stone oven must go in through a gap, the oven goes in before the gap is filled.

**Changing the order.** The player can point at any ready part, or mark parts:

- **Do this first** puts a part at the front. If it isn't ready, the steps it needs come first. With rain coming, Mara marks one corner of the roof, and the walls and frames beneath that corner go up before the rest.
- **Leave for now** skips a part until the mark is removed. Parts that need it wait too.

The marks belong to the plan, so everyone who can look at the plan sees them. They guide **Keep building**. They don't stop anyone from pointing at a marked part and pressing **Build**.

## Reaching high places

A character fits a part from any place they can stand, as long as the part's lowest fixing point is within reach above it. In the bundled world that reach is 3.5 m. They may stand on the ground or on a finished floor below, and use a short builder's ladder. The ladder is part of the act: it needs no material and is not left behind.

- **The cottage needs no scaffolding.** Its roof frames and roof sections are fixed at the top of the 2.4 m walls.
- **A two-story house needs none either**, if its upper floor goes in first. The upper walls and the roof are then fitted from that floor.
- **A free-standing stone wall 4.8 m high does.** Its four rows start at 0, 1.2, 2.4 and 3.6 m. The first three are fitted from the ground. The fourth is out of reach.

Where a part is out of reach, the plan adds **scaffolding**: light temporary parts taken from site stock and listed with the other materials. One step takes all of it down, in the bundled world at 2 seconds a bay, and every piece comes back.

Scaffolding belongs to the people of the plan. Anyone can climb it, including someone the builder would rather keep out. It stays until someone chooses to remove it. In the bundled world, the builder gets one reminder if it is still up one real hour after the work is done. It never vanishes by itself.

## People and things in the way

**When a builder starts fitting a part, anyone standing where it goes steps aside.** They walk to the nearest free spot by themselves, only as far as the part needs, and the work goes on meanwhile. Nobody has to ask them.

| Who is in the space                                                                | What happens                                                                                                                    |
| ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| An NPC who isn't doing anything                                                    | Steps aside                                                                                                                     |
| A player's character that is standing idle                                         | Steps aside. If the player gives any order or steers, that takes over at once                                                   |
| A character whose player is steering them                                          | Stays under the player's control. The step waits                                                                                |
| Someone busy with an activity, such as cooking or fighting                         | Finishes it first. The step waits                                                                                               |
| Someone asleep, knocked out or unable to walk, or with no free spot they can reach | Stays. The step waits                                                                                                           |
| A wild animal                                                                      | Has usually run already, because [wild animals keep away from people](../../worlds/base/animal-responses.md#people-coming-near) |
| A dog, a pet or another tame animal                                                | Steps aside as a person does                                                                                                    |
| An object                                                                          | Stays. The step is refused, or waits if it has already begun                                                                    |

**Nobody is ever pushed, crushed or sealed in.** Stepping aside is an ordinary short walk in a straight line. If a wall, a drop or another person is in the way, they choose another free spot. If there is none, they stay. In the bundled world nobody walks more than 3 m to make room.

**When the part is ready to go in and something is still there, the step waits.** If the space clears in time, the step goes on. If not, it stops and gives the reason. The bundled world waits 10 seconds.

Ada stands idle where the seventh wall bay goes, watching the work. Mara starts on that bay. Ada takes one step to the side, and the bay goes up on time.

- **Ada is cooking there.** She stays at her pot. Mara's step waits when the bay is ready to go in. If Ada finishes within ten seconds, she steps aside and the bay goes in. If not, the step stops, Mara still has the materials, and Mara reads "Ada is cooking where this wall goes."
- **With Keep building**, the character moves on to the eighth bay and tries the seventh once more after the other ready steps. If Ada is still there, it stops.
- **Ada is asleep.** The step waits and stops in the same way. Mara can mark the bay **Leave for now** or change the plan.
- **Ada's player walks her back into the space.** While they steer, Ada stays where they put her. The step waits, and stops after ten seconds.
- **Ada's player has left the world.** Ada takes up no space, so the bay goes up. When Ada returns, Ada stands at the [nearest free spot](damage-and-protection.md#building-used-to-harm-others). Otherwise anyone could stop a building for good by leaving the world in its doorway.
- **Mara can't see who is there.** The message is only "Something's in the way", whatever it is.
- **Someone steps into the space during a step.** The step holds where it is while they step aside again, and the same ten seconds apply. An unfinished part isn't solid, so nobody can be caught in it.

If the thing in the way is the builder's own loose goods, the game offers to move them aside. Goods the builder knows to be someone else's are treated like any other obstacle.

## A way out

**A part that would leave a space with no way out is refused, whether or not anyone is inside:** "This would leave no way out of here." The rule stops people from being walled in by accident or on purpose. The message is always the same, so it never tells anyone whether a person is in there.

A way out means that a person inside can leave without breaking through a wall, floor or roof. A space counts as closed when everything around it is higher than a person can climb, with or without a roof. In the bundled world a person can climb over anything up to 1.5 m high, so a garden wall or a sheep pen never needs a gate.

| Counts                                                                                                                                                   | Doesn't count                                                                             |
| -------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| An open doorway                                                                                                                                          | A panel that someone could break                                                          |
| A door, gate or hatch, whatever lock or bar it has, because someone shut in [can always force it](damage-and-protection.md#building-used-to-harm-others) | An opening whose lower edge is too high to climb to: in the bundled world more than 1.5 m |
| A window or gap a person can climb through: in the bundled world at least 0.5 x 0.6 m                                                                    | A smaller opening                                                                         |
| Stairs, a ladder or a hatch to a space that has a way out itself                                                                                         | An opening above a drop that would hurt: in the bundled world more than 1.5 m             |

Mara draws a storeroom and forgets the door. Eleven of its twelve bays go up. The twelfth is refused, and the plan offers to add a door, leave that bay open or seal it off. Mara adds a door, and the work goes on.

**A lock or bar is never refused by this rule.** Fitting one leaves the door a way out. Turning the key on somebody is something a person does, and the escape rules answer it. A cell with a locked door can be built. A box with no door around a person can't.

**Seal it off** is a separate choice for closing a space on purpose, such as a disused cupboard or a tomb. The builder must first have looked over the whole space. Goods or a body they have seen there can be sealed in, once they confirm it. Nothing else may be inside. The space is checked again as the part goes in. If it holds a person or an animal, awake or asleep, or any object the builder hasn't seen, the answer is only "Something's in the way". It is the same for all of them. A builder who has looked everywhere and still gets that answer learns that they missed something, and never what. That much is accepted, because the alternative is to seal somebody in.

## Working together

Anyone with the right to [help build](homes-and-settlements.md#caretakers-and-rights) may fit any ready part, using their own materials or the site stock. NPCs [work the same way](npc-builders.md#same-rules).

- **One person fits a part, and nobody else can fit a part that shares a joint with it until the step ends.** Two people can work on opposite walls, or on bays with another bay between them. If Tavin points at the bay beside the one Mara is fitting, Tavin's character waits until Mara's step ends.
- **Nobody is assigned work.** Each person chooses. **Keep building** passes over whatever someone else has begun.
- **One person can always do it.** A heavy piece, in the bundled world anything over 60 kg such as a main timber beam, can be raised by one person with a prop in the ordinary time. The prop is part of the act and needs no extra material. From [stage 3](README.md#scope-and-stages), two people can raise such a piece together in half the time.
- **A mistake is easy to take back.** In the bundled world, a helper can take back a part they fitted within the last 10 minutes and loses nothing, even without the right to take down. If anything now rests on it, they can't.
- **The building remembers who fitted each part.** Only people who were there, or were told, can see it. It is a reason to expect thanks or a share, not [a right to one](../goals-and-intentions/property-and-exchange.md#what-it-means-to-have-something).

### The cottage with three helpers

Mara, Tavin, Ada and Joss work from one stock. They start three bays apart, so nobody waits for a shared post. On the roof, the two slopes fix to opposite sides of the frames, so they share no joint. In the bundled world, with nobody idle, the fitting goes like this:

| Round     | Mara                  | Tavin                  | Ada                   | Joss                   |     Time |
| --------- | --------------------- | ---------------------- | --------------------- | ---------------------- | -------: |
| 1         | Bay 1                 | Bay 4                  | Bay 7                 | Bay 10                 |      5 s |
| 2         | Bay 2                 | Bay 5                  | Bay 8                 | Bay 11                 |      5 s |
| 3         | Bay 3                 | Bay 6                  | Bay 9                 | Bay 12                 |      5 s |
| 4         | Roof frame 1          | Roof frame 2           | Roof frame 3          | Roof frame 4           |      5 s |
| 5         | Left end roof section | Right end roof section | Left end, other slope | Right end, other slope |      4 s |
| 6         | Middle roof section   | Middle, other slope    | Door                  | Shutter                |      4 s |
| **Total** |                       |                        |                       |                        | **28 s** |

The same 111 seconds of fitting is shared by four people, about 28 seconds each. The target for the whole job is about 2 minutes. The rest goes on carrying, walking around one another, and waiting for the walls before the frames can go up.

### The last pole

Mara and Tavin each need a pole, and one is left. Tavin picks it up first, so Tavin has it. If they reach for it at the same instant, one of them still gets it, never both and never neither. **Materials are held from the moment they are picked up until they are fitted or put down.** The pole can't be counted twice.

Mara's step can't use a pole that Tavin holds. Mara's character fits what it can and keeps the rest, and Mara reads "There are no poles left here." Nothing Mara carries is lost.

If the plan changes while someone is carrying, their load is still ordinary material. It goes into another ready part, or is set down at the site.

## Interruptions

If fitting is interrupted, that step's parts aren't there, the materials are kept, and everything already finished stays. An interruption is any of these: being hurt, falling asleep or unconscious, dying, losing the connection, or leaving the world. Only the last few seconds are ever at risk.

**A builder logs out halfway through a step.** Mara is on the ninth bay, three seconds into five, when the connection drops.

1. The ninth bay isn't built. Bays one to eight stand.
2. The post, beam and panel stay with Mara, so Tavin can't use them.
3. Mara's character is open to harm for the [ordinary five real seconds](../../worlds/base/lifecycle-and-protection.md#human-logout-and-return) and is then protected like anyone who is away.
4. Tavin can build the ninth bay from the site stock while Mara is gone.
5. When Mara returns, the materials are still in hand. Nothing starts by itself. If the bay is still open, Mara begins it from zero.

**A lost reply.** If the connection fails just as a step ends, the player sees "Outcome not confirmed" until the answer is known. Asking again finds the first result. It never fits or spends twice.

**A pause.** While the world is paused, plans can be drawn and read, and no building work happens. A step under way goes on from the same point when the world resumes.

**Trouble with the service behind NPC thinking** never stops, spoils or lengthens building work.

**A half-built house is really half-built.** Rain falls through the missing roof, and people can climb through an open frame. It stays exactly as it is until someone acts, for a day or for a year.

## How long it should take

These are the bundled world's targets. They are goals to test by playing, not measured results.

| Work                                                                              | Target           |
| --------------------------------------------------------------------------------- | ---------------- |
| Lean-to, alone                                                                    | 1 to 2 minutes   |
| Example cottage, alone, from stock on site                                        | About 5 minutes  |
| The same with three helpers                                                       | About 2 minutes  |
| The same alone from bare ground, including planning, nearby gathering and hauling | About 30 minutes |
| Two-story house, alone, from stock on site                                        | About 12 minutes |

**Where the five minutes go.** The whole job is 300 seconds. Fitting takes 111. The other 189 seconds, just under 8 for each step, go on everything between steps:

- **Fetching.** Eight hand loads from a stock at the far limit of 20 m means 320 m of walking there and back. At the bundled world's [ordinary walking pace](../../worlds/base/navigation.md#ground-travel-and-map-sharing) that is about 50 seconds. A closer stock takes less.
- **Handling and choosing.** The remaining 140 seconds or so, about 6 for each step, are for picking up and setting down, moving between working places, and the player looking, pointing and deciding.

If playing shows that the time between steps is dull, it should be shortened before the visible work is. If loads can't be settled as described, these targets must be set again ([CON-N03](README.md#needs-design)).

**For groups,** a bigger project should mean a bigger building with several places to work at once. Each person's share of the hauling should stay about the same.

## What happens when

| Situation                                                              | What happens                                                                                                                                                                                                                                                     |
| ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A helper leaves carrying your materials                                | They have the materials. The plan shows them as missing. You can ask for them back. The game doesn't return them or call it theft.                                                                                                                               |
| A helper brings the wrong material                                     | It lies in the stock as ordinary goods. A step never uses a material the plan doesn't name. Someone who may change the plan can switch the part to it.                                                                                                           |
| Two people fit neighboring parts and only one support remains for both | The step that ends first counts. The other is checked again, stops with "This won't hold", and its materials are kept.                                                                                                                                           |
| A support is removed while someone carries the part it would hold      | The step doesn't start. The builder is told what is missing and keeps the load.                                                                                                                                                                                  |
| The last wall would leave the stock inside and the builder outside     | With a doorway, the builder walks in for it. With none, the wall is refused for leaving no way out.                                                                                                                                                              |
| The stock is inside a building the builder can't enter                 | It isn't site stock for that builder. The list shows it as missing.                                                                                                                                                                                              |
| Night falls or a storm begins                                          | Work goes on at the same pace. Anything the builder can't see is only "Something's in the way".                                                                                                                                                                  |
| The builder is attacked                                                | A blow that hurts ends the step at once, and the materials are kept. A threat alone ends nothing. Pressing Stop frees the character at once.                                                                                                                     |
| The builder dies                                                       | The step ends. What they carried follows the ordinary rules for a dead person's belongings. Finished work stays, and others with rights carry on. See [caretakers and rights](homes-and-settlements.md#caretakers-and-rights).                                   |
| A helper's right is taken away during a step                           | That step finishes. The next one is refused. Finished work stays.                                                                                                                                                                                                |
| Someone without the right to help tries to fit a part                  | The bundled world refuses it, on the building or [too near it](homes-and-settlements.md#neighbors). This is a [stated rule](world-settings.md#the-three-stated-rules). Emergency help is the [exception](damage-and-protection.md#building-used-to-harm-others). |
| The builder is very small or very large                                | Same steps, times and reach. They need room to stand. If there is none, the message is "There's no room for you to work here." NPC children in the bundled world [choose small, safe jobs](npc-builders.md#what-happens-when).                                   |
| Someone inside is too large for the only way out                       | The closing part is refused with "Something's in the way".                                                                                                                                                                                                       |
| A person walks into a space after the builder looked it over           | Seal it off checks again as the part goes in, and refuses.                                                                                                                                                                                                       |
| Someone is standing on scaffolding when it is taken down               | The step waits, then stops, like any other work with a person in the way.                                                                                                                                                                                        |
| Everyone with rights leaves with scaffolding still up                  | It stays, and anyone can climb it.                                                                                                                                                                                                                               |
| The plan is deleted while people are building                          | Steps under way finish, and the next ones stop. Fitted parts and materials stay.                                                                                                                                                                                 |
| Two plans want the same ground                                         | The first real part fitted is simply there. The other plan [shows the clash](planning.md#what-happens-when).                                                                                                                                                     |
| Materials at the site are stolen                                       | They were ordinary goods. The list shows them as missing the next time the builder sees the stock.                                                                                                                                                               |
| The builder wants a finished part gone                                 | That is real work: [take it down](changing-and-repairing.md#take-down). Undo covers plans only.                                                                                                                                                                  |
