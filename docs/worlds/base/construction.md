# Base-world construction

**Designed December 25, 2026; nothing here is installed.** These are the bundled world's choices for [construction](../../features/construction/README.md): its materials, sizes, strengths, working times and customs. The feature pages own the behavior and are written for any world. This page owns the numbers. Another world can replace every value here.

**Every number on this page is a starting value to playtest.** They were chosen so the pieces agree with one another (a break-in takes longer than a neighbor needs to arrive, a cottage takes one sitting) and have not been tried in play. Times are real time at [normal speed](time.md#clock-and-fallback-horizon), where one real second is one game minute, unless a line says "real days".

The [light canopies and camp](editable-shelters.md) that can be built today keep their own values until this design is delivered. [What changes for them](#what-replaces-the-light-camps-values) is listed at the end.

## Materials

People compare materials by what each is good at. None is an upgrade of another. "Learned" marks methods people don't know at the start; see [what people start knowing](#what-people-start-knowing).

| Material                  | Used for                                       | Good at                                                             | Costs or limits                                                    | Learned |
| ------------------------- | ---------------------------------------------- | ------------------------------------------------------------------- | ------------------------------------------------------------------ | ------- |
| Light poles               | Posts, beams and roof frames of light shelters | Quick, light, found almost anywhere                                 | Short reach; hold only a [light roof](#support); burn              | No      |
| Cloth and hide            | Coverings, curtains, tents                     | Lightest; packs up; the thing itself can be worn or used afterwards | Keeps out rain and sight, not people; hardly dulls sound; burns    | No      |
| Reed or straw thatch      | Roof sections                                  | Warm, light, cheap                                                  | Burns easily                                                       | No      |
| Wattle and daub           | Panels                                         | Cheap, quick, fair warmth                                           | Easiest solid wall to force; burns                                 | No      |
| Turf                      | Low solid walls, roofs                         | Very warm, needs no trees                                           | Heavy; needs timber or stone beneath a turf roof                   | No      |
| Cob (earth and straw)     | Solid walls                                    | Warm, quiet, does not burn, uses soil from the site                 | Heavy; slow to raise; carries only one more story                  | No      |
| Rough stone               | Footings, low walls                            | Lasts, does not burn, keeps timber off wet ground                   | Heavy; footings are known by all, full walls are learned           | Partly  |
| Timber                    | Posts, beams, roof frames, stairs              | Longest reach for its weight; upper stories                         | Burns slowly; needs an axe or saw                                  | Yes     |
| Planks                    | Panels, floors, doors, shutters                | Tight, fairly quiet, light                                          | Burns; more work to make                                           | Yes     |
| Log                       | Solid walls                                    | Strong, warm, quick for its strength                                | Uses a lot of wood; burns slowly                                   | Yes     |
| Wood shingles             | Roof sections                                  | Light, long lasting                                                 | Burn                                                               | Yes     |
| Clay tile, slate          | Roof sections                                  | Don't burn                                                          | Heavy: need timber or stone beneath                                | Yes     |
| Stone walls, cut or rough | Solid walls, piers, arches, chimneys           | Hardest to force, quiet, tall, don't burn                           | Heaviest to haul; cold until heated; stand only on ground or stone | Yes     |
| Brick                     | Solid walls, infill, chimneys, arches          | As stone, in regular sizes; made where there is clay                | Must be fired first; heavy                                         | Yes     |

"Heavy" on this page means turf, cob, stone and brick walls. Logs count as timber. Warmth and burning are described in words because the [heat design](heat-and-materials.md) owns their numbers.

## Sizes

| Thing                                       | Value                                                                                                                        | At the edge                                                                                                 |
| ------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Wall bay                                    | Aims for 1.5 m; 0.6 m to 2.0 m allowed                                                                                       | Past 2.0 m the plan adds a post. Under 0.6 m the wall is refused as too short.                              |
| Bays in a wall                              | Length divided by 1.5, rounded to the nearest whole number (halves up), at least one; one more if any bay would exceed 2.0 m | [Worked examples](../../features/construction/parts-and-materials.md#sizes-and-bays)                        |
| Wall height, one story                      | 1.0 m to 3.5 m; 2.4 m unless changed                                                                                         | Taller needs another story or a second row of wall sections.                                                |
| Solid wall section                          | 0.6 m to 2.0 m long, up to 1.2 m high                                                                                        | A 2.4 m wall is two rows.                                                                                   |
| Doorway                                     | At least 0.9 m wide and 2.1 m high                                                                                           | Smaller is a window or gap, not a door.                                                                     |
| Gateway                                     | Up to 3.0 m wide, framed in timber or arched in stone                                                                        | Wider needs a post or pier in the middle.                                                                   |
| Opening a person can climb through          | At least 0.5 m by 0.6 m                                                                                                      | Smaller lets through light, sound, air and small things.                                                    |
| Wall, fence or sill a person can climb over | Up to 1.5 m, as with a [ditch](#site-work)                                                                                   | Higher ones close a space, so it needs [a way out](../../features/construction/building-work.md#a-way-out). |
| Drop that hurts nobody                      | Up to 1.5 m                                                                                                                  | An opening above a longer drop is not a way out.                                                            |
| Door or window in a solid wall              | Up to 1.5 m wide, within the length of one section                                                                           | Wider needs a gateway. Over a gap in cob or turf the plan adds a flat stone or a timber beam.               |
| Roof                                        | 45-degree slope and 0.3 m overhang unless changed                                                                            | Overhang is limited by [reach](#support).                                                                   |
| Two rooms nearly touching                   | Under 0.6 m apart the plan offers to join them                                                                               | Declining leaves the gap.                                                                                   |

## Planning

| Rule                                                        | Value                                                                                                                                                                                            |
| ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| How far the planning view reaches from the building site    | 30 m                                                                                                                                                                                             |
| How near someone must be to see an outline shared with them | 30 m                                                                                                                                                                                             |
| Plan changes that can be undone                             | At least the last 100                                                                                                                                                                            |
| **Keep bays at 1.5 m**, when switched on                    | As many 1.5 m bays as fit, and one odd bay for the rest. A rest under 0.6 m is added to the last 1.5 m, and that stretch is divided by the ordinary rule: a 5 m wall becomes 1.5, 1.5 and 2.0 m. |

## Support

| Material                                             | Longest distance between supports | Longest overhang | What it can carry above it                                                                                         |
| ---------------------------------------------------- | --------------------------------: | ---------------: | ------------------------------------------------------------------------------------------------------------------ |
| Light poles                                          |                             2.5 m |            0.5 m | Light coverings only (cloth, hide, reed, thatch), and the pole roof frames and wattle gable panels of a light roof |
| Timber                                               |                             5.0 m |            1.0 m | Two more stories and a roof                                                                                        |
| Roof coverings of any kind, and floor or deck boards |                             2.0 m |            0.3 m | A roof covering carries nothing. Boards carry people and goods.                                                    |
| Log wall                                             |             – (stands on its own) |            1.0 m | Two more stories and a roof                                                                                        |
| Cob or turf wall                                     |             – (stands on its own) |             None | Cob: one more story and a roof. Turf: a roof.                                                                      |
| Stone or brick, flat lintel                          |                             1.5 m |            0.3 m | The wall above it                                                                                                  |
| Stone or brick arch                                  |                             6.0 m |             None | Stone above it, or a road                                                                                          |
| Stone or brick wall                                  |             – (stands on its own) |            0.3 m | Five more stories and a roof                                                                                       |

A part that loses what holds it creaks and sags at once and falls after **5 seconds** unless it is propped or held again. **Three quarters** of its materials remain where it fell. What this means in play is in [holding up](../../features/construction/support-and-collapse.md).

## Work and loads

| Step                                                | Time for one person |
| --------------------------------------------------- | ------------------: |
| One framed wall bay (post, beam and panel together) |                 5 s |
| One roof frame with its gable panels                |                 5 s |
| One roof section                                    |                 4 s |
| One door                                            |                 4 s |
| One shutter                                         |                 3 s |
| One floor section                                   |                 3 s |
| One solid wall section                              |                 6 s |
| One flight of stairs                                |                 6 s |
| One bay of scaffolding, up or down                  |                 2 s |
| One footing, or one length of fence or railing      |                 4 s |
| One gate, hatch or ladder                           |                 4 s |
| One pier or arch section                            |                 6 s |
| One deck section                                    |                 3 s |
| One lock, bar, prop or smoke hole                   |                 3 s |
| One hearth, or one section of chimney               |                 6 s |
| A single post, beam or panel fitted by itself       |                 3 s |

| Hauling and helping                                                                           | Value                                                                                                                                                    |
| --------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| One hand load                                                                                 | Three wattle bays, or four roof frames with their gable panels, or two thatch roof sections, or two turf sections, or one section of cob, stone or brick |
| Sled                                                                                          | Three hand loads. Made from poles and cord, and everyone knows how. It arrives with stage 2.                                                             |
| The [example cottage](../../features/construction/parts-and-materials.md#the-example-cottage) | Eight hand loads or three by sled                                                                                                                        |
| Site stock                                                                                    | Materials within 20 m of the building site                                                                                                               |
| Reaching up                                                                                   | A part whose lowest fixing point is within 3.5 m above a place the builder can stand needs only a builder's ladder. Higher needs scaffolding.            |
| Heavy piece                                                                                   | Over 60 kg. Two people fit it in half the time. One person can always do it with a prop.                                                                 |
| Waiting for someone or something in the way                                                   | 10 s, then the step stops                                                                                                                                |
| Taking back a part you fitted yourself                                                        | Within 10 minutes, whoever else may take parts down                                                                                                      |
| Reminder that scaffolding is still up                                                         | One real hour after the work is done                                                                                                                     |

Cutting a part to size belongs to the step that fits it and adds no time. A kind of part missing from this table takes as long as the listed kind that does the same job.

A stone section really weighs far more than one person can carry. Counting it as one load is deliberate: it keeps stone the heavier choice (a cottage-sized stone wall is 24 loads against four in wattle) without making it a day's hauling. There is no limit today on what a person can carry, so every load here depends on [CON-N03](../../features/construction/README.md#needs-design).

**Targets to check in play, not promises:**

| Building        | One person, materials already on site | With three helpers | One person from bare ground, including planning, nearby gathering and hauling |
| --------------- | ------------------------------------- | ------------------ | ----------------------------------------------------------------------------- |
| Lean-to         | 1 to 2 minutes                        | Under a minute     | About 5 minutes                                                               |
| Example cottage | About 5 minutes                       | About 2 minutes    | One sitting of about 30 minutes                                               |
| Two-story house | About 12 minutes                      | About 4 minutes    | Several sittings                                                              |

Tools: poles, cloth, thatch, wattle and turf need only the cutting tool people already gather with. Timber, planks and logs need an axe or saw. Stone and brick need a hammer. Building doesn't use tools up. Injury and hunger don't slow building or digging, as with crafting today. Building uses energy like other work.

## Site work

| Rule                              | Value                                                                                               |
| --------------------------------- | --------------------------------------------------------------------------------------------------- |
| How near the thing it belongs to  | Within 10 m                                                                                         |
| How far from the natural ground   | At most 3 m down or up                                                                              |
| Cellar                            | One story, 2.4 m deep, under a building's own footprint                                             |
| One patch                         | 1 m by 1 m by 0.25 m of ground                                                                      |
| Time for one patch                | Digging: 2 s in soil, 6 s in stony ground. Bedrock can't be dug. Placing soil: 2 s.                 |
| Laying a path                     | 2 s for each square meter                                                                           |
| Tool                              | None for the first 0.25 m; a digging tool below that                                                |
| Edge that stands by itself        | Up to 1 m high. Higher needs a slope of 45 degrees or gentler, or a retaining wall.                 |
| Posts reaching down a slope       | Up to 1.5 m                                                                                         |
| Ground kept under a standing part | 1 m around its foot                                                                                 |
| Raised soil                       | Carries light and timber buildings at once. Heavy walls need a footing that reaches natural ground. |
| Climbing out of a ditch           | Up to 1.5 m deep without help; deeper by cutting a step                                             |

## Breaking and noise

Time for **one person with the right tool** to take a part from Intact to Broken:

| Part                                                                | Time                                                                    | Right tool           |
| ------------------------------------------------------------------- | ----------------------------------------------------------------------- | -------------------- |
| Cloth or hide                                                       | 3 s                                                                     | Any cutting edge     |
| Shutter, barred from inside                                         | 30 s                                                                    | Axe                  |
| Wattle panel, thatch roof section, light pole                       | 45 s                                                                    | Any cutting edge     |
| Plank door, not barred; shingle, tile or slate roof section         | 60 s                                                                    | Axe; hammer for tile |
| Plank panel or floor section                                        | 90 s                                                                    | Axe                  |
| Plank door, barred; turf section                                    | 2 min                                                                   | Axe; pick or spade   |
| Cob section                                                         | 2 min 30 s                                                              | Hammer or pick       |
| Log section; timber post, beam or roof frame                        | 3 min                                                                   | Axe                  |
| Iron-bound door, not barred                                         | 4 min                                                                   | Axe                  |
| Iron-bound door, barred                                             | 5 min                                                                   | Axe                  |
| Stone or brick wall section                                         | 5 min                                                                   | Hammer or pick       |
| Stone or brick pier or arch section                                 | 8 min                                                                   | Hammer or pick       |
| Half-height or lattice panel, gable panel, length of fence, railing | As a full panel of the same material: wattle or poles 45 s, planks 90 s | As that panel        |
| Gate or hatch                                                       | As a door of the same material                                          | Axe                  |
| Stairs, ladder, deck section                                        | Poles 45 s, timber or planks 90 s; stone steps 5 min                    | As that material     |
| Prop, scaffold bay                                                  | 45 s                                                                    | Any cutting edge     |
| Footing, pad, hearth, chimney section                               | As a wall section of the same material                                  | Hammer or pick       |
| Lock or bar                                                         | Not struck by itself. It goes with its door, gate or shutter.           | –                    |

- **The wrong tool, or a weapon:** twice as long, and a weapon used this way wears.
- **Bare hands:** cloth, thatch and wattle only, three times as long. Arrows, thrown stones and bites do nothing to a building.
- **Two people on one part:** two thirds of the time. A third person can't help with that part but can start on another.
- **Someone shut in behind a locked or barred door** forces it from inside in that door's ordinary time, even by hand.
- **Someone with no way out at all:** the weakest part around them gives within 60 s, whatever it is made of, even by hand.
- **What remains:** three quarters of the part's materials lie at the break.
- **Condition:** Damaged from the first real harm; Nearly broken with a quarter or less left.
- **Repair:** an eighth of a new part's materials when Damaged, a quarter when Nearly broken. Breaking a part and fitting a new one loses a quarter as well, so nobody saves anything by smashing what could be mended.
- **A bar** adds 1 minute to a door's time. A lock adds nothing: a door that is locked but not barred takes the unbarred time.

**Noise.** Breaking wood can be noticed to about 60 m outdoors by day and breaking stone to about 100 m. Breaking in wakes people asleep in the same building and may wake neighbors in range. Neither is true yet. Today no sound wakes a sleeper, and the [selected impact sounds](physical-sound.md#other-selected-producers) are not installed and would make a blow on wood about as loud as talking, noticeable to about 40 m. [CON-N18](../../features/construction/README.md#needs-design) owns closing that gap. It also owes the distances at night, the noise of cutting cloth and thatch, and how much sound each building material takes away.

**Why no solid part takes less than 45 seconds, apart from a shutter.** Someone who hears a break-in from 60 m away needs time to understand it and run there. A wall that falls sooner makes noise pointless as a defense. A shutter is quicker because an opening people can climb through is a known weak spot; a bar inside or a smaller window is the answer.

## Protection and neighbors

| Choice                                                                                                                    | This world                                                                                                                                                                                                                                                                                                                                      |
| ------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Who can break parts                                                                                                       | **Open:** anyone, at any time, including while the owner is away.                                                                                                                                                                                                                                                                               |
| [Characters who defend their home](../../features/construction/damage-and-protection.md#your-character-defends-your-home) | A player's character who is inside a building they live in or look after defends it, also while the player is out of the world. They wake at the first blow and are up 4 real seconds later. While the player is there, they start by themselves after 5 real seconds without an order. They turn back 10 m from the building.                  |
| What that character risks while the player is away                                                                        | Injury and being knocked down. Not death, not the loss of anything they carry, and never less than a quarter of full health on return. Provisional: [CON-Q07](../../features/construction/README.md#open-questions)                                                                                                                             |
| What people are told before joining and before building                                                                   | "Buildings here can be damaged while this world is running, even while you are away."                                                                                                                                                                                                                                                           |
| What people are told when they leave the world inside their home                                                          | "If someone breaks in, you'll wake and defend this home, even while you're away. You can be hurt, but not killed." They can turn it off there.                                                                                                                                                                                                  |
| New parts on or near a building someone else looks after                                                                  | Not onto it without a caretaker's agreement, and not within 1 m if it has a roof or closes in a space. Raised soil counts too. Anyone may prop, repair, put out a fire or clear rubble. This, the kept-clear places and careful taking down are the three [stated rules](../../features/construction/world-settings.md#the-three-stated-rules). |
| Kept-clear places                                                                                                         | Main roads and the bridges they cross: a way 3 m wide and 3.5 m high. The only bridge to someone else's home, if the home was there first. Each lived-in building: one way out 1.5 m wide to open ground. Also shared doors, springs, shared fires, graves, arrival places and marked resource spots.                                           |
| Who [lives in](../../features/construction/rooms-and-living.md#home) a building                                           | Starts after sleeping there on three of any seven nights in a row, with a caretaker's agreement. In an unkept building the sleeping is enough. Ends after 30 nights without sleeping there, or 30 real days out of the world. Nights when that person was out of the world are left out of the first two numbers.                               |
| Careful taking down at building pace                                                                                      | Caretakers and people they allow. Anyone else has to force the part.                                                                                                                                                                                                                                                                            |
| If a world chooses **Safe while away**                                                                                    | Starts 10 minutes after the last person who [counts](../../features/construction/damage-and-protection.md#protection-settings) goes away, never during a break-in or within 10 minutes after one                                                                                                                                                |
| If a world chooses **One way in**                                                                                         | One opening for each building in any 24 real hours while everyone who [counts](../../features/construction/damage-and-protection.md#protection-settings) is away; nothing load-bearing                                                                                                                                                          |
| Custom among the people here                                                                                              | They don't move into or strip a home only because its owner is away.                                                                                                                                                                                                                                                                            |

## Long absence

| Rule                                                | Value                                                                                                                                                                                                                                                                                                                                                                                                                     |
| --------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Wear, decay, rent or upkeep                         | None, however long someone is away                                                                                                                                                                                                                                                                                                                                                                                        |
| A plan with nothing built that nobody has opened    | After 90 real days it moves to the saved designs of everyone who looks after it. A building's plan never moves.                                                                                                                                                                                                                                                                                                           |
| A stray scatter of unfinished parts                 | Fewer than 10 parts that cover and enclose nothing, untouched for 14 real days, become [unkept](../../features/construction/homes-and-settlements.md#unkept-buildings)                                                                                                                                                                                                                                                    |
| A building whose last caretaker, an NPC, has died   | Offered to their household and heirs for 14 real days. If nobody accepts, it is unkept.                                                                                                                                                                                                                                                                                                                                   |
| A home whose owner never returns                    | After 30 real days unused, [someone can ask for the site](../../features/construction/homes-and-settlements.md#a-home-whose-owner-never-returns). Everyone with a right to it gets 14 real days' notice. One "Keep it" ends the matter for 30 real days. Otherwise the building is packed away whole for its owner, and the person who asked has 14 real days to fit a first part there. If nobody asks, nothing happens. |
| What a building remembers for **Rebuild as it was** | Its last three whole states                                                                                                                                                                                                                                                                                                                                                                                               |
| Notice before this world's building rules change    | At least 14 real days. A change that makes buildings easier to damage reaches a building once one of its caretakers has been told, or after 90 real days.                                                                                                                                                                                                                                                                 |
| Packing up a light shelter                          | At most 12 parts, all poles, cloth, hide, wattle or thatch, come down in one action and become one bundle.                                                                                                                                                                                                                                                                                                                |

## What people start knowing

Everyone can build with light poles, cloth and hide, thatch, wattle and daub, turf, cob and rough stone footings. Timber framing, planking, log walls, shingles, tiles, stone walls, brick and arches are learned by being shown the method, by helping to fit three such parts beside someone who knows it, or by working it out through invention. Anyone can draw any kind of part they have seen or been told about. The project owner agreed on December 25, 2026 that methods are learned. Until learning is designed ([CON-N02](../../features/construction/README.md#needs-design)), everyone knows every method the current stage offers. The list itself is a starting point to test in play.

## People and injuries

- **Heavy falling parts can hurt someone badly. They never kill or knock out a person, and trap nobody.** Heavy means any material except cloth, hide, thatch, wattle and poles. The warning comes 5 real seconds before. How much each part hurts isn't set, and until it is they hurt nobody ([CON-N19](../../features/construction/README.md#needs-design)). [The rule](../../features/construction/support-and-collapse.md#people-under-a-collapse)
- Someone standing on a floor or deck that breaks no more than 1.5 m above the ground comes down with it and is unhurt. There is no rule yet for a higher one. Walkable upper floors, balconies, scaffolding and bridges wait for it ([CON-N19](../../features/construction/README.md#needs-design)).
- A person who has left the world can't be hurt, moved, robbed or walled in. They take up no space and block no work meanwhile. The one exception is a character who gets up to defend their home, as above. They come back where they were. If something now stands there, if the space has been closed with no way out, or if it is inside someone else's building where they have no right to stay, they come back at the [nearest free spot outside](../../features/construction/damage-and-protection.md#building-used-to-harm-others).
- Being at home gives no healing, comfort score or shield. Being without one costs nothing.

## What replaces the light camp's values

Once construction is delivered, these [light camp](editable-shelters.md) rules are knowingly replaced. Until then they stay in force.

| Light camp today                                                                         | This design                                                                                                                |
| ---------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| One person at a time works on a building                                                 | One person for each part and the joints it touches                                                                         |
| Fixed sizes, four headings, one story, two bays or sixteen sections                      | Drawn sizes within the ranges above, any angle, stories by [stage](../../features/construction/README.md#scope-and-stages) |
| No digging or leveling                                                                   | [Site work](#site-work) around buildings                                                                                   |
| Only registered camp barriers can be damaged                                             | Every ordinary part, under the world's protection setting                                                                  |
| A wattle wall falls to a stone tool in about 12 real seconds                             | 45 seconds                                                                                                                 |
| Bare hands do nothing; cloth can't be struck                                             | Hands work on cloth, thatch and wattle, slowly; cloth gives in 3 seconds                                                   |
| Destroying a wall panel made from two poles and four fiber leaves one wood and one fiber | Three quarters of the materials remain                                                                                     |
| Inside bars only                                                                         | Bars first, then locks and keys                                                                                            |

## Maintained records

- [Construction specification](../../features/construction/README.md) · [Limits](../../limits/construction.md) · [Delivery tracker](../../maintainers/construction.md)
- [Light canopies and camp](editable-shelters.md) · [Heat and materials](heat-and-materials.md) · [Physical sound](physical-sound.md) · [Time](time.md) · [Lifecycle and protection](lifecycle-and-protection.md)
