# Soulmask — full-game research dossier (G198)

**Scope:** CampFire Studio and Qooland Games' tribal open-world survival RPG and NPC-possession colony sim (*Soulmask*, Steam App `2646460`, Windows PC on Steam & Epic Games Store, Steam Deck Playable; no console ports as of late 2026), covering Early Access launch (**May 31, 2024**), free anniversary DLC ***The Golden Legend*** (June 5, 2025), **Version 1.0 + *Shifting Sands* expansion** (April 10, 2026), the Summer 2026 90-Day UI 2.0 Overhaul, and ***Beyond Gravity*** (August 31, 2026). Winter 2026–2027 roadmap items remain explicitly labeled planned. **Research date:** December 25, 2026. **Current pass:** Full R01–R15 + [October 13 economics, enjoyment, lore and creation amendment](../research-economics-engagement-and-creation.md); tracked in the [December 25 scoped ledger](../research-progress-openlegend-adjacent-2026-12-25.md). No firsthand gameplay, source-code audit, or private distributor contract inspection is claimed.

*Soulmask* performs one of the boldest structural inversions in modern survival RPGs: **your true persistent identity is an ancient sentient Mask, not your starting body**. Because your initial avatar is deliberately capped around 50–60 proficiency while captured/recruited rival tribesmen roll up to 120–130 proficiency, unique personality quirks, and faction passives, players literally **possess and body-swap into their recruited NPCs** as active protagonists—while their remaining tribe runs deeply automated crafting, chest-sorting, farming, bonfire-tending, zipline hauling, patrolling, bathing, and campfire-dancing routines. Commercial validation was emphatic: **1,000,000+ copies sold** by 1.0, a **46,833 peak CCU** launch, and an extraordinary **~44,000 CCU 1.0 resurgence** in April 2026. For Open Legend, *Soulmask* illuminates both **the power of deeply differentiated, physically simulated NPCs** and the sharp friction of **menu/UI overload, Bonfire upkeep anxiety, companion AI trivializing combat, and player attachment to a personal protagonist**.

This is desk research and design analysis, not a hands-on playtest or accepted Open Legend contract. Worked situations in §5 are explicitly constructed from documented rules. Lore details appear in §8.

---

## 1. Identity, version boundaries, and player promise (R01)

- **Developer & publisher:** Developed by **CampFire Studio** (China-based veteran team led by Producer **ZIMA**) and published globally by **Qooland Games** (Singapore). Built on **Unreal Engine 4 (UE 4.27)** (confirmed via the official ModKit, not UE5). [S01][S08][S15][S31][S35]
- **Platforms & pricing:** Windows PC via Steam (`App ID 2646460`) and Epic Games Store; Steam Deck Playable (though controller/UI ergonomics draw complaints); **no PS5 or Xbox ports** as of late 2026. Base game is **$29.99 USD** with zero subscription or P2W cash shop. *The Golden Legend* DLC (June 5, 2025) is permanently free; *Shifting Sands* expansion ($19.99 USD standard) was free to claim forever for all owners during its April 10 – May 10, 2026 1.0 launch window. [S15][S20][S21][S39]
- **Release & expansion chronology (2024–Dec 2026):**
  - **Feb 2024 (Next Fest):** Generous **~40-hour playable demo** ranked #13 most-played, driving **400,000–470,000+ wishlists**. [S08][S30]
  - **May 31, 2024 (May 30 PDT) — Steam Early Access:** 64 km² (8×8 km) base world across 6 biomes, Mask possession, base automation, and 70-player dedicated servers. [S01][S30][S41]
  - **Dec 23, 2024 — Official ModKit (UE 4.27) & Steam Workshop:** Opened full `.pak` UGC authoring. [S35]
  - **June 5, 2025 — *The Golden Legend* (Free 1st-Anniversary DLC):** Bronze-age Sanxingdui-inspired Eastern content, *The Golden Mask* (*Divine Eye* / *Bone Discern* / *Stargaze* proficiency and talent scanners), underwater *Sunken Altar*, **Building Planning Mode** (NPC blueprint auto-rebuild), and **Automated Logistics** (powered ziplines/ropeways). [S21][S33]
  - **April 10, 2026 — Version 1.0 + *Shifting Sands* DLC:** Added **three official modes** (*Survival Mode*, *Tribe Mode*, *Warrior Mode*), a massive ancient Egyptian + sci-fi desert map (Lv 1–70), 4 Egyptian god masks (*Horus, Anubis, Sobek, Amun-Ra*), and modular solar/anti-gravity vehicles (*Tribe Sand Boat*, *Falcon-Class Airship*). [S01][S02][S33][S38]
  - **Summer 2026 — 90-Day Post-1.0 Overhaul & Aug 31 *Beyond Gravity*:** Responded aggressively to a bumpy 1.0 rollout with June balance/HUD/AI fixes, July building + Workshop blueprint sharing, August **UI 2.0** overhaul, and the free *Beyond Gravity* endgame completion patch (Lv 61–70 *Burning Highlands*, inverted-pyramid Holy Ruins, airship combat, and 3 new endgame masks: *Shadow Hunter*, *Desert Overlord*, and *Enforcer*). [S02][S12][S21][S34]
- **The player promise:** Escape a sacrificial altar wearing a mysterious precursor Mask, carve a sanctuary in a massive primal wilderness, recruit and directly **body-swap into talented rival tribesmen**, automate a living village of bathing, dancing, crafting, patrolling workers, and conquer ancient pyramids and mechanical precursor ruins solo or with up to 70 players per server. [S03][S04][S06][S36]
- **First session vs. established play:**
  - *First session:* Wake as an escaped sacrificial prisoner bound to an initial Mask, craft leather/stone starter tools, build a modest campfire sanctuary, level early Awareness to unlock a decay-preventing Bonfire, and attempt your first nervous Deterrence capture on a nearby Flint or Outcast scout. [S03][S04][S26]
  - *Established play:* Command up to 18 specialized tribesmen (120–130 proficiency red-tier warriors/crafters cloned via the Mysterious Stone Table), wire powered zipline logistics and Keep-Stock chests across multi-biome compounds, fly Falcon-Class Airships over *Shifting Sands* and *Burning Highlands* Holy Ruins, and transfer endgame 120-cap skills back via Deep Copy. [S02][S03][S33][S41]

---

## 2. Player actions and major mechanics (R02)

### The Mask Possession & Deterrence Recruitment Loop

- **Starter-body inversion:** Your initial custom body has hard weapon/craft proficiency caps around **50–60**, nudging players away from treating it as a permanent sole hero (though late-game **"Deep Copy"** precursor machinery eventually lets attached players copy a trained tribesman's 120+ proficiencies and traits back onto their original starter avatar). [S18][S41]
- **Deterrence (`E`):** Drop a non-boss rival tribesman below **20% HP**, activate Mask **Deterrence**, keep them alive while unconscious using bandages and broth until **Recognition hits 500**, and carry them home (over the shoulder or inside a **Llama satchel**). [S03][S28]
- **Possession & Control Nodes:** Upgrading Mask Control Nodes expands tribe cap from **3 up to 18** (adjustable via server/mode rules). Transferring the Mask onto any recruit puts your prior body to sleep and grants direct control of the host's rolled stats, traits, and high proficiency caps—elite red-tier recruits reach **120** (up to **130** with innate talents), unlocking random weapon/craft mastery perks at **30 / 60 / 90 / 120**. Host activities level that body while **Awareness EXP** feeds your persistent Mask/Chieftain account progression. [S03][S05][S41]
- **Resurrection / Cloning:** Recording a prized 120-cap tribesman at the **Mysterious Stone Table (*Remodel / Perfect Remodel*)** lets you clone/revive them if killed during expeditions—turning rare recruits into protected long-term investments rather than fragile disposable pawns. [S03][S34]

### Base automation, Bonfire upkeep, and NPC daily life

- **Clan Work Priority Queue (`I`) & Chest Filters (`L`):** Players assign top-to-bottom job stacks (logging, mining, farming, ranching, crafting, repairing, patrolling, bonfire tending, sorting), set **"Keep Stock"** caps on benches (maintaining e.g. 50 planks / 20 bricks without burning reserves), filter chests so workers auto-deposit outputs and pull fresh replacement tools when theirs break, and wire **powered ziplines/ropeways** plus **Building Planning Mode** auto-repairs (June 2025). [S04][S33]
- **Biological & social worker simulation:** Recruits track hunger, thirst, stamina, hygiene, and **Mood**, taking autonomous **"Work Breaks"** to sit in chairs, eat at tables, use **toilets**, soak in **baths/hot springs**, drink **brewed alcohol**, and **dance around the campfire**; neglected tribesmen lose efficiency or desert/rebel. [S04][S28]
- **Bonfire decay anchor:** Unlocked around Awareness Strength 5, a fueled **Bonfire** prevents rapid base decay across its radius; players normally assign a top-priority fire-tender NPC using cheap bark/branches. Unforgiving official-server decay timers when fuel lapses remain a major casual-player grievance. [S04][S39]

### Combat, 9 weapon families, Masks, Pyramids, and 1.0 Modes

- **9 Weapon Proficiency Families (~88 active/passive mastery abilities):** **Blade, Bow** (incl. Longbow/Greatbow), **Dual Blades** (rapid bleed + *Spectral Blades*), **Gauntlets** (12 abilities — brawling/grappling), **Great Sword** (sweeping AoE, defense-shredding *Butcher*), **Hammer** (heavy AoE + super-armor), **Shield**, **Spear** (reach, javelin throw, *Terrorizing Lunge*), and **Whip**. Zero firearms or blackpowder weapons. [S05][S24]
- **18 Total Masks:** 10 base masks (*Civilization, Conquest, Rich, Torch of Eternity, Wilderness Mark, Shadow Walker, Ironblood-Guard, Tactical Guidance, Nature Enlightenment, Explorer*), 1 free DLC mask (*The Golden Mask*), 4 initial *Shifting Sands* god masks (*Horus* aerial soaring, *Anubis, Sobek, Amun-Ra*), and 3 *Beyond Gravity* endgame masks (*Shadow Hunter*, *Desert Overlord*, and *Enforcer*). [S18][S21][S22][S33]
- **Ancient Pyramids vs. Holy Ruins:** Ancient Pyramids summon 3 escalating tiers of apex Temple Guardians (*Saber-toothed Predator, Fogfrog, Vajra Ape, Tempest Griffin, Titan Mammoth*) using looted **Worship Containers**, unlocking Mask Data Updates; **Holy Ruins** are subterranean precursor dungeons packed with **mechanical guardians and traps** dropping refinement crystals bridging Iron → Steel → Red Crystal tech. [S05][S26]
- **Three Official 1.0 Game Modes (April 2026):** *Survival Mode* (classic Awareness-gated EA loop), *Tribe Mode* (civilization progression gated by Tribe Level/bosses with **wandering merchants/reputation events** and frequent barbarian base raids), and *Warrior Mode* (streamlined combat/boss-rush with minimized survival upkeep). [S38]
- **Mounts & Mobile Bases:** **Alpacas** (~350 weight), **Llamas** (800+ weight, haul unconscious recruits/babies), **Jaguars/Panthers** (combat/speed), **Capybaras** (farm livestock), **Giant Elephants** (late-game mobile-base platforms), plus *Shifting Sands*' **Tribe Sand Boats** and **Falcon-Class Airships**. [S02][S28][S33]
- **Explicit mechanical absences:** No firearms/blackpowder, no PS5/Xbox ports or crossplay, no branching voiced CRPG narrative trees, no global MMO auction house, and no P2W microtransactions. [S15][S24][S34][S36]

---

## 3. Items, entities, and composition (R03)

- **Six technology eras:** **Leather/Stone → Bone → Bronze → Iron** (major Awareness ~40 inflection) **→ Steel → Mysterious / Red Crystal** endgame (plus anti-gravity modules in *Shifting Sands* / *Beyond Gravity*). [S02][S26]
- **Faction-specific passive traits:** Recruiting across distinct tribes shapes item and build composition—**Flint** artisans roll blacksmithing/crafting efficiency bonuses, **Claw** warriors roll elite melee/crit passives, and **Fang** hunters roll archery/poison/gathering advantages—turning NPC scouting into a living "gear & talent hunt." [S06][S23]
- **Storage, gear composition & bench proliferation:** Weapons, tiered armor sets (Leather → Bone → Bronze → Iron → Steel → Red Crystal), craftable armor/weapon mod modules, bandages/broths/stews, and Worship Containers assemble across specialized workstations. While chest filtering and Keep-Stock orders enable remarkable automation, critics (*Chalgyr's*) noted massive crafting-station proliferation forcing huge warehouse halls of specialized benches; death drops carried gear in a recoverable backpack (subject to server drop rules) while Mysterious Stone Table backups protect prized tribesmen's bodies. [S03][S04][S26][S27]

---

## 4. Progression, fictional economy, time, and replay loops (R04)

- **Dual progression & Awareness friction:** Personal account growth (**Awareness Strength**) gates tech-tree eras while recruited host bodies carry **120–130 skill caps**. Solo players frequently criticized Awareness Strength and Bonfire reputation grinding as slow camp-farming chores—directly prompting 1.0's alternative *Tribe Mode* and *Warrior Mode*. [S03][S25][S38][S39]
- **Fictional economy:** Primarily self-sufficient tribal supply chains supplemented by **Copper Coins, Gold Coins, and Wandering/Traveling Merchants** (especially active in *Tribe Mode* and *Shifting Sands*) buying/selling provisions, ore, and rare goods. [S36][S38][S42]
- **Server resets, solo recovery, decay, and return loops:** Official PvP servers enforce **scheduled raid windows** (evening/weekend vulnerability rather than 24/7 offline raid protection) and periodic wipes around major updates, while private/unofficial 70-player clusters customize no-wipe, ORP, and grind multipliers. In solo/PvE play, dying in a possessed body loses that individual tribesman permanently *unless* recorded at a Mysterious Stone Table (*Remodel*), while voluntary fresh-save restarts carry zero cross-world meta-progression—players restart mainly for new official modes (*Tribe Mode*/*Warrior Mode*) or major expansions (*The Golden Legend*, 1.0/*Shifting Sands*, *Beyond Gravity*), lifting active CCU back to ~44,000 in April 2026 before settling into a healthy 1,600–2,600 daily peak core. [S03][S10][S36][S38]
- **Monetization separation:** Clean $29.99 base + free 1st-anniversary DLC + $19.99 major expansion (gifted free to all owners for 30 days at 1.0 launch); zero P2W store. [S15][S20][S21]

---

## 5. Worked interactions and concrete situations (R05)

*All seven situations below are explicitly constructed from documented rules (through August 2026); they are not firsthand play logs.*

1. **Scouting, deterring, and cloning an elite 120-cap Claw warrior**
   - *Intention:* Replace the 50-capped starter avatar with a top-tier melee fighter capable of conquering the Vajra Ape pyramid.
   - *Conditions:* Mask Control Node upgraded; *Golden Mask*'s scouting nodes (*Divine Eye* / *Bone Discern* / *Stargaze*, or manual inspection) used near a Claw Tribe barrack; Llama mount nearby with bandages and broth.
   - *Actions:* Spot a red-tier Claw warrior with 124 Great Sword cap and crit passives, reduce them under 20% HP without killing them, press `E` to **Deter**, feed broth/bandages until Recognition reaches 500, load them into the Llama satchel, ride home, register their data at the **Mysterious Stone Table (*Remodel*)**, and transfer the Mask onto them.
   - *Interaction:* Combat restraint (don't kill the target!) + animal haulage (Llama) + backup cloning (Stone Table) + body-swapping transform enemy camps into living character-recruitment hunts.
   - *Result → Next decision:* Level Great Sword through 30/60/90/120 milestones to unlock sweeping armor-shredding moves while leaving the old body resting at camp.
   - *Limitation/counterexample:* Players deeply attached to their starter avatar's appearance resent abandoning it for ~50 hours until late-game **Deep Copy** machinery unlocks. [S03][S05][S28][S33][S41]

2. **Wiring a self-sustaining Iron Age tribal compound**
   - *Intention:* Eliminate manual logging, smelting, farming, and bonfire babysitting while scouting Volcano ruins.
   - *Conditions:* 12 recruited tribesmen (Flint artisans + Fang gatherers); chest filters (`L`), Keep-Stock orders, Bonfire, dining tables, toilets, bath, and brewed alcohol set up.
   - *Actions:* Assign top-priority Bonfire tending with cheap bark, configure Keep-Stock caps on iron ingots/planks/stews, wire powered ziplines between a ridge mine and central smelters (June 2025 update), and stock baths/alcohol so workers restore Mood autonomously during Work Breaks.
   - *Interaction:* Work queues + chest filters + biological needs (hygiene/toilets/baths/dancing) turn a survival base into a living self-tending village.
   - *Result → Next decision:* Depart on multi-day pyramid expeditions confident the base stays fueled, fed, repaired, and stocked.
   - *Limitation/counterexample:* Erratic pathfinding ("standing in corners like time-out") or a broken fuel filter can still let a Bonfire burn out and rapidly decay structures if unchecked on default official timers. [S04][S27][S33][S39]

3. **AI combat companions trivializing a Pyramid Guardian (counterexample)**
   - *Intention:* Defeat the Plateau Vajra Ape pyramid boss solo with recruited escorts.
   - *Conditions:* High-level armored Claw bodyguard deployed as combat follower; player holding bow and bandages.
   - *Actions:* Summon the boss with a Worship Container, send the heavily armored companion to draw aggro and tank combos while firing arrows safely from range.
   - *Interaction:* As *FullCleared*'s 80-hour 1.0 review observed, highly durable companion AI can absorb boss mechanics so reliably that players bypass directional melee risk altogether.
   - *Result → Next decision:* Secure the inner-sanctum Mask Data Update quickly—at the cost of flattening solo combat tension.
   - *Limitation/counterexample:* Demonstrates the razor-thin tuning line between "helpful companions" and "companions playing the combat game for you." [S05][S25]

4. **Operating a Falcon-Class Airship in *Shifting Sands* / *Beyond Gravity* (2026)**
   - *Intention:* Assault the inverted-pyramid Holy Ruins in the Lv 61–70 Burning Highlands.
   - *Conditions:* *Shifting Sands* expansion + Aug 2026 *Beyond Gravity* patch; Horus Mask (*Celestial Wings*) unlocked; modular solar/anti-gravity **Falcon-Class Airship** constructed.
   - *Actions:* Crew and stock the airship with tribesmen and weapons, soar over hostile desert dunes and sand bandit camps, engage aerial/tower hazards, and descend into precursor anti-gravity ruins.
   - *Interaction:* Mobile vehicle bases + Egyptian god masks expand late-game vertical traversal far beyond base-game rainforest trekking.
   - *Result → Next decision:* Harvest anti-gravity building modules to construct floating desert fortresses.
   - *Limitation/counterexample:* At April 2026 1.0 launch—four months *before* *Beyond Gravity* arrived—the expansion's endgame felt conspicuously unfinished, driving its Mixed (~66%) DLC score. [S02][S14][S21][S43]

5. **Managing a *Tribe Mode* base invasion and merchant trade (1.0)**
   - *Intention:* Grow a defensive civilization without grinding solo Awareness Strength loops.
   - *Conditions:* 1.0 *Tribe Mode* selected; patrol routes assigned; traveling merchants visiting with copper/gold coin offers.
   - *Actions:* Trade surplus crafted goods with wandering merchants for rare provisions, equip barracks guards with spears/shields, and coordinate with recruited archers to repel escalating barbarian raids while Building Planning Mode blueprints guide post-raid auto-repairs.
   - *Interaction:* Shifts the game's heartbeat from lone explorer grind toward fortified colony defense and commerce.
   - *Result → Next decision:* Unlock next civilization tier through Tribe Level and boss milestones.
   - *Limitation/counterexample:* Managing F1–F10 tabs, bench bloat, and raid logistics across 15+ workers still triggers "micromanagement hell" complaints even after UI 2.0. [S33][S34][S38][S39]

6. **70-player official PvP scheduled raid window vs. private server tuning**
   - *Intention:* Defend a fortified tribe base against rival player clans on an official PvP server.
   - *Conditions:* Official 70-player server using evening/weekend raid windows and periodic update wipes; patrolling NPC guards and traps positioned.
   - *Actions:* Fortify steel gates, assign archer towers, store prized 120-cap blueprints in Stone Tables, and rally online clanmates during weekend raid windows.
   - *Interaction:* Combines *ARK*/*Conan*-style clan warfare with autonomous NPC garrisons.
   - *Result → Next decision:* Either hold territory or lose weeks of stockpiles to alpha clans/cheaters—causing many players to migrate to private PvE/ORP clusters.
   - *Limitation/counterexample:* Official PvP hacking, alpha-clan dominance, and wipes remain top negative Steam review drivers. [S14][S36][S39]

7. **Early UI & steep learning-curve friction (counterexample)**
   - *Intention:* Onboard a newcomer on Steam Deck or keyboard/mouse into crafting, chest filtering, and tribe assignment during the first 5 hours.
   - *Conditions:* Dense F1–F10 management panels, scrolling uncategorized recipe trees, complex Deterrence/Recognition steps, and sparse tooltips.
   - *Actions:* Player struggles to figure out why workers ignore benches or why their starter avatar stopped leveling past 50, fumbling through hotbar swaps and tiny Deck text.
   - *Interaction:* Deep simulation without proportional onboarding clarity turns inventive mechanics into opaque menu wrestling.
   - *Result → Next decision:* Either install *Tasty HUD* / await Aug 2026 **UI 2.0** or refund inside 2 hours—explaining why a 1M-copy hit sat at 75% Mostly Positive before Summer 2026's UI/AI overhaul lifted recent reviews to ~83%. [S02][S27][S34][S39][S40]

---

## 6. People, AI, social systems, and multiplayer (R06)

- **Deeply simulated workers without conversational minds:** *Soulmask*'s tribesmen excel at **embodied physical routines and biological needs** (eating, drinking, sleeping, using toilets, soaking in hot springs, drinking alcohol, campfire dancing, randomized positive/negative quirks, and specialized jobs/patrols). Yet they have **no voiced dialogue, personal memory narratives, or unscripted conversation**—so notably, Nexus modders built experimental **OpenAI/Gemini/local-LLM AI companion chat mods** to layer speech onto them! [S04][S16][S28][S34]
- **Multiplayer architecture:** Supports solo local play, co-op, and **70-player dedicated servers (`-MaxPlayers=70`)** plus multi-map **Server Clusters**. Official PvP uses scheduled raid windows and periodic wipes; unofficial servers heavily favor PvE, offline-raid protection, and relaxed decay/Awareness sliders. [S33][S36]

---

## 7. Art, audio, interface, and feel (R07)

- **Aesthetic identity:** Vibrant UE 4.27 Mesoamerican/Amazonian jungle ruins fused with glowing precursor sci-fi tech (*PC Gamer*: *"Mesoamerican theme, Bionicle masks, and the occasional Destiny guy"*), expanded to Chinese Bronze Age Sanxingdui (*The Golden Legend*) and sci-fi Ancient Egypt (*Shifting Sands*—though desert visual monotony drew some "desert fatigue" critique). [S02][S14][S17][S33]
- **Audio & localization:** Strong ambient wilderness and tribal percussion soundscapes; sparse non-voiced vocalizations; early rough English machine-translation artifacts improved through iterative patching. [S34]
- **Interface evolution:** Historically cluttered F1–F10 menus, bench duplication, and weak Steam Deck/controller ergonomics prompted CampFire's dedicated **June 2026 HUD redesign** and **August 2026 UI 2.0** overhaul (plus planned Winter 2026–2027 controller upgrades). [S02][S34][S39]

---

## 8. Story, narrative, and lore (R08 — Spoilers)

*Warning: Spoilers below for Soulmask's precursor sci-fi mythos, Holy Ruins revelations, and expansion framing.*

- **Precursor sci-fi mythos & Pyramid cosmology:** Playing as "the last one"—a prisoner escaping a tribal sacrificial altar—the player bonds with a sentient **Mask** built by a vanished hyper-advanced precursor civilization that mastered neural consciousness transfer, biological cloning (*Mysterious Stone Table*), anti-gravity vessels, and robotic mechanical guardians buried inside subterranean **Holy Ruins**. Above ground, ancient Mesoamerican-echoing **Pyramids** house apex biological Temple Guardians unlocked via **Worship Containers**, bridging primal wilderness ecology with buried sci-fi ruins. [S03][S05][S06][S26]
- **Five base human groups & expansion mythologies:** **Flint Tribe** (defensive craft/blacksmith specialists), **Claw Tribe** (elite melee/crit warriors), **Fang Tribe** (wilderness archery/poison/gathering experts), **Outcasts** (randomized wanderers), and unrecruitable **Plunderers** guarding ruins. Free anniversary DLC ***The Golden Legend*** weaves bronze-age **Sanxingdui** Eastern mysticism (*The Golden Mask*, underwater *Sunken Altar*) into the precursor network, while 1.0's ***Shifting Sands*** + ***Beyond Gravity*** expand into an Egyptian-mythic sci-fi desert (**Desert Wolf**, **Savagehorn**, inverted-pyramid ruins, and deific masks of *Horus, Anubis, Sobek, Amun-Ra*). [S02][S06][S21][S22][S23][S33]
- **Lore-to-play link:** The precursor consciousness-transfer fiction directly justifies *why* you can possess NPCs, clone bodies at Stone Tables, summon mechanical temple guardians, build solar/anti-gravity airships, and eventually transfer 120-cap skills back via Deep Copy—reaching players primarily through environmental ruins, item tablets, and mask-node unlocks rather than linear dialogue cutscenes. [S02][S03][S06][S41]

---

## 9. Production and development (R09)

- **CampFire Studio & Qooland Games:** A China-based veteran team ("not large in scale," 10+ years industry experience, Producer ZIMA) paired with Singapore-registered publisher **Qooland Games** specifically to execute global Western/Asian survival-sandbox publishing. [S01][S08][S31]
- **Responsive post-1.0 recovery:** After delaying 1.0 from late 2025 to **April 10, 2026**, launch crashes, incomplete *Shifting Sands* endgame, and balance turbulence drew immediate press scrutiny (*MassivelyOP*). CampFire's candid apology and disciplined **90-Day Overhaul Plan** (June balance/AI → July blueprints → August UI 2.0 + free *Beyond Gravity* endgame completion) measurably turned recent Steam sentiment around (~75% overall → **~83% Very Positive recent**). [S02][S12][S21][S40]

---

## 10. Marketing, distribution, promotion, and virality (R10)

- **The 40-hour Next Fest demo gambit:** Instead of a 2-hour teaser, CampFire shipped an unusually generous **~40-hour Steam Next Fest demo (Feb 2024)**—ranking **#13 most-played** and convincing skeptics that its possession and automation hooks were real (driving **400k–470k+ wishlists**). [S08][S30]
- **Lurkit creator seeding & goodwill DLC:** Qooland Games ran a data-driven **Lurkit** creator campaign across NA, UK, Germany, and France (millions of YouTube views, hundreds of thousands of Twitch hours) to launch past 100k copies in <48 hours, then reinforced community advocacy by gifting *The Golden Legend* permanently free (June 2025) and offering the $19.99 *Shifting Sands* expansion **free to keep for 30 days at 1.0 launch**—triggering a massive **~44,000 CCU 1.0 rebound**! [S10][S13][S20][S21][S30][S32]

---

## 11. Commercial and participation context (R11)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *Soulmask* PC base game (`Steam App ID 2646460`, Epic Games Store; $29.99 USD), free *The Golden Legend* DLC (June 2025), and *Shifting Sands* expansion ($19.99 after May 10, 2026 free-claim window). No consoles, subscriptions, or cash shop. |
| **Measurement period** | May 31, 2024 EA launch through April 2026 1.0 milestone (**1M+ copies**) and late-2026 Steam tracker snapshots (~2.5 years). |
| **Metric and currency** | Official disclosed unit milestones; Steam concurrent counts & review tallies; third-party gross revenue estimates (USD). **No audited developer/publisher net revenue, Qooland split, or studio profit disclosed.** |
| **Reported results** | **400k–470k+ wishlists**; **100k+ copies** in <48h (June 2024); **200k+** launch week; **400k+** in 50 days; **500k+** late 2024; **1,000,000+ copies sold** officially announced at 1.0 (April 2026). All-time Steam peak **46,833 CCU** (June 9, 2024); 1.0 resurgence **~44,000 CCU** (April 2026); durable 2026 daily baseline **1,600–2,600 peak CCU**; ~23,000+ total Steam reviews. [S07][S10][S13][S30] |
| **Estimated revenue** | **VG Insights / Sensor Tower** estimates ~999k units / **~$21.2M gross premium revenue**; conservative Raijin models run lower (~$7.8M on smaller modeled unit baselines that lag the official 1M milestone). Cross-checking the officially confirmed **1,000,000+ copies** at $29.99 base across regional China/Asian/Western pricing and discounts (illustrative weighted realized price $15 low / $19 base / $23 high) yields a bounded **base-game gross range of ~$15M (low) / ~$19M–$21M (base) / ~$23M+ (high)** before ~20%–30% Valve / 12% Epic storefront fees, refunds, taxes, and Qooland publishing share. Post-May-2026 paid *Shifting Sands* sales and net studio profit are **not estimable**. [S07][S10][S15] |
| **Method and assumptions** | Anchors on officially announced 1M+ sales milestone cross-checked against VG Insights' $21.2M estimate, adjusting downward from $29.99 list for substantial Asian/regional pricing and launch/seasonal discounts. Note that VG Insights and Raijin both rely on **correlated Steam review-count models** (not independent audited ledgers), and Steam-only trackers diverge from the official 1M+ multi-storefront total because of Epic Games Store sales and heavier Asian regional pricing tiers. |
| **Confidence and uncertainty** | **High confidence** in 1M+ commercial scale and strong studio ROI; **moderate uncertainty** on exact geographic price mix, Epic Games Store share, post-promo DLC conversion, and Qooland Games revenue split. |
| **Costs and sustainability** | Mid-sized ("not large") China-based UE4 veteran studio generating ~$15M–$23M+ gross consumer spending with player-hosted/rented dedicated servers (plus bounded official servers), comfortably funding two free/promotional major expansions, a 90-day 1.0 overhaul, and a 2026–2027 roadmap. [S02][S21][S31] |
| **Judgment** | **Clear commercial success for both developer and publisher.** Demonstrates how a distinct mechanical twist (NPC possession + deep tribal automation) backed by a fearless 40-hour Next Fest demo and goodwill DLC promotions can break a debut Chinese studio past 1 million Western + global PC sales. |

### Economic explanation

*Soulmask* cracked the brutal survival-crafting market right after *Palworld* and *Enshrouded* by turning two high-friction barriers into strengths: (1) its **40-hour demo** eliminated buyer doubt about whether an unknown studio's deep tribal simulation was real; and (2) offering **$19.99 *Shifting Sands* free during 1.0 launch month** converted existing owners into a massive **~44,000 CCU second launch wave**, driving new full-price base purchases that pushed total sales past 1,000,000 copies. [S07][S10][S20][S21][S30]

---

## 12. Reception, reviews, and player feedback (R12)

### Substantive written editorial reviews & impressions (9 distinct named outlets)

*Aggregator note:* Metacritic & OpenCritic remain TBD (too few scored major-outlet verdicts), though OpenCritic tracks partner reviews around 7.5–8/10 and Metacritic indexes *Gamersky*'s 78/100 provisional EA review. [S19]

| Source / edition | What worked for the critic | What resisted or disappointed |
| --- | --- | --- |
| **Jason Siu, *FullCleared* (May 5, 2026; 1.0 + *Shifting Sands*, ~80h co-op, unscored)** [S25] | Praised jungle atmosphere/weather, 3-story base building, vastly improved 1.0 AI stair pathing, and **over 1,500 QoL improvements/additions** since Early Access. | Criticized AI companions trivializing boss combat, tedious Bonfire/camp-farming grind, friction of playing *through NPCs*, and late-game burnout before even entering *Shifting Sands*. |
| **Hayden T., *Chalgyr's Game Room* (Apr 14, 2026; 1.0 + *Shifting Sands*; 8.0/10)** [S27] | Praised stunning rainforest/desert biomes, fluid over-the-shoulder melee, and compelling mask + tribal automation synergy (rewarding scouting elite hosts and tuning self-running compounds). | Cited brutally steep poorly explained learning curve, duplicate-bench crafting bloat, and erratic workers standing in corners *"like they are in time-out."* |
| **Guillaume Dreher, *TryAGame!* (Apr 10, 2026; 1.0; 7.5/10)** [S44] | Praised content-rich fusion of exploration, combat, mask progression, and deep base/NPC automation. | Noted dense systemic weight and lingering survival-sandbox rough edges. |
| **Petr Polák, *Gaming Professors* (Dec 8, 2024; EA; 7.5/10)** [S29] | Highlighted captivating mystical tribal world, leveling/skill trees, and companion management systems. | Noted Early Access friction and polish ceilings. |
| **Eliot Lefebvre, *Massively Overpowered* (Apr 14, 2026; 1.0 launch analysis)** [S12] | Noted ambitious survivalbox scope (NPC automation, deific masks, airships). | Documented messy 1.0 rollout forcing developer apologies for crashes, tutorial skips, and boss/combat balance spikes. |
| **Issy van der Velde, *PCGamesN* (June 5, 2024; EA)** [S11] | Celebrated lush Mesoamerican-inspired setting, inventive Mask mind-control/possession twist, and *"Palworld with people"* hook. | Flagged rote survival opening, EA jank, and rough building snaps. |
| **Lincoln Carpenter, *PC Gamer* (May 31, 2024; EA)** [S17] | Highlighted compelling tribal workforce delegation and strong early player traction. | Noted survival-genre familiarity and early optimization/server hurdles. |
| **Jacob, *The Gaming Outsider* (Aug 25, 2024; EA)** [S45] | Praised ditching a fixed protagonist for a "plot-armored" mask-swapping architecture over captured tribesmen. | Noted niche mechanical complexity and onboarding weight. |
| ***NGOHQ* (Apr 13, 2026; 1.0 review)** [S09] | Praised 1.0 breadth, tribal automation, and pyramid/ruin progression. | Noted steep learning curve and solo time demands. |

### Direct Steam player testimony

*Steam surface snapshots:* Base game holds **Mostly Positive (~75% across ~18.9k Steam-purchase reviews; ~75.8%–77.1% across ~23k total reviews)** and **rebounded to Very Positive (~83% recent)** in late 2026 after UI 2.0 and *Beyond Gravity*. The separate ***Shifting Sands* DLC** page sits at **Mixed (~66%)** due to its incomplete launch endgame (prior to *Beyond Gravity*) and desert visual monotony. [S07][S10][S14][S40][S43]

- **Positive testimony:** Best-in-class tribal automation (Keep-Stock crafting, sorting, farming, hot-spring morale, patrols), thrilling NPC talent scouting & body-swapping, generous free content/DLC, deep weapon skills, and memorable pyramid bosses. [S14][S39]
- **Negative testimony:** Cluttered F1–F10 UI/menus and rough Steam Deck controls; punishing solo Awareness/reputation grind; unforgiving Bonfire decay timers punishing real-life breaks; official PvP cheaters/wipes; and frustration with the starter-body 50-cap prior to discovering Deep Copy. [S14][S34][S39][S41]

### Why play is enjoyable, compelling, repetitive, or abandoned

- **Why the loop pulls players in:** Scouting enemy camps for red-tier 120-cap specialists turns ordinary bandit clearing into an exciting talent-hunting loop, while wiring Keep-Stock chests, ziplines, and worker bath/dance breaks converts tedious gathering into watching a bustling, self-sustaining tribal settlement hum smoothly. [S03][S04][S27]
- **Where frustration or abandonment strikes:** Player churn splits sharply across three distinct friction sources: (1) **onboarding/UI burden** (F1–F10 tabs, bench sprawl, and weak controller mapping—partially alleviated by Aug 2026 UI 2.0), (2) **balance/pacing friction** (solo Awareness grind, AI companions trivializing boss tension, and unforgiving Bonfire fuel decay punishing time away), and (3) **preference mismatch** (players who bond with their custom protagonist dislike being forced into NPC hosts for 50 hours before Deep Copy unlocks). [S14][S25][S34][S39][S41]

---

## 13. Creation, modding, and R15 investigation (R15)

**R15 Applicability Gate: YES (PC Steam Workshop + Nexus Mods; assessed December 25, 2026).** CampFire Studio launched an official **UE 4.27 Soulmask ModKit** and native **Steam Workshop** on **December 23, 2024** (expanding blueprint sharing in July 2026), reaching **~1,700–1,770+ Steam Workshop items** plus **~53+ Nexus Mods** packages. [S02][S16][S35][S37]

### 1. Three-level creation distinction & platform vs. creator boundary

- **Level 1 — Native play/building:** Modular bases, multi-story fortresses, zipline networks, Building Planning Mode blueprints (shareable on Workshop as of July 2026), and mobile Elephant/Airship decks. [S02][S33]
- **Level 2 — Official UE 4.27 ModKit & Steam Workshop:** Custom items, armors, buildings, maps, UI skins, AI/stat tweaks, and total-conversion packs packaged via an integrated **"Create UGC"** `.pak` uploader. [S35][S37]
- **Level 3 — External Nexus Mods / Script tools:** Manual body/texture meshes, translation fixes, and experimental **OpenAI/Gemini/local-LLM AI companion chat utilities** adding spoken personality to vanilla workers. [S16]

| Platform / engine provides (*Soulmask*) | Creator must supply |
| --- | --- |
| Official **UE 4.27 ModKit**, **"Create UGC"** `.pak` uploader, and **Steam Workshop** (incl. blueprint sharing) | Custom assets, blueprints, balance curves, UI layouts, and custom maps |
| 70-player dedicated server Workshop loading | Strict client/server mod-list sync and manual bulk blueprint overrides (no batch data-editor tool) |

### 2. Representative mods, workflows, governance, incentives, and transfer limits

- **Representative community work (R15.3):** ***Soulmask Extreme*** by SiberCat (fantasy magic/teleportation/companion overhaul); ***Tasty HUD* & *Tasty Framework*** by Noms (major UI clarity overhaul); ***Lucifer's Mod Pack / Glass Building***; ***Collection Packs*** by squash20 (medieval building sets/benches); ***NMT Armor Series*** by Khatsuya; *Stack Mods* / *Coin Craft*; and Nexus LLM companion-chat utilities. [S16][S37]
- **Mod vs. compatibility patch vs. server collection & constructed workflows (R15.2):** Individual `.pak` mods add armors, buildings, or HUD widgets; shared frameworks (*Tasty Framework*) and patch overrides mediate overlapping UE4 asset tables; and Steam Workshop Collections let 70-player private servers publish pinned mod lists synced on join. *Novice workflow (from Workshop/blueprint docs):* Save a base layout via in-game Building Planning Mode, upload it directly to Steam Workshop (July 2026 feature), or subscribe to vetted Workshop packs for instant local/co-op use without installing UE4 tools. *Expert workflow (from ModKit/Nexus docs):* Install the UE 4.27 Soulmask ModKit; duplicate or author custom armor/building assets or HUD blueprints (or build external Nexus mesh/LLM chat utilities); preview locally in single-player; cook via **"Create UGC"** into a `.pak` and upload to Steam Workshop; dedicated server admins pin Workshop IDs so joining clients sync matching versions; update blueprints when major patches (UI 2.0, *Beyond Gravity*) alter base UE4 structs. Authors own mod bug reports while CampFire owns ModKit engine bugs. [S02][S16][S35][S37]
- **Durability & failure mode (R15.4):** Lack of a native batch-editing tool makes global balance changes (like stack sizes across thousands of items) tedious to author and fragile across patches; load-order overrides silently shadow earlier DataTable edits; mismatched client/server Workshop mods block multiplayer entry; and removing building/item-adding `.pak` mods mid-save strips custom objects or risks save corruption. [S37]
- **Distribution governance, permissions & IP boundaries (R15.5):** Primary distribution via **Steam Workshop** (~1,700–1,770+ items) operates under Valve's Subscriber Agreement and CampFire Studio's UGC moderation (search/tag curation, takedowns for malicious scripts or infringing third-party IP), while secondary **Nexus Mods** (~53+ items) enforces author-set redistribution permissions, malware scanning for external executables/LLM chat bridges, and dependency attribution. [S16][S37]
- **Creator incentives & unpaid production (R15.6):** All Workshop blueprints, overhauls, and Nexus mods are free to players, built by **unpaid volunteer creators** driven by UI frustration (*Tasty HUD*), roleplay aesthetics (*Collection Packs*, *NMT Armor*), and community server curation; no official paid-mod marketplace exists, leaving external Ko-fi/Patreon donations optional while volunteer authors bear ongoing patch-compatibility labor. [S16][S37]
- **Open Legend transfer (R15.7):** Study how *Tasty HUD* (UI simplification) and LLM companion-chat mods directly target vanilla pain points, while keeping Open Legend strictly within validated engine-owned data families instead of raw UE `.pak` Blueprint overrides ([Boundaries](../../../../AGENTS.md#boundaries)) and avoiding legacy save-migration scaffolding during active development ([Development save policy](../../../../AGENTS.md#development-save-policy)).

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *Soulmask* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Individualized NPC traits, quirks & autonomous self-care** (eating, bathing, dancing, resting, Keep-Stock crafting) | Reinforces giving Open Legend residents recognizable dispositions and self-directed rest/leisure through independent cognition (distinct from automated Keep-Stock loops or scripted daily routines) | Do not bury players in F1–F10 management spreadsheets, bench bloat, or non-conversational workers who still need third-party LLM mods to feel like real people | [Compelling characters](../../../../docs/projects/compelling-characters-feature-spec.md) · [Survival](../../../../docs/worlds/base/survival.md) · [Social gatherings (selected design DG18)](../../../../docs/worlds/base/social-gatherings.md) |
| **Companion AI balance edge** (bodyguards tanking entire bosses trivially vs. getting stuck in corners) | Test companion combat alongside players so willing helpers create cooperative tactics and vulnerability rather than letting players stand back passively while an AI tanks everything | Never let allied NPCs erase the player's own tactical risk or decision rhythm | [Combat and threat responses](../../../../docs/projects/combat-and-threat-responses-feature-spec.md) · [Cooperation](../../../../docs/features/goals-and-intentions/cooperation.md) · [Social (voluntary combat help)](../../../../docs/worlds/base/social.md#voluntary-combat-help) · [Lifecycle and protection](../../../../docs/worlds/base/lifecycle-and-protection.md#npc-combat-participation) |
| **Punishing Bonfire decay vs. voluntary upkeep** | Keep shelter rules free of punitive real-time upkeep/abandonment erasure timers (as Editable shelters already omits rent timers and automatic deterioration), while keeping offline physical vulnerability an explicit, separately chosen world policy rather than inferring building immunity from inactive human-body protection | Never tie permanent base erasure to relentless real-time fuel timers that punish players for taking a vacation | [Lifecycle and protection](../../../../docs/worlds/base/lifecycle-and-protection.md) · [Editable shelters](../../../../docs/worlds/base/editable-shelters.md) |
| **Starter-character attachment vs. systemic constraints** | Remember how fiercely players bond with *their own created character*—if Open Legend experiments with switching perspectives/heirs, never arbitrarily cripple the starter identity | Avoid forcing players to abandon a character they invested in just to bypass an artificial stat ceiling | [People from parts](../../../../docs/projects/people-from-parts-feature-spec.md) · [Generations and family life (proposed DG31)](../../../../docs/projects/generations-and-family-life-feature-spec.md) |
| **Generous Next Fest demo + goodwill expansion promo** (40-hour demo → 470k wishlists → 1M+ copies; free 1.0-month DLC → 44k CCU rebound) | Confirms that letting players experience the real core depth in a generous demo converts far better than secretive teasers | Do not ship a 1.0 expansion with an unfinished endgame that requires a 4-month emergency patch (*Beyond Gravity*) to repair DLC reviews | [Indie launch playbook](../../indie-launch-commercials/execution-playbook.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (CampFire Studio / Qooland Games, UE 4.27, Steam `2646460`, May 31, 2024 EA → June 2025 *Golden Legend* → Apr 10, 2026 1.0 + *Shifting Sands* → Aug 2026 UI 2.0 & *Beyond Gravity*) |
| **R02** | §2 (Mask possession & 50-cap vs. 120–130 recruit inversion, Deterrence, Stone Table cloning, Deep Copy, Keep-Stock/chest filters/ziplines, biological needs/baths/dances, Bonfire decay, 9 weapon tracks, 18 masks, Pyramids/Holy Ruins, 3 official 1.0 modes, mounts/airships, absences) |
| **R03** | §3 (6 tech eras Leather→Red Crystal, faction passive traits, storage/bench bloat) |
| **R04** | §4 (Awareness vs. host caps, Coins & Wandering Merchants, 70-player PvP raid windows/wipes, clean B2P + goodwill DLC economics) |
| **R05** | §5 (7 labeled constructed cross-system situations including Claw warrior deterrence/cloning, Iron Age compound automation, AI boss-tanking counterexample, Airship endgame, *Tribe Mode* raids, PvP windows, and onboarding UI wall) |
| **R06** | §6 (embodied worker needs vs. non-conversational ceiling + Nexus LLM chat mods, 70-player server clusters) |
| **R07** | §7 (UE 4.27 Mesoamerican/Sanxingdui/Egyptian sci-fi art, audio/localization history, UI clutter → June/Aug 2026 UI 2.0) |
| **R08** | §8 (precursor consciousness-transfer lore, verified 5 base groups Flint/Claw/Fang/Outcasts/Plunderers, desert clans, Egyptian masks) |
| **R09** | §9 (CampFire Studio / Qooland Games, Producer ZIMA, April 2026 rocky 1.0 apology & 90-day recovery plan) |
| **R10** | §10 (40-hour Next Fest demo #13, Lurkit Western creator seeding, free anniversary & 1.0-month expansion goodwill) |
| **R11** | §11 (October 13 commercial table: 100k→1M+ official milestones, 46.8k/44k CCU peaks, VG Insights $21.2M & bounded $15M–$23M+ model, studio sustainability) |
| **R12** | §12 (9 named written reviews/impressions — FullCleared, Chalgyr's, TryAGame!, Gaming Professors, MassivelyOP, PCGamesN, PC Gamer, Gaming Outsider, NGOHQ — plus base 75%→83% vs. DLC 66% Steam trajectory) |
| **R13** | §14 (Open Legend transfer table mapped to existing owners) |
| **R14** | §15 (coverage map, reading routes, annotated source registry `[S01]`–`[S45]` & retrieval boundary) |
| **R15** | §13 (affirmative PC modding gate, official UE 4.27 ModKit + ~1,700–1,770+ Steam Workshop items + Nexus LLM/mesh mods, top mods, novice/expert workflows, batch-edit/sync limits) |

### Reading routes

- **Fast route (5 minutes):** §1, §2 (Mask possession inversion), §5 (situations 1, 3, and 7), §11 (40-hour demo → 1M copies), and §14 (Open Legend lessons).
- **Tribe AI & automation route:** §2, §6, §12 (*FullCleared* & *Chalgyr's* reviews), and §13.

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary:* Retrieved via grounded web search summaries and indexed excerpts on December 25, 2026; exact redirect-resolved canonical URLs and full unexcerpted page bodies were not directly fetched outside the search sandbox, and no firsthand gameplay was performed.

- **[S01]** SteamDB, Steam Store, GamesPress, Fextralife (`steamdb.info`, `steampowered.com`, `gamespress.com`, `fextralife.com`): App `2646460`, CampFire Studio / Qooland Games, May 31, 2024 EA, Apr 10, 2026 1.0.
- **[S02]** DoomHosting, Gematsu, Fextralife, Steam News: *Shifting Sands*, Egyptian god masks, airships, Summer 2026 90-Day Overhaul (HUD, blueprints, UI 2.0), *Beyond Gravity*, Winter 2026–2027 roadmap.
- **[S03]** *Soulmask* Wiki, Steam Guides, TPoseGaming: Deterrence (<20% HP, 500 Recognition), Control Node (3→18), Possession, 50 vs. 120–130 caps, Mysterious Stone Table *Remodel*.
- **[S04]** *Dot Esports*, Steam Guides, *Jeu.video*, Reddit: Work Priority List (`I`), Keep Stock, Chest Filters (`L`), Bonfire Awareness 5 & decay, NPC mood/Work Breaks.
- **[S05]** *XGamingServer*, *Soulmask Database*, *Playtopia*, Wiki: 9 weapon families (~88 abilities), Ancient Pyramids, Worship Containers, Temple Guardians.
- **[S06]** *Soulmask* Wiki, Steam News/Guides: Precursor lore, Flint/Claw/Fang/Outcast/Plunderer traits.
- **[S07]** Steam News, SteamDB, VG Insights via Sensor Tower (`sensortower.com`): 500k & 1M+ official sales milestones, 46,833 CCU peak (June 9, 2024), VG Insights ~999k units / ~$21.2M gross.
- **[S08]** Lurkit (`lurkit.gg`), Steam Community, G-Portal, Bleeding Cool: CampFire Studio veterans, Producer ZIMA, Qooland Games Singapore, Feb 2024 40-hour Next Fest demo.
- **[S09]** *NGOHQ*, *Soulmask 1.0 Review* (Apr 13, 2026, `ngohq.com`, independent written review).
- **[S10]** *SteamDB* (`steamdb.info`), *SteamCharts* (`steamcharts.com`), & *Raijin* (`raijin.gg`): ~23k+ total reviews (75.8%–77.1%), $7.8M–$21.2M range, Apr 2026 ~44k CCU spike, and 1.6k–2.6k daily peak baseline.
- **[S11]** Issy van der Velde, *PCGamesN*, *Soulmask Early Access impressions* (June 5, 2024, `pcgamesn.com`, independent written editorial).
- **[S12]** Eliot Lefebvre, *Massively Overpowered* (Apr 14, 2026, `massivelyop.com`): messy 1.0 rollout & CampFire Studio developer apologies.
- **[S13]** Joseph Allen, *TechRaptor* (May 31 & June 3, 2024, `techraptor.net`): 100k copies sold in under 48 hours.
- **[S14]** Steam Community (`steamcommunity.com`) & Reddit (`reddit.com`): *Shifting Sands* Mixed feedback, desert visual fatigue, and official PvP cheater/wipe issues.
- **[S15]** Steam Store (`steampowered.com`, App `2646460`), Epic Games Store (`epicgames.com`), & *IsThereAnyDeal*: $29.99 base price, PC-only (no PS5/Xbox), Steam Deck Playable, UE 4.27 engine.
- **[S16]** Nexus Mods (`nexusmods.com/soulmask`): ~53+ external PC mods including EBB meshes, *NMT Armor* (Khatsuya), and experimental LLM companion-chat utilities.
- **[S17]** Lincoln Carpenter, *PC Gamer*, *Soulmask Early Access impressions* (May 31, 2024, `pcgamer.com`, independent written editorial).
- **[S18]** *Fextralife* (`fextralife.com`) & *Soulmask* Wiki (`fandom.com`): starter 50–60 proficiency cap and mask powers.
- **[S19]** *Metacritic* (`metacritic.com` — *Gamersky* 78/100 provisional EA) & *OpenCritic* (`opencritic.com` — TBD aggregate status).
- **[S20]** Epic Games Store (`epicgames.com`) & Steam News (`steampowered.com`): *Shifting Sands* $19.99 standard price & April 10 – May 10, 2026 free-claim launch promotion.
- **[S21]** Steam News (`steampowered.com`), *Bleeding Cool*, *G-Portal* (`g-portal.com`), & *BisectHosting*: free *The Golden Legend* DLC (June 5, 2025) & free *Beyond Gravity* update (August 31, 2026, adding 3 endgame masks: *Shadow Hunter*, *Desert Overlord*, and *Enforcer*).
- **[S22]** *Soulmask* Wiki (`fandom.com`) & *Soulmask Database*: 10 base masks + 1 *Golden Mask* + 4 initial *Shifting Sands* god masks + 3 *Beyond Gravity* endgame masks (18 total), Desert Wolf & Savagehorn factions.
- **[S23]** *Soulmask* Wiki (`fandom.com`): 5 base human groups (Flint, Claw, Fang, Outcasts, Plunderers).
- **[S24]** *XGamingServer* & *Soulmask* Wiki (`fandom.com`): 9 weapon proficiency families (including Whip; zero firearms).
- **[S25]** Jason Siu, *FullCleared*, *"Soulmask Review: A Tribe Called Quit"* (May 5, 2026, unscored ~80h co-op review citing 1,500+ QoL upgrades, `fullcleared.com`).
- **[S26]** *Soulmask Database* & Wiki (`fandom.com`): 6 tech eras (Leather → Red Crystal), Pyramid Guardians, and Holy Ruins mechanical bosses.
- **[S27]** Hayden T., *Chalgyr's Game Room*, *Soulmask 1.0 + Shifting Sands Review* (Apr 14, 2026, **8.0/10**, `chalgyr.com`, independent written review).
- **[S28]** *Soulmask* Wiki (`fandom.com`) & *GameSkinny*: baths/toilets/dances/alcohol, Alpaca/Llama/Jaguar/Capybara/Elephant mounts.
- **[S29]** Petr Polák, *Gaming Professors*, *Soulmask Early Access Review* (Dec 8, 2024, **7.5/10**, indexed on `opencritic.com`, independent written review).
- **[S30]** *Saving Content*, *Lurkit* (`lurkit.gg`), & Steam News (`steampowered.com`): Feb 2024 Next Fest #13 demo, 400k–470k+ wishlists, 200k/400k/500k sales milestones.
- **[S31]** Steam Community (`steamcommunity.com`) & corporate profiles: CampFire Studio & Qooland Games Singapore publishing partnership.
- **[S32]** *Lurkit* case study (`lurkit.gg`): Western creator-seeding launch campaign across NA, UK, Germany, and France.
- **[S33]** *Gematsu* (`gematsu.com`) & Steam News (`steampowered.com`): *The Golden Mask*, *Sunken Altar*, Building Planning Mode, Automated Logistics ziplines, and Server Clusters.
- **[S34]** Steam News & Community (`steamcommunity.com`, `reddit.com`): June/Aug 2026 HUD & UI 2.0 overhauls, *Perfect Remodel*, sparse voice acting, early localization fixes.
- **[S35]** Steam News (`steampowered.com`, Dec 23, 2024): Official UE 4.27 Soulmask ModKit launch.
- **[S36]** *LogicServers* & *RunOnFlux* hosting docs: 70-player dedicated servers (`-MaxPlayers=70`), scheduled PvP raid windows, official wipe policies.
- **[S37]** Steam Workshop (`steamcommunity.com/app/2646460/workshop/`): ~1,700–1,770+ Workshop items, *Soulmask Extreme* (SiberCat), *Tasty HUD*/*Tasty Framework* (Noms), *Lucifer's*, *Collection Packs* (squash20), "Create UGC" `.pak` uploader, and batch-edit limits.
- **[S38]** *Deltia's Gaming* & *Fextralife*: 1.0 three official game modes (*Survival, Tribe, Warrior*).
- **[S39]** Steam Community (`steamcommunity.com`) & Reddit (`reddit.com`): recurring negative player themes (UI tabs, Awareness grind, Bonfire decay, starter cap).
- **[S40]** Steam Store (`steampowered.com`, App `2646460`): ~75% Mostly Positive overall / ~83% Very Positive recent (late 2026).
- **[S41]** *Soulmask* Wiki (`fandom.com`): 64 km² 6-biome map and endgame Deep Copy skill-transfer system.
- **[S42]** *Soulmask* Wiki (`fandom.com`): Copper/Gold Coins & Wandering Merchants economy.
- **[S43]** Steam Store *Shifting Sands* DLC page (`steampowered.com`): Mixed (~66%) player rating.
- **[S44]** Guillaume Dreher, *TryAGame!*, *Soulmask 1.0 Review* (Apr 10, 2026, **7.5/10**, indexed on `opencritic.com`, independent written review).
- **[S45]** Jacob, *The Gaming Outsider*, *Soulmask Early Access Review* (Aug 25, 2024, `thegamingoutsider.com`, independent written review).
