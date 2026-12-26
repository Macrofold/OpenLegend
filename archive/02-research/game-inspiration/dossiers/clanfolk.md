# Clanfolk — Game Research Dossier (G212)

[Library](../README.md) · [Roster](../research-roster.md) · [Requirements](../research-requirements.md) · [Run ledger](../research-progress-openlegend-adjacent-2026-12-25.md)

---

## 1. Identity, versions, and scope (R01)

- **Title:** *Clanfolk* (Steam App ID `1700870`; Demo App ID `1726830`) `[S01]`
- **Developer:** **MinMax Games Ltd.** (British Columbia, Canada; founded 2009 by ex-Radical Entertainment veterans **Andrew "Blorf" Hume** and **Richard Clifford**, creators of *SPAZ* and *SPAZ 2*). *Clanfolk* is built **solo by Andrew Hume** (code, design, 2D art, historical research) with contracted soundtrack by **Michael W. Pflug** `[S01][S02]`
- **Publisher:** **Hooded Horse** (anti-recoup indie publisher led by CEO Tim Bender, providing 14+-language localization, marketing, regional pricing, and patient no-crunch Early Access) `[S01][S08]`
- **Engine & Platforms:** **Unity (compiled with IL2CPP)**, Windows PC natively via **Steam** (playable on Linux and Steam Deck via Proton; no native macOS, Linux, GOG, or EGS builds) `[S01]`
- **Release, Pricing & 2022–Late 2026 Early Access Status:**
  - **July 14, 2022:** Steam Early Access launch at **$19.99 USD** `[S01]`
  - **January 2024:** Planned transparent price step-up from **$19.99 → $29.99 USD** after 18+ months of expansion (discounted up to 50% off during seasonal sales) `[S01]`
  - **Late December 2026 Status:** Still in **active Early Access (~4.45 years / 21 major updates)** with no rigid 1.0 stamp; **Update 21 (*Taxation, Currency & Security*)** is completing Testing Branch toward Default Branch rollout in late December 2026 / early January 2027 `[S03]`
- **Key Early Access Milestones (Updates 1–21):** Launch already included 4 seasons, Idea Unlock Tree, multi-generational lifecycle, wells, ice rooms, looms, bog-iron bloomeries, livestock, and Vacancy Sign innkeeping. Major additions across 2022–2026 include *Cats and Rats* (U7), *Bogs & Bagpipes* (+31 Scottish clans, U8), optional *Idea Points* (U9), *Deerhounds & Wolves* (U10), *Work/Home Zones* (U11), *Hearth & Home* 14th-c. crops/pottage/haggis (expanding to 73 historical Scottish clans, U12), *Story Generator* & Unity upgrade (U13), *Negotiation System, Beavers & Rivers* (U14), *Clan Chiefs, Interpersonal Opinions, Memories & Grief/Wake Tables/Tombs* (U15, Sep 2024), *Seasonal Flooding & Caves* (U16, Mar 2025), ***World Map (500+ hexes) & 100+ Expeditions*** + 60–70+ early crafting stations (U17, May 2025), ***Renown, Secondary Settlements & Beekeeping/Mead*** (U18, Jan 16, 2026), *Tables/Chairs, Planning Mode & Chief Laws* (U19, May 9, 2026), ***Simulated Bears*** with habituation & non-violent standoffs (U20, Jul 11, 2026), and ***Tally Sticks, Coin Coffers, Hidden Stashes & Shire-Reeve Taxation*** (U21, late Dec 2026) `[S03]`.

---

## 2. Core mechanics and design absences (R02)

*Clanfolk* adapts the *RimWorld* colony-sim lineage into a **strictly zero-combat, historically grounded 14th-century Scottish Highlands multi-generational family homestead simulator** where **winter and nature are the sole adversaries** `[S04]`.

### Core Systems
1. **Zero-Combat / Nature-as-Only-Enemy Design:**
   - Zero human raids, zero wars, zero turret defense grids. Removing violent wipes gives players calm space to bond emotionally with elders, parents, and children across generations—making winter freezes, floods, and old-age bereavement hit harder `[S04]`.
   - Predators act strictly as naturalistic ecological hazards: **wolves** threaten livestock (deterred by bonded **deerhounds**), while Update 20 **bears** follow habituation and food-conditioning drives (raiding trash/beehives) with non-violent standoffs, playing-dead behaviors, and an optional disable toggle `[S03][S04]`.
2. **Organic *Idea Unlock Tree* & Learning-by-Doing Skills:**
   - Rather than staffing static *RimWorld* research desks, clan members unlock crafting **Ideas** automatically by gathering, handling, or processing prerequisite raw materials (reeds, peat, clay, flax, bog iron); an optional **Idea Points** mode (Update 9) lets veterans pace unlocks manually `[S04]`.
   - **16 Skills** level up organically by doing (*Morrowind*-style), doubled by positive skill affinities and juvenile **"kid brain"** learning multipliers `[S05]`.
3. **Four Harsh Seasons & First-Winter Crucible:**
   - **40-day year** (10 days per season: Summer → Fall → Winter → Spring). Players race through Summer and Fall to insulate walls (wattle-and-daub → peat brick → timber → stone), roof buildings, harvest/dry/smoke food, stack peat/firewood, stockpile hay, weave wool/linen winter gear, and build **wall-vented thermal zones** and **ice rooms** before lakes freeze solid `[S04]`.
4. **Multi-Generational Bloodline & Lifecycle (~212–288 Days Natural Lifespan):**
   - **Baby (0–20d):** Crawls, fully dependent on caretakers → **Juvenile (20–60d):** Light tasks, accelerated "kid brain" learning, locks in permanent **Traits** at life transitions → **Adult (60–~248d):** Full labor, marriage, childbearing, expeditions → **Senior (final 24–36d):** Visible countdown Age bar leading to *Death's Door*, **Wake Table mourning, grief states, and Tomb burial** `[S04][S05]`.
5. **Innkeeping, Hired Workers, World Map & Medieval Taxation:**
   - **Vacancy Sign** attracts passing **Travelers** paying silver for warm beds and meals (turning homesteads into medieval inns); **Job Board** hires neighboring-clan laborers (~40 coins + daily wages/board) whose satisfaction bar (`10,000/10,000`) enables permanent recruitment and **marriage proposals** directly through the worker's interface `[S04]`.
   - Late-EA depth adds a **500+ hex World Map & 100+ Expeditions** (Update 17 — learning advanced tech like steelmaking from neighboring castles), **Secondary Settlements & Beekeeping/Mead** (Update 18), and Update 21's physical coins, **Tally Sticks**, hidden floor-medallion stashes, room security, and **Shire-Reeve** wealth assessment `[S03][S04]`.

### Explicit Design Absences
- **Zero combat, warfare, raids, or military tech trees** `[S04]`.
- **Zero multiplayer** (strictly single-player) `[S05]`.
- **Zero anachronistic Scottish clichés (1300s accuracy):** Explicitly confirmed in Update 12 (*Hearth & Home*), **potatoes ("tatties")** are deliberately excluded because they reached Scotland ~400 years later in the 1700s; similarly, fermented drink centers on **mead** via Update 18 beekeeping rather than whisky *(whose absence reflects community historical discussion around Scotland's first documented 1494 Exchequer Rolls aqua vitae record)* `[S03][S06]`.
- **No official Steam Workshop during Early Access** (deliberately deferred by the solo developer to avoid mod-breakage support overload; Unity IL2CPP further limits casual modding) `[S19]`.

---

## 3. Items, entities, and systemic composition (R03)

| System Layer | Representative Entities & Items | Systemic Coupling |
| --- | --- | --- |
| **Thermal & Survival Architecture** | Wattle/peat/timber/stone walls, thatch/slate roofs, fireplaces/peat stoves, **wall vents**, **ice rooms**, rain/darkness penalties, caves/overhangs `[S03][S04]` | Spatial building layout directly controls bedroom warmth, summer ice preservation, and overnight auto-stoking below 5°C. |
| **14th-Century Homestead Ecology** | Peat bogs, oats/barley/flax/heather/kail/neeps/onions/broad beans, perpetual **pottage**, **bannocks, brose, haggis**, cattle/sheep/goats/pigs/chickens, **cats** (vs rats), **deerhounds** (vs wolves), **skep beehives/mead** `[S03][S04][S06]` | Interlocks flora, pest control, predator deterrence, river-flood soil fertility, and preservation into one authentic 1300s survival web. |
| **Bloodline & Social Web** | 4 Life Stages, **Clan Chief**, inherited quirks, interpersonal **Opinions & Memories**, **Negotiation stats** (Patience, Authority, Courage, Persuasion, Intimidation), **Wake Table & Tombs**, **Chief Laws** `[S03][S04][S05]` | Makes elders, juveniles, hired workers, and guests feel like a genuinely connected family rather than interchangeable pawns. |
| **Regional Economy & Fiscal Depth** | **Vacancy Sign**, **Job Board**, Seasonal Traders, **500+ hex World Map**, **Renown**, **Tally Sticks**, silver bars, hidden coin coffers, **Shire-Reeve** taxation `[S03][S04]` | Extends progression cleanly past Year-2 winter mastery into multi-settlement clan stewardship and medieval fiscal strategy. |

---

## 4. Fictional economy, progression, time, and loss (R04)

- **Self-Sufficiency → Hospitality → Regional Estate:** Early game runs almost entirely on physical subsistence and barter; placing a **Vacancy Sign** and **Job Board** transitions the homestead into a silver-earning medieval inn and employer, before Updates 17–21 open regional castle expeditions, secondary settlements, and **Shire-Reeve** wealth assessment using physical **Tally Sticks** and hidden stashes `[S03][S04]`.
- **Work Efficiency & Mood Leverage:** Needs (Hunger, Thirst, Warmth, Rest, Cleanliness, Light) drive a `0–10,000` **Mood Bar** and `0–10,000` **Work Efficiency** scaling labor speed from **50% up to 200%**—making communal dining at tables (*Ate At Table*), warm clothing, and hearth lighting huge productivity multipliers `[S05]`.
- **Separation from Real-Money Monetization:** *Clanfolk*'s in-world subsistence, barter, silver coin, and Tally Stick economy is strictly offline single-player and completely separate from its buy-to-play Steam Early Access pricing (**$19.99 USD** launch → **$29.99 USD** current), with zero paid DLC, zero microtransactions, and zero live-service fees `[S01][S03][S05]`.
- **Loss, Recovery & Restart Loop:** Rather than sudden military wipes, failure arrives gradually through freezing winters, spoiled food reserves, neglected babies/livestock, or the inevitable **Senior Age countdown** and mourning of founding grandparents `[S04]`. A catastrophic first-winter freeze can wipe a young clan (prompting players to restart on a fresh Highland seed with better thermal layouts or adjust starting Story Generator scenarios), while mature multi-generational estates transition smoothly across generations so long as at least one fertile bloodline branch survives `[S03][S04]`.

---

## 5. Worked cross-system gameplay situations (R05)

*All six situations below are constructed from verified systems documentation, patch logs, and reviews; they are not firsthand play logs.*

### Situation 1: Vent-Driven Thermal Engineering Through the First Highland Winter
- **Intention:** Keep a six-person founding clan and two babies warm through a sub-zero 10-day winter without burning through finite firewood `[S03][S04]`.
- **Conditions:** Early Autumn; dried peat bricks and wood stocked; clan relies on Update 3's smart overnight fire tending (`<5°C / 41°F`) `[S03][S04]`.
- **Actions:** Player clusters family bedrooms tightly around a central hearth room separated by **wall vents**, builds a separate insulated **ice room** to freeze winter lake ice for next summer's meat preservation, and weaves wool coats on looms `[S03][S04]`.
- **Interaction:** Central peat fire heat radiates efficiently through wall vents to warm sleeping kin (while unvented smithies stay safely cold without wasting fuel), keeping Mood well above the 5,000 neutral baseline (pushing toward 10,000 / *Joyous*) and Work Efficiency climbing toward 200% `[S03][S05]`.
- **Result:** Clan survives its first brutal winter intact with preserved food carrying into Spring thaw `[S04]`.
- **Next decision:** Convert spare rooms into guest quarters behind a **Vacancy Sign** to earn silver from Spring travelers `[S04]`.

### Situation 2: Turning a Hired Worker into a Permanent Clan Spouse
- **Intention:** Grow the clan's bloodline and bring skilled blacksmithing into Generation 2 `[S04]`.
- **Conditions:** Adult clan daughter needs an unrelated marriage partner; Job Board attracts a skilled neighboring laborer for 40 coins + daily wages `[S04]`.
- **Actions:** Player provides a warm private bed, dining table meals (*Ate At Table*), and fair tasks until the worker's **Satisfaction bar hits 10,000/10,000**, then proposes marriage directly through the worker's panel to pair them with the eligible clan daughter `[S03][S04]`.
- **Interaction:** High satisfaction converts temporary wage labor into permanent kin whose inherited quirks and interpersonal opinions weave directly into the family tree `[S03][S04]`.
- **Result:** Next generation inherits stronger craft affinities and watches elders work via juvenile "kid brain" learning multipliers `[S04][S05]`.
- **Next decision:** Prepare a **Wake Table** and stone **Tomb** as the founding grandparents enter their final Senior countdown `[S03][S04]`.

### Situation 3: Habituated Bear Standoff Around Skep Beehives (Updates 18 & 20)
- **Intention:** Harvest honey, beeswax candles, and **mead** without losing clan members to wildlife `[S03]`.
- **Conditions:** Update 18 beekeeping yard sits near an unguarded trash pile at forest edge; Update 20 simulated **Bear** becomes food-conditioned `[S03]`.
- **Actions:** Bear raids the skep hives; clan member triggers a non-violent bear standoff—backing away or playing dead while bonded **deerhounds** bark alarm—then cleans up waste and relocates hives inside fenced security `[S03][S04]`.
- **Interaction:** Wildlife behaves as believable ecological AI driven by hunger and habituation rather than scripted enemy raid waves `[S03][S04]`.
- **Result:** Beehives are protected through realistic pastoral management, zero combat micro needed `[S03]`.
- **Next decision:** Brew surplus honey into mead to trade on World Map castle expeditions `[S03]`.

### Situation 4: Shire-Reeve Wealth Assessment & Hidden Coin Hoards (Update 21)
- **Intention:** Protect accumulated clan silver and trade records from heavy medieval royal taxation `[S03]`.
- **Conditions:** Prosperous multi-year inn and secondary Highlands settlement draw the **Shire-Reeve** assessor; Update 21 models physical coins, silver bars, **Tally Sticks**, and room security `[S03]`.
- **Actions:** Clan Chief uses high **Negotiation** stats (Authority/Persuasion) during the visit while quietly tucking silver bars into decorative floor medallions with secret compartments `[S03]`.
- **Interaction:** Architecture, physical currency storage, and character negotiation traits interlock into authentic 14th-century fiscal strategy `[S03]`.
- **Result:** Clan preserves working capital to fund World Map steelmaking expeditions `[S03]`.
- **Next decision:** Establish a specialized secondary Highland settlement using accumulated **Renown** `[S03]`.

### Situation 5 (Failure / Counterexample): The Container-Spam & Late-Game Simulation Lag Wall
- **Intention:** Scale a thriving four-generation clan past 40 people and massive livestock herds `[S18]`.
- **Conditions:** Every raw item type prefers specialized baskets, racks, shelves, and stockpiles (*PC Gamer*: *"drowning in storage containers"*); Unity simulation ticks per-entity needs, pathing, opinions, and temperatures `[S11][S18]`.
- **Actions:** Player expands unchecked into dozens of specialized rooms and 40+ kin `[S18]`.
- **Interaction:** Granular container micromanagement mushrooms while Unity simulation speed lags noticeably past ~30–40 clan members plus large herds—forcing veterans to cap household sizes or marry excess kin outward `[S18]`.
- **Result:** Reveals the classic colony-sim scaling ceiling for solo-built simulations `[S18]`.
- **Next decision:** Keep settlements focused around ~15–25 beloved family members and split excess population into Update 18 **Secondary Settlements** `[S03][S18]`.

### Situation 6 (Limitation / Counterexample): The "Year-3 Ceiling" & Prolonged Early Access Drift
- **Intention:** Stay hooked for 200+ hours after mastering first-winter survival, or customize the game with Steam Workshop mods `[S18][S19]`.
- **Conditions:** Early 2022–2024 builds thinned out once winter stability was solved; meanwhile, solo dev Andrew Hume kept *Clanfolk* in Early Access past 4.4 years with no Workshop and Unity **IL2CPP** blocking casual C# modding `[S03][S18][S19]`.
- **Actions:** Player checks Nexus Mods expecting a *RimWorld*-sized mod library and finds only **2 mods total** (BepInEx IL2CPP pack + console tool) `[S19]`.
- **Interaction:** Hume's deliberate scope expansion (Updates 17–21 adding World Map, Bears, Taxation) brilliantly solved much of the Year-3 plateau, yet kept 1.0 and Steam Workshop perpetually over the horizon `[S03][S18][S19]`.
- **Result:** Demonstrates the double-edged sword of perfectionist solo Early Access: extraordinary authenticity and goodwill (91–93% Very Positive), paired with slow 1.0 closure and minimal mod ecosystem `[S18][S19]`.
- **Next decision:** Return for each major 3–4 month update while awaiting post-1.0 modding hooks `[S03][S19]`.

---

## 6. People, AI, social dynamics, and multiplayer topology (R06)

- **Strictly Single-Player Family Simulation:** Zero multiplayer; 100% of depth invests in autonomous family life `[S05]`.
- **Deep Priority & Social Stack:** *RimWorld*-style priority matrix upgraded with Task Chaining, Strict/Non-Strict per-unit toggles, Work/Home Zones, **Chief Laws**, Update 15 **interpersonal opinions/memories/grief/Wake Tables**, and Update 14 **Negotiation stats** (`Patience, Authority, Courage, Persuasion, Intimidation`) `[S03][S05]`.
- **Organic Mentorship:** Juveniles grow rapidly via "kid brain" learning multipliers and absorb traits across transitions, creating real generational storytelling without scripted quests `[S04][S05]`.

---

## 7. Art direction, audio, UI, and game feel (R07)

- **Utilitarian Highland 2D Clarity:** Layered top-down 2D sprites descended clearly from *RimWorld*'s legible grammar, softened by mossy greens, purple heather, tartan textiles, procedural grass/wild flora simulation (*GamesHub* profile), rain/flooding, and warm hearth glow `[S06][S16]`.
- **Audio & Scottish Folk Identity:** Original score by **Michael W. Pflug**, in-game **bagpipes and harps** (Update 8), and authentic recorded **Scottish red deer calls** `[S02][S06]`.
- **UI Trade-Off:** Clean priority/zone controls once learned, though early container proliferation and granular task toggles drew playful critique (*PC Gamer*) `[S11]`.

---

## 8. Lore, worldbuilding, and narrative structure (R08)

*(Historical simulation setting; Clanfolk has no linear scripted campaign to spoil.)*

- **Strict 1300s Historical Authenticity:** Set in the **14th-century Scottish Highlands** across **73 historical Scottish clans** (expanded via +31 new clans in Update 8 *Bogs & Bagpipes* and further additions through Update 12 *Hearth and Home*) with zero fantasy magic `[S03][S06]`.
- **Disciplined Period Accuracy:** Includes peat bricks, oats, barley, flax, kail, neeps, onions, broad beans, bannocks, brose, perpetual pottage, haggis, Samhain turnip lanterns, skep beekeeping/mead, and medieval **Tally Sticks & Shire-Reeves**—while explicitly excluding anachronistic **potatoes** (confirmed Update 12) and centering fermented drink on mead rather than later whisky `[S03][S06]`.
- **Emergent Narrative Framework:** Update 13's **Story Generator** weaves dynamic multi-step historical vignettes (e.g., *"Outcast Mother"*, habituated bears, tax collectors) directly onto each clan's unique family tree `[S03]`.

---

## 9. Production history, team, technology, and pivots (R09)

- **Solo Veteran Craftsmanship:** After shipping *SPAZ* and *SPAZ 2* as co-founders of MinMax Games, **Andrew Hume** and **Richard Clifford** split into solo projects (*Clanfolk* and *Golftopia*). What Hume initially scoped as a **14-month solo build** organically blossomed into a 4.5+ year historical simulation opus `[S01][S07]`.
- **Candid Solo-Dev Reality:** Hume openly told *PreMortem.games* that solo work grants total creative freedom yet feels **"very lonely"** without a co-designer to spar with, signaling plans to collaborate again post-*Clanfolk* `[S07]`.
- **Hooded Horse Alignment:** Partnering with Hooded Horse gave a solo developer 14-language localization, global regional pricing, no-crunch freedom, and developer-favorable (~65% non-recoup) revenue sharing `[S01][S08]`.

---

## 10. Marketing, distribution, and virality (R10)

- **Hooded Horse Strategy-Catalog Synergy:** Rather than paid ad blitzes, Hooded Horse paired a **permanent playable Steam Demo (`1726830`)** with cross-promotion across its deeply aligned colony/strategy catalog (*Manor Lords*, *Norland*, *Workers & Resources*, *Against the Storm*), driving **204,000+ wishlists** `[S01][S08][S09]`.
- **Transparent Update-Beat Cadence:** Public Testing Branch previews, candid developer roadmaps, and thematic named updates (U1–U21: *Bogs & Bagpipes*, *World Map*, *Bears*, *Shire-Reeve Taxation*) repeatedly earned organic coverage in *PCGamesN*, *Forbes*, and *GamesHub*—keeping sales steady across 4.4+ years of Early Access without relying on hype spikes `[S03][S15][S16][S17]`.

---

## 11. Commercial outcomes and economic analysis (R11 — Oct 13 Amendment)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *Clanfolk* (MinMax Games Ltd. / Hooded Horse; Windows PC via Steam Early Access, App ID `1700870`, free Demo `1726830`): **$19.99 USD** (Jul 2022–Dec 2023) → **$29.99 USD** (Jan 2024+), discounted up to 50% off during seasonal sales; zero paid DLC or microtransactions. `[S01]` |
| **Measurement period** | July 14, 2022 Steam Early Access launch through October 2024 official sales milestone and December 25, 2026 (~4.45 years of Early Access). `[S01][S08][S09]` |
| **Metric and currency** | Official publisher unit milestone (copies); observed Steam all-time peak CCU & wishlists; third-party Steam unit & unadjusted gross-revenue estimates (USD); public Hooded Horse publisher split terms. Exact lifetime revenue and post-Oct 2024 audited unit totals remain private. `[S08][S09]` |
| **Reported results** | **150,000+ copies sold** officially announced by Hooded Horse in **October 2024** `[S08]`; **204,000+ wishlists** tracked `[S09]`; all-time Steam peak **2,784 CCU** (July 17, 2022) `[S09]`; **~4,100+ Steam user reviews** (~91%–93% Very Positive overall; ~87% recent) `[S18]`. |
| **Estimated revenue** | **Lifetime Steam unadjusted gross revenue (Low / Base / High):** **$3.0M / $3.6M / $4.2M+ USD** across **180k / 214k / 245k+** estimated copies through late December 2026 (implying **~$1.2M–$1.8M+ estimated developer net** after Steam's 30% cut, VAT/refunds, and Hooded Horse's ~65% developer-favorable non-recoup share) `[S08][S09]`. |
| **Method and assumptions** | Anchors strictly on Hooded Horse's verified **150,000+ copy floor (October 2024)** plus ~26 months of subsequent Updates 16–21 sales trajectory (VG Insights / Sensor Tower model ~214k copies / ~$3.5M gross; naive list-price Boxleiter review-multiplier upper bounds reach ~$4.18M by applying $29.99 list without $19.99 EA or discount compression). Bounded arithmetic applies monotonically increasing illustrative blended gross realizations of **~$16.7 (low: 180k × $16.7 ≈ $3.0M)**, **~$16.8 (base: 214k × $16.8 ≈ $3.6M)**, and **~$17.1 (high: 245k × $17.1 ≈ $4.2M)** reflecting $19.99 early pricing, $29.99 step-up, regional pricing, and 50%-off discounts. **Tracker cross-check:** Gamalytic (~139.5k modeled units) and Raijin (~88k modeled units) visibly **undercount the verified October 2024 150k floor**, demonstrating how correlated review-count estimators can lag low-review-ratio cozy/strategy titles; Valve's ~30% cut and Hooded Horse's ~35% publisher share are NOT deducted from gross `[S01][S08][S09]`. |
| **Confidence and uncertainty** | **Very high confidence** in exceptional solo-developer profitability and the verified 150k+ sales floor; **moderate precision** on exact 2025–2026 cumulative net proceeds. |
| **Costs and sustainability** | **1 solo developer** (Andrew Hume) + contracted composer (Michael W. Pflug) + zero-recoup Hooded Horse publishing/localization `[S01][S02][S08]`. Ultra-lean fixed burn easily finances 4.5+ years of zero-crunch Early Access development `[S08]`. |
| **Judgment** | **Outstanding, ultra-profitable solo-indie success for MinMax Games and Hooded Horse.** Proves a modest 2,784 CCU peak can quietly build a multi-million-dollar long-tail franchise when overhead stays at one developer and community trust stays above 91% `[S08][S09][S18]`. |

### Economic explanation

*Clanfolk* is a **textbook proof of patient, low-peak, long-tail solo-indie economics**. Its all-time Steam peak was a modest **2,784 CCU**—tiny compared to *inZOI*'s 87k or *New World*'s 913k—yet by pairing **1 solo developer's overhead** with **91%–93% Steam approval**, a clean **$19.99 → $29.99** EA pricing arc, and Hooded Horse's non-recoup global publishing, it quietly cleared **150,000–214,000+ sales and ~$3.0M–$4.2M+ gross** `[S01][S08][S09][S18]`.

---

## 12. Reception, player testimony, and enjoyment vs. abandonment (R12)

### Named Written Editorial Reviews & Impressions
*Note: Metacritic and OpenCritic carried no formal critic aggregate score as of December 25, 2026 due to ongoing Early Access status (OpenCritic indexes individual early reviews such as Gaming Professors below) `[S13]`.*

1. **Rock Paper Shotgun — Brendan Caldwell (July 20, 2022 — Unscored EA Review):** Praised its cozy bucolic charm (*"a family of Scottish tamagotchis"*) and solid winter foundation while feeling launch mechanics were a *"drier, slower and more bucolic take"* on *RimWorld* `[S10]`.
2. **PC Gamer — Katie Wickens (July 22, 2022 — *"Help, this brutal colony sim has me drowning in storage containers"*):** Loved the engrossing race before Highland lakes freeze while playfully critiquing granular storage-container spam `[S11]`.
3. **TechRaptor — Robert Grosso (July 15, 2022 — *"Deceptively Simple Survival Game"*):** Praised harsh environmental survival and temperature depth without artificial combat `[S12]`.
4. **Gaming Professors — Petr Polák (December 10, 2022 — `7/10` on OpenCritic):** Praised peaceful Scottish atmosphere and first-winter tension while noting repetitive basic human-needs upkeep `[S13]`.
5. **Roundtable Co-Op — Yonan (April 26, 2023 — *"Harsh but Comfy Colony Sim"*):** Celebrated its distinctive combat-free niche and learning-by-doing loops `[S14]`.
6. **Forbes — Barry Collins (July 27, 2024 — *"'Clanfolk': Try This Chilled-Out 'RimWorld' Alternative"*):** Hailed it as an absorbing multi-generational winter survival sim free of violent raid stress, praising two+ years of solo updates while noting the prolonged EA timeline `[S15]`.
7. **GamesHub — Peter Morgan (Aug 19, 2022 & May 27, 2024) & PCGamesN (2022–Jan 18, 2026):** Spotlighted Hume's procedural flora simulation and relentless player-centric 2025–2026 updates (*World Map, Migration, Beekeeping*) `[S16][S17]`.

### Steam Player Testimony (`App ID 1700870`)
- **Standing (Late 2026):** **Very Positive (~91%–93% overall)** across **~4,100+ total reviews** (2,200+ English); **Recent ~87% Very Positive** `[S18]`.
- **Most Praised:** Cozy-yet-brutal winter survival without raid stress, organic Idea Unlock Tree, multi-generational emotional bonds, meticulous 1300s Scottish authenticity, and 21 free solo-dev updates `[S18]`.
- **Top Criticisms:** Late-game simulation lag past 30–40 kin; Year-3 content plateau (actively addressed by Updates 17–21); granular container/storage micromanagement; 4.4+ years in EA without 1.0, Steam Workshop, or native Mac support `[S18][S19]`.

### Why play is enjoyable, compelling, repetitive, or abandoned
- **Enjoyment loop:** Intense yet cozy seasonal preparation—racing autumn frosts, tuning hearth vents, watching children learn beside elders, hosting travelers, and feeling authentic grief at a grandparent's Wake Table without random combat raids destroying careful plans `[S04][S10][S15]`.
- **Repetition & abandonment:** Once winter security is solved in Year 2–3, container micromanagement, slow performance past ~30–40 residents, and lack of Steam Workshop mods nudge players to pause between major 3–4 month Early Access updates `[S11][S18][S19]`.

---

## 13. Modding and user-generated content screening (R15)

- **Screening Verdict:** **`no` (Windows PC via Steam Early Access [Proton on Linux/Steam Deck]; assessed December 25, 2026)** — No official Steam Workshop or active creator-modding ecosystem exists as of late December 2026 `[S19]`.
- **Technical & Scope Reasons:** Solo dev Andrew Hume intentionally deferred Steam Workshop during Early Access to prevent constant patch breakage and support-ticket floods, while Unity **IL2CPP** compilation blocks casual Mono/Harmony C# modding (only **2 unofficial mods** exist on Nexus Mods: a BepInEx 6 IL2CPP interop pack and a Creative Console utility) `[S19]`. Layered character/clothing assets were structured cleanly for eventual post-1.0 modding `[S19]`.

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *Clanfolk* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Nature, seasons & family lifecycle as complete emotional stakes (zero combat)** | Proves peaceful homesteading, winter prep (beyond Main's current seasonless survival baseline), mentorship, aging, Wake Table grief, and hospitality carry deep drama even without raiding armies | Do not neglect late-game regional goals once basic winter stability is mastered | [Generations and family life (proposed DG31)](../../../../docs/worlds/base/generations-and-family-life.md) · [Social (feelings/grief)](../../../../docs/worlds/base/social.md#feelings) · [Survival](../../../../docs/worlds/base/survival.md) |
| **Organic *Idea Unlock Tree* & juvenile learning-by-watching** | Unlock practical inventions and skills through physically handling materials, practice, and observing elders rather than staring at static research desks | Avoid dumping dozens of nearly identical storage baskets that create container-management bloat | [Invention families](../../../../docs/worlds/base/invention-families.md) · [Action experience](../../../../docs/action-experience.md) · [Knowledge](../../../../docs/knowledge.md) · [Practical competence](../../../../docs/worlds/base/practical-competence.md) · [Camp containers](../../../../docs/worlds/base/camp-containers.md) |
| **Innkeeping (*Vacancy Sign*) & Hired Workers becoming family** | Make hosting travelers, fulfilling fair voluntary help or finite barter agreements, and integrating guests into a settlement a warm natural bridge between lone survival and thriving village life | Avoid performance collapse past 30–40 simulated residents by maintaining strict simulation budgets | [Visiting camps (proposed DG29)](../../../../docs/worlds/base/visiting-camps.md) · [Durable agreements (proposed DG22)](../../../../docs/worlds/base/durable-agreements.md) · [Cooperation](../../../../docs/features/goals-and-intentions/cooperation.md) · [Performance](../../../../docs/performance.md) |
| **Physical medieval fiscal systems** (*Tally Sticks*, room security, Negotiation stats) | Ground trade, trust, and social disputes in tactile physical tokens, signed records, and personal reputation rather than abstract menus | Do not lock modding out permanently via opaque binary compilation—keep Open Legend world data cleanly authorable | [Property and exchange](../../../../docs/features/goals-and-intentions/property-and-exchange.md) · [Durable agreements (proposed DG22)](../../../../docs/worlds/base/durable-agreements.md) · [Shared equipment and institutions (proposed DG32)](../../../../docs/worlds/base/shared-equipment-and-institutions.md) · [Extensibility roadmap](../../../../docs/extensibility-roadmap.md) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (MinMax Games solo dev Andrew Hume, Michael W. Pflug OST, Hooded Horse, Unity IL2CPP, Steam `1700870`, Jul 2022 EA → Jan 2024 $29.99 → Updates 1–21 through Dec 2026) |
| **R02** | §2 (zero-combat nature/wolves/bears, Idea Unlock Tree, 40-day 4 seasons, 4 life stages/grief, Vacancy Sign innkeeping, Job Board workers, World Map, Update 21 taxation, explicit 1300s exclusions) |
| **R03** | §3 (vented thermal/ice architecture, 14th-c. crops/livestock/beekeeping, bloodline/opinions/Negotiation, regional fiscal tokens) |
| **R04** | §4 (subsistence → inn → estate progression, Mood/Work Efficiency 50%–200% scaling, natural mortality & winter-wipe restart loop) |
| **R05** | §5 (6 constructed situations including vented winter survival, hired-worker marriage, habituated bear/beehives, Shire-Reeve Tally Sticks, container/lag wall, and Year-3/modding EA ceiling) |
| **R06** | §6 (single-player autonomy, Task Chaining/Zones/Chief Laws, Update 15 opinions/memories/grief, juvenile mentorship) |
| **R07** | §7 (*RimWorld*-lineage 2D readability, procedural flora, Pflug score, bagpipes/red deer audio, container UI friction) |
| **R08** | §8 (scope note; strict 1300s Scottish Highlands authenticity across 73 clans, confirmed Update 12 no-potato rigor & mead focus, Story Generator) |
| **R09** | §9 (MinMax post-*SPAZ 2* split, 14-month → 4.5-year solo opus, loneliness candor, Hooded Horse alignment) |
| **R10** | §10 (permanent Steam demo, Hooded Horse catalog cross-promo, 21 update beats, 204k+ wishlists) |
| **R11** | §11 (full 9-field October 13 commercial table + economic explanation: Oct 2024 >150k official floor, ~214k / $3.0M–$4.2M+ trajectory, Gamalytic/Raijin undercount cross-check, solo margin proof) |
| **R12** | §12 (8 individually cited named written reviews/features — RPS, PC Gamer, TechRaptor [Robert Grosso], Gaming Professors 7/10, Roundtable Co-Op, Forbes, GamesHub, PCGamesN + 4.1k Steam 91–93% sentiment & enjoyment/abandonment analysis) |
| **R13** | §14 (Open Legend transfer table mapped to existing owner docs) |
| **R14** | §15 (coverage map, reading routes, clean 1-to-1 annotated source register `[S01]`–`[S19]`, retrieval boundary) |
| **R15** | §13 (explicit `no` modding verdict with platform/date gate — deferred Workshop, Unity IL2CPP constraint, 2 total Nexus utility mods) |

### Reading routes
- **Fast route (5 minutes):** §1 (solo dev & Updates 1–21), §2 (zero-combat winter & multi-generational bloodline), §5 (situations 1, 2, and 5), §11 (low-CCU high-profit indie math), and §14 (Open Legend lessons).
- **Historical domestic-simulation study:** §§2, 3, 6, and 8 (1300s authenticity, thermal vents, Wake Tables, Tally Sticks).

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary: External facts gathered via grounded web search summaries on December 25, 2026 without live client execution or direct out-of-sandbox page scraping. Verified outlets, authors, dates, App IDs, and domains are cited without fabricating URL slugs.*

- **[S01]** Steam Store (`steampowered.com`, App ID `1700870`, Demo `1726830`) & ProtonDB: MinMax Games Ltd. (Andrew Hume solo dev), Hooded Horse publishing, Unity IL2CPP, Windows PC (Proton on Linux/Steam Deck), Jul 14, 2022 EA ($19.99) → Jan 2024 $29.99 step-up.
- **[S02]** `michaelpflugmusic.com`: Contracted original soundtrack by **Michael W. Pflug**.
- **[S03]** Official Steam News patch logs (`steampowered.com`, 2022–Dec 2026): Complete Updates 1–21 feature progression (Cats & Rats, U8 +31 clans → 73 total by U12, Idea Points, Deerhounds, Update 12 *Hearth & Home*, Story Generator, Negotiation, Update 15 Opinions/Memories/Wake Tables, Flooding, Update 17 World Map 500+ hexes, Update 18 Renown/Secondary Settlements/Beekeeping, Update 19 Chief Laws, Update 20 Simulated Bears, Update 21 Tally Sticks/Shire-Reeve Taxation).
- **[S04]** Fandom Wiki (`clanfolk.fandom.com`) & *The Indie Brew*: Zero-combat survival philosophy, ecological wolves/bears, Idea Unlock Tree, 40-day 4-season year, 4 life stages (212–288d), Vacancy Sign innkeeping, Job Board workers (10k satisfaction marriage), wall vents & ice rooms.
- **[S05]** Steam News & community mechanics guides: 16 learning-by-doing skills, juvenile "kid brain" multipliers, Mood (0–10k) & Work Efficiency (50%–200%), Update 15 opinions/memories/grief, Update 14 Negotiation stats, strictly single-player design.
- **[S06]** Steam News (Update 8 & Update 12 *Hearth & Home*) & community historical notes: 73 historical Scottish clans (+31 in Update 8 through Update 12), authentic 1300s diet (confirmed no-potato exclusion in Update 12; mead vs. post-1494 whisky discussion), bagpipes/harps & recorded Scottish red deer calls.
- **[S07]** *PreMortem.games* (Andrew Hume solo-developer interview): 14-month → 4.5-year scope evolution, MinMax post-*SPAZ 2* split, and candid reflection on solo-dev loneliness.
- **[S08]** *Games Press* (October 2024 Hooded Horse announcement) & *Game Developer* / *GamesIndustry.biz*: Official **150,000+ copies sold** milestone and Hooded Horse's ~65% developer-favorable non-recoup publishing model.
- **[S09]** SteamDB (`2,784` peak CCU), VG Insights / Sensor Tower (~214k copies / ~$3.5M gross), naive list-price Boxleiter upper-bound calculator (~$4.18M), Gamalytic (~139.5k modeled units — undercounting the Oct 2024 150k floor), & Raijin.gg (204k+ wishlists / ~88k undercount comparison).
- **[S10]** *Rock Paper Shotgun* — **Brendan Caldwell** (July 20, 2022, unscored EA review, `rockpapershotgun.com`): *"a family of Scottish tamagotchis"* & bucolic *RimWorld* contrast.
- **[S11]** *PC Gamer* — **Katie Wickens** (July 22, 2022, *"Help, this brutal colony sim has me drowning in storage containers"*, `pcgamer.com`).
- **[S12]** *TechRaptor* — **Robert Grosso** (July 15, 2022, *"Deceptively Simple Survival Game"*, `techraptor.net`).
- **[S13]** *Gaming Professors* — **Petr Polák** (December 10, 2022, **7/10** on OpenCritic, `gamingprofessors.cz`; Metacritic/OpenCritic carry no formal Early Access aggregate score as of December 25, 2026).
- **[S14]** *Roundtable Co-Op* — **Yonan** (April 26, 2023, *"Harsh but Comfy Colony Sim"*, `roundtablecoop.com`).
- **[S15]** *Forbes* — **Barry Collins** (July 27, 2024, *"'Clanfolk': Try This Chilled-Out 'RimWorld' Alternative"*, `forbes.com`).
- **[S16]** *GamesHub* — **Peter Morgan** (August 19, 2022 & May 27, 2024, `gameshub.com`): Procedural grass/flora simulation and multi-year solo-dev profile.
- **[S17]** *PCGamesN* (`pcgamesn.com`, 2022–January 18, 2026): Ongoing update coverage (*World Map*, *Migration*, *Beekeeping*).
- **[S18]** Steam Store & SteamDB (`steampowered.com`, `steamdb.info`): ~4,100+ total reviews (~91%–93% Very Positive overall; ~87% recent), late-game simulation lag (>30–40 kin) & Year-3 plateau sentiment.
- **[S19]** Nexus Mods (`nexusmods.com`) & Steam Community developer comments: Deferred Steam Workshop during Early Access, Unity IL2CPP constraint, and 2 total unofficial Nexus utility mods (BepInEx 6 IL2CPP pack + Creative Console).
