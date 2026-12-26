# Wartales — Game Research Dossier (G212)

[Library](../README.md) · [Roster](../research-roster.md) · [Requirements](../research-requirements.md) · [Run ledger](../research-progress-openlegend-adjacent-2026-12-25.md)

---

## 1. Identity, versions, and scope (R01)

- **Title:** *Wartales* (Steam App ID `1527950`) `[S01]`
- **Developer & Publisher:** **Shiro Games** (independent studio in Bordeaux, France; co-founded by **Nicolas Cannasse** [CEO, creator of Haxe & Motion Twin co-founder] and **Sébastien Vidal**; creators of *Northgard*, *Evoland*, and *Dune: Spice Wars*), published under Shiro's own publishing label **Shiro Unlimited** `[S02][S04]`
- **Engine & Tech Stack:** **Heaps.io** (open-source/in-house cross-platform 2D/3D engine authored by CEO Nicolas Cannasse) written in **Haxe** compiled via the **HashLink VM** (JIT or native C compilation for smooth 60 FPS across PC and consoles) `[S04]`
- **Platforms (Verified — No PlayStation Port):** **Windows PC (Steam [$34.99 USD base], GOG)**, **Nintendo Switch** (September 2023), and **Xbox One / Xbox Series X|S / Xbox Game Pass**. *(No PlayStation 4 or PlayStation 5 version exists as of December 25, 2026.)* `[S01][S04][S15]`
- **Release & Complete 2021–Late 2026 Expansion Timeline (9 Paid DLCs):**
  - **December 1, 2021:** Steam Early Access launch `[S01]`.
  - **April 12, 2023:** Version **1.0** full release `[S01][S11]`.
  - **December 2023 — *Pirates of Belerion*:** First major regional expansion (ocean sailing, naval navigation, island factions, Pugilist class) `[S01]`.
  - **April 2024 — *Contract: The Tavern Opens!*:** Sandbox business DLC letting mercenary companies build, staff, and run their own tavern `[S01]`.
  - **August 26, 2024 — *Contract: The Pits*:** Paid underground arena combat DLC (Steam PC; October 28, 2024 Xbox), introducing lethal puzzle-trap gladiatorial bouts `[S01][S03]`.
  - **November 2024:** Officially surpassed **1,000,000+ copies sold on Steam** `[S08]`.
  - **December 10, 2024 — *The Skelmar Invasion*:** Second major expansion (war-torn county of Ormance, siege battles, rebel recruitment, Crossbowman class) `[S01]`.
  - **April 2025 — *Contract: The Beast Hunt*:** Mist-covered Brigga region, tracking mechanics, *Huntsman* profession, ghost packs, recurring monster hunt `[S03]`.
  - **September 2025 — *Contract: The Fief*:** Major sandbox leap allowing warbands to **claim, rebuild, and govern their own medieval fiefdom** out of lawless ruins `[S03]`.
  - **December 2025 — *The Curse of Rigel*:** Major regional expansion in the Alazar mountains and corrupted county of Rigel (*The Weald*, Thaumaturge class) `[S03]`.
  - **2026 Additions:** ***Contract: Fires in the Capital*** (April 2026), ***Community Update 7 / The Lair*** (September 7, 2026; open beta August 5, 2026), and ***Knights of Fardensa*** expansion (December 9, 2026 — 9th paid DLC, adding mounted *Horseman* Mastery combat) `[S03]`.
- **Scope Boundary:** Covers *Wartales* from Early Access through late-2026 expansions (*Fief*, *Curse of Rigel*, *Knights of Fardensa*), spotlighting its camp-survival economy, tactical combat, companion relationships, and lean-overhead, self-published mid-sized indie business model.

---

## 2. Core mechanics and design absences (R02)

*Wartales* marries **open-world medieval mercenary survival** (wages, food, fatigue, morale, camp management, trade, fiefs, taverns) with **grid-based turn-based tactical combat**—positioned as a more accessible, richly presented 3D peer to *Battle Brothers* and *Mount & Blade* `[S05][S10]`.

### Core Systems
1. **Turn-Based Tactical Combat (Valor Points, Engagement & Capture):**
   - Battles use **alternating free-order activation** (players choose *which* unacted mercenary acts next rather than rigid initiative queues), creating tactical combo sequencing across terrain hazards and flanking positions `[S05]`.
   - **Armor vs. Health & Melee Engagement:** Characters have separate repairable **Armor** and **Health** pools; striking an adjacent foe triggers **Melee Engagement**, locking both combatants face-to-face so attempting to move away provokes a free opportunity attack (making shield tanks and spear walls physically decisive) `[S05]`.
   - **Shared Valor Points (VP):** Special class abilities spend a company-wide **Valor Point** pool regenerated through camp rests and class-specific tactical triggers (e.g., ending adjacent to allies, killing engaged targets, or flanking) `[S05]`.
   - **Live Capture:** Weakened human outlaws and wild animals (wolves, boars, bears, ponies) can be captured alive mid-battle using chains or rope to ransom at prisons, assign to camp labor, or tame into combat companions `[S05]`.
2. **Physical Camp Simulator (Food, Wages, Fatigue & Morale):**
   - Traveling the overland map drains **Fatigue**, forcing the warband to pitch a **physical interactive camp** populated with craftable stations (tents, cooking pots, drying racks, strategy tables, workbenches, hitching posts) `[S05]`.
   - Every rest consumes **Food** and triggers periodic **Wage** payouts in **Krowns**; falling short on food or pay tanks **Happiness / Morale**, leading to misery, desertion, or mutiny `[S05]`.
3. **Companions, Animals, Prisoners & Emergent Relationships:**
   - Warbands grow from four scrappy sellswords into large companies blending **9 base human classes** (**Swordsman, Archer, Ranger, Brute, Spearman, Warrior, Pugilist** [Dec 2023], **Crossbowman** [Dec 2024], and **Thaumaturge** [Dec 2025]) plus specialized **Mastery Classes** (**Horseman** mounted lance combat [Dec 2026] and **Lycanthrope**), **captured prisoners**, and **tamed animals** `[S01][S03][S05]`.
   - **Relationship Web:** Companions form friendships, romances, or bitter rivalries organically through **camp sleeping proximity**, fighting side-by-side, healing each other, and camp event choices—yielding concrete tactical combat buffs or penalties `[S05][S10]`.
4. **Ten+ Practical Professions:**
   - Every mercenary adopts a real camp trade (**Cook, Tinkerer, Blacksmith, Alchemist, Scholar, Thief, Angler, Miner, Woodcutter, Bard**, plus *Huntsman* in *Beast Hunt*), unlocking crafting tiers, passive stat boosts, and interactive camp minigames `[S03][S05]`.
5. **Open-World Contracts, Crime, Trade & Expansion Businesses:**
   - Players pick regional contracts, haul regional commodities along trade roads, delve ancient tombs (via Scholar decryption), rob merchants (raising Suspicion/Guard pursuit), and—through 2023–2025 DLCs—operate **sailboats (*Belerion*)**, a **player-run Tavern**, and a **buildable Fiefdom (*The Fief*)** `[S01][S03][S05]`.
6. **Seamless 4-Player Online Co-op:**
   - Up to four friends roam the same region (able to split briefly across nearby map points), divide mercenary rosters under individual control, share camp upkeep, and coordinate turn-based battles together `[S05]`.

### Explicit Design Absences
- **No chosen-one central plot or voiced cinematic companions:** Deliberately eschews *Baldur's Gate 3* / *Divinity* authored companion monologues in favor of emergent sandbox warband stories (*PC Gamer*: *"surprisingly capable story engine"*) `[S10]`.
- **No high-fantasy spellcasting:** Grounded, gritty low-fantasy world of steel, mud, plague, and subtle eldritch ruins (`Ancients` / `The Weald`) `[S03][S05]`.
- **No freeform first-person action or autonomous AI-simulated townsfolk:** Towns are stylized node interiors (inns, smithies, markets, prisons) anchoring contracts and regional storylines `[S05]`.

---

## 3. Items, entities, and systemic composition (R03)

| System Layer | Representative Entities & Items | Systemic Coupling |
| --- | --- | --- |
| **Tactical Combat** | **Valor Points**, repairable Armor vs. Health, Melee Engagement locking, Chains/Rope (live capture), 9 base weapon classes + Mastery Classes `[S01][S03][S05]` | Turns positioning, armor-repair raw materials, and camp Valor regeneration into tight operational logistics between fights. |
| **Camp & Logistics** | **Krowns** (wages), Food rations/cooked dishes, Fatigue meter, **Happiness/Morale**, Pack Ponies, Tents, Cooking Pot, Workbench, Drying Rack `[S05]` | Forces every extra fighter, bear, or prisoner recruited to earn their keep—scaling logistical overhead alongside tactical strength. |
| **Roster & Professions** | 9 base human classes (incl. Pugilist, Crossbowman, Thaumaturge) + Mastery Classes (Horseman, Lycanthrope), Tamed Wolves/Boars/Bears, Prisoners, **Camp Professions** (Cook, Blacksmith, Tinkerer, Alchemist, Scholar, Thief, Miner, Angler, Huntsman) `[S01][S03][S05]` | Guarantees that every warrior holds both a battlefield identity and an essential domestic camp responsibility. |
| **Relationships & Regional Assets** | Proximity-driven Friendships / Romances / Rivalries, Emergent Traits, Trade Goods, Naval Ships (*Belerion*), Player **Tavern**, Buildable **Fiefdom** (*The Fief*) `[S01][S03][S05][S10]` | Progresses players organically from starving vagabonds into landed tavern-owners, sea captains, and regional warlords. |

---

## 4. Fictional economy, progression, time, and loss (R04)

- **The Mercenary Burn-Rate Treadmill & Trade Loops:** Every rest cycle drains Food and Krown wages—making early-game survival genuinely tense as players balance contract risk, armor repair raw materials, and troop size (a slow early grind noted by *PC Gamer*) `[S05][S10]`. Expanding pack-pony carrying capacity unlocks profitable **inter-county trade-post arbitrage** (buying regional specialties like Tiltren wood/silver or Cortia gems and hauling them across borders) alongside optional paid-DLC late-game Krown sinks: the player-run **Tavern** (*Contract: The Tavern Opens!*, Apr 2024) and buildable **Fiefdom** (*Contract: The Fief*, Sep 2025) `[S01][S03][S05]`.
- **Business-Model Separation:** Distinct from the in-world Krown and camp-upkeep economy, *Wartales* uses a straightforward **$34.99 USD** buy-to-play base price plus **9 optional paid expansions and Contract DLCs** (with zero microtransactions, zero real-money Krown sales, and zero cash shop) `[S01][S03][S08]`.
- **Scaling, Loss, Rebuilding & Return Loops:** Campaign setup separates exploration scaling—**Region-Locked** (classic static-threat counties akin to *Gothic II*) vs. **Adaptive** (matching enemy warband size to troop headcount)—from loss rules: **Free Save** (reload freely) vs. **Ironman / Limited Save** (single rolling save enforcing permanent consequences for tactical permadeath, crippled injuries, or ruined companies) `[S05][S10]`. Heavy battlefield losses force warbands to limp back to towns, cure injuries, recruit green tavern replacements, and re-train professions—while nine modular expansions/Contracts and contrasting Region-Locked vs. Adaptive rulesets pull veterans back across multi-year campaigns `[S01][S03][S05]`.

---

## 5. Worked cross-system gameplay situations (R05)

*All six situations below are constructed from verified systems documentation, reviews, and DLC mechanics; they are not firsthand play logs.*

### Situation 1: Campfire Positioning Forging Battlefield Synergy
- **Intention:** Strengthen combat reliability between a fragile Archer and a frontline Brute `[S05]`.
- **Conditions:** Company pitches camp after a grueling swamp march; Fatigue is high and morale sits near neutral `[S05]`.
- **Actions:** Player assigns the Archer as **Cook** preparing hearty regional stew (raising Happiness), places the Archer's bedroll next to the Brute's tent inside the physical camp layout, and resolves a campfire dilemma in both fighters' favor `[S05]`.
- **Interaction:** Camp proximity and shared combat kills trigger a **Best Friends** bond—granting critical combat bonuses whenever they stand adjacent or cover each other on the battlefield `[S05][S10]`.
- **Result:** Spatial camp layout directly produces lasting social and tactical chemistry `[S05]`.
- **Next decision:** Keep both mercenaries alive—knowing permadeath would shatter the survivor's morale `[S05]`.

### Situation 2: Wage Crunch Forcing Moral Compromise
- **Intention:** Pay 320 Krowns in overdue troop wages before Happiness plunges into desertion `[S05]`.
- **Conditions:** Back-to-back ambush wounds drained medicine and repair parts; nearest town bounties pay too little `[S05]`.
- **Actions:** Player either uses their **Thief** mercenary to pick locks and steal high-value goods from town shops/chests—or directly ambushes a traveling merchant caravan on the road in tactical combat—spiking local **Suspicion** and drawing Guard patrols; alternatively, captures weakened bandits alive in chains mid-battle to haul to the local prison for bounty Krowns `[S05]`.
- **Interaction:** Economic necessity pushes ostensibly honorable players into desperate highway robbery or bounty-hunting compromises—generating unscripted grimdark storytelling `[S05][S10]`.
- **Result:** Troop gets paid and fed, while wanted-poster Suspicion reshapes which roads remain safe to travel `[S05]`.
- **Next decision:** Assign the **Thief** to the **Camp Chest** over several rests (or visit a Black Market fence) to launder stolen goods, or move across the county border until Guard heat cools `[S05]`.

### Situation 3: Transitioning from Wandering Warband to Tavern-Keeper & Fief Lord (2024–2025 DLCs)
- **Intention:** Establish passive revenue to offset a bloated 18-fighter-plus-bears wage bill `[S01][S03]`.
- **Conditions:** Company unlocks *Contract: The Tavern Opens!* (2024) and *Contract: The Fief* (2025) `[S01][S03]`.
- **Actions:** Player retires an aging veteran to manage the company's **Tavern** (brewing specialties, hiring bouncers, spreading rumors) while investing spoils into clearing and fortifying a ruined domain in *The Fief* `[S01][S03]`.
- **Interaction:** Domestic tavern income and fief infrastructure subsidize military campaigns, seamlessly widening *Wartales* from wandering skirmish RPG into medieval estate management `[S01][S03]`.
- **Result:** Late-game money gains real architectural and civic weight `[S01][S03]`.
- **Next decision:** Recruit Crossbowmen and march north into *The Skelmar Invasion* or *The Curse of Rigel* `[S01][S03]`.

### Situation 4: Four-Player Co-op Tactical Split
- **Intention:** Run a cooperative weekend campaign with three friends `[S05]`.
- **Conditions:** Four players divide a 12-person mercenary company (3 fighters each) across the same regional map `[S05]`.
- **Actions:** One friend shops for food and repairs armor in town while another scouts a nearby timber mill; when bandits ambush, all four seamlessly drop into shared turn-based combat managing Valor Points and melee engagement locks across their assigned warriors `[S05]`.
- **Interaction:** Shared wages, pooled camp food, and coordinated flanking turn solitary tactical RPG play into lively voice-chat strategy `[S05]`.
- **Result:** High cooperative replayability without requiring MMO server infrastructure `[S05]`.
- **Next decision:** Vote on regional faction dilemmas that permanently alter county leadership `[S05]`.

### Situation 5 (Failure / Counterexample): The Large-Troop Combat Slog & Early-Game Backtracking
- **Intention:** Build a massive 25-unit mercenary army (with bears, wolves, and ponies) for epic medieval battles `[S05][S10]`.
- **Conditions:** Under Adaptive scaling, enemy warbands expand dynamically to match player roster count `[S05]`.
- **Actions:** Player recruits heavily without realizing turn duration scales quadratically with headcount `[S05][S10]`.
- **Interaction:** Routine roadside skirmishes balloon into 40-minute 25-vs-25 turn-based slogs, compounding *PC Gamer*'s critique of slow early wage grinding and overland backtracking `[S10][S17]`.
- **Result:** Veteran players deliberately cap active squads around 8–12 tightly optimized specialists (or switch to Region-Locked mode) to keep pacing crisp `[S10]`.
- **Next decision:** Important Open Legend pacing lesson: larger group sizes require hierarchical delegation or crisp tempo control, never linear per-unit tedium.

### Situation 6 (Limitation / Counterexample): Character Depth Ceiling Without Dialogue or Autonomous Town Life
- **Intention:** Converse deeply with a beloved mercenary companion about their past or negotiate dynamically with a suspicious town mayor.
- **Conditions:** *Wartales*' companions are procedurally generated silhouettes shaped by traits, profession icons, and brief text popups rather than authored personalities or AI minds `[S10]`.
- **Actions:** Player seeks rich character banter comparable to *Baldur's Gate 3* or *Divinity* (*PC Gamer*'s explicit contrast) `[S10]`.
- **Interaction:** While emergent moments (like a brute befriending a pony) shine brightly, mercenaries never hold genuine conversations, and townsfolk wait passively inside static menus `[S05][S10]`.
- **Result:** Confirms how far lightweight relationship mechanics go—and exactly where Open Legend's autonomous, conversing, memory-bearing characters can leap past it `[S10]`.
- **Next decision:** Combine *Wartales*' physical camp logistics and proximity-forged bonds with Open Legend's genuine living dialogue and town simulation.

---

## 6. People, AI, social dynamics, and multiplayer topology (R06)

- **Mercenary Micro-Society:** The warband itself *is* the social simulation—camp bedroll placement, shared meals, wages, combat rescues, prisoner custody, and animal companions drive emergent bonds and rivalries `[S05][S10]`.
- **4-Player Peer Co-op:** Seamless shared-region campaign co-op letting players split control of squads without needing dedicated persistent MMO servers `[S05]`.
- **External World NPCs:** Static regional questgivers, county faction lords, guards, and merchants—effective political backdrops for regional conflicts rather than independently simulated townspeople `[S05]`.

---

## 7. Art direction, audio, UI, and game feel (R07)

- **Grim Low-Fantasy Presentation:** Rendered smoothly at 60 FPS on PC via **Heaps.io / Haxe**, featuring muted muddy roads, foggy pine forests, plague-scarred villages, rain-slicked cobbles, and weighty medieval armor—hiding a *"colorful, deeply engaging inner life behind a grim, muted exterior"* (*PC Gamer*) `[S04][S10]`. *(By contrast, the September 2023 Nintendo Switch port drew harsh criticism from *Nintendo World Report* and *Games Freezer* for sluggish menus, long loads, and frame stutters `[S15][S16]`.)*
- **Music & Audio:** Official score composed by **Camille Schoell** and Shiro Games Audio Lead **Pierre Galibert**, pairing sombre medieval strings, tavern lute themes, and crisp steel-on-shield combat audio `[S06]`.
- **Tactile Camp & Crafting Feel:** Interactive profession minigames (blacksmith hammering, mining rhythm, lockpicking, cooking recipes) and draggable camp placement give logistics physical charm rather than pure spreadsheet clicks `[S05]`.

---

## 8. Lore, worldbuilding, and narrative structure (R08)

*(Contains setting and regional political spoilers for the post-plague Edoran Empire, Alazar, Belerion, and Rigel.)*

- **Low-Fantasy Post-Plague Continent:** Set roughly a century after a devastating plague shattered the **Edoran Empire**, fracturing the land into desperate autonomous counties torn between **refugee crises** (Tiltren), Edoranian civil-war lords (Arthes), plague-ridden marshlands (Ludern), ruthless **Inquisition** purges vs. expansionist **Alazar** scholars (Drombach), **Gosenberg** mercantile intrigues, and opportunistic warlords `[S05][S07]`.
- **Regional Story Arcs & The Ancients:** Rather than one linear chosen-one epic, each county presents a self-contained gritty political conflict where players pick sides (shaping regional fate) across *Pirates of Belerion* archipelagos, *Skelmar* sieges in Ormance, and the creeping eldritch corruption of *The Weald* in *The Curse of Rigel*—layered over mysterious subterranean tombs left by a vanished precursor civilization (**the Ancients**) decoded by Scholar mercenaries `[S01][S03][S05][S07]`.

---

## 9. Production history, team, technology, and pivots (R09)

- **Bordeaux Mid-Sized Indie Mastery:** Built by **Shiro Games** (co-founded by **Nicolas Cannasse** and **Sébastien Vidal**, Bordeaux, France) and published via **Shiro Unlimited**, using a compact core team balanced alongside *Northgard* and *Dune: Spice Wars* `[S02][S04]`.
- **Proprietary *Heaps.io* Advantage:** Leveraging Cannasse's own Haxe/**Heaps.io** engine + HashLink VM enabled clean PC/Switch/Xbox shipping and a dependable DLC cadence—shipping **9 paid expansions and Contract DLCs across 2023–2026** (*Pirates of Belerion, The Tavern Opens, The Pits, Skelmar Invasion, Beast Hunt, The Fief, Curse of Rigel, Fires in the Capital, Knights of Fardensa*) without AAA engine bloat `[S01][S03][S04]`.

---

## 10. Marketing, distribution, and virality (R10)

- **Disciplined Early Access → 1.0 → Modular DLC Engine:** Built organic RPG word-of-mouth through 16 months of Early Access (Dec 2021 – Apr 2023), surged to **~35,879 peak concurrent Steam players** at 1.0 launch, expanded onto **Nintendo Switch** (Sep 2023) and **Xbox One / Xbox Series X|S / Game Pass**, crossed **1M+ Steam copies in November 2024**, and sustained multi-year revenue via alternating big regional expansions and playful sandbox "Contract" DLCs (taverns, arena pits, hunting, fiefdoms) `[S01][S03][S08]`.

---

## 11. Commercial outcomes and economic analysis (R11 — Oct 13 Amendment)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *Wartales* (Shiro Games / Shiro Unlimited; Steam App ID `1527950` [$34.99 USD base], GOG, Nintendo Switch, Xbox One / Xbox Series X\|S & Game Pass; **no PlayStation version**): Buy-to-play base game plus **9 paid expansions and Contract DLCs** (*Belerion*, *Tavern*, *The Pits*, *Skelmar*, *Beast Hunt*, *Fief*, *Curse of Rigel*, *Fires in the Capital*, *Knights of Fardensa*). `[S01][S03][S08]` |
| **Measurement period** | December 1, 2021 Steam Early Access through April 12, 2023 1.0, November 2024 1M-copy milestone, and December 25, 2026 multi-DLC tail. `[S01][S08]` |
| **Metric and currency** | Official Steam unit milestone (copies, Nov 2024); observed Steam peak CCU (`1527950`); third-party Steam unit & unadjusted base-game gross-revenue estimates (USD). Audited revenue, DLC attach rates, GOG/Switch/Xbox sales, and Game Pass licensing terms are private. `[S08]` |
| **Reported results** | **1,000,000+ copies sold on Steam** officially announced by Shiro Games in **November 2024** `[S08]`; all-time Steam peak **~35,879 CCU** (April 2023 1.0 launch) `[S08]`; **~36,900+ Steam user reviews** (~85% Very Positive) `[S17]`. |
| **Estimated revenue** | **Steam base-game unadjusted gross revenue (Low / Base / High):** **$25M / $32.4M / $40M USD** across **1.3M / 1.6M / 1.9M+** estimated Steam copies `[S08]`. **Combined Steam base + 9 paid DLC unadjusted gross:** **~$32M (low) / ~$42M (base) / ~$55M+ (high) USD** (illustrative range reflecting multi-DLC attach across 2023–2026). **Switch / Xbox / GOG / Game Pass revenue:** **Not estimable** from public disclosures. |
| **Method and assumptions** | Anchors on Shiro Games' verified November 2024 1M+ Steam floor plus Gamalytic's ~1.6M Steam unit / ~$32.4M base-game unadjusted gross estimate (~$20.25 blended realized gross per base unit accounting for regional pricing, Early Access pricing, and seasonal sales: `1.3M × $19.2 ≈ $25M` low; `1.6M × $20.25 ≈ $32.4M` base; `1.9M × $21.0 ≈ $40M` high, plus illustrative DLC attach uplift). **Critical qualification:** Unadjusted gross estimates **do not deduct Valve's ~20%–30% platform cut, VAT, or refunds**, and Steam trackers rely on **correlated review-count models** rather than audited Shiro Games financials `[S08]`. |
| **Confidence and uncertainty** | **High confidence** in strong commercial viability and sustainable multi-year DLC economics (inferred from 1M+ self-published scale; audited Shiro Games profit margins remain private); **moderate precision** on exact DLC attach ratios and **zero visibility** into Switch/Xbox/Game Pass revenue. |
| **Costs and sustainability** | Compact independent Bordeaux studio (**Shiro Games**), self-published via **Shiro Unlimited** on its own **Heaps.io** engine—avoiding AAA engine royalties, external publisher recoupment, and persistent MMO server burn `[S02][S04]`. |
| **Judgment** | **Commercially resilient, textbook mid-sized European indie RPG success for Shiro Games (strong inferred profitability from lean self-published scale; audited financials private).** Pairing a 1M+ self-published base hit with 9 thematic expansions and Contract DLCs over 3.5 years built an enduring Paradox-style modular business without VC burn or microtransaction distrust `[S01][S03][S08]`. |

### Economic explanation

*Wartales* demonstrates the **sweet spot of modern mid-sized European PC RPG economics**. By keeping its team compact, owning its clean **Heaps.io** tech stack, self-publishing on Steam via **Shiro Unlimited**, and layering 9 thematic expansions and Contract DLCs (*Belerion* sailing, *Tavern*, *The Pits*, *Fief*, *Skelmar*, *Rigel*, *Fardensa*) onto a beloved 1M+ base hit (reached Nov 2024), Shiro Games built a ~$32M–$55M+ self-sustaining franchise without VC burn, server costs, or microtransaction trust erosion `[S01][S03][S04][S08]`.

---

## 12. Reception, player testimony, and enjoyment vs. abandonment (R12)

### Named Written Editorial Reviews
*Aggregate scores: **Metacritic 79/100 (PC)** ("Generally Favorable"); **OpenCritic 77/100** (~77% recommend) `[S09]`.*

1. **PC Gamer — Rick Lane (April 14, 2023, PC — `83/100`):** Hailed it as a *"surprisingly capable story engine"* backed by a *"rich and granular mechanical toybox"* and gripping chess-like tactical combat; praised camp attachment (e.g., a mercenary befriending a pony, taming bears/boars) while noting early wage/food grind, backtracking, and less authored character flair than *Divinity* `[S10]`.
2. **Rock Paper Shotgun — Nic Reuben (April 12, 2023 *Wot I Think*, PC — Unscored Positive):** Praised its tactile mercenary company loop, open-world freedom, and gritty low-fantasy charm `[S11]`.
3. **Softpedia — Cosmin Vasile (April 15, 2023, PC — `8.5/10`):** Praised deep tactical battles, robust camp logistics, and medieval sandbox freedom `[S12]`.
4. **Multiplayer.it — Simone Tagliaferri (April 2023, PC — `8.5/10`):** Celebrated genuine role-playing freedom and gritty lineage descended from *Darklands* and *Mount & Blade* `[S13]`.
5. **GameStar — Sascha Penzhorn (April 2023, PC — `80/100`):** Praised *Wartales* as a deeply engrossing open-world tactical sandbox and premier modern peer to *Battle Brothers*, noting steep early friction and repetitive late-game stretches `[S14]`.
6. **Nintendo World Report — John Rairdin (September 2023, Switch — `6/10`):** Praised the core open-world tactical RPG concept and depth, but heavily criticized the Nintendo Switch port for rough performance, technical issues, and poor tutorialization `[S15]`.
7. **Games Freezer (September 2023, Switch — `6.5/10`, *"GOTY Contender Crippled by Technical Issues"*):** Similarly lauded the core design while penalizing grueling load times, sluggish UI, and frequent Switch frame stutters `[S16]`.

### Steam Player Testimony (`App ID 1527950`)
- **Standing:** **Very Positive (~85% positive)** across **~36,900+ user reviews** `[S17]`.
- **Most Praised:** Deeply satisfying mercenary survival loop (wages, meals, camp stations, professions), personal attachment to custom warbands, crisp tactical combat, seamless 4-player co-op, and generous ongoing DLC support `[S03][S05][S17]`.
- **Top Criticisms:** Large-party turn-based combat drag under Adaptive scaling, early-game wage/backtracking friction, mid-combat freezes/memory leaks on long sessions with huge rosters, occasional bugs in newly launched DLC subsystems, and DLC sticker-shock for latecomers buying 9 paid packs `[S03][S10][S17]`.

### Why play is enjoyable, compelling, repetitive, or abandoned
- **Enjoyment loop:** Tactile, cohesive low-fantasy survival—every campfire meal, pony pack load, armor repair, and Valor Point ambush feels earned, turning procedural recruits into beloved companions `[S05][S10]`.
- **Repetition & abandonment:** Allowing rosters to bloat past 15–20 units turns routine bandit ambushes into grueling 40-minute turn slogs under Adaptive scaling, while repetitive county map-clearing and 9-DLC fragmentation nudge players to pause between expansions `[S10][S17]`.

---

## 13. Creation, modding, and R15 investigation (R15)

- **Screening Verdict:** **`yes` (Windows PC [Steam & GOG] via Nexus Mods; Nintendo Switch & Xbox One / Xbox Series X|S have zero mod support; assessed December 25, 2026)** — Active unofficial PC modding scene hosted on **Nexus Mods**, despite **zero official Steam Workshop or Mod SDK** `[S18]`.

### 1. Three-level creation distinction & platform vs. creator boundary
- **Level 1 — In-Game Sandbox Customization:** Players configure camp layouts, tavern designs (*The Tavern Opens!*), fief buildings (*The Fief*), difficulty/scaling modes, and custom heraldry natively `[S01][S03][S05]`.
- **Level 2 — Archive & Data-Table Modding (`res.pak` / `res1.pak`):** Because *Wartales* runs on compiled Haxe/**Heaps.io** (HashLink VM) with zero official SDK, community mods layer modified CastleDB (`data.cdb`) tables via `res1.pak` overrides (loaded atop vanilla `res.pak`) to tune classes, loot, XP, wages, carry weight, and economy `[S18]`.
- **Level 3 — HashLink Bytecode Patching & Save Editors:** Deep combat overhauls patch the compiled HashLink bytecode (`hlboot.dat`) using dedicated binary patchers (such as `SteelAndResolvePatcher.exe`), while standalone GUI **save editors** let players customize mercenary stats, traits, and Krowns directly `[S18][S19]`.

| Platform / engine provides (*Wartales* / Shiro Games) | Creator / modder must supply |
| --- | --- |
| Structured Heaps.io archive loading (`res.pak` + `res1.pak` layering) and editable save formats (zero official SDK or Workshop) `[S04][S18]` | Community archive unpackers, CastleDB table edits, HashLink bytecode patchers (`hlboot.dat`), and save-editor GUIs `[S18][S19]` |
| Brisk 2023–2026 cadence of 9 paid DLCs and 7 Community Updates `[S01][S03]` | Rapid reverse-engineered re-patching after every expansion/DLC release to prevent crashes `[S18]` |

### 2. Mod taxonomy, scope, and creation workflows
- **Four community mod families:** (a) **Full balance & progression overhauls** (*Wartales Remastered*); (b) **Bytecode combat-rule overhauls** (*Steel and Resolve*); (c) **Quality-of-life & economy tweaks** (wages, fatigue, carry weight, faster gathering); and (d) **Save editors** `[S18][S19]`.
- **Constructed novice player workflow:** Back up vanilla `res.pak` / `hlboot.dat`, download a Nexus overhaul, drop `res1.pak` cleanly into the game root (or run an automated patcher like `SteelAndResolvePatcher.exe`), and launch offline/solo PC `[S18][S19]`.
- **Constructed expert creator workflow:** Unpack *Wartales*' `res.pak` CastleDB (`data.cdb`) tables (and disassemble `hlboot.dat` bytecode for mechanical logic), author modified progression/morale/hit-roll rules, bundle as a `res1.pak` layer or binary patcher, test against the latest DLC build, and publish to Nexus Mods; community authors own all overhaul/patcher bug reports while Shiro Games supports only unmodified base and DLC builds `[S18][S19]`.

### 3. Concrete verified Nexus Mods profiles

| Mod & creator | Type | What it changes and why it matters |
| --- | --- | --- |
| ***Wartales Remastered*** (**Rarod**) `[S19]` | Comprehensive overhaul (`res1.pak`) | Reworks progression curves, classes, skills, items, and combat balance across the entire campaign, serving as the flagship data-table overhaul on Nexus. |
| ***Steel and Resolve - Battle Overhaul*** (**cju12345**) `[S19]` | Bytecode combat overhaul (`hlboot.dat` + `SteelAndResolvePatcher.exe`) | Inspired by *Battle Brothers*, injects individual unit morale, routing, and hit-roll mechanics directly into HashLink bytecode—illustrating hardcore demand for deeper combat tension. |
| **QoL table tweaks & Save Editors** `[S18]` | Tuning & utilities | Soften early-game wage/fatigue grind, adjust carry weight/XP, or inspect and edit mercenary traits and injuries in save files. |

### 4. Compatibility, conflicts, save durability, and co-op failure modes
- **Severe DLC breakage & overlap conflicts:** Because multiple mods edit the same monolithic `data.cdb` inside `res1.pak`—and Shiro Games shipped **9 paid DLCs and 7 Community Updates** from 2023–2026—stacking two overhauls without manual merging breaks immediately, and every official DLC update invalidates `hlboot.dat` bytecode offsets until authors rebuild `[S03][S18]`.
- **4-player co-op constraint:** Running modded `res1.pak` or patched `hlboot.dat` archives in 4-player online co-op requires **every participant to install byte-identical mod files**, or sessions immediately desync/crash `[S18]`.
- **Save durability:** Removing major class/item/morale overhauls mid-campaign can leave invalid skill/item IDs inside saves, requiring pre-mod backups `[S18]`.

### 5. Ecosystem governance, distribution, permissions, and IP/safety
- **Nexus Mods stewardship:** Hosted unofficially on Nexus Mods with file scanning and creator permission rules; binary patchers (`hlboot.dat` executables) carry inherent trust overhead because they modify compiled VM bytecode outside any official engine sandbox `[S18][S19]`.

### 6. Creator & platform incentives
- **Volunteer passion work:** Authors like **Rarod** and **cju12345** maintain complex reverse-engineered patches entirely on volunteer time (with minor Nexus Donation Points) despite relentless DLC churn and zero official modding API support from Shiro Games `[S18][S19]`.

### 7. Transferable principles & explicit Open Legend boundaries
- **High-value transfer:** *Wartales*' mod scene shows that even with zero official SDK, players rapidly reverse-engineer data tables to tune **economy friction** and **tactical combat morale/tension** `[S18][S19]`.
- **Hard Open Legend boundaries:** Open Legend strictly avoids monolithic archive overwrites and binary bytecode patching—keeping authored world data modular, additive, and validated inside trusted schema families ([Boundaries](../../../../AGENTS.md#boundaries)) while rejecting legacy compatibility adapters during active development ([Development save policy](../../../../AGENTS.md#development-save-policy)).

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *Wartales* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Physical interactive camp & shared fireside deeds forging relationships** | Make setting up camp, sharing fireside meals, and working side-by-side cultivate friendships, loyalties, and rivalries organically through witnessed deeds and memory (rather than automatic proximity scores) | Avoid reducing companion bonds to abstract floating icons or automatic proximity triggers without lived dialogue and memory | [Social](../../../../docs/worlds/base/social.md) · [First-playable cooperation](../../../../docs/projects/first-playable-cooperation-feature-spec.md) · [Social gatherings (selected design DG18)](../../../../docs/worlds/base/social-gatherings.md) |
| **Dual identity: every companion holds both a practical trade & expedition capability** | Give individual NPCs meaningful learned craft skills and knowledge (cooking, smithing, healing, scouting) so cooperating with different people changes what a group can make and survive—without rigid RPG companion classes | Do not force tedious per-unit micro-turns as group sizes grow large | [Authored stats (broader stats proposed)](../../../../docs/projects/authored-stats-feature-spec.md) · [Practical competence](../../../../docs/worlds/base/practical-competence.md) · [First-playable cooperation](../../../../docs/projects/first-playable-cooperation-feature-spec.md) |
| **Wages, rations & morale as natural story engine** | Let honest material upkeep (food, shelter, agreements, fair shares) generate grounded dramatic dilemmas without scripted railroading | Avoid punishing backtracking tedium where survival feels like a joyless tax rather than an adventure | [Durable agreements (proposed DG22)](../../../../docs/worlds/base/durable-agreements.md) · [Survival](../../../../docs/worlds/base/survival.md) |
| **Compact-team proprietary-tool discipline + modular expansion longevity** | Shows a focused independent team can build a multi-year hit RPG with strong co-op and thematic expansions (*Tavern*, *Fief*) without AAA bloat | Ensure official modding/authored-world support stays first-class so updates never shatter community worlds | [Multiplayer authority](../../../../docs/projects/completed/multiplayer-authority-feature-spec.md) · [Published packs (proposed)](../../../../docs/projects/published-packs-and-creator-revenue-feature-spec.md) · [Extensibility roadmap](../../../../docs/extensibility-roadmap.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (Shiro Games / Shiro Unlimited, Nicolas Cannasse/Sébastien Vidal, Heaps.io/Haxe/HashLink, Steam `1527950`, verified PC/Switch/Xbox One & Series X\|S [no PlayStation], Dec 2021 EA → Apr 2023 1.0 → Nov 2024 1M Steam → 9 paid DLCs through Dec 9, 2026 *Knights of Fardensa*) |
| **R02** | §2 (turn-based combat [Valor Points, melee engagement locking, alternating turns, Armor vs. HP, live capture], physical camp simulator, wages/food/fatigue/morale, relationships, animals/prisoners, 10+ professions, 4-player co-op, absences) |
| **R03** | §3 (tactical combat coupling, camp logistics, roster/professions, proximity bonds, regional assets/Tavern/Fief) |
| **R04** | §4 (mercenary burn-rate tension, inter-county trade arbitrage, Region-Locked vs Adaptive scaling, Free Save vs Ironman permadeath, late-game Tavern/Fief sinks) |
| **R05** | §5 (6 constructed situations including campfire proximity synergy, wage-crunch compromise, Tavern/Fief evolution, 4-player co-op, large-party slog failure, and procedural companion depth ceiling) |
| **R06** | §6 (mercenary micro-society, 4-player peer co-op, static town backdrops) |
| **R07** | §7 (Heaps.io 60 FPS PC visuals vs Switch issues, composers **Camille Schoell & Pierre Galibert**, tactile camp/profession minigames) |
| **R08** | §8 (spoiler warning; post-plague Edoran Empire, Inquisition, Alazar, Gosenberg, Ancients tombs, *The Weald*) |
| **R09** | §9 (compact Bordeaux studio, Shiro Unlimited, Heaps.io PC/Switch/Xbox efficiency, 2023–2026 DLC cadence) |
| **R10** | §10 (EA word-of-mouth, 35.9k peak, Switch/Xbox Game Pass, Nov 2024 1M Steam, modular Contract + Expansion funnel) |
| **R11** | §11 (full 9-field October 13 commercial table + economic explanation: Nov 2024 1M+ official Steam sales, separated base ~$32.4M vs base+9 DLCs ~$32M–$55M+ unadjusted gross, lean-overhead self-published indie model) |
| **R12** | §12 (7 verified named written reviews — PC Gamer Rick Lane 83/100, RPS Nic Reuben, Softpedia Cosmin Vasile 8.5/10, Multiplayer.it Simone Tagliaferri 8.5/10, GameStar Sascha Penzhorn 80/100, Nintendo World Report John Rairdin 6/10, Games Freezer 6.5/10 + 36.9k Steam 85% rating & enjoyment/abandonment analysis) |
| **R13** | §14 (Open Legend transfer table mapped to existing owner docs) |
| **R14** | §15 (coverage map, reading routes, clean sequential 1-to-1 annotated source register `[S01]`–`[S19]`, retrieval boundary) |
| **R15** | §13 (full 7-part R15 investigation: PC-only/date gate, `res1.pak` layering, `hlboot.dat` + `SteelAndResolvePatcher.exe`, verified authors **Rarod** & **cju12345**, 4p co-op sync limits, DLC breakage, governance/incentives, Open Legend boundaries) |

### Reading routes
- **Fast route (5 minutes):** §1 (tech stack & 2023–2026 DLC run), §2 (combat, camp & relationships), §5 (situations 1, 2, and 5), §11 (Shiro Games modular DLC math), and §14 (Open Legend lessons).
- **Camp & party-management design study:** §§2–4 and §5 (physical camp layout, professions, proximity bonds, and wage/morale pressure).

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary: External facts gathered via grounded web search summaries on December 25, 2026 without live client execution or direct out-of-sandbox page scraping. Verified outlets, authors, dates, App IDs, and domains are cited without fabricating URL slugs.*

- **[S01]** Steam Store (`steampowered.com`, App ID `1527950`) & Wikipedia (`wikipedia.org`): Dec 1, 2021 EA, Apr 12, 2023 1.0, confirmed platforms (PC [Steam/GOG], Switch, Xbox One / Xbox Series X|S / Game Pass — no PlayStation), *Pirates of Belerion* (Dec 2023), *Contract: The Tavern Opens!* (Apr 2024), *Contract: The Pits* (Aug 26, 2024 PC / Oct 28, 2024 Xbox), *The Skelmar Invasion* (Dec 10, 2024).
- **[S02]** Shiro Games / Shiro Unlimited (`shirogames.com`, `gamespress.com`): Bordeaux independent studio co-founded by **Nicolas Cannasse** and **Sébastien Vidal**; **Shiro Unlimited** publishing label.
- **[S03]** Steam News, *Turn Based Lovers*, & *RPGamer*: 2024–2026 DLCs & updates — *Contract: The Pits* (Aug 2024), *Contract: The Beast Hunt* (Apr 2025), *Contract: The Fief* (Sep 2025), *The Curse of Rigel* (Dec 2025), *Contract: Fires in the Capital* (Apr 2026), *Community Update 7 / The Lair* (Sep 7, 2026; open beta Aug 5, 2026), *Knights of Fardensa* (Dec 9, 2026).
- **[S04]** `heaps.io` & *Game Developer* (`gamedeveloper.com`): **Heaps.io** open-source Haxe engine & **HashLink VM** multi-platform compilation powering *Wartales*.
- **[S05]** *Wartales* Fandom Wiki (`fandom.com`) & Steam Community guides: Turn-based combat (Valor Points, melee engagement locking, alternating turns, Armor vs. Health, live capture with chains/rope), physical camp simulator, wages/food/fatigue/morale, 10+ professions, inter-county trade routes, Region-Locked vs. Adaptive scaling, Free Save vs. Ironman, 4-player co-op.
- **[S06]** Steam Store official OST listing (`steampowered.com`): Composers **Camille Schoell** and Shiro Games Audio Lead **Pierre Galibert**.
- **[S07]** *Wartales* Fandom Wiki lore archives (`fandom.com`): Post-plague Edoran Empire, Tiltren refugees, Inquisition, Alazar scholars, Gosenberg, Ancients subterranean tombs, and *The Weald*.
- **[S08]** *App2Top* (`app2top.com`, November 2024), SteamDB (`steamdb.info`), & Gamalytic (`gamalytic.com`): Official **1,000,000+ Steam copies sold** (Nov 2024), **~35,879** Steam peak CCU, Gamalytic **~1.6M units / ~$32.4M** base unadjusted gross estimate.
- **[S09]** Metacritic (`metacritic.com`, `79/100` PC) & OpenCritic (`opencritic.com`, `77/100`, ~77% recommend).
- **[S10]** *PC Gamer* — **Rick Lane** (April 14, 2023, **83/100**, `pcgamer.com`): *"surprisingly capable story engine,"* *"rich and granular mechanical toybox,"* pony friendship, early wage/backtracking drawbacks, and *Divinity* contrast.
- **[S11]** *Rock Paper Shotgun* — **Nic Reuben** (April 12, 2023 *Wot I Think*, unscored positive, `rockpapershotgun.com`).
- **[S12]** *Softpedia* — **Cosmin Vasile** (April 15, 2023, **8.5/10**, `softpedia.com`).
- **[S13]** *Multiplayer.it* — **Simone Tagliaferri** (April 2023, **8.5/10**, `multiplayer.it`).
- **[S14]** *GameStar* — **Sascha Penzhorn** (April 2023, **80/100**, `gamestar.de`): Open-world tactical sandbox review.
- **[S15]** *Nintendo World Report* — **John Rairdin** (September 2023, Switch, **6/10**, `nintendoworldreport.com`): Praise for core depth vs. rough Switch technical performance and tutorialization.
- **[S16]** *Games Freezer* (September 2023, Switch, **6.5/10**, *"GOTY Contender Crippled by Technical Issues"*, `gamesfreezer.co.uk`): Switch load-time, UI, and frame-stutter critique.
- **[S17]** Steam Store & Reddit (`steampowered.com`, `reddit.com`): **~36,900+ Steam reviews (~85% Very Positive)**, Adaptive large-squad drag, long-session freeze/memory-leak reports, and 9-DLC sticker-shock feedback.
- **[S18]** Nexus Mods *Wartales* Hub (`nexusmods.com`) & Steam Community modding guides: `res1.pak` CastleDB (`data.cdb`) archive layering, save editors, DLC patch breakage, and 4-player co-op identical-file sync constraint.
- **[S19]** Nexus Mods individual listings (`nexusmods.com`): **Rarod** (***Wartales Remastered***) and **cju12345** (***Steel and Resolve - Battle Overhaul*** using `hlboot.dat` + `SteelAndResolvePatcher.exe`).
