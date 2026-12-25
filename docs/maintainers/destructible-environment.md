# Trees, rocks and a changeable world — NRD

**Status: the behavior is specified, December 25, 2026. Technical design and implementation haven't started.** NRD stands for natural resources and destruction. The [feature specification](../features/destructible-environment/README.md) owns behavior. The [bundled world profile](../worlds/base/natural-resources.md) owns kinds, tools, times and amounts. [Limits](../limits/destructible-environment.md) records bounds. [DG38](needs-design.md#dg38--trees-rocks-and-a-changeable-world) places this among other design work. Writing the specification authorizes no runtime work.

Light camp barriers stay with [SH](editable-shelters.md), berry renewal with [CS](changing-supplies.md), fire with [HM](heat-and-materials.md), larger buildings with [ND07](needs-design.md#nd07--editable-buildings-that-become-usable-homes), map size with [SW](spatial-world.md) and tree artwork with [AD](art-direction.md).

## Order of work

| Task         | Stage in the specification | Waits for                                       |
| ------------ | -------------------------- | ----------------------------------------------- |
| NRD01, NRD02 | Before stage 1             | Nothing                                         |
| NRD03–NRD05  | 1. Felling trees           | NRD01, and NRD02 for final amounts              |
| NRD06        | 2. Regrowth and planting   | NRD03. Required before any world meant to last. |
| NRD07        | 3. Breaking loose rock     | NRD01, NRD03                                    |
| NRD08        | 4. Quarrying outcrops      | NRD07 and a design for changed walking surfaces |
| NRD09        | 5. Buildings and furniture | NRD01 and ND07                                  |
| NRD10        | 6. Shaping the ground      | Its own test in Unreal 5.9                      |
| NRD11        | Every stage                | The stage it checks                             |

## NRD01 — Technical design for shared rules and real trees

- [ ] Prepare a technical design for damage, support, results, warnings and evidence that trees use first and camp barriers already fit. Keep the shared part as small as trees need. Compare with a second world, as [the feature does](../features/destructible-environment/how-things-break.md#the-same-rules-in-another-world).
- [ ] Decide how a map holds about a thousand solid, cuttable trees now, and several thousand on the planned larger land. Leave room for [low stone walls](../limits/destructible-environment.md#nrd-l20--stone-walls-are-low-and-can-be-climbed), which add one solid thing for each metre. Today's [LA138](../limits/spatial.md#la138) allows 400 solid obstacles for each map, and South Ridge alone has 971 reachable trees plus 234 rock columns. [SP07](../limits/spatial.md#sp07--public-static-scenery) allows 12,288 scenery records, and South Ridge uses 12,263.
- [ ] Decide how standing, cut, falling, fallen, growing and planted trees are saved and sent, so every view agrees and a long absence costs little.
- [ ] Cover sight, sound, cover, routes, remembered ground, building space and the far view for each change.
- [ ] Reuse the constraints in the [earlier felling experiment](../projects/procedural-landscapes-tech-design.md#a-physical-change).

**Exit:** a reviewed design that names its owners, its order of work and the measurements that would reject it.

## NRD02 — Wood and stone that fit the economy

- [x] Choose one gathering time for each material: [the shorter ones](../worlds/base/natural-resources.md#supply-against-use).
- [ ] Use those times for every loose pile and patch, in the same change as felling. Check that more frequent gathering doesn't slow the game.
- [x] Compare the amounts with use on paper, for one person and for seven. [Supply and use](../research/natural-resources-and-destruction/supply-and-use.md) records the result. Trees, fuel, fiber and the berry speed keep their numbers.
- [ ] Measure what one person and a small group really use over several days of play. The saved worlds can't show it, because almost nobody gathered in them.
- [ ] Check in play that every start can reach an axe from bare hands without entering a dangerous place. On paper, every input can be picked up by hand, including those for the stone axe when the 48 loose flints are gone.
- [x] Bring Mike the two questions about [fish and stone](../features/destructible-environment/open-questions.md#decided). He chose fish that come back (NRD-Q20) and low stone walls (NRD-Q21) on December 25, 2026.
- [ ] Compare South Ridge in the same way before it is used for lasting play.

**Exit:** felling has a clear job beside loose gathering. Neither makes the other pointless.

## NRD03 — Trees that stand, fall and become wood

- [ ] Every tree in reach is real, can be inspected and has a size and kind that match its look. Young trees and larger are solid.
- [ ] Notch, new notch, finishing cut, unfinished cut, healing and where it falls follow [Trees](../features/destructible-environment/trees.md).
- [ ] The crack, lean, fall and landing follow the same path for everyone. Harm, knocked-down trees, structures, water, edges and piles match [Situations](../features/destructible-environment/situations.md).
- [ ] Trimming, lengths, poles, firewood, stumps and climbing over, with one click for the whole job.
- [ ] NPCs and animals step out of the strip at once when they notice the crack. It wakes sleepers in the strip.
- [ ] Add the flint axe and the stone axe, and settle their numbers as weapons and against camp barriers.
- [ ] Dead players can always return, even if trunks surround their fire. Update [player death](../worlds/base/player-death.md) with the rule.
- [ ] Older development worlds are replaced, not converted, under the [development save policy](../../AGENTS.md#development-save-policy).

**Exit:** one person with no tools can make an axe, fell a chosen tree with one click without hitting the hut beside it, carry the poles home and build with them. Leaving, restarting and returning keeps every step.

## NRD04 — How it looks, sounds and handles

- [ ] Cut surfaces, falling and fallen trees, logs and stumps for each kind and size, made through [asset workflows](../asset-workflow.md).
- [ ] Work movements, chips, sounds, captions and the warning.
- [ ] Controls for steady work, swinging yourself, cutting a new notch and marking several trees. No control or prompt for the fall direction. Keyboard, button and reduced-motion routes work.
- [ ] A cut tree is gone at every distance and quality setting, after loading and after rejoining.

**Exit:** a new player can tell what can be cut, where it will fall and when to move, with the sound off and with the interface text hidden, in two separate tries.

## NRD05 — NPCs who cut, and people who care

- [ ] An NPC chooses a tree they know, cuts it by the same rules, checks the landing and explains a stop when asked.
- [ ] A request can name how many, where and what to leave. The NPC keeps to it.
- [ ] Planted, fenced, notched, felled and repeatedly cut trees give people reasons for their beliefs. No hidden claim is revealed.
- [ ] A witness, a listener and someone away learn different things from the same fall.

**Exit:** an NPC supplies a real, limited amount of wood from trees that are then gone. A neighbor with a reason to mind can object. A neighbor without one carries on.

## NRD06 — Woods that come back

- [ ] Stumps sprout or rot by kind. Seeds come from living trees. Growth follows world time, with or without anyone near.
- [ ] Planting, digging up seedlings, coppicing and pulling up unwanted growth.
- [ ] Homes, paths and stored goods stay clear by the [stated distances](../worlds/base/natural-resources.md#growing-times), and a few posts can't stop a wood from returning.
- [ ] Berry, reed and fiber patches [refill to what they began with](../features/destructible-environment/regrowth-and-planting.md#other-plants), using the checks in [CS04](changing-supplies.md#cs04--depletion-and-renewal-with-a-finite-yield).
- [ ] Fishing places [refill to what they began with](../features/destructible-environment/regrowth-and-planting.md#fish). Tools, casts and cooking keep their [current rules](../worlds/base/river-fishing.md). Exact numbers of fish stay hidden.

**Exit:** a cleared wood visibly recovers from its edges. The same place seen by two people, and after a restart, holds the same trees.

## NRD07 — Loose rock

- [ ] Field stones, heavy stones and boulders are real, can be broken, and stay gone.
- [ ] The maul, cracks, aimed hits and tools that are too weak.
- [ ] [Low stone walls](../features/destructible-environment/low-stone-walls.md): marking a line with gaps, laying, climbing, taking apart, damage and repair, for players and NPCs. Animals climb them too.
- [ ] Their look, sounds and climbing movements for people and for each kind of animal that walks.

**Exit:** a player can clear a building site of stones and lay them as a wall round it. A wolf that comes at night is delayed by the wall and gets over it.

## NRD08 — Quarries

- [ ] Blocks come off open faces from the top. The new ledges and passes can be walked, seen through and remembered.
- [ ] Flint seams show at the face and leave clues downhill.

**Exit:** two groups can work one outcrop, open a new way through it and find that travelers begin to use it.

## NRD09 — Buildings and furniture

- [ ] Apply the shared rules to the [ND07](needs-design.md#nd07--editable-buildings-that-become-usable-homes) kit: visible strain, a warning before removal, staged collapse, repair and rubble.
- [ ] Add dragging, rolling and stacking whole logs and stones once something uses them.
- [ ] Each world has a rule for [homes while their owners are offline](../features/destructible-environment/buildings-and-furniture.md#while-people-are-away), shown before joining and before building. Offer the protected rule only after its design (NRD-D22). Before strangers share our own world, ask Mike for its setting (NRD-Q19).

**Exit:** a player can tell which post holds the roof, take the building down safely, and see a careless person fail to.

## NRD10 — Soil

- [ ] Test one dug and filled ditch in the installed Unreal version with two players: its shape, footing, routes, grass, shadows, saving and rejoining.
- [ ] If the test holds up, prepare the technical design and deliver digging, raising, leveling and slopes with their stated refusals.

**Exit:** a ditch and bank round a camp slows a visitor, and two people who left at different times remember it correctly. If the test fails, bring the result and the options to Mike before building anything else.

## NRD11 — Play and cost

- [ ] For each stage, play a complete job alone, with another person and with an NPC. Record how long it really takes and where people stop.
- [ ] Watch each [question to settle by playing](../features/destructible-environment/open-questions.md#questions-to-settle-by-playing).
- [ ] Measure the busiest real wood, several trees falling together, many people cutting, and a return after long growth. Follow the [verification rules](../../.agents/rules/verification.md).

**Exit:** the stage is worth using for its own sake, and its cost is known on the real maps.
