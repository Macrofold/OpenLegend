# Destructible environment — technical design

| Status      | Current progress                                                                                                     | Last updated |
| ----------- | -------------------------------------------------------------------------------------------------------------------- | ------------ |
| In progress | Stages 1 to 3 are built. The [tracker](../maintainers/destructible-environment.md) lists what is still open in them. | 2026-12-25   |

How trees, loose rock and refilling supplies are built. The [feature](../features/destructible-environment/README.md) says what players get. The [world profile](../worlds/base/natural-resources.md) owns every number and word of the bundled world. The [limits](../limits/destructible-environment.md) explain each restriction.

This design covers stages 1 to 3: felling, regrowth, loose rock and [low stone walls](#low-stone-walls). [Later stages](#later-stages) lists what is settled for quarries, buildings and soil, and what each still needs.

## Outcome

- A person can fell any reachable tree or break any reachable boulder. Everyone sees the same result, and it survives a restart.
- An untouched tree costs nothing to save, send or simulate.
- The engine knows no tree. It knows objects of authored **kinds** that take work, may fall, leave supplies, and may turn into other kinds.

## Constraints that shaped it

| Fact in today's code                                                                                                                                                                                | What follows                                                                                                               |
| --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| A map's trees and boulders are scenery: a public list of ID, look, place and size, sent once. Main holds 4,096 rows, the most it allows ([SP07](../limits/spatial.md#sp07--public-static-scenery)). | Keep that list unchanged. Store only the differences.                                                                      |
| Every entity a person can see enters NPC perception, saved placement and the player's view.                                                                                                         | A thousand trees must not become entities. Only a felled tree's trunk and branches do, because people gather from them.    |
| Each change to the built-structure scene copies its roots and rebuilds collision for the whole map. A map can hold 400 solid pieces ([LA138](../limits/spatial.md#la138)).                          | Standing trunks can't join that scene. Solid trunks are a separate [experiment](#experiments).                             |
| Ordinary supplies already have approach, gathering, claims, NPC knowledge and a client look.                                                                                                        | A trunk is an ordinary supply. No second gathering system.                                                                 |
| Time advances to exact deadlines. Nothing may tick over all objects or change on read ([contract](../save-and-load.md)).                                                                            | Falls, growth, refills and rot are saved deadlines in an ordered index. A long absence costs one step for each due change. |
| Every event reaches the minds of those who notice it.                                                                                                                                               | One event when work starts, one for the crack, one for the result. None for each blow.                                     |

## Parts

| Part                    | Owner                                                                                                 | Does                                                                                                                           |
| ----------------------- | ----------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| World rules             | `packages/domain/src/worlds/base/natural-resources.ts`                                                | Kinds, tools, times, amounts, growth and all wording. The only place that names a birch.                                       |
| Rule installation       | `packages/domain/src/world-composition.ts`, `apps/server/src/native-install-inputs.ts`                | Hands the rules to the game server, as fire care does                                                                          |
| Rules, state, geometry  | `native/simulation/src/scenery.rs`                                                                    | Checks the rules, finds an object's current kind, holds changed objects, answers “what does this strip touch?”                 |
| Scheduled rows          | `native/simulation/src/scheduled.rs`                                                                  | A small map of saved rows with an index of their next deadlines, and exact undo. Used by changed scenery and by supply clocks. |
| Refills and rot         | `native/simulation/src/supply_clock.rs`                                                               | When a supply gains a piece, and when a temporary one goes                                                                     |
| The command             | `native/simulation/src/commands/run/scenery.rs`                                                       | Prepares “work on this object”: tool, standing place, route, refusals                                                          |
| The work                | `native/simulation/src/movement/advance/scenery.rs`                                                   | Credits time to the object, checks the last cut, applies the result                                                            |
| Due changes             | `native/simulation/src/time/scenery.rs`                                                               | Runs landings, growth, refills and removals at their exact time                                                                |
| Changes to state        | `native/simulation/src/execution/scenery.rs`                                                          | The only code that writes changed scenery, supply clocks and products, inside the normal undo journal                          |
| Player choices and view | `native/game-server/src/player_http/actions/scenery.rs`, `native/game-server/src/player_view.rs`      | Offers, and the public list of changed objects                                                                                 |
| Client                  | `apps/unreal/Source/OpenLegend/Private/OpenLegendWorkables.cpp`, called from the scene and the player | Selecting trees and rocks, hiding the original, drawing what replaced it, the fall and the strip                               |

## World rules

One authored document, `base:natural-resources`, installed through the same path as `BASE_FIRE_CARE`. Rust reads it as `SceneryRules` and rejects it at startup if a reference is missing or a number is out of range. The two definitions, [in TypeScript](../../packages/domain/src/worlds/base/natural-resources.ts) and [in Rust](../../native/simulation/src/scenery.rs), hold the exact fields. Their shape:

| Part                                                | Holds                                                                                                                                                                                                                                                           |
| --------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `matches`                                           | For each scenery look, a list of `{ below, kind }` in rising height. An original object is the first kind whose `below` exceeds its height. Scenery that isn't listed, such as grass, has no work. Neither has an object whose foot is off the walkable ground. |
| `kinds`                                             | For each kind its `name`, its `look` when it isn't the original, its `work` and how it `grows`                                                                                                                                                                  |
| `work`                                              | The words, `seconds`, `tools` with their speeds, `bareHands`, `products`, the kind it `becomes`, and `falls` for what comes down                                                                                                                                |
| `refills`                                           | Which supplies come back, and the seconds for one piece                                                                                                                                                                                                         |
| `sliceSeconds`, `swingSeconds`, `swingRate`         | The longest step of steady work, and one [swing](#swinging-yourself)                                                                                                                                                                                            |
| `waitSeconds`, `clearOfStructures`, `clearOfBodies` | When growth waits, and for how long                                                                                                                                                                                                                             |
| `events`, `swung`, `category`, `refusals`           | The remaining words                                                                                                                                                                                                                                             |

- **`look: null`** draws nothing. Open ground and broken boulders use it.
- **`becomes` always names a kind**, so nothing needs a special “gone” case. A broken boulder becomes `cleared`, which has no work and no growth.
- **Planting is work.** Open ground is a kind whose work takes hands, 120 seconds and no tool, leaves nothing and becomes a seedling.
- **Growth spread** adds a fixed share of `spreadSeconds` for each place, taken from the original object's seed. It needs no saved randomness, and the same place always waits the same time.
- Kinds for each species and size are produced by one function from one table, so a number is written once.

### A second world

Floating coral uses the same document. Its kinds are `stalk`, `drifting` and `bare rock`. Cutting a stalk takes a knife, has `falls: null`, leaves a supply of lime and becomes `bare rock`, which grows back into a stalk. Coral that rises when cut needs a second motion beside `falls`. It would be a new optional block with its own strip and harm, and nothing else would change. The engine never compares a kind's name with a word.

## Saved state

Two world-level tables, written only when a row changes. Both use `ScheduledRows<T>`.

| Table and world field                   | A row holds                                                                                                                                                                |
| --------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `sim_scenery_changes`, `sceneryChanges` | `id` of the scenery object, `kind`, `original` (still drawn as the map made it), `work` done, `nextAt` or null, and while it falls `fall: { by, from, startsAt, landsAt }` |
| `sim_supply_clocks`, `supplyClocks`     | `id` of the supply entity, `nextAt` or null, and `capacity` for one that refills. Without a capacity the supply is temporary and is removed at `nextAt`                    |

`from` is where the cutter stood. The direction of the fall is from there to the foot, so it isn't saved twice.

- **Absent row:** the object is exactly as the map made it. `scenery::object` answers for both.
- **`ScheduledRows<T>`** keeps `BTreeMap<String, Arc<Row>>` and `BTreeSet<(Deadline, String)>`. `set` and `remove` return one inverse, and `next_deadline` and `next_due(at)` read the index. Due rows with the same time run in ID order. Each row reserves its own memory.
- **Undo:** `Undo::Scenery` and `Undo::SupplyClock` join the existing journal. The save step collects touched IDs from the journal and writes them with the helper that item offers already use.
- **A refilling supply has no row while it is full.** The first piece taken writes one, with the amount before that as its capacity. The row goes when the supply is full again, so starting worlds need nothing extra.
- The database schema number rises. Older development worlds are replaced under the [save policy](../../AGENTS.md#development-save-policy).

## The command

`work-scenery { targetId, manner }`. `targetId` is the scenery ID, which the public map already gives to everyone. `manner` is `steady`, `anyway` (“Cut down anyway”) or `swing` ([below](#swinging-yourself)).

1. **Kind and tool.** Look up the current kind. Refuse if it has no work or is falling. Choose the fastest usable tool the actor holds or carries. If none works, refuse with the kind's `needs`.
2. **Standing places.** Take eight points round the object, half a metre clear of it so that an arm, a tool and the spread foot of a thick trunk have room. Keep those with ground, from where the hand reaches it. Leave out a place where someone else stands or is about to work, because nobody walks round a person who stands still. If any is taken, also offer eight points one body farther out, still within reach. If every place is taken, keep the first eight, and the helper waits. For steady work on something that falls, compute each place's strip and drop the places whose strip [touches a building](#what-a-strip-touches). If none is left, refuse with “Every way it can fall, it would hit a building.”
3. **Clear places and routes.** One geometry question asks which places a body fits in. A second asks for routes to those, and `choose_work_route` picks the nearest, as other work does.
4. **Start.** Admit the action and emit its one start event.

The player's menu uses steps 1 and 2. A place that can't be walked to is found when the work is ordered.

## The work

The action holds `scenery_work: { target, kind, point, manner }`. It has no progress of its own.

- **Each step** adds `elapsed × hunger rate × tool speed` to the object's `work` and sets the action's remaining time to `(seconds − work) ÷ speed`. Every worker does the same, so helpers add up, and stopping loses nothing.
- **The next deadline** for a worker is the smaller of its remaining time and `sliceSeconds`. Two workers can therefore overshoot by at most one slice between them, and the surplus is dropped.
- **Hunger** uses the existing work rate for gathering.
- **When the kind has changed** under a worker, the action ends with the work's `finished` words.
- **The best tool is chosen again** at each step from what the actor carries, so giving away the axe slows or stops the work instead of breaking it.

The step that would reach `seconds` is checked before it is credited: the actor stands where the work was planned, the strip touches no building (for steady work), and the actor can't see a **person** in it. Seeing means within sight range with nothing solid between, whichever way they face. Animals don't hold it. A failure ends the action with its reason and leaves the object at most one step short, so the next click soon asks again.

Then one of two things happens in the same step:

- **No `falls`:** apply the [result](#the-result) now.
- **`falls`:** write `fall` with `startsAt = now + warningSeconds` and `landsAt = startsAt + fallSeconds`, set `nextAt = landsAt`, and emit one event that names who did it and what cracks.

### What a strip touches

The strip starts at the foot and runs away from the cutter for the object's height. The trunk part is `trunkWidth` wide. The crown part covers the upper half and is as wide as the object. Both are flat rectangles. A test against an upright box is a separating-axis test on four axes, with no provider call.

- **Buildings** are the map's authored solid pieces, every built piece in the structure scene, and hearths.
- **Bodies** come from the existing neighbor index, with a radius of the object's height, followed by the exact test.

Height is ignored: a person on a ledge above the strip counts as in it. That errs on the side of warning.

### Building beside a tree

Checking a site for a camp layout, a fence part or a hearth also tests every standing object that has `falls`, as a box `trunkWidth` wide and as tall as the tree. A tree in the way gives the refusal that the site already uses for an obstacle. Each check reads the map's whole list once.

## The result

One function, `execution/scenery.rs::settle_scenery`, is called by the last blow and by the landing:

1. For each product, create a supply entity: `kind: resource`, a revision, the authored amount and work time, and the look, turned to the direction of the fall. The first lies at the foot. Later ones lie to one side, so that a trunk or another pile never covers them. After a fall they lie beside the trunk, as far along it as the ground is open and level. If no side is open, they lie at the foot too.
2. Give each product a supply clock, which removes it when it is empty and, if it is temporary, when its time is up.
3. Set the kind to `becomes`, clear `work` and `fall`, set `original` to false, and set the growth deadline if that kind grows.

**Landing** emits its own event, without a culprit, and first harms each body still in the strip once, through `HealthChangeCursor`: the larger of the trunk and crown harm that touches it. A person's harm is capped at their health minus one, and someone already down takes none. People who have left the world aren't bodies in the index.

**Built pieces take no damage yet.** Breaking one needs its owner's record, a checked place for its materials and a save step that waits for both. All of that starts from a person's action today (`execution/structures/impact.rs`). A landing needs the same steps without an actor before a tree can break a fence.

## Due changes

One new last phase, `Phase::Scenery`, runs after item offers at each time boundary. It takes the earliest due row from either table until none is due:

- **Falling object:** land it.
- **Growing object:** if a built piece or hearth is within `clearOfStructures`, or a body within `clearOfBodies`, set `nextAt = now + waitSeconds`. Otherwise change its kind and set the next deadline.
- **Refilling supply:** add one piece. Set `nextAt` one period later, or remove the row when it is full.
- **Temporary supply:** remove the entity. While someone's action still names it, try again one slice later.

`take_from_supply` starts a refill clock that isn't running, and makes a temporary supply due at once when it is empty. Gathering, eating straight from a supply and fishing all take through it.

After a long absence, one patch owes at most `capacity` steps and one tree at most a few. Time still advances from deadline to deadline, as it does for everything else.

## What players receive

The full view and each patch gain `scenery`: the changed objects that no longer look like the map made them, or have a fresh cut, or are falling.

```ts
interface SceneryChangeView {
  id: string;
  name: string | null; // null when there is nothing to do
  original: boolean; // still drawn as the map made it
  look: { appearance: string; height: number; width: number } | null; // what stands there instead
  cut: 0 | 1 | 2 | 3; // quarters of the work done
  fall: { strip: FallStripView; startsAt: number; landsAt: number; warns: string } | null; // game seconds
}
```

- It is public, like the map. Everyone sees the same trees standing at every distance.
- A patch carries the whole list, and only when it changed. `cut` moves four times for each job, not for each blow.
- Supplies are ordinary entity rows. Their amounts keep today's visibility rules.

The map sent once also carries `workable`: for each scenery look, the names by height. A client can then name and select a tree without knowing any rule. A strip is a place, heading, length and two widths. A player's own action carries one as `fallStrip`, from where they stand, while they work on something that falls.

NPCs learn of a felled tree through the events they notice and the supplies they see. No tree enters their observation by itself.

## Player choices

`POST` actions with a scenery `targetId` return the choices for that object, from `player_http/actions/scenery.rs`: its work, its time with the best tool, and the reason if it can't be done. If all clear sides are missing, the ordinary choice is disabled with its reason and “Cut down anyway” appears as a second choice.

## Client

`OpenLegendWorkables.cpp` keeps one record for each tree or rock that `workable` names and that stands on walkable ground.

1. **Hide an original** by scaling its instances to nothing. The forest is never rebuilt for one tree, and the trunk's camera collision goes with it.
2. **Draw a separate part** for whatever is there instead: the forest's own model at the given height, the old-stump model for a stump, or a plain low shape if the build has neither. The same part stands in for an original while it falls.
3. **Fall:** turn that part about its foot onto its `strip`. It leans two degrees when it cracks and gathers speed from `startsAt` to `landsAt` on the world clock, so a client that joins late shows the correct angle. Reduced motion skips to the end.
4. **Show started work:** a band of axe cuts round a trunk, or pieces round a rock or stump. Both grow with `cut`.
5. **Select** the tree whose drawn wood the pointer hits. Otherwise test the pointer's ray against an upright cylinder for each record, so a thin trunk stays easy to point at. `workable` gives each kind's trunk thickness, which also places the hover ring, the chips and the sound at the bark. Leaves never take the pointer. A person, animal or object under the pointer comes first. A lying trunk is the exception: a nearer stump or tree wins, because the trunk would cover its own stump.
6. **Hover** shows the name and a ring on the ground. A left or right click opens the same menu that other things have.
7. **Strip:** outline `fallStrip` and every falling tree's `strip` on the ground. A player standing in a falling tree's strip is told `warns` once.

Supplies left by the work use the released branch, wood and stone models. [NRD-D2](../features/destructible-environment/open-questions.md#design-tasks) covers proper art.

## Swinging yourself

In attack mode with a melee weapon or no weapon, a click on a tree or rock sends `work-scenery` with `manner: swing`. It is the same work, limited to one stroke of `swingSeconds` at `swingRate` times the speed, with these differences:

- It starts only from within reach. A stray click in a fight must not walk someone off to a tree.
- Buildings and people in the strip don't hold the last cut.
- A stroke emits no start event. Thirty strokes would otherwise be thirty things for everyone nearby to notice.

Melee attacks can't carry this. They need a living target from preparation to recovery, and their contact is swept against bodies and the structure scene, where scenery has no shapes. A stroke therefore hurts nobody. Whoever is under the pointer is attacked instead.

## NPCs

An NPC who can see a standing tree that gives a supply they lack, and who carries a tool for it, is offered the nearest one as the same command. The offer names what the tree gives and how long the work takes. One offer covers everything its tree gives, so a wood adds at most one choice for each missing supply.

A supply is missing unless the NPC carries some, was just offered some to gather, or a tree that will leave it is already falling nearby. An NPC decides again before their own tree lands, and would otherwise start on the next one. Nobody who is already gathering, harvesting or working on a tree is offered one, so a long job and a short one can't keep replacing each other.

NPCs are offered steady work only, because it stops for buildings and people. A tree that would land on someone they can see is left out. Its last cut would be refused, and offering it again would repeat that at once, with a paid decision each time.

[Felling](../../native/simulation/src/capture/npc_candidates/felling.rs) is one more stage after the one that offers gathering. It uses the same choice text, plan step and response checks. It is an [experiment](#experiments).

## Tools and supplies in the world files

- New items and recipes are data: `flint_axe`, `stone_axe`, `stone_maul` and the pole-splitting recipe, in `packages/domain/src/worlds/base/config/first-playable/`. Axes join the list of cutting tools. Weapon and camp-barrier damage rows use the settled `NRD-D4` numbers in `resources.yaml` and `construction.yaml`.
- One gathering time for each material, in `packages/domain/src/worlds/base/resources.ts`.

## Low stone walls

A section is one of the [pieces that people place](resources-and-crafting-tech-design.md#1-pieces-that-people-place), like a workbench: the same command, materials, work and taking down. Its definition has `implementation: low-wall` and a `wall` block with the crossing pace, the thickness and what a broken one leaves. The camp barrier family was the other candidate. It brings posts, ties, partial damage and repair, which a stack of stones doesn't need.

| Part                                                                                                                                    | What it does for walls                                                                                                                       |
| --------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| [`hearth/wall.rs`](../../native/simulation/src/hearth/wall.rs)                                                                          | Holds all sections of a world as one unchanging set: their shapes for sight and shots, and the ground's prices with every section applied    |
| [`assembly/scene.rs`](../../native/simulation/src/assembly/scene.rs)                                                                    | Carries that set with the buildings, so sight, shots and the undo of a failed step treat both alike                                          |
| [`geometry/travel.rs`](../../native/simulation/src/geometry/travel.rs)                                                                  | A section multiplies the pace of its own square. `PhysicalState::travel` gives the current prices to movement, predictions and route quotes. |
| [`execution/hearth.rs`](../../native/simulation/src/execution/hearth.rs)                                                                | Prepares a new set whenever a section is finished, taken down or broken                                                                      |
| [`spatial.rs`](../../native/game-server/src/spatial.rs) and [`spatial/installed.rs`](../../native/game-server/src/spatial/installed.rs) | Physical answers use the set with the buildings. Each person's own routes use the buildings that they know and every wall.                   |
| [`recast/generator/columns.rs`](../../native/game-server/src/spatial/recast/generator/columns.rs)                                       | Walkable patches end where the price changes. A saved column therefore also remembers which of its squares were slowed.                      |
| `crossingPace` on a visible row                                                                                                         | The part of normal speed at which people cross this square. The client knows a wall by it, so it needs no list of wall kinds.                |
| [`OpenLegendWallBuild.cpp`](../../apps/unreal/Source/OpenLegend/Private/OpenLegendWallBuild.cpp)                                        | Marks a line in two clicks, says what it takes, and asks for one section after another                                                       |
| [`OpenLegendWallScene.cpp`](../../apps/unreal/Source/OpenLegend/Private/OpenLegendWallScene.cpp)                                        | Joins the visible sections, draws their stones, slows the player's own steps and lifts whoever crosses                                       |
| [`workshop.py`](../../apps/unreal/tools/workshop.py)                                                                                    | Models three half sections. Two of them make a straight piece, and four make a cross.                                                        |

- **One section for each whole square metre.** Its place is two whole numbers, so nothing stores which way it faces. The shape reaches toward the sections beside it. The server and the client work it out by the same rule: with one neighbor it runs straight through, with several it has an arm to each, and alone it runs east and west.
- **It never blocks a step.** Nobody can be walled in, no walkable ground disappears, and a wall can be laid beside someone who is asleep.
- **Its top is 5 cm lower for sight than it looks**, so that people see the wall itself from above and along its line.
- **A section can stand across the seam between two pieces of ground.** The map is cut into flat pieces a few metres wide. [`placement.rs`](../../native/game-server/src/spatial/placement.rs) judges all of them under the round footprint together, for walls, hearths and workshop pieces alike: they must cover it, and their heights must differ by no more than the definition allows. The builder still stands on the piece that holds the section's middle.
- **Order at a landing:** the harm to everyone in the strip is settled first, then sections break, then the tree leaves its supplies. A low wall shelters nobody from a trunk, so the order changes no result.
- **A line isn't saved.** The client asks for the next section when the last one is finished. If the player leaves, the work ends with the current section.
- **A blocked square is left out.** The client goes on with the next one, so a line can run up to a trunk and continue behind it. Any other refusal, such as too little stone, ends the line and says how much of it stands.

## Experiments

Each is separate from the rest, so it can be measured and dropped on its own.

| ID     | Change                                                       | Why it is uncertain                                                                                                                                                                  | Measure before and after                                                                                                                                                              | Keep it if                                                                        |
| ------ | ------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| NRD-X1 | Standing young, grown and old trunks block walking and sight | Routes, sight, animal movement and stances all read one collision scene with a 400-piece allowance. Dense woods could close paths or trap spawns.                                    | On both maps: time to build the scene, one route across the densest wood, one sight test, a server interval with everyone active. Every named place and animal range stays reachable. | No place is cut off, and an ordinary interval isn't measurably slower             |
| NRD-X2 | NPCs are offered felling                                     | Another choice in the prompt can change what NPCs decide and lengthen prompts.                                                                                                       | The same saved situations with and without the offer: which choices are made, prompt size, and whether anyone fells a tree they don't need                                            | NPCs still eat, rest and answer danger as before, and fell when they want wood    |
| NRD-X3 | The shorter gathering time for the older woodland patches    | People finish gathering about ten times sooner, so they make more decisions and events in an hour.                                                                                   | Decisions and events for each game day with the same people, before and after                                                                                                         | The rise stays within the ordinary budget of a running world                      |
| NRD-X4 | Low walls change the price of walking during play            | Until now the price of the ground was fixed when the world was made. Each finished section prepares the shapes of all walls and buildings again, and the walkable columns around it. | On Main: the time to finish a section with none and with hundreds standing, one route beside and across them, and an ordinary server interval.                                        | A finished section causes no pause a player would notice, and play keeps its pace |

NRD-X1's planned approach: a second collision index that holds only trunks as upright boxes, built once for each map and changed one entry at a time. Movement, sight and stance checks ask it after the structure scene. Route columns add the trunks of their own square only. Nothing copies the structure scene, and the 400-piece allowance stays for building.

NRD-X4 is built and switched on. To drop it, remove `base:low-stone-wall` from `construction.yaml`. A world without that piece prepares no wall set. One prepared set of prices is shared by everyone, and each person's known buildings are laid over it. Two people who know different buildings and plan routes in turn therefore prepare that layer again each time, so the check includes two such people.

Measured on the standard cloud worker on December 25, 2026, on Main, with every section in one camp and time running 8 times as fast. Full speed is 480 game seconds in each real second. The measurement is short, so a value can come out a little higher:

| Sections standing | Game seconds in each real second | Usual / slowest 5% of answers in a quiet minute | Answers while laying one more | One walk beside and across them |
| ----------------- | -------------------------------- | ----------------------------------------------- | ----------------------------- | ------------------------------- |
| 0                 | 480                              | 33 / 73 ms                                      | 23 / 79 ms                    | 0.4 s                           |
| 1                 | 479                              | 24 / 48 ms                                      | 28 / 78 ms                    | 0.4 s                           |
| 102               | 531                              | 73 / 146 ms                                     | 79 / 165 ms                   | 1.0 s                           |
| 200               | 308                              | 45 / 243 ms                                     | 52 / 262 ms                   | 1.5 s                           |
| 300               | 191                              | 58 / 283 ms                                     | 103 / 425 ms                  | 1.8 s                           |
| 400               | 217                              | 51 / 338 ms                                     | 59 / 377 ms                   | 2.1 s                           |
| 583               | 191                              | 71 / 342 ms                                     | 139 / 376 ms                  | 2.1 s                           |

A finished section causes no pause at any size. The pace falls because each section is one more thing that everybody nearby keeps noticing. Routes and shapes add little. Even the slowest row is 3 times faster than play at normal speed, so only fast-forward suffers. The experiment stays on with [at most 200 sections](../limits/destructible-environment.md#nrd-l21--200-sections-of-low-wall-in-one-world). To allow more, let people notice a standing wall once instead of again and again.

NRD-X2 is built and switched on. With a [scripted stand-in for the model](../verification/embodied-survival.md#tree-cutting-offered), the offer adds one line to an otherwise identical list and about 3% to the request. An NPC cut one tree, gathered from it and started no second. What a real model chooses still has to be measured. To drop it, remove the `Fell` step from the [list of choices](../../native/simulation/src/capture/npc_candidates/enumerate.rs).

**NRD-X3 result (December 26, 2026).** Measured on Main (`bare`, 6 residents and 19 animals active, `nrd_x3_gather_perf`: 6/6) comparing a quiet baseline against continuous nonstop gathering across short-timer supplies (stone 24 s, berries 30 s, raw fiber 36 s, wood 42 s; 139 continuous gathers in 27 real seconds):

| Condition                                      | Speed | Game s / real s | Wall ms / game s | `GET /api/view` p50 / p95 | Committed events / game day (per table) |
| ---------------------------------------------- | ----- | --------------: | ---------------: | ------------------------: | --------------------------------------: |
| Quiet baseline                                 | 1×    |            58.4 |           17.112 |             8.9 / 30.5 ms |                                    ~516 |
| Continuous rapid gathering (105.4 / game hour) | 1×    |            59.0 |           16.941 |             8.6 / 22.0 ms |                                  ~3,256 |
| Quiet baseline                                 | 8×    |           466.4 |            2.144 |             8.9 / 62.7 ms |                                    ~516 |
| Continuous rapid gathering (59.2 / game hour)  | 8×    |           476.5 |            2.099 |            33.3 / 55.8 ms |                                  ~3,256 |

Tick pacing showed zero regression at either 1× or 8×, and the live player view grew by only +28.8 KB across 139 uninterrupted gathers. Each gather adds ~2.0 committed events (~12–30 events/day per player under ordinary play of 6–15 gathers/day, negligible against ~516 quiet wildlife/resident events/day). **Kept on.**

**NRD11 busiest-wood, overlapping-falls and long-regrowth measurements (December 26, 2026).** Measured on Main (`full`, 2 live players, 12 trees within 10 m at `(53.0, 104.9)`, `nrd11_busy_wood_full`: 7/7) and South Ridge (`ridge`, 16 trees within 10 m at `(150.6, 1.5)`, `nrd11_busy_wood_ridge`: 6/6) at 8× speed:

- **Two-person shared felling (Main):** two cutters standing on the same side felled one 6.7 m grown broadleaf in 874.4 game s (including approach, crack and 120 s fall), leaving a single `Felled broadleaf tree` (8 poles), a single `Broadleaf tree branches` (4 wood) and the exact same `stump-broadleaf` in both views.
- **Simultaneous overlapping falls (Main):** two players felled adjacent 5.1 m birch and 6.5 m broadleaf trees concurrently (`sawFalling: true`) in 1,889 ms wall over 887.6 game s (**2.128 ms/game-s** at 8×, max `GET /api/view` 37.6 ms); clearing 3 trees in South Ridge's 16-tree stand ran at **1.944 ms/game-s** (3,344 ms over 1,720.2 game s).
- **Return after long regrowth (Main & South Ridge):** every felled stump persisted its 7-day regrowth row in `sim_scenery_changes`; advancing `nextAt` past due across the entire cleared stand regrew all 3 stumps on Main and all 3 on South Ridge cleanly into 2 m workable saplings on boot, with zero server errors. Larger crowds (>2 simultaneous cutters) remain untested.

## Order of work

Each step leaves a game that runs.

1. World rules in TypeScript, their installation, and the Rust types that read them.
2. `ScheduledRows`, both tables, saving and loading.
3. Supply clocks, the due phase and refills. _Berries, reeds and fish come back._
4. The command, the work, results without a fall. _Boulders break, saplings come down, stumps are dug out, trees are planted._
5. Falling and harm. _Trees fall._
6. Items, recipes and gathering times.
7. Player choices, the view and the patch.
8. The client.
9. Swinging yourself.
10. Low stone walls.
11. NRD-X1 to NRD-X4, each on its own.

## Checks

Automated suites are [paused](../../.agents/rules/verification.md#select-checks-for-the-task). Use a disposable world, `AI_BUDGET_USD=0`, and real commands:

1. Pick up stones, flint, wood and fiber. Make a flint axe. Fell a grown birch with one click. Two supplies and a stump appear, and the amounts match the profile.
2. Stop halfway, restart the server, and finish. The total time is unchanged.
3. Two people cut one tree. It takes about half as long and gives one set of supplies.
4. Stand a person in the strip. The work stops and says why. Fell it by swinging: they are hurt and keep at least one health. Repeat with one health left.
5. Fell a tree beside a fence from the clear side, then with “Cut down anyway” towards it.
6. Advance time: the stump grows through each size, a conifer's stump rots, a planted seedling appears at once, and growth waits beside a fence and goes on after the fence is gone.
7. Empty a berry patch and advance time. It refills to its starting amount and no further. Do the same with a fishing place.
8. Break a boulder. It stays gone after a restart.
9. Two connected players see the same stump, trunk and fall. A third who joins later sees the same.
10. Undo: force a failure inside the landing step in a debug build, and confirm that nothing changed.
11. Lay a line of wall with a corner. Walk over it and round it, and time both. Shoot an arrow at its foot and over its top. Take one section down, then drop a grown tree on the rest. Restart the server between two of these steps.

## Later stages

What is settled, and what each stage still needs before code.

- **Quarries.** Outcrop blocks fit the kinds table: work, products, `becomes`. Missing: the block's place in the walking surface and the terrain picture must change during play. Navigation can't gain ground today ([NRD-D6](../features/destructible-environment/open-questions.md#design-tasks)).
- **Buildings and furniture.** Wait for the building kit ([ND07](../maintainers/needs-design.md#nd07--editable-buildings-that-become-usable-homes)). Damage and salvage of camp barriers are the starting point.
- **Soil.** Waits for a test of changing ground in Unreal 5.9 (NRD-D8). Nothing is assumed about its format.

## Project resync

**Current state and next action.** Trees, regrowth, loose rock and low walls are built. The [shared handoff](resources-and-crafting-tech-design.md#project-resync) covers this project too: branch, kept files, learnings and what comes next. The [tracker](../maintainers/destructible-environment.md) has the open boxes.

**Learnings so far.**

- An earlier design had a notch, logs cut to length, seeds and woodland regions. They were dropped because each added saved state and a menu without adding a decision players would enjoy. The [tradeoffs](../features/destructible-environment/tradeoffs.md) keep the reasons.
- Making every tree an entity was rejected: visible entities feed NPC prompts, and Main alone would gain 231.
- Work progress belongs to the object. Progress on the action would need merging for helpers and copying on every stop.
- The [earlier felling experiment](procedural-landscapes-tech-design.md#a-physical-change) asked for one owner of a tree's removal in collision, sight, picture and results. Changed scenery is that owner.

**References in use.** [Feature](../features/destructible-environment/README.md), [profile](../worlds/base/natural-resources.md), [limits](../limits/destructible-environment.md), [engine and world boundaries](../engine-and-world-boundaries.md), [engineering context](../../.agents/rules/engineering-context.md).
