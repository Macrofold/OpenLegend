# Going Medieval — full-game research dossier (G198)

**Scope:** Foxy Voxel and Mythwright's single-player 3D multi-story medieval voxel fortress colony simulator (*Going Medieval*, Steam App `1029780`, PC Windows via Steam, Epic Games Store, and GOG), covering its nearly five-year Early Access run (**June 1, 2021** through 16 numbered major updates), **Version 1.0 full release (March 17, 2026)**, and post-launch **Diplomacy Update (`v1.2.10`, October 13, 2026)** through `v1.2.30`. Announced Q1 2027 content (paid DLC ***The Champion's Inn*** and the free ***Horses Update***) is explicitly labeled unshipped. **Research date:** December 25, 2026. **Current pass:** Full R01–R15 + [October 13 economics, enjoyment, lore and creation amendment](../research-economics-engagement-and-creation.md); tracked in the [December 25 scoped ledger](../research-progress-openlegend-adjacent-2026-12-25.md). No firsthand gameplay, source-code audit, or private distributor contract inspection is claimed.

*Going Medieval* is the clearest modern realization of **"3D vertical *RimWorld* meets true medieval castle engineering"**. Built by a ~10-person Serbian indie studio (Foxy Voxel), it takes the familiar job-priority, mood, and seasonal colony survival loop and elevates it across full multi-story voxel z-levels governed by **structural load physics (4-tile unsupported span rule)**, **thermal insulation & ice-cooled underground root cellars**, **dynamic voxel water flow**, **cellular-automata fire**, **3D archery elevation physics**, and **physical research books** stored on library shelves. Crossing **1,000,000+ copies sold** upon its March 2026 1.0 release proves enormous commercial appetite for tactile 3D architectural survival—while its persistent critical contrast against *RimWorld* (**shallower settler social psychology**, **3D pathfinding/line-of-sight snags**, and **late-game multi-z-level CPU lag**) offers crucial architectural and design guidance for Open Legend.

This is desk research and design analysis, not a hands-on playtest or accepted Open Legend contract. Worked situations in §5 are explicitly constructed from documented rules.

---

## 1. Identity, version boundaries, and player promise (R01)

- **Developer & publisher history:** Developed by **Foxy Voxel** (Novi Sad, Serbia; founded 2019 by **Vladimir Živković** [ex-CCO at Eipix Entertainment] and **Nino Rajačić** [ex-Eipix producer/audio lead and composer of *Going Medieval*]; compact **~10-person core team**). Originally launched into Early Access with UK publisher **The Irregular Corporation** (which Epic Games acquired via Tonic Games Group in March 2021); in early-to-mid 2024 publishing transitioned seamlessly to **Mythwright**, the new London indie publisher founded in January 2024 by former Irregular Corporation executives including Stuart Morton. Built in **Unity**. [S02][S03][S05][S06][S08][S09][S10][S11][S12]
- **Platforms & pricing:** Windows PC only (Steam `App ID 1029780`, Epic Games Store, DRM-free GOG; strictly single-player, no official console ports). Launched Early Access at **$24.99 USD**; base price increased permanently to **$29.99 USD** on **February 9, 2026** ahead of 1.0. [S01][S13][S14][S15][S27]
- **Release & expansion arc (2021–2027):**
  - *June 1, 2021 (EA Launch) → 16 Major Updates (2021–2025):* Shelves/Racks (Aug 2021), Merchants & Diplomacy (Oct 2021), Cultivation (Feb 2022), Animals & Pets hauling/combat (Jun 2022), Terraforming & Cats (Nov 2022), Beauty & Comfort (Jan 2023), Social Interactions (Mar 2023), Environment Overhaul (Jun 2023), **Water & Fishing** voxel flow/moats (Nov 2023), **Events & Roles** (May 2024), **Prisoners & Gates** (Oct 2024), **Basic Modding** (Nov 2024), **Fire & Training** cellular fire physics (Dec 2024), **Smarter Enemies & Siege Weapons** (May 2025: player Trebuchets, Onagers, Ballistas + AI siege rework), and **Bandit Camps & Ambushes** (Jul 2025). [S16][S17][S18][S21][S22]
  - ***Version 1.0 Full Release* — March 17, 2026** *(shifted 5 days from March 12)*: Added **Global Stats & Renown** (*Church of Restitution, Oak Brethren, Military, Intellectual, Trading*, plus a hidden track), **6 mutually exclusive Grand Objectives** (endgame victories unlocked at 100% Renown), new single-holder roles (**Sergeant-at-Arms, Broker, Librarian**), **official Steam Workshop**, achievements, and smarter sequential build/mine AI. [S13][S14][S24]
  - **Post-1.0 *Diplomacy Update* (`v1.2.10`, Oct 13, 2026) & `v1.2.30`:** Contacting neighboring settlements for favors/demands, regional market inflation, hireable workers (**hirelings**), and **mercenary companies**. [S25][S26]
  - *Announced Q1 2027 (unshipped):* First paid DLC ***The Champion's Inn*** (taverns, hospitality, tournaments/jousting) alongside free ***Horses Update*** (riding, mounted combat, caravan upgrades). [S25][S27]
- **The player promise:** Guide a handful of survivors in an alternate-history 14th-century Britain where 95% of humanity perished in the Black Death—excavating multi-story cold cellars, engineering load-bearing stone castles across 3D z-levels, brewing ale and safeguarding physical research books, defending battlements with archers and trebuchets, and achieving one of six Grand Objectives. [S13][S28][S31][S35]
- **First session vs. established play:**
  - *First session:* Land with 3 survivors (*A New Life*) or 1 settler + dog (*Lone Wolf*), erect a starter wooden cabin and research table, dig a basic underground storage pit before autumn spoils raw meat, fend off a light bandit skirmish, and stockpile firewood before first snow. [S28][S32]
  - *Established play:* Command a 15–25 settler multi-story limestone keep with raw-dirt/clay ice-cooled root cellars, fireproof libraries holding Theses, separate Oak Brethren and Restitutionist worship spaces, elevated Ballista/Trebuchet ramparts, and Oct 2026 Diplomacy trade caravans/hirelings driving toward 100% Renown in one of six Grand Objectives. [S13][S25][S28][S31]

---

## 2. Player actions and major mechanics (R02)

### 3D Voxel Architecture, Structural Physics & Thermal Cellars

- **Load-bearing stability (4-Tile Span Rule):** Unsupported floors and roofs extend at most **4 tiles** from a load-bearing wall, column, or pillar; the 5th tile collapses. Wooden/stone beams span wide rooms and subterranean caverns; deleting a critical column triggers cascading multi-story structural collapses! [S28]
- **Thermal insulation & ice-cooled cellars:** Seasonal temperatures transfer through earth and masonry by material insulation (**0.95 / 95%** for unmined raw dirt/soil, **0.90 / 90%** for raw clay walls [150 HP], and **0.87 / 87%** for raw limestone walls [300 HP], while refined **clay brick** and **limestone brick** walls trade slightly lower **0.85 / 85%** insulation for 800 HP structural durability—meaning raw excavated earth walls actually insulate subterranean cellars better than finished brick masonry). Isolating underground rooms 1–2+ z-levels down away from torches/stoves creates cold cellars; manufacturing **ice blocks outdoors in winter** and venting cellars below 0°C lets players store ice beside shelves to hold sub-freezing summer temperatures and halt food/ale spoilage for years! [S28]
- **Dynamic water (Update #10) & cellular fire (Update #14):** Voxel-by-voxel fluid flow lets players dig moats and rivers (or accidentally flood their own underground cellars!), while cellular fire models per-object flammability, rain/wetness suppression, heat hazards, firefighting, and incendiary arrows/oil trebuchets. [S18][S21][S22]

### Settler simulation, priorities, schedules, and specialized rooms

- **Job Priority Matrix (1–5) & 24-Hour Schedules:** Priority **1 = highest, 5 = lowest**, ties break strictly **left-to-right** across columns; hourly schedules assign **Sleep, Work, Leisure, or Anytime**. Injured settlers use **Convalesce** (Priority 1 best practice) paired with **Tend** medics and Apothecary herbal poultices. [S29][S30]
- **Needs, Passions & Faith:** Settlers track skills, **passions** (star XP/mood boosts vs. dislikes), traits, hunger, warmth, sleep, alcohol (ale/beer/wine/mead), leisure, aesthetics, and a **1–100 Religion Spectrum** splitting **Oak Brethren** (1–50, nature/Druid/Ritual Circles) from **Church of Restitution** (51–100, civilization/Chaplain/Lecterns & bread-wine sermons)—where placing opposing shrines nearby creates friction and severe neglect triggers **rebellions**. [S29][S30]
- **Physical Book Research & Room Bonuses:** Tech progression relies on physical shelved books—**Chronicles → Textbooks → Theses**—kept as a cumulative allocated pool: fire or raids destroying your library do not unlearn existing unlocks, but create a **book deficit** that halts all future research until the lost volumes are rewritten! Functional enclosed rooms grant explicit bonuses visible via overlays: **Library (+20% research)**, **Workshop (+20% crafting)**, **Kitchen (+20% cooking/butchering)**, **Great Hall** (≥50 tiles, tables/chairs/banners/torches → lasting post-meal mood buff), and **Chapels/Temples**. [S31]

### Seasons, vertical combat, siege engines, and diplomacy

- **Scenarios, Maps & Seasons:** *A New Life* (3 settlers), *Lone Wolf* (1 settler + dog), custom scenarios across *Valley, Hillside, Mountain,* and *Marsh* maps through ~12-day four-season cycles. [S32]
- **True 3D vertical combat & sieges:** Higher castle walls/towers grant concrete **archery range, line-of-sight, and damage advantages** through merlons/windows, backed by traps, moats, ports/gates, prisons/captives, and Update #15's **Trebuchets** (stone, flammable oil, Greek fire), **Onagers**, and **Ballistas**—plus Update #15's rework forcing enemy AI to advance and build trebuchets within range rather than sniping from map edges. [S17][S21][S26]
- **Regional map & Diplomacy (`v1.2.10`):** Outgoing trade/raid caravans (boosted by cattle/asses and trained hauling/combat pets), bandit camps/ambushes, prisoner ransom/recruitment, regional market inflation, diplomatic favors/demands, hirelings, and mercenaries. [S21][S25][S26]
- **Explicit mechanical absences:** **Strictly single-player** (no official multiplayer; external community co-op mod only), **no children, pregnancy, or human generational aging** (deliberately excluded by Foxy Voxel due to dark survival/raid/cannibalism ethics), and **no horses through 1.0** (slated for Q1 2027). [S25][S27]

---

## 3. Items, entities, and composition (R03)

- **Six Crafted Quality Tiers:** **Flimsy → Sturdy → Good → Fine → Superior → Flawless**, scaling durability, combat performance, room beauty, and trade value directly by craftsman skill. [S32]
- **Fermentation & Preservation Chains:** **Barley**, **redcurrants** (and apples), and **honey** process through **Brewing Stations** and **Fermenting Stations** into **ale, beer, wine, and mead**—requiring cool cellars (5–10°C) to ferment and age cleanly rather than souring into **vinegar** (used for pickling and Advanced Healing Kits)—while **Spirit Distilleries** distill fermented drinks or organic materials into non-spoiling **Pure Alcohol / Aqua Vitae**. [S28][S30]
- **Physical Research Artifacts:** Chronicles, Textbooks, and Theses occupy finite shelf capacity and can burn in cellular fires or be stolen, turning libraries into strategic vaults. [S22][S31]

---

## 4. Progression, fictional economy, time, and replay loops (R04)

- **Fictional economy:** Internally labor-and-spoilage driven; externally linked via visiting merchants, outgoing regional caravans, prisoner ransoms, and Oct 2026's **market inflation**, hirelings, and mercenary companies. [S21][S25][S26]
- **Endgame closure, loss & voluntary restart boundaries (1.0 Grand Objectives):** Prior to 1.0, runs lacked formal victory conditions; March 2026's 1.0 introduced **Global Stats & Renown** across six paths culminating in **6 mutually exclusive Grand Objectives** (giving builders and conquerors concrete campaign finishes alongside endless sandbox mode). Settler deaths permanently remove trained specialists and drop mood across friends/allies; colony wipes or ruined fires end the settlement (unless reloading an earlier save); and voluntary fresh-map restarts carry zero meta-progression—players restart to explore contrasting terrain constraints (*Mountain* vs. *Marsh* vs. *Hillside*), harder scenarios (*Lone Wolf*), or major expansions (*Diplomacy*, announced Q1 2027 *Horses*). [S13][S24][S25][S32]
- **Business model separation:** Clean single-purchase PC model ($24.99 EA → $29.99 1.0; DRM-free GOG + Steam + EGS) funding 16 free EA updates and the free Oct 2026 Diplomacy Update, with its first optional paid DLC (*The Champion's Inn*) slated for Q1 2027 alongside a free Horses Update. [S14][S15][S25]

---

## 5. Worked interactions and concrete situations (R05)

*All seven situations below are explicitly constructed from documented 1.0–`v1.2.30` rules; they are not firsthand play logs.*

1. **Engineering an ice-buffered subterranean root cellar (raw earth/clay insulation + winter venting)**
   - *Intention:* Preserve summer butchered venison and aged wine across heatwaves without rot.
   - *Conditions:* Mountain or Hillside settlement; winter freeze active; unmined subterranean dirt (~95% insulation) or raw clay walls (~90% insulation; clay/limestone brick trades down to 85% for 800 HP) and beams ready.
   - *Actions:* Excavate two z-levels down, span the ceiling safely within the **4-tile span rule** using stone pillars/beams, keep excavated dirt walls intact (or line exposed gaps with raw clay walls), keep all torches/stoves out, manufacture **ice blocks** outdoors in winter, vent freezing winter air inside, seal doors, and stock ice beside wooden food shelves.
   - *Interaction:* Material thermal insulation + structural beam physics + seasonal weather + ice thermal buffering keep interior temperatures near 0°C through August heatwaves.
   - *Result → Next decision:* Eliminates summer starvation panics so workers focus on stone keeps and thesis research.
   - *Limitation/counterexample:* Accidentally breaching a nearby river voxel layer while digging deeper can flood the cellar instantly via Update #10 fluid physics. [S21][S28]

2. **Cascading castle collapse during mid-game renovation**
   - *Intention:* Widen the ground-floor Great Hall to hit the 50-tile requirement for lasting meal mood buffs.
   - *Conditions:* Three-story limestone tower already built overhead with Library and bedrooms on floors 2–3.
   - *Actions:* Order builders to dismantle a central supporting column without placing temporary horizontal beams first.
   - *Interaction:* Exceeding the 4-tile unsupported span triggers immediate vertical structural collapse, crashing bedrooms and Library shelves onto ground-floor settlers.
   - *Result → Next decision:* Rush Priority-1 **Tend** medics to rescue injured workers and rebuild load-bearing arches—plus rewrite burned/destroyed research Chronicles.
   - *Limitation/counterexample:* Structural physics make engineering genuinely thrilling, though multi-story blueprint clutter can make stability overlays tricky to read in dense keeps. [S28][S31][S04]

3. **Vertical archery elevation vs. enemy siege trebuchets (Update #15+)**
   - *Intention:* Repel a heavily armored late-game raid constructing siege trebuchets outside the curtain wall.
   - *Conditions:* Three-story stone gatehouse with merlons, player-built Ballistas on high ramparts, Greek-fire Trebuchet in the courtyard, and an outer dug moat.
   - *Actions:* Station high-Marksman archers on third-floor battlements (gaining 3D height range/damage bonuses), fire Ballistas downrange to shatter enemy trebuchet crews as they advance into build range, and launch flammable oil against wooden siege frames.
   - *Interaction:* True 3D elevation + cellular fire + Update #15 AI siege proximity turn architectural geometry directly into tactical defense.
   - *Result → Next decision:* Capture downed raiders in designated Prison cells under the Prison Warden to recruit skilled workers or ransom for silver.
   - *Limitation/counterexample:* Complex vertical towers and moats still trigger recurring Steam complaints about archers reporting *"Can't find a clear path to target"* or raiders stalling into exploitable kill-box patterns. [S17][S21][S26][S34]

4. **Managing a religious schism (Oak Brethren vs. Church of Restitution)**
   - *Intention:* Keep colony mood stable after rescuing three zealous Restitutionist refugees into an Oak Brethren settlement.
   - *Conditions:* Existing Oak Brethren Ritual Circle and Druid; incoming settlers sit at 85+ on the faith spectrum.
   - *Actions:* Build a physically separated Restitutionist Chapel with Lectern, bread, and wine (avoiding proximity friction debuffs), appoint a Chaplain for sermons, and monitor social logs as settlers interact around Great Hall tables.
   - *Interaction:* Architectural zoning + single-holder roles (Druid/Chaplain) + faith spectrum mechanics turn ideological diversity into spatial and social design.
   - *Result → Next decision:* Accumulate Renown toward a religious **Grand Objective** (1.0 victory path) without triggering faith riots.
   - *Limitation/counterexample:* Critics (*GameStar*) and players note that even with religion and Update #8 chats, interpersonal feuds and dramatic betrayal arcs stay far tamer than *RimWorld*. [S13][S20][S29][S34][S45]

5. **Library fire threatening colony technology (Update #14)**
   - *Intention:* Save late-game Theses and Textbooks after incendiary raid arrows ignite a timber wing.
   - *Conditions:* Wooden-roofed Library housing all colony research books; dry summer weather (zero rain wetness suppression).
   - *Actions:* Rally idle settlers onto emergency firefighting, demolish a wooden bridge/wall segment as a firebreak, and rebuild the Library vault out of low-flammability limestone/clay brick.
   - *Interaction:* Cellular fire propagation + physical research books make architectural fireproofing a tangible knowledge-preservation problem.
   - *Result → Next decision:* Fireproof storage vaults become standard design for both Libraries and Armories.
   - *Limitation/counterexample:* Players caught off guard by Update #14 fire mechanics can suffer a crippling **book deficit** if all books sit in one wooden hut—locking out all future research unlocks until settlers rewrite the missing volumes (though already-unlocked technologies are not unlearned). [S22][S31]

6. **Navigating regional inflation with hirelings and mercenaries (Oct 2026 `v1.2.10`)**
   - *Intention:* Complete a stone cathedral Grand Objective before winter without starving the farm workforce.
   - *Conditions:* *Diplomacy Update* (`v1.2.10`); strong trade relations with neighboring settlements; abundant Flawless iron exports.
   - *Actions:* Export diverse goods (managing regional market inflation so single-commodity prices don't crash), call in diplomatic favors, hire temporary **hirelings** for seasonal masonry/harvest peaks, and pay a **mercenary company** to handle a rival bandit camp ambush.
   - *Interaction:* External diplomacy + inflation dynamics + temporary labor markets prevent mid-game population ceilings from stalling grand projects.
   - *Result → Next decision:* Hit 100% Renown in Trading or Architecture and close the campaign via a Grand Objective.
   - *Limitation/counterexample:* Expanding settlement headcount with hirelings and complex multi-z-level paths exacerbates late-game CPU stuttering on big maps. [S25][S26][S34]

7. **Late-game 3D pathfinding lag & *RimWorld* social-depth contrast (counterexample)**
   - *Intention:* Run a sprawling 25-settler multi-story fortress with moats, bridges, and deep mines through Year 6.
   - *Conditions:* Dense multi-z-level voxel map with heavy terraforming, flowing water, animals, and complex stairways.
   - *Actions:* Watch settlers stall or take circuitous routes while FPS drops during large raids, and notice that once food, warmth, and wine are automated, colonists rarely generate shocking *RimWorld*-style personal tragedies or feuds.
   - *Interaction:* 3D voxel pathfinding complexity scales steeply with verticality, while calmer social simulation reduces late-game narrative urgency.
   - *Result → Next decision:* Conclude via a 1.0 Grand Objective or restart a fresh *Lone Wolf* Mountain run—confirming *Rock Paper Shotgun*'s verdict as a *"buildier, friendlier RimWorld spinoff."* [S34][S47][S50]

---

## 6. People, AI, social systems, and multiplayer (R06)

- **Competent colony workers, milder personalities:** Settlers run reliable 1–5 priority queues, hourly schedules, medical tending, animal hauling, proximity Speechcraft chats (Update #8), unique roles (Bard, Chaplain, Druid, Prison Warden, Sergeant-at-Arms, Broker, Librarian), and Oak Brethren vs. Restitutionist faith devotion. Yet both *GameStar* and Steam players agree colonists feel closer to capable medieval craftspeople with mood meters than volatile *RimWorld* soap-opera protagonists. [S20][S21][S24][S29][S34][S45]
- **Multiplayer absence:** Strictly single-player officially (though an external community *Going Medieval Co-op Mod* exists via BepInEx). [S27][S42]

---

## 7. Art, audio, interface, and feel (R07)

- **Warm low-poly 3D clarity:** Stylized, readable low-poly medieval art with expressive seasonal shifts, voxel water, cellular fire, and essential **vertical z-level camera slicing** paired with Room, Stability, and Temperature overlays—making 3D multi-story construction far more intuitive than raw ASCII or awkward isometric layers. [S07][S22][S28][S31]
- **Audio:** Pastoral acoustic/string medieval soundtrack dynamically shifting into tense raid percussion, composed in-house by studio co-founder **Nino Rajačić**. [S07]
- **UI strengths & friction:** Clean, approachable onboarding (*GameGrin*), though *IGN France* flagged ergonomic limits around bulk-prioritizing task sequences and early reviews noted blueprint clutter across multi-story builds. [S44][S47][S04]

---

## 8. Story, narrative, and historical premise (R08 — Light Setting & Grand Objective Spoilers)

*Warning: Light setting and 1.0 Grand Objective spoilers below; Going Medieval has no linear scripted campaign plot.*

- **Post-Black Death alternate history (1346–1353):** Set in an alternate 14th-century Britain where the Black Death compounded by famine, institutional collapse, and sectarian fracture wiped out **95% of humanity**, erasing feudal states and returning the island to untamed wilderness. [S13][S35]
- **Rival faiths, regional factions & institutions:** Survivors divide along a live **1–100 Religion Spectrum** between the nature-revering **Oak Brethren** (Druids, open-air Ritual Circles, harmony with the reclaimed wilds) and the civilization-restoring **Church of Restitution** (Chaplains, stone Chapels, Lecterns, bread-and-wine sermons asserting moral order over plague ruin). The **October 2026 *Diplomacy Update* (`v1.2.10`)** populated the regional overworld with **12 distinct neighboring NPC factions** (religious orders, trade enclaves, martial warbands, and struggling settlements) engaging in favors, demands, hireling exchanges, and mercenary contracts. [S25][S26][S29]
- **How lore reaches play:** Lore manifests directly through physical **Chronicles, Textbooks, and Theses** authored in Libraries, settler biographies and Speechcraft chats, architectural shrine placement (avoiding faith-proximity friction), and 1.0's **six mutually exclusive Grand Objectives**—allowing each colony to author its own historical outcome (religious ascendancy, scholarly revival, trade dominance, or martial rule). [S13][S24][S29][S31]

---

## 9. Production and development (R09)

- **Compact Serbian veteran studio:** Founded in Novi Sad (2019) by former Eipix Entertainment veterans **Vladimir Živković** (3D/VFX/CCO) and **Nino Rajačić** (production/design/music), **Foxy Voxel** (~10 core developers, early Serbian Innovation Fund grant) used **Unity** to deliver nearly five unbroken years of substantial Early Access updates (16 numbered milestones) into a polished **March 17, 2026 1.0 launch** and free post-launch Diplomacy expansion—while preserving the exact same human publishing leadership across the **The Irregular Corporation → Mythwright** transition. [S02][S03][S05][S06][S10][S12][S13]

---

## 10. Marketing, distribution, promotion, and virality (R10)

- **Instant visual hook & multi-storefront reach:** Pitching *"3D medieval RimWorld with real castles"* drove **175,000+ opening-week copies** in June 2021 across Steam, Epic Games Store, and DRM-free GOG, compounding steadily through 16 transparent roadmap updates to **1,000,000+ Steam wishlists** (Feb 25, 2026) and **1,000,000+ copies sold** by the March 17, 2026 1.0 launch—plus smart scheduling (shifting 1.0 by five days from March 12 to March 17 to dodge a crowded release window). [S13][S14][S36][S37][S38]

---

## 11. Commercial and participation context (R11)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *Going Medieval* Windows PC base game across Steam (`App ID 1029780`), Epic Games Store, and GOG ($24.99 EA → $29.99 from Feb 9, 2026). First paid DLC (*The Champion's Inn*) is unshipped (Q1 2027). |
| **Measurement period** | June 1, 2021 EA launch through **March 17, 2026 1.0 milestone (1,000,000+ copies)** and late-2026 Steam telemetry (~5.5 years). |
| **Metric and currency** | Official disclosed unit & wishlist milestones; Steam CCU & review counts; third-party Steam gross revenue models (USD). **No audited EGS/GOG split, publisher recoupment terms, or studio net profit disclosed.** |
| **Reported results** | **175,000+ copies** in Week 1 (June 2021); **1,000,000+ Steam wishlists** (Feb 25, 2026); **1,000,000+ total copies sold** across PC storefronts confirmed at March 17, 2026 1.0 launch. All-time Steam peak **14,676 CCU** (June 6, 2021); 1.0 surge **~8,075–8,151 CCU** (March 2026); steady tail **~1,500–1,900 daily peak CCU**; **~17,500–22,100+ Steam reviews** (~87–89% positive). [S01][S03][S36][S37][S38][S39][S40][S41] |
| **Estimated revenue** | **Gamalytic (Steam-only)** models **~992,100 copies / ~$19.2M gross** (range $13.2M–$25.2M). Cross-checking the official **1,000,000+ all-PC-storefront copies** against $24.99 EA / $29.99 1.0 pricing with regional tiers and seasonal discounts (illustrative weighted realized price $15 low / $18.50 base / $22 high) yields a bounded **all-PC gross consumer spending range of ~$15.0M (low) / ~$18.5M–$19.5M (base) / ~$22.0M+ (high)** before ~30% (Steam/GOG) / 12% (EGS) storefront cuts, VAT, refunds, and Irregular Corp/Mythwright publishing share. Studio net profit is undisclosed. [S38][S41] |
| **Method and assumptions** | Anchors on the confirmed 1,000,000+ multi-storefront sales milestone cross-checked against Gamalytic's ~$19.2M Steam model (noting Gamalytic is a review-count-derived third-party tracker, not an independent audit), explicitly recognizing that lower Steam review-multiplier tools (~351k–700k Steam) undercount total units across Steam+EGS+GOG. |
| **Confidence and uncertainty** | **High confidence** in 1M+ unit / ~$15M–$22M gross commercial scale and strong commercial viability for a ~10-person Serbian studio; **moderate uncertainty** on exact EGS/GOG shares, actual net profit, and Mythwright/Irregular Corp publishing split. |
| **Costs and sustainability** | Ultra-lean **~10-person studio in Novi Sad, Serbia**, zero live-server hosting overhead (strictly single-player), and early Serbian Innovation Fund grant backing. Generating ~$18M–$20M gross over 5.5 years points to high gross-revenue-to-headcount efficiency for a lean Serbian indie team (actual net profit and publisher terms remain undisclosed), comfortably funding free post-1.0 Diplomacy/Horses updates and 2027 DLC. [S02][S03][S25] |
| **Judgment** | **Outstanding indie commercial success.** Proves a ~10-person team can clear 1M+ copies and ~$19M gross in single-player colony building by adding genuine 3D structural/thermal engineering onto a beloved genre framework and shipping reliably over 5 years. |

### Economic explanation

*Going Medieval*'s multi-million-dollar success rests on four compounding advantages: (1) **crystal-clear category differentiation**—pitching *"3D vertical medieval RimWorld with real castles"* captured both *RimWorld* veterans craving multi-story engineering and casual castle-builders intimidated by *Dwarf Fortress*; (2) **broad three-storefront PC reach** (Steam, Epic Games Store, and DRM-free GOG from launch week) turning an early June 2021 launch window into 175,000+ Week-1 copies; (3) **five years of reliable, non-predatory Early Access delivery** (16 free major updates funded without microtransactions, raising base price modestly from $24.99 → $29.99 only at 1.0 maturity while keeping 1M+ Steam wishlists primed for March 2026); and (4) **ultra-lean Serbian studio economics** (~10 developers in Novi Sad, zero MMO server burn, early Innovation Fund grant), yielding strong gross-revenue efficiency per developer (actual net margins and publisher terms undisclosed). Counterexplanation to preserve: strictly single-player PC-only scope and milder settler soap-opera drama kept *Going Medieval* below *RimWorld*'s mega-hit ceiling, while DRM-free GOG/EGS buyers remained a minority share alongside Steam's dominant Workshop ecosystem. [S02][S03][S13][S36][S38]

---

## 12. Reception, reviews, and player feedback (R12)

### Substantive written editorial reviews (9 distinct outlets; 1.0 Metascore 76 / OpenCritic ~78/100 & 83% recommend)

| Source / edition | What worked for the critic | What resisted or disappointed |
| --- | --- | --- |
| **Hayes Madsen, *CGMagazine* (Mar 17, 2026; v1.0; 80/100)** [S33][S43] | Called it a *"joyously complex survival city builder"* with deeply rewarding food/defense logistics once learned. | Criticized very slow methodical pacing and steep initial learning curve. |
| **Erwan Lafleuriel, *IGN France* (Mar 17, 2026; v1.0; 80/100)** [S33][S44] | Praised as a visually appealing, less-punishing, deeply absorbing peer to *RimWorld* and *Dwarf Fortress*, citing fire physics and architectural freedom (where each finished room/cellar immediately unlocks the next structural ambition). | Cited ergonomic UI gaps (bulk-prioritizing task sequences) and occasional bugs requiring reloads. |
| **Reiner Hauser, *GameStar* (Mar 17, 2026; v1.0; 79/100)** [S33][S45] | Strongly praised free-form 3D castle construction mechanics. | Criticized settlers' day-to-day social/life simulation as merely "average" compared to the building depth. |
| **Fraser Brown, *PC Gamer* (Mar 17, 2026; v1.0 impressions)** [S46] | Celebrated how 5 years of EA lifted it toward *Dwarf Fortress*-grade engineering joy—especially digging deep cellars to stop summer meat spoilage. | Framed its appeal firmly around engineering/building craft rather than dramatic storytelling. |
| **Joshua Render, *GameGrin* (Mar 23, 2026; v1.0; 7/10)** [S47] | Praised approachable onboarding, clean UI, and emergent village backstories. | Noted long-term fatigue—*"over time, it starts to lose the charm and allure that you feel when you first start."* |
| **Wasbir Sadat, *NoobFeed* (Mar 24, 2026; v1.0; 6.8/10)** [S48] | Praised mature 1.0 evolution, true 3D vertical building, cellars, and vertical defenses. | Criticized lingering balance flaws, AI pathfinding quirks, uneven pacing, and steep newcomer complexity. |
| **Steven Mills, *Output Lag* (May 22, 2026; v1.0; 8.5/10)** [S49] | Strongly praised 1.0 depth and completeness after five years of iteration. | Minor genre friction. |
| **Sin Vega, *Rock Paper Shotgun* (Nov 19, 2021; EA)** [S50] | Coined the defining framing: *"a buildier, friendlier RimWorld spinoff"* emphasizing creative castle building over existential dread. | Lower dramatic/psychological intensity than *RimWorld* or *Dwarf Fortress*. |
| **Arron Kluz, *But Why Tho?* (Aug 15, 2021; EA)** [S04] | Praised post-plague premise and fortress-building loop. | Criticized multi-story blueprint visual clutter and then-missing endgame (later solved by 1.0 Grand Objectives). |

### Direct Steam player testimony

*Steam surface snapshots:* **Very Positive (~87%–89% overall; ~88%–92% recent/English)** across **~17,500 (Steam-purchased) to ~22,100+ (all-source/all-language) Steam reviews**. [S01][S40][S41]

- **Positive testimony:** Best-in-class 3D castle building and vertical terrain sculpting; deeply gratifying root-cellar and ice-cooling engineering; cozy, forgiving medieval tone; generous 5-year free update history. [S34]
- **Negative/mixed testimony:** Shallower settler social drama than *RimWorld*; frustrating vertical archer/raider pathfinding (*"Can't find a clear path to target"* on battlements, kill-box meta); late-game multi-z-level CPU stuttering; and long 5-year Early Access wait prior to 1.0. [S21][S34]

### Why play is enjoyable, compelling, repetitive, or abandoned

- **The architectural-engineering loop:** Goal (*keep summer venison from spoiling or survive a trebuchet siege*) → physical 3D spatial planning (4-tile spans, raw-earth/clay insulation, ice vents, moat channels) → immediate visual feedback via Stability/Temperature overlays → durable castle transformation → scaling toward a 1.0 Grand Objective. That tight physical feedback makes every built room feel genuinely earned. [S28][S46]
- **Where engagement fades:** As *GameGrin* and *GameStar* observed, once food preservation and vertical ramparts are solved, milder settler social psychology produces fewer unscripted interpersonal twists than *RimWorld*, while 3D multi-z-level pathfinding glitches and late-game CPU stuttering push veterans toward closing via a Grand Objective or restarting fresh terrain challenges. [S34][S45][S47]

---

## 13. Creation, modding, and R15 investigation (R15)

**R15 Applicability Gate: YES — sustained moderate dual-track PC modding scene (assessed December 25, 2026).** Split cleanly between official **native JSON/asset modding + Steam Workshop** (rolled out Nov 2024 → May 2025 → **Steam Workshop at 1.0 on March 17, 2026** with patch-version branching) and **140+ Nexus Mods** utilizing **BepInEx 5 (x64) + Harmony** C# `.dll` plugins. [S18][S19][S23][S42]

### 1. Three-level creation distinction, platform vs. creator boundary, representative work, workflows, governance, and incentives

- **Level 1 — Native play & scenario authoring:** Multi-story 3D castle construction, voxel terrain sculpting, cellar/moat engineering, and custom starting-scenario rules built directly inside vanilla play. [S16][S18][S28][S32]
- **Level 2 — Official data & asset packs:** Native JSON definitions, custom 3D meshes, sprites, and textures distributed via Steam Workshop (launched March 17, 2026 with patch-version branching). [S18][S19][S23]
- **Level 3 — Unofficial compiled code plugins:** External **BepInEx 5 (x64) + Harmony** C# `.dll` hooks (*Going Medieval Co-op Mod*, character editors, smart haulers) distributed via Nexus Mods. [S19][S42]

| Platform / engine provides (*Going Medieval*) | Mod creator must supply |
| --- | --- |
| Native JSON/data modding, custom mesh/sprite/texture pipeline, **Steam Workshop** with version branching (Mar 2026) | Architectural packs (*Better Walls, TowerElements, Vaulted Ceiling*), scenarios, localizations, balance edits |
| Unity runtime | Unofficial **BepInEx 5 + Harmony** `.dll` hooks (*Going Medieval Co-op Mod*, character editors, smart haulers, bugfix packs) and patch upkeep |

- **Representative community work (R15.3):** Native JSON/asset architectural packs (*Better Walls*, *TowerElements*, *Vaulted Ceiling* extending medieval masonry vocabularies); native ecology/QoL data tweaks (*Wild Growth*, *Wild Orchards*, *Wild Crop Recovery*, *Faster Repairs*) by prolific Nexus creator ***Gomisan***; ***Walalala's Character Editor*** (in-depth settler trait/skill customization); animal/stockpile logistics tweaks; and the ambitious external BepInEx ***Going Medieval Co-op Mod*** adding unofficial multiplayer to a strictly single-player engine. [S19][S42]
- **Mod vs. compatibility patch vs. collection & constructed workflows (R15.2):** Official JSON data mods override or extend recipe/building definitions cleanly; compatibility patches merge overlapping JSON keys across competing architectural packs; and Steam Workshop Collections / Vortex profiles pin compatible modlists. *Official novice path:* Author JSON perk/building definitions and custom meshes/textures under Phase 1–2 official modding specs, verify via the in-game mod menu across a seasonal load/save, and publish to Steam Workshop with patch-version branching tags. *Expert code path:* Install BepInEx 5 (x64) beside `Going Medieval.exe`, compile a Harmony C# plugin into `BepInEx/plugins/`, test against 3D pathing/UI, publish to Nexus Mods, and maintain offsets across `v1.2.xx` and 2027 DLC updates. Mod authors own pack and plugin bug reports while Foxy Voxel owns native JSON loader and engine bugs. [S23][S19][S42]
- **Composition, durability & failure modes (R15.4):** Official version-branched Workshop tags insulate JSON packs from silent schema drift, yet overlapping JSON table edits still obey strict load-order precedence, removing custom block/building mods mid-save can leave structural voids or corrupt multi-story saves, and Harmony `.dll` plugins regularly break on major releases (`v1.0` → `v1.2.10` *Diplomacy* → Q1 2027 *Horses*). [S19][S42]
- **Distribution governance, storefront asymmetry & IP boundaries (R15.5):** **Steam Workshop** (launched Mar 17, 2026) provides one-click Steam discovery and Valve Subscriber Agreement moderation—creating a notable **platform asymmetry** where DRM-free **GOG** and **Epic Games Store** buyers lack native Workshop integration and rely on manual **Nexus Mods** downloads (where Nexus enforces DLL malware scanning, author-set redistribution permissions, and IP takedown rules). [S15][S19][S42]
- **Creator incentives & unpaid production (R15.6):** All Workshop and Nexus mods are free to players, built by **unpaid volunteer creators** driven by expanding architectural styles (*Vaulted Ceiling*, *TowerElements*), QoL polish, and co-op experimentation; no paid-mod store exists, and authors absorb ongoing version-branch maintenance voluntarily. [S19][S42]
- **Open Legend transfer (R15.7):** Native JSON + asset packs with version-branched discovery align cleanly with Open Legend's trusted-data philosophy, whereas external Harmony DLL injection remains strictly outside Open Legend's trust boundary ([Boundaries](../../../../AGENTS.md#boundaries)), Open Legend avoids legacy save-migration scaffolding during active development ([Development save policy](../../../../AGENTS.md#development-save-policy)), and Open Legend should avoid locking non-Steam players out of creator-pack discovery.

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *Going Medieval* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Material thermal insulation + ice-buffered cellars + structural spans** | Future hypothesis beyond Main's current light canopies/wattle walls and proposed clay-firing/food-aging profiles: explore whether enclosed-room thermal/spoilage rules justify their navigation and complexity costs | Avoid opaque multi-story blueprint clutter or silent 3D pathfinding failures around elevated structures | [Editable shelters](../../../../docs/worlds/base/editable-shelters.md) · [Heat and materials (proposed DG20)](../../../../docs/worlds/base/heat-and-materials.md) · [Changing supplies (proposed DG19)](../../../../docs/worlds/base/changing-supplies.md) |
| **Physical research books & fireproof vaults** (Chronicles/Textbooks/Theses that can burn or be stolen) | Directly mirrors Open Legend's grounded knowledge philosophy—making recipes, maps, and records real physical artifacts with spatial stakes | Do not force tedious busywork crafting disposable abstract research tokens; keep knowledge tied to real books, demonstrations, and memory | [Knowledge](../../../../docs/worlds/base/knowledge.md) · [Rewarding expeditions](../../../../docs/worlds/base/rewarding-expeditions.md) |
| **"Buildier, friendlier" architectural triumph vs. shallow social life** (*GameStar* & Steam reviews) | Pinpoints Open Legend's unique sweet spot: combining grounded 3D physical shelters and material survival with *genuinely independent, remembering, conversing residents* | Do not let architectural complexity bloat 3D navmesh CPU costs so heavily that late-game settlements stutter | [Navigation around built structures](../../../../docs/projects/navigation-around-built-structures-tech-design.md) · [Compelling characters](../../../../docs/projects/compelling-characters-feature-spec.md) |
| **Six mutually exclusive 1.0 Grand Objectives** | Shows how optional thematic campaign arcs/milestones give sandbox builders satisfying closure without mandating one linear main quest | Preserve open-ended peaceful life alongside optional shared campaign goals | [Shared campaigns (proposed DG34)](../../../../docs/worlds/base/shared-campaigns.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (Foxy Voxel Novi Sad / ex-Eipix founders, Irregular Corp → Epic → Mythwright transition, Unity, Steam `1029780`, EA Jun 2021 → 16 updates → 1.0 Mar 17, 2026 → Oct 2026 Diplomacy → Q1 2027 DLC/Horses) |
| **R02** | §2 (4-tile structural span, ~95% dirt / 90% raw clay / 87% raw limestone / 85% brick insulation & winter ice cellars, voxel water & cellular fire, 1–5 priority matrix, Oak Brethren vs. Restitution faith, physical book research, room bonuses, 3D archery elevation & trebuchets, absences) |
| **R03** | §3 (6 crafted quality tiers Flimsy→Flawless, cellar-aged alcohol chains, physical research artifacts) |
| **R04** | §4 (caravans/inflation/hirelings/mercenaries, 1.0 6 Grand Objectives, clean B2P + Q1 2027 DLC model) |
| **R05** | §5 (7 labeled constructed cross-system situations including ice cellar, cascading collapse, vertical siege defense, religious schism, library fire, regional inflation, and late-game 3D pathing/social counterexample) |
| **R06** | §6 (colony worker depth vs. *RimWorld* social contrast, single-player boundary) |
| **R07** | §7 (low-poly 3D clarity, z-level camera slicing, Nino Rajačić soundtrack, UI strengths & bulk-priority friction) |
| **R08** | §8 (1346–1353 95%-mortality alternate Black Death Britain, faith rivalry, Renown paths) |
| **R09** | §9 (~10-person Serbian studio, Serbian Innovation Fund, 5-year disciplined EA delivery, Mythwright continuity) |
| **R10** | §10 (175k Week-1 launch → 1M wishlists → 1M copies across Steam/EGS/GOG, 5-day 1.0 launch window shift) |
| **R11** | §11 (October 13 commercial table: 175k → 1M+ official copies, Gamalytic $19.2M / $15M–$22M bounded all-PC gross, ultra-lean Serbian studio ROI) |
| **R12** | §12 (9 named written editorial reviews — Metascore 76 / OpenCritic 83% — plus ~17.5k–22.1k Steam review 87–89% positive vs. pathing/lag/social critiques) |
| **R13** | §14 (Open Legend transfer table mapped to existing owners) |
| **R14** | §15 (coverage map, reading routes, annotated source index `[S01]`–`[S50]` & retrieval boundary) |
| **R15** | §13 (affirmative dual-track PC modding gate: official JSON/asset + March 2026 Steam Workshop + 140+ Nexus BepInEx 5/Harmony mods, constructed workflow, limits) |

### Reading routes

- **Fast route (5 minutes):** §1, §5 (situations 1, 2, 3, and 7), §11 (10-person studio hitting 1M copies), and §14 (Open Legend lessons).
- **3D architecture & physics deep dive:** §§2–3 and §7 (4-tile spans, ice cellars, cellular fire, voxel water, z-level slicing).

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary:* Retrieved via grounded web search summaries and indexed excerpts on December 25, 2026; exact redirect-resolved canonical URLs and full unexcerpted page bodies were not directly fetched outside the search sandbox, and no firsthand gameplay was performed.

- **[S01]** *SteamDB* (`steamdb.info/app/1029780/`): App ID `1029780`, Windows PC listing, ~17.5k Steam-purchased / ~22.1k total reviews (~87%–89% Very Positive).
- **[S02]** Foxy Voxel official site (`foxyvoxel.io`): Novi Sad, Serbia studio founding (2019), ~10-person team, Unity engine.
- **[S03]** Serbian Games Association (`sga.rs`): Foxy Voxel studio profile, Serbian Innovation Fund early grant, and 1M+ sales milestone context.
- **[S04]** Arron Kluz, *But Why Tho?*, *Going Medieval Early Access Review* (Aug 15, 2021, `butwhytho.net`, independent written review).
- **[S05]** *TheOrg* (`theorg.com`) & studio profiles: co-founder Vladimir Živković (ex-CCO, Eipix Entertainment).
- **[S06]** *Play!Zine Serbia*: co-founder Nino Rajačić (ex-Eipix producer/audio lead) and Novi Sad team origins.
- **[S07]** Steam OST listing (`steampowered.com`): Nino Rajačić in-house pastoral/raid soundtrack and low-poly visual design notes.
- **[S08]** *Wikipedia*: *Going Medieval* overview and initial The Irregular Corporation publishing agreement.
- **[S09]** *GamesIndustry.biz* (`gamesindustry.biz`, March 2021): Epic Games acquiring Tonic Games Group / The Irregular Corporation.
- **[S10]** *MCV/Develop* (`mcvuk.com`, Jan 2024): founding of UK indie publisher **Mythwright** by former Irregular Corporation leadership (Stuart Morton).
- **[S11]** *Mythwright* official site (`mythwright.com`): seamless 2024 publishing handoff for *Going Medieval*.
- **[S12]** *GamesBeat* (`gamesbeat.com`): Mythwright publishing leadership continuity preserving Foxy Voxel's roadmap.
- **[S13]** *GamesPress* (`gamespress.com`, March 17, 2026): **Version 1.0 full release** (shifted from March 12), **1,000,000+ copies sold**, Global Stats & Renown, and 6 Grand Objectives.
- **[S14]** Steam Store (`steampowered.com`, Feb 9, 2026): permanent base-price move from **$24.99 → $29.99 USD** ahead of 1.0 launch.
- **[S15]** Epic Games Store (`epicgames.com`) & GOG (`gog.com`): multi-storefront PC availability (including DRM-free GOG, lacking native Steam Workshop).
- **[S16]** *Going Medieval* Wiki (`fandom.com`): EA Updates #1–#8 chronology (Shelves/Racks, Merchants, Cultivation, Animals, Terraforming, Beauty/Comfort, Social Interactions, Environment).
- **[S17]** Steam News (`steampowered.com`, May 2025): Update #15 *Smarter Enemies & Siege Weapons* (player Trebuchets, Onagers, Ballistas; AI siege proximity rework).
- **[S18]** Steam News (`steampowered.com`, Nov 2023 – Nov 2024): Update #10 *Water & Fishing* voxel fluid physics and Basic Modding Phase 1 rollout.
- **[S19]** Steam Workshop (`steamcommunity.com/app/1029780/workshop/`, Mar 17, 2026+): native version-branched Workshop Packs (*Better Walls*, *TowerElements*, *Vaulted Ceiling*).
- **[S20]** Steam News (`steampowered.com`, Mar 2023): Update #8 *Social Interactions* (Speechcraft chats and colony relationships).
- **[S21]** *Going Medieval* Wiki (`goingmedieval.wiki`) & Steam Patch Archives: Updates #11–#16 (*Events & Roles*, *Prisoners & Gates*, *Bandit Camps & Ambushes*, water/moat flooding, pathfinding fixes).
- **[S22]** Steam News (`steampowered.com`, Dec 2024): Update #14 *Fire & Training* (cellular-automata fire propagation, rain/wetness suppression, library fire risk).
- **[S23]** Official Modding Documentation (`steampowered.com`, Nov 2024 – Mar 2026): Phase 1–2 official JSON/mesh/texture modding spec and March 17, 2026 Steam Workshop version-branching launch.
- **[S24]** *TechRaptor* (`techraptor.net`, March 2026): 1.0 coverage detailing Renown tracks, 6 Grand Objectives, and Sergeant-at-Arms/Broker/Librarian roles.
- **[S25]** *AccountShark* (`accountshark.net`) & Steam News (`steampowered.com`, Oct 13, 2026): post-1.0 ***Diplomacy Update* (`v1.2.10`)** adding 12 NPC factions, regional market inflation, hirelings, and mercenaries, plus Q1 2027 *The Champion's Inn* / *Horses Update* announcement.
- **[S26]** *Going Medieval* `v1.2.10–v1.2.30` patch notes (`steampowered.com`, Oct–Dec 2026): diplomatic favors/demands, siege tuning, and stability patches.
- **[S27]** *GamesFinity* (`gamesfinity.com`) & *Simulation Daily* (`simulationdaily.com`, late 2026): Q1 2027 paid DLC ***The Champion's Inn*** and free ***Horses Update*** announcements; explicit confirmation of single-player-only scope and absence of children/aging.
- **[S28]** *Going Medieval* Wiki — Structural & Thermal Physics (`goingmedieval.wiki`, `fandom.com`): 4-tile unsupported span rule, 95% unmined dirt / 90% raw clay / 87% raw limestone / 85% clay- and limestone-brick insulation, and winter ice-cooled subterranean root cellars.
- **[S29]** *EIP Gaming* (`eip.gg`) & Wiki: 1–5 priority matrix (left-to-right tiebreak), 24-hour schedules, Convalesce/Tend, and 1–100 Religion Spectrum (Oak Brethren vs. Church of Restitution).
- **[S30]** Steam Mechanics Guides (`steamcommunity.com`): passions, traits, alcohol fermentation/aging cellars, and religious shrine proximity friction.
- **[S31]** *Going Medieval* Wiki — Research & Rooms (`goingmedieval.wiki`): physical shelved Chronicles/Textbooks/Theses and room bonuses (Library/Workshop/Kitchen +20%, ≥50-tile Great Hall).
- **[S32]** *Going Medieval* Wiki — Scenarios & Items (`goingmedieval.wiki`): *A New Life*, *Lone Wolf*, *Valley/Hillside/Mountain/Marsh* maps, 12-day seasons, and 6 quality tiers (*Flimsy → Flawless*).
- **[S33]** *Metacritic* (`metacritic.com` — **76/100** Metascore) & *OpenCritic* (`opencritic.com` — **~78/100**, **83% recommend**).
- **[S34]** Steam Community user reviews & Reddit (`steamcommunity.com`, `reddit.com`): recurring praise (3D castles, root cellars, cozy tone) vs. recurring criticism (milder social drama than *RimWorld*, vertical archer pathing, late-game z-level CPU lag).
- **[S35]** Official *Going Medieval* premise & press kit (`foxyvoxel.io`, `steampowered.com`): 1346–1353 alternate Black Death 95%-mortality Britain setting.
- **[S36]** Foxy Voxel / Irregular Corp launch disclosure (June 2021, `gamespress.com`): **175,000+ copies sold** in Week 1 across Steam, EGS, and GOG.
- **[S37]** Steam News (`steampowered.com`, Feb 25, 2026): **1,000,000+ Steam wishlists** pre-1.0 milestone.
- **[S38]** *DLH.net* (`dlh.net`) & *GamesPress* (`gamespress.com`, Mar 17, 2026): official **1,000,000+ total copies sold** confirmation across PC storefronts.
- **[S39]** *SteamCharts* (`steamcharts.com`, App `1029780`): 14,676 all-time CCU peak (Jun 6, 2021), ~8.1k 1.0 peak (Mar 2026), and ~1,500–1,900 steady daily peaks.
- **[S40]** *NotebookCheck* (`notebookcheck.net`, Mar 2026): 1.0 launch coverage and ~88%–89% Very Positive Steam consensus.
- **[S41]** *Gamalytic* (`gamalytic.com`, App `1029780`): ~992,100 modeled Steam copies / ~$19.2M gross ($13.2M–$25.2M range).
- **[S42]** Nexus Mods (`nexusmods.com/goingmedieval`): 140+ BepInEx 5/Harmony & JSON mods including *Gomisan* ecology/QoL data packs (*Wild Growth*, *Wild Orchards*, *Faster Repairs*), *Walalala's Character Editor*, and unofficial *Going Medieval Co-op Mod*.
- **[S43]** Hayes Madsen, *CGMagazine*, *Going Medieval 1.0 Review* (Mar 17, 2026, **80/100**, `cgmagonline.com`, independent written review).
- **[S44]** Erwan Lafleuriel, *IGN France*, *Going Medieval 1.0 Test* (Mar 17, 2026, **80/100**, `ign.com`, independent written review).
- **[S45]** Reiner Hauser, *GameStar*, *Going Medieval 1.0 Test* (Mar 17, 2026, **79/100**, `gamestar.de`, indexed on `metacritic.com`, independent written review).
- **[S46]** Fraser Brown, *PC Gamer*, *Going Medieval 1.0 impressions* (Mar 17, 2026, unscored, `pcgamer.com`, independent written editorial).
- **[S47]** Joshua Render, *GameGrin*, *Going Medieval 1.0 Review* (Mar 23, 2026, **7/10**, `gamegrin.com`, independent written review).
- **[S48]** Wasbir Sadat ("Sabi"), *NoobFeed*, *Going Medieval 1.0 Review* (Mar 24, 2026, **6.8/10**, `noobfeed.com`, independent written review).
- **[S49]** Steven Mills, *Output Lag*, *Going Medieval 1.0 Review* (May 22, 2026, **8.5/10**, `outputlag.com`, independent written review).
- **[S50]** Sin Vega, *Rock Paper Shotgun*, *Going Medieval Early Access review* (Nov 19, 2021, unscored — *"a buildier, friendlier RimWorld spinoff"*, `rockpapershotgun.com`, independent written editorial).
