# Manor Lords — full-game research dossier (G162)

**Scope:** Slavic Magic and Hooded Horse's single-player medieval city-builder and real-time tactical battle game (*Manor Lords*, Steam App `1363080`, GOG, Epic Games Store, Microsoft Store, and PC Game Pass), covering Early Access launch (**April 26, 2024**) through late-2026 updates (stable Major Updates #5–#8: on-map AI towns, stone castles, Origins progression, plus **public beta branch `v0.8.117–0.8.126`**: Demesnes, Diplomacy treaties, and Foreign vs. Local trade refactor). Unreleased features (version 1.0, Xbox Series X/S console port, cavalry, heavy siege engines, and post-1.0 official mod support) are explicitly separated as unshipped targets. **Research date:** December 25, 2026. **Current pass:** Full R01–R15 + independent audit remediation + [October 13 economics, enjoyment, lore and creation amendment](../research-economics-engagement-and-creation.md); tracked in the [December 25 scoped ledger](../research-progress-openlegend-adjacent-2026-12-25.md). No firsthand gameplay, source-code audit, or private financial statement inspection is claimed.

*Manor Lords* is a generational benchmark for **making organic, grounded medieval settlements visually breathtaking and mechanically rooted in household livelihoods and physical logistics**. Rather than snapping rectilinear housing grids onto flat maps, players draw curving spline roads and freeform four-point **Burgage Plots** whose backyards scale vegetable gardens and apple orchards by drawn area or permanently convert peasant households into full-time artisans (blacksmiths, cobblers, brewers, bakers, tailors). Watching families physically walk roads, untether oxen to drag heavy logs, raise timber frames beam-by-beam, and muster into militia regiments—then dropping into ground-level third-person **Visit Mode**—drove **3.2 million+ wishlists** and **4 million copies sold** by August 2026. Equally instructive for Open Legend are its **scaling and Early Access realities**: a ~9-month 2025 update drought caused by solo-to-team delegation pains triggered a temporary "Mixed" Steam dip before disciplined 2025–2026 structural reworks (AI towns, castles, Origins, Demesnes) restored momentum.

This is desk research and design analysis, not a hands-on playtest or accepted Open Legend contract. Worked situations in §5 are explicitly constructed from documented rules.

---

## 1. Identity, version boundaries, and player promise (R01)

- **Developer & publisher:** Developed by **Slavic Magic** (founded and led by Polish solo creator **Grzegorz "Greg" Styczeń**, expanded cautiously post-launch into a small studio with specialist contractors) and published by **Hooded Horse** (CEO Tim Bender). [S08][S09][S10][S12]
- **Platforms, engine & pricing:** PC Early Access launched **April 26, 2024** on Steam (`App ID 1363080`), GOG, Epic Games Store, Microsoft Store, and day-one **PC Game Pass** ($39.99 USD base price, 25% launch discount to $29.99, localized regional pricing). Originally built in **Unreal Engine 4**, upgraded in September 2024 (**Patch `0.8.004`**) to **Unreal Engine 5** (Virtual Shadow Maps, lighting, and scalability). An Xbox Series X|S port and official version 1.0 remain unreleased as of late 2026. [S01][S02][S03][S19][S20]
- **Major delivered update boundaries (2024 → Late 2026):**
  - *Launch (`v0.7.972–0.7.975`, Apr–May 2024):* Core organic village builder, three scenarios (*Rise to Prosperity*, *Restoring the Peace*, *On the Edge*), off-map rival **Baron Hildebolt von Berenreute**, radial Development Tree, militia/retinue/mercenary battles. [S03][S16][S20]
  - *Patch `0.8.004` (Sept 2024) & Update 4 (`v0.8.024`, Jan 2025):* UE5 upgrade, **fishing ponds, Butcher artisan, Crossbows**, **river bridges**, **Stone Wells**, new maps (*Winding River*, *High Peaks*), and reworked ale/water tavern distribution. [S03][S16]
  - *2025 Drought → Major Update #5 (`v0.8.029–0.8.050`, Dec 2025):* Ended a ~9-month main-branch hiatus with **on-map AI Towns & rival lords** (*Duel* 1v1, *Fractured Realm* 4-lord FFA), **Stone Castles & Fortifications** (Quarry, Stonemason, Lime Kiln, Mortar, Level 2 castle walls/gates, unit wall placement, ladder climbing), and the **Origins** progression rework replacing the radial Development Tree. [S04][S07][S21]
  - *Major Updates #6–#8 (stable, Mar–Aug 2026) & Late-2026 Public Beta Branch (`v0.8.117–0.8.126`):* Stable updates added family-based military progression, large-city pathfinding/memory overhaul, *Wide Valley* map, and Cider & Cows; the late-2026 **public beta branch (`v0.8.117–0.8.126`)** tests **Demesnes** (Lord-owned extraction outposts), **Diplomacy rework** (treaties, alliances, trade agreements), **Foreign vs. Local Trade split** (~200% baseline foreign import tariffs at Trading Posts vs. local Pack Stations), Town Walls & Gates, *Jura* map, field-harvested Dyes, Rural Foundations perks, Fishmonger, and Dunghills/fertilizer. [S03][S05][S06][S07]
- **The player promise:** Rule a late-14th-century Franconian fief as a medieval lord—drawing organic winding lanes and burgage homesteads, nurturing seasonal farms and household artisans, managing peasant needs and oxen supply chains, walking your own village streets in third-person **Visit Mode**, and mustering local townsfolk, elite retinues, and mercenaries when rival lords or bandits contest your claims. Styczeń explicitly framed expectations nine days pre-launch: *"Manor Lords is not a Total War competitor. It's a citybuilder with battles."* [S08][S10][S14]
- **First session vs. established play:**
  - *First session:* Protecting starting supplies from rain, building a Logging Camp, Granary, Storehouse, and first Hitching Post for your single ox, sketching curving burgage plots with generous vegetable backyards, ensuring winter firewood and well access, and surviving the first winter without Approval collapsing. [S17][S22]
  - *Established play:* Upgrading Level 2–3 burgage districts with specialized blacksmiths, cobblers, tailors, brewers, and bakeries; managing dual currencies (Regional Wealth vs. personal Treasury) and King's Tax; operating multi-region Demesnes and Pack Station trade; building stone castles and town walls; negotiating treaties or contesting battle circles against rival AI lords. [S04][S05][S17][S23]

---

## 2. Player actions and major mechanics (R02)

### Gridless roads, Burgage Plots, and backyard specialization

- **Spline urbanism:** Players place curved roads freely across hills and streams, then draw custom **four-point polygons** for **Burgage Plots**; the engine organically subdivides lots with curved fences, yards, and optional double-family housing extensions. [S08][S17]
- **Plot-size-sensitive backyards:** Yard geometry has direct mechanical consequences. **Vegetable Gardens** and **Apple Orchards** scale food output proportionally with drawn backyard area, whereas **Chicken Coops** (eggs/feathers) and **Goat Sheds** (hides) produce fixed yields regardless of yard size—rewarding observant spatial town-planning rather than identical cookie-cutter blocks. Later updates expanded animal husbandry with pigs, sheep, and cows. [S03][S17][S18]
- **Three-tier Burgage progression:**
  - *Level 1 → Level 2:* Requires timber, Well water, Level 1 Wooden Church, Fuel stall, **2+ distinct Food types** at market, and **1+ basic Clothing type** (leather, linen, or yarn). Level 2+ plots begin passively generating **Regional Wealth**. [S17][S22]
  - *Level 2 → Level 3:* Adds expanded multi-group food variety, higher-tier clothing/shoes (using field-harvested Dyes in late-2026 builds), upgraded church/services, and a **Tavern supplied with Ale**. [S05][S22]
- **Artisan household conversion:** Upgrading a Level 2/3 backyard into a specialized workshop (**Blacksmith, Armorer, Bowyer, Joiner, Tailor, Cobbler, Brewery, Butcher, Bakery, Fishmonger**) **permanently converts that family** out of general labor into full-time specialist artisans—creating a crisp economic tradeoff between raw workforce size and high-value craft output. [S03][S06][S17][S18]

### Physical household labor, oxen bottlenecks, and market distribution

- **Household-unit assignment:** Families (husband, wife, son/children) are assigned as whole units to Logging Camps, Sawpits, Granaries, Storehouses, Mines, Farms, or left unassigned to build and haul. Individuals physically walk from home to workplace, fell trees, guide oxen, plow strips, and staff market stalls—meaning physical layout and distances genuinely alter economic throughput. [S17][S22]
- **Oxen & Hitching Posts:** Heavy timber logs cannot be hauled by humans alone; **oxen** (kept at free Hitching Posts or upgraded Small Stables) drag every log to construction sites and Sawpits. Without an assigned ox-handler family, workers waste hours walking over to fetch and return the ox, making oxen capacity one of the game's signature early bottlenecks. [S22]
- **Marketplaces & Approval:** Granary and Storehouse families open **Market Stalls** (Food, Fuel, Clothing) in designated Marketplace polygons. Supply coverage, variety, church/tavern access, homelessness, and tax rates govern **Approval**, which directly controls monthly immigration and militia combat morale. [S17][S22][S23]

### Agriculture, Origins/Policies, Demesnes, and Diplomacy

- **Three-field farming & seasons:** Players paint irregular field polygons and manage historical **three-field crop rotation** (emmer wheat, barley, flax, fallow recovery, plus late-2026 Dunghills/fertilizer and Dyes), navigating strict autumn plowing/sowing/harvest windows and seasonal weather. [S05][S07][S14]
- **Origins, Perks & Policies:** Major Update #5 (Dec 2025) replaced the launch radial Development Tree with historically rooted **Origins** chosen at Small Village (5 plots)—such as *Bamberg Smallholders, Of the Vogtland, Woodwright Journeymen, Regensburg Guildsmen, Smiths of Passau,* and *Born of the Alps*—offering asymmetric strengths and drawbacks, expanded in late 2026 with structured perk categories (*Rural Foundations*). **Manor Policies** enact realm-wide tradeoffs (e.g., *Hunting Grounds*: 2× wild-game breeding at −50% crop yields; *Strict Fasting*: skip every 5th meal at an Approval penalty). [S07][S18]
- **Demesnes & Diplomacy (Late 2026):** **Demesnes** let the Lord spend personal Treasury to run raw-extraction outposts via Worker Camps without managing resident approval or regional wealth. On-map AI lords (added Dec 2025) interact via **treaties, alliances, import/export agreements, and correspondence** (`v0.8.126`). [S04][S05]

### Real-time tactical combat and fortifications

- **Three-tier armies:**
  1. **Militia** (Spear Militia, Footmen/Swordsmen, Archers, Crossbowmen): Recruited straight from town families and armed with locally forged weapons/armor; battlefield deaths permanently shrink civilian labor! [S03][S23]
  2. **Retinue:** Elite professional bodyguards unlocked by constructing the **Manor**; individually customizable armor/weapons; zero civilian labor drain. [S23]
  3. **Mercenaries:** Hired from a shared map pool using personal **Treasury**—buying mercenaries early actively denies them to rival AI lords. [S23]
- **Battlefield simulation:** Units track **Stamina/Fatigue** (sprinting, heavy gear, aggressive stances degrade combat stats), **Morale** (town Approval, home-region bonus, flanking, casualties; broken units rout), **elevation/terrain**, and toggleable **Stances** (*Shieldwall/Stand Your Ground*, *Balanced*, *Push Forward*). Contested Baron claims enforce a designated **battle circle**. Late-2025/2026 updates added **Stone Castles, Town Walls, Castle Gates, wall-mounted troops, and ladder climbing** (while cavalry and heavy siege engines like trebuchets remain unshipped). [S04][S05][S19][S23]
- **Explicit mechanical absences:** **Strictly single-player** (no co-op or multiplayer), no first-person combat or direct RPG crafting/conversation as an avatar (Visit Mode is observation-only), no magic/fantasy elements, no full dynastic family intrigue/traits simulation (unlike *Crusader Kings III* or *Norland*), and no official Steam Workshop mod support prior to 1.0. [S14][S19][S27]

---

## 3. Items, entities, and composition (R03)

- **Physical commodity chains:** Timber logs (ox-hauled) → Planks (Sawpit) → Wooden Parts / Shields / Spears / Bows; Iron Ore → Iron Slabs (Bloomery) → Tools, Sidearms, Polearms, Mail, Plate (Blacksmith/Armorer); Barley → Malt → Ale (Malthouse → Brewery → Tavern); Wheat → Flour → Bread (Windmill → Communal Oven / Level 2+ Bakery); Hides → Leather → Shoes (Tannery → Cobbler); Flax → Linen / Wool → Yarn + Dyes → Cloaks/Fine Clothing (Weaver → Tailor); Rough Stone → Dressed Stone + Lime Kiln Mortar → Stone Castles (Dec 2025+). [S04][S05][S17][S18]
- **Food & fuel diversity as functional tiers:** Goods are not fungible calories—plots require *distinct food categories* (berries, meat/fish, vegetables, eggs, bread, apples/cider) and distinct clothing/fuel types (firewood vs. higher-efficiency charcoal) to unlock higher residential tiers and Approval. [S03][S06][S22]
- **Armament supply:** Equipping a 36-man Spear Militia requires actually producing and storing 36 spears and 36 large shields (and optional gambesons/helmets/mail) inside town stockpiles before families equip them at muster—directly linking backyard artisan specialization to military readiness. [S17][S23]

---

## 4. Progression, fictional economy, time, and replay loops (R04)

### Fictional economy as gameplay

- **Dual-currency separation (Regional Wealth vs. Treasury):** One of *Manor Lords*' sharpest economic designs separates **public Regional Wealth** (owned by the townsfolk of a specific region; earned via Level 2+ plots and exports; spent on backyard extensions, livestock, and imports) from the Lord's **personal Treasury** (filled via taxing Regional Wealth—which hurts Approval!—or clearing bandit camps; spent on mercenaries, Retinue armor, founding new regions/Demesnes, and paying the Crown's **Royal Tax / King's Tax**). [S05][S17]
- **Foreign vs. Local Trade Refactor (`v0.8.126`):** Launch-era Trading Posts handled generic off-map trade while Pack Stations ran coinless inter-regional mule barter. Late-2026 updates sharply separated **Foreign off-map Trade** (Trading Posts, stripping raw goods and imposing steep ~200% baseline import tariffs) from **Local on-map Trade** (Pack Stations trading across player regions and allied AI towns via treaties)—making regional specialization and diplomacy far more consequential. [S05][S17]
- **Separation from monetization:** Pure buy-to-play premium game ($39.99 USD base, regional pricing, PC Game Pass inclusion) with zero microtransactions, zero paid DLCs during Early Access, and free major updates #1–#8+. [S01][S12][S19]

### Time, loss, rebuilding, and return loops

- **Seasonal rhythm & winter campaigning:** Because harvest labor is sacred in autumn and spring, experienced players deliberately schedule military marches against bandits or rival claims in **winter** when fields lie dormant—a deeply authentic historical cadence. [S23]
- **Loss & recovery:** Losing a militia battle depletes adult male town workers, slowing logging, farming, and stall staffing for months; losing your last territory or failing Approval collapses the run, returning the player to a fresh map/scenario or earlier save.
- **Why players return vs. stop:** New maps (*Winding River*, *High Peaks*, *Wide Valley*, *Jura*), asymmetric **Origins**, scenarios (*Duel*, *Fractured Realm*, *On the Edge*), and major EA reworks drive repeat restarts. Conversely, many launch and mid-EA players stopped once a town solved food, ale, and militia loops because late-game diplomacy, megacity pacing, and siege depth remained incomplete during Early Access. [S04][S05][S21]

---

## 5. Worked interactions and concrete situations (R05)

*All seven situations below are explicitly constructed from documented rules (distinguishing launch and late-2026 builds); they are not firsthand play logs.*

1. **Drawing oversized vegetable backyards vs. compact animal plots**
   - *Intention:* Solve winter food scarcity for a rapidly growing Year 1 hamlet before establishing grain fields.
   - *Conditions:* Early spring; limited timber and Regional Wealth; irregular curved road along a stream.
   - *Actions:* Draw two deep, wide double-family burgage polygons along the road outskirts for **Vegetable Gardens** (whose yields scale directly with yard area) while drawing tight, narrow plots near the center for **Chicken Coops** and **Goat Sheds** (fixed output regardless of yard size).
   - *Interaction:* Spatial polygon geometry directly alters agricultural output; assigning the vegetable-plot families to low-travel jobs lets them tend large backyard gardens while still contributing to town labor.
   - *Result → Next decision:* Steady vegetable + egg + hide streams satisfy Level 2 burgage food and clothing variety without waiting for Year 2 wheat harvests.
   - *Limitation/counterexample:* Making a vegetable yard *too* gigantic overwhelms a single household's plowing/harvesting time, leaving beds half-tended if the family is also assigned to distant logging. [S17][S22]

2. **Clearing an oxen timber bottleneck during rapid expansion**
   - *Intention:* Construct a Wooden Church, Tannery, and four burgage plots before the first snow.
   - *Conditions:* One starting ox at a Hitching Post; 30 felled logs sitting at the Logging Camp; construction sites stalled at 0 timber delivered.
   - *Actions:* Spend Regional Wealth to import a second ox, place a second free Hitching Post (or plank-upgraded Small Stable) near the Logging Camp, and assign a dedicated ox-handler family.
   - *Interaction:* Physical log hauling strictly requires oxen; adding a second ox and dedicated handler eliminates workers wasting hours walking back and forth to untether one overworked animal.
   - *Result → Next decision:* Timber arrives smoothly, completing the church before winter and lifting Approval above 50% to attract new immigrant families.
   - *Limitation/counterexample:* If the player builds too far from the Logging Camp without clearing nearby Hitching Post access, even two oxen crawl across mud and delay shelter construction. [S22]

3. **Permanently converting a Level 2 household into a Blacksmith vs. Cobbler**
   - *Intention:* Arm a Spear Militia while keeping town Approval high enough for Level 3 upgrades.
   - *Conditions:* Rich iron deposit mined into slabs; Level 2 burgage plot ready for an artisan workshop; limited total families.
   - *Actions:* Convert one Level 2 plot into a **Blacksmith** (producing spears from iron slabs + planks, or sidearms from iron slabs) and another into a **Cobbler** (converting leather into shoes for Level 3 clothing demands), permanently removing both families from general labor.
   - *Interaction:* Artisan specialization creates high-value weapons and finished goods while shrinking the flexible labor pool available for harvest and hauling.
   - *Result → Next decision:* Town supplies its own spears (avoiding ~200% foreign import tariffs in `v0.8.126`) while Cobbler shoes unlock Level 3 burgage upgrades and higher Regional Wealth.
   - *Limitation/counterexample:* Converting too many households to artisans early starves Granaries, Woodcutters, and Farms of seasonal workers, collapsing food supply. [S05][S17][S18]

4. **Taxing Regional Wealth to hire mercenaries before Baron Hildebolt**
   - *Intention:* Deny the shared mercenary pool to Baron Hildebolt before contesting a rich iron territory.
   - *Conditions:* High Regional Wealth from Level 2–3 exports, empty personal Treasury, Approval sitting at 72%.
   - *Actions:* Raise Manor tax rates temporarily to siphon Regional Wealth into personal Treasury (accepting a controlled Approval drop), clear a nearby bandit camp for bonus Treasury, and hire the available mercenary archer/infantry companies on the first day of the month.
   - *Interaction:* Dual-currency tension forces balancing civic Approval against military liquidity, while the shared mercenary market turns timing into strategic denial.
   - *Result → Next decision:* March into the contested battle circle during winter (protecting warm-weather farm labor) with mercenaries absorbing initial shock so town militia families survive.
   - *Limitation/counterexample:* Over-taxing pushes Approval under 50%, halting immigration and tanking militia combat morale right before battle. [S17][S23]

5. **Tactical stamina, elevation, and Shieldwall discipline in a battle circle**
   - *Intention:* Defeat a numerically superior rival lord's force contesting a hilltop claim.
   - *Conditions:* Spear Militia, Crossbowmen (Patch `0.8.004`), and Manor Retinue facing an advancing enemy column.
   - *Actions:* March uphill at walking pace (not sprinting, preserving Stamina), hold the ridge crest, toggle Spear Militia to **Stand Your Ground / Shieldwall** to absorb the uphill enemy charge, flank with fresh Retinue, and fire downhill bolts—staying strictly inside the contested battle circle.
   - *Interaction:* Fatigue management + downhill elevation advantage + Shieldwall defense + flanking Morale shock shatter enemy cohesion without reckless casualties.
   - *Result → Next decision:* Enemy routs; player claims the region and can establish a Treasury-funded **Demesne** extraction outpost (`v0.8.126`) for iron or salt.
   - *Limitation/counterexample:* Sprinting units into combat drains Stamina before contact, causing even well-armored militia to fold rapidly; stepping outside the battle circle hands the AI reinforcement advantage. [S03][S05][S23]

6. **Stone castle fortification & Local Pack Station trade under treaties (2025–2026)**
   - *Intention:* Defend a border town against an on-map AI rival in *Fractured Realm* while sourcing scarce dyes and barley.
   - *Conditions:* Major Update #5+ / `v0.8.126`; Quarry, Stonemason, and Lime Kiln producing Dressed Stone and Mortar; friendly AI neighbor across the valley.
   - *Actions:* Erect upgraded Level 2 stone walls and gates manned by Crossbowmen (countering enemy ladder climbs), sign a diplomatic trade treaty with the friendly AI lord, and route **Pack Stations** locally instead of paying ~200% Foreign Trading Post tariffs.
   - *Interaction:* Multi-stage stone masonry + fortified defensive geometry + diplomatic treaties + local trade economics combine into a cohesive medieval regional sandbox.
   - *Result → Next decision:* Border town holds securely while locally bartered barley feeds the Tavern for Level 3 burgage growth.
   - *Limitation/counterexample:* Without heavy siege engines (still WIP as of late 2026), fortified castle assaults rely primarily on ladders, gates, and wall-mounted missile duels rather than full trebuchet breaches. [S04][S05][S19]

7. **Marketplace stall and granary distribution tangle (counterexample)**
   - *Intention:* Upgrade ten burgage plots to Level 3 in a sprawling 150-family town.
   - *Conditions:* Granaries full of bread, berries, meat, and ale sitting in the Tavern—yet outer burgage plots intermittently lose Food or Ale icons.
   - *Actions:* Build extra Granaries and Marketplaces, reassign haulers, and inspect stall worker walking routes.
   - *Interaction:* Because physical families haul supplies from production buildings → Granaries/Storehouses → Market Stalls → burgage plots/Taverns, poorly placed storage or pathfinding/distribution quirks cause sporadic supply flickers even during surplus.
   - *Result → Next decision:* Cluster Granaries tightly beside Marketplaces and limit which stalls store high-volume goods—a recurring friction point that prompted multiple 2025–2026 market/ale reworks.
   - *Limitation/counterexample:* Demonstrates how physical-agent logistics feel wondrous at 20 families yet become opaque and finicky to diagnose in megacities without clear bottleneck visualization. [S03][S07][S21][S22]

---

## 6. People, AI, social systems, and multiplayer (R06)

- **Physical households, not individual RPG biographies:** Peasant families are deeply legible as visual, physical town inhabitants—walking paths, hauling logs with oxen, building frames timber-by-timber, farming strips, drinking at the tavern, and marching to war as militia. However, they do **not** have individual conversational agency, interpersonal memories, romantic plots, or independent political factions; their social state is expressed collectively via **Approval**, household assignment, and militia morale. [S17][S22][S23]
- **Rival AI lords (launch vs. late 2026):** Launch featured only off-map Baron Hildebolt sending diplomatic letters and contesting claims; Major Update #5 (Dec 2025) and `v0.8.126` (late 2026) introduced **physical on-map AI towns** that construct settlements, field armies, and engage in treaties, alliances, and local trade pacts. [S04][S05]
- **Multiplayer boundary:** Strictly **single-player**; no co-op or competitive multiplayer exists. [S19]

---

## 7. Art, audio, interface, and feel (R07)

- **Photogrammetric medieval authenticity:** Built with extensive photogrammetry, motion-captured animations, and UE5 lighting/Virtual Shadow Maps (upgraded Sept 2024), *Manor Lords* achieves an extraordinary grounded European late-14th-century look—muddy cart ruts, half-timbered Franconian plaster walls, swaying golden wheat strips, swirling snowstorms, and frame-by-frame timber construction. [S08][S14]
- **Third-person Visit Mode:** Dropping from god-camera management straight onto the dirt streets as a walking lord lets players experience the human scale of their own curved lanes, artisans, and burgage gardens—a huge driver of emotional attachment and viral social clips. [S08][S14]
- **Period-researched soundtrack:** Composed by **Pressure Cooker Studios (Elben Schutte and Daniel Caleb)** using 12th–14th-century musical research, authentic instruments (**lute, vielle**), period specialists, and live orchestra/vocals recorded at **AIR Studios in London**, deliberately avoiding modern cinematic pop rhythms. [S14][S15]
- **UI & readability tradeoffs:** Critics (*Windows Central*, *Eurogamer*) and players praised clean, atmospheric minimalism and intuitive burgage drawing, while criticizing opaque explanations for marketplace distribution, trade tariffs, and approval breakdowns during Early Access. [S21][S31][S33]

---

## 8. Story, narrative, and historical grounding (R08)

*Spoiler scope note: Historical medieval sandbox with no authored linear story campaign or plot spoilers; setting premise and rival-lord framing follow.*

- **No authored story campaign—historical verisimilitude as world identity:** *Manor Lords* has no linear narrative cutscenes or lore cosmology. Instead, its world is deeply anchored in **late-14th-century Franconia** (Holy Roman Empire / southern Germany): three-field crop rotation, burgage-lot feudal urbanism, medieval taxation (King's Tax), and culturally rooted **Origins** invoking historical regions and guilds (*Bamberg Smallholders, Regensburg Guildsmen, Smiths of Passau, Of the Vogtland, Born of the Alps*). [S07][S14]
- **Lightly fictionalized framing:** Figures like rival **Baron Hildebolt von Berenreute** and diplomatic correspondence letters provide medieval flavor and emergent rivalry without constraining sandbox geography to rigid historical events. [S05][S14][S20]
- **How setting connects to play:** Historical materiality *is* the gameplay—why oxen haul timber, why fields lie fallow, why winter is campaigning season, and why militia casualties bleed your actual town workforce. [S14][S22][S23]

---

## 9. Production and development (R09)

- **7-year solo-led marathon:** Polish developer **Grzegorz "Greg" Styczeń** began building *Manor Lords* around **2017**, funding pre-publisher development via **Patreon** and an **Epic MegaGrant** while acting as sole designer/lead programmer/creative director supplemented by hired freelancers (music, 3D assets, animation/mocap, QA). [S08][S10]
- **Post-launch scaling lesson (the 2025 growing-pains drought):** After launching to 1M+ day-one copies, both Styczeń and Hooded Horse CEO Tim Bender consciously refused to bloat Slavic Magic overnight into a 50-person studio to protect design cohesion. Even with cautious hiring, attempting parallel delegation across major reworks (AI towns, progression, stone castles) led to internal friction and a **~9-month 2025 main-branch update gap**—which Styczeń candidly admitted *"didn't work out as planned"* before regrouping with tighter scope and Hooded Horse communication support, culminating in steady Major Updates #5–#8 and `v0.8.126` across late 2025–2026. [S04][S05][S09][S21]

---

## 10. Marketing, distribution, promotion, and virality (R10)

- **Visual-first virality & Steam Next Fest:** Stunning organic road/burgage-drawing gifs, Visit Mode street walks, and a viral **Steam Next Fest demo** propelled *Manor Lords* to **2 million wishlists by January 2024** and **3.2 million+ wishlists** pre-launch—#1 on Steam worldwide. [S08][S11]
- **Masterclass in expectation management:** Nine days before Early Access (April 17, 2024), Styczeń posted *"A Few Words from the Developer Before Launch"* explicitly deflating unrealistic *Total War* expectations (*"not a Total War competitor. It's a citybuilder with battles"*), directly protecting launch goodwill. [S10]
- **Hooded Horse publishing strategy:** CEO Tim Bender withheld announcing a single USD price pre-launch to thwart gray-market key scammers and prevent panic in lower-income regions receiving localized regional pricing; combined with day-one **PC Game Pass** placement, GOG/Epic distribution, and anti-crunch/developer-favorable terms (publicly advocating 65% developer splits without predatory 100% recoup traps), the launch became an industry case study. [S11][S12]

---

## 11. Commercial and participation context (R11)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *Manor Lords* Early Access PC base game across Steam (`App ID 1363080`), GOG, Epic Games Store, Microsoft Store, and PC Game Pass (day-one inclusion). No paid DLCs; console port still unreleased. |
| **Measurement period** | Launch day (April 26–27, 2024) through **August 27, 2026** (4M copies milestone); early-months Steam gross revenue confirmed by Hooded Horse CEO Tim Bender in 2024. |
| **Metric and currency** | Paid copies sold (publisher-disclosed across PC storefronts; note: August 27, 2026 announcement references copies sold across Steam/GOG/Epic/MS Store/PC Game Pass context—exact Game Pass buyout vs. direct unit split undisclosed); gross Steam revenue (USD). |
| **Reported results** | **3.2M+ pre-launch Steam wishlists**; **173,178 peak concurrent Steam players** (genre record); **1M copies** in ~24 hours (Apr 27, 2024); **2M copies** in under 3 weeks (May 16, 2024); **2.5M** (late 2024/early 2025); **3M copies** (Feb 7, 2025); **4M copies** announced **August 27, 2026**. Hooded Horse CEO confirmed **>$60M gross revenue on Steam alone** within its first few months. [S01][S11][S12][S13] |
| **Estimated revenue** | *High-confidence early Steam floor:* **$60M+ gross** confirmed by publisher in early 2024 (at ~2M+ units). *Lifetime worldwide gross consumer spending (through Aug 2026, 4M copies at $39.99 base / $29.99 launch / ~35% sales / regional pricing):* multiplying 4M units by an illustrative weighted realized price of $22 (low) / $26 (base) / $30 (high) yields **~$88M (low) / ~$104M (base) / ~$120M (high) gross consumer spending** across PC storefronts (excluding undisclosed PC Game Pass licensing fee; before ~30% storefront fees, taxes, refunds, and Hooded Horse split). Net profit is undisclosed. [S01][S11][S12][S13] |
| **Method and assumptions** | Anchors directly on Tim Bender's disclosed $60M+ early Steam gross (implying ~$26–$28 weighted realized Steam price across the first ~2.1–2.3M copies!) and extends prudently across the confirmed 4M milestone accounting for deeper 35% discounts and regional pricing over 2025–2026. |
| **Confidence and uncertainty** | **Very high confidence** on mega-hit $100M+-class gross scale and complete financial security; **moderate uncertainty** on exact Game Pass contract value, exact post-2024 realized price mix, and exact Slavic Magic vs. Hooded Horse net receipts. |
| **Costs and sustainability** | Seven years of ultra-lean solo-led + freelancer development funded by Patreon and an Epic MegaGrant followed by cautious small-studio expansion; zero persistent MMO server bills. Even after storefront cuts and publisher split, Slavic Magic enjoys extraordinary financial runway for years of post-launch development toward 1.0 and beyond. [S08][S09][S12] |
| **Judgment** | **Historic generational indie commercial triumph** for both developer and publisher—validating authentic medieval worldbuilding, high visual craftsmanship, transparent anti-overhype communication, and developer-friendly indie publishing. |

### Economic explanation

*Manor Lords* achieved a once-in-a-decade ~$100M+ indie breakout through five compounding forces: (1) **instant visual & mechanical legibility in 5-second clips** (drawing curved burgage plots and walking down bustling medieval lanes in Visit Mode sold the fantasy immediately); (2) **massive pent-up demand** for grounded historical medieval city-builders with real-time battles (without grand-strategy spreadsheet intimidation or AAA DLC bloat); (3) **a viral playable Next Fest demo** converting curiosity into 3.2M+ wishlists; (4) **disciplined expectation-setting** ("citybuilder with battles, not Total War") and smart localized pricing via Hooded Horse; and (5) **zero live-server operating drag**, turning $100M+ gross on a lean Polish studio overhead into near-unmatched ROI. Crucially, its 2025 update drought also proves that **massive launch revenue cannot instantaneously buy parallel software velocity** without organizational growing pains. [S08][S09][S10][S12][S21]

---

## 12. Reception, reviews, and player feedback (R12)

### Substantive written editorial reviews (5 verified named EA reviews + ongoing GamesRadar+ coverage)

| Source / edition | What worked for the critic | What resisted or disappointed |
| --- | --- | --- |
| **Leana Hafer, *IGN* (Apr 24, 2024; EA; 7/10)** [S25] | Praised gorgeous visuals, immersive sound design, intuitive early economy, and cozy organic hamlet-building. | Called it an *"extremely Early Access-feeling Early Access game"* resembling a proof-of-concept; cited thin endgame challenge and lightly tested RTS battles; advised cautious buyers to wait. |
| **Robert Purchese, *Eurogamer* (Apr 24, 2024; EA, unscored)** [S31] | Celebrated extraordinary confidence for a solo-led project, compelling daily medieval survival rhythm, and organic plot/road layout tools. | Noted that the pastoral idyll clearly lacked major structural pieces needed to feel complete. |
| **Nic Reuben, *Rock Paper Shotgun* (Apr 24, 2024; EA, unscored)** [S32] | Praised deep atmospheric immersion and grounded portrayal of granular medieval labor and toil. | Found long-term progression goals and surrounding systems raw and unfinished at EA launch. |
| **Ian Boudreau, *PCGamesN* (Apr 24, 2024; EA, unscored)** [S26] | Called it *"one of the most charming city-building games I've ever played,"* lauding organic visuals and street-level atmosphere. | Highlighted clearly incomplete trade, diplomacy, and larger real-time combat loops. |
| **Brendan Lowry, *Windows Central* (Apr 24, 2024; EA, unscored)** [S33] | Hailed it as *"the most addictive city-builder game I've ever played,"* praising solo craftsmanship, tight early progression, and engaging tactical battles. | Noted confusing/opaque UI explanations in places and minor Early Access bugs. |

*(Additional verified press recognition: **GamesRadar+** staff including Jasmine Gould-Wilson [Apr 2024] and Evergreen Editor Heather Wald highlighted Manor Lords as a premier city-builder [S34]; **PC Gamer** named it **Best City Builder of 2024** [S28]; and it received two nominations at **The Game Awards 2024**—Best Debut Indie & Best Sim/Strategy—plus DevGAMM Lisbon's Grand Prize [S24].)*

### Direct Steam player testimony (2024–Late 2026)

*Steam surface snapshot:* Holds a **"Very Positive"** overall rating (~**83%–86% positive**) across **~94,900–95,000 total Steam reviews** as of late 2026. [S01][S19]

- **Sentiment arc:** Acclaimed at April 2024 launch; dropped into **"Mixed" recent reviews** during mid-to-late 2025 amid the ~9-month main-branch update silence and anxieties over slow pacing; rebounded across late 2025–2026 as Major Updates #5–#8 and `v0.8.126` delivered stone castles, on-map AI towns, diplomacy treaties, and major pathfinding/megacity fixes. [S21]
- **What players love:** Unrivaled medieval visual atmosphere and photogrammetry; genius of curved roads and yard-scaling burgage backyards; joy of watching physical peasant families haul timber with oxen and build houses frame-by-frame; third-person **Visit Mode**; and Styczeń's candid accountability. [S08][S14][S21]
- **What negative/mixed players criticize:** Slow Early Access update cadence (especially 2025's silence) and distant 1.0 timeline; repetitive late-game once core survival and town needs stabilize; finicky market-stall, granary, and pathfinding bottlenecks; small per-region militia caps; and long waits for cavalry/sieges. [S21][S22]

### Why play is enjoyable, compelling, repetitive, or abandoned

- **Why the first 20 hours are magical:** Goal (*keep families fed and warm while growing a picturesque Franconian village*) → tactile organic sketching of curved roads and burgage yards → watching real families and oxen bring timber and gardens to life → rewarding sensory payoff (walking your own town in Visit Mode to lute/vielle music).
- **Where engagement stalls:** Once early scarcity is mastered, players hit either logistical debugging friction (opaque market/granary supply flickers) or Early Access scope boundaries (waiting for deeper diplomacy, sieges, and multi-region endgame progression). [S21][S22]

---

## 13. Creation, modding, and R15 investigation (R15)

**R15 Applicability Gate: YES — active unofficial PC modding scene despite zero official SDK/Workshop (assessed December 25, 2026).** Slavic Magic and Hooded Horse have explicitly deferred official modding tools and Steam Workshop until after version 1.0; nevertheless, **Nexus Mods** (`nexusmods.com/manorlords`) hosts **~370–400+ mods** (`1,768` files) with **1,362,657 total downloads (929,456 unique downloads)** and **13,056 endorsements**, proving strong sustained community creation and demand. [S27][S29]

### 1. Three-level creation distinction & platform vs. creator boundary

- **Level 1 — Native play/building:** Freeform curved roads, custom polygon burgage plots, modular stone castles/walls, and custom scenario/map rules. [S04][S17]
- **Level 2 — Asset/data `.pak` mods (unofficial):** Texture, skin, balance, and table overrides placed inside `Content/Paks/~mods`. [S27]
- **Level 3 — Script/runtime hooking (unofficial):** **ML-UE4SS Mod Loader** (`dwmapi.dll` in `ManorLords/Binaries/Win64`) executing Lua/C++ script mods in `ue4ss/Mods` (plus shared utilities like *ML Toolbox* and *Mod Configuration Menu*). [S27][S30]

| Platform / engine provides (*Manor Lords*) | Mod creator must supply |
| --- | --- |
| Unreal Engine 5 runtime (upgraded from UE4 in Sept 2024) & rich settlement data tables | Unofficial **ML-UE4SS Mod Loader** (`dwmapi.dll`) and reverse-engineered UE5 hooks |
| Frequent Early Access balance/structural patches | Constant offset re-patching across UE4→UE5 and Major Updates #5–#8 (`v0.8.126`) |
| Native scenario settings | Utility UIs (*MCM*, *ML Toolbox*), shared custom-building frameworks, and Nexus distribution |

### 2. Representative mods, workflows, governance, incentives, and transfer limits

- **Representative community work (R15.3):** ***ML-UE4SS Mod Loader*** by **Psiae** (~74k unique / 140k+ total downloads alone; foundational UE5 hooking dependency); ***Increased Garrison Limit*** by **YinjiD** (expanding Garrison Tower/Retinue caps); ***Sandbox World Toolbox*** (live node/biome/fertility editing, region ownership, unlocking hidden buildings); ***Fertility / MaxFertility*** & ***3x Farming Speed***; ***ML Toolbox*** & ***Mod Configuration Menu (MCM)***; and shared custom-building frameworks preventing `.pak` table overwrites. [S27][S30]
- **Mod vs. compatibility patch vs. collection & constructed workflows (R15.2):** Individual `.pak` overrides modify single data tables; shared framework plugins (`ML-UE4SS`, `MCM`) and compatibility merges prevent conflicting table edits; and **Nexus/Vortex collections** group vetted version-pinned modlists. *Novice path:* Drop a `.pak` swap into `Content/Paks/~mods` (or deploy a Vortex collection) to adjust retinue caps or skins. *Expert path:* Install Psiae's *ML-UE4SS Mod Loader* (`dwmapi.dll`) into `ManorLords/Binaries/Win64`, reverse-engineer UE5 object offsets to write Lua hooks under `ue4ss/Mods`, test locally across seasonal turnover and battle musters, and re-verify offsets on every Slavic Magic patch; mod authors and framework maintainers (*Psiae*) own plugin bug reports while Slavic Magic owns base UE5 defects. [S27][S30]
- **Durability & failure mode (R15.4):** Rapid Early Access rewrites—especially the Sept 2024 UE4→UE5 jump and late-2025/2026 Origins/Trade/Demesne overhauls—repeatedly break UE4SS scripts and modded saves, and removing building- or retinue-altering mods mid-save can strand invalid objects or crash reload—illustrating why Slavic Magic withheld official mod API promises until 1.0 stability. [S27]
- **Distribution governance, permissions & IP boundaries (R15.5):** Distributed primarily on **Nexus Mods** (with a secondary CurseForge mirror), governed by platform malware scanning for `dwmapi.dll`/C++ binaries, author-selected redistribution permissions, dependency attribution rules (requiring users to fetch `ML-UE4SS` from Psiae's original page rather than bundling), and standard third-party IP takedown rules. [S27][S29]
- **Creator incentives & unpaid production (R15.6):** All mods are free to download and sustained by **unpaid volunteer authors** motivated by QoL tuning, retinue-limit relief, and sandbox tooling; optional Nexus Donation Points / external Ko-fi support remain modest while authors absorb patch-breakage maintenance without studio support. [S27][S29]
- **Open Legend transfer (R15.7):** Confirms massive player appetite for sandbox world-tuning tools (*Sandbox World Toolbox*) while reinforcing Open Legend's policy against native binary DLL hooks ([AGENTS.md](../../../../AGENTS.md#boundaries)) and premature legacy-save guarantees during active development ([Development save policy](../../../../AGENTS.md#development-save-policy)).

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *Manor Lords* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Spatial geometry = functional capability** (curved plots where yard area directly scales garden yields; physical oxen log-hauling) | Make physical camp/settlement layout matter naturally—where shelters, gardens, storage, and paths sit in space shapes real work and survival without artificial grid snapping | Avoid opaque multi-hop market/granary supply logic where surplus resources still fail to reach nearby homes without readable diagnostics | [Editable shelters](../../../../docs/worlds/base/editable-shelters.md) · [Landscape](../../../../docs/worlds/base/landscape.md) |
| **Dual-currency & household-labor tradeoffs** (Regional Wealth vs. Lord Treasury; militia losses hurting civilian workforce; artisan conversion) | Tie economic, institutional, and defensive choices to real human capacity—when willing residents choose to fight or specialize, their absence carries real opportunity costs back at camp | Do not turn an individual-focused authored RPG into a purely top-down god-camera management simulator | [Cooperation](../../../../docs/features/goals-and-intentions/cooperation.md) · [Continuing communities (proposed DG17)](../../../../docs/worlds/base/continuing-communities.md) · [Shared equipment and institutions (proposed DG32)](../../../../docs/worlds/base/shared-equipment-and-institutions.md) |
| **Third-person Visit Mode + grounded historical presentation** (walking your own lived-in streets to period acoustic music) | Reinforces Open Legend's core UE5 ground-level embodiment: seeing real people work, haul, build, and gather at human eye level creates unforgettable emotional attachment and showcase value | Visual authenticity alone cannot sustain long sessions if individual NPCs remain non-conversational workers without remembered lives | [Unreal player](../../../../docs/features/unreal-player/README.md) · [Showcasing the game](../../../06-marketing/showcasing-the-game.md) |
| **Honest anti-overhype communication + playable Next Fest demo** ("citybuilder with battles, not Total War" → 3.2M wishlists, 4M sales) | Setting exact expectations before launch while letting a focused, visually distinctive playable demo speak for itself builds durable goodwill even through imperfect EA phases | Do not allow sudden parallel scope expansion to create nine-month silent droughts without visible progress milestones | [Indie launch playbook](../../indie-launch-commercials/execution-playbook.md) |
| **Period-authentic acoustic score** (lute/vielle, avoiding modern time signatures) | Supports grounded, non-generic musical identity for Open Legend's bundled world that elevates quiet everyday craft as much as combat | Match production investment proportionally to studio stage rather than committing to London orchestral sessions prematurely | [Audio research](../../../../docs/research/audio/README.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (Slavic Magic / Hooded Horse, Steam `1363080`, Apr 26, 2024 EA, UE4→UE5, Patch `0.8.004` through late-2026 `v0.8.126`, explicit unshipped boundaries) |
| **R02** | §2 (gridless spline roads, area-scaling vs. fixed burgage backyards, Level 1–3 upgrades, permanent artisan conversion, oxen logistics, market stalls/Approval, three-field farming, Origins/Policies, Demesnes, Diplomacy, 3-tier military & fortifications, absences) |
| **R03** | §3 (commodity chains, multi-category food/clothing tiers, physical armament stockpiling for militia musters) |
| **R04** | §4 (Regional Wealth vs. Treasury, King's Tax, Foreign ~200% tariff vs. Local Pack Station trade split, winter campaigning, B2P model, replay/stall analysis) |
| **R05** | §5 (7 labeled constructed cross-system situations including yard-area scaling, oxen bottleneck, artisan conversion, mercenary denial, battle-circle stamina/elevation, stone castles/treaties, and marketplace supply tangle) |
| **R06** | §6 (physical household workers vs. individual RPG boundary, off-map Baron → Dec 2025 on-map AI towns & treaties, strict single-player scope) |
| **R07** | §7 (photogrammetry & UE5 Virtual Shadow Maps, third-person Visit Mode, Pressure Cooker Studios / Elben Schutte & Daniel Caleb period OST, UI legibility tradeoffs) |
| **R08** | §8 (late-14th-century Franconia historical grounding, lightly fictionalized Baron Hildebolt & regional Origins, material culture as gameplay) |
| **R09** | §9 (Greg Styczeń 7-year Patreon/Epic MegaGrant marathon, cautious post-launch expansion, 2025 delegation growing pains & recovery) |
| **R10** | §10 (viral Next Fest demo → 3.2M+ wishlists, April 17, 2024 anti-overhype letter, Hooded Horse regional pricing & developer-friendly terms, PC Game Pass) |
| **R11** | §11 (October 13 commercial table: 1M day-one → 4M Aug 2026, $60M+ early Steam gross disclosed, $88M–$120M bounded lifetime gross model, lean studio ROI) |
| **R12** | §12 (5 verified named written EA reviews — IGN, Eurogamer, RPS, PCGamesN, Windows Central — plus GamesRadar+ coverage, TGA/PC Gamer awards, ~95k Steam review arc & 2025 Mixed dip → 2026 rebound) |
| **R13** | §14 (Open Legend transfer table mapped to existing owners) |
| **R14** | §15 (coverage map, reading routes, one-to-one annotated source registry `[S01]`–`[S34]` & retrieval boundary) |
| **R15** | §13 (affirmative PC modding gate despite no official SDK, Nexus Mods 1.36M downloads / 370–400+ mods, Psiae's ML-UE4SS & `.pak` stack, workflows, governance/incentives, EA breakage limits) |

### Reading routes

- **Fast route (5 minutes):** §1 (2024→late-2026 evolution), §5 (situations 1, 4, and 7), §11 ($100M+ solo-led commercial economics), and §14 (Open Legend lessons).
- **Urbanism & logistics deep dive:** §§2–4 (burgage polygon scaling, oxen hauling, Regional Wealth vs. Treasury, and Foreign vs. Local trade split).

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary:* Retrieved via grounded web search summaries and indexed excerpts on December 25, 2026; exact redirect-resolved canonical URLs and full unexcerpted page bodies were not directly fetched outside the search sandbox, and no firsthand gameplay was performed.

- **[S01]** SteamDB / SteamCharts / IsThereAnyDeal (`steamdb.info`, `steamcharts.com`, `isthereanydeal.com`): App ID `1363080`, $39.99 base price, ~94k–95k Steam reviews (~83–86% Very Positive), all-time peak `173,178`.
- **[S02]** Steam Store / Simulation Daily (`steampowered.com`, `simulationdaily.com`): April 26, 2024 PC Early Access launch and multi-storefront rollout.
- **[S03]** SteamDB / Steam News / Manor Lords Wiki (`steamdb.info`, `steampowered.com`, `fandom.com`): 2024–2026 patch history (`v0.7.972–0.7.975`, Sept 2024 Patch `0.8.004` UE5/fishing/butchers/crossbows, Jan 2025 Update 4 `v0.8.024` bridges/wells/ale, Major Updates #6–#8 Mar–Aug 2026).
- **[S04]** Steam Official Patch Notes (`steampowered.com`): Major Update #5 (`v0.8.029–0.8.050`, Dec 2025) — on-map AI towns (*Duel*, *Fractured Realm*), stone castles, mortar/quarry/stonemason, wall unit placement & ladders.
- **[S05]** Steam Official Beta Notes (`v0.8.126`, late 2026) / Simulation Daily (`steampowered.com`, `simulationdaily.com`): Demesnes, Diplomacy treaties/alliances, Foreign (~200% tariff) vs. Local Pack Station trade split, Town Walls/Gates, *Jura* map, field-harvested Dyes.
- **[S06]** PatchBot / SteamDB (`patchbot.io`, `steamdb.info`): `v0.8.117–0.8.126` Rural Foundations perks, Fishmonger, Dunghills/fertilizer, charcoal/firewood rules.
- **[S07]** Steam Community / TheSixthAxis / Manor Lords Guide (`steampowered.com`, `steamcommunity.com`, `thesixthaxis.com`, `manorlordsguide.com`): 2025–2026 Origins rework (*Bamberg Smallholders, Of the Vogtland, Woodwright Journeymen, Regensburg Guildsmen, Smiths of Passau, Born of the Alps*), market stall reworks, crop rotation.
- **[S08]** Epic Games / Unreal Engine Spotlight / GamesRadar+ / GamePressure (`epicgames.com`, `unrealengine.com`, `gamesradar.com`, `gamepressure.com`): Greg Styczeń's ~7-year development from ~2017, Patreon + Epic MegaGrant, photogrammetry/mocap, UE5 Virtual Shadow Maps, Next Fest demo, third-person Visit Mode.
- **[S09]** PCGamesN / Game Developer / GamingBolt / Steam Community (`pcgamesn.com`, `gamedeveloper.com`, `gamingbolt.com`, `steamcommunity.com`): cautious small-team scaling, Hooded Horse anti-hypergrowth stance, 2025 delegation restructuring & communications pivot.
- **[S10]** Steam Pre-Launch Post (Apr 17, 2024) / Wikipedia / PC Gamer / GameLeap (`steampowered.com`, `wikipedia.org`, `pcgamer.com`, `gameleap.com`): Greg Styczeń's *"A Few Words from the Developer Before Launch"* ("not a Total War competitor. It's a citybuilder with battles"); solo-led + freelancers.
- **[S11]** Games Press / Game Developer / IGN / GamesRadar+ / PC Gamer (`gamespress.com`, `gamedeveloper.com`, `ign.com`, `gamesradar.com`, `pcgamer.com`): 2M→3.2M+ wishlists, 1M day-one, 2.5M, 4M copies announced Aug 27, 2026.
- **[S12]** Game World Observer / IGN / GameSpot / GamesIndustry.biz / GamesRadar+ (`gameworldobserver.com`, `ign.com`, `gamespot.com`, `gamesindustry.biz`, `gamesradar.com`): Tim Bender confirming **$60M+ Steam gross** in early months; regional pricing & scam prevention; anti-crunch, anti-recoup/65% developer-split publishing model.
- **[S13]** VGChartz / IGN / Games Press / Game Developer (`vgchartz.com`, `ign.com`, `gamespress.com`, `gamedeveloper.com`): exact sales milestone dates — 1M (Apr 27, 2024), 2M (May 16, 2024), 3M (Feb 7, 2025), 4M (Aug 27, 2026).
- **[S14]** Pressure Cooker Studios / Forbes / Epic Games / History Medieval (`pressurecookerstudios.co.za`, `forbes.com`, `epicgames.com`, `historymedieval.com`): late-14th-century Franconia, three-field rotation, Visit Mode, 12th–14th-century music research & AIR Studios London recording.
- **[S15]** VGMdb / Apple Music / Pressure Cooker Studios (`vgmdb.net`, `apple.com`, `pressurecookerstudios.co.za`): composers **Elben Schutte** & **Daniel Caleb** (Daniel Caleb Matthee).
- **[S16]** Eurogamer / IGN / GamesRadar+ / Steam (`eurogamer.net`, `ign.com`, `gamesradar.com`, `steampowered.com`): launch scenarios and maps.
- **[S17]** IGN / Manor Lords Wiki / iGameMag (`ign.com`, `fandom.com`, `igamemag.com`): burgage yard scaling, artisan conversion, Regional Wealth vs. Treasury, Royal Tax, Pack Stations.
- **[S18]** Escapist Magazine / Manor Lords Wiki / Manor Lords Guide (`escapistmagazine.com`, `fandom.com`, `manorlordsguide.com`): Manor Policies (*Hunting Grounds*, *Strict Fasting*) and Level 2/3 Artisan roster.
- **[S19]** IGN / Rock Paper Shotgun / Simulation Daily / Windows Central / Raijin.gg / Gamalytic (`ign.com`, `rockpapershotgun.com`, `simulationdaily.com`, `windowscentral.com`, `raijin.gg`, `gamalytic.com`): single-player scope, cavalry/siege WIP, PC Game Pass status, ~95k Steam reviews, unreleased Xbox console port.
- **[S20]** GameSpot / Steam Community (`gamespot.com`, `steamcommunity.com`): 25% launch discount ($29.99) and Baron **Hildebolt von Berenreute**.
- **[S21]** PCGamesN / Steam Community / SteamDB (`pcgamesn.com`, `steamcommunity.com`, `steamdb.info`): 2025 ~9-month drought, candid delegation admission, Steam "Mixed" recent dip, supply/pathfinding/pacing complaints, and 2025–2026 rebound.
- **[S22]** IGN / GameSpot / GameSkinny / Manor Lords Guide (`ign.com`, `gamespot.com`, `gameskinny.com`, `manorlordsguide.com`): oxen/Hitching Post log hauling, household roles, Granary/Storehouse market stalls, Level 1→2→3 requirements.
- **[S23]** GameSpot / Rock Paper Shotgun / Steam Guides (`gamespot.com`, `rockpapershotgun.com`, `steamcommunity.com`): Militia/Retinue/Mercenaries, stamina/morale/elevation/stances, Baron battle-circle rules, mercenary denial, winter campaigning.
- **[S24]** Games Press / The Game Awards (`gamespress.com`, late 2024): The Game Awards 2024 double nominations, Golden Joystick 2024, DevGAMM Lisbon Grand Prize.
- **[S25]** Leana Hafer, *IGN*, *Manor Lords Early Access Review* (Apr 24, 2024, **7/10**, `ign.com`, independent written review).
- **[S26]** Ian Boudreau, *PCGamesN*, *Manor Lords Early Access review / impressions* (Apr 24, 2024, unscored, `pcgamesn.com`, independent written review).
- **[S27]** Steam Community Modding Guide & Nexus Mods (`steamcommunity.com`, `nexusmods.com`): post-1.0 official mod deferral, UE4SS (`dwmapi.dll`) & `.pak` (`~mods`), EA breakage risks, Nexus/CurseForge governance.
- **[S28]** *PC Gamer* (`pcgamer.com`, Dec 2024): *Manor Lords* awarded Best City Builder of 2024.
- **[S29]** Nexus Mods Statistics (`nexusmods.com/manorlords`): `~370–400+` mods, `1,768` files, `1,362,657` total downloads, `929,456` unique downloads, `13,056` endorsements.
- **[S30]** Nexus Mods listings (`nexusmods.com`): ***ML-UE4SS Mod Loader*** by **Psiae** (~74k unique / 140k+ downloads), ***Increased Garrison Limit*** by **YinjiD**, *Sandbox World Toolbox*, *Fertility/MaxFertility*, *ML Toolbox*, *Mod Configuration Menu (MCM)*.
- **[S31]** Robert Purchese, *Eurogamer*, *Manor Lords Early Access review / impressions* (Apr 24, 2024, unscored, `eurogamer.net`, independent written review).
- **[S32]** Nic Reuben, *Rock Paper Shotgun*, *Manor Lords Early Access review* (Apr 24, 2024, unscored, `rockpapershotgun.com`, independent written review).
- **[S33]** Brendan Lowry, *Windows Central*, *Manor Lords Early Access impressions* (Apr 24, 2024, unscored, `windowscentral.com`, independent written review).
- **[S34]** Jasmine Gould-Wilson & Heather Wald, *GamesRadar+* (`gamesradar.com`, Apr 2024 launch coverage & ongoing city-builder roundups).
