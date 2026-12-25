# Construction limits

**Designed December 25, 2026. Every entry is Proposed.** The [proof of concept](../projects/construction-tech-design.md#proof-of-concept) already applies the wall, doorway and roof sizes in CON-L01, timber's reach in CON-L02, the 30 m planning view and the [starting bounds](../projects/construction-tech-design.md#bounds-for-stage-1). The [construction specification](../features/construction/README.md) owns the behavior and [Base-world construction](../worlds/base/construction.md) owns the bundled world's numbers. This page says what each limit protects, what it costs people, and what would justify changing it. The [light camp](editable-shelters.md) limits stay in force until the matching [stage](../features/construction/README.md#scope-and-stages) is delivered. Delivery is tracked in [CON01–CON09](../maintainers/construction.md).

"Bundled" means a value another world can change. "Every world" means it can't be turned off. All bundled numbers are starting values chosen for consistency with one another. None has been tried in play.

## CON-L01 — How far a part can stretch

**Proposed, bundled · Restrictiveness: Medium.** Wall bays run from 0.6 to 2.0 m and aim for 1.5 m. Walls are 1.0 to 3.5 m high for each story. Solid wall sections are 0.6 to 2.0 m long and up to 1.2 m high. Doorways are at least 0.9 by 2.1 m, and gateways at most 3.0 m wide. A door or window in a solid wall is at most 1.5 m wide. **Why:** a panel stretched without limit looks wrong and makes one part do the work of several. **At the edge:** the plan adds another post or section. A wall under 0.6 m is refused as too short. **Costs:** no single pane or plank wider than 2 m. **Revisit** after [CON-N13](../features/construction/README.md#needs-design) shows how each kind of part looks across its range.

## CON-L02 — How far materials reach and how high they carry

**Proposed, bundled · Restrictiveness: Medium.** Light poles reach 2.5 m, timber 5 m, a stone arch 6 m. Timber and log carry two more stories and a roof, stone five, cob one. [Full table](../worlds/base/construction.md#support). **Why:** a post has to matter, and materials have to differ. **At the edge:** the plan says the span won't hold and offers a row of posts, a wall, a narrower room or an arch. It never adds a post in the room by itself. **Costs:** halls wider than 5 m need posts or stone. **Revisit** if people are often refused rooms they'd expect to stand.

## CON-L03 — What the support rule leaves out

**Proposed, every world · Restrictiveness: Medium.** Exact weights, wind, shaking, nails and slow weakening are not considered. **Why:** people can't predict them, and a house would fail for reasons nobody can see. **Costs:** some buildings stand that wouldn't in life. **Revisit** only for a feature that needs one of them, such as storms.

## CON-L04 — One person for each part

**Proposed, every world · Restrictiveness: Liberal.** One person works on a part and the joints it touches. Others work on other parts of the same building at the same time. Two people may lift one heavy piece from stage 3. This replaces the light camp's one person for each building. **Why:** two people can't fit the same plank. **At the edge:** the second person is told who has it and offered the next ready part.

## CON-L05 — Working distance and materials nearby

**Proposed, bundled · Restrictiveness: Safe.** Materials within 20 m of the building site count as site stock. A part whose lowest fixing point is within 3.5 m above a standing place needs only a builder's ladder. Higher needs scaffolding. **Why:** materials shouldn't jump across the map, and a tower should look like work. **At the edge:** the plan says how many loads must be brought, or adds scaffolding that comes back whole. **Costs:** hauling. **Revisit** first if building feels like a chore. Loads and the sled wait for [CON-N03](../features/construction/README.md#needs-design); there is no carrying limit today.

## CON-L06 — Waiting for people and things in the way

**In the proof of concept, bundled distance and time, every-world rule · Restrictiveness: Safe.** Someone standing idle where a part goes walks out of its space by themselves, at most 3 m. A finished part waits up to 10 seconds for anyone or anything still there, then the step stops and says why. Nobody is ever pushed, crushed or sealed in, and a player who steers or gives an order is never overruled. **Why:** an idle bystander shouldn't hold up a house, and building must never move a person against their will.

## CON-L07 — A way out

**Proposed, every world · Restrictiveness: Safe.** A part that would leave a space with no way out is refused, whether or not anyone is inside. A door counts as a way out whatever lock or bar it has, and so does anything low enough to climb over (1.5 m in the bundled world). A deliberate **Seal it off** exists for a space the builder has looked over. It never closes in a person, an animal or anything the builder hasn't seen. **Why:** nobody may be trapped for good. **Costs:** closing a vault or a tomb takes one more choice. The refusal never says whether someone is there. After a full search, a refused Seal it off does show that something was missed, never what.

## CON-L08 — How much ground can be changed

**Proposed, bundled values · Restrictiveness: Safe.** Site work reaches 10 m from the thing it belongs to and 3 m up or down from the natural ground. A cellar is one story, 2.4 m deep. An edge over 1 m needs a slope or a retaining wall. **Why:** it keeps hillsides, roads and neighbors intact and keeps ordinary gathering the way to get stone. **At the edge:** the plan refuses the part that goes too far and keeps the rest. **Costs:** no tunnels, mines, deep moats or underground halls. **Revisit** with a design for underground places.

## CON-L09 — Ground under standing parts

**Proposed, every world; the 1 m distance is bundled · Restrictiveness: Safe.** Nobody, caretaker or not, can dig away the ground a standing part rests on. **Why:** the wall stands on it. There is no rule yet for a building that is dug out from below. **At the edge:** take the part down first, or give it a deeper footing.

## CON-L10 — Fastest way through a wall

**Proposed, bundled · Restrictiveness: Medium.** One person with the right tool needs at least 45 seconds for any solid part except a shutter (30 seconds). Stone takes 5 minutes, and stone piers 8. At most two people work on one part and take two thirds of the time. **Why:** someone who hears it needs time to arrive. **Costs:** a rescuer is as slow as a thief, except that a person with no way out at all gets through the weakest part around them within 60 seconds. **Revisit** with measured response times once [CON-N18](../features/construction/README.md#needs-design) makes breaking audible.

## CON-L11 — What is left after breaking, and what repair costs

**Proposed, bundled · Restrictiveness: Liberal.** Three quarters of a broken or fallen part's materials remain. Repair costs an eighth of a new part when Damaged and a quarter when Nearly broken. Careful taking down returns everything. **Why:** most materials should survive, yet care should be worth more than force. Repair must never cost more than smashing the part and fitting a new one, or people would smash. This replaces the light camp's return of about a third.

## CON-L12 — Fitting new parts near someone else's building

**Accepted by the project owner December 25, 2026 ([CON-Q04](../features/construction/README.md#answered-questions)), bundled, not built · Restrictiveness: Medium.** People who aren't allowed to build there can't fit new parts onto a building someone looks after, or fit parts or pile soil within 1 m of it if it has a roof or closes in a space. Fences and loose posts have no such distance. Anyone may prop, repair, put out a fire or clear rubble. **Why:** building against someone's door is the cheapest way to harm them. **Costs:** it has no physical cause and tells a stranger that somebody looks after the place.

## CON-L13 — Places kept clear

**Accepted by the project owner December 25, 2026 (CON-Q04), bundled, not built; the sizes are proposed · Restrictiveness: Safe.** The last way through a main road (3 m wide, 3.5 m high), shared door, spring, shared fire, grave, arrival place or marked resource spot can't be closed. Each lived-in building keeps a way out 1.5 m wide. The only bridge on a main road, or the only one to someone else's home that was there before it, can't be taken down carefully until another way stands. Gates anyone can open are fine when they leave that height clear. **Why:** everyone needs these. **Costs:** a town can't wall off its main road without a gate anyone can open.

## CON-L14 — Who can take parts down carefully

**Accepted by the project owner December 25, 2026 (CON-Q04), bundled, not built · Restrictiveness: Medium.** Only caretakers and people they allow take parts down at building pace and get everything back. Anyone else has to force them. An unkept building can be taken down by anyone. **Why:** otherwise a thief could dismantle a home silently and lose nothing.

## CON-L15 — Protection settings

**Open is the project owner's choice; the other values are proposed, bundled · Restrictiveness: Liberal, by choice.** The bundled world is **Open**. Any part can be broken at any time. **Safe while away** would start 10 minutes after the last person who [counts](../features/construction/damage-and-protection.md#protection-settings) goes away, and never during a break-in. **Why:** the project owner chose real causes, and on December 25, 2026 kept lone homes open as well, defended by [the characters who live there](#con-l22--a-character-who-defends-a-home-without-their-player) ([CON-Q01](../features/construction/README.md#answered-questions)). **Revisit** if people who live alone lose their homes often.

## CON-L16 — Harm from falling parts

**Decided by the project owner December 25, 2026; not built · Restrictiveness: Safe.** A heavy falling part can hurt a person badly but always leaves them some health. It never traps anyone and hurts each person once. Cloth, hide, thatch, wattle and poles hurt nobody. Until the [amounts](../features/construction/README.md#needs-design) are set, nothing that falls hurts anyone. **Why:** heavy building should feel heavy, and a roof shouldn't become a murder weapon. Upper floors, balconies, scaffolding and bridges wait for a rule about falling with them. A floor up to 1.5 m above the ground doesn't: whoever is on it comes down unhurt. **Revisit:** with [CON-N19](../features/construction/README.md#needs-design).

## CON-L17 — Changing one's mind

**Proposed, bundled values · Restrictiveness: Liberal.** At least the last 100 plan changes can be undone. A part someone fitted can be taken back by them within 10 minutes. **Why:** experimenting should be safe, and history shouldn't grow forever. **At the edge:** the oldest entry goes. Finished work is never undone by a button.

## CON-L18 — Planning at a distance

**Proposed, bundled · Restrictiveness: Safe.** The planning view reaches 30 m from the building site and shows only what the character already knows. **Why:** the view must not become a way to spy.

## CON-L19 — Unkept leftovers

**Proposed, bundled · Restrictiveness: Safe.** Fewer than 10 parts that cover and enclose nothing, untouched for 14 real days, become unkept. Anyone may use or clear them. **Why:** loose posts are the usual way to hold land and clutter it. **Costs:** a decorative ring of nine posts needs someone to return now and then, or a tenth part.

## CON-L20 — Upkeep and decay

**No limit (deliberate), bundled · Restrictiveness: Liberal.** Buildings don't wear out because time passes or people are away, and there is no fee. **Why:** the project owner's decision. **What still controls growth:** what a place can hold (below), and the rule that a home unused for 30 real days [can be asked for](../features/construction/homes-and-settlements.md#a-home-whose-owner-never-returns). The project owner chose the 30 days. The 14 days' notice and the 14 days to start building are proposed. A home nobody asks about stays forever. **Revisit** the 30 days if people log in only to keep a home.

## CON-L21 — Buildings each person may have

**No limit (deliberate), every world unless it chooses one · Restrictiveness: Liberal.** **Why:** a count per person punishes builders and is easily dodged with a second account. **What still controls growth:** what a place can hold.

## CON-L22 — A character who defends a home without their player

**Defending, and being hurt but never killed or robbed, are the project owner's decisions of December 25, 2026 ([CON-Q07](../features/construction/README.md#answered-questions)); the other bounds are proposed, bundled; not built · Restrictiveness: Safe for the absent player.** The character warns once, stays within 10 m of the building and never strikes someone who is down. Once knocked down, they are out for that break-in. They can't be killed or robbed, and their player returns with at least a quarter of full health. **Why:** the house needs a defender, and someone who isn't there shouldn't lose a life or belongings to a fight they couldn't play. **Costs:** the two sides don't risk the same. **At the edge:** the character fades out in 5 real seconds and the break-in goes on. **Revisit** the other bounds with [CON-N21](../features/construction/README.md#needs-design), when the fight itself is designed.

## Bounds not chosen yet

These all grow with play. Building without choosing them would be an unchecked growth problem, so each is **Too liberal until measured**. The stage 1 rows have [starting values](../projects/construction-tech-design.md#bounds-for-stage-1) that four [experiments](../projects/construction-tech-design.md#changes-to-test-alone-before-and-after) must confirm. [CON-N08](../features/construction/README.md#needs-design) sets the rest from measurements before the stage named. Whatever they turn out to be, people are told while planning, one person can't use up everyone's room, and nothing already built is removed to make room.

| What grows                                               | Set before |
| -------------------------------------------------------- | ---------- |
| Parts in one building                                    | Stage 1    |
| Parts within view and within one area                    | Stage 1    |
| Plans one person keeps, and parts in one plan            | Stage 1    |
| Checks running while someone drags a large plan          | Stage 1    |
| Parts that can give way in one collapse                  | Stage 1    |
| Changed ground and loose soil heaps in one area          | Stage 2    |
| People working at one site, and plans one person can see | Stage 3    |
| People with rights on one building                       | Stage 3    |
| Records of who built, changed or damaged what            | Stage 3    |
| Saved designs one person keeps                           | Stage 4    |

**Sizes still missing.** In stage 1 a beam and a roof section are as long as their bay, and a roof frame is as wide as its room, up to its material's reach. Props, floor sections and stairs have a reach but no smallest or largest size. [CON-N13](../features/construction/README.md#needs-design) must set them before stage 1, stage 2 and stage 4 in that order, and judge how all of them look.

## Maintained records

- [Specification](../features/construction/README.md) · [Technical design](../projects/construction-tech-design.md) · [Bundled values](../worlds/base/construction.md) · [Delivery tracker](../maintainers/construction.md) · [Tradeoffs](../features/construction/tradeoffs.md)
- Related inventories: [light camp](editable-shelters.md), [item and building workflows](item-and-building-workflows.md), [spatial](spatial.md), [hearing](hearing-and-speech.md)
- [How limits are recorded](README.md#entry-structure)
