# Construction — technical design

| Status      | Current progress                                                                                                                      | Last updated |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| In progress | Design written. A [proof of concept](#proof-of-concept) works in the game: draw one room, then build it in timber, wattle and thatch. | 2026-12-25   |

This page says how to build the [construction specification](../features/construction/README.md) in code. The specification owns what people experience. [Base-world construction](../worlds/base/construction.md) owns the numbers. This page covers stage 1 in enough detail to implement, and says where the later stages attach. Progress lives in [CON01–CON09](../maintainers/construction.md).

Parent design entry: [ND07](../maintainers/needs-design.md#nd07--editable-buildings-that-become-usable-homes).

## The idea in one paragraph

A building saves two things: **the plan someone drew** (walls and roofs, in whole centimeters) and **the real items fitted so far**. Everything else is worked out from those two by one function, `layout`. It turns a plan into an ordered list of places for parts, called **slots**. Each slot has a size, a position, what must be fitted before it, and which step of work it belongs to. Collision, rain cover, "what's next", the see-through plan, the finished look and save checks all read that same list. Nothing else computes geometry, so the plan on screen and the finished house can't disagree.

## Where it fits today

The [light camp](editable-shelters-tech-design.md) already does most of what a fitted part needs. Construction reuses these owners instead of adding a second set:

| Need                                                            | Existing owner                                                                                    | Reused as is?                                                                         |
| --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| A real item becomes part of a structure and comes back out      | `ItemLot.assembly_claim`, `Placement::Attached`, `install_boundary_part`, `reclaim_boundary_part` | Yes                                                                                   |
| Timed work: walk there, hold the materials, check again, finish | The `assemble` action, `BoundaryWork`, `prepare`, `check_boundary`, `finish_boundary_phase`       | Yes, with one more kind of plan                                                       |
| Nobody else edits the same thing meanwhile                      | `Edit { actor_id, invocation_id }` on the root                                                    | Yes for the proof of concept. [Per-part locks](#one-person-for-each-part) replace it. |
| Collision, sight, sound, paths, rain                            | `SpatialBlocker`, `Cover`, `StructureScene::after_edit`, `geography::edit`                        | Yes                                                                                   |
| What a person can see of a structure                            | `ObservedAssembly`                                                                                | One more variant                                                                      |
| Authored families, pinned by content                            | `assemblyFamilies`, `FamilyRules`                                                                 | One more family                                                                       |
| Undo of a failed turn, save and restore                         | `TopologyUndo`, the entity store                                                                  | Yes                                                                                   |

The light camp stays until [CON04](../maintainers/construction.md#con04--stage-1-live-in-it-and-change-it) replaces it. Until then both exist. The Build menu lists the timber house first, with **Draw one on the ground**, **Go back to your plan** and **Carry on with the nearest one**, and the camp's controls under it.

## Data

### The plan

`native/simulation/src/assembly/building/plan.rs`. Whole centimeters keep saved values exact and comparable.

```rust
pub struct DrawnPlan {
    pub height: u32,          // wall height, cm
    pub walls: Vec<Wall>,
    pub roofs: Vec<Roof>,
}
pub struct Wall { pub a: [i32; 2], pub b: [i32; 2], pub openings: Vec<Opening> }
pub struct Opening { pub bay: u16, pub kind: OpeningKind }   // door | window
pub struct Roof { pub min: [i32; 2], pub max: [i32; 2], pub ridge: Ridge } // along x | z
```

Coordinates are relative to the building site's origin, which is the root's saved position. `bay` counts from `a`. Later stages add fields here (story, wall kind, material per wall) and nowhere else.

### The building

One new variant of `Assembly` in `native/simulation/src/assembly.rs`:

```rust
Assembly::Building { family, request_id, revision, plan: DrawnPlan,
    parts: IndexMap<ItemId, BuildingPart>, active_edit, retired }
pub struct BuildingPart { pub item_id: String, pub role: BuildingRole, pub slot: String }
```

- **Planned parts aren't saved.** They are `layout(plan)` minus the slots already in `parts`.
- **Slot names come from geometry**, such as `post:0:0` or `bay:0:0:167:0`. Dragging a wall longer therefore keeps every fitted part whose place didn't move. A fitted part whose slot is no longer in the plan stays standing, as the [specification](../features/construction/planning.md) requires, and is drawn from its saved item placement.
- **`revision`** goes up by one with every change. A command names the revision it was made against and is refused if that has moved on.

### The layout

`native/simulation/src/assembly/building/layout.rs`, a pure function with no world access:

```rust
pub fn layout(plan: &DrawnPlan, rules: &BuildingRules) -> Result<Layout, PlanProblem>;
pub struct Layout { pub slots: IndexMap<String, Slot>, pub steps: Vec<Step> }
pub struct Slot {
    pub role: BuildingRole, pub frame: PartFrame,
    pub needs: Vec<Vec<usize>>,   // each inner list: at least one of these slots must stand
}
pub struct Step { pub id: String, pub kind: StepKind, pub slots: Vec<usize>, pub contacts: Vec<Contact> }
pub struct PartFrame {
    pub at: Point, pub along: Along, pub length: f64, pub height: f64, pub depth: f64,
    pub rise: [f64; 3],             // extra height at the start, middle and end
    pub opening: Option<[f64; 3]>,  // width, bottom and top of a doorway or window
}
```

`at` is the middle of the part's footprint at its base. A roof section slopes across `depth`; a gable and a roof frame rise along `length`. `contacts` are the points on the wall line a builder can work from.

It works in this order:

1. **Bays.** Split each wall at its ends and wherever another wall ends on it. Divide each stretch with the [bay rule](../worlds/base/construction.md#sizes).
2. **Frame.** One post at every distinct bay end, shared by all walls that meet there. One beam and one panel for each bay.
3. **Roof.** Divide the ridge direction with the same bay rule. One roof frame at each division, one roof section on each slope between neighboring frames, and gable panels at both ends.
4. **Supports.** A beam needs its two posts. A panel needs its beam. A roof frame needs a post or beam under each end. A roof section needs both frames.
5. **Steps.** A bay step holds its beam, its panel and both end posts. A frame step holds a roof frame, plus its gable panels at an end. A roof step holds one section. A step fits only the slots of its list that are still empty, which is how the first bay brings two posts and later ones bring one.

`PlanProblem` is the first thing wrong, as a short code such as `wall-too-short`, `room-too-wide`, `walls-cross`, `roofs-overlap` or `no-way-out`, with the wall or roof at fault. The words for each code belong to the authored family. A room with no door still returns its walls, so the player can see where to put one.

**`next_step`** picks what to do next from the ready steps: ground to roof, then nearest. A player who clicks a part names its step. `Keep building` names none.

### Materials

A part is one unit of one carried item. The family maps each role to an item definition (`roles`). This settles stage 1 of [CON-N03](../features/construction/README.md#needs-design): a part's cost doesn't change with its length. Sizes differ by at most the range in [CON-N13](../features/construction/README.md#needs-design), and cutting to fit is part of the step.

## Following one step from click to house

1. **Draw.** The client keeps the draft and draws four plain wall sheets at once. When the room is finished or changed it sends the plan to the preview read the camp already uses (`BoundaryPreview`).
2. **Check.** The server runs `layout`, then asks the spatial owner once whether every post has ground and every piece is clear. It returns each part's `PartFrame`, whether its step is ready, what is wrong in words, and the materials needed and carried. A bad spot is reported before missing materials, so nobody gathers everything for a place that never fits. Nothing is saved.
3. **Build.** The client sends a `construction` command with a `BoundaryPlan::Building`. A new site sends the plan. An existing one sends its contact, revision and optionally a step.
4. **Prepare.** `building::prepare` finds the step, picks the actor's own carried items, and returns the same prepared record the camp uses: work points, posts to check for ground, pieces to check for space, materials, seconds and label.
5. **Walk, work and finish.** The existing `assemble` action does this. `prepare` runs again at the end against the world as it then is. The items first chosen are reused, so the choice can't shift during work. Anyone standing in the space is [asked to leave](#making-room) as the work begins.
6. **Commit.** The first fitted step creates the root and saves the plan with it. All parts of the step go in, or none. `revision` goes up, then collision, paths, rain cover and remembered ground update once. The worker also learns the ground they just changed, even in the dark (`learn_from_work`). Routes use only walls a person knows about, so without this a builder at night walks into the wall they have just raised.
7. **See it.** Everyone in sight receives the new `ObservedAssembly::Building`. The builder's client also redraws what is still planned, and if `Keep building` is on, sends the next step.

<a id="making-room"></a>**People and animals in the way.** [The rule](../features/construction/building-work.md#people-and-things-in-the-way) · Distance and wait: `makingRoom` in `construction.yaml`

- **Who leaves.** When work on a step begins, `making_room.rs` looks up the bodies inside the pieces that will go up. For each idle person it asks the spatial owner for straight walks in eight directions, shortest first, and takes the first that is clear and free. The clock then gives that person an ordinary `move` command. A player's input or an NPC's next activity replaces it like any other walk. Nothing sets a position directly.
- **Waiting.** When the work time is up and something is still inside, the step stores a deadline (`waiting_until`) and gives itself a little more time, a fiftieth of the wait. Each look asks again, so someone who has just finished cooking leaves too. After the deadline the step fails with the ordinary message.
- **Starting never depends on people.** The command and the arrival check only refuse for solid things, bad ground and the builder's own body.
- **Wild animals** need nothing here. They run from anyone who [comes near](../worlds/base/animal-responses.md#people-coming-near), by the ordinary alarm. An animal at peace does one small lookup for close bodies and casts sight rays only when there is one.
- **Tame animals** don't exist yet. Whoever adds them lets `free_to_leave` include them, and leaves `wariness` out of their response profile.

`BoundaryPlan` becomes an enum of two plans, `Grounded` for the camp and `Building`. When CON04 removes the camp, rename it to `ConstructionPlan`.

## Engine and world

| Engine (any world)                                                                   | Bundled world                                                                                                                              |
| ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------ |
| The words "wall", "bay", "roof frame", the plan, `layout`, support, steps, readiness | Every size, reach, time, color and sentence                                                                                                |
| `implementation: framed-building`                                                    | The family `base:timber-house`, its items and starting stock, in `packages/domain/src/worlds/base/config/first-playable/construction.yaml` |

If a number or a sentence appears in Rust or C++, it is in the wrong place.

## What each person may see and do

- **Commands carry contacts, not entity IDs.** `resolve_plan` turns a contact and revision into the root only if that person currently observes it.
- **A draft goes only to its author, and checking it tells no secrets.** The answer may depend only on ground and solid things the author has already seen. Everything else is "Not checked", and people are never checked until a part is fitted. The proof of concept checks all solid things, as the camp's preview does today. [Step 9](#rest-of-stage-1) must close that gap.
- **Remaining planned parts** are returned to people who may build there, through the building catalogue. Others see only what stands.
- **NPC prompts** receive a building as its ordinary name and description. The part list isn't prompt text and must never be added to it. A 52-part house would otherwise cost more than the rest of a scene.

## Client

`apps/unreal/Source/OpenLegend/Private/`:

<a id="planning-in-the-client"></a>**Planning: `OpenLegendHouse.cpp`.** Drawing, the building panel and Keep building. It holds no building rules: it sends the plan and shows the answer. It keeps one drawn room, and learns where the bays are from the parts the server returns. Click-and-click and press-and-drag both draw, and the arrow keys with Enter do the same without a pointer. Keep building asks for the next step each time one finishes. It stops when the player walks, presses Stop, hides the plan, is interrupted, or runs out of something.

<a id="drawing-parts"></a>**Drawing parts: `OpenLegendHouseMesh.cpp`.** One function turns a part's frame and role into blocks. Fitted parts, planned parts and the stacks of unused materials on the ground all come from those blocks, so the plan shows exactly what will be built. A whole house is merged into two pictures, one below the eaves and one above, which keeps it to six draws however many parts it has. Collision is separate and unseen: one simple convex shape for each solid, because movement sweeps need one shape per component. A building is redrawn only when a step finishes.

**The plan effect: [`BuildingPlan.ush`](../../apps/unreal/tools/BuildingPlan.ush).** A see-through blue body, near-white edges and a slow band of light that travels up the walls. Ready parts are blue, the part to be fitted next is bright white, and a plan with a problem is amber with words beside it. Reduced motion stops the band. Choosing other colors ([planning](../features/construction/planning.md)) remains.

**Surfaces.** Timber, daubed wattle and thatch are Poly Haven scans (CC0), pinned by address and SHA-256 in `packages/domain/src/worlds/base/outdoor-art.json`. The packaging script fetches and checks them. They are placeholders until [AD10](../maintainers/art-direction.md#ad10--environment-approval-samples).

## Bounds for stage 1

These answer the stage 1 rows of [bounds not chosen yet](../limits/construction.md#bounds-not-chosen-yet). They are authored in the family's `limits`, not in the engine. All are starting values.

| Bound                                | Value | Why                                                                    |
| ------------------------------------ | ----: | ---------------------------------------------------------------------- |
| Parts in one building                |   240 | A 12 × 5 m house is 97 parts. Leaves room for inner walls and a porch. |
| Walls in one plan                    |    24 | Enough for several rooms.                                              |
| Longest wall                         |  12 m | Eight bays.                                                            |
| Roofs in one plan                    |     4 | Joined roofs wait for CON-N05.                                         |
| Drafts a client keeps                |     1 | Saved designs are stage 4.                                             |
| Plan checks in flight for one client |     1 | A new drag replaces the waiting one.                                   |

## Speed

| Work                | Cost                                                                      | Bound                                                              |
| ------------------- | ------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| `layout`            | Proportional to walls × walls, then parts                                 | 24 walls, 240 parts. Never run each frame or each simulation tick. |
| Plan check          | One layout and one spatial question                                       | One at a time, at most ten a second                                |
| One fitted step     | Rebuilds this building's shapes and the collision and path indexes once   | About 22 times for a cottage                                       |
| Sight of a building | The nearest point and six face centers of its outline, not a ray per part | See EX2                                                            |
| Observed record     | About 150 bytes a part, sent again only when `revision` changes           | See EX3                                                            |

### Changes to test alone, before and after

I'm not certain of these costs. Each is an experiment: measure the same scene with and without only that change, for speed and for correct results.

| ID      | Change                                                                               | Measure                                                                                                               | Keep it if                                                                                                                                |
| ------- | ------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| **EX1** | A 240-part building instead of a 96-part camp behind each collision and path rebuild | Time of the turn that fits a part, and a path query beside the building                                               | No turn takes longer than the current worst accepted one in [performance](../performance.md)                                              |
| **EX2** | Buildings are seen through a few outline points and not seven rays a piece           | Rays cast by ten people around the building. Also whether each one sees it when, and only when, some of it is in view | Fewer rays, and no wrong answer in the cases tried                                                                                        |
| **EX3** | The part list travels in the observed record                                         | Bytes sent to each observer while a house goes up                                                                     | Under the scene budget with eight observers. Otherwise send the plan and the list of fitted slots, and let the client ask for the layout. |
| **EX4** | Roof sections join the rain cover list, which compares every pair of covers          | Time to open a world and to fit a roof section with ten cottages                                                      | No visible pause. Otherwise compare only covers whose outlines overlap.                                                                   |

### Problems already solved that must not return

- **Prompt size and answer time.** Nothing here adds text to an NPC's prompt, a new model call or a new wait on one. Check that an NPC beside a finished house receives the same amount of scene text as beside the camp.
- **A saved scene with two overlapping roofs fails to load.** `validate_covers` refuses them. The plan check must therefore refuse a roof that overlaps another building's roof before any work starts.
- **Upright slanted panels break the remembered map.** `clip()` in `native/simulation/src/geography/observation.rs` divides by the panel's slope and fails for a vertical one. Upright parts are boxes until that is fixed, which must happen before walls at free angles.
- **Rebuilding the whole scene mesh on every update.** The client rebuilds one building's meshes only when its `revision` changes.

## Building it, step by step

Work through these in order. Each ends with something that compiles.

### Proof of concept

It draws one room, builds it part by part with real items, and keeps it in the save. Later steps extend these pieces:

| Piece                                      | Where                                                                                                                                                                                     |
| ------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Family, items and starting supplies        | `building:` in `construction.yaml` and `groundStocks` in `opening.yaml`, typed in `packages/domain/src/building-types.ts` and installed by `packages/domain/src/worlds/base/buildings.ts` |
| Plan, layout, shapes and checking one step | `native/simulation/src/assembly/building/`                                                                                                                                                |
| Fitting one step                           | `native/simulation/src/execution/structures/building.rs`                                                                                                                                  |
| Catalogue, plan check and what people see  | `native/game-server/src/player_http/construction.rs` and `player_scene/observed.rs`                                                                                                       |
| Drawing, panel, shapes and plan effect     | [Client](#client)                                                                                                                                                                         |

It leaves out, on purpose: a door leaf and shutter, changing a finished building, breaking it, building from materials lying nearby (they must be carried), more than one room at a time, free angles, and learning the method first.

### Rest of stage 1

8. **Place a plan without fitting anything.** Create the root with no parts. `RootShapes::prepare` already returns nothing for zero parts. Sight must treat it as visible only to people allowed to see the plan. Then a site survives leaving the game.
9. **Edit a saved plan, and check only what is known.** Send a new `DrawnPlan` with the expected revision. Fitted slots that still match stay. Undo is a client-side list of plans. Limit the plan check to places in the author's sight or [remembered map](../features/navigation/geography.md), and mark the rest "Not checked".
10. **Site stock.** Let `prepare` choose from loose items the actor may use within 20 m, and make fetching them part of the approach.
11. **Take down, swap, repair.** Reuse `Topology::Reclaim` and `Repair`. Before removing a part, walk `needs` to find what would lose support, and say so.
12. **Falling.** When a part goes, collect everything whose `needs` no longer hold. Save the list with a due time. Lower it after the warning through `retire_exhausted_parts`, which already leaves salvage.
13. **Condition and force.** Give the items integrity attributes and reuse the camp's damage owner with this family's values.
14. **Doors, shutters, bars.** One moving part in a panel's opening, reusing gate `open`, `close`, `bar` and `unbar`. Paths through it use the existing `Passage` record.
15. **Way out.** Flood outward from the enclosed space over the same path data. Doorways count, and so do windows large enough to climb through. Refuse the step that closes the last one.
16. **Free angles.** Fix `clip()` first. Then store a heading per wall and use upright `FinitePanel` pieces.
17. **Keep building on the server.** Store "continue" in `BoundaryWork` and prepare the next step when one finishes, so it survives a dropped connection and NPCs can use it. The proof of concept repeats from the client.
18. **Replace the camp.** Rebuild the starting camp and one cottage as `Building` data. Then delete the `Boundary` and `Shelter` variants, their families, screens and values together. Rename `BoundaryPlan`.

<a id="one-person-for-each-part"></a>**One person for each part.** Move `active_edit` from the root to a map of step → `Edit`. A step conflicts only with steps that share a slot. `revision` stays for the plan. Fitted parts are checked by slot, so two builders don't refuse each other.

## Where later stages attach

| Stage                             | Attaches to                                                                                                                                                     |
| --------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 2. Ground, raised floors, hearths | `DrawnPlan` gains floors and footings. Changed ground belongs to [SW17](../maintainers/spatial-world.md), and `prepare` asks it for ground height at each post. |
| 3. Together                       | Rights live beside the root, not in the plan. NPC builders send the same command. Protection is one check in the damage owner.                                  |
| 4. Bigger houses                  | A story number on walls, floors and roofs. `needs` already allows any part to rest on any other.                                                                |
| 5. Great works                    | New roles and slot rules inside `layout`.                                                                                                                       |

## Choices and tradeoffs

| Choice                               | Instead of                            | Why                                                                                                                                       |
| ------------------------------------ | ------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| Save the plan and work out the parts | Saving every planned part             | One owner, small saves, and editing keeps matching parts for free. The price is that changing the bay rule changes unbuilt plans.         |
| One Rust layout function             | A second copy in the client           | The picture and the building can't differ. The price is about a tenth of a second before exact parts appear. The local outline covers it. |
| Extend the camp's action             | A new kind of action                  | Walking, holding, interruption and saving already work and have been checked.                                                             |
| Parts are items                      | Parts are numbers inside the building | Taking down, damage, salvage and ownership already work on items.                                                                         |
| Boxes for upright parts              | Exact shapes                          | The gable's collision stops at half its height. Nobody can stand up there in stage 1.                                                     |

## Open

- <a id="final-look"></a>**Final look (a proposal, not approved).** Today's parts are [plain blocks drawn by code](#drawing-parts) with photo-scanned surfaces, and stand in for real art. No 3D model was made or generated for them. The proposal:
  - Make concept pictures of the example cottage first, in Higgsfield or another tool of the [art workflow](../../.agents/skills/openlegend-art/SKILL.md), so the project owner can choose the look.
  - Generate models only for fixed-size details, such as a door leaf, shutters, a carved beam end or a roof ornament.
  - Keep walls, roof frames and thatch drawn by code, with better surfaces and less regular timber to match the chosen picture. A generated house is one fixed object: it can't be drawn at any size, and its parts can't be swapped or broken one by one.
- **Loads (CON-N03).** Carrying is unlimited today, so a cottage can be hauled in one trip.
- **Controller drawing (CON-N07).** The proof of concept uses pointer and keyboard. Suggested for stage 1: the stick moves a corner in 0.25 m steps, one button fixes it, the other corner follows.
- **Planning view (CON-N17).** The proof of concept uses the ordinary camera. A raised view and cut-away walls remain. Indoors, the roof stays drawn and the character shows through it as an outline.
- **Level ground only.** Every post must stand on the same level surface. The starting clearing is one, 32 m by 26 m. Anywhere else the plan says "The ground isn't level here. Try a flatter spot." Posts that reach down a slope come with [stage 2](#where-later-stages-attach).
- **Destructible environment.** That [parallel design](../maintainers/construction.md#overlaps-with-the-destructible-environment-design) also wants parts to break and fall. Steps 11–13 should be built once and shared.

## Checking it

Automated test suites are [paused](../../.agents/rules/verification.md#select-checks-for-the-task). Until they return, check with a compile, a disposable world and the real client:

1. Draw rooms of 1.2, 2.2, 4, 5 and 5.5 m and compare the bays with the [worked examples](../features/construction/parts-and-materials.md#sizes-and-bays).
2. Build the 5 × 4 m cottage completely.
3. Interrupt a step by walking away. Nothing is lost, and Keep building carries on.
4. Run out of material in the middle. The message names what is missing.
5. Stand where a wall goes, idle, busy and steering. An idle person steps aside, a busy or steered one holds up the step for 10 seconds, and nobody is trapped or pushed.
6. Save, stop the server, start it and look again.
7. Walk in and out through the door, and fail to walk through each wall.

The proof of concept passed all seven. [Results and known gaps](../verification/construction.md)

## Maintained records

- **Implementation:** [CON01–CON09](../maintainers/construction.md)
- **Limits and constraints:** [construction limits](../limits/construction.md)
- **Related contract:** [specification](../features/construction/README.md), [bundled values](../worlds/base/construction.md), [light camp design](editable-shelters-tech-design.md)
