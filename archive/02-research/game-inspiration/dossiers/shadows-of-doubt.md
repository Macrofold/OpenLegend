# Shadows of Doubt — full-game research dossier (G159)

**Scope:** ColePowered Games and Fireshine Games' procedural noir detective immersive sim (*Shadows of Doubt*, Steam App `986130`, PC/PS5/Xbox Series X|S), covering Early Access (April 24, 2023), version 1.0 + console launch (September 26, 2024), 2025–2026 updates through Update 41.04 (January 12, 2026 Steam Workshop & DDS editor) and the late-2026 `v42.xx` stability series. **Preservation note:** This full R01–R15 pass **explicitly preserves** the entire earlier October 14, 2026 topic-only NPC/simulation study of Cole Jefferies' September 15, 2018 prototype devblog (`[SD1]`, §14 below) rather than discarding it, contrasting the 2018 police-department prototype directly against the shipped solo-investigator game. **Research date:** December 25, 2026. **Current pass:** Full R01–R15 + [October 13 economics, enjoyment, lore and creation amendment](../research-economics-engagement-and-creation.md); tracked in the [December 25 scoped ledger](../research-progress-openlegend-adjacent-2026-12-25.md). No firsthand gameplay, source-code audit, or private financial disclosure is claimed.

*Shadows of Doubt* is one of the most illuminating case studies in modern gaming for **simulated citizens whose ordinary daily routines become physical, inspectable evidence**. Every one of the 300–700 residents in a procedural noir city holds an apartment, workplace, daily routine, HEXACO personality traits, relationships, passcodes, fingerprints, footprints, receipts, V-mails, and line-of-sight witness memories—and every room in every high-rise is enterable. Equally critical for Open Legend are its **brutal engineering and pacing lessons**: backward-generated procedural cases periodically deadlock or break; 300–700 continuous Unity HDRP agents strain CPUs and bloat saves; a rushed September 2024 1.0 launch and troubled console ports sparked heavy backlash; and once players decode the forensic grammar (CCTV → prints → City Hall Cruncher), thin social/conversational depth creates mid-game procedural fatigue.

This is desk research and design analysis, not a hands-on playtest or accepted Open Legend contract. Worked situations in §5 are explicitly constructed from documented rules. Narrative/setting lore spoilers appear in §8.

---

## 1. Identity, version boundaries, and player promise (R01)

- **Developer & publisher:** Developed by **ColePowered Games** (UK studio led by **Cole Jefferies**, previously solo developer of *Concrete Jungle*; ~5-person core team during EA) and published by **Fireshine Games** (formerly Sold Out Sales & Marketing). Built in **Unity** (High Definition Render Pipeline — HDRP; IL2CPP x64 on PC). [S01][S02][S14][S16][S27]
- **Platforms & parity limits:** Windows PC (`Steam App ID 986130`), **PlayStation 5**, and **Xbox Series X|S** (digital + late-2024 physical disc editions). Console versions lock city generation to **Medium** size (12 blocks / ~350–450 citizens) for memory/performance limits and omit PC modding and Twitch integration. [S01][S14][S15][S17]
- **Release chronology (2023–2026):**
  - **April 24, 2023 (Steam Early Access, $19.99 USD):** Core procedural noir city, tutorial case, serial murders, side jobs, Sync Disks, apartments. [S01][S16]
  - **September 25, 2023 (*Cheats and Liars*):** Grand Hotel luxury high-rise, infidelity cases, lost-and-found jobs, citizen accusations, and item hand-offs. [S03][S04]
  - **April 10, 2024 (*Sharpshooter*):** Sniper killer archetype (ballistic trajectories, sniper nests), industrial/shanty/echelon building variants, Social Credit perks. [S03]
  - **September 26, 2024 (Version 1.0 *Missing Persons* + PS5/Xbox launch, price raised to $24.99 USD):** Kidnapping/missing-persons cases with captive basement/ground-floor dens, killer cover-up jobs, laboratory businesses, and umbrella. [S01][S03][S06][S16]
  - **December 2024 (DevBlog #42 *"Looking Forwards"*) → April 29, 2025 (Spring *"Off-Duty"* Update):** Addressed post-1.0 bug/console turbulence; shifted away from risky sweeping structural overhauls toward stability plus targeted free content (Easter-egg side hustle, card games, smoking, cruncher QoL). [S07][S08]
  - **September 18–19, 2025 (*Modifiers* Update 41.02 — PC/PS5/Xbox):** Added **9 game-altering modifiers** (*Ironman*, *Permadeath*, *Snail Nemesis*, *Rat Detective* [shrinking player to ~10–20 cm with wall/ceiling climbing], *Fame & Fortune*, *Film Noir* B&W filter, *House Arrest*, *Short-Sighted*, *Gambling Debt*), full keybind rewrite, and save-on-exit prompts. [S09]
  - **January 12, 2026 (Steam Workshop Update 41.04) & Late-2026 `v42.xx` (through `v42.05`, live cross-platform Nov 26, 2026):** Added official **Steam Workshop** + local mod menu, expanded **DDS editor** (custom conversations, V-mails, newspapers, basic side quests, item/book/decor tweaks), toggles to disable specific recurring case types, and fixes for texture/reload memory leaks, kidnapper/murderer state stalls, and fast-forward phone loops. **No paid DLC and no sequel announced** as of late 2026. [S07][S10][S11]
- **The player promise:** Be a broke, unemployed ex-cop turned freelance private investigator in a rain-soaked alternate-1979 hyper-corporate voxel-noir city where *every single citizen has a real life and every building is enterable*. Take murder, sniper, kidnapping, and espionage cases; pick locks, crawl vents, scrub CCTV, scan fingerprints, trace payphone logs, bribe neighbors, pin clues with red string onto a corkboard, and climb **Social Credit** to retire to the mythical suburb of **The Fields**. [S18][S20][S23]
- **First session vs. established play:**
  - *First session:* Playing the scripted onboarding case ***The Dead of Night*** (phone call + note under the door → discovering a murder → escaping Enforcers via air ducts → learning prints, Crunchers, and case submission), then entering the infinite procedural city broke and homeless. [S18]
  - *Established play:* Purchasing and decorating a private apartment (Social Credit L2) that unlocks fast travel (L3–L4) and debuff cleansing (L6/L11); installing Sync Disk bio-implants; unlocking legal crime-scene entry (L7) and restricted Echelon access (L8); juggling procedural murder/kidnapping/sniper cases and shady side hustles until retiring at the chosen Social Credit cap (L3–L12). [S19][S21]

---

## 2. Player actions and major mechanics (R02)

### Procedural city architecture and enterable interiors

- **Spatial hierarchy & Floorplan Tool:** `City > District > Block > Building > Floor > Address > Room > Tile`. Rather than noisy meaningless interiors, Jefferies built a custom **Floorplan Tool** (zoning templates + algorithmic room subdivision) so every skyscraper floor holds realistic apartments, offices, bathrooms, ventilation ducts, CCTV control rooms, and utility closets. [S12]
- **City sizes & vertical class strata:** Vanilla sizes span **Small** (3×3, 9 blocks, ~300–350 citizens), **Medium** (4×3, 12 blocks, ~350–450 citizens — console lock), **Large** (4×4, 16 blocks, ~450–550 citizens), and **Very Large** (5×4, 20 blocks, ~550–700 citizens), customizable via the PC City Editor (seeds, tile swaps/rotations). Cities stratify vertically from flooded subterranean **The Fathoms** (cheap slums, illicit dens) through mid-tier **The Myriads** up to heavily guarded **Echelon Zones** (wealthy elite penthouses with trespass alarms, cameras, and security gates). [S06][S13][S14][S18]

### Citizen simulation and investigative grammar

- **Persistent individual data trails:** Every citizen holds a persistent name, home, job, daily routine (waking, coffee, work shift, dining/bars, groceries, sleep), relationship graph (partners, coworkers, friends, enemies), **HEXACO personality traits**, passcodes, alphabetized **fingerprints** (`A, B, C...`), shoe/footprints, blood type, medical/bank records, V-mails, phone routing logs, and store purchase receipts. [S12][S20][S21]
- **Case families:**
  - *Serial Murders (Close-Range):* Procedural culprit, motive (corporate sabotage, love triangles, debt, cult/ritual), weapon (purchased from black market or workplace), and calling cards. [S12][S20][S21]
  - *Sharpshooter / Sniper Murders (Apr 2024):* Long-range window shots solved via bullet-trajectory sightlines, sniper nests, and ballistic clues. [S03][S21]
  - *Poisonings & Kidnappings / Missing Persons (1.0):* Ransom notes and captive victims hidden in pre-spawned vacant `-1` basement or ground-floor illegal dens; solvable by staking out ransom dead-drops, tailing suspects, or sweeping basements. [S06][S21]
  - *Procedural Side Jobs:* Arrests, Infidelity, Lost/Stolen Items, Corporate Espionage/Secret Documents, Photography, Vandalism, and lucrative **Murder Cover-ups** (active killers hiring you to dispose of evidence). [S03][S21]
- **Case Board & Resolution Form:** Players pin citizen profiles, receipts, photos, and notes onto a diegetic **Case Board** connected by red string, then submit an official **Resolution Form** (perpetrator, address, murder weapon, evidence/motive) at City Hall or an apartment Case Tray to collect Crows and Social Credit. [S20]

### Stealth, infiltration, strict non-lethal combat, and survival

- **Immersive-sim entry routes:** Pick locks, pry doors with crowbars, hack keypads/safes/Crunchers with Codebreakers, unscrew lightbulbs, cut building breaker boxes, crawl air ducts, trace calls at basement phone routing boxes, check CCTV terminals, or bribe citizens (~50+ Crows) for guest entry or witness sightings. [S18][S19][S20][S22]
- **Strict Non-Lethal Player Rule:** **The player cannot fire guns or permanently kill any NPC.** Equipping a firearm holds it backward strictly as a blunt melee club; swords, katanas, and truncheons only knock NPCs unconscious (they recover and wake up). Conversely, armed citizens and Enforcers *can* shoot and incapacitate the player. [S21]
- **Bodily statuses & medical bills:** Tracks **Cold** (rain/vents → HP drain), **Stink** (trash/sewers), **Tired**, **Bleeding**, **Broken Legs**, and **Poisoned/Sick**, remedied via coffee, burgers, donuts, alcohol, sleep, bandages, insulin injectors, inhalers, antibiotics, or home cleansing perks. Being knocked out sends the player to the hospital with steep medical bills (sometimes thousands of Crows, risking warrants if unpaid). [S19][S22]
- **Explicit mechanical absences:** **No official multiplayer/co-op** (PC community mod *Doubt Together* only), **no player-drivable vehicles** (ambient street traffic only), **no lethal player firearms**, **no VR**, **no authored multi-case story campaign** beyond the tutorial, and **no paid DLC**. [S07][S18][S21][S28]

---

## 3. Items, entities, and composition (R03)

- **Detective gadgets:** Permanent **Print Scanner** (fingerprints → sequential alphabetized profiles `A, B...`; footprints → shoe size); consumable **Lockpicks** and **Handcuffs** (~2-hour restraint forcing cooperative questioning); **Codebreakers** (hacking Crunchers/safes); **Bloodhound Tracker** (planted on citizens for live map tracking); **Camera**, Flashlight, Crowbar, Smoke/Incapacitator Grenades, Ballistic Armor, Umbrella (1.0), and Cards/Cigarettes (Spring 2025). [S08][S19][S20]
- **Sync Disks (bio-augmentation implants):** Installed at **Sync Clinics** and upgraded via sync vials across branches including **Beauty** (*Allure* store/vending discounts; *Charm* higher chance citizens freely provide info without bribes), **Constitution** (cold/stink/fatigue immunity, extra inventory slots), **Physique / Vigor / Frame** (*Physique* max HP; *Vigor* — *Stability* zero fall damage and *Power* one-hit door barging; *Frame* — *Statuesque*/*Compact* physical height), **Ambassador Scheme** (passive Cruncher data-mining income), and **Spartan Insurance** (cuts hospital bills and limits stolen-item confiscation). [S19]
- **Diegetic currency utility:** **Crows (`cr`)** function both as money and as physical stealth pebbles—tossing a coin creates noise distractions to lure guards or tenants away from desks. [S22]

---

## 4. Progression, fictional economy, time, and replay loops (R04)

### Fictional economy as gameplay

- **Earning & spending Crows (`cr`):** Income arrives from closing main cases, completing notice-board side jobs (corporate theft, arrests, killer cover-ups), fencing stolen valuables at **Pawn Shops**, and Sync Disk passive schemes. Sinks cover gadgets (Bloodhounds, Codebreakers, Handcuffs), Sync Disks/vials, food/medicine, **Bribes** (~50 cr baseline scaling higher for reluctant targets), steep hospital bills/fines, and **Apartments & Furniture** (from cheap Fathoms studio rooms up to luxury Echelon penthouses). [S19][S22]
- **Social Credit Ladder (Levels 1–12):** Rather than raw combat XP, Social Credit unlocks real civic privileges and convenience: L2 buy apartments (also activates street muggers!), L3–L4 fast travel to/from home, L5 loiter free in diners/bars, L6/L11 home debuff cleansing, L7 legal Enforcer crime-scene entry, L8 legal Echelon entry, L9–L10 extended trespass grace and higher citizen trust, L12 reduced public alarm. [S19]
- **Separation from monetization:** Pure buy-to-play ($19.99 EA → $24.99 at 1.0, down to ~$12.49 in sales) with **zero microtransactions, zero battle passes, and zero paid DLC**. [S07][S15][S16]

### Time, loss, rebuilding, and return loops

- **Run boundary & retirement:** Campaign length sets the Social Credit retirement threshold (*Very Short* L3 → *Normal* L8 → *Very Long* L12); filing retirement paperwork surrenders all wealth to "retire to The Fields," ending the run cleanly. Optional September 2025 **Modifiers** (*Ironman* [restricts the character to a single save slot, deleting it permanently on death only when paired with *Permadeath*], *Permadeath* [disables hospital revives; alone it ends the run on death and forces reloading a prior save, and combined with *Ironman* permanently deletes the save], *Snail Nemesis*, *Rat Detective*, *Gambling Debt*, *House Arrest*) inject high-stakes replay loops without altering vanilla defaults. [S09][S19][S23]
- **Why players return vs. stop:** Early procedural cases feel electric—every break-in and clue chain produces wild stories. Mid-to-late-game fatigue sets in once players master the universal forensic shortcut (check CCTV + black-market ledger + City Hall Cruncher) and realize conversations/motives stay thin compared to physical paperwork, or when a broken procedural clue softlocks a long investigation. [S11][S24][S26]

---

## 5. Worked interactions and concrete situations (R05)

*All seven situations below are explicitly constructed from documented shipped rules (1.0–2026 builds)—they are not firsthand play logs, and are distinct from the preserved 2018-prototype hypothetical in §14.*

1. **Cross-referencing a receipt, fingerprint, and workplace schedule**
   - *Intention:* Identify an unknown killer without tripping Enforcer crime-scene security.
   - *Conditions:* Murder in a Myriads apartment; Enforcers guarding the front door (Social Credit below L7); crumpled diner receipt and knife beside the body.
   - *Actions:* Crawl through an adjacent hallway air vent into the bathroom, scan fingerprints on the knife (`Type G`), pocket the receipt timestamp, escape via the vent, visit the diner's CCTV security room, match the timestamp to a face, and query the City Hall Cruncher.
   - *Interaction:* Physical stealth architecture (vents) + forensic IDs (prints) + persistent citizen consumer trails (receipts + CCTV) + civic databases let the player assemble proof through genuine deduction without quest markers.
   - *Result → Next decision:* Track the suspect to their office shift, cuff them, verify matching prints, and submit the Resolution Form.
   - *Limitation/counterexample:* Once mastered, repeating "CCTV → Cruncher → arrest" can feel formulaic across later cases. [S18][S20][S24]

2. **Solving a Sharpshooter murder via bullet trajectory (Apr 2024+)**
   - *Intention:* Find a sniper who killed a victim through a high-rise window with zero close-range fingerprints at the apartment.
   - *Conditions:* Shattered apartment window, entry/exit angle across a rainy street canyon, multiple opposing skyscrapers.
   - *Actions:* Align sightlines backward from the bullet hole through the broken pane to the opposing building's floor, break into matching apartments on that elevation, locate shell casings and a sniper rifle, and cross-check tenant V-mails.
   - *Interaction:* 3D city geometry and interior enterability turn spatial sightlines themselves into a forensic tool.
   - *Result → Next decision:* Handcuff the assassin and seize the murder weapon for full Resolution Form bonus.
   - *Limitation/counterexample:* Severe procedural trajectory quirks or clipping angles occasionally make sightline estimation ambiguous in cramped alleys. [S03][S21]

3. **Tracing a Missing Persons kidnapping to a Fathoms den (1.0+)**
   - *Intention:* Rescue a kidnapped citizen alive before the ransom loop expires.
   - *Conditions:* Ransom note found in victim's apartment naming a dead-drop location; hidden captive den spawned on a `-1` basement/ground floor.
   - *Actions:* Either plant a **Bloodhound Tracker** on the suspect retrieving the ransom drop and tail them back, OR sweep Fathoms basement doors looking for hidden illegal medical/tape rooms, pick the lock, untie the captive, and question them.
   - *Interaction:* Combines physical surveillance gadgets (Bloodhound) with urban spatial knowledge (Fathoms basement architecture).
   - *Result → Next decision:* Victim identifies or narrows the abductor, yielding a high payout.
   - *Limitation/counterexample:* Patch `v42.xx` notes explicitly documented kidnapper/murderer state stalls and dead-end triggers that occasionally broke missing-persons flows. [S06][S11][S20]

4. **Sneaking into a restricted Echelon penthouse below Social Credit L8**
   - *Intention:* Steal a secret corporate document for a high-paying espionage side job inside a high-security upper floor.
   - *Conditions:* Player at Social Credit L4 (trespassing on Echelon floors triggers alarms and armed guards); heavy rain outside (Cold debuff risk).
   - *Actions:* Cut power at the floor breaker box to disable security cameras, pick the door lock, toss a **Crow coin** to lure a tenant into the hallway, hack the office Cruncher with a Codebreaker, grab the envelope, and flee before alarms reset.
   - *Interaction:* Socioeconomic zoning (Echelon security) + electrical infrastructure (breakers/CCTV) + sound distraction (coins) + Sync Disk perks (*Constitution* cold immunity or *Vigor*/*Stability* zero fall damage for window escapes) create classic immersive-sim improvisation.
   - *Result → Next decision:* Deliver document for Crows; fence spare valuables at a Pawn Shop to buy an apartment.
   - *Limitation/counterexample:* Getting shot by Enforcers results in a huge hospital bill that wipes out the side job's profit unless mitigated by *Spartan Insurance*. [S18][S19][S22]

5. **Non-lethal melee escape and hospital-bill consequences**
   - *Intention:* Subdue an armed killer caught red-handed inside their apartment.
   - *Conditions:* Suspect draws a pistol; player carries a found firearm and handcuffs.
   - *Actions:* Because the player **cannot fire guns**, sprint behind cover, bash the suspect unconscious with a blunt pistol-whip/truncheon, apply **Handcuffs** (~2-hour restraint), and question them once they wake up.
   - *Interaction:* The hard non-lethal rule prevents turning noir detective work into a shooter, forcing stealth, gadgets (incapacitator grenades), or improvised brawling.
   - *Result → Next decision:* Extract confession/prints and file paperwork before restraints expire.
   - *Limitation/counterexample:* Clunky melee hitboxes or Enforcers trapping the player inside a narrow doorway can turn a clean arrest into an instant KO and a multi-thousand-Crow hospital bill. [S11][S21][S22]

6. **Playing with the *Rat Detective* + *Ironman* + *Permadeath* modifiers (Sept 2025)**
   - *Intention:* Replay the sandbox with radically altered traversal and irreversible stakes.
   - *Conditions:* Update 41.02 enabled with *Rat Detective* (~10–20 cm height, wall/ceiling climbing) alongside both ***Ironman*** (single save slot) and ***Permadeath*** (disables hospital revives—together permanently deleting the save on death, whereas *Ironman* alone still allows hospital revives and *Permadeath* alone allows reloading an earlier save).
   - *Actions:* Climb straight up vertical walls and across ceilings above clueless citizens to peer over shoulders at keypad passcodes and slip through tiny gaps, knowing one Enforcer bullet ends the entire city save permanently.
   - *Interaction:* Modifiers repurpose the exact same simulated physical city into a completely different spatial stealth puzzle.
   - *Result → Next decision:* Revives veteran replayability after mastering vanilla Cruncher shortcuts.
   - *Limitation/counterexample:* Exotic scale modifiers heighten Unity physics/clipping risks near tight geometry. [S09][S24]

7. **Procedural softlock & witness/AI failure cascade (counterexample)**
   - *Intention:* Close a complex third-week murder case in a Very Large (5×4, ~650-citizen) city.
   - *Conditions:* Long-running save with accumulated world-history logs; missing City Hall Control Room or NPC stuck looping at a ringing payphone during fast-forward.
   - *Actions:* Follow every witness lead, only to hit contradictory sightings, stalled killer state transitions, heavy CPU frame hitching, and an unreachable or unspawned evidence node.
   - *Interaction:* Demonstrates the core hazard of unconstrained procedural dependency graphs: one broken physical/AI link can invalidate hours of player deduction with zero visual indication of whether the player missed a clue or hit a bug.
   - *Result → Next decision:* Abandon the case, install community fixes (*TheControlRoomFix*), or toggle off buggy case types (`v42.xx`). [S10][S11][S24][S27]

---

## 6. People, AI, social systems, and multiplayer (R06)

- **Shipped AI strength & real limits:** Hundreds of persistent residents execute continuous work, coffee, dining, bar, shopping, and sleep routines shaped by HEXACO personality traits, leaving physical receipts, phone logs, V-mails, CCTV frames, and witness sightings. Yet shipped play also exposes real simulation seams: **pathfinding gridlocks, stuck phone-answering loops during time acceleration, Enforcer doorway trapping, witness memory contradictions, heavy CPU hitching, and thin conversational depth** (dialogue relies primarily on structured questioning templates—asking for name, prints, sightings, or bribes—rather than rich unscripted conversation). [S11][S12][S20][S24]
- **Multiplayer boundary:** Strictly single-player officially; however, PC modders built ***Doubt Together*** (2–4 player synchronized Steam/LAN co-op syncing cases, case boards, NPC positions, time, and doors), proving strong player appetite for cooperative detective sandboxes. [S28]

---

## 7. Art, audio, interface, and feel (R07)

- **Voxel-noir mood:** Unity HDRP transforms chunky low-res voxels into evocative rain-slicked cyber-noir—glowing neon storefronts, harsh desk lamps cutting through smoke, claustrophobic tile hallways, wet streets, and tactile physical props (unscrewed bulbs, crumpled receipts, swinging doors). [S14][S18][S24]
- **Soundscape:** Moody dark-synth/electronic neo-noir score and atmospheric foley by **Nick Dymond**, paired with diegetic apartment radios and diner jukeboxes. [S14]
- **Interface & platform ergonomics:** The **Case Board** with pinned photos and red string is widely celebrated as an iconic, tactile deduction interface on mouse-and-keyboard PC. On PS5 and Xbox Series X|S, however, critics (*CGMagazine*, *Games Freezer*) heavily panned clumsy controller cursor navigation across the Case Board and Crunchers alongside severe launch framerate/pop-in problems. [S20][S25][S34][S35]

---

## 8. Story, narrative, and deep lore (R08 — Setting & Thematic Spoilers)

*Warning: Setting lore and ending-satire spoilers below.*

- **Alternate-history divergence (1610 → 1979):** History splits in **1610** when King Henry IV of France survives assassination, accelerating industrialization into a massive Anglo-French "Bourbon" Empire. That empire collapses after the devastating, radioactive **Mustard War (1891–1901)**, giving birth to the **United Atlantic States (UAS)**, which enshrines radical corporate personhood into law. [S23]
- **The Starch Kola Corporate State:** The oldest and mightiest megacorporation, **Starch Kola**, was literally **elected President of the UAS in 1965**, dissolving public police departments into privatized **Starch Kola Enforcers** (leaving former public detectives—like the player—unemployed freelance PIs scraping for Social Credit). [S23]
- **Isolated City Islands & The Fields:** Hyper-industrial pollution, Mustard War fallout, and catastrophic sea-level rise confine humanity onto cramped, smog-choked **city islands** surrounded by toxic oceans. Citizens toil to climb **Social Credit** in hopes of qualifying for **The Fields**—a corporate-advertised green suburban paradise requiring retirees to surrender all worldly wealth. Dark satirical subtext across newspapers, dialogue, and world details strongly implies The Fields is a corporate myth or sinister one-way disposal of unproductive citizens. [S23]
- **How lore connects to play:** The Starch Kola dystopia directly explains every gameplay rule—why you are a broke freelance detective instead of an official cop (L7 Enforcer access must be earned!), why city blocks are vertically stacked islands (Fathoms → Myriads → Echelons), why Sync Disk bio-capitalism runs on clinics and insurance, and why retirement ends your run by stripping your assets. [S19][S23]

---

## 9. Production and development (R09)

- **Origin & team scale:** Started ~2018 as a solo passion project by UK developer **Cole Jefferies** (*Concrete Jungle*)—originally conceived as a police-department management sim (`[SD1]`) before pivoting into a first-person immersive-sim detective sandbox. Grew to a **~5-person core team** at **ColePowered Games** with audio by Nick Dymond and publishing by **Fireshine Games**. [SD1][S02][S14]
- **The September 2024 1.0 rush & recovery:** Launching 1.0 simultaneously with PS5 and Xbox Series X|S ports exposed brutal memory/performance debt and felt premature to EA veterans expecting broader feature expansions beyond kidnapping cases and an umbrella. After mixed launch backlash and DevBlog #42 (Dec 2024), ColePowered candidly recalibrated: rather than destabilizing the fragile procedural simulation with huge new systems or paid DLC, the studio delivered free, modular 2025–2026 updates (Spring Off-Duty, 9 Modifiers, Steam Workshop + DDS editor, and `v42.xx` bug/leak fixes). [S05][S07][S08][S09][S10][S11]

---

## 10. Marketing, distribution, promotion, and virality (R10)

- **Emergent story clips & demos:** Pre-launch Steam Next Fest demos, transparent engineering devblogs (like DevBlog 8), and viral YouTube/Twitch showcases of absurd noir scrapes ("breaking into a suspect's vent, stealing their diary, throwing a coin, and leaping out an 8th-floor window") created strong organic word-of-mouth for a 5-person team. [S02][S16][S24]
- **Multi-platform expansion:** Digital PC Steam + PS5 + Xbox Series X|S launches plus late-2024 **retail physical PS5/Xbox Series X disc editions** via Fireshine Games broadened reach beyond core PC immersive-sim fans—though troubled console launch quality hurt word-of-mouth on PlayStation/Xbox. [S01][S17][S25]

---

## 11. Commercial and participation context (R11)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *Shadows of Doubt* base game on PC Steam (`App ID 986130`), plus PS5 and Xbox Series X\|S digital and late-2024 physical editions. Zero paid DLC. |
| **Measurement period** | EA launch week (April 2023) through late-2026 third-party tracker snapshots (~3.5+ years cumulative PC). |
| **Metric and currency** | Estimated paid Steam units and gross Steam consumer revenue (USD); Steam concurrent player counts; Steam review counts. **No official publisher lifetime unit/revenue press release was located.** |
| **Reported results** | Steam concurrent peak **3,562** (April 2023 EA), **>2,200** (Sept 2024 1.0), sustained **~150–250 daily concurrent**; **~18,000+ Steam reviews** (~80%–82% positive). [S15][S26] |
| **Estimated revenue** | *Week 1 EA (GameSensor):* ~50,000 copies / ~$800,000 gross (~4× lifetime revenue of Jefferies' prior title *Concrete Jungle*). *Lifetime Steam-only third-party models:* **VG Insights / Sensor Tower** estimates **~542,000 paid units / ~$8.4M gross**; **Gamalytic** estimates **~772,000 copies sold (~1.2M total owners) / ~$12.0M gross**. Bounded **Steam-only gross range: ~$7.5M (low) / ~$10M (base) / ~$12.5M (high)** before Valve's 30% cut, taxes, refunds, and Fireshine Games' publishing split. **Console digital/physical revenue and net studio profit are not estimable from available public disclosures.** [S15][S16] |
| **Method and assumptions** | Anchors on ~18,000+ Steam reviews (~500k–750k Steam copies at typical 28–42× indie-sim review multipliers) alongside VG Insights and Gamalytic models at $19.99 EA / $24.99 1.0 list prices (~$14–$17 weighted realized price after discounts up to 50% and regional pricing). *Correlation caveat:* VG Insights, Gamalytic, and manual review multipliers all draw on overlapping Steam review-count and public-profile signals rather than serving as independent audited sales ledgers. |
| **Confidence and uncertainty** | **High confidence** in multi-million-dollar indie commercial scale for a ~5-person studio; **moderate uncertainty** on exact unit volume (~542k vs ~772k divergence) and zero visibility into PS5/Xbox sales or Fireshine recoupment terms. |
| **Costs and sustainability** | Ultra-lean ~5-person UK team with zero live-service server costs. Even the conservative ~$8.4M Steam-only gross estimate comfortably funds multi-year free stability, Modifiers, and Steam Workshop updates through 2026 with zero paid DLC needed. [S07][S14][S15] |
| **Judgment** | **Strong indie commercial success and cultural cult milestone.** Proves there is deep, commercially viable multi-million-dollar indie demand (~$8M–$12M+ Steam gross; net studio profit undisclosed) for audacious systemic citizen-simulation games—even with technical rough edges—when the core fantasy is genuinely irreplaceable. |

### Economic explanation

*Shadows of Doubt* succeeded commercially because it **monopolized a dream fantasy nobody else had shipped**: a true procedural *Deus Ex* meets *Blade Runner* detective sandbox where every NPC has a simulated life. That unique premise carried massive organic streamer appeal and healthy word-of-mouth on a tiny ~5-person budget. Conversely, its 68–69 critic average, rushed 1.0 reception dip, and troubled console ports likely left substantial mainstream console and post-1.0 revenue on the table compared to a cleaner, better-optimized 1.0 milestone. [S05][S25][S26]

---

## 12. Reception, reviews, and player feedback (R12)

### Substantive written editorial reviews (8 distinct 1.0 reviews + aggregate)

*Aggregate scores:* **Metacritic 69/100 (PC)** / **66/100 (PS5)**; **OpenCritic 68/100** (~61%–67% recommend across ~24 reviews). [S25]

| Source / edition | What worked for the critic | What resisted or disappointed |
| --- | --- | --- |
| **Joshua Wolens, *PC Gamer* (Sept 23, 2024; PC 1.0; 83/100)** [S24] | Celebrated it as *"one part detective sim and one part chaos generator"* fulfilling immersive-sim dreams with unforgettable emergent scrapes (vents, window leaps, trash sleuthing). | Noted heavy reliance on hard forensics over social manipulation and heavy CPU simulation stuttering even on high-end PCs. |
| **Brendan Caldwell, *Rock Paper Shotgun* (Sept 24, 2024; PC 1.0, unscored)** [S29] | Praised genuine unguided "active learning" deduction and emergent cyber-noir storytelling. | Called it *"buggy yet brilliant,"* noting players battle game bugs and dead-ends alongside their own wits. |
| **Joel Franey, *GamesRadar+* (Sept 23, 2024; 1.0; 3.5/5)** [S30] | Argued that at peak stride it feels like *"one of the greatest detective games of the 21st century"* (trajectories, phone books, hacking). | Penalized *"outrageous bugginess,"* physics clipping outside high-rises, and vestigial half-realized systems. |
| **Rick Lane, *Eurogamer* (Oct 2, 2024; 1.0; 3/5)** [S31] | Likened its highs to *Return of the Obra Dinn* meets *Deus Ex*—*"an unmatched detective simulation, when it works."* | Criticized instability, polish deficit at 1.0 (especially consoles), and systemic breakdowns testing patience. |
| **Chris White, *God is a Geek* (Sept 23, 2024; 1.0; 8/10)** [S32] | Lauded it as one of the year's most intriguing and intricate detective thrillers. | Docked modestly for bugs and rough edges. |
| **Francesco Destri, *IGN Italy* (Oct 22, 2024; 1.0; 8/10)** [S33] | Praised extraordinary investigative freedom and systemic sandbox depth. | Flagged a steep onboarding learning curve. |
| **Justin Wood, *CGMagazine* (Sept 23, 2024; PS5 1.0; 4/10)** [S34] | Praised the brilliant conceptual premise and detective mechanics. | Heavily penalized the PS5 port as *"riddled with issues that make it almost unplayable"* at launch. |
| **Britt Roberts, *Games Freezer* (Oct 4, 2024; Xbox Series X\|S 1.0; 5.5/10)** [S35] | Praised the fantastic premise. | Cited frame-rate instability, lighting pop-in, and awkward controller Case Board/UI ergonomics. |

*(Additional press context: Eurogamer EA feature by Liv Ngan, May 1, 2023; positive 1.0 review by Joshua Thompson at Finger Guns, Sept 23, 2024.)* [S25][S31]

### Direct Steam player testimony

*Steam surface snapshots:* **~18,000+ total reviews**, **80%–82% positive ("Very Positive" overall)**; **~75% recent ("Mostly Positive")** after recovering from a **Mixed** trough during the Sept–Oct 2024 1.0 backlash. [S15][S26]

- **Positive testimony:** Celebrates unmatched investigative freedom—feeling like an actual noir PI breaking into offices, decoding passwords from bedside sticky notes, and tying together real citizen routines that no scripted game can mimic. [S26]
- **Negative testimony:** Highlights (1) a rushed 1.0 launch with thin new content (kidnapping + umbrella) that felt prematurely labeled "complete," (2) repetitive mid-to-late-game Cruncher/CCTV patterns once systems are learned, (3) persistent AI loops, softlocked cases, clipping, and memory leaks, and (4) poor controller UX on consoles. [S05][S26]

### Why play is enjoyable, compelling, repetitive, or abandoned

- **Peak magic:** Every clue exists *for a real physical reason*—a killer bought that knife at a real pawnshop on Tuesday, walked past a real camera, and left real fingerprints on the doorknob. Discovering that chain produces pure "eureka" exhilaration.
- **Why players quit:** The illusion shatters instantly when (a) a bug breaks the causal chain and wastes 90 minutes, or (b) players notice that beyond forensic paperwork, citizens cannot hold deep, adaptive social conversations or react plausibly to complex accusations and lies. [S11][S24][S26]

---

## 13. Creation, modding, and R15 investigation (R15)

**R15 Applicability Gate: YES (PC; assessed December 25, 2026).** Sustained two-tier PC modding ecosystem spanning **~180+ packages on Thunderstore**, Nexus Mods, and official **Steam Workshop + expanded DDS Editor** added in Update 41.04 (January 12, 2026). Console editions have zero mod support. [S10][S14][S27][S28]

### 1. Three-level creation distinction & platform vs. creator boundary

- **Level 1 — Native customization:** City Editor (seeds, sizes, building tile swaps), apartment decorating, and 9 Modifiers (Update 41.02). [S09][S13]
- **Level 2 — Official Steam Workshop & DDS Editor (Jan 2026):** Official in-game mod menu and expanded Dialogue Definition Script (DDS) editor supporting custom citizen conversations, V-mails, newspapers, rudimentary side quests, and item/book/weapon/decor property edits. [S10]
- **Level 3 — Community code injection (BepInEx IL2CPP x64):** Thunderstore/r2modman community frameworks (**SODCommon** by Venomaus, **DDSLoader** & **DDS Script Extensions** [Lua] and **CommunityCaseLoader** [JSON murder cases] by Piepieonline) unlock deep engine behavior—including full multiplayer co-op (*Doubt Together*) and synthesized voices (*Babbler*). [S27][S28]

| Platform / engine provides (*Shadows of Doubt*) | Creator must supply |
| --- | --- |
| Official **Steam Workshop**, local mod menu, and **DDS Editor** (Jan 2026) | Custom dialogue trees, V-mails, newspapers, items, and side-quest data |
| Unity HDRP IL2CPP runtime | **BepInEx IL2CPP x64**, **SODCommon**, **DDSLoader**, **CommunityCaseLoader**, and C#/Lua plugins |
| Vanilla 300–700 citizen city generator | Bugfix patches (*TheControlRoomFix*), expanded Case Boards, co-op sync (*Doubt Together*), and patch upkeep |

### 2. Representative mods, workflows, governance, incentives, and transfer limits

- **Representative community work (R15.3):** ***Doubt Together*** (2–4 player synchronized Steam/LAN co-op); ***TheControlRoomFix***, ***Caseboard Expanded*** (3× board), ***Faster Loading***, and ***SyncDiskSuite*** (~20 new Sync Disks) by Sm3gm; ***SODCommon***, ***SODQoL***, and ***SODLifeAndLiving*** by Venomaus; ***DDSLoader***, ***CommunityCaseLoader***, and ***RealEstateCruncherApp*** by Piepieonline; ***Babbler*** (synthesized NPC voices) by Arsonide; and *City Size* overrides (up to 10×10 / 2,000+ citizens at steep CPU cost). [S13][S27][S28]
- **Mod vs. compatibility patch vs. profile modlist & constructed workflows (R15.2):** Standalone mods add Sync Disks, cases, or engine fixes; lightweight **compatibility patches** reconcile overlapping DDS strings or Cruncher apps; and **r2modman / Thunderstore profile codes** bundle curated dependency lists without redistributing third-party DLLs. *Novice path:* Open the official DDS Editor, author custom newspaper templates, V-mails, or dialogue lines, test inside a local city save via the in-game mod menu, and publish to Steam Workshop. *Expert path:* Install BepInEx IL2CPP + `SODCommon` + `CommunityCaseLoader` via r2modman, author a JSON murder archetype or C# plugin fixing an AI edge case, test city generation and case resolution across reload boundaries, and publish on Thunderstore with exact dependency pins; update whenever `v42.xx` IL2CPP assemblies change. Mod authors own plugin bug reports (e.g., on Thunderstore/Discord) while ColePowered owns core DDS Editor and base simulation defects. [S10][S27]
- **Durability & failure mode (R15.4):** Official Workshop tools cannot override core C# simulation logic (requiring BepInEx/IL2CPP), IL2CPP game updates break compiled plugins until rebuilt, removing custom SyncDisk/item/city-expanding mods mid-save can break active city states or trigger serialization errors, and oversized city mods quickly overwhelm CPU/RAM budgets. [S10][S13][S27]
- **Distribution governance, permissions & IP boundaries (R15.5):** Official **Steam Workshop** content operates under Valve's Subscriber Agreement and ColePowered's in-game DDS sandbox, while **Thunderstore** and **Nexus Mods** enforce creator-set redistribution permissions, mandatory dependency manifests (preventing unauthorized re-uploads), malware scanning for compiled `.dll` payloads, and standard third-party IP takedown rules. [S10][S27][S28]
- **Creator incentives & unpaid production (R15.6):** Players access both Steam Workshop and Thunderstore/Nexus mods completely free, sustained by **unpaid volunteer authors** motivated by fixing simulation bugs (*TheControlRoomFix*), unlocking co-op (*Doubt Together*), and building shared frameworks (*SODCommon*); no paid-mod marketplace exists, and optional donations (Ko-fi/Patreon) remain external while volunteer maintainers absorb patch-breakage support. [S27][S28]
- **Open Legend transfer (R15.7):** The split between **safe declarative authoring** (DDS trees, JSON cases, newspapers, items) and **unsafe native IL2CPP code injection** directly mirrors Open Legend's trusted-data-family policy ([AGENTS.md](../../../../AGENTS.md#boundaries)) and current-format validation stance ([Development save policy](../../../../AGENTS.md#development-save-policy)).

---

## 14. Preserved October 14, 2026 Topic-Only AI & Simulation Study (`[SD1]`, 2018 Prototype)

*Preserved intact from the prior October 14, 2026 topic-only pass so no earlier insight, hypothetical encounter, or source provenance is lost. Note explicitly that `[SD1]` describes Cole Jefferies' **September 15, 2018 prototype** (with an earlier police-department management framing), distinct from the shipped first-person private-investigator game analyzed in §§1–13.* [Main NPC guide](../synthesis/characters-companions-and-relationships.md) · [Pass inventory](../research-progress-intelligent-simulation-2026-10-14.md)

### What the 2018 primary prototype source (`[SD1]`) establishes

Cole Jefferies describes hundreds of citizens with daily journeys, work, food, and leisure preferences. The prototype calculated ordinary daily activities in a batch before the day, then recalculated exceptional deviations during play. It also recorded sightings through visibility checks. Witness memories could lose temporal precision, with recognition and circumstances influencing retention. The same post says lying still needed detailed exploration: that idea is not counted as a demonstrated complete deception system. Its police-department management framing also differs from the later game's presentation. `[SD1]`

This is unusually relevant because the ordinary activity is not just visual ambience: the author explicitly connects it to finding witnesses and reconstructing an investigation. But the prototype's assumption that only a handful of people need concurrent deviations is a workload assumption, not a general guarantee—a citywide emergency could invalidate it.

### Preserved architectural principles & Open Legend hypothetical encounter (Oct 14)

- **Amortize a decision over ordinary activity:** Choosing a bounded routine can avoid selecting each destination or work step independently. For Open Legend, the routine should express a character's adopted intention rather than a universally compulsory occupation schedule. A later choice can change its importance even when all physical prerequisites still hold.
- **Retain the causal trail that the experience needs:** An investigation requires more than a plausible answer when questioned. Who was where, what was observable, which person noticed it, and what they later say are distinct facts. The underlying event can remain exact while a person's recollection becomes uncertain; generated testimony should not retroactively create the sighting it claims to recall.
- **Treat expensive exceptions as an explicit budget risk:** Precomputation works best while its assumptions remain stable. Frequent player interaction, public danger, or a relationship conflict can change many plans together. Compare ordinary throughput with those bursts; an average day is not sufficient qualification.
- **Do not import a global observation loop unchanged:** The reported sighting approach makes authoring intention clear without establishing a scalable all-pairs solution; a spatial candidate query can reduce repeated comparisons while preserving actual visibility checks. This is our engineering hypothesis, not a claim that the later game uses that exact method.
- **Preserved hypothetical Open Legend encounter:** A person stops at a workshop on the way to an agreed meeting. Another person briefly sees them carrying an unfamiliar object. The meeting is missed after a real interruption. Later, the witness can describe only what was actually visible, with their own uncertainty; they cannot identify the object's hidden owner or explain why the traveler was delayed. The other participant can interpret the delay differently. The traveler may apologize, offer evidence, refuse to discuss the interruption, or conclude that the agreement was unreasonable. A cheap routine provides ordinary continuity; remembered evidence and cognition make this particular deviation meaningful. Returning to work the next day need not erase the episode, and retaining it need not force every later conversation to mention it. The important test is whether the relevant experience can affect a later choice when it matters.
- **Costs and contrary cases:** A detailed witness simulation may be unnecessary for an anonymous decorative crowd, whereas a few highly consequential people justify deeper precision. Advancing a day rapidly must preserve times when another participant could interact or intervene; when a cheaper model does not represent an exact encounter, later narration must not pretend that it did. Do not use the same fidelity label for both promises. The useful unit of optimization is the represented consequence, not only the number of moving citizens.

---

## 15. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *Shadows of Doubt* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Ordinary routines + physical artifacts = verifiable evidence** (sightings, receipts, objects, paths) | Directly validates Open Legend's causal witness model (*Missing belonging*): keeping exact physical ground truth separate from partial, fallible witness memory makes investigations genuinely playable | Never let unconstrained procedural clue graphs softlock without validating solvability—and never let an LLM hallucinate sightings that never physically occurred | [Missing belonging](../../../../docs/worlds/base/missing-belonging.md) · [Knowledge](../../../../docs/worlds/base/knowledge.md) |
| **Forensic depth vs. conversational shallowness** (*PC Gamer* critique: great paperwork, thin social manipulation) | Highlights Open Legend's huge upside: pairing *Shadows of Doubt*'s causal evidence trails with real remembering, conversing, lying/evasive NPCs bridges the exact gap *Shadows of Doubt* left open | Do not replace physical evidence with pure chat—concrete objects, footprints, and timed observations anchor conversations in verifiable reality | [Speech and social perception](../../../../docs/projects/speech-and-social-perception-feature-spec.md) · [Compelling characters](../../../../docs/projects/compelling-characters-feature-spec.md) |
| **CPU/RAM/save-bloat wall at 300–700 active agents** (even on high-end PCs; console Medium lock) | Strongly reinforces Open Legend's focus on **consequential nearby/tracked individuals** and bounded attention/simulation budgets rather than brute-forcing 600 full-fidelity citizens everywhere | Avoid saving unbounded raw per-tick historical logs that bloat saves and leak memory across reloads | [Attention](../../../../docs/worlds/base/attention.md) · [Performance](../../../../docs/performance.md) |
| **Premature 1.0 launch & console UX backlash** vs. modular free updates (Modifiers, Workshop) | Never rush a "1.0" label over unresolved systemic bugs or untested desktop UI; preserve clean, fun playable slices and honest expectation-setting | Do not bolt sweeping fragile rewrites onto an unstable core—stabilize causal invariants first | [First-playable validation](../../../../docs/maintainers/first-playable-validation.md) · [Verification](../../../../docs/verification.md) · [UI design brief](../../../../docs/ui-design-brief.md) |
| **Strict non-lethal player combat rule** | Shows how constraining lethal violence can strengthen a game's core identity (investigation, stealth, persuasion) when the world's fantasy isn't mass slaughter | Do not impose universal non-lethality at the engine level—keep violence rules world-authored per reality | [Engine and world boundaries (target architecture)](../../../../docs/engine-and-world-boundaries.md) · [Player danger](../../../../docs/worlds/base/player-danger.md) |

---

## 16. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (ColePowered / Fireshine Games, Unity HDRP, Steam `986130`, EA Apr 2023 → 1.0 Sept 2024 → Modifiers Sept 2025 → Workshop Jan 2026 → `v42.xx`, console limits) |
| **R02** | §2 (Floorplan Tool city hierarchy, Small–Very Large sizes, Fathoms/Myriads/Echelons, HEXACO citizen data trails, murder/sniper/kidnapping/side cases, stealth, strict non-lethal rule, statuses, absences) |
| **R03** | §3 (Print Scanner, Lockpicks, Codebreakers, Handcuffs, Bloodhound Tracker, Sync Disks, Crows coin-toss distraction) |
| **R04** | §4 (Crows income/sinks, Pawn Shops, Bribes, Hospital bills, Apartments, Social Credit L1–L12 perks, Retirement & Modifiers replay, mid-game fatigue) |
| **R05** | §5 (7 labeled constructed shipped-game situations including sniper trajectories, kidnapping dens, Echelon heist, non-lethal arrest, Rat Detective, and procedural softlock counterexample) + preserved 2018 hypothetical in §14 |
| **R06** | §6 (shipped 300–700 citizen simulation, documented AI/witness/pathfinding failure modes, single-player boundary + *Doubt Together* co-op mod) |
| **R07** | §7 (Unity HDRP voxel-noir lighting/rain, Nick Dymond dark-synth/electronic neo-noir audio, tactile Case Board vs. console controller UX failure) |
| **R08** | §8 (1610 Henry IV divergence, Mustard War 1891–1901, UAS, 1965 Starch Kola President, City Islands, satirical *The Fields*) |
| **R09** | §9 (Cole Jefferies ~5-person studio, 2018 prototype pivot, Sept 2024 1.0 rush controversy, 2025–2026 stability pivot) |
| **R10** | §10 (Next Fest demos, devblogs, emergent creator virality, digital + physical PS5/Xbox launches) |
| **R11** | §11 (October 13 commercial table: Steam peaks, GameSensor Week 1, VG Insights ~542k/$8.4M & Gamalytic ~772k/$12M Steam models, bounded range, console/profit limits, 5-person studio ROI) |
| **R12** | §12 (8 distinct named 1.0 editorial reviews — PC Gamer, RPS, GamesRadar+, Eurogamer, God is a Geek, IGN Italy, CGMagazine PS5, Games Freezer Xbox — plus ~18k Steam review arc & 1.0 backlash) |
| **R13** | §15 + preserved Oct 14 NPC architecture principles in §14 |
| **R14** | §16 (coverage map, reading routes, annotated source registry `[SD1]` + `[S01]`–`[S35]`, preservation check & retrieval boundary) |
| **R15** | §13 (affirmative PC modding gate, Thunderstore ~180+ packages, BepInEx IL2CPP, SODCommon/DDSLoader/CommunityCaseLoader, Jan 2026 Steam Workshop & DDS Editor, *Doubt Together*, constructed workflows, limits) |

### Reading routes

- **Fast route (5 minutes):** §1, §5 (situations 1, 2, and 7), §12 (why critics called it "buggy yet brilliant"), and §§14–15 (preserved witness-memory architecture + Open Legend lessons).
- **Simulation & AI failure-modes route:** §2, §6, §13, and §14.

### Annotated sources (preserved `[SD1]` + grounded web search, December 25, 2026)

*Retrieval boundary:* `[SD1]` retains its full October 14, 2026 read provenance. `[S01]`–`[S35]` were retrieved via grounded web search summaries and indexed excerpts on December 25, 2026; exact redirect-resolved canonical URLs and full unexcerpted page bodies were not directly fetched outside the search sandbox, and no firsthand gameplay was performed.

- **[SD1]** Cole Jefferies, *Shadows of Doubt DevBlog 8: Simulating a City*, September 15, 2018 (`https://colepowered.com/shadows-of-doubt-devblog-8-simulating-a-city/` — complete main article read Oct 14, 2026; 2018 police-management prototype scope).
- **[S01]** Games Press / Fireshine Games, Steam release notices, and *Eurogamer* (`gamespress.com`, `steampowered.com`, `eurogamer.net`): EA Apr 24, 2023; 1.0 + PS5/Xbox Series X|S Sept 26, 2024; Fireshine Games publisher.
- **[S02]** Wikipedia, ColePowered Games, *GamesIndustry.biz*, and *MCV/Develop* (`wikipedia.org`, `colepowered.com`, `gamesindustry.biz`, `mcvuk.com`): Cole Jefferies (*Concrete Jungle*), Unity engine, Fireshine Games, EA momentum.
- **[S03]** Steam News, *Shadows of Doubt* Wiki, and *TechRaptor* (`steampowered.com`, `fandom.com`, `techraptor.net`): *Cheats and Liars* (Sept 25, 2023), *Sharpshooter* (Apr 10, 2024), *Missing Persons* / 1.0 (Sept 26, 2024).
- **[S04]** *Rock Paper Shotgun* (`rockpapershotgun.com`): *Cheats and Liars* update coverage.
- **[S05]** Steam Community, *TechRaptor*, and Reddit (`steamcommunity.com`, `techraptor.net`, `reddit.com`): September 2024 1.0 rush controversy and expectation gap.
- **[S06]** *Shadows of Doubt* Wiki and Steam Community guides (`fandom.com`, `steamcommunity.com`): 1.0 kidnapping / missing-persons dens and ransom dead-drops.
- **[S07]** ColePowered Games DevBlog #42 (*"Looking Forwards"*, Dec 2024) and 2025 Roadmap (`colepowered.com`, `steampowered.com`, `itch.io`): stability-first strategy, no paid DLC or sequel.
- **[S08]** Steam News and *GameGrin* (`steampowered.com`, `gamegrin.com`): April 29, 2025 Spring (*Off-Duty*) Update.
- **[S09]** Steam News and Games Press (`steampowered.com`, `gamespress.com`): Sept 18–19, 2025 *Modifiers* Update (41.02) — all 9 modifiers, keybinds, hidden achievements.
- **[S10]** Steam News and SteamDB (`steampowered.com`, `steamdb.info`, `steamcommunity.com`): Jan 12, 2026 Update 41.04 (Steam Workshop + expanded DDS editor) and 2026 `v42.xx` updates (case-type toggles, memory leak fixes).
- **[S11]** SteamDB, Steam News, ColePowered devblogs, and Wiki (`steamdb.info`, `steampowered.com`, `colepowered.com`, `fandom.com`): documented AI loops, Enforcer trapping, procedural case paradoxes, `v42.05` live Nov 26, 2026 fixes (experimental Nov 10).
- **[S12]** ColePowered devblogs (Floorplan Tool / City Hierarchy), Steam Community (HEXACO traits), and *GamesIndustry.biz* (`colepowered.com`, `steamcommunity.com`, `gamesindustry.biz`).
- **[S13]** *Shadows of Doubt* Wiki, Steam Community City Editor guide, and Thunderstore (`fandom.com`, `steamcommunity.com`, `thunderstore.io`): Small–Very Large city grids/populations, Fathoms/Myriads/Echelons, City Size mods.
- **[S14]** ColePowered Games credits, Fireshine Games console FAQ, and Itch.io HDRP notes (`colepowered.com`, `fireshinegames.co.uk`, `itch.io`): ~5-person core team, Unity HDRP, composer Nick Dymond, console Medium-city lock & no mod/Twitch support.
- **[S15]** SteamDB (`App ID 986130`), SteamCharts, Gamalytic, and VG Insights / Sensor Tower (`steamdb.info`, `steamcharts.com`, `gamalytic.com`, `sensortower.com`): peak 3,562, daily ~150–250, $24.99 / $12.49 sale, ~542K–772K estimated Steam sales, ~$8.4M–$12M estimated gross, ~18,000+ Steam reviews (~80%–82%).
- **[S16]** GameSensor launch report, SteamDB, IsThereAnyDeal, PlayStation Store (`gamesensor.info`, `steamdb.info`, `isthereanydeal.com`, `playstation.com`): $19.99 EA → $24.99 1.0; Sold Out → Fireshine Games; ~50K copies / ~$800K estimated Week 1 EA gross.
- **[S17]** Fireshine Games, Games Press, Deku Deals (`fireshinegames.co.uk`, `gamespress.com`, `dekudeals.com`): late-2024 PS5/Xbox Series X physical disc editions.
- **[S18]** *Shadows of Doubt* Wiki & Steam Community (`fandom.com`, `steamcommunity.com`): *The Dead of Night* tutorial, Echelon zones, air vents.
- **[S19]** *Shadows of Doubt* Wiki, *Dot Esports*, Steam Community (`fandom.com`, `dotesports.com`, `steamcommunity.com`): Sync Disks, Social Credit L1–L12 perks, apartments, gadgets, statuses.
- **[S20]** *Shadows of Doubt* Wiki (`fandom.com`): Bloodhound Tracker, Print Scanner, Codebreaker, Handcuffs, Case Board, Resolution Form.
- **[S21]** *GamesRadar+*, *GameSpew*, Wiki, TV Tropes (`gamesradar.com`, `gamespew.com`, `fandom.com`, `tvtropes.org`): strict non-lethal player combat rule, murder archetypes & side jobs.
- **[S22]** Wiki, Steam Community, *Superjump* (`fandom.com`, `steamcommunity.com`, `superjumpmagazine.com`): Crows currency & coin distraction, Pawn Shops, bribes, hospital bills/fines.
- **[S23]** Wiki, TV Tropes, Reddit lore compilations (`fandom.com`, `tvtropes.org`, `reddit.com`): 1610 Henry IV divergence, Mustard War (1891–1901), UAS, 1965 Starch Kola President, City Islands, *The Fields* satire.
- **[S24]** Joshua Wolens, *PC Gamer*, *Shadows of Doubt review* (Sept 23, 2024, **83/100**, `pcgamer.com`, independent written review).
- **[S25]** *Metacritic* (`metacritic.com` — PC 69, PS5 66) & *OpenCritic* (`opencritic.com` — 68/100, ~61%–67% recommend; also indexing Joshua Thompson, *Finger Guns*, Sept 23, 2024).
- **[S26]** Steam Store (`steampowered.com`, App `986130`) & SteamDB (`steamdb.info`): ~18,000+ Steam reviews (~80%–82% Very Positive overall; ~75% recent after recovering from Sept–Oct 2024 Mixed dip) & player testimony.
- **[S27]** Thunderstore (`thunderstore.io/c/shadows-of-doubt`): BepInEx IL2CPP x64, *SODCommon* / *SODQoL* / *SODLifeAndLiving* (Venomaus), *DDSLoader* / *DDS Script Extensions* / *CommunityCaseLoader* / *RealEstateCruncherApp* (Piepieonline), *TheControlRoomFix* / *Caseboard Expanded* / *Faster Loading* / *SyncDiskSuite* (Sm3gm), *Babbler* (Arsonide), and r2modman profile distribution.
- **[S28]** Nexus Mods (`nexusmods.com`) & Steam Workshop (`steamcommunity.com`): ~180+ Thunderstore/Nexus packages, ***Doubt Together*** (2–4p co-op mod), and confirmation of zero official multiplayer/vehicles/VR.
- **[S29]** Brendan Caldwell, *Rock Paper Shotgun*, *Shadows of Doubt review* (Sept 24, 2024, unscored — *"buggy yet brilliant"*, `rockpapershotgun.com`, independent written review).
- **[S30]** Joel Franey, *GamesRadar+*, *Shadows of Doubt review* (Sept 23, 2024, **3.5/5**, `gamesradar.com`, independent written review).
- **[S31]** Rick Lane, *Eurogamer*, *Shadows of Doubt review* (Oct 2, 2024, **3/5**; plus Liv Ngan EA feature May 1, 2023, `eurogamer.net`, independent written review).
- **[S32]** Chris White, *God is a Geek*, *Shadows of Doubt review* (Sept 23, 2024, **8/10**, indexed on `opencritic.com`, independent written review).
- **[S33]** Francesco Destri, *IGN Italy*, *Shadows of Doubt review* (Oct 22, 2024, **8/10**, indexed on `opencritic.com`, independent written review).
- **[S34]** Justin Wood, *CGMagazine*, *Shadows of Doubt (PS5) review* (Sept 23, 2024, **4/10**, `cgmagonline.com`, independent written review).
- **[S35]** Britt Roberts, *Games Freezer*, *Shadows of Doubt (Xbox Series X|S) review* (Oct 4, 2024, **5.5/10**, indexed on `opencritic.com`, independent written review).
