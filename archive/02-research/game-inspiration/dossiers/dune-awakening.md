# Dune: Awakening — Game Research Dossier (G204)

[Library](../README.md) · [Roster](../research-roster.md) · [Requirements](../research-requirements.md) · [Run ledger](../research-progress-openlegend-adjacent-2026-12-25.md)

---

## 1. Identity, versions, and scope (R01)

- **Title:** *Dune: Awakening* (Steam App ID `1172710`) `[S01]`
- **Developer & Publisher:** Funcom (Oslo HQ with international co-development across Bucharest, Lisbon, Raleigh, former Swedish subsidiary The Outsiders [shuttered October 2025], and German external co-developer **Nukklear** on vehicle/multiplayer systems; wholly owned by **Tencent** since 2020) `[S15, S19, S21]`
- **Key Leadership & Credits:** Creative Director **Joel Bylos**; Executive Producer & Chief Product Officer **Scott Junior** (named successor CEO in October 2026); longtime Funcom CEO **Rui Casais** (stepping down end of 2026); composer **Knut Avenstroup Haugen** `[S07, S15, S16, S21]`
- **Engine & Runtime Stack:** **Unreal Engine 5** with **Nanite** virtualized geometry, **Lumen** dynamic global illumination, **NVIDIA DLSS 4** (Multi Frame Generation, Super Resolution, Reflex), and kernel-level **BattlEye** anti-cheat on official servers (plus a `-nobattleye` flag for solo/self-hosted play) `[S16, S17, S20]`
- **License & Aesthetic:** Multi-year exclusive *Dune* video game licensing partnership between Funcom and **Legendary Entertainment** (announced February 2019; *Dune: Awakening* revealed August 2022), aligning its visual architecture, ornithopters, and stillsuits closely with Denis Villeneuve's *Dune* films `[S16, S19]`
- **Release Milestones & Pricing Boundaries:**
  - **February 20, 2025:** Free standalone *Character Creator & Benchmark Mode* released on Steam (importable characters + hardware benchmark) `[S16, S17]`
  - **May 9–12, 2025:** NDA-free Beta Weekend (~first 20 hours / Act 1) `[S17]`
  - **June 5, 2025:** 5-day Head Start on PC for Deluxe/Ultimate Edition buyers (delayed three weeks from original May 20 target) `[S01, S17]`
  - **June 10, 2025:** Official 1.0 PC (Steam) launch — **Buy-to-Play, no monthly subscription**: Standard **$49.99 / €49.99**, Deluxe **$69.99** (Season Pass + cosmetics), Ultimate **$89.99** (Season Pass + expanded cosmetics/Caladan Palace Building Set), standalone Season Pass **$24.99** `[S01, S02, S11]`
  - **September 9, 2025 — Chapter 2 (Free) + *The Lost Harvest* (Paid DLC #1):** Story continuation, character re-customization, dynamic hub contracts; DLC added downed Miner's Guild harvester chain, *Treadwheel* vehicle, Imperial Testing Stations, and building cosmetics `[S02, S12]`
  - **February 3, 2026 — Chapter 3 (Free) + *Raiders of the Broken Lands* (Paid DLC #2):** Major **endgame & Landsraad overhaul** (repeatable choice-driven missions replacing rigid turn-ins, expanded faction ranks, Specialization & Augmentation trees, scaling testing stations) plus smuggler building sets `[S02, S12, S22]`
  - **May 19, 2026 — Update 1.4 (Free) + *The Water Wars* (Paid DLC #3):** First iteration of **official self-hosted dedicated servers** ("battlegroups" via Windows Pro Hyper-V + Steam tools) plus polar Water Shipper family story/building DLC `[S02, S12, S20, S24]`
  - **September 22, 2026 — Chapter 4 (Free) + Console Launch + Single-Player Mode:** Book One finale (*The Great Convention Part III*), full **Single-Player Mode** with customizable difficulty/harvest/survival modifiers, and **PlayStation 5 & Xbox Series X|S launch** (day-one on **Xbox Game Pass**, Xbox Play Anywhere, Xbox Cloud Gaming, and ROG Ally support) `[S12, S13, S14]`
- **Scope Boundary:** Covers the complete June 2025 PC launch through late-2026 console/Single-Player/Chapter 4 live state, explicitly distinguishing launch-era 100%-PvP Deep Desert rules from the late-June 2025 "Partial Warfare" PvE split, February 2026 Landsraad overhaul, and May/September 2026 self-hosted/Single-Player additions.

---

## 2. Core mechanics and design absences (R02)

*Dune: Awakening* fuses harsh survival-crafting (the Hagga Basin ~40–60-hour PvE climb) with a multi-sietch, weekly-wiped endgame extraction and guild-politics frontier (the Deep Desert and Landsraad) `[S03, S05, S07, S22]`.

### Core Systems
1. **Arrakis Extreme Survival (Water, Sun, Night Patrols, Sandworms):**
   - **Water economy:** Hydration governs stamina ceiling and crafting capacity. Players progress from scavenging dew with **Dew Scythes / Dew Reapers** and wearing a moisture-reclaiming **Stillsuit** (unlocked via the *Trials of Aql*) to extracting enemy blood into **Bloodbags** processed in a **Blood Purifier**, culminating in **Windtraps**, storage cisterns, and a Fremen **Deathstill** that extracts every drop of water from human corpses `[S03, S16, S25, S26]`.
   - **Heatstroke vs. Night Sardaukar:** Direct Arrakis daylight drives rapid heatstroke and hydration loss, turning rock shadows into tactical stepping stones; night relieves heat but unleashes patrolling **Sardaukar ships with sweeping searchlights** `[S25]`.
   - **Shai-Hulud (Sandworms):** Rhythmic movement on open erg, ground vehicles, and active Holtzman shields summon sandworms. Crossing open desert demands planning rock-island hops; a worm breach **permanently destroys worn gear, carried inventory, and vehicles** `[S03, S26, S27]`. (A scripted **first-death mercy sequence** introduces *The Guide*, offering a replacement Sandbike—declinable for the *Lisan al-Gaib* achievement—and granting a **Worm Tooth** used to forge an unfixed **Crysknife** `[S27]`.)
   - **Coriolis Storms:** Cyclical sandstorms force players behind powered base shields in Hagga Basin and execute a **complete weekly wipe every Tuesday** in the Deep Desert, erasing temporary structures and reshuffling shipwrecks, testing stations, and spice fields `[S03, S05, S28]`.
2. **Sub-Fief Territory Claims, Taxes & Blueprint Building:**
   - Bases must anchor on solid rock via a **Sub-Fief Console** (building on open sand invites worm destruction) `[S03]`.
   - **Basic Sub-Fief (~5×5 grid):** Compact and **tax-free**, widely used as a permanent low-maintenance Hagga Basin shelter `[S28]`.
   - **Advanced Sub-Fief (10×10 foundation base claim + vertical clearance, expandable up to 21×21 via Staking Units; players often center 9×9 symmetrical layouts inside the base box):** Required to hangar massive endgame vehicles (Carrier Ornithopter ~8×4 pad, Sandcrawler), but levies periodic **Imperial/Landsraad taxes in Solari** payable in Arrakeen or Harko Village `[S28]`. Unpaid taxes or depleted fuel cells drop protective base shields, exposing walls to storm erosion `[S03]`.
   - **Solido Replicator:** A landmark construction mechanic that scans any player-built base into a portable holographic blueprint redeployable on valid terrain—and **tradeable for Solari on The Exchange** as a one-time architectural commodity `[S03]`.
3. **Classless Progression — Five Great Schools of the Imperium:**
   - Players pick one starting mentor during creation, then locate world trainers to unlock and hybridize active/passive skill trees across all five schools `[S04]`:
     - **Bene Gesserit:** Voice persuasion/control (*Compel*), hyper-mobility (*Bindu Sprint*, *Weirding Step*).
     - **Mentat:** Tactical computation, reconnaissance, ranged sniping, turret/support gadgets.
     - **Trooper:** Conventional heavy weaponry, demolitions, vertical traversal (*Shiga-wire Claw*).
     - **Swordmaster:** Close-quarters blade mastery, parries, stamina/melee pressure.
     - **Planetologist:** Arrakis ecology, resource harvesting efficiency, vehicle/environmental survival (discovered near Imperial Testing Stations) `[S04]`.
4. **Combined-Arms Combat, Holtzman Shields & Spice Prescience:**
   - **Holtzman Shield vs. "Slow Blade":** Active personal shields deflect fast ballistic rounds (temporarily dropping when the wearer shoots) and attract worms on open sand; melee fighters execute deliberate **"slow blade"** holds to slip through active shields `[S26]`.
   - **Lasgun Safety Interlock:** Honoring Frank Herbert's canon without enabling endless grief-nuking, lasguns include a built-in safety interlock preventing discharge against an active Holtzman shield `[S26, S27]`.
   - **Spice Melange:** Ingesting harvested spice elevates spice blood levels, triggering prescient states with combat/stamina/cooldown advantages `[S26]`.
5. **Vehicle Escalation:** **Suspensor belts** (vertical traversal) → **Sandbike** → **Buggy** (ore mining/hauling) → **Treadwheel** (*Lost Harvest* DLC) → **Scout Ornithopter** → **Assault Ornithopter** → **Carrier Ornithopter** (heavy airlift) + **Sandcrawler** (cooperative industrial spice harvester) `[S02, S04, S07, S25, S28]`.
6. **Landsraad Weekly Politics:** A **5×5 board of 25 Minor Houses** contested weekly between House Atreides and House Harkonnen aligned guilds; claiming tiles (e.g., 70,000 points per House) to score a **Sysselraad** (five-in-a-row or majority) grants server-wide weekly **decrees** `[S22]`. Overhauled in Chapter 3 (Feb 2026) from rigid delivery turn-ins to flexible repeatable mission chains `[S22]`.

### Explicit Design Absences
- **No autonomous NPC settlers, worker towns, or citizen simulation:** Unlike *Conan Exiles*' Thrall capture/workstation system—or Open Legend's core thesis—*Dune: Awakening* has **no capturable/autonomous NPC workers**, no daily citizen schedules, and no living village economy; bases are player-run machines and NPCs are static hub vendors or combat mobs criticized by reviewers as "braindead" `[S10, S32]`.
- **No permanent terrain terraforming or destructible geology:** Worlds use authored UE5 Nanite rock outcrops and sand basins; bases sit on top of static bedrock rather than carving voxels `[S03, S16]`.
- **No mandatory monthly subscription and no official DevKit/Steam Workshop:** Deliberately absent due to cross-sietch server authority and Herbert Estate / Legendary IP controls `[S11, S18]`.
- **No offline/solo mode at PC launch (added 15 months later):** June 2025 PC launch was strictly always-online; Single-Player Mode arrived only with Chapter 4 / consoles on September 22, 2026 `[S13]`.

---

## 3. Items, entities, and systemic composition (R03)

| System Layer | Representative Entities & Items | Systemic Coupling |
| --- | --- | --- |
| **Hydration & Survival** | Stillsuit, Dew Scythe/Reaper, Bloodbags, Blood Purifier, Windtrap, Water Cisterns, Fremen Deathstill `[S03, S16, S26]` | Water is simultaneously biological survival fuel and an industrial crafting reagent for alloys/refining; corpses convert into manufacturing liquidity via Deathstills. |
| **Shields, Blades & Firearms** | Holtzman Shield Generator, Crysknife (unfixed, forged from Worm Tooth), conventional rifles/darts, Lasgun (interlocked) `[S26, S27]` | Shielding hard-counters fast darts, invites slow-blade melee, drops on own gunfire, blocks lasgun fire via interlock, and summons Shai-Hulud on open sand. |
| **Mobility & Logistics** | Suspensor Belt, Sandbike, Buggy, Treadwheel, Scout/Assault/Carrier Ornithopters, Sandcrawler `[S02, S04, S07, S28]` | Vehicles transform both survival risk and guild logistics—until launch-era rocket Scout Ornithopters overrode ground combined-arms combat in the Deep Desert `[S07]`. |
| **Architecture & Blueprints** | Basic Sub-Fief (5×5, tax-free), Advanced Sub-Fief (10×10 base, expandable to 21×21, taxed), Fuel Generators, Shields, **Solido Replicator**, themed sets (Caladan, Smuggler, Water Shipper) `[S02, S03, S28]` | Solido Replicator turns architectural skill into a portable, Exchange-tradable Solari asset and speeds weekly Tuesday Deep Desert rebuilds. |
| **Endgame Economy & Politics** | **Solari**, **Spice Melange**, Tier 6 ores (**Titanium**, **Stravidium**), Unique Schematics, Landsraad Minor House favors `[S22, S28]` | T6 resources and large spice blows sit across the 9×9 Deep Desert grid, feeding guild crafting, Exchange markets, and weekly Landsraad decrees. |

---

## 4. Fictional economy, progression, time, and loss (R04)

- **Currencies & Resource Sinks:** **Solari** circulates through The Exchange (cross-Sietch marketplace in Arrakeen and Harko Village), vendor schematics, and recurring **Imperial/Landsraad Advanced Sub-Fief taxes** `[S03, S05, S28]`. **Water** and **power fuel cells** act as continuous physical upkeep sinks keeping base shields alive against Coriolis storms `[S03]`.
- **Two-Stage Progression Pacing:**
  - *Stage 1 (Hagga Basin, ~40–60h):* Tight survival progression from barefoot scavenger dodging sun and worms to stillsuit-clad explorer, buggy miner, and scout-ornithopter pilot across ~64 km² of Shield-Wall PvE terrain `[S05, S23]`. Almost universally praised as the game's strongest arc `[S06, S10]`.
  - *Stage 2 (Deep Desert & Landsraad):* Expands into a ~576 km² (9×9 grid, A1–I9) multi-sietch frontier `[S22, S23]`. At launch, gating Tier 6 Titanium/Stravidium and major spice blows strictly behind open PvP caused a severe retention cliff when solo and PvE players hit the endgame wall; Funcom split the Deep Desert into southern "Partial Warfare" (PvE) and northern PvP sectors in late June 2025, then rebuilt Landsraad progression around repeatable missions and Specialization/Augmentation trees in Chapter 3 (Feb 2026) `[S07, S12, S22]`.
- **Time & Loss Asymmetry:** Ordinary PvE death drops partial inventory/durability, whereas **Shai-Hulud ingestion is total permanent deletion** of equipped gear, inventory, and vehicle (except the scripted first-death mercy Sandbike) `[S03, S27]`. Every **Tuesday**, the Deep Desert Coriolis storm wipes all temporary forward bases, forcing weekly spatial relocation and blueprint redeployment—while Hagga Basin bases persist as long as generators stay fueled and Advanced Sub-Fief Solari taxes stay paid `[S03, S28]`.
- **Separation from Real-Money Monetization:** *Dune: Awakening*'s fictional Solari, Spice Melange, and Exchange economy is strictly separated from Funcom's **$49.99–$89.99 USD** buy-to-play box tiers and **$24.99** Season Pass (with zero monthly subscription, zero real-money Solari or combat-gear sales, and paid DLCs scoped to cosmetics and side stories—while September 2026's offline-capable Single-Player Mode additionally added optional decay/tax toggles) `[S02, S11, S13, S28]`.
- **Economic Fragility Under Exploits:** Early post-launch Solari and item duplication exploits (including city-banker dupes) damaged Exchange price integrity before hotfixes and ban waves caught up, illustrating how quickly cross-sietch player markets degrade when server authority leaks `[S10]`.

---

## 5. Worked cross-system gameplay situations (R05)

*All six situations below are explicitly constructed from documented rules, reviews, and patch history—they are not firsthand play logs.*

### Situation 1: Midday Rock-Island Sprint and First Sandworm Loss
- **Intention:** Cross an open sand basin on a newly built Sandbike to reach an Imperial Testing Station for Planetologist components before hydration runs dry.
- **Conditions:** Midday heatstroke meter rising; basic stillsuit equipped; Holtzman shield inadvertently left toggled on after an earlier scav ambush.
- **Actions:** Player floors the Sandbike across open erg, triggering intense ground vibration plus Holtzman shield resonance.
- **Interaction:** Sandworm breach timer accelerates rapidly; seismic rumble audio cues warn too late because the rocky outcrop is 150 meters away; Shai-Hulud surfaces and swallows both bike and rider.
- **Result:** Equipped tools, resources, and Sandbike are permanently erased—except because it is the character's first worm death, *The Guide* sequence fires, offering a mercy Sandbike and awarding a **Worm Tooth** for an unfixed Crysknife `[S27]`.
- **Next decision:** Disable shields before every desert crossing, plan shade-and-bedrock chains, or travel at night while watching for Sardaukar searchlights `[S25, S26]`.
- **Limitation / counterexample:** After the one-time scripted first-death mercy sequence, subsequent sandworm breaches permanently delete all worn gear and vehicles with zero recovery—making lag spikes or misread vibration cues brutally punishing `[S03, S27]`.

### Situation 2: Turning Architectural Skill into Solari via the Solido Replicator
- **Intention:** Monetize compact, storm-proof base layouts without grinding combat dungeons.
- **Conditions:** Player owns a tax-free 5×5 Basic Sub-Fief workshop in Hagga Basin and has engineered an efficient multi-floor garage/refinery layout using unlocked Caladan/Atreides pieces.
- **Actions:** Player scans the finished structure with a **Solido Replicator**, flies to Arrakeen social hub, and lists the packed holographic blueprint on **The Exchange** `[S03]`.
- **Interaction:** A guild preparing for Tuesday's post-Coriolis Deep Desert rebuild buys the one-time blueprint for Solari so they can snap a validated forward outpost onto a newly revealed rock mesa in minutes instead of manually framing walls under threat.
- **Result:** Non-combat building craftsmanship feeds directly into guild logistics and Solari liquidity across Sietches `[S03, S05]`.
- **Next decision:** Iterate specialized 10×10+ Carrier Ornithopter hangars for wealthier guild buyers—weighing Advanced Sub-Fief tax upkeep on the prototype test lot `[S28]`.
- **Limitation / counterexample:** Solido Replicator blueprints still require matching terrain clearances and raw building materials on placement, and Exchange market value collapses whenever duplication exploits inflate Solari `[S03, S10]`.

### Situation 3: Corpse-to-Water Industrial Loop Under Siege Scarcity
- **Intention:** Sustain heavy alloy refining at a forward refinery that consumes massive water reserves.
- **Conditions:** Dew harvesting cannot keep pace with industrial smelting; base hosts powered Windtraps, cisterns, and an unlocked Fremen **Deathstill**.
- **Actions:** Two squadmates raid a nearby scavenger camp using Bene Gesserit *Compel* + slow-blade Swordmaster finishers against shielded guards, extracting Bloodbags and hauling bodies back by Buggy `[S04, S26]`.
- **Interaction:** Blood Purifiers handle immediate hydration while the Deathstill converts corpses into large water volumes piped into refining tanks—linking tactical melee skill directly to industrial output `[S03, S26]`.
- **Result:** Smelting throughput spikes without depleting drinking reserves, freeing the squad to craft higher-tier ornithopter chassis parts.
- **Next decision:** Expand cistern capacity or build a tax-free Basic Sub-Fief satellite near high-density enemy camps.
- **Limitation / counterexample:** Hauling corpses and maintaining Windtraps/Deathstills becomes repetitive logistical upkeep against static, lightly varied camp NPCs criticized as "braindead" by reviewers `[S32, S39]`.

### Situation 4: Cooperative Sandcrawler Spice Harvest vs. Aerial Interdiction
- **Intention:** Harvest a fresh Deep Desert spice blow in a northern PvP sector to score Landsraad points for House Atreides.
- **Conditions:** 8 players from a 32-member guild deploy a Carrier Ornithopter lifting a Sandcrawler, escorted by Scout and Assault Ornithopters `[S05, S27, S28]`.
- **Actions:** Carrier drops the Sandcrawler onto the purple spice plume; crew harvests while spotters scan the horizon for both sandworm sign and rival Harkonnen wings.
- **Interaction:** Rival Scout Ornithopters dive in; pre-patch rocket Scouts could suppress and "goomba stomp" ground crew effortlessly, whereas post-late-June-2025 balance nerfs (slower rocket Scouts, higher heat) give dedicated escort interceptors and ground anti-air time to screen while the Carrier hooks the Sandcrawler aloft seconds before Shai-Hulud breaches `[S07]`.
- **Result:** Half-full spice cargo extracted intact to a nearby temporary Deep Desert sub-fief before Tuesday's Coriolis wipe.
- **Next decision:** Process spice into Melange for guild prescience/gear or commit stock toward a 70,000-point Minor House tile to lock a weekly Sysselraad decree `[S22]`.
- **Limitation / counterexample:** Small guilds and solo players cannot field Carrier + Sandcrawler + escort wings safely in northern PvP sectors, and every Deep Desert forward base is erased every Tuesday regardless of defensive success `[S03, S07, S28]`.

### Situation 5 (Failure / Counterexample): Launch-Era PvE-to-PvP Cliff & Patch-Flagging Accident
- **Intention:** A solo PvE player who loved 50 hours in Hagga Basin enters the Deep Desert at launch (June 2025) to gather Tier 6 Titanium and Stravidium for final schematics.
- **Conditions:** Pre-patch launch rules make 100% of Deep Desert open PvP; solo player flies an unarmed Scout Ornithopter without a 32-player guild escort `[S07, S10]`.
- **Actions:** Lands on a contested rock spire to mine T6 ore; rocket-armed Scout Ornithopters immediately strafe the player on foot and destroy the grounded craft.
- **Interaction:** Ground Holtzman shield / slow-blade mechanics become irrelevant against aerial rocket griefing; even after Funcom split the southern Deep Desert into "Partial Warfare" PvE in late June 2025, an early patch layout oversight briefly misflagged PvE zones as PvP, allowing raiders to wipe trusting PvE bases `[S07, S10]`.
- **Result:** Severe trust damage, Steam sentiment sliding into "Mixed," and player abandonment until later Chapter 3 PvE overhauls and Chapter 4 Single-Player Mode gave solo players viable progression `[S07, S10, S13]`.
- **Next decision:** Illustrates why an abrupt genre switch from cozy/solo PvE progression into mandatory guild PvP destroys retention—and why clear, bug-proof ruleset boundaries are non-negotiable.

### Situation 6 (Limitation / Counterexample): Tax Lapse & Duplicate-Exploit Market Shock
- **Intention:** A casual player takes a two-week break after building an elaborate 10×10+ Advanced Sub-Fief palace in Hagga Basin, planning to sell rare schematics on The Exchange upon returning.
- **Conditions:** Base relies on powered fuel generators and periodic Solari taxes collected in Arrakeen; meanwhile, an unpatched city-banker Solari duplication exploit inflates Exchange prices `[S03, S10, S28]`.
- **Actions:** Player logs back in 16 days later.
- **Interaction:** Depleted generator fuel and missed tax cycles have dropped protective base shields, letting Coriolis storms erode outer walls and storage; simultaneously, Exchange inflation devalues honest Solari savings `[S03, S10]`.
- **Result:** Player shifts future main storage to a compact, tax-free 5×5 Basic Sub-Fief (or migrates to September 2026 Single-Player Mode with decay/tax modifiers disabled) `[S13, S28]`.
- **Next decision:** Shows the double-edged sword of real-time upkeep taxes: they clear abandoned real estate on shared 40-player Sietches, but punish life interruptions for players who value durable creation.

---

## 6. People, AI, social dynamics, and multiplayer topology (R06)

- **Sharded "World" Architecture:** Rather than one seamless single-shard map, each **World** clusters multiple parallel **Hagga Basin Sietches** (~40 concurrent players each, ~64 km²) feeding into shared cross-sietch **Social Hubs** (**Arrakeen** and **Harko Village**, ~100 concurrent players each for Exchange trade, tax payment, and grouping) and a shared **Deep Desert** (~576 km² partitioned into a 9×9 grid of sub-servers holding ~100 players per sector, scaling to hundreds concurrently across the basin) `[S05, S23]`.
- **Guilds & Faction Politics:** Players align with **House Atreides** or **House Harkonnen** and organize into guilds capped at **32 members**, sharing sub-fief permissions, heavy Sandcrawler/Carrier spice operations, and Landsraad influence `[S05, S22, S27]`.
- **NPC & AI Weakness:** Human NPCs in camps and testing stations act as static combat encounters with limited enemy variety and weak tactical behavior—explicitly cited by *Rock Paper Shotgun* ("braindead NPCs") and *GameSpot* (lack of enemy variety) `[S32, S39]`. Story NPCs (Ariste, Zantara, School trainers) deliver scripted quest dialogue and cinematics rather than living, memory-driven routines `[S05, S25]`.
- **Server Evolution (2025 → 2026):** Launch offered only official servers plus partner-rented private Hagga Basin servers (Nitrado, G-Portal, xREALM) still wired into shared Worlds `[S36]`. Facing retention and PvE demands, Funcom shipped **official self-hosted dedicated servers** in May 2026 (Update 1.4, requiring Windows Pro Hyper-V + Steam tools) and full **Single-Player Mode** with custom sliders on September 22, 2026 `[S13, S20, S24]`.

---

## 7. Art direction, audio, UI, and game feel (R07)

- **Visual Direction:** Built in **Unreal Engine 5** with Nanite rock architecture and Lumen global illumination, closely echoing Denis Villeneuve's monumental Brutalist scale, ochre skies, stark shadow boundaries, and sleek dragonfly-winged ornithopters `[S16, S19]`. Critics across IGN, PC Gamer, Eurogamer, and GamesRadar+ repeatedly praised the sheer visual awe of Arrakis `[S31, S33, S37, S38]`.
- **Audio Design:** Orchestral/ambient score by **Knut Avenstroup Haugen** paired with high-craft diegetic soundscapes: drumming sandworm approach vibrations, mechanical ornithopter wing flutter, howling Coriolis winds, and shield hums that carry real tactical information `[S16]`.
- **Feel & Friction:** Traversing cliffs with suspensor belts and piloting ornithopters across vast mesas feel genuinely exhilarating, and base building + Solido Replicator snapping received wide praise `[S06, S10]`. Conversely, on-foot melee combat feels stiff and repetitive, Imperial Testing Stations recycle layouts/enemies, and early UI/onboarding drew mixed reactions ("Paul of all trades" bloat per GamesRadar+) `[S33, S39]`.

---

## 8. Lore, worldbuilding, and narrative structure (R08)

*(Contains plot spoilers for Book One through Chapter 4.)*

- **The Alternate-Timeline Premise ("What If Paul Atreides Was Never Born?"):** To let thousands of players shape Arrakis without breaking or standing in the shadow of Paul Muad'Dib's canonical jihad, Funcom and the Herbert Estate/Legendary crafted a sharp divergence point `[S05]`:
  - **Lady Jessica obeyed the Bene Gesserit** and bore a daughter, **Ariste Atreides**, instead of a son (initially met undercover posing as Fremen scholar "Ari") `[S05, S25]`.
  - Because Jessica remained loyal and uncovered Dr. Wellington Yueh's plot in time, **Duke Leto Atreides survived** the Harkonnen assassination attempt `[S05]`.
  - Arrakis is locked in a protracted **War of Assassins** between surviving **House Atreides** (holding Arrakeen) and **House Harkonnen** (holding Harko Village), while the **Fremen have mysteriously vanished** from the deep desert `[S05]`.
- **Player Narrative Arc (Book One, Launch through Chapter 4):**
  - Character creation opens diegetically with a **Bene Gesserit Reverend Mother** administering the **Gom Jabbar** pain-box test `[S16, S25]`.
  - Shipwrecked onto Arrakis, the protagonist is rescued by outlaw rebel mentor **Zantara ("The Lion")**, completes the mystical **Trials of Aql** to earn Fremen survival wisdom (stillsuit/spice lore), uncovers the mystery of the vanished Fremen and personal genetic lineage (*The Bloodline*), and progresses through free Chapters 2, 3, and 4 (*The Great Convention Part III*, Sept 2026) culminating Book One's political climax `[S13, S25]`.
- **Lore-to-Mechanics Discipline:** Nearly every iconic Herbert rule—stillsuits, shade-hopping, Holtzman shield vs. slow blade, lasgun-shield safety interlocks, blood/deathstill water reclamation, Shai-Hulud rhythm attraction, Landsraad Great Houses—is translated into concrete systemic constraints rather than mere codex flavor `[S03, S22, S26, S27]`.

---

## 9. Production history, team, technology, and pivots (R09)

- **Origin & Scale:** Following Funcom's February 2019 multi-year *Dune* license with Legendary Entertainment and **Tencent's 2020 full acquisition** of Funcom, *Dune: Awakening* became the largest and most expensive production in Funcom's 32+ year history `[S09, S15, S19]`. Development spanned Funcom's Oslo headquarters, international hubs (Bucharest, Lisbon, Raleigh), Swedish subsidiary **The Outsiders**, and external German studio **Nukklear** `[S19, S21]`.
- **Key Pivots During & After Launch:**
  1. **Three-week polish delay (Apr 15, 2025):** Pushed PC launch from May 20 to June 10, 2025 after closed beta feedback `[S17]`.
  2. **Endgame PvP → Partial Warfare PvE Reversal (Late June 2025):** Creative Director Joel Bylos candidly admitted *"no endgame plan survives first contact with the players,"* halving the Deep Desert's mandatory PvP footprint weeks after launch `[S07]`.
  3. **Always-Online MMO → Self-Hosted + Single-Player Mode (May & Sept 2026):** Conceding that survival-crafting players demand private/solo longevity, Funcom rolled out self-hosted dedicated servers (May 2026) and a full Single-Player Mode alongside the Sept 22, 2026 PS5/Xbox/Game Pass release `[S13, S24]`.
- **Post-Launch Studio Contraction (Oct 2025 & Oct 2026):** Despite a record-breaking launch, AAA MMO burn plus steep retention decline forced two painful restructurings:
  - **October 2025:** Layoffs transitioning out of peak production and permanent **closure of The Outsiders** (*Metal: Hellsinger*, acquired 2021) `[S15, S21]`.
  - **October 2026:** Second layoff wave focusing Funcom strictly on live operations for *Dune: Awakening* and *Conan Exiles* (management stated it *"cannot sustain the size and structure required during peak development"*), paired with 22-year veteran CEO **Rui Casais** stepping down at end of 2026 and handing leadership to *Dune: Awakening* EP **Scott Junior** `[S09, S15, S21]`.

---

## 10. Marketing, distribution, and virality (R10)

- **IP & Film Halo:** Synchronized visually and tonally with Denis Villeneuve's *Dune* films via Legendary Entertainment `[S16, S19]`.
- **Pre-Launch Funnel Mastery:**
  1. **Free *Character Creator & Benchmark Mode* (Feb 20, 2025):** Cleverly turned character creation (Gom Jabbar intro) and UE5 hardware benchmarking into free organic social-media sharing four months pre-launch `[S16, S17]`.
  2. **NDA-Free Beta Weekend (May 9–12, 2025) & Influencer Campaign:** StreamForge documented six-figure creator marketing spend generating massive Twitch/YouTube visibility across the strongest ~20-hour Act 1 slice `[S17, S19]`.
  3. **5-Day Paid Head Start (June 5, 2025):** Incentivized Deluxe ($69.99) and Ultimate ($89.99) upgrades, generating ~100,000 concurrent PC players five days before Standard release `[S01, S09, S17]`.
  4. **Second-Wave Console & Game Pass Push (Sept 22, 2026):** Paired PS5/Xbox Series X|S launch with **day-one Xbox Game Pass** inclusion, Single-Player Mode, and Book One finale to re-acquire lapsed and console audiences `[S13]`.

---

## 11. Commercial outcomes and economic analysis (R11 — Oct 13 Amendment)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *Dune: Awakening* (Funcom / Tencent; Steam App ID `1172710`) PC buy-to-play base game ($49.99 Standard, $69.99 Deluxe, $89.99 Ultimate), standalone Season Pass ($24.99), and three quarterly paid DLCs, plus the September 22, 2026 PS5, Xbox Series X\|S, and day-one Xbox Game Pass release. Excludes third-party server-rental fees (Nitrado, G-Portal, xREALM). `[S01, S02, S11, S13, S36]` |
| **Measurement period** | June 5, 2025 PC Head Start / June 10, 2025 1.0 PC launch through December 25, 2026 (covering ~18.5 months of Steam telemetry, two Funcom restructuring waves in Oct 2025 and Oct 2026, and ~3 months post-console/Game Pass launch). `[S01, S13, S14, S15]` |
| **Metric and currency** | Official unit milestone (copies); observed Steam concurrent players (`1172710`); third-party Steam unit and unadjusted gross-revenue estimates (USD); public studio restructuring disclosures. Console sales, Game Pass deal value, and development budget remain undisclosed. `[S08, S09, S15, S29]` |
| **Reported results** | **1,000,000+ PC copies sold** in ~2 weeks (Funcom, June 2025 — fastest seller in Funcom's 32+ year history; *Conan Exiles* needed 12 months for 1M) `[S08]`; Steam all-time peak **189,333 CCU** (SteamDB) / **189,126** (SteamCharts) on June 15, 2025 `[S08, S29, S30]`; monthly Steam average CCU trajectory: **102.6k** (Jun 2025) → **49.4k** (Jul) → **21.5k** (Aug) → **4.8k–9.6k** (late-2025/2026 troughs, briefly dipping below 8-year-old *Conan Exiles*) → **~8.5k** 30-day avg / **17.7k** 30-day peak (late 2026) `[S09, S14, S29]`; two post-launch Funcom layoff rounds (**Oct 2025** including closure of subsidiary **The Outsiders**, and **Oct 2026** refocusing onto live-ops for *Dune* + *Conan Exiles* alongside CEO Rui Casais stepping down) `[S15, S21]`. |
| **Estimated revenue** | **PC (Steam) unadjusted gross revenue (Low / Base / High):** **$55M / $78M / $110M+ USD** across **1.6M / 2.15M / 2.7M** estimated Steam units `[S09, S29]`. **Console / Xbox Game Pass / standalone DLC split:** **Not estimable** from public disclosures `[S13]`. |
| **Method and assumptions** | Anchored on Funcom's confirmed 1M two-week floor and third-party Steam trackers (Gamalytic ~2.2M owners / ~$75M–$80M+ gross; VG Insights & PlayTracker 1.3M–2.7M units). Bounded arithmetic applies monotonically increasing illustrative blended gross realizations per copy of **~$34.4 (low: 1.6M × $34.4 ≈ $55M)**, **~$36.3 (base: 2.15M × $36.3 ≈ $78M)**, and **~$40.7 (high: 2.7M × $40.7 ≈ $110M)** reflecting Standard ($49.99), Deluxe ($69.99), Ultimate ($89.99), and Season Pass ($24.99) mix net of regional pricing and Steam discounts. **Critical qualification:** These are **unadjusted gross receipts**—Valve's ~20%–30% platform cut, refunds, VAT/taxes, and Legendary Entertainment / Herbert Estate licensing royalties are **not deducted**. Furthermore, Gamalytic, VG Insights, and PlayTracker all derive from **correlated review-count and public-profile models** rather than independent audited sales ledgers `[S09, S11, S29]`. |
| **Confidence and uncertainty** | **High confidence** in the 1M+ opening, 189k peak, >90%–95% post-launch Steam CCU drop (from 189k peak / 102.6k launch-month average to 4.8k–9.6k troughs), and subsequent studio downsizing; **moderate-to-low precision** on exact lifetime PC net proceeds (given unknown Deluxe/Ultimate mix and Legendary royalty rate) and **zero precision** on console/Game Pass revenue or total AAA dev/marketing cost. |
| **Costs and sustainability** | Described by Funcom as the **largest and most expensive project in its 32+ year history** (6-year multi-studio UE5 MMO across Oslo, Bucharest, Lisbon, Raleigh, The Outsiders, and Nukklear, plus Legendary IP licensing and six-figure influencer spend) `[S15, S19, S21]`. Exact budget is undisclosed (an illustrative multi-studio AAA benchmark would sit in the high tens of millions to $100M+ range). Following the >90%–95% PC concurrency drop, management explicitly stated it could not sustain peak-development studio headcount `[S15, S21]`. |
| **Judgment** | **Blockbuster box-office opening, but strained AAA live-ops economics relative to peak studio fixed costs.** A $75M+ gross PC opening would be a generational triumph for a lean indie team; for a multi-studio licensed AAA UE5 MMO without a recurring subscription, losing >90% of players within months forced two layoff waves, a subsidiary closure, and a pragmatic 2026 pivot to lean live-ops, Game Pass, self-hosted servers, and Single-Player Mode `[S09, S13, S15, S21]`. |

### Economic explanation

*Dune: Awakening* is a textbook demonstration of the **AAA buy-to-play survival-MMO paradox**. Its licensing halo, polished UE5 presentation, and superb first-50-hour Hagga Basin loop drove an explosive $50–$90 buy-to-play launch (1M+ copies in two weeks; ~189k Steam peak) `[S08, S11]`. Yet without a recurring subscription—and with quarterly $24.99 Season Pass cosmetic/mini-story DLCs depending on an active endgame community—losing >90% of concurrent PC players within months turned a sprawling multi-studio organization into an unsustainable fixed-cost burden `[S09, S15, S29]`. Crucially, eight-year-old *Conan Exiles* retained comparable or higher Steam concurrency during 2025–2026 troughs largely because **open modding, private servers, and solo sandbox replayability** gave it a self-sustaining community tail that *Dune: Awakening* initially locked out `[S09, S18]`. Funcom's 2026 pivot to self-hosted servers, Single-Player Mode, Xbox Game Pass, and lean two-game live-ops reflects hard economic adaptation `[S13, S15, S24]`.

---

## 12. Reception, player testimony, and enjoyment vs. abandonment (R12)

### Named Written Editorial Reviews
*Aggregate scores (PC launch): **Metacritic ~78/100**; **OpenCritic ~78–80 / "Strong" (~83% recommend)** `[S06, S35]`.*

1. **IGN — Travis Northup (June 18, 2025 — 8/10, *"Dune: Awakening Review"*):** Praised it as an *"excellent survival MMO that captures Frank Herbert's sci-fi world incredibly well"* with gratifying progression from desert scavenger to Arrakis warlord; criticized repetitive combat, messy endgame, and launch bugs `[S31]`.
2. **PC Gamer — Christopher Livingston (June 23, 2025 — 80/100, *"Dune: Awakening review"*):** Called it an *"engrossing survival and crafting game"* deeply faithful to Dune's harsh ecology and building loops, while flagging flawed endgame structures `[S37]`.
3. **Eurogamer — Connor Makar (June 18, 2025 — 4/5, *"Three outstanding games in one, dripping with love for all things Dune"*):** Celebrated its synthesis of harsh survival, intriguing alternate-history RPG, and high-stakes PvP `[S38]`.
4. **GameSpot — Cameron Koch, with Tiffany Tse, Kurt Indovina & Tom Caswell (July 14, 2025 — 7/10, *"To Tame A Land"*):** Highlighted hydration mechanics, intuitive base building, and an addictive opening *"Spice Melange cocktail,"* but penalized scarce enemy variety, repetitive Imperial Testing Stations, and a grindy, directionless endgame `[S39]`.
5. **Rock Paper Shotgun — Brendan Caldwell (June 17, 2025 — Unscored):** Praised harsh, atmospheric Arrakis survival (feeling closer to *Rust* than a theme-park MMO), while sharply criticizing *"unintentional comedy, braindead NPCs, and plenty of grindy crafting"* alongside aerial griefing `[S32]`.
6. **GamesRadar+ — Joe Chivers (June 16, 2025 — Unscored, mixed-positive):** Described it as *"both extremely compelling and extraordinarily boring, sometimes at the same time — yet still a true Dune love letter"* and *"a solid but not world changing adaptation,"* faulting tedious opening hours and casual-unfriendly onboarding `[S33]`.
7. **TechRadar — Cat Bussell (June 2025 — Unscored) & Shacknews — Josh Childs (June 2025):** Both praised desert survival adaptation, alternate-timeline narrative hooks, and *Trials of Aql* pacing while flagging combat stiffness and early technical rough edges `[S34, S40]`.

### Steam Player Sentiment & Recurring Testimony
- **Late-2026 Steam Standing:** **~70,500+ reviews**, **~72%–73% Overall ("Mostly Positive")**, **~77% Recent ("Mostly Positive")**—recovering from a day-one launch stability bomb and a mid/late-2025 slide into **"Mixed"** after 2026 PvE, Chapter 3, and Single-Player updates `[S10, S14, S30]`.
- **What Players Love:** The visceral Hagga Basin climb (fearing sun, hoarding water, surviving Shai-Hulud), Villeneuve-grade visual scale, piloting ornithopters, snapping together bases and selling **Solido Replicator** blueprints, and co-op spice expeditions `[S06, S10]`.
- **Why Players Quit:**
  1. **Endgame genre whiplash:** Investing 50 hours in a chill/tense PvE survival world only to hit a mandatory guild-PvP rocket-ornithopter wall for Tier 6 materials `[S07, S10]`.
  2. **Exploit & economy distrust:** Early Solari/item duplication bugs at city bankers eroding Exchange confidence, plus the patch error that briefly misflagged PvE bases as PvP `[S07, S10]`.
  3. **Thin PvE repeatability & weak NPC life:** Repetitive Imperial Testing Stations, stiff combat, static "braindead" NPCs, and real-time base tax/generator decay punishing players who take breaks `[S03, S10, S28, S32]`.

### Why play is enjoyable, compelling, repetitive, or abandoned
- **Intrinsic survival mastery in Hagga Basin:** The opening 40–60 hours deliver a deeply compelling environmental loop—goal (*stay hydrated and cross open erg*) → tactile spatial decisions (shade-hopping, toggling off Holtzman shields before sand crossings, harvesting blood/dew, snapping storm-proof bases and selling **Solido Replicator** blueprints) → genuine awe when rising from desperate scavenger to ornithopter pilot `[S03, S06, S31, S37]`.
- **Upkeep obligation & endgame abandonment cliff:** Retention broke sharply once intrinsic survival escalated into **obligation and genre whiplash**: real-time shield fuel-cell refueling and Advanced Sub-Fief Solari taxes punished intermittent players with storm-decayed bases, while Tier-6 progression pivoted abruptly from tense solo/small-group PvE into mandatory guild-PvP rocket-ornithopter warfare over weekly-wiped Deep Desert mesas—driving >90%–95% PC concurrency loss prior to 2026's self-hosted and Single-Player reliefs `[S07, S10, S13, S28, S29]`.

---

## 13. Modding and user-generated content screening (R15)

- **Screening Verdict:** **`no` for official mod support, DevKit, or Steam Workshop (Windows PC [Steam] and September 22, 2026 PlayStation 5 / Xbox Series X|S consoles [zero modding]; assessed December 25, 2026)**—a stark break from Funcom's hugely modded *Conan Exiles* `[S13, S18]`.
- **Why Official Modding Is Absent:** Two structural barriers: (1) cross-sietch online economy and competitive Deep Desert server authority, and (2) strict **Frank Herbert Estate / Legendary Entertainment IP guidelines** barring official third-party content conversions `[S18, S36]`.
- **What Exists Instead (2025–2026):**
  - **In-game creation (Level 1):** Architectural base building + **Solido Replicator** tradeable blueprints (an ingenious bounded UGC loop inside official rules) `[S03]`.
  - **Configurable Private & Self-Hosted Servers:** Partner-rented servers (Nitrado, G-Portal, xREALM) offer web-panel ruleset sliders (PvP flags, worm threat, storms, harvest yields, decay/taxes) with **zero FTP/mod access** `[S36]`. May 2026 added official Windows Pro Hyper-V self-hosted dedicated servers `[S20, S24]`, and September 2026 added Single-Player Mode with custom sliders `[S13]`.
  - **Tiny Unofficial Scene (Nexus Mods — PC only):** Strictly confined to Single-Player or self-hosted servers by bypassing kernel-level **BattlEye** (`-nobattleye` / launching `DuneSandbox-Win64-Shipping.exe`, blocking official multiplayer) `[S18]`. Tools include *Arrakis Server Manager*, *Dune Server Tool*, UE4SS Lua loaders, *Mélange* mod manager, UI map-zoom tweaks, ReShades, and `Engine.ini` configs—not a content-creation ecosystem `[S18, S20]`.
- **Strategic Lesson:** Blocking modding protected IP and launch economy, yet directly cost *Dune: Awakening* the long-tail community retention engine that kept *Conan Exiles* alive for eight years `[S09, S18]`.

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research comparisons and hypotheses only—not approved Open Legend requirements or new tasks.*

| Observed *Dune: Awakening* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Solido Replicator (portable, tradable architectural blueprints)** | Lets skilled builders turn shelter/camp designs into tangible in-world social and trade value—fitting Open Legend's practical craft and community exchange | Avoid instant holographic "pop-in" magic in grounded worlds; blueprints should guide real material/labor construction rather than teleporting masonry | [Editable shelters](../../../../docs/worlds/base/editable-shelters.md) · [Invention families](../../../../docs/worlds/base/invention-families.md) |
| **Environment as active gameplay law** (shade-hopping, water-as-currency, sandworm vibration discipline) | Make daylight, terrain acoustics, and future optional climate/exposure profiles force meaningful route and timing choices (noting bundled Main currently omits thirst and punitive weather) | Never pair harsh traversal loss with sudden permanent total deletion unless players have unmistakable diegetic warning and recovery agency | [Survival](../../../../docs/worlds/base/survival.md) · [Physical sound (selected design)](../../../../docs/worlds/base/physical-sound.md) · [Player danger](../../../../docs/worlds/base/player-danger.md) |
| **Five-School trainer discovery & hybrid builds** | Unlocking capabilities through meeting real people/mentors in the world gives progression social groundedness and build freedom | Do not reduce mentors to static vending machines with zero memory or ongoing relationship after handing out a skill node | [Knowledge](../../../../docs/worlds/base/knowledge.md) · [Cooperation](../../../../docs/features/goals-and-intentions/cooperation.md) · [Practical competence](../../../../docs/worlds/base/practical-competence.md) |
| **Hagga Basin → Deep Desert genre whiplash** | Keep early, mid, and late-game promises coherent; if optional high-risk zones exist, never wall core progression behind unwanted guild PvP | Do not ship an always-online-only mode or accidentally flip safe/PvP flags in live updates—both shatter player trust | [Hosted worlds and rule profiles (idea)](../../../../docs/game-ideas/hosted-worlds-and-rule-profiles.md) · [Shared campaigns (proposed DG34)](../../../../docs/worlds/base/shared-campaigns.md) |
| **No living NPCs + no official modding = >90%–95% Steam CCU drop** | Double down on Open Legend's two natural long-tail engines: independent, memory-bearing people who keep worlds surprising *and* data-driven authored worlds/mods | Never build a massive fixed-cost AAA live-ops footprint whose survival depends on forcing players into weekly tax/decay chores | [Compelling characters](../../../../docs/projects/compelling-characters-feature-spec.md) · [Continuing communities (proposed DG17)](../../../../docs/worlds/base/continuing-communities.md) · [Extensibility roadmap](../../../../docs/extensibility-roadmap.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (editions, pricing, Steam App ID `1172710`, June 2025 PC launch through Sept 2026 console/Game Pass/Single-Player/Chapter 4) |
| **R02** | §2 (water/sun/sandworm/Coriolis survival, Basic/Advanced Sub-Fiefs, Solido Replicator, Five Schools, Holtzman shield/slow blade/lasgun interlock, Landsraad, absences) |
| **R03** | §3 (hydration, shield/blade/firearm coupling, vehicle tiers, architectural blueprints, endgame economy commodities) |
| **R04** | §4 (Solari/water/fuel sinks, Hagga Basin vs Deep Desert progression, permanent worm loss & Tuesday wipes, banker-dupe shock) |
| **R05** | §5 (6 labeled constructed cross-system situations including launch PvE-to-PvP cliff and tax/exploit counterexamples) |
| **R06** | §6 (40-player Sietches, 100-player Hubs, partitioned Deep Desert, 32-player guilds, weak NPC AI, 2026 self-hosted/solo pivot) |
| **R07** | §7 (UE5 Nanite/Lumen Villeneuve aesthetic, Knut Avenstroup Haugen score, diegetic audio, traversal vs stiff melee feel) |
| **R08** | §8 (no-Paul alternate timeline, Ariste Atreides, surviving Duke Leto, vanished Fremen, Gom Jabbar, Zantara, Book One climax) |
| **R09** | §9 (Legendary 2019 license, Tencent 2020 backing, multi-studio/Nukklear scale, 2025–2026 pivots, Oct 2025 & Oct 2026 layoffs, CEO transition) |
| **R10** | §10 (Villeneuve halo, free Character Creator & Benchmark, NDA-free beta/influencers, 5-day Head Start, Sept 2026 Game Pass relaunch) |
| **R11** | §11 (October 13 commercial evidence table, 1M/2-week milestone, 189k peak, >90%–95% Steam CCU drop vs *Conan Exiles*, fixed-cost analysis) |
| **R12** | §12 (8 named written reviews across IGN, PC Gamer, Eurogamer, GameSpot, RPS, GamesRadar+, TechRadar, Shacknews + 70.5k Steam sentiment arc) |
| **R13** | §14 (concrete Open Legend transfer table mapped to existing owner files) |
| **R14** | §15 (coverage map, reading routes, annotated source register, retrieval boundary) |
| **R15** | §13 (explicit `no` official modding verdict, IP/architecture reasons, Solido Replicator/private server alternatives, `-nobattleye` Nexus utility scene) |

### Reading routes
- **Fast route (5 minutes):** §1 (timeline & editions), §5 (situations 2, 4, and 5), §11 (commercial/retention paradox), and §14 (Open Legend lessons).
- **Endgame & live-ops risk study:** §§4, 6, 9, and 11 (Hagga Basin → Deep Desert cliff, layoffs, and why *Conan Exiles* outlasted launch-era *Dune: Awakening*).
- **Lore route (spoilers):** §8 only after accepting Book One spoilers.

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary: All external facts were gathered through grounded web search summaries on December 25, 2026 without live game execution or direct out-of-sandbox page scraping. Verified outlets, authors, dates, App IDs, and domains are cited directly without fabricating canonical URL slugs.*

- **[S01]** SteamDB / Steam Store / Funcom / Prima Games (`steamdb.info`, `steampowered.com`, `funcom.com`, `primagames.com`): App ID `1172710`, June 5 head start / June 10, 2025 PC launch, Standard $49.99 / €49.99, editions, pre-order bonus.
- **[S02]** Method.gg / GameSpot / IGN / BisectHosting (`method.gg`, `gamespot.com`, `ign.com`, `bisecthosting.com`): Free Chapters vs quarterly Season Pass DLCs (*The Lost Harvest*, *Raiders of the Broken Lands*, *The Water Wars*).
- **[S03]** Official *Dune: Awakening* site / Awakening Wiki (`duneawakening.com`, `awakening.wiki`): Sub-fief Consoles, Solido Replicator blueprints, Exchange marketplace, sandworms, Coriolis storms, water/blood survival.
- **[S04]** Awakening Wiki / Method.gg (`awakening.wiki`, `method.gg`): Five Great Schools (Bene Gesserit, Mentat, Trooper, Swordmaster, Planetologist), Holtzman Shield, Ornithopters.
- **[S05]** Official *Dune: Awakening* site / GameWatcher / Steam Community (`duneawakening.com`, `gamewatcher.com`, `steamcommunity.com`): Alternate timeline (no Paul; Ariste; Duke Leto survives; Fremen vanished), Sietch (~40), Hubs (~100), Deep Desert, Landsraad.
- **[S06]** OpenCritic (`opencritic.com`): PC launch review consensus summary (~78–80 / "Strong"), Hagga Basin survival praise, and traversal/building acclaim.
- **[S07]** Official *Dune: Awakening* site / PC Gamer / PCGamesN / GamesRadar+ / RPS / MassivelyOP (`duneawakening.com`, `pcgamer.com`, `pcgamesn.com`, `gamesradar.com`, `rockpapershotgun.com`, `massivelyop.com`): Deep Desert PvE/PvP backlash, Joel Bylos "Partial Warfare" pivot, Scout Ornithopter rocket nerf, accidental PvE base-wipe patch error.
- **[S08]** Funcom / SteamDB (`funcom.com`, `steamdb.info`): 1M+ sales in ~2 weeks (Funcom fastest seller vs *Conan Exiles*' 1 year); 189,333 SteamDB peak CCU.
- **[S09]** Gamalytic (`gamalytic.com`) / PC Gamer (`pcgamer.com`) / GamesRadar+ (`gamesradar.com`): Gamalytic ~2.2M owners / $75M–$80M+ unadjusted Steam gross; retention dip below *Conan Exiles* during 2025–2026 troughs.
- **[S10]** Steam Community / GamesRadar+ / PC Gamer (`steamcommunity.com`, `gamesradar.com`, `pcgamer.com`): Steam Mixed sentiment drivers (city-banker dupes, anti-cheat response, ornithopter meta, PvP/PvE friction).
- **[S11]** GamesRadar+ / Deep-Desert.com (`gamesradar.com`, `deep-desert.com`): Buy-to-play model, no subscription, $49.99 / $69.99 / $89.99 / $24.99 pricing.
- **[S12]** Official *Dune: Awakening* site / Steam News / Deep-Desert.com (`duneawakening.com`, `steampowered.com`, `deep-desert.com`): Post-launch dates — Chapter 2 (Sept 9, 2025), Chapter 3 (Feb 3, 2026), Water Wars (May 19, 2026), Chapter 4 (Sept 2026).
- **[S13]** Official *Dune: Awakening* site / Funcom / Wikipedia (`duneawakening.com`, `funcom.com`, `wikipedia.org`): Sept 22, 2026 PS5 & Xbox Series X|S launch, day-one Xbox Game Pass, Single-Player Mode with modifiers, Book One finale (*The Great Convention Part III*).
- **[S14]** SteamDB / SteamCharts (`steamdb.info`, `steamcharts.com`): Late-2026 Steam metrics (~70,500 reviews, ~72% Mostly Positive; ~8,530 30-day avg, 17,680 30-day peak).
- **[S15]** GamesIndustry.biz / Game Developer / MMOHuts (`gamesindustry.biz`, `gamedeveloper.com`, `mmohuts.com`): Tencent 2020 acquisition, Oct 2025 layoffs & The Outsiders closure, Oct 2026 restructuring to two live games, Rui Casais → Scott Junior.
- **[S16]** Funcom / Official *Dune: Awakening* site (`funcom.com`, `duneawakening.com`): UE5 Nanite & Lumen, composer Knut Avenstroup Haugen, Character Creator & Benchmark Mode.
- **[S17]** Funcom / PC Gamer / Engadget / GamesRadar+ (`funcom.com`, `pcgamer.com`, `engadget.com`, `gamesradar.com`): Feb 20, 2025 Character Creator, Apr 15 delay to June 10, May 9–12 NDA-free beta, `-nobattleye` flag.
- **[S18]** Nexus Mods / Steam Community / Reddit (`nexusmods.com`, `steamcommunity.com`, `reddit.com`): Official modding absence (Herbert Estate IP + online economy), `-nobattleye` / `DuneSandbox-Win64-Shipping.exe` solo/self-hosted utility mods (*Arrakis Server Manager*, *Dune Server Tool*, UE4SS, *Mélange*).
- **[S19]** Wikipedia / GamesIndustry.biz / PC Gamer / StreamForge (`wikipedia.org`, `gamesindustry.biz`, `pcgamer.com`, `streamforge.com`): Feb 2019 Legendary Entertainment license, Aug 2022 reveal, multi-studio/Nukklear development, Funcom's largest/most expensive project, beta influencer spend.
- **[S20]** Official *Dune: Awakening* site / NVIDIA / Nexus Mods (`duneawakening.com`, `nvidia.com`, `nexusmods.com`): Self-hosted Hyper-V server requirements, NVIDIA DLSS 4 Multi Frame Generation & Reflex, client INI/ReShade tweaks.
- **[S21]** GamesIndustry.biz / Eurogamer / MMOHuts (`gamesindustry.biz`, `eurogamer.net`, `mmohuts.com`): The Outsiders closure (Oct 2025) and Oct 2026 restructuring/leadership transition.
- **[S22]** Official *Dune: Awakening* site / Method.gg (`duneawakening.com`, `method.gg`): Deep Desert 9×9 grid (A1–I9), Landsraad 5×5 board (25 Minor Houses, 70,000 pts/tile, Sysselraad decrees), Chapter 3 overhaul.
- **[S23]** GameSpot / Steam Community (`gamespot.com`, `steamcommunity.com`): Hagga Basin (~64 km², ~40 players/Sietch) vs Deep Desert (~576 km², ~100 players/sub-sector).
- **[S24]** Funcom / Official *Dune: Awakening* site (`funcom.com`, `duneawakening.com`): May 19, 2026 Update 1.4 & *The Water Wars* self-hosted dedicated server rollout.
- **[S25]** TV Tropes / Awakening Wiki (`tvtropes.org`, `awakening.wiki`): Story details (Reverend Mother, Gom Jabbar, Ariste/"Ari", Zantara/"The Lion", *The Bloodline*, Trials of Aql, Sardaukar patrols, heatstroke/shade).
- **[S26]** Awakening Wiki / Method.gg (`awakening.wiki`, `method.gg`): Holtzman Shield, slow blade, Lasgun safety interlock, Fremen Deathstill, Blood Purifier, Dew Scythe, Spice prescience.
- **[S27]** Awakening Wiki / Fandom (`awakening.wiki`, `fandom.com`): First sandworm death (*The Guide*, mercy Sandbike, *Lisan al-Gaib* achievement, Worm Tooth → Crysknife), 32-player guild cap.
- **[S28]** PC Gamer / Method.gg / Steam Community (`pcgamer.com`, `method.gg`, `steamcommunity.com`): Basic Sub-Fief (~5×5, tax-free) vs Advanced Sub-Fief (10×10 base claim, expandable up to 21×21 via Staking Units; 9×9 common centered layout; Solari tax), Carrier/Sandcrawler pads, Tuesday Deep Desert wipe.
- **[S29]** SteamCharts / SteamDB / Gamalytic / VG Insights / PlayTracker (`steamcharts.com`, `steamdb.info`, `gamalytic.com`): Peak 189,126 (June 15, 2025), monthly average decline (102.6k → 49.4k → 21.5k → 4.8k–9.6k), review-model unit/revenue estimates.
- **[S30]** SteamDB / Steam Store / PC Gamer (`steamdb.info`, `steampowered.com`, `pcgamer.com`): Steam review totals (~70.5k), ~72%–73% overall / ~77% recent Mostly Positive recovery.
- **[S31]** *IGN* — Travis Northup (June 18, 2025, 8/10, *"Dune: Awakening Review"*, `ign.com`).
- **[S32]** *Rock Paper Shotgun* — Brendan Caldwell (June 17, 2025, unscored, `rockpapershotgun.com`): Arrakis survival vs. *"braindead NPCs"* and grind.
- **[S33]** *GamesRadar+* — Joe Chivers (June 16, 2025, unscored, `gamesradar.com`): *"both extremely compelling and extraordinarily boring"* Dune love letter & UI/onboarding bloat.
- **[S34]** *TechRadar* — Cat Bussell (June 2025, unscored, `techradar.com`): desert survival adaptation & *Trials of Aql* pacing.
- **[S35]** Metacritic (`metacritic.com`) & OpenCritic (`opencritic.com`): PC launch aggregates (Metacritic ~78/100; OpenCritic Strong ~83% recommend).
- **[S36]** Official *Dune: Awakening* site / Nitrado / G-Portal / xREALM (`duneawakening.com`, `nitrado.net`, `g-portal.com`, `xrealm.com`): Partner-rented private Hagga Basin servers linked to shared Worlds, ruleset sliders, zero FTP/mod access.
- **[S37]** *PC Gamer* — Christopher Livingston (June 23, 2025, 80/100, *"Dune: Awakening review"*, `pcgamer.com`).
- **[S38]** *Eurogamer* — Connor Makar (June 18, 2025, 4/5, *"Three outstanding games in one"*, `eurogamer.net`).
- **[S39]** *GameSpot* — Cameron Koch, Tiffany Tse, Kurt Indovina & Tom Caswell (July 14, 2025, 7/10, *"To Tame A Land"*, `gamespot.com`).
- **[S40]** *Shacknews* — Josh Childs (June 2025, `shacknews.com`): desert survival impressions & combat stiffness critique.
