# Planning a building

[Construction](README.md) · [Parts and materials](parts-and-materials.md) · [Building work](building-work.md) · [Holding up and falling down](support-and-collapse.md) · [Site work](site-work.md) · [Rooms and living](rooms-and-living.md) · [Changing and repairing](changing-and-repairing.md) · [Damage and protection](damage-and-protection.md) · [Homes and settlements](homes-and-settlements.md) · [NPC builders](npc-builders.md) · [World settings](world-settings.md) · [Scenarios](scenarios.md) · [Tradeoffs](tradeoffs.md)

Mara stands on a riverbank and drags out a room. See-through walls rise around the grass, already divided into posts and panels. They pull one wall outward and another post appears. They click in a door, try two roofs and keep one. Nothing has been spent, and Tavin can still walk straight through the spot. Then Mara presses **Build**, picks up a real post and fits it.

**You draw a wall, room, roof or stair at the size you want. It works out its own posts and joints, and it is made of real, separate parts.** Drawing is fast because you think in rooms. The parts are real because that is what lets people carry, fit, swap, repair and break them one at a time.

## What a building plan is

A **building plan** (a **plan** in these pages) is a see-through outline of something someone intends to build. It is not a thing in the world.

- **It costs nothing.** You need no tool, workbench or materials, and drawing never uses a paid AI call.
- **It does nothing physical.** It blocks nobody, gives no cover, can't burn, holds no materials and claims no land. Tavin can walk through it, camp on it or build there first.
- **You can open it anywhere your character can act**, near the site or far from it, but not while they are asleep or unconscious. It interrupts nothing they are already doing.
- **The world keeps running.** Being moved, hurt or spoken to never loses the plan. While the world is paused you can draw and read plans, but no building work happens.
- **It is private until shared.** People given the right to [look at the plan](homes-and-settlements.md#caretakers-and-rights) see its outline when they are near the site, and each can hide it for themselves. An NPC knows of a plan only by being shown it or told about it.
- **Planning ahead is optional.** Draw a wall, press **Build**, and work starts.

Before anything is built, a plan belongs to the person who drew it and anyone they have asked to look after it. Once the first part is fitted, it belongs to the building. It is still there when you leave the world and return. A plan with nothing built from it, which nobody has opened for a long time, moves to the [saved designs](#saved-designs) of everyone who looks after it. Until saved designs [arrive](README.md#scope-and-stages), it simply stays. The plan of a building never moves, however long nobody opens it, because it holds the outlines of [broken parts](changing-and-repairing.md#rebuild-as-it-was).

Plans may overlap. Suppose Mara and Tavin have each drawn a hut on the same spot without telling the other. Neither sees the other's outline. Tavin fits a real post first, so the post is simply there. Once Mara has seen it or been told of it, Mara's plan marks the parts that clash and keeps the rest.

| Value each world sets                                                                   | Bundled world ([sizes](../../worlds/base/construction.md#sizes), [long absence](../../worlds/base/construction.md#long-absence)) |
| --------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| Time unopened before a plan with nothing built moves to saved designs                   | 90 real days                                                                                                                     |
| How far the planning view reaches, and how near someone must be to see a shared outline | 30 m from the building site                                                                                                      |
| Plan changes that can be undone                                                         | At least the last 100                                                                                                            |
| Starting wall height, and the range                                                     | 2.4 m, from 1.0 to 3.5 m                                                                                                         |
| Starting roof slope and overhang                                                        | 45 degrees and 0.3 m                                                                                                             |
| Shortest wall                                                                           | 0.6 m                                                                                                                            |
| Gap between two rooms that brings an offer to join them                                 | Under 0.6 m                                                                                                                      |

## Drawing tools

Every tool offers the same actions: draw, pull an edge or corner, move, turn, copy, delete, **Copy from an existing part** (its kind, material and style) and **Copy style only**. You can copy from any part your character can see, whoever looks after it.

| Tool            | What you do                                                                                | What appears                                                                       | What it never does for you                                       |
| --------------- | ------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| **Room**        | Drag a rectangle, or click corners for any straight-sided shape                            | A wall on every side, with the site's own ground as floor                          | Add a door, a window or a roof you didn't ask for                |
| **Wall**        | Draw from one point to another                                                             | Posts, beams and panels, or sections of solid wall                                 | Close the room                                                   |
| **Opening**     | Point at a wall and choose a door, a window or a gap                                       | A door or window panel with its door or shutter, or a bay with no panel            | Choose where you go in, or delete an opening that no longer fits |
| **Roof**        | Choose an offered shape, or draw one over any area                                         | Roof frames, roof sections and the panels that close the ends                      | Add a roof you didn't choose                                     |
| **Floor**       | Draw an area at a chosen height                                                            | Floor sections and the beams under them                                            | Put a post in the room below                                     |
| **Stairs**      | Draw from the bottom to the top; choose straight, L or U                                   | The flight, its landing and a rail                                                 | Cut through a wall or a finished floor                           |
| **Fence**       | Draw a line; choose whether it steps or follows a slope                                    | Posts and rails or panels                                                          | Join its ends, or add a gate                                     |
| **Ground**      | Draw an area or line, and choose a [kind of site work](site-work.md#what-site-work-can-do) | The new shape of the ground, with the soil to dig and fill                         | Flatten a slope because you drew a room on it                    |
| **Single part** | Choose one part and place it                                                               | That part, by itself                                                               | Add anything around it                                           |
| **Furnish**     | Place furniture and work stations as outlines                                              | Their real size, and [who can reach them](rooms-and-living.md#furniture-and-reach) | Decide what the room is for                                      |

### From bare ground to a house with a porch

This example uses the bundled world's sizes, on nearly level ground.

1. **Drag a room.** Mara chooses Room, presses at one corner and drags. The label reads **5.0 × 4.0 m, 12 bays**. A **bay** is the stretch of wall between two neighboring posts. Each wall has three. A note says **No way in yet**. Small pictures of possible roofs appear, and Mara leaves them for now.
2. **Pull a wall.** Mara takes hold of one 4 m end wall and pulls it outward by 1 m. The front and back walls grow from 5 m to 6 m to stay joined to it. At first their three bays widen. At 5.25 m a fourth bay appears and all four even out. At 6 m the label reads **4 bays of 1.5 m**, where before the pull it read **3 bays of 1.67 m**. The two end walls are still 4 m long and still have three bays. The room now has 14.
3. **Click in a door.** Mara points at the second bay along the front and clicks. A door panel replaces the plain one, with a door in it. **No way in yet** disappears.
4. **Click in a window.** Mara puts one in the third bay and chooses a shutter for it.
5. **Choose the roof.** Pointing at a picture shows that roof in outline on the walls. Mara picks the gable. Its ridge runs along the 6 m side, 2 m above the walls. That adds 5 roof frames, 8 roof sections and 6 panels to close the ends. The house is now 63 parts, fitted in 29 steps. At its first size of 5 × 4 m it would have been [the example cottage](parts-and-materials.md#the-example-cottage): 54 parts, 24 steps.
6. **Add a porch.** Mara draws a second room against the front wall, 3 m long and 1.5 m deep, in front of the door. It shares the house wall, so no second wall appears there. On its other three sides Mara chooses **Gap**: the posts and beams stay and the panels go. Then they choose a lean-to roof sloping away from the house. The open frame is just 3 new posts and 4 beams.
7. **Place one post by hand.** Mara wants somewhere to hang a lantern. They choose Single part and copy the porch post, so the new one has the same wood and style. The outline keeps catching on the line of the porch, so Mara turns alignment off for this one, locks the outline, nudges it 10 cm to the left and accepts it. It stands on firm ground and there is a spare post at the site, so it is **Ready to build**. It stays there even if Mara pulls the house longer tomorrow.

Mara can now press **Build**, show the plan to Tavin or close it and go fishing.

### What the game does by itself, and how to refuse

The game works out joints. You make the choices. Everything it adds can be moved, changed or deleted like a part you placed.

| Help                           | What it does                                                                                            | How to refuse                                                                                                                                                                        |
| ------------------------------ | ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Catching on lines              | The pointer catches on 15-degree turns and on nearby posts, corners and edges                           | Turn it off for one drag, or switch it off until you switch it back on. The choice is remembered.                                                                                    |
| Bay spacing                    | Divides a wall into equal bays                                                                          | Move a post, or choose to keep bays at the best width (**Keep bays at 1.5 m** in the bundled world), which leaves [the odd length at one end](parts-and-materials.md#sizes-and-bays) |
| Posts, beams, corners and trim | Adds what a joint needs                                                                                 | Move, change or delete them. A deleted one is not put back by later changes to that wall unless you choose **Put back what I deleted**.                                              |
| Sliding openings               | Moves a door or window just far enough to clear a post                                                  | Undo, or move the opening yourself                                                                                                                                                   |
| Roof offer                     | Shows shapes that fit closed walls                                                                      | Choose **None**, or ignore it. It isn't offered again for that room, and the Roof tool still works.                                                                                  |
| **Fit to the walls**           | Keeps a chosen roof matched as walls move                                                               | Turn it off, or edit one of its sections by hand                                                                                                                                     |
| Joining rooms                  | Offers to make one wall of two that nearly touch                                                        | Choose **Keep apart**. The offer returns only if you move one of them.                                                                                                               |
| Stairs                         | Adds the landing, the rail and a railing around the opening above                                       | Move or delete them                                                                                                                                                                  |
| Scaffolding                    | Adds light temporary parts where the work is [too high to reach](building-work.md#reaching-high-places) | Delete it. Those parts then say they are too high to reach.                                                                                                                          |
| Sloping ground                 | Offers longer posts, a raised base or leveling, and names the least work                                | Choose none, and move or reshape the room                                                                                                                                            |

Turning help off never turns off the rules for support, reach or ground.

## Walls and rooms

**How a wall divides itself.** The world sets a best bay width and a smallest and largest one. The wall takes the number of equal bays closest to the best width. The full rule is in [Sizes and bays](parts-and-materials.md#sizes-and-bays).

| Wall length | [Bundled world](../../worlds/base/construction.md#sizes): best 1.5 m, from 0.6 to 2.0 m |
| ----------- | --------------------------------------------------------------------------------------- |
| 2.2 m       | 2 bays of 1.1 m, because one bay would be too wide                                      |
| 4.0 m       | 3 bays of 1.33 m                                                                        |
| 5.0 m       | 3 bays of 1.67 m                                                                        |
| 5.5 m       | 4 bays of 1.375 m                                                                       |
| 6.0 m       | 4 bays of 1.5 m                                                                         |

Lengths are measured along the middle of the wall, from corner post to corner post. While you draw or pull, the length, number of bays, posts and materials update beside the pointer. A wall has no longest length, because it gains bays. One too short to hold a single bay can't be drawn. A solid wall of stone, brick, log or earth divides into sections in the same way and has no posts.

**Fixed posts.** Some posts stay where they are, and the wall divides itself separately between them. These are corner posts, posts where another wall meets this one, posts someone has moved by hand and posts already built. For example, in the bundled world a 6 m wall has four bays of 1.5 m. Ada moves the middle post from 3.0 m to 2.6 m. The wall now has two bays of 1.3 m on one side of it and two of 1.7 m on the other. If Ada later pulls the far end out to 7 m, that post stays at 2.6 m, and the 4.4 m beyond it becomes three bays of 1.47 m. If a wall becomes too short for a hand-placed post, the post is marked **Doesn't fit** and waits for Ada to move or delete it.

**Pulling a wall.** The walls joined to it grow or shrink to stay joined. If you choose to move only that wall, its neighbors keep their length, the corners come apart and the plan shows the gaps.

**Angles.** Walls may stand at any angle. Curved walls are not offered. Many short straight walls give the look ([CON-N05](README.md#needs-design)).

**Rooms that touch share one wall.** Say Mara adds a 3 × 4 m pantry to the end of a 5 × 4 m room. There is one wall between them. Pulling it 0.5 m toward the pantry makes the room 5.5 m long and the pantry 2.5 m. Where a new wall meets the middle of a bay, the plan puts a post at the meeting point. If that would leave a bay below the smallest width, the new wall meets the nearest post instead.

**Changing a wall that is already built.** Pulling a finished wall moves nothing real. It makes a plan that shows what would be kept, added, swapped and taken down. Built posts count as fixed, so as much as possible is kept. If Mara's finished 5 m walls are pulled to 6 m, each keeps its three bays of 1.67 m and gains one of 1.0 m. The end wall's parts are still the right size, so they are taken down and fitted again 1 m farther out. **Space evenly** is offered beside this. It shows its cost first: every beam and panel in both long walls would have to be cut down or swapped.

## Doors, windows and gaps

An opening sits at the **left, middle or right** of its bay, or anywhere between with alignment off. You can change its width, height and style, and which way a door swings. A bay holds one opening.

- A **door** is a door panel with a separate door in it. A **window** is a window panel, with a shutter if you choose one. Each can be fitted, swapped or broken separately.
- A **gap** leaves out the panel of one bay, or of a whole side. Posts and beams stay. To have nothing at all on that side, delete the wall.
- A **gateway** wider than the widest bay stands between two posts of its own, with a beam across the top. Those two posts are fixed, and the wall divides itself on either side of them.

The smallest door and the widest gateway are set by each world: [bundled sizes](../../worlds/base/construction.md#sizes).

**When the wall changes, openings keep their size and their place.** If a post would land in a door, the door slides the shortest distance that clears it.

**When an opening runs out of room, the drag stops and says why.** If you keep pulling, the wall moves on and the opening nearest the moving end is marked **Doesn't fit**. You then move it, shrink it or delete it. The game never deletes it for you, because where you go in and look out is your choice.

For example, in the bundled world a 2.2 m wall has two bays of 1.1 m, with a door in one and a window in the other. Mara pulls the window end inward. At 2.0 m the wall would become a single bay, which can't hold both, so the drag stops just before that: "There's no room for both the door and the window if this wall gets shorter." Mara pulls on. The door stays, and the window is marked. The other walls can still be built while Mara decides.

## Roofs

**A roof is offered, never imposed.** When walls close a shape, the shapes that suit it are offered in outline: lean-to, gable, hipped, flat or none. A world offers only the shapes it has, and [they arrive in stages](README.md#scope-and-stages). Nothing is added until you choose.

- **Handles** set the ridge direction, slope, overhang and height. A gable's ridge starts along the longer side. In a square room it starts along the first side you drew. Each handle stops at the [longest reach of the roof's material](support-and-collapse.md#what-each-material-can-do), and says so.
- **Fit to the walls** starts on. If a 5 m house becomes 6 m, its gable gains a frame and two roof sections.
- **Kept as you made it** appears when you turn that off or edit a section by hand. The roof then stays exactly as it is, even if a wall moves out from under it, and the plan points out any gap. **Fit to the walls again** brings the matching back. You see what it would change before you accept.
- **L, T, U and courtyard shapes** need roofs that meet in valleys, which come later ([CON-N05](README.md#needs-design)). Until then each rectangle gets its own simple roof, and the plan says "This shape needs two roofs."
- **Trouble spots are shown.** Examples are a porch roof that would cross an upstairs window, or an edge that leaves a gap for rain.

**A room too wide for its roof gets choices.** Say Ada draws an 8 × 6 m hall in timber. In the bundled world timber reaches 5 m, so the 6 m width won't hold. The plan offers a row of posts, a wall or a narrower room, and in stone an arch. It never puts a post in the middle of Ada's hall by itself. [Wide rooms](support-and-collapse.md#wide-rooms)

## Checks and messages

Every part is checked as you draw. The answer is given in words and with a symbol, never by color alone. The sizes in these examples are the bundled world's.

| State                               | What it means                                                     | Example messages                                                                                          | One-click fixes                                                              |
| ----------------------------------- | ----------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| **Ready to build**                  | It could be fitted now                                            | "Ready to build."                                                                                         | None needed                                                                  |
| **Needs something first**, waiting  | Nothing is wrong. An earlier step comes first.                    | "The posts go up first."                                                                                  | **Build that first**                                                         |
|                                     |                                                                   | "You need one more load of thatch."                                                                       | **Show where** · **Choose another covering**                                 |
|                                     |                                                                   | "You don't know how to lay brick yet." ([CON-Q05](README.md#open-questions))                              | **Choose another material**                                                  |
| **Needs something first**, to solve | The spot can work once something is added, cleared or changed     | "This won't hold. Timber reaches 5 m, and this gap is 6 m."                                               | **Add posts** · **Add a wall** · **Make it narrower**                        |
|                                     |                                                                   | "A tree is in the way."                                                                                   | **Clear the tree** · **Move the wall** · **Leave a gap**                     |
|                                     |                                                                   | "Something's in the way." (found only when someone tried to fit it)                                       | **Move this part** · **Leave a gap**                                         |
|                                     |                                                                   | "This would leave no way out of here."                                                                    | **Add a door** · **Leave this bay open** · **Seal it off**                   |
| **Can't go here**                   | It won't work in this spot or at this size. Move it or change it. | "The water is too deep here."                                                                             | **Move it back**                                                             |
|                                     |                                                                   | "The door doesn't fit. It needs 0.9 m, and this bay is 0.7 m."                                            | **Move it to the next bay** · **Make the wall longer** · **Delete the door** |
|                                     |                                                                   | "Someone looks after this building. Ask them first." ([CON-Q04](README.md#open-questions))                | **Move it clear**                                                            |
|                                     |                                                                   | "This would close the road. Leave a way through." ([CON-Q04](README.md#open-questions))                   | **Move it back** · **Put a gateway here**                                    |
| **Not checked**                     | There is no answer yet                                            | "You haven't seen this ground yet." · "Checking…" · "Connection lost. You can keep looking at your plan." | None. It checks itself when it can.                                          |

- **"In the way" and "won't hold" are always different messages**, because the first is about space and the second about support.
- **One reason is shown at a time**, with "2 more" to open the rest. The order is: the place itself, something in the way, ground, support, a way out, then method, tools and materials. Nobody should fetch thatch for a roof that can't stand there.
- **Waiting parts appear quietly.** A new roof always waits for its walls, so the plan doesn't list it as a problem.
- **A fix changes only the plan.** You see it before you accept it, and you can undo it.
- **Notes are not refusals.** "No way in yet", "Rain would come in here" and "The bed can't be reached" never stop work. The last part that would close a space is different: it is refused under [A way out](building-work.md#a-way-out).
- **Seal it off** marks a part as a deliberate closing, such as a walled-up doorway. The rule is applied when the part is fitted. The builder must first have looked over the whole space. Goods or a body they have seen there can be sealed in once they confirm it. If a person, an animal or anything unseen is inside, the answer is only "Something's in the way." [The full rule](building-work.md#a-way-out).
- **Checks don't tell secrets.** While you draw, the plan checks only what your character already knows, so drawing over a place never finds a hidden chest, cellar or person. Anything else in the way matters only [when a part is fitted](building-work.md#people-and-things-in-the-way) or ground is dug, by someone who is there. The answer then is only "Something's in the way." People and animals you can see aren't checked while you draw either, because they move.

The two messages marked CON-Q04 belong to stated rules of the bundled world. They apply until the project owner decides whether to keep them. Another world may drop them.

**Everything is checked again when a part is fitted**, because the world may have changed. If Tavin parked a cart there meanwhile, the step stops and says so. A part that has been fitted never fails later without a new cause.

## Changing your mind

**Undo** and **Redo** cover changes to the plan, one whole action at a time. A complete drag is one action, and so is a one-click fix. You can undo until you leave the world. The plan itself stays.

**Undo never touches finished work.** Real parts are changed by [taking them down](changing-and-repairing.md#take-down). For example, Mara draws a room of 12 bays, fits three and then undoes the drawing. The nine unbuilt outlines disappear and the three real bays stand: "3 finished bays stay. Take them down if you don't want them."

You can change a plan while people build from it. A step already under way finishes. A load being carried for a part that no longer exists is still ordinary material, and can be used for another part or set down at the site. Deleting a whole plan removes only outlines. Only someone who looks after the building can do it, and they first see who else has worked on the plan.

## Looking at the plan

You can look at the plan in the ordinary view, pulled back, raised, from inside or one story at a time. The view can move only a limited distance from the building site. **Your character stays where they are and can be hurt.** If they are attacked or hurt, the far view closes at once and the plan is kept.

**The view shows only what your character already knows.** Ground they have never seen is blank. Other people's rooms stay closed. A place they saw yesterday looks as it did yesterday. Nobody hidden is revealed. Whatever causes a refusal is shown, as long as the character may know of it.

**Cutting away** hides parts of the plan, and real parts the character knows, so you can see inside. It never shows who is behind them.

For example, Ada is indoors at night, planning a shed behind the house. The outlines are easy to read. The yard looks as Ada last saw it, and drawing lights nothing up. If someone is creeping across it, the plan gives no hint.

There is no straight-down drafting view, and very large works are planned a section at a time. How the raised view, stories and cutaway work in detail is open: [CON-N17](README.md#needs-design).

You can also ask of any spot in a plan [what it would be like](rooms-and-living.md#whats-this-place-like), for example "Rain would come in at the north corner: no roof section there."

## Materials list

The list covers every part not yet fitted, for the whole plan or for the parts you select. This is Mara's list for the 5 × 4 m example cottage in the bundled world, partway through hauling:

| Material                                                | Needed                    | At hand | Carried | Missing             |
| ------------------------------------------------------- | ------------------------- | ------- | ------- | ------------------- |
| Posts, beams and wall panels, with the door and shutter | 4 loads                   | 4       | 0       | 0                   |
| Roof frames and gable panels                            | 1 load                    | 0       | 0       | 1                   |
| Thatch                                                  | 3 loads                   | 0       | 1       | 2                   |
| **Total**                                               | **8 loads, or 3 by sled** | **4**   | **1**   | **3, or 1 by sled** |

- **Needed** can also be shown as counts, such as 12 posts.
- **At hand** is [stock near the site](building-work.md#loads-and-site-stock) that you can reach and may use. **Carried** is what you have on you.
- **Missing** is what remains. Where your character knows of more, the list says so: "Reeds by the ford, where you cut some yesterday." It never points to a source they don't know.
- **The list sets nothing aside.** If two plans count the same thatch, both show it until someone picks it up.
- Things your character knows to be someone else's, and things kept or treasured, are listed apart. They count only if you pick them by name.
- For changes to a standing building, the list also shows what taking parts down gives back.

How much material each part needs is still being designed: [CON-N03](README.md#needs-design).

## Planning together

People given the right to [change the plan](homes-and-settlements.md#caretakers-and-rights) can draw in it at the same time. Everyone sees each change as it is made, with the name of the person making it.

- **One person changes a part at a time.** While Tavin pulls a wall, that wall and the walls that move with it are Tavin's to change. Mara sees "Tavin is changing this wall" and can work anywhere else. The first to take hold has it. It is free again when they let go or lose their connection.
- **Undo affects only your own changes, and never removes what someone else has since built on.** Mara draws a wall and Tavin adds a window to it. When Mara presses Undo, nothing changes, and the plan says "Tavin has added a window here since, so this can't be undone." Mara can still delete the wall as a new change.
- **Taking a right back works at once.** A change not yet finished is dropped, and earlier ones stay in the plan.

NPCs who plan follow these rules too. [NPC builders](npc-builders.md#same-rules)

## Saved designs

A **saved design** is a plan kept to use again elsewhere. You can save your own plans, buildings you are a [caretaker](homes-and-settlements.md#caretakers-and-rights) of, and other buildings if a caretaker agrees. An NPC caretaker may agree or refuse.

| Kept                                                                    | Never kept                                            |
| ----------------------------------------------------------------------- | ----------------------------------------------------- |
| Shapes, sizes, kinds of part, materials and styles                      | People, or who lives there                            |
| Choices such as **Fit to the walls**, bay spacing and hand-placed posts | Goods, notes, names and labels                        |
| Doors, windows and planned furniture                                    | Keys, what opens a lock, or where the building stands |

A design holds only parts that the saver's character has seen. If Ada agrees to let Tavin save their house but has never shown Tavin the cellar, the cellar is simply absent.

**Placing a design makes an ordinary plan.** It is refitted to the new ground, and every change is shown before you accept. For example, Mara places a saved cottage on a gentle slope. The plan says: "The two front corner posts are 0.4 m longer. You haven't seen reeds near here. Choose a covering: turf, cloth or keep thatch." A material you can't get, or a method you don't know, is always named. The plan suggests a stand-in, and you choose. Nothing is swapped silently.

A design never changes when the original does, or the other way around. Sharing designs outside the world comes later: [CON-N11](README.md#needs-design).

## Asking in words

This comes [in a later stage](README.md#scope-and-stages). You will be able to describe a building, such as "a small house with two rooms and a porch facing the road", and get an ordinary plan that you can edit. It uses only kinds of part the world has. It starts no work and spends nothing. If it can't do something, it says what it left out: "This world has no glass, so the windows have shutters." How requests are understood is open: [CON-N15](README.md#needs-design).

## Controls and access

Whatever device someone uses, all of this must be possible:

- Do everything that dragging does with a keyboard, with on-screen buttons and with a controller. How a controller draws precisely is open: [CON-N07](README.md#needs-design).
- Type a length, height or angle. Typing is never required.
- **Lock and nudge:** fix an outline in place, then move it in small steps in any direction, including up, down and turning.
- Use every hold-down choice, such as moving only one wall or ignoring alignment, as an on-off switch instead.
- Go through a plan as a list of rooms, walls and parts, with each one's size, state and actions, so it can be read aloud.
- Change the preview colors, hide the control prompts and reduce motion without losing information.

Moving the view never places a part. A repeated press never places two parts in the same spot. Going back closes one thing at a time and never discards the plan.

## What happens when

| Situation                                                  | What happens                                                                                                                                                                                                                                       |
| ---------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A room is drawn over a tree or rock                        | The parts it blocks are marked. Choose to clear it as [ordinary work](site-work.md#what-site-work-can-do), move the room or leave a gap.                                                                                                           |
| A room is drawn over someone else's building               | The parts that touch it can't go there. In worlds with the [1 m rule](homes-and-settlements.md#neighbors), neither can parts that close to it (CON-Q04).                                                                                           |
| A room is drawn against or over your own building          | The plan offers to join them: one shared wall, or one larger room. If you refuse, parts that would stand inside existing parts can't go there.                                                                                                     |
| Two walls in one plan cross                                | The plan puts a post where they cross. The spaces stay separate rooms until you delete a wall between them.                                                                                                                                        |
| One side of a room is open, or ends at a cliff             | That is fine. Leave that wall out. The plan shows where rain or people can get in.                                                                                                                                                                 |
| Part of a plan lies past the edge of the world             | Those parts can't go there. The rest can be built.                                                                                                                                                                                                 |
| Part of a plan lies in water                               | Parts that stand on the bottom can't go where the water is too deep for the builder to stand. A deck held at both ends may pass over it.                                                                                                           |
| The world is made smaller                                  | Outlines past the new edge are marked **Can't go here** and kept.                                                                                                                                                                                  |
| A saved design is larger than the site                     | It is placed whole, with the parts that don't fit marked. Turn it, pull it smaller or delete parts. Nothing is cut off for you.                                                                                                                    |
| You delete the post between two 1.5 m bays                 | They become one 3 m gap with a beam across and no panel. No panel is that wide in the bundled world. If the beam can't reach, the plan says it won't hold. Putting the post back restores both bays.                                               |
| A stair's upper floor is raised                            | The stair refits. If it no longer fits the space, it is marked, and the plan offers another shape.                                                                                                                                                 |
| Two people draw in the same place, in separate plans       | Both plans are kept. The first real part fitted is there, and the other plan marks the clash once its owner has seen it or been told.                                                                                                              |
| The person who drew a plan leaves the group                | If anything is built, the plan stays with the building. If nothing is built, it stays with anyone else who looks after it. If nobody else does, it goes with its author.                                                                           |
| Someone loses the right to a plan while others are fitting | Finished work stays. That person's current step finishes, and their next one is refused. Everyone else keeps their own rights and carries on.                                                                                                      |
| The person who drew a plan dies                            | A plan for a standing building stays with the building. Anyone else who looks after the plan still has it. A player who [returns to life](../../worlds/base/player-death.md) keeps their plans and designs. An NPC's unshared plan ends with them. |
| The connection drops while drawing                         | The plan is kept up to the last completed change. A drag still under way is lost.                                                                                                                                                                  |
| The place can't hold as many parts as the plan has         | The plan says so before work begins. Nothing built is removed to make room. [How much can be built](homes-and-settlements.md#how-much-can-be-built)                                                                                                |
