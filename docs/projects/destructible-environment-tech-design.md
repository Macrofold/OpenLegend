# Destructible environment — technical design

| Status      | Current progress                                                                        | Last updated |
| ----------- | --------------------------------------------------------------------------------------- | ------------ |
| In progress | Designed. The [tracker](../maintainers/destructible-environment.md) says what is built. | 2026-12-25   |

How trees, loose rock and refilling supplies are built. The [feature](../features/destructible-environment/README.md) says what players get. The [world profile](../worlds/base/natural-resources.md) owns every number and word of the bundled world. The [limits](../limits/destructible-environment.md) explain each restriction.

This design covers stages 1 to 3: felling, regrowth and loose rock. [Later stages](#later-stages) lists what is settled for low stone walls, quarries, buildings and soil, and what each still needs.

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

| Part                    | Owner                                                                                                        | Does                                                                                                                           |
| ----------------------- | ------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------ |
| World rules             | `packages/domain/src/worlds/base/natural-resources.ts`                                                       | Kinds, tools, times, amounts, growth and all wording. The only place that names a birch.                                       |
| Rule installation       | `packages/domain/src/world-composition.ts`, `apps/server/src/native-install-inputs.ts`                       | Hands the rules to the game server, as fire care does                                                                          |
| Rules, state, geometry  | `native/simulation/src/scenery.rs`                                                                           | Checks the rules, finds an object's current kind, holds changed objects, answers “what does this strip touch?”                 |
| Scheduled rows          | `native/simulation/src/scheduled.rs`                                                                         | A small map of saved rows with an index of their next deadlines, and exact undo. Used by changed scenery and by supply clocks. |
| Refills and rot         | `native/simulation/src/supply_clock.rs`                                                                      | When a supply gains a piece, and when a temporary one goes                                                                     |
| The command             | `native/simulation/src/commands/run/scenery.rs`                                                              | Prepares “work on this object”: tool, standing place, route, refusals                                                          |
| The work                | `native/simulation/src/movement/advance/scenery.rs`                                                          | Credits time to the object, checks the last cut, applies the result                                                            |
| Due changes             | `native/simulation/src/time/scenery.rs`                                                                      | Runs landings, growth, refills and removals at their exact time                                                                |
| Changes to state        | `native/simulation/src/execution/scenery.rs`                                                                 | The only code that writes changed scenery, supply clocks, products and fall damage, inside the normal undo journal             |
| Player choices and view | `native/game-server/src/player_http/actions/scenery.rs`, `native/game-server/src/player_view.rs`             | Offers, and the public list of changed objects                                                                                 |
| Client                  | `apps/unreal/Source/OpenLegend/Private/OpenLegendScenery.cpp`, `OpenLegendScene.cpp`, `OpenLegendPlayer.cpp` | Selecting trees and rocks, hiding the original, drawing what replaced it, the fall and the strip                               |

## World rules

One authored document, `base:scenery-rules`, installed through the same path as `BASE_FIRE_CARE`. Rust reads it as `SceneryRules` and rejects it at startup if a reference is missing or a number isn't finite and positive.

```ts
interface SceneryRules {
  id: string;
  version: number;
  host: DefinitionPin; // which installed activity may offer the command
  sliceSeconds: number; // longest work credited in one step, 75
  waitSeconds: number; // how long blocked growth waits before it tries again
  clearOfStructures: number; // metres
  clearOfBodies: number;
  matches: { appearance: string; kinds: { below: number | null; kind: string }[] }[];
  kinds: Record<string, SceneryKind>;
  words: { category: string; force: string /* … refusals and shared phrases */ };
}

interface SceneryKind {
  name: string; // “grown birch”
  look: { appearance: string; height: number; width: number } | null;
  work: null | {
    label: string; // “Cut down”
    start: string; // “starts cutting down a grown birch.”
    done: string;
    seconds: number;
    speeds: Record<string, number>; // item ID → speed, 1 is the stated time
    bareHands: number | null;
    needs: string; // “You need an axe.”
    radius: number; // half the thickness people stand clear of
    height: number; // where the tool meets it
    products: {
      resource: string;
      name: string;
      appearance: string;
      quantity: number;
      workSeconds: number;
      keepSeconds: number | null;
    }[];
    becomes: string; // always a kind
    falls: null | {
      crack: string;
      land: string;
      warningSeconds: number;
      seconds: number;
      trunkWidth: number;
      trunkHarm: number;
      crownHarm: number;
      force: number;
      warningSound: number;
      landingSound: number;
    };
  };
  grows: null | { into: string; seconds: number; spreadSeconds: number };
}
```

- **`matches`** turns an original object into its first kind: the first entry whose `below` exceeds its height. Scenery with another appearance, such as grass, has no kind and can't be worked.
- **`look: null`** draws nothing. Cleared ground and broken boulders use it.
- **`becomes` always names a kind**, so nothing needs a special “gone” case. A broken boulder becomes `cleared`, which has no work and no growth.
- **Planting is work.** Open ground is a kind whose work takes hands, 120 seconds and no tool, leaves nothing and becomes a seedling.
- **Growth spread** adds a fixed share of `spreadSeconds` for each place, taken from the original object's seed. It needs no saved randomness, and the same place always waits the same time.
- Kinds for each species and size are produced by one function from one table, so a number is written once.

### A second world

Floating coral uses the same document. Its kinds are `stalk`, `drifting` and `bare rock`. Cutting a stalk takes a knife, has `falls: null`, leaves a supply of lime and becomes `bare rock`, which grows back into a stalk. Coral that rises when cut needs a second motion beside `falls`. It would be a new optional block with its own strip and harm, and nothing else would change. The engine never compares a kind's name with a word.

## Saved state

Two world-level tables, written only when a row changes. Both use `ScheduledRows<T>`.

| Table and world field                   | A row holds                                                                                                                                                                         |
| --------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `sim_scenery_changes`, `sceneryChanges` | `id` of the scenery object, `kind`, `original` (still drawn as the map made it), `work` done, `since`, `nextAt` or null, and while it falls `fall: { by, from, startsAt, landsAt }` |
| `sim_supply_clocks`, `supplyClocks`     | `id` of the supply entity, `nextAt` or null, and for a refilling one `capacity` and `seconds`. Without a capacity the supply is temporary and is removed at `nextAt`                |

`from` is where the cutter stood. The direction of the fall is from there to the foot, so it isn't saved twice.

- **Absent row:** the object is exactly as the map made it. `Scenery::kind_of(id)` answers for both.
- **`ScheduledRows<T>`** keeps `BTreeMap<String, Arc<Row>>` and `BTreeSet<(Deadline, String)>`. `set` and `remove` return one inverse, and `next_deadline` and `next_due(at)` read the index. Due rows with the same time run in ID order. Each row reserves its own memory.
- **Undo:** `Undo::Scenery` and `Undo::SupplyClock` join the existing journal. The save step collects touched IDs from the journal and writes them with the helper that item offers already use.
- **Starting worlds** author one supply clock for each berry, reed, fiber and fishing place, with its starting amount as the capacity and no deadline.
- The database schema number rises. Older development worlds are replaced under the [save policy](../../AGENTS.md#development-save-policy).

## The command

`work-scenery { targetId, force }`. `targetId` is the scenery ID. `force` is “Cut down anyway”.

The server resolves the ID against the public map. No contact token is needed, because the list of trees is already public. Preparation follows hearth placement, which also works at a point instead of an entity:

1. **Kind and tool.** Look up the current kind. Refuse if it has no work or is falling. Choose the fastest usable tool the actor holds or carries. If none works, refuse with the kind's `needs`.
2. **Support and sight.** Ask for the ground under the foot and one sight line from the actor's eyes to the working height.
3. **Standing places.** Ask for up to eight clear places round the trunk (`PlacementStances`, unchanged). For a kind that falls, compute each place's strip and drop the places whose strip [touches a building](#what-a-strip-touches). If all of them do, refuse with “Every way it can fall, it would hit a building”, unless `force` is set.
4. **Route.** `choose_work_route` picks the nearest of the remaining places, exactly as other work does. Someone already standing at a clear place starts there.
5. **Start.** Admit the action and emit its one start event.

The preview runs the same steps, so what the menu says is what will happen.

## The work

The action holds `scenery_work: { target, kind, point, force }`. It has no progress of its own.

- **Each step** adds `elapsed × hunger rate × tool speed` to the object's `work` and sets the action's remaining time to `(seconds − work) ÷ speed`. Every worker does the same, so helpers add up, and stopping loses nothing.
- **The next deadline** for a worker is the smaller of its remaining time and `sliceSeconds`. Two workers can therefore overshoot by at most one slice between them, and the surplus is dropped.
- **Hunger** uses the existing work rate for gathering.
- **When the kind has changed** under a worker, the action ends with “That tree is already down.”
- **The best tool is chosen again** at each step from what the actor carries, so giving away the axe slows or stops the work instead of breaking it.

When `work` reaches `seconds`, the finishing check runs once more: the place is still valid, the strip touches no building (unless forced), and the actor can't see a **person** in the strip. The sight test uses the same `sight` query as other observation. Animals don't hold it. A failure ends the action with its reason, and the object keeps `work = seconds`, so the next click needs only the last check.

Then one of two things happens in the same step:

- **No `falls`:** apply the [result](#the-result) now.
- **`falls`:** write `fall` with `startsAt = now + warningSeconds` and `landsAt = startsAt + seconds`, set `nextAt = landsAt`, and emit the crack.

### What a strip touches

The strip starts at the foot and runs away from the cutter for the object's height. The trunk part is `trunkWidth` wide. The crown part covers the upper half and is as wide as the object. Both are flat rectangles. A test against an upright box is a separating-axis test on four axes, with no provider call.

- **Buildings** are the map's authored solid pieces, except bare ground and rock, and every built piece in the structure scene.
- **Bodies** come from the existing neighbor index, with a radius of the object's height, followed by the exact test.

Height is ignored: a person on a ledge above the strip counts as in it. That errs on the side of warning.

## The result

One function, `execution/scenery.rs::settle`, is called by the last blow and by the landing:

1. Set the kind to `becomes`, clear `work` and `fall`, set `original` to false, and set the growth deadline if that kind grows.
2. For each product, create a supply entity: `kind: resource`, a revision, the authored amount and work time, and the look. It lies at the foot of the object, turned to the direction of the fall. Later products are set beside it, on the first of a few nearby points with ground at a similar height.
3. Give temporary products a supply clock.
4. Emit the result event.

**Landing** first harms bodies still in the strip, one each, through `HealthChangeCursor`: the larger of the trunk and crown harm that touches them. A person's harm is capped at their health minus one, and someone with one health or less, or already down, takes none. People who have left the world aren't bodies in the index. Then the object's force is spent on built pieces in the strip, nearest first, through the barrier damage owner.

## Due changes

One new last phase, `Phase::Scenery`, runs after item offers at each time boundary. It takes the earliest due row from either table until none is due:

- **Falling object:** land it.
- **Growing object:** if a built piece or hearth is within `clearOfStructures`, or a body within `clearOfBodies`, set `nextAt = now + waitSeconds`. Otherwise change its kind and set the next deadline.
- **Refilling supply:** add one piece. Set `nextAt` one period later, or to null when it is full.
- **Temporary supply:** remove the entity.

`debit_resource` starts a refill clock that isn't running, and makes a temporary supply due at once when it is empty. Fishing uses the same debit.

After a long absence, one patch owes at most `capacity` steps and one tree at most a few. Time still advances from deadline to deadline, as it does for everything else.

## What players receive

The full view and each patch gain `scenery`: the changed objects that no longer look like the map made them, or have a fresh cut, or are falling.

```ts
interface SceneryChangeView {
  id: string;
  look: { appearance: string; height: number; width: number } | null | 'original';
  cut: 0 | 1 | 2 | 3; // quarters of the work done
  fall: { heading: number; startsAt: number; landsAt: number } | null; // game seconds
}
```

- It is public, like the map. Everyone sees the same trees standing at every distance.
- A patch carries the whole list, and only when it changed. `cut` moves four times for each job, not for each blow.
- Supplies are ordinary entity rows. Their amounts keep today's visibility rules.

NPCs learn of a felled tree through the events they notice and the supplies they see. No tree enters their observation by itself.

## Player choices

`POST` actions with a scenery `targetId` return the choices for that object, from `player_http/actions/scenery.rs`: its work, its time with the best tool, and the reason if it can't be done. If all clear sides are missing, the ordinary choice is disabled with its reason and `force` appears as a second choice.

## Client

1. **Keep the ID.** `FSceneryPlacement` stores the server's scenery ID, and an index maps an ID to its instances: the visible one and the pointer one.
2. **Hide or move an original** by its instance transform. Never rebuild the whole forest for one tree.
3. **Draw a replacement** from `look`: `stump-…` appearances use the stump mesh, trees use the same meshes as the forest at the given height.
4. **Fall:** turn the original about its foot from upright to flat along `heading`, from `startsAt` to `landsAt`, on the world clock. A client that joins late shows the correct angle. Reduced motion skips to the end.
5. **Select:** a hit on a tree or boulder instance gives its ID. The selection opens the same menu as an entity.
6. **Strip:** while the player's own action works on an object that falls, outline the strip on the ground from the player's place.
7. New appearances for supplies: `felled-trunk`, `felled-branches`, `broken-stone`. Released stump, log and stone models are used first. See [NRD-D2](../features/destructible-environment/open-questions.md#design-tasks) for proper art.

## Swinging yourself

An ordinary strike with no target already turns the character and sweeps the weapon. When its contact time comes and it has hit no body or building, it checks the nearest workable object inside the sweep. If the weapon is one of the kind's tools, the object gains the strike's whole duration × speed × 1.5. The last swing applies the finishing step without holding for people. A weapon that can't work the kind reports `needs`.

## NPCs

An NPC who can see a workable object that falls, and carries a tool for it, is offered the nearest one of each supply they lack, as the same command. The offer names what it gives and how long it takes. It is limited to one object for each supply, so a wood doesn't flood the choice list. This waits for the change that offers ordinary gathering to NPCs, because today's NPCs are never offered the trunk they would make. See [experiments](#experiments).

## Tools and supplies in the world files

- New items and recipes are data: `flint_axe`, `stone_axe`, `stone_maul` and the pole-splitting recipe, in `packages/domain/src/worlds/base/config/first-playable/`. Axes join the list of cutting tools. Barrier damage gains their rows at the stone tool's values.
- One gathering time for each material replaces the four constants in `packages/domain/src/worlds/base/resources.ts`.

## Experiments

Each is separate from the rest, so it can be measured and dropped on its own.

| ID     | Change                                                       | Why it is uncertain                                                                                                                               | Measure before and after                                                                                                                                                              | Keep it if                                                                     |
| ------ | ------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| NRD-X1 | Standing young, grown and old trunks block walking and sight | Routes, sight, animal movement and stances all read one collision scene with a 400-piece allowance. Dense woods could close paths or trap spawns. | On both maps: time to build the scene, one route across the densest wood, one sight test, a server interval with everyone active. Every named place and animal range stays reachable. | No place is cut off, and an ordinary interval isn't measurably slower          |
| NRD-X2 | NPCs are offered felling                                     | Another choice in the prompt can change what NPCs decide and lengthen prompts.                                                                    | The same saved situations with and without the offer: which choices are made, prompt size, and whether anyone fells a tree they don't need                                            | NPCs still eat, rest and answer danger as before, and fell when they want wood |
| NRD-X3 | The shorter gathering time for the older woodland patches    | People finish gathering about ten times sooner, so they make more decisions and events in an hour.                                                | Decisions and events for each game day with the same people, before and after                                                                                                         | The rise stays within the ordinary budget of a running world                   |

NRD-X1's planned approach: a second collision index that holds only trunks as upright boxes, built once for each map and changed one entry at a time. Movement, sight and stance checks ask it after the structure scene. Route columns add the trunks of their own square only. Nothing copies the structure scene, and the 400-piece allowance stays for building.

## Order of work

Each step leaves a game that runs.

1. World rules in TypeScript, their installation, and the Rust types that read them.
2. `ScheduledRows`, both tables, saving and loading.
3. Supply clocks, the due phase, refills and starting rows. _Berries, reeds and fish come back._
4. The command, the work, results without a fall. _Boulders break, saplings come down, stumps are dug out, trees are planted._
5. Falling, harm and barrier damage. _Trees fall._
6. Items, recipes and gathering times.
7. Player choices, the view and the patch.
8. The client.
9. Swinging yourself.
10. NRD-X1, NRD-X2 and NRD-X3, each on its own.

## Checks

Automated suites are [paused](../../.agents/rules/verification.md#select-checks-for-the-task). Use a disposable world, `AI_BUDGET_USD=0`, and real commands:

1. Pick up stones, flint, wood and fiber. Make a flint axe. Fell a grown birch with one click. Two supplies and a stump appear, and the amounts match the profile.
2. Stop halfway, restart the server, and finish. The total time is unchanged.
3. Two people cut one tree. It takes about half as long and gives one set of supplies.
4. Stand a person in the strip. The work stops and names them. Fell it by swinging: they are hurt and keep at least one health. Repeat with one health left.
5. Fell a tree beside a fence from the clear side, then with “Cut down anyway” towards it.
6. Advance time: the stump grows through each size, a conifer's stump rots, a planted seedling appears at once, and growth waits beside a fence and goes on after the fence is gone.
7. Empty a berry patch and advance time. It refills to its starting amount and no further. Do the same with a fishing place.
8. Break a boulder. It stays gone after a restart.
9. Two connected players see the same stump, trunk and fall. A third who joins later sees the same.
10. Undo: force a failure inside the landing step in a debug build, and confirm that nothing changed.

## Later stages

What is settled, and what each stage still needs before code.

- **Low stone walls.** Each section is a solid piece with an integrity, taken apart or broken into its stones, and climbed instead of opened. They fit the camp barrier family's parts, damage and salvage. Missing: a section shape without posts, a line placement preview, and a climbing movement for people and animals that routes can plan. Sections count towards LA138.
- **Quarries.** Outcrop blocks fit the kinds table: work, products, `becomes`. Missing: the block's place in the walking surface and the terrain picture must change during play. Navigation can't gain ground today ([NRD-D6](../features/destructible-environment/open-questions.md#design-tasks)).
- **Buildings and furniture.** Wait for the building kit ([ND07](../maintainers/needs-design.md#nd07--editable-buildings-that-become-usable-homes)). Damage and salvage of camp barriers are the starting point.
- **Soil.** Waits for a test of changing ground in Unreal 5.9 (NRD-D8). Nothing is assumed about its format.

## Project resync

**Current state and next action.** See the [tracker](../maintainers/destructible-environment.md). Follow [Order of work](#order-of-work).

**Learnings so far.**

- An earlier design had a notch, logs cut to length, seeds and woodland regions. They were dropped because each added saved state and a menu without adding a decision players would enjoy. The [tradeoffs](../features/destructible-environment/tradeoffs.md) keep the reasons.
- Making every tree an entity was rejected: visible entities feed NPC prompts, and Main alone would gain 232.
- Work progress belongs to the object. Progress on the action would need merging for helpers and copying on every stop.
- The [earlier felling experiment](procedural-landscapes-tech-design.md#a-physical-change) asked for one owner of a tree's removal in collision, sight, picture and results. Changed scenery is that owner.

**References in use.** [Feature](../features/destructible-environment/README.md), [profile](../worlds/base/natural-resources.md), [limits](../limits/destructible-environment.md), [engine and world boundaries](../engine-and-world-boundaries.md), [engineering context](../../.agents/rules/engineering-context.md).
