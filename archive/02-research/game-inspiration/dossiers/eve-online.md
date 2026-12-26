# EVE Online — full-game research dossier (G219)

[Library](../README.md) · [Roster](../research-roster.md) · [Requirements](../research-requirements.md) · [Run ledger](../research-progress-openlegend-adjacent-2026-12-25.md)

*Note: This full R01–R15 dossier upgrades EVE Online from its earlier topical creator-tooling comparison in [Player-created content, modding tools and marketplaces](../essays/player-created-content-modding-and-marketplaces.md#4-eve-online-creators-can-design-appearances-markets-and-collective-work), preserving and cross-linking all prior SKINR, Paragon Hub, Corporation Projects, and ESI findings while adding full-game mechanics, deep New Eden lore, 2003–2026 corporate history, audited financial disclosures, and multi-era critical reception.*

**Scope:** Fenris Creations' (formerly CCP Games) persistent single-shard sci-fi sandbox MMORPG (*EVE Online*, Windows/macOS PC via standalone launcher and Steam App ID `8500`), spanning May 6, 2003 (*The Second Genesis*) through *Apocrypha* (2009), Alpha/Omega hybrid F2P (November 2016), *Equinox* (June 2024), *Revenant* (November 2024), *Legion* (May 27, 2025), *Catalyst* (November 18, 2025), May 6, 2026's Pearl Abyss management buyout and rebrand to **Fenris Creations**, and the 2026 ***Theaters of War*** trilogy spanning ***Cradle of War*** (June 9, 2026) and Chapter 2 ***Fractured Skies*** (November 10, 2026). Spin-offs (*EVE Vanguard*, *EVE Frontier*, defunct *DUST 514*) are tracked strictly separately. **Research date:** December 25, 2026. **Current pass:** Full R01–R15 source-research pass plus the [October 13 economics, enjoyment, lore and creation amendment](../research-economics-engagement-and-creation.md). No firsthand gameplay, private server telemetry, or unpublished CCP/Fenris ledgers were inspected. Major lore spoilers begin in §8.

---

## 1. Identity, versions, and player promise (R01)

- **Title:** *EVE Online* (Steam App ID `8500`, Epic Games Store; majority of veterans play via Fenris Creations' [formerly CCP's] standalone launcher) `[S04][S21]`
- **Developer & Publisher:** **Fenris Creations** (formerly **CCP Games** until May 6, 2026; Reykjavík, Iceland; longtime CEO **Hilmar Veigar Pétursson**) `[S01][S22]`
  - **Corporate Ownership Arc (2018 → May 6, 2026):** Acquired by South Korean publisher **Pearl Abyss** in **2018** for $225M upfront (up to $425M with earnouts) `[S01][S12]`. On **May 6, 2026**, Pearl Abyss officially **divested the studio via a $120 million management buyout** ($100M cash + $20M in token rights tied to *EVE Frontier*) back to Hilmar Pétursson, senior directors, and investors—upon which **CCP Games formally retired its old name and rebranded directly as Fenris Creations** (listed directly as Developer & Publisher on Steam `8500`) `[S01][S22]`, alongside a **Google DeepMind** partnership combining a **minority equity stake** with an **offline local-server *EVE Online* training environment** for multi-agent AI research (kept strictly off live player server *Tranquility*) `[S01]`.
- **Engine & Server Stack:** Proprietary **Carbon Engine** + **Trinity** graphics renderer, powered server-side by **Stackless Python** (using lightweight microthreads/tasklets to run a single global universe shard, **Tranquility**) `[S08]`.
- **Launch & Major Era Milestones (2003–Late 2026):**
  - **May 6, 2003:** Original PC subscription launch (*The Second Genesis*) `[S05][S14][S15]`.
  - **March 10, 2009 (*Apocrypha*):** Watershed expansion adding wormhole space, Tier 3 Strategic Cruisers, skill queue, and revamped onboarding—widely credited with cementing EVE's modern renaissance `[S19]`.
  - **May 5, 2013:** All-time **Tranquility** Peak Concurrent Users (PCU) record of **65,303 simultaneous players** on one unified shard `[S11]`.
  - **November 2016:** Hybrid Free-to-Play tier introduced (**Alpha Clones** free indefinitely with restricted ships/slower training vs. **Omega Clones** full paid subscription at **$19.99–$20.00/mo** standalone or funded in-game via player-traded **PLEX**) `[S03][S05][S06]`.
  - **2024–2026 Modern Expansion Cadence:**
    - ***Equinox*** (**June 11, 2024**): Nullsec Sovereignty Hubs, Orbital Skyhooks, and **SKINR** ship-skin authoring `[S02][S23]`.
    - ***Revenant*** (**November 12, 2024**): Deathless faction, Mercenary Dens, and expanded Corporation Projects `[S02][S23]`.
    - ***Legion*** (**May 27, 2025**): **Freelance Jobs** (opening corporate work contracts to non-members), corporate agency tools, and ship/sovereignty updates `[S02]`.
    - ***Catalyst*** (**November 18, 2025**): Major **mining and exploration overhaul**, introducing volatile *Prismaticite* ore, the *Pioneer* mining destroyer, and the *Odysseus* exploration command ship `[S02]`.
    - ***Theaters of War* Trilogy — *Cradle of War*** (**June 9, 2026**) & ***Fractured Skies*** (**November 10, 2026**): Launched a three-part 2026 conflict arc adding structured **Military Campaigns**, the **Exordium** non-PvP starter region to soften newcomer churn, escalating empire warfare in Chapter 2 (*Fractured Skies*), and operational tie-ins bringing tactical shooter ***EVE Vanguard*** into 24/7 paid alpha linked to live Military Campaigns `[S02]`.
- **Strictly Separate Spin-Offs:** ***EVE Vanguard*** (tactical extraction shooter), ***EVE Frontier*** (separate blockchain survival sandbox), and historical *DUST 514* are distinct sibling products, not core *EVE Online* rules `[S01][S02]`.
- **The player promise:** Inhabit one single shared galaxy alongside tens of thousands of real pilots where every ship is built by players, every alliance border is fought over by real fleets, and betrayal, espionage, diplomacy, and industrial logistics rewrite persistent server history.
- **First session vs. established play:**
  - *First session:* Awaken as a free **Alpha Clone** Capsuleer in career-agent tutorials (or post-June 2026's non-PvP *Exordium* onboarding space), queue passive real-time skills, run starter mining/scanning/combat missions, and confront *EVE*'s notoriously dense multi-window overview and fitting tables `[S02][S03][S06]`.
  - *Established play:* Run multi-account **Omega** industrial/market pipelines into **Jita 4-4**, fulfill **Corporation Projects** or *Legion* **Freelance Jobs**, chart wormhole chains with external **ESI** tools, command 4,000-pilot Nullsec sieges under 10% **Time Dilation**, or trade custom **SKINR** ship liveries on **Paragon Hub** `[S02][S03][S11][S23]`.

---

## 2. Core mechanics and design absences (R02)

*EVE Online* is gaming's **23-year foundational laboratory for single-shard player-driven economics, organizational sovereignty, unscripted betrayal, and permanent loss** `[S03][S10]`.

### Core Systems
1. **Single-Shard Global Persistence (*Tranquility*) & Time Dilation (TiDi):**
   - Virtually all global players inhabit **one single persistent universe** (Tranquility) where mining, market trades, corporate espionage, and fleet wars in one star system ripple across every player's economy `[S03]`.
   - When thousands of ships clash on one server node, **Time Dilation (TiDi)** automatically slows local simulation time down to **10% speed** so the server resolves every missile, laser, and repair tick accurately without dropping players `[S03]`.
2. **Real-Time Passive *Skill Queue*:**
   - Characters never grind XP levels; skills (spaceship command, gunnery, industry, trade, planetary management) train **passively in real time whether logged in or offline**, decoupling capability unlocking from endless mob-killing while rewarding long-term planning `[S03]`.
3. **100% Player-Driven Industrial & Regional Market Economy:**
   - Nearly every ship, weapon module, ammunition crate, and station is mined, refined, researched from blueprints, manufactured, and physically freighted by players `[S03][S11]`.
   - Markets are strictly regional, converging organically on the legendary high-security hub **Jita IV – Moon 4 (Caldari Navy Assembly Plant)** where trillions of **ISK** clear daily `[S03]`.
4. **Security-Tiered Risk Gradient & Nullsec Sovereignty:**
   - **High-Sec (0.5–1.0):** NPC CONCORD police retaliate swiftly against unprovoked aggression (yet cannot prevent coordinated suicide-gank fleets like **Burn Jita**) `[S03][S10]`.
   - **Low-Sec (0.1–0.4) & Wormhole Space:** Contested piracy, Factional Warfare (*Theaters of War* / *Cradle of War* Military Campaigns), and uncharted shifting wormholes without local chat intel `[S02][S19]`.
   - **Nullsec (0.0 & below):** Lawless space where player **Corporations** and **Alliances** erect Sovereignty Hubs, Orbital Skyhooks, Infrastructure Hubs, and Citadels to claim solar systems and wage multi-thousand-player territorial wars `[S02][S03]`.
5. **Constrained Native Creation & Social Authorship (*SKINR*, *Paragon Hub*, *Corporation Projects*, *Freelance Jobs*):**
   - As documented in our library's creator essay `[S23]`, **SKINR** lets players design layered ship skins, explicitly separating free design preview from resource-consuming **sequencing** and tradable licenses sold on **Paragon Hub**; **Corporation Projects** and *Legion*'s **Freelance Jobs** let leaders publish automated delivery, mining, scanning, or manual goals with claimable ISK rewards `[S02][S23]`.
6. **Player-Elected Governance (*CSM*) & Economic Transparency (*MER*):**
   - The player-elected **Council of Stellar Management (CSM)** advises Fenris Creations (formerly CCP) directly under NDA on balance and expansions, while the studio publishes granular **Monthly Economic Reports (MER)** tracking ISK faucets/sinks, mineral price indices, and destruction across New Eden (pioneered by former CCP Lead Economist **Dr. Eyjólfur Guðmundsson**) `[S03][S10]`.

### Explicit Design Absences
- **No instanced safe-loot endgame gear resets:** Ships are treated as **disposable ammo**—when destroyed, the hull and fitted modules are permanently lost (dropping partial salvage) `[S03][S10]`.
- **No direct action-twitch piloting or on-foot village/NPC life simulation:** Combat is strategic orbital/transversal vector math and fleet command; NPCs serve strictly as mission dispensers, lore empires, and police forces `[S03][S08]`.
- **No client-side gameplay modding** (strictly prohibited to protect single-shard integrity, replaced by the official **ESI API**) `[S11][S23]`.

---

## 3. Items, entities, and systemic composition (R03)

| System Layer | Representative Entities & Items | Systemic Coupling |
| --- | --- | --- |
| **Ships, Modules & Permanence** | Frigates → Cruisers → Mining Destroyers (*Pioneer*) → Exploration Command (*Odysseus*) → Strategic Cruisers (T3) → Capitals → **Titans**; Blueprints; Fitted Modules; Neural **Capsule**, Cybernetic Implants & Clone backup `[S02][S09][S10][S19]` | Permanent ship and implant destruction creates an endless industrial demand sink feeding miners, haulers, builders, and Jita speculators. |
| **Economy & Governance** | **ISK**, **PLEX** (cash ↔ ISK ↔ Omega sub bridge), **Jita 4-4** regional market, **Monthly Economic Report (MER)**, **Council of Stellar Management (CSM)** `[S03][S06]` | Turns virtual monetary policy, tax sinks, and player representation into real-world macroeconomics. |
| **Sovereignty & Creation** | **Sovereignty Hubs**, **Orbital Skyhooks** (*Equinox*), **Mercenary Dens** (*Revenant*), **Freelance Jobs** (*Legion*), **SKINR** designs/sequencing/Paragon Hub, **Corporation Projects** `[S02][S23]` | Empowers players to author corporate wars, public/internal logistics contracts, and constrained cosmetics without unrestricted code mods. |

---

## 4. Fictional economy, progression, time, and loss (R04)

### Fictional economy as gameplay
- **The Archetype of Real-Stakes Virtual Macroeconomics:** By pairing permanent ship loss with regional hauling and **PLEX** (bridging real money cleanly into ISK/Omega time without printing items from thin air), *EVE* created the gold-standard player economy—later directly inspiring *Albion Online* (G201) `[S03][S11]`.
- **Loss as Headline History:** A single missed system-bill payment triggered January 2014's 21-hour **Bloodbath of B-R5RB** (~$300,000 real-world-equivalent capital ships destroyed), later surpassed by Dec 31, 2020–Jan 1, 2021's **Massacre at M2-XFE**—while 2005's **Guiding Hand Social Club** infiltrated Ubiqua Seraph for nearly a year before assassinating its CEO (**`Mirial`**) and looting billions in assets `[S10]`.

### Time, loss, rebuilding, and return loops
- **Ship, Implant, Clone & Insurance Loss Loop:** Losing a ship permanently deletes the hull and roughly half of fitted modules (leaving the rest as lootable wreck salvage); if attackers also destroy the pilot's **Capsule ("podding")**, every fitted **cybernetic attribute/combat implant** is permanently lost as the pilot wakes in a backup Clone at their home station. Optional **ship insurance** offsets base mineral hull costs (poorly on Tech II/faction hulls) without ever replacing lost modules or cargo—enforcing *EVE*'s cardinal rule: *"Never fly what you can't afford to lose."* `[S03][S09]`
- **Real-Time Skill Permanence vs. Economic Drag:** Because trained skill points persist permanently (and Alpha Clones can log back in free years later), veterans return reliably for major wars or expansion shifts (*Catalyst* mining, *Cradle of War* campaigns)—while the **$19.99/mo Omega price** (among the highest in MMOs), intimidating 20-year veteran skill-point gap, and ruthless high-sec ganking (**Burn Jita**) drive chronic newcomer intimidation and mixed recent Steam sentiment `[S02][S06][S10]`.

---

## 5. Worked cross-system gameplay situations (R05)

*All six situations below are constructed from verified systems, historical records, and our library's creator study; they are not firsthand play logs.*

### Situation 1: Regional Industrial Hauling & *Burn Jita* Chokepoint Risk
- **Intention:** Freight a billion ISK of player-manufactured modules into **Jita 4-4** for liquid market sale `[S03][S10]`.
- **Conditions:** High-security space (`0.9`) guarantees CONCORD police will destroy attackers—*after* a brief response delay; meanwhile, Goonswarm Federation launches a **Burn Jita** suicide-gank event `[S10]`.
- **Actions:** Industrialist decides whether to fly an unescorted slow freighter or hire insured player-run hauling contracts / scout alts `[S03][S10]`.
- **Interaction:** Suicide gankers deliberately trade cheap catalyst destroyers (sacrificed to CONCORD) to alpha-strike overloaded freighters before police arrive, scooping surviving cargo drops with neutral loot trucks `[S10]`.
- **Result:** Even "safe" high-security trade lanes demand real risk-reward engineering and logistics contracts `[S03][S10]`.
- **Next decision:** Split shipments into smaller high-collateral courier contracts or stage industrial production inside alliance Nullsec `[S03]`.

### Situation 2: Corporation Projects & *Legion* Freelance Jobs Turning Logistics into Player-Created Quests
- **Intention:** Mobilize 40 casual corporation members plus freelance contractors to build a fleet of doctrine cruisers before a ***Cradle of War* (*Theaters of War*)** Military Campaign push `[S02][S23]`.
- **Conditions:** Corporation leaders publish automated **Corporation Projects** and public ***Legion* Freelance Jobs** specifying exact ore mining (*Prismaticite* / base minerals), salvage, and hull delivery quotas with pre-funded ISK payouts `[S02][S23]`.
- **Actions:** Members and solo freelancers log in for 30 minutes, mine targeted minerals in *Catalyst*'s *Pioneer* mining destroyers, deposit into designated hangars, and claim instant automated rewards `[S02][S23]`.
- **Interaction:** Zero developer quest script was needed—collective organizational need itself became crisp, verifiable gameplay content bridging casual solo pilots and alliance war logistics `[S02][S23]`.
- **Result:** Fleet rolls out on schedule while casual contributors feel directly useful `[S23]`.
- **Next decision:** Commission a custom alliance ship livery using **SKINR** sequencing and targeted **Paragon Hub** alliance listings `[S23]`.

### Situation 3: Real-Time *Skill Queue* & *Alpha → Omega* Specialization
- **Intention:** Become a stealth wormhole explorer without grinding 10,000 repetitive combat quests `[S03][S06]`.
- **Conditions:** New player starts free as an **Alpha Clone**; skills train passively offline `[S03][S06]`.
- **Actions:** Player queues scanning, hacking, and frigate skills over two weeks, enters shifting wormholes (*Apocrypha*), maps signatures using external community tools via **ESI**, and hauls relic loot back to Jita `[S03][S11][S19]`.
- **Interaction:** High-risk exploration pays enough ISK to buy **PLEX** on the player market—or motivates upgrading to **$19.99/mo Omega** to unlock cloaking, *Odysseus* command exploration, and Tier 3 Strategic Cruisers `[S02][S03][S06][S19]`.
- **Result:** Time-based passive progression rewards clever planning over sleepless mob-grinding `[S03]`.
- **Next decision:** Join a wormhole corporation via out-of-game voice comms and ESI auth `[S11]`.

### Situation 4: Multi-Thousand-Player Nullsec Siege Under 10% *Time Dilation*
- **Intention:** Contest an enemy alliance's Nullsec Sovereignty Hub and Citadel timer `[S02][S03]`.
- **Conditions:** Over 4,000 pilots pile into one star system on **Tranquility** `[S03][S10]`.
- **Actions:** Server node automatically engages **10% Time Dilation (TiDi)**; fleet commanders orchestrate dreadnought and Titan volleys over hours while scouting capital reinforcements `[S03]`.
- **Interaction:** Because Stackless Python degrades time gracefully rather than crashing instantly (until extreme edge cases like M2-XFE's titan logjam), battles become multi-hour geopolitical spectacles chronicled by historians like **Andrew Groen (*Empires of EVE*)** `[S03][S08][S10]`.
- **Result:** Destroying rival hulls triggers massive multi-billion-ISK industrial rebuilding cycles across New Eden `[S03][S10]`.
- **Next decision:** Review destruction graphs in Fenris Creations' next **Monthly Economic Report** `[S03]`.

### Situation 5 (Failure / Counterexample): The "Spreadsheets in Space" Onboarding Wall
- **Intention:** Try *EVE Online* solo from Steam after reading thrilling *B-R5RB* war stories `[S06][S10]`.
- **Conditions:** Complex nested tables, obscure fitting math, unforgiving PvP gate-camps in Low/Nullsec, and a 20-year veteran skill-point gap `[S06]`.
- **Actions:** Newcomer buys a shiny cruiser with early earnings, autopilots blindly out of safe space into a 0.4 Lowsec gate-camp, loses ship and implants instantly, and sees the $19.99/mo Omega price tag `[S06]`.
- **Interaction:** Steep UI density plus sudden loss without a mentor corporation produces high early churn (driving Fenris Creations to introduce the non-PvP *Exordium* starter region in June 2026's *Cradle of War*)—keeping Steam ratings at **~72% Mostly Positive** (and ~69% Recent Mixed) despite legendary prestige `[S02][S06]`.
- **Result:** Proves pure emergent depth still needs crisp UI legibility and forgiving early social anchors `[S06]`.
- **Next decision:** Join a beginner-friendly academy corporation (like *EVE University*) or install external ESI fitting tools (*Pyfa*) `[S11]`.

### Situation 6 (Limitation / Counterexample): Corporate Over-Expansion & the 2026 Buyout Markdown
- **Intention:** Leverage *EVE Online*'s cash flows to launch ambitious spin-off shooters and blockchain experiments under a mega-publisher parent `[S01]`.
- **Conditions:** Pearl Abyss bought CCP Games in 2018 for up to $425M ($225M upfront), yet operational losses from spin-offs and shifting corporate strategy weighed on returns `[S01][S12]`.
- **Actions:** In **May 2026**, Pearl Abyss divested CCP Games back to Hilmar Pétursson's management team for **~$120M** ($100M cash + $20M *EVE Frontier* token rights) `[S01]`.
- **Interaction:** Meanwhile, CCP Games' audited consolidated revenue held steady at **~$70.4M (FY2024) → $70.3M (FY2025)**—with **core *EVE* game revenue actually growing ~+8% YoY (~$4.8M)** and Q4 2025 hitting *EVE Online*'s second-highest revenue quarter—even while spin-off R&D (*EVE Frontier* / *EVE Vanguard*) pushed CCP to an **audited consolidated net loss of -$14.0M in FY2025** `[S12]`.
- **Result:** Proves how extraordinarily durable a focused sandbox core is—and how easily speculative spin-offs dilute studio equity `[S01][S12]`.
- **Next decision:** Under independent **Fenris Creations**, stay disciplined around New Eden's living sandbox and carefully ring-fenced offline AI research `[S01]`.

---

## 6. People, AI, social dynamics, and multiplayer topology (R06)

- **Pure Human Geopolitics on One Shard:** Corporations, Alliances, spy rings (*Guiding Hand Social Club*), high-sec ganking syndicates (*Burn Jita*), hauling cartels, and the elected **CSM** make *EVE* the ultimate study in emergent digital sociology `[S03][S10]`.
- **NPCs & AI:** Strictly static mission agents, lore empire police (CONCORD), and PvE combat anomalies. Intriguingly, post-buyout **Fenris Creations** partnered with **Google DeepMind** in May 2026 (including a minority equity stake and an **offline local-server *EVE Online* training environment**—strictly separate from live *Tranquility*) to study multi-agent AI over New Eden's rich economic/social rule graph `[S01]`.

---

## 7. Art direction, audio, UI, and game feel (R07)

- **Visual Craft (*Trinity Renderer*):** Sweeping nebulae, cathedral-gold Amarr battleships, utilitarian angular Caldari railgun hulls, organic Gallente drone cruisers, and rusted industrial Minmatar rigs create stark, unmistakable faction silhouettes `[S08]`.
- **Iconic Audio:** Early ambient electronic/techno score by **Jón Hallur Haraldsson (*RealX*)** (*"Below the Asteroids"*, *"Red Glowing Dust"*, *"All Which Was Lost Has Now Been Regained"*) defined New Eden's haunting, solitary vastness `[S07]`.
- **UI Reputation:** Infamously dense data tables (*"spreadsheets in space"*)—indispensable for industrialists and fleet commanders, yet intimidating to casual newcomers `[S06]`.

---

## 8. Lore, worldbuilding, and narrative structure (R08 — Major Spoilers)

*Warning: Major spoilers below for New Eden's origin, the EVE Gate collapse, the Jove, Sleepers, Triglavians, CONCORD, and the Deathless.*

- **The Collapsed *EVE Gate*:** Millennia ago, human colonists passed from Earth through a natural wormhole into the cluster of **New Eden** before the **EVE Gate** collapsed catastrophically, severing contact with home and plunging surviving worlds into a dark age `[S09]`.
- **Immortal *Capsuleers*, CONCORD & the Four Empires:** Players are neural-linked **Capsuleers** whose consciousness transfers instantaneously to backup clones upon ship/pod death (technology originally gifted by the enigmatic **Jove**) `[S09]`. Four ideologically clashing human powers hold uneasy peace policed by neutral interstellar authority **CONCORD**:
  - **Amarr Empire:** Theocratic, feudal, slave-holding interstellar monarchy `[S09]`.
  - **Caldari State:** Hyper-capitalist megacorporate technocracy (home of Jita 4-4) `[S09]`.
  - **Gallente Federation:** Decadent, liberty-espousing democratic republic `[S09]`.
  - **Minmatar Republic:** Fiercely independent, tribal formerly enslaved peoples in perpetual tension with Amarr `[S09]`.
- **Hidden Ancient & Cosmic Threats:** Beyond empire borders lie the vanished, genetically engineered **Jove**, the cybernetic hive-minds of the **Sleepers** guarding ancient wormhole space (*Apocrypha*), the Abyssal **Triglavian Collective** (who physically severed 27 star systems from empire space to form Pochven), and modern syndicate factions like the **Deathless** (*Revenant*) operating out of Zarzakh `[S02][S09][S19]`.

---

## 9. Production history, team, technology, and pivots (R09)

- **23 Years of Continuous Single-Shard Evolution:** Built in Reykjavík on **Stackless Python + Carbon/Trinity**, CCP weathered rocky 2003 launch reviews (`55%` PC Gamer / `69` Metacritic), achieved its 2009 *Apocrypha* turning point, survived 2011's *Incarna* "Summer of Rage" microtransaction backlash, pivoted to hybrid Alpha/Omega F2P in 2016, operated under **Pearl Abyss** (2018–May 2026), and returned to independent management ownership (**Fenris Creations**, ~$120M buyout led by Hilmar Pétursson) in **May 2026** `[S01][S05][S08][S13][S16][S18][S19]`.

---

## 10. Marketing, distribution, and virality (R10)

- **Earned-Media War Chronicles:** *EVE* turns real player drama into global non-gaming news—*B-R5RB*, *M2-XFE*, *Guiding Hand Social Club* heists, *Burn Jita*, annual Reykjavík **Fanfest** gatherings, and journalist **Andrew Groen's** acclaimed *Empires of EVE* histories generate priceless prestige marketing `[S10]`.

---

## 11. Commercial and participation context (R11 — Oct 13 Amendment)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *EVE Online* persistent single-shard PC/macOS MMORPG (Fenris Creations [formerly CCP] standalone launcher + Steam `8500`): Omega subscriptions ($19.99–$20.00/mo or multi-month tiers), PLEX packs, NES/SKINR cosmetics, and skill injectors; reported alongside historical CCP Games subsidiary operating filings (separate from Pearl Abyss's *Black Desert* IP). |
| **Measurement period** | May 6, 2003 launch through late December 2026; subsidiary revenue disclosures anchored on **FY2024–FY2025** and May 2026 MBO terms. |
| **Metric and currency** | CCP Games audited subsidiary revenue (USD / KRW equivalents), Pearl Abyss M&A transaction valuations (USD), Tranquility server PCU, and SteamDB concurrency slice. |
| **Reported results** | **CCP Games Audited Filings (FY2024–FY2025):** Consolidated CCP revenue held steady at **~$70.4M USD (FY2024) → $70.3M USD (~95–100B KRW, FY2025)** (explicitly distinguishing the narrower **~$60.2M** FY2024 `CCP ehf.` operating-entity slice from full consolidated revenue), while **core *EVE* game revenue grew ~+8% YoY (~$4.8M)** (with Q4 2025 marking *EVE Online*'s second-highest revenue quarter); simultaneously, heavy *EVE Frontier* / *EVE Vanguard* R&D pushed CCP to an **audited consolidated net loss of -$14.0M USD in FY2025** *(Note: Pearl Abyss intermittently omitted standalone *EVE* IP revenue tables starting in early 2025—after historical EVE IP tracked ~85B–92B KRW/yr through Q4 2024—before divesting CCP/Fenris in May 2026, making CCP's audited FY24–FY25 filings the authoritative recent anchor)* `[S12]`. **Corporate M&A Valuations:** Acquired by Pearl Abyss (2018) for **$225M upfront** (up to $425M w/ earnouts) → divested via **May 2026 ~$120M management buyout** ($100M cash + $20M *EVE Frontier* token rights) into **Fenris Creations** `[S01][S12]`. **Concurrency:** **65,303 all-time Tranquility PCU** (May 5, 2013); ~20k–35k typical multi-year active Tranquility peaks; **10,600+ Steam peak** (minority launcher slice) `[S11]`. |
| **Estimated revenue** | **Annualized consolidated run-rate (2024–2026):** Directly bounded by audited CCP filings at **~$70M USD/year** (~$60M+ core `CCP ehf.` operating slice rising ~+8% YoY in FY25), implying cumulative 23-year lifetime gross easily exceeding **$1 billion+ USD** across two decades (exact 2003–2017 private-era cumulative sum undisclosed, so exact multi-decade figure is bounded conservatively). |
| **Method and assumptions** | Relies directly on CCP Games' audited consolidated FY2024 (~$70.4M) and FY2025 ($70.3M; -$14.0M net loss; ~+8% YoY core *EVE* growth) disclosures, separating consolidated CCP totals from the narrower `CCP ehf.` entity slice (~$60.2M FY24), plus official May 2026 Pearl Abyss divestment terms, cross-checked against G204 (*Black Desert Online*) Pearl Abyss KOSDAQ investor context. Explicitly distinguishes majority standalone-launcher play from the minority Steam `8500` slice. |
| **Confidence and uncertainty** | **Very high confidence** on FY2024–FY2025 ~$70M/yr consolidated scale, -$14.0M FY25 consolidated net loss, ~+8% core *EVE* YoY growth, and May 2026 $120M MBO valuation; **moderate uncertainty** on exact standalone *EVE Online* net operating margin after removing *EVE Frontier* / *Vanguard* R&D burn and post-MBO Fenris Creations financials. |
| **Costs and sustainability** | **Durable, cash-generative core live service historically weighed down by spin-off R&D.** Running one single-shard server cluster without endless voice-acted theme-park quest expansions makes core *EVE Online* resilient and cash-generative—yet heavy spending on *EVE Vanguard*, *EVE Frontier*, and earlier canceled prototypes drove CCP's audited **-$14.0M FY2025 consolidated net loss** and Pearl Abyss's $120M markdown divestment `[S01][S12]`. |
| **Judgment** | **Enduring sandbox MMO commercial legend paired with a sharp corporate-focus warning.** Proves ~25k–65k deeply invested pilots on one shard can sustain **~$70M/year consolidated revenue for 23+ years**, while showing how speculative side projects turn a thriving sandbox into an audited -$14.0M consolidated net loss and erode parent equity. Evidence that could revise this judgment: post-buyout Fenris Creations FY2026–2027 audited statements or major *Theaters of War* subscriber inflection. |

### Economic explanation

*EVE Online* proves that a **deep, uncompromising single-shard sandbox with ~25k–65k concurrent devotees can reliably generate $60M–$70M/year for over two decades**—outlasting dozens of multi-hundred-million-dollar theme-park MMOs `[S11][S12]`. Its financial engine runs on three structural pillars: (1) **extraordinary ARPU**, combining $19.99/mo Omega subscriptions with widespread veteran multi-boxing (running 2–5+ accounts simultaneously for scouts, haulers, and capital alts); (2) **PLEX liquidity**, turning wealthy in-game industrialists into demand sinks for cash-paying PLEX buyers without printing items from thin air; and (3) **player-generated endgame content**, freeing the studio from burning $50M/year on disposable voiced raid tiers. Conversely, Pearl Abyss's **May 2026 ~$120M buyout markdown** (down from $225M–$425M in 2018) delivers an equally sharp lesson: **even a $70M/year sandbox core loses corporate value when its profits fund speculative spin-offs** `[S01][S06][S12]`.

---

## 12. Reception, player testimony, and enjoyment vs. abandonment (R12)

### Aggregate scores and named written editorial reviews (2003–2018+ arc)
*Aggregate scores: **Metacritic 69/100** (2003 Base Launch) → **~88/100** (*Apocrypha*-era re-issued editions) `[S13][S19]`.*

1. **IGN — Ken Bartrum (June 23, 2003 — `8.0 / 10`, updated June 2012):** Praised *EVE*'s ambitious open-ended sci-fi sandbox, player-driven economy, and corporate diplomacy while flagging slow travel and a demanding learning curve `[S14]`.
2. **GameSpot — Greg Kasavin (June 11, 2003 — `6.6 / 10`):** Admired the vast atmospheric universe and economic ambition while criticizing sparse early content, tedious warp downtime, and intimidating unguided complexity `[S15]`.
3. **PC Gamer — Launch Review (May 2003 — `55%`) vs. Brendan Drain (May 31, 2018 Re-Review — Unscored):** The 2003 launch panned a *"desolate wilderness of constellations, space debris, and guesses"*; fifteen years later, veteran EVE columnist **Brendan Drain** documented its transformation into an unmatched sandbox of political intrigue and player-driven history `[S16][S17]`.
4. **Eurogamer — Jim Rossignol (April 7, 2008 — `8 / 10`, *Trinity* Review):** Hailed *EVE*'s mature single-shard politics, visual *Trinity* overhaul, and genuine player-driven consequences five years after its rocky 2003 launch `[S18]`.
5. **Rock Paper Shotgun — Quintin Smith (June 24, 2011 *"Eve Online Dev Responds To Incarna Anger"* & June 27, 2011 *"Eve Online In Crisis: The EG Coverage"*):** Memorably chronicled the 2011 *Incarna* "Summer of Rage" microtransaction revolt and leaked internal memo backlash, alongside ongoing multi-decade investigative columns by **Brendan Caldwell** and **Edwin Evans-Thirlwell** (*RPS*) and **Justin Olivetti** (*MassivelyOP*) `[S18][S20]`.
6. **MMORPG.com (2009–2011 *Game of the Year* awards & multi-expansion coverage):** Celebrated *Apocrypha* and EVE's unrivaled player agency as a landmark sandbox MMO across qualitative expansion tracking `[S19]`.

### Steam player testimony & enjoyment vs. abandonment (`App ID 8500`)
- **Standing (Late 2026):** **Mostly Positive (~72% positive)** across **23,000+ Steam reviews** (Recent ~69% Mixed/Mostly Positive) `[S06]`.
- **Why players stay hooked for decades:** Unrivaled player-driven industrial and market depth; permanent stakes that make every victory pulse-pounding; deep corporation camaraderie and shared logistical purpose; and passive real-time skill queues respecting real-life schedules `[S03][S06]`.
- **Why newcomers bounce or veterans burn out:** Brutal "spreadsheets in space" UI density; ruthless Low/High-sec ganking before newcomers understand survival rules; intimidating 20-year veteran skill-point gap; steep **$19.99/mo Omega** cost (especially when feeling pressured to multi-box); and alliance leadership burnout during drawn-out Nullsec wars `[S06][S10]`.

---

## 13. Creation, modding, and R15 investigation (R15)

- **R15 Applicability Gate: `NO` for client-side gameplay modding (Windows/macOS PC; assessed December 25, 2026)** — Strictly prohibited under Fenris Creations' (formerly CCP's) Third-Party Developer Policy and EULA to protect single-shard fairness, anti-cheat integrity, and ban real-money trading (RMT) `[S11][S23]`.
- **Gold-Standard Permitted External API & Constrained Native Creation Ecosystem (Cross-Linked to Library Creator Essay):**
  - **Official *ESI* (EVE Swagger Interface) REST API & SSO OAuth:** Empowers hundreds of external community tools (**Pyfa** ship fitting, **EVE Tycoon** market analytics, **zKillboard** kill logs, corporate auth/logistics portals, **EVE SKINR Components**) without touching client memory—while our October 14 creator essay notes real governance limits around **OAuth token-revocation friction** and strict **anti-RMT rules** `[S11][S23]`.
  - **Constrained Native Creation (*SKINR*, *Paragon Hub*, *Corporation Projects*, *Freelance Jobs*):** Demonstrates separating free cosmetic drafting from irreversible resource-consuming **sequencing** and tradable licenses (**Paragon Hub**)—while exposing a sharp creator-credit flaw documented in our October 14 essay (**SKINR drops original designer attribution when another user saves/remixes a pattern**)—alongside letting groups author verifiable logistical objectives natively `[S02][S23]`.
  - **Open Legend boundary:** Mirrors [AGENTS.md#boundaries](../../../../AGENTS.md#boundaries) (keep authoritative simulation strictly server-owned; expose read/data APIs and constrained, attribution-preserving native creation rather than untrusted client mods) and [AGENTS.md#development-save-policy](../../../../AGENTS.md#development-save-policy).

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *EVE Online* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Corporation Projects & *Legion* Freelance Jobs (player-authored logistical goals with verifiable completion)** | Let communities, guilds, or NPC stewards post clear shared objectives (deliveries, shelter repairs, foraging goals) with explicit verifiable terms and rewards | Avoid ambiguous eligibility or unfunded promises that let leaders exploit contributors | [Durable agreements (proposed DG22)](../../../../docs/worlds/base/durable-agreements.md) · [Shared campaigns (proposed DG34)](../../../../docs/worlds/base/shared-campaigns.md) · [Player-created content essay](../essays/player-created-content-modding-and-marketplaces.md#45-player-created-objectives-are-content-too) |
| **SKINR separating free drafting from irreversible sequencing/production** | Keep experimentation and previewing cheap and reversible before players commit scarce materials or share creations with others | Preserve author attribution cleanly on remixes/copies rather than stripping provenance upon save | [Invention workshop tools](../../../../docs/invention-workshop-tools.md) · [Player-created content essay](../essays/player-created-content-modding-and-marketplaces.md#42-skinr-separates-designing-from-producing-a-tradable-object) |
| **Monthly Economic Reports & real item destruction sinks** | Monitor resource faucets/sinks explicitly in shared worlds so crafting stays meaningful instead of saturating into worthless surplus | Do not require cruel newcomer ganking or spreadsheet-heavy UI walls to keep an economy alive | [Changing supplies (proposed DG19)](../../../../docs/worlds/base/changing-supplies.md) · [UI design brief](../../../../docs/ui-design-brief.md) |
| **Core sandbox durability vs. spin-off dilution (2026 buyout lesson)** | Keep Open Legend laser-focused on its core living-world simulation rather than scattering energy across speculative side platforms | Never charge $20/mo subscription walls or lock core progression behind decade-long passive real-time wait timers | [Gameplay priorities](../../../../docs/repertoires/gameplay-priorities.md) · [Initial commercial offer brief](../../../../docs/projects/initial-commercial-offer-decision-brief.md) · [Simulation time](../../../../docs/simulation-time.md) · [Production & platform pitfalls](../essays/production-and-platform-pitfalls.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (Fenris Creations [formerly CCP Games] Reykjavík, Hilmar Pétursson, 2018 Pearl Abyss → May 6, 2026 ~$120M MBO & rebrand + Google DeepMind minority equity & offline training environment, Stackless Python/Carbon/Trinity, Steam `8500`, 2003–2026 expansions incl. *Legion* May 2025, *Catalyst* Nov 2025, *Cradle of War* Jun 2026, *Fractured Skies* Nov 2026, first-session vs. established play) |
| **R02** | §2 (single-shard Tranquility, 10% TiDi, passive Skill Queue, 100% player economy/Jita, High/Low/Nullsec/Wormholes, SKINR/Corp Projects/Freelance Jobs, CSM/MER, absences) |
| **R03** | §3 (ships-as-ammo, implants/clones, ISK/PLEX/Jita/MER/CSM, Sov Hubs/Skyhooks/SKINR/Projects) |
| **R04** | §4 (macroeconomic sinks, B-R5RB/M2-XFE/GHSC stakes, ship/implant/clone/insurance loss loop, $19.99 Omega & newcomer intimidation) |
| **R05** | §5 (6 constructed situations including Burn Jita hauling, Corporation Projects & *Legion* Freelance Jobs for *Cradle of War*, Alpha→Omega exploration, 10% TiDi siege, onboarding spreadsheet wall, and 2026 buyout markdown) |
| **R06** | §6 (pure human single-shard sociology, static NPCs, May 2026 DeepMind offline local-server AI partnership) |
| **R07** | §7 (Trinity visual silhouettes, Jón Hallur Haraldsson/*RealX* score, spreadsheet UI reputation) |
| **R08** | §8 (explicit spoiler warning; collapsed EVE Gate, immortal Capsuleers, CONCORD, 4 Empires: Amarr/Caldari/Gallente/Minmatar, Jove, Sleepers, Triglavians, Deathless) |
| **R09** | §9 (23-year evolution, 2009 *Apocrypha*, 2011 *Incarna*, 2016 F2P, May 2026 return to independence) |
| **R10** | §10 (war-chronicle earned media, Fanfest, Andrew Groen *Empires of EVE*) |
| **R11** | §11 (full 9-field October 13 Commercial Evidence Record + Economic explanation: audited CCP consolidated FY24 ~$70.4M → FY25 $70.3M [vs. narrower $60.2M `CCP ehf.` slice], ~+8% YoY core *EVE* growth, -$14.0M FY25 consolidated net loss, intermittent early-2025 Pearl Abyss *EVE* IP-table omission & May 2026 $120M MBO, 65,303 Tranquility PCU, high-ARPU durability) |
| **R12** | §12 (6+ multi-era named editorial reviews/columns — IGN Ken Bartrum **8.0/10** [Jun 23, 2003], GameSpot Greg Kasavin **6.6/10** [Jun 11, 2003], PC Gamer 2003 55% & Brendan Drain May 31, 2018, Eurogamer **Jim Rossignol** Apr 7, 2008 *Trinity* **8/10**, RPS **Quintin Smith** Jun 24 & Jun 27, 2011 *Incarna*, MMORPG.com GOTY, RPS/MassivelyOP + 23k Steam 72% & enjoyment/abandonment analysis) |
| **R13** | §14 (Open Legend transfer table cross-linked to existing creator essay and owner docs) |
| **R14** | §15 (coverage map, reading routes, annotated source register `[S01]`–`[S23]`, retrieval boundary) |
| **R15** | §13 (explicit `NO` client-modding verdict w/ platform/date gate vs official ESI API, SKINR attribution loss, RMT ban, ESI token-revocation limits, and Corporation Projects) |

### Reading routes
- **Fast route (5 minutes):** §1 (23-year arc, 2025–2026 expansions & May 2026 buyout), §2 (single shard, TiDi & Jita), §5 (situations 1, 2, and 5), §11 ($60M–$70M/yr sandbox durability), and §14 (Open Legend lessons).
- **Creator & API architecture route:** §13 paired with [Player-created content, modding tools and marketplaces](../essays/player-created-content-modding-and-marketplaces.md#4-eve-online-creators-can-design-appearances-markets-and-collective-work).
- **Lore route (spoilers):** §8 only after accepting New Eden cosmology/faction spoilers.

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary: External facts gathered via grounded web search summaries on December 25, 2026 without live client execution or direct out-of-sandbox page scraping. Verified outlets, authors, dates, App IDs, and domains are cited without fabricating URL slugs.*

- **[S01]** *InvestGame* (`investgame.net`), *TechPowerUp* (`techpowerup.com`), *GamesBeat* (`gamesbeat.com`), *PocketGamer.biz*, and *GamesIndustry.biz* (May 2026): **May 2026 Pearl Abyss divestment of CCP Games** via ~$120M management buyout ($100M cash + $20M *EVE Frontier* token rights) to Hilmar Veigar Pétursson & management; reorganization under **Fenris Creations**; **Google DeepMind** minority equity stake and offline local-server *EVE Online* AI training environment.
- **[S02]** Official *EVE Online* Expansion Archives & Patch Notes (`eveonline.com`, `massivelyop.com`, 2024–2026): ***Equinox*** (June 11, 2024 — Sov Hubs, Orbital Skyhooks, SKINR), ***Revenant*** (Nov 12, 2024 — Deathless, Mercenary Dens), ***Legion*** (May 27, 2025 — Freelance Jobs, corporate agency), ***Catalyst*** (Nov 18, 2025 — mining/exploration overhaul, *Prismaticite*, *Pioneer*, *Odysseus*), and ***Theaters of War*** — ***Cradle of War*** (June 9, 2026 — Military Campaigns, *Exordium* non-PvP starter region) & ***Fractured Skies*** (November 10, 2026 — Chapter 2 empire warfare and 24/7 *EVE Vanguard* alpha Military Campaign link).
- **[S03]** Official *EVE Online* Game Guides (`eveonline.com`) & *EVE University Wiki* (`wiki.eveuniversity.org`): single-shard **Tranquility**, 10% **Time Dilation (TiDi)**, real-time offline **Skill Queue**, **Jita 4-4** regional market, **PLEX**, ship/implant/clone/insurance destruction rules, Nullsec Sovereignty, **Monthly Economic Report (MER)**, and elected **Council of Stellar Management (CSM)**.
- **[S04]** *SteamDB* (`steamdb.info`, App ID `8500`) & *EVE Online* launcher docs (`eveonline.com`): Windows/macOS PC distribution, standalone launcher majority vs. Steam minority slice.
- **[S05]** *Wikipedia* (`wikipedia.org`, *EVE Online*): release history and hybrid F2P model overview.
- **[S06]** *Steam Store* (`steampowered.com`, App ID `8500`, late 2026) & *EVE Online* Store (`secure.eveonline.com`): Alpha Clone free tier vs. Omega Clone **$19.99–$20.00/mo** pricing; **23,000+ Steam reviews (~72% Mostly Positive; ~69% Recent)** and recurring player praise/complaints ("spreadsheets in space", ganking, Omega cost).
- **[S07]** *Original Sound Version* (`originalsoundversion.com`): composer **Jón Hallur Haraldsson (*RealX*)** ambient electronic/techno soundtrack (*"Below the Asteroids"*, *"Red Glowing Dust"*, *"All Which Was Lost Has Now Been Regained"*).
- **[S08]** CCP Games Technical Devblogs (`eveonline.com/news`) & *Stackless Python* / *Carbon* architecture documentation: proprietary **Carbon Engine**, **Trinity** graphics renderer, and **Stackless Python** microthread/tasklet server architecture powering Tranquility.
- **[S09]** Official *EVE Fiction* & Universe Lore Portal (`universe.eveonline.com`): collapsed **EVE Gate**, immortal **Capsuleers**, **CONCORD**, the four empires (**Amarr, Caldari, Gallente, Minmatar**), **Jove**, **Sleepers**, **Triglavian Collective**, and **Deathless**.
- **[S10]** Historical *EVE* chronicles (`wikipedia.org`, **Andrew Groen** *Empires of EVE*): January 2014 **Bloodbath of B-R5RB** (~$300k), Dec 2020–Jan 2021 **Massacre at M2-XFE**, 2005 **Guiding Hand Social Club** heist, **Burn Jita** suicide-ganking, Reykjavík **Fanfest**, and former CCP Lead Economist **Dr. Eyjólfur Guðmundsson**.
- **[S11]** *EVE-Offline* (`eve-offline.net`), *SteamDB* (`steamdb.info`), and CCP Third-Party Developer Docs (`developers.eveonline.com`): **65,303** all-time Tranquility PCU (May 5, 2013), 10,600+ Steam peak, official **ESI API** ecosystem (*Pyfa*, *EVE Tycoon*, *zKillboard*), and strict ban on client-side gameplay modding.
- **[S12]** CCP Games audited financial filings & Pearl Abyss KOSDAQ investor disclosures (`investgame.net`, `gamesindustry.biz`, `mmostats.com`, 2018–2026): 2018 acquisition ($225M upfront / up to $425M), historical Pearl Abyss *EVE* IP splits (~85B–92B KRW/yr through Q4 2024, intermittently omitted in early 2025 before the May 2026 divestment), and audited CCP consolidated revenue of **~$70.4M (FY2024) → $70.3M (FY2025)** (distinguishing narrower ~$60.2M `CCP ehf.` FY24 slice), **~+8% YoY (~$4.8M) core *EVE* game revenue growth** (Q4 2025 2nd-highest quarter), and **-$14.0M FY2025 consolidated net loss** driven by *EVE Frontier*/*Vanguard* R&D.
- **[S13]** *Metacritic* (`metacritic.com`): **69 / 100** (2003 base launch) → **~88 / 100** (*Apocrypha*-era re-issued editions).
- **[S14]** Ken Bartrum, *IGN*, *EVE Online: The Second Genesis Review* (June 23, 2003, **8.0 / 10**; updated June 2012, `ign.com`).
- **[S15]** Greg Kasavin, *GameSpot*, *EVE Online: The Second Genesis Review* (June 11, 2003, **6.6 / 10**, `gamespot.com`).
- **[S16]** *PC Gamer* launch review (May 2003, **55%**, `pcgamer.com`): famously panning launch state as *"a desolate wilderness of constellations, space debris, and guesses."*
- **[S17]** Brendan Drain, *PC Gamer*, *EVE Online Re-Review* (May 31, 2018, Unscored, `pcgamer.com`): 15-year retrospective documenting *EVE*'s evolution into an unmatched political sandbox.
- **[S18]** **Jim Rossignol**, *Eurogamer*, *EVE Online: Trinity Review* (April 7, 2008, **8 / 10**, `eurogamer.net`) & **Quintin Smith**, *Rock Paper Shotgun* (June 24, 2011 *"Eve Online Dev Responds To Incarna Anger"* & June 27, 2011 *"Eve Online In Crisis: The EG Coverage"*, `rockpapershotgun.com`).
- **[S19]** *MMORPG.com* (`mmorpg.com`, 2009–2011): March 10, 2009 ***Apocrypha*** wormhole/T3 turning point and multi-year *Game of the Year* / qualitative expansion coverage.
- **[S20]** Brendan Caldwell & Edwin Evans-Thirlwell (*Rock Paper Shotgun*, `rockpapershotgun.com`) and Justin Olivetti (*Massively Overpowered*, `massivelyop.com`): multi-decade reporting on *EVE* espionage, macroeconomics, and 2024–2026 expansions.
- **[S21]** *Epic Games Store* (`epicgames.com`) & *EVE Online* Ships reference (`eveonlineships.com`): platform availability and hull progression tiers.
- **[S22]** *Fenris Creations* corporate announcement (`fenris.com`, May 2026): May 6, 2026 corporate rebrand retiring the CCP Games name and operating directly as Fenris Creations (listed directly as Developer & Publisher on Steam `8500`).
- **[S23]** Existing library research essay: [Player-created content, modding tools and marketplaces](../essays/player-created-content-modding-and-marketplaces.md#4-eve-online-creators-can-design-appearances-markets-and-collective-work) (Oct 14, 2026 — SKINR drafting vs. sequencing, attribution loss on save/remix, Paragon Hub, Corporation Projects, ESI SSO token-revocation limits, and strict anti-modding / anti-RMT ToS).
