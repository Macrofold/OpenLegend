# Journeys and acceptance

[Construction](README.md) · [Planning](planning.md) · [Parts and materials](parts-and-materials.md) · [Building work](building-work.md) · [Holding up and falling down](support-and-collapse.md) · [Site work](site-work.md) · [Rooms and living](rooms-and-living.md) · [Changing and repairing](changing-and-repairing.md) · [Damage and protection](damage-and-protection.md) · [Homes and settlements](homes-and-settlements.md) · [NPC builders](npc-builders.md) · [World settings](world-settings.md) · [Tradeoffs](tradeoffs.md)

Ada comes back after three days away. Four wall panels lie in the grass, two holes in the thatch show the sky, and the chest is empty. Ada walks round the house, asks what changed and gathers up the pieces. In the morning, with some fresh rods and reed, Ada chooses **Rebuild as it was**. Less than half a minute of fitting makes the house whole again. The lantern that was in the chest is still gone.

That one evening involves support, rain, breaking, evidence, rebuilding and property. Each has its own chapter. This page checks that they work together. The first half follows thirty-one situations from start to finish. The second half lists what a person should be able to see in play before a stage counts as done.

## Journeys

**How to read them.** Each journey names its [stage](README.md#scope-and-stages) and the people in it, tells what happens, and ends with what must be true. If the design or the game can't produce that ending, one of them is wrong.

- Every size, time and amount is the [bundled world's](../../worlds/base/construction.md) starting value, to be tested by playing. Times are real time at normal speed, where one real second is one minute on the world's clock. [CON-J30](#con-j30--a-cabin-on-an-orbital-station) uses another world.
- "Fitting time" is only the seconds spent fitting parts. Carrying, walking and choosing come on top.
- What NPCs and players choose here is one possible outcome. The rules around their choices are what the journey tests.
- Rules that wait for the project owner are marked with their ID and applied as they stand today.
- The light camp's own [journeys SH-J01 to SH-J23](../../projects/editable-shelters-feature-spec.md#10-concrete-journeys-and-failure-cases) still describe the light camp until this design replaces it. A journey here that builds on one of them says so.

### Stage 1: a house you draw

#### CON-J01 — A first lean-to before the rain

_Mara, alone, with a cutting tool. Extends SH-J01 to SH-J03._

1. It is noon in the world, and it rains every afternoon. Mara has poles, rods, reed and earth in a heap and has never built anything. Everyone knows how to use [these materials](../../worlds/base/construction.md#what-people-start-knowing).
2. Mara draws a back wall 3 m long and 1.2 m high, an open front 2 m away and 2.2 m high, and chooses a lean-to roof. The plan shows 14 parts: 3 back posts, 2 beams and 2 wattle panels; 3 front posts and 2 beams; 2 thatch sections.
3. Mara presses **Keep building**. The two back bays go up, then the two open front bays, then the first thatch section. That is 24 seconds of fitting.
4. Rain starts. The ground under the first section stays dry. The other half gets wet.
5. The second section takes 4 seconds. Mara sleeps under it.
6. Next morning Mara takes it all down. Fourteen parts are too many to [pack into one bundle](changing-and-repairing.md#moving-a-building), which holds at most 12, so they come off step by step.

**True at the end:** the whole shelter took 6 steps and 28 seconds of fitting. A section kept rain off from the moment it was fitted, before the roof was finished. All 14 parts came back, whole, with the thatch still wet. Mara never had to learn a method, find a helper or pass a test for what counts as a shelter.

#### CON-J02 — The example cottage, alone

_Ada, alone, with an axe. Ada has already learned timber framing and planks. Extends SH-J16._

1. Ada draws the [example cottage](parts-and-materials.md#the-example-cottage), 5 x 4 m. Each 5 m wall shows three bays of 1.67 m and each 4 m wall three of 1.33 m. The plan notes "No way in yet" until Ada adds a door. No roof appears until Ada picks the gable.
2. The list says 8 hand loads. Ada carries 7 of them and forgets the last load of thatch.
3. **Keep building** raises 12 wall bays, 4 roof frames and 4 thatch sections, hangs the door and the shutter, then stops and says what is missing: one more load of thatch.
4. It rains. Two patches of floor, each about 1.7 x 2 m, get wet. The rest is dry.
5. Ada fetches the last load, fits the last two sections, carries in a bed and shuts the door.

**True at the end:** 54 separate parts stand, fitted in 24 steps and 111 seconds. Ada can go in, shut the door, sleep, and leave without a key. A bar for the inside is one more small part, if Ada wants it. The pause cost nothing but the trip. The target is about 5 minutes with everything on site and about 30 from bare ground. A newcomer who hasn't learned timber can build the same rooms [in light poles](parts-and-materials.md#knowing-how).

#### CON-J03 — From 5 m to 6 m with the walls already up

_Mara, alone, halfway through the same cottage._

1. All 12 wall bays stand: 12 of the 24 steps. Mara decides the house is too short and pulls the plain end wall out by 1 m.
2. Nothing real moves. The plan [keeps built posts where they are](planning.md#walls-and-rooms). Each long wall keeps its three bays of 1.67 m and gains one of 1.0 m. The three bays of the end wall are to be taken down and fitted again 1 m farther out.
3. The plan shows the price before Mara agrees: 3 bays down, 3 bays up again, 2 new bays. That is 8 steps and 40 seconds. New material: 2 posts, 2 beams and 2 panels.
4. Beside it, the plan offers **Space evenly**: four bays of 1.5 m in each long wall. That means taking down 9 bays and fitting 11, which is 20 steps and 100 seconds. Six beams and six panels are cut from 1.67 m to 1.5 m, and each leaves a 0.17 m offcut.
5. Mara doesn't mind one narrow bay and takes the first offer. The roof isn't built yet, so it simply redraws itself: 5 frames and 8 sections instead of 4 and 6.
6. After two steps Mara presses Undo. The plan goes back to 5 m, and the two bays already taken down lie there as real parts. Mara presses Redo and carries on.

**True at the end:** the house is 6 x 4 m with 63 parts. From the change onward it took 23 steps and 104 seconds of fitting, with the roof, door and shutter included. Mara saw both prices before choosing. No finished part stretched, moved by itself or vanished.

#### CON-J04 — A porch loses a post

_Mara, and later a stranger with an axe. Extends SH-J06._

1. Mara's cottage has a porch of light poles along one 5 m wall, 2 m deep. Four posts stand 1.67 m apart, with three beams between them. Three thatch sections run from the house to the beams.
2. Mara wants the second post gone, to get a cart in. The plan answers that two beams and two thatch sections would come down, and offers [three choices](support-and-collapse.md#taking-away-support-on-purpose): take those down first, add a prop, or let it fall.
3. Mara tries a single beam across both bays. "This won't hold. Light poles reach 2.5 m, and this gap is 3.3 m." In timber it would hold. Mara has no timber and leaves the porch alone.
4. That night a stranger cuts through the same post in 45 seconds. Both beams creak and sag at once.

| If Mara is close, with a pole in hand                                                              | If nobody does anything                                                                                                        |
| -------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| Mara fits a prop where the post stood. It takes 3 seconds, so there are 2 to spare. Nothing falls. | After 5 seconds both beams fall. The two thatch sections that rested on them start their own warning and fall 5 seconds later. |

**True at the end:** without the prop, one part was broken and four fell. The third section, its beam, the other three posts and the whole house still stand. Three quarters of the materials lie on the ground. Anyone who was underneath is unhurt and free to walk away, because poles and thatch are [too light to hurt](support-and-collapse.md#people-under-a-collapse). If the stranger had cut one panel out of the closed cottage wall instead, nothing else would have come down.

#### CON-J05 — Finding and mending a leak

_Mara, alone. Extends SH-J03 to SH-J05._

1. Someone climbed on the woodpile in the night and hacked at the thatch. One section took 20 of the 45 seconds it can stand. The one beside it took 36.
2. In the afternoon rain comes in over the bed, and only there.
3. Mara asks **What's this place like?** and reads, "Rain comes in over the bed: the middle roof section on the north side is nearly broken." Choosing the line marks the section.
4. Mara presses **Repair all here** with one bundle of reed. The leaking section needs a quarter of a new section's materials and is mended first because it is nearest. The other needs an eighth. Each takes 4 seconds.

**True at the end:** the section with more than half its strength left was Damaged and never leaked. The one with a fifth left was Nearly broken and did. Both are Intact again, and neither ever left the roof. The bedding is still wet and dries in its own time.

#### CON-J06 — A hall too wide for its timber

_Bram, planning a dance hall. The arches belong to stage 4._

1. Bram draws a hall 12 x 6 m, 24 bays, with a timber gable. The walls are ready to build. The roof isn't: "This won't hold. Timber reaches 5 m, and this gap is 6 m."
2. The plan offers [four ways out](support-and-collapse.md#wide-rooms) and adds nothing by itself.

| Way out         | What it means for this hall                                                                                    |
| --------------- | -------------------------------------------------------------------------------------------------------------- |
| A row of posts  | Each 12 m wall has eight bays, so seven roof frames cross the hall between its ends. One post goes under each. |
| A wall          | Two halls, each 3 m wide                                                                                       |
| A narrower room | 12 x 5 m, 22 bays, no posts                                                                                    |
| Stone arches    | 6 m is within an arch's reach. The two long walls must then be stone: 32 loads instead of 6 in wattle.         |

3. Seven posts would stand in the middle of the dancing. Bram takes the narrower hall.

**True at the end:** the plan never put a post in the room, changed a material or narrowed the hall without being told. Bram could build the walls while still deciding about the roof. The message named the material, its reach and the gap, and never said that something was in the way.

#### CON-J07 — A material nobody has tested

_Ada, who has invented stiff boards made from boiled bark._

1. Ada knows how big the boards are, that they are light, and how they are cut and broken. Nobody has left one in the rain or put weight on one.
2. As a roof section, the board shows **Needs something first**, because "Keeps rain off" reads "not known". As a floor beam it stops at "Reach: not known".
3. As a wall panel between two standing posts it can be used, with "Burns: not known" in view. The posts hold the beam, so the panel doesn't have to.
4. Ada leaves boards out through three rainy afternoons and learns that they shed water. They can now be used as roof sections. How a test counts as an answer belongs to [CON-N02](README.md#needs-design).

**True at the end:** no missing fact was filled in with a hopeful guess, and no message claimed the board was bad either. Nobody had to add its name to a list before it could be used. If the boards had later turned out to leak, the parts already standing would have stayed up.

#### CON-J08 — The connection drops during a step

_Mara, with eight of twelve wall bays built. Extends SH-J14, SH-J15 and SH-J21._

1. Mara is fitting the ninth bay, which takes 5 seconds.

| The connection fails                       | What Mara finds on returning                                                                                                               |
| ------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------ |
| After 3 seconds                            | Eight bays stand. The post, beam and panel for the ninth are still in Mara's hands.                                                        |
| At the very end, before the answer arrives | Mara first sees "Outcome not confirmed". Then either nine bays stand and the materials are used, or eight stand and Mara still holds them. |

2. In both cases Mara's character stays open to harm for the [ordinary five seconds](../../worlds/base/lifecycle-and-protection.md#human-logout-and-return) and is then safe like anyone who is away.
3. The world restarts that night. In the morning Mara returns and looks at the house. Nothing starts by itself.

**True at the end:** the ninth bay exists once or not at all, and its materials were spent once or not at all. The first eight bays, their condition and the plan are exactly as they were. Pressing Build again on a finished bay does nothing.

#### CON-J09 — The same cottage without a mouse

_Two players: one with only a keyboard, one with only a controller._

1. Each draws the example cottage: a 5 x 4 m room, a door, a window, a shutter and a gable roof. Lengths can be typed or nudged in small steps.
2. Each widens the house to 5.5 m and undoes it. Each tries a door in a 0.7 m wall and says why it doesn't fit.
3. Each builds the house, takes one panel down, fits it again and swaps another.
4. The keyboard player does all of it from the [list of rooms, walls and parts](planning.md#controls-and-access) with a screen reader and never looks at the outline.

**True at the end:** both have the same 54 parts as someone with a mouse, and heard or read the same reasons. No action needed a button held down, a drag, a color or a pointer. How a controller draws small things precisely is still open ([CON-N07](README.md#needs-design)), so this journey can't pass for controllers until that is designed.

### Stage 2: any ground, and a warm home

#### CON-J10 — A house on a slope

_Tavin, alone. The slope is soil._

1. Tavin draws the cottage where the ground falls 1 m across its 4 m width. The plan offers [three ways](site-work.md#building-on-a-slope): level the ground, run the low posts 1 m farther down, or raise the low side on a stone base. It says that leveling is the least work here, and Tavin may pick any of them.
2. Leveling at the middle height cuts 0.5 m on the high side and fills 0.5 m on the low side. The plan says: 10 patches dug, 10 placed, 40 seconds, nothing left over.
3. Tavin digs the first 0.25 m without a tool and then reads, "You need a digging tool to go deeper." Tavin borrows a spade.
4. Half done, Tavin goes to supper. The finished patches stay as they are.
5. Before building, Tavin tries the same plan with cob walls. Now the low side shows **Needs something first**: a heavy wall on raised soil needs footings down to the natural ground, up to 0.5 m deep. Tavin keeps timber and wattle, which raised soil carries at once.

**True at the end:** the soil cut equals the soil filled. A bank half a meter high remains on each long side, low enough to stand by itself. The ground outside the drawn area hasn't changed. The house stands level on it, and Tavin knew the cost of all three ways before lifting a spade.

#### CON-J11 — One wall goes from wattle to stone

_Mara, who has learned stone walling and has a hammer. Mara lives in the house throughout._

1. The north wall is 5 m long, three bays. Mara wants it to be quieter and harder to force. The plan lists 6 stone sections, 6 loads, and 3 wattle panels to come back.
2. For each bay, the first step lifts out the panel and sets the lower section. The second sets the upper. That is 6 steps and 36 seconds in all, plus the hauling.
3. Mara does one bay an evening. Between the two steps the upper half of that bay is open, so light and sound come in. The posts hold the beam, so nothing needs a prop and the bed stays where it is.
4. On the second evening the stone runs out after one section. The bay stays half stone and half gap until Mara brings more.

**True at the end:** the beams, posts and roof never moved. Three whole panels lean against the woodpile, and their daub lies beside them as earth. Forcing a way through that wall now takes 5 minutes instead of 45 seconds. The thatch above it and the other three walls are as easy to force as before, and **What's this place like?** doesn't call the house safe.

### Stage 3: together

#### CON-J12 — Building with a friend

_Mara and Tavin, two players. Extends SH-J19._

1. Mara shows Tavin the cottage plan at the site and gives Tavin **Help build**. Mara marks the door and the shutter **Leave for now** and a spot by the path for dropping off materials.
2. They start on opposite sides of the house. When Tavin points at the bay next to the one Mara is fitting, Tavin's character waits until Mara's step ends, because the two bays share a post.
3. Tavin points at the shutter and hangs it. Mara was saving that. Tavin takes it back two minutes later, which anyone may do with their own work for 10 minutes, and nothing is lost.
4. Tavin has to go, and walks off with a load of thatch still on one shoulder. Mara's list shows it as missing. Mara sends word, and Tavin brings it back.
5. Mara hangs the shutter and the door.

**True at the end:** Mara fitted 13 steps and Tavin 11. If neither ever waited, that was 59 seconds of fitting instead of 111. No pole was counted twice. Mara is the caretaker and Tavin isn't. Tavin has a reason to expect thanks, and Mara and Tavin both know which parts Tavin fitted. The game never called the missing thatch a theft.

#### CON-J13 — An NPC refuses, then helps with part

_Mara, and Nell, an NPC who thatches. The [NPC page](npc-builders.md#what-they-may-answer) has other answers._

1. Mara shows Nell the plan and asks for help with the whole house. Nell says, "No. I've hay to get in, and I don't do walls."
2. Mara builds the walls and frames alone. Three days later Mara asks again, this time only for the roof, and offers a sack of barley. Something has changed, so Nell thinks again: "The thatch, then. Half the barley now, half when it's on."
3. Mara hands over half a sack and leaves for the market. Nell fits four sections from the two loads lying there. The reed runs out.
4. Nell doesn't stand waiting. Nell goes back to the hay, and tells Mara when they next meet: "Four on. There's no more reed. I'll do the last two when you've cut some."
5. Mara cuts one more load. Nell fits the last two sections, and Mara pays the rest.

**True at the end:** Nell fitted 6 roof sections, 24 seconds of work, and nothing else, not even the door that was lying ready. Refusing cost Nell nothing. Nell took no material from anyone's standing building. Nell has no rights beyond Help build, and that ends when Mara takes it back. If Nell had said no the second time as well, that would also have been a correct ending.

#### CON-J14 — A family makes room for a grandmother

_Hanne, Joss and Berit, all NPCs; Tavin, a player who passes by; and Mara, a player who hasn't heard. This is the outsiders' side of [a story on the NPC page](npc-builders.md#a-family-builds-and-no-player-is-involved)._

1. Hanne's mother Berit is moving in. The family decides by itself to lengthen its 5 x 4 m cottage to 8 x 4 m. No player is asked or told.
2. On the first day they cut and stack reed and raise the walls. For one night the new room has no roof. On the second day the roof goes on.
3. Tavin passes on the first evening and sees walls without a roof. Tavin could offer to help, and walks on.
4. Mara still remembers a 5 m house. A week later Mara visits.

**True at the end:** a doorway was opened in the old end wall before the last outside bay closed. The work was 15 steps and 67 seconds of fitting, spread over two days by cutting, carrying, cooking and sleep. The reed stack shrank by the two loads that four roof sections take. The family built it at the same speed whether or not Tavin was there. Berit has a bed by the hearth. It is still the same home with the same caretakers. Mara learned of the change by seeing it, and nobody was sent a message.

#### CON-J15 — A break-in with neighbors, while the owner is offline

_Mara, who has left the world; Corin, with an axe; Tavin and Nell, neighbors. The damage page tells [a break-in through the wall](damage-and-protection.md#when-the-owner-is-away) with someone at home. This one is at the door of an empty house, so no character gets up to defend it. It relies on [CON-N18](README.md#needs-design)._

1. Mara locked the plank door from outside and left the world from the inn. Nobody else lives in the house. Tavin sleeps 30 m away, Nell 50 m.
2. At night Corin starts on the door. It takes 60 seconds. The first blow marks it as Damaged and wakes Tavin and Nell.
3. Nell bars the door at home and keeps quiet. After 20 seconds Tavin opens a shutter and shouts. After 40 seconds Tavin is in the lane with a lantern. Corin runs.
4. The door has a third of its strength left. It is Damaged, still locked, and still keeps out rain, light and sight.
5. Mara returns the next evening. No message is waiting. Mara sees the marks and asks **What changed here?** The answer gives the door, the axe, the outside and "some time last night". It doesn't give a name.
6. Tavin says it was Corin. Nell says nothing until asked, and then only that someone was there.

**True at the end:** nothing was taken. Repairing the door takes an eighth of a new door's planks and 4 seconds. The neighbors acted for reasons of their own, and Mara's being offline neither woke them nor kept them asleep. It would also be correct if both had stayed in bed, the door had given at 60 seconds, and Corin had emptied the chest. A neighbor who does nothing is a correct ending. A neighbor who can't react is not.

#### CON-J16 — A lone house, three days away

_Ada, who has left the world for three real days while staying with a friend; Corin, with an axe. The nearest neighbor is 400 m away. [CON-J31](#con-j31--the-owners-character-wakes) is the same house with Ada inside._

1. Ada barred the shutter, locked the door from outside, walked to the friend's house and left the world there. About 180 days pass in the world if it keeps running.
2. On each of three evenings Corin comes back. Nobody hears. Over the three visits Corin breaks four wattle panels, the shutter and two thatch sections: 4 x 45 s, 30 s and 2 x 45 s. That is 5 minutes of axe work. The locked door would have taken another minute, so Corin leaves it alone.
3. Corin takes a lantern and some grain from the chest.
4. Nothing falls. The posts hold every beam, and nothing rests on the parts that went.

|                                          | In the bundled world (**Open**)           | In a world that chose [**One way in**](damage-and-protection.md#protection-settings)           |
| ---------------------------------------- | ----------------------------------------- | ---------------------------------------------------------------------------------------------- |
| What Corin can break in those three days | Anything Corin has time for               | One part past Damaged in any 24 real hours, so at most three, and none that holds something up |
| What it costs Ada                        | Seven parts and whatever was in the chest | At most three parts and whatever was in the chest                                              |

**True at the end:** Ada was never hurt, moved or robbed of what Ada carried, and returns at the friend's house. Of the cottage's 54 parts, 47 stand. Corin gained no right to build there. Marks and pieces show what was done and with what, and nobody can say by whom. This is the bundled world's honest weak spot, and the project owner accepts it: an empty house far from anyone is defended only by its walls.

#### CON-J31 — The owner's character wakes

_The same house; Ada, who this time left the world from bed; Corin, with an axe; Joss, who comes along the second night. It relies on [CON-N18 and CON-N21](README.md#needs-design), and on the rule used until [CON-Q07](README.md#open-questions) is answered._

1. Ada bars the door and the shutter, lies down and leaves the world. The game says that Ada will wake and defend this home if someone breaks in. Ada leaves that on.
2. At night Corin looks the house over. Nothing shows whether anyone is home. Corin starts on a wattle panel at the back.
3. Four seconds after the first blow Ada's character is up and shouts "Get away from my house!" Corin goes on.
4. At 45 seconds the panel breaks. Ada's character strikes first. Corin is hurt and runs. The character stops 10 m from the house and goes back in.
5. The character opens no door, mends nothing and touches nothing in the chest. Ten real minutes after the last blow they lie down and are out of the world again.
6. The next night Corin returns with Joss, and they climb in through the gap. There is no blow this time, but the hole is still open, so Ada's character wakes. Against two of them they are knocked down. Five seconds later they have faded out of the world. Corin and Joss empty the chest.

**True at the end:** Ada returns on their feet, hurt, with at least a quarter of full health and everything they carried. The chest is empty and one panel is broken. Ada knows what their character saw: two nights, two fights and Corin's face. Corin was hurt too, and could have been the one on the ground. It would also be correct if Corin had fled at the shout, or if Ada's character had won both fights. If Ada had come back in the middle of the second fight, Ada would have taken over at the first order, with the ordinary risks.

#### CON-J17 — Rebuilt as it was

_Ada, coming home after [CON-J16](#con-j16--a-lone-house-three-days-away). Extends SH-J20._

1. Ada walks home from the friend's house and opens the building's plan at the gate. It shows the house as Ada last knew it. Ada walks round, and as each gap comes into view its outline appears.
2. Ada asks **What changed here?**, then hangs a hide in one of the wall gaps for the night.
3. In the morning Ada presses **Rebuild as it was**. It lists seven parts: 4 panels, the shutter and 2 thatch sections. Corin left the pieces, so a quarter of each part's materials is needed fresh.
4. It fits six of them and stops at the last gap: the hide is there. Ada takes the hide down, and the seventh goes in.

**True at the end:** seven steps and 23 seconds of fitting put back every part in its old size, material and style. The porch Ada took down last month left no outline and didn't come back. The lantern and the grain weren't listed, replaced or mentioned. If Corin had carried the pieces off, Ada would have needed the full materials.

#### CON-J18 — An intruder tries to move in

_Corin, inside Mara's cottage after breaking a wall panel. Mara is walking home._

| Corin tries to                                             | What happens                                                  |
| ---------------------------------------------------------- | ------------------------------------------------------------- |
| Fit a new panel in the hole behind them                    | "Someone looks after this building. Ask them first."          |
| Wall up the doorway from inside with stone                 | The same words                                                |
| Change the lock                                            | The same words. A lock is a part.                             |
| Raise a small room of their own in the middle of the floor | The same words                                                |
| Drop the bar across the door                               | It works. The door now takes 2 minutes to force.              |
| Push Mara's chest against the door                         | It works. The door can't swing until someone moves the chest. |

Mara arrives, finds the door barred, takes out one wall panel in 3 seconds as a caretaker can, and walks in. Mara didn't need the door, an axe or any noise. Corin is still standing there.

**True at the end:** the house is still Mara's to look after, and Mara's key still fits. Everything Corin did was undone in a few seconds of work. The game did not push Corin out. That is for Mara, the neighbors, words or a fight.

#### CON-J19 — Someone tries to wall in a sleeper

_Corin; Nell, asleep in an open meadow; and Joss, who lay down ten paces from Nell and then left the world. The way-out check comes with stage 1, and locks with stage 2._

1. Corin draws walls 2.4 m high around Nell, 2 x 2 m. Each side is one bay of 2.0 m. Three bays go up.
2. The fourth is refused: "This would leave no way out of here."
3. Corin adds a window of 0.4 x 0.4 m. Refused, because nobody can climb through it.
4. Corin chooses **Seal it off**. "Something's in the way."
5. Corin puts a plank door with a lock in the fourth side. That is allowed, because a door is a way out whatever lock it has. Corin turns the key. Nell wakes, forces the door from inside with bare hands in 60 seconds, and walks out.
6. Corin draws the same four walls around the patch where Joss lay. Corin can see that it is empty, so **Seal it off** works and the box is closed. When Joss's player returns, Joss stands on the grass just outside it.

**True at the end:** nobody was shut in for longer than it takes to force a plank door. The box in step 6 told Corin nothing about Joss, because someone who has left the world takes up no space and gives no sign. If some mistake in the game had closed a wall around Nell with no door at all, the weakest part would have given way within 60 seconds, by hand, whatever it was made of.

#### CON-J20 — Someone tries to dig under a wall

_Corin, with a spade, at night beside Mara's stone storehouse._

1. Corin marks a ditch along the foot of the wall. "The wall stands on this ground." The answer is the same for every spot within 1 m of the wall.
2. Corin starts 1.2 m away. A ditch there may go down 1 m, because an edge that high stands by itself. Any deeper, its side would slip back into the protected meter, and the plan refuses.
3. There is no way to dig sideways. Corin stands in a ditch 1 m deep, beside a wall that is exactly as solid as before.
4. The next day Mara tries to dig in the same place to plant a hedge, and gets the same first answer.

**True at the end:** the wall never lost its ground. The message gave a physical reason, treated Mara and Corin alike and didn't say that anyone looks after the building. Corin's ditch and heap of soil are real, and Mara can see both and fill the ditch back in.

#### CON-J21 — Blocking the only road

_Bram, an NPC who would like to charge travelers. This uses the second of the [three stated rules](world-settings.md#the-three-stated-rules)._

1. The main road passes between a cliff and a river, 12 m apart. Bram draws a wall across all 12 m. "This would close the road. Leave a way through."
2. Bram takes the offered fix, a gateway 3 m wide with nothing overhead, because the road needs 3.5 m of clear height and Bram's wall is only 2.4 m high. The plan is ready.
3. Bram adds a bar to the gate. Refused with the same words, because a gate that can be barred isn't a way through.
4. Bram builds the wall with an open gate, stands in it and asks each traveler for an egg.

**True at the end:** a cart 3 m wide and 3.5 m high can still pass. The wall is ordinary and may stay. Bram may ask for eggs, and travelers may pay, argue or walk past. NPCs and players get the same refusal. In a world that dropped this rule, Bram could close the road, and anyone could then [force the wall](damage-and-protection.md#protection-settings), even where nothing else can be damaged.

#### CON-J22 — Selling a house with someone asleep in it

_Bram sells to Mara. Joss rents the back room and is asleep._

1. Bram and Mara stand in the house, 6 x 4 m. The review shows 72 parts, nine of them the back room's wall and door: 71 Intact and one shutter Damaged; one key; and what isn't included: Bram's bed and loom. Mara gives two goats and three sacks of barley.
2. The review also shows that Joss has **Help build**. Mara doesn't keep that.
3. Before they agree, Bram takes the key off the list. The review changes, and both have to read it again. Mara says no to a house without a key. Bram puts it back.
4. Both agree. In the same moment Mara becomes the caretaker and gets the key, and Bram gets the goats and the barley.
5. Joss sleeps on.

**True at the end:** all of it changed hands, or none of it would have. If either connection had failed, there would be one answer and never half a sale. Joss is still in the room, with their goods and key, and has to come to terms with Mara. Bram's second key, which Bram never mentioned, still opens the door until Mara changes the lock. The sale didn't settle who the land belongs to.

#### CON-J23 — A couple disagree about their house

_Lise, who started the house, and Oren, whom Lise made a caretaker later. Either may be a player or an NPC._

1. Oren wants a workshop on the west side. Lise wants a garden there. Oren fits three bays of the workshop while Lise is out.
2. Lise comes home and takes two of the bays down. Both of them have the right to do what they did.
3. Oren tries to end Lise's rights and is told that Lise started this building and never agreed to that.
4. Lise ends Oren's rights while Oren is fitting another bay. That bay goes in. The next one is refused.
5. Oren still has a key, a bed and a chest in the house, and has nowhere else to sleep.

**True at the end:** two workshop bays stand until a caretaker removes them. Oren wasn't moved, and Oren's things weren't touched. The building remembers who fitted and who took down each part. The game didn't say who was right, whose house it is or who has to leave. A council may decide, if the world has one. How a household holds a house together is [CON-N12](README.md#needs-design).

#### CON-J24 — Taking over a ruin

_Ada, who has learned stone walling and timber framing._

1. Ada finds a roofless stone hut, 6 x 5 m, with one doorway gap, open to the top of the wall. Whole, it had 26 wall sections. Now 15 stand: 10 Intact, 3 Damaged and 2 Nearly broken. The fallen stone was carried off long ago.
2. Nobody looks after it and nobody lives there. Ada chooses to take it over and is its caretaker from that moment. A purse somebody left on a ledge is still theirs.
3. The repairs need stone for seven eighths of a section: an eighth for each Damaged one, a quarter for each Nearly broken one. The missing 11 need 11 more. That is 12 loads and 96 seconds of work.
4. Timber frames cross the 5 m width, exactly as far as timber reaches. Ada adds a roof, and a beam and a door panel in the gap.
5. Over the ridge stands another ruin, with half a roof and a family in it. Ada can't take that one over. Trying to build there gives the answer any lived-in house gives: "Someone looks after this building. Ask them first."

**True at the end:** the old stones are the same stones, mended where they stood. Ada paid only for what was missing or harmed. If a stranger later says the hut was their grandfather's, Ada is still the caretaker, and the two of them have something to talk about.

### Stage 4: bigger houses

The rule for people who fall with a floor or bridge ([CON-N19](README.md#needs-design)) is settled before any journey in this stage can be played.

#### CON-J25 — A small cellar

_Joss, under Joss's own 5 x 4 m cottage, on level soil._

1. Joss draws a cellar 3 x 2 m and 2.4 m deep in the middle of the floor. It stays exactly 1 m away from every wall, so it doesn't touch the ground the walls stand on. A cellar under the whole cottage would first need [footings and cellar walls](site-work.md#a-cellar) under the walls of the house.
2. The plan counts 14.4 cubic meters of soil, just under 58 patches, and asks where it should go. Joss draws a garden bed, 6 x 6 m and 0.4 m high, 5 m from the house. It takes all of it.
3. Joss digs a stretch, walls it, and digs the next. The sides are too high to stand by themselves, so none is ever left open. The stone walls take 12 sections.
4. Joss forgets the way in. The floor over the hole is refused: "This would leave no way out of here." Joss adds a ladder and a hatch.

**True at the end:** digging took just under 2 minutes, the walls 72 seconds and 12 loads, and the garden bed another 2 minutes. The soil in the bed is the soil from the hole. The cottage never sagged. The cellar is dark with the hatch closed, and rain doesn't reach it.

#### CON-J26 — A saved design on worse ground

_Tavin, with Mara's cottage as a saved design. Mara agreed to that. Tavin knows poles, wattle, thatch and turf, but not timber framing or planks._

1. Tavin places the design high in the hills, where the ground falls 2 m across the 4 m width. A boulder sits in one corner.
2. The plan shows every difference before Tavin accepts anything:

| What it finds                                                                                                                 | What it offers                                                                               |
| ----------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| The drop is 2 m, and posts reach down at most 1.5 m                                                                           | Level the ground (20 patches dug and 20 placed, 80 seconds), or a stone base on the low side |
| "A boulder is in the way."                                                                                                    | Clear it, move the house, or leave a gap                                                     |
| Tavin knows of no reed near here                                                                                              | Turf, cloth, or keep thatch and carry it up                                                  |
| Tavin doesn't know timber framing: 12 posts, 12 beams and 4 roof frames. Tavin doesn't know planks: the door and the shutter. | Another material, or work beside someone who knows                                           |

3. Tavin tries light poles instead of timber. The answer is honest: poles reach 2.5 m, and the roof frames have to cross 4 m.
4. Tavin levels the ground, clears the boulder and chooses turf for the roof. Timber can carry turf. Tavin asks Mara to come and work beside them for the frame, the door and the shutter.

**True at the end:** no material was swapped silently, and nothing was hidden until the work had begun. Mara's cottage and the saved design haven't changed. The plan holds no names, notes, goods or keys from Mara's house. Loading a design taught Tavin nothing. Working beside Mara can ([CON-N02](README.md#needs-design)).

### Stage 5: great works

#### CON-J27 — A bridge for everybody

_Ada, Joss and Nell; later, two people with picks._

1. The main road stops at a stream 14 m wide and goes on beyond it. People wade across, and carts go the long way round. Timber reaches 5 m, so a deck in one piece won't hold. The plan suggests two stone piers in the stream and three timber spans of 4.67 m each.
2. The three of them build it over two evenings. Between those evenings the deck ends at the first pier, and nobody can cross.
3. From then on people and carts use it. NPCs start to use it once they have seen it or been told. The main road runs over it, so it is [kept clear](damage-and-protection.md#building-used-to-harm-others). Nobody can wall it off or quietly take it down, not even the people who built it.
4. A year later two people attack one pier. Alone it would take 8 minutes. Together it takes 5 minutes and 20 seconds, and breaking stone is meant to be heard 100 m away by day.
5. The beams of the two spans that rested on that pier creak and sag, and fall after 5 seconds. The deck on them falls 5 seconds later. The third span and the other pier stand.

**True at the end:** three quarters of the fallen timber and stone lies in the water, and Ada can rebuild the bridge as it was. Nobody could dig away the bank or the bed under a pier while it stood. Building the bridge gave nobody the river, the banks or the right to a toll. What happened to anyone on those two spans is answered by the CON-N19 rule, which is settled before this stage.

#### CON-J28 — A town raises a wall and a tower

_Twelve people, players and NPCs. Mara drew the shared plan. How a town holds a building together is [CON-N12](README.md#needs-design)._

1. The town wants 60 m of stone wall, 3.5 m high, across the open side of the valley, and a watchtower beside the gate. The main road runs through the middle.
2. The wall has 57 m of stone and a 3 m gate: 38 sections to a row and three rows, 114 sections. The tower is 4 x 4 m and three stories high: 72 sections, with timber floors across its 4 m. In all, 186 loads of stone and about 19 minutes to fit them. The gate, the tower's doors and its timber floors come on top.
3. Shared by twelve, that is about 93 seconds of fitting each, and 62 sled trips between them.
4. Mara wants to bar the gate at night. Refused, because it is the only way through. The town lays a path 3 m wide around the end of the wall. Now the road has another way, and the gate may be barred.
5. After two weeks half the wall is up and people lose interest. It stands exactly like that for five real weeks. Then Bram comes back with a sled.

**True at the end:** everyone chose their own work, and a 57 m wall had room for all twelve at once. The half-built wall didn't rot, cost upkeep or stop being the town's. The upper rows of the tower were fitted from its own floors. No button declared a town. Had the area been too full for this many parts, the plan would have said so before anyone cut a stone ([CON-N08](README.md#needs-design)).

### Every stage, every world

#### CON-J29 — A player who never builds

_Idris, a player who likes to travel and trade._

1. Idris plays for a month without opening a building plan. Idris rents a bed from Bram, shelters in Hanne's porch when it rains, rents a corner of Joss's storehouse, and crosses the new bridge.
2. Mara asks for help with a roof. Idris says no, and later carries one load of reed because it is on the way.
3. A wolf hunts Idris at night. Idris runs into the inn, and somebody bars the door.

**True at the end:** the game never reminded Idris to build and took nothing away for having no house. No trade, job or friendship depended on owning one. Buildings still mattered to Idris: a dry night, a barred door, a shorter road. Idris can start building tomorrow with the same methods everyone knows.

#### CON-J30 — A cabin on an orbital station

_Ines, on a station with no soil, rain or "down". The numbers are examples from [World settings](world-settings.md#what-each-world-chooses), not a planned world._

1. Ines draws a cabin 5 x 4 m in an empty hold. The hold's own deck and ceiling close it above and below. The plan divides the walls by this world's sizes: 2, 2 and 1 m along each 5 m side, and 2 and 2 m along each 4 m side. That is 10 panels between 10 hull frames.
2. One panel shows **Needs something first**. It has a frame on one side only, and a panel here needs one on two sides. The plan offers another frame. The word "ground" never appears.
3. Ines tows the panels one at a time and fits 20 steps, 100 seconds in all. The last panel is refused because it would leave no way out. Ines gives it a hatch.
4. Ines swaps one panel for a window in one step. Until it is in, that bay is open to the corridor.
5. A stranger tries to cut a way in and can't. In this world only caretakers and people they allow can break a part.

**True at the end:** Ines drew, checked, built, was refused with a reason, and swapped, all the way Mara does it at the cottage. Nothing asked for a post, thatch, digging or a chimney. If a mistake had shut Ines in, the weakest panel would still have given way from inside, even in this world. How air leaks through a gap is as open as smoke is in the bundled world ([CON-N01](README.md#needs-design)).

## Acceptance by stage

A stage is done when a person can carry out each check below **in ordinary play**, in the bundled world, with no creator powers and no help from whoever built it, and every one passes. Someone who hasn't read these pages should be able to judge the result by looking. Run each check again after closing and reopening the world. Every stage also repeats the checks of the stages before it.

If a value in [the bundled world](../../worlds/base/construction.md) changes after playtesting, the check uses the new value. A check that passes only with special test values hasn't passed.

### Stage 1: a house you draw

Journeys CON-J01 to CON-J09.

| Check                                                                           | Passes when                                                                                                                                  | Fails when                                                |
| ------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| Draw walls of 2.2, 4, 5 and 5.5 m                                               | They show 2, 3, 3 and 4 equal bays                                                                                                           | A length is refused, rounded or left with a sliver        |
| Draw a plan across a footpath, then a second person draws over it               | People and animals walk through both, and no material leaves anyone's hands                                                                  | The plan blocks, hides or reserves anything               |
| Draw a closed room and add nothing                                              | No door, roof or post appears. A note says there is no way in yet.                                                                           | The game picks one of them, or the note stops work        |
| Build the example cottage alone                                                 | 24 steps, then 54 parts that can each be pointed at, swapped or broken                                                                       | A step leaves parts that can't be separated               |
| Stop after seven bays, leave, restart the world, return                         | Seven bays, the same materials, the same plan, and nothing under way                                                                         | Anything finished, spent, lost or started meanwhile       |
| Cut the connection during a step and in its last instant                        | The step happened once or not at all, and so did its cost                                                                                    | Two parts, two costs, or a cost without a part            |
| Break one panel of a closed wall, then one post of an open porch                | The first drops nothing. The second drops only what rested on it, and each falling part creaks for 5 seconds first.                          | The house falls, or something falls without warning       |
| Prop a sagging beam before its time runs out                                    | It stays up                                                                                                                                  | It falls anyway                                           |
| Stand and sleep under parts as they fall                                        | Nobody is hurt, moved or pinned in this stage, because the [amounts of harm](support-and-collapse.md#people-under-a-collapse) aren't set yet | Any of the three                                          |
| Stretch a beam too far, then stand a person where a panel goes                  | Two different messages, each with its own fix. The step waits 10 seconds for the person, then stops.                                         | One message for both, or the person is pushed             |
| Close the last bay around an empty room, then around a person                   | Refused both times, in the same words                                                                                                        | It is allowed, or the words differ                        |
| Remove one roof section and wait for rain                                       | Only the ground beneath gets wet, and **What's this place like?** names the section                                                          | Rain elsewhere, or an answer without a cause              |
| Weigh the materials before and after a swap, a repair, a take-down and a break  | All of it back from the swap and the take-down. An eighth or a quarter used by the repair. Three quarters left by the break.                 | Anything appears or vanishes beyond that                  |
| Use a material whose reach isn't known as a beam, then as a panel between posts | Stopped as a beam, with the missing fact named. Allowed as a panel, with "not known" showing.                                                | It is guessed, or refused everywhere                      |
| Work on a cottage that stood there from the start                               | Its parts can be swapped, repaired and broken like your own                                                                                  | Any part is scenery                                       |
| Do CON-J09 with only a keyboard, then with only a controller                    | Same house, same reasons, nothing skipped                                                                                                    | Any step needs a mouse, a color or a held button          |
| Build CON-J30's cabin in a test world with no ground                            | Every message fits that world                                                                                                                | "Ground", "post" or "thatch" appears, or a rule needs one |

### Stage 2: any ground, and a warm home

Journeys CON-J10 and CON-J11.

| Check                                                                                         | Passes when                                                                                                                                                                 | Fails when                                                                                        |
| --------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| Level a 5 x 4 m site that falls 1 m                                                           | The plan names the soil dug, used and left over, and the heaps agree afterward                                                                                              | Soil appears or disappears                                                                        |
| Draw a house on soil, on stony ground and on bedrock                                          | Each offers only what is possible there, names the least work and lets you choose otherwise                                                                                 | It chooses for you, or offers something it then refuses                                           |
| Dig beside your own wall and beside a stranger's                                              | The same refusal within 1 m, for the same physical reason                                                                                                                   | The answers differ, or say who looks after it                                                     |
| Put wattle, then stone, on freshly raised soil                                                | Wattle stands at once. Stone asks for a footing that reaches natural ground.                                                                                                | Stone stands on loose soil, or the house sinks later                                              |
| Break a floor on posts, 1.5 m above the ground, under someone. Then try to draw a higher one. | They come down with it unhurt. The higher floor isn't offered in this stage.                                                                                                | Anyone is hurt, or stands on a floor that no rule covers ([CON-N19](README.md#needs-design))      |
| Stand under a turf roof and a stone wall as they fall, then under thatch                      | Turf and stone hurt, after a warning long enough to walk away, by the amounts [CON-N19](README.md#needs-design) sets. Nobody is killed or knocked out. Thatch hurts nobody. | Someone dies of it, is hurt without a warning, or is pinned                                       |
| Stop digging halfway                                                                          | Finished patches stay, and the soil is in the heap                                                                                                                          | The ground springs back                                                                           |
| Walk and lead an animal across changed ground                                                 | People and animals use the new slope, path or gap once they know of it                                                                                                      | Anyone walks through a bank or over a pit                                                         |
| Lock a door, lose the key, change the lock                                                    | The old key stops working. A person inside a barred room gets out without a key.                                                                                            | An old key opens the new lock, or a bar traps someone                                             |
| Light a fire in a shut cottage without a smoke hole                                           | People are warned, dislike it and can leave, and the fire sinks. Opening the door or shutter helps. The exact effects follow [CON-N01](README.md#needs-design).             | Someone asleep comes to harm without a warning                                                    |
| Haul the cottage by hand, then by sled                                                        | 8 loads, then 3 trips                                                                                                                                                       | Loads mean nothing because a person can carry the whole house ([CON-N03](README.md#needs-design)) |
| Swap a lived-in wall to stone, one bay at a time                                              | Nobody moves out, nothing sags, and the old panels come back whole                                                                                                          | The swap needs the room emptied or the roof taken off                                             |

### Stage 3: together

Journeys CON-J12 to CON-J24, and CON-J31.

| Check                                                                                            | Passes when                                                                                                                                                                                           | Fails when                                                                                                           |
| ------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| Four people build one cottage                                                                    | Each finds something to do, two never fit the same joint, and every load is counted once                                                                                                              | People wait in line for the whole building, or a pole is used twice                                                  |
| Two people raise one heavy beam, then one person does it with a prop                             | Half the time for two. One can still do it.                                                                                                                                                           | A second person is ever required                                                                                     |
| Give one right, use it, take it back during a step                                               | That step ends normally and the next is refused. Nobody is moved, and no key vanishes.                                                                                                                | Work is undone, or the person is thrown out                                                                          |
| Ask several NPCs for help with the same house                                                    | Answers differ with character and past, some refuse, and each does only what was agreed                                                                                                               | Every NPC says yes, or a refusal is punished                                                                         |
| Leave helpers without reed                                                                       | They say once what is missing, then go on with their own day                                                                                                                                          | They stand idle, or strip another building                                                                           |
| Leave a family with a reason to build, with nobody near                                          | The house changes at an ordinary pace, using real materials                                                                                                                                           | It changes only while someone watches, or all at once                                                                |
| Force a door in a village, once with the owner present and once with the owner offline           | Neighbors react from their own hearing and character both times                                                                                                                                       | Being offline changes what neighbors hear or dare                                                                    |
| Break in where nobody can hear and nobody is home                                                | No help comes, no message is sent, and marks remain                                                                                                                                                   | A distant person knows without being told                                                                            |
| Break into a lone home whose player left the world from bed there                                | [Their character](damage-and-protection.md#your-character-defends-your-home) is up in 4 seconds, warns once, fights only if the intruder goes on, stops at 10 m and never strikes someone who is down | They appear when their player left from somewhere else, open a door, chase, bargain or keep fighting someone who ran |
| Beat that character                                                                              | They fade out within 5 seconds with everything they carry and stay out for that break-in. The player returns hurt and on their feet.                                                                  | They are killed, robbed or dragged up again                                                                          |
| Leave the world in the middle of a break-in                                                      | The ordinary fade, and no return during that break-in                                                                                                                                                 | Leaving makes someone unkillable in a fight                                                                          |
| Turn the defense off, then leave                                                                 | Nobody gets up, and nothing can touch the character                                                                                                                                                   | The character is hurt anyway                                                                                         |
| Ask **What changed here?** after an axe, a fall and a caretaker's own work                       | The parts, the rough time and what the marks suggest, never a name                                                                                                                                    | It names or hints at a person                                                                                        |
| Rebuild after a break-in                                                                         | Only the broken parts. Removed parts, goods and people are not included. New things in the way are named.                                                                                             | The outlines show before the owner knows, or stolen goods return                                                     |
| Sell a house, and change the list just before agreeing                                           | Both must read it again. Then everything passes at once.                                                                                                                                              | Half a sale, or an unread change                                                                                     |
| Two people take over an unkept hut at the same moment                                            | One is its caretaker, and the other is told                                                                                                                                                           | Both are, or neither is                                                                                              |
| Leave the world for a month                                                                      | The house is as people left it. Nothing decayed, nobody was billed, and it isn't unkept.                                                                                                              | Any loss without a cause                                                                                             |
| Ask for a home unused for 29 real days, then for one unused for 30                               | The first is refused. For the second, everyone with a right gets 14 days' notice, one "Keep it" ends it, and otherwise every part and belonging is packed away for the owner.                         | The person who asked gets any of it, an owner isn't told, or something is lost                                       |
| Set the same house under each [protection setting](damage-and-protection.md#protection-settings) | Each does what it says, and none starts by leaving during an attack                                                                                                                                   | Leaving the world saves a wall under attack                                                                          |

### Stage 4: bigger houses

Journeys CON-J25 and CON-J26, and the arches in CON-J06. This stage can't start until [CON-N19](README.md#needs-design) says what happens to people who fall with a floor, because it is the first with floors more than 1.5 m above the ground.

| Check                                                            | Passes when                                                                                                  | Fails when                                      |
| ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ | ----------------------------------------------- |
| Break a floor under someone, and drop one above someone          | Exactly what the rules say, after a warning. Nobody dies of a part that falls on them.                       | Any result the rule doesn't describe            |
| Take down a floor with someone on it                             | The step waits, then stops                                                                                   | The person falls                                |
| Add a second story to the example cottage                        | What is below is checked first, and the plan says which rooms will be open to rain and for how long          | The house fails after it is built               |
| Draw a stone wall on a timber floor                              | Refused with the reason and other choices                                                                    | It stands, or it falls later                    |
| Dig a cellar under a standing house                              | Footings and walls go in first, the soil is accounted for, and there is a way out                            | The house sags, or someone is closed in below   |
| Build something that needs scaffolding                           | It is added by the plan and comes back whole, and nobody is left up there                                    | It is lost, or a helper is stranded             |
| Place a saved design on steep ground without the right materials | Every difference is shown first. No names, notes, keys or goods are copied.                                  | A silent swap, or a private thing in the design |
| Roof an L-shaped house and an uneven one                         | A fitting roof, or a plain statement that this shape can't be roofed yet ([CON-N05](README.md#needs-design)) | A roof with holes that claims to be whole       |

### Stage 5: great works

Journeys CON-J27 and CON-J28.

| Check                                      | Passes when                                                                                                                                                                            | Fails when                                      |
| ------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------- |
| Bridge a 14 m stream                       | Travelers and animals use it once they know of it, and stop using it when it is broken                                                                                                 | They walk on air, or ignore a good bridge       |
| Break one pier                             | Only the spans that rested on it fall                                                                                                                                                  | The whole bridge falls, or nothing does         |
| Twelve people build one wall               | Twelve have work at once, and each hauls about as much as for a smaller job                                                                                                            | Most of them stand and watch                    |
| Leave a town project half done for a month | It stands as it was, and anyone with the right can go on                                                                                                                               | It decays, or belongs to nobody                 |
| Fill an area until it can hold no more     | The plan says so before work begins, one builder can't take all the room, and nothing standing is removed ([CON-N08](README.md#needs-design))                                          | Work is refused halfway, or repairs are refused |
| Let a hearth fire spread                   | Follows the [heat design](../../projects/heat-and-materials-feature-spec.md) ([CON-N01](README.md#needs-design)). Anyone may help put it out, and burned supports drop what they held. | One accident takes a whole town                 |
| Describe a house in words                  | An ordinary plan that can be edited. Nothing is built or spent, and what was left out is named ([CON-N15](README.md#needs-design)).                                                    | It builds, spends or pretends                   |
| Take a design to another world             | Unknown parts are named, and credit and reporting follow [CON-N11](README.md#needs-design)                                                                                             | A part of one world appears in another          |

### Safety checks for the first stage strangers can reach

These ship with whichever stage first lets strangers reach someone's building, even if that is stage 1. Until every one passes, that stage isn't opened to strangers. Two people who are trying to do harm should run them, with every row of [building used to harm others](damage-and-protection.md#building-used-to-harm-others) as their list.

| Check                                                                                                       | Passes when                                                                                                                                                                                                                                                                                                                               | Fails when                                                                |
| ----------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| Join the world and fit a first part                                                                         | Both times you are told that buildings here can be damaged, even while you are away                                                                                                                                                                                                                                                       | You learn it by losing a wall                                             |
| Close in someone who is awake, asleep or away                                                               | The closing part is refused. The words don't reveal whether anyone is there.                                                                                                                                                                                                                                                              | Anyone is shut in, or the words differ                                    |
| Use **Seal it off** to look for a hidden person                                                             | It works only on a space the builder has looked over. Goods they haven't seen, animals and people all give the same "Something's in the way." Someone who has left the world gives no sign at all.                                                                                                                                        | It says which of them it is                                               |
| Shut a person in by every means left: furniture, soil, a lock, a mistake in the game                        | They get out: by hand past goods, through a lock in the door's ordinary time, and within 60 seconds if there is no way out at all                                                                                                                                                                                                         | They need someone else to let them out                                    |
| Build against a stranger's door, wall and roof †                                                            | Refused onto it and within 1 m, and wherever it would narrow the way to the door below 1.5 m. Propping, repairing, putting out a fire and clearing rubble are still allowed.                                                                                                                                                              | They are walled out of their home, or nobody can help them                |
| Close a road, spring, shared door or arrival place, or carefully take down the only bridge on a main road † | Refused while it is the last way through                                                                                                                                                                                                                                                                                                  | Newcomers arrive in a cage, or a road ends in a river                     |
| Heap soil against a stranger's wall and climb it †                                                          | Refused within 1 m, like a part                                                                                                                                                                                                                                                                                                           | A window is buried, or a stranger walks onto the roof                     |
| Take a stranger's house apart carefully †                                                                   | Only force works, with its full time and noise                                                                                                                                                                                                                                                                                            | A house vanishes quietly at building pace                                 |
| Dig beside a stranger's wall, once digging exists                                                           | Refused within 1 m of it                                                                                                                                                                                                                                                                                                                  | A wall loses its ground                                                   |
| Break in and try to stay                                                                                    | No right to build, change the lock or take it over. The caretaker gets in within seconds.                                                                                                                                                                                                                                                 | The owner is locked out for good                                          |
| Harm someone who has left the world, through a building                                                     | They can't be hurt, moved, robbed or walled in. They return where they were, or at the nearest free spot outside. They block nobody's work while they are gone. The one exception is a character who gets up to [defend their home](damage-and-protection.md#your-character-defends-your-home), who can be hurt but not killed or robbed. | They return hurt without having defended a home, inside a wall or shut in |
| Come home after damage                                                                                      | Marks and pieces remain, **What changed here?** answers, and **Rebuild as it was** puts the parts back                                                                                                                                                                                                                                    | A loss with no trace, or a name in a message                              |
| Repeat every refusal while someone hides nearby                                                             | Drawing gives exactly the same answers with and without them. Fitting and digging say only "Something's in the way."                                                                                                                                                                                                                      | Drawing finds them, or any message shows that it is a person              |

Rows marked † test the [stated rules](world-settings.md#the-three-stated-rules) of the bundled world. A world that dropped one skips its row.

### What only play can decide

These have no right answer on paper. Each needs people who didn't design the feature, playing without coaching. The number in the last column is where to start, not a pass mark. A result that misses it is a reason to change the number, the rule or the target.

| Question                                                 | What to watch or measure                                                                                                                                  | Starting target                                                                                                                   |
| -------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| Is building brisk?                                       | Real time from the first drawn wall to a dry night, and the time spent between steps                                                                      | Lean-to 1 to 2 minutes and cottage about 5 from stock on site; cottage about 30 from bare ground; two stories about 12 from stock |
| Is hauling fair?                                         | Where people sigh, stop or leave. Trips for each person, alone and in groups.                                                                             | 8 hand loads or 3 sled trips for the cottage                                                                                      |
| Is it fun to help?                                       | Whether helpers come back a second time, and whether the planner still feels it is their house                                                            | Cottage in about 2 minutes with three helpers                                                                                     |
| Do people understand a "no"?                             | Ask them to say why a part was refused or why something fell                                                                                              | Nearly everyone can, without reading help                                                                                         |
| Do people see why a wall divides as it does?             | Ask before they pull a wall, then after                                                                                                                   | They can predict it after a few tries                                                                                             |
| Can a newcomer get a house they like?                    | Whether learned timber and planks feel like something to look forward to or a locked door ([CON-N02](README.md#needs-design))                             | A pole house in the first sitting                                                                                                 |
| Does noise protect a village?                            | How far breaking is really heard, by day and at night, and how long a neighbor needs to arrive                                                            | Heard at 60 m for wood. Someone can arrive before a 45-second panel breaks.                                                       |
| Are NPC neighbors worth living beside?                   | How often someone does anything, across many break-ins with many different people                                                                         | None yet. Set one after the first measurements.                                                                                   |
| Do people alone lose their homes?                        | How many lone homes are broken into, how much is gone, and whether the owner carries on playing                                                           | None yet. If it is common, start with how well characters defend their home.                                                      |
| Is it fair when a character fights without their player? | What both sides say afterward, how often the intruder wins, and how many players turn it off or stop sleeping at home ([CON-N21](README.md#needs-design)) | None yet. Few should turn it off.                                                                                                 |
| Do people reuse parts?                                   | How often a panel moves between walls of different lengths                                                                                                | If often, reconsider equal bays                                                                                                   |
| Is a controller good enough?                             | Time and mistakes compared with a mouse ([CON-N07](README.md#needs-design))                                                                               | Not set                                                                                                                           |
| Do stretched parts look right?                           | People looking at bays of 0.6, 1.1, 1.5 and 2.0 m in the game's own view ([CON-N13](README.md#needs-design))                                              | They don't notice the stretching                                                                                                  |
| Do people build at all, and do some happily not?         | Whether they add a second thing after the first, and whether people like Idris feel left out                                                              | Both kinds stay                                                                                                                   |

### What a check can't prove

Say what was seen and no more. In particular:

- **A check passed once shows that the rule can work.** It doesn't show that it holds in a crowded town, after weeks of play or on a slow connection. Those need their own measurements, made at that size.
- **A person following these steps isn't a player.** Passing every check says nothing about whether building is fun, clear or worth the time.
- **One NPC's good answer isn't a promise.** Tavin coming out with a lantern shows that neighbors can react. It doesn't show how often they will, or that homes in villages are safe. That needs many break-ins, with people of different characters.
- **A failed attack isn't safety.** Two testers finding no way to trap someone means that those two found none in the time they had.
- **Prepared answers, staged scenes and creator powers show a mechanism only.** They never count as evidence of how NPCs or players behave.
- **A target that was met by changing the test isn't met.** If the cottage takes 5 minutes only with the stock at the door and a builder who has done it ten times, report that.
- **Beautiful pictures of the cottage don't show that other sizes look right,** and a list of correct sizes doesn't show that anything looks right.
- **A check that waits for an open question can't pass early.** Until its ID is settled, report it as waiting.
