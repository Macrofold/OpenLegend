# Resources, metals and making things: technical design

| Status      | Current progress                                                                                                                                                                                             | Last updated |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------ |
| In progress | Stages 1 and 2 are built, and the lost mines come next. The [tracker](../maintainers/resources-and-crafting.md) says what is checked and what is left, and [Project resync](#project-resync) is the handoff. | 2026-12-26   |

This page says how stages 1 and 2 are built, and what is known about [the lost mines and further resources](#7-the-lost-mines-and-further-resources), for the [resources and crafting specification](../features/resources-and-crafting/README.md). The [bundled world profile](../worlds/base/resources-and-crafting.md) owns every number, and the [limits page](../limits/resources-and-crafting.md) owns every cap. Later stages wait for their own [design tasks](../features/resources-and-crafting/open-questions.md#design-tasks).

## The shape of it

Nearly everything here is content. Four small additions to the engine carry it:

| Addition                        | What it does                                                          | Extends                                                                   |
| ------------------------------- | --------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| **Pieces that people place**    | A furnace or an anvil is placed the way a hearth is                   | The hearth owner: `hearths.ts`, `native/simulation/src/hearth.rs`         |
| **A method that needs a place** | A method may name one kind of piece that must be in reach             | Fixed methods: `manufacture.ts`, `native/simulation/src/manufacturing.rs` |
| **Armor**                       | A worn item takes a fixed amount off blows to the parts it covers     | Item definitions and the two places that settle a blow                    |
| **Methods sent once**           | The player's list carries each method once and a small list of counts | `player_scene/self_view/recipes.rs` and the crafting panel                |

Ore rocks, clay banks, tools, weapons, shields, bags and jewelry need no new mechanism. They are rows for the [workable objects](destructible-environment-tech-design.md), items and recipes that already exist.

**Why extend the hearth instead of adding a second placing owner.** A hearth already has all of it: a catalogue with several choices, a preview that runs the real command and rolls back, a check for flat and open ground, the walk, held materials that are spent at the end, saving and permissions. A second copy would be about 2,500 lines with the same meaning. The code keeps the name `hearth` for the placed thing. Its file header says that workshop pieces are placed by it too.

**Why not the shelter and fence owner.** It joins separate parts at joints, with damage and repair for each. A furnace is one thing.

## 1. Pieces that people place

### Definition

`HearthShapeDefinition` in `packages/domain/src/hearths.ts` and `Definition` in `native/simulation/src/hearth.rs` change together:

| Field             | Change                                                                                           |
| ----------------- | ------------------------------------------------------------------------------------------------ |
| `implementation`  | `campfire-ring`, `workshop-piece` or `low-wall`                                                  |
| `inputs`          | Replaces `input`. One to four rows of item and quantity, each item once, at most 16 units in all |
| `station`         | `null`, or `{ kind, reachMetres }`. `kind` is what methods ask for                               |
| `appearance`      | `null` for a hearth. Otherwise the key that the client draws                                     |
| `takeDownSeconds` | `null` for a hearth. Otherwise the work to take it down                                          |

A `campfire-ring` keeps heat and needs the last three empty. A `workshop-piece` has no heat and needs all three. A [`low-wall`](destructible-environment-tech-design.md#low-stone-walls) has a look and a take-down time, no station, and its own `wall` block. Rows live in `config/first-playable/construction.yaml` under `hearths`, and `first-playable-config.ts` resolves their item ids.

Only the hearth's stone had to record where it came from, for building permissions. An input whose item doesn't track that is refused under a restricted permission and accepted otherwise. `materials.rs` already reads an empty list of origins that way for ordinary permission.

### The placed thing

`place_cold_hearth` writes the entity. For a workshop piece its `kind` is `workshop`, `heat` is `None`, `appearance` is the definition's key, and `heading` turns it to face the builder: the direction from the site to where they stood. `PlacedHearth::valid` checks the matching kind and heat. Nothing else about saving changes, because the piece is an ordinary entity.

The footprint stays the round one that placement already checks, with a radius that covers the piece. That refuses a few tight spots that a rectangle would allow, and it needs no turning control. The [specification](../features/resources-and-crafting/workshops.md#building-one) says that a piece faces whoever places it.

**Three rules hold for every piece.** It can't stand in water. Ground within 2.5 m of the builder needs only a turn of the head, so it doesn't have to be in front of them. The builder's own body doesn't count as something in the way, because they step aside to work.

**It doesn't block walking.** Trees, rocks and hearths don't either. [RCR-X2](#experiments) tries it.

### Materials

`select_materials` in `hearth/materials.rs` picks lots for one item. It runs once per input and joins the lots in input order. `Binding.stones` holds them all, so holds, saving and spending keep working on one list. `valid_saved` and `current_problem` compare the total per item with the definition.

### Taking down

Taking down is the same act as harvesting: walk to a thing, work on it, receive what it holds. `harvest` therefore accepts a second kind of target.

- **Who.** The actor whose id the piece records. Anyone else is told that someone else built it. A low wall is the exception: anyone may take it down.
- **When.** Nobody is crafting within its reach at a method that needs its kind. Read the actors with a `craft` action, not every entity.
- **Work.** `takeDownSeconds`, with nothing needed in hand.
- **Result.** In one step, remove the entity and add each input to the actor's bag. If the bag can't hold them, they go to a pile at the feet, as other work does today.

[`hearth/take_down.rs`](../../native/simulation/src/hearth/take_down.rs) owns who may, when, the words and the time. `advance_harvest` branches once on the kind of target. NPC offers list only remains.

## 2. Methods

### A method that needs a place

`FixedTransformDefinition` gains `station: string | null` and `variant`, which only the player's list reads. `InstalledMethod` carries it. Installation refuses a method whose kind no installed piece offers.

`hearth::stations_in_reach` asks the body index for things near the actor. It returns the kind of every piece whose edge is within its `reachMetres` and whose foot is within 1 m of the actor's height. `nearest_station` returns one piece of a kind by the same test. They are used:

1. when a craft is ordered. Refusal `missing-station`: “You need a furnace.”
2. when the work ends. The craft fails with the same words and spends nothing.
3. for the player's view, once for the whole list.

### Materials are spent at the end

Stopping a craft costs nothing. If the materials were spent at the start, one interruption could cost six steel bars.

- `prepare_craft` still checks that everything is there, and still holds the kept tool.
- `advance_craft` selects the materials again when the work ends, records where they came from, spends them and produces the result in one step.
- If something is missing by then, the craft fails with the missing amount and spends nothing.
- `Action.consumed` stays empty for a craft. `manufacturing::valid_saved` requires that, and `material_origin_ids` is no longer saved with the action.

This changes every craft, not only metal. It is the rule in [making things](../features/resources-and-crafting/making-things.md#the-rules).

### What counts as material

`manufacturing::materials` skips a lot that is equipped. A worn helm is therefore never melted by accident. Lots in bags still count. A container with something inside is refused as a material: “Empty the iron-bound chest first.”

### Making several

The crafting screen sends one craft at a time. It asks for the next when that craft's own `crafted` event arrives, so stopping, walking off, running out, any other order and a lost connection end the row and keep what is finished. [`OpenLegendOwnWork.h`](../../apps/unreal/Source/OpenLegend/Private/OpenLegendOwnWork.h) follows each one, for walls too. Nothing new is needed on the server.

### Who knows them

`learning: authored-player` gives a method to the player character only. The [weapons work](#work-in-other-branches) uses the same word for the same thing. An NPC's prompt lists every method that person knows, so granting about 125 methods to everyone would add thousands of tokens to each decision. Someone who is taught a method knows it like any other.

## 3. Content

### Gear from one table

`packages/domain/src/worlds/base/config/first-playable/metalwork.yaml` holds three lists: metals, shapes, and which metal makes which shape. `packages/domain/src/worlds/base/metalwork.ts` turns them into item rows, methods and melting methods, in the same form that `resources.yaml` and `recipes.yaml` use. `first-playable-config.ts` joins them before it checks and compiles everything, so the server reads one generated file as before.

- **Ids** are `<metal>_<shape>`, such as `iron_sword`, and `base:make-iron-sword`. Melting is `base:melt-iron-sword`.
- **Names** are the metal, then the thing. A description is one sentence from the shape and one from the metal.
- A metal row gives its bar, where it is worked, its damage and armor columns and its pace. A shape row gives bars, other materials, time, weapon timing and what it can be used for.
- Materials, leather, storage, jewelry and pieces are ordinary rows. They are few and all different.

### Tools

`natural-resources.ts` builds its tool tables from the metals: axes for trees and stumps, picks and hammers for rock. `*cutting-tools` and the hammering-stone lists gain the metal knives, axes and hammers.

### Ore, clay and hide

- **Ore rocks and clay banks** are new kinds in `natural-resources.ts`, matched by their own appearance keys. A broken ore rock becomes `cleared`. A clay bank becomes `dug-clay`, which `grows` back.
- **Places** come from `landscape.ts` for the main map and `ridge.ts` for South Ridge, as fixed lists. A place must be on walkable ground, outside the camp's reserved spots and at least 1 m from other workable objects. The map builder refuses one that isn't.
- **Hide** is one more row in `harvestYield` for wolves, deer and bears in `bodies.ts`.

## 4. Armor

An item definition gains `armor: { covers: string[], stops: number, share: number } | null`. `covers` names body regions, and `share` is the part of the body it covers. The worn slot decides which pieces compete, as for clothes.

`native/simulation/src/contact/armor.rs` has one function:

```text
after_armor(core, target, region | none, blunt, harm) -> (harm, stopped, piece)
  worn   = equipped items of the target that have armor
  piece  = the worn piece that covers the region     (region known)
  stops  = piece.stops, or the sum of stops × share  (no region)
  stops /= 2 when blunt
  left   = max(harm - stops, harm / 4)
```

It is called right after the shield guard and before the injury is worked out, in `contact/impact.rs` for blows and in `time/projectiles/settle.rs` for arrows. Falling trees and branches use the same function with no region and `blunt`. Bites and claws go through the first of these. It reads one actor's equipped items and nothing else. A weapon is blunt when its strike has no `point` property.

What armor stopped is added to the injury that the guard prevented. The person who was hit also gets one short phrase: “Your steel helm took 4.5 of 12.”

## 5. The player's list

Each method in the player's view is about 1.2 KB, and the whole row is sent again whenever one count changes. Twenty-two methods made that harmless. A hundred and fifty would send about 180 KB at the start and up to 60 KB for each bar smelted.

The message to the client becomes:

| Field                                  | Meaning                                                                                                                                     |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `recipes[]`                            | One fixed row for each known method, without counts                                                                                         |
| `recipes[].ingredients[].definitionId` | Which count applies. The same on each choice in `retainedTools[].choices[]`                                                                 |
| `recipes[].station`                    | Absent, or `{ kind, name, appearance }`: the piece this method needs, and the look that an entity of that kind has                          |
| `recipes[].variant`                    | Absent, or `{ shape, shapeName, material, materialName, order }`. Rows with one `shape` are one entry in the list. `order` sorts the metals |
| `recipes[].category`                   | As today: `{ id, label, icon }`. New ones are tools, weapons, armor, storage, materials, jewelry and melting                                |
| `outputs[].definitionId`               | Which item it makes, for its picture and for comparing it with what is worn                                                                 |
| `craftStock`                           | Item definition to how many the person carries and isn't wearing or holding, for every kind carried                                         |
| `wornStock`                            | The same for what is worn or held. A kept tool may come from either. A material comes only from `craftStock`                                |
| `stationsInReach`                      | The `kind` of every piece in reach                                                                                                          |
| Build catalogue: `choices[].inputs`    | Replaces `inputName` and `inputQuantity`: `[{ definitionId, name, quantity }]`                                                              |
| Build catalogue: `choices[].kind`      | `hearth`, `workshop` or `wall`                                                                                                              |
| Build catalogue: the rest              | `appearance` and `heightMetres` of the finished piece                                                                                       |
| `workAnimation` on people              | The lasting work in sight: its `id`, and the tree or rock, the piece or cut wood, and the kind of tool, if there are any                    |

The counts and the reach list are sent once, beside the rows, and only when they change. The client joins rows and counts. A piece that isn't in reach is offered as a walk: an ordinary walk to the nearest one, which the client stops as soon as `stationsInReach` lists that kind. `packages/protocol/src/index.ts`, `player_scene/self_view/recipes.rs` and the crafting panel change together. This is [RCR-X1](#experiments).

Trusted presentation for the server's fixed rows comes from the world definitions, as today. `variant` is authored with the method.

The crafting panel in `OpenLegendCrafting.cpp` then shows:

1. Tabs or headings for the pieces in reach first, then **By hand**, then everything else under the piece it needs.
2. One entry per `shape`, with its metals as a row of buttons. The best metal whose materials are carried is picked.
3. Costs with counts, the missing piece in the same style, and the numbers that matter compared with what is worn or held.
4. Search, as today.

The build panel already lists hearth choices. It shows several materials, and it groups pieces under **Fires**, **Workshop** and **Walls**.

## 6. Looks

Each ore, bank, piece and new item needs something recognizable to draw. The [asset workflow](../asset-workflow.md) and [art direction](../../art-direction/decisions.md#current-direction-at-a-glance) decide sources. Until a piece of art is approved, [`workshop.py`](../../apps/unreal/tools/workshop.py) models the pieces, ore rocks, clay banks, walls and small piles while the client is packaged, with the campfire's worn stone and split wood. [`goods_pictures.py`](../../apps/unreal/tools/goods_pictures.py) draws each material's menu picture from the model of its pile. It draws tools, weapons, armor, storage and jewelry from [`made_goods.py`](../../apps/unreal/tools/made_goods.py), which models each shape once and colors it for every metal. Other items without approved art show the icon of their group. Worn metal shows on a person only when a fitted garment exists. The [tracker](../maintainers/resources-and-crafting.md) lists what is still a stand-in.

## 7. The lost mines and further resources

[The lost mines](../features/resources-and-crafting/lost-mines.md) owns the behavior. The mouth version (RCR09) reuses the existing scenery-layer, entity-inspection, belief and metalwork owners with one tiny generic engine fix for visible non-workable landmarks.

### Layers from the parts that exist

A finished job already names what the object `becomes`, and that kind may have its own look and its own work. A felled tree leaves a stump this way, and a clay bank a dug-out bank. Four workable kinds in a row — `mine-rubble` (`mine.rubble`), `mine-timber` (`mine.timber`), `erebite-seam` (`mine.seam`) and `mine-deep-face` (`mine.deep`) — live in [`natural-resources.ts`](../../packages/domain/src/worlds/base/natural-resources.ts). The last one becomes `mine-worked-out` (`mine.worked-out`), which keeps its `look` and sets `work: null` and `grows: null` so the cleared doorway remains a lasting landmark.

- **Visible non-workable landmark names.** `native/simulation/src/scenery.rs` (`public_changes`) sends `name` whenever a changed scenery object is not falling and either has `work` or has a visible `look`, so both `dug-clay` (“dug-out clay bank, filling again”) and `mine-worked-out` (“worked-out mine mouth”) show their authored names when hovered while `cleared` (`look: null, work: null`) stays invisible and unselectable.
- **`picksFrom` vs direct tool list.** `picksFrom` keeps every pick at least as fast as the one named. Erebite is as fast as steel (`toolSpeed: 2.5`) and harder, so `mine-deep-face` lists `tools: { erebite_pick: 1 }` directly instead of using `picksFrom` or inflating `erebite_pick` speed. Both `steel_pick` and `skysteel_pick` are refused on the deep face with “You need an erebite pick.”
- **Places and clues.** [`lost-mines.ts`](../../packages/domain/src/worlds/base/lost-mines.ts) owns the authored coordinates of both mines (Main and South Ridge) so mouths and clues stay together as one coherent place. `deposits.ts` places the `mine.rubble` mouths at `MINE_MOUTH` size (`2.2 × 1.7 m`) through `placeDeposits`, refusing slopes, water, paths, buildings and crowding. `installLostMineClues` installs the inspectable clue entities (`clue.mine-spoil`, `clue.mine-hollow`, `clue.mine-hammer`, `clue.mine-antler`, `clue.mine-step`) as ordinary `kind: 'resource'` entities (matching `first-threat.ts`'s tracks and brush) with physical descriptions that never name erebite.
- **What NPCs have heard.** Private hearsay lives in `startingKnowledge.generalBeliefs` in [`people.yaml`](../../packages/domain/src/worlds/base/config/first-playable/people.yaml) for Ada, Peacock Mercenary and Mara Reed, and `world.ts` (`installMaterialMethods`) merges each person's authored `generalBeliefs` into `world.actorKnowledge[actorId].general` (preserving existing survival background and Mara's satchel belief). It stays out of shared rules and out of every other actor's view.
- **Looks.** [`workshop.py`](../../apps/unreal/tools/workshop.py) models the five mine-mouth stages (`mine.rubble`..`mine.worked-out`) in `grounds()`, the five clues (`clue.mine-*`) in `pieces()`, and `erebite_ore` / `erebite_bar` in `PILES` in deep obsidian-violet (clearly darker than iron). [`made_goods.py`](../../apps/unreal/tools/made_goods.py) registers `erebite` with `SHAPES["erebite"] = (pick,)` so the pick model and menu picture generate automatically.

### Adding a resource

Six places, in this order. Mountain copper is a complete example to follow.

1. `natural-resources.ts`: the kind, its tool, time and products.
2. `config/first-playable/workshop-goods.yaml`: the item, its gather label, and a method only if [the working rule](../features/resources-and-crafting/README.md#who-works-on-what) allows one. A new metal is a row in `metalwork.yaml`.
3. `deposits.ts`: places on both maps.
4. `outdoor-art.json`: the look, so that the map may send it.
5. [`workshop.py`](../../apps/unreal/tools/workshop.py): the rock in `ORES` (or custom ground model in `grounds()`) and the pile in `PILES`. The menu picture follows from the pile.
6. `pnpm config:generate`, `pnpm config:check`, `pnpm typecheck`, a new server and a new world.

### Where the new resources lie (RCR-D14)

[Resources by distance](../features/resources-and-crafting/resources.md#farther-out-better-things) groups raw finds by how far people walk and what tool they carry. Every new resource in RCR11 reuses the existing scenery, deposit, clue, growth (`grows`) and workshop-method owners with zero new engine code:

- **View budget first.** Before adding deposits to South Ridge, scenery coordinates and sizes are rounded to 1 mm and overlapping South Ridge `meadow-clump` patches are thinned, dropping South Ridge from 3.37 MB (`12,201 / 12,288` scenery) to 2.20 MB (`9,467 / 12,288`), leaving ~2 MB and ~2,800 scenery slots free for RCR11 and future regions.
- **Country bands on Main and South Ridge (and larger maps to come).** Each resource occupies its own distinct terrain band rather than sharing a single mixed quarry:
  - **Limestone (`stone.limestone`, `1.5 × 0.95 m`):** dry sunlit rises a morning's walk out—6 outcrops along Main's northern rise east of camp (`x=45..73, z=10..20`) plus 6 on South Ridge's high dry southeastern shoulder (`x=142..161, z=132..145`), worked with a stone maul or better and burned into `lime` in the kiln (`base:burn-lime`).
  - **Slate (`stone.slate`, `1.45 × 0.85 m`):** dark laminated ledges on sloped approaches—5 on Main's southwest rise (`x=23..39, z=66..79`) and 6 on South Ridge's eastern shoulder (`x=183..205, z=58..71`)—with inspectable `clue.slate-shingle` flat chips in the wash downhill (`installSlateClues`), worked with a bronze pick or better (rewarding bronze alongside iron) and split into `slates` at the workbench (`base:split-slates`).
  - **Great antler (`antler.shed` → `antler.rub`, `1.15 × 0.48 m`):** shed racks in deep outer woodland where stags roam—3 on Main (`[30.5, 99.5]`, `[88.5, 74.5]`, `[94.5, 18.5]`) and 4 more on South Ridge (`[183.5, 97.5]`, `[125.5, 160.5]`, `[143.5, 166.5]`, `[196.5, 146.5]`)—collected by bare hands in 30 game seconds and returning on a 7–10 game-day `grows` clock (`seconds: 7 * DAY, spreadSeconds: 3 * DAY`, blocked near buildings and people by the existing growth rules, leaving a visible `antler.rub` bare stag rub while empty).
  - **Night glass (`stone.night-glass`, `1.35 × 0.90 m`):** glossy sharp-faceted black volcanic glass flows at the far edges—3 in Main's far southeast wilds (`[108.5, 85.5]`, `[114.5, 88.5]`, `[120.5, 88.5]`) and 4 more on South Ridge's high far northeast and southeast rims (`[188.5, 12.5]`, `[194.5, 18.5]`, `[190.5, 152.5]`, `[208.5, 152.5]`)—broken with a steel pick or better in 720 game seconds for 4 `night_glass` and 2 stone, finite.
  - **Black oak (`bog.black-oak`, `1.85 × 0.72 m`):** ancient waterlogged oak trunks half-sunk in dark peat in the damp outer lowlands—3 on Main (`[32.5, 87.5]`, `[38.5, 84.5]`, `[56.5, 84.5]`) with 2 inspectable dark-stained bog seeps (`clue.bog-stain`, installed via `installDepositClues`) on the northern approach, and 4 more on South Ridge's far southwest flats (`[28.5, 155.5]`, `[37.5, 155.5]`, `[37.5, 161.5]`, `[55.5, 161.5]`) with 2 bog-stain seeps nearby—cut free with an iron axe or better (`axesFrom('iron_axe')`) in 720 game seconds for 4 `black_oak`, finite.
  - **Amber (`amber.bed` → `amber.dug`, `1.25 × 0.38 m`):** dark gravel and pine-needle wash beds studded with honey-gold hardened resin under the oldest northern conifers—3 on Main (`[40.5, 8.5]`, `[82.5, 11.5]`, `[85.5, 17.5]`) and 4 more on South Ridge (`[173.5, 24.5]`, `[191.5, 21.5]`, `[176.5, 36.5]`, `[200.5, 36.5]`)—searched by bare hands in 45 game seconds for 2 `amber`, leaving a visible searched gravel bed (`amber.dug`) that washes back in on a 5–7 game-day `grows` clock (`seconds: 5 * DAY, spreadSeconds: 2 * DAY`).
  - **River pearls (`pearl.bed` → `pearl.empty`, `1.30 × 0.34 m`):** dark blue-black freshwater mussel beds along clear, cold outer riverbanks—3 on Main (`[14.5, 62.4]`, `[19.2, 80.4]`, `[24.2, 96.4]`) and 3 more along South Ridge's far southern riverbank (`[28.2, 138.4]`, `[26.2, 166.4]`, `[28.2, 178.4]`)—searched by bare hands in 60 game seconds for 1 `river_pearl`, leaving a visible resting mussel bed (`pearl.empty`) that yields again on a 6–8 game-day `grows` clock (`seconds: 6 * DAY, spreadSeconds: 2 * DAY`).
- **Scaling to larger maps.** Future larger maps reuse the same country-band rules: limestone on dry mid-distance limestone/chalk shelves near tracks, slate on sloped ridges above washes with downhill shingle clues, and shed great antlers in outer woodland glades far from settlements.

### NPCs who dig

[`felling.rs`](../../native/simulation/src/capture/npc_candidates/felling.rs) now handles both falling trees and non-falling workable scenery (loose rock, clay banks, ore rocks and mine layers) in one pass instead of duplicating a second candidate stage (`RCR-D13`).

- **Same rules as players.** Every candidate uses `scenery::speed(..., Manner::Steady)`, the ordinary `work-scenery` preview (standing, reach, tool and route), and the shared `work::underway` exclusion so anyone already collecting is offered no competing scenery work. The falling-strip check for people underneath runs only when `work.falls.is_some()`. Non-yielding scenery work (`work.products.is_empty()`, such as planting bare ground) is skipped.
- **Reason gate for non-falling scenery.** Trees keep their existing “lacks it” rule. Non-falling scenery requires both `lacks(item)` (carries none and no loose pile of `item` was just offered by `collecting.rs`, which runs immediately before `felling.rs`) and a generic, world-neutral reason check for `(kind, item)`:
  1. any recipe in `learned_capabilities.known_recipes(actor)` whose cached `installed.retained.manufacture` method lists `item` as an input;
  2. any active personal goal in `actor.agency.goals` mentioning the item name, scenery kind name, or their longest shared word phrase (for example `"Copper ore"` ∩ `"copper rock"` → `"copper"`, while `"Small stone"` ∩ `"copper rock"` is empty so asking for stone breaks field stone instead of wasting copper); or
  3. any non-revoked heard speech from another speaker in the resident tail of `PersonalSourceKind::Awareness` (at most the 16 newest records, within 6 game hours, matching only heard speech segments rather than narrator prose).
- **Stopping rule.** Because `collecting.rs` offers loose piles before `felling.rs` runs, finishing a bank or rock puts its fresh pile into `offers`, so `lacks(item)` becomes false until gathered; once gathered, carrying `item` keeps `lacks(item)` false. An NPC digs or mines one deposit, gathers what it yields, and stops.
- **Remembering and sharing deposit locations.** When an actor starts steady work (`commands/run/scenery.rs`) or finishes non-falling supply work (`movement/advance/scenery.rs`), `agency.rs` records the verified walkable stance point in `actor.agency.places` under `kind.name`, deduplicating by label (as well as subject ID) so repeated mining uses at most one of the eight `agency.places` slots per deposit kind. Existing `RememberedPlaces` capture and `talk.directions.rememberedPlaceId` expose those remembered sites for both returning on foot and giving spoken directions without a second memory store.

### Going underground (RCR-D12)

The [spatial rules](../spatial-world.md#ground-structures-and-levels) already support multi-height solid blockers, roofs, acoustic attenuation and dynamic `StructureScene` overlays. Experiment **RCR-X4** builds one small walkable gallery beside the main lost mine (`x = 78..88, z = 62..67`, flat terrain at `y = 0.1`) to prove enclosed movement, sight/sound occlusion and runtime passage opening before designing a full mine.

- **Enclosed geometry within `LA138`.** Just like `watchpost.ts`, the gallery reuses the flat ground surface underneath (`+0` surfaces, keeping South Ridge at `276 / 282`) and adds four stone `SpatialBlocker`s (`+4` blockers, `14 / 400` total): north wall (`z = 62.0..62.6`), south wall (`z = 66.4..67.0`), east back wall (`x = 87.4..88.0`) and an overhead stone roof slab (`x = 78.0..88.0, z = 62.0..67.0, y = 2.6..3.4`, `acousticTransmission: 0.08`; walls `0.04`), leaving a `3.8 m` wide × `2.5 m` high interior (`0.75 m` above a `1.75 m` standing human) and one west-facing ground passage (`gallery:mouth`) so `composeMainScenery` keeps the approach clear. `galleryReservations()` keeps trees, boulders and grass outside `x = 76.5..89.5, z = 60.5..68.5`.
- **Dynamic rockfalls without digging new terrain (`ScenerySolid` + `SceneryBarriers`, scoped part of [NRD-D6](../features/destructible-environment/open-questions.md#design-tasks)).**
  - `SceneryKind` in `native/simulation/src/scenery.rs` gains an optional generic `solid: Option<ScenerySolid>` (`halfX, halfZ, height, movement, sight, acousticTransmission, material`). It names no rockfall or world term.
  - `SceneryBarriers::prepare` builds an immutable `Arc<SceneryBarriers>` from active solid scenery objects (an `O(1)` no-op when no kind sets `solid`). `StructureScene` holds `barriers: Option<Arc<SceneryBarriers>>` beside `walls`, chains it into `StructureScene::blockers()`, preserves it across wall and assembly edits, and installs it at `delta == 0` if starting scenery is solid.
  - When `CoreMutation::turn_scenery` switches into or out of a kind with `solid.is_some()`, it publishes the next `StructureScene` via `publish_scenery_barriers` (same `Undo::StructureScene` and `forget_route_quotes()` transaction seam as `publish_walls`). `InstalledSpatial::personal` includes `barriers` alongside `walls` because scenery is public map state.
  - Because the floor behind the fall is authored static walkable ground in the opening map's navigation columns, `weighted_navigation` checks the live `SceneryBarriers` blockers on every route: while `mine.gallery-fall` stands at `(83.0, 0.1, 64.5)` (`halfX = 0.75, halfZ = 2.0, height = 2.6`, sealing wall-to-wall and floor-to-roof), walking, sight and sound past `x = 82.25` are blocked; its `work.radius = 1.05 > halfX = 0.75` keeps its west working contact point `0.30 m` clear of its own solid face so a miner standing in the vestibule works it cleanly; once cleared (`becomes: cleared`), the barrier vanishes and routes into the inner chamber (`x = 83.75..87.4`, holding an inspectable `clue.mine-pillar`) open immediately and persist open across restarts. Nobody can dig new tunnels (`NRD-D6` stays intact for arbitrary excavation).
- **Camera and darkness status in Unreal.**
  - _Camera:_ `OpenLegendPlayer.cpp` sweeps a `12 cm` `ECC_Camera` sphere from `Pivot` (`Foot` for Elevated, `Foot + 150 cm` for Follow/Shoulder) to `Desired` in all perspective modes, so walking under the `2.6 m` roof pulls the perspective camera inside the gallery rather than sitting on top of the roof. Pure orthographic overhead skips the sweep (`!bOverhead`), so overhead view is occluded by the roof slab until a client roof-cutaway mode is added.
  - _Light and darkness:_ `OpenLegendScene.cpp`'s movable `Sun` casts real shadows from the roof and walls, while its neutral `SkyLightComponent` ambient fill keeps interiors dimly visible and Rust simulation sight has no darkness attenuation yet (`RCR-D4`).
- **Keep / drop criteria for RCR-X4.** Keep the experimental gallery and `SceneryBarriers` seam if: (1) two players route smoothly into and out of the vestibule under the roof; (2) the standing rockfall blocks movement and sight into the inner chamber while the stone walls block sight and muffle speech compared with open air; (3) breaking the fall opens routes into the inner chamber for both players and persists across a restart; and (4) `view.json` grows by `< 4 KB` with no material boot, routing or 1×/8× tick-speed regression. Drop or revise if Recast loses walkable spans under the `2.5 m` roof, dynamic barriers interfere with walls/assemblies or saves, or runtime speed regresses.

## Checks on cost

| Path                       | Work added                                    | Bound                                         |
| -------------------------- | --------------------------------------------- | --------------------------------------------- |
| Ordering or ending a craft | One lookup in the body index                  | Things within a few meters                    |
| Opening the list           | One stock pass, one lookup per kind of piece  | Kinds of piece, five today                    |
| A blow                     | One read of the target's worn items           | Worn slots, twelve today                      |
| Each game tick             | Nothing                                       |                                               |
| Saved world                | One entity per piece, one row per broken rock | [Limits](../limits/resources-and-crafting.md) |
| NPC prompt                 | Nothing, unless someone is taught a method    |                                               |

`visit_known_manufacture` selects lots for each method in turn, so 150 methods read one bag 150 times. If opening the list becomes slow, take the stock once and compare amounts there.

**The whole view of a new world** was 1.25 MB (`view.json`) on the main map and 3.37 MB on South Ridge (out of the 4.19 MB server boot ceiling, `MAX_VIEW_BYTES`, and 12,201 of 12,288 `SP07` scenery records). Breakdown via `inspect_release.py` showed `meadow-clump` grass patches—not trees—made up 64.5% of South Ridge scenery (7,872 clumps vs 1,098 trees), and full IEEE-754 float precision added ~57 redundant bytes per scenery instance. Rounding scenery coordinates and dimensions to 1 mm (`landscape.ts`, `ridge.ts`, `deposits.ts`) and thinning South Ridge's overlapping `meadow-clump` patches to broader clumps on roughly half the cells (`ridge.ts`) lowered South Ridge to **2.20 MB** `view.json` (**2.23 MB** live player view, **9,467 / 12,288** scenery, `navigation/geometry.json` 3.15 → 1.98 MB) and Main to **1.02 MB** `view.json` (**1.04 MB** live player view, all 4,096 scenery preserved), with zero trees, rocks or deposits removed and 1× / 8× server tick rates unchanged (16.77 / 2.05 ms per game second).

## Experiments

| ID     | Change                                        | Why it isn't certain                                                                     | Compare before and after                                                                                                                     | State       |
| ------ | --------------------------------------------- | ---------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ----------- |
| RCR-X1 | Method rows without counts, plus a count list | It changes a message that every open client reads, and an error would show wrong amounts | Bytes of the first view and of the view after one item changes. Counts shown against the bag for 20 mixed changes                            | Built, on   |
| RCR-X3 | NPCs are offered rock, clay and ore           | More choices make every decision longer, and a poor reason would send everyone digging   | The same saved situations with and without the offer: length of the request, what is chosen, and who collects something they don't need      | Built, on   |
| RCR-X4 | One walkable gallery under a roof             | Darkness, the camera, hearing and ground that opens during play are all untried          | Time for a route and a look inside and outside, what two people see and hear of each other, and whether a cleared fall can be walked through | Built, on   |
| RCR-X2 | Workshop pieces block walking                 | It adds solid shapes that no fence owns to route finding, sight and remembered places    | Route time and failures at a camp with ten pieces, for players, NPCs and animals. Nobody gets stuck beside one                               | Not started |

Each is tested alone, on correctness and on cost, and is easy to switch back.

**RCR-X1 result.** One whole view on the main map is 1.27 MB: 1.03 MB of map, 188 KB for all 151 methods, 39 KB for people and things, and 9 KB for the player. The method rows stay the same when items change, so only the short count list is sent again. The counts matched the bag at the start and after 20 mixed orders. Only the drops and equips among those orders changed anything, so counts after a craft were checked separately, by crafting with a server and comparing the bag.

**RCR-X3 result.** Measured across eight saved main-map situations (`docs/verification/embodied-survival.md#rock-clay-and-ore-offered-rcr-x3`) at 0 AI cost: an idle NPC with no reason beside a clay bank and copper rock gained **+0 choices and +0 bytes**; asking for clay, copper or iron (with the right tool) added exactly **+1 choice (+199 to +217 bytes)** and zero unrelated deposits; carrying too weak a tool or already carrying the material added **+0 choices**; knowing bronze smelting and brick baking added **+2 choices (+421 bytes)**; an active goal naming copper added **+1 choice (+204 bytes)**. Candidate preparation stayed at 5.5–7.4 ms. Live-server end-to-end verification (`23 passed, 0 failed`) also caught and fixed a missing active-action exclusion in `felling.rs` for direct single-step `work-scenery`, confirmed loose piles suppress digging a second deposit until gathered and carrying stops further digging, and confirmed `actor.agency.places` records and deduplicates `["clay bank", "copper rock"]` by label across restarts. Kept on.

**RCR-X4 result.** Built and tested on a real server with two live players (`rcr10_gallery`: **23 passed, 0 failed**; regressions: `dig` 5/5, `mine` 26/26, `ridge` 9/9, wall coexistence + restart verified). **Before → After:** Main `view.json` `1,018,294 → 1,019,141 B` (**+847 B**), live view `1,044,116 → 1,042,773 B`; South Ridge `view.json` `2,206,460 → 2,207,307 B` (**+847 B**), live view `2,229,634 B`; `LA138` surfaces unchanged (`27/282` Main, `276/282` South Ridge), blockers `10 → 14 / 400`, passages `2 → 3`; boot `572 / 820 ms → 298–370 / 402–477 ms`; server tick speed unchanged (`1×`: `16.749 → 16.745 ms/game-s` Main, `16.783` Ridge; `8×`: `2.228 → 1.986 ms/game-s` Main, `2.020` Ridge). Live two-player findings: both players routed smoothly under the `2.6 m` stone roof and back out (`419–589 ms` per leg, exact `0.00 m` arrival); the standing `mine.gallery-fall` blocked movement into the inner chamber and blocked sight to the inner `Squared roof pillar`; the stone walls blocked sight and direct teaching across them (`-14.0 dB` wall / `-13.0 dB` rockfall / `-11.0 dB` roof acoustic attenuation in `base_acoustics`) while open-vestibule clear-voice teaching succeeded; breaking the fall left 6 stone, cleared `SceneryBarriers` atomically (also caught and fixed a `MoveAdvanceCursor` `geometry_revision` refresh after `settle_scenery`), opened routes and inspection into the inner chamber for both players immediately, and stayed open across a server restart. **Recommendation: keep on.** Expanding into a full multi-room underground mine still waits on darkness/light (`RCR-D4`), an Unreal orthographic roof cutaway, and a packaged-client camera/audio pass plus AI-enabled cross-wall speech verification.

## Steps

Work in this order. Each step builds and leaves the game playable.

1. **Placed pieces.** Section 1 without taking down. Convert the hearth row to `inputs`. Check that a hearth can still be laid, lit and saved.
2. **Methods.** `station`, spending at the end, and worn items skipped. Check a hand craft, an interrupted craft and a refused one.
3. **Content for stage 1.** Clay, ore, hide, materials, pieces, `metalwork` with bronze, iron and steel, leather and storage.
4. **Armor.**
5. **The list and the panels.**
6. **Taking down.**
7. **Stage 2.** Silver, gold, crystal, star iron, mountain copper, two more metals and jewelry. Rows only.
8. **Looks and sounds.**
9. **Play it.** Follow [the first hour](../worlds/base/resources-and-crafting.md#the-first-hour) in a real client and server, then the [acceptance checks](../maintainers/resources-and-crafting.md).

## Work in other branches

These designs outside `main` touch the same ground. None is merged here. On December 26, 2026 only the construction branch was up to date on `origin`. The weapons branch there was older, and the weather and skills branches weren't there. What they need from this project is in [how the design changes with other projects](../features/resources-and-crafting/open-questions.md#how-the-design-changes-with-other-projects).

| Work                                                               | What it shares                                                                | How this design fits                                                                                     |
| ------------------------------------------------------------------ | ----------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| Frontier weapons (`WPN01`–`WPN08`), `claude/musing-murdock-a89e0d` | Iron weapons from salvage, `authored-player` learning, item `characteristics` | Separate files and ids. Its iron sword and axe should become two rows of the metal table when they meet. |
| Construction, `claude/modest-raman-3e3135`                         | Planks, bricks and iron fittings. Stations are “placed as themselves”.        | Those materials are made here, and pieces are placed whole.                                              |
| Skills and item quality, `claude/distracted-elbakyan-85f2aa`       | Every method belongs to one skill                                             | `group` and `station` give each method one kind of work.                                                 |
| Weather, `claude/kind-darwin-06c6c8`                               | Nothing yet                                                                   | Separate.                                                                                                |

## Maintained records

- [Specification](../features/resources-and-crafting/README.md) · [World profile](../worlds/base/resources-and-crafting.md) · [Limits](../limits/resources-and-crafting.md) · [Tracker](../maintainers/resources-and-crafting.md) · [Design register, DG39](../maintainers/needs-design.md#dg39--resources-metals-and-crafting)

## Project resync

**This section hands over the whole line of work, December 26, 2026.** It covers this project and [trees and rocks](destructible-environment-tech-design.md#project-resync). The conversation that produced it is archived.

### Current state and next action

- **Branch:** `claude/sleepy-haslett-e4988e` on `origin` holds everything. Continue on it.
- **`main`:** the same work also exists as one squashed commit, `30d9eacbc`. It is part of this branch's history, so a later merge compares against it. `main` on `origin` doesn't have the work yet. Landing there needs Mike's word. Follow [Rebase](../../.agents/skills/openlegend-rebase/SKILL.md).
- **Built:** every reachable tree and rock can be worked, trees grow back, eight surface ores, clay (including 3 southern riverside banks on South Ridge), hide, seven further country resources—limestone (→ lime), slate (→ slates, with downhill shingle clues), shed great antlers (regrowing 7–10 days), night glass flows, sunken black oak (iron axe+, with dark-stained bog seep clues), amber gravel beds (washing back 5–7 days) and river pearl mussel beds (returning 6–8 days)—five workshops, six metals for gear (including erebite and the lost mines worked from the mouth on Main and South Ridge), an experimental walkable cut-stone gallery under a solid roof with a clearable solid rockfall (`RCR10`/`RCR-X4`, `SceneryBarriers` inside `StructureScene`), armor, storage, jewelry, low stone walls, and NPCs who dig clay and break rock or ore when they have a real reason and remember the spot afterward. South Ridge's initial view was shrunk from 3.37 MB to 2.21 MB before adding new resources. Full solo bare-hands-to-rare-metal playthroughs are verified on both Main and South Ridge. The two trackers say what was played.
- **Asked for on December 26:** [erebite and the lost mines](../features/resources-and-crafting/lost-mines.md) (mouth version + walkable gallery experiment complete), more variety farther out (all seven new country resources built and verified on both maps), and a [boundary](../features/resources-and-crafting/README.md#who-works-on-what) that leaves crafting, weapons, construction, skills and quality to other branches.
- **Next:** RCR13, RCR09, RCR12, RCR11 (view shrink + seven new resources), RCR08 solo balance on both maps and the RCR10 walkable gallery experiment are complete; remaining owned NRD tracker boxes (`NRD-D4`, `NRD-X3`, South Ridge supply-vs-use audit and `NRD11` play/cost measurements) come next.
- **Money:** Mike set a budget of $50 for the work that starts from this handoff. No real AI model has been called so far.

### What you need

Nothing here depends on the computer where this was built.

| What                                               | Where to get it                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| -------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Pictures, models, tools, check scripts and results | Private S3 archive with an exact file list: [study record](../../art-direction/studies/2026-12-25-natural-resources/README.md). It needs the [Open Legend AWS sign-in](../../.agents/rules/aws.md).                                                                                                                                                                                                                                                                                                                                           |
| Game server, database and language files           | Build them by [Run locally](../../README.md#run-locally). The checks need a release build of the server and the language folder that [`rust-game-server-language.sh`](../../scripts/rust-game-server-language.sh) makes. On a new computer run `cargo fetch --locked` in `native/` once first. The language script wants two source archives and checks them: [Node 22.23.2](https://nodejs.org/dist/v22.23.2/node-v22.23.2.tar.xz) and [ICU 78.2](https://github.com/unicode-org/icu/releases/download/release-78.2/icu4c-78.2-sources.tgz). |
| Unreal client                                      | [Build and play](../production-workflows/unreal/build-and-play.md). It needs Unreal Engine 5.9 and the art release.                                                                                                                                                                                                                                                                                                                                                                                                                           |

### Learnings so far

**Building and content**

- The server embeds `config/first-playable.generated.json`. After a content change run `pnpm config:generate`, rebuild the server and make a new world. A saved world keeps the definitions it was made with.
- `pnpm config:check` and `pnpm typecheck` catch most content mistakes before a build. A deposit in a bad spot stops the world's build and lists every bad spot.
- Trees and rocks that nobody can reach stay scenery. If something new can't be selected, check first that its place is reachable.

**Playing it**

- The [packed checks](../../art-direction/studies/2026-12-25-natural-resources/README.md) play a real server without a window and find most faults in a minute or two. They found three server stops that reading the code hadn't. All three are now fixed (the third, RCR13, was moving-strike endpoint subdivision converging on a mismatched capsule stance during wolf-vs-hare hunts). Run the matching one after every change, and a long mixed run before calling anything finished.
- Look at pictures from a packaged client as well. The checks can't see. White cones for stones, eggs for flint, invisible cut marks and a camera inside a hood were all found only by looking.
- Both fixed server stops had one pattern: something changed or vanished while another system was partway through a list of it. Suspect that first.
- Give a check its own time limit and report a timeout as a timeout. One “failure” was only a limit set too short.

**Design**

- Mike turns down choices that ask for detail. He dropped an arrow for steering a falling tree. One click, then watching the result, is the pattern.
- He wants main resources that lead somewhere, not small differences such as kinds of fiber.
- History is a source of ideas, not a rule. “Stylized medieval, not 100% realism.”
- Metals work as a ladder that ends in a choice. Give every new top metal a job, not a higher number.
- A name for a resource has to call up a picture at once, without spelling it out. Take it from myth, legend, history or well-known stories. Mike chose erebite. He turned down adamant, siderite, siderium, starfall, thunderiron, heavensteel, and made-up sounds such as astryl.

**Cost**

- A whole view of a new world was 1.25 MB on Main and 3.37 MB on South Ridge (near the 4 MiB server ceiling and 12,288 `SP07` scenery limit). Grass clumps (`meadow-clump`, 7,872 of 12,201 records) and unrounded floats—not trees (1,098 records)—were most of it. Millimeter rounding plus thinning overlapping Ridge grass clumps reduced South Ridge to 2.20 MB `view.json` (2.23 MB live view, 9,467 scenery) and Main to 1.02 MB (1.04 MB live view), leaving ~2 MB and 2,821 scenery slots free before adding RCR11 resources.
- Low walls slow only fast-forward, because everybody nearby keeps noticing each section. Two hundred is the limit. The same will hold for any large number of separate things in sight.
- An NPC's request lists every method they know. That is why methods are taught to players only.

### Known gaps nobody is working on

- Nobody has listened to the sounds. The reason for an interrupted cut was never seen on screen.
- What a real AI model chooses hasn't been measured. It needs a key or a model that Mike starts.
- Solo bare-hands playthroughs reached both skysteel and erebite (plus lime, slates and great antler) on both Main (36.9 game hours, 6 felled trees) and South Ridge (44.9 game hours, 5 felled trees). Multi-player multi-day balance (`RCR-Q5`–`RCR-Q13`) still waits for group play.
- Trunks and workshop pieces aren't solid.
- An empty “Actions” title bar once stayed on screen after choosing an attack.
- Characters put together from separate parts stand still while their tool moves.

### References in use

[Lost mines](../features/resources-and-crafting/lost-mines.md) · [Resources by distance](../features/resources-and-crafting/resources.md#farther-out-better-things) · [Open questions](../features/resources-and-crafting/open-questions.md) · [World values for metals](../worlds/base/resources-and-crafting.md) and [for trees and rocks](../worlds/base/natural-resources.md) · [Limits](../limits/resources-and-crafting.md) · [Materials in history](../research/natural-resources-and-destruction/materials-in-history.md) · [Building the client](../production-workflows/unreal/build-and-play.md) · [World and Greco-Roman research](../../research/README.md)
