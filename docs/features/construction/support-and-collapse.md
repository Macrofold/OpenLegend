# Holding up and falling down

[Overview](README.md) · [Planning](planning.md) · [Parts and materials](parts-and-materials.md) · [Building work](building-work.md) · [Site work](site-work.md) · [Rooms and living](rooms-and-living.md) · [Changing and repairing](changing-and-repairing.md) · [Damage and protection](damage-and-protection.md) · [Homes and settlements](homes-and-settlements.md) · [NPC builders](npc-builders.md) · [What each world decides](world-settings.md) · [Journeys](scenarios.md) · [Tradeoffs](tradeoffs.md)

Ada wants to replace a post in the cottage wall, scarred by an axe. The plan says nothing else will move, because the panels on both sides hold the beam. Ada swaps it before lunch. Then they look at the scarred post on the corner of the porch. This time the plan says the beam and the roof section above it would come down. Ada stands a prop under the beam first.

## Three questions

Every part of a building has to pass three questions. They are asked while someone draws, again when each part is fitted, before anything is taken out, and whenever a part is lost.

| Question                           | What it means                                          | What a "no" sounds like                                        |
| ---------------------------------- | ------------------------------------------------------ | -------------------------------------------------------------- |
| **1. Is it held?**                 | Something firm holds the part where it needs holding.  | "This won't hold. Nothing is under the east end of this beam." |
| **2. Does it reach?**              | The part isn't too long for its material.              | "This won't hold. Timber reaches 5 m, and this gap is 6 m."    |
| **3. Can what is below carry it?** | The parts underneath are meant for this much building. | "This won't hold. A timber floor can't carry a stone wall."    |

A "no" is shown as **Needs something first**, with a fix where there is one. It always sounds different from **Something is in the way**, which is about space and not about holding. [Checks and messages](planning.md#checks-and-messages)

**What each kind of part needs to be held:**

- **Standing parts** (posts, panels, wall sections, piers) need firm ground, a foundation or a part below them that can carry them.
- **Spanning parts** (beams, roof frames, arches, floor sections, roof sections, stairs, decks) need something at both ends or at two opposite edges. One end or edge is enough only when the part sticks out no further than its material allows. That is called an overhang.
- **Hung parts** (doors, shutters, railings, shelves, signs) need the part they are fixed to.

**Touching is not being held.** Parts must be joined. Drawing them together joins them. A beam merely laid against a wall isn't held by it.

**A wall panel holds up the beam above it as well as the posts do.** Plain panels, door panels and window panels all count, and so does any other panel that reaches the beam. A half-height panel, an empty gap and a hanging of cloth or hide hold up nothing. A panel holds its beam from end to end, so whatever rests on either end of that beam is held too.

**So in a closed wall of posts and panels, losing any one part never brings down another, except a door or shutter that hangs in it.** A solid wall is different, because each section stands on the one below it. If a lower section goes, the sections directly above it come down and the rest of the wall stands. Above a door or window in a solid wall, the [section over the gap](parts-and-materials.md#solid-walls-heights-and-openings) does the holding. Over a gateway, a beam or an arch does.

**It doesn't matter how many parts lie between a part and the ground.** A roof on the third story is not weaker for being high. Each part is judged by what holds that part.

## What each material can do

Each material states three things: how far it reaches between two supports, how far it can stick out past the last one, and what it can carry. The numbers below are the bundled world's, kept in [its support table](../../worlds/base/construction.md#support). Another world has its own.

| Bundled world                                        | Reaches between supports | Sticks out at most | Carries                                                                         |
| ---------------------------------------------------- | -----------------------: | -----------------: | ------------------------------------------------------------------------------- |
| Light poles                                          |                    2.5 m |              0.5 m | A light roof: pole frames, wattle gable panels, and cloth, hide, reed or thatch |
| Timber                                               |                      5 m |              1.0 m | Two more stories and a roof                                                     |
| Roof coverings of any kind, and floor or deck boards |                    2.0 m |              0.3 m | Coverings: nothing. Boards: people and goods                                    |
| Log wall                                             |         Stands by itself |              1.0 m | Two more stories and a roof                                                     |
| Turf wall                                            |         Stands by itself |               None | A roof                                                                          |
| Cob wall                                             |         Stands by itself |               None | One more story and a roof                                                       |
| Stone or brick, laid flat over an opening            |                    1.5 m |              0.3 m | The wall above it                                                               |
| Stone or brick arch                                  |                      6 m |               None | Stone above it, or a road                                                       |
| Stone or brick wall                                  |         Stands by itself |              0.3 m | Five more stories and a roof                                                    |

- **Reach is measured level.** A sloping roof section or frame counts the distance on the ground below it.
- **Count stories upward from each upright.** A timber post on the ground story carries two more stories and a roof, so an all-timber house has at most three stories. On top of one story of stone, timber can still rise three stories: the stone carries those three, and the lowest timber posts carry the two above them.
- **Heavy walls stand only on heavy things.** In the bundled world turf, cob, stone and brick walls are heavy. They stand on the ground, a foundation, another heavy wall or an arch. They never stand on a timber floor or beam.
- **Heavy roofs need a strong frame.** In the bundled world tile, slate and turf roofs need timber or stone below them, never poles.
- **A damaged part still carries everything it did.** Damaged and Nearly broken parts hold as well as new ones, though a Nearly broken one [lets rain, light and sound through](changing-and-repairing.md#condition). Only a Broken part stops holding.

### Case 1: Stone upstairs on a timber floor

_Decided by question 3._ Mara has a timber cottage with an upper floor and draws a stone room on it. The new walls are marked "This won't hold. A timber floor can't carry a stone wall." The plan offers timber or planks for the same room, or stone walls on the ground story directly beneath. **Nothing falls**, because nothing was built. If the walls below are already stone, stone above them is ready to build.

## Wide rooms

A room can be as long as anyone likes. Its width is limited by how far the beams, roof frames or floor above can reach. What counts is the direction they run: a room 6 m by 4 m is fine in timber if its beams cross the 4 m.

**The plan never puts a post in the middle of a room by itself.** A post there changes how the room is used, so it is the builder's choice.

### Case 2: A room 6 m wide with timber beams

_Decided by question 2._ Ada draws a hall 8 m long and 6 m wide with a timber roof. The roof frames would have to cross 6 m, and timber reaches 5 m. The plan says so and offers four ways out:

| Choice          | What Ada gets                                                                                                                                                                     |
| --------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A row of posts  | The 8 m walls have five bays, so there are four roof frames between the two end walls. One post under each makes a row of four down the middle, and each frame crosses 3 m twice. |
| A wall          | The same line as a wall, making two rooms 3 m wide                                                                                                                                |
| A narrower room | 5 m wide, with no posts                                                                                                                                                           |
| Stone arches    | An arch reaches 6 m. It needs stone or brick on both sides to stand on and someone who [knows how](parts-and-materials.md#knowing-how).                                           |

**Nothing falls.** Until Ada picks one, the four frames can't be fitted. The walls can.

### Case 3: A balcony

_Decided by question 2._ Tavin draws a timber balcony 3 m long and 1.4 m deep. Timber sticks out at most 1.0 m. The plan offers a balcony 1.0 m deep with nothing under it, or posts under the outer edge. Tavin keeps the 1.4 m and gets three posts, with two beams of 1.5 m between them and two floor sections behind the beams.

Later someone breaks one corner post, which takes 3 minutes in the bundled world. Now question 1 decides:

1. **The outer beam at that end** has lost one end. It creaks, sags and falls after 5 seconds.
2. **The floor section behind that beam** has only its house edge left, and 1.4 m is too far to stick out. It creaks when the beam has gone and falls 5 seconds later. The railing fixed to it goes down in the same moment.

The other beam, the other floor section, its railing and the house all stay. Anyone below or on the balcony has seen the beam dip and heard it. They can step back through the door, walk out from under it, or stand a prop where the post was. What happens to someone still on a floor when it goes is [not settled](#people-under-a-collapse), and balconies wait for that rule.

## When support is lost

**Only parts that are no longer held give way.** The rest of the building stands. This is what people see:

1. **The part creaks and sags at once.** Anyone near can see and hear it. In the bundled world it stays up for 5 seconds.
2. **It can still be saved.** If a prop or a new support is in place before the time runs out, it stops and stays. A prop counts when it is fitted, not when someone starts fitting it.
3. **Otherwise it falls.** Anything hung on it goes down in the same moment.
4. **If other parts were resting on it, they now start their own warning.** Each stage gets the full time.

- **One cause has one result.** Two people who knock out two posts at the same moment cause one collapse, not two.
- **It happens whether or not anyone is there.** Leaving and coming back doesn't undo it. If the world stops in the middle of a warning, the remaining seconds pass when it runs again.
- **Falling parts knock nothing down.** In the bundled world light parts beneath them, such as thatch or cloth, become Damaged and nothing more. A neighbor's house is touched only if something really lands on it.
- **What is left.** In the bundled world three quarters of the materials lie where the part fell. Four fallen thatch sections leave enough reed for three new ones. Goods that were on or in a fallen part land beside it, unharmed, and still belong to whoever they belonged to.
- **It can be put back.** Fallen parts leave their outline for [Rebuild as it was](changing-and-repairing.md#rebuild-as-it-was), once a caretaker has seen the damage or been told of it.

### Case 4: A post goes from a closed wall

_Decided by question 1._ A thief breaks an inner post in the plain back wall of the [example cottage](parts-and-materials.md#the-example-cottage). Two beams and a roof frame met on it. The panels on both sides still hold both beams, and the beams' ends hold the frame.

**Nothing falls and nothing creaks.** The wall has a slit where the post was. Ada can fit a new post whenever they like.

### Case 5: The same wall loses more

_Decided by question 1._ The thief goes on and breaks the panels on both sides of the missing post. After the first panel everything still stands, because the other panel holds the joint. When the second one goes, two short beams meet in mid-air. Two short beams don't make one long one.

| After the second panel | What happens                                                                                    |
| ---------------------: | ----------------------------------------------------------------------------------------------- |
|              0 seconds | Both beams creak and sag. The thief, and anyone awake inside, sees it and hears it.             |
|              5 seconds | Both beams fall. The roof frame that rested where they met starts to sag.                       |
|             10 seconds | The roof frame falls. The four thatch sections that met on it, two on each slope, start to sag. |
|             15 seconds | The four thatch sections fall.                                                                  |

Three parts were broken by hand and seven fell. **The other 44 of the cottage's 54 parts still stand**, among them three roof frames and the two roof sections at the far end. Someone inside has 5 seconds before the first beam falls and 15 before the thatch does. They can walk out by the door or prop the beams where they met. One prop there in the first 5 seconds saves all seven parts.

### Case 6: An open porch loses its only post

_Decided by question 1._ Ada's porch fills the corner between the house and Ada's woodshed. One timber beam, 2 m long, runs from the shed wall to a single post. One thatch section runs from the house to that beam. The post is broken.

1. **The beam** has one end in the air. It creaks, sags and falls after 5 seconds.
2. **The thatch section** then has only its house edge held. It creaks and falls 5 seconds later.

The house and shed lose nothing. Someone on the bench beneath hears the crack, sees the end of the beam dip and can walk out into the yard.

### Case 7: A prop under the sagging beam

_Decided by question 1._ Same porch, but Ada is beside it with a pole in hand when the post goes. Fitting a prop takes 3 seconds in the bundled world.

- **Ada starts after 1 second.** The prop is in place at 4 seconds. The beam is held at both ends again and the creaking stops. **Nothing falls**, and the thatch never starts to sag. The prop stays until Ada fits a new post.
- **Ada starts after 3 seconds.** The beam falls at 5 seconds, before the prop is ready. Ada keeps the pole. The thatch section now begins its own 5 seconds, which is enough time to prop its outer edge and save it.

**A prop always helps.** It holds every part whose missing end or edge it stands under, whatever that part is made of. It needs firm ground or a floor to stand on. It is meant for now, not for good: the plan won't rest anything _new_ on a propped part until a real support is fitted. Anyone may prop something that is sagging, even on [a building someone else looks after](damage-and-protection.md#building-used-to-harm-others). A person can't hold a part up with their hands.

### Case 8: A roof loses one of its roof frames

_Decided by question 1._ The cottage has four roof frames with three roof sections between them on each slope. Each section rests on a frame at both sides.

- **An inner frame goes.** The two sections on each slope that met on it lose an edge. All **four** creak together and fall after 5 seconds. Nothing rested on them, so it ends there. The other three frames, the last two sections and all the walls stand. Rain now falls into two of the three bays. Two people with a prop each can save all four sections, because one prop on each slope stands under both edges that met there. One person alone has time for one prop, and saves the two sections on that slope.
- **An end frame goes.** **Nothing falls.** The three gable panels under it hold the edge of the roof, just as a wall panel holds a beam.

### Case 9: A stone arch bridge loses one end

_Decided by question 1._ A bridge crosses a stream on one stone arch 5 m long, standing on a stone pier at each bank. Three deck sections lie on the arch, with three low wall sections along each side. Nobody can [dig the bank away](site-work.md#digging-near-buildings) while the pier stands on it. Someone breaks the far pier with a pick, which takes 8 minutes in the bundled world.

1. **The arch** has one end in the air, and stone arches can't stick out at all. It grinds, sags and falls after 5 seconds.
2. **The three deck sections and the six low wall sections** rested on the arch. They sag together and fall 5 seconds later.

The near pier still stands. A bridge with two arches and a pier in the middle would lose both arches if the middle pier went, and one if an end pier went. Someone on the bridge has 10 seconds before the deck goes, enough to walk to either bank. Someone in the stream sees and hears the arch give way 5 seconds before it falls. The stones lie in the stream until someone clears or reuses them.

### Case 10: A hole at the foot of a stone wall

_Decided by question 1._ The wall is three sections long and two rows high. Someone breaks the middle section of the bottom row, which takes 5 minutes in the bundled world. **One part falls:** the section that stood on it, after 5 seconds of grinding and sagging. The four sections on either side stand on the ground or on one another, so they stay. The gap is now one section wide and the full height of the wall. A prop under the upper section within those 5 seconds would have left only the hole at the bottom.

## People under a collapse

**A heavy part that falls can hurt someone badly. It never kills a person and never traps anyone.** The project owner decided this on December 25, 2026, for everything that falls: trees, rocks and buildings. The general rule belongs to the destructible-environment design, which is being written alongside this one (`docs/features/destructible-environment/how-things-break.md`, not part of this branch yet). Here is what it means for buildings.

- **The warning comes first, always.** In the bundled world that is 5 seconds, long enough to walk out of an ordinary room.
- **Heavy parts can hurt.** That means anything of timber, turf, cob, stone, brick or tile. **Light parts hurt nobody:** cloth, hide, thatch, wattle and poles simply drop.
- **Only what is underneath is hit.** The part hurts someone standing or lying where it lands, by the [ordinary injury rules](../physical-combat/injuries.md). One falling part hurts each person once.
- **It never kills a person or knocks them out.** However many parts fall, a person keeps at least a little health. Someone who is already down isn't harmed further. Animals can be killed.
- **Nobody is buried or pinned.** The parts come to rest around people.
- Rubble never shuts anyone in for good. Anyone can climb over it or clear it, with or without permission.
- A person who has left the world isn't touched by anything that falls.
- **The creak wakes people sleeping in that building.** Today no sound wakes a sleeper, so this waits for [CON-N18](README.md#needs-design). Until that change is made, a falling part doesn't hurt someone who is asleep, because they had no chance to leave.
- **Whoever caused the fall caused the injury.** It is remembered and talked about like a blow.

How much each kind of part hurts isn't set yet ([CON-N19](README.md#needs-design)). Falling parts hurt nobody until it is. That has to be settled before stage 2, which brings turf and stone.

_Example._ Someone cuts through the post under the middle of Tavin's turf roof while Tavin eats below. The roof frame creaks and dust comes down. Tavin has 5 seconds, sees "The roof above you is giving way" and is out of the door in 2. If Tavin stays, the frame and the turf land. Tavin is badly hurt, still conscious, and can climb out over the rubble. If the roof had been thatch on poles, Tavin would only have been covered in reed.

**What someone can do in the warning time:** walk out from under it, call to others, wake a sleeper within reach, or fit one prop if they already have a pole at hand. Someone under it sees a plain message, such as "The roof above you is giving way."

**Why falls hurt but don't kill.** A stone roof that lands on people harmlessly would make building in stone feel weightless. A roof that could kill would make every post a weapon.

**People standing on something that breaks.** On a floor or deck no more than 1.5 m above the ground, in the bundled world, a person comes down with it and stands on the ground unhurt. Anything higher has no rule yet: [CON-N19](README.md#needs-design). Upper floors, balconies, scaffolding and bridges that people can walk on wait until it has one. What is settled is that nobody can _take down_ a floor under someone. That step [waits, then stops](building-work.md#people-and-things-in-the-way).

**Why a collapse makes a poor weapon.** Posts, beams and piers are thick and slow to break. The fall is announced, and it can't kill. The cause is a fact of the event like any other, and [people who saw it](damage-and-protection.md#evidence) can say who did it.

## Taking away support on purpose

When a caretaker picks a part to take down, the plan first shows what would come down with it. If nothing would, the work simply starts. If something would, there are three choices:

| Choice                    | What happens                                                                                                                                        |
| ------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Take those down first** | The parts above are added to the work, in a safe order, before the chosen part. Everything comes back [whole](changing-and-repairing.md#take-down). |
| **Add a prop**            | A prop goes in the plan first. Then the chosen part can go, and what it held stays up.                                                              |
| **Let it fall**           | The plan names every part that will fall and asks once. The chosen part comes back whole. The others fall by the ordinary rules and leave salvage.  |

_Example._ Ada's 6 m wide hall has a row of four posts down the middle. Ada picks one to make room for a long table. The plan answers: "The roof frame above would then have to reach 6 m, and timber reaches 5 m. The frame and the four roof sections on it would come down." Ada can take those five parts down first, stand a prop, let them fall, or leave the post alone.

- **If anyone is standing on a part that would fall,** the step waits, then stops. If the builder can't see who or what is there, the message is only "Something's in the way."
- People underneath get the ordinary warning.
- **Someone who isn't a caretaker** and hasn't been allowed to take parts down has no such choices. They can only [break](damage-and-protection.md#breaking-a-part) the part, and whatever it held then creaks and falls by the ordinary rules.
- **Swapping** a part that holds something up follows the same choices, with the prop suggested first. [Swap](changing-and-repairing.md#swap)

## What is left out

These are left out on purpose, so that a plan's answer can be understood at a glance and never changes behind someone's back:

- **Exact weights.** Nobody adds up kilograms. A floor carries any number of people, chests and beds.
- **Wind, storms, shaking and blows from people walking or dancing.**
- **Nails, pegs and the quality of a joint.**
- **Slow weakening.** Nothing leans, rots, tires or settles. A part holds fully until it is Broken.
- **Braces.** A slanted brace is welcome as decoration. It adds no strength.
- **Sideways push.** Arches and roofs don't push walls apart.

**A part fitted when the plan said it would hold never falls later without a new cause.** A new cause is something that really changed, such as a part that was broken, burned or taken away. Real engineers will notice the difference. The words on screen are therefore only "held", "reaches" and "can carry", never "safe load" or "strength".

A world can use other numbers, change what counts as firm, or switch the three questions off. On an orbital station, "held" means fixed to the hull. [What each world chooses](world-settings.md#what-each-world-chooses)

## What happens when

| Situation                                                  | What happens                                                                                                                                                                                                                     |
| ---------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Someone tries to dig under a standing wall                 | Refused: "The wall stands on this ground." In the bundled world this covers 1 m around its foot. [Digging near buildings](site-work.md#digging-near-buildings)                                                                   |
| Two buildings share a wall and one side wants it gone      | Both sides' caretakers must agree. If it holds up the other side's roof or floor, that must be propped or given its own support first. [Neighbors](homes-and-settlements.md#neighbors)                                           |
| A beam rests at one end on a neighbor's wall               | Allowed only if a caretaker of that wall agreed. If the wall is broken, the beam loses that end, creaks and falls like any other. The neighbor can't take the wall down without agreement or a prop.                             |
| Someone wants to remove the bank under one end of a bridge | It can't be dug while the bridge stands on it. The bridge fails only if a pier, footing or arch is broken or taken down. What flowing water does to a bank is [CON-N04](README.md#needs-design), and until then it does nothing. |
| Someone is on scaffolding when its support goes            | It sags and warns like any part. What happens to the person is [CON-N19](README.md#needs-design), and scaffolding waits for that rule.                                                                                           |
| A support disappears while a part is being fitted to it    | The step stops. The part isn't fitted and the material stays with the builder. The plan shows what is needed now.                                                                                                                |
| A tile roof is drawn over light poles                      | "This won't hold. Poles can't carry tiles." The plan offers timber below, or a lighter roof.                                                                                                                                     |
| An upper wall stands back from the wall below it           | It needs a beam directly under it, held at both ends within its reach. If the wall is heavy, a beam won't do; it needs a heavy wall or arch beneath.                                                                             |
| Someone wants to use a tree as a post                      | Allowed for light covers and small platforms. If the tree is felled, whatever it held creaks and falls by the ordinary rules.                                                                                                    |
| Someone wants to use a boat, cart or animal as a support   | Not allowed. They move.                                                                                                                                                                                                          |
| The plan said yes, but the world has changed since         | The world's answer wins. The part isn't fitted, no material is used, and the message says what changed, as far as this character may know it.                                                                                    |
| A prop is taken away again                                 | If nothing else holds the part by then, it creaks and falls like any part that lost its support.                                                                                                                                 |
| Someone fits a real post beside the prop                   | The part is held by the post. The prop can come out and goes back to site stock.                                                                                                                                                 |
| Someone tries to build on a floor held up by a prop        | "Needs something first" until a real support is fitted.                                                                                                                                                                          |
| A support burns through                                    | It counts as lost, and the ordinary rules apply. When parts burn belongs to [CON-N01](README.md#needs-design).                                                                                                                   |
| A collapse happens while everyone is away                  | It happens just the same. Caretakers get no message from far away. They find it when they return or hear of it from someone.                                                                                                     |
| Someone was away from the world, on a floor that fell      | They aren't touched. They come back where they were, or at the nearest free spot if that place is gone.                                                                                                                          |
| Rubble lies across the only door                           | Anyone inside can climb over it or clear it.                                                                                                                                                                                     |
| A falling beam lands on a neighbor's thatch                | That thatch becomes Damaged. Nothing else of theirs is touched. It is the doing of whoever caused the fall.                                                                                                                      |
| A door's panel breaks                                      | The door goes down with its panel and lies beside it.                                                                                                                                                                            |
| The world's rules on reach or strength change              | Buildings that stand keep standing. New parts and later changes follow the new rules.                                                                                                                                            |
| An NPC takes on work that would bring something down       | They see the same three answers a player does, and prop it, choose another way or say why they won't. [Staying safe](npc-builders.md#staying-safe-and-unstuck)                                                                   |
