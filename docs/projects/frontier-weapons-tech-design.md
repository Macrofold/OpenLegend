# Frontier weapons: technical design

| Status      | Current progress                                                                     | Last updated |
| ----------- | ------------------------------------------------------------------------------------ | ------------ |
| In progress | The weapon content and server work are being built; Unreal display is designed only. | 2026-12-25   |

[Weapons](../worlds/base/weapons.md) owns the set: purposes, values, recipes and who knows them. This page explains how the set is built, how to add to it and how the remaining display work should be done. [Weapon tasks](../maintainers/weapons.md) own status.

## Goal

A player can make a useful weapon from what lies around camp in the first session, choose between weapons for a reason, and win better ones by taking on the Broken Watchpost. Adding the next weapon should take content edits, not engine work.

Out of scope: smelting, a forge, wear and repair, enchantments, new attack moves, weapon skills and giving residents new weapons.

## How it fits together

A weapon is data on an item definition. The Rust server already runs every rule these weapons need:

| Data on the item           | What reads it                                                     | Effect                                                     |
| -------------------------- | ----------------------------------------------------------------- | ---------------------------------------------------------- |
| `equipment.ports`, `.uses` | `execution/inventory/equipment.rs`                                | Which hands it fills; whether it strikes or shoots         |
| `melee`                    | `contact/read.rs`, `install/inventory/melee.rs`                   | Reach, approach, damage, chance, preparation, recovery     |
| `execution`                | `attack_execution.rs`                                             | Optional timed release. Without it an ordinary click works |
| `rangedWeapon`             | `projectile/definition.rs` and the shared aim, hunt and shot code | Ammunition kind, range, flight speed, damage, recovery     |
| `ammunition`               | the same shot code                                                | Matches a ranged weapon by `kind`; spent once per release  |
| `characteristics`          | `install/inventory/facts.rs`                                      | The facts the inventory shows                              |

Paths are under `native/simulation/src`. The server reads installed definitions, so none of these files knows the name of a weapon.

Authoring runs offline:

```text
resources.yaml + recipes.yaml + activities.yaml
  → pnpm config:generate (checks syntax, builds a whole world, checks the opening)
  → first-playable.generated.json, people.generated.json, first-playable-manifest.generated.json
  → the prepared world (TypeScript) and the server build (Rust embeds the same file)
```

The server accepts a crafting method only when it matches the generated file exactly, so **rebuild the game server after every content change**. An older server refuses the new methods.

## Add a weapon

1. **Item.** Add a row to `items:` in [`resources.yaml`](../../packages/domain/src/worlds/base/config/first-playable/resources.yaml). Copy the nearest weapon. State `equipment` and exactly one of `melee` or `rangedWeapon`. Name a timing with `execution: spear`, `hammer`, `sling` or `bow`, or leave it out. Keep `approachRange` at `0.8` or more, the smallest distance already proven between two people. Facts for the inventory are added for you.
2. **Ammunition**, if it is new. Add an item with `ammunition: { kind, damageBonus }` and the `projectile` property. Use the same `kind` as `rangedWeapon.ammunitionKind`.
3. **Method.** Add a `fixed-transform` row to [`recipes.yaml`](../../packages/domain/src/worlds/base/config/first-playable/recipes.yaml). It can name one kept tool from a list. Choose `learning`:
   - `authored-elementary`: the player and all four residents. Adds to every resident decision; avoid it for weapons ([WPN-L02](../limits/weapons.md#wpn-l02--who-starts-with-weapon-methods)).
   - `authored-player`: the player only.
   - `written-record`: nobody. A readable record appears in the smith's satchel without further work.
4. **Crafting list.** Add a `{ categoryId: weapons, kind: transform, id }` rule to [`activities.yaml`](../../packages/domain/src/worlds/base/config/first-playable/activities.yaml).
5. **Picture.** Set the row's `icon` to `category.melee-weapons`, `category.ranged-weapons` or `category.ammunition` for the shared symbol. A `resource.*` icon shows as a letter in the Unreal player. Once the weapon has its own [published picture](#1-pictures), add its line to `itemArt` in [`presentation.ts`](../../packages/domain/src/worlds/base/presentation.ts).
6. **Contract.** Add the row to [Weapons](../worlds/base/weapons.md).
7. Run `pnpm config:generate`, `pnpm config:check` and `pnpm typecheck`. Rebuild the server, start a new world, make the weapon, equip it and hit something.

Do not add a weapon-specific branch to the server or client. If a weapon needs behavior that no field expresses, design that behavior as a field with a second real user.

## Changes that make this content-only

**Item rows accept the existing weapon fields.** `compileBaseMaterialConfiguration` accepted only `melee`. It also accepts `execution` by name, `rangedWeapon` and `ammunition`. The name resolves to `BASE_ATTACK_EXECUTION`, so timing values have one source. Range checks stay in the server's `valid()` functions and `validateEquipment`, which already refuse a bad definition before a world exists.

**Ammunition kinds are open.** The TypeScript types listed `stone` and `arrow`. Rust already compared any safe identifier. The types now match Rust, so `bolt` needs no code.

**`learning` decides who knows a method.** The generator passes only elementary methods to the residents. The world installer teaches elementary and player methods to the player and gives written ones to nobody.

**Written methods create their own records.** `installMethodRecord` builds the readable item for a method: name, wording and the exact method it teaches. The field sling record and all written methods use it. `stockSmithSatchel` then puts one of each written record in the satchel with the salvaged iron. The satchel is one item in the cache, so the two occupants gain one visible item rather than six.

**The inventory shows weapon facts.** Item definitions have always carried `characteristics`, and the Unreal inventory has always drawn them, but the Rust server sent only the hands an item fills. The server resolves each authored path (`melee.damage`) to a value once, when it installs the definition, and sends the result with the item. Chance is authored as a percentage. No value is copied into a save, and the page needs no new lookup.

## Performance

| Path                     | Effect                                                                                                                                |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------- |
| Simulation step          | None. No new system or per-step work                                                                                                  |
| Resident decisions       | None for the four residents. Kest and Orin can see one more item, the satchel, in the cache                                           |
| Someone carrying weapons | One attack choice for each carried melee weapon and visible living target. This already existed; more weapons make it easier to reach |
| World start              | 13 more definitions, 13 more methods and 5 records, installed once                                                                    |
| Inventory page           | About 300 bytes for each weapon shown ([WPN-L04](../limits/weapons.md#wpn-l04--weapon-facts-in-the-inventory))                        |

**Experiment — residents who know weapon methods (WPN06).** Uncertain and not enabled. Change only the `learning` value of the eight early methods from `authored-player` to `authored-elementary`, then compare matched resident decisions before and after: request size, latency, cost, and whether residents still choose sensible work. Keep the change only if decisions are no worse and residents use the weapons in a way a player notices.

**Experiment — early and iron damage (WPN07).** The values are untested in play. Compare one change at a time against the same opponent and distance.

## Show weapons in the Unreal player

Not built. The Unreal player draws no held item in ordinary play. A fitted knife appears during a strike for one character, through an opt-in trial. Build in this order; each step is useful alone.

### 1. Pictures

Render each finished model at one angle and light on a transparent 512-pixel square with the shared script in the [weapon study](../../art-direction/studies/2026-12-25-frontier-weapons/README.md). Publish the pictures to the `runtime` collection, public, at `apps/client/src/design-system/gildmoss/art/world/base/items/<file>.png` following [Publish an exact revision](../asset-workflow.md#publish-an-exact-revision). Add them to `assets/locks/development.json` and point `itemArt` at them. Packaging picks up pinned pictures; the server needs no change.

### 2. A weapon in the hand

- **Meshes.** Publish the GLBs to the `runtime` collection. List them in a catalogue under `apps/client/src/props/art-study/` and in `selections.json`, as the existing knife is. `apps/unreal/tools/package.py` imports them. Flip the green channel of the normal maps.
- **Which weapon.** Add `heldAppearance` next to `wornAppearance` in the protocol and the Rust views: the appearance names of the items equipped to a hand, main hand first. The world authors one appearance per item beside `itemArt`. Send it for the player's own body, and for another body only when the viewer's own sight produced that body's `carried` fact in `reception/visual_source.rs`. Never derive it from hidden state.
- **Attachment.** `RefreshCombatMount` attaches a mesh to a bone with an offset. Generalize its table from one item for each body model to a lookup by appearance, with one hand offset per body rig. The exported `SOCKET_GripPrimary` empty gives the grip point; bake it into the offset table during packaging because the importer drops empties. Characters built with Mutable use a separate component (`OpenLegendMutableCharacter.cpp`), so attach to its body skeleton.
- **Stale weapons.** Clear the mount when the appearance leaves the list, the body model changes or sight ends. Test a quick swap between two weapons.

### 3. On the ground

A dropped item becomes a pile with no appearance (`execution/inventory/drop.rs`). When a pile holds exactly one kind of item, send that item's appearance. Keep the ordinary pile otherwise. Changing contents must update it, so derive it in the view and save nothing.

### 4. Swings and shots

People need one swing, one thrust and one overhead clip, chosen by the item's timing name and played to its real preparation and recovery. [CTR13](../maintainers/combat-and-threat-responses.md#physical-combat-contact-delivery) owns striking surfaces and [CTR11](../maintainers/combat-and-threat-responses.md#physical-combat-contact-delivery) owns drawing a projectile in flight. Do not start a second system for either.

## Verification

- `pnpm config:check`, `pnpm typecheck` and the server build pass.
- In a new world with AI spending at zero: every weapon can be equipped by a person with free hands, both-hand weapons displace a shield, and each weapon injures a target at its reach and not beyond it.
- Each early method consumes its listed materials and makes its item. Each written method is unavailable until its record is read.
- The staff sling spends a stone and the crossbow spends a bolt. A crossbow refuses arrows.
- Saving and reopening keeps an equipped weapon, a learned written method and the satchel's remaining contents.
- The inventory lists each weapon's facts.

## Decisions

| Decision                                                    | Reason                                                                                          |
| ----------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| All three spear designs are used, as separate weapons       | They form a natural wood, flint, iron progression                                               |
| The found Lookout spear takes the forged iron design        | It is the reward of the first expedition and should look better than anything a player can make |
| Iron is salvaged and worked cold                            | A forge needs fuel, ore and heat rules the world lacks                                          |
| Advanced methods are guarded, not timed or level-gated      | The world has no levels. The Watchpost already offers a fight, a talk or a theft                |
| A stone can work iron                                       | The Camp hammer is a single item that anyone may have taken                                     |
| Residents start without these methods                       | Cost and focus of every AI decision                                                             |
| Existing knife, spear, club and hammer values are unchanged | They are tuned against animals and defenses already in play                                     |

## Maintained records

- Implementation: [weapon tasks](../maintainers/weapons.md).
- Limits and constraints: [weapon limits](../limits/weapons.md).
- Related contract: [Weapons](../worlds/base/weapons.md), [making and materials](../worlds/base/first-playable-survival.md), [physical contact](physical-combat-contact-tech-design.md).

## Project resync

**State on December 25, 2026.** Being built; see the tracker for each task.

**References in use.** Item and method sources, `presentation.ts`, `watchpost.ts`, `method-records.ts` and `world.ts` under `packages/domain/src/worlds/base/`; `native/simulation/src/install/inventory/facts.rs`; [weapon study](../../art-direction/studies/2026-12-25-frontier-weapons/README.md).
