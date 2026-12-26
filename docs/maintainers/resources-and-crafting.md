# Resources, metals and making things — RCR

**Status: stages 1 and 2 of the specification are built, December 25, 2026. The lost mines come next. What still has to be built or checked is open below.** The [feature specification](../features/resources-and-crafting/README.md) owns behavior, and the [technical design](../projects/resources-and-crafting-tech-design.md) owns how it is built. The [bundled world profile](../worlds/base/resources-and-crafting.md) owns materials, amounts and values. [Limits](../limits/resources-and-crafting.md) records bounds. [DG39](needs-design.md#dg39--resources-metals-and-crafting) records the design decision.

Trees, loose rock and digging stay with [NRD](destructible-environment.md), animals and food with [CS](changing-supplies.md), fire with [HM](heat-and-materials.md), and houses with [ND07](needs-design.md#nd07--editable-buildings-that-become-usable-homes).

| Task  | Stage in the specification | Waits for      |
| ----- | -------------------------- | -------------- |
| RCR01 | 1                          | Nothing        |
| RCR02 | 1                          | Nothing        |
| RCR03 | 1                          | RCR02          |
| RCR04 | 1 and 2                    | RCR01, RCR03   |
| RCR05 | 1                          | RCR04          |
| RCR06 | 1 and 2                    | RCR02–RCR05    |
| RCR07 | 1 and 2                    | RCR04, RCR06   |
| RCR08 | Every stage                | Stages 1 and 2 |
| RCR13 | Before long play           | Nothing        |
| RCR09 | The lost mines             | RCR01, RCR04   |
| RCR12 | NPCs                       | RCR01          |
| RCR11 | More resources             | RCR09          |
| RCR10 | The lost mines, on foot    | RCR09, RCR-D12 |

**Who continues what.** On December 26, 2026 Mike limited this project to [natural resources and how people collect them](../features/resources-and-crafting/README.md#who-works-on-what). These stay here: RCR01, the rocks and piles in RCR07, the playthrough in RCR08, and RCR09 to RCR13. The open boxes in RCR02, RCR03, RCR05 and RCR06, worn gear in RCR07 and NPC metalwork in RCR08 go to the project that owns crafting.

**Next, in this order:** remaining RCR11 exploration resources (night glass, black oak, amber, river pearls) and remaining owned NRD play/cost checks, then final private S3 archive. (RCR13, RCR09, RCR12, RCR11 priority three, RCR08 solo balance on both maps and the RCR10 walkable gallery experiment are done.)

## RCR01 — Ore, clay and hide in the world

- [x] Ore rocks of eight kinds that give their ore and need the right tool.
- [x] Clay banks that fill again.
- [x] An empty clay bank says in its name that it is filling again.
- [x] Hide from wolves, deer and bears.
- [x] Both maps have their own ore and clay, placed by hand.
- [x] Every kind of deposit can be reached and worked on both maps.

**Exit:** with the right tools, one person can gather every material on each map.

## RCR02 — Workshop pieces people can place

- [x] Five pieces can be placed, built and taken down. Each faces its builder.
- [x] They refuse a blocked or uneven place with the reason, and leave a side to work from.
- [ ] They block walking, if [RCR-X2](../projects/resources-and-crafting-tech-design.md#experiments) holds up.
- [x] They are saved, loaded and sent to everyone who can see them.

**Exit:** a player builds a furnace, walks around it, leaves, returns, and takes it down again with nothing lost.

## RCR03 — Methods that need a workshop

- [x] A method can name the kind of piece it needs. It is refused with the reason when none is in reach, and stops if the person leaves.
- [x] Nothing being worn or held is used as material. Materials are spent when the work ends, so stopping loses nothing.
- [x] A long list of methods doesn't slow the game or its messages down ([RCR-X1](../projects/resources-and-crafting-tech-design.md#experiments)).

**Exit:** a sword can be forged beside an anvil and nowhere else.

## RCR04 — Materials, metals and everything made from them

- [x] Materials, bars, tools, weapons, armor, shields, arrows, storage and jewelry, with the values in the profile.
- [x] Metal picks and axes work faster on rock and trees.
- [x] Melting gives back half.

**Exit:** one person goes from bare hands to skysteel and orichalcum in one world.

## RCR05 — Armor

- [x] Worn pieces take their amount off blows and arrows that land where they cover, by [the armor rules](../features/resources-and-crafting/armor.md).
- [x] Shields of each metal guard by their own values.

**Exit:** the same blow on a covered and an uncovered part gives the two results in [the situations](../features/resources-and-crafting/situations.md#wearing-and-fighting).

## RCR06 — Making and building in the interface

- [x] The list opens on what can be made here, joins the metals of one shape, and names what is missing.
- [x] The build menu has the workshop pieces, with an outline that says why a place doesn't fit.
- [ ] Someone who isn't at the piece is told where to go. The panel offers to walk to a piece that is in sight. It can't yet offer one that the character only remembers.

**Exit:** a new player finds and makes a wanted thing without help, in two separate tries.

## RCR07 — How it looks and sounds

- [ ] Every ore rock, metal and workshop piece can be told apart at a glance (RCR-D9).
- [ ] Gear shows on the person who wears or holds it.
- [x] Work at a piece has a movement, and a furnace glows while it is used.
- [ ] Someone listens to the sounds of each piece at a normal volume. Building a piece has a movement of its own.

**Exit:** a player names the metal someone is wearing from across a camp.

## RCR08 — Play and cost

- [x] One full playthrough from bare hands to a rare metal on each map (`balance_journey.mjs` on December 26, 2026: reached both `skysteel_pick` and `erebite_pick`, plus `lime`, `slates` and `great_antler`, alive on both Main in 36.9 game hours / 1,652 m / 6 felled trees and South Ridge in 44.9 game hours / 1,857 m / 5 felled trees; see [measured playthroughs](../worlds/base/resources-and-crafting.md#measured-bare-hands-playthroughs-december-26-2026)). Added 3 southern riverside clay banks on South Ridge (8 total) from the balance audit.
- [x] Two people share one workshop, and one leaves in the middle.
- [ ] Answer [RCR-Q5 to RCR-Q13](../features/resources-and-crafting/open-questions.md#questions-to-settle-by-playing) with several people over several days.
- [ ] Bring NPCs into metalwork (RCR-D2). Goes to the project that owns crafting.

**Exit:** the questions have answers, or named reasons to keep waiting.

## RCR13 — The world keeps running while people work

Found on December 26, 2026 by playing the [packed checks](../../art-direction/studies/2026-12-25-natural-resources/README.md) on South Ridge at 8 times speed.

- [x] **The server must not stop.** Reproduced directly with a hungry wolf chasing a moving hare (`Work(Contract(Effects))` at 1,024 executions in 1 game second). Fixed the root cause across three places without raising the limit: removed redundant endpoint subdivision in `native/simulation/src/time/prediction.rs`, matched moving-strike horizontal stance distance to vertical capsule separation and slopes in `native/simulation/src/contact/motion.rs` and `packages/domain/src/strikes.ts`, and fixed 1-ULP waypoint consumption roundoff in `native/simulation/src/movement.rs`.
- [x] **Walk around someone who stands still.** Added bounded, observer-private two-leg detour around a perceived stationary body on open ground (`native/simulation/src/time/movement/passage/courtesy.rs` and `probes.rs`), preserving monotonic progress so clicking onto an occupied destination still holds steadily beside them without oscillation.

**Exit:** met on December 26, 2026 — South Ridge check (`ridge`) reached and worked all nine deposit kinds (`9 passed, 0 failed`) in 5 of 5 consecutive runs with 0 server stops, plus `wolfhare` reproducer, mid-bypass save/restart, `dig` (5/5), and `work` (34/34).

## RCR09 — Erebite and the lost mines

[The lost mines](../features/resources-and-crafting/lost-mines.md), worked from the mouth.

- [x] Four layers in one place. Each shows the next, needs its own tool and gives its fixed amount (`mine-rubble` → `mine-timber` → `erebite-seam` → `mine-deep-face` → `mine-worked-out` in `natural-resources.ts`).
- [x] One mine on Main and a second on South Ridge, with spoil heaps, hollows and mouths that belong together (`lost-mines.ts` + `deposits.ts`). Nearest rare rock is 26.5 m away; the two mines are 110.1 m apart.
- [x] Looking closely at a clue says what it is (`POST /api/attention` reveals physical descriptions for hollows, spoil heaps, stone hammer, antler pick and cut bank steps without spoiling erebite).
- [x] Erebite ore, bar and pick (`workshop-goods.yaml`, `metalwork.yaml`, `activities.yaml`). The pick opens the deep face (`tools: { erebite_pick: 1 }` directly; both `steel_pick` and `skysteel_pick` are refused). Skysteel's description now calls it the sharpest instead of the hardest.
- [x] A few NPCs have heard of a mine, each in their own words (Ada, Peacock Mercenary and Mara Reed in `people.yaml`, merged privately into `actorKnowledge` by `world.ts`). None is stated as fact, and none leaks to the player view.
- [x] The mouth, its layers, a spoil heap and a hollow can be told apart from ordinary rock at a glance (`workshop.py` and `made_goods.py` stand-in models and icons inspected cold; erebite is obsidian-black with a deep violet shine, clearly darker than iron).

**Exit:** met on December 26, 2026 — `mine` (`26 passed, 0 failed`), `mine_ridge` (`5 passed, 0 failed`), `dig` (`5 passed, 0 failed`), and `work` (`34 passed, 0 failed`) verified clues, close-look inspection, all 4 layers and exact yields, tool refusals at every tier (including both steel and skysteel refused on the deep face), smelting, forging, melting, restart persistence with visible worked-out landmark names, and private NPC hearsay beliefs. Packaged Unreal client visuals for the new models still await a packaged-client look pass.

## RCR10 — Walking down into a mine

- [x] Prepare RCR-D12 with one small gallery as an [experiment](../projects/resources-and-crafting-tech-design.md#experiments): a roof overhead, darkness notes, the camera, acoustics, a route in and out, and a fall of rock that opens the way when cleared (`ScenerySolid` + `SceneryBarriers` inside `StructureScene`, test gallery beside Main lost mine at `x = 78..88, z = 62..67`, `+0` `LA138` surfaces, `+4` blockers, `+847 B` `view.json`).
- [x] Decide from it whether to build the rest, and bring the result to Mike. **Recommendation: keep the gallery and `SceneryBarriers` seam on; expand to full multi-room underground mines only after darkness/light (`RCR-D4`), orthographic overhead roof cutaway, and a packaged Unreal camera/audio pass.**

**Exit:** met on December 26, 2026 — two live players walked into the roofed gallery, confirmed stone-wall and rockfall sight/movement blocking, cleared the rockfall into 6 stone, walked past it into the inner chamber to inspect the squared roof pillar, restarted the server, walked back out to daylight and re-entered cleanly (`rcr10_gallery` 23/23, plus `dig` 5/5, `mine` 26/26, `ridge` 9/9, zero tick-speed regression). AI-enabled muffled cross-wall speech and packaged Unreal client camera/shadow look remain to be checked with AI and a packaged client.

## RCR11 — More resources, farther out

- [x] Add the [next resources](../features/resources-and-crafting/resources.md#farther-out-better-things) one at a time, those that another project waits for first: **limestone** → **lime** in the kiln (for Construction mortar and white plaster), **slate** → **slates** at the workbench with downhill stream-bed shingle clues (for Construction fireproof roofs, writing boards and whetstones), **great antler** in outer stag woods (for Weapons/Crafting bows, handles and hall trophies), **night glass** in far-edge volcanic flows (for Weapons/Crafting keen brittle blades and dark mirrors), **black oak** in outer damp bog lowlands with dark-stained bog seep clues (for Construction/Crafting great beams, chests and carved doors, iron axe+), **amber** in conifer gravel wash beds (for Crafting/Light beads and sweet smoke, bare hands, washes back in 5–7 days), and **river pearls** in cold outer riverbank mussel beds (for jewelry and gifts without a smith, bare hands, return in 6–8 days). Each has its own country band, distinct cold-inspected stand-in look, tool tier, yield and at least two agreed uses ([RCR-D14](../projects/resources-and-crafting-tech-design.md#where-the-new-resources-lie-rcr-d14)).
- [x] Lower what a new world sends to a player on South Ridge before adding much there. Reduced from 3.37 MB `view.json` (12,201 / 12,288 scenery) to **2.20 MB** `view.json` (**2.23 MB** live view, **9,467 / 12,288** scenery; **2.21 MB** after adding all seven new resources) and Main from 1.25 MB to **1.02 MB** by rounding scenery coordinates/sizes to 1 mm and thinning South Ridge's redundant overlapping `meadow-clump` patches while preserving every tree, rock and deposit ([Checks on cost](../projects/resources-and-crafting-tech-design.md#checks-on-cost)).
- [x] What grows, washes up or is shed comes back. Shed great antlers leave a visible bare stag rub (`antler.rub`, 7–10 game days), searched amber gravel beds leave a visible searched hollow (`amber.dug`, 5–7 game days), and searched river mussel beds leave a visible resting bed (`pearl.empty`, 6–8 game days)—all using the existing undisturbed growth rules and verified live on a real server through restart and live regrowth.

**Exit:** met on December 26, 2026 — all seven new country resources verified one by one on both Main and South Ridge (`rcr11_limestone` 9/9 + 4/4, `rcr11_slate` 10/10 + 5/5, `rcr11_antler` 9/9 incl. live regrowth + 5/5, `rcr11_night_glass` 8/8 + 6/6, `rcr11_black_oak` 11/11 + 8/8, `rcr11_amber` 9/9 incl. live wash-in + 6/6, `rcr11_pearl` 9/9 incl. live regrowth + 6/6, plus `dig` 5/5, `work` 34/34, `ridge` 9/9). Remaining stage-gated items (marble, salt, resin, reeds/turf, sand, beeswax, wool/flax, dyes, grain) stay queued for later stages or larger maps.

## RCR12 — NPCs who dig and mine

- [x] An NPC who lacks something and sees a rock, clay bank or ore they have the tool for can choose to work it, as they can a tree (`native/simulation/src/capture/npc_candidates/felling.rs` widened under `RCR-D13`, gated on a known method input, active personal goal, or recent non-revoked heard speech; active direct `work-scenery`/`gather`/`harvest` actions also excluded alongside planned tasks).
- [x] They stop when they have enough, and remember and share where they saw it (loose ground piles are offered first so `lacks` suppresses a second rock/bank while fresh stock lies at hand and once carried; `agency.rs`, `commands/run/scenery.rs`, and `movement/advance/scenery.rs` record non-falling deposit stances in `actor.agency.places` deduplicated by label so existing `RememberedPlaces` walk-back and spoken directions work without crowding).
- [x] The list of choices stays short. Measured before and after across eight saved main-map situations ([RCR-X3](../verification/embodied-survival.md#rock-clay-and-ore-offered-rcr-x3)): idle NPCs gain +0 offers / +0 bytes, each valid reason adds +1 offer (+199 to +217 bytes) at 5.5–7.4 ms preparation time, and weak tools or already-carried stock add +0 offers.

**Exit:** met on December 26, 2026 — verified by RCR-X3 before/after candidate comparison across all eight saved situations and live-server E2E (`rcr12_e2e`, `23 passed, 0 failed`) at $0 AI cost. Real-model selection behavior remains unmeasured.

## Later stages

Light and glass, cloth and color, the table, and fine building each start with [their own design task](../features/resources-and-crafting/open-questions.md#design-tasks).
