# Trees, rocks and a changeable world — NRD

**Status: trees, loose rock, regrowth and low stone walls are built, December 25, 2026. What still has to be built or checked is open below.** NRD stands for natural resources and destruction. The [feature specification](../features/destructible-environment/README.md) owns behavior, and the [technical design](../projects/destructible-environment-tech-design.md) owns how it is built and what to do next. The [bundled world profile](../worlds/base/natural-resources.md) owns kinds, tools, times and amounts. [Limits](../limits/destructible-environment.md) records bounds. [DG38](needs-design.md#dg38--trees-rocks-and-a-changeable-world) places this among other design work.

**Read the [handoff](../projects/resources-and-crafting-tech-design.md#project-resync) first.** One line of work now continues this tracker and [RCR](resources-and-crafting.md) together: natural resources, where they occur and how people collect them.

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

- [x] Prepare a [technical design](../projects/destructible-environment-tech-design.md) for work, falling, results and regrowth that trees and loose rock share, with a contrasting second world.
- [x] Decide how changed trees and rocks are saved and sent, so every view agrees and a long absence costs little.
- [ ] Make standing trunks block walking, sight and arrows. This is [an experiment](../projects/destructible-environment-tech-design.md#experiments): [LA138](../limits/spatial.md#la138) allows 400 solid obstacles for each map, and South Ridge has 963 reachable trees plus 234 rock columns. [Low stone walls](../limits/destructible-environment.md#nrd-l21--200-sections-of-low-wall-in-one-world) don't use that allowance.

**Exit:** the design is reviewed, and the solid-trunk measurement accepts or rejects its approach.

## NRD02 — Wood and stone that fit the economy

- [x] Choose one gathering time for each material: [the shorter ones](../worlds/base/natural-resources.md#supply-against-use).
- [x] Use those times for every loose pile and patch.
- [x] Check that more frequent gathering doesn't slow the game ([NRD-X3](../projects/destructible-environment-tech-design.md#experiments)). Verified on Main (`nrd_x3_gather_perf` 6/6, December 26, 2026): 139 nonstop short-timer gathers kept full tick pacing (`1×` 16.94 vs 17.11 ms/game-s quiet; `8×` 2.10 vs 2.14 ms/game-s quiet; view p95 55.8 ms; +28.8 KB live view); kept on.
- [x] Compare the amounts with use on paper, for one person and for seven. [Supply and use](../research/natural-resources-and-destruction/supply-and-use.md) records the result. Trees, fuel, fiber and the berry speed keep their numbers.
- [ ] Measure what one person and a small group really use over several days of play. The saved worlds can't show it, because almost nobody gathered in them.
- [x] Check in play that every start can reach an axe from bare hands without entering a dangerous place. Verified on both Main (`0.79 h`, 12 m walked, 100 HP) and South Ridge (`0.73 h`, 12 m walked, 100 HP) in solo bare-hands runs (`balance_journey.mjs`), with full ladders reaching skysteel and erebite in 5–6 felled trees.
- [x] Bring Mike the two questions about [fish and stone](../features/destructible-environment/open-questions.md#decided). He chose fish that come back (NRD-Q20) and low stone walls (NRD-Q21) on December 25, 2026.
- [x] Compare South Ridge in the same way before it is used for lasting play. Audited on December 26, 2026 in [Supply and use](../research/natural-resources-and-destruction/supply-and-use.md#south-ridge-comparison-december-26-2026): trees (4.16×), stone (3.84×), ores/mines (1.5–2×), clay (1.6×) and RCR11 finds (2.2×) scaled strongly, while loose patches and wildlife sat inside the Main core; added 19 outer loose patches (berries, reeds/fiber, flint, branches, poles) and 2 southern river fishing reaches (`ridge_outer_supplies_ridge` 14/14, raising renewable food to ~14.8 people at +0 B view size). Outer wildlife remains to be added.

**Exit:** felling has a clear job beside loose gathering. Neither makes the other pointless.

## NRD03 — Trees that stand, fall and become wood

- [ ] Every tree in reach can be selected and shows its size and kind. Still to check: the 22 crooked riverside trees in a client packaged with their re-centered model.
- [x] One click fells it. The side, the unfinished cut, helpers, the last cut and the fall follow [Trees](../features/destructible-environment/trees.md) and [Situations](../features/destructible-environment/situations.md).
- [x] The trunk, branches and stump can be used, and what is left rots.
- [x] A player can swing the axe at a tree with the attack control.
- [x] The flint axe and the stone axe can be made.
- [x] Settle their numbers as weapons and against camp barriers (NRD-D4). `flint_axe` (6 edge, 0.70, 12/28 s; barrier 4 / 150 s), `stone_axe` (5 edge, 0.70, 14/30 s; barrier 3 / 165 s) and `stone_maul` (7 blunt, 0.65, 18/36 s; barrier 6 / 180 s) settled in `resources.yaml`, `construction.yaml` and the bundled world profile, verified live on a real server.
- [x] Building through a standing trunk is refused.

**Exit:** one person with no tools can make an axe, fell a chosen tree with one click without hitting the hut beside it, carry the poles home and build with them. Leaving, restarting and returning keeps every step.

## NRD04 — How it looks, sounds and handles

- [ ] A felled tree is gone at every distance and quality setting, after loading and after rejoining. Its stump, trunk and new growth appear in its place.
- [x] Everyone sees the same warning, fall and landing. The landing strip shows while the player cuts.
- [ ] Cut surfaces, fallen trees, stumps and growth for each kind, made through [asset workflows](../asset-workflow.md) (NRD-D2).
- [x] Work movements, chips, captions and the warning. Reduced motion holds a still pose without dust.
- [ ] Someone listens to the work sounds at a normal volume.
- [ ] Every body has the work movements. Characters put together from separate parts still stand while their tool moves.
- [ ] See the reason on screen when a cut stops by itself.

**Exit:** a new player can tell what can be cut, where it will fall and when to move, with the sound off and with the interface text hidden, in two separate tries.

## NRD05 — NPCs who cut, and people who care

- [ ] An NPC chooses a tree they can see, cuts it by the same rules and explains a stop when asked. The [choice is offered](../projects/destructible-environment-tech-design.md#npcs) and carried out. Still to check: what a real model chooses ([NRD-X2](../projects/destructible-environment-tech-design.md#experiments)), and the explanation.
- [ ] A request can name how many, where and what to leave. The NPC keeps to it.
- [ ] Planted, felled and repeatedly cut trees give people reasons for their beliefs. No hidden claim is revealed.
- [ ] A witness, a listener and someone away learn different things from the same fall.

**Exit:** an NPC supplies a real, limited amount of wood from trees that are then gone. A neighbor with a reason to mind can object. A neighbor without one carries on.

## NRD06 — Woods that come back

- [x] Stumps grow or rot by kind, and trees return where they stood. Growth follows world time, with or without anyone near.
- [x] Planting, coppicing and pulling up unwanted growth.
- [x] Growth waits near buildings and people by the [stated distances](../worlds/base/natural-resources.md#growing-times).
- [x] Berry, reed and fiber patches [refill to what they began with](../features/destructible-environment/regrowth-and-planting.md#other-plants), using the checks in [CS04](changing-supplies.md#cs04--depletion-and-renewal-with-a-finite-yield).
- [x] Fishing places [refill to what they began with](../features/destructible-environment/regrowth-and-planting.md#fish). Tools, casts and cooking keep their [current rules](../worlds/base/river-fishing.md). Exact numbers of fish stay hidden.

**Exit:** a cleared wood visibly recovers. The same place seen by two people, and after a restart, holds the same trees.

## NRD07 — Loose rock

- [x] Field stones, heavy stones and boulders can be broken into loose stones, and stay gone.
- [x] The maul can be made.
- [x] [Low stone walls](../features/destructible-environment/low-stone-walls.md) for players: marking a line, laying it section by section, slow crossing for people and animals, taking apart, and trunks that break them.
- [x] Their stones, and the rise of whoever crosses them.
- [ ] NPCs who build walls and take them apart for their own reasons.
- [ ] Sounds of laying and crossing, and a climbing movement for people and for each kind of animal that walks.

**Exit:** a player can clear a building site of stones and lay them as a wall round it. A wolf that comes at night is delayed by the wall and gets over it.

## NRD08 — Quarries

- [ ] Blocks come off open faces from the top. The new ledges and passes can be walked, seen through and remembered.
- [ ] Flint seams show at the face and leave clues downhill.

**Exit:** two groups can work one outcrop, open a new way through it and find that travelers begin to use it.

## NRD09 — Buildings and furniture

- [ ] Apply the shared rules to the [ND07](needs-design.md#nd07--editable-buildings-that-become-usable-homes) kit: visible strain, a warning before removal, staged collapse, repair and rubble.
- [ ] Add moving whole logs and stones (NRD-D9) if something uses them.
- Homes while their owners are offline: the [rule for each world](../features/destructible-environment/buildings-and-furniture.md#while-people-are-away), its protection and our own setting belong to a separate project since December 26, 2026.

**Exit:** a player can tell which post holds the roof, take the building down safely, and see a careless person fail to.

## NRD10 — Soil

- [ ] Test one dug and filled ditch in the installed Unreal version with two players: its shape, footing, routes, grass, shadows, saving and rejoining.
- [ ] If the test holds up, prepare the technical design and deliver digging, raising, leveling and slopes with their stated refusals.

**Exit:** a ditch and bank round a camp slows a visitor, and two people who left at different times remember it correctly. If the test fails, bring the result and the options to Mike before building anything else.

## NRD11 — Play and cost

- [ ] For each stage, play a complete job alone, with another person and with an NPC. Record how long it really takes and where people stop.
- [ ] Watch each [question to settle by playing](../features/destructible-environment/open-questions.md#questions-to-settle-by-playing).
- [x] Measure the busiest real wood, several trees falling together, two people cutting together, and a return after long growth (`nrd11_busy_wood` 7/7 Main + 6/6 South Ridge on December 26, 2026: 12-tree Main stand and 16-tree South Ridge stand stayed at 1.94–2.13 ms/game-s at 8× during shared cutting and overlapping falls, and cleared stands regrew cleanly into workable saplings after absence; larger multi-player crowds remain for group play). Follow the [verification rules](../../.agents/rules/verification.md).

**Exit:** the stage is worth using for its own sake, and its cost is known on the real maps.
