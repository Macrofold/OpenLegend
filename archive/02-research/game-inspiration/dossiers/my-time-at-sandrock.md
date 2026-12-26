# My Time at Sandrock — Game Research Dossier (G209)

[Library](../README.md) · [Roster](../research-roster.md) · [Requirements](../research-requirements.md) · [Run ledger](../research-progress-openlegend-adjacent-2026-12-25.md)

---

## 1. Identity, versions, and scope (R01)

- **Title:** *My Time at Sandrock* (companion multiplayer mode: *My Time at Sandrock Online*) — Steam App ID `1084600` `[S01]`
- **Developer:** **Pathea Games** (Chongqing, China; founded 2010 by President & Creative Director **Zifei Wu**; core leadership/writing includes **Xu Zhi**; porting/co-dev partners include Pingle Studio; creators of *Planet Explorers*, *My Time at Portia*, *My Time at Evershine*, and *The God Slayer*) `[S01]`
- **Publishers:** **Pathea Games** (PC/Steam co-publisher), **Focus Entertainment** (global digital & PC/console publishing partner), **PM Studios, Inc.** (Western physical retail & console publishing), plus **DMM Games** (Japan) and **Game Source Entertainment** (Asia) `[S01]`
- **Engine:** **Unity** `[S01]`
- **Platforms & Release Timeline (2020–Late 2026):**
  - **October 26 – November 22, 2020 (Kickstarter):** Raised **$524,770** from **9,915 backers** (~525% of $100k goal, unlocking co-op stretch goals) `[S02]`
  - **May 26, 2022:** PC Early Access launch `[S01]`
  - **November 2, 2023:** Version **1.0 full launch** across **PC (Steam/EGS/GOG), PS5, Xbox One, Xbox Series X|S, and Nintendo Switch** (delayed ~5 weeks from Sept 26, 2023 for polish) `[S01]`
  - **May 28, 2024 (Single-Player v1.3 + *Monster Whisperer* DLC, $6.99):** Wild monster capture/taming (up to 50 creatures) for combat & automated workshop gathering `[S03]`
  - **June 19, 2024 (*My Time at Sandrock Online* v1.2.0 Cross-Play & Xbox Game Pass):** Dedicated-server cross-platform co-op rolled out for the separate multiplayer mode alongside a 12-month **Xbox Game Pass** run (ending June 15, 2025) `[S03]`
  - **September 13, 2024:** Delayed PS4 launch `[S01]`
  - **October 2024 (Single-Player v1.4 + *Love Chronicles* DLC, $4.99):** Free post-marriage quests for 10 spouses, working **Portia bus line** post-tunnel, Home Editing QoL; paid chronicle quests/voice lines for Fang, Logan, Mi-an, and Nia `[S03]`
  - **2025–2026 Status:** Single-player content roadmap concluded after v1.4 while Pathea shifted core production to *My Time at Evershine* (playable on **Nintendo Switch 2** via backward compatibility with no dedicated upgrade pack; no mobile version as of late 2026) `[S01][S03]`
- **Pricing:** **$39.99 USD** base game + optional cosmetic/furniture/*Monster Whisperer*/*Love Chronicles* DLC packs `[S01][S03]`.
- **Scope Boundary:** Examines *My Time at Sandrock*'s complete 1.0–1.4 single-player campaign and separate *Sandrock Online* co-op architecture, contrasting it with *My Time at Portia* and successor *Evershine*.

---

## 2. Core mechanics and design absences (R02)

*My Time at Sandrock* reimagines the cozy life-sim RPG away from pasture farming into **industrial desert salvaging, civic megaproject construction, scarce water management, and an 80–120+ hour character-driven town-renewal narrative** `[S04][S11]`.

### Core Systems
1. **Salvage-to-Assembly Workshop & Scarce Desert Water Economy:**
   - Players salvage scrap piles and structured multi-floor **Abandoned Ruins** (replacing *Portia*'s blind dirt tunneling), process scrap via **Recyclers**, decode Old World **Data Discs** at Director Qi's Research Center, and build multi-part civic machinery at the **Assembly Station** `[S04]`.
   - **Water Tank Bottleneck:** Every machine requires coolant from a central **Water Tank** (hitting zero halts all production). Players harvest **Dew Collectors** *before noon* (stored dew evaporates 12:00–17:00; 10:1 or 8:1 conversion) or buy daily water from Burgess's **Water World** on escalating price tiers vulnerable to desert droughts `[S04]`.
   - **Sandstorms & Maintenance:** Periodic sandstorms cut visibility, require **Sandgear**, threaten loose yard items, and cake machines in dust (slowing production until dusted with a **Feather Duster**) until story progression erects protective **Sandwalls** `[S04]`.
2. **Visible Physical Transformation of Sandrock (Three-Act Megaprojects):**
   - Over 80–120+ hours, player builds physically remake geography and town ecology: **Shonash Canyon Bridge** (unlocking the Eufaula Desert), **Water Tower & Moisture Farm restoration**, **Desert Greening** (windbreaks and soil reclamation with Zeke and Nia), **Catori World**, and the late-game **Eufaula/Portia Tunnel** (linking Sandrock physically to sister city-state Portia, gaining a working bus line in v1.4) `[S03][S04]`.
3. **Desert Biocrust Farming, Action-RPG Combat & Late-Game Automation:**
   - Planting initially requires **Straw Grids** to stabilize sand; sustained watering matures plots into fertile **Biocrust** soil (retaining water/fertilizer for cash crops like Rhino Horn Cacti) `[S04]`.
   - Third-person melee/ranged combat centers on a **Break / Toughness stagger bar** inside timed **Hazardous Ruins**, feeding 4 Knowledge Skill Trees `[S04]`.
   - Late-game unlocks add a centralized **Factory** master console, indoor **Greenhouse**, Old World AI helper **Rosy (the Magic Mirror)** equipped with farm/livestock chips, and adopted pets/tamed monsters dispatched for gathering `[S04]`.
4. **Standout QoL Upgrades Over *Portia*:** Crafting pulls directly from **linked storage chests** anywhere in the yard; a native **Game Speed Slider** adjusts the in-game clock from **`0.6x` to `3.0x`** without slowing movement (unlike *Portia*'s `0.5x` floor); save-anywhere replaces sleep-only saving `[S04]`.
5. **Social Network Web, 21 Romanceable NPCs & Town Rituals:** Detailed in §6—39 befriendable residents, 21 gender-unrestricted romance candidates, **relationship-point (RP) ripples across friends/family**, strict monogamy/jealousy + *Broken Mirror* divorce consequences, Sunday **Fireside Meetings**, and 7 seasonal festivals `[S06]`.
6. **Separate 4-Player Co-op (*My Time at Sandrock Online*):** Dedicated-server cross-play prequel rebuilding Sandrock from scratch without the single-player campaign—explicitly split because netcode started ~2 years into production and retrofitting scripted cutscenes/triggers into single-player would have forced a full rewrite `[S05]`.

### Explicit Design Absences
- **No co-op play inside the main single-player story campaign** (major player disappointment driving negative reviews) `[S05][S22]`.
- **No autonomous LLM/AI emergent NPC dialogue:** Townsfolk run richly written, multi-stage authored scripts and fixed schedules rather than freeform AI conversation `[S06]`.
- **No official Steam Workshop or Mod SDK** (though an active unofficial PC Nexus/BepInEx scene thrived) `[S23]`.

---

## 3. Items, entities, and systemic composition (R03)

| System Layer | Representative Entities & Items | Systemic Coupling |
| --- | --- | --- |
| **Desert Workshop & Scarcity** | **Water Tank**, **Dew Collectors** (pre-noon evaporation), **Recyclers**, **Data Discs**, **Assembly Station**, **Sandgear**, **Feather Duster**, **Sandwalls** `[S04]` | Grounds every crafting loop in tangible desert survival—water, sun, and dust actively shape daily routines rather than serving as backdrop art. |
| **Civic Infrastructure & Ecology** | **Shonash Canyon Bridge**, Water Tower, Moisture Farm, **Straw Grids → Biocrust**, **Catori World**, **Eufaula/Portia Tunnel**, **Factory & Greenhouse**, **Rosy** AI helper `[S04]` | Visually and mechanically rewards 100 hours of labor by turning a dying dustbowl into a thriving green oasis connected to Portia. |
| **Social Economy** | **Gols**, daily **Market Price swings** (roughly `-20%` to `+20%`), Commerce Guild Commission Board, 39 NPCs with **Social Network RP Ripples**, **Heart Knot**, **Engagement Ring**, **Apology Bear**, **Broken Mirror** `[S04][S06]` | Interlocks personal friendships directly with town discounts (10%–25%), combat stats, commission bonuses, and household chore help. |

---

## 4. Fictional economy, progression, time, and loss (R04)

- **Dynamic Market Arbitrage & Civic Commission Loop:** Daily storewide market swings (roughly `-20%` to `+20%`) let attentive builders buy water and raw materials cheap on slump days and cash out crafted machinery or Biocrust Rhino Horn Cacti on boom days—while daily Commerce Guild commissions build Workshop Reputation (first under corrupt Commissioner **Yan**, later under honest twin **Wei**) `[S04]`.
- **Forgiving Cozy Stakes vs. Sharp Social Loss:** Combat defeat or passing out at 3:00 AM merely returns the player to bed with modest stamina/time delay (save-anywhere and the native `0.6x` clock speed slider remove restart anxiety entirely) `[S04]`. The sharpest loss mechanics are **social**: caught infidelity sparks jealousy requiring an **Apology Bear**, and gifting a **Broken Mirror** triggers divorce (`-30 RP` plus negative reputation ripples across the ex-spouse's entire family and friend circle) `[S06]`.
- **Separation from Real-Money Monetization:** *Sandrock*'s fictional **Gols** economy is purely in-world and completely separate from Pathea's **$39.99 USD** buy-to-play retail model and optional cosmetic/side-content DLCs (**$6.99** *Monster Whisperer*, **$4.99** *Love Chronicles* romance pack, outfit/furniture packs), with zero real-money Gols, cash-shop currency, or subscription `[S01][S03]`.
- **Replay & Pacing Trade-Off:** The sheer 80–120+ hour campaign and 21 distinct romance paths (including late-unlocking fan favorites like Logan and Fang) drive multi-playthrough devotion and save-branching among core fans, while occasionally feeling like a "second-job grind" to casual players during Act 3's heavy commission loops `[S18][S22]`.

---

## 5. Worked cross-system gameplay situations (R05)

*All six situations below are constructed from verified systems documentation, reviews, and wiki records; they are not firsthand play logs.*

### Situation 1: Pre-Noon Dew Harvest & Drought-Day Water Arbitrage
- **Intention:** Keep three Recyclers, two Furnaces, and a Processor running non-stop during a heavy bridge-building week `[S04]`.
- **Conditions:** Water Tank sits at 15%; daily Market Price modifier reads `-12%`; story drought crisis threatens imminent price spikes `[S04]`.
- **Actions:** Player wakes at 07:00, harvests every **Dew Collector** before 12:00 noon (avoiding midday evaporation), crafts coolant using the 8:1 *Water Conservation* perk, and sprints to **Water World** to buy cheap tiered bundles on the `-12%` dip `[S04]`.
- **Interaction:** Environmental time-of-day (noon evaporation), economic market swings, and machine upkeep interlock seamlessly into a quick, meaningful morning routine `[S04]`.
- **Result:** Workshop runs uninterrupted through the week, beating rival Mi-an on seasonal guild points `[S04]`.
- **Next decision:** Build Super Dew Collectors and unlock Zeke's **Biocrust** desert farming `[S04]`.

### Situation 2: Sandstorm Defense & Post-Storm Dust Maintenance
- **Intention:** Finish an urgent town commission during an incoming Eufaula Sandstorm `[S04]`.
- **Conditions:** Visibility plummets, howling wind slows movement, and loose machines clog with sand `[S04]`.
- **Actions:** Player equips Pen's gifted **Sandhat**, secures yard machines, endures the storm to deliver the part, and sweeps every processor with a **Feather Duster** the following morning `[S04]`.
- **Interaction:** Weather acts as tangible physical friction that makes later story-built **Sandwalls** feel like an earned civic triumph rather than an abstract cutscene `[S04]`.
- **Result:** Machines regain full crafting speed and town morale rallies at Sunday's **Fireside Meeting** `[S04][S06]`.
- **Next decision:** Research Factory and Greenhouse blueprints via Director Qi to shelter production permanently `[S04]`.

### Situation 3: Social-Network RP Ripples & Reverse Confession
- **Intention:** Lower store prices, boost combat stats, and pursue romance with a late-unlocking or slow-burn townsfolk character (such as Logan or Fang) `[S06]`.
- **Conditions:** Every NPC links to family/friend circles; player steadily advances Logan's post-redemption story quests (or completes Fang's multi-stage medicine trials) and participates in *Day of Memories* lantern festivals `[S06]`.
- **Actions:** Befriending one townsfolk member cascades positive **RP ripples** to their family and friends, unlocking 10%–25% store discounts and combat buffs across town; advancing Logan's personal questline triggers an organic **reverse confession** without needing a generic Heart Knot click (whereas slow-burn arcs like Fang's still require gifting a Heart Knot after completing his personal trust quests) `[S06]`.
- **Interaction:** Social warmth feels town-wide rather than isolated into siloed favor bars `[S06]`.
- **Result:** Spouse moves in, helps with workshop chores and up to two children, and unlocks v1.4 post-marriage quests `[S03][S06]`.
- **Next decision:** Watch monogamy rules—or install `s1zau`'s Nexus *S - Lovers* mod if pursuing multiple romances `[S06][S24]`.

### Situation 4: Desert Greening & Connecting Sandrock to Portia
- **Intention:** Complete the long-term ecological transformation of a dying frontier settlement `[S04]`.
- **Conditions:** Mid-to-late-game Act 2/3 after repelling the Duvos conspiracy; player partners with Zeke, Nia, and visiting *Portia* alumnus Mint `[S04][S08]`.
- **Actions:** Player builds windbreaks, cultivates Straw Grids into fertile **Biocrust**, restores moisture infrastructure, and bores the **Eufaula/Portia Tunnel** `[S04]`.
- **Interaction:** The barren desert literally turns green across the skybox and map, culminating in the Alliance Summit and v1.4's working **Portia bus line** bringing physical continuity with *My Time at Portia* `[S03][S04][S08]`.
- **Result:** Delivers one of the most emotionally gratifying visible world-transformation payoffs in modern RPGs `[S14][S22]`.
- **Next decision:** Automate the matured estate with **Rosy** (AI helper) and tamed monsters `[S04]`.

### Situation 5 (Failure / Counterexample): The Split-Multiplayer "Bait-and-Switch" Backlash
- **Intention:** Play through *My Time at Sandrock*'s acclaimed 100-hour story and NPC romances cooperatively with a spouse or friend after backing the 2020 Kickstarter co-op stretch goal `[S02][S05][S22]`.
- **Conditions:** Pathea began netcode development ~2 years into single-player production and chose dedicated servers for cross-play, forcing a split into storyless prequel sandbox ***My Time at Sandrock Online*** `[S05]`.
- **Actions:** Two friends boot up co-op expecting shared quests and romance cutscenes, encountering instead a barebones sandbox town-builder with awkward shared storage `[S05][S22]`.
- **Interaction:** Mismatched expectations generate a large share of negative Steam reviews despite the single-player game's ~94% English approval `[S22]`.
- **Result:** Proves **multiplayer architecture cannot be bolted onto a narrative simulation two years late**—a lesson Pathea itself absorbed for successor *My Time at Evershine* `[S05][S09]`.
- **Next decision:** Direct lesson for Open Legend: keep deterministic simulation and multiplayer authority cleanly designed from the foundation up.

### Situation 6 (Limitation / Counterexample): Nintendo Switch Launch Downgrade & Late-Act Pacing Drag
- **Intention:** Enjoy *Sandrock* handheld on Nintendo Switch at November 2023 launch and breeze cleanly through the story `[S12][S18]`.
- **Conditions:** Unity multi-platform scope pushed Switch 1 hardware past its limit at 1.0, while the 100+ hour campaign packed heavy commission loops into Act 3 `[S12][S18]`.
- **Actions:** Switch players encounter muddy textures, heavy pop-in, stutter, and long loads (*Nintendo Life* **5/10**; *Siliconera* *"Rocky on the Switch"*), while PS5 critic *RPGamer* notes the final third meanders `[S12][S18][S19]`.
- **Interaction:** Platform optimization debt slashed Metacritic from **80 (PC/PS5)** down to **64 (Switch)** even though later patches substantially repaired Switch stability `[S10][S12]`.
- **Result:** Confirms that multi-platform launches judge a game harshly by its weakest day-one SKU `[S10][S12]`.
- **Next decision:** Play on PC, PS5/Xbox, or backward-compatible Switch 2 for clean performance `[S01]`.

---

## 6. People, AI, social dynamics, and multiplayer topology (R06)

- **Rich Authored Community:** **39 befriendable human townsfolk** plus adoptable town animals (**Nemo, Banjo, Macchiato**) and **21 gender-unrestricted romance candidates** (12 bachelors, 9 bachelorettes) with multi-stage personal arcs, Sunday **Fireside Meetings**, and 7 seasonal festivals `[S06]`.
- **Social Network Ripples:** Rather than isolated favor bars, every character belongs to a social graph—befriending or divorcing someone cascades RP across their family and close circle `[S06]`.
- **Multiplayer Architecture:** Strictly separate **4-player dedicated-server cross-play prequel mode** (*Sandrock Online*, v1.2.0 cross-play launched June 19, 2024) decoupled from single-player narrative progression `[S03][S05]`.

---

## 7. Art direction, audio, UI, and game feel (R07)

- **Desert-Punk Visual Craft:** Warm sandstone canyons, salvaged brass-and-iron machinery, and expressive stylized characters represent a major lighting and UI leap over *Portia* on PC/PS5/XSX (marred primarily by Switch 1 launch downgrades) `[S07][S12]`.
- **Soundtrack & Dual Voice Cast:** Scored primarily by **Claude Ruelle** and **Helin** (desert acoustic guitar and dynamic seasonal themes), backed by switchable **English and Chinese voice acting** featuring standout performances (Mike Ciporkin as Logan/Yan, Jonathan Bullock as Fang, Hayley Nelson as Mi-an, Steven McKinney as Unsuur, Alex Ross as Owen/Pen), though minor lines occasionally felt uneven `[S07]`.
- **QoL Feel:** Linked-chest crafting, native `0.6x` game-speed slider, and save-anywhere made a complex 100-hour loop remarkably comfortable `[S04]`.

---

## 8. Lore, worldbuilding, and narrative structure (R08)

*(Contains major spoilers for Sandrock's three-act conspiracy.)*

- **Post-Apocalyptic Optimism (~300 Years Post-Calamity):** Humanity survived the hubristic **Age of Corruption** (unchecked AI, space stations like *Altair One*, relic weapons) and centuries-long ash skies (**Age of Darkness**) thanks to engineer **J. Peach** restoring sunlight `[S08]`.
- **Ideological Heart:** Sandrock balances the anti-AI **Church of the Light** (Minister **Matilda**, dogmatic Preacher **Miguel**, earnest **Burgess**) against Director **Qi's Research Center** decoding Old World Data Discs to save the desert `[S08]`.
- **Three-Act Betrayal & Redemption:** Framed outlaw **Logan** (investigating his father Howlett's suspicious death) is redeemed as a hero when beloved Minister **Matilda** is unmasked as undercover **Duvos Empire** spy **"Tiger"**, egotistical Civil Corps hero **Pen** is exposed as a sadistic Duvos sleeper agent who bombed the Water Tower, **Miguel** confronts Duvos manipulation, and corrupt Commissioner **Yan** is ousted for his honest twin **Wei** `[S08]`. Rich physical crossovers (**Mint, Albert, Gust & Ginger, Musa, Mason**) weave Sandrock seamlessly alongside concurrent sister game *My Time at Portia* `[S08]`.

---

## 9. Production history, team, technology, and pivots (R09)

- **Chongqing Mid-Sized Studio Scaling:** Founded in 2010 by **Zifei Wu**, **Pathea Games** grew from small indie roots into **~100–160+ staff**, investing a disclosed **~$12 million USD budget** (primarily self-funded from *Portia*'s 1.7M+ sales, Early Access cash flow, and Focus/PM Studios partnerships rather than the $524k Kickstarter alone) `[S01][S09]`.
- **Key Architectural Lesson Applied to *Evershine*:** Because bolting co-op onto *Sandrock* two years late forced an unpopular separate sandbox mode, Pathea built multiplayer co-op natively into successor ***My Time at Evershine***—whose Sept–Oct 2024 Kickstarter exploded to **$2,901,842 from 33,933 backers** (~5.5× *Sandrock*'s Kickstarter) `[S05][S09]`.

---

## 10. Marketing, distribution, and virality (R10)

- **Kickstarter → Early Access → Multi-Platform + Game Pass Flywheel:** Used a $524k Kickstarter (2020) and 18-month PC Early Access (2022–2023) to cultivate passionate romance/cozy word-of-mouth (21,778 EA Steam peak; 19,735 1.0 peak), followed by global retail/console distribution (Focus + PM Studios) and a strategic 12-month **Xbox Game Pass** drop (June 19, 2024 – June 15, 2025) timed with *Sandrock Online* v1.2.0 cross-play `[S02][S03][S09]`.

---

## 11. Commercial outcomes and economic analysis (R11 — Oct 13 Amendment)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *My Time at Sandrock* (Pathea Games / Focus Entertainment / PM Studios; Steam App ID `1084600`), covering PC (Steam, EGS, GOG), PS5, PS4, Xbox One/Series X\|S, Nintendo Switch (backward-compatible on Switch 2), **$39.99 USD** base game + modest DLC packs (*Monster Whisperer* $6.99, *Love Chronicles* $4.99, cosmetics) and 12-month Xbox Game Pass inclusion (Jun 2024–Jun 2025). `[S01][S03][S09]` |
| **Measurement period** | October–November 2020 Kickstarter through May 2022 EA, November 2023 1.0, 2024 DLC/Game Pass window, and late-2026 long-tail telemetry (through December 25, 2026). `[S01][S02][S09]` |
| **Metric and currency** | Official development budget & Kickstarter pledges (USD); official combined franchise unit milestone (*Portia* + *Sandrock*); observed Steam CCU (`1084600`); third-party Steam unit & unadjusted gross estimates (USD); follow-up *Evershine* Kickstarter benchmark (USD). Standalone *Sandrock* audited revenue and Game Pass deal value are undisclosed. `[S02][S09]` |
| **Reported results** | Disclosed budget **~$12 million USD** (Pathea Q&A during *Evershine* campaign) `[S09]`; Kickstarter raised **$524,770** from **9,915 backers** (Oct–Nov 2020) `[S02]`; **3.5M+ combined franchise copies** across *My Time at Portia* (previously 1.7M+) + *My Time at Sandrock* (2024 Pathea press release) `[S09]`; Steam CCU peaks **21,778** (May 2022 EA) and **19,708–19,735** (Nov 2023 1.0) with steady **1.4k–3.9k** long tail through 2024–2026 `[S09]`; successor *My Time at Evershine* Kickstarter raised **$2,901,842** from **33,933 backers** (Sept–Oct 2024, ~5.5× *Sandrock*) `[S09]`. |
| **Estimated revenue** | **All-platform lifetime unadjusted gross revenue (Low / Base / High):** **$30M / $42M / $50M+ USD** across **1.2M / 1.6M / 1.85M+** estimated *Sandrock* copies (PC + consoles + paid DLCs, excluding private Xbox Game Pass licensing fee) `[S09]`. |
| **Method and assumptions** | Reconciles official 3.5M+ combined franchise sales (subtracting *Portia*'s 1.7M+ baseline → ~1.5M–1.8M+ *Sandrock* by 2024, growing toward ~1.6M–1.85M+ by late 2026) with Steam trackers (~1.2M Steam units). Bounded arithmetic uses monotonically increasing illustrative blended gross realizations net of regional pricing (heavy Chinese/Asian Steam volume), Early Access pricing, and 30%–50% discounts: **Low** `1.2M × $25.0 = $30M` (Steam floor conservatively realized); **Base** `1.6M × $26.25 = $42M` (all-platform base + modest DLC); **High** `1.85M × $27.0 ≈ $50M+` (all-platform + DLC upside). **Explicit reconciliation vs. Steam trackers:** Steam Revenue Calculator / Gamalytic cite `~$47.8M` for Steam alone by applying near-MSRP `$39.99` across ~1.2M units without heavy regional-price or discount compression; this dossier treats `$47.8M` as an upper-bound unadjusted Steam ceiling rather than net cash, notes that **Valve/console ~30% cuts, Focus/PM publisher shares, VAT, and refunds are NOT deducted from gross**, and flags that Steam trackers rely on **correlated review-count models** `[S01][S09]`. |
| **Confidence and uncertainty** | **High confidence** in strong commercial ROI over the disclosed ~$12M budget and franchise brand demand (corroborated by the $2.9M *Evershine* Kickstarter; exact net margins after Focus/PM publisher shares remain private); **moderate precision** on exact PC vs. console unit split and Game Pass payout. |
| **Costs and sustainability** | ~$12M Chongqing AA budget (~100–160+ staff) avoids Western AAA burn while supporting multi-platform polish, dual EN/CN voice acting, and 100+ hours of authored content; finite v1.4 roadmap completion avoided perpetual MMO server drag `[S01][S07][S09]`. |
| **Judgment** | **Clear commercial and brand-building success for Pathea Games and publishing partners.** Comfortably multiplied a ~$12M AA budget across $30M–$50M+ in gross sales + Game Pass while lifting brand equity 5.5× into *My Time at Evershine* `[S09]`. |

### Economic explanation

*My Time at Sandrock* proves the **huge commercial power of a ~$12M AA single-player life-sim RPG**—comfortably multiplying its budget across Steam and consoles (~$30M–$50M+ all-platform gross band), modest $5–$7 narrative/pet DLCs, and a 12-month Xbox Game Pass deal while driving a $2.9M sequel Kickstarter `[S01][S03][S09]`. Unlike *Palia*'s $49M live-service MMO burn, Pathea's $39.99 complete-campaign model avoided permanent server burn and cash-shop resentment, earning **~94% English Steam approval** `[S22]`.

---

## 12. Reception, player testimony, and enjoyment vs. abandonment (R12)

### Named Written Editorial Reviews
*Aggregate scores: **Metacritic 80/100 (PC & PS5)**, **64/100 (Nintendo Switch)**; **OpenCritic ~75/100 ("Strong")** `[S10]`.*

1. **IGN — Miranda Sanchez (November 9, 2023, PC — `8/10`, *"Great"*):** Celebrated huge QoL leaps over *Portia*, rewarding crafting/gathering loops, humor, and *"golden personalities"* of townsfolk; criticized basic dungeons and average combat `[S11]`.
2. **Nintendo Life — Mitch Vogel (November 1, 2023, Switch — `5/10`):** Enjoyed the core loop but penalized severe Switch launch downgrades (muddy visuals, stutter, long loads) `[S12]`.
3. **Nintendo World Report — J.P. Corbran (November 2, 2023, Switch — `8.5/10`):** Strongly endorsed the town-building hook and deep community content even on Switch `[S13]`.
4. **TechRaptor — Courtney Ehrenhofler (November 6, 2023, PC — `9/10`):** Praised the vast 100–150h story campaign, memorable cast, and deep world progression despite minor bugs `[S14]`.
5. **COGconnected — Zane Wong (November 2, 2023 — `85/100`) & Noisy Pixel — Nathan Mejia (November 1, 2023 — `9/10`):** Praised industrial salvaging over routine farming and streamlined *Portia* QoL refinements `[S15][S16]`.
6. **GodisaGeek — Chris White (November 1, 2023 — `8/10`):** Lauded approachable onboarding across deep overlapping systems despite occasional jank `[S17]`.
7. **RPGamer — Alex Fuller (January 2, 2024, PS5 — `3.5/5`):** Praised feel-good desert reclamation and lovable cast while critiquing uninspiring combat and a meandering final act `[S18]`.
8. **Siliconera — Jenni Lada (November 3, 2023, Switch — Unscored), VG247 — Kelsey Raynor (November 1, 2023 — Unscored), & Rock Paper Shotgun — Steve Hogarty (May 23, 2022 Early Access — Unscored):** Praised rich writing and content density while flagging Switch compromises and early system overwhelm `[S19][S20][S21]`.

### Steam Player Testimony (`App ID 1084600`)
- **Standing:** **~29,000+ total reviews** — **~88% All-Language ("Very Positive")** / **~94% English-Language ("Very Positive")** (SteamDB Wilson ~86.4%); Recent ~79–80% Mostly Positive `[S22]`.
- **Most Praised:** 100-hour payoff visibly transforming a desert town, unforgettable hilarious/heartfelt NPCs and romances (Logan, Fang, Unsuur), linked-chest crafting, and native clock-speed slider `[S04][S22]`.
- **Top Criticisms:** Separate storyless co-op mode disappointing Kickstarter co-op expectations; rough day-one Switch performance; lengthy grind / slow-burn pacing feeling like a second job to casual players `[S05][S12][S22]`.

### Why play is enjoyable, compelling, repetitive, or abandoned
- **Enjoyment loop:** Watching an arid dustbowl physically green over 100 hours alongside hilarious, heartfelt townsfolk whose friendships ripple across social circles—smoothed by top-tier QoL (linked chests, adjustable clock speed, save-anywhere) `[S04][S06][S11]`.
- **Repetition & abandonment:** Late-act commission fatigue, repetitive Hazardous Ruin combat, rough Switch 1 launch performance, and disappointment from co-op buyers expecting shared story play drive the primary drop-off points `[S05][S12][S18][S22]`.

---

## 13. Creation, modding, and R15 investigation (R15)

- **Screening Verdict:** **`yes` (Windows PC / Steam Deck via Nexus Mods; zero modding on PlayStation 5, PS4, Xbox One/Series X|S, or Nintendo Switch / Switch 2; assessed December 25, 2026)** — Active unofficial PC Unity modding ecosystem on **Nexus Mods** (~180–190 published mods, ~750,000 unique downloads) despite **zero official Steam Workshop or SDK** `[S23]`.

### 1. Three-level creation distinction & platform vs. creator boundary
- **Level 1 — In-Game Building & Blueprinting:** Players customize multi-room homes, Factories, and Greenhouses using Home Editing tools and shareable workshop house blueprints `[S04][S23]`.
- **Level 2 — Community Loader & Framework Layer:** Modern PC installs rely predominantly on **BepInEx 5 (64-bit)** (supplanting older `SRModLoader` `.srmod` workflows, though `SRModLoader` retains niche Steam Deck/Linux familiarity) paired with shared dependency ***S-Framework*** authored by **`s1zau`** (~162,900+ total downloads / ~64,600 unique), which anchors the *Your Time at Sandrock (YTAS)* suite `[S23][S24]`.
- **Level 3 — Harmony C# Gameplay, Romance & Audio Overhauls:** Compiled DLL plugins inject Harmony patches directly into Unity Mono assemblies to lift monogamy/jealousy caps, alter workshop mechanics, unlock grid rules, and restore cut/unvoiced audio `[S24]`.

| Platform / engine provides (*Sandrock* / Pathea Games) | Creator / modder must supply |
| --- | --- |
| Unencrypted Unity Mono runtime binaries and native Workshop House blueprint import/export `[S01][S23]` | Third-party **BepInEx 5** loader, Harmony patching, and shared ***S-Framework*** hook layer `[S23][S24]` |
| Concluded v1.4 single-player codebase (eliminating late-lifecycle patch churn after late 2024) `[S03]` | All UI/romance/QoL plugin code, manual installation instructions, and compatibility maintenance `[S24]` |

### 2. Mod taxonomy, scope, and creation workflows
- **Four dominant categories:** (a) **Relationship & romance rule mods** (polyamory, jealousy toggles, marriage tweaks); (b) **Workshop & combat QoL** (ruin auto-sweeps, animation speedups, machine/water tweaks); (c) **Building & placement freedom** (lifting shelving/grid limits); and (d) **Audio/cosmetic restorations** (restoring unvoiced NPC lines) `[S24]`.
- **Constructed novice player workflow (noting Vortex friction):** Because **Vortex automated deployment frequently mis-paths BepInEx 5 plugin folders** in *Sandrock*, community guides recommend **manual installation** (extracting BepInEx 5 into the game root, dropping ***S-Framework*** + `.dll` plugins into `BepInEx/plugins/`, launching once, and pressing **`F4`** in-game to open the *S-Framework* mod menu or **`F1`** for the standard BepInEx Configuration Manager) `[S23][S24]`.
- **Constructed expert creator workflow:** Inspect Sandrock's Unity Mono `Assembly-CSharp.dll` with a decompiler, write a C# Harmony plugin referencing ***S-Framework*** hooks, compile against BepInEx 5, test locally across single-player saves, and publish source/binaries to Nexus Mods; community mod authors own all plugin bug reports while Pathea Games owns unmodded base-game bugs `[S23][S24]`.

### 3. Concrete verified Nexus Mods profiles

| Mod & creator | Category | Downloads & what it changes |
| --- | --- | --- |
| ***S-Framework*** (**`s1zau`**) `[S24]` | Shared core dependency | ~162,900+ total / ~64,600 unique downloads; provides unified hook/config plumbing powering the *Your Time at Sandrock (YTAS)* plugin family. |
| ***S - Lovers*** (`[Ytas] Lovers`, **`s1zau`**) `[S24]` | Romance overhaul | ~61,500+ total / ~38,500 unique downloads; lifts *Sandrock*'s strict monogamy/jealousy lockouts so players can romance or marry multiple of the 21 candidates in one 100-hour playthrough. |
| ***No Shelving Restrictions*** (**`SyntheticDirective`**) `[S24]` | Building / decor freedom | Removes placement and grid restrictions on indoor shelving and furniture displays. |
| ***Ruins Speedrun - Auto Clear and Floor Skip*** (*Auto-Sweep* toggle) & ***Just Critters*** *(author handles unverified in retrieved excerpts)* `[S24]` | QoL / pacing | Skip tedious re-clears of completed ruin floors and speed up repetitive gathering/pet animations. |
| ***Voice Acting Unlocker*** (**`Doremi` / `DoremiMajo`**) `[S24]` | Audio restoration | Restores/unlocks additional voice lines for Pen, Miguel, Burgess, Pablo, Venti, and Justice. |

### 4. Compatibility, conflicts, save durability, and multiplayer failure modes
- **Save-removal hazard (*S - Lovers*):** Installing multi-spouse/polyamory plugins mutates active romance and marriage state inside save files; **removing *S - Lovers* mid-save risks broken household flags, bugged spouse beds, or soft-locked romance quests** unless players back up saves or revert extra relationships cleanly first `[S24]`.
- **Multiplayer incompatibility:** BepInEx / *S-Framework* gameplay DLLs are **strictly incompatible with dedicated-server *My Time at Sandrock Online*** and function only in single-player PC builds `[S05][S23]`.
- **Patch churn → late stability:** Early Access and v1.0–v1.4 patches repeatedly broke Harmony offsets, requiring volunteer recompiles; concluding the single-player roadmap after v1.4 finally gave the PC mod stack lasting durability `[S03][S23]`.

### 5. Ecosystem governance, distribution, permissions, and IP/safety
- **Nexus Mods stewardship:** Nexus Mods provides centralized virus scanning, version history, and per-author permission flags (asset/code reuse, redistribution), while Pathea Games maintains a quiet hands-off tolerance without formal endorsement `[S23]`.
- **Asset & safety boundary:** Compiled C# Harmony DLLs execute unrestricted arbitrary code inside the player's PC process, and restoration mods like *Voice Acting Unlocker* operate strictly on locally installed game files rather than redistributing copyrighted audio independently `[S24]`.

### 6. Creator & platform incentives
- **Volunteer-driven niche economy:** Modders such as `s1zau` build and maintain shared frameworks largely out of personal passion for 100-hour replayability, supplemented only modestly by **Nexus Mods Donation Points** and optional Ko-fi tips—with zero official monetary backing from Pathea `[S23][S24]`.
- **Signal for the developer:** Huge demand for *S - Lovers*, *Auto-Sweep*, and *No Shelving Restrictions* serves as free product telemetry highlighting exact late-game pain points for sequel *My Time at Evershine* `[S09][S24]`.

### 7. Transferable principles & explicit Open Legend boundaries
- **High-value transfer:** Unofficial *Sandrock* mods prove players immediately reach for **relationship-rule flexibility**, **building placement freedom**, and **repetitive-chore relief** when a cozy RPG runs 100+ hours `[S24]`.
- **Hard Open Legend boundaries:** Open Legend explicitly prohibits arbitrary C#/Harmony DLL injection and untrusted executable plugins, keeping authored world rules strictly inside validated trusted data families ([Boundaries](../../../../AGENTS.md#boundaries))—and during active development rejects legacy save-migration or backward-compatibility adapters ([Development save policy](../../../../AGENTS.md#development-save-policy)).

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *My Time at Sandrock* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Visible physical transformation of a shared town over time** (bridges, water towers, greening desert, tunnels) | Make practical building and cooperation leave durable, visible changes across Open Legend's landscape and settlements so players feel genuine civic pride | Do not lock physical world transformation exclusively behind linear, single-protagonist scripted quest gates | [Editable shelters](../../../../docs/worlds/base/editable-shelters.md) · [Worlds and belonging (strategic direction)](../../../../docs/product-scalability/worlds-and-belonging.md) · [Community casebook](../../../../docs/features/npc-behavior/community.md) · [Landscape](../../../../docs/worlds/base/landscape.md) |
| **Social-network RP ripples & weekly *Fireside Meetings*** | Propagate reputation, kindness, betrayal, and marriage/fallout organically across friends and family webs, reinforced by communal town gatherings | Do not reduce complex social fallout to static numeric point deductions or a single shop-bought "Apology Bear" reset | [Social](../../../../docs/worlds/base/social.md) · [Social gatherings (selected design DG18)](../../../../docs/worlds/base/social-gatherings.md) · [Compelling characters](../../../../docs/projects/compelling-characters-feature-spec.md) |
| **Environmental resource scarcity (*Dew* pre-noon evaporation, *Sandstorms*, *Biocrust*) + strong QoL** (linked storage, speed slider) | Ground craft bottlenecks in tangible regional ecology while keeping inventory and workshop UI legible—preserving physical container custody and Open Legend's God-only game-speed boundary | Never let repetitive commission chores turn community rebuilding into a 100-hour checklist slog, and do not copy player-facing time-speed controls or remote magic storage | [Changing supplies (proposed DG19)](../../../../docs/worlds/base/changing-supplies.md) · [Camp containers](../../../../docs/worlds/base/camp-containers.md) · [UI design brief](../../../../docs/ui-design-brief.md) · [Simulation time](../../../../docs/simulation-time.md) |
| **Two-years-late co-op fork forcing a separate storyless mode** | Validates Open Legend's core decision to build deterministic simulation and multiplayer authority cleanly from the start | Never defer multiplayer architecture until single-player scripts make seamless co-op impossible | [Multiplayer authority](../../../../docs/projects/completed/multiplayer-authority-feature-spec.md) · [Participants and world travel (proposed DG29)](../../../../docs/projects/participants-and-world-travel-feature-spec.md) · [Architecture](../../../../docs/architecture.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (Pathea Games/Focus/PM Studios, Unity, Steam `1084600`, $524k Kickstarter, May 2022 EA → Nov 2023 1.0 → May 28, 2024 SP v1.3 vs. June 19, 2024 *Sandrock Online* v1.2.0 Cross-Play → Oct 2024 v1.4, Xbox Game Pass) |
| **R02** | §2 (salvage/water tank/dew evaporation/sandstorms, 5 civic megaprojects, Biocrust farming, Break combat, Factory/Rosy, QoL leaps, separate *Sandrock Online* split, absences) |
| **R03** | §3 (desert scarcity, civic transformation, social economy & RP ripples) |
| **R04** | §4 (dynamic market swings, forgiving stakes vs divorce social fallout, replayability & 100h pacing drag) |
| **R05** | §5 (6 constructed situations including pre-noon dew arbitrage, sandstorm maintenance, RP ripples/reverse confession, desert greening, split-co-op backlash, and Switch launch downgrade) |
| **R06** | §6 (39 NPCs, 21 romance candidates, social-network ripples, Fireside Meetings, 7 festivals, separate 4-player co-op) |
| **R07** | §7 (desert-punk visual craft vs Switch 1 gap, Claude Ruelle/Helin OST, dual EN/CN voice cast, QoL feel) |
| **R08** | §8 (spoiler warning; Day of Calamity, Church of the Light vs Research Center, Logan/Matilda/Pen/Miguel/Yan betrayal & redemption, *Portia* crossovers) |
| **R09** | §9 (~100–160+ Chongqing staff, ~$12M budget, multiplayer architecture lesson applied to *Evershine*) |
| **R10** | §10 (Kickstarter → EA → multi-platform retail + Game Pass flywheel) |
| **R11** | §11 (full 9-field October 13 commercial table + economic explanation: ~$12M budget, 3.5M combined franchise sales, reconciled $30M–$50M+ all-platform gross vs. $47.8M unadjusted Steam tracker, $2.9M *Evershine* Kickstarter) |
| **R12** | §12 (11 individually cited named written reviews across IGN, Nintendo Life, NWR, TechRaptor, COGconnected, Noisy Pixel, GodisaGeek, RPGamer, Siliconera, VG247, RPS [unscored] + 29k Steam 94% EN / 88% all-language sentiment & enjoyment/abandonment analysis) |
| **R13** | §14 (Open Legend transfer table mapped to existing owner docs) |
| **R14** | §15 (coverage map, reading routes, annotated source register `[S01]`–`[S24]`, retrieval boundary) |
| **R15** | §13 (full 7-part R15 investigation: PC-only/date gate, ~180–190 Nexus mods, BepInEx 5 vs. SRModLoader, Vortex pathing warning & `F4` menu, `s1zau` *S-Framework* & *S - Lovers* save-removal risk, *Sandrock Online* incompatibility, governance/incentives, Open Legend boundaries) |

### Reading routes
- **Fast route (5 minutes):** §1 (timeline & publishers), §2 (water scarcity, town transformation & co-op split), §5 (situations 1, 3, and 5), §11 ($12M AA ROI), and §14 (Open Legend lessons).
- **Social-graph & town-renewal study:** §§2, 6, 8, and §13 (all 7 R15 parts: RP ripples, Fireside Meetings, ideological factions, and *S - Lovers* modding demand).

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary: External facts gathered via grounded web search summaries on December 25, 2026 without live client execution or direct out-of-sandbox page scraping. Verified outlets, authors, dates, App IDs, and domains are cited without fabricating URL slugs.*

- **[S01]** Steam Store (`steampowered.com`, App ID `1084600`), Focus Entertainment (`focus-entmt.com`), Wikipedia, & Gematsu: Pathea Games (Zifei Wu, Xu Zhi) / Focus / PM Studios / DMM / GSE publishing, Unity, May 26, 2022 EA, Nov 2, 2023 1.0, PS4 Sep 13, 2024, $39.99 MSRP, Switch 2 backward compatibility.
- **[S02]** Kickstarter & BackerKit (`backerkit.com`): October 26 – November 22, 2020 campaign raising **$524,770** from **9,915 backers**.
- **[S03]** Steam News, Xbox Wire, & TrueAchievements: Single-player **v1.3 (May 28, 2024)** + *Monster Whisperer* DLC ($6.99); ***Sandrock Online* v1.2.0 Cross-Play (June 19, 2024)** & 12-month Xbox Game Pass run (Jun 19, 2024 – Jun 15, 2025); single-player **v1.4 (Oct 2024)** + *Love Chronicles* DLC ($4.99) & Portia bus line.
- **[S04]** `mytimeatsandrock.org` & Fandom Wiki: Water Tank & pre-noon Dew Collectors, Sandstorms & Feather Duster, 5 civic megaprojects, Straw Grids → Biocrust, Break combat, Factory/Greenhouse/Rosy AI helper, linked storage, `0.6x` game speed slider floor, market swings (`-20%` to `+20%`).
- **[S05]** Pathea dev blogs & Steam News: Architectural explanation of why *My Time at Sandrock Online* launched as a separate dedicated-server prequel mode after netcode began ~2 years into single-player production.
- **[S06]** Fandom Wiki & *CasualGameGuides*: 39 befriendable residents, 21 romance candidates, social-network RP ripples, reverse confessions, strict monogamy/Apology Bear/Broken Mirror divorce, Sunday Fireside Meetings, 7 festivals.
- **[S07]** Apple Music / Steam OST credits & Wikipedia: Composers **Claude Ruelle** and **Helin**; dual English/Chinese voice cast (Mike Ciporkin, Jonathan Bullock, Hayley Nelson, Steven McKinney, Alex Ross).
- **[S08]** Fandom Wiki & lore archives: Day of Calamity, Age of Corruption, J. Peach, Church of the Light vs. Director Qi's Research Center, Logan/Matilda ("Tiger")/Pen/Miguel/Yan/Wei conspiracy, and *Portia* crossovers.
- **[S09]** Pathea Kickstarter Q&A, BusinessWire, SteamDB, SteamCharts, Gamalytic, Steam Revenue Calculator, & BackerKit: **~$12M budget**, **3.5M+ combined *Portia*+*Sandrock* sales**, ~1.2M / ~$47.8M unadjusted Steam gross estimate, `21,778` EA / `19,735` 1.0 CCU peaks, and **$2,901,842 *Evershine* Kickstarter** (33,933 backers).
- **[S10]** Metacritic (`metacritic.com`, `80` PC/PS5, `64` Switch) & OpenCritic (`opencritic.com`, `~75` "Strong").
- **[S11]** *IGN* — **Miranda Sanchez** (November 9, 2023, PC, **8/10**, *"Great"*, `ign.com`).
- **[S12]** *Nintendo Life* — **Mitch Vogel** (November 1, 2023, Switch, **5/10**, `nintendolife.com`): Switch launch technical downgrade critique.
- **[S13]** *Nintendo World Report* — **J.P. Corbran** (November 2, 2023, Switch, **8.5/10**, `nintendoworldreport.com`).
- **[S14]** *TechRaptor* — **Courtney Ehrenhofler** (November 6, 2023, PC, **9/10**, `techraptor.net`).
- **[S15]** *COGconnected* — **Zane Wong** (November 2, 2023, **85/100**, `cogconnected.com`).
- **[S16]** *Noisy Pixel* — **Nathan Mejia** (November 1, 2023, **9/10**, `noisypixel.net`).
- **[S17]** *GodisaGeek* — **Chris White** (November 1, 2023, **8/10**, `godisageek.com`).
- **[S18]** *RPGamer* — **Alex Fuller** (January 2, 2024, PS5, **3.5/5**, `rpgamer.com`): Desert reclamation praise vs. combat and Act 3 pacing drag.
- **[S19]** *Siliconera* — **Jenni Lada** (November 3, 2023, Switch, unscored, `siliconera.com`): *"Rocky on the Switch"* technical evaluation.
- **[S20]** *VG247* — **Kelsey Raynor** (November 1, 2023, unscored, `vg247.com`).
- **[S21]** *Rock Paper Shotgun* — **Steve Hogarty** (May 23, 2022 Early Access, **unscored**, `rockpapershotgun.com`).
- **[S22]** Steam Store (`steampowered.com`) & SteamDB (`steamdb.info`): ~29,000+ total reviews (~88% all-language / ~94% English Very Positive; SteamDB Wilson ~86.4%; Recent ~79–80% Mostly Positive), co-op split & pacing sentiment drivers.
- **[S23]** Nexus Mods *Sandrock* Hub (`nexusmods.com`) & Steam Community guides: ~180–190 mods (~750k unique downloads), BepInEx 5 (64-bit) vs. legacy SRModLoader, Vortex pathing issues & manual `F4` *S-Framework* / `F1` BepInEx Config Manager workflow, single-player-only compatibility.
- **[S24]** Nexus Mods individual listings (`nexusmods.com`): **`s1zau`**'s ***S-Framework*** (~162.9k total / ~64.6k unique) and ***S - Lovers*** (`[Ytas] Lovers`, ~61.5k total / ~38.5k unique, plus save-removal warning), *No Shelving Restrictions*, *Auto-Sweep*, *Just Critters*, and *Voice Acting Unlocker*.
