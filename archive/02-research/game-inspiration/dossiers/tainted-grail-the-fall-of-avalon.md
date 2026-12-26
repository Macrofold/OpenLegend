# Tainted Grail: The Fall of Avalon — full-game research dossier (G219)

[Library](../README.md) · [Roster](../research-roster.md) · [Requirements](../research-requirements.md) · [Run ledger](../research-progress-openlegend-adjacent-2026-12-25.md)

**Scope:** Questline / Awaken Realms' dark Arthurian first-person open-world action RPG (*Tainted Grail: The Fall of Avalon*, PC via Steam App ID `1466060`, GOG, Epic Games Store; PlayStation 5; Xbox Series X|S), covering its Early Access launch (March 30, 2023), Version 1.0 full launch (May 23, 2025), Patch v1.1 New Game Plus (September 9, 2025), paid expansion ***Sanctuary of Sarras*** (December 15, 2025, $14.99), Patch v1.20 Act 3 & console 40 FPS overhaul (March 3, 2026), free DLCs #1–#4 including *Merlin's Tomb* (April 2, 2026), Patch v1.30 *Fists of Fury* (October 1, 2026), and December 2026's *Tuathan Bonus Content*. Standalone Spring 2027 sequel/finale ***Tainted Grail: A King Foretold*** and roguelike deckbuilder ***Tainted Grail: Conquest*** (2021) are kept strictly separate. **Research date:** December 25, 2026. **Current pass:** Full R01–R15 source-research pass plus the [October 13 economics, enjoyment, lore and creation amendment](../research-economics-engagement-and-creation.md). No firsthand gameplay, binary decompilation, or private Awaken Realms financial accounts were accessed. Major narrative spoilers begin in §8.

---

## 1. Identity, versions, and player promise (R01)

- **Title:** *Tainted Grail: The Fall of Avalon* (Steam App ID `1466060`) `[S01]`
- **Developer:** **Questline** (Wrocław, Poland — internal video-game studio/subsidiary of Awaken Realms, evolved from Awaken Realms Digital; ~50 developers through 1.0 launch, expanding toward ~100 staff by late 2026) `[S01][S11]`
- **Publisher & IP origin:** **Awaken Realms** (Wrocław, Poland; CEO **Marcin Świerkot**; universe co-created/written by Polish fantasy novelist **Krzysztof Piskorski** — originating from December 2018's £4,940,030 / 41,939-backer tabletop board game Kickstarter and May 2021 roguelike deckbuilder *Tainted Grail: Conquest*) `[S01][S02]`
- **Engine:** **Unity** (default **IL2CPP** build plus a developer-maintained opt-in **`mono` beta branch** on Steam and GOG lowering PC DLL-modding friction) `[S01][S23]`
- **Platforms & Pricing:** **PC** (Steam, GOG, Epic Games Store), **PlayStation 5**, **Xbox Series X|S** — **$29.99** Early Access → **$44.99 USD** Standard 1.0 / **~$54.99** Supporter Edition (OST, Artbook, tongue-in-cheek *Golden Horse Armor*), plus **$14.99** paid expansion *Sanctuary of Sarras* and zero microtransactions `[S01][S03]`
- **Complete 2023–Late 2026 Timeline:**
  - **March 30, 2023:** PC Early Access launch `[S01][S09]`
  - **May 23, 2025:** **Version 1.0 full launch** (PC, PS5, Xbox Series X|S) — shipping one month after Bethesda's *Oblivion Remastered* shadow-drop `[S01][S10]`
  - **September 9, 2025 (Patch v1.1):** New Game Plus (NG+), full transmog, new dungeons/quests, initial Act 3 & console stability fixes `[S03]`
  - **December 8, 2025 (Free DLC #1):** 5 achievement-tied armor sets + alternate skins for Qrko, Arthur, and Caradoc `[S03]`
  - **December 15, 2025 (Paid Expansion #1 — *Sanctuary of Sarras*, $14.99 / Patch 1.15):** Underwater/submerged expansion following Nimue & deserters (10–15h, 20+ dungeons, 4 bosses, 12 level-scaled enemy types, 100+ items, 3 alternate shrine skill trees) `[S03]`
  - **March 3, 2026 (Patch v1.20):** Substantial **Act 3 overhaul**, balance pass, audio revamp, and **40 FPS mode** on PS5/Xbox Series X|S `[S03]`
  - **March–Mid 2026 (Free DLCs #2–#4 + *Merlin's Tomb*):** 21 magical weapons, Level 75+ *Forlorn Swords* endgame dungeon (*Merlin's Tomb*, Apr 2, 2026), armor loadouts, archer/mage sets `[S03]`
  - **October 1, 2026 (Patch v1.30 + Free *Fists of Fury* DLC):** Dedicated unarmed/fistfighting skill tree, brawler weapons, new *Horns of the South* quests `[S03]`
  - **December 2026 (*Tuathan Bonus Content* + Sequel Reveal):** 4 free armor sets celebrating the announcement of standalone Spring 2027 finale ***Tainted Grail: A King Foretold*** ($29.99, ~20–25h, 50 dungeons, Fore-Dwellers' realm of Tuathan, custom spellcrafting) `[S03]`
- **The player promise:** A bleak, adult, handcrafted first-person **"Scrollslike"** RPG where *Morrowind*/*Skyrim* exploration and use-based skill growth meet static regional danger, moral ambiguity, and a terrifying nocturnal reality-warping fog (*Wyrdness*)—six centuries after King Arthur's fall.
- **First session vs. established play:**
  - *First session:* Wake as a Red Death prisoner inside the claustrophobic *Island Asylum* prologue, escape with mysterious guide Caradoc, bind a fragment of King Arthur's soul into your mind, wash ashore in Act 1 (*Horns of the South*), test dual-wield parries and spells against static bandits, and feel your first tense rush to light a protective Bonfire as *Wyrdness* fog rolls in at dusk `[S04][S05]`.
  - *Established play:* Own personal estates for regional stashes and home workbenches, reduce heavy plate weight with rare Titanium Ore while funding escalating upgrade Gold fees through *Practicality* trading, deliberately hunt mutated Wyrdspawn and the Wyrdstalker at night to harvest *Ethereal Cobwebs* for bonfire fast travel, debate King Arthur's legacy at campfires across Acts 1–3 and underwater *Sanctuary of Sarras*, and replay rival faction endings or unarmed brawler builds in **New Game Plus** `[S03][S04][S06]`.

---

## 2. Core mechanics and design absences (R02)

*Tainted Grail: The Fall of Avalon* is the standout **modern indie/AA "Scrollslike"**—combining classic *Morrowind*/*Skyrim* first-person handcrafted discovery and use-based proficiencies with *Gothic*-like static enemy danger and a terrifying nocturnal survival loop (`Wyrdness`) `[S04][S10]`.

### Core Systems
1. **Dual-Track First-Person RPG Progression & Modernized Combat:**
   - **6 Core Attributes** (**Strength, Endurance, Dexterity, Spirituality, Practicality, Perception**) + branching **Skill Trees** spent at Bonfires (*Practicality* unlocks *Silver Tongue, Bargain Hunter, Master Craftsman, Arrow Retrieval*, etc.) `[S04]`.
   - **Use-Based Proficiencies:** Performing actions natively trains **One-Handed, Two-Handed, Blocking, Athletics, Light/Medium/Heavy Armor, Archery, Evasion, Agility, Sneak, Theft, Magic, Handcrafting, Alchemy, Cooking**, and (v1.30+) **Unarmed/Fistfighting** `[S03][S04]`.
   - Freeform **dual-wielding** (melee, shields, bows, spells, summons) modernized past *Skyrim* with **stamina management, directional parrying, dashing, and sliding** `[S04]`.
   - **King's Soul / Arthur's Soul Power (`T`):** Combat fills a soul meter unleashing **Slow Time** plus AoE/defensive bursts, upgraded at bonfires by extracting fragments from **Excalibur, Shield of Avalon, and Arthur's Crown** `[S04]`.
2. **Nocturnal *Wyrdness*, *Wyrdstalker*, Bonfires & *Ethereal Cobweb* Fast Travel:**
   - At night, primordial **Wyrdness** fog warps reality across Avalon, mutating ordinary enemies into lethal Wyrdspawn and unleashing the relentless **Wyrdstalker** `[S04]`.
   - **Bonfires** establish an **anti-Wyrdness safety bubble** entities cannot cross—serving as hubs for resting, crafting, leveling up, item identification, and **private moral dialogues with King Arthur's soul** `[S04][S06]`.
   - **Resource-Gated Fast Travel:** Fueling bonfires and fast-traveling consumes **Ethereal Cobwebs**, farmed most reliably by intentionally **hunting Wyrd-mutated foes at night**—ingeniously fusing traversal convenience into the core nocturnal horror risk/reward loop `[S04]`.
3. **Three Handcrafted Static-Threat Open Regions (Zero Procedural Filler):**
   - Prisoner-start prologue (*Island Asylum*) → **Act 1: *Horns of the South*** (coastal fortress, Red Holm, ruined villages) → **Act 2: *Cuanacht*** (blighted farmland & corrupted metropolis) → **Act 3: *Forlorn Swords*** (bleak northern mountains; infamously sparse/buggy at 1.0 launch before v1.1/v1.20 overhauls) — spanning **200+ quests, ~250+ NPCs, and 50–100 hours** without *Oblivion*-style global enemy rubber-banding `[S03][S04][S10]`.
4. **Housing, Blacksmith Weight-Reduction, Side Loops & Playable Jail:**
   - Purchasable/quest-earned safe houses (*Alisa's seaside mansion / Mansion by the Beach* near *Red Holm* ~500g [300g haggled via *"Farewell, Lady Alisa"* / *"The One Percent"*, functioning primarily as a resting spot without full crafting/storage stations], *Village Wooden Villa* 20,000g, *Cuanacht Town Residence* 50,000g, and *Firket's Home* free) provide regional rest, personal storage, decor, and convenient home workbenches—though upgrading or reducing item weight at a personal workbench charges the **exact same escalating Gold fees** as town blacksmiths (players offset fees in vanilla via *Practicality* / *Bargain Hunter* trading, or remove them only via unofficial Nexus mods) `[S05]`.
   - **Blacksmithing** both raises stats and **reduces armor/weapon weight** (vital for stamina builds), complemented by Alchemy, Cooking, moving-bar Fishing, an atmospheric **Sketchbook**, witnessed **Crime / Bounties / Holding Cells**, and authored Cuanacht prison side-quests `[S05]`.

### Explicit Design Absences (Including Key Factual Corrections)
- **No full player-house farming/gardening simulator loop:** Despite early marketing impressions, planting occurs only in isolated quest scripts; alchemy/cooking relies on wilderness foraging nodes `[S05]`.
- **No multiplayer or co-op** (strictly single-player, though experimental Nexus co-op frameworks exist) `[S06][S24]`.
- **No procedural quest filler or autonomous AI companion party simulation:** King Arthur speaks from inside the protagonist's mind rather than pathfinding physically beside the player `[S04][S06]`.
- **No official Mod SDK or Steam Workshop** (offset by a developer-supplied Unity `mono` beta branch on Steam/GOG) `[S23]`.

---

## 3. Items, entities, and systemic composition (R03)

| System Layer | Representative Entities & Items | Systemic Coupling |
| --- | --- | --- |
| **Nocturnal Horror & Travel** | **Wyrdness** fog, **Wyrdstalker**, ancient **Menhirs**, portable **Bonfires**, **Ethereal Cobwebs** `[S04]` | Forces players to brave the scariest nighttime encounters if they want plentiful fuel for bonfire fast travel and identification. |
| **Buildcraft & Weight Math** | Dual-wield weapons/spells/summons, **King's Soul** (`Excalibur, Shield of Avalon, Crown`), Relics, **Titanium Ore** weight-reducing smithing upgrades `[S04][S05]` | Weight-reduction upgrades interlock blacksmithing directly with stamina-heavy dash/parry combat builds. |
| **Economy & Real Estate** | **Gold** sinks (20k–50k estates, escalating workbench upgrade/weight-reduction fees), *Practicality* (*Silver Tongue, Bargain Hunter*), *Smuggler's Daggers*, personal workbenches, **Bounties & Jail** `[S05]` | Buying a personal home anchors regional storage and crafting convenience, while escalating smithing Gold fees remain intact and reward *Practicality* trade investment. |

---

## 4. Fictional economy, progression, time, and loss (R04)

### Fictional economy as gameplay
- **Substantial Mid-Game Gold Sinks:** Unlike *Skyrim*'s rapid infinite-gold bloat, *Fall of Avalon* maintains real mid-game financial tension through **20,000–50,000g houses**, escalating blacksmith upgrade and weight-reduction fees (charged identically at town and personal workbenches), and rare upgrade mats—rewarding *Practicality* trade builds and smuggling/looting loops `[S05]`.
- **Separation from monetization:** Completely closed single-player economy with zero cash-shop currencies or paid gold packs; Supporter Edition items and paid *Sanctuary of Sarras* expansion sit cleanly outside core balance `[S01][S03]`.

### Time, loss, rebuilding, and return loops
- **Day/Night Tempo Risk:** Daylight encourages broad exploration across static-threat regions; dusk forces tactical routing toward Menhirs or Bonfires—or deliberate nocturnal Cobweb hunting against the Wyrdstalker `[S04]`.
- **Death, Reload & New Game Plus Loops:** Traditional single-player save/load handles combat deaths (with autosave/quicksave loss if players push deep into unlit nocturnal territory without resting at a bonfire), while caught crimes divert into **playable Jail** rather than forcing immediate reloads `[S04][S05]`. **Patch v1.1 (September 9, 2025)** added **New Game Plus (NG+)** carrying builds forward into tougher replays, while **free DLCs** (*Merlin's Tomb* Lv. 75+ dungeon, *Fists of Fury* unarmed tree) and **$14.99 *Sanctuary of Sarras*** gave finished players concrete reasons to return `[S03]`.
- **Launch Balance & Act 3 Cliff:** Critics and players flagged late-game gear/difficulty spikes and an uneven Act 3 content drop-off at May 2025 1.0 launch, substantially mitigated across Sept 2025 v1.1 and Mar 2026 v1.20 `[S03][S14][S16]`.

---

## 5. Worked cross-system gameplay situations (R05)

*All six situations below are constructed from verified mechanics, patch logs, and reviews; they are not firsthand play logs.*

### Situation 1: Nocturnal *Wyrdness* Hunt to Refuel Fast Travel
- **Intention:** Stockpile **Ethereal Cobwebs** to unlock bonfire fast travel across sprawling Act 2 *Cuanacht* `[S04]`.
- **Conditions:** Dusk falls; **Wyrdness** mist transforms familiar bandits into deadly mutated Wyrdspawn while the elite **Wyrdstalker** begins prowling `[S04]`.
- **Actions:** Player deploys a **Bonfire** at a cliff edge as an anti-Wyrdness anchor, ventures just outside its safety bubble wielding dual spells + parry blade, triggers **King's Soul Slow Time (`T`)** when ambushed, and retreats inside the flame barrier if the Wyrdstalker closes in `[S04]`.
- **Interaction:** Survival horror, traversal convenience, and combat timing converge in one tight 10-minute loop `[S04]`.
- **Result:** Player harvests enough Cobwebs to fuel fast travel and talks over recent faction crimes with King Arthur beside the fire `[S04][S06]`.
- **Next decision:** Spend accumulated Attribute/Skill points at the bonfire before sunrise clears the fog `[S04]`.

### Situation 2: Weight-Reducing Smithing Funded by *Practicality* Trading & Home Logistics
- **Intention:** Upgrade heavy plate armor and cut its encumbrance weight with rare **Titanium Ore** for faster combat dashing without stalling on escalating upgrade Gold sinks `[S05]`.
- **Conditions:** Every incremental workbench upgrade and weight reduction charges steep escalating Gold fees identically at town blacksmiths and personal home benches; player has invested in *Practicality* (*Bargain Hunter* / *Silver Tongue*) and unlocked **Firket's Home** (free via *Playing With Fire* in Cuanacht) or purchased the 20,000g Village Wooden Villa `[S05]`.
- **Actions:** Player consolidates looted gear and rare **Titanium Ore** inside personal estate storage, sells high-margin plunder through *Practicality* trade perks to fund the escalating upgrade fees, and trims armor encumbrance directly at their private workbench `[S05]`.
- **Interaction:** Estate ownership streamlines storage and crafting logistics without bypassing the core Gold sink—keeping *Practicality* trading, looting, and rare ore scavenging interlocked (while frustrated PC min-maxers turn to unofficial Nexus mods like `FreeUpgrade` / `FreeWeightReduction`) `[S05]`.
- **Result:** Lighter, upgraded armor immediately improves dodge/parry stamina economy in Act 3 mountain dungeons `[S05]`.
- **Next decision:** Track down *Sanctuary of Sarras* shrines for alternate skill trees `[S03]`.

### Situation 3: Crime Bounties, Holding Cells & Prison Side-Quests
- **Intention:** Steal rare alchemical goods from a locked Kamelot outpost to fund upgrades—or intervene in regional prison politics in Cuanacht `[S05]`.
- **Conditions:** Witnessed theft posts a local bounty (risking guard arrest into a holding cell, or lethal guard hostility if escalated to "Unforgivable" status); separately, Cuanacht's Lower City prison holds NPC prisoners such as **Berach** (*"Stuck in the Cycle"* following *"Age of Excuse"*) `[S05]`.
- **Actions:** Caught thieves pay fines, serve/escape holding, or evade hostile guards, while visiting Cuanacht's prison lets players work with jailer **Flann** (*"Bribe It On"*) to secure Berach's release `[S05]`.
- **Interaction:** Crime carries real town-access consequences alongside authored prison quests—though rough "Unforgivable" guard aggro shows the system is less smoothly arrest-driven than classic *Elder Scrolls* jails `[S05]`.
- **Result:** Adds classic *Elder Scrolls* roguish mischief to a grim dark-fantasy setting `[S05]`.
- **Next decision:** Decide whether to align with Dal Riata rebels or Kamelot's decaying order `[S06]`.

### Situation 4: Bonfire Moral Reckoning with King Arthur's Soul
- **Intention:** Resolve conflicting faction loyalties between Kamelot loyalists, Dal Riata tribes, Red Priests, and Caradoc `[S06]`.
- **Conditions:** Player has absorbed multiple Soul Fragments from Arthurian relics; **King Arthur** (voiced by **Phillip Sacramento**) inhabits the protagonist's consciousness `[S04][S06]`.
- **Actions:** At each campfire rest, player debates past atrocities, Arthur's own flawed reign, and the **Red Death** plague before reaching the ***Charred Conclave*** endgame (with the hidden *Weaver's Sanctum* dungeon unlocking the secret *Beyond the Veil* ending via the Life Spindle) `[S06]`.
- **Interaction:** Placing an intimate, reactive voice *inside the player's mind* achieves rich companion reactivity and branching endings (*Beyond the Veil*, *Arthur Resurrected*, *Claiming Power*, *Caradoc's Cycle*) without the huge engineering cost of AI physical party members `[S06]`.
- **Result:** Delivers emotional weight praised across *PC Gamer*, *DualShockers*, and Steam reviews `[S15][S17][S22]`.
- **Next decision:** Start **New Game Plus** (Patch v1.1) with a v1.30 unarmed brawler build to explore rival faction endings `[S03]`.

### Situation 5 (Failure / Counterexample): The Launch Act 3 & PS5 Stability Cliff (May 2025)
- **Intention:** Finish *Fall of Avalon*'s 70-hour campaign cleanly on PlayStation 5 at May 23, 2025 1.0 launch `[S08][S14]`.
- **Conditions:** Questline (~50 Unity devs) shipped a huge open world simultaneously on PC, PS5, and Xbox with only 1 week of pre-launch review access `[S10]`.
- **Actions:** Player transitions from rich, acclaimed Acts 1–2 into **Act 3 (*Forlorn Swords*)** on PS5 `[S08][S14]`.
- **Interaction:** Encountering sparser late-game quests, prominent foliage screen tearing, and hourly inventory/autosave crashes dampens momentum—explaining IGN's `6/10` (*"a Holy Grail's worth of bugs"*) and RPG Site's `7/10` (*"still feels like early access"*) `[S08][S14][S16]`.
- **Result:** Took two major post-launch overhauls (Sept 2025 v1.1 + March 2026 v1.20 40 FPS mode & Act 3 rebuild) to repair—and directly convinced Questline to scope standalone follow-up ***A King Foretold*** (2027) to a tighter 20–25 hours `[S03][S10]`.
- **Next decision:** Critical Open Legend scope lesson: a polished, dense 20–30 hour third act beats an overstretched 80-hour endgame cliff every time.

### Situation 6 (Limitation / Counterexample): Third-Person Rigging & Unity DLL Modding Ceiling
- **Intention:** Play smoothly in third-person camera and install community-made new-land quest expansions akin to *Skyrim* `[S04][S23]`.
- **Conditions:** Official third-person mode arrived as a late accessibility toggle with stiff animations, while Questline provided a `mono` beta branch without an official Creation Kit / world editor `[S04][S23]`.
- **Actions:** PC players switch to the `mono` branch and install Nexus BepInEx mods (`True Third Person`, `Avalon Mod Manager`, `Custom Difficulty`) `[S24]`.
- **Interaction:** Community DLL mods admirably patch camera/QoL friction (~358 mods on Nexus), yet without an official data-driven world/quest editor, modding cannot spawn *Archolos*- or *Skyrim*-scale authored continents `[S24]`.
- **Result:** Proves **an opt-in `mono` branch enables QoL tuning, whereas true authored-world longevity requires dedicated authoring schemas/tools** `[S23][S24]`.
- **Next decision:** Directly informs Open Legend's authored-world separation between engine runtime and validated content definitions.

---

## 6. People, AI, social dynamics, and multiplayer topology (R06)

- **Single-Player Atmospheric Cast (~250+ NPCs):** Strictly single-player (zero official co-op). Memorable voice-acted characters—anchored by **King Arthur** (**Phillip Sacramento**) inside the player's mind alongside **Andrew Latheron**, **Erik Ransom**, and **Zach Lazar Hoffman**—drive morally ambiguous faction politics (Kamelot, Dal Riata, Red Priests, Keepers, Alchemists) `[S06]`. NPCs use traditional authored RPG dialogue trees and regional routines rather than autonomous life simulation or LLM chat `[S04][S06]`.

---

## 7. Art direction, audio, UI, and game feel (R07)

- **Beksiński-Inspired Polish Dark Fantasy:** Haunting ossuary ruins, towering Menhir monoliths, warped organic decay, and perpetual muted autumn stand boldly apart from generic bright fantasy—often compared to *Morrowind* meets *Dark Souls* `[S07]`.
- **Haunting Folk-Orchestral Audio:** Scored primarily by **Andrzej Janicki** (returning from *Conquest*) with co-composer **Kamil Krupiński** (*All-Mother's Theme*, *Heavy Is The Crown*) and dark Nordic-folk contributions by **Danheim** (main menu theme ***Ymir***) `[S07]`. *(Fact-check: Bloober Team composer Arkadiusz Reikowski did not work on this title `[S07]`.)*
- **Feel vs. Roughness:** First-person dual-wield melee/magic/parry combat feels punchier than vanilla *Skyrim*, offset by rudimentary facial animations, stiff third-person gaits, and launch console performance issues (addressed via March 2026's v1.20 audio revamp and console 40 FPS mode) `[S03][S04][S08]`.

---

## 8. Lore, worldbuilding, and narrative structure (R08 — Major Spoilers)

*Warning: Major spoilers below for Avalon's deep history, the Fore-Dwellers, the Red Death, King Arthur's true legacy, faction arcs, Sanctuary of Sarras, and endgame endings.*

- **Six Centuries After Arthur's Fall:** Adapted from Awaken Realms' tabletop mythos (co-written by Polish novelist **Krzysztof Piskorski**), humans originally fled a dying homeland across the sea to **Avalon**, conquering the island from its enigmatic native inhabitants, the **Fore-Dwellers** `[S02][S06]`. Centuries later, the **Red Death** plague ravages the human settlements while the ancient **Menhirs**—magical guardian statues that keep the primordial, reality-warping **Wyrdness** mist at bay—are failing across a world locked in perpetual dying autumn `[S04][S06]`.
- **Factions in Moral Decay:** Rather than shining chivalry, every power structure on Avalon is fractured by desperate compromises:
  - **Kamelot:** A crumbling, authoritarian remnant clinging to Arthur's myth to justify harsh rule, militarized forts, and brutal quarantine prisons like the *Island Asylum* `[S06]`.
  - **Dal Riata:** Native human tribes fractured between ancient oaths, ruthless survivalism, and desperate bargains with forbidden Wyrd forces `[S06]`.
  - **The Red Priests & The Keepers:** Religious fanatics and desperate guardians fighting over the Red Death, the failing Menhirs, and what remains of Arthur's relics `[S06]`.
  - **Caradoc & Nimue:** **Caradoc**, who frees the protagonist at the start, carries a centuries-old bitter vendetta against Arthur's eternal cycle of rebirth and bloodshed; **Nimue** leads a band of deserters into the submerged realm explored in paid expansion ***Sanctuary of Sarras*** (December 2025) `[S03][S06]`.
- **King Arthur as Internal Conscience & Branching Endings:** Instead of casting Arthur as a spotless mythic hero, binding his fractured soul forces the player to interrogate his bloody conquest of the Fore-Dwellers and his own regrets beside campfires throughout Acts 1–3 `[S06]`. At the ***Charred Conclave*** endgame, choices branch across major endings—including the secret ***Beyond the Veil*** ending (unlocked via the Life Spindle from the hidden *Weaver's Sanctum*), ***King Arthur Resurrected***, ***The End of a Cycle* (Caradoc's path)**, and ***Claiming Arthur's Soul***—setting the thematic stage for 2027's standalone finale *A King Foretold* in the Fore-Dwellers' homeland of Tuathan `[S03][S06]`.

---

## 9. Production history, team, technology, and pivots (R09)

- **Tabletop-to-AA-RPG Vertical Integration:** Awaken Realms parlayed its £4.94M tabletop *Tainted Grail* hit into internal Unity studio **Questline** (~50 devs through 1.0 → nearly ~100 staff by late 2026), stepping logically from roguelike deckbuilder (*Conquest*, 2021) → open-world RPG (*Fall of Avalon*, 2025) → focused 20–25h standalone finale (*A King Foretold*, Spring 2027) `[S01][S02][S11]`.
- **Candid Post-Mortem Discipline (Marcin Świerkot / GameDiscoverCo):** Openly acknowledged giving press only 1 week pre-launch for a 70-hour RPG hurt day-one reviews, then won huge player goodwill through **18 months of generous free DLCs (*Merlin's Tomb, Fists of Fury, Tuathan*)**, a $14.99 expansion (*Sarras*), and deep Act 3 / 40 FPS console rebuilds `[S03][S10]`.

---

## 10. Marketing, distribution, and virality (R10)

- **Spotting the Market Vacuum + Spring 2025 Tailwind:** CEO Marcin Świerkot deliberately targeted the wide-open market hole for gritty first-person *Morrowind*/*Oblivion*/*Gothic* RPGs `[S10]`. After two quiet Early Access years (<1,000 Steam CCU), launching 1.0 on **May 23, 2025**—one month after *Oblivion Remastered* ignited global *Scrollslike* fever—propelled a classic word-of-mouth breakout peaking at **25,656 Steam CCU** `[S10][S12]`.

---

## 11. Commercial and participation context (R11 — Oct 13 Amendment)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *Tainted Grail: The Fall of Avalon* multi-platform single-player RPG across **PC (Steam `1466060`, GOG, Epic Games Store), PS5, and Xbox Series X\|S**. Separates **base game** ($29.99 EA → $44.99 Standard 1.0 / ~$54.99 Supporter Ed.) from paid expansion ***Sanctuary of Sarras*** ($14.99, Dec 15, 2025); zero microtransactions or subscriptions. Excludes *Conquest* (2021) and upcoming 2027 standalone *A King Foretold*. |
| **Measurement period** | March 30, 2023 Early Access launch through December 2026 (official sales milestones reported June 7, 2025 and January 20, 2026). |
| **Metric and currency** | Official studio/publisher cumulative cross-platform unit milestones; SteamDB concurrent-user counts; third-party Steam unit and gross-revenue estimates in **USD**. |
| **Reported results** | **Official sales milestones:** **450,000+ copies sold** in ~2 weeks post-1.0 (June 7, 2025) → **1,000,000+ copies sold** across PC, PS5, and Xbox Series X\|S (announced **January 20, 2026**) `[S11]`. **Platform split context:** Early post-1.0 disclosures noted roughly **~70% PC / ~30% console** split `[S10]`. **Steam concurrency:** Peaked at **25,656 Steam CCU** (May 26, 2025, SteamDB; SteamCharts 25,568; GameDiscoverCo >25.6k) up from <1,000 during EA `[S10][S12]`. **Steam review volume (late 2026):** **33,000+ total reviews** (~86%–87% Very Positive) `[S22]`. |
| **Estimated revenue** | **Steam base-game gross (third-party late-2026 model):** Gamalytic estimates **~1.27M–1.3M Steam owners** and **$36.9M base Steam gross** (uncertainty band **$27.2M–$46.7M**; PlayTracker estimates ~1.46M) `[S12]`. **Bounded all-platform cumulative gross (through Dec 2026, base + Supporter Ed. + *Sanctuary of Sarras* $14.99 DLC across Steam, GOG, EGS, PS5, Xbox):** Plausibly **$40M (low) / $52M (base) / $65M+ (high) gross USD**—anchored on illustrative all-platform volume and blended realization per buyer (incl. Supporter & *Sarras* DLC attach after regional pricing/discounts): **Low** `1.4M × $28.5 ≈ $40M`, **Base** `1.6M × $32.5 ≈ $52M`, **High** `1.8M+ × $36.0 ≈ $65M+`. After ~30% platform cuts (Steam/PSN/Xbox), VAT/taxes, and refunds, estimated **net studio receipts sit roughly around $25M–$42M+ USD**. |
| **Method and assumptions** | Anchors squarely on Questline/Awaken Realms' official **1,000,000+ unit** disclosure (Jan 20, 2026) plus 11 months of v1.20/v1.30/DLC long-tail sales and known pricing tiers ($29.99 EA → $44.99 1.0 → $14.99 *Sarras* DLC), using Gamalytic and PlayTracker strictly as secondary late-2026 Steam-only estimators. *Correlation & scope caveats:* Gamalytic and PlayTracker rely on **correlated Steam review-count and public-profile models** (not independent audited ledgers), can overshoot post-discount realized ASP, and exclude console/GOG/EGS and DLC revenue; exact official net revenue remains privately held by Awaken Realms. |
| **Confidence and uncertainty** | **Very high confidence** on 1M+ multi-platform unit scale and substantial profitability (self-owned IP, Polish cost base, studio doubling from ~50 to ~100 staff); **moderate uncertainty** on exact post-Jan-2026 total units (1.4M–1.8M+), exact console-vs.-PC attach rate on *Sanctuary of Sarras*, and net cash margin. |
| **Costs and sustainability** | **Exceptionally sustainable Polish AA unit economics.** Self-published on self-owned tabletop IP (zero external publisher royalty split, zero live-service server hosting burn) by ~50 Wrocław Unity developers over ~4 years (plausible Polish AA production cost roughly ~$5M–$12M, exact budget private) against ~$25M–$42M+ estimated net receipts—funding expansion to ~100 staff and standalone 2027 follow-up *A King Foretold* without external VC `[S01][S10][S11]`. |
| **Judgment** | **Breakout AA indie commercial triumph.** Demonstrates that a focused ~50-person European studio targeting an underserved single-player RPG subgenre (*Scrollslike*) with distinctive dark-fantasy atmosphere and generous post-launch support can clear 1M+ copies and ~$40M+ gross without AAA bloat. Evidence that could revise this judgment: audited Awaken Realms financial statements showing unexpectedly high console porting/marketing spend. |

### Economic explanation

*Tainted Grail: The Fall of Avalon* succeeded economically by inverting every mistake that crushed high-burn live-service peers like *Nightingale* (G218): (1) **vertical IP ownership** (converting a £4.94M tabletop fanbase into zero-royalty internal studio production in Wrocław, keeping burn low); (2) **targeting an unserved genre vacuum** (single-player first-person *Morrowind*/*Skyrim* RPGs, catching massive organic tailwind one month after *Oblivion Remastered*); (3) **zero cloud-server hosting OPEX** (pure offline single-player); and (4) **high-trust post-launch monetization**—combining 4 free DLC drops + Act 3 / 40 FPS repairs with one reasonably priced $14.99 expansion (*Sanctuary of Sarras*) to turn a bumpy 75-Metacritic launch into **86%–87% Very Positive Steam sentiment across 33,000+ reviews** and a self-funded studio doubling `[S03][S10][S11][S22]`.

---

## 12. Reception, player testimony, and enjoyment vs. abandonment (R12)

### Aggregate scores and named written editorial reviews
*Aggregate scores: **OpenCritic 77/100 ("Strong", ~59 reviews, ~71% recommend)**; **Metacritic ~75–78** (75 PS5) `[S13]`.*

1. **IGN — Will Borger (June 4, 2025 — `6/10`):** Praised ambitious scope, grim Arthurian atmosphere, and narrative choices; faulted uneven difficulty and *"a Holy Grail's worth of bugs"* `[S14]`.
2. **PC Gamer — Sam Desatoff (June 4, 2025 — `75/100`):** Praised bold *Scrollslike* world design, dark Arthurian spin, and solid PC stability; dinged clunky mechanics and gear balance `[S15]`.
3. **RPG Site — Bryan Vitale (July 9, 2025 — `7/10`):** Lauded bleak handcrafted open world and non-linear progression while penalizing rudimentary facial animations and rough early-access-feeling polish `[S16]`.
4. **DualShockers — Christian Bognar (May 22, 2025 — `8/10`):** Praised deep buildcraft, weighty combat, and classic Bethesda passion `[S17]`.
5. **RPGamer — Ezra Kinnell (May 27, 2025 — `3.5/5`):** Praised dark lore, strong characters, and atmospheric exploration tempered by technical roughness `[S18]`.
6. **GameGrin — Martin Heath (June 24, 2025 — `7.5/10`):** Highlighted compelling exploration and moody Arthurian storytelling despite rough edges `[S19]`.
7. **GamingTrend — Cassie Peterson (May/June 2025 — *"Great"*, ~80/100 aggregator; *Top Games of 2025*):** Praised familiar open-world discovery and grim Arthurian twist `[S20]`.
8. **Eurogamer (Robert Purchese, Jun 10, 2025), GamesRadar+ (Jordan Gerblick, May 28, 2025) & Rock Paper Shotgun (Edwin Evans-Thirlwell, May 23, 2025):** Unscored impressions/features linking its breakout momentum to *Oblivion Remastered* hunger and AA indie RPG enthusiasm while noting classic Unity RPG jank `[S21]`.

### Steam player testimony & enjoyment vs. abandonment (`App ID 1466060`)
- **Standing (Late 2026):** **Very Positive** — **~86% All-Language** across **33,000+ reviews** (~87% English across 20,750+ reviews; Recent ~85%); ***Sanctuary of Sarras*** DLC **~83% Very Positive** `[S22]`.
- **Why players stay hooked & return:** Authentic *Morrowind*/*Skyrim* handcrafted curiosity without level-scaled filler; genuinely tense nocturnal *Wyrdness* pacing; punchier dual-wield/parry combat than vanilla *Skyrim*; memorable campfire debates with King Arthur; and Questline's extraordinary 18-month free-DLC + Act 3 rebuild commitment inviting NG+ and unarmed-brawler runs `[S03][S04][S22]`.
- **Why players bounce or stop:** Rushed/sparse Act 3 at 1.0 launch (reworked in v1.1/v1.20), rough PS5 launch crashes/screen tearing, rudimentary facial models and stiff third-person animations, late-game build balance spikes, and unmet expectations from buyers hoping for co-op or deep base-farming `[S05][S08][S22]`.

---

## 13. Creation, modding, and R15 investigation (R15)

**R15 Applicability Gate: `YES` — Windows PC (Steam & GOG via developer-supplied Unity `mono` beta branch; zero modding on PlayStation 5 or Xbox Series X|S; assessed December 25, 2026).** *Tainted Grail: The Fall of Avalon* sustains an active PC community modding scene (**~358 mods on Nexus Mods**) explicitly accommodated by Questline's opt-in Unity `mono` branch, despite having **no official Creation Kit/SDK and no Steam Workshop** `[S23][S24]`.

### 1. Three-level creation distinction
- **Level 1 (in-game creative expression):** Buildcraft across 6 attributes, dual-wield combos, transmog (Patch v1.1), home decorating across purchasable estates, and the atmospheric in-game *Sketchbook* `[S03][S05]`.
- **Level 2 (configuration & presets):** ReShade visual presets, difficulty sliders, and INI/mod config files (e.g., *Custom Difficulty* tuning) `[S24]`.
- **Level 3 (runtime C# DLL injection — primarily PC `mono` branch, plus dual Mono/IL2CPP bridge loaders):** Community **BepInEx 5 / Harmony** plugins (plus dual-build loaders such as *FoA Universal Loader* and *Tainted Framework*) hooking Unity game classes to overhaul camera rigs, UI/stash logistics, map pins, balance, and experimental co-op/companion prototypes `[S23][S24]`.

### 2. Platform provides vs. creator supplies & modding taxonomy

| Platform / engine provides (Questline / Unity) | Creator / modder must supply |
| --- | --- |
| Default Unity **IL2CPP** build PLUS developer-maintained opt-in **`mono` beta branch** on Steam/GOG lowering DLL-modding friction `[S23]` | **BepInEx 5 / Harmony** C# plugin loader and community loader frameworks (*Avalon Mod Manager*, *FoA Universal Loader*, *Tainted Framework*) `[S24]` |
| Open-world RPG runtime & rapid 2025–2026 patch cadence | Manual loader installation (`winhttp.dll` placement), Nexus Mods hosting, curated collections (*Blood of the Old Gods*), and post-patch rebuilds `[S24][S25]` |
| Official accessibility third-person toggle & base UI | Camera overhauls (*True Third Person*, *TPCO*), UI/QoL (*Avalon Stash*, *Multi-Pin Map Notes*), balance tuners (*Custom Difficulty*), and experimental co-op prototypes `[S24]` |

- **Novice vs. expert workflow:** A **novice player** switches Steam/GOG to the `mono` beta branch, drops BepInEx 5 manually into the root directory (or installs a curated Nexus Collection such as ***Blood of the Old Gods***), and toggles mods via `Esc → Settings → MODS` (*Avalon Mod Manager*); an **expert modder** decompiles Unity managed assemblies (`Assembly-CSharp.dll`), writes C# Harmony transpilers/patches, and recompiles whenever Questline ships a major Unity update `[S23][S24][S25]`.

### 3. Representative community work (~358 mods on Nexus Mods)
- ***Avalon Mod Manager*** (**`Skye` / `therealskybro`**), ***FoA Universal Loader***, & ***Tainted Framework*** *(remaining loader handles unverified in retrieved excerpts)*: Core in-game configuration menu (`Esc → Settings → MODS`) and dependency layers unifying BepInEx plugins `[S24]`.
- ***True Third Person*** (**`Theb0yys`**) & ***TPCO*** *(handle unverified in retrieved excerpts)*: Community camera/animation overhauls repairing *Fall of Avalon*'s notoriously stiff official third-person camera toggle `[S24]`.
- ***Avalon Stash*** & ***Multi-Pin Map Notes*** *(also hosted on Nexus Mods as **Avalon Pinbook**, supporting both Mono and IL2CPP; author handles unverified in retrieved excerpts)*: Essential inventory/storage and world-navigation QoL utilities `[S24]`.
- ***Custom Difficulty*** *(author handle unverified in retrieved excerpts)*: Granular damage, Wyrdness, and loot tuning addressing late-game balance spikes `[S24]`.
- **Curated Collection — *Blood of the Old Gods*** (curated by **`Linapse`**): Bundled Nexus Mods modlist packaging camera, QoL, and visual fixes for returning 2026 players `[S25]`.
- **Experimental Co-op & Companion Frameworks:** Ambitious community proofs-of-concept testing multiplayer sync despite the game's strictly single-player codebase `[S24]`.

### 4. Concrete creation-to-play workflow, Vortex pitfall, Steam Deck & patch breakage (constructed from documented PC modding guides)
1. *Branch & loader setup (notorious Vortex failure case):* Opt into the **`mono` beta branch** in Steam (`Properties → Betas`) or GOG. Community install guides explicitly warn that **relying purely on Nexus's Vortex mod manager frequently fails to deploy BepInEx's `winhttp.dll` shim into the game's root folder properly**, requiring manual extraction of BepInEx 5 so plugins load cleanly; on **Steam Deck / Linux Proton**, players must additionally add launch option `WINEDLLOVERRIDES="winhttp=n,b" %command%` `[S24][S25]`.
2. *Authoring & local testing:* Modders reference the `mono` branch's `Assembly-CSharp.dll`, write Harmony prefix/postfix hooks in C#, compile `.dll` plugins into `BepInEx/plugins/`, and test live against local saves. Mod authors own plugin bug reports while Questline owns base `mono` and IL2CPP engine builds `[S23][S24]`.
3. *Distribution, Harmony conflicts, save-removal risk & patch breakage:* Mods distribute overwhelmingly through **Nexus Mods** (zero Steam Workshop). Two plugins injecting overlapping Harmony hooks onto identical camera, combat, or inventory methods collide unpredictably at runtime until load order is adjusted or compatibility patches are written, and **removing stash, inventory, or difficulty-state plugins mid-save can leave orphaned items or broken save flags** unless reverted cleanly. Furthermore, because Questline pushed aggressive major patches across 2025–2026 (*Sanctuary of Sarras* Dec 2025, v1.20 Mar 2026, *Merlin's Tomb* Apr 2026, v1.30 *Fists of Fury* Oct 2026), **internal C# class/method refactors routinely broke Harmony DLL plugins after major updates** until authors recompiled—demonstrating the fragility of binary-hook modding compared to versioned data schemas `[S03][S24]`.

### 5. Governance, permissions & platform boundaries
- **Informal studio goodwill without an official SDK:** Questline actively facilitates modding by keeping the `mono` beta branch synced on PC rather than locking players solely onto opaque IL2CPP builds, while imposing zero paid-mod restrictions `[S23]`.
- **Hard console wall:** PlayStation 5 and Xbox Series X|S run strictly sealed IL2CPP builds with zero mod support—leaving console players reliant on Questline's official v1.20/v1.30 patches `[S03][S23]`.
- **Community IP & safety norms:** Nexus Mods enforces standard anti-piracy/no-paywall policies and author-permission tags on redistributed assets and curated collections `[S24][S25]`.

### 6. Creator and platform incentives
- **Volunteer modders + Nexus Donation Points:** Creators supply camera fixes, stash tools, and balance mods unpaid (supported only by modest Nexus Mods Donation Points / voluntary Ko-fi or Patreon tips), driven by personal enjoyment and improving rough AA edges `[S24]`.
- **Studio benefit:** Maintaining a `mono` branch costs Questline minimal engineering overhead while letting passionate PC modders rapidly smooth third-person camera and QoL friction—boosting Steam retention and 86%–87% goodwill at almost zero studio burn `[S22][S23]`.

### 7. Creation ceiling & Open Legend boundary
- **Why DLL hooks hit a content ceiling:** Because modding relies on runtime C# `.dll` hooks with zero official world/quest editor, the ~358 mods overwhelmingly tweak camera, stash, and balance rather than authoring *Archolos*- or *Skyrim*-scale new continents or quests `[S24]`.
- **Open Legend boundary:** Proves that **an opt-in scripting/mono seam enables QoL fixes, whereas true authored-world longevity requires validated, data-driven content definitions** under [AGENTS.md#boundaries](../../../../AGENTS.md#boundaries) (untrusted data within trusted families; no arbitrary DLL/code execution) and [AGENTS.md#development-save-policy](../../../../AGENTS.md#development-save-policy) (current-format validation without legacy save shims during development).

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *Tainted Grail: Fall of Avalon* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Nocturnal world-shift (*Wyrdness*) fueling fast-travel (*Ethereal Cobwebs*)** | Tie convenience mechanics directly into meaningful risk/reward world ecology rather than giving away frictionless teleportation for free | Do not force tedious grinding if players lack clear shelter/escape routes during night hazards | [Survival](../../../../docs/worlds/base/survival.md) · [Player danger](../../../../docs/worlds/base/player-danger.md) · [Time](../../../../docs/worlds/base/time.md) |
| **Compact ~50-person handcrafted RPG beating AAA sprawl (1M+ sales)** | Validates dense, distinctive handcrafted worlds and adult/grounded tone over empty procedural square mileage | Never stretch a studio's scope into a thin, buggy Act 3 or short-change pre-launch QA/console optimization | [Landscape](../../../../docs/worlds/base/landscape.md) · [Playable openings](../../../../docs/worlds/base/playable-openings.md) |
| **Weight-reducing smithing & estate storage/workbench convenience alongside persistent gold sinks** | Make shelters and personal workshops tangibly improve expedition prep and gear weight tradeoffs (noting base-world carrying weight is currently unmodeled) without collapsing core economic sinks | Avoid misleading marketing expectations (such as implying crop-farming loops that do not exist) or opaque escalating upgrade fees that push players to mod them away | [Editable shelters](../../../../docs/worlds/base/editable-shelters.md) · [Camp containers](../../../../docs/worlds/base/camp-containers.md) · [First-playable survival](../../../../docs/worlds/base/first-playable-survival.md) · [Heat and materials (proposed DG20)](../../../../docs/worlds/base/heat-and-materials.md) |
| **Playable jail turning caught crime into narrative opportunity** | Treat capture, arrest, or social fallout as continuing playable scenes rather than dead-end reload screens | Keep companion presence grounded in real living world actors alongside any internal reflection | [Threat response options](../../../../docs/worlds/base/threat-response-options.md) · [Compelling characters](../../../../docs/projects/compelling-characters-feature-spec.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (Questline/Awaken Realms Wrocław, Krzysztof Piskorski, Unity IL2CPP + `mono`, Steam `1466060`, Mar 2023 EA → May 23, 2025 1.0 → *Sarras* Dec 2025 → v1.30 Oct 2026 → *A King Foretold* 2027, first-session vs. established play) |
| **R02** | §2 (6 attributes/skill trees, use-based proficiencies, dual-wield + parry/dash, King's Soul Slow Time, Wyrdness/Wyrdstalker/Cobwebs, 3 regions, housing/blacksmithing/jail, no crop farming) |
| **R03** | §3 (Wyrdness/Cobwebs, weight-reducing smithing & King's Soul, Gold estate sinks) |
| **R04** | §4 (20k–50k estate sinks, day/night tempo risk, death/jail/NG+ & free-DLC return loops, Act 3 balance fixes) |
| **R05** | §5 (6 constructed situations including nocturnal Cobweb hunt, weight-reducing smithing & estate/gold-sink tradeoff, playable jail, King Arthur bonfire debate, launch Act 3/PS5 failure, and third-person/DLL mod ceiling) |
| **R06** | §6 (single-player ~250+ NPCs, King Arthur internal voice cast, morally ambiguous factions) |
| **R07** | §7 (Beksiński dark fantasy art, Andrzej Janicki/Kamil Krupiński/Danheim soundtrack, combat feel vs stiff faces/PS5 launch bugs) |
| **R08** | §8 (explicit spoiler warning; 600 yrs post-Arthur, Fore-Dwellers, Red Death, failing Menhirs/Wyrdness, Kamelot/Dal Riata/Red Priests/Caradoc/Nimue, *Sarras*, branching endings) |
| **R09** | §9 (£4.94M board game → *Conquest* → ~50-to-100 dev *Fall of Avalon*, Świerkot GameDiscoverCo post-mortem, 2027 tighter scope) |
| **R10** | §10 (unmet *Scrollslike* market hole + May 2025 *Oblivion Remastered* tailwind, <1k EA → 25.6k 1.0 breakout) |
| **R11** | §11 (full 9-field October 13 Commercial Evidence Record + Economic explanation: 450k in 2 wks → **1M+ Jan 20, 2026**, ~$36.9M Gamalytic Steam base vs. $40M–$65M+ all-platform bounded gross, ~70/30 PC/console split) |
| **R12** | §12 (OpenCritic 77 / Metacritic 75–78; 8+ named written editorial reviews/impressions across IGN, PC Gamer, RPG Site, DualShockers, RPGamer, GameGrin, GamingTrend, Eurogamer, GamesRadar+, RPS + 33k Steam 86–87% sentiment & enjoyment/abandonment analysis) |
| **R13** | §14 (Open Legend transfer table mapped to existing owner docs) |
| **R14** | §15 (coverage map, reading routes, annotated source register `[S01]`–`[S25]`, retrieval boundary) |
| **R15** | §13 (complete 7-part affirmative `YES` PC `mono`-branch modding investigation — Vortex `winhttp.dll` & Steam Deck Proton setup, *Blood of the Old Gods*, concrete mods, patch breakage, console exclusion, Nexus incentives, `AGENTS.md` boundaries) |

### Reading routes
- **Fast route (5 minutes):** §1 (2025–2026 release & DLC run), §2 (Wyrdness/Cobwebs & Scrollslike craft), §5 (situations 1, 4, and 5), §11 (50-dev 1M-copy AA math), and §14 (Open Legend lessons).
- **AA production & scope study:** §§9–12 (Marcin Świerkot post-mortem, 1-week review-code lesson, and Act 3 scope discipline).
- **Lore & modding routes:** §8 (Arthurian spoilers) and §13 (Unity `mono` branch vs. DLL ceiling).

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary: External facts gathered via grounded web search summaries on December 25, 2026 without live client execution or direct out-of-sandbox page scraping. Verified outlets, authors, dates, App IDs, and domains are cited without fabricating URL slugs.*

- **[S01]** Steam Store (`steampowered.com`, App ID `1466060`), GOG (`gog.com`), PlayStation Store (`playstation.com`), Xbox Store (`xbox.com`), and *Gematsu* (`gematsu.com`): Questline / Awaken Realms Wrocław, Unity engine, Mar 30, 2023 EA ($29.99) → May 23, 2025 1.0 ($44.99 Standard / ~$54.99 Supporter Edition) across PC, PS5, and Xbox Series X|S.
- **[S02]** *Kickstarter* (`kickstarter.com`) & Awaken Realms (`awakenrealms.com`): December 2018 tabletop board game (£4,940,030 / 41,939 backers), universe co-creator Krzysztof Piskorski, CEO Marcin Świerkot, and May 2021 deckbuilder *Tainted Grail: Conquest*.
- **[S03]** Official *Tainted Grail: The Fall of Avalon* Patch Notes & Announcements (`steampowered.com`, `gamespress.com`, `ign.com`, `rpgsite.net`, Sep 2025 – Dec 2026): Patch v1.1 (Sep 9, 2025 — NG+/transmog), Free DLC #1 (Dec 8, 2025), ***Sanctuary of Sarras*** ($14.99, Dec 15, 2025), Patch v1.20 (Mar 3, 2026 — Act 3 overhaul & 40 FPS console mode), *Merlin's Tomb* (Apr 2, 2026), Patch v1.30 *Fists of Fury* (Oct 1, 2026), and Dec 2026 *Tuathan Bonus Content* + Spring 2027 standalone ***A King Foretold*** ($29.99) reveal.
- **[S04]** *Fextralife* (`fextralife.com`) & *Tainted Grail* Wiki (`fandom.com`): 6 core attributes, bonfire skill trees, use-based proficiencies, dual-wield/parry/dash combat, King's Soul Slow Time, nocturnal Wyrdness/Wyrdstalker/Menhirs/Bonfires/Ethereal Cobwebs loop, and 3 handcrafted Acts (*Horns of the South*, *Cuanacht*, *Forlorn Swords*).
- **[S05]** *Sportskeeda* (`sportskeeda.com`), *MapGenie* (`mapgenie.io`), and community guides (`steamcommunity.com`, `reddit.com`): estate purchase prices (Alisa's seaside mansion near Red Holm ~500g / 300g haggled, Village Wooden Villa 20,000g, Cuanacht 50,000g, free Firket's Home), escalating workbench upgrade/Titanium Ore weight-reduction fees persisting identically at town and home benches, Sketchbook, Fishing, witnessed crime bounties/holding cells & Cuanacht prison side-quests (Berach / Flann), and verification that no full crop-farming loop exists.
- **[S06]** *Squawk Voices* (`squawkvoices.com`) & narrative lore guides (`sportskeeda.com`, `fandom.com`): voice cast (Phillip Sacramento as King Arthur, Andrew Latheron, Erik Ransom, Zach Lazar Hoffman), Fore-Dwellers/Red Death/Kamelot/Dal Riata/Red Priests/Caradoc/Nimue lore, and multiple *Charred Conclave* endings (incl. *Weaver's Sanctum* Life Spindle secret ending).
- **[S07]** *ArtStation* (`artstation.com`) & OST credits (`youtube.com`, `steampowered.com`): Zdzisław Beksiński dark-fantasy visual influence; soundtrack composers **Andrzej Janicki**, **Kamil Krupiński**, and **Danheim** (*Ymir*).
- **[S08]** *RPG Site* (`rpgsite.net`) & console technical impressions (`steamcommunity.com`, May–Jun 2025): launch PS5 stability issues, foliage screen tearing, inventory/autosave crashes, and stiff third-person animations prior to v1.1/v1.20 patches.
- **[S09]** *Wikipedia* (`wikipedia.org`, *Tainted Grail: The Fall of Avalon*): series lineage and release chronology overview.
- **[S10]** *GameDiscoverCo* (`gamediscover.co`): Marcin Świerkot candid 1.0 post-mortem covering unmet *Scrollslike* market demand, *Oblivion Remastered* tailwind, ~70% PC / ~30% console early split, 1-week press review-code lesson, and tighter 20–25h scoping on *A King Foretold*.
- **[S11]** *Wolf's Gaming Blog* (Jun 7, 2025 — 450k+ in 2 weeks), *Gematsu*, *RPG Site*, and *GamingBolt* (Jan 20, 2026): official **1,000,000+ copies sold** milestone across PC, PS5, and Xbox Series X|S, and Questline growth from ~50 launch devs toward ~100 staff by late 2026.
- **[S12]** *SteamDB* (`steamdb.info`), *SteamCharts* (`steamcharts.com`), *Gamalytic* (`gamalytic.com`), and *PlayTracker*: **25,656** all-time SteamDB peak CCU (May 26, 2025; SteamCharts 25,568); late-2026 third-party Steam base estimates (~1.27M–1.3M Gamalytic / $27.2M–$46.7M band, base $36.9M; ~1.46M PlayTracker).
- **[S13]** *OpenCritic* (`opencritic.com`: **77/100 "Strong"**, ~59 reviews, ~71% recommend) and *Metacritic* (`metacritic.com`: ~75–78; 75 PS5).
- **[S14]** Will Borger, *IGN*, *Tainted Grail: The Fall of Avalon Review* (June 4, 2025, **6/10**, `ign.com`): *"a Holy Grail's worth of bugs."*
- **[S15]** Sam Desatoff, *PC Gamer*, *Tainted Grail: The Fall of Avalon review* (June 4, 2025, **75/100**, `pcgamer.com`).
- **[S16]** Bryan Vitale, *RPG Site*, *Tainted Grail: The Fall of Avalon Review* (July 9, 2025, **7/10**, `rpgsite.net`).
- **[S17]** Christian Bognar, *DualShockers*, *Tainted Grail: The Fall of Avalon Review* (May 22, 2025, **8/10**, `dualshockers.com`).
- **[S18]** Ezra Kinnell, *RPGamer*, *Tainted Grail: The Fall of Avalon Review* (May 27, 2025, **3.5/5**, `rpgamer.com`).
- **[S19]** Martin Heath, *GameGrin*, *Tainted Grail: The Fall of Avalon Review* (June 24, 2025, **7.5/10**, `gamegrin.com`).
- **[S20]** Cassie Peterson, *GamingTrend*, *Tainted Grail: The Fall of Avalon Review* (May/June 2025, *"Great"*, *Top Games of 2025*, `gamingtrend.com`).
- **[S21]** Robert Purchese (*Eurogamer*, Jun 10, 2025), Jordan Gerblick (*GamesRadar+*, May 28, 2025), and Edwin Evans-Thirlwell (*Rock Paper Shotgun*, May 23, 2025): unscored launch impressions/features contextualizing *Fall of Avalon*'s AA *Scrollslike* breakout.
- **[S22]** Steam Store (`steampowered.com`, App ID `1466060`, late 2026): **33,000+ total reviews (~86% All-Language / ~87% English Very Positive)** and *Sanctuary of Sarras* DLC **~83% Very Positive**.
- **[S23]** Official Questline / Steam Community beta-branch announcements (`steamcommunity.com`): developer-maintained opt-in Unity **`mono` beta branch** on Steam and GOG (alongside default IL2CPP) enabling PC modding; zero official SDK/Workshop and zero console modding.
- **[S24]** *Nexus Mods* (`nexusmods.com`, *Tainted Grail: The Fall of Avalon*): ~358 PC mods including *Avalon Mod Manager*, *FoA Universal Loader*, *Tainted Framework*, *True Third Person*, *TPCO*, *Avalon Stash*, *Multi-Pin Map Notes*, *Custom Difficulty*, experimental co-op/companion mods, and post-patch Harmony DLL breakage notes.
- **[S25]** *Nexus Mods* Collections & Steam Community Linux/Deck modding guides (`nexusmods.com`, `steamcommunity.com`): curated collection ***Blood of the Old Gods***, manual BepInEx `winhttp.dll` installation troubleshooting around Vortex deployment bugs, and Steam Deck Proton override `WINEDLLOVERRIDES="winhttp=n,b" %command%`.
