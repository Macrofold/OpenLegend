# Eco — full-game research dossier (G161)

**Scope:** Strange Loop Games' persistent multiplayer civilization, constitutional-law, player-economy, and simulated-ecology sandbox (*Eco*, Steam App `382310`, Windows primary client plus as-is macOS/Linux builds and Windows/Linux dedicated servers), covering Kickstarter/pre-Steam alpha (2015–Jan 2018), Steam Early Access launch (February 6, 2018, v0.7), through **Update 10** (Dec 2023 settlements/boats/Culture), **Update 11** (Aug 2024 offline play & Eco Marketplace), **Update 12** (Oct 2025 free placement & wildlife AI), **Update 13** (Apr 2026 Star Currency overhaul), and **Update 14 / 14.3** (Aug–Dec 8, 2026 Garbage/Recycling, 4-layer Pollution, and Structural Integrity). Still in Early Access as of December 2026. **Research date:** December 25, 2026. **Current pass:** Full R01–R15 + [October 13 economics, enjoyment, lore and creation amendment](../research-economics-engagement-and-creation.md); tracked in the [December 25 scoped ledger](../research-progress-openlegend-adjacent-2026-12-25.md). No firsthand gameplay, server-code audit, or private financial disclosure is claimed.

*Eco* is the most uncompromising live-game laboratory ever built for **zero-combat human economic interdependence, programmable laws, player-minted currencies, and systemic environmental consequences**. With zero monsters, zero PvP violence, and zero NPC villagers, a group of 10–30+ players must climb from stone axes to laser arrays within 30 real-world days to destroy an incoming meteor—without triggering deforestation, tailings contamination, acid rain, species extinction, or sea-level rise along the way. For Open Legend, *Eco* delivers two razor-sharp lessons: first, **steep specialization, nutrition/housing-driven progression, contracts, and machine-enforced laws create unforgettable emergent politics** (even captivating *DayZ* veterans Dean Hall and Brian Hicks for years); second, **relying 100% on live human schedules without independent NPCs exposes servers to brutal Week-1 abandonment, FOMO burnout, monopolies, and legislative deadlock**—precisely the gap Open Legend's autonomous NPCs and sustainable hosted worlds aim to solve.

This is desk research and design analysis, not a hands-on playtest or accepted Open Legend contract. Worked situations in §5 are explicitly constructed from documented rules.

---

## 1. Identity, version boundaries, and player promise (R01)

- **Developer & publisher:** **Strange Loop Games** (independent, Seattle-founded, remote-first studio led by founder/CEO **John Krajewski**, prior credits *Vessel* [2012] and *Sim Cell*; ~30+ team members). Built with a **Unity client**, **C# / .NET server** (Roslyn runtime mod compilation), and **Audiokinetic Wwise** audio (added in Update 9.0). [S08][S09][S15][S27]
- **Release chronology & platform scope:**
  - **Pre-Steam Alpha (late 2015 – Jan 2018):** Backer/web alpha through Alpha 6.4 (`play.eco`). [S07]
  - **Steam Early Access Launch (`App ID 382310`, $29.99 USD):** **February 6, 2018** (Version 0.7). Windows is the primary officially supported retail client; macOS/Linux builds are historically as-is/unsupported branches (Linux/Steam Deck users commonly run Proton); dedicated servers run Windows/Linux. [S01][S07]
  - **Major EA milestones (2019–2026):**
    - *v0.8 Biomes* (Feb 6, 2019) & *v0.9* (Sept 9, 2020: Constitutions, Work Parties, in-game **Ecopedia**, UI/UX redesign, Wwise audio). [S02][S15]
    - ***Update 10* (Dec 12, 2023):** Bottom-up hierarchical **Settlements** (Homesteads → Towns → Countries → Federations + annexation), **six watercraft types**, coastal building, underground ore veins, **Culture**, overhauled avatars (mic lip-sync / webcam facial tracking), and Twitch election plugin. *(Note: **"White Tiger"** is NOT the name of Update 10; it is Strange Loop Games' hardest official rotational playtest server alongside Coast Redwood, Sea Otter, and Giant Panda.)* [S02][S03][S13][S26]
    - ***Update 11* (Aug 15, 2024) & `11.1` (Oct 24, 2024):** Adobe blocks, vehicle/object painting, **Outdoor Rooms**, structure maintenance/repair bounties, **true Offline Play**, powered carts, explosives, and the controversial **Eco Marketplace / Eco Credits** cosmetic monetization system. [S02][S11][S23]
    - ***Update 12* (Oct 8, 2025 + late-2025 hotfixes):** **Free Object Placement** off the grid, reworked wildlife AI (predator/prey flee logic, indoor spawn fixes, calorie knockback), logging rebalance, extended shelf life. [S02]
    - ***Update 13* (Apr 8, 2026):** **Star Currency Progression Overhaul** (tiered 1–5+ Star specialty costs + upgradable stacking Talents), heavy logging machinery (**Scorpion** & **Tractor Tree Cutter**), and Store Tags. [S04]
    - ***Update 14* (Aug 6, 2026) → `14.2` (Oct 2026) → `14.3` Structural Integrity, Settlement & Culture Rework (Dec 8, 2026):** Physical **Garbage & Recycling** pipelines, **4 distinct Pollution types** (Acid Rain, Chemical, Ground, Heavy Metal), 4 simplified upgrade modules, bank/store statistical histories, bulk discounts, plumbing/pipe-routing refinements, **Structural Integrity** (3 admin modes: Informational overlay, Disabling rooms/road bonuses, or Breaking unstable builds into garbage piles), and the **Update 14.3 Settlement & Culture Rework**—replacing rigid circular settlement influence radii with custom borders via **Boundary Markers** and rebalancing **Culture** toward broader economic activity rather than disproportionate Dinner-Party and player-reputation farming (while making paintings on cultural properties meaningfully contribute alongside balanced civic sources). **Still in Early Access** as of late December 2026 under an untimed *"Roadmap to Eco 1.0"* / *"Eco Infinite"* vision. [S04][S05][S06][S29]
- **Multiplayer-first vs. solo boundary:** Designed around **10–30+ interdependent players** governed by **Collaboration Presets** (*No Collaboration* 1–3p/solo, *Low* 3–10p, *Medium* 10–30p standard, *High* 30+p strict specialization). Offline/solo mode works (added Aug 2024), but strips away the core currency, trade, and constitutional-politics loop. [S02][S12]
- **The player promise:** Build a functioning technological civilization from scratch with other human players, invent currencies, write enforceable laws, balance industry against a living biosphere, and fire four giant powered lasers to shatter a world-ending meteor in 30 days—without ever firing a weapon at another person. [S12][S13][S14]

---

## 2. Player actions and major mechanics (R02)

### Zero-combat physical labor & Nutrition/Housing progression

- **No combat, no lethal starvation, no NPCs:** Players cannot kill other players or fight monsters, and zero NPC villagers exist. Running out of calories halts labor/XP; wildlife hits deal calorie knockback; exhausted swimmers wake on shore. [S02][S08][S12][S13]
- **Nutrition-driven passive XP:** Consumed foods remain in the stomach for **24 hours**, tracking four macronutrients (**Carbohydrates, Protein, Fat, Vitamins**). Passive **Skill Point (Star)** rate multiplies total nutrient volume by a **Balanced Diet multiplier (0.5× to 2.0×)**. Every citizen also rolls a per-server **Taste Profile** (*Horrible* → *Favorite*, up to **+20% XP bonus** or penalties) plus temporary **Cravings** (always for liked foods, granting **+10% XP** with no penalty if ignored). [S12]
- **Housing Quality XP:** Enclosed rooms on a property deed built from tiered materials (Tier 1 Adobe → Tier 5/Ashlar) and furnished across distinct categories (Kitchen, Bedroom, Bathroom, General, plus **Outdoor Rooms** in Update 11) add Housing XP directly onto Nutrition XP. **Industrial Room Penalty:** Placing crafting/industrial tables inside residential rooms cancels housing furniture XP, enforcing real zoning between homes and workshops! [S02][S12]
- **Tiered Star Currency & Specialties (Update 13):** Professions (*Carpenter, Mason, Smith, Farmer, Chef, Hunter, Engineer, Scientist, Survivalist*) branch into specialized skills unlocked via researched Skill Scrolls and **Stars** (revamped Apr 2026 from flat 1-star unlocks into tiered 1–5+ Star costs—e.g., Logging 1, Farming 2, Baking 3, Oil Drilling 4, Composites 5—plus incremental costs and stackable **Talents**). Steep multi-specialty costs force citizens to specialize and trade. Optional server **Exhaustion** rules cap daily active labor (with time-banking) to curb marathon-player runaway leads. [S04][S12][S13]

### Construction, logistics, and Structural Integrity (Update 14.3)

- **Physical bulk logistics:** Raw stone, logs, ore, and tailings do not sit neatly in infinite magic pockets—players shovel/carry limited loads into 5×5×5 **Stockpiles**, drive carts → powered carts → trucks → excavators → **Cranes** → Update 13 heavy harvesters (**Scorpion** / **Tractor Tree Cutter**) over paved road networks, or ship bulk cargo via Update 10's **six watercraft types** (Small/Large Canoes, Wooden Transport Ship, Wooden Barge, Medium Fishing Trawler, Industrial Barge). [S04][S13]
- **Free Object Placement (Update 12) & Structural Integrity (Dec 8, 2026):** Players place objects freely off-grid and—under Update 14.3—must respect physical structural stability (admins choose Informational overlay, Disabling room/road bonuses, or Breaking unsupported structures into garbage piles). [S02][S04][S05]

### Bottom-up government, visual law programming, and Culture

- **Geopolitical hierarchy & Update 14.3 Boundary Markers / Culture Rework (Update 10 → 14.3):** Worlds start stateless, organizing from **Homesteads** (Tier 0, single citizen, law/tax-exempt, tiny plot) → **Towns** (3+ citizens + Town Hall + ratified Constitution; taxes and local laws) → **Countries** (multi-town coalitions) → **Federations** (planetary coalitions). Higher tiers can **annex** overlapping/rogue lower settlements if Culture, border, and resource thresholds are met. Historically (Update 10–14.2), settlements projected rigid circular influence radii where Culture skewed heavily toward hosted **Dinner Parties** and player reputation while paintings barely contributed; **Update 14.3 (Dec 8, 2026)** replaced rigid circles with player-shaped custom borders via **Boundary Markers** and rebalanced **Culture** to curb Dinner-Party/reputation dominance while making paintings on cultural properties meaningfully contribute (capped by room tier and boosted by *Master Artist*) alongside balanced economic and civic activity! [S04][S12][S29]
- **Programmable Visual Law Editor:** Citizens draft and vote on **machine-enforced laws** structured as `IF [Trigger: harvest/craft/pollute/trade/join work party] AND [Conditions: species/district/demographic/citizen] THEN [Action: prevent action, levy tax, pay subsidy, transfer currency]`. Because the server engine enforces ratified laws mechanically (e.g., automatically blocking anyone from cutting old-growth redwood trees or taxing smelters per ton of CO2), lawmaking is genuine software-backed institutional gameplay rather than roleplay honor rules. [S12]

### Simulated ecology, pollution, and Garbage/Recycling (Update 14)

- **Living food web:** Plants, trees, and animals simulate biome-specific carrying capacities, reproduction, and migration; over-harvesting drives local species extinct and collapses ecosystems. [S12][S14]
- **Multi-layer pollution & waste:** Industrial machinery emits **Air Pollution ($CO_2$)** driving global temperature increases, biome shifts, and **Sea Level Rise** (physically flooding low coastal towns!); ore processing leaves toxic **Tailings** that poison nearby soil unless buried deep underground. **Update 14 (Aug 2026)** expanded pollution into **Acid Rain, Chemical, Ground, and Heavy Metal** layers and introduced physical **Garbage** by-products requiring Garbage Sorters and Recyclers to reclaim glass, steel, and plastic. [S04][S14]
- **Explicit mechanical absences:** Zero combat/PvP/monsters, zero NPC townsfolk or AI economies, zero authored narrative quests or dialogue trees, and zero fantasy magic. [S08][S13][S14]

---

## 3. Items, entities, and composition (R03)

- **Interlocking tech & supply chains:** Virtually every mid- and late-game object requires **cross-profession collaboration**—a Truck needs Smelting (iron/steel), Mechanics (engines/wheels), Rubber/Oil Drilling, and Carpentry/Assembly; the endgame **Computer Lab + 4 Lasers** requires Electronics, Composites, Glassworking, massive Power grids, and Logistics hauling. [S04][S12][S13]
- **Upgrade Modules (Update 14):** Streamlined in August 2026 into four clear tiers (**Basic, Modern, Advanced, Specialty**) that dramatically reduce raw-material waste and craft time—rewarding specialized master crafters over generalist dabblers. [S04]
- **Waste as physical objects:** Unlike abstract RPG crafting where unused scraps vanish, mining creates physical **Tailings** and Update 14 crafting outputs physical **Garbage blocks**, turning waste disposal and recycling into tangible spatial/logistical entities. [S04][S14]

---

## 4. Progression, fictional economy, time, and replay loops (R04)

### Fictional economy as gameplay

- **Barter → Credit → Player-Minted Currencies:** Day 1 begins with barter and personal **Player Credit** (IOUs); once a Mint is built, players or Town governments issue custom **Currencies** backed by treasuries, bank accounts, or physical reserves—exposing servers directly to real-world monetary dynamics (hyperinflation, liquidity crunches, exchange rates between rival Towns, and sales/wealth taxes). [S12][S13]
- **Stores, Contracts & Work Parties:** Citizens run automated **Stores** (buy/sell orders, Update 13 Store Tags, Update 14.2 bulk discounts and bank/store historical analytics), post escrow-backed **Contract Boards** (paying haulers to pave a highway or clear tree stumps), and organize **Work Parties** pooling labor and materials for shared civic projects. [S04][S12]
- **Monetization & 2024 Eco Credits controversy:** Base game is **$29.99 USD** (plus ~$10/30-day Educational "Citizen Accounts"). In **Update 11 (Aug 2024)**, Strange Loop Games introduced real-money **Eco Credits** for strictly cosmetic **Blueprints** (alternate visual skins still requiring normal raw materials/tech, single-use per server cycle, trading disabled by default) with a publicized revenue-share model (up to 20% Modders, 20% Streamers, up to 20% Town/Country neighbors, 1% The Ocean Cleanup, plus a server Host Cut). Crucially, community cuts paid out in **virtual Eco Credits rather than cash**, sparking a sharp 2024 Steam review-bomb and "bait-and-switch" backlash on a $30 Early Access game. [S01][S11][S23]

### Time, loss, rebuilding, and return loops

- **The 30-day real-time clock:** Servers run continuously in real time toward the default **30-day Meteor impact** (configurable or disableable). While the shared deadline creates dramatic urgency, real-time ticking also punishes players who skip 1–2 days right as a tech tier opens—causing **chronic Week-1 server abandonment** where half a server drops out once early movers capture markets or unlock mid-game tiers first. [S14][S24]
- **Cycle reset as voluntary renewal:** Destroying the meteor (or letting it obliterate the planet!) concludes a server season cleanly; veterans treat each new 30-day cycle as a fresh civic experiment with new professions, currencies, and political constitutions. [S13][S21]

---

## 5. Worked interactions and concrete situations (R05)

*All seven situations below are explicitly constructed from documented rules (through Update 14.3); they are not firsthand play logs.*

1. **Stopping deforestation via the Visual Law Editor + empirical web graphs**
   - *Intention:* Prevent reckless loggers from wiping out a biome's birch forest and collapsing local wildlife.
   - *Conditions:* Mid-week Town with ratified Constitution; loggers clear-cutting near town; World Map Heatmap (`M`) and Web Graphs (`G`) show plunging tree density.
   - *Actions:* Open the Law Editor, draft a statute (`IF Harvest Tree AND Species = Birch AND Tree Maturity < 80% THEN Prevent Action; IF Leave Debris/Stump THEN Levy 5-Coin Tax`), cite the empirical Web Graph chart in town debate, and pass it by majority vote.
   - *Interaction:* Scientific telemetry (`G`/`M`) + civic debate + engine-enforced programming (`Law Editor`) convert ecological observation directly into automated institutional restraint.
   - *Result → Next decision:* Loggers switch to sustainable mature selective cutting and contract haulers to clear debris; ecosystem stabilizes.
   - *Limitation/counterexample:* Overly restrictive laws drafted by inexperienced politicians can accidentally block deadwood clearing or stall carpentry supply chains, triggering voter revolt or citizens moving outside Town jurisdiction. [S12][S13][S14]

2. **Nutrition Taste Profile + Housing Zoning driving Star specialization**
   - *Intention:* Maximize passive Star generation to unlock the costly 4-Star Oil Drilling specialty (Update 13).
   - *Conditions:* Player's random Taste Profile favors baked pies (+20% XP) and dislikes raw charred fish; current room mixes a bed with a carpentry workbench.
   - *Actions:* Move the carpentry workbench into a separate detached workshop (eliminating the **Industrial Room Penalty**), upgrade home walls to Tier 3 brick with separate Kitchen/Bedroom/Bathroom/Outdoor Rooms, and buy balanced high-tier chef meals matching favorite tastes and active **Cravings** (+10%).
   - *Interaction:* Architecture zoning + culinary trade with specialized Cooks/Bakers directly multiplies passive progression speed—making housing and gastronomy genuine economic drivers rather than cosmetic fluff.
   - *Result → Next decision:* Rapidly accumulate Stars to claim Oil Drilling and supply fuel to the server's haulers.
   - *Limitation/counterexample:* If the server's sole Baker quits mid-week (Week-1 abandonment), high-tier food supply dries up and every citizen's Star rate stalls. [S04][S12][S24]

3. **Monetary crisis & Work Party funding a paved bridge + crane highway**
   - *Intention:* Connect an iron-rich mountain plateau to coastal smelters without forcing every trucker to drive dirt slopes.
   - *Conditions:* Town Treasury holds player-minted currency; steep terrain; high stone/asphalt demand; Update 14.3 Structural Integrity set to *Disabling*.
   - *Actions:* Town Treasurer mints targeted currency backed by road-tax revenue, posts escrow-backed **Contract Board** hauling jobs for crushed stone, organizes a **Work Party** pooling Mason/Engineer labor, and builds structurally supported piers and paved ramps so Cranes and Trucks retain speed bonuses.
   - *Interaction:* Public finance + Contract Boards + Work Parties + physical engineering (Structural Integrity) transform solo logistics drudgery into cooperative public infrastructure.
   - *Result → Next decision:* Ore transport speed doubles, enabling blast furnaces and laser research ahead of the meteor deadline.
   - *Limitation/counterexample:* Printing unbacked currency without tax sinks triggers hyperinflation—stores stop accepting the Town's coin and revert to barter, stalling the entire economy. [S05][S12][S13][S21]

4. **Coastal sea-level rise vs. Tailings burial & Update 14 Garbage sorting**
   - *Intention:* Scale steel and electronics manufacturing rapidly to hit Day 25 laser assembly without flooding the port town.
   - *Conditions:* Multiple blast furnaces emitting $CO_2$, wet tailings piling up near farms, Update 14 crafting generating physical Garbage blocks.
   - *Actions:* Enact a smelting subsidy for buried deep-shaft tailings disposal, invest Stars into **Recycling** to run Garbage Sorters/Recyclers reclaiming steel/glass/plastic, and transition power from coal to wind/hydro/solar before global temperature triggers coastal sea-level rise.
   - *Interaction:* Industrial speed collides directly with multi-layer ecology (Air $CO_2$, Ground Tailings, Acid Rain, Heavy Metal, Garbage)—forcing real collective tradeoffs between saving the planet from the meteor *now* versus ruining it permanently *later*.
   - *Result → Next decision:* Coastal barges and dock warehouses remain dry as power grids scale for the four Lasers.
   - *Limitation/counterexample:* As Jeff Grubb famously reported, servers frequently "beat the meteor" by ignoring pollution in the final rush—surviving impact only to leave behind a poisoned, flooded wasteland. [S04][S14][S21]

5. **Culture & Boundary Marker defense against Federation annexation (Update 10 → 14.3 rework)**
   - *Intention:* Keep a fiercely independent eco-friendly Coastal Town from being forcibly annexed by a larger industrial Country.
   - *Conditions:* Expanding neighboring Country projects borders overlapping the Town; combat is impossible.
   - *Actions:* Under Update 14.3 rules, place custom **Boundary Markers** along natural coastlines/ridges to hold defensible civic borders and balance active town commerce, architecture, reputation, and cultural-property paintings (boosted by *Master Artist*)—contrasting with pre-14.3 play where Towns relied disproportionately on hosted **Dinner Parties** and reputation farming to push circular influence radii while paintings barely contributed.
   - *Interaction:* Civic economic vitality, artistic expression, and negotiated territorial markers act directly as geopolitical soft power in a combat-free world.
   - *Result → Next decision:* Annexation threshold stays out of reach; the industrial Country must negotiate treaties instead of absorbing the Town.
   - *Limitation/counterexample:* Pre-14.3 Culture rules routinely degenerated into disproportionate Dinner-Party and player-reputation farming while sidelining paintings—explicitly prompting Strange Loop Games' December 2026 Settlement & Culture rework. [S04][S12][S29]

6. **Maritime trade via six watercraft types vs. calorie exhaustion (Update 10)**
   - *Intention:* Haul heavy mountain iron and lumber across an inland sea to an island Electronics hub.
   - *Conditions:* Coastal dock built; Wooden Transport Ship or Industrial Barge crafted; deep water separating towns.
   - *Actions:* Load bulk cargo onto the barge, navigate shipping lanes to island docks, and sell via Store Tag bulk orders (Update 14.2), avoiding reckless deep-water swimming (which burns calories rapidly and strands exhausted swimmers back on shore).
   - *Interaction:* Geography + naval craft tiers + bulk store analytics create genuine maritime trade routes and port-town real estate value.
   - *Result → Next decision:* Port hubs flourish as trading gateways rather than everyone crowding one central plain.
   - *Limitation/counterexample:* Sparse server populations often fail to justify maintaining both road and maritime supply networks simultaneously. [S02][S04][S13]

7. **Monopoly & Week-1 server collapse (counterexample)**
   - *Intention:* Join an established public medium-collaboration server on Day 5 as a casual evening player.
   - *Conditions:* 25 players started on Day 1; marathon players already monopolized Baking, Smelting, and Town minting; strict taxes levied on non-citizens; half the Day-1 roster has logged off permanently.
   - *Actions:* Try to establish a modest homestead, only to find nearby forest clear-cut, food prices inflated by one dominant Baker, and laws favoring early landholders.
   - *Interaction:* Real-time progression + zero NPC economic backstops mean human inequality, burnout, and departures directly hollow out the world—exactly the alienating dynamic Alice Bell (*Rock Paper Shotgun*) and Steam negative reviewers describe.
   - *Result → Next decision:* Abandon the public server and seek a curated Discord community running strict **Exhaustion** caps—or quit *Eco* entirely. [S13][S19][S24]

---

## 6. People, AI, social systems, and multiplayer (R06)

- **Zero NPC society—100% human behavioral lab:** *Eco* intentionally omits NPC villagers, merchants, and rulers so every economic and political relationship occurs strictly between real players. That purity produces unmatched stories—such as *DayZ* creators Dean Hall and Brian Hicks getting swept into a contentious virtual presidential race they still recounted 4.5 years later (*PC Gamer*, July 2025)—while simultaneously creating its biggest fragility: **when human players log off, burn out, or form monopolies, no autonomous residents exist to keep markets supplied or towns alive**. [S19][S21][S24][S25]
- **Wildlife AI:** Animals simulate biome food webs, migration, foraging, and Update 12's reworked predator/prey flee logic and optional aggressiveness toggles, keeping ecosystems reactive rather than static scenery. [S02][S14]
- **Server & community governance:** Runs on SLG's official rotational servers (*White Tiger*, *Coast Redwood*, *Sea Otter*, *Giant Panda*), third-party hosts (G-Portal, Nitrado, Shockbyte, 4Netplayers), and Discord-managed community servers utilizing Exhaustion caps and custom collaboration rules to keep multi-week cycles healthy. [S11][S13][S26]

---

## 7. Art, audio, interface, and feel (R07)

- **Legible stylized presentation:** Art Director **Milenko Tunjic**'s bright, stylized low-poly/voxel-hybrid aesthetic keeps complex ecological changes—stump-scarred clear-cuts, discolored polluted soil, smog haze, rising tides, and Update 14 garbage heaps—visually immediate without photorealism overhead. Update 10 added expressive avatars supporting optional microphone lip-syncing and webcam facial tracking for social immersion. [S02][S15]
- **Reactive audio:** Audio Director **Leonard Paul** migrated *Eco* to **Audiokinetic Wwise** in Update 9.0, layering environmental/industrial foley with composer **Phill Aelony**'s expanded ambient soundtrack. [S15]
- **Civic-data UX:** Few games rival *Eco*'s analytical tooling: the hyperlinked **Ecopedia** (auto-populating custom mod items!), World Map **Heatmaps (`M`)**, Economy ledger (`Y`), and a **built-in browser Web Graphs dashboard (`G`)** feeding empirical charts directly into political arguments—though critics like Fraser Brown (*RPS*) noted this mountain of charts and bureaucratic menus creates heavy onboarding intimidation for casual builders. [S13][S15][S18]

---

## 8. Story, narrative, and educational framing (R08)

*Spoiler scope note: Systemic civic and ecological sandbox with no linear scripted story campaign to spoil; premise and emergent-history framing follow.*

- **Minimalist lore, maximal emergent history:** *Eco* has no scripted characters, pantheon, or dialogue campaign. Its sole authored premise—a visible celestial **Meteor** threatening a lush uninhabited globe in 30 days—frames a real-time sociopolitical fable rooted in middle-school climate and civics education (developed initially with the **University of Illinois** *Impact on Science Education* group). [S08][S09][S14]
- **How framing becomes player-authored story:** Because every treaty, tax revolt, currency collapse, ecological disaster, and election is genuinely enacted by players (and immortalized in server Web Graphs and Constitution histories), *Eco* generates real civic history rather than written lore codices. [S13][S21][S25]

---

## 9. Production and development (R09)

- **Founder & non-dilutive federal grant origins:** Founded in Seattle by **John Krajewski** (*Vessel*, *Sim Cell*), Strange Loop Games combined indie game design with **~$1.20 million in non-dilutive U.S. Department of Education IES SBIR grants** (2014 Phase I `~$149,833`, 2015 Phase II `~$900,000`, 2017 Phase I `~$149,152` teacher analytics dashboard) plus a **2015 Kickstarter** ($202,760 from 4,583 backers against a $100k goal) to fund its exceptionally ambitious ecological and constitutional engine before ever hitting Steam Early Access. [S08][S09]
- **8+ year "forever game" Early Access trajectory:** Growing into a remote-first **~30+ person** studio, Strange Loop Games kept *Eco* in active Early Access from February 2018 through late December 2026 (Updates 0.7 → 14.3), repeatedly re-architecting core progression (Update 10 Settlements, Update 13 Star Currency, Update 14 Garbage/Pollution & Structural Integrity) toward an untimed *"Eco 1.0 / Eco Infinite"* horizon—earning admiration for deep free evolution alongside veteran frustration over perpetual system rewrites and delayed 1.0 closure. [S02][S04][S06][S08][S24]

---

## 10. Marketing, distribution, promotion, and virality (R10)

- **Prestige press & institutional visibility:** Pre-launch educational grants and ecological ambition earned rare mainstream coverage (*The Washington Post* Jun 2015, *Fast Company* Jun 2016, *Eurogamer*, *PC Gamer*'s *"What if Minecraft was more like EVE Online?"*), the **2016 Games for Change Climate Challenge Grand Prize**, UN Climate Summit showcases, and peer-reviewed academic studies (*Frontiers in Psychology* 2019; Utrecht University *Ecogames*). [S10][S25]
- **Community & creator ecosystems:** Post-launch discovery relies heavily on group survival YouTubers/Twitch streamers ("We Built a Communist/Capitalist Nation in 30 Days"), Update 10's Twitch election plugin, Discord server communities, and Update 11's controversial streamer/modder/host **Eco Credit** sharing structure. [S02][S11][S23]

---

## 11. Commercial and participation context (R11)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *Eco* Early Access PC base game (`Steam App ID 382310`, $29.99 USD base), separate Educational "Citizen Accounts" (~$10 / 30-day classroom blocks), and Update 11 **Eco Marketplace / Eco Credits** cosmetic Blueprints (from Aug 2024). Excludes third-party server-hosting revenue. |
| **Measurement period** | Funding 2014–2017; Steam Early Access Feb 6, 2018 through late December 2026 (~8.8 years live EA). |
| **Metric and currency** | Disclosed federal SBIR grants & Kickstarter pledges (USD); Steam concurrent peaks & review counts; third-party Steam unit & gross revenue estimates (USD). **No official audited lifetime sales, classroom licensing revenue, Eco Credits receipts, or net profit figures have been publicly disclosed.** |
| **Reported results** | **~$1.199M** in U.S. Dept. of Education IES SBIR grants (2014/2015/2017); **$202,760** Kickstarter (4,583 backers, 2015); Steam all-time peak **6,964** concurrent (Mar 11, 2018; update peaks >5,400; typical off-peak daily peaks ~300–900); **~14,200+ total Steam reviews** (All Languages: **Very Positive** at **~80.6%–81.3%**; English-only: **Mostly Positive** at **~78%** across ~6,700+ reviews; SteamDB Wilson-adjusted **~78.9%**). [S08][S09][S16] |
| **Estimated revenue** | *Third-party Steam base-game models:* **VG Insights / Sensor Tower** estimates **~350,000 paid units / ~$8.0M gross** (86.4h avg / 17.8h median playtime); **Raijin / SteamSpy** paid-unit models span **~260,000–350,000+** (**~$4.7M–$8.0M+ gross**), while broad ownership brackets reach 500k–1M. Bounded **Steam base-game gross range: ~$5.0M (low: 260k × ~$19.2) / ~$7.5M (base: 330k × ~$22.7) / ~$9.5M (high: 400k × ~$23.75)** before Valve's 30% cut, taxes, and refunds. **Classroom licensing, Eco Credits receipts, and studio profit are not estimable from public disclosures.** [S16][S17] |
| **Method and assumptions** | Separates verified non-dilutive grant/Kickstarter seed funding (~$1.40M) from modeled Steam retail gross (~260k–400k units at ~$19–$24 blended realization across the $29.99 base price, regional tiers, and seasonal discounts) without fabricating Eco Credits or institutional school sales. *Correlation caveat:* VG Insights, Raijin, and SteamSpy derive from correlated Steam review-count and public-profile models rather than independent audited storefront ledgers. |
| **Confidence and uncertainty** | **High confidence** on grant/Kickstarter seed capital and niche multi-year survival; **moderate-to-low precision** on exact net margins and whether Update 11 Eco Credits materially improved cash flow after triggering review-bomb friction. |
| **Costs and sustainability** | Supporting a **~30+ person remote studio** across 8+ years of Early Access (illustrative/hypothetical U.S./remote payroll benchmark roughly ~$2M–$3M+/year; actual studio costs undisclosed) explains why ~$5M–$8M cumulative Steam base-game gross alone pressured Strange Loop Games to introduce **Eco Marketplace / Eco Credits** in August 2024 to sustain a "forever game" without building a paid sequel. [S08][S11][S23] |
| **Judgment** | **Enduring niche/cult commercial survival with tight late-cycle monetization tension.** Proves non-dilutive grants + a deeply distinctive civic sandbox can sustain a mid-sized studio for a decade—while vividly illustrating the cash-flow strain of funding continuous free mega-updates on a single $30 buy-to-play price tag without paid expansions or a sequel. |

### Economic explanation

*Eco*'s finances tell a crucial long-tail indie story. Early **IES federal grants (~$1.2M)** de-risked R&D that traditional publishers would have rejected ("no combat, teaches civics and ecology!"). Steam EA delivered a loyal, high-playtime niche (~86h average, ~$5M–$8M+ estimated gross). Yet eight years of supporting ~30 staff on a single $30 purchase without major paid DLC forced Strange Loop Games to bolt on a **virtual-credit cosmetic marketplace** in Update 11—provoking sharp player backlash because the community felt a premium Early Access game shouldn't pivot into microtransaction stores before hitting 1.0. [S09][S11][S17][S23]

---

## 12. Reception, reviews, and player feedback (R12)

### Substantive written reviews, impressions, and retrospectives (7 distinct outlets/authors)

*Note:* Still in Early Access with no standardized Metacritic critic average; backed by major written Early Access critiques, retrospective journalism, and peer-reviewed academic studies (*Frontiers in Psychology* 2019; Utrecht University *Ecogames*). [S10]

| Source / edition | What worked for the writer | What resisted or disappointed |
| --- | --- | --- |
| **Fraser Brown, *Rock Paper Shotgun* (Feb 20, 2018; EA 0.7)** [S18] | Celebrated *Eco* as the ethical antithesis of *Minecraft*—a vulnerable, reactive biosphere backed by a remarkable "mountain of graphs, maps and charts" and brilliant meteor framing. | Noted steep early friction (struggling to build a modest house cleanly) and bureaucratic/academic data overload. |
| **Jeff Grubb, *GamesBeat* (Apr 3, 2018 & Top 14 of 2018; EA 0.7)** [S21] | Praised its groundbreaking simulation of game theory (*Nash Equilibrium*), emergent currencies, and ecological butterfly effects. | Detailed how his server stopped the meteor yet nearly tore itself apart via greed, financial crisis, market manipulation, and legislative deadlock. |
| **Alice Bell, *Rock Paper Shotgun* (Nov 13, 2018; EA 0.7)** [S19] | Highlighted terrifyingly accurate social emergence when joining an existing server. | Found a deforested plain controlled by hyper-capitalist privatization, heavy taxes, and a single corn/baking monopoly—alienating her from wanting to save the world at all. |
| **Steve Hogarty, *Rock Paper Shotgun* (Jan 21, 2020; EA 0.8.x)** [S20] | Applauded its serious ecological nuance and ambition within survival sandboxes. | Dryly critiqued it as *too* accurate at simulating climate apathy: *"if working together to prevent the end of the world was any fun we'd already be doing it."* |
| **Ben Griggs, *Massively Overpowered* (Apr 7, 2021; Update 0.9.x)** [S22] | Praised how *Eco* transcends both *Minecraft* clones and basic edutainment by uniting ecology, civics, organic currencies, and human behavioral experiments. | Noted high organizational demands compared to casual sandboxes. |
| **GameTyrant (editorial profile), *GeekTyrant* (Feb 13, 2018; EA 0.7)** [S30] | Praised clear endgame purpose (the Meteor), environmental stakes, clean visuals, tree physics, and unobtrusive audio. | Standard Early Access polish and learning-curve caveats. |
| **Fraser Brown & Jeremy Peel, *PC Gamer* (Jul 4, 2025 retrospective)** [S25] | Documented how *DayZ* creators **Dean Hall** and **Brian Hicks** grew obsessed with *Eco*'s combat-free societal drama and a contentious virtual presidential race still inspiring them 4.5 years later. | Highlighted how intensely absorbing—and socially consuming—real-time political cycles become. |

### Direct Steam player testimony

*Steam surface snapshot:* **~14,200+ total reviews** (All Languages: official Steam rating **Very Positive** at **~80.6%–81.3% positive**; English-only storefront filter: **Mostly Positive** at **~78%** across ~6,700+ reviews; SteamDB Wilson-adjusted score **~78.9%**); **Recent reviews ~83%–87% (Very Positive)** in late 2026 following Updates 13–14.3 after recovering from the 2024 Marketplace backlash. [S01][S05][S16]

- **Positive testimony:** Celebrates incomparable cooperative civic drama, deep zero-combat interdependence, empirical Web Graphs, and 8+ years of substantial free mechanical updates. [S18][S24]
- **Negative testimony:** Centers on (1) **Week-1 server abandonment & FOMO burnout** from real-time 30-day clocks, (2) **solo/small-group drudgery** where high collaboration becomes spreadsheet grind, (3) **monopolies & toxic server politics**, and (4) **2024 Eco Credits / Marketplace backlash** ("bait-and-switch" on a $30 EA title, virtual-credit rather than cash revenue shares) plus frustration over repeated core balance rewrites (Updates 10–11). [S23][S24]

### Why play is enjoyable, compelling, repetitive, or abandoned

- **Peak compulsion:** Feeling genuinely *needed* by a real community—being the town's master Blacksmith or Baker whose fair prices and reliable craft enable everyone else to build roads, run cranes, and stop the meteor, while debating real laws backed by live ecological data.
- **Why players abandon servers:** The moment key specialists stop logging in or a single power-gamer corners an early market, interdependence flips from heartwarming cooperation into helplessness and FOMO exhaustion. [S19][S24]

---

## 13. Creation, modding, and R15 investigation (R15)

**R15 Applicability Gate: YES (PC; first-class, server-centric modding ecosystem; assessed December 25, 2026).** Official repository **`mod.io`** (`mod.io/g/eco`) hosts hundreds of mods integrated directly into Eco's server UI (`/serverui`), backed by Strange Loop Games' open-source **`EcoModKit`** on GitHub and official API docs (`docs.play.eco`). Steam Workshop is not the primary distribution pipeline. [S27][S28]

### 1. Three-level creation distinction & platform vs. creator boundary

- **Level 1 — Native in-world civic creation:** Designing architecture, currencies, contracts, **programmable visual laws**, Constitutions, paintings, and custom server collaboration/exhaustion configs. [S12][S13]
- **Level 2 — Server-side C# scripting (`.cs`/`.dll`):** Dropped into `<server>/Mods/UserCode/`, dynamically compiled at server boot via **Roslyn** against `Eco.ReferenceAssemblies`—modifying recipes, skills, professions, stack limits, ecology rules, and Discord webhooks. [S27][S28]
- **Level 3 — Unity visual asset bundles (`.unity3d` via `EcoModKit`):** Custom 3D models, blocksets, worktables, icons, and animations **automatically streamed from server to joining clients** (zero manual client installation!) and auto-populated into the in-game **Ecopedia**. [S15][S27][S28]

| Platform / engine provides (*Eco*) | Mod creator must supply |
| --- | --- |
| Open-source **EcoModKit** (Unity), C# `Eco.ReferenceAssemblies`, Roslyn boot compiler | Custom C# gameplay scripts, Unity `.unity3d` asset bundles, balance tuning |
| Native **`mod.io`** `/serverui` browser, automatic server-to-client bundle streaming, **Ecopedia** auto-indexing | Version maintenance across Updates 10–14 API changes and save-compatibility testing |
| Eco Marketplace optional modder **Eco Credit** share (up to 20% for approved creators) | Support, conflict debugging, and updating broken C# namespaces after base patches |

### 2. Representative mods, workflows, governance, incentives, and transfer limits

- **Representative community work (R15.3):** ***Big Shovel*** (classic community QoL server utility expanding shovel/excavator dirt/sand/clay carry capacity to streamline earthmoving economies); ***Elixr Mods*** (prominent community modding group led by creators such as *Kye*, authoring the foundational ***EM Framework*** plus decorative architecture, colored glass/brick/concrete, and artistry packs); ***BunWulf* collection** (GitHub/mod.io creator family expanding agriculture crops, biochemistry/librarian professions, weather/moisture, carbon capture, and mobile shop boats); and ***ESEC*** (*Eco Server Extra Configuration* + Discord admin/webhook utilities maintained by server-admin contributors). [S27][S28][S31]
- **Constructed creation-to-play workflows (R15.2, from `docs.play.eco` & EcoModKit docs):** *Novice/admin path:* Browse `mod.io` inside `/serverui` to one-click install community packs or tweak server `.eco` config JSONs / single-file recipe overrides in `Mods/UserCode/` with zero Unity setup. *Expert creator path:* Clone `EcoModKit` in the matching Unity version; author a custom blockset `.unity3d` bundle and matching C# recipe/profession `.cs` script referencing `Eco.ReferenceAssemblies`; place into `<server>/Mods/UserCode/` and boot a test server so Roslyn compiles it and verifies auto-Ecopedia indexing and client streaming; publish to `mod.io` tagged to exact game version (e.g., `v14.3`); on Update 15, recompile against renamed base classes before servers upgrade. Standalone mods, shared frameworks (`EM Framework`), compatibility balance patches, and server-curated `mod.io` collections remain distinct layers administered by server hosts; mod authors own plugin bug reports while Strange Loop Games owns core `EcoModKit` / Roslyn engine regressions. [S27][S28]
- **Durability & failure mode (R15.4):** **Roslyn boot fragility**—any base-game class refactor in major EA patches causes startup compile errors halting the entire server until the mod is fixed or pulled; `.unity3d` bundles break across Unity runtime upgrades; removing block-adding mods mid-cycle can corrupt `.eco` world saves. [S28]
- **Distribution governance, permissions & IP boundaries (R15.5):** **`mod.io`** (`mod.io/g/eco`) integrates natively into `/serverui` with Strange Loop Games' moderation guidelines, version tagging, creator-declared redistribution permissions, and takedown enforcement against malicious C# assemblies or infringing third-party IP; GitHub and community Discord servers remain secondary mirrors for open-source C# packs. [S27][S31]
- **Creator incentives & the 2024 Eco Credits tension (R15.6):** Ordinary `mod.io` gameplay mods are free to download and sustained by **unpaid community volunteers** and server-hosting communities (occasionally backed by voluntary off-platform Patreon/Ko-fi support). In Update 11 (Aug 2024), Strange Loop Games introduced an approved cosmetic Blueprint **Eco Marketplace** share (up to 20% to approved modders), yet paying community shares in **non-cash virtual Eco Credits** rather than cash drew sharp community criticism over whether platform monetization fairly rewarded creator labor. [S11][S23][S27]
- **Open Legend transfer (R15.7):** *Eco*'s **zero-friction server-to-client asset streaming + auto-populated Ecopedia** is a gold-standard UX pattern for authored worlds, whereas executing arbitrary server-side C# Roslyn plugins violates Open Legend's strict generated-content trust boundaries ([AGENTS.md](../../../../AGENTS.md#boundaries)) and current-format validation rules ([Development save policy](../../../../AGENTS.md#development-save-policy)).

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *Eco* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Real interdependence & non-combat stakes** (currencies, contracts, Work Parties, Culture, ecology) | Proves peaceful civilization-building, agreements, barter, shared projects, and cultural prestige can generate intense, years-remembered drama with *zero* mandatory violence | Explore asynchronous friend participation and bounded autonomous NPC continuity rather than requiring 100% synchronized human attendance—without promising indefinite unattended overnight economies before supply/trade continuity is qualified | [Durable agreements (proposed DG22)](../../../../docs/worlds/base/durable-agreements.md) · [Continuing communities (proposed DG17)](../../../../docs/worlds/base/continuing-communities.md) · [Participants and world travel (proposed DG29)](../../../../docs/projects/participants-and-world-travel-feature-spec.md) |
| **Visual trigger/condition/action law & contract authoring** | Inspires structured, schema-validated world rules and scoped institutional mandates without exposing unsafe raw scripting—while keeping social agreements breakable in fiction rather than auto-enforced | Avoid burying small intimate camps in parliamentary bureaucracy and spreadsheet fatigue before players want civic politics | [World constitution (target)](../../../../docs/world-constitution.md) · [Shared equipment and institutions (proposed DG32)](../../../../docs/worlds/base/shared-equipment-and-institutions.md) · [Boundaries](../../../../AGENTS.md#boundaries) |
| **Nutrition balance + Taste profiles + Housing zoning** (industrial penalty separating homes from workshops) | Gives personal food preferences, balanced meals, and well-crafted living spaces concrete, readable rewards beyond base Food and chronic nourishment-deficit hours (noting base canopies currently omit shelter comfort scoring) | Avoid rigid room-scoring rules that punish cozy rustic craft spaces (like a fireside hearth or crafting nook in an early camp) | [Survival](../../../../docs/worlds/base/survival.md) · [Editable shelters](../../../../docs/worlds/base/editable-shelters.md) |
| **Auto-indexed Ecopedia + server-streamed authored assets** | When creators define custom authored-world items, laws, or recipes, automatic in-game reference indexing scoped to observer-permitted/discovered definitions and seamless host-to-client sync prevent external-wiki dependence | Avoid Roslyn runtime compilation breakage across engine updates; keep authored packages cleanly schema-validated | [Invention families](../../../../docs/worlds/base/invention-families.md) · [World constitution (target)](../../../../docs/world-constitution.md) · [Extensibility roadmap](../../../../docs/extensibility-roadmap.md) · [Boundaries](../../../../AGENTS.md#boundaries) |
| **Monetization trust warning (2024 Eco Credits backlash)** | If Open Legend ever introduces creator revenue shares or cosmetic offers, keep financial terms crystal-clear (real cash vs. virtual credit!) and never surprise premium Early Access supporters | Never market virtual store credits as "revenue sharing" or pivot a paid pre-1.0 product into a microtransaction store without deep community trust | [Published packs & creator revenue (proposed)](../../../../docs/projects/published-packs-and-creator-revenue-feature-spec.md) · [Customer offers (proposed)](../../../../docs/projects/customer-and-supporter-offers-feature-spec.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (Strange Loop Games, Steam `382310`, Unity + C#/Roslyn + Wwise, Feb 6, 2018 EA through Update 14.3 Dec 8, 2026, *White Tiger* server distinction, Collaboration Presets, offline mode) |
| **R02** | §2 (zero-combat design, 24h 4-macronutrient nutrition/Taste/Cravings, Housing tiers & industrial penalty, Update 13 Star Currency/Talents, bulk logistics/6 boats/Structural Integrity, bottom-up Settlements/Culture, visual Law Editor, food-web & 4-layer Pollution/Garbage, absences) |
| **R03** | §3 (cross-profession tech chains, Update 14 simplified upgrade modules, physical Tailings & Garbage blocks) |
| **R04** | §4 (barter → Credit → minted currencies, Stores/Contracts/Work Parties, Eco Credits monetization & 2024 backlash, 30-day clock & Week-1 abandonment) |
| **R05** | §5 (7 labeled constructed cross-system situations including visual lawmaking, Taste+Housing zoning, currency+Work Party bridge, pollution vs. meteor rush, Culture annexation defense, maritime trade, and Week-1 monopoly collapse) |
| **R06** | §6 (100% human behavioral economy, Dean Hall/Brian Hicks emergent race, wildlife AI overhaul, official/community server ecosystem) |
| **R07** | §7 (Milenko Tunjic stylized ecological clarity, Leonard Paul Wwise / Phill Aelony OST, Ecopedia, Heatmaps & Web Graphs vs. bureaucratic UX density) |
| **R08** | §8 (30-day meteor educational framing, University of Illinois roots, emergent player-written civic history) |
| **R09** | §9 (John Krajewski, ~$1.20M U.S. Dept. of Education IES SBIR grants, $202.7k Kickstarter, ~30+ staff, 8.8-year EA "forever game" tension) |
| **R10** | §10 (mainstream/climate prestige press, Games for Change Grand Prize, academic studies, creator politics videos & Twitch plugin) |
| **R11** | §11 (October 13 commercial table: grants/Kickstarter, Steam peak 6,964, ~14.2k reviews, VG Insights ~350k/$8M & Raijin/SteamSpy range, 30-person cash-flow sustainability & Eco Credits rationale) |
| **R12** | §12 (7 distinct written reviews/essays — RPS×3, GamesBeat, MassivelyOP, GeekTyrant, PC Gamer 2025 retrospective — plus academic studies & ~14.2k Steam positive/negative contrast) |
| **R13** | §14 (Open Legend transfer table mapped to existing owners) |
| **R14** | §15 (coverage map, reading routes, annotated source registry `[S01]`–`[S31]` & retrieval boundary) |
| **R15** | §13 (affirmative server-centric modding gate, `mod.io`, open-source `EcoModKit`, Roslyn C# + streamed `.unity3d` bundles, auto-Ecopedia, named mods, constructed workflow, Roslyn/save fragility) |

### Reading routes

- **Fast route (5 minutes):** §1, §5 (situations 1, 4, and 7), §11 (federal grants + 8-year indie sustainability tension), and §14 (Open Legend lessons).
- **Governance & economy deep dive:** §§2–4 and §12 (visual Law Editor, player-minted currencies, Culture annexation, and why servers thrive or collapse).

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary:* Retrieved via grounded web search summaries and indexed excerpts on December 25, 2026; exact redirect-resolved canonical URLs (beyond explicitly noted official home/repo URLs) and full unexcerpted page bodies were not directly fetched outside the search sandbox, and no firsthand gameplay was performed.

- **[S01]** Steam Store & SteamDB (`store.steampowered.com/app/382310/`, `steamdb.info`): App ID `382310`, Feb 6, 2018 EA launch, $29.99 base price, Windows/macOS/Linux listings, Early Access status, review summary.
- **[S02]** Strange Loop Games & Steam News (`play.eco`, `steampowered.com`, `steamdb.info`, `eco-servers.org`): v0.7 → v0.8 Biomes (Feb 2019) → v0.9 (Sept 2020) → Update 10 (Dec 12, 2023) → Update 11/11.1 (Aug/Oct 2024) → Update 12 (Oct 8, 2025 + hotfixes), *White Tiger* playtest server distinction.
- **[S03]** *Massively Overpowered* (`massivelyop.com`, Nov 27, 2023): Update 10 Towns/Countries/Federations coverage.
- **[S04]** Steam News, SteamDB, server trackers (`steampowered.com`, `steamdb.info`, `doomhosting.com`, `eokko.com`, `respawnhost.com`, `eco-servers.org`): Update 13 (Apr 8, 2026 Star Currency, stacking Talents, Scorpion/Tractor Tree Cutter, Store Tags), Update 14 (Aug 6, 2026 Garbage/Recycling, 4 Pollution types, 4 Upgrade Modules), Update 14.2 (Oct 2026), Update 14.3 Structural Integrity (Dec 8, 2026).
- **[S05]** Steam Store announcements (`steampowered.com`, Dec 2026): Update 14.3 Structural Integrity 3 admin modes & late-2026 Steam review standing.
- **[S06]** Steam News & Community (`steampowered.com`, `steamcommunity.com`, 2024–2026): *"Roadmap to Eco 1.0"* and *"Eco Infinite"* forever-game positioning.
- **[S07]** Steam News, Reddit, ProtonDB (`steampowered.com`, `reddit.com`, `protondb.com`): Alpha 6.4 → v0.7 transition; Windows-first client vs. as-is macOS/Linux builds & Proton.
- **[S08]** Kickstarter (Aug–Sept 2015), Wikipedia, GameDev Unchained (`kickstarter.com`, `wikipedia.org`, `gamedevunchained.com`): $100k goal → $202,760 raised (4,583 backers); John Krajewski (*Vessel*, *Sim Cell*); ~30+ remote team; Unity + C#.
- **[S09]** U.S. Dept. of Education IES / SBIR (`ed.gov`, `sbir.gov`), Univ. of Illinois (`illinois.edu`), InfoToday: 2014 Phase I (~$149,833), 2015 Phase II (~$900,000), 2017 Phase I (~$149,152) grants & classroom partnership.
- **[S10]** U.S. Dept. of Education, *Fast Company* (Jessica Leber, Jun 21, 2016), *Frontiers in Psychology* (Fjællingsdal & Klöckner, 2019, `nih.gov`), Utrecht University (*Ecogames*, `uu.nl`): Games for Change Grand Prize (June 2016), UN Climate Summit, academic evaluations.
- **[S11]** Official Eco docs (`play.eco`, `eco-servers.org`): Eco Marketplace / Eco Credits cosmetic Blueprint rules, exact revenue-share cuts (≤20% Modders, 20% Streamers, ≤20% Citizens, 1% Ocean Cleanup, Host Cut), Educational Citizen Accounts (~$10 / 30 days).
- **[S12]** Official Eco Wiki (`wiki.play.eco`, `play.eco`): Nutrition (24h, 4 macros, 0.5×–2.0× balance, Taste ±20%, Cravings +10%), Housing tiers & industrial penalty, Collaboration Presets, Settlements/Annexation, Constitutions, Visual Law Editor, Currencies/Contracts/Work Parties, Culture.
- **[S13]** Official Eco Wiki & server guides (`wiki.play.eco`, `eco-servers.org`): Stockpiles, Cranes, 6 watercraft types & swimming exhaustion, Exhaustion playtime caps, Economy (`Y`), Web Graphs (`G`), Map Heatmaps (`M`), Computer Lab + 4 Lasers.
- **[S14]** Official Eco Wiki (`wiki.play.eco`): 30-day meteor, Air $CO_2$, global warming, Sea Level Rise, Tailings burial, species extinction.
- **[S15]** Strange Loop Games devblogs & Wiki (`steampowered.com`, `play.eco`): Art Director Milenko Tunjic, Audio Director Leonard Paul (Wwise), Composer Phill Aelony, Ecopedia architecture.
- **[S16]** SteamDB, SteamCharts, SteamSpy, Raijin (`steamdb.info`, `steamcharts.com`, `steamspy.com`, `raijin.gg`): peak 6,964 (Mar 11, 2018), ~300–900 typical daily peaks, ~14,195 reviews (~80.6%), unit/revenue brackets.
- **[S17]** VG Insights / Sensor Tower (`sensortower.com`, App `382310`): ~350,000 estimated paid units, ~$8.0M estimated gross, ~86.4h avg / ~17.8h median playtime.
- **[S18]** Fraser Brown, *Rock Paper Shotgun*, *"Premature Evaluation: Eco"*, Feb 20, 2018 (`rockpapershotgun.com`).
- **[S19]** Alice Bell, *Rock Paper Shotgun*, *"I played Eco and didn't want to save the world"*, Nov 13, 2018 (`rockpapershotgun.com`).
- **[S20]** Steve Hogarty, *Rock Paper Shotgun*, *"Eco review (early access)"*, Jan 21, 2020 (`rockpapershotgun.com`).
- **[S21]** Jeff Grubb, *GamesBeat*, *"Eco: We stopped the meteor, but we couldn't stop ourselves"*, Apr 3, 2018 & Top 14 of 2018, Dec 27, 2018 (`gamesbeat.com`).
- **[S22]** Ben Griggs, *Massively Overpowered* (Apr 7, 2021, `massivelyop.com`, independent written evaluation).
- **[S23]** `r/EcoGlobalSurvival` & Steam Community (`reddit.com`, `steamcommunity.com`, 2024–2025): Eco Marketplace / Eco Credits backlash and virtual-credit share controversy.
- **[S24]** Steam User Reviews & Reddit (`steamcommunity.com`, `reddit.com`): Week-1 server abandonment, FOMO burnout, Exhaustion debates, Update 10/11 friction, solo grind, political monopolies.
- **[S25]** Fraser Brown & Jeremy Peel, *PC Gamer* (Jul 4, 2025, `pcgamer.com` — Dean Hall & Brian Hicks *Eco* presidential race retrospective; earlier press context: Evan Lahti *PC Gamer* Aug 30, 2015, Jeffrey Matulef *Eurogamer* Jun/Aug 2015, *The Washington Post* Jun 9, 2015).
- **[S26]** Official Eco Server listings & hosting providers (`play.eco`, `g-portal.com`, `nitrado.net`, `shockbyte.com`): official rotational servers (*White Tiger*, *Coast Redwood*, *Sea Otter*, *Giant Panda*) & hosting ecosystem.
- **[S27]** Official Eco Modding Docs & GitHub (`docs.play.eco`, `github.com/StrangeLoopGames/EcoModKit`, `mod.io/g/eco`): server-side C# API, Roslyn runtime compilation, `.unity3d` server-to-client streaming, `/serverui` mod.io integration & governance.
- **[S28]** Server-host & community modding docs (`play.eco`, `shockbyte.com`, `winternode.com`, `nexorahost.com`): *Big Shovel*, *ESEC*, and Roslyn boot / Unity version / `.eco` save breakage limits.
- **[S29]** *RespawnHost*, *Eco-Servers*, & Steam Update 14.3 patch notes (`respawnhost.com`, `eco-servers.org`, `steampowered.com`, Dec 8, 2026): Update 14.3 **Settlement & Culture Rework** (custom **Boundary Markers** replacing circular radii, economic Culture rebalance curbing Dinner-Party/reputation dominance while making paintings on cultural properties meaningfully contribute with room-tier caps and `1.5×` *Master Artist* scaling, and plumbing/pipe-routing improvements).
- **[S30]** GameTyrant (editorial account), *GeekTyrant*, *"ECO Review: A Minecraft-Like Sandbox With A Purpose"* (Feb 13, 2018, `geektyrant.com`, independent written review).
- **[S31]** GitHub & `play.eco` community mod pages (`github.com`, `play.eco`): **Elixr Mods** (*Kye*, *EM Framework*, architecture/artistry packs) and **BunWulf** agricultural/biochemical/shop-boat collection.
