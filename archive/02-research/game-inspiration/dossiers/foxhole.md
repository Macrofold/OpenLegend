# Foxhole — Game Research Dossier (G206)

[Library](../README.md) · [Roster](../research-roster.md) · [Requirements](../research-requirements.md) · [Run ledger](../research-progress-openlegend-adjacent-2026-12-25.md)

---

## 1. Identity, versions, and scope (R01)

- **Title:** *Foxhole* (Steam App ID `505460`) `[S01][S03]`
- **Developer & Publisher:** **Siege Camp** (independent studio in Toronto, Canada; originally founded as **Clapfoot Inc.** by co-founders **Mark Ng** and **Alkas Baybas**, with **Julian Lancaster** serving as concept artist / art director) `[S03]`
- **Engine:** Custom-modified **Unreal Engine 4** driving a top-down isometric, multi-hex persistent war world `[S03]`. *(Sibling contrast: Siege Camp's upcoming medieval persistent MMO, ***Anvil Empires***, moves onto the studio's proprietary **R2 Engine**, built to support up to 1,000+ local concurrent players in a seamless medieval settlement/siege simulation `[S02][S03]`.)*
- **Pricing & Business Model:** **Buy-to-Play ($29.99 USD standard)** with **zero subscriptions, zero paid gameplay DLC, and zero in-game cash shop**; discounted 40%–45% around major free expansion drops. On **February 9, 2026** (alongside *Airborne*), Siege Camp added a single optional cosmetic/digital-extras ***Foxhole - Supporters Edition*** DLC ($19.99 USD standalone; $49.98 list bundled with base game: digital artbook, soundtrack, and supporter badge) with zero gameplay impact `[S01]`.
- **Release & Major Era Timeline (2017–Late 2026):**
  - **July 27, 2017:** Steam Early Access launch `[S04]`.
  - **2018–2021 Early Access Milestones:** War 19 *"Jade Cove Missile Crisis"* (Dec 2018); *Entrenched* (2021 — underground bunker networks, entrenchment overhaul) `[S04][S17]`.
  - **January–March 2022:** Historic **49-day L.O.G.I. player logistics strike** (~1,800 supply players protesting logistics burnout) reshaping developer-community communication and 1.0 priorities `[S15][S16]`.
  - **September 28, 2022 (Version 1.0 — *Inferno*):** Exited Early Access adding player-built **trains**, modular industrial **Facilities**, and flamethrowers `[S04][S17]`.
  - **2023–2024 (*Naval Warfare* & Infantry Updates):** Player-crewed naval destroyers, submarines, amphibious landings, and expanded marine logistics `[S01][S04]`.
  - **February 9, 2026 (*Airborne* Update):** Landmark vertical expansion (deliberately delayed from summer 2025 to refine building & flight) adding multi-crew **fighter planes, bombers, reconnaissance aircraft**, player-built **airfields/hangars**, refueling/rearming ground crews, aviation fuel supply chains, and behind-the-lines **paratrooper drops** `[S01]`.
  - **Mid-2026 (Update 64) & December 2026 (*Engines of War*):** Mid-2026 Update 64 refined airborne/logistics balance, followed by December 2026's ***Engines of War*** expansion adding dedicated anti-air tanks, rocket ground-attack aircraft, torpedo bombers, and heavy concrete-mixer trucks `[S01]`.
- **Scope Boundary:** Covers *Foxhole* from Early Access through late-2026's *Airborne* and *Engines of War* era, explicitly contrasting Siege Camp's medieval sibling ***Anvil Empires*** where relevant to Open Legend's medieval world.

---

## 2. Core mechanics and design absences (R02)

*Foxhole* is the purest realization of a **100% player-manufactured, player-constructed, player-supplied persistent world** in commercial gaming—where even spawning on the front line requires a real person to have manufactured and trucked in a "Soldier Supply" (shirt) `[S01][S02]`.

### Core Systems
1. **End-to-End Player-Run Logistics ("Logi"):**
   - Every rifle, magazine, bandage, uniform/spawn ticket ("shirt"), sandbag, tank, destroyer, and bomber is mined as raw salvage/components/oil, refined at backline refineries, manufactured into crates in factories or player-built Facilities, and physically hauled via **trucks, flatbed cranes, player-laid railways, cargo ships, or air-crew supply chains** across hex borders to frontline bunker bases `[S01][S02]`.
   - Without steady Logi deliveries, an active frontline literally runs out of bullets and respawn tickets within minutes `[S01]`.
2. **Modular Construction, Industrial Facilities & Decay Upkeep:**
   - Engineers dig trenches and modular **bunker complexes** (straight pieces, corners, engine rooms, hospitals), upgrading wood into cured **concrete fortresses** `[S01][S06]`.
   - **Garrison AI:** Upgraded bunkers linked to active base supply gain **Small / Large Garrison** status, unlocking automated AI rifle, machine-gun, and anti-tank pillbox fire so fronts remain defensible overnight when human defenders sleep `[S06]`.
   - **Industrial Facilities (1.0 *Inferno*+):** Sprawling player-designed factory parks refining oil, cooking concrete, and assembling battle tanks, capital warships, and aircraft `[S01]`.
   - **Msupps (Maintenance Supplies):** Every built structure decays continuously unless supplied with player-crafted **Msupps** via nearby bases or Maintenance Tunnels—preventing infinite server lag while creating notorious builder upkeep burnout `[S02][S06]`.
3. **Combined-Arms Multi-Crew Land, Sea & Air Warfare (2026):**
   - Heavy armor, artillery batteries, destroyers, submarines, and (as of Feb 9, 2026) **Airborne** fighter/bomber squadrons require real multi-player crews (drivers, spotters, loaders, gunners, pilots, ground refueling crews) coordinating over proximity voice chat `[S01]`.
4. **Faction-Wide Tech Tree & Social Commendation Progression:**
   - **No RPG character levels or personal skill stats.** Progression is strictly **communal** (scrappers gather rare Aluminum/Iron fragments to unlock faction-wide wartime Tech Tree tiers) and **social** (players award **Commends** via the `F1` menu to helpful medics, builders, and logi drivers, raising visual military **Rank** from Private up to Field Marshal) `[S06]`.
5. **Multi-Week Persistent Wars & Shards:**
   - Continuous 24/7 wars spanning weeks or months between two asymmetric factions (**Wardens** vs. **Colonials**) across a hex-grid continent until victory towns fall; runs on primary veteran shard **Able** plus overflow/beginner-friendly shard **Charlie** during major update surges `[S03][S06]`.

### Explicit Design Absences
- **Zero NPC economies, zero AI traders, zero autonomous living towns, and zero RPG character progression:** Every non-garrison action belongs to human players; AI exists solely as static defensive bunker fire (`Garrison AI`) protecting empty fortifications overnight `[S01][S06]`.
- **Zero pay-to-win, zero paid gameplay DLC, and zero in-game cash shop:** Monetized solely via the $29.99 base game plus one optional non-gameplay $19.99 USD *Supporters Edition* artbook/OST/badge DLC introduced February 9, 2026 `[S01]`.
- **Zero permanent multi-war personal property:** Everything built, fortified, and manufactured resets completely at the start of the next war `[S02]`.
- **Zero official gameplay modding or private servers** `[S02]`.

---

## 3. Items, entities, and systemic composition (R03)

| System Layer | Representative Entities & Items | Systemic Coupling |
| --- | --- | --- |
| **Supply Chain & Industry** | Salvage/Scrap, Basic Materials (**Bmats**), Components, Oil, **Msupps** (Maintenance Supplies), Soldier Supplies ("Shirts"), Crates, Factories, Player **Facilities**, Trains, Cargo Ships `[S01][S06]` | Creates an unbroken causal chain from backline scrapper to frontline rifleman; a broken train line or depleted Msupp tunnel collapses an entire region's defense. |
| **Fortifications & Air/Naval Bases** | Trenches, Modular Bunkers, Concrete Mixer Trucks, **Small/Large Garrison** defenses, Maintenance Tunnels, Shipyards, **Airfields & Hangars** (*Airborne* 2026) `[S01][S06]` | Spatial engineering directly determines chokepoint durability, Garrison AI coverage, and operational reach for bombers and warships. |
| **Multi-Crew War Machines** | Artillery, Battle Tanks, Anti-Air Tanks, Destroyers, Submarines, Multi-Crew Fighters/Bombers/Recon Planes, Paratrooper drops `[S01]` | Enforces intense human interdependence—no lone hero can pilot, spot, load, fuel, and rearm an armored column or air wing alone. |
| **Social & Meta Infrastructure** | **Commends** (`F1`), Military **Ranks**, **Regiments** (clans), Faction **Tech Tree** (Aluminum/Iron), **WarAPI** external war maps `[S05][S06]` | Replaces synthetic quest rewards with peer recognition and real-time collective organization across time zones. |

---

## 4. Fictional economy, progression, time, and loss (R04)

- **Pure Gift / Command Wartime Economy (Zero Currency!):** Remarkably, *Foxhole* operates one of the deepest player economies in gaming **without any money, gold, or marketplace**. Value is measured purely in **physical labor, transport time, crate scarcity, and social Commends** `[S01][S06]`. Public stockpiles exist alongside regiment-reserved depots, creating constant social negotiation between communal generosity and clan hoarding `[S01][S02]`.
- **Time, Decay & The "Second-Job" Tension:** Because wars run 24/7 in real time across weeks and structures rot without **Msupps**, dedicated builders and facility operators face relentless maintenance pressure—the exact friction that triggered the famous 2022 **L.O.G.I. strike** and drives many mixed Steam reviews `[S01][S02][S15]`.
- **Total Reset vs. Enduring Legend:** While every bunker and factory resets when a war concludes, the emergent stories—such as War 19's **Jade Cove Missile Crisis** (Dec 2018, when a faction nuked its own captured city to deny it to enemies, igniting intra-faction civil strife) or the 49-day L.O.G.I. strike—become lasting shared folklore `[S15][S17]`.
- **Separation from Real-Money Monetization:** Because *Foxhole* has no in-world money, its wartime supply economy is hermetically sealed off from real-world spending—funded strictly by its **$29.99 USD** buy-to-play price plus one optional **February 2026 `$19.99 USD` *Supporters Edition*** digital-extras pack (soundtrack, lore book, profile flair), with zero subscriptions, zero paid gameplay DLC, and zero cash-shop items `[S01][S02]`.
- **Medieval Contrast (*Anvil Empires*):** Siege Camp's follow-up translates *Foxhole*'s exact no-money, 100%-player-crafted supply chain into medieval agriculture, animal husbandry, lumber, stone, horse carts, and 1,000-player local castle sieges on the custom **R2 Engine**—validating how directly this architecture maps onto medieval fantasy while carrying forward the exact same upkeep/time-sink warning `[S02][S03]`.

---

## 5. Worked cross-system gameplay situations (R05)

*Situations 1–4 are constructed from verified systems documentation and reviews (not firsthand play logs); Situations 5–6 summarize documented historical community incidents (the 2022 L.O.G.I. strike and 2018 War 19 Jade Cove Missile Crisis) rather than firsthand play logs.*

### Situation 1: Emergency Frontline Shirt & Ammo Delivery
- **Intention:** Keep a besieged border bunker base from collapsing during a night push `[S01]`.
- **Conditions:** Frontline defenders call in regional chat that the bunker is down to 12 "shirts" (respawns) and zero anti-tank grenades; enemy partisans are raiding the main road `[S01]`.
- **Actions:** A backline Logi driver loads crates of Soldier Supplies, rifles, and AT weapons from a backline **Storage Depot** or **Seaport** stockpile (manufactured at a Factory/MPF) into a truck, takes an off-road dirt detour around a reported partisan ambush, and arrives under mortar fire `[S01][S11]`.
- **Interaction:** Unloading directly into the bunker triggers a prompt letting every grateful frontline player press `F1` to **Commend** the driver—funding their rank progression while immediately letting dozens of defenders respawn and hold the line `[S01][S06]`.
- **Result:** One 15-minute non-combat logistics run saves three days of territorial progress `[S01][S11]`.
- **Next decision:** Haul salvage back on the return leg or organize a railway convoy for sustained siege supply `[S01]`.

### Situation 2: Multi-Crew *Airborne* Strike & Paratrooper Sabotage (2026)
- **Intention:** Disrupt an enemy backline industrial Facility producing concrete and heavy tanks `[S01]`.
- **Conditions:** Friendly Regiment has constructed a rear **Airfield** stocked with player-refined aviation fuel, ordnance, and multi-crew bombers/transports following the Feb 9, 2026 *Airborne* update `[S01]`.
- **Actions:** Ground crews fuel and rearm the wing; human pilots, co-pilots, and tail-gunners launch alongside fighter escorts while a paratrooper squad boards a transport `[S01]`.
- **Interaction:** Enemy anti-air light tanks and interceptors contest the airspace; paratroopers jump behind lines to knock out radar installations so bombers can strike the enemy concrete mixer complex `[S01]`.
- **Result:** Vertical air operations directly target backline economic arteries rather than just grinding trenches `[S01]`.
- **Next decision:** Rebuild spent ordnance crates and repair airfield hangars before enemy counter-raids arrive `[S01]`.

### Situation 3: The Pacifist Frontline Medic
- **Intention:** Play *Foxhole* entirely without firing a weapon, contributing pure social and tactical support (*Rock Paper Shotgun* diary archetype) `[S12]`.
- **Conditions:** Heavy trench shelling leaves wounded soldiers bleeding out between sandbags; bandages and plasma crates are finite items crafted by Logi `[S01][S12]`.
- **Actions:** Player grabs a **Trauma Kit** with **Blood Plasma** (to revive downed allies) plus a **First Aid Kit** and **Bandages** (to heal standing wounded and stop bleeding) from the bunker, sprints through shell craters over proximity voice chat dragging downed teammates back into cover, revives them, and patches their health—saving a precious "shirt" respawn ticket every single time `[S01][S12]`.
- **Interaction:** Saved teammates immediately shower the medic with voice banter and `F1` **Commends**, creating intense emergent camaraderie and micro-heroism `[S06][S12]`.
- **Result:** Non-lethal support roles feel genuinely vital and heroically recognized `[S06][S12]`.
- **Next decision:** Check bunker plasma stock and alert Logi drivers before medical supplies run dry `[S01]`.

### Situation 4: Regiment Rail & Concrete Facility Mega-Project
- **Intention:** Fortify a key valley choke into a cured concrete bastion capable of surviving weeks of artillery `[S01][S06]`.
- **Conditions:** Requires a coordinated **Regiment** pooling scrap, oil power, concrete-mixer trucks, Garrison AI upgrades, and daily **Msupps** `[S01][S06]`.
- **Actions:** Members lay track from a salvage mine to a player-built Facility, feed Msupps into Maintenance Tunnels, dig modular bunkers, wait through wet-concrete vulnerability windows, and unlock Large Garrison AI `[S01][S06]`.
- **Interaction:** Overnight when the Regiment logs off across time zones, supplied **Garrison AI** pillboxes hold off opportunistic partisan squads until human defenders log back in `[S06]`.
- **Result:** Persistent architecture alters the strategic geography of the war for weeks `[S01][S04]`.
- **Next decision:** Rotate daily Msupp upkeep shifts so the fortress doesn't silently decay `[S02][S06]`.

### Situation 5 (Failure / Counterexample): The 2022 L.O.G.I. Strike & Builder Upkeep Burnout
- **Intention:** Maintain backline supply chains and defensive facilities week after week without burning out `[S15][S16]`.
- **Conditions:** Cumulative logistics friction, tedious clicking/hauling loops, and relentless base-decay upkeep demands exhaust core supply volunteers `[S15][S16]`.
- **Actions:** In January–February 2022, roughly **1,800 logistics players** unionize as **L.O.G.I.** (*Logistics Organisation for General Improvement*), publish an open letter to Siege Camp, and execute a **49-day general strike** refusing to supply frontlines `[S15][S16]`.
- **Interaction:** Frontlines visibly starve without Logi volunteers, generating major international press (*Kotaku*, *Eurogamer*, *NME*) and forcing Siege Camp to accelerate trains, industrial QoL, and communication reforms culminating in 1.0 *Inferno* `[S15][S16][S17]`.
- **Result:** Proves that relying 100% on human players for repetitive maintenance labor carries a real psychological burnout threshold `[S02][S15]`.
- **Next decision:** Direct lesson for Open Legend: delegate repetitive maintenance/hauling chores to autonomous NPCs while keeping strategic and social choices in player hands.

### Situation 6 (Limitation / Counterexample): Solo Player Wall & Intra-Faction Chaos ("Jade Cove")
- **Intention:** A solo player wants to experience endgame naval ships, airfields, or industrial facilities without joining a regiment Discord; meanwhile, an uncoordinated clan fires a strategic weapon without faction consensus `[S01][S17]`.
- **Conditions:** Late-war Facilities, capital ships, and *Airborne* airfields demand massive multi-player labor and regiment coordination; meanwhile, in War 19 (Dec 2018), a Warden group nuked their own captured city (**Jade Cove**) rather than let Colonials hold it `[S01][S17]`.
- **Actions:** Solo players bounce off towering Regiment gatekeeping and Msupp chores, while the Jade Cove self-nuke sparks massive intra-faction mutiny and team-killing civil drama `[S01][S17]`.
- **Interaction:** Because late-war infrastructure lacks automated NPC helpers or solo-scale ownership tiers—and strategic weapons obey pure social coordination rather than centralized faction vetoes—industrial access concentrates inside Regiment cliques while uncoordinated clan actions destabilize an entire faction's morale `[S01][S17]`.
- **Result:** Illustrates both the exhilarating sociological power *and* the harsh accessibility ceiling of pure player-run persistent sandboxes `[S01][S17]`.
- **Next decision:** Solo players stick to frontline infantry/medic/basic truck runs (or overflow shard *Charlie*) rather than endgame industrial ownership `[S01][S06]`.

---

## 6. People, AI, social dynamics, and multiplayer topology (R06)

- **Pure Human Sociology at Scale:** Every role—scout, medic, trench engineer, train conductor, factory manager, ship captain, bomber pilot, frontline grunt—is filled by a human sharing proximity voice chat and text channels across two persistent factions (**Wardens** and **Colonials**) `[S01][S03][S10]`.
- **Organic Hierarchy Without Forced Officers:** **Commends** (`F1`) reward helpful service with visible ranks, while **Regiments** self-organize via Discord and external **WarAPI** map dashboards (*FoxholeStats*) `[S05][S06]`.
- **Server Topology:** Hex-partitioned persistent worlds supporting thousands across concurrent shards (**Able** primary veteran shard; **Charlie** overflow/relaxed shard) `[S01][S06]`. Siege Camp's follow-up **R2 Engine** (*Anvil Empires*) removes hex seams to pack ~1,000+ players locally in one continuous medieval battlefield `[S02][S03]`.
- **AI Absence:** Beyond automated defensive **Garrison** pillboxes keeping bases alive overnight, *Foxhole* contains **zero NPC characters or autonomous AI agents** `[S06]`.

---

## 7. Art direction, audio, UI, and game feel (R07)

- **Visual Direction:** Muted, gritty, mud-and-steel dieselpunk World War I/II aesthetic shaped by art director **Julian Lancaster** and rendered cleanly from a top-down isometric perspective in Unreal Engine 4—prioritizing clear tactical sightlines, artillery smoke, tracers, night illumination flares, and readable fortification silhouettes `[S02][S03]`.
- **Music & Proximity Voice Immersion:** Original somber, industrial orchestral soundtrack composed by **Rom Di Prisco** `[S07]`, layered under deafening artillery barrages, whistling shells, revving supply trucks, and desperate proximity voice calls (*"MEDIC! NEED SHIRTS AT THE RELIC!"*) that produce unmatched atmospheric tension without cinematic cutscenes `[S10][S12]`.
- **Feel & Friction:** Deliberately weighty, unforgiving top-down aiming and clunky infantry movement frustrate players expecting snappy twin-stick shooters, while long logistics drives and sparse in-game tutorials create a notoriously steep onboarding curve (`"100 hours to know what to be mad at, 1,000 hours to understand balance"`) `[S01]`.

---

## 8. Lore, worldbuilding, and narrative structure (R08)

*(Environmental & historical lore summary; Foxhole contains no linear scripted story campaign to spoil.)*

- **Setting & Two Centuries of Total War:** Set in a gritty alternate-history, dieselpunk-tinged world devastated by generational conflict known as the **Great Wars** `[S02][S08]`:
  - **The Wardens (Caoiva):** Proud, defensive northern mercantile empire clad in blue-gray coats fighting to reclaim and hold their rugged, snowy ancestral homelands of **Caoiva**—anchored historically around unifying hero **Iain Callahan** and the ruined imperial capital **Sunhaven** (now the contested crossroads of **Abandoned Ward**) `[S03][S08]`.
  - **The Colonials (Mesean Republic):** Expansive, olive-clad southern republican superpower deploying the Mesean Expeditionary Force from **Mesea** under the martial legacy of generals like **Silas Maro** and **Thea Maro**, allied with southern client states such as **Veli** `[S03][S08]`.
- **Environmental Archaeology & Player-Authored Folklore:** Rather than voiced quest dialogue, lore lives in weathered statues, relic letters, asymmetric engineering philosophies (rugged Warden vehicles vs. mass-produced Colonial hulls), and—far more importantly—**real player-written history** (the *Jade Cove Missile Crisis*, the *L.O.G.I. Strike*, multi-week trench sieges chronicled by community "war correspondents" like PressCorps) `[S08][S15][S17]`.

---

## 9. Production history, team, technology, and pivots (R09)

- **Independent Toronto Craftsmanship:** Founded as **Clapfoot Inc.** in Toronto, Canada by co-founders **Mark Ng** and **Alkas Baybas** (rebranded **Siege Camp**, with **Julian Lancaster** as concept artist/art director) `[S03]`. Operating as a disciplined independent studio without giant publisher bloat enabled nearly a decade of steady, free major expansions on a single $29.99 purchase `[S01][S03]`.
- **Nine-Year Feature Escalation:** Evolved patiently from simple top-down infantry skirmishes (2017) → entrenchment/bunkers (*Entrenched*, 2021) → trains & industrial Facilities (1.0 *Inferno*, Sept 2022) → capital warships & submarines (*Naval Warfare*) → multi-crew fighters, bombers & paratroopers (*Airborne*, Feb 9, 2026) → Update 64 (mid-2026) & *Engines of War* (Dec 2026) `[S01][S04][S17]`.
- **Tech Leap to *Anvil Empires*:** Recognizing Unreal Engine 4 hex-border bottlenecks, Siege Camp built its proprietary **R2 Engine** from the ground up to bring its 100%-player-crafted persistent-world philosophy into medieval settlement-building and 1,000-player castle sieges `[S02][S03]`.

---

## 10. Marketing, distribution, and virality (R10)

- **Zero-Hype, High-Legend Organic Virality:** *Foxhole* rarely relies on mainstream ad blitzes; instead, its **emergent sociological spectacles** (the *Jade Cove* self-nuke, the 49-day *L.O.G.I.* union strike, pacifist medic diaries, giant naval/air update trailers) earn constant earned press across *PC Gamer*, *Rock Paper Shotgun*, *NME*, *Kotaku*, *Eurogamer*, and YouTube war documentaries `[S12][S13][S15][S16][S17]`.
- **Discount-Paired Mega-Update Cycles:** Every blockbuster free expansion (*Inferno*, *Naval Warfare*, *Airborne*, *Engines of War*) pairs with a **40%–45% Steam sale** off the $29.99 price tag, triggering predictable spikes of curious newcomers and returning regiments `[S01]`.

---

## 11. Commercial outcomes and economic analysis (R11 — Oct 13 Amendment)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *Foxhole* (Siege Camp / Clapfoot Inc., Windows PC via Steam App ID `505460`): **$29.99 USD** buy-to-play base game with **zero subscriptions, zero paid gameplay DLC, and zero in-game cash shop**, plus one optional non-gameplay cosmetic/extras ***Supporters Edition*** DLC ($19.99 USD standalone, launched Feb 9, 2026). `[S01][S03]` |
| **Measurement period** | July 27, 2017 Steam Early Access launch through December 25, 2026 (~9.4 years of continuous persistent live operations). `[S01][S04]` |
| **Metric and currency** | Observed Steam store price/review counts; third-party Steam unit and unadjusted gross-revenue estimates (USD); public studio expansion & R2 Engine R&D disclosures. Siege Camp is private and discloses no audited unit totals or revenue. `[S01][S02][S03]` |
| **Reported results** | **48,000–50,000+ Steam user reviews** (~75%–80% Mostly Positive) `[S01]`; sustained 9+ years of 24/7 persistent servers and major free updates (*Inferno*, *Naval Warfare*, *Airborne*, *Engines of War*) while simultaneously self-funding custom **R2 Engine** development and sibling medieval MMO ***Anvil Empires*** with zero reported layoffs or publisher buyouts `[S01][S02][S03]`. |
| **Estimated revenue** | **Lifetime Steam unadjusted gross revenue (Low / Base / High):** **$25M / $38M / $55M+ USD** across **1.4M / 1.9M / 2.4M** estimated copies `[S01]`. *(Note: Optional Feb 2026 $19.99 Supporters Edition attach is minor and not separately estimable.)* |
| **Method and assumptions** | Anchored on Gamalytic, Sensor Tower, and Steam Revenue Calculator unit/revenue ranges derived from ~48k–50k+ reviews. Bounded arithmetic applies illustrative blended gross realization per copy of **~$17.9 (low: 1.4M × $17.9 ≈ $25M)**, **~$20.0 (base: 1.9M × $20.0 ≈ $38M)**, and **~$22.9 (high: 2.4M × $22.9 ≈ $55M)** accounting for lower historical Early Access pricing, regional tiers, and frequent 40%–45% update-cycle sales. **Critical qualification:** Unadjusted gross estimates **do not deduct Valve's ~20%–30% Steam cut, VAT, or refunds**, and third-party Steam trackers rely on **correlated review-count models** rather than independent ground-truth audits `[S01]`. |
| **Confidence and uncertainty** | **High confidence** in sustained operational sustainability and self-funded R&D solvency (audited profit margins remain private); **moderate-to-low precision** on exact unit volume and lifetime net revenue (private Canadian studio). |
| **Costs and sustainability** | Lean independent Toronto team on custom UE4 infrastructure without AAA cinematic quest-factory burn or publisher recoupment; persistent multi-shard cloud servers remain manageable relative to recurring update-cycle box-sale surges `[S01][S02][S03]`. |
| **Judgment** | **Enduring independent commercial success for Siege Camp and a textbook consumer-trust outlier.** Proves a lean studio can sustain a decade of 24/7 MMO servers *and* finance a next-generation custom engine purely from honest $29.99 box sales (plus one optional supporters pack) when player-generated conflict provides perpetual content `[S01][S02][S03]`. |

### Economic explanation

*Foxhole* is a **stunning counter-proof to AAA live-service dogma**. With **zero microtransactions, zero subscriptions, and zero paid gameplay expansions** (adding only an optional $19.99 USD digital-extras *Supporters Edition* in Feb 2026), Siege Camp funded nearly ten years of continuous 24/7 persistent servers, built blockbuster land/sea/air updates through 2026, *and* engineered a custom 1,000-player medieval engine (*Anvil Empires*) purely off **$29.99 box sales** (~1.4M–2.4M est. copies) `[S01][S02][S03]`. The secret mirrors *Albion Online*'s core insight—minus the cash shop and corporate parent: **a lean team + pure player-generated content (with Siege Camp remaining fully independent and cash-shop-free)** eliminates the infinite quest-factory burn that sank *New World: Aeternum* (G205) `[S01][S03]`.

---

## 12. Reception, player testimony, and enjoyment vs. abandonment (R12)

### Named Written Editorial Reviews & Critical Essays (5 Distinct Outlets)
*Note: Because Foxhole is an ever-evolving persistent MMO war sandbox, major PC outlets evaluate it via a mix of 1.0 scored reviews and deep-dive critical essays; 2022 labor-strike news articles (*Kotaku* — Luke Plunkett; *Eurogamer* — Tom Phillips) are explicitly separated as sociological journalism rather than game reviews `[S16]`.*

1. **MMORPG.com — Mitchell Gassner (October 10, 2022 — `8.5/10`, 1.0 Launch Review):** Praised *Foxhole*'s unprecedented player-driven wartime supply chain, massive persistent scale, and 1.0 *Inferno* rail/industrial additions while noting steep learning demands `[S09]`.
2. **NME — Andy Brown (October 4, 2022 — *"'Foxhole' review: an immersive, player-built spectacle"*):** Praised the 1.0 release's shift into a sprawling, player-manufactured social war spectacle where cooperative logistics and multi-week sieges turn faux-WWII combat into unmatched emergent drama `[S10]`.
3. **Rock Paper Shotgun — Brendan Caldwell (August 10, 2017 *"In Foxhole's war the truck drivers are the real heroes"* & pacifist-medic critical diary; plus Sin Vega, Graham Smith & Dominic Tarason, 2018–2024 critical essays):** Celebrated how backline logistics trucking and pacifist battlefield medicine become heroic, deeply human social play, while candidly flagging administrative tedium and war-machine burnout `[S11][S12]`.
4. **PC Gamer — Morgan Park (September 28, 2022 *"It's finally time to try Foxhole, the tremendous war MMO hitting 1.0 today"*) & Christopher Livingston (January 2026 *Airborne* coverage):** Hailed its astonishing player-built economy, emergent multi-week narratives, and bold 2026 expansion into multi-crew aviation `[S13]`.
5. **PCGamesN — Ed Smith (August 7, 2025 update feature) & Ken Allsop (January 18, 2026 *Airborne* coverage):** Highlighted how *Foxhole* uniquely decomposes classic RTS mechanics—gathering, tech research, logistics, and frontline command—into individual human roles across a 3,000+ player persistent war expanding into aerial combat `[S14]`.

*(Sociological news coverage, separate from reviews: **NME** [Andy Brown, Feb 17 & Mar 2, 2022], **Kotaku** [Luke Plunkett, Jan 16, 2022], and **Eurogamer** [Tom Phillips, Jan 17, 2022] documented the 49-day, 1,800-player **L.O.G.I.** logistics labor strike `[S15][S16]`.)*

### Steam Player Testimony (`App ID 505460`)
- **Standing (Late 2026):** **Mostly Positive (~75%–80% positive)** across **48,000–50,000+ user reviews** `[S01]`.
- **What Players Adore:** Unmatched camaraderie and proximity-voice immersion; genuine meaning in non-combat roles (driving trucks, healing wounded, building forts); zero P2W/cash-shop respect; awe-inspiring multi-week war stories `[S01][S02][S10][S12]`.
- **Why Players Burn Out or Quit:** Grueling **Msupp** base-decay maintenance chores feeling like an unpaid second job; heavy late-game **Regiment (clan) gatekeeping** leaving solo players shut out of Facilities, warships, and airfields; clunky infantry combat feel; steep onboarding curve; and occasional faction balance/alt-account spying drama `[S01][S02]`.

### Why play is enjoyable, compelling, repetitive, or abandoned
- **Enjoyment loop:** Intense social utility—driving a truck of shirts to a starving bunker, dragging wounded allies out of artillery craters, or flying a multi-crew bomber gives ordinary non-combat and support actions immediate human gratitude (`F1` Commends) `[S06][S11][S12]`.
- **Repetition & burnout:** Weeks-long 24/7 war pacing combined with relentless Msupp decay upkeep and regiment-gated industrial logistics turns passion into unpaid shift work for core builders and haulers—eventually pushing burned-out veterans into multi-war hiatuses or organized protest `[S02][S15]`.

---

## 13. Modding and user-generated content screening (R15)

- **Screening Verdict:** **`no` for gameplay/server modding (Windows PC via Steam; assessed December 25, 2026)** (server-authoritative persistent MMO), paired with a **tolerated client-side cosmetic/audio/icon PAK override scene** and an **official read-only data API (`WarAPI`)** `[S02][S05]`.
- **Exact Boundary:**
  - **Prohibited / Impossible:** Custom gameplay rules, server plugins, Steam Workshop gameplay packs, or state tampering—strictly blocked to protect competitive integrity across thousands of synchronized players `[S02]`.
  - **Active Client-Side Visual/Audio Overrides (Nexus Mods):** Players drop local `.pak` files into `...\Steam\steamapps\common\Foxhole\War\Content\Paks\` to replace repetitive gun/engine audio, improve color-blind map/item icons, or retexture uniforms/vehicles `[S05]`.
  - **Official Data Ecosystem:** **WarAPI** publishes live faction control, casualty, and shard JSON feeds powering vital community dashboards like **FoxholeStats** `[S05]`.

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *Foxhole* (and *Anvil Empires*) pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **100% physical supply chains & non-combat dignity** (logistics, medics, builders are indispensable) | Make gathering, hauling, crafting, cooking, healing, and building structurally essential—not optional side minigames—so non-combat roles earn genuine respect | Do not force human players to shoulder tedious, repetitive hauling and base-decay chores alone when willing autonomous NPCs can voluntarily share camp and community work through their own purposes and agreements | [Cooperation](../../../../docs/features/goals-and-intentions/cooperation.md) · [Changing supplies (proposed DG19)](../../../../docs/worlds/base/changing-supplies.md) · [Recovery and care (selected design)](../../../../docs/worlds/base/recovery-and-care.md) · [Continuing communities (proposed DG17)](../../../../docs/worlds/base/continuing-communities.md) |
| **Social Commendations instead of synthetic XP bars** | Let peer recognition, gratitude, and social reputation carry lasting weight in communities—amplified in Open Legend by NPCs remembering who fed, healed, or protected them | Avoid pure menu-button spam; tie reputation to witnessed deeds and real gossip | [Social](../../../../docs/worlds/base/social.md) · [Compelling characters](../../../../docs/projects/compelling-characters-feature-spec.md) |
| **Msupp decay burnout & L.O.G.I. strike lesson** | If a future optional rule profile introduces physical wear/upkeep (noting base Editable shelters currently implements zero automatic deterioration or upkeep timers), keep it bounded so shelter care never becomes a miserable 24/7 real-time chore | Never couple real-time offline decay to punishing chores that drive away solo or casual players | [Editable shelters](../../../../docs/worlds/base/editable-shelters.md) · [Simulation time](../../../../docs/simulation-time.md) |
| **Zero-cash-shop lean-indie B2P longevity** | Proves a lean team building deep systemic interactivity can stay fiercely independent and trusted on transparent commercial offers (while noting Open Legend's recurring AI inference costs distinguish its pricing math from zero-AI B2P) | Never sacrifice solo and small-group agency to mega-regiment clan gatekeeping | [Customer and supporter offers (proposed)](../../../../docs/projects/customer-and-supporter-offers-feature-spec.md) · [Initial commercial offer brief](../../../../docs/projects/initial-commercial-offer-decision-brief.md) · [Shared campaigns (proposed DG34)](../../../../docs/worlds/base/shared-campaigns.md) · [Hosted worlds and rule profiles (idea)](../../../../docs/game-ideas/hosted-worlds-and-rule-profiles.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (Siege Camp/Clapfoot co-founders **Mark Ng & Alkas Baybas** + art director **Julian Lancaster**, Steam `505460`, UE4 vs *Anvil Empires* R2 Engine, 2017–Feb 9, 2026 *Airborne* + optional $19.99 USD *Supporters Edition*, mid-2026 Update 64 & Dec 2026 *Engines of War*) |
| **R02** | §2 (100% player Logi, bunkers/Facilities/Garrison AI/Msupps, multi-crew land/sea/air, Tech Tree & Commends, shards Able/Charlie, absences) |
| **R03** | §3 (Bmats/Msupps/Shirts/trains/Facilities, fortifications/airfields, multi-crew machines, Commends/Regiments/WarAPI) |
| **R04** | §4 (money-free wartime gift/command economy, real-time Msupp burnout, war resets vs legend, *Anvil Empires* medieval contrast) |
| **R05** | §5 (4 constructed situations + 2 documented historical/hybrid community cases: frontline shirt delivery, *Airborne* paratrooper raid, pacifist medic, concrete bastion, 2022 L.O.G.I. strike, and solo wall / Jade Cove) |
| **R06** | §6 (pure human sociology, proximity voice, Commends/Regiments, Able/Charlie shards, Garrison-only AI) |
| **R07** | §7 (UE4 gritty dieselpunk readability by Julian Lancaster, **Rom Di Prisco** score, proximity voice & artillery soundscape, clunky infantry feel & steep learning curve) |
| **R08** | §8 (scope note; Wardens of Caoiva/Callahan/Sunhaven vs. Colonials of Mesea/Maro/Veli, environmental + player-authored folklore) |
| **R09** | §9 (independent Toronto Clapfoot → Siege Camp growth under Mark Ng & Alkas Baybas, 9-year free escalation, custom R2 Engine for *Anvil Empires*) |
| **R10** | §10 (emergent sociological virality, 40%–45% update-cycle Steam sales) |
| **R11** | §11 (full 9-field October 13 commercial table + economic explanation: 1.4M–2.4M unit / $25M–$55M+ unadjusted gross estimates, optional $19.99 USD Supporters DLC, lean-indie B2P sustainability proof) |
| **R12** | §12 (5 distinct editorial review/essay outlets — MMORPG.com, NME, RPS, PC Gamer, PCGamesN — strictly separated from 2022 L.O.G.I. news reports + 48k–50k Steam testimony & burnout analysis) |
| **R13** | §14 (Open Legend transfer table mapped to existing owner docs) |
| **R14** | §15 (coverage map, reading routes, clean 1-to-1 annotated source register `[S01]`–`[S17]`, retrieval boundary) |
| **R15** | §13 (explicit `no` gameplay modding verdict with platform/date gate + local Nexus cosmetic/sound/icon `.pak` overrides & official `WarAPI`) |

### Reading routes
- **Fast route (5 minutes):** §1 (identity & *Anvil Empires* link), §2 (zero-NPC 100% player supply chain), §5 (situations 1, 3, and 5), §11 (lean-indie B2P math), and §14 (Open Legend lessons).
- **Logistics & burnout study:** §§4, 5 (L.O.G.I. strike & Msupps), and §12 (solo vs Regiment friction).

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary: External facts gathered via grounded web search summaries on December 25, 2026 without live client execution or direct out-of-sandbox page scraping. Verified outlets, authors, dates, App IDs, and domains are cited without fabricating URL slugs.*

- **[S01]** Steam Store (`steampowered.com`), `foxholegame.com`, Gamalytic (`gamalytic.com`), & Sensor Tower (`sensortower.com`): $29.99 B2P + 40%–45% sales; optional Feb 9, 2026 *$19.99 USD Supporters Edition* DLC ($49.98 list bundled; artbook/OST/badge, zero gameplay); *Airborne* (Feb 9, 2026), Update 64 (mid-2026), & *Engines of War* (Dec 2026); 1.4M–2.4M est. copies; 48k–50k+ Steam reviews (~75%–80% Mostly Positive); solo/Regiment & learning-curve critiques.
- **[S02]** `anvilempires.com` & Steam Store (`steampowered.com`): *Anvil Empires* medieval successor (farming, husbandry, timber/stone, carts, up to 1,000 local players), Msupp decay friction, absence of official gameplay modding.
- **[S03]** Wikipedia (`wikipedia.org`) & studio records (`foxholegame.com`, `anvilempires.com`): Steam App ID `505460`, Toronto studio **Clapfoot Inc. → Siege Camp** founded by **Mark Ng** and **Alkas Baybas**, art director **Julian Lancaster**, UE4 vs. proprietary **R2 Engine**, Wardens (Caoiva) vs. Colonials (Mesea).
- **[S04]** `foxholegame.com` & Steam News: Release milestones — July 27, 2017 Early Access, 2021 *Entrenched*, September 28, 2022 1.0 *Inferno*, 2023–2024 *Naval Warfare*.
- **[S05]** Nexus Mods (`nexusmods.com`) & community tooling docs: Local `...\Steam\steamapps\common\Foxhole\War\Content\Paks\` cosmetic/audio/icon `.pak` overrides; official **WarAPI** & **FoxholeStats**.
- **[S06]** Foxhole Wiki (`fandom.com`) & Steam Community (`steamcommunity.com`): Msupps, Small/Large Garrison AI, modular bunkers, Aluminum/Iron Tech Tree, `F1` Commends & military Ranks, Regiments, Able/Charlie shards.
- **[S07]** Official *Foxhole* soundtrack credits (`steampowered.com` / composer credits): Original soundtrack composed by **Rom Di Prisco**.
- **[S08]** Foxhole Wiki lore archives (`fandom.com`): Great Wars setting, Caoiva, Iain Callahan, Sunhaven / Abandoned Ward, Mesean Republic, Silas & Thea Maro, Veli, and environmental storytelling.
- **[S09]** *MMORPG.com* — **Mitchell Gassner** (October 10, 2022, **8.5/10**, 1.0 Launch Review, `mmorpg.com`): Player-driven wartime supply chain, 1.0 *Inferno* rails/Facilities, and steep learning demands.
- **[S10]** *NME* — **Andy Brown** (October 4, 2022, *"'Foxhole' review: an immersive, player-built spectacle"*, `nme.com`): Official 1.0 review praising player-built persistent scale, cooperative logistics, and social immersion.
- **[S11]** *Rock Paper Shotgun* — **Brendan Caldwell** (August 10, 2017, *"In Foxhole's war the truck drivers are the real heroes"*, `rockpapershotgun.com`) plus Sin Vega, Graham Smith & Dominic Tarason (*The Rally Point*): Backline Bmats/shirt logistics essays and administrative burnout critique.
- **[S12]** *Rock Paper Shotgun* — **Brendan Caldwell** (*"I play Foxhole as a pacifist medic who refuses to carry a gun..."*, `rockpapershotgun.com`): Hands-on critical diary on battlefield medicine, proximity voice camaraderie, and finite medical crates.
- **[S13]** *PC Gamer* — **Morgan Park** & **Christopher Livingston** (September 28, 2022 *"It's finally time to try Foxhole, the tremendous war MMO hitting 1.0 today"* & January 2026 *Airborne* coverage, `pcgamer.com`).
- **[S14]** *PCGamesN* (`pcgamesn.com`, **Ed Smith** [August 7, 2025 update feature] & **Ken Allsop** [January 18, 2026 *Airborne* coverage]): Critical features on *Foxhole* translating RTS gathering/tech/logistics/command into 3,000+ human roles and multi-domain *Airborne* warfare.
- **[S15]** *NME* — **Andy Brown** (February 17 & March 2, 2022 news reports, `nme.com`): 1,800-player, 49-day **L.O.G.I.** (*Logistics Organisation for General Improvement*) labor strike.
- **[S16]** *Kotaku* — **Luke Plunkett** (January 16, 2022, `kotaku.com`) & *Eurogamer* — **Tom Phillips** (January 17, 2022, `eurogamer.net`): News analysis of the L.O.G.I. strike and logistics burnout.
- **[S17]** *PC Gamer* (`pcgamer.com`) & PressCorps community archives: December 2018 War 19 ***Jade Cove Missile Crisis*** self-nuke folklore and 1.0 *Inferno* milestone coverage.
