# Elin — Game Research Dossier (G211)

[Library](../README.md) · [Roster](../research-roster.md) · [Requirements](../research-requirements.md) · [Run ledger](../research-progress-openlegend-adjacent-2026-12-25.md)

---

## 1. Identity, versions, and scope (R01)

- **Title:** *Elin* (working title during early development: *Elin's Inn*; official prequel and spiritual successor to 2007 cult freeware roguelike *Elona*) — Steam App ID `2135150` (companion demo App ID `3288620`) `[S01][S04]`
- **Developer & Publisher:** **noa / Lafrontier** (solo Japanese indie creator with community/editorial localization collaborators and primary composer **NINO**) `[S01][S03][S08]`
- **Engine:** **Unity** (2.5D tile-based isometric pixel-art engine with native package modding, Steam Workshop integration, and BepInEx support) `[S01][S15]`
- **Crowdfunding, Release & Pricing:**
  - **May–June 2023 Kickstarter:** Raised **¥63,505,185 JPY (~$450,000–$470,000 USD at May–June 2023 closing FX; ~$400,000–$420,000 at 2025–2026 weak-yen rates)** from **5,925 backers**, smashing its initial ¥5,000,000 goal `[S03]`.
  - **November 1, 2024:** Steam Early Access launch (**$19.99 USD** retail price) with Steam Workshop, Achievements, and Cloud Saves; peaked at **18,239 concurrent Steam players** on **November 24, 2024** `[S01][S04]`.
  - **2024–2026 Rolling Early Access:** Sustained high-velocity rolling updates chronicled in monthly *Elin State of the Game* developer dispatches (covered by *Automaton West*), crossing **350,000+ official copies sold by early January 2026** while continuously expanding housing, crafting, quests, pets/automatons, and sandbox mechanics `[S05][S06]`.
- **Scope Boundary:** Covers *Elin*'s 2024–2026 Steam Early Access release and Kickstarter provenance, explicitly distinguishing its 30-years-earlier setting in Ylva from 2007's *Elona*.

---

## 2. Core mechanics and design absences (R02)

*Elin* fuses **hyper-systemic traditional roguelike dungeon crawling** with **sandbox survival, crafting, land ownership, taxation, tourism, and quirky village life simulation**—frequently likened by press to a *"colorful Kenshi"* or *"Japanese Dwarf Fortress"* alongside *Caves of Qud* `[S01][S02][S10][S11]`.

### Core Systems
1. **Races, Classes, Turn-Based Roguelike Combat & Procedural *Nefia* Dungeons:**
   - Deep character creation pairs eccentric **Races** (*Yerles, Elea, Juere, Eulderna, Fairy, Lich, Golem, Chaos Shape* [which grows extra body slots as it levels], and challenge-run *Snail*) with **Classes** (*Warrior, Thief, Wizard, Farmer, Pianist, Warmage, Tourist, Executioner, Inquisitor*, etc.), shaping starting feats, equipment slots, and innate affinities `[S02][S09]`.
   - Core adventuring runs on **classic turn-based, grid-based roguelike combat** across overland encounters and procedurally generated multi-floor ***Nefia* dungeons**—blending melee, ranged, spell-stock spellcasting (learned from finite spellbooks across elemental/healing/hex domains), status effects, elemental resistances, and boss loot chests `[S02][S09]`.
2. **Land Deeds, Multi-Story Town Building & Policies:**
   - Acquiring a **Land Deed** lets players claim wilderness plots, terraform terrain, construct multi-story layouts, designate farms/pastures/stockpiles, and configure a **Home Board** setting settlement policies (weed/debris management, guard stances, visitor flow) `[S02]`.
3. **Taxation, Shops & Tourism Economy:**
   - Land ownership carries regular monthly **property tax bills** delivered to the mailbox/hearthstone and paid by interacting with public city **Tax Boxes** (Mysilia, Palmia, Derphy), via a personal home **Tax Chest** acquired later with furniture tickets, or through automated bank deduction under the Lv. 2 Hearthstone *Transfer Tax Payment* policy; ignoring tax bills escalates crime/debt status and triggers faction hostility `[S02]`.
   - Players offset taxes by enacting the **Open for Business** Home Board policy and placing **Sales Tags** on items or surplus storage containers (paired with an optional **Goods Restock Sign** so residents auto-restock them from shared storage) alongside **Guest Beds** and aesthetic tourist attractions whose **Tourism ratings** generate passive visitor income `[S02]`.
4. **Recruitable Residents, Companions & Settlement Automation:**
   - Players recruit named NPCs, townsfolk, monsters, or captives through quests, persuasion, and sandbox mechanics; residents double as combat allies and town labor (farming, hauling, restocking tagged trade goods, patrolling as guards) with full custom gear and elemental resistance management `[S02]`.
5. **Use-Based Skill Growth, *Potential* & Culinary Stat Scaling:**
   - Pure **"use-it-to-improve-it"** skill progression (running trains Athletics; crafting trains craft skills; taking hits trains armor/evasion) governed by each skill's **Potential %** multiplier `[S02]`.
   - **Food Drives Permanent Attributes:** Beyond preventing starvation, eating high-quality meals permanently raises core character stats—making food preservation (**Cooler Boxes** and powered Fridges), farming, and cooking central long-term progression pillars `[S02]`.
6. **Pantheon Worship, Survival Hazards & Wild Sandbox Freedom:**
   - Players swear allegiance to flawed, eccentric **Gods of Ylva** (*Jure, Mani, Ehekatl, Kumiromi, Opatos, Lulwy, Itzpalt*), building altars and accumulating **Piety** for unique blessings, artifacts, and divine pets while honoring each deity's taboos `[S02][S09]`.
   - Supports bizarre non-combat careers—traveling musician, farmer, innkeeper, thief, angler, brewer—alongside *Nefia* delving, shared-container crafting logistics, fatigue/hunger survival, and periodic mutating **Etherwind** storms inflicting *Ether disease* `[S02][S09][S10]`.

### Explicit Design Absences
- **No multiplayer or co-op:** Strictly a single-player sandbox RPG `[S01]`.
- **No photorealistic 3D presentation or voice-acted cinematics:** Relies on dense, charming 2.5D isometric tile sprites and eccentric text logs `[S10]`.
- **No LLM/free-form conversational NPC dialogue:** NPCs operate via deep systemic state, traits, jobs, schedules, and quirky procedural interactions rather than natural-language chat `[S02][S10]`.

---

## 3. Items, entities, and systemic composition (R03)

| System Layer | Representative Entities & Items | Systemic Coupling |
| --- | --- | --- |
| **Settlement & Civic Economy** | **Oren** (primary currency & tax payment), **Gold Bars** (town-development asset via bonus tax), **Platinum Coins** (skill training & Potential), **Land Deed**, **Home Board** policies (*Open for Business*, *Transfer Tax Payment*), city **Tax Boxes** / home **Tax Chest** & periodic tax bills, **Sales Tags** & **Goods Restock Signs**, Guest Beds & Tourism ratings, Shared Storage chests `[S02]` | Turns property ownership into an active economic engine—requiring productive tagged-container sales, guest-bed inns, or adventuring income to avoid criminal debt. |
| **Combat, Dungeons & Survival** | Procedural **Nefia** dungeons, finite Spellbooks, **Cooler Boxes** & powered Fridges, multi-ingredient meals (permanent attribute XP), Skill **Potential %**, Handyman's Workbench, **Etherwind** mutations `[S02][S09]` | Links agriculture, cooking, and cold storage directly to combat power—ensuring peaceful homesteading feeds deep Nefia readiness. |
| **Companions & Religion** | Recruited NPCs/monsters/guards, elemental-resist gear, Divine Altars, **Piety** offerings, God-specific artifacts & pets `[S02][S09]` | Allows a single entity to seamlessly shift between shop clerk, farmhand, and front-line dungeon bodyguard. |

---

## 4. Fictional economy, progression, time, and loss (R04)

- **Recurring Tax Pressure as Sandbox Motor:** Unlike cozy builders where **Oren** accumulates aimlessly, *Elin*'s monthly property tax bills (paid in **Oren**, with optional extra tax payments earning **Gold Bars** for town upgrades alongside **Platinum Coins** for skill training) create gentle, persistent economic gravity pushing players to optimize farms, craft goods, recruit shopkeepers, and raise settlement Tourism ratings `[S02][S06]`.
- **Unbounded Hybrid Progression:** Because eating great meals permanently grows stats and every physical action raises use-based skills scaled by **Potential**, a player spending twenty hours running a bakery and inn genuinely strengthens their character alongside *Nefia* dungeon crawlers `[S02]`.
- **Business-Model Separation:** *Elin*'s fictional Oren/Gold Bar/Platinum Coin economy is strictly single-player and completely separate from its **$19.99 USD** Steam Early Access buy-to-play price and 2023 Kickstarter funding—with zero cash shop, microtransactions, subscriptions, or paid DLC `[S01][S03]`.
- **Death, Oaths, Reset & Return Loops:** By default, player death resurrects the character back at base/town with manageable Oren/item/stat penalties rather than wiping a 100-hour settlement—while optional hardcore **Oaths** (such as *Oath of Eternity* permadeath and anti-save-scumming rulesets) let traditional roguelike purists lock in ironman stakes `[S02][S14]`. Karma drops from theft or absurd mishaps, Etherwind mutations reshape bodies permanently until cured, and unpaid taxes turn town guards hostile—creating unforgettable, hilarious emergent stories (`"dense as a neutron star"`), while experimental race/class build restarts (e.g., Snail or Chaos Shape runs) and high-velocity monthly Early Access content drops pull veterans back repeatedly `[S02][S06][S09][S10]`.

---

## 5. Worked cross-system gameplay situations (R05)

*All six situations below are constructed from verified systems documentation, developer letters, and community/press accounts; they are not firsthand play logs.*

### Situation 1: Funding Monthly Land Taxes Through Innkeeping & Tourism
- **Intention:** Keep a newly claimed **Land Deed** homestead solvent without diving dangerous *Nefia* dungeons every week `[S02]`.
- **Conditions:** Monthly property tax bill arrives in the mailbox; base sits near a regional road with low early Tourism `[S02]`.
- **Actions:** Player sets up guest beds, beautifies grounds with high-value furniture and figurines, enacts the **Open for Business** Home Board policy, applies **Sales Tags** to surplus storage containers (paired with a **Goods Restock Sign** so residents auto-restock them), and sets weed-clearing policies `[S02]`.
- **Interaction:** Rising **Tourism rating** draws visiting NPC travelers who pay overnight lodging fees for guest beds and automatically buy Sales-Tagged surplus; player pays the monthly bill at a city **Tax Box** (or later via a furniture-ticket home **Tax Chest** or automated Lv. 2 Hearthstone *Transfer Tax Payment* policy) before deadline `[S02]`.
- **Result:** Settlement achieves self-sustaining passive income while funding future crafting upgrades `[S02]`.
- **Next decision:** Expand into a second specialized settlement or invest surplus funds into Skill Potential training `[S02]`.

### Situation 2: Cold-Storage Gastronomy Feeding Dungeon Stats
- **Intention:** Break through a difficult *Nefia* dungeon combat ceiling without mindless low-level mob grinding `[S02]`.
- **Conditions:** Player's core Strength/Endurance attributes lag behind deep dungeon foes; raw ingredients spoil quickly `[S02]`.
- **Actions:** Player prioritizes acquiring a **Cooler Box** (and later a powered Fridge) to preserve fresh harvests and monster cuts, levels Cooking via use-based practice, and worships **Kumiromi (God of Harvest)** for agricultural blessings `[S02][S09]`.
- **Interaction:** High-quality cooked meals grant permanent attribute growth scaled by **Potential**—converting peaceful farm-to-table logistics directly into combat durability `[S02]`.
- **Result:** Character returns to the *Nefia* markedly stronger through culinary craftsmanship `[S02]`.
- **Next decision:** Equip dungeon companions with fire/ice resistance armor and share freshly cooked meals across the squad `[S02]`.

### Situation 3: Surviving an *Etherwind* Storm While Traveling Between Vernis and Palmia
- **Intention:** Haul trade goods and complete errands between the mining crater town of **Vernis** and royal capital **Palmia** `[S09]`.
- **Conditions:** Forecasting signals an approaching mutating **Etherwind** storm; prolonged outdoor exposure causes *Ether disease* `[S09]`.
- **Actions:** Player ducks into roadside shelter/town interiors to craft, read skill books, and perform music for tavern patrons until the wind clears `[S09][S10]`.
- **Interaction:** Environmental hazard turns mundane regional travel into strategic timing while rewarding indoor non-combat hobbies (reading, crafting, playing music) `[S02][S09][S10]`.
- **Result:** Avoids debilitating mutations while raising non-combat skills productively `[S02][S09]`.
- **Next decision:** Stockpile **Ether Antibodies (Potions of Cure Corruption)** via Small Medals, Palmia Casino chips, or Yowyn Ecopos (optionally blessing them at an altar) if stray Ether disease symptoms slip through `[S02][S09]`.

### Situation 4: Changing Patron Deities Without Triggering Ruinous Divine Wrath
- **Intention:** Pivot from early farming under **Kumiromi** to cybernetic/automation perks under **Mani (God of the Machine)** `[S02][S09]`.
- **Conditions:** High accumulated Piety with Kumiromi; switching faiths risks divine punishment and losing faith-locked bonuses `[S02]`.
- **Actions:** Player prepares contingency healing/supplies before converting at an altar of Mani, rebuilds Piety through offerings, and leverages Mani's mechanical affinities `[S02][S09]`.
- **Interaction:** Religion acts as a genuine mid-campaign strategic build commitment with real switching costs and colorful mythological rivalries (such as Lulwy's famous grudge against Mani) `[S02][S09]`.
- **Result:** Playstyle pivots organically mid-run without restarting the save `[S02]`.
- **Next decision:** Pursue Mani's unique divine artifacts and companion perks `[S09]`.

### Situation 5 (Failure / Counterexample): The Steep Learning Curve & Karma Disaster
- **Intention:** Jump casually into *Elin* expecting a streamlined cozy farming sim `[S06][S10]`.
- **Conditions:** Dense roguelike UI, opaque interconnected survival rules, unforgiving Karma/crime triggers, and minimal hand-holding `[S06][S10]`.
- **Actions:** Newcomer forgets an overdue tax bill in their pack instead of paying at a city Tax Box (e.g., in Mysilia or Palmia), accidentally eats questionable meat or misclicks a theft in Palmia, and tanks their Karma rating `[S02][S10]`.
- **Interaction:** Town guards turn hostile on sight while mounting debt spirals out of control—generating hilarious chaos for *Dwarf Fortress* veterans but overwhelming newcomers expecting relaxed onboarding `[S02][S06][S10]`.
- **Result:** Highlights *Elin*'s primary criticism across Steam reviews: steep initial complexity and heavy mid-game grind `[S14]`.
- **Next decision:** Install Steam Workshop QoL/UI mods (like *Auto Act* or *Mod Options*) or consult community wikis to decode hidden formulas `[S07]`.

### Situation 6 (Limitation / Counterexample): Quirky Sandbox Absurdity vs. Grounded Social Realism
- **Intention:** Experience grounded interpersonal drama, nuanced human negotiations, and emotionally realistic village politics.
- **Conditions:** *Elin* deliberately embraces irreverent Japanese isekai/roguelike dark humor (throwing eccentric items, whimsical cat-god **Ehekatl**, absurd mutations, chaotic pet exploits) `[S09][S10]`.
- **Actions:** Player interacts with town residents expecting deep conversational memory or organic gossip networks.
- **Interaction:** Residents excel as mechanical workers, shoppers, and dungeon pals, yet their social life remains comical roguelike theater rather than grounded psychological realism `[S02][S10]`.
- **Result:** Delivers unmatched mechanical toybox freedom, while highlighting the exact emotional/conversational realism space Open Legend aims to own `[S10]`.
- **Next decision:** Borrow *Elin*'s interconnected crafting/culinary/civic economy while keeping Open Legend's human relationships grounded and memory-driven.

---

## 6. People, AI, social dynamics, and multiplayer topology (R06)

- **Strictly Single-Player Sandbox:** Zero multiplayer infrastructure—100% of CPU and design budget goes into dense single-player simulation `[S01]`.
- **Hybrid Companions & Residents:** Named early companions (**Ash**, **Loytel**, **Farris**) anchor story beats alongside endlessly recruitable generic/monster residents who haul, farm, guard, tend shops, and fight beside the player `[S02][S09]`. NPC behavior excels at systemic sandbox utility (reacting to crimes, taxes, tourism, and combat) rather than nuanced dialogue or deep social cognition `[S02][S10]`.

---

## 7. Art direction, audio, UI, and game feel (R07)

- **Charming 2.5D Isometric Pixel Art:** Upgrades *Elona*'s austere 2007 top-down tiles into crisp, colorful, readable 2.5D isometric pixel art inside Unity, accommodating massive item/furniture variety with tiny solo-developer asset overhead `[S01][S10]`.
- **Audio & Soundtrack:** Primary composer **NINO** created iconic original tracks (notably the atmospheric god hymns for Ylva's pantheon), paired with remastered music carried over from 2007's *Elona* and curated ambient retro soundscapes that reinforce *Elin*'s cozy-yet-weird personality `[S08]`.
- **UI & Control Density:** Traditional roguelike depth brings notoriously dense menus, hotkeys, and hidden mechanics—leading players to rely heavily on Steam Workshop UI/automation QoL mods (and prompting noa to integrate popular community UI ideas like *Mod Config GUI* directly into base *Elin*) `[S14][S07]`.

---

## 8. Lore, worldbuilding, and narrative structure (R08)

*(Contains setting and lore spoilers for Ylva's 11th Era, early Vernis/Palmia story beats, and Elona prequel connections.)*

- **Setting — 11th Era of Ylva (30 Years Pre-*Elona*):** Set in the scarred fantasy continent of **Ylva (Ilva)**, exploring long-simmering geopolitical and ecological tensions between humanity and the magical, forest-attuned **Elea**, haunted by the ancient eldritch **Meshera** ("Star-Eating Giant") cataclysm and sweeping mutating **Etherwind** corruption storms `[S01][S09]`.
- **Key Locations & Early Companions:** Anchored by the crater mining settlement of **Vernis** (a key prequel anchor for *Elona* veterans) and the grand royal capital **Palmia**, with dryly sarcastic early companion **Ash**, debt-ridden survival guide **Loytel**, and local guide **Farris** `[S09]`.
- **The Pillar Gods of Ylva:** Deeply memorable, flawed deities whose personal grudges color world flavor—**Jure** (Healing), **Mani** (Machine, estranged from sponsor **Lulwy** of Wind after ascending to godhood wiped his mortal memories), whimsical cat-god **Ehekatl** (Luck), **Kumiromi** (Harvest), reflective strongman **Opatos** (Earth), and arrogant primordial **Itzpalt** (Elements) `[S09]`.

---

## 9. Production history, team, technology, and pivots (R09)

- **Solo Passion Craft Spanning 17 Years of Lineage:** Solo developer **noa (Lafrontier)** spent years refining the cult 2007 freeware legend *Elona* before moving to Unity to build *Elin* as a modern commercial successor `[S01][S03][S10]`.
- **Transparent Crowdfunded Independence:** Using a ¥63.5M (~$450k–$470k at May–June 2023 FX; ~$400k–$420k at 2025–2026 weak-yen rates) 2023 Kickstarter and direct Steam Early Access (Nov 1, 2024) with no corporate publisher, noa pushes exceptionally frequent rolling updates and monthly *State of the Game* newsletters covered globally via *Automaton West* `[S01][S03][S06]`.

---

## 10. Marketing, distribution, and virality (R10)

- **Pure Cult Word-of-Mouth Breakout:** Launched into Steam Early Access in *"near-total silence"* outside niche roguelike circles (*GamesRadar+*), yet exploded organically across Japan, China, and the US via 90%–93%+ Very Positive Steam reviews, hilarious emergent-story Reddit/YouTube clips, *Automaton West* monthly coverage, and a free Steam demo (`3288620`) `[S01][S05][S10][S14]`.

---

## 11. Commercial outcomes and economic analysis (R11 — Oct 13 Amendment)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *Elin* (noa / Lafrontier; Windows PC via Steam Early Access, App ID `2135150`, Demo `3288620`): **$19.99 USD** buy-to-play Early Access with zero paid DLC and zero microtransactions; preceded by May–June 2023 Kickstarter. `[S01][S03]` |
| **Measurement period** | May–June 2023 Kickstarter through November 1, 2024 Steam EA launch, early January 2026 official sales milestone, and December 25, 2026 telemetry. `[S03][S04][S05]` |
| **Metric and currency** | Official Kickstarter pledge total (JPY / USD approx.); official developer-reported unit milestone (copies, early Jan 2026); observed Steam peak CCU (`2135150`); third-party Steam unit & unadjusted gross-revenue estimates (USD). Exact lifetime net revenue and operating expenses remain private. `[S03][S04][S05]` |
| **Reported results** | Kickstarter raised **¥63,505,185 JPY (~$450k–$470k USD at May–June 2023 closing FX; ~$400k–$420k at 2025–2026 weak-yen rates)** from **5,925 backers** (vs. ¥5M goal) `[S03]`; **350,000+ copies sold** officially reported via *Automaton West* in **early January 2026** `[S05]`; all-time Steam peak **18,239 CCU** on **November 24, 2024** `[S04]`; thousands of Steam reviews sustaining **Very Positive (~90.4%–93.2%)** `[S14]`. |
| **Estimated revenue** | **Lifetime Steam unadjusted gross revenue (Low / Base / High):** **$5.4M / $6.8M / $8.3M+ USD** across **350k / 430k / 515k+** estimated Steam copies (including Kickstarter keys; excludes private post-Jan 2026 audited figures) `[S04][S05]`. |
| **Method and assumptions** | Anchors on the verified **350,000+ copy floor (early January 2026)** plus Gamalytic / SteamDB / SteamSpy owner ranges (350k–540k). Bounded arithmetic applies monotonically increasing illustrative blended gross realizations across US/JP/CN regional pricing of **~$15.4 (low: 350k × $15.4 ≈ $5.4M)**, **~$15.8 (base: 430k × $15.8 ≈ $6.8M)**, and **~$16.1 (high: 515k × $16.1 ≈ $8.3M)**. **Critical qualification:** Unadjusted gross figures **do not deduct Valve's ~20%–30% platform cut, VAT/withholding taxes, refunds, Kickstarter fulfillment, or contracted composer/localization costs**, and third-party Steam trackers rely on **correlated review-count models** rather than audited Lafrontier accounts `[S03][S04][S05]`. |
| **Confidence and uncertainty** | **Very high confidence** in the verified 350k+ sales milestone and strong solo-studio commercial surplus; **moderate precision** on exact lifetime net profit after regional pricing, taxes, and collaborator fees. |
| **Costs and sustainability** | Ultra-lean solo creator (**noa / Lafrontier**) with zero corporate publisher cut, contracted music (**NINO**), and localization/community collaborators `[S01][S08]`. Even conservative net proceeds comfortably finance multi-year Early Access development through 1.0 and beyond without external capital `[S04][S05]`. |
| **Judgment** | **Landmark solo-indie commercial triumph for Lafrontier.** Proves that deep, eccentric systemic sandbox gameplay at $19.99 with pixel-tile art and zero AAA ad spend can clear 350,000+ copies and $5.4M–$8.3M+ in gross sales through sheer mechanical obsession and cult word-of-mouth `[S04][S05][S10]`. |

### Economic explanation

*Elin* stands alongside *Manor Lords* (G162) and *Vintage Story* (G160) as **ironclad proof of solo/tiny-team systemic ROI**. On a **$19.99** Early Access ticket with zero AAA marketing spend, pixel-tile art, and one core creator, *Elin* cleared **350,000+ confirmed sales by early January 2026 and ~$5.4M–$8.3M+ estimated gross** because hardcore sandbox RPG players will eagerly pay and evangelize for *genuine mechanical depth and freedom* `[S04][S05]`.

---

## 12. Reception, player testimony, and enjoyment vs. abandonment (R12)

### Editorial Coverage & Critical Impressions
*Explicit R12 evidence boundary: Because Elin is a Japanese solo-developer Steam Early Access roguelike, mainstream Western outlets (including IGN, GameSpot, PC Gamer, RPG Site, Noisy Pixel, and Rock Paper Shotgun) had **not published formal scored reviews** as of December 25, 2026 `[S13]`. Substantive critical consensus therefore draws on named press features, international enthusiast reporting, and contrasting Steam player testimony.*

1. **GamesRadar+ — Austin Wood (Early 2025 critical feature):** Dubbed *Elin* *"dense as a neutron star"* and *"loud-and-proud weird,"* placing it directly beside *Caves of Qud* and *Dwarf Fortress* while marveling that it earned thousands of glowing Steam reviews in near-total mainstream silence `[S10]`.
2. **PCGamesN — Alex McHugh (November 2024 critical feature):** Described *Elin* as a **"colorful *Kenshi*"** and *Project Zomboid*-meets-MMO sandbox where *"you have the world at your fingertips, but you only get one shot at it"* `[S11]`.
3. **Automaton West — Đorđe P. & editorial staff (2024–2026 ongoing reporting & translated *State of the Game* dispatches):** Chronicled *Elin*'s 350,000+ sales surge (early January 2026) across the US, Japan, and China, praising its chaotic blend of roguelike combat, farming, shopkeeping, and relentless developer patch velocity `[S05][S06]`.
4. **PC Gamer (November 2024 monthly PC release roundup):** Included a brief release-calendar mention of *Elin*'s Early Access debut alongside broader November indie launches (no dedicated full review or standalone feature) `[S12]`.

### Steam Player Testimony (`App ID 2135150`)
- **Standing (Late 2026):** **Very Positive (~90.4%–93.2% positive)** across thousands of user reviews `[S14]`.
- **Positive testimony:** Celebrates staggering emergent freedom (play as innkeeper, musician, farmer, tax-evader, or god-blessed *Nefia* delver), relentless rolling updates from noa, nostalgic *Elona* spirit, and rich Steam Workshop QoL modding `[S02][S14][S07]`.
- **Critical testimony:** Contrasting negative/mixed Steam reviews pinpoint (1) steep, opaque onboarding and unintuitive traditional roguelike hotkeys/menus, (2) heavy mid/late-game skill and material grind, (3) punishing Karma/tax traps for unwarned newcomers, and (4) occasional translation/localization roughness or rolling-EA balance swings `[S06][S14]`.

### Why play is enjoyable, compelling, repetitive, or abandoned
- **Enjoyment loop:** Infinite combinatorial toybox discovery—cooking permanent stat meals, building tourist inns to pay taxes, switching gods, and triggering absurd emergent stories every session `[S02][S10]`.
- **Repetition & abandonment:** Dense menu micromanagement, opaque math formulas, and slow late-game *Potential*/material grinds cause players who bounce off classic roguelike UX to either lean heavily on Steam Workshop QoL mods or step away `[S14][S07]`.

---

## 13. Creation, modding, and R15 investigation (R15)

- **Screening Verdict:** **`yes` (Windows PC via Steam Early Access; assessed December 25, 2026)** — Active native **Steam Workshop** + **BepInEx** C# plugin + **Nexus Mods** ecosystem deeply woven into everyday play `[S01][S15][S07]`.

### 1. Three-level creation distinction & platform vs. creator boundary
- **Level 1 — In-Game Building & Settlement Design:** Players sculpt multi-story towns, farms, inns, shops, and Home Board policies natively `[S02]`.
- **Level 2 — Native Package / Asset Mods (Steam Workshop):** Built-in package loader supports custom character sprites, tiles, portraits, music, localization packs, races, and classes via one-click **Steam Workshop** subscriptions `[S15]`.
- **Level 3 — Code / QoL Plugins (Unity BepInEx / Harmony):** Compiled C# **BepInEx** DLL plugins hook Unity assemblies to automate repetitive chores, expose hidden stats/shopkeepers, reconfigure XP curves, build XML config GUIs, and power auto-translation (`XUnity.AutoTranslator`) `[S15][S07]`.

| Platform / engine provides (*Elin* / Lafrontier) | Creator / modder must supply |
| --- | --- |
| Unity Mono runtime, native package-mod loader, and integrated **Steam Workshop** `[S01][S15]` | Custom sprites/portraits, balance tables, new races/classes, or C# BepInEx QoL plugins `[S07]` |
| Frequent rolling EA updates, transparent *State of the Game* notes, and occasional native absorption of top QoL mods `[S06][S07]` | Ongoing BepInEx plugin recompiles whenever frequent EA patches alter internal Unity classes `[S15]` |

### 2. Mod taxonomy, scope, and creation workflows
- **Four dominant mod families:** (a) **Configuration & UI frameworks** (*Mod Options*, *Mod Config GUI*); (b) **Automation & repetitive-action QoL** (*Auto Act*, inventory/shop trackers); (c) **Progression & race/balance customizers** (*Experience Configurator*, *Chaos Shape* tweaks); and (d) **Visual, sprite, portrait & localization packs** (`XUnity.AutoTranslator`, custom tiles/portraits) `[S15][S07]`.
- **Constructed novice workflow (Asset/Package mod):** Prepare custom PNG sprites, portraits, or Excel/JSON asset tables matching *Elin*'s native package folder structure, drop into `Package/` locally to verify in-game loading, and upload via the Steam Workshop uploader `[S15]`.
- **Constructed expert workflow (BepInEx C# plugin):** Reference *Elin*'s Unity assemblies and Harmony, write a BepInEx plugin hooking UI or gameplay routines (optionally binding settings through EvilMask's *Mod Options*), compile the DLL, test against current Stable and Nightly EA branches, and publish to Steam Workshop or Nexus Mods; mod authors own plugin bug reports while Lafrontier owns unmodded engine and package-loader bugs `[S15][S07]`.

### 3. Concrete verified Steam Workshop / BepInEx mod profiles

| Mod & author | Category | What it changes and why it matters |
| --- | --- | --- |
| ***Mod Options*** (**EvilMask**) `[S07]` | Shared config framework | Lets modders expose XML/code settings cleanly inside an in-game GUI without forcing players to hand-edit `.cfg` files. |
| ***Mod Config GUI*** (**xTracr**) `[S07]` | Config UI (adopted natively!) | Provided clean in-game BepInEx configuration editing; notably, its core functionality was **later integrated natively into base *Elin*** by noa—a textbook feedback loop between modders and a solo developer. |
| ***Experience Configurator*** (**Igorrr**) `[S07]` | Progression tuning | Exposes global and per-category skill/attribute XP multipliers via `igorrr.experience_configurator.cfg`, letting players soften mid-game grind. |
| ***Auto Act*** & ***Auto Act - Ally Expansion*** (**Redgeioz**) `[S07]` | Automation QoL | Automates repetitive gathering, crafting, and companion task chains, directly addressing traditional roguelike click fatigue. |
| ***KnowWhoYouBuy*** (**NPOu**) `[S07]` | Interface utility | Adds an option to inspect the stats and attributes of any character you talk to—including pets, slaves, or residents before purchasing or recruiting them. |
| ***Chaos Shape Body Part per Level*** (**Mimic Food**) `[S07]` | Race/balance mod | Customizes *Chaos Shape* body-slot growth cadence for experimental builds. |

### 4. Compatibility, conflicts, save durability, and Early Access breakage
- **High-velocity EA patch churn:** Because solo developer noa ships exceptionally frequent Stable and Nightly Early Access builds, BepInEx C# Harmony plugins regularly break when internal class signatures shift—forcing players to match Stable vs. Nightly mod versions carefully `[S06][S15]`.
- **Save-removal hazard:** Pure UI/QoL mods (*Auto Act*, *KnowWhoYouBuy*, *Mod Options*) generally toggle safely, whereas removing content mods that inject custom **races, classes, furniture, or items** mid-save can leave invalid entity references or corrupt saves unless backed up first `[S15]`.

### 5. Ecosystem governance, distribution, permissions, and IP/safety
- **Steam Workshop + Nexus governance:** Steam Workshop provides one-click delivery, dependency linking, and Valve DMCA/malware moderation, while Nexus Mods hosts alternate distributions and adult/external packs. Because compiled BepInEx DLLs execute arbitrary native C# code, players rely on community scrutiny and Workshop reporting rather than engine sandboxing `[S15]`.

### 6. Creator & platform incentives
- **Community-driven passion & developer adoption:** Modders work unpaid out of 17-year *Elona*/*Elin* fandom enthusiasm (with modest Nexus Donation Points / Ko-fi tips). Crucially, noa's responsiveness—including absorbing core *Mod Config GUI* features directly into the base game—rewards community engineering with genuine lasting impact on *Elin* itself `[S07]`.

### 7. Transferable principles & explicit Open Legend boundaries
- **High-value transfer:** *Elin*'s **native data/package mod folder**, **developer absorption of proven QoL patterns**, and clear separation between lightweight asset/table packages and deep code plugins offer strong lessons for lowering UX friction `[S15][S07]`.
- **Hard Open Legend boundaries:** Open Legend strictly prohibits untrusted runtime DLL/Harmony code injection and requires authored world definitions to remain untrusted data within validated trusted schema families ([Boundaries](../../../../AGENTS.md#boundaries)), while rejecting legacy save-migration scaffolding during active development ([Development save policy](../../../../AGENTS.md#development-save-policy)).

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *Elin* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Food quality driving permanent capability & cold storage (*Cooler Boxes* / Fridges)** | Tie culinary craft, nutrition, and preservation directly to lasting character resilience and expedition readiness so cooking matters beyond hunger timers | Do not obscure how meals affect character growth behind opaque hidden spreadsheet formulas | [Food preparation](../../../../docs/food-preparation.md) · [Changing supplies (proposed DG19)](../../../../docs/worlds/base/changing-supplies.md) · [Survival](../../../../docs/worlds/base/survival.md) |
| **Use-based growth scaled by *Potential* + civic taxes/inns/shops** | Let everyday labor (trading, innkeeping, crafting, travel) grow practical competence naturally while civic upkeep gives settlement economics concrete purpose | Avoid overwhelming newcomers with punishing opaque tax-bill traps or cluttered roguelike menus | [Authored stats (broader stats proposed)](../../../../docs/projects/authored-stats-feature-spec.md) · [Action experience](../../../../docs/action-experience.md) · [Practical competence](../../../../docs/worlds/base/practical-competence.md) · [Worlds and belonging (strategic direction)](../../../../docs/product-scalability/worlds-and-belonging.md) · [Trade casebook](../../../../docs/features/npc-behavior/trade.md) |
| **Solo-dev systemic density beating AAA visuals on ROI** | Validates Open Legend's focus on deep, composable world mechanics and authentic character lives rather than chasing bloated AAA cinematic budgets | Never sacrifice clear UI legibility or grounded emotional warmth for chaotic gag-roguelike absurdity | [UI design brief](../../../../docs/ui-design-brief.md) · [Compelling characters](../../../../docs/projects/compelling-characters-feature-spec.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (noa/Lafrontier, Steam `2135150`, Unity, May–Jun 2023 Kickstarter, Nov 1, 2024 EA, Nov 24, 2024 18,239 CCU peak, early Jan 2026 350k+ sales, $19.99) |
| **R02** | §2 (races/classes, turn-based combat/spellcasting & procedural *Nefia* dungeons, Land Deeds/Home Board, city Tax Boxes / Tax Chest, shops/tourism, recruitable residents, use-based growth/Potential/food stats, Pillar Gods, Etherwind, absences) |
| **R03** | §3 (civic economy, Nefia/culinary/survival progression, companions & religion) |
| **R04** | §4 (tax pressure as economic motor, non-combat stat growth, death penalties & hardcore *Oath of Eternity* / restart rules, high-chaos roguelike losses) |
| **R05** | §5 (6 constructed situations including innkeeping/taxes, cold-storage gastronomy, Etherwind shelter, switching deities, Karma/UI onboarding cliff, and gag-chaos vs realism) |
| **R06** | §6 (single-player density, named companions Ash/Loytel/Farris + systemic resident workers) |
| **R07** | §7 (2.5D Unity pixel art readability, composer **NINO** & remastered *Elona* tracks, roguelike UI/control density) |
| **R08** | §8 (spoiler warning; 11th Era of Ylva, 30 yrs pre-*Elona*, Elea, Vernis/Palmia, Etherwind, 7 Pillar Gods) |
| **R09** | §9 (17-year solo *Elona* → *Elin* craft, transparent Kickstarter & monthly newsletters) |
| **R10** | §10 (cult word-of-mouth breakout across JP/CN/US + free Steam demo) |
| **R11** | §11 (full 9-field October 13 commercial table + economic explanation: ¥63.5M Kickstarter, early Jan 2026 350k+ official sales, $5.4M–$8.3M+ unadjusted gross, 18,239 peak, solo sustainability without unproven margin claims) |
| **R12** | §12 (explicit R12 scored-review evidence limit + GamesRadar+ Austin Wood, PCGamesN Alex McHugh, Automaton West, PC Gamer + Very Positive ~90.4%–93.2% Steam testimony & enjoyment/abandonment analysis) |
| **R13** | §14 (Open Legend transfer table mapped to existing owner docs) |
| **R14** | §15 (coverage map, reading routes, annotated source register `[S01]`–`[S15]`, retrieval boundary) |
| **R15** | §13 (full 7-part R15 investigation: PC/date gate, Steam Workshop + BepInEx + Nexus, 6 verified named mods/authors incl. EvilMask, xTracr native adoption, Igorrr, Redgeioz, NPOu, Mimic Food; patch churn, governance/incentives, Open Legend boundaries) |

### Reading routes
- **Fast route (5 minutes):** §1 (Kickstarter & solo-dev profile), §2 (Nefia, taxes, tourism & culinary stats), §5 (situations 1, 2, and 5), §11 (solo ROI math), and §14 (Open Legend lessons).
- **Systemic progression & modding study:** §§2–4 and §13 (use-based skills, food-driven attributes, and all 7 R15 parts).

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary: External facts gathered via grounded web search summaries on December 25, 2026 without live client execution or direct out-of-sandbox page scraping. Verified outlets, authors, dates, App IDs, and domains are cited without fabricating URL slugs.*

- **[S01]** Steam Store (`steampowered.com`, App ID `2135150`, Demo `3288620`) & `ylvania.org`: Solo creator **noa (Lafrontier)**, Unity 2.5D engine, November 1, 2024 Early Access ($19.99), prequel 30 years before *Elona*.
- **[S02]** Fandom Wiki, Steam Community guides, & `gemelog.jp`: Races/classes, turn-based combat & spellbooks, procedural *Nefia* dungeons, Land Deeds, Home Board policies (*Open for Business*, *Transfer Tax Payment*), city Tax Boxes / home Tax Chest bills, Sales Tags, Goods Restock Signs, Guest Beds & tourism, recruitable residents, use-based growth/Potential, food permanent stats & Cooler Boxes/Fridges, Ether Antibodies, gods/piety, death/Oath rules.
- **[S03]** Kickstarter & BackerKit (`kickstarter.com`, `backerkit.com`): May–June 2023 campaign raising **¥63,505,185 JPY (~$450k–$470k USD at May–June 2023 FX; ~$400k–$420k at 2025–2026 weak-yen rates)** from **5,925 backers** (vs. ¥5M goal).
- **[S04]** SteamDB (`steamdb.info`), SteamCharts (`steamcharts.com`), Gamalytic (`gamalytic.com`), & SteamSpy: Exact all-time Steam peak **18,239 CCU (November 24, 2024)**; 350k–540k est. units/owners; **$5.4M–$8.3M+** est. unadjusted gross at $19.99 MSRP.
- **[S05]** *Automaton West* — **Đorđe P.** (`automaton-media.com`, early January 2026): Official **350,000+ copies sold** milestone across Japan, China, and the US.
- **[S06]** *Automaton West* (`automaton-media.com`, 2024–2026): Monthly translated *Elin State of the Game* newsletters chronicling high-velocity rolling updates and chaotic sandbox reception.
- **[S07]** Steam Workshop individual listings (`steamcommunity.com`): Verified BepInEx/Workshop mods & authors — **EvilMask** (*Mod Options*), **xTracr** (*Mod Config GUI*, later integrated natively into base *Elin*), **Igorrr** (*Experience Configurator*), **Redgeioz** (*Auto Act* & *Auto Act - Ally Expansion*), **NPOu** (*KnowWhoYouBuy*), and **Mimic Food** (*Chaos Shape Body Part per Level*).
- **[S08]** Steam Store soundtrack credits & Steam Community (`steampowered.com`, `steamcommunity.com`): Primary composer **NINO** (original god hymns & themes) paired with remastered *Elona* music tracks.
- **[S09]** Community lore archives (`note.com`, `reddit.com`): 11th Era of Ylva, Elea, Meshera ("Star-Eating Giant")/Etherwind/Ether disease, Vernis, Palmia, Ash, Loytel, Farris, and the seven Pillar Gods (Jure, Mani, Ehekatl, Kumiromi, Opatos, Lulwy, Itzpalt).
- **[S10]** *GamesRadar+* — **Austin Wood** (Early 2025 feature, `gamesradar.com`): *"dense as a neutron star,"* *"loud-and-proud weird,"* *Caves of Qud*/*Dwarf Fortress* comparison, and stealth-hit breakout.
- **[S11]** *PCGamesN* — **Alex McHugh** (November 2024 feature, `pcgamesn.com`): **"colorful *Kenshi*"** and *Project Zomboid*-meets-MMO sandbox framing.
- **[S12]** *PC Gamer* (`pcgamer.com`, November 2024): Brief monthly PC release-calendar roundup mention of *Elin*'s Early Access debut (no standalone review).
- **[S13]** Grounded review-coverage check (December 25, 2026): Confirmation that mainstream Western outlets (*PC Gamer*, *RPG Site*, *Noisy Pixel*, *RPS*) had not published formal scored reviews of Early Access *Elin*.
- **[S14]** Steam Store & SteamDB (`steampowered.com`, `steamdb.info`): **Very Positive (~90.4%–93.2%)** review standing, contrasting praise for emergent freedom vs. onboarding UI density, mid-game grind, and Karma/tax trap critiques.
- **[S15]** Steam Workshop & Nexus Mods (`steamcommunity.com`, `nexusmods.com`): Native package-mod loader (`Package/`), Unity BepInEx / Harmony architecture, `XUnity.AutoTranslator`, and rolling EA patch-breakage risks.
