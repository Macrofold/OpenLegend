# Wurm Online — full-game research dossier (G217)

**Scope:** Code Club AB / Gamethrill AB's persistent medieval terraforming sandbox MMORPG (*Wurm Online*, standalone Java/LWJGL client and Steam App ID `1179680`), covering 20+ years of live history from its 2002–2003 inception by Rolf Jansson and Markus "Notch" Persson through its June 2006 public release, 2012 v1.0, 2019 corporate acquisition, July 2020 Steam launch, June 2024 *Guidance* onboarding server, September 2025 *Docks & Goblin Camps*, June 2026 20th Anniversary, and July 21, 2026 Animation System Rework. Standalone buy-to-play sibling ***Wurm Unlimited*** (Steam App ID `366220`, permanently frozen at Patch 1.9.2.7 in January 2020) is tracked strictly separately for platform, commercial, and R15 modding comparison. **Research date:** December 25, 2026. **Current pass:** Full R01–R15 source-research pass plus the [October 13 economics, enjoyment, lore and creation amendment](../research-economics-engagement-and-creation.md); tracked in the [December 25 scoped ledger](../research-progress-openlegend-adjacent-2026-12-25.md). No firsthand gameplay, source-code inspection, or private internal server logs were accessed.

*Wurm Online* is the **living ancestor of the modern survival-crafting sandbox**—the literal Java precursor Markus "Notch" Persson co-created before founding *Minecraft*—and still arguably the most uncompromising simulation of **permanent, tile-by-tile physical world shaping, multi-step material craft, structural religious interdependence, and decade-scale player infrastructure** ever operated continuously as an MMO. Across 127 primary skills, players move literal dirt corner-by-corner to dig ocean canals, shore up underground mines with heavy wooden support beams against cave-ins, survey bridges in two-player teams with a dioptra and range pole, heat steel white-hot in charcoal forges, and excavate the server-recorded **Archaeology** of real disbanded player settlements years later. At the same time, its audited Swedish public-company filings (**~7–7.7M SEK / ~$650k–$750k USD/year** sustaining a profitable micro-studio on **~350–520 live concurrent players**), its infamous 1990s-style right-click UI cliff, and its **June 2023 corporate cash-shop and Deed Trader crisis** teach Open Legend both how deeply physical permanence and deliberate friction forge community—and exactly where archaic UX, digital-rent upkeep anxiety, and corporate extraction break player trust.

This is desk research and design analysis, not a hands-on playtest or accepted Open Legend contract. Worked situations in §5 are explicitly constructed from documented game rules. Major cosmology and world-history spoilers begin in §8.

---

## 1. Identity, version boundaries, and player promise (R01)

- **Creators & corporate lineage:** Co-founded in **2002–2003** by **Rolf Jansson** and **Markus "Notch" Persson** under **Mojang Specifications** (incorporated 2007 as *Mojang Specifications AB* in Sweden). When Notch departed in late 2007 (retaining the "Mojang" name for *Minecraft*), Jansson retained *Wurm Online* and renamed the studio *Onetoofree AB* and then **Code Club AB** (Swedish org. nr. `556729-7758`, originally Motala, Sweden). On **July 8, 2019**, Swedish publicly listed micro-cap **Game Chest Group AB** acquired an **82.9% majority stake** in Code Club AB for **~3.37M SEK (~$335,000–$355,000 USD across 2019–2026 SEK/USD FX)** in cash and shares, after which Jansson stepped down from active CEO operations. In **June 2025**, Game Chest Group AB officially rebranded to **Gamethrill AB** (Nordic Growth Market ticker: `THRILL`; CEO **Krister Elmgren**), with Code Club AB continuing as the operating brand for *Wurm Online*. [S01][S02][S03]
- **Technical stack:** Custom proprietary **Java** client/server engine using **LWJGL (Lightweight Java Game Library)** over **OpenGL** and **OpenAL**, paired with server-authoritative tick/database persistence and sealed client JAR asset packs (`graphics.jar`, `sound.jar`). [S04][S05]
- **Platforms & strict separation from *Wurm Unlimited*:**
  - ***Wurm Online* (Steam App ID `1179680` + standalone PC Java launcher; Windows/Linux/macOS):** Live persistent official MMORPG clusters (**Southern Freedom Isles [SFI]** — *Independence, Deliverance, Exodus, Celebration, Pristine, Release*, and `8192×8192`-tile *Xanadu*; **Northern Freedom Isles [NFI]** — *Harmony, Melody, Cadence*, and PvP *Defiance*; classic PvP *Chaos* and near-empty *Epic* cluster; onboarding server *Guidance*; recurring event PvP *Jackal*). **Monetization:** Indefinite free Basic tier capped at **level 20** on nearly all skills/characteristics; **Premium Subscription** uncapping skills to 100 at **€7.99–€10/month** (€30 / 6 months; €50 / 12 months) or **10 Silver Coins/month** in-game (pegged at **€1.00 = 1 Silver** in the official shop), plus the post-2023 integrated cosmetic/convenience cash shop. [S06][S07][S08]
  - ***Wurm Unlimited* (Steam App ID `366220`, launched Oct 21, 2015, $29.99 B2P):** Separate standalone self-hosted / private-server / offline PC edition with **zero subscription and zero cash shop**, **permanently frozen at Patch 1.9.2.7 in January 2020**. It lacks six+ years of *Wurm Online* updates (visual gathering overhaul, *Guidance*, *Docks*, *Goblin Camps*, 2026 animation rework), while offering custom server multipliers, offline single-player, and full Java modding. [S09][S10]
- **Major release milestones (2002–Late 2026):**
  - **2003 → June 2006:** Public alpha/beta into official commercial/public release (20th Anniversary celebrated **June 6, 2026**). [S01][S11]
  - **May 5, 2007 (*Chaos* / *Wild*) → June 17, 2009 (*Independence*) → Dec 12, 2012 (v1.0) → June 2014 (*Xanadu*, `8192×8192` tiles ≈ `32.77 × 32.77 km`).** [S06]
  - **October 21, 2015:** *Wurm Unlimited* launches on Steam; frozen January 2020 (Patch 1.9.2.7). [S09]
  - **July 24, 2020:** *Wurm Online* launches on Steam alongside fresh-start **Northern Freedom Isles** (*Harmony, Melody, Defiance*, followed by *Cadence* in Aug 2020). [S06][S12]
  - **June 2023:** Game Chest Group announces rebrand plans, an integrated in-game cash shop, and forced retirement of traditional **Deed Traders**—sparking community upheaval and resignations of Head GM **Enki** and volunteer Product Manager **Keenan**. [S13]
  - **December 2023:** Visual gathering overhaul; **June 24, 2024:** *Guidance & Portals* major update (dedicated starter tutorial server *Guidance* capped at skill 30 with NPC quests and journal UI). [S07][S14]
  - **September 2025:** *Docks & Goblin Camps* update (cantilevered exterior dock floors over slopes/water + 5+ player PvE Goblin Camps with 7 archetypes). [S07]
  - **July 21, 2026:** *Animation System Rework & Weapon Sheathing* (unchaining upper-body actions from walking/running, smooth locomotion, mount/vehicle animations, manual/auto back-and-hip sheathing); **Glassmaking** and **Taxidermy** announced on the late-2026 roadmap. [S07]
- **The player promise:** Drop nearly empty-handed onto a vast, persistent medieval continent where **every road, canal, mine shaft, stone bridge, village keep, and ocean-going caravel exists solely because players reshaped the earth and crafted every plank and nail by hand**.
- **First session vs. established play:**
  - *First session:* Enter the *Guidance* tutorial island (post-June 2024) or mainland starter deed; wrestle with contextual right-click menus to fell a tree, dig dirt, flatten a 4×4m plot, burn wood into charcoal, smelt basic iron, and survive early wildlife attacks without bleeding to death. [S07][S15]
  - *Established play:* Maintain a Silver-funded village **Deed**, operate white-hot charcoal forges improving Quality Level (QL) tools toward 90+, engineer 16-story towers or two-player surveyed stone bridges, sail a multi-crew **Caravel** carrying 62 large crates across sailable Freedom servers, organize 5+ player Goblin Camp or Rift raids, dispatch **Wagoners** along player-paved continent highways, or excavate ancient defunct deeds via **Archaeology**. [S06][S07][S16]

---

## 2. Player actions and major mechanics (R02)

### Classless 127-Skill Matrix
- Characters have **zero classes or XP bars**, training strictly from **1 to 100** through physical repetition across **127 primary skills** (yielding **130+ trainable stats** including Body/Mind/Soul characteristics, Faith, Favor, and Fighting)—grouped into deep hierarchies such as **Carpentry** (*Bowyery, Fine Carpentry, Fletching, Ship Building, Toy Making*), **Masonry** (*Stone Cutting*), **Smithing** (*Weapon, Blades, Armour, Lock, Metallurgy*), **Digging, Mining, Paving, Cooking, Animal Husbandry, Archaeology, Cartography**, and **Religion**. [S06]

### Vertex-Corner Terraforming, Structural Mining, Architecture & Ships
- **4×4m Heightmap & Physical Soil Conservation:** Rather than Minecraft-style cubes, terrain is a continuous grid of **4×4 meter tiles** defined by the heights of their **four corners**. Digging lowers a vertex and transfers physical dirt/sand/clay/peat/tar into inventory; dropping raises it. Earth obeys a **slope/flow limit** (~40 dirt units / 4 meters) before sliding downhill, forcing terraces, stone retaining borders, and multi-hour grading (`flatten`/`level`) to build roads or dredge deep **ocean-connecting canals**. [S06][S17]
- **Subterranean Mining & Cave-In Support Beams:** Carving rock opens true 3D cave tunnels where unsupported ceilings/floors trigger **catastrophic cave-ins**. Preventing collapse requires carpenter-built **wooden support beams** (a full 24 kg starting log + an 18–24 kg continuing log + shafts + iron ribbons) reinforcing **every surrounding wall around a cave floor tile** (natural ore veins count as self-supporting). [S06]
- **Multi-Story Construction, Surveyed Bridges & Cantilevered Docks:** Structures are planned tile-by-tile up to **16 stories**, strictly skill-gated (**Floor 1: skill 5; Floor 2: 21; Floor 8: 70; Floor 16: 99**). Building a **Bridge** (wood, stone, rope; overland, over-water, or underground) literally requires **two cooperating players equipped with surveying tools—a *dioptra* and a *range pole***—to sight exact spans and elevation! The **September 2025 Docks Update** added cantilevered exterior floors extending over water/slopes on wooden braces or stone supports. [S06][S07]
- **Multi-Crew Wooden Ships:** Progression runs from small rowboats to ocean-going vessels gated by **Mind Logic** and water draft depth:
  - **Cog:** 1 mast; **1 captain + 8 crew**, **29 large crates**, 22 Mind Logic, 20-dirt min depth.
  - **Corbita:** Dual side rudders; **1 captain + 6 crew**, **49 large crates**, 21.05 Mind Logic, 20-dirt min depth.
  - **Knarr:** Clinker-built with iron rivets & oars; **shallow 5-dirt draft** (river/canal specialist), **1 captain + 12 crew**, **43 large crates**, 23 Mind Logic.
  - **Caravel:** Flagship heavy merchantman; **1 captain + 13 crew**, **62 large crates**, 24 Mind Logic, 20-dirt min depth. [S06]

### Extreme Material Craft, Quality Level (QL), Thermodynamics & Nutrition
- **Zero-Shortcut Craft Chains:** Every object decomposes into physical sub-work. Building one iron smelting forge demands burning wood-and-dirt charcoal piles → crafting flint & steel → smelting iron + charcoal + small anvil into a steel lump; building one house wall demands felling → sawing planks → smelting iron → hammering nails → wall assembly. [S15]
- **Quality Level (QL 1–100), "Improving" ("Imping") & Forge Heat:** Every raw log, plank, nail, mortar batch, and tool carries **QL** and **Damage (0–100)**. Players iteratively raise item QL by examining the item to see which refinement tool it demands next (cycling across **hammer, whetstone, pelt, water, metal lumps, carving knife, file, mallet, log**). Metalwork must be heated inside a charcoal forge through explicit temperature thresholds (*warm → hot → searing → glowing dimly → glowing brightly → **glowing white-hot***) and improved while staying glowing hot. [S06]
- **Moment of Inspiration (MOI):** Every craft attempt carries a tiny proc chance (*"You have a moment of inspiration"*) yielding **Rare**, **Supreme**, or **Fantastic** items (faster work, reduced decay), inheritable when used as final assembly parts on ships, carts, or weapons. [S06]
- **Four-Pillar Nutrition (CCFP) & Husbandry:** Cooking populates a personal **Cookbook** and tracks **Calories, Carbs, Fats, and Proteins (CCFP)** plus fat layers—starving drains fat and collapses stamina regeneration. Livestock require **grooming brushes** (preventing disease) and hand-led rope breeding (starving pregnant mothers risk miscarriage), passing down speed, age, and draft-load traits. [S06]

### Combat, Localized Wounds & Hard Priest Taboos
- **Localized Wounds & Death Penalties:** Stance-based melee (**Normal / Aggressive [up to 133% dmg, collapsed parry] / Defensive**) inflicts **body-part wounds** (*Very Light* to *Severe*) that worsen without **bandages + alchemical healing covers** (head **concussions** even lower Mind Logic and reduce action-queue slots!). Death drops a lootable corpse and inflicts PvE skill loss (**-0.25 across 5 random skills, -0.25 Fighting, -0.01 Body Strength/Type**, softened to -0.025 when dying on one's own deed). [S06]
- **Four Deities & Structural Economic Taboos:** Becoming a Priest unlocks potent spells (*Wild Growth*, *Excel*, *Wind of Ages*, *Earth Shaping*, *Zombie Infestation*) at the price of **hard behavioral taboos** that mathematically force reliance on secular crafters—first and foremost, **priests of every deity (Fo, Magranon, Vynora, and Libila alike) cannot improve items, walls, or structures**, layered with deity-specific bans:
  - **Fo** *(White Light — Nature/Healing)*: **Cannot cut trees/wood** (or improve items/structures).
  - **Magranon** *(White Light — Fire/Stone/War)*: **Cannot dig or pave** (or improve items/structures).
  - **Vynora** *(White Light — Water/Knowledge/Craft)*: **Cannot mine, prospect, dig, use bows/alchemy, or destroy pavement** (or improve items/structures).
  - **Libila** *(Black Light — Death/Chaos/PvP)*: **Cannot dig or garden** (or improve items/structures). [S06]

### Explicit mechanical absences
- *Wurm Online* has **no simulated NPC citizen towns, schedules, or dialogue romance** (NPCs are limited to stationary Personal Merchants, Wagoner freight drivers, guards, and *Guidance* quest givers), **no traditional character classes or dialogue-branching story campaign**, and **no official client or server modding on live servers** (reserved exclusively for frozen sibling *Wurm Unlimited*). [S05][S06][S10]

---

## 3. Items, entities, and composition (R03)

- **Universal QL & material provenance:** Every bulk stack, plank, nail, mortar, and weapon preserves numeric **QL (1–100)**, **Damage**, **Weight/Volume** (governing backpacks, carts, and ship hold capacities up to 62 large crates), **Material species** (cedar, oak, iron, steel, glimmersteel, adamantine, seryll), and **Rarity** (*Normal / Rare / Supreme / Fantastic*). [S06]
- **Spatial inventory & bulk logistics:** Characters cannot pocket an entire castle. Moving lumber, rock shards, or clay requires wooden carts, horse-drawn large wagons, multi-crew merchant ships, or **Wagoner** NPC freight contracts routing crates between Waystones along paved highways. [S06]
- **Uniquely contested server relics:** Uncraftable world artifacts—notably the **Eye of Vynora** (casting *Locate Artifact* / *Locate Soul*, piercing *Nolocate* wards) and the **Orb of Doom** (destructive AoE crystal)—exist singly per cluster and drive PvP politics. [S06]

---

## 4. Progression, fictional economy, time, and replay loops (R04)

### Fictional economy as gameplay
- **Zero monster coin faucets:** Monsters do **not** drop coins. Currency (**100 Iron = 1 Copper; 100 Copper = 1 Silver; 100 Silver = 1 Gold**) enters primarily via real-money Silver purchases (**€1.00 = 1 Silver** official peg), starter/task streams, and player-to-player trade. [S06][S08]
- **Village Deeds as uncompromising currency sinks:** Unclaimed buildings rot back into wilderness. Claiming a **Deed** protects structures and storage for **monthly Silver upkeep** (~20 iron/inner tile, ~5 iron/perimeter tile, plus **1 Silver/month per Spirit Templar guard** on Freedom servers). Lapsed upkeep disbands the deed, returning years of work to decay—and eventually to **Archaeology** excavation sites! [S06]
- **Decentralized commerce & the 2023 Trader shock:** Players sell goods offline through **Personal Merchants** placed inside shops and access coins globally via **Banks** (with 5 local item slots at a home token). Historically, players also paid 35 Silver to station **Deed Traders** that granted a **20% monthly deed-upkeep discount**; Game Chest Group's June 2023 forced retirement/restriction of Deed Traders alongside a new integrated cash shop triggered widespread economic anger and volunteer resignations. [S06][S13]
- **Economic friction & business-model split:** Veteran crafters holding decades of 90+ QL production pipelines easily dominate niche supply, while monthly Silver deed upkeep acts as **"digital rent"**—punishing players who want to take a multi-month hiatus without losing a homestead. Separate from in-world trade, *Wurm Online* monetizes via optional **Premium subscriptions (€7.99–€10/month, or 10 Silver/month in-game)** lifting the F2P skill-20 ceiling alongside the €1 = 1 Silver currency store and 2023 integrated cash shop—whereas sibling edition ***Wurm Unlimited* ($29.99 USD buy-to-play)** severs the real-money Silver peg, subscription, and cash shop completely in favor of player-hosted server economies. [S06][S08][S09][S13][S18]

### Time, loss, rebuilding, and return loops
- **Multi-year physical permanence:** Action timers are glacially deliberate, turning single-player castles, continent highways, and ocean canals into months- or years-long projects. [S17][S19]
- **What survives vs. what is lost:** Paid deeds survive indefinitely across decades (some *Independence* and *Xanadu* landmarks are over 10–15 years old); unmaintained structures decay into reclaimable ruins whose history persists in tile metadata for Archaeologists. Combat deaths risk dropped corpses and fractional skill decay. [S06]
- **Why players return vs. stop:** Veterans treat *Wurm* as a meditative, podcast-friendly **"second-screen" hobby** and multi-year stewardship commitment—returning to preserve deeds, build docks/ships, or join anniversary dragon hunts—while newcomers frequently bounce within hours over the archaic UI, F2P skill-20 wall, and daunting craft prerequisites. [S15][S18][S20]

---

## 5. Worked interactions and concrete situations (R05)

*All seven situations below are explicitly constructed from documented rules (including 2024–2026 updates) to show cross-system coupling; they are not firsthand play logs.*

1. **Two-player surveyed bridge & Official Protected Highway integration**
   - *Intention:* Connect a mountain mining village to *Xanadu*'s continent-wide Wagoner highway network across a deep river gorge.
   - *Conditions:* Two cooperating Masons/Carpenters equipped with a **dioptra** and a **range pole**, quarried stone bricks, mortar, and paved 2-tile approach roads graded within highway slope caps (≤20 straight / ≤14-14 diagonal).
   - *Actions:* Both players position on opposite riverbanks using the dioptra and range pole to sight valid bridge elevation and span, construct the stone bridge piece-by-piece, pave the approaches, and place **Waystones** and tile-corner **Catseyes**.
   - *Interaction:* Physical surveying rules + slope-flow physics + multi-player labor + **Wagoner** pathfinding transform an empty river gorge into a permanently protected public trade artery used by strangers years later.
   - *Result → Next decision:* Hire a Wagoner at the village camp to haul bulk ore crates autonomously to a coastal port deed.
   - *Limitation/counterexample:* A single tile exceeding the highway slope cap or a miscalculated bank height halts highway registration and forces tedious re-grading with shovel and pickaxe. [S06]

2. **Deep underground ore vein mining & cave-in prevention**
   - *Intention:* Follow a rich iron vein deep beneath a mountain ridge without collapsing the shaft.
   - *Conditions:* Miner with high-QL pickaxe, carpenter friend supplying **support beams** (a full 24 kg starting log + an 18–24 kg continuing log + shafts + iron ribbons), carts to haul rock shards.
   - *Actions:* Excavate rock tiles step-by-step, monitor surrounding natural ore walls, and reinforce every non-ore perimeter wall around open floor tiles with wooden support beams before widening the chamber.
   - *Interaction:* Forestry/carpentry weight rules (logs must literally be heavy enough!) + mining geometry + structural support math determine whether the tunnel remains stable or collapses lethally.
   - *Result → Next decision:* Smelt the ore in a charcoal bloomery/forge and improve tools toward 70+ QL.
   - *Limitation/counterexample:* Greedy solo miners who clear one too many support walls trigger an instant cave-in, burying gear and inflicting fatal localized wounds + skill loss. [S06]

3. **Priest-taboo economic interdependence (Vynora Priest + Secular Miner)**
   - *Intention:* Push a village's master smithing tools past 80 QL with *Moment of Inspiration* odds.
   - *Conditions:* Village includes a **Vynora Priest** (access to *Wind of Ages* and *Circle of Cunning* tool enchantments, but **strictly forbidden to mine, prospect, dig, or improve items**) and a secular Miner/Blacksmith.
   - *Actions:* The secular player mines iron, burns charcoal, and heats blades white-hot in the forge; the Vynora Priest enchants the smith's tools with *Wind of Ages* (cutting action timers) and *Circle of Cunning* (boosting skill gain so the smith's achievable QL ceiling climbs faster).
   - *Interaction:* Divine prohibitions physically prevent one omnipotent soloist from mastering every step, turning religion into a real social division of labor rather than a cosmetic faction badge.
   - *Result → Next decision:* Pool village Silver to commission a high-QL **Caravel** capable of sailing between Freedom servers.
   - *Limitation/counterexample:* Solo players circumvent hard taboos by running multi-account alts (paying multiple Premium subscriptions), partially undermining pure human interdependence while ironically subsidizing Code Club's subscription revenue. [S06]

4. **Excavating a real player's defunct homestead via Archaeology**
   - *Intention:* Uncover historical caches and rare artifacts on a 15-year-old server (*Independence* or *Xanadu*).
   - *Conditions:* Player trains **Archaeology** with an *Archaeology Journal* and trowels, searching wilderness tiles where an old player deed disbanded years earlier.
   - *Actions:* Investigate subtle tile histories recorded automatically by the server (original settlement age and disband date), collect fragments and clues in the journal, and dig up buried caches.
   - *Interaction:* Real player rise-and-fall history—buildings that rotted away after upkeep lapsed—literally becomes procedurally preserved gameplay archaeology for future generations of players!
   - *Result → Next decision:* Display excavated relics in a village museum or trade rare finds via a Personal Merchant.
   - *Limitation/counterexample:* Younger fresh-start servers (*Cadence*, *Harmony*) possess shallower historical settlement layers than decade-old Southern Freedom maps. [S06]

5. **Wounded frontier foraging & localized medical cascade (counterexample)**
   - *Intention:* Harvest wild crops and wood off-deed as an unarmored newcomer lacking lockable doors.
   - *Conditions:* Basic/early-skill character wandering deep forest off-deed without bandages or healing covers.
   - *Actions:* Ambushed by a mountain lion or crocodile; suffers a **Severe bleeding slash** on the arm and a **head concussion**.
   - *Interaction:* Bleeding continuously worsens until fatal unless dressed with **bandages + healing covers**, while the head concussion drops **Mind Logic** and shrinks action-queue capacity—simultaneously crippling combat and escape logistics.
   - *Result → Next decision:* Bleed out in the brush, drop corpse gear, suffer PvE skill loss, and either ask helpful veteran neighbors in chat for rescue or bounce off the game entirely.
   - *Limitation/counterexample:* Echoes Quintin Smith's iconic 2010 *RPS* portrait—unforgettable emergent drama for players who embrace brutal frontier vulnerability, instant rage-quit friction for casual MMO visitors. [S06][S31]

6. **Group PvE Goblin Camp raid & cantilevered dock outpost (Sept 2025 era)**
   - *Intention:* Establish a forward coastal staging dock and clear a high-tier **Goblin Camp** with 5+ village allies.
   - *Conditions:* Post-September 2025 *Wurm Online* update; squad equipped with stances, shields, healers, and timber/stone for cantilevered exterior dock piers.
   - *Actions:* Construct a cantilevered stone-supported **Dock** extending over shallow coastal water to berth a **Knarr** (5-dirt shallow draft, 12 crew), then coordinate against a fortified camp's watchtowers and 7 distinct goblin archetypes (*Brute, Chemist, Fighter, Medic, Ranger, Rogue, Shield*).
   - *Interaction:* Coastal engineering + shallow-draft shipbuilding + group combat stances showcase how *Wurm Online* evolved beyond pure quiet crafting into cooperative PvE adventure (while remaining absent from frozen *Wurm Unlimited*).
   - *Result → Next decision:* Haul unique weapon/shield skins and loot back to the home deed by sea.
   - *Limitation/counterexample:* On servers averaging ~30–100 online players per island outside peak hours, assembling a 5+ player PvE squad requires active village/alliance Discord coordination. [S07][S22]

7. **The "Digital Rent" hiatus & June 2023 Trader upheaval (counterexample)**
   - *Intention:* Step away from *Wurm Online* for six months without losing a three-year stone manor and workshop.
   - *Conditions:* Village deed consumes monthly Silver upkeep; player previously relied on a 35-Silver **Deed Trader**'s **20% upkeep discount** and passive shop sales.
   - *Actions:* Fail to top up the deed's Silver coffers before stepping away—or react to Game Chest Group's June 2023 announcement retiring traditional Deed Traders alongside launching an integrated cash shop.
   - *Interaction:* Hard upkeep decay converts long-term pride into recurring anxiety ("pay Silver or watch years of masonry rot"), and sudden corporate monetization changes shatter the unspoken stewardship pact between developer and veteran community.
   - *Result → Next decision:* Either liquidate assets, pay real Euros for Silver upkeep buffer, migrate permanently to self-hosted *Wurm Unlimited*, or quit entirely (as veteran GM/volunteer leads Enki and Keenan did in 2023). [S06][S13][S18]

---

## 6. People, AI, social systems, and multiplayer (R06)

- **Community as the real social engine:** *Wurm Online* contains virtually **no autonomous NPC society** (wildlife grazes/hunts, Rift/Goblin mobs fight, and stationary Merchants/Wagoners/Guards perform fixed service roles). Instead, **human interdependence IS the social system**: granular village deed permissions, multi-decade road-building guilds maintaining *Xanadu*'s highways, two-player bridge surveying, and famously patient veteran mentors who routinely rescue stranded newcomers. [S06][S19][S23]
- **Kingdoms & PvP/PvE split:** Players live either in peaceful **Freedom Isles** PvE clusters (SFI & NFI) or contested PvP kingdoms (**Jenn-Kellon**, **Mol-Rehan**, **Horde of the Summoned**, plus player-founded kingdoms) on *Chaos*, *Defiance*, and *Epic*, competing over keeps, kingdom borders, and unique relics (*Eye of Vynora*, *Orb of Doom*). [S06]
- **Multiplayer topology & concurrency reality:** Servers within a cluster (e.g., SFI's 7 islands or NFI's 4 islands) connect via physical **open-ocean sailing** across server borders (requiring ships, Mind Logic, and cargo loading). Live concurrency across **all official servers combined** sits around **~350–520 simultaneous players** in 2025–2026 (typically **383–420**, heavily clustered on *Xanadu, Cadence, Harmony, Independence*), while *Epic* sits nearly deserted. [S06][S22]
- **Solo play:** Technically possible on PvE Freedom servers (or offline in *Wurm Unlimited*), yet soloing in *Wurm Online* amplifies grind dramatically and hits the F2P **level-20 skill cap** rapidly without Premium (€4.17–€10/mo). [S06][S08]

---

## 7. Art, audio, interface, and feel (R07)

- **Visual evolution vs. Java age:** Built on early-2000s Java/LWJGL/OpenGL roots, *Wurm Online* looks unmistakably dated next to modern UE5 survival titles, even after lighting/ambient-occlusion tweaks, the December 2023 visual gathering overhaul, and the **July 21, 2026 Animation System Rework & Weapon Sheathing** update (which finally decoupled upper-body tool/weapon actions from stiff locomotion locks). [S04][S07][S14]
- **Notorious UI friction:** Critics and players universally label *Wurm Online* a **"right-click inventory-tree menu simulator"**—nested text containers, sprawling contextual menus, constant event-log prose (*"You start to dig..."*), and unavoidable second-monitor reliance on *Wurmpedia* (which Chris Neal noted reads more like a raw item database than a tutorial). [S15][S18]
- **Pacing & tactile feel:** Action timers are intentionally glacial; yet for its core niche, the slow rhythmic cadence—combined with ambient wilderness soundscapes and visible physical changes to dirt, stone, crops, and glowing-hot steel—delivers a calm, deeply tactile **"value of tedium"** (Graham Smith, *RPS*, 2014). [S19]

---

## 8. Story, narrative, and deep lore (R08 — Major Spoilers)

*Warning: Spoilers below for Valrei cosmology, The Ageless, Uttacha, and world events.*

- **Valrei & live divine simulation:** Above the mortal servers lies **Valrei**, the celestial plane where the four deities (**Fo, Magranon, Vynora, Libila**) actively roam, claim tiles, and battle for supremacy. Players track their movements live on the in-game **Valrei Map** (also inspiring the official dev newsletter *Valrei International*), hunt hidden divine mission items spawned across the wilderness, and fight descending avatars (*Drakespirits, Eaglespirits, Sol Demons, Deathcrawlers, Sons of Nogump*). [S06]
- **White Light vs. Black Light:** Cosmic alignment manifests physically in the landscape—the radiant **White Light** crowning the **Altar of Three** (Fo/Magranon/Vynora) opposing the **Black Light** above **Libila's Bone Altar**. [S06]
- **Primordial & Elder Mythology:**
  - **Uttacha:** A colossal primordial slug dwelling in Valrei's *Shaded Depths*, source of the coveted *Slime of Uttacha* (granting a 100% critical *True Strike* via altar offerings). [S06]
  - **The Ageless:** A vanished elder civilization ruled by four kings in the *Library of Sorrow* who foresaw humanity's inheritance and forged parting silver relics (*Silver Sickle*, *Silver Knife*) before departing. [S06]
- **Server-wide Rifts & Player-History Archaeology:** Periodic demonic **Rifts** open across servers, scoring individual damage contributions (*minimal* to *phenomenal*) for **Rift Points**, exotic metals (*adamantine, glimmersteel, seryll*), and Rift Shop rewards (including guaranteed *Moment of Inspiration* bracelets). Most remarkably for Open Legend, **Archaeology** turns *actual server history*—disbanded player settlements—into explorable in-world lore and buried treasure. [S06]

---

## 9. Production and development (R09)

- **Direct *Minecraft* ancestry:** Rolf Jansson and **Markus "Notch" Persson** began coding *Wurm Online* in Java in 2002–2003 under **Mojang Specifications**. When Notch left in late 2007 over development pace and creative vision (keeping the Mojang brand), he carried *Wurm*'s survival-sandbox DNA—empty-handed wilderness crafting, physical terraforming, escalating material tiers, and **independent direct-to-player web-alpha monetization**—straight into *Minecraft* (2009), fusing it with *Infiniminer*'s voxel blocks. [S01][S24]
- **Ultra-lean Swedish micro-studio:** Historically maintained by roughly **2–5 core developers** at Code Club AB (expanding selectively with contractors and a dedicated volunteer GM/community-manager corps), supported post-2019 by **~3 corporate parent staff** at Game Chest Group AB → **Gamethrill AB**. [S02][S03][S25]
- **2019 corporate buyout & 2023 culture clash:** Acquiring 82.9% of Code Club AB for just **~3.37M SEK (~$335,000–$355,000 USD across 2019–2026 SEK/USD FX)** in July 2019 brought public-market financial reporting—and mounting corporate pressure to grow ARPU, culminating in the June 2023 cash-shop/Trader controversy and departure of veteran community stewards. Yet by 2024–2026, Code Club AB stabilized its update cadence (*Guidance*, *Docks & Goblin Camps*, 20th Anniversary, *Animation Rework*) while holding operating costs tightly under revenue. [S02][S07][S13][S25]

---

## 10. Marketing, distribution, promotion, and virality (R10)

- **Organic word-of-mouth & "Notch's earlier game" halo:** For over a decade, *Wurm Online* ran with virtually zero paid marketing—discovered through PC gaming journalism landmarks (Quintin Smith's 2009–2010 *Eurogamer*/*PC Gamer*/*RPS* frontier diaries; Graham Smith's 2014 *RPS* "Value of Tedium" essay), *Minecraft* history retrospectives, and niche hardcore-MMO forums. [S01][S19][S21][S23][S31]
- **Two Steam expansion waves:**
  1. ***Wurm Unlimited* (Oct 21, 2015, $29.99 B2P, via Plug In Digital):** Captured Steam's sandbox audience with zero subscription friction, hitting **1,958 peak CCU** and modeling roughly **~68k–150k copies** (**~$0.8M–$3.0M** bounded discount-adjusted gross across divergent Steam trackers) before Code Club ended updates in Jan 2020 to push players toward the live MMO. [S09][S26]
  2. ***Wurm Online* on Steam (July 24, 2020):** Paired Steam distribution with fresh-start NFI servers (*Harmony, Melody, Defiance, Cadence*), reaching **1,371 Steam peak CCU** (July 26, 2020) and **>2,200 combined standalone + Steam concurrency** (Aug 2020, *MassivelyOP*)—a crucial demographic replenishment for a 14-year-old MMO. [S12][S22]
- **Milestone retention hooks:** Annual anniversary celebrations (including the June 2026 **20th Anniversary** +20% skill event and tribute trailer, pushing Steam monthly peak to **398 CCU**) and recurring seasonal PvP events (*Jackal*) reactivate dormant veterans cheaply. [S11][S22]

---

## 11. Commercial and participation context (R11)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | **Primary:** *Wurm Online* live MMORPG (Premium subscriptions, Silver Coin shop, post-2023 cash shop; standalone + Steam `1179680`), generating **>80% to nearly all** core game revenue of Swedish parent **Gamethrill AB** (formerly Game Chest Group AB, NGM: `THRILL`). **Separate sibling:** *Wurm Unlimited* (`366220`, $29.99 B2P, frozen Jan 2020). |
| **Measurement period** | Public Swedish parent disclosures **FY 2021–2025/2026 TTM**; July 8, 2019 acquisition price; SteamDB/server telemetry through **December 2026**. |
| **Metric and currency** | Audited/reported consolidated net revenue and net profit in **SEK** (converted to approximate USD for comparison); concurrent player counts (SteamDB + `wurmnode.com`); third-party *Wurm Unlimited* unit estimates. |
| **Reported results** | **2019 Acquisition:** 82.9% of Code Club AB sold for **~3.37M SEK (~$335k–$355k USD across 2019–2026 FX)**. **Consolidated Gamethrill AB / Game Chest net revenue:** **7.431M SEK** (2021), **7.221M SEK** (2022), **7.739M SEK** (2023), **7.691M SEK** (2024), and **~6.9M–7.4M SEK TTM (2025–2026; ~$650k–$720k USD/yr at ~10.3–10.6 SEK/USD; ~1.5M–1.8M SEK 4-quarter average)**, though recent individual Gamethrill quarters indexed on `investing.com` softened toward **~1.0M–1.25M SEK (~4.0M–5.0M SEK / ~$375k–$475k USD annualized if that lower run-rate persists)**; positive trailing net profit of **~540k–560k SEK (~$50k–$55k USD at ~10.3–10.6 SEK/USD)**. **Live concurrency (2025–2026):** *Wurm Online* Steam peak **1,371 CCU** (Jul 26, 2020), 2025–2026 Steam avg **100–150 CCU** (monthly peaks 203–398), and **~350–520 total live players across all official servers** (typically ~383–420). *Wurm Unlimited* peaked at **1,958 CCU** (Oct 2015) and still averages **70–110 Steam CCU** in 2025–2026! [S02][S03][S22][S25] |
| **Estimated revenue** | ***Wurm Online* (2021–2026 annual run-rate):** Directly bounded by public parent filings at **~$650,000–$750,000 USD/year** (~7–7.7M SEK at ~10.3–10.6 SEK/USD), implying cumulative 20-year lifetime gross plausibly in the **low double-digit millions USD** (pre-2019 private years unverified, so exact 20-year total is not fabricated). ***Wurm Unlimited* (`366220`):** Third-party Steam trackers diverge sharply—`steam-revenue-calculator.com` / Gamalytic model **~67.7k units** (whose `~$2.0M` raw output is simply an undiscounted `$29.99` list-price Boxleiter ceiling, NOT a discount-adjusted revenue figure), whereas **VG Insights / Sensor Tower** models **~147k–150k+ units / ~$3.1M** (~$21 ASP). Applying discount-adjusted realized ASPs strictly below the $29.99 MSRP (given up to 75% historical Steam discounts down to $7.49) yields a bounded **unadjusted Steam gross range of ~$0.8M (low: 68k × $12) / ~$1.6M (base: 100k × $16) / ~$3.0M (high: 150k × $20)** before Valve's ~30% platform cut, VAT, and refunds. [S03][S25][S26] |
| **Method and assumptions** | Anchors *Wurm Online* squarely on audited Swedish NGM public-company filings (`mfn.se`, `investing.com`, `simplywall.st`) rather than guesswork, explicitly correcting inflated secondary concurrency claims (confirming 1,371 Steam peak and ~350–520 live total, NOT 4,700+ or 1,000–3,000). For *Wurm Unlimited*, separates undiscounted list-price calculators from discount-adjusted realized-ASP bounds and flags that `steam-revenue-calculator.com`, Gamalytic, and VG Insights all rely on **correlated Steam review-count models** (not independent audited ledgers) and output unadjusted gross rather than net studio cash. |
| **Confidence and uncertainty** | **Very high confidence** on 2021–2026 annual revenue band and profitability (audited public parent filings); **moderate uncertainty** on exact split between *Wurm Online* and minor Gamethrill sidelines (<20%) and pre-2019 private-era cumulative gross. |
| **Costs and sustainability** | **Profitable at micro-scale.** Operating a ~3–8 core person studio + lean Java server clusters on ~$650k–$750k/year yields positive net earnings (~540k–560k SEK TTM after cost discipline)—a fraction of what a single month of AAA MMO burn consumes. [S03][S25] |
| **Judgment** | **Remarkable 20-year ultra-niche commercial survivor.** Proves that an uncompromising persistent world with zero venture capital and **only ~400 average concurrent players** can remain profitable for two decades—provided team size, engine OPEX, and expectations stay hyper-lean. Evidence that could revise this judgment: Gamethrill AB divestment, sharper veteran churn, or failure of late-2026/2027 retention initiatives. |

### Economic explanation

*Wurm Online* is the ultimate mathematical proof of **hyper-lean niche durability**. Generating ~$700k/year would be an instant bankruptcy for a 50-person VC studio, yet sustains a small Swedish team indefinitely because of two structural moats: (1) **extraordinary player sunk-cost investment** (10-year village deeds, continent highways, and level-90+ skills that cannot be replicated elsewhere), which turns a few thousand paying veterans (€50/yr Premium + monthly Silver for deed upkeep and alts) into remarkably flat recurring annuity cash flow (7.2M–7.7M SEK every year from 2021–2024!); and (2) **modest legacy Java hosting costs**. The sharp counter-lesson is the **June 2023 corporate extraction backlash**: when public-company owners try to squeeze rapid growth out of a fragile, passion-stewarded community via cash shops and forced Trader retirement, volunteer moderators quit and trust fractures—even while **70–110 players still linger daily on six-year-frozen *Wurm Unlimited*** specifically to escape subscriptions and cash shops. [S13][S22][S25]

---

## 12. Reception, reviews, and player feedback (R12)

### Aggregate scores and editorial reviews

- **Metacritic:** **No formal Metascore** (only 2 critic scores indexed: **MMORPG.com 77/100** and **PC Gamer 68/100**, below the 4-review threshold). [S27][S28]
- **Steam (`1179680`, *Wurm Online*, late 2026):** **Mixed (~61%–62.5% positive)** across **~1,629** (SteamDB snapshot: 1,018 pos / 611 neg) to **~1,836** Steam Store displayed reviews (2,000–2,600+ all-language/F2P aggregates); Recent 30-day reviews **Mixed to Mostly Positive (~66%–71%)**. [S18][S22]
- **Steam (`366220`, *Wurm Unlimited*, late 2026):** **Mostly Positive (~71.6%–72% positive)** across **1,881** Steam Store / **2,251** SteamDB all-language reviews (1,612 pos / 639 neg)—consistently outscoring the live MMO by ~10 percentage points despite being abandoned in 2020! [S18][S22]

Nine distinct named written reviews, diaries, and retrospectives span 2009–2023:

| Outlet & Author | Date | Score / Stance | What worked for the writer | What resisted or concerned the writer |
| --- | --- | --- | --- | --- |
| **Eurogamer — Quintin Smith** [S23] | Jun 26, 2009 | Unscored feature | Celebrated player-dug canals, giant chess sets, and proof that sandbox players build civilization (*"we're better than that"*) with one of the friendliest communities online. | Candid about raw indie roughness and backbreaking physical terraforming labor. |
| **PC Gamer UK — Quintin Smith** [S21] | Jun 2009 (Issue #1201) | Unscored reportage | Iconic frontier-survival narrative capturing genuine wilderness peril and emergent drama. | Brutal lethality and opaque early mechanics. |
| **Rock Paper Shotgun — Quintin Smith** [S31] | Mar 24, 2010 | Unscored diary | Vivid New Games Journalism story of bleeding mountain-lion wounds and hiding an unlocked shack in deep woods to safeguard nails and planks from offline theft. | Grueling slowness and punishing newbie vulnerability. |
| **MMORPG.com — Adam Tingle** [S27] | Jan 27, 2012 | **77 / 100** | *"Infinite spirit of adventure"*; *"not many games will leave you with quite so many stories of woe, success, and humour."* | Disjointed, rough (*"not put together completely right"*), and brutally lethal (*"slaughtered a thousand times"*). |
| **PC Gamer — Richard Cobbett** [S28] | Feb 2, 2013 | **68 / 100** | *"One of the most innovative MMOs around"*; distinguished it from *Minecraft* as a real player-run RPG world of politics, religion, and villages where *"the red number isn't everything"* if you *"get it."* | Steep entry wall, clunky interface, and ruthless bounce rate (*"if you don't [get it], you'll bounce off it, hard"*). |
| **Rock Paper Shotgun — Graham Smith** [S19] | Oct 19, 2014 | Unscored essay | Seminal **"Value of Tedium"** thesis: hours of right-click flattening and hauling forced genuine human cooperation, forging shared village mythology. | Exasperating mechanical slowness and clunky menu interactions. |
| **MMOs.com — Sean Sullivan** [S20] | Jul 8, 2015 | Unscored review | Dubbed it *"Minecraft's scholarly Uncle who drinks Mead because he thinks civilization peaked with Charlemagne"*; praised 100% player-built roads, villages, and welcoming mentors. | Menu-heavy obtuse UI, dated graphics, and massive time requirements. |
| **Rock Paper Shotgun — Brendan Caldwell** [S29] | Oct 14, 2016 | Unscored column | Tracked down a player who vowed at age 13 to become server King ("Dragonslayer"), succeeded, and retired peacefully onto a farm—proving unmatched multi-year player history. | Emphasized the sheer multi-year life investment behind such stories. |
| **MassivelyOP — Chris Neal** [S13][S15] | Sep 2020 (3-part) & Jun 2023 | Unscored (*Choose My Adventure* + news) | Respected uncompromising sandbox depth and scope. | Felt *"the most noobish"* in years; criticized arcane smelting craft chains, database-style *Wurmpedia*, and (in 2023) the corporate cash shop/Deed Trader retirement crisis. |

### Direct player testimony & enjoyment vs. abandonment analysis
- **What keeps players hooked for decades:** Unrivaled physical permanence (digging a pass or laying a bridge that survives 15 years); earned pride in castles and Caravels; patient, generous neighbors; and calm, podcast-friendly meditative routines. [S18][S19]
- **Why players quit (or stay on *Wurm Unlimited*):** Archaic 1990s right-click Java UI; brutal onboarding before June 2024's *Guidance* server; F2P skill-20 demo cap; **monthly Silver upkeep "digital rent" anxiety**; veteran high-QL market monopolies; and post-2023 distrust of Gamethrill's cash-shop monetization. [S13][S18]

---

## 13. Creation, modding, and R15 investigation (R15)

**R15 Applicability Gate — Split Determination (PC; assessed December 25, 2026):**
- ***Wurm Online* (`1179680`): `NO`** — Strictly prohibited under Terms of Service and Game Rules ("Cheating"). Core client packs (`graphics.jar`, `sound.jar`) are explicitly designated a **"Black Box"**—manual tampering, UI modloaders, memory injectors, or custom texture swaps risk permanent bans, and **there is NO official client-mod whitelist**. Even the long-running passive external log-reader ***Wurm Assistant*** was officially retired by its creators due to unpredictable enforcement and developer friction. External web dashboards only (`wurmnode.com` XML feeds, `wurmmaps.xyz`, *Wurmpedia*). [S05][S30]
- ***Wurm Unlimited* (`366220`): `YES` (separate frozen sibling edition)** — Officially accommodated by Code Club AB and powered by an active Java bytecode modding ecosystem, **strictly without Steam Workshop** (distributed via GitHub, official Wurm Forums *Unlimited Modding*, Nexus Mods, and *Wurm Mod Manager*). [S10]

### 1. Three-level creation distinction
- **Level 1 (in-game world creation — both editions):** Physical vertex-corner terrain sculpting, ocean canals, 16-story buildings, two-player surveyed bridges, cantilevered docks (*Online* only), Official Protected Highways, and player-founded villages/kingdoms. [S06][S07]
- **Level 2 (configuration — *Wurm Unlimited* only):** Full private-server admin controls over skill gain multipliers, action timers, decay rates, custom heightmap worlds, and creative building modes. [S09][S10]
- **Level 3 (code & renderer extension — *Wurm Unlimited* only):** Java server- and client-side bytecode injection via **`ago1024`'s `WurmServerModLauncher` and `WurmClientModLauncher`**, plus third-party graphics/engine rewrites. [S10]

### 2. Platform provides vs. creator supplies & modding taxonomy (*Wurm Unlimited*)

| Platform / engine provides (*Wurm Unlimited*, frozen 1.9.2.7) | Creator / modder must supply |
| --- | --- |
| Complete standalone Java server & client binary, SQLite world persistence, 127-skill sandbox ruleset, and GM/admin server controls | Mod loader infrastructure (`ago1024`'s `WurmServerModLauncher` / `WurmClientModLauncher` Javassist bytecode-injection frameworks) [S10] |
| Stable frozen binary target (Patch 1.9.2.7 has not broken mod ABIs since Jan 2020) | External hosting, dependency resolution, and discovery (GitHub, official Wurm Forums *Unlimited Modding*, Nexus Mods, *Wurm Mod Manager* — **no Steam Workshop**) [S09][S10] |
| Per-server private authority allowing hosts to set custom skill rates, heightmaps, and client-mod whitelists | Custom Java gameplay/QoL/graphics modules (*LiveMap*, *SkloGraphics*, *Max Toolbelt*, custom items/creatures) and per-server anti-cheat moderation [S10] |

- **Mod taxonomy & novice-vs.-expert workflow:** *Wurm Unlimited* mods split cleanly into (a) **server-only `.jar` plugins** (economy tweaks, custom deeds/traders, *LiveMap*, custom items/creatures, skill-rate/weather overrides), (b) **client-only visual/QoL mods** (*SkloGraphics* OpenGL shaders, *Improved Compass*, *Max Toolbelt*), and (c) **full alternate clients** (*Wurm Reloaded* Godot rewrite). A **novice player** joins a modded private server without installing server plugins at all—only copying optional whitelisted client `.jar`s into `mods/` via *Wurm Mod Manager*—whereas an **expert server host or modder** maintains Java JDK toolchains, Javassist hook priorities, custom heightmap seeds, and SQLite database backups. [S10]

### 3. Representative *Wurm Unlimited* community work
- **Ago's `WurmServerModLauncher` & `WurmClientModLauncher`:** Foundational community Java hook frameworks enabling virtually all server and client mods. [S10]
- ***LiveMap*:** Generates live interactive browser maps of custom *Unlimited* servers showing deeds, roads, and player trails. [S10]
- ***SkloGraphics*:** Modern OpenGL shader, lighting, and texture overhaul compensating for the legacy Java renderer. [S10]
- ***No Winter*, *Improved Compass*, *Max Toolbelt*:** Popular QoL and pacing mods allowed on many private servers. [S10]
- ***Wurm Reloaded*:** Open-source **Godot Engine** client rewrite on GitHub importing original Wurm `.pack` assets to modernize rendering and UX. [S10]

### 4. Concrete creation-to-play workflow, conflicts & save-removal risk (*Wurm Unlimited*, constructed from documented Wurm Unlimited modding guides)
1. *Authoring:* Write a Java mod class targeting `WurmServerModLauncher` (or `WurmClientModLauncher`), injecting Javassist bytecode hooks into compiled *Wurm Unlimited* classes (e.g., adjusting mining stamina, registering new craftable item template IDs, or adding deed commands) and packaging a `.jar` + `.properties` manifest. Community mod authors and private server hosts own all mod bug reports, as Code Club AB froze official *Wurm Unlimited* support at Patch 1.9.2.7. [S09][S10]
2. *Local testing:* Drop the `.jar` into a local *Wurm Unlimited* dedicated server's `mods/` folder, launch via the patched launcher, and verify startup bytecode injection, SQLite persistence, and tile stability.
3. *Distribution & discovery:* Publish compiled releases and GitHub source repositories, announcing threads on the official Wurm Forums *Unlimited Modding* board or Nexus Mods (since no Steam Workshop exists) and registering manifests for *Wurm Mod Manager*. [S10]
4. *Consumption, bytecode conflicts & save-removal risk:* Private server admins install server mods and publish per-server allowed client-mod lists (permitting QoL/visuals like *SkloGraphics* while banning AFK macros/fly-hacks). Because mods rewrite the same decompiled Java methods via Javassist, **two server mods hooking the same combat, crafting, or action-timer method collide unpredictably at startup** unless authors coordinate load order or publish compatibility patches; furthermore, **removing a server mod that injected custom item/creature template IDs into the live SQLite world database risks corrupting stored inventories, deeds, or server boot** unless every custom entity is purged first. Meanwhile, *Wurm Unlimited*'s January 2020 freeze at Patch 1.9.2.7 buys multi-year ABI stability at the permanent cost of never receiving *Wurm Online*'s 2020–2026 updates. [S09][S10]

### 5. Governance, permissions, IP & platform boundaries
- **Open-source code vs. proprietary assets:** Most *Wurm Unlimited* mod loaders and server plugins publish source code under permissive licenses (MIT / GPL on GitHub), while Code Club AB's proprietary game `.jar` binaries, textures, and audio remain protected intellectual property—meaning tools like *Wurm Reloaded* must read original `.pack` files from a legally purchased *Wurm Unlimited* installation rather than redistributing game assets. [S05][S10]
- **Live MMO prohibition:** Any client bytecode hook, UI modloader, or pack edit strictly forbidden on *Wurm Online*'s live servers (`graphics.jar` / `sound.jar` Black Box rule), with zero official whitelist—even passive log-reader *Wurm Assistant* retired over enforcement uncertainty. [S05][S30]

### 6. Creator and platform incentives
- **Unpaid volunteer hobbyists vs. private-server communities:** *Wurm Unlimited* has **zero official paid mod marketplace, zero revenue share, and zero developer grants**. Modders build frameworks (*ago1024*, *SkloGraphics*, *Wurm Reloaded*) purely for intrinsic craft pride, open-source reputation, and to keep their own private-server communities alive; private server hosts occasionally accept voluntary community donations (Patreon/PayPal) to cover dedicated-server VPS bills rather than commercial licensing. [S10]
- **Platform tension:** Code Club AB / Gamethrill AB froze *Wurm Unlimited* at Patch 1.9.2.7 in January 2020 specifically because an infinitely moddable, subscription-free $29.99 sibling threatened to cannibalize *Wurm Online*'s €50/yr Premium + Silver subscription base—yet 70–110 daily players remain on *Unlimited* six years later precisely to preserve modded, zero-rent autonomy. [S09][S18][S22]

### 7. Durability and Open Legend boundary
- *Wurm Online*'s strict "Black Box" lockdown vs. *Wurm Unlimited*'s thriving frozen-edition modding split underscores a core Open Legend truth: **players crave UI/QoL modernizations and custom rule profiles, yet official server authority cannot trust arbitrary Java bytecode/client memory injection**. Exposing validated data-driven world definitions and explicit host-controlled rule profiles—while strictly enforcing [AGENTS.md#boundaries](../../../../AGENTS.md#boundaries) (untrusted data only, zero arbitrary bytecode/eval) and [AGENTS.md#development-save-policy](../../../../AGENTS.md#development-save-policy) (clean current-format validation without fragile legacy migration shims during development)—avoids forcing a destructive split between a locked live world and an abandoned modded fork. [S05][S10]

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *Wurm Online* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Player-history Archaeology** (disbanded deeds recorded in tile history and later excavated as ruins/clues) | Let real past player and NPC actions—abandoned camps, fallen workshops, old settlements—persist as discoverable world history and material evidence | Do not make history purely cosmetic text; tie past events to tangible artifacts, memory, and spatial traces | [Memory architecture](../../../../docs/memory-architecture.md) · [Worlds and belonging (strategic direction)](../../../../docs/product-scalability/worlds-and-belonging.md) · [Places](../../../../docs/worlds/base/places.md) |
| **Structural interdependence via hard craft/vocation tradeoffs** (Priest taboos, two-player bridge surveying, multi-crew ships) | Create genuine reasons for characters and NPCs to rely on one another through complementary skills, shared heavy projects, and authentic role constraints | Never let solo-play friction cross into tedious right-click busywork that encourages paying for multi-box alts instead of engaging living NPCs or friends | [Compelling characters](../../../../docs/projects/compelling-characters-feature-spec.md) · [First-playable cooperation](../../../../docs/projects/first-playable-cooperation-feature-spec.md) · [Cooperation](../../../../docs/features/goals-and-intentions/cooperation.md) |
| **Physical earth, structural support & material thermodynamics** (soil conservation, mine cave-in beams, white-hot forge improving) | Make construction, shelter, and crafting obey intuitive physical causality (heat, weight, stability, wear) so finished works feel earned | Do not bury physical craft beneath 1990s nested right-click trees, glacial idle timers, or mandatory external wiki tables | [Heat and materials (proposed DG20)](../../../../docs/worlds/base/heat-and-materials.md) · [Editable shelters](../../../../docs/worlds/base/editable-shelters.md) |
| **Localized wounds affecting physical capacity** (bleeding requiring bandages/covers; concussions reducing *Wurm*'s Mind Logic) | Connect bodily injuries meaningfully to bandages, rest, and physical work throughput—noting that Open Legend's selected concussion profile impairs physical work throughput while deliberately excluding cognitive, speech, or camera impairment | Avoid opaque sudden-death spirals against new players without readable first-aid signposting | [Recovery and care (selected design)](../../../../docs/worlds/base/recovery-and-care.md) · [Physical combat (selected design)](../../../../docs/worlds/base/physical-combat.md) |
| **Profitable 20-year ultra-niche economics (~400 CCU, ~$700k/yr) vs. 2023 Trader/cash-shop trust rupture** | Keep Open Legend's core hosting and studio overhead lean enough to thrive on a devoted core audience without extractive cash-shop pivots | Never impose "digital rent" real-money upkeep anxiety that destroys years of player creation during a hiatus, or unilaterally break core economic social contracts | [Production & platform pitfalls](../essays/production-and-platform-pitfalls.md) · [Hosted-world ideas (idea)](../../../../docs/game-ideas/hosted-worlds-and-rule-profiles.md) |
| **Frozen modded fork (*Wurm Unlimited*) vs. locked live MMO (*Wurm Online*)** | Design one clean authored-reality architecture where custom world rules and validated packages coexist without stranding modders on an abandoned legacy fork | Never accept arbitrary untrusted client/server bytecode injection on shared authoritative worlds | [Boundaries](../../../../AGENTS.md#boundaries) · [Player-created content](../essays/player-created-content-modding-and-marketplaces.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (Rolf Jansson & Notch origin, Code Club AB → Game Chest Group → Gamethrill AB, Java/LWJGL stack, SFI/NFI/Chaos/Guidance clusters, pricing, *Unlimited* separation, 2002–Jul 2026 timeline) |
| **R02** | §2 (127 primary skills, 4×4m vertex terraforming & soil flow, mine support beams, 16-story builds, dioptra/range-pole bridges, Sept 2025 Docks, 4 multi-crew ships, QL/forge improving, MOI, CCFP nutrition, localized wounds, 4 Deity taboos, absences) |
| **R03** | §3 (universal QL/damage/weight/rarity, carts/ships/Wagoners, Eye of Vynora & Orb of Doom relics) |
| **R04** | §4 (zero monster coin drops, €1=1 Silver peg, Deed upkeep sink, Personal Merchants/2023 Deed Trader shock/Banks, digital-rent hiatus friction) |
| **R05** | §5 (7 constructed cross-system situations including surveyed bridge/highway, cave-in support beams, Priest-taboo cooperation, Archaeology, bleeding/concussion ambush, Goblin Camp dock raid, and upkeep/2023 Trader counterexample) |
| **R06** | §6 (human interdependence vs. absence of NPC society, kingdoms, cross-server ocean sailing, ~350–520 live CCU reality) |
| **R07** | §7 (Java/OpenGL visuals, Jul 2026 animation rework & sheathing, right-click inventory-tree UI criticism, meditative "value of tedium") |
| **R08** | §8 (Valrei live divine simulation, White/Black Light, Uttacha, The Ageless, Rifts, player-history Archaeology) |
| **R09** | §9 (*Minecraft* design & business-model ancestry, 2–5 core dev micro-studio, 2019 acquisition & 2023 volunteer GM exits) |
| **R10** | §10 (editorial frontier diaries, *Minecraft* halo, 2015 *Wurm Unlimited* Steam launch, Jul 2020 *Wurm Online* Steam + NFI wave, Jun 2026 20th Anniversary) |
| **R11** | §11 (October 13 commercial table, audited Gamethrill AB 7.2M–7.7M SEK/yr filings & net profit, SteamDB 1,371 peak & ~350–520 live CCU, *Wurm Unlimited* discount-adjusted ~$0.8M–$3.0M bounded range across Gamalytic/VG Insights divergence) |
| **R12** | §12 (Metacritic no-Metascore, Steam 61–62.5% *Online* vs. 71.6–72% *Unlimited*, 9 named written reviews/diaries 2009–2023, player testimony) |
| **R13** | §14 (concrete Open Legend transfer table, failure modes, and verified owner links) |
| **R14** | §15 (one-to-one annotated source register, retrieval boundary, coverage map, reading routes) |
| **R15** | §13 (explicit split: *Wurm Online* `NO` / Black Box packs / no whitelist / *Wurm Assistant* retirement vs. *Wurm Unlimited* `YES` / no Steam Workshop / Ago's launchers / *SkloGraphics* / *Wurm Reloaded*) |

### Reading routes

- **Fast route (5 minutes):** §1 (origin, corporate owner & *Unlimited* split), §5 (situations 1, 4, and 7), §11 (audited ~400 CCU profitability), and §14 (Open Legend lessons).
- **Physical craft & infrastructure deep dive:** §§2–4 (vertex terraforming, cave-in support beams, two-player bridges, forge improving, Priest taboos, and Deed upkeep).
- **Lore & modding routes:** §8 (Valrei & Archaeology spoilers) and §13 (*Online* Black Box lockdown vs. *Unlimited* Java modding).

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary:* All external sources below were gathered via grounded web search summaries and indexed excerpts on December 25, 2026; exact redirect-resolved canonical URLs and full unexcerpted page bodies were not directly fetched outside the search sandbox, and no hands-on gameplay or internal server logs were inspected.

- **[S01]** *Wikipedia* (*Wurm Online*), *Shacknews* (`shacknews.com`), and *PC Gamer* (`pcgamer.com`): 2002–2003 founding by Rolf Jansson and Markus "Notch" Persson under Mojang Specifications, June 2006 release, late-2007 Notch departure, Onetoofree AB → Code Club AB rename, and direct design lineage to *Minecraft*.
- **[S02]** *Cision* (`cision.com`), *MFN* (`mfn.se`), and *FasterThanNormal* (`fasterthannormal.co`): July 8, 2019 acquisition of 82.9% of Code Club AB (`556729-7758`) by Swedish public company Game Chest Group AB for ~3.37M SEK (~$335k–$355k USD across 2019–2026 FX) and Rolf Jansson's operational step-down.
- **[S03]** *Gamethrill AB* (`gamethrill.se`), *Simply Wall St* (`simplywall.st`), *Inderes* (`inderes.se`), and *MFN* (`mfn.se`): June 2025 corporate rebrand from Game Chest Group AB to Gamethrill AB (NGM ticker: `THRILL`; CEO Krister Elmgren; Board Chair Ali Alex Ghafori) and *Wurm Online* representing >80% of core game revenue.
- **[S04]** *LWJGL* (`lwjgl.org`) & *Wurmpedia* (`wurmpedia.com`): proprietary Java engine utilizing LWJGL over OpenGL and OpenAL.
- **[S05]** *Wurmpedia* (`wurmpedia.com`, *Pack files* & Game Rules): strict *Wurm Online* prohibition on client mods, memory injectors, and UI modloaders; `graphics.jar` and `sound.jar` designated a "Black Box" with zero official client-mod whitelist.
- **[S06]** *Wurmpedia* (`wurmpedia.com` — `List:skills`, `Account types`, `Support beam`, `Improving`, `Caravel`/`Cog`/`Corbita`/`Knarr`, `Wagoner`, `Highway`, `Bridge`, `Deities`, `Valrei`, `Rifts`, `Archaeology`, server pages): 127 primary skills, 4×4m vertex terraforming, cave-in support beams, 16-story skill gates, dioptra/range-pole bridges, 4 ship specs, QL/forge heat & MOI, CCFP nutrition, localized wounds/concussions, 4 Deity taboos, Deed upkeep, Personal Merchants/Banks, server maps (including `8192×8192` Xanadu), Valrei, Uttacha, The Ageless, Rifts, and Archaeology.
- **[S07]** Official *Wurm Online* Steam News & Patch Notes (`steampowered.com`, App ID `1179680`, 2024–2026): June 24, 2024 *Guidance & Portals* tutorial server (skill cap 30, NPC quests/journal), September 2025 *Docks & Goblin Camps* (cantilevered exterior docks + 7 goblin archetypes), July 21, 2026 *Animation System Rework & Weapon Sheathing*, and late-2026 *Glassmaking*/*Taxidermy* roadmap.
- **[S08]** *Wurmpedia* (`wurmpedia.com`), *Steam Store* (`steampowered.com`), and *GameOgre* (`gameogre.com`): Basic tier skill-20 cap, Premium pricing (€7.99–€10/mo, €30/6 mo, €50/12 mo, or 10 Silver/mo in-game), and €1.00 = 1 Silver official shop peg.
- **[S09]** *Wurm Unlimited* Steam Store (`steampowered.com`, App ID `366220`), `wurm-unlimited.com`, and *MassivelyOP* (Bree Royce / staff, 2019–2020): October 21, 2015 $29.99 B2P launch (Plug In Digital) and January 2020 end of official updates at Patch 1.9.2.7.
- **[S10]** GitHub (`github.com` — `ago1024`, `Wurm Reloaded`), official Wurm Forums (*Unlimited Modding*), and Nexus Mods (`nexusmods.com`): absence of Steam Workshop for *Wurm Unlimited*, `WurmServerModLauncher`/`WurmClientModLauncher`, *LiveMap*, *SkloGraphics*, *No Winter*, *Improved Compass*, *Max Toolbelt*, and Godot-based *Wurm Reloaded*.
- **[S11]** *Massively Overpowered* (`massivelyop.com`, June 2026): *Wurm Online* 20th Anniversary celebration (June 6, 2026 — +20% skill event, dragon-slaying events, retrospective trailer).
- **[S12]** *Games Press* (`gamespress.com`) & *MassivelyOP* (`massivelyop.com`, July–August 2020): July 24, 2020 *Wurm Online* Steam launch, Northern Freedom Isles (*Harmony, Melody, Defiance*, plus *Cadence* in August 2020), and >2,200 combined launch concurrency.
- **[S13]** Chris Neal, *Massively Overpowered*, *"Wurm Online's corporate owner plans a game rebrand and a new integrated cash shop"* (June 14, 2023, `massivelyop.com`): Krister Elmgren's rebrand/cash-shop/Deed Trader retirement announcement and resulting departures of Head GM Enki and volunteer Product Manager Keenan.
- **[S14]** Justin Olivetti, *Massively Overpowered* (December 6, 2023, `massivelyop.com`): visual gathering system overhaul.
- **[S15]** Chris Neal, *Massively Overpowered*, *Choose My Adventure* 3-part series (*"The slow-burning, esoteric start of Wurm Online"*, Sept 1, 2020; *"Mining misadventures in Wurm Online"*, Sept 8, 2020; *"Wurm Online is not for me, and that's OK"*, Sept 22, 2020, `massivelyop.com`).
- **[S16]** *Wurmpedia* & *Wurm Online* official site (`wurmonline.com`): Freedom cluster sailable server borders, multi-crew navigation, and settlement governance.
- **[S17]** *Wurmpedia* Terrain & Digging documentation (`wurmpedia.com`): 40-dirt / 4m slope-flow limits, `flatten`/`level`, retaining walls, and player-dredged ocean canals.
- **[S18]** Steam Store user reviews (`steampowered.com`, App IDs `1179680` & `366220`, late 2026): *Wurm Online* Mixed (~61%–62.5% positive across ~1,629–1,836+ reviews) vs. *Wurm Unlimited* Mostly Positive (~71.6%–72% positive across 1,881–2,251 reviews); recurring testimony on permanence, UI friction, skill-20 paywall, digital-rent upkeep anxiety, and veteran monopolies.
- **[S19]** Graham Smith, *Rock Paper Shotgun*, *"It Takes A Village: Wurm Online And The Value Of Tedium"* (October 19, 2014, `rockpapershotgun.com`).
- **[S20]** Sean Sullivan, *MMOs.com*, *"Wurm Online Game Review"* (July 8, 2015, `mmos.com`): *"Minecraft's scholarly Uncle who drinks Mead because he thinks civilization peaked with Charlemagne."*
- **[S21]** Quintin Smith, *PC Gamer UK* (June 2009, Issue #1201, *"I'm bleeding to death"*, `pcgamer.com`): frontier-survival reportage capturing wilderness lethality and early learning cliff.
- **[S22]** *SteamDB* (`steamdb.info`), *SteamCharts* (`steamcharts.com`), and *WurmNode* (`wurmnode.com` / `wurmonline.com`): *Wurm Online* 1,371 Steam peak (July 26, 2020), 2025–2026 Steam avg 100–150 CCU (monthly peaks 203–398), and ~350–520 combined live players (~383–420 typical); *Wurm Unlimited* 1,958 Steam peak (Oct 25, 2015) and 70–110 avg CCU in 2025–2026.
- **[S23]** Quintin Smith, *Eurogamer*, *"Wurm Online: Heal the world, make it a better place"* (June 26, 2009, `eurogamer.net`).
- **[S24]** *Wikipedia* & *Shacknews* retrospectives: Notch's transition from *Wurm Online* (2007) to *Minecraft* (2009), preserving wilderness survival-crafting loops and direct independent web monetization.
- **[S25]** *Investing.com* (`investing.com`), *TradingView* (`tradingview.com`), *Finbox* (`finbox.com`), *StockAnalysis* (`stockanalysis.com`), and *PitchBook* (`pitchbook.com`): Game Chest Group AB / Gamethrill AB annual revenue (7.431M SEK [2021], 7.221M [2022], 7.739M [2023], 7.691M [2024], ~6.9M–7.4M SEK TTM 2025–2026), positive trailing net profit (~540k–560k SEK), and lean ~3-employee parent + small Code Club AB team structure.
- **[S26]** *Steam Revenue Calculator* (`steam-revenue-calculator.com`), *Gamalytic*, and *VG Insights / Sensor Tower* (`sensortower.com`) models for *Wurm Unlimited* (`366220`): ~67.7k units (undiscounted ~$2.0M list-price Boxleiter ceiling) vs. VG Insights ~147k–150k+ units / ~$3.1M divergence, bounded to ~$0.8M–$3.0M discount-adjusted gross.
- **[S27]** Adam Tingle, *MMORPG.com*, *"Wurm Online Review: The Official Wurm Review"* (January 27, 2012, **77/100**, indexed on `metacritic.com`).
- **[S28]** Richard Cobbett, *PC Gamer*, *"Wurm Online review"* (February 2, 2013, **68/100**, `pcgamer.com`, indexed on `metacritic.com`).
- **[S29]** Brendan Caldwell, *Rock Paper Shotgun*, *"Ridealong: The Last King Of Wurm Online"* (October 14, 2016, `rockpapershotgun.com`).
- **[S30]** *Wurm Assistant* official site (`wurmassistant.com`): retirement of the long-running passive external log-reader due to unpredictable policy enforcement and developer friction.
- **[S31]** Quintin Smith, *Rock Paper Shotgun*, *"Pitchfork Media: A Portrait of Wurm Online"* (March 24, 2010, `rockpapershotgun.com`): New Games Journalism diary of bleeding mountain-lion wounds and hiding an unlocked shack in deep forest from offline theft.
