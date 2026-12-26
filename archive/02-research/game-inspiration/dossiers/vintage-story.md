# Vintage Story — full-game research dossier (G160)

**Scope:** Anego Studios' standalone PC voxel survival sandbox (*Vintage Story*, Windows/Linux/macOS), covering development through the **v1.18–v1.22** story, traversal, and mechanical updates (*The Resonance Archives*, *The Journey*, *Story Chapter 2: Redux* [.NET 8 migration], and **v1.22.0 [April 21, 2026, `.NET 10` migration] through v1.22.8 [December 21, 2026 security patch]** *"Fishing, Mechanisms, Metalworking and More!"*). Separate studio titles (*Project Glint*, *Project Nex*) and the ancestral *Minecraft* mod (*Vintagecraft*) are kept distinct as production context. **Research date:** December 25, 2026. **Current pass:** Full R01–R15 source-research pass + independent audit remediation + [October 13 economics, enjoyment, lore and creation amendment](../research-economics-engagement-and-creation.md); tracked in the [December 25 scoped ledger](../research-progress-openlegend-adjacent-2026-12-25.md). No firsthand gameplay, source-code audit, Steam-storefront listing (the game is intentionally not on Steam), or private financial accounts were inspected.

*Vintage Story* is one of the clearest modern benchmarks for **turning physical craft, seasonal survival, material geology, and voxel architecture into genuine gameplay decisions rather than abstract menu clicks**. Where many block sandboxes treat wood, stone, and iron as near-instant crafting-grid tokens, *Vintage Story* stretches technological epochs—Stone, Copper, Bronze, Iron, Steel—across physical knapping, voxel clay-forming, charcoal pits, bloomeries, wind-driven helve hammers, multi-week leather tanning, soil nutrient management, cellars, and four-season winter preparation, all layered beneath a slowly uncovered post-apocalyptic temporal mystery. Its strongest warning for Open Legend is equally concrete: **tactile depth and unforgiving ecology can create profound ownership for one audience while producing early-game RNG frustration, punitive wildlife deaths, and tedious mob combat for another**, proving why deliberate friction requires readable feedback, fair telegraphing, and accessible counterplay.

This is desk research and design analysis, not a hands-on playtest or accepted Open Legend contract. Worked situations in §5 are explicitly constructed from documented game rules. Major narrative spoilers begin in §8.

---

## 1. Identity, version boundaries, and player promise (R01)

- **Developer & publisher:** Anego Studios (co-founded by Tyron and Irena Madlener; development started April 5, 2016 after branching from Tyron's *Minecraft* mod *Vintagecraft*). [S01][S02]
- **Distribution & platforms:** Standalone PC purchase for Windows, Linux, and macOS via the official web shop (`vintagestory.at`) and Humble Bundle Store; removed from itch.io in August 2025 after a public payout dispute. **Intentionally absent from Steam** at the research cutoff. [S02][S03][S04]
- **Major release boundaries:**
  - **Core sandbox foundation:** Deep wilderness survival, geology/prospecting, metallurgy through steel, mechanical wind power, chiseling microblocks, seasons, animal domestication, and temporal mechanics. [S01][S05]
  - **v1.18 — *Lore Update: The Resonance Archives*:** Added the first large authored underground story dungeon (Chapter 1), shifting the game from pure sandbox plus scattered books into multi-location narrative exploration. [S06]
  - **v1.20 — *Lore Update: The Journey* (January 2025):** Added tameable/rideable elk mounts (saddles, bridles, saddlebags, bone-flute calling), buildable sailboats capable of carrying small entities/mounts across oceans, and deadlier wilderness threats (*Bowtorn*, *Shiver*) with updated pathfinding. [S07]
  - **v1.21 — *Story Chapter 2: Redux* (August 2025):** Continued the authored narrative arc with expanded lore locations and migrated the engine backend to **.NET 8** (materially impacting C# mod compilation and performance). [S06][S20]
  - **v1.22 — *"Fishing, Mechanisms, Metalworking and More!"* (`v1.22.0` April 21, 2026 – `v1.22.8` December 21, 2026 security patch):** Migrated the runtime and C# mod SDK further to **`.NET 10`** alongside a massive 700+-change update adding full freshwater **fishing** (animated reeling and fish pie recipes), **waterwheels**, large windmills, in-wall axles, spur gears, and rapids generation; **grindstones**, blade sharpening, quenching, and tempering; forge/anvil metal-tier tracking; redesigned visual shelf/crate storage; and Arctic Hunter cold-weather gear. [S20][S21]
  - **Separate studio projects (not *Vintage Story* rules):** *Project Glint* (a block-adventure RPG led by ex-*Hytale* developers hired by Anego Studios after Riot's *Hytale* cancellation, originally discussed as an adventure mode before spinning off) and *Project Nex* (a separate *Gothic*-inspired open-world action RPG). Neither represents delivered *Vintage Story* vanilla mechanics. [S02][S08]
- **The player promise:** Wake up as an ageless, tall, blue-skinned **Seraph** in a lush yet eerie wilderness reclaimed from a shattered civilization. Survive first days with flint and reed baskets; master historical craft chains; carve insulated cellars and greenhouses to survive brutal winters; prospect geological strata for tin, copper, iron, and coal; harness wind to automate heavy smithing; and piece together why reality itself fractures during blood-red **Temporal Storms**.
- **First session vs. established play:**
  - *First session:* Foraging berries and loose flint, knapping a knife and axe, harvesting reeds for hand baskets, surviving wolves/bears and nightfall drifters, firing basic clay bowls/vessels in pit kilns, and frantically searching for 40 surface copper nuggets or panning gravel before winter approaches. [S01][S09]
  - *Established play:* Designing sealed stone cellars and glass greenhouses, rotating crops across N/P/K soil profiles, domesticating livestock across three+ generations, prospecting deep ore seams, operating windmills tied to helve hammers and querns, building intricately chiseled architecture, sailing or riding elk across continents to story landmarks, and surviving or farming high-tier Temporal Storms. [S05][S07][S10]
- **Configurable world rules:** Crucially, *Vintage Story* exposes extensive world-generation presets (*Standard*, *Exploration*, *Wilderness Survival*, *Homo Sapiens*—which removes lore/temporal/drifter elements for pure historical survival—and *Creative*) plus granular toggles for hunger rate, temporal storms, grace periods, death item-drop rules, and creature hostility. Community reception repeatedly notes that vanilla default difficulty is harsh and that tuning world rules is a standard player strategy. [S09][S11]

---

## 2. Player actions and major mechanics (R02)

### Character identity, classes, and traits

Players customize a Seraph's voice instrument, skin tone, hair, and starting clothing, and select one of **six official character classes** (optionally disabled in world settings so everyone plays without class locks). Each class pairs positive capabilities with material drawbacks rather than offering pure power bonuses: [S05]

| Class | Core strengths / exclusive access | Balancing drawbacks |
| --- | --- | --- |
| **Commoner** | Blank-slate baseline (15 HP); no mechanical buffs or debuffs | No class-exclusive recipes or bonuses |
| **Hunter** | Stronger ranged damage, faster movement/tracking, better butchering yield, exclusive **crude bow** and **recurve bow** recipes | Weaker melee/ore mining; poorer claustrophobic/underground affinity |
| **Malefactor** | Reduced animal detection range, better foraging/loot from cracked vessels, exclusive sling | Lower melee damage and slightly lower health |
| **Clockmaker** | Faster movement, reduced temporal/mechanical vulnerability, ability to repair/hack locusts, exclusive tuning spear | Lower baseline health (12.5 HP) and weaker melee combat |
| **Blackguard** | Highest baseline health (20 HP), stronger melee and heavy-armor handling, exclusive Blackguard sword/shield recipes | Higher hunger rate and foraging/farming yield penalties |
| **Tailor** | Cloth/clothing repair efficiency and exclusive warm/decorative garment recipes | Lower combat and mining effectiveness |

Unlike RPGs with XP bars or skill trees, *Vintage Story* uses **zero character leveling or XP unlocks**. Progression is strictly physical, infrastructural, and player-knowledge-driven: what you can accomplish depends on your tools, alloys, facilities, stored food, nutrition state, clothing insulation, and mastery of geological/crafting procedures. [S01][S05]

### Physical, in-world crafting chains

Rather than abstracting crafting into instant 3×3 recipes, *Vintage Story* makes foundational crafts spatial, tactile, and multi-stage: [S01][S05]

- **Knapping:** Placing flint or knappable stone on the ground opens a flat voxel grid; striking away individual sub-voxels physically carves an axe head, knife blade, shovel, or spearhead. [S01]
- **Clay forming & pit kilns:** Raw clay is built up layer-by-layer in a 3D voxel workspace into bowls, cooking pots, storage vessels, crocks, crucibles, and molds. Unfired pottery is useless until packed into a pit with dry grass, sticks, and firewood (or peat/coal) and left to burn for many in-game hours—where rain or nearby flammable roofs create real spatial hazards. [S01]
- **Metallurgy (Copper → Bronze → Iron → Steel):**
  - *Casting (Copper/Bronze):* Crush ore nuggets, load a clay crucible over a charcoal fire, pour molten metal into fired molds, and cool. Bronze requires alloying copper with tin, bismuth+zinc, or gold+silver. [S05]
  - *Anvil smithing:* Heat ingots in a forge until glowing, place them on an anvil, and manually move/split metal voxels with a hammer into tool heads, saws, shears, lamellae, or chainmail sheets. [S01][S05]
  - *Iron bloomeries:* Iron melts too hot for crucibles; players build a brick **bloomery** chimney packed with crushed iron ore and charcoal, fire it, break open the chimney to retrieve slag-choked **iron blooms**, and hammer out the slag manually or under a mechanical helve hammer. [S05]
  - *Steel cementation:* Build a multi-block **cementation furnace** with refractory bricks, pack iron ingots inside a sealed stone "coffin" surrounded by crushed charcoal, and sustain intense coal/coke heat for dozens of in-game hours to carburize iron into **blister steel**, which must then be refined on an anvil. [S05]
- **Leatherworking & textile chains:** Hides require scraping, soaking in slaked limewater (from ground limestone/chalk/shells) or borax to strip hair, soaking in weak tannin then strong tannin (extracted from oak/acacia/redwood bark in water barrels), and finishing into leather—spanning multiple in-game days per batch. Flax requires growing, harvesting fibers, spinning twine, and weaving linen for sails, gambesons, and bandages. [S05]
- **Beekeeping:** Locating wild bee swarms by sound, placing empty ceramic skeps near flowers to propagate colonies, and harvesting honeycomb yields beeswax (crucial for candles and sealing food crocks) and honey (nutrition and food preservation). [S05]

### Geology, prospecting, and mining

Rock types generate in realistic regional geological strata (igneous, sedimentary, metamorphic layers), and specific ores only spawn inside matching host rocks. Players use a **Prospecting Pickaxe** in two distinct modes: *Density Search* (sampling three nearby rock blocks to compute chunk-wide probability readings—e.g., "Very High Cassiterite," "Minute Native Copper") and *Node Search* (detecting actual nearby ore tiles within a short radius while tunneling). Mining also involves cave-in risk when optional soil/rock instability is enabled, darkness management, and temporal stability drain at deep altitudes. [S05]

### Seasons, climate, agriculture, nutrition, and room physics

- **Latitude and seasons:** Planetary tilt and north–south latitude govern temperatures, snow cover, daylight length, and growing windows across Spring, Summer, Autumn, and Winter. Surviving winter demands warm tailored clothing, indoor heating, and preserved food reserves. [S01]
- **Soil nutrients (N / P / K):** Farmland tracks Nitrogen, Phosphorus, and Potassium independently; crops deplete specific nutrients and require crop rotation, fallow recovery, or fertilizer (compost, bonemeal, saltpeter, potash). [S01]
- **Nutrition and Max HP:** Satiety (up to 1,500 points) measures immediate fullness, while five separate nutrient bars—**Protein, Vegetable, Grain, Fruit, and Dairy**—govern maximum health. Every 100 satiety gained adds 40 points to that food's category (only when satiety is not already capped). Each fully topped category adds **+2.5 HP** to base health (15 HP for Commoner/Hunter, 20 HP for Blackguard, 12.5 HP for Clockmaker), enabling up to **+12.5 HP bonus** (27.5 HP for a Commoner). Neglecting diet leaves a well-fed player fragile in combat. [S12]
- **Sealed rooms, cellars, greenhouses, and chiseling:** Building geometry directly drives physical simulation. Enclosed rooms retain warmth; **cellars** built from high-insulation materials (packed dirt, rammed earth, stone, brick—rather than excessive wood/glass) drastically slow food spoilage, compounded further by storing sealed crocks (wax or fat-sealed cooked meals) inside ceramic **Storage Vessels**. **Greenhouses** with sufficient glass roof coverage raise interior crop temperatures during cold months. Crucially, the **chisel** lets players carve blocks down to 1/16th-voxel microblocks for custom architecture and furniture—yet any chiseled boundary block must retain **at least 50% (`≥ 50%`) of its voxel volume** with at least one nearly solid face (inward or outward—up to ~32 missing sub-voxels permitted), or the room/cellar/greenhouse seal breaks! [S10]

### Animal domestication, traversal, and mechanical power

- **Multi-generational domestication:** Wild animals (pigs, bighorn sheep, chickens) lured into pens begin at Generation 0–1 as skittish or aggressive; breeding them across successive generations gradually reduces aggression/flee behavior until **Generation 3+** animals stop attacking unprovoked and allow safe milking (milking rejection drops from 95% at Gen 0 → 66% at Gen 1 → 33% at Gen 2 → **0% at Gen 3+**), making them docile livestock suitable for milk, cheese, wool, eggs, and reliable meat (with Generation 5 further allowing small animals to be caught in reed baskets). [S10]
- **Wind & water power, fishing, and blade care (through v1.22):** Wind speed fluctuates dynamically with weather and altitude; sail-equipped windmills—and, as of **v1.22 (April 2026)**, **waterwheels** built along generated river rapids, large windmills, in-wall axles, and spur gears—connect via clutches and transmissions to drive **querns** (grinding grain, lime, pigments, bone), **pulverizers** (crushing refractory ores), and **helve hammers** (automating heavy bloom/plate smithing). v1.22 also added **freshwater fishing** (with animated reeling and fish-pie culinary chains), **grindstones, blade sharpening, quenching, and tempering** (deepening tool maintenance beyond simple durability), and redesigned visual shelf/crate storage. [S05][S20][S21]
- **Traversal:** On-foot exploration across vast continents gives way to **translocators** (ancient underground point-to-point portals repaired with temporal/metal components), **elk mounts** with saddlebags and bone-flute recall (v1.20), and **sailboats** (v1.20) capable of oceanic voyages carrying mounts and supplies. [S07]

### Combat, wildlife, temporal hazards, and death

- **Combat:** First-person melee (spears, falx blades, clubs, shields with active blocking), bows, slings, thrown spears, and tiered armor (improvised wood/reed, leather, gambeson, lamellar, chain, brigandine, plate—where heavier armor slows movement, increases hunger drain, and impairs healing/ranged accuracy). [S05][S09]
- **Hostile ecology & Temporal mechanics:** Surface predators (wolves, bears) hunt with high lethality and subtle cues; underground caves and low-light nights spawn **Drifters**, **Bowtorn** (ranged bone-hurlers), and **Shivers** (v1.20). Standing in unstable areas or near glowing **Temporal Rifts** drains the player's **Temporal Stability** gear; emptying it warps audio-visual perception and increases hostility. Periodic **Temporal Storms** turn the sky rust-red, crash stability, and spawn high-tier creatures directly nearby—forcing sheltering, bunker defense, or high-risk combat for rare gears. [S01][S07][S09]
- **Death & recovery:** Under standard rules, death drops gear at the corpse location (with configurable despawn timers) and returns the player to world spawn—or a bound respawn point set by consuming a rare **Temporal Gear** (limited uses by default). Dying far from base before obtaining a Temporal Gear causes punishing 10–15 minute recovery runs. [S09][S10]

### Explicit mechanical absences

*Vintage Story* has **no NPC village workforce, companion party AI, faction diplomacy, dialogue-driven quest branching, romance/family lineage, player-cast spellbook magic, or character XP/skill trees**. Human presence in the world is limited to scattered stationary **Traders** in wagons and a small number of authored story NPCs (such as Tobias). [S01][S13]

---

## 3. Items, entities, and composition (R03)

*Vintage Story*'s item ecosystem is governed by **material properties, perishability, container synergy, and multi-stage transformation** rather than procedural loot rarity colors:

- **Tools & durability tiers:** Flint/stone → Copper → Tin/Bismuth/Black Bronze → Iron → Meteoric Iron → Steel. Each metal tier gates higher mining hardness (e.g., iron requires bronze pickaxes; bauxite/ilmenite/quartz chains gate refractory bricks for steel) and dramatically extends durability and work speed. [S05]
- **Storage & carrying constraints:** Inventory space is intentionally tight—four bag slots upgrade from cattail hand baskets → hunter backpacks → linen sacks → tanned leather backpacks → sturdy leather backpacks, plus elk saddlebags and boat cargo (v1.20). Containers placed in the world (reed chests, wooden chests, trunks, barrels, storage vessels, shelves, tool racks) carry physical spoilage and bulk rules rather than acting as universal magic banks. [S05][S07][S10]
- **Culinary composition:** Cooking pots combine up to four ingredient slots (meats, vegetables, grains, fruits, mushrooms, honey) into stews or porridges whose total satiety and multi-category nutrition reflect exact inputs. Pouring meals into clay **crocks** and sealing them with animal fat or beeswax multiplies shelf life—extending into years inside an insulated cellar! Pie baking and multi-stage cheese-making (curdling milk with a pickled vegetable, salting, linen-pressing, shelf-ripening into cheddar or blue cheese, and beeswaxing to double cellar shelf life) add further preservation chains. [S01][S10][S12]
- **Armor tradeoffs:** Armor protects against tiered enemy attacks (each mob tier pierces lower-tier armor more easily), yet heavy metal armor imposes concrete penalties on movement speed, healing effectiveness, hunger burn, and ranged accuracy—preventing one universal "always wear maximum plate" optimum during foraging or scouting. [S05]
- **Temporal & Jonas devices:** **Rusty Gears** act as trader currency; **Temporal Gears** set respawn points, restore stability, and repair translocators; late-game salvaged **Jonas parts** construct extraordinary lore-anchored machines (such as night-vision masks, rift wards, or return-home teleporters) that feel earned precisely because ordinary survival remains grounded. [S06][S13]

---

## 4. Progression, fictional economy, time, and replay loops (R04)

### Fictional economy as gameplay

- **Resource sources & bottlenecks:** Early bottlenecks are **surface copper nuggets, clay, lime/borax (for leather), and flax fibers**. Mid-game bottlenecks shift to **tin/bismuth/zinc (for bronze), iron veins, charcoal/peat fuel, and time/food spoilage**. Late-game bottlenecks center on **bauxite/fireclay/olivine/quartz for steel cementation** and **Jonas components / Rusty Gears** for ancient technology. [S01][S05][S13]
- **NPC Trader economy (Rusty Gears):** Specialized Traders (Agriculture, Artisan, Building Materials, Clothing, Commodities, Furniture, Luxuries, Survival Goods, Treasure Hunter) inhabit scattered roadside wagons with rotating stock and buy-lists denominated in **Rusty Gears**. Traders solve regional geological scarcity (buying lime, clothing, or rare seeds when your biome lacks them) without turning the world into a liquid universal marketplace. [S13]
- **Multiplayer player economy:** On multiplayer servers, class specialization (e.g., Tailor clothing, Blackguard combat gear, Clockmaker repairs, Hunter bows) combined with regional ore/rock distribution naturally creates real trade incentives between settlements—an economy driven by geography and craft time rather than artificial auction-house sinks. [S05]
- **Separation from monetization:** There are zero microtransactions, cosmetic shops, paid currencies, or subscriptions in the base game. Server hosting is optional and separate (self-hosted or paid monthly via Anego's simple hosting or third-party hosts). [S03]

### Time, loss, rebuilding, and return loops

- **Calendar as structural pressure:** Default months run 9 in-game days (configurable), giving players a visible deadline between spring start and first frost. Time is never merely cosmetic: barrels take days to tan leather, crops take weeks to mature, steel takes dozens of hours to fire, and winter shuts down outdoor foraging/farming. [S01][S05]
- **What survives vs. what is lost:** Death does not erase your built homestead, cellar stores, wind infrastructure, or player knowledge, though unrecovered corpse drops (on default timers) can wipe expensive metal tools and armor. Because **Temporal Gear respawns are finite** by default, reckless deaths far from home carry real logistical cost rather than trivial quick-loads. [S09][S10]
- **Why players return vs. stop:** Long-term appeal comes from completing self-directed multi-season engineering projects (a working steelworks, a chiseled manor, a Gen-3+ dairy herd, an automated windmill tower, or conquering the Resonance Archives and Chapter 2 landmarks). Play can stall once steel and food abundance eliminate survival urgency, prompting players to start fresh worlds with harsher presets, install overhaul mods, or join seasonal multiplayer roleplay/civilization servers. [S09][S14]

---

## 5. Worked interactions and concrete situations (R05)

*All seven situations below are explicitly constructed from documented rules (v1.18–v1.22) to show cross-system coupling; they are not firsthand play logs.*

1. **Winter survival via cellar + crock + nutrition coupling**
   - *Intention:* Survive a sub-zero winter with full combat health while mining.
   - *Conditions:* Late autumn; harvested carrots, turnips, spelt, and hunted pork; clay, beeswax, and stone available.
   - *Actions:* Build an enclosed stone cellar below ground, fire clay crocks and storage vessels in pit kilns, cook balanced multi-ingredient stews, seal crocks with beeswax, and store them inside vessels in the cellar.
   - *Interaction:* Insulated stone walls + dark enclosure + ceramic vessel + sealed crock stack multiplicative spoilage reductions, preserving autumn harvests across winter while keeping Protein, Vegetable, and Grain bars high (+7.5 HP toward max health).
   - *Result → Next decision:* Instead of spending winter desperately hunting wolves, the player can invest winter days in deep smelting, chiseling, and tailoring warm furs.
   - *Limitation/counterexample:* If the player ambitiously chisels decorative alcoves into the cellar wall until a boundary block drops below 50% voxel volume, the room silently loses its sealed cellar bonus and food rots prematurely unless checked with room-debug or spoilage tooltips. [S10][S12]

2. **Prospecting a bronze bottleneck across rock strata**
   - *Intention:* Advance from Copper to Bronze to mine Iron.
   - *Conditions:* Player has a copper pickaxe and prospecting pickaxe, but their starting granite region shows no tin (cassiterite).
   - *Actions:* Use Density Search across wide terrain transects, cross into an adjacent geological province, locate a "High" reading for cassiterite (or bismuthinite + sphalerite for bismuth bronze), sink vertical shafts, and switch to Node Search to pinpoint the ore disk.
   - *Interaction:* Regional geology dictates travel; prospecting transforms blind digging into structured spatial deduction, while cave depth increases Temporal Stability drain and Drifter/Bowtorn ambush risk.
   - *Result → Next decision:* Haul crushed ore back (constrained by basket/backpack slots), cast a bronze pickaxe and anvil, and unlock iron mining—or build a road/translocator/elk route to the mining outpost.
   - *Limitation/counterexample:* Unlucky world-gen RNG can force hours of walking across empty strata before finding tin or lime, creating one of the most cited frustration spikes in community threads. [S05][S09]

3. **Wind-powered automation of iron blooms**
   - *Intention:* Mass-produce iron tools and armor plates without spending an entire evening manually hammering blooms.
   - *Conditions:* Iron ore mined, refractory bloomery constructed, flax farmed and woven into linen sails, tall tower site exposed to wind.
   - *Actions:* Fire multiple bloomeries to yield iron blooms, build a high windmill tower with geared axles running down to a smithy, attach a clutch and **helve hammer**, reheat blooms in a forge, and place them on the automated anvil.
   - *Interaction:* Flax agriculture (linen sails) + forestry/carpentry (axles/gears) + weather simulation (wind speed) + metallurgy (bloom temperature) converge into physical labor delegation.
   - *Result → Next decision:* Automated hammering frees the player to manage charcoal pits, build a cementation furnace for steel, or prepare an expedition to the Resonance Archives.
   - *Limitation/counterexample:* Calm weather drops wind torque to zero; without high rotor placement, multi-sail arrays, or geared torque-vs-speed tradeoffs, the hammer stalls while blooms cool. [S05]

4. **Multi-generational livestock domestication for Dairy HP**
   - *Intention:* Unlock reliable milk and cheese to fill the fifth nutrition bar (+2.5 HP).
   - *Conditions:* Wild bighorn sheep located in hills; fences, troughs, and grain/vegetable feed prepared.
   - *Actions:* Trap a ewe and ram in a fenced paddock, fill feeding troughs, wait through pregnancy/growth cycles across multiple generations, and cull aggressive Gen 0–2 stock once docile Gen 3+ offspring mature.
   - *Interaction:* Behavior AI actually changes across biological generations—Gen 0 ewes reject milking 95% of the time and flee or attack when approached, whereas Gen 3+ ewes reach 0% milking rejection and permit safe daily milking, feeding cheese-making and max-health scaling.
   - *Result → Next decision:* Build a ripening shelf in the cellar for waxed cheddar, turning a long multi-season investment into portable expedition nutrition.
   - *Limitation/counterexample:* A single unlit gap or steep snowdrift letting a wolf climb into the pen during winter can slaughter weeks of breeding progress overnight. [S09][S10][S12]

5. **Temporal Storm sheltering vs. high-risk gear harvesting**
   - *Intention:* Survive a heavy Temporal Storm—or profit from it.
   - *Conditions:* Warning message announces an approaching storm; player has copper/bronze gear, bandages, and either a tight bunker or an open courtyard.
   - *Actions:* Either wall into a 1×2 safe room / sleep through (if settings allow) to wait out warped visuals and aggressive spawns, OR prepare a defensive kill-corridor with shields, spears, and poultices to fight high-tier drifters/bowtorn/shivers.
   - *Interaction:* Temporal instability overrides ordinary lighting spawn-suppression rules, breaking normal base safety assumptions and showcasing the towering silhouette of "Dave" in the rust-red horizon.
   - *Result → Next decision:* Surviving yields Rusty Gears, Temporal Gears, and flax fibers—funding trader purchases or respawn anchors—while poorly prepared defense risks a chaotic death loop inside one's own base.
   - *Limitation/counterexample:* Many players dislike the unavoidable sensory distortion and spongey drifter spawns during storms, leading them to disable Temporal Storms in world configuration entirely. [S01][S09]

6. **Cross-continental story expedition with elk and sailboat (v1.20+ / v1.21+)**
   - *Intention:* Reach a distant Chapter 2 story landmark (or, in v1.21+ with a wild-tamed elk, the Resonance Archives) thousands of blocks across sea and wilderness.
   - *Conditions:* Story coordinates obtained via the Treasure Hunter trader; sailboat constructed; tamed elk equipped with saddlebags (purchased from the Treasure Hunter for 50–100 Rusty Gears after completing the Resonance Archives in v1.20+, or captured as a wild calf and saddle-broken in v1.21+); sealed crocks, bandages, lanterns, and armor packed.
   - *Actions:* Load the elk and cargo onto the sailboat, sail across oceans, disembark on the distant shore, ride overland while calling the elk with a bone flute, set a forward Temporal Gear respawn anchor, and descend into the authored subterranean complex.
   - *Interaction:* Long-term domestic preparation (pottery, cooking, tanning, shipbuilding, mount care) directly powers authored narrative adventure—bridging sandbox homesteading and hand-built dungeon exploration.
   - *Result → Next decision:* Recover Jonas lore books, schematics, and artifacts that reframe the world's history and unlock late-game devices back home.
   - *Limitation/counterexample:* Losing a boat or dying without binding a local Temporal Gear turns an ambitious journey into a brutal multi-thousand-block setback. [S06][S07][S10]

7. **Early-game predator ambush and corpse-run friction (counterexample)**
   - *Intention:* Scout dense temperate forest on Day 2 for clay and berry bushes.
   - *Conditions:* Unarmored Commoner with flint spear, no Temporal Gear bound, world spawn 10 minutes away.
   - *Actions:* Push through brush without clear audio warning; two wolves lunge from foliage and kill the player in two hits.
   - *Interaction:* Subtle predator telegraphing + high raw bite damage + unarmored 15 HP baseline + distant default spawn create an abrupt, non-negotiable failure state.
   - *Result → Next decision:* Run 10 minutes naked to recover flint tools before despawn—or abandon the seed / lower creature hostility in world settings.
   - *Limitation/counterexample:* Demonstrates how realistic fragility without clear sensory warning reads as unfair "jump-scare" punishment rather than tense wilderness mastery. [S09]

---

## 6. People, AI, social systems, and multiplayer (R06)

- **NPCs & AI boundaries:** Vanilla *Vintage Story* is intentionally lonely. Wildlife (wolves, bears, boars, moose, deer, sheep, chickens, locusts) follow territorial, pack, grazing, flee/aggro, and generational domestication routines. Hostile rust entities (Drifters, Bowtorn, Shivers) pursue, throw rocks/projectiles, or ambush based on darkness, depth, and temporal instability. Human NPCs are limited to stationary roadside **Traders** (fixed dialogue/barter interfaces inside wagons, protected by claim boundaries) and select authored story figures like **Tobias**. There are **no simulated NPC schedules, village economies, companion followers, or dynamic social memory**. [S01][S07][S13]
- **Multiplayer & cooperative structure:** Native dedicated servers (Windows/Linux, self-hosted or rented via Anego's simple hosting or third-party hosts like CreeperHost, Host Havoc, Nodecraft, Flux) support small friend co-ops up to large 50–100+ player civilization/roleplay servers. [S03]
  - *Land claiming:* Built-in chunk/cuboid land-claim commands protect player structures and chests on public servers without requiring external plugins.
  - *Natural division of labor:* Because smithing, leatherworking, farming, cooking, prospecting, tailoring, and building each demand substantial real time and benefit from class exclusives, cooperative groups naturally specialize into real village roles (the smith, the cook/farmer, the explorer/prospector, the tailor/builder).
  - *Mod synchronization:* Servers push/sync required ModDB mods seamlessly for joining clients, drastically lowering multiplayer onboarding friction compared to manual modpack assembly. [S14]
- **Solo value:** Fully playable offline and solo, with world settings allowing solo players to disable class-exclusive recipe locks so one person can access all crafts. [S05]

---

## 7. Art, audio, interface, and feel (R07)

- **Visual language & technical polish:** Although superficially grouped with block voxel games, *Vintage Story* achieves a markedly richer, painterly medieval-wilderness look via custom C#/.NET OpenGL rendering, detailed 16×16–32×32 earth-toned textures, swaying foliage, volumetric fog/god rays, dynamic seasonal color shifts (lush greens → autumn golds → snow-blanketed winter), water reflections, and 1/16th-voxel microblock chiseling. *Rock Paper Shotgun* explicitly praised its massive build height (up to 1,024 blocks), distant views, and smooth, lag-free optimization compared to *Minecraft*. [S15][S16]
- **Audio & atmosphere:** Minimalist, melancholic ambient instrumentation intertwines with diegetic survival audio—wind howling through sails, bees buzzing near wild hives (which players literally track by ear!), sizzling clay kilns, anvil hammer strikes, and unnerving metallic grinding/distortions during Temporal Storms. Conversely, player feedback frequently criticizes wolves and bears for lacking reliable pre-aggro audio cues in dense brush. [S05][S09]
- **Interface & diegetic tactile feel:** Performing knapping, clay-shaping, smithing, pouring molten metal, stacking firewood piles, and inspecting sealed vessels directly in 3D space makes objects feel physically present rather than abstract menu icons. The built-in searchable **Survival Handbook (`H` key)** documents nearly every recipe, block, and progression mechanic natively in-game, partially cushioning the steep learning curve—though newcomers still report heavy initial wiki reliance for prospecting, metallurgy, and cellar rules. [S01][S16]

---

## 8. Story, narrative, and deep lore (R08 — Major Spoilers)

*Warning: Major spoilers below for the environmental lore, Resonance Archives (v1.18), and post-apocalyptic cosmology.*

- **Cosmology & the Catastrophe:** Centuries before play begins, a sophisticated medieval-industrial-alchemical human civilization flourished—featuring feudal nobility, guilds, towering subterranean archives, and groundbreaking temporal/resonance research. A creeping, reality-corrupting blight called **the Rot** threatened to extinguish human life. [S13]
- **Jonas Falx & the Salvation Engine:** **Jonas Falx**, a brilliant noble-born engineer and alchemist of House Falx (son of Lord Ingmar Falx, befriending common-born farmhand Tobias in childhood), pioneered resonance devices, cupronickel mechanisms, and temporal manipulation to arrest the Rot or engineer an escape across time. Inside centers like the **Resonance Archives**, political conflict raged between Falx's researchers and arrogant nobles who tampered with the machinery to preserve themselves first (chronicled in found books and tapestries such as *The Spy and the Sparrow* and *The Danger of Temporality*). Their miscalculation and Falx's desperate activation of the "Great Work" fractured reality itself, tearing open a breach into the terrifying **Rust World**—mutating trapped humans into grotesque **Drifters** and collapsing civilization. [S13]
- **Who the Seraphs are:** Players are not magical elves or native wildlife; **Seraphs** are former humans who worked near Jonas Falx when the machine fired, hurled centuries forward through broken time and transformed into tall, blue-skinned, ageless beings attuned to temporal anomalies and ancient translocators. [S13]
- **Named figures & mysteries:**
  - **Tobias:** A key surviving witness encountered in his cave/outpost whose dialogue anchors the temporal gap and reacts with shock upon meeting a Seraph. [S13]
  - **Dave:** The community-named towering, multi-legged mechanical-organic colossus glimpsed stalking the rust-red mist during severe Temporal Storms—visually echoing resonance machinery and hinting at a horrifying fusion of Jonas technology and Rust corruption. [S13]
  - **Traders & Rusty Gears:** Ordinary surviving humans live in scattered trader wagons, viewing Seraphs with cautious curiosity. They hoard **Rusty Gears** as currency because their precision micro-engineering—remnants of Falx's lost automated industry—cannot be reproduced in the ruined world. [S13]
- **How lore connects to actual play:** Lore is not divorced from survival mechanics. Temporal Storms, Temporal Gears (respawn/stability), Rusty Gears (trader economy), translocators (fast travel), salvaged Jonas parts (late-game gear), and multi-thousand-block expeditions to authored dungeons like the **Resonance Archives** directly tie world history to material capability and risk. At the same time, *Vintage Story* respects players who ignore the plot—even offering the **Homo Sapiens** preset to strip out eldritch/lore layers completely for pure historical survival. [S06][S11][S13]

---

## 9. Production and development (R09)

- **Origin & independence:** Co-founded by Austrian developer **Tyron Madlener** and **Irena Madlener** (Anego Studios). Development began April 5, 2016 as a clean-slate C#/.NET standalone engine after Tyron outgrew the modding limits of *Minecraft* (*Vintagecraft*, itself inspired by *TerraFirmaCraft*). [S01][S02][S15]
- **Technical architecture (evidenced):** Custom C# (.NET — migrated to **.NET 8** in v1.21 and **`.NET 10`** in v1.22) voxel engine designed from day one around **moddability, data-driven JSON assets, high render performance, and native Windows/Linux/macOS support**—putting core game content inside the same modular JSON/C# mod pipeline exposed to external modders. [S03][S15][S20]
- **Team growth & multi-project expansion:** Funded entirely from organic game sales without external publisher control or venture capital, Anego Studios expanded to **22+ full-time and part-time team members** by 2025–2026 across three internal lines: ongoing *Vintage Story* development, *Project Nex* (solo-led *Gothic*-inspired RPG), and *Project Glint* (block-adventure RPG staffed by former *Hytale* leads including Goblin, codename_B, ElsewhereHere, Bob Nelson, and Chris Thursten recruited after Riot cancelled *Hytale* in mid-2025—prior to *Hytale*'s later founder re-acquisition). [S02][S08]
- **Iteration style:** Long-running public pre-release / Early Access cadence with transparent devblogs, public release-candidate testing, and deep community-driven updates (e.g., adding narrative dungeons in 1.18, mounts/sailboats in 1.20, story expansion in 1.21) without chasing hype-driven release deadlines. [S06][S07]

---

## 10. Marketing, distribution, promotion, and virality (R10)

- **Anti-Steam direct-distribution model:** Anego Studios deliberately avoided Steam throughout development to keep 100% of direct store margins (avoiding Valve's 30% cut), preserve its own **generous 2-week / 10-hour refund policy** (with manual review of edge cases), avoid algorithmic discount pressure, and allow flexible licensing (including discounted 4-pack Family Packs at ~18.75–20% off). [S02][S03][S17]
- **No-sale pricing philosophy:** Priced cleanly at **€20.00 EUR (VAT included)** directly on `vintagestory.at` (**$26.50 USD** on the Humble Store; 4-account Family Packs priced at **€65.00 EUR** direct, an exact 18.75% discount), *Vintage Story* famously **does not run seasonal Steam-style discounts**, eliminating buyer hesitation around "waiting for a 50% sale." [S02][S17][S22]
- **Storefront risk — the August 2025 itch.io dispute:** In August 2025, Anego Studios publicly pulled *Vintage Story* from **itch.io**, reporting that the platform had withheld a **"six-figure sum"** in unpaid revenue share for over three months—a backlog coinciding with broader itch.io administrative gridlock following Visa/Mastercard adult-content de-indexing rather than a conflict unique to Anego. The controversy generated substantial mainstream gaming press coverage (*AV Club*, *Game Developer*) and consolidated official distribution onto `vintagestory.at` and the Humble Store. [S04][S23]
- **Organic discovery & creator wave:** Without major paid ad campaigns, discovery compounded through long-form YouTube survival series ("100 Days in Vintage Story"), *TerraFirmaCraft* word-of-mouth, glowing editorial spotlights (e.g., Chris Livingston in *PC Gamer*, Nov 2024; *Rock Paper Shotgun*'s "Have You Played"), and a major 2025 community influx when disappointed *Hytale* followers sought an ambitious voxel RPG sandbox—amplified when Anego publicly hired veteran *Hytale* developers. [S02][S08][S15][S18]

---

## 11. Commercial and participation context (R11)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *Vintage Story* standalone PC base game (direct web shop `vintagestory.at`, Humble Bundle Store, and historical itch.io sales through August 2025). Excludes separate third-party server hosting and unreleased studio projects (*Project Glint*, *Project Nex*). |
| **Measurement period** | Cumulative history from 2016 public release through late 2025 / December 2026 qualitative indicators; specific itch.io payout dispute covered a ~3-month window ending August 2025. |
| **Metric and currency** | Paid copies / withheld storefront payout share (USD/EUR); no audited lifetime revenue or net-profit disclosure. |
| **Reported results** | Early historical milestone exceeded **20,000+ copies**; subsequent steady word-of-mouth scaling into hundreds of daily copies and hundreds of thousands of cumulative buyers reported in community/press synthesis (no live official lifetime counter). In August 2025, Anego Studios publicly stated itch.io owed a **"six-figure sum"** (≥ $100,000) accumulated over **three months** on just that secondary storefront. [S02][S04][S17] |
| **Estimated revenue** | **Lifetime total: not estimable defensibly from available public evidence.** *Bounded partial signal:* A single secondary storefront (itch.io) generating ≥ $100,000 in net developer payouts over one 3-month mid-2025 period implies an annualized run-rate across all storefronts (dominated by direct `vintagestory.at` + Humble) plausibly in the **low-to-mid single-digit millions USD/year** during its 2025–2026 surge; however, exact channel mix, historical pre-2024 volumes, Family Pack shares, taxes, and refunds are undisclosed, so no single lifetime figure is fabricated. [S02][S04] |
| **Method and assumptions** | Avoids multiplying unverified user estimates by list price. Uses the only hard recent financial floor (≥ $100k owed by itch.io over 3 months, Aug 2025) plus observable studio staffing (**22+ team members** funded solely by game revenues without VC/publisher funding) as triangulated viability bounds. |
| **Confidence and uncertainty** | **High confidence** in bootstrapped commercial self-sustainability and multi-project reinvestment capacity; **low precision** on exact lifetime units, cumulative gross/net dollars, corporate profit margins, and cash reserves because Anego Studios is private and off Steam (blocking SteamDB/review-multiplier estimators). |
| **Costs and sustainability** | Bootstrapped since 2016; grew from founders to **22+ full- and part-time staff** spanning three simultaneous projects (*Vintage Story*, *Project Glint*, *Project Nex*) with zero external VC debt, evidencing strong historical cash generation and reinvestment capacity (while exact current net profit margins and retained cash reserves remain undisclosed). Continuing costs cover developer payroll, official ModDB/account/hosting infrastructure, and payment processing. [S02] |
| **Judgment** | **Clear commercial success for an independent self-published studio.** Proves a deeply differentiated niche PC game can thrive—and fund multi-project expansion—entirely outside Steam when it commands intense community advocacy and retains ~95%+ of direct web-store receipts (alongside lower-fee Humble Store sales). Evidence that could revise this judgment: audited unit/revenue disclosures or financial stress from funding *Project Glint* and *Project Nex*. |

### Economic explanation

*Vintage Story*'s economic resilience rests on four mutually reinforcing choices: (1) **sharp product differentiation** as the uncompromising, well-optimized survival-craft counterpart to *Minecraft*, insulating it from generic survival-game churn; (2) **direct-to-player revenue capture** (~95% direct web-store retention after payment processing fees vs. ~70% on Steam, alongside Humble Store distribution) plus a no-discount pricing stance that preserves per-unit realization; (3) **trust-building buyer policies** (10-hour / 2-week refund window and generous mod/server freedom) that lower hesitation on an unfamiliar off-Steam checkout; and (4) **long-tail word-of-mouth compounding** driven by creator videos, modding longevity, and major 2025 ecosystem shocks (*Hytale*'s temporary cancellation). Counterexplanation to preserve: staying off Steam undeniably caps mainstream casual discovery—its multi-million-dollar indie success could be even larger on Steam, or conversely could have suffered from harsher casual-buyer negative-review friction on Steam's 2-hour refund window. [S02][S03][S09]

---

## 12. Reception, reviews, and player feedback (R12)

### Editorial and written evaluations

*Evidence limit:* Because *Vintage Story* remains in independent pre-1.0 development and intentionally skips Steam, traditional scored Metacritic reviews from outlets like IGN or Eurogamer are absent. The five distinct named written editorial features and impressions below represent verified independent press evaluations (Trustpilot and Backloggd user aggregations are tracked separately under player testimony below):

| Source / context | What worked for the writer | What resisted or concerned the writer |
| --- | --- | --- |
| **Chris Livingston, *PC Gamer* (Nov 26, 2024 feature)** [S18] | Called it a "new survival game obsession"; praised the deceptive *Minecraft*-like exterior hiding deep knapping, spoilage, multi-stage smelting, and flexible world customization (including peaceful options). | Noted the uncompromising early complexity and the discovery barrier of remaining absent from Steam. |
| **Ollie Toms, *Rock Paper Shotgun* (Apr 2, 2020; *"Have you played… Vintage Story?"*)** [S15] | Praised it as an antidote to *Minecraft* burnout; highlighted exceptional engine optimization, 1,024-block build height, massive render distances without chunk lag, and tactile foraging/pottery/knapping. | Framed its hardcore survival cadence as demanding patience rather than casual instant gratification. |
| **Callum Self, *PCGamesN* (Feb 2, 2026 feature)** [S24] | Celebrated how *"Vintage Story takes the concept of Minecraft's voxel-style world and makes you scared of everything - and that's why I truly love it"*; pitched it to players finding *Minecraft* and *Hytale* too forgiving. | Underscored how brutally punishing and intimidating early survival feels for casual sandbox visitors. |
| **Andrej Barovic, *Destructoid* (Nov 24, 2025 comparative industry essay)** [S25] | In a comparative commentary primarily focused on *Hytale*'s revival, cited *Vintage Story* alongside it as a serious hardcore survival alternative to *Minecraft* with grounded technological eras (Stone through Iron/Steel) and physical craft. | Noted that its steep learning curve and deliberate pace target hardcore survivalists rather than casual or younger *Minecraft* crowds. |
| **Liam Dawe (Squires-Hand), *GamingOnLinux* (Oct 12, 2018; Sept 2, 2019; 2025–2026 updates)** [S16] | Consistently praised native Linux performance, visual atmosphere, food spoilage/preservation depth, and steady mechanical expansion (fishing, waterwheels, grindstones, metallurgy) evolving its *TerraFirmaCraft* roots. | Tracked escalating system complexity and demanding early survival balance across major releases. |

### Direct player testimony (Reddit, Trustpilot, Backloggd & community accounts)

*Non-Steam qualification:* Because *Vintage Story* is not sold on Steam, there is no Steam review surface; the contrasting testimony below draws from recurring `r/VintageStory`, official forum, Trustpilot, and Backloggd player-review accounts (qualitative evidence of sentiment polarity and friction points, not a prevalence census): [S09][S19]

- **What players love:** The emotional weight of earning your first copper pickaxe or steel ingot; cozy winter evenings spent cooking, chiseling, and tending cellars while snow howls outside; meaningful cooperative division of labor on multiplayer servers; and world-setting freedom. [S09]
- **Top recurring frustrations:**
  1. **Early-game resource RNG:** Spending hours roaming map tiles unable to locate surface copper nuggets, clay, or limestone—turning early curiosity into frustrating aimless searching. [S09]
  2. **Predator "jump-scares":** Wolves and bears hidden in dense bushes with minimal audio warning that kill unarmored players in two hits, triggering painful 10–15 minute naked corpse runs before a Temporal Gear is found. [S09]
  3. **Vanilla combat & Drifters:** Widely criticized as the weakest pillar of vanilla play—high-HP "spongey" rust mobs spawning relentlessly in caves and storms, accurate rock-throwing drifters frustrating spear kiting, and poor loot-to-risk ratio early on. Many players install *Combat Overhaul* or dial down/disable temporal storms and mob aggression in world creation. [S09][S14]

### Why play is enjoyable, compelling, repetitive, or abandoned

- **Moment-to-moment & medium-term appeal:** *Vintage Story* turns ordinary domestic craft into tangible skill and pride. Goal (*survive winter / forge iron*) → multi-step physical preparation (*forage, fire kilns, prospect strata, weave sails*) → real environmental uncertainty (*seasons, weather, spoilage, cave danger*) → durable physical transformation (*a stocked cellar, a turning windmill, a chiseled hall*) → expanded ambition (*steel, ocean voyages, story archives*). [S01][S05][S07]
- **Where the loop falters:** Friction stops feeling meaningful when failure feels blind or arbitrary (unheard wolf ambushes, barren prospecting RNG, spongey low-reward cave mobs) or when post-steel abundance removes survival stakes without NPC society or dynamic political/character conflict to sustain new human goals. [S09]

---

## 13. Creation, modding, and R15 investigation (R15)

**R15 Applicability Gate: YES (PC, Windows/Linux/macOS; assessed December 25, 2026).** Demonstrated, sustained, massive modding adoption via the official **Vintage Story ModDB** (`mods.vintagestory.at`), where top projects surpass **1.2 million downloads** and shared framework libraries power large public servers. [S14]

### 1. Three-level creation distinction & what creators can change

- **Level 1 — Play/build within game rules:** Voxel building plus 1/16th-scale microblock **chiseling** lets ordinary players sculpt intricate architecture, furniture, and statues natively (bound by room-insulation voxel thresholds). [S10]
- **Level 2 — Data/asset authoring:** Official **JSON asset & JSON patching** system lets creators add or rebalance blocks, items, recipes, worldgen, loot, and textures without compiling code; **VS Model Creator** (official standalone tool) authors and animates matching voxel/sub-pixel 3D models. [S03]
- **Level 3 — Code/systems extension:** Full **C# (.NET) Modding API** exposes virtually every game subsystem (combat, nutrition, cooking, AI, worldgen, custom UI) because Anego builds its own vanilla content on the same modular engine architecture. (Mods extend exposed APIs/assemblies; this is not open-source redistribution of the commercial core engine license.) [S03][S14]

### 2. Platform provides vs. creator supplies

| Platform / engine provides (*Vintage Story*) | Creator / modder must supply |
| --- | --- |
| High-performance C# voxel renderer, physics, networking, room/weather simulation, and land claims | New gameplay design, balanced recipes/stats, and coherent aesthetic fit |
| Official **ModDB** repository, account-linked in-game mod manager, and automatic server-to-client mod download/version sync | Dependency declarations (`modinfo.json`), cross-version maintenance, and conflict testing |
| **JSON patching engine** (preserving base assets cleanly) and **VS Model Creator** for custom models/animations | Custom 3D models, textures, C# behavior classes, and localization |
| Shared runtime mod loader | Shared library abstractions (*Overhaul Lib*, *Config Lib*, *A Culinary Artillery*) and bug-report support |

### 3. Representative community work

- **Better Ruins** (1.2M+ downloads): Massive worldgen expansion adding hundreds of detailed surface and subterranean ruins with environmental storytelling and loot. [S14]
- **Primitive Survival** (by SpearAndFang): Deep early-game wilderness expansion adding fishing, trapping, irrigation, stairs/platforms, and survival tools. [S14]
- **Carry On**: Essential QoL mod allowing players to physically hoist and carry full chests, crates, and barrels without emptying them—transforming nomadic and base-reorganization play. [S14]
- **Expanded Foods** (by l33tmaan) + **A Culinary Artillery**: Multi-stage culinary overhaul introducing kitchenware, doughs, curing, cheeses, and expanded meal preservation. [S14]
- **Combat Overhaul** (+ *Overhaul Lib*): Systemic overhaul replacing vanilla melee/ranged feel with revamped hitboxes, weapon handling, and animations—directly addressing vanilla combat criticism. [S09][S14]

### 4. Concrete creation-to-play workflows (constructed from official documentation)

1. *Novice authoring path (JSON / VS Model Creator):* Create a mod folder with `modinfo.json`, sculpt a custom smoking rack in **VS Model Creator**, export JSON shape/textures, and write a declarative JSON block/recipe definition or JSON patch altering vanilla meat-curing times—with zero code compilation required. [S03]
2. *Expert authoring path (C# `.NET 10` code plugin for `v1.22+`, up from `.NET 8` in `v1.21`):* Reference the game's `.NET 10` API assemblies to implement a custom C# `BlockEntity` tick behavior, custom combat mechanic, or worldgen system compiled into a `.dll` alongside JSON assets. [S03][S20]
3. *Local preview, packaging & publishing:* Drop the package into the local `Mods/` folder, test rendering, crafting, cellar interaction, and save/reload integrity in a local world, then zip and upload to **ModDB** tagged with exact target game versions (e.g., `v1.22.x`) and required library dependencies.
4. *Player/server consumption & updates:* A dedicated server admin adds the mod ID (or clicks install in a ModDB-integrated host panel); joining players automatically download the matching version upon connecting. When a major game version shifts APIs, the mod author recompiles/re-tags the package and owns content bug reports while Anego owns core API regressions. [S03][S14]

### 5. Composition, governance, durability, incentives, and transfer limits

- **Mod vs. compatibility patch vs. server modpack (R15.2):** Standalone content/code mods add blocks, recipes, or C# systems; lightweight **JSON compatibility patches** reconcile conflicting recipes or nutrition values between two popular mods (e.g., *Expanded Foods* + *Primitive Survival*) without copying upstream assets; and **curated server modpacks** define pinned version manifests pushed automatically to joining clients via ModDB IDs rather than redistributing bundled third-party zips. [S03][S14]
- **Durability & failure mode (R15.4):** JSON patching avoids destructive whole-file overwrites, drastically reducing trivial conflicts compared to raw file replacement, yet major engine/version bumps (especially v1.21's **.NET 8** and v1.22's **`.NET 10`** runtime migrations plus mechanical/storage refactors) still break compiled C# mods and library dependencies (*Overhaul Lib*, *A Culinary Artillery*) until maintainers recompile; removing block-adding mods mid-save leaves missing-block `?` placeholders in worlds. [S03][S14][S20]
- **Distribution governance, permissions & IP boundaries (R15.5):** Anego Studios operates the official **ModDB** (`mods.vintagestory.at`) directly, pairing account-linked publishing with explicit per-mod open-source/redistribution licenses (commonly MIT, GPL, or All-Rights-Reserved). Community norms and ModDB moderation discourage unauthorized re-uploads ("modpack zip scraping")—encouraging dependency references instead—and restrict infringing third-party IP rips or malicious C# payloads. [S03][S14]
- **Creator incentives & unpaid production (R15.6):** Free access for players coexists with **unpaid volunteer production** by modders. No official paid-mod storefront or revenue-share cut exists; leading authors sustain multi-year frameworks out of personal gameplay passion, server-community stewardship, and voluntary off-platform patronage (Ko-fi/Patreon/GitHub Sponsors), while bearing ongoing volunteer maintenance burden across each `.NET` and major version update. [S14]
- **Open Legend boundary (R15.7):** *Vintage Story*'s clean separation between **data-driven JSON definitions/patches** and **engine mechanics** is directly inspiring for Open Legend's authored-world packages—whereas allowing arbitrary untrusted C#/.NET DLL execution violates Open Legend's strict generated-content and security boundaries ([AGENTS.md](../../../../AGENTS.md#boundaries)) and current-format validation stance ([Development save policy](../../../../AGENTS.md#development-save-policy)).

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *Vintage Story* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Multi-stage physical craft & material causality** (drying, firing, tanning, forging, sealing) | Make practical making feel earned and legible—raw materials visibly transforming across fire, heat, moisture, and time—without tedious pixel-clicking chores | Do not demand 20-minute repetitive micro-minigames or blind geological RNG searches before a player experiences core play | [Heat and materials (proposed DG20)](../../../../docs/worlds/base/heat-and-materials.md) · [Invention families](../../../../docs/worlds/base/invention-families.md) |
| **Physical shelter & storage physics** (insulated rooms, cellars, sealed crocks, chiseled ≥50% seal rule) | Future hypothesis beyond Main's current light canopies/wattle enclosures and proposed base food aging: evaluate whether enclosed-room thermal/spoilage rules earn their complexity | Avoid silent rule failure where one decorative tweak invalidates a room without clear player-readable feedback | [Editable shelters](../../../../docs/worlds/base/editable-shelters.md) · [Changing supplies (proposed DG19)](../../../../docs/worlds/base/changing-supplies.md) |
| **Five-group nutrition driving Max HP** (distinct from raw fullness) | Give meal variety and food preservation genuine expedition payoff beyond base Food and chronic nourishment-deficit hours | Do not overload basic survival with opaque math if players lack clear visual cues of what their body needs | [Survival](../../../../docs/worlds/base/survival.md) · [Food and hunger](../../../../docs/features/food-and-hunger.md) · [Changing supplies (proposed DG19)](../../../../docs/worlds/base/changing-supplies.md) · [River fishing](../../../../docs/worlds/base/river-fishing.md) |
| **Configurable world-rule presets** (*Homo Sapiens* vs. *Standard* vs. *Exploration*) | Validate Open Legend's authored-reality thesis: letting creators/hosts toggle threat intensity, supernatural layers, and death costs broadens who enjoys the same engine | Do not use "players can configure it away" as an excuse to ship poorly telegraphed default predators or clunky default combat | [Authored-reality design](../../../../AGENTS.md#engine-and-bundled-world-separation) · [Hosted-world ideas (idea)](../../../../docs/game-ideas/hosted-worlds-and-rule-profiles.md) |
| **Server-synced data-driven ModDB + JSON patches** | Make joining a custom authored world frictionless by synchronizing validated data packages automatically from host to client | Never import untrusted arbitrary C#/native DLL execution or abandon strict schema validation | [Boundaries](../../../../AGENTS.md#boundaries) |
| **Loneliness ceiling after self-sufficiency** | Highlights Open Legend's decisive differentiator: *Vintage Story*'s loop loses momentum after steel because the world lacks independent, motivated people with relationships, gossip, trade, and shared community stakes | Do not try to out-grind *Vintage Story* on industrial metallurgy when independent human lives and social consequences are Open Legend's sharper advantage | [Compelling characters](../../../../docs/projects/compelling-characters-feature-spec.md) · [Continuing communities (proposed DG17)](../../../../docs/worlds/base/continuing-communities.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (editions, v1.18–v1.22.8 boundaries incl. v1.21 .NET 8, v1.22 .NET 10 & Apr 2026 fishing/waterwheels/grindstones, Dec 21 security patch, non-Steam platforms, *Project Glint*/*Nex* separation, presets) |
| **R02** | §2 (6 classes/traits, knapping/pottery/metallurgy/leather/beekeeping, prospecting, seasons, N/P/K soil, 5-group nutrition/HP, cellars/greenhouses/chiseling, domestication, wind & v1.22 waterwheel power/fishing/blade care, combat, absences) |
| **R03** | §3 (metal tiers, bag/container limits, culinary sealing, armor tradeoffs, Rusty/Temporal Gears, Jonas devices) |
| **R04** | §4 (resource bottlenecks, Trader economy, multiplayer labor specialization, calendar pressure, death/respawn & return loops) |
| **R05** | §5 (7 labeled constructed cross-system situations including failure/counterexample cases) |
| **R06** | §6 (wildlife/hostile AI, stationary traders, absence of NPC settlements, dedicated servers, land claims, mod sync) |
| **R07** | §7 (voxel art/lighting, optimization, diegetic audio & predator-cue weakness, 3D tactile crafting, in-game Handbook) |
| **R08** | §8 (Seraphs, Jonas Falx, the Rot/Rust, Resonance Archives, Tobias, Dave, Traders/Rusty Gears, lore-to-play links) |
| **R09** | §9 (Anego Studios origin from *Vintagecraft*, custom C#/.NET engine, 22+ multi-project expansion, ex-*Hytale* hires) |
| **R10** | §10 (anti-Steam direct store, 2-week/10-hour refunds, no-sale pricing, Aug 2025 itch.io dispute, creator/Hytale tailwinds) |
| **R11** | §11 (October 13 commercial evidence table, bounded itch.io signal, studio sustainability, explicit lifetime non-estimability) |
| **R12** | §12 (5 written editorial/community-press perspectives, qualitative Reddit/community praise & frustrations, enjoyment/abandonment analysis) |
| **R13** | §14 (concrete Open Legend transfer table, failure modes, and existing owner links) |
| **R14** | §15 (annotated source register with retrieval boundary, coverage map, and reading routes) |
| **R15** | §13 (affirmative gate, 3-level creation split, platform-vs-creator table, 5 top mods, constructed workflow, durability/security limits) |

### Reading routes

- **Fast route (5 minutes):** §1 (identity & presets), §5 (situations 1, 3, and 7), §11 (non-Steam commercial model), and §14 (Open Legend lessons).
- **Crafting & building deep dive:** §§2–4 and §13 (chiseling, cellars, metallurgy, and JSON/ModDB authoring).
- **Lore route (spoilers):** §8 only after accepting story spoilers.

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary:* All sources below were accessed via grounded web search summaries and indexed excerpts on December 25, 2026; exact redirect-resolved canonical URLs and full unexcerpted page bodies were not directly fetched outside the search sandbox, and no hands-on gameplay or audited financial statements were inspected.

- **[S01]** Anego Studios official product overview (`vintagestory.at`, primary official site): origin from Tyron Madlener's *Vintagecraft* mod (April 5, 2016), Seraph premise, core knapping/pottery/smithing/seasons/temporal mechanics.
- **[S02]** Anego Studios studio page (`anegostudios.com`, primary official site): team expansion to 22+ full- and part-time members, bootstrapped self-funded model, non-Steam distribution stance, and separate studio lines (*Project Glint*, *Project Nex*).
- **[S03]** Official *Vintage Story* Modding API & store policy documentation (`vintagestory.at`, primary official docs): C#/.NET + JSON patching architecture, VS Model Creator, 2-week / 10-hour manual-review refund policy, and official/third-party hosting model.
- **[S04]** *The A.V. Club* (`avclub.com`, August 2025 news report): Anego Studios pulling *Vintage Story* from itch.io over a withheld "six-figure sum" across three months; continued sales on `vintagestory.at` and Humble Store.
- **[S05]** *Vintage Story* Official Wiki (`wiki.vintagestory.at`, community-maintained official wiki): 6 classes/traits, prospecting pickaxe Density/Node modes, bloomeries, helve hammers, cementation steel furnaces, windmills/gears, leatherworking, and beekeeping.
- **[S06]** Official *Vintage Story* devblogs (`vintagestory.at`, 2023–August 2025): v1.18 *Lore Update: The Resonance Archives* and v1.21 *Story Chapter 2: Redux* release notes.
- **[S07]** Official *Vintage Story* v1.20 *The Journey* release notes (`vintagestory.at`, January 2025): tameable elk mounts, saddlebags, bone flute, ocean sailboats carrying mounts, and Bowtorn/Shiver enemies.
- **[S08]** *PC Gamer* & *Rock Paper Shotgun* news reporting (`pcgamer.com`, `rockpapershotgun.com`, 2025): Anego Studios hiring former *Hytale* developers (Goblin, codename_B, ElsewhereHere, Bob Nelson, Chris Thursten) for an adventure project spinning off into *Project Glint*.
- **[S09]** `r/VintageStory` community discussions (`reddit.com`, qualitative player testimony): recurring praise (earned craft, cozy winter rhythm) and recurring complaints (early copper/clay RNG, wolf/bear ambush lethality, spongey cave drifters, corpse runs).
- **[S10]** *Vintage Story* Official Wiki — Room, Cellar & Husbandry documentation (`wiki.vintagestory.at`): 1/16th microblock chiseling, ≥50% voxel-volume + single-nearly-solid-face seal rule, `/rooms debug hi`, storage vessel + cellar stacking, Gen-3+ docile animal domestication, and Temporal Gear respawns.
- **[S11]** Official *Vintage Story* world-preset documentation (`vintagestory.at`): *Standard*, *Exploration*, *Wilderness Survival*, *Homo Sapiens*, and *Creative* presets.
- **[S12]** *Vintage Story* Official Wiki — Nutrition & Satiety (`wiki.vintagestory.at`): 5 nutrition categories (Protein, Vegetable, Grain, Fruit, Dairy), 1,500 max satiety, 40 nutrition per 100 satiety, 15/20/12.5 base HP, +2.5 HP per maxed category (+12.5 HP max).
- **[S13]** *Vintage Story* Official Wiki — Lore & Traders (`wiki.vintagestory.at`): Seraphs, Jonas Falx, the Rot/Rust World, Resonance Archives books/tapestries, Tobias, Dave, stationary human Traders, and Rusty Gears currency.
- **[S14]** Official *Vintage Story* ModDB (`mods.vintagestory.at`, primary official mod repository): ModDB licensing/governance, automatic server-to-client sync, *Better Ruins* (1.2M+ downloads), *Primitive Survival*, *Carry On*, *Expanded Foods* + *A Culinary Artillery*, and *Combat Overhaul* + *Overhaul Lib*.
- **[S15]** Ollie Toms, *Rock Paper Shotgun*, *"Have you played… Vintage Story?"* (April 2, 2020, `rockpapershotgun.com`, independent written editorial).
- **[S16]** Liam Dawe (Squires-Hand), *GamingOnLinux* (*"Vintage Story, a beautiful survival and building game on Linux"*, October 12, 2018; *"food spoilage, preservation and improved visuals"*, September 2, 2019; 2025–2026 release coverage, `gamingonlinux.com`, independent written press).
- **[S17]** Official *Vintage Story* Store (`vintagestory.at`, primary store): 4-account Family Pack (~18.75–20% discount), no-sale pricing philosophy, and historical 20,000+ early sales milestone.
- **[S18]** Chris Livingston, *PC Gamer*, *"My new survival game obsession looks like Minecraft but is way more complex—and you won't find it on Steam"* (November 26, 2024, `pcgamer.com`, independent written feature).
- **[S19]** Trustpilot (`trustpilot.com`) & Backloggd (`backloggd.com`): qualitative player-review aggregations contrasting hardcore survival praise against casual grind/pacing warnings.
- **[S20]** Official *Vintage Story* release notes (`vintagestory.at`, August 2025 & April 21 – December 21, 2026): v1.21 **.NET 8** migration and **v1.22.0–v1.22.8** (**.NET 10** migration, *"Fishing, Mechanisms, Metalworking and More!"* — freshwater fishing, waterwheels, large windmills, in-wall axles, spur gears, grindstones, blade sharpening/quenching/tempering, storage rework, Arctic Hunter gear, and Dec 21 v1.22.8 security patch).
- **[S21]** *BisectHosting* & official v1.22 changelog summaries (`bisecthosting.com`, `vintagestory.at`, April–December 2026): v1.22 700+-change mechanical, fishing, and server-hosting documentation.
- **[S22]** *IsThereAnyDeal* (`isthereanydeal.com`) & official regional store tracking: **€20.00 EUR (VAT included)** direct on `vintagestory.at` (**€65.00 EUR** 4-account Family Pack) and **$26.50 USD** on Humble Store no-discount pricing confirmation.
- **[S23]** *Game Developer* (`gamedeveloper.com`, August 2025 industry coverage): broader itch.io payout-backlog context coinciding with Visa/Mastercard adult-content de-indexing during Anego's withdrawal.
- **[S24]** Callum Self, *PCGamesN*, *"If you think Hytale and Minecraft are too easy, this underloved sandbox survival game will truly test your mettle"* (February 2, 2026, `pcgamesn.com`, independent written editorial).
- **[S25]** Andrej Barovic, *Destructoid*, *"Minecraft might finally get the competitor the industry so desperately needs"* (November 24, 2025, `destructoid.com`, comparative *Hytale*/*Vintage Story* industry commentary essay).
