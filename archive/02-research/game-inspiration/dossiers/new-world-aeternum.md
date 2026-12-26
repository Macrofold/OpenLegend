# New World: Aeternum — Game Research Dossier (G205)

[Library](../README.md) · [Roster](../research-roster.md) · [Requirements](../research-requirements.md) · [Run ledger](../research-progress-openlegend-adjacent-2026-12-25.md)

---

## 1. Identity, versions, and scope (R01)

- **Title:** *New World* (2021–2024 PC MMORPG), rebranded and relaunched as ***New World: Aeternum*** (October 2024 cross-platform Action RPG/MMO overhaul) — Steam App ID `1063730` `[S01][S05]`
- **Developer & Publisher:** **Amazon Games Orange County** (Irvine, California) / **Amazon Games** `[S03]`
- **Key Leadership:** Early studio head **Patrick Gilmore**; longtime Game Director **Scot Lane** (stepped down May 2025), succeeded by Game Director **Katy Kaszynski** through Season 10 and the sunset phase `[S03]`
- **Engine:** Proprietary **Azoth Engine** (heavily modified derivative of Amazon Lumberyard / CryEngine, named after the game's central magical substance) `[S02][S03]`
- **Lifecycle, Relaunch, and Official Shutdown Timeline (2016–2027):**
  - **2016–2019:** Announced and alpha-tested as a harsh open-world **full-loot PvP survival sandbox** akin to *Rust* `[S08]`.
  - **2020 Pivot:** Following severe alpha griefing feedback, Amazon pivoted into a **PvE-forward, opt-in-PvP MMORPG** with structured factions, expeditions, and territory wars `[S08]`.
  - **September 28, 2021:** Official PC (Steam) launch ($39.99 B2P, no subscription); surged to **913,634 all-time Steam peak CCU** on October 3, 2021 `[S03][S05]`.
  - **Late 2022 (*Brimstone Sands*):** Free Egyptian-Roman desert zone expansion `[S08]`.
  - **Late 2023 (*Rise of the Angry Earth*):** First paid expansion (mounts, Elysian Wilds rework of First Light, flail weapon, Artifacts) `[S08]`.
  - **October 2024 (*New World: Aeternum*):** Cross-platform console/PC relaunch (**PC, PS5, Xbox Series X|S**; ~$59.99 full package), revamping onboarding, dialogue/storytelling, solo-friendly endgame, target-lock action combat, Fresh Start/Seasonal Worlds, and PvP zones `[S01][S05][S14][S17]`.
  - **October 28, 2025 (Sunset Announcement):** Amid ~14,000 Amazon corporate layoffs and a strategic retreat from first-party AAA MMO development, Amazon declared **Season 10 / *Nighthaven*** the final content drop (making *Nighthaven* and *Rise of the Angry Earth* free on PC) and placed the game into **maintenance mode** `[S01][S05]`.
  - **January 15, 2026:** Permanently **delisted from sale** across Steam, PlayStation 5, and Xbox Series X|S `[S05]`.
  - **July 20, 2026:** In-game microtransactions (*Marks of Fortune*) permanently disabled `[S05]`.
  - **January 31, 2027:** Scheduled **permanent server shutdown** across all platforms, rendering the game completely unplayable (37 days away as of this December 25, 2026 research date) `[S05]`.
- **Scope Boundary:** Examines *New World*'s complete ten-year arc from survival alpha through 2021 record-breaking launch, 2024 *Aeternum* console relaunch, and 2025–2027 corporate sunset—distinguishing design strengths (tactile gathering/audio, action combat, town governance) from structural and corporate failure modes.

---

## 2. Core mechanics and design absences (R02)

*New World: Aeternum* sits at the uneasy seam between a **tactile open-world gathering/crafting survival game**, a **classless action-combat RPG**, and a **guild-governed territory-control MMO** `[S02][S04][S08]`.

### Core Systems
1. **Tactile Gathering, Refining & Crafting Loop:**
   - Widely acclaimed as the game's best-feeling pillar: five gathering skills (**Mining, Logging, Harvesting, Skinning, Fishing**), refining pipelines, and crafting skills (**Weaponsmithing, Armoring, Engineering, Jewelcrafting, Arcana, Cooking, Furnishing**) `[S02][S04][S11]`.
   - Crafting stations (**Tier 1 to Tier 5**) belong physically to **Settlements**; local crafting quality depends on whether the governing Company and residents upgraded those town stations via **Town Projects** `[S02]`.
   - **Azoth** (magical blue energy) infuses crafted gear to boost perk/attribute rolls alongside fast travel and respecs `[S02]`.
2. **Classless Two-Weapon Action Combat:**
   - No fixed character classes; equipping any two weapons (sword & shield, bow, musket, rapier, war hammer, life staff, fire staff, flail, etc.) defines active abilities across independent mastery trees `[S02][S08]`.
   - Real-time hitbox-based dodging, blocking, stamina management, and (with *Aeternum* 2024) optional **target-lock** for controller/console ergonomics `[S01][S02]`.
3. **Territory Control, Factions & 50v50 Instanced Wars:**
   - Players pledge to one of three factions: **The Marauders** (militarist), **The Syndicate** (secretive scholars), or **The Covenant** (religious zealots) `[S02]`.
   - Guilds (**Companies**) can capture and govern island territories, setting local taxes on **Trading Posts, Housing, and Crafting** during the 2021–Oct 2022 launch era (before *Brimstone Sands* standardized taxes to fixed rates) while funding **Town Projects** and defending against PvE **Corrupted Invasions** `[S02][S08]`.
   - Rival factions run PvP influence missions to push a zone into **Conflict** and **Declare War**, triggering a scheduled, instanced **50v50 siege battle** with battering rams, ballistas, cannons, oil vats, and fort capture points `[S02]`.
4. **Settlement Housing & Trophy Buffs:**
   - Players unlock up to three instanced houses inside settlements via **Territory Standing**, paying weekly upkeep taxes to the governing Company `[S02]`.
   - Houses provide practical **fast-travel recall points**, storage chests, cosmetic decorating, and global passive **Trophies** (boosting combat damage vs. enemy types or crafting gear score) `[S02]`.
5. **PvE Expeditions, Solo Trials & Mounts:**
   - Added heavily post-2020 pivot to backfill the survival-to-MMO transition: instanced dungeons (Expeditions), PvE Invasions, *Rise of the Angry Earth* mounts (2023), and *Aeternum*'s solo-friendly revamped main story and endgame trials (2024) `[S01][S08]`.

### Explicit Design Absences
- **No freeform player base building (removed in the 2020 pivot):** Territory construction is strictly abstract upgrading of pre-authored NPC settlements via Town Projects and furnishing pre-built house shells `[S02][S08]`.
- **No autonomous NPC life simulation or living town societies:** Settlement NPCs stand as static quest-givers, faction officers, and town boards; world politics belongs exclusively to player Companies `[S02][S04]`.
- **No official modding, UI add-ons, or offline/self-hosted server release:** Locked down completely to Amazon servers—meaning the **January 31, 2027 shutdown** permanently erases the entire game world unless Amazon ever reverses course `[S02][S05]`.

---

## 3. Items, entities, and systemic composition (R03)

| System Layer | Representative Entities & Items | Systemic Coupling |
| --- | --- | --- |
| **Gathering & Crafting** | Raw ores/timber/fibers/hides, Tier 1–5 Settlement Crafting Stations, **Azoth**, Furnishing Trophies, Crafting Gear Sets `[S02]` | High-tier crafting requires not only personal skill levels but also high-tier settlement stations, house Trophies, Azoth infusion, and local town buffs—interlocking individual artisans with Company governance. |
| **Territory Governance** | Settlements, Forts, **Town Projects**, Governor Tax Sliders (Trading Post / Housing / Crafting — launch era through Oct 2022; locked to standardized fixed rates in *Brimstone Sands*), 50v50 Siege Weapons `[S02]` | Launch-era ruling Companies balanced taxing traders/homeowners heavily for war treasuries against lowering taxes to attract server commerce, before Amazon locked taxes to fixed standardized rates in Oct 2022 and kept station-tier upgrades as the primary commercial magnet. |
| **Combat & Progression** | Paired Weapon Mastery Trees, Attributes, Flails/Artifacts (*Rise of the Angry Earth*), Mounts, Territory Standing `[S02][S08]` | Fluid weapon-swapping avoids alt-character lock-in, though launch-era endgame suffered from repetitive gear-score grinding and low enemy variety `[S04][S06]`. |
| **Economy & Marketplaces** | **Coin**, Settlement **Trading Posts** (launched territory-scoped; globally linked per server in November 2021), **Marks of Fortune** (cosmetic store, disabled July 20, 2026) `[S02][S05]` | Territory-scoped markets originally anchored trade geographically (creating spatial arbitrage and town-hub prestige), before Amazon globally linked all Settlement Trading Posts per server in November 2021 to reduce dead-town friction `[S02]`. |

---

## 4. Fictional economy, progression, time, and loss (R04)

- **Localized Settlement Economy & Tax Politics:** *New World* launched with **territory-dependent Trading Posts** rather than one global auction house (before globally linking all Settlement Trading Posts per server in **November 2021**, less than two months after launch), while continuing to channel listing fees, crafting fees, and weekly house taxes into the governing Company's treasury `[S02]`. In practice, this concentrated massive wealth inside one or two central hub towns (notably Everfall and Windsward), enabling elite war Companies to snowball wealth and buy top gear across the server while peripheral settlements languished `[S02]`.
- **Economy Vulnerability & Launch Friction:** *New World*'s early months became notorious for **client-authoritative/server-sync gold and item duplication bugs** and Trading Post lockdowns—proving how brittle a player-driven MMO economy becomes when rapid pivot timelines outpace simulation hardening `[S04]`.
- **No-Loss Survival Remnant:** After pivoting away from 2018–2019 full-loot PvP, death imposes minor gear durability/repair costs and camp respawn delays rather than item loss `[S08]`. Without full-loot gear destruction (compare *Albion Online*, G201), crafted gear depended heavily on perk-roll RNG and tier inflation to retain market demand `[S02][S08]`.
- **Fresh Start & Seasonal Worlds Reset Loops (2022–2025):** To counter entrenched server economies and snowballing war Companies, Amazon repeatedly launched **Fresh Start Worlds** (starting Nov 2022 and expanded during the Oct 2024 *Aeternum* launch) and experimental **Seasonal Worlds** (2025, featuring accelerated progression and temporary special rulesets such as always-flagged PvP before merging characters back into standard servers)—generating short-lived launch surges that could not solve long-term endgame retention `[S01][S08]`.
- **Business-Model Boundary:** Distinct from the in-game Coin and settlement-tax economy, *New World* operated as a subscription-free buy-to-play release (**$39.99 USD** original PC base; **$59.99 USD** *Aeternum* PC/console edition bundling the **$29.99** *Rise of the Angry Earth* expansion), supplemented by optional Season Passes and a cosmetic-only *Marks of Fortune* store (disabled **July 20, 2026**; zero official real-money Coin or combat-power sales) `[S01][S05][S08]`.
- **The Terminal Persistence Failure (Time & Loss at Corporate Scale):** The ultimate loss mechanic turned out not to be in-game death, but **live-service obsolescence**. Every hour invested in leveling trade skills, decorating houses, and buying *Marks of Fortune* cosmetics expires permanently on **January 31, 2027** with zero offline or private-server preservation path `[S01][S05]`.

---

## 5. Worked cross-system gameplay situations (R05)

*All six situations below are constructed from verified systems documentation, reviews, and documented lifecycle history; they are not firsthand play logs.*

### Situation 1: The Pure Tactile Gathering Detour ("The Humble Wanderer")
- **Intention:** Walk ten minutes from Windsward to turn in a main story quest.
- **Conditions:** Player hears distant iron pickaxe echoes across a wooded ridge and spots glowing hemp and iron veins along a colonial road `[S15][S16]`.
- **Actions:** Player detours off-road, chopping young trees (which physically topple with crisp timber acoustics), mining iron boulders, and skinning a charging boar using action-combat dodge rolls `[S02][S15]`.
- **Interaction:** Gathering XP feeds both specific trade skills and overall character XP, while raw materials directly satisfy Windsward **Town Project** boards that upgrade the town's forge `[S02]`.
- **Result:** Player spends an hour delightfully harvesting before ever reaching the quest NPC—the exact "humble wanderer" feel praised by *Eurogamer* and *The Guardian* `[S15][S16]`.
- **Next decision:** Haul the heavy load back to Windsward's Tier 4 smelter or list raw ore on the Settlement Trading Post (server-linked since Nov 2021) `[S02]`.

### Situation 2: Company Governor Tax-vs.-Upgrade Balancing Act (Launch Era, 2021–Oct 2022)
- **Intention:** Keep a newly conquered settlement profitable while preparing defenses against a rival Syndicate faction push `[S02]`.
- **Conditions:** Territory requires funding for Tier 5 crafting stations, fort upgrades, and repairing structures damaged during a recent PvE Corrupted Invasion `[S02][S08]`.
- **Actions:** Under the pre-*Brimstone Sands* variable tax-slider system (later standardized to fixed rates in Oct 2022), the Governor lowers crafting taxes slightly to attract artisans from neighboring zones while funding specific **Town Projects** (`Arcane Repository Tier 5`, `Defense Fortifications`) `[S02]`.
- **Interaction:** High-volume crafters migrate to the town to use its Tier 5 benches, raising Trading Post volume and funding the Company treasury—provided the Company wins upcoming 50v50 War defenses `[S02]`.
- **Result:** Settlement thrives as a bustling regional hub where PvE crafters and PvP mercenaries indirectly subsidize each other `[S02]`.
- **Next decision:** Hand-pick a 50-player war roster (blending Company veterans and elite server mercenaries) before Conflict triggers War `[S02]`.

### Situation 3: Housing Trophy Optimization for Endgame Crafting
- **Intention:** Craft high-gear-score weapons with deterministic stat perks `[S02]`.
- **Conditions:** Player reaches high Territory Standing across three zones, buys three settlement houses, and crafts Major Armoring/Weaponsmithing **Trophies** `[S02]`.
- **Actions:** Player pays weekly house upkeep taxes in Coin, places matching Trophies across all three houses, equips crafting gear, and infuses **Azoth** at a Tier 5 Town Forge `[S02]`.
- **Interaction:** Global passive house Trophies stack with station tier and Azoth rolls to raise minimum crafted gear-score floors, turning domestic housing into a concrete economic amplifier `[S02]`.
- **Result:** Player produces competitive high-tier weapons for the Trading Post and Company war fighters `[S02]`.
- **Next decision:** Keep paying weekly settlement taxes to maintain Trophy buffs and house fast-travel recalls `[S02]`.

### Situation 4: The 2024 *Aeternum* Console Solo Reinvention
- **Intention:** Experience Aeternum as a solo PS5/Xbox Action RPG player without joining hardcore MMO raid guilds `[S01][S05]`.
- **Conditions:** October 2024 *New World: Aeternum* relaunch bundles *Rise of the Angry Earth* mounts alongside revamped narrative pacing, target-lock controller combat, and solo endgame trials `[S01][S08][S14][S17]`.
- **Actions:** Player progresses smoothly through revamped early zones using target-lock melee/bow swaps and cinematic dialogue beats `[S01]`.
- **Interaction:** The action combat, gorgeous lighting, and gathering flow immediately click on a couch controller—temporarily reviving player counts and mixed-to-positive impressions (*Kotaku*, *Shacknews*) `[S01][S14][S17]`.
- **Result:** A dramatically better first-30-hour experience than 2021's launch grind `[S01][S04]`.
- **Next decision:** Hit max level—only to discover thin long-term endgame variety and, twelve months later, a corporate shutdown notice `[S01][S05]`.

### Situation 5 (Failure / Counterexample): The Identity-Crisis Leveling Wall (2021 Launch)
- **Intention:** Play *New World* as a traditional story-driven PvE MMORPG from Level 1 to Level 60 at September 2021 launch `[S06][S11]`.
- **Conditions:** Having pivoted from a PvP survival sandbox only ~18 months before launch, Amazon stretched thin quest templates and limited enemy types across 60 levels `[S06][S08][S11]`.
- **Actions:** Player accepts repeated settlement quests to run 800 meters, open five chests, kill ten identical Corrupted zealots, Lost undead, or Ancient skeletons, and walk back `[S06][S11]`.
- **Interaction:** Without meaningful NPC reactivity, branching quests, or enemy diversity, the "game of diminishing returns" (*PC Gamer*) sets in brutally past Level 30 `[S11]`.
- **Result:** Despite **913,634 peak concurrent players** on October 3, 2021, hundreds of thousands quit within weeks—locking in a long-term mixed reputation (`6/10` IGN/GameSpot/PCGamesN, `60/100` PC Gamer) `[S03][S06][S11][S12][S13]`.
- **Next decision:** Demonstrates that late-stage genre pivots leave structural scar tissue that years of patches struggle to erase.

### Situation 6 (Limitation / Counterexample): Corporate Sunset & Live-Service Mortality (Oct 2025 – Jan 2027)
- **Intention:** A loyal player buys cosmetics and invests heavily into Season 10 / *Nighthaven* (October 2025) expecting years of cross-platform updates `[S01][S05]`.
- **Conditions:** Weeks after Season 10 drops, parent company Amazon initiates ~14,000 corporate layoffs on **October 28, 2025** and retreats from first-party AAA MMO operations `[S01]`.
- **Actions:** Amazon freezes development, delists the game on **January 15, 2026**, shuts down microtransactions on **July 20, 2026**, and schedules total server termination for **January 31, 2027** `[S05]`.
- **Interaction:** Because the game has zero offline mode, zero self-hosted server binary, and zero modding support, player backlash explodes into Steam review-bombing while communities scatter `[S01][S02][S05]`.
- **Result:** An estimated 7.5M–9.5M+ unit, $160M–$270M+ unadjusted gross game ceases to exist five years after launch `[S05]`.
- **Next decision:** Serves as a stark warning against building a game whose continued existence depends entirely on permanent big-tech AAA live-ops subsidies.

---

## 6. People, AI, social dynamics, and multiplayer topology (R06)

- **Server Topology:** Sharded persistent worlds (originally capped around ~2,000 concurrent players per server, causing notorious 2021 launch queues and later requiring repeated automated server merges as populations shrank) `[S01][S04]`. Cross-platform worlds launched with *Aeternum* in October 2024 `[S01]`.
- **Social Dynamics:** High-craft early camaraderie around Town Projects, impromptu open-world grouping, and musical/gathering hangouts—paired with sharp endgame elitism in **50v50 War rosters**, where dominant Companies fielded the same veteran mercenaries across multiple territories, locking ordinary players out of flagship territorial PvP `[S02]`.
- **NPCs & AI:** Purely traditional static MMO NPCs and basic aggro-leashed combat mobs (criticized at launch for frequent enemy resets and limited variety) `[S04][S08][S14]`. No independent NPC lives, gossip, or world-state memory.

---

## 7. Art direction, audio, UI, and game feel (R07)

- **Visual Direction:** Grounded 17th-century colonial Age-of-Exploration fantasy blended with overgrown eldritch ruins, powered by the **Azoth Engine** `[S02][S03]`. Even its harshest 6/10 reviewers praised Aeternum's sweeping lighting, atmospheric forests, desert monoliths (*Brimstone Sands*), and environmental craftsmanship `[S01][S06][S08]`.
- **Music & Audio Excellence:** Orchestral score composed by **Ramin Djawadi** (*Game of Thrones*, *Westworld*) and **Brandon Campbell**, blending sweeping colonial strings and haunting frontier motifs `[S10]`. Equally acclaimed is the diegetic gathering and environmental sound mix—reverberating pickaxe strikes echoing off canyon walls, cracking timber, and crisp musket reports made simple harvesting feel deeply physical `[S15][S16]`.
- **UI & Feel:** Action combat felt punchy and immediate compared to tab-target MMOs, and *Aeternum* (2024) delivered strong controller/console ergonomics `[S01][S14][S17]`. Early PC UI suffered from clunky inventory/Trading Post filtering, FPS dips in crowded settlements, and repetitive mob-reset jank `[S14]`.

---

## 8. Lore, worldbuilding, and narrative structure (R08)

*(Contains spoilers for Aeternum's main storyline, Isabella, Commander Thorpe, Soulwardens, Brimstone Sands, and Rise of the Angry Earth.)*

- **Premise & Azoth Cosmology:** Shipwrecked 17th-century explorers wash ashore on **Aeternum**, a supernatural island at the edge of the world saturated with **Azoth**—a mystical substance bestowing immortality and power while trapping souls on the island and corrupting those who succumb to malice or ambition `[S03][S09]`.
- **Distinct Central Antagonists & Allies (Separating Isabella and Thorpe):**
  - **Isabella (Captain Isabella / *The Tempest*):** A mononymous, ambitious Spanish explorer who succumbed to Aeternum's dark crimson Corruption and seized leadership of the Corrupted legions, serving as the primary campaign antagonist through *The Tempest's Heart* expedition `[S09]`.
  - **Commander Aldous Thorpe:** A separate character—a brutal corrupted expedition commander (originally leading the doomed voyage that stranded the protagonist on Aeternum's beach) who serves as Isabella's lieutenant and the player's personal opening nemesis across *The Depths* and corrupted fortresses `[S09]`.
  - **The Soulwardens:** An ancient order founded to guard Aeternum's magical balance and mentor the protagonist in crafting the **Azoth Staff** to seal Corruption breaches `[S09]`.
- **Four Primary Enemy Factions:**
  1. **The Corrupted:** Humans and beasts twisted by crimson malice under Isabella and Thorpe who periodically assault settlements in PvE Invasions `[S08][S09]`.
  2. **The Lost:** Undead, ghostly, or skeletal remnants of dead sailors and explorers whose minds eroded after centuries unable to leave Aeternum `[S08]`.
  3. **The Ancients:** A vanished precursor civilization that mastered Azoth, leaving behind monolithic ruins, obelisks, and Egyptian-Roman legacy lore expanded in *Brimstone Sands* (2022) `[S08]`.
  4. **The Angry Earth:** Weaponized nature—plant monsters, towering tree-ents, and feral beasts led by Artemis in *Rise of the Angry Earth* (2023), transforming First Light into the overgrown Elysian Wilds `[S08]`.
- **Narrative Execution:** Despite an intriguing colonial-supernatural premise, launch storytelling leaned heavily on scattered lore pages and repetitive fetch quests; the October 2024 *Aeternum* revamp substantially upgraded voiced cinematics and onboarding pacing, though critics still noted thin long-term narrative staying power `[S01][S06][S07]`.

---

## 9. Production history, team, technology, and pivots (R09)

- **High-Budget Tech-Giant Ambition:** Developed by **Amazon Games Orange County** under early studio head Patrick Gilmore, longtime Game Director Scot Lane, and (from May 2025 onward) Game Director **Katy Kaszynski** as Amazon's flagship AAA gaming push following earlier cancellations like *Crucible* `[S03]`. Built on Amazon's proprietary **Lumberyard → Azoth Engine** (derived from CryEngine), carrying substantial custom-engine maintenance overhead `[S02][S03]`.
- **Two Identity-Shaping Pivots:**
  1. **2020 Survival-PvP → Theme-Park/Sandbox Hybrid MMO:** Reversed full-loot open-world PvP after alpha griefing, rushing PvE quests and dungeons into a world originally sculpted for survival warfare `[S08]`.
  2. **2024 MMO → Cross-Platform Action RPG (*New World: Aeternum*):** Rebranded for PS5/Xbox Series X|S with solo trials and revamped story to recapture box sales after PC concurrency slumped `[S01][S17]`.
- **Corporate Retreat (October 28, 2025 – January 31, 2027):** Neither pivot could justify ongoing AAA custom-engine live-ops overhead under Amazon's October 28, 2025 layoffs (~14,000 corporate roles) and strategic exit from first-party MMO development, ending with delisting (Jan 15, 2026) and permanent server shutdown (Jan 31, 2027) `[S01][S05]`.

---

## 10. Marketing, distribution, and virality (R10)

- **Twitch & Amazon Ecosystem Launch Cannon (2021):** Leveraged Amazon's ownership of **Twitch** (Twitch Drops, creator campaigns, Prime Gaming bundles), aggressive $39.99 no-subscription pricing, and pandemic-era MMO hunger to ignite a historic **913,634 Steam concurrent launch peak** `[S03][S05]`.
- **Rebrand & Console Push (2024):** Repackaged base game + *Rise of the Angry Earth* + crossplay into *New World: Aeternum* for PS5/Xbox Series X|S, generating a genuine early-to-mid-2025 resurgence before corporate layoffs cut its runway short `[S01]`.
- **Reputational Boomerang (October 2025):** Announcing sunset on October 28, 2025 mere weeks after Season 10 (*Nighthaven*) launched sparked immediate Steam review-bombing and industry-wide commentary on live-service impermanence `[S01][S17]`.

---

## 11. Commercial outcomes and economic analysis (R11 — Oct 13 Amendment)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *New World* (2021 PC B2P, $39.99) + *Rise of the Angry Earth* paid expansion (2023) + *New World: Aeternum* (Oct 2024 PC/PS5/Xbox Series X\|S, ~$59.99) + *Marks of Fortune* cosmetic store (disabled July 20, 2026); Steam App ID `1063730`. Permanently delisted January 15, 2026; servers closing January 31, 2027. `[S01][S05][S08]` |
| **Measurement period** | September 28, 2021 PC launch through January 15, 2026 delisting and December 25, 2026 pre-shutdown status. `[S03][S05]` |
| **Metric and currency** | Observed Steam all-time peak CCU; third-party unit and unadjusted gross-revenue estimates (USD); public Amazon corporate sunset & delisting disclosures. Official unit totals, console sales, microtransaction revenue, and studio budget remain private. `[S03][S05]` |
| **Reported results** | **913,634 all-time Steam peak CCU** (Oct 3, 2021 — one of the highest PC launch peaks in Steam history) `[S03][S05]`; placed into maintenance mode on **October 28, 2025** amid ~14,000 Amazon corporate layoffs; **delisted January 15, 2026**; microtransactions disabled **July 20, 2026**; permanent global server shutdown set for **January 31, 2027** `[S01][S05]`. |
| **Estimated revenue** | **Lifetime unadjusted gross revenue (Low / Base / High):** **$160M / $215M / $270M+ USD** across **7.5M / 8.6M / 9.5M+** estimated units sold (anchored on VG Insights & Gamalytic ~8.5M–8.8M PC/lifetime estimates plus incremental 2024 console box sales and *Marks of Fortune* / expansion purchases) `[S05]`. **Console-only & MTX split:** **Not separately estimable.** |
| **Method and assumptions** | Low/Base/High gross bounds apply illustrative blended box + DLC/cosmetic realizations of **~$21.3 (low: 7.5M × $21.3 ≈ $160M)**, **~$25.0 (base: 8.6M × $25.0 ≈ $215M)**, and **~$28.4 (high: 9.5M × $28.4 ≈ $270M)** accounting for $39.99 launch pricing, regional tiers, deep 50%–60% Steam discounts, $59.99 *Aeternum* sales, and *Rise of the Angry Earth* / cosmetic attach. **Critical qualification:** Unadjusted gross estimates **do not deduct Valve/Sony/Microsoft ~30% platform cuts, VAT, or refunds**, and third-party Steam trackers (VG Insights, Gamalytic) rely on **correlated review-count models** rather than audited Amazon filings `[S05]`. |
| **Confidence and uncertainty** | **High confidence** in blockbuster 2021 PC opening (~913k peak) and commercial unsustainability vs. Amazon's corporate hurdle rate (verified by delisting/shutdown); **moderate-to-low precision** on exact lifetime net proceeds and **zero disclosure** on custom Azoth Engine + Irvine studio total cost. |
| **Costs and sustainability** | Proprietary **Lumberyard → Azoth Engine** engineering + AAA Irvine studio headcount + five years of live-ops, expansions, Twitch marketing, and console re-engineering likely ran in the **multi-hundred-million-dollar AAA range** (undisclosed) `[S02][S03]`. Amazon officially concluded ongoing live operations were unsustainable amid its October 28, 2025 restructuring `[S01][S05]`. |
| **Judgment** | **Massive opening box-office spike, but an unsustainable AAA live-service business for parent Amazon—and a total preservation failure for players.** Proves that even $160M–$270M+ in gross B2P sales cannot justify permanent big-tech proprietary-engine live-ops once player retention collapses without recurring subscription revenue `[S01][S05]`. |

### Economic explanation

*New World* proves the **biggest trap in modern multiplayer game economics**: a massive **$160M–$270M+ buy-to-play launch box office** can still end in **total cancellation** if retention collapses and recurring monetization cannot carry a giant proprietary-engine AAA studio `[S01][S03][S05]`. Without a mandatory subscription—and with cosmetic *Marks of Fortune* sales shrinking whenever active population sagged—Amazon had to keep funding huge engine/content teams to chase new box-sale spikes (*Rise of the Angry Earth* 2023, *Aeternum* 2024) `[S01][S05][S08]`. Contrast *New World*'s 5-year lifecycle with *Albion Online* (G201) or *Foxhole* (G206): lean teams with systemic player-driven longevity outlast mega-budget tech-giant live services when corporate priorities shift.

---

## 12. Reception, player testimony, and enjoyment vs. abandonment (R12)

### Named Written Editorial Reviews & Features
*Aggregate consensus: **Metacritic / OpenCritic ~68–72/100 ("Mixed or Average")** across 2021 launch and 2024 Aeternum repackaging `[S07]`.*

1. **IGN — Gabriel Moss (October 2021 — 6/10, *"Okay"*):** Praised gorgeous world visuals, satisfying gathering/crafting, and late-game faction PvP, but faulted hyper-repetitive quests, a brain-numbing grind, and thin story/content variety `[S06]`.
2. **PC Gamer — Fraser Brown (October 2021 — 60/100):** Famously called it *"an MMO in desperate need of an identity"* and a *"game of diminishing returns"*—algorithmically hooking players on gathering while collapsing under dreary quests and recycled enemies `[S11]`.
3. **GameSpot — Cameron Koch (September 28, 2021 [updated Oct/Nov 2021] — 6/10, *"New World Review: (Faction) War Never Changes"*):** Commended tactile action combat and gathering loops while criticizing persistent structural PvE flaws; returned to cover *Rise of the Angry Earth* and *Aeternum* `[S12]`.
4. **PCGamesN — Elliot Gardner (October 2021 — 6/10, *"a shiny new player in the MMO game"*):** Praised the stellar crafting loop and slick combat while criticizing humdrum, frustrating quest design `[S13]`.
5. **Shacknews — Donovan Erskine (October 16, 2021 & October 2024 *Aeternum* follow-up — *"Brighter days ahead"*):** Saw a strong foundational MMO framework held back by balancing gaps, FPS drops, and enemy reset bugs; later evaluated *Aeternum*'s accessibility upgrades `[S14]`.
6. **The Guardian — Luke Winkie (October 2021) & *Eurogamer* feature (December 21, 2021, *"Enjoying the life of a humble wanderer"* — staff/contributor attribution unverified in search excerpt):** Highlighted the meditative joy of walking Aeternum's woods chopping trees and mining ore—often more fun than chasing the actual quest log `[S15][S16]`.
7. ***Kotaku* coverage (October 2024 *Aeternum* impressions & October 2025 sunset reporting — staff news/impressions):** Noted *Aeternum* genuinely made onboarding far more solo- and console-friendly before documenting fierce community fury over the sudden Season 10 sunset `[S17]`.

### Steam Player Sentiment (`App ID 1063730`)
- **Lifetime Standing:** **~146,000 to 297,000+ lifetime Steam reviews** (tracker aggregations vary by store language/lifetime cuts); **Mixed (~65%–67% positive historically)**, hit hard by October 2025 sunset review-bombing `[S01][S05]`.
- **What Players Loved:** Unrivaled gathering sound/feel, atmospheric colonial-fantasy world, fluid action combat without class lock-in, housing decoration/trophies, and *Aeternum*'s console feel `[S01][S02][S04][S15]`.
- **Why Players Quit:** Repetitive quests and enemies from its rushed 2020 pivot, early gold-dupe/Trading Post disruptions, elitist 50v50 War gatekeeping, dry endgame stretches, and ultimately the **2025–2027 permanent shutdown** destroying trust in every hour and dollar spent `[S01][S04][S05][S08]`.

### Why play is enjoyable, compelling, repetitive, or abandoned
- **Enjoyment loop:** Tactile, echo-rich harvesting, atmospheric 17th-century exploration, crisp action-combat weapon swaps, and early Town Project camaraderie create an effortlessly relaxing first 25–30 hours `[S02][S15][S16]`.
- **Repetition & abandonment cliff:** Once the honeymoon fades, recycled copy-paste kill/chest quests, sparse mob variety, closed-shop 50v50 War cliques, and repeated gear-score resets hollow out long-term motivation—compounded fatally by the October 28, 2025 shutdown announcement erasing every player's permanent investment `[S01][S05][S11]`.

---

## 13. Modding and user-generated content screening (R15)

- **Screening Verdict:** **`no` (Windows PC [Steam], PlayStation 5, and Xbox Series X|S; assessed December 25, 2026)** — *New World: Aeternum* has **zero official modding, UI add-on, or private-server support** `[S02]`.
- **Design Consequence:** Amazon intentionally locked down the proprietary Azoth Engine to prevent third-party UI overlays, DPS meters, or automation, pushing players exclusively toward external web maps and crafting calculators `[S02]`. When Amazon elected to pull the plug on January 31, 2027, the absence of self-hosted servers or community modding meant the community could not preserve or extend the game `[S02][S05]`.

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *New World: Aeternum* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Visceral gathering acoustics & physical craft feel** | Make ordinary everyday labor (chopping wood, mining, forging, cooking) deeply tactile and audible so "humble wandering" feels inherently rewarding without quests | Do not let satisfying gathering mask empty social reactivity or copy-paste fetch quests | [Audio and coordinated feedback (proposed)](../../../../docs/production-workflows/audio-and-feedback.md) · [Audio research](../../../../docs/research/audio/README.md) · [Physical sound (selected design)](../../../../docs/worlds/base/physical-sound.md) · [Heat and materials (proposed DG20)](../../../../docs/worlds/base/heat-and-materials.md) |
| **Settlement projects & housing utility** | Tie individual homes and community workshops to tangible shared settlement utility (noting base canopies currently omit shelter comfort buffs) | Avoid abstract progress-bar "town boards" disconnected from real NPC craftsmen and physical building state | [Editable shelters](../../../../docs/worlds/base/editable-shelters.md) · [Shared equipment and institutions (proposed DG32)](../../../../docs/worlds/base/shared-equipment-and-institutions.md) |
| **Identity scar tissue from late genre pivots** | Keep Open Legend's core thesis—authored realities with independent people—coherent from day one rather than grafting mismatched genres late in production | Never try to chase massive AAA MMO box-office peaks by stranding players in copy-paste grind loops | [Playable openings](../../../../docs/worlds/base/playable-openings.md) · [Gameplay priorities](../../../../docs/repertoires/gameplay-priorities.md) · [Engine and world boundaries (target architecture)](../../../../docs/engine-and-world-boundaries.md) |
| **Corporate live-service mortality (Jan 31, 2027 shutdown)** | Protect player worlds with AGPL self-hosting, clean world-persistence ownership, and evaluating offline/export policies (respecting private human records) so communities never lose their worlds if a central service changes | Never lock players inside proprietary always-online servers with zero self-hosted or hosted-world continuity | [Save and load](../../../../docs/save-and-load.md) · [Platform and offline decisions](../../../../docs/projects/platform-and-offline-decision-brief.md) · [Hosted worlds and rule profiles (idea)](../../../../docs/game-ideas/hosted-worlds-and-rule-profiles.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (Amazon Games Orange County, Patrick Gilmore / Scot Lane → Katy Kaszynski [May 2025], Azoth Engine, Steam `1063730`, 2016–2024 relaunch, Oct 28, 2025 sunset → Jan 15, 2026 delist → Jan 31, 2027 shutdown) |
| **R02** | §2 (tactile gathering/crafting, classless two-weapon combat, 3 factions, Company governance, 50v50 War, housing/trophies, absences) |
| **R03** | §3 (Tier 1–5 stations, Azoth infusion, tax sliders, Trading Posts [launched localized; server-linked Nov 2021], Marks of Fortune) |
| **R04** | §4 (early localized→server-linked trade & Company tax politics, no-loss survival remnant, Fresh Start & Seasonal Worlds reset loops, early economy fragility, terminal live-service shutdown) |
| **R05** | §5 (6 constructed situations including gathering detour, governor tax balance, housing trophies, *Aeternum* solo feel, 2021 identity crisis, and 2025–2027 sunset) |
| **R06** | §6 (sharded servers, launch queues/merges, War roster elitism, static MMO NPCs) |
| **R07** | §7 (Azoth Engine 17th-century colonial aesthetics, **Ramin Djawadi & Brandon Campbell** score, standout gathering audio, controller/action feel vs UI friction) |
| **R08** | §8 (spoiler warning; Aeternum/Azoth premise, strictly separated **Isabella** [*The Tempest*] vs. **Commander Aldous Thorpe**, Soulwardens, four enemy factions: Corrupted, Lost, Ancients, Angry Earth) |
| **R09** | §9 (Lumberyard → Azoth Engine overhead, 2020 PvP→PvE pivot, 2024 console rebrand, Oct 28, 2025 Amazon retreat) |
| **R10** | §10 (Twitch launch cannon, 913k peak, 2024 console relaunch, late-2025 review-bombing boomerang) |
| **R11** | §11 (full 9-field October 13 commercial table + economic explanation: 913k peak, 7.5M–9.5M+ unit / $160M–$270M+ unadjusted gross estimates, AAA live-ops cautionary economics) |
| **R12** | §12 (7+ named written reviews/features — IGN, PC Gamer, GameSpot, PCGamesN, Shacknews, The Guardian, Eurogamer, Kotaku — + Steam Mixed history & enjoyment/abandonment analysis) |
| **R13** | §14 (Open Legend transfer table mapped to existing owner files) |
| **R14** | §15 (coverage map, reading routes, clean 1-to-1 annotated source register `[S01]`–`[S17]`, retrieval boundary) |
| **R15** | §13 (explicit `no` modding/add-on/private-server verdict with platform/date gate and preservation cost) |

### Reading routes
- **Fast route (5 minutes):** §1 (full lifecycle & Jan 2027 shutdown), §5 (situations 1, 5, and 6), §11 (AAA live-service paradox), and §14 (Open Legend lessons).
- **Pivot & studio-economics study:** §§4, 9, 10, and 11 (2020 full-loot pivot → 2024 *Aeternum* → 2025 corporate retreat).

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary: External facts gathered via grounded web search summaries on December 25, 2026 without live client execution or direct out-of-sandbox page scraping. Verified outlets, authors, dates, App IDs, and domains are cited without fabricating URL slugs.*

- **[S01]** *PC Gamer* (`pcgamer.com`) & *GamersHeroes* (`gamersheroes.com`): Oct 2024 *New World: Aeternum* PS5/Xbox/PC relaunch & Fresh Start/Seasonal Worlds; **October 28, 2025** Amazon ~14,000 corporate layoffs & Season 10/*Nighthaven* final content drop; free *Rise of the Angry Earth*; maintenance mode & Steam review-bombing.
- **[S02]** Official *New World* site (`newworld.com`), Fextralife (`fextralife.com`), & `new-world.guide`: Azoth Engine, gathering/refining/crafting, Tier 1–5 settlement stations, Town Projects, Company taxes, housing/trophies, 50v50 War, 3 factions, Trading Posts (launched territory-scoped; server-linked Nov 2021), official no-modding stance.
- **[S03]** SteamDB (`steamdb.info`) & CNET (`cnet.com`): Sept 28, 2021 launch, **913,634** Steam peak CCU (Oct 3, 2021), Amazon Games Orange County, Patrick Gilmore / Scot Lane → Katy Kaszynski (May 2025), Lumberyard → Azoth Engine.
- **[S04]** *PC Gamer* (`pcgamer.com`) & *Rock Paper Shotgun* (`rockpapershotgun.com`): 2021–2024 launch server queues, early gold/item duplication & Trading Post lockdowns, diminishing-returns critique, and *Aeternum* onboarding updates.
- **[S05]** Official *New World* site (`newworld.com`), *GamesIndustry.biz* (`gamesindustry.biz`), SteamDB (`steamdb.info`), Gamalytic (`gamalytic.com`), & VG Insights: Steam App ID `1063730`, **Jan 15, 2026 delisting**, **Jul 20, 2026 microtransaction shutdown**, **Jan 31, 2027 permanent server shutdown**, ~146k–297k+ lifetime Steam reviews (~65%–67% Mixed), ~8.5M–8.8M est. units, ~$160M–$270M+ est. unadjusted gross revenue.
- **[S06]** *IGN* — Gabriel Moss (October 2021, **6/10**, *"Okay"*, `ign.com`): Launch review praising visuals, gathering/crafting, and faction PvP while faulting hyper-repetitive quests and grind.
- **[S07]** OpenCritic (`opencritic.com`) & Metacritic (`metacritic.com`): ~68–72/100 ("Mixed or Average") aggregate consensus across 2021 launch and 2024 *Aeternum* repackaging.
- **[S08]** Official *New World* site (`newworld.com`) & *Gamepur* (`gamepur.com`): 2016–2019 full-loot PvP survival alpha → 2020 PvE MMO pivot; *Brimstone Sands* (2022) & *Rise of the Angry Earth* (2023); Seasonal/Fresh Start Worlds; Corrupted, Lost, Ancients, Angry Earth factions.
- **[S09]** Official *New World* lore & wiki archives (`newworld.com`, `newworld.fandom.com`): Aeternum/Azoth cosmology, Soulwardens, Azoth Staff, and distinct characters **Isabella (*The Tempest*)** vs. **Commander Aldous Thorpe**.
- **[S10]** Official *New World* soundtrack credits (`newworld.com` / music credits): Original orchestral score composed by **Ramin Djawadi** and **Brandon Campbell**.
- **[S11]** *PC Gamer* — Fraser Brown (October 2021, **60/100**, `pcgamer.com`): *"an MMO in desperate need of an identity"* and *"game of diminishing returns."*
- **[S12]** *GameSpot* — Cameron Koch (September 28, 2021 [updated Oct/Nov 2021], **6/10**, *"New World Review: (Faction) War Never Changes"*, `gamespot.com`): Action combat/gathering praise vs. structural PvE repetition.
- **[S13]** *PCGamesN* — Elliot Gardner (October 2021, **6/10**, `pcgamesn.com`): Stellar crafting loop vs. humdrum quest design.
- **[S14]** *Shacknews* — Donovan Erskine (October 16, 2021 & October 2024 *Aeternum* follow-up, `shacknews.com`): Strong foundation held back by balance/FPS/reset bugs; later *Aeternum* accessibility review.
- **[S15]** *The Guardian* — Luke Winkie (October 2021, `theguardian.com`): Meditative harvesting, environmental audio, and colonial-wilderness wandering impressions.
- **[S16]** *Eurogamer* (December 21, 2021, *"Enjoying the life of a humble wanderer"*, `eurogamer.net`): Gathering/acoustics feature praising non-quest wandering.
- **[S17]** *Kotaku* (`kotaku.com`, October 2024 *Aeternum* impressions & October 2025 sunset coverage): Console/solo onboarding improvements and community backlash over the Oct 28, 2025 sunset announcement.
