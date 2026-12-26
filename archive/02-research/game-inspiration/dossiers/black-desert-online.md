# Black Desert Online — Game Research Dossier (G206)

[Library](../README.md) · [Roster](../research-roster.md) · [Requirements](../research-requirements.md) · [Run ledger](../research-progress-openlegend-adjacent-2026-12-25.md)

---

## 1. Identity, versions, and scope (R01)

- **Title:** *Black Desert Online* (marketed on Steam and modern storefronts as *Black Desert*; Steam App ID `582660`) `[S01][S02]`
- **Developer & Publisher:** **Pearl Abyss** (South Korea; founded September 2010 by **Kim Dae-il**; publicly traded on KOSDAQ/KRX `263750.KQ`; also developed single-player action-adventure *Crimson Desert*, launched March 19–20, 2026) `[S03][S04]`
- **Engine:** Proprietary in-house **Black Desert Engine** (distinct from Pearl Abyss's next-generation **BlackSpace Engine** created for *Crimson Desert*) `[S01][S05]`
- **PC Launch, Remaster & Publishing Evolution (2014–2026):**
  - **South Korea:** Open Beta **December 17, 2014**; commercial launch **July 2015** (originally Daum/Kakao Games; Pearl Abyss took over self-publishing in 2019) `[S02][S06]`.
  - **NA / EU PC:** Launched **March 3, 2016** via Daum Games Europe (rebranded **Kakao Games Europe B.V.** July 2016); launched on **Steam May 24, 2017** (`App ID 582660`, separate account silo from standalone PC launcher) `[S01][S02][S07]`.
  - ***Black Desert Remastered* (August 23, 2018):** Global PBR/HDR/volumetric graphics and orchestral audio overhaul `[S08]`.
  - **NA/EU Self-Publishing Takeover (February 24–25, 2021):** Pearl Abyss assumed direct NA/EU publishing from Kakao Games via mandatory account migration `[S02]`.
  - **China PC Launch (October 2024):** Rolled out with partner **Tencent** (while winding down *Black Desert Mobile* China in early 2025) `[S09]`.
- **Strictly Separate Editions:** ***Black Desert Console*** (Xbox One Mar 2019, PS4 Aug 2019; upgraded natively to **PS5 & Xbox Series X|S on June 26, 2025**; no PC crossplay) `[S02][S10]` and ***Black Desert Mobile*** (globally Dec 2019; completely separate client/mechanics/economy) `[S02]`.
- **Pricing:** Low-barrier Buy-to-Play base (**$9.99** MSRP, frequently **$0.99** or **100% Free to Keep** — e.g., Feb 2020, Mar 2021, Apr 2022, Jul 2025, Dec 2025) feeding into the live-service **Pearl Shop** (~1,000 Pearls ≈ $10 USD) `[S07][S11]`.
- **Major Modern Expansions & Class Roster (2022–Late 2026):** *Abyss One: The Magnus* (late 2022 — first fast travel via Abyssal Wells & linked storages), *Land of the Morning Light* (Jun 14, 2023 — Joseon Korean folklore & Boss Blitz), Permanent Season Servers & *Ulukita* (2023–2024), **Ancient Anvil / Agris Essence pity system** (Apr 17, 2024 PC), May 2024 Node War rework, *Land of the Morning Light: Seoul* & **Sovereign Weapons** (Sep 2024), **Kharazad Accessories** (Oct 31, 2024 — non-destroying DEC [X]), ***Edania: The Demon Realm*** (Part 1 Aug 21, 2025; Part 2 Sep 11, 2025; ***Inner Edania*** **August 13, 2026** up to 420 AP / 505 DP & 3-player *Scales of Judgment*) `[S12][S13][S14][S15][S16][S17]`. Playable roster reached **32 gender-locked classes** by **July 30, 2026** (*Scholar*, *Dosa*, *Deadeye*, *Wukong*, *Seraph*, and ***Agent***) `[S18][S19]`.
- **Scope Boundary:** Focuses on the live PC *Black Desert Online* sandbox through late 2026, noting Console, Mobile, and *Crimson Desert* strictly for edition clarity and corporate revenue disaggregation.

---

## 2. Core mechanics and design absences (R02)

*Black Desert Online* pairs two surprisingly disparate pillars: **fighting-game-caliber open-world action combat** and one of the deepest **non-combat "Life Skills" economic & NPC worker-empire simulations** in any live MMO `[S11][S20][S22]`.

### Core Systems
1. **Hyper-Kinetic Directional Action Combat:**
   - Non-tab-target combat executed through fighting-game directional key combinations, manual aiming, active i-frame dodges, and animation cancels across **32 gender-locked classes** split into **Succession** (main-hand kit), **Awakening** (alternate weapon), or unified **Ascension** kits (*Archer, Shai, Scholar, Deadeye, Wukong, Seraph*) `[S11][S18][S19]`. Notably, July 30, 2026's **Agent** returned to Pearl Abyss's classic dual-kit split—launching with **Succession** (Revolvers / Hexround) and receiving a dedicated **Awakening** (*Reaper of Hexe* / Wraith Scythe) unveiled at December 2026's Calpheon Ball and launched on global PC servers December 17, 2026 `[S19]`.
2. **Eleven-Skill Non-Combat "Life Skills" Empire:**
   - **Gathering, Fishing, Hunting, Cooking** (including boxed **Imperial Delivery** turn-ins), **Alchemy, Processing, Training, Trading, Farming, Sailing, and Bartering**, scaled via **Manos** life gear and **Preonne Accessories** (Mastery up to 3,000) `[S11][S20][S21]`.
   - **Contribution Point (CP) Node Network & Road-Walking NPC Workers:** Refundable Family-wide **Contribution Points** rent farms, town storage, housing, **Manors** (e.g., Blue Maned Lion's Manor, Shimhyangje, Hyeonrokdang), and connected map production nodes `[S22]`. Players hire distinct **NPC Workers** fed with stamina food/beer—**Goblins** (fastest speed, low stamina), **Giants** (huge stamina for long AFK intervals, slow speed), and **Humans** (balanced + highest Luck for rare secondary drops) `[S22]`. Remarkably, hired workers **physically walk along the world's actual topographical road network** from town to node and back (not teleporting), gathering and crafting continuously while the player stays logged in `[S23]`.
   - **Horse Breeding & Maritime Bartering:** Wild horse taming (T1–T8) → **Tier 9 Dream Horses** (*Arduanatt, Dine, Doom*) → **Tier 10 Mythical Dream Horses** (flight/gliding); shipbuilding from sailboats to **Carracks** hunting sea monsters and bartering across ocean islands for **Crow Coins** (separate from Oquilla's Eye daily quest *Oquilla Coins*) `[S22]`.
   - **Officially Supported AFK / Semi-AFK Loop:** Players routinely minimize BDO to the system tray for overnight horse-loop training, fishing, processing, cooking, and worker cycles `[S11][S31]`.
3. **Price-Bounded Central Market & Enhancement RNG (with 2024–2025 Pity Reforms):**
   - All commerce flows through a global, algorithmically price-capped **Central Market** (35% base tax = 65% net payout; **Value Pack** ~$15/30d adds +30% bonus → **84.5% net**) `[S22][S24]`.
   - Historically infamous for punishing RNG failstacking, durability repair (**Artisan's Memory**), and exploding accessories, softened via **Cron Stones** (bought with Silver or melted from Pearl Shop outfits: 993 Crons per Premium Outfit / 801 per Classic Outfit) `[S24][S25]`.
   - **2024 Structural Overhaul:** **Ancient Anvil / Agris Essence** (April 17, 2024) added guaranteed deterministic enhancement pity caps that persist across downgrades, while **Sovereign Weapons** (Sept 2024) and **Kharazad Accessories** (Oct 31, 2024) eliminated permanent accessory shattering up to DEC (X) `[S14][S15]`.
4. **Structured & Open-World PvP:** Guild **Node Wars** (overhauled May 2024), **Siege/Conquest Wars**, **War of the Roses** (300v300 faction warfare), gear-equalized 3v3 **Arena of Solare**, **Guild Leagues**, and **Throne of Edana** (2025–2026) `[S16][S26]`. Late-2023 reforms made **Karma Family-wide** and **removed unilateral Guild Wars** to curb griefing, angering hardcore PvP veterans `[S11][S12][S26]`.

### Explicit Design Absences
- **Zero direct player-to-player trading** of silver or equipment (a ruthless structural wall against RMT/gold-sellers) `[S22]`.
- **No traditional holy-trinity instanced raid ladder:** Aside from niche co-op dungeons (*Atoraxxion*), solo/party *Black Shrine* Boss Blitz, and Inner Edania's 3-player *Scales of Judgment* (Aug 2026), core progression remains overwhelmingly solo open-world grinding and Life Skills `[S17][S26]`.
- **No fast travel for its first 6+ years** until late-2022's *Abyss One: The Magnus* added 5M-Silver **Abyssal Wells** and linked regional storages `[S12]`.
- **No official modding or user-authored server rules** `[S42]`.

---

## 3. Items, entities, and systemic composition (R03)

| System Layer | Representative Entities & Items | Systemic Coupling |
| --- | --- | --- |
| **Worker & Node Empire** | **Contribution Points (CP)**, connected Map Nodes, **Goblin / Human / Giant NPC Workers**, Beer/Stamina rations, Town Workshops & Storage `[S22][S23]` | Turns geographical distance, road topology, and player login uptime into passive industrial supply chains feeding Cooking, Alchemy, and Central Market volume. |
| **Life Mastery & Logistics** | **Manos** gear, **Preonne Accessories** (DEC X, up to 3,000 Mastery), T1–T10 **Mythical Dream Horses**, **Epheria Carracks**, **Blue Maned Lion's Manor** / **Shimhyangje** / **Hyeonrokdang** `[S21][S22]` | Creates multiple parallel endgame careers (breeder, sailor, chef, imperial trader) largely decoupled from combat AP/DP gear score. |
| **Enhancement & Monetization** | Failstacks, **Cron Stones**, **Ancient Anvil / Agris Essence**, **Sovereign Weapons**, **Kharazad Accessories**, **Value Pack** (~$15/mo), **Naphart Campsite** (~$49), **Artisan's Memory**, **Theiah's Orb** `[S14][S15][S24][S25]` | Entangles core upgrade velocity tightly with Pearl Shop convenience/costume melting—generating massive ARPU alongside perennial P2W criticism `[S11][S24]`. |
| **Town NPC & World Life** | **Amity conversation minigame**, Knowledge ecology, Day/Night cycle (stronger night mobs, merchant hours), **Black Spirit**, **Beauty Album** presets `[S26][S27]` | Gives settlements surface texture and collectible lore ecology, though Amity plays as a mechanical mini-puzzle rather than genuine conversation `[S26]`. |

---

## 4. Fictional economy, progression, time, and loss (R04)

- **Algorithmically Capped, Zero-P2P-Trade Economy:** By abolishing direct player-to-player trading and enforcing moving supply/demand price ceilings on the global **Central Market**, Pearl Abyss neutralized traditional MMO gold-farmer spam—at the cost of preventing friends from gifting gear or running free-market player shops `[S22]`.
- **The Value Pack Soft-Subscription & Convenience Friction:** A $0.99–$9.99 entry ticket conceals heavy ongoing friction: selling on the Central Market without a $15/30-day **Value Pack** forfeits nearly 20% of revenue (65% net vs 84.5% net), while serious grinders feel pushed toward a permanent ~$49 **Naphart Campsite**, looting pets, inventory weight, and Pearl outfit Cron melting `[S11][S24]`.
- **Real-Time Clock & AFK Electricity Burn:** Because NPC workers only harvest while the player stays logged in and passive fishing/horse training ticks in real time, BDO's economy famously rewards leaving PCs running 24/7 minimized to the system tray—an unusual, polarizing retention loop (`"electricity-bill simulator"`) that also inflates Steam concurrency `[S11][S23][S31]`.
- **Pity Reforms & Death-Penalty Stakes:** Introducing **Permanent Season Servers** (2023), **Ancient Anvil** enhancement pity (April 17, 2024), and non-shattering **Kharazad Accessories** (Oct 31, 2024) substantially reduced catastrophic rage-quit losses that historically plagued BDO `[S12][S14][S15]`. Outside enhancement, PvE combat deaths still risk **XP loss and shattered socketed magic crystals** (mitigated via Pearl Shop *Elion's Tears* or protection events), while negative-Karma PvP players face harsher death penalties including potential gear downgrade `[S11][S24]`.

---

## 5. Worked cross-system gameplay situations (R05)

*All six situations below are explicitly constructed from documented rules, reviews, and player testimony; they are not firsthand play logs.*

### Situation 1: Building a Physical Road-Linked NPC Worker & Cooking Empire
- **Intention:** Generate steady passive Silver via **Imperial Cooking Delivery** without grinding monster rotations `[S20][S22]`.
- **Conditions:** Player has earned 300+ refundable **Contribution Points** (CP) from quests and cooking byproducts, rents lodgings and a fenced garden near Heidel, and buys workers `[S22]`.
- **Actions:** Player links Heidel to surrounding potato/grain/chicken nodes via CP, assigns fast **Goblin** workers to nearby farms (high tick rate, short road walk) and high-stamina **Giants** to distant mines (long AFK endurance), and queues bulk Beer + meal cooking `[S22][S23]`.
- **Interaction:** Each hired NPC worker physically walks out of Heidel along the world roads to their assigned node and back depositing harvests into town storage while the player stays online—feeding the player's Imperial Cooking boxes `[S23]`.
- **Result:** A self-sustaining domestic supply chain turns spatial town planning and cooking mastery into consistent daily income `[S20][S22]`.
- **Next decision:** Reinvest CP profits into **Manos** / **Preonne** life accessories or link an ocean trading route to **Land of the Morning Light** `[S13][S21]`.
- **Limitation / counterexample:** Workers only harvest while the player's client remains logged in, pressuring players into 24/7 minimized system-tray AFK uptime and stalling output whenever Beer/stamina buffers lapse `[S11][S23]`.

### Situation 2: Ocean Bartering & Carrack Construction
- **Intention:** Pursue a purely maritime career far from land-based combat spots `[S20][S22]`.
- **Conditions:** Player starts with a modest sailboat, gradually upgrading through Epheria frigates by completing sea-monster hunts and island barters `[S22]`.
- **Actions:** Player plans multi-island barter chains converting basic land goods up through Tier 5 trade commodities for **Crow Coins** and direct Silver payouts `[S22]`.
- **Interaction:** Ship weight capacity, wind/current navigation, and daily barter refresh caps turn the ocean into a chill logistics strategy game alongside landside economies `[S22]`.
- **Result:** Player eventually launches an **Epheria Carrack**, enjoying one of the few dedicated sailing/trade progressions in modern MMOs `[S22]`.
- **Next decision:** Spend **Crow Coins** at Ravinia's shop on green-grade **Toro** Carrack gear and crafting materials for blue-grade **Chiro's** gear (crafted at Iliya Island's Ship Part Workshop alongside sea-monster drops), or sell maritime profits on the Central Market to buy PvE combat upgrades `[S22]`.
- **Limitation / counterexample:** Daily barter-refresh caps, slow ocean transit, and heavy Crow Coin plus sea-monster hunting prerequisites stretch Carrack progression across weeks of routine sailing `[S22]`.

### Situation 3: Post-2024 Kharazad Accessory & Ancient Anvil Upgrade Cycle
- **Intention:** Push character gear toward *Inner Edania*'s August 13, 2026 endgame thresholds (up to 420 AP / 505 DP) without risking total accessory annihilation `[S15][S17]`.
- **Conditions:** Under 2024+ reforms, player equips **Kharazad Accessories** (non-destroying) and benefits from **Ancient Anvil / Agris Essence** pity `[S14][S15]`.
- **Actions:** Player taps enhancements using Silver-funded **Cron Stones** (or Cron Stones melted from Pearl Shop outfits bought via Central Market orders) `[S24][S25]`.
- **Interaction:** Failed attempts no longer shatter the accessory; instead, every failure increments item-specific **Agris Essence** toward a guaranteed 100% anvil tap `[S14][S15]`.
- **Result:** Deterministic finish line replaces infinite negative-variance despair—though massive Cron Stone silver costs keep the grind steep `[S11][S14]`.
- **Next decision:** Test the upgraded build in 3-player *Scales of Judgment* or *Black Shrine* Boss Blitz `[S17][S26]`.
- **Limitation / counterexample:** Even with deterministic Ancient Anvil pity removing infinite bad-luck streaks, hitting high-level Agris caps consumes immense Silver and Cron Stone reserves—keeping outfit-melting P2W tension high `[S11][S14][S24]`.

### Situation 4: Native Character Craft & Beauty Album Virality
- **Intention:** Create a bespoke character silhouette for July 30, 2026's new **Agent** class (Succession Revolvers / December 2026 Awakening *Reaper of Hexe*) `[S19]`.
- **Conditions:** BDO's micro-sculpting Character Creator lets players deform facial bones, hair curls, and iris patterns under dynamic lighting and weather previews `[S11][S27]`.
- **Actions:** Player spends two hours sculpting a character and uploads the template to the in-game/web **Beauty Album** `[S27]`.
- **Interaction:** Thousands of players browse and one-click download top presets straight into their own character creator—providing massive organic social identity without opening engine files to third-party code mods `[S27][S42]`.
- **Result:** First-party preset sharing generates enduring community attachment while preserving strict anti-cheat integrity `[S27][S42]`.
- **Next decision:** Dye outfits and decorate a CP-and-Silver-rented **Blue Maned Lion's Manor** (or **Shimhyangje** / **Hyeonrokdang**, adorned with Flondor-themed outdoor furnishings) to host guild screenshots `[S22]`.
- **Limitation / counterexample:** All 32 playable classes remain strictly gender-locked, and Beauty Album sharing covers appearance presets only rather than gameplay or UI customization `[S18][S27][S42]`.

### Situation 5 (Failure / Counterexample): The $0.99 Entry → Convenience & AFK Friction Wall
- **Intention:** A budget-conscious player claims *Black Desert* during a "Free to Keep" / $0.99 Steam promo expecting a classic B2P sandbox `[S07][S11]`.
- **Conditions:** Player hits post-Season progression and starts listing high-value loot on the Central Market while noticing peers running 24/7 AFK loops `[S11][S24]`.
- **Actions:** Player tries selling 10B Silver in drops without an active Value Pack and loses **35% tax** (vs 15.5% effective tax with a $15/30d Value Pack), while juggling tight inventory weight, manual looting speed, and remote repair walks without a $49 **Naphart Campsite** `[S11][S24]`.
- **Interaction:** Friction feels purposefully engineered around Pearl Shop relief; meanwhile, leaving the PC running overnight for workers and fishing feels like a "second job" `[S11]`.
- **Result:** Drives the core 27% negative slice of Steam reviews despite widespread praise for combat and visuals `[S11][S31]`.
- **Next decision:** Either accept slower non-Value-Pack play (timing bulk market collections around occasional free loyalty Value Packs) or abandon the game `[S11][S24]`.

### Situation 6 (Limitation / Counterexample): Unilateral Guild-War Removal & XIGNCODE3 Backlash
- **Intention:** A veteran PvP guild declares war on a rival guild contesting a prime grind rotation, while Linux/Steam Deck players log in after a routine patch `[S07][S11][S12]`.
- **Conditions:** Late 2023–early 2024 patches made **Karma Family-wide**, removed **unilateral Guild War declarations**, restructured Node Wars (May 2024), and reverted anti-cheat from EAC back to kernel-level **XIGNCODE3** `[S07][S12][S31]`.
- **Actions:** Veteran PvPers lose spontaneous open-world guild conflict tools; meanwhile, PC/Steam Deck users experience XIGNCODE3 privacy anger, stutters, and broken Linux play `[S07][S11][S31]`.
- **Interaction:** Protecting casual solo grinders alienated hardcore sandbox PvP veterans, while invasive kernel anti-cheat triggered a sharp December 2023–January 2024 Steam review-bomb wave `[S11][S31]`.
- **Result:** Illustrates how aggressively modifying open-world conflict rules and anti-cheat mid-decade fractures veteran trust `[S11][S31]`.
- **Next decision:** PvPers migrate into structured *Arena of Solare* / *Guild Leagues* / *Throne of Edana* or leave for full-loot sandboxes like *Albion Online* `[S16][S26]`.

---

## 6. People, AI, social dynamics, and multiplayer topology (R06)

- **Regional Channel Clusters & Single-Player-Together Topology:** Players share regional mega-servers partitioned into switchable channels (including dedicated **Season**, **Elvia**, and **Arsha** PvP channels) `[S12][S26]`. Because zero direct P2P trade exists and grinding favors solo efficiency, BDO notoriously plays as a **"massively single-player online sandbox"** punctuated by guild bosses, *War of the Roses* (300v300), *Node/Siege Wars*, *Black Shrine* party raids, and Inner Edania 3-player zones `[S17][S22][S26]`.
- **Simulated World Texture vs. True NPC Autonomy:** Physical road-walking **Worker NPCs**, Day/Night merchant schedules, and the **Amity** conversation wheel make towns feel busier than static theme-park hubs—yet NPCs lack independent goals, gossip, or persistent social memory `[S23][S26][S27]`.

---

## 7. Art direction, audio, UI, and game feel (R07)

- **Visual Fidelity & Pop-In Trade-Off:** *Black Desert Remastered* (Aug 2018) remains among the most visually striking MMOs on the market—especially its landmark bone-sculpting Character Creator, PBR armor shaders, and Joseon architecture in *Land of the Morning Light* `[S08][S13][S27]`. Its perennial technical blemish is aggressive **LOD/texture and NPC pop-in** during fast mounted traversal `[S26]`.
- **Audio Craft:** Directed and primarily composed by **Hwiman Ryu (Hwi-man Ryu)**, with a 2018 orchestral re-recording and distinct cultural palettes (Calpheon brass, Valencia Middle-Eastern fusion, Kamasylvia harp/woodwinds, Joseon folk instruments in *Land of the Morning Light*) `[S08][S28]`.
- **UI Overload vs. Combat Kinesthetics:** Combat impact, hitstop, particle flair, and animation fluidity earn near-universal acclaim, whereas critics (*GameSpot*, *PC Gamer*) and newcomers persistently fault dense menus, notification banners, and dozens of overlapping currencies/systems `[S11][S35][S40]`.

---

## 8. Lore, worldbuilding, and narrative structure (R08)

*(Contains plot spoilers for core Black Spirit lore, Illezra, Land of the Morning Light, and Edania [2025–2026].)*

- **Foundational Premise:** Ancient meteoric **Black Stones** crashed in the desert between **Calpheon** and **Valencia**, catalyzing both magical industrialization and creeping corruption `[S28]`. Every player character is bound to an enigmatic, evolving **Black Spirit** acting as guide, enhancement catalyst, and suspect parasite `[S28]`.
- **Overarching Conflicts & Regions:** Dark-magic antagonist **Illezra** (*Three Days of Darkness* in Mediah) threads across geopolitical and mythic realms: industrialized **Calpheon** (Church of Elion) vs. desert **Valencia** (worship of Aal), sylph/elven **Kamasylvia** (Ganelle/Vedir and the sacred Kamasylve tree), gothic **O'dyllita** (exiled Ahib), Joseon-folklore **Land of the Morning Light** & **Seoul**, **Ulukita**, and the ancient demonic realm **Edania** (2025–2026, tied to first king Edana and divine-demonic entities Agris, Markthanan, Elion, and Aal) `[S13][S16][S17][S28]`.
- **Lore Delivery Contrast (Knowledge Ecology vs. *"R-Spam"*):** Base *Black Desert* embeds rich worldbuilding inside its **Knowledge** encyclopedia (discovering ecology, topography, and NPC biographies raises maximum Energy) and permanent-stat **Adventure Journals**, yet notoriously suffered from dry text-heavy main quests that players rapidly mash `R` to skip `[S26][S28]`. By contrast, 2023–2024's ***Land of the Morning Light*** & ***Seoul*** deliberately broke that mold with non-linear, voice-acted, illustrated **Korean folktale anthology chapters** (earning ~80/100 critical praise vs. 73/100 at launch) `[S13][S33]`.

---

## 9. Production history, team, technology, and pivots (R09)

- **Self-Built Engine & Publisher Independence:** Founded in **September 2010** by **Kim Dae-il**, Pearl Abyss built the custom **Black Desert Engine**, launched in Korea (2014–2015) and the West via Daum/Kakao Games (2016), went public on KOSDAQ (`263750.KQ`), acquired *EVE Online* developer **CCP Games** in 2018 (later divesting CCP in a **May 6, 2026 ~$120M management buyout**, rebranding as **Fenris Creations**), and reclaimed **direct global self-publishing** across Korea (2019) and NA/EU (Feb 2021) `[S02][S03][S04][S06]`.
- **Strategic Evolution (2022–2026):** Rather than letting BDO ossify into a hardcore RNG PvP niche, Pearl Abyss steadily pivoted toward **solo accessibility, QoL, and pity ceilings** (*Magnus* fast travel, Permanent Seasons, *Land of the Morning Light* narrative bosses, Ancient Anvil pity, non-shattering Kharazad gear, Family Karma, native PS5/Xbox Series X|S upgrade in June 2025) while deploying BDO's steady ~257–260B KRW/yr cash flows to absorb three consecutive corporate operating-loss years (FY23–FY25) funding ***Crimson Desert***—which finally launched **March 19–20, 2026** to 5M+ month-one copies and vaulted Pearl Abyss back to massive profitability `[S04][S10][S12][S14][S15][S30]`.

---

## 10. Marketing, distribution, and virality (R10)

- **The Viral Standalone Character Creator Playbook (Jan 2016):** Releasing a free ~6 GB Character Creator weeks before Western launch generated explosive press and social media sharing (later echoed by *inZOI* and *Dune: Awakening*) `[S27]`.
- **Ultra-Low-Barrier Acquisition Funnel:** Pricing the base game at $9.99 and repeatedly slashing it to **$0.99 or 100% Free to Keep** on Steam (2020, 2021, 2022, Jul/Dec 2025) continuously feeds new cohorts into the Pearl Shop ecosystem `[S07][S11]`.
- **Heidel Ball & Calpheon Ball Livestreams:** Biannual festival broadcasts unveil new classes (*Agent* Succession & Dec 2026 *Reaper of Hexe* Awakening, *Seraph*, *Wukong*), major zones (*Edania*), and generous free giveaways (J's Hammers, Dream Horses, Cron Stones), reliably sparking seasonal Steam concurrency surges (`~27k–29.4k` in 2025–2026) `[S19][S31]`.

---

## 11. Commercial outcomes and economic analysis (R11 — Oct 13 Amendment)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *Black Desert* IP (**PC *Black Desert Online*** [standalone + Steam `582660`], ***Black Desert Console***, and ***Black Desert Mobile***), audited inside Pearl Abyss Corp. (`263750.KQ`). Corporate consolidated totals from Q1 2026 onward additionally include ***Crimson Desert*** (launched Mar 19–20, 2026) and exclude *EVE Online* post-May 2026 CCP MBO. `[S02][S04][S29][S30]` |
| **Measurement period** | Cumulative IP milestone through **February 28, 2024** (8th PC anniversary) plus audited KOSDAQ annual/quarterly filings from **FY2023 through Q3 FY2026** (through December 25, 2026). `[S03][S04][S29][S30]` |
| **Metric and currency** | Official cumulative registered accounts & lifetime IP gross/net revenue (EUR/USD/KRW); audited Pearl Abyss consolidated revenue & operating income (KRW); IP-level quarterly revenue & geographic/platform mix (KRW & %); Steam CCU (`582660`, partial PC slice). `[S03][S04][S29][S30][S31]` |
| **Reported results** | **55M+ registered players** & **€2B+ / ~$2.2B USD (3T+ KRW)** cumulative *Black Desert* IP revenue (Feb 28, 2024 official milestone across PC, Console, Mobile) `[S29]`; **Pearl Abyss consolidated:** FY23 `333.48B KRW` (-16.4B op loss), FY24 `342.39B KRW` (-12.1B op loss), FY25 `365.57B KRW` (-14.8B op loss, driven by *Crimson Desert* R&D) `[S03][S04]`; ***Black Desert* IP annual/quarterly disclosures:** FY24 `~257B KRW`, FY25 `~260.4B KRW`, 2026 steady state `~55B–61.6B KRW/quarter` `[S30]`; **Geographic mix (strictly disaggregated):** Pre-*Crimson Desert* **FY2024–FY2025 *Black Desert* + *EVE* proxy was ~81.5%–82% overseas** (FY24: 82%; Q3 2025: ~81.5%)—whereas **Q1–Q2 2026 Pearl Abyss consolidated overseas share spiked above 90% (`94%` in Q1 [NA/EU `81%` of total] and `91%` in Q2 [NA/EU `75%` of overseas ≈ 68% of total], normalizing to `86%` in Q3 [NA/EU `68%` of total / Asia `18%` / South Korea `14%`])** due to *Crimson Desert*'s Western launch surge `[S04][S30]`; **Platform mix (strictly disaggregated):** Pre-*Crimson Desert* **FY2024 / Q4 2024 *Black Desert* + *EVE* proxy was ~76% PC / ~20% Mobile / ~4% Console** `[S30]`—whereas **Q1–Q2 2026 Pearl Abyss consolidated mix (`59–61% PC / 34–38% Console / 3–5% Mobile`, shifting to `74% PC / 19% Console / 7% Mobile` in Q3 2026) was heavily skewed by *Crimson Desert*'s March 19–20, 2026 console launch** and does NOT represent standalone *Black Desert* console share `[S04][S30]`; **Steam CCU (`582660`):** `60,395` all-time peak (May 27, 2019); steady `24.4k–29.4k` monthly peaks across 2023–2026 (Aug 2026: `29,421`, partially lifted by official AFK loops) `[S31]`. |
| **Estimated revenue** | **Annualized *Black Desert* IP run-rate (FY2024–FY2026):** **~$165M (low) / ~$180M (base) / ~$200M (high) USD/year** (derived directly from `~220B–260.4B KRW` IP annual pace at ~1,300–1,450 KRW/USD). **Cumulative *Black Desert* IP lifetime revenue through late 2026:** **~$2.5B (low) / ~$2.65B (base) / ~$2.8B+ (high) USD** across PC, Console, and Mobile combined. **Standalone PC-only cumulative revenue:** **Not separately audited** (though ~76% pre-*Crimson Desert* PC share confirms PC is the dominant multi-billion-dollar anchor). `[S29][S30]` |
| **Method and assumptions** | Sums Pearl Abyss's official Feb 28, 2024 `€2B+ (~$2.2B)` milestone with audited FY24 (`~257B KRW`), FY25 (`~260.4B KRW`), and 2026 (`~55B–61.6B KRW/qtr`) *Black Desert* IP sales while stripping out *Crimson Desert*'s March 2026 consolidated surge and FX swings. Explicitly avoids confusing consolidated 2026 console share (~34–38% in Q1–Q2 2026) with *Black Desert* alone `[S04][S29][S30]`. |
| **Confidence and uncertainty** | **Very high confidence** on corporate audited totals, the €2B+ milestone, and ~257–260B KRW annual IP durability; **moderate precision** on exact PC-only vs. Mobile/Console lifetime split after 2024. |
| **Costs and sustainability** | Sustained an independent public developer with custom engine R&D across 12 years; *Black Desert*'s steady `~260B KRW/year` cash engine directly subsidized three years of *Crimson Desert* operating losses (FY23–FY25) until *Crimson Desert*'s 5M-copy launch returned Pearl Abyss to strong profit in 2026 `[S03][S04][S30]`. |
| **Judgment** | **Generational commercial powerhouse for Pearl Abyss—achieved with a real player-trust ceiling.** Few independent live-service MMOs ever cross `$2.5B+` lifetime IP revenue or sustain `~$165M–$200M/year` in Year 12; yet that extraordinary ARPU depends heavily on convenience/tax friction that caps Steam sentiment at ~72–73% Mostly Positive `[S11][S24][S29][S31]`. |

### Economic explanation

*Black Desert Online* is a **commercial juggernaut** ($2.2B+ lifetime IP revenue by early 2024; ~$165M–$200M/year steady decade-old run-rate across PC, Console, and Mobile, anchored ~76% on PC) that financed Pearl Abyss's independence, custom next-gen BlackSpace Engine, and *Crimson Desert*'s 5M-copy breakout `[S04][S29][S30]`. Its financial lesson is double-edged: **high-ARPU convenience monetization** (Value Pack tax gap, $49 tent, Artisan's Memory, outfit Cron melting) plus **ultra-cheap $0.99/free acquisition promos** yield extraordinary per-user cash flow—far exceeding *Guild Wars 2*'s gentler cosmetic revenue—yet permanently lock BDO into a "Mostly Positive" (~72–73%) Steam ceiling and chronic pay-to-win distrust `[S11][S24][S31]`.

---

## 12. Reception, player testimony, and enjoyment vs. abandonment (R12)

### Named Written Editorial Reviews & Retrospectives
*Aggregate scores: **Metacritic 73/100** (2016 PC launch); **~80/100** (*Land of the Morning Light*, June 2023) `[S32][S33]`.*

1. **IGN — Leif Johnson (March 16, 2016 — 7/10, *"Good"*):** Praised gorgeous sandbox world and fluid combat while criticizing grind-heavy progression and thin traditional endgame `[S34]`.
2. **GameSpot — Kevin VanOrd (April 1, 2016 — 7/10, *"Good"*):** Celebrated stunning visuals, action combat, and absorbing non-combat virtual-life loops (trading, fishing, crafting), faulting rough localization, obfuscated systems, and messy UI `[S35]`.
3. **Rock Paper Shotgun — Steven Messner (March 11, 2016 — Unscored, *"Wot I Think"*):** Highlighted how boldly BDO breaks theme-park MMORPG habits and forces players to engage with physical world routines `[S36]`.
4. **MMORPG.com — William (Bill) Murphy (April 7, 2016 — 8.6/10):** Praised BDO's engine, character creator, sandbox depth, and combat as among the freshest in years *(provenance note: Murphy later joined publisher Kakao Games)* `[S37]`.
5. **DualShockers — Giuseppe Nelva (April 11, 2016 — 9/10) & Eurogamer — Robert Purchese (February 25, 2016, unscored):** Praised revolutionary action combat and industry-leading character customization while questioning endgame longevity `[S38][S39]`.
6. **PC Gamer — Austin Wood (May 25, 2017 — Unscored, *"isn't a great MMO, but it is a great sandbox RPG"*):** Argued BDO excels as a deep, self-directed sandbox RPG despite lacking compelling narrative or classic group dungeons `[S40]`.
7. **MassivelyOP — Carlo Lacsina (April 28, 2023 & July 30, 2025 *Desert Oasis* columns):** Documented how years of cumulative QoL, Permanent Seasons, and enhancement pity transformed BDO into a far more approachable live sandbox `[S41]`.

### Steam Player Testimony (`App ID 582660`)
- **Standing:** **Mostly Positive (~72%–73% positive)** across **~70,000–95,000+ total reviews** `[S11][S31]`.
- **Why Players Stay:** Unmatched fighting-game combat feel, gorgeous engine, endless Life Skills & Worker Empire depth, landmark Character Creator, and frequent giveaway events `[S11]`.
- **Why Players Quit:** Pay-for-convenience/P2W Pearl Shop friction (Value Pack tax gap, $49 tent, outfit Cron melting); steep Cron Stone silver grind despite Ancient Anvil pity; 24/7 AFK PC-runtime culture; veteran PvP anger over Family Karma / unilateral Guild War removal; and December 2023–January 2024 **XIGNCODE3** anti-cheat backlash `[S07][S11][S24][S31]`.

### Why play is enjoyable, compelling, repetitive, or abandoned
- **Voluntary mastery vs. obligation loops:** Genuine moment-to-moment pleasure comes from tactile fighting-game combat flow, visual craftsmanship, and designing self-sustaining non-combat careers (road-walking CP worker empires, Imperial Cooking, Dream Horse breeding, and Epheria Carrack sailing) where goal → physical route/combo execution → visible mastery growth feels rewarding on its own terms `[S20][S22][S23][S35]`.
- **Compulsion, sunk-cost, and abandonment triggers:** Long-term retention frequently blurs enjoyment into obligation—leaving PCs minimized 24/7 so workers and fishing tick continuously, feeling taxed into maintaining a $15/month **Value Pack** (65% vs. 84.5% market payout), and grinding tens of billions of Silver in repetitive solo mob rotations to feed **Cron Stone** and **Ancient Anvil** taps—driving cyclical burnout even after 2024's pity reforms softened catastrophic gear-shattering quits `[S11][S14][S24][S31]`.

---

## 13. Modding and user-generated content screening (R15)

- **Screening Verdict:** **`no` (Windows PC via standalone launcher & Steam, plus Console & Mobile; assessed December 25, 2026)** — No official or permitted modding ecosystem exists on any platform `[S42]`.
- **Enforcement vs. Native UGC:** Kernel-level anti-cheat (**XIGNCODE3**, reverted from EAC in late 2023/early 2024) and Pearl Abyss's EULA strictly ban client modifications, memory hooks, and third-party overlays on pain of permanent ban `[S07][S42]`. The first-party **Beauty Album** (character preset sharing) stands out as an effective bounded native UGC platform rather than modding `[S27]`.

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *Black Desert Online* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Physically road-walking NPC workers & spatial production nodes** | Make NPC haulers, crafters, and gatherers physically traverse real terrain and roads so settlement supply lines are observable, interruptible, and alive | Never tie worker progression to leaving a real computer running 24/7 AFK in a system tray | [Navigation](../../../../docs/worlds/base/navigation.md) · [Cooperation](../../../../docs/features/goals-and-intentions/cooperation.md) · [First-playable people](../../../../docs/worlds/base/first-playable-people.md) · [Continuing communities (proposed DG17)](../../../../docs/worlds/base/continuing-communities.md) |
| **Deep non-combat "Life Skill" career plurality** (cooking, breeding, sailing, trade) | Ensure peaceful domestic, culinary, crafting, and trade roles possess real systemic depth and dignity equal to combat | Do not bury peaceful careers beneath 30 overlapping UI currencies or opaque RNG enhancement tables | [Gameplay priorities](../../../../docs/repertoires/gameplay-priorities.md) · [First-playable survival](../../../../docs/worlds/base/first-playable-survival.md) · [Food preparation](../../../../docs/food-preparation.md) · [River fishing](../../../../docs/worlds/base/river-fishing.md) |
| **First-party preset sharing (*Beauty Album*) & pre-launch Character Creator** | Let players share character/world aesthetics cleanly inside safe schema bounds without needing raw code mods | Avoid locking all gameplay customization behind gender-locked archetypes | [People appearance](../../../../docs/worlds/base/people-appearance.md) |
| **Convenience-tax monetization & kernel anti-cheat backlash** | Reject artificial friction designed to sell relief (like punitive market taxes or $49 camps); keep ownership and trust clean | Never import pay-for-convenience Value Packs, outfit-melting RNG gambling, or zero-P2P-trade restrictions that prevent friends from sharing tools | [Customer and supporter offers (proposed)](../../../../docs/projects/customer-and-supporter-offers-feature-spec.md) · [Social (barter/gifts)](../../../../docs/worlds/base/social.md#offering-and-accepting-possessions) · [Shared equipment and institutions (proposed DG32)](../../../../docs/worlds/base/shared-equipment-and-institutions.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (Pearl Abyss KOSDAQ `263750.KQ`, Black Desert Engine, 2014–2026 PC/Console/Mobile split, June 26, 2025 PS5/Xbox native upgrade, *Inner Edania* Aug 13, 2026, 32 classes through *Agent* Jul 30, 2026) |
| **R02** | §2 (action combat, Succession/Awakening incl. *Agent* *Reaper of Hexe* vs. Ascension, 11 Life Skills, CP node network, physical road-walking Goblin/Human/Giant workers, horses/sailing, AFK loop, Central Market, Ancient Anvil/Kharazad, absences) |
| **R03** | §3 (worker/node empire, Manos/Preonne/Carracks, Cron Stones/Pearl Shop anchors, Amity/Knowledge/Beauty Album) |
| **R04** | §4 (zero-P2P-trade capped Central Market, 35% base tax [65% net] vs 15.5% effective tax [84.5% net] with Value Pack, AFK electricity burn, 2024 pity reforms) |
| **R05** | §5 (6 constructed situations including road-walking worker empire, Carrack bartering, Kharazad/Ancient Anvil, Beauty Album, $0.99→convenience friction wall, and PvP/XIGNCODE3 backlash) |
| **R06** | §6 (channel clusters, "massively single-player" loop vs 300v300 War of the Roses, simulated workers vs shallow Amity) |
| **R07** | §7 (*Remastered* PBR/HDR visuals vs LOD pop-in, Hwiman Ryu regional scores, combat feel vs UI overload) |
| **R08** | §8 (spoiler warning; Black Stones, Black Spirit, Illezra, regions, Knowledge/Adventure Journals vs. `"R-spam"`, *Land of the Morning Light* folktale anthology) |
| **R09** | §9 (Kim Dae-il 2010 founding, self-publishing takeover, CCP acquisition & May 2026 ~$120M MBO divestment, BDO funding *Crimson Desert*) |
| **R10** | §10 (Jan 2016 standalone Character Creator virality, $0.99/Free-to-Keep funnel, Heidel/Calpheon Ball spikes) |
| **R11** | §11 (full 9-field October 13 commercial table + economic explanation: audited KOSDAQ FY23–Q3 FY26, €2B+ / 55M+ milestone, strict disaggregation of *Crimson Desert*'s Q1–Q2 2026 console mix vs. BDO's ~76% PC proxy) |
| **R12** | §12 (8 named written reviews/retrospectives across 2016–2025 + ~70k–95k Steam sentiment drivers) |
| **R13** | §14 (Open Legend transfer table mapped to existing owner docs) |
| **R14** | §15 (coverage map, reading routes, clean 1-to-1 annotated source register `[S01]`–`[S42]`, retrieval boundary) |
| **R15** | §13 (explicit `no` modding verdict with platform/date gate, XIGNCODE3/EULA ban vs first-party Beauty Album UGC) |

### Reading routes
- **Fast route (5 minutes):** §1 (12-year arc & 2026 state), §2 (Life Skills & road-walking workers), §5 (situations 1, 5, and 6), §11 (€2B+ monetization vs trust), and §14 (Open Legend lessons).
- **Non-combat sandbox deep dive:** §§2–4 and §5 (CP node graphs, physical worker transport, cooking/sailing/breeding).

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary: External facts gathered via grounded web search summaries on December 25, 2026 without live client execution or direct out-of-sandbox page scraping. Verified outlets, KOSDAQ filings, authors, dates, App IDs, and domains are cited without fabricating URL slugs.*

- **[S01]** `steamdb.info` & `playblackdesert.com`: App ID `582660`, May 24, 2017 Steam launch, proprietary Black Desert Engine.
- **[S02]** Wikipedia (`wikipedia.org`) & `playblackdesert.com`: KR Dec 17, 2014 Open Beta / Jul 2015 launch, NA/EU Mar 3, 2016 (Daum/Kakao), Feb 24–25, 2021 Pearl Abyss NA/EU self-publishing takeover, Console & Mobile edition separation.
- **[S03]** `companiesmarketcap.com` & `stockanalysis.com`: Pearl Abyss Corp. (founded Sept 2010 by Kim Dae-il, KOSDAQ `263750.KQ`), audited FY23–FY25 consolidated revenue & operating losses.
- **[S04]** `pearlabyss.com`, `chosun.com`, `thelec.net`, & `invenglobal.com`: *Crimson Desert* Mar 19–20, 2026 launch (5M+ month-one copies, Q1–Q3 2026 profitability & console-skewed consolidated mix), and **May 6, 2026 ~$120M CCP Games management buyout (MBO)** divestment (rebranding as **Fenris Creations**).
- **[S05]** `pearlabyss.com`: BlackSpace Engine distinction (*Crimson Desert*) vs. Black Desert Engine.
- **[S06]** `playblackdesert.com`: 2019 Korea self-publishing transition.
- **[S07]** Steam Store (`steampowered.com`) & Steam Community: $9.99 MSRP / $0.99 / Free-to-Keep promos, separate Steam account silo, and Dec 2023–Jan 2024 XIGNCODE3 revert backlash.
- **[S08]** `playblackdesert.com` & `ign.com`: *Black Desert Remastered* (August 23, 2018) PBR/HDR graphics & orchestral audio overhaul.
- **[S09]** `invenglobal.com`: China PC launch with Tencent (October 2024) & early-2025 *Black Desert Mobile* China wind-down.
- **[S10]** `gamespress.com`: *Black Desert Console* native PS5 & Xbox Series X|S upgrade (June 26, 2025).
- **[S11]** Steam Store (`steampowered.com`) & `garmoth.com`: ~72–73% Mostly Positive standing, Pearl Shop convenience friction, AFK system-tray culture, and action combat praise.
- **[S12]** `playblackdesert.com` & `blackdesertfoundry.com`: *Abyss One: The Magnus* (late 2022 Abyssal Wells & linked storages), Permanent Season Servers, Family-wide Karma, removal of unilateral Guild Wars, and May 2024 Node War rework.
- **[S13]** `playblackdesert.com` & `gamespress.com`: *Land of the Morning Light* (June 14, 2023) & *Seoul* (September 2024) Joseon Korean folktale anthology chapters and Boss Blitz.
- **[S14]** `playblackdesert.com`: **Ancient Anvil / Agris Essence** deterministic enhancement pity (April 17, 2024 PC) & **Sovereign Weapons** (September 2024).
- **[S15]** `playblackdesert.com`: **Kharazad Accessories** (October 31, 2024 — non-destroying DEC [X]).
- **[S16]** `playblackdesert.com` & `massivelyop.com`: ***Edania: The Demon Realm*** (Part 1 Aug 21, 2025; Part 2 Sep 11, 2025; *Throne of Edana*).
- **[S17]** `playblackdesert.com` & `blackdesertfoundry.com`: ***Inner Edania*** (**August 13, 2026**, up to 420 AP / 505 DP & 3-player *Scales of Judgment*).
- **[S18]** `blackdesertfoundry.com`: 32 gender-locked classes (*Scholar*, *Dosa*, *Deadeye*, *Wukong*, *Seraph*) and Ascension kit roster.
- **[S19]** `playblackdesert.com` & Calpheon Ball coverage (`invenglobal.com`): ***Agent*** class (**July 30, 2026** Succession with Revolvers/Hexround; Awakening ***Reaper of Hexe*** / Wraith Scythe unveiled at December 2026 Calpheon Ball and launched on global PC servers **December 17, 2026**).
- **[S20]** `blackdesertfoundry.com` & `garmoth.com`: 11 Life Skills overview and Imperial Cooking Delivery loops.
- **[S21]** `garmoth.com` & `bdocodex.com`: **Manos** life gear & **Preonne Accessories** (DEC X, up to 3,000 Life Mastery).
- **[S22]** `blackdesertfoundry.com` & `bdocodex.com`: Refundable Contribution Points (CP), Blue Maned Lion's Manor / Shimhyangje / Hyeonrokdang (plus Flondor-themed outdoor furnishings), Goblin/Human/Giant workers, T9/T10 Mythical Dream Horses, Epheria Carracks & Crow Coins (separate from Oquilla's Eye daily quest *Oquilla Coins*), zero direct P2P trade, Central Market caps.
- **[S23]** `blackdesertfoundry.com` & community mechanics documentation: Physical road-walking NPC workers traversing real map topography only while player stays online.
- **[S24]** `garmoth.com` & `playblackdesert.com`: Central Market 35% base tax vs. 84.5% net with ~$15/30d Value Pack, ~$49 Naphart Campsite, Artisan's Memory, Theiah's Orb.
- **[S25]** `garmoth.com`: Cron Stone outfit melting rates (993 Crons per Premium Outfit / 801 per Classic Outfit).
- **[S26]** `playblackdesert.com` & `blackdesertfoundry.com`: *War of the Roses* (300v300), *Arena of Solare*, *Guild Leagues*, *Atoraxxion*, Amity conversation minigame, Knowledge ecology, Adventure Journals, and LOD/texture pop-in notes.
- **[S27]** *Forbes* (`forbes.com`) & `playblackdesert.com`: Viral January 2016 standalone Character Creator and first-party **Beauty Album** preset sharing.
- **[S28]** `lightintheattic.net` & `playblackdesert.com`: Audio director/composer **Hwiman Ryu** regional scores; core lore (Black Stones, Black Spirit, Illezra, Calpheon/Valencia/Kamasylvia/O'dyllita/Edania).
- **[S29]** `gamespress.com` & `gamedeveloper.com` (February 28, 2024): Official 8th PC anniversary milestone — **55M+ registered players** and **€2B+ (~$2.2B USD / 3T+ KRW)** cumulative *Black Desert* IP revenue.
- **[S30]** Pearl Abyss quarterly earnings IR (`pearlabyss.com`, `thelec.net`, `invenglobal.com`): *Black Desert* IP revenue (`~257B KRW` FY24, `~260.4B KRW` FY25, `~55B–61.6B KRW/qtr` 2026), pre-*Crimson Desert* ~81.5%–82% overseas mix (vs. 91%–94% Q1–Q2 / 86% Q3 2026 *Crimson Desert*-skewed consolidated overseas share), and pre-*Crimson Desert* FY24/Q4 24 proxy platform mix (~76% PC / ~20% Mobile / ~4% Console) vs. *Crimson Desert*-skewed 2026 consolidated mix.
- **[S31]** `steamdb.info` & `steamcharts.com`: All-time Steam peak `60,395` (May 27, 2019), 2023–2026 steady `24.4k–29.4k` monthly peaks (Aug 2026: `29,421`), ~70k–95k+ reviews, AFK concurrency effect.
- **[S32]** Metacritic (`metacritic.com`): 2016 PC launch aggregate `73/100`.
- **[S33]** Metacritic (`metacritic.com`): *Land of the Morning Light* (June 2023) aggregate `~80/100`.
- **[S34]** *IGN* — Leif Johnson (March 16, 2016, 7/10, *"Good"*, `ign.com`).
- **[S35]** *GameSpot* — Kevin VanOrd (April 1, 2016, 7/10, *"Good"*, `gamespot.com`).
- **[S36]** *Rock Paper Shotgun* — Steven Messner (March 11, 2016, unscored *"Wot I Think"*, `rockpapershotgun.com`).
- **[S37]** *MMORPG.com* — William (Bill) Murphy (April 7, 2016, 8.6/10, `mmorpg.com`, noting subsequent employment at Kakao Games).
- **[S38]** *DualShockers* — Giuseppe Nelva (April 11, 2016, 9/10, `dualshockers.com`).
- **[S39]** *Eurogamer* — Robert Purchese (February 25, 2016, unscored, `eurogamer.net`).
- **[S40]** *PC Gamer* — Austin Wood (May 25, 2017, unscored *"isn't a great MMO, but it is a great sandbox RPG"*, `pcgamer.com`).
- **[S41]** *MassivelyOP* — Carlo Lacsina (April 28, 2023 & July 30, 2025 *Desert Oasis* columns, `massivelyop.com`).
- **[S42]** Pearl Abyss EULA (`playblackdesert.com`): Strict prohibition on client modding, memory hooks, and third-party overlays enforced by XIGNCODE3.
